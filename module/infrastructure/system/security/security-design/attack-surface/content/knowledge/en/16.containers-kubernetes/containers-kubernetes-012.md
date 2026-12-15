# Admission controller: controlling resources before Kubernetes persists them

The Kubernetes API server is the central management gateway of a cluster. Users, CI/CD pipelines, controllers, and workloads send requests to the API server to create or modify Pods, Deployments, Services, Secrets, Roles, NetworkPolicies, and many other resources. Before an object is stored in etcd, Kubernetes can apply **admission control** to inspect or adjust the request. The component performing these checks is called an **admission controller**.

Admission controllers are an essential part of the container and Kubernetes attack surface because they sit directly on the resource creation and modification path. An effective policy can block privileged Pods, reject images from unapproved registries, enforce security contexts, restrict dangerous configurations, or prevent workloads from using inappropriate service accounts. Conversely, a compromised webhook, overly broad fail-open configuration, or ungoverned policy exemptions can become a protection bypass or disrupt all cluster deployments.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, admission controllers should be treated as a policy enforcement boundary at the Kubernetes control plane. Inventory controller types, match rules, webhook endpoints, identities, certificates, failure policies, namespace exemptions, policy-editing permissions, and validation of allowed/denied requests. The goal is to enforce consistent guardrails before resources enter the cluster while keeping the control layer highly available, auditable, and free of bypass paths.

## 1. Where does admission control sit in the request flow?

A typical request to the Kubernetes API server goes through these stages:

1. **Transport/TLS:** the API server accepts the connection and establishes a protected channel.
2. **Authentication:** determines the caller's identity, such as user, group, or service account.
3. **Authorization:** checks whether the caller is allowed to perform the verb on the resource in the target namespace/scope, typically via RBAC or another authorizer.
4. **Mutating admission:** admission controllers permitted to modify objects may apply defaults or alter the object.
5. **Validating admission:** controllers inspect the resulting object and admit or reject the request.
6. **Persistence:** if admitted, the API server persists the new state into cluster storage.

~~~mermaid
flowchart TD
    Caller["kubectl / CI/CD / Controller / Workload"] --> API["Kubernetes API server"]
    API --> Authn["Authentication"]
    Authn --> Authz["Authorization (RBAC / authorizer)"]
    Authz --> Mutate["Mutating admission"]
    Mutate --> Validate["Validating admission"]
    Validate --> Decision{"Request valid?"}
    Decision -->|No| Deny["Reject response"]
    Decision -->|Yes| Store["Persist object"]
    Store --> Controllers["Kubernetes controllers reconcile"]
~~~

Admission control executes after authentication and authorization, prior to object persistence. It does not replace RBAC: RBAC answers whether the caller is allowed to send that operation; admission policies validate the object/request contents and conditions. A caller permitted to create Pods can still be rejected by admission if the Pod requests host networking or uses an unapproved image.

Admission controllers typically apply to requests arriving at the Kubernetes API server. Certain non-resource requests or operations not matching a webhook's rules will not pass through that specific policy. Therefore, never assume a webhook automatically inspects all cluster activity; check the exact operations, API groups, resources, subresources, and scopes it matches.

## 2. Types of admission controllers

Kubernetes includes built-in admission plugins alongside extension mechanisms via webhooks or policy resources.

| Type | How it works | Example uses |
|---|---|---|
| Built-in admission plugin | Runs inside the API server, configured per cluster capabilities | `NamespaceLifecycle`, `LimitRanger`, `ResourceQuota`, `ServiceAccount`, `NodeRestriction`, `PodSecurity` |
| Mutating admission webhook | Calls a webhook service to modify objects prior to validation | Add labels, inject sidecars, set defaults, or add required config |
| Validating admission webhook | Calls a webhook to inspect and allow/deny requests | Validate image registry, security context, metadata, or business policies |
| `ValidatingAdmissionPolicy` | Uses policies and CEL expressions evaluated inside the API server | Validate object attributes without running a separate webhook service |
| Third-party policy engine | Often deployed via mutating/validating webhooks or similar integrations | Centralized policy management, image verification, policy reporting, and exceptions |

The list of built-in plugins and how they are enabled/disabled varies by Kubernetes version and cluster type. Managed Kubernetes may limit API server admission plugin configuration. Always verify supported features in your live version and service.

### 2.1. How mutating and validating differ

- **Mutating controllers** can alter objects—for instance, adding defaults, sidecars, volumes, labels, or security settings.
- **Validating controllers** evaluate objects and decide accept or reject; they should not be used to modify objects.

Mutating admission runs before validating admission so validators inspect objects after required mutations are applied. Mutating webhooks are invoked in API server order, yet independent webhooks should never rely on a guaranteed ordering. With reinvocation, a webhook may be called again under configured policy. Design mutations to be idempotent: re-running must not duplicate sidecars, volumes, or annotations.

Validating webhooks run after mutation; validating webhooks may execute in parallel. Never design a validator assuming another validator ran earlier and produced a side effect. Each policy should check all required conditions directly from the object it receives.

### 2.2. Admission controllers are not runtime security

Admission checks requests at resource creation or update time. It does not inherently detect behaviors occurring after containers start, such as anomalous processes, unauthorized network connections, or sensitive file reads. Combine admission controls with:

- Runtime detection and container event auditing.
- `NetworkPolicy`, service mesh, or appropriate firewalls.
- RBAC and workload identity.
- Image scanning, signing, and provenance verification.
- Node hardening, seccomp, AppArmor, or SELinux where supported by the platform.
- Logging, metrics, and incident response.

## 3. Built-in admission plugins and Pod Security Admission

Built-in plugins execute inside the API server and can enforce foundational controls. Examples:

- **NamespaceLifecycle:** blocks creating resources in namespaces undergoing termination per Kubernetes rules.
- **LimitRanger:** applies or enforces namespace-level resource limits per configuration.
- **ResourceQuota:** constrains resource consumption and selected object counts within a namespace.
- **ServiceAccount:** assists behavior related to Pod service accounts.
- **NodeRestriction:** limits certain kubelet operations to its assigned node and related Pods.
- **PodSecurity:** enforces Pod Security Standards via Pod Security Admission.

Not every cluster shares identical plugin configuration. Some plugins are enabled by default, others depend on API server flags, and some behaviors change across versions.

### 3.1. Pod Security Admission

Pod Security Admission (PSA) is Kubernetes's built-in admission controller applying Pod Security Standards at the namespace level. Main policy levels:

| Level | Objective |
|---|---|
| **privileged** | Applies no Pod Security Standards restrictions; suited for system namespaces or workloads with approved special privileges |
| **baseline** | Blocks known privileged configurations that raise container escape risk |
| **restricted** | Applies stricter requirements encouraging hardened Pod configurations and least privilege |

PSA supports **enforce**, **audit**, and **warn** modes:

- **enforce:** non-compliant requests are rejected.
- **audit:** requests are allowed, while violations are recorded in audit events per configuration.
- **warn:** clients receive warning messages about violations.

Namespace label example:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

This example sets **restricted** for enforce, audit, and warn. Before rolling out, verify existing workloads pass, pin an appropriate policy version for the cluster, and plan remediation for violating Pods. System namespaces or workloads requiring privileges need narrow exceptions, owners, and periodic reviews.

PSA governs a standard set of Pod security settings. It does not replace custom policies for image registries, image signatures, labels, resource naming, networking, or organization-specific business rules.

## 4. Mutating admission webhooks

A mutating webhook receives an `AdmissionReview` request from the API server, inspects the object, and can return a patch modifying the object before proceeding. Common uses:

- Adding default security contexts when omitted by workloads.
- Attaching labels/annotations for inventory and policy.
- Injecting sidecars for service mesh or telemetry.
- Adding platform-managed volumes/configurations.
- Normalizing attributes to organizational standards.

Mutations can substantially reshape workloads. For example, an injected sidecar can add containers, volumes, init containers, network rules, or secret access. Thus, webhook injectors form part of the supply chain and runtime configuration attack surface.

### 4.1. Requirements for mutating webhooks

- **Idempotent:** processing the same object repeatedly produces no duplicate mutations.
- **Deterministic:** identical input and policy version yield consistent outputs.
- **Minimal patch:** modify only required fields; avoid overwriting unowned configuration.
- **No external side effects:** do not send emails, provision accounts, or execute external transactions during admission.
- **Fast:** respond quickly without long external dependency chains.
- **Version-aware:** properly handle supported API versions and schemas.
- **Auditable:** explain why an object was modified and which policy version applied.

With reinvocation, a webhook can be called again if another controller's mutation modifies relevant fields. Patches must inspect current state before adding fields and never assume single invocation.

### 4.2. Sidecar injection risks

Injected sidecars can receive network traffic, share volumes, read tokens, or access Pod metadata depending on configuration. If the webhook or sidecar image is compromised, numerous workloads can simultaneously receive malicious code or config.

Controls:

- Inject only into explicitly identified namespaces/workloads.
- Use images from trusted registries, pin digests, and verify provenance/signatures per policy.
- Restrict sidecar service accounts and permissions.
- Do not mount secrets or service account tokens unnecessarily.
- Apply security contexts, resource limits, and network policies to sidecars.
- Inspect post-mutation Pod diffs in staging.
- Audit changes to webhooks, images, certificates, and namespace selectors.

## 5. Validating admission webhooks

A validating webhook receives the object post-mutation and returns allow or deny. It fits checks requiring organizational policy logic or external context unavailable in built-in plugins.

Example checks:

- Allow images only from approved registries.
- Require image digests instead of mutable tags for production workloads.
- Block privileged containers or `hostPath` outside exceptions.
- Mandate `owner`, `cost-center`, or `data-classification` labels.
- Block `LoadBalancer` Services in unauthorized namespaces.
- Restrict `hostNetwork`, `hostPID`, `hostIPC`, or `hostPort`.
- Require resource requests/limits.
- Check service accounts and token automounting.
- Block out-of-workflow changes to policies, `RoleBinding`, or webhook configs.

Validators must evaluate the real object and authenticated request context. Never trust a caller-supplied annotation or label as proof a workload was scanned or approved unless that attestation is protected and bound to a trusted verification system.

### 5.1. Webhook configuration example

The YAML below illustrates a validating webhook targeting Pod creation/updates. Service name, CA bundle, and namespace must be replaced with controlled production values:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: pod-policy.example.test
webhooks:
  - name: pod-policy.example.test
    admissionReviewVersions:
      - v1
    sideEffects: None
    failurePolicy: Fail
    matchPolicy: Equivalent
    timeoutSeconds: 2
    clientConfig:
      service:
        namespace: security-system
        name: pod-policy-webhook
        path: /validate
        port: 443
      caBundle: BASE64_ENCODED_CA_BUNDLE
    rules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
        scope: "Namespaced"
~~~

Key fields to note:

- **`admissionReviewVersions`** declares which `AdmissionReview` versions the webhook supports.
- **`sideEffects: None`** declares the webhook causes no side effects; must match actual behavior.
- **`failurePolicy: Fail`** tells the API server to reject requests if calling or receiving a valid response from the webhook fails under defined failure conditions.
- **`timeoutSeconds`** caps wait duration; short timeouts limit request hangs while needing alignment with real load and latency.
- **`clientConfig`** defines the endpoint and CA for the API server to verify the webhook's TLS server certificate.
- **`rules`** specify which operations/resources are sent to the webhook.

Never copy example configurations directly into production. Add selectors, namespace scope, policy versioning, monitoring, certificate lifecycle, and rollback plans per cluster architecture.

## 6. ValidatingAdmissionPolicy and CEL

Kubernetes provides `ValidatingAdmissionPolicy` to evaluate policies using Common Expression Language (CEL) directly inside the API server. This suits object checks expressible in CEL without calling an external webhook service. Check exact feature availability, API versions, and support against your Kubernetes version; `ValidatingAdmissionPolicy` became stable in Kubernetes v1.30.

Advantages:

- Eliminates operating a separate webhook service for straightforward rules.
- Evaluated near the API server with no network dependency on an external service.
- CEL provides typing and expression bounds tailored to Kubernetes.
- Policies bind to target resources via bindings with selectable validation actions.

Limitations:

- CEL policies are not meant for arbitrary Internet lookups or side effects.
- Does not replace full image signature/provenance verification if external verification data is needed.
- Must verify API versions, match constraints, bindings, and cluster-specific behavior.
- Expressions must be tested against missing fields, nulls, empty lists, and schema versions.

### 6.1. Example policy blocking Pods using hostNetwork

The following policy illustrates denying Pods that enable host networking:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: deny-host-network
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
        scope: Namespaced
  validations:
    - expression: "!has(object.spec.hostNetwork) || object.spec.hostNetwork == false"
      message: "Pods cannot enable hostNetwork in this namespace."
~~~

Creating the policy alone does not enforce it. A `ValidatingAdmissionPolicyBinding` referencing the policy is required:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: deny-host-network-binding
spec:
  policyName: deny-host-network
  validationActions:
    - Deny
~~~

This applies to Pods within the policy's match scope. Before use, verify API server version, CEL expressions, bindings, and namespaces needing exceptions. This policy illustrates only one attribute; it does not replace Pod Security Admission or checks on `hostPID`, `hostIPC`, `hostPath`, capabilities, user identity, and other settings.

## 7. Designing policies for Pods and workloads

Admission policies commonly enforce safe Pod configurations before workloads are created. Evaluate attributes against threat model, platform requirements, and workload sensitivity.

| Attribute | Control direction | Risk when overly permissive |
|---|---|---|
| **`privileged`** | Deny by default; exceptions only for approved workloads | Containers get elevated rights and deep kernel/device interaction |
| **`hostNetwork`** | Block or confine to required namespaces/node agents | Bypasses part of Pod network isolation |
| **`hostPID` / `hostIPC`** | Disallow without special justification | Shares host namespaces and expands process observation/interference |
| **`hostPath`** | Very narrow path allowlist or forbid | Mounts node filesystem; can leak secrets/sockets or modify host data |
| **Linux capabilities** | Grant only genuinely required capabilities | Elevates container process privileges |
| **`runAsNonRoot`** | Require non-root execution where supported | Reduces impact when apps are exploited |
| **`allowPrivilegeEscalation`** | Set `false` where appropriate | Processes can elevate privileges via OS mechanisms |
| **`readOnlyRootFilesystem`** | Enable when app does not write root filesystem | Reduces tampering with binaries/configs inside running containers |
| **`seccompProfile`** | Require appropriate profile, typically `RuntimeDefault` or approved profile | Broadens callable syscalls |
| **`automountServiceAccountToken`** | Disable if workload does not call Kubernetes API | Reduces token theft from Pod filesystem |
| **Image reference** | Allowlist registries and prefer digest pinning | Mutable or untrusted images can change post-review |
| **Resource requests/limits** | Require reasonable bounds | One Pod can exhaust CPU/RAM or starve the node |

Do not apply one rigid rule across all workloads if system components require special privileges. Define baselines per namespace/owner, grant narrow exceptions, and assess both new and running workloads.

### 7.1. Image controls

Admission can inspect image references before Pods are persisted. Common policies:

- Allow only internal or approved partner registries.
- Reject mutable tags like `latest` in environments requiring reproducibility.
- Require digest pinning to pinpoint exact image content.
- Verify signatures, provenance, and attestations via an appropriate verification system.
- Reject images lacking required owners or supply-chain metadata.
- Maintain exception workflows for emergency and system images.

Checking only a registry string in admission does not prove an image is secure. Verify digest, signatures, build provenance, scan results, and registry policy. If a webhook queries external registries or attestation systems, manage timeouts, controlled caching, and outage behavior carefully.

### 7.2. Security context and Pod Security Standards

Security contexts can be declared at Pod and container levels. Understand inheritance and override rules between levels. A policy checking only Pod-level `spec.securityContext` can miss container-level settings. Similarly, a rule checking regular containers while ignoring init containers or ephemeral containers leaves coverage gaps.

Pod Security Admission provides standardized baselines; custom policies must check all relevant container classes and subresources. Never assume a Pod-level field applies uniformly if containers can override it.

## 8. Match rules, selectors, and enforcement scope

A policy protects only requests it actually matches. Important webhook fields:

- **`operations`:** `CREATE`, `UPDATE`, `DELETE`, or `CONNECT`.
- **`apiGroups` and `apiVersions`:** API group/version.
- **`resources`:** resources and subresources.
- **`scope`:** `Namespaced` or `Cluster`.
- **`namespaceSelector`:** selects namespaces by label.
- **`objectSelector`:** selects objects by label.
- **`matchPolicy`:** how equivalent API versions are handled.
- **`matchConditions`:** additional predicates when supported by API version.

### 8.1. Namespace selectors and exemptions

`namespaceSelector` often scopes policies by environment or workload type. However, if developers can edit namespace labels, they can exclude their namespace from the selector. For instance, excluding `policy=disabled` is unsafe if many users can attach that label.

Controls:

- Restrict who can create namespaces and edit sensitive labels.
- Never use workload-owner-managed labels to exempt critical policies.
- Use dedicated namespaces for system components and approved exceptions.
- Audit all label changes affecting policy matching.
- Review selectors after renaming namespaces, labels, or team ownership.

### 8.2. Object selectors are not trust boundaries

`objectSelector` filters objects using labels on the object itself. If callers can add or edit exemption labels, they can make objects skip the webhook. For critical security policies, avoid exemptions controlled by caller-supplied labels. If attestation labels are needed, protect label generation and edit permissions.

### 8.3. Subresource and operation coverage

A rule matching `pods` may not automatically cover every Pod-related subresource or operation. Subresources like `pods/exec`, `pods/ephemeralcontainers`, `pods/status`, or other child resources have distinct operations and semantics. Inspect real API requests and declare explicit rules. Admission does not replace authorization for `exec`, `attach`, `port-forward`, or container access actions.

## 9. Failure policies: Fail-closed vs. Fail-open

Webhooks need defined handling when the API server cannot reach the webhook, times out, or receives an error response.

| Setting | General behavior | Trade-off |
|---|---|---|
| **`failurePolicy: Fail`** | Matching requests are rejected when the webhook errors under defined conditions | Stronger policy enforcement, yet webhook outages can block deployments or cluster operations |
| **`failurePolicy: Ignore`** | API server ignores webhook call errors and allows the request to proceed | Higher availability, yet requests can bypass unevaluated policies |

For core security policies, fail-closed is usually preferable if the organization accepts availability trade-offs and operates the webhook with HA. For non-critical policies or initial rollouts, fail-open with compensating controls and monitoring may be considered. Never pick `Ignore` simply to dodge deployment failures without evaluating bypass risk.

### 9.1. Designing highly available webhooks

- Run multiple replicas across distinct nodes/zones where supported.
- Configure proper readiness/liveness probes and resource requests/limits.
- Use `PodDisruptionBudget` and topology spread to minimize maintenance disruption.
- Avoid circular dependencies where the webhook depends on workloads it gates.
- Ensure the API server has reliable network reachability to the webhook service.
- Use short timeouts aligned with real latency and concurrent request handling.
- Monitor latency, error rates, timeouts, rejected requests, and replica health.
- Plan non-disruptive certificate rotation and config rollouts.
- Test webhook behavior under node drains, scaling, DNS delays, and network disruptions.

Webhooks should not execute slow tasks such as scanning an entire image from scratch or chaining many external API calls. Precompute scan/attestation evidence upstream so admission verifies quickly against trusted stored results.

## 10. Securing webhook endpoints and TLS

The API server must verify the webhook's TLS server identity. If the CA bundle or endpoint is altered unauthorizedly, the API server could send `AdmissionReview` payloads to an untrusted service. Conversely, expired certificates or botched CA rotation can break webhook calls and fail requests under the failure policy.

Controls:

- Use internal service endpoints and controlled ports wherever possible.
- Specify a trusted CA bundle; never disable TLS verification.
- Manage webhook private keys as secrets, restricting read permissions and rotating regularly.
- Verify DNS/service names match certificate SANs.
- Monitor certificate expiration and alert prior to expiry.
- Restrict network access to the webhook; only the API server and required operations components should connect.
- Never expose the webhook service publicly without explicit architectural justification.
- Protect RBAC on Secrets, Services, Deployments, and `WebhookConfiguration`s.
- Audit changes to `clientConfig`, `caBundle`, service references, and rules.

`AdmissionReview` requests carry the object being created/updated and may contain sensitive data. Webhooks must protect requests in memory, avoid logging entire objects, and avoid forwarding payloads externally unnecessarily.

### 10.1. AdmissionReview responses

Webhooks receive `AdmissionReview` containing request UID, operation, resource, `object`/`oldObject`, and caller details. Responses must echo the UID, use the declared version, and return a valid outcome. For mutating webhooks, patches must be properly formatted with the right patch type. Parse errors or malformed responses cause the API server to apply the failure policy.

Never trust HTTP requests to the webhook without TLS and network restrictions. Webhooks should validate request structure, handle compatible API versions, and avoid retaining sensitive objects longer than necessary.

## 11. Side effects, dry-run, and repeatability

The API server supports `dry-run` requests to validate before persisting objects. Webhooks must accurately declare `sideEffects` so the API server knows whether it can safely invoke them during dry-run.

Common declarations:

- **`None`:** the webhook produces no side effects.
- **`NoneOnDryRun`:** the webhook may produce side effects on normal requests, but produces none on dry-run requests.
- Legacy/other values may exist depending on API version; consult cluster documentation.

Never declare `None` if the webhook actually creates external resources, sends notifications, modifies databases, or performs irreversible actions. Ideally, admission webhooks solely evaluate and return decisions/patches with zero external side effects.

Requests can also be retried due to network or control-plane behavior. Never use admission to execute non-idempotent business transactions. If side effects are needed, build a separate controller with reconciliation, retries, and idempotency.

## 12. Permissions to modify admission configuration

Admission policies are only effective if unauthorized principals cannot alter their configuration. Sensitive resources include:

- `MutatingWebhookConfiguration` and `ValidatingWebhookConfiguration`.
- `ValidatingAdmissionPolicy` and `ValidatingAdmissionPolicyBinding`.
- Namespace labels affecting selectors or Pod Security Admission.
- Services, Deployments, ConfigMaps, and Secrets hosting the webhook.
- RBAC `Role`/`ClusterRole` and bindings in the security namespace.
- Certificates/CA bundles and certificate issuers.
- API server admission plugin configuration in self-managed clusters.

Only designated platform/security teams should have rights to edit policies and webhook configs. Separate deploying the webhook service from editing match rules/failure policies where architecture permits. Protect the webhook's namespace so normal workloads cannot read Secrets or alter Deployments/Services there.

### 12.1. Self-lockout and recovery paths

A policy can inadvertently block the very operations needed to fix or remove it—for example, a fail-closed webhook becoming unavailable, or a rule applying to the webhook's own namespace and blocking a rollout fix. This is self-lockout.

Preparation:

- Test policies and webhooks in staging before cluster-wide rollout.
- Maintain a controlled break-glass procedure under cluster admin privileges and organizational policy.
- Keep a minimal recoverable bootstrap configuration.
- Avoid webhooks depending on components they gate.
- Keep reviewed rollback manifests/configs ready.
- Watch API server rejections and webhook health immediately post-rollout.
- Document recovery procedures for misconfigured certificates, services, or policies.

Never create secret, unaudited bypass accounts or webhooks. Emergency paths must constrain owners, privileges, duration, and audit every use.

## 13. Combining admission with RBAC and namespace governance

RBAC governs who can perform operations on resources; admission governs request contents and conditions. Design both layers together.

Examples:

- Developers can create Deployments in their team namespace, yet cannot edit `ClusterRole`s or webhook configurations.
- Team owners can update select application labels, yet cannot edit namespace labels used as policy exemptions.
- Platform controllers can create system resources only within designated namespaces and resource types.
- CI/CD identities deploy only images built and scanned by approved pipelines.
- Security teams manage policies and exceptions; application teams own compliant workload configurations.

If every developer can create namespaces, edit labels, and change admission policies, centralized guardrails collapse. Inspect permissions to create namespaces, update namespace labels, impersonate, escalate, and bind roles—not merely Pod creation.

## 14. Image supply chain and admission

Admission can serve as the final enforcement gate before an image executes. Effective policies can require:

- Images from approved registries.
- Digest-pinned image references in sensitive environments.
- Valid signatures from trusted signers.
- Provenance/attestations proving creation by an approved pipeline.
- Scan results meeting severity and age thresholds.
- Base images and dependencies compliant with lifecycle policies.

Two common implementation patterns:

1. **Precomputed evidence:** pipelines scan/sign/attest upfront; admission verifies stored or fast-checkable evidence.
2. **Admission-time verification:** webhook queries a verification service for signatures/attestations; requires careful timeouts, caching, retries, and failure policies.

Never check only an image tag or registry prefix and assume the image is trustworthy. Tags move; approved registries can still hold insecure images. Digests fix content but do not prove who built it or that it is safe. Combine signatures, provenance, policies, and scans.

If an admission-time verifier becomes unavailable, have an explicit fail-closed/fail-open decision. For sensitive workloads, never silently skip verification simply because an attestation service temporarily fails to respond.

## 15. Policy rollout: audit, warn, then enforce

Enforcing strict policies immediately on live clusters can break valid deployments or block privileged system components. Roll out in phases:

1. **Inventory:** identify workloads, namespaces, owners, and current configurations.
2. **Observe:** enable `audit` or `warn` to detect violations without blocking.
3. **Remediate:** work with owners to fix security contexts, images, resource limits, and metadata.
4. **Pilot:** enforce in a test namespace or small workload group.
5. **Expand:** broaden across teams and environments after monitoring results.
6. **Enforce:** turn on mandatory enforcement across target scope.
7. **Review exceptions:** verify exceptions, owners, expirations, and usage evidence.
8. **Regression:** retest after cluster, webhook, or policy upgrades.

With Pod Security Admission, use `warn` and `audit` before switching to `enforce`. With `ValidatingAdmissionPolicy`, check `validationActions` such as `Warn`, `Audit`, and `Deny` per API version and rollout goals. For webhooks, implement a dedicated observation mode if no built-in audit-only flag exists.

Do not leave policies in `warn`/`audit` indefinitely without owners and deadlines. Without a path to enforce or manage exceptions, policies generate logs without reducing risk.

## 16. Testing admission controllers

Testing must verify both allowed and denied paths. Use test namespaces, images without real data, and deletable/rollbackable requests.

### 16.1. Server-side dry-run

Kubernetes supports server-side dry-run for many API requests. Example:

~~~bash
kubectl apply --dry-run=server -f pod-example.yaml
~~~

Dry-run sends the request to the API server to safely run supported validation/admission stages without persisting the object. Webhooks must declare appropriate `sideEffects` to be invoked during dry-run. Dry-run does not prove all runtime or controller reconciliation succeeds; it tests only the supported request path.

### 16.2. Testing matrix

| Case | Expected result |
|---|---|
| Compliant Pod | Admitted by admission |
| Pod enabling `hostNetwork` in disallowed namespace | Rejected with clear message |
| Pod running `privileged` outside exceptions | Rejected |
| Image from unapproved registry | Rejected |
| Mutable image tag where digest is required | Rejected |
| Pod missing required resource limits | Rejected or warned during rollout phase |
| Developer edits exemption namespace label | Blocked by RBAC or flagged by audit |
| Webhook endpoint unavailable with `failurePolicy: Fail` | Matching requests rejected and alert fires |
| Webhook endpoint unavailable with `failurePolicy: Ignore` | Fail-open behavior logged with compensating controls |
| Expired webhook certificate / wrong CA | TLS failure detected; alert and recovery workflow active |
| Webhook returns wrong `AdmissionReview` UID/version | API server applies failure policy; error monitored |
| Mutating webhook reinvoked | No duplicate mutations created |
| Dry-run request | No unintended side effects |
| Request to out-of-rule subresource | Recognized as outside policy coverage with other controls in place |
| Unauthorized policy update | Denied by RBAC |
| Cluster upgrade / API version change | Policy and webhook keep working or breakage caught in staging |

### 16.3. Testing evidence

Retain:

- Cluster/version and test namespace.
- Policy/webhook name and version.
- Sanitized request manifests with sensitive data removed.
- Dry-run outputs or API server responses.
- Admission audit annotations/events if configured.
- Webhook latency, error rates, certificate status, and failure policy.
- Owner, timestamp, and remediation outcomes.

Never store Secrets, tokens, certificate private keys, or full objects containing sensitive data in reports.

## 17. Logging, metrics, and alerting

Admission provides visibility into policy decisions and object mutations. Record enough detail to explain why a request was denied while avoiding logging full Pod specs or Secret data.

Useful metadata:

- Request UID and authenticated user/group/service account.
- Operation, API group/version, resource, namespace, and object name.
- Policy/webhook name and policy version.
- Decision: `allow`, `deny`, `warn`, `mutate`, or `error`.
- Standardized violation codes/field paths.
- Failure policy, timeout, and webhook endpoint health.
- Latency, request counts, rejection rates, and retries.
- Image registry/digest at an appropriate level.
- Changes to selectors, bindings, CA bundles, service endpoints, and failure policies.

Never log Secret values, tokens, private keys, or full environment variables. If objects must be saved for investigation, apply redaction, access restriction, and retention limits.

Alerts to have:

- Sudden spikes in admission denials or timeouts.
- Unready webhook replicas or expiring certificates.
- Changes to `MutatingWebhookConfiguration`/`ValidatingWebhookConfiguration`.
- Changes to policies, bindings, or namespace exemption labels.
- Increased requests from principals that rarely create workloads.
- Privileged, `hostPath`, or `hostNetwork` Pods created in sensitive namespaces.
- Changes to image registry, digest, or signature policies.
- Disabling Pod Security enforcement or lowering policy levels.
- Admission failures impacting rollouts or system components.

Correlate audit events with Kubernetes events, API server metrics, webhook logs, and deployment history. Do not rely solely on webhook logs, since attackers with admin rights could tamper with that component.

## 18. Common design flaws

- **Treating admission as a substitute for RBAC:** callers still need valid permissions; admission checks request contents and conditions.
- **Checking only Pods while ignoring workload controllers:** Deployment/Job/CronJob templates can spawn Pods later; policies need coverage on resources or resulting Pods.
- **Ignoring init/ephemeral containers:** checks scanning only `containers` miss other container classes.
- **Using self-editable namespace selectors:** workload owners remove their namespace from policy.
- **Trusting caller-set object labels:** labels are not attestations unless protected.
- **Setting `failurePolicy: Ignore` for critical policies:** webhook outages become control bypasses.
- **Setting `failurePolicy: Fail` without HA:** a single webhook failure halts cluster-wide operations.
- **Non-idempotent webhooks:** reinvocation duplicates sidecars or patches.
- **Webhooks causing side effects:** retries/dry-run trigger unintended actions.
- **Neglecting TLS/certificate rotation:** broken CAs or certificates prevent webhook calls.
- **Allowing too many users to edit webhook configs:** policies can be altered to bypass checks.
- **Not protecting the webhook namespace:** other workloads alter policy engine services, secrets, or deployments.
- **Checking only image registry names:** omits verifying digests, signatures, provenance, or scan results.
- **Skipping dry-run and failure-mode tests:** policies only get noticed working when everything is healthy.
- **Not governing exceptions:** exemptions become permanent and hard to audit.
- **Not retesting after upgrades:** API version or schema shifts stop policies from matching.

## 19. Controlled admission controller review workflow

A review should span API server configuration down to policies and webhook runtime:

1. **Lock scope:** cluster, Kubernetes version, namespaces, resource types, and permitted test environments.
2. **Catalog controllers:** built-in plugins, Pod Security Admission, mutating/validating webhooks, `ValidatingAdmissionPolicy`, and third-party policy engines.
3. **Check request coverage:** operations, `apiGroups`, versions, resources, subresources, scope, selectors, and match conditions.
4. **Assess policies:** Pod security, images, identities, resource limits, metadata, and exceptions.
5. **Inspect RBAC:** who can modify policies, bindings, webhook configs, namespace labels, services, deployments, and secrets.
6. **Check webhook trust:** endpoints, TLS, CA bundles, certificate lifecycles, network access, and `AdmissionReview` handling.
7. **Check availability:** replicas, timeouts, `failurePolicy`, readiness, PDBs, dependencies, and recovery paths.
8. **Check mutations:** idempotency, reinvocation, patch scope, `sideEffects`, and dry-run.
9. **Check rollout:** `audit`/`warn`, pilot, `enforce`, exception owners, and expirations.
10. **Check telemetry:** audits, metrics, logs, alerts, and redaction.
11. **Controlled testing:** server-side dry-run and compliant/non-compliant sample requests in test namespaces.
12. **Prioritize remediation:** fix selector bypasses, policy-editing rights, unsafe fail-open configs, webhook single points of failure, and coverage gaps.
13. **Re-verify:** check effective policies, request decisions, webhook health, and update inventory.

Test only within assigned clusters. Never deliberately crash production webhooks, launch privileged Pods, or mount dangerous `hostPath` on live nodes just to prove policy gaps. Use staging or benign manifests incapable of accessing sensitive data/nodes.

## 20. Example: blocking privileged workloads and managing exceptions

A cluster is shared across multiple teams. Several system agents need `hostNetwork` or special privileges, whereas ordinary applications do not. Initially, operations deploys a validating webhook inspecting Pods and uses a namespace selector excluding namespaces labeled `admission=skip`. Developers have permission to edit namespace labels, letting them opt their workloads out of policy.

Improved design:

- Apply Pod Security Admission at the appropriate level on application namespaces.
- Isolate privileged system namespaces with clear owners.
- Restrict permissions to create namespaces and modify policy-related labels.
- Never treat labels editable by application teams as exemption proof.
- For custom rules, use `ValidatingAdmissionPolicy`/CEL where sufficient, or webhooks managed by platform/security teams.
- Scope exceptions to specific namespaces/workloads with rationale, owners, expirations, and audits.
- Protect webhook services, secrets, certificates, and configs with tight RBAC.
- Run multiple replicas, set reasonable timeouts, and choose `failurePolicy` by criticality.
- Enable `audit`/`warn` first, remediate non-compliant workloads, then enforce.
- Test server-side dry-run and webhook timeout/certificate rotation scenarios in staging.

As a result, application workloads cannot self-exempt by flipping labels; exceptions are governed as owned, time-bound decisions. Nor does the webhook become a single point of failure halting the entire cluster.

## 21. Admission controller controls checklist

| Domain | Verification question |
|---|---|
| Inventory | Is there a complete list of built-in plugins, webhooks, policies, and bindings? |
| Coverage | Do rules cover the right operations, resources, versions, subresources, and scopes? |
| RBAC | Can only authorized principals modify policies, webhooks, bindings, and exemption labels? |
| Pod security | Is there a baseline for `privileged`, host namespaces, `hostPath`, capabilities, seccomp, and `runAsNonRoot`? |
| Images | Are registries, digests, signatures/provenance, and scan policies enforced? |
| Mutation | Are webhooks idempotent, deterministic, minimal, and free of side effects? |
| Validation | Do validators inspect post-mutation objects independently of webhook ordering? |
| TLS | Does the API server verify webhook certificates; do CA bundles and rotation have owners? |
| Availability | Are replicas, timeouts, `failurePolicy`, PDBs, networking, and alerts appropriate? |
| Exemptions | Are exceptions narrow, owned, time-bound, and audited? |
| Dry-run | Do webhooks declare `sideEffects` accurately and work with server-side dry-run? |
| Observability | Do audits, metrics, redacted logs, and alerts cover policy changes? |
| Recovery | Are controlled rollback/break-glass paths ready if policy causes self-lockout? |
| Lifecycle | Are policies reviewed after upgrades, API version changes, and workload updates? |

## 22. Self-check

1. At which stage in the Kubernetes request flow does admission control run?
2. What distinct questions do authentication, authorization, and admission answer?
3. How do mutating webhooks differ from validating webhooks, and why must mutations be idempotent?
4. What levels and enforcement modes does Pod Security Admission provide?
5. Why does `ValidatingAdmissionPolicy` require both a policy and a binding?
6. What security/availability trade-off do `failurePolicy` `Fail` and `Ignore` create?
7. How can a namespace selector be neutralized if developers can edit labels?
8. Why must webhooks declare `sideEffects` accurately when dry-run and retries can invoke them?
9. Why must admission-time image verification examine digest, signature, and provenance together?
10. Which components must be protected to prevent unauthorized principals from altering admission policies?

Answering these questions enables you to inventory admission controllers as Kubernetes policy enforcement gates, distinguish RBAC from admission, design mutating/validating rules, protect webhooks, and govern exceptions. Effective admission control requires clear coverage, restricted modification rights, phased rollouts, resilient webhooks, and telemetry capable of detecting when guardrails are altered or bypassed.

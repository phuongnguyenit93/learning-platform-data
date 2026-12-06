# Environment Isolation and Access Control for Candidate Versions

In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, a candidate version is often run alongside a stable version to verify startup, readiness, load, business behavior, and compatibility before expanding traffic. However, simply adding a `test` label, creating a separate namespace, or reducing traffic to 5% is not enough to protect production. A candidate can still read real data, call internal APIs, use production secrets, or write out-of-scope data if its identity and network permissions are too broad.

Environment isolation and access control must be designed as an end-to-end security boundary: account/project/cluster, namespace and workload, service identity, RBAC/IAM, network, secrets, data, routing, and operator permissions. The level of isolation must match the trust level of the experimental code and the consequences if that code has bugs or is exploited.

This lesson guides you through selecting the appropriate isolation level, granting least privilege to candidates, protecting data and secrets, controlling access to test endpoints, coordinating CI/CD and GitOps, managing promote/rollback permissions, logging audits, and applying these controls to Kubernetes or cloud environments.

## 1. Why Isolate Candidate Environments and Permissions?

A candidate may contain new code that has not been fully verified. When running, it can:

- Read or modify production data beyond test scope.
- Accidentally trigger real payments, emails, notifications, or partner APIs.
- Publish messages to production queues or consume messages meant for other workloads.
- Access unneeded secrets, signing keys, database credentials, or cloud metadata.
- Overload shared databases, brokers, or services.
- Be called directly via preview endpoints bypassing gateway authentication.
- Have its traffic, image, or configuration altered by unauthorized users or pipelines.

The goal of isolation is to limit the **blast radius** when a candidate fails or is compromised. A candidate should only have access to resources required for the test, for the duration needed, and within the approved scope.

### 1.1. Distinguishing Test Environments and Production Canaries

Two scenarios often loosely called "test versions" carry different risks:

| Scenario | Traffic/Data | Required Permissions | Control Objective |
|---|---|---|---|
| Test/staging candidate | Synthetic or masked data; internal/test traffic | Dedicated identity, low privileges, no production write rights | Functional, integration, startup, load, and security testing |
| Pre-production preview | Traffic from authorized testers/groups; test data or approved subset | Permissions restricted by tester, route, and dependencies | Verify near-production behavior without public exposure |
| Production canary | A portion of production traffic that may process real data | Minimum production permissions aligned with the candidate's business operations | Measure real-world behavior with a bounded blast radius |

A production canary is not staging. When a candidate receives real requests, it processes production data and causes production side effects. Staging permissions cannot be assumed safe if the candidate must record orders or call a payment provider; instead, grant appropriate production permissions constrained by service, operation, tenant/cohort, and applicable quotas.

## 2. Defining Multi-Layered Security Boundaries

No single layer guarantees isolation. Boundaries can be designed across these layers:

1. **Organization/account/project/subscription:** separates billing, IAM boundaries, quotas, and cloud resources.
2. **Network/VPC/VNet:** separates subnets, routes, firewalls, private endpoints, and egress.
3. **Cluster/node pool:** separates control planes, nodes, kernels, and workloads of differing trust levels.
4. **Namespace/workload:** separates resource quotas, service accounts, policies, and lifecycles.
5. **Identity/authorization:** each workload and operator has a distinct identity and permissions.
6. **Data/secrets:** separates databases, schemas, buckets, keys, credentials, and test data.
7. **Ingress/routing:** restricts who can call preview/candidate endpoints and what traffic types the candidate receives.
8. **CI/CD/GitOps:** restricts who can build, approve, deploy, update routes, and promote.
9. **Audit/observability:** records accesses, changes, and sensitive operations.

Stronger isolation increases operational cost and complexity. Select boundaries based on your threat model, compliance needs, data sensitivity, code trust level, and risk tolerance.

### 2.1. Common Isolation Levels

| Level | Implementation | Advantages | Limitations/Risks |
|---|---|---|---|
| Same process/function, different versions | Multiple versions in the same function or runtime; alias-based routing | Low cost, fast version switching | May share configurations, identities, quotas, or resources depending on the platform |
| Same cluster, different namespaces | Separate namespaces for staging/candidate | Separates namespaced resources, quotas, and some policies | Namespaces are not absolute kernel/network boundaries; cluster-scoped resources and nodes remain shared |
| Same cluster, different node pools | Candidate runs on dedicated nodes with taints/affinity | Separates compute and reduces noisy-neighbor impact | Still shares control plane, kernel (if same node type), and some network/control resources |
| Separate clusters, same cloud account/project | Independent clusters with separate networks/IAM | Separates control planes and cluster configurations | Account/project-level permissions, quotas, or networks may still be shared |
| Separate accounts/projects/subscriptions | Separates identities, networks, quotas, billing, and resource ownership | Stronger boundary, suited for untrusted workloads or sensitive data | Higher governance, connectivity, and synchronization complexity |

Namespaces help with governance and policy, but should not be treated as a sandbox against malicious workloads. For untrusted code, high-compliance workloads, or strong tenant isolation requirements, consider separate clusters/accounts, node isolation, and runtime hardening.

## 3. Principles of Least Privilege

A candidate needs the minimum permissions required to complete tests or handle its allocated traffic share. Apply these principles:

- **Deny by default:** access is denied unless explicitly granted.
- **Least privilege:** grant only required actions/resources, avoiding `*` unless mandatory.
- **Separate identities:** stable, candidate, CI deployer, and human operators each have distinct identities where architecture permits.
- **Short-lived access:** use short-lived tokens/credentials with automatic rotation.
- **Environment-scoped:** staging identities must not inherit production permissions.
- **Resource-scoped:** restrict to specific ARNs/resource IDs, namespaces, databases/schemas, buckets, or topics.
- **Operation-scoped:** separate read, write, delete, publish, consume, admin, and key-use actions.
- **Auditable:** sensitive permissions and permission changes carry an owner, justification, and audit events.
- **Revocable:** candidate identities or routes can be revoked without affecting stable.

Do not share a single admin credential between stable and candidate simply to ease configuration. If both versions share a role, verify whether that role grants more permissions than the candidate needs; split workloads or narrow policies whenever possible.

## 4. Isolating Kubernetes Namespaces, ServiceAccounts, and RBAC

### 4.1. Creating Dedicated Namespaces

You can create a dedicated namespace for preview or candidate workloads:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: checkout-preview
  labels:
    environment: preview
    app.kubernetes.io/part-of: checkout
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Namespaces help constrain many namespaced resources and serve as the anchor for quotas, network policies, RBAC, and admission policies. Pod Security Admission labels require cluster support and proper configuration; namespace labels alone do not replace the full Pod security context.

### 4.2. Dedicated ServiceAccount for the Candidate

Each workload should use an appropriate service identity. If the application does not need to call the Kubernetes API, disable automatic token mounting:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-candidate
  namespace: checkout-preview
automountServiceAccountToken: false
```

If Kubernetes API calls are needed, grant only specific permissions. For example, allowing the candidate to read only a single ConfigMap in its namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-candidate-config-reader
  namespace: checkout-preview
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["checkout-preview-config"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-candidate-config-reader
  namespace: checkout-preview
subjects:
  - kind: ServiceAccount
    name: checkout-candidate
    namespace: checkout-preview
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: checkout-candidate-config-reader
```

RoleBindings grant permissions solely within the corresponding namespace. Avoid assigning `cluster-admin`, `edit`, or `admin` to application service accounts. Secret read access should also be granted separately and scoped to exact secret names if the app truly needs Kubernetes Secret API access.

### 4.3. Separating Operator and Deployer Permissions

Developers may need to view candidate logs without needing to read Secrets or modify production Services. A CI deployer may update Deployments in a preview namespace without having permission to edit ClusterRoles, admission policies, or production namespaces.

| Identity | Appropriate Permissions | Should Not Have by Default |
|---|---|---|
| Developer/tester | View Pod status, logs, and authorized test endpoints | Read Secrets, exec into production Pods, modify production traffic |
| Preview deployer | Create/update resources in designated preview namespace | `cluster-admin`, permissions on production namespaces |
| Production approver | Approve promotions per policy | Sharing credentials with runtime workloads |
| Runtime candidate | Access specifically granted dependencies | Kubernetes administration rights or cross-namespace access |
| Auditor | Read audit/release records | Modify workloads, secrets, or decision history |

## 5. Network Isolation and Egress Control

A candidate must not be allowed to connect to every internal address merely because it runs in the VPC or cluster. Apply deny-by-default network policies/firewalls, then open only necessary flows.

In Kubernetes, `NetworkPolicy` requires a CNI that supports enforcement. The following example blocks ingress/egress by default for Pods in the `checkout-preview` namespace; additional policies then open specific flows:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: checkout-preview
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Example allowing traffic only from the preview gateway on port 8080 and egress to DNS plus a labeled service dependency. Adjust selectors, namespaces, and ports to match your cluster:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-candidate-allow-listed-flows
  namespace: checkout-preview
spec:
  podSelector:
    matchLabels:
      app: checkout-api
      track: candidate
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              name: preview-gateway
          podSelector:
            matchLabels:
              app: gateway
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - namespaceSelector:
            matchLabels:
              name: checkout-dependencies
          podSelector:
            matchLabels:
              app: checkout-test-db
      ports:
        - protocol: TCP
          port: 5432
```

This example illustrates structure; some CNIs handle DNS, namespace labels, or policy composition differently. Verify enforcement via connectivity tests. Standard Kubernetes `NetworkPolicy` does not provide full FQDN egress or Layer 7 controls; use firewalls, service meshes, or egress gateways when external hostnames/APIs must be constrained.

### 5.1. Egress Is Often More Critical Than Ingress

An exposed candidate endpoint is risky, yet a candidate with broad egress can reach metadata endpoints, production databases, or partner APIs. Explicitly define:

- Required DNS resolvers and internal endpoints.
- Dedicated test databases/brokers.
- Partner mocks or sandboxes.
- Required secret manager/KMS endpoints.
- Telemetry collectors.
- Prohibited destinations, especially production control planes or unnecessary metadata endpoints.

Do not allow `0.0.0.0/0` egress simply for quick testing when an explicit destination list can be used. If internet package downloads are needed, run them during the build stage or through a policy-enforcing proxy; runtime candidates rarely need arbitrary dependency downloads.

## 6. Separating Secrets, Credentials, and Workload Identities

A candidate should not share database passwords, API keys, signing keys, or cloud roles with production stable if it does not require equivalent permissions.

### 6.1. Environment-Scoped Secrets

- Staging uses separate databases/brokers/buckets or masked data.
- Preview uses secrets scoped to the preview environment with a TTL.
- Production canary receives only the minimum production secrets needed for the business functions it serves.
- Never bake secrets into container images, source code, ConfigMaps, or build logs.
- Never copy production secrets to staging to "mirror reality."

Retrieve secrets from a secret manager or via workload identity; avoid storing secret values directly in Git. If GitOps uses encrypted secrets, control who can decrypt them and where decryption keys reside.

### 6.2. Workload Identity Over Static Credentials

In the cloud, prefer federated workload identity, IAM role/service account bindings, or managed identities over long-lived access keys. Constrain trust policies by:

- Cluster/account/project and namespace.
- Kubernetes ServiceAccount or workload identity subject.
- Specific environment/namespace.
- Valid audience and token issuer.
- Roles carrying only required actions/resources.

Do not allow a candidate to assume a role based solely on a guessable service name if another workload could spoof the subject. Verify trust relationships, issuers, audiences, and subject conditions precisely.

### 6.3. Permissions on Signing/Encryption Keys

Candidates usually only need to invoke specific operations through a service or KMS key, not export private keys. Separate permissions:

- Verify public signatures vs. sign with private keys.
- Encrypt vs. decrypt.
- Generate data keys vs. administer key policies.
- Use keys vs. rotate/delete keys.

Do not grant `kms:*`, `secretsmanager:*`, or account-wide equivalents when only reading one secret or calling `Decrypt` on a designated key is needed.

## 7. Protecting Data and Candidate Side Effects

### 7.1. Prefer Synthetic or Masked Data

Staging/preview should use synthetic data, masked data, or approved datasets. When copying production data for testing:

- Strip or replace PII, tokens, credentials, and sensitive data.
- Preserve relational consistency where linked test data is needed.
- Restrict who can access the dataset.
- Set retention/TTLs and delete copies after testing.
- Record data lineage, snapshot timestamps, and masking methods.
- Prevent the candidate from writing back to production systems.

Masking must avoid preserving identifiable or inferable values. Simple hashing of emails/phone numbers is not always sufficient when the value domain is small and reversible.

### 7.2. Mocks and Sandboxes for Side Effects

During tests, point payments, emails, SMS, shipments, webhooks, and notifications to sandboxes/mocks. If real production integration must be tested, constrain it by test accounts/merchants/tenants, nominal test amounts, destination allowlists, and separate idempotency keys.

Candidates must be protected from accidentally:

- Capturing real payments.
- Sending emails/SMS to real customers.
- Creating real shipments or refunds.
- Publishing messages to production topics.
- Calling out-of-scope partner webhooks.

### 7.3. Production Canaries and Write Permissions

When a candidate receives production traffic, not all side effects can remain mocked. Restrict permissions by business operation—for example, allowing the candidate to write only to tables/fields needed for the release, publish compatible event versions, or invoke approved payment operations. If permissions cannot be safely separated, shrink the canary scope or test in an isolated environment first.

## 8. Controlling Access to Candidate Endpoints

Preview endpoints must not become a backdoor bypassing production authentication/authorization.

Common controls:

- Internal ingress or private load balancers for internal testers.
- SSO/OIDC authentication and group-based authorization.
- mTLS/service identity for service-to-service previews.
- VPN/IP allowlists or identity-aware proxies where appropriate.
- Short-lived test tokens with dedicated audiences/scopes.
- Rate limits, request size limits, and quotas to prevent abuse.
- Avoid publishing preview URLs in public DNS/routes unless required.
- Clearly separate host/path or route identifiers to avoid confusion with stable.

If using headers such as `X-Preview-Version`, the gateway must authenticate callers and overwrite client-supplied headers. Never let public users select versions via unvalidated headers.

### 8.1. Canary Routing Does Not Replace Authorization

Weighted routing determines which version receives a request; it does not determine whether the caller is authorized to access that data or operation. The candidate must enforce authentication/authorization at least as strictly as stable. Never disable auth to lower canary latency.

If only internal testers should reach the candidate, use a dedicated route with its own auth policy and exclude it from public traffic splits. If the candidate receives 5% of production traffic, those requests must still pass production authorization and data policies.

## 9. CI/CD and GitOps: Who Can Build, Deploy, and Promote?

Pipelines must separate permissions by stage:

| Role | Permitted | Must Be Restricted |
|---|---|---|
| Build identity | Build artifacts, sign provenance, push images to authorized registries | Cannot self-grant production IAM roles or modify runtime policies |
| Preview deployer | Deploy to preview namespaces/accounts | Cannot deploy to production or read production secrets |
| Test runner | Call preview endpoints, run tests, read telemetry | Cannot modify deployments, secrets, or routes |
| Production promoter | Update desired state/aliases/traffic after approval | Cannot modify source artifacts or bypass gates |
| Security approver | Approve scoped policies/exceptions | Cannot use candidate runtime credentials |
| Auditor | Read release records, policies, and audit events | Cannot modify events or workloads |

### 9.1. Promoting the Exact Tested Artifact

Build a single artifact with an immutable digest, test that exact artifact in preview, and promote that exact digest through staging/canary/production. Never rebuild from the same tag or branch and assume the binary is identical.

Release records should link:

- Source commit and build ID.
- Artifact digest and provenance/signature.
- Config/manifest revision.
- Test environment and security scan results.
- Deploying identity and approving identity.
- Candidate scope, traffic weight, and promotion timestamp.

### 9.2. GitOps Permission Boundaries

GitOps controllers should hold permissions only for their assigned clusters/namespaces and repository paths. Separate repos/paths or controller identities between preview and production when risk warrants it. Branch protection, CODEOWNERS, or approval policies must prevent a single contributor from modifying production manifests alongside candidate code.

Do not grant permissions to edit `ClusterRole`, production `NetworkPolicy`, admission policies, or secret stores merely because a pipeline needs to update a Deployment. Use resource allowlists and policy-as-code to constrain modifiable resource types and fields.

## 10. Controls by Deployment Strategy

| Strategy | Primary Isolation Risk | Required Controls |
|---|---|---|
| Recreate | Old workload stops; candidate may become the sole workload before full validation | Verify artifacts, identities, secrets, and network policies before cutover; maintain a restore plan |
| Rolling Update | Stable and candidate run within the same Deployment/selector; may share ServiceAccount and Secrets | If differing permissions are required, separate workload identities/Deployments; monitor mixed versions and compatibility |
| Blue-Green | Two environments coexist; Green may share production data/secret access with Blue | Dedicated Green identity/config; approved route cutover; test data and permissions before opening traffic |
| Canary | Candidate receives live production traffic; may process real data and cause real side effects | Operation-level least privilege, traffic caps, parity auth with stable, per-version guardrails, and kill switch |

### 10.1. Rolling Updates Do Not Automatically Isolate Revision Identities

Within a single Kubernetes Deployment, ReplicaSet revisions normally inherit the Deployment's Pod template. If that template specifies one ServiceAccount and the same secret references, old and new Pods share identical permissions. Changing only the container image does not lower the candidate's privileges.

If the candidate needs distinct permissions, use a separate Deployment with its own ServiceAccount, policies, and config; this also improves per-version routing and metrics. In that setup, design Service selectors and traffic splits carefully to avoid accidentally routing all traffic to the candidate.

### 10.2. Blue-Green Requires Checking Both Environments' Permissions

Blue and Green often share a database or external services. If Green has write access equivalent to Blue, bugs in Green can corrupt production data even before cutover via synthetic or background traffic. If Green is meant to test only against isolated data, verify its permissions and connections cannot accidentally write to Blue's database.

### 10.3. Canary Must Bound Side Effects Beyond Exposure Share

Lowering traffic to 1% does not mean 1% risk. A single candidate request can trigger a major financial transaction, delete data, or emit cascading events. Assess risk per operation, not solely by traffic percentage.

## 11. Kubernetes Example: Preview Workload with Dedicated Identity and Network

A preview setup may include a `Namespace`, `ServiceAccount`, `ResourceQuota`, `LimitRange`, and `NetworkPolicy`. The following illustrates part of the policy; adapt it to your actual CNI, cluster, and workload.

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: preview-budget
  namespace: checkout-preview
spec:
  hard:
    requests.cpu: "4"
    requests.memory: 8Gi
    limits.cpu: "8"
    limits.memory: 16Gi
    pods: "20"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: preview-defaults
  namespace: checkout-preview
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-candidate
  namespace: checkout-preview
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-candidate
  namespace: checkout-preview
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-candidate
  template:
    metadata:
      labels:
        app: checkout-candidate
        track: candidate
    spec:
      serviceAccountName: checkout-candidate
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/checkout-api@sha256:0123456789abcdef
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          ports:
            - name: http
              containerPort: 8080
```

`ResourceQuota` bounds consumption in the preview namespace; it is not a security boundary replacing IAM or network controls. Pod security context lowers process privileges inside the container; it does not replace node isolation or runtime sandboxing when executing untrusted code.

## 12. Cloud Example: Dedicated Identity for the Candidate

In the cloud, you can use a dedicated account/project/subscription for staging and a distinct workload identity for the candidate. Policies should bind the principal to the specific workload, granting access only to preview secrets and test databases.

Illustrative pseudopolicy:

```yaml
identity:
  name: checkout-candidate-runtime
  trust:
    issuer: https://cluster.example.internal
    subject: system:serviceaccount:checkout-preview:checkout-candidate
    audience: cloud-workload-identity
  permissions:
    - action: secrets.read
      resource: secret://preview/checkout/db-credential
    - action: database.connect
      resource: database://preview/checkout
    - action: telemetry.write
      resource: telemetry://preview/checkout
  deny:
    - action: secrets.read
      resource: secret://production/*
    - action: database.write
      resource: database://production/*
    - action: iam.admin
      resource: "*"
```

This pseudoconfiguration demonstrates the principles; real IAM syntax depends on your cloud provider. In production policies, use exact ARNs/resource IDs, condition keys, and platform principal formats. Explicit denies operate according to the IAM provider's semantics; verify policy evaluation end-to-end.

### 12.1. When a Candidate Needs Read-Only Production Access

Some tests require reading approved production data without writing. Grant a dedicated role with read-only permissions on specific views/tables/buckets, while also:

- Using read-only replicas/endpoints where consistency permits.
- Masking or tokenizing sensitive fields before the candidate receives data.
- Enforcing row/tenant scoping if supported by the database.
- Auditing queries/accesses and setting quotas/rate limits.
- Blocking writes at both IAM and database privilege layers rather than relying solely on code.

If a candidate requires write access in production for a canary, treat it as true production authority. Use operation-specific permissions, idempotency, auditing, and rollback/compensation plans; never assume "effectively read-only" because traffic is small.

## 13. Managing Permissions Across the Candidate Lifecycle

Candidate permissions should be granted and revoked according to release stage:

1. **Build:** CI build identity builds artifacts and provenance; needs no production runtime secrets.
2. **Preview deploy:** preview deployer updates the preview namespace/account; candidate runtime receives the preview identity.
3. **Test:** test runner calls preview endpoints and reads telemetry; cannot read secrets or modify workloads unnecessarily.
4. **Approval:** approver verifies tests, scans, scope, and release record.
5. **Production canary:** grant minimum production identity needed for permitted operations; open traffic within caps.
6. **Promote:** update routing and configuration via approved pipeline/GitOps; never swap artifact digests outside the process.
7. **Complete:** candidate becomes stable per release process; revoke preview-only credentials and temporary routes.
8. **Abort/rollback:** shift traffic back to a safe state if compatible; revoke candidate access on incident.
9. **Cleanup:** remove ephemeral namespaces, environments, test data, and temporary secrets per TTL; retain audit records per retention rules.

### 13.1. Temporary Permissions Must Have a TTL

Temporary privilege escalations require:

- An accountable owner.
- A justification and ticket/release ID.
- Specific resources/actions.
- Start and expiration times.
- An approver commensurate with the risk level.
- Auditing and alerts before expiration.
- Automatic revocation or revocation verification.

Never let preview roles with production permissions linger indefinitely after a release ends.

## 14. Observing and Auditing Security Controls

Monitor both workload behavior and permission changes:

| Signal | What to Detect |
|---|---|
| Kubernetes API audit | Candidate or operator calling APIs beyond expected permissions |
| IAM/Cloud audit | Anomalous role assumptions, secret accesses, key usage, or policy changes |
| Network flow logs | Egress to databases, metadata endpoints, or APIs outside the allowlist |
| Secret access events | Candidate reading production secrets or out-of-scope secrets |
| Authentication/authorization failures | Unauthorized callers attempting to reach preview/candidate |
| Runtime security events | Privilege escalation, anomalous shells/processes, out-of-policy file writes |
| Deployment/config drift | Workload running an image, ServiceAccount, network policy, or config diverging from the release record |
| Data access audit | Candidate reading/writing datasets or tenants out of scope |
| Temporary grant expiry | Temporary roles, tokens, or routes remaining unrevoked |

Metrics should carry controlled-cardinality attributes such as environment, workload identity, namespace, release ID, and action category. Never log secret values or tokens.

## 15. Pre-Traffic Verification Procedure for Candidates

Before a candidate receives traffic from testers or production:

1. Verify image digest/provenance and scan results against policy.
2. Confirm namespace/account/cluster match the intended environment.
3. Verify ServiceAccount/workload identity and effective permissions via policy simulation or access tests.
4. Verify the candidate cannot read out-of-scope production secrets.
5. Inspect NetworkPolicy/firewalls and test connectivity to both allowed and forbidden destinations.
6. Confirm databases, brokers, buckets, and API endpoints point to the right environment.
7. Verify test data is masked/synthetic and side effects use sandboxes.
8. Confirm preview endpoints enforce auth, rate limits, and route scoping.
9. Verify telemetry includes version, caller group, region, and release ID.
10. Run smoke tests, negative authorization tests, and egress tests.
11. Open traffic incrementally at checkpoints only after approvers/policy gates pass.

Negative tests are crucial: prove not only that the candidate can read required resources, but also that it is denied when accessing out-of-scope secrets, databases, namespaces, or APIs.

## 16. Practical Example: Checkout Candidate in Preview and Production Canary

Suppose `checkout-api:v2.5.0` is being verified prior to full release. Stable `v2.4.3` is serving production. The candidate needs to read the database, publish order events, and call the payment provider.

**Step 1 — Preview isolation.** Create namespace `checkout-preview`, ServiceAccount `checkout-candidate`, quotas, and a dedicated NetworkPolicy. The candidate connects to a test database/broker, payment sandbox, and preview secrets. The CI deployer is restricted to this namespace.

**Step 2 — Negative security tests.** Verify the candidate can read preview secrets yet is denied production secrets; can connect to the test database yet cannot connect to the production database; and accepts ingress solely from the preview gateway.

**Step 3 — Functional/load tests.** Run smoke, readiness, ramp-up, and sustained load tests. Record artifact digest, test reports, error rates, latency, dependency calls, and caller groups.

**Step 4 — Approval.** The approver inspects provenance, scans, access test results, data handling, network egress, and the release record. If passing, generate the production rollout plan.

**Step 5 — Production canary identity.** The production candidate uses a dedicated workload identity authorized to connect to the production database and publish only to the designated order topic; it cannot administer IAM or read unrelated secrets. Payment operations are granted only as needed with idempotency enforced.

**Step 6 — Small traffic opening.** The router sends 1% of production traffic to the candidate. Authentication/authorization remain fully enforced. Dashboards track errors, latency, payment outcomes, duplicate events, database access, and egress by version.

**Step 7 — Decision.** If guardrails pass, increase traffic by checkpoint. If the candidate attempts to read an out-of-scope secret or write to the wrong topic, halt promotion and handle it as a security incident; do not merely reduce traffic and ignore out-of-scope access.

**Step 8 — Completion/cleanup.** When promoted, revoke preview routes and temporary secrets; transfer production workload ownership per procedure. If aborted, route traffic back to stable when compatible, revoke the candidate identity, and preserve audit evidence.

## 17. Anti-Patterns to Avoid

- **Changing only the namespace and assuming safety:** namespaces do not isolate nodes, networks, cloud IAM, or cluster-scoped resources.
- **Sharing ServiceAccounts:** gives untrusted new code the same privileges as stable.
- **Using production secrets in staging:** exposes real credentials in weaker-controlled environments.
- **Allowing wide-open network egress:** allows candidates to reach metadata endpoints, production databases, or external APIs.
- **Using unmasked production data:** increases risk of exposing PII and sensitive records.
- **Exposing unauthenticated public preview endpoints:** creates a bypass path into unreleased code.
- **Relying on traffic percentages to limit permissions:** even a small volume of requests can cause severe side effects.
- **Granting `cluster-admin` to CI deployers:** a compromised pipeline can alter any workload or policy.
- **Sharing key-administration roles across candidate and stable:** test code could sign/decrypt or delete keys unnecessarily.
- **Skipping negative permission tests:** testing only allowed access without verifying denied access.
- **Leaving temporary permissions unexpired:** test roles/routes/secrets persisting post-release.
- **Rebuilding artifacts on promotion:** production ends up running a binary different from what was tested.

## 18. Environment Isolation and Access Control Checklist

### Environment Boundaries

- [ ] Determine whether the candidate is staging/preview or a production canary.
- [ ] Select account/project/cluster/namespace boundaries per threat model.
- [ ] Namespace has explicit quotas, policies, and ownership.
- [ ] Stronger node/runtime isolation considered for untrusted workloads.
- [ ] Network ingress/egress are deny-by-default with tested enforcement.

### Identity and Permissions

- [ ] Stable, candidate, CI deployer, test runner, and operators have appropriate separate identities.
- [ ] ServiceAccounts disable automatic token mounting when Kubernetes API access is unneeded.
- [ ] RBAC/IAM grants specific actions/resources only; no broad admin roles.
- [ ] Workload identity trusts bind exact issuer, subject, audience, and environment.
- [ ] Secret/key permissions separate read/sign/decrypt/admin and are audited.
- [ ] Temporary permissions carry an owner, approval, TTL, and revocation mechanism.

### Data, Secrets, and Network

- [ ] Staging/preview uses synthetic or masked data.
- [ ] Staging/preview secrets are separated from production.
- [ ] Databases, brokers, buckets, and API endpoints match the target environment.
- [ ] Side effects use sandboxes/mocks or explicit business limits.
- [ ] Candidate egress is restricted to approved dependencies.
- [ ] Preview endpoints enforce authentication, authorization, rate limits, and route scoping.

### CI/CD, Promotion, and Auditing

- [ ] Artifact digests/provenance are immutable and promoted from the exact tested build.
- [ ] CI deployers have permissions strictly for their target environment/resources.
- [ ] Production promotions require approvals and quality/security gates.
- [ ] Negative authorization and egress tests have been executed.
- [ ] Audits log actor, action, resource, release ID, and timestamp.
- [ ] Alerts exist for secret access, IAM changes, policy drift, and anomalous egress.
- [ ] Cleanup revokes preview credentials/routes/data according to TTL.

Isolating candidate environments and access rights limits the impact when experimental code fails or is compromised. Clearly identify whether a candidate runs in staging, preview, or production canary; choose matching isolation boundaries; grant dedicated least-privilege identities; separate secrets, data, and networks; protect endpoints; and verify both allowed and denied paths before opening traffic. For production canaries, preserve full authentication/authorization and scope permissions tightly by business operation, because even small traffic shares create real production side effects.

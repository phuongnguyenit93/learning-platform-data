# Managing Workload Identity and Short-Lived Credentials Where Appropriate

> **Chapter:** Identity and Access  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** An Internal Developer Platform (IDP) helps developers self-create services, provision resources, and deploy via the service catalog, templates, self-service APIs, and paved roads. The platform contains many workloads including controllers, adapters, runners, GitOps agents, service runtimes, and automations. Every workload requires a verifiable identity, duty-scoped permissions, and short-lived credentials issued just in time.

## 1. The problem: workloads need to call APIs without carrying long-lived admin keys

A database provisioner running in Kubernetes needs to call cloud APIs to create a managed database. The old setup stores a long-lived access key in a Kubernetes Secret, mounts it into the container, and shares it across multiple namespaces. A GitOps runner also needs to deploy workloads, so the platform team copies that same key over to the runner.

Before long, no one is sure:
- Which workloads are using the key.
- Which accounts or projects the key can touch.
- Whether the key was copied into images, logs, or local laptops.
- Who owns rotating and revoking it.
- What an attacker can do if the runner is compromised.
- How to distinguish database adapter API calls from GitOps runner calls.

**Workload identity** gives a running process, service, or workload instance an identity that other systems can verify. A **short-lived credential** is a credential with a short lifetime issued under specific trust and scope, shrinking the exploitation window if leaked.

These two concepts relate closely yet differ: identity answers “which workload is this?”; authorization answers “what may this workload do?”; credentials are the proof or bearer material used to call a system. A valid workload identity never automatically carries admin privileges.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish human identities, workload identities, service accounts, and provider principals.
2. Design trust domains and federation to replace long-lived static credentials.
3. Apply OIDC federation, STS, Kubernetes projected service account tokens, and SPIFFE/SPIRE where appropriate.
4. Constrain tokens by issuer, subject, audience, tenant, workload attributes, and lifetime.
5. Issue short-lived credentials scoped by adapter, capability, operation, and resource.
6. Design credential brokers, rotation, revocation, and fallbacks for legacy systems.
7. Protect workload identities from spoofing, token theft, confused deputy, and privilege escalation.
8. Test effective permissions, token audiences, expirations, and revocation behavior.
9. Measure credential lifetimes, federation success, identity drift, and developer experience.

## 2. What is workload identity?

Workload identity is the identity assigned to a running workload or a specific execution context. Workloads include:

- Service runtimes like `invoice-api`.
- Kubernetes controllers or operators.
- Terraform/OpenTofu runners.
- CI/CD jobs or GitOps controllers.
- Database/network/secret adapters.
- Scheduled jobs, migration tasks, or recovery workers.
- Internal APIs or automation agents.

A workload identity should establish **which workload, in which trust domain, managed by whom, running where, and proven by which mechanism**.

Logical identifier examples:

~~~text
spiffe://platform.example/ns/billing/sa/invoice-api
spiffe://platform.example/ns/platform/sa/db-provisioner
https://ci.example/issuer/repository/billing/invoice-api/ref/refs/heads/main
cloud://org/project/billing-staging/workload/db-provisioner
~~~

These strings are illustrative identifiers only. Exact syntax and semantics depend on the identity system. Never invent a URI-like string and assume a trust provider has verified it.

### Identity should stay stable at workload level, not necessarily pod level

Pods get recreated, IPs change, and nodes shift. Binding policies to IPs or ephemeral pod names breaks identity on reschedules or invites spoofing. Base identity on service accounts, namespaces, deployment identities, workload pools, or attested attributes.

For short-lived jobs, identity may bind to a specific pipeline/job execution. For long-running services, identity can stay stable at the service level while each credential or session remains short-lived.

## 3. Distinguishing identity, authentication, authorization, and credentials

| Concept | Question | Example |
|---|---|---|
| **Identity** | Which workload is being referenced? | `db-provisioner` in namespace `platform` |
| **Authentication** | What proof verifies that workload? | OIDC token, mTLS certificate, node/pod attestation |
| **Authorization** | Which actions may the workload perform? | Create staging DB for an approved operation |
| **Credential** | What material proves identity or calls APIs? | Short-lived JWT, X.509 SVID, cloud STS session |
| **Trust policy** | Who is allowed to prove this identity? | Allowlisted issuer, subject, and claims |
| **Execution profile** | Which backend permissions issue for the operation? | `db-staging-provisioner` |
| **Attestation** | What proves the workload runs in a trusted environment? | Namespace, service account, image digest, runner pool |

A valid token can authenticate a workload yet still fail authorization to call an API. Conversely, an IAM role policy may look narrow while an overly broad trust policy lets an attacker's workload assume that role.

**Authentication does not replace authorization; workload identity does not replace permission policies.**

## 4. Principal types in an Internal Developer Platform

An IDP must separate human, workload, and provider principals. Lumping them into one shared service account obscures auditing and revocation.

| Principal | Example | Responsibility |
|---|---|---|
| Human principal | Developer, service owner, approver | Request, approve, govern per user rights |
| Platform API identity | Portal backend | Service-to-service auth and request coordination |
| Adapter identity | `db-provisioner`, `network-provisioner` | Execute assigned capabilities |
| Runtime identity | `invoice-api` workload | Access dependencies while application runs |
| CI identity | GitHub/GitLab/CI job workload | Build, publish, or deploy per pipeline |
| GitOps identity | Reconciler/controller | Sync desired state into clusters |
| Recovery identity | Incident recovery worker | Recover within incident scope |
| Provider principal | Cloud role/session or Kubernetes subject | Identity observed by backend resource servers |

### Never use personal identities as automation identities

A pipeline running under a developer's PAT ties operations to an individual's employment lifecycle, blurs attribution, and breaks when they depart. Use workload identities owned by teams/services with explicit scopes and separate audits.

### Never reuse one identity across unrelated responsibilities

The database provisioner and `invoice-api` runtime hold different trust levels, rights, and blast radii. Separating identities prevents the runtime app from creating databases and prevents the provisioner from reading application data by default.

## 5. Trust domains and federation

A trust domain is a boundary within which a system defines identities, issues assertions/certificates, and governs trust. Federation lets one system accept identity proofs from another trust domain under configured rules.

Examples:
- A Kubernetes cluster issues projected service account tokens.
- A CI provider issues OIDC tokens for jobs.
- SPIRE issues X.509/JWT SVIDs to attested workloads.
- Cloud STS exchanges assertions for temporary cloud credentials.

### Federation flow

~~~mermaid
sequenceDiagram
    participant W as Workload
    participant I as Identity issuer
    participant B as Credential broker / STS
    participant R as Resource API
    W->>I: Request workload assertion
    I-->>W: Signed identity token or SVID
    W->>B: Present assertion + operation context
    B->>B: Validate issuer, subject, audience, claims, policy
    B-->>W: Short-lived downstream credential
    W->>R: Call API with scoped credential
    R-->>W: Authorized result or deny
~~~

Federation eliminates static secrets yet does not remove trust boundaries. If an issuer trust policy accepts any repository, any namespace, or any service account, an attacker can mint credentials using their own workload.

### Trust only configured issuers

- Pin issuer URLs and trust anchors.
- Validate signatures, algorithms, and key rotations per issuer metadata.
- Check issuer, audience, subject, and expiration.
- Constrain tenant, repository, namespace, service account, or environment.
- Never accept a caller-supplied issuer URL and fetch keys from it dynamically.
- Handle issuer key rotations and outages by policy—never disable signature verification as a temporary workaround.

## 6. OIDC tokens for workloads: issuer, subject, and audience

OIDC ID tokens or JWT assertions carry claims describing a workload. Under federation, relying parties must verify tokens per protocol and trust configuration.

### Key claims

| Claim | Meaning | Verification |
|---|---|---|
| `iss` | Token-issuing authority | Must match trusted issuer |
| `sub` | Workload subject | Match exact workload identity or pattern |
| `aud` | Target audience/resource | Must match designated broker or STS |
| `exp` | Expiration | Token is not expired |
| `iat` / `nbf` | Issued-at / not-before | Valid within clock skew policy |
| `jti` | Token ID if present | Can support replay detection |
| `azp` / client identity | Authorized party/client per profile | Validate per issuer semantics |
| Custom claims | Repo, ref, namespace, environment | Trust only when issuer authenticates them |

Not every issuer emits every claim. Never assume custom claims exist or share identical semantics across CI systems or IdPs.

### Audience is a vital boundary

Tokens meant for the credential broker must not work directly on another application API. Relying parties must enforce audience validation; validly signed tokens targeting another audience must fail.

### Subjects must not be overly broad

Subjects like `system:serviceaccount:*:*` or `repo:*/*` trust far too many workloads. Use tight allowlists/patterns plus conditional claims. Avoid matching only a repository while ignoring branch/ref/environment when protecting production deployments.

## 7. Kubernetes workload identity and projected service account tokens

In Kubernetes, Pods typically use a ServiceAccount as their identity. Modern ServiceAccount tokens are issued via `TokenRequest`/projected volumes with explicit audiences and expirations.

### Basic flow

1. Pod declares a `ServiceAccount`.
2. Kubelet requests a projected token for the configured audience.
3. The token mounts into the Pod with platform-managed expiration and rotation.
4. The workload presents the token to the API server or permitted federation endpoint.
5. Relying parties verify issuer, audience, subject, and eligibility.
6. The workload receives short-lived downstream credentials if policy permits.

### Projected token volume example

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: db-provisioner
  namespace: platform
spec:
  serviceAccountName: db-provisioner
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example/platform/db-provisioner:v3
      volumeMounts:
        - name: workload-token
          mountPath: /var/run/secrets/workload
          readOnly: true
  volumes:
    - name: workload-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: credential-broker
              expirationSeconds: 600
~~~

Verify Kubernetes version, issuer configuration, and the exact audience accepted by your broker. Setting `automountServiceAccountToken: false` prevents every container from receiving default tokens; mount tokens only where needed.

### ServiceAccounts do not automatically confer cloud rights

Kubernetes RBAC and cloud IAM are separate layers. A Pod ServiceAccount proves only a Kubernetes principal; cloud providers need explicit federation trust mappings to exchange that token for a cloud role/session. Never grant cluster-admin just so a workload can call cloud STS.

### Avoid long-lived tokens in Secrets

Never create legacy long-lived ServiceAccount token Secrets for new workloads when projected short-lived tokens suffice. Where legacy systems require them, document owner, scope, rotation plan, storage controls, and migration deadline.

## 8. Cloud STS and short-lived role assumption

Security Token Service (STS) or equivalents exchange workload assertions/trust proofs for temporary provider credentials—typically short-lived access tokens/keys, session tokens, or certificates depending on the provider.

### Flow pattern

- Workload retrieves an OIDC assertion from its runtime/CI issuer.
- Workload sends the assertion to the STS/federation endpoint.
- STS checks trust policy, issuer, subject, audience, and conditions.
- STS issues session credentials with configured TTL and role permissions.
- Workload calls APIs within the validity window.
- Credentials expire; subsequent work re-federates.

### Trust policies and permission policies are two different things

- **Trust policy:** which principal/issuer may assume the role.
- **Permission policy:** which actions/resources the role session may call.
- **Session policy/conditions:** further narrows privileges where provider supports.
- **Organization guardrails:** outer boundaries at account/project/organization level.

A role with narrow permissions yet an overly permissive trust policy accepting any workload from an issuer can be assumed by untrusted workloads. Accurate trust paired with wildcard permissions remains overly broad.

### Session tags and role attributes

Some providers allow passing session tags or attributes. Rely only on attributes the provider validates and the policy engine actually enforces. Never treat workload-supplied tags as proof of tenant or resource ownership if the trust path fails to constrain those claims.

## 9. CI/CD workload identity: binding repo, ref, and environment

CI jobs frequently read source, build artifacts, push images, or deploy. Avoid storing long-lived cloud keys in CI variables when providers support OIDC federation.

### Trust conditions to verify

- Issuer matches the approved CI provider/tenant.
- Exact repository/project ID—avoid matching mutable names alone.
- Ref/branch/tag aligns with workflow rules.
- Protected environment or deployment context for production.
- Trusted workflow identity/file or reusable workflow source.
- Appropriate actor/event type; external forks/PRs must never obtain production credentials.
- Audience targets the exact STS or broker.
- TTL suffices for the job without lingering unnecessarily.

### Example permission split

| Pipeline | Appropriate permissions |
|---|---|
| Fork pull request | Build/test with zero production secrets |
| Main branch CI | Build and publish artifacts per repo scope |
| Staging deploy | Assume staging deploy role |
| Production deploy | Protected environment, approvals, narrow prod role |
| Release automation | Publish signed releases within artifact/repo scope |

### Never confuse the triggering user with the workload principal

A CI token proves the workflow/job. Whoever clicked deploy or authored the commit can be recorded as provenance, yet is not automatically the principal authenticated by the cloud provider. Audits should retain both human actors (when present) and the workload subject.

## 10. SPIFFE/SPIRE: identifying workloads with SVIDs

SPIFFE standardizes unified workload identity via SPIFFE IDs; an SVID (SPIFFE Verifiable Identity Document) is the identity proof, typically an X.509 SVID or JWT-SVID. SPIRE is an implementation handling workload attestation and SVID issuance.

### Components

- **Trust domain:** authority namespace for SPIFFE IDs.
- **SPIFFE ID:** workload identifier, e.g., `spiffe://platform.example/ns/billing/sa/invoice-api`.
- **Workload API:** local interface where workloads retrieve SVIDs and trust bundles.
- **Node attestor:** verifies host/node identity.
- **Workload attestor:** verifies process/workload attributes.
- **Registration entry:** policy binding workload selectors to SPIFFE IDs and TTLs.
- **Trust bundle:** public trust material used to verify SVIDs.

### When is it helpful?

- Many services require mTLS service-to-service authentication.
- Workloads span multiple clusters or environments.
- Teams want to eliminate manually managed long-lived certificates/keys.
- Consistent identity is needed across Kubernetes, VMs, and mixed compute.
- Short-lived X.509 certificates are needed for meshes or internal APIs.

### Attestation does not automatically grant authorization

SPIRE verifies a workload matches selectors and issues an SVID. Resource servers still decide which SPIFFE IDs may call which endpoints or actions. A valid SVID never implies access to every service in the trust domain.

## 11. Credential broker: turning workload proofs into backend rights

A credential broker authenticates workload identity, checks operations and grants, and asks STS or providers for short-lived credentials. This keeps static provider keys completely out of workloads.

### Responsibilities

1. Authenticate calling workloads via federation assertions or mTLS/SVIDs.
2. Verify issuer, subject, audience, expiration, and workload attestation.
3. Load operations from the trusted store—never trust client-supplied targets/roles.
4. Verify adapter, capability, tenant, and operation claim eligibility.
5. Verify delegation grants, approvals, plan digests, and state.
6. Resolve execution profiles from server-side mappings.
7. Issue credentials scoped to exact audience/resource, permissions, and TTL.
8. Audit issuance events, session references, and expirations.
9. Support revocation/blocking new issuance when workloads or grants are disabled.
10. Never log raw assertions, secrets, or credentials.

### Pseudocode

~~~text
issueCredential(assertion, operationRef):
    workload = federation.validate(assertion,
        issuer = trustedIssuer,
        audience = "credential-broker")

    op = operationStore.loadTrusted(operationRef)
    require(workload.subject == op.allowedWorkerSubject)
    require(workload.tenant in op.allowedTenantScope)
    require(op.state in ["Eligible", "Claimed"])
    require(grantStore.validFor(op, workload))
    require(policy.revalidate(op))

    profile = serverMapping.resolve(
        op.capability, op.environment, op.tenant)

    require(profile.allowedActions.covers(op.plan.actions))
    return sts.issue(profile.role, profile.scope, profile.ttl)
~~~

Illustrative pseudocode. Brokers must validate tokens via standard libraries/protocols rather than custom JWT parsing. Where providers lack tight session policies, enforce role/account/project isolation plus secondary controls.

## 12. Short-lived credentials: lifetimes, scopes, and bindings

Short-lived credentials shrink exposure windows upon leaks. However, a short TTL never rescues an overly broad role or a token issued to the wrong workload.

### Attributes to bind

| Attribute | Goal |
|---|---|
| Subject/actor | Credential issued strictly to the verified workload |
| Audience | Valid only at intended downstream resources |
| Scope/actions | Limited to necessary API actions |
| Resource/tenant | Target and tenant resolved from operation |
| Expiration | Expires cleanly within job bounds |
| Not-before / issued-at | Valid temporal bounds |
| Operation binding | Binds credential to operation/execution context if provider supports |
| Session name/reference | Links provider audit logs back to operations |
| Replay control | Limits reuse where protocols support |
| Revocation reference | Blocks new issuance and handles leaked creds |

### TTLs must fit the workload type

- Internal service-to-service tokens: minutes or as required by risk and renewal models.
- Cloud STS sessions for short operations: shortest TTL the workflow reliably supports.
- X.509 SVIDs: short lifetimes auto-refreshed via Workload API.
- CI jobs: expire shortly after job completion, never saved for later runs.
- Break-glass: very short, with incident binding, approvals, and monitoring.

Exact numbers depend on provider min/max TTLs, job durations, clock skew, retries, and renewal capability. Never force a single TTL onto every workload.

### Renewal is not infinite privilege extension

Every renewal must verify the workload remains active, the operation stays valid, the grant is unrevoked, and scopes have not shifted. When a job outlives its initial TTL, the broker can issue a fresh session under the same operation post-revalidation rather than reusing expired tokens or widening scope.

## 13. Service-to-service authentication with mTLS

A workload calling internal APIs must prove its identity. Mutual TLS (mTLS) lets both client and server verify each other's certificates during the TLS handshake.

### mTLS flow

1. Workload obtains a short-lived certificate from the workload identity system.
2. Client connects to the internal API and presents its certificate chain.
3. Server validates the chain against the configured trust bundle.
4. Server checks validity, identity/SPIFFE ID, and trust status.
5. Authorization layer checks which endpoints/actions that identity may invoke.
6. Client also verifies the server certificate and expected service identity.

### mTLS does not replace authorization

mTLS proves the connecting peer holds the private key matching a valid certificate. It does not grant permission to call arbitrary endpoints. For example, `db-provisioner` may call the credential broker yet be denied from secret-value export APIs.

### Trust bundles and certificate rotation

- Distribute and update trust bundles in a controlled manner.
- Overlap new certificates with old ones during reasonable transition windows.
- Workloads auto-refresh SVIDs/certificates before expiration.
- Servers trust roots per rotation policy rather than pinning a single leaf certificate permanently.
- Compromised certificates require identity revocation/denial or trust rotation per incident plans.
- Log SPIFFE IDs/subjects and certificate serials/fingerprints as needed—never log private keys.

## 14. Runtime workload identity: app rights differ from provisioner rights

Once provisioned by the IDP, an application needs to call databases, message brokers, object storage, or internal APIs. Runtime privileges should bind to the service workload and approved access bindings.

### Runtime access flow

~~~mermaid
flowchart TD
    C["Catalog service owner + capability"] --> B["Approved workload access binding"]
    B --> W["Runtime workload identity"]
    W --> F["Federation / secret broker"]
    F --> T["Short-lived token or credential"]
    T --> R["Database / storage / internal API"]
    R --> A["Resource-side authorization"]
~~~

### Separating provisioning from runtime

| Component | Permissions |
|---|---|
| Database provisioner | Create instances, configure backups and private networks per operation |
| Runtime `invoice-api` | Read/write required schemas on bound databases |
| Observer | Read status, encryption, and connectivity |
| Secret binder | Create access bindings and references |
| Recovery worker | Restore/reconcile under incident grants |

Runtime apps need no rights to create or delete databases. Provisioners need no rights to query application rows. Observers need no mutation rights. This boundary keeps an application vulnerability from escalating into infrastructure takeover.

### Verifiable access bindings

A binding should specify workload identity, resource reference, allowed actions, environment, owner, policy version, and lifecycle. When service owners change or workload identities update, review/reconcile bindings per policy.

## 15. Secretless access and when secrets are still necessary

Secretless does not mean the system uses zero credentials; it means workloads do not store long-lived static secrets in source code, images, or CI variables. They obtain identity proofs from their runtime environment and exchange them for short-lived credentials.

### Preferred patterns

- Kubernetes workloads use projected service account tokens for federation.
- CI jobs use OIDC tokens to assume cloud roles.
- Service-to-service traffic uses short-lived mTLS/SVIDs.
- Runtime apps fetch database access tokens or dynamic credentials from brokers.
- Human operators use SSO/step-up instead of shared service passwords.
- Adapters obtain operation-scoped provider session credentials without holding root keys.

### When secrets remain unavoidable

Some legacy systems support only usernames/passwords or static API keys. In those cases:
- Store in a secret manager—never commit to repos or bake into images.
- Scope secrets by workload identity and exact path.
- Constrain consumers, environments, and purposes.
- Enforce TTLs/rotation and audit every access.
- Never return secrets via the portal or queues.
- Maintain a migration plan toward federation/dynamic credentials.
- Rotate immediately upon suspected exposure or owner offboarding.

### Dynamic database credentials

A secret broker can mint temporary database users with TTLs and schema-specific grants that auto-revoke on expiry. If a database lacks dynamic user TTLs, the broker can rotate passwords and update consumers via controlled workflows—accounting for connection pools, rollouts, and failure recovery.

## 16. Distributing credentials securely to workloads

Even short-lived credentials can be stolen if mounted improperly, logged accidentally, or shared across containers.

### Distribution methods

| Method | When suitable | Controls |
|---|---|---|
| In-memory retrieval | Services needing short-lived tokens | Prevent memory/core dumps; restrict process access |
| Projected file | Kubernetes token/SVID files | Read-only mount, dedicated audience, safe refresh |
| Local agent/sidecar | mTLS or credential renewal | Unix socket ACLs, pod isolation, API auth |
| Environment variable | Only when SDKs strictly require it | Never print env, restrict child processes, never persist |
| Secret volume | Legacy or dynamic secrets | Narrow ACLs, rotation, auditing, never bake into images |
| Node metadata endpoint | Provider-native workload identity | Metadata endpoint isolation, SSRF protection |

### Preventing credential leakage

- Never pass tokens via command-line arguments where process lists can expose them.
- Never record `Authorization` headers or tokens in tracing spans.
- Never write credentials into Terraform plan outputs, crash dumps, or debug bundles.
- Never share writable token volumes across workloads in different trust tiers.
- Restrict filesystem and process-namespace read access.
- Clean temporary credential files post-job; note filesystem snapshots/caches may retain copies.
- Enforce redaction in SDKs/loggers and test with canary secrets.

### Sidecars do not automatically guarantee isolation

If a sidecar and application share a pod, network namespace, filesystem, or service account, compromising one container can steal the other's tokens. Enforce distinct workload identities, socket ACLs, and security contexts; if isolation cannot be assured, separate into distinct workloads.

## 17. Rotation: replacing credentials without disrupting workloads

Short-lived credentials reduce manual rotation burden, yet signing keys, trust anchors, client certificates, bootstrap secrets, and legacy credentials still require lifecycles.

### Rotation strategy

1. Generate new key/certificate/secret version.
2. Update trust bundles or provider trust configurations.
3. Allow a bounded overlap window between old and new versions.
4. Issue new credentials to workloads.
5. Verify downstream calls succeed with the new credentials.
6. Stop issuing credentials from the old version.
7. Revoke the old version once consumers have migrated.
8. Audit the rotation and purge old secret copies/caches per policy.

### Signing key rotation

For JWT/OIDC, verifiers typically select public keys via JWKS/key IDs. Issuers must publish new keys before signing with them; verifiers must cache/refresh JWKS safely. Keep old public keys active long enough for live tokens to expire, then retire per rotation policy.

Never disable signature validation or accept arbitrary keys when a JWKS endpoint hiccups. Pre-design cache policies, stale-key behavior, and emergency rotation procedures.

### Certificate rotation

SVIDs/certificates can auto-refresh via Workload API/agents. Clients and servers must reload certificates and trust bundles properly; updating a file on disk without process reload leaves the workload using an expired cert. Monitor serials, expirations, and refresh errors.

## 18. Revocation: already-issued credentials and compromised workloads

Disabling a workload identity blocks new issuance without necessarily invalidating already-issued credentials immediately. An STS session or JWT stays valid until expiry if providers or resource servers lack active revocation.

### Scenarios to handle

- Compromised Pod or runner.
- Service account used by an unintended workload.
- Compromised CI issuer or repository trust.
- Leaked signing key or SVID private key.
- Credential broker issued the wrong role/scope.
- Adapter/capability deprecated or transferred owners.
- Operation or grant canceled/revoked.
- Workload identity no longer permitted to execute.

### Revocation propagation

1. Mark the workload identity or trust entry disabled/revoked.
2. Block new issuance and renewals at the issuer/broker.
3. Revoke active sessions where the provider supports it.
4. Remove invalid IAM/RBAC/resource bindings.
5. Rotate secrets/keys if material may have leaked.
6. Stop or quarantine affected workload instances or runner pools if needed.
7. Reconcile provider state and identify active sessions/credentials.
8. Track residual TTLs, owners, and mitigations for non-revocable credentials.
9. Reissue identities/credentials only after verifying clean trust roots and workloads.

### Never confuse identity revocation with deleting workload resources

A workload may need to stay intact for forensics or recovery. Disabling credential issuance, network quarantine, and preserving forensic evidence are distinct from deleting Pods, databases, or storage.

## 19. Choosing TTLs and renewals by risk

Overly long TTLs widen attack windows; overly short TTLs risk outages if STS, IdP, or brokers blip. Balance risk against operational behavior.

| Factor | TTL/renewal consideration |
|---|---|
| Privilege tier | Production/admin-adjacent sessions stay short and revalidate strictly |
| Job duration | Sufficient for operations, with conditional renewal |
| Provider min/max | Respect provider bounds |
| Revocation support | Shorter TTLs where instant revocation is absent |
| Queue/retry lag | Issue credentials only after worker claims job |
| Network/IdP health | Use retries/backoff, never infinite caches |
| Clock skew | Small leeway and synchronized time |
| Human approval | Revalidate when approvals/operations may shift |
| Runtime services | Auto-renew before expiry with jitter to avoid stampedes |

### Renewals must obey policy

Never renew solely because a workload asks. Verify the workload identity remains active, attestation passes, grants remain valid, operations are uncanceled, targets/plans match, and profiles stay allowed.

### Never issue credentials too early

Issue credentials close to execution time once the operation is claimed and passes preflight. Queue messages must hold zero tokens. Jobs queued for hours must never hold provider credentials while waiting.

## 20. Multi-tenancy and environment isolation

Platforms serving multiple teams, accounts, and clusters must prevent tenant A workloads from obtaining tenant B credentials.

### Identity-to-tenant bindings

- Map workload subjects to services, adapters, and tenants in an authoritative registry.
- Trust tenant claims only when verified by issuers or trusted attestation.
- Brokers resolve accounts, projects, and namespaces from the operation store.
- Provider role mappings live strictly server-side.
- Audiences bind to exact brokers/providers.
- Enforce resource scopes at API, broker, and provider boundaries.
- Cross-tenant service-to-service calls require explicit policies and audits.

### Never use namespace name as sole tenant proof

Namespace names can collide across clusters or be recreated. Bind cluster/issuer identity, namespace UID, or cluster trust context where needed. Check owners and registry mappings—never trust workload-supplied strings alone.

### Environment boundaries

Staging and production should use separate execution profiles, trust conditions, role bindings, and credential broker policies. Avoid tokens valid across both staging and production due to broad subject wildcards.

## 21. Fallbacks for backends lacking federation support

Not every backend supports OIDC, STS, or workload certificates. Static credentials may remain during transitions, provided strict bounds and deadlines apply.

### Interim controls

- Distinct credentials per workload—never share keys.
- Stored in a secret manager with owner, scope, and expiration.
- Rotated periodically and immediately on compromise or offboarding.
- Only the authorized workload identity can read that secret path.
- Restrict network egress and provider permissions.
- Never inject secrets into build logs, artifacts, or images.
- Monitor access and alert on unused credentials.
- Track a migration owner, target federation capability, and deadline.

### Never create silent fallbacks

When federation fails, never silently fall back to a global admin key. Fail closed or hold operations in blocked/retry states; if continuity demands break-glass access, use a separate incident grant with scope, TTL, approval, and audit.

### Legacy retirement plan

Inventory credentials, trace consumers, deploy new workload identities, test in parallel, shift traffic, verify provider audit trails, and revoke old credentials. Keep a time-bounded rollback plan without maintaining dual credentials ownerless indefinitely.

## 22. Threat model: how can workload identities be spoofed or stolen?

Federation eliminates static keys yet remains vulnerable if trust policies, runtime isolation, or token handling are weak.

| Risk | Scenario | Control |
|---|---|---|
| **Issuer spoofing** | Broker trusts caller-supplied issuer | Pin issuer/trust anchors, validate signatures |
| **Subject wildcard** | Trust policy allows any service account/repo | Exact subject/claim allowlists |
| **Audience confusion** | Token for API A used at API B | Strict audience validation |
| **Token theft** | Token read from files, logs, or processes | Short TTL, file ACLs, redaction, process isolation |
| **Replay** | Token reused outside execution context | TTL, `jti`/nonce where supported, operation binding |
| **Namespace confusion** | Colliding namespace names across clusters | Bind cluster/issuer identity and workload selectors |
| **CI fork abuse** | Fork PR obtains production OIDC token | Ref/event/environment conditions |
| **Credential exfiltration** | Workload ships STS credentials externally | Egress controls, short TTL, anomaly detection |
| **Privilege escalation** | Workload assumes stronger role via pass-role | Restrict assume/pass/attach roles |
| **Broker confused deputy** | Requester picks arbitrary target/role | Trusted operation lookup, server-side mapping |
| **Compromised node** | Attacker steals another pod's token on node | Node isolation, runtime hardening, short-lived identity |
| **Signing key compromise** | Attacker signs forged tokens | Key rotation, issuer incident runbooks |
| **Stale trust entry** | Retired workload retains federation trust | Lifecycle cleanup and reconciliation |
| **Legacy key persistence** | Static keys linger post-cutover | Inventory, scanning, rotation, and revocation |

### Invariants to prove

- Only workloads matching trusted issuers, subjects, and attestations receive credentials.
- Tokens with wrong audience, expired, not-yet-valid, or invalid signatures are rejected.
- Workloads cannot select arbitrary roles, accounts, tenants, or resources.
- Runtime apps cannot obtain provisioner credentials.
- Broker outages never fall back to global admin credentials.
- Credentials never appear in queues, logs, or container images.
- Disabling a workload identity blocks new issuance/renewals and addresses live sessions.
- Cross-tenant tokens cannot assume roles in another tenant.

## 23. Testing: proving identities and credentials match exact scopes

Testing must go beyond checking whether a token parses. Verify issuer, subject, audience, workload attributes, operation, policy, and provider side effects.

### Federation/token matrix

| Case | Test | Expected result |
|---|---|---|
| W01 | Token from untrusted issuer | Rejected |
| W02 | Invalid signature or untrusted key | Rejected |
| W03 | Audience is not the broker | Rejected |
| W04 | Token expired or before `nbf` | Rejected |
| W05 | Subject outside workload allowlist | Rejected |
| W06 | Overly broad wildcard subject pattern | Policy test fails |
| W07 | Token from another cluster with same namespace name | Rejected |
| W08 | CI token from untrusted fork/PR | Zero production roles issued |
| W09 | CI token right repo, wrong ref/environment | Production denied |
| W10 | Token replayed on another operation | Denied or caught by replay control |
| W11 | Disabled workload requests renewal | Denied |
| W12 | Broker receives caller-chosen target/account | Ignored/rejected; resolved from trusted store |

### Credential/provider matrix

| Case | Test | Expected result |
|---|---|---|
| C01 | Requested TTL exceeds policy | Broker denies |
| C02 | Scope includes actions outside approved plan | Zero credentials issued |
| C03 | Runtime identity requests database creation | Denied |
| C04 | DB provisioner requests app secret values | Denied |
| C05 | STS trust policy permits overly broad subjects | Effective trust test fails |
| C06 | Broker unavailable | Zero fallback to admin keys |
| C07 | Credential expires mid-job | Revalidated and renewed if operation stays valid |
| C08 | Grant revoked after session issued | Blocks renewal, revokes session if supported |
| C09 | Key rotation during live workload traffic | Workload reloads seamlessly without outage |
| C10 | Credential written to logs/traces | Redaction test fails |
| C11 | Worker A reads worker B's token file | Filesystem/process isolation blocks |
| C12 | Cross-tenant resource access | Provider/API denies |
| C13 | Workload image fails attestation policy | No identity/credential issued |
| C14 | Provider permission drift adds wildcard | Regression scan fails |

### Testing actual side effects

Using fake providers or sandbox accounts:
- Record exact actions and resources the issued credential can invoke.
- Attempt out-of-capability actions and confirm provider denials.
- Verify audit sessions carry correlation/operation references.
- Confirm invalid tokens create zero `Eligible` operations or provider calls.
- Verify expired/revoked credentials stop working per actual provider semantics.

## 24. Observing, auditing, and operating workload identities

When a workload calls cloud APIs, providers see that workload's role or session. Correlation is required to trace provider events back to the service, operation, and human requester if applicable.

### Audit fields

| Field | Meaning |
|---|---|
| Workload principal/subject | Which workload was authenticated |
| Issuer/trust domain | Which trust source issued the proof |
| Audience | Which target resource received the credential |
| Attestation context | Cluster, namespace, service account, repo/ref, or runner pool |
| Operation/capability | Which work is being executed |
| Human requester/approver | Who initiated/approved if applicable |
| Credential profile | Selected role/scope profile |
| Session reference | Provider session/serial/credential ID |
| `IssuedAt`/`ExpiresAt` | Credential lifetime |
| Provider request/resource | Actual API call and target resource |
| Decision/reason | Allow/deny and policy version |
| Revocation/renewal event | When credentials were renewed or revoked |

### Never log tokens

Never store raw JWTs, private keys, X.509 private material, cloud secret keys, or database passwords. Log token `jti`, issuer, subject, audience, key ID, and suitable hashes/fingerprints for correlation while honoring privacy and retention.

### Alerts to monitor

- Workload obtains credentials from a new issuer/subject.
- Spikes in STS role-assumption failures.
- Unusual session durations.
- Workload calls APIs outside its capability or tenant.
- Credential issuance after a service or adapter is disabled.
- Rapid continuous renewals or excessive concurrent sessions from one workload.
- Long-lived static credentials still used post-migration.
- Provider API calls lacking operation/correlation IDs.

### Runbooks

Runbooks must detail disabling trust entries, halting renewals, quarantining workloads, revoking sessions where supported, rotating signing/legacy keys, reconciling active bindings, and preserving forensic evidence. Never delete a workload before confirming whether forensic evidence must be preserved.

## 25. Workload identity lifecycle

Workload identities need lifecycles just like services: propose, approve, issue, rotate, restrict, retire, and revoke. Identities must never linger indefinitely after an adapter or service is deleted.

### State model

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Attested: Workload registration verified
    Attested --> Active: Trust and policy approved
    Active --> Rotating: Key/certificate renewal
    Rotating --> Active: New credential verified
    Active --> Restricted: Risk, drift or compromise
    Restricted --> Active: Remediation and re-attestation
    Active --> Retiring: Workload deprecated
    Retiring --> Revoked: Sessions and bindings drained
    Revoked --> [*]
~~~

### Metadata to govern

- Identity owner/team and service/capability mapping.
- Trust domain, issuer, subject pattern, and audience.
- Workload attestation selectors and approved image/workflow versions.
- Allowed environments, tenants, provider roles, and actions.
- Credential TTL, renewal policy, and key rotation owner.
- Last-used timestamp, issuance history, and policy version.
- Exceptions, expirations, incident contacts, and decommission plans.

### Safe retirement

Stop accepting new operations, drain active jobs, transfer service ownership, revoke downstream bindings, halt credential renewals, wait out/revoke active sessions per provider, verify access absence, and remove trust registration. Retain audit history per retention policy.

## 26. Rollout roadmap for workload identity

### Phase A — Inventory and classification

- List service runtimes, controllers, adapters, CI jobs, GitOps agents, and recovery workers.
- Inventory static keys, Kubernetes Secret tokens, PATs, cloud access keys, and certificates.
- Map workloads to owners, capabilities, tenants/environments, and backends.
- Document provider federation support, STS TTLs/revocation, and trust semantics.
- Pick pilot workloads with clear risks and dependencies.

**Output:** Workload identity inventory and migration priorities.

### Phase B — Trust and federation

- Choose issuers/trust domains and standardize subject/audience conventions.
- Configure OIDC federation or SPIFFE/SPIRE per environment.
- Separate trust policies from permission policies.
- Constrain cluster, namespace, service account, repo/ref, and environment.
- Build server-side broker and execution profiles.
- Write negative tests for wildcard subjects, audience confusion, and cross-tenant calls.

**Output:** Workloads obtain short-lived credentials under verified trust.

### Phase C — Capability-by-capability cutover

- Migrate one adapter/runtime from static keys to federation.
- Issue narrow roles and operation-bound credentials.
- Run controlled parallel tests in sandbox/staging and compare provider audits.
- Test renewals, expirations, broker outages, and revocations.
- Cut over production after rehearsing rollbacks and recovery.
- Revoke legacy static credentials once zero consumers remain.

**Output:** Capabilities running on workload identities.

### Phase D — Governance and expansion

- Expand across adapters, clusters, tenants, and environments.
- Add reconciliation for identity registrations and stale trust entries.
- Measure credential TTLs, issuance latency, denied attempts, and static key inventory.
- Periodically review trust/permission policies and workload owners.
- Rehearse compromises, signing-key rotations, and IdP outages.
- Update templates and paved roads so new workloads default to federation.

**Output:** Workload identity established as the IDP baseline.

## 27. Developer experience: credentials should not be manual toil

Developers should never manually create cloud keys, commit tokens into repos, or ask teammates to share secrets just to run a service.

### Target experience

- Templates auto-configure environment-appropriate workload identities.
- Catalog surfaces owners, trust sources, and capability access profiles.
- Developers pick high-level access bindings rather than raw role ARNs or secret paths.
- Portal clearly explains why federation or credential issuance failed.
- Local development uses a dedicated flow (SSO/dev proxy/local identity) and never reuses production credentials.
- Rotation/renewal happens automatically, alerting before trust registrations expire.
- Service owners can inspect which identities their workloads use and their effective rights.

### Local development

Developer laptops lack production cluster attestation. Use user SSO, device trust, and short-lived delegated tokens through a dev proxy or CLI login. Never give laptops production runtime identities or shared static keys. Local identities require separate audiences/scopes, human-actor audits, and short expirations.

### Suggested reason codes

| Code | Explanation |
|---|---|
| `WORKLOAD_NOT_REGISTERED` | Workload lacks an active identity registration |
| `TRUST_ISSUER_REJECTED` | Issuer is outside permitted trust domains |
| `SUBJECT_NOT_ALLOWED` | Workload subject fails policy |
| `AUDIENCE_MISMATCH` | Token targets a different resource |
| `ATTESTATION_FAILED` | Workload failed runtime/CI attestation |
| `OPERATION_NOT_ELIGIBLE` | Operation is not yet eligible for execution |
| `CREDENTIAL_PROFILE_UNAVAILABLE` | No execution profile configured for capability/environment |
| `CREDENTIAL_EXPIRED` | Credential expired; workload must obtain a fresh one |
| `IDENTITY_REVOKED` | Workload identity has been disabled |
| `BROKER_UNAVAILABLE` | Broker temporarily unable to issue credentials |

## 28. Measuring workload identity quality

| Metric | Meaning | Action |
|---|---|---|
| **Federation adoption** | Share of workloads using federation instead of static keys | Expand paved roads |
| **Static credential inventory** | Count of active long-lived keys remaining | Prioritize migrations |
| **Credential lifetime p50/p95** | Active duration of issued credentials | Trim excess TTLs |
| **Issuance latency p95** | Broker/STS issuance latency | Optimize federation paths |
| **Renewal failure rate** | Share of workloads failing to refresh | Fix retries and local agents |
| **Expired credential incidents** | Outages caused by TTL/clock skew | Fix lifecycle and time sync |
| **Trust policy width** | Count of subjects/repos/namespaces allowed to assume roles | Tighten wildcards |
| **Cross-tenant deny count** | Wrong-tenant requests blocked | Audit mappings or investigate probing |
| **Credential exposure findings** | Tokens/keys spotted in logs, images, or repos | Redaction and secret scanning |
| **Revocation propagation latency** | From disable until issuance/sessions stop | Improve broker/provider revocation |
| **Stale identity registrations** | Retired workloads retaining live trust entries | Reconcile and decommission |
| **Provider calls without operation ref** | API calls unlinked to any operation | Fix audit correlation |
| **Overprivileged workload roles** | Effective permissions wider than capability | Redesign roles |
| **Developer setup time** | Time until a workload can call dependencies | Improve templates and docs |

Never boost federation adoption by opening wide trust policies. Count a workload as migrated only once static credentials are revoked and effective permissions and trusts pass verification.

## 29. Practical scenario: database provisioner obtaining short-lived cloud credentials

An IDP running on Kubernetes has a `db-provisioner` adapter. It needs to create a managed database in billing staging, enable encryption/backups, and attach a private endpoint. Previously it read a long-lived access key from a Kubernetes Secret.

### Proposed design

1. Create a dedicated Kubernetes `ServiceAccount` for `db-provisioner` in the `platform` namespace.
2. Configure projected service account tokens with audience `credential-broker` and short expiration.
3. Broker trusts only that cluster issuer, namespace, service account subject, and audience.
4. Worker claims operations from the trusted store; target accounts/projects and resources resolve server-side.
5. Policy verifies requester, capability, approval, plan digest, tenant, and operation state.
6. Broker maps capability/environment to the staging execution profile; never accepts roles from requests.
7. STS mints short-lived credentials limited to the create/configure database actions supported by the provider.
8. Adapter calls the provider and logs operation/session correlation.
9. Observer verifies encryption, backups, private endpoint, and Ready conditions.
10. Runtime `invoice-api` receives its own workload identity and database/schema access binding—never the provisioner role.
11. Once the job finishes, credentials expire; the worker retains zero provider keys.
12. If the adapter is compromised, disable trust/renewals, quarantine the workload, revoke sessions where supported, and rotate any legacy keys.

### Questions

1. What does the projected token prove, and what does it not prove?
2. Why must its audience be `credential-broker`?
3. Which cluster, namespace, and service account constraints must the trust policy enforce?
4. How should the staging role's permission policy bound actions and resources?
5. What stops the adapter from picking a production account or role?
6. If the token is stolen before expiring, what other protective layers remain?
7. If STS sessions cannot be revoked instantaneously, how is residual risk managed?
8. Why does `invoice-api` runtime need a distinct identity from the provisioner?
9. When an operation is canceled after credential issuance, how do broker and worker respond?
10. How must audits connect human requester, workload subject, operation, and provider session?

### Analysis guide

The projected token authenticates the Kubernetes workload subject per issuer and audience; it grants zero cloud permissions on its own. The broker checks the token, operation, and grant, then picks the role mapping from the server-side registry. Trust policies restrict which workloads may assume the role; permission policies restrict API actions and resources. Short TTLs shrink the misuse window without replacing revocation, isolation, or least privilege. Runtime apps hold separate data-access bindings. Audits record subject/actor, operation ID, role session reference, target, and observed outcomes without logging raw tokens.

## 30. Acceptance checklist: workload identity and short-lived credentials

- [ ] Every workload has a stable identity, owner/team, trust domain, and capability mapping.
- [ ] Human, platform service, adapter, runtime, CI, GitOps, and recovery principals are separated.
- [ ] Authentication, authorization, credentials, and attestation are clearly distinguished.
- [ ] Federation issuers and trust anchors are configured server-side with signature verification.
- [ ] OIDC issuer, subject, audience, expiry, and relevant claims are validated.
- [ ] Subject patterns avoid broad wildcards; CI trust verifies repo/ref/environment/event.
- [ ] Kubernetes uses projected short-lived ServiceAccount tokens where appropriate, avoiding legacy long-lived Secrets.
- [ ] ServiceAccounts, Kubernetes RBAC, and cloud IAM are reviewed as separate layers.
- [ ] STS trust policies stay separate from permission policies and session scopes.
- [ ] SPIFFE/SPIRE or mTLS setups enforce clear trust bundles, SVID lifecycles, and authorization.
- [ ] Credential broker verifies workload, operation, grant, tenant, target, plan, and policy.
- [ ] Execution profiles resolve server-side; callers never pick arbitrary roles or accounts.
- [ ] Credentials carry appropriate audience, action/resource scope, TTL, and operation/session correlation.
- [ ] Renewals revalidate workload, operation, grant, and policy.
- [ ] Credentials are issued close to execution time; queues contain zero bearer tokens.
- [ ] Credentials never appear in source code, images, logs, CLI arguments, or artifacts.
- [ ] Runtime identities never inherit provisioning roles; provisioners do not read app data by default.
- [ ] Secretless/dynamic credentials are preferred; legacy secrets have owners, scopes, rotation, and retirement deadlines.
- [ ] Rotations include overlap windows, process reloads, verification, and retirement of old keys/certs.
- [ ] Revocation blocks new issuance/renewals and addresses active sessions per provider support.
- [ ] Non-revocable tokens/sessions track residual TTLs, owners, and compensating controls.
- [ ] Multi-tenant and environment mappings are enforced at both broker and provider boundaries.
- [ ] Broker/IdP outages never silently fall back to global admin credentials.
- [ ] Break-glass access requires separate incidents, approvals, scopes, TTLs, and audits.
- [ ] Threat models cover token theft, replay, audience confusion, issuer compromise, and node compromise.
- [ ] Tests cover invalid issuer/signature/audience/subject, expired tokens, wrong tenants, and role widening.
- [ ] Tests verify zero provider side effects when identity or grants are invalid.
- [ ] Audits link workload, issuer, operation, human requester, credential profile, provider session, and outcome.
- [ ] Metrics track federation adoption, static keys, TTLs, issuance/renewals, stale trust, and revocation latency.
- [ ] Runbooks exist for compromise, signing-key rotation, broker outages, and workload decommissioning.
- [ ] Templates and paved roads default to appropriate workload identities and document local development.

### Conclusion

**Managing workload identity and short-lived credentials where appropriate** lets an IDP authorize services, adapters, runners, and controllers without copying long-lived admin keys across environments. Workload identity verifies the calling component; federation exchanges that proof for temporary credentials; authorization policy decides which actions and resources are actually permitted.

A solid design combines **stable workload identities, narrow trust domains, OIDC/SPIFFE attestation, audience and subject validation, a credential broker, short-lived STS/sessions, operation-bound scopes, runtime/provisioner separation, rotation/revocation, effective-permission tests, and audit correlation**. Issuing credentials just in time, scoped by capability and tenant, with short expirations cuts key-leak risk, shrinks blast radius, and keeps internal self-service along paved roads secure and operable.

# Protecting Test Cohorts from Out-of-Scope Access

## 1. Why Do Test Cohorts Need Dedicated Protection?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk levels; practice shifting traffic, checking health, observing releases, ensuring data compatibility, and rolling back on Kubernetes or cloud platforms.

When releasing a new version, operations teams often define a limited test scope: QA staff, beta tenants, designated testers, a selected subset of requests, or a backend pool serving tests only. This cohort helps validate the candidate before rolling out to all users.

If the test scope is unprotected, outsiders can reach the candidate or test data. Common risks include:

- Users guessing the preview URL and accessing it directly.
- Clients sending an `X-Test-Group` header to impersonate a tester.
- Ingress enforcing authentication while the origin or Service remains directly reachable.
- A permitted beta tenant reading another tenant's data.
- Feature flags enabling the candidate for the wrong users or wrong environment.
- Candidate Pods calling administrative APIs or databases beyond required permissions.
- Stale tokens continuing to work after a tester is removed from the cohort.
- Shared caches using keys that leak responses across cohorts or tenants.
- Logs, traces, or dashboards exposing sensitive payloads and data.
- Preview routes or access grants remaining open after testing ends.

Protecting test cohorts requires multiple layers: membership definition, identity authentication, per-request authorization, network path restriction, data isolation, scoped service permissions, and audit logging. A small Canary percentage or an obscure URL is not an access control mechanism.

After this lesson, learners can:

1. Define the test scope and assets requiring protection.
2. Distinguish cohort routing from authorization.
3. Authenticate users and services using trusted identities.
4. Apply deny-by-default and least privilege.
5. Prevent direct access to candidate origins, Pods, or backends.
6. Isolate tenants, data, sessions, and caches.
7. Scope Kubernetes RBAC, `NetworkPolicy`, and `ServiceAccount` permissions.
8. Protect secrets, pipelines, and feature flag configurations.
9. Test both valid access paths and denied cases.
10. Revoke permissions and close test scopes safely post-release.

## 2. Defining Test Cohorts and Permitted Scope

### 2.1. What Is a Test Cohort?

A test cohort is a set of users, tenants, requests, devices, or workloads authorized to access a candidate version within a defined time window and scope.

Examples:

- Employees in the QA group.
- Selected approved beta tenants.
- Designated internal accounts.
- A percentage of requests selected by a Canary algorithm.
- A group of devices or regions used for compatibility checks.

A user belonging to a test cohort may be allowed to use a candidate feature, yet is not implicitly granted access to another tenant's data, another staging environment, or administrative functions.

### 2.2. Distinguishing Three Types of Scope

| Scope | Question to Answer | Example |
|---|---|---|
| Cohort membership | Who is allowed to participate in testing? | Users in the QA group or beta tenants |
| Application authorization | What can a member do, and on which resources? | Allowed to call candidate APIs for their own tenant |
| Network/environment scope | Where can requests travel? | Only the internal gateway can reach the candidate Service |

Routing can direct a request to the candidate, but it does not prove the caller has permission. Conversely, an authenticated user may still not be authorized to use the candidate.

### 2.3. Codifying Test Scope as Policy

Each test phase should have a record or policy defining:

- Release ID and candidate version.
- Service, API routes, or features under test.
- Environment, region, and tenant scope.
- Permitted user/service groups.
- Specific read/write permissions.
- Start and expiration times.
- Approving owner.
- Revocation procedure.
- Permitted data.
- Rate, quota, and side-effect limits.

Do not use a generic group like `testers` to grant unrestricted access across every service. Scope permissions specifically by release, environment, and capability.

### 2.4. Distinguishing Test Environments and Test Cohorts

Staging is an environment. A Canary cohort is a group of users or requests in production selected to receive the candidate. They are not the same:

- Staging may be accessible only over VPN with internal identities.
- Canary may receive requests from real users, but only when policy confirms the user belongs to the cohort.
- Preview environments may use synthetic data and dedicated endpoints.
- Blue-Green may run two production pools while opening routes only to authorized groups during verification.

Do not assume a staging environment is secure simply because the namespace contains the word `staging`. Genuine authentication, authorization, and network isolation are required.

## 3. Threat Model: Access Paths to Control

### 3.1. Assets to Protect

- Candidate applications and APIs.
- Test data, tenant data, and production data copies.
- Databases, caches, object storage, and message brokers.
- Secrets, signing keys, certificates, and service credentials.
- Feature flags, routing policies, and deployment control planes.
- Kubernetes APIs, VM management APIs, and cloud accounts.
- Logs, traces, metrics, and artifact registries.
- Downstream services the candidate can invoke.

### 3.2. Threat Actors and Scenarios

| Actor/Scenario | Example | Primary Control |
|---|---|---|
| Out-of-cohort user | Discovers preview URL and calls API | Authentication + authorization |
| Cohort spoofing | Self-sends headers or edits cookies | Signed tokens, server-side membership lookup |
| Cross-tenant access | Swaps tenant ID in request | Tenant authorization at application/data layer |
| Gateway bypass | Calls origin IP or Service directly | Private origin, network policy, mTLS |
| Compromised internal service | Candidate Pod calls admin API | Workload identity and least privilege |
| Pipeline abuse | Job self-enables production feature flag | Environment approval and scoped CI identity |
| Exposed credentials | Tokens in logs or images | Secret manager, rotation, and redaction |
| Misconfiguration | Preview route left publicly open | Policy validation and negative tests |

### 3.3. Trust Boundaries

Identify where identity and permissions are checked:

1. Internet/client.
2. CDN, WAF, or API gateway.
3. Ingress/load balancer.
4. Service mesh or internal gateway.
5. Application/API.
6. Data stores and downstream services.
7. CI/CD and control plane.

Each boundary must have clear ownership. Never trust a header merely because it passed through a proxy unless the proxy strips client-supplied values and overwrites them with verified identity claims.

### 3.4. Insider Threats Must Also Be Controlled

Authenticated internal users or testers can still overstep scope due to overly broad roles, wrong environments, incorrect tenant contexts, shared credentials, privileged ServiceAccounts, multi-tenant dashboards, or non-expiring preview routes.

Least privilege and auditing apply to internal users and workloads alike.

## 4. Authentication: Verifying Identity Before Evaluating Access

### 4.1. Using a Trusted Identity Provider

For users, use OIDC/OAuth 2.0 or an enterprise identity system. For services, use workload identities, ServiceAccounts, short-lived credentials, or mTLS depending on architecture.

When validating access tokens, verify:

- Signature and matching key.
- Expected issuer (`iss`).
- Expected audience (`aud`) for the service.
- Expiration (`exp`) and issued-at (`iat`).
- Valid subject (`sub`) identity.
- Required scopes/roles/claims.
- Non-revocation status per system requirements.

Never accept a token solely because a JWT payload contains `group=qa`; the payload signature and issuer must be cryptographically verified.

### 4.2. Do Not Trust Client-Supplied Headers

An anti-pattern:

~~~http
GET /preview/orders
X-Test-Group: qa
X-Tenant-ID: tenant-123
~~~

Clients can inject these headers themselves. If the backend trusts them directly, outsiders can spoof groups or tenants.

Safer approach:

1. Gateway validates the token.
2. Gateway strips client-supplied identity headers.
3. Gateway retrieves membership/claims from a trusted source.
4. Gateway forwards verified identity via a protected mechanism, such as signed context or mTLS, to the backend.
5. Application still enforces permissions on the specific resource and tenant.

When using internal headers, trust them only when the backend accepts traffic exclusively from a trusted gateway with integrity protection. Never allow clients to call the backend directly and set headers themselves.

### 4.3. Appropriate Token and Session Lifetimes

When a user is removed from a cohort, an existing access token may remain valid until it expires. Narrow this window by using:

- Short-lived access tokens.
- Membership lookups or entitlement caches with short TTLs.
- Revocation/introspection for flows requiring rapid revocation.
- Session invalidation.
- Re-authentication for sensitive permissions.
- Policy versions or cohort epochs to invalidate stale memberships.

Balance token lifetimes against identity provider load. Avoid synchronous identity provider calls on every request when controlled caching suffices.

## 5. Authorization: Permitting Only In-Scope Actions

### 5.1. Deny by Default

Deny by default unless an explicit allow rule matches. An authorization decision should evaluate:

- Who is calling?
- Which service/API is being called?
- In which environment?
- Which tenant/resource is targeted?
- Is the action read, write, admin, or export?
- Which release/candidate is enabled?
- Is the grant still valid?

Do not infer authorization merely because a request reached a preview URL or traversed a VPN.

### 5.2. RBAC and ABAC

RBAC assigns permissions by role:

- `qa-viewer`: view test results.
- `beta-tester`: use selected candidate features.
- `release-operator`: control promotions per policy.
- `platform-admin`: administer infrastructure within defined boundaries.

ABAC evaluates permissions based on attributes:

- User belongs to a beta tenant.
- Release is in preview state.
- Environment is staging.
- Request route is on the allowlist.
- Test window has not expired.
- Data classification permits access.

RBAC and ABAC can be combined. Roles define broad capabilities; attribute policies constrain specific resources and conditions.

### 5.3. Checking Permissions at the Application Layer

The gateway is the first line of defense, yet the application must still enforce authorization because multiple internal call paths may exist, one endpoint may sit behind multiple gateways, resource access depends on business context, and tenant IDs in paths/bodies can differ from identity claims.

Pseudocode example:

~~~python
def get_order(request, order_id):
    principal = verify_trusted_identity(request)
    order = orders_repository.get(order_id)

    if order is None:
        return not_found()

    if not policy.can_read_order(
        subject=principal.subject,
        tenant=principal.tenant_id,
        resource_tenant=order.tenant_id,
        release_scope=principal.allowed_release_scope,
    ):
        return forbidden()

    return ok(order)
~~~

This is pseudocode. Real applications must handle token errors, access checks, audit logging, and enumeration protection per policy.

### 5.4. Authorizing Each Individual Action

A tester authorized to view a candidate is not automatically permitted to:

- Export full datasets.
- Read logs containing payloads.
- Modify feature flags.
- Run migrations.
- Call administrative APIs.
- Access secrets.
- Change route weights.
- Read other tenants.

Separate read, write, export, admin, and release operations. Never create a single `tester-admin` role for everything.

## 6. Cohort Routing Is Not a Security Boundary

### 6.1. Canary Percentage Is Not Access Control

Routing 5% of traffic to a candidate only describes request distribution. It does not specify who is permitted to invoke the candidate.

If the gateway lets any client hit the candidate route directly, outsiders can still access it even when the production traffic split is 5%.

### 6.2. Preview URLs Are Not Secrets

Do not rely on hard-to-guess URLs, unlisted subdomains, `preview=true` query parameters, self-set cookies, `X-Beta=true` headers, sole IP allowlists, or unpublished DNS records.

These can assist routing or reduce surface area, but they never replace authentication and authorization.

### 6.3. Binding Cohort Assignment to Stable Identities

Assign users or tenants to cohorts based on verified subject/tenant identities:

~~~text
cohort = assignment_policy(
  release_id,
  verified_subject,
  verified_tenant,
  allowed_segments
)
~~~

Do not hash a client-supplied header. Assignments should remain sticky within a workflow so users do not flip between stable and candidate across related requests.

### 6.4. Gateways Must Strip Spoofed Identity Data

When a gateway injects internal headers:

- Strip matching headers sent by clients.
- Verify tokens before attaching claims.
- Sign context or use mTLS.
- Ensure backends accept connections exclusively from the gateway.
- Explicitly whitelist forwarded claims.
- Avoid passing raw tokens to logs or downstream services that do not need them.

## 7. Protecting Ingress, Origins, and Direct Access Paths

### 7.1. Preventing Origin Bypass Around the Gateway

A common misconfiguration occurs when a preview domain sits behind an authenticating gateway while the public load balancer or VM origin remains directly reachable. Outsiders who discover the origin IP/hostname can bypass the gateway.

Countermeasures:

- Origins accept traffic solely from authorized gateways/CDNs/load balancers.
- Use private endpoints or security groups/firewalls restricting source addresses.
- Use mTLS between gateway and origin where appropriate.
- Block unnecessary public listeners.
- Never expose `NodePort` or backend ports to the public internet.
- Check both IPv4 and IPv6, not just one network stack.

### 7.2. Ingress and Services

In Kubernetes:

- Use `Ingress`/`Gateway` as the controlled entry point.
- Keep candidate Services as `ClusterIP` or internal-only unless otherwise required.
- Never create a public `LoadBalancer` Service for a candidate merely for test convenience.
- Restrict `NodePort` and `hostNetwork`.
- Use `NetworkPolicy` to restrict which Pods can call the candidate.
- Check both service discovery and internal DNS.

### 7.3. Example Deny-by-Default NetworkPolicy

The example below restricts ingress/egress for candidate Pods. Namespace, Pod, and database labels must match your actual cluster. `NetworkPolicy` takes effect only when the CNI supports enforcement.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: candidate-default-deny
  namespace: preview
spec:
  podSelector:
    matchLabels:
      app: orders-api
      track: candidate
  policyTypes:
    - Ingress
    - Egress
~~~

This policy isolates candidate Pods for both ingress and egress. Add explicit allow rules afterward—for example, permitting the gateway to connect and permitting DNS/DB/telemetry. Never add allow-all rules to troubleshoot connectivity errors.

### 7.4. Example Allowing Ingress from Gateway

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: candidate-allow-gateway
  namespace: preview
spec:
  podSelector:
    matchLabels:
      app: orders-api
      track: candidate
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app: trusted-gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

Within a single `from` entry, placing `namespaceSelector` and `podSelector` in the same object requires both to match simultaneously. Verify actual namespace and gateway labels. Coordinate allow rules with deny policies and other policies in the namespace.

### 7.5. Egress Must Be Constrained to Dependencies

Candidate Pods should reach only DNS resolvers, designated databases/proxies, needed caches/brokers, secret/config endpoints, telemetry collectors, and approved downstream APIs.

Do not allow candidate Pods full internet egress unless required by the service. When using default-deny egress `NetworkPolicy`, add DNS and required dependencies so Pods do not fail startup.

## 8. Isolating Tenants and Test Data

### 8.1. Tenant Boundaries Must Be Enforced Server-Side

Never trust a client-supplied `tenant_id` without validating it against the authenticated identity. The backend must verify the user/service is authorized for that tenant and resource.

Examples:

- Users in tenant A can read only tenant A orders.
- Beta testers for tenant A can use the candidate only within tenant A.
- Editing a URL from `/tenants/A/orders` to `/tenants/B/orders` must not escalate access.

Test list, detail, search, export, batch job, and background worker APIs alike.

### 8.2. Separating Databases/Schemas When Needed

Isolation options include separate databases for preview environments, separate schemas, separate database roles with restricted privileges, tenant row-level policies, isolated data partitions/namespaces, synthetic/masked datasets, or read-only replicas for read testing.

Select the isolation level based on data classification, blast radius, and regulatory requirements. If a candidate can write production data, explicitly define scope and guardrails.

### 8.3. Do Not Copy Sensitive Data Without Controls

When production-like data is required:

- Prefer synthetic data whenever possible.
- Mask/tokenize personal data.
- Strip credentials, access tokens, and secrets.
- Preserve referential integrity after masking.
- Restrict snapshot access.
- Encrypt at rest and in transit.
- Set retention and deletion procedures.
- Audit exports and accesses.

Do not allow testers to download entire snapshots merely because they were added to a cohort.

### 8.4. Read-Only and Write Scope

A beta cohort may need to exercise a new feature without modifying sensitive data. Use dedicated test tenants, enable writes solely on test resources, use sandbox payment/email providers, block real payouts/transfers or side effects, require approval for high-risk operations, and cap transaction volumes.

A test cohort must not be treated as a system-wide privileged account.

## 9. Session, Cookie, and Cache Isolation

### 9.1. Sessions Must Bind to Identity and Tenant

Do not rely solely on a `beta=true` cookie. Protect sessions with:

- `Secure`, `HttpOnly`, and appropriate `SameSite` cookie attributes.
- Random, unpredictable session IDs.
- Rotation upon login or privilege changes.
- TTLs and revocation.
- Binding to subject/tenant per policy.
- Per-resource authorization checks on every access.

Never store sensitive claims or modifiable access rights inside unsigned/unprotected cookies.

### 9.2. Cache Keys Must Include All Relevant Scope

If responses vary by tenant, role, cohort, or release, cache keys must include every factor affecting output.

Conceptual example:

~~~text
cache_key =
  tenant_id
  + authorization_scope
  + release_variant
  + resource_id
~~~

Never put raw access tokens into cache keys or logs. Account for invalidation when membership or permissions change.

### 9.3. Avoid Unpartitioned Shared Caches

A candidate may write objects in a new format that stable misreads, or vice versa. Shared caches can also leak responses across tenants if keys omit tenant scope.

During rollout:

- Version cache keys/schemas.
- Use separate namespaces when needed.
- Define clear TTLs and invalidation rules.
- Never cache responses containing sensitive data beyond policy.
- Test for cross-tenant and cross-version cache collisions.

## 10. Service-to-Service Identity and Least Privilege

### 10.1. Every Workload Needs Its Own Identity

Do not share one credential across stable, candidate, and admin workloads. Each workload needs a distinct identity to bound privileges and support auditing.

Examples:

- `orders-api-candidate` reads/writes only the `orders` table within required scope.
- `orders-migration` holds DDL permissions only during an approved window.
- `preview-gateway` routes solely to candidate services.
- `test-runner` calls only synthetic test endpoints.
- `release-controller` updates routes only in permitted environments.

### 10.2. mTLS and Service Meshes

mTLS authenticates peer workloads and encrypts service-to-service traffic. Pair it with authorization policies so only approved workloads can call the candidate.

mTLS does not replace business authorization. A service holding a valid certificate is not implicitly authorized to read every tenant or call every endpoint.

### 10.3. Dedicated Database Roles

Candidates must not run as database superusers. Create tailored roles:

- `SELECT`/`INSERT`/`UPDATE` strictly on required tables.
- No privileges to create users or databases.
- No access to administrative schemas.
- Separate migration roles from runtime roles.
- Formal credential rotation procedures.
- Query or privileged operation auditing per policy.

If a candidate requires schema changes, grant migration privileges to a dedicated job and revoke them afterward.

## 11. Kubernetes RBAC and ServiceAccounts

### 11.1. Separating Runtime and Deploy Permissions

Runtime Pods normally do not need permission to edit Deployments, read all Secrets in a namespace, or create other Pods. Deployment controllers/CI/CD hold scoped workload-update rights instead.

Give the candidate its own `ServiceAccount` and disable automatic token mounting if the app does not call the Kubernetes API.

### 11.2. Example Read-Only Pod Role in the Preview Namespace

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  namespace: preview
  name: candidate-observer
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
~~~

This Role permits only reading Pods in the `preview` namespace. Do not grant `secrets`, `pods/exec`, wildcards, or `cluster-admin` without explicit justification.

### 11.3. Do Not Share Namespace Admin Privileges

A tester may need filtered logs or dashboards without needing:

- `kubectl exec` into Pods.
- Reading all Secrets.
- Creating privileged Pods.
- Modifying `NetworkPolicy`.
- Replacing `Service`/`Ingress`.
- Reading node credentials.
- Creating `RoleBinding` objects.

Separate observability log/metric access from Kubernetes API access. Logs must be redacted and tenant-scoped.

### 11.4. Admission Policies

Use admission policies to block unsafe candidate configurations:

- Prevent candidate Services from creating public `LoadBalancer` endpoints without approval.
- Disallow privileged Pods or `hostNetwork`.
- Require resource limits and security contexts.
- Require images from trusted registries with immutable digests.
- Require dedicated `ServiceAccount` usage.
- Block `hostPath` or dangerous capabilities.
- Require release/environment labels.

Test admission policies to ensure they neither break valid workloads nor leave bypasses via other namespaces.

## 12. Protecting Feature Flags and Cohort Membership

### 12.1. Feature Flags Are Not Authorization

Feature flags determine which code paths are active. They do not verify whether a caller is authorized to access data or operations.

A tester with a new feature enabled must still pass authorization checks for each API and resource.

### 12.2. Membership Source of Truth

Cohort membership should live in an owned, audited system:

- Identity groups.
- Entitlement services.
- Experimentation platforms.
- Approved allowlists.
- Beta tenant registries.

Never hardcode user lists in source code or client bundles.

### 12.3. Feature Flag Policies

Each critical flag should define a flag ID and owner, environment, release/candidate version, cohort rules, tenant/user scope, expiration date, default behavior when the flag service fails, audit history, kill switch, and revocation procedure.

For sensitive features, default to fail-closed or a defined safe behavior. Never let a flag-service outage expose candidate features to all users.

### 12.4. Sticky Assignments

Cohort assignment should remain consistent within a session or workflow. If a user hits the candidate during order creation and then hits stable during payment, the two versions may handle state incompatibly.

Use controlled sticky assignment keyed by verified subject/tenant or workflow ID. Never store mutable assignment state on the client where users can tamper with it to escalate access.

## 13. CI/CD and Release Control Permissions

### 13.1. Separating Pipeline Identities

CI artifact builders do not need production deploy rights. Separate:

- Build identity: produces artifacts and writes to registry.
- Test identity: runs tests in test environments.
- Promotion identity: updates desired state upon approval.
- Runtime identity: accesses runtime dependencies.
- Operator identity: performs audited emergency operations.

Each identity carries its own scope and appropriate credential lifetime.

### 13.2. Approvals and Environment Protection

Production/preview releases may require required reviewers, protected branches/environments, policy checks, artifact signatures/provenance, change tickets, time-bound approvals, and separation of duties for high-risk changes.

Never allow pipelines triggered by untrusted pull requests to access production secrets or mutate production routes.

### 13.3. Protecting Artifacts and Manifests

- Use immutable image digests or artifact versions.
- Verify signatures/provenance prior to deploy.
- Restrict who can push production images.
- Disallow mutable tags from substituting for approved digests.
- Review changes to `Ingress`, `Service`, `NetworkPolicy`, and RBAC.
- Record release IDs and desired-state revisions.
- Maintain rollback policies and audits.

### 13.4. Never Allow Candidates to Self-Escalate

Candidate applications must never grant themselves additional privileges by editing roles, policies, or feature flags. Control-plane changes must flow through separate identities and proper approvals.

## 14. Secrets, Certificates, and Sensitive Data

### 14.1. Secret Management

- Store secrets in a secret manager or equivalent protected store.
- Scope secrets by environment and workload identity.
- Never bake secrets into images.
- Never commit secrets to Git.
- Never pass secrets in query strings.
- Never log secrets in logs/traces.
- Rotate temporary credentials once testing concludes.

### 14.2. Short-Lived Credentials

Prefer short-lived credentials over shared long-lived keys. When a tester leaves a cohort or a release ends, revoke associated sessions/entitlements and credentials.

### 14.3. Certificates and mTLS

Certificates require workload-identifying subjects/SANs, trusted issuers, reasonable lifetimes, automated rotation or clear runbooks, revocation capabilities upon identity compromise, and separate private keys between candidate and stable where feasible.

### 14.4. Data Classification

Classify data as public, internal, confidential, and restricted/regulated. Each class carries distinct access, export, retention, and masking rules. Running a test cohort never downgrades data classification.

## 15. Logging, Monitoring, and Auditing

### 15.1. What Must Audits Record?

Record:

- Who was added to or removed from a cohort.
- Who approved preview access.
- Which user/service called the candidate.
- Which release/version/route was invoked.
- Allow/deny decisions.
- Tenant/resource scope.
- Feature flag changes.
- Network/security policy changes.
- Secret access metadata.
- Who promoted, paused, aborted, or rolled back.

Never write access tokens, passwords, private keys, or full sensitive payloads to audit logs.

### 15.2. Logs and Traces with Tenant/Release Context

Attach controlled attributes: Release ID, service/version, environment, cohort label, protected tenant reference or pseudonymous ID, authorization decision, and route/region.

Avoid high-cardinality labels like raw user IDs on metrics. Detailed records belong in access-controlled audit logs.

### 15.3. Alerts

Alert on out-of-cohort requests hitting the candidate, abnormal spikes in deny rates, direct origin hits, candidate Pods calling unallowlisted dependencies, unusual secret accesses, out-of-pipeline Role/`NetworkPolicy` edits, failed cross-tenant access tests, preview routes remaining open past expiration, or feature flags enabled outside release scope.

## 16. Security Testing for Test Cohorts

### 16.1. Positive Path Testing

Confirm valid testers:

- Authenticate using approved identities.
- Hold active memberships.
- Route to the intended candidate.
- Access only their granted tenants/resources.
- Execute only permitted actions.
- Complete test flows without admin privileges.

### 16.2. Negative Path Testing

Prove invalid requests are rejected:

- Missing tokens.
- Invalid token signatures.
- Expired tokens.
- Wrong issuer/audience.
- Out-of-cohort users.
- Revoked cohort members.
- Self-supplied `X-Test-Group` or `X-Tenant-ID` headers.
- Cross-tenant access attempts.
- Direct origin or Pod calls.
- Admin API calls.
- Staging credentials used against production.
- Candidate route calls after preview expiration.

Verify response codes, logs, audits, and absence of side effects.

### 16.3. Bypass Path Testing

Do not test solely via public URLs. Check paths that could bypass the gateway:

- Origin IP/hostname.
- Internal load balancers.
- `NodePort`.
- `ClusterIP` from other namespaces.
- Alternate API Gateway routes.
- IPv6 endpoints.
- Direct service-to-service calls.
- Cloud management endpoints.
- Legacy preview aliases.

Run tests strictly within authorized environments and never scan systems out of scope.

### 16.4. Isolation Testing

- Tenant A cannot read tenant B data.
- Candidate cannot read Secrets from other namespaces.
- Testers cannot `exec` into Pods.
- Candidate cannot invoke administrative APIs.
- Caches never serve responses from another cohort.
- Logs/traces do not expose sensitive payloads.
- Test runners cannot write production data.

### 16.5. Fail-Closed Testing

Define behavior beforehand if the identity provider, membership service, or feature flag service becomes unreachable.

For cohort-restricted features, fail closed or fall back safely to stable rather than exposing the candidate to everyone. When availability requires it, use bounded-TTL entitlement caches with clear policy; never cache indefinitely.

## 17. Integrating with Recreate, Rolling Update, Blue-Green, and Canary

### 17.1. Recreate

In Recreate, the old version stops before the new version serves traffic. Protection requires blocking candidate routes until authN/authZ are ready, using environment-appropriate secrets and service identities, withholding public listeners until policies are applied, validating data and permissions before opening traffic, and keeping a plan to close routes if smoke tests uncover security flaws.

### 17.2. Rolling Update

While old and new Pods coexist:

- Both versions must enforce equivalent security policies.
- Never grant new Pods broader permissions merely for debugging.
- `NetworkPolicy` must match candidate labels and namespaces accurately.
- Shared caches/sessions must preserve tenant isolation.
- Audits must distinguish versions.
- Rollbacks must not revert to blocked vulnerable images if policy forbids it.

### 17.3. Blue-Green

Two pools coexist, yet only the gateway may route traffic. Blue and Green need separate identities if permissions differ, explicit secret scopes, restricted network access, data compatibility and tenant boundaries, approved/policy-checked route cutovers, and origins blocked from direct calls. During rollback, routing back to the old pool passes through the exact same authorization layer.

Never expose a public debug backdoor to Green while Blue is serving production.

### 17.4. Canary

Canary requires both routing rules and membership/authorization:

- Cohort assignment based on verified identity.
- Candidate weight capped by policy.
- Out-of-cohort users cannot self-select the candidate.
- Tenants and routes are constrained.
- Kill switch returns candidate traffic to 0.
- Audits record cohort decisions and versions.
- Membership-service failures fall back to fail-closed or stable.

### 17.5. Summary Matrix

| Strategy | Primary Access Control | Additional Checks |
|---|---|---|
| Recreate | AuthN/AuthZ and route gates prior to traffic | Do not expose origin early; validate policy on new instances |
| Rolling Update | Consistent policies across old and new Pods | `NetworkPolicy`, `ServiceAccount`, and cache/session isolation |
| Blue-Green | Gateway routes only to permitted pool | Private origins, identities, and permissions across both pools |
| Canary | Verified cohort membership plus traffic split | Header spoofing defense, tenant isolation, kill switch |

## 18. Revoking Access and Closing Testing

Once testing concludes:

1. Return candidate routes/weights to the state defined by release policy.
2. Disable feature flags or close preview endpoints.
3. Remove users/tenants from the cohort.
4. Revoke sessions/tokens or shorten TTLs per policy.
5. Delete temporary credentials and rotate issued secrets.
6. Revoke temporary Roles/RoleBindings and temporary CI permissions.
7. Remove or lock preview DNS/Ingress entries.
8. Verify origins and internal routes are no longer open out of scope.
9. Clean up datasets/snapshots per retention schedules.
10. Retain audit logs and release evidence per policy.
11. Verify neither stable nor candidate retains unintended access paths.

Do not simply remove a URL from documentation and consider testing closed. Verify actual routes, identities, networks, and credentials.

## 19. Incident Response When Out-of-Scope Access Is Detected

If an out-of-cohort user or service accesses the candidate:

1. Record the timestamp, identity, release, route, and accessed resources.
2. Identify the entry path: gateway, origin, internal service, or credential.
3. Pause promotion and close candidate routes if necessary.
4. Revoke affected tokens/sessions/credentials.
5. Block the access source or faulty policy.
6. Inspect access logs, audits, traces, and data access records.
7. Identify what data was read, altered, or exported.
8. Reconcile affected tenants and business records.
9. Restore configuration/network policies from a known-good revision.
10. Verify no bypass paths remain on the candidate.
11. Notify stakeholders per organizational incident/security procedures.
12. Reopen only after negative tests and authorization gates pass.

If credential exposure is suspected, do not merely block an IP; rotate/revoke credentials and audit other identities holding equivalent permissions.

## 20. Hands-On Exercise: Protecting the `orders-api` Canary Cohort

### Objective

Deploy `orders-api` candidate V2 accessible solely to approved QA testers and beta tenants. Learners must prove out-of-cohort users cannot reach the candidate via gateway, origin, or internal services, and valid testers can access only data within their assigned tenant.

### Prerequisites

- Kubernetes cluster or cloud test environment.
- Stable V1 and candidate V2.
- Gateway/Ingress with OIDC authentication.
- Identity provider and QA/beta groups.
- Service/tenant authorization.
- `NetworkPolicy` or firewall/security groups.
- Test database with at least two tenants.
- Feature flag/cohort assignment service.
- Audit logs and dashboards.
- Synthetic test data.

### Step 1 — Define the Cohort

1. Create group `orders-beta-testers`.
2. Assign approved test identities.
3. Add tenant A to the beta scope.
4. Set release ID and expiration.
5. Record owner and granted permissions.
6. Exclude admin or export permissions unless needed.

### Step 2 — Secure Gateway and Origin

1. Enable OIDC authentication on the preview route.
2. Strip client-supplied identity headers.
3. Attach cohort context from verified claims.
4. Restrict origin to accept traffic solely from the gateway.
5. Set the candidate Service to internal-only.
6. Apply `NetworkPolicy` allowing the gateway and approved dependencies.
7. Attempt direct origin/Service access and confirm it is blocked.

### Step 3 — Verify Authorization

Execute test cases:

- Tester in tenant A reads tenant A order: allowed.
- Out-of-cohort user calls candidate: denied.
- Tester in tenant A reads tenant B order: denied.
- Client sends `X-Test-Group`: does not grant access.
- Expired token: denied.
- Tester calls admin API: denied.
- Candidate service calls out-of-scope database: blocked.

Record status codes, audit decisions, and verify zero side effects.

### Step 4 — Verify Canary Routing

1. Set candidate weight per policy.
2. Verify only valid cohorts route to candidate.
3. Verify out-of-cohort users always hit stable or are denied per policy.
4. Attempt cookie/header tampering to force candidate routing.
5. Verify sticky assignment within a workflow.
6. Verify logs distinguish stable/candidate without leaking tokens.

### Step 5 — Revoke and Close Testing

1. Remove one tester from the cohort.
2. Verify old access tokens/sessions are revoked within SLA.
3. Disable preview route or expire release scope.
4. Revoke temporary credentials.
5. Verify origin is unreachable.
6. Verify `NetworkPolicy` and RBAC remain in desired state.
7. Preserve audit records.

### Results Table

| Test Case | Identity/Tenant | Access Path | Expected Result | Actual Result |
|---|---|---|---|---|
| Valid tester | QA / tenant A | Preview gateway | Allow within scope |  |
| Out-of-cohort user | External / tenant A | Preview gateway | Deny or route to stable per policy |  |
| Header spoofing | External / tenant A | Preview gateway | Must not reach candidate |  |
| Cross-tenant | QA / tenant A reads B | Application API | Deny |  |
| Direct origin | External | Origin IP/hostname | Block |  |
| Direct Service | Untrusted Pod | ClusterIP | Block |  |
| Expired token | QA / tenant A | Preview gateway | Deny |  |
| Revoked member | Removed QA user | Preview gateway | Deny within revocation SLA |  |
| Admin API | Beta tester | Candidate API | Deny |  |

### Analysis Questions

- Why does a 5% traffic split not protect a candidate from out-of-cohort users?
- Why can client-supplied `X-Test-Group` headers not serve as proof of membership?
- Why must the backend still check authorization even after the gateway authenticates the user?
- How do you block direct origin access?
- Does `NetworkPolicy` replace application authorization?
- Why must tenant IDs in URLs/bodies be validated against identity claims?
- How can cache keys omitting tenant or release variants cause data leaks?
- When the membership service is unreachable, should you fail open or fail closed?
- What permissions do testers need to test without becoming admins?
- Which permissions and routes must be revoked when the release concludes?

### Completion Criteria

- Cohort defines owner, scope, and expiration.
- Authentication validates tokens, issuers, and audiences.
- Authorization defaults to deny.
- Client-supplied headers cannot spoof membership.
- Tenant isolation is enforced at the application layer.
- Origins and candidate Services have no bypass paths.
- `NetworkPolicy`/RBAC/`ServiceAccount` restrict scope properly.
- Secrets and test data are protected.
- Negative tests confirm out-of-scope requests are rejected.
- Revocation and cleanup are verified.
- Audit logs record allow/deny decisions and policy changes.

## 21. Test Cohort Protection Checklist

- [ ] Cohort has a release ID, owner, scope, and expiration.
- [ ] Membership comes from a trusted identity/entitlement source.
- [ ] Tokens are verified for signature, issuer, audience, and expiry.
- [ ] Client-supplied headers/cookies/query parameters are never trusted.
- [ ] Gateway strips spoofed headers and forwards only verified context.
- [ ] Application authorizes each resource and tenant.
- [ ] Authorization defaults to deny.
- [ ] Preview URLs are never treated as secrets.
- [ ] Origins accept traffic only from authorized gateways/backends.
- [ ] Candidate Services are non-public unless required.
- [ ] `NetworkPolicy`/firewalls restrict both ingress and egress.
- [ ] `ServiceAccount` and RBAC follow least privilege.
- [ ] Runtime roles are separated from deploy/migration roles.
- [ ] Secrets are never baked into images or logs.
- [ ] Database roles and data scopes are restricted.
- [ ] Test data is synthetic or masked per policy.
- [ ] Caches/sessions partition by tenant and release as needed.
- [ ] Feature flags do not replace authorization.
- [ ] Canary assignment relies on verified identities.
- [ ] CI/CD enforces environment protection and artifact verification.
- [ ] Audits cover membership, routes, policies, and secret accesses.
- [ ] Negative tests cover direct origin, spoofed headers, and cross-tenant access.
- [ ] Fail-closed or stable-fallback behavior exists if the identity service fails.
- [ ] Procedures exist to revoke users/sessions/credentials.
- [ ] Preview routes and temporary access are closed post-testing.
- [ ] An incident runbook exists for out-of-scope access.

## 22. Self-Assessment

Learners complete this lesson when they can demonstrate that only identities belonging to an approved cohort can reach the candidate within the permitted tenant, route, and time window. Learners must prove bypass vectors—such as direct origin access, spoofed headers, internal Service calls, and expired credentials—are blocked.

**Mistakes to avoid:** treating a Canary percentage as authorization; relying on obscure URLs or IP allowlists as the sole defense; trusting client-supplied headers; checking permissions only at the gateway; granting testers admin rights; leaving candidate egress and database privileges too wide; sharing caches without tenant scope; and forgetting to close preview routes post-release.

The end result is a cleanly bounded test cohort: identities are verified, permissions are enforced at every layer, traffic flows strictly through approved paths, data and dependencies are isolated, every decision is audited, and access is revoked as soon as testing ends.

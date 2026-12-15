# API authentication policy

## 1. What is an API authentication policy?

An **API authentication policy** is the set of rules defining what identity evidence an API accepts, what authentication strength is required, and which conditions must be met before a request is processed. Policies may vary by caller, API type, data sensitivity, action, device, environment, and risk at the time of the request.

A public read-only API may require no sign-in. An API viewing customer profiles may require a user access token with matching scopes. An administrative API may require a recent phishing-resistant passkey or MFA. An internal API between two workloads may require workload identity or mTLS. These decisions must be expressed as testable, consistently enforced policies.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, API authentication policy ties together credentials, tokens, sessions, assurance, service identity, authorization, and trust boundaries. A strong policy makes clear who is calling, whom they represent, whether the evidence is strong and fresh enough, which API the token belongs to, whether permissions cover the resource/action, and what happens when context is missing or untrustworthy.

After this lesson, learners will be able to:

- Distinguish authentication policy from authorization policy.
- Model decisions across principal, client, tenant, resource, action, and context.
- Choose authentication methods, assurance, and freshness according to risk.
- Define requirements for issuer, audience, token type, scope, and claims.
- Apply RBAC, ABAC, and relationship-based authorization.
- Separate Policy Administration, Decision, Enforcement, and Information Points.
- Design default-deny, least privilege, and step-up.
- Manage policy versions, caching, revocation, and permission changes.
- Emit useful audit logs without exposing credentials or sensitive data.
- Test policies with valid requests, wrong contexts, missing permissions, and distributed edge cases.

## 2. Authentication policy vs. authorization policy

The two policies work together while answering different questions.

- **Authentication policy:** what evidence is accepted to verify the caller or user? Are MFA, passkeys, certificates, reauthentication, or tight freshness bounds required?
- **Authorization policy:** what actions is the verified principal permitted to perform on which resources, within which tenant and context?

For example, a support agent may sign in successfully using a passkey. Authentication policy concludes the principal is verified with sufficient assurance. Authorization policy must still verify whether the agent is assigned to that customer case, allowed to view the requested fields, and operating under a valid purpose.

| Scenario | Authentication policy | Authorization policy |
| --- | --- | --- |
| Reading a customer profile | Token from trusted issuer, valid user session | Permission to read that specific customer/case |
| Exporting financial reports | Recent phishing-resistant MFA | Export role, tenant, and permitted report scope |
| Service calling inventory API | Valid workload identity or client certificate | `reserve` scope and stock resource permission |
| Deleting an API key | Reauthentication or step-up | Only owner/admin may revoke the key |
| Accessing public API | May require no identity | Return only public content and enforce quotas |

Never treat successful authentication as a substitute for permission checks. Conversely, caller-supplied roles or scopes can never substitute for authentication evidence.

## 3. Policies must identify the principal and caller context

A single request may carry multiple identities. Policies must distinguish them instead of collapsing them into one user ID.

Common attributes:

- **Principal/subject:** verified user or workload.
- **Client:** OAuth application or integration sending the request.
- **Actor:** component directly executing the action.
- **Tenant:** organization or data partition.
- **Issuer:** system that issued the token or assertion.
- **Audience:** target API/resource server intended to receive the token.
- **Authentication context:** method, timestamp, assurance, and MFA.
- **Device/workload context:** device, namespace, service account, or posture.
- **Network context:** network source, proxy, estimated location, or risk signals.
- **Resource/action:** target object and requested operation.
- **Purpose:** permitted business purpose if required by the domain.

Never trust tenant, role, device trust, or user ID values merely because they appear in JSON or headers. Attributes must originate from verified tokens, internal registries, policy information points, or authenticated channels.

### 3.1. Subject, actor, and client

A backend may call an API on behalf of a user. In that case:
- Subject is the user whose authority is delegated.
- Actor is the service making the request.
- Client is the application that initiated the flow.
- Audience is the resource server receiving the token.

Policy may require both subject and actor to be authorized. For instance, the user may view profiles, yet the service calling on their behalf must belong to a trusted integration allowlist. Never inject a user ID into a header to simulate delegation.

### 3.2. Tenant binding

In multi-tenant SaaS, tenant is a critical authorization boundary. Policy must verify the principal holds membership in the tenant, the resource belongs to that tenant, and the client is allowed to operate in that tenant.

Never trust a tenant ID read from a query string unchecked. If the API accepts a tenant parameter, the server must cross-check it against verified membership/organization context. Never allow a token for tenant A to access resources in tenant B simply because the caller swapped an ID.

## 4. Constructing policy decisions

An API decision typically evaluates multiple attributes. Conceptually:

~~~text
allow_request =
    trusted_issuer
    AND valid_token_profile
    AND authenticated_principal
    AND trusted_client_or_actor
    AND correct_audience
    AND authentication_context_satisfies_policy
    AND tenant_membership_is_valid
    AND principal_is_authorized_for_resource
    AND action_is_allowed
    AND business_context_is_valid
    AND risk_policy_allows
~~~

If any mandatory condition fails or cannot be verified, the policy must produce a deterministic outcome: deny, challenge/step-up, or contract-defined error handling. Never permit by default when a policy service times out or a claim is missing.

### 4.1. Per-request policy decisions

Permissions must not be evaluated once at login and cached forever across all APIs. Permissions change, sessions get revoked, resources change owners, and risk context rises.

On every request, the API must:
1. Verify credential/token/session.
2. Resolve principal and context.
3. Identify the specific resource/action.
4. Evaluate current policy.
5. Enforce allow or deny.
6. Emit appropriate audit logs.

Decisions may be cached briefly to reduce latency, provided cache keys bind principal, resource, action, tenant, policy version, and a suitable expiry. Caching is discussed in its own section.

### 4.2. Policy outcomes

Not every request yields only allow or deny. A policy engine may return:
- **Permit:** request proceeds within defined bounds.
- **Deny:** request is rejected.
- **Challenge/Step-up:** stronger or fresher proof is required.
- **Not applicable:** this policy does not apply; evaluate composition rules.
- **Indeterminate:** unable to reach a reliable decision due to errors or missing data.

The API must specify how each outcome is handled. In particular, an indeterminate outcome caused by a dependency error must never become a permit.

## 5. Risk-based authentication requirements

Not all endpoints demand identical authentication rigor. Policies can classify endpoints by the impact of compromise.

| API/action category | Authentication requirements to consider |
| --- | --- |
| Public content | No user authentication required; still enforce abuse controls |
| Routine user profiles | Valid session/token, matching audience and scope |
| Sensitive personal data | Recent authentication, appropriate assurance, and risk checks |
| Bulk data export | Step-up, explicit purpose, quotas, and possibly approval |
| Changing email/recovery/MFA | Strong reauthentication and security notifications |
| Administrative operations | Phishing-resistant MFA, device/workload trust, and shorter sessions |
| Service-to-service | Workload identity, mTLS, or appropriate client authentication |

This classification is illustrative. API and data owners must establish requirements based on threat models, laws, contracts, and business impact.

### 5.1. Assurance and authentication methods

Policies should never inspect merely a vague flag like `authenticated=true`. Map methods and assurance explicitly:
- Password alone.
- Password paired with TOTP or push.
- Passkey/WebAuthn with user verification.
- Phishing-resistant FIDO2 security key.
- Client certificate/mTLS for workloads.
- Federation assertion from a trusted issuer.

Not all MFA resists phishing. SMS/TOTP can be relayed; push notifications suffer from fatigue. For high-impact actions, policy should prefer methods with origin binding or proof-of-possession.

When using `ACR`/`AMR`, understand the issuer's semantics and internal mappings. Never assume every `AMR` value `"mfa"` carries identical assurance. Trust claims only from configured issuers with explicit contracts.

### 5.2. Freshness and reauthentication

A valid session may rely on an authentication event too old for sensitive actions. Policies can require authentication time within a freshness window alongside an assurance level.

Distinguish:
- Token issue time.
- User authentication time.
- Session creation time.
- Last activity time.
- MFA completion time.
- Credential enrollment/change time.

A refresh token can mint a fresh access token without user reauthentication. A newly minted token does not prove the user just authenticated. Rely on appropriate claims/events such as `auth_time` or verified server-side authentication context.

### 5.3. Step-up

If the current context falls short, the API can return a challenge or step-up-required state. Once the user completes step-up, the server must:
- Verify the result from the issuer.
- Bind it to the principal and session.
- Check freshness, assurance, and method.
- Bind it to the action/resource/transaction when needed.
- Re-evaluate authorization.
- Never disclose data before the final decision is permit.

Step-up only strengthens authentication context. It never grants extra resource permissions.

## 6. Token policy: issuer, audience, type, and claims

Tokens form part of the authentication context, yet a valid signature alone is insufficient. Policy must specify which token profiles are accepted.

| Attribute | Policy question |
| --- | --- |
| Issuer | Which authorization server issued the token? |
| Audience | Which API/resource server was the token minted for? |
| Token type/profile | Is it an access token, ID token, client assertion, or another type? |
| Subject | Does the token represent a user or a service? |
| Client ID | Which application received the token? |
| Scope/role | Which coarse-grained permissions does the token carry? |
| Expiry/`nbf` | Is the token currently within its validity window? |
| Authentication context | Which method, assurance, and auth time are asserted? |
| Tenant | Is the token/context bound to the right organization? |
| Confirmation/sender constraint | Is the token bound to the caller's key/certificate? |

### 6.1. Issuer allowlist

Accept only configured issuers. Never automatically trust an issuer from client-supplied claims or metadata. When multiple issuers serve an API, subject mappings must preserve issuer context so two principals sharing the same `sub` are never conflated.

### 6.2. Audience and token type

Audience must identify the current API as an intended consumer. A token issued for the reporting API must not be accepted at the payroll API simply because the same issuer signed it. Resource servers must also separate ID tokens from access tokens per profile.

Reject wildcard audiences or missing audiences when the profile requires explicit audiences. Never guess token types solely because a payload parses as JWT.

### 6.3. Scope is not a complete policy

Scopes usually express API-level or action-group permissions. They do not prove the principal has a relationship to a specific resource. A token carrying scope `customer:read` still cannot read every customer unless object-level policies permit it.

Scopes must combine with tenant, resource ownership, relationships, purpose, and business state.

## 7. Authorization models: RBAC, ABAC, and ReBAC

API policies commonly use one or more authorization models.

### 7.1. RBAC — Role-Based Access Control

RBAC assigns permissions via roles. Examples:
- `support-agent` can read assigned tickets.
- `finance-analyst` can view reports within their unit.
- `security-admin` can manage security policies.

RBAC is straightforward to manage and review. Risks include role bloat, misassignment by job title, or overly broad privileges. Roles need owners, clear scope, approval workflows, and periodic reviews.

### 7.2. ABAC — Attribute-Based Access Control

ABAC makes decisions from attributes of the subject, resource, action, and environment.

Example:
- `Subject.department = support`.
- `Resource.tenant = tenant-A`.
- `Action = read`.
- `Environment.device_posture = managed`.
- `Request.purpose = assigned_case`.

Policy permits access when all mandatory conditions hold. ABAC is flexible but demands rigorous management of attribute quality, authoritative sources, freshness, and missing-value handling.

### 7.3. ReBAC — Relationship-Based Access Control

ReBAC evaluates relationships between principals and resources. Examples:
- User is assigned to a support case.
- Manager oversees an employee.
- User is the owner of a document.
- Service belongs to a project authorized to read a repository.

Relationships must be maintained by authoritative sources with full lifecycles. Never infer relationships merely from email domains or display names.

### 7.4. Combining models

A policy may use roles to express job functions, ABAC to constrain tenant/device/time, and ReBAC to verify object relationships.

Example: user holds role `support-agent`, belongs to tenant A, is assigned to case 123, and holds a session meeting required assurance. Only when every condition holds may the user read customer profiles linked to that case.

## 8. Policy architecture: PAP, PDP, PEP, and PIP

Policy architectures typically separate rule authoring, decision evaluation, and enforcement.

| Component | Responsibility |
| --- | --- |
| **PAP — Policy Administration Point** | Author, review, version, and publish policies |
| **PDP — Policy Decision Point** | Evaluate requests/contexts and return decisions |
| **PEP — Policy Enforcement Point** | Block or allow requests based on decisions |
| **PIP — Policy Information Point** | Supply attributes such as memberships, device posture, resource owners, or risk |
| **Policy store** | Persist policy versions and metadata |
| **Audit/decision log** | Record decisions, policy versions, and reason codes |

~~~mermaid
flowchart LR
    A[Policy author / owner] --> PAP[PAP: publish policy]
    PAP --> S[(Versioned policy store)]
    PEP[PEP: API / gateway] --> PDP[PDP: evaluate]
    PDP --> S
    PDP --> PIP[PIP: trusted attributes]
    PIP --> PDP
    PDP --> PEP
    PEP --> R[Allow / deny / step-up]
    PDP --> L[Decision audit]
~~~

### 8.1. PEPs must fail safely

The PEP is the final enforcement point. If the PDP times out or mandatory attributes cannot be verified, the PEP must follow an explicit policy. For sensitive data, the default is typically deny or safe retry/step-up. Never permit requests merely because the policy engine failed to respond.

Short-lived cached decisions may be used when policy explicitly defines eligibility and stale tolerances. Never rely on indefinitely stale caches in place of current evaluations.

### 8.2. Policy composition

A single request may fall under multiple policies: organization baseline, API-specific rules, tenant policies, resource-owner rules, and emergency restrictions. Define precedence and combination rules explicitly. For example, explicit deny overrides permit—yet this must be clearly specified so two services never interpret conflicts differently.

Never depend on arbitrary evaluation ordering. Policy conflicts should be caught during publication or testing.

## 9. Default-deny and least privilege

Default-deny means a request is allowed only when an explicit rule permits it. If no policy exists, no rule matches, or mandatory attributes cannot be verified, the request is denied.

Least privilege restricts authority by:
- Specific principal.
- Specific client/workload.
- Specific audience/resource server.
- Specific scope/action.
- Specific resource/tenant.
- Time and purpose.
- Authentication assurance where required.

Avoid:
- Wildcard scopes across all APIs.
- Default admin roles for services.
- Trusting all users sharing an email domain.
- Allowing arbitrary resource IDs simply because a token is valid.
- Granting temporary permissions without expiration.
- "Allow all internal network" policies.

### 9.1. Explicit deny and deny reasons

Explicit denies are valuable for suspended accounts, disabled tenants, restricted resources, or incident locks. Keep structured deny reasons internal; external responses must not leak sensitive details.

Never tell unauthenticated callers "user exists but is suspended" if doing so enables account enumeration.

## 10. Policies by resource and action

Policies must evaluate exact resources and actions. Different actions carry different impacts:
- read metadata.
- read sensitive fields.
- create.
- update.
- delete.
- export/download.
- share/delegate.
- approve.
- administer.

Holding a role does not imply access to every action on a resource. For example, a `support-agent` may view order status without permission to export full payment histories or change account ownership.

### 10.1. Object-level authorization

A common vulnerability arises when APIs check scopes or roles only at the route level and then fetch objects by client-supplied IDs. An attacker swaps the ID to access someone else's data (BOLA/IDOR).

The backend must:
1. Resolve the verified principal.
2. Load the resource within safe tenant/partition bounds.
3. Verify relationship/ownership.
4. Check the action.
5. Apply field-level policies if needed.
6. Return only permitted data.

Never load all sensitive data and hide fields in the frontend. Authorization must occur before responses containing data leave the server.

### 10.2. Field-level policy

A user may be allowed to read names and statuses while barred from national IDs, payment details, or health records. The API must project/select permitted fields on the backend according to policy. Never rely on CSS, JavaScript, or hidden fields to protect data already sent to the browser.

## 11. Contextual and risk-based policies

APIs may evaluate additional context:
- Authentication freshness and assurance.
- Managed/compliant device status.
- Workload identity and deployment environment.
- Source network or anomaly signals.
- Request time and behavioral patterns.
- Transaction amount or data volume.
- Recently changed/recovered credentials.
- Account/session risk state.

Risk signals are not always definitive. Policies must define how missing, stale, or conflicting signals are handled. Never treat IP geolocation as identity proof. Use signals as supplementary attributes with privacy considerations.

### 11.1. Action-driven step-up

Examples:
- `GET` routine profile: valid session and read permission.
- `GET` payment details: recent authentication within policy window and sufficient assurance.
- `POST` change recovery email: strong reauthentication, transaction binding, and notification.
- `POST` bulk export: step-up, purpose, quota, and additional approval.

After step-up, re-run policy against the resource/action. Never permanently elevate roles or scopes.

### 11.2. Risk-based does not mean arbitrary

Decisions require reason codes and policy versions so they remain explainable, auditable, and reproducible. Never let an unchecked model or risk score automatically grant administrative access. Define thresholds, owners, reviews, fallbacks, and controlled override workflows.

## 12. Policy caching, freshness, and revocation

Caching policy decisions lowers latency, yet risks keeping revoked permissions active.

Cache keys must include all factors shaping the decision:
- Principal/subject.
- Issuer/client.
- Tenant.
- Resource/action or policy route.
- Relevant context.
- Policy version.
- Resource/relationship version if applicable.

TTLs must match risk. Admin privileges, sensitive data, and account disablements may require fresher checks or invalidation events.

### 12.1. Cache invalidation

When roles, memberships, resource owners, or policies change:
- Emit invalidation events.
- Increment subject/resource/policy versions.
- Shorten TTLs for sensitive decisions.
- Check revocation state directly on high-risk requests if needed.
- Monitor cross-region propagation delays.

Never assume event buses deliver instantaneously. Maintain reconciliation or bounded maximum staleness windows.

### 12.2. Token claims can become stale

Issued tokens can hold role/scope snapshots. If permissions are revoked afterward, the API needs a strategy: short token lifetimes, introspection, denylists, policy lookups, or revocation events. The choice depends on latency budgets and revocation SLAs.

Never rely on long-lived access tokens as the sole source of permissions for high-impact actions.

## 13. API policies for service-to-service traffic

Service-to-service policies verify workloads and limit privileges to their intended tasks.

A request may require:
- Workload identity from a trusted issuer.
- Exact API audience.
- Narrow scopes.
- mTLS or sender-constrained tokens.
- Matching environment and namespace.
- Active service owner.
- Resource/action within the workload's scope.
- No out-of-policy delegation.

Examples:
- `order-worker` may reserve stock, not delete inventory.
- `reporting-job` reads aggregated data only.
- `backup-agent` writes to backup stores, cannot delete immutable backups.
- `CI deployer` updates staging only; production requires separate approval and identity.

Never rely on network zones as the sole policy. Internal workloads can be compromised; identity and authorization remain mandatory.

## 14. Policies for delegated APIs and confused deputies

When a service acts on behalf of a user, policies must track both user subject and service actor. A standalone service token does not prove delegated user authority.

Verify:
- User is authenticated and active.
- Client/service is authorized to perform delegation.
- Delegation scope and audience match.
- User holds permission on the resource/action.
- Service holds technical permission to execute the operation.
- Context and transaction are bound.
- Audit records both subject and actor.

Confused deputy attacks happen when a privileged service executes requests for an under-privileged caller. Prevent this by never using service privileges to bypass user authorization and never trusting client-supplied user IDs.

## 15. Policy changes, versioning, and governance

Policies are access-control code. A flawed change can expose data to unintended principals or break the entire API.

Governance should include:
- Owners for each policy/domain.
- Versioning and changelogs.
- Review/approval prior to publishing.
- Automated test cases attached to policies.
- Static validation and conflict detection.
- Controlled rollouts.
- Version rollback capabilities.
- Audit trails of who changed what and when.
- Periodic access reviews.
- Controlled emergency deny/revoke paths.

Never edit production policies directly without traceability. Policy changes must be tested for both permit and deny cases.

### 15.1. Policy as code

Policy-as-code uses dedicated languages or engines to store policies in version control, review them like code, and run automated tests. For example, a policy engine evaluates principal/resource/action/context inputs and returns structured decisions.

Never store secrets inside policy engines. Inputs must be verified beforehand; policies should decide solely on context with clear provenance and integrity.

## 16. Auditing, privacy, and explainability

Useful decision logs answer:
- Who made the request?
- Which client/service sent it?
- Which resource/action?
- Which tenant?
- Which policy version?
- Was the decision permit, deny, or challenge?
- Which reason code?
- Which authentication context was used?
- Which attributes came from which sources?
- Which correlation ID links the services?

Never log passwords, raw tokens, cookies, private keys, OTPs, or full sensitive payloads. Use principal references, token IDs/keyed references, and privacy-minimized resource IDs per policy. Restrict log read access and set retention policies.

Users may need notification when actions require step-up or are denied. External messages should give helpful guidance without disclosing internal policies, other users' account states, or fraud detection signals.

## 17. Threat model and common policy mistakes

| Threat/mistake | How it happens | Controls |
| --- | --- | --- |
| **Authentication bypass** | Route misses middleware or secondary endpoint skips policy | Route inventory, default-deny, and negative tests |
| **Overbroad scope** | Token carries wider permissions than needed | Narrow scopes, dedicated audiences, least privilege |
| **BOLA/IDOR** | Principal swaps resource ID | Backend object-level authorization |
| **Tenant confusion** | Client alters tenant context | Membership and resource tenant binding |
| **Role spoofing** | Untrusted header/claim treated as role | Verified issuer, strip external headers, trusted attributes |
| **Stale authorization** | Cache/token retains revoked permissions | TTLs, invalidation, versioning, and revocation strategy |
| **Weak MFA policy** | Every `AMR=mfa` treated as equivalent assurance | Issuer mapping, phishing-resistant rules, reviews |
| **Step-up bypass** | API returns data before challenge or accepts wrong-resource grant | Backend gates and transaction binding |
| **PDP outage fail-open** | Policy engine fails and PEP permits | Default-deny or bounded fallback |
| **Policy conflict** | Permit/deny rules lack clear precedence | Composition semantics and conflict tests |
| **Confused deputy** | High-privilege service acts for user | Subject/actor binding and delegated authorization |
| **Policy cache leak** | Cache key omits tenant or resource | Complete cache keys and partitioning |
| **Claim injection** | Caller supplies role/tenant/device claims | Use verified sources only |
| **Insider policy abuse** | Admin edits policy for unauthorized access | Separation of duties, approvals, and auditing |
| **Information disclosure** | Errors reveal account/resource existence | Response normalization and internal reason codes |
| **Risk signal manipulation** | Caller spoofs device/network context | Trusted PIP, freshness, and integrity |

## 18. Example: policy for an API accessing customer data

A customer support application calls an API to read profiles. Policy requires:
- User token from internal issuer.
- Audience is customer API.
- Recent authentication and suitable MFA when reading sensitive fields.
- Client is the registered support portal.
- User holds role `support-agent`.
- User is assigned to the active case.
- Customer record belongs to the case's tenant.
- Purpose is case handling.
- Return only necessary fields.

~~~mermaid
flowchart TD
    A[API request] --> B[Verify token profile]
    B --> C{Issuer, audience, expiry OK?}
    C -- No --> X[Deny]
    C -- Yes --> D[Resolve subject, client, tenant]
    D --> E[Check role and case assignment]
    E --> F{Resource and purpose allowed?}
    F -- No --> X
    F -- Yes --> G{Sensitive fields?}
    G -- No --> H[Return allowed projection]
    G -- Yes --> I{Fresh auth and assurance?}
    I -- No --> J[Step-up required]
    I -- Yes --> H
    J --> K[Verify step-up context]
    K --> L{Same principal and transaction?}
    L -- No --> X
    L -- Yes --> H
~~~

If the user just completed MFA but is not assigned to the case, the policy still denies. If the user holds the case assignment but authentication is too old for sensitive fields, the policy requires step-up. After step-up, the API re-evaluates authorization and returns only the permitted projection.

## 19. Testing API authentication policies

| Test case | Expected result |
| --- | --- |
| Valid issuer, valid audience, sufficient scope, permitted resource | Permit |
| Valid signature from untrusted issuer | Deny |
| Token audience for another API | Deny |
| ID token sent to resource API | Deny per profile |
| Token expired or before `nbf` | Deny |
| Valid token missing scope | Deny |
| Sufficient scope but resource belongs to another tenant | Deny |
| Correct role without object relationship | Deny |
| Authorized user with stale auth freshness | Step-up |
| MFA claim from untrusted issuer | Does not raise assurance |
| Step-up matches principal but wrong transaction/resource | Deny |
| Account suspended after token issuance | Deny per revocation policy |
| PDP timeout | Fail-safe per policy; never permit by default |
| PIP returns stale/unknown attributes | Deny or challenge per rule |
| Stale policy cache after revocation | Invalidation or TTL prevents prolonged stale access |
| Two conflicting policies | Outcome follows defined precedence |
| Client sends spoofed `X-Role`/`X-Tenant` | Stripped/ignored |
| Service token calling out-of-audience API | Deny |
| Delegated request missing actor context | Deny |
| User authorized but service actor unauthorized | Deny |
| Resource ID altered after step-up | Transaction binding blocks reuse |
| Faulty policy version rollout | Rollback and audit |
| Error response | No account/resource/policy secrets disclosed |
| Audit event | Contains subject, actor, action, decision, policy version; no raw tokens |

### 19.1. Combinatorial policy test matrix

Beyond testing single conditions, verify attribute combinations:
- Valid principal + right tenant + right resource.
- Valid principal + wrong tenant.
- Valid role + missing relationship.
- Sufficient scope + wrong audience.
- Sufficient assurance + expired freshness.
- Sufficient freshness + low assurance.
- Valid user + disallowed client.
- Valid workload + wrong environment.
- PDP succeeds + PIP stale.
- Cached permit + new explicit deny policy.

Policy tests must include both positive and negative cases. Never test only a single happy path.

## 20. Policy review checklist

| Question | Sign of good design |
| --- | --- |
| Are authentication and authorization separated? | Identity proof differs from permission decisions |
| Are principal/client/actor explicit? | Delegation has no ambiguity |
| Are tenant/resource/action bound? | Caller-supplied IDs are never blindly trusted |
| Are issuer/audience/token type allowlisted? | Tokens match the intended resource server |
| Are assurance/freshness tiered by risk? | Sensitive endpoints enforce dedicated policies |
| Are MFA methods properly mapped? | Not all MFA treated as equivalent |
| Do RBAC/ABAC/ReBAC have owners? | Roles, attributes, and relationships come from trusted sources |
| Are PDP/PEP/PIP/PAP responsibilities clear? | No gaps in decision or enforcement |
| Is default-deny enforced? | Missing/unknown never defaults to permit |
| Is object/field-level authorization enforced? | Backend validates before returning data |
| Does step-up bind to transactions? | Same principal, resource, action, and expiry |
| Do caches include versioning and invalidation? | Revocations/policy changes propagate within SLA |
| Do PDP/PIP outages have fallbacks? | Fail-safe with bounded stale-context tolerance |
| Are policy changes reviewed? | Versioning, approvals, tests, and rollbacks |
| Are audit logs sufficient for investigation? | Decisions, reasons, actors, and policy versions recorded |
| Is privacy protected? | No tokens/secrets or excessive data logged |
| Are negative/combinatorial tests present? | Wrong tenant, audience, relationship, stale context, and outages |

### Self-check scenarios

**Scenario 1:** A user has a valid token and scope `customer:read`. Can they read every customer profile?

**Answer:** No. The API must still verify tenant, relationship, ownership/case assignment, and field-level policies for the specific resource.

**Scenario 2:** An API requires MFA. Can any `AMR` value containing `mfa` be treated as phishing-resistant?

**Answer:** No. You must understand the issuer's semantics and actual method. TOTP or SMS can still be phished/relayed; sensitive policies may require appropriate passkeys/security keys.

**Scenario 3:** The PDP times out. Should the request proceed because the user already signed in successfully?

**Answer:** Not by default. Authentication does not replace authorization. The PEP must apply the defined fallback—typically deny or retry for sensitive data.

**Scenario 4:** A user just completed step-up to view profile A, then switches the resource ID to profile B. Can the grant be reused?

**Answer:** No, if the grant is bound to the resource/transaction. The backend must re-evaluate authorization for B.

**Scenario 5:** A policy cache permits access, yet a manager just revoked the role. Can the stale cache be used indefinitely?

**Answer:** No. You need risk-aligned TTLs, invalidation/versioning, and a maximum staleness period.

**Scenario 6:** A service has permission to read all profiles. A user calls the service requesting someone else's profile. Can the service use its own privileges to allow it?

**Answer:** No. You must check delegated permissions of both user and service actor to prevent confused deputy attacks.

**Scenario 7:** A client sends a valid tenant ID in a request, yet the principal lacks membership. Does the policy permit access?

**Answer:** No. Tenant must be verified through membership/issuer context and resource binding, not merely because the ID exists.

## 21. Key takeaways

**API authentication policy defines the identity evidence and context required before a request is processed; authorization policy determines what the principal may do on a specific resource.** A complete policy evaluates principal, client/actor, issuer, audience, assurance, freshness, tenant, resource, action, purpose, and risk context.

Combine RBAC/ABAC/ReBAC appropriately, separate PAP/PDP/PEP/PIP clearly, and enforce default-deny and least privilege. Gateways can validate tokens and route-level scopes, yet backends must still enforce object/field-level authorization. Step-up elevates authentication context only—it does not grant permissions. Manage policy versioning, cache invalidation, revocation, auditing, and combinatorial tests so access remains consistent even across distributed failures or dependency outages.

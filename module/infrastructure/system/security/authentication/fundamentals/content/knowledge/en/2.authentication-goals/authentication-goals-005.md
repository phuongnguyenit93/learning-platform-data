# Supporting Authorization

## 1. Why Is Authentication the Foundation of Authorization?

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, learners study how systems verify identity using credentials, passwords, MFA, passkeys, certificates, tokens, and sessions; while also understanding risks of phishing, replay, login abuse, identity linking, and account recovery. A major goal of all those mechanisms is **supporting authorization** (or access control): providing sufficiently trustworthy identity information so the system can decide who is permitted to perform which action on which resource, under what conditions.

The two concepts are closely related yet serve distinct duties:

| Question | Authentication | Authorization |
|---|---|---|
| What the system must determine | Who is the requesting subject, and how did they prove their identity? | Is that subject permitted to perform this specific action on this specific resource? |
| Typical inputs | Credentials, MFA results, verified sessions, tokens, subject identifiers | Authenticated identity, roles, permissions, ownership relations, policies, request context |
| Output | A verified identity/authentication context, or failure | Allow or deny an action |
| Example | Alice logs in successfully with a passkey | Alice can view invoice A but cannot delete invoice B |

**A successful login does not mean permission to access every resource.** Even someone authenticated with high confidence may lack permission to view data belonging to another customer. Conversely, a strict authorization policy still fails if an attacker can spoof the identity that the policy relies on.

After this lesson, learners should be able to:

- Distinguish authentication evidence from authorization decisions.
- Identify identity attributes that the authorization layer can trust and their limitations.
- Design a flow from login and session/token validation to permission checks at an API or service.
- Recognize privilege escalation risks when identity is misbound, sessions are hijacked, permission data is stale, or checks happen only in the UI.
- Know when to require re-authentication or additional MFA for sensitive operations.

## 2. The Trust Chain from Credential to Access Decision

Authorization should use only an **identity context established by a trusted system**. In systems with a dedicated Identity Provider (IdP) or login service, the basic flow is:

```mermaid
flowchart TD
    A["User or workload presents credential"] --> B["Authentication component verifies evidence"]
    B --> C{"Authentication valid?"}
    C -->|No| D["Deny or require additional authentication"]
    C -->|Yes| E["Create session/token and attach verified identity"]
    E --> F["API validates session/token"]
    F --> G["Load policy, permissions, and resource relationship"]
    G --> H{"Authorized for this action?"}
    H -->|Yes| I["Execute operation"]
    H -->|No| J["Deny access"]
```

Pay attention to two trust boundaries:

1. **From caller's device/app into the authentication server:** username, password, passkey assertion, OTP code, or certificate is data to verify; never trust a client's assertion that the user is already logged in.
2. **From session/token into the resource-owning service:** the service must verify validity and issuer, then **enforce its own permission policy** for the requested operation. A valid token is only one part of the conditions for allowing access.

In some architectures, the same service handles both authentication and authorization; in others, an API Gateway validates the token while the business service checks permissions. Regardless of layout, each access enforcement point requires trustworthy guarantees about identity and applicable policy.

### Identity Context Authorization Typically Needs

| Attribute | Purpose | Security notes |
|---|---|---|
| `issuer` (`iss`) and `subject` (`sub`) | Identify the subject within an issuer's scope; used as identity reference key | Combine both issuer and subject when trusting multiple IdPs; never rely solely on display name/email |
| Current tenant/organization | Restrict data and policies to the right organization | Must verify membership and selected tenant; never trust URL parameters or client-entered headers independently |
| Account status | Block disabled, locked, or revoked accounts | Status can change after token issuance; sensitive decisions require freshness checks |
| `auth_time` or authentication timestamp | Know the latest authentication time to require fresh auth for critical actions | Do not equate token issuance time with actual identity proof time |
| `amr` / `acr` when supported | Provide information about authentication method or assurance level | Trust claims only from configured and verified issuers; meaning depends on IdP policy |
| Session ID, expiration, revocation state | Maintain or terminate login context | An active session does not guarantee permissions haven't changed |
| Roles, groups, scopes, entitlements | Provide signals for permission policy | Can become stale, vary in scope, and do not replace resource-specific checks |

Stable identifiers matter greatly: email addresses can change, be recycled, or remain unverified; display names easily collide. If a resource ownership policy stores `ownerSubjectId`, a new account with the same email must never automatically inherit the previous subject's resources.

## 3. How Authentication Trust Level Affects Permission Decisions

Authorization can require not only “logged in” but also **how and when authentication occurred**:

- **Passwords:** can establish a subject when properly verified, yet are easily entered on phishing sites or exposed in other attacks. Permission policies should not treat password-only sessions as sufficient for high-risk actions.
- **MFA:** adds evidence beyond a password. However, OTPs can be phished or relayed in real time; phishing resistance depends on factor type and flow design.
- **Passkey/WebAuthn:** relies on public-key cryptography and validates binding to the site origin (origin/RP ID), resisting phishing better than passwords and traditional OTP codes when properly implemented.
- **Certificates and mTLS:** can prove the identity of a connecting client or workload. A valid service certificate does not automatically imply which end user behind that service is authorized on which record.
- **Tokens and sessions:** carry or reference an authentication result across multiple requests. Stealing a token or session cookie can cause an API to accept a formally valid identity used by an unauthorized party.

For example, an accounting app may allow viewing invoices after login, but require fresh authentication with a strong method before changing the payout bank account. This condition is commonly called **step-up authentication**. Step-up supplies additional evidence to policy; once step-up succeeds, the system must still check whether that person has permission to edit bank details.

A policy can be expressed as:

```text
ALLOW if:
  identity_authenticated
  AND account_active
  AND permitted_tenant_match
  AND has_permission_on_resource
  AND (if sensitive_action: auth_sufficiently_strong_and_fresh)
```

There is no universal rule that “using MFA gives admin access” or “a token with `amr=mfa` can transfer money.” Those are two separate decisions that must be explicitly defined by policy.

## 4. How Does Authenticated Identity Enter Authorization Models?

After authentication, a system may apply one or a combination of models:

| Model | How identity is used | Example |
|---|---|---|
| RBAC — Role-Based Access Control | Look up the subject's active roles | `ACCOUNTANT` can view accounting reports |
| ABAC — Attribute-Based Access Control | Compare attributes of subject, resource, and context | Employees in branch A can approve branch A transactions within limits |
| ReBAC — Relationship-Based Access Control | Evaluate relationships between subject and resource | Document creator, shared user, or project member can read the document |
| Scope-based policies | Limit actions an app/token is allowed to request | Client granted `invoices:read` but not `invoices:write` |

A scope limits a token/client's capabilities within a domain; it is **not a default proof that the user has permission on every resource**. For instance, a token carrying `invoices:read` still does not permit reading invoices belonging to another tenant.

Consider document `doc-42` in tenant `north`, owned by Alice. Both Alice and Bob authenticated successfully; Bob even used stronger MFA. A rule stating “only the owner or shared users may read” still allows Alice and denies Bob if Bob is not on the share list. Login strength does not override ownership rules.

## 5. Designing Permission Checks Where Resources Are Used

A secure API flow must answer in sequence:

1. **Does this request have a valid identity?** Validate the session cookie or token per the system's mechanism; deny if unverifiable.
2. **What scope does this identity belong to?** Determine effective `issuer`, `subject`, and tenant. Verify the user actually belongs to the tenant in multi-tenant systems.
3. **What action is requested on which resource?** Fetch the actual object from the data store and identify the action `read`, `update`, `delete`, etc.
4. **Does current policy allow it?** Check roles, ACL/ownership relationships, status, scopes, and contextual conditions; deny by default if evidence is missing.
5. **Does the action require extra assurance?** For high-risk actions, check the strength and freshness of the authentication; if unmet, initiate step-up via a request-forgery-protected flow.

The Java example below illustrates **business-layer policy logic**, assuming `AuthContext` was constructed from a middleware-verified session/token. `Document` and `MembershipService` are illustrative types, not mandatory libraries:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

record AuthContext(
    String issuer,
    String subjectId,
    String tenantId,
    Instant authenticatedAt,
    boolean strongAuthentication
) {}

record Document(String id, String tenantId, String ownerSubjectId) {}

enum Action { READ, DELETE }

interface MembershipService {
    boolean isActiveMember(String subjectId, String tenantId);
    boolean canReadDocument(String subjectId, String documentId);
    boolean canDeleteDocument(String subjectId, String documentId);
}

final class DocumentPolicy {
    private final MembershipService memberships;
    private final Clock clock;

    DocumentPolicy(MembershipService memberships, Clock clock) {
        this.memberships = memberships;
        this.clock = clock;
    }

    boolean allowed(AuthContext actor, Document doc, Action action) {
        if (actor == null || doc == null || action == null) return false;

        // tenantId must come from a server-verified context.
        if (!doc.tenantId().equals(actor.tenantId())) return false;
        if (!memberships.isActiveMember(actor.subjectId(), actor.tenantId())) {
            return false;
        }

        boolean isOwner = doc.ownerSubjectId().equals(actor.subjectId());
        boolean hasPermission = switch (action) {
            case READ -> isOwner
                || memberships.canReadDocument(actor.subjectId(), doc.id());
            case DELETE -> memberships.canDeleteDocument(actor.subjectId(), doc.id());
        };
        if (!hasPermission) return false;

        if (action == Action.DELETE) {
            Instant cutoff = clock.instant().minus(Duration.ofMinutes(10));
            return actor.strongAuthentication()
                && actor.authenticatedAt() != null
                && !actor.authenticatedAt().isBefore(cutoff);
        }
        return true;
    }
}
```

Here:

- `subjectId` must correspond to a verified identity; in multi-IdP systems, normalize the subject key together with `issuer` to prevent `sub` collisions across issuers.
- Delete permission comes from `MembershipService`/server-side permission stores, never from an `isAdmin=true` flag sent by the browser.
- Read permission checks both tenant and relationship to the specific document, preventing **Broken Object Level Authorization (BOLA/IDOR)**.
- `strongAuthentication` is a trusted result established by the authentication system per policy, not a self-declared boolean from the request. Authentication time is compared against the server clock.
- In production apps, permission enforcement must be tied to the actual read/write operation; account for concurrent updates and avoid checking one object then acting on another.

When unauthenticated, APIs typically return `401 Unauthorized` (or redirect to login depending on protocol). When authenticated but lacking permission, APIs typically return `403 Forbidden`; some systems intentionally return `404` to avoid leaking resource existence. Never expose secrets, token contents, or sensitive details in error messages.

## 6. Tokens, Sessions, and the Difference Between Authentication and Granting Access

### Distinguishing ID tokens, access tokens, and session cookies

**OpenID Connect (OIDC)** provides ID tokens for clients to confirm a login event and user identity matching the token's audience (`aud`). **OAuth 2.0** provides an authorization framework for clients to obtain access tokens to access resources within granted scopes. An API should not treat an ID token meant for a UI application as an API access pass.

When an API receives an access token, validation depends on token format and deployment model:

- For JWTs accepted by the API: verify signature with trusted keys, allowed algorithms, `iss`, `aud`, expiration (`exp`), not-before (`nbf`) if present, and relevant conditions.
- For opaque tokens: look up or introspect via a trusted component per deployment contract.
- For session cookies: look up server-side session or verify protected session mechanism; enforce appropriate `Secure`, `HttpOnly`, `SameSite`, and CSRF defenses when cookies authenticate state-changing requests.

**A valid token is not an allow decision**: the API must still check required scopes, account/tenant, current permissions, and resource relationships. Never take a client token and decode the JWT payload without signature verification to decide identity.

### Permissions can change while a session is still alive

Suppose an administrator removes Alice's payment-approval role at 14:00, but an access token issued at 13:55 remains valid until 14:25. If the API trusts only roles embedded inside the token, Alice can keep approving payments until the token expires. This is an **authorization data freshness** issue, not simply flawed authentication.

Depending on risk, systems may use short-lived tokens, fetch updated permissions from a service, use short-TTL permission caches, policy/permission versioning, introspection, revocation mechanisms, or force new sessions. No single measure fits every system; set stale-permission tolerance windows based on the impact of each operation.

Logout, account lock, credential reset, or detected session hijacking must also trigger session invalidation/restriction per policy. With self-contained tokens, merely waiting for `exp` may not satisfy immediate revocation requirements.

## 7. Identity Linking, Account Recovery, and Delegated Access

### Linking multiple login methods

A person may use a password, a passkey, and an external login provider for the same account. What the system must protect is **accurately binding credentials/identities to the same internal subject**.

For instance, two IdPs returning the email `an@example.com` is insufficient to automatically conclude they are the same subject. Emails can be unverified, reassigned, or recycled. Linking workflows should require proof that the user controls both the existing account and the new credential, while logging the addition/removal of login methods.

If linked incorrectly, an attacker can become “Alice” at the authentication layer, then legitimately pass all authorization rules granted to Alice. That is why identity lifecycle management is foundational to authorization.

### Account recovery and changing authentication factors

“Forgot password”, MFA reset, primary email change, or passkey recovery flows must be treated as **sensitive operations capable of transferring identity control**. If recovery is vastly weaker than everyday login, attackers will take a detour to own the account and inherit its access rights.

Measures to consider include risk-commensurate verification, alerts to existing channels, rate limiting, audit logging, forced re-authentication, and revoking/re-evaluating old sessions after critical events.

### Delegated access is not unconditional impersonation

One service may call another **on behalf of a user**. Preserve at least two pieces of information: which application/service is calling, and which user is represented within what permission scope. Never use broad service credentials to bypass end-user permissions. In OAuth, client permissions, scopes, audiences, and appropriate token-exchange/delegation mechanisms must be interpreted in proper context.

Similarly, an admin “view as user” feature requires dedicated permissions, justification, time limits, and auditing; it must never erase the identity of the administrator who initiated the action.

## 8. Common Mistakes When Using Authentication as Authorization Basis

| Mistake | Scenario | Remediation |
|---|---|---|
| Checking only “logged in” | Alice changes the URL ID to view Bob's order | Enforce object-level authorization on backend, including tenant and ownership |
| Trusting roles from UI or headers | Client edits `role=admin` in request | Derive permissions solely from verified server-side sources |
| Accepting wrong-audience tokens | API accepts an ID token or an access token issued for another API | Validate token type per contract, `aud`, `iss`, and endpoint policy |
| Skipping token signature verification | Attacker modifies `sub` or `scope` inside JWT payload | Validate signature and required claims before use |
| Stale permissions persist too long | User with revoked rights keeps using an unexpired token | Define freshness, caching, and revocation aligned with risk |
| Confusing authentication strength with permission | Anyone with MFA can delete data | Check **both delete permission and** strong/recent authentication conditions |
| Using email as subject key | New account with same email inherits previous person's data | Use stable identifiers scoped to issuer and secure linking flows |
| Not preventing replay/session hijack | Attacker reuses leaked cookie/token | Protect token transit and storage, shorten lifetimes, detect abuse, sender-constrain where appropriate |
| Ignoring tenant context | Tenant A member accesses Tenant B resources | Verify membership, tenant, and resource relationship in every decision |
| Only hiding UI buttons | UI hides “Delete” button while API remains callable directly | Enforce authorization on the server along the actual execution path |

Login controls defending against credential stuffing, brute force, and phishing reduce the chance attackers obtain an authentication context. Nevertheless, **a hijacked session can still pass through the authentication layer**; least privilege, resource-level checks, session lifetimes, and additional risk signals help contain damage.

## 9. Testing the Authentication–Authorization Boundary

When building an endpoint such as `GET /tenants/{tenantId}/documents/{documentId}`, test both identity and permissions:

| Case | Expected result |
|---|---|
| No valid session/token | Deny and require authentication |
| Logged in, right tenant, document owner | Allow read if other policy conditions are satisfied |
| Logged in, same tenant, neither owner nor shared | Deny |
| Logged in, authorized in tenant A, requesting tenant B resource | Deny |
| Wrong `aud`, expired, or invalid-signature token | Deny before using claims |
| Account locked or permission revoked during live session | Deny within designed permission update latency |
| Has delete permission, but authentication too weak or too old | Require step-up or deny delete operation |
| Document ID swapped in URL or body | Cannot bypass authorization on the actual resource |
| Email changed, IdP linked, or authentication factor reset | Does not automatically inherit another identity's permissions; sessions handled per policy |

Beyond functional testing, emit audit logs with subject, action, resource, allow/deny outcome, and appropriate reason codes. Logs must avoid containing passwords, secret assertions, OTPs, access tokens, or session cookies. Monitoring anomalous denials can help detect resource ID enumeration or permission exploitation.

## 10. Scenario Exercise

An expense management system has three employees: An, Binh, and Chi. An owns reimbursement request `E-17`; Binh is an accountant permitted to view all requests in tenant `T1`; Chi is an employee of tenant `T2`. All three authenticated successfully. Chi signed in with a passkey, while An and Binh used passwords with MFA.

Suppose policy states: the owner or an accountant in the same tenant may view a request; only accountants may approve; approving over 50 million VND requires appropriate MFA and authentication within the past 10 minutes.

- An can view `E-17` as owner but does not inherently have approval permission.
- Binh can view and may approve `E-17` if authorization conditions hold; for large amounts, strong and fresh authentication is also required.
- Chi cannot view `E-17` because of the different tenant, despite using a phishing-resistant passkey.
- If Binh just had the accountant role revoked, the system must enforce its permission freshness rule; Binh still holding a login cookie does not prove the role remains valid.

From this scenario, answer for yourself: where will the system fetch the accountant role from, at which layer will it check tenant, which authentication timestamp will it check, and how will it avoid reusing stale permissions when roles just changed?

## 11. Design Takeaways

A request is permitted when **identity has been verified with sufficient trust** and **current policy permits that subject to perform the action on the specific resource**. Authentication strength can serve as an additional condition, but never replaces authorization.

In practice, always define clearly: who proves identity, who issues and validates tokens/sessions, who supplies permission data, who enforces decisions at the resource, and how quickly permission changes take effect. These boundaries connect credential design, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery to the ultimate goal: **only the right subject, with the right permissions, in the right context is allowed access**.

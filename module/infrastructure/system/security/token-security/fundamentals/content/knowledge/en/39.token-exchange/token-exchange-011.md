# Preventing Privilege Escalation in Token Exchange

## 1. Why can token exchange become a privilege escalation path?

In systems using OAuth 2.0/OIDC, an application often receives an **access token** for an edge API and then needs to call internal services on behalf of a user. **OAuth 2.0 Token Exchange** (RFC 8693) lets a party present an existing token to an **Authorization Server / Security Token Service (STS)** to request a new token better suited to the recipient, usage scope, or delegation chain.

The ability to issue new tokens **does not automatically guarantee security**: if the STS trusts any `scope`, `audience`, `resource`, role, or tenant sent by the requester, an attacker can turn a low-privilege token into a high-privilege token. This lesson focuses on a design invariant: **exchange only translates or narrows permissions according to verified policy; it never creates additional privileges out of an input token**.

The operational context is the secure token lifecycle: tokens may be JWT or opaque; access tokens may be validated by signature or introspection depending on architecture; refresh tokens govern session lifecycle and must not automatically be treated as sufficient proof to request extra privileges. Regardless of token format, **the issuer of the target token** must independently determine granted permissions. Resource Servers trust target tokens only after checking issuer, audience, lifetime, and their own authorization policies.

After this lesson, learners can identify where authorization checks are enforced during token exchange, design *downscoping*, handle inter-service delegation, distinguish renaming scopes from genuine privilege expansion, and construct anti-escalation test cases.

## 2. Accurately understanding entities and permissions in an exchange

A request per RFC 8693 typically uses `grant_type=urn:ietf:params:oauth:grant-type:token-exchange`, accompanied by `subject_token` and `subject_token_type`. Requests may include `actor_token`, `actor_token_type`, `scope`, `resource`, `audience`, and `requested_token_type` if supported by the system. Clients calling the endpoint must be authenticated per Authorization Server policy; merely holding a token string does not entitle a caller to exchange it for any token type.

| Component | Significance for preserving/narrowing permissions |
| --- | --- |
| `subject_token` | Proof of the subject and previously granted context; token validity and intended usage must be verified. |
| Exchanging client / actor | Identity of the service calling the STS; must be allowed to perform exchange and act on behalf of the subject in the specific context. |
| Requested `scope` | **Untrusted input request**. The STS decides whether it falls within permitted permissions. |
| `audience` / `resource` | Target API; must be permitted to receive tokens for this subject/client, disallowing arbitrary selection of sensitive audiences. |
| `sub`, `act`, tenant, related claims | Express who the subject is, who is performing the action, and organizational boundaries; never take these values directly from client-asserted inputs. |
| Issued token | Valid only at the target audience, with permissions, lifetime, and constraints approved by the STS. |

**Delegation** means service A acts on behalf of user U; the target token can represent `sub=U` and actor A via the `act` claim if supported by the format and profile in use. **Impersonation** carries different semantics and may not surface the actor in the same way. The STS must enforce policy for the exact model rather than inferring permissions merely from the presence of `sub` or `act`.

With OIDC, **ID tokens provide authentication information to clients** and must never automatically be converted into access tokens authorized to call APIs. Applications must distinguish identity proof from action authorization.

## 3. Authorization invariant: target permissions must have a valid origin

In a system where source and target share **the same permission set**, the right intuition is:

```text
Granted permissions <= permissions validly delegated for the current context

Allowed = Requested
          ∩ SubjectAllowed
          ∩ ActorDelegable
          ∩ ClientAllowed
          ∩ TargetPolicyAllowed
```

This is a **mental model of constraint intersections**, not a standard formula mandated by RFC 8693. All sets must use **the same permission semantics** prior to intersection. If a request demands permissions outside `Allowed`, the STS should reject the invalid request (typically rejecting the entire request so the client notices the failure) rather than silently escalating privileges.

In practice, an external API may use `orders.read`, while an internal service uses `inventory:orders:view`. Two different scope strings **cannot be compared via string inclusion**. An explicit, auditable permission mapping is required:

```text
Source permission:    orders.read
Approved mapping:     orders.read -> inventory:orders:view
Requested permission: inventory:orders:view
Outcome:              Eligible for issuance, if client, actor, tenant, and target API are all valid.

Source permission:    orders.read
Requested permission: orders.refund
Outcome:              Denied, because no refund authority was delegated.
```

Therefore, **preventing privilege escalation** means not increasing effective action capabilities after accounting for identity, target resource, conditions, and permission mappings; it does not mean every target token must literally contain a string subset of the source scope string. A token with a seemingly narrow scope whose `aud` is switched to an admin API can still drastically increase effective privileges.

### Mandatory attributes to constrain during exchange

1. **Subject and trusted origin:** verify issuer, signature or introspection, token type, active status, `exp`/`nbf` timestamps, and policy permitting this token type as exchange input. A token valid only for a source API is not automatically eligible for submission to any STS.
2. **Client/actor identity:** authenticate the client, check permission to call exchange, check delegation relationship with the subject, and require a valid `actor_token` if applicable. A service account does not gain a user's privileges merely by asserting that user's `sub`.
3. **Target usage:** enforce an audience/resource allowlist; evaluate subject and actor permissions at the target resource itself. Never issue a multi-audience token when a single audience suffices.
4. **Functional permissions:** map scopes or roles via explicit policy, rejecting any unmapped/unauthorized scopes. Never blindly copy `roles`, `groups`, `admin=true`, or all claims from the source token into the target token.
5. **Tenant and data boundaries:** tenant, organization, ownership, and per-record access bounds must originate from verified context. Permission to read tenant A's orders can never be exchanged for permission to read tenant B's orders.
6. **Lifetime and holder binding:** target tokens should be short-lived without arbitrarily extending delegated authority; account for revocation, logout events, device/key binding (mTLS or DPoP when supported), and token-copying risks.

## 4. Secure exchange flow between two services

Suppose logged-in user U is permitted only to view orders. The Gateway passes a token associated with U to Service A; A wants to call Service B to fetch order details. Service B uses internal scope `orders.detail.read`.

```mermaid
sequenceDiagram
    participant U as User U
    participant A as Service A
    participant STS as Authorization Server / STS
    participant B as Service B
    U->>A: Request to view order (source token)
    A->>STS: Token exchange + audience B + read scope
    STS->>STS: Verify token, client/actor, tenant, scope mapping, and policy
    alt All permissions and constraints valid
        STS-->>A: Access token for B, read scope, short TTL
        A->>B: Request + target access token
        B->>B: Check iss, aud, exp, scope, and permission on order
        B-->>A: Permitted data
    else Missing permission / wrong audience / wrong tenant
        STS-->>A: Deny exchange
    end
```

Decision points exist at both the **STS** and **Service B**. The STS controls token issuance; B must still enforce resource-access rules (*object-level authorization*), such as whether `order-789` belongs to the permitted tenant and user. Never treat the STS granting `orders.detail.read` as permission to read every order.

### HTTP example: valid request

The illustrative example below uses fictional domains, placeholder token strings, and assumes the STS supports RFC 8693. Clients need an appropriate authentication method (mTLS, `private_key_jwt`, client secret, etc. per config); never put real credentials in examples.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials-placeholder>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<validated-source-access-token>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=https%3A%2F%2Forders.internal.example.test&
scope=orders.detail.read
```

This payload is split across lines for readability; real requests must be properly form-encoded without line breaks corrupting values. The STS verifies the client, source token, and approved mapping `orders.read` → `orders.detail.read` before emitting an illustrative response:

```json
{
  "access_token": "<short-lived-token-for-orders-service>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.detail.read"
}
```

If the target access token is a JWT, claims can convey illustrative semantics like (tenant name and claim structure are application conventions, not RFC defaults):

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders.internal.example.test",
  "scope": "orders.detail.read",
  "tenant_id": "tenant-A",
  "act": { "sub": "service-A" },
  "exp": 1900000300,
  "iat": 1900000000
}
```

The JWT example describes **logical claims** rather than a signed token. If the target token is opaque, the Resource Server must fetch relevant details via a trusted mechanism such as introspection and verify the same policy.

### Example of a denied request

Service A only holds read permissions but sends `scope=orders.refund` attempting to issue a refund. Client A being allowed to call the STS does not mean it has permission to refund on U's behalf. Finding no matching mapping and delegation authority, the STS rejects, for example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": "invalid_scope",
  "error_description": "Requested scope is not authorized for this exchange"
}
```

Error details are illustrative and must not disclose sensitive internal policy data. For disallowed or unsupported audiences/resources, RFC 8693 also defines the `invalid_target` error.

## 5. Policy at the STS: granting via allowlists

Avoid two dangerous practices: (a) copying the caller's requested `scope` straight into the new token; (b) copying all `roles`/`claims` of the source token and swapping only `aud`. Both can cause **privilege laundering** (legitimizing elevated privileges via a fresh token).

The Java pseudocode below expresses the control order. `verify`, `mapScopes`, `mayExchange`, and policy functions are security components that must be genuinely implemented—not built-in Spring Security APIs:

```java
ExchangeResult exchange(ExchangeRequest req, AuthenticatedClient client) {
    VerifiedToken subject = verifier.verifySubjectToken(req.subjectToken());
    TargetPolicy target = targets.requireAllowed(req.audience());

    if (!subject.isActive() || !client.mayExchangeTo(target)) {
        return ExchangeResult.denied("access_denied");
    }
    if (!delegationPolicy.mayActFor(client, subject, target)) {
        return ExchangeResult.denied("access_denied");
    }
    if (!tenantPolicy.allows(subject.tenant(), client, target)) {
        return ExchangeResult.denied("access_denied");
    }

    // All scopes below are normalized to the target API's semantics.
    Set<String> requested = target.parseRequestedScopes(req.scope());
    Set<String> sourceMapped = scopePolicy.mapScopes(subject, target);
    Set<String> delegated = delegationPolicy.allowedTargetScopes(client, subject, target);
    Set<String> clientAllowed = client.allowedScopesFor(target);
    Set<String> allowed = intersection(
        sourceMapped, delegated, clientAllowed, target.allowedScopes());

    // Fail closed: never grant any scope outside allowed.
    if (!allowed.containsAll(requested) || requested.isEmpty()) {
        return ExchangeResult.denied("invalid_scope");
    }

    return issuer.issueAccessToken(
        subject.verifiedSubject(), client.verifiedActor(), target.audience(),
        requested, subject.tenant(), tokenLifetimePolicy.limit(subject, target));
}
```

In production, also add token type/issuer validation, proof-of-possession if present, resource-binding policies, multi-tier delegation trails, revoked session checks, and claim consistency checks. `subject.verifiedSubject()` must come from verified proof; `client` must be the freshly authenticated identity, not a self-declared `client_id` string in the body.

If `scope` is omitted, **never default to all permissions held by the subject or client**. Grant only a minimal, explicitly configured default scope for the target API; if no safe default exists, deny the request. Elevated capabilities like `admin`, `refund`, `impersonate`, `offline_access`, or cross-tenant rights must flow through dedicated authorization paths and matching evidence (such as user consent, step-up authentication, or formal approval), never emerging spontaneously from exchange.

## 6. Scenarios that commonly cause privilege escalation

| Scenario | Common flaw | Required control |
| --- | --- | --- |
| `orders.read` → `orders.refund` | STS copies `scope` from request | Explicit permission mapping; deny `orders.refund` if unauthorized. |
| Audience A token → admin API B | STS swaps `aud` without considering sensitivity | Target API allowlist and independent permission checks for B. |
| Tenant A → tenant B | Client sends `tenant_id=B` and STS trusts it immediately | Derive tenant from trusted source and also enforce record-level access policy. |
| Service A on behalf of U → service admin rights | Checks only A's permissions, ignoring U's permissions | Verify subject, actor/client, delegation relationship, and usage purpose. |
| Token issued by untrusted issuer | Only decodes JWT, skips signature/issuer validation | Verify trust config, algorithm, keys, audience, and token status. |
| Chain A → B → C | B drops initial actor/constraints on subsequent exchange | Preserve delegation chain semantics and restrict permissions at each hop per policy. |
| Stolen token | Attacker reuses bearer token to exchange for a new token | Anomaly detection, client authentication, replay controls, short lifetimes, and sender-constrained tokens where appropriate. |

Particularly with **confused deputy**, a trusted service can be abused as an intermediary to invoke APIs the requester cannot call directly. Authenticating service A only proves *who is calling*, not *why A is allowed to perform that action on behalf of U*. Purpose, subject, actor, target, and tenant must all be verified.

## 7. Testing, monitoring, and acceptance criteria

A secure system must test **actual executable capabilities**, beyond inspecting scope strings in the output token:

| Test case | Expected result |
| --- | --- |
| User with read rights exchanges for matching read scope at permitted API | Succeeds; target token works only at the permitted API and has bounded TTL. |
| User with read-only rights requests write/delete/refund permissions | STS denies; no high-privilege token issued. |
| Exchanging for an audience outside the allowlist | Denied (`invalid_target` where appropriate). |
| Actor/client not permitted to act on behalf of subject | Denied even with a valid `subject_token`. |
| Sending a different tenant, fake role, or fake `sub` in request | Does not alter verified identity/tenant; unauthorized access denied. |
| Using an expired, wrong-issuer, revoked, or key-binding-mismatched token | Exchange fails. |
| Using target token at a Resource Server with wrong `aud` or accessing unowned records | Resource Server denies even if token signature is valid. |
| Multi-hop exchange A → B → C | No new permissions appear; delegation chain is verified at every hop. |

When monitoring, log **who** executed the exchange (client/actor), reference subject, source issuer, target audience, requested/granted scopes, verified tenant, policy decision, and error code. Avoid logging raw tokens, refresh tokens, client secrets, or unnecessary identifying data. Alert on sudden spikes in `invalid_scope` or `invalid_target`, exchanges targeting sensitive APIs, or an actor requesting multiple tenants in a short window.

### Implementer checklist

- STS verifies source token, client/actor identity, and token types allowed in exchange.
- Target audience/resource and scope are governed by explicit policy and auditable permission mappings.
- Permissions depend simultaneously on subject, actor/client, tenant, resource, and delegation conditions; unfamiliar requests are denied by *default deny*.
- Target tokens use specific audiences, minimal scopes, and short TTLs; Resource Servers continue enforcing resource-level authorization.
- Escalation attempts, tenant switches, audience switches, exchange chains, and stolen-token scenarios all have negative tests.

**Key takeaway:** Token Exchange is a policy-driven mechanism for requesting and issuing tokens, **not a mechanism that self-proves privileges were narrowed**. Only when the STS thoroughly checks permission origins and the Resource Server enforces target-side constraints does token exchange uphold the principle of least privilege.

## Reference standards

- IETF, **RFC 8693 — OAuth 2.0 Token Exchange**: request/response syntax, `subject_token`, `actor_token`, `audience`, `resource`, delegation and impersonation concepts. <https://www.rfc-editor.org/rfc/rfc8693>
- IETF, **RFC 6749 — The OAuth 2.0 Authorization Framework**: access token, scope, and token endpoint error concepts. <https://www.rfc-editor.org/rfc/rfc6749>
- IETF, **RFC 8707 — Resource Indicators for OAuth 2.0**: requesting tokens for specific resources. <https://www.rfc-editor.org/rfc/rfc8707>
- IETF, **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)**: reducing abuse value when access tokens are copied. <https://www.rfc-editor.org/rfc/rfc9449>

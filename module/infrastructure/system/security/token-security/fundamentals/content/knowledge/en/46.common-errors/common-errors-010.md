# Overly Broad Scopes: Identifying and Fixing Excessive Privilege Grants

## 1. Objectives and Scope

An access token can have a valid signature, issuer, audience, and lifetime yet still carry far more permissions than the application needs. For example, a service that only needs to read inventory is granted permissions to adjust and delete inventory as well. When the token is stolen, leaked in logs, or misused, an attacker can exploit every granted scope for as long as the token remains valid. This is an **over-scoped token** flaw.

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson connects scopes to the trust model and token lifecycle: the authorization server grants permissions, the client requests permissions, the resource server checks permissions, and policies decide operations. Designers must ensure granted permissions match the use case, client, audience/resource, and lifetime, while also verifying actual scopes on tokens after refresh or token exchange steps.

After this lesson, learners will be able to:

- Recognize overly broad scopes and distinguish them from roles or data-level permissions.
- Identify root causes across client registration, consent, default scopes, policies, or claim mapping.
- Assess the impact of over-scoping on access tokens, refresh tokens, and token exchange.
- Narrow scopes using least privilege, audience/resource boundaries, and lifetimes.
- Test requested scopes, granted scopes, and effective permissions at the resource server.
- Detect, remediate, and prevent recurrence of excessive privilege grants.

## 2. What Is an Overly Broad Scope?

Scope describes the range of permissions a client requests or an authorization server grants to an access token. The resource server uses verified scopes alongside other policies to decide whether an operation is allowed. Over-scoping occurs when the granted permission set exceeds the approved needs of the client or use case.

Examples:

| Client / Use Case | Actual Need | Overly Broad Granted Scopes |
| --- | --- | --- |
| `orders-dashboard` only views orders | `orders.read` | `orders.read orders.write orders.cancel` |
| `inventory-reporter` only reads inventory | `inventory.read` | `inventory.read inventory.adjust inventory.delete` |
| `billing-export` only exports invoices | `billing.invoice.read` | `billing.admin payments.refund customer.delete` |
| Status notification service | `notifications.send` | `notifications.*` or `admin` |

An overly broad scope can stem from overly generic scope names such as **`admin`**, **`full_access`**, or **`api.all`**; from a client receiving many unnecessary scopes; or from a scope carrying semantics far larger than the actual operation. Wildcard scopes like **`resource.*`** require special scrutiny because they can automatically encompass new permissions added in the future.

Having multiple scopes on a token is not inherently wrong. An application serving multiple legitimate use cases may genuinely need multiple permissions. The question is: **is each scope necessary for the client, audience, action, and lifetime under consideration?** Decisions must rely on usage evidence and business requirements, not merely scope count.

## 3. Why Are Overly Broad Scopes Dangerous?

### 3.1 Increasing Damage When a Token Leaks

Bearer access tokens can typically be used by any party holding them if no sender constraint exists. If a token contains read, write, delete, and admin permissions, an attacker can perform all those operations within the same token lifetime. Minimal scopes reduce the actions possible if a credential leaks.

For instance, a worker that only needs to read payment status receives **`payments.read payments.refund payments.admin`**. If the access token leaks in logs, consequences can go far beyond data reading: someone else could issue refunds or invoke admin APIs, depending on resource server policies.

### 3.2 Increasing Privilege Escalation and Cross-Service Access Risks

If the authorization server grants broad scopes across multiple audiences, a single token can be used across multiple APIs. Audience and scope answer two different questions:

- **Audience/resource:** which resource servers is the token issued to be accepted by?
- **Scope:** which action groups is the token allowed to request within that resource?

A broad audience does not replace a narrow scope; a broad scope does not legitimize the wrong audience. The resource server must verify both. Do not issue a single access token for multiple unrelated APIs just because they belong to the same system.

### 3.3 Creating Privileges That Outlive the Need

Overly broad scopes often co-occur with long access token lifetimes, long-lived refresh tokens, or slow policy revocation. When a client's permissions change yet a refresh token can still obtain access tokens with old scopes, excessive privileges persist.

Removing a scope from client configuration does not necessarily invalidate already-issued access tokens immediately. Define how existing tokens are handled: waiting out expiration, revoking tokens/refresh tokens, introspection, or denylists depending on system capabilities.

### 3.4 Weakening Controls and Hindering Auditing

When every client receives **`full_access`**, resource owners cannot tell what an application truly needs. Consent becomes meaningless, audits fail to reflect least-privilege boundaries, and investigations struggle to determine which permissions were actually required for each workflow.

## 4. Distinguishing Scopes, Roles, and Resource Permissions

Scopes are not the entirety of authorization. A request may require multiple simultaneous control layers:

| Layer | Example | Question |
| --- | --- | --- |
| Token scope | `orders.cancel` | Is the client/token permitted to request order cancellation? |
| Audience | `orders-api` | Is the token intended for the API receiving the request? |
| Role/authority | `ORDER_MANAGER` | Does the principal hold an appropriate role? |
| Resource ownership | `order.tenant_id = caller.tenant_id` | Is the principal allowed to operate on this specific record? |
| Business policy | Order not yet shipped | Does the current state allow cancellation? |

An overly broad scope remains a flaw even when the API adds role checks, because the token was issued excess authority and could be used on another endpoint or after configuration changes. Conversely, a narrow scope does not replace ownership, tenant, and business rule checks.

For example, a token with **`orders.read`** does not mean the user may read every order. The resource server must still restrict records by tenant or ownership. Nor does **`orders.cancel`** allow canceling an already-shipped order if business policy forbids it.

## 5. Common Root Causes

| Root Cause | Symptom | Remediation |
| --- | --- | --- |
| Generic scopes | Client receives **`admin`**, **`full_access`** | Split scopes by action and resource |
| Granting all scopes at client registration | Small client receives all API permissions | Enforce an allowlist per client and use case |
| Overly broad default scopes | Requests omitting `scope` still receive high privileges | Review default/implicit scopes; default to minimal |
| Unbounded consent | Users/admins approve unrelated permissions | Display permissions clearly; require risk-based approval |
| Incorrect scope mapping | `scp` or `scope` claims mapped to overly broad authorities | Test converters and issuer schemas |
| Wildcard/prefix matching | `orders.*` scopes or substring matching | Use exact permission lists and controlled policies |
| Shared clients | Multiple workloads share one OAuth client | Separate client identities by workload and environment |
| Refresh flow retaining old permissions | Refresh tokens keep requesting no-longer-needed scopes | Review refresh policies, rotation, and revocation |
| Token exchange without downscoping | New token keeps all scopes of the source token | Enforce requested/granted scope and audience policies |
| No periodic permission reviews | Scopes accumulate over time | Run access reviews and remove unused permissions |
| API skips scope checks | Tokens are issued broadly and endpoints do not restrict | Enforce authorization at the resource server |

A major design flaw is granting scopes solely from user permissions without evaluating client permissions. In OAuth, tokens can represent a user, a client, or both depending on the grant/extension. The authorization server must enforce policies suited to the client type, subject, actor, audience, and grant; never copy all of a user's permissions blindly to every application.

## 6. Determining the Minimal Scopes to Grant

### 6.1 Building a Client – Resource – Action Matrix

Before modifying configuration, map out actual needs:

| Client | Resource/Audience | Action | Required Scope | Rationale |
| --- | --- | --- | --- | --- |
| `orders-dashboard` | `orders-api` | View orders | `orders.read` | Display list and order details |
| `orders-worker` | `inventory-api` | Read inventory | `inventory.read` | Check stock before placing orders |
| `billing-export` | `billing-api` | Read invoices | `billing.invoice.read` | Export authorized invoice data |
| `refund-service` | `billing-api` | Issue refunds | `payments.refund` | Process refunds in dedicated workflow |

Do not bundle scopes of applications with differing needs into a single shared role. Separating client identities per workload enables independent granting and revocation. A Client ID is not a secret, though client authentication credentials must be protected.

### 6.2 Choosing Scope Granularity

Scopes should be specific enough to express permissions a resource server can enforce, without creating hundreds of redundant scopes that are hard to manage. Design around:

- Resource: `orders`, `inventory`, `billing`, `profile`.
- Action: `read`, `create`, `update`, `cancel`, `refund`, `administer`.
- Sensitivity boundaries: personal data, export, payments, administration.

For example, **`orders.read`** and **`orders.cancel`** are easier to evaluate than a single **`orders.manage`** scope if the two actions carry different risks. In simpler systems, **`orders.write`** might cover multiple write actions; verify whether those operations share the same risk level and authorized principals.

Do not use scopes to encode individual record IDs or dynamic data. Per-resource access should be enforced using data policies/ABAC or authorization logic at the resource server.

### 6.3 Evaluating Permissions Over Time

Scopes should only be granted for appropriate durations. For sensitive permissions:

- Shorter access token lifetimes than ordinary permissions if risk dictates.
- Refresh tokens with rotation, reuse detection, and per-client limits.
- Privileged scopes may require explicit consent or step-up authorization.
- Clients may require re-authorization when scopes or audiences change.
- Once a client stops using a permission, remove the scope from policy and revoke credentials/tokens per procedure.

Short TTLs shrink the window for stolen tokens, but do not replace granting minimal scopes.

## 7. Requested Scope vs. Granted Scope

A client may request a set of scopes while the authorization server grants only an allowed subset. Distinguish:

- **Requested scope:** permissions the client asks for in the authorization/token request.
- **Granted scope:** permissions the authorization server actually issues.
- **Effective permission:** permissions the resource server actually allows after checking scope, audience, subject/actor, ownership, and business policy.

Example request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <CLIENT_AUTHENTICATION>

grant_type=client_credentials&scope=inventory.read%20inventory.adjust
~~~

Suppose policy permits **`inventory-reporter`** only to read inventory. The authorization server may reject the entire request if it disapproves the requested scopes, or issue a narrower set of scopes if the grant/server contract supports it and the response clearly reflects actual granted permissions. Do not assume every authorization server automatically downscopes overly broad requests.

Illustrative metadata when granting read-only access:

~~~json
{
  "access_token": "<REDACTED>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.read"
}
~~~

The client must honor the returned scopes and never infer permissions from what it requested. The resource server must still check actual scopes on the verified token. Never log raw access tokens in logs or documentation.

## 8. Overly Broad Scopes in Token Exchange

RFC 8693 allows a client to send a subject token and optional actor token to an STS to request a new token. Token exchange does not mean the new token inherits every permission of the source token by default. The STS must evaluate:

- Which client is requesting the exchange?
- Have the subject and actor been verified?
- Which issuer issued the source token and for which audience?
- Is the new audience/resource in the allowlist?
- Are the requested scopes within what the client is permitted to exchange?
- Which scopes should be granted after applying policy?

Example: the source token has **`orders.read orders.write inventory.read inventory.adjust`**. The Orders API only needs to call the Inventory API to read stock. The STS should issue a new token with audience **`inventory-api`** and scope **`inventory.read`**. Do not carry **`inventory.adjust`** or Orders API scopes into the new token unless needed and permitted by policy.

| Attribute | Source Token | Exchanged Token |
| --- | --- | --- |
| Audience | `orders-api` | `inventory-api` |
| Scope | `orders.read orders.write inventory.read inventory.adjust` | `inventory.read` |
| Purpose | Order operations | Read inventory for verification |
| Lifetime | Per source token | Per new token policy, usually short and use-case bound |

Downscoping must be enforced at the STS and reflected in the new token/introspection response. Changing only logs or response metadata without restricting real permissions in the token/resource server is insufficient.

## 9. How to Detect Overly Broad Scopes

### 9.1 Comparing Granted Permissions Against Actual Usage

Collect sanitized metadata on granted scopes and called endpoints/actions. Compare over a window representative of business cycles:

- Scopes granted but never used.
- Clients holding admin scopes while calling only read APIs.
- A client holding an audience unrelated to its functionality.
- Privileged scopes appearing on many clients that do not need them.
- Requested scopes consistently exceeding granted scopes or policies.

Do not automatically remove a scope just because it went unused for one day. There may be monthly/quarterly jobs, emergency runbooks, or seasonal traffic. Reviews require owner confirmation and coverage across full business cycles.

### 9.2 Warning Signals

- Routine client tokens contain **`admin`**, **`delete`**, **`refund`**, or **`impersonate`**.
- Clients request unusually broad audiences or new scopes.
- Sudden jump in requested scopes following a configuration change.
- Multiple unrelated services share one workload client ID.
- Resource servers receive tokens with scopes outside their allowed catalog.
- Token exchange grants scopes not on the allowlist.
- Refresh tokens continue sustaining permissions already removed from client configuration.

Audit events should record requested/granted scopes, audience, client, verified subject/actor, policy version, and outcome. Avoid logging raw tokens or full sensitive claims. If fingerprints are needed for token correlation, use a keyed HMAC with restricted access.

## 10. Remediating an Over-Scoped Client

Controlled remediation process:

1. Identify the client, environment, audience, scopes, and when permissions were granted.
2. Locate the owner and business purpose for each scope.
3. Cross-check against API usage, job schedules, and business documentation.
4. Determine the minimal scopes to retain; split clients if multiple workloads have differing needs.
5. Update client registration, consent, or authorization policies through an approval workflow.
6. Test the new token: requested/granted scopes, audience, and endpoint authorization.
7. Handle already-issued access tokens and refresh tokens based on risk: let expire, revoke, or require re-authorization.
8. Monitor 403 errors, token refresh failures, and business workflows after the change.
9. Record audit changes, requester/approver, policy version, and readback verification.

Never narrow scopes directly in production without impact assessment. Changing too abruptly can break legitimate jobs; leaving broad scopes too long prolongs risk. Use staging/canary rollouts, notify owners, and support controlled rollback.

### 10.1 When an Over-Scoped Token Leaks

If there is evidence a token leaked:

- Identify token type, issuer, client, audience, scopes, and remaining lifetime from trusted sources.
- Revoke the token/refresh token or disable the client per incident policy.
- Check for token reuse, anomalous requests, and actions performed at resource servers.
- Narrow the scope/client policy before issuing new credentials.
- Rotate client credentials if client credentials were also exposed.
- Assess the refresh-token family and revoke related tokens if reuse detection triggers.
- Preserve audit evidence, correlation IDs, and timelines; never copy real tokens into tickets.

Merely changing configured scopes does not revoke old access tokens immediately across every architecture. Know whether resource servers verify tokens via local JWT validation, introspection, or caching; each has different revocation lag.

## 11. Testing for Overly Broad Scopes

Tests must prove that clients receive only approved permissions and resource servers reject unauthorized actions. Include both token issuance tests and token usage tests.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| SCOPE-01 | Client permitted only `inventory.read` requests `inventory.read` | Read permission granted per policy |
| SCOPE-02 | Client `inventory-reporter` requests `inventory.adjust` | Rejected or downscoped per defined contract |
| SCOPE-03 | Token with `inventory.read` calls read API | Passes scope check |
| SCOPE-04 | Token with only `inventory.read` calls adjust API | `403`/`insufficient_scope` per contract |
| SCOPE-05 | Client requests `admin` scope not on allowlist | `admin` scope is not granted |
| SCOPE-06 | Token with audience `billing-api` calls `orders-api` | Rejected due to audience |
| SCOPE-07 | Token exchange requests `inventory.read` and `inventory.adjust` | New token contains only policy-permitted scopes |
| SCOPE-08 | Refresh token used after scope policy narrowed | Does not re-grant old scopes against policy |
| SCOPE-09 | `scope` claim has wrong type or undefined scopes | No authorities created outside allowlist |
| SCOPE-10 | Wildcard scope vs. newly added permission | Does not auto-expand privileges outside approved changes |
| SCOPE-11 | Shared client split into two workloads | Each client receives its own exact scope set |
| SCOPE-12 | Scope removed while old access token remains valid | Revocation/cache/expiry behavior matches published policy |

Beyond status codes, verify:

- Token responses or introspection show actual granted scopes.
- Resource servers map only verified, supported scopes.
- Rejected requests produce no side effects, emit no business events, and make no privileged downstream calls.
- Audit events safely log decision, client, audience, scopes, and policy version.
- No access tokens, refresh tokens, or client secrets appear in logs/test reports.

### 11.1 Checking Permissions With Spring Security

Example configuring endpoints to allow only **`SCOPE_inventory.read`**:

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/inventory/**")
        .hasAuthority("SCOPE_inventory.read")
    .requestMatchers(HttpMethod.POST, "/inventory/adjust")
        .hasAuthority("SCOPE_inventory.adjust")
    .anyRequest().authenticated()
);
~~~

Testing the authorization layer with MockMvc and a mock JWT principal:

~~~java
mockMvc.perform(post("/inventory/adjust")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_inventory.read"))))
    .andExpect(status().isForbidden());
~~~

This tests the authorization layer with mocked authorities; it does not prove real JWT signatures, issuers, audiences, claim mapping, or token issuance. Test converters/decoders and authorization server token flows at the appropriate integration layer. For opaque tokens, use `opaqueToken()` for authorization tests and introspection stubs for HTTP integration.

## 12. Common Remediation Mistakes

| Wrong Fix | Consequence | Right Approach |
| --- | --- | --- |
| Removing scope from client UI without changing issuer policy | Tokens still get issued with old scopes | Update the authoritative grant source and verify new tokens |
| Checking only requested scopes | Confuses requested permissions with granted permissions | Check granted scopes in responses/verified tokens |
| Narrowing scopes without handling existing tokens | Old access/refresh tokens still hold broad permissions | Revoke or wait out expiry per risk and contract |
| Sharing one OAuth client across multiple workloads | Cannot restrict or revoke independently | Separate client identities and credentials |
| Checking only scope, ignoring audience | Token can be used on the wrong resource | Validate both `aud`/resource |
| Carrying over all source token scopes on exchange | New token gets unnecessary permissions | STS enforces allowlists and downscopes |
| Using wildcards for operational convenience | New permissions get auto-included | Use explicit scopes and review expansions |
| Removing permissions based on short-term usage | Breaks infrequently run jobs | Observe full cycles and confirm with owners |
| Relying only on post-deploy 403s | Unclear whether token responses are still over-scoped | Test both issuance and resource servers |

## 13. Prevention Checklist

- [ ] Every client has a clear owner, business purpose, and audience/resource.
- [ ] Scopes are granted according to a client – resource – action matrix.
- [ ] Avoid generic scopes and wildcards unless clearly justified and controlled.
- [ ] Separate client identities across workloads and environments with differing trust boundaries.
- [ ] Authorization server checks requested scopes against an allowlist and returns explicit granted scopes.
- [ ] Resource server verifies issuer, audience, expiry, and scopes per contract.
- [ ] Check ownership, tenant, and business rules in addition to scopes.
- [ ] Token exchange grants only policy-permitted scopes/audiences.
- [ ] Refresh flows do not re-grant narrowed or revoked permissions.
- [ ] Periodic access reviews identify unnecessary scopes and scopes unused across full cycles.
- [ ] Scope changes include approval, auditing, and readback verification.
- [ ] Procedures exist to revoke/re-authorize when scopes are overly broad or tokens leak.
- [ ] Tests cover token responses, JWT/opaque mapping, resource authorization, and side effects.
- [ ] Logs/audits contain no raw tokens or client secrets.

## References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** scopes in authorization requests and token responses.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** access token usage and `insufficient_scope` handling.
- **RFC 8693 — OAuth 2.0 Token Exchange:** subject/actor tokens, audience/resource, and granted token scopes.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** recommendations for securing OAuth flows, tokens, and clients.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claim profile for JWT access tokens.
- **NIST SP 800-53 Rev. 5 — AC-6 Least Privilege:** granting minimal task-necessary privileges.

Overly broad scopes are a permission design flaw that significantly amplifies damage if a token leaks or is misused. Sustainable remediation requires mapping needs per client/resource/action, constraining grants at the authorization server, re-validating at the resource server, and managing issued tokens across their lifecycle. Least privilege is assured only when requested scopes, granted scopes, and effective permissions are all verified.

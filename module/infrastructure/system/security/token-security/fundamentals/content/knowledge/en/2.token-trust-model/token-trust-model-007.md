# Delegation and Who Does a Token Represent?

In systems using OAuth 2.0, OpenID Connect (OIDC), and APIs, an application can access data **on behalf of a user**, or access it using **the application's own permissions**. Both cases may use an access token, yet their trust models are completely different. If an API sees only a "valid token" and assumes the token represents a logged-in user, the system can easily grant unintended access.

Imagine Mai authorizes the **ReportHub** application to read her invoices to build reports. When ReportHub calls the Invoice API, at least three identities are involved:

- **Mai**: the person who owns the data and can grant permission for the app to access it.
- **ReportHub**: the application making the request.
- **Invoice API**: the resource receiving the token and deciding whether to return the invoices.

**Delegation** is when one principal authorizes another principal to perform **bounded** actions, under a defined policy, on its behalf. Delegating access does not mean transferring the user's entire identity, password, or every privilege to the application.

The objective of this lesson is to determine **which principal a token represents**, who is **actually using the token**, **where permissions are delegated from**, and what an API must check so it does not confuse **user permissions** with **application/service permissions**.

## 1. Separating Four Questions in the Trust Model

Before interpreting an access token, answer four independent questions:

| Question | Meaning | Example |
|---|---|---|
| **Who issued the token?** | Issuer / Authorization Server (AS) the API is configured to trust | `https://auth.example.test` |
| **Which principal does the token describe?** | Subject and attributes asserted by the AS; can be a user **or** a client/service | `user:mai` |
| **Which application was issued the token?** | OAuth client issued the token by the AS; not necessarily the data owner | `reporthub-web` |
| **Who is the token for and what is it allowed to do?** | Audience, scopes, and resource access policy | `invoice-api`, `invoice:read` |

A fifth critical question is **who is holding the token at the moment of the API call?** With a **bearer token**, whoever possesses the token can attempt to use it; if stolen, it can be used by an attacker. Therefore, a token containing `sub=user:mai` **does not by itself prove** that the current HTTP request was sent directly by Mai.

Roles to distinguish:

- **Resource owner**: the entity that controls access to a protected resource. In many apps this is a user like Mai, though not always a human.
- **Client**: the software requesting and using the access token, such as ReportHub. A client can be a mobile app, frontend, backend, or automated service.
- **Authorization Server (AS)**: issues tokens according to grants, policies, approved permissions, and appropriate authentication.
- **Resource Server (RS)**: the API holding data and validating both the token and permissions on specific resources.
- **Subject**: the principal a token/claim describes. Its exact meaning must be read per **token type** and **issuer contract**.
- **Actor**: the party acting **on behalf of** the subject, if the delegation mechanism represents this role; not every token carries an actor claim.

In simple systems, the subject and client can sometimes appear identical. In systems with users, partners, gateways, and many microservices, they are usually **different**.

## 2. How Does Delegation Work in OAuth 2.0?

OAuth 2.0 provides a mechanism for a client to obtain an access token with a specific access scope from the AS. In user-involved flows, the app can be granted access to user data **without receiving the user's password**.

Example of an **Authorization Code + PKCE** flow:

~~~mermaid
sequenceDiagram
    autonumber
    actor Mai as Mai (resource owner)
    participant App as ReportHub (client)
    participant AS as Authorization Server
    participant API as Invoice API (resource server)
    Mai->>App: Chooses to connect invoice data
    App-->>Mai: Redirects to AS to authenticate/authorize
    Mai->>AS: Authenticates and grants consent if needed
    AS-->>App: Authorization code via redirect
    App->>AS: Exchanges code with code_verifier
    AS-->>App: Access token with granted scope
    App->>API: GET /invoices with access token
    API->>API: Checks token, audience, scope, and data policy
    API-->>App: Returns permitted invoices or rejects
~~~

Here, Mai might grant ReportHub permission to **read invoices**, without granting permission to **delete invoices**. The access token ReportHub receives typically reflects AS-enforced limits, such as `invoice:read`, `aud=invoice-api`, and a short lifetime.

However, three points must be understood accurately:

1. **User consent is not the sole source of permissions.** The AS must also check organizational policy, the resource owner's underlying permissions, permissions allowed to the client, and grant constraints. Some systems rely on administrator approval or pre-established policies without showing a consent screen each time.
2. **PKCE protects the authorization code exchange**, especially against code interception in certain scenarios. PKCE does not by itself answer which invoices ReportHub may read, nor does it turn an access token into proof that the current caller is Mai.
3. **The API still enforces authorization.** Even if the AS grants the `invoice:read` scope, the API must verify whose invoice it is, which tenant it belongs to, and apply business policy limits.

### Delegation Does Not Mean Login

**Authentication** answers "who was authenticated, and with what evidence?". **Authorization/delegation** answers "who permitted the application to perform what actions?". OAuth 2.0 focuses on granting access; **OIDC** adds an authentication layer and an **ID token** so the client can determine the user's login details.

A valid ID token for ReportHub is **not** a ticket to call the Invoice API. The API requires an **access token intended for the API itself**, with the right audience and permissions.

## 3. Reading Claims: Who Does the Token Represent?

Never infer identity solely because a token is a JWT. JWT is a **format** capable of carrying claims; an access token can be either a JWT or an opaque token. For a JWT, the resource server verifies signature, issuer, audience, lifetime, and token profile constraints before trusting claims. For an opaque token, the resource server obtains information via a trusted lookup/introspection mechanism.

### Case A: Application Delegated to Access User Data

Example payload of a **JWT access token** issued by an AS under a defined contract:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user:mai",
  "aud": "invoice-api",
  "client_id": "reporthub-web",
  "scope": "invoice:read",
  "tenant_id": "company-a",
  "iat": 1800000000,
  "exp": 1800000900
}
~~~

Meaning under the example contract:

- `iss`: the AS that issued the token, serving as the **trust authority** once verified.
- `sub`: the subject described by the token is **Mai**.
- `client_id`: the client granted access is **ReportHub**. This claim appears per issuance profile/contract; not every JWT includes it.
- `aud`: the token is intended for the **Invoice API** and must not be reused arbitrarily at APIs with other audiences.
- `scope`: the access capability granted by the AS, here **reading invoices**.
- `tenant_id`: a system-specific attribute that must be guaranteed by a trusted issuer and matched by the API against actual data.
- `iat`, `exp`: issued-at and expiration timestamps; numbers here are illustrative only.

**Correct reading:** This token indicates the AS issued client ReportHub an access token associated with subject Mai, scoped to `invoice:read` and audience Invoice API. It **does not say Mai is directly sending every HTTP request**, nor does it grant permission to read someone else's invoices.

Note: The `sub` claim does not always carry the same entity kind across all grants/profiles. The `client_id` claim helps identify which client received the token **when the issuer actually emits and guarantees that claim**; with bearer tokens, this claim does not prove that the process currently holding the token is the legitimate client.

### Case B: Service Calling an API with Its Own Permissions

A scheduled job `billing-batch` uses the **client_credentials** grant to request an access token. This flow may have no end user:

~~~mermaid
sequenceDiagram
    participant Job as billing-batch (client)
    participant AS as Authorization Server
    participant API as Invoice API
    Job->>AS: Client auth + token request with client_credentials
    AS-->>Job: Access token intended for Invoice API
    Job->>API: Calls API with access token
    API->>API: Checks token and service permissions
    API-->>Job: Allows or denies per service policy
~~~

Illustrative JWT payload per the AS's contract:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "service:billing-batch",
  "client_id": "billing-batch",
  "aud": "invoice-api",
  "scope": "invoice:reconcile",
  "exp": 1800000900
}
~~~

In this example, `sub` represents a **service**, not Mai. The `service:...` convention is system-defined; other access token profiles may represent principals differently. The API must rely on the **token issuance contract**, not on illustrative prefixes.

If `billing-batch`'s client credentials are valid, that proves only that the client was accepted and issued a token by the AS. It **does not** allow the service to impersonate an arbitrary user or read data outside the service's permissions.

### Quick Comparison Across Contexts

| Scenario | Subject / Permission Context | Client Receiving Token | End User Involved? | What Should the API Check? |
|---|---|---|---|---|
| Mai lets ReportHub read invoices | Permissions tied to Mai, within AS-granted scope | ReportHub | Yes | Valid token; scope; tenant; data ownership; client policy if applicable |
| Automated invoice reconciliation job | Permissions of `billing-batch` service | `billing-batch` | Not required | Audience, scope, and service-specific policy |
| Service A calls B **on behalf of Mai** | Mai is subject; may need to express actor as A | Service A or downstream client per token issuance mechanism | May have one | Mai's permissions **and** allowed actor/client permissions; B's audience; delegation constraints |
| Mai logs into ReportHub via OIDC | ID token describes Mai's authentication event | ReportHub | Yes | **Client** validates ID token per OIDC; do not convert ID token into an API access token |

## 4. The Represented Subject and the Acting Party Are Two Different Roles

In a multi-service architecture, the phrase "service A calls service B on behalf of Mai" has two layers of meaning:

- **Subject (on behalf of whom):** Mai is the person holding the underlying rights to certain data.
- **Actor (who is acting):** service A is the component performing the operation to fulfill Mai's request.

If a system simply forwards a `user_id=mai` string in an HTTP header, B has no trustworthy proof that A is genuinely authorized to act for Mai. A self-declared client header is not a secure delegation mechanism.

Systems can use **token exchange** (RFC 8693), or an equivalent downstream token issuance mechanism supported by the AS and APIs. Under the token exchange model, A presents the input token along with required details to the AS; the AS evaluates policy and can issue a new token **specifically intended for B** with the appropriate actor/subject/scope.

~~~mermaid
sequenceDiagram
    autonumber
    actor Mai as Mai
    participant Front as Web app
    participant A as Report Service (A)
    participant AS as Authorization Server
    participant B as Invoice API (B)
    Mai->>Front: Requests report generation
    Front->>A: Request with token intended for A
    A->>A: Verifies token and permission to call A
    A->>AS: Requests downstream token for B per policy
    AS->>AS: Authenticates client, checks source and delegation limits
    AS-->>A: New access token, aud=B, restricted scope
    A->>B: Calls API using token intended for B
    B->>B: Verifies token and permissions on invoice
    B-->>A: Permitted data or deny
    A-->>Front: Report
~~~

In this scenario, **do not take the token meant for A and forward it verbatim to B** when audiences mismatch. The downstream token must be issued by the AS for B or granted via a mechanism B genuinely trusts. Token exchange is an option **subject to AS support**; not every OAuth 2.0 system supports it.

### What Does the `act` Claim Mean?

A security token can explicitly record the current actor using the `act` claim under token exchange. Illustrative example:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user:mai",
  "act": {
    "sub": "service:reporting"
  },
  "aud": "invoice-api",
  "scope": "invoice:read",
  "tenant_id": "company-a",
  "exp": 1800000900
}
~~~

When the AS and resource server agree on `act`, it reads as: **the reporting service is acting on behalf of Mai** within the scope of this token. `sub` still describes the represented subject; `act.sub` describes the actor. Deeper multi-actor chains may be represented depending on the token profile, though the API may rely only on fields actually defined and verified by its trust mechanism.

**Never manually add `act`, `sub`, or `scope` to a payload and treat it as delegated.** There must be an issuance decision from a trusted AS and an unexpired token valid for the receiving audience. The mere presence of `act` does not decide what the actor can do; the resource server must still enforce policy.

Another common pitfall: in OIDC, **`azp` (authorized party)** has specific semantics in an ID token. Never use `azp` as a generic substitute for `client_id` or `act` across all access tokens. Which fields carry meaning depends on the token profile in use.

## 5. How Does Delegation Differ from Impersonation?

Two terms are frequently conflated:

| Characteristic | Delegation (acting on behalf of) | Impersonation (executing as another identity) |
|---|---|---|
| Core idea | An actor is granted ability to perform certain tasks on a subject's behalf | The system lets an actor operate under another principal's identity/privileges |
| Principal trail | Good design preserves both **subject and actor** where possible | Can obscure the real actor if the identity is replaced completely |
| Permission scope | Typically bounded by action, resource, audience, and time | Can be broad if implemented loosely |
| Risk | Scope overreach, forwarding wrong-audience tokens, confusing client and user permissions | Unintended impersonation, loss of traceability, privilege escalation |
| Required controls | AS checks delegation policy; API enforces object-level permissions | Requires special privileges, clear bounds, auditing of the real actor, and explicit approval mechanisms |

**Never treat all delegation as impersonation.** For instance, ReportHub only needs to read invoices to generate reports; it should not be allowed to change Mai's password, alter her profile, or sign transactions as Mai. If an app lets support staff sign in "as a customer," that requires a separate impersonation policy, clear expiration, tight permission limits, and audit logs recording which staff member performed each action.

### Effective Permission Is the Intersection of Constraints

In a well-designed application, an allow decision must typically satisfy simultaneously:

~~~text
Allow(request) =
    token_is_verified
    AND token_intended_for_this_API
    AND scope_permits_action
    AND subject_has_permission_on_resource
    AND client_or_actor_is_allowed_to_execute
    AND tenant_and_business_conditions_are_valid
~~~

This is a **mental model**, not a rigid formula for every API. With `client_credentials` (no user), policy uses service permissions instead of user-subject conditions. Crucially, never assume **Mai's permissions + ReportHub's permissions = the union of both parties' permissions**. A safe design permits only actions satisfying the appropriate limits of **all parties simultaneously**.

Example:

- Mai has permission to read invoice #42, but not to delete it.
- ReportHub was granted scope `invoice:read` by the AS, not `invoice:delete`.
- The Invoice API checks that invoice #42 belongs to Mai's valid tenant and ownership relation.

**Reading** invoice #42 can be allowed; **deleting** it must be denied even though Mai logged in successfully and ReportHub holds a valid token.

## 6. Authorization at the API: Practical Pseudocode

An API should separate **token validation** from **authorization decisions**. For example, an invoice-reading API may enforce this contract:

~~~text
function getInvoice(request, accessToken, invoiceId):
    ctx = validateAccessToken(
        accessToken,
        expectedIssuer = "https://auth.example.test",
        expectedAudience = "invoice-api",
        requiredTokenPurpose = "access"
    )
    if ctx.invalidOrExpired:
        return HTTP_401

    if not ctx.scopes.contains("invoice:read"):
        return HTTP_403

    invoice = repository.findInvoiceById(invoiceId)
    if invoice == null:
        return HTTP_404

    if invoice.tenantId != ctx.verifiedTenantId:
        return HTTP_403_or_404_by_policy

    if ctx.grantContext == "delegated_user":
        if not policy.userMayReadInvoice(ctx.subject, invoice):
            return HTTP_403_or_404_by_policy
        if not policy.clientMayActForUser(ctx.clientId, ctx.subject, invoice):
            return HTTP_403
        if ctx.actor != null and not policy.actorIsAllowed(ctx.actor, invoice):
            return HTTP_403
    else if ctx.grantContext == "service":
        if not policy.serviceMayReadInvoice(ctx.servicePrincipal, invoice):
            return HTTP_403
    else:
        return HTTP_403

    audit.record(
        subject = ctx.subject,
        clientId = ctx.clientId,
        actor = ctx.actor,
        resource = invoiceId,
        action = "invoice:read"
    )
    return HTTP_200_with_invoice
~~~

The fields `grantContext`, `verifiedTenantId`, and `servicePrincipal` here represent **context verified/constructed by the API per its contract with the AS**, not standard OAuth/JWT fields guaranteed to exist. Never infer `grantContext` from an arbitrary client-supplied header, or guess "if `sub` exists, it's a user token."

With multi-tenant data, scope queries immediately to the permitted tenant, combined with per-record authorization checks. An API may choose **404** instead of **403** to limit leaking resource existence; response status code choice never replaces authorization checks.

## 7. Trust Boundaries Along the Token's Path

| Boundary | Trust Question | Required Controls |
|---|---|---|
| **User → AS** | Was the user properly authenticated? Are they allowed to authorize the client? | Appropriate AuthN method, policy checks, and consent/approval when needed |
| **Client → AS** | Does the client have the right identity and permission for this grant and scope? | Client authentication when applicable, PKCE in matching flows, strict redirects, issuance policy |
| **AS → Client** | Could the token leak during delivery or storage? | TLS, secure storage, minimized lifetime and scopes, never put tokens in logs/URLs |
| **Client → Resource Server** | Was the token issued by a trusted AS, unexpired, and with the right audience? | Verify signature/claims or introspection; check scopes and status |
| **Resource Server → Data** | Are the subject/client/actor actually allowed to operate on this object? | Per-object permissions, tenant, business policies; audit |
| **Service A → Service B** | Is A allowed to call B on behalf of the subject? Does B accept this token? | Token intended for B, delegation and actor bounds; never pass an audience-A token by mistake |

**Bearer tokens and stolen tokens:** If ReportHub stores an access token somewhere exposed to XSS, logs, or transport leakage, another party can attempt to call APIs with that token. The API will still see `sub=user:mai` and `client_id=reporthub-web` inside a valid token, even though the actual request came from an attacker.

To reduce risk:

1. Enforce **HTTPS/TLS**, protect data in storage, and keep tokens out of URLs, analytics, and logs.
2. Restrict **scopes**, **audience**, and **lifetime**; do not reuse a single token across all APIs.
3. Consider **sender-constrained access tokens** (e.g., mTLS or DPoP) where supported to reduce reuse of stolen tokens. This requires the resource server to properly verify the binding proof.
4. Apply **revocation**, introspection, short-lived tokens, or session/permission state checks depending on architecture. Offline signature-verified JWTs may remain valid until expiration without additional controls.
5. Restrict and protect **refresh tokens**, since they can obtain new access tokens. Never send refresh tokens to resource APIs or downstream services that do not refresh tokens.
6. Audit **subject, client, actor (if present), resource, action, and outcome**, while avoiding logging full tokens or secrets.

## 8. Mistakes That Commonly Lead to Privilege Escalation

| Misconception or Bug | Risk | Proper Fix |
|---|---|---|
| "Token has `sub=Mai`, so Mai definitely sent the request" | Holder of a stolen bearer token is treated as Mai | Verify token; protect storage, lifetimes, apply sender-constraining where suitable; never infer request origin from `sub` alone |
| "Client holds the token, so it can use all of the user's permissions" | Client exceeds scope, accesses wrong records, or abuses permissions | Check both scope **and** resource owner/tenant/actor policies |
| "Every access token represents an end user" | `client_credentials` permissions are mistaken for user permissions | Distinguish grant/subject context per token contract; separate policies for services |
| "Service A's token can be forwarded to B" | Wrong-audience token usage, widening exposure | B validates audience; obtain a token issued specifically for B when needed |
| "The `X-User-Id` header proves delegation" | Client spoofs arbitrary users | Trust only context established by a trusted authentication/authorization mechanism |
| "Presence of `act` means no actor check is needed" | Unauthorized service acts on user's behalf | Verify actor and delegation bounds per resource server policy |
| "Consent means the API must accept all access" | Bypasses object-level, tenant, and time-of-use constraints | AS decides token issuance; RS still enforces per-request policy |
| "Use ID token instead of access token for the API" | Confuses token purpose and audience, risking token confusion | Client uses ID token for OIDC; API uses API-targeted access token |
| "Verifying the JWT signature is all that's needed" | Tokens with wrong issuer, audience, expiration, or purpose get accepted | Validate full token policy, token type/profile, scopes, and data permissions |

A dangerous variant is the **confused deputy**: a privileged service is tricked by a less-privileged party into performing unauthorized actions by supplying inappropriate parameters or tokens. To prevent this, a service must determine **who is requesting**, **on whose behalf it is acting**, **which service the token is for**, and **actual permissions on the resource** before executing.

## 9. Knowledge-Check Scenarios

Suppose:

- Mai belongs to tenant A and owns invoice **#42**.
- Binh belongs to tenant B and owns invoice **#99**.
- ReportHub was issued an access token associated with Mai with scope `invoice:read` and audience `invoice-api`.
- BillingBatch is a service with a `client_credentials` token carrying scope `invoice:reconcile`.

Determine what the API should do:

| Request | Token / Context | Expected Outcome |
|---|---|---|
| ReportHub reads invoice #42 | Mai's token, right scope/tenant; policy lets client read | **Allow**, if all conditions and token are valid |
| ReportHub deletes invoice #42 | Token only has `invoice:read` | **Deny** for lacking delete permission |
| ReportHub reads invoice #99 | Mai's token in tenant A | **Deny** per tenant/data permission policy |
| BillingBatch reconciles the authorized set of invoices | Service token with `invoice:reconcile`; policy permits service | **May allow**, without fabricating Mai's identity |
| BillingBatch sends `X-User-Id: user:mai` to call a Mai-only endpoint | Header does not prove delegation | **Deny** unless a trusted delegation context exists |
| Report Service A sends token with `aud=report-api` to Invoice API B | Token not intended for B | **Deny** token due to wrong audience |

**Reasoning exercise:** The API successfully validates signature and `exp`, sees `sub=user:mai`, and returns invoice #99. What bugs occurred?

**Answer:** The API verified only part of the token context; it failed to enforce **audience/token purpose** thoroughly and, critically in this case, failed to enforce **permissions on an invoice belonging to tenant B**. Even with a valid JWT and subject Mai, permission to read Binh's invoice does not automatically exist.

## 10. Checklist for Designing APIs Using Delegation

Before allowing a request, the engineering team should determine:

1. **Token type:** Is this a valid **access token** matching the API's profile, or a misused ID token/refresh token?
2. **Issuing authority:** Is the token verified with trusted keys/algorithms or introspection? Are `iss`, timestamps, and status valid?
3. **Target recipient:** Does `aud` include the current API? Was the token forwarded from the wrong service?
4. **Subject:** Does the token represent a **user** or a **client/service** per the issuer's contract?
5. **Client/actor:** Which application received the token, and which actor is actually permitted by the system to act on the subject's behalf? Is there proper proof, or only self-asserted data?
6. **Permissions:** Do scopes and authorization policies allow this action? Do both user and actor/client satisfy applicable limits?
7. **Resource:** Does the target object belong to the right owner, tenant, and business context?
8. **Lifecycle:** When permissions are revoked or tokens expire or are stolen, what limits the duration and scope of abuse?
9. **Traceability:** Can we audit subject, client, actor, and authorization decisions accurately without exposing tokens?

**Conclusion:** In the token security trust model, "who does a token represent?" cannot be answered merely by reading a `sub` field. You must situate the token within its **grant, issuer, audience, client, subject, actor, and resource policies**. Safe delegation is **scoped, verifiable access** that lets a client act on a principal's behalf within clear bounds without confusing user, application, and service permissions.

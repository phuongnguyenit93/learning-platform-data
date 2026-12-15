# Scope- and Audience-Based Authorization

**Scope- and audience-based authorization** protects APIs and network services by requiring each access token to be both **issued for the exact target resource/service** (*audience*) and **carry permissions matching the action being performed** (*scope*). Both are necessary conditions, yet still insufficient to authorize individual data objects: the API must also verify the caller, tenant, object, and business rules.

For example, a mobile app holds an access token for the **Orders API** granting the **`orders.read`** scope. That token may qualify to call endpoints reading orders within the granted scope, yet it does not automatically permit modifying orders, calling the **Billing API**, or viewing orders belonging to another user. If an API checks only the signature and expiry while skipping audience validation, or checks only the scope name while skipping data ownership, the system may permit unintended access.

In the **API and network service security** chapter of the **SECURITY_NETWORK_SECURITY** module, this control forms part of defense in depth alongside TLS/mTLS, API gateways, reverse proxies, firewalls, network segmentation, VPNs, IDS/IPS, and monitoring. **TLS protects the transport channel and authenticates endpoints per configuration; OAuth access tokens provide authorization context; the API itself must decide whether the specific request is permitted.**

> **Core Principle:** A validly signed token is not automatically intended for this API; a token with the right audience is not automatically allowed to do everything; and a token with a matching scope does not automatically grant access to every record.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **authentication**, **authorization**, **OAuth scope**, **audience**, **issuer**, **client ID**, **subject**, **role**, and **resource owner**.
2. Explain the roles of the **Authorization Server (AS)**, **Resource Server (RS)**, client, and user in OAuth 2.0.
3. Distinguish an **access token** from an **OpenID Connect ID token**, and know why ID tokens must not be used as API access tokens.
4. Design an **`API → audience → route/method → scope → resource permission`** matrix following least privilege.
5. Understand two common token representations: **self-contained JWT** and **opaque/reference token**, along with the resource server's validation responsibilities.
6. Describe verification of signature, issuer, audience, expiration, not-before, token type, and required claims per token profile.
7. Design permissions across multiple APIs/microservices, **on-behalf-of/token exchange**, machine-to-machine, and multi-tenant environments.
8. Distinguish **`401 Unauthorized`** from **`403 Forbidden`** and return useful error details without leaking secrets.
9. Analyze limitations of API gateways, forwarded headers, TLS, CORS, rate limiting, DPoP/mTLS, and token revocation.
10. Build logs, positive/negative tests, and runbooks to investigate **cross-audience**, **over-scoped**, or **object-level authorization** issues.

## 2. What Roles Exist in OAuth 2.0?

OAuth 2.0 is a framework for delegated authorization across components. In an API context, four conceptual roles commonly appear:

| Role | Responsibility | Synthetic Example |
|---|---|---|
| **Resource Owner** | Entity capable of granting or associated with access to a protected resource, depending on scenario | User who owns an order |
| **Client** | Application requesting tokens to call APIs | Mobile app, web backend, batch job |
| **Authorization Server (AS)** | Authenticates/authorizes per flow and issues access tokens | Enterprise identity platform |
| **Resource Server (RS)** | API hosting resources, verifying tokens, and enforcing access | Orders API, Billing API |

**The Authorization Server is not the data-hosting API** in every architecture. **Client ID is not a user identity**; one application can serve millions of users. **The Resource Server must not blindly assume a valid token from the AS is sufficient**, as it must verify the token was meant for itself and the current operation.

### 2.1. AuthN, Token Issuance, and AuthZ

- **Authentication (AuthN):** verifying who a human or workload is. For example, a user logs in with MFA; a service uses client credentials or a certificate.
- **Token issuance:** the AS issues a token per policy, carrying claims and granted permissions.
- **API authorization (AuthZ):** the RS decides whether to execute a request based on the token, endpoint policy, and application data.

Not every access token represents a human user. In the **client credentials** flow, tokens typically represent application/workload permissions and must not be attributed to a specific user.

### 2.2. Responsibility Diagram

~~~mermaid
flowchart TD
    USER["User / workload"] --> CLIENT["OAuth client"]
    CLIENT -->|"Request authorization per flow"| AS["Authorization Server"]
    AS -->|"Access token: aud + scope + claims"| CLIENT
    CLIENT -->|"HTTPS + Bearer/PoP access token"| API["Resource Server: Orders API"]
    API --> V["Verify issuer, key, token type, time, audience"]
    V --> S["Check required scopes"]
    S --> O["Check subject, tenant, resource ownership & business policy"]
    O --> RESULT{"Permitted?"}
    RESULT -->|Yes| ALLOW["Execute operation"]
    RESULT -->|No| DENY["Deny and audit"]
~~~

The flow is conceptual. Tokens may be JWTs verified locally by the RS or opaque tokens requiring introspection; a gateway may front the API. **Never skip resource-server policy checks simply because a gateway sits in front.**

## 3. What Is a Scope?

**Scope** represents the **range of access permissions granted to a token** per the conventions of the AS and API ecosystem. In many OAuth systems, scopes are space-delimited strings, such as:

~~~text
orders.read orders.write
~~~

Typically the API or AS defines what each scope means. Names like **`orders.read`** and **`orders.write`** are **illustrative conventions**, not universal OAuth keywords interpreted identically across vendors.

| Example Scope | Intended Permission | What It Does NOT Prove |
|---|---|---|
| **`orders.read`** | Invoke permitted order-reading operations | Caller owns every order |
| **`orders.write`** | Invoke permitted order create/update operations | Can edit every order of every user |
| **`orders.cancel`** | Request order cancellation when business rules allow | Order is in a cancellable state |
| **`billing.read`** | Invoke granted billing-read operations | Allowed to read another customer's account |
| **`reports.export`** | Request report exports per permissions | Allowed to download any report or tenant |
| **`admin.audit.read`** | Read approved audit data | Holds administrative rights across all functions |

### 3.1. Scope Does Not Equal Role

A **role** typically describes a user's organizational position/permissions, such as Finance Analyst, Customer Support, or System Admin. A **scope** typically describes capabilities granted to a **token or client against an API**. A role may map to a set of scopes, but the two concepts are not identical.

For example, a support agent with the **`support-agent`** role may obtain a token carrying **`orders.read`**. However, the application only permits viewing orders in assigned cases; role and scope do not bypass per-case checks.

### 3.2. Scopes Do Not Automatically Form a Hierarchy

There is no universal rule that **`orders.write`** implies **`orders.read`**, or **`orders.*`** acts as a valid wildcard. Such relationships exist only if **the AS and RS explicitly define and enforce them together**.

In most APIs, check required scopes **explicitly**, avoiding wildcard assumptions or substring searches that inadvertently elevate privileges.

### 3.3. Requested Scope Differs from Granted Scope

A client can **request** a set of scopes during token issuance, yet the AS may grant **fewer** or deny them based on policy, consent, user rights, client type, and resource. The RS must rely strictly on **permissions actually present in the verified access token** or a trusted introspection response.

**Never trust a `scope` parameter sent directly by the client to the API** unless it is confirmed by the AS.

### 3.4. OIDC `openid` Scope Differs from API Scopes

In **OpenID Connect (OIDC)**, the **`openid`** scope signals an OIDC identity authentication request; scopes like `profile`/`email` relate to identity claims. **`openid` does not grant permission to read the Orders API**, and receiving an ID token does not authorize business API access.

## 4. What Is Audience (`aud`)?

**Audience** identifies the **intended recipient of a token** per the rules and token profile in use. For an API access token, the audience must generally represent the exact **resource server/API**. The resource server is responsible for **rejecting tokens not issued for it**, even if the signature, lifetime, and scopes appear valid.

Examples:

| Example Audience | Intended Resource Server | Token Must NOT Be Used For |
|---|---|---|
| **`https://orders.api.example.test`** | Orders API | Billing API, Admin API |
| **`https://billing.api.example.test`** | Billing API | Orders API |
| **`https://audit.api.example.test`** | Audit API | Other APIs |

URIs using **`example.test`** are synthetic documentation values, not real service addresses.

### 4.1. Audience Must Be Checked Against Trusted Configured Values

A resource server needs a **trusted configured list of accepted audiences**, such as an API resource identifier. Never take arbitrary **`Host`**, **`X-Forwarded-Host`**, or client-asserted **`aud`** values as the expected audience.

If URIs are used as audiences, exact matching, normalization, and valid aliases must be clearly specified to avoid unintended matches. **Never use substring checks** like `"contains orders"` to grant access.

### 4.2. Single Audience or Multiple Audiences?

In JWTs, the **`aud`** claim may be a single string or a list of strings depending on the token profile. A multi-audience token may be valid under AS policy, yet it also **widens the blast radius of resource servers that accept the token**.

Prefer **narrow, single-audience access tokens** per API whenever architecture permits. If multiple audiences are necessary, document clearly:

1. Why does one token need to be accepted by multiple resource servers?
2. Which APIs may receive the token and under what scope constraints?
3. Could the token be misrouted or reused across services?
4. Do those APIs share the same trust level and tenant/permission model?

### 4.3. Audience Is Not Always the Client ID

For an **OIDC ID token**, the **`aud`** claim normally identifies the **client/Relying Party** for which the ID token is intended; for an **API access token**, `aud` must identify the **target resource server** per system profile. Confusing these two is a common root cause of **APIs mistakenly accepting ID tokens as access tokens**.

## 5. Access Tokens, ID Tokens, and Refresh Tokens

| Token Type | Purpose | Intended Recipient | Should It Call Business APIs Directly? |
|---|---|---|---|
| **Access token** | Presented by client to resource server to request access | Granted RS/audience | **Yes**, after RS verification and authorization |
| **ID token (OIDC)** | Delivers authentication result to OIDC client | Client/Relying Party | **No**—do not substitute for access tokens |
| **Refresh token** | Used by client with AS to obtain new access tokens per policy | Authorization Server | **No**—do not send to resource APIs |

**Not every access token is a JWT.** Token formats can be opaque strings; clients should generally treat access tokens as opaque credentials rather than parsing payloads to make authorization decisions.

### 5.1. Why Must ID Tokens Not Be Used as Access Tokens?

An ID token carries audience and constraints meant for an **OIDC client**, not necessarily the scopes, audience, and constraints of an API resource server. If an API checks only the user name inside an ID token and grants access, it suffers from **token confusion**: accepting a credential intended for a different role.

### 5.2. Bearer Tokens Grant Access by Possession

With a **Bearer access token**, whoever possesses the token can present it to the appropriate resource server while valid and permitted by other policies. Therefore:

- Transmit only over **server-verified TLS**.
- Never place tokens in URL query strings, public logs, source code, error pages, or screenshots.
- Never pass a token meant for API A to API B with a different audience.
- Protect token storage/lifecycle according to client and device type.
- Consider sender-constrained tokens such as **mTLS or DPoP** where appropriate.

### 5.3. Refresh Tokens Must Not Leak to Microservices

Refresh tokens should stay where authorized clients manage them for use strictly with the AS per policy. **Resource APIs must not accept refresh tokens as access tokens** or forward them arbitrarily to downstream services.

## 6. Example JWT Access Token and Reading Claims

Suppose an Authorization Server issued a **JWT access token** under a compatible profile with the decoded contents below. **This is synthetic JSON with no signature and is not a usable token.**

~~~json
{
  "header": {
    "alg": "RS256",
    "typ": "at+jwt",
    "kid": "training-key-2026-01"
  },
  "payload": {
    "iss": "https://identity.example.test",
    "sub": "user-0042",
    "aud": "https://orders.api.example.test",
    "client_id": "mobile-orders-app",
    "scope": "orders.read orders.cancel",
    "iat": 1795861200,
    "nbf": 1795861200,
    "exp": 1795863000,
    "jti": "synthetic-access-token-id-42",
    "tenant_id": "tenant-a"
  },
  "note": "Illustrative decoded data; not a signed JWT"
}
~~~

In a real JWT, the header and payload are base64url-encoded and bound to a cryptographic signature or structure. **Decoding JSON alone is not signature verification.** Even when a JWT contains a **`scope`** field, the RS must still verify audience, issuer, expiry, signature, and actual resource permissions.

### 6.1. Key Claims

| Claim | Typical Meaning | Must Verify |
|---|---|---|
| **`iss`** | Issuer that minted the token | Matches a trusted RS-configured issuer exactly |
| **`sub`** | Subject of the token | User/workload semantics per token profile; not automatic access |
| **`aud`** | Intended recipient of the token | Includes the exact API resource identifier |
| **`exp`** | Expiration timestamp | Current time is before expiry per policy |
| **`nbf`** | Do not accept before this time if present | Check clock and permitted clock skew |
| **`iat`** | Issued-at timestamp | Useful for freshness, audit, anomaly checks |
| **`scope`** | Granted token permissions per convention | Sufficient scopes for the request? |
| **`client_id` / `azp`** | Identifies client or authorized party per profile | Use only as defined by the token profile |
| **`jti`** | Token ID | Can aid audit/revocation; does not grant rights |
| **`tenant_id`** | Custom tenant context | Origin must be verified and bound to real data |

Not all claims in this table are mandatory for every token type. For instance, **`scope`**, **`client_id`**, and **`tenant_id`** may be encoded differently across products; verify the profile and usage policy before writing rules.

### 6.2. Space-Delimited `scope` vs. `scp` Array

Some platforms use a space-delimited string **`scope`** claim; others use **`scp`** or different representations. The resource server must be configured with the **exact claim source guaranteed by its issuer**, rather than merging every claim found and permitting indiscriminately.

Never check scopes via substring matching like `"scope contains read"` because **`orders.read`** and **`billing.read`** are completely different permissions. Split and match **exact scope tokens**.

## 7. Verifying JWT Access Tokens at the Resource Server

For JWT access tokens, the resource server must rely on **trusted JWT/OAuth libraries and supported token profiles**, rather than writing custom parsers or manual base64url string comparisons.

### 7.1. Typical Required Checks

1. **Token type/profile:** Is this an access token for this RS? For RFC 9068 JWT AT profiles, check **`at+jwt`** token type and corresponding claims.
2. **Issuer:** `iss` must belong to the trusted issuer list and match configuration policy.
3. **Signature:** token signature must verify against the appropriate issuer key obtained via trusted mechanisms.
4. **Algorithm allowlist:** never let clients select disallowed algorithms or **`alg=none`** to bypass signatures.
5. **Audience:** `aud` must match the API's **resource identifier**.
6. **Time:** `exp`, `nbf`, and freshness/clock-skew requirements in policy must pass.
7. **Required claims:** subject/client identity, client type, or profile-mandated values must be valid when required.
8. **Scopes:** granted permissions suffice for the specific HTTP method/endpoint or operation.
9. **Resource authorization:** owner, tenant, object state, and business policies must allow the operation.
10. **Token/session revocation where applicable:** check implemented mechanisms; never assume an unexpired JWT has never been revoked.

**Do not reduce this list to "just check `aud` and `scope`."** Until the JWT signature is verified, claims inside it are untrusted data.

### 7.2. Issuer Trust and JWKS

Many AS platforms publish public keys as a **JSON Web Key Set (JWKS)** via managed metadata. The RS can cache those keys and use **`kid`** to select candidate keys.

Safety requirements:

- Use only **configured or trusted-channel-discovered issuer/JWKS endpoints**.
- Never fetch keys from a URL specified inside a JWT header unless explicitly allowed by a closed trust policy.
- Never interpret **`kid`** as a command, file path, or arbitrary URL to open.
- Restrict allowed algorithms; prevent symmetric/asymmetric **algorithm confusion**.
- Support **key rotation** with cache TTLs, overlap windows, and handling when AS/JWKS is temporarily unreachable.
- With multiple issuers, bind each issuer to its own **key set, audience, and claim rules** without mixing.

### 7.3. Clock Skew and Freshness

Small clock offsets may exist between AS and RS. Allowing a **bounded clock skew** reduces false rejections, but overly wide tolerances extend token acceptance windows beyond intent. Time synchronization and drift monitoring remain necessary.

### 7.4. Tokens with an Array `aud`

When `aud` is a list, the library should check for **an exact permitted resource identifier**—never substring matching, and never taking the first element arbitrarily as the API's identity. Multi-audience tokens should be accepted only when compliant with **organizational token profiles and trust policies**.

## 8. Opaque Access Tokens and Introspection

An **opaque token** carries no claims that the API can parse and verify locally like a JWT. The resource server can call the AS's **token introspection endpoint** or a delegated service to retrieve status/claims, depending on protocol and design.

In OAuth Token Introspection (RFC 7662), a response might look like:

~~~json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "internal-dashboard",
  "sub": "user-0042",
  "aud": "https://orders.api.example.test",
  "iss": "https://identity.example.test",
  "exp": 1795863000,
  "token_type": "Bearer"
}
~~~

This is **illustrative JSON**. Actual introspection responses depend on the AS and supported fields.

### 8.1. `active=true` Is Not Enough

**`active=true`** typically indicates the AS currently considers the token active under its policy. The RS must still verify:

- The introspection result comes from a **trusted endpoint** over a protected channel.
- The token has the **right audience for this API** or corresponding resource binding.
- Granted scopes/permissions suffice for the request.
- Issuer/client/tenant claims satisfy policy.
- Introspection caching does not exceed token age or revocation SLAs.

Never accept an introspection **`active=true`** response for a token belonging to another API as automatic authorization for the current API.

### 8.2. When the Introspection Endpoint Fails

Never default to **allow all** when introspection is unavailable. Systems can design caches for previously verified valid results or risk-appropriate fail-closed policies, while accurately recording **inability to verify fresh permissions**.

High availability of the AS/introspection endpoint is part of availability design for high-security APIs.

### 8.3. JWTs Are Not Always Better Than Opaque Tokens

JWTs let the RS verify locally, reducing AS calls, yet revoking individual tokens before `exp` requires separate mechanisms. Opaque tokens let the AS manage state centrally, at the cost of introspection endpoint and cache dependencies. **Choose the format based on risk model, latency, revocation, and operations**, not merely payload readability.

## 9. Authorization Policy Requires Multiple Layers

An authorization decision can be viewed as the intersection of multiple conditions:

~~~text
allow =
    token_is_authentic_and_current
    AND token_is_intended_for_this_API
    AND token_has_required_scope
    AND caller_identity_or_client_is_allowed
    AND caller_is_authorized_for_this_resource
    AND resource_state_and_business_policy_allow
    AND required_device_or_session_conditions_are_met
~~~

In specific deployments, not every API has device posture or user identity. Yet **scope + audience cannot substitute for the actual business conditions required**.

### 9.1. Endpoint-Level Authorization

The API defines which HTTP routes/methods or RPC operations are allowed when a token holds the corresponding scope.

Examples:

| API Operation | Required Audience | Required Scope |
|---|---|---|
| `GET /orders` | Orders API | `orders.read` |
| `GET /orders/{id}` | Orders API | `orders.read` |
| `POST /orders` | Orders API | `orders.write` |
| `POST /orders/{id}/cancel` | Orders API | `orders.cancel` |
| `GET /billing/invoices` | Billing API | `billing.read` |
| `GET /audit/events` | Audit API | `admin.audit.read` |

The system must explicitly specify whether an operation requires **all scopes** or **any one of the scopes**. For example, reading sensitive data might require **`orders.read` AND `pii.read`**; an "either-or" check would over-privilege callers.

### 9.2. Object-Level Authorization

For **`GET /orders/42`**, a token with `orders.read` indicates only that the client may perform order-reading operations; the backend must also verify **that the user or client is allowed to read order 42**.

This is core to preventing **Broken Object Level Authorization (BOLA)**. An app can have full OAuth checks at the gateway and still leak data if database queries filter solely by a client-supplied ID.

### 9.3. Function-Level Authorization

Functions like **approve refund, export all tenants, rotate API keys, or configure firewall** generally demand narrower permissions than routine read operations. **Broken Function Level Authorization (BFLA)** arises when sensitive endpoints lack role/function checks.

### 9.4. State-Based Policy

An order in the **`shipped`** state may not be eligible for cancellation even though the token carries `orders.cancel` and the user owns the order. This is a **business decision** that cannot be fully represented by the mere presence or absence of a token scope.

## 10. Designing Scopes for Least Privilege

A useful scope set must be granular enough for governance without exploding into thousands of unmanageable permissions.

### 10.1. Good Scopes Have Stable Semantics

- Names bind to **specific API capabilities**, e.g., `orders.read`, `orders.cancel`.
- Each scope has an **owner**, exact description, target resource server, and sensitivity level.
- Sensitive scopes require separate issuance policies rather than appearing in every user token.
- When splitting APIs by domain, avoid generic scopes like **`read.all`** interpreted differently by each backend.
- Changing semantics of existing scopes requires versioning/migration plans to avoid unintended privilege expansion.

### 10.2. Principle of Minimal Granting

Clients should request only the scopes they genuinely need. The AS issues scopes consistent with:

1. **Registered client** and scopes the client is permitted to request.
2. **User/resource owner** for user-based flows.
3. Intended **resource/audience**.
4. **Consent/approval and risk policy** where applicable.
5. **Context** such as managed devices or execution environment when required by architecture.

**A client being permitted to request a scope does not mean every user of that client may perform that operation on every resource.**

### 10.3. Do Not Use Scope Names to Mask Missing Data Checks

A scope like **`orders.read.own`** can express clear design intent, yet the RS must still actually **check each order's owner**. Naming a scope "own" and then running an unfiltered `SELECT` provides zero security.

### 10.4. Scopes and Permissions Across APIs

Do not reuse identical scope names across multiple APIs and assume identical meaning. A system may have **`billing.read`** on the Billing API with no meaning on the Orders API. Audience keeps tokens from being used on the wrong API; scopes limit what may be done **on that API**.

## 11. Resource Indicators and Issuing Audience-Scoped Tokens

In OAuth 2.0, **resource indicators** (RFC 8707) give clients a way to specify the intended resource server when requesting tokens, where supported by the AS.

Conceptual example:

~~~http
POST /oauth/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&resource=https%3A%2F%2Forders.api.example.test&scope=orders.read
~~~

This snippet is **only a synthetic representation of the request**, omitting client authentication and concrete parameters required for real use; no credentials are shown. The Authorization Server decides whether a token can be issued for that resource and scope per policy.

### 11.1. Audience and Resource Are Not Arbitrary Parameters

**Not every AS supports the `resource` parameter identically.** Some platforms use API identifiers, resource-specific scope names, or other mechanisms. Clients and RSs must rely on the **approved issuer/AS contract**, never guessing how requests map to `aud`.

### 11.2. One Shared Token Across All Backends Causes Trouble

Suppose **Orders**, **Billing**, and **Admin** APIs all accept a single token with audience **`all-services`** and broad scopes. If one API leaks a bearer token, that token becomes useful everywhere. Designing **audience-specific access tokens** limits where a token is accepted.

If there is a valid architectural reason for a platform-wide audience, strict scope policies, trust zones, identities, and authorization controls must cover all backends on that platform.

## 12. Multi-Service: Why Not Forward API A's Token to API B?

In a microservices architecture, a request may follow the path:

**Client → Orders API → Billing API → Notification Service**.

If a client receives a token with audience **Orders API**, Orders API should not simply pass that exact token to Billing API and expect Billing API to accept it. The token was issued for **Orders**, not implicitly for **Billing**.

~~~mermaid
flowchart LR
    C["Client"] -->|"Token A: aud=Orders, scope=orders.read"| O["Orders API"]
    O -. "Do not forward Token A directly as valid" .-> B["Billing API"]
    O -->|"Request downstream-appropriate credential/token"| AS["Authorization Server / token service"]
    AS -->|"Token B: aud=Billing, scoped rights"| O
    O -->|"Use Token B for Billing"| B
    B -->|"Verify aud, scopes, subject/client, and data"| P["Policy / Data"]
~~~

### 12.1. Valid Architectural Options

- **Dedicated service credentials:** Orders API authenticates as a workload and requests a **`client_credentials`** token for Billing API when the operation does not need user-specific permissions.
- **Token exchange / on-behalf-of:** Orders API exchanges an inbound credential/token for one scoped to Billing, within AS policy and appropriate delegation semantics.
- **Direct client token for Billing:** if flow and user rights allow, the client fetches a Billing-scoped token and calls Billing through an approved path.
- **Service mesh/mTLS and identity policy:** supplements service authentication, though backends still need verified user context for user-acting operations.

**Never mint a new JWT using Orders API's own key and claim it came from the AS** unless Orders is authorized as a token issuer and Billing has a corresponding trust contract.

### 12.2. What Problem Does Token Exchange Solve?

**OAuth 2.0 Token Exchange** (RFC 8693) describes requesting a new token based on a presented token or credential per AS policy. In a properly designed flow, the downstream token can:

- Carry audience **Billing API**, not Orders API.
- Carry only necessary scopes such as **`billing.read`**, shedding excess input permissions.
- Carry subject and/or actor context when supported by the token profile and issued by the AS.
- Have a short lifetime and tight binding to the target service.

**Token exchange does not automatically allow privilege escalation.** The AS must verify the source, client eligibility, delegated/actor semantics, and user/workload permissions before issuing. **Billing API** still checks permitted data/tenants.

### 12.3. Confused Deputy

**Confused deputy** occurs when a more-privileged service is tricked into acting on behalf of an unauthorized party because it fails to bind request origin, intent, or delegation scope properly.

For example, Orders API holds client credentials to read Billing, yet accepts any user-supplied order ID and calls Billing **without checking whether the user owns that order**. Orders' token/audience for Billing may be cryptographically valid, yet Orders' authorization logic is broken.

## 13. Machine-to-Machine and Client Credentials

In automated jobs, CI/CD, backend services, and cloud workloads, no human user may be present. With a proper **client credentials** flow, the token represents permissions granted by the AS to the client/workload per policy.

For example, an inventory sync job receives:

| Client | Audience | Scope | Business Scope |
|---|---|---|---|
| `inventory-sync` | Inventory API | `inventory.write` | Updates products only for approved tenants |
| `report-scheduler` | Reporting API | `reports.create` | Generates reports only for granted departments |
| `billing-reconcile` | Billing API | `billing.reconcile` | Runs approved reconciliation tasks only |

### 13.1. Client Identity Is Not User Identity

Never map **`sub`** or client fields to an imaginary human user if the token profile represents a workload. The API must know whether it is handling a **service principal** or **user-delegated access**.

Different token profiles use **`client_id`**, **`sub`**, **`azp`**, or other claims per their own rules. **Never assume identical field semantics across issuers**; verify the data contract and issuance policy.

### 13.2. Workloads Also Need Least Privilege

Running in a private network or Kubernetes cluster does not grant a service rights to call every API. **NetworkPolicy and mTLS** shrink connectivity surfaces, while **audience and scopes** constrain where tokens work and what they can do.

### 13.3. Never Store Client Secrets Carelessly

When clients authenticate to obtain tokens, protect secrets/private keys in an appropriate secret manager, preferring strong client authentication methods supported by the AS and architecture. Never embed long-lived credentials in source code, public images, or mobile apps where secrets cannot be reliably kept confidential.

## 14. Authorization in Multi-Tenant Systems

**Multi-tenancy** raises the bar for binding **issuer, subject, client, tenant, resource, and audience**.

Suppose a token contains:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-0042",
  "aud": "https://orders.api.example.test",
  "scope": "orders.read",
  "tenant_id": "tenant-a"
}
~~~

These are synthetic claims for discussion, not a complete JWT. Upon receiving **`GET /orders/42`**, Orders API must still check:

1. Token verified from the **exact trusted issuer** with Orders audience.
2. Scope **`orders.read`** was granted.
3. Order 42 actually belongs to **`tenant-a`** or an approved related scope.
4. Subject `user-0042` has permission to read order 42 under current membership/assignments.
5. Tenant values in URLs, `Host`, or request bodies **cannot override the verified tenant context**.

### 14.1. Tenant Claims Are Signals, Not Complete Policy

If the AS embeds `tenant_id` in the token, the RS must know the claim was issued by an **authoritative issuer** and understand its exact meaning. When users belong to multiple tenants, define **how tenant selection occurs and when the token is issued**, never treating a client-submitted HTTP body field as trustworthy.

### 14.2. BOLA: Right Scope, Wrong Order

A classic mistake:

~~~text
# UNSAFE anti-example (pseudocode):
if token.scope contains "orders.read":
    return database.getOrder(request.path.orderId)
~~~

The flaw is not just how scopes are checked; the app also skips **ownership/tenant checks** before returning the order. Implemented properly, data is filtered by permissions or verified via an authorization service/tenant-isolated query.

~~~text
# Defensive model:
principal = validateAccessTokenForOrdersApi(request)
require principal.hasExactScope("orders.read")
order = database.loadOrderWithinAuthorizedTenant(
    orderId = request.path.orderId,
    tenantId = principal.verifiedTenant
)
require order exists
require policy.canReadOrder(principal, order)
return approvedOrderView(order)
~~~

**Never build database queries from a token while omitting object tenant constraints.** Never allow clients to switch to another tenant without authentication, membership checks, or valid context switching.

### 14.3. Every API Must Know the Accountable Principal

In service-to-service calls, Orders API may use a workload token to call Billing. Billing must distinguish:

- Which methods the **Orders API** workload may invoke.
- Whether the operation occurs **on behalf of a user** or as an automated job.
- Which tenants and resources may be accessed.
- Whether decisions require **user permissions**, **service permissions**, or both.

A valid actor/client token does not grant cross-tenant data access.

## 15. API Gateway, Reverse Proxy, and Separation of Responsibilities

A gateway can enforce **coarse-grained authorization**: verifying JWTs and checking issuer, audience, scopes, and routes. Backends should enforce **fine-grained authorization**: owner, tenant, record state, and business roles.

~~~mermaid
flowchart TB
    U["Client / Internet / VPN"] -->|"HTTPS + Access token"| G["API Gateway / Reverse proxy"]
    G -->|"Validate issuer, aud, signature, time, coarse scope"| ROUTE["Approved API route"]
    ROUTE -->|"Verified context + protected transport"| ORD["Orders API"]
    ROUTE -->|"Separate policy/context"| BILL["Billing API"]
    ORD --> OAUTH["Object, tenant, business authorization"]
    BILL --> BAUTH["Object, tenant, business authorization"]
    OAUTH --> DB1[("Orders data")]
    BAUTH --> DB2[("Billing data")]
    G -. "AuthN/AuthZ gateway logs" .-> SOC["SIEM / SOC"]
    ORD -. "Resource policy logs" .-> SOC
    BILL -. "Resource policy logs" .-> SOC
~~~

### 15.1. Do Not Trust Identity Data from the Internet

If a gateway injects headers like **`X-Verified-User`**, **`X-Verified-Scopes`**, or **`X-Tenant-ID`**, it must strip/overwrite client-sent headers with the same names. The backend accepts data only from an **authorized gateway** over a protected network path with proper source verification.

**An unsigned scope header or one unbound to an authoritative source is not equivalent to a verified access token.**

### 15.2. Gateway Bypass

If a backend retains a public IP, alternate cloud load balancer, exposed Kubernetes Service, or internal VPN path allowing direct API calls, attackers can bypass gateway policies. Backends must:

- Allow traffic only from approved entry points via firewalls/network policies.
- Be capable of verifying tokens directly or verifying gateway-issued context signatures depending on architecture.
- Never implicitly trust requests from **private IPs** or "internal" networks.
- Monitor direct paths, including IPv6 and failover regions.

### 15.3. Gateways Lack Full Business Context

A gateway may know **`GET /orders/{id}` requires `orders.read`**, yet generally does not know **which user/tenant owns order `{id}`** without dedicated authorization integration. Never collapse all object authorization into URL/method rules alone.

## 16. Bearer Tokens, DPoP, and mTLS Sender-Constrained Tokens

### 16.1. What Is the Risk of a Leaked Bearer Token?

When a token is **bearer**, anyone holding it can present it to the RS while it remains valid and meets other policies. This risk surfaces when tokens leak in logs, URLs, improper browser storage, weak channels, or endpoint compromises.

**Audience limits where a token is accepted; scope limits what permissions it carries.** Yet a token with valid audience and scope can still be misused if stolen.

### 16.2. Sender-Constrained Access Tokens

Some architectures use **mTLS-bound access tokens** or **DPoP (Demonstrating Proof of Possession)** to bind tokens to the presenter's key.

| Mechanism | Approach | Notes |
|---|---|---|
| **Bearer** | Anyone possessing the token can use it if API rules pass | Protect from leaks; use short TTLs and narrow scopes |
| **mTLS-bound token** | Token tied to client certificate/key and verifier checks binding | Requires cert lifecycle, two-layer verification, proxy alignment |
| **DPoP** | Client supplies a signed proof per request per supported rules | Verify proof, key-to-token binding, `htm`/`htu`, freshness, replay |

These mechanisms **do not replace audience, scope, or resource ownership**. A request with a valid DPoP proof must still be rejected if the token was issued for a different API or lacks permission.

### 16.3. Considerations Behind a Reverse Proxy

With DPoP, the **HTTP method and URI** bound in the proof must be checked per profile rules, especially if reverse proxies rewrite paths, schemes, or hostnames. Never rely on unverified headers as the authoritative source for the original URI.

With mTLS, distinguish **client → gateway** from **gateway → backend**. If TLS terminates at the gateway, the backend does not directly observe the end client's certificate; pass verification results via a **source-bound mechanism** suitable to the design—never just pasting PEM strings into arbitrary headers.

## 17. Token Lifecycle: TTL, Revocation, and Key Rotation

### 17.1. Tokens Have Bounded Lifetimes

The longer an access token lives, the wider the **window of unintended exposure** if leaked or if user permissions change. Set TTLs based on sensitivity, client model, latency, and refresh capabilities; no single number fits every system.

### 17.2. Token and Permission Revocation

Scenarios to address:

- Account disabled or user leaves the organization.
- Client credentials revoked.
- Sensitive role removed from a user.
- Token compromised.
- A permission/scope is retired.
- AS signing key or client private key suspected compromised.

**An unexpired JWT may still be accepted locally by the RS** unless revocation and permission-refresh mechanisms are built in. Options such as short TTLs, token denylists/introspection, continuous evaluation, or session termination must be designed explicitly.

### 17.3. Managing JWKS Rotation

When the AS rotates signing keys:

1. New keys must reach the RS reliably via a trusted JWKS source.
2. Valid older tokens may still require the previous key during an overlap window.
3. The RS must cap cache age while avoiding constant network fetches.
4. If a key is compromised, revocation procedures may differ from routine rotation.
5. Monitoring must distinguish **`unknown kid`**, JWKS availability errors, bad signatures, and audience mismatches.

**Never resolve `unknown kid` by disabling signature verification.** Inspect the issuer, metadata/JWKS, caches, change tickets, and key status.

### 17.4. In-Session Permission Updates

If a user is removed from the **Finance** group at 14:00 yet an existing token retains **`billing.read`** until 14:30, the RS may still accept the token per configuration. For sensitive services, define revocation SLAs and test **how permission changes actually take effect**, not merely removing IdP group membership.

## 18. HTTP Errors: 401 and 403

### 18.1. `401 Unauthorized`

**`401 Unauthorized`** is typically returned when a request lacks valid authentication credentials or the token is absent/unaccepted under the deployed Bearer/API scheme. Responses commonly include an appropriate **`WWW-Authenticate`** header, for instance:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Error parameters in the example are meaningful only when used per standard without leaking sensitive details. **401 may include wrong-audience tokens** when a token is invalid for this resource under API policy.

### 18.2. `403 Forbidden`

**`403 Forbidden`** is typically appropriate when credentials are authenticated yet the caller **lacks permission** for the current action. In OAuth Bearer Token Usage (RFC 6750), missing scopes can use **`insufficient_scope`**:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.cancel"
Cache-Control: no-store
~~~

**Not every 403 should advertise required scopes.** For sensitive APIs or resources whose existence must stay hidden, apps may apply tailored response policies such as 404 in designed contexts to avoid resource enumeration.

### 18.3. Handling Table

| Scenario | Example Decision | Notes |
|---|---|---|
| Missing access token on protected endpoint | 401 | Directs client to valid authentication flow |
| Invalid signature or issuer | 401 / `invalid_token` | Never fall back to skipping signature checks |
| Valid signature yet `aud` belongs to another API | 401 / `invalid_token` | Reject cross-audience use |
| Token expired or before `nbf` | 401 / `invalid_token` | Account for bounded clock skew |
| Valid token missing required scope | 403 / `insufficient_scope` | Expose scope name only if policy allows |
| Has scope yet user does not own object | 403 or 404 per policy | Verify ownership/tenant, not just scope |
| Backend cannot reach introspection | Control failure per architecture; never auto-allow | Distinguish availability from revoked token |
| Has API scope yet lacks business permission | 403 per policy | Separate gateway and application AuthZ |

In all cases, **internal logs can record more granular reasons than public responses**, provided tokens and sensitive data are never logged.

## 19. Preventing Common Authorization Mistakes

| Design Flaw | Consequence | Control |
|---|---|---|
| Verify JWT signature only, skip `aud` | API A token accepted at API B | Exact audience validation |
| Accept ID token as access token | Token confusion, wrong credential type | Token type/profile validation |
| Accept any issuer sharing a common JWKS | Weak trust boundary across IdPs/tenants | Separate issuer-key-audience policies |
| Trust `scope` claim before verifying token | Client forges permissions in payload | Verify signature/introspection before applying rights |
| Substring scope checking | `billing.read` confused with `orders.read` | Exact scope matching |
| Treat scope as access to all objects | BOLA/IDOR, cross-user data leakage | Object/tenant authorization |
| Treat admin role in JWT as permanent | Old rights survive until token expiry | Risk-based TTL/revocation/JIT |
| Use `aud=all-services` without controls | Over-broad token across microservices | Resource-specific tokens |
| Forward user token downstream to wrong audience | Token confusion, token leakage | Token exchange/appropriate credentials |
| Trust `X-Verified-Scopes` from Internet requests | Privilege spoofing via headers | Gateway sanitization, backend trust restriction |
| Rely on CORS to protect APIs | Non-browser clients still send requests | Server-side OAuth/AuthZ |
| Trust private IP or VPN as API authorization | Bypass when network exposure shifts | Per-API AuthN/AuthZ |
| Mint tokens with unnecessary permissions | Larger impact when leaked | Minimal scopes, narrow audience |
| Silence `kid`/JWKS rotation errors with `verify=false` | API accepts forged tokens | Manage key rotation and fail modes |
| Omit tenant context checks | Cross-tenant disclosure | Verified tenant + DB-level isolation |
| Log access tokens or place in URLs | Replay and secret leakage | Redaction, header transport, retention |
| Omit negative tests | Over-privileged access goes unnoticed | Matrix testing cross-audience, scope, object |

### 19.1. CORS Is Not Authorization

**Cross-Origin Resource Sharing (CORS)** is a browser mechanism restricting whether one page can read responses from another origin. A `curl` client, backend service, or custom app is not constrained by CORS in the same way.

**Never use `Access-Control-Allow-Origin`** as the sole criterion for whether an API may be called. APIs must still verify tokens, scopes, audiences, and data permissions.

### 19.2. Rate Limiting Is Not Authorization

Rate limiting caps request rates by verified user/client/IP/route, helping prevent abuse and overload. Yet a caller limited to 1 request/second can still achieve unauthorized access if **object authorization is missing**. Blocking high volume does not fix per-request permission flaws.

## 20. Authorization Matrix for a Synthetic API System

Suppose an enterprise runs three resource servers:

- **Orders API:** manages customer orders.
- **Billing API:** manages invoices and payment reconciliation.
- **Audit API:** serves security and operations staff.

For each API, define **resource identifier, scope set, role/context, and data conditions**.

| API | Accepted Audience | Operation | Required Scope | Additional Checks |
|---|---|---|---|---|
| Orders | `https://orders.api.example.test` | `GET /orders/{id}` | `orders.read` | User authorized for order's tenant/assignment |
| Orders | `https://orders.api.example.test` | `POST /orders` | `orders.write` | Active tenant, valid payload, quota/owner rule |
| Orders | `https://orders.api.example.test` | `POST /orders/{id}/cancel` | `orders.cancel` | User authorized, order state cancellable |
| Billing | `https://billing.api.example.test` | `GET /invoices/{id}` | `billing.read` | Matching tenant and invoice access rights |
| Billing | `https://billing.api.example.test` | `POST /reconciliations` | `billing.reconcile` | Approved workload or operations role only |
| Audit | `https://audit.api.example.test` | `GET /events` | `admin.audit.read` | Auditor role, bounded dataset and time range |

**This matrix is insufficient for deployment** without per-HTTP-method rules, authn flows, policy versions, and token verification mechanisms. It serves as the alignment baseline for API, IAM, and SOC teams on who is permitted what.

### 20.1. Example: Four Requests with the Same Token

Suppose an AS-verified access token **`T1`** has:

~~~text
iss = https://identity.example.test
aud = https://orders.api.example.test
scope = "orders.read"
sub = user-0042
tenant = tenant-a
~~~

| Request | Condition | Expected |
|---|---|---|
| `GET Orders /orders/42` | Order 42 belongs to `tenant-a` and `user-0042` may read it | **Allow** |
| `POST Orders /orders` | Token lacks `orders.write` | **Deny** |
| `GET Billing /invoices/42` | Token audience is Orders, not Billing | **Deny** immediately during Billing token check |
| `GET Orders /orders/900` | Order 900 belongs to `tenant-b` or user lacks grant | **Deny** despite valid `aud` and `orders.read` |

**The most important tests** are the last two cases: they clearly separate **wrong-resource token** errors from **object-permission** failures.

### 20.2. Token from Another Issuer

A token issued by **`https://other-identity.example.test`** must not be accepted merely because it contains `aud` Orders and scope `orders.read`. The RS must rely on a trusted issuer list and **per-issuer key binding**. If multiple issuers are supported, each requires its own audience/claim mapping contract and policy.

## 21. Vendor-Neutral YAML Policy

This is a **security intent specification**, not a runnable config for any API gateway, Spring Security, Envoy, Nginx, Kong, cloud API gateway, or IdP:

~~~yaml
apiAuthorizationPolicy:
  name: scoped-audience-authorization
  environment: isolated-training
  trust:
    acceptedIssuer: https://identity.example.test
    jwksSource: managed-issuer-metadata
    allowedSigningAlgorithms:
      - RS256
      - ES256
    requireSignatureVerification: true
    rejectUnsignedTokens: true
    requireAccessTokenTypeValidation: true
    requireExpirationCheck: true
    requireNotBeforeCheck: when-present
    clockSkew: bounded-by-security-policy
  resourceServers:
    - name: orders-api
      audience: https://orders.api.example.test
      tokenProfile: issuer-approved-oauth-access-token
      defaultAction: deny
      operations:
        - method: GET
          path: /orders/{id}
          scopesAll:
            - orders.read
          additionalPolicy:
            - verified-tenant-boundary
            - object-ownership-or-approved-assignment
        - method: POST
          path: /orders
          scopesAll:
            - orders.write
          additionalPolicy:
            - tenant-active
            - payload-and-business-validation
        - method: POST
          path: /orders/{id}/cancel
          scopesAll:
            - orders.cancel
          additionalPolicy:
            - object-ownership-or-approved-assignment
            - cancellation-state-allowed
    - name: billing-api
      audience: https://billing.api.example.test
      tokenProfile: issuer-approved-oauth-access-token
      defaultAction: deny
      operations:
        - method: GET
          path: /invoices/{id}
          scopesAll:
            - billing.read
          additionalPolicy:
            - verified-tenant-boundary
            - invoice-access-policy
    - name: audit-api
      audience: https://audit.api.example.test
      tokenProfile: issuer-approved-oauth-access-token
      defaultAction: deny
      operations:
        - method: GET
          path: /events
          scopesAll:
            - admin.audit.read
          additionalPolicy:
            - active-auditor-role
            - approved-data-scope
  propagation:
    neverForwardTokensToWrongAudience: true
    downstreamTokenExchange: only-by-authorized-client
    stripUntrustedIdentityHeaders: true
    preserveTrustedIdentityViaAuthenticatedChannel: true
  tokenLifecycle:
    enforceShortLivedAccess: risk-based
    manageRevocationAndRoleChanges: true
    supportSigningKeyRotation: true
    prohibitBearerTokenInQueryOrLogs: true
  defenseInDepth:
    tlsClientToGateway: required
    tlsGatewayToBackend: verify-upstream-identity
    denyDirectBackendExposure: true
    protectIpv4AndIpv6: true
    applicationResourceAuthorization: required
  observability:
    logIssuerAudienceScopeDecision: without-token-secrets
    logPolicyAndResourceId: minimal-necessary
    monitorCrossAudienceRejections: true
    monitorMissingScopesAndObjectDenials: true
    auditPolicyChanges: true
  governance:
    requireApiScopeCatalogOwner: true
    reviewPrivilegedScopes: true
    requireApprovedChanges: true
    testPositiveAndNegativeCases: true
    keepRollbackPlan: true
~~~

**Note on algorithm list:** `RS256` and `ES256` in the template merely illustrate cryptographic contract choices. Real systems **enable only algorithms/keys approved by both AS and RS**, rather than enabling every algorithm for "compatibility."

Fields like **`scopesAll`**, **`tokenProfile`**, or **`requireAccessTokenTypeValidation`** must be translated into features and claim conventions **actually supported by your platform**. A YAML file stating `deny` does not prove the product enforces it.

## 22. Resource Server Pseudocode: Verify First, Then Authorize

The pseudocode below illustrates separating token validation, scope checking, and resource authorization. It is **not runnable code or a new JWT parser implementation**.

~~~text
function authorizeRequest(request, apiConfig):
    credential = extractAccessTokenFromApprovedTransport(request)
    if credential is missing:
        return deny401("missing_token")

    validated = trustedOAuthTokenValidator.validate(
        credential,
        trustedIssuers = apiConfig.trustedIssuers,
        requiredAudience = apiConfig.audience,
        acceptedTokenProfiles = apiConfig.acceptedTokenProfiles,
        signingKeyAndAlgorithmPolicy = apiConfig.keyPolicy,
        requiredTemporalClaims = apiConfig.timePolicy
    )
    if validated is invalid:
        return deny401("invalid_token")

    matchedOperation = apiConfig.operations.match(
        normalizedPath = request.path,
        method = request.method
    )
    if matchedOperation is missing:
        return denyByDefault()

    if not validated.hasAllExactScopes(matchedOperation.requiredScopes):
        return deny403("insufficient_scope")

    principal = mapValidatedSubjectAndClient(validated)
    resource = loadResourceWithinVerifiedContext(
        resourceId = request.path.resourceId,
        tenant = principal.verifiedTenantContext
    )

    if not businessPolicy.isAllowed(principal, matchedOperation, resource):
        return denyAccordingToResourceDisclosurePolicy()

    return executeApprovedOperation(principal, resource)
~~~

### 22.1. Invariants to Guarantee

- **`trustedOAuthTokenValidator`** must be an appropriate verification library, never merely base64-decoding JSON.
- **`requiredAudience`** comes from server configuration, never from client-supplied `aud` or `Host`.
- **`hasAllExactScopes`** matches verified scopes per profile and policy.
- **`resource`** must be loaded within the verified tenant/permission context, not solely by client-supplied ID.
- **`denyByDefault`** covers newly added unprotected routes or methods.
- **HTTP responses** must not leak tokens, key material, or sensitive verification internals.

### 22.2. Checks at Gateway and Backend

If the gateway already validated the access token, the backend may **re-verify the token itself** or consume trusted context passed over a protected mechanism; implementation depends on architecture. Yet the backend must never **trust client-set headers** or skip object authorization.

### 22.3. Do Not Mix Error Codes

A **wrong-`aud`** token does not become valid just because the endpoint shares a matching scope name; reject it during token validation. If a token targets the right API yet lacks scope, resource policy checks should return a clear denial per defined rules.

## 23. Testing Valid Requests in Authorized Environments

Examples below are strictly for **labs or APIs you are authorized to test**. Never use someone else's real tokens, never print tokens to logs, and never probe out-of-scope endpoints.

### 23.1. Request Over HTTPS

~~~bash
# Run in lab with ACCESS_TOKEN issued by lab AS.
# Never put tokens directly in URLs, logs, or documentation.
curl --fail-with-body \
  --header "Authorization: Bearer $ACCESS_TOKEN" \
  --header "Accept: application/json" \
  "https://orders.api.example.test/orders/42"
~~~

**Domain `example.test` is illustrative only**; replace it with your controlled lab service name during exercises. Depending on your `curl` version, `--fail-with-body` may not exist; use your installed version's equivalent if needed.

Never use **`-k`/`--insecure`** to skip TLS verification during token tests. Sending Bearer tokens when TLS verification is disabled exposes credentials in transit.

### 23.2. Inspecting HTTP Status and Logs

In a lab, a **`200`** result does not prove object-level authorization is enforced; it might be public data or an overly privileged test user. Combine:

- Positive tests with tokens having the right `aud`, scope, and object.
- Negative tests with wrong `aud` and missing scope.
- Negative tests with right `aud`/scope yet wrong user/tenant.
- Gateway/backend logs confirming **which rule actually enforced the decision**.

### 23.3. Why Not Decode Tokens on Untrusted Websites?

An access token is a credential; pasting a raw token into a public debug website or chat can expose access. When inspecting JWTs in a lab, use organization-approved tools, **use only synthetic or redacted payloads**, and remember decoding alone does not verify signatures.

## 24. Monitoring Scope- and Audience-Based Authorization

**A blocked request** may be legitimate activity using the wrong token, a route misconfiguration, or permission probing. SOC/NOC need sufficient logs to classify properly without assuming every 403 is an attack.

### 24.1. Fields to Include

| Field | Source | Meaning |
|---|---|---|
| Timestamp / request ID / trace ID | Gateway and backend | Correlate events across services |
| API/service name | Resource server | Know which audience should be accepted |
| Token issuer (verified if valid) | Token validator | Distinguish trusted issuers vs bad tokens |
| Expected audience | API config | Basis for resource matching |
| Actual audience classification | Validator | Distinguish match/mismatch without logging excess token data |
| Required vs granted scope category | AuthZ layer | Identify missing operation permissions |
| Client ID and subject pseudonym | AS/validator | Distinguish workloads, apps, and users |
| Tenant/record class | Application policy | Analyze cross-tenant and BOLA denials |
| Validation reason | Validator | `invalid_signature`, `expired`, `wrong_audience`, `unknown_kid`... |
| Authorization outcome | API | Allow/deny and rule ID |
| Policy/config version | Deployment | Correlate errors with recent changes |
| Network context | Proxy/TLS layer | Verified IP, upstream route, mTLS state where needed |

**Never store access tokens, refresh tokens, `Authorization` headers, DPoP private keys, client secrets, or raw session cookies** in logs. For correlation, use appropriate IDs, controlled hashes, or event codes that do not allow credential reuse.

### 24.2. Synthetic Log: Wrong Audience

~~~json
{
  "timestamp": "2026-11-28T18:10:00+07:00",
  "environment": "synthetic-training",
  "event": "api_token_validation_failed",
  "request_id": "lab-api-req-101",
  "resource_server": "billing-api",
  "trusted_issuer": "https://identity.example.test",
  "expected_audience": "https://billing.api.example.test",
  "presented_audience_classification": "orders-api-token",
  "validation_stage": "audience",
  "reason": "wrong_audience",
  "http_status": 401,
  "application_operation_executed": false,
  "access_token_recorded": false
}
~~~

In this example, the token may still be valid for the **Orders API**. Billing rightly rejects it due to a **resource mismatch**; check client or token-exchange flows before attributing it to intrusion.

### 24.3. Synthetic Log: Valid Scope, Wrong Tenant

~~~json
{
  "timestamp": "2026-11-28T18:12:00+07:00",
  "environment": "synthetic-training",
  "event": "api_resource_authorization_denied",
  "request_id": "lab-api-req-102",
  "resource_server": "orders-api",
  "verified_audience": "https://orders.api.example.test",
  "scope_check": "orders.read:pass",
  "subject_ref": "user-0042",
  "verified_tenant": "tenant-a",
  "resource_tenant": "tenant-b",
  "policy_rule": "deny-cross-tenant-order",
  "decision": "deny",
  "http_status": 403,
  "resource_data_returned": false,
  "access_token_recorded": false
}
~~~

This illustrates **right audience/scope yet denied by object-level authorization**. It demonstrates why **two separate authorization layers** are needed; do not collapse both failures into "token invalid."

### 24.4. Alerts Worth Tracking

- A **`client_id`** repeatedly presenting tokens to APIs with mismatched audiences.
- Sudden spike in **`insufficient_scope`** after issuer, client registration, or gateway route changes.
- A single valid token probing multiple unpermitted IDs/tenants.
- New resource servers **lacking audience checks** or using wildcard audiences.
- Spikes in **`unknown kid`** or invalid signatures following AS key rotation.
- Tokens issued with high-privilege scopes or broad audiences outside baseline.
- Backend APIs called **outside intended gateway paths**.
- Revoked accounts/services whose old tokens/sessions keep getting accepted past SLA.

## 25. Rollout and Governance Roadmap for Scope/Audience

### Step 1 – Inventory Resource Servers

List each API, hostname, backend, public/internal routes, audience identifier, and TLS termination point. Separate **Orders**, **Billing**, **Admin**, and services by trust level. Avoid shared audiences without approved architectural justification.

### Step 2 – Build a Scope Catalog

For each API operation:

1. Define **required scope(s)**.
2. Document which user/workload roles may be issued them by the AS.
3. Indicate **read/write/export/admin** nature and associated risk.
4. Attach **object/tenant/business policies** checked after scope validation.
5. Assign an owner and versioning rules when scope semantics change.

### Step 3 – Establish Issuer and Token Profiles

Align **trusted issuers, JWKS, token formats, audiences, time claims, and scope claim mappings**. If supporting multiple issuers, isolate policies and trust keys per issuer.

### Step 4 – Review Clients and OAuth Flows

Interactive user clients should use appropriate flows, typically **authorization code with PKCE** where recommended; workloads can use **client credentials** when appropriate. Client scope/audience requests must be supported and approved by the AS. Never grant every client all scopes just to "avoid 403s."

### Step 5 – Enforce at Gateway and Backend

The gateway validates access tokens and coarse policies; the backend verifies object/tenant/business rules. Inspect header trust chains, upstream TLS/mTLS, firewalls, and bypass paths, including IPv6/cloud.

### Step 6 – Positive and Negative Tests

Test valid/invalid pairs of issuer, audience, scopes, role, subject, tenant, object, and token type. Test missing tokens, expired tokens, JWKS rotation, and introspection outages per environment.

### Step 7 – Staged Rollout

Deploy by API/operation, canary, and policy version, alerting on anomalous 401/403 spikes. Agree on legacy client handling; **never disable audience checks** just to preserve compatibility.

### Step 8 – Lifecycle and Periodic Reviews

Periodically audit issued scopes, token TTLs, client registrations, new endpoints, exempt routes, high-privilege workloads, revocation times, and log correlation. Reassess whenever adding microservices, tenants, or gateway topology changes.

## 26. Safe Lab Test Matrix

Tests below use **only synthetic tokens, clients, and APIs belonging to systems you manage or are authorized to test**. Never test real user tokens, probe production data, or put credentials in public files/logs.

| Code | Scenario | Expected Result |
|---|---|---|
| T-01 | Valid token, right issuer/`aud` Orders, scope `orders.read`, user owns order | **Allow** reading permitted order |
| T-02 | Orders token used to call Billing | **Deny** due to wrong audience |
| T-03 | Billing token lacking `billing.read` | **Deny** due to insufficient scope |
| T-04 | Orders token with `orders.read` reading another tenant's order | **Deny** per object/tenant policy |
| T-05 | Orders token signed with untrusted key | **Deny** invalid signature |
| T-06 | Token from untrusted issuer with plausible-looking claims | **Deny** invalid issuer |
| T-07 | Expired (`exp`) or pre-`nbf` token | **Deny** per time policy |
| T-08 | JWT header tries disallowed/unsigned algorithm | **Deny** per key/algorithm policy |
| T-09 | OIDC ID token presented as Orders access token | **Deny** wrong token type/audience/profile |
| T-10 | Scope claim contains `billing.read`, operation needs `orders.read` | **Deny**; no substring matching |
| T-11 | Token has audience array per allowed profile containing Orders | Enforce policy and test scope/object; never auto-allow all routes |
| T-12 | Token has `aud` array lacking Orders | **Deny** wrong audience |
| T-13 | Opaque token `active=true` but for another API's audience | **Deny** wrong audience |
| T-14 | Introspection unavailable in lab | Never auto-allow-all; cache/fail mode per design |
| T-15 | Orders exchanges token per policy to call Billing | Billing validates downstream token and resource rights |
| T-16 | Orders forwards raw wrong-`aud` token to Billing | Billing **denies** |
| T-17 | Client credentials token without user identity calls user-delegated endpoint | **Deny** if endpoint requires user context |
| T-18 | Token has scope yet order state disallows cancel | **Deny** per business policy |
| T-19 | Client sends `X-Verified-Scopes` or `X-Verified-User` | Gateway strips/overwrites; grants no permissions |
| T-20 | Direct origin path to backend in lab | Firewall/authz blocks per policy; no gateway bypass |
| T-21 | Revoke role/disable user while token remains unexpired | Revoke/recheck behavior meets approved SLA |
| T-22 | AS rotates signing key validly | New tokens verify; old tokens handled per approved overlap |
| T-23 | API over IPv6 or failover route | Same issuer/`aud`/scope/object checks as IPv4 |
| T-24 | Valid vs invalid DPoP/mTLS sender binding proof in supporting lab | Token bound to sender and proof checked accurately |

### 26.1. Evidence for Each Case

1. **Environment, API/audience, operation, required scopes**, and policy version.
2. Token profile and **redacted metadata**, never recording real bearer tokens.
3. Verification results for issuer/signature/time/audience.
4. Separate outcomes for scope and object/tenant authorization.
5. HTTP response code and logs at the **exact enforcement layer**.
6. Confirmation that **the request did not reach the backend** if the gateway is responsible for blocking, or **returned no data** if the backend denied it.
7. Impact on legitimate clients and rollback plan.

### 26.2. Why HTTP 403 Alone Is Insufficient

A 403 may come from the gateway, WAF, application, or a network rule. To conclude **the audience check blocked properly**, logs must show **rejection occurred at audience validation**, not because an endpoint was offline or a backend returned 403 arbitrarily.

### 26.3. Testing a "Valid Token, Wrong Data" Case

With two synthetic tenants A and B, issue a valid Orders token to a user in A. Attempting to read an order belonging to B **must be denied**, even though the token has `aud` Orders and `orders.read`. This is the essential test for object-level authorization.

## 27. Runbook When Scope/Audience Misauthorization Is Detected

Suppose SOC discovers Billing API returned data to a client holding only an Orders API access token. This could stem from a config error, a backend path skipping validation, or a new service misconfiguring shared auth middleware.

### Phase 1 – Verify

1. Record **request ID, API, timestamp, client ID, issuer, expected audience, actual audience classification, and policy version**.
2. Check token profile and signature/issuer/time validation results; **never store real tokens in tickets**.
3. Check which gateway the request traversed and whether bypass or alternate LB/VPN paths exist.
4. Verify whether Billing actually **executed the operation and returned data** or merely mislogged a status code.
5. Review recent changes to AS token claims, API audience configs, gateway/backend, and service deployments.
6. Estimate which other clients/tokens are affected by the same rule.

### Phase 2 – Contain

- Fix Billing's audience allowlist to match only its approved **resource identifier**.
- Ensure the backend never relies on scope/role headers from unverified sources.
- If bearer tokens leaked, trigger AS revocation/TTL-shortening procedures and assess affected token scopes/audiences.
- Restrict backend bypass paths via firewalls/mTLS/API gateways where appropriate.
- Never grant an **`all`** audience or disable signature validation as a "quick fix" for misconfiguration.
- For service-impacting changes, use staged rollout, rollback readiness, and monitoring.

### Phase 3 – Verify Fix

1. Orders token calling Orders validly: **allow** per scope/object.
2. Same token calling Billing: **deny** at audience validation.
3. Billing token with valid scope lacking object permission: **deny**.
4. Billing token meeting all conditions: **allow**.
5. Direct backend/IPv6/failover paths: cannot bypass authorization.
6. App and gateway logs carry correlated request IDs without secret tokens.

### Phase 4 – Impact Assessment and Lessons Learned

If data may have been accessed improperly, combine gateway, API, database, and tenant logs to identify which records were returned based on evidence. Document timeline, root cause, time to detect, data scope, and preventive changes. **Do not assume every HTTP 200 read sensitive data** without checking response bodies/results and application logs; yet do not dismiss risk while evidence remains incomplete.

## 28. Synthesis Case Study: Orders Token Misused Against Billing

A client app has two features: viewing orders and viewing invoices. It uses OIDC to authenticate users and obtains an access token with **Orders audience** and `orders.read` scope.

In a new release, the client reuses this token to call the **Billing API**, assuming "the user logged in once, so the token works across all services." The Billing gateway verifies only signature and `exp` from the shared issuer, omitting `aud` validation. Consequently, Billing processes requests using tokens never intended for it.

### 28.1. Where Were the Mistakes?

- **At the client:** using a token for the wrong resource server; it must request a properly scoped token or use an AS-supported flow.
- **At Billing:** missing audience validation, allowing **token substitution/cross-audience use**.
- **In governance:** lacking an audience-to-API matrix and negative tests.
- **In multi-service architecture:** if Billing is called via Orders, design token exchange/dedicated credentials and user/tenant permissions rather than forwarding tokens arbitrarily.

### 28.2. Do Not Fix by Expanding Permissions

A flawed reaction would be changing Billing to accept the **Orders audience** or granting every token **`billing.read`**. That **expands privilege** and masks the bug. Fix the client flow, have the AS issue target-specific tokens, and enforce mandatory verification at Billing.

### 28.3. Post-Fix Behavior Matrix

| Request | Token | Outcome |
|---|---|---|
| `GET Orders /orders/42` | `aud` Orders, `orders.read`, valid owner | Allow |
| `GET Billing /invoices/42` | `aud` Orders, `orders.read` | Deny wrong audience |
| `GET Billing /invoices/42` | `aud` Billing, `billing.read`, invoice matches tenant/owner | Allow |
| `GET Billing /invoices/99` | `aud` Billing, `billing.read`, invoice in another tenant | Deny object authorization |
| `GET Billing /invoices/42` | ID token with `aud` `client_id` | Deny token type/profile |

### 28.4. Conclusion

**Audience controls where a token is accepted; scope controls which operation groups the token may request; resource-level authorization controls which data is accessible.** All three must be verified independently from trusted sources.

## 29. Self-Check Questions and Exercises

### Question 1

How do scope and audience differ in purpose?

**Hint:** audience identifies the intended API/resource; scope specifies operation permissions granted within the token's context.

### Question 2

Why must Billing reject a JWT with a valid signature and `billing.read` scope if `aud` only lists Orders?

**Hint:** the token was not issued for Billing, so it is invalid as a credential for Billing.

### Question 3

How does an access token differ from an ID token, especially regarding `aud`?

**Hint:** ID tokens target the OIDC client, whereas access tokens target the granted resource server; never use ID tokens in place of access tokens.

### Question 4

Two tokens both contain `orders.read`, yet one can read order 42 and the other cannot. Can this be valid behavior?

**Hint:** Yes. User/tenant/resource ownership is verified independently of scope.

### Question 5

Is receiving **`active=true`** from opaque token introspection enough for an API to permit reading data?

**Hint:** Not yet. You must still check audience, scope, resource, issuer/context, and policy.

### Question 6

Why must an API avoid **substring** matching when checking scopes?

**Hint:** scope names are independent contract identifiers; match tokenized exact values.

### Question 7

Orders service needs to call Billing on behalf of a user. What options are safer than forwarding the raw Orders token?

**Hint:** AS-authorized token exchange/on-behalf-of or dedicated workload credentials per semantics.

### Question 8

A trusted issuer publishes a new signing key, yet the API reports `unknown kid`. Should verification be disabled to restore service?

**Hint:** No. Check metadata/JWKS caches, key rotation, issuer configuration, and fail-mode policies.

### Question 9

A bearer token has the right `aud`/scope but leaks. What roles do DPoP/mTLS, TTL, and revocation play?

**Hint:** reduce the chance an entity lacking the key can use the token, shrink the usable window, and revoke access per system capabilities.

### Question 10

Why do CORS, VPNs, and API gateways fail to replace object- and tenant-level authorization?

**Hint:** CORS is a browser restriction; a VPN is a transport path; gateways may know only coarse policy, not all data ownership rules.

### Question 11

When should 401 vs. 403 be returned for invalid tokens vs. missing scopes?

**Hint:** 401 typically applies to missing/invalid authentication credentials; 403 applies when the caller is authenticated/understood yet lacks sufficient authorization/scope.

### Question 12

A client-credentials token calls an API endpoint reserved for user-only actions. Why must the API deny it even if the scope name looks right?

**Hint:** the endpoint requires subject type/delegation and user/business context, not merely a scope string.

### Design Exercise

An enterprise deploys **Orders API**, **Billing API**, **Reporting API**, and **Audit API** behind an API gateway, serving both mobile clients and Kubernetes workloads. Complete the following:

1. Assign **distinct audience/resource identifiers** for each API and list trusted issuers.
2. Design a **scope catalog**, separating read, write, cancel, reconciliation, and report-export permissions.
3. Build an **`HTTP/RPC operation → audience → scopes → object/tenant authorization`** matrix.
4. Diagram how a mobile client requests a token to view orders and how a workload calls Billing using client credentials.
5. Describe when to use **token exchange** when Orders API calls Billing on a user's behalf; explain why raw Orders tokens must not be forwarded as-is.
6. Write validation rules for JWTs and opaque tokens: issuer, signature/introspection, audience, token type, time claims, scopes, and resource rights.
7. Draft at least **ten positive/negative tests**, covering wrong `aud`, missing scope, ID token misuse, cross-tenant access, JWT key rotation, and API bypass.
8. Design logs that avoid exposing tokens while capturing request IDs, policy versions, and distinct gateway vs. backend denial reasons.
9. Propose how to handle a user leaving the organization while an existing token remains unexpired.
10. Explain the complementary roles of **TLS/mTLS, firewalls, WAF, rate limiting, DNS, VPNs, and IDS/IPS** alongside API authorization.

**Success criteria:** each API has a clear audience, each operation has exact scopes, every object/tenant is checked against real permissions, and the system demonstrates **denial** conditions—not just permitted ones.

## 30. Key Takeaways

- **Audience (`aud`) limits which resource servers accept a token**; a validly signed token with the wrong audience must be rejected.
- **Scopes limit capabilities granted to an access token** per agreed AS and API semantics; they are not roles or blanket access to all objects.
- **ID tokens are not access tokens**; reject tokens with the wrong type, issuer, profile, or audience.
- **JWTs must verify signature, issuer, time claims, algorithm/key, and audience** before trusting scopes; opaque tokens require trusted introspection per policy.
- **Endpoint scope checks and object/tenant/business authorization are two independent steps**; both are required to curb BOLA/BFLA.
- **Tokens should carry minimal audiences and scopes.** Never forward one API's access token directly to another API; use token exchange or credentials matching real permissions.
- **Leaked bearer tokens can be replayed**; short TTLs, secret protection, revocation, and DPoP/mTLS where suitable reduce risk without replacing authorization.
- **API gateways enforce coarse policies, while backends must check resources and prevent bypasses** using TLS, firewalls, service identities, and data policies.
- **401, 403, and audit logs must accurately reflect technical causes** without disclosing access tokens or sensitive details.
- **Testing positive and negative cases from issuer/audience/scope down to tenant/object**, including permission changes over time and IPv4/IPv6 paths, is how policy enforcement is proven.

# Identity Sources, Trusted Issuers, and Audiences

A JWT holds security value only when the recipient clearly understands **who issued the token**, **which subject the token represents**, and **who the token was issued for**. These three questions are commonly represented by the concepts of issuer, subject, and audience. If a system verifies the signature yet fails to properly validate the issuer or audience, a token valid in one context can still be misused in another.

This lesson belongs to the **Trust Fundamentals** chapter of the **Security – JSON Web Token (JWT)** module. The content applies to Identity Providers, OAuth Authorization Servers, applications, APIs, and distributed systems in general, independent of programming language or framework.

## 1. Three Roles to Distinguish

In an authentication and API access flow, multiple parties may participate. Similar-sounding names denote distinct roles:

| Role | Meaning | Corresponding Question |
| --- | --- | --- |
| **Identity Provider (IdP)** | System that authenticates users or provides identity information | How was the user authenticated? |
| **Authorization Server** | System that issues tokens and makes authorization/delegation decisions per protocol | Which tokens, resources, and scopes is the client granted? |
| **Issuer** | Party that issues a specific token; identified in a JWT via the **iss** claim | Which party is responsible for issuing these claims? |
| **Subject** | Entity the token refers to; typically a user or workload, identified via **sub** | Who/what is the token representing? |
| **Client** | Application requesting tokens or using tokens to access resources | Which application is requesting access? |
| **Resource Server / API** | Party receiving access tokens and protecting resources | Is this token meant for this API, and is the request permitted? |
| **Audience** | Intended recipient(s) of the token; represented by the **aud** claim | Which party is the token issued to be accepted by? |

An organization may use the same product for both IdP and Authorization Server roles. Nevertheless, when verifying tokens, the resource server must still check the exact **token issuer**, token profile, and audience; never infer trust merely from a product name or from two systems belonging to the same company.

## 2. Issuer, Subject, and Audience in JWT

A JWT can contain many claims. The three claims below are foundational for identifying the issuing source, principal, and intended recipient.

### 2.1. iss — Issuer: Who Issued It?

The **iss** (*issuer*) claim identifies the party that issued the JWT. Per RFC 7519, the value is a case-sensitive string; in OAuth/OIDC systems, it is typically a URI identifier of the authorization server or issuer.

Example:

~~~json
{
  "iss": "https://identity.example.org"
}
~~~

The resource server must match **iss** against an issuer it is configured to trust. Do not merely check that the claim is present, do not use loose matching such as substring checks, and do not automatically trust any issuer self-declared by the token.

For example, if the API accepts only **https://identity.example.org**, the following values are not implicitly equivalent:

- **https://identity.example.org/**
- **https://identity.example.org.evil.example**
- **http://identity.example.org**
- **https://identity.example.org/tenant-b**

The issuer is matched using the exact identifier specified by the protocol/profile. Do not arbitrarily normalize URLs, strip trailing **/**, alter casing, or change schemes before comparing unless the issuer contract specifies doing so.

### 2.2. sub — Subject: Who Is the Token About?

The **sub** (*subject*) claim identifies the principal that the token represents. The subject can be:

- An end user, e.g., **user-42**.
- An application or workload, e.g., **billing-worker**.
- Another entity according to the issuer's identity model.

Example:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42"
}
~~~

Do not assume **sub** is a globally unique identifier across all issuers. Two different issuers can both issue **sub = "user-42"** for completely different entities. When storing identity links, use the **(iss, sub)** pair as the issuer-scoped identifier key unless the system has an explicitly defined global identifier rule.

In OpenID Connect, subject identifiers can be public or pairwise. Pairwise subjects give the same user different identifiers across different clients/sectors to reduce cross-application activity correlation. Therefore, do not compare **sub** values from two different clients and conclude they definitely refer to the same person.

For tokens representing a workload or client, **sub** may represent the application itself rather than an end user. Never infer "a user is logged in" merely because a token contains **sub**.

### 2.3. aud — Audience: Who Is the Token For?

The **aud** (*audience*) claim indicates the intended recipient(s) of the token. Per RFC 7519, **aud** can be a single string or an array of strings. Audience values are case-sensitive identifiers.

Example token intended for the billing API:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "https://billing-api.example.org",
  "scope": "invoice:read"
}
~~~

The Billing API must verify whether the audience includes its own identifier per the token contract. A properly signed token intended solely for the payment API must not be accepted by the billing API.

If **aud** is an array:

~~~json
{
  "aud": [
    "https://billing-api.example.org",
    "https://reporting-api.example.org"
  ]
}
~~~

then each resource server must verify that it is in the allowed audience set and that the token was issued for the appropriate purpose. Do not broaden audiences merely for the convenience of reusing one token across multiple APIs.

**Audience is not scope.** Audience answers which API the token is sent to; scope/permission answers which actions the client or subject is allowed to perform. A token with the right **aud** that lacks **invoice:read** must still be rejected when invoking the invoice-reading function.

### 2.4. Quick Distinction Table

| Claim | Meaning | Example | Verified By |
| --- | --- | --- | --- |
| **iss** | Token issuer | https://identity.example.org | Resource server / client per token profile |
| **sub** | Principal represented by the token | user-42 | Application needing to establish principal context |
| **aud** | Intended recipient | https://billing-api.example.org | Resource server receiving the token |
| **client_id** | OAuth application that requested the token in certain profiles | web-portal | Resource server / policy needing client identification |
| **azp** | Authorized party in OpenID Connect, typically the client the token was issued to | web-portal | OIDC client when verifying ID tokens |
| **scope** | Scope of granted permissions | invoice:read | Resource server when making authorization decisions |

Claims such as **client_id**, **azp**, and **scope** depend on the token profile/protocol. Do not assume every JWT contains them or that every issuer uses the same convention.

## 3. Why Must You Trust the Issuer Before Trusting Claims?

JWT payloads are generally readable without a key. An attacker can craft a JSON object containing **iss**, **sub**, **aud**, **role**, and other claims and Base64url-encode it into a JWT-like string. Having JWT syntax does not prove the content was issued by a trusted party.

For JWS, a valid signature indicates the signed data was not altered after signing and can be attributed to the issuer when the verification key is properly bound to the issuer. Therefore, the system must establish an **issuer and key trust chain** before using claims.

### 3.1. Conceptual Trust Chain

~~~mermaid
flowchart TD
    A["Configure allowed issuers"] --> B["Metadata/discovery from trusted source"]
    B --> C["JWKS bound to issuer"]
    C --> D["Select matching public key"]
    E["Received JWT"] --> F["Read untrusted header to select candidate"]
    D --> G["Verify signature with allowed algorithm"]
    F --> G
    G --> H{"Signature valid?"}
    H -- "No" --> X["Reject"]
    H -- "Yes" --> I["Validate iss, aud, expiration, and token type"]
    I --> J{"Claims valid?"}
    J -- "No" --> X
    J -- "Yes" --> K["Establish principal context and evaluate permissions"]
~~~

Metadata and JWKS are trustworthy only when fetched from a source bound to an issuer the system is configured to accept. A token embedding a key URL does not turn that URL into a trusted source.

### 3.2. Configuring Trusted Issuers

A resource server should maintain an allowed set of issuers per environment and use case:

~~~yaml
allowed_issuers:
  - https://identity.example.org
  - https://partner-id.example.net
~~~

This is an illustrative configuration example. In multi-tenant systems, issuer lists may be managed per tenant or data region, yet adding an issuer must go through governance and source verification.

Principles:

1. Trust only issuers configured/registered through a controlled process.
2. Use the exact issuer identifier per metadata or established contract.
3. Retrieve verification keys from the JWKS URI bound to that issuer via trusted metadata or static configuration.
4. Verify TLS and metadata/JWKS distribution sources; handle caching and planned key rotation.
5. Never allow a token to arbitrarily select a new issuer, new host, or arbitrary key-loading URL.

If the system serves multiple organizations, never take an arbitrary **iss** from a request and fetch a discovery document from the Internet. Doing so can introduce SSRF, inject attacker keys into verification, or cause the system to trust unexpected issuers. Look up issuers in an internal registry/allowlist or use an authenticated tenant to select configuration.

### 3.3. OIDC Discovery and JWKS

OpenID Connect Discovery lets clients retrieve OpenID Provider metadata from a known issuer. Metadata can publish **issuer**, **authorization_endpoint**, **token_endpoint**, **userinfo_endpoint**, **jwks_uri**, and supported capabilities.

The JWKS URI returns the key set as a JSON Web Key Set. Clients or resource servers use the appropriate public keys to verify token signatures.

Setup flow:

1. The application knows the permitted issuer in advance, e.g., **https://identity.example.org**.
2. Fetch discovery metadata from the address determined by protocol rules and verify the issuer in metadata matches the expected issuer exactly.
3. Read **jwks_uri** from trusted metadata and fetch the JWKS over a secure connection.
4. Cache the JWKS per HTTP/cache policy and handle unknown **kid** values via controlled refresh.
5. When verifying tokens, select keys only from the JWKS bound to that issuer.

Do not treat Discovery as a way to "discover any user-supplied issuer and immediately trust it". Discovery bootstraps metadata for an issuer the application has already decided to trust.

### 3.4. kid Is a Key Selection Hint, Not Proof of Trust

A JWS header may contain:

~~~json
{
  "alg": "RS256",
  "kid": "signing-key-2026-01",
  "typ": "JWT"
}
~~~

**kid** (*Key ID*) helps select a key from an already-trusted JWKS. It does not prove the key belongs to the issuer, does not authenticate the signature on its own, and does not authorize fetching keys from an arbitrary URL.

When **kid** is not found:

- You may refresh the JWKS from the configured issuer source, subject to rate limits and timeouts.
- If a valid key still cannot be found, reject the token.
- Do not attempt to fetch keys from URLs supplied by an unverified token.
- Do not skip signature verification simply because the JWKS is temporarily unreachable.

Headers such as **jku** or **x5u** can hold references to key/certificate resources in some JOSE forms. Never automatically follow these URLs from untrusted tokens. If supported by the system, sources and usage must be constrained by configured trust policy.

## 4. Audience Protects APIs From Misplaced Tokens

Audience forms the boundary between tokens and resource servers. The same issuer can issue multiple token types for multiple APIs. Trusting an issuer does not mean every token from that issuer is accepted by every API.

### 4.1. One Issuer, Multiple Audiences

For example, an authorization server issues tokens for:

- Billing API: **https://billing-api.example.org**
- Payment API: **https://payment-api.example.org**
- Reporting API: **https://reporting-api.example.org**

A token intended for the Billing API:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "https://billing-api.example.org",
  "scope": "invoice:read",
  "exp": 2000000000
}
~~~

If this token is sent to the Payment API, the Payment API must reject it due to audience mismatch, even when:

- Signature verification succeeds.
- The issuer is in the allowlist.
- The token is unexpired.
- **sub** is a valid user.

Each condition protects a distinct dimension. Accepting the issuer does not replace checking the audience; having the right audience does not replace checking scope or resource permissions.

### 4.2. Audience and Scope Work Together

Suppose a token has:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "https://billing-api.example.org",
  "scope": "invoice:read",
  "exp": 2000000000
}
~~~

The token can be accepted at the Billing API, yet only carries invoice-reading scope. The following cases must still be rejected:

- Calling the Payment API: wrong audience.
- Calling the Billing API to edit an invoice: missing **invoice:write** scope.
- Reading an invoice belonging to another tenant: insufficient resource permissions, even with read scope.
- Using the token after **exp**: expired.

Audience defines **where the token is used**; scope and resource policies define **what actions are allowed**.

### 4.3. Should One Token Have Multiple Audiences?

JWT allows **aud** to be an array, and some systems have valid reasons to issue tokens for multiple resource servers. However, multiple audiences increase the number of places accepting the same credential. If one API is compromised or the token leaks, the blast radius can be wider.

Prefer issuing tokens for a single resource server or a group of recipients sharing the same trust boundary and purpose. Use multiple audiences only when:

- The token contract explicitly defines all recipients.
- Every resource server verifies its own presence in the audience.
- Shared permissions and data are intentional.
- The impact of a single recipient compromise has been evaluated.

Do not use wildcard audiences or generic values like **all-services** to bypass inter-service authorization design.

## 5. Distinguishing ID Token and Access Token by Audience

In OpenID Connect, an ID token is meant for the client to convey authentication event details. An access token is a credential to access a resource server. Both tokens can be issued by the same issuer and contain the same **sub**, yet have different audiences and purposes.

| Criterion | ID Token | Access Token |
| --- | --- | --- |
| Intended recipient | OIDC client with matching **client_id** | Designated resource server/API |
| Purpose | Confirm authentication details and subject for the client | Access APIs per granted permissions |
| Audience | Typically the application's **client_id** | Resource server or recipient identifier per profile |
| Primary checks | Issuer, audience, signature, expiration, nonce, and other OIDC requirements | Issuer, audience, signature/introspection, expiration, token type, scope, and permissions |
| Used to call APIs? | Do not use in place of an access token | Yes, at APIs matching the audience |

### 5.1. azp in ID Tokens

In OpenID Connect, **azp** (*authorized party*) identifies the party on whose behalf the ID token was issued in certain scenarios. When an ID token has multiple audience values, the client must apply OIDC rules regarding **azp**; if **azp** is present, the client must verify it matches its own **client_id**.

**azp** is neither a replacement for **aud** nor an API authorization claim. Do not use an ID token's **azp** as a way to verify an access token's audience unless explicitly specified by a concrete token profile.

### 5.2. Token Substitution Example

Suppose a frontend receives an ID token:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "web-client-123",
  "exp": 2000000000
}
~~~

The frontend sends this ID token to the Billing API. If the Billing API checks only signature and **sub**, it might mistake the ID token for an access token. Proper handling is for the Billing API to accept only access tokens per its configured profile, with an audience targeting the Billing API and appropriate permission claims.

This is why resource servers must explicitly distinguish **token types**, rather than merely accepting any token signed by a familiar issuer.

## 6. Identity Sources in Multi-Tenant and Multi-Issuer Systems

A SaaS system may support multiple organizations logging in via different IdPs. Each tenant may have its own issuer, policies, key set, and subject format.

### 6.1. Do Not Identify Users by sub Alone

Example:

| Issuer | Subject | System Identity |
| --- | --- | --- |
| https://idp-a.example.org | employee-17 | Employee of organization A |
| https://idp-b.example.net | employee-17 | Employee of organization B |

Both **sub** values are identical, yet belong to two different issuers. If an application stores only **sub=employee-17**, it could mislink accounts or grant cross-tenant access.

Principals should be identified by the issuer/subject pair or a verified internal mapping:

~~~text
external_identity = (issuer, subject)
internal_account = lookup_verified_mapping(external_identity)
~~~

Never automatically link accounts solely because email, display name, or **sub** collides. If account linking is needed, require a process verifying control over both identities and anti-account-takeover policies.

### 6.2. Selecting an Issuer Safely by Tenant

Some systems select an issuer based on tenant or login domain. Ensure that:

- The tenant is identified from a trusted source and the user is permitted in that tenant.
- The issuer comes from a governed tenant registry, not an arbitrary URL sent by the client.
- After selecting the issuer, the token's **iss** must match the selected issuer exactly.
- Verification keys, audience, algorithms, and token types are configured separately or inherited per explicit policy.
- One tenant cannot use another tenant's token merely because both issuers belong to the same platform.

### 6.3. Subject Can Be a User or a Workload

In OAuth Client Credentials, a token can represent a client/workload. A service calling another API does not necessarily have an end user. Receiving APIs must interpret **sub**, **client_id**, actor/delegation, and scope according to the token profile.

Never assume every **sub** is a user ID in the database. If an API needs to know which workload made the request and on whose behalf, use well-defined claims/extensions, validate the issuer, and ensure the issuer is authorized to make those assertions.

## 7. Issuer and Audience Verification Flow at the Resource Server

A JWT verification pipeline can be organized into the following steps:

1. **Determine the token type accepted by the endpoint.** For example, the endpoint requires an OAuth access token per RFC 9068 or a defined internal profile.
2. **Select the trusted issuer configuration.** Based on route, authenticated tenant, or registry; never trust arbitrary issuer URLs from the token.
3. **Parse the header in untrusted mode.** Use only needed metadata like **kid** to locate a candidate key in the JWKS bound to the issuer.
4. **Verify the signature/MAC.** Accept only allowlisted algorithms and keys of the right type/usage; if verification fails, reject.
5. **Verify iss.** The value must exactly match an accepted issuer.
6. **Verify aud.** The token must be intended for the current resource server per contract.
7. **Verify timestamps and token type.** Validate **exp**, **nbf** if present, token age limits per policy, and appropriate **typ**/profile.
8. **Validate claims and privileges.** Scope, client, subject, tenant, actor, and required attributes must be valid.
9. **Evaluate resource permissions.** Check action, ownership, data state, and context.
10. **Establish security context.** Pass subject/claims to business logic only after mandatory verification steps complete.

### 7.1. Language-Neutral Pseudocode

~~~text
function accept_access_token(token, request, trusted_config):
    issuer_config = select_config_from_trusted_context(request, trusted_config)
    if issuer_config is missing:
        reject

    untrusted_header = parse_header_without_trusting_it(token)
    candidate_key = issuer_config.jwks.find(untrusted_header.kid)
    if candidate_key is missing:
        refresh_trusted_jwks_with_limits()
        candidate_key = issuer_config.jwks.find(untrusted_header.kid)

    if candidate_key is missing:
        reject
    if untrusted_header.alg not in issuer_config.allowed_algorithms:
        reject
    if not verify_signature(token, candidate_key):
        reject

    claims = read_verified_claims(token)
    if claims.iss != issuer_config.issuer:
        reject
    if request.resource_id not in claims.aud:
        reject
    if token_type_or_profile_is_wrong(token, claims):
        reject
    if token_is_expired_or_not_yet_valid(claims):
        reject
    if not claims_allow_requested_action(claims, request):
        reject
    if not resource_policy_allows(claims.sub, request.resource):
        reject

    accept_with_verified_security_context(claims)
~~~

This pseudocode illustrates ordering and trust boundaries, not a complete verification library. Production implementations must adhere to the token profile, handle **aud** properly as string/array, check mandatory claims, algorithms, keys, parse errors, timing, and revocation policies.

### 7.2. Notes When Supporting Multiple Issuers

If tokens can originate from multiple issuers:

- Select the issuer via registered configuration, authenticated tenant, or trusted routing mechanisms.
- If reading an unverified **iss** to look up configuration, use it solely as a **lookup hint within an allowlist**, then verify the signature and match **iss** exactly.
- Do not issue discovery requests or JWKS fetches to arbitrary hosts based on untrusted **iss**, **jku**, or **x5u**.
- Do not share JWKS caches across issuers without explicit namespacing/source separation.
- Do not let identical **kid** values across two issuers cause key mix-ups; **kid** is meaningful only within its corresponding issuer's key set.
- Enforce the same explicit token profile for every issuer or distinct per-issuer configurations; never lower verification standards for one issuer for integration convenience.

## 8. Attack Types Related to Issuer and Audience

### 8.1. Issuer Confusion

An API accepts tokens from multiple issuers yet verifies signatures against a shared key pool or skips checking **iss**. An attacker can supply a token issued by another issuer—valid in another system—to the API.

**Prevention:** bind keys to specific issuers, verify **iss** strictly, isolate configurations and caches per issuer, and never trust a key solely based on **kid**.

### 8.2. Audience Confusion / Token Substitution

An access token intended for API A is sent to API B. If B checks only issuer and signature, B might accept a token never meant for it.

**Prevention:** each resource server verifies that **aud** contains itself; use narrow audiences and purpose-specific tokens.

### 8.3. ID Token Used as an Access Token

An ID token is validly signed by the IdP yet intended for the client, not an API. The resource server ignores token type and required **typ**/claims and accepts it upon seeing a valid signature.

**Prevention:** distinguish tokens by profile and explicit rules; ID tokens must be verified by clients per OIDC, while access tokens must be verified by resource servers per the access token profile.

### 8.4. Confused Deputy

A broadly privileged service receives a valid token yet fails to verify audience or the proper subject/actor context. The service is tricked into using its own privileges to access resources the caller is not allowed to reach.

**Prevention:** bind tokens to audience, scope, and client/actor; validate delegation; never turn caller assertions into service privileges.

### 8.5. Arbitrary Issuer Discovery and SSRF

An API reads **iss** from an unverified JWT and calls **/.well-known/openid-configuration** or JWKS at that host. An attacker sets the issuer to a server they control or an internal address, causing the API to load arbitrary keys or triggering SSRF.

**Prevention:** maintain an allowlisted issuer registry, block inappropriate hosts/private IPs, perform no arbitrary token-driven network fetches, cache metadata per configuration, and verify issuer inside metadata.

### 8.6. Key Confusion and Inappropriate Algorithms

An API selects keys/algorithms from untrusted headers without constraining key types and allowlists. For instance, the system mistakes an RSA public key for an HMAC secret or allows insecure algorithms.

**Prevention:** allowlist algorithms, validate key types and usages (**use**, **key_ops**, **alg** where present), separate JWS/JWE configurations, and follow RFC 8725.

## 9. Real-World Scenarios

### Scenario A — Token Has Right Issuer, Wrong Audience

The Identity Provider signs a token for the Reporting API. A user sends that token to the Billing API. The Billing API verifies the signature successfully and recognizes a familiar issuer, yet must reject it because **aud** does not include the Billing API.

**Lesson:** a trusted issuer does not mean every token from that issuer is meant for every API.

### Scenario B — Two Tenants Share the Same Subject

Tenant A and Tenant B both have **sub = "admin"**. The application uses **sub** alone as the account key and could misassociate the two users.

**Lesson:** external identities must be scoped to the issuer, typically via (**iss**, **sub**) and verified tenant mappings.

### Scenario C — Trusting jku Sent by the Token

A forged token points **jku** to an attacker-hosted JWKS and signs the token with the attacker's private key. The API fetches that JWKS and verifies the signature successfully.

**Lesson:** a signature is meaningful only when the verification key comes from a trusted source; never let a token decide the key source.

### Scenario D — ID Token Sent to an API

A frontend sends an ID token with **aud = web-client-123** to the Payment API. The Payment API checks only **iss** and signature, then accepts it.

**Lesson:** APIs require access tokens intended for themselves; checking issuer and signature is not enough.

### Scenario E — One Issuer Serving Multiple Clients

An issuer mints an ID token with multiple audiences. The client ignores OIDC rules on **azp**, allowing a token issued for another authorized party to be misused.

**Lesson:** clients must verify ID tokens per full OpenID Connect Core rules, including **aud**, **azp** when applicable, **nonce**, and other checks.

### Scenario F — Client-Selected Issuer per Tenant

An application accepts an **issuer_url** query parameter and fetches metadata/JWKS from that address. An attacker supplies a URL pointing to an internal server, causing SSRF.

**Lesson:** issuers must be governed and chosen from a trusted registry; client input is untrusted data requiring validation.

## 10. Design and Verification Checklist

### Establishing Trust Sources

- [ ] Maintain an allowlist of permitted issuers and an issuer registration/removal process.
- [ ] Select issuers from trusted config/tenant mappings, never from arbitrary URLs in tokens.
- [ ] Fetch discovery metadata and JWKS from sources bound to verified issuers.
- [ ] Manage TLS, caching, timeouts, and key rotation.
- [ ] Use **kid** only to select keys within a trusted key set; never trust key-loading URLs from unverified headers.

### Verifying JWTs

- [ ] Accept only the token type/profile required by the endpoint.
- [ ] Verify signatures/MACs with allowlisted algorithms and keys matching the issuer.
- [ ] Match **iss** strictly according to contract.
- [ ] Verify **aud** contains the current resource server.
- [ ] Validate **exp**, **nbf**, and time limits per policy.
- [ ] Validate mandatory claims, **typ**, and rules distinguishing ID/access tokens.
- [ ] Use **sub**, **scope**, **client_id**, and **azp** only after the token is verified per the right profile.

### Authorization and Multi-Tenancy

- [ ] Distinguish audience from scope/permission.
- [ ] Enforce authorization on specific actions and resources.
- [ ] Bind subjects to issuers; never use standalone **sub** as a global identifier.
- [ ] Select issuers per tenant from a trusted registry.
- [ ] Explicitly distinguish whether a token represents a user or a workload/client.
- [ ] Have delegation/actor policies when services call on behalf of users.

## 11. Self-Check

| Question | Answer |
| --- | --- |
| Which question does **iss** answer? | **Who issued the token?** |
| Is **sub** always a globally unique user ID? | **No.** Subject is defined within an issuer context; bind it with **iss**. |
| Is **aud** the same as **scope**? | **No.** **aud** identifies the recipient; scope defines the range of permissions. |
| Must an API accept a token if its signature is valid and the issuer is right? | **No.** Audience, expiration, token type, claims, and permissions must also be verified. |
| Does **kid** prove a key belongs to the issuer? | **No.** It only helps select a key within an already-trusted key source. |
| Should an API fetch JWKS from an arbitrary URL inside a JWT? | **No.** Key sources must be bound to trusted issuers; prevent SSRF and key substitution. |
| Can an ID token replace an access token when calling an API? | **No.** The two token types have different audiences and purposes. |
| Can two issuers issue the same **sub**? | **Yes.** Therefore identify using (**iss**, **sub**) or verified mappings. |
| Does a token with the right **aud** mean the request can read every resource? | **No.** The API must still check scope, tenant, ownership, and resource policies. |

## 12. Key Takeaways

- **Issuer (iss)** is the token issuer. Accept only configured trusted issuers and perform exact matching.
- **Subject (sub)** is the principal represented by the token. This identifier is scoped to the issuer; do not assume it is a global user ID.
- **Audience (aud)** is the intended recipient. Each resource server must verify the token is meant for itself.
- **Scope/permission** defines granted operations; audience does not replace authorization.
- **Verification keys** must come from a source bound to the issuer. Discovery, JWKS, and **kid** support key distribution/selection yet do not create trust on their own.
- **ID tokens and access tokens** have different purposes and audiences; resource servers must not use ID tokens as access tokens.
- **Multi-issuer/multi-tenant** setups require isolated registries, caches, and identity mappings; prevent issuer confusion, audience confusion, token substitution, and SSRF.

### Standards and References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7515 – JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7517 – JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 8414 – OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8707 – Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 – JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)

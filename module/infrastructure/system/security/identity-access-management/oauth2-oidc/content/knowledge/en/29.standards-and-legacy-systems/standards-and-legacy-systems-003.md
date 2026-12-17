# OAuth 2.1 and Tracking Applicable Standards Status

OAuth 2.1 is an effort to consolidate and update how OAuth 2.0 is used in line with security recommendations standardized after RFC 6749. The goal is to make safer options the default deployment path: Authorization Code with PKCE, exact redirect URI matching, removing deprecated grants, and tightening token controls. OAuth 2.1 does not replace the entire OAuth/OIDC ecosystem with an entirely new protocol; it combines core rules and related updates into a single, easier-to-apply specification.

Document status must be tracked separately from product adoption. An Internet-Draft can be mature and implemented by many vendors while still not being a published RFC. Conversely, a published RFC may be Informational or Experimental, not necessarily a mandatory protocol standard. When evaluating a system, determine which documents the IETF has approved, which are still under discussion, which versions vendors support, and which legacy clients still depend on old behavior.

Within the scope of `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, this lesson helps engineering teams accurately read standards status, update OAuth/OIDC designs, and plan legacy system migrations. The content applies broadly to web, mobile, and service applications and does not depend on Java, Spring, or Spring Security.

## 1. What Is OAuth 2.1?

OAuth 2.0 was originally defined in RFC 6749, and bearer token usage was described in RFC 6750. After widespread OAuth 2.0 adoption, multiple documents added security requirements for native apps, browser-based applications, PKCE, redirect URIs, token binding, and dangerous flows.

OAuth 2.1 brings those updates into one unified framework. The current draft describes OAuth 2.1 as a specification intended to obsolete RFC 6749 and RFC 6750 if approved; it also consolidates content from related documents such as OAuth 2.0 for Native Apps, PKCE, OAuth Security Best Current Practice, and OAuth 2.0 for Browser-Based Applications.

OAuth 2.1 keeps the familiar role model:

- **Resource Owner:** the entity capable of granting access to a resource, typically a user.
- **Client:** the application requesting access.
- **Authorization Server (AS):** authenticates the user, obtains consent, and issues tokens.
- **Resource Server (RS):** the API or service protecting resources and validating access tokens.

OAuth 2.1 is an authorization framework. OpenID Connect (OIDC) remains the authentication layer built on OAuth 2.0, with its own specifications such as OIDC Core and Discovery. Do not call OAuth 2.1 "OIDC 2.1"; a product supporting OAuth 2.1 does not automatically prove it supports all of OIDC.

## 2. OAuth 2.1 Status as of 2026-12-04

When checked on the IETF Datatracker on 2026-12-04, the latest published revision was `draft-ietf-oauth-v2-1-17`, released on 2026-10-31. Datatracker lists the document as an **Active Internet-Draft**, Working Group status as **WG Document**, IESG status as **I-D Exists**, with no RFC number or RFC publication status yet. The OAuth Working Group has a milestone targeting submission to the IESG in 2026-12.

This means OAuth 2.1 is still a document undergoing standardization at the time of this lesson. You should not write "OAuth 2.1 is an RFC" or require systems to claim compliance with an OAuth 2.1 RFC before one is published. Status and timelines can change; always check Datatracker before citing conclusions in compliance records or contracts.

| Attribute | Value as of 2026-12-04 |
| --- | --- |
| Document title | The OAuth 2.1 Authorization Framework |
| Latest revision checked | `draft-ietf-oauth-v2-1-17` |
| Draft date | 2026-10-31 |
| Document type | Active Internet-Draft |
| OAuth WG status | WG Document |
| IESG status | I-D Exists |
| RFC number | None yet |
| WG milestone | Planned submission to IESG in 12-2026 |
| Usage conclusion | Track and test against the draft; do not treat a draft as a published RFC |

Official status sources: [IETF Datatracker – draft-ietf-oauth-v2-1](https://datatracker.ietf.org/doc/draft-ietf-oauth-v2-1/) and [OAuth Working Group documents](https://datatracker.ietf.org/wg/oauth/documents/). If the status on Datatracker changes, the latest status there supersedes older snapshots or training material.

## 3. Key Changes in OAuth 2.1

OAuth 2.1 focuses on removing error-prone options and making established security requirements part of the default flow.

| Topic | OAuth 2.1 direction | System implications |
| --- | --- | --- |
| Authorization Code | Use PKCE; AS must enforce PKCE per the draft's rules. | Reduces the risk of authorization codes being stolen or injected into another transaction. |
| PKCE method | Only use methods that do not expose the verifier; currently `S256`. | Do not use `plain` in OAuth 2.1-aligned deployments. |
| Redirect URI | Exact match against registered URIs. | Do not rely on wildcards or broad pattern matching. |
| Implicit Grant | Removed from the specification. | Do not issue access tokens directly in authorization responses via `response_type=token`. |
| Resource Owner Password Credentials Grant | Removed from the specification. | Clients must not collect user passwords to exchange directly for tokens. |
| Bearer token in URL | No longer used via query string. | Transmit tokens in the `Authorization` header per RFC 6750 and security updates. |
| Refresh tokens for public clients | Must be sender-constrained or one-time-use per the corresponding requirements. | Requires DPoP/mTLS or proper refresh token rotation/reuse detection. |
| `redirect_uri` in token request | The OAuth 2.1 draft omits the `redirect_uri` parameter in code exchange. | Compatibility must be checked with legacy OAuth 2.0 ASes and clients. |
| Client credentials | AS must support client credentials in the request body per the draft. | Check how clients authenticate and verify implementation compatibility. |

The items above describe the checked draft, not a claim that every vendor has implemented them simultaneously. Several requirements already stand in separate RFCs or BCPs, such as PKCE in RFC 7636 and OAuth Security BCP in RFC 9700.

## 4. Authorization Code Flow with PKCE as the Primary Path

For web, mobile, and native apps, Authorization Code Flow combined with PKCE is the default target architecture. The client generates a random `code_verifier` and sends `code_challenge` to the authorization endpoint. Upon receiving the authorization code, the client sends the code and verifier to the token endpoint. The AS verifies that the verifier matches the stored challenge before issuing tokens.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>C: Generate code_verifier and S256 code_challenge
    C->>AS: Authorization request + redirect_uri + code_challenge
    AS->>U: Authenticate and request consent per policy
    U->>AS: Approve
    AS-->>C: Redirect with authorization code and state
    C->>C: Verify state
    C->>AS: Token request + code + code_verifier
    AS->>AS: Validate code, client, redirect URI, and PKCE
    AS-->>C: Access token (and refresh token if granted)
    C->>RS: API request with access token
    RS->>RS: Verify token, audience, and permissions
```

Principles to apply:

- Generate `code_verifier` with a cryptographic random generator and keep it confidential throughout the transaction.
- Use `S256`; do not use `plain` under OAuth 2.1 guidance.
- Each transaction has its own `state`, verified upon callback.
- For OIDC, use `nonce` and verify it in the ID Token.
- Redirect URIs must be registered and exact-matched.
- Authorization codes are short-lived, single-use, and bound to the client/redirect URI per AS rules.
- Never place access tokens in URLs or logs.

PKCE does not turn a public client into a confidential client. A native app or SPA cannot treat a static `client_secret` packaged in a binary or JavaScript bundle as trustworthy authentication proof.

## 5. Legacy Grants Removed from OAuth 2.1

### Implicit Grant

The Implicit Grant previously returned access tokens directly in the authorization response via the user-agent. This exposed tokens in the front-channel environment where leakage or injection risks are high and token binding to the client is difficult. OAuth 2.1 removes `response_type=token`; applications should migrate to Authorization Code + PKCE.

### Resource Owner Password Credentials Grant

The Password Grant required clients to collect the user's username and password and send them to the AS. This allowed clients to see passwords, forced users to trust clients with login credentials, and broke the authentication boundary at the OP. OAuth 2.1 does not define this grant; systems should not continue using it for new applications.

### Alternatives for legacy systems

Do not replace the Password Grant by building a custom endpoint that accepts passwords and calls the token endpoint behind the scenes. For interactive users, use Authorization Code + PKCE via an appropriate user-agent. For interface-constrained devices, consider the Device Authorization Grant per RFC 8628 if supported by the AS. For service-to-service tasks without a user, use Client Credentials or appropriate workload identity.

## 6. Redirect URIs Must Exact-Match

The redirect URI is where the AS sends the authorization response. If the AS accepts overly broad patterns, an attacker can exploit a client-controlled URI or an open redirect to capture the authorization code.

Example of a registered URI:

```text
https://app.example.com/oauth/callback
```

The following URIs are not automatically considered equivalent:

```text
https://app.example.com/oauth/callback/
https://app.example.com/oauth/callback?next=/home
https://sub.app.example.com/oauth/callback
http://app.example.com/oauth/callback
```

The AS must compare strictly and reject arbitrary wildcards. Clients should not construct redirect URIs dynamically from the `Host` header, query parameters, or user-supplied input. For legacy systems relying on pattern matching, inventory each actual redirect URI, register them explicitly, and test before enabling enforcement.

## 7. Tokens and Refresh Tokens Need Scope Restrictions

OAuth 2.1 continues to emphasize limiting token scope and usage:

- Access tokens have TTLs aligned with risk.
- Scopes include only the permissions the client needs for the task.
- Audience/resource limits tokens to the intended API.
- Resource servers validate issuer, audience, expiration, and business permissions.
- Refresh tokens are protected separately and never sent to business APIs.
- Public clients require sender-constrained refresh tokens or one-time-use/rotation mechanisms as specified.

For browser-based applications, refresh tokens carry high risk if stolen because an attacker can use them to mint new access tokens. The current draft adds lifetime/idle expiration requirements for refresh tokens issued to browser-based clients. When designing a BFF or token-mediating backend, also consult RFC 10017 and the browser application threat model.

## 8. OAuth 2.1 Is Not the Entire OAuth/OIDC Standards Suite

OAuth 2.1 consolidates core rules but does not replace every extension or related specification. Production systems still need to choose the right documents by capability.

| Topic | Foundational document | When to consult |
| --- | --- | --- |
| OAuth 2.0 framework | RFC 6749 | Widely deployed core roles, endpoints, grants, and protocol. |
| Bearer token usage | RFC 6750 | Sending bearer tokens and handling resource request errors. |
| PKCE | RFC 7636 | Generating challenge/verifier and protecting authorization codes. |
| Native applications | RFC 8252 (BCP 212) | Redirect URIs, external user-agents, and native apps. |
| OAuth Security BCP | RFC 9700 (BCP 240) | Current security recommendations for OAuth 2.0. |
| Authorization Server Metadata | RFC 8414 | AS discovery metadata and endpoints. |
| Issuer identification | RFC 9207 | Preventing authorization server mix-up. |
| Token revocation | RFC 7009 | Revoking access/refresh tokens per AS support. |
| Token introspection | RFC 7662 | Checking opaque token status or centralized token state. |
| Device Authorization Grant | RFC 8628 | Devices/CLIs with browser or input constraints. |
| mTLS-bound tokens | RFC 8705 | Certificate-based client auth and access token binding. |
| Resource indicators | RFC 8707 | Specifying the target resource/audience for a token. |
| JWT access token profile | RFC 9068 | Standardizing JWT access token structure. |
| Pushed Authorization Requests | RFC 9126 | Pushing authorization requests over the back channel. |
| Rich Authorization Requests | RFC 9396 | Expressing permissions more granularly than simple string scopes. |
| DPoP | RFC 9449 | Sender-constrained tokens via proof-of-possession. |
| Browser-based applications | RFC 10017 (BCP 212) | BFF, token-mediating backend, and SPA/browser threat model. |
| OpenID Connect Core | OIDC Core 1.0 | ID Token, UserInfo, `nonce`, and user authentication. |
| OpenID Connect Discovery | OIDC Discovery 1.0 | OP metadata and OIDC endpoints. |

Not every RFC in the table is mandatory for every deployment. Choose documents according to your architecture and requirements; clearly distinguish core protocol, extensions, profiles, and best practices.

## 9. Distinguishing Internet-Draft, RFC, Standards Track, and BCP

An IETF document can pass through multiple states. Its title or version number alone is not enough to conclude it has become a standard.

| Status/category | Meaning | How to use in design |
| --- | --- | --- |
| Individual Internet-Draft | Proposal submitted by individual authors or a group. | Track for research; do not claim product compliance with a standard. |
| WG Document | Adopted by a Working Group as part of its work items. | Can inform future direction; content may still change. |
| Working Group Last Call | Stage where the group solicits final feedback before advancing. | Read open issues/reviews and check changes before updating implementations. |
| IESG review/approval | Document goes through IESG review process. | Track status, reviews, and open conditions; does not yet mean an RFC is published. |
| RFC – Proposed Standard | Standards Track RFC at the Proposed Standard level. | Official standard status; many specifications remain at this level. |
| RFC – Internet Standard | Higher Internet standard level after meeting maturity/interoperability requirements. | Indicates broad deployment and interoperability. |
| RFC – Best Current Practice (BCP) | Document recording best practices or processes adopted by the IETF community. | Important for design and operations even though not every BCP is a protocol standard. |
| RFC – Informational | Publishes information without necessarily representing community consensus or recommendation. | Read for context; do not treat automatically as a normative requirement. |
| RFC – Experimental | Document for research/experimentation. | Assess experimental scope and risk before production use. |

An Internet-Draft is a working document that can be revised, replaced, or expire. An RFC is a publication in the RFC series, so you must inspect each RFC's status to understand its nature. An RFC can also be updated, obsoleted, or moved to Historic; looking up the RFC number alone is insufficient.

Keywords such as `MUST`, `MUST NOT`, `SHOULD`, `SHOULD NOT`, and `MAY` indicate requirement levels in technical specifications per BCP 14 / RFC 2119 and RFC 8174. However, when they appear inside an Internet-Draft, the document itself remains a draft and may change before publication.

## 10. How to Track Standards Status

Use official sources based on the question being asked:

1. **IETF Datatracker:** latest revision, WG/IESG status, revision history, milestones, reviews, and document relationships.
2. **OAuth Working Group documents:** active drafts, drafts awaiting IESG, and newly adopted documents.
3. **RFC Editor:** published RFCs, status, errata, Obsoletes/Updates relationships, and publication status.
4. **IANA registries:** registered values such as grant types, token types, parameters, error codes, and metadata fields.
5. **OpenID Foundation:** OIDC specifications, errata, profiles, and certification programs.
6. **Vendors/IdPs:** product versions, supported profiles, deployment limits, and upgrade schedules.

Do not use blogs, conference slides, or vendor articles as the sole source for standards status. Those sources are useful for practical context, but standards status must be verified against Datatracker/RFC Editor and the primary specifications.

### Periodic tracking workflow

```mermaid
flowchart TD
    A[Select relevant RFC or Internet-Draft] --> B[Check Datatracker and latest revision]
    B --> C{Published as RFC?}
    C -->|No| D[Record draft status, WG/IESG, expiry, and milestone]
    C -->|Yes| E[Check RFC status, BCP/STD, and publication date]
    E --> F[Check Updates, Obsoletes, Errata, and IANA]
    D --> G[Cross-check implementation/vendor support]
    F --> G
    G --> H[Assess impact and create migration/test plan]
    H --> I[Update standards register and review schedule]
```

A new draft revision does not automatically require immediate production changes. First determine whether the change affects active flows, security requirements, client/server compatibility, or vendor contracts.

## 11. Recording a Standard in a Standards Register

A standards register lets operations teams know which documents the system relies on, which versions are referenced, and who owns tracking.

Recommended fields:

| Field | What to record |
| --- | --- |
| Document ID | RFC number or full draft name. |
| Title | Document title. |
| Version | Draft revision or RFC revision referenced. |
| Status | Active I-D, WG Document, IESG review, RFC Proposed Standard, BCP, Informational, etc. |
| Last checked | Date checked on Datatracker/RFC Editor. |
| Normative dependencies | RFCs/BCPs/specs the document depends on. |
| Updates/Obsoletes | Relationships updating or replacing older documents. |
| Product support | Which AS, clients, gateways, and SDKs support it. |
| Current usage | Flow, grant, response mode, or token profile currently in production. |
| Risk/impact | Security risk, compatibility impact, and business impact. |
| Owner | Team responsible for updates and migration decisions. |
| Next review | Date or trigger for re-verification. |

Example entry for OAuth 2.1 as of the date of this lesson:

```yaml
document_id: draft-ietf-oauth-v2-1
version: "-17"
title: The OAuth 2.1 Authorization Framework
status: Active Internet-Draft / WG Document / I-D Exists
last_checked: 2026-12-04
latest_revision_date: 2026-10-31
published_rfc: null
wg_milestone: Submit to IESG, 2026-12
implementation_policy: Track draft; do not claim RFC conformance
owner: Identity and Access Management
next_review: Before production profile changes or next standards review
```

This is an example of status governance, not official IETF machine-readable metadata. Whenever Datatracker changes status, update the entry and record the check date.

## 12. Building a Legacy System Migration Roadmap

A legacy system may support many different client types and grants. Enabling OAuth 2.1 policies for all clients simultaneously can break active logins or automations. Inventory everything before making changes.

### Step 1: Inventory

List clients, client types, redirect URIs, grant types, PKCE usage, client authentication methods, scopes, refresh tokens, token endpoint behavior, and resource servers. Look for signs such as:

- Implicit Grant or `response_type=token`.
- Resource Owner Password Credentials Grant.
- Authorization Code without PKCE.
- PKCE `plain`.
- Redirect URIs using wildcards or pattern matching.
- Bearer tokens in query strings.
- Public client refresh tokens without rotation or sender constraints.
- Clients/servers relying on `redirect_uri` in token requests per legacy behavior.
- Clients embedding shared secrets in SPAs/mobile/native binaries.

### Step 2: Classify risk and dependencies

| Category | Examples | Priority action |
| --- | --- | --- |
| High risk | Password Grant, Implicit, token in URL, wildcard redirect. | Plan early deprecation or replacement; monitor closely during transition. |
| Missing code protection | Authorization Code without PKCE or using `plain`. | Upgrade clients and AS to use PKCE `S256`. |
| Weak credentials | Public client with static secret, long-lived refresh tokens without rotation. | Reclassify client, adopt appropriate auth method, and constrain refresh tokens. |
| Protocol compatibility | Legacy clients requiring `redirect_uri` in token request or relying on other response details. | Check profile, configure per client, and test before enforcement. |
| Aligned | Authorization Code + PKCE, exact redirects, constrained tokens. | Maintain regression controls and track standard updates. |

### Step 3: Upgrade by client cohort

1. Pilot with low-risk clients in non-production environments.
2. Update libraries/clients to support PKCE `S256` and exact redirect URIs.
3. Register specific redirect URIs; remove unused endpoints.
4. Configure AS enforcement per client registration if supported by the platform.
5. Move public client refresh tokens to rotation/reuse detection or sender constraints.
6. Disable Implicit/Password Grants after clients migrate and telemetry confirms zero remaining traffic.
7. Narrow or disable compatibility mode according to an approved timeline.
8. Test controlled rollback; never re-enable dangerous grants merely to work around operational errors.

### Step 4: Manage coexistence

The AS can support legacy OAuth 2.0 clients and OAuth 2.1-aligned clients during the transition period. The draft notes that which rules apply to a client is determined by AS configuration and does not define a generic version negotiation mechanism between client and AS.

Therefore, do not rely on a custom `"version=2.1"` parameter in requests. Manage profiles per client registration, environment, and AS configuration. Every client needs an owner, migration date, and criteria for ending compatibility mode.

## 13. Compatibility Testing Before Enforcement

Testing should cover happy paths, failure paths, and compatibility behaviors:

| Scenario | Expected outcome |
| --- | --- |
| Authorization Code with PKCE `S256` | Code exchange succeeds when verifier matches. |
| Missing PKCE for PKCE-required client | AS rejects authorization/token flow per policy. |
| Wrong PKCE verifier | AS rejects code exchange. |
| Redirect URI differing only by `/` or scheme | Must not match if not identical to the registered URI. |
| Implicit Grant | New clients do not use it; AS does not issue access tokens via `response_type=token` under OAuth 2.1 profile. |
| Password Grant | New clients do not use it; AS rejects per policy. |
| Bearer token in query | API discourages/rejects per deployment policy. |
| Replayed public client refresh token | AS detects reuse or rejects via rotation/sender constraint. |
| Legacy client sending `redirect_uri` in token request | Behavior verified against the configured compatibility profile. |
| Native app | Authorization request opens external user-agent and uses appropriate redirect. |
| Browser-based app | BFF/token-mediating/browser pattern evaluated against RFC 10017. |
| Multiple issuers | Client binds transaction to issuer and prevents mix-up. |

Testing must not rely solely on HTTP status codes. Inspect audit logs, token claims, granted scopes, actual redirects, refresh behavior, and token rejection at resource servers.

## 14. Distinguishing Standard Status from Product Status

A published standard does not mean every product fully implements it. Conversely, a product may support a draft before it becomes an RFC. The standards register should track both statuses separately:

- **Specification status:** what stage the IETF/RFC is in.
- **Implementation status:** which parts the AS, client, gateway, SDK, and resource server actually support.

Examples:

| Situation | Interpretation |
| --- | --- |
| Active draft, vendor provides experimental support | Suitable for pilot evaluation; do not claim RFC compliance. |
| Published RFC, product lacks support | Standard exists for implementation, but requires an upgrade plan or compatibility workaround. |
| Published RFC with partial product support | Document exact supported profiles/features; do not label broadly as "OAuth compliant." |
| New BCP updates security recommendations | Re-evaluate configurations and threat models even if the core framework has not changed. |
| RFC obsoleted or has errata | Identify what was replaced, fixed, and how it affects the implementation. |

Avoid vague labels like "OAuth 2.1 ready" without a concrete list of features and revisions. A compatibility statement should specify supported grants, PKCE method, redirect policy, client authentication, token profile, revocation/introspection, and extensions.

## 15. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| OAuth 2.1 is already an RFC because the draft number is high. | Draft revision numbers are not RFC numbers; check Datatracker status. |
| OAuth 2.1 is a brand-new protocol. | It consolidates and updates the OAuth 2.0 framework and related BCPs/RFCs. |
| OAuth 2.1 replaces OIDC. | OIDC Core/Discovery remain separate specifications for the authentication layer. |
| Every RFC is an Internet Standard. | An RFC can be Proposed Standard, BCP, Informational, Experimental, or another status. |
| Having PKCE removes the need to check redirect URIs. | PKCE and redirect URI checks protect different boundaries; both are required. |
| Public clients can keep secrets if the binary is obfuscated. | Secrets embedded in public clients are not reliable authentication proof. |
| Updating the AS alone is enough. | Clients, redirect URIs, refresh tokens, APIs, and operational procedures must also be compatible. |
| The latest draft must always be deployed to production immediately. | Track status, evaluate changes, verify vendor support, and test first. |

## 16. Checklist for Tracking and Applying Standards

- [ ] Identify the RFCs, BCPs, OIDC specifications, and Internet-Drafts relevant to each capability.
- [ ] Check the latest version on IETF Datatracker; record the check date.
- [ ] Distinguish Active Internet-Draft, WG Document, IESG review, and published RFC.
- [ ] Check RFC status, BCP/STD labels, Updates, Obsoletes, and Errata.
- [ ] Check IANA registries when using extended grant types, token types, parameters, or error codes.
- [ ] Do not claim conformance to a draft as if it were a published RFC.
- [ ] Document the exact OAuth/OIDC features that the AS, clients, and resource servers actually support.
- [ ] Prefer Authorization Code + PKCE `S256` and exact redirect URI matching.
- [ ] Remove Implicit Grant and Resource Owner Password Credentials Grant from new applications.
- [ ] Do not transmit bearer tokens in URLs; protect tokens and refresh tokens per the threat model.
- [ ] Verify refresh token rotation or sender constraints for public clients.
- [ ] Inventory legacy clients before enforcement and migrate by cohort.
- [ ] Maintain compatibility mode per client registration with a clear sunset date.
- [ ] Test authorization flow, refresh, redirects, revocation, and resource-server validation after every upgrade.
- [ ] Assign an owner and periodic review schedule for the standards register.

OAuth 2.1 helps standardize safer OAuth deployments by bringing PKCE, exact redirect URIs, and the removal of risky grants into a unified framework. To apply it properly, teams must track IETF status rather than relying on version labels, distinguish drafts from published RFCs/BCPs, inventory legacy behavior, and upgrade client cohorts in a controlled manner. As of 2026-12-04, `draft-ietf-oauth-v2-1-17` remains an Active Internet-Draft; re-check Datatracker before making any decisions based on standards status.

## Official References

- [The OAuth 2.1 Authorization Framework – IETF Datatracker](https://datatracker.ietf.org/doc/draft-ietf-oauth-v2-1/)
- [OAuth Working Group – Documents and status](https://datatracker.ietf.org/wg/oauth/documents/)
- [IETF Guide to the Standards Process](https://www.ietf.org/process/process/)
- [IETF RFC status categories](https://www.ietf.org/process/rfcs/)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 7636 – Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 8252 – OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 10017 – OAuth 2.0 for Browser-Based Applications](https://www.rfc-editor.org/rfc/rfc10017)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)

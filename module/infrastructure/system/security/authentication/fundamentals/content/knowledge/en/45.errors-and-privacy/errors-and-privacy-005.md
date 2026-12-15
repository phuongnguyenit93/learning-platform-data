# Sensitive claims — Protecting sensitive data in authentication and federated identity claims

> **Chapter:** Error and privacy  
> **Topic:** Sensitive claims  
> **Scope:** Security Authentication Fundamentals — identifying and managing sensitive claims in tokens, assertions, and identity APIs; minimizing issued data, restricting audience/purpose, protecting confidentiality, controlling access, storage, logging, and data lifecycles.

## Learning objectives

After this lesson, you will be able to:

1. Explain what a claim is and distinguish claims about identity, attributes, context, permissions, and authentication state.
2. Classify data by sensitivity level and processing purpose.
3. Explain why standard signed JWT payloads remain readable.
4. Distinguish ID tokens, access tokens, UserInfo responses, and SAML assertions by purpose, audience, and data.
5. Apply data minimization, purpose limitation, and least disclosure when issuing claims.
6. Design appropriate scopes, audiences, pairwise subjects, and claim release policies.
7. Choose among signed JWTs, encrypted JWTs, and opaque tokens based on integrity and confidentiality requirements.
8. Prevent sensitive claims from leaking via browsers, mobile storage, logs, traces, caches, and support tooling.
9. Manage claim freshness, revocation, retention, and data access controls.
10. Build a threat model, test suite, and checklist for protecting sensitive claims.

## 1. What is a claim in an authentication system?

A **claim** is an assertion or attribute that an authoritative party provides about a subject or an authentication context. In identity systems, claims are typically represented as name-value pairs embedded in tokens, assertions, or responses.

Examples:

- Subject identifier: identifier for a user or workload;
- Email address and email verification status;
- Display name, locale, or timezone;
- Tenant, organization, or department;
- Authentication time and authentication method;
- Assurance level or MFA status;
- Role, group, or permission;
- Date of birth, street address, or phone number;
- Financial attributes, health records, or HR data.

Claims may originate from an account database, identity provider, HR system, customer profile, device registry, or policy engine. A claim's presence inside a token does not by itself prove the data is fresh, fit for purpose, or authorized for sharing with every recipient.

### Claims are not equivalent to permissions

A claim describes what an issuer asserts. Authorization policy decides what a caller is permitted to do.

For example, the claim `department=finance` does not automatically grant permission to read every financial record. A resource server must evaluate issuer, audience, subject, scope, policy, and context before making an access decision.

### Provenance and trustworthiness

Every claim should have clear provenance:

- Who issued the claim?
- Which system sourced the data?
- How did the issuer verify the attribute?
- When was the claim last updated?
- For what purpose was the claim issued?
- Which recipients are authorized to receive it?

Self-asserted user input must never be promoted into verified claims without an appropriate verification workflow.

## 2. What is a sensitive claim?

A **sensitive claim** is a claim that contains or reveals data requiring protection because exposure, tampering, improper linkage, or out-of-scope use could harm individuals, organizations, or systems.

Sensitivity depends on content, context, linkability to a real person, and the consequences of misuse.

### Examples by data category

| Category | Examples | Risks |
| --- | --- | --- |
| Direct identifiers | Email, phone number, employee ID | Phishing, account enumeration, cross-service activity tracking |
| Official identifiers | Government ID numbers, national IDs | Impersonation, fraud, identity theft |
| Location/contact | Home address, precise location | Tracking, privacy intrusion, physical safety risks |
| Financial | Bank account, income, payment status | Fraud and discrimination |
| Health | Diagnoses, medications, insurance, health biometrics | Invasion of privacy and legal/social harm |
| HR | Salary, performance reviews, disciplinary status | Insider misuse and career harm |
| Security | MFA enrollment, recovery status, credential metadata | Helps attackers bypass account controls |
| Behavioral/context | Device fingerprint, location, sign-in history | Tracking and profiling |
| Organizational | Internal tenant, privileged groups, system structure | Reconnaissance and privilege targeting |

Not every email or name carries the same sensitivity in every system. A public contact email may be less sensitive than a personal email used as a login identifier; a single claim may appear benign yet form a highly sensitive profile when combined with others.

### Combined data sensitivity

Individual claims can become sensitive in combination:

- Email + department + location can identify an employee and their workplace;
- Tenant + role + group can reveal organizational structure;
- Authentication time + device + IP can construct an activity timeline;
- Birth date + postal code can aid identity verification attacks;
- Health condition + employer can expose medical data in a workplace context.

Classification must evaluate combined data, not merely individual fields in isolation.

## 3. Claim classification and handling policies

Before placing claims into a token or response, determine their sensitivity level and intended use.

### Reference classification model

| Level | Characteristics | Handling |
| --- | --- | --- |
| Public | Safe for public disclosure with low risk of harm | Issue only when needed |
| Internal | Intended for internal systems/organization | Restrict audience and logging |
| Confidential | Can identify individuals or reveal business info | Data minimization, access control, retention |
| Restricted | Highly sensitive data or severe impact if exposed | Avoid broad issuance; require explicit purpose, approval, and strong controls |

This is an example internal taxonomy. Organizations must map it to their data classification policies and applicable regulations in their operating jurisdictions.

### Metadata to record per claim

- Name and schema/type;
- Data owner and authoritative source;
- Classification;
- Purpose and appropriate legal or policy basis;
- Allowed issuers and recipients/audiences;
- Verification timestamp and freshness requirements;
- Retention and deletion rules;
- Whether it belongs in a token or only via a dedicated API;
- Whether it may be logged, cached, exported, or used in analytics.

### Do not issue a claim just because it is available

An identity provider may hold extensive user attributes, yet a client should receive only what is needed for the current transaction. Ease of adding a claim to a token is not a justification for issuing it.

## 4. Data minimization and purpose limitation

**Data minimization** means collecting, using, and sharing only the data necessary for a specific purpose. **Purpose limitation** requires using data strictly within defined, authorized purposes.

### Questions before issuing a claim

1. What does the client actually need to know to fulfill the feature?
2. Can a boolean or decision outcome replace raw data?
3. Can a client-specific subject identifier replace an email or employee ID?
4. Is the claim needed on every request or only at one endpoint?
5. Can the data be queried via a protected API instead of embedded in a token?
6. Is the recipient authorized to process this claim for this purpose?
7. How long will the claim persist in tokens, logs, caches, and backups?

### Replacing raw data with minimal outcomes

For example, instead of issuing a full date of birth, a service can provide `age_over_18=true` if the application only needs an age gate. Instead of embedding full department and HR attributes, a policy service can return `can_view_resource=true` for a specific transaction.

Alternatives must also be evaluated: a boolean can still reveal a sensitive attribute, and a decision claim can be replayed or misused across audiences. Minimizing data does not mean the remaining data ceases to be sensitive.

### Do not treat tokens as profile databases

Stuffing full user profiles into every access token increases:

- Header/request sizes;
- The number of places storing personal data;
- Exposure risk via logs and telemetry;
- How long stale data remains in circulation;
- Difficulty updating or revoking claims;
- Blast radius if a token is stolen.

Tokens should carry only the minimal claims needed by the resource server for validation and authorization.

## 5. JWT payloads are not encrypted by default

JWT is a format for representing claims. JWS signs or MACs a token to protect integrity and authenticity; signatures do not conceal payload contents.

A compact signed JWT typically has three segments:

`````````text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
`````````

Header and payload are Base64URL-encoded, not encrypted. Any holder of the token can normally decode and inspect its claims without possessing the signing key.

### Example payload

`````````json
{
  "iss": "https://id.example.com",
  "sub": "user-8391",
  "aud": "orders-api",
  "exp": 1795329900,
  "email": "person@example.com",
  "department": "finance",
  "employee_number": "E-10482"
}
`````````

This payload illustrates readable contents. If an access token traverses multiple services, gateways, traces, or logs, these claims can proliferate across many systems.

### Do not confuse encoding with encryption

- Base64URL: converts data into URL-safe characters; provides no confidentiality;
- JWS: protects integrity and issuer authenticity; does not hide content;
- JWE: encrypts content for designated recipients/keys; protects confidentiality;
- Opaque token: non-self-describing string; resource servers must look up or introspect it.

Even JWE requires protecting headers, key management, recipients, and logs. Encryption does not replace authorization, expiration, audience validation, or data minimization.

## 6. ID tokens, access tokens, and UserInfo

Not all tokens target the same recipient or serve the same purpose.

| Artifact | Recipient | Purpose | Data considerations |
| --- | --- | --- | --- |
| ID token | OIDC client | Proves authentication outcome and subject info to the client | Include only claims the client needs; audience must match client |
| Access token | Resource server/API | Authorizes resource access per scope/audience | Do not use as an arbitrary profile store; minimize claims |
| UserInfo response | OIDC client with valid access token | Returns user claims via a protected endpoint | Request/receive only necessary claims |
| SAML assertion | Service provider | Carries authentication/attribute statements | Signed, time-bounded, audience-restricted; may need encryption |
| Session cookie | Web application | References the application session | Should be an opaque identifier, not stuffed with sensitive profile data |

### Do not use ID tokens as access tokens

ID tokens are issued for OIDC clients and must not be accepted by default as API bearer tokens. Resource servers must validate access tokens against their own profile and audience requirements.

### UserInfo

UserInfo lets clients fetch user claims from an endpoint protected by an access token. Clients must verify that the subject in UserInfo matches the subject in the ID token per OIDC requirements. Avoid requesting broad scopes merely to obtain a single unnecessary claim.

### SAML assertions

SAML XML signatures protect integrity and issuer authenticity; they do not encrypt content. If an assertion contains sensitive attributes, evaluate encrypted assertions, encrypted attributes, strict recipient limits, and XML/log handling.

## 7. Scopes, audiences, and claim release

Scopes and audiences restrict permissions and recipients, but they do not automatically guarantee every claim in a token is appropriate.

### Scopes

Scopes typically express permissions or claim groups requested by a client. Examples of OIDC scopes:

- `openid`: requests OIDC authentication;
- `profile`: basic profile claim group;
- `email`: email claim group;
- `address`: address claim group;
- `phone`: phone number claim group.

A scope is not a mandatory checklist of every field an issuer must release. The issuer must still apply policy, consent, client registration rules, and data minimization.

### Audience

Audience defines the intended recipient for which a token is issued. Resource servers must validate audience. Never issue overly broad audiences or share one access token across unrelated APIs when dedicated tokens can be issued.

### Claim release policy

Policies can evaluate:

- Client ID and client type;
- Audience/resource;
- Requested scope;
- User consent;
- Organization/tenant policy;
- Authentication assurance;
- Transaction purpose;
- Data classification;
- Jurisdiction or data residency;
- Risk signals.

Public mobile clients, web clients, confidential backends, and service-to-service clients should not automatically receive identical claim sets.

## 8. OIDC Claims Request and consent

OpenID Connect supports requesting claims via `scope` and the `claims` parameter in applicable profiles. Clients can request specific claims for the ID token or UserInfo; the authorization server decides what to release based on policy and required consent.

### Example claims request

`````````json
{
  "userinfo": {
    "email": {
      "essential": true
    },
    "email_verified": {
      "essential": true
    }
  },
  "id_token": {
    "auth_time": {
      "essential": true
    }
  }
}
`````````

This illustrates the structure of the `claims` parameter. Clients should request only claims required for the flow. The `essential` flag expresses request necessity under OIDC; it does not override policy or compel the issuer to disclose unauthorized data.

### Consent

Consent should:

- Clearly identify the client/recipient;
- State the purpose and data categories;
- Avoid bundling unrelated purposes;
- Be revocable per policy;
- Be recorded and audited;
- Never be used to legitimize excessive data collection.

Consent does not replace data minimization or other valid processing bases. In enterprise environments, organizational policy may govern claim release without per-claim consent prompts; transparency and governance are still required.

### Consent fatigue

Prompting users to approve too many unnecessary claims trains them to click "Accept" without understanding. Request permissions only when genuinely needed and clearly explain the impact.

## 9. Subject identifiers and pairwise subjects

A subject identifier can become sensitive data if it enables linking one person's activity across multiple clients.

### Public subjects

A globally consistent subject ID simplifies internal account linking, but when shared across multiple clients, those clients can correlate datasets and track users across services.

### Pairwise subjects

Pairwise subject identifiers assign different identifiers per sector or client group. Client A and Client B cannot easily tell whether two `sub` values represent the same person simply by comparing `sub`.

### Benefits

- Reduces cross-service correlation;
- Prevents clients from joining user profiles via shared identifiers;
- Limits exposure of internal identifiers;
- Supports privacy-by-design in federation.

### Limitations

- Cross-client account linking requires controlled flows;
- Sector identifier migrations can alter subjects;
- The issuer must still maintain secure internal mappings;
- Pairwise IDs do not hide other shared attributes such as email or phone number;
- Clients can still correlate via secondary data if claim release is too broad.

Do not use email as the default subject when a stable, privacy-preserving identifier is needed. Emails can change, be recycled, or be shared; subject identifiers require clear semantics.

## 10. Choosing signed JWT, encrypted JWT, or opaque tokens

Token format directly affects claim visibility and how resource servers access attribute data.

### Signed JWT (JWS)

- Allows verifiers to check signatures and claims locally without calling the issuer;
- Payload is readable by anyone holding the token;
- Suitable when resource servers require local validation and claims may be shared with the audience;
- Unsuitable for secrets or confidential data solely because the token is signed.

### Encrypted JWT (JWE)

- Encrypts contents for designated recipients/keys;
- Can combine signed-then-encrypted or encrypted structures per protocol;
- Adds complexity in key distribution, rotation, algorithm management, and decryption permissions;
- Headers and metadata can still reveal some information;
- Verifiers must handle decryption failures safely without leaking plaintext in logs.

Use JWE only when recipients genuinely need confidential claims and can manage keys securely. Never encrypt tokens with a single broad decryption key shared across too many recipients.

### Opaque tokens

Opaque tokens contain no readable claims. Resource servers call introspection or a token service to obtain state and metadata.

Benefits:

- Claims are not exposed simply by decoding the token;
- Issuers can tailor metadata per calling resource;
- Easier centralized revocation and claim freshness enforcement.

Limitations:

- Introspection responses can still expose sensitive claims;
- Resource servers must protect introspection responses and caches;
- The token/introspection endpoint becomes a runtime dependency;
- Opaque tokens do not by themselves prevent token theft or misuse.

### Choosing by data and trust boundary

| Need | Recommended direction |
| --- | --- |
| Non-sensitive claims requiring local validation | Minimal signed JWT |
| Claims that must stay confidential from non-recipients | JWE with restricted keys and recipients |
| Rapidly changing claims or near-real-time revocation | Opaque token/introspection or policy API |
| API only needs specific permissions | Narrow scope/audience token without profile claims |
| Large or frequently changing personal data | Dedicated protected API instead of token embedding |

No token format replaces data minimization. Even with JWE, unnecessary claims should not be issued.

## 11. Claim mapping and federation

In federation, an issuer may map attributes from directories, HR systems, or customer databases into OIDC claims or SAML attributes. Faulty mappings can leak data or grant unauthorized privileges.

### Mapping risks

- Confusing employee ID with subject ID;
- Mapping internal groups directly to public roles;
- Releasing department or management chains to clients that do not need them;
- Trusting unverified email addresses;
- Mixing claims from Tenant A into Tenant B;
- Retaining stale claims after a user switches teams or leaves the organization;
- Mapping user-entered attributes as issuer-verified attributes.

### Rules

- Use versioned schema registries or contracts;
- Define an authoritative source for each claim;
- Validate types, formats, cardinality, and null semantics;
- Distinguish verified from unverified attributes;
- Clearly namespace internal claims versus standard claims;
- Never use display name or email as an authorization key;
- Review mappings whenever adding clients or tenants;
- Test missing, stale, and conflicting attribute scenarios.

### SAML attributes

SAML attributes can hold multiple values and arbitrary configured names. SPs should request and accept only needed attributes. XML signatures protect integrity without concealing contents; sensitive attributes may require encrypted assertions or encrypted attributes depending on IdP/SP capabilities.

Never process XML assertions with parsers that allow external entities or dangerous DTDs. Defend against XXE and signature wrapping, and verify the exact signed node before reading attributes.

## 12. Claim freshness, validity, and revocation

A claim accurate at issuance time may become invalid by usage time.

Examples:

- An employee leaves the company, yet their token still holds an old department/role;
- An email changes, yet the token still contains the old address;
- MFA enrollment is reset, yet an existing token still claims prior assurance;
- Tenant membership is revoked before the access token expires;
- An account is disabled while the resource server checks only the token signature.

### Controls

- Cap token lifetimes;
- Use introspection or policy lookups for sensitive actions;
- Use version/epoch claims for account- or session-level invalidation;
- Maintain denylists or revocation events where needed;
- Bound cache TTLs;
- Check authentication time and assurance freshness;
- Issue claims with explicit snapshot semantics;
- Never treat long-lived tokens as an authoritative long-term data source.

### Claims do not share a single freshness requirement

Not every claim needs the same update cadence. Email changes less often than account lock state; privileged roles may require near-real-time checks; locale can tolerate longer staleness.

Set freshness requirements per claim and per action rather than relying solely on overall token expiration.

### Token version and session version

Version/epoch values can detect tokens issued prior to a security-relevant event. Resource servers track current versions via caches or state services, accounting for cache propagation delays and failover behavior.

## 13. Sensitive claims in browsers and mobile apps

Tokens pass through browsers, mobile apps, gateways, SDKs, and backend services. Every storage or processing point is a potential claim-leak surface.

### Browsers

- Never place tokens or sensitive claims in URLs;
- Avoid storing long-lived bearer tokens in `localStorage` when safer alternatives exist;
- Protect session cookies with `Secure`, `HttpOnly`, and appropriate `SameSite` attributes;
- Mitigate XSS because same-origin scripts can read the DOM or call APIs as the user;
- Exclude tokens from analytics, session replay, and error reporting;
- Never render unescaped claims;
- Enforce CSP and restrict third-party scripts on sensitive pages.

### Mobile

- Store tokens/secrets in Keychain or Android Keystore-backed storage;
- Never store tokens in plain preferences, logs, or clipboards;
- Exclude sensitive claims from notification payloads visible on lock screens;
- Clear transient claims on logout or account switch;
- Restrict backups/exports of token stores;
- Audit deep links and app intents so they do not leak tokens;
- Never assume device storage is safe on rooted/jailbroken devices or compromised runtimes.

### UI and local caches

Never render sensitive claims before verifying the session. On logout or account switching, purge cached data and view models from the previous account so old data never flashes in the UI.

## 14. Logging, tracing, and telemetry

A frequent leak source is logging raw request/response payloads or traces carrying full tokens.

### Never log

- Raw JWTs, access tokens, refresh tokens, or ID tokens;
- `Authorization` headers or cookies;
- Passwords, OTPs, or recovery codes;
- Sensitive claims such as home addresses, government IDs, health data, or financial details;
- Full SAML assertions or full UserInfo responses;
- Private keys, secrets, or decryption material;
- Query strings containing magic links or authorization codes.

### Log instead

- Pseudonymized internal subject reference;
- Client ID and audience;
- Claim names or classifications, without necessarily logging values;
- Policy decisions and reason codes;
- Appropriately processed token ID/`jti`, never raw bearer values;
- Request/correlation ID;
- Claim schema/version;
- Count of claims issued;
- Issuer and recipient references.

### Tracing

APM agents can automatically capture HTTP headers, bodies, or exceptions. Configure redaction across agents, gateways, and collectors. Application-level redaction alone is insufficient if reverse proxies or service meshes log requests upstream.

### Metrics

Metric labels must not contain emails, direct user IDs, token IDs, or high-cardinality claim values. Aggregate by client, route, claim type, or classification.

## 15. Caches, CDNs, and API responses

Sensitive claims can appear in ID tokens, UserInfo, profile APIs, error responses, or cache layers.

### Cache policies

- Set `Cache-Control` appropriately for the data and principal;
- Avoid shared caches for user-dependent responses unless cache keys isolate users cleanly;
- Consider `no-store` for responses containing sensitive claims;
- Explicitly manage `Vary`/`Authorization` and CDN cache keys;
- Purge caches on logout or account switch;
- Invalidate caches when claims change or are revoked;
- Prevent browser back-forward cache from displaying sensitive data in invalid contexts when required by the threat model.

### API responses

Do not return a full user profile merely because a client holds an access token. Endpoints should:

- Return only required fields;
- Enforce field-level authorization when fields differ in sensitivity;
- Verify audience, scope, and purpose;
- Distinguish `null`, unknown, undisclosed, and not applicable;
- Avoid empty strings to mask states if clients depend on accurate semantics;
- Keep sensitive data out of URL query strings.

### Error responses

Never echo claims or tokens in validation or authorization errors. Error responses should carry only a stable code, safe description, and request ID; detailed reasons stay in controlled audits.

## 16. Retention, deletion, and data lifecycle

Claims can be replicated into tokens, caches, logs, backups, exports, data warehouses, and support tools. Deleting at the source does not automatically delete every copy.

### Data lifecycle

1. Collect from authoritative source;
2. Verify and classify;
3. Issue to authorized recipient/purpose;
4. Use and cache within permitted windows;
5. Update, correct, or revoke;
6. Expire and delete from active systems;
7. Govern backups/replicas per retention rules;
8. Retain minimal required audit records.

### Retention policies

Policies must define:

- Purpose and storage basis;
- Lifetimes across tokens, caches, logs, and backups;
- Access permissions;
- When data must be deleted or pseudonymized;
- Handling of legal holds or mandatory retention obligations;
- Verification of deletion across replicas.

Never retain claims indefinitely just because storage is cheap or they might prove useful later. Never keep sensitive claims in logs solely for debugging when reason codes and opaque references suffice.

### Token expiry does not delete copied data

When a JWT expires, its payload can still linger in logs, traces, browser caches, or backups. Token expiration limits token usability; it is not a data deletion mechanism.

## 17. Governance, consent, and internal access

Sensitive claims require governance from schema design through client deprecation.

### Claim owners

Each claim needs an accountable owner for:

- Definition and schema;
- Authoritative source;
- Classification and purpose;
- Allowed recipient/client allowlist;
- Freshness and retention;
- Version changes;
- Incident response if exposed.

### Claim release reviews

Before adding a new claim to a token or UserInfo:

1. Identify the feature requiring the claim;
2. Identify the recipient and purpose;
3. Assess sensitivity and correlation risks;
4. Evaluate whether a boolean, decision, or opaque reference works instead;
5. Define expiry, caching, and retention;
6. Review logs, traces, CDNs, and mobile storage impact;
7. Test that clients receive only approved claims;
8. Record the owner and review date.

### Internal access

Not every operator or developer needs to read claim values. Enforce least privilege, just-in-time access, auditing, and masking. Support tooling should display opaque references or masked values whenever plaintext is unnecessary.

## 18. Threat model: leakage and misuse of sensitive claims

| Risk | How it happens | Controls |
| --- | --- | --- |
| **JWT disclosure** | Signed JWT payload is decoded | Keep sensitive data out of JWS payloads |
| **Audience over-sharing** | One token accepted by many APIs | Narrow audiences and per-resource tokens |
| **Scope over-requesting** | Client requests unneeded profile/email/address scopes | Claim release policies and consent |
| **Cross-service correlation** | Globally stable subjects shared across clients | Pairwise subjects and fewer direct identifiers |
| **Stale claims** | Role/email/account state changes after issuance | Short lifetimes, introspection, versioning |
| **Claim forgery** | Verifier skips issuer/signature checks | Issuer/algorithm allowlists and signature validation |
| **Claim confusion** | ID token mistaken for access token | Validate token type, audience, and profile |
| **Federation mapping error** | Internal group/department mapped directly to role | Versioned schemas, authoritative sources, reviews |
| **Log leakage** | APM captures raw tokens/UserInfo | Multi-layer redaction and log testing |
| **Cache leakage** | Shared cache serves another user's profile | `no-store`/`private`, proper cache keys |
| **Mobile extraction** | Tokens/claims stored in plain storage | Platform secure storage and short lifetimes |
| **Browser XSS** | Scripts read tokens or DOM | `HttpOnly` cookies, CSP, output encoding |
| **Over-retention** | Claims linger in backups/logs post-expiry | Lifecycle management, retention, verified deletion |
| **Insider access** | Operators view unnecessary personal data | Least privilege, masking, JIT, auditing |
| **Purpose drift** | Client reuses claims for unrelated purposes | Contracts, governance, recipient reviews |
| **Sensitive inference** | Combining seemingly benign claims | Combined-data classification and privacy reviews |
| **SAML assertion exposure** | XML assertions logged or stored in plaintext | Redaction, encryption when needed, secure XML parsers |
| **Consent fatigue** | Users rubber-stamp overly broad scopes | Request only needed claims with clear explanations |

## 19. Design scenario: sharing employee claims with an ordering app

An internal identity provider issues JWTs to an ordering application. Currently, tokens contain email, full name, employee number, department, manager, office address, internal groups, and MFA status. The app only needs to know whether the user is an employee and whether they are permitted to place orders.

### Problems with the initial design

1. Tokens carry excessive unneeded HR attributes;
2. JWTs are signed only, leaving payloads readable;
3. Access tokens target broad audiences across multiple APIs;
4. Emails and employee numbers enable cross-app correlation;
5. Departments/groups are used directly as permissions;
6. Long-lived tokens keep honoring stale roles;
7. The API gateway logs `Authorization` headers into traces;
8. The client caches full UserInfo after logout;
9. No owner is assigned to claim mappings.

### Redesigned approach

1. Define purpose: the app needs only employee eligibility and order-creation permission.
2. Issue pairwise or opaque subject identifiers to the client.
3. Issue an access token with a dedicated audience for the orders API.
4. Issue minimal scopes such as `orders:create` instead of all HR groups.
5. Use a policy service for authorization rather than treating department as an implicit grant.
6. If eligibility is needed, return a short-lived boolean or decision claim without exposing employee numbers.
7. Set appropriate token lifetimes and re-verify current policy for high-risk actions.
8. Redact `Authorization` headers and claim values at the gateway and APM.
9. Cache profiles strictly per principal or use `no-store`; clear old account data on logout.
10. Assign owners for schemas, sources, purposes, recipients, and retention.

### Expected outcomes

- Clients receive only necessary data;
- Tokens contain no HR profile data;
- Resource servers verify audience and scope;
- Authorization never relies directly on unvetted claims;
- Stale claims are bounded by freshness limits;
- Logs, traces, and caches avoid unnecessary copies;
- Every issued claim has an auditable justification.

## 20. Acceptance test suite

| Case | Test method | Expected result |
| --- | --- | --- |
| Claim classification | Inspect new claim schemas | Owner, source, purpose, and classification documented |
| Sensitive combination | Combine email, department, and location | Privacy review evaluates correlation risk |
| JWT payload visibility | Decode test signed JWTs | No secrets or unnecessary claims present |
| JWS integrity | Tamper with payload after signing | Verifier rejects signature |
| JWE confidentiality | Inspect token at recipient without key | Plaintext claims unreadable |
| Opaque token | Decode token string | Reveals no claims; introspection requires authentication |
| ID token audience | Send ID token to resource API | API rejects wrong token type/audience |
| Access token audience | Replay token against a different API | Resource server rejects |
| UserInfo subject | UserInfo `sub` mismatches ID token `sub` | Client rejects response |
| Scope minimization | Client needs only email but requests broad scopes | Policy withholds unneeded claims |
| Claims parameter | Request unauthorized claims | Issuer enforces policy; nothing disclosed beyond permissions |
| Essential claim | Essential claim denied by policy | Flow handles error per protocol without pretending granted |
| Consent withdrawal | Withdraw consent per policy | Subsequent claim release is restricted |
| Pairwise subject | Same user signs in to two different client sectors | Distinct subjects per configuration |
| Pairwise correlation | Compare tokens across distinct clients | No unintended direct identifier exposure |
| Email verification | `email_verified=false` | Email not treated as a verified identifier |
| Claim source | Modify source attribute | Mapping accepts authoritative source only |
| Tenant isolation | Present claim from another tenant | Resource server denies cross-tenant access |
| Stale role | Revoke role after token issuance | Permissions expire per freshness/revocation policy |
| Account disabled | Disable account then reuse token | Rejected within defined SLA |
| MFA freshness | Use old MFA claim for step-up action | Prompts re-authentication once freshness window expires |
| SAML signature | Modify attribute in assertion | Signature validation fails |
| SAML encryption | Inspect assertion containing sensitive attributes | Only authorized recipient can decrypt |
| XML parser | Submit DTD/XXE payload | Parser rejects without fetching external entities |
| Log redaction | Send token containing canary claim | Canary absent from logs and traces |
| Header redaction | Inspect gateway/APM logs | `Authorization` and cookies not captured |
| Metrics cardinality | Inspect metric labels | Free of emails, user IDs, and token values |
| Browser storage | Inspect `localStorage`/`sessionStorage` | No sensitive tokens/claims outside policy |
| Mobile storage | Inspect app data, logs, and backups | Tokens stored in platform-protected storage |
| Account switch | Log out User A, sign in User B | User A's cached data/view models never appear |
| Cache isolation | Two users call profile API | Neither receives the other's cached response |
| Cache invalidation | Update claim then re-read | Cache expires/invalidates within SLA |
| API field minimization | Call profile endpoint | Only authorized fields returned |
| Error response | Trigger claim validation error | Tokens or claim values not echoed |
| Retention expiry | Retention window elapses | Operational data deleted/pseudonymized |
| Backup lifecycle | Audit backups against retention | Expiration/deletion schedule and access controls enforced |
| Access review | Operator without claim permission views data | Access denied or masked values only |
| Claim release audit | Client requests token | Audit records claim policy/version and recipient |
| Purpose drift | Client attempts to reuse claim for new feature | Contract/policy blocks unauthorized purpose |
| Data subject update | User updates attribute | Source, tokens, and caches update per freshness policy |

Testing must span issuers, token endpoints, resource servers, gateways, browser/mobile clients, log collectors, and backups/caches. Inspecting token payloads alone is insufficient because claims leak across intermediate layers.

## 21. Sensitive claim protection checklist

- **Inventory:** Does every claim have a schema, owner, authoritative source, and classification?
- **Purpose:** Are a specific purpose and authorized recipient defined?
- **Minimization:** Can the claim be omitted, replaced with a boolean/decision, or queried via a dedicated API?
- **JWT:** Is the team mindful that JWS payloads are readable?
- **Token types:** Are ID tokens, access tokens, UserInfo, and SAML assertions confined to their intended recipients?
- **Audience:** Do tokens carry narrow audiences verified by resource servers?
- **Scopes:** Do clients request only needed claim groups?
- **Consent/policy:** Is claim release governed by policy with appropriate transparency?
- **Subjects:** Are pairwise/opaque identifiers used where cross-service correlation must be curbed?
- **Mapping:** Do claims come from authoritative sources with explicit types and versions?
- **Freshness:** Do roles, account status, MFA, and critical claims enforce freshness rules?
- **Confidentiality:** Are JWE or opaque tokens used when needed, with protected keys/introspection?
- **Browsers:** Are URLs, local storage, analytics, and unnecessary DOM elements free of sensitive tokens/claims?
- **Mobile:** Are tokens/claims stored and purged according to platform lifecycles?
- **Logging:** Do gateways, APMs, traces, and collectors all enforce redaction?
- **Caches:** Is shared cache leakage prevented with risk-aligned TTLs and invalidation?
- **Retention:** Are expiry and deletion rules enforced for tokens, caches, logs, exports, and backups?
- **Internal access:** Are least privilege, masking, JIT access, and auditing enforced?
- **Federation:** Are issuers, audiences, signatures, SAML parsers, and claim mappings validated?
- **Testing:** Are disclosure, correlation, stale claims, cross-tenant isolation, log leakage, and deletion tested?

### Self-check questions

1. Why can signed JWTs still expose sensitive claims?
2. How does a claim differ from an authorization permission?
3. Why are access tokens and ID tokens not interchangeable?
4. When should pairwise subjects replace globally stable subjects?
5. Does a scope automatically authorize an issuer to release every claim in that scope?
6. JWE solves confidentiality, yet which controls does it not replace?
7. Why does token expiry fail to purge data copied into logs and backups?
8. When are opaque tokens/introspection preferable to local JWT validation?
9. Should claim freshness be defined per data item or solely by overall token lifetime?
10. Why should departments or groups not automatically serve as authorization decisions?
11. Which layers outside the application can record raw tokens or claims?
12. How can you reduce cross-client correlation while still supporting legitimate account linking?

## Conclusion

**Sensitive claims must be managed as data with explicit purpose, provenance, recipients, and lifecycles; placing a claim inside a token neither secures it nor justifies its inclusion.** Signed JWTs protect integrity while leaving payloads readable, so issuers must minimize claims, restrict audiences and scopes, and keep ID tokens distinct from access tokens. Pairwise subjects, claim release policies, proper consent, JWE, or opaque tokens mitigate specific risks without replacing authorization, freshness, key management, and data governance. Claims must be safeguarded across browsers, mobile apps, gateways, logs, caches, telemetry, and backups; revoking or expiring a token does not automatically erase replicated copies. Strong designs assign an owner, source, purpose, classification, retention rule, and test coverage to each claim before issuance—and periodically verify that recipients obtain and keep only what they genuinely need.

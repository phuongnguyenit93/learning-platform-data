# Pairwise Subjects and Limiting Cross-Client Tracking

OpenID Connect uses the `sub` claim to identify a user within an issuer. If an OpenID Provider (OP) returns the same `sub` value for a user across every client, applications can compare that value to recognize the same person using multiple services. This is convenient for account linking, but it also enables cross-application tracking that users may not want.

Pairwise subject identifiers partially solve this problem by issuing different `sub` values for the same person across different groups of clients. The OP generates identifiers based on a sector identifier, enabling clients in the same sector to recognize the same user within a defined boundary, while clients in other sectors cannot correlate that user solely from `sub`.

**Pairwise subjects reduce cross-sector user correlation; they do not make users anonymous and do not prevent all forms of tracking.** Designs must combine subject type selection, sector configuration, claim minimization, and consented account linking processes.

## 1. Public subjects and pairwise subjects

OIDC defines two primary subject identifier types:

- **Public subject:** The OP may return the same `sub` for a user across different clients belonging to the same issuer. Clients can compare this value to recognize the same individual.
- **Pairwise subject:** The OP returns a distinct `sub` value per sector identifier. Two clients in different sectors receive different values for the same person.

For example, a user with internal identifier `user-482` signs in via the OP:

| Client | Sector | Subject type | Illustrative `sub` value |
|---|---|---|---|
| Employee portal | `company.example` | Pairwise | `p_7d91...` |
| Calendar app | `company.example` | Pairwise | `p_7d91...` |
| Partner store | `partner.example` | Pairwise | `p_b204...` |
| Forum app | `community.example` | Pairwise | `p_83a0...` |

The first two clients share the same sector, so they can receive the same subject identifier. Clients in other sectors receive different values. Values in the table are illustrative; the OP computes pairwise identifiers using an internal algorithm, and clients must never calculate or infer them.

With public subjects, clients of the same issuer may receive the same `sub` for the same user. This is simple to implement but creates a direct correlation key across services. With pairwise subjects, the OP restricts the correlation scope by sector.

### 1.1. `sub` is an issuer-scoped identifier

Clients must treat `sub` as an opaque string issued by the issuer. Do not parse its structure or infer email, username, or internal IDs from this value. User identification on the RP side should use the pair:

`(iss, sub)`

Do not use `sub` alone as a global key because two different issuers can issue the same string. Do not use email or display name in place of `sub`: those attributes can change, collide, or be reassigned.

Pairwise subjects are typically stable within an issuer and sector per OP policy, but they are not global identifiers. If the sector identifier changes or the OP changes how pairwise identifiers are generated, the `sub` value may change and affect existing account links.

## 2. Sector identifiers define the sharing boundary

A sector identifier is the element an OP uses to group clients allowed to receive the same pairwise subject identifier. Per OIDC Core, if a client registers `sector_identifier_uri`, the sector identifier is derived from the host component of that URI. If this attribute is not registered, the OP uses the host of the redirect URI as the sector identifier.

Example without `sector_identifier_uri`:

- Client A has redirect URI `https://portal.example.com/oidc/callback`.
- Client B has redirect URI `https://calendar.example.com/oidc/callback`.
- Because their hosts differ, the two clients may belong to two different sectors.

If two clients need to share a pairwise subject, they can use the same OP-approved `sector_identifier_uri`. In that case, the host of the sector URI determines the shared sector even when individual client redirect URIs reside on different hosts.

### 2.1. Using `sector_identifier_uri`

`sector_identifier_uri` points to a JSON document listing the redirect URIs of clients belonging to the sector. The document must be served over HTTPS and meet OIDC rules. The OP fetches this document to verify registered redirect URIs.

Example sector document content:

```json
[
  "https://portal.example.com/oidc/callback",
  "https://calendar.example.com/oidc/callback",
  "https://reports.example.com/oidc/callback"
]
```

Suppose the clients register:

`sector_identifier_uri = https://identity-sector.example.com/oidc/sector.json`

The host `identity-sector.example.com` is the sector identifier. The JSON document lists the permitted redirect URIs of clients in that sector. The OP checks whether each client's registered URIs appear appropriately in that list.

The sector document is not a place to arbitrarily declare domains to group applications together. The organization must control the domain, file modification permissions, and redirect URI lifecycle. If an unauthorized party modifies the document, they could alter client grouping and affect user identification.

### 2.2. When is `sector_identifier_uri` needed?

This attribute is useful when:

- An organization has multiple clients across different hostnames that need to share one sector.
- A client has multiple redirect URIs whose hosts are not identical.
- The organization wants to keep a sector stable when moving callbacks between hosts, subject to OP support and approval.
- Multiple applications in the same business domain need to receive the same pairwise subject to support internal account linking.

If there is no requirement to share subjects across multiple hosts, using the redirect URI host may suffice. The decision must account for domain ownership, desired linking scope, and OP capabilities.

## 3. Configuring subject type during client registration

Clients typically declare the desired subject type via the `subject_type` metadata during registration with the OP. Typical values are `public` and `pairwise`. OPs may have specific policies or restrictions, so clients must verify supported capabilities and actual registration results.

Illustrative client metadata example:

```json
{
  "client_name": "Employee Portal",
  "redirect_uris": [
    "https://portal.example.com/oidc/callback"
  ],
  "subject_type": "pairwise",
  "sector_identifier_uri": "https://identity-sector.example.com/oidc/sector.json"
}
```

This is a configuration example; not every OP accepts the same set of attributes or registration workflow. With static registration, attributes may be configured in the OP administration portal. With Dynamic Client Registration, the client sends metadata per the protocol and the OP responds with the accepted configuration.

A client cannot request an arbitrary sector and assume the OP must issue subjects as desired. The OP verifies redirect URIs, the sector document, and domain control according to registration policy.

### 3.1. Support must be verified

If the OP does not support pairwise subjects or does not accept `sector_identifier_uri`, the client cannot manufacture pairwise properties by changing how it stores `sub`. Verify:

- Which subject types the OP supports.
- Which subject type the client is actually registered with.
- Whether the sector identifier is derived from redirect URIs or `sector_identifier_uri`.
- Whether redirect URIs satisfy OP validation checks.
- Whether metadata or domain changes affect previously issued subjects.

If an application requires limiting cross-client tracking, it should not silently fall back to public subjects merely because pairwise registration failed. Record the gap and decide according to product privacy requirements.

## 4. How pairwise subjects work in the OIDC flow

Pairwise subjects do not change the structure of the OIDC flow. The client still executes the Authorization Code Flow, verifies the ID token, and uses `sub` as the user identifier within the issuer.

High-level flow:

```mermaid
sequenceDiagram
    participant U as User
    participant C1 as Client A
    participant C2 as Client B
    participant OP as OpenID Provider

    U->>C1: Sign in
    C1->>OP: Authorization request
    OP-->>C1: ID token with pairwise sub P-A
    Note over C1,OP: Sector A

    U->>C2: Sign in
    C2->>OP: Authorization request
    OP-->>C2: ID token with pairwise sub P-B
    Note over C2,OP: Sector B

    Note over C1,C2: P-A and P-B differ
```

Illustrative ID token for Client A:

```json
{
  "iss": "https://identity.example",
  "sub": "p_7d91a4f2",
  "aud": "employee-portal",
  "iat": 1796407500,
  "exp": 1796411100
}
```

Client B may receive an ID token with the same `iss` but a different `sub`. Each client stores local accounts using the verified `(iss, sub)` pair. Do not use a subject from another sector to look up accounts without an explicit linking process.

### 4.1. UserInfo must match the subject

If the client calls the UserInfo endpoint, the `sub` claim in the UserInfo response must match the `sub` in the verified ID token exactly. If they do not match, the client must reject the UserInfo result per OIDC rules.

This rule is especially important when clients use pairwise subjects: never fetch profile details from another flow or issuer and merge them into an account solely based on email or name.

### 4.2. Pairwise subjects do not replace ID token validation

Pairwise only determines how the OP represents the subject. The client must still validate the ID token signature, issuer, audience, expiration, nonce if present, and other OIDC conditions. Never trust `sub` simply because the value looks random or has an unpredictable prefix.

## 5. What do pairwise subjects restrict?

Suppose a person uses three independent applications. If the OP issues public subjects, the applications can compare `(iss, sub)` and know that those accounts belong to the same person. With pairwise subjects and three separate sectors, each application receives a different value; directly comparing `sub` does not let them link accounts.

Pairwise subjects are especially useful when:

- Independent RPs do not need to know whether a user uses another RP's service.
- An organization wants to isolate identifiers across products or tenants.
- An OP provides sign-in for multiple third parties and wants to reduce cross-party user correlation.
- An application needs a stable identifier within its own scope without using a global ID.

However, pairwise subjects restrict only one correlation channel. They do not prevent RPs in the same sector from recognizing the user, nor do they prevent comparing other data.

## 6. Pairwise subjects do not create full anonymity

An RP may still recognize or infer the same user through other attributes. For example:

- Identical email address or phone number.
- Name, birth date, address, or employee ID.
- Profile picture or rare profile information.
- Group, organization, role, or tenant claims.
- Sign-in timestamps, usage behavior, and transaction data.
- IP addresses, cookies, devices, browser fingerprints, or third-party analytics systems.
- A shared identifier sent by another application or organization in a custom claim.

If a client requests `email`, `profile`, or unnecessary custom claims, the OP may provide enough data to correlate accounts even when `sub` differs. Therefore, apply data minimization:

1. Request only scopes and claims needed for the feature.
2. Do not put global user IDs, emails, or employee IDs in every ID token if the RP does not need them.
3. Separate analytics data from login identifiers.
4. Limit sharing cookies, tracking pixels, and advertising IDs across applications.
5. Do not use the same internal identifier key across independent systems without valid justification and basis.
6. Clearly disclose what data is shared between services and why.

Pairwise subjects are a privacy safeguard at the OIDC identity layer. They must be paired with careful data and analytics design to avoid re-creating tracking through another field.

## 7. Account linking across clients

An organization sometimes needs users to sign in across multiple applications and link accounts, such as an employee portal and a training system. If two clients belong to the same sector, their pairwise subjects can match and help recognize the same subject within that boundary. However, sharing a sector also means clients in that group can correlate users.

If two clients belong to different sectors, their subjects will differ. Do not attempt to link them by comparing `sub` or assuming the OP has a transformation to convert one subject into another. Pairwise identifiers are designed so RPs cannot derive a common identifier on their own.

Intentional approaches to account linking:

- **Sharing a sector:** Suitable when applications belong to the same organization and are permitted to recognize the same user. Control sector membership and data scope.
- **Authenticated account linking flow:** The user actively signs into both accounts and confirms the link. The system stores an internal mapping after verifying both identities.
- **Identity broker:** A broker manages mappings across issuers/sectors and issues an appropriate internal identifier to authorized applications.
- **Administrative workflow:** Used when an organization must link employee accounts via a verified process with auditing and access control.

Do not automatically link accounts merely because two accounts share an email. Emails can change, be unverified, be shared, or be reassigned to someone else. Even if email is used as a hint, still require authentication of both accounts and appropriate consent before creating the link.

## 8. Sector changes and application migrations

Pairwise subjects depend on the sector identifier. Changing the host of a redirect URI can change the sector if the client does not use `sector_identifier_uri`. When the sector changes, the OP may issue a different `sub` for the same user. This can cause the RP to create a new account unless a migration plan is in place.

Changes that must be evaluated:

- Moving callbacks from `app-old.example` to `app-new.example`.
- Changing `sector_identifier_uri` or the host of that URI.
- Merging two clients into one sector.
- Splitting one sector into multiple sectors.
- Switching OPs or issuers.
- Changing from public subjects to pairwise subjects or vice versa.

A migration plan should:

1. Record the current issuer, subject type, sector, and redirect URIs.
2. Identify which changes alter the sector identifier under OP rules.
3. Test with test accounts to confirm subjects before and after.
4. Retain old account mappings in internal systems per data protection policy.
5. Require users to reauthenticate or perform controlled account linking when safe automated mapping cannot be determined.
6. Do not delete old mappings until the transition and retention period are complete.
7. Monitor mismatched accounts, duplicate accounts, and login failures after migration.

If subjects must remain stable across redirect host changes, consider an OP-approved stable `sector_identifier_uri`. Not every sector change can be migrated without changing `sub`; confirm OP behavior before deployment.

## 9. Design choices and trade-offs

| Option | Benefit | Trade-off |
|---|---|---|
| Public subject | Simple, easy to recognize the same user across clients | Enables direct correlation across clients |
| Pairwise by redirect URI host | Naturally isolates subjects by host | Host migration may change the subject |
| Pairwise with shared sector URI | Controlled subject sharing across multiple hosts/clients | Clients in the same sector can correlate; requires managing the sector document |
| Separate sector per client | Minimizes cross-client correlation | Cross-app account linking and SSO are more complex |
| Identity broker | Centralized mapping management and linking workflows | Adds a trusted component, mapping data, and protection responsibilities |

No single sector split fits every organization. Sector boundaries should reflect the identity sharing boundaries acceptable to users and the organization. Do not group independent applications into the same sector solely for convenient account synchronization.

## 10. Protecting sector configuration and identity data

Pairwise configuration directly impacts correlation and account linking. Protect both client metadata and the sector document:

- Restrict who can register or modify `subject_type` and `sector_identifier_uri`.
- Protect the domain and endpoint hosting the sector document with HTTPS.
- Review every change to redirect URIs and URI lists in the sector document.
- Do not allow clients to add URIs outside the organization's control.
- Audit when clients are added, removed, or moved between sectors.
- Do not log ID tokens or full profile details.
- Restrict access to mappings between pairwise subjects and internal accounts.
- Define retention periods and deletion procedures for mappings per privacy policy.

The OP should validate the sector document and redirect URIs during client registration or updates. The RP should treat sector changes as identity changes with data impact, requiring review and testing.

## 11. Testing pairwise subjects

Testing should verify both stability within a sector and isolation across sectors:

- Same user, same issuer, two clients in the same sector: verify `sub` is identical per OP policy.
- Same user, same issuer, two clients in different sectors: verify `sub` differs when using pairwise.
- Two different users in the same sector: verify subjects do not collide.
- Client registering `public` and `pairwise`: verify the OP issues the accepted subject type.
- Using `sector_identifier_uri` with a valid JSON document: verify the OP validates redirect URIs.
- Invalid, unreachable sector document or missing registered redirect URI: verify registration/update is rejected per policy.
- Changing redirect URI host without a sector URI: verify impact on sector and `sub`.
- Changing sector URI or host: test migration and account mapping.
- Calling UserInfo: verify `sub` matches the ID token.
- Attempting to link accounts with matching email without authenticating both sides: verify the system does not auto-merge accounts.
- Inspecting issued claims and scopes: ensure no unnecessary global identifiers are present.
- Inspecting logs, analytics, and telemetry: ensure no shared cross-sector identifier is accidentally reconstructed.

Monitor rates of new account creation on login after sector changes, UserInfo subject mismatch errors, account linking counts, sector changes, unexpected claims, and mapping access events. Operational metrics should not contain raw `sub` values or emails if unnecessary; protected correlation identifiers may be used instead.

## 12. Key principles to remember

- Public subjects can allow clients of the same issuer to directly correlate a user; pairwise subjects generate separate identifiers per sector.
- Pairwise subjects remain stable within their defined scope per OP policy, but they are not global IDs.
- The sector identifier is taken from the host of `sector_identifier_uri` if present; otherwise, from the host of the redirect URI.
- The `sector_identifier_uri` document lists redirect URIs of clients in the sector and must be protected.
- Clients in the same sector can receive the same `sub`; grouping clients into a sector is a privacy decision.
- RPs store users by `(iss, sub)`, treat `sub` as opaque, and verify ID tokens per OIDC.
- Pairwise subjects do not prevent correlation via email, phone number, custom claims, cookies, IP, or fingerprinting.
- Cross-sector account linking requires authenticating both identities and following an explicit workflow; never auto-merge solely on matching email.
- Changing a sector can change `sub`; plan migrations and test before changing hosts or providers.
- Protect sector configurations, minimize unnecessary claims, and control internal mappings throughout the account lifecycle.

A good pairwise design must answer which applications are permitted to recognize the same individual, which applications must remain isolated, and which data fields could inadvertently break those privacy boundaries.

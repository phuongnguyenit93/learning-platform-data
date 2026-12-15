# Minimizing personal data and token size

A token should carry enough information for the recipient to complete its authorized function. It should not become a full copy of the user's profile, organizational structure, and every role they hold in the realm.

Reducing data in tokens simultaneously limits data exposure, lowers transmission overhead, and avoids errors from header or storage limits. However, it must follow authentication and authorization contracts: never strip necessary claims in a way that leaves APIs guessing identities or skipping permission checks.

## 1. Lesson objectives

After this lesson, you will be able to:

- Distinguish integrity of signed tokens from confidentiality of data.
- Inventory claims by purpose, recipient, and authoritative source.
- Reduce profile, group, and role data emitted to each client.
- Measure token size in bytes and identify real limits across the request path.
- Choose among self-contained tokens, UserInfo, lookup APIs, and introspection by architecture.
- Execute changes without breaking contracts or overlooking previously issued tokens and data.

This lesson focuses on OIDC/OAuth tokens in Keycloak, particularly JWT access tokens, independent of application language or framework. Capabilities such as lightweight tokens or introspection mappers must be verified against your actual version and deployment mode.

## 2. A signed token is not a confidential data vault

A standard signed JWT has three parts:

```text
header.payload.signature
```

Header and payload are base64url-encoded for representation, not hidden via content encryption. Any holder of the token can generally read the payload.

The signature lets verifiers detect tampering and validate the issuer per trust configuration. It does not make data like the following confidential:

```json
{
  "email": "person@example.invalid",
  "phone_number": "+84...",
  "groups": ["/internal/sensitive-project"],
  "employee_id": "000042"
}
```

HTTPS protects transit between appropriate endpoints. It does not stop receiving applications, privileged browser extensions, logs, error trackers, or a compromised component from reading payloads they hold.

### Do not solve excess data with encryption alone

Encrypting tokens or assertions may fit certain models, yet recipients authorized to decrypt still see the data. Encryption also does not reduce oversized tokens and adds key-management overhead.

First determine which data truly needs to be emitted. Then choose appropriate protections for the remaining data.

## 3. Not only email needs restriction

Information worth reviewing includes:

| Data category | Examples | Risk of broad emission |
|---|---|---|
| Personal contact | Email, phone number, address | Increases systems capable of storing or leaking it |
| Business identifiers | Employee ID, customer ID | Cross-system data correlation |
| Organizational info | Department, groups, job title | Exposes internal structure and relationships |
| Privileges | Admin roles, export permissions | Exposes high-value capabilities and targets |
| Memberships | Tenant lists, projects | Reveals customer or engagement relationships |
| Operational info | Device data, internal attributes | Increases tracking and correlation surface |
| Unnecessary sensitive data | Disciplinary reasons, personal notes | Creates impact unrelated to auth or permissions |

A pseudonymous identifier like `sub` does not automatically become anonymous data. If systems can link it back to an individual, appropriate usage and retention governance still apply.

Do not place passwords, OTPs, service credentials, or tokens from other systems into claims for convenient forwarding.

## 4. Start with a claim inventory

For each claim, document:

```text
Name and schema
Data source
Who may edit the source
Which clients or APIs need to receive it
Intended purpose
Whether it is needed on every request
Required freshness
Emission targets: access token, ID token, or UserInfo
What happens if the claim is missing
```

For example:

| Claim | Need | Potentially suitable approach |
|---|---|---|
| `iss`, `sub`, and required verification claims | Identify issuer and subject per token profile | Keep per contract; never remove arbitrarily |
| `aud` | Bind recipient | Keep to exact APIs; avoid extra audiences |
| Roles for `orders-api` | Check actions at orders API | Emit only context-appropriate roles |
| Email | Display contact on one screen | Not necessarily needed in every access token |
| All groups | An app only needs one capability | Review need; consider a role or suitable lookup |
| Every tenant ever joined | Only calling one active tenant | Design narrow scope or lookup membership |
| Internal notes | Does not serve the evaluated flow | Do not emit |

Ask not only "is anyone reading this claim?" Ask "who is authorized to read it and why must it travel inside this token?"

## 5. Distinguishing three places data is provided

### Access token

The access token serves an API or resource server in the authorization architecture. It needs data for the API to verify and decide, not necessarily every field used to decorate a UI.

### ID token

The ID token serves an OIDC client receiving authentication results per protocol. Do not use it as a complete profile dump and do not substitute it for an access token when calling APIs.

### UserInfo or profile APIs

Some profile data can be fetched via UserInfo or a profile API when genuinely needed, subject to permissions and contracts. This can avoid attaching data to every token and every API call.

However, moving data to an endpoint does not automatically make that data less sensitive. The endpoint still requires access control, output filtering, transport protection, and retention policies.

### Do not emit the same data everywhere out of habit

A mapper may offer flags for multiple output types. Enable only what is necessary. If email is needed only on an account screen, do not emit email by default in tokens for every background API.

## 6. Reducing unrelated roles with scopes

Suppose a user has:

```text
orders-api: order-reader
billing-api: invoice-approver
reporting-api: report-exporter
```

The current client only needs to call `orders-api`. Tokens do not need to carry the other two permission groups.

Configurations to inspect:

- Client's Full Scope Allowed setting.
- Dedicated and effective client-scope role scope mappings.
- Default client scopes and requested optional client scopes.
- Realm role and client role mappers.
- Composite roles that may pull in member roles.

Disabling Full Scope Allowed and configuring minimal scopes bounds which effective roles may be represented via the corresponding mechanism. It does not revoke roles from the user in other contexts.

### Do not drop necessary roles just to shrink tokens

If an API relies on a role to authorize, deleting its mapper without updating the contract can block legitimate users. Worse, if the API treats a missing role as allowed by default, shrinking tokens creates a vulnerability.

When changing authorization models, update enforcement points and test requests that must be denied.

## 7. Groups often cause rapid token growth

A group path can be long:

```text
/organization/region-south/departments/finance/projects/inventory/reviewers
```

If a token carries dozens or hundreds of paths, payload size grows quickly. This list also exposes internal structure most applications do not need to know.

Options to consider:

1. Does the API genuinely need groups, or only specific action permissions?
2. Can only relevant memberships be emitted using supported mechanisms?
3. Would a compact role express a more stable permission contract than department names?
4. Should large or fast-changing memberships be queried from an authoritative source?

### Do not shorten by stripping meaning

Replacing full paths with short group names can cause two distinct groups to collide:

```text
/departments/finance/reviewers
/departments/legal/reviewers
```

both become:

```text
reviewers
```

Size shrinks, yet namespace and meaning are lost. Only change identification formats when a clear replacement contract exists and applications are updated accordingly.

Full Scope Allowed is not a general group filter. Group mappers require separate evaluation.

## 8. User attributes: emit the right fields with the right types

A mapper can emit custom data such as `employee_id`, `cost_center`, or `tenant_ids`. Do not dump all attributes into one large object merely because an application might want more fields later.

Example before minimization:

```json
{
  "employee_id": "000042",
  "email": "person@example.invalid",
  "phone_number": "+84...",
  "cost_center": "FIN-02",
  "department_history": ["unit-a", "unit-b", "unit-c"],
  "internal_notes": "<data-unneeded-by-api>",
  "tenant_ids": ["tenant-a", "tenant-b", "tenant-c"]
}
```

For an API needing only identity and resource read permission, most of the data above need not travel in the access token.

### Keep schemas stable

Do not switch string types to numbers or arrays to comma-separated strings just to save a few characters. Codes with leading zeros or lists containing special characters can be misparsed.

Removing redundant claims usually yields far more value than shortening field names into unmaintainable abbreviations. When schema changes are needed, manage them as contract changes with compatibility testing.

### Protect write permissions

Data retained for authorization must come from a trustworthy source. A tiny token containing `is_admin=true` from a user-editable attribute remains an insecure configuration.

Minimization does not replace verifying data sources and write permissions.

## 9. Default and optional scopes for minimal data

Default client scopes can apply without applications explicitly naming them in requests. Hence, a shared scope packed with mappers can spread unnecessary data across many clients without app teams realizing it.

Optional client scopes allow requesting a subset of configuration only when needed, provided the client is linked and policies allow it.

Illustrative design:

```text
profile-lite:
  default for clients genuinely needing display name

work-contact:
  optional for clients permitted to fetch work contact details

orders-access:
  only mappers, role scopes, and audience needed by orders API
```

Marking sensitive data as optional is not sufficient protection by itself. Linked clients can still request that scope; permissions, consent (if applicable), and business conditions are still required.

### Shared scopes need governance

Editing a mapper inside a shared scope can alter multiple tokens at once. When adding a profile field, review every linked client, not just the client requesting the change.

Changing realm defaults for newly created clients should also not be treated as migrating all existing clients. Inspect individual existing client links or run a scoped rollout procedure.

## 10. Understanding JWT size in bytes

A standard compact JWS has three base64url parts separated by two dots. Larger JSON payloads yield larger tokens after representation encoding.

Rough estimate:

```text
Token size
  ≈ base64url(header)
    + base64url(payload)
    + base64url(signature)
    + two dots
```

Base64url expands representation size by roughly one-third over raw input bytes, with minor variance from remainder handling and padding.

For instance, removing ~3,000 bytes of unneeded UTF-8 JSON data reduces the token's payload portion alone by roughly 4,000 base64url characters. This is an estimate, not a replacement for measuring real tokens.

### Character count is not byte count

Vietnamese text or Unicode characters can require multiple UTF-8 bytes per character. Counting JSON string length in characters is insufficient to predict header size.

Signatures and headers also occupy bytes. Do not weaken signing algorithms or drop security checks just to shave bytes; algorithm choices must satisfy system security contracts.

## 11. Measuring size without logging tokens

Illustrative JavaScript when a token is already in memory inside a test harness:

```javascript
const tokenBytes = new TextEncoder().encode(accessToken).length;
const authorizationValueBytes =
  new TextEncoder().encode("Bearer " + accessToken).length;

console.log({ tokenBytes, authorizationValueBytes });
```

This snippet logs only byte counts, never token contents. `accessToken` is obtained by the harness through a valid test flow; never hardcode real tokens in source code to run examples.

To analyze sources of growth, inspect processed claim data inside a protected environment, never sending real payloads to public tools.

### Measure across representative subjects

Do not measure only a low-privilege user. Include:

- Users with many roles via composites.
- Users belonging to many groups with long paths.
- Users with many tenant memberships.
- Profile data containing valid Unicode and long values.
- Service accounts with the largest approved permission set.
- Optional scope combinations clients can actually request.

Tracking distributions and valid maxima uncovers failures that a single tiny sample token misses.

## 12. Limits exist across the entire request path

A request may traverse:

```text
Browser or client
  -> CDN/WAF
  -> load balancer
  -> reverse proxy
  -> API gateway
  -> web server
  -> application
```

Each hop may enforce limits on an individual header, total headers, cookies, or request size. There is no single universal "safe token byte count" across all paths.

When setting a budget, account for:

```text
Relevant single-header limit

and

Total header limit
  minus cookies, tracing headers, and other headers
  minus operational safety margin
```

Beyond the token, browsers can send many cookies and extra headers. A token that works when calling an API directly may fail when traversing the full production path.

### Do not solve solely by raising limits

Raising limits can be a valid part of infrastructure tuning, yet it does not replace removing unnecessary data. It also requires evaluating memory, performance, and remaining limits along the path.

Body compression does not shrink the `Authorization` header. Protocol header compression mechanisms also do not excuse ignoring configured limits and emitted data volume.

## 13. Tokens in cookies and application sessions

Some applications store tokens or session state in cookies. Browsers and infrastructure impose limits on individual cookies and total headers; stuffing multiple large tokens into cookies can inflate requests rapidly.

An architectural option is keeping tokens on the backend while the browser holds a compact session identifier. However, that adds responsibilities for server-side session storage, cookies, CSRF, and backend hardening.

Moving a large token into an encrypted cookie does not reduce its size. If all the data remains inside the cookie, overhead can even increase.

Storage design should follow application type, threat model, and operational capabilities. Never put access tokens in URLs to dodge header limits, as URLs easily end up in browser history, logs, and telemetry.

## 14. When to look up data instead of embedding it in tokens

| Data characteristic | Approach to consider |
|---|---|
| Small, stable, needed for most API decisions | Can fit self-contained tokens |
| Needed only on a profile screen | UserInfo or profile API per contract |
| Very large memberships or fine-grained permissions | Lookup service or dedicated authorization model |
| Rapidly changing, requiring near-real-time revocation | Query state at authoritative source per architecture |
| Sensitive and unneeded by most APIs | Restrict emission; supply only to parties needing it |

Lookups carry costs: latency, availability dependencies, service credentials, and cache policies. Define fallback behavior when the source is unavailable, particularly for sensitive operations.

### Caching must not defeat freshness goals

If membership lookups are cached too long, revoked permissions remain usable for the cache window. Set cache TTLs based on business and revocation requirements rather than merely minimizing request counts.

Do not fall back to emitting everything in long-lived tokens just to avoid designing a lookup service properly. Weigh options against real requirements.

## 15. Lightweight tokens and introspection

Some Keycloak versions or modes support lightweight token options and mapper flags for introspection responses. If used, verify your specific deployment's capabilities rather than applying flags copied from another version.

Architectural idea:

```text
Token carries less data
    -> API uses appropriate verification mechanism
    -> when needed, retrieves state or claims from trusted endpoint
```

Introspection is not a public call for any app to dump all user data. Authenticate and authorize callers per server capability, protect connections, manage caching, and validate active status, issuer/audience, and permissions per contract.

Do not assume an `active: true` result suffices for every API. The token must still target the right recipient and hold sufficient resource permissions.

### This is an architectural change, not removing one JSON field

APIs validating self-contained JWTs may lack required data when switching to lightweight tokens. Update verification logic, monitor latency and availability, and define behavior when the backchannel is unreachable.

Choose an approach after identifying required data and freshness constraints, rather than chasing minimal byte counts at any cost.

## 16. Before-and-after minimization example

Suppose an inventory app calls only the orders API, yet its token currently contains:

```text
Required token verification info
Name, email, phone, and address
Employee ID and department history
Roles for orders, billing, recruiting, and reporting
Full group paths
List of every tenant ever joined
```

After review, the target contract could be:

```text
Required verification and identity info
Audience for orders-api
Relevant order roles
Scope data needed by the API from authoritative source
```

Display name is provided to the client on the appropriate output; contact details are fetched only when the contact feature needs them; large memberships are resolved via a designed authorization mechanism.

### Conditions for a valid change

- The API still receives enough data to reject unauthorized access.
- Remaining data preserves its types and namespaces.
- Other applications do not unexpectedly depend on a removed mapper.
- New tokens actually decrease in bytes across representative cases.
- Tested end-to-end across the full request path, not just in a decoder.

## 17. Change rollout workflow

### Step 1: Measure and locate sources

Measure real tokens safely inside an appropriate environment. Identify oversized claims and which mappers or scopes produce them.

### Step 2: Lock down the minimal contract

Clarify verification data, action permissions, tenant data, and UI data. Never remove claims without knowing which applications consume them.

### Step 3: Fix configuration at the right layer

This may require updating scope links, mappers, Full Scope Allowed, role scopes, or a large data model. Do not revoke user permissions if the goal is merely omitting them from an unrelated client.

### Step 4: Test both allow and deny cases

Authorized users can still work. Unauthorized users, wrong audiences, and wrong tenants remain blocked. Profile data is withheld from clients lacking a need.

### Step 5: Measure after the change

Compare token bytes across identical live requests. Test the largest valid users and scope combinations.

### Step 6: Deploy and monitor

Watch for token verification failures, missing-claim errors, header/cookie errors, and lookup latency if architecture changed. Update templates and automated config sources so excess data is not re-introduced after deployment.

## 18. Old tokens and data already delivered to applications

Removing a mapper does not rewrite already issued tokens. An older JWT can still carry emails, groups, or roles removed from the new configuration.

Changes should account for:

- Access token lifetimes and associated sessions.
- Refresh behavior per configuration and subsequent token issuances.
- Offline access if in use.
- Tokens held in caches or operational tools.
- Data already copied by applications into databases, logs, or analytics systems.

Do not treat leaner new tokens as proof that old data was erased everywhere. Data retention and deletion policies inside applications are a separate effort.

If tokens previously carried secrets that never should have been emitted, removing the mapper alone may be insufficient. Rotate affected credentials or handle access scope per actual evidence.

## 19. Minimization verification matrix

| Case | What to verify |
|---|---|
| Low-privilege user | Small token satisfying baseline contract |
| User with many groups/composites | Does not carry unrelated permissions or structures |
| Valid long Unicode profile | Measured in UTF-8 bytes; schema intact |
| Multiple tenants | No uncontrolled list or out-of-need data exposure |
| Combined optional scopes | Token stays within designed byte budget |
| ID token vs. access token | Each type receives only needed claims |
| Service account | Does not carry irrelevant employee profile fields |
| Removed optional/non-essential claim | Application does not fail open to allow by default |
| Wrong audience and missing role | API still rejects |
| Full CDN/proxy/gateway path | Stays under real infrastructure limits |
| Old token vs. new token | Scope of lingering data understood |
| Lookup unavailable or stale cache | Behavior meets permission and freshness policies |

For SAML, principles for minimizing attributes, groups, and personal data also apply. However, measure actual assertions and bindings, retain components mandatory for SP verification, and do not apply JWT `Authorization` header budgets directly to all SAML messages.

## 20. Long-term governance

Each claim should have an owner and a reason to exist. When adding a new mapper, evaluate recipients, token types, byte impact, and source write permissions rather than merely checking whether the claim appeared.

A tracking register can include:

```text
Client or client group
Audience and target APIs
Approved claim catalog
Mapper/scope sources
Size budget across request path
Measurements across representative subjects
Review cadence and accountable party
```

Tracking aggregate metrics—such as size distributions per client or flow—detects bloat early. Logging raw tokens or personal identifiers into every metric is unnecessary for this.

When editing shared scopes, review linked clients. When an application retires a claim, remove unused configuration and address stored copies per policy.

## 21. Common mistakes

| Mistake | Correction |
|---|---|
| Signed JWT means payload is confidential | Minimize data and protect token storage |
| Emit all attributes so applications can pick what they want | Establish minimal contracts per recipient |
| Optimize only JSON character count | Measure UTF-8 bytes and encoded token size |
| Raise every header limit instead of reviewing claims | Remove excess data and test full path |
| Shorten group paths into colliding names | Preserve unambiguous IDs or design replacement contracts |
| Remove role and fail open when claim is missing | Preserve deny-by-default when conditions are unmet |
| Optional means data cannot be requested outside the UI | Control associations, permissions, and actual policies |
| Lightweight tokens need no API changes | Update verification, data lookup, and backchannel availability handling |
| Removing mapper erases old data | Handle old tokens and app copies separately |
| Shrink tokens by weakening algorithms without review | Maintain security requirements and algorithm compatibility |

## 22. Self-assessment questions

1. What does a JWT signature protect, and what does it fail to protect regarding personal data?
2. Why can roles and groups also be data that requires restriction?
3. Which claims does an API need for verification and authorization, compared to UI display data?
4. At which layer do Full Scope Allowed and role scope mappings shrink tokens?
5. Why can full group paths grow large, yet why should they not be truncated arbitrarily?
6. What must be measured to determine whether a token exceeds request-path limits?
7. What operational requirements are introduced by moving profile data to UserInfo or a lookup API?
8. When should fast-changing data be checked outside self-contained tokens?
9. Why does a smaller newly issued token not prove old data has been deleted?
10. Which subjects and scope combinations belong in a test suite to avoid generalizing from a tiny token?

Token minimization starts from data purpose, not just byte counts. Keep claims needed for verification and authorization, strip unrelated data, emit to the right targets, and measure along real network paths. Lean, clearly contracted tokens shrink exposure and simplify operations while preserving every condition needed to deny invalid access.
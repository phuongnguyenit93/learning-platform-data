# Token, Key, and Schema Migration

A running API typically has multiple components depending simultaneously on a security contract: mobile apps hold refresh tokens, gateways verify access tokens, microservices read claims, background jobs consume messages, databases store state, and partners integrate against a published schema. When changing a token format, signing key, or schema, a change in one component can cause another component to reject requests, misinterpret permissions, or continue accepting legacy credentials.

Safe migration is the process of transitioning from an old state to a new state while maintaining control over compatibility, access permissions, and rollback capability. It should not be treated merely as changing a version in a URL or deploying new code. You must simultaneously manage **issuers/consumers, token and key lifecycles, API/database/event schemas, legacy support windows, and evidence that no valid consumers still depend on the old contract**.

For example, suppose a system rotates a JWT signing key from `key-2025` to `key-2026`, changes the `roles` claim to `permissions`, and renames the response field `customerName` to `displayName`. If rolled out all at once, the gateway may reject new tokens, a service may not understand the new claim, and old mobile apps may fail to parse the response. A migration plan must deploy reading capability first, switch issuance afterward, measure usage, and only remove the old contract once consumer migration is verified.

## 1. Principles of Safe Migration

A secure migration must preserve three properties throughout the process:

- **Permission correctness:** new tokens/schemas must not unintentionally expand privileges; old tokens must not remain valid longer than policy permits.
- **Bounded compatibility:** legacy consumers get a clear transition period, but acceptance of old formats does not persist indefinitely.
- **Observability and recoverability:** know who still uses the old version, where errors occur, whether rollback is safe, and what criteria allow closing the migration.

Practical principles:

1. Inventory producers, consumers, API clients, resource servers, gateways, jobs, and partners before making changes.
2. Define old/new contracts and classify changes as compatible or breaking.
3. Prefer deploying the ability to read/accept the new format before starting to issue/emit the new format.
4. Use a bounded overlap phase with an end date and tracking metrics.
5. Never relax validation or authorization just to make a migration “go through.”
6. Separate routine migrations from key/token compromise response; compromises require emergency revocation, never retaining old keys for compatibility.
7. Remove old formats only after obtaining evidence that valid consumers no longer depend on them.
8. Test rollback and forward-fix paths before deploying to production.

### 1.1. Distinguishing Compatibility from Safe Acceptance

A consumer may be able to parse both old and new schemas yet still process permissions incorrectly. For example, a new service accepts both `role=ADMIN` and `permissions=[...]`; if the old claim takes precedence or is interpreted more broadly, the migration can create privilege escalation.

Technical compatibility does not equal security compatibility. Every fallback must have clear semantics, be tested by principal/action/resource, and have an expiration date.

### 1.2. Avoid Changing Multiple Independent Contracts in One Uncontrolled Batch

Changing the token issuer, signing algorithm, claim names, API responses, and database schema in a single rollout makes root-cause analysis difficult when failures occur. When possible, split into smaller steps with separate checkpoints. If coordination is mandatory, document dependency order and completion criteria for each part.

## 2. Pre-Migration Inventory

Before modifying tokens, keys, or schemas, build an inventory of where contracts are issued, consumed, and validated.

| Component | What to Identify | Example |
|---|---|---|
| Token issuer | Issuer, audience, signing algorithm, key source, claim profile | Authorization server issuing JWTs for `orders-api` |
| Token consumer | Which services verify tokens, introspect, or read claims | Gateway, `orders-api`, `billing-worker` |
| Client | App version, grant type, token storage, and refresh behavior | Mobile app v3 using refresh token rotation |
| Signing key | `kid`, key type, algorithm, private key storage, JWKS cache | RSA key in KMS, public key via JWKS |
| API schema | OpenAPI version, request/response fields, enums, and error contracts | `/v1/orders` returns `customerName` |
| Database | Columns, indexes, constraints, triggers, and data needing backfill | `customer_name` renamed to `display_name` |
| Event/message | Producer, consumer groups, schema registry, and retention | `OrderCreated` processed by analytics and billing |
| External partner | Owner, contact, version, traffic, and support window | Partner calling API via client credentials |

Do not look only in source code. Consumers may be released mobile apps, cron jobs, partner webhooks, or rarely used services. Use logs/metrics and confirm with owners to catch consumers not visible in the current repository.

### 2.1. Mapping Dependencies and Owners

Every old contract needs an owner and a consumer list. Example:

| Old Contract | Producer | Consumer | Owner | Exit Criteria |
|---|---|---|---|---|
| JWT claim `roles` | Identity service | Gateway, account API | Identity team | No tokens/consumers using old claim |
| Signing key `key-2025` | Authorization server | All JWT validators | Security platform | Last token expired and caches refreshed |
| Response field `customerName` | Orders API | Web v1, mobile v2, partner A | Orders team | Old field/version traffic is 0 within support window |
| Event schema v1 | Order producer | Billing worker v1 | Event platform | Consumers read schema v2 and v1 backlog drained |

If the owner or consumers are unknown, do not remove the old contract yet. Use an observation phase, contact owners, and set a migration deadline rather than preserving compatibility indefinitely.

## 3. Access Token and Claim Migration

Tokens are credentials, so changes to format or claims must be treated as security changes. Determine which issuer issues old tokens, which key signs them, which audience they target, and which claims services rely on for authorization decisions.

### 3.1. Defining Old and New Token Profiles

A token profile should specify at minimum:

- `iss`: trusted issuer.
- `aud`: resource server or API group allowed to accept the token.
- `sub`: stable subject identifier per issuer.
- `exp`, `iat`, `nbf`: lifetime and validity window.
- `scope` or permission claims: permitted action scope.
- `jti`: token identifier if the system requires revocation or auditing.
- `kid` and `alg` in the protected header: key identifier and algorithm used.
- System-specific claims: tenant, client, authentication context, or token type.

Example of two profiles:

```json
{
  "iss": "https://identity.example.com",
  "aud": "orders-api",
  "sub": "user-42",
  "roles": ["ORDER_MANAGER"],
  "exp": 1795005000
}
```

```json
{
  "iss": "https://identity.example.com",
  "aud": "orders-api",
  "sub": "user-42",
  "permissions": ["order:read", "order:update"],
  "token_profile": "access-v2",
  "exp": 1795005000
}
```

These examples are illustrative. `roles` and `permissions` are not necessarily equivalent. Define an explicit mapping, especially for broad roles, inherited roles, or tenant/object-scoped permissions.

### 3.2. Never Derive Permissions from Unverified Tokens

JWT headers and payloads are merely readable data prior to verification. Never use unverified `kid`, `iss`, `alg`, `roles`, or `permissions` to grant access or fetch arbitrary key sources.

A validation flow should:

1. Parse token structure within size and format limits.
2. Select a key from the configured trust configuration/JWKS endpoint; `kid` only selects within the trusted key set.
3. Permit only algorithms configured for that issuer/token profile; verify matching key type and algorithm.
4. Verify the signature.
5. Verify `iss`, `aud`, `exp`, `nbf`, and required claims.
6. Determine token profile/version from verified claims.
7. Map old/new claims to internal permissions using explicit rules.
8. Perform authorization on action, object, tenant, and context.

Never read arbitrary `jku` or `x5u` headers from a token to fetch keys from a token-controlled URL. That turns token validation into SSRF or lets an attacker supply a forged key. Never accept `alg=none`, algorithm confusion, or fall back to weak algorithms simply because old tokens previously used another configuration.

### 3.3. Dual Validation During Transition

When supporting both token profile v1 and v2, the resource server can temporarily verify both. However, it must distinguish the profile only after signature verification and apply separate rules for each profile.

```pseudo
verified = verifySignatureWithConfiguredIssuerKeys(rawToken)
claims = verifyStandardClaims(verified)

if claims.token_profile == "access-v2":
    principal = mapV2Permissions(claims.permissions)
else if isApprovedLegacyProfile(claims):
    principal = mapLegacyRolesToPermissions(claims.roles)
else:
    rejectToken

authorize(principal, action, resource, context)
```

`isApprovedLegacyProfile` must rely on issuer, audience, lifetime, claim contract, and defined policy; never accept an old token merely because its payload contains a `roles` field. The legacy mapping must not grant broader permissions than the old policy and must have regression tests.

Dual validation requires:

- An allowlist of accepted issuers/audiences and profiles.
- Start date, overlap duration, and cutoff date for rejecting v1.
- Metrics by token profile/issuer to track what consumers still use.
- A plan to revoke refresh tokens or force re-authentication when needed.
- Tests for tokens with missing claims, wrong claim types, duplicate claims, or conflicting claims.

Do not maintain a v1 fallback indefinitely. If old tokens are no longer issued yet can remain valid for a long period, use maximum `exp`, refresh policies, and deadlines to determine when the old validator can be removed.

### 3.4. Changing Issuer, Subject, Audience, or Scopes

These changes can break security boundaries:

- **Issuer (`iss`):** migrating issuers requires explicit trust configuration for both new and old issuers during overlap. Never accept all issuers or skip issuer validation.
- **Subject (`sub`):** if changing subject format, ensure stable mapping and avoid collisions across two issuers. `sub` should not be treated as an email address if emails can change.
- **Audience (`aud`):** tokens intended for API A are not automatically valid for API B. When splitting services, issue tokens with the right audience or use token exchange; never widen audience system-wide just to make migration easier.
- **Scope/permission:** mappings must preserve least privilege. Never turn `orders.read` into `orders:*` as a compatibility shortcut.
- **Tenant claim:** verify the origin and tenant relationship; never trust a client-supplied tenant ID to override a verified claim.
- **Authentication context:** if `acr`/`amr` claims change, step-up policies must understand the new issuer's semantics accurately.

### 3.5. Refresh Tokens and Token Families During Migration

Refresh tokens are typically stored in the authorization server or issued as opaque credentials. Do not decode and transform old refresh tokens into new tokens manually unless the server has a secure migration mechanism.

Options:

- Continue accepting old refresh tokens for a limited period and issue access/refresh tokens under the new profile on the next refresh.
- Revoke old token families and require users to re-authenticate if credential changes or risk warrant it.
- Force re-authentication for clients/tenants whose tokens cannot be safely migrated.
- Issue new tokens by client version and stop issuing old tokens before removing the old validator.

If refresh token rotation is used, preserve reuse detection controls during migration. Do not accept reused tokens merely because two client versions coexist. If compromise is suspected, prioritize revocation and re-authentication over maintaining overlap for compatibility.

## 4. Signing Key Rotation and Migration

Signing keys used to sign tokens are part of the trust chain. Rotating keys requires coordination across the issuer, JWKS publisher, gateway, resource servers, caches, and offline-verifying consumers.

### 4.1. Scheduled Rotation with Overlap

A standard process:

1. Generate a new key in KMS/HSM or controlled key storage; assign a unique `kid`.
2. Publish the new public key in JWKS before using the new private key to sign tokens.
3. Wait for verifiers to refresh JWKS or ensure the new key has propagated to all consumers.
4. Switch the issuer to sign new tokens with the new key.
5. During the overlap window, verifiers accept both old and new public keys, strictly scoped by configured issuer, algorithm, and profile.
6. Wait until the last token signed with the old key expires, plus clock skew and calculated cache/JWKS propagation time.
7. Verify no valid tokens/consumers still use the old key, then remove the old public key from JWKS and trust configuration.
8. Store audit metadata for the key rotation; handle the old private key per retention/destruction procedures.

```mermaid
flowchart TD
    A[Create new key and new kid] --> B[Publish public key to JWKS]
    B --> C[Verifiers refresh and receive new key]
    C --> D[Issuer starts signing with new key]
    D --> E[Accept old + new keys during overlap]
    E --> F[Old tokens expire + cache/clock-skew window]
    F --> G[Verify no consumers still use old key]
    G --> H[Remove old public key and close migration]
```

Never start signing with the new key before verifiers can fetch the corresponding public key. Conversely, never remove the old key from JWKS immediately upon starting to sign with the new key if valid old tokens still need verification.

### 4.2. Calculating the Overlap Window

The overlap duration should account for:

- Issuance time of the last token signed with the old key.
- Maximum accepted access token lifetime.
- Allowed clock skew between issuer and resource servers.
- JWKS cache TTL, CDN/cache propagation, and verifier key refresh schedules.
- Duration of in-flight requests or jobs that may hold tokens.
- Offline or infrequently active consumers.

A common operational estimate is retaining the old public key at least until the last token signed with it expires, plus clock skew and necessary propagation/cache time. Verify with metrics and testing; do not pick an arbitrary number as a default for every system.

### 4.3. `kid` and JWKS Validation

`kid` is a key identifier in the JOSE header. It helps verifiers pick a key from a trusted key set, but does not prove the key itself is trustworthy. Verifiers must:

- Fetch JWKS only from configured issuers/URLs or verified metadata.
- Select keys matching `kid`, `kty`, `use`/`key_ops`, and algorithm policy.
- Handle missing `kid` safely: perform a rate-limited JWKS refresh, then reject if the key is still absent.
- Never fetch key URLs specified arbitrarily by a token.
- Never fall back to another key when `kid` does not match.
- Cache JWKS with clear TTL and refresh strategy, preventing attackers from sending unlimited random `kid` values to trigger a refresh storm.
- Scope key sets per issuer/tenant trust boundary; never mix keys across issuers without distinction.

### 4.4. Emergency Rotation When a Private Key Is Compromised

Key compromise differs from scheduled rotation. If a private signing key is leaked, attackers can forge tokens. Do not keep a compromised key in overlap simply to let old tokens continue working.

Responses may include:

1. Immediately stop signing with the compromised key.
2. Remove the key from the trusted key set or signal revocation via verifier-supported mechanisms.
3. Force JWKS refresh/cache invalidation; do not wait for normal TTL if active purging is possible.
4. Evaluate revoking tokens/sessions signed during the exposure window using denylists, introspection, or token versions.
5. Provision a new key from KMS/HSM and verify the trust chain before resuming signing.
6. Audit token issuance and accepted requests during the compromise window.
7. Notify owners/clients and handle re-authentication based on impact.

Emergency rotation may cause valid old tokens to be rejected and trigger widespread re-logins. This impact may be necessary to stop forged tokens. Scope decisions must be coordinated by incident response/security owners.

### 4.5. Separating Signing Keys from TLS Keys

TLS certificates/private keys authenticate endpoints or workloads during the TLS handshake; JWT signing keys sign tokens. Do not reuse the same key pair across both purposes without an explicit cryptographic design and profile. Rotating a TLS certificate does not automatically rotate a JWT signing key, and vice versa.

## 5. API Schema and Contract Migration

A schema is the contract between producer and consumer. Changing responses, requests, enums, nullability, or semantics can break clients or introduce vulnerabilities if consumers misinterpret values.

### 5.1. Classifying Changes

| Change | Typical Compatibility | Risks to Check |
|---|---|---|
| Adding an optional response field | Usually additive | Strict client parsers may reject unknown fields |
| Adding an optional request field | Usually additive | Old servers may ignore it; defaults may alter business behavior |
| Adding an enum value | Potentially breaking for exhaustive consumers | Clients fail to handle new values or fall into dangerous default branches |
| Removing/renaming a field | Breaking | Old consumers cannot find data |
| Changing a field type | Breaking | Parser errors or incorrect type coercion |
| Changing `null` to omitted or vice versa | Potentially breaking | Different semantics and validation behavior |
| Changing field units or meaning | Semantically breaking | Clients still parse yet miscalculate |
| Changing error code/status | Potentially breaking | Incorrect retries or error handling |
| Changing auth requirements/scopes | Security change | Clients lose access or receive unintended broader privileges |

“Additive” is not always safe. Clients with strict parsers may fail when a new field appears; a new enum value can crash a mobile app; an optional field with a new default can alter business behavior. You must know actual consumer behavior.

### 5.2. Add New Fields First, Migrate Consumers, Then Remove Old Fields

Example renaming `customerName` to `displayName`:

1. Server adds `displayName` while still returning `customerName` with the same semantics.
2. New clients prefer `displayName` with a temporary fallback to `customerName`.
3. Telemetry measures the share of clients/versions still reading the old field if observable.
4. Send deprecation notices and migration guides.
5. Once consumers have migrated, stop emitting the old field in a planned release.
6. After the support window, remove fallback code and the old contract.

Do not keep two fields with differing semantics without documenting it. If `displayName` is normalized differently from `customerName`, define the conversion and prevent clients from misusing values in security decisions.

### 5.3. Separating Request Schemas and Response Schemas

Request DTOs should contain only fields the client is allowed to send. Response DTOs should contain only fields the caller is allowed to read. Never share a single database entity or DTO for both directions.

For example, a profile update request must not accept fields like `tenantId`, `role`, `isAdmin`, or `accountStatus` if the client is not permitted to modify them. Adding new request fields requires mass assignment and default behavior checks. Adding response fields requires data classification and field-level authorization.

### 5.4. Unknown Fields and Enum Values

Clearly define how unknown attributes are handled:

- For requests, you can reject unknown fields to detect misbehaving clients or unsupported sensitive fields; if ignoring for forward compatibility, ensure no mass assignment or dangerous silent behavior occurs.
- For responses, consumers should handle new fields per contract; strict parsers must be tested before producers add fields.
- For enums, consumers should have a safe unknown-value handling branch, never mapping unknown values to elevated privileges or success states.

Never be so “tolerant” as to ignore security fields like `audience`, `tenant`, `approvalState`, or `permission` and continue processing under permissive defaults.

### 5.5. API Versioning

Common strategies:

- **URI versioning:** `/v1/orders`, `/v2/orders` — easy to observe and route, though it can create parallel routes.
- **Media type/header versioning:** version placed in `Accept` or content negotiation — flexible, but requires accurate tooling and cache variation.
- **Schema/contract versioning:** version tied to docs/schemas or messages — fits event-driven systems, not necessarily a URL version.

Choose a consistent strategy and document it. Never use a new API version to bypass authentication, authorization, or validation. Each version needs the same security baseline and may enforce stricter contract-specific policies.

## 6. Database Migration Using Expand–Migrate–Contract

Changing a database schema directly in a single release can break old application instances as soon as new code deploys or rolls back. The expand–migrate–contract pattern maintains parallel compatibility during transitions.

### 6.1. Expand

Extend the database compatibly:

- Add new columns as nullable or with safe defaults.
- Add new tables/indexes without affecting old code.
- Do not drop old columns or change constraints still needed by old application code.
- Deploy code able to read both old and new data without depending on backfill completion yet.

### 6.2. Migrate

Migrate data and consumers:

- Backfill data in bounded batches with checkpoints and resumability.
- If dual-write is needed, define the source of truth and handle partial failures.
- Compare counts, checksums, or invariants between old and new data.
- Switch the read path to new fields/tables using canary or feature flags.
- Monitor errors, latency, locks, replication lag, and data drift.

### 6.3. Contract

Only after all consumers have switched:

- Stop writing to old fields/tables.
- Verify no old read paths remain.
- Drop old constraints/indexes/columns as planned.
- Remove unneeded compatibility code and feature flags.
- Update documentation/schemas and migration history.

```mermaid
flowchart LR
    A[Expand: add new schema] --> B[Deploy code reading old + new]
    B --> C[Controlled backfill / dual-write]
    C --> D[Switch read path to new schema]
    D --> E[Monitor consumers and verify data]
    E --> F[Contract: stop using and drop old schema]
```

### 6.4. Dual-Write Risks

Writing two fields simultaneously does not automatically guarantee consistency. One write may succeed on the new column while failing on the old column; retries may double-write; triggers and application code may overwrite each other.

If dual-write is necessary:

- Define a single source of truth for each phase.
- Perform both writes inside the same database transaction if in the same datastore and feasible.
- Across separate datastores, use outbox/saga patterns and reconciliation instead of assuming atomicity.
- Make operations idempotent with retry handling.
- Monitor mismatches and establish a data repair process.
- Never remove old fields while mismatches remain or consumers still read old data.

### 6.5. Database Rollback Is Not Always Running a Reverse Migration

A migration can lose information during conversion, such as merging two fields or rounding numbers. After new data is written, rolled-back old code may not understand the altered data. Determine upfront whether rollback can be performed by keeping old columns, restoring backups, running a forward-fix, or briefly pausing writes.

Never run destructive migrations (dropping columns/tables, irreversible rewrites) before completing backup/restore tests, consumer inventory, and required operational approvals.

## 7. Schema Migration for Events and Messages

Events often persist in brokers or data lakes longer than the lifetime of an API request. A new consumer may need to read messages published months earlier. Therefore, event schemas require dedicated compatibility rules.

### 7.1. Producers and Consumers Can Deploy Out of Sync

For example, `OrderCreated` v1 has:

```json
{
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ord-100",
  "customerName": "An"
}
```

v2 changes the field to:

```json
{
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "orderId": "ord-100",
  "customer": {
    "displayName": "An"
  }
}
```

Consumers must know the version and parse accordingly. You can support v1/v2 for a period or emit a new event type. Do not guess the version solely from whether a field happens to be present.

### 7.2. Event Compatibility Rules

- Adding optional fields is usually more compatible than removing/retyping fields, but verify strict consumers.
- Keep semantics stable; if meaning changes, create a new version or event type.
- Consumers must handle unknown fields/values safely.
- Never reuse an old field for a new meaning.
- Retain old schemas long enough for backlogged messages, replays, and offline consumers.
- Set retention and dead-letter queue handling plans by schema version.
- Never include tokens, passwords, API secrets, or unnecessary personal data in events.

### 7.3. Schema Registries and Compatibility Modes

A schema registry can check backward, forward, or full compatibility before registering a new schema. Understand the exact compatibility mode and how the registry treats defaults, optionality, unions/enums, and field deletion. A schema passing registry checks does not prove actual consumer code handles it correctly; contract tests and integration tests are still required.

## 8. Deprecation and Sunset

Deprecation announces that an API, field, token profile, or key format is being replaced and should not be used for new integrations. Sunset is the scheduled point when the resource/version stops operating. Distinguish:

- **Deprecated:** replacement roadmap announced; still operational.
- **Sunset scheduled:** planned stop-service time announced.
- **Retired:** discontinued; requests may receive `410 Gone` or a policy-compliant response.

### 8.1. Deprecation Headers

For HTTP APIs, standard headers can be used:

- `Deprecation` per RFC 9745 to indicate the resource is deprecated.
- `Sunset` per RFC 8594 to announce when the resource is expected to stop serving requests.
- `Link` with relation `deprecation` pointing to migration documentation when appropriate.

Headers are only signals to clients; they do not automatically notify all owners or force client migration. Combine them with documentation, changelogs, developer portals, approved email/partner notices, and telemetry.

Illustrative example:

```http
HTTP/1.1 200 OK
Deprecation: @1795000000
Sunset: Wed, 31 Mar 2027 00:00:00 GMT
Link: <https://developer.example.com/migrations/orders-v1>; rel="deprecation"
```

The time values in the example only illustrate how each header is formatted; follow RFC 9745 and RFC 8594 formats strictly in implementation. Do not invent custom `X-Deprecated` headers if standard semantics and clear documentation can be used.

### 8.2. Deprecation Roadmap

A practical roadmap may include:

1. Announce the replacement version/field/token profile and rationale.
2. Provide migration guides, sample code, and sandbox/test environments.
3. Start emitting deprecation markers and collecting metrics by client/version.
4. Open the transition period, support partners, and monitor errors.
5. Send reminders before Sunset per support policy.
6. Once criteria are met, stop issuing legacy credentials/schemas and finally shut down old validators/routes.
7. Keep migration documentation and helpful error responses available after retirement.

Do not set Sunset based solely on a calendar date without inventorying consumers. Conversely, do not leave deprecation open-ended without an owner, deadline, and exit criteria.

### 8.3. Avoid Over-Exposing Information in Retired Errors

When an API version is discontinued, `410 Gone` can be returned with a migration link if consistent with public policy. If routes involve sensitive data or objects, still enforce authentication/authorization and do not reveal object existence beyond the caller's permissions.

## 9. Phased Rollout

A major migration should have checkpoints and go/no-go criteria:

| Phase | Change | Continuation Criteria |
|---|---|---|
| 0. Inventory | Collect consumers, owners, versions, and baselines | No critical dependencies lack an owner |
| 1. Prepare readers | Deploy verifiers/parsers able to read the new format | Old/new tests pass; new format not yet broadly issued |
| 2. Publish trust/schema | Publish new public keys/JWKS or schemas | All required consumers have received metadata |
| 3. Canary writers | Small group issues new tokens/schemas | Error rates, auth decisions, and business metrics stable |
| 4. Ramp up | Gradually expand producers/clients | Both old/new consumers handle cleanly; no abnormal deny spike |
| 5. Deprecate old | Stop issuing old format and announce Sunset | Legacy traffic declines as planned |
| 6. Contract | Remove old keys/schemas/validators/routes | Consumer inventory and telemetry confirm safety |

Canaries must cover diverse consumer types: browsers, mobile, partners, service-to-service, and background jobs. A canary using only a new web client does not prove old mobile apps are compatible.

## 10. Rollback and Forward Compatibility

Rollback must be designed before deployment. For some changes, reverting to old code may be unsafe if new data has been written or old credentials were revoked.

### 10.1. Questions to Answer Before Migration

- Can old code read new data?
- Could a new producer emit messages old consumers cannot understand?
- Would new tokens be rejected by old validators?
- Have old keys been deleted/revoked? Are there security reasons forbidding restoration?
- Has the database already backfilled or written data to new fields?
- Have clients cached or persisted new tokens/schemas in local storage?
- Can feature flags revert to the previous state without losing data?

### 10.2. Rollback Strategy by Migration Type

| Type | Possible Rollback/Remediation | Risk |
|---|---|---|
| Additive API response field | Turn off new field or revert producer response | New clients may already depend on the new field |
| Token claim migration | Revert issuance to old profile if old keys/issuer remain safe; or forward-fix consumers | Never restore compromised keys |
| Routine signing key rotation | Temporarily resume signing with old key if unretired and private key remains safe | Verifiers/caches may drift; never do if key is compromised |
| Emergency key rotation | Forward-fix and reissue tokens with new key | Never roll back to compromised key |
| Database expand | Keep expanded schema and roll back app if old code remains compatible | Check what data the migration already wrote |
| Database contract/drop | Usually requires restore or forward migration; not always reversible | Potential data loss and downtime |
| Event schema | Keep consumers reading both versions or replay/transform messages | Old backlogs and long replay windows |

### 10.3. Prefer Forward-Fix When Rollback Weakens Security

If a key was compromised, an old issuer is no longer trusted, or an old schema contains an authorization flaw, rolling back could return the system to a less secure state. In that case, staying on the migration path and fixing the new consumers/producers may be the right choice, though a plan to mitigate user impact is still required.

## 11. Testing Migrations

Tests must cover producers, consumers, contracts, and security behavior—not merely successful parsing.

### 11.1. Token and Key Matrix

| Scenario | Expected Outcome |
|---|---|
| Valid v1 token during overlap | Accepted per legacy policy with permissions no broader than before |
| Valid v2 token | Accepted per new profile |
| Token with untrusted `iss` | Rejected |
| Token with wrong `aud` for API | Rejected |
| Token missing `exp`/required claims | Rejected per profile |
| v1 token past support deadline | Rejected |
| Token with unknown `kid` | Rate-limited JWKS refresh, then rejected if key missing |
| Token signed with old key during overlap | Verified if key and token remain within allowed window |
| Token signed with old key after retirement | Rejected |
| JWKS unreachable | Use valid cache per policy; never trust unverified keys |
| JWT with `jku`/`x5u` pointing outside config | Do not fetch keys from that URL |
| Private key compromise | Key blocked per incident policy; no normal overlap kept |
| Old refresh token reused | Detected and token family handled per policy |

### 11.2. Schema and Database Matrix

| Scenario | Expected Outcome |
|---|---|
| Old consumer reads response with new optional field | Works per tested contract/parser |
| Strict consumer encounters new enum | Handled safely or rejected cleanly, never defaults to high privilege |
| Request sends disallowed field | Rejected/ignored per contract; no mass assignment |
| Old and new fields coexist | Clear semantics and precedence |
| Backfill re-runs | Idempotent, no duplicates or data corruption |
| Dual-write fails on one side | Mismatch detected with retry/reconciliation |
| Event consumer receives v1/v2 schema | Parsed accurately by version |
| Consumer replays old messages | Old schema still processed within retention window |
| Contract phase drops column | No old consumers/reads/writes remain; backup/restore tested |

### 11.3. Testing Deprecation and Sunset

- `Deprecation`, `Sunset`, and migration link headers are properly formatted.
- Headers appear on responses for the right resources/versions.
- Old clients receive notices and migration instructions.
- Metrics identify clients/versions still calling old endpoints.
- After Sunset, old routes are handled per published contract.
- Retired APIs still enforce authorization and do not leak out-of-scope data.

## 12. Monitoring and Migration Exit Criteria

A migration must not be considered done simply because deployment succeeded. Monitor the real state of producers and consumers.

Useful metrics:

- Ratio of v1/v2 tokens verified by issuer, client, and resource server.
- Rejected request counts by `kid`, issuer, audience, token profile, and reason code.
- JWKS refresh success/failure, cache age, unknown `kid` rate, and propagation time.
- Refresh token reuse, revocation, and re-authentication rates.
- Request ratio by API version, client version, and partner.
- Schema validation errors, unknown enums/fields, and response parse failures.
- Database backfill progress, mismatch counts, replication lag, and locks/latency.
- Event consumer lag, dead-letter counts, and message counts by schema version.
- Requests to deprecated endpoints and remaining active consumers.

Never include raw tokens, secrets, private keys, or personal data in metric labels. Use non-sensitive identifiers or aggregate groups; investigative details belong in access-controlled logs/audits.

### 12.1. Criteria for Closing a Migration

Close a migration only when appropriate criteria are met:

- Producers no longer issue old tokens/keys/schemas.
- No valid consumers use the old format within the agreed support window.
- Old tokens have expired or been revoked; old keys are retired according to risk level.
- Database/event backlogs are backfilled/drained and data invariants pass.
- Old-version traffic is 0, or only requests with identified owners and approved exceptions remain.
- Rollback/forward-fix and incident runbooks are updated.
- Compatibility code, feature flags, and legacy documentation are handled deliberately.

If old traffic from unknown sources remains, investigate before shutting down. Do not use low traffic as sole proof that no critical consumers remain.

## 13. Combined Migration Plan Example

Suppose a system needs to rotate a signing key, replace the `roles` claim with `permissions`, and change response `customerName` to `displayName`.

| Time | Issuer/Key | Resource Server | API/Schema | Criteria |
|---|---|---|---|---|
| T-14 days | Publish new public key to JWKS | Deploy verifier supporting old/new keys and v1/v2 profiles | Add `displayName`, keep `customerName` | Contract tests and key propagation pass |
| T-7 days | Verify all verifiers received new key | Canary verifies v2 tokens | New clients read `displayName` | No abnormal auth/schema errors |
| T0 | Start signing with new key and issuing v2 claims | Accept v1/v2 during overlap | Begin deprecating `customerName` | Metrics and incident owners on call |
| T+7 days | Stop issuing new v1 tokens | Monitor active v1 tokens | Monitor clients still reading old field | Legacy consumers have owners and deadlines |
| T+30 days | v1 tokens expired / old refresh families handled | Remove legacy validator if criteria met | Stop returning old field per Sunset | Old traffic is 0 or exceptions handled |
| T+35 days | Retire old key after cache/clock window | Verify new key only | Remove compatibility code | Audit confirms migration complete |

These milestones are illustrative. Actual timelines must reflect max token lifetimes, client release cycles, partner SLAs, cache TTLs, event retention, and organizational rollout capacity. If the old key is compromised, do not follow the normal overlap schedule.

## 14. Pre-Migration Checklist

- [ ] Inventory covers producers, consumers, client versions, partners, jobs, and owners.
- [ ] Old/new contracts are defined and breaking/additive changes are classified.
- [ ] Token profiles specify explicit issuer, audience, claims, algorithms, and key sources.
- [ ] Dual validation accepts only approved profiles, is time-bounded, and does not expand permissions.
- [ ] `kid` selects keys only from trusted JWKS/trust configs; never fetches keys from token-supplied URLs.
- [ ] New keys are published and received by verifiers before the issuer begins signing with them.
- [ ] Overlap accounts for token expiry, clock skew, cache TTL, and consumer propagation.
- [ ] Emergency key-compromise procedure exists separately from routine rotation.
- [ ] Request DTOs, response DTOs, and event schemas are managed separately.
- [ ] New fields are classified and reviewed for authorization, privacy, and mass assignment.
- [ ] Database uses expand–migrate–contract; backfill and dual-write have idempotency/reconciliation.
- [ ] Event consumers handle old/new versions and replays within the retention window.
- [ ] Deprecation/Sunset has an owner, migration guide, support window, and telemetry.
- [ ] Canary, rollback/forward-fix, and incident runbooks are defined.
- [ ] Test matrix covers tokens, keys, schemas, databases, events, and deprecation.
- [ ] Metrics track remaining legacy consumers and propagation lag.
- [ ] Contract/removal occurs only when evidence and exit criteria are met.

## 15. Key Principles to Remember

Token, key, and schema migrations change trust contracts across multiple producers and consumers. Inventory dependencies, define old/new profiles, deploy readers before writers, use bounded overlaps, and measure actual traffic. Never relax issuer, audience, algorithm, permission, or schema validation to mask compatibility errors.

For signing keys, publish new public keys before signing, keep old keys long enough for valid tokens and caches, then retire them. If a private key is leaked, use emergency rotation and revocation; never keep a compromised key for compatibility. For token claims, role/scope mappings must preserve least privilege, and legacy tokens need a cutoff deadline.

For schemas, add fields or tables first, migrate consumers and data, verify, and only then remove old contracts. Use expand–migrate–contract for databases; explicit versioning for events; and deprecation/Sunset with owners, notices, and metrics. Rollback must be tested beforehand, especially when new data has been written or credentials revoked.

A practical test is running old and new consumers concurrently in a test environment, issuing tokens/schemas in each version, rotating keys, replaying events, and verifying state after revocation. If the system only works by accepting every format or keeping every old key, the migration lacks a safe termination boundary.

## References

- RFC 7515 — JSON Web Signature (JWS), including JOSE headers and `kid`.
- RFC 7517 — JSON Web Key (JWK) and JWK Set (JWKS).
- RFC 7519 — JSON Web Token (JWT).
- RFC 7518 — JSON Web Algorithms (JWA).
- RFC 8414 — OAuth 2.0 Authorization Server Metadata.
- RFC 9745 — The Deprecation HTTP Response Header Field.
- RFC 8594 — The Sunset HTTP Response Header Field.
- RFC 9110 — HTTP Semantics.
- OpenAPI Specification — API contract and schema description.
- OWASP API Security Top 10 — authorization, authentication, resource consumption, and security misconfiguration.

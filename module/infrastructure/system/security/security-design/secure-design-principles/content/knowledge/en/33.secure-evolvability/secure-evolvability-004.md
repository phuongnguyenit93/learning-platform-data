# Backward Compatibility and Security

## 1. Lesson Objectives and Context

**Backward compatibility** is the ability of a newer version to continue serving older clients, data, integrations, or components within a published compatibility contract. In practice, software upgrades rarely happen simultaneously: web apps, mobile apps, microservices, message consumers, partners, and databases may run mixed versions for an extended period.

For the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module, designs must uphold least privilege, fail-safe defaults, defense in depth, fail-secure error handling, trust boundary identification, and attack surface reduction. The **Secure evolvability** chapter examines how systems can change while preserving those guarantees.

After this lesson, learners will be able to:

- Distinguish **wire/protocol, schema, behavioral, and security semantic compatibility**.
- Identify changes that "do not break the API" yet silently break authentication, authorization, cryptography, or tenant isolation policies.
- Define **security invariants** that must hold throughout upgrades.
- Design bounded backward-compatibility roadmaps featuring downgrade resistance, safe rollouts, monitoring, and deprecation plans.
- Write negative tests proving older versions cannot exploit compatibility paths to bypass authorization.

**Opening scenario:** The API `GET /api/v1/reports/{id}` previously returned reports to anyone with the `analyst` role. A new release adds a check verifying the user belongs to **the exact organization owning the report**. Worried about breaking older clients, the team keeps a branch: "If the request hits API v1, check only the role as before." The old API still works, yet an analyst can now read another organization's reports. That is **backward compatibility violating a security invariant**.

The key point: **backward compatibility does not mean preserving every legacy behavior**. A system can keep request/response shapes intact while enforcing current security policies across both old and new versions.

## 2. Which Kind of Compatibility, at Which Boundary?

Teams often speak broadly of "non-breaking changes" while referring to very different contracts.

| Compatibility Type | Question | Examples | Security Risk |
| --- | --- | --- | --- |
| Wire/protocol | Can legacy clients still send and receive messages? | HTTP paths, TLS, gRPC frames, headers | Permitting obsolete protocols/ciphers, negotiation downgrades |
| Schema/data | Can legacy payloads still be parsed? | Optional JSON fields, new enums, database columns | Parsers ignore sensitive fields; missing fields default to open permissions |
| API/behavior | Do legacy workflows still function properly? | Error codes, pagination, retries, idempotency | Keeping legacy handlers that skip permission checks |
| Semantic | Do clients interpret data values accurately? | Meaning shifts in `visibility`, `status`, `role` | Legacy clients treat unknown enums as "public" or "allowed" |
| Operational | Can we roll out/back in a mixed-version fleet? | New producers, old consumers, schema migrations | Rollbacks restore weak policies or expose data |
| Security | Do all versions still satisfy security invariants? | Tenant isolation, token validation, audits | System works functionally while violating access rules |

**An API can be JSON backward-compatible yet security-incompatible.** For instance, adding `visibility: "private"` while allowing old clients to omit the field: if the server assumes "missing visibility ⇒ public," new records may be exposed publicly. Safe compatibility typically sets a **restrictive server-side default** and keeps legacy clients within safe permission bounds.

### 2.1. Distinguishing Input vs. Output Compatibility

On requests, adding optional fields or retaining legacy fields helps old clients submit data, yet the server must still validate length, type, value, permissions, and origin. On responses, adding fields may confuse old parsers or inadvertently leak sensitive metadata.

Do not blindly apply the rule "consumers must ignore unknown fields." On **security-sensitive inputs**, unknown fields may signal a contract bug or bypass attempt; define explicit reject/ignore policies per endpoint. On **outputs**, never include secrets merely because legacy parsers ignore them.

### 2.2. Compatibility Is Not an Indefinite Promise

A compatibility contract should specify:

- **Supported versions/capabilities**, how they are identified, and how they are updated.
- **Invariant guarantees**: field names, types, behaviors, and permission/data protections.
- **Support windows** and retirement criteria; how clients are notified and migrated.
- **Security updates applied across all versions**, including auth bug fixes and retiring insecure algorithms.
- **Testing and rollout-blocking mechanisms** whenever a legacy version is found breaking invariants.

The promise "API v1 keeps working" should be understood as **valid v1 operations continue to be served under current security policies**.

## 3. Security Invariants Must Come Before Compatibility

Before editing code, write down the invariants every version and access path must uphold. For a multi-tenant reporting service:

1. **Authenticated identity:** every report read request binds to a system-verified identity or workload; `X-Client-Version` and `X-User-ID` are client-supplied data, not authority credentials.
2. **Tenant isolation:** users cannot read another tenant's reports by guessing IDs or calling legacy endpoints.
3. **Server-side authorization:** permissions are checked by principal, action, and resource at request time; never rely on legacy UIs/SDKs "hiding a button."
4. **Deny by default:** missing permission fields, unknown versions, policy engine errors, or unrecognized enums never grant access.
5. **Data confidentiality:** tokens, secret keys, and personal data never leak into responses, logs, or messages via compatibility adapters.
6. **Integrity and auditing:** permission edits, data mutations, and migrations are validated, durably evidenced, and never erased by older code paths.

A design passes only when **both API v1 and v2** satisfy the same invariants. Contracts may differ in field names or response shapes, but core authentication/authorization must never fork down to a weaker legacy policy.

### 3.1. Never Let Client-Asserted Versions Dictate Trust Levels

A client can send:

```http
GET /api/v1/reports/rpt-42 HTTP/1.1
Host: api.example.test
X-Client-Version: 1.0
X-Tenant-ID: tenant-b
```

The server may use the path/version for **format decoding and routing**, yet must extract tenant and permissions from verified tokens/sessions and resource policies. If a branch like `if clientVersion < 2 then skipTenantCheck` exists, attackers can assert version 1.0 to bypass controls.

**Rule:** version negotiation adapts interoperability; **it never grants extra permissions**.

## 4. Mechanisms That Turn Compatibility into Vulnerabilities

### 4.1. Uncontrolled Downgrades and Fallbacks

A downgrade occurs when communication is forced onto a weaker version or algorithm even though stronger options exist. This can happen in TLS/crypto, login flows, API versions, protective features, or token formats.

Failure examples:

- Server accepts weak tokens for API v1 while requiring strong tokens for API v2.
- When signature verification fails, code tries a "legacy" parser and accepts unsigned payloads.
- When a client sends `supported_features=[]`, the server disables permission checks for "legacy clients."
- System re-enables a baseline-banned cipher/control just to keep un-upgraded clients running.

**Mitigation:** maintain an allowlist of approved versions/algorithms with retirement dates; integrity-protect negotiation where required; bound and measure fallbacks; never turn parse or crypto failures into success.

**Do not invent custom cryptographic negotiation protocols.** For TLS, use maintained stacks, approved version/cipher baselines, and test supported clients. Never quietly re-enable deprecated mechanisms in production when an old client errors out.

### 4.2. "Legacy Bypass" in Authorization

A frequent bug when new policy checks live in the v2 endpoint while v1 keeps calling old data-access paths:

```text
Client v1 → /api/v1/reports → oldHandler → database
Client v2 → /api/v2/reports → newHandler → authorize → database
```

In this architecture, authorization is tied to the **interface version**, becoming optional. The fix moves enforcement into the shared domain/service layer prior to data queries, leaving v1/v2 adapters responsible solely for format translation.

### 4.3. Shifting Defaults and Enums

If legacy requests omit `visibility`, never default to `public` to "preserve old behavior" when doing so violates current policy. When an old consumer does not recognize `REQUIRES_REAUTH`, it must not treat it as `APPROVED`. Unrecognized states should default restrictively, return clear errors, and support client upgrades.

### 4.4. Mass Assignment and Divergent Parsers

Legacy adapters may bind raw JSON directly onto models containing `isAdmin`, `ownerId`, `approved`, or `tenantId`. Supporting legacy payloads never entitles clients to set server-owned fields. Use allowlisted DTOs, validate every field, and ignore or reject invalid inputs per contract.

If multiple parser layers handle duplicate JSON keys differently, signature verification might see one value while business logic reads another. Define ambiguity handling at the **entry point** and parse consistently.

### 4.5. Data Restores or Code Rollbacks That Weaken Security

If a new database holds restrictive policies, rolling back application binaries may run older code ignorant of policy fields, widening access. A rollback **must never be assumed safe** solely because the earlier release once ran cleanly. Test application–schema–policy pairs and altered data boundaries.

## 5. "Shared Secure Core, Compatibility Adapters" Architecture

A manageable implementation pattern separates:

- **Protocol adapter:** parses v1/v2 formats, validates syntax, normalizes into an internal command.
- **Identity/authorization boundary:** verifies identity, permissions, tenant scope, and resource state under current policy.
- **Domain service:** executes business logic on the validated command.
- **Response adapter:** serializes v1/v2 JSON using **field allowlists** scoped by permission and version.

```mermaid
flowchart LR
  A["Client API v1"] --> P1["Adapter v1: parse/validate"]
  B["Client API v2"] --> P2["Adapter v2: parse/validate"]
  P1 --> C["Canonical internal command"]
  P2 --> C
  C --> I["Verify identity"]
  I --> Z{"Authorization + tenant + policy"}
  Z -->|Deny| D["403/404 per policy"]
  Z -->|Allow| S["Domain service"]
  S --> F{"Permission-based field filtering"}
  F --> R1["Response v1"]
  F --> R2["Response v2"]
```

**Not every system needs the exact same layering**, yet you must prove no endpoint, queue, or job bypasses the security boundary. v1/v2 components may share one binary or separate deployments, but must enforce one consistent, versioned, tested policy.

### 5.1. Dual-Version API with Single Authorization Example

Pseudocode; function names merely illustrate design intent:

```python
def handle_report_request(http_request, api_version):
    principal = authenticate(http_request)  # validate issuer, audience, exp, signature
    report_id = parse_report_id(http_request.path, api_version)
    command = normalize_report_lookup(report_id, api_version)

    report_meta = repository.lookup_metadata(command.report_id)
    if report_meta is None:
        return safe_not_found()

    # Shared policy for ALL versions; never trust X-Client-Version/X-Tenant-ID.
    decision = policy.authorize(
        principal=principal,
        action="reports.read",
        resource=report_meta.id,
        resource_tenant=report_meta.tenant_id,
    )
    if not decision.allowed:
        return safe_denial()  # 403 or 404 per existence-disclosure policy

    report = repository.load(report_meta.id)
    safe_view = project_allowed_fields(report, decision.field_scope)

    if api_version == "v1":
        return encode_v1(safe_view)  # adapter transforms representation only
    if api_version == "v2":
        return encode_v2(safe_view)
    return unsupported_version()
```

Note: `repository.lookup_metadata` must also avoid pre-authorization leaks—returning minimal internal metadata without exposing resource names or existence before authorizing. Even if `encode_v1` drops newer fields unknown to old clients, it **must never** add data exceeding `decision.field_scope`.

### 5.2. Format Transformation Contract

| Aspect | API v1 | API v2 | Shared Invariant |
| --- | --- | --- | --- |
| Path | `/api/v1/reports/{id}` | `/api/v2/reports/{id}` | `reports.read` enforced in domain service |
| Response shape | `{ "name": "...", "rows": [] }` | `{ "title": "...", "items": [], "classification": "..." }` | Never leak fields outside permission scope |
| Missing tenant in request | Syntactically allowed | Syntactically allowed | Tenant comes from identity and resource, never client fields |
| Missing ID or unauthorized | Error per v1 contract | Error per v2 contract | Never leak cross-tenant details via error messages |
| Client requests sensitive field | Self-grant attempts ignored/rejected | Self-grant attempts ignored/rejected | Policy denies before querying/returning data |

Preserving representation compatibility must **never soften security policy**. Fixing insecure legacy behavior can be a breaking change requiring communication, migration guides, and customer support; **never keep a vulnerability merely to hit 100% compatibility**.

## 6. Safe Schema Evolution

### 6.1. Adding Fields: Optional Does Not Mean Risk-Free

Suppose v1 document creation sends:

```json
{
  "title": "Quarterly report",
  "content": "..."
}
```

v2 adds `visibility`:

```json
{
  "title": "Quarterly report",
  "content": "...",
  "visibility": "private"
}
```

If v1 omits `visibility`, the server must apply a **policy-driven safe default** (such as `private`) and enforce it across all write paths, batch imports, and migrations. Never treat omission as "consent to make public."

Sensitive fields like `ownerId`, `isApproved`, `tenantId`, and `permissions` should come from server-side policy rather than being copied straight from request payloads even when present in the model.

### 6.2. Adding Enums or Changing Interpretation

Old clients may assume states are only `ACTIVE` and `DISABLED`. When the backend adds `PENDING_REVIEW`, a `switch` statement defaulting to `return ACTIVE` creates a vulnerability. Consumers handling authorization, payments, publishing, and key lifecycles must treat unknown values **restrictively (no privileged action)** and emit diagnosable errors.

For public SDKs, document which enums are extensible. Test default branches, nulls, missing fields, integer overflows, duplicate keys, and non-canonical Unicode values.

### 6.3. Databases: Expand–Migrate–Contract

For rolling deployments, one strategy is:

1. **Expand:** add new columns/indexes/tables without breaking old apps, ensuring permission defaults are safe and constraints remain compatible.
2. **Deploy mixed-capable readers:** new app reads both old/new formats; all write paths obey shared policy.
3. **Migrate/backfill:** migrate data in batches with verification, rate limits, auditing, and idempotency. Never take records lacking owner/tenant and default them to public.
4. **Switch writers:** write the new format; check whether consumers, exports, search indexes, and audits keep up.
5. **Contract:** drop legacy paths/columns only once no supported dependencies remain; verify rollback plans.

During coexistence, "write old, read new" can lose security metadata. For example, old app writes a record missing `tenant_id`; new app **must not** assume it belongs to the querying tenant. Verify provenance or quarantine pending review.

## 7. Tokens, Sessions, and Authentication Protocols

Upgrading token formats and login flows requires special care because **every fallback path widens the authentication attack surface**.

### 7.1. JWTs or Signed Tokens

When migrating from legacy tokens to new ones, specify:

- Allowed issuers and audiences **per endpoint and environment**.
- Server-approved signing algorithms; never select verification algorithms blindly from an unverified token header.
- Verification rules for signatures, lifetimes, `nbf`, `exp`, and critical claims by token type.
- Mapping of permissions/tenants: are legacy claims trustworthy enough, or must current policies be queried?
- Cutoff date for issuing legacy tokens, maximum lifetime of issued tokens, revocation, and incident handling.

**Never** let failed verification of a new token fall back to a "permissive legacy parser" accepting unsigned tokens or missing audiences. If an old token fails baseline security checks, force refresh/re-authentication via supported flows.

### 7.2. Sessions and Outdated Clients

A mobile app un-updated for months is no reason to allow indefinite sessions. Design explicit expiration and re-login flows compatible with current MFA policies. If an old client cannot perform a required step, return an upgrade prompt error—never silently turn off MFA for that client.

For SSO, OAuth/OpenID Connect, or similar protocols, use vetted libraries and configurations, validate redirect URIs, state/nonce per flow, and token bindings; never invent bespoke workarounds solely to preserve compatibility.

### 7.3. Crypto Migration and Downgrade Resistance

When swapping cryptographic algorithms or parameters, consider **controlled reading of legacy data and re-writing in the new format**, only if legacy reads remain within acceptable risk. Distinguish **controlled legacy decryption** of stored data from **legacy network authentication** exposed to active attackers.

Never let users/attackers pick ciphers or key versions outside allowlists; avoid distinct error messages that act as an oracle for ciphertext, account, or key existence. Track key rotation schedules, remaining legacy records, and retirement milestones.

## 8. Event-Driven Systems and External Integrations

Producers and consumers rarely upgrade simultaneously. New events must keep schema compatibility without dropping data policies:

- **Old consumers:** handle unknown enums/fields restrictively; never auto-approve events bearing unrecognized status values.
- **New producers:** avoid dumping extra PII or secrets onto topics just because the new schema allows optional fields.
- **Schema registry:** validate readability across supported versions alongside **semantic security**, not merely syntax parsing.
- **Topic ACLs/workload identity:** publish/subscribe permissions must never depend on producer-declared event versions.
- **Replay/DLQ:** old events may replay under new policies; re-verify permissions when actions carry fresh side effects.

For instance, an old consumer receives `AccountStatusChanged` with `status: "SUSPENDED_PENDING_REVIEW"`. If it maps unknown enums to `ACTIVE` and triggers a payout, schema compatibility causes a dangerous failure. A safer choice refuses sensitive actions, routes the event to a designed triage queue, and alerts an owner.

Similarly, partner API changes require coordination, sandboxes, sensitive-data testing, cutover dates, and transition support for lagging partners. Sending newer fields to legacy partners is valid only after reviewing sharing scope and protection obligations.

## 9. Controlled Compatibility Rollout Process

A sound plan treats a **compatibility window** as a governed, measured, time-bound phase—not forgotten code branches left around for years.

```mermaid
flowchart TD
  A["Define security invariants and supported versions"] --> B["Threat model + compatibility matrix"]
  B --> C["Design adapters + shared policy"]
  C --> D["Test v1/v2 + negative tests"]
  D --> E{"Security gate passed?"}
  E -->|No| F["Fix and retest"]
  F --> D
  E -->|Yes| G["Canary/rolling deploy"]
  G --> H["Monitor errors, usage, denials, downgrades"]
  H --> I{"Security regression detected?"}
  I -->|Yes| J["Halt rollout + contain impact"]
  I -->|No| K["Support migration within defined window"]
  K --> L["Retire weak version"]
  J --> D
```

### 9.1. Suggested Phases

| Phase | Activities | Exit Criteria to Advance |
| --- | --- | --- |
| Inventory | Catalog active clients, SDKs, tokens, events, jobs, auth flows, and partners | Owners, usage volume, and impacted assets identified |
| Design | Define compatibility contract and security invariants | Threat model, auth/tenant/crypto review, deprecation plan |
| Prepare | Build adapters, audits, observability, and test matrix | All supported versions pass security tests |
| Canary | Enable limited traffic; observe denials and fallbacks | Zero bypasses or leaks detected; halt switch works |
| Migrate | Guide client upgrades, measure legacy usage, send sunset reminders | Legacy share hits target threshold and risks are mitigated |
| Retire | Disable weak paths, delete feature flags and legacy code, update contracts | No supported dependents remain; rollback impact reviewed |

In production, rollbacks must account for **security state**. For example, if a new release enforces tenant ownership policies, do not roll back to an old binary blind to that policy unless an independent gateway/database guard holds.

### 9.2. Feature Flags Are Not Authorization

Feature flags may gate approved formats or rollouts, yet must never serve as the sole security barrier. A flag like `enforce_authz=false` for "legacy" users creates bypass opportunities whenever targeting criteria are untrusted or misconfigured.

When rolling out a new policy gradually, define minimum **non-negotiable invariants** across all cohorts. Shadow mode helps compare decisions from a new policy engine, yet shadow denies still allow old behavior; never use it to prolong known unacceptable vulnerabilities.

## 10. Threat Modeling Across Version Boundaries

| Threat | Exploitation Path | Control | Test Evidence |
| --- | --- | --- | --- |
| API version spoofing | Attacker calls `/v1` or sets `X-Client-Version: 1` to bypass policy | Centralized authz; version selects adapter only | Same identity/resource: both v1 and v2 deny |
| Weak token fallback | Invalid token accepted by legacy parser | Allowlisted verifier, reject-on-failure | Missing/bad-signature/wrong-audience tokens always denied |
| Missing security field | Old client omits `tenantId`/`visibility` | Server derives from trusted source; restrictive defaults | Omit/null/empty never yields public access |
| Unknown enum | Old consumer treats new status as `APPROVED` | Safe unknown/default branch | New status test produces no privileged side effects |
| Mass assignment | Old JSON contains `isAdmin=true` | Allowlisted DTOs, server-owned fields | Injecting extra fields never alters role/owner |
| Legacy database rows | Old records lack owner/ACL | Verified backfill; quarantine if unclear | No cross-tenant reads when metadata is missing |
| Stale event replay | Expired event triggers new action | Policy revalidation, idempotency, TTL where applicable | Replay neither bypasses authz nor doubles effects |
| Network downgrade | Client forces weak protocol/cipher | Baseline config, restricted supported versions | Non-compliant handshakes rejected |
| Rollback security regression | Binary revert drops new rules | Schema/policy/code compatibility matrix, independent guards | Rollback drill preserves tenant isolation |
| Legacy telemetry | v1 adapter logs tokens/bodies for debugging | Redaction + allowlist + retention | Secrets absent from logs, traces, and exports |

Here, **trust boundaries** sit between client and gateway, version adapters and domain services, services and databases, producers and consumers, and new code and legacy data. Independently verify data origin, identity, and permissions at every boundary.

## 11. Compatibility Testing Must Include Negative Security Tests

Testing only "v1 client sends request, gets HTTP 200" is inadequate. Test **actions that must be denied** and **side effects that must not occur**.

### 11.1. Minimum Test Matrix

| Scenario | Client v1 | Client v2 | Security Expectation |
| --- | --- | --- | --- |
| Read permitted resource | Succeeds | Succeeds | Only fields within scope |
| Read another tenant's resource | Denied | Denied | No existence/detail disclosure beyond policy |
| Omit permission fields | Parsed per contract | Parsed per contract | Server policy still enforced |
| Client injects `role=admin` | No privilege escalation | No privilege escalation | Identity/role verified from trusted source |
| Unknown/invalid enum | Denied or safe fallback | Denied or safe fallback | Never converts to `approved`/`public` |
| Invalid signature / expired token | Unauthorized | Unauthorized | No legacy bypass |
| Policy engine unreachable | Blocks sensitive actions outside approved plan | Same as v1 | Fail securely with audit |
| Response includes new fields | No out-of-scope fields leaked | No out-of-scope fields leaked | Data minimization across differing schemas |
| Message replay | No unauthorized action triggered | Same as v1 | Revalidation and idempotency enforced |

### 11.2. Protocol and Contract Testing

Test boundary inputs: missing fields, `null`, empty strings, oversized numbers, duplicate keys, unknown enums, malformed timestamps, unsupported versions, oversized headers, and untrusted payloads.

**Consumer-driven contract tests** verify old clients/consumers can still read outputs; add **authorization/property tests** ensuring adapter swaps never alter security invariants. A strong pattern runs the exact same matrix of identities, resources, and permissions across **every supported endpoint version**.

### 11.3. Post-Rollback State Verification

Test rolling upgrades and rollbacks in staging with realistic mock data: coexisting old/new apps, expanded schemas, valid old/new tokens, and replayed events. Verify old code reading new rows does not leak data, owner fields remain intact, and denials persist after rollback.

Do not mark "pass" solely because the app did not crash. Inspect responses, writes, audit records, outbound events, caches, and telemetry contents.

## 12. Observability and Safe Deprecation Criteria

The compatibility lifecycle requires telemetry answering:

- How many requests/consumers still hit each version? Break down by route, partner, or allowed client group without logging PII.
- Are requests asking for banned versions/algorithms? Are there downgrade attempts or traffic anomalies?
- Did 401/403 rates, unknown enums, schema rejections, parser errors, or queue replays spike post-deploy?
- Does authorization ever differ between v1 and v2 for the same principal and resource?
- Could blocking legacy traffic trigger error/retry storms impacting availability?
- Are tokens, secrets, or sensitive data logged in traces on compatibility paths?

| Metric | Meaning | Action on Anomaly |
| --- | --- | --- |
| Request share by API version | Legacy dependency level | Schedule migration and owner outreach |
| Legacy auth rejections | Clients denied for invalid tokens/flows | Investigate source; avoid unconditional fallbacks |
| v1/v2 authz policy disagreement | Potential adapter bypass or semantic drift | Halt rollout and investigate immediately |
| Unrecognized schema/enum | Consumer blind to new values | Block risky side effects; upgrade consumer |
| Telemetry secret leakage checks | Data leakage on legacy path | Fix field filtering before opening traffic |
| Rollback drill pass rate | Ability to recover without losing invariants | Block rollout if rollback plan is unsafe |

A **deprecation path** needs an owner, announcement milestones, upgrade guides, support channels, pre-cutoff warnings, and retirement criteria. When a version can no longer meet the security baseline, blocking it in a controlled manner is necessary, even as a user-impacting breaking change.

Error messages should provide actionable guidance such as "App version no longer supported; please update via official channels," without exposing secrets, token verification details, or tenant data. Structured error codes help SDKs react properly, provided messages reflect actual auth/transport behavior.

## 13. Practice Exercise: Migrating Report Viewing to Tenant-Aware Authorization

**Context:** A multi-tenant platform has `/api/v1/reports/{id}`, checking the `analyst` role and fetching by `report_id`. The new `/api/v2/reports/{id}` adds tenant ownership checks and sensitive field filtering. Several partner integrations still use API v1. Product says "don't break partners."

**Prompt:**

1. Define at least three security invariants that must hold while v1 and v2 run concurrently.
2. Decide where tenant-aware authorization should run so both v1 and v2 obey it.
3. How do you handle legacy reports lacking a trustworthy `tenant_id`?
4. If a partner continues sending `X-Tenant-ID`, how should the server treat it?
5. List tests required to PASS before canarying and criteria to retire API v1.

**Reference Solution:**

1. No cross-tenant reads; no out-of-scope fields returned; requests require verified identity and fail closed when evidence is missing.
2. v1/v2 adapters only parse and map formats; the domain service enforces authn and authz across actor–action–resource–tenant prior to loading content and filtering fields.
3. Never infer tenant from client input or assign it to the querying tenant. Backfill from authoritative records; quarantine or restrict unverified rows until safely resolved.
4. Keep accepting the header syntactically or for diagnostics per policy if needed, yet **never trust it as authorization evidence**. Actual tenant comes from verified principal and resource ownership.
5. Test allow and deny across both versions, role spoofing, invalid tokens, field leakage, mass assignment, unknown schemas, mixed-version deploys, and rollbacks. Retire v1 once migration plans, usage thresholds, notices, and security baselines align; close v1 immediately if an active bypass exists.

**Design change to avoid:** adding `if api_version == "v1": bypass_tenant_authorization()`. Though it keeps legacy clients getting HTTP 200, it breaks tenant isolation and opens a legacy escalation vector.

## 14. Pre-Deployment Review Checklist

Reviewers should demand concrete evidence rather than accepting "backward compatibility is handled":

1. **Is the contract defined?** Which versions, clients, events, schemas, and tokens remain supported, and where are sunset dates?
2. **Are security invariants documented?** How are identity, authorization, tenant isolation, data classification, auditing, transport security, and fail-secure behavior defined?
3. **Is there one shared policy enforcement?** Can legacy adapters read/write directly around domain authorization?
4. **Are defaults safe?** What happens on missing fields, unknown enums, unrecognized versions, or policy engine errors?
5. **Is downgrade resistance enforced?** Can token verifiers, login flows, TLS, or fallback parsers be forced onto weaker choices?
6. **Is legacy data controlled?** Do old rows, events, caches, and tokens have sufficient ownership metadata; how are backfill and retention managed?
7. **Is mixed-version behavior tested?** Were APIs, consumers, schemas, rollouts/rollbacks, and side effects tested with versions coexisting?
8. **Are negative tests included?** Are callers spoofing version, role, tenant, ID, token, scope, or sensitive fields properly rejected?
9. **Are telemetry and ownership in place?** Are legacy usage, auth errors, policy disagreements, and retirement criteria monitored?
10. **Is there a forced-remediation plan?** Who decides to terminate compatibility when it conflicts with the security baseline, and how is it communicated?

Review outputs include a **compatibility matrix**, invariant and risk list, migration/retirement plan, v1/v2 test suite, canary evidence, and security-preserving rollback plan.

## 15. Takeaways

**Secure evolvability** is the ability to evolve software without degrading core security guarantees. Backward compatibility keeps legacy clients and systems performing **valid business operations**, never preserving weak handlers, invalid tokens, or tenant-blind authorization policies.

Apply one consistent rule: **versions determine how data is represented; security policies determine who may do what on which resources**. Protect this through narrowly scoped adapters, fail-safe defaults, centralized authorization, negative testing across all versions, rollout monitoring, and scheduled retirement of legacy mechanisms. When compatibility and security conflict, adjust or terminate the risky compatibility path while providing a transparent migration roadmap.

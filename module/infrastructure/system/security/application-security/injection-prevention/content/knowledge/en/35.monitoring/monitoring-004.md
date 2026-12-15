# LDAP filter anomaly: monitoring LDAP query anomalies to detect injection and directory abuse

## Learning objectives

After this lesson, learners will be able to:

1. Explain what an **LDAP search filter** is, distinguishing filter syntax from attribute assertion values, **Distinguished Name (DN)**, search base, scope, and controls.
2. Identify anomaly indicators such as **malformed filters, out-of-baseline operators, unusual wildcards, sudden substring searches, overly broad OR branches, excessive depth/length, rising result counts, and abnormal query latency**.
3. Distinguish **LDAP filter injection** from **legitimate overly broad/expensive LDAP queries** and **directory permission misconfigurations**.
4. Design telemetry capturing source, operation, query shape, result code, page size, duration, entry count, and request correlation **without exposing bind passwords, PII, or raw filters**.
5. Apply **RFC 4515 value escaping** and safe filter builders without misapplying DN escaping or relying on metacharacter blacklists.
6. Analyze why **`*`, `(|...)`, or `(!...)`** may be legitimate in app-owned filters yet anomalous when appearing in **user-value positions**.
7. Combine **detection**, **source-level prevention**, **least-privilege directory ACLs**, **search base/scope allowlists**, size/time budgets, and request-rate controls.
8. Build dashboard/SIEM detections with **baselines per endpoint/service identity** and handle false positives rather than treating every LDAP error as an attack.
9. Test end-to-end from HTTP input to LDAP library, directory server, response, and audit—including escaped/unescaped variants, Unicode, paging, auth failures, and nested filters.
10. Execute privacy-preserving incident investigation runbooks, avoiding sending raw filters, credentials, or PII into tickets and observability platforms.

## 1. What is an LDAP filter anomaly?

**LDAP (Lightweight Directory Access Protocol)** is commonly used to look up users, groups, devices, entitlements, and directory objects. An **LDAP search filter** is a logical expression describing entry selection criteria. Examples:

```text
(uid=alice)
(&(objectClass=person)(uid=alice))
(|(uid=alice)(mail=alice@example.test))
(&(objectClass=person)(!(accountStatus=disabled)))
```

An **LDAP filter anomaly** occurs when the **shape, data, frequency, results, or cost** of filter/search operations deviate from allowed policies or a client/service's **operational baseline**.

For example, an endpoint `GET /users?username=...` normally emits only filters shaped like:

```text
(&(objectClass=person)(uid=<escaped-username>))
```

If telemetry shows that endpoint suddenly emitting **multi-branch OR filters, leading-wildcard substring queries, searches returning thousands of entries, or rising parse errors**, investigation is warranted. Yet that is **not yet proof** of injection: code rollouts, directory schema changes, data migrations, and legitimate admin searches can also alter shapes.

**Goal of monitoring:** detect early when untrusted input influences LDAP search semantics, assess impact, respond proportionally, and supply signals to fix root causes.

Monitoring does not replace **proper filter-building APIs, schema validation, directory ACLs, and authorization**.

## 2. Context within the Injection Prevention module

Injection happens when **untrusted data** is interpreted as **syntax/commands** instead of plain data values. For LDAP searches:

```text
Input from HTTP / message / DB / job
  -> application constructs LDAP filter
  -> LDAP server parses filter syntax
  -> directory returns matching entries
```

If code **concatenates strings directly** into filters, part of the input can alter the **operators and logical structure** of the query.

However, “anomaly” is **broader than injection**. A syntactically valid filter built by trusted code with proper escaping can still:

- Scan an excessively large subtree.
- Return too many group members.
- Use substring matches that defeat indexing.
- Cause fan-out across numerous OR clauses.
- Request unnecessary sensitive attributes.
- Cause slow searches or high request repetition on endpoints.
- Read unauthorized data due to flawed directory ACLs or application authorization.

Therefore, **monitoring supports both security detection and availability/data governance**; accurate classification requires knowing **source, expected query shape, role, search base/scope, and business action**.

## 3. An LDAP search filter is not a DN or the entire search request

An LDAP search request consists of multiple components:

| Component | Example | Security significance |
|---|---|---|
| **Search base DN** | `ou=people,dc=example,dc=test` | Branch of directory tree searchable |
| **Search scope** | `BASE`, `ONELEVEL`, `SUBTREE` | Depth scope of the search |
| **Filter** | `(&(objectClass=person)(uid=alice))` | Entry matching conditions |
| **Requested attributes** | `uid`, `cn`, `mail` | Returned fields, potentially sensitive |
| **Size limit** | `50` | Maximum entries per request/server behavior |
| **Time limit** | `3s` | Server-side search time cap |
| **Controls** | Paged Results, server-side sort... | Can change query execution and cost |
| **Bind identity** | Specific service account | Directory ACLs govern permissions |
| **Referrals / dereferencing** | Per configuration | Can expand access/routing |

**An anomalous filter alone is not enough to gauge full impact.** For instance, `(objectClass=*)` under a single-entry base with `BASE` scope differs vastly from the same filter at the directory root with `SUBTREE` scope.

Similarly, a narrow-looking filter requesting secret attributes via an overprivileged service identity can expose data. Monitoring should observe the **overall search operation**, not just raw filter text.

## 4. Basic LDAP filter syntax

LDAP filter string representation is governed primarily by **RFC 4515**. Key forms:

```text
(attribute=value)                  # equality
(attribute=*)                      # attribute presence
(attribute=prefix*)                # substring
(&(condition1)(condition2))        # AND
(|(condition1)(condition2))        # OR
(!(condition))                     # NOT
(attribute>=value)                 # greater-or-equal
(attribute<=value)                 # less-or-equal
(attribute~=value)                 # approx match (server/schema-dependent)
```

There are also **extensible matches** and matching rules supported by specific directory implementations. Not every attribute permits every matching operator, and semantics depend on schema, matching rules, server, and indices.

**Important for detection:**

- `&`, `|`, `!` are **operator nodes** at defined syntactic positions.
- `*` can signify **presence/substrings**, yet it can also be a **literal character** when properly escaped in an assertion value.
- `(`, `)` are filter grouping syntax, yet can also be literal data inside values after escaping.
- Operator node counts, depth, substring counts, and broad-match patterns are useful **query shape** signals.
- An admin-console filter with multiple OR/NOT branches may be normal; a simple `uid` lookup emitting them is anomalous.

**Never build a detector saying “all filters with parentheses are attacks”**: every valid string-encoded filter uses parentheses.

## 5. RFC 4515 escaping: operator syntax vs assertion values

Special characters inside **assertion values** may require escaping:

| Value character | Escape in LDAP filter string |
|---|---|
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL (U+0000) | `\00` |

Here `\2a` is the three literal text characters backslash + `2a` in the **filter string**, representing the `*` octet as a **literal value** rather than a wildcard operator.

For example, searching for a `uid` with literal value `an*test`:

```text
(uid=an\2atest)
```

The `*` in the value is encoded per filter rules and therefore is **not** a substring wildcard.

**However:**

1. Escaping protects **values inside a filter**, not passing arbitrary attribute names, operators, or filter fragments from clients into syntax.
2. DN/RDN escaping **differs** from filter value escaping; never swap one for the other.
3. Use a proper library matching your runtime schema/filter rules rather than ad-hoc `replace` chains.
4. Never double-escape: an already escaped value changes semantics if encoded again.
5. LDAP filter escaping does not replace directory ACLs, result size/time budgets, or object-level authorization.
6. The presence of escaped octets in a filter is not inherently an anomaly: usernames, CNs, or mail attributes may legitimately contain special characters.

## 6. Examples of values with special characters that are not attacks

Display names/usernames can legitimately contain:

```text
Display name:  An (Team R&D)
Username:      r&d*ops
Department:    Platform\Infrastructure
```

If the app searches by `uid` or `cn`, a proper encoder preserves the **logical value** while escaping the representation required by the filter.

```text
Input logical value:     r&d*ops
LDAP assertion value:    r&d\2aops
Full filter:             (uid=r&d\2aops)
```

A detector hunting naively for `\2a` will falsely flag every user with a valid asterisk. Conversely, if a raw value is left unescaped and creates a wildcard in the filter, the filter shape changes **structurally**.

To cut false positives, compare:

- **Server-owned query templates** per endpoint/operation.
- Final **AST/filter structure** (if a safe parser runs in the app/adapter).
- **Segment provenance**: did operators come from code or input?
- **Result counts, duration, and scan scope** against baselines.
- **Validation/escaping outcomes** from the filter builder.

Do not retain raw usernames/passwords in telemetry just to inspect suspicious characters.

## 7. LDAP filter injection: source and sink

Anti-pattern example:

```python
# UNSAFE: username from request concatenated directly into filter syntax.
def unsafe_filter(username: str) -> str:
    return "(&(objectClass=person)(uid=" + username + "))"
```

If `username` holds syntax meaningful to the filter parser, the application can construct a filter different from the intended `uid` lookup, or produce an invalid filter. Some payloads broaden searches; others simply cause syntax errors.

**You do not need full exploit payloads** to spot the flaw. Look at the decision point:

```text
Constant prefix with uid=
  + untrusted assertion value
  + constant suffix
= filter text (prone to parser misinterpretation if value is unescaped)
```

Proactive defense is **escaping assertion values** via appropriate APIs; if clients may select query structures, constrain choices via a **typed enum/filter builder**.

Monitoring helps uncover endpoints missing proper defenses, yet **SIEM alerts must never serve as the sole injection defense**.

## 8. Python ldap3: building value-safe filters

The `ldap3` library provides `escape_filter_chars` to encode filter values. Example:

```python
from ldap3.utils.conv import escape_filter_chars


def user_lookup_filter(username: str) -> str:
    if not isinstance(username, str):
        raise TypeError("username must be a string")
    if len(username) < 1 or len(username) > 128:
        raise ValueError("username out of allowed bounds")

    safe_value = escape_filter_chars(username)
    return f"(&(objectClass=person)(uid={safe_value}))"
```

Notes:

- The `&` operator, equality assertion, and `uid` attribute are **static server-owned source**.
- Only the **assertion value** is escaped. It cannot introduce new operators.
- `username` is untrusted input, yet having asterisks/parentheses is no reason to reject it if business rules permit.
- Length 128 is an **example contract**; real limits depend on directory schema.
- Never pass a client-supplied **filter fragment** into `escape_filter_chars` or let clients dictate the filter AST.
- `escape_filter_chars` is not a DN-escaping API. When constructing DNs/RDNs, use helpers following **DN grammar**.
- Libraries/runtimes change across versions; pin dependencies and run integration tests against an authorized test directory.

**Never use bind identity usernames/passwords as search filter input**, and never log credentials on exceptions.

## 9. What does filter structure allow us to detect?

An illustrative AST representation:

```text
AND
├─ equality(objectClass, "person")
└─ equality(uid, "<user-value>")
```

Structural metrics extractable **without storing assertion values**:

- `operatorTypes`: AND, OR, NOT, equality, presence, substring, range, extensible.
- `maxDepth`: nesting depth of boolean operators.
- `nodeCount`: total filter nodes.
- `orBranchCount`: number of OR branches.
- `attributeNames` allowlisted/grouped by schema, avoiding raw client-supplied names if sensitive.
- `presenceCount`: number of presence checks `(attr=*)`.
- `substringCount` and `leadingWildcardCount`.
- `filterByteLength` and policy-defined `estimatedCostClass`.
- `shapeId`: normalized identifier for an approved template.
- `builderValidationOutcome`: accepted/rejected/unsupported.
- `escapeApplied` or builder mode, recorded by the server rather than guessed from text.

If parsing filters into ASTs, ensure the **standalone parser enforces resource limits**. Never build an unbounded AST analyzer parsing megabyte-long filters and creating a DoS in the monitoring pipeline itself.

**Do not normalize by stripping everything inside parentheses**: doing so erases real operators and blinds detectors to critical structural shifts.

## 10. Identifying anomaly classes instead of a single rule

Anomalies can be grouped into four categories:

| Class | Signals | Question to answer |
|---|---|---|
| **Syntax** | Malformed filter, improper escape, parse error | Did input leak into filter grammar? |
| **Structural** | Unexpected OR/NOT, wildcards, depth, node count | Did filter deviate from approved query template? |
| **Behavioral** | Abnormal result count, latency, resource use, paging | Is the query scanning/fanning out broadly or abusive? |
| **Contextual** | Search base/scope/attributes/role outside policy | Is the caller exercising directory capabilities beyond authority? |

**Do not treat these four classes as equivalent.** A malformed filter usually just triggers a directory protocol error without proving a data leak. A syntactically valid filter missing tenant/OU restrictions can cause severe disclosure even when syntax detectors stay silent.

Before firing high-severity alerts, cross-check:

- Endpoint/service identity.
- Schema/tenant context.
- Operation type (login lookup vs admin search vs sync).
- Caller network address (if trusted ingress metadata exists).
- Recent deployments, version changes, or feature flag updates.
- Directory server result codes, matched entry counts, and latency.
- Whether protective controls actually blocked the request before LDAP.

## 11. First signal: malformed filters and parse errors

A simple lookup endpoint normally emits valid filters. If LDAP syntax errors spike right after requests carrying unusual values, that can indicate **unsafe string concatenation**.

Example category-level telemetry:

```json
{
  "event": "ldap.search.failed",
  "operationId": "users.lookupByUid",
  "filterShapeId": "person_uid_v1",
  "outcome": "invalid_filter",
  "directoryResultCategory": "filter_syntax_error",
  "requestId": "req-731"
}
```

Avoid logging:

```json
{
  "filter": "raw user-controlled LDAP filter with values",
  "username": "sensitive raw value",
  "bindPassword": "secret"
}
```

**Not every LDAP result code is a “syntax error”.** Errors can stem from schema mismatches, unsupported matching rules, ACLs, unavailable servers, referrals, or resource limits. Map codes according to the actual DB/directory driver and version rather than guessing.

False positives:

- Deployment introducing a bug in the filter builder.
- Group/OU configuration changes.
- Unicode/encoding incompatibilities.
- Clients allowed advanced search syntax unsupported by an older validator.
- Directory server version upgrades or schema modifications.

**Do not alert on a single error with minimal context** unless the operation's risk profile explicitly demands it.

## 12. Second signal: operators outside approved shapes

Suppose an API only uses the query template:

```text
(&(objectClass=person)(uid=<value>))
```

Expected shape:

```json
{
  "operationId": "users.lookupByUid",
  "shapeId": "person_uid_v1",
  "operators": ["AND", "EQUALITY", "EQUALITY"],
  "maxDepth": 2,
  "wildcardCount": 0
}
```

If the emitted filter actually contains `OR` or `NOT` nodes, it may mean:

- The application allowed input to alter syntax.
- An undocumented code path is building dynamic filters.
- A rollout modified the query template.
- An SDK/library/parser bug occurred.
- An admin query was mislabeled with the wrong operation ID.

**A better detector** compares against the **approved AST shape** per operation ID rather than checking raw HTTP values for `|` or `!`.

If the application uses a **query builder** assembling filters directly from a typed AST, the builder can emit `shapeId` and structural metrics without re-parsing raw filter strings. Telemetry emitted at the authoritative query-building layer has stronger provenance.

## 13. Third signal: wildcards, presence, and substring searches

An asterisk `*` in a filter can be:

- Presence filter: `(mail=*)`.
- Substring filter: `(cn=Ann*)` or `(cn=*Ann*)`.
- Escaped literal asterisk in an assertion value: `(uid=an\2atest)`.

**Parsed structure** determines its meaning. An admin directory search may legitimately use substrings; an exact `uid` lookup must not.

Anomalies to watch for:

1. An exact-match operation suddenly emitting presence/substring matches.
2. Leading wildcards appearing frequently on endpoints previously doing prefix searches only.
3. Wildcards/substrings per request climbing abnormally.
4. Broad queries returning many entries where clients only need a single user.
5. Small result sets paired with high latency/scan costs.
6. Batched requests firing numerous substring searches to overload the directory.
7. Poorly indexed attributes used in wildcard searches.

**Do not conclude every wildcard is injection.** A name-search UI may intentionally use substrings; assign it a **separate operation ID, budget, and baseline**.

## 14. Fourth signal: OR branching, filter depth, and node counts

A large OR filter can be valid for batch lookups:

```text
(|(uid=user-a)(uid=user-b)(uid=user-c))
```

However, if an app normally looks up one user per request, emitting many OR branches may signal **input-controlled structure** or **query amplification**.

Metrics:

- `orBranches`: OR clause count after normalization.
- `maxDepth`: nesting depth of AND/OR/NOT.
- `nodeCount`: total operator/assertion nodes.
- `filterBytes`: UTF-8 length of the filter.
- `distinctAttributes`: count of distinct attributes referenced.
- `filterTemplateId`: approved template ID.

**Depth limits alone are insufficient**: a single-level wide OR with thousands of branches still imposes heavy parse/search cost. Pair depth caps with total node and byte budgets.

For legitimate batch lookups, enforce explicit **max IDs per batch**, pagination, and quotas. Never let clients submit arbitrary LDAP filter trees simply because a UI needs multi-user lookup.

## 15. Fifth signal: result counts, scanned entries, and latency

Suspicious queries do not always throw syntax errors. An injected filter can remain syntactically valid while returning **excessive entries**; conversely, a legitimate unindexed query can also run slowly.

Operational telemetry should measure (where supported by the platform):

- `returnedEntryCount`.
- Client-side and server-side `durationMs`.
- `resultCodeCategory`.
- `timeLimitExceeded` or `sizeLimitExceeded`.
- `pageCount`/`requestedPageSize` if Paged Results are used.
- `estimatedEntriesExamined`, `searchCandidates`, `indexHit` if the directory server exposes reliable diagnostics.
- `backendQueueTimeMs` or connection-pool saturation.
- Per-operation/tenant/requestor rate and concurrency.

**Not every LDAP server exposes scanned entries, index usage, or identical diagnostic formats.** If unavailable, do not assume or fabricate metrics; rely only on genuinely instrumented measurements.

A query returning **0 entries** yet taking several seconds can still indicate an expensive scan. Conversely, an indexed search returning 1,000 entries may be an authorized batch admin use case.

## 16. Search base, scope, attributes, and controls are part of the anomaly

Filters never exist in isolation:

```text
Case A:
  base: ou=employees,dc=example,dc=test
  scope: ONELEVEL
  filter: (uid=alice)
  attributes: uid, cn
  sizeLimit: 1

Case B:
  base: dc=example,dc=test
  scope: SUBTREE
  filter: (uid=alice)
  attributes: *
  sizeLimit: large
```

The same filter carries vastly different search scope and data risk:

- `base DN` can expand from one OU to the entire directory.
- `SUBTREE` reaches deeper than `BASE` or `ONELEVEL`.
- Requesting attribute `*` asks for user attributes per protocol, though **it does not mean every attribute is always returned**; operational attributes and ACLs still apply.
- Server-side sort/VLV/paging controls can multiply backend work.
- Referral chasing can redirect searches to other directories depending on client/server policy.
- Alias dereferencing can change the traversed object set.

**Allowlist search bases/scopes/attributes per operation**, rather than only escaping filter values. Dynamic base DNs from input require DN-specific handling and authorization; search filter escaping does not protect search bases.

## 17. LDAP bind failures and search filter anomalies are not the same event

LDAP authentication typically includes a **bind** or credential check, whereas LDAP search filters locate identities/groups:

```text
Application login request
  -> service-account search for user DN
  -> user bind / credential verification per architecture
  -> group/member lookup
  -> application authorization decision
```

**Distinguish telemetry:**

| Operation | Data worth watching | What not to conclude |
|---|---|---|
| **Search** | Filter shape, base, scope, result category, latency | High result count definitely means password attack |
| **Bind** | Bind result category, rate, service/user identity category | Every bind failure is LDAP filter injection |
| **Modify/Add/Delete** | Change type, target scope, authorized actor, outcome | Escaped filters protect directory writes |
| **Compare** | Attribute/value contract, result category | Equivalent to general filter searches |
| **Group expansion** | Graph depth/fan-out, resolved memberships | Filter depth alone measures cost |

Never log bind passwords, password hashes, challenge tokens, or raw credentials. In particular, if implementations reference `userPassword` or auth attributes, keep them out of filters/telemetry.

Signals can be **combined**: an endpoint showing both filter structural anomalies and bind-error spikes in the same window deserves higher priority than either signal alone. Still, avoid attributing “injection” without dataflow proof.

## 18. Data surfaces feeding LDAP filters

Untrusted inputs extend beyond search forms:

- Usernames/emails in login, forgot-password, and directory lookups.
- User/group filters from admin dashboards.
- SCIM/REST/GraphQL gateway query parameters translated into LDAP.
- Saved searches persisted in databases.
- Group-membership rules defined by tenant admins.
- Message queue events, scheduled syncs, and automation jobs.
- CRM/HR/IdP integration fields.
- Imported CSV or LDIF metadata and provisioning payloads.
- Secondary lookups during authorization checks.
- Filter templates in plugins or runtime configs.
- LLM/agent outputs used to construct search conditions.

**Second-order anomalies** arise when input is stored first and a worker builds a filter from it days later. The query is detached from the original HTTP request; therefore telemetry should preserve **operation ID, job ID, provenance category, and request correlation** instead of logging raw filters.

Admin-created saved searches also require bounds. Being an “admin” scoped to certain searches does not grant authority to run arbitrary filters across the entire directory or read every attribute.

## 19. Monitoring architecture: from request to detection

```mermaid
flowchart TD
    A["HTTP/API/job source"] --> B["Authn + action/tenant authorization"]
    B --> C["Typed input schema / canonicalization"]
    C --> D["Approved LDAP filter builder"]
    D --> E["Query-shape & request policy check"]
    E --> F{"Policy compliant?"}
    F -- "No" --> G["Reject + safe structured security event"]
    F -- "Yes" --> H["Directory search with limits"]
    H --> I["Result code, count, duration, paging telemetry"]
    G --> J["Normalized telemetry pipeline"]
    I --> J
    J --> K["Baseline by operation/service/tenant tier"]
    K --> L{"Anomaly / threat correlation?"}
    L -- "Yes" --> M["Alert + triage + evidence review"]
    L -- "No" --> N["Metrics & trend analysis"]
```

**Architectural principle:** monitoring must never receive or retain secrets it does not need. Emit **normalized metadata** at the LDAP adapter layer after input validation, and decouple the analytics pipeline from the main request path so monitoring neither adds latency nor creates a bottleneck.

Directory **server access/audit logs** can be cross-referenced with client-side instrumentation. Do not assume the directory server automatically logs HTTP `requestId` values; design correlation at the application or use bounded timestamp/connection metadata.

## 20. Telemetry sources: application, LDAP client, server, and network

A practical architecture observes at multiple layers:

| Layer | What it sees | Limitations |
|---|---|---|
| API controller | Route/operation, authenticated principal, validation outcome | Does not inherently know final filter or directory outcome |
| LDAP adapter/filter builder | Approved shape, escaped value path, base/scope/attr allowlist | Does not know true scan cost unless server reports it |
| LDAP client wrapper | Search latency, result category, entries returned, retries, paging | Sees only what the client receives |
| Directory server | Binds, searches, result codes, backend latency/index diagnostics if enabled | Format/log levels/fields depend on server and config |
| Reverse proxy/gateway | Requests to app, rate/concurrency | Cannot see LDAP filters inside TLS or separate processes |
| Network observability | Connections, volume, timing | LDAPS/StartTLS hides payloads; never use packet capture for routine monitoring |
| SIEM/APM | Correlation, anomaly windows, trend dashboards | Data may lack provenance or be redacted |

**When LDAP runs over TLS**, off-endpoint network appliances cannot read filter payloads. Never break TLS or capture credential-bearing packets just for visibility. Prefer **instrumentation at the managed LDAP adapter/server** under data-minimization policies.

Maintain clock synchronization, schema versions, and request IDs across apps, job runners, and log collectors so correlation does not devolve into guesswork.

## 21. Safe event schema design

A **server-generated** search event:

```json
{
  "event": "ldap.search.completed",
  "schemaVersion": 1,
  "requestId": "req-3f72",
  "operationId": "identity.lookupByUid",
  "clientService": "identity-api",
  "directoryId": "corp-ldap",
  "filterShapeId": "person_uid_v1",
  "searchBaseId": "people-ou",
  "scope": "SUBTREE",
  "attributeSetId": "uid-minimal",
  "filterBytes": 49,
  "filterNodeCount": 3,
  "filterMaxDepth": 2,
  "orBranchCount": 0,
  "presenceCount": 0,
  "substringCount": 0,
  "resultCount": 1,
  "durationMs": 18,
  "resultCategory": "success",
  "policyOutcome": "allowed"
}
```

**Significance:**

- `operationId`, `filterShapeId`, `searchBaseId`, and `attributeSetId` are **IDs from a server registry**, never arbitrary client-supplied text.
- `requestId` is a sanitized/server-generated correlation identifier.
- `filterBytes`/counts measure **structure or length** without holding assertion values.
- `resultCategory` comes from library/server result mappings without raw diagnostic strings.
- `clientService` is the verified caller in the architecture.
- `policyOutcome` reflects the enforcement decision, not client intent.

If principal/tenant attachment is needed, use **pseudonymous identifiers** with access controls and retention limits. Never put emails, full names, or user DNs into high-cardinality metric labels.

**Properly JSON-encoded events do not automatically authorize broad readership**; the log store requires RBAC, tenant segmentation, and data classification.

## 22. Fields to exclude from default logs

Avoid:

```json
{
  "bindPassword": "DO_NOT_LOG",
  "authorizationHeader": "DO_NOT_LOG",
  "rawFilter": "(mail=private-user@example.test)",
  "requestBody": {
    "username": "private-user@example.test"
  },
  "userDn": "uid=private-user,ou=people,dc=example,dc=test",
  "fullReturnedEntries": [
    {"mail": "private-user@example.test"}
  ]
}
```

Even without passwords, filters can expose **emails, usernames, phone numbers, employee IDs, group names, or business secrets**.

When deep debugging is required:

1. Reproduce in an environment with synthetic data.
2. Collect structural metadata first.
3. Enable detailed logs only with approval, strict retention, and access limits.
4. Strip or mask secret fields before data leaves the trusted process.
5. Keep raw filters out of APM trace attributes by default.
6. Enforce log byte/rate budgets.
7. Never attach raw DNs/filters or IPs as unbounded metric labels.
8. Audit who reads or exports diagnostic data.

**Plain hashing of raw filters is not reliably private**: for low-entropy values (common emails/usernames), unsalted hashes fall to dictionary attacks. For correlation, prefer stable operation shape IDs; if pseudonymous subject hashes are necessary, use keyed hashing with key management and defined TTL/rotation.

## 23. Filter shape normalization without losing security signals

Normalization separates **query structure** from **private values**. Example:

```text
Input filters:
  (&(objectClass=person)(uid=alice))
  (&(objectClass=person)(uid=bob))

Canonical shape:
  AND(EQ(objectClass, <CONSTANT>), EQ(uid, <VALUE>))

Shape ID:
  person_uid_v1
```

**You do not need raw LDAP assertion values** to know both queries followed the approved template.

However, a naive canonicalizer creates blind spots:

```text
Potentially different:
  (uid=alice)              # equality
  (uid=*)                  # presence
  (uid=a*)                 # substring

Dangerous normalization:
  (uid=<ANYTHING>)
```

Replacing everything after `=` with one placeholder **hides the difference between equality, presence, and substring**. Use a parser or builder metadata that understands operator types.

Mind the **escaping stage** too: `\2a` in an assertion value is a literal asterisk and must not be collapsed with a `*` wildcard operator. Text-regex normalizers easily confuse the two.

**The security goal is not fingerprinting every raw string**, but verifying adherence to **authorized query families**.

## 24. Choosing baselines by use case

Different operations require different baselines:

| Operation | Typical filter shape | Search/limit policy |
|---|---|---|
| `identity.lookupByUid` | AND with equality `objectClass`, `uid` | Single entry, minimal attributes |
| `identity.lookupByMail` | Equality `mail`, objectClass | Few results, clear duplicate handling |
| `groups.lookupMembership` | Equality `member` or approved matching rule | Bounded results, scoped groups |
| `directory.adminSearch` | AND/OR/substrings from typed DSL | Dedicated depth/node/limit budgets |
| `sync.enumerateUsers` | Broad filter, paging | Dedicated service role, batch window |
| `login.findUser` | Exact lookup | Fast timeout, anti-enumeration |
| `reports.groupStats` | Custom designed query | Dedicated quota/report scheduling |

**Never enforce a single “max OR branches” across every operation** without understanding the workflow. A 20-ID admin batch lookup may be normal; 20 OR branches in a single password-reset lookup is anomalous.

Even with tailored baselines, every operation needs **hard safety caps** on filter bytes, time, result counts, paging, concurrency, and directory ACLs.

## 25. Hard policies and anomaly scoring play different roles

Distinguish:

**Hard policy (enforcement):**

- Never allow callers to submit raw LDAP filters.
- Select attributes, operators, search bases, and scopes from allowlists.
- Keep filter length/depth/nodes within tested bounds.
- Cap page size, result count, timeouts, and request rates within capacity.
- Restrict service roles via least-privilege directory ACLs.
- Prevent searching/reading unauthorized objects or attributes.

**Anomaly scoring (monitoring):**

- OR branch count rising above baseline.
- Search latency climbing unexpectedly for an `operationId`.
- Rising malformed filter frequency.
- Broader query result counts than normal.
- Rate/burst increases by user/tenant/service.
- Correlation with auth failures or deployment changes.

Operations violating **hard policies** must be rejected deterministically at once, not “allowed to run while waiting for a SIEM alert”. Anomaly scoring highlights cases that stay within hard bounds yet still merit investigation.

**Never let a monitoring pipeline outage fail-open the LDAP builder.** If log exporters or SIEMs go down, filter validation, authorization, and hard limits must keep enforcing.

## 26. Thresholds: illustrative numbers, not industry standards

A system might test initial thresholds such as:

```yaml
# Illustrative policy example, NOT a standard LDAP configuration.
operation: identity.lookupByUid
allowed_shape_ids:
  - person_uid_v1
filter_limits:
  max_utf8_bytes: 512
  max_depth: 4
  max_nodes: 12
  max_or_branches: 0
search:
  allowed_base_ids:
    - people-ou
  allowed_scope: SUBTREE
  max_requested_attributes: 4
  max_results: 2
  server_time_limit_seconds: 3
  client_deadline_ms: 4000
monitoring:
  invalid_filter_errors_per_5m_warning: 10
  unexpected_shapes_per_5m_critical: 3
```

These numbers are **illustrative only**; calibrate them to real directory schemas, traffic, and SLOs. `max_results: 2` in the example enables detecting duplicate identity records rather than implying every lookup wants two entries.

Sync jobs or admin searches use different thresholds. Per-tenant limits can reflect capacity and entitlements, but **never let clients self-declare their tier/budget**.

**A filter byte limit alone is insufficient**: a short filter can still dump an entire directory if scope is wide, while a long filter may be an efficient, legitimate batch query.

## 27. Python ldap3: bounded search and result projection

Illustrative wrapper performing a `uid` lookup with an escaped filter, fixed base DN, and narrow attributes:

```python
from ldap3 import SUBTREE
from ldap3.utils.conv import escape_filter_chars


class DirectoryLookupError(Exception):
    pass


def lookup_user(conn, username: str):
    if not isinstance(username, str):
        raise ValueError("username wrong type")
    if not 1 <= len(username) <= 128:
        raise ValueError("username out of bounds")

    escaped = escape_filter_chars(username)
    search_filter = (
        "(&(objectClass=person)(uid=" + escaped + "))"
    )

    # Example only: conn is an LDAP connection created by a
    # trusted connection factory with policy-compliant TLS/bind.
    try:
        ok = conn.search(
            search_base="ou=people,dc=example,dc=test",
            search_filter=search_filter,
            search_scope=SUBTREE,
            attributes=["uid", "cn"],
            size_limit=2,
            time_limit=3,
        )
    except Exception:
        # Never forward raw LDAP exceptions, filters, or credentials.
        raise DirectoryLookupError("DIRECTORY_UNAVAILABLE") from None

    if not ok:
        # Classify from safe result codes in the adapter in a real app.
        raise DirectoryLookupError("DIRECTORY_SEARCH_FAILED")

    entries = conn.entries
    if len(entries) > 1:
        # Duplicate identity needs explicit policy; never pick first blindly.
        raise DirectoryLookupError("IDENTITY_AMBIGUOUS")
    if not entries:
        return None

    entry = entries[0]
    return {
        "uid": str(entry.uid.value),
        "displayName": str(entry.cn.value),
    }
```

**Limitations and assumptions:**

1. `conn` must follow the library's concurrency pattern; avoid sharing mutable state across requests.
2. Server identity/TLS must be verified; LDAP bind credentials must never be logged.
3. `uid` and `cn` must exist in the schema/entry with valid types; production needs **DTO validation** and checks for missing/multivalued attributes.
4. `ok`/`conn.result` semantics depend on the LDAP server/client; never treat a boolean as proof of authorization.
5. `time_limit` is a server-side LDAP search limit per protocol/implementation; **client/network deadlines are still required**.
6. `size_limit` and `time_limit` cap impact but do not replace ACLs; servers can return limit-related result codes and partial results.
7. Never expose `search_filter`, raw `conn.result`, or `conn.entries` in HTTP errors or logs.
8. Never treat a valid username as proof the caller is authorized to read other entries.
9. For authentication, identity lookup and password verification must use proper mechanisms, never comparing passwords via arbitrary search filters.
10. Do not use `except Exception` to swallow programming bugs in production without bounded telemetry/error classification; the example only emphasizes **not exposing raw exceptions**.

## 28. Enforcing policy at filter construction rather than waiting for server detection

A stronger approach than regex-based detection is a **typed filter builder**:

```typescript
type LookupOperation =
  | { kind: "byUid"; uid: string }
  | { kind: "byEmail"; email: string };

type QueryTelemetry = {
  operationId: string;
  filterShapeId: string;
  searchBaseId: string;
  scope: "SUBTREE";
};

function buildDirectoryQuery(input: LookupOperation): {
  filter: string;
  meta: QueryTelemetry;
} {
  switch (input.kind) {
    case "byUid":
      return {
        filter:
          "(&(objectClass=person)(uid=" +
          escapeLdapFilterValue(input.uid) +
          "))",
        meta: {
          operationId: "identity.lookupByUid",
          filterShapeId: "person_uid_v1",
          searchBaseId: "people-ou",
          scope: "SUBTREE",
        },
      };
    case "byEmail":
      return {
        filter:
          "(&(objectClass=person)(mail=" +
          escapeLdapFilterValue(input.email) +
          "))",
        meta: {
          operationId: "identity.lookupByEmail",
          filterShapeId: "person_mail_v1",
          searchBaseId: "people-ou",
          scope: "SUBTREE",
        },
      };
  }
}
```

`escapeLdapFilterValue` is an **adapter that must be implemented using a verified LDAP filter-escaping library**, not a TypeScript built-in. In practice, also validate types/lengths and reject unsupported operation variants before the switch.

Benefits:

- Operators/attributes/base DNs do not come from clients.
- `meta` originates from the **builder** without raw assertion values.
- Detectors can compare `filterShapeId` against per-endpoint allowlists.
- An unsafe code path using a raw filter fails to emit builder metadata, exposing **bypasses in code review/instrumentation**.

However, do not allow direct calls to another LDAP API **bypassing the builder** and assume telemetry is complete. Inventory all directory clients, background jobs, and third-party SDKs.

## 29. Telemetry wrapper: separating result metrics from assertion values

Application-layer pseudocode:

```text
function monitoredSearch(requestContext, query):
    require query.meta.operationId in registry
    require query.meta.filterShapeId allowed for operationId
    require query.baseId, scope, attributes allowed
    require query.sizeLimits and timeLimits within hard policy

    started = monotonicNow()
    try:
        result = ldapClient.search(query)
        emitSafeEvent(
            operationId = query.meta.operationId,
            shapeId = query.meta.filterShapeId,
            baseId = query.meta.searchBaseId,
            resultCategory = classify(result.resultCode),
            returnedEntryCount = boundedCount(result.entries),
            durationMs = elapsed(started),
            requestId = requestContext.trustedRequestId
        )
        return validateAndAuthorizeResults(result)
    catch exception:
        emitSafeEvent(
            operationId, shapeId, baseId,
            resultCategory = classifyException(exception),
            durationMs = elapsed(started)
        )
        raise PublicDirectoryError("DIRECTORY_UNAVAILABLE")
```

**This is pseudocode**, not a specific library API. Real implementations must verify semantics for search limits, partial results, paged responses, cancellation, connection pooling, and client errors.

A **monitoring wrapper** must ensure:

- Never attach raw `exception` as a span event intending to filter later.
- Never log `str(exception)`/`repr(query)` as they can expose filters/credentials.
- Never issue extra directory queries just to “verify” an alert without authorization/cost budgets.
- Never put raw usernames or full DNs into metric labels.
- Never auto-elevate service account permissions when searches fail.
- Never let log failures trigger unbounded LDAP search retries.

## 30. Connection security: TLS and bind identity still govern impact

LDAP search filter anomaly detection does not fix connection-layer weaknesses:

- **LDAPS or StartTLS** configured with strict certificate/server-identity validation per environment.
- Never transmit bind secrets over unprotected channels when confidentiality is required by the threat model.
- LDAP clients must never accept untrusted certificates “just to make it work”.
- Service bind accounts must hold **least-privilege read permissions**, unable to read the whole directory or secrets if the API only looks up `uid`.
- Avoid shared domain admin credentials for API searches.
- Enforce credential rotation/revocation and secure secret storage.
- Control referrals and outbound directory endpoints.
- Restrict network egress to approved directory servers.
- Keep connection pooling/isolation from mixing tenant/session credentials.

Even with perfectly escaped filters and silent detectors, an overprivileged bind identity or eavesdropped connection can still leak directory data.

**Monitoring provides visibility; directory ACLs/TLS and application authorization provide prevention.**

## 31. Response minimization: valid search results must not always be disclosed

An LDAP server may return attributes the bind account can read, while the API caller is authorized to see only a subset.

For example:

```text
Directory entry:
  uid
  cn
  mail
  memberOf
  telephoneNumber
  employeeNumber

API "search users" contract:
  id
  displayName
```

An adapter should:

1. Request **only the required attributes**, never `*` out of habit.
2. Map entries into DTOs with server-owned fields.
3. Enforce tenant/group/field permissions per API policy.
4. Never return raw DNs, `memberOf`, email, or employee IDs unless permitted.
5. Never serialize raw `conn.entries` into JSON responses.
6. Never leak raw filters in public errors.
7. Apply pagination/resource limits.

**A completely normal query shape can still cause BOLA/excessive data exposure** if authorization is missing. Conversely, blocking a filter anomaly does not prove all directory attributes are properly protected.

## 32. False positives: do not define attacks by “scary characters”

Common false-positive scenarios:

- A legitimate username contains literal `*`, properly escaped to `\2a`.
- An admin group runs an approved multi-branch OR search.
- A scheduled sync job reads many pages.
- Schema updates add a membership matching rule.
- Directory growth naturally raises duration/result counts.
- An unindexed attribute causes high latency post-deploy.
- An app intentionally updates search scope/base DN.
- Support staff run wildcard searches knowing only part of a display name.
- A network outage causes many LDAP operations to time out together.
- An LDAP client upgrade alters filter serialization **without changing logical semantics**.
- A legitimate Unicode/encoding bug triggers invalid-filter categories.

To curb false positives:

1. Baseline by `operationId`/service/caller class.
2. Separate login, admin search, and sync/batch workflows.
3. Track change-calendar/schema version labels.
4. Evaluate results/latency and resource usage alongside query shape.
5. Use hard policies for things never allowed.
6. Assign owners and runbooks to each alert rule.
7. Gather feedback from security and directory operations.
8. Calibrate thresholds from real data rather than hardcoding everywhere.
9. Never auto-block users simply because their names contain parentheses.
10. Never weaken directory ACLs to “reduce false positives”.

**A good detector explains what deviated**, rather than slapping an “LDAP injection” label from a regex.

## 33. SIEM rules: combining well-founded signals

Strong alerts typically combine:

- A **simple lookup operation** emitting a filter shape outside its allowlist.
- Concurrent spikes in `invalid_filter` or `protocol_error`.
- Search base/scope outside the operation's registry.
- Result counts or query latency exceeding baselines.
- Rising request rate from the same source/principal/tenant.
- Directory ACL denials on out-of-contract attributes.

Illustrative **pseudocode** logic, not syntax for a specific SIEM vendor:

```text
RULE unexpected_ldap_lookup_shape:

WINDOW = 5 minutes
GROUP_BY = clientService, operationId

MATCH:
  event begins with "ldap.search"
  AND operationId = "identity.lookupByUid"
  AND (
       filterShapeId NOT_IN approvedShapes(operationId)
       OR policyOutcome = "rejected_shape"
       OR searchBaseId NOT_IN approvedBases(operationId)
  )

SEVERITY:
  critical if repeated attempts >= configured threshold
           AND correlated with invalid_filter errors
  warning otherwise

ACTION:
  create alert with requestId list (bounded)
  include operationId, shapeId, outcome, count
  DO NOT attach raw filter, usernames, bind secret
```

**Never auto-block the entire directory server globally** on a few alerts: that causes denial of service for authentication and business apps. Initial mitigation should target the **affected endpoint/source** via approved change processes.

For policy violations known deterministically at the builder, **reject before LDAP** and log a safe event; do not wait for thresholds to enforce.

## 34. Alerting on result counts and latency: avoiding causality traps

Example monitoring rules:

```text
For identity.lookupByUid:
  expected return = 0..1 entries
  detect returnedEntryCount > 1 (data integrity/ambiguity)
  detect p95 latency rising above operation baseline
  detect repeated timeout/size-limit errors

For directory.adminSearch:
  detect high pageCount + long duration + high result volume
  compare against admin-search baseline, not lookupByUid

For sync.enumerateUsers:
  high result volume may be expected
  detect execution outside approved schedule or job identity
```

Their limitations:

- `returnedEntryCount > 1` may be duplicate data in the directory schema rather than injection.
- `p95 latency` spikes can come from network, GC, indexing, server queues, or directory maintenance.
- Repeated requests from one user may be frontend retries.
- `sizeLimitExceeded` can indicate the server **stopped excessive results**, not that the attacker received every entry.
- Paged searches return small individual pages yet accumulate large total work; monitor `pageCount` or total work.
- A client disconnecting early does not necessarily cancel the backend LDAP search.

**Never use one global latency threshold** for all directory operations. Compare by endpoint/shape/service/capacity tier to avoid noisy alerts.

## 35. Alert severity based on potential impact

A possible triage hierarchy:

| Level | Typical conditions | Handling direction |
|---|---|---|
| **Informational** | Single schema-rejected request, not sent to LDAP | Track trends and aid developer debugging |
| **Warning** | Minor invalid-filter burst or latency uptick on one op | Check rollout/traffic/source |
| **High** | Repeated unexpected operators/shapes from public endpoint | Triage dataflow, apply scoped rate-limits/source blocks per policy |
| **Critical** | Correlated unusual shape + broad results + plausible cross-tenant read | Trigger incident process, check exposure/credentials, isolate risky path |

This is an **example framework**. A single confirmed injection yielding unauthorized data warrants urgent response even as one event; conversely, many syntactic errors do not prove malicious intent.

Signal **trustworthiness** depends on whether instrumentation can be bypassed or spoofed. Never elevate severity to “confirmed compromise” simply because a raw string looked suspicious.

## 36. Correlating with authentication without worsening user enumeration

LDAP is frequently invoked during login. Filter queries locate a DN for subsequent binding, creating **username enumeration** risks if error messages or timings diverge.

Monitoring can correlate:

- Login lookup invalid-filter anomalies.
- Bind failure spikes.
- Account lockout events per directory policy.
- Password-reset lookup frequency.
- Rate-limited login attempts.
- One client probing numerous identity selectors sequentially.

Yet safeguards are vital:

1. **Never log passwords or raw usernames** in security events.
2. Never distinguish “uid not found” vs “wrong password” externally if API policy mandates anti-enumeration.
3. Never issue extra lookups on every failed login just to verify an alert.
4. Never auto-lock accounts en masse, as attackers can craft traffic to cause lockouts.
5. Enforce ingress rate limits and anti-abuse policies.
6. Separate **credential stuffing** signals from **LDAP filter injection**; they can coexist without being the same flaw.

Comply with privacy policies on login/security telemetry, as auth behavior counts themselves can be sensitive.

## 37. LDAP matching rules and complex membership queries

Some directory engines support advanced matching rules. For instance, Active Directory environments provide a **matching rule for recursive/in-chain membership** under a specific OID, though this must not be assumed standard across every LDAP server.

Risks to monitor:

- Multi-level group membership expansion queries.
- Group nesting causing large fan-out or cycles/graph complexity.
- Matching rule or nested search logic changing with deployments.
- Query latency and returned entries spiking despite short filter strings.
- Running recursive membership lookups repeatedly per auth request.
- Bypassing caching/quotas and repeatedly querying the same expensive groups.

**There is no need to block all extensible matches.** When business logic requires recursive group resolution, assign an **approved operation ID**, allowlisted matching-rule OID, base DN/attributes, size/time budgets, deduplication, and versioned tests.

If clients can choose matching rules as raw text, that is **query structure control** requiring an allowlist, not an assertion value `escape_filter_chars` can protect.

## 38. Rate limiting and availability protection

Detectors often fire after a request completes, by which time an expensive directory search may already have run. Enforce resource guards:

- Per-principal/per-tenant/per-operation request rates.
- Concurrent LDAP searches per service worker.
- Directory server search time limits and independent client/network deadlines.
- Max page size and total page/result budgets.
- Max OR branches, filter nodes, and input string bytes.
- Allowlists for base DN, scope, attributes, and controls.
- Retry budgets and exponential backoff during directory outages.
- Circuit breakers distinguishing server errors from validation rejections.
- Queuing/backpressure to avoid unbounded connection opening.
- Limits on scheduled sync jobs and report generation.
- Per-bind-account access policies and ACLs.

**Never assume an LDAP server-side time limit** terminates all network/worker waiting cleanly, or that `sizeLimit` blocks all expensive scans. Client deadlines, cancellation, and directory quotas still require testing.

Monitoring catches **cost anomalies**, while the system must stop **resource exhaustion** at admission/execution boundaries.

## 39. Client identity, network, and directory permissions

Evaluating anomalies requires knowing who issued the request:

```text
Public API user
  -> authenticated app principal
  -> identity-service HTTP operation
  -> LDAP service bind account
  -> directory search
```

LDAP servers normally see only the **service bind account**, not the HTTP end-user identity unless delegation is designed in. A single shared bind account across tenants makes server-side audits show one actor.

Improvements:

- App telemetry records **trusted principal category/tenant scope**, without raw personal IDs in metrics.
- Directory access logs capture bind identity, connection, and search operations.
- Correlate safely via request ID/operation ID and connection/session metadata.
- Service identities hold read access only to needed OUs/attributes.
- Never use admin binds “to avoid permission issues”.
- Where multiple tenants share a directory, review ACLs/scoping per tenant.
- Never let clients control `bind DN`, base DN, or arbitrary domain controllers.
- Restrict egress to approved directory endpoints.

**A completely normal query shape can still leak data if the service bind account is overprivileged and app authorization is broken.** Monitoring does not replace directory permissions.

## 40. Code test: values with special characters must retain equality semantics

Example `pytest` for the helper in section 8:

```python
import pytest

from app.directory_filters import user_lookup_filter


@pytest.mark.parametrize(
    "username",
    [
        "alice",
        "an*ops",
        "name(with)parentheses",
        "path\\segment",
        "user with spaces",
        "người-dùng",
    ],
)
def test_filter_values_remain_data(username):
    result = user_lookup_filter(username)

    assert result.startswith("(&(objectClass=person)(uid=")
    assert result.endswith("))")

    if "*" in username:
        assert "\\2a" in result
    if "(" in username:
        assert "\\28" in result
    if ")" in username:
        assert "\\29" in result
    if "\\" in username:
        assert "\\5c" in result


def test_reject_invalid_username_type_and_length():
    with pytest.raises(TypeError):
        user_lookup_filter({"uid": "alice"})

    with pytest.raises(ValueError):
        user_lookup_filter("")

    with pytest.raises(ValueError):
        user_lookup_filter("a" * 129)
```

**Note:** String-form assertions are only preliminary checks; they do not prove the directory server interprets every Unicode octet/matching-rule behavior identically. Integration tests must run against a **test directory matching deployment schema/ACLs**, using test accounts only.

These tests also do not prove backend authorization. An escaped lookup targeting an out-of-scope OU still violates access rules if the app allows it.

## 41. Code test: telemetry contains no sensitive values

Test pseudocode for a monitored LDAP adapter:

```typescript
import { describe, it, expect, vi } from "vitest";

describe("LDAP search telemetry", () => {
  it("emits structural metadata only", async () => {
    const secretMarker = "private-user@example.test";
    const events: unknown[] = [];
    const emit = (event: unknown) => events.push(event);

    const adapter = buildMonitoredDirectoryAdapter({
      ldapClient: fakeLdapClient({ entries: [] }),
      emit,
    });

    await adapter.lookupByEmail(secretMarker, {
      requestId: "req-test-1",
      authorizedTenantId: "tenant-test",
    });

    const serialized = JSON.stringify(events);

    expect(serialized).toContain("identity.lookupByEmail");
    expect(serialized).toContain("person_mail_v1");
    expect(serialized).not.toContain(secretMarker);
    expect(serialized).not.toContain("bindPassword");
    expect(serialized).not.toContain("rawFilter");
  });

  it("does not log raw LDAP exceptions", async () => {
    const secretMarker = "SECRET_MARKER";
    const events: unknown[] = [];
    const adapter = buildMonitoredDirectoryAdapter({
      ldapClient: fakeLdapClient({
        throwError: new Error(
          "bind detail " + secretMarker
        ),
      }),
      emit: (event: unknown) => events.push(event),
    });

    await expect(
      adapter.lookupByEmail("user@example.test", {
        requestId: "req-test-2",
        authorizedTenantId: "tenant-test",
      })
    ).rejects.toThrow();

    expect(JSON.stringify(events)).not.toContain(secretMarker);
  });
});
```

`buildMonitoredDirectoryAdapter` and `fakeLdapClient` are **test abstractions to implement**, not built-in APIs of an LDAP library.

Tests should also check real HTTP responses, log sinks, and APM spans. Clean wrapper events do not guarantee global error middleware won't log raw `error.stack` or `conn.result` elsewhere.

## 42. LDAP filter anomaly testing matrix

| Case | Input/condition | Expectation |
|---|---|---|
| Valid exact lookup | `uid=alice` | Approved shape, 0/1 entry |
| Literal asterisk | Username with `*` | Escaped `\2a`, no substring shift |
| Literal parentheses | Username with `(`/`)` | Escaped `\28`/`\29` |
| Literal backslash | Username with `\` | Escaped `\5c` |
| NUL assertion value | Text containing NUL per contract | Escaped or rejected per explicit schema |
| Unicode name | Valid UTF-8 | Does not break filter parsing |
| Empty username | Empty input | Rejected before LDAP |
| Oversized username | Length exceeds schema | Rejected before LDAP |
| Wrong input type | Object/array instead of string | Rejected |
| Expected AND shape | `person_by_uid_v1` | Accepted, accurate shape event |
| Unexpected OR | Exact lookup emits OR | Hard policy reject/alert |
| Unexpected NOT | Lookup emits NOT | Reject/alert per baseline |
| Presence operator | Exact lookup turns into presence | Reject or high anomaly |
| Substring wildcard | Approved admin search | No false alert within budget |
| Leading wildcard | Expensive out-of-policy search | Cost policy/review |
| OR branching | Branch count exceeds limit | Rejected before server |
| Deep nesting | Filter depth exceeds cap | Rejected |
| Wide shallow filter | Many nodes, shallow depth | Node-count budget triggers |
| Huge filter | UTF-8 bytes exceed cap | Rejected before heavy parsing |
| Extensible match | OID outside allowlist | Rejected |
| Recursive membership | Approved matching rule, high fan-out | Limits and behavior metrics |
| Wrong Base DN | Client searches outside allowed OU | Rejected |
| Broad search scope | BASE changed to SUBTREE against policy | Rejected/alerted |
| Sensitive attributes | Request adds `userPassword`/private field | Blocked by attribute allowlist/ACL |
| LDAP bind failure | Wrong password | Not labeled LDAP injection |
| Invalid filter result | Syntax errors spike | Safe event/correlation |
| Permission denied | Directory ACL rejects | Never retries with admin bind |
| Network timeout | Directory slow | Deadline, backoff, safe error |
| Size limit | Server limit reached | Never leaks out-of-policy partial results |
| Paged search | Multiple pages | Per-operation total work cap |
| Legitimate sync job | Broad search in schedule | Dedicated baseline, quota |
| Admin batch lookup | Approved OR filter | No false positive |
| Data drift | Directory grows | Calibrate result/latency baselines |
| Index regression | Query slows after schema upgrade | Performance alert without assuming injection |
| Server upgrade | Result codes/log formats change | Mapping and regression tests |
| Client library upgrade | Escape representation changes | Semantic test, not raw string only |
| HTTP request correlation | Request ID from trusted ingress | Linked metadata without PII leakage |
| Raw filter logging | Assertion value is an email | Never logs raw filter to logs/APM |
| Metrics cardinality | Many usernames | No labels per user/filter |
| Cross-tenant object | User A looks up tenant B data | Blocked by authorization/ACL |
| Second-order saved filter | Stored input reaches worker | Validation and builder still enforce |
| Invalid filter monitor down | Telemetry exporter unavailable | Enforcement continues working |
| Search cancellation | Client disconnects | Work cancelled per platform policy |
| Alert flood | Many rejected requests | Alert grouping/backpressure |
| False-positive literal | Username has escaped `\2a` | No injection alert purely for escaping |
| Incident evidence | Logs contain safe metadata | Never exposes bind secrets/PII |
| Job status | Tenant A views sync job B | Object-level authorization |

**Unit tests verifying escaping alone do not prove the anomaly detector works**, and firing an alert does not prove the query was blocked. Test **enforcement decisions, LDAP invocation counts, server responses, telemetry, and incident workflows**.

## 43. Integration testing with an authorized directory

An integration suite can seed fake data:

```text
Base OU people:
  uid=alice        -> belongs to test-tenant-A
  uid=bob          -> belongs to test-tenant-B
  uid=an*ops       -> literal asterisk in uid (if schema allows)

Test client:
  service account allowed only to read uid/cn under granted OU

Test application operations:
  identity.lookupByUid
  directory.adminSearch
  sync.enumerateUsers
```

The suite should verify:

1. Literal `*`/`(`/`)` match via equality, not wildcard.
2. Filtering user A never returns user B when app/ACL scoping requires isolation.
3. Unknown filter fragments never reach the directory.
4. Search base/scope/attributes cannot be altered by raw HTTP inputs.
5. Result count/latency/timeouts appear in telemetry under approved categories/metrics.
6. Logs and traces contain no usernames/emails, raw filters, or bind passwords.
7. Invalid syntax/unsupported matching rules are classified safely.
8. Scheduled syncs have baselines distinct from normal lookups.
9. Paged searches enforce total-work budgets.
10. Runtime bind role lacks privileges held by admin roles.
11. Directory side effects never happen before authorization.
12. Network/TLS failures never fall back to insecure LDAP.
13. Monitoring outages never bypass filter validation.
14. Repeated anomalies generate bounded alerts without alert storms.

**Never use a production directory containing real user data for tests pushing filters to load limits.** Use isolated/staging environments, fake entries, and size/time caps.

## 44. Case study: identity lookup in a multi-tenant SaaS

A SaaS platform offers a member-lookup endpoint for document sharing:

```http
GET /api/members/search?username=alice
Authorization: Bearer [valid-token]
```

The backend queries LDAP for `uid`, `cn`, and group membership. Tenants A and B are partitioned by OU or ACL policy, yet the app uses one shared service bind account for lookups.

### 44.1. Initial design

```python
# UNSAFE: illustrates flaw points.
def search_members(conn, user_input):
    ldap_filter = (
        "(&(objectClass=person)(uid=" + user_input + "))"
    )

    conn.search(
        search_base="dc=example,dc=test",
        search_filter=ldap_filter,
        attributes=["*"],
    )

    return conn.entries
```

Flawed across multiple layers:

- `user_input` enters **filter syntax** directly.
- Search base spans the entire directory.
- No size/time limits on the call.
- Requested attributes broader than needed.
- No tenant/object authorization.
- Raw `conn.entries` can expose unneeded fields.
- No safe telemetry; errors could log `search_filter`.
- An overprivileged service bind account widens impact.
- No per-operation baseline, making it hard to tell admin searches from lookups.

### 44.2. What was observed

After a frontend update, the directory server sees rising `invalid-filter` events. Concurrently, some requests return more entries than usual and search latency rises.

**Analysis must not jump immediately to “we were exploited”.** The team must inspect:

1. Did requests actually originate from the public search endpoint?
2. Were any filter shapes other than `person_uid_v1` emitted?
3. Is the app concatenating raw input into filters?
4. Were entries returned to API clients or stopped by directory limits?
5. Do directory ACLs allow the bind account to read other tenants' OUs/attributes?
6. Did a rollout or data migration change traffic?
7. Did HTTP logs capture raw usernames/filters requiring privacy remediation?

### 44.3. Redesigned architecture

```text
Authenticated user + authorized tenant
  -> search contract: lookupByUid only
  -> typed username validation (length/type)
  -> LDAP filter assertion-value escaping
  -> fixed filter AST shape person_uid_v1
  -> approved base OU / scope / attribute set
  -> directory least-privilege bind account
  -> size/time/page/concurrency limits
  -> transform entries into minimal DTO
  -> tenant/object/field authorization
  -> safe response + safe telemetry
```

Builder output query:

```text
(&(objectClass=person)(uid=<escaped-value>))
```

The system never logs `<escaped-value>`, logging `filterShapeId=person_uid_v1` with result category and duration instead.

For tenant-specific OUs, **never concatenate raw tenant slugs into a DN**; use a server-owned tenant-to-OU registry, DN escaping where required, and strict authorization. An OU boundary does not guarantee ACL isolation if the service bind account can read sibling branches.

### 44.4. Dashboards and alerts

Dashboard by `operationId`:

- Search/success/invalid-filter/timeout rates.
- Filter shape counts.
- p50/p95/p99 latency and result count distributions.
- Rejected query policy outcomes.
- Search base/scope deviations.
- Paging/work budget utilization.
- Client/tenant tiers using pseudonymous identifiers.
- Directory server saturation.

A key alert:

```text
identity.lookupByUid
AND unexpected filterShapeId or rejected query structure
AND repeated failures within 5 minutes
=> warning/high according to correlation

If unauthorized result access is confirmed
=> incident response, do not wait another 5 minutes
```

Never automatically send raw LDAP filters or returned entries into on-call tickets.

### 44.5. Acceptance tests

- Literal `*`, `(`, `)`, `\` are escaped without changing filter operators.
- Out-of-schema usernames are rejected before LDAP.
- Lookup filter shapes never spontaneously contain `OR`/`NOT`.
- Tenant A never sees tenant B members via lookup or autocomplete.
- Bind identity lacks permission to read out-of-scope attributes.
- Search base/scope/attributes cannot be widened by clients.
- LDAP searches enforce server/client time limits and bounded results.
- Anomaly events contain no raw usernames/filters/credentials.
- Benign admin/sync searches do not false-alert within policy.
- Exception middleware returns no raw directory diagnostics.
- Directory outages never bypass validation or fall back to unencrypted LDAP.
- Regression tests run after LDAP client/server and app upgrades.

## 45. LDAP filter anomaly investigation runbook

When receiving an alert:

**Step 1 — Verify the event.** Check time window, directory/service, operation ID, source component, outcome, and whether a policy block occurred.

**Step 2 — Identify the source.** Did the event come from a login lookup, account sync, privileged admin search, or undocumented code path?

**Step 3 — Check legitimate changes.** Did a deployment, schema, index, or feature-flag migration align with the timeframe?

**Step 4 — Inspect shape.** Did operators, attributes, base DN, scope, or matching rules exceed the approved template? Initial classification does not require raw assertion values.

**Step 5 — Inspect behavior.** Do result counts, duration, pages, timeouts, `sizeLimitExceeded`, bind failures, or access-denied spikes match the anomaly?

**Step 6 — Assess exposure.** Did search results leave the backend via HTTP/GraphQL/cache/export? Which user/tenant/action actually held authorization?

**Step 7 — Confirm root cause.** Does a query builder concatenate raw input? Is an alternate LDAP wrapper/SDK bypassing the builder? Are filter escaping and DN escaping applied in their proper contexts?

**Step 8 — Mitigate.** Block unauthorized query paths, rate-limit the proper source, tighten bind account ACLs, enforce hard query limits, and roll back flawed features if needed.

**Step 9 — Determine impact.** Use authorized directory audits and response/access records to evaluate data exposure; **never assert confirmed data leakage solely from invalid-filter counts**.

**Step 10 — Remediate.** Enforce escaped assertion values, fixed query ASTs, trusted base/scope/attrs, object authorization, and size/time quotas.

**Step 11 — Test.** Run positive/negative tests against an isolated directory and confirm zero log/trace PII.

**Step 12 — Document.** Keep minimal evidence with request IDs, operation shape, outcome, timeline, owner, and remediation; apply policy-compliant retention and access limits.

If exposure of sensitive data or credentials is confirmed, coordinate incident response, key rotation/revocation, and data governance per organizational procedures.

## 46. Common misconceptions

| Misconception | Reality |
|---|---|
| “Any filter with `*` is definitely injection” | Wildcards/presence may be valid; literal asterisks may be escaped |
| “Any filter with OR is an attack” | Batch/admin filters intentionally use OR |
| “Malformed filter means directory leaked data” | It may be rejected before returning results; verify exposure |
| “No invalid-filter errors means no injection” | Injection can yield syntactically valid yet overly broad filters |
| “Regex on raw filters is enough” | Operator semantics, escaping, and context matter |
| “Escaping LDAP filter values protects base DN too” | DN/RDN have a separate escaping grammar |
| “Escaping stops users from reading arbitrary entries” | Directory ACLs and app authz are independent |
| “Bind failures are filter injection” | Binds relate to authentication, e.g., wrong passwords or outages |
| “Queries returning 0 entries consume no resources” | Unindexed scans can still be expensive |
| “Size limit stops all expensive searches” | Result caps do not equal scan-cost caps |
| “HTTP timeouts stop directory searches” | Backends/servers may keep running if cancellation isn't propagated |
| “All LDAP servers emit identical telemetry” | Diagnostics/result mappings depend on server/version |
| “TLS makes monitoring impossible” | Instrument at the client adapter or directory server |
| “You must log raw filters to detect injection” | Query-shape metadata and behavior metrics usually suffice |
| “Hashing raw usernames always anonymizes” | Low-entropy hashes are guessable without secrets/policies |
| “Admins can write arbitrary LDAP filters” | Admin capabilities still need OU/ACL/query budgets |
| “Using an admin bind account cuts down errors” | Overprivilege widens blast radius |
| “An anomaly alert proves malicious actors” | False positives come from rollouts, schemas, and normal traffic |
| “If the monitoring exporter fails, skip validation” | Hard security policies must be independent of telemetry |
| “A custom AST parser needs no bounds” | Filter parsers/analyzers themselves can be DoS targets |
| “Fixing the query builder ends monitoring” | Load, ACLs, search scopes, and regressions still need watching |
| “Once escaped, query limits aren't needed” | Valid broad searches can still cause exhaustion |
| “Omitting passwords is enough for privacy” | Filters can leak emails, uids, DNs, and group memberships |
| “All directory searches share one baseline” | Login, admin, and sync have distinct shapes and costs |

## 47. Code review checklist for LDAP filter anomaly monitoring

1. Is there a complete inventory of code paths calling LDAP search, bind, compare, modify, and sync?
2. Does every search operation have a stable `operationId` and owner?
3. Does user input enter only **RFC 4515-escaped assertion values**?
4. Do attribute names/operators/matching rules come from trusted allowlists?
5. Are raw LDAP filter strings from HTTP/queues/configs disallowed?
6. Are dynamic base DNs validated/authorized and escaped using **DN grammar** separately?
7. Do search base, scope, attribute list, and controls have per-operation contracts?
8. Are result size/time limits and independent client deadlines enforced?
9. Are filter byte/depth/node/OR-branch budgets enforced in the app where needed?
10. Are per-tenant/service rate and concurrency controls in place?
11. Does the bind account follow least-privilege directory ACLs?
12. Do connections enforce TLS and server-identity validation properly?
13. Are bind credentials, password fields, and private entries excluded from logs?
14. Are directory ACLs and object/tenant/field authorization tested?
15. Does telemetry record `filterShapeId`, operation, safe result category, latency, and returned count?
16. Is `shapeId` generated by the server builder rather than self-declared by clients?
17. Does analysis distinguish literal `\2a` from wildcard `*`?
18. Does monitoring examine search base, scope, paging, and result counts beyond filter text?
19. Are raw filters, usernames, emails, DNs, and returned entries omitted from default logs?
20. Are metric labels cardinality-bounded and PII-free?
21. Is request → LDAP client → server audit correlation achieved without leaking data?
22. Do baselines separate login lookups, admin searches, group memberships, and sync jobs?
23. Does hard enforcement keep working when monitoring/SIEM is unavailable?
24. Do alert rules explain evidence and confidence without auto-claiming “confirmed injection”?
25. Are false positives from Unicode, schema/index upgrades, and legitimate wildcard searches evaluated?
26. Are rate limits/alert grouping configured to prevent alert storms?
27. Are both malformed filters and syntactically valid broad queries tested?
28. Is end-to-end backend data exposure tested rather than parse errors alone?
29. Are exceptions tested not to leak raw filters/credentials via HTTP, logs, or APM?
30. Are LDAP bind failures separated from injection search anomalies?
31. Are expensive matching-rule/group-membership queries bounded?
32. Are connection pooling, retries, paging, referrals, and background jobs accounted for?
33. Are saved searches and queue data tested as **second-order inputs**?
34. Are data results DTO-minimized before returning from APIs?
35. Is there an on-call runbook for triage, exposure assessment, and rollback?
36. Can mitigation harden the specific endpoint/source instead of locking down the whole directory?
37. Are privacy, log ACLs, retention, and pseudonymization policies audited?
38. Are directory vendor/client upgrades tested for schema and query-shape regressions?
39. Are real precision and false-positive rates tracked after rollout?
40. Is there shared accountability across filter builders, directory ACLs, and SIEM detection?

## 48. Remember

**LDAP filter anomaly monitoring** tracks the **structure, scope, frequency, and cost** of directory searches to spot contract deviations, signs of LDAP injection, and resource abuse. Never search raw inputs solely for `*`, `(|`, or parentheses: those symbols can be **valid syntax** or **escaped literals** depending on the filter parser and use case.

Defense requires two parallel tracks:

```text
PREVENTION:
  untrusted input
    -> schema validation
    -> fixed/typed LDAP filter builder
    -> RFC 4515 value escaping
    -> trusted base DN / scope / attrs / matching-rule allowlist
    -> directory ACL + tenant/object authorization
    -> size/time/paging/rate/concurrency budgets

MONITORING:
  trusted operationId + filterShapeId
    -> safe structural query metadata
    -> result category, count, duration, rate
    -> baseline per operation/service
    -> SIEM rules + correlation + triage
    -> remediation and regression tests
```

**A malformed filter does not automatically prove a data leak; a valid filter does not automatically prove safety.** Cross-check returned data, actual privileges of both the LDAP bind account and app caller, search scope, attributes, and logs. Likewise, **anomaly detection does not replace input escaping or query authorization**; hard security policies must block at the source.

Key takeaway: **monitor query shapes without collecting secret assertion values**, pair behavioral observation with allowlisted query contracts, and use alerts to quickly pinpoint where **untrusted data is interpreted as LDAP filter syntax or permitted overly broad searches beyond authority**.

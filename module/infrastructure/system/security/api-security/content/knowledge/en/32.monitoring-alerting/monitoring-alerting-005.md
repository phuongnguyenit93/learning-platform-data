# Alerting on Schema Drift and Legacy Versions

## 1. Why Monitor Schema Drift and API Versions?

An API contract defines how clients and services exchange data: endpoints, methods, parameters, request/response schemas, errors, authentication, and operation semantics. In practice, contracts can evolve across multiple places: source code, OpenAPI/protobuf definitions, gateways, service deployments, SDKs, or released clients.

Schema drift occurs when these components no longer agree on the same data structure or meaning. Legacy versions remain in use when clients continue calling APIs that are deprecated, unsupported, or governed by outdated security policies.

Both issues directly affect API security:

- The gateway validates against an old schema while the backend service processes new or sensitive fields differently.
- The service removes a validation rule while older clients continue sending values that the system no longer validates properly.
- A response introduces a sensitive field that older clients or gateways do not expect.
- Enum values or business states change, causing older clients to misinterpret permissions or outcomes.
- Older API versions no longer receive authentication, authorization, or input validation patches.
- An old route remains publicly accessible despite being marked retired.
- Clients send invalid or spoofed versions to hit weaker code paths.
- Event producers and consumers use incompatible schemas, allowing messages to be accepted yet misinterpreted.

These issues cannot be caught merely by checking whether a deployment succeeded. You must combine pre-deploy contract diffs, post-deploy telemetry, version inventories, live traffic tracking, and impact-based alerts.

The goal is early detection of three conditions: the contract has drifted, clients are failing due to drift, or clients still depend on risky legacy versions. Alerts must identify the affected API, operation, version, and consumer, the impact level, and the next remediation step.

## 2. Distinguishing Types of Drift

Not all discrepancies represent schema drift with equal impact. Classification helps choose appropriate signals and severities:

| Drift type | Example | Risk |
|---|---|---|
| Request schema drift | Service requires a new field that older clients omit | Requests fail or clients break functionally |
| Response schema drift | Service changes a field type or drops a field | Clients fail parsing or lose data |
| Unknown field drift | Client sends fields no longer accepted by the contract | Parser mismatches, mass assignment, or silently dropped data |
| Enum/value drift | Service adds or alters status values | Older clients fall into unsafe default branches |
| Semantic drift | Field keeps its name/type while its meaning changes | Business logic bugs, wrong permissions, or wrong units |
| Validation drift | Gateway and service enforce different rules | Validation bypasses or inconsistent rejections |
| Security contract drift | Scopes, auth schemes, or object policies change | Over-broad permissions or clients using wrong credentials |
| Routing/version drift | Gateway unexpectedly routes v1 to service v2 | Clients receive incompatible semantics |
| Event schema drift | Producer and consumer use mismatched schema versions | Events rejected or processed incorrectly |
| Inventory drift | Live route has no registered contract or owner | Shadow APIs and unmanaged attack surface |

Separate **syntactic drift** (changed data shape) from **semantic drift** (changed business meaning). Contract diffs catch syntactic changes; semantic changes require code review, business tests, and runtime telemetry.

## 3. Establishing Authoritative Sources of Truth

No single source fully describes a live API. Define authoritative sources per layer:

| Source | Authoritative data | Cross-check against |
|---|---|---|
| OpenAPI / protobuf / AsyncAPI | Approved contract | Code, gateway, client SDKs |
| Schema registry | Event/message schemas and compatibility rules | Producers, consumers, topics |
| API inventory | Owner, exposure, lifecycle, versions | Gateway and runtime traffic |
| Gateway / ingress config | Live routes and policies | Contract and service deployments |
| Service deployment metadata | Build, commit, contract hash, version | Runtime requests/responses |
| Client registry / SDK releases | Client apps and supported API versions | Live traffic |
| Access logs / metrics / traces | APIs and versions actually invoked | Lifecycle and contract registry |

Each operation should carry stable identifiers such as service ID, route ID, and operation ID. Never rely solely on raw URLs because paths contain object IDs or undergo route rewrites. Attach contract version/hash, deployed build, and upstream version to pinpoint which change introduced the drift.

If a spec lacks an owner or it is unclear which spec is approved, never pick an arbitrary file as the source of truth. Flag the inventory entry as unverified, assign an owner, and treat it as an API governance gap.

## 4. Establishing a Contract Baseline Before Deployment

Record the following for every release:

- Contract version and content hash.
- Service build/commit or artifact version.
- Gateway route configuration version.
- Schema registry subject/version where applicable.
- Exposed API versions.
- Authentication/authorization policy version.
- Release timestamp and permitted client cohorts.

Example deployment metadata:

~~~json
{
  "service": "order-api",
  "build": "2026.11.18.4",
  "contractVersion": "2.3.0",
  "contractHash": "sha256:8d1f...",
  "gatewayConfigVersion": "orders-edge-142",
  "apiVersions": ["v1", "v2"],
  "deployedAt": "2026-11-18T09:30:00Z"
}
~~~

This metadata is illustrative. Compute the hash from a canonicalized artifact or normalized contract file so meaningless key reordering or formatting changes do not alter the hash.

Post-deploy, runtime telemetry should show which route, build, and contract version handled each request. If the deployed service and gateway unexpectedly run different contract hashes, you can fire a drift alert even before clients experience errors.

## 5. Catching Breaking Changes in CI/CD

Runtime monitoring detects issues after live traffic hits them. CI/CD must block or require explicit approval before merging compatibility-breaking contract changes:

~~~text
Pull request
    |
    v
Parse current and proposed contract
    |
    v
Normalize operations and schemas
    |
    v
Classify compatibility changes
    |
    v
Check security policy and API inventory
    |
    v
Run provider and consumer contract tests
    |
    v
Require approval for breaking/security changes
    |
    v
Deploy canary and compare runtime telemetry
~~~

Changes must be classified systematically:

| Change | Typical compatibility impact | Action |
|---|---|---|
| Add optional request field | Usually compatible with older clients if server ignores unknown fields | Verify parser and unknown-field policy |
| Add required request field | Breaking for clients omitting the field | New version or phased migration |
| Remove active request field | May break clients or drop semantics | Measure usage, deprecate, and migrate |
| Add response field | Can break strict client deserializers | Verify client behavior and SDKs |
| Remove response field | Breaking if clients read the field | Monitor usage and bump version |
| Change data type | Usually breaking | New version or compatible conversion |
| Narrow enum | Clients may receive unsupported values | Check exhaustive handling |
| Add enum value | Older clients may not recognize new values | Require clients to handle unknown values |
| Change format/constraints | Can trigger client or validator rejections | Contract tests and staged rollout |
| Change auth scope/issuer/audience | Alters access eligibility | Security review and migration |
| Change object/tenant semantics | Risks unauthorized data access | Mandatory security review |

Compatibility depends on change direction and how clients deserialize payloads. Adding a response field is often considered additive, yet strict client schemas may reject it. Never rely solely on a tool's “backward-compatible” badge as proof.

## 6. Detecting Drift at Runtime

As requests flow through the API, collect signals comparable against the contract:

- Resolved route ID, operation ID, and API version.
- Deployed build and contract hash.
- Request schema validation outcomes.
- Response contract validation outcomes via sampling or canary traffic.
- Unrecognized fields or unknown enum values.
- HTTP status and error codes per operation.
- Verified or classified client app/version.
- Upstream service/version.
- Authentication/authorization policy version.

You do not need to store full request/response bodies to detect drift. Prefer schema validators, parser instrumentation, and structured events recording only field names, rule IDs, schema versions, and request IDs. Payloads may contain PII, tokens, or customer data.

Where full response validation is expensive, run it on 100% of staging/canary traffic and use controlled sampling in production. For sensitive or security-critical fields, inspect metadata and shape without capturing values.

## 7. Useful Metrics

Metrics should measure rates and trends, not just raw failure counts:

| Metric | Meaning | Recommended dimensions |
|---|---|---|
| `api_requests_total` | API traffic volume | `service`, `route_id`, `api_version`, `status_class` |
| `request_schema_validation_failures_total` | Requests failing schema checks | `route_id`, `schema_version`, `error_code` |
| `response_contract_violations_total` | Responses violating contract | `route_id`, `contract_version`, `violation_type` |
| `unknown_field_total` | Unexpected or dropped fields | `route_id`, `field_category`, `schema_version` |
| `unknown_enum_value_total` | Unrecognized enum values | `route_id`, `field_name`, `schema_version` |
| `api_deprecated_version_requests_total` | Requests hitting deprecated versions | `service`, `route_id`, `api_version` |
| `api_unsupported_version_requests_total` | Requests hitting unsupported versions | `service`, `route_id`, `api_version` |
| `api_version_client_mismatch_total` | Client-claimed version disagrees with route/SDK | `client_family`, `route_id` |
| `gateway_contract_hash_mismatch` | Gateway and service contract hashes diverge | `service`, `route_id` |
| `api_auth_policy_mismatch` | Runtime policy diverges from approved policy | `service`, `route_id`, `policy_version` |
| `consumer_schema_rejection_total` | Consumers rejecting event schemas | `topic`, `consumer_group`, `schema_version` |

Evaluate counter metrics as rates or ratios over total requests. Rising counts alone may simply reflect traffic growth; error ratios and impact determine severity.

### 7.1 Preventing Cardinality Explosions

Never use raw URLs, user IDs, emails, object IDs, tokens, request IDs, or unbounded tenant IDs as metric labels. Every distinct value spawns a new time series and overloads the metrics backend.

Use route templates / route IDs, versions, status classes, allowlisted error codes, and stable client groups. Consumer or tenant details for investigation belong in access-controlled logs/events with defined retention; use metric labels only when cardinality is strictly bounded.

Never emit arbitrary attacker-supplied field names or payload values as labels. Normalize field names against the contract registry or bucket them under a category like `unknown_field`.

## 8. Tracking Active Usage of Legacy Versions

To see which versions still carry traffic, combine:

- Path version, such as `/v1` or `/v2`.
- Media type or version parameter when versioning via headers.
- Gateway-resolved contract/route ID.
- Client application ID from verified credentials.
- Registered SDK/app version metadata or attestation where available.
- Consumer/partner registry and release history.

Never trust self-reported headers like `X-API-Version` or `User-Agent` as authoritative proof. Clients can spoof them. While useful for compatibility analysis, the executed version must be determined from the matched route/contract, and client identity must come from credentials or registries.

For URL versioning, the gateway cleanly classifies `v1`/`v2`. For media-type or header versioning, parsers must validate syntax and map strictly to supported versions. Never let clients supply an arbitrary version string to invoke legacy code paths.

Track request counts, distinct verified consumers, affected tenants, last-seen timestamps, and specific operations still invoked. Do not look only at aggregate traffic—a critical integration may account for tiny volume while remaining a blocking dependency.

## 9. API Version Lifecycle

Versions must carry explicit lifecycle states in the inventory:

| State | Meaning | Required monitoring |
|---|---|---|
| Draft | Under development, unexposed | Expect zero public traffic |
| Active | Fully supported | Track SLOs and contract compliance |
| Deprecated | Announced end-of-recommendation | Measure remaining consumers and alert owners |
| Sunset scheduled | Firm retirement date set | Track migration progress against deadline |
| Retired | Support and exposure removed | Alert on any new requests or lingering active routes |

Deprecation and retirement are separate milestones. A deprecated version remains operational during a transition period. Do not immediately block traffic upon deprecation without a migration plan and consumer notice.

Upon retirement, verify that gateways, ingress controllers, load balancers, and upstream paths have all removed or blocked the legacy version. If a retired version still responds despite its inventory status, treat it as a security-relevant drift finding.

## 10. Alerting on Deprecation and Sunset Milestones

A deprecation plan should document:

- Affected versions and operations.
- API owner and individual consumer owners.
- Deprecation announcement date.
- Scheduled sunset date.
- Replacement version/operation.
- Migration guide and contract differences.
- Criteria for exception extensions.
- Approver required if consumers remain past the deadline.

Alert milestones can include:

1. Upon marking a version deprecated: notify API owners and known consumers.
2. At organization-defined intervals before sunset: remind consumers still sending traffic.
3. If legacy traffic grows or new consumers appear on an old version: fire an early warning.
4. When critical consumers remain near the deadline: escalate to owners and product leads.
5. After sunset: alert on every new request; investigate any still-active routes.

Exact timelines depend on partner agreements, client release cycles, and risk levels. Do not force one schedule across all APIs.

## 11. Detecting Legacy Client Versions and Unidentified Consumers

Client version differs from API version. An outdated mobile app might still call API v2, while a newly released client might still call API v1 because it has not migrated yet.

Track separately:

- Invoked API version and route.
- Verified client application or partner identity.
- Registered SDK/app release.
- Platform and environment where relevant.
- Consumer owner and migration status.
- Last successful and last failed requests.

If requests lack client identity, record them as unknown consumers. Never treat a User-Agent string as an identity. Unknown traffic hitting a retired version may be scanning, rogue scripts, or unregistered integrations; analyze further before blocking.

With mobile or desktop clients, never assume instant upgrades. Use remote config, minimum supported versions, or forced upgrades only when backed by product support. The server must still enforce version policies; client UI warnings are not security controls.

## 12. Alerting on Semantic Drift and Security Drift

Dangerous drift can happen even when schema shapes look unchanged:

- An `amount` field shifts units from cents to major currency units.
- `status` remains a string while introducing a higher-privilege state.
- `ownerId` keeps its type while changing semantics from creator to current owner.
- An optional field begins altering authorization decisions when present.
- An API keeps its route while dropping tenant or object checks.
- Scopes change or security requirements are dropped on an operation.
- Responses begin exposing internal fields or PII.

These cases require signals beyond schema validators:

- Unusual shifts in authorization deny/allow rates.
- Increased cross-tenant object access.
- Response field classifications violating policy.
- Unusual rejections or surges in business invariants or state transitions.
- Runtime security policy hashes diverging from approved versions.
- Audits showing unexpected principal or tenant contexts.

Security-critical contract changes require manual review and negative testing. Never assume a zero schema-violation metric proves the API is secure.

## 13. Schema Drift in Asynchronous APIs

In message/event APIs, producers and consumers deploy independently. A producer may emit a new schema before consumers support it, or a new consumer may read older messages still sitting in retention or replay.

Monitor:

- Schema subject/version and compatibility mode.
- Producer workloads and published schema versions.
- Consumer groups and supported schema versions.
- Serialization/deserialization failures.
- Unknown fields/enums and dead-letter queue (DLQ) counts.
- Retries, consumer lag, and message age.
- Which schema version replay/backfill jobs use.

Compatibility must account for historical messages in the broker, not just fresh messages. Consumers may replay events days or months old. Before dropping support for an old schema, check retention, archives, and replay workflows.

For event evolution, favor additive changes with clear semantics, preserve readability of older payloads, and enforce schema compatibility rules. Changes to auth context, tenant fields, or event meaning require security and domain review.

## 14. Alert Design: Turning Signals into Actionable Alerts

Do not turn every metric bump into a page. A good alert specifies:

- Explicit measurement conditions.
- Appropriate thresholds or baselines.
- Persistence duration to filter brief spikes.
- Severity aligned with security/availability impact.
- Responsible owner team.
- Links to dashboards, trace/log queries, and runbooks.
- Expected actions or escalation criteria.

Example classifications:

| Situation | Suggested severity | Action |
|---|---|---|
| Few malformed requests from a sandbox client | Info/Low | Record without paging |
| Validation failure ratio jumps post-deploy | Warning | Compare contract hashes/builds and roll back if needed |
| Gateway/service contract hash mismatch on public route | High | Inspect routes and policies; halt rollout |
| Response contract violation exposing sensitive fields | Critical | Block exposure / roll back and investigate exposed data |
| Critical client still using deprecated version near sunset | Warning | Contact owner, confirm migration |
| Retired version still receiving traffic | High | Verify whether route remains open; block per plan |
| API auth policy drift or weakened scopes | Critical | Trigger security incident workflow |
| Consumers mass-rejecting a new schema | High | Halt producer rollout or roll back schema |

Severity must reflect real impact and exploitability. Do not page on-call just because one client sent an unknown field; however, a change leaking PII or dropping object authorization warrants immediate escalation even at low request counts.

## 15. Thresholds, Ratios, and Evaluation Windows

Select thresholds from each API's baseline:

- Schema validation failure ratio over valid total requests.
- Response contract violation rate by route and version.
- Count of active consumers on deprecated versions.
- Request volume hitting retired versions.
- Count of operations with contract hash mismatches.
- Time elapsed between deployment and drift onset.
- Consumer lag / DLQ growth following a schema rollout.

Never apply identical absolute thresholds to a 10-request/day endpoint and a multi-million-request/hour endpoint. For low volume, use absolute counts and longer windows; for high volume, use ratios, burn rates, or seasonal baselines.

Illustrative threshold conditions:

~~~text
warning:
  schema_failure_ratio > 2%
  for 10 minutes
  and request_count >= minimum_sample

critical:
  sensitive_response_violation > 0
  for any confirmed occurrence

sunset:
  retired_version_request_count > 0
  after retirement deadline
~~~

These are not universal defaults. The 2% threshold, 10-minute window, and minimum sample must be tuned using production traffic, SLOs, and criticality.

## 16. Contract and Version Monitoring Dashboards

Dashboards should quickly answer:

1. Which API versions are actively receiving traffic?
2. Which consumers still call deprecated versions?
3. Which deployment preceded a surge in schema failures?
4. Do gateway, service, and schema registry share matching versions/hashes?
5. Which operations show response drift or unknown enums?
6. Are any retired routes still publicly reachable?
7. Which consumer groups are rejecting schemas or accumulating DLQ messages?

Useful panels:

- Request rate by route, version, and status.
- Schema validation failure ratio by route and version.
- Response contract violations by service and build.
- Deprecated/retired version traffic over time.
- Consumer counts and last-seen timestamps from the client registry.
- Contract hash mismatches by deployment.
- Auth policy drift and security decision anomalies.
- Schema rejections, consumer lag, retries, and DLQ counts.
- Sunset countdowns and unmigrated owner lists.

Never put raw user IDs, URLs containing object IDs, or tokens into dashboard labels. Use access-controlled drill-downs into logs/traces for granular details.

## 17. Logs and Traces for Drift Investigation

Structured per-request logs can record:

- Timestamp and request/correlation ID.
- Service, route ID, and operation ID.
- Resolved API version.
- Verified client application ID or `unknown`.
- Deployed build, contract hash, and policy version.
- Request/response schema validation outcome.
- Error code and status class.
- Upstream service and version.
- Tenant classification or pseudonymized tenant ID where needed and permitted.

Traces show which gateway, service, and dependency processed the request, pinpointing the hop where drift occurred. Never capture full payloads by default. If payload sampling is required for debugging, redact sensitive fields and strictly limit sampling rate, retention, and access.

When logging unknown fields, log allowlisted/registered field names and counts—never field values. An unrecognized field might contain a token or PII.

## 18. Correlating Drift with Deployments

When error metrics spike, the first question is which change rolled out recently. Correlate:

- Build/commit and deployment timestamp.
- Before/after contract hashes.
- Gateway configuration version.
- Schema registry version.
- Client SDK releases.
- Policy versions.
- Canary percentages and rollout phases.

If drift starts immediately when gateway routing shifts to a new upstream version, narrow the investigation quickly. If only one client app version fails, inspect client SDKs/parsers. If multiple consumers reject the same schema version, halt the producer rollout and inspect compatibility.

Never auto-rollback purely on a metric bump. Verify change correlation, blast radius, and whether writes/publishes already occurred. For security regressions, prioritize containment and safe policy rollback; for compatibility bugs, dual-read/dual-write or temporary adapters may be necessary.

## 19. Runbook for Schema Drift

When a schema drift alert fires:

1. Identify affected service, route/operation, version, and consumers.
2. Check contract hashes, builds, and gateway configs before and after onset.
3. Classify the drift: request, response, enum, semantic, or policy drift.
4. Determine which clients and tenants are affected and whether sensitive fields are involved.
5. Inspect raw payloads only if strictly necessary, using controlled, redacted tooling.
6. Halt canary/rollout if the recent change is the likely cause.
7. If data exposure or authorization regression occurred, block the route/field or roll back immediately per incident procedures.
8. For compatibility bugs, restore contract compatibility or deploy an adapter / new version.
9. Update contract registry and API inventory once the authoritative spec is aligned.
10. Add regression tests and monitor metrics until returning to baseline.

## 20. Runbook for Legacy Version Traffic

When deprecated or retired versions still receive requests:

1. Confirm the executed version from the resolved route, not self-reported headers.
2. Identify the client application or partner via verified credentials or the registry.
3. Check the owner, tenant, and specific operations still called.
4. Distinguish legitimate clients from unregistered integrations, scanners, or anomalous traffic.
5. Contact the owner via established operational channels with migration instructions.
6. Enforce a deadline or documented exception with approver, rationale, and expiration date.
7. Monitor last-seen timestamps and traffic trends per consumer.
8. Before blocking, confirm no critical dependencies remain and prepare a rollback plan.
9. After retirement, block the route at both the gateway and any direct upstream paths.
10. Alert on any new requests, update the inventory, and retain audit evidence.

Never block a production partner solely based on User-Agent or an aggregate metric. Verify client identity and support agreements first.

## 21. Protecting Telemetry Data

API telemetry can carry sensitive information. Secure monitoring must:

- Exclude access tokens, API keys, cookies, passwords, and signed URLs.
- Exclude full request/response bodies by default.
- Avoid unbounded tenant/user/object IDs as metric labels.
- Pseudonymize client/tenant identifiers whenever possible.
- Enforce role-based access control on dashboards, log queries, and traces.
- Set retention aligned with operational and investigative requirements.
- Encrypt telemetry in transit and at rest.
- Audit access to sensitive monitoring data.
- Separate aggregate metrics from detailed forensic records.

Never sacrifice privacy for alert granularity. You can detect drift using schema versions, field names, error codes, and counts without collecting raw payload values.

## 22. Testing Monitoring and Alerts

Treat monitoring rules like production code:

| Test | Signal generation | Expected result |
|---|---|---|
| Request schema drift | Client sends mismatched field/type | Counter increments for the right route/version |
| Response drift | Canary service returns invalid contract response | Contract violation detected |
| Enum drift | Return new enum value to older client | Unknown enum signal increments |
| Gateway mismatch | Deploy intentionally mismatched contract hash | Contract mismatch alert fires |
| Deprecated version | Call deprecated API version | Version metrics and inventory update |
| Retired version | Call route past sunset in staging | Retired-traffic alert fires |
| Client identity | Call without credentials or with spoofed client ID | Not attributed to a verified consumer |
| Low traffic | Inject one error on a low-volume endpoint | Small-sample guard prevents noisy page |
| High volume | Inject sustained errors on high-volume endpoint | Alert fires within target SLO |
| Sensitive field exposure | Canary returns prohibited field | Critical alert and containment trigger |
| Event schema | Producer emits incompatible schema | Registry/consumer rejection detected |
| Alert routing | Trigger alert in test environment | Routes to right owner, severity, and runbook |
| Recovery | Restore valid contract/version | Alert resolves per recovery criteria |

Test for both false positives and false negatives. An alert that never fires may indicate broken rules or missing metrics; an alert that fires constantly trains operators to ignore it.

## 23. Common Design Pitfalls

1. **Checking OpenAPI only in CI:** misses live route or runtime contract drift.
2. **Watching only total 4xx:** hides whether failures stem from schemas, versions, auth, or specific clients.
3. **Trusting `User-Agent` / `X-API-Version`:** clients can spoof metadata.
4. **Using raw URLs as metric labels:** inflates cardinality and leaks object IDs.
5. **Omitting contract hashes:** makes it unclear which spec gateway and service enforce.
6. **Assuming all additive changes are safe:** strict clients or semantic shifts still break.
7. **Not tracking consumer identity:** shows v1 traffic exists without knowing who must migrate.
8. **Blocking old versions immediately upon deprecation:** breaks active integrations before migration.
9. **Leaving direct upstream paths open at retirement:** gateway removes the route while backend stays reachable.
10. **Dropping old event schemas:** breaks replay of historical broker messages.
11. **Alerting solely on raw counts:** ignores ratios, baselines, sample sizes, and impact.
12. **Paging on every unknown field:** causes alert fatigue and masks critical signals.
13. **Failing to separate syntactic and semantic drift:** schema checks pass while business behavior changes.
14. **Capturing payloads by default for debugging:** turns telemetry into a PII/secret store.
15. **Omitting owners/runbooks:** alerts fire with nobody knowing how to respond.

## 24. Process for Designing Schema Drift and Legacy Version Alerts

For each API or event contract:

1. Register owner, operations, exposure, lifecycle, and supported versions.
2. Record contract/schema versions, canonical hashes, and deployment metadata.
3. Run semantic contract diffs and compatibility tests in CI.
4. Gate breaking or security-impacting changes behind approvals.
5. Emit runtime metrics for request/response validation, unknown fields/enums, and contract mismatches.
6. Attach route ID, API version, build, and policy version to telemetry.
7. Resolve client identity from credentials/registries; label unverified traffic as `unknown`.
8. Track consumers on deprecated versions by last-seen time, volume, and owner.
9. Define deprecation/sunset milestones and time-bounded exceptions.
10. Configure alerts based on impact, ratio, sample size, persistence, and security severity.
11. Build dashboards and runbooks with owners, log/trace links, and concrete remediation steps.
12. Test alerting, routing, recovery, and privacy controls prior to production.
13. When drift occurs, correlate with deployments and execute containment, rollback, or migration.
14. Upon retirement, verify gateway, ingress, load balancer, and direct upstream paths are all closed.
15. Periodically audit API inventories, consumer registries, and policies.

## 25. Review Checklist

- [ ] Contract/schema registries and API inventory track owners, versions, and lifecycles.
- [ ] Contract hashes, gateway config versions, service builds, and policy versions are recorded.
- [ ] CI classifies breaking changes, security changes, and semantic changes.
- [ ] Provider/consumer contract tests and schema compatibility tests run automatically.
- [ ] Runtime telemetry measures request validation failures and response contract violations.
- [ ] Signals capture unknown fields, unknown enums, route mismatches, and policy mismatches.
- [ ] Versions are resolved from matched routes/contracts; headers/`User-Agent` serve only as supplemental metadata.
- [ ] Client/partner identities are verified before attributing legacy traffic to owners.
- [ ] Metrics track last-seen times, request volumes, and active consumers on deprecated versions.
- [ ] Deprecation/sunset dates, migration guides, and owner-approved exceptions are documented.
- [ ] Retired routes are verified closed across gateways, ingress, load balancers, and upstreams.
- [ ] Alerts define severity, thresholds, sample sizes, persistence, owners, and runbooks.
- [ ] Dashboards surface versions, operations, consumers, and linked deployments.
- [ ] Correlated logs/traces avoid capturing secrets or sensitive payloads by default.
- [ ] Metric labels stay bounded in cardinality and exclude raw IDs or URLs.
- [ ] Tests verify false positives/negatives, alert routing, and recovery.
- [ ] Runbooks exist for schema drift, security drift, and active legacy version traffic.
- [ ] Telemetry enforces access control, encryption, retention, and auditing.

Schema drift and legacy version usage signal that contracts, deployments, and consumers have fallen out of sync. Combining pre-deploy contract diffs, runtime validation signals, version inventories, verified client identities, and impact-based alerts catches compatibility breaks before they spread while exposing legacy APIs that remain open or have lost essential security controls.

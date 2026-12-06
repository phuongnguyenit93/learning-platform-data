# Defining Compatibility Windows and Conditions to End Support for Old Versions

> **Chapter: Version Compatibility.** In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resources, and risk level; and practice traffic shifting, health checks, release observation, ensuring data compatibility, and rollback on Kubernetes or cloud platforms. This lesson shows how to determine **how long versions must coexist**, build a compatibility matrix, and define conditions to retire old version support without disrupting users or corrupting data.

## 1. What Is Version Compatibility?

Version compatibility is the ability of components running different versions to continue communicating and collaborating accurately under an agreed contract. Components may include:

- Web/mobile/desktop clients and backend APIs.
- Services invoking APIs or exchanging messages with one another.
- Producers and consumers across queues or event buses.
- Applications and database schemas.
- Agents/workers and control planes.
- Manifests, charts, operators, and the Kubernetes API.
- Caches, sessions, tokens, file formats, and configurations.

During a Rolling Update, Blue-Green, or Canary deployment, old and new versions can coexist. Old clients may continue calling a new server; old workers may read messages emitted by a new producer; un-updated regions may read data written by updated regions. If contracts are incompatible, failures can surface even when each version works fine on its own.

Compatibility is not merely "requests do not return HTTP 500." Both versions must understand data meaning and business behavior properly. For example, a field that stays a string while changing meaning from "price before tax" to "price after tax" can corrupt business logic even without schema changes.

## 2. Backward Compatibility and Forward Compatibility

These two concepts are frequently confused:

- **Backward compatibility:** a new version can work with old clients, old data, or old components.
- **Forward compatibility:** an old version can process inputs or data created by a new version within the designed contract scope.

For example, when upgrading an API server from v2 to v3:

| Combination | Question | Meaning |
| --- | --- | --- |
| Server v3 + Client v2 | Does the new server still understand v2 requests? | Server backward compatibility |
| Server v2 + Client v3 | Does the old server handle new requests/responses? | Server forward compatibility or new client's fallback capability |
| App v3 + DB Schema v2 | Does new code run on the current schema? | Application–database compatibility |
| App v2 + DB Schema v3 | Does old code still run after migration? | Critical condition for rollback |

A safe release usually requires both directions during transition, especially when rollouts do not occur simultaneously across all clients, services, and regions.

### 2.1. Example of a New API Field

Old response:

```json
{
  "id": "order-1001",
  "status": "PAID"
}
```

New response:

```json
{
  "id": "order-1001",
  "status": "PAID",
  "currency": "VND"
}
```

If old clients ignore unknown fields, adding `currency` can be forward-compatible. However, if old clients use strict schema validation and reject unknown fields, even an additive change can break clients.

Conversely, if the new server requires `currency` in requests, old clients omitting that field will fail. That change is not backward-compatible unless there is a default or compatible inference rule.

Never assume all clients are tolerant readers. Inspect SDKs, generated clients, schema validators, and real consumers.

## 3. Determining the Compatibility Window

A compatibility window is the period during which an organization commits that old and new versions can safely operate together. It begins when a new version or contract change enters the system and ends when the old version is no longer supported or allowed to connect.

A compatibility window must account for multiple factors:

- Time to roll out the new version across all regions/clusters.
- Client update adoption time, including infrequent users.
- Offline devices or devices unable to update immediately.
- Remaining lifetimes of sessions, access tokens, refresh tokens, and caches.
- Long-running jobs, workers, consumers, and queued messages.
- Database replicas or synchronization systems with replication lag.
- Rollback window needed to preserve running the previous version.
- Customer notification lead times and contractual obligations.

You can plan with the following model:

```text
Minimum compatibility window to consider =
  max(
    rollout duration across full scope,
    longest supported client update time,
    remaining lifetime of old sessions/tokens/caches,
    maximum lifetime of old jobs/messages,
    rollback window,
    committed customer notice period
  )
```

This is a planning model, not an automated formula to pick an end-of-support date. Some intervals overlap; some legal or contractual obligations are hard constraints. Use actual measurements and product policies.

### 3.1. Example Compatibility Window Calculation

A service has the following characteristics:

| Factor | Duration |
| --- | ---: |
| Backend rollout across all regions | 2 days |
| 99% mobile client adoption | 21 days |
| Maximum access token lifetime | 12 hours |
| Longest background job | 3 days |
| Rollback window after cutover | 7 days |
| Contractual customer notice period | 30 days |

In this example, the 30-day customer notice period is the longest constraint. However, you cannot conclude that stopping v2 after 30 days is automatically safe: you still must verify real clients, remaining jobs/messages, data, and support terms. If offline devices stay disconnected beyond 30 days while product policy still commits to supporting them, extend the window or enforce an update flow when they reconnect.

### 3.2. Compatibility Window Differs from Support Window

- **Compatibility window:** versions are engineered to operate together safely.
- **Support window:** duration the organization commits to fixing bugs, assisting, or shipping patches for a version.
- **Deprecation window:** advance notice period before an API/feature/version is retired.
- **Rollback window:** period preserving the ability to revert to the previous release.

These windows are related but need not align identically. An API may still remain compatible after support ends; a version may still receive security patches while no longer recommended for new clients.

## 4. Building a Compatibility Matrix

A compatibility matrix records which version combinations are supported, permitted to deploy, and verified by tests.

### 4.1. Client–Server Matrix

Example API policy:

| Client / Server | API v2 | API v3 |
| --- | --- | --- |
| Client v1 | Supported | Supported with compatibility adapter |
| Client v2 | Supported | Supported |
| Client v3 | Not supported | Supported |

This table is illustrative. Every cell requires contract test evidence and clear support boundaries. "Supported with adapter" must specify where the adapter lives, its limitations, and when it will be removed.

### 4.2. Application–Database Matrix

| Application | Schema v17 | Schema v18 (expand) | Schema v19 (contract) |
| --- | --- | --- | --- |
| App v2.4 | Supported | Supported if new fields are additive | Not supported if old fields were dropped |
| App v2.5 | May be supported during transition | Supported | Supported after migration completes |

What must be guaranteed is that old apps can run on the schema throughout the rollback window. If a contract migration drops old fields before the rollback window closes, binary rollback may become impossible.

### 4.3. Producer–Consumer Matrix

| Producer | Old Consumer | New Consumer | Condition |
| --- | --- | --- | --- |
| Event v1 | Supported | Supported | New consumer understands old schema |
| Event v2 additive | Supported only if tolerant reader | Supported | Old consumer ignores new fields or uses adapter |
| Event v2 semantic change | Not supported by default | Supported | Requires new version/topic or translation |

The matrix should cover every active consumer, including batch jobs, analytics, webhooks, data pipelines, and partner systems. Testing only the immediate service is insufficient when events fan out to other teams.

## 5. API and Protocol Compatibility

### 5.1. API Changes That Are Often Compatible

Depending on contracts and clients, the following are commonly compatible:

- Adding optional response fields that old clients ignore.
- Adding new endpoints without changing old endpoints.
- Adding optional query parameters with compatible defaults.
- Extending enums when old consumers have a fallback branch for unknown values.
- Adding non-required headers without altering existing semantics.

"Often compatible" does not mean always safe. Client code generation, strict schema validation, gateway policies, and third-party consumers can turn an additive change into a breaking change.

### 5.2. Changes That Risk Breaking Compatibility

- Removing or renaming fields or endpoints.
- Changing data types or date/currency formats.
- Turning optional fields into required fields.
- Changing the meaning of enums or statuses.
- Altering HTTP status, retry, or idempotency semantics.
- Changing processing order or pagination rules.
- Changing authentication scopes, token claims, or default permissions.
- Lowering rate limits or timeouts that old clients rely on.

Before deploying, classify changes against the contract and test with all clients still within the support window.

### 5.3. Version Negotiation

APIs can be versioned via URL path, header, or media type:

```http
GET /api/v2/orders/1001
Accept: application/vnd.example.orders-v2+json
```

Or:

```http
GET /api/v3/orders/1001
Accept: application/json
```

Choose one explicit mechanism and document it. Never let clients supply arbitrary version strings that servers handle inconsistently. Servers must validate supported versions, return clear errors when a version is sunset, and provide migration pointers.

### 5.4. Rules for Handling Unknown Values

For extensible enums or fields, clients can:

- Display an "other/unknown" state instead of crashing.
- Ignore fields that do not affect correctness.
- Reject sensitive operations if an unrecognized value affects permissions or financial state.

Do not apply tolerant reader blindly. Ignoring a new field might skip a critical condition. Rules must follow semantics: auxiliary metadata can be ignored, whereas a business status governing payment, shipping, or access control must not be silently bypassed.

## 6. Database Compatibility and Phased Migrations

During rollout, multiple application versions may share one database. The safe approach is typically expand-contract.

### 6.1. Expand

- Add nullable columns, new tables, or new indexes.
- Keep old fields so the previous version keeps working.
- Avoid renaming/dropping immediately in the first release.
- Check locks, DDL duration, and replication impact.

### 6.2. Migrate / Backfill

- Deploy code able to read both old and new structures.
- Backfill in batches with checkpoints and idempotency.
- Reconcile record counts, checksums, and business invariants.
- Monitor replication lag, locks, and errors.

### 6.3. Contract

Drop old structures only after:

- No apps, workers, or consumers need the old field.
- All regions have moved to versions supporting the new schema.
- Old clients are past their support window or served via adapters.
- The rollback window has closed and keeping the new release is approved.
- Data has been backfilled and reconciled.

Example:

```sql
-- First release: only add the new field, retain the old field
ALTER TABLE orders
ADD COLUMN currency_code CHAR(3) NULL;

-- Backfill in batches after verifying the authoritative source data
UPDATE orders
SET currency_code = 'VND'
WHERE currency_code IS NULL;

-- Only in a later contract release, when no old consumers remain:
-- ALTER TABLE orders DROP COLUMN legacy_currency;
```

That backfill statement is valid only if every record lacking a currency truly uses VND. Never assign a default just to eliminate NULLs without verifying source data.

## 7. Event, Message, and Worker Compatibility

Queues/event buses typically lengthen compatibility windows beyond synchronous API lifecycles because messages persist in queues, retries, or dead-letter queues.

Questions to answer:

- Does the new producer emit schemas that old consumers can read?
- Can new consumers process old messages still in the queue?
- Can messages be retried days later?
- Can dead-letter queues be replayed after old versions reach end of support?
- Might long-running workers retain old code after API servers upgrade?
- Do new events change semantics, ordering, or idempotency keys?

### 7.1. Versioning Events

Example explicitly versioned event:

```json
{
  "event_type": "OrderPaid",
  "schema_version": 2,
  "event_id": "evt-1001",
  "data": {
    "order_id": "order-1001",
    "amount": 90000,
    "currency": "VND"
  }
}
```

Consumers should declare supported schema versions and how unknown versions are handled. If v2 changes field semantics, do not just bump `schema_version` and expect old consumers to adapt automatically.

### 7.2. Queue Retention Extends the Compatibility Window

If a queue retains messages for 7 days and dead-letter messages can replay for 30 days, new consumers must support old messages for the corresponding duration or have a conversion/replay workflow. Ending support for old consumers does not mean you can delete old parsers immediately if old messages are still eligible for processing.

## 8. Mobile, Desktop, and Offline Client Compatibility

Clients do not update synchronously like backends. Users may:

- Not open the app for weeks.
- Disable automatic updates.
- Use older devices no longer supported by newer app builds.
- Traverse unstable networks or caching proxies.
- Use multiple devices on a single account.

Therefore, support windows must reflect the active version distribution, not merely the release date of the new app.

### 8.1. Client Version Telemetry

Collect at minimum:

- App version and build number.
- OS/device class if needed to assess support.
- Active users/devices by version.
- API version being called.
- Compatibility errors, update failures, and crash rates.
- Last active timestamp per retention policy.

Do not collect device identifiers or personal data beyond what is necessary. Use aggregates and pseudonymous IDs where appropriate.

### 8.2. Minimum Supported Version

Applications can enforce a minimum supported version. When a client falls below the threshold:

1. Display a notice that the version is no longer supported.
2. Provide an update link or upgrade instructions.
3. Where possible, still allow safe flows like viewing data or downloading updates.
4. Reject unsafe operations with stable error codes and clear details.
5. Never lose unsynced local data; provide backup/sync before blocking.

For offline devices, the server can enforce the minimum version only when the device reconnects. Define a grace period and how local data created by the old version is handled.

## 9. Lifecycle Definitions: Current, Deprecated, End of Support, and End of Life

Lifecycle states must be clearly distinguished:

| State | Meaning | Action |
| --- | --- | --- |
| Current | Active, recommended version | Receives features and support per policy |
| Supported | Older version still within support scope | Receives fixes/assistance per SLA; may not get new features |
| Deprecated | Announced for end of support or retirement | Recommend migration, track adoption, prepare sunset |
| End of Support (EOS) | Committed support period ended | No regular bug fixes/support; state any security exceptions explicitly |
| End of Life (EOL) | Version/service reached end of lifecycle | May be disabled, removed, or decommissioned |

Organizations sometimes treat EOS and EOL as synonyms. In internal policy, define them explicitly so customers know after which date support ends and after which date endpoints or binaries are actually shut off.

### 9.1. Generation-Based Support Policy (N, N-1, N-2)

An organization can specify how many generations are supported instead of vaguely saying "old versions are supported":

| Generation | Example State | Support Level |
| --- | --- | --- |
| N | Current | New features, bug fixes, security patches |
| N-1 | Supported maintenance | Critical fixes and security patches |
| N-2 | Deprecated | Migration support or time-boxed exceptions only |
| N-3 and older | EOS/EOL | No regular support; eligible for scheduled blocking |

This is a sample policy, not a universal rule. A public SDK may need to support more major versions; an internal app may support only N and N-1. Define this per product, API, client, and risk profile. Never assume server N-1 matches client N-1 if they release on separate schedules.

### 9.2. Deprecation Does Not Mean Immediate Shutdown

A deprecated API remains operational throughout the notice window. During this stage:

- Documentation clearly points to replacement APIs/fields.
- Logs/metrics measure clients still calling it.
- New clients are directed to the new API.
- Notices go out via channels aligned with customer agreements.
- An EOS/Sunset date and owner are assigned.
- An exception process exists for customers who cannot migrate yet.

You can emit `Deprecation` or `Sunset` response headers when aligned with protocol and API policy alongside migration docs. Headers do not replace direct outreach or support agreements.

## 10. Conditions to End Support for an Old Version

Do not end support simply because a new version shipped or old usage "looks low." You need measurable criteria and an approver.

### 10.1. Technical Conditions

- Replacement version is released and running stably.
- All related APIs, SDKs, agents, and consumers have a supported upgrade path.
- Schemas, events, and configs no longer require the old version.
- Migrations/backfills are complete and data is reconciled.
- No remaining jobs, tokens, sessions, caches, or messages require the old parser.
- Rollback window has closed or an alternative compatible rollback plan exists.
- Monitoring confirms the old version is inactive or below approved thresholds.

### 10.2. Product and Customer Conditions

- Notice provided per contractual/policy lead times.
- Upgrade documentation, SDKs, and troubleshooting guides are ready.
- Key customers/tenants have been contacted or have dedicated migration plans.
- Support and account teams know the EOS/EOL dates.
- A policy covers customers blocked by hardware, integrations, or regulatory constraints.
- An exception request path with clear expiration dates exists.

### 10.3. Security and Compliance Conditions

An old version with critical vulnerabilities, end-of-life runtimes, or compliance gaps may require shortening the support window. Still, evaluate:

- Can a patch be backported?
- Can a risky feature be disabled via ops/release flags?
- Can a specific endpoint be blocked instead of shutting down the entire client?
- Are there mandatory notification or transition obligations?
- Can local data and in-flight transactions be preserved?

During severe security risks, an organization may act urgently under incident policy. Decisions must document risks, scope, exceptions, and how affected users are supported.

## 11. Setting Usage Thresholds and Observation Periods Before EOS

A policy may require:

- Request share from the old version stays below threshold over consecutive windows.
- No key tenants or core workflows depend exclusively on the old version.
- No in-flight transactions or old messages require old consumers.
- All regions have deployed the new adapter/API.
- Client update adoption meets targets and offline devices have been assessed.

Example policy:

```yaml
versionLifecycle:
  product: orders-api
  version: "v2"
  replacementVersion: "v3"
  lifecycle:
    status: deprecated
    announcedAt: "2026-11-01"
    endOfSupportAt: "2027-02-01"
    endOfLifeAt: "2027-03-01"
  retirementGates:
    oldVersionRequestShareBelowPercent: 0.1
    consecutiveObservationDays: 14
    criticalTenantsRemaining: 0
    oldQueueMessagesRemaining: 0
    migrationVerified: true
    rollbackWindowClosed: true
  exceptions:
    requireOwner: true
    requireExpiryDate: true
```

This schema only illustrates policy representation. The 0.1% threshold, 14-day window, and dates are not universal recommendations. For a payment API, even a rare old request can be critical; for offline clients, current request share may be 0% while devices still reconnect months later.

### 11.1. Track Both Absolute Counts and Percentages

0.01% can still equal thousands of requests per day on high-volume systems. Therefore track:

- Absolute request count by version.
- Active users/devices/tenants.
- Error counts and business transactions.
- Key customers not yet migrated.
- Messages/jobs/tokens still relying on the old version.

Tie EOS thresholds to business risk rather than a single aggregate percentage.

## 12. Process for Deprecation and Ending Support

### Phase A — Announce Deprecation

1. Identify affected versions/APIs/SDKs.
2. Record announcement date, target EOS, and target EOL.
3. Publish replacement version and migration guide.
4. Notify customers through contractually appropriate channels and segments.
5. Assign an owner, support contact, and exception workflow.

### Phase B — Measure Adoption and Assist Migration

1. Collect metrics by version, user, tenant, and region.
2. Track update failures and compatibility errors.
3. Support SDK/client migration and contract tests.
4. Check offline tenants/devices or custom integrations.
5. Manage time-boxed exceptions rather than open-ended extensions.

### Phase C — Prepare for EOS

1. Confirm migrations/schemas/events are complete.
2. Confirm no dependent consumers/jobs/messages remain.
3. Verify rollback window status and old artifacts.
4. Test rejecting old clients in staging or an internal cohort.
5. Prepare dashboards, alerts, and support runbooks.

### Phase D — End of Support

1. Transition version status to EOS on schedule.
2. Stop regular support requests per policy.
3. If needed, reject requests from old versions with clear error codes and upgrade instructions.
4. Monitor errors, straggler customers, and data impact.
5. Retain audit logs, documentation, and artifacts per retention policy.

### Phase E — End of Life

1. Confirm no permitted traffic or devices remain.
2. Remove old endpoints/adapters/feature paths.
3. Remove old code, schemas, and configs in a dedicated release.
4. Revoke old credentials, certificates, and permissions as planned.
5. Verify no hidden consumers or dependencies remain.
6. Close the lifecycle record and archive evidence.

EOS and EOL should be auditable decisions, not silent configuration changes.

## 13. Implementing a Minimum Version Policy at the API

An API gateway or service can check client version before permitting operations. Example logic:

```typescript
function enforceMinimumClientVersion(request) {
  const clientVersion = parseVersion(request.headers["x-client-version"]);
  const minimum = policy.minimumSupportedVersion;

  if (!clientVersion) {
    return rejectWithUpgradeRequired("CLIENT_VERSION_REQUIRED");
  }

  if (compareVersions(clientVersion, minimum) < 0) {
    return rejectWithUpgradeRequired("CLIENT_VERSION_UNSUPPORTED");
  }

  return continueRequest();
}
```

This is pseudocode, not a production implementation. In production:

- Never trust a version header as security proof; clients can spoof it.
- Use version to select contract/compatibility policy, not to grant privileges.
- Allow exemptions for health checks, update endpoints, or recovery flows.
- Return stable error codes, documentation links, and upgrade guidance.
- Never block in-flight transactions mid-way.
- Track rejected requests by version/tenant.
- When clients omit version headers, follow an explicit compatibility policy instead of guessing.

For old clients unable to update immediately, maintain a gateway adapter for a limited duration. Monitor adapters and schedule their removal.

## 14. Kubernetes and Deployment Tooling Compatibility

In Kubernetes, evaluate multiple version layers:

- Kubernetes API versions in manifests.
- Control plane and node component versions.
- Helm chart, operator, and CRD versions.
- Container images and runtime dependencies.
- Inter-service APIs inside the cluster.

A manifest may still run on the current cluster while using APIs deprecated or removed in an upcoming Kubernetes version. Check API deprecations before cluster upgrades, update manifests/CRDs/operators in compatible order, and consult the version skew policy of the Kubernetes version you operate.

### 14.1. Storing Version Metadata in Workloads

Example Deployment recording release and contract metadata:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        app.kubernetes.io/name: orders-api
        app.kubernetes.io/version: "3.2.0"
      annotations:
        delivery.example.com/release-id: "orders-api-3.2.0-prod"
        delivery.example.com/api-contract: "v2,v3"
        delivery.example.com/db-schema-min: "18"
        delivery.example.com/db-schema-max: "19"
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
          ports:
            - name: http
              containerPort: 8080
```

Annotations are internal traceability metadata; they do not enforce compatibility by themselves. Pipelines or policy controllers must validate them against the support matrix. Version labels must also adhere to Kubernetes label syntax rules.

## 15. Real-World Scenarios

### Scenario A — Slow Mobile Client Updates

Backend v4 has rolled out, yet 8% of devices still run client v2 because users open the app infrequently. Client v2 calls API v2 and still creates orders.

**Assessment:** do not delete API v2 merely because backend v4 finished rolling out. Check request/device activity, announce deprecation, maintain an adapter or API v2 throughout the compatibility window, and set EOS gates based on adoption and support commitments.

### Scenario B — Old Workers and Queued Messages

The new producer emits event schema v3, yet the queue still holds v2 messages and an old worker reads only v2.

**Assessment:** new consumers must read v2 while old messages remain, or the queue must undergo controlled conversion/replay. Do not end v2 parser support based solely on current worker versions.

### Scenario C — Database Contract Executed Too Early

App v3 runs in 70% of regions. A migration drops a column needed by App v2 while the remaining 30% of regions have not rolled out yet.

**Assessment:** this is a release-ordering failure. Halt the wave, assess schema recovery, and preserve compatibility. Execute contract migrations only after all regions, workers, and rollback windows no longer need the old column.

### Scenario D — Old Version Has a Critical Vulnerability

An old client remains active while its runtime has an actively exploited vulnerability. Some devices cannot update for weeks.

**Assessment:** apply incident/security policy to shorten the support window: block risky endpoints, restrict permissions, force updates when devices come online, or disable vulnerable features. Evaluate impact on local data, contracts, and users; never keep a vulnerable version alive just because adoption targets are unmet.

## 16. Practice Exercise: Setting the End-of-Support Date for an Old API

### Context

A SaaS platform runs API v1 and v2. API v2 serves 95% of requests. The remaining 5% come from 40 tenants, including 5 tenants with critical integrations. Queues retain old messages for up to 14 days, and some desktop clients can stay offline for 45 days. Backend rollback window is 7 days. Contractual policy requires 60 days' advance notice.

### Tasks

1. Identify the factors that extend the compatibility window.
2. Distinguish deprecation, EOS, and EOL for API v1.
3. Propose an engagement plan for the 5 critical-integration tenants.
4. Determine when the v1 message parser can be retired.
5. Set metrics and conditions to allow rejecting API v1 requests.
6. Specify how to handle desktop clients offline for 45 days.
7. Identify data and artifacts to retain for rollback.

### Solution Hints

The 60-day contractual notice and 45-day offline client lifetime are two key upper bounds; old queue messages must remain processable for at least the 14-day retention window or via a conversion workflow. Never terminate API v1 just because its request share dropped to 5%. Reach out to the integrated tenants, provide adapters/migration guides, track requests per tenant, and agree on time-boxed exceptions with expiry dates.

You can mark v1 deprecated and announce the EOS date after the notice period. Reject requests only after checking remaining tenants/clients, providing upgrade paths, and closing exceptions. Remove v1 message parsers only after queues, retries, and dead-letter queues contain zero v1 messages or a replay/transform workflow exists. Offline clients should receive update prompts/mechanisms upon reconnecting without losing local data. Keep compatible artifacts/configs/schemas during the rollback window.

## 17. Checklist Before Ending Support for an Old Version

### Compatibility

- [ ] Client-server, app-database, and producer-consumer matrices updated.
- [ ] Backward/forward compatibility tested across supported versions.
- [ ] No sessions, tokens, caches, jobs, or messages still require the old version.
- [ ] Schemas and data migrated/backfilled and invariants verified.
- [ ] All regions, clusters, and workers have moved off the old contract.

### Adoption and Customers

- [ ] Request/user/device/tenant metrics by version checked.
- [ ] Offline devices and custom-integrated customers assessed.
- [ ] EOS/deprecation notices satisfy contractual/policy terms.
- [ ] Migration guides, SDKs, and support runbooks ready.
- [ ] Exceptions have owners, rationale, and expiry dates.

### Recovery and Security

- [ ] Rollback window closed or compatible recovery plan exists.
- [ ] Old artifacts/configs retained per required retention.
- [ ] Forward-fix/data recovery defined when rollback is impossible.
- [ ] Security vulnerabilities and compliance requirements addressed.
- [ ] Metrics/alerts track rejected requests and lingering old clients.

### EOS/EOL Decision

- [ ] EOS and EOL defined separately in policy.
- [ ] Approver and effective date recorded.
- [ ] Plan exists to block requests, remove adapters, and revoke credentials.
- [ ] Audit record and evidence of zero hidden dependencies archived.

## Key Takeaways

Compatibility windows must cover the full duration during which old clients, services, workers, regions, messages, and data can still appear. Backward compatibility lets new components work with old ones; forward compatibility lets old components process new inputs within designed bounds. Compatibility matrices must be tested, not merely documented.

End support for an old version only when adoption, data, queues, sessions, regions, rollbacks, and customer obligations all satisfy their exit criteria. Clearly separate deprecation, End of Support, and End of Life; notify early, measure actual usage, and plan for offline devices or specialized integrations. Ending support is an evidence-backed technical and product decision, not simply deleting old code.

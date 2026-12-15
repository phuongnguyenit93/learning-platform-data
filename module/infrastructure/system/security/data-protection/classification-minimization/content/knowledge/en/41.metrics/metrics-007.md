# Public exposure count

## Learning objectives

After this lesson, learners can:

- Define **Public exposure count** (the number of publicly exposed points/assets) according to a specific **counting unit, scope, point in time, verification condition, and data classification policy**; never use “public” loosely by intuition.
- Distinguish **publicly reachable**, **publicly accessible without authorization**, **intended public**, **unauthorized public exposure**, **sensitive exposure**, **suspected exposure**, and **confirmed disclosure/exfiltration**.
- Build an **inventory** of API endpoints, object storage, CDNs, static sites, public links, backups, logs/telemetry, SaaS shares, datasets, model artifacts, and metadata; attach **classification, purpose, source lineage, owner, and retention**.
- Compute **unique exposed assets**, **exposed paths**, **episodes**, **new/fixed/reopened exposure**, **time-to-contain**, **coverage**, and **unknown count** without double-counting the same data across multiple locations.
- Construct formulas with clear denominators, know when to use **stock at point in time T** versus **flow over a period**, and avoid summing snapshots into an “incident count”.
- Link public exposure with **data minimization, field-level classification, masking, access control, retention, deletion, backups, production copies, and third-party sharing**, without automatically equating asset count with the number of affected individuals.
- Design safe **detection and verification**: cloud policy evaluation, authorization-aware testing, passive configuration review, synthetic canaries, authorized sampling, and understand the limitations of DLP/HTTP status codes/robots.txt.
- Determine prioritization and escalation based on **data sensitivity, accessibility, duration, recipient scope, copyability, and evidence certainty**, rather than chasing a single aggregate metric.
- Write **YAML metric contracts, JSON Schemas, PostgreSQL SQL, Python aggregation/tests, and Java/Spring Boot boundary pseudocode** to standardize collection, deduplication, and change tracking.
- Distinguish **containment executed** from **verified no-longer-public**, check CDNs/versions/replicas/logs/backups/subprocessors, and report **VERIFIED/PENDING/UNKNOWN** with accurate boundaries.
- Design dashboards, SLOs/alerting, quality gates, incident response, positive/negative test suites, case studies, and self-check exercises without using real production data as test fixtures.

This lesson belongs to the **Metrics** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module guides building classification and data minimization policies through inventorying, sensitivity labels, purpose, and sharing scope; applying masking, collection limitation, retention, data deletion, and protecting logs, copies, and test data throughout the lifecycle. **Public exposure count** is an important data safety metric for detecting and measuring assets or access paths through which data can leave the approved scope. It must be **strictly defined, measured with provenance, and interpreted alongside coverage**; otherwise, a dashboard may display “0 exposures” while buckets/links/SaaS/backups have never been checked.

> **Principle:** Never infer “the data has been read” solely from a configuration that appears open to the public; likewise, never infer “the data was never exposed” merely because the URL currently returns 403. Separate **access state, content sensitivity, actual access evidence, and time window**.

## 1. What is public exposure count?

**Public exposure count** is defined as a controlled count of managed assets, shared objects, or access paths that are in a **public state outside permitted conditions** at a specified point in time or over a defined interval.

A reference operational definition:

> The number of **unique `assetRef`s** that have **at least one access path from an unauthorized principal**, or a public access path violating policy, **confirmed to be active at snapshot time T** within the monitored asset set. Each asset is counted only once in the primary metric; individual exposed paths are recorded in a secondary metric.

This definition intentionally includes the condition *“violating policy”*: an approved public brochure page is **intended public**, not an improper exposure finding, even though it may still appear in a “public assets” inventory metric. In addition, operators may need a separate metric for **sensitive assets with confirmed public accessibility**, even if an improper publication review mechanism exists.

### There is no single counting method for every organization

Multiple distinct metrics can be maintained:

- **All publicly reachable assets** — every asset with a public route, including intended public ones.
- **Unauthorized publicly accessible assets** — assets with a public path outside approval.
- **Confirmed sensitive public assets** — assets with sensitive content and verified accessibility.
- **Potential public exposures** — configurations/alerts that may allow public access, not yet reachability-verified.
- **Public exposure episodes** — open/closed periods occurring over time.
- **Public exposure findings** — number of tool findings, which may contain duplicates or inaccuracies.
- **Affected records/subjects** — estimated affected records/subjects, **not** asset count.
- **Confirmed unauthorized access/exfiltration events** — requires separate evidence of access by an actor/person.

**Do not combine these quantities into a single “public exposure count” without a definition contract.**

## 2. “Public” has different meanings

| Term | Practical definition | What cannot yet be concluded |
| --- | --- | --- |
| **Internet reachable** | Endpoint/port has a network route from the Internet | Does not confirm content is readable |
| **Anonymous readable** | Unauthenticated principal successfully retrieves content under authorized testing | Does not tell whether an attacker ever read it |
| **Anyone-with-link** | Anyone with the link/capability can open it without an authorized identity | Not necessarily indexed/searchable |
| **All authenticated users** | Any logged-in account can view | Not necessarily “anonymous”; can still be public in violation of policy |
| **Approved public** | Approved by the data owner for publication with the exact version/fields/purpose | Does not automatically stay valid when content changes |
| **Unapproved public** | Public outside approved scope or missing required decision | Does not automatically prove a personal data breach |
| **Potentially exposed** | Config indicates a route/access may be open | Need to verify conditions and effective permissions |
| **Confirmed accessible** | Evidence shows an unauthorized principal can read within test scope | Does not prove widespread disclosure |
| **Confirmed exfiltrated** | Evidence shows data was transferred/downloaded by an unauthorized actor | Must not be inferred solely from an open ACL |

### Example

An API `GET /health` returning 200 on the Internet can be a **legitimate public endpoint**. An API `GET /cases/104` also returning 200 without an authz check is a different risk. An API returning 403 to anonymous callers while allowing **any other tenant account** to read records is **cross-tenant unauthorized exposure** — not necessarily part of the *anonymous public exposure* metric, yet it must have a dedicated authorization metric.

**Avoid expanding the term “public” to cover every access violation** if the organization already tracks separate metrics for IDOR, excessive privilege, or external sharing. If a metric contract groups “any unapproved recipient”, document it explicitly so comparisons over time remain valid.

## 3. Unit of count: asset, path, version, or episode?

A single document can have multiple public paths:

```text
DOC-104 (one logical asset)
  ├── object://bucket-a/key/v3
  ├── CDN URL /documents/doc-104
  ├── public share link at SaaS workspace
  ├── old object version v2
  └── cached preview /thumbnail
```

If the primary metric is **unique assets**, DOC-104 counts as **1** when it has at least one unauthorized path. If the metric is **public access paths**, the count could be **5**, provided each path type is verified. If the metric is **confirmed impacted subjects**, that number cannot be inferred from the asset count because one PDF can contain multiple individuals and multiple copies belong to the same individuals.

| Unit | Appropriate when | Pitfall |
| --- | --- | --- |
| **Asset** | Measuring the number of logical data units currently public outside policy | One asset having multiple paths gets hidden |
| **Version** | Needing to track old versions/immutable objects | Easy to double-count the same logical content |
| **Path/capability** | Measuring public ingress/access points that must be closed | URL/CDN aliases and rotating links can inflate counts |
| **Resource** | Bucket, database, web app, or SaaS workspace | One public bucket can hold very many objects |
| **Dataset** | File/database collection/export | Nested datasets / containing many assets |
| **Exposure episode** | A continuous interval during which an asset/path was open | Requires open/close state logic and gap handling |
| **Incident case** | Incident handling governance | Multiple assets inside one case |
| **Affected subject** | Assessing personal data impact | Requires dedicated, sensitive sources and methodology |
| **Observed request** | Detecting actual access | Bots/scanners/retries do not equal attacker exfiltration |

For this lesson, **the recommended default primary metric is unique assets exposed outside approved-public scope at point in time T**; accompanied by secondary metrics for paths, resources, episodes, severity, and coverage. If a system lacks a reliable asset registry, it may start with a resource/path metric, but the difference and normalization plan must be stated explicitly.

## 4. Data classification determines the meaning of exposure

Given the same public accessibility, the risk differs:

| Asset | Level/context | Public access | Interpretation |
| --- | --- | --- | --- |
| Approved brochure | PUBLIC | Yes | Expected; verify version/approval |
| Internal training document | INTERNAL | Yes | Unapproved public if policy prohibits |
| Customer email list | CONFIDENTIAL | Yes | Sensitive public exposure |
| Identity document image/OCR | RESTRICTED | Yes | Very high remediation priority |
| Live API token | SECRET/RESTRICTED | Yes | Must revoke/rotate and assess abuse |
| Approved aggregate chart | PUBLIC in scope | Yes | May be intended public |
| Small-group aggregate | Re-identification risk | Yes | Needs classification review |
| Email/customerRef hash | Potentially linkable | Yes | Not automatically anonymous |
| Request log with IP/cookie | Context-sensitive | Yes | Metadata can also be sensitive |
| Synthetic file | TEST | Yes outside approved test boundary | Can still be a policy finding |

**Labels are not the sole evidence.** A file labeled `PUBLIC` due to a bug or client self-declaration that actually contains identity documents still requires reclassification and incident handling. Conversely, an asset reviewed and approved for public release should not become an incident merely because a regex detector produced a false positive.

## 5. Which fields must a metric contract contain?

Before counting numbers, write a metric contract:

1. **Name and version:** e.g., `public_exposure_count_v1`.
2. **Business question:** “How many assets outside approval can currently be read by a public principal?”
3. **Unit:** distinct logical asset, not URLs/subjects.
4. **Scope:** production + selected SaaS/object/API/cloud accounts; justified exclusions.
5. **Exposure predicate:** authorization/public reachability conditions and approval scope.
6. **Classification criterion:** all levels or only sensitive classes.
7. **Observation model:** confirmed/potential/suspected/unknown.
8. **Dedup key:** stable `assetRef` and source lineage; version handling.
9. **Time semantics:** snapshot T, rolling window, or detected episodes.
10. **Denominator:** inventoried assets, **do not** mix in all unknown/untested assets.
11. **Sources:** cloud policy, gateway, SaaS shares, asset catalog, DLP, audit.
12. **Evidence confidence:** `CONFIG_ONLY`, `TEST_VERIFIED`, `REPORTED`, etc.
13. **Freshness:** last scan and owner-defined stale threshold.
14. **SLA/alert:** risk-owned goals, no arbitrary universal threshold.
15. **Dimensions:** level, data category, platform, owner, region, processor, purpose.
16. **Retention/audit:** only necessary metadata, never store sensitive bodies.
17. **Non-covered surfaces:** explicit gaps/visibility limitations.
18. **Governance:** approver, reviewer, rule/model version, change history.

### Scope should be stated alongside the system name

```text
Metric: public_exposure_count_v1
As of: 2026-11-30T09:00:00Z
Unit: distinct logical assets with confirmed unauthorized public read path
Population: inventoried production assets in reviewed cloud and SaaS scopes
Excluded/unknown: third-party internal backups, offline laptop copies
Classification: all non-approved-public assets
Result: example only; not an actual observation
```

The *excluded/unknown* line is part of the contract, not an optional footnote to drop during presentations.

## 6. Formal definition: unique exposed assets at point in time T

Let:

- \(A_T\): the set of logical assets in scope that remain inventoried at time \(T\).
- \(P_T(a)\): the set of candidate public paths of asset \(a\).
- \(U(a,p,T)\): path \(p\) allows a principal **unauthorized under policy** to read/receive data at \(T\), with sufficient evidence according to the metric standard.
- \(R(a,p,T)\): this path is **approved for public access** for the exact content version, purpose, and recipient within its effective window.

Confirmed unauthorized metric:

\[
E_T = \sum_{a\in A_T}
\mathbf{1}\!\left[
\exists p\in P_T(a): U(a,p,T)\land \neg R(a,p,T)
\right].
\]

If counting **confirmed sensitive public**:

\[
S_T = \sum_{a\in A_T}
\mathbf{1}\!\left[
\operatorname{Sensitive}(a,T)\land
\exists p: U(a,p,T)\land \neg R(a,p,T)
\right].
\]

**This is an illustrative definition.** If policy uses “anonymous Internet readability” as the predicate, explicitly note how it differs from unauthorized authenticated recipients. If content/classification has not been sufficiently verified, do not default `Sensitive=false` to exclude the asset.

### Cardinality explanation

If DOC-A has three paths, DOC-B one path, and DOC-C is an approved brochure: `E_T=2` when DOC-A and DOC-B are confirmed unauthorized. `S_T` depends on the classification of DOC-A/B; do not infer it from the path count.

## 7. Stock, flow, and episode metrics must not be summed erroneously

**Stock at point in time T:** the number of assets currently exposed at that timestamp.

**Flow over period [T0, T1]:** the number of assets/episodes **beginning exposure** during the period; one asset can reopen multiple times.

**Episode:** a continuous interval during which the exposure predicate holds, with verified or estimated start/end.

```text
Asset A:
  day 1  OPEN
  day 2  OPEN
  day 3  CLOSED
  day 5  REOPENED
  day 6  CLOSED

Unique asset over period: 1
Exposure episodes: 2
Daily exposed-asset snapshot sum (day 1+2+5): 3
Incidents: could be 1 or more depending case grouping
Affected subjects: unknown
```

### Balance equation is model-only

Under a fixed asset universe/dedup and complete observation, one might expect:

\[
E_{T_1} = E_{T_0} + N - C + R - O
\]

where:

- \(N\): assets newly transitioning from non-exposed to exposed, defined to exclude reopens.
- \(C\): assets confirmed closed and not reopened by \(T_1\).
- \(R\): assets reopened into an exposed state.
- \(O\): other adjustments (decommissioning, reclassification, scope membership) that **must be explained separately**.

**Do not treat this balance identity as unconditionally exact** when scan data arrives late, the asset universe changes, or findings are re-deduplicated. Reports should include **scope additions/removals and measurement corrections** rather than forcing numbers to reconcile.

## 8. Observed, suspected, confirmed, and unknown must be separated

A detector finds a bucket policy with `Principal=*` without knowing yet whether objects are readable. A dashboard silently counting every such bucket as a “confirmed sensitive exposure” is wrong.

| State | Evidence | Included in confirmed count? |
| --- | --- | --- |
| `POTENTIAL_CONFIG` | Config could open public access; conditions unverified | No |
| `CONFIRMED_ACCESSIBLE` | Unauthorized principal/access path verified within scope | Yes if outside approval |
| `CONFIRMED_APPROVED_PUBLIC` | Public matching approved content/path | No in unauthorized count |
| `SUSPECTED_CONTENT` | Public path confirmed, data sensitivity unclear | Count public asset; sensitive subgroup UNKNOWN |
| `FALSE_POSITIVE` | Evidence shows config ineffective / asset unreachable | No; retain audit record |
| `STALE_FINDING` | Evidence too old, current state unverified | Do not auto-mark closed |
| `REMEDIATION_REQUESTED` | Ticket/command created but not yet verified | Actual state still needs verification |
| `VERIFIED_CLOSED` | Public path verified closed by method/time | Exits current stock for the checked path |
| `UNKNOWN` | Missing permissions/visibility/asset provenance | Report separately, do not default to 0 |

### Separating “data sensitivity” from “access path”

Each finding needs at least two axes:

- **Exposure state:** confirmed/possible/closed/unknown.
- **Classification state:** sensitive/approved public/non-sensitive/unknown.

A public endpoint containing known INTERNAL logs is a confirmed sensitive disclosure if matching policy and with access evidence; a public endpoint with unknown content is a **confirmed public path, sensitivity unknown**. Never silently drop it from triage.

## 9. Four relationships: reachable, readable, indexed, and accessed

These are four distinct possibilities:

1. **Reachable:** a network connection to the host/route exists.
2. **Readable:** content can be retrieved by an unauthorized means.
3. **Indexed/discoverable:** URL/data appears in search engines/listings/sitemaps/public repositories.
4. **Actually accessed/exfiltrated:** event evidence exists showing reads/downloads by an unauthorized actor.

```mermaid
flowchart TD
  ASSET["Source asset/version"] --> PATH["Internet/SaaS/CDN/API path"]
  PATH --> REACH{"Reachable?"}
  REACH -- "No/unknown" --> INVEST["Investigate configuration and visibility"]
  REACH -- "Yes" --> AUTH{"Unauthorized read actually possible?"}
  AUTH -- "No/unknown" --> INVEST
  AUTH -- "Yes" --> APPROVAL{"Approved-public exact scope?"}
  APPROVAL -- "Yes" --> LEGIT["Intended public inventory"]
  APPROVAL -- "No" --> COUNT["Unauthorized exposure asset count"]
  COUNT --> CLASS["Classification, impact, time window"]
  COUNT --> ACCESS["Separate access/exfil evidence assessment"]
```

**An HTTP 200 is not enough** if the response is only a login or error page, and **a 403 from one location is not enough** if a CDN edge/old link/other method still serves reads. Tests must verify the right identity/route/method/content semantics under proper authorization.

## 10. Inventory: asset surfaces to include in measurement

| Surface | Possible exposure | Required metadata |
| --- | --- | --- |
| Object storage | Public ACL/policy, signed URL, cross-account share | Bucket/key/version, labels, owner, region |
| Database/export | Public snapshot, exported CSV/Parquet, open query endpoint | Dataset/asset, grant, fields, export path |
| HTTP API | Anonymous read, missing authz, debug endpoint | Route/method, version, tenant/purpose |
| Web/static hosting | Public raw reports, source maps/config | Deployed asset/ref, approved publication |
| CDN/cache | Public cached object, stale invalidation | Distribution/edge/path and origin version |
| SaaS shares | Anyone-with-link docs, dashboards, support attachments | Workspace/share/ref/role/expiry |
| File transfer | Open SFTP/FTP/HTTP download path | Resource, credentials/path permissions |
| Git/repository | Public commit, archive, releases, CI artifacts | Repo/ref, source revision, secret state |
| Logs/APM | Public dashboard, logs with PII/token | Workspace/retention/role, category |
| Broker/CDC | Internet-open topic endpoint, unmanaged exports | Cluster/topic/consumer/retention |
| BI/analytics | Public dashboard with row-level drilldown | Dataset, group-size/linkability |
| AI/RAG | Public prompt/eval dataset/vector index | Files/chunks/embedding/data usage |
| Backup/DR | Public snapshot or restored environment | Snapshot/version, restore grants |
| Third-party portal | Vendor-hosted public ticket/link | Processor relationship, subprocessor |
| Developer/test | Public QA bucket, exposed sample with prod data | Data provenance, environment |
| DNS/service discovery | Forgotten subdomain resolving to app data | Host/owner/route, actual content |

**An inventory list alone may miss shadow resources.** Reconcile cloud/SaaS, repositories, network/APIs, processors, backups, and the data catalog; never assume 0 when a source is unobservable.

## 11. Identification and deduplication

A system should separate these keys:

- `assetRef`: unified logical asset, e.g., document/report/dataset.
- `sourceAssetRef`: data source prior to transformation/copying.
- `contentRevisionRef`: relevant bytes/schema version.
- `pathRef`: specific path/capability.
- `resourceRef`: bucket, API, CDN, workspace.
- `findingRef`: scanner-specific finding.
- `episodeRef`: exposed time interval of a path/asset.
- `incidentRef`: coordination case.
- `subjectScopeRef`: set of subjects potentially affected under policy permissions.
- `processorRelationshipRef`: external recipient/third party entrusted with processing.

### Dedup example

```text
Scanner S1 -> /files/doc-104       -> assetRef DOC-104
Scanner S2 -> CDN /doc-104?v=3     -> assetRef DOC-104
Scanner S3 -> public preview link  -> assetRef DOC-104
Scanner S4 -> /files/doc-105       -> assetRef DOC-105

Distinct findings: 4
Distinct exposed paths: 4 (assuming verified unique)
Distinct logical exposed assets: 2
Distinct affected subjects: cannot infer
```

### Balancing dedup and discovery

If two assets share the same content hash but belong to different tenants/purposes, **do not merge them into one asset** solely by checksum. Conversely, one asset with three URL aliases should not count as three in the unique-asset metric. Use **asset lineage + tenant/version/owner context**, with human review for ambiguous mappings.

## 12. Denominator and coverage: knowing what remains unmeasured

A rate can be useful:

\[
\text{ObservedExposureRate}_T =
\frac{\text{confirmed unauthorized exposed assets in inspected scope}}
{\text{distinct inventoried assets actually assessed}}
\]

However, this metric **does not represent the entire organization** if the inspector only scans easy-to-check public buckets or cloud accounts.

An accompanying metric set:

- `inventoried_assets_total`: total assets within inventory scope.
- `assessed_assets_total`: evaluated within the freshness threshold.
- `assessed_assets_coverage`: assessed/inventoried.
- `confirmed_exposed_assets_total`: confirmed within assessed scope.
- `potential_exposure_assets_total`: unverified config/detections.
- `unknown_exposure_assets_total`: missing permissions/no evidence.
- `unregistered_resource_findings`: resources discovered outside the catalog.
- `unmonitored_surfaces`: unobservable SaaS/vendor backup/API paths.
- `last_complete_scan_at` and `scan_failure_count`.

### Example

- Inventory has **1,000** logical assets.
- Assessed and meeting freshness: **800** assets.
- Among the 800: **6** confirmed unauthorized exposed, **12** unverified potential.
- **200** unassessed, lacking permissions, or scan overdue.

A valid conclusion can state: **confirmed public exposure count = 6 out of 800 inspected assets**, assessed coverage **80%**, **12 potential findings**, **200 not assessed**. **Do not** write “only 0.6% of organizational data is at risk” as a global conclusion; 6/1000 uses a denominator that has not been fully observed. You may present `6/800=0.75% observed within assessed population` with a selection-bias caveat.

## 13. Evidence freshness and point-in-time issues

Public accessibility changes via:

- IAM/ACL/bucket policies.
- API deployments/rollouts.
- DNS/CDN/cache invalidation.
- Share link TTLs and recipient changes.
- New object versions/replication.
- Support/temporary credentials.
- Security incident containments.
- Data owner publication/revocation.
- Backups/restores.
- SaaS feature flags and default sharing configs.

If the last scan was at T-30 days, a “closed” finding may have reopened today. If today's scan fails, **do not copy the old state as current fact without marking it stale**.

### Timestamps to record

- `firstObservedAt`: when tooling first observed the candidate.
- `effectiveFromEstimate`: estimated start time from config/event history if available.
- `lastConfirmedAccessibleAt`.
- `containmentRequestedAt`.
- `containmentExecutedAt`.
- `lastVerifiedClosedAt`.
- `lastScanAt` and `scanConfidence`.
- `scopeChangedAt` or `assetRetiredAt`.
- `reopenedAt` if a path becomes public again.

A public link may exist before first detection. **Detection time is not automatically the exposure start time**, so duration should carry an estimate interval/unknown rather than treating scanner first-seen as exact ground truth.

## 14. Unauthorized public vs intended-public publication

To prevent dashboards from turning red over legitimate websites, approved public scope should record:

1. Asset/version/ref, reviewed classification.
2. Purpose and public audience.
3. Publication approver.
4. Destination/domain/CDN bucket/route.
5. Field list/transform output.
6. Effective date/expiry/review triggers.
7. Allowed processors/CDN regions/logging.
8. Retention/withdrawal conditions.
9. Revalidation when content revision or source classification changes.
10. Audit approval reference, without pasting sensitive bodies into the policy.

### Testing publication approval

```text
Given approved brochure version 5 at /public/brochure
When scanner confirms anonymous readability
Then record INTENDED_PUBLIC
 And exclude from unauthorized-public count

Given brochure version 6 includes an accidental customer list
When source/content classification changes
Then previous approval cannot automatically cover version 6
 And review/restrict until reapproved
```

**Public by design** does not mean waiving content privacy checks or change management. Even an authorized data release can leak PII outside its approved purpose due to a bug.

## 15. Public exposure can reside in metadata

When scanning public assets, do not inspect only the body:

- URL paths containing full email/phone/account IDs.
- Query strings holding access tokens or linkable document IDs.
- HTTP headers: cookies, auth, signed URLs.
- Object keys/filenames containing names or financial details.
- EXIF metadata: location/device/time.
- PDF properties/comments/hidden layers.
- CSV column names, sample rows.
- HTML meta tags, source maps, config.
- API response error details and debug messages.
- CDN access logs.
- Git commit history/release attachments.
- Dashboard filters/drilldown metadata.
- ML model card/training sample artifacts.
- Search index snippets or public RAG retrieval.
- Document previews/thumbnails, not only the primary file.

**Exposing an opaque ID can still pose risk** if it allows fetching records via missing authz or joining with other datasets. Never assume “metadata only” means public-safe.

## 16. Links, bearer capabilities, and access expiration

An `anyone-with-link` share may not be indexed, yet it acts as a **bearer capability**: anyone holding a valid link can access it. A separate metric policy is needed, or it must be included in the public exposure count with an explicit predicate.

### Distinctions

| Link type | Capability | Needs evaluation |
| --- | --- | --- |
| Unrestricted public URL | Requires no token/identity | Actual content + publication approval |
| Anyone-with-link | Link is the access condition | Link distribution, guessability, expiry |
| Presigned URL | Access token in URL can expire | Signature scope, TTL, logs, revoke semantics |
| Authenticated share to named users | Identity-controlled | Recipient permissions, not necessarily public |
| Organization-wide share | Many employees can read | Internal oversharing metric |
| Cross-tenant SaaS share | Wrong audience | Unauthorized-sharing metric, may not be anonymous |
| Expired link cached at CDN | Origin link expired, cache remains | Effective accessible path at edge |

**A legitimately issued signed link is not automatically an incident** if business purpose/TTL/access controls are appropriate. However, if the link leaks into public logs/repos or its duration/scope exceeds policy, containment may be required. Do not classify all presigned URLs as public leaks merely because of the word “presigned”.

## 17. Counting sensitive data assets vs affected subjects

An asset can contain:

- One identity document image of one person.
- One CSV containing 10,000 rows with duplicate individuals.
- One PDF containing multiple family members.
- One dashboard with aggregated groups and re-identification risk.
- One dynamic API endpoint serving many subjects.
- One backup snapshot of an entire database.
- One secret granting access to millions of records.

Therefore:

\[
\text{ExposedAssetCount} \neq \text{ExposedRecordCount}
\neq \text{AffectedSubjectCount}.
\]

### Estimation principles

- **Asset count:** use only asset IDs/lineage.
- **Record count:** must understand record semantics, dedup, partitions/revisions.
- **Subject count:** requires privacy-aware dedup against an authoritative subject scope.
- **Potential blast radius:** describes readability/permission scope, does not automatically equal confirmed accessed records.
- **Confirmed access/exfil:** requires appropriate actual logs/evidence.
- **Unknown:** do not substitute 0 and do not present random estimates as fact.

When affected individuals must be estimated, perform the computation inside an **approved restricted analytics boundary**, exporting only aggregated counts and uncertainty bounds into the incident report. Never copy production rows to QA just to compute metrics.

## 18. Multi-source architecture for measuring public exposure

A practical measurement system should not let a single scanner decide all facts.

```mermaid
flowchart TD
  CATALOG["Data/asset inventory + classifications"] --> RESOLVE["Identity, lineage and dedup resolver"]
  CLOUD["Cloud IAM, object, snapshot configuration"] --> EVID["Evidence normalizer"]
  API["API authz/route and external surface testing"] --> EVID
  SAAS["SaaS share, public links, processor records"] --> EVID
  CODE["Repo, CI artifacts, CDN, telemetry discovery"] --> EVID
  EVID --> RESOLVE
  RESOLVE --> VALID["Policy approval + access-state verification"]
  VALID --> FACT["Versioned exposure facts and episodes"]
  FACT --> METRIC["Unique asset snapshot / paths / trends"]
  FACT --> INCIDENT["Risk-based containment and incident response"]
  METRIC --> DASH["Dashboard with coverage and unknowns"]
  INCIDENT --> VERIFY["Target-specific remediation verification"]
  VERIFY --> FACT
  GOV["Purpose, retention, deletion, ownership policy"] -.-> VALID
  GOV -.-> VERIFY
```

### Role of each source

- **Data catalog:** knows asset/owner/source/labels, but often misses external links.
- **Cloud configuration:** reveals effective public access conditions to some degree, not necessarily the returned content.
- **Application authz tests:** check anonymous/cross-tenant reads on specific routes, but do not automatically cover SaaS copies.
- **SaaS sharing inventory:** shows link recipients, expiry, and default settings, though it may lack subprocessor caches.
- **Repository scanner:** finds leaked files/secrets, often with many false positives.
- **CDN telemetry:** observes edge/origin behavior, but does not replace source authorization.
- **Incident evidence:** verifies actual access, timing, copies, and containment.
- **Reconciliation:** merges by asset lineage and per-path state while preserving unknowns.

Do not pipe full request/response bodies from every vendor into a “central exposure dashboard” for verification. Dashboards should store **refs, category, method, dates, and role-restricted evidence locations**.

## 19. Object storage: public policy is not just an ACL

For object storage, consider how multiple controls interact:

- Bucket/container policy.
- Object ACLs and ownership/ACL-disabled semantics where applicable.
- Account/project/org guardrails and public-access prevention.
- Resource-based and identity-based access policies.
- Explicit denies, conditions, network/source restrictions.
- Anonymous principals and public groups.
- Presigned/signed URLs, temporary grants.
- Cross-account/organization trust.
- Access points/alternate endpoints.
- Object versions, replicas, and lifecycle policies.
- Website hosting, origin/CDN caching.
- Encryption/key requirements and decrypt capability.
- Vendor/service accounts able to read even if not anonymous.
- Policy inheritance and behavioral differences across cloud providers.

### States not to confuse

A configuration with `principal="*"` blocked by an explicit deny/guardrail is a **potential config finding**, not automatically confirmed public content. A bucket with public listing disabled can still have objects readable when the key is known. An encrypted object is not automatically inaccessible if the public route validly decrypts via provider/origin permissions.

### When to count?

If asset DOC-TEST-104 has object version v5 retrieved by an anonymous test principal via an unapproved path: count the asset as **1** in the confirmed unique count. If v4 and v5 are both open, track **2 target/version findings** while keeping **1 logical asset** under the metric contract. If v4 belongs to another tenant reused via key collision, never merge asset refs arbitrarily.

### Post-remediation checks

- New anonymous/read attempts denied on tested paths.
- Source/bucket policies and account guardrails effective.
- Old versions/cross-region replicas and CDN caches.
- Public external share links/presigned capabilities.
- Exports/backups/processor copies created prior to blocking.
- Permission drift detection to prevent reopening.

## 20. HTTP APIs and applications: public routes differ from public data

An endpoint may require no authentication yet return only harmless information; conversely, an authenticated endpoint may leak cross-tenant data.

### Surfaces to measure

- OpenAPI routes or GraphQL operations for data retrieval.
- Query parameters capable of selecting arbitrary records.
- Static file serving, upload/download endpoints.
- Document preview/thumbnail APIs.
- Debug/actuator/status endpoints exposing config/secrets.
- Public search/list endpoints.
- IDOR/BOLA paths when changing `objectRef`/`tenantRef`.
- Error handlers emitting raw requests/SQL stacks.
- Rate-limited endpoints: rate limiting does not replace authorization.
- CDN/proxy cache headers serving data across principals.
- Unremoved legacy API versions.
- Different HTTP methods: GET/HEAD/POST and redirects.
- MIME responses/file previews, signed redirects.
- WebSocket/SSE or file exports.
- Nested GraphQL fields exposing higher sensitivity than the root.

### Testing principles

A scan must never try to enumerate real users. Within an approved environment, use **synthetic tenant A/B and fake restricted assets** to test authz. When a real public route is found, assess configuration and record metadata using specialized authorization; never download entire records just to prove exposure.

### Common metric pitfalls

- `GET /cases` returning `200 []` does not confirm data is readable.
- `GET /case/test` may return a mock test asset, not production reality.
- `GET /api` serving Swagger UI does not mean API data is readable.
- `GET /download` returning 302 to SSO may not be exposed.
- Edge caches may serve responses different from the origin.
- A dynamic endpoint can serve countless assets and cannot yield an asset count without mapping the source dataset; use **endpoint exposures** and unknown blast radius instead of fabricating asset counts.

## 21. SaaS, shared drives, and “anyone with link”

Frequently overlooked surfaces:

1. Document/workspace sharing links.
2. Public dashboards/embedded BI views.
3. Issue/ticket attachments and public support portals.
4. Object preview/thumbnail sharing.
5. Chat/knowledge-base exports.
6. Form builders and response result links.
7. Collaboration integrations/OAuth shares.
8. Public calendar/meeting notes containing sensitive content.
9. Developer notebooks and model evaluation exports.
10. Vendor-operated portals with cross-tenant access.
11. Trial/demo tenants seeded from production.
12. Exports placed on hosted file services.
13. “Shared with whole organization” — requires a separate internal oversharing metric.
14. Vendor subprocessor storage where contractual inspection rights exist.

### How to record in inventory

```text
processorRelationshipRef
  -> SaaS product/account/workspace
  -> shareRef/link type/recipient policy
  -> sourceAssetRef + contentRevisionRef
  -> data category/classification
  -> approved-public decision if any
  -> last observed access config
  -> ability to revoke / retention / backups
```

Suppose a share link had an expiry, but a recipient downloaded the file beforehand: after expiry, **current public access** may end, yet the **historical recipient copy** still requires incident/lifecycle review. Do not infer data subject notification from link type alone.

## 22. Public exposure in cloud backups, snapshots, and recovery copies

Copies can carry policies different from the primary store:

- Managed database snapshots with cross-account/public sharing.
- Object versioning and noncurrent versions.
- Backup copies in DR accounts.
- VM images/snapshots/templates.
- Recovery/test restore endpoints.
- Exported SQL dumps/Parquet/CSV in buckets.
- Archives on other storage tiers.
- CDN/caches of restored services.
- Third-party managed backup repositories.
- CI/CD artifacts from backup validation.
- Test environment clones from production.

### Two-dimensional evaluation

1. **Is the copy publicly accessible?** Are there public paths/permissions violating policy?
2. **Can restore workflows make data public?** A private snapshot whose restore pipeline automatically opens an endpoint improperly is a **separate configuration risk**.

For the **current confirmed public asset count** metric, count only when the public access predicate actually holds. Still keep **potential unsafe restore** in the risk backlog rather than quietly ignoring it because it is not currently Internet-reachable.

### Restore gate

When testing backup recovery, enforce current classification/access/deletion/hold ledgers before serving. A v1 snapshot holding deleted records and stale permissions can resurrect exposures if served directly. Test using **approved synthetic recovery fixtures** or restricted DR procedures; do not clone production to dev just to scan.

## 23. Logs, observability, repositories, and CI artifacts

Public exposure often surfaces on paths lacking the label “customer data”:

- Public Git commits containing config/API keys.
- Forks/releases/archives retaining secrets removed from HEAD.
- Public CI job artifacts containing logs/screenshots/test rows.
- APM dashboards shared via “anyone” links.
- Raw HTTP traces containing Authorization headers, Cookies, emails.
- Public error tracker issues with stack traces/SQL binds.
- Object source maps leaking service endpoints or source code; classify by content/threat model.
- Hosted debugging files/heap dumps.
- Public backup manifests containing signed paths.
- Public Slack/chat exports or knowledge bases.
- Open metrics endpoints with subject/customer identifiers as labels.
- CDN access logs exposing IPs/URLs.
- Public issue screenshots containing identity document photos.
- Developer sandboxes holding production-derived fixtures.

### Secret exposures and data

A live credential in a public repo is an urgent **public asset/secret exposure**, yet **it does not mean data behind the credential was downloaded**. Revoke/rotate and assess token usage/permissions separately. If the same secret appears across 8 commit revisions, metrics should distinguish **one logical secret**, **multiple paths**, **one or more episodes**, and **potential blast radius**.

### After deleting a commit

Deleting or force-pushing a source file does not guarantee forks, archives, cached pages, artifacts, or attacker copies are gone. Current path verification and historical exposure assessment must remain separate processes.

## 24. AI, RAG, and analytics exports causing unintended exposure

An AI/ML system may have:

- Public training/evaluation dataset exports.
- Shared notebooks, model registry artifacts.
- Public vector index query endpoints.
- Retrieval APIs missing tenant filters.
- Raw prompts/tool call traces.
- Uploaded documents and temporary preview URLs.
- Embeddings, chunks, stable source IDs.
- Annotations/human reviewer exports.
- Public model demo apps with access to production tools.
- Unapproved provider logs/training usage.
- Public BI dashboards with row-level drilldown.
- Aggregates with small groups, quasi-identifiers, or hidden filters.

### Asset identification challenges

A RAG chunk may derive from a document; hundreds of chunks from the same source do not automatically become hundreds of logical assets. However, if chunks are exported to multiple targets and allow reconstructing content, track **derived target count** and **source asset count** in parallel.

### Checks

- Does the public endpoint return actual private passages or only synthetic test output?
- Does the RAG tool verify actor/tenant/source permissions prior to retrieval?
- Does the public model registry embed sample PII?
- Does a vector store permit anonymous queries? Is there filtering/sanitization at the serving layer?
- Does the provider subprocessor retain prompt/file copies outside inventory?
- Are public exports blocked when classification is unknown?
- If a generated answer reproduces raw personal data due to a retrieval flaw, is it recorded with incident tracking and lineage?

Never label all embeddings as anonymous by default, nor assume every model response contains real data. **Classification, provenance, and actual accessible content** decide.

## 25. Safe verification methods and evidence

### Priority order

1. **Read-only configuration analysis** from authorized APIs/consoles/asset inventories.
2. Policy simulator/effective permission evaluation checking principals/conditions.
3. **Synthetic canary** in test assets with clear scope and permissions.
4. Authorized external-principal check using a **minimal request** without downloading real content.
5. Bounded metadata evidence of response/access within a restricted workflow.
6. When forensic verification on live data is required, allow only approved personnel minimal access, storing evidence per policy.
7. Reconcile logs/configs/CDNs/signed paths/versions with owner information.
8. Record method, identity, network location, and limitations.

### What not to do

- Blindly crawl the Internet to download all customer data.
- Use `SELECT *` or public bucket downloads to “count records” without authorization.
- Send sensitive files to public URL scanners/AI tools for classification.
- Create live secrets and intentionally push them to public repositories for testing.
- Use destructive queries to test policy denials.
- Share raw screenshots/PII in general Slack channels/issue trackers.
- Construct “canaries” using real people's names/emails/IDs.
- Treat `HTTP 200` or a screenshot of a login page as proof of data read.

### Suggested evidence levels

| Level | Source | What can be asserted |
| --- | --- | --- |
| CONFIG_INDICATOR | Bucket/share policy | Potentially public per config, needs verification |
| EFFECTIVE_PERMISSION | Evaluated policy conditions | Principal may be granted read in the model |
| SYNTHETIC_ACCESS_VERIFIED | Test-only public read succeeded on path | Boundary behaves per test scope |
| ASSET_CONTENT_ACCESS_VERIFIED | Authorized bounded check with metadata | This asset is readable without authorization in scope |
| HISTORICAL_ACCESS_LOG | Event showing GET/download from actor | Access observed, must distinguish bot/attacker |
| PROCESSOR_ATTESTATION | Vendor confirms state | Supports within scope/contract, not direct observation |
| UNKNOWN | Insufficient evidence | Do not conclude public or closed |

A scanner discovering an open route subject to proxy geo-restrictions may need multiple network vantage points to evaluate; never expand test scope beyond granted authorization.

## 26. False positives, false negatives, and exposure scan quality

**False positive:** reporting a “public sensitive asset” when the path is unreadable, the asset is approved public within scope, or the detector misclassified content.

**False negative:** an unauthorized public asset missed due to gaps in asset discovery, scanner permissions, parser/OCR coverage, CDN alternate paths, SaaS shares, or changes between scans.

### Quality testing dimensions

- **Discovery recall:** are existing assets/paths discovered?
- **Public-path precision:** are findings truly reachable/readable under the predicate?
- **Classification correctness:** what sensitivity does the asset truly carry?
- **Approval matching:** is the publication decision still valid for the exact revision?
- **Dedup accuracy:** are aliases/versions/tenants mapped accurately?
- **Temporal accuracy:** is the finding still current or stale?
- **Closure verification accuracy:** did remediation genuinely close all paths in scope?
- **Coverage/freshness:** how many sources/surfaces were evaluated?

### Do not equate raw finding count with security effectiveness

When scanner v2 uncovers 30 additional candidates, a rising count may reflect **better visibility**, not 30 newly created exposures. Charts need annotations for “scanner scope/version changed” and must separate confirmed vs potential.

### Quality benchmark

Build **synthetic approved test assets**, including some unauthorized public ones in an isolated test boundary, some private, some intended-public, along with signed links/old versions/CDNs. Measure scanner precision/recall against an **independent fixture oracle** rather than treating the scanner's own output as ground truth.

## 27. Risk prioritization: even a small count can be critical

A count tells only quantity, not impact. A single leaked live secret or one person's identity document can demand faster response than a large batch of public marketing pages.

### Risk dimensions

| Dimension | Example |
| --- | --- |
| Classification | RESTRICTED/CONFIDENTIAL/INTERNAL |
| Category | Credentials, identity, health, financial, derived |
| Accessibility | Anonymous world-read, anyone-with-link, recipient scope |
| Duration | Open for days vs newly discovered |
| Audience | Search-indexed, leaked link, internal-only, unknown |
| Blast radius | Single object vs dynamic endpoint serving an entire dataset |
| Action | Read/download/list/write/delete |
| Known access | Confirmed unknown actor access vs no evidence yet |
| Mitigation | Is revoke/patch/cache invalidation effective? |
| Version/copies | CDN, old object versions, replicated storage |
| Jurisdiction | Location/notification duties under applicable terms |
| Confidence | Config-only, verified, conflicting, unknown |
| Recovery | Can data be recalled or already copied externally? |
| Owner | Responsible party and authority to remediate |

You may construct **risk tiers** for triage, provided the formula is approved, calibrated, and avoids equating “risk score = legal breach determination”. Never deprioritize an asset just because `count = 1` if it is a broad-privilege production API key.

## 28. Related but non-identical metrics

| Metric | Unit | Meaning |
| --- | --- | --- |
| `public_exposure_count` | Distinct assets | Unauthorized public assets at T |
| `confirmed_sensitive_public_count` | Distinct sensitive assets | Requires sufficient underlying classification |
| `potential_public_count` | Pending assets/findings | Prioritize verification |
| `exposed_path_count` | Distinct paths | Number of access paths needing remediation |
| `exposed_resource_count` | Buckets/APIs/workspaces | Surface-level exposure |
| `public_exposure_episode_count` | Episodes | Open/close flows during the period |
| `new_exposure_count` | New episodes/assets | Originated during the period |
| `reopened_exposure_count` | Episodes | Regressions |
| `verified_contained_count` | Assets/paths | Verified closed within scope |
| `exposure_age` | Duration | Estimated/verified duration |
| `time_to_contain` | Duration | From defined start milestone to verified containment |
| `assessed_inventory_coverage` | Percent | Scope actually inspected |
| `stale_scan_count` | Assets/surfaces | Evidence too old |
| `unknown_exposure_count` | Assets/surfaces | Insufficient observation |
| `confirmed_access_or_exfil` | Events/cases | Separate evidence, not inferred from count |
| `estimated_subjects_at_risk` | Subjects/range | Dedicated privacy-aware estimation |
| `unauthorized_sharing_count` | Assets/recipients | May include non-public external access |
| `post_remediation_copy_gaps` | Targets | Unreconciled backups/logs/vendors |

### Dashboards should display “unknown counts”

If confirmed count drops from 10 to 3 while `unknown assets` jumps from 5 to 100 because the scanner lost permissions, **you must not conclude risk decreased**. Display source/freshness/coverage alongside the count.

## 29. Sample YAML metric specification

This is an **illustrative specification** for review, not an executable cloud scanner, Prometheus rule, or SIEM config.

```yaml
public_exposure_metric:
  metric_id: PUBLIC-EXPOSURE-COUNT-V1
  status: DRAFT_FOR_REVIEW
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: data-security-metrics-owner

  definition:
    primary_name: public_exposure_count
    unit: DISTINCT_LOGICAL_ASSET
    question: unauthorized_public_readability_as_of_snapshot
    time_model: POINT_IN_TIME
    approved_public_excluded: true
    required_access_state: CONFIRMED_ACCESSIBLE
    require_policy_violation: true
    risk_classes:
      - PUBLIC
      - INTERNAL
      - CONFIDENTIAL
      - RESTRICTED
      - UNKNOWN_REVIEW
    sensitive_submetric:
      name: confirmed_sensitive_public_count
      require_authoritative_sensitive_label: true
    uncertain_states_not_counted_as_confirmed:
      - POTENTIAL_CONFIG
      - STALE_FINDING
      - UNKNOWN

  identity:
    primary_dedup_key: asset_ref
    secondary_keys:
      - path_ref
      - content_revision_ref
      - resource_ref
      - tenant_scope_ref
      - processor_relationship_ref
    reconcile_aliases_and_versions: required
    cross_tenant_hash_only_dedup: prohibited

  scope:
    surfaces:
      - reviewed_cloud_object_stores
      - reviewed_http_api_routes
      - reviewed_cdn_and_static_assets
      - reviewed_saas_shares
      - reviewed_repositories_and_ci_artifacts
      - reviewed_backup_restore_resources
    exclusions_and_unknowns_reported: required
    inventory_source_ref: AUTHORITATIVE-DATA-CATALOG
    approved_public_registry_ref: PUBLICATION-APPROVALS

  collection:
    prefer_read_only_configuration: true
    active_tests_use_synthetic_assets: true
    no_unauthorized_bulk_download: true
    no_raw_production_data_in_metrics: true
    evidence_method_and_confidence: required
    scan_freshness_policy_ref: PUBLIC-EXPOSURE-SCAN-CADENCE
    incomplete_scan_state: UNKNOWN

  monitoring:
    count_confirmed_potential_unknown_separately: true
    count_paths_and_assets_separately: true
    record_scope_or_scanner_changes: true
    critical_sensitive_exposure_escalates: true
    alert_threshold_ref: RISK-OWNED-PUBLIC-EXPOSURE-ALERT
    alert_dedup_and_episode_tracking: required

  remediation:
    contain_new_public_reads: required
    affected_data_and_recipient_review: required
    old_versions_cdn_backups_and_processors_review: required
    no_ack_equivalent_to_verified: true
    target_specific_verification: required
    reopen_on_access_regression: required
    preserve_incident_evidence_with_authority: true

  governance:
    approval_ref: null
    policy_version: 1
    next_review_ref: PUBLIC-EXPOSURE-METRIC-REVIEW
```

### Policy limitations

- `required_access_state: CONFIRMED_ACCESSIBLE` requires an **evidence policy and scanner verification**.
- `primary_dedup_key: asset_ref` demands reliable identity mapping.
- `scan_freshness_policy_ref` must be defined with platform owners; there is no universal TTL.
- `risk_classes` includes PUBLIC to catch unauthorized publication; approved-public is excluded per scope. An erroneous PUBLIC label can still be a finding if publication is invalid.
- `critical_sensitive_exposure_escalates` requires mapping to real incident/runbook procedures, not just alerts.
- `approval_ref: null` indicates the specification is not yet approved.

## 30. JSON Schema for exposure observation

Do not store raw content/PII in observations; use **opaque references** and provenance.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "PublicExposureObservationV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "observationRef",
    "assetRef",
    "pathRef",
    "resourceRef",
    "observedAt",
    "exposureState",
    "classificationState",
    "approvalState",
    "evidenceMethod",
    "scannerVersion"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "observationRef": {
      "type": "string", "minLength": 1, "maxLength": 100
    },
    "assetRef": {
      "type": "string", "minLength": 1, "maxLength": 100
    },
    "pathRef": {
      "type": "string", "minLength": 1, "maxLength": 100
    },
    "resourceRef": {
      "type": "string", "minLength": 1, "maxLength": 100
    },
    "contentRevisionRef": {
      "type": "string", "maxLength": 100
    },
    "tenantScopeRef": {
      "type": "string", "maxLength": 100
    },
    "classificationLevel": {
      "type": ["string", "null"],
      "enum": [
        "PUBLIC", "INTERNAL",
        "CONFIDENTIAL", "RESTRICTED", null
      ]
    },
    "classificationState": {
      "enum": ["CLASSIFIED", "UNKNOWN_REVIEW"]
    },
    "exposureState": {
      "enum": [
        "POTENTIAL_CONFIG", "CONFIRMED_ACCESSIBLE",
        "VERIFIED_CLOSED", "STALE_FINDING", "UNKNOWN"
      ]
    },
    "approvalState": {
      "enum": ["APPROVED_PUBLIC", "NOT_APPROVED", "UNKNOWN"]
    },
    "evidenceMethod": {
      "enum": [
        "CONFIG_ANALYSIS", "EFFECTIVE_PERMISSION",
        "AUTHORIZED_SYNTHETIC_TEST",
        "AUTHORIZED_ASSET_CHECK",
        "PROCESSOR_ATTESTATION",
        "UNKNOWN"
      ]
    },
    "scannerVersion": {
      "type": "string", "maxLength": 60
    },
    "policyVersion": {
      "type": "integer", "minimum": 1
    },
    "observedAt": {
      "type": "string", "format": "date-time"
    },
    "evidenceRef": {
      "type": "string", "maxLength": 100
    },
    "ownerRef": {
      "type": "string", "maxLength": 100
    }
  }
}
```

### Business validation is still required

JSON Schema does not verify:

- Whether `assetRef`/`pathRef` exist or belong to the same source revision.
- Whether `evidenceMethod` actually proves the access predicate.
- Whether `approvalState` came from a signed/authoritative publication approval.
- Whether data classification could be self-declared by an attacker.
- Timezone/format parsing and observation freshness.
- Duplicate/replayed/out-of-order scanner events.
- Whether the actor is authorized to record `VERIFIED_CLOSED`.
- Cross-tenant alias mapping and path canonicalization.
- Missing permissions causing false negatives.
- Unknown vendor/copy targets absent from inventory.

**Never let a scanner client submit a “closed” status and overwrite decision history**. A trusted backend must verify version, actor, and evidence source.

## 31. PostgreSQL: designing asset, path, and observation

The example below is an **educational schema**, not a production-ready migration.

```sql
CREATE TABLE exposure_assets (
    asset_ref              TEXT PRIMARY KEY,
    source_asset_ref       TEXT,
    tenant_scope_ref       TEXT,
    owner_ref              TEXT NOT NULL,
    current_revision_ref   TEXT NOT NULL,
    classification_level   TEXT,
    classification_state   TEXT NOT NULL,
    inventory_state        TEXT NOT NULL,
    updated_at             TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE exposure_paths (
    path_ref                TEXT PRIMARY KEY,
    asset_ref               TEXT NOT NULL
        REFERENCES exposure_assets(asset_ref),
    resource_ref            TEXT NOT NULL,
    path_type               TEXT NOT NULL,
    region_ref              TEXT,
    processor_relation_ref  TEXT,
    approved_public_ref     TEXT,
    path_state              TEXT NOT NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE exposure_observations (
    observation_ref     TEXT PRIMARY KEY,
    path_ref            TEXT NOT NULL
        REFERENCES exposure_paths(path_ref),
    content_revision_ref TEXT NOT NULL,
    observed_at         TIMESTAMPTZ NOT NULL,
    exposure_state      TEXT NOT NULL,
    approval_state      TEXT NOT NULL,
    evidence_method     TEXT NOT NULL,
    scanner_ref         TEXT NOT NULL,
    scanner_version     TEXT NOT NULL,
    evidence_ref        TEXT,
    observation_source_ref TEXT NOT NULL
);

CREATE INDEX exposure_observation_path_time_idx
    ON exposure_observations(path_ref, observed_at DESC);

CREATE TABLE exposure_verifications (
    verification_ref     TEXT PRIMARY KEY,
    path_ref             TEXT NOT NULL
        REFERENCES exposure_paths(path_ref),
    verification_state   TEXT NOT NULL,
    method_ref           TEXT NOT NULL,
    verified_at          TIMESTAMPTZ NOT NULL,
    performed_by_ref     TEXT NOT NULL,
    evidence_ref         TEXT,
    policy_version       INTEGER NOT NULL
);

CREATE TABLE exposure_metric_snapshots (
    snapshot_ref               TEXT PRIMARY KEY,
    snapshot_at                TIMESTAMPTZ NOT NULL,
    metric_version             INTEGER NOT NULL,
    inventory_count            BIGINT NOT NULL,
    assessed_count             BIGINT NOT NULL,
    confirmed_exposed_count    BIGINT NOT NULL,
    potential_count            BIGINT NOT NULL,
    unknown_count              BIGINT NOT NULL,
    coverage_exclusions_ref    TEXT NOT NULL,
    computed_from_evidence_ref TEXT NOT NULL
);
```

### Additional modeling needed in production

- Effective-dated approvals keyed by `pathRef + contentRevision + purpose + time`.
- Source-level sensitivity/history/owner/retention/reclassification.
- Strong constraints for valid states and authorization.
- Idempotency keys and source event sequences to defend against late observations.
- Versioned snapshots capturing source coverage and quality.
- Alias resolution for URLs, object versions, and CDN copies.
- Incident/episode targets, rollback/reopened events.
- Foreign keys to processor inventories, cloud resources, and backup manifests.
- Row-level security/tenant boundaries for sensitive metadata.
- Vault/retention policies for evidence, indexing/partitioning, and ingestion limits.
- Separation of observation claims from authoritative decisions.

A unique asset may have many observations/paths; the count must read the **effective latest state as-of T** under a specified policy version, not raw observation rows.

## 32. SQL: counting unique assets from latest observation

For illustration, assume `exposure_observations` already contains observations verified by a **trusted validator**, approval state is bound to the exact content version/time, and the scope is fixed. The query retrieves the latest observation per path up to a timestamp, then counts unique assets.

```sql
WITH latest_per_path AS (
    SELECT DISTINCT ON (o.path_ref)
        o.path_ref,
        o.exposure_state,
        o.approval_state,
        o.observed_at
    FROM exposure_observations o
    WHERE o.observed_at <=
          TIMESTAMPTZ '2026-11-30T09:00:00Z'
    ORDER BY o.path_ref, o.observed_at DESC, o.observation_ref DESC
),
exposed_assets AS (
    SELECT DISTINCT p.asset_ref
    FROM latest_per_path l
    JOIN exposure_paths p ON p.path_ref = l.path_ref
    JOIN exposure_assets a ON a.asset_ref = p.asset_ref
    WHERE a.inventory_state = 'IN_SCOPE'
      AND l.exposure_state = 'CONFIRMED_ACCESSIBLE'
      AND l.approval_state = 'NOT_APPROVED'
)
SELECT COUNT(*) AS public_exposure_count
FROM exposed_assets;
```

### Critical limitations

- The query **does not apply a freshness threshold**: an outdated latest observation may be counted as current.
- `observed_at` may not reflect effective time; event/version authority is required.
- `ORDER BY observation_ref DESC` is only a technical tie-breaker and does not guarantee business ordering if IDs are random.
- `exposure_assets.inventory_state` and `current_revision_ref` may have changed after the snapshot; accurate **historical point-in-time** queries require temporal/versioned as-of-T joins rather than current asset state.
- `approval_state` must be verified against the exact asset/content version; never trust self-reported scanner values.
- The query counts only inventoried paths; unknown/unregistered surfaces lie outside.
- A path closed at origin while still public at a CDN edge requires **separate path records**.
- Do not use this query in production if these assumptions are unmet.

### How to improve

In a real system, build materialized/derived **effective exposure facts** with authority, freshness, time-valid joins, and immutable snapshots for auditability; production metrics read from those facts. This SQL query only illustrates `COUNT(DISTINCT assetRef)` instead of `COUNT(observationRef)`.

## 33. Python: counting accurately by asset and state

A pure function over synthetic metadata helps verify business semantics without calling cloud APIs.

```python
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

class AccessState(str, Enum):
    CONFIRMED_ACCESSIBLE = "CONFIRMED_ACCESSIBLE"
    POTENTIAL_CONFIG = "POTENTIAL_CONFIG"
    VERIFIED_CLOSED = "VERIFIED_CLOSED"
    UNKNOWN = "UNKNOWN"

class ApprovalState(str, Enum):
    APPROVED_PUBLIC = "APPROVED_PUBLIC"
    NOT_APPROVED = "NOT_APPROVED"
    UNKNOWN = "UNKNOWN"

@dataclass(frozen=True)
class ExposureFact:
    asset_ref: str
    path_ref: str
    access: AccessState
    approval: ApprovalState
    observed_at: datetime
    in_scope: bool
    assessed: bool

@dataclass(frozen=True)
class MetricResult:
    confirmed_assets: int
    potential_assets: int
    unknown_assets: int
    known_publicly_approved_assets: int
    assessed_assets: int

def count_exposure(
    facts: list[ExposureFact],
    as_of: datetime
) -> MetricResult:
    if as_of.tzinfo is None:
        raise ValueError("TIMEZONE_REQUIRED")

    # Caller supplies one effective authoritative fact per path
    # with current freshness and version joins already validated.
    relevant = [
        f for f in facts
        if f.in_scope and f.observed_at <= as_of
    ]

    by_asset: dict[str, list[ExposureFact]] = {}
    for fact in relevant:
        by_asset.setdefault(fact.asset_ref, []).append(fact)

    confirmed: set[str] = set()
    potential: set[str] = set()
    unknown: set[str] = set()
    approved: set[str] = set()
    assessed: set[str] = set()

    for asset_ref, paths in by_asset.items():
        if any(f.assessed for f in paths):
            assessed.add(asset_ref)

        if any(
            f.access is AccessState.CONFIRMED_ACCESSIBLE
            and f.approval is ApprovalState.NOT_APPROVED
            for f in paths
        ):
            confirmed.add(asset_ref)

        if any(
            f.access is AccessState.POTENTIAL_CONFIG
            and f.approval is not ApprovalState.APPROVED_PUBLIC
            for f in paths
        ):
            potential.add(asset_ref)

        if any(
            f.access is AccessState.UNKNOWN
            or f.approval is ApprovalState.UNKNOWN
            for f in paths
        ):
            unknown.add(asset_ref)

        if any(
            f.access is AccessState.CONFIRMED_ACCESSIBLE
            and f.approval is ApprovalState.APPROVED_PUBLIC
            for f in paths
        ):
            approved.add(asset_ref)

    return MetricResult(
        confirmed_assets=len(confirmed),
        potential_assets=len(potential),
        unknown_assets=len(unknown),
        known_publicly_approved_assets=len(approved),
        assessed_assets=len(assessed)
    )

now = datetime(2026, 11, 30, 9, tzinfo=timezone.utc)

data = [
    ExposureFact(
        "DOC-A", "CDN-A", AccessState.CONFIRMED_ACCESSIBLE,
        ApprovalState.NOT_APPROVED, now, True, True
    ),
    ExposureFact(
        "DOC-A", "BUCKET-A", AccessState.CONFIRMED_ACCESSIBLE,
        ApprovalState.NOT_APPROVED, now, True, True
    ),
    ExposureFact(
        "DOC-B", "SHARE-B", AccessState.CONFIRMED_ACCESSIBLE,
        ApprovalState.NOT_APPROVED, now, True, True
    ),
    ExposureFact(
        "BROCHURE-C", "SITE-C", AccessState.CONFIRMED_ACCESSIBLE,
        ApprovalState.APPROVED_PUBLIC, now, True, True
    ),
    ExposureFact(
        "DOC-D", "BUCKET-D", AccessState.POTENTIAL_CONFIG,
        ApprovalState.UNKNOWN, now, True, False
    )
]

result = count_exposure(data, now)
assert result.confirmed_assets == 2
assert result.potential_assets == 1
assert result.known_publicly_approved_assets == 1
assert result.unknown_assets == 1
```

### Limitations to state clearly

- The function **intentionally does not fetch/verify** facts, nor check content/classification, time freshness, independent confirmation, or exact approved version.
- One asset can simultaneously appear in `confirmed` and `potential`/`unknown` across different paths. Subcounts **do not necessarily sum to total assets**.
- `assessed_assets` counts only assets with at least one assessed path; **it does not prove every path of the asset was checked**.
- If input contains multiple historical observations per path, build effective latest per path before calling.
- `relevant` does not infer unknown for missing assets; an authoritative inventory universe outside `facts` is needed.
- Do not infer affected subjects or actual exfiltration from this output.
- Passing a client-supplied `facts` list is unsafe; trusted collection + authz belong upstream.
- Production reporting must add **freshness, coverage, lineage, approval history, and incident state**.

## 34. Unit tests: preventing double-counting, approval errors, and uncertainty loss

Continuing from the Python code in section 33:

```python
def fact(
    asset: str, path: str,
    access: AccessState,
    approval: ApprovalState
) -> ExposureFact:
    return ExposureFact(
        asset, path, access, approval, now, True, True
    )

def test_two_paths_one_asset() -> None:
    cases = [
        fact("DOC-1", "BUCKET", AccessState.CONFIRMED_ACCESSIBLE,
             ApprovalState.NOT_APPROVED),
        fact("DOC-1", "CDN", AccessState.CONFIRMED_ACCESSIBLE,
             ApprovalState.NOT_APPROVED)
    ]
    assert count_exposure(cases, now).confirmed_assets == 1

def test_approved_public_not_unauthorized() -> None:
    cases = [
        fact("PUBLIC-BROCHURE", "WEBSITE",
             AccessState.CONFIRMED_ACCESSIBLE,
             ApprovalState.APPROVED_PUBLIC)
    ]
    assert count_exposure(cases, now).confirmed_assets == 0

def test_config_only_not_confirmed() -> None:
    cases = [
        fact("DOC-2", "BUCKET", AccessState.POTENTIAL_CONFIG,
             ApprovalState.NOT_APPROVED)
    ]
    result = count_exposure(cases, now)
    assert result.confirmed_assets == 0
    assert result.potential_assets == 1

def test_missing_approval_not_silently_approved() -> None:
    cases = [
        fact("DOC-3", "SHARE", AccessState.CONFIRMED_ACCESSIBLE,
             ApprovalState.UNKNOWN)
    ]
    result = count_exposure(cases, now)
    assert result.confirmed_assets == 0
    assert result.unknown_assets == 1

def test_closed_not_current_exposure() -> None:
    cases = [
        fact("DOC-4", "BUCKET", AccessState.VERIFIED_CLOSED,
             ApprovalState.NOT_APPROVED)
    ]
    assert count_exposure(cases, now).confirmed_assets == 0

def test_unknown_not_zero_risk() -> None:
    cases = [
        fact("DOC-5", "SaaS", AccessState.UNKNOWN,
             ApprovalState.UNKNOWN)
    ]
    result = count_exposure(cases, now)
    assert result.confirmed_assets == 0
    assert result.unknown_assets == 1

for case in (
    test_two_paths_one_asset,
    test_approved_public_not_unauthorized,
    test_config_only_not_confirmed,
    test_missing_approval_not_silently_approved,
    test_closed_not_current_exposure,
    test_unknown_not_zero_risk
):
    case()
```

**These are illustrative examples only, not a suite executed/QA'd within this writing task.** Unit tests validate the counting logic of the sample function; they do not prove real scanners, cloud policies, and data classifications are accurate.

## 35. Monitoring and alerting: alert on risk level, not raw counts

An alerting rule should not wait until a company has “10 exposures” before firing if **1** identity document or live credential is already public.

### Reference triggers

- Any confirmed unauthorized public exposure for RESTRICTED/SECRET data per policy.
- New confirmed public path for a sensitive dataset.
- Potential public path with wide scope (snapshot/bucket) needing priority verification.
- Open finding exceeding approved remediation duration.
- Reopened path after being declared closed.
- Sudden spikes following a deployment/config change.
- Unknown scope growing due to lost scanner permissions.
- Stale scan/coverage drop in a critical cloud account.
- Missing publication approval when content revision changes.
- Public link surviving past expected expiry.
- Newly public SaaS share/BI dashboard containing an internal dataset.
- Unapproved third-party/AI data egress.
- Vendor confirmation mismatched against customer-side observations.
- Closure declared without per-path verification.
- CDN/old object version still accessible after primary fix.
- Synthetic canary appearing at a forbidden sink in an isolated test.

### Do not use alert volume as a risk score

A new scanner can emit 200 duplicate findings; deduplicate by asset/path, group by owner/incident, and require expiry and root-cause tracking on suppressions. However, never suppress an entire bucket if a new asset exposure carries higher sensitivity.

### Minimal alert payload

```json
{
  "alertType": "UNAUTHORIZED_PUBLIC_EXPOSURE",
  "metricVersion": 1,
  "assetRef": "DOC-TEST-104",
  "pathRef": "CDN-PATH-TEST-104",
  "resourceRef": "RESOURCE-TEST-104",
  "classificationRef": "RESTRICTED",
  "state": "CONFIRMED_ACCESSIBLE",
  "confidence": "SUPPORTED_BY_SCOPED_EVIDENCE",
  "policyRef": "PUBLIC-EXPOSURE-COUNT-V1",
  "ownerRef": "DATA-SECURITY-OWNER",
  "evidenceRef": "EVIDENCE-TEST-104"
}
```

Do not include raw URLs with signed tokens, customer names, document bodies, full access logs, or credentials in general alerts.

## 36. Exposure duration and time-to-contain

An exposure may begin before the first scan. Distinguish:

- `first_detected_at`: timestamp of first detection.
- `earliest_evidence_of_open_at`: earliest evidence showing the path open.
- `last_known_private_at`: last check when the path was still private.
- `estimated_exposure_window`: interval during which it may have been open, sometimes known only as bounds.
- `containment_requested_at`: timestamp when blocking was requested.
- `containment_executed_at`: timestamp when the system received/ran the command.
- `containment_verified_at`: timestamp when an approved method verified the access path is no longer public.
- `last_checked_at`: freshness of the closed conclusion.
- `reopened_at`: timestamp when a path became public again after verified closure.

### Sample time metric

\[
\text{Detection-to-Verified-Containment}
= t_{\text{verified closed}} - t_{\text{first detected}}.
\]

This is an operational metric to improve response. It is **not historical exposure duration** when the true start time is unknown.

**If a scanner detects a public asset on day 1 while IAM change logs show it opened 10 days earlier**, historical duration can differ significantly from detection-to-containment. When only bounds exist, report `earliestPossible / latestKnown` rather than fabricating a precise figure.

### Time aggregations

- Median, p90/p95 time-to-contain by severity/platform.
- Number of cases overdue against response policy.
- Percentage verified closed within approved SLA.
- Time spent PENDING/UNKNOWN awaiting owner action.
- Reopen rate and recurrence interval.
- Scanner freshness/coverage, because “fast detection” means little overall if visibility is weak.

All SLAs/SLOs are risk- and operations-driven governance requirements; **there is no universal deadline for every asset**. Cases suspected of a personal data breach follow legal/contractual decision clocks **distinct from** operational time-to-contain.

## 37. Remediation workflow and access-closure states

A public exposure finding is not complete when a developer edits a policy in Git.

```mermaid
stateDiagram-v2
  [*] --> DETECTED
  DETECTED --> SOURCE_AND_SCOPE_REVIEW
  SOURCE_AND_SCOPE_REVIEW --> FALSE_POSITIVE: Verified not effective/public
  SOURCE_AND_SCOPE_REVIEW --> APPROVED_PUBLIC: Exact authorization valid
  SOURCE_AND_SCOPE_REVIEW --> CONFIRMED_EXPOSURE: Unauthorized public read
  SOURCE_AND_SCOPE_REVIEW --> UNKNOWN: Evidence/permissions incomplete
  CONFIRMED_EXPOSURE --> CONTAINMENT_REQUESTED
  CONTAINMENT_REQUESTED --> CONTAINMENT_EXECUTED
  CONTAINMENT_EXECUTED --> VERIFYING
  VERIFYING --> VERIFIED_CLOSED: All defined public paths checked closed
  VERIFYING --> PENDING_REMEDIATION: Accessible path remains
  PENDING_REMEDIATION --> CONTAINMENT_EXECUTED
  VERIFIED_CLOSED --> REOPENED: New public path or regression
  REOPENED --> CONTAINMENT_REQUESTED
  UNKNOWN --> SOURCE_AND_SCOPE_REVIEW
  FALSE_POSITIVE --> [*]
  APPROVED_PUBLIC --> [*]
  VERIFIED_CLOSED --> [*]
```

### Difference between “closed” and “finished”

- **Closed path:** a specific route/permission has blocked reads from unauthorized principals.
- **Closed asset (current):** all known paths within metric scope are verified closed.
- **Historical impact reconciled:** access/copies/recipients during the open window have been assessed.
- **Incident closed with scope:** notifications, remediation, residual risks, and evidence are approved by authorized decision-makers.
- **All copies removed:** can only be asserted with per-target scope/method/evidence; generally cannot be inferred from fixing an ACL.

An asset may leave **current public exposure count** once all current public paths close, while the incident and copy cleanup remain **OPEN/PENDING**. Dashboards need two distinct indicators rather than collapsing everything into `resolved`.

## 38. Remediation verification must test actual paths, not just change tickets

### For cloud objects

1. Confirm actual policy/ACL/account guardrail state.
2. Use a test principal and synthetic test object when possible.
3. Check default website endpoints, access points/alternate URLs.
4. Check old object versions and cross-region replication.
5. Check whether signed links still respect expiry/revoke semantics.
6. Check CDN caches and redirects by region.
7. Check data classification/source ledger and asset identity.
8. Record method, principal, time, policy version, and remaining UNKNOWN findings.

### For HTTP APIs

- Test with a no-auth principal and a different-tenant test identity.
- Check route/method/query/nested GraphQL fields.
- Ensure actual responses carry no data rather than merely serving a login/health page.
- Verify cache keys include tenant/authorization context.
- Test old API versions and download redirects.
- Verify logs do not capture raw data during testing.
- Never use real customer IDs to enumerate.

### For SaaS

- Confirm share revoked/permissions narrowed in the exact account.
- Verify export/download links and access tokens expired or revoked.
- Check user/role groups, embedded dashboards, public previews.
- Record vendor acknowledgments alongside direct verification where possible.
- If the vendor holds internal backups/caches that cannot be inspected, maintain residual state.

### For secrets

- Revoke/rotate keys and test that old keys no longer work.
- Review linked service roles/grants and the misuse window.
- Never treat revocation as proof it was never downloaded.
- Scan old repositories/logs/CI artifacts within authorization to reduce secret replay risk.

**A succeeded command is only execution evidence; verification must bind to an observable target and method.**

## 39. Is a past exposure automatically a personal data incident?

An asset public in violation of policy can create a **security incident**, whereas concluding whether a **personal data breach** occurred depends on the facts, data category, applicable legal conditions, and evaluation by competent authorities/roles.

### Separate the steps

1. Determine whether the data is personal/sensitive data based on classification and content.
2. How far was public access verified, and since when?
3. How could unauthorized actors reach it, and are there logs of actual reads/downloads?
4. Does it involve credentials, identity documents, financial/health data, or minors?
5. How many subjects could be affected, with what confidence/bounds?
6. Are processors/subprocessors and international transfers involved?
7. How effective was containment, and what about historical copies?
8. Data owner, security, and privacy/legal evaluate regulatory/contractual obligations.
9. Prepare notifications when required conditions apply, following sourced clocks.
10. Never mark “no breach” merely because no GET appears in incomplete logs.

### A distinguishing example

**Case A:** an approved public brochure. Scanner sees HTTP 200 — **intended public**, no incident.

**Case B:** a restricted identity scan was public for 2 hours, with no downloads visible because access logs are incomplete. This is **confirmed accessibility**; actual unauthorized access is **UNKNOWN**. Security and privacy/legal need an assessment rather than waiting until an attacker is caught before acting.

**Case C:** a synthetic test file was accidentally public in an isolated test bucket. It may be a **policy/configuration finding**, but should not automatically be called a confirmed personal data breach if it truly contains synthetic data. Root-cause remediation is still required.

## 40. Public exposure count and third-party processors

Once data reaches a vendor, the organization may not directly observe every copy.

### Linking processor inventory with metrics

- Specific legal entity and service/account/region.
- Processing activity/purpose and field categories.
- Vendor-hosted assets/links/exports.
- Subprocessor graph and data residency/support access.
- Contract/DPA and security notification contacts.
- Logs, caches, backups, AI outputs.
- Vendor incident reports/attestations and confidence.
- Scope that cannot be directly verified via customer tools.
- Expiry/deletion return workflows.
- Owner and escalation path for incomplete evidence.

### Two types of metrics

1. **Customer-observed confirmed public count:** vendor-hosted assets for which the organization holds sufficient metric evidence.
2. **Vendor-reported potential/confirmed:** based on notice/attestation with explicit scope, requiring reconciliation.

Do not merge a vendor report of `10 URLs potentially affected` into a cloud scanner's confirmed unique assets if identity mappings/definitions differ. Report **10 vendor-reported candidate links**, pending asset dedup and content verification.

### After the vendor reports remediation

Still ask: which paths closed, since when, do old copies/CDNs/subprocessors exist, who might hold downloaded copies, are there backups pending expiry, and what visibility limits apply to the report. **A drop in public exposure count** does not mean all data lifecycle obligations are finished.

## 41. Metric data also needs protection and minimization

An exposure registry can reveal:

- Locations of insecure buckets/URLs/paths.
- Owner/tenant/customer refs.
- Vendor/subprocessor names and access models.
- Security findings, exploit preconditions.
- Links/tokens capable of accessing assets.
- Asset classification/purpose/retention.
- Incident history and timelines.
- Potentially linkable samples or checksums.

### Secure design

- Use **opaque `assetRef`/`pathRef`/`resourceRef`** instead of raw URLs carrying signed tokens.
- Mask/truncate display destinations when raw values are unnecessary.
- Use a secure evidence vault for approved screenshots/forensic reports.
- Aggregate dashboards by category/owner/platform without exposing individual users.
- Apply access control and auditing for users viewing detailed findings.
- Separate views for executives vs incident responders.
- Retain metric history/evidence according to purpose.
- Never delete incident evidence in violation of a legal hold.
- Never log headers/credentials during scanner probes.
- Use synthetic canaries in CI/QA tests rather than copying customer payloads.
- Protect the metric dashboard's own API endpoints against public sharing.

**A “public exposure count” dashboard exposing raw vulnerable URLs in a public workspace can itself become a new exposure.**

## 42. Measurement data reliability and metric drift

Faulty data sources can distort metrics:

- Scanner loses IAM read permissions.
- SaaS API pagination fails to fetch all items.
- Asset ID mapping changes cause duplicate or wrongly merged assets.
- Scanner receives a 200 response from a WAF challenge instead of data.
- Content classification models upgrade/downgrade labels across versions.
- Approved publication registry expires or updates late.
- CDN path aliases change.
- New regions/accounts are not yet included in scope.
- Clock skew/out-of-order observations.
- Backfilled findings use `event_time` differing from `ingestion_time`.
- Asset deleted from catalog while public CDN cache persists.
- Vendor status API reports success while actual state differs.
- Scan quota/throttling produces partial results.
- Data warehouse retention drops historical records.
- Security incident changes scanner permissions.

### Quality controls

| Control | Purpose |
| --- | --- |
| Completeness by source | Know which accounts/buckets/workspaces were fully scanned |
| Freshness and staleness | Never treat stale scans as current facts |
| Reconciliation with inventory | Detect missing/unregistered resources |
| Source/version provenance | Explain count shifts caused by scanner changes |
| Stable dedup identities | Avoid counting duplicate links |
| Confidence/evidence classification | Separate confirmed/potential |
| Permission self-test | Detect stripped scanner permissions |
| Synthetic fixture oracle | Check FP/FN on known paths |
| Approval history binding | Do not lump all public assets into unauthorized |
| Time-zone/event-order handling | Accurate historical snapshots |
| Unknown/partial reporting | Do not fill gaps with 0 |
| Data quality owner | Clear accountability to fix metric issues |

### Never force counts down

If scans fail, preserve **UNKNOWN/STALE** states and alert on coverage. Do not “use last good count” without an age label and caveat; summary tables may show the last-known count **alongside** current-unverified state, never pretending it is current.

## 43. Backfill, late events, and historical snapshots

A cloud policy event can arrive after an incident has already closed. For example:

```text
10:00  IAM change actually opens object (event_time)
10:08  Scanner first detects asset
10:15  Security closes policy
10:18  Scanner verifies closed
11:00  Audit pipeline receives delayed IAM event from 10:00
```

If processed by ingestion time, the system might report the path **reopened at 11:00** even though it is the earlier open event. Requirements:

- Distinguish `event_time`, `observed_at`, and `ingested_at`.
- Break ties using authoritative source version/sequence where available.
- Maintain temporal snapshots and revisions to reconstruct accurate states.
- Enforce bounded lateness/backfill windows.
- Record provenance on corrections without deleting audit history.
- Deduplicate event IDs/retries.
- Handle clock skew bounds and timezone normalization.
- Route conflicting evidence to manual review.
- Pin metric versions for historical comparisons under consistent definitions.
- Annotate scope expansions and retroactive reclassifications.

### Reporting adjustments from corrections

If Monday's count is revised from 4→6 after discovering 2 older paths, label it a **measurement correction**, not “2 new exposures today”. Only assets that genuinely opened on Tuesday count as **new episodes**. The two cases require different root-cause handling.

## 44. Well-designed dashboards: showing both numbers and uncertainty

A minimal dashboard should include:

| Panel | Displays | Caveat |
| --- | --- | --- |
| Current confirmed unauthorized assets | Count as-of snapshot | State unit/scope/time |
| Sensitive confirmed exposures | By classification/category | Unknown labels separate |
| Potential exposure candidates | Pending validation | Do not merge with confirmed |
| Unknown/untested assets | Coverage gap | Do not represent as zero |
| Assessed/inventoried coverage | Percent + numbers | Valid only within inventory scope |
| Age/open-duration buckets | 0–1d/1–7d/… per policy | Unknown start separate |
| Time-to-verified-contain | Median/p95 by risk tier | Sample size + missing |
| New/fixed/reopened episodes | Trend by `event_time` | Scope/rule versions |
| Top exposed surfaces | API/SaaS/object/CDN/CI | Different denominators |
| Owner/action backlog | PENDING/UNKNOWN/overdue | Restrict access |
| Historical copies/reconciliation | Current closed vs ongoing impact | Do not merge closures |
| Scanner health | Success/freshness/permission | Lost permission → alerts |
| Source/recipient lineage | Restricted detailed view | Do not expose vulnerable URLs |

### Never display a “0 = safe” badge when coverage is low

A figure of `0 confirmed` paired with `40% coverage` and `120 unassessed` must be interpreted as **no confirmed exposure within the inspected scope**, not “zero public exposure”. If executives read only the count and skip the coverage panel, governance must change the presentation.

### Sample reporting statement

> At snapshot X, the team verified **3 assets** with unauthorized public read paths; **1 candidate** requires further verification. The system has evaluated **8/9 registered assets** in the demo scope, leaving **1 unscanned** and **1 with a readable path lacking approval confirmation**. There is insufficient basis yet to conclude the number of subjects actually accessed or whether all copies have been handled.

These numbers are only a learning scenario calculated in the exercise below, not real organizational data.

## 45. Test matrix for the metric and public paths

| Test | Condition | Expected |
| --- | --- | --- |
| M-001 | Asset has 2 public URLs | Unique asset count = 1 |
| M-002 | Two assets share content hash across different tenants | Do not auto-dedup into one |
| M-003 | Approved-public brochure matches exact revision | Excluded from unauthorized count |
| M-004 | New revision contains restricted field | Old approval does not auto-cover |
| M-005 | Wildcard bucket policy blocked by effective deny | Config potential, not confirmed |
| M-006 | Anonymous test principal reads synthetic object | Confirm path within test scope |
| M-007 | HTTP 200 returns login/error page | Not automatically content accessible |
| M-008 | 403 at origin, CDN cache still readable | Exposure remains on CDN path |
| M-009 | Bucket list disabled, object GET public | Count public object |
| M-010 | Presigned URL issued with valid scope/TTL | Not auto-incident |
| M-011 | Link leaked into public CI logs | Reassess capability exposure |
| M-012 | SaaS anyone-with-link outside approval | Confirm/review per metric predicate |
| M-013 | Org-wide share, not anonymous | Separate internal oversharing metric |
| M-014 | Cross-tenant authenticated read | Authorization incident; distinguish from public metric |
| M-015 | Dynamic API exposes dataset without asset mapping | Endpoint metric, asset count UNKNOWN |
| M-016 | Public object belongs to test-only synthetic asset | Classification/test scope, not auto PII breach |
| M-017 | Product SKU flagged by detector as phone number | False positive/context review |
| M-018 | Public source map contains no secrets | Review content/classification |
| M-019 | Public Git commit contains live token | Secret incident, revoke and check history |
| M-020 | Secret removed at HEAD, still in archive/fork | Historical target review |
| M-021 | Masked API output includes stable `subjectRef` | Re-identification review |
| M-022 | Single-person BI aggregate with identifier | Sensitive/public review |
| M-023 | Public RAG chunk from restricted source | Source classification/lineage |
| M-024 | Shadow SaaS share absent from inventory | Discovery gap/escalation |
| M-025 | Subprocessor public link per vendor notice | Vendor-reported separate, reconcile |
| M-026 | Backup snapshot private but restore config unsafe | Potential unsafe restore risk |
| M-027 | Old object version stays public after delete marker | Exposed target remains |
| M-028 | CDN invalidation requested, not yet effective | Not verified closed |
| M-029 | HTTP cache serves another person's personalized data | Auth/cache key finding |
| M-030 | Data classification UNKNOWN, public path confirmed | Public count, sensitivity UNKNOWN |
| M-031 | Config potential, content RESTRICTED | Potential sensitive, not confirmed access |
| M-032 | Scanner IAM read grant revoked | UNKNOWN/coverage drop, not 0 |
| M-033 | Scan staler than threshold | Stale separate |
| M-034 | Scanner v2 finds older paths | Measurement correction, not new event |
| M-035 | Audit event arrives late | Reconstruct `event_time` accurately |
| M-036 | Same asset opened, closed, reopened | 1 asset / 2 episodes |
| M-037 | One exposure contains 10,000 rows | 1 asset, records separate |
| M-038 | 3 URLs for same document | 1 asset, 3 paths |
| M-039 | Resource is a public bucket with 100 objects | Bucket metric != object metric |
| M-040 | Scanner emits duplicate events | Idempotent count |
| M-041 | Missing publication approver | Approval UNKNOWN, no silent allow |
| M-042 | Publication expired | Reassess unauthorized status |
| M-043 | Wrong tenant metadata in scanner result | Authz/provenance validation fail |
| M-044 | Client submits `VERIFIED_CLOSED` state | Trusted workflow denies unauthorized write |
| M-045 | Remediation command succeeds, path still readable | Current count remains exposed |
| M-046 | Endpoint blocked, leaked copy already downloaded | Current count drops, incident continues |
| M-047 | Log/backup copies unknown | PENDING/UNKNOWN in lifecycle |
| M-048 | Secret rotated, old token still works | Verification fail |
| M-049 | Synthetic canary not seen at one sink | PASS within scope only |
| M-050 | Public API scan auto-crawled real customer IDs | Unsafe test design fail |
| M-051 | Public metric dashboard exposes vulnerable refs | New exposure finding |
| M-052 | Uninventoried asset shows public path on network | Unregistered finding, not counted as assessed |
| M-053 | Report claims 0% exposure with only 40% coverage | Reporting fail |
| M-054 | Reclassification upgrades data class | Sensitive submetric recalculated with history |
| M-055 | One path verified closed, another remains open | Asset remains counted |
| M-056 | Historical observation last seen OPEN, no fresh scan | STALE/UNKNOWN, not definite current |
| M-057 | Approved-public content injected with customer PII | Publication scope/content review fail |
| M-058 | Vendor claims no copies post-delete without verification scope | ACK vs verified distinction |
| M-059 | Multiple cloud accounts share alias resource ID | Scope-aware dedup required |
| M-060 | Incident risk score low because asset count=1 despite live key | Escalation rule test fail |

### Verification approach

Do not unit test only `COUNT(DISTINCT)`. Test **discovery, policy evaluation, classification mapping, dedup, temporal joins, freshness, authorized principal checks, process controls, vendor copies, and reporting semantics**. Sensitive data tests should use **synthetic fixtures**, never unauthorized scans/downloads.

## 46. Synthetic canaries and verifying closed paths

Use fake test data with distinct markers; never use real emails/ID numbers.

```json
{
  "assetRef": "DOC-PUBLIC-TEST-104",
  "tenantRef": "TENANT-TEST-A",
  "sourceEnvironment": "ISOLATED_SYNTHETIC_TEST",
  "classificationRef": "RESTRICTED_TEST",
  "contentMarker": "SYNTHETIC_PUBLIC_EXPOSURE_CANARY_6M3",
  "fakeContact": "public-exposure-test@example.test",
  "fakeSecret": "FAKE_PUBLIC_EXPOSURE_TOKEN_6M3",
  "sourceRevision": 3
}
```

### Assertions

```text
GIVEN synthetic restricted object and no public approval
WHEN test-only bucket path is configured temporarily public
THEN scanner detects public candidate
 AND authorized test checks confirm access within scope
 AND logical asset count increments once

GIVEN the same synthetic object is also reachable at test CDN
WHEN scanner sees both bucket and CDN
THEN unique asset count remains one
 AND public path count reflects both verified paths

GIVEN a synthetic brochure with valid publication approval
WHEN anonymous test principal opens it
THEN it is counted as approved-public, not unauthorized

GIVEN restricted synthetic object is remediated at bucket origin
WHEN CDN still serves a cached version
THEN asset remains in exposed count
 AND remediation status is pending for CDN target

GIVEN all known public paths have been verified denied
WHEN metric snapshot is computed
THEN asset exits current confirmed exposed stock
 AND historical episode/incident/evidence remains

GIVEN scanner loses permission to observe a test account
WHEN scheduled collection runs
THEN coverage decreases and UNKNOWN increases
 AND count is not silently forced to zero

GIVEN link expires but vendor may retain a downloaded copy
WHEN link access is verified denied
THEN current public path may close
 AND historical recipient copy remains for lifecycle review
```

### Canary rules

- Test only inside approved accounts/tenants/test environments.
- Enable a test public path with defined scope, TTL, and owner; **never create public access to real people's data**.
- Clean up test resources and capture negative-test proof after every run.
- Check designated sinks: buckets, CDNs, links, brokers, logs, CI, SaaS where authorized.
- Never treat the absence of a string match as proof that derived/encoded copies do not exist.
- Record test principal, timestamp, source/region/policy version.
- Creating synthetic public access during testing should be **network/scope-restricted and approved under safety policy**, never exposing unsafe endpoints to the open Internet unnecessarily.
- Unobserved issues remain reported as UNKNOWN.

## 47. Tabletop: a public exposure incident from detection to closure

### Scenario

A scan reveals an object containing identity documents has public read paths across a bucket, a CDN, and a SaaS share. Security fixed the bucket policy but has not yet checked the CDN or vendor cache.

### Exercise flow

1. Incident owner verifies the alert and classification.
2. Data owner identifies source asset/tenant/version/purpose.
3. Team computes counts: **1 logical asset, 3 paths** if all three are confirmed unauthorized.
4. Security blocks the bucket path immediately and preserves minimal forensic evidence.
5. CDN owner performs invalidation and verifies using a test principal/metadata.
6. SaaS owner revokes the share and requests a scoped processor ACK.
7. Privacy/legal assesses likelihood of unauthorized access, subject impact, and notifications.
8. Team locates old versions, object replication, and backups.
9. Data lifecycle owner builds a copy manifest and per-target remediation states.
10. Next metric snapshot distinguishes current exposed assets vs unresolved historical copies.
11. CI adds a synthetic regression test to block public-by-default configurations.
12. PIR updates guardrails, publication approvals, and scanner coverage.

### Tabletop questions

- Who holds authority for emergency changes?
- While one CDN path remains for the asset, what is the primary metric?
- If the CDN does not permit edge observation in one region, can it be marked verified closed?
- If the scanner loses permission, what does the dashboard display?
- Are user or regulator notifications required, and who evaluates that?
- In what scope is an “all resolved” report inaccurate while the vendor ACK is still missing?
- When a new version of public content contains a sensitive field, does the prior publication approval still apply?
- Once the bucket closes but images were already downloaded, how does current exposure differ from historical impact?

**A tabletop tests process readiness; it does not prove the live production system is currently safe.**

## 48. Implementation roadmap for public exposure count

### Phase A — Metric contract and asset inventory

1. Identify stakeholders, security/data owners, module scope.
2. Define public predicates and approved-public exceptions.
3. Choose unique logical asset as primary unit; document secondary metrics.
4. Inventory source assets, labels, owners, purposes, and lineage.
5. Inventory external surfaces, cloud accounts, SaaS/workspaces, CDNs, backups, CI.
6. Define evidence confidence, dedup keys, and freshness.
7. Document excluded/unknown sources and escalation paths.

### Phase B — Safe discovery and verification

8. Collect read-only configuration and run effective policy evaluation where authorized.
9. Create synthetic test assets and canaries.
10. Map storage objects, APIs, links, resources, and derived copies.
11. Verify selected confirmed cases without downloading raw content outside authorization.
12. Integrate the approved publication registry.
13. Add versions/regions/tenants/time semantics.
14. Test scanner false positives/false negatives and unregistered resources.

### Phase C — Aggregation, dashboards, and alerts

15. Build latest-authoritative state per path/time.
16. Deduplicate `assetRef`; count paths/episodes separately.
17. Attach classification/approval/purpose and confidence.
18. Compute numerator, denominator, coverage, unknown/stale.
19. Split approved/unauthorized/potential on dashboards.
20. Risk-based alerts + owner/escalation, not solely total count thresholds.
21. Store metadata-only evidence without creating a new PII store.

### Phase D — Containment, lifecycle, and feedback

22. Implement emergency block/revoke/invalidation workflows.
23. Verify per path/region/recipient; never close on command execution success alone.
24. Review historical downloads, incidents, and notifications where applicable.
25. Reconcile logs, replicas, processors, backups, and data deletion/holds.
26. Track time-to-contain, reopens, unknown gaps, and scanner freshness.
27. Add IaC/CI/regression tests from findings.
28. Manage policy versions/reclassification/backfill.
29. Evaluate metric quality against risk and business impact.
30. Report unobservable paths and residual risk.

### Exit criteria

A pretty dashboard alone is insufficient. A usable rollout requires **metric definitions, reliable asset identity, trusted approvals, representative sources, coverage, verified-path evidence, no-raw observability, remediation ownership, and lifecycle links**.

## 49. Common measurement and governance mistakes

1. **Counting URLs instead of unique assets**, inflating metrics via aliases/CDNs.
2. **Counting buckets instead of objects**, breaking unit consistency across reports.
3. **Summing daily snapshots into incidents**, mixing stock and flow.
4. **Treating public config = confirmed accessible**, skipping effective permission checks.
5. **Treating reachable HTTP host = public data**, confusing network and content.
6. **Treating HTTP 200 = data leak**, when it could be a login/error page.
7. **Treating origin 403 = all paths closed**, ignoring CDNs/old URLs.
8. **Treating all public assets as violations**, counting approved brochures.
9. **Treating a PUBLIC label as publication approval**, allowing client spoofing.
10. **Failing to bind approvals to content versions**, releasing modified sensitive data improperly.
11. **Double-counting multiple versions of one object**, lacking lineage.
12. **Deduplicating solely by hash across tenants**, merging unrelated resources.
13. **Lacking a stable `assetRef`**, causing counts to fluctuate as IDs change.
14. **Scanning one cloud account while claiming organization-wide coverage**, overclaiming.
15. **Scanner loses IAM rights → count drops to 0**, a critical error.
16. **Omitting last scan freshness**, presenting stale snapshots as current fact.
17. **Assigning unknown as safe**, artificially lowering metrics.
18. **Merging potential into confirmed**, distorting reports.
19. **Calling confirmed accessibility confirmed exfiltration**, exaggerating facts.
20. **Claiming nobody read it due to missing access logs**, invalid inference.
21. **Calling 1 sensitive asset with 100k rows 100k assets**, wrong unit.
22. **Deprioritizing a leaked live secret because count is only 1**, ignoring risk.
23. **Assuming links with a TTL are always safe**, ignoring leaks/reuse/expiry semantics.
24. **Treating every presigned URL as an incident**, causing false positives.
25. **Treating non-indexed public shares as private**, misunderstanding bearer capabilities.
26. **Mixing org-wide shares into anonymous metrics**, corrupting definitions.
27. **Ignoring cross-tenant IDOR because it is not anonymous**, lacking a dedicated metric.
28. **Skipping checks on object keys/EXIF/PDF metadata**, missing secondary leaks.
29. **Omitting backups/test restores from inventory**, missing historical copies.
30. **Omitting SaaS/processor public exports from inventory**, leaving blind spots.
31. **Treating DLP no-match as non-sensitive content**, missing parser/image gaps.
32. **Treating email hashes as anonymous**, ignoring re-identification risk.
33. **Assuming AI embeddings/chunks are non-personal by default**, lacking source lineage.
34. **Skipping Git history/release artifacts**, leaving secret exposures behind.
35. **Force-pushing and claiming a key was never exposed**, ignoring historical disclosure.
36. **Failing to verify a rotated token is truly revoked**, leaving attack paths open.
37. **Skipping edge CDN invalidation verification**, causing premature closure.
38. **Deleting from count upon ticket resolution**, lacking path evidence.
39. **Not distinguishing current closed vs historical copies**, misreporting status.
40. **Treating vendor ACK received as all copies deleted**, missing per-target proof.
41. **Assuming private backups carry no restore risk**, overlooking unsafe restores.
42. **Closing incidents solely on declining count trends**, skipping risk assessment.
43. **Hardcoding a single time-to-contain across all classes**, ignoring criticality.
44. **Using production PII to build canaries**, creating a new exposure.
45. **Downloading a real public bucket just to prove exposure**, expanding impact scope.
46. **Publishing raw vulnerable URLs/tokens in public dashboards**, adding a leak.
47. **Ignoring `event_time` vs `ingest_time`**, causing late events to trigger false reopens.
48. **Upgrading scanner versions without trend annotations**, misinterpreting improved visibility as regression.
49. **Reporting exposure rates without denominators and coverage**, misleading readers.
50. **Treating a green test run as safety across all sources**, ignoring coverage gaps.
51. **Having no owner for UNKNOWN/PENDING**, leaving items unresolved indefinitely.
52. **Failing to protect metric/audit data**, turning the inventory into a sensitive target.
53. **Presenting metrics as legal determination of breach/no-breach**, overstepping scope.
54. **Omitting source revisions/tombstones on restore**, resurrecting old public data.
55. **Skipping manual review for ambiguous approvals**, falsely approving public access.
56. **Watching only counts while ignoring duration and repeated reopens**, missing root causes.
57. **Rewarding teams for low counts and incentivizing hidden findings**, creating perverse incentives.
58. **Conflating the Metrics chapter with incident handling**, measuring without fixing.
59. **Skipping release gates for public-by-default**, letting exposures recur.
60. **Claiming academic QA passed merely because Markdown readback passed**, confusing stages.

## 50. Capstone exercise: calculating exposures for a simulated platform

### 50.1. Architecture and assets

An identity verification platform consists of:

- **A — Data catalog:** authoritative asset refs and classifications.
- **B — Production object store:** identity images, PDFs, versions.
- **C — CDN:** public delivery and caches.
- **D — Web/API:** status endpoints, old API versions.
- **E — SaaS collaboration:** share links, dashboards.
- **F — CI/Git:** build artifacts, version history.
- **G — Observability:** APM logs, trace exports.
- **H — Analytics/RAG:** derived datasets/chunks.
- **I — Cloud backup:** snapshots/restores.
- **J — Third-party vendor:** OCR/processor data and copies.
- **K — Access/egress guard:** IAM, policies, publication approvals.
- **L — Incident/copy ledger:** findings, revisions, evidence, verification.
- **M — Synthetic test catalog:** canaries and fake credentials.

All assets/identifiers in this section **are simulated** and contain no real people's data.

### 50.2. Snapshot at 09:00 UTC, November 30, 2026

Suppose the inventory has exactly **9 logical assets**, and the scanner evaluated enough to report states for **8 assets**, with only asset G unscanned. Use the definition of unique confirmed unauthorized assets.

| Asset | Classification | Paths/status | Approval | Counted in confirmed? |
| --- | --- | --- | --- | --- |
| **DOC-A** | RESTRICTED | Bucket + CDN both confirmed readable | Not approved | Yes — 1 asset, 2 paths |
| **DOC-B** | CONFIDENTIAL | SaaS anyone-with-link confirmed readable | Not approved | Yes — 1 asset, 1 path |
| **BROCHURE-C** | PUBLIC | Website confirmed readable | Approved for exact version | No |
| **DOC-D** | INTERNAL | Public config candidate, no effective check yet | Undetermined | No; potential |
| **DOC-E** | RESTRICTED | Old object version confirmed readable | Not approved | Yes — 1 asset, 1 path |
| **DOC-F** | INTERNAL | Verified private path | No public approval needed | No |
| **DOC-G** | UNKNOWN | Account not scanned yet | UNKNOWN | No; unknown/unassessed |
| **DOC-H** | CONFIDENTIAL | Readable share, publication approval UNKNOWN | UNKNOWN | Not in confirmed unauthorized yet; review |
| **DOC-I** | INTERNAL | Verified private path | No public approval needed | No |

### 50.3. Step-by-step calculation results

- **Confirmed unauthorized exposed logical assets:** DOC-A, DOC-B, DOC-E = **3**.
- **Confirmed unauthorized exposed paths:** DOC-A has 2, DOC-B 1, DOC-E 1 = **4**.
- **Confirmed sensitive unauthorized exposed assets:** all three are CONFIDENTIAL/RESTRICTED = **3**, per verified labels.
- **Approved public:** BROCHURE-C = **1**.
- **Potential config needing check:** DOC-D = **1**.
- **Assessment/approval uncertainty:** DOC-H = **1**.
- **Unassessed asset:** DOC-G = **1**.
- **Inventory total:** **9**.
- **Assets scanned/assessed on at least one path:** **8**.
- **Assessed coverage:** \(8/9 \approx 88.9\%\).
- **Observed confirmed unauthorized proportion among assessed:** \(3/8=37.5\%\) in this small demo set, **never use as a general real-world estimate**.

**Note:** “Uncertain” counts can overlap with confirmed when an asset has multiple paths in different states. In this example, rows are intentionally non-overlapping for clarity; a production dashboard must not sum confirmed + potential + unknown as a partition unless precedence rules are defined.

### 50.4. Progression during the day

- **09:05:** Security confirms DOC-A has two public paths.
- **09:15:** Owner blocks DOC-A bucket policy.
- **09:25:** CDN still caches DOC-A: **asset still has 1 public path**, confirmed unique count stays 3.
- **09:40:** CDN path verified closed: DOC-A exits current count assuming no other paths; current confirmed count leaves DOC-B and DOC-E = **2** (assuming other assets unchanged).
- **10:00:** SaaS owner submits link revocation request for DOC-B without verification yet: **count remains 2**.
- **10:20:** DOC-B link verified denied: current count leaves DOC-E = **1**.
- **11:00:** DOC-E old object version is blocked on its exact path and verified closed: current confirmed count = **0**, **only within known measured scope**.
- **11:10:** Incident report determines DOC-A had possible downloads prior to 09:40, but logs are insufficient: historical access/exfil is **UNKNOWN**, even though current count = 0.
- **11:20:** DOC-G remains unscanned; DOC-D and DOC-H remain inconclusive. Cannot declare **the entire system exposure-free**.

### 50.5. Practice questions

1. If the scanner records each bucket/CDN path as a separate finding, at 09:00 how many confirmed findings/paths exist and how many unique logical assets?
2. Why is BROCHURE-C excluded from the unauthorized count?
3. Why is DOC-D not counted as confirmed?
4. DOC-H is confirmed readable with unknown approval: why not automatically exclude it as safe?
5. Why did DOC-A's count not drop at 09:25?
6. Once bucket and CDN are closed, can you automatically conclude nobody downloaded DOC-A?
7. After DOC-E's old version closes, which backup snapshots require separate review?
8. Calculate assessed coverage and explain the limits of extrapolating the 3/8 rate.
9. Design `assetRef`/`pathRef`/`contentRevisionRef` for deduplication.
10. Draft YAML/JSON observations for DOC-E and DOC-H ensuring no raw PII.
11. Write a SQL query to count distinct assets in a trusted effective facts table.
12. Write Python unit tests for approved public, unknown, and multi-path cases.
13. Design a critical alert when restricted DOC-E opens even with count = 1.
14. Determine potential legal/incident escalations for DOC-A/B/E.
15. Build a copy manifest covering DOC-A CDN/old versions/vendors/lifecycle.
16. Design a synthetic canary test to verify closure without reading production records.
17. Add 10 negative tests preventing stale scans, overcounts, invalid approvals, and missing classifications.
18. Write the 11:20 report covering current count and residual risks.

### 50.6. Reference solutions

| Problem | Solution approach |
| --- | --- |
| Count at 09:00 | 3 unique assets, 4 public paths |
| Public brochure | Has exact-version approved-public decision |
| DOC-D | Config-only candidate, missing effective check |
| DOC-H | Readable with unknown approval: requires review |
| DOC-A at 09:25 | CDN still open; distinct asset remains counted |
| Post DOC-A closure | Historical access/copies still require assessment |
| DOC-E old version | Version-aware object + replica/backup tracking |
| Coverage | 8/9; unknown DOC-G is not automatically safe |
| Dedup | Canonical `assetRef` + version/path mapping |
| Sensitive impact | Separate subject/record/access assessment |
| Critical alert | Classification + confirmed access triggers, never wait for 10 assets |
| Copy cleanup | Per-target PENDING/VERIFIED/UNKNOWN |
| Closure | Current public count vs incident reconciliation separated |
| Quality | Scanner permission/freshness/approval/version validation |

### 50.7. Example report at 11:20

```text
Metric: PUBLIC-EXPOSURE-COUNT-V1 (synthetic example)
Snapshot: 2026-11-30T11:20:00Z
Unit: distinct logical assets with confirmed unauthorized public read
Scope: 9 inventoried demo assets, 8 with an observed assessment

Current confirmed unauthorized public assets: 0
Confirmed unauthorized accessible paths currently remaining: 0
  (among known paths with verified NOT_APPROVED status)
DOC-H: confirmed readable share, but publication approval UNKNOWN

Potential/unknown:
  - DOC-D: public configuration candidate, effective access pending
  - DOC-H: readable path but publication approval not established
  - DOC-G: no fresh scan / missing access to one account

Historical incident/copy work still open:
  - DOC-A CDN/object copies and possible earlier downloads
  - DOC-B recipient-download history and SaaS retention
  - DOC-E old-version/replica/backup reconciliation

Conclusion: NO_CONFIRMED_OPEN_PATHS_IN_TESTED_SCOPE_AT_SNAPSHOT.
Not supported: ALL_ORGANIZATION_ASSETS_SAFE.
Not supported: NO_UNAUTHORIZED_HISTORICAL_ACCESS.
Not supported: ALL_HISTORICAL_COPIES_ERASED.
```

This is a **simulated report**. In a real environment, metric snapshots must include scope/exclusions, scan versions, approval sources, and signed/authorized evidence.

## 51. Self-check questions

1. Does “public exposure count” by default equal the number of affected individuals?
2. Should an asset with two public paths count as two in a unique-asset metric?
3. Does a public bucket holding 100 objects always correspond to a count of 100?
4. Does HTTP 200 on an endpoint prove restricted data was read?
5. Can Internet reachable and anonymously readable differ?
6. Should an approved-public brochure matching the exact revision ever be counted as an unauthorized exposure?
7. Can a wildcard config policy be blocked by an explicit deny?
8. Does verified public access automatically prove an attacker exfiltrated the data?
9. Might a public path to a single identity image require higher priority than many public brochures?
10. Is a valid presigned URL always an incident?
11. Can an anyone-with-link share allow outsiders access even without search indexing?
12. Does a cross-tenant bug on an authenticated API necessarily belong in an anonymous public metric?
13. Should a scanner lacking permissions or running stale report zero current exposure as fact?
14. Should confirmed and potential findings be separated when reporting numbers?
15. Should deduplication use asset identity/lineage rather than URL checksums alone?
16. Are denominators and assessed coverage needed when reporting an exposure rate?
17. Does summing daily snapshots equal the number of incidents?
18. Does first detected time always equal exposure start time?
19. Does fixing a source bucket ACL immediately make a CDN cache private?
20. Does revoking a link prove the file was never downloaded?
21. Does a public live credential require revocation and checking actual usage?
22. Can AI embeddings and RAG chunks be linked back to sensitive sources?
23. Does hashing emails automatically make an export anonymous?
24. Does a vendor ACK stating “closed” prove all backups were deleted?
25. Does a verified current count = 0 imply zero historical risk?
26. Should synthetic fixtures/canaries be used instead of downloading raw production data for testing?
27. Can a metric registry/alert itself expose vulnerable URLs/secrets?
28. Does a v2 scanner discovering more legacy assets mean new incidents increased?
29. When a late event arrives, should `event_time` and version be evaluated to avoid false reopens?
30. Do example YAML/SQL/Python snippets prove a metric is operating safely in production?

**Answers:** Questions 1–4, 6, 8, 10, 12, 13, 17–20, 23–25, 28, and 30 are **no**. Questions 5, 7, 9, 11, 14–16, 21, 22, 26, 27, and 29 are **yes**.

For question 12, “a separate authorization metric may be required” is the accurate explanation: if the primary metric is defined as **anonymous public**, an authenticated cross-tenant flaw **does not automatically belong** to that metric, yet it remains a risk that must be detected and fixed. Every answer should cite **unit, predicate, access evidence, approval, classification, source/version, time, and scope**.

## Quick glossary

| Term | Meaning in this lesson |
| --- | --- |
| **Public exposure count** | Number of public assets/paths under the metric definition |
| **Logical asset** | Stable business data unit across aliases/copies |
| **Public path** | Access route/capability able to open an asset |
| **Anonymous readability** | Read capability without an authorized identity |
| **Internet reachable** | Route reachable over the Internet, insufficient to prove readable |
| **Approved public** | Public access matching approved version/recipient/purpose |
| **Unauthorized public** | Public path outside approved policy/scope |
| **Potential finding** | Signal of possible exposure, not yet verified |
| **Confirmed accessible** | Evidence of unauthorized readability under authorized testing |
| **Actual access/exfiltration** | Read/download event backed by independent evidence |
| **Asset count** | Distinct `assetRef` count |
| **Path count** | Distinct public access paths count |
| **Exposure episode** | Continuous interval an asset/path stays exposed |
| **Stock** | Count at a specific point in time |
| **Flow** | Assets/episodes opening/closing within a period |
| **Coverage** | Share of inventory evaluated within freshness criteria |
| **Dedup** | Identity normalization preventing double-counting aliases/versions |
| **First detected** | First observation time, not necessarily exposure start date |
| **Time-to-contain** | Elapsed time until paths are verified blocked |
| **Stale observation** | Evidence too old to assert current state |
| **Verified closed** | Path verified blocked with clear principal/time/method |
| **Residual risk** | Historical/unknown risk remaining after containment |
| **Restore gate** | Enforcing current policy/deletion/labels before serving restored data |
| **Synthetic canary** | Identifiable fake data used to test delivery paths |

## Key takeaways

**Public exposure count is meaningful only when paired with its definition and coverage.** Before counting, pick the **unit (logical asset vs public path), exposure predicate, approved-public scope, data classification, evidence sources, and snapshot time**. Distinguish **reachable, readable, indexed, and actually accessed/exfiltrated**; a configuration that looks public is not proof of readability, and readability does not prove an actor extracted data. Count **distinct `assetRef`**, keep versions and paths separate, and report **confirmed, potential, stale, and unknown** alongside denominators and assessed coverage. An approved public brochure is not an unauthorized exposure; however, any object, restricted log, secret, SaaS share, CDN cache, API, RAG dataset, or backup with an out-of-scope public path must undergo **risk triage** even when the count is 1. During remediation, **verify each access path** rather than treating an ACL/patch command or vendor ACK as fully closed. Dropping the current count to 0 does not erase **historical downloads, processor copies, old versions, backups/restores, or notification and deletion obligations**. Use **synthetic canaries and metadata-only evidence** for testing rather than creating production copies or spreading real documents. Effective dashboards surface **coverage, freshness, time-to-contain, reopens, owners, and PENDING/UNKNOWN** so metrics drive real exposure reduction rather than merely shrinking chart numbers.

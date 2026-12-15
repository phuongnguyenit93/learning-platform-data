# Masking coverage

## 1. What is masking coverage?

**Masking coverage** is the degree to which **processing, display, logging, sharing, or export points obligated to mask sensitive data have actually applied and verified appropriate masking mechanisms**. The existence of a function replacing a phone number with mask characters does not mean every API, dashboard, export, log, message, analytics copy, or AI prompt is protected.

This topic belongs to the **Metrics** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module scope covers designing classification and data minimization policies from inventory, sensitivity labeling, purpose definition, and sharing scope; implementing **masking, collection limitation, retention, data deletion, and protecting logs, copies, and test data throughout the lifecycle**. Masking coverage connects **data classification** with **control evidence along actual data paths**.

For example: a customer support app masks a phone number as **••••••1234** on screen, yet the JSON API still returns the full number, the CSV export is unmasked, logs capture the request body, and an AI tool receives the full `CustomerEntity`. In that situation, “the UI masks phone numbers” is true only in a narrow scope; you cannot conclude **system-wide masking coverage is 100%**.

**Masking does not equal data deletion.** A value masked for display still remains intact in the source store or backups. Nor does masking a few characters **guarantee data cannot be re-identified**, especially when combined with other attributes.

### Learning outcomes

After this lesson, learners can:

1. Distinguish **masking, redaction, tokenization, pseudonymization, hashing, encryption, anonymization, and access denial**.
2. Identify **when a data path actually carries a masking obligation**, instead of masking everything regardless of purpose.
3. Define **masking coverage** with an explicit denominator, numerator, counting unit, scope, time window, and evidence.
4. Separate **declared policy coverage, verified effective coverage, runtime event coverage, protection by denial, masking quality, and exposure risk**.
5. Measure coverage by **field/category, role, purpose, tenant, action, API/UI/log/export/AI, recipient, and environment**.
6. Design **data discovery, field classification, lineage, and required masking obligation registers**.
7. Apply **source-side data minimization**, never treating output masking as a substitute for omitting unnecessary fields.
8. Build masking rules for **free text, nested JSON, attachments, media, logs, analytics, CI/test, and model contexts**.
9. Test **masked displays vs unmasked backing APIs**, and govern **scoped/time-bound reveals**.
10. Create **policy-as-code, pseudocode, SQL, monitoring, and synthetic test fixtures**.
11. Recognize **false assurance, masking bypasses, coverage gaps, unknown/unscannable paths, and residual copies**.
12. Use KPIs to drive **effective protection** rather than inflating percentages by excluding hard sources from scope.

## 2. Concepts that must not be equated

| Concept | Primary effect | Limitation or distinction |
| --- | --- | --- |
| **Presentation masking** | Hides part of a value in the UI | API/HTML/DOM/clipboard may still hold raw values |
| **Dynamic data masking** | Transforms data on read by role/purpose | Does not alter source or prior copies |
| **Static data masking** | Produces a test/copy dataset with altered values | Reversible or joinable if weakly designed |
| **Redaction** | Removes or obscures entire unneeded sections | Must also check metadata and derived copies |
| **Tokenization** | Replaces data with tokens; mapping held in vault/resolver | Broadly accessible vaults/lookups still re-identify |
| **Pseudonymization** | Reduces direct linkability | Often remains personal data |
| **Hashing/HMAC** | One-way transform per algorithm/key design | Low-entropy domains, lookups, or joins can infer values |
| **Encryption** | Protects bytes from actors without keys | Authorized decrypting recipients still see raw data |
| **Anonymization** | Eliminates identifiability under assessed criteria/context | Cannot be claimed merely from deleting names/emails |
| **Access denial** | Blocks read/export actions | Data is not masked; track protection separately |
| **Data minimization** | Avoids collecting/sending/storing unneeded fields | Usually takes precedence over masking |
| **Retention/deletion** | Limits persistence of data and copies | Masked displays do not complete deletion |
| **Masking coverage** | Attainment across scoped masking obligations | Does not fully measure non-re-identifiability |

### 2.1. Hiding characters carries no universal safety baseline

For instance, masking a phone number down to its last four digits may suit a confirmation workflow, yet fail for **small audiences, public reports, rare addresses, or medical records**. Masking rules require **category, actor, purpose, audience, linkability, and remaining attributes**.

### 2.2. Backend raw access does not authorize every downstream path

A service may need a raw phone number to invoke a carrier, while loggers, BI exports, customer-facing web apps, and AI assistants need only a token or status. Every **action/recipient** imposes a distinct obligation.

### 2.3. Access denial is protection, not masking

If an unauthorized viewer receives HTTP 403, authorization worked well, yet it must not be counted as “masked output”. Report **denied/protected** separately rather than pushing masking coverage to 100% because no output occurred.

## 3. Appropriate counting unit for masking coverage

A single **email** field may traverse REST APIs, GraphQL resolvers, CSV exports, audit logs, PDF invoices, AI prompts, message headers, and browser tooltips. Counting “1/1 email field masked” misses multiple leak paths.

### 3.1. Primary unit: required masking obligation (RMO)

An **RMO** is an approved unique combination, for example:

**asset/source class + field/category + sink/surface + action + actor/role/audience + purpose + environment/recipient + policy version**.

An RMO represents a **path or context where masking is mandatory**. Roles can be grouped into an **access profile** when they share identical entitlements and transformations; never merge solely to shrink the denominator.

Examples:

| RMO | Field/category | Surface and actor | Obligation |
| --- | --- | --- | --- |
| R1 | customer_phone | Support UI, first-line agent | Partial mask |
| R2 | customer_phone | Browser JSON API, first-line agent | No raw in response |
| R3 | customer_phone | CSV export, reporting role | Redact/remove |
| R4 | customer_phone | APM error logs, all operators | Exclude from logs |
| R5 | identity_scan | AI Support tool request | No raw attachment |
| R6 | customer_email | Data mart low-privileged viewer | Tokenize or aggregate per purpose |
| R7 | payment_reference | Authorized payment processor workflow | Approved scoped raw processing, **not an RMO** if policy permits |
| R8 | customer_phone | DB owner restricted maintenance | Authorized raw access with audit, **not an RMO** if strictly required |

### 3.2. Why not count individual records?

Millions of records flowing down one policy path would skew coverage by traffic volume. **Control coverage** uses RMOs as the primary unit to assess whether every required path enforces controls. A complementary **runtime event exposure rate** reveals operational execution frequency and volume-weighted risk.

### 3.3. When should RMOs be split?

The same REST route used by different actors, different actions/exports, or different model providers/tenants can enforce different policies. Obligations must be split accordingly. Specifically, **support views, customer self-service, admin exports, webhooks, batch ETL, and emergency reveals** present distinct surfaces.

### 3.4. Canonical keys and versions

RMOs use **safe identifiers** drawn from schema/route registries, stable policy rules, source versions, and actor profiles. Renaming a route does not create a new obligation if semantics and destination remain unchanged; a new route emitting raw fields creates a new RMO. Track changes via **scope version/lineage** rather than double-counting renames.

## 4. Primary measurement formulas and related metrics

Notation for observation period **W** and scope/version **S**:

- **R**: set of **unique active RMOs** in scope whose purpose/actor/category is verified and requires masking.
- **D**: count of RMOs in R with **declared control configuration** (policy/config exists, not necessarily enforced).
- **V**: count of RMOs in R **verified effective** with **positive/negative tests, runtime path checks, and fresh evidence**.
- **P**: count of RMOs with implemented masking lacking **sufficient evidence** of effectiveness or completeness.
- **F**: count of RMOs verified to have **masking failures or raw exposure on prohibited surfaces**.
- **U**: RMOs with **UNKNOWN/missing instrumentation/untestable paths**, never treated as passing.
- **T**: total **observed unique runtime exposure opportunities** governed by required masking rules during the window, after contract-defined request/retry deduplication.
- **M**: count of runtime exposure opportunities in T with **verified required masking applied**, not merely HTTP 200 or policy flags.
- **B**: count of opportunities **blocked** prior to disclosure; report separately rather than merging into M.

Assuming each RMO holds one final evidence state at cutoff, we partition **R = V + P + F + U**. D overlaps those states and never satisfies R = D + V automatically.

### 4.1. Effective masking coverage — Primary KPI

\[
\operatorname{EffectiveMaskingCoverage}(W,S)=\frac{V}{R}\times100\%.
\]

**Interpretation:** among 100 masking obligations established as mandatory in scope, how many are verified to work properly in practice? When **R = 0**, the result is **N/A (no applicable obligations)**, not 100%.

### 4.2. Declared masking policy coverage

\[
\operatorname{DeclaredCoverage}=\frac{D}{R}\times100\%.
\]

Having a rule/config does not prove the API/SDK/log processor actually enforces it correctly. Therefore, **DeclaredCoverage** is a leading indicator and must not replace effective coverage.

### 4.3. Runtime masking event coverage

\[
\operatorname{RuntimeMaskedEventRate}=\frac{M}{T}\times100\%.
\]

Compute strictly over **observed eligible events**, disclosing **runtime instrumentation coverage** and sampling; T excludes unobserved traffic. Blocked events B belong in a separate **denied-before-disclosure rate**. Do not infer V/R from M/T.

### 4.4. Protection (mask-or-deny) — Supporting metric

For actions where raw disclosure must be prevented, you may measure:

\[
\operatorname{ProtectedOpportunityRate}=\frac{M+B}{T}\times100\%.
\]

**Only when M and B are disjoint, T spans the identical universe of observed eligible opportunities, and blocking genuinely occurs prior to disclosure.** Name it clearly rather than calling it masking coverage.

### 4.5. Evidence gaps and failed coverage

\[
\operatorname{UnknownCoverageShare}=\frac{P+U}{R}\times100\%;
\qquad
\operatorname{ConfirmedMaskFailureShare}=\frac{F}{R}\times100\%.
\]

Even after a failure is remediated, **re-read/re-test under current policy** before moving state to V. UNKNOWN must never auto-classify as pass or fail.

### 4.6. Masking quality differs from coverage

A control may execute across every RMO yet **leave too many characters visible, allow token reversal, or leak via DOM/alternate fields**. Measure **residual disclosure, re-identification risk, bypass/reveal tests, and source-to-copy propagation**. A “Mask enabled” toggle does not qualify for numerator V.

## 5. Complete worked example: 200 masking obligations

An e-commerce system registers **200 unique active RMOs**. During the period:

| Evidence state | RMO count |
| --- | ---: |
| Masking verified effective (V) | 130 |
| Implemented but pending test/evidence (P) | 25 |
| Verified failed or raw disclosure (F) | 20 |
| Missing/unknown instrumentation (U) | 25 |
| **Total R** | **200** |

Suppose **170** of the 200 RMOs have declared policy/config (D), yet only **130** are verified effective. Then:

| Metric | Formula | Result |
| --- | --- | ---: |
| Effective masking coverage | 130 / 200 | **65%** |
| Declared policy coverage | 170 / 200 | **85%** |
| Implemented/pending evidence | 25 / 200 | **12.5%** |
| Confirmed failure share | 20 / 200 | **10%** |
| Unknown share | 25 / 200 | **12.5%** |
| Pending + unknown | (25+25) / 200 | **25%** |

**Never report “85% masked properly”** simply because 170 routes hold config flags. Nor claim “65% of personal data is safe”; coverage measures **attainment across the 200 inventoried obligations**, proving nothing about unknown estate paths, backups, or recipient copies.

### 5.1. Runtime metrics

Suppose the period records **50,000 observed eligible opportunities**: **43,000** emit verified masked outputs, **4,000** are blocked pre-disclosure, **2,000** leak raw/improperly masked values, and **1,000** have unverified outcomes. With T = 50,000:

- Runtime masked event rate is **43,000/50,000 = 86%**.
- Protected opportunity rate is **(43,000+4,000)/50,000 = 94%** assuming disjoint sets and pre-disclosure blocking.
- Unverified/failed share is **6%** of observed opportunities.

**86% runtime differs from 65% obligation coverage** because high-volume routes outweigh rare ones. A monthly admin export route carrying identity scans still demands verification even though it barely moves event counts.

### 5.2. You cannot compute coverage of unknown data

If inventory sees 200 RMOs while an undiscovered external SDK streams raw phones/emails, **R is incomplete**. Add **inventory completeness/egress discovery/inspected-route coverage** rather than asserting “100% estate coverage” from known entries.

### 5.3. Avoid silent denominator shifts

When next month adds 40 RMOs from new AI providers and schema fields, the rate may dip even though existing controls stayed solid. Report **scope deltas, same-cohort coverage, and new-route rollout coverage** alongside the aggregate rate.

## 6. Why “every sensitive field masked” is the wrong goal

Data masking is needed only on **surfaces where the recipient or purpose does not need raw values**. Legitimate operations require raw processing: matching against a payment processor within approved scope, authorized identity verification, fulfilling data subject access requests, or an SMS gateway needing a phone number.

### 6.1. Task-driven rules

Example using the same **phone** field:

| Task/actor | Policy decision | Coverage metric |
| --- | --- | --- |
| Internal messaging service sending valid SMS | Needs raw for delivery, strict access | No RMO at exact authorized send step |
| Front-line support viewing history | Mask unneeded digits | RMO |
| Supervisor valid case reveal | Time-bound privileged reveal, audit | Reveal authorization metric |
| General analytics | Remove/tokenize/aggregate | RMO or data-minimization requirement |
| Server error log | Exclude/redact | RMO |
| External CRM export not needing phone | Do not transmit field | **Minimization**, do not call partial masking |
| Archived backup encrypted at rest | Separate retention/key/access controls | Not automatically masking coverage |

### 6.2. Masking does not replace source-side minimization

If a status API only needs to return **order status**, sending a masked phone number is still an excess field. Prefer **omitting the field from the payload**; apply masking only when a view legitimately requires partial representation.

### 6.3. Masking does not authorize expanding purpose

A partner may be barred from receiving **even partially masked identity metadata** if purpose does not justify it. Processing/transfer authorization must pass **before** transformation and outbound routing.

## 7. Data labels, categories, and inference risk

Masking obligations must originate from **verified classifications** and adapt to **context**.

| Category | Example | Common (not default) strategy |
| --- | --- | --- |
| Contact | Phone/email | Partial display, token, exclude from logs |
| Government ID | Identity number/scan | Strong redaction or restricted viewer |
| Payment | Account/card-related fields | Standards/issuer-specific display limits |
| Secrets | API key, password, bearer token | Never output raw to general UI/logs |
| Health/special category | Sensitive conditions/notes | Hide or use approved aggregates |
| HR/internal confidential | Salary, evaluations | Role-scoped reveal/mask |
| Free text | Support tickets, attachment metadata | Content redaction/review |
| Location | Street address, exact coordinates | Generalize for unneeded purposes |
| Derived/linkable | Hashed IDs, scores, embeddings | Source-aware protection |
| Structured operational | Safe event code | Often unmasked if non-linkable |
| UNKNOWN | Unclassified attachments/encrypted blobs | Restrict/review, never assume clean |

### 7.1. Categories do not dictate a fixed regex

A health risk code can be sensitive even without a name. A dummy phone number in a synthetic fixture is not real PII yet needs provenance. Masking policies depend on **semantics, audience, purpose, and re-identification risk**.

### 7.2. UNKNOWN requires an explicit state

If a file cannot be inspected, its category is unapproved, or nested schemas are uncatalogued, never default it to PUBLIC. **Block/restrict or review by risk**, and add it to **inventory/coverage gaps**.

### 7.3. Derived data can still require masking

A dashboard showing groups of 1–2 people, hashed emails joinable across systems, or embeddings retaining source chunks can still disclose data. Evaluate **combinations, group size, resolver permissions, and recipient datasets**, not just string presentation.

## 8. Mapping surfaces with masking obligations

An RMO registry should start from **source → actions → recipients/sinks**, not a list of UI widgets.

| Surface | Example | Masking/minimization point |
| --- | --- | --- |
| Web UI | Customer profile card | Backend projection + render-safe view |
| Mobile UI | Account page, notifications | Endpoint view DTO and local cache |
| REST/GraphQL | Response payloads/field resolvers | Serializer/field authorization |
| Webhook | Partner delivery status | Remove unnecessary sensitive fields |
| Messaging | Kafka events/headers/DLQs | Source schema/producer projection |
| Logs/telemetry | HTTP/APM/SQL binds, traces | Source structured logging |
| Database view | Low-privilege analysts | Governed views/RLS/column projection |
| Analytics/BI | Dashboards, exports | Aggregation/tokenization/role-aware rendering |
| CSV/PDF | Downloads/exports/shares | Server-side export policy |
| Email/push | Notifications | Template field allowlist |
| Search/index | Query results/snippets | ACL-filtered projected index |
| AI/RAG/tool calls | Prompts, retrieval chunks | Tool source projection + redaction |
| Support/incident | Screenshots, HARs, dumps | Redacted evidence workflow |
| CI/test | Fixtures, logs, artifacts | Synthetic/static masking before copy |
| Cloud backup | Snapshots/recovery | Retention/encryption/access; separate from masking |
| SaaS/third party | CRM, carriers, observability | Approved fields/recipients and contracts |
| Browser DOM | Hidden inputs/data attributes | Do not send raw if unneeded |
| Clipboard/print | Copy/export/screenshot | Restricted actions, safe views |

### 8.1. Sinks are not equivalent

Masking in the browser hides digits visually, yet the browser already received raw bytes in the network response. Under any policy barring browsers from raw values, browser-side masking **fails**. Transform before serializing responses or omit at the source query.

### 8.2. History/backups are not automatically masking obligations

Where policy mandates **encryption at rest and restricted access** for backups, do not fabricate masking RMOs just to pad the denominator; however, backups **restored** into support/test/analytics must evaluate RMOs at access points under distinct lifecycle controls.

### 8.3. Flows change after assessment

A new REST field, GraphQL operation, vendor feature, AI model fallback, logging middleware, or DB replica can open new surfaces. Monitoring needs **drift/change triggers** rather than treating the RMO inventory as static.

## 9. Enforcement and coverage measurement architecture

Design pipelines connecting **data catalog, policy decisions, runtime enforcement, tests, telemetry, and evidence** without harvesting raw PII for metrics.

~~~mermaid
flowchart LR
    SRC[(Source assets and labels)] --> CONTRACT[Field-category and business contracts]
    CONTRACT --> PDP[Policy decision: actor purpose action recipient]
    PDP -->|Raw permitted| RAW[Task-scoped raw processing]
    PDP -->|Mask required| PEP[Source/service output masking PEP]
    PDP -->|Not permitted| DENY[Block / no field]
    PEP --> OUT[Approved UI/API/log/AI/export sink]
    OUT --> OBS[Safe runtime outcome telemetry]
    CONTRACT --> RMO[Required-masking obligation register]
    PDP --> RMO
    RMO --> TEST[Positive/negative contract tests]
    TEST --> EVID[Versioned effective evidence]
    OBS --> EVID
    EVID --> KPI[Effective coverage, gaps, failure and quality]
    KPI --> OWN[Data owner and security remediation]
~~~

### 9.1. PDP and PEP hold distinct responsibilities

The **PDP** (Policy Decision Point) decides whether to mask, allow raw, or deny given **trusted role, tenant, purpose, action, source label/category, and recipient**. The **PEP** (Policy Enforcement Point) enforces at source queries, service serializers, export generators, logging pipelines, or AI gateways. A PDP returning **MASK** ignored by the PEP is a coverage failure.

### 9.2. Test at the exact boundary

If a requirement forbids **sending plaintext contacts externally**, inspecting only the UI is insufficient. Observe the **serialized HTTP payload, webhook event, logging sink, exported file, or tool message**, matching the RMO.

### 9.3. Never log raw data to prove masking

Telemetry records **safe RMO ref, policy version, category, action, transform rule code, outcome, test ref, timestamps, and evidence level**—never **raw source values, full payloads, secrets, or partial document images**.

### 9.4. Measurement visibility has limits

Not all data paths share equal observability. If sensors watch the API gateway while background jobs call outbound SDKs directly, report **unknown bypass coverage** and build source/egress controls rather than claiming zero leaks.

## 10. Dynamic UI masking: why front-end alone fails

A browser must never receive raw sensitive values if the actor is only authorized to view masked text. Even when CSS/JS hides characters, raw data leaks via **network responses, DOM attributes, Redux/state devtools, source maps, browser caches, clipboards, or mobile logs**.

### 10.1. Illustrative safe flow

Controller receives authenticated request → policy check by role/purpose/resource → source query projected fields → server-side masking → DTO excluding raw contacts outside policy → serializer/response tests → UI renders safe view.

### 10.2. Sample payload

~~~json
{
  "customer_safe_ref": "customer-opaque-204",
  "display_phone": "******1234",
  "phone_masking_state": "MASKED",
  "can_request_scoped_reveal": false,
  "status_code": "ACTIVE"
}
~~~

This sample is **synthetic**. Never place `rawPhone` alongside in JSON and hope the browser omits rendering it. `can_request_scoped_reveal` is only a UI hint, not a substitute for server authorization.

### 10.3. Commonly missed UI surfaces

- Tooltips, accessibility labels, `aria` descriptions, and hidden form fields.
- Client-side table sorting/search backed by raw client datasets.
- Notification previews, browser history, print views, clipboards.
- Error overlays, devtools, hydration/server-rendered HTML.
- Mobile offline databases, local notifications, and crash logs.
- Screenshots/recordings shared via support tools.

Some capture vectors cannot be blocked completely (e.g., external cameras). RMO coverage relies on supported **effective data disclosure controls** rather than promising “unphotographable screens”.

### 10.4. Do not neglect accessibility

Masking must preserve **context**: field labels, partial formatting enabling authorized record disambiguation, and accessible cues such as “masked number”. Never hide data needed by authorized actors; provide a proper **scoped reveal workflow** rather than arbitrarily stripping protections.

## 11. Masking in APIs/GraphQL and domain DTOs

APIs expand disclosure far beyond the UI. When clients do not need full phone/email values, **do not serialize raw fields**. Values can leak through REST, GraphQL, gRPC, WebSockets, SSE, pagination, error bodies, admin exports, and debug endpoints.

### 11.1. Actor- and task-specific DTOs

Do not return a monolithic `CustomerEntity` and merely hide fields in HTML. Build **`CustomerSupportView`, `CustomerSelfView`, `DeliveryStatusView`, and `CarrierHandoffView`** with purpose-matched field allowlists/transforms and **server-side authorization**.

### 11.2. GraphQL dynamic field selection

Allowing a GraphQL query to select `phone` does not mean every actor gets raw data. Resolvers/PEP enforcement must check **field, parent object, tenant, role, purpose, scope, and current policy**; aliases, fragments, and introspection must not bypass checks.

### 11.3. Exception and error serialization

A normal JSON response may mask properly while exception handlers echo **request bodies, rejected validation inputs, or SQL bind params**. RMO testing must cover **success paths, partial failures, 4xx/5xx responses, retries, and traces**, not just the happy path.

### 11.4. Streamed responses

SSE/WebSockets or streaming APIs can emit data before downstream inspection completes. Enforce **pre-emission projection/redaction** and fail closed when uncertainty arises rather than hoping a post-filter catches bytes already sent.

## 12. Logs, APM, tracing, and metric labels

Logs persist long-term copies often shipped to SIEMs/vendors. **Log masking coverage must be measured where events are written before hitting collectors**, not solely after downstream scanner redaction.

### 12.1. Common log leak sources

| Log source | Leakage pattern | Control |
| --- | --- | --- |
| HTTP access logs | Full URLs with emails/tokens/queries | Route templates and approved fields |
| App debug logs | Full request/response JSON | Structured safe event codes |
| SQL diagnostics | Bind parameters, query literals | Fingerprints/safe parameter counts |
| Error tracking | Stack traces carrying contextual PII | Sanitized errors |
| Metric labels | Customer phones/emails | Low-cardinality safe labels |
| Tracing baggage | Tokens or customer names | Allowlist/propagation discipline |
| Security events | Secrets logged while debugging auth | No secret values; safe event classes |
| CI test logs | Production sample records | Synthetic/no raw fixtures |
| Agent/tool traces | Prompts, tool responses with PII | Source projection and restricted traces |

### 12.2. Collector-side masking can be too late

If an app ships raw requests to collector B and B redacts them, **data already reached collector B** and may sit in ingest buffers/logs. If the goal is preventing PII egress at source, **collector-side masking fails the RMO**, regardless of clean SIEM dashboards.

### 12.3. Tokenization is unnecessary for most diagnostics

Most operational telemetry needs only **route, error class, latency bucket, policy version, environment, and safe trace ref**. When personal identifiers are unneeded, **omitting fields** beats minting persistent tokens joinable across logs.

### 12.4. Incident evidence needs separate scoping

A forensic case may retain restricted evidence under specific authority and retention rules. Never use “debugging incidents” to drop log masking pipeline-wide or grant raw log access to every SRE.

## 13. Static masking for development and testing

Static masking turns a dataset copy used for testing/analytics into a **reduced-identifiability dataset**, ideally at the **secure source before export**. In many cases **synthetic data** is preferable to masked production records.

### 13.1. Properties to preserve for testing

- Referential integrity between orders and customers.
- Validation formats, boundaries, Unicode, and edge cases.
- Statistical distributions needed for performance testing, where permitted.
- Zero **real phones/emails/identity scans/tokens/secrets**.
- Appropriate randomness or non-trivial deterministic mapping resistant to reversal.
- Tenant isolation, purpose-limited expiration, and copy cleanup.

### 13.2. Deterministic masking carries risks

If an email maps identically across every dataset, cross-source joins can re-identify individuals. Use **purpose-scoped keyed mappings/rotated domains** where appropriate; never call deterministic mappings anonymous simply because raw emails are absent.

### 13.3. Mapping vaults must be protected

A token resolver/vault returning raw values needs **dedicated IAM, least privilege, scoped rate limits, auditing, retention, and incident response**. Do not call a dataset “safely masked” if the mapping table sits unprotected alongside it.

### 13.4. Test the real export boundary

A team that copies a production DB to a laptop and masks it afterward already created a **raw unmasked copy**. An RMO for **production→test handoff** demands transforming before raw leaves the approved boundary—or avoiding transfers altogether via synthetic-first pipelines.

## 14. Data warehouses, BI, and analytics views

BI often needs **trends/cohorts/revenue**, not raw customer contacts. Masking coverage should combine **row/column-level authorization, aggregation, suppression, projection, and export controls**.

### 14.1. Same column, multiple audiences

- Data engineers hold scoped raw access for ETL.
- Finance analysts need only authorized invoice refs/amounts.
- Marketing dashboards need only aggregated segments.
- External clients see only account-specific outputs.
- Public reports may require small-cell suppression.

Masking a column in an analyst UI does not mean CSV downloads, notebook queries, or linked spreadsheets are masked.

### 14.2. Small-cell disclosure

Hiding names and emails offers false security if a dashboard shows **a single individual in a bucket** with a sensitive status. Enforce **minimum group sizes, inference protection, repeated-slicing guards, and cumulative query budgets** per context. Track these as **complementary disclosure controls** rather than forcing everything under masking.

### 14.3. Query results and snapshots

A dashboard whose masking was recently fixed may leave **saved extracts, scheduled emails, cached query results, and BI workbook files** behind. Inventory derived copies, retention, and access; current coverage does not prove historical exports disappeared.

## 15. CSV/PDF exports, emails, and third-party sharing

A system showing a masked web view while **Export CSV**, scheduled PDFs, email digests, partner APIs, or automation emit raw values is a classic failure. Every distinct action/recipient requires its own obligation and testing.

### 15.1. EXPORT is distinct from READ

An actor permitted to view masked phone numbers in UI does not automatically have permission to **download raw files**. Backends must authorize **EXPORT action, purpose, source records, tenant, recipient, format, period, and category** prior to file generation.

### 15.2. Minimize before creating artifacts

If a partner needs only shipment ref/status, generate a **status-only export** rather than generating a raw CSV and masking at preview. File staging also requires **approved locations, encryption, access controls, TTLs, and cleanup**.

### 15.3. PDF metadata and drawn overlays

Drawing black rectangles over PDF text or images can leave **searchable text layers, OCR metadata, and attachments** intact. Proper redaction **removes the underlying data layer** rather than painting overlays; inspect exported bytes and extracted text in authorized test environments.

### 15.4. Email/push previews

Notification templates can push full OTPs, phones, sensitive statuses, or subject IDs to wrong recipients. Put only **approved minimal text** in subjects/bodies, use scoped authorized action links where appropriate, and avoid raw attachments by default.

### 15.5. Onward copies

A CSV sent to a vendor can propagate into backups, ticket attachments, or analytics. Source-side masking coverage does not verify **downstream copying and deletion**. Track recipient and copy lineage alongside contractual controls.

## 16. AI/RAG, tool calls, and model responses

AI applications multiply how often sensitive data traverses **prompts, tool results, retrieval chunks, model traces, provider logs, vector stores, evaluation sets, and long-term agent memory**.

### 16.1. Mask before the model receives input

Output filtering blocks only the final reply, failing to prevent **raw personal data from reaching the model provider**. For AI egress RMOs, inspect **tool DTOs, retrieved chunks, serialized prompts/messages, and provider requests**, not merely the chat UI.

### 16.2. Retrieval and authorization

RAG retrieval must be **ACL-filtered by user/tenant/case**, source content must track **classification and expiration**, and raw identifiers must be **redacted/projected** per purpose. Vector metadata containing emails or refs can leak even when embeddings hold no plain PII strings.

### 16.3. Model function/tool outputs

If a tool returns `CustomerEntity` and the model chooses not to echo the phone in its reply, raw data was still disclosed to the model/provider. Return **safe statuses/refs/approval flags** instead; if raw data is genuinely required, enforce dedicated policy, recipient, and legal/security controls.

### 16.4. Provider routing and fallbacks

If a model gateway falls back from tenant A to B or a new region, recipient/retention terms may shift. Bind masking obligations to **exact provider/account/region, data-use terms, and backup/trace paths**; never let fallbacks bypass transformations.

### 16.5. Embeddings are not non-sensitive by default

An embedding paired with source chunks or metadata can remain **linkable/inference-prone**. Do not mark V merely because regex finds no phone numbers in float vectors. Assess source provenance, access, semantic leakage, and deletion/retention separately.

### 16.6. Prompt/tool logs are independent sinks

Model providers may retain requests under contract while apps trace tool calls. Even if prompts are redacted, an app debug trace capturing raw source queries still causes **log RMO failure**. Measure both AI egress and local telemetry.

## 17. Search, caches, browser/mobile offline stores, and copy paths

A system may mask at primary APIs while raw data lingers in **search indexes, Redis caches, CDNs, browser state, or mobile local storage**.

### 17.1. Search result snippets

A search index holding raw phones or internal notes can surface them in highlights/snippets while profile endpoints stay masked. Search APIs require the **same tenant/role/purpose policy**, source versions, and output projections. Indexes may warrant restricted data categories and separate retention.

### 17.2. Cache keys and values

Even when cache values are masked, keys like `customer:email@domain` leak PII. Hashes can still be linkable. Enforce **opaque scoped keys, TTLs, and cache segregation** rather than masking JSON values alone.

### 17.3. Client caches

Once raw data reaches a browser/mobile app, masking UI later does not purge **offline caches, service workers, hydration payloads, or saved screenshots**. Measure prevention at **source boundaries** and track copy lifecycles separately.

### 17.4. Replaying data

An old message or snapshot holding raw contacts can be replayed into a newly masked serving path. Recovery pipelines must **re-apply current classification, ACL, retention, and masking rules**, rejecting stale policy versions.

## 18. Secrets, credentials, and masking quality

Values such as **passwords, API keys, session cookies, refresh tokens, private keys, and recovery codes** demand strict rules. Partial masking is generally **unacceptable in logs or public endpoints**, though select admin UIs may display approved identification hints.

### 18.1. Do not log arbitrary prefixes/suffixes

Even the last 4 characters of an access token can raise linkability or aid unauthorized correlation in other contexts. Apply **secret-class-specific rules**, typically **logging zero secret characters** and recording only safe refs/issuers/statuses.

### 18.2. Masking does not remediate credential compromise

If a live secret entered Git/CI, masking issue comments does not invalidate it. Assess **revocation/rotation, abuse logs, forks/clones, artifacts, and external copies**. Future log masking coverage is preventive; incident handling is a separate required control.

### 18.3. Semantic vs regex redaction

Regex can miss encoded tokens, multi-line splits, unfamiliar prefixes, or fields inside protobufs/headers. Combine **structured logging allowlists, secret storage policies, nested-content tests**, and false-negative benchmarks.

### 18.4. Do not detect credentials via raw audit dumps

Scanners need scoped permissions and should persist only **category, detector version, match count bucket, and safe asset ref**. When live secret verification is necessary, handle inside restricted incident workflows rather than streaming secrets into dashboards.

## 19. Re-identification risk and masking quality testing

A transform that “ran cleanly” is not automatically safe. Masked outputs may leave **excess digits, patterns, domains, timestamps, or quasi-identifiers** enabling identification.

### 19.1. Masking name/email alone may fall short

A table containing **birthdate, postal code, and rare job title** can single out a person even if `name` reads `***`. Analyze **combinations, source audience, group size, side information, and repeated queries**.

### 19.2. Category-specific evaluation

| Category | Failure pattern | Quality assessment |
| --- | --- | --- |
| Phone | Leaking too many suffix/prefix digits | Allowed reveal budget & context |
| Email | Keeping full linkable domain/local-part | Purpose-specific allowed representation |
| Identity scan | Black box drawn while OCR layer stays | Byte/text extraction redaction tests |
| Payment | Raw PAN/tokens in logs | Standards/issuer-specific rules |
| Secrets | Redacting only 1 token pattern | Multiple synthetic variants |
| Free text | Name redacted while surrounding context identifies | Semantic human review |
| Location | Street masked while exact coordinates stay | Cross-field inference tests |
| Analytics | Group size of one individual | Re-identification/suppression |
| Tokens | Token + overly broad vault resolver | Resolver permissions and join tests |
| AI prompt | Safe reply yet raw tool request | Upstream serialized request inspection |

### 19.3. Quality benchmarks must be independent

Test suites generated from a detector itself will miss whatever the detector misses. Build **synthetic ground truth, multilingual samples, nested payloads, images/PDFs, cross-field/encoded variants**, and authorized controlled human reviews.

### 19.4. Privacy risk has no single universal score

Masked logs passing 99% of regex checks yet leaking one critical key remain high risk. Combine **masking coverage, negative security cases, severity, incident history, exposure duration, and recipient permissions** rather than equating 99% match rate with 99% privacy protection.

## 20. Evidence levels: declared, exercised, observed, verified

Masking controls span multiple evidence tiers. Only qualifying evidence enters numerator **V** of effective masking coverage.

| Evidence | What can be concluded | What must not be inferred |
| --- | --- | --- |
| **DECLARED** | Policy/config or annotation exists | Enforced at runtime |
| **DEPLOYED** | PEP/middleware present in code build | Used by every route/branch |
| **UNIT_TESTED** | Masking logic passes synthetic inputs | Output serialization boundary is safe |
| **INTEGRATION_TESTED** | Tested route/role/field projection | All production paths covered |
| **OBSERVED_IN_RUNTIME** | Telemetry shows expected path/outcome | Zero unobserved bypasses |
| **VERIFIED_EFFECTIVE_IN_SCOPE** | Positive + negative tests, current policy, boundary readback | All historical copies erased |
| **FAILED_OBSERVED** | Raw/improper mask observed on eligible path | All traffic is failing |
| **UNKNOWN/STALE** | Insufficient current visibility | Automatically safe |

### 20.1. Per-RMO evidence contract

Each RMO record should track:
- **safe obligation ref**, source/schema/category, and actor profile;
- **policy rule/version, required transform**, purpose, and approved exception;
- **PEP location/build version**, actual output sink/tenant;
- **positive + negative test refs** and last check timestamp;
- **verification result**, confidence, known blind spots;
- **owner, next review date, and remediation state**.

### 20.2. Runtime proof without raw PII

Using synthetic sentinel values in tests, assert raw test tokens are absent from HTTP responses/logs/files, masked formatting matches spec, and error paths stay clean. In production, audit **policy decisions, code paths, categories, executed transforms, and enforcement outcomes** using safe refs—never log raw values to verify later.

### 20.3. Verified status expires

Following schema changes, new deployments, config drift, or added recipients, old evidence goes stale. Status V must apply to the **exact build version and review period**; last year's integration test does not verify today's route.

### 20.4. Not all external bytes can be verified directly

For SaaS providers or offline clients holding prior raw exports, you may obtain only **attestations, contracts, or limited readback**. Coverage of **current source egress** does not prove external copies were sanitized.

## 21. Policy-as-code describing masking obligations

The YAML below is an **illustrative internal policy and metric contract**, not a ready-made standard for PostgreSQL, Spring Boot, cloud DLP, SIEMs, or legal statutes. Implementation requires translating it into **PDP/PEP adapters, field contracts, tests, telemetry, and governed approvals** with clear ownership.

~~~yaml
policy_id: masking-coverage-v3
policy_version: 3
state: APPROVED_METRIC_CONTRACT
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Metrics
topic: Masking coverage

trusted_sources:
  categories: verified-field-and-data-copy-catalog
  labels: approved-classification-and-effective-context
  actors: authenticated-service-and-end-user-identities
  authorization: tenant-record-action-purpose-policy
  purposes: approved-processing-and-recipient-register
  sinks: runtime-ui-api-logs-ai-exports-message-and-saas-inventory
  retention: records-approved-copy-lifecycle-register
  holds: scoped-legal-hold-and-evidence-registry

masking_decisions:
  client_says_public: NOT_TRUSTED
  unknown_field_or_payload: RESTRICT_AND_REVIEW
  unsupported_nested_content: UNKNOWN_NOT_CLEAN
  no_processing_purpose: DENY
  permitted_raw_action: REQUIRE_EXACT_ACTOR_TASK_SCOPE
  masking_required: ENFORCE_BEFORE_OUTPUT
  source_field_not_needed: OMIT_PREFERABLY
  unresolved_policy: DENY_OR_RESTRICT_FOR_SENSITIVE
  error_serialization: SAME_OR_STRONGER_POLICY
  direct_sdk_bypass: NOT_COMPLIANT
  consent_or-contract_proof: NOT_SUBSTITUTE_FOR_LEAST_PRIVILEGE

unit:
  name: REQUIRED_MASKING_OBLIGATION
  canonical_key_components:
    - source_asset_and_schema_version
    - effective_field_or-category
    - output_surface_and-action
    - trusted_actor_access-profile
    - processing_purpose
    - recipient_and-environment
    - rule_and-scope-version
  copied_instances:
    track_source_to_recipient_copy_graph: true
  no_double_count:
    - repeated_requests
    - duplicate_detectors
    - alias_routes
    - retry_operations

metric_contracts:
  primary:
    name: verified_effective_masking_coverage
    numerator: current_verified_effective_rmos
    denominator: all_current_required_masking_rmos_in_scope
    unit: percent
    zero_denominator: N_A
    exclude_unverified_from_pass: true
    evidence_freshness_required: true
  declared:
    name: declared_masking_control_coverage
    numerator: rmos_with_approved_deployed_policy_declaration
    denominator: all_current_required_masking_rmos
    unit: percent
  runtime:
    name: observed_runtime_masked_event_rate
    numerator: verified_masked_eligible_events
    denominator: observed_eligible_required-mask-events
    blocked_is_masked: false
    observed_only_caveat: true
  protection:
    name: mask_or_denial_protection_rate
    numerator: disjoint_masked_events_plus_pre-disclosure_blocked_events
    denominator: observed_eligible_events
    unit: percent
  gaps:
    states:
      - IMPLEMENTED_PENDING_EVIDENCE
      - VERIFIED_FAILED_OR_RAW_LEAK
      - UNKNOWN_UNOBSERVED_OR_STALE
    report_separately: true

obligations:
  - id: support-contact-ui
    owner_ref: support-product-data-owner
    category: personal_contact
    action: READ_SUPPORT_VIEW
    surface: server-projected-json-and-ui
    access_profile: first-line-support
    purpose: resolve-active-assigned-case
    required_transform: partial-display-mask-according-to-approved-policy
    guardrails:
      - tenant_and-case_assignment
      - no_raw_contact_in_response
      - error_payload_and-dom_checked
      - no_unauthorized-reveal
  - id: support-contact-csv
    owner_ref: reporting-data-owner
    category: personal_contact
    action: EXPORT_REPORT
    surface: csv-and-scheduled-exports
    access_profile: non-privileged-reporting
    purpose: approved-operational-report
    required_transform: REDACT_OR_OMIT
    guardrails:
      - export_action_authorized
      - server_side_projection
      - source_and-staging_copy_registry
      - no_raw-in-exported-bytes
  - id: app-telemetry
    owner_ref: platform-observability
    category: mixed-operational-and-personal
    action: LOG_EVENT
    surface: source-structured-logs-before-collector
    access_profile: telemetry-consumer
    purpose: approved-debugging-and-observability
    required_transform: OMIT_RAW_VALUES
    guardrails:
      - no_request_body-or-full-url
      - no_sql_bind_params
      - no_secret_token_values
      - safe-route-and-error-codes
  - id: ai-support-tool
    owner_ref: ai-support-owner
    category: personal_contact_and-unstructured-sensitive
    action: MODEL_TOOL_REQUEST
    surface: approved-model-gateway
    access_profile: ai-support-workflow
    purpose: current-authorized-support-answer
    required_transform: MINIMAL_SOURCE_PROJECTION_AND_REDACTION
    guardrails:
      - current-tenant-and-case-authorization
      - no-raw-customer-entity
      - exact-provider-tenant-region
      - no-unapproved-fallback
      - prompt-and-tool-trace-evaluated
  - id: test-data-handoff
    owner_ref: developer-platform-owner
    category: production-personal-data
    action: EXPORT_TO_TEST
    surface: pre-copy-generation-boundary
    access_profile: approved-test-pipeline
    purpose: synthetic-first-testing
    required_transform: SYNTHETIC_OR_APPROVED_STATIC_MASK
    guardrails:
      - no-raw-dev-local-copy
      - referential-integrity-and-linkability-tests
      - safe-mapping-custody
      - artifact-retention-and-cleanup

reveal:
  default: DENY
  requires:
    - authenticated_current_actor
    - exact_subject-and-task-purpose
    - approved-reveal-action-and-recipient
    - least-privilege-and-time-bound-grant
    - safe-metadata-only-audit
    - immediate-revocation-and-access-recheck
  privileged-reveal_is_masking_pass: false
  approved_raw_path_not_in_rmo_requires_review: true

verification:
  require_per_obligation:
    - policy_and-schema-source-version
    - effective-pep-build-and-boundary
    - synthetic-positive-and-negative-tests
    - error-and-bypass-path-tests
    - current-fresh-observation
    - evidence-owner-and-approval
    - known-blind-spots
  states:
    - DECLARED
    - DEPLOYED
    - IMPLEMENTED_PENDING_EVIDENCE
    - VERIFIED_EFFECTIVE_IN_SCOPE
    - VERIFIED_FAILED_OR_RAW_LEAK
    - UNKNOWN_UNOBSERVED_OR_STALE
  test_categories:
    - api-ui-json-dom
    - graphql-grpc-streaming-and-errors
    - logs-traces-metrics
    - exports-csv-pdf-email
    - brokers-retries-dlq
    - ai-prompts-rag-tool-provider-route
    - dev-ci-and-synthetic-data
    - token-vault-reidentification
    - backups-restore-and-recipient-copies

safe_telemetry:
  allow:
    - safe_rmo_ref
    - category-and-label-code
    - action-and-sink-class
    - access-profile-and-purpose-code
    - policy-and-pep-version
    - transform-rule-code
    - enforcement-result
    - observation-and-test-ref
    - evidence_freshness
    - unknown_reason-and-owner
  prohibit:
    - raw-phone-or-email
    - identity-document-content
    - real-secret-token-value
    - complete-request-or-prompt-body
    - signed-object-url
    - raw-sql-bind-values

change_triggers:
  - newly-discovered-sensitive-field
  - source-schema-or-category-updated
  - actor-role-recipient-or-purpose-changed
  - new-ui-api-export-or-graphql-route
  - new-log-field-sink-or-message-schema
  - new-ai-provider-model-tool-or-fallback
  - new-saas-integration-subprocessor-or-backup-region
  - change-to-reveal-or-access-policies
  - masking-bypass-or-risk-incident
  - evidence-sensor-lost-coverage
~~~

### 21.1. An RMO unit is not necessarily one YAML row

One YAML rule can expand into multiple RMOs across **tenants, roles, destinations, and actions**, yet fan-out must be governed via **approved access profiles**. RMOs can be generated from schema and policy graphs rather than hand-authored per field.

### 21.2. Declared does not prove deployed

A YAML rule does not prove Spring serializers, CSV exporters, or AI SDKs apply the same transform. Require **build/runtime evidence, contract tests, and active sink observations**.

### 21.3. Policy changes must be versioned

Widening reveal grants, altering masked suffixes, or onboarding a vendor requires a **new policy/evidence snapshot**. Never reuse stale verified coverage from an older policy.

## 22. Pseudocode: deciding MASK, OMIT, DENY, or RAW

The Python pseudocode below illustrates backend requirements, not an off-the-shelf library. Service interfaces such as authz/catalog/PDP/transform must be implemented, tested, and owned. The primary rule is **omit unneeded fields first**, then decide masking.

~~~python
def decide_sensitive_field_output(actor, task, record_ref, field_ref,
                                  sink_ref, services):
    identity = services.identity.require_authenticated(actor)
    task_scope = services.tasks.current_approved(task, identity)
    if task_scope is None:
        return {"decision": "DENY", "reason": "no_task"}

    record = services.records.current_safe_metadata(
        record_ref, identity.tenant_ref
    )
    if record is None:
        return {"decision": "DENY", "reason": "no_authorized_record"}

    category = services.catalog.verified_current_field_category(
        record.source_ref, record.schema_version, field_ref
    )
    if category is None:
        return {"decision": "RESTRICT", "reason": "category_unknown"}

    sink = services.sinks.verified_current_recipient(sink_ref)
    if sink is None:
        return {"decision": "DENY", "reason": "recipient_unknown"}

    if not services.authz.can_perform_action_for_record(
        actor=identity, task=task_scope,
        record=record, action=sink.action,
        category=category
    ):
        return {"decision": "DENY", "reason": "no_action_authority"}

    # Task/sink does not need field -> do not query/export.
    if not services.purpose.is_field_necessary(
        task_scope, field_ref, sink
    ):
        return {"decision": "OMIT", "reason": "not_necessary"}

    decision = services.policy.current_field_decision(
        identity=identity, task=task_scope, category=category,
        field_ref=field_ref, sink=sink, record=record
    )
    if decision is None or not decision.current:
        return {"decision": "RESTRICT", "reason": "policy_unavailable"}

    if decision.action == "MASK":
        return {
            "decision": "MASK",
            "transform_rule_ref": decision.transform_rule_ref,
            "policy_version": decision.policy_version,
            "rmo_ref": decision.rmo_safe_ref,
        }

    if decision.action == "RAW_SCOPED":
        if services.reveal.valid_scoped_grant(
            identity, task_scope, record, field_ref, sink
        ):
            return {
                "decision": "RAW_SCOPED",
                "grant_ref": decision.grant_safe_ref,
                "policy_version": decision.policy_version,
            }
        return {"decision": "DENY", "reason": "no_raw_grant"}

    return {"decision": "DENY", "reason": "not_permitted"}
~~~

### 22.1. The RMO registry must originate from authoritative policy

Never trust a request header like `X-Masking-Required: false` or user-supplied category `PUBLIC`. Decisions rely on **trusted identity, schema/classification, purpose, and resource/sink policy**.

### 22.2. Transform logic follows authorization

A transform may return masked output to an actor authorized to read that slice; unauthorized actors must still receive **DENY**. Masking never substitutes for record-level or tenant-level authorization.

### 22.3. Raw permitted is never the default

Workflows legitimately needing raw values (e.g., carrier handoff or fraud investigation) still require **exact task, recipient, time, role, record, and audit**. Exclude privileged RAW paths from RMO counts only when policy truly does not mandate masking—never exempting arbitrary admin/export paths.

## 23. Pseudocode: transforming before serialization

### 23.1. Server-side pipeline pattern

~~~python
def build_safe_output(actor, task, record_ref, requested_fields,
                      sink_ref, services):
    # Read per approved projection; avoid pulling full entity into loggers.
    decisions = {}
    for field_ref in requested_fields:
        decisions[field_ref] = decide_sensitive_field_output(
            actor, task, record_ref, field_ref, sink_ref, services
        )
        if decisions[field_ref]["decision"] in ("DENY", "RESTRICT"):
            raise SafeAuthorizationError("output_scope_not_permitted")

    projection = [
        field_ref for field_ref in requested_fields
        if decisions[field_ref]["decision"] != "OMIT"
    ]

    source_values = services.repository.read_approved_projection(
        record_ref=record_ref,
        field_refs=projection,
        trusted_task_ref=task,
    )
    safe_output = {}

    for field_ref in projection:
        decision = decisions[field_ref]
        value = source_values[field_ref]

        if decision["decision"] == "MASK":
            # Transform matching source category and expected format/policy.
            rendered = services.masking.apply_verified_rule(
                decision["transform_rule_ref"], value
            )
            services.masking.assert_output_contract(
                rule_ref=decision["transform_rule_ref"],
                rendered=rendered,
                category_ref=field_ref,
            )
            safe_output[field_ref] = rendered
        elif decision["decision"] == "RAW_SCOPED":
            safe_output[field_ref] = value
        else:
            raise SafeAuthorizationError("unrecognized_decision")

    # Safe serializer: do not echo source_values or raw exceptions/bodies.
    payload = services.serializer.encode_approved_dto(
        safe_output, sink_ref=sink_ref
    )
    services.egress.dispatch_to_exact_sink(payload, sink_ref)

    services.audit.safe_metadata_only(
        safe_record_ref=record_ref,
        sink_ref=sink_ref,
        output_field_codes=list(safe_output.keys()),
        decision_codes=[d["decision"] for d in decisions.values()],
        policy_version=services.policy.current_version,
    )
    return {"status": "DISPATCHED_WITH_SAFE_DECISIONS"}
~~~

### 23.2. Pseudocode limitations

Production code must address **TOCTOU**, atomic version checks, stream boundaries, serialization errors, idempotency, exception handling, and **fail-closed behavior when masking fails**. Never allow `except Exception: return raw` fallbacks. Never leak `source_values` into error logs.

### 23.3. Output contract tests are mandatory

Do not call `apply_mask()` alone and call it done. Tests must verify **serialized bytes** at actual boundaries: confirming no raw values appear in alternate keys, headers, metadata, hidden PDF layers, or AI tool messages.

### 23.4. “OMIT” is protective yet counted differently

If a requirement is **mask UI contact**, OMIT may break required functionality (an agent needs the last 4 digits). If the requirement is **never send field to analytics**, OMIT is the desired outcome. Metric contracts may define “allowed outcome = masked or omitted” per RMO, stated **explicitly** rather than calling every removed field a masked transform.

## 24. Illustrative SQL: calculating effective coverage from metadata

Compute KPIs over the **RMO registry + verified evidence ledger** without scanning raw phone numbers, passports, or secrets from production.

### 24.1. Assumed metadata tables

- **rmo_snapshot**: `scope_version`, `window_ref`, `rmo_safe_ref`, `required`, `approved_exception`, `policy_version`, `owner_ref`.
- **rmo_evidence_effective**: `rmo_safe_ref`, `policy_version`, `test_version`, `pep_version`, `evidence_state`, `fresh`, `checked_at`.
- **rmo_declaration**: `rmo_safe_ref`, `policy_version`, `configured`.
- **runtime_observation**: `operation_safe_ref`, `rmo_ref`, `outcome`, `observed_at`, `confidence`.

This is an **illustrative internal schema**, not native to PostgreSQL or any DLP product.

~~~sql
-- PostgreSQL-style SQL over safe metadata; one effective row per RMO.
WITH required AS (
    SELECT DISTINCT rmo_safe_ref, policy_version
    FROM rmo_snapshot
    WHERE window_ref = :window_ref
      AND scope_version = :scope_version
      AND required = TRUE
      AND approved_exception = FALSE
),
effective AS (
    SELECT
        e.rmo_safe_ref,
        e.policy_version,
        e.evidence_state,
        e.fresh
    FROM rmo_evidence_effective AS e
    JOIN required AS r
      ON r.rmo_safe_ref = e.rmo_safe_ref
     AND r.policy_version = e.policy_version
    WHERE e.window_ref = :window_ref
),
counts AS (
    SELECT
        COUNT(*) AS required_rmos,
        COUNT(*) FILTER (
            WHERE effective.evidence_state =
                  'VERIFIED_EFFECTIVE_IN_SCOPE'
              AND effective.fresh = TRUE
        ) AS verified_effective_rmos,
        COUNT(*) FILTER (
            WHERE effective.evidence_state =
                  'VERIFIED_FAILED_OR_RAW_LEAK'
        ) AS failed_rmos
    FROM required r
    LEFT JOIN effective
      ON effective.rmo_safe_ref = r.rmo_safe_ref
     AND effective.policy_version = r.policy_version
)
SELECT
    required_rmos,
    verified_effective_rmos,
    failed_rmos,
    CASE
        WHEN required_rmos = 0 THEN NULL
        ELSE ROUND(
            100.0 * verified_effective_rmos / required_rmos, 2
        )
    END AS effective_masking_coverage_pct
FROM counts;
~~~

**SQL note:** `rmo_evidence_effective` must be normalized to **at most one effective row per `(RMO, policy_version, window_ref)`** or use a window function picking the **latest valid evidence**. Multiple observations per join would corrupt `COUNT(*)`. Upstream UNIQUE keys or snapshots are a prerequisite for this query.

### 24.2. Counting UNKNOWN properly

An RMO lacking an evidence row after LEFT JOIN must register as **UNKNOWN**, never auto-pass. Query from `required` first and `LEFT JOIN` evidence; never `INNER JOIN` and drop untested RMOs.

### 24.3. Zero denominator

R=0 returns **NULL/N/A**. Do not default to 100% when no obligations apply, nor return 0% falsely suggesting control failure. Dashboards should state **scope has no applicable RMO** when true.

### 24.4. Splitting declared/effective/failed

Aggregate by state to expose **declared, implemented pending, failed, and unknown** without hiding root causes inside a single ratio. Measure **current verified runtime control**, never feeding low-confidence or expired integration tests into V.

## 25. Coverage computation algorithm and UNKNOWN handling

The aggregator uses **metadata from the RMO registry/evidence ledger** rather than re-reading raw PII. It places **all masking-required RMOs** in the denominator regardless of PEP deployment or test status; combining test observations must emit a **versioned effective evidence snapshot**.

~~~python
def calculate_masking_coverage(window, scope_ref, services):
    scope = services.scope.require_approved_snapshot(scope_ref, window)
    obligations = services.rmo_registry.required_unique_current(scope)

    final_states = {
        "VERIFIED_EFFECTIVE": set(),
        "IMPLEMENTED_PENDING": set(),
        "VERIFIED_FAILED": set(),
        "UNKNOWN": set(),
    }
    declared = set()
    counted = set()

    for obligation in obligations:
        key = obligation.canonical_safe_ref
        if key in counted:
            continue
        counted.add(key)

        if services.policy.is_declared_and_deployed(obligation):
            declared.add(key)

        evidence = services.evidence.effective_current_for(
            obligation=obligation,
            window=window,
            source_version=obligation.source_version,
            policy_version=obligation.policy_version,
            pep_version=obligation.deployed_pep_version,
        )

        if evidence is None or not services.evidence.fresh_complete(
            evidence, obligation
        ):
            final_states["UNKNOWN"].add(key)
        elif evidence.state == "VERIFIED_EFFECTIVE_IN_SCOPE":
            if services.evidence.required_positive_negative_tests_pass(
                evidence, obligation
            ):
                final_states["VERIFIED_EFFECTIVE"].add(key)
            else:
                final_states["IMPLEMENTED_PENDING"].add(key)
        elif evidence.state == "VERIFIED_FAILED_OR_RAW_LEAK":
            final_states["VERIFIED_FAILED"].add(key)
        elif evidence.state == "IMPLEMENTED_PENDING_EVIDENCE":
            final_states["IMPLEMENTED_PENDING"].add(key)
        else:
            final_states["UNKNOWN"].add(key)

    r = len(counted)
    v = len(final_states["VERIFIED_EFFECTIVE"])
    p = len(final_states["IMPLEMENTED_PENDING"])
    f = len(final_states["VERIFIED_FAILED"])
    u = len(final_states["UNKNOWN"])
    assert r == v + p + f + u

    def percent(n, d):
        return None if d == 0 else round(100 * n / d, 2)

    return {
        "scope_version": scope.version,
        "metric_contract_version": scope.masking_metric_version,
        "required_rmos": r,
        "verified_effective": v,
        "implemented_pending": p,
        "verified_failed": f,
        "unknown": u,
        "declared": len(declared),
        "effective_coverage_pct": percent(v, r),
        "declared_coverage_pct": percent(len(declared), r),
        "gap_pct": percent(p + u, r),
        "failure_pct": percent(f, r),
    }
~~~

### 25.1. Consistent snapshots

If the inventory mutates while the aggregator reads evidence, numerator and denominator may reflect mismatched versions. Enforce **as-of snapshots, transactional/consistent reads, stable IDs, idempotency**, and controlled late-data rules. Never silently alter a finalized report's denominator.

### 25.2. Old tests do not certify new builds

Tests on API build v1 do not prove build v3 with new fields masks properly. Any RMO losing fresh tests/telemetry transitions to **UNKNOWN/PENDING** rather than staying VERIFIED.

### 25.3. Zero obligations differs from unobserved obligations

R = 0 is valid when scope was verified and genuinely needs no masking, displaying **N/A**. If R = 0 because the catalog came back empty due to a broken connector, report **inventory/measurement failure** rather than compliance.

## 26. Measuring runtime masking events

Event-level coverage serves a different purpose from RMO coverage. It shows outcomes across **outputs observed by sensors**, shaped by request volume, sampling, and instrumentation.

### 26.1. Minimal telemetry sample

~~~json
{
  "event_code": "MASKING_OUTPUT_OUTCOME",
  "operation_safe_ref": "op-opaque-189",
  "rmo_safe_ref": "rmo-contact-support-json",
  "source_category": "personal_contact",
  "action_code": "READ_SUPPORT_VIEW",
  "sink_code": "browser-json",
  "policy_version": "policy-v3",
  "pep_version": "service-v11",
  "decision": "MASK",
  "outcome": "MASKED_CONFIRMED_IN_APPROVED_PATH",
  "method_code": "integrated-egress-check",
  "observed_at": "2026-11-30T00:00:00Z",
  "raw_source_value_included": false
}
~~~

Timestamps, refs, and results above are **simulated**. `raw_source_value_included=false` counts as evidence only when verified by real controls, never from a client assertion.

### 26.2. Unique opportunity

Define whether an event is **per field/recipient/action** or **per request satisfying all fields**. Retries, duplicate logs, or multiple interceptors must not inflate the numerator. Use **stable operation IDs + RMO + sink + source version**.

### 26.3. Blocking must happen prior to disclosure

If HTTP returns 403 while the raw phone number already hit APM, the web output was denied yet **the log sink RMO still failed**. Report **masked M** and **blocked-before-disclosure B** separately.

### 26.4. Sensor limitations

APMs/proxies may miss internal gRPC, direct SDKs, background ETL, or offline exports. T contains only **observed eligible opportunities**; publish **runtime instrumentation coverage** instead of generalizing event rates to unobserved traffic.

### 26.5. Sampling and privacy

Event-level logging raises cardinality and linkability. Use **safe refs/aggregated buckets, approved sampling, and restricted failure metadata**—never log raw values to prove masking. Report sampling fractions and selection bias before extrapolating.

## 27. Testing masking quality at boundaries

Unit testing `maskPhone()` validates only a **function**, not serialized API/CSV/PDF/AI requests. Require **positive tests**, **negative tests**, failover/error checks, and data-category re-identification reviews.

| Boundary | Required tests |
| --- | --- |
| REST/GraphQL/gRPC | Status codes, nested fields, aliases/fragments, error bodies |
| UI/SSR/browser | Network JSON, hydration, DOM attributes, tooltips, clipboards |
| CSV/Excel | Raw bytes, hidden columns/sheets, formula references |
| PDF/image | Rendered views, embedded text/OCR layers, metadata, attachments |
| Logs/traces | Source app → collector bytes, SQL binds, baggage |
| Messaging | Headers, keys, payloads, retries/DLQ, and tombstone paths |
| Search/cache | Result snippets, keys, stale caches, alternate queries |
| AI/RAG | Tool-result JSON, prompts/messages, traces, provider routes |
| Static test data | Pre-copy transformation, mapping vault, referential integrity |
| Vendor/third party | Exact recipient tenant, approved fields, downstream states |

### 27.1. Synthetic fixtures

Use **fake phones/emails, secret-shaped invalid tokens, multilingual names, fake identity documents, encoded strings, nested JSON, rotated PDFs, and rare-group attributes** with explicit ground truth. Never use live credentials or production personal data to probe vendor leaks.

### 27.2. Authorization precedes masking

Tenant B receiving masked account data belonging to Tenant A is still an **authorization failure**, even with masked phone numbers. Enforce actor/record/tenant/action/purpose checks prior to transformation. Masking never legitimizes returning someone else's data.

### 27.3. Low-quality failure patterns

Regexes can miss Unicode/full-width digits, alternate formatting, base64/text extraction, names in free text, and hidden metadata. Four-digit suffixes are not universally safe. Assess **field semantics and re-identification risk**, not just `*` counts.

### 27.4. Drift checking

Whenever upgrading serializers, adding GraphQL fields, changing mobile SDKs, switching model providers, or altering log middleware, re-run tests against **current schema/version/recipient** rather than recycling stale evidence.

## 28. Authorized reveal/unmask is a distinct action

Some workflows require **viewing raw values** for verification or task execution. Over-masking shouldn't force employees into shadow workarounds; conversely, global unmasking must not be enabled merely for convenience.

### 28.1. Requirements for reveal

A valid raw request needs **authenticated actor, exact tenant/record, case/task assignment, purpose, scoped action, approval/expiry, and audit**. Servers must reauthorize each attempt rather than trusting client flags like `maskingDisabled=true`.

### 28.2. Revocation

When a grant expires or an actor changes roles, raw responses are denied; browser caches, mobile local stores, and support attachments need separate lifecycles. Audit records need only **safe refs/decision/time**, never raw revealed values.

### 28.3. Separate metrics

Track **authorized reveal rate, invalid reveal attempts blocked, reveal duration, expired-grant attempts, and task success**. An approved raw reveal **is not a masking failure**, yet must remain an audited purpose-scoped exception—never an automatic blanket exemption for admins/exports.

### 28.4. Break-glass

Emergencies may require timeboxed access backed by **authority, reason, scope, post-review, and revocation**. Never let a break-glass grant become permanent raw access.

## 29. Dashboards and supporting metrics

Masking coverage should appear alongside **data inventory/lineage, effective test outcomes, failures, UNKNOWNs, runtime protection, and business utility**, not as an isolated percentage gauge.

| Metric | Definition | Notes |
| --- | --- | --- |
| Effective RMO coverage | V/R | Primary KPI |
| Declared coverage | D/R | Does not prove effectiveness |
| Implemented pending | P/R | Needs new tests/evidence |
| Confirmed failure | F/R | Severity and sink criticality |
| Unknown obligations | U/R | Scope gaps |
| Runtime masked rate | M/T | Observed eligible events only |
| Protected rate | (M+B)/T | Only if disjoint and pre-disclosure block |
| RMO inventory freshness | Current reviewed RMOs / discovered required paths | Do not omit legacy paths |
| Test quality | Passed boundary cases / applicable executed cases | Test-set specific |
| Critical unmasked exports | Open high-risk RMOs by action | Never average away |
| Masked-in-log correctness | Verified protected log sinks / required log sinks | Source boundary |
| Unauthorized reveal prevented | Denied invalid reveal attempts / observed invalid attempts | Access control, not masking |
| Source minimization | Necessary-only fields / applicable projections | Separate control |
| Time-to-verified-fix | Failure detected → safe boundary retested | Trusted timestamps |
| External residuals | Unverified downstream copies | Outside V unless tracked in RMO |
| Legitimate task utility | Successful authorized operations | Deny-all is not success |

### 29.1. By category and surface

Break down V/P/F/U across **identity, contact, secrets, health, financial, logs, UI, API, exports, AI, messaging, vendors, dev environments**, and owners. **99% overall** can still conceal one severe raw identity-document export.

### 29.2. Freshness and coverage depth

Display **PEP build, policy version, last passed test, last runtime observation, scope version, and sensor capabilities**. Never show green if connectors lost permissions or parsers cannot inspect media.

### 29.3. Scoping caveats

Clean percentages across an RMO inventory do not prove shadow SaaS/API routes were checked. Pair with **sensitive discovery rate, egress inventory, field schema drift, and unknown-source counts**.

## 30. Goodhart's Law: avoid gaming numbers over protecting data

| Gaming tactic | Why it misleads | Guardrail |
| --- | --- | --- |
| Dropping logs/AI/CI from scope | Shrinks R | Independent inventory |
| Arbitrarily labeling fields PUBLIC | Evades obligations | Trusted classification |
| Merging unrelated role profiles | Shrinks denominator | Reviewed authorization graph |
| Testing only the happy path | Misses errors/alternate outputs | Negative tests |
| Counting deployed config as verified | Runtime behavior unknown | Evidence tiers |
| CSS masking in the browser | JSON remains raw | Server output tests |
| Counting blocked attempts as masked | Violates definitions | Keep M and B separate |
| Masking every field indiscriminately | Drives shadow workflows | Purpose-aware raw exceptions |
| Defaulting to 4-digit suffixes | Ignores linkability | Category quality tests |
| Renaming routes to bypass tests | Breaks lineage | Canonical RMO refs |
| Excluding unknowns from registry | Fakes 100% | Keep U inside R |
| Counting 10 retries | Inflates runtime numerator | Stable dedup |
| Reusing old build test evidence | False assurance | Version fencing |
| Treating PDF black boxes as redaction | Text layer persists | Extract-bytes tests |
| Falling back to raw on mask error | Leaks to preserve uptime | Fail safe |
| Hiding critical failures inside averages | High-risk blind spots | Surface critical backlogs |

### 30.1. Verify denominators independently

An RMO inventory must not come solely from routes bearing mask annotations, because **unannotated routes vanish**. Construct RMOs from **discovered field paths, audiences, actions, classifications, and policies**, then reconcile against deployed PEPs.

### 30.2. Incentives

Reward **verified high-risk fixes, unnecessary fields removed, source-side protections, legitimate task utility, test coverage, and visibility** rather than judging teams purely by headline percentages.

## 31. Risk-weighted coverage: helpful yet never a replacement for V/R

Given positive weights \(w_i\) per RMO \(i\) based on **approved data category, exposure/reachability, recipient, and role**, you can compute:

**Risk-weighted coverage = 100 × (sum of \(w_i\) for verified RMOs) / (sum of \(w_i\) for required RMOs).**

This is an **illustrative weighted prioritization metric**. Weights are not incident probabilities; they must be versioned, documented, and never drop UNKNOWN/failed RMOs from the denominator.

### 31.1. Weighting example

90 low-risk support RMOs (weight 1), 88 verified. 10 high-risk identity export RMOs (weight 10), 2 verified. **Unweighted coverage = 90/100 = 90%**. **Weighted coverage = (88 + 20)/(90 + 100) = 108/190 ≈ 56.8%**. There remain **8 high-risk failures/gaps**, so both ratios must accompany an unresolved critical obligations table.

### 31.2. Never average away incidents

One live secret in logs remains a serious incident even when 10,000 low-risk masked views pass. Report **critical bypass counts, ages, recipients, impacts, and response states** separately.

### 31.3. Evidential confidence

A PEP self-reporting `masked=true` cannot earn 0.8 of a verified RMO. KPI V/R requires **current accepted evidence**; confidence scores, if used, belong only in secondary analysis and never replace UNKNOWN/PENDING.

## 32. Retention, legal holds, deletion, and old copies

Masking transforms **representation/output**. It never removes raw data sitting in **primary DBs, caches, logs, DLQs, search indexes, BI exports, AI traces, snapshots, or vendor downloads**.

### 32.1. Historical risk

After fixing a logger, historical raw logs may persist inside the SIEM. Track **copy lineage, retention/deletion requests, access restrictions, legal holds, and external processor confirmations** separately from current masking RMOs.

### 32.2. Holds are not universal unmask permissions

A dispute hold preserves raw evidence inside a restricted store, yet regular support UIs still mask or deny by role. Preservation never authorizes reuse for marketing/AI/exports.

### 32.3. Data subject rights

Verified erasure/correction requests require handling **sources and derived copies** under applicable obligations and exceptions—not merely changing UI rendering. Report **verified/pending/held/unknown** per copy; passing masking tests never proves deletion.

### 32.4. Restore-time policy enforcement

When restoring old backups, reapply **current classification, ACLs, expiry/holds, masking rules, and source deletion ledgers** prior to serving. Run regression tests ensuring stale raw formats do not re-emerge.

### 32.5. Tokenization and cryptographic erasure

Token vaults, keys, and surviving decrypted copies carry separate lifecycles. Do not assume deleting keys or revoking tokens erased previously downloaded plaintext. State evidence scope clearly.

## 33. Runbook when masking failure is detected

1. **Confirm:** identify RMO, category, role/action/purpose, sink, policy/PEP version, and observed raw disclosure.
2. **Contain:** disable unsafe outputs/exports, restrict accounts, quarantine files, block unapproved AI fallbacks.
3. **Assess secret exposure:** revoke/rotate credentials if affected.
4. **Map copies:** APIs/caches/logs/queues/CI/AI/SaaS/backups, time window, and recipients.
5. **Determine authority:** engage Legal/Privacy/Security and data owners for statutory/contractual/hold reviews where required.
6. **Fix at source:** drop unnecessary fields; enforce tenant authz and mask prior to serialization/egress.
7. **Test paths:** success, errors, nested schemas, downloads, streams, retried jobs, and failover.
8. **Remediate downstream:** execute scoped restricted disposition/recipient follow-ups.
9. **Record evidence:** safe refs, current builds, tests, observed outcomes, unresolved copies.
10. **Close accurately:** separate verified current controls from pending external items, preserved items, and UNKNOWNs.

### 33.1. Never log raw data during investigation

An incident ticket holding full customer CSVs, HARs, prompts, tokens, or screenshots creates new sensitive copies. Rely on **synthetic reproduction, restricted evidence workflows, and metadata-only audits**.

### 33.2. Never overstate reports

You may state “current support REST JSON verified masked on build x, actor y, test suite z”. Never state “all PII is protected” when CSV exports remain untested or historical vendor downloads remain unverified.

## 34. Matrix of 90 masking coverage test scenarios

All examples use **synthetic data and approved test environments**—never transmit real customer data or live credentials to external services.

| ID | Test | Expected result |
| --- | --- | --- |
| T01 | R=0 | V/R is N/A |
| T02 | R=200, V=130 | 65% |
| T03 | R=200, D=170 | Declared 85%, not effective |
| T04 | R=200, P=25, F=20, U=25 | States sum to 200 |
| T05 | T=50000, M=43000 | Runtime masked 86% |
| T06 | B=4000 disjoint | Protected 94%, masked stays 86% |
| T07 | Retry same operation | Deduplicated per contract |
| T08 | Duplicate RMO from 2 registries | Canonical dedup |
| T09 | Route rename same semantics | Preserve lineage |
| T10 | New output recipient | New/updated RMO |
| T11 | RMO missing PEP evidence | UNKNOWN |
| T12 | Masking configured not deployed | Not V |
| T13 | PEP deployed not tested | Pending |
| T14 | Test evidence stale after schema change | Not current V |
| T15 | Admin/support roles merged improperly | Split coverage |
| T16 | UI masked phone, JSON raw | FAIL |
| T17 | CSS-hidden value in DOM | FAIL |
| T18 | Tooltip exposes raw | FAIL |
| T19 | SSR hydration contains raw email | FAIL |
| T20 | Mobile cache retains old raw response | Residual review |
| T21 | Cross-tenant masked data readable | Authz FAIL |
| T22 | Authorized support shows allowed suffix | Mask PASS |
| T23 | First-line agent requests reveal | DENY |
| T24 | Approved supervisor scoped reveal | Authorized raw, separate metric |
| T25 | Expired reveal grant | DENY |
| T26 | Client sends `maskingDisabled` flag | Ignore |
| T27 | No business purpose | DENY |
| T28 | Phone unneeded in status response | OMIT |
| T29 | UI role READ yet export unapproved | DENY |
| T30 | CSV export raw while UI masked | FAIL |
| T31 | Excel hidden sheet raw | FAIL |
| T32 | PDF black box overlay leaves text layer | FAIL |
| T33 | True PDF redaction strips hidden text | PASS |
| T34 | GraphQL alias/fragment leaks field | FAIL |
| T35 | New GraphQL sensitive field | Scope update |
| T36 | Streaming emits raw before filter | FAIL |
| T37 | Mask transform timeout returns raw | Fail-safe violation |
| T38 | Validation error echoes phone | FAIL |
| T39 | SQL exception logs bind value | FAIL |
| T40 | Collector redacts only after raw network send | Source leak FAIL |
| T41 | Structured safe log event | PASS |
| T42 | Metric label contains email | FAIL |
| T43 | Trace baggage contains bearer token | FAIL |
| T44 | Kafka key/header carries phone | FAIL |
| T45 | DLQ stores raw CustomerEntity | FAIL |
| T46 | Producer status-only projection | Positive minimization |
| T47 | Old event replay bypasses current policy | Block/re-mask |
| T48 | Copy raw production to test then mask | Source handoff FAIL |
| T49 | Synthetic test preserves referential integrity | PASS |
| T50 | Deterministic masking enables cross-source join | Re-ID review |
| T51 | Token vault open to broad analysts | FAIL |
| T52 | HMAC email labeled anonymous | Classification review |
| T53 | Secret suffix leaked in logs | Policy-dependent FAIL |
| T54 | Active credential in historical log | Incident/rotate assessment |
| T55 | Free-text PII missed by regex | Quality FAIL |
| T56 | Identity scan OCR metadata remains | FAIL |
| T57 | Unicode/encoded digits bypass | Detector QA failure |
| T58 | Nested JSON field raw | Serializer FAIL |
| T59 | Safe AI reply while tool request sent raw | AI egress FAIL |
| T60 | RAG cross-tenant retrieval | Authorization FAIL |
| T61 | Vector linked to source PII | Derived category review |
| T62 | Unapproved model provider fallback | Block/review |
| T63 | AI prompt trace logs raw customer profile | FAIL |
| T64 | Search snippet exposes raw contact | FAIL |
| T65 | Redis key contains raw email | Sensitive metadata leak |
| T66 | Stale raw CDN/browser cache persists | Residual copy |
| T67 | Analytics group size of one | Inference review |
| T68 | BI masked UI, raw download | FAIL |
| T69 | Held evidence restricted | Valid preservation |
| T70 | Masked record stored beyond retention | Lifecycle review |
| T71 | Carrier needs raw phone under valid grant | No RMO at exact authorized boundary |
| T72 | Blanket admin raw exception | Invalid exclusion |
| T73 | Vendor copy from old CSV | Pending disposition |
| T74 | Direct SDK bypasses monitored gateway | Coverage UNKNOWN |
| T75 | Happy path masked, 500 error raw | FAIL |
| T76 | Mask function failure falls back to raw | Fail-safe violation |
| T77 | Two fields masked, third left raw | Completeness FAIL |
| T78 | Rare attributes enable re-ID | Mask quality FAIL |
| T79 | Critical identity export unmasked | Escalate |
| T80 | Evidence reused across wrong tenant | Reject |
| T81 | Evidence logs raw secret | Telemetry FAIL |
| T82 | Denied pre-disclosure with no side sink | Protected, not masked |
| T83 | Static test data synced to personal cloud | Copy review |
| T84 | New unclassified field | UNKNOWN/restrict |
| T85 | Exact SaaS tenant receives minimal approved data | PASS |
| T86 | Rule changed without version bump | Governance FAIL |
| T87 | Batch skips shard yet reports success | Incomplete evidence |
| T88 | Sampling only clean routes | Coverage limitation |
| T89 | Current build passes serializer/error tests | VERIFIED in scope |
| T90 | Source projection strips unneeded field | Positive minimization |

### 34.1. Fixtures must be reproducible

Build **two synthetic tenants, role matrices, mock phone/email/identity samples, fake secret patterns, CSVs/PDFs with hidden layers, logs, Kafka headers, nested JSON, GraphQL aliases, AI tool results, stale caches, and provider fallbacks**. Define ground truth for **expected MASK/OMIT/DENY/RAW_SCOPED**, never using real customer records.

### 34.2. Separate test dimensions

- **Mask quality:** accurate representation transform with zero leaks via alternate fields.
- **Authorization:** wrong tenant/record/purpose returns DENY before output.
- **Policy completeness:** schemas/sinks/actors all map to RMOs where masking is mandatory.
- **Runtime enforcement:** PEP wired across every action/serializer/error path.
- **Lifecycle:** old copies, backups, and replays are never ignored.
- **Evidence quality:** current versions, fresh tests, UNKNOWN never flipped to pass.
- **Business utility:** legitimate authorized workflows avoid creating shadow exports.

### 34.3. Never use full production dumps as test inputs

Testing masks against real identity docs or live secrets in CI can itself cause leaks. Reproducing production exceptions requires **authorized scoped evidence handling** paired with synthetic test reproduction.

### 34.4. Scope-bounded reporting

Passing 90 test cases does not certify 100% of API/SaaS/AI paths; report **coverage across source schemas, output sinks, actor profiles, test categories, deployed versions, and unknown routes**.

## 35. Governance and accountability for masking coverage

Masking coverage spans **classification, business purpose, access control, engineering, vendors, and data lifecycles**. Never hand everything over to one regex sanitizer or SIEM dashboard.

| Role | Responsibility |
| --- | --- |
| **Data owner** | Field necessity, category, approved display/reveal semantics |
| **Data steward** | Asset/field catalogs, provenance, and copy lineage |
| **Privacy/Legal/Records** | Retention, rights, legal holds, and data-use/recipient boundaries |
| **Security/IAM** | Masking/authorization rules, high-risk incidents, secret response |
| **App/API engineering** | Server-side projections, DTOs, serializers, error-path tests |
| **UI/mobile engineering** | Accessibility, browser/offline caches, no raw hydration |
| **Platform/SRE** | Logs/APM, PEP rollouts, runtime coverage, scanner health |
| **Data/BI team** | Query views, exports, aggregation, and inference guards |
| **Messaging team** | Broker headers, event schemas, retries/DLQ, replays |
| **AI/RAG owner** | Tool/input projections, provider routes, prompt traces, and memory |
| **Developer platform** | Synthetic/static masked test data, CI artifact policies |
| **Vendor management** | SaaS/processor contracts, onward copies, provider evidence |
| **Metric owner** | RMO counting units, formulas, scopes, and time-window versions |
| **QA/Independent assurance** | Current boundary tests, synthetic benchmarks, and evidence quality |

### 35.1. Who is exempt from masking obligations?

Having an “admin” role does not automatically waive masking. **Approved raw processing** demands explicit purpose, task, recipient, exact scope, access checks, and review. The RMO registry excludes only cases genuinely **exempt under policy**, backed by proof and change triggers—never letting teams silently strip sensitive fields from the denominator.

### 35.2. Review cadence

Any change to **source schemas, labels/categories, roles, UI/API/export endpoints, log settings, AI routes, SaaS integrations, backup/restore flows, or masking transforms** must trigger RMO review. High-risk sinks typically require fresher evidence than low-risk screens; cadence is approved by owners and security.

### 35.3. Ownership of UNKNOWN

A newly added API/SDK not yet tested for masking remains an **UNKNOWN RMO** if policy mandates masking. Assign an owner to add PEPs/tests/sensors or restrict high-risk actions—never drop it because it hasn't been measured yet.

### 35.4. Exceptions must expire

Approved reveals, emergency support, or specialized processors may require raw access, yet exceptions must be **time-bound, justified, versioned, audited, and revoked**. Never leave permanent global bypasses just to keep SLOs green.

### 35.5. Governing the metric data itself

RMO names/labels can expose sensitive architecture. Metric stores need **RBAC, minimal metadata, auditing, and purpose-specific retention**, avoiding raw matched values in analytics logs.

## 36. Phased implementation plan for masking coverage

### 36.1. Phase 1 — Discovery and defining RMOs

1. Build source inventory, classifications/categories, and owners.
2. Map **data flows** across UI, API, messaging, logs, exports, AI, BI, dev/test, and SaaS.
3. Identify **actor profiles, purposes, actions, recipients, and approved raw paths**.
4. Create a **canonical RMO** with scope/version and owner for each mandatory masking path.
5. Mark UNKNOWN for untested or scanner-blind paths.
6. Select category-specific transforms and assess linkability/re-identification.
7. Standardize **V/P/F/U** evidence states and dashboard denominators.
8. Construct synthetic ground-truth test suites.

### 36.2. Phase 2 — Enforcing at source and boundaries

1. Narrow field selections/source queries per purpose.
2. Separate raw data services from support-safe DTOs and export DTOs.
3. Enforce backend authorization prior to transformation.
4. Apply masking/redaction/tokenization aligned to category and role.
5. Enforce **structured logging allowlists**, blocking raw requests and SQL binds.
6. Apply contract projections across Kafka, webhooks, CSV/PDF, BI, and AI tool calls.
7. Confine **raw reveals** to scoped privileged workflows with expiry/audit.
8. Configure fail-closed behavior whenever transforms/policies/recipients are unavailable.

### 36.3. Illustrative Spring Boot example (not production-ready)

This Java snippet illustrates keeping **controllers from returning raw entities**, having services query projections, and masking server-side. Services/authz interfaces are abstractions to implement rather than built-in Spring framework classes.

~~~java
// Assumption: dependencies are injected with tested implementations.
// Never place CustomerEntity, raw phones, or tokens into response DTOs.
record SupportCustomerView(
    String customerSafeRef,
    String displayPhone,
    String displayStatus
) {}

@Service
final class CustomerSupportViewService {
    private final SupportAuthorization authorization;
    private final CustomerProjectionRepository repository;
    private final ApprovedMaskingRules maskingRules;

    CustomerSupportViewService(
        SupportAuthorization authorization,
        CustomerProjectionRepository repository,
        ApprovedMaskingRules maskingRules
    ) {
        this.authorization = authorization;
        this.repository = repository;
        this.maskingRules = maskingRules;
    }

    SupportCustomerView view(
        AuthenticatedActor actor,
        String safeCustomerRef,
        String approvedCaseRef
    ) {
        authorization.requireCurrentAssignedCase(
            actor, safeCustomerRef, approvedCaseRef
        );

        // Scope repository query by tenant, record, and purpose.
        var projection = repository.readForAssignedSupportCase(
            actor.tenantRef(), safeCustomerRef, approvedCaseRef
        );

        // Transform server-side under verified category/role/purpose policy.
        // MaskingRules must fail safely if rules/categories are unverified.
        var displayPhone = maskingRules.maskSupportPhone(
            projection.phone(), actor.accessProfile()
        );

        return new SupportCustomerView(
            projection.customerSafeRef(),
            displayPhone,
            projection.statusCode()
        );
    }
}
~~~

**Never deploy this pattern to production without** action authorization, exception handling, log sanitization, schema classification, current policy/version checks, readback tests, and trace sanitization. `projection.phone()` is a trust-boundary-only source value that must never escape via alternate serialization or logs.

### 36.4. Phase 3 — Verification and coverage measurement

1. Test **authorized and unauthorized actors** at exact output boundaries.
2. Check error bodies, GraphQL aliases, files, logs, messaging, and AI tool requests.
3. Bind PEP build/version/routes to evidence snapshots.
4. Reconcile deployed controls against all required RMOs, not merely tested routes.
5. Calculate **V/R, D/R, P/R, F/R, U/R** separately from runtime M/T.
6. Test redaction quality with synthetic inputs and semantic edge cases.
7. Track source-to-copy historical residuals without claiming erasure.
8. Publish coverage gaps and owner remediation plans.

### 36.5. Phase 4 — Continuous assurance

1. Trigger reviews when fields/recipients/roles/AI providers/log schemas change.
2. Track **same-cohort RMO coverage** while onboarding new surfaces.
3. Monitor **critical unmasked routes**, drift, failed masks, and invalid reveals.
4. Measure remediation duration using actual boundary readback.
5. Audit restores/backfills/replays, CI artifacts, and vendor copies.
6. Balance data minimization with legitimate workflow utility.
7. Review and expire exceptions rather than retaining permanent unmasks.
8. Document incident lessons, metric contracts/versions, and test evidence.

## 37. Case study: support center masking UI while leaking via exports

### 37.1. Background

A delivery platform runs **Spring Boot, PostgreSQL, Redis, Kafka, OpenSearch, a cloud observability vendor, AI Support, and SaaS CRM**. Fields include customer name, phone, address, shipment status, payment reference, and ID-scan attachments. The Support UI uses `maskPhone()` to render only the last four digits. The product owner announces “masking complete”.

A review discovers:

- The REST API emits **raw phone** alongside `displayPhone`; the UI simply reads `displayPhone`.
- The GraphQL admin resolver skips tenant checks when returning raw phone numbers.
- Exception handlers send full request bodies to cloud APM.
- CSV exports for reporting users output unmasked phones and addresses.
- Kafka `ShipmentStatusChanged` carries the full **`CustomerEntity`** when consumers need only status.
- The AI Support tool forwards entire tickets and raw contacts to the model gateway.
- Rendered PDF invoices mask IDs while embedded attachments remain raw.
- CI test artifacts store screenshots containing real customer records.
- One legitimate carrier handoff truly needs raw phone within an approved task.
- Encrypted PostgreSQL backups retain raw values per approved DR schedules.

Clearly one cannot claim “every raw field is a violation” nor “UI masking means 100% coverage”. An **RMO inventory keyed by purpose/sink/actor** is needed.

### 37.2. Fixed architecture

~~~mermaid
flowchart TD
    SOURCE[(Verified source records)] --> TASK[Actor, tenant, case, action and purpose]
    TASK --> PDP[Classification-aware policy decision]
    PDP -->|Not needed| OMIT[Omit field at query/DTO]
    PDP -->|Mask required| MASK[Server-side mask/redact/token rule]
    PDP -->|Raw scoped authorized| CARRIER[Approved carrier/reveal boundary]
    PDP -->|No authority| DENY[Block before output]
    MASK --> API[Support-safe API DTO]
    MASK --> EXPORT[Approved export/report]
    MASK --> LOG[Safe logging events]
    MASK --> AI[Minimal tool projection]
    API --> TEST[Boundary, error and bypass tests]
    EXPORT --> TEST
    LOG --> TEST
    AI --> TEST
    TEST --> EVID[Versioned RMO evidence and runtime checks]
    EVID --> KPI[V/R, failure and UNKNOWN counts]
    CARRIER --> AUDIT[Purpose/recipient/reveal audit]
    KPI --> COPY[Historical copies/retention follow-up]
~~~

### 37.3. Sample RMO inventory

| RMO | Field/category | Output sink | Decision | Initial state |
| --- | --- | --- | --- | --- |
| R1 | Phone | Support JSON API | MASK | FAIL: raw alternate field |
| R2 | Phone | Support UI | MASK | PENDING: backend boundary untested |
| R3 | Phone/address | CSV reporting | OMIT/REDACT | FAIL |
| R4 | Contact | APM event | OMIT | FAIL |
| R5 | Contact | Shipment status event | OMIT | FAIL |
| R6 | PII notes | AI tool request | MINIMAL/REDACT | FAIL |
| R7 | ID evidence | PDF export | REDACT | FAIL hidden attachment |
| R8 | Screenshot | CI artifact | SYNTHETIC/REDACT | FAIL |
| R9 | Carrier phone | Authorized delivery processor | RAW_SCOPED | Excluded from R if valid grant |
| R10 | Backup plaintext within encryption boundary | DR-only | ENCRYPT/RESTRICT | Lifecycle control, do not force as masking RMO |

### 37.4. Metric reconciliation

Across 200 platform-wide RMOs in the period, **V=130, P=25, F=20, U=25**, giving **65%** effective coverage. With policies/configs across 170 RMOs, declared coverage is **85%** without yet proving real enforcement. Critical RMOs such as **CSV, AI, logs, and ID-PDFs** demand higher priority than optimizing thousands of already-safe UI screens.

Across 50,000 observed runtime opportunities: **43,000 masked, 4,000 blocked pre-disclosure, 2,000 failed, 1,000 unknown**; masked rate **86%**, protection rate **94%** assuming disjoint sets and disclosed sensor scope. Never extrapolate 94% protection to all production data.

### 37.5. Ordered remediation

1. **Contain** raw CSV exports, APM body logs, AI inputs, and sensitive PDF attachments.
2. Check **incident scope, credential exposures, and historical vendor copies**.
3. Switch the support API to a **safe DTO** without serializing raw fields.
4. Enforce **tenant/record/action authorization** in the GraphQL resolver.
5. Create **dedicated reporting projections** and explicit export controls.
6. Replace the shipment status event with a **status-only schema**.
7. Minimize **AI tool responses before model egress** and review provider routing.
8. Implement **true PDF redaction** and test extracted contents.
9. Move CI to **synthetic screenshots/fixtures** and audit existing artifacts.
10. Keep carrier raw handoffs aligned to approved purposes under time-bound access.
11. Test **positive/negative/error/export paths** and read back fixed outputs.
12. Record **V/P/F/U** per RMO alongside separate residual copy states.

### 37.6. Honest illustrative report

You may report: “Support JSON API, CSV reporting, and the status-event producer were updated to emit only necessary fields. Those paths carry passing integration tests on the current build; AI tools and PDF exports are undergoing acceptance checks; historical APM/vendor/CI copies require retention/disposition follow-up. Coverage across 200 inventoried RMOs is 65%, with 25% lacking sufficient evidence and 10% confirmed pre-remediation failures.” Never declare “all PII is masked or deleted” while UNKNOWNs remain.

## 38. Practice exercises and reference answers

### 38.1. Prompt

A learning platform manages student profiles, enrollments, invoices, support chats, authentication, Kafka events, BI, an AI tutor, test fixtures, SaaS tools, and DR backups. Actors include **students, first-line support, finance, data analysts, the AI tutor, test runners, carrier-like partners, and privileged support specialists**.

The company inventories **300 RMOs** for the period: **210 verified effective (V), 35 implemented pending (P), 25 failed (F), 30 unknown (U)**, with **260 declared policies (D)**. Runtime sensors observe **100,000 eligible event opportunities (T)**: **88,000 properly masked (M), 7,000 blocked pre-disclosure (B), 3,000 known failures, and 2,000 unknown**. A small cluster of high-risk RMOs covering identity scans remains untested even though the support UI shows green. Meanwhile, a student deletion request arrived while backups and vectors await review.

**Tasks:**

1. Define **RMO** and list minimal canonical key fields.
2. Identify actor/action/sink/purpose cases needing MASK, OMIT, DENY, and RAW_SCOPED.
3. Compute **effective coverage, declared coverage, pending share, failure share, and UNKNOWN share**.
4. Compute runtime masked event rate and protected event rate.
5. Distinguish V/R from M/T and explain why the two percentages differ.
6. Specify 10 RMOs spanning **UI, REST, CSV, PDF, logs, Kafka, BI, AI, CI, SaaS**.
7. Explain why CSS-based UI masking is insufficient.
8. Separate server authorization from masking transforms.
9. Design a support reveal grant scoped by expiry/tenant/case.
10. Design a backend DTO excluding raw `studentPhone` outside policy.
11. Explain why SQL bind params in logs constitute an independent sink.
12. Design a Kafka event carrying only course/enrollment status.
13. Design an AI tool response returning minimal authorized course fields.
14. Check signed PDFs/redacted images for embedded text layers.
15. Classify hashed student IDs and vector embeddings by linkability.
16. Draft policy YAML covering categories/recipients/auth and evidence.
17. Write SQL for V/R using **required RMOs LEFT JOIN current evidence**, retaining UNKNOWNs.
18. Write at least 20 synthetic negative/positive tests based on section 34.
19. Outline the incident response when a live token appears in CI artifacts.
20. Report separately across masked coverage, approved raw paths, historical copies, and deletion/hold follow-ups.

### 38.2. Reference answers

**Q1–2:** An RMO is a unique **category/source × sink/action × actor profile × purpose/recipient × policy version** where masking is mandated. Mask only when purpose genuinely requires a masked representation; OMIT unneeded fields whenever possible. `RAW_SCOPED` requires exact authorization and audit.

**Q3:** R=300, V=210, P=35, F=25, U=30, D=260. **V/R = 70%**; **D/R = 86.67%**; pending **11.67%**, failed **8.33%**, unknown **10%**. R=V+P+F+U. Never combine D with V because the sets are not mutually exclusive.

**Q4–5:** M/T = **88%**, (M+B)/T = **95%** assuming disjoint events and pre-disclosure blocks. Event traffic concentrates on popular routes, so 88% does not prove 70% of RMOs passed, or vice versa.

**Q6–11:** UI masking requires backend-safe DTOs and serialization checks. Reveals must be server-reauthorized per case/tenant/purpose/expiry. Logging must strip raw values at source rather than waiting for SIEM redaction.

**Q12–15:** Status-only events minimize PII; AI tools query under ACL/purpose without forwarding `CustomerEntity`; black PDF overlays leave underlying text intact; hashed IDs and embeddings can remain linkable.

**Q16–18:** Versioned policies, current deployed PEP evidence, safe RMO refs, and `LEFT JOIN` keep UNKNOWNs inside the denominator. Test error/alternate paths, tenants, exports, logs, role revocation, and provider fallbacks.

**Q19–20:** Live secrets in CI trigger containment/revocation/rotation and copy-lineage tracking. Report **V/P/F/U, approved raw paths, and historical backup/AI/vendor copies** as separate states; never treat masking as deletion.

## 39. Common misconceptions

| Misconception | Why it is wrong | What to do instead |
| --- | --- | --- |
| “Masking coverage is % of flagged sensitive columns.” | One field crosses many sinks/roles/actions | Use unique required masking obligations |
| “100% masked UI means data is safe.” | JSON/API/exports/logs may expose raw | Test serialized/source boundaries |
| “CSS hiding text is effective masking.” | Raw already reached client/DOM | Backend projections |
| “Sending raw and letting the browser mask works.” | Browser receives raw outside purpose | Transform before network egress |
| “One `maskPhone` helper suffices for all fields.” | Emails/IDs/health/secrets carry distinct needs | Category-specific rules |
| “Masking equals encryption.” | Key holders still read raw; display differs | Separate encryption and masking |
| “Masking equals anonymization.” | Partial values/tokens stay linkable | Run re-ID evaluations |
| “Hashed emails are always anonymous.” | Dictionaries/joins enable re-identification | Contextual classification |
| “Token vault mappings don't affect risk.” | Broad resolvers leak raw | Enforce IAM/auditing/retention |
| “Masking all but the last 4 chars is always safe.” | Risk depends on category/recipient | Data-specific quality |
| “Hiding names suffices for analytics groups.” | Rare attributes/small cells still identify | Aggregation/suppression reviews |
| “Masking solves retention/deletion.” | Raw historical copies persist | Separate lifecycle controls |
| “Encrypted backups count as masked.” | Encryption at rest ≠ output masking | Dedicated protection metrics |
| “A masked stored procedure means every API masks.” | Serializers/errors/exports bypass | Boundary-specific RMOs |
| “Declared policy means 100% effective.” | PEP may not be wired | Verify V/R |
| “Passing a unit test on a mask function completes work.” | Alternate fields/sinks/errors still leak | Integration and negative tests |
| “Only the happy path needs testing.” | 500 errors/traces/retries leak | Fault-path tests |
| “HTTP 403 is a masked output.” | That is access denial | Separate B from M |
| “One request masking 4 fields freely creates 4 RMOs.” | Keys/units must follow contract | Canonical RMO contracts |
| “10 retries equal 10 positive proofs.” | Inflates runtime numerator | Idempotent event dedup |
| “No RMOs means 100% coverage.” | R=0 means N/A; inventory may be broken | Check scope completeness |
| “200 tested RMOs mean the whole estate is safe.” | Uninventoried shadow SDKs/SaaS exist | Discovery and egress coverage |
| “UNKNOWN means zero risk.” | Missing visibility | Review/restrict by risk |
| “Drop UNKNOWN from denominator.” | Artificially inflates coverage | Keep U inside R |
| “Low masking coverage is always bad.” | Expanding scope increases R | Track stable cohorts and gaps |
| “Higher coverage means good data minimization.” | May mask excess fields instead of omitting | Report omissions separately |
| “Runtime masked event rate equals policy path pass rate.” | Volume skews distributions | Compare V/R vs M/T separately |
| “Admins are exempt from all masking.” | Authz must stay purpose/task-scoped | Review raw exceptions |
| “UI reveal grants stay valid after role changes.” | Entitlements/assignments revoke | Reauthorize every reveal |
| “Approved reveals are masking failures.” | They are authorized raw flows | Track separate reveal metrics |
| “`RAW_SCOPED` grants unlimited access.” | Scope/time/recipient stay narrow | Enforce time-bound grants |
| “Few characters exposed means unattackable.” | Cross-field/side-information joins | Run re-identification tests |
| “PII-free AI replies are enough.” | Prompts/tool inputs leaked raw | Inspect upstream model egress |
| “Embeddings are floats, therefore non-sensitive.” | Source linkage/inference remains | Derived classifications |
| “No model training means no storage.” | Retention/telemetry terms differ | Verify exact provider features |
| “TLS webhooks mean masked payloads.” | TLS protects transit only | Apply source field projections |
| “Kafka DLQs are error logs, no mask needed.” | Payloads can hold full entities | Producer/DLQ retention & redaction |
| “Redacting after SIEM collector suffices.” | Raw reached collector | Enforce source logging controls |
| “Metric tags never hold sensitive data.” | Emails/devices/URLs stay linkable | Enforce label allowlists |
| “Black PDF overlays conceal everything.” | Text layers/metadata survive | Verify true redaction |
| “CSV exports are fine because UI shows the same records.” | Export action/recipient differ | Dedicated export contracts |
| “Static masking on a laptop carries zero risk.” | Raw production copied first | Synthetic-first/source masking |
| “Filename ‘sample’ implies fake data.” | May contain real records | Verify provenance and content |
| “Encrypted ZIP unscannable means clean.” | Inspection blocked | Mark UNKNOWN/restrict |
| “One test run last year suffices.” | Builds/schemas/policies drift | Maintain fresh effective evidence |
| “High % proves zero leaks.” | Severe tail gaps remain | Track open critical cases |
| “99% risk-weighted means zero incidents.” | One leaked secret stays critical | Dedicated severity reporting |
| “Masking an exposed token in a ticket resolves it.” | Credential remains live | Revoke/rotate/handle incident |
| “Legal holds grant broad viewing rights.” | Holds preserve scoped records only | Restricted preservation |
| “Deleting current file deletes all copies.” | Backups/vendors/downloads persist | Per-copy disposition |
| “Masking cannot be tested without real PII.” | Synthetic fixtures cover extensive tests | Approved safe test data |
| “Disabling exports is enough to raise masking.” | Users invent shadow workarounds | Provide purpose-aware options |
| “Clean UI screenshots prove every path is safe.” | Visuals cover only one surface | Test structured outputs and egress |
| “65% coverage fulfills compliance automatically.” | Coverage is a scoped engineering KPI | Legal/Privacy assess separately |

### 39.1. Self-check questions

If a support UI masks phone numbers while the JSON response returns raw phone numbers, can it count as **mask verified**? **No.** If policy bars browsers from receiving raw values, the RMO at the **JSON response boundary** failed. Can an export denied prior to file creation count as masked? **No**—that is **protected-by-denial**, tracked in a separate metric. Is a raw carrier handoff aligned to a legitimate business task automatically a failure? **Not by default**: check purpose, role, recipient, grant, and whether policy genuinely imposes a masking obligation at that exact boundary.

## 40. Checklist and summary

### 40.1. Checklist for verifiable masking coverage

- [ ] Defined metric owner, scope version, time window, and data catalog version.
- [ ] Verified categories/labels; never trust client-supplied `PUBLIC`.
- [ ] Enumerated **required RMOs** by source/field/category × action/sink × access profile/purpose/recipient.
- [ ] Canonical RMO keys include dedup and source/policy versions.
- [ ] Distinguished source assets from **copy instances** to preserve lineage.
- [ ] R captures all active in-scope obligations, including undeployed/untested ones.
- [ ] Never dropped RMOs simply because scanners/connectors lacked permissions.
- [ ] Disjoint states **V/P/F/U** sum exactly to R.
- [ ] Effective coverage defines **V/R** backed by fresh verified evidence.
- [ ] Declared coverage **D/R** never masquerades as effective.
- [ ] R=0 renders **N/A**, never 100%.
- [ ] Runtime masked rate **M/T** stays distinct from V/R.
- [ ] Blocked-pre-disclosure B stays excluded from M.
- [ ] If tracking `(M+B)/T`, named **protected** and verified disjoint.
- [ ] Instrumentation/observed traffic coverage displayed alongside M/T.
- [ ] UNKNOWN, stale, and unsupported states flagged explicitly rather than marked pass.
- [ ] Inventory covers UI, REST/GraphQL/gRPC, WebSockets/SSE, and error bodies.
- [ ] Inventory covers CSV/PDF/Excel, emails/notifications, and scheduled exports.
- [ ] Inventory covers Kafka headers/keys, retries, DLQs, CDC, and stream processors.
- [ ] Inventory covers logs/APM/traces, raw collector ingress, and metric labels.
- [ ] Inventory covers BI/analytics, search/indexes, caches, CDNs/browsers/mobile.
- [ ] Inventory covers AI prompts/tools/RAG/vectors/provider routes/traces.
- [ ] Inventory covers CI/test fixtures, developer copies, and SaaS/third parties.
- [ ] Backups/DR maintain lifecycle controls and restore-time masking/ACL checks.
- [ ] **OMIT** prioritized whenever fields do not serve the business task.
- [ ] Masking/redaction enforced at **source/serializer/egress boundaries** where required.
- [ ] Unauthorized actors receive **DENY** prior to transformation/output.
- [ ] Authorized raw processing enforces valid task/recipient/expiry/case scope.
- [ ] Reveals ignore client flags; server reauthorizes every attempt.
- [ ] Role/tenant/record/purpose checks remain independent of masking.
- [ ] UI leaks eliminated across hydration, DOM attributes, tooltips, and offline caches.
- [ ] GraphQL aliases/fragments and nested payloads cannot bypass controls.
- [ ] API error/validation/streaming responses enforce equal or tighter policy.
- [ ] CSV/Excel exports leave no hidden raw columns/sheets/formulas.
- [ ] PDF redaction eliminates raw text layers, metadata, and attachments.
- [ ] Logs contain zero request bodies, SQL binds, live tokens, or full signed URLs.
- [ ] Tokenization vaults/mappings enforce IAM, scoped resolvers, and auditing.
- [ ] Masking quality checks suffixes, formats, linkability, and re-identification.
- [ ] Synthetic fixtures cover Unicode, encoded strings, nesting, PDFs, and AI/tool samples.
- [ ] Verification records **policy, source schema, PEP build, sink, actor profile, and tests**.
- [ ] Positive/negative, error-path, retry/failover tests implemented.
- [ ] Never mark VERIFIED from a unit test or self-declared flag alone.
- [ ] Stale evidence automatically flips to PENDING/UNKNOWN on policy/build updates.
- [ ] Dashboards slice by category, sink, severity, V/P/F/U, and owners.
- [ ] High-risk failures surface independently of weighted averages.
- [ ] Risk-weighted metrics publish weights/versions alongside unweighted V/R.
- [ ] Unregistered SDK/SaaS/AI paths trigger discovery and RMO reviews.
- [ ] Data minimization and business utility carry dedicated KPIs.
- [ ] Raw matching values are never logged as evidence.
- [ ] Scanner/monitoring/audit stores enforce least privilege, retention, and safe refs.
- [ ] Runbooks handle containment, source fixes, testing, and copy follow-ups on failures.
- [ ] Exposed credentials trigger revocation/rotation assessments beyond ticket masking.
- [ ] Legacy logs, vendor exports, backups, and model traces hold separate lifecycle tasks.
- [ ] Legal holds/DSARs and disposition remain separate from masking.
- [ ] Reports never claim “all data safe” while UNKNOWN/untested paths exist.
- [ ] Reference suite of 90 test cases paired with reproducible synthetic fixtures.
- [ ] Real production rollouts verified continuously with time-stamped evidence updates.

### 40.2. Summary

**Masking coverage** answers: across all **data paths obligated to mask** by classification, purpose, actor, action, and recipient, how many are **verified to actually mask properly at the boundary requiring protection**. Under this lesson's model, **Effective Masking Coverage = V/R**, where **R comprises all masking-required RMOs** and **V comprises RMOs backed by current effective evidence**. Declared config (**D/R**) and runtime masked event rates (**M/T**) are complementary indicators that **must never replace each other**.

A UI rendering asterisks may look clean in presentation while leaking raw values in **HTTP JSON, PDF text layers, CSVs, error logs, Kafka headers, AI tool calls, or external copies**. Masking is adequate only when matching **source category, purpose/role/recipient, appropriate transformation, and real boundary tests**. Whenever a field is unneeded, **omitting it before transmission** usually beats sending a masked field needlessly.

Alongside coverage, monitor **sensitive-data discovery, unmonitored paths, masking quality/re-identification, authz/reveal controls, high-risk failures, retention/deletion of copies, and legitimate business utility**. Report **VERIFIED, PENDING, FAILED, UNKNOWN**, and residual copies strictly within evidence scope—never turning a flattering percentage into a promise of absolute protection.

**Remember:** **Do not count “having a mask function” or “asterisks on screen” as protection evidence.** Instead, **enumerate all masking obligations, enforce at exact source/output boundaries, test errors and bypasses, keep UNKNOWN inside the denominator, separate masking from denial/reveal/deletion**, and declare compliance only within the **scope verified through testing and real observation**.

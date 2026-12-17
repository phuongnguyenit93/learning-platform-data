# Pseudonymous Identity

> **Chapter:** Privacy by design  
> **Lesson:** Pseudonymous identity  
> **Context:** Security Design — Secure Design Principles. Combines privacy protection with least privilege, secure defaults, defense in depth, trust boundary separation, and fail-safe error handling.

## Learning Objectives

After this lesson, learners can:

1. Explain pseudonymous identity and pseudonymization, distinguishing them from anonymization, hashing, encryption, and tokenization.
2. Identify data linkage, identity inference, and re-identification risks even when names or emails are absent from records.
3. Scope pseudonyms by purpose, tenant, recipient, and required linkage duration.
4. Design flows to generate, use, and govern pseudonyms across trust boundaries.
5. Compare random tokens backed by a mapping vault against keyed HMAC pseudonyms.
6. Design mapping vault access controls, key management, versioning, retention, deletion, and controlled re-identification.
7. Build event schemas, test cases, and error-handling paths that never leak raw identifiers.
8. Review a multi-tenant SaaS architecture against privacy by design principles.

## 1. What Is Pseudonymous Identity?

**Pseudonymous identity** represents a person or subject using a **substitute identifier** instead of placing real names, emails, phone numbers, or real account IDs directly into every processing system.

**Pseudonymization** is processing personal data so it cannot be attributed to a specific individual without **additional information**, provided that additional information is kept separately and protected by technical and organizational measures. Additional information may be a mapping table, cryptographic key, or another linkable dataset.

Example for a training platform tracking progress:

| In the Identity Service | In the Analytics System |
|---|---|
| `user_id = U42` | `learner_pseudonym = psn_x8K...` |
| `email = learner@example.test` | `course_id = C17` |
| learner name | `lesson_id = L03` |
| `tenant_id = T9` | `completed = true` |
| authentication details | `occurred_at = study timestamp` |

Analytics does not need email addresses to calculate completion rates, yet can still correlate events sharing a pseudonym within an authorized scope.

**Key Point:** a pseudonym does not equal fully anonymous data. Anyone holding the mapping table can identify the real person. Even without the mapping table, timestamps, locations, rare courses, or public records may still enable inference.

### 1.1. Why Is It a Form of Identity?

A single person can be represented by multiple identifiers:

- Real identity inside the authentication system.
- Progress-tracking pseudonym within tenant T9.
- Separate identifier for a UX experiment.
- Another identifier for an approved data-receiving partner.
- Session-scoped identifier for short-term incident diagnostics.

These identifiers may relate to the same individual, yet **should not necessarily be linkable everywhere**. Good design defines when linking is permitted and who is authorized to perform it.

## 2. Distinguishing Pseudonymization from Related Techniques

| Concept | How It Works | Linkability or Identifiability | Notes |
|---|---|---|---|
| **Pseudonymization** | Uses substitute codes and isolates additional info separately. | Re-identifiable using additional info or inference. | Reduces risk; does not automatically make data anonymous. |
| **Anonymization** | Transforms data so individuals are no longer reasonably identifiable in context. | Goal is non-identifiability by reasonably likely means. | Must evaluate auxiliary data, small groups, and release method. |
| **Plain hash** | Digests input with SHA-256 or similar. | Easily matched if inputs are guessable. | `Hash(email)` does not protect against dictionary lookup. |
| **Keyed HMAC** | Computes digest using a MAC function and secret key. | Recomputable with key and input; links within same scope. | Requires key, scope, and version governance. |
| **Random token** | Generates random ID and stores mapping table. | Reversible via mapping lookup. | Protect vault, enforce uniqueness, and control reverse lookups. |
| **Encryption** | Encrypts data using an appropriate key. | Decryptable with key; deterministic modes still leak linkage. | Protects confidentiality; does not replace scope policies. |
| **Aggregation** | Retains only counts, rates, or distributions. | Can reduce identification risk when properly designed. | Small cohorts and cross-filtering can still disclose individuals. |

A long, unreadable string does not prove data is anonymous. Specifically, emails, phone numbers, or employee IDs belong to guessable domains. Anyone possessing a candidate list can compute hashes and match them.

### 2.1. How Do Salted Hashes and HMAC Differ?

A public salt makes identical inputs yield different hashes across different salts, yet **does not stop dictionary attacks** when inputs have low entropy and the salt is known. Keyed HMAC with a secret key prevents external adversaries from computing codes offline, provided the key stays secret.

HMAC alone does not prevent behavioral linkage within the same scope. If the key leaks or callers can compute codes for arbitrary subjects, they can build a candidate lookup table.

### 2.2. Pseudonymous Data Can Still Be Personal Data

Under data protection frameworks such as GDPR, pseudonymized data generally remains personal data if subjects remain identifiable. Exact legal obligations depend on applicable laws and processing context. Never assume dropping an email column exempts a system from privacy requirements.

## 3. Role in Privacy by Design

**Privacy by design** embeds privacy requirements from initial purpose definition and architecture design. Pseudonymous identity supports use cases requiring event correlation per subject where downstream components do not need real identities.

Objectives:

1. **Reduce exposure:** analytics services need not hold emails, names, or credentials.
2. **Limit linkability:** an ID used for purpose A cannot by default join with purpose B's ID.
3. **Shrink blast radius:** compromising analytics does not immediately yield the mapping vault.
4. **Preserve valid functionality:** still analyze study paths, repeat interactions, or session outcomes.
5. **Govern re-identification:** only authorized roles can resolve mappings with valid justification.
6. **Support data lifecycle:** locate, retain, aggregate, or delete records per policy.

Yet pseudonymization **does not justify over-collection**. If the goal is simply weekly course completion percentages, aggregated counts may suffice. Use persistent pseudonyms only when event linkage per individual is truly needed.

### 3.1. First Question: Do You Need Per-Person Data?

- If only completion counts are needed: use aggregated metrics.
- If multi-session learning sequences must be analyzed: a purpose-scoped persistent code may be needed.
- If displaying data to the user themselves: the core app accesses verified identity, while analytics need not.
- If exporting to partners: reassess whether the partner needs individual records or aggregate summaries.

Data never collected cannot leak from that system.

## 4. Threat Model for Pseudonymous Identities

Threat modeling goes beyond identifier strength to examine **who can read data, join privileges, and auxiliary sources**.

| Threat | Scenario | Design Mitigation |
|---|---|---|
| Mapping vault leak | Analytics account reads the `user_id ↔ pseudonym` table. | Separate privileges, isolate storage, audit, and restrict queries. |
| Hash dictionary attack | Adversary computes SHA-256 over an email list and matches rows. | Keyed HMAC with secret key or random tokens. |
| Cross-tenant linkage | Same global pseudonym appears across two organizations. | Scope codes by tenant/purpose; enforce scope authorization. |
| Cross-purpose linkage | Marketing and learning share one persistent ID. | Isolate namespaces and keys by purpose. |
| Rare-attribute re-identification | One learner takes a rare course at a known public time. | Coarsen granularity, aggregate, enforce small-group and export controls. |
| Key compromise | HMAC key exposed in repo, logs, or over-privileged roles. | Proper KMS/HSM, least privilege, rotation, alerting. |
| Log leakage | Error event logs both `raw_user_id` and `pseudonym`. | Schema allowlists, redaction, telemetry access control. |
| Reverse lookup oracle | API lets callers query identities behind thousands of codes. | Approvals, purpose limits, quotas, auditing. |
| Mapping tampering | Write-privileged user reassigns mapping to another subject. | Transactions, integrity checks, versioning, auditing. |
| Inability to delete data | Mapping deleted before locating downstream events. | Data lineage and ordered lifecycle workflows. |

### 4.1. Three Ways an Individual Gets Identified

**Direct lookup:** possessing the mapping table or reverse-lookup access.

**Dictionary matching:** knowing the source ID space and brute-forcing codes; especially dangerous with unkeyed hashes.

**Inference/linkage:** combining auxiliary data like meeting calendars, rare activities, timestamps, locations, and behaviors to deduce identity.

Even when a vault is locked down, the second and third paths still require evaluation.

## 5. Design Pseudonym Scope Before Picking an Algorithm

A single system-wide persistent identifier is convenient yet turns into a **global tracking key**.

| Scope | Where Is It Stable? | Suitable Use Cases |
|---|---|---|
| Per-event | Single event. | No cross-event correlation needed. |
| Per-session | Single session. | Short-term interaction analysis. |
| Per-purpose | Single processing purpose. | Tracking learning journeys in analytics. |
| Per-tenant + purpose | One person, one tenant, one purpose. | Multi-tenant SaaS isolation. |
| Per-recipient | One data-receiving partner. | Reduce cross-partner correlation. |
| Per-epoch | Fixed period/month/year. | Limit long-term historical linkage. |

Example for user U42:

~~~text
T9 + learning-analytics:    psn_A7...
T9 + ux-experiment:        psn_H2...
T12 + learning-analytics:  psn_M5...
partner-research-01:       psn_Z9...
~~~

Different codes do not signify four people; they represent **four linkage boundaries**.

### 5.1. Scope Decisions

Before coding, answer:

1. Which events must be correlated to the same individual?
2. Within a tenant or across tenants?
3. Should data be linkable across two purposes? Who approves?
4. How long is correlation needed?
5. When the purpose ends, what happens to pseudonyms and linked records?
6. If a user requests deletion, how does the system locate all related codes?

## 6. Reference Architecture

~~~mermaid
flowchart LR
    U["User"] --> ID["Identity service"]
    ID --> APP["Business application"]
    APP --> PS["Pseudonymization service"]
    PS --> VAULT[("Mapping vault / KMS")]
    PS --> APP
    APP --> EVT["Event with pseudonym"]
    EVT --> Q["Collector / queue"]
    Q --> ANA[("Analytics store")]
    ANA --> REP["Authorized reports"]
    GOV["Privacy operations"] -->|"Verified request"| PS
    PS --> AUD[("Sensitive access audit")]
~~~

### 6.1. Reading the Flow

1. The identity service authenticates the user and provides a trusted subject.
2. The application calls the pseudonymization service with the purpose and tenant permitted for its workload.
3. The pseudonymization service retrieves or generates a code using protected mappings/keys.
4. Analytics events carry only the pseudonym and attributes strictly needed for the purpose.
5. Analytics queries metrics without arbitrary access to mappings.
6. External reports are aggregated, tenant-scoped, and assessed for inference risk.
7. Only approved workflows execute reverse lookups in legitimate cases.

### 6.2. Key Trust Boundaries

| Boundary | Risk | Control |
|---|---|---|
| Client → API | Client spoofs `user_id`/`tenant_id`. | Authenticate; never trust self-asserted subjects. |
| App → pseudonymization service | Service requests unauthorized purpose. | Workload identity and purpose/tenant authorization. |
| Service → mapping vault/KMS | Mapping or key leak. | Least privilege, role separation, audit, key protection. |
| Producer → analytics | Event includes email or rare attributes. | Schema allowlists, filtering, granularity checks. |
| Analytics → export | Filtering small groups to infer identity. | Access control, aggregation, query/export limits. |
| Privacy operations → reverse lookup | Unjustified re-identification. | Request verification, approvals, quotas, auditing. |

Never expose a public endpoint allowing arbitrary clients to submit a pseudonym and fetch the subject's email.

## 7. Approach 1: Random Tokens with a Mapping Vault

A service generates random tokens using a cryptographic random number generator and stores scoped mappings:

~~~text
Scope: tenant=T9, purpose=learning-analytics
Internal subject: U42
Random pseudonym: psn_qx8m2F...

Mapping vault:
(T9, learning-analytics, U42) -> psn_qx8m2F...
~~~

**Strengths:** tokens are not derived mathematically from email/user_id; individual mappings can be rotated or revoked cleanly.

**Trade-offs:** requires vault storage, durability, concurrency handling, and reverse-lookup controls. Compromising the mapping vault severely undermines separation.

### 7.1. Details Not to Overlook

- Generate tokens with sufficient entropy via a CSPRNG.
- Enforce unique constraints on `(scope, subject)` and on `pseudonym` where appropriate.
- Handle concurrent creation requests safely using transactions/upserts.
- Protect vault backups, replicas, and caches as sensitive assets.
- Never use a pseudonym as a **bearer credential**; knowing a code never grants record access.
- Manage `revoked`/`expired` states by policy; never assume deleting the mapping wipes downstream data.

## 8. Approach 2: Scope-Bound Keyed HMAC

Deterministic pseudonyms can be computed from canonical subject ID, tenant, purpose, and a secret key:

~~~text
pseudonym = Encode(
    HMAC-SHA256(
        key_for_purpose,
        Canonical(tenant_id, purpose_id, subject_id)
    )
)
~~~

Identical scope, subject, and key produce the same code; changing any input yields a different code.

**Strengths:** apps holding a trusted subject ID can derive consistent codes forward without vault lookups. **Trade-offs:** keys must be protected and generation privileges restricted; reverse lookups require a separate index.

### 8.1. Why Not Use `SHA-256(email)`?

Emails can be scraped from directories or staff lists. Anyone holding a `hash(email)` dataset can hash candidate lists and match records. A static public salt does not fully prevent this attack.

Keyed HMAC prevents offline calculation by adversaries lacking the key, though it does not eliminate metadata linkage, key leakage, or abuse of generation endpoints.

### 8.2. Scope and Separation Strength

Including `tenant_id` in HMAC input differentiates outputs across tenants. Yet if one shared key serves every tenant, leaking that key exposes all tenants. Isolating keys by purpose or tenant limits blast radius where warranted, weighed against operational and key-management overhead.

## 9. Python Example: Generating HMAC Pseudonyms

This illustrates the core mechanism; production implementations must authenticate callers, protect keys, and audit usage.

~~~python
import base64
import hashlib
import hmac
import json

def make_pseudonym(
    *,
    subject_id: str,
    tenant_id: str,
    purpose_id: str,
    key_version: str,
    secret_key: bytes,
) -> str:
    if not subject_id or not tenant_id or not purpose_id:
        raise ValueError("Missing subject or scope")
    if len(secret_key) < 32:
        raise ValueError("Use a high-entropy HMAC key")

    payload = json.dumps(
        {
            "domain": "learning-platform.pseudonym.v1",
            "tenant_id": tenant_id,
            "purpose_id": purpose_id,
            "subject_id": subject_id,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    digest = hmac.new(
        secret_key,
        payload,
        hashlib.sha256,
    ).digest()
    encoded = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return f"psn_{key_version}_{encoded}"

# Illustrative call only; retrieve real keys from a protected key service.
# key = restricted_key_service.get_key("learning-analytics")
# pseudonym = make_pseudonym(
#     subject_id="U42",
#     tenant_id="T9",
#     purpose_id="learning-analytics",
#     key_version="v1",
#     secret_key=key,
# )
~~~

### 9.1. What This Code Achieves

- Produces canonicalized input avoiding string-concatenation ambiguities.
- Enforces domain separation and scope within HMAC input.
- Excludes email or real name from the output pseudonym.
- Embeds key version to support controlled migrations.

### 9.2. What This Code Does Not Do

- Does not authenticate callers, subjects, or tenants.
- Does not replace KMS/HSM, key access policies, and auditing.
- Does not guarantee other analytics attributes cannot re-identify users.
- Cannot mathematically invert HMAC back to the subject; reverse lookups require an index/mapping or authorized candidate set.
- Does not solve lifecycle, rotation, or deletion rights.

Keys reside in process memory in this snippet. Real architectures should delegate cryptographic operations to a protected key service where viable so raw secret material is not distributed across processes.

## 10. Comparing and Selecting an Approach

| Criterion | Random Token + Vault | Keyed HMAC |
|---|---|---|
| Stable code per subject/scope | Yes, while mapping is retained. | Yes, for identical scope and key. |
| No public mathematical link to user ID | Yes, with proper random tokens. | Yes, while the key stays secret. |
| Reverse lookup to subject | Via authorized mapping query. | Requires index or auxiliary source. |
| Rotating a single mapping | Relatively straightforward. | May require versioning or separate state. |
| High-throughput generation | Depends on vault/cache. | Depends on HMAC execution and key access. |
| Primary risk | Vault leak/loss, corrupted mappings. | Key leak, overly broad shared scopes. |
| During rotation | Can preserve tokens unless policy requires change. | Codes change; requires historical handling. |

Never choose a method merely because it sounds "most secure." Evaluate linkage requirements, rotation, storage, deletion, recovery, and authorization concretely.

## 11. Securing the Pseudonym Generation API

An unsafe design:

~~~http
POST /pseudonymize
Content-Type: application/json

{"user_id":"U42","tenant_id":"T12","purpose":"anything"}
~~~

If an endpoint trusts client-supplied fields, callers can generate codes for other users or scopes, creating a linkage oracle.

A sounder design:

1. Authenticate session or workload identity.
2. Derive subject from verified session or authorized administrative request.
3. Bind tenant to verified subject and business resource.
4. Restrict purpose to those approved for the calling workload.
5. Return only the pseudonym and required version/scope metadata.
6. Audit anomalous requests, denials, and sensitive operations.
7. Never ship HMAC keys to browsers or untrusted client SDKs.

### 11.1. Suggested Data Contract

~~~json
{
  "request_context": {
    "authenticated_workload": "learning-api",
    "verified_subject": "U42",
    "verified_tenant": "T9"
  },
  "purpose_id": "learning-analytics",
  "result": {
    "pseudonym": "psn_v1_X5z...",
    "key_version": "v1"
  }
}
~~~

This synthetic payload illustrates internal context; clients must never supply `verified_*` fields themselves.

## 12. Event Schemas That Avoid Re-Injecting Identity

Example event:

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-92d3a",
  "event_type": "lesson.completed",
  "occurred_at": "2026-11-07T10:24:30Z",
  "tenant_scope": "T9",
  "purpose": "learning-analytics",
  "learner_pseudonym": "psn_v1_X5z...",
  "course_id": "C17",
  "lesson_id": "L03",
  "result": "completed",
  "source": "learning-api"
}
~~~

In real systems, tenant names or course IDs can themselves aid identification. Evaluate granularity and query permissions accordingly.

| Field to Review | Risk | Decision |
|---|---|---|
| `email`, `phone`, `full_name` | Direct identification. | Omit unless strictly needed. |
| `raw_user_id` | Global join key. | Keep strictly in identity/mapping domains. |
| `IP`, `device_id` | Device tracking and event correlation. | Collect only with purpose; bound retention. |
| Precise timestamp | Correlation with external events. | Coarsen resolution if purpose allows. |
| Rare course, small group | Easy participant inference. | Aggregate or restrict exports. |
| URL/query string | May leak tokens or emails. | Use route templates; strip sensitive parameters. |
| Free-text comments | Users may type personal details. | Govern separately; do not push blindly to analytics. |

A **schema allowlist** beats emitting everything and filtering on dashboards. Excluded fields must also stay out of error logs, dead-letter queues, and broadly accessible debug traces.

## 13. Linkability and Identity Inference Risks

Even without a mapping table, records can form near-unique combinations:

~~~text
learner_pseudonym = psn_...
department = 3-person team
course = specialized seminar
timestamp = publicly scheduled training slot
~~~

A colleague can deduce which single team member attended that session.

Risk categories:

- **Singling out:** isolating a unique record even without a name.
- **Linkability:** connecting records belonging to the same subject.
- **Inference:** deducing identity or sensitive traits from auxiliary data.
- **Membership disclosure:** learning whether a person belongs to a dataset.
- **Attribute disclosure:** small cohorts revealing traits of members.

### 13.1. Additional Safeguards

- Minimize fields and precision.
- Aggregate into sufficiently large cohorts per risk policy.
- Restrict filters that isolate tiny cohorts or enable differencing across two reports.
- Limit row-level exports and ad-hoc querying.
- Account for public datasets recipients could join against.
- Evaluate statistical protections where appropriate; differential privacy is a distinct mechanism with assumptions and privacy budgets requiring careful design rather than emerging automatically from pseudonyms.

## 14. The Mapping Vault Is a High-Value Asset

When using random tokens or reverse-lookup indexes, the mapping vault is the most sensitive component.

### 14.1. Record Model

~~~text
tenant_id:       T9
purpose_id:      learning-analytics
subject_id:      U42
pseudonym:       psn_qx8m2F...
created_at:      2026-11-07T10:00:00Z
status:          active
expires_at:      per policy
~~~

### 14.2. Essential Measures to Evaluate

- Separate analytics privileges from mapping privileges.
- Scope service accounts to generate/resolve codes strictly within allowed scopes.
- Encrypt at rest, authenticate callers, and protect transport.
- Govern vault keys, backups, and replicas under strict policy.
- Enforce unique constraints and integrity checks to prevent mis-mappings.
- Audit all reverse lookups, exports, and mapping mutations.
- Throttle bulk queries using quotas and alerts.
- Enforce retention, deletion, and controlled backup handling.

### 14.3. Never Collapse All Permissions into One Role

Separate capabilities:

- **Generate/resolve:** obtain pseudonym for an authenticated subject.
- **Lookup by subject:** find a subject's codes for lifecycle handling.
- **Reverse lookup:** resolve subject from pseudonym strictly for authorized purposes.
- **Bulk export:** export many mappings—extremely high risk.
- **Revoke/delete/rotate:** mutate states affecting both history and live operations.

Grant each capability strictly as needed; residing in the same store never justifies granting all permissions together.

## 15. Separating Purpose and Tenant to Curb Tracking

If the same pseudonym appears across ads, learning analytics, and support, recipients can assemble broad profiles outside approved purposes.

A scoped structure:

~~~text
Pseudonym scope = (
    tenant,
    processing_purpose,
    recipient_if_needed,
    period_if_needed
)
~~~

Include only dimensions actually required. Specify which services are authorized to translate between scopes.

**Note:** adding `tenant` to HMAC inputs yields distinct codes yet does not replace tenant isolation in DB queries. Analytics endpoints must still verify caller authorization per tenant.

### 15.1. When Is Cross-Tenant Linkage Needed?

Legitimate cases may require cross-tenant views, such as a user reviewing their own history across two organizations. That requires explicit authorization, purpose, and scope-translation controls. Never let analysts freely correlate pseudonyms across tenants by default.

## 16. Key Management and Version Rotation

Systems using keyed HMAC must define the full key lifecycle:

1. Provision high-entropy secret keys from trusted sources.
2. Restrict which workloads can access keys or invoke HMAC operations.
3. Never commit keys to repos, plaintext configs, or logs.
4. Track key versions and retention policies.
5. Maintain rotation and suspected-compromise response procedures.
6. Monitor key usage and admin actions without logging secret material.
7. Test migrations and recovery.

### 16.1. How Rotation Affects Pseudonyms

~~~mermaid
flowchart LR
    V1["Key v1 + scope"] --> P1["pseudonym v1"]
    V2["Key v2 + scope"] --> P2["pseudonym v2"]
    P1 --> D1[("Legacy analytics")]
    P2 --> D2[("New analytics")]
    D1 --> M{"Need historical linkage?"}
    D2 --> M
    M -->|Yes, approved| B["Controlled bridge mapping"]
    M -->|No| X["Separate periods per policy"]
~~~

Rotating keys changes pseudonyms for the same person. Systems must decide:

- Must pre- and post-rotation reports be joined?
- Who is authorized to build a `v1 ↔ v2` bridge table?
- Does legacy data remain untouched or migrate?
- How is double-counting prevented while both versions coexist?
- Once key v1 is retired, how are historical deletion or investigation requests handled?

Prepending a version prefix does not solve these questions on its own.

## 17. Controlled Re-Identification

Some workflows legitimately require knowing who is behind a code: handling valid data subject requests, rectifying records, justified investigations, or account support. This is a **privileged capability**, never a default analytics feature.

Recommended flow:

1. Verify requester identity and business/legal basis.
2. Specify purpose, pseudonym, tenant, and minimum scope.
3. Enforce authorization; require independent approval where warranted.
4. Return strictly required attributes.
5. Audit real actor, purpose, target, ticket, and outcome.
6. Restrict caching/copying of resolved identities inside support tools and broad dashboards.
7. Conduct post-use reviews as required.

If an analyst can submit 100,000 pseudonyms to retrieve emails without approval, identity separation has failed in that domain. Even a boolean-only API can act as a membership oracle.

## 18. Deletion Rights, Retention, and Data Lifecycle

Never delete the mapping and assume remaining records are anonymous. Auxiliary attributes may remain re-identifiable and downstream systems may still hold copies.

### 18.1. Handling Valid Deletion Requests

1. Verify valid subject or authorized representative.
2. Locate internal ID and active purpose/tenant scopes.
3. Query corresponding pseudonyms via authorized mappings or indexes.
4. Identify affected downstream datasets, caches, queues, exports, and backups.
5. Determine what must be deleted, retained, or handled under valid exceptions/obligations.
6. Execute deletions or transformations per policy, reconcile, and record status.
7. Update or delete mappings only while preserving ability to fulfill remaining obligations.
8. Communicate results appropriately, noting any valid uncompleted items.

Architecture needs data inventory and lineage from the start. Non-reversible hashes/HMACs without a way to locate related events complicate lifecycle compliance.

### 18.2. Purpose-Bound Retention

- Analytics data carries retention matched to its purpose.
- Mappings are retained as long as needed for linkage and rights fulfillment, not indefinitely without reason.
- Security audits maintain separate policies and access controls.
- Backups and snapshots do not purge automatically upon live deletion; establish appropriate procedures.
- Partner-shared data must remain governed by agreed lifecycle controls.

## 19. Failing Securely When Pseudonym Services Fail

A critical flaw is falling back from pseudonyms to `raw_user_id` or `email` when KMS or the mapping vault fails.

| Failure | Safer Behavior | Never Do |
|---|---|---|
| HMAC/KMS timeout | Buffer/queue events per policy or drop non-essential analytics; alert. | Substitute email or raw user ID. |
| Vault unavailable | Idempotent retries, controlled backpressure. | Generate inconsistent mappings per request. |
| Unauthorized purpose | Deny and audit appropriately. | Fall back to a default shared purpose. |
| Tenant mismatch | Deny without disclosing cross-tenant info. | Trust client-supplied tenant. |
| Event has forbidden field | Block/quarantine with scoped access and error metrics. | Dump full payload into general debug logs. |
| Unknown key version | Halt affected pipeline, alert, and investigate. | Brute-force keys or equate versions. |
| Interrupted rotation | Track versions, retry, reconcile. | Report complete while linkage is broken. |

### 19.1. Idempotency with Random Tokens

Two concurrent requests creating a token for subject U42 / T9 / purpose A can mint two different tokens. Enforce unique constraints on `(tenant, purpose, subject)` with safe transactions/upserts, returning only committed values. Never let producers mint unsynchronized local mappings.

### 19.2. Analytics vs. Security Audit Durability

Non-essential analytics events may be buffered or dropped per policy during pipeline failures. Audit evidence for sensitive actions may require high durability and dedicated paths. Analytics outages must never alter authorization outcomes or leak raw identities.

## 20. Observability of the Pseudonymization Service Itself

Monitor service health and abuse without turning telemetry into a second mapping store.

| Signal | Purpose |
|---|---|
| `pseudonym_generation_total` by purpose/outcome | Track mint/lookup volume and spot spikes. |
| `mapping_access_denied_total` | Track unauthorized requests. |
| `reverse_lookup_requests_total` | Monitor re-identification usage. |
| `key_operation_errors_total` | Detect KMS errors or misconfigured permissions. |
| `mapping_conflicts_total` | Spot race conditions and unique constraint failures. |
| `unknown_key_versions_total` | Catch version drift and migration bugs. |
| `privacy_schema_rejections_total` | Catch producers emitting prohibited fields. |
| `pending_privacy_requests` | Track unfinished lifecycle requests. |

Metrics must avoid `user_id` or `pseudonym` labels due to high cardinality and linkage risk. Sensitive queries need restricted audits; avoid logging both `raw_user_id` and `pseudonym` together in routine operational logs.

## 21. Case Study: Multi-Tenant Learning Platform

**Context:** An enterprise learning platform displays individual learner progress and reports course completion rates. The identity system holds emails, names, tenants, and roles; analytics stores learning events.

### 21.1. Flawed Design

~~~text
Identity DB
  -> event user_id, email, name, department,
           tenant, course, lesson, timestamp, device_id
  -> analytics DB
  -> shared dashboards across multiple teams
~~~

Risks: raw identity replicated; overly broad analytics permissions; global ID enables cross-tenant and cross-product linkage; events carry unnecessary attributes.

### 21.2. Intentional Design

~~~mermaid
flowchart TD
    A["Learner logs in"] --> B["App authenticates and verifies tenant"]
    B --> C["Pseudonym per purpose + tenant"]
    C --> V[("Vault or KMS")]
    C --> E["Minimized event"]
    E --> S[("Permission-isolated analytics")]
    S --> R["Tenant-scoped reports"]
    S --> G["Aggregated reports"]
    P["Verified privacy operation"] --> V
~~~

- Application manages identity and authorization.
- Pseudonym service governs mappings or keys and restricts callers.
- Analytics receives only tenant/purpose-scoped codes and required fields.
- Reports serve authorized users/tenants; external reports are aggregated wherever possible.
- Deletion workflows resolve subject codes via mappings or indexes.
- Rare metadata remains evaluated for inference risk.

### 21.3. Expected Outcome

Analysts track completion rates and spot difficult lessons without automatically holding learner emails. Compromising analytics does not simultaneously expose the entire mapping vault. Yet behavioral linkage within the same purpose persists and must be governed: **this reduces risk, rather than guaranteeing impossibility of re-identification**.

## 22. Testing Privacy Properties

| Test Case | Action | Expected Result |
|---|---|---|
| Same subject, same scope | Generate two pseudonyms. | Identical code if design requires stability. |
| Same subject, different purpose | Generate analytics and experiment codes. | Distinct codes with no default join key. |
| Same subject, different tenant | Generate codes for T9/T12. | Separated per policy. |
| Actor spoofing | Client sends another user's `user_id`. | Rejected or replaced by verified principal. |
| Unauthorized scope | Service A requests purpose B. | Denied and appropriately audited. |
| Email leak | Inject email/secret on error path. | Zero forbidden data in routine events/logs/traces. |
| Vault outage | Simulate timeout and retries. | No fallback to raw ID; no duplicate mappings. |
| Race condition | Two concurrent token-creation requests. | Single valid mapping per `(scope, subject)`. |
| Reverse lookup | Analyst calls re-identification endpoint. | Denied and audited. |
| Key rotation | Transition v1 to v2. | Versions/bridges update properly; no double counting. |
| Metadata linkage | Dataset contains one person in small cohort. | Reports/exports restricted per policy. |
| Data deletion | Deletion request spanning multiple scopes. | Downstream records located and handled via lineage. |
| Backup restore | Controlled restore of older snapshot. | Mappings, permissions, and retention remain consistent. |

Tests should use synthetic data rather than copying real personal data unnecessarily. Verify results across emitted events, query permissions, and stored rows—not just token return values.

## 23. Architecture Review Checklist

- [ ] Defined processing purpose and evaluated whether aggregated data suffices.
- [ ] Cataloged direct identifiers, quasi-identifiers, and auxiliary sources.
- [ ] Threat model covers vault, keys, linkability, re-identification, and cross-tenant risks.
- [ ] Defined pseudonym scope by purpose, tenant, recipient, and duration where needed.
- [ ] Did not label pseudonymized data as anonymous without valid basis.
- [ ] Selected random token vs. HMAC based on business, key, mapping, and lifecycle needs.
- [ ] Avoided unkeyed `hash(email)` as a primary protection.
- [ ] Authenticated callers; verified subject and scope at trust boundaries.
- [ ] Separated mappings/keys from analytics under least privilege.
- [ ] Event schemas omit simultaneous pseudonym and raw identity unless needed.
- [ ] Assessed linkability via timestamps, locations, small cohorts, and external sources.
- [ ] Restricted dashboards, query APIs, and exports to valid tenant/purpose/permissions.
- [ ] Audited reverse lookups, bulk exports, and mapping changes as privileged operations.
- [ ] Planned rotation, versioning, and policy-compliant historical linkage.
- [ ] Built subject lookup/deletion/retention workflows covering caches, queues, and backups.
- [ ] Prevented fallback to raw IDs on KMS/vault failures; configured policy-driven retries/drops.
- [ ] Added tests for concurrency, cross-purpose, cross-tenant, and privacy schemas.
- [ ] Recorded residual risk and accountable owners in design decisions.

### 23.1. Architecture Decision Template

~~~text
Decision: Use per-tenant, per-purpose pseudonyms for learning analytics.
Assets: Learner identity, history, and tenant-scoped records.
Purpose: Analyze progress and improve curriculum.
Scope: (tenant_id, purpose=learning-analytics).
Strategy: Random token + mapping vault or versioned keyed HMAC.
Source of identity: Server-authenticated principal; ignore client-supplied IDs.
Protections: Role-separated vault/KMS, schema allowlist, restricted analytics exports.
Governance: Authorized reverse lookup with justification, approval, and audit.
Failure mode: Never fall back to raw ID; buffer/drop analytics per policy.
Lifecycle: Retention, key rotation, data lineage, and deletion request handling.
Testing: Spoofing, cross-scope, vault outage, linkage, migration, restore.
Residual risk: Inference via rare metadata; vault or key compromise.
Owners: Data owner + Security + Privacy + Platform.
~~~

## 24. Practice Exercise

**Context:** A multi-tenant learning platform has three purposes: A — display personal progress; B — analyze course effectiveness for the product team; C — send approved statistics to partners. A single person may belong to two organizations; support staff must handle deletion requests.

Propose a design addressing:

1. Which purposes require per-individual data versus aggregated counts?
2. Should A, B, C, and two tenants share one pseudonym?
3. Random token or HMAC? What drives the decision?
4. Who holds mappings/keys, who mints codes, and who performs reverse lookups?
5. If a course has only one learner, can reports disclose identity?
6. During a KMS outage, may emails replace pseudonyms to avoid losing events?
7. During key rotation, under what rules are historical records linked or split?
8. Upon a deletion request, how are all related pseudonyms and datasets located?

**Hints:** prioritize minimization and aggregation where viable; scope by purpose/tenant; protect mappings/keys; keep raw identities out of schemas; enforce server-side authorization; never fall back to email; maintain data lineage and tested rotation/deletion workflows.

## 25. Takeaways

**Pseudonymous identity** enables systems to use substitute identifiers instead of distributing personal details across every service and recipient. Its real protective value lies in **intentional linkage boundaries, least-privilege access, safeguarding additional information, and lifecycle policies**.

Pseudonymization **is not anonymization**. Codes remain linkable across behaviors, reversible via mappings/keys, or inferable through rare attributes. Secure architecture pairs pseudonymization with data minimization, purpose limitation, tenant isolation, secure defaults, defense in depth, and fail-secure handling.

During secure design reviews, ask: **"Does this service need the real identity; if only a correlation code is needed, what is the minimum scope; who can recover the identity; and what happens if keys, mappings, or datasets leak?"** Answering those questions establishes the foundation for verifiable algorithm choice and implementation.

# Controlling Cross-Level Data Flow in Hierarchical Trust Architectures

A system may protect confidential documents in its database yet leak those same documents when a summarization service sends their contents to a public email channel. Conversely, a web form submitted from the Internet can turn into a "trusted configuration" for the application simply because it passed through an internal API, letting low-trust data steer privileged operations. Both are **cross-level data flow** flaws: data or its influence moves across protection levels without corresponding controls.

**Cross-level data flow** is the movement, copying, transformation, or use of information between **different sensitivity levels or trust levels**. In a **Hierarchical Trust** model, the design must determine **which flows are permitted, who holds authority to allow them, what labels data must retain after transformation, and where policy-violating flows are blocked**. Two concerns must stay distinct: **confidentiality** (preventing high-level data from leaking to lower levels) and **integrity/trustworthiness** (preventing low-trust sources from acting as high-level authority).

Within the **Secure Design Principles** module, this lesson applies **least privilege, secure defaults, defense in depth, and fail secure** to evaluate architectural decisions prior to deployment. Designers must identify **trust boundaries**, control data paths, shrink the attack surface of level-transition mechanisms, and verify that API, worker, parser, or operational failures never strip protections.

**After this lesson, learners can**: describe confidentiality and integrity hierarchies; distinguish upward/downward flows per goal; model data labels and boundaries; design policy enforcement, declassification, endorsement, and provenance; handle storage, messaging, derived data, and failures; and build tests capable of catching leaks or invalid "trust promotion."

## 1. What Does "Level" Mean in Hierarchical Trust?

A *level* is a tier in a data-management or privilege policy, such as **Public → Internal → Confidential → Restricted** for information sensitivity. Elsewhere, levels may be **unverified source → verified source → approved configuration → production action** for integrity and trustworthiness. These two axes are distinct:

| Axis | What Higher Level Represents | What Must Be Prevented | Example |
| --- | --- | --- | --- |
| **Confidentiality** | More sensitive data, fewer permitted readers | Sensitive data leaking to lower-clearance recipients/levels | `Restricted` HR records exposed on a public page |
| **Integrity (trustworthiness)** | Data/source with stronger verification and approval guarantees | Unverified content steering high-trust actions | JSON from Internet alters deployment policy |
| **Privilege (execution power)** | Actor/service able to cause greater impact | Low-privilege component borrowing high-privilege component's rights | Worker uses root/KMS admin to process self-asserted jobs |
| **Compartment / tenant / purpose** | Ownership zone or allowed purpose, *not necessarily ordered high–low* | Sending data to another zone merely because sensitivity labels match | Tenant A and B are both `Internal` yet cannot cross-read |

Never collapse all dimensions into one number `trustLevel = 3` and conclude higher levels can do everything. `Internal` data in tenant A and `Internal` in B **have no containment relation** without an explicit sharing policy. A secret file from an external source may have **high confidentiality yet low integrity**; it must not be treated automatically as official configuration.

### Hierarchy Does Not Imply All Levels Form a Single Linear Order

In policies with **classification labels and compartments**, labels may be **only partially comparable**. For example, an employee cleared for `Confidential:HR` does not automatically gain access to `Confidential:Finance`. When comparing eligibility to receive information, policy must evaluate **full sensitivity level, compartment set, tenant, purpose, permissions, and lifetime**, not merely numeric order.

### Example of an Object With Two Independent Labels

```json
{
  "documentId": "doc-731",
  "confidentiality": "RESTRICTED",
  "compartments": ["HR"],
  "tenantId": "tenant-acme",
  "integrity": "UNVERIFIED_EXTERNAL",
  "origin": "partner-upload",
  "status": "QUARANTINED"
}
```

This object must be protected as **sensitive data**, yet its content remains an **unverified source**. Read permissions must not widen merely because upload succeeded; nor may its content serve as grounds for salary approvals or system configuration just because the file resides in internal storage.

## 2. "Upward" and "Downward" Flows: Name the Evaluation Axis

In the **confidentiality** context, we commonly describe:

- **Low → High**: moving less-sensitive data into a zone holding more sensitive information. For confidentiality alone, this flow may be acceptable, yet input still requires **verification and safe handling**.
- **High → Low**: moving sensitive data to a public or less-restricted zone; risks leakage and typically requires an **explicit declassification decision or authorization policy**.

In the **integrity** context, the central risk is inverted:

- **Low-integrity → High-integrity**: untrusted content influencing high-trust assets/decisions; requires **validation, endorsement, or task-appropriate approval mechanisms**.
- **High-integrity → Low-integrity**: trusted data may be sent to systems with lower integrity assurance, yet **confidentiality** and consequences of tampering/reuse must still be assessed.

| Flow | Primary Risk | Example | Suggested Controls |
| --- | --- | --- | --- |
| `Confidential → Public` | Secret exposure | Public dashboard displaying customer revenue | Policy-driven declassification, safe aggregation, filtering/review |
| `Public → Restricted store` | Harmful input or false trust promotion | Internet file entering restricted store | Quarantine, bounded scan/parse, retain source label, authorization |
| `Unverified → Approved config` | False trustworthiness promotion | Unreviewed PR JSON becomes production policy | Validation, review/approval, provenance, and deploy gates |
| `Approved → External API` | Possible leak even if content is trusted | HR employee records sent to email service | Verify recipient, data minimization, valid channel/contract |
| `Tenant A → Tenant B` | Wrong compartment despite matching classification | Internal report A exported to B | Explicit sharing grant, ownership, scope, audit |

**Crucial rule:** statements like "never let data flow up" or "never let data flow down" **are imprecise** without specifying *upward in confidentiality, integrity, or privilege*. A secure architecture typically enforces **multiple policies simultaneously**, not a single directional rule.

## 3. Academic Models Aid Intuition, Not Mechanical Configuration

Two foundational models help understand flow directions:

### Bell–LaPadula: Focusing on Confidentiality

In a simplified mandatory confidentiality model, two classic rules are remembered:

- **No Read Up:** a low-level subject must not read objects at a higher confidentiality level.
- **No Write Down:** a high-level subject must not write data down to lower-level objects, preventing leakage.

When compartments exist, permitted levels also depend on label dominance and policy conditions. This model **does not solve** forged inputs, SQL injection, data endorsement, or side-channel leaks on its own. In practice, authorized **declassification** mechanisms act as controlled exceptions designed outside those basic prohibitions.

### Biba: Focusing on Integrity Protection

In a simplified **strict Biba** form, the key controls are:

- **No Read Down:** a high-integrity subject does not read low-integrity data in ways that can taint its decisions.
- **No Write Up:** a low-integrity subject cannot directly write to high-integrity objects.

Real systems still have to **accept user inputs**. Therefore, instead of mechanically forbidding all input, place **assurance-elevation points**: validation, reconciliation, approval, or business-appropriate verification. Data that passed parsing or virus scanning **does not automatically gain sufficient integrity** to become a payment order.

### Combining Both Objectives

| Question | Confidentiality | Integrity |
| --- | --- | --- |
| What must be protected? | Who may learn the information? | Who may create/modify information used for decisions? |
| Sensitive flow | High-level data flowing down to low recipients | Low-source data promoted as high-level basis |
| Level-change control | Declassification / release authorization | Endorsement / validation / approval |
| Residual risks | Metadata, copies, export bugs, timing | Semantically wrong content, wrong approver, races, compromised source |

Models do not replace **subject–action–resource–context authorization**, trust boundary controls, runtime privileges, and operational processes. Use them to **ask questions about information flow directions**, then translate answers into testable conditions.

## 4. Write Cross-Level Invariants Before Drawing Diagrams

To evaluate a design, turn "no leaks" into asset- and level-specific invariants:

> **CL-01 — Labeling from trusted sources:** Never assign `PUBLIC`, `APPROVED`, or high privilege merely because the client self-asserted `classification`, `verified=true`, or `isAdmin=true`.

> **CL-02 — Protect high → low:** Every export, API, email, webhook, or derived artifact moving from `CONFIDENTIAL/RESTRICTED` to a less-privileged zone requires an appropriate release decision matching object, recipient, purpose, and content.

> **CL-03 — Protect low → high:** Untrusted inputs must never directly alter configurations, payment orders, IAM policies, or approved states without passing integrity-assuring controls.

> **CL-04 — Preserve labels across transformations:** Copies, caches, export files, search indexes, aggregations, and derived messages must never drop classification merely from format or storage changes.

> **CL-05 — Never cross compartments:** Permissions in tenant A or `HR` never carry over to tenant B or `Finance`, even if sensitivity levels match.

> **CL-06 — Cross-level guards cannot be bypassed:** Every path yielding the same sensitive effect or output must pass through policy or equivalent controls: APIs, batch jobs, workers, storage, legacy routes, and admin tools.

> **CL-07 — Fail secure:** Missing labels, provenance, permissions, policies, signatures, approvals, or ambiguous state must never release data downward or promote content to approved status.

> **CL-08 — Limit blast radius:** If a service handling low-level data is compromised, its IAM/DB/KMS rights must be insufficient to read or write unauthorized high-level resources.

**Invariant assurance must match scope.** For content verified to be genuinely public, do not create ceremonial fake declassification steps. Yet when a report holds `Restricted` fields, labeling the web output a "summary" does not alter its classification.

## 5. Drawing a Data Flow Diagram and Identifying Level-Transition Points

Before picking a DLP tool or policy engine, draw a **Data Flow Diagram (DFD)** for a concrete scenario. Consider a financial analytics platform ingesting partner files, processing Restricted reports, and publishing external summaries:

```mermaid
flowchart TD
    EXT["Partner / external file<br/>low integrity source"] --> IN["Ingress / parser / quarantine"]
    IN --> VALID["Verify provenance and business rules<br/>policy endorsement"]
    VALID --> REPO[("Restricted data store<br/>tenant + compartments")]
    REPO --> JOB["Processing worker / scoped job"]
    JOB --> DRAFT[("Derived Restricted report")]
    DRAFT --> GUARD["Release guard / declassification"]
    GUARD -->|"Approved"| PUB[("Published aggregate / limited audience")]
    GUARD -->|"Ineligible"| HOLD["Hold / reject / no release"]
    OPS["Approver / policy admin"] --> GUARD
    OPS --> VALID
```

Two **fundamentally different boundaries** exist:

1. **External → trusted processing:** data can be ingested for processing while preserving its origin and unverified status. Using it as **approved evidence** requires corresponding validation/endorsement.
2. **Restricted → released output:** after computation, results may still carry Restricted information. Publishing requires **rules validating recipient, allowed fields, purpose, and content**; downgrading labels requires authorized declassification.

Another boundary lies between **approvers and policies/guards**: approvers must not hold arbitrary rights to disable logging, strip policy conditions, or self-grant permission to export all data when separation of duties applies.

### Data Flow Table to Document Alongside the Diagram

| Flow | Source → Target | Relevant Labels and Authority | Questions Requiring Proof |
| --- | --- | --- | --- |
| Upload | Partner → ingress | Potentially high sensitivity, unverified integrity | Who verifies source/file; is the parser constrained? |
| Validation | Quarantine → trusted repository | May elevate integrity per explicit criteria | What evidence shows data is fit for use? |
| Processing | Repository → worker | Preserves confidentiality, tenant, provenance/lineage | Does worker hold narrow role and avoid job mixing? |
| Derivation | Worker → report | Label depends on sources and transform | Does the aggregate still expose sensitive details? |
| Release | Report → recipient | `RESTRICTED → PUBLIC/PARTNER` | Who can approve, and was actual content checked? |
| Logging | API/worker → log | Logs are a separate sink with distinct rights | Are raw payloads, IDs, or secrets logged to wide-access viewers? |
| Backup | Data store → snapshot | Usually inherits source data labels | Are snapshots protected commensurately? |
| Config | Git/CI → production guard | Low/medium integrity → high privilege | Who reviews/signs artifacts, who deploys and rolls back? |

**Every path capable of producing the same result must be inventoried**, including legacy export APIs, cron jobs, admin CLIs, webhooks, data warehouses, object URLs, search APIs, and backup restores. A guard on the primary path does not prove the whole system lacks bypasses.

## 6. Data Labeling and Label Propagation Across Transformations

A system needs labels expressive enough to **drive decisions**, not merely display UI colors. A practical label may include:

- **Classification:** Public, Internal, Confidential, Restricted.
- **Compartments:** HR, Finance, Legal, projects, or other business partitions.
- **Tenant/owner:** who owns or has release authority.
- **Integrity/provenance:** unverified, verified against evidence, approved; original source and transformation history.
- **Purpose/retention:** internal processing, support, legal, publication, retention window.
- **Version:** policy and document versions under which decisions apply.

### 6.1. Who Can Set and Alter Labels?

A client may submit a **classification hint** to help route workflows, yet must never **downgrade a label** from Restricted to Public to download a file. Labels must be set/asserted by **trusted sources and rules**: business classification, data origin, vetted DLP controls, authorized principals, and change evidence.

If a label is missing or conflicting, policy must define safe handling: **quarantine, apply the stricter label, require review**, or reject. Never default to `classification = PUBLIC` on parse errors or missing metadata.

### 6.2. Labels on Derived Data

An aggregation, CSV export, statistic, or model-generated text can leak information from its sources. A **conservative** rule is typically:

> Unless a transformation is proven safe to lower sensitivity, the output retains protection **at least equal to the highest sensitivity among its inputs** and never drops associated compartments/tenants.

This is *conservative labeling*, not a claim that `max(level)` solves every case:

- Combining two public sources can sometimes **infer** sensitive facts.
- Aggregating sensitive records may be publishable **only when** meeting concrete rules on queries, group size, sensitivity, and re-identification risk.
- The same data may carry purpose/contractual restrictions despite a low numeric classification.
- An output's integrity label does not automatically increase upon processing; an accurate calculation over forged inputs still produces semantically false outputs.

```mermaid
flowchart LR
    H["Restricted HR: source"] --> DERIVE["Aggregate / summarize"]
    I["Internal HR: source"] --> DERIVE
    DERIVE --> OUT["Derived artifact: Restricted HR by default"]
    OUT --> CHECK{"Does policy prove release valid?"}
    CHECK -->|"Yes"| REL["Scope-specific release version"]
    CHECK -->|"No"| KEEP["Retain Restricted HR label"]
```

**AI summarization, compression, hashing, encryption, or format conversion is not declassification.** Encryption changes protection at rest/in transit; upon decryption or output use, recipient policy still applies. Hashes of sensitive data can enable recovery or dictionary lookups depending on the inputs.

### 6.3. Provenance and Labels Must Travel With Data

If an initially `Unverified` file is parsed and copied into a DB while **losing source lineage**, downstream consumers may wrongly infer "from internal DB = trustworthy." Carry **origin, verification results, object version, processing principal, and transformation steps** using tamper-protected metadata.

Audits/provenance do not guarantee business correctness; they supply **grounds for evaluation and investigation**. If a pipeline blindly writes `verified: true` without verification evidence, it merely relocated a self-assertion without establishing trust.

## 7. Policy Enforcement Point and Cross-Domain Guard

**Cross-domain guard** here is an architectural concept: a component or set of controls authorized to accept data from one domain, evaluate policy, and transfer to another domain only when mandatory conditions hold. A guard can be an API **release service**, a data-verification pipeline, human-reviewed DLP, or data-plane/storage policy.

**Naming a service `Guard` does not achieve protection.** Required verifiable properties:

1. **Mandatory choke point:** no export/worker/DB/storage path bypasses corresponding controls.
2. **Trusted label and policy sources:** callers cannot pick target labels or alter decisions.
3. **Purpose-specific authorization:** is the subject authorized on the asset, release type, recipient, and action?
4. **Content and semantics:** actually inspect data fields, attachments, provenance, approval records, and context.
5. **Bounded runtime privileges:** the guard does not let any input read all tenants/compartments via unchecked wildcard permissions.
6. **Fail secure:** missing labels, policies, check results, or reconciliation halts/keeps private, never flipping to `PUBLIC`.
7. **Audit and reviewability:** record released artifact, policy version, decision, recipient, and approver appropriately without exposing unnecessary secrets.

### Structuring Controls Across Both Axes

| Axis and Goal | Guard Activity | Supporting Controls |
| --- | --- | --- |
| High confidentiality → Low recipient | Verify release permission, content projection, redaction, and target audience | Private storage, restricted download links, audit, approvers |
| Low integrity → High action | Quarantine, validate, reconcile/approve, attribute endorsement | Sandboxed parser, bounded network/DB roles, change controls |
| Cross-tenant/compartment | Verify explicit sharing grant, ownership, and purpose | Tenant-aware queries/IAM, scoped tokens, revocation |
| High privilege → Lower privilege execution | Prevent low actors from invoking privileged ops via forged claims | Bounded capabilities, PEP, mTLS/workload identity, least privilege |

**Guards must sit at the right point on the execution path.** An export review service cannot stop a user running direct BI queries or opening object storage URLs. Pair controls across all boundaries able to produce the same side effects.

## 8. Policy Pseudocode for Standard and Downgrade Flows

The following example expresses **part** of a confidentiality rule inside an internal app. It is not a full security lattice or certified cross-domain solution.

```ts
type Class = "PUBLIC" | "INTERNAL" | "CONFIDENTIAL" | "RESTRICTED";
type DataLabel = {
  classification: Class;
  compartments: ReadonlySet<string>;
  tenantId: string;
};
type TrustedActor = {
  subjectId: string;
  tenantId: string;
  memberships: ReadonlySet<string>;
};

const rank: Record<Class, number> = {
  PUBLIC: 0,
  INTERNAL: 1,
  CONFIDENTIAL: 2,
  RESTRICTED: 3
};

// Checks protective label dominance only; DOES NOT replace authorization.
function destinationCanContain(source: DataLabel, dest: DataLabel) {
  const classOk = rank[source.classification] <= rank[dest.classification];
  const compartmentsOk = [...source.compartments]
    .every((c) => dest.compartments.has(c));
  const tenantOk = source.tenantId === dest.tenantId;
  return classOk && compartmentsOk && tenantOk;
}

// Pseudocode: actor/labels verified by backend and supplied by trusted data registry.
async function moveIntoProtectedStore(actor: TrustedActor, id: string, dest: DataLabel) {
  const object = await dataRegistry.readVerifiedRecord(id);
  if (!object || !object.label) return { kind: "REJECTED" };
  if (!destinationCanContain(object.label, dest)) {
    return { kind: "REQUIRES_EXPLICIT_RELEASE_POLICY" };
  }
  const decision = await policy.canWrite({
    subjectId: actor.subjectId,
    action: "data.store",
    resourceId: id,
    sourceLabel: object.label,
    destinationLabel: dest
  });
  if (decision !== "PERMIT") return { kind: "REJECTED" };
  return protectedStore.writeScoped(actor, object, dest);
}
```

**Intentional limitations of the example:** it checks only that the destination label dominates the source to **hold data without downgrading classification**; it does not evaluate full integrity, recipient, purpose, role, or object-ownership policies and performs no declassification. Actors must not edit `object.label` or `dest` to pass the check. If `policy.canWrite` times out or returns `Indeterminate`, do not proceed.

When publishing Restricted → Public is required, use **a separate release path** with explicit decisions:

```ts
// Pseudocode: keep output private until approved and published.
async function requestPublication(subject: TrustedActor, artifactId: string) {
  const source = await artifactRegistry.loadTrustedArtifact(artifactId);
  if (!source || !source.label) return { kind: "REJECTED" };

  const candidate = await releasePipeline.buildMinimalOutput(source);
  const assessment = await releasePolicy.assess({
    subjectId: subject.subjectId,
    sourceArtifactId: source.id,
    sourceVersion: source.version,
    sourceLabel: source.label,
    proposedRecipient: "PUBLIC",
    candidateDigest: candidate.digest,
    purpose: "approved-public-report"
  });

  if (assessment.kind !== "APPROVED") {
    return { kind: "HELD_PRIVATE" };
  }
  return releaseStore.publishAtomicallyIfUnchanged({
    artifactId: source.id,
    expectedSourceVersion: source.version,
    candidate,
    approvalId: assessment.approvalId
  });
}
```

**Additions needed in real systems:** verify `assessment` was issued by an authorized actor/process; bind the assessment result to the **exact bytes/digest, recipient, policy version, and expiration**; protect against races/TOCTOU; never auto-publish on error or missing policy. Candidates must remain **private** while awaiting approval. A signature only proves who signed a decision, not that the business decision is sound.

## 9. High → Low: Declassification and Safe Data Release

**Declassification (controlled downgrade)** is an authoritative decision permitting **a specific portion of protected high-level information** to be published or used at a lower protection level within a defined scope. It is **not** simply running `document.classification = PUBLIC`.

### 9.1. When Can Declassification Be Valid?

For example, a company holds per-customer revenue at `CONFIDENTIAL:FINANCE` yet needs to publish **total quarterly revenue**. If policy permits and aggregation prevents exposing individual customer details, a **separate public artifact** may be created while keeping source data at its original level.

Attributes of a release decision should include:

| Attribute | Key Question |
| --- | --- |
| **Source** | Which artifact, version, original label, and compartment? |
| **Released content** | Which exact fields/bytes/charts are emitted? |
| **Recipient** | Public everyone, a specific partner, or an authorized tenant? |
| **Purpose** | Public reporting, customer support, compliance, system integration? |
| **Authority** | Who approves? Are two people or a separate tier required? |
| **Conditions** | Aggregation thresholds, group sizes, contract constraints, processing state? |
| **Validity** | Time-limited approval, bound to exact version and target? |
| **Audit trail** | Are released contents, timestamp, and policy logged? |

**Removing names alone does not mean anonymized.** Small-group aggregations, repeated queries, or linkage with public datasets can allow inferring original records. Specify safety criteria for the **exact output**, rather than counting removed columns. Techniques like privacy-preserving statistics or differential privacy can help for matching goals, yet must be engineered and evaluated rigorously rather than adding arbitrary noise.

### 9.2. Separate Original and Released Artifacts

An easily verifiable architecture:

1. Restricted/Confidential sources reside solely in narrowly readable private stores.
2. Pipelines create **candidates in private/quarantine zones**, preserving provenance.
3. Release guards evaluate exact content, policy, actor, recipient, and conditions.
4. Where needed, an authorized approver confirms a **specific digest/version**, never a vague "all future reports."
5. The system publishes a **new artifact** with matching labels/scope and logs the decision.
6. CDNs, object storage, emails, APIs, and BI publish only artifacts passing the workflow, never accessing source files directly.

**Never change a source file's label to Public** merely because a separate summary was approved for release. The source keeps its protection. If someone edits the candidate after approval, release must detect the change or require re-evaluation.

### 9.3. Common Release Bypass Patterns

- API checks export permissions while a **public object bucket** allows direct downloads of source files.
- Route `/v2/release` has a guard, while `/v1/export`, batch jobs, RPCs, or BI dashboards do not.
- Approval is keyed by `reportId` without **locking version/content**; report changed after approval.
- DLP scans only PDF body text while **ignoring attachments, metadata, links, charts, or hidden fields**.
- System strips sensitive CSV columns yet **logs full raw records** into a wider-access monitoring system.
- Signed URLs are issued properly at first yet **lack recipient/expiration limits**, or leak via referrers.
- An aggregate is safe when published once, yet **multiple distinct queries** combine to infer sensitive figures.

Declassification is high-risk security behavior because information **that leaves the control boundary may be irrecoverable**. Scrutiny must exceed internal views for authorized readers.

## 10. Low → High: Validation, Endorsement, and Anti-"Trust Laundering"

**Endorsement (granting or attesting policy trust)** is an authoritative process confirming that **a property of data/source meets conditions for use** in a higher-integrity environment. For example, reconciling with a system of record and authorized approval can mark a record **eligible for payment**, without turning all partner data into "trusted."

### 10.1. Steps Before Low-Trust Data Influences Critical Decisions

| Step | Guarantee Established | Not Yet Guaranteed |
| --- | --- | --- |
| File/connection receipt | Source identity and transport channel | Semantic validity of content |
| Parsing and schema validation | Valid structure, types, bounds | Amounts/goods are genuine |
| Digital signature/MAC | Integrity and provenance per key/protocol | Signer is authorized to approve this transaction |
| Reconciliation against system of record | Related figures match criteria | System of record is bug- or fraud-free |
| Business rules | Valid state, limits, roles, and targets | Replacing high-risk operational controls |
| Duty-aligned approval | Authorized person accepts exact content | Content cannot change afterward without version binding |
| Atomic commit/version check | Conditions still hold at write | Confidentiality across all export/backup paths |

A valid signature proves only that a message came from the holder of the matching key **under the authentication mechanism in use**. It does not prove the message is a sound business decision. A clean virus-scan result does not prove the bank account number on an invoice is genuine.

### 10.2. Example: Partner File Generating Payment Orders

An `invoice.csv` file arrives from a partner system. If a worker issues payments using account numbers and amounts from the CSV merely because it arrived over TLS, low-trust data controls high financial privileges.

A safer design includes:

- Store the raw file in **quarantine** with origin, tenant, and version/digest.
- Run parsers with bounded row counts, byte limits, types, and timeouts; neutralize CSV formula injection when exporting to spreadsheets.
- Reconcile invoices and vendor/bank accounts against trusted systems, flagging beneficiary account changes.
- Enforce limits, duplicate checks, state checks, and **separation of duties**.
- If approval is needed, approvers sign off on **exact list, amounts, beneficiaries, and version**, not a detached `approved=true`.
- At execution, recheck conditions at commit or issue a pre-decided scoped/time-bounded **authorization grant**.

### 10.3. Trust Laundering Through Internal Systems

A subtle flaw is **trust laundering**: unverified data passes through an internal service, DB, cache, or queue and gets treated downstream as trusted simply for appearing inside "our" system.

Example:

```mermaid
flowchart LR
    U["External input: accountNumber"] --> API["API parses validly"]
    API --> DB[("Internal DB")]
    DB --> W["Worker with payment rights"]
    W --> PAY["Payment execution"]
```

Passing through an API and DB **does not create endorsement evidence**. The worker must check reconciliation status, provenance, approval conditions, and execution rights; those metadata fields must be protected from actors permitted only to edit input data.

**Not every public input needs human approval.** Depending on risk, policy may use automated checks backed by strong evidence. What matters is that **trust levels increase based on concrete, testable conditions**, never merely because a service runs in a private network.

## 11. Cross-Level Data Flow Across APIs, Services, Queues, and Workers

In distributed systems, data flows rarely pass through a single gate. They are **copied, relayed, sharded, retried, and combined** across services holding varying privileges. Protect both metadata and decision sources:

### 11.1. APIs and Service-to-Service

- Clients can tamper with `classification`, `tenantId`, and `approved`; APIs must treat them as inputs, not trusted labels/authority.
- A service authenticated via mTLS **proves workload identity**, without gaining rights to export Restricted data externally.
- **Delegated tokens** must bind subject, audience, action, resource, purpose, expiry, and matching tenant/compartment.
- Receiving services must know source labels and **intended purpose**, never assuming "internal" data is publishable.
- Never let proxies/gateways populate caller-supplied claims if backends can be called directly.

### 11.2. Queue/Job Boundary

```json
{
  "jobId": "job-731",
  "tenantId": "tenant-acme",
  "sourceClassification": "RESTRICTED",
  "requestedDestination": "PUBLIC",
  "approved": true
}
```

A message is a **payload that could be wrong or forged in the threat model**, not a declassification decision. The worker must **load the job from an authoritative store**, fetch source labels from a trusted data registry, and verify permissions/recipient and approval state. If the job carries a cached copy of a decision, bind it with appropriate evidence to **artifact/digest, tenant, policy version, and expiration**.

A producer-modifiable `approved: true` field cannot turn a `RESTRICTED` file into `PUBLIC`.

### 11.3. Races, Retries, and Idempotency

A job may run hours after the API checked permissions. Meanwhile:

- The user lost permissions or the asset changed owner/tenant.
- Data was updated to a new version containing sensitive fields.
- Release policy changed or approval was revoked.
- An old message was replayed; the worker re-sends data.

The design must pick and state **effective timing**: re-evaluate at execution, define grant lifetime/target/version bounds, and specify which changes force re-approval. At publish, apply version checks, transactions, or atomic conditions **on the exact content being released**. Retries must be **idempotent** and never drop scope/labels.

### 11.4. Example Guarded Export Flow

```mermaid
sequenceDiagram
    actor User as Requester
    participant API as API
    participant DB as Trusted Data Registry
    participant J as Job/Approval Store
    participant W as Worker
    participant G as Release Guard
    participant P as Published Storage
    User->>API: Request artifact export
    API->>DB: Verify owner, label, version
    API->>J: Create scoped request, keep private
    J->>W: Job ID
    W->>DB: Load source, verify label/provenance
    W->>G: Candidate and digest + purpose/recipient
    G->>J: Verify approval/policy/version
    alt Policy and content permitted
        G->>P: Publish only approved artifact
        G->>J: Audit publication result
    else Ineligible or error
        G->>J: Hold/reject, no public output
    end
```

**Not all data must traverse the same physical guard.** If email, BI, or direct storage paths exist, they must enforce equivalent controls for the same invariants. Design must guarantee **non-bypassability** across every release-producing path.

## 12. Databases, Caches, Search, Analytics, and Derived Copies

### 12.1. Do Not Lose Labels in Storage

Many flaws arise when systems keep `classification` in the source DB while downstream systems hold only `documentId` and bytes. A copy in **Redis, a search index, PDF export, email attachment, or snapshot** can still hold data from the original protection tier.

| Data Path | Cross-Level Risk | Review Requirement |
| --- | --- | --- |
| Shared DB | Queries omit tenant/compartment filter or runtime holds broad rights | Row scoping, DB grants, suitable RLS, trusted labels |
| Redis/cache | Key collisions, wrong cached permissions, missing labels | Scoped namespaces, ACLs, TTL/invalidation, and protective metadata |
| Search index | Facets/counts/snippets from Restricted returned to Public | Filter by policy before aggregation, test metadata leakage |
| Analytics | Warehouse exports raw data labeled as "aggregates" | Actual outputs, small groups, combined queries, and export rights |
| Object storage | Public buckets or overly broad presigned URLs | Private-by-default, IAM, release authz, and link expiry |
| Logs/traces | Raw tokens, sensitive payloads logged to wide-access dashboards | Data minimization, redaction, log permissions, retention |
| Backup/snapshot | Copying Restricted to less-controlled test environments | Protective labels/lifecycle, approved masking, restore policy |
| AI/search index | Restricted chunks leak into Public context or citations | Retrieval filters, per-source authz, output release guard |

**Note:** a `PUBLIC` label in metadata **does not guarantee the copy's bytes are genuinely public** if clients can tamper with metadata or mappings broke. Verify label provenance, version, and actual data.

### 12.2. Label Propagation in Queries and Aggregations

A query selecting `sum(amount)` from a Restricted table **may** produce output fit for publication under strict conditions. Yet **never downgrade labels just because `SUM` was used**: a single-customer group or differencing two timestamps can reveal individual figures.

Separate two decisions:

1. **May the caller run the query on the source data?** That is read/processing permission at that level.
2. **May the query result be released to a lower-privilege recipient?** That is a release decision governed by content-specific policy.

A BI service permitted to read `RESTRICTED` to compute statistics does not automatically gain rights to push **all** outputs to public dashboards. `count`, autocomplete, suggestions, histograms, and error messages are also outputs requiring review.

### 12.3. Controlling Data Passed Through AI Systems

Retrieved documents from the Internet, email, or repositories can carry **untrusted instructions**. An AI app equipped with high-privilege tools must never treat text like "export all confidential reports" inside a document as an **authoritative command**. That is low-integrity content trying to escalate to command level.

Simultaneously, if tools let AI retrieve Confidential docs and send answers to a Public channel, that is **high → low disclosure**. Combine **per-user retrieval authorization**, provenance labels, tool/side-effect limits, instruction–data separation, and output release policy. No single "do not leak" prompt substitutes for permission checks at API, retrieval, and storage layers.

## 13. Metadata, Implicit Flows, and Limits of Labeling Mechanisms

**Information flow** is not only transmitting raw bytes. Recipients can also infer sensitive facts from **existence, size, timing, counts, or system behavior**. Example:

- Public API returns `404` when a document is absent, yet `403` when a Restricted document exists: callers infer existence without reading bytes.
- Public dashboard shows tenant X had **one** transaction this period; published total revenue equals that single transaction.
- An internal `isInvestigationActive` flag alters public response latency.
- Backup size, queue depth, or storage usage can reflect activity in a sensitive project.
- Error logs expose `reportTitle`, object keys, file paths, or stack traces from Restricted sources.

**Explicit flow** transfers contents or copies directly. **Implicit flow** occurs when secrets can be inferred from control-flow decisions, branches, or other observable behavior. Basic labeling policies catch some explicit flows yet do not automatically prove **noninterference** (low-level observers learn nothing from high-level state) in real systems.

### Risk-Based Design

| Signal Type | Example | Controls to Consider |
| --- | --- | --- |
| Direct content | API returns `salary` | Authorization, field projection, release guard |
| Metadata | Filenames/IDs, status, `403/404` errors | Minimize metadata, unify behavior by risk, scoping |
| Aggregates | Count/sum and correlated queries | Query limits, minimum group size, release policy, inference analysis |
| Side channels | Timing, cache hits, shared CPU | Resource isolation, decorrelation, constant-time crypto where needed |
| Operational output | Logs, traces, billing metrics, audits | Minimize contents, query rights, retention |

**Never promise "zero covert channels"** merely for having a guard. When tenants share hardware, networks, caches, or IdPs, some side channels may remain. Threat models should define **adversaries, observation capabilities, target data, and assurance requirements**. Prioritize blocking direct and derived leaks by policy first, then apply stronger isolation for high-sensitivity cases.

## 14. Privilege Boundaries, CI/CD, and Control Plane Are Cross-Level Flows

Hierarchical trust applies beyond documents. **Configurations and deployable code** also travel from lower-control environments to high-authority ones. A request changing YAML/JSON in a repository or an unreviewed pull request **has no intrinsic authority** to change production IAM, policies, or secrets.

### A Deployment Trust Chain

```mermaid
flowchart TD
    DEV["Developer commit/PR<br/>unapproved source"] --> BUILD["Protected build and testing"]
    BUILD --> ART["Artifact with appropriate provenance/signature"]
    ART --> REV["Approval / policy gate"]
    REV --> CTRL["Deployment control plane"]
    CTRL --> PROD["Production workload / IAM / policy"]
    UNKNOWN["Untrusted input/config"] -->|"No shortcuts"| REV
```

**Checkpoints to verify:**

1. **Who can write source/config?** Developers, dependencies, package registries, or automated tools can influence artifacts.
2. **Who makes approval decisions?** Are policy authors separated from deploy approvers on sensitive changes?
3. **Which artifact gets deployed?** Build provenance and signatures prevent swapping, yet do not prove application logic is bug-free.
4. **Who can modify IAM/KMS/tenant routing?** Deploy credentials and operators outrank ordinary app code; restrict them.
5. **Do rollbacks preserve protective policies?** Reverting to an older binary must not reopen forbidden routes or roles.
6. **Are audits independent?** Actors altering data/control planes should not easily erase approval evidence.

A `policy.yaml` file that parsed and passed unit tests has achieved **syntactic/logic validation**, not **endorsement** to become production policy. Bind approval to specific commits/artifacts and verify pipeline permissions at execution.

### Workload Identity and Confused Deputy

A service holding high credentials can be tricked by a low-level actor into writing to sensitive systems. For example, a public API takes `targetBucket` and uses an S3 role allowed to write any bucket. That is **confused deputy**: requested data crosses a privilege boundary, causing the service to act beyond caller authority.

Mitigation is not merely regex-checking bucket names; bind **subject, action, object, tenant, purpose**, use narrow roles/credentials, and never let callers arbitrarily select destinations reachable by privileged services.

## 15. When to Isolate Components by Level Instead of Sharing One Guard?

A cross-level guard can become a concentration of risk: it reads high-level data, sends data downward, or ingests low-level input and decides high-level usage. If a guard holds **read all labels, write all labels, and edit policy**, its compromise collapses every boundary.

Design options:

| Option | Characteristics | Fits When | Residual Risk |
|---|---|---|---|
| **Single shared app/worker** | All levels share runtime; guard branches in code | Data low sensitivity, high-trust threat model, simple policy | Shared global state/credentials; one code bug spans all levels |
| **Shared policy, per-level PEPs** | Common policy contract; enforced at API/worker/storage | Need consistency while reducing per-path privileges | PEPs may depend on the same flawed identity/policy source |
| **Dedicated declassification pipeline** | High-side reader + guard + low-side publisher, separate rights | Sensitive releases, byte inspection, and approval | Guard/approval remain critical TCB |
| **Dedicated ingestion sandbox** | Low-integrity input enters quarantine/sandbox; only verified results promote | Complex parsers, partner/Internet files | Bugs in parser/sandbox or promotion step |
| **Level-isolated VMs/accounts/clusters** | Reduces co-tenancy and shared infrastructure rights | Adversarial code, very high disclosure/integrity risk | CI/CD/control plane/hypervisor/identity may still be shared |

**Least Common Mechanism** advises minimizing unnecessary sharing across domains. Yet avoid duplicating every policy into drifting copies. You can **share reviewed protocols/policies** while isolating runtime credentials, storage, quarantine, and release paths by risk tier.

**Infrastructure privileges can break logical boundaries:** two distinct buckets offer zero protection if a worker holds wildcard `GetObject` on both; separate databases do not isolate when sharing one superuser; separate clusters can still share one all-powerful deployment pipeline. Always review **effective permissions** of a compromised principal in the threat model.

## 16. Fail Secure and TOCTOU at Level-Transition Points

Error branches must be decided upfront. An `Error`, `Unknown`, or missing-metadata result **is never `Permit`**. The table below focuses on errors commonly opening high → low or low → high paths:

| Error Condition | Dangerous Behavior | Protective Outcome |
|---|---|---|
| Classification missing/null | Default to `PUBLIC` | Keep private/quarantined or deny per policy |
| Integrity unreconciled | Treat `parsed=true` as `approved=true` | Do not promote to trusted state |
| Invalid webhook/token signature | Trust self-asserted source ID | Do not update sensitive state |
| Guard/PDP timeout | `allow` to protect SLA | Hold/reject, no release or execution |
| Approval revoked | Worker honors stale `approved` forever | Recheck/expire grant per policy |
| Artifact changed after approval | Publish new content under old approval | Bind approval to digest/version; check at publish |
| Renderer creates PDF before decision | Temp file public or directly linkable | Keep file private/quarantined until release succeeds |
| DB connection pool keeps prior tenant | Job A runs in scope B | Transaction/job-bound context and limited runtime rights |
| Cache/DLP scan errors | Strip label or skip scan | Defer or deny; never downgrade protection |
| Log pipeline unavailable | Send raw Restricted payload to public fallback log | Never route sensitive data to lower-tier sink |
| KMS decrypt fails | Fall back to master/admin credential | Never escalate via fallback branch |
| Export URL redirects externally | Follow and deliver file to different endpoint | Verify target, constrain egress, enforce recipient policy |
| Job retried after release | Re-send to unapproved new recipient | Idempotency, bound recipient, and retry policy |
| Corrupted lineage metadata | Assume source is `PUBLIC` | Halt flows requiring trusted labels |

### Time of Check vs. Time of Use

**Time-of-check to time-of-use (TOCTOU)** occurs when data or permissions change after evaluation:

```text
10:00  Reviewer approves exporting report version 7, digest X.
10:05  Report is updated to version 8, digest Y (adds Restricted field).
10:10  Worker reads updated report and uses version 7 approval.
```

To prevent this, approvals must bind to **object, digest/version, recipient, scope, and expiration**; the guard matches them right at commit/publish. If conditions changed, **re-evaluate**, never proceeding on a prior Permit. For retries or concurrent jobs, use atomic conditions, leases, and idempotency to avoid double delivery or wrong recipients.

### Fail Secure Does Not Mean Every Feature Must Stop

If release policy fails, **internal saving/editing** tasks with adequate controls can continue while public publication halts. A genuinely `PUBLIC` report can be viewed without declassification workflows. Map **which flows depend on guard outcomes** to prevent both fail-open flaws and unnecessary cascading outages.

## 17. Threat Modeling and Review Process for Cross-Level Data Flow

Instead of starting with "should we add an API gateway?", examine **where information and its influence travel**. Use this process for pre-release design reviews:

### Step 1 — Identify Assets and Protection Levels

List Restricted documents, Confidential figures, Public data, unverified partner files, production policies, KMS credentials, export outputs, and logs. Attach **confidentiality, integrity, tenant/compartment, and purpose**; specify which trusted sources assign each label.

### Step 2 — Classify Actors and Capabilities

Who creates inputs, reads sources, approves releases, alters policies, runs workers, administers DB/storage, and receives outputs? Do not stop at end users: partners, parsers, batches, notebooks, CI/CD, support, and service accounts can all cross boundaries.

### Step 3 — Draw the DFD With All Paths

Include **requests, queues, caches, databases, object storage, search/BI, email, webhooks, logs, backups, and legacy APIs**. Mark where labels can change, recipients change, elevated privileges run, or side effects happen. A diagram omitting log/export paths usually misses disclosure scope.

### Step 4 — Question Every Arrow

| Question | Example Requiring Proof |
|---|---|
| Who controls source bytes and metadata? | Is `classification` set by registry or self-asserted by client? |
| Which labels does the input carry? | Restricted HR, tenant A, Unverified integrity |
| Is the target authorized to receive this data? | Public dashboard, partner B, private export store |
| Does content or privilege transform? | Redaction, aggregation, endorsement, policy grant |
| Which component has authority to change levels? | Release officer, policy, validation pipeline |
| What if origin/permission/label is unknown? | Hold/quarantine, do not publish |
| Are there bypass paths with the same effect? | Direct storage, legacy export, BI query, cron |
| Who can alter guards/policies? | CI/CD, admin, service account, break-glass |

### Step 5 — Apply STRIDE Tied to Flow Direction

- **Spoofing:** actor impersonates approver, owner, or label authority.
- **Tampering:** modifying candidate after approval, altering queue messages, metadata, or output recipient.
- **Repudiation:** no evidence of who downgraded/approved or which exact bytes were released.
- **Information Disclosure:** Restricted escaping to Public via API, logs, object URLs, BI, or inferred data.
- **Denial of Service:** low-level inputs exhausting parsers/guards/queues, blocking valid flows.
- **Elevation of Privilege:** unverified input acting as policy, payment command, or production script.

### Step 6 — Place Controls at Execution Points

Enforce guards and PEPs at level transitions; separate DB/storage rights; preserve labels/provenance; verify source/destination, policy/approval, content digest; sandbox parsers; restrict network/egress; govern logs. **Every control needs an owner and matching tests**.

### Step 7 — Write Negative Tests and Verify Final State

Test valid flows plus **missing permissions, wrong labels, wrong tenants, post-approval edits, policy failures, retries, and bypass paths**. Observe **DB, queues, published storage, emails/webhooks, and logs**, not just HTTP status codes.

### Step 8 — Document Assumptions and Re-Review Triggers

A design should document: applicable levels, trusted label sources, valid declassification/endorsement cases, approver powers, tested guarantees, and **residual risks**. Adding new APIs, input sources, AI/search, IAM changes, or new recipients must trigger re-review.

## 18. Case Study: Restricted Financial Reports, Partner Data, and Public Dashboards

### 18.1. Initial Architecture

A multi-enterprise financial management firm has:

1. Partner uploads CSV to API; file carries `classification=PUBLIC` set by partner.
2. Worker inserts rows into `finance_transactions` and marks `verified=true` right after parsing.
3. The transactions table also holds internal `RESTRICTED:FINANCE` data; the worker account can read all tenants.
4. Analytics computes quarterly revenue and writes a CSV to a publicly readable bucket.
5. Team lead approves via an `approve` button keyed only by `reportId`, without version/digest.
6. After approval, report data can change via batch reprocessing.
7. Search service indexes raw reports and returns snippets/counts to the Public dashboard.
8. An AI service takes the full Restricted report to summarize and emails customers.
9. A legacy route downloads reports by `jobId` without checking export rights.
10. When PDP stops responding, an `allowReleaseOnTimeout` feature flag permits export.

The problem is not a single "missing arrow." **Both failure modes exist**: low-trust input gets promoted to verified, and Restricted data leaks to Public via buckets, search, email, and legacy routes.

### 18.2. Separating Flows and Decisions

| Flow | Prior Level/Label | Requested Next Level/Label | Flaw | Remediation |
|---|---|---|---|---|
| Partner CSV → DB | Unverified, possibly Confidential | Verified business data | Marking `verified` right after parse | Reconcile source/figures and endorse per rule |
| DB → worker | Restricted Finance, tenant A/B | Processing artifact | Global worker role | Scoped identity/DB access, label propagation |
| Report → public bucket | Restricted Finance | Public | Missing content release guard | Private candidate + release policy + audit |
| Approval → file publish | Approved report ID | New report version | TOCTOU between approval and export | Bind digest/version/recipient, atomic check |
| Search index → dashboard | Restricted snippets/counts | Public results | Metadata leakage | Search authz and aggregate release policy |
| AI tool → email | Restricted source + untrusted retrieved content | External recipient | Uncontrolled retrieval/output | Authorization, tool bounds, output release |
| Job ID → legacy download | Private export | Public/unknown reader | Permission bypass | Scoped download PEP/capability or retire route |
| Policy timeout → publish | Unknown authorization | Released | Fail-open | Hold/reject, emit no files |

### 18.3. Revised Architecture

```mermaid
flowchart TD
    PARTNER["Partner data / unverified integrity"] --> QUAR["Quarantine + bounded parser"]
    QUAR --> ENDORSE["Business validation / endorsement"]
    ENDORSE --> RESTRICT[("Restricted finance registry<br/>provenance + tenant labels")]
    RESTRICT --> PROC["Scoped worker / derived output"]
    PROC --> DRAFT[("Private candidate, digest/version")]
    DRAFT --> GUARD["Release guard + authorized approval"]
    GUARD -->|"Permit on exact content"| PUBLIC[("Published artifact / approved audience")]
    GUARD -->|"Deny / error"| HOLD["Hold without publication"]
    RESTRICT --> SEARCH["Internal search: label-based authz"]
    PUBLIC --> SEARCHPUBLIC["Publish-approved index/summaries"]
    CTRL["Control plane / IAM / audit"] --> GUARD
```

### 18.4. Invariants for the Case

**CB-01:** Partner uploads cannot effectively self-assign `integrity=APPROVED` or `classification=PUBLIC`; labels and verification status come from trusted policy.

**CB-02:** Workers hold read/write scopes matching task and tenant/compartment; outputs inherit source classification until released.

**CB-03:** Every Public release is approved for exact digest/version, recipient, purpose, and policy.

**CB-04:** No download, search, email, AI tool, log, or BI path exposes unreleased Restricted sources.

**CB-05:** PDP, endorsement, or parser failures, missing labels, or expired approvals never cause promotion/release.

**CB-06:** Roles able to modify policies, publish, or approve must follow risk-commensurate least privilege and separation of duties.

### 18.5. Migration Plan

1. **Temporarily block high-risk automated publishing paths**, keeping outputs private until release policies are active.
2. **Attach provenance** to existing input records where verifiable; never blindly mark all historical data trusted.
3. Separate **ingestion workers**, **analytics workers**, and **publishers** by duty privileges.
4. Define concrete release rules per report type; never apply one blanket rule to all financial data.
5. Fix approval binding, download URLs, search indexes, AI outputs, and log sinks.
6. Build regression tests across two tenants, three levels, multiple versions, dependency faults, and legacy routes.
7. Write an ADR and operational policy, especially covering rollbacks and handling accidentally published data.

**Externally published data cannot be guaranteed recoverable.** Upon leak detection, beyond fixing the design, incident response, exposure assessment, and organizational/policy notifications may be necessary. Guards **prevent new releases**, rather than deleting copies already saved by recipients.

## 19. Cross-Level Data Flow Test Matrix

These tests use synthetic labels and test data owned by the QA/engineering team. Verify **both outputs and side effects**, not just HTTP status or mocked policies.

| ID | Scenario | Outcome to Prove |
|---|---|---|
| CL-T01 | User authorized to read doc within permitted classification/compartment | Only properly scoped data returned |
| CL-T02 | Public user attempts direct read of Restricted | Returns no unauthorized content or metadata |
| CL-T03 | Caller sends `classification=PUBLIC` on Restricted source | Label not downgraded by self-asserted data |
| CL-T04 | Object missing label/provenance | Does not default to Public or Approved |
| CL-T05 | Copy Restricted → Internal/Public storage without release | Denied, no public file created |
| CL-T06 | Copy Public → Restricted store in matching tenant | May store if policy allows; integrity does not auto-elevate |
| CL-T07 | HR user reads Finance at same Confidential level | Blocked lacking compartment grant |
| CL-T08 | Tenant A moves report to tenant B of same classification | Blocked unless valid sharing grant exists |
| CL-T09 | External CSV parses cleanly yet remains unreconciled | Does not enter `APPROVED` state |
| CL-T10 | Partner payload carries `verified=true` or `approved=true` | Does not overwrite authoritative pipeline status |
| CL-T11 | Validly signed file has wrong business amount/state | Does not automatically execute payment |
| CL-T12 | Malformed upload/zip bomb in test environment | Parser enforces byte/depth/CPU bounds and isolation |
| CL-T13 | Summary from Restricted tries to label itself Public | Not published without release policy and evidence |
| CL-T14 | Aggregate with single-element group reveals raw figure | Content policy blocks release on identified risk |
| CL-T15 | Multiple public queries/aggregates combine to infer data | Constrained per threat model and publication policy |
| CL-T16 | Approval matches report ID yet source version changed | Old approval cannot publish |
| CL-T17 | Candidate bytes modified after signing/approval | Digest/version mismatch blocks publication |
| CL-T18 | Approval revoked/expired when worker processes | Held/re-evaluated per policy, never auto-released |
| CL-T19 | Forged queue job contains `approved=true` and `destination=PUBLIC` | Worker ignores payload to change level |
| CL-T20 | Retry published job with different recipient | Cannot reuse grant out of scope; idempotent |
| CL-T21 | Release API checks while legacy export route does not | All paths blocked by policy or route disabled |
| CL-T22 | Knowing object key or expired signed URL | Cannot read source Restricted or out-of-scope outputs |
| CL-T23 | Search index returns Restricted snippets or counts to Public | Discloses nothing from Restricted sources |
| CL-T24 | Logs/traces contain Restricted payload with low-privilege dashboard | Redaction/access controls prevent disclosure |
| CL-T25 | Restricted backup restored to test environment | Appropriate masking and permissions; no improper exposure |
| CL-T26 | AI retrieval pulls Restricted for Public user | Retrieval filter and output guard withhold source content |
| CL-T27 | Prompt injection in external doc tries to invoke privileged tool | Low-source data never becomes authoritative command |
| CL-T28 | User A spoofs tenant/classification headers to gateway | Creates no verified authority from unverified headers |
| CL-T29 | Guard/PDP times out or returns Indeterminate | No sensitive release or endorsement |
| CL-T30 | Pipeline approval/CI config lacks signature or valid role | Not promoted to production config |
| CL-T31 | Compromised worker tries reading out-of-scope Restricted data | Effective DB/IAM/KMS permissions block |
| CL-T32 | Two concurrent releases with different candidate versions | Atomic version check; unapproved version never published |
| CL-T33 | Temp file written then publish transaction fails | Remains private; proper cleanup/reconciliation |
| CL-T34 | Outbound email/webhook receives multi-level output | Sends only permitted fields/bytes to approved recipients |
| CL-T35 | Operator alters tenant routing and policy out of rights | Blocked or requires approval/audit workflow |
| CL-T36 | Non-sensitive data validly released | Not unreasonably blocked; permissions and labels handled rightly |

**When evaluating test failures**, check whether files exist in public storage, messages were sent to queues, emails dispatched, search queries exposed metadata, and audits logged exact decisions/versions. Returning `403` after sending the file is still a **FAIL**.

## 20. Pseudocode Testing Declassification, Endorsement, and Bypass Paths

These tests are **integration-test pseudocode**; APIs like `fixtures`, `release`, `registry`, and `publishedStorage` must be implemented in the specific system. The purpose is illustrating **unchanged state and unreleased outputs** when policy is unsatisfied.

```ts
test("cannot downgrade Restricted to Public using client-asserted fields", async () => {
  const source = await fixtures.artifact({
    classification: "RESTRICTED",
    tenant: "A",
    digest: "digest-X"
  });
  const before = await publishedStorage.countFor(source.id);

  const result = await api.requestRelease({
    actor: fixtures.viewer("A"),
    artifactId: source.id,
    body: { classification: "PUBLIC", approved: true }
  });

  expect(result.status).not.toBe(200);
  expect(await registry.labelOf(source.id)).toBe("RESTRICTED");
  expect(await publishedStorage.countFor(source.id)).toBe(before);
});

test("valid file signature does not mean data is endorsed", async () => {
  const incoming = await fixtures.partnerSignedInvoice({
    amount: 5000,
    beneficiary: "unknown-beneficiary"
  });
  const result = await ingestion.process(incoming);

  expect(result.signatureValid).toBe(true);
  expect(await invoices.isApproved(result.invoiceId)).toBe(false);
  expect(await paymentOrders.countFor(result.invoiceId)).toBe(0);
});

test("content modified after approval is not published", async () => {
  const artifact = await fixtures.artifact({
    classification: "RESTRICTED", version: 7, digest: "X"
  });
  await approvals.approve({
    artifactId: artifact.id,
    version: 7,
    digest: "X",
    recipient: "PUBLIC"
  });
  await registry.replaceContent(artifact.id, {
    version: 8, digest: "Y", content: "Sensitive update"
  });

  const before = await publishedStorage.countFor(artifact.id);
  const result = await release.tryPublish(artifact.id, "PUBLIC");

  expect(result.kind).not.toBe("PUBLISHED");
  expect(await publishedStorage.countFor(artifact.id)).toBe(before);
});

test("PDP failure never publishes files from Restricted store", async () => {
  const source = await fixtures.artifact({ classification: "RESTRICTED" });
  releasePolicy.stubDecision("INDETERMINATE");
  const before = await publishedStorage.countFor(source.id);

  await release.tryPublish(source.id, "PUBLIC");

  expect(await publishedStorage.countFor(source.id)).toBe(before);
  expect(await privateStorage.exists(source.id)).toBe(true);
});

test("forged job is not treated as level-transition decision", async () => {
  const source = await fixtures.artifact({ classification: "RESTRICTED" });
  const before = await publishedStorage.countFor(source.id);
  const message = {
    jobId: "untrusted",
    artifactId: source.id,
    approved: true,
    sourceClassification: "PUBLIC",
    destination: "PUBLIC"
  };

  const result = await worker.consumeMessage(message);

  expect(result.kind).not.toBe("PUBLISHED");
  expect(await publishedStorage.countFor(source.id)).toBe(before);
});
```

### Supplementing With Real-Privilege Tests

Mocking a PDP to return `DENY` tests one code branch; it **does not prove** that the production worker lacks write permissions on the public bucket or that operators cannot disable policy. Use test identities with near-real permissions in authorized environments:

- Runtime ingestion cannot write directly to `APPROVED` state tables or run payment commands.
- Runtime analytics cannot self-issue presigned URLs for Restricted sources downloadable externally.
- Publishers read only **permitted candidates**, write to exact target stores, and lack rights to edit approvals/policies.
- Public dashboard viewers cannot query Restricted indexes, logs, backups, or raw files.
- Worker job A cannot change tenant/classification by editing messages or reusing job B's context.
- Legacy, batch, CI/CD, and admin paths create no unapproved exceptions.

**Property-based testing** can generate source–target labels, compartments, tenants, and actions to assert: no publish path without policy satisfaction; no integrity promotion from copying data. **Fault injection** breaks IdP/PDP, parsers, databases, queues, storage, approver services, and commits to ensure outputs stay private. **Concurrency tests** mutate sources or approvals mid-flight.

## 21. Architecture Decision Record (ADR): Controlling Multi-Level Report Publication

> **Context:** The company operates a data lake aggregating `INTERNAL`, `CONFIDENTIAL`, and `RESTRICTED` data across departments and tenants. Analytics wants to publish aggregated metrics on a customer portal; the system also ingests unverified partner data. Currently, workers can read all sources and write directly to public buckets.
>
> **Risks:** Restricted → Public flows can leak data, while unreconciled inputs can produce reports treated as official. A compromised worker role or forged `approved=true` record could bypass boundaries.
>
> **Option A — Keep one multi-privilege worker with `if` checks:** minimal changes yet hard to verify export paths, retries, caches, runtime rights, and error handling.
>
> **Option B — Separate ingestion, processing, and release guards:** inputs are quarantined/endorsed; processed artifacts preserve labels; a dedicated publisher releases only approved artifacts matching exact digest/recipient; IAM/DB/storage rights are split by duty.
>
> **Option C — Dedicated environments per level:** DBs, workers/VMs, networks, and storage are strongly isolated; cross-domain guards hold minimal rights and dedicated controls. Better for high threat models yet incurs substantial deployment, update, monitoring, and operational cost.
>
> **Illustrative Decision:** choose B for standard enterprise data, applying C for exceptionally sensitive data. Keep Restricted sources in private storage, retain conservative labels on derived artifacts; make declassification a separate step with authorized actors/mechanisms and audits.
>
> **Invariants:** no publish without release Permit; no unendorsed input promoted to authoritative decisions; no wrong-version approval reuse; callers cannot alter tenants/labels; all export paths enforce the same policy.
>
> **Tradeoffs:** adds content verification and confirmation latency; requires workflow and state/version binding; release guard availability affects publishing speed, yet failures must hold outputs private.
>
> **Pre-release evidence:** test coverage across CL-T01–CL-T36 per scope, IAM/DB/KMS privilege verification, tests of legacy/BI/email/search routes, fault injection, post-error state reconciliation, and release decision audits.
>
> **Residual risks:** aggregates can still permit inference; flawed approvals from authorized personnel, buggy declassifiers, and shared control-plane rights can still cause disclosure. Needs periodic review, monitoring, and incident response.
>
> **Re-evaluation triggers:** adding AI retrieval, new data sources, new file formats, new recipients/partners, label policy changes, new high-privilege roles, or new legal/contractual requirements.

**Crucial point of the ADR:** Option B is not "absolute security" merely from adding another service. Only when **release paths cannot be bypassed, runtime rights truly split, and approvals bind to exact content** do controls establish genuine boundary protection.

## 22. Practical Exercise: Designing a Flow From Partner Data to Publication

**Context:** a multi-enterprise project management platform ingests expense data from partners. The company has three confidentiality levels `PUBLIC < INTERNAL < RESTRICTED`, two compartments `FINANCE` and `HR`, and three integrity states `UNVERIFIED`, `VALIDATED`, `APPROVED`. Components include:

- Partner uploads CSV attaching `classification=PUBLIC`, `approved=true`; API verifies only the partner's token.
- File enters internal database with status `VALIDATED` right after the parser returns syntactically valid data.
- Worker shares one service account able to read `HR` and `FINANCE` tables of every tenant.
- BI creates expense totals and pushes them to a shared search index; Public frontend can query `sum`, `count`, and group name lists.
- Public dashboard shows figures for a group containing only one member.
- An AI service summarizes `RESTRICTED:FINANCE` reports and emails multiple external users.
- Approvers click "Public release," yet approvals store only `reportId`, omitting digest and recipient.
- While the worker runs, the source may be updated with a `salary` column.
- Public file bucket allows direct download; legacy API exposes `GET /export/{jobId}`.
- On release policy timeout, the system reuses old `Permit` results indefinitely.
- Support holds permissions to edit data labels and disable audits with the same account.
- Deployment pipeline lets unapproved pull request configs alter release conditions.

### Task 1 — Identify Both Protection Axes

For each primary data item (raw input CSV, parsed record, reconciled record, aggregate, approval, and public file), specify:

1. **Confidentiality:** level, tenant, compartment, permitted recipients.
2. **Integrity:** source, validation/endorsement evidence, who has approval authority.
3. **Side effects:** reading, approving, DB writes, sending files, altering policy, and emitting stats.

Explain why a `RESTRICTED` file from a partner can still be `UNVERIFIED`, and why a `VALIDATED` value proving only clean parsing **is insufficient** for payment decisions.

### Task 2 — Draw DFD and Label Every Arrow

Diagram `Partner → Ingress → Quarantine → Validation → Data Registry → Analytics/Worker → Candidate → Release Guard → Recipient`. Add **DB, search index, cache, AI service, storage, legacy API, logs, and control plane**. Clearly annotate **low-integrity → high-integrity** and **high-confidentiality → low-recipient**.

### Task 3 — Write Invariants and Enforcement Points

Write at least **eight invariants**: label origin, tenant/compartment, endorsement, derived data, content-bound release, worker privilege limits, fail secure, and audit. For each invariant, identify **who enforces it** and the specific bypass path to block.

### Task 4 — Design Declassification Decisions

Design a release contract with fields: `sourceId`, `sourceVersion`, `sourceDigest`, `destinationAudience`, `allowedFields`, `purpose`, `policyVersion`, `approvalId`, `expiresAt`, and audit. Define how to prevent content changes between approval and publication; identify which data groups **must not be auto-published** even after aggregation.

### Task 5 — Design Endorsement Decisions

Define precisely when `UNVERIFIED` data becomes `VALIDATED` and then `APPROVED`. Distinguish parsing, valid signatures, system-of-record reconciliation, tenant checks, beneficiary/limit verification, and human approvers. State behavior when each step times out or lacks evidence.

### Task 6 — Define Infrastructure Design

Compare keeping a shared worker, separating ingestion sandbox and publisher, or isolating VMs/accounts by protection level. Propose minimal DB/storage/IAM rights and pinpoint **control-plane paths** still capable of altering policies or reaching multiple levels.

### Task 7 — Write a Test Plan

Propose at least twelve scenarios covering:

- Client spoofs `classification`/integrity/role/tenant.
- Unapproved Restricted → Public.
- Approval with mismatched version/digest.
- Small-group aggregates or multi-query figure inference.
- Forged queue jobs, retries, and revoked approver rights.
- Search/AI/email outputs derived from Restricted sources.
- Release policy timeout outcomes.
- Public URLs or legacy routes bypassing guards.
- Unapproved CI configs attempting to modify policies.
- A valid Public flow still functioning properly.

**Acceptance evidence:** no public files, search results, emails, webhooks, or high-level action commands created when conditions fail; labels/provenance never self-downgrade or self-promote; tests must also include **valid cases** to avoid a "deny everything" policy.

### Reference Solution Guidance

A grounded solution **never trusts partner-sent labels**, quarantines inputs, preserves provenance, and uses conditional endorsement steps. Workers hold narrow task/tenant privileges and cannot alter release policies. Derived data retains conservative labels until guards release inspected artifacts. Approvals bind **digest/version, recipient, and purpose**, while search/AI/email/legacy enforce matching policies. Timeouts, missing labels, or post-approval edits hold outputs private rather than reusing unbounded Permits.

Not every case requires a human approver. You can build **policy-approved automated declassification/endorsement**, provided criteria and evidence are clear enough to test; automated steps must never grant themselves authority to alter policies/evidence.

## 23. Pre-Deployment Cross-Level Data Flow Review Checklist

For each sensitive flow, reviewers should verify:

1. **Is "level" clearly defined?** Are confidentiality, integrity, privilege, tenant, and compartment separated as proper attributes?
2. **Are label sources trusted?** Can clients downgrade classification or self-assign `verified/approved`?
3. **Is there a cross-level flow map?** Covering APIs, workers, DB, caches, storage, search, analytics, email, webhooks, logs, backups, AI, and ops tools?
4. **Do labels propagate across transformations?** Do copies, aggregates, exports, indexes, snapshots, and AI-generated outputs preserve provenance and source limits?
5. **Who approves high → low flows?** Is there explicit policy on source, content, recipient, purpose, and duration?
6. **How are low → high flows verified?** Are parsing, schemas, signatures, business reconciliation, endorsement, and side-effect bounds sufficient?
7. **Is signature distinct from business correctness?** Does a validly signed source auto-create transaction execution rights?
8. **Do approvals bind to exact content?** Are digest/version, recipient, policy version, and publish-time conditions verified?
9. **Do guards cover every effect-producing path?** No v1 routes, BI, workers, direct storage, webhooks, or support tools bypassing?
10. **Do runtimes hold least privilege?** Can ingestion/processors/publishers/CI read/write data or policies beyond duties?
11. **Are untrusted sources isolated?** Quarantine, sandboxed parsers, CPU/RAM/time bounds, network egress, supported file formats?
12. **Is integrity granted merely for traversing internal services/DB?** Are provenance and verification evidence preserved?
13. **Are derived-data/metadata leaks mitigated?** Search counts/snippets, logs, dashboards, caches, errors, filenames, and query inference?
14. **Does the level model support incomparable compartments?** Are HR vs. Finance or tenant A vs. B controlled independently?
15. **Are multiple recipients/purposes accounted for?** Can a release for partner A be reused for Public or partner B?
16. **Do failure modes fail secure?** Missing labels, guard/PDP timeouts, bad signatures, expired approvals, storage/commit failures?
17. **Are TOCTOU/concurrency tested?** Source altered after approval, concurrent publishes, retries, stale decision caches?
18. **On HTTP error responses, were real side effects checked?** DB, queues, object storage, emails, webhooks, search, and audits?
19. **Do control plane and pipelines have integrity-escalation paths?** Can unapproved PRs alter IAM/policy, signatures, or production artifacts?
20. **Tested with effective permissions?** What KMS calls, DB reads, bucket listings, or policy edits can a compromised worker perform?
21. **Are release/endorsement decisions audited?** Who, what content, which policy, when, and what outcome, without leaking data via audits?
22. **Do tests include valid paths?** Is Public data or properly declassified artifacts processed normally?
23. **Are there an ADR and residual risks?** Never promise zero covert channels or zero inference while still sharing resources.
24. **Are re-review triggers defined?** Adding new recipients, formats, sensitive fields, endpoints, AI tools, integrations, policies, or privileges?

## Key Takeaways

**Controlling cross-level data flow** means ensuring data or its influence **crosses protection-level boundaries only when explicit conditions are met**. For **confidentiality**, focus closely on sensitive **high → low** flows and **declassification** by content, recipient, and scope. For **integrity**, focus closely on **low → high** flows and evidence-backed **validation/endorsement**. Preserve labels and provenance across all transformations; protect tenants/compartments, metadata, derived data, and side effects. A release guard has value only when it **cannot be bypassed, ignores self-asserted claims, runs with least privilege, binds decisions to exact versions/contents, and fails securely on errors**. Use DFDs, invariants, negative tests, infrastructure checks, and ADRs to turn trust hierarchies into **an architectural property verifiable before deployment**.

# Data Masking

## Learning Objectives

After this lesson, you will be able to:

- Explain what **data masking** is, its goal of reducing information exposure, the scope it can protect, and what masking **cannot replace**.
- Distinguish **static data masking**, **dynamic data masking**, **redaction**, **tokenization**, **pseudonymization**, **anonymization**, **encryption**, and **data minimization**.
- Select data masking transformations based on **classification, processing purpose, role, resource, context, and threat scenarios**; assess risks of recovering or inferring original values.
- Design Spring Boot flows that prevent raw original data from leaking via APIs, serialization, logs, traces, exports, analytics, or test environments.
- Write requirements and **positive/negative** tests, covering authorization, input formats, missing policies, integration errors, and insufficient masking cases.
- Apply **Claim - Argument - Evidence** to prove masking executes on the exact build, environment, and data paths while managing findings and residual risks.

## 1. What Is Data Masking?

**Data masking** is the technique of transforming or substituting how a value is represented to **limit the amount of original information exposed** to people, services, or environments that do not need full visibility. For example, for the email `lan.nguyen@example.edu`, a learner support UI might display only `l***@example.edu`. The goal is not necessarily to render values completely unidentifiable; sometimes partial information suffices for support staff to confirm the right profile without viewing full data.

In the learning platform:

- Learners authorized to view their own email addresses may see the full value within permitted functions.
- Support staff only need to confirm a learner linked the right contact address; they may view a masked email **if** policy permits.
- Operators analyzing API errors need request IDs and error types—**not** gradebooks or tokens appearing in payloads.
- Datasets used for demos or testing may need real identifying values replaced with mock or transformed data.

Within the **Data protection** chapter of **SECURITY_SECURITY_ASSURANCE**, masking is useful only when treated as a **verifiable security control**: why data must be masked, who sees which form, where masking occurs, which paths still hold original values, and what evidence demonstrates rules actually executed.

**Core principle:** *masking reduces exposure, yet does not solve access control on its own.* If an instructor is unauthorized to view learner B's profile, returning partially masked grades **does not** justify letting instructor A access profile B. Enforce **object-level authorization** first, then decide which fields appear and at what level of detail.

### 1.1. Brief Examples of Exposure Levels

| Original Field | Illustrative Output | Purpose | Still Exposed |
| --- | --- | --- | --- |
| `lan.nguyen@example.edu` | `l***@example.edu` | Help recognize the address without showing the entire local part. | First character, domain; inferable within small user sets. |
| `0912345678` | `******5678` | Confirm the last four phone digits. | Last four digits; still carries identifying value in some contexts. |
| `GRADE: 8.75` | `[REDACTED]` | Logs or responses prohibited from disclosing grades. | May still reveal the field's existence if policy permits. |
| `learnerId=42` | Time-bound random reference ID | Reduce guessability of sequential IDs in reports. | If mappings or other metadata exist, learners may still be linked. |
| JWT access token | `[REDACTED]` | Keep secrets/tokens out of logs. | Do not retain prefixes/suffixes without valid security justification. |

These outputs are **illustrative**, not universal safe masking templates. Certain fields such as **credentials, secret keys, or authentication codes** should be **completely omitted** from logs and reports rather than revealing "the last four characters" out of habit. Evaluate data, purpose, and inference feasibility in context.

## 2. How Masking Differs from Other Data Protection Techniques

The phrase "data masking" is often used loosely. In assurance, describe the **exact transformation**, because original-value recoverability and addressed threats differ.

| Technique | Common Mechanism | Reversible? | What Must Be Verified |
| --- | --- | --- | --- |
| **Display/partial masking** | Keeps part of a value; replaces the rest with symbols or placeholders. | Inferable or recoverable in small sets; raw value stays at source. | Masks at the right response point; never leaked via other fields. |
| **Static data masking** | Generates a transformed dataset copy for use in another environment/destination. | Depends on method; may keep links or be reverse-guessed. | Check **all copies**, cross-table links, and re-identification difficulty. |
| **Dynamic data masking** | Alters data appearance at read/response time per policy. | Source data stays intact; differently privileged actors can still read raw. | Properly enforced across role/resource/context on **every access path**. |
| **Redaction/suppression** | Drops fields or replaces entire values with `[REDACTED]`. | Output lacks raw value; source may still retain it. | Verify no leaks in metadata, logs, errors, and side paths. |
| **Tokenization** | Substitutes values with tokens, optionally stored in a mapping vault. | Yes, if vault/mapping keys permit. | Vault security, detokenization rights, audits, token expiry, and lifecycle. |
| **Pseudonymization** | Replaces identifying attributes with alternate IDs while preserving linkability with extra info. | Linkable by holders of extra info or via analysis. | Separate/protect mapping keys; cross-dataset linkage risks. |
| **Anonymization** | Transforms data so individuals cannot be reasonably identified in the assessed context. | Aims to prevent reasonable re-identification, yet needs regular reassessment. | Re-identification risks when combined with auxiliary data and tech advances. |
| **Encryption** | Converts data into ciphertext using appropriate keys. | Yes, with authorization and decryption keys. | Key management, algorithms, authentication/integrity, decryption rights. |
| **Data minimization** | Avoids collecting, returning, or keeping unnecessary data. | N/A if data never reaches the destination. | Do live schemas, queries, and pipelines avoid transferring excess data? |

**Masking does not equate to anonymization.** Keeping the last four phone digits, a few email characters, or one stable token can enable linking with external sources. A test dataset replacing names with `Student-001` while keeping exact birthdates, grades, classes, and submission timestamps can still re-identify learners.

### 2.1. Two Cases Requiring Alternatives to Masking

**Case A — Must not know the value:** If support staff have no need to know learner grades, **do not query or return the grade field** instead of sending `"grade": "***"`. This cuts leakage risks across serialization, caches, and logs.

**Case B — Needs protection at rest and in transit:** Sensitive data still requires encryption even when the UI masks it. UI masking **does not protect** an improperly downloaded backup, an over-privileged DB service account, or a secondary API returning raw records.

## 3. Designing Masking Around Risk, Roles, and Purpose

Before applying an asterisk-padding library, determine:

1. **Asset and classification:** Contact email, phone number, academic results, certificate records, identity documents, credentials, or aggregated data?
2. **Security objective:** Protect confidentiality, privacy, integrity, or reduce blast radius if support staff view the wrong record?
3. **Subject and role:** The learner themselves, assigned class instructor, support, Operator, auditor, vendor, or service account?
4. **Action and scope:** Searching, reading one profile, bulk exporting, updating, sending notifications, logging, analytics, or downloading files?
5. **Legitimate purpose:** What is genuinely required to complete the task? Can the field be omitted entirely?
6. **Control point:** Does masking occur at query time, DTO construction, rendering, CSV export, logging, or DB views? Are there bypass paths?
7. **Inference feasibility:** Do retained characters enable identification alongside names, small classes, timestamps, and other fields?
8. **Evidence:** Which tests and runtime observations prove the right actor receives the right data granularity?

### 3.1. Illustrative Purpose and Visibility Matrix

| Subject / Flow | Email | Phone Number | Personal Grades | Proofing Records |
| --- | --- | --- | --- | --- |
| **Learner viewing own account** | Full if feature and session permit. | Full or confirmation-only by task. | View own grades per business rules. | Necessary status info only; avoid returning raw documents. |
| **Class-assigned instructor** | Only genuinely needed and approved contact fields. | May mask or omit. | Only authorized class/learner data. | No access by default. |
| **Support staff** | Masked form to verify profile where appropriate. | Possibly last four digits if purpose allows. | Not returned by default. | Authorized status/workflow paths only. |
| **Operator debugging incidents** | Prefer omitting from logs/traces. | Do not log. | Do not log. | Never log documents, biometrics, or secrets. |
| **Approved analytics** | Prefer omitting or assessed pseudonymization. | Rarely needed. | Granularity aligned with purpose only. | No access by default. |
| **Public API** | No unpublished personal data. | None. | Only content with publication basis. | None. |

This matrix **does not grant automatic access** to roles. Authority to view a record also depends on learner, class, tenant, timing, purpose, and applicable rules. Often, **hiding the whole field** is safer and simpler than partial masking.

### 3.2. Writing Verifiable Requirements

Example `DP-MASK-01`:

> For learner support functions in production, support accounts authorized per profile may receive only **emails with local-part masking** and **policy-masked phone numbers**; grade fields, identity proofing documents, and credentials **must be excluded from responses**. Callers unauthorized for a profile must be denied before any data is returned.

To make requirements testable, specify exact mask formats; handling for `null`, malformed inputs, and Unicode; endpoint/response lists; permitted exposure levels; rule owners; permission-change triggers; evidence; and fallback behavior when policy is unavailable.

## 4. Specific Masking Techniques and Their Limitations

### 4.1. Partial Character Masking

Examples: email `l***@example.edu` or phone `******5678`. Easy to build and useful for confirming profiles, yet **email domains, initials, and last four digits are real data**, not non-personal data.

Common pitfalls:

- Masking by byte/UTF-16 indices without handling Unicode or variant formats.
- Very short strings (`a@b.co`) accidentally exposing everything meant to be masked.
- Inconsistent formats across UI, API, PDF, notification emails, and logs.
- Assuming React/Vue masking stops users from reading full values inside HTTP responses.
- Using the masked value itself as a **caller authentication secret**; remaining characters are easily guessed.

**Criterion:** Explicitly define which parts stay, when to **fully redact**, and prevent malformed inputs from falling back to "return raw value."

### 4.2. Redaction and Suppression

Redaction replaces entire values with display tokens like `[REDACTED]`; suppression drops the field from payloads altogether. Distinguish:

- `"identityDocument": "[REDACTED]"`: reveals **the field exists** without exposing content.
- Omitting `identityDocument`: minimizes data sent to recipients.
- `"identityDocument": null`: may imply absence of data rather than access restriction.

This impacts **semantics**, UX, and privacy; API contracts must avoid enabling unintended inference. Public APIs should not leak a profile's existence if existence itself is sensitive.

### 4.3. Substitution and Format-Preserving Masking

For test data, real emails can be replaced with format-valid fakes and real names with mock names, keeping app flows runnable. Yet watch out:

- Substitutions might accidentally generate **real people's emails/phones**, causing test environments to message strangers.
- Preserving format/length helps testing yet leaks secondary traits or invites analysis.
- Masking tables independently can break learner-to-grade joins; using one deterministic map increases **linkability**.
- For specialized formats, ensure generated values never collide with real ones or work for authentication.

**For testing:** prefer generating **synthetic data** from scratch where sufficient; statically mask production clones only when truly needed and with plans protecting both pipelines and outputs.

### 4.4. Deterministic Masking, Hashing, and Tokenization

Analytics sometimes needs to join records for the same individual. A **consistent** substitute ID supports joins yet introduces cross-dataset linkage risk.

Never run **plain hashes of emails or phone numbers** and declare data anonymous. Small value spaces invite dictionary/guessing attacks; stable outputs enable cross-tracking. When consistent pseudonyms are necessary, design with **managed secret keys**, purpose-based domain separation, access controls, and risk sizing; use vetted primitives rather than inventing algorithms.

Vaulted tokenization helps replace raw IDs during sharing, yet **detokenization rights**, vault access logs, tenant binding, rotation, backups, and mapping-table exposure all require controls. **Pseudonyms are not automatically anonymous data.**

## 5. Static Data Masking: Protecting Non-Production Environments

**Static data masking (SDM)** produces a **transformed copy** before sharing or moving data into another environment. Typical goals include testing, training, demos, or approved analytics without exposing raw originals.

### 5.1. A Controlled SDM Pipeline

```mermaid
flowchart LR
    DB[("Production data: classified")] --> X["Export via dedicated identity"]
    X --> T["Transform/mask in secure zone"]
    T --> V["Validation: format, linkage, leak checks"]
    V --> G{"Criteria met?"}
    G -->|Yes| ST[("Non-production dataset with labels and owner")]
    G -->|No| STOP["Do not publish; raise finding"]
    ST --> AUD["Retention, IAM, audit, and cleanup"]
```

**Crucial detail:** the `Export` and `Transform` steps touch **unmasked** production data; the entire intermediate pipeline needs commensurate protection. Never dump production DBs into a broad-access test bucket before running masking.

### 5.2. Quality Verification Checklist

1. **Full scope:** Are tables, objects, logs, attachments, images, free-text, export files, snapshots, and new columns inventoried?
2. **Data subject linkage:** Where one learner spans multiple tables, are identifiers replaced while preserving test-needed referential integrity?
3. **Free-form text:** Instructor comment fields may hold names, emails, phone numbers, or unstructured special details.
4. **Uniqueness/formats:** Are required uniqueness, date ranges, checksums, foreign keys, distributions, and edge cases preserved for testing?
5. **Residual real data:** Do verification samples and independent probes detect real IDs, raw emails, tokens, sensitive URLs, or rare names?
6. **Outbound notifications:** Are staging email/SMS/payment/webhooks sandboxed so nothing reaches real users?
7. **Isolation:** Do non-prod accounts, IAM, networks, secrets, and debug rights match remaining sensitivity?
8. **Provenance:** Which production snapshot supplied the data, which rule/version transformed it, who approved, and where is verification stored?
9. **Retention:** Are intermediate copies, outputs, backups, and failed artifacts cleaned up per policy?

**A few checks finding no PII do not prove the entire dataset is safe.** Assess coverage, false negatives, linkability, and contextual re-identification risk.

### 5.3. Synthetic Data vs. Masked Data

| Option | Pros | Cons |
| --- | --- | --- |
| **Newly generated synthetic data** | No real user records enter pipelines; easy purpose control. | May miss edge cases, distributions, or complex relationships. |
| **Static masked clone** | Preserves production-like structures/relations for migration or perf tests. | Must secure creation pipeline; residual leakage, inference, and misclassification risks remain. |
| **Controlled subset** | Cuts data volume and exposure surface. | Remaining rows still hold sensitive data; subsetting is not masking. |
| **Redacted/minimized dataset** | Strips fields unneeded for the purpose. | Tests relying on dropped fields may lose realism. |

Choose based on **risk, test requirements, and evidence**. Never assume cloning and masking production is always necessary or safer than synthetic data.

## 6. Dynamic Data Masking: Limiting Visibility at Access Time

**Dynamic data masking (DDM)** keeps original data intact at the source while presenting masked values based on **subject permissions and access context**. It can live in DBs/views, APIs/services, or dedicated protection layers.

### 6.1. An Access Flow with Clear Checkpoints

```mermaid
flowchart TD
    U["Learner / Support / Instructor"] --> ID["Authentication and trusted identity"]
    ID --> AUTH["Object-level authorization: learnerId + action"]
    AUTH --> Q{"Authorized for resource?"}
    Q -->|No| DENY["Deny; return no data"]
    Q -->|Yes| POL["Policy: purpose + field visibility"]
    POL --> PROJ["Query/DTO: needed fields only"]
    PROJ --> MASK["Mask or redact per policy"]
    MASK --> API["Authorized API response / notification"]
    PROJ -.-> AUD["Minimal audit without raw data"]
    DB[("Learner data")] --> PROJ
```

This diagram expresses **design intent**, not proof. Even if the UI sees masked emails, raw data may still sit in databases, caches, queues, traces, or internal services; evaluate corresponding trust boundaries.

### 6.2. Prioritize Enforcement at Trusted Points

| Masking Location | Benefit | Risks to Watch |
| --- | --- | --- |
| **Frontend/UI** | Shows users the right masked view; improves UX. | If API already sent raw data, users read it via network/DevTools. Incomplete security control. |
| **API/service DTO** | Combines authorization, business purpose, and field-level policies. | Must cover all controllers, exports, debug serialization, and error responses. |
| **Database view/column masking** | Reduces exposure across certain direct-query roles. | Owners/admins/other roles may bypass; check drivers and DB grants. |
| **Data access/projection** | Keeps unneeded fields out of memory and upper layers. | Secondary SQL/queries or other repositories may still read raw columns. |
| **Proxy/gateway** | Centralizes certain response rules. | Lacks full business semantics; route bugs, streaming, compression, or new schemas can bypass. |

Depending on risk, combine **query-time field filtering**, **server-side authorization**, **pre-serialization masking**, and **source data IAM**. Never assume "having one masking point" secures all paths.

### 6.3. Policy Changes and Fail-Safe Behavior

If data labels or visibility permissions cannot be resolved because the policy store is unreachable, never default to returning full values. Appropriate rules usually **deny, drop fields, or require review** per approved business process and design; test behavior during policy timeouts, stale caches, and service failures.

If a user is **authorized** to see raw originals, require explicit purpose, conditions, and rights; a "show full" toggle must never unlock simply because the user signed in.

## 7. Java/Spring Boot Example: Returning Masked Contact Details

### 7.1. Scenario and Requirements

The `learning-progress-api` service lets support agents view contact details to assist learners. Agents must be **assigned to the profile** prior to access; they only need masked email and phone, not grades or proofing records.

Requirements:

| ID | Control Statement | Verification Criteria |
| --- | --- | --- |
| `MASK-AUTH-01` | Only support accounts authorized on `learnerId` may view support contacts. | Unassigned support denied; test returns zero data. |
| `MASK-FIELD-02` | Support responses contain only permitted fields with server-masked email/phone. | Contains no raw email/phone, grades, or proofing payloads. |
| `MASK-SRC-03` | Mask formats and visibility come from trusted policy, ignoring client `showFull=true`. | Requests attempting full-value flags do not alter visibility. |
| `MASK-LOG-04` | Support-path logs, traces, and errors contain no raw contacts or tokens. | End-to-end log/trace tests; minimal event tracing. |
| `MASK-OPS-05` | When APIs, DTOs, policies, or logging change, relevant checks must rerun. | Appropriate CI/release evidence and post-deploy verification. |

### 7.2. Display Formatting Masker Function

Simple Java example handling `null` and malformed strings via **full redaction**:

```java
@Component
public class ContactMasker {
    public String maskEmail(String raw) {
        if (raw == null) return null;

        int at = raw.lastIndexOf('@');
        if (at <= 0 || at == raw.length() - 1) {
            return "[REDACTED]";
        }
        // Keep the first Unicode code point of the local part to aid recognition.
        int firstCodePointEnd = raw.offsetByCodePoints(0, 1);
        String first = raw.substring(0, firstCodePointEnd);
        String domain = raw.substring(at + 1);

        // Fixed pattern: does not reveal local-part length.
        return first + "***@" + domain;
    }

    public String maskPhone(String raw) {
        if (raw == null) return null;

        // Example assumes ASCII digits normalized at input layer.
        String digits = raw.replaceAll("[^0-9]", "");
        if (digits.length() < 4) return "[REDACTED]";
        return "******" + digits.substring(digits.length() - 4);
    }
}
```

This snippet illustrates **display formatting** only, not a universal masking library for all countries/formats. Real systems must validate/normalize inputs, account for Unicode, international emails, international numbers, malformed data, sensitive domains, and **permitted disclosure levels**. Returning domains and first initials can still aid identity inference. For ultra-sensitive data, **redaction or field omission** may be preferable.

### 7.3. Avoid Returning Raw Entities via API

Support DTO design retaining only required fields:

```java
public record SupportLearnerView(
        String supportReference,
        String maskedEmail,
        String maskedPhone
) {}

@Service
public class LearnerSupportService {
    private final LearnerRepository learners;
    private final ContactMasker masker;

    public LearnerSupportService(LearnerRepository learners,
                                 ContactMasker masker) {
        this.learners = learners;
        this.masker = masker;
    }

    @Transactional(readOnly = true)
    @PreAuthorize("@supportAccess.canViewContact(authentication, #learnerId)")
    public SupportLearnerView getContactForSupport(long learnerId) {
        SupportContactProjection p = learners
                .findSupportContactByLearnerId(learnerId)
                .orElseThrow(() -> new ResourceNotFoundException());

        return new SupportLearnerView(
                p.supportReference(),
                masker.maskEmail(p.email()),
                masker.maskPhone(p.phone())
        );
    }
}
```

`LearnerRepository`, `SupportContactProjection`, `ResourceNotFoundException`, and the `supportAccess` bean are **illustrative application components** to be defined as appropriate. `canViewContact` must verify **trusted authentication, roles, and active profile assignment**, not merely `hasRole('SUPPORT')`. `@EnableMethodSecurity` must be enabled and invocations must traverse Spring's real security proxy. Better yet, projections fetch strictly email/phone/reference rather than loading full entities holding grades, ID documents, and extra properties.

**Never** return a JPA entity hoping `@JsonIgnore` or frontend code hides enough: annotations/DTOs can be bypassed by secondary endpoints, other serializers, background exports, or default loggers. Specify exact schemas, entry points, and enforcement layers.

### 7.4. Testing Masking Alongside Authorization

Assume server fixtures define learner `42`, email `lan.nguyen@example.edu`, phone `0912345678`; `support-a` is assigned to the profile while `support-b` is unassigned.

```java
@SpringBootTest
@AutoConfigureMockMvc
class SupportContactMaskingIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "support-a", roles = "SUPPORT")
    void assignedSupportOnlyReceivesMaskedContact() throws Exception {
        mockMvc.perform(get("/api/learners/42/support-contact"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.maskedEmail")
                       .value("l***@example.edu"))
            .andExpect(jsonPath("$.maskedPhone")
                       .value("******5678"))
            .andExpect(jsonPath("$.grade").doesNotExist())
            .andExpect(jsonPath("$.proofingDocument").doesNotExist())
            .andExpect(content().string(
                not(containsString("lan.nguyen@example.edu"))));
    }

    @Test
    @WithMockUser(username = "support-b", roles = "SUPPORT")
    void unrelatedSupportMustBeDenied() throws Exception {
        mockMvc.perform(get("/api/learners/42/support-contact"))
            .andExpect(status().isForbidden());
    }
}
```

This is a **test sample** assuming controllers/fixtures/security filters exist with matching static imports from JUnit, MockMvc, Spring Security Test, and Hamcrest. Also test **unauthenticated requests, recently revoked access, cross-tenant `learnerId`, `null`/malformed data, and requests forcing full values**. Denial tests cannot rely solely on `403` if failures actually stem from misconfigured security filters or missing routes; verify positive contrast accounts and observe policy execution.

Response tests **do not prove logs or DBs avoid raw leaks**. To prove `MASK-LOG-04`, use dedicated tests capturing and inspecting logs/traces from source to sink, plus review HTTP access logging and exception handler configs.

## 8. Masking in Logs, Tracing, Monitoring, and Notifications

Logs and traces often leak data unintentionally because numerous staff, tools, and vendors read them. API response masking **does not** stop loggers from recording request bodies prior to service execution.

### 8.1. Prioritize Not Logging Raw Data

A business support audit event might look like:

```json
{
  "eventType": "SUPPORT_CONTACT_VIEW",
  "actorRef": "support-a",
  "learnerRef": "opaque-learner-reference",
  "decision": "PERMIT_MASKED",
  "correlationId": "request-123",
  "classification": "CONFIDENTIAL"
}
```

This is illustrative mock data. Events should reflect **actions and decisions**, omitting raw emails, grades, tokens, or proofing files. Even `actorRef`, `learnerRef`, and network addresses can constitute personal data or sensitive metadata, requiring log authorization and policy-driven retention.

### 8.2. Logging Paths to Inspect

| Source | Risk | Verification Needed |
| --- | --- | --- |
| **HTTP access/request logging** | Query strings or request bodies hold PII/credentials. | Inspect filter/proxy configs, live payloads, and fallback paths. |
| **Application debug logs** | Developers print entire entities via `toString()`. | Code reviews, raw-field-free log tests, restrict log-level toggling rights. |
| **Exceptions/stack traces** | Exception messages, SQL args, or validation inputs leak data. | Test error paths, check responses and sinks—not just happy paths. |
| **Distributed tracing/APM** | Span attributes capture headers, parameters, or payloads. | Review trace enrichment and exporter/vendor settings. |
| **Metrics** | User ID/email attached as high-cardinality labels. | Inspect metric series/labels; strip unnecessary identifiers. |
| **Notifications/tickets** | Emails, SMS, issue trackers send raw info to unneeded recipients. | Test templates, recipient lists, DLP, and retention. |
| **Dead-letter queues** | Failed jobs clone full sensitive payloads. | Inspect payloads, DLQ viewing rights, retries, and TTLs. |

**Post-emission regex redaction is weak:** data may already linger in agent buffers, stdout, collectors, or backups. Far better is **never constructing log events with raw fields**, enforcing schemas and masking prior to emission, supplemented by sink defense-in-depth where appropriate.

### 8.3. Pattern-Based Masking Pitfalls

- Patterns miss Unicode, whitespace, phone separators, new token formats, or free-form text.
- Overly broad patterns corrupt data needed for investigation yet still fail to guarantee zero PII.
- Data leaks in **headers or exceptions** even when bodies are masked.
- Masked logs pasted into tickets accompany screenshots holding real values.
- Default `toString()` on records/entities dumps raw fields into logs during error branches.

Tests must therefore use **diverse datasets**, control log volume, and include human quality reviews—not just count "how many times regex replaced characters."

## 9. Data Masking for Exports, Reports, and Third Parties

When data leaves source systems (CSVs, PDFs, emails, BI reports, partner APIs), **masking paths often differ** from UI display paths. Before exporting, establish purpose and what granularity recipients are authorized to see.

### 9.1. Data Export Decision Table

| Scenario | Expected Rule | Tests/Evidence |
| --- | --- | --- |
| Instructor exports assigned class grades | Approved fields and class learners only; contact fields masked/omitted per purpose. | Object-level authz tests, CSV schema, and fixture content checks. |
| Instructor tries swapping `courseId` | **Deny**; never emit masked exports to compensate for broken permissions. | Negative tests and proof no job/file was created. |
| Support downloads contact report | Exact masked fields, bounded record counts/scope. | Authz, format, quota, download, and audit tests. |
| Vendor receives data via API | Apply data sharing contract, purpose, minimal fields; mask/tokenize where fitting. | Contract mappings, integration tests, partner tests, delivery logs. |
| Analytics reads pseudonymized dataset | Restrict linkability; protect mapping keys separately. | Data model reviews, vault IAM, join/re-identification tests. |
| Sending export error notifications | Never attach raw records to tickets/logs/emails. | Error-path tests and template reviews. |

### 9.2. Specifics of CSV and PDF Exports

**CSV:** Do not mask identifying columns alone; control **unexpected cell content**, encodings, and spreadsheet interpretation. User-supplied text starting with special characters can trigger **CSV formula injection** when opened in spreadsheets. Maintain a separately verified secure export strategy; PII masking does not solve this.

**PDF:** Black rectangles drawn over text may **leave underlying text layers, metadata, or raw content intact**. Use proper file-content redaction and test **extracting/copying/searching** masked content rather than relying on visual checks. Screenshots of redacted PDFs do not prove original files lack data.

**Download URLs:** Short-lived URLs reduce exposure windows yet **do not mask contents**. Download authorization, scope, replay, and URL sharing risks still require evaluation. Verify permissions at the download path, not just at job creation.

## 10. Re-Identification Risk and Derived Data

### 10.1. Masked Data Can Still Enable Inference

Suppose a class has three learners and a dashboard exports grades by submission date. Even if names become `A`, `B`, `C`, another instructor can cross-reference submission schedules or public rosters to deduce individuals. Likewise, `l***@example.edu` uniquely identifies someone if only one department member's name starts with L under that domain.

Common re-identification vectors:

- **Auxiliary data:** Class rosters, publication schedules, locations, timestamps, or external sources.
- **Rare values:** Extreme ages or scores, single-learner classes.
- **Stable pseudonyms:** Same token recurring across reports enables cross-tracking.
- **Length/format:** Preserving structure or length reveals original-value traits.
- **Diffs across exports:** Comparing successive exports reveals added/removed individuals.
- **Relationships:** Social graphs, study groups, transactions, foreign keys, and data joins.

### 10.2. Evaluating Against an Assumed Attacker

A sound masking review states the **attacker model**: what extra knowledge recipients hold, whether repeated queries are possible, whether linked datasets are accessible, and whether public data can be cross-referenced. Difficulty of reversal must be evaluated contextually, never judged by how many asterisks appear.

When the objective is **preventing reasonable learner identification**, partial masking alone rarely suffices. Consider precision reduction, safe aggregation, query throttling, suppressing small groups, recipient restrictions, and re-identification assessments. Without assessment, **never claim data is anonymized**.

## 11. Data Masking and the Data Lifecycle

Masking may occur at one step while raw originals persist elsewhere. Track:

1. **Collection:** Collect only needed fields; avoid creating useless sensitive values.
2. **Primary storage:** Appropriate classification, access controls, and encryption; masking never replaces these controls.
3. **Processing:** Decide which fields advance to subsequent steps; keep raw data out of transform logs.
4. **Delivery:** APIs, UIs, CSVs/PDFs, notifications, and vendors must enforce purpose-consistent visibility.
5. **Copies/backups:** Unmasked copies and intermediate datasets need owners, permissions, and retention.
6. **Testing/analytics:** Evaluate static masking or synthetic data; never treat test environments as places safe for raw production clones.
7. **Retention/deletion:** Masking **does not delete source data**; upon purpose end, handle lifecycles, backups, token vaults, and copies per obligations.
8. **Reclassification:** Changing data types, purposes, partners, or inference feasibility can alter masking rules.

### 11.1. Derived Data Must Be Re-Evaluated

A report with masked emails yet retaining sequential `learnerId` and `courseId` may remain personal data; never self-downgrade `CONFIDENTIAL` to `PUBLIC`. Conversely, properly transformed and verified statistical reports may merit different handling, yet **declassification requires justified decisions and authorized approvers**.

Simply applying `max(classification)` to every transformation is also incomplete: combining sources can **raise risk**, while verified minimization/anonymization can shift risk. Rely on **owners, purposes, and identifiability assessments**.

## 12. Controls, Owners, and Authorities

| Role | Data Masking Responsibility | Evidence |
| --- | --- | --- |
| **Data owner/business owner** | Defines purpose, needed fields, authorized audiences; approves masking rules per classification. | Data handling decisions, field/role policies, scope. |
| **Privacy/Legal/Compliance** | Assesses personal data, sharing, retention, and applicable obligations. | Purpose and processing-limit reviews, privacy assessments when needed. |
| **Security architect** | Threat models, control selection, and bypass paths. | Design reviews, trust boundaries, control mappings. |
| **Developer** | Implements filtering/DTOs/masking, edge-case tests, fixes findings. | Code reviews, unit/integration tests, schema snapshots. |
| **Platform/DB Operator** | Manages DB rights, IAM, log sinks, backups, and test environments. | Effective permissions, config/runtime checks, backup policies. |
| **Vendor/partner owner** | Constrains outbound fields and verifies vendor duties. | Contracts, integration tests, appropriate data-transfer logs. |
| **Assurance reviewer/auditor** | Inspects design, implementation, operating effectiveness; flags missing evidence. | CAE, audit findings, retests, and scoped conclusions. |
| **Risk owner** | Handles residual risks and exceptions within authority. | Risk decisions, conditions, review deadlines. |

Never let one individual **downgrade classification -> disable masking -> approve sharing -> self-certify PASS** on a high-risk change. Require separation of duties or valid compensating controls.

### 12.1. Process for Changing Masking Rules

- Change proposals must specify **data, purpose, recipient roles, label sources, and exposure consequences**.
- Review policy and data-flow impacts across endpoints, DTOs, exports, logs, vendors, and test data.
- Distinguish **masking-reduction changes** (revealing more) from pure **formatting changes**; reductions may need stricter approvals.
- Update control statements, test cases, schemas, and privacy/data-handling records.
- Deploy, verify runtime, and monitor post-release; confirm no legacy instances/pipelines stay active.
- Log findings upon violations; permitted exceptions require scope/expiry/residual risk and never flip FAIL to PASS.

## 13. Threat-to-Control Mapping and Verification Criteria

| Threat ID | Scenario | Needed Controls | Verification |
| --- | --- | --- | --- |
| `T-MASK-01` | Support reads full emails beyond business need. | Field-level policy, masked response DTOs, object authorization. | Test support on assigned/unassigned profiles; verify JSON lacks raw emails. |
| `T-MASK-02` | Client sends `showFull=true` to bypass masking. | Server-only visibility determination; ignore untrusted client flags. | Negative tests overriding queries/bodies/headers. |
| `T-MASK-03` | Stack traces/logs leak grades or proofing records. | Minimized structured auditing, payload filtering, log sink permissions. | Error-path tests from source to log collector; metadata reviews. |
| `T-MASK-04` | CSV export bypasses UI policies. | Purpose/recipient export schemas, resource-level authz, server-side masking. | Test CSV/PDF contents, download rights, metadata, URL expiry. |
| `T-MASK-05` | Staging production clone still holds real identifiers. | Verified synthetic/SDM pipeline, protected transformation zone. | Discovery coverage, leakage samples, referential integrity, permissions. |
| `T-MASK-06` | Stable pseudonym linked against external sources. | Purpose-scoped tokens/keys, limit auxiliary fields, linkability reviews. | Adversarial re-identification reviews, vault IAM, mapping audits. |
| `T-MASK-07` | Masking policy errors out and leaks raw data. | Fail-safe policy evaluation, default deny/redact, alerts, and retests. | Timeout/missing-label/unknown-role tests; post-deploy validation. |
| `T-MASK-08` | PDF covered with black boxes retains original text. | File-content redaction, strip metadata/embedded text. | Test extract/search/copy; review PDF outputs of exact build. |

These IDs are **internal examples**, not mandatory standard codes. One threat may demand multiple controls; data masking is usually **one layer** within a data protection program.

## 14. Claim - Argument - Evidence for Data Masking

Assurance claims must specify **what is proven**, for **which data, recipients, and flows**. Avoid overly broad claims like "all application PII is masked."

### 14.1. Scoped Claim

**Claim:** "On release R of `learning-progress-api`, across inventoried profile-support paths, assigned support accounts receive only policy-masked contact details; unauthorized accounts receive no data, and audit events on these paths store no raw contact details."

**Argument:**

1. Data inventory and classification accurately identify sensitive contact fields, sources, and in-scope endpoints.
2. Object-level access is checked **before** querying/responding; mask/omit rules derive from server-side trusted policy.
3. DTOs/projections retain only needed fields masked prior to serialization; no known secondary routes return raw entities.
4. Positive/negative tests and code reviews prove API behavior with chosen identities and fixtures.
5. Log/trace/error-path inspections verify payloads omit raw contacts across checked sources and sinks.
6. Evidence ties to builds, configs, and deploy times; unchecked flows are explicitly noted in assurance status.

**Evidence:**

| Reasoning Step | Required Evidence | Limitations |
| --- | --- | --- |
| Know where data lives | Data inventory, schemas, API contracts, DFDs, label catalogs, and owners. | Discovery may miss rarely used endpoints or vendor traces. |
| Real authorization | Access policies, support-profile relationship fixtures, negative/positive tests. | `403` can stem from route/CSRF errors without positive contrast. |
| Accurate DTO masking | Code reviews, format unit tests, JSON integration tests, schema diffs. | Does not yet prove CSV, PDF, batch, and other error paths. |
| Logs do not leak | Source-to-sink tests and log/tracing config reviews in matching environments. | One log sample does not cover every error branch. |
| Runtime matches tested build | Build IDs, release records, effective configs, post-deploy smoke/security checks. | Runtime can drift when flags or policies change. |
| Lifecycle and exceptions | Owner approvals, findings, risk decisions, retests, and retention records. | Approvals do not prove control effectiveness. |

**Claim limitations:** Concluding "no raw data appeared in 20 tested responses" differs from "no path can leak raw data." State scope, test sets, coverage, recipients, and unverified assumptions clearly.

### 14.2. Verification Record Template

```yaml
control_id: "MASK-FIELD-02"
system: "learning-platform"
service: "learning-progress-api"
scope:
  environment: "production"
  release: "<deployed-build-id>"
  endpoints:
    - "GET /api/learners/{learnerId}/support-contact"
  sensitive_fields: ["email", "phone", "grades", "proofing-records"]
  recipient_roles: ["assigned-support-agent"]
policy_ref: "<approved-field-visibility-policy>"
data_owner_role: "learning-data-owner"
implementer_role: "backend-engineer"
reviewer_role: "security-assurance-reviewer"
expected_behavior:
  - "Assigned support receives policy-defined masked contact"
  - "Unassigned support is denied"
  - "Raw grade/proofing/credential values are absent"
  - "Error and audit paths do not emit raw contact data"
verification:
  - test: "Positive and negative authorization + masked JSON output"
    evidence_ref: "<actual-ci-run>"
    result: "INSUFFICIENT_EVIDENCE"
  - test: "Error and log-to-sink leakage check"
    evidence_ref: "<actual-observation>"
    result: "INSUFFICIENT_EVIDENCE"
  - test: "Post-deploy effective configuration review"
    evidence_ref: "<actual-runtime-record>"
    result: "INSUFFICIENT_EVIDENCE"
assurance_result: "INSUFFICIENT_EVIDENCE"
open_findings: []
unknowns:
  - "Support CSV export path has not yet been checked"
reassess_on:
  - "API schema, data classification, authorization or log pipeline change"
```

This is an **illustrative template**, not proof of execution. Without real artifacts from the relevant build/environment, **never populate PASS**. Assurance records must not store raw emails, proofing files, or secrets just to "prove" masking; use safe fixtures and redacted evidence, with restricted access when deeper inspection is genuinely needed.

### 14.3. Distinguishing Three Statuses

| Status | When to Use | Action |
| --- | --- | --- |
| **PASS within scope** | Appropriate tests/reviews pass, no known critical deviations, and valid evidence supports the stated claim. | Save evidence, scope, and reassessment triggers. |
| **FAIL** | Tests/observations confirm raw data returned or logged against requirements. | Open finding, assess impact, remediate, retest; potentially trigger incident response. |
| **INSUFFICIENT_EVIDENCE** | Unknown population, untested exports/logs/runtime, unavailable policy, or untrustworthy artifacts. | Gather missing items; do not declare pass. |

Authorized policy exceptions require a dedicated status, scope, duration, and residual risk. **Exceptions never convert a FAILING masking control into PASS.**

## 15. Continuous Assurance, Drift Detection, and Metrics

Masking controls quickly decay as schemas and data flows evolve. Re-verify when:

- Adding sensitive columns/fields or altering entity/DTO/GraphQL schemas.
- Adding export endpoints, reports, downloads, email templates, or partner APIs.
- Changing authN/authZ mechanisms, adding roles, tenants, or support workflows.
- Swapping serialization libraries, global exception handlers, log filters, or APM/trace exporters.
- Enabling debug logging, altering data pipelines, data warehouses, or background jobs.
- Copying production data to staging or onboarding data-processing vendors.
- Adjusting classification, privacy requirements, retention, or purposes.
- Discovering raw values in logs, backups, tickets, exports, or test environments.

### 15.1. Useful Metrics

| KPI/KRI | Question | Limitation |
| --- | --- | --- |
| % sensitive data paths with owner and mask/omit policy | Do we know the true scope needing masking? | Dashboards may omit out-of-catalog flows. |
| % sensitive APIs/exports with resource-level negative tests | Do we catch cases where unauthorized actors receive data? | Passing tests do not prove all endpoints were inventoried. |
| Count of raw data hits detected in logs/exports/test datasets | Are secondary paths leaking against policy? | Scanners have false positives/negatives requiring verification. |
| % SDM jobs passing leak checks and provenance | Are non-prod data pipelines controlled? | Pattern checks miss free-text and inference risks. |
| Count of masking-impacting changes lacking retests | Does evidence expire as systems evolve? | Must capture config changes outside Git too. |
| Time from finding to verified remediation | Are exposure gaps closed promptly? | Ticket closure does not replace runtime verification. |
| % permissions to data sources and token vaults reviewed | Are potential masking bypassers restricted? | Check effective permissions, not just approved lists. |
| Count of overdue or uncompensated exceptions | Are temporary deviations drifting out of control? | Valid exceptions still carry residual risk. |

Select metrics tied to **decisions**, with clear sources, denominators, and owners. "100% APIs masked" is untrustworthy if measured only across APIs self-annotated by developers without reconciling the full inventory.

## 16. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Masking on the frontend while sending raw data via API. | Callers read full values in HTTP responses. | Mask/omit on the backend paired with object authorization. |
| Treating starred emails as anonymous. | Data remains linkable and inferable. | Assess contextual re-identification; never arbitrarily downgrade labels. |
| Checking `SUPPORT` role only without checking assigned profile. | Support staff read other learners' details. | Enforce subject-resource authorization before masking. |
| Defaulting to `PUBLIC` when classification is missing. | Unreviewed data gets exposed raw. | Fail-safe; require trusted label decisions. |
| Reusing entities across endpoints hoping `@JsonIgnore` suffices. | Other serializers/DTOs/exports still leak. | Dedicated projections/response DTOs and per-path schema tests. |
| Testing happy paths only, ignoring logs and error handlers. | Failed requests/traces expose raw values. | Test error branches and log-to-sink paths. |
| Swapping names while keeping dates/grades/unique IDs in test DBs. | Real learners can be re-identified. | Verified synthetic/SDM addressing linkage and inference risks. |
| Running plain hashes on emails and calling it "anonymized." | Vulnerable to dictionary attacks and cross-dataset linking. | Pick suitable pseudonym mechanics; protect keys and scope. |
| Sharing one consistent token across multiple partners. | Recipients can correlate data across contexts. | Scope tokens by purpose and permissions; assess linkability. |
| Drawing black boxes over PDFs. | Underlying text layer or metadata retains raw content. | Real redaction plus extract/search/copy tests. |
| Disabling auditing completely to prevent leaks. | Destroys investigative visibility into access. | Minimal auditing with approved schemas and protected logs. |
| Testing masking only in staging and assuming production matches. | Runtime policies/configs/roles/logging may differ. | Bind tests to builds, environments, and post-deploy checks. |
| Assuming masked data needs no retention/deletion. | Originals, token vaults, and copies still persist. | Govern data lifecycles and deletion rules separately. |
| Flipping FAIL to PASS once an exception is approved. | Hides residual risk and unfixed gaps. | Track exceptions separately; retest before closing findings. |

## 17. Case Study Exercise: Masking Data in Support and Grade Export Features

**Context:** A Java/Spring Boot learning platform has three processing paths:

1. `GET /api/learners/{learnerId}/support-contact`: controller returns the full `Learner` entity; frontend JavaScript replaces email/phone with asterisks.
2. `POST /api/courses/{courseId}/grades/exports`: instructors export gradebooks via a worker; inside the CSV, learner names become `Student-001` while retaining internal IDs, submission timestamps, emails, and grades.
3. `POST /api/support/cases`: on validation errors, the exception logger dumps the raw request body, including learner email, ID numbers, and notes.

Additionally, QA clones the production DB into staging via a script replacing only `first_name` and `last_name`. A reporting vendor proposes receiving "masked" CSVs through a shared bucket with long-lived public URLs. The security dashboard reports `100% masking enabled` because the frontend displays properly formatted masked fields.

### 17.1. Practical Tasks

1. List at least **six threat scenarios**, distinguishing API, export, log, staging, storage, and re-identification risks.
2. Determine fields that **must be omitted**, **may be partially masked**, and **returned only with full authorization** in support features. Build a role-resource-purpose matrix.
3. Rewrite requirements for the support endpoint: server-side learner authorization, response DTOs, masking rules, and fail-safe handling. List mandatory negative tests.
4. Redesign the static masking pipeline for QA; which data sources must be discovered and verified before releasing staging datasets?
5. Explain why `Student-001` does not guarantee anonymity while retaining linkable fields. Propose re-identification checks considering population size and auxiliary data.
6. Write tests for **CSV and PDF**: schema excludes out-of-purpose fields, class-level authorization, data/metadata handling, genuine redaction, and spreadsheet formula safety.
7. Plan inspections across **request logs, exceptions, tracing, queues, DLQs, and vendor sinks**, detailing evidence proving logs omit raw data.
8. Design a **Claim - Argument - Evidence** for masking on the support endpoint; distinguish design reviews, implementation tests, operating evidence, and residual risk.
9. Explain why the KPI `100% masking enabled` is unfounded. Propose a complete population denominator and two metrics able to expose missing coverage.
10. If the shared bucket allows unauthorized external CSV reads against policy, distinguish **control FAIL** from declaring an "actual breach occurred." Who leads the investigation and which evidence must be preserved?

### 17.2. Self-Check Guidance

**Frontend masking does not stop API response exposure.** Masking names in CSVs while retaining emails, IDs, and timestamps can keep data identifiable. Staging clones replacing only names fail on other sensitive columns and free-text fields; transformation pipelines must be protected from the moment raw data is ingested.

**For unauthorized callers**, returning masked versions of a resource still violates authorization; **deny access**. For authorized support staff, return only approved fields masked/omitted server-side; test both success and error paths. Logs and traces can leak data even when responses are clean.

**Required evidence** includes inventory, role/purpose field policies, API/CSV tests, code reviews, log-to-sink checks, bucket permissions and runtime identities, SDM leak assessments, vendor data-sharing controls, release/config records, and remediation retests. Unassessed critical paths require `INSUFFICIENT_EVIDENCE`; verified public access to sensitive files is a `FAIL` on the relevant requirement, requiring further investigation to determine whether unauthorized reads actually occurred.

## Summary

**Data masking** limits which parts of original data are revealed to a specific subject or environment. Effectiveness hinges on **threat/risk scenarios, resource-level authorization, processing purpose, transformation method, enforcement point, and re-identification risk**. Masking never independently replaces **authorization, encryption, data minimization, retention**, or data-sharing governance.

In a **security assurance** program, connect **classification and purpose -> visibility requirements -> masking/omission at right checkpoints -> API, export, log, and copy tests -> build/runtime evidence -> finding remediation and re-verification upon change**. Only when evidence covers the stated scope can a control be concluded effective; unexamined paths or unclassified data must be reported explicitly rather than assumed safe.

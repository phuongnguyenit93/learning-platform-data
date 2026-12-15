# Processing for a Public Task

> **Chapter:** Lawful Basis for Processing  
> **Learning scope:** Understanding and properly applying the basis for processing personal data to perform a task in the public interest or in the exercise of official authority; distinguishing it from consent, legal obligation, and other bases; protecting privacy across purpose specification, minimum collection, transparent notice, sharing, retention, deletion, and impact assessment.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what **"processing for a public task"** means and which elements must be established before using this basis.
2. Distinguish **public task**, **legal obligation**, **contract performance**, **consent**, **vital interests**, and **legitimate interests** according to the applicable legal context.
3. Evaluate a processing activity based on **specific task, legal basis, necessity, proportionality, subject groups, and data scope**.
4. Separate processing necessary to deliver a public service from secondary processing such as marketing, excessive behavioral analytics, or unnecessary partner sharing.
5. Design data maps and technical controls for Java APIs by purpose and authority, rather than merely setting a `PUBLIC_TASK` label.
6. Describe how to ensure transparency, handle data subject rights requests, manage retention/deletion, sharing, and privacy impact assessments.

## 1. Right Understanding: Public Task Does Not Mean "Anything Good for Society"

An agency is tasked with processing licensing applications, managing registrations, or delivering a public service under vested authority. To perform that task, it may need to process certain personal data: applicant details, supporting files, processing status, and contact info.

In legal frameworks providing a corresponding lawful basis, **"processing for a public task"** (public interest or exercise of official authority) permits a processing activity **when necessary for performing a task carried out in the public interest or in the exercise of official authority vested in the controller, with a basis established by applicable law**.

The key point is not whether the system belongs to a public body or a project is described as "serving the community." One must answer concurrently:

- **Which task?** The task must be specific enough to establish why data is needed.
- **Where does authority come from?** Is there a legal instrument or framework establishing the task and related processing?
- **Which data is genuinely needed?** Is each field and operation tied to a step executing that task?
- **Where are the boundaries?** Who may process, for what purpose, shared with whom, retained how long, what rights do citizens hold?
- **Impact on individuals?** Is there a less intrusive option that still completes the task?

**Example:** An agency receiving business registration filings needs the representative's name and suitable contact info to verify and respond to the application. That does not automatically permit using application data to send commercial ads, build unrelated preference profiles, or share full datasets with an analytics vendor to train proprietary models.

### 1.1. Legal Scope Note

"Public task" is a prominent term in the **European Union's GDPR**, such as the basis in Article 6(1)(e), read alongside related legal-basis requirements in Article 6(3). **That is an example for learning assessment methodology, not a claim that GDPR automatically applies to all activities in Vietnam.**

Countries and sectors design conditions for non-consent processing or public-body processing **under different legal structures**. In real projects, determine the law effective at the location, time, organizational role, data type, and processing activity; consult Legal/Privacy when confirming bases and obligations. This lesson **does not replace legal advice** and does not assert that any specific agency, business, or application is permitted to use this basis.

## 2. Distinguishing Lawful Basis from Purpose and Overall Activity Validity

Three distinct questions are often collapsed into one:

| Question | Meaning | Licensing Example |
| --- | --- | --- |
| **What is the purpose?** | Why must the processing take place? | Receiving and reviewing permit applications |
| **What is the lawful basis?** | Which legal condition/basis permits the needed operation under applicable rules? | Vested task to receive and adjudicate applications |
| **Is the concrete processing appropriate?** | Are this field and action truly necessary, proportionate, transparent, and safeguarded? | Using data only to verify eligibility, not tracking location outside submission time |

Having a suitable basis **does not automatically make every data operation right**. A task to receive applications does not create a right to keep all attachments forever; permission to process contact info does not create a right to share with advertisers.

Similarly, an organization obligated to handle public filings cannot merely set `lawfulBasis=PUBLIC_TASK` in metadata and skip transparency, security, purpose limitation, retention, and data subject rights duties.

### 2.1. A Basis Is Not a License to Own Data

Data about individuals remains tied to the **data subject**. A lawful basis sets conditions for an organization to execute specific activities; it does not turn citizens' data into property the processor can exploit without limit.

When a competent authority acts validly, processing for a public task may **not depend on opt-in consent like an optional contract**. Nevertheless, the organization must establish notice, protection, and data subject rights requirements under applicable law. Never say "because it's a public task, users no longer have privacy rights."

## 3. Six Analytical Layers When Considering the Public Task Basis

In frameworks featuring this basis, a thorough assessment should cover at least six layers.

### 3.1. Established Task or Authority

First, identify the **applicable clause, legal text, regulation, or legal ground** establishing the relevant task or authority. Not every technical detail must appear as a database column name in statute; however, the processing activity must fall within the established task's scope and satisfy corresponding legal requirements.

**Insufficient:** "Our company is building a project helpful to traffic, so all collected data is for a public task."

**Must check:** Has the organization been vested with a specific task or authority? Is this processing operation genuinely necessary to complete that task? What are the legal roles of the organization and any outsourced contractors?

### 3.2. Necessity, Not Mere Convenience

A purpose may have a public task basis yet each data field must still be evaluated for necessity. Can the outcome be achieved with less granular data or less intrusive methods?

For instance, to verify an applicant belongs to an administrative zone, sometimes only a **region code** suffices rather than continuous GPS coordinates. To compile counts of processed filings, **aggregate counts** usually suffice rather than exporting lists of names, emails, and ID numbers.

"Data might be useful in the future" is insufficient to treat it as necessary for a specific task.

### 3.3. Proportionality Between Need and Impact

Even when a field is useful, processing may be disproportionate if it:

- Collects overly sensitive information relative to the needed outcome.
- Tracks continuously when one-time verification suffices.
- Shares data with a broader group than personnel directly executing the task.
- Retains data for years beyond serving the task or another verified obligation.
- Builds scoring profiles or automated decisions significantly affecting rights without impact review.

Proportionality must account for **human context and power imbalance**, especially when individuals cannot realistically opt out of essential public services.

### 3.4. Specific and Bounded Purpose

Articulate purposes as verifiable actions: `verify_license_application`, `notify_application_outcome`, `calculate_public_service_statistics`. Do not lump every operation into `government_operations` or `public_interest`.

One major task may require multiple distinct processing activities; each activity must undergo separate review of input data, recipients, access controls, and retention.

### 3.5. Transparency and Accountability

Citizens need appropriate channels of information about processing under applicable rules, covering purpose, accountable organization, lawful basis, data categories, recipients, retention periods or determination criteria, rights, and contact methods.

The organization must maintain **evidence of the task, lawful basis, data-minimization decisions, access controls, retention, and rights execution**. Transparency does not mean publishing source code or internal security secrets; it requires explaining what matters to the people whose data is processed.

### 3.6. Heightened Requirements When Special Data Is Involved

If the activity involves health info, biometrics, children's data, or categories treated as sensitive under applicable law, **an ordinary processing basis may be insufficient**; additional conditions, safeguards, access restrictions, DPIA/PIA needs, and related rights must be evaluated.

Under GDPR, for instance, processing **special categories of data** also requires meeting an appropriate condition under Article 9, independent of having an Article 6 basis. Do not infer that picking "public task" on a form allows processing arbitrary health or biometric data.

## 4. Distinguishing Public Task from Other Processing Bases

The basis names below reflect concepts common in frameworks like GDPR; **do not treat this as a mandatory legal mapping table for every country**.

| Basis | Core Identification Focus | Illustrative Example | Common Mistake |
| --- | --- | --- | --- |
| **Public task / official authority** | Legally established task/authority exists and processing is necessary | Competent authority receives and reviews filings under assigned duty | Treating every activity of a public agency as falling under this basis |
| **Legal obligation** | Specific obligation mandates the processor/controller to act | Retaining mandatory record types within defined scope and period | Using record retention duty to keep all data types |
| **Contract performance** | Processing necessary to perform a contract with the individual under applicable conditions | Using selected address to deliver an order under a sales contract | Calling every business feature "needed for the contract" |
| **Consent** | Subject expresses valid choice for a clear purpose where this basis applies | Subscribing to an optional newsletter with proper consent conditions | Bundled, coerced, or non-withdrawable consent |
| **Vital interests** | Protecting life-or-death interests under corresponding legal conditions | Genuine emergency involving life safety | Using for convenience or ordinary risks |
| **Legitimate interests** | Weighing interest, necessity, and subject rights under applicable framework | Certain service protection activities outside public tasks, if conditions met | Treating business interest as sufficient without balancing impact |

**Special note on GDPR:** Public authorities cannot rely on the legitimate interests basis in Article 6(1)(f) **for processing carried out in the performance of their tasks** per the limitation in that article; that does not mean every activity of every public body is handled identically, or that a private company can never hold a public task under a relevant legal ground.

### 4.1. When Does Public Task Differ from Legal Obligation?

Both bases can relate to law, yet their focus differs:

- **Legal obligation:** the processor/controller is legally compelled to fulfill a specific requirement, e.g., keeping a specific record type.
- **Public task:** the processor/controller performs a task in the public interest or exercises vested official authority, and processing is necessary to carry out that task.

Example: an agency adjudicating filings: data needed to **review the filing** may be evaluated under the public task basis in a suitable framework; a set of records kept under a **specific statutory retention duty** may require an independent basis and retention policy. Do not force every purpose of the same table under one label.

### 4.2. Why Not Default to Consent for Mandatory Activities?

When citizens must use a procedure to fulfill a right or obligation, they may have no genuine ability to refuse. If a system forces checking "I consent to processing data to resolve the application" where unchecking blocks submission, one must question whether consent is genuinely freely given and appropriate.

If an activity is permitted on a public task basis under applicable law, the organization should **explain the true basis accurately** rather than using a contrived consent checkbox. Conversely, a utility **not needed** for the core task—such as receiving promotional event newsletters—must be evaluated under its own purpose and basis. Never make an optional feature mandatory by bundling it into the procedure.

## 5. Easily Misunderstood Scenarios

| Scenario | Initial Observation | What Must Be Verified |
| --- | --- | --- |
| Local authority receives permit filings | Potentially related to a public task | Scope of authority, data types, conditions, and applicable rules |
| Public school takes student attendance | Potentially part of an assigned task in a suitable framework | Legal basis, necessity per field, especially children's data |
| Public hospital handles medical records | Has a service delivery task, yet health data carries separate conditions | Basis and duties under health/data protection laws, necessity, rights |
| Private vendor provides software to an agency under contract | Does not automatically gain authority to use the public task basis | Controller/processor or equivalent roles, instructions, contracts, obligations |
| Business builds an "eco-friendly" app | Social usefulness does not create legal authority | Is there a legal basis assigning a task? Are other bases needed per activity? |
| Public agency builds ad profiles from applicants | Not automatically covered by application intake task | Different purpose, basis, transparency, necessity, and sharing |
| Collecting continuous GPS to prove citizens visited a counter | Risks exceeding necessity | Can a timestamped check-in status at the procedure suffice? |
| Publishing individual lists on a public portal | Must distinguish internal lookup from public broadcast | Publication duty, field scope, duration, impact, and exceptions |

Common thread: **an organization's name or project description cannot substitute for verifying each concrete processing activity**.

## 6. End-to-End Example: Electronic Permit Filing Portal

Suppose a competent authority under an applicable legal framework operates an **electronic portal for receiving and resolving permit applications**. This is a hypothetical scenario to learn design, not an assertion of real procedures or forms in any specific country.

Features:

1. Applicants enter information and upload documents needed for the filing.
2. The system verifies conditions and routes to assigned officers.
3. Applicants check status, receive outcomes, and can request data corrections.
4. The agency retains records per appropriate periods and obligations.
5. Management wants monthly statistical reports on application processing times.

### 6.1. Data Field Analysis

| Field | Purpose Under Review | Necessary? | Risk Reduction |
| --- | --- | --- | --- |
| `applicationId` | Match and look up filing | Needed in application management flow | Do not treat ID as anonymous; control lookups |
| `applicantName` | Identify applicant per procedural requirement | Depends on procedural rules | Display only to assigned personnel/units |
| `contactAddress` | Contact or verify mandatory info | Must check which fields are truly needed | Do not collect street address if region suffices |
| `contactEmail` | Send outcome notices if applicable channel | Potentially needed by service delivery mode | Never auto-enroll in marketing |
| `identityDocument` | Verify eligibility if required by rules | Requires specific basis/procedure; potentially sensitive | Restrict fields, access controls, never log scanned copies |
| `gpsHistory` | Unrelated to reviewing applications in this scenario | Cannot be justified merely as "useful" | Do not collect |
| `officerNotes` | Record review notes serving the task | Potentially needed with clear boundaries | Protect access, restrict out-of-scope remarks |
| `monthlyApplicationCount` | Public service statistics | Can use aggregate figures | Do not export identifiable lists when counts suffice |
| `marketingProfile` | Commercial advertising | Not part of application review purpose | Exclude from this flow |

**Table conclusions are not general legal verdicts:** whether fields are mandatory depends on verified procedures and laws. The table teaches which questions to ask, not an official administrative form.

### 6.2. Data Flow Map

```mermaid
flowchart TD
    AP[Applicant] --> FORM[Intake portal / HTTPS]
    FORM --> API[Application processing API]
    API --> RULE[Check permissions and required fields]
    RULE --> DB[(Operational filing store)]
    RULE --> WORKFLOW[Case officer workflow]
    WORKFLOW --> RESPONSE[Status / outcome notification]
    RESPONSE --> AP
    DB --> ARCHIVE[(Access-restricted record archive)]
    DB --> METRIC[De-identifying statistics job]
    METRIC --> REPORT[Aggregate metrics report]
    API -.-> LOG[Minimized security logs]
    DB -.-> BACKUP[(Lifecycle-managed backups)]
    WORKFLOW -.-> EXT[Approved processing partner if any]
```

Each branch must be examined independently:

- `FORM → API`: are required fields disclosed and grounded in a basis?
- `API → WORKFLOW`: is the officer assigned to handle this specific filing?
- `DB → ARCHIVE`: which record types must be retained, and for what duration?
- `DB → METRIC`: are only aggregates needed, or do unnecessary identifiers remain?
- `API → LOG/BACKUP`: is personal data copied too broadly?
- `WORKFLOW → EXT`: which fields does the partner receive, under what role and processing conditions?

An activity having a public task basis **does not automatically authorize every branch**; purpose and processing conditions of each branch must be analyzed.

## 7. Matrix: Purpose, Basis, Fields, Owner, and Retention

Mapping turns legal reasoning into testable engineering actions.

| Activity | Specific Purpose | Basis to Verify | Minimum Fields | Accountable Owner | End of Lifecycle |
| --- | --- | --- | --- | --- | --- |
| Receive filing | Intake per assigned procedure | Task/authority under applicable rules | Filing ID, required form info | Procedure owner and legal contact | Per retention schedule / review per field group |
| Verify eligibility | Check permit conditions | Authority and file access conditions | Only evidence needed to verify | Adjudication unit | Restrict use after completion |
| Notify outcome | Deliver result to right person | Tied to task and service channel | Filing ID, needed contact channel | Service owner | Delete communication data no longer needed |
| Monthly statistics | Measure filing volume and turnaround | Assess independent statistical purpose if needed | Monthly counts/aggregates | Reporting owner | Do not keep identifiable records if unneeded |
| Retain records | Meet archiving or evidence preservation obligations | Appropriate retention/hold obligation | Truly needed record fields | Record owner + Legal | Handle upon obligation expiry and no active hold |
| Send promo newsletter | Promote other services | Needs separate basis/purpose; not default public task | Permitted fields only if approved | Separate purpose owner | Per corresponding policy and rights |

The `applicantName` field used for eligibility verification may remain in the record archive under a specific obligation, yet that does not require retaining full ID scans or access logs for the same duration.

## 8. Process for Determining Lawful Basis per Processing Activity

```mermaid
flowchart TD
    START[Proposed data processing activity] --> PURPOSE[Describe purpose and affected persons]
    PURPOSE --> LAW{Is there a public task/authority established by applicable law?}
    LAW -->|No or unverified| REVIEW[Examine other bases / consult Legal]
    LAW -->|Yes| NEC{Are each operation and field necessary for the task?}
    NEC -->|No| REDUCE[Remove / minimize data / redesign]
    NEC -->|Yes| PROPORTION{Are scope and impact proportionate?}
    PROPORTION -->|No / need more info| REDUCE
    PROPORTION -->|Yes| SPECIAL{Special conditions for sensitive data or subject groups?}
    SPECIAL -->|Yes| EXTRA[Assess extra conditions and safeguards]
    SPECIAL -->|No| DOCUMENT[Check transparency, rights, sharing, retention]
    EXTRA --> DOCUMENT
    DOCUMENT --> APPROVE{Did approval authority confirm?}
    APPROVE -->|No| REVIEW
    APPROVE -->|Yes| IMPLEMENT[Implement controls and tests]
    IMPLEMENT --> MONITOR[Monitor and review upon changes]
```

This is a **reasoning flowchart**, not an automated legal determination tool. In practice, multiple conditions may need parallel assessment before selecting a basis; loops back to redesign or consultation may repeat.

### 8.1. Six Questions Before Approval

1. What establishes the task/authority and who is assigned that task?
2. Which specific activities support the task, and are there independent secondary tasks?
3. Is each field genuinely needed, and can granularity be reduced or processed once?
4. Are affected individuals informed and supported in their rights per regulations?
5. Which systems/recipients receive the data, how long does it persist, and what happens at end of life?
6. Who signs off on the assessment, who implements controls, and who owns residual risk?

**If question 1 or 3 is unclear, do not label `PUBLIC_TASK` and push the feature to production.**

## 9. Implementation Example in a Java / Spring Boot Application

The code below illustrates how to **record an approved purpose and basis** and then restrict data by permissions. It does not determine lawfulness itself. Assume Java 17, Spring Boot, Jakarta Validation, with separate authentication, repository, and privacy services implemented.

### 9.1. Do Not Mix Purpose and Basis in One String

```java
public enum ProcessingPurpose {
    RECEIVE_APPLICATION,
    VERIFY_APPLICATION,
    NOTIFY_APPLICATION_OUTCOME,
    PUBLIC_SERVICE_STATISTICS
}

public enum ProcessingBasis {
    PUBLIC_TASK,
    LEGAL_OBLIGATION,
    CONSENT,
    CONTRACT,
    OTHER_REVIEWED_BASIS
}
```

`ProcessingPurpose` answers "what is being done"; `ProcessingBasis` merely represents the **recorded conclusion from an authorized assessment**. Enums do not replace legal provisions and cannot infer a processing basis from an organization's name.

### 9.2. Metadata Catalog Recording Decisions

```java
import java.time.Instant;
import java.util.Set;

public record ProcessingRule(
    ProcessingPurpose purpose,
    ProcessingBasis basis,
    String legalAuthorityReference,
    Set<String> permittedFields,
    String accountableOwner,
    String retentionPolicyId,
    String noticeVersion,
    Instant reviewedAt,
    boolean approved
) {}
```

A rule for `VERIFY_APPLICATION` can list fields evaluated as necessary. Attributes like `legalAuthorityReference`, `retentionPolicyId`, and `noticeVersion` are **references** to real decisions—never arbitrary placeholder strings typed to bypass checks.

Catalog governance is required: edit permissions, version history, expiry dates, approvers, current status, and links to stored/ingested data.

### 9.3. Request DTO with Allowlist

```java
import jakarta.validation.constraints.NotBlank;

public record PermitApplicationRequest(
    @NotBlank String procedureCode,
    @NotBlank String applicantName,
    String contactEmail,
    String supportingDocumentReference
) {}
```

Fields are illustrative only. In a real system, verify whether each field is mandatory under the established procedure; reference only truly needed documents and avoid pulling full identity records by default.

When strict JSON contracts are needed, configure unknown property handling by design (e.g., Jackson `FAIL_ON_UNKNOWN_PROPERTIES`) and test it. A DTO does not make collection lawful: decisions on purpose, minimal data, access controls, and retention remain required.

### 9.4. Reading Files: Check Authorization by User, Task, and Record

```java
import java.util.UUID;

public record ApplicationSummary(
    UUID applicationId,
    String procedureCode,
    String status
) {}

public class ApplicationReadService {
    private final ApplicationRepository applications;
    private final TaskAuthorization taskAuthorization;

    // Constructor omitted.
    public ApplicationSummary getAssignedSummary(
        UUID applicationId,
        StaffPrincipal actor
    ) {
        taskAuthorization.requireAssignedToApplication(
            actor, applicationId, ProcessingPurpose.VERIFY_APPLICATION);

        var data = applications.findSummary(applicationId)
            .orElseThrow(ApplicationNotFoundException::new);

        return new ApplicationSummary(
            data.id(), data.procedureCode(), data.status());
    }
}
```

`ApplicationRepository`, `TaskAuthorization`, `StaffPrincipal`, and `ApplicationNotFoundException` are hypothetical application components. The example highlights:

- **Holding the `OFFICER` role is insufficient:** verify the officer is assigned the task or holds authority over that specific filing.
- **Having a public-task basis is insufficient:** the DTO still returns only fields needed for `getAssignedSummary`.
- **Viewing permission does not mean bulk export permission:** exports, printing, sharing, and statistics need separate mechanisms.
- **Do not log file contents:** event logs may record operation type, controlled correlation ID, outcome, and appropriate actor—not raw documents.

### 9.5. Blocking Access When Rules Are Unapproved

A policy layer can enforce **fail-closed** behavior: a new activity without an approved rule cannot run:

```java
public final class ProcessingGuard {
    private final ProcessingRuleRegistry registry;

    public ProcessingGuard(ProcessingRuleRegistry registry) {
        this.registry = registry;
    }

    public void requireApproved(ProcessingPurpose purpose) {
        ProcessingRule rule = registry.currentRule(purpose)
            .orElseThrow(() -> new IllegalStateException(
                "Processing purpose has no approved rule"));

        if (!rule.approved() || rule.legalAuthorityReference().isBlank()) {
            throw new IllegalStateException(
                "Processing rule is not approved");
        }
    }
}
```

This example is a **governance state check**, not a legal verification engine. Rules can be wrong, expired, or miss conditions; expert review and practical testing remain required. Ensure the guard is invoked on the true processing path with no bypassing pipelines.

### 9.6. Minimizing Data for Statistics

If the purpose is solely monthly completed filings per procedure code, build an aggregate query instead of exporting individual records:

```sql
-- PostgreSQL, illustrated on hypothetical permit_application table.
SELECT
    procedure_code,
    DATE_TRUNC('month', completed_at) AS completed_month,
    COUNT(*) AS completed_count
FROM permit_application
WHERE status = 'COMPLETED'
  AND completed_at IS NOT NULL
GROUP BY procedure_code, DATE_TRUNC('month', completed_at);
```

The report contains no applicant names/emails. If statistical buckets are too small or external data allows cross-referencing, aggregate counts can still risk singling out an individual; evaluate publication thresholds, granularity, and recipients.

## 10. Transparency When Individuals Need Not "Consent" to Mandatory Tasks

A flawed UX might read:

> "To process your filing under regulations, you must agree to let us use your data for all current and future purposes, including advertising."

Such notice conflates **public task** with **blanket consent**, failing to help citizens understand which data is mandatory and which purposes are optional.

A more transparent framing:

> "Information required in the application is processed to receive, verify, and resolve the procedure in accordance with assigned tasks, authority, and applicable regulations. We restrict access to personnel performing the task, share only where a valid purpose and conditions exist, and retain per published schedules. You may view guidance on exercising related rights via the privacy support channel."

This is an **illustrative excerpt**, not yet complete for an official notice. In real usage, include all disclosures mandated by applicable law, including accountable contact, basis/authority, specific data, recipients, retention limits, and rights as needed.

### 10.1. Separating Optional Purposes

If a public service portal allows subscribing to a community newsletter unnecessary for the procedure, separate:

- The notice screen for processing data **to resolve the filing**.
- The registration flow for the **newsletter** with its own purpose, processing conditions, and appropriate choice.
- Mechanisms to manage and withdraw newsletter preferences where applicable.
- Retention limits and recipients independent of administrative filing data.

There is no justification to refuse processing an application simply because the user declined an optional newsletter.

## 11. Data Subject Rights When Processing for a Public Task

The public task basis **does not automatically eliminate data subject rights**. However, specific rights, exercise conditions, and exceptions vary across legal frameworks.

| Right / Issue | Operational Question |
| --- | --- |
| **Informed and transparent** | Are citizens told the purpose, authority, recipients, and retention per applicable rules? |
| **Data access** | Is there an intake, proper verification, and delivery process within scope of the right? |
| **Rectifying inaccurate info** | Is updated info propagated to files, copies, and relevant processors? |
| **Data erasure** | Which part has ended its purpose; which must remain due to valid obligations or exceptions? |
| **Objection or restriction** | Do applicable rules grant this right in this scenario; what grounds justify continued processing? |
| **Rights around automated decisions** | Does the activity produce decisions with significant effect; are explanation/extra review duties triggered? |
| **Withdrawing consent** | Are there independent purposes genuinely relying on consent? If so, which flows are affected? |

Under GDPR, for instance, the right to **object** under Article 21 can apply to processing based on public task under prescribed conditions; this right is **not an automatic stop button for every mandatory processing operation in all cases**. The right to **data portability** under Article 20 carries basis and processing conditions and does not apply by default to all public-task operations. In other systems, inspect corresponding rules rather than copying GDPR's list verbatim.

### 11.1. Example Handling a Filing Deletion Request

A user requests deletion of all data after a permit application concludes.

The workflow should:

1. **Verify identity proportionately**, without demanding unnecessary extra documents.
2. **Consult the data inventory**: where do records sit across DBs, archives, logs, queues, backups, and recipients?
3. **Separate by purpose**: review file, outcome notification, login account, statistics, statutory records, optional purposes.
4. **Assess obligations and exceptions**: which parts must be retained, which can be deleted or appropriately anonymized; have Legal/Privacy confirm applicable conditions.
5. **Execute and reconcile**: delete or restrict processing per store, syncing with partners where needed.
6. **Respond with accurate status**: deleted data, processing in progress, data retained under valid basis, and appeal/review paths.
7. **Review upon obligation expiry**: do not leave data sitting permanently in archives under a "public task" label.

**Warning:** Never reply "deleted successfully" merely upon pushing a job onto a queue. Conversely, never reject every request simply saying "this is government agency data." Evaluate by data category, purpose, and actual rights.

## 12. Retention Limits, Archiving, and Legal Hold

A public task may require auditable/verifiable records. Yet **needing to keep records** does not mean **keeping all data equally long**.

Example:

| Dataset | Identified Need | Governance Approach |
| --- | --- | --- |
| Official filing and decision record | Resolve procedure, fulfill appropriate archiving duties | Retain per verified schedule, preserve integrity |
| Status notification emails | Deliver outcomes | Assess dedicated duration; avoid retaining unnecessary contents |
| Technical error logs | Incident investigation and operations | Minimize PII, set log retention limits, separate access |
| Auth sessions / cookies | Security session management | Short lifespan per need; invalidate upon expiry |
| Monthly filing count reports | Task statistics | Prefer aggregate metrics; avoid identification |
| Unsubmitted drafts | Support user input | Apply separate retention and cleanup rules |
| Data under legal hold | Preserve evidence for a specific matter | Scope, approval, review, and hold release |

**Distinguish three concepts:**

- **Obligation-based retention:** duration for record types under specific regulations.
- **Legal hold:** suspending deletion/modification of evidence belonging to a matter with a valid preservation order; not an excuse to keep all files forever.
- **Backup:** system recovery mechanism; carries its own lifecycle and access restrictions, not an archive for operational lookup.

Once a hold is released, check any remaining independent obligations before deleting; releasing a hold **does not automatically mean immediate deletion** or permission to reuse data arbitrarily.

## 13. Data Sharing Among Agencies and Vendors

Public tasks often require multi-entity coordination. Yet **recipients** must be assessed—never assume two agencies or a vendor can exchange data without limits merely because both work in the public sector.

### 13.1. Questions for Inter-Agency Sharing

1. Which basis permits or requires sharing the dataset between those specific entities?
2. Which fields does the recipient need, and which step of the task will they execute?
3. What is the recipient's authority or legal role, and may they reuse data for independent purposes?
4. Is per-record API lookup more appropriate than exporting an entire list?
5. Are access controls, logging, inaccurate-data checks, and retention/deletion controls in place?
6. How are citizen rights and notices handled across multiple entities?

An API returning only `applicationId`, `eligibilityStatus`, and `validUntil` may be far less intrusive than supplying scans of source files, provided it meets the exact purpose and grounded requirements.

### 13.2. When Vendors Operate the System

Cloud, SMS, or software vendors may process data under appropriate agreements and instructions. Their **providing infrastructure for a public task does not create independent authority to use citizens' data**.

Determine actual roles of the parties (e.g., controller/processor or equivalent legal model), contracts, processing scope, subprocessor controls, storage locations, security, rights response, incidents, data return/deletion upon termination, and effectiveness checks. Do not send full profiles to a vendor's observability stack if only request counts are needed.

## 14. Specific Privacy Risks When Processing Data for a Public Task

A system can be secure against hackers yet still pose severe privacy risks if designed overly broadly.

### 14.1. Over-Collection from Form Habits

Systems request phone number, home address, and ID photos across every procedure even when some procedures do not need them. Map **field-by-field per procedure**, avoiding reusing one "one-size-fits-all" form purely for coding convenience.

### 14.2. Multi-Source Tracking and Data Linking

A system joining portal access history, administrative files, location, and social media activity to score citizens creates risks of surveillance, inference, and life-opportunity impact. This requires separate purpose, authority, necessity, and impact assessment; it cannot be inferred from authority to process a single filing.

### 14.3. Bias, Data Errors, and Adverse Decisions

If a model assigns a risk score to filings to automatically recommend denying a benefit, examine input data, accuracy, discrimination risk, rights to explanation or decision review, legal requirements, and human accountability. Simply saying "the algorithm serves a public task" is insufficient.

### 14.4. Loss of Control Without Meaningful Choice

Citizens required to submit data for a mandatory procedure cannot opt out as in a consumer entertainment app. That makes strengthening **transparency, data minimization, access limits, purpose limits, and appropriate appeal/rights mechanisms** essential instead of formalistic consent checkboxes.

### 14.5. Children's Data and Vulnerable Groups

Activities in education, social assistance, or healthcare may involve vulnerable groups and sensitive information. Carefully assess harm if lists are accidentally published, misused, or decisions rely on inaccurate records. Using aggregated data and narrowing access may matter more than merely adding encryption.

## 15. When Should a PIA/DPIA Be Conducted?

**Privacy Impact Assessment (PIA)** and **Data Protection Impact Assessment (DPIA)** are methods to assess risks and impacts on individuals. Specific obligations regarding triggers, templates, timelines, and procedures depend on applicable law; not every public task carries the same type or level of assessment duty.

Changes typically warranting close review include:

- Expanding collection or linking data across multiple agencies.
- Processing health, biometrics, precise location, or sensitive data at scale.
- Using behavioral analytics, scoring, or automated decisions significantly affecting citizens.
- Sharing files with new partners/vendors or shifting processing locations.
- Extending retention periods or putting existing data to a new purpose.
- Processing children's or vulnerable groups' data at high risk.

### 15.1. Sample Assessment Record

| Component | Contents to Record |
| --- | --- |
| Task and legal basis | Description of specific task/authority, reference docs verified by Legal |
| Purpose and data | Which activities, who is affected, which fields, how collected and used |
| Necessity | Why each data type is needed; whether field/granularity reduction options exist |
| Processing map | Sources, APIs, DBs, archives, logs, backups, recipients, and vendors |
| Risks to citizens | Leaks, surveillance, inference, bias, discrimination, difficulty exercising rights |
| Safeguards | Access controls, purpose limits, encryption, retention, logging, rights, testing |
| Transparency | Notices, contact methods, intake mechanisms for access/rectification/erasure/objection as applicable |
| Residual risk | Approver, deployment conditions, review plan and schedule |

**Practical point:** A DPIA is not merely paperwork signed after a product ships. Assess early enough to change design: drop GPS collection, segregate document view permissions, reduce reporting fields, and decouple advertising purposes from public-service systems before data proliferates.

## 16. Building Governance Records and Verifiable Evidence

A data catalog or register of processing activities might record:

```yaml
processing_activity_id: permit-application-verification
purpose: verify_submitted_application
basis_candidate: public_task
legal_authority_reference: legal-review-required
data_subject_group: applicants
data_categories:
  - application_reference
  - applicant_identification_as_required
  - supporting_documents_as_required
accountable_owner: permitting-department
technical_custodian: public-service-platform
authorized_roles:
  - assigned-case-officer
downstream_recipients:
  - approved-notification-service
retention_policy_reference: approved-permit-records-schedule
privacy_notice_reference: permit-portal-notice-current
privacy_risk_review: pending
approval_status: DRAFT
```

This is **unapproved sample metadata**, intentionally using `legal-review-required`, `pending`, and `DRAFT` so as not to pretend legal duties are verified. A production system must link real decisions, approvers, versions, retention limits, secondary systems, and verification outputs.

Evidence to review includes: API schemas, per-record authorization tests, export field lists, no-data-logging test results, retention policies, recipient reconciliations, and rights-journey tests. Audit logs themselves can contain personal identifiers and must be governed by their own purpose, access controls, and retention.

### 16.1. Typical Test Scenarios

| Scenario | Desired Outcome |
| --- | --- |
| Personnel outside task call API to read filing | Receives no data; error does not leak applicant identity |
| Assigned officer views own filing | Receives only fields needed for the business step |
| Monthly statistics API | Returns aggregates; does not export individual names/emails/IDs when unneeded |
| Citizen declines optional newsletter | Procedure still processes if conditions met; no marketing flow triggered |
| Organization shifts purpose to behavioral analytics | New flow held for review prior to running |
| Filing expires with no exceptions | Deletion/data-reduction workflow runs with evidence |
| Filing retained due to obligation or valid hold | Only necessary scope preserved; access restricted |
| Citizen corrects inaccurate info | Linked stores/units synced appropriately with response |
| Restoring old backup | Deletion state and policy checks re-applied before bringing system online |
| New vendor receives data | Scope, roles, contract, and output controls assessed |

## 17. Common Mistakes

| Mistake | Why Incorrect? | How to Fix |
| --- | --- | --- |
| "Unit is a public agency, so any data can be used" | Organizational role does not replace authority and necessity per activity | Specify task, legal basis, fields, and purpose |
| "A useful project is a public task" | Social benefit does not create legal authority | Verify assigned task or assess another basis |
| "Setting `PUBLIC_TASK` in an enum means compliance" | Metadata labels do not prove legal conditions | Link approval records and test actual data flows |
| "Citizens must sign consent for every activity" | May lack voluntariness and bundle purposes | Identify true basis for mandatory tasks; separate optional purposes |
| "Public task exempts from notice duties" | Ignores rights and transparency under applicable framework | Design suitable notices and rights channels |
| "Public task permits processing all health data" | Special data may require separate conditions | Assess extra conditions, risks, and DPIA |
| "Another agency in the same public sector gets everything" | Sharing still requires purpose and conditions | Transfer only minimal data with controls |
| "Once submitted, filing data stays forever" | Fails to distinguish ended purpose from active obligations | Retention schedule, bounded archives, and disposition |
| "Only attackers create privacy risk" | Over-collection, tracking, and inference still cause harm | Privacy by Design, minimal data, PIA/DPIA |
| "Citizen complaints/erasure requests are all invalid" | Rights have scope and exceptions, not total elimination | Intake, assess per data group, and respond |
| "Vendor contract transfers data usage authority" | Vendor lacks inherent corresponding task and authority | Define roles, instructions, contracts, and controls |
| "Statistics require storing identifiable records for years" | Many statistical goals use aggregate data | Aggregate near source; check re-identification risk |

## 18. Case Study Exercises

### Exercise 1 — Does a Mandatory Form Really Need Consent?

**Context:** An e-portal handles a statutorily assigned procedure. Before submitting an application, citizens must check: "I consent to processing all personal data, including marketing, analytics, and sharing with affiliates." Leaving it unchecked disables the submit button.

**Tasks:**

1. Point out the bundled purposes.
2. Explain why a mandatory checkbox should not be treated as a valid basis for all activities.
3. Propose how to separate procedure-serving processing from optional activities.

**Guidance:** Must verify task and basis under applicable law for resolving the procedure; provide transparent notice instead of forcing formalistic consent. Marketing and out-of-task analytics must be evaluated for separate purposes/bases; if optional features, never make them an unreasonable condition of the procedure.

### Exercise 2 — Community Survey by a Private Business

**Context:** A startup independently builds an app asking citizens for health info and exact GPS to "help the community understand conditions." The startup wants to tag every field `PUBLIC_TASK`.

**Tasks:** List facts to verify before deciding on a basis, and propose data-minimization options.

**Guidance:** Check whether any law establishes a task/authority for the organization or that activity. If not, examine other bases under the applicable framework alongside sensitive data conditions. Consider a genuinely anonymous survey, collecting only age brackets and broad regions without exact coordinates, and publishing aggregates with appropriate thresholds.

### Exercise 3 — API Returning Too Much Data

**Context:** An officer needs to know whether a person's application was approved. The API returns name, email, detailed address, ID number, attachments, and portal behavioral history.

**Tasks:** Design a minimal response and authorization layers.

**Guidance:** If the workflow only needs status, return `applicationId`, `status`, and minimal required fields; verify the officer is assigned and the operation purpose. A separate API must be approved if reading source documents is needed, restricting exports and content logging.

### Exercise 4 — Inter-Agency Sharing

**Context:** One agency wants to transfer all application data to another agency "in case reconciliation is needed later," without specifying concrete fields or processing steps.

**Tasks:** Identify questions on authority, purpose, necessity, sharing conditions, lifecycle, and subject rights. Propose a technical solution.

**Guidance:** Analyze whether a basis exists for this exchange; if the recipient only needs status verification, provide a per-request API instead of exporting the whole dataset, with access controls, purpose identifiers, minimal audit logs, and retention limits.

### Exercise 5 — Deletion Request After Procedure Concludes

**Context:** A citizen wants contact info and drafts deleted. The application already has a decision, yet certain records must be kept under a verified specific obligation.

**Tasks:** Build a table classifying deletable parts, parts to retain, parts pending check, and how to respond.

**Guidance:** Assess drafts, account info, notification emails, official files, logs/backups, and partners separately. Keep only fields within valid obligations or exceptions; never reply "all deleted" before checking secondary systems. Review when retention periods end.

### Exercise 6 — When an Agency Applies Automated Scoring

**Context:** To assist filing review, a model uses area code, search history, and external service data to predict applicant "untrustworthiness," delaying review for certain groups.

**Tasks:** Describe non-security risks, bases and limits to check, and safeguards.

**Guidance:** Examine task/authority, necessity and proportionality of each variable, discrimination risk, erroneous data or unfounded inferences, explanation and decision-review duties under applicable law. Consider dropping unneeded variables, fairness checks, PIA/DPIA, human oversight, vendor audits, and appeal/request handling.

## 19. Checklist Before Confirming a Processing Activity Under Public Task

- [ ] Identified applicable country, sector, law, and organizational role.
- [ ] Have valid documentation or reference establishing the specific **public task/authority**.
- [ ] Described processing activity and purpose at a verifiable level.
- [ ] Every data field and action has a **necessity** rationale considering less intrusive options.
- [ ] Data scope, granularity, duration, and viewer count are proportionate to the task.
- [ ] Separated mandatory and optional purposes; did not force consent across all activities.
- [ ] Assessed dedicated conditions if sensitive data, children, or high-risk automated decisions exist.
- [ ] Individuals have transparent notices and channels to exercise rights under applicable rules.
- [ ] APIs/JPA/DTOs/logs/queues/analytics process data only per approved purpose and permissions.
- [ ] Enforced **per-record/object authorization**, not just generic role checks.
- [ ] Receiving agencies/vendors have suitable purpose, role, scope, and sharing contracts/bases.
- [ ] Inventoried caches, logs, backups, archives, and data copies at recipients.
- [ ] Retention schedules have milestones, limits, and disposition; legal holds/exceptions have scoped management and approvals.
- [ ] Designed workflows to intake, verify, and handle access/rectification/erasure/objection requests where applicable.
- [ ] Conducted PIA/DPIA or equivalent assessment when mandated by law, risk level, or design changes.
- [ ] Assigned accountable owner, legal contact, technical custodian, and approval/review evidence.
- [ ] Never used `PUBLIC_TASK` enum or "for the community" label as standalone legal proof.

## 20. Summary

1. **Public task is a conditional lawful basis in corresponding legal frameworks**, not a license to collect and use arbitrary data merely because an organization is called a "public agency" or an activity looks beneficial.
2. **Authority, necessity, proportionality, and specific purpose** are questions that must be resolved for each activity and dataset.
3. **Do not default to consent for mandatory tasks**, yet never use the public task basis to sweep in optional activities like marketing or out-of-scope sharing.
4. **Privacy spans the entire lifecycle:** notices, task-based access, bounded sharing, retention, deletion, subject rights handling, and record governance.
5. **Code does not reach legal conclusions on its own.** Data catalogs, DTOs, authorization, logs, retention jobs, and PIA/DPIA enforce and prove decisions already evaluated by competent authority.

> **Self-check question:** "Which task is vested in us by applicable law, and why are *this exact data field*, *this exact processing action*, *this exact recipient*, and *this exact retention period* necessary and proportionate to complete that task?" If you cannot answer yet, do not merely tag `PUBLIC_TASK` and keep collecting or sharing.

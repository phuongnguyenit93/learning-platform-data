# Identifying Data That Requires Higher Protection

> **Chapter:** Children and Sensitive Data  
> **Learning Scope:** Protecting individual privacy throughout the entire data lifecycle: purpose specification, collection minimization, transparent notice, Privacy by Design, sharing management, retention, data deletion, data subject rights, and privacy impact assessment.

## 1. Why Is It Necessary to Identify Data That Must Be Protected at a Higher Level?

Not all personal data creates the same level of risk when accessed, misused, or disclosed. A work contact email address may cause inconvenience if exposed, whereas medical records, continuous location, biometric data, or private information about children can affect the safety, dignity, health, learning opportunities, and long-term development of the individuals involved.

**Identifying data requiring higher protection** is the process of recognizing data or processing activities that may cause greater impact on people's rights and interests, thereby applying stricter legal, organizational, and technical measures. The assessment cannot rely solely on field names in a database: the same data field can become sensitive when placed in a special context or combined with other data.

For example:

- A `location` field storing a city name for weather forecasting may be less granular than a minute-by-minute GPS coordinate stream. A GPS stream can reveal a home address, medical clinic visit schedules, or places a child frequently visits.
- A random identifier may not directly reveal a name, but if used to link thousands of access events, it can build a highly detailed behavioral profile of an individual.
- A quiz score in a learning application can reveal a student's ability or learning status, especially when paired with age, grade, school, teacher name, and personal remarks.
- An ordinary photo can contain identity documents, health information, location in metadata, or images of children.

### Learning Objectives

After this lesson, learners can:

1. Distinguish personal data, sensitive data under applicable law, contextually high-risk data, and children's data.
2. Identify data that is directly identifying, indirectly identifying, inferred, or becomes sensitive when combined.
3. Inventory and evaluate data by nature, subject, purpose, processing method, and potential consequences.
4. Assign appropriate protection levels aligned with access control, encryption, sharing, retention periods, and data subject rights execution.
5. Know when a privacy impact assessment and specialist review are required before deployment.

## 2. Distinguishing Concepts Before Classification

| Concept | Practical Meaning | Examples |
| --- | --- | --- |
| **Personal data** | Information relating to an identified or identifiable person, directly or indirectly, within the applicable definitional scope. | Full name, address, email, phone number, account, device identifier linked to a user. |
| **Legally sensitive / specially protected personal data** | Categories of data for which laws or sector regulations mandate additional processing conditions, safeguards, or obligations. | Certain data on health, biometrics, private life, finance, or protected attributes, depending on the legal system. |
| **Contextually high-risk data** | Data that can cause serious consequences when mishandled, even if the field name does not inherently fall under a statutory sensitive category. | Detailed location history, shelter addresses, children's activity records, record-linking identifiers. |
| **Children's data** | Data relating to individuals within the age range defined as children/minors under applicable regulations. | Student records, guardian information, photos, daily schedules, product usage history. |
| **Inferred / generated data** | Attributes predicted or inferred by the system from other data. | Predictions of health status, family circumstances, dropout risk, sensitive interests. |
| **Encrypted / pseudonymized data** | Data protected by cryptography or identifier replacement that may still be linkable to an individual. | User code replacing a name, ciphertext with decryption keys, IDs in an analytics dataset. |
| **Anonymous data** | Data processed so that an individual is no longer identifiable under applicable standards and re-identification risk. | Aggregated reports assessed as sufficiently safe so that no individual can be inferred. |

**Two classification approaches must be carried out in parallel:** (1) checking whether a data category falls under special legal requirements; (2) evaluating the actual risk level to people in the specific processing activity. The statutory sensitive list is not the complete list of data that can cause harm.

The concepts of "child," "sensitive data," "consent," "representative," and protection obligations may vary by country, service, age group, or data type. During implementation, legal/privacy teams must confirm the exact applicable legal instruments and current versions. **Do not apply a single age threshold or a single sensitive-data list across all products and markets.**

### 2.1. "Hashed or Encrypted" Does Not Automatically Eliminate Sensitivity

If an organization holds decryption keys, mapping tables, or auxiliary data that allow linkage to a person, encrypted or pseudonymized data usually remains within the scope of personal data governance. For example, `SHA256(email)` can be probed against a list of common emails, and `student_id` contains no name yet still maps to a student in the school system.

**Anonymization must be based on re-identification capability**, considering available data, recipients, granularity, small groups, and linkable technologies; renaming columns or removing full names is not enough.

## 3. Data Categories Requiring Heightened Protection Attention

The following table is an **initial review map** and does not claim that all categories are placed in the same legal classification everywhere.

| Category | Examples to Identify | Risks If Exposed or Misused | Protection Suggestions |
| --- | --- | --- | --- |
| **Health** | Diagnoses, medical history, test results, prescriptions, psychological status | Stigma, invasion of private life, impact on employment/insurance | Role-based access, encryption, purpose limitation, strict retention. |
| **Biometrics / biometric identifiers** | Face templates, fingerprints, iris scans, voiceprints used for identification | Hard to replace if exposed, identity spoofing, unauthorized tracking | Collect only when truly necessary, use device authentication APIs when appropriate; do not store raw samples if only the verification result is needed. |
| **Identifiers and documents** | Document numbers, passport/ID photos, official identification information | Impersonation, account takeover, fraud | Limit viewers, mask fields on screen, separate storage, control exports. |
| **Financial / payment** | Bank accounts, transaction history, credit information, card numbers | Financial loss, fraud, exposure of personal life | Tokenization when appropriate, minimize storage, access control, and sector-specific measures. |
| **Protected private attributes** | Data on beliefs, opinions, sexual life, personal characteristics protected by law | Discrimination, stigma, safety threats | Avoid collecting unless necessary, control purpose, limit sharing. |
| **Detailed location and behavior** | Continuous GPS, routes, frequently visited places, linkable access history | Life surveillance, inferring residence, habits, and private activities | Reduce precision/frequency, limit retention, avoid cross-service linking. |
| **Private communications** | Messages, call logs, privately sent files, contact lists | Disclosure of relationships, personal secrets, and third-party data | Restrict content access, do not write to logs, apply appropriate encryption. |
| **Children's data** | Date of birth, school/grade, photos, scores, learning progress, location, online interactions | Long-term risks from loss of control, harassment, profiling, developmental impact | Strict default scope, reduce tracking, limit visibility/sharing, processes for children and representatives as required. |
| **Vulnerable individuals' data** | Shelter addresses, social assistance records, data of violence victims | Risk of physical harm, being located, or stigma | Need-to-know access control, restrict bulk lookups and data exports. |
| **Credentials and secrets** | Passwords, OTP codes, session tokens, private keys, recovery passwords | Takeover leading to exposure of many other data types | Never log plaintext; hash passwords properly; protect secrets and key lifecycles. |

**Credentials** are not necessarily defined as "sensitive personal data" in every framework, yet they must be protected very strictly because they can unlock access to massive sensitive records. This is a classic example of why **technical protection levels must be based on real-world impact, not solely legal labels**.

### 3.1. Field Names Alone Are Insufficient to Conclude

- A `school` field may simply be a public school name in a dropdown list; when linked with `student_id`, classroom, and schedule, it can increase risk for a child.
- An `age` field representing a general age bracket in an aggregated report differs from a full date of birth paired with a name and address.
- A `score` field may be a game score or an academic aptitude assessment result; usage and consequences differ.
- A `customer_note` record may contain descriptions of illness or family circumstances entered by users, even though the schema is not labeled "health."

Therefore, classification must examine **the meaning and content that may appear in a field**, input rules, and usage flows, rather than guessing from column names.

## 4. Identifying Children's Data: Subjects and Processing Contexts

Children may find it difficult to fully evaluate the long-term impact of providing data or participating in digital environments. Children's data is often shared across multiple actors such as parents, schools, clubs, learning apps, family devices, and storage services. When identifiers or behavioral profiles persist over a long time, impacts can extend into adulthood.

### 4.1. Not Only Data Directly Provided by the Child

A service may collect children's data from:

1. **Direct input by the child:** nicknames, profile photos, posts, answers, assignment files.
2. **Provided by parents/representatives:** full name, date of birth, address, health records, or learning support information.
3. **Submitted by schools/partners:** classes, attendance rosters, roll calls, assessment results.
4. **Automatically generated by devices and SDKs:** app identifiers, location, study duration, interaction events, device parameters.
5. **Inferred by the system:** predictions of proficiency, slow-learning risk, usage habits, behavior, or support needs.
6. **Created by other users:** group photos, comments, name tags, messages, or files relating to the child.

Data generated within the system must still be assessed even if the child never typed it into a form.

### 4.2. Age Thresholds and Representatives

Laws may specify different ages and conditions for self-determination, child consent, parental/guardian consent, and verification procedures. The **applicable jurisdiction, service audience, purpose, relevant age ranges, and rights execution mechanisms** must be determined before designing onboarding.

Do not by default require children to upload identity documents merely to "prove age," as this measure can create additional sensitive data and greater risk. When age assurance is needed, prioritize approaches that are **sufficiently reliable and minimally intrusive commensurate with the risk**, limit retention of age-proof information, and do not use results for advertising or off-purpose profiling.

### 4.3. Visibility, Communication, and Tracking Environments

Applications with child users need dedicated review of:

- Whether personal profiles, photos, and location are public to strangers.
- Whether others can search for, message, send friend requests to, or download the child's data.
- Whether default settings overshare data or enable personalization/behavioral tracking.
- Whether notice content and language are understandable for the corresponding age group.
- Which rights and choices parents/representatives and children can exercise in each situation.
- Whether mechanisms to report harassment, protect accounts, and handle safety requests are appropriate.

**Do not assume all children's data is identical**, but evaluate it more cautiously due to the subject group and potential for long-term consequences. Also do not treat "representative consent" as a license to use all data for new purposes.

## 5. Sensitive Data Can Emerge from Inference and Combination

The hardest-to-spot risks often do not sit in a single column, but arise when data points are linked.

### 5.1. Re-identification from Data Combinations

Suppose a table only contains:

```text
area=district-5
school_year=grade-8
activity=appointment_at_specialized_clinic
time=2026-11-30T08:30
```

If a student group in an area is very small and appointment information from elsewhere can be linked, the record can reveal identity or health information even after full names are removed. This example only illustrates **linkage risk**; actual risk depends on group size, auxiliary data sources, and recipient capability.

When inspecting data, examine:

- **Direct identifiers:** name, document number, email, phone number.
- **Indirect identifiers:** IDs, IP address, time/location, device identifiers, record codes.
- **Quasi-identifiers:** combinations of attributes that can distinguish an individual, such as age, area, school/grade.
- **Inferred data:** predicted labels on health, economic status, psychology, or behavioral risk.
- **Joinability with other data:** CRM, advertising data, public records, transaction history, logs.

### 5.2. Inference Does Not Make Data Harmless

A model might predict "student needs psychological support" from access hours, search queries, and learning progress. Even though this label is algorithmically generated, it can still affect the student if disclosed or used to decide access to opportunities. Classification must consider **inference meaning, reliability, model bias, and usage consequences**, even when predictions may be wrong.

Do not store sensitive inferred attributes "just in case for later"; check necessity, data sources, appropriateness of decisions, and applicable requirements when using automated systems.

### 5.3. A Field Becomes Sensitive by Function

| Data | Lower-Risk Context | Context Requiring Higher Protection Assessment |
| --- | --- | --- |
| Location | Selected city to view weather | Continuous precise GPS of a child or person needing safety protection |
| Time | Aggregated request processing time | Travel schedule, arrival hours at a clinic or shelter |
| Photo | Illustrative photo containing no people | Photos of documents, medical photos, identifying images of children |
| User ID | Unlinked random ID in a safe report | ID that can look up name, financial records, and behavioral history |
| Score | Game score not linked to an individual | Student competency profile, data used to rank or decide opportunities |
| Chat content | Support message about a UI bug | Descriptions of illness, violence, family secrets, or child information |

## 6. Process for Identifying Data Requiring Higher Protection

An assessment can be conducted in six steps before deploying a feature or changing processing purposes:

### Step 1 — Map the Data

List data from collection, generation, transmission, and storage through sharing and deletion. Include data in:

- Forms, APIs, mobile/web SDKs, sensors, uploaded files, camera, microphone.
- Primary databases, caches, queues, search engines, and analytics warehouses.
- Logs, traces, crash reports, support tickets, screenshots, and exports.
- Backups, long-term archives, test environments, and vendor accounts.
- Computed attributes, embeddings, prediction scores, and inferred profiles if linkable to individuals.

For each flow, document the **data subject, purpose, source, recipients, storage location, linkability, and retention period**.

### Step 2 — Check Legal Categories and Policies

Compare each data group against applicable regulations on personal data, children, sensitive data, retention/sharing requirements, sector rules, and organizational policies. If the legal scope is unclear, mark **requires legal/privacy review**; do not self-conclude based on field names.

### Step 3 — Examine Risks and Potential Harm

Ask: "If this data is exposed, linked, altered, or used outside its purpose, who could be affected and how?" Consider **likelihood**, **severity of consequences**, number of people affected, child/vulnerable subjects, and recoverability after an incident.

### Step 4 — Determine Protection Level and Owner

Assign labels per organizational policy, such as `STANDARD`, `ELEVATED`, `RESTRICTED`. This is an **illustrative model**, not a default statutory classification. Designate approvers, safeguards, re-assessment intervals, and data access requirements.

### Step 5 — Apply Controls to Processing Flows

Implement collection reduction, authorization verification, encryption, export restrictions, retention, subject rights, minimal logging, and vendor controls commensurate with risk. Labeling data without changing how the system handles it **creates no real protection**.

### Step 6 — Test, Monitor, and Update

Test with synthetic data; verify network traffic, logs, backups, APIs, dashboards, and employee permissions. Re-assess whenever purposes change, data fields are added, new sources are linked, access is opened, SDKs are integrated, or vendors change.

```mermaid
flowchart TD
    A[Discover data sources and flows] --> B[Identify subjects / linkability]
    B --> C[Check applicable laws and policies]
    C --> D[Assess impact and processing context]
    D --> E[Select protection level and owner]
    E --> F[Apply lifecycle controls]
    F --> G[Test and monitor]
    G --> H{Change in purpose, data, or recipients?}
    H -->|Yes| A
    H -->|No| G
```

## 7. Practical Criteria for Data Risk Assessment

To align teams on classification, a **qualitative matrix** can be used. Assigning numeric scores to every field is unnecessary; qualitative assessment paired with clear rationale often matters more than an apparently precise number.

| Criterion | Assessment Question | Indicators to Consider |
| --- | --- | --- |
| **Nature of data** | Does it belong to a sensitive/special category? | Health records, biometric identifiers, financial data, credentials. |
| **Data subject** | Are children or vulnerable people involved? | Statutory age/age group, dependent circumstances, safety risks. |
| **Identifiability** | Does it identify an individual directly, indirectly, or via linkage? | Identifiers, location, timestamps, auxiliary data sources. |
| **Granularity and continuity** | Is the data a discrete point or a prolonged history? | Continuous GPS, minute-by-minute interaction logs, multi-year accumulated records. |
| **Purpose and usage impact** | Does the data merely support a feature or is it used to evaluate, predict, or decide? | Individual profiling, service prioritization, commercial sharing, or consequential decisions. |
| **Access / sharing scope** | How many employees, partners, or systems can read it? | Broad-access dashboards, third parties, bulk retrieval APIs. |
| **Recoverability** | If exposed or inaccurate, is it easy to replace and remediate? | Keys can be rotated; biometric templates or private history are hard to "change." |
| **Retention and accumulation** | How long does data persist, and are extra copies created? | Backups, logs, exports, test environments, multiple vendors. |
| **Potential consequences** | Can it cause financial loss, stigma, physical danger, or long-term harm? | Stalking, fraud, harassment, impact on educational/employment opportunities. |

### 7.1. Illustrative Protection Level Classification

| Internal Level | Characteristics | Hypothetical Examples | Suggested Minimum Safeguards |
| --- | --- | --- | --- |
| `STANDARD` | Personal data with routine risk under a well-controlled purpose | Support contact email with few fields, limited access and retention | Access control, secure transit, retention, transparency, and rights execution process. |
| `ELEVATED` | Data capable of higher impact when linked, exposed, or misused | Full address, detailed transaction history, account-level learning progress | Stricter permissions, export limits, access monitoring, appropriate encryption, field and retention reduction. |
| `RESTRICTED` | Specially sensitive data, involving children/severe risk, or high-consequence processing | Identifiable health records, identity documents, precise child location history | Segregation of duties, need-based access approval, deep auditing, layered encryption, DPIA/risk assessment, and sharing controls. |

**Do not downgrade a level merely because record counts are small or data is encrypted.** A single individual's health record can still cause severe consequences if exposed. Conversely, aggregated processing properly assessed as anonymous may carry different risks than record-level data. Final decisions rely on policy and law, not treating an example table as mechanical rules.

### 7.2. Protection Level of a Combined Dataset

If an `orders` table contains ordinary emails and a `medical_delivery_note` field, do not label the entire table "safe" based on the majority of columns. Special fields require separate protection; if field-level access cannot be separated, **the entire dataset or system must be handled at the risk level appropriate for the most sensitive accessible part**.

Protection levels can also increase due to scale and usage: a pseudonymized click history accumulated over years and linked to a child's profile may be riskier than individual events.

## 8. Example: Inventorying an Online Learning Platform

Suppose a product helps students and teachers track assignment progress. The development team wants to add lesson recommendations and a class tracking dashboard.

| Data Field | Initial Purpose | Risks to Review | Handling Approach |
| --- | --- | --- | --- |
| Student ID | Link results to a learning account | Maps back to a specific child | Internal reference code; restrict mapping lookup permissions. |
| Full name, school/grade | Display class roster to teachers | Reveals identity and place of study | Display only to authorized group members; disallow public search. |
| Date of birth | Determine age-based features and rights when needed | Children's data, increases identifiability | Collect only when genuinely necessary; consider age brackets; limit retention. |
| Per-question score | Learning feedback | Exposes learning ability and interests | Accessible only to student, authorized representative/teacher by role; avoid use for ads. |
| Teacher remarks | Learning support | May contain health info, family circumstances, or sensitive descriptions | Guide against entering excess data; restricted permissions and content checks. |
| Detailed usage history | Debugging and product improvement | Builds a behavioral profile of the child | Prefer aggregated metrics; limit events, identifiers, and retention duration. |
| Profile photo | Account recognition | Child's photo may be copied/disclosed | Optional, non-public by default, control downloads/sharing. |
| Prediction "needs special support" | Suggest intervention | May create sensitive labels, bias, or affect opportunities | Review necessity, consequences, viewers, impact assessment, and human oversight. |
| Guardian email | Contact when needed | Links child to representative | Do not put in logs, advertising, or broad-access dashboards. |

**Good design does not start by collecting everything and encrypting later.** If a lesson performance report only needs class completion rates, aggregate on the server and restrict access to individual student lists. Without a necessary purpose, do not keep detailed clickstreams or psychological predictions about a child.

### 8.1. Sample Data Flow

```mermaid
flowchart LR
    A[Student / representative] --> B[Learning app]
    B --> C[API checking purpose and role]
    C --> D[(Learning record store)]
    C --> E[Reduced-granularity learning metrics]
    E --> F[Role-based dashboard]
    D --> G[Access, correction, deletion workflow per applicable conditions]
    C --> H[Minimal technical logs]
    I[Privacy / security owner] -.-> C
    I -.-> E
    I -.-> G
```

Do not send student names, assignment content, or teacher remarks to system monitoring tools merely for convenient debugging. If an AI or analytics system supports recommendations, data fed into it must be separately assessed for scope, purpose, linkability, recipients, and retention.

## 9. Safeguards Commensurate with Risk Level

### 9.1. Minimization and Purpose Limitation

Before adding a new field, ask **"How would the feature stop working if this field were not collected?"** If there is no specific need, drop collection. Where possible, replace full date of birth with an age bracket, precise location with an area, individual student data with appropriate statistics, or raw images with only the minimal features genuinely needed.

Do not repurpose information collected for a child's learning, healthcare, or safety into advertising, profiling, or other commercial purposes without verifying applicable conditions and processing choices.

### 9.2. Access Control and Segregation of Duties

Least privilege must be enforced across **APIs, databases, processing services, and operational tools**, not just by hiding UI buttons:

- Teachers may view data needed for students they are assigned to, not automatically all classes.
- Technical support staff may need error codes/request IDs, not counseling content or health records.
- Product analysts can use aggregated reports without individual child histories.
- Server accounts have permission to decrypt sensitive fields only when the service genuinely requires it.
- Data export tasks or bulk queries require limits, monitoring, and risk-based approval.

For specially sensitive information, enforce controls over who accesses it, for what purpose, when, and usage history; avoid shared accounts or unsupervised full-admin privileges.

### 9.3. Encryption, Pseudonymization, Masking, and Anonymization

| Measure | Contribution | Limitation |
| --- | --- | --- |
| **TLS / encryption in transit** | Reduces eavesdropping risk across communication hops | Recipients can continue processing data after decryption. |
| **Encryption at rest** | Protects data on disks, backups, snapshots per threat model | Applications with read access can still see plaintext. |
| **Application / field-level encryption** | Restricts certain direct database read paths | Requires key management, decryption authorization, and log/memory controls. |
| **Display masking** | Limits visible fields on support screens and reports | Underlying records still need protection at the source. |
| **Pseudonymization** | Reduces exposure of direct identifiers and limits some linking paths | Can be re-linked; typically still personal data. |
| **Appropriate aggregation / anonymization** | Reduces or removes identifiability when properly evaluated | Small groups, rare values, or auxiliary sources can cause re-identification. |

Do not use "encrypted" or "hashed" as an excuse to bypass transparency, data subject rights, retention limits, or sharing controls.

### 9.4. Logging and Monitoring

The system should record **who accessed which resource type, with what outcome, and when** at an appropriate level to detect abuse without copying full records into logs. For example, use `event=student_record_viewed`, `actor_ref`, `resource_ref`, `purpose_code`, `outcome`; do not log student remarks or medical results.

Audit logs may still contain identifiers linkable to individuals, so they require access control, retention limits, and corresponding protection. Specifically never log OTPs, passwords, tokens, raw biometric data, or sensitive record contents.

### 9.5. Data Sharing and Vendors

Before sending data to partners/SDKs/analytics tools, determine:

1. Which exact fields does the partner need, and for what purpose?
2. Can aggregated data, pseudonymous IDs, or in-house processing be used instead?
3. Can the data be linked with accounts or information from other customers?
4. Where is the data stored, for how long, and can it be exported/onward-shared?
5. How are data restriction/deletion workflows and data subject rights supported?

For children's data and sensitive data, do not enable behavioral sharing with ad or analytics tools by default simply because an SDK offers that feature.

### 9.6. Retention and Data Deletion

Retention periods must be tied to purpose and applicable obligations; retention should not default to indefinite. Inventory must cover databases, caches, uploaded files, CSV exports, logs, backups, and third parties. Upon receiving a valid deletion request, it must be possible to locate relevant copies and apply the appropriate process. If part of the data must be retained for a valid obligation, explain why and restrict processing under applicable conditions.

## 10. Example Classification Rules Checkable in Code

The model below illustrates **labeling by schema and purpose** and does not independently determine all legal obligations. Implementation requires consensus across engineering, security, and privacy owners.

```ts
type ProtectionLevel = "STANDARD" | "ELEVATED" | "RESTRICTED";

type DataField = {
  name: string;
  relatesToChild: boolean;
  legalSensitive: boolean;
  highlyIdentifying: boolean;
  highImpactContext: boolean;
  linkedBehaviorHistory: boolean;
};

function classifyField(field: DataField): ProtectionLevel {
  // Illustrative policy: law/child subject/severe impact
  // can raise protection requirements; context review is always needed.
  if (
    field.legalSensitive ||
    field.highImpactContext ||
    (field.relatesToChild && field.highlyIdentifying)
  ) return "RESTRICTED";

  if (
    field.relatesToChild ||
    field.highlyIdentifying ||
    field.linkedBehaviorHistory
  ) return "ELEVATED";

  return "STANDARD";
}

const fields: DataField[] = [
  {
    name: "student_medical_note",
    relatesToChild: true,
    legalSensitive: true,
    highlyIdentifying: true,
    highImpactContext: true,
    linkedBehaviorHistory: false
  },
  {
    name: "course_completion_rate_by_class",
    relatesToChild: false,
    legalSensitive: false,
    highlyIdentifying: false,
    highImpactContext: false,
    linkedBehaviorHistory: false
  }
];

for (const field of fields) {
  const level = classifyField(field);
  console.info({ field: field.name, level }); // Do not log data values
}
```

**Note:** Evaluation flags are the result of a review process; do not trust client-declared values. The sample code is not a standard classifier, does not guarantee that all data involving children must automatically receive the same internal tier, and does not replace legal advice. A `STANDARD` result does not mean data can be freely shared or needs no protection.

### 10.1. Enforcement Must Reside at Data Access Points

Merely setting a `RESTRICTED` label in a catalog is insufficient. APIs and data stores must perform real authorization checks:

```text
function readSensitiveField(actor, resource, purpose):
    requireAuthenticated(actor)
    requireAuthorizedRole(actor, resource)
    requireApprovedPurpose(actor, purpose)
    requirePolicyAllowsAccess(resource.protectionLevel, actor, purpose)
    auditAccessWithoutSensitiveContent(actor, resource.id, purpose)
    return fetchOnlyNecessaryFields(resource)
```

Authorization mechanisms must be tested at the record level, field level, export functions, and bulk queries. Representative or teacher permissions must be verified by actual relationship and scope, not inferred from account type alone.

## 11. Transparency and Data Subject Rights

For sensitive data or children's data, notices should state more clearly the data types, purposes, reasons for necessity, who can view it, recipients, and retention periods. When users are children, age-appropriate content and presentation may be needed; where representatives are involved, each party's role must be clarified under applicable rules.

### 11.1. Rights to Support in Design

Depending on applicable law, data subjects or valid representatives may have rights such as:

- Being informed about processing activities.
- Accessing or receiving a copy of data within the requested scope.
- Requesting correction of inaccurate information.
- Requesting deletion, restriction, or objecting to certain processing when eligible.
- Changing/withdrawing consent for consent-based activities.
- Lodging complaints or inquiring about processing decisions affecting rights and interests.

**Do not assume adults can demand access to all private content of a child.** Representative rights, the child's best interests, confidentiality of certain services, and the child's evolving autonomy may require evaluation under specific laws and circumstances. The system must verify role and scope properly before displaying or exporting records.

### 11.2. Ability to Locate and Process Data Upon Request

If a system lacks a data map, a deletion request may miss logs, exports, caches, copies, or partner-processed data. **Data lineage** is needed: knowing where data originates, to whom it was transferred, and which copies remain. Rights fulfillment must not result in generating additional exports containing sensitive information sent over insecure channels.

## 12. When Is a Privacy Impact Assessment Needed?

A Privacy Impact Assessment (or corresponding procedure under applicable law) helps identify risks before introducing sensitive data, children's data, or high-consequence processing into a product.

Indicators requiring in-depth assessment review:

- A service primarily directed at children or collecting detailed profiles about children.
- Collection of health, biometric, identity document, or high-impact private information.
- Continuous location/behavioral tracking, or combining data across multiple sources or devices.
- Using inference to classify or make decisions with significant impact on people.
- Sharing detailed data with multiple vendors, transferring data across processing jurisdictions, or opening bulk retrieval access.
- Retaining data for long periods or difficulty supporting deletion, correction, and processing restriction.
- Adding data sources capable of re-identifying individuals from a dataset previously considered low-risk.

### 12.1. Guiding Questions for a DPIA/PIA

| Question | Evidence to Collect |
| --- | --- |
| Who are the subjects, and are children or vulnerable groups involved? | Description of target users, geography, relevant age groups, and purpose. |
| Is there legally special data or high-impact data? | Reviewed classification inventory, sources, and data fields. |
| Why is each field necessary? | Necessity justification, less intrusive alternatives considered. |
| Can sensitive facts be inferred through linkage? | Linkage diagram, re-identification analysis, and auxiliary data. |
| Who can read/use/share it and for what purpose? | Permission matrix, vendor contracts, API enforcement points. |
| How long is data kept and how many copies exist? | Retention, logs, exports, backups, third-party systems. |
| What are the consequences if data is exposed or misused? | Impact scenarios and potential harm for each group. |
| What are the mitigations and residual risks? | Security testing, privacy review, approval decision, and monitoring plan. |

When risk has not been reduced to an acceptable level, the implementation team must consider **changing the design, collecting less, restricting usage, or halting the processing purpose** per applicable procedures and obligations. Do not use a user's click on consent to skip an impact assessment.

## 13. Common Mistakes in Identifying Data Requiring Higher Protection

| Mistake | Why Is It Dangerous? | Remediation |
| --- | --- | --- |
| Relying only on column names like `email` or `health` | Misses sensitive data in free-text notes, photos, files, or SDK events. | Inspect data semantics and inventory actual processing flows. |
| Using only statutory sensitive lists to decide protection | Unlisted data can still cause major harm in context. | Combine legal assessment with contextual impact assessment. |
| Assuming pseudonymous IDs or hashes make data anonymous | Can be looked up or linked using auxiliary data. | Assess re-identification risk, keep keys/mapping tables separate, and restrict permissions. |
| Treating model-inferred data as non-personal data | Predictions can still tie to a person and cause consequences. | Classify inferred attributes, evaluate accuracy, and govern usage purpose. |
| Assuming representative consent permits sharing all child data | Consent has specific scope, conditions, and legal requirements. | Identify basis/purpose per activity; respect child and representative rights. |
| Collecting full DOB/documents broadly just to check age | Creates unnecessary new stores of identifying data. | Design age assurance commensurate with risk and minimize storage. |
| Encrypting only the database while ignoring logs and backups | Sensitive data can leak through monitoring systems/exports. | Track all copies, control access, and audit data in telemetry. |
| Applying one protection tier system-wide without functional separation | Unnecessary personnel can read sensitive fields via APIs or dashboards. | Enforce access control at service, record, field, and purpose levels. |
| Keeping student/identity data indefinitely "to improve the product" | Accumulates risk and prolongs incident impact. | Set purpose-based retention, delete copies, and re-assess before new uses. |
| Classifying only once when creating the database | Data, purposes, SDKs, recipients, and linkability change continuously. | Embed review into feature design, schema changes, releases, and integrations. |

## 14. Testing and Quality Control of Classification

Paper assessments must be verified against the live system:

1. **Choose synthetic test data:** Create completely fictitious student records, health records, identity data, and routine data for testing. Do not put real data into test environments just to check.
2. **Compare with actual schemas and flows:** Check APIs, SDKs, databases, data warehouses, logs, caches, queues, exports, backups, and recipients.
3. **Test unauthorized access:** Support staff accounts, other-class teachers, analytics services, or other users must not see sensitive fields.
4. **Test data linkage:** Check whether pseudonymous IDs, timestamps, grade/school, and area can re-identify students in small reports.
5. **Test sharing limits:** Inspect requests to SDKs/partners, payloads, and whether children's data is transmitted to off-purpose vendors.
6. **Test retention/deletion:** When purpose ends or a valid request arrives, locate and process records in primary systems, caches, exports, and recipients per procedure.
7. **Re-assess upon changes:** Adding fields, ML models, analytics packages, public APIs, or user roles can all elevate risk.

### 14.1. Contextual Authorization Testing

| Scenario | Expected Outcome |
| --- | --- |
| Teacher A accesses a student record in Class B | Denied unless verified authorization for Class B exists. |
| Support agent views a child's login error | Sees only event code and needed technical info; no password or academic scores. |
| Analyst views completion rate for a very small group | Individual inference risk must be evaluated; apply appropriate thresholds/aggregation. |
| Crash SDK automatically sends a screenshot containing student info | Blocked or scrubbed before sending; incident has a remediation workflow. |
| Teacher downloads a class roster with medical info fields | Exports only permitted fields; action is controlled and audited. |
| Representative requests to view child's record | Verify representative authority and accessible data scope by context/law. |
| User requests eligible data deletion | Execute or coordinate within proper scope, handling copies and corresponding retention obligations. |

## 15. Case Study Exercise

An English-learning platform for students collects full name, date of birth, school name, grade, representative email address, per-lesson scores, and teacher notes. The app also records minute-by-minute precise GPS location and sends all events to an advertising SDK "to analyze learning effectiveness." Teacher notes sometimes contain health information or family circumstances. The system retains all data indefinitely; the customer support dashboard can view entire profiles.

**Prompts:**

1. Identify at least six data groups or activities requiring heightened protection review.
2. Why can't this simply be labeled "ordinary learning data"?
3. Propose ways to reduce collection, adjust access control, handle the SDK, and set retention periods.
4. Design three tests to confirm the classification controls actually take effect.

**Reference Solution:**

1. Student/child profiles, date of birth, school/grade and identifiers, representative email, per-lesson results, free-text remarks potentially containing health/family circumstances, continuous precise GPS, linkable events via SDK, and inferred learning-effectiveness profiles all require review.
2. Combining fields enables re-identification and builds a highly detailed behavioral profile of a child; health or family details in notes elevate risk. Classification depends on **subject, content, and actual purpose**, not product name.
3. Stop collecting GPS unless serving an essential function; use aggregated or reduced-granularity learning metrics; stop sending child-identifying events to the ad SDK outside an authorized basis; scope teacher access by class and support access to minimum privilege; encrypt and control logs; define retention, backups, deletion mechanisms, and subject-request handling. Review child data processing conditions and conduct an impact assessment before changes.
4. Support accounts cannot view medical notes; network inspection shows no GPS or student IDs sent to the ad SDK without proper basis; eligible deletion requests are executed per workflow across primary systems, copies, and recipients.

## 16. Implementation Checklist

- [ ] Identified data subjects, including children or vulnerable individuals.
- [ ] Reviewed special data categories under applicable laws/policies, without applying one universal definition across all markets.
- [ ] Inventoried direct, indirect, inferred, third-party data, and all copies.
- [ ] Assessed re-identification potential when combining IDs, timestamps, location, school/grade, devices, and other sources.
- [ ] Examined severity, scale, retention duration, sharing scope, and consequences of exposure or misuse.
- [ ] Minimized collection and selected less intrusive alternatives where the purpose can still be met.
- [ ] Designed clear notices, processing bases, and context-appropriate child/representative rights.
- [ ] Assigned protection levels and accountable owners; established a review process when adding fields/purposes/recipients.
- [ ] Protected data across APIs, databases, caches, logs, backups, and exports; restricted bulk access.
- [ ] Configured encryption, key management, masking, or pseudonymization per appropriate risk model.
- [ ] Controlled partners/SDKs, minimum sharing, and third-party data processing requirements.
- [ ] Defined retention, deletion workflows, and subject rights support under applicable conditions.
- [ ] Checked risks from analytics, behavioral profiling, and automated inference, especially with children's data.
- [ ] Conducted a PIA/DPIA or equivalent assessment when required, documenting residual risks and mitigation plans.
- [ ] Tested actual permissions, network transmissions, logs, synthetic-data handling, and deletion of copies.

## 17. Key Takeaways

**Data requiring higher protection is determined by nature, subject, and processing context.** Categories such as health information, biometrics, identity documents, financial data, children's records, and private inferences demand careful review; yet even a random ID or GPS stream can carry major risk if linkable to a real person. Proper classification must lead to action: collect less, explain transparently, restrict users and recipients, protect with appropriate engineering controls, set retention limits, support data subject rights, and conduct privacy impact assessments. **Privacy by Design starts before collection and continues until data is deleted or processing ends.**

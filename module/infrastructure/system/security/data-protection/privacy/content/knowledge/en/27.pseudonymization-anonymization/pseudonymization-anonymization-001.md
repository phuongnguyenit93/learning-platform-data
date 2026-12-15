# What Is Pseudonymization

> **Chapter:** Pseudonymization and Anonymization  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Core Topic:** Understanding the nature of *pseudonymization* (replacing or processing identifiers so that additional separately protected information is required to attribute data back to an individual), its limitations, how to design and verify it in real systems, and how it differs from *anonymization*.

A learning platform wants to analyze course completion without letting the analytics team know each person's name, email, or phone number. The engineering team replaces the email field with a value like **learner_8724**, stores the mapping table in a separate system, and sends learning events to the data warehouse. Analysts can still link events belonging to the same code to calculate retention rates, yet knowing who the person is requires authorized access to the mapping table. This can be a valid **pseudonymization design**, provided the additional information is genuinely separated and protected, and the remaining fields do not easily reveal identity.

However, if the analytics team also has read access to the mapping table, the code is generated via **SHA-256(email)** without a key, or the dataset still retains full birth dates, granular postal codes, and very rare behavioral sequences, replacing email can create a **false sense of security**. An individual can still be identified or linked across external sources without needing the mapping table.

**Pseudonymization does not mean data has become anonymous.** It is a useful safeguard for **reducing direct attribution to individuals and limiting blast radius when a dataset is improperly accessed**, yet it is only effective when paired with access controls, key/mapping separation, purpose limitation, data minimization, sharing governance, retention/deletion, and linkage risk assessment.

This lesson belongs to the **SECURITY_DATA_PROTECTION_PRIVACY** module, focusing on privacy protection across the **entire personal data lifecycle**: purpose specification, collection minimization, transparent notice, data subject rights, Privacy by Design, data recipients, retention/deletion, and privacy impact assessments. When studying pseudonymization, ask not merely **"did we rename the field?"**, but **"who can still identify whom, by what means, for what purpose, and under what controls?"**

> **Legal and Terminology Note:** One reference example is the concept of *pseudonymisation* in GDPR Article 4(5): data can no longer be attributed to a specific data subject without the use of additional information, provided that such additional information is kept separately and subject to technical and organizational measures preventing unauthorized attribution. Under GDPR logic, pseudonymized data generally remains **personal data** if it can be attributed to a person using additional information or reasonable means. This serves as a conceptual example; **it does not assume GDPR applies to every activity in Vietnam**, nor does it replace identifying definitions, obligations, and processing conditions under applicable local law in each case. Terms such as "bút danh hóa", "giả danh hóa", or "mã hóa định danh" may be used inconsistently in practice; this lesson uses **pseudonymization** to avoid confusion with anonymization and encryption.

## 1. Learning Objectives

Upon completing this lesson, learners will be able to:

1. Explain **what pseudonymization is** and why replacing email with a code is insufficient to conclude data is well protected.
2. Distinguish pseudonymization from **anonymization, masking, hashing, encryption, tokenization, aggregation**, and **synthetic data**.
3. Identify **direct identifiers, indirect/quasi-identifiers, mapping tables, additional information, linkage keys**, and re-identification risks.
4. Analyze threats including **singling out, linkability, inference, dictionary attacks, join attacks, and cross-dataset linkage**.
5. Select an appropriate approach among **random codes with mapping tables, keyed HMAC, suitable encryption, and tokenization services** based on product needs.
6. Design **key/mapping separation, IAM, purpose partitioning, tenant isolation, usage logs, key rotation, and retention**.
7. Explain why pseudonymized data still requires governance over **purpose, lawful basis, notice, data subject rights, and deletion**.
8. Diagram processing flows and threat/risk models for data used in **analytics, AI, testing, logs, and third-party sharing**.
9. Create **data contracts, control registers, and test evidence** to verify pseudonymization effectiveness.
10. Write honest conclusions: **within what scope identifiability was reduced, who can still link records, and what residual risks remain**.

## 2. Core Definition of Pseudonymization

### 2.1. "Cannot Be Attributed Without Additional Information"

Consider the source data:

| student_id | email | course_id | progress |
| --- | --- | --- | --- |
| 1042 | learner.one@example.invalid | COURSE-A | 80% |
| 2093 | learner.two@example.invalid | COURSE-A | 40% |

The analytics team receives only:

| pseudonym | course_id | progress |
| --- | --- | --- |
| P-K7A2 | COURSE-A | 80% |
| P-H3D9 | COURSE-A | 40% |

Separate mapping table:

| source_ref | pseudonym |
| --- | --- |
| 1042 | P-K7A2 |
| 2093 | P-H3D9 |

Both emails and codes are **synthetic data**. In a sound design, analysts cannot read the mapping table; operators managing the mapping table cannot by default download entire learning histories. When fulfilling data subject rights, an authorized workflow coordinates scoped lookup as needed.

**The key point** is that analytics data **cannot directly attribute records to a person without separately stored and protected additional information**. Renaming columns or masking UI elements does not establish this separation.

### 2.2. What Is "Additional Information"?

Additional information may include:

- A **user_id ↔ pseudonym** mapping table.
- A secret key used to compute **HMAC** from an original identifier.
- Decryption keys and metadata identifying subjects.
- Combinations with other datasets held by the organization.
- Reference tables at a vendor or another tenant.
- Insider knowledge of staff or public data enabling cross-referencing.

There does not have to be a two-column table named **mapping_table**. Whenever reasonable means exist to link a code back to an individual via supplementary resources, pseudonymization must be evaluated across the **entire context and everyone with access**.

### 2.3. Additional Information Must Be Protected Separately

A poor architecture:

> The analytics dataset uses **pseudonyms**, yet the mapping table sits in the same database, under the same read account, same backups, and same export files.

A stronger architecture:

> The dataset lives in an analytics zone with restricted permissions. The mapping table resides in a separate **identity/pseudonymization service** with IAM, purpose approval, query controls, managed keys, and access logging. No one has permission to arbitrarily join them without an approved task.

**Separating by table name is insufficient** when the same technical account can read both.

### 2.4. Pseudonymization Does Not Require Eliminating All Event Linkage

One legitimate goal of pseudonymization is **allowing events of the same person to be joined within a necessary scope**, such as measuring course retention rates, while reducing identity exposure. If per-person linkage is unnecessary, **aggregation or stronger data minimization** may be preferable.

### 2.5. Not Every Strange String Is a Pseudonym

Values like **USER0001**, **hash:3a...**, **UUID**, or **token_abc** may simply be alternative identifiers. You must determine:

1. How can that value be traced back to an individual?
2. Who has permission to do so?
3. Does other data still reveal the person?
4. Can the code link records across multiple sources or purposes?
5. How are keys/mappings separated and protected?

Pseudonymization quality cannot be judged by **string appearance alone**.

### 2.6. Direct and Indirect Identification

**Direct identifiers** may include name, email, phone number, or context-specific identification numbers.

**Indirect identifiers / quasi-identifiers** may include age, birth date, geographic bounds, occupation, timestamps, device traits, travel routes, or rare behavioral combinations. Individual fields may not pinpoint a person, yet **their combination can narrow down to a single individual**.

For example, even with names deleted, a record stating "the sole learner in small class X, logged in at 02:03 on day Y, who posted publicly at the same hour" can easily be attributed to a person.

### 2.7. Pseudonymized Data Can Still Be Personal Data

Under many legal frameworks, the ability to re-link via additional information or reasonable means keeps the dataset within personal data protection scope. Consequently:

- Do not drop processing bases/conditions automatically.
- Do not transfer data freely to arbitrary vendors.
- Do not treat replaced IDs as justification for indefinite retention.
- Do not automatically waive access, rectification, erasure, or other applicable rights.
- Do not label data **"anonymous"** in contracts, PIA/DPIA records, or notices without a corresponding assessment.

## 3. Comparing Pseudonymization and Anonymization

### 3.1. Different Goals

**Pseudonymization** reduces direct attribution to identity within a scope and relies on protecting additional information; controlled retrieval may remain available for legitimate purposes.

**Anonymization** aims to process data so that an individual **can no longer be identified by means considered reasonably likely in the applicable context and law**, factoring in external linkage risks, technology, and actors. Anonymization carries a stricter practical/legal evaluation threshold than swapping IDs; it is not a permanent property gained merely by deleting a name column.

### 3.2. Comparison Table

| Criterion | Pseudonymization | Anonymization |
| --- | --- | --- |
| Can information allowing attribution back to an individual exist? | **Yes**, must be protected separately | Goal is no longer identifiable by reasonable means per assessment |
| Can events of the same person be joined? | Usually **yes** if needed | Statistical structure may remain, yet identifiability must be assessed separately |
| Mapping table / keys | Usually present or a linkage method exists | Cannot retain a mapping table and simply call data anonymous |
| Automatically exits personal data law scope? | **No** | Only when genuinely meeting legal/contextual criteria |
| Prominent risks | Mapping exposure, cross-purpose linkage, quasi-IDs | Singling out, external source linkage, attribute inference |
| Appropriate use | Controlled per-person analytics; identity-separated operations | Aggregate reports, statistics not needing individual distinction |
| Can be re-identified by design? | Possible via authorized workflow | Should not rely on "unlocking" identity like pseudonymization |

### 3.3. There Is No "100% Anonymization" From a Single Operation

A table missing emails can still contain unique behaviors. A large dataset today may become linkable with newly published public sources tomorrow. Evaluating anonymization requires examining **purpose, recipients, external data, technology, risk level, singling out/linkability/inference potential, and updates as context evolves**.

Not every far-fetched scenario using unrealistic technology carries equal weight; the **reasonable means** standard and assessment rigor must align with law, science, and vetted context.

### 3.4. Removing Identity From Field Names Is Not Enough

Example table:

| hashed_email | exact_birth_date | workplace | rare_diagnosis |
| --- | --- | --- | --- |
| 8f3… | 1992-04-17 | A small facility | Rare diagnosis |

Even without knowing the email, exact birth date, workplace, and rare condition can let recipients **infer identity from public information**. You must inspect **all remaining attributes**, not solely the hashed field.

### 3.5. Pseudonymization and Anonymization Can Be Distinct Steps

A sound pipeline:

1. Replace direct IDs with pseudonyms before sending events into an analytics environment.
2. Coarsen time/location fields and strip superfluous data.
3. Compute aggregate statistics over sufficiently large groups.
4. Assess re-identification risk of outputs prior to publication.
5. Publish only vetted outputs rather than distributing pseudonymized tables to everyone.

**Step 1 does not make Step 4 unnecessary.** When the goal is purely aggregate counts, totals can be computed at the source without creating person-level event datasets beyond necessity.

### 3.6. "Non-personal Data" Is a Scoped Conclusion

If a team assesses that a specific report has genuinely been anonymized under applicable law/context, the conclusion should state **data version, methodology, intended recipients, external sources considered, residual risks, and conditions of change**. Never extrapolate one report's conclusion to declare every other dataset from the same pipeline anonymous.

## 4. How Does Pseudonymization Differ From Hashing, Encryption, and Masking?

### 4.1. Hashing an Identifier

Hashing (e.g., SHA-256) algorithmically converts input into a digest string. However, emails and phone numbers belong to **guessable/collectible value spaces**. Anyone holding an email list can hash each candidate and compare. Therefore:

> **Unkeyed SHA-256(email) ≠ well-protected pseudonymization.**

Hashes do not require decryption to fall to a **dictionary attack**. A public per-record salt may hinder bulk matching in certain scenarios yet **does not automatically make data anonymous**; suitability depends on purpose and threat model.

### 4.2. Keyed HMAC

**HMAC** applies a secret key when deriving codes from data, making it difficult for parties lacking the key to compute matching values against candidate lists. It can be useful for stable pseudonyms when scoped joins are needed. However:

- If the key leaks, codes can be recomputed for candidates and matched.
- Deterministic HMAC on identical input/key produces identical output → **linkability**.
- Unnormalized emails (case or Unicode differences) can produce different outputs.
- Sharing one key across too many groups allows per-person codes to join data across purposes.
- Storing the key alongside the dataset or in code repos defeats separation.

**HMAC is a tool, not a guarantee that an entire dataset is properly pseudonymized.**

### 4.3. Encryption

Encryption protects confidentiality and in some designs enables authorized decryption. If data is encrypted yet **analysts possess the key**, it fails to achieve intended identity separation. Encryption can serve as a component of pseudonymization when **key segregation, IAM, and remaining fields** are properly designed.

Encrypting an entire file and emailing the key in the same message **does not meaningfully reduce recipient access to the data**.

### 4.4. Tokenization

**Tokenization** generally replaces original values with tokens and stores or manages reverse lookup in a service/vault. Tokens can be:

- Randomly generated and unpredictable.
- Persistent within a defined scope.
- Time-bound and usage-conditioned.
- Reversible solely via a controlled API.

Yet tokenization alone is insufficient if the vault and dataset share permissions, tokens use predictable IDs, or remaining columns disclose individuals.

### 4.5. Masking / Redaction

For example, displaying **n***@example.invalid** or ****1234**. This reduces UI exposure while original data remains in the backend. If the system still returns full emails in JSON responses and masks only in the frontend, protective value is severely limited.

### 4.6. Aggregation

Instead of keeping individual histories, reporting "850/1,000 learners completed course A" reduces personal granularity. Still, very small groups, differencing query sequences, or overly granular statistics can enable inference. Aggregation does not automatically prove anonymization; output risk must still be evaluated.

### 4.7. Synthetic Data

Artificial data can assist dev/test without using real people's records. However, if generated directly from real datasets in ways that memorize unique patterns or copy contents verbatim, disclosure risks persist. You must evaluate **generation source, similarity, and inversion potential**; never treat the "synthetic" label as an automatic compliance waiver.

### 4.8. Quick Comparison

| Technique | Nature | What Must Not Be Assumed |
| --- | --- | --- |
| Unkeyed SHA-256 | Deterministic hash function | Cannot be matched given candidate values |
| Keyed HMAC | Keyed authentication digest with secret key | No longer linkable or re-identifiable |
| Encryption | Confidentiality protection with key | Key holders cannot learn identities |
| Tokenization | Replacement with token, usually vault-backed | Token is guaranteed not to link a person |
| Masking | Partial hiding in presentation context | Backend or exports removed the data |
| Aggregation | Summarizing multiple records | Individuals cannot be inferred in any group |
| Anonymization | Processed result no longer identifiable per evaluated criteria | Dropping a single column suffices |
| Pseudonymization | Separating identifiers/attribution info with safeguards | Data has exited protection scope |

## 5. Why Do We Need Pseudonymization?

### 5.1. Reducing Identity Exposure for Teams Needing Only Functional Data

A team building content recommendations may need **sequences of completed lessons** without needing emails or addresses. Using pseudonyms separated from the identity vault restricts data mart users from recognizing individuals.

### 5.2. Limiting Blast Radius When a Dataset Leaks

If a data mart holds no direct identifiers and mappings/keys are genuinely protected, immediate row-to-person attribution is reduced. Still, **quasi-identifiers, unique behaviors, leaks from other sources, and attacker access** govern residual impact.

### 5.3. Separating Duties Within the Organization

Support may need identities to assist individuals; Data Science may need only pseudonymized metrics; Privacy/DSR coordinates lookups in valid cases. Need-based segregation reduces **concentrated privileges** and misuse risks.

### 5.4. Limiting Exposure When Using Vendors

If a processor only computes over event sets, pseudonyms can be supplied instead of direct identifiers. Still, recipients may infer identities via content, behavior, or private datasets; **permissions, roles, purposes, and transfer/sharing conditions** must be re-evaluated rather than relying solely on NDAs.

### 5.5. Supporting Per-Person Analysis When Genuinely Needed

Some tasks require knowing **whether person A returned on day two** without knowing who A is. A purpose-scoped persistent pseudonym enables measuring retention/funnels while reducing identity exposure. If only aggregate rates are needed, retaining no ID is a superior minimization choice.

### 5.6. Not a Tool to "Legitimize" New Purposes

Pseudonymization **does not automatically authorize** reusing learner data for advertising, AI training, or individual profiling beyond original purposes. Processing bases/conditions, notices, rights, and other limits must still be evaluated.

## 6. Threat Model: Identification, Linkage, and Inference

### 6.1. Singling Out — Isolating a Person From the Crowd

Without knowing a name, a recipient can determine "this is **one unique individual** in the data" via rare action sequences or locations. A persistent pseudonym makes building long-term profiles even easier.

### 6.2. Linkability — Connecting Records or Datasets

If two systems share pseudonym **P-123**, a recipient can join learning data with purchase behavior despite lacking names. Privacy impact can be high if this enables profiling. Designs should apply **per-purpose, per-tenant, per-recipient, or per-dataset pseudonyms** whenever cross-scope linkage is unneeded.

### 6.3. Inference — Deducing Sensitive Attributes

Behavior can reveal health conditions, beliefs, financial hardship, or other traits even without dedicated columns. For instance, attendance times at a specialized support class can suggest personal circumstances. Reducing direct identifiers does not automatically eliminate all inference risks.

### 6.4. Dictionary Attack Against Unkeyed Hashes

An attacker with one million common emails can compute SHA-256 for each and compare against exposed `hashed_email` values. Mathematical inversion is unnecessary; **candidate matching** suffices. The same applies to phone numbers or identifiers with guessable domains.

### 6.5. Join Attack With Public Data

A learning dataset drops names while keeping **event timestamps, rare course titles, and workplaces**. Someone posting their study schedule or certificate photo publicly enables cross-referencing. Assessments must consider **reasonable auxiliary sources**, not just formal column schemas.

### 6.6. Collusion and Key Compromise

Two teams prohibited from joining data might share mapping tables or keys. A service account granted read access to both the data mart and identity vault likewise breaks separation. **Organizational structure** and effective permissions matter as much as algorithms.

### 6.7. Statistical Query Attacks

An interface returning only aggregates can still be exploited by tweaking filters to deduce information about one person, especially in small groups. Evaluate **query limits, minimum group size, access controls, differencing defenses, and disclosure limitation methods** where appropriate.

### 6.8. Recipient-Dependent Risk

A dataset may be hard for a researcher without external data to re-identify, yet straightforward for an advertiser holding device graphs, cookies, and location histories. Never conclude "unidentifiable" without **specifying who is assessed and what means they hold**.

## 7. Choosing Pseudonym Types by Purpose

### 7.1. Random Codes With a Mapping Table

The organization generates a sufficiently unpredictable random value per subject within a scope and stores the relationship to the source ID in a protected **vault**. When approved linkage is required, an authorized service performs the lookup.

Pros:

- Reveals no input structure like sequential IDs.
- Supports **distinct pseudonyms per recipient/purpose**.
- Supports revoking or rotating codes per requests and policies.
- Separates reverse lookup from analytics systems.

Risks:

- Mapping vault becomes an exceptionally sensitive asset.
- Overly broad vault read rights negate benefits.
- One shared token still enables linking across datasets.
- Deleting mappings does not automatically erase **pseudonymized datasets** or indirect identifiers.

### 7.2. Keyed HMAC for Deterministic Codes

HMAC fits when **the same pseudonym is needed for the same input within a scope** without storing a full per-person mapping table. For example, generating tokens for internal user IDs used in a course A data mart.

Critical conditions:

- Secret key with sufficient entropy, managed by a key management system.
- Never embed keys in clients, query URLs, CSV files, source code, or logs.
- Isolate keys/contexts by tenant, purpose, or recipient.
- Clear input normalization policy to prevent accidental misattribution.
- Manage key versioning, rotation, and legacy data handling.
- Ensure dataset consumers cannot compute arbitrary HMACs for candidate identifiers.

HMAC does not require a decryption operation for re-identification risks to arise: a system permitted to **compute tokens from raw identifiers** can still probe or expose relationships.

### 7.3. Rotating Pseudonyms Over Time

Instead of keeping one pseudonym forever, codes can rotate per period:

- Per session.
- Per campaign.
- Per course.
- Per reporting period.
- Per research project.

This approach reduces long-term profile linkage when unnecessary, though it can prevent **multi-period retention** calculations. Define the exact problem first; never choose rotation solely because it sounds secure.

### 7.4. Per-Recipient Pseudonyms

An AI vendor may receive **AI-P-…**, analytics **AN-P-…**, and email delivery another identifier. Without an approved mechanism, parties cannot join the same person directly by code.

Yet if both still share **timestamps, device IDs, or unique behavioral sequences**, indirect linkage remains possible. Secondary attributes must also be minimized.

### 7.5. Per-Tenant Pseudonyms

In multi-tenant SaaS, identical source user IDs or emails can collide between tenants A and B. Token design must prevent **cross-tenant correlation and authorization bypass**. Bind tenant scope into identification and IAM rather than merely prepending a client-editable prefix.

### 7.6. Reversible Codes vs. Codes Without a Reverse API

A mapping table allows lookup from token back to source ID via a workflow. HMAC lacks direct decryption, yet parties holding the key/source can recompute matches. In both cases, evaluate **who actually possesses attribution capability** and indirect paths.

### 7.7. Choosing the Minimum Stability Needed for the Purpose

| Need | Pseudonym Scope to Consider | What Must Be Checked |
| --- | --- | --- |
| Aggregate completion counts | Pseudonym may be unnecessary | Can totals be computed at the source? |
| Tracking retention within one course | Course-scoped persistent pseudonym | Do not join with finance or other courses unnecessarily |
| Multi-course experience analysis | Approved project/business-scoped pseudonym | Purpose, retention, and permissions |
| Sharing with grading evaluation vendor | Per-vendor / per-batch token | Does the vendor hold auxiliary data to join? |
| Supporting data subject rights | Workflow-resolvable mapping | Proper authority, audit, and limits |
| Security incident tracking | Short-lived / permission-restricted trace ID | Account for duration and security purpose |

## 8. Architecture Separating Identity and Behavioral Data

### 8.1. Diagram of a Simple Model

~~~mermaid
flowchart LR
    U[Application / Account Service] --> I[(Identity store)]
    U --> P[Pseudonymization service]
    P --> V[(Mapping vault / KMS)]
    P -->|Pseudonym, minimal fields| A[(Analytics data mart)]
    A --> R[Authorized analysts]
    D[Authorized DSR workflow] -->|Case ID and scope| P
    D -->|Lawful erasure/rectification requests| A
    S[Security / Privacy] -->|Controls, review, audit| P
    S -->|Monitor permissions and events| V
    I -. No direct access .-> R
    V -. No direct access .-> R
~~~

This diagram is a training framework and does not confirm that components placed inside the same cluster are properly segregated. You must verify actual **IAM, service identities, network policies, key access, admin privileges, backups, logs, and vendors**.

### 8.2. Identity Store

Stores fields required for authentication/account operations per purpose. Do not treat it as a convenience warehouse for all teams to access full personal profiles.

### 8.3. Pseudonymization Service

Responsibilities may include:

- Generating random codes or computing HMAC per design.
- Enforcing tenant/purpose/recipient scopes.
- Managing code versions and states.
- Restricting issuance/lookup permissions per workflow.
- Recording minimal audit logs with actor/role and purpose.
- Coordinating deletion/rotation and error handling.

This service must not expose a **"resolveAnyToken"** API to all staff or analysts.

### 8.4. Mapping Vault

Must be governed as a high-risk zone:

- Separated read/write permissions.
- MFA/privileged access per policy.
- Restricted and monitored network paths.
- Encryption at rest/in transit and dedicated key management.
- Restrictions on bulk export operations.
- Access auditing and anomalous query detection.
- Equivalent protection for backups and restores.
- Justified mapping retention/deletion logic.

### 8.5. Data Mart

Should not contain unneeded direct identifiers. Monitor **schema drift, free-text fields, exact timestamps, IPs, device identifiers, and rare data**, as these can defeat pseudonymization even when primary IDs are replaced.

### 8.6. Authorized Re-linking Workflow

Occasionally a code must be attributed back to an individual to:

- Rectify/erase data under applicable rights.
- Investigate scoped security incidents.
- Fix data errors capable of harming individuals.
- Fulfill specific validated obligations.

The workflow requires **purpose, accountable owner, approval, query limits, evidence ID, and minimized logs**. Never treat analytical curiosity as valid justification to look up identities.

### 8.7. Multi-Domain Systems Require Real Separation

Merely creating two schemas **identity** and **analytics** in the same database while giving one superuser account to ETL, BI, and every notebook makes separation largely cosmetic. Inspect **effective permissions** of service accounts, backup rights, observability, and system administrators.

## 9. Purpose Partitioning and Anti-Cross-Linkage Principles

### 9.1. Pseudonyms for Purpose A Do Not Automatically Apply to B

Learners informed of or consenting to course progress analytics does not authorize joining that code with purchase histories to infer financial status without meeting corresponding legal conditions and purposes.

**An organization-wide persistent ID** is a primary source of cross-purpose profiling risk.

### 9.2. Domain Separation

With HMAC, input messages can include **format version, tenant ID, purpose ID, and source identifier** with unambiguous encoding. Example:

~~~text
HMAC(key_for_analytics,
     encode("v1", "tenant-7", "course-retention", "user-1042"))
~~~

If components are concatenated using delimiters that can appear inside data without escaping rules, serialization-level collisions can occur. Use **length-prefixed or reliable structured serialization** in production.

### 9.3. Domain Separation Does Not Replace Access Control

Even with distinct keys per purpose, a team allowed to invoke the token-generation service for arbitrary IDs can still link datasets. Restrict **who can request codes for whom and for what purpose**.

### 9.4. Avoid Using the Same Pseudonym Style Everywhere

If CRM, warehouse, support, AI, and marketing all share **global_user_id** under the pseudonym label, recipients can combine datasets. Per-domain mappings joined only upon approval limit arbitrary merging.

### 9.5. Indirect Columns Must Still Be Managed

Even with different pseudonyms per purpose, two sets sharing **IP addresses, exact locations, or timestamp sequences** can still be joined. Protect secondary attributes by:

- Coarsening time/location precision when unneeded.
- Stripping free text containing names/emails.
- Aggregating events where appropriate.
- Suppressing small groups and rare outliers.
- Gating query/export rights and reviewing outputs.

### 9.6. When Cross-Purpose Joining Is Needed

Legitimate needs exist, such as rights fulfillment or authorized fraud detection. Use a **dedicated workflow** specifying processing conditions and permissions rather than unlocking global joins for every analyst.

### 9.7. "Minimum Linkage" Principle

When building a dashboard, ask: "To answer this business question, **how long must an activity sequence remain linked to one individual?**" If weekly rates suffice, do not generate multi-year persistent codes covering someone's entire digital life.

## 10. Key, Mapping Table, and Lifecycle Management

### 10.1. Keys Are Sensitive Assets

If an HMAC key or encryption key leaks, parties with candidate lists can compute/decrypt values and re-link codes to identities. Therefore **KMS/HSM, IAM, environment management, logs, and rotation procedures** often matter more than choosing a strong-sounding algorithm name.

### 10.2. Keep Keys Out of Exposed Locations

Avoid:

- Hardcoding in source repos.
- Shipping inside frontend/mobile apps.
- Placing in config files exported with datasets.
- Sending via email, tickets, or chat.
- Writing plaintext secrets into logs/traces.
- Sharing keys across dev, staging, production, and vendors.
- Allowing analysts to read keys directly from notebooks.

### 10.3. Key Rotation

Changing keys can cause **the same input to yield a new pseudonym**, breaking joins or splitting one person into two IDs. Designs must:

1. Define rotation triggers: scheduled policy, suspected compromise, scope change.
2. Attach a non-secret **key version**.
3. Identify which data marts/sets require regeneration and downstream dependencies.
4. Control how long old keys remain needed for reconciliation.
5. Avoid retaining old keys indefinitely when counter to purpose/conditions.
6. Re-evaluate permissions, key backups, and re-identification risks.
7. Verify DSR paths continue operating after rotation.

### 10.4. Key Destruction Does Not Erase All Data

Deleting an HMAC key prevents recomputing pseudonyms from source IDs that way, yet **datasets holding persistent codes and behaviors** remain. Deleting an encryption key can enable crypto-erasure in proper architectures, yet does not erase exported plaintext or key copies. Never mark data "anonymized" solely because a key was destroyed.

### 10.5. Mapping Table Deletion

Deleting mapping rows can reduce re-linking capability for one system, yet:

- Mapping table backups may persist.
- Other join paths may exist in logs/other vaults.
- Analytics data may remain indirectly identifiable.
- Premature mapping loss can prevent fulfilling rectification/erasure rights for still-linkable data.

Design around **real obligations and lifecycles**, rather than using mapping deletion as a shortcut to evade rights requests.

### 10.6. Two Distinct Retentions

Manage separately:

- **Retention of pseudonymized data** in the data mart.
- **Retention of keys/mapping tables/additional information**.

When a data mart's purpose ends, dispose of it on schedule rather than keeping it indefinitely just because mappings remain retained. Conversely, mapping deletion must be assessed against DSR, backup, investigation, and data integrity impacts.

### 10.7. Vault Backups

If mapping vault backups are stored with broader access rights, production separation loses value. Verify **backup encryption, restore permissions, storage locations, retention, and access audits**, including debug copies.

## 11. Role of Access Control and Separation of Duties

### 11.1. Three Capabilities Requiring Separate Restriction

1. **Viewing pseudonymized datasets.**
2. **Viewing source identities.**
3. **Computing/resolving pseudonym ↔ identity.**

An analyst holding the first right should not automatically hold all three. An identity admin holding the second does not necessarily need behavioral histories. A DSR workflow combines both sources only under proper authority and scope.

### 11.2. Risks From Over-Privileged Admin Rights

A cloud root account can read databases, snapshots, keys, and logs; application-level table separation alone cannot eliminate that risk. Control **privileged access, break-glass, IAM, MFA, auditing, and independent review** proportional to risk.

### 11.3. Never Rely Solely on UI Approvals

A frontend "allow reidentify" button does not protect an API if the backend permits any client to call it with any token. Authorization must be enforced at the **server/service using verified caller identity and trusted decisions**.

### 11.4. Restrict Bulk Lookups

Resolving a single code for a rights request differs fundamentally from **exporting the entire mapping vault**. Implement rate limits, purpose checks, logging, approvals for large jobs, and anomalous query detection.

### 11.5. Vendor IAM

Vendors may operate KMS, vaults, ETL, or data marts. Verify who practically holds access alongside contractual/audit terms rather than trusting a "managed service" label. If a vendor accesses both datasets and mapping tables, re-evaluate linkage risk.

### 11.6. Control Data and Audit Logs Can Also Be Personal Data

Audit logs stating "employee X resolved pseudonym Y for request Z" link both employee and subject. Protect logs by purpose, access control, and retention; never record raw emails, ID numbers, or secrets merely to prove audit coverage.

### 11.7. Periodic Effective-Permission Reviews

Reading IAM policy documents is insufficient; audit active service accounts, stale tokens, export permissions, notebooks, scheduled jobs, and groups able to read backups. A sound permission diagram paired with flawed effective permissions defeats pseudonymization.

## 12. Attributes That Defeat Pseudonymization

### 12.1. Free Text

Support tickets, course feedback, comments, and AI prompts may contain:

- Full names or nicknames.
- Emails/phone numbers.
- Addresses, schools, employers.
- Identifying images or attachments.
- Sensitive details about third parties.

Replacing **user_id** with a token while keeping **ticket_body** verbatim can still directly expose identity.

### 12.2. Granular Location and Time

GPS traces, per-second login histories, travel routes, or rare event timestamps can easily join with public sources. If business needs only weekly/regional trends, reduce granularity.

### 12.3. Rare Attributes

A subgroup containing a single person of a specific age, occupation, or specialized course makes them identifiable without a name. Inspect rare combinations and sample counts.

### 12.4. Stable Device Identifiers

Pseudonymizing **account_id** while still transmitting **advertising IDs, cookie IDs, static IPs, or fingerprints** allows recipients to link behavior. Classify every identifier, not solely fields Product labeled as PII.

### 12.5. Context Outside the Dataset

Someone knowing a class schedule or a public social post can deduce who owns a record. Risk cannot be assessed merely by running **grep(email)** over a CSV.

### 12.6. Images, Audio, and Attachments

Photos can identify faces, OCR can extract names, audio can contain voices or self-introductions; file metadata can carry author and location. Record-level pseudonymization **does not make binary content unidentifiable**.

### 12.7. Embeddings and Inferred Features

Text/behavior embeddings or feature vectors may retain linkable or invertable information depending on models and data. Never assume "unreadable by human eyes" means anonymous.

### 12.8. Full-Context Analysis

To evaluate a dataset, build a **threat model**: who receives it, what they know, what sources they can join, what purpose requires attribution, and how each layer is defended. Certain cases warrant data reduction or aggregation over pseudonymization.

## 13. Example in Learning Analytics

### 13.1. Analytical Problem

The platform wants to know **whether learners taking course A complete course B within the same program**. Analysts do not need names, emails, or phone numbers to compute transition rates.

### 13.2. Minimizing the Input Dataset

Source fields might include:

| Field | Original Purpose | Needed in This Data Mart? |
| --- | --- | --- |
| user_id | Account management | Can replace with pseudonym |
| email | Login/contact | **No** |
| phone | Contact/verification | **No** |
| full_name | Profile display | **No** |
| course_id | Course analytics | **Yes** |
| completion_status | Completion analytics | **Yes** |
| event_timestamp_seconds | Event tracking | Day/week may suffice |
| source_ip | Security/connectivity | **No** for this purpose |
| support_text | Dispute resolution | **No** |
| pseudonym_for_course_analytics | Scoped transition tracking | Usable if needed |

### 13.3. A Sound Flow

1. Data owner defines purpose and required data.
2. Privacy/Legal reviews processing conditions and notices/rights under law.
3. Engineering extracts only **course_id, status, and coarsened timestamps**.
4. Pseudonym service issues **program-analytics-scoped codes**, not organization-wide IDs.
5. Dataset enters a restricted warehouse with TTL and export controls.
6. Analysts compute rates, cohorts, and trends.
7. Publishable outputs are reviewed for small-group risks and aggregated further if needed.
8. Upon purpose end or valid rights request, workflows handle dataset and mapping appropriately.

### 13.4. Why Not Simply Use MD5(email)?

MD5 is unsuitable for protecting identifier confidentiality; more importantly, **emails are guessable from lists**, making unkeyed hashes easy to match. Separately protected keyed HMAC or random tokens are stronger, yet indirect fields and access controls remain necessary.

### 13.5. When Analytics Does Not Need Per-Person Tracking

If the question is simply "How many learners completed Course A this month?", **compute the sum at the source** and supply only privacy-appropriate totals. Do not build a multi-million-row pseudonym table to answer a single number.

### 13.6. Proportionate Internal Statement

Do say:

> "The course analytics data mart excludes direct emails or names; identifiers are replaced by program-scoped pseudonyms, with mappings and lookup permissions protected separately. The data continues to be governed as potentially personal data due to residual linkability and indirect attributes."

Do not say:

> "Names were encrypted so the data is completely anonymous; any department may freely reuse it."

## 14. Applications in Development and Testing

### 14.1. Why Using Production Data for Testing Is Risky

Dev/test environments typically feature broader permissions, verbose debug logs, multiple vendor tools, and frequent staff turnover. Copying a production database and swapping names may still leave email hashes, addresses, behavioral histories, and identifiable attachments intact.

### 14.2. Prefer Synthetic Data When Appropriate

When testing application logic, **independently generated synthetic data** lowers risk compared to transforming real people's records. Ensure unique production strings are not inadvertently copied.

### 14.3. When Real Statistical Characteristics Are Needed

Some tests require realistic distributions, skew, or edge cases. Options include:

- Generating synthetic samples from permitted statistics.
- Reducing granularity and dropping rare records.
- Pseudonymizing needed records in a controlled environment.
- Using small samples under appropriate conditions and permissions.
- Testing re-identification potential prior to moving into dev/test.

**Pseudonymization does not replace authorization to use production data in testing.**

### 14.4. Data Seeding and Debug Logs

If seed scripts retain **original_user_id** or emails in comments, test artifacts, screenshots, or logs, separation breaks. Inspect the entire pipeline:

**Production extract → Transformation → Sandbox dataset → CI artifact → Logs → Backups → Cleanup**.

### 14.5. Developers Do Not Need Production Keys

Giving production HMAC keys to all developers to generate test pseudonyms is poor design. Use **independent test keys**, test accounts, and fake data; if production data migration is required, run it inside a trusted boundary with restricted permissions—never expose production keys to dev environments.

### 14.6. Limiting Source Combination

A QA team might hold a pseudonymized learning database alongside a Support list containing real emails. If identical codes or timestamps/IDs permit joining, re-identification becomes possible. Enforce **separation of roles, purposes, and data streams**, not just environment names.

### 14.7. Cleanup and Retention

Once testing finishes, delete datasets, artifacts, snapshots, notebooks, tickets, and caches per policy. Never assume pseudonymized test data can stay indefinitely on personal laptops.

### 14.8. Functional Impact Testing

Pseudonymization can alter ID lengths/formats, breaking foreign keys, uniqueness, and joins. Tests should cover **scoped uniqueness, canonical input encoding, collision handling, purpose/tenant alignment, and versioning**. Do not compromise data correctness while increasing privacy protection.

## 15. Applications in Logs, Monitoring, and Observability

### 15.1. Logs Are Commonly Overlooked

A service may pseudonymize **user_id** in Analytics events while still logging:

- URL queries containing emails.
- Request bodies with names and addresses.
- Authentication tokens.
- Identifying headers or cookies.
- Support ticket bodies.
- Stack traces holding sensitive values.

When log vendors ingest these payloads, data mart pseudonymization fails to reduce log-channel risk.

### 15.2. Incident Monitoring Rarely Needs Direct Identifiers

Many logs can use:

- Random per-request Correlation IDs.
- Tenant/security-purpose-scoped pseudonyms.
- Resource types and status codes.
- Error categories, latency, and timestamps.
- Activity rates by region or feature.

Add real identifiers only when genuinely needed for validated purposes under proper permissions.

### 15.3. Pseudonyms in Logs Can Link Over Time

A fixed code persisting across years and services enables detailed behavioral profiling. Evaluate **log scope and retention**: use session- or period-scoped codes when long-term tracking is unneeded, paired with controlled attribution for authorized investigations.

### 15.4. Never Log Keys or Mapping Tables

Debugging a pseudonymizer by logging **input email, HMAC secret, and output token** nullifies protection. Use fake fixtures and unit tests rather than logging real data.

### 15.5. Log Data Carries Subject Rights

Depending on law and purpose, logs can remain personal data subject to retention/exemptions and individual rights. Never exclude logs simply because a vendor labels them **telemetry**.

### 15.6. Concrete Scenario

**Before:** API error logs `"user learner.one@example.invalid failed payment 123456"`.

**After:** System logs `"request_id REQ-FAKE-007, operation payment-check, status validation-error"`; if per-person correlation is needed for investigation, use an **authorized case-scoped pseudonym**.

This example uses fake data and does not suggest hiding mandatory audit details where retention obligations apply.

### 15.7. APM Vendors

Do not assume APMs receive only "technical metrics". Inspect request attributes, span tags, custom dimensions, body capture, processors/subprocessors, processing regions, and retention. Pseudonymize at the source prior to transmission where possible and lawful rather than relying on post-ingestion masking plugins at the vendor.

## 16. Pseudonymization in AI, Models, and Vectors

### 16.1. Swapping Names Before Prompting Is Insufficient

A passage like:

> "Anonymous learner P-482 is the only student in course X at company Y and submitted medical records on date Z."

can still allow identity inference without names or emails. For AI, assess **context, free text, rare attributes, prompts, outputs, logs, embeddings, and processing locations**.

### 16.2. Data Paths to Map

| AI Activity | Processable Data | Control Point |
| --- | --- | --- |
| Prompt construction | Tickets, profiles, histories | Minimize fields, strip unneeded direct/quasi-IDs |
| Inference | Prompts and retrieved context | Vendor, region, purpose, terms |
| Logging | Prompts/outputs and metadata | Content retention? TTL? Access rights? |
| Embedding | Text/features | Linkability or retrieval inversion risk? |
| Retrieval index | Chunks and source pointers | Tenant/user access scoping |
| Fine-tuning | Training datasets | Sources, basis, memorization risk |
| Output storage | Summaries/answers | Re-identifiability, retention, and rights? |

### 16.3. Pseudonymization Is One Layer

Even with direct identifiers replaced by tokens, models can infer details from **content or features**. Additional controls include:

- Stripping unnecessary context from prompts.
- Summarizing free text or using structured templates.
- Scoping retrieval by tenant and permissions.
- Avoiding prompt logging when unneeded/unpermitted.
- Checking outputs for information disclosure.
- Enforcing retention limits and deletion paths.
- Screening for statutory PIA/DPIA when risk is high.

### 16.4. Do Not Label Embeddings Anonymous

Human-unreadable vectors are not inherently unlinkable to source records, reconstructible, or immune to model-based inference. Assess **purpose, recipient auxiliary data, and specific threats**.

### 16.5. When Individuals Must Be Contacted Back

An AI study assistant might need to deliver feedback to a real account. This can run via an **authorized workflow and scoped mapping**, rather than injecting emails and identities into prompts. Still, document which system rejoins data and audit who can resolve it.

### 16.6. Training on Pseudonymized Datasets

Do not assume models trained on pseudonymized data fall **outside personal data scope**, or that all outputs are safe. Evaluate memorization, training example leakage, attribute inference, individual rights, and remediation paths.

## 17. Combining With Data Minimization and Purpose Limitation

### 17.1. A More Important Question Than "How Should We Encode?"

> "**Do we actually need to know this is the same person** to solve this goal?"

If not, persistent pseudonyms may be unnecessary; aggregate statistics or unlinkable data can reduce risk further.

### 17.2. Minimize First, Then Pseudonymize

Do not ingest full profiles and merely swap IDs afterward; at the source, **drop unneeded fields**, coarsen time, aggregate, and select minimal events. Pseudonymization covers what strictly requires linkage—it does not legitimize over-collection.

### 17.3. Tag Datasets With Purpose IDs

Datasets should carry **purpose, owner, processing basis/conditions, retention, recipients, and rights policy**. Tokens do not replace this metadata and accountability.

### 17.4. Do Not Keep Processing Simply Because Re-identification Is Hard

Once an analytics purpose concludes, handle retention/deletion of pseudonymized data; never keep it because "there are no names anyway."

### 17.5. Combining Methods

Stronger than a standalone hash:

1. Drop email and phone number.
2. Replace IDs with purpose-scoped codes.
3. Coarsen timestamp precision.
4. Suppress overly small groups in public reports when needed.
5. Enforce IAM, query controls, and retention limits.
6. Test linkability against datasets recipients actually hold.

### 17.6. Architectural Privacy by Design

Ask at design time:

- Who needs to see identities?
- Who needs only tokens?
- Who is authorized to join datasets?
- If keys/vaults leak, what is the impact?
- If a user requests rectification/erasure, how do we locate pseudonymized records?
- If a vendor changes regions or purposes, what must be re-assessed?

Only when these questions have architectural answers and evidence does pseudonymization become an **operational privacy control**.

## 18. Pseudonymization and Data Subject Rights

### 18.1. Not a Way to Evade Rights Obligations

In many cases, pseudonymized data remains attributable to individuals, so statutory rights still apply: **notice, access, rectification, erasure, restriction, or other applicable rights**. Never stamp "pseudonymized = DSR does not apply".

### 18.2. How to Locate Data Upon Request

A workflow can:

1. Receive the request through an authorized channel.
2. Verify identity/authority proportionately.
3. Identify in-scope purposes and datasets.
4. Use an authorized identity/mapping service to find scoped pseudonyms.
5. Execute rectification/erasure/restriction across data marts and consumers.
6. Collect per-source evidence without duplicating excess data.
7. Account for mappings/backups/retention and statutory exemptions.
8. Respond accurately within verified scope.

### 18.3. Deleting Mappings First Can Cause Difficulties

If mapping tables are deleted while data marts retain indirectly linkable behavioral histories, organizations may **struggle to locate records needing erasure or correction**. Never destroy mappings arbitrarily just to claim "we no longer know who it is so rights do not apply."

### 18.4. Minimize Mapping Retention Once No Longer Needed

Conversely, keeping mappings indefinitely creates risk. Balance **ability to fulfill obligations, remediation needs, purpose, risk, and retention schedules** under real law. Plan lifecycles for both mappings and pseudonymized data.

### 18.5. Accuracy of Rectification

If source emails/identifiers change, `HMAC(email)` can produce a new code, leaving two disconnected profiles or orphaned legacy data. Use **scoped internal persistent IDs** when appropriate and govern identity changes/merges/splits via workflows rather than hashing emails ad-hoc.

### 18.6. Do Not Create a New DSR Store Containing All Data

Handling rights requests requires logs/evidence, yet full behavioral histories and mapping tables should not be copied into tickets for "convenience". Use request IDs, source inventories, verification outcomes, and scoped access.

### 18.7. Independent Recipients and Processors

When pseudonymized data is shared externally, rights responsibilities depend on **actual roles, law, and contracts**. Never assume direct deletion across an independent controller, nor skip coordinating with processors where law/contracts mandate.

### 18.8. Transparent Communication

An accurate phrasing:

> "We use substitute codes in certain analytics activities to reduce the likelihood that personnel viewing analytics data directly recognize accounts. This data remains protected and can be linked back to accounts through permissioned mechanisms when necessary for applicable purposes and obligations."

Do not tell users "all data was anonymized so you cannot request anything" while a mapping table still exists.

## 19. Retention, Deletion, and Handling Copies

### 19.1. Two Data Streams Requiring Coordinated Lifecycles

Manage both:

- **Behavioral/attribute data bearing pseudonyms** across analytics, AI, logs, and warehouses.
- **Additional information** including mappings, secrets, key metadata, and linkage IDs.

You cannot set retention solely on the data mart while ignoring the mapping vault, or vice versa.

### 19.2. When the Analytical Purpose Ends

Determine whether data must be erased, aggregated, or handled under other obligations; evaluate source data and all copies. Tokens do not turn logs, backups, and datasets into indefinitely retainable records.

### 19.3. Deleting Source Identifiers Does Not Delete Pseudonymized Data

If a source account is deleted while the warehouse retains token-linked behaviors, evaluate **whether data remains attributable by reasonable means** and which obligations/exemptions apply. Do not automatically conclude datasets became anonymous.

### 19.4. Code and Key Backups

A mapping or HMAC key backup can preserve linkability. When evaluating retention/deletion, inspect:

- Backup regions and retention windows.
- Personnel authorized to restore.
- Key escrow/versions.
- Restore guards preventing re-introduction of retired mappings beyond purpose.
- Verification evidence and limits.

### 19.5. Derived Datasets

After pseudonymization, data may be copied into notebooks, dashboards, CSVs, search indexes, or AI indexes. Derived copies require data lineage and aligned retention/deletion rules—not just purging the primary table.

### 19.6. Crypto-Erasure Is Not a Universal Deletion Policy

If data is encrypted under scoped keys, destroying the proper keys and all key copies can render ciphertext unreadable in appropriate designs. Yet plaintext in logs, exports, AI outputs, or differently keyed copies still requires handling. Never treat key destruction as a substitute for full copy reconciliation.

### 19.7. Valid Retention Exceptions

Certain purposes carry statutory retention obligations or exemptions; document **legal basis, scope, expiry/end criteria, and usage restrictions**. Never slap a blanket "legal hold" on an entire data mart when only a specific record is required.

### 19.8. Deletion Evidence

Record **dataset ID, version, purpose, source/consumer deletion results, mapping/key outcomes, backup/restore guards, exceptions, and approver**—without storing raw source identities inside evidence records.

## 20. Sharing With Vendors or Across Borders

### 20.1. Pseudonymization Does Not Eliminate Sharing Obligations

A pseudonymized dataset can still be personal data. Before sending to a vendor, verify:

- Who receives it and in what role?
- Processing purpose and corresponding conditions?
- Exact fields actually transmitted?
- Does the vendor hold auxiliary data enabling re-identification?
- Are additional processors/subprocessors or AI models involved?
- Processing locations and statutory transfer requirements?
- Retention, rights, and deletion support capability?
- Audit and incident response mechanisms?

### 20.2. Never Send Mappings or Keys Unless Needed

If a vendor only analyzes retention rates, they rarely need name↔token tables. Sending mappings alongside data defeats separation. If a workflow genuinely requires re-identification, apply **dedicated purpose, authority, permissions, and controls** rather than making it default.

### 20.3. Vendors Can Re-identify Using Their Own Data

An advertiser holding a device graph can link pseudonyms using IPs, timestamps, and behaviors even without the organization's mapping table. Risk must be evaluated in the **recipient's context**, not purely internally.

### 20.4. Do Not Use "Pseudonymized" as a Synonym for "Encrypted"

Contracts must specify **methods, scope, permissions, remaining fields, and processing commitments** rather than claiming "data anonymized/secured". Clarify that recipients may still receive personal-data-related records under applicable law.

### 20.5. Processing Locations and Access

Even without names, datasets may be processed outside expected regions by cloud providers, support staff, or subprocessors. Where transfer/notice obligations exist, assess per activity; **pseudonymization can mitigate risk without replacing mandatory legal transfer mechanisms**.

### 20.6. Verifying Vendor Evidence

Check:

- Data contract: strictly permitted fields.
- No unnecessary mappings/keys received.
- Access permissions and logs.
- Restrictions against linking datasets with external sources.
- Retention and deletion.
- Subprocessor/AI policies.
- Scoped test evidence or independent reports.

If a vendor fails to provide evidence for a key control, document the gap and escalate to authorized owners rather than marking it passed.

### 20.7. When Exposure Is Suspected

Exposed pseudonymized data does not automatically mean "no individual impact". Assess **re-linkability, external data, key compromise, indirect attributes, affected groups, and real consequences**. Investigation/notification duties depend on law and facts—there is no universal exemption.

## 21. Evaluating Risk and Effectiveness of Pseudonymization

### 21.1. Not Just a Checklist Checkbox

A record saying `"pseudonymization: yes"` without specifying transformed fields, custodians of additional information, and re-identification checks **is insufficient for technical conclusions**. Document verifiable facts.

### 21.2. Actor Model

| Actor | Accessible Sources | Risk Question |
| --- | --- | --- |
| Internal analyst | Data mart, dashboards, notebooks | Can they join to account profiles via other permissions? |
| DBA / Cloud admin | DB, backups, service accounts | Can they read both datasets and mappings/keys? |
| Analytics vendor | Transferred dataset, their own data | Can they use device graphs or market data to re-link? |
| Support | Identity store, tickets | Can they use pseudonyms to pull unneeded learning histories? |
| Attacker with data mart | Leaked CSV/warehouse | Are quasi-IDs or persistent tokens easy to match? |
| Attacker with vault/key | Exposed mapping or key | Can they attribute people across datasets/periods? |
| Dashboard user | Filtered aggregate metrics | Can repeated queries infer small-group info? |

### 21.3. Three Core Questions

1. **Singling out:** Can one unique individual be isolated?
2. **Linkability:** Can their behaviors/datasets be connected?
3. **Inference:** Can sensitive attributes be deduced without knowing names?

This is a practical analytical framework, not certification of meeting all anonymization criteria.

### 21.4. Variables Influencing Risk

- Dataset scale and observation window.
- Rarity of attributes or combinations.
- Time and location precision.
- Token stability.
- Joinable data sources.
- Read, export, and lookup controls.
- Vendor capability to use external data.
- Key architecture, backups, test environments.
- Shifts in technology or public sources.
- Impact if an individual is attributed.

### 21.5. Qualitative Assessment Matrix

| Situation | Risk Signal | Suggested Action |
| --- | --- | --- |
| Per-project random code, separate vault | Direct risk may be lower | Test IAM, backups, quasi-IDs, and external data |
| Unkeyed SHA-256(email) | Matchable against candidate lists | Consider keyed HMAC/tokens and purpose limits |
| Shared token across CRM and ads | Cross-purpose linkability | Split tokens by recipient/conditions |
| CSV with rare schedules | Singling out and link attacks | Coarsen granularity, group, restrict sharing |
| AI prompt containing free text | Names/indirect details intact | Contextual redaction, field reduction, review |
| Mapping vault shares permissions with data mart | Near-direct re-identification | Segregate permissions, workflows, auditing |
| Mapping exposed while dataset sits at vendor | Attribution risk spikes | Contain, planned rotation, incident assessment |
| Tiny-group statistics | Individual inference via aggregates | Query/output controls and re-assessment |

### 21.6. Consequences for Individuals

Look beyond corporate fines or reputation loss; examine risks of **exposing health, location, academic records, family status, fraud, harassment, discrimination, lost opportunities, or surveillance**. Pseudonymization reduces certain pathways without zeroing all harm.

### 21.7. Time and Environment Alter Risk

A dataset hard to identify today can become easily linkable if recipients acquire new public data, stronger models, or leaked mappings. Establish **re-assessment triggers** upon changes to schema, sources, recipients, retention, permissions, technology, or incidents.

### 21.8. Do Not Claim k-anonymity or Differential Privacy Without Substance

Models like **k-anonymity, l-diversity, t-closeness**, and **differential privacy** carry specific goals, assumptions, and limits; they **do not equal pseudonymization** and are not decorative badges. If applied, understand **quasi-IDs, adversary models, privacy parameters, query composition, scope, and test validity**. Setting `k=5` does not prove sensitive facts cannot be inferred or that data is anonymous.

## 22. PIA/DPIA and Privacy by Design

### 22.1. When to Screen for an Impact Assessment?

Depending on law/context, review deeply when pseudonymization supports:

- Health, financial, children's, or vulnerable-group records.
- Large-scale multi-service data combination.
- Prolonged location or behavioral tracking.
- Profiling/automated decisions with significant effects.
- Sensitive data sent to external vendors/AI.
- Persistent codes across purposes/tenants.
- Easy re-linking by numerous privileged users.
- Key/mapping exposure incidents or new identifying auxiliary sources.

No universal score or record count alone dictates PIA/DPIA obligations; evaluate **applicable law and real risk**.

### 22.2. Core Questions in PIA/DPIA

1. Which purpose truly requires per-person data linkage?
2. Why can aggregation/synthetic data not satisfy it?
3. Which fields remain direct/quasi-identifiers?
4. Who holds the dataset vs. mappings/keys?
5. Can recipients link with external datasets?
6. Who can request re-identification and via what workflow?
7. How long are data/mappings/keys retained?
8. How are users informed and how do they exercise rights?
9. If tokens, mappings, or keys leak, what are the consequences?
10. Which controls have operational evidence, and what residual risks remain?

### 22.3. Evaluating Alternatives

Compare options:

| Design | Data Stored | Functional Capability | Prominent Risks |
| --- | --- | --- | --- |
| Keep raw email in analytics | Email and behavior | Easy joins | Direct identity exposure, misuse |
| Unkeyed email hash | Hash and behavior | Stable joins | Dictionary attack, cross-linking |
| Purpose token + separate vault | Token and behavior | Scoped joins | Vault exposure, quasi-IDs |
| Tenant/purpose-keyed HMAC | HMAC and behavior | Scoped stable joins | Key compromise, persistent linkage |
| Source-side aggregation | Aggregate metrics only | Summary reporting | No per-person tracking; small-group risks |
| Independent synthetic data | Fake data | Dev/test | Check task fidelity and copying risks |

Select based on **necessity, rights, cost, value, and risk**—never assume one algorithm is universally optimal.

### 22.4. Documenting Decisions

Each decision should capture:

- Data flow/dataset identifier.
- Purpose and subject groups.
- Statutory processing basis/conditions.
- Pseudonymization method and scope.
- IAM/mapping/key architecture.
- Recipients and processing locations.
- Re-identification scenarios and mitigations.
- Retention, DSR, deletion.
- Test evidence and accountable owners.
- Residual risks, approvals, and re-assessment triggers.

### 22.5. Pseudonymization Is a Control, Not a PIA Conclusion

A PIA stating `"mitigation: pseudonymization"` must still demonstrate **concrete implementation and effectiveness**. If mappings ship inside the same export file, the control delivers no expected value.

## 23. From Threat Model to Implementation Controls

### 23.1. Mapping Threats to Controls

| Threat | Viable Control | Verification Evidence |
| --- | --- | --- |
| Analyst views mappings too | IAM role/vault separation, approvals | Access reviews and negative tests |
| Email hashes matched | Random tokens or keyed HMAC | Design, key access, scoped candidate-matching tests |
| Cross-vendor linkage | Per-recipient tokens, minimized schema | Data contracts, sample outputs lacking global IDs |
| Free-text re-identification | Contextual redaction, field reduction | Tests on fake samples containing names/emails |
| Rare quasi-IDs | Coarsening, grouping/output controls | Uniqueness analysis and inference tests |
| Key exposure | KMS/HSM, IAM, rotation, monitoring | Key access audits and incident drills |
| PII in logs | Schema allowlists, data scrubbing | Controlled log sampling |
| DSR cannot find tokens | Authorized mapping workflow | DSR tests on fixtures |
| Vault backup widens access | Backup IAM, encryption, retention | Config checks and restore tests |
| AI vendor gets excess payload | Field filters, privacy gate | Prompt and network egress tests |

### 23.2. Compensating Controls When Needed

Not every system immediately implements physical separation. Strengthen:

- Role- and task-based access grants.
- Short token lifetimes.
- Query/export ceilings.
- Monitoring and anomaly alerts.
- Tenant/purpose isolation.
- Encryption and secrets management.
- Independent audits and appropriate vulnerability testing.

**Never use paper compensating controls to ignore unassessed risks.**

### 23.3. Minimizing Damage Upon Key Compromise

Maintain runbooks identifying which datasets use affected keys/versions, external matching risks, access logs, containment steps, and planned rotation/migration. **Key rotation** does not make previously leaked data "un-leaked".

### 23.4. Environment Segregation

Dev/test must never use production keys. Scoped production keys reside in production KMS/HSM while test data uses independent fake keys. Inspect **CI secrets, notebooks, debug dumps, and observability**.

### 23.5. Post-Release Monitoring

Schema drift can inject **emails, IPs, exact locations, or free text** into data marts without pseudonymization. Enforce data contracts, automated checks, new-field alerts, and reviews upon vendor API updates.

### 23.6. Do Not Equate Security With Privacy

Strong secrets and IAM reduce unauthorized access, yet if an organization still joins learning records with ad targeting outside scope or retains data past expiration, privacy violations remain. **Security is an enabling condition, not a replacement for purpose limitation, minimization, transparency, and individual rights**.

## 24. End-to-End Pseudonymization Project Workflow

### 24.1. Twelve Steps

1. **Define purpose:** Why is per-person data needed and for how long?
2. **Inventory data:** Direct/quasi-IDs, free text, files, embeddings, and copies.
3. **Clarify roles:** Data owner, statutory controller/processor, recipients/vendors.
4. **Evaluate alternatives:** Aggregation, synthetic data, field reduction, or pseudonymization.
5. **Define threat model:** Who can access and link, and by what means?
6. **Choose techniques:** Random token/vault, HMAC, encryption, or suitable combination.
7. **Design separation:** IAM, vault/KMS, tenant/purpose domains, logs, and backups.
8. **Enforce data contract:** Export strictly needed fields; prevent source ID leakage.
9. **Functional testing:** Scope stability/isolation, rotation, collisions, error handling.
10. **Privacy testing:** Negative IAM, linkability, quasi-IDs, outputs, vendor access.
11. **Approval/release:** Confirm legal conditions, notices/rights, PIA/DPIA if needed.
12. **Operate and update:** Monitor, enforce retention/deletion, handle DSR, source/vendor shifts, and incidents.

### 24.2. Workflow Diagram

~~~mermaid
flowchart TD
    A[Data usage need] --> B[Define purpose and necessity]
    B --> C{Can aggregated/synthetic data suffice?}
    C -- Yes --> D[Prefer appropriate data minimization]
    C -- No --> E[Classify direct/quasi-IDs and recipients]
    E --> F[Threat model: who can link/re-identify?]
    F --> G[Select appropriate random token, HMAC, or tokenization]
    G --> H[Separate vault/keys, scopes, and permissions]
    H --> I[Minimize fields, handle free text, enforce schema contract]
    I --> J[Test functionality, privacy, and DSR]
    J --> K{Conditions and verification met?}
    K -- No --> L[Revise design or narrow scope]
    L --> F
    K -- Yes --> M[Approve and release within scope]
    D --> M
    M --> N[Monitor drift, vendor/key changes, and retention]
    N --> O[Re-assess upon trigger]
    O --> B
~~~

### 24.3. Never Allow "Transform Done = Auto-Export" Pipelines

An ETL job might replace IDs while leaving **email inside `extra_metadata`** or writing the mapping CSV to the same bucket. Release gates must inspect **actual payloads, permissions, data contracts, destinations, and periods**, not merely technical job status.

### 24.4. Approvals Must Come From Trusted Sources

A manually edited config flag `privacy_approved: true` by a developer does not constitute approval. Use permissioned workflows with audit trails, authoritative sources, and revocation upon change.

### 24.5. Responding to Deviations

Upon discovering exposed identifiers or misconfigured mapping/key permissions:

- Assess and restrict the flow under proper authority.
- Preserve necessary evidence.
- Identify affected datasets/subjects/recipients and timeframes.
- Assess re-identification risk and statutory obligations.
- Execute planned remediation/rotation.
- Re-verify and update PIAs/data maps/notices as needed.

Never declare risk eliminated merely because tokens were rotated.

## 25. Roles, RACI, and Approval Conditions

### 25.1. Participants

| Role | Primary Responsibilities |
| --- | --- |
| **Product/Business owner** | Define purpose, linkage needs, and product scope under authority |
| **Data owner/Governance** | Data classification, source-to-target lineage, and retention |
| **Privacy/Legal** | Review laws, processing conditions, notices, rights, and PIA/DPIA |
| **Security** | Threat modeling, key/IAM controls, monitoring, and incident response |
| **Engineering/Architecture** | Select techniques, token services, data contracts, and tests |
| **SRE/Operations** | KMS, backup/restore, infrastructure, and operational reliability |
| **Analytics/Data Science** | Deliver analytical results without requiring direct IDs |
| **Vendor/Procurement** | Contracts, recipients, subprocessors, and assurance evidence |
| **Support/DSR owner** | Intake rights requests and coordinate scoped lookups/erasure |
| **Audit/Risk** | Independent verification and exception oversight per policy |

### 25.2. Illustrative RACI

R = Responsible; A = Accountable decision-maker in the workflow; C = Consulted; I = Informed. **RACI does not determine statutory controller/processor roles**.

| Activity | Product/Data | Privacy/Legal | Engineering/Ops | Security | Analytics/Vendor |
| --- | --- | --- | --- | --- | --- |
| Define purpose and minimal data | **A** | C | C | I | **R** describe needs |
| Assess processing/sharing conditions | C | **A/R** | C | C | C |
| Threat model and protection design | C | C | **R** design | **A/R** protection risk | C |
| Key/vault/IAM separation & backend authz | I | C | **A/R** | C / testing | I |
| Verify quasi-IDs and linkability | C | C | R technical | **A** review | **R** analysis |
| Test DSR/retention/erasure | C | **A** rights scope | **R** | C | R with vendor |
| Approve new data usage | **A** business | R obligations | R controls | C | C |
| Handle key compromise | C | R obligations | **R** containment | **A/R** incident | C |
| Review vendor & processing region | C | R legal | C | C | **A/R** coordination |

### 25.3. Separating Token Issuers From Lookup Holders

Data mart admins may inspect the data mart without holding vault query rights. DSR staff may look up records via approved workflows without holding bulk mapping export privileges. This prevents **concentrating identity and behavior** in a single role.

### 25.4. Scope of Exception Decisions

An analyst asking for "real emails to debug faster" must state purpose, necessity, approver, and expiration. Never invoke urgency or convenience to turn off pseudonymization system-wide.

### 25.5. Post-Grant Monitoring

Permissions drift post-release as staff switch teams, vendors add support tiers, or service accounts receive wildcards. Review **effective permissions**, not solely initial diagrams.

### 25.6. Independence of Conclusions

In high-risk situations, seek review from someone who did not build the entire mechanism; at minimum, **evidence and conclusions should be checked by a distinct authorized role**, rather than the code author self-certifying.

## 26. Illustrative YAML: Pseudonymization Control Register

This template uses **fictional names, contains no real personal data, and holds no secret keys**. Any **pending** marker means unverified, not approved. Prior to real deployment, build authoritative data sources, accountable owners, and trusted approval flows.

~~~yaml
control_register_id: "PSEUDO-EXAMPLE-001"
module: "SECURITY_DATA_PROTECTION_PRIVACY"
chapter: "Pseudonymization và anonymization"
lesson: "Pseudonymization là gì"
processing_activity:
  name: "Phân tích tiến độ học tập theo chương trình"
  activity_reference: "ACTIVITY-FAKE-01"
  data_subjects: ["learner"]
  purpose: "Đo tỷ lệ hoàn thành và tiếp tục học theo khóa"
  processing_conditions_review: "pending_legal_assessment"
  notice_reference: "pending_approved_notice"
  pii_status_after_transform: "PSEUDONYMIZED_NOT_ANONYMOUS"
data_minimization:
  input_categories:
    - "account_reference"
    - "course_reference"
    - "completion_state"
    - "event_time"
  excluded_fields:
    - "email"
    - "phone"
    - "full_name"
    - "ip_address"
    - "free_text_comment"
  timestamp_granularity: "week"
  rare_attribute_review: "pending"
pseudonymization:
  method: "HMAC_SHA256_OR_APPROVED_VAULT_TOKEN"
  method_selection: "pending"
  domain_scope:
    tenant: "TENANT-FAKE-7"
    purpose: "course-retention"
    recipient: "internal-analytics"
  token_stability: "stable_within_defined_scope"
  key_reference: "kms-reference-not-secret"
  key_version: "pending"
  key_material_in_dataset: false
  key_material_in_logs: false
  mapping_store_reference: "approved-identity-vault-if_used"
  reversible_lookup_policy: "authorized-workflow-only"
  vault_access_review: "pending"
  privileged_access_monitoring: "pending"
transformed_dataset:
  dataset_reference: "course-events-pseudo-demo"
  data_store: "analytics-mart-demo"
  allowed_columns:
    - "purpose_scoped_pseudonym"
    - "course_reference"
    - "completion_state"
    - "event_week"
  direct_identifiers_present: false
  output_sensitivity: "personal_data_review_required"
  allowed_use: ["course-retention-analysis"]
  unrelated_use: "not_authorized"
  export_scope: "approved_roles_only"
linkage_risk:
  singling_out: "pending_review"
  cross_dataset_linkability: "pending_review"
  inference: "pending_review"
  external_information_of_recipient: "pending_review"
  source_and_period: "pending"
rights_and_lifecycle:
  dsr_reidentification_path: "pending_authorized_design"
  rectification_deletion_propagation: "pending_test"
  data_retention_rule: "pending_purpose_and_law_review"
  mapping_retention_rule: "pending"
  key_retention_and_rotation: "pending"
  backup_and_restore_review: "pending"
  vendor_deletion_support: "pending_if_applicable"
third_parties:
  recipients: []
  subprocessor_review: "pending_if_applicable"
  cross_border_review: "pending_if_applicable"
  vendor_linkability_assessment: "pending_if_applicable"
verification:
  test_references: []
  negative_iam_test: "pending"
  no_raw_pii_export_test: "pending"
  free_text_and_quasi_id_test: "pending"
  cross_purpose_linkage_test: "pending"
  key_rotation_test: "pending"
  dsr_test: "pending"
  schema_drift_test: "pending"
  backup_restore_test: "pending"
governance:
  business_owner: "learning-product-owner"
  data_owner: "data-governance-owner"
  technical_owner: "data-platform-owner"
  privacy_reviewer: "designated-privacy-role"
  security_reviewer: "security-assurance-owner"
  authorized_release_reference: null
  review_triggers:
    - "new_identifying_field"
    - "new_data_source_or_recipient"
    - "changed_key_or_mapping_permissions"
    - "new_ai_usage"
    - "change_in_purpose_or_retention"
    - "suspected_reidentification_or_key_compromise"
status: "NOT_APPROVED_FOR_RELEASE"
~~~

### 26.1. Why Record `PSEUDONYMIZED_NOT_ANONYMOUS`?

To prevent downstream teams from seeing tokens and assuming the dataset is unrestrictedly publishable. A company may still require an independent anonymization assessment for a **specific aggregate output**; source pseudonymization does not replace that assessment.

### 26.2. Key Reference Is Not the Key

Registers should hold only **references to keys in a managed system** and versions; never store plaintext secrets or exportable key material in YAML. Mapping/key access is a separate permission flow requiring review.

### 26.3. Scope Must Be Explicitly Recorded

A code stable only within **tenant–purpose–recipient** lowers cross-linking. If the real purpose requires joining across courses, define scope consistently; never rotate codes daily while quietly joining via a global mapping behind the scenes.

### 26.4. YAML Alone Does Not Prove Controls Are Effective

The field `direct_identifiers_present: false` is an assertion. Run **schema/payload tests and free-text checks**; new fields introduced via ETL can quickly invalidate assertions. On real sources, enforce appropriate permissions and minimization during checks.

### 26.5. Never Treat Pending Values as "Passed by Default"

If a vendor flow has unknown auxiliary data at the recipient, mark it **unverified** and assess per risk/conditions. Never treat missing evidence as safety.

### 26.6. Versioning by Data Lineage

Larger deployments can track **schema version, transformation version, key version, pipeline release, dataset snapshot, and test run ID** so when deviations surface, impacted datasets and recipients are immediately identifiable.

## 27. Illustrative TypeScript: Purpose-Scoped HMAC Pseudonym Generation

Server-side **Node.js** example using synthetic data; illustrates domain separation and key requirements. **Do not copy verbatim into production** without secrets management, canonical ID definitions, IAM, auditing, key rotation, and thorough testing.

~~~ts
import { createHmac } from "node:crypto";

type PseudonymScope = {
  tenantRef: string;
  purposeRef: string;
  recipientRef: string;
};

type KeyHandle = {
  version: string;
  // Retrieved from KMS / trusted zone for the specific purpose.
  // Never write this Buffer to logs or datasets.
  secret: Buffer;
};

function requireNonEmpty(label: string, value: string): string {
  if (!value || value.trim() !== value) {
    throw new Error("Invalid " + label);
  }
  return value;
}

function derivePurposeScopedPseudonym(
  subjectRef: string,
  scope: PseudonymScope,
  key: KeyHandle
): string {
  requireNonEmpty("subjectRef", subjectRef);
  requireNonEmpty("tenantRef", scope.tenantRef);
  requireNonEmpty("purposeRef", scope.purposeRef);
  requireNonEmpty("recipientRef", scope.recipientRef);
  requireNonEmpty("key version", key.version);

  if (key.secret.byteLength < 32) {
    throw new Error("Key must be generated and managed securely");
  }

  // Structured serialization prevents ambiguous component concatenation.
  // subjectRef is a scoped internal persistent ID, not a client email
  // lacking canonicalization rules.
  const encoded = JSON.stringify([
    "pseudonym-v1",
    scope.tenantRef,
    scope.purposeRef,
    scope.recipientRef,
    subjectRef
  ]);

  const digest = createHmac("sha256", key.secret)
    .update(encoded, "utf8")
    .digest("base64url");

  return "p1_" + key.version + "_" + digest;
}

// Illustrates scope semantics; do not invoke with a short fake key.
// Keys must come from an authorized KMS/HSM service, never sent to
// browsers, CSVs, logs, repositories, or dev environments.
//
// const pseudo = derivePurposeScopedPseudonym(
//   "USER-FAKE-1042",
//   {
//     tenantRef: "TENANT-FAKE-7",
//     purposeRef: "course-retention",
//     recipientRef: "internal-analytics"
//   },
//   trustedKeyHandle
// );
~~~

### 27.1. Why Use HMAC Instead of SHA-256(email)?

HMAC requires a secret key to derive tokens from candidates, preventing someone holding only the dataset from hashing email lists and matching them. Still, if **the key leaks or the HMAC API lacks access control**, lookup tables can still be built. Never treat HMAC as anonymization.

### 27.2. Why Include Tenant/Purpose/Recipient?

So codes across different scopes do not collide directly, curbing arbitrary joins across datasets. However, anyone holding the key and able to invoke HMAC across all scopes can still correlate; protect the service and IAM accordingly.

### 27.3. Why Encode as an Array?

Concatenating with **|** or **:** becomes ambiguous if inputs contain those characters. Structured serialization avoids input collisions; production requires standardized and tested **canonical serialization/normalization**, especially across multiple languages/platforms.

### 27.4. Length and Collisions

HMAC-SHA-256 yields sufficient output length for many engineering needs when implemented properly, yet still requires attention to **schema, encoding, uniqueness, truncation, and collision handling**. Never truncate to a few characters for UI readability and assume safety remains intact.

### 27.5. Key Version Is Not Proof of Security

Prefix **p1_vX_** tells the system which version applies; if an old key leaks, the prefix provides no defense. Never embed **secrets** in tokens or visible metadata.

### 27.6. Reverse Lookup Mechanism

HMAC offers no direct "decrypt". A DSR workflow holding a valid source ID can **recompute the corresponding token for the scope/key version** to locate records. Resolving from token back to ID may require a mapping vault or separately protected source data. Never let analysts submit candidate email lists to guess identities via an API.

### 27.7. Rotation Impacts Historical Data

Rotating keys causes the same ID to produce a different token. Establish policies for versioning, backfill/migration, old-key access, and rights/erasure execution; neither retain old keys indefinitely out of habit nor destroy keys prior to handling data still under obligations.

### 27.8. Limitations of the Example

This snippet does not verify **lawful basis, minimization, quasi-ID re-identification, API authorization, auditing, KMS access, backups, vendors, or schema changes**. Those require dedicated system controls and reviews.

## 28. Illustrative SQL: Separating Mapping Vault From Data Mart

This example depicts **schema and access principles** only, omitting engine-specific privilege grants. Production systems require dedicated engine selection, permissions, networking, KMS, encryption, auditing, and backups.

~~~sql
-- Fictional structure, containing no real personal data.
-- Two schemas do not automatically equal separated permissions:
-- IAM, DB roles, service accounts, and network policies are mandatory.

CREATE TABLE identity_vault_demo (
    scope_ref           VARCHAR(100) NOT NULL,
    source_subject_ref  VARCHAR(100) NOT NULL,
    pseudonym_ref       VARCHAR(120) NOT NULL,
    token_version       VARCHAR(20) NOT NULL,
    created_at          TIMESTAMP NOT NULL,
    PRIMARY KEY (scope_ref, source_subject_ref),
    UNIQUE (scope_ref, pseudonym_ref)
);

CREATE TABLE course_analytics_demo (
    purpose_scope_ref   VARCHAR(100) NOT NULL,
    pseudonym_ref       VARCHAR(120) NOT NULL,
    course_ref          VARCHAR(80) NOT NULL,
    completion_state    VARCHAR(32) NOT NULL,
    event_week          VARCHAR(10) NOT NULL
);

-- Analyst dataset: contains no email, name, phone, or source ID.
SELECT
    purpose_scope_ref,
    course_ref,
    event_week,
    COUNT(*) AS observed_events
FROM course_analytics_demo
GROUP BY purpose_scope_ref, course_ref, event_week;

-- Prohibit analysts from joining the vault by default; enforce
-- via server/DB permissions and policies, not merely by
-- omitting JOIN from documentation.
~~~

### 28.1. The Mapping Table Is a Protected Zone

Here, **identity_vault_demo** holds direct source-to-pseudonym mappings. If a BI account holds `SELECT` on both tables, pseudonymization loses separation for that account.

### 28.2. Not Every Method Needs a Vault

Deterministic HMAC may avoid storing per-person mapping tables, yet still requires managing keys, source IDs, and workflow-based re-linking. Random tokens require a well-designed vault.

### 28.3. Do Not Blindly Trust One Aggregate Query for Privacy

SQL `COUNT(*)` does not eliminate small-group or multi-filter inference risks. Before publishing reports, assess **outputs, recipients, rare groups, and external sources**.

### 28.4. SQL Schemas Omit Retention and Permissions

Real systems require lifecycle/retention, CRUD permissions, export controls, logs, backups, DSR, and schema change governance. Never use an SQL schema as certification that data is well pseudonymized or anonymized.

### 28.5. Do Not Retain Mapping Tables After Purpose Expiry

Set review schedules and triggers for the vault. Still, deleting mappings prematurely while the data mart retains linkable personal data can block rights execution; evaluate **both data streams together**.

## 29. Eight Practical Scenarios

The following scenarios are **hypothetical learning cases**, neither describing any real service's behavior nor stating universal legal obligations.

### Scenario A — Unkeyed Email Hashing Labeled Anonymous

**Context:** Marketing wants to share a learner list with a vendor. An engineer replaces emails with **SHA-256(email)** while keeping exact login times and course sequences, naming the file **anonymous_learners.csv** and proposing to skip DPA/assessment since "there are no emails".

**Analysis:** Emails can be guessed or harvested from external lists, hashed, and matched. Course sequences/timestamps also enable indirect identification. Anonymity is unsubstantiated, and pseudonymization does not waive sharing conditions.

**Remediation:**

1. Classify the vendor's true purpose and processing/sharing conditions.
2. Assess whether person-level data can be avoided or replaced with statistics.
3. If per-person linkage is needed, evaluate scoped keyed HMAC or vault tokens.
4. Strip unneeded timestamps/fields.
5. Test candidate matching, linkability, and vendor access.
6. Correct dataset names/metadata, contracts, and notices to match actual scope.

**Takeaway:** **Unkeyed hashes do not render emails anonymous by default.**

### Scenario B — Mapping Table Sitting in the Same Report Folder

**Context:** The Data team creates codes **P-0001**, **P-0002** for learners; event files omit names. However, **mapping.xlsx** with real emails sits in the same cloud drive folder, readable by everyone.

**Analysis:** Additional information is not protected separately. For anyone with folder access, attributing identities is trivial; a pseudonym column is purely cosmetic.

**Remediation:**

1. Revoke access and inspect already-shared copies.
2. Move mappings into a separate service/vault with IAM and export controls.
3. Check backups, sharing history, and public links.
4. Review remaining tokens/attributes and materialized risks.
5. Establish an approved lookup workflow.
6. Run negative access tests: analysts cannot open the vault.

**Takeaway:** **Protecting "additional information" is a core requirement, not decoration.**

### Scenario C — Same Token Across Education and Advertising

**Context:** The learning platform uses a persistent **pseudonym_id** for progress analytics. Later, the ads team wants to reuse the same code in ad systems to measure per-person revenue. The ad vendor holds device, cookie, and behavioral data across multiple platforms.

**Analysis:** A persistent code enables cross-context linkage and profiling even without names. The vendor may hold auxiliary sources for inference. Renaming a column does not legitimize a new purpose.

**Remediation:**

1. Evaluate purpose and legal conditions of the new activity.
2. Determine whether person-level data is needed or aggregate metrics suffice.
3. Do not share a global code by default.
4. If permitted, consider per-recipient/scoped tokens and minimize fields.
5. Review notice, choice/rights, retention, and vendor terms.
6. Test linkability against data the recipient practically holds.

**Takeaway:** **A shared token acts as a cross-purpose data join key.**

### Scenario D — Small Dataset Identified via Timestamps

**Context:** A course data mart has three learners with names removed, yet retains completion timestamps to the second, workplace codes, and detailed quiz scores. One learner publicly posts a certificate photo matching the exact timestamp in the data.

**Analysis:** External information enables singling out and matching without knowing token mappings. Even strong vault separation cannot cure every quasi-identifier.

**Remediation:**

1. Determine whether analytics truly needs per-second timestamps.
2. Coarsen to week or an appropriate bucket.
3. Consider suppressing/grouping rare values.
4. Assess risks when exporting dashboards for small cohorts.
5. Evaluate public/recipient-accessible sources.
6. Never label this dataset anonymous solely because names were dropped.

**Takeaway:** **Indirect data can be a stronger re-identification path than removed direct IDs.**

### Scenario E — Production Data "Sanitized" for Dev

**Context:** QA copies the `users` table, replaces emails with random tokens, yet preserves `support_ticket_body`, attached images, and shipping addresses. The dataset is uploaded to a testing vendor sandbox with backups lacking TTLs.

**Analysis:** Free text and files can directly contain personal data; sandboxes have distinct recipients, permissions, and retention. Swapping emails is insufficient.

**Remediation:**

1. Prefer independent synthetic data for functional testing.
2. If real data is conditionally needed, evaluate basis and minimize fields thoroughly.
3. Strip/redact identifiable text and files contextually.
4. Restrict permissions, vendors, regions, and retention limits.
5. Never place production keys/mappings in dev.
6. Purge sandboxes, snapshots, artifacts, and logs once purpose concludes.

**Takeaway:** **Pseudonymizing one field does not secure the dev/test pipeline.**

### Scenario F — HMAC Key Leaked in CI Logs

**Context:** Analytics data uses HMAC with a supposedly secret key. A CI job dumps all environment variables on failure, printing the key into build logs readable by many developers and support vendors.

**Analysis:** Anyone holding the key and candidate user ID/email lists can recompute tokens; protection collapses. Key rotation may require migration and reassessment of shared datasets, and cannot undo past exposure.

**Remediation:**

1. Follow incident runbooks, restrict access, and preserve needed evidence.
2. Identify affected logs, authorized viewers, timelines, and data scope.
3. Assess re-identification risk and statutory obligations.
4. Block secret logging, manage via KMS, and enforce least privilege.
5. Plan rotation/migration and handle legacy keys.
6. Verify vaults/backups/CI lack similar leak paths.

**Takeaway:** **Key secrecy and effective permissions determine HMAC's value.**

### Scenario G — Account Deleted While Pseudonyms Remain in AI Index

**Context:** A user submits a valid erasure request within assessed scope. The app deletes the account and certain source tables, yet the AI vector index retains embeddings and study passages tied to the old pseudonym. Engineering deletes the mapping and declares all data "completely anonymous".

**Analysis:** Losing mappings neither deletes data nor ensures embeddings/passages are unidentifiable. Deleting mappings prematurely can obstruct locating records requiring action.

**Remediation:**

1. Trace data lineage and in-scope indexes/outputs.
2. Assess identifiability and obligations for derived data.
3. Locate pseudonyms via authorized workflows prior to irreversible action.
4. Erase/restrict in AI indexes and linked sources per law.
5. Check sources capable of regenerating embeddings.
6. Record evidence of outcomes, exemptions, and limits.

**Takeaway:** **Deleting mappings is not a shortcut to fulfill erasure or achieve anonymity.**

### Scenario H — Analyst Self-Resolves Identities for "Quality Checks"

**Context:** An analyst spots an unusual behavioral sequence in a pseudonymized data mart. They request read access to the identity vault and export thousands of code–email pairs into a personal notebook to debug errors without purpose approval.

**Analysis:** They joined analytics data with identities and created unauthorized copies, despite claiming QA intent. Internal employment does not authorize bulk re-identification.

**Remediation:**

1. Check if errors can be investigated using fake IDs or aggregates.
2. If re-identification is required, use an authorized workflow with minimal scope and approvals.
3. Never grant full-vault `SELECT` to investigate a single case.
4. Keep mappings out of unauthorized notebooks/tickets.
5. Log minimal audit events and clean up copies per procedure.
6. Review IAM and break-glass mechanisms.

**Takeaway:** **Separating re-identification privileges is essential even for trusted staff.**

## 30. Edge Cases to Consider

### 30.1. Random Codes With Rare Attributes

Unpredictable random tokens do not hide a sole individual in a rare group. Inspect timestamps, locations, activity combinations, and external information.

### 30.2. Same Code in a Cohort Across Multiple Years

Persistent codes raise longitudinal analytical value yet expand profiling capability. Evaluate actual required duration, purpose, and rotating/scoped alternatives.

### 30.3. Users Changing Emails

If emails are hashed into pseudonyms, changing emails breaks linkage or creates duplicate profiles. Use scoped internal persistent IDs, governed mappings, and authorized identity merge/split workflows.

### 30.4. Same Person Across Multiple Tenants

If a user shares the same email across tenants A and B, a global code enables unintended cross-tenant joining. Enforce tenant-aware scopes, permissions, and anti-cross-tenant join tests.

### 30.5. Vendors Holding Independent Lookup Sources

Lacking the organization's mapping table is insufficient if a vendor knows IPs, devices, other emails, or external profiles. Assess risk from the **actual recipient's vantage point**, not purely internally.

### 30.6. Laws With Differing Definitions

Personal data classification, anonymization, hashing, and obligations differ across jurisdictions. Do not assume a lesson referencing one GDPR article governs all operations in Vietnam or elsewhere.

### 30.7. Very Small Statistical Outputs

A report stating "100% of a one-person group completed therapy course X" can disclose personal info despite pseudonymized source data. Evaluate **outputs and viewing rights**.

### 30.8. Attachments With Facial Photos

Swapping `user_id` for a token does not remove identifiability from images, audio, or OCR text. Exclude binary files from analytics scope or apply appropriate handling.

### 30.9. Nested JSON

ETL drops top-level `email` while leaving `metadata.contact.email` or `events[].properties.phone`. Data contracts and tests must inspect nested fields, free text, and schema evolution.

### 30.10. Vendors Switching AI Subprocessors

Pseudonymized data may flow to new regions or firms with different auxiliary sources. Re-examine purposes, roles, transfer/sharing terms, linkability, and notices as required.

### 30.11. Rights-Based Re-identification

Resolving tokens back to accounts to fulfill DSRs can be legitimate within scope, yet requires verifying requester identity, authority, and logs—preventing the workflow from becoming an open name-lookup API.

### 30.12. Key Destruction While Datasets Persist

Datasets holding persistent HMAC tokens and rare behaviors remain risky even after key destruction. If key copies exist or vendors hold external data, re-linkability may remain high.

### 30.13. Sharing Aggregate Reports With Dynamic Queries

Dashboards with flexible filters can return tiny groups, enabling inference via query differencing. Enforce group/output controls and repeated-query defenses beyond source pseudonymization.

### 30.14. Children's or Sensitive Data

Data subject traits and re-identification harms can be heightened; apply stronger minimization, access controls, vendor oversight, and impact assessments per law/context.

### 30.15. Pseudonymization Defeated by Admin Privileges

Well-segregated app permissions fail if backups and KMS share an admin account creating another join path. Review **end-to-end permissions**, including break-glass and infrastructure providers.

### 30.16. Real Datasets in Public Demos

Never upload pseudonymized datasets to GitHub or public docs. Public release multiplies cross-referencing sources and re-identification likelihood, constituting sharing far beyond original intent.

### 30.17. Shipping Despite Failed Tests

A failed negative IAM test means analysts can read the vault. Never rename column **mapping** to **reference** and mark it passed; fix actual permissions or restrict the flow under authority.

### 30.18. Data Genuinely Assessed as Anonymized

If an output passes anonymization criteria under law/context, it may be governed differently from pseudonymized data. Still, retain **records of methodology, limits, recipients, and re-assessment triggers**; never extrapolate conclusions blindly to other exports.

## 31. Testing and Operational Checklists

### 31.1. Pseudonym Functional Tests

| Test | Synthetic Input | Expected Outcome |
| --- | --- | --- |
| Same source and scope | User A, tenant X, purpose P twice | Persistent token per design |
| Different purpose | User A, P and Q | Distinct tokens or joined only via authorized workflow |
| Different tenant | User A, tenant X/Y | No accidental global ID when unneeded |
| Different recipient | User A, vendor A/B | Per-recipient tokens if designed |
| Same source, key version change | User A, key v1/v2 | Version differs; migration and DSR work as planned |
| Invalid input | Empty ID, empty scope | Reject safely without logging PII/secrets |
| Collision or encoding edge | Unicode IDs / delimiter chars | Clear canonicalization rules; no mis-joins |
| Length limits | Very long synthetic ID | No resource/DoS failure or truncation collisions |
| Unauthorized caller | Analyst calls mapping resolve | Rejected at backend with appropriate audit |
| Approved DSR | Valid scoped workflow | Accurately locates tokens and processes in-scope data |

### 31.2. Payload Privacy Tests

1. Verify zero emails, phones, full names, ID numbers, or source IDs outside allowlisted columns.
2. Inspect nested JSON and secondary metadata.
3. Check free text for embedded identifiers.
4. Inspect files/images/OCR/audio if included in datasets.
5. Verify timestamps and locations are not overly granular.
6. Check rare groups, singling out, and small statistics.
7. Verify pseudonyms cannot unnecessarily join other datasets.
8. Check whether actual recipients hold significant external sources.
9. Verify logs/traces omit pre-pseudonymization data.
10. Confirm mappings/keys are absent from exports or buckets.

### 31.3. Permission and Environment Isolation Tests

| Scenario | Expected Outcome |
| --- | --- |
| Analyst views data mart | Sees only fields required for purpose |
| Analyst reads vault | Denied except via approved workflow |
| Analyst calls bulk resolve API | Denied or routed through formal approval |
| Identity operator views full behavior | No default access |
| Developer reads production key | Denied for routine work |
| KMS/vault admin via break-glass | Purpose-bound, time-limited, monitored, reviewed |
| Newly onboarded vendor | Assessed for role, region, data, and limits |
| Backup/restore | Preserves separation; keeps mappings out of broad environments |
| Failed CI job | Prints no secrets, source datasets, or sensitive payloads |
| Staff departing project | Permissions/tokens revoked per offboarding workflow |

### 31.4. Linkage Risk Tests

Unauthorized attacks are unnecessary; use **synthetic data and authorized verification models** to test:

- Matching candidate email lists against unkeyed hashes.
- Matching timestamps/rare courses across two synthetic sets.
- Joining data via global tokens across two purposes.
- Inferring individuals from small-group statistics.
- Impact assuming a mapping table leaks.
- Impact assuming a vendor holds a device graph.
- Risk shifts when extending retention from weeks to years.

Document **objectives, scope, methods, limits, and conclusions** without demanding real customer data for testing when unnecessary.

### 31.5. Key Rotation and Lifecycle Tests

1. Do new tokens carry the proper scope/version?
2. Can legacy data still be joined through approved paths if needed?
3. Does DSR execution cover legacy records?
4. Do old keys linger in backups/CI/logs/workers?
5. Is there a revocation path upon suspected key compromise?
6. Are migration versioning and rollback properly controlled?
7. Is there any risk of creating two unintended IDs for one person?
8. Are expired data/mappings disposed of on schedule?

### 31.6. Recipient and Data Contract Tests

Before sending to a vendor:

- Are purpose, role, and processing conditions known?
- Is strictly the needed field set transmitted?
- Are unneeded mappings/keys excluded?
- Are tokens shared across multiple vendors?
- Can the vendor link against external data?
- What export, log, backup, and subprocessor rights exist?
- Are transfer or transparency conditions evaluated?
- Are rights, retention, deletion, and incident mechanisms in place?
- Does verification evidence match the exact service/period and scope?

### 31.7. 60-Second Reviewer Checklist

A proposal claiming "pseudonymized" should pass initial triage only when answering:

1. **Which identifiers were replaced/removed?**
2. **What information still enables attribution or indirect identification?**
3. **Who holds mappings/keys and who can access both sides?**
4. **Within what scope is the token stable and can it link externally?**
5. **Have purpose, retention, individual rights, and processing conditions been reviewed?**
6. **Were payload, IAM, quasi-IDs, and deletion paths tested?**
7. **Do claims have evidence and accountable owners?**

If critical answers are missing, mark status **needs further assessment** rather than declaring "anonymous".

### 31.8. Pre-Release Checklist

| Item | Readiness Indicator |
| --- | --- |
| Purpose & minimization | Justified per-person data need and minimal fields |
| Basis/conditions & notice | Vetted under applicable law and activity |
| Roles & scope | Clear data map/recipient/purpose/tenant |
| Method | Justified random token/HMAC/encryption design |
| Additional info | Separate zone, permissions, and audit controls |
| Direct/quasi-IDs | Checked across payloads, free text, and files |
| Linkability | Assessed across datasets/recipients |
| Key lifecycle | KMS, versioning, rotation, retention, and incident plans |
| DSR/retention | Locate/rectify/erase workflows and mapping lifecycle |
| Vendor/cross-border | Reviewed where applicable |
| Access & security | Negative IAM tests, backup/restore checks |
| Evidence & owner | Test references, approvals, and update triggers |

### 31.9. Post-Release Checklist

- Monitor new schemas for leaked direct IDs or metadata.
- Audit effective permissions across analysts/vaults/keys.
- Check token usage in new datasets/vendors.
- Monitor free text, AI prompts/outputs, and logs.
- Run scoped retention and DSR reviews.
- Inspect key rotation, backups, and privileged access.
- Review changes in recipients, subprocessors, and data locations.
- Check anomalous events/access violations.
- Update PIAs/data maps/notices upon triggers.
- Never retain expired datasets merely because they are pseudonymized.

### 31.10. Inspection Conclusions Must State Limits

A responsible assessment reads:

> "Verified data mart X removes schema direct identifiers and converts user IDs to purpose-P-scoped HMACs; keys reside in managed key storage per policy and analysts lack routine lookup workflow access. Sample testing detected no direct emails, though free text/rare groups and vendor Y linkability still require review. The dataset remains governed under applicable personal data obligations."

Never state conclusions like "data is guaranteed anonymous forever" when unsubstantiated.

## 32. Common Misconceptions

**"Removing names makes data anonymous."** Quasi-identifiers, behavior, and external data can still attribute individuals.

**"Pseudonymization and anonymization are identical."** Pseudonymization retains controlled re-attribution capability via additional information; anonymization demands a separate evaluation.

**"Pseudonymized data is definitely no longer personal data."** Not automatically; check applicable law and linkability.

**"Any UUID or random token guarantees strong protection."** Evaluate generation method, scope, access rights, and auxiliary columns.

**"SHA-256(email) cannot be reversed so it is completely safe."** Candidate lists can match hashes via dictionary attacks.

**"Public salts guarantee data is anonymous."** Salts do not eliminate guessing/matching risks or indirect attributes.

**"Keyed HMAC means re-identification is impossible."** Key holders or token-computing services can resolve matches; quasi-IDs remain.

**"Keeping the key alongside the dataset is fine since nobody knows how to use it."** Anyone with read access can inspect both; separation fails.

**"Two database schemas equal separated additional information."** Verify actual service accounts, permissions, and backups.

**"Tokens must stay stable for a person's entire lifetime to be useful."** Choose the minimum scope and duration required for the purpose.

**"Using one token across all vendors simplifies management and is safer."** Increases cross-purpose and cross-recipient linkability.

**"One shared key for all tenants is best."** Enables cross-tenant correlation and expands key-compromise blast radius.

**"Rotating tokens periodically makes linkage impossible."** Timestamps, IPs, behaviors, and other fields can still reconnect records.

**"The data mart lacks emails so no one can tell who it is."** Free text, timestamps, rare events, or external sources still identify people.

**"IP addresses and device IDs are metadata outside privacy governance."** They can identify or support linkage.

**"Embeddings are unreadable so they are unrelated to personal data."** Models can retain linkable or inferable information.

**"Attachments lack `user_id` so they are safe."** Images, audio, and OCR text can hold direct identifiers.

**"AI models trained on pseudonymized data are anonymous."** Evaluate source data, memorization, inference, and legal duties.

**"Hiding emails on the frontend means the API is pseudonymized."** Backends can still transmit raw data directly.

**"Masking with asterisks deletes data."** It only obscures presentation or specific views.

**"Encryption and pseudonymization are interchangeable."** Examine decryption/lookup permissions and remaining fields.

**"Aggregation always eliminates identification risk."** Small groups and repeated queries enable inference.

**"Synthetic data is always safe even when copied from production."** Generators can memorize/copy unique patterns; assess creation methods.

**"Pseudonymization allows copying production data into every test environment."** Evaluate conditions, access, minimization, sandboxes, and deletion.

**"Analysts needing data should also access the mapping vault."** Analytical need does not grant identity lookup rights.

**"Only Security needs to manage keys; Product can ignore purpose."** Privacy equally demands purpose limitation, notice, and retention.

**"Having HMAC removes the need for IAM or KMS."** Keys and APIs can leak without strict controls.

**"Key rotation erases consequences of past data exposure."** Old datasets and mappings may already have been copied/exposed.

**"Deleting an HMAC key turns the dataset anonymous."** Persistent tokens and indirect attributes can remain linkable.

**"Deleting mappings eliminates the need to handle erasure requests."** Remaining records may still relate to individuals and obligations.

**"Mappings must be kept forever to support DSRs."** Balance purpose, conditions, limits, and workflows rather than retaining indefinitely.

**"Pseudonymized data can be sent to any country."** Cross-border transfer rules must be assessed under applicable law.

**"A vendor lacking mappings cannot possibly re-identify anyone."** Vendors may hold external sources, device graphs, or quasi-IDs.

**"An ISO certificate proves a dataset is anonymized."** Certification scope differs from dataset-specific identifiability testing.

**"No names in a CSV means no PIA/DPIA is needed."** Risk, scale, sensitivity, AI, and context still dictate statutory reviews.

**"An old anonymization review covers all future exports."** Schemas, recipients, and external sources evolve.

**"Zero reported re-identifications means zero risk."** Absence of testing or narrow scope does not equal absence of risk.

**"If one person can still be identified, all pseudonymization effort is wasted."** It can substantially lower risk within a scope, provided limits are documented and controls added.

**"Pseudonymized data can be kept forever since names are absent."** Purpose, retention, and rights still require governance.

**"Once an identity-lookup tool exists, anyone with a token can use it."** Re-identification is sensitive and requires authorization, scoping, and audit.

**"If a mapping file leaks, simply renaming it fixes things."** Assess access, affected data, keys/vaults, and incident duties.

**"A developer-entered `approved=true` flag suffices."** Approvals require authoritative sources, not cosmetic flags.

**"Using pseudonymization removes the need for data minimization."** It complements minimization rather than replacing it.

**"No need to review user rights since real names are gone."** Statutory rights persist whenever data remains linkable.

## 33. Self-Check Questions and Practical Exercises

### 33.1. Conceptual Questions

1. Explain pseudonymization using a learning data example with a separate mapping table.
2. What forms of **additional information** allow attributing a pseudonym back to an individual?
3. Why must additional information be kept separately and protected both **technically and organizationally**?
4. How does pseudonymization differ from anonymization regarding attributability and legal obligations?
5. Is a UUID column replacing email enough to prove sound pseudonymization? List five questions to ask.
6. Why can `SHA-256(email)` be probed via a candidate email list without "decrypting the hash"?
7. What risk does HMAC mitigate over unkeyed hashing, and what risks remain?
8. How do vault-backed random tokens differ from deterministic HMAC?
9. Can a service seeing only tokens plus exact timestamps/locations deduce an individual?
10. What are the three risk categories: singling out, linkability, and inference?
11. Does pseudonymization allow bypassing purpose limitation or individual rights?
12. When is source-side aggregation preferable to pseudonymization?
13. What distinguishes masking, encryption, tokenization, and synthetic data?
14. Is an aggregate report over a two-person group guaranteed anonymous?
15. How can a dataset without names still constitute personal data?

### 33.2. Architectural Questions

16. Distinguish three permissions: viewing datasets, viewing the identity store, and resolving mappings.
17. Why does sharing one service account across the vault and data mart weaken separation?
18. Which admin/backup privileges can bypass application-level separation?
19. What are the benefits and limits of **tenant–purpose–recipient** domain separation?
20. Why are versioning/key rotation and post-rotation tests required?
21. If emails change, what data/rights errors can `HMAC(email)` token regeneration cause?
22. Why must free text, nested JSON, images, audio, and embeddings all be controlled?
23. If an HMAC key leaks, what actions can be taken and what cannot be undone automatically?
24. When deleting mappings, which persisting datasets must be inspected?
25. Can one global pseudonym serve every vendor for "easy joins"? State risks and solutions.
26. Why does distinguishing **purpose ID** from **recipient ID** matter for linkage?
27. How do you test that mapping APIs deny analyst access?
28. What conditions must a DSR workflow satisfy when accessing pseudonyms?
29. How can a newly built data lake alter prior risk assessments?
30. Why should input IDs, HMAC keys, and tokens never be logged together during debugging?

### 33.3. Exercise A — Building a Learning Progress Data Mart

**Hypothetical context:** The platform holds:

| Source Field | Synthetic Value |
| --- | --- |
| user_id | USER-FAKE-1042 |
| email | learner.one@example.invalid |
| course_id | COURSE-A |
| event_at | 2026-11-01T12:03:42Z |
| source_ip | 198.51.100.10 |
| completed | true |
| support_text | "I want to keep learning" |

The analytics team needs **weekly completion rates per course**.

**Tasks:**

1. Identify unnecessary fields and why.
2. Compare two designs: aggregate statistics vs. course-scoped pseudonyms.
3. If per-person tracking is needed, select code scope and generation method.
4. Design a mapping table/flow separated from the data mart.
5. Identify auxiliary fields capable of re-identification.
6. Define permissions for analysts, admins, and DSR workflows.
7. Write a minimal output data contract.
8. Specify retention and disposal upon purpose completion.

**Passing criteria:** Exclude unneeded emails/IPs/free text; never call the dataset anonymous solely due to ID replacement.

### 33.4. Exercise B — Assessing Email Hash Risks

**Hypothetical context:** A vendor requests data to evaluate course quality. Engineering computes `SHA-256(lowercase(email))` and labels it an anonymous ID.

**Tasks:**

1. Describe the dictionary attack executable by anyone holding candidate email lists.
2. Analyze vendor linkage potential using device/registration datasets.
3. Propose an approach avoiding person-level data transfer where feasible.
4. If tokens are required, compare vault-backed random tokens with keyed HMAC.
5. Design purpose/recipient scoping.
6. Review processing/sharing conditions, rights, and transparency.
7. Draft an internal statement accurately describing residual risks.

**Passing criteria:** Demonstrate understanding that one-way hashes do not resist candidate matching on guessable inputs.

### 33.5. Exercise C — Designing IAM for Mapping Tables

**Hypothetical context:** A warehouse separates **IdentityVault** and **AnalyticsMart**, yet technical accounts **data-admin** and **notebook-job** hold `SELECT` on both. Analysts run notebooks under those accounts.

**Tasks:**

1. Identify broken separation risks.
2. Redesign roles: identity operator, analyst, DSR workflow, security auditor, DBA.
3. Assign need-based read/action permissions per role.
4. Design a lookup API enforcing approvals, purpose, limits, and auditing.
5. Write negative tests proving analysts cannot access mappings.
6. Account for cloud admin, KMS, and backup permissions.
7. Propose anomaly detection for bulk lookups.
8. Write a runbook if an account receives over-broad permissions mid-period.

**Passing criteria:** Enforce and verify actual access boundaries rather than merely creating separate schemas.

### 33.6. Exercise D — Pseudonymization in Dev/Test

**Hypothetical context:** QA wants to copy 50,000 support tickets to test search. Tickets contain free text, images, contact details, and event logs. They propose replacing `user_id` with UUIDs and uploading a ZIP to a testing vendor's cloud drive.

**Tasks:**

1. Analyze whether QA genuinely needs real data.
2. Propose synthetic data/fixtures prior to pulling production sources.
3. If real samples are conditionally needed, define scope and data reduction.
4. Handle free text, attachments, OCR, and metadata.
5. Design tokens/vaults keeping production keys out of QA.
6. Specify vendor permissions, processing regions, contracts, and retention.
7. Write tests detecting leftover direct IDs in ZIPs/logs.
8. Plan cleanup of artifacts, notebooks, snapshots, and vendor files post-test.

**Passing criteria:** Recognize single-field pseudonymization fails to secure full datasets, especially free text and files.

### 33.7. Exercise E — Assessing Linkage and Rare Groups

**Hypothetical context:** A data mart holds pseudonyms, courses, per-second timestamps, small geographic units, age, and assessment scores. One learner publicly posts a certificate photo matching the exact timestamp.

**Tasks:**

1. Identify quasi-identifiers and public-source linkage paths.
2. Describe singling out, linkability, and inference in this case.
3. Propose coarsening time/location and handling rare groups.
4. Compare dataset access against aggregate dashboards.
5. Design uniqueness/inference tests using synthetic data.
6. Identify when separate output anonymization assessment is needed.
7. Write a conclusion detailing residual risks without claiming absolute protection.

**Passing criteria:** Analyze recipients and external data rather than focusing solely on the pseudonym column.

### 33.8. Exercise F — Key Management and Compromise Incident

**Hypothetical context:** One HMAC key serves three data marts and two vendors. The key accidentally prints in CI logs; backups of the key still exist. Security proposes rotating the key immediately and closing the incident.

**Tasks:**

1. Identify affected datasets, versions, vendors, and potential viewers.
2. Explain why rotating the key does not erase exposure of historical datasets.
3. Design a replacement key scheme separated by purpose/recipient.
4. Address migration, data lineage, and post-rotation DSR.
5. Audit backups/escrow, CI permissions, and log scrubbing.
6. Check statutory/contractual investigation and notification duties.
7. Design tests preventing secret leaks and overly broad re-identification rights.
8. State conclusion limits when unknown who downloaded logs.

**Passing criteria:** Never declare zero impact merely because the key was rotated.

### 33.9. Exercise G — Right to Erasure on Pseudonymized Data

**Hypothetical context:** A user submits a valid erasure request within scope. The Account DB deletes source records; the learning data mart still holds tokens, the AI vector index holds summaries, and token mappings were deleted earlier.

**Tasks:**

1. Classify copies potentially linked to personal data.
2. Assess consequences of deleting mappings prior to fulfilling rights.
3. Build a DSR workflow backed by a protected identity service.
4. Determine deletable vs. exception-retained portions under applicable law.
5. Design verification across warehouse, AI index, backups, and vendors.
6. Prevent ETL/backfills from resurrecting deleted records.
7. Specify evidence logging without duplicating entire datasets.
8. Draft a user response without promising "every byte vanished".

**Passing criteria:** Never use pseudonymization or mapping deletion to evade rights and lifecycle duties.

### 33.10. Exercise H — Third-Party Sharing Assessment

**Hypothetical context:** The organization plans to share pseudonymized learning events with an analytics vendor in another region. The vendor can link tokens to devices and uses an AI subprocessor. The dataset also contains sensitive event sequences and exact timestamps.

**Tasks:**

1. Assess party roles, purpose, and transfer/sharing conditions.
2. Inspect exact data types accessible to the recipient.
3. Analyze linkage risk against device graphs.
4. Evaluate per-recipient tokens and data minimization.
5. Draft onward-use restrictions and appropriate contracts/evidence channels.
6. Determine processing regions, subprocessors, retention, and DSR rights.
7. Screen for statutory PIA/DPIA based on risk and law.
8. Issue a conditional approval or scope-reduction recommendation.

**Passing criteria:** Never auto-approve data transfers merely because IDs were swapped.

### 33.11. Group Exercise — Privacy by Design Council

**Scenario:** A learning platform wants to combine progress analytics, support analysis, marketing attribution, and AI lesson recommendations. Every team proposes **one global pseudonym** for easy joins.

Role assignments:

- **Product:** Define goals and per-feature linkage requirements.
- **Data/Analytics:** Propose strictly necessary datasets and metrics.
- **Engineering:** Design tokens/vault/HMAC and data contracts.
- **Security/SRE:** Configure KMS permissions, key rotation, logs, backups, and incident handling.
- **Privacy/Legal:** Review purpose, processing conditions, rights, notices, and PIA/DPIA.
- **Vendor Management:** Identify recipients, subprocessors, and processing regions.
- **Support/DSR:** Verify scoped lookup and rights execution.
- **Risk/Audit:** Evaluate evidence sufficiency and exceptions.

Team deliverables:

1. Table of purposes and justifications for/against per-person linkage.
2. Matrix of minimal data, direct/quasi-identifiers, and recipients.
3. Architecture separating identity store, pseudonymization service, and data marts.
4. Tenant–purpose–recipient token plan replacing global IDs where unneeded.
5. Threat model for re-identification from datasets and external sources.
6. Key/mapping controls, privileged access, audit, retention/deletion.
7. DSR workflows, individual rights, and lawful statutory exemptions.
8. Tests covering payloads, free text, linkability, negative IAM, and key rotation.
9. Decisions on vendors/AI and impact assessments where required.
10. Monitoring plan and review triggers upon adding data sources.

### 33.12. Guiding Answer Key

A passing solution need not pick identical algorithms for every activity. It must achieve:

- **Right purpose:** Valid justification for per-person data.
- **Right data:** Keep only necessary fields/granularity.
- **Right technique:** Understand random tokens, HMAC, vaults, encryption, and limits.
- **Right separation:** Protect additional information via effective permissions.
- **Right context:** Analyze singling out, linkability, inference, and external sources.
- **Right scope:** Never join across tenants/purposes/vendors unconditionally.
- **Right legal stance:** Never treat pseudonymized data as anonymous or exempt from obligations.
- **Right lifecycle:** Include retention, deletion, DSR, mappings/keys, and backups.
- **Right verification:** Include schema, access, linkability, and incident tests.
- **Right communication:** State risk reduction and limits honestly.

## 34. Conclusion

**Pseudonymization** is a data processing approach ensuring that attributing a record back to **a specific individual** requires separately protected additional information or a controlled linkage mechanism. It helps organizations **reduce direct identity exposure**, segregate privileges between account teams and analysts, partially limit blast radius upon unauthorized dataset access, and preserve per-person linkage **within strictly necessary scope**.

However, **pseudonymization does not equal anonymization**. Unkeyed email hashes, UUIDs, masked columns, or nameless data marts can still allow re-identification via **mappings, keys, quasi-identifiers, free text, rare behaviors, and external datasets**. Pseudonymized data generally still requires governance under applicable personal data protection laws; it cannot be freely reused, shared indefinitely, or exempted from data subject rights.

Responsible design starts with **purpose and data minimization**, selects necessary linkage levels, scopes codes properly, isolates mappings/keys, enforces IAM, prevents unnecessary linkage, and evaluates real-world recipient risks. It must be tested **end-to-end**—across sources, APIs, logs, AI, data marts, backups, and vendors—paired with **rights execution, retention, deletion, and key rotation** workflows.

In the **Privacy by Design** spirit of module **SECURITY_DATA_PROTECTION_PRIVACY**, pseudonymization is **a conditional, verifiable risk-reduction control**, not an "anonymous" badge guaranteeing absolute safety. Its value lies in demonstrating **who can still attribute data to whom, by what means, for what purpose, for how long, and under which controls**, safeguarding privacy and accountability throughout the personal data lifecycle.

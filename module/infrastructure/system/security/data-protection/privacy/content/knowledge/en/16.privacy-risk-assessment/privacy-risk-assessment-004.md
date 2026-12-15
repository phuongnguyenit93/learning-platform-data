# Misidentification and Re-identification Risks

Within the **Privacy Risk Assessment** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, two risk categories particularly prone to confusion are **misidentification** and **re-identification**. Both can start from processing data about an individual, yet go in opposite directions:

- **Misidentification:** the system attaches a record, behavior, score, or request to the **wrong person**, or asserts a link between records without sufficient evidence.
- **Re-identification:** data that was stripped of names, replaced with codes, aggregated, or transformed to reduce identifiability is **linked back to a specific individual** via additional information, techniques, or external data sources.

First example: a learning platform merges data from two schools using full name and date of birth; Learner A's low score gets assigned to Learner B. Second example: a research team publishes a learning dataset without names or emails, yet retaining age, rare courses, and granular timestamps; someone holding an external roster can link a row back to Learner A. **The first situation is misattribution; the second breaks the expectation of non-identifiability.**

Both can lead to data exposure, unfair decisions, distorted records, loss of control, reputational harm, or difficulty exercising data subject rights. From a **Privacy by Design** standpoint, assessment is needed from purpose definition, field selection, and identifier design through transparent notice, sharing, retention, deletion, and privacy impact assessments (PIA/DPIA).

> **Core point:** Removing names does not automatically make data anonymous; sharing a name does not prove two profiles belong to the same person. Risk management must examine **context, auxiliary data, linkability, identifier quality, who has access, and consequences to individuals**.

Models, formulas, and examples in this lesson serve educational purposes and **do not establish universal legal compliance thresholds**. Concepts of personal data, anonymization, rights, and PIA/DPIA obligations must be assessed under the applicable legal framework and real-world conditions.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **misidentification**, **re-identification**, **record linkage**, **singling out an individual in a dataset**, and **sensitive attribute inference**.
2. Describe common risk pathways: uncertain profile merging, unstable identifiers, releasing datasets with quasi-identifiers, small-group statistics, and partner sharing.
3. Recognize why pseudonymization, hashing identifiers, removing names, or simple aggregation **do not automatically prove anonymization**.
4. Build risk scenarios containing **actors, data assets, processing actions, events, affected groups, consequences, and mitigation measures**.
5. Estimate and assess risk by likelihood, impact, and uncertainty; avoid interpreting illustrative scores as real probabilities.
6. Propose controls for **minimization, purpose limitation, scoped identifiers, authorization, anti-misuse linkage prevention, granularity reduction, and output protection**.
7. Design tests for learner mis-merging, small-group identification, data exports, rights requests, and inferred data.
8. Connect risk assessment to PIA/DPIA, data flow maps, retention, DSAR, vendor management, and incident response procedures.
9. Distinguish mitigated risk from **residual risk**, and define accountability, evidence, and reassessment conditions.

## 2. Foundational Concepts

### 2.1. Proper Identification Means Attaching Data to the Right Person

A system may use student IDs, accounts, school codes, emails, or internal identifiers to know whose record it is. Proper identification requires **trusted sources, unique scoping, sound matching rules, and authority verification**. Not every field resembling an identifier is stable or unique.

Example: two schools both issue code “000124” to their learners. If the data warehouse merges solely on that code while dropping the school code, two people's info can get mixed. That is an **identifier boundary error**, not a deliberate security breach.

### 2.2. Misidentification Means Misattribution or Wrong Linkage

**Misidentification** can occur when:

- Two different people are treated as the same person (**false match/false positive**).
- One person's data is written into another person's profile.
- A person is labeled, inferred, or judged based on the wrong record.
- The system fails to find the right person and concludes a record does not belong to them (**false non-match/false negative**), causing missed rights or data.
- Staff handling rights requests use flawed search criteria and export/rectify/delete the wrong subject's data.

A compromised account can also lead to impersonation, yet **deliberate impersonation** is a different threat scenario from identifier-matching bugs. Both need distinct controls and sometimes co-occur.

### 2.3. Re-identification Means Overcoming De-identification Measures

**Re-identification** is linking an individual to a record or set of info previously expected to be impossible or difficult to attribute to a person, for example via:

- Joining de-named data with an external list.
- Using indirect attributes that form rare combinations.
- Identifying from timestamps, locations, or distinctive behavioral sequences.
- Combining multiple exports or multiple statistical queries.
- Using an exposed mapping key or linkable identifier across sources.

The actor is not necessarily an external attacker. **Internal staff or recipients holding valid permission to a dataset** can also re-link outside the original purpose if proper limits are absent.

### 2.4. Related Terminology

| Term | Meaning in assessment | Example |
| --- | --- | --- |
| **Direct identifier** | Field capable of directly identifying in a specific context. | Name paired with identifying info, identifying email address. |
| **Quasi-identifier** | Field not necessarily identifying alone yet able to identify in combination. | Birth year, rare course, class, join date. |
| **Singling out** | Ability to isolate a person/record from a group even without knowing their name. | A unique activity sequence within a cohort. |
| **Linkability** | Ability to determine multiple records belong to the same person. | Persistent device ID used across multiple services. |
| **Inference** | Ability to deduce additional attributes from observed data. | Inferring private schedules or sensitive conditions. |
| **Pseudonymization** | Replacing or separating identifiers to reduce direct attribution, often retaining linkability with extra info. | Replacing email with internal code and keeping a protected mapping table. |
| **Anonymization** | Processing data to reduce identifiability to meet applicable criteria in context. | Aggregation/transformation scheme with proper identification risk assessment. |
| **False positive** | System concludes two profiles are the same person when they are not. | Mis-merging two people sharing a name. |
| **False negative** | System misses a valid link or fails to verify the right person. | Failing to find old records of the same learner. |

**Pseudonymization is not anonymization.** Pseudonymized data can still constitute personal data under applicable law if individuals remain reasonably identifiable.

## 3. Two Risk Dimensions: Wrong Attribution vs. Re-identifying the Real Person

The two risk types have different assessment goals:

| Dimension | Misidentification | Re-identification |
| --- | --- | --- |
| **Central event** | Data/activity attributed to the **wrong subject**. | Record can be linked to a **specific subject** against protection expectations. |
| **Common sources** | Data merging, login, file import, sync, request verification. | Data publishing, sharing, analytics, multiple exports, auxiliary data. |
| **Typical impacts** | Wrong profiles, wrong decisions, mis-exported/deleted data, missed rights. | Attribute disclosure, linking private activities, sensitive inference. |
| **Core controls** | Scoped identifiers, verification, provenance, review uncertain merges. | Data/granularity reduction, access restriction, output and linkage risk checks. |
| **Test question** | “Who does this record truly belong to?” | “Who could link this record to a person, using which sources?” |
| **Affected groups** | The person given wrong data and the person whose data was taken. | The person whose data is linked back and people whose info is inferred. |

A project can **reduce misidentification while increasing re-identification** if its solution puts a global identifier into every table. Conversely, stripping all identifiers without proper linkage methods can cause access/rectification/deletion requests to miss records. Thus one must balance **attribution accuracy, necessary linkability, and limits on who can link**.

## 4. A Chain of Events Leading to Harm

Do not assess risk using a single technology name. Describe **processing behavior → vulnerability condition → event → consequence to individuals**.

Misidentification example:

1. School A and School B send learner rosters with IDs unique only **within each school**.
2. The pipeline drops the school code during import.
3. Two learners with the same ID get merged.
4. A's grades and support history appear on B's dashboard.
5. B sees content not theirs; A receives wrong grades or has a rights request mis-processed.

Re-identification example:

1. Platform publishes a learning report after removing names and emails.
2. Report retains age, rare course code, and exact completion timestamps.
3. Someone holding a learner roster and course schedule matches distinctive combinations.
4. A record relating to an individual is identified.
5. Information previously hard to attribute to an individual can be exposed or inferred.

A strong risk scenario must explain **who is capable of doing what, which information sources they need, what data is affected, and specific consequences**. Avoid simply writing “data risks exposure” without describing the mechanism.

## 5. Where Can Misidentification Happen in the Data Lifecycle?

### 5.1. Collection and Data Ingestion

- Forms fail to verify the relationship between operator and student ID.
- CSV files imported with misordered columns.
- Two systems share field names yet assign different code meanings.
- A roster is re-sent and old records get wrongly overwritten.
- Data received from a representative is attached to the represented person's profile without recording source.

**Requirements:** document provenance, scoped identifiers, anti-collision import rules, integrity checks, and recoverability.

### 5.2. Profile Matching and Data Cleansing

- Matching by full name, date of birth, or email without considering duplicates.
- Fuzzy matching algorithms with low thresholds to “reduce duplicate records”.
- Low-confidence match results treated as absolute truth.
- When merging accounts, permissions and data move in one operation.
- Deleting record provenance after merging, making error reversal hard.

**Requirements:** know matching criteria, uncertainty zones, approvers, mapping history, and how to reverse merges when needed.

### 5.3. Generating Inferred Data and Reports

- Recommendation model pulls data from mis-merged profiles.
- Wrong outputs forwarded to advisors or selection committees.
- Class report shows the right name yet another person's grades.
- Wrong labels copied to downstream systems lacking provenance.

**Requirements:** lineage from source to output, ways to fix/recompute, and limits on inferred data usage.

### 5.4. Exercising Data Subject Rights

- Support staff search by name and export data of someone with the same name.
- Someone who changed email cannot locate prior records.
- A deletion request uses an unscoped ID and deletes the wrong person.
- System claims “no data found” due to incomplete source search.
- Representative's identity verified without verifying authority.

**Requirements:** subject identification workflow, proportionate verification, multi-system lookup, authorization controls, and checks before hard-to-reverse actions.

### 5.5. Transfer and Storage

- Exports use identifiers inconsistent with recipients.
- Mapping table placed in the same public folder as pseudonymized data.
- Old backups restore mis-merged links or overwrite approved corrections.

**Requirements:** contract-aligned identifiers, authorization, retention schedules, and re-applying state upon recovery.

## 6. Where Can Re-identification Happen?

### 6.1. De-named Data Tables

Deleting the full-name column does not remove all identification paths. A row containing a rare course, exact age, completion date, and location or distinctive behavior may belong to only one person in a community known to the recipient.

**Lesson:** examine combined fields, not each column independently.

### 6.2. Multiple Exports and Auxiliary Data

Two exports may look safe separately, yet when joined on timestamps or stable IDs reveal person–activity relationships. Auxiliary sources need not lie within the organization's control.

Consider **information recipients or accessors can reasonably possess**, such as public course schedules, class lists, social media data, or previously released reports.

### 6.3. Small Groups and Statistics

Example report: “In advanced course X only one learner is under a certain age; that person has not finished the final assignment.” Even if the table contains only aggregate counts, small-class context lets readers identify the individual involved.

There is no universal “group threshold” guaranteeing safety in every circumstance. Appropriate thresholds depend on data, sensitivity, number of releases, and recipients.

### 6.4. Time-Series Data and Behavioral Sequences

A sequence of login timestamps, lessons, and interactions can be highly distinctive. Stripping ID columns while keeping overly granular timestamps, locations, or trajectories can increase linkability.

Assess whether the purpose truly requires **second-level precision** or only daily/weekly aggregates, and whether every behavioral step must be retained.

### 6.5. Stable Pseudonyms

If the same hashed learner ID appears in two datasets, recipients can link that person's activity across both places without knowing their name. If a mapping table exists or source identifiers are guessable, risk grows further.

**Hashing an identifier does not mean anonymous**; examine input predictability, keys/protections, code reuse scope, and who retains linkage capability.

### 6.6. Model Outputs and Repeated Queries

An analytical or model output can reveal information about an individual when groups are tiny, overlapping queries abound, or a model memorizes training data. Assess **inputs, outputs, and how users interact**, not only the training set.

Mechanisms like query limits, granularity reduction, output checks, and model risk assessment can help; no single mechanism guarantees safety against every inference type.

## 7. Which Data Increases Identifiability?

### 7.1. Direct Identifiers

Full name with context, personal email, phone number, customer ID tied to identity, exact address, or ID documents can enable direct linkage. **Identifiability depends on context**, not simply whether a column is named “name”.

### 7.2. Quasi-identifiers

Commonly notable indirect attributes:

- Age or date of birth.
- Class cohort, course, specialized subject, rare program.
- Narrow geographic area.
- Login, completion, or event dates/times.
- Activity sequence, lesson order, device, or habits.
- Role, job traits, or relationships.
- External data usable for joining.

An attribute may be common alone yet **rare in combination**. Hence, evaluation by combinations and auxiliary sources is required.

### 7.3. Inferred Data

Labels like “likely needs support” or “dropout risk” both increase exposure harm and can link with other profiles. Upon re-identification, **inferred values** can cause harm even when accuracy is uncertain.

Do not assume data “generated by AI” falls outside personal data scope.

### 7.4. Special Data Types

Voice, images, biometric patterns, movement coordinates, or free-text entries can carry hard-to-strip identifying signals. Converting them into vectors, embeddings, scores, or numeric features **does not automatically prove identifiability was removed**.

## 8. Who Can Cause or Exploit the Risk?

A sound assessment distinguishes different actors and capabilities:

| Actor/context | Relevant capability | Assessment question |
| --- | --- | --- |
| **Other users** | View reports, small groups, mis-shared data. | Can specific people in a small class be inferred? |
| **Internal staff** | Permitted to view multiple stores or mapping tables. | Are purpose limits and authorization enforced? |
| **Vendors/partners** | Receive data and may hold auxiliary sources. | Can they link it with data they already hold? |
| **Research data recipients** | Use de-identified sets plus external data. | What are the conditions, environment, and cross-join capability? |
| **Attackers** | Hijack accounts, steal exports or mapping tables. | Are access controls, encryption, and incident response in place? |
| **System bugs** | Mis-merging, ID changes, inconsistent pipelines. | Are there identifier tests and rollback mechanisms? |
| **Support staff** | Look up and process rights requests. | Is subject/scope properly verified, avoiding ticket leaks? |

**Likelihood is not only the likelihood of being hacked.** Re-identification can happen with a party validly permitted to view statistical tables; misidentification can appear without any malicious act.

## 9. Mapping Data Flows to Find Risk Points

Suppose the learning platform receives class rosters from schools, logs progress, generates reports, and exports research datasets. The diagram below illustrates **points requiring assessment**, not proof that all flows are permitted.

~~~mermaid
flowchart LR
    A["Partner school: student roster"] -->|"School ID + student ID"| B["Import and identity check"]
    U["Learner: study activity"] --> C["Learning API"]
    B --> D[("Account store")]
    C --> E[("Progress store")]
    D --> F["Rule-based profile matching"]
    E --> F
    F --> G[("Reporting and inferred data store")]
    G --> H["Role-authorized dashboard"]
    G --> I["Build shared dataset / stats groups"]
    I --> J["Research partner"]
    G --> K["Rights request handling"]
    K --> D
    K --> E
~~~

Questions:

1. Are the school's IDs **scoped for uniqueness**?
2. When merging data, does the system track provenance and confidence?
3. If mis-merged, which inferred outputs must be corrected?
4. Can dashboards display profiles from another class?
5. Does the research dataset retain combinations that can point to an individual?
6. Do partners hold class rosters, course schedules, or auxiliary data?
7. If a learner requests access/rectification/erasure, can the team find the right records in every store?
8. How long are source data, mapping tables, exports, and backups retained?

**Data flow maps and data lineage** are inputs to risk inspection; they should not be treated as decorative diagrams used only in reports.

## 10. Building Structured Risk Scenarios

An easy-to-apply template:

> **In [purpose], [data group] is processed by [system/recipient]. Due to [condition or weakness], [actor/event] may [misattribute or re-link], leading to [specific consequences to whom], especially when [impact-amplifying context].**

### 10.1. Misidentification Example

> Grade data from multiple schools is imported into the reporting warehouse. Because student IDs are unique only within each school yet the pipeline drops school codes, two profiles can merge. Consequently, B's instructor sees A's grades, B receives wrong support labels, and a rectification request could edit the wrong profile.

### 10.2. Re-identification Example

> A course statistics dataset is shared externally after removing names and emails. Because rare course combinations, ages, and timestamps remain granular, the recipient can join against course rosters or public info to link records to individuals. This can expose study schedules or results the individual did not expect publicized.

### 10.3. Assumptions Must Also Be Recorded

- How many learners and rare groups exist?
- What does the recipient actually know?
- Is external data available or legally acquirable/collectible?
- Is a mapping table needed for rights operations and support?
- Are multiple exports of the same people released over time?
- Has a re-identification event ever occurred or been tested under control?
- Have sharing purposes and conditions been approved?

**Unverified assumptions must be recorded as unverified**, not turned into “low risk” due to missing statistics.

## 11. Assessing Likelihood and Impact

Qualitative/quantitative matrices can help **prioritize treatment**, yet one composite score should not be mistaken for mathematical probability or legal compliance.

### 11.1. Likelihood

Consider:

- Who has access to the data and for how long?
- Are there direct identifiers or rare quasi-identifier combinations?
- Are combinable auxiliary sources readily available in context?
- Does profile matching rely on non-unique fields or missing data?
- Are there permission controls, schema checks, drift monitoring, and uncertain-merge reviews?
- Have prior exports or similar datasets been released?
- Can repeated linkage occur across multiple exports?
- Are actor knowledge, resources, and motivation feasible?

### 11.2. Impact

Consider consequences to individuals:

- Disclosure of sensitive or private information.
- Learning profile or reputation wrongly attributed.
- Denied opportunities, wrong interventions, or discrimination.
- Loss of control over cross-purpose data combination.
- Risks of fraud, tracking, or harassment.
- Difficulty proving and fixing wrong records due to missing provenance.
- Prolonged impact once outputs are shared or fed into models.
- Higher risk for children, small groups, or dependent individuals.

### 11.3. Illustrative Scoring Scale

| Score | Likelihood (illustrative) | Impact (illustrative) |
| --- | --- | --- |
| **1** | Unlikely in tested context, multiple effective restrictions. | Limited consequence, easy to fix, little spread. |
| **2** | Conditions exist yet relatively hard to exploit. | Minor impact, narrow scope, remediation available. |
| **3** | Plausible pathway and some uncertainty. | Significant impact on individual profile or rights. |
| **4** | Many favorable conditions or weak controls. | Broad disclosure or wrong decisions with major consequences. |
| **5** | Clear pathway, controls nearly absent or already recurring. | Severe, prolonged, hard-to-remediate impact. |

For instance, **priority score = Likelihood × Impact** is solely for internal triage. If a scenario scores 4 × 5 = 20, **do not say there is a 20% probability**. This scale also does not independently decide legal requirements or risk acceptance.

### 11.4. Uncertainty Is a Separate Component

Two scenarios both scoring 3 may differ: one has clear quality testing, while the other lacks knowledge of data recipients and auxiliary datasets. Record:

- **Assessment confidence:** high, medium, low.
- **Missing data:** sources, counts, test results, contracts.
- **Person accountable for resolving gaps**.
- **Conditions before publication/sharing**.

Do not assume “no evidence of re-identification” means “impossible to re-identify”.

## 12. Numerical Example and Limits of Numbers

Suppose a report covers 120 learners grouped by **course, age bracket, and completion week**. After grouping by these attributes:

- 80 learners fall into groups of 8 or more.
- 30 learners fall into groups of 2 to 7.
- 10 learners belong to combinations having only one record.

In the report under review, the proportion of records **unique under the chosen attribute set** is:

\[
\frac{10}{120}\times 100\% \approx 8{,}33\%.
\]

This number reflects only **uniqueness within the dataset and chosen attributes**. It is **not the probability that 8.33% of individuals will be identified**, does not measure every inference style, and does not confirm the remaining 110 records are safe. If recipients hold auxiliary data, other linkage paths may emerge; if the report is solely aggregate stats without individual records, the assessment model changes again.

### 12.1. Meaning of k and Group Size

A group of size one is a noteworthy red flag; larger groups are not guaranteed safe if a sensitive attribute is **homogeneous within the group** or multiple overlapping exports exist. Models like **k-anonymity, l-diversity, t-closeness** are useful evaluation frameworks under suitable conditions, yet **no universal parameter k guarantees non-identifiability**.

### 12.2. Why Not Publish Overly Detailed Tables Just for “Transparency”?

Privacy notices must explain purposes, data, recipients, and rights. That **does not mean** publishing detailed tables on small groups. One can be transparent about statistical methods and safeguards without exposing individuals.

## 13. First Control Principle: Reduce Data and Linkage

Data never collected or retained cannot be re-linked from that store. Still, existing copies, recipients, and derived data must be examined.

### 13.1. Re-question the Purpose

For example, if you only need monthly course completion rates, must you keep second-level timestamps, global student IDs, and device identifiers? If not, **aggregate early or collect less detail**.

### 13.2. Reduce the Field Set

- Strip identifiers unused for the purpose.
- Do not send emails in events if a scoped internal code suffices.
- Separate identifying data from analytics data where appropriate.
- Limit free text, file metadata, or IDs that can cause unexpected linkage.
- Keep derived outputs only if truly needed, with expiry and update paths.

### 13.3. Reduce Granularity

- Use age brackets if exact age is unneeded.
- Use week/month instead of second-level timestamps if purpose permits.
- Use sufficiently broad course groups or regions instead of rare values where appropriate.
- Reduce dimensions displayed simultaneously in reports.

Consider **accuracy remaining sufficient for purpose** and consequences if granularity reduction causes the system to misjudge learners.

### 13.4. Reduce Cross-Purpose Linkability

Use internal codes scoped by product/purpose or proper separation mechanisms rather than putting one global identifier into every dataset. If linkage is required to support rights, hold that capability under **strict access control and clear purpose**.

### 13.5. Reduce Duration and Copy Counts

Define retention for raw data, transformed versions, mapping tables, exports, logs, caches, and backups. Detailed data may be deleted once aggregated sufficiently for purpose, while weighing retention obligations and data needed to fulfill rights.

## 14. Controls Against Misidentification

### 14.1. Scoped Identifiers

If student codes are unique only within one school, processing keys must reflect **school code + student code** or an approved scoped identifier mechanism. Do not join multi-school data on an attribute mistaken for unique.

### 14.2. Use Authoritative Sources and Provenance

Store needed metadata on record origin, import version, and transformation rules. Upon conflict, data should not be silently overwritten without preserving source traceability.

### 14.3. Avoid Automatic Merging When Uncertain

If fuzzy matching only suggests two people “look similar”, provide a **verification queue**. For high-consequence actions, consider manual review by authorized roles and trusted sources instead of auto-merging.

### 14.4. Separate Identification from Authorization

Even after accurately matching an account, a logged-in user does not automatically hold permission to view every linked record; apply **authorization by data category, purpose, role, and resource**. Representative verification is a separate step when relevant.

### 14.5. Detect Collisions and Contradictions

- Track anomalous duplicate ID frequencies.
- Validate business-impossible relationships.
- Alert when one identifier holds data from multiple schools if design forbids it.
- Monitor under-matching or over-matching rates.
- Run consistency checks along import and sync paths.

### 14.6. Redressability

Design workflows to **split mis-merged profiles**, fix source records, recompute inferred data, revoke wrong access, and review related exports. Traceability is needed to know which systems errors reached.

## 15. Controls Against Re-identification

### 15.1. Separate Mapping Tables

When pseudonymizing, keep info linking codes to identities in strictly permissioned locations with clear purposes. If “de-named” data and the mapping table are transferred to the same party, de-identification effectiveness may fall below expectations.

### 15.2. Choose Scoped Identifiers

Avoid reusing one stable code across organizations and purposes when unnecessary. Distinct per-scope codes with tight linkage governance can be designed, while still checking whether content fields hold identifying signals.

### 15.3. Aggregate and Suppress Small Groups

Reports with small groups or rare cases must evaluate:

- Merging groups when goals are not distorted.
- Suppressing tiny cells or values derivable from totals.
- Reducing dimensions/granularity.
- Restricting overlapping queries and exports.
- Testing impact on report usability.

**Hiding one tiny cell may not suffice**: if table totals and remaining cells remain public, viewers can deduce the hidden cell via simple arithmetic. Assess the entire output.

### 15.4. Controlled Access and Processing Environments

For detailed data needed in research, consider controlled access environments, authorization, export restrictions, and pre-release output checks. **Contracts do not replace technical controls**, yet can add obligations on purpose, recipients, retention, deletion, and no unauthorized linkage.

### 15.5. Statistical Protection Techniques

Measures like aggregation, perturbation, randomization, or **differential privacy** can reduce certain inferences if properly designed. However:

- Effectiveness depends on mechanism, parameters, query count, and threat model.
- Outputs may trade accuracy or utility.
- Not every dataset and flow fits a single technique.
- Having differential privacy on one report does not prove source stores or other exports are safe.

Do not write in docs “completely anonymous” just for using a library or algorithm without real evaluation.

### 15.6. Inspect AI Outputs

Assess risks that model outputs or recommenders leak training data, link users, or infer sensitive attributes. Embed input data controls, authorization, output checks, and reuse restrictions into development requirements.

## 16. Evaluating De-identification Methods by Purpose

A method may lower risk in one context yet fall short in another.

| Method | Potential benefit | Limitations to state |
| --- | --- | --- |
| **Strip name/email** | Removes some direct identifiers. | Quasi-identifiers and auxiliary sources can still identify. |
| **Pseudonymization** | Separates direct IDs from business data. | Linkable via codes, mapping tables, or behavioral patterns. |
| **Identifier hashing** | Can reduce exposure of raw values in proper setups. | Guessable inputs or shared hashes enable linkage; not auto-anonymous. |
| **Group aggregation** | Reduces individual detail in reports. | Small groups, many dimensions, or overlapping queries can reveal info. |
| **Precision reduction** | Limits distinctiveness of time/location/age. | Unique combinations may remain or utility may drop. |
| **Suppression/generalization** | Reduces visibility of rare values. | Must assess inference from totals, auxiliary sources, and multiple releases. |
| **Differential privacy** | Offers mathematical model for some inference bounds when properly deployed. | Requires mechanism design, parameters, privacy budget management; does not protect every data aspect. |
| **Synthetic data** | Can reduce need to supply real data for testing. | Generative models may memorize or reproduce rare samples; requires evaluation. |
| **Controlled research environment** | Reduces copying, joining, and release capability. | Requires operating permissions, output checks, and recipient accountability. |

### 16.1. Do Not Claim “Anonymous” Solely from a Technique Name

Before using “anonymous” in notices or contracts, evaluate **identifiability in real-world context** and applicable legal criteria, including auxiliary info, recipient capabilities, and changes over time.

While lacking sufficient evidence, accurately describe data as **de-identified/pseudonymized/aggregated in a specific way**, rather than promising unidentifiability in every situation.

## 17. Avoid False Trade-offs Between Accuracy and Privacy

The two risk groups should not be solved in absolute isolation.

### 17.1. Dropping IDs Alone Can Increase Misattribution

If student codes are stripped from all workflows, support teams might have to match by name, email, and birth date, causing mix-ups. A well-protected, scoped internal code used strictly where needed **can reduce misattribution errors** without broad exposure.

### 17.2. Putting Global IDs Everywhere Can Increase Linkage

Conversely, if every event, report, vendor, and export holds one global persistent ID, activities are easily joined even when unnecessary. **Separate codes by purpose and access permissions**, keeping internal lookup capability only when needed and valid.

### 17.3. Solutions Must Answer Both Questions

1. How do we ensure data and decisions match the **right subject**?
2. How do we ensure only **authorized people/systems can link** data back to the subject?

This is why Privacy by Design typically requires combining **identity architecture, authorization, data minimization, and governance**, rather than a single technical flag.

## 18. Designing a Safer Identity Mapping Table

### 18.1. Illustrative Model

~~~yaml
identity_linkage_policy:
  scope: learning_platform_multi_school
  canonical_subject_reference: internal_subject_id
  source_identity:
    fields:
      - school_id
      - school_scoped_student_id
    uniqueness_scope: per_school
  allowed_match:
    - verified_source_mapping
    - approved_user_account_binding
  disallowed_automatic_match_as_single_evidence:
    - full_name_only
    - date_of_birth_only
    - email_only_when_not_verified_for_scope
  uncertain_match:
    action: hold_for_authorized_review
    evidence: minimal_provenance
  audit:
    record_mapping_version: true
    retain_personal_evidence: according_to_approved_schedule
  correction:
    split_mismerged_records: supported
    recalculate_dependent_outputs: required
  access:
    mapping_table: restricted_to_authorized_services
    cross_purpose_linking: requires_review
  status: illustrative_not_approved
~~~

This is a **technical template**. Real systems must verify schemas, per-source code uniqueness, applicable law, and related rights. Putting “approved” in a field name does not make an operation actually approved.

### 18.2. Why Is Profile-Splitting Capability Needed?

Once data has been mis-merged, events, reports, and decisions may depend on that link. Without storing provenance and mapping versions, teams might **not know which records return to A and which to B**.

Redressability must be designed upfront: detect, freeze risky actions if needed, re-verify provenance, split records, update dependent results, and review shared data.

## 19. Output Protection and Access Permissions

Re-identification or misidentification can surface through a dashboard, export, API, or support channel. Hence protection is needed across **sources, query paths, outputs, and recipients**.

### 19.1. Dashboards

- Authorize by class, course, duty, and resource.
- Do not display others' data merely because a URL is guessable.
- Evaluate rare statistical cells and multi-filter combinations.
- Keep permissions consistent across screens, downloadable reports, and APIs.
- Avoid presenting inferred labels as definitive facts.

### 19.2. APIs and Data Exports

- Authenticate/authorize per request and subject.
- Return only fields needed for approved purposes.
- Do not fetch records by self-declared email while bypassing account boundaries.
- Inspect data mixing multiple people before generating exports.
- Enforce data contracts and schema checks at sharing points.
- Manage access expiry, download paths, and destinations of exported data.
- Log minimally; do not dump raw personal payloads into errors.

### 19.3. Third Parties

Before sharing, verify:

- Which data is transferred, purpose, and recipient role.
- Which auxiliary data the recipient holds or can easily access.
- Whether the recipient may use linkage codes across datasets.
- Anti-re-identification or anti-reuse conditions where suitable.
- Access controls, retention, deletion, audits, and rights support.
- Transfer requirements and safeguards under applicable law.

**A “no re-identification” clause in a contract does not set risk to zero**. Technical review, data transfer scope, controls, and verifiability remain necessary.

## 20. Risks in Handling Data Subject Rights (DSAR)

Identity verification and accurate record linkage play a vital role when fulfilling access, rectification, erasure, restriction, and other rights under applicable law.

### 20.1. Misattribution Can Create a Secondary Breach

Suppose Person A requests access to progress data. Support searches by full name and returns Person B's profile too. Here, the **rights fulfillment workflow itself** becomes a data exposure source.

Suppose a deletion request gets linked to the wrong ID and deletes B's certificate. Risk spans not only confidentiality, but also integrity, rights/interests, and recoverability.

### 20.2. Verifying the Requester Is Insufficient If Record Matching Fails

Two control layers are needed:

1. **Requester is the true subject or authorized representative** within applicable scope.
2. **Located records truly belong to that subject** without mixing others' data.

A valid login session does not prove profile-matching algorithms were accurate. Pay special attention to partner-imported data, legacy accounts, and shared profiles.

### 20.3. Procedure When Suspecting Mis-merging

- Do not export or delete based on suspected mis-merged matches if harm could result.
- Verify provenance, mapping history, and access rights.
- Request extra proof only when proportionate; do not collect ID documents by default.
- Distinguish an active request from a data-quality/potential security incident case.
- Explain next steps, timelines, and exceptions under applicable law.
- Fix profiles, dependent outputs, and review recipients who got wrong data.
- Keep minimal evidence of decisions and remediation.

**Do not assume requesting extra info always pauses legal deadlines**; check applicable regulations.

## 21. AI Data and Misidentification / Re-identification Risks

Analytics and AI systems can amplify both risks.

### 21.1. Misattributed Inputs

If a model trains or runs inference on mis-merged profiles, generated labels can be **assigned to the wrong person**. Good average model accuracy does not fix per-record provenance errors.

### 21.2. Outputs Can Disclose More

A predicted score on support level, achievement, or preference can relate to an individual, and when joined with another report increases impact. Do not call model output “non-personal” simply because it is a number.

### 21.3. Embeddings or Vectors Do Not Self-Anonymize

Numeric representations can still carry source-data signals enabling matching or inference in certain contexts. Evaluate linkability and recipients, not just whether name columns are absent.

### 21.4. External Model Sharing

If sending profiles or results to an AI vendor, check:

- Which fields traverse APIs and logs.
- What activities the vendor can use data for.
- Whether data can be combined with other sources.
- Retention, purpose, and contract conditions.
- Output checks and limits relating to individual rights.
- Whether reuse for training or other analytics is permitted in context.

### 21.5. Impactful Decisions

When models affect certificates, scholarships, or access opportunities, both **misattribution** and **flawed inference** must be evaluated alongside explainability, reviewability, and applicable rights. Do not resolve via a blanket consent toggle while ignoring necessity and impact.

## 22. Logs, Test Environments, Backups, and Historical Data

### 22.1. Logs Can Hold Linkage Keys

An API may strip emails from primary payloads yet logs keep device IDs, query IDs, URLs, or full identifier strings. When logs are centralized, separate flows can be linked beyond intended scope.

**Requirements:** control logged fields, redaction, authorization, retention, and never dump research/DSAR data into general logs.

### 22.2. Real Data in Staging

Copying learner data into test environments can carry both original identifiers and mapping tables. Even if staging DBs are non-public, more people and systems may hold access. Favor synthetic data or evaluated de-identified data where appropriate.

### 22.3. Backups and Recovery

Backups can retain:

- Old identity mapping tables.
- Previously mis-merged profiles.
- Fixed or deleted inferred outputs.
- Data prior to a de-identification release.

After recovery, mechanisms must restore accurate rectification/erasure states and verify permissions. **Technical restore success does not prove post-restore data is accurate and private.**

### 22.4. Risk Grows Over Time

A dataset previously hard to link can become easily linkable as new auxiliary sources emerge, shared volume grows, or analytical techniques evolve. Therefore re-identification risk assessments require **reassessment conditions**, not a “safe forever” conclusion.

## 23. Integrating Risks into PIA/DPIA

PIA/DPIA is a vehicle for assessing necessity, individual impacts, and mitigation measures when required by law or governance programs. Screen **before publishing data or putting models into decisions**, while design changes remain feasible.

### 23.1. PIA Questions for Misidentification

- Which identifiers are used, and where are they uniquely scoped?
- Are there imports from schools/partners with varying structures?
- When matches are uncertain, does the system auto-process or route to review?
- Are impactful decisions or sensitive data affected?
- Can mis-merging be detected, split, fixed, and remediated?
- Does fulfilling access/erasure check the right records and recipients?

### 23.2. PIA Questions for Re-identification

- Which data categories will be shared/published and at what granularity?
- Are there quasi-identifiers, rare groups, granular timestamps, behavioral sequences?
- Who can access, what auxiliary sources exist, can multiple exports be joined?
- Is publication reversible or will data persist beyond control?
- Do de-identification techniques have evaluation evidence in real context?
- Are purpose limits, rights, contracts, output checks, and retention schedules in place?
- Can the goal be met with less detailed data or safer access modes?

### 23.3. Assessing Rights and Transparency

Processing details must align with the **privacy notice** and choice/consent mechanisms where applicable law requires. However, stating “data may be re-linked” **does not automatically make high-risk sharing valid**. Check purpose, legal basis/conditions, minimization, and risk reduction first.

### 23.4. Pre-Deployment Decisions

PIA/review outcomes may require:

- Not sharing granular datasets.
- Allowing access only inside controlled environments.
- Dropping rare fields or lowering granularity.
- Replacing auto-merge rules with proportionate verification.
- Redefining purpose and removing unneeded data.
- Changing data-usage models or dropping impactful automated decisions.
- Holding release until related controls and conditions complete.

Not every risk can be “accepted” by signature alone if the activity lacks legal basis or violates mandatory conditions.

## 24. Residual Risk Assessment and Approval Accountability

**Inherent risk** reflects the scenario before planned controls. **Residual risk** reflects the assessment after measures have actually been implemented and verified.

Example:

| Measure | Expected outcome | Evidence needed |
| --- | --- | --- |
| Keep school code alongside student code. | Reduce cross-school mis-merging. | Contracts, uniqueness tests, test import data. |
| Block uncertain fuzzy matches. | Reduce wrong consolidations. | Threshold tests, review queue, decision logs. |
| Strip exact timestamps in reports. | Reduce distinctive identifying combinations. | Output schema and linkage risk review. |
| Suppress tiny groups. | Reduce statistical table inference. | Output tests and derivable totals checks. |
| Restrict access to mapping tables. | Reduce ability to tie codes to identities. | Access tests, audits, and retention. |
| Limit and inspect exported data. | Reduce unneeded/out-of-scope sharing. | Data contracts, vendor review, export sample checks. |
| Provide path to fix records and inferred outputs. | Reduce consequences when misattribution happens. | Data lineage, record-fix/split tests. |

If controls sit only in plans without evidence, **do not lower risk scores as though operating**. Residual assessments must record accountable persons, assumptions, and review milestones.

## 25. Running Example: Releasing Learning Data for Research

**Hypothetical context:** a platform wants to share data so a research group can evaluate learning activity. Source data contains name, school code, student code, class, age, course code, completion time, and grades.

The team proposes removing name/email and releasing the detailed table to the partner.

### 25.1. Step 1 — Identify the Real Purpose

The research goal is comparing **completion rates across course groups**, not necessarily evaluating specific individuals. Ask:

- Is one row per learner needed?
- Is second-level completion time needed?
- Does the partner need stable student IDs across courses?
- Could only sufficiently large group statistics be sent?
- Do source usage and sharing have proper legal basis/conditions?

### 25.2. Step 2 — Examine Both Risks Together

**Misidentification:** if multiple schools reuse code 1234, merging without school code can yield wrong grade rows. The research report becomes wrong not only on privacy, but also scientifically.

**Re-identification:** if the table keeps rare classes and exact completion dates, the partner can identify an individual in that class via external rosters. Despite lacking names, the table still reveals individual grades.

### 25.3. Step 3 — Compare Options

| Option | Data transferred | Risks to assess |
| --- | --- | --- |
| **A: De-named individual-level table** | Grades, class, age, timestamp, and pseudonymous ID. | Re-linkage via attribute combinations and stable codes. |
| **B: Group statistics** | Completion rates across appropriate groups. | Small groups, overlapping totals, and ability to infer hidden cells. |
| **C: Research in controlled environment** | No detailed table exported; restricted access and output checks. | Permissions, logs, query controls, operational safety. |
| **D: Share no personal data** | Verified results only or no data transfer. | Can sharply cut risk yet must check if goals are met. |

Do not conclude options B/C are automatically lawful or anonymous. The organization must assess specific data, auxiliary sources, contracts, learner expectations, rights, purposes, and applicable regulations.

### 25.4. Step 4 — Pre-Release Requirements

- Research purpose and processing conditions assessed.
- Source data checked for scoped identifiers.
- Unneeded fields removed or granularity lowered.
- Rare groups, quasi-identifier combinations, and inferable outputs evaluated.
- Prior exports and recipient auxiliary data reviewed.
- Recipients, rights, contracts, retention, and DSAR support defined.
- Independent testing, residual risk documentation, and approver sign-off.
- Share only when conditions are met; if insufficient, hold unreleased.

## 26. Sample Risk Register

A register must record **risks with specific subjects and consequences**, not merely a code number.

~~~yaml
privacy_risk:
  risk_id: PRIV-RISK-REID-004
  scenario: "Re-identifying learners via rare course combinations and granular timestamps"
  processing_activity: learning_research_export
  data_subjects:
    - learner
  data_categories:
    - course_code
    - age_band
    - completion_time
    - assessment_result
  event: auxiliary_dataset_linkage
  affected_rights_and_harms:
    - unintended_disclosure_of_learning_outcomes
    - unexpected_cross_purpose_linkage
  initial_assessment:
    likelihood: requires_evidence
    impact: requires_evidence
    uncertainty: high
  existing_controls:
    - direct_identifiers_removed
  proposed_controls:
    - review_need_for_record_level_export
    - reduce_time_granularity
    - assess_small_and_overlapping_groups
    - restrict_data_recipient_and_outputs
    - define_and_test_retention
  residual_assessment:
    status: pending_implementation_and_validation
  owner: assigned_privacy_risk_owner
  processing_conditions_review: pending
  evidence:
    data_inventory_ref: pending
    output_risk_test_ref: pending
    vendor_review_ref: pending
  release_gate: blocked_until_conditions_met
  review_triggers:
    - new_recipient
    - new_auxiliary_dataset
    - additional_export
    - new_fields
    - new_usage_purpose
~~~

These values are **illustrative only**, not test results or approval grounds. When facts are missing, hold pending status; do not write a low score just to make records look clean.

### 26.1. Risk Register for Misidentification

At minimum, state ID sources, conflicting fields, merging systems, expected consequences, detection mechanisms, correction methods, and dependent systems. Assign someone accountable for **identifier testing**, not just the general security team.

## 27. Translating Controls into Requirements and Acceptance Criteria

A pledge “to avoid mis-merging and prevent re-identification” is untestable. Bind it with concrete requirements.

### 27.1. Requirements for Accurate Identification

- All learning events use subject identifiers verified within approved scope.
- Identifiers unique only per school must always accompany school codes during import and matching.
- Never auto-merge profiles when the sole signal is name or an easily collided attribute.
- Uncertain matches must enter a pending state with a review workflow.
- Rollback, source correction, and dependent-output recomputation paths exist.

### 27.2. Requirements for Reducing Re-identification Potential

- Exports contain only fields genuinely needed for approved purposes.
- Never send mapping tables alongside shared datasets outside permitted scope.
- Statistical sets must be tested for small groups, overlapping exports, and relevant auxiliary sources.
- Recipients cannot freely access full datasets if restricted access suffices.
- Changes to fields, purposes, recipients, or granularity trigger risk re-review.
- Conclusions on reduced identifiability require evidence and scope, never promising “impossible to re-identify”.

### 27.3. Given–When–Then Scenarios

~~~gherkin
Feature: Accurate person linkage and reduced identification risk

  Scenario: Two schools share the same student ID
    Given School A and School B both have a learner with ID 00124
    When data is imported into the progress store
    Then the system does not merge profiles based solely on ID 00124
    And each record preserves proper provenance and scoped identifier
    And reports do not mix data of the two learners

  Scenario: Profile matching lacks sufficient evidence
    Given two records share name and date of birth
    And verification sources are insufficient to confirm the same person
    When the account merge job runs
    Then the system does not auto-merge data or transfer access rights
    And the case routes to controlled review

  Scenario: Research export contains rare groups
    Given dataset contains granular fields for a rare course
    When preparing an export for a proposed recipient
    Then re-identification risk assessment must examine attribute combinations
    And small groups, auxiliary sources, and overlapping exports are reviewed
    And unapproved exports are blocked from release

  Scenario: Fixing records after mis-merging
    Given A's progress data was wrongly attached to B
    When source verification results are approved
    Then the system splits or fixes links per workflow
    And reviews dependent inferred results, exports, and recipients
    And records minimal remediation evidence
~~~

These scenarios are **business test templates**. Acceptance thresholds, review policies, and release criteria must reflect real activities, not assuming one passing test suffices.

## 28. Responsible Re-identification Risk Testing

When evaluating de-identified data, teams can test rare combinations, linkage potential within authorized scope, and report inferability. Organize **authorized, purpose-limited testing without creating intrusive actions on real individuals' data**.

### 28.1. Establishing Safe Scope

- Use only authorized data or synthetic sets suited for testing goals.
- Define auxiliary sources permitted for consideration in the threat model.
- Do not attempt to determine real individuals' identities outside approved scope.
- Protect test results and evidence; never distribute lists of identifiable people.
- Define stop conditions if disclosure risks or violations surface.
- Focus reports on **risk pathways, impact levels, and mitigation measures**, not building lists of recovered identities.

### 28.2. Checking Uniqueness and Linkage

Check group size distributions, rare quasi-identifier combinations, and granularity impacts. When using real data, minimize visibility in test results and obey permissions.

A finding of “no unique combinations across selected fields” is only partial evidence; it does not prove auxiliary sources, other attributes, or future behavior cannot link.

### 28.3. Testing Report Sets, Not Just Single Tables

Two reports with overlapping totals/groups can jointly disclose info even when each individually meets group thresholds. Govern **query history and released output sets** within appropriate scope.

### 28.4. Post-Change Testing

If the product opens a new course with only a few learners, a previously safe report can turn sensitive. Adding a date field or new recipient requires reassessment. Re-identification testing **is not a one-time task**.

## 29. Monitoring Metrics and Warning Signals

Metrics must tie to **harm reduction** and drift detection, not merely counting de-named files.

| Metric | Illustrative tracking method | Notes |
| --- | --- | --- |
| **Profile match review rate** | Cases with insufficient signals / total match proposals. | Rising rate may reflect better detection, not poorer quality. |
| **Confirmed misattribution cases** | Mis-merge incidents with evidence. | Track consequences and affected systems. |
| **Scoped-ID test coverage** | Tested import/match flows / total relevant flows. | Must cover ETL, CSV, API, and reporting stores. |
| **Exports reviewed for re-identification** | Assessed exports / total exports in review scope. | Never treat uninventoried exports as safe. |
| **Unresolved rare groups** | Detected via report and auxiliary source checks. | Do not apply one numeric threshold to all data. |
| **Shared data with clear purpose/recipient** | Flows with related approvals / total flows. | Must verify actual configurations. |
| **Verified control ratio** | Controls with tests/evidence / committed controls. | Do not count plans as operating. |
| **Dependent-data correction coverage** | Derived pipelines with fix/recompute paths / total relevant pipelines. | Crucial when misidentification spreads to AI. |
| **Age of data and exports** | Datasets kept past planned schedule. | Must weigh valid retention exceptions and backups. |
| **Change-triggered reviews** | New purposes, fields, partners, regions. | Count meaningful changes accurately, not just docs. |

Do not optimize for “0 errors detected” by suppressing bug reports. Mechanisms to record errors, fix them, and assess real impacts are needed.

## 30. Misconceptions to Avoid

| Misconception | Why wrong or incomplete | Proper assessment |
| --- | --- | --- |
| **“Stripping names is anonymous.”** | Combined attributes can re-identify. | Check quasi-identifiers, auxiliary sources, and context. |
| **“Hashed emails so nobody can link.”** | Stable codes or guessable inputs still allow linkage. | Assess generation, scope, mapping tables, and recipients. |
| **“5 people in a group is safe.”** | Group may still share uniform sensitive attributes or be deduced across reports. | Assess entire outputs and threat model. |
| **“No ID means no personal data.”** | Data can still relate to identifiable individuals. | Assess singling out, linkability, and inference. |
| **“Only hackers re-identify.”** | Valid recipients can link outside purpose. | Consider internal users, partners, and auxiliary sources. |
| **“Same name means same profile.”** | Names are not sufficiently unique. | Use scoped identifiers and trusted provenance. |
| **“Merge as much as possible.”** | False matches raise harm and skew decisions. | Use thresholds, uncertainty zones, and correction paths. |
| **“Good auth means accurate data export.”** | Underlying store may already be mis-merged. | Check identity and record linkage separately. |
| **“Global IDs solve everything.”** | Increases cross-purpose linkage potential. | Design identifier scope and linkage permissions. |
| **“AI-transformed data is safe.”** | Vectors, labels, and models may retain linkage signals. | Assess inputs, outputs, recipients, and inferability. |
| **“Signing a no-re-identification pledge suffices.”** | Clauses do not automatically reduce technical capability. | Add minimization, permissions, and output testing. |
| **“Zero past incidents means zero risk.”** | May be undetected or auxiliary sources unexamined. | Record uncertainty, run controlled tests, and set review triggers. |
| **“PIA done means no further review.”** | Data, auxiliary sources, and recipients evolve. | Set reassessment schedules and conditions. |
| **“Consent allows any sharing.”** | Consent is scoped; purpose, minimization, and safeguard duties still apply. | Assess each purpose, condition, and recipient separately. |
| **“One de-identified flag is enough.”** | Fails to state technique, context, and residual risk. | Maintain records, evidence, owners, and assessment scope. |

## 31. Practice Scenarios

### Scenario A — Two Learners Sharing a Name

Two people in different classes share full name and birth date. The reporting system automatically merges their grades.

**Question:** Is this misidentification or re-identification? Which controls are missing?

**Hint:** This is **misidentification**. Check scoped identifiers, provenance, matching logic, review on uncertainty, and derived-output correction paths. Check whether anyone viewed or received wrong data.

### Scenario B — Dataset Without Email

A research set strips names/emails yet keeps age brackets, a very rare course, minute-level completion timestamps, and grades.

**Question:** Can this data be called anonymous?

**Hint:** Cannot conclude yet. Must assess quasi-identifier combinations, rare groups, auxiliary data, recipients, prior exports, inference capability, and legal identification conditions. Do not use stripping two columns as sole proof.

### Scenario C — Repeated Hash Code

Two units receive different datasets both containing a code deterministically generated from email addresses.

**Question:** What risk arises?

**Hint:** Units can link records via the stable code even without knowing raw emails. Assess scoped codes, hash generation, who can link, and sharing rationale.

### Scenario D — Very Small Class Report

A public dashboard displays counts of learners needing support in a class of three, along with age and subject filters.

**Question:** Why is showing only totals insufficient protection?

**Hint:** Filters can isolate small or single-person groups, letting viewers deduce an individual's outcome. Inspect the entire report suite, overlapping totals, and people knowing class rosters. Consider reducing granularity, limiting publication, or controlled access.

### Scenario E — Fixed Source, Stale Model

A misattributed progress profile from last month was fixed in the main database, yet the predicted score on the advisor dashboard remained unchanged.

**Question:** What governance measures are needed?

**Hint:** Data lineage, identifying dependent outputs, recomputing/invalidating labels, checking old exports/recipients, and assessing impact. Fixing source records does not automatically fix all outputs.

### Scenario F — DSAR Returns Wrong Data

A learner requests a data copy; staff verify the right account, yet the export tool joins by name and returns another person's grades too.

**Question:** Why is account authentication insufficient?

**Hint:** Workflows must check **both requester authority and whether records belong to that subject**. Check exports, ID joins, third-party data, and delivery security; evaluate an incident if sent in error.

### Scenario G — Aggregate Tables and Overlapping Queries

Report A shows total learners completing a course. Report B shows total completions minus a small group, letting viewers deduce the excluded group's results.

**Question:** Is suppressing single small cells enough?

**Hint:** No. Must examine inferability across multiple outputs, totals, and filters. Consider adjusting release structure, query limits, and output checking procedures.

### Scenario H — Children's Research Data

An organization wants to share detailed children's learning data with an analytics vendor, plus inferred learning-ability labels.

**Question:** Why is deep review required?

**Hint:** Specially protected subjects, impactful inferred data, easily linked info combinations in small groups, representative roles, and applicable legal conditions. Assess necessity, lower-data options, recipients, risks, and PIA/DPIA where required.

### Scenario I — Repurposing Data After Three Years

A dataset previously used only for cohort analytics is proposed for linkage with career profiles.

**Question:** Is the old risk assessment enough?

**Hint:** Cannot assume so. Recipients, purposes, auxiliary sources, and consequences change. Re-examine legal basis, purpose limits, linkability, rights, transparency, and controls before deciding.

### Scenario J — Staging Holds Mapping Table Too

Developers use a pseudonymized research warehouse copy in staging, yet the same environment holds the table mapping codes to real emails.

**Question:** Where is the re-identification risk?

**Hint:** Linkage capability remains in an environment likely having broader user/access permissions. Separate/protect mapping tables, minimize test data, restrict permissions, and set deletion schedules; never call such data strictly anonymous.

## 32. Self-Check Questions

**Question 1.** A person receives another person's grades. Which risk category is this?

*Hint:* Misidentification/data misattribution, potentially leading to disclosure and wrong decisions.

**Question 2.** Is data with names and emails removed definitely anonymous?

*Hint:* No. Must examine quasi-identifiers, linkability, auxiliary data, and context.

**Question 3.** Why is using a global student ID across every system not always a good solution?

*Hint:* It may reduce mix-ups yet heighten cross-purpose linkage; need scoped identifiers and controlled mapping links.

**Question 4.** What does the 8.33% unique-group metric in the example prove?

*Hint:* Uniqueness of attribute combinations within the examined dataset; **not re-identification probability** or legal safety.

**Question 5.** Can a partner's signed pledge replace technical assessment?

*Hint:* No. Contract clauses can supplement yet do not replace data reduction, permissions, and output checks.

**Question 6.** How does misidentification relate to rectification/erasure rights?

*Hint:* Can edit/delete the wrong person or miss right records; must verify requester and record linkage.

**Question 7.** Why does inferred data require lineage governance?

*Hint:* Outputs may stem from misattributed or subsequently fixed sources, needing updates/revocation in dependent systems.

**Question 8.** A pseudonymization technique is running. Can risk be marked zero?

*Hint:* No; examine mapping tables, stable codes, content data, recipients, and auxiliary capabilities.

**Question 9.** Why does previously well-assessed data still need reassessment?

*Hint:* New exports, auxiliary sources, recipients, technologies, laws, and purposes evolve over time.

**Question 10.** Why can a PIA document not replace schema and authorization testing?

*Hint:* PIA identifies risks/controls; tests prove controls are deployed and work within specific scope.

## 33. Pre-Merge and Pre-Sharing Checklist

### 33.1. Before Merging Profiles or Identifying Subjects

- [ ] Clearly defined purpose and legal basis/conditions for merging data.
- [ ] Identified each identifier and **uniqueness scope**, never assuming codes are globally unique across the organization.
- [ ] Record provenance and version logged sufficiently for traceability.
- [ ] Assessed false match and false non-match risks in real context.
- [ ] No auto-merging based on a single easily collided attribute or untrusted data.
- [ ] Review workflow exists for uncertain merge matches.
- [ ] Tests cover duplicate names, cross-source ID collisions, missing data, and ID changes.
- [ ] Post-merge authorization enforced; never auto-granting read rights to others' data.
- [ ] Plan exists to split profiles, fix data, and update inferred outputs when errors surface.
- [ ] Subject rights workflows never return, edit, or delete profiles solely on ambiguous search hits.

### 33.2. Before De-identifying or Sharing

- [ ] Purpose and recipients defined, with sharing conditions and limits assessed.
- [ ] Verified whether purpose can be achieved with aggregate/less granular data.
- [ ] Inventoried direct and indirect fields increasing identifiability.
- [ ] Examined quasi-identifier combinations, rare groups, and distinctive behavioral sequences.
- [ ] Reasonably considered auxiliary data sources and recipient capabilities.
- [ ] Assessed joining across multiple exports, queries, and overlapping reports.
- [ ] If pseudonymized, mapping tables are protected and linkage purposes restricted.
- [ ] Hashes, embeddings, synthetic data, or single algorithms are not treated as automatic “anonymity” proof.
- [ ] Recipient controls, permissions, contracts, retention, and deletion are in place.
- [ ] Output checks exist; datasets failing conditions are withheld from publication.
- [ ] Notice, rights, choice/consent, and conditions under applicable law reviewed.
- [ ] PIA/DPIA screening done where scale, data, or risk requires.
- [ ] Inherent and residual risks documented separately with evidence and owners.
- [ ] Unverified assumptions have assignees and are never treated as “passed”.
- [ ] Reassessment triggers exist when purpose, data, recipients, auxiliary sources, or methods change.

## 34. Summary

**Misidentification** is the risk of **attaching data, activities, or decisions to the wrong subject**. **Re-identification** is the risk of **linking de-identified information back to a specific individual**, potentially via indirect fields, auxiliary sources, distinctive behaviors, or combined exports. The two risks differ yet can co-occur in one data flow.

To manage them effectively, start from **purpose and necessity**, determine identifier sources and scope, verify matching quality, reduce data/granularity, restrict linkability and sharing, protect mapping tables, inspect outputs, and design remediation paths when data is wrong. Controls must be verified across **APIs, ETL, dashboards, AI models, exports, vendors, and subject rights workflows**, not merely documented on paper.

Within **SECURITY_DATA_PROTECTION_PRIVACY**, this is core to **privacy risk assessment and Privacy by Design**: purpose specification, minimization, transparent notice, choice, subject rights, recipient governance, retention/deletion, and PIA/DPIA across the entire data lifecycle.

**Final takeaway:** good design must both **know when a record truly belongs to someone** and **limit who is allowed to connect data fragments back to a person**. Do not misattribute, do not expand linkage capability beyond purpose, and never call data “anonymous” without grounded assessment.

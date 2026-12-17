# Consent and lawful basis

Consent and lawful basis are two key concepts in privacy governance. They help an organization determine why it is permitted to process personal data, what information must be provided to data subjects, how decisions are recorded, and how to respond when purposes or individual choices change. Choosing the right processing basis is essential for designing responsible collection, use, sharing, retention, and deletion workflows.

Consent is only one of several bases that may authorize data processing under certain legal frameworks. An organization should neither request consent for every processing activity nor choose consent simply because adding a UI checkbox is convenient. The processing basis must be determined by specific purpose, relationship with the individual, nature of the data, context, and applicable law. When an organization relies on consent, that consent must meet legal conditions, be provable, and remain withdrawable under applicable rules.

Within the **SECURITY_GOVERNANCE_RISK** program, privacy governance connects processing basis selection with risk assessment, data classification, controller/processor roles, access control, retention, vendors, evidence, and accountability. Decisions on consent and lawful basis must be recorded in processing activity records, assigned an owner, and reviewed when purposes, technologies, subjects, or obligations shift.

## 1. What are consent and lawful basis?

**Lawful basis** is the legal ground an organization relies on to process personal data under applicable law. Exact names, lists, and conditions vary across countries, regions, and data categories. In some frameworks, multiple bases exist and consent is merely one option among them.

**Consent** is an individual's agreement for one or more specific data processing purposes, given in a manner meeting applicable legal requirements. In regimes requiring explicit clarity, organizations typically must prove the individual was informed, had genuine choice, and performed an affirmative action.

These two concepts answer distinct questions:

- Lawful basis: upon which legal ground does the organization carry out this processing activity?
- Consent: has the individual given valid agreement for the specific purpose?

If the organization relies on contract performance or legal obligation, obtaining consent for that exact activity is not necessarily required. Conversely, if consent is the chosen basis, the organization must manage consent evidence and withdrawal mechanisms. A checkbox, signature, or "Agree" button does not automatically create a valid basis if underlying conditions are unmet.

### 1.1. Distinguishing consent from notice, acknowledgement, and preference

| Concept | Meaning | Example |
|---|---|---|
| Privacy notice | Informing individuals about processing activities and relevant rights | Explaining purpose, data categories, recipients, and retention period |
| Acknowledgement | Confirming an individual received or read information | Employee acknowledging receipt of device usage policy |
| Preference | Choice regarding service delivery or communication style | Selecting email instead of SMS |
| Consent | Agreement serving as legal basis for a processing purpose when law permits | Voluntarily subscribing to marketing emails |

Confirming receipt of a notice is not necessarily consent. Selecting language or contact channel preferences also does not automatically constitute a legal basis to process data for every purpose. Systems must record the exact type of decision rather than using a single `"consent=true"` flag for every choice.

### 1.2. Not all data processing requires consent

Certain activities may be necessary to perform a contract, comply with a legal obligation, or execute a legally mandated task. If an organization requests consent for activities where individuals lack genuine choice, or uses consent to mask a more fitting basis, validity and transparency suffer.

Conversely, if an organization relies on consent for an optional purpose, it must stop processing for that purpose once consent is withdrawn, unless an independent valid basis exists and individuals are properly informed under law. Do not retroactively switch bases merely to sustain processing after withdrawal.

## 2. Determining the processing basis by purpose

An organization may process the same individual's data for multiple purposes. Each purpose may require a different basis, dataset, retention period, and access level. Hence, avoid picking one blanket lawful basis across an entire customer relationship or system.

For example, an e-commerce platform may:

- Process a delivery address to fulfill an order.
- Retain invoices for accounting or tax obligations.
- Use contact details to send optional ads based on consent when law requires.
- Analyze behavior to improve services under an appropriate basis, after evaluating transparency, objection rights, and related conditions.
- Process data to protect systems or investigate fraud on a ground permitted by applicable law.

These purposes should not be bundled into a single "agree to all processing activities" prompt. Separate them so individuals understand which choices are mandatory for service, which are optional, and what basis the organization relies on.

### 2.1. Workflow to determine lawful basis

1. Identify the specific purpose and benefit served by processing.
2. Identify data categories, data subjects, collection sources, and recipients.
3. Describe processing operations: collection, recording, analysis, sharing, retention, deletion, or transfer.
4. Identify applicable laws, sector rules, contracts, and context.
5. Cross-check bases recognized by applicable law and each basis's conditions.
6. Assess necessity, proportionality, individual rights, and reasonable expectations.
7. Record chosen basis, rationale, limits, and approver.
8. Design matching notices, controls, records, and rights fulfillment workflows.
9. Reassess when purposes, data, technology, recipients, or laws change.

Do not pick a basis post-deployment merely to legitimize an existing activity. The basis must be set before processing starts and reflected in system design, privacy notices, and governance records.

## 3. Common lawful bases in certain legal frameworks

A widely referenced example is the set of processing bases under the EU GDPR. The table below illustrates common categories, though it is neither universal nor a substitute for checking local law in each jurisdiction. Applicable law may specify different names, conditions, procedures, and rights.

| Common basis in GDPR model | General meaning | Illustrative example | Cautions |
|---|---|---|---|
| Consent | Individual agrees to a specific purpose per statutory conditions | Subscribing to optional marketing newsletters | Must be freely given, specific, informed, unambiguous, and provable; withdrawal must be respected |
| Contract | Processing necessary to perform a contract with the individual or pre-contract steps | Using address to deliver a placed order | Do not expand into every business-beneficial activity; must truly be necessary for the contract |
| Legal obligation | Processing necessary to comply with a legal duty binding the controller | Retaining transaction records for tax or accounting mandates | Must identify specific obligation and needed data scope |
| Vital interests | Processing necessary to protect vital life interests of an individual or another where law allows | Supplying crucial info during medical emergency | Usually a narrow basis; avoid where ordinary bases fit better |
| Public task | Processing necessary to perform a task assigned under public interest or official authority | Public authority processing records per statutory duty | Requires valid legal mandate and authority |
| Legitimate interests | Processing necessary for legitimate interests of organization or third party, balanced against individual rights and interests per law | Certain fraud prevention or system security activities | Requires balancing assessment of interest, necessity, impact, and expectations; objection rights may apply |

### 3.1. Contractual basis must be genuinely necessary

Not every clause placed inside terms of service becomes "necessary to perform a contract." Ask whether the contract can still be performed without that data processing, and whether less intrusive options exist. Inserting optional ad or analytics clauses into contracts does not automatically turn them into necessary processing.

### 3.2. Legal obligations must be identifiable

When relying on legal obligation, records must name the concrete obligation, relevant statute or regulation, required data categories, duration, and processing scope. Avoid writing generically "as required by law" without verifiable references.

### 3.3. Legitimate interests require a balancing assessment

In frameworks recognizing this basis, organizations typically assess three elements: whether the pursued interest is legitimate; whether processing is necessary to achieve it; and whether individual rights, interests, and expectations override it. Document outcomes alongside mitigations, provided information, and objection workflows if applicable.

Not all countries recognize legitimate interests in the same manner. Use it only when allowed by applicable law and confirmed by legal/privacy.

### 3.4. Bases for sensitive data or special categories

Some laws impose extra conditions when processing sensitive data, health data, biometrics, children's data, or special categories. Certain frameworks require both a general lawful basis and a specific supplemental condition. Selecting a general basis does not automatically meet supplemental conditions.

Organizations must accurately verify data classification, purpose, supplemental conditions, access limits, safeguards, and impact assessment or notice obligations if any. Do not infer that "having consent" permits any sensitive data processing.

## 4. Criteria for valid consent

Detailed conditions depend on applicable law. In many modern legal frameworks, valid consent exhibits qualities such as freely given, specific, informed, unambiguous, and provable. Certain activities or data categories may require stricter expressions.

### 4.1. Freely given

Individuals must enjoy real choice. Do not coerce, penalize, obstruct, or condition non-essential service access on agreeing to optional purposes. If refusing consent strips access to a feature unrelated to that purpose, voluntariness becomes questionable.

Power imbalances must also be considered. In employment relationships, the organization holds greater leverage over employees; thus consent is not always suitable for HR data processing. Assess whether staff can refuse without detriment and whether another basis fits better.

### 4.2. Specific to purpose

Consent must attach to a sufficiently clear purpose. Do not combine disparate goals like marketing, partner sharing, personalization, and research under one choice if individuals need separate selection options. New purposes or major shifts may require re-evaluating basis and notice, or obtaining fresh consent if consent is relied upon.

### 4.3. Informed

Before agreeing, individuals need suitable information to understand who processes data, purposes, data categories, recipients or recipient categories, retention periods or criteria, their rights, and how to withdraw consent when applicable. Information must be easy to find and understand—not buried in dense text or confusing language.

### 4.4. Unambiguous affirmative action

Consent usually requires a clear affirmative action indicating choice, such as actively toggling a setting or ticking an unchecked box. Silence, inactivity, continued browsing, or pre-ticked boxes should not count as consent when law requires affirmative action.

### 4.5. Explicit consent when required by law

Certain activities or data types may demand stricter explicit consent. Identify specific mandates under applicable law, store the exact declaration or confirmation action, and avoid assuming every button click qualifies.

### 4.6. Easy withdrawal

Where consent is the processing basis, individuals need convenient ways to withdraw per law. Withdrawing should not be substantially harder than giving consent. Define intake channels, effective timing, systems needing updates, and data recipients requiring notification when obligated.

## 5. Designing consent interfaces and flows

The consent UI is a governance enforcement point. Presentation shapes whether individuals grasp choices and decide freely.

### 5.1. Presenting purposes separately

When multiple optional purposes exist, offer separate choices where needed. For instance, service notifications and marketing promotions are not necessarily the same purpose. Avoid a single "Accept all" button if it prevents individuals from selecting purposes independently.

### 5.2. Avoiding misleading defaults

Do not pre-check consent boxes, hide reject buttons compared to accept buttons, or apply coercive colors, layouts, or multi-step friction. Rejection paths must be clear and impose no penalty unrelated to core service.

### 5.3. Delivering information at the right time

Notices must appear before individuals choose. Layered short notices linking to detailed info in user-friendly language work well. Clearly state organization, purpose, data categories, and relevant rights.

### 5.4. Enabling choices by purpose and channel

Where appropriate, allow selection by purpose, information type, contact channel, or partner category. Do not force consent to every purpose just to access a service that does not require them.

### 5.5. Versioning content

Retain exact versions of privacy notices, consent wording, UI screens, and configurations displayed when consent was given. When content changes, determine whether re-notification or fresh consent is needed.

## 6. Managing the consent lifecycle

Consent must be governed from request until expiration, withdrawal, or mismatch with purpose.

```mermaid
flowchart TD
    A[Define purpose and lawful basis] --> B[Design notice and consent choices]
    B --> C[Individual makes choice]
    C --> D{Consent valid and needed?}
    D -->|Yes| E[Record evidence and enforce choice]
    D -->|No| F[Do not rely on consent; assess basis or halt processing]
    E --> G[Process within disclosed scope]
    G --> H[Monitor changes, rights, and duration]
    H --> I{Withdrawal or purpose change?}
    I -->|Withdraw| J[Stop consent-based processing and propagate state]
    I -->|Purpose change| K[Reassess basis and notices]
    K --> B
    J --> L[Handle remaining data per law and retention]
    L --> M[Retain records and audit trail]
```

### 6.1. Before obtaining consent

- Identify controller and processing participants.
- Describe purpose and minimum necessary data.
- Define lawful basis per purpose.
- Check whether consent is required or another basis fits.
- Identify special mandates for sensitive data, children, or special contexts.
- Design notices, choices, withdrawal paths, and evidence logging.
- Test UI to eliminate pre-selection or dark patterns.

### 6.2. When obtaining consent

Log what information the individual saw, which purposes were chosen, timestamp, channel, and specific action. If obtained through a representative or guardian, verify authority and mandates under applicable law.

### 6.3. During processing

Use data solely within permitted purpose and scope. Ensure downstream systems receive accurate consent state, users can access preference management, and changes are logged. Review when purposes, data categories, recipients, or technologies change.

### 6.4. When consent is withdrawn

Accept requests via published channels, verify appropriately without adding needless hurdles, update status, halt consent-based processing, and notify relevant systems or recipients when required. Evaluate remaining data under retention obligations, independent bases, and deletion/restriction rules.

### 6.5. When consent becomes stale

Consent may lose suitability when purposes shift, notices undergo material updates, customer relationships change, or long intervals render original context outdated. Define when to re-notify, seek fresh consent, or rely on another valid independent basis if permitted by law.

## 7. Managing consent withdrawal

Consent withdrawal is part of personal data control. Workflows must ensure requests are received, verified, executed, and thoroughly documented.

### 7.1. Processing steps

1. Receive request through published channel.
2. Identify individual, purpose, and scope of consent to withdraw.
3. Verify identity proportionally without excessive data collection.
4. Record receipt timestamp and effective withdrawal timestamp per law.
5. Update consent ledger or preference service.
6. Halt consent-based processing across relevant scope.
7. Propagate status to applications, vendors, and data recipients where needed.
8. Handle collected data per retention obligations, remaining bases, and deletion/restriction rules.
9. Notify individual of outcome within applicable timeline.
10. Retain completion evidence and justified exceptions.

### 7.2. Withdrawing consent does not mean deleting all data immediately

Withdrawal ends reliance on consent for the relevant activity under applicable legal rules. Whether data must be deleted depends on retention obligations, other independent processing bases, individual rights, and restriction rules. Distinguish:

- Stopping processing for the consent-based purpose.
- Deleting data when obligated or validly requested.
- Retaining minimal data for legal obligations or legal defense where law permits.
- Restricting access or use pending resolution.
- Keeping a minimal record of withdrawal to prove compliance and block unwanted re-contact, if permitted by law.

Never use mandatory record-keeping as an excuse to continue optional marketing or analytics.

### 7.3. Multi-channel withdrawal

If individuals withdraw via website, app, email, or support, channels must stay synchronized. Maintain a single source of truth or controlled synchronization mechanism. If systems sync slowly, define SLAs and temporary blocks to prevent continuing outreach during sync lags.

## 8. Records proving consent

When relying on consent, the organization must prove consent met applicable conditions and matched the exact purpose.

| Field | Content |
|---|---|
| Consent ID | Unique identifier of consent event or record |
| Data subject reference | Protected individual identifier or reference |
| Controller | Accountable organization |
| Purpose ID | Specific consented purpose |
| Data categories | Relevant data groups |
| Notice version | Version of privacy notice provided |
| Consent wording / UI version | Exact wording or UI version shown at selection |
| Choice | Granted, denied, changed, or withdrawn |
| Affirmative action | Action demonstrating choice |
| Timestamp / channel | Time and channel recorded |
| Collection context | Context, device, or workflow where needed and allowed |
| Legal basis reference | Recorded processing basis for purpose |
| Withdrawal timestamp | Time of withdrawal if applicable |
| Downstream propagation | Systems/recipients confirming status update |
| Evidence reference | Supporting artifact or audit log |

### 8.1. Evidence must suffice without excessive collection

Do not gather unneeded device telemetry or behavioral info solely to prove consent. Define minimum metadata needed to prove choice, protect records, and resolve disputes. If pseudonyms or tokens are used, enforce controlled lookup paths.

### 8.2. Storing notice versions

Consent records must link to the exact text displayed. Retaining only the latest live privacy notice fails to prove what individuals actually saw at the time of consent.

### 8.3. Audit trail

Changes in consent status, purpose, handler, effective date, and sync outcomes need immutable history. Never overwrite historical states in a way that erases proof of consent, refusal, or withdrawal. Access rights and retention of consent records must align with policies and applicable law.

## 9. Consent and sensitive data, children, and vulnerable persons

Certain data groups or subjects require extra safeguards. Do not assume standard consent workflows satisfy every mandate.

### 9.1. Sensitive data

Determine whether data falls under sensitive or special categories in applicable law. Check supplemental processing conditions, permitted purposes, access limits, encryption, retention, sharing, and impact assessment obligations. Even where explicit consent is usable, still verify voluntariness and specific mandates.

### 9.2. Children

Laws may impose age thresholds, age verification requirements, parental/guardian consent or authorization, and age-appropriate notices. Determine rules by service delivery location and subject residence while avoiding excessive data collection for verification.

### 9.3. Relationships with power imbalance

In employment, education, care, or essential services, individuals may find refusal difficult. Assess whether consent is genuinely free and alternatives exist. Otherwise, evaluate other statutory bases, transparency, and appropriate processing limits.

## 10. Lawful basis register and processing activity records

Organizations should maintain records stating which basis each processing activity uses and why. Details can integrate into records of processing activities, data inventories, or privacy registers.

| Field | Content |
|---|---|
| Processing activity ID | Activity identifier |
| Business process / system | Executing workflow and systems |
| Controller / joint controller | Role and accountable entity |
| Purpose | Specific purpose |
| Data subject categories | Subject groups |
| Personal data categories | Personal data groups |
| Sensitive data flag | Whether sensitive or special category data is involved |
| Lawful basis | Basis chosen under applicable law |
| Rationale | Justification and necessity/proportionality review if any |
| Consent details | Scope, wording, and evidence if consent-based |
| Recipients / processors | Recipients, processors, and vendors |
| Retention | Retention duration or criteria |
| Data subject rights | Applicable rights and fulfillment workflows |
| Security controls | Data protection safeguards |
| Cross-border transfer | Cross-border transfers and applied mechanisms if any |
| Owner / review date | Accountable owner and review date |

### 10.1. Every purpose needs a clear basis

If a system supports multiple purposes, maintain separate records or purpose mappings. Do not attach one blanket lawful basis to an entire system and assume it covers every feature.

### 10.2. Recording rationale and limits

Naming a basis alone may fall short. Record why the basis fits, conditions to satisfy, processing boundaries, and who reviewed it. For legitimate interests in recognizing jurisdictions, save balancing test outcomes. For contracts, link relevant contract terms and necessity logic. For legal obligations, cite specific statutory mandates.

### 10.3. Reviewing upon changes

Reassess when adding purposes, expanding data types, changing subject groups, feeding AI/analytics, onboarding vendors, shifting cross-border transfers, amending contracts, or facing new laws. Never assume initial bases remain valid after context shifts.

## 11. Relationships among controller, processor, and consent

The controller determines processing purposes and means as defined by applicable law. The processor processes on behalf of the controller per instructions and contractual/legal obligations. Some cases involve joint controllers jointly deciding certain processing elements.

### 11.1. Controller responsibilities

The controller typically sets purposes and lawful bases, delivers notices, designs required consent flows, answers individual rights, manages processors, and proves compliance. Delegating UI rendering or consent storage to a vendor does not shift overall controller accountability onto the vendor.

### 11.2. Processor responsibilities

The processor must follow valid instructions, support controller obligations, protect data, manage subprocessors, and report incidents or requests per contract and law. If a processor builds the consent platform, ensure capabilities and evidence satisfy specifications defined by the controller.

### 11.3. Sharing consent state

When data flows across multiple systems or vendors, specify who receives consent states, which purposes are permitted, and how withdrawals propagate. Never assume updating a CRM record automatically updates all email, analytics, marketing automation, or external recipient systems.

## 12. Examples of applying consent and lawful basis

These examples illustrate analysis methods. Final legal bases must be confirmed against specific laws, contracts, sectors, and contexts.

### 12.1. Order fulfillment

A customer orders goods and supplies name, delivery address, and phone number. The organization processes data to take orders, ship items, and support transactions. Under frameworks recognizing a contract basis, strictly necessary data may rely on contract performance. Do not bundle marketing promotions into mandatory checkout acceptance.

### 12.2. Optional marketing newsletters

A customer opts into a newsletter. If relying on consent, display clear purpose, leave boxes unchecked, record timestamp and notice version, provide easy withdrawal, and sync state to email platforms. Buying a product does not automatically imply consenting to all marketing outreach.

### 12.3. Retaining invoices

An organization retains invoices for accounting or tax rules when applicable law requires. Retention may rest on legal obligation rather than consent. If a customer withdraws marketing consent, transaction retention obligations must still be evaluated independently under law.

### 12.4. Security and fraud prevention

An organization analyzes signals to spot anomalous transactions. The basis may depend on applicable law, data categories, objective, necessity, individual rights, and reasonable expectations. If relying on legitimate interests where permitted, conduct a balancing assessment and apply mitigations; do not invoke "anti-fraud" as a blanket excuse for arbitrary analytics.

### 12.5. Employee data

An enterprise processes account, payroll, and assignment records to manage employment and meet statutory duties. Consent may be unsuitable for core employment operations due to power imbalance and lack of genuine choice. Identify appropriate bases under labor law, privacy law, and obligations; isolate optional purposes separately.

## 13. Managing consent in systems and data architecture

Across multi-system environments, consent must be managed as structured state with controlled propagation.

### 13.1. Consent ledger or preference service

A central source of truth can store:

- Data subject or protected reference identifier.
- Purpose ID and notice version.
- Current state: granted, denied, withdrawn, or appropriate status.
- Timestamp, channel, and recording action.
- Data scope and involved recipients.
- Change history and evidence.
- Originating source and sync status.

Consuming applications must query consent state before executing consent-based purposes. Never rely on a single global boolean flag per person.

### 13.2. Synchronizing to downstream systems

When consent changes, state must propagate to linked systems such as CRM, email platforms, analytics, data warehouses, and vendors. Implement message IDs, retries, error handling, acknowledgements, and reconciliation to prevent systems from processing after state shifts.

### 13.3. Handling caches, copies, and derived data

Withdrawing consent may require inspecting caches, analytics copies, audience lists, exports, and derived records. Define which data must be deleted, restricted, or halted per law and policy; do not assume updating the primary record suffices.

### 13.4. Protecting consent records

Consent records may hold personal data and choice histories. Apply access controls, encryption, audit trails, retention rules, and retrieval rules. System users should not be able to alter consent state without leaving an audit trail.

## 14. Managing purpose changes and data reuse

Before reusing data for a new purpose, assess compatibility and legal basis. Legally collecting data for Purpose A does not automatically permit Purpose B.

Change assessment workflows should evaluate:

1. Is the new purpose related to or compatible with the original purpose?
2. Does applicable law permit continued processing or demand a separate basis?
3. What data is truly necessary for the new purpose?
4. Have individuals been sufficiently informed?
5. Is fresh consent or a supplemental basis required?
6. Are sensitive data, children, or vulnerable groups involved?
7. Do recipients, processors, transfers, or retention durations change?
8. Does privacy risk rise enough to require an impact assessment?
9. Who approves and what evidence must be retained?

If the new basis differs from the original, record effective date and rationale. Never silently switch lawful bases inside systems without updating notices and records.

## 15. Privacy risks and related controls

Selecting consent and lawful bases creates governance risks when organizations misinterpret purposes, fail to retain evidence, or fail to honor choices.

| Risk scenario | Potential consequence | Control to consider |
|---|---|---|
| Using one consent across multiple purposes | Individuals misunderstand choices; basis may be invalid | Purpose mapping, granular choices, and consent wording checks |
| Lacking consent evidence | Inability to prove valid agreement | Consent ledger, versioning, and audit trails |
| Failing to propagate withdrawal downstream | Continued processing after withdrawal | Central preference service, propagation, retries, and reconciliation |
| Selecting contract basis for non-essential activity | Processing exceeds basis boundaries | Legal basis review and necessity checks |
| Failing to assess sensitive data | Violating supplemental conditions | Data classification and privacy impact assessment |
| Failing to update upon purpose changes | Repurposing data outside disclosed scope | Change management and purpose compatibility review |
| Vendors continuing data use post-withdrawal | Improper sharing or processing | DPA, processor instructions, downstream alerts, and assurance |
| Obtaining consent under power imbalance | Voluntariness challenged | Evaluating genuine choice and alternative bases |

Link privacy risks to the risk register, control register, and action register. If a gap lacks withdrawal mechanisms, log an action with owner, deadline, test criteria, and closure evidence.

## 16. Roles and responsibilities

| Role | Responsibilities |
|---|---|
| Controller / business owner | Define purposes, means, and hold accountability for lawful basis under applicable law |
| Privacy / Data Protection Officer (if any) | Advise, monitor compliance, review bases, rights, and impact assessments per mandate |
| Legal / compliance | Confirm applicable law, obligations, processing conditions, and statutory limits |
| Product / process owner | Embed choices, notices, and privacy mandates into workflows/services |
| IT / engineering | Implement consent management, access controls, propagation, logging, and data protection |
| Marketing / customer operations | Use data strictly per purpose, manage preferences, and enforce suppression upon withdrawal |
| Processor / vendor | Process per instructions, support rights execution, and update states per agreement |
| Risk / GRC | Link privacy risks, controls, actions, evidence, and governance reporting |
| Internal audit / assurance | Independently evaluate control design and effectiveness per assigned scope |

### 16.1. Illustrative RACI

| Activity | Controller / Business | Privacy | Legal | Product / IT | Processor | GRC |
|---|---|---|---|---|---|---|
| Define processing purposes | A/R | C | C | C | I | I |
| Select lawful basis | A | R/C | R/C | I | I | C |
| Draft consent wording and notice | A | R | C | R/C | C | I |
| Deploy consent ledger | A | C | I | R | R/C | C |
| Handle withdrawal | A | R/C | C | R | R per instructions | C |
| Review purpose changes | A | R | C | R/C | C | C |
| Retain evidence and audit trail | A | C | I | R | R per agreement | C |
| Assurance and risk reporting | C | C | C | C | I | A/R per mandate |

R is Responsible, A is Accountable, C is Consulted, and I is Informed. Actual assignments depend on org structure, applicable law, and contracts. Never allow processors to set purposes on behalf of controllers if their legal role forbids it.

## 17. Metrics for monitoring consent and lawful basis

Metrics should reflect governance quality and rights execution rather than merely counting collected consents.

| Metric | Meaning | Governance value |
|---|---|---|
| Processing activity basis coverage | Percentage of processing activities with recorded, approved lawful basis | Spots activities lacking clear grounds |
| Consent evidence completeness | Percentage of consent records holding purpose, timestamp, notice version, and action | Measures provability |
| Withdrawal completion time | Time from receiving withdrawal to completing propagation in scope | Tracks rights execution speed |
| Downstream propagation success | Percentage of systems/recipients confirming state updates | Detects incomplete synchronization |
| Purpose change review coverage | Percentage of purpose changes passing privacy/legal review | Controls data reuse |
| Expired/stale consent review | Number of consents needing review per internal rules | Spots outdated records |
| Privacy request overdue rate | Percentage of privacy requests past deadline | Monitors rights workflow efficiency |
| Processor instruction compliance | Percentage of processors confirming and executing related requests | Tracks third-party adherence |
| Lawful basis exception count | Activities with unclear grounds or active exceptions | Focuses remediation on governance gaps |

Each metric needs numerator, denominator, scope, data source, owner, cadence, and thresholds. Do not treat high consent opt-in rates as a default success KPI; the goal is valid bases, free choice, transparent notices, and accurate rights execution.

## 18. Common mistakes

- **Treating consent as the only basis:** demanding consent even for contract-necessary or legally mandated activities.
- **Bundling multiple purposes into one choice:** preventing individuals from understanding or choosing independently.
- **Pre-ticking consent boxes:** failing to capture affirmative action where law requires.
- **Forcing consent to use unrelated services:** undermining free choice.
- **Overstretching contract basis:** labeling any processing contract-necessary even when unneeded.
- **Citing vague legal obligations:** omitting exact statutory duties and data scopes.
- **Using legitimate interests without balancing:** ignoring rights, expectations, and individual impacts.
- **Assuming consent satisfies all sensitive data rules:** neglecting supplemental requirements.
- **Failing to store notice versions:** unable to prove what individuals were actually told.
- **Failing to sync withdrawals:** one system updates while others keep processing.
- **Deleting or keeping data mechanically:** overlooking retention mandates and independent grounds.
- **Switching bases retroactively:** applying a new basis to justify past processing.
- **Relying entirely on vendors:** failing to check scope, roles, and instruction adherence.
- **Not reviewing when purposes shift:** reusing data outside original boundaries.

## 19. Self-check on consent and lawful basis

When designing or reviewing a processing activity, ask:

- Is the processing purpose specific, lawful, and clearly described?
- Are data categories, subjects, sources, and recipients defined?
- Is the lawful basis selected per applicable law and aligned to the exact purpose?
- If contract-based, is the data genuinely necessary to perform the contract?
- If legal-obligation-based, are the exact mandate and scope documented?
- If legitimate-interest-based, have balancing assessments and objection rights been checked?
- If consent-based, is the choice freely given, specific, informed, and unambiguous?
- Is consent separated by purpose where required?
- Can individuals refuse and withdraw conveniently?
- Are evidence, timestamps, notice versions, and audit trails captured?
- Do sensitive data, children, or power imbalances trigger extra requirements?
- Does consent state sync across processors and downstream systems?
- Are bases and notices reassessed whenever purposes shift?
- Are the risk register, control register, and processing records updated?

## 20. Applied exercise

An online service platform collects name, email, phone number, and transaction history. Upon signup, users must check one box: "I agree to the terms and privacy policy." Afterward, the platform uses email to send order confirmations, product ads, analyze behavior, and share select data with a measurement partner. When a user requests to stop receiving ads, the marketing system updates, yet the data warehouse and a vendor keep retaining the audience list.

Perform the following:

1. Separate processing purposes and determine necessary data for each purpose.
2. Distinguish activities potentially necessary for contracts, legal obligations, and optional activities requiring consent or another basis.
3. Specify content needed in the privacy notice and design separate marketing choices.
4. Identify evidence required if the platform relies on consent for advertising.
5. Analyze risks of the bundled consent checkbox and UI fixes.
6. Design a withdrawal workflow updating marketing, the data warehouse, and the vendor.
7. Assign responsibilities across controller, processor, Privacy, Legal, IT, and GRC.
8. Propose metrics verifying lawful basis completeness and withdrawal completion times.
9. Identify issues to examine regarding retention, copies, and shared data post-withdrawal.

A strong solution separates purposes and bases, avoids assuming all processing requires consent, retains versioned evidence, and proves withdrawal propagation across connected systems. Clearly highlight points needing verification under applicable law.

Consent and lawful basis underpin transparent and accountable personal data processing. When bases are assigned per purpose, consent meets strict validity criteria with provable records, and withdrawals execute end-to-end across systems, organizations reduce out-of-scope processing risks and strengthen accountability. Privacy governance must embed into product design, workflows, contracts, data systems, and risk management from the outset, and be reviewed whenever context or applicable laws change.

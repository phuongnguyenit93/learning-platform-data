# Joint Controllership and Multi-Party Relationships

A learning platform may simultaneously serve learners, course-organizing entities, instructors, infrastructure vendors, analytics tools, and notification services. All parties may come into contact with personal data, yet **not every party with access holds the same role or responsibilities**. What must be established is who decides **why** data is processed, who decides critical processing means, who merely processes on behalf per instructions, and how parties must coordinate to protect data subject rights.

This lesson belongs to the **Data Subjects and Scope** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. It focuses on **joint controllership** and multi-party relationships using a *Privacy by Design* approach: purpose specification, collection minimization, transparent notices, sharing management, access control, retention, data deletion, data subject rights, and privacy impact assessment.

> **Core principle:** Determine roles by **specific processing activities and substantive decision-making authority**; never infer roles solely from contract titles, org charts, server ownership, or whether a party can view data. The same organization can hold different roles for different processing purposes.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish data subjects, data controllers, **joint controllers**, independent controllers, processors, and subprocessors.
2. Analyze when two or more parties **jointly determine the purposes and essential means** of a processing activity; recognize indicators insufficient to conclude joint controllership.
3. Map data flows and responsibilities across multiple parties, covering collection points, destinations, purposes, permissions, retention, and deletion.
4. Design coordination mechanisms for notices, processing bases, data subject requests, incidents, integrations, and purpose changes.
5. Write verifiable criteria so a responsibility agreement can be enforced in product, APIs, and operations.
6. Analyze realistic scenarios of a learning platform connecting multiple organizations, vendors, and analytics providers.

## 2. Starting from data subjects and processing activities

**A data subject** is the individual to whom personal data relates. On a learning platform, subjects can be learners, instructors, trial registrants, support contacts, or employees of organizations using the system.

One person can be the subject of multiple independent processing activities:

- **Course registration:** name, contact info, course selection.
- **Instruction delivery:** schedule, attendance, assignments, feedback.
- **Learning effectiveness analytics:** progress, duration, interaction events.
- **Payments:** necessary transaction info.
- **Marketing:** communication preferences, campaign engagement history.
- **Customer care:** support request contents and handling history.

Do not apply a single role label to all of those activities. For example, a course-organizing entity may decide how grades are used for certification, while the platform may independently decide what data is needed for service account security. These two purposes must be analyzed separately.

**The unit of analysis** should be a defined processing activity with sufficiently clear inputs, outputs, and purpose—such as “recording scores and issuing Course A certificates”—rather than a generic label like “all learner data”.

## 3. Common roles in multi-party relationships

| Role | Identifying question | Typical duties or limits |
|---|---|---|
| **Data subject** | Which individual does this data relate to? | Provided with information and appropriate rights under applicable law; not an operator or sole decider of all processing |
| **Controller** | Who determines the purposes and critical means of the processing activity? | Accountable for processing basis, transparency, purpose limitation, rights protection, and governance of controlled activities |
| **Joint controllers** | Do two or more parties **jointly decide** purposes and essential means of this activity? | Must clearly allocate responsibilities and organize coordination aligned with applicable regulations |
| **Independent / separate controllers** | Does each party independently decide purposes/means of activities it conducts? | Each party is independently accountable for its own processing; data sharing between them still requires basis and controls |
| **Processor** | Does this party process data **on behalf of and per instructions** of a controller? | Operates within agreement/instruction scope; applies safeguards, assists, and does not unilaterally use data for its own purposes |
| **Subprocessor** | Does a processor hire another entity to process on its behalf? | Needs authorization, binding terms, and oversight aligned with contracts and applicable law |
| **Data recipient** | To whom is data disclosed or transferred? | Describes a position in the data flow; **does not itself identify** whether the recipient is controller or processor |

Exact titles and specific obligations differ across legal systems. This lesson uses familiar terminology from the controller/processor model, especially in GDPR, to create a technical and governance analysis method. In real deployment, cross-check regulations, contracts, and processing activities in force locally rather than mechanically copying legal labels.

### 3.1. Who owns the data is not a sufficient question

Statements like “Company A's data” usually fail to tell who decides processing purposes. Similarly:

- The party paying for a service is not automatically the controller of all activities.
- The party hosting servers or administering the DB does not automatically decide purposes.
- A party permitted to use a tool is not automatically permitted to reuse data for other purposes.
- An agreement calling itself “processor” does not alter actual roles if the recipient independently sets its own purposes.

To determine roles, inspect **actual decision-making power, usage practices, and relationships between parties**.

## 4. What is joint controllership in substance?

Under GDPR's approach, **joint controllership** arises when **two or more parties jointly determine the purposes and means of processing personal data**. This does not necessarily mean making identical decisions on every detail; decisions can complement, interlock, or depend on one another in ways that together constitute the processing activity.

Key questions:

1. Is there a **common purpose** or tightly coupled decisions causing processing to occur?
2. Does each party participate in deciding **purposes** (what for) or **essential means** (which data categories, whose data, who receives it, retention, or key processing methods)?
3. Could one party run the same activity with those purposes/means on its own without the other party's decisions?
4. Does joint decision-making cover the **entire lifecycle** or only one stage such as collection and transfer?
5. Can actual roles be evidenced by plans, specs, decision boards, integration requirements, and operational behavior?

**Do not infer joint controllership merely because:**

- Two parties share commercial interests or collaborate together.
- Two parties sign one contract, display logos side by side, or co-host an event.
- One party processes data under a service contract for the other.
- Two parties have access to the same database.
- One party transfers data to another so the recipient uses it for an independent purpose.

Conversely, parties **not directly viewing all data**, lacking equal control, or not co-signing every technical action does not automatically rule out joint controllership.

### 4.1. Joint controllership may apply to only part of a data flow

For instance, two organizations co-decide to deploy a joint registration form: selecting mandatory fields, target recipients, and contact purpose. They may jointly control that **collection and transfer stage**. After each organization receives data and independently decides how to run its own course, each may act as an **independent controller** for subsequent activities.

Hence, define **where joint decisions start and end**. Avoid writing “A and B are joint controllers for all data” if only one specific workflow is shared.

### 4.2. Decisions on essential means differ from routine technical choices

A processor can typically pick technical implementation choices like hardware types, optimization settings, backup methods, or staffing within instruction bounds. Such execution choices do not automatically turn it into a joint controller.

However, if a party independently decides **what extra data to collect, to profile data for its own purposes, or whom to share with**, roles and activity lawfulness must be re-assessed. “Just a technical detail” cannot excuse expanding processing purposes.

## 5. Distinguishing via realistic scenarios

| Scenario | Potentially fitting role | Why? | What to verify |
|---|---|---|---|
| Enterprise sets up an LMS for internal courses; enterprise decides learners, content, retention; vendor merely stores/processes per instructions | Enterprise: controller; platform: processor for described activity | Platform does not decide progress-usage purposes for this activity | Processing terms, actual platform features, any self-decided platform activities for own purposes |
| Two schools co-design a joint program, agreeing on attendance and score collection to issue joint certificates | Potentially joint controllers for joint program/certification | Jointly decide purposes and essential means | What each school decides; joint scope and stages |
| Two firms pass candidate data to each other; each recruits independently by its own criteria | Typically two independent controllers for their own hiring decisions | Decisions on purposes/means after receipt are independent | Sharing basis, notices, and each party's purpose limits |
| Platform hires an email vendor to send schedule reminders per platform's list and templates | Email vendor may be processor | Sends per instructions; does not use addresses for own marketing | Whether vendor runs own analytics/purposes, which subprocessors participate |
| Email vendor hires infra to host queues for delivering notifications | Infra may be subprocessor for that portion | Executes one stage on the processor's behalf | Approval, contracts, storage locations, access rights |
| Platform integrates a payment service with its own anti-fraud / transaction-management duties | Payment service may be independent controller for some processing | Independently determines certain purposes per own duties or operations | Separating payment/reconciliation/anti-fraud activities, which data is shared |
| Two companies share an analytics platform and co-decide to collect user events to build shared segments | Potentially joint controllers for joint collection/analytics | Jointly decide both analytics purposes and means | Decision docs, party roles, data scope, transparency |

**Labels in the table are analytical hypotheses**, not legal conclusions drawn from a single sentence. A platform vendor may simultaneously act as processor for customer learning data and independent controller for account administration, security, or its own operational data, depending on how the system actually operates and applicable law.

## 6. How to identify roles per activity

A classification table should clearly separate **purposes**, **essential decisions**, and **data paths**.

```mermaid
flowchart TD
    A["Select a specific processing activity"] --> B["Who decides purposes and essential means?"]
    B --> C{"At least two parties deciding jointly?"}
    C -->|"Yes, for the same activity"| D["Assess joint controllership and scope boundaries"]
    C -->|"No"| E{"One party only processes per the other's instructions?"}
    E -->|"Yes"| F["Assess controller - processor - subprocessor"]
    E -->|"No"| G["Assess independent controllers / other roles"]
    D --> H["Allocate duties and design controls"]
    F --> H
    G --> H
    H --> I["Verify against reality, contracts, applicable law, and tests"]
```

Execution workflow:

1. **Scope the activity accurately:** e.g., “sending Course A result lists to two entities co-issuing certificates”.
2. **List the parties:** product team, customer organizations, affiliate partners, analytics vendors, hosting providers; note who the data subjects are.
3. **Record each party's purpose:** shared purpose or each party having its own? Are there activities outside service scope?
4. **Record decision authority:** who selects data categories, processed individuals, destinations, usage methods, and retention?
5. **Cross-check actual behavior:** where do events go, where do logs live, which party can unilaterally edit schemas or export data?
6. **Assign roles by stage:** collection, use, analytics, transfer, retention, deletion; avoid unconditional blanket labels.
7. **Confirm and store evidence:** allocation docs, notices, agreements, flow diagrams, permission matrices, and approvers.

Workshop table:

| Activity | Subjects | Purpose / data | Who decides purposes and essential means? | Recipients / processors | Preliminary role |
|---|---|---|---|---|---|
| Joint course enrollment | Learners | Create participation record; name, email, course | School A and Partner B co-decide workflow | Platform, email sender | A/B potentially joint controllers; platform processes per assigned duty if accurate in practice |
| Assignment management | Learners | Submit assignments, grading | School A decides content and grading policy | Software platform | A controls; platform may process |
| B's campaign dispatch | Registrants | Promote B's programs | B independently decides its campaign | B's hired marketing tool | B independent controller for campaign |
| Platform account security | Users | Prevent unauthorized logins; needed event data | Platform decides own operational mechanisms and purposes if any | Monitoring service | Must assess independent role for this activity |

**Critical timing:** update the table whenever adding purposes, data sources, API fields, new recipients, or shifting decision authority. An outdated role table cannot substantiate current classification.

## 7. Agreements and responsibility allocation among parties

When parties jointly control an activity, clarify **who performs which task, via which mechanism, and where data subjects can find information**. Under GDPR, Article 26 requires joint controllers to transparently determine their respective responsibilities, especially regarding subject rights and information duties; the essence of the arrangement must be made available to subjects as required, and subjects may exercise their rights against each controller regardless of internal allocation.

In other frameworks, agreement names, formats, and obligations may differ. Even so, a clear allocation matrix remains operationally valuable.

### 7.1. Contents to clarify

- Activities and data scope under the arrangement; **shared purposes and boundaries** of each stage.
- Roles and decision rights of each party, including independent processing outside shared scope.
- How appropriate processing bases are established; notice contents, display locations, and contact points.
- Mechanisms to exercise subject rights: intake, verification, forwarding, handling deadlines, and responses.
- Access permissions, data controls, audit trails, inspections, and retention durations.
- Third-party sharing scope; conditions for processors/subprocessors and data transfers.
- Coordination mechanisms for incidents, impact assessments, purpose changes, or termination.
- Internal accountability principles, dispute resolution, and final decision authority upon changes.

Agreements **do not replace** fulfilling statutory obligations and rights. Assigning “Party A receives all requests” does not allow Party B to ignore valid requests sent directly to B if law still lets users exercise rights against B.

### 7.2. Illustrative responsibility allocation matrix

Example for two partners **A and B** co-organizing a certification program, with platform **P** processing data per instructions within this scope:

| Item | Partner A | Partner B | Platform P | Verification checkpoint |
|---|---|---|---|---|
| Finalize purposes and data catalog for joint certification | Co-decides | Co-decides | Technical advisor | Meeting minutes and data catalog |
| Draft and publish joint notice | Leads Vietnamese version | Reviews/approves applicable copy | Displays at collection point | Notice version and UX tests |
| Receive subject requests | Coordination contact | Maintains intake channel and forwards requests | Technical support per instructions | Tickets, internal SLAs, and response checks |
| Verify identity / request scope | Handles per joint workflow | Cooperates on verification when involved | Never discloses unilaterally | Minimal verification logs |
| Authorize graders | Defines business rules | Approves B's groups | Enforces permissions in APIs | Permission matrix and access tests |
| Retention and deletion | Finalizes joint policy | Co-approves valid exceptions | Executes, reports errors, supplies evidence | Job reports and copy reconciliation |
| Data breach incident | Coordinates joint scope evaluation | Cooperates on impact and duties | Detects, contains, reports per agreement | Incident response records |
| Purpose / data event changes | Proposes and assesses | Co-approves within joint scope | Never implements beyond instructions | Change review decisions |

This matrix is an **operational example**, not a substitute for the parties' legal obligations. Allocation must adapt to actual controllers, contracts, and applicable jurisdictions. Even when a task has a “lead contact”, other parties must still cooperate per their duties.

### 7.3. Controller – processor and processor – subprocessor relationships

If a party processes solely on behalf of a controller, the data processing agreement typically needs to cover processing activities, data and subject categories, purposes, duration, instructions, security, permissions, subprocessors, rights assistance, incidents, audits, and end-of-service handling. In the GDPR model, Article 28 specifies concrete requirements for controller/processor relationships and subprocessor usage.

Do not treat a “non-disclosure agreement” (NDA) as sufficient to replace data processing governance mechanisms. Also do not automatically treat every subprocessor as a recipient free to use data for its own purposes.

## 8. Multi-party data flow map

When a flow spans multiple organizations, clearly depict **which data crosses which boundary**, purposes, decision-makers, and corresponding deletion/revocation mechanisms.

```mermaid
flowchart LR
    S["Subject: learner"] --> F["Joint registration form"]
    A["Partner A: joint controller"] -. "Co-decides purpose" .-> F
    B["Partner B: joint controller"] -. "Co-decides purpose" .-> F
    F --> API["Platform P: API per instructions"]
    API --> DB[("Shared enrollment store")]
    DB --> CA["Authorized A personnel"]
    DB --> CB["Authorized B personnel"]
    API --> E["Email service: processes under contract"]
    E --> SP["Mail delivery infra: subprocessor if any"]
    DB --> DEL["Retention, deletion, and reconciliation workflow"]
    E --> DEL
```

This is merely **one hypothetical configuration**. If P processes data independently for its own purpose, add a corresponding activity and role. Do not force multiple purposes into a single flow line.

Each transfer link should record at least:

| Attribute | Question |
|---|---|
| Source → destination | From which system/organization does the record travel to where? |
| Data fields | Name, email, learner ID, scores, device ID, or which data? |
| Purpose | Is transferring that field necessary for the defined activity? |
| Decision authority | Who approves transfer, who merely executes? |
| Access scope | Who may read, edit, export, or join with other sources? |
| Retention | How long does recipient retain; are copies in logs, queues, backups? |
| Subject requests | Upon valid request, which party locates and acts on records? |
| Evidence | API/event specs, contracts, minimal logs, permission tests, deletion reports |

Data transferred securely over TLS can still be misused if the recipient independently joins and reuses it outside the evaluated scope.

## 9. Transparency notices with multiple parties

A common source of user misunderstanding is seeing **a single form** while data is processed by multiple organizations.

Notices at collection points should help users understand, per applicable rules:

1. **Which organizations** participate in deciding/receiving data, with their respective roles and scopes.
2. **Purposes of the joint activity**; which purposes are separate if any.
3. **Required data types** and why each field group is needed.
4. **Recipients or recipient categories** and relevant transfers.
5. **Processing bases** and how users exercise choices or appropriate requests.
6. **Retention periods** or criteria determining retention in each scope.
7. **Contact and rights-exercising channels**, including how requests are routed between parties.
8. Additional info required by specific regulations, e.g., transfers, automated decisions, or complaints if applicable.

Example short UI description, to be adapted to reflect reality:

> “Your registration information is used by Partner A and Partner B to manage the joint certification program. Platform P supports hosting and operations within its assigned scope. You can view detailed info on data, retention periods, and contacts at [privacy information].”

**Do not reuse this sample verbatim** if P also uses data for self-decided purposes, if A/B are not genuinely joint controllers, or if other recipients must be named. A simple notice with wrong roles creates false expectations and slows request handling.

### 9.1. Data used for two different purposes

If A and B co-host a course yet B wants to add learner info into its own marketing campaign:

- The marketing purpose must be analyzed separately from the joint certification purpose.
- Processing basis, transparency, suitable choices, and subject rights must be examined.
- A learning collaboration agreement does not automatically permit expansion into marketing.
- Engineering must restrict export flows and viewing permissions accordingly.

Transparency notices must describe **actual purposes**, and cannot use vague phrases like “improve services” to cover every future use.

## 10. Data subject rights: single intake, multi-party coordination

Users should not have to decipher the entire system diagram just to know where to send requests for access, rectification, deletion, or other rights within their entitlement. Have **clear contacts** and routing workflows to the right accountable party.

However, rights and exceptions depend on data type, purpose, retention obligations, and applicable law. Never promise “delete everything immediately” if regulations permit or require keeping certain records.

```mermaid
flowchart TD
    R["Receive request from subject"] --> V["Verify identity and scope with minimal data"]
    V --> T["Identify relevant activities, controllers, and data stores"]
    T --> C{"Does request belong to shared or separate scope?"}
    C -->|"Shared"| J["Contact coordinates joint controllers and processors"]
    C -->|"Separate"| I["Route to controller accountable for that activity"]
    J --> E["Assess conditions, exceptions, and fulfill appropriately"]
    I --> E
    E --> Q["Reconcile across systems, copies, and recipients"]
    Q --> F["Respond to subject, log minimal evidence, and close request"]
```

### 10.1. Handling workflow needing concrete definition

| Step | Questions needing answers |
|---|---|
| Intake | Does the user submit to A, B, or P? Is forwarding secure? |
| Verification | What level of verification prevents disclosing data to unauthorized persons? |
| Classification | Does the request relate to joint activities, separate activities, or both? |
| Duty allocation | Who makes business decisions, who executes technically, who responds? |
| Deadlines | Which intake timestamp counts; what are statutory deadlines; what escalation alerts delay? |
| Execution | Which data stores and partners must be processed; how are exceptions managed? |
| Verification | How is it confirmed that correction/deletion/restriction actually occurred? |
| Response | How does the subject receive results, restriction reasons, and follow-up channels? |

**Key point:** Designating a primary contact is how internal work is organized. In the GDPR model, Article 26 mechanisms do not eliminate a subject's ability to exercise rights against each joint controller. Design intake and forwarding accordingly, rather than mechanically refusing with “please contact the other partner only”.

### 10.2. Example of a deletion request

A learner asks to delete their profile after the course. A receives the request. Handling may include:

1. Appropriate verification and identifying which records belong to the requester.
2. Looking up role agreements to map joint registration data, assignments, certificates, reminder emails, logs, and data each party uses separately.
3. A and B determine processing conditions, data carrying valid retention duties, relevant periods, and outcome to communicate.
4. P executes actions per instructions: marks restrictions, deletes/updates relevant stores, handles queues, and reconciles indexes, caches, and exports.
5. Relevant recipients or processors are notified/coordinated within obligation scope.
6. A compiles results and valid exceptions, sends the response, and stores minimal necessary evidence of fulfillment.

Do not unilaterally delete shared data without assessing impacts on all parties' rights and duties; nor use disagreement among parties to neglect a valid request.

## 11. Technical controls to bind purposes and recipients

Contracts and notices only help when data flows obey them. Implement:

- **Partitioning data by organization/tenant and purpose:** use partition keys, record-level permissions, and corresponding query policies; prevent one tenant reading another's data.
- **Minimal API/event contracts:** transmitted fields must sit on an allowlist for the right recipient and purpose.
- **Permissions by action and resource:** permission to read scores differs from exporting email lists or pushing to marketing platforms.
- **Controlled audit logs:** record who performed sharing, with which recipient, purpose, and timestamp; avoid logging raw personal data or secret keys.
- **Scoped expiry and deletion mechanisms:** separate joint data from each party's standalone processing data; handle copies and retention obligations.
- **Change approval workflows:** never automatically add fields to events or forward to a new recipient merely because a connection already exists.
- **Revoking / limiting access:** revoke tokens, restrict service scopes, and stop sharing flows when agreements expire or scope changes.

### 11.1. Example: disallowing field sharing outside approved scope

The TypeScript below illustrates a backend control. The system maintains an approved sharing policy list by **sender, recipient, purpose, and data fields**.

```ts
type Purpose = "joint_course_delivery" | "support" | "marketing";
type DataField = "studentId" | "courseId" | "email" | "progress";

type SharePolicy = {
  sourceOrgId: string;
  recipientOrgId: string;
  purpose: Purpose;
  allowedFields: readonly DataField[];
  active: boolean;
};

type ShareRequest = {
  sourceOrgId: string;
  recipientOrgId: string;
  purpose: Purpose;
  fields: DataField[];
};

type Actor = {
  orgId: string;
  permittedActions: ReadonlySet<string>;
};

function assertShareAuthorized(
  actor: Actor,
  request: ShareRequest,
  policies: SharePolicy[],
): void {
  if (
    actor.orgId !== request.sourceOrgId ||
    !actor.permittedActions.has("export_personal_data")
  ) {
    throw new Error("Forbidden");
  }

  const matchingPolicy = policies.find(
    (p) =>
      p.active &&
      p.sourceOrgId === request.sourceOrgId &&
      p.recipientOrgId === request.recipientOrgId &&
      p.purpose === request.purpose,
  );

  if (
    !matchingPolicy ||
    !request.fields.every((field) =>
      matchingPolicy.allowedFields.includes(field),
    )
  ) {
    throw new Error("Share not permitted by policy");
  }
}
```

This is an **illustrative control-condition example**, not a complete authorization system. Before querying and transmitting real data, an application also needs identity authentication; **record- and subject-level** permission checks; evaluation of legal basis, retention, transfer limits, and agreements; policy versioning; *race condition* prevention; transport channel controls; subject request handling; and appropriate audit event logging.

Specifically, the mere existence of `SharePolicy` **does not prove** sharing is legally permitted. Technical policies are outputs translated from valid decisions; they cannot manufacture a processing basis by themselves.

### 11.2. Testing multi-party flows

| Test scenario | Expected outcome |
|---|---|
| Staff A reads private results permitted only to Staff B | Backend denies, no leakage via API or logs |
| Email API for partner may receive only class ID and status | Contract test fails; `email` field does not go out |
| Altering `recipientOrgId` in request to point to another organization | Denied without appropriate authority and policy |
| Processor sends events to an unapproved subprocessor | Flow blocked or prevented from deployment; alert/review triggered |
| Subject requests access to shared data sitting across two stores | Coordinates both parties properly, merges response under control |
| Contract ended yet sharing token still active | Token invalidated; no access remains out of scope |
| Deletion job succeeds on primary store yet analytics copy still has data | Reconciliation failure reported, remaining item tracked, no false deletion confirmation |
| Partner adds `marketing` purpose to existing job | Blocked until reviewed and corresponding authorization mechanism is in place |

## 12. Data sharing, subprocessors, and transfers

### 12.1. Sharing between two independent controllers

Between two independent controllers, the sender must examine the **purpose and basis of sharing**, field limits, notice requirements, and applicable conditions. The recipient must also evaluate **purpose and basis for its own use**.

Do not assume the recipient's duties vanish simply because the sender had a consent form or privacy policy. Also avoid copying entire profiles when the recipient only needs a participation status confirmation code.

### 12.2. Subprocessors

A processor may use subprocessors for email delivery, hosting infrastructure, or monitoring. That usually requires:

- Vetting capability, safeguards, and needed processing scope.
- Approval/authorization mechanisms per contract and applicable rules.
- Clauses binding equivalent duties, security, duration, and subject-rights support.
- Subprocessor list, processing locations, and changes affecting risk.
- Incident response, service termination, and data return or deletion workflows.
- Audit evidence rather than relying solely on “vendor claims compliance”.

Subprocessors do not gain rights to use data for their own product development, ads, or profiling simply by being hired.

### 12.3. Data across borders and multiple jurisdictions

A flow may cross multiple countries, vendors, and legal regimes. Document processing locations, data senders and recipients, affected subjects, safeguards, purpose limits, and response workflows. Cross-border data transfer requirements may add distinct obligations depending on applicable jurisdictions.

**Do not equate** server physical location with all processing locations: remote support staff, logs in third-party services, or backups in other regions can also trigger flows needing assessment.

## 13. Retention, deletion, and ending collaboration

Parties often run into friction when ending a contract: who keeps certification data, who deletes analytics copies, and do records linger in email senders or backups?

Plan from the beginning:

1. **Classify datasets:** joint activity data, each party's standalone data, and data generated by processors within processing scope.
2. **Define retention rules:** by purpose, obligations, and applicable bases; avoid a “keep forever” setting across systems.
3. **Document copy locations:** primary store, LMS, analytics, logs, backups, exports, support tools, queues, and recipients.
4. **Specify termination actions:** halt collection/sharing, revoke access, return/delete/restrict processing per instructions and duties.
5. **Reconcile valid exceptions:** records with retention duties, open disputes, or other cases must be reviewed with strict boundaries.
6. **Track outcomes:** who runs jobs, who verifies, who handles failures, when to re-check.
7. **Protect evidence:** keep work outcomes at minimal scope, with suitable retention and access controls.

Example: A and B stop co-hosting a course. Platform P should not automatically dump all shared data into B's private account or delete everything immediately without valid decisions. Separate records belonging to the joint program, certification retention duties of each party, copies at P, and termination instructions.

**Lifecycle governance** is continuous; deleting a record from a UI does not mean all copies or uses by recipients have ceased.

## 14. Incident coordination and privacy impact assessments

### 14.1. An incident in one system can affect multiple parties

Suppose Platform P discovers an API exporting learner lists to the wrong organization. Response must cover both infosec and privacy obligations:

1. **Contain:** disable the faulty token, endpoint, or export flow; preserve appropriate evidence.
2. **Assess scope:** which data, whose data, which stages, which recipients, and which copies may be affected?
3. **Determine roles:** which controllers must P notify; must A/B coordinate assessment and notification under their obligations?
4. **Coordinate remediation:** instruct recipients to restrict use, delete/return when appropriate; fix permissions and data flows.
5. **Evaluate notification duties:** authorities, subjects, and relevant parties per regulations and impact severity; deadlines depend on applicable jurisdiction.
6. **Learn lessons:** add partition tests, API/event reviews, contract updates, and remediation plans.

Do not assume the party discovering the incident bears all responsibility alone; nor wait for every party to agree on every detail before halting an ongoing incident.

### 14.2. When is an impact assessment needed?

Multi-party collaboration easily raises risk as data moves, combines, and expands access. Consider a **Privacy Impact Assessment** (PIA) or equivalent workflow under applicable law, especially when:

- Two parties intend to merge user profiles from multiple sources for profiling or scoring.
- Activities include sensitive data, behavioral monitoring, precise location, or large subject counts.
- Adding new recipients, changing purposes, or deploying automated decisions with significant impact.
- Transferring data across multiple jurisdictions or complex subprocessor chains.
- Users struggle to tell who decides processing or how to exercise rights.

A PIA should document: activity, purpose, involved parties and roles, data flows and necessity, linkability/re-identification potential, risks to subjects, safeguards, residual risk, approver, and review timing. Do not turn a PIA into a checkbox signed only after the product already collected data.

## 15. End-to-end scenario: A–B joint certification program on Platform P

**Context:** School A and Enterprise B co-host a training course. They jointly decide certification goals, enrollment data, scoring formulas, and certificate criteria. Platform P supplies forms, learner store, and grading APIs per instructions. P hires service E to send schedule reminders. Later, B proposes using learner contact info to invite them to apply for jobs.

### 15.1. Separating activities

| Activity | Who decides? | Preliminary classification | Boundaries to protect |
|---|---|---|---|
| Joint enrollment and certification | A and B co-determine purposes and essential means | A/B potentially joint controllers | Collect only needed data; disclose joint roles |
| Hosting / scoring results per instructions | A/B decide, P executes | P may be processor within this scope | P does not reuse data outside instructions |
| Sending study notifications | A/B set need; P coordinates; E sends | E may be processor/subprocessor depending on real contract chain | Send minimal data; control vendor |
| Platform security analytics for own purpose | P decides independently if accurate in practice | Must evaluate P as independent controller for own activity | Isolate data and notices/scope if applicable |
| Inviting learners to apply at B | B independently decides recruiting purpose | B may be independent controller for this activity | Do not automatically use joint learning data for new purpose |

### 15.2. Design flaws likely to appear

- Enrollment form displays only A's logo, omitting B's actual role.
- P's API returns full learner profiles for every token of org B even when the token only needs completion rates.
- Service E receives exam scores even though it only needs email, subject line, and reminder time.
- Analytics system copies personal data by default to “analyze later”.
- B can export email lists for recruiting via an existing CSV export button without separate purpose controls.
- When a learner requests correction, A updates the primary store while B's certificate copy goes unreconciled.
- After contract termination, B's tokens and exported files remain accessible.

### 15.3. Verifiable implementation options

| Rule | Design | Evidence |
|---|---|---|
| Clearly define joint-control stage | A/B document purposes, joint decisions, and data scope | Activity map, decision minutes |
| Transparency at collection point | Form displays suitable notice and subject-rights contact | UX tests, content versions |
| Minimal collection | API allowlists fields needed for enrollment/certification | Schema, extra-field tests |
| Limit data to E | Email payload contains only send ID/address, template, and needed time | Contract tests, integration configs |
| Separate recruiting purpose | Separate flow at B, check processing basis and needed choices/notices | Purpose review records, export permission tests |
| Cross-system rights execution | Tickets route across A/B/P, checking copies and exceptions | Internal SLAs, reconciliation results |
| Safe partnership termination | Revoke tokens, handle data and copies per valid decisions | Job logs and post-revocation permission tests |

**Analytical question:** If B does not directly operate system P and cannot view P's logs, can B still be a joint controller for joint enrollment? Possibly, if B genuinely co-decides purposes and essential means. Conversely, B being able to view learner scores does not prove B is a joint controller of every activity P performs.

## 16. Common anti-patterns

| Anti-pattern | Problem | Remediation |
|---|---|---|
| “The contract calls P a processor, so all of P's activities are processing on behalf” | Misses purposes P decides independently if any | Classify by activity and inspect actual systems |
| “Working on a joint project automatically means joint controllers” | Co-project does not equal co-deciding purposes/means | Check essential decisions and joint scope |
| “A is the subject-rights contact, so B needs no intake” | May overlook rights to send requests to each party under applicable law | Design coordination mechanisms and direct request handling |
| “A recipient is just a partner so it can reuse data” | Sharing does not erase separate purpose and basis requirements | Limit purposes, contracts, check before sharing |
| “An NDA is enough” | NDAs do not adequately cover processing duties or subject rights | Appropriate processing/joint-control agreements, technical controls |
| “Processors can freely add subprocessors when needed” | Introduces ungoverned recipients and processing locations | Approve and bind supply chain |
| “Deleting in P means all data is deleted” | Data may persist in A, B, E, exports, and backups | Lifecycle map, reconciliation, and exception handling |
| “Hiding UI buttons equals access control” | APIs may be called directly or tokens misused out of scope | Enforce permissions in backend and data layers |
| “Joint control means all parties carry identical technical tasks” | Confuses legal roles with operational task division | Document execution contacts and each party's duties |
| “Consent once for the joint purpose covers all new purposes” | New purposes require separate evaluation | Review need, basis, notice, choices, and rights |

## 17. Checklist when designing multi-party integrations

Check off when verifiable documentation or evidence exists:

- [ ] Identified involved **data subject** groups and each specific processing activity.
- [ ] Listed parties deciding purposes/essential means, parties processing per instructions, and recipients.
- [ ] Checked scope of **joint controllership**, independent control activities, and processor/subprocessor chains.
- [ ] Created a data flow map across organizations, APIs, events, stores, logs, copies, and external parties.
- [ ] Built a table of data fields, purposes, processing bases, and necessity rationale at each flow.
- [ ] Notices and contact channels accurately reflect actual parties and responsibilities.
- [ ] Appropriate agreements or allocation mechanisms cover subject rights, incidents, changes, and partnership termination.
- [ ] Enforced backend access control by organization, resource, action, and purpose; included unauthorized-access test cases.
- [ ] No data exported to new recipients or subprocessors without appropriate assessment/approval.
- [ ] Defined retention limits and reconciliation of deletion/restriction across copies.
- [ ] Established flows to route, track, and respond to subject requests regardless of which accountable party receives them.
- [ ] Mechanisms exist to re-review roles and PIAs when adding purposes, fields, recipients, or new integrations.

### Self-check questions

1. Where does the difference between **joint controllership** and **two independent controllers** lie in terms of decisions, rather than merely both accessing data?
2. Why can one party be a processor for learning data yet an independent controller for a separate operational activity?
3. Two entities co-select the purpose and schema of a registration form, yet after receiving data each manages learners separately. Along which stages should roles be analyzed?
4. A deletion request arrives at Partner B while the agreement designates A as the contact point. What should B do?
5. When adding a subprocessor, which clauses, data, and oversight mechanisms must be checked?
6. Why do API field allowlists and `recipientOrgId` permission checks not automatically replace establishing a processing basis?
7. If the A–B partnership ends, what must be reconciled besides deleting the primary database?
8. Can roles be concluded solely from a phrase in a contract without examining actual activities? Why or why not?

### Applied exercise

An educational platform receives data from School A, lets Enterprise B participate in grading assignments, and hires Service C to send email notifications. Complete the following:

1. Pick **three distinct processing activities** (e.g., enrollment, joint grading, and separate recruiting) and list each activity's purpose/data.
2. Draw data flows across A, B, the platform, and C; label decision-makers, executors, recipients, and all copies.
3. Build a minimal responsibility matrix for notices, access control, subject requests, incidents, retention, and partnership termination.
4. Write **three pass/fail test criteria**, including one cross-organization access test, one shared-payload test, and one subject-request handling test.
5. Identify one new change (adding a field, recipient, or purpose) requiring the organization to re-evaluate roles and risks.

**Evaluation criteria:** Role classification must be substantiated by **substantive decision-making authority**; agreements, diagrams, source code, tests, and operational workflows must align consistently.

## 18. Key takeaways

Joint controllership arises when **two or more parties jointly decide the purposes and essential means** of a processing activity. Two organizations accessing the same data are not necessarily joint controllers; one organization can also hold different roles across different activities. Classify **by purpose and stage**, then turn conclusions into clear duties for notices, subject rights, sharing limits, permissions, retention, deletion, impact assessments, and incident response.

In every multi-party data flow, always ask: **“Who genuinely decides this processing, who may do what for which purpose, and who can prove privacy requirements were fulfilled end to end?”**

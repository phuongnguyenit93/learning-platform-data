# Third-Party Data Appearing in Inputs

A user opens a support request and attaches a screenshot of an error. In the image are a colleague's name, email, and chat messages. The requester only wants the bug fixed, yet the system receives personal data of **another person**. Similar situations happen when an employee refers a candidate, a customer enters a recipient's phone number, a learner uploads a group assignment, or a user pastes meeting minutes into an AI tool.

In the **Data Subjects and Scope** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, this lesson explains how to identify and protect personal data belonging to people who did not directly supply the input. This is foundational for designing privacy protection across the entire data lifecycle: purpose specification, collection minimization, transparency, exercising data subject rights, managing sharing, retention, data deletion, and impact assessment.

## 1. Learning objectives

After this lesson, you can:

1. Identify **third-party** data appearing directly or indirectly across different input types.
2. Distinguish the roles of **input submitter**, **mentioned data subject**, and **receiving/processing organization**.
3. Understand why a submitter having permission to use a service does not automatically allow the organization to use others' data for every purpose.
4. Assess necessity, processing basis, transparency obligations, access rights, sharing, and retention for third-party data.
5. Design *Privacy by Design* controls for forms, attachments, images, logs, search indexes, and AI processing systems.
6. Handle situations where others' data arrives unexpectedly and process privacy requests from someone without an account.

## 2. Inputs are not only about the person typing

### 2.1. Three roles easily confused

In a single data submission, distinguish:

| Role | Example in a support request | What to watch out for |
|---|---|---|
| **Input submitter** | Employee A sends an error screenshot. | A is the operator, who may not be the person to whom all data in the image relates. |
| **Other person whose data appears** | Colleague B has their email and chat content in the image. | B can still be a data subject, even without ever submitting a request or creating an account on the support system. |
| **Receiving organization and processors** | Support department, ticketing platform, tool vendors. | Parties must clarify roles, purposes, usage scope, and safeguards for the data they actually process. |

One person can hold multiple roles at different times. A delivery recipient may be both a data subject in an order placed by someone else and a direct customer of the service in another transaction. **Roles are determined by specific processing activity**, not merely by “has an account” or “has no account”.

### 2.2. What does “input” include?

Input is any data entering a workflow or system, including information users did not intentionally supply. It can arrive via forms, APIs, data syncs, bulk imports, attachments, or free-form text.

| Input channel | Others' data that may appear | How it enters the system |
|---|---|---|
| Delivery form | Recipient's name, address, phone number | Customer buys a gift for someone else. |
| Support ticket | Colleague's email, name, employee ID, or chat content | Screenshots, pasted chat snippets. |
| Email and meeting calendars | Recipient lists, attendees, content mentioning others | Forwarding emails or syncing calendars. |
| Job applications | Info of candidates, referrers, references | Employees submitting CVs or referral profiles. |
| Group assignments | Member names, feedback, evaluation scores | One learner submits work representing the whole group. |
| Photos, video, audio | Faces, voices, locations, speech of bystanders | Video or audio recordings with multiple people. |
| Medical or dependent records | Info about relatives, emergency contacts | Forms filled out by patients or caregivers. |
| Spreadsheets and bulk imports | Info of many customers, employees, partners | CRM syncs, attendance sheets, contact lists. |
| APIs, logs, event data | User IDs, IP addresses, references to other accounts | System integrations or sending error payloads. |
| AI tool prompts/inputs | Others' names, communications, performance reviews, images | Users pasting documents, questions, or uploading files. |

A submitter entering data into a field named “Issue description” does not strip data of its personal nature. A free-form text string can contain multiple people, multiple data types, and multiple processing purposes.

### 2.3. Others' data can be present indirectly

It is not only names and phone numbers that affect third parties. An account ID in system logs, a colleague's travel schedule, comments about an employee, or inferred data like “person X is at risk of resigning” can also be personal data if linkable to a specific person.

Sometimes information relates to **multiple people at once**: a call recording containing both parties' voices; a chat thread containing messages A sent to B; a family relationship disclosing info of both declarant and relative. Never label an entire record “only submitter's data” without reviewing involved parties.

## 3. Why is this a privacy issue?

### 3.1. The submitter may not represent the mentioned person

A user may have a reasonable reason to supply others' data, such as delivery recipient info or evidence for an incident report. However, separate these questions:

1. Was the submitter permitted to provide the info in this situation?
2. Does the organization have an appropriate purpose and basis to **receive** that info?
3. Is the organization permitted to **further use, analyze, share, or retain it longer** for other purposes?
4. How must people whose data appears be notified or given mechanisms to exercise rights?

Do not infer that a user clicking “Submit”, accepting terms of service, or checking “I have permission to upload this file” constitutes **consent from everyone whose data appears** in the file. Responsibilities and processing bases must be determined by law and actual operations. Consent is not the sole basis in every legal system, and not every processing activity can or should rely on consent.

### 3.2. Third parties may not know their data was transferred

Unlike someone directly registering an account, people whose data appears in inputs usually never saw the service's forms, notices, or policies. They may not know:

- Who is storing or using information relating to them.
- Which vendors or countries the information was transferred to.
- How long data is kept and whether it is reused for training, analytics, or decision-making.
- Where to contact to inquire, request correction, or exercise other rights where applicable law permits.

Indirect receipt can trigger separate transparency obligations, including timing and methods of providing information or exceptions under applicable rules. Thus, notices shown to the submitter cannot serve as an automatic answer for every case involving third parties.

### 3.3. Impacts can happen beyond even the submitter's expectation

A photo containing a patient's name uploaded to report a UI bug can end up search-indexed, fed into an analytics store, or preserved in backups. If the photo is later used as an internal training example, the data has drifted far from the original “fix bug” purpose.

Risk rises when data:

- Has high privacy sensitivity, such as health, biometrics, financials, or children's info.
- Can affect the mentioned person's career, education, reputation, or entitlements.
- Is large-scale or combinable across multiple sources.
- Is broadly shared, made public, or passed to auxiliary vendors.
- Is used to infer, score, or support decisions about an individual.

Legal classification of “sensitive” is not identical everywhere. When encountering cases with significant impact, assess risk based on actual content and applicable obligations, not solely on a technical label.

## 4. Identifying data scope and involved subjects

### 4.1. Identifying who appears in the data

For free-form content or attachments, a single record may simultaneously relate to:

- The uploader or document creator.
- People mentioned by name, photo, voice, address, or identifier.
- People described through relationships, behavior, or evaluations.
- People whose data appears in *metadata*, such as file author, last editor, or attendee lists.

For example, an incident report PDF might redact names in the body yet retain the author's email in file properties. Therefore, personal data reviews must account for **visible content, hidden data, file properties, and system-generated data**.

### 4.2. Separating necessary input from accompanying info

A support request like “Login error occurs when opening page X” might only need an error code, app version, and reproduction steps. Private chats or contact lists caught in a screenshot are usually unnecessary.

Data can be categorized into three groups:

| Group | Example | Handling direction |
|---|---|---|
| **Necessary for the defined purpose** | Error code and screen showing the error. | Receive within needed scope, protect, and retain under appropriate rules. |
| **Relevant but reducible in detail** | Employee full name on error screen when only a mock/account ID is needed. | Mask or substitute identifier if the issue can still be resolved. |
| **Unrelated or beyond purpose** | Colleague's personal phone number sitting beside the error screenshot. | Avoid collecting upfront; if already received, handle via appropriate minimization, editing, or deletion workflow. |

This classification scopes processing; it does not itself answer all questions about legal basis, retention periods, or data subject rights.

### 4.3. When is re-evaluation required?

Re-evaluate when inputs are reused for a new purpose, moved to another store, shared with additional recipients, fed into AI tools, joined with other data, or opened to a broader group of viewers. Data previously low-risk can become easily identifiable or high-impact once linked.

## 5. Seven questions before collecting or using others' data

| Question | Verification purpose | Decision example |
|---|---|---|
| **1. Whose data appears?** | Identify exact subjects, including non-users of the system. | Distinguish requester from colleague appearing in screenshot. |
| **2. Why is this data needed?** | Establish specific and reasonable purpose. | Only error code and session state are needed to fix the bug. |
| **3. Can data be reduced?** | Limit unnecessary collection. | Guide users to crop screenshots or mask emails before sending. |
| **4. What are the processing basis and transparency duties?** | Clarify legal conditions and expectations of mentioned people. | Review basis for receiving recipient info and appropriate notice methods. |
| **5. Who gets access or onward receipt?** | Control internal users, vendors, and transfer destinations. | Only assigned support staff may view attachments. |
| **6. How long is it kept and how deleted?** | Avoid indefinite retention and control copies. | Apply support-record retention schedule and attachment handling workflow. |
| **7. What can involved people request?** | Prepare to fulfill rights per applicable rules. | Provide intake channel for people without accounts. |

If an important question remains unanswered, the product team should clarify scope and contact privacy leads before expanding processing.

## 6. Control workflow from input to deletion

~~~mermaid
flowchart TD
    A["User submits form, image, file, or AI prompt"] --> B["Show guidance to minimize third-party data"]
    B --> C["Controlled intake"]
    C --> D{"Contains others' personal data?"}
    D -- "Yes or unclear" --> E["Assess necessity, purpose, and processing basis"]
    D -- "No" --> F["Process per appropriate data classification"]
    E --> G{"Data needed for purpose?"}
    G -- "No" --> H["Minimize, redact, or delete per workflow"]
    G -- "Yes" --> I["Authorize, protect, notify, and manage sharing"]
    I --> J["Resolve valid requests; check retention limits"]
    H --> K["Log decision and check related copies"]
    J --> K
    F --> K
~~~

The diagram depicts a governance workflow. In real implementation, some checks run concurrently, and notice duties or request deadlines must obey specific regulations.

### 6.1. Before the user submits

The most effective measures often sit in UI design:

- Clearly explain why info is needed and show examples of suitable input.
- For free-text description fields, remind users to avoid entering unnecessary personal info of others.
- For images/attachments, provide preview, cropping, or redaction tools for unrelated areas.
- Provide dedicated fields when recipient or contact data is truly needed, avoiding dumping everything into notes.
- Never sync entire address books, calendars, or inboxes by default if the feature only needs one selected item.

These prompts reduce risk yet cannot shift all responsibility onto the submitter. The organization must still govern the data actually received.

### 6.2. Upon intake

The system must assess data scope and restrict access as early as workflow capabilities allow. Data inside files may need protection even before content is analyzed. Consider:

- Checking file types and restricting download permissions.
- Scoping permissions per case, avoiding putting all files where many people can view them.
- Detecting identifying data patterns where appropriate and setting up a review step.
- Protecting copies, temp files, search indexes, and report exports.
- Logging processing actions at necessary detail without creating extra logs containing raw private content.

Automated detection tools can **miss, misclassify, or misread context**. Never treat pattern-scan results as the sole basis to conclude a file holds no third-party data.

### 6.3. When using data

Use data strictly within evaluated purposes and bases. A support ticket may need review by engineers to fix a bug, yet that does not justify publishing it as documentation or pasting it verbatim into an external analytics service.

When internal sharing is needed, generate a version stripped of unrelated info. When transferring to vendors, specify which fields they receive, for what purpose, under which role, how protected, and whether proprietary-purpose use is permitted.

### 6.4. During retention and end of processing

Inputs can appear in primary databases, file stores, logs, backups, training/test datasets, search indexes, and partner exports. Map those places to enforce retention limits and suitable deletion or anonymization workflows.

If an unneeded field was stored unexpectedly, deletion must weigh statutory retention duties, copies, and downstream systems. Never promise “deleting in the UI deletes everywhere immediately” when architecture does not support it.

## 7. Common scenarios

### Scenario A: Screenshot containing a colleague's chat

**Context:** Support receives an error screenshot showing the app alert alongside a chat window. The chat window displays a colleague's name and phone number.

**Analysis:** Engineering needs the error alert, not the colleague's phone number or chat content. The colleague in the image has personal data present despite not being the support requester.

**Handling:** Guide submitters to crop images or blur chat areas. If already in the system, narrow viewer permissions, consider replacing with a redacted version, and handle the original per appropriate policy. Check whether the file entered exports, search indexes, or other support tools.

### Scenario B: User enters delivery recipient info

**Context:** A customer buys a gift for a friend and enters the recipient's full name, phone number, and address.

**Analysis:** These fields may be necessary for delivery. The recipient is a separate data subject; the organization's processing activity must be clearly defined, including delivery purpose and information recipients.

**Handling:** Request only info needed for delivery, provide suitable notices, limit access and permitted shipping carriers, set retention limits, and offer a support channel for recipients. Do not add recipients to marketing lists merely because the buyer completed an order.

### Scenario C: Employee forwards a candidate's CV

**Context:** An employee refers an acquaintance by uploading a CV to the recruiting system. The CV includes contact details of both the candidate and references.

**Analysis:** The candidate may not have interacted with the company yet; references may be even less aware they were named. Evaluating the candidate and contacting references do not necessarily share identical purposes.

**Handling:** Design referral flows with clear instructions for submitters; assess processing bases and notice duties for candidates and references; restrict file access and control when contacting references is actually necessary. Never automatically use data to build marketing profiles or share with unrelated departments.

### Scenario D: Group assignment with comments about members

**Context:** A learner submits a spreadsheet listing member names and a “contribution score” column. Instructors or managers view the file.

**Analysis:** This may constitute data about each member, including subjective evaluations. One submitter does not automatically represent the expectations or rights of the remaining members.

**Handling:** Clarify collection purpose and viewers, limit granularity, provide feedback/correction mechanisms when comments are inaccurate, and enforce report access controls. Avoid placing individual evaluation scores on public boards without appropriate basis and need.

### Scenario E: Pasting meeting minutes into an AI tool

**Context:** A user wants AI to summarize a meeting and pastes minutes containing names, emails, statements, and critiques of colleagues.

**Analysis:** Others' data has become input to an additional processing system. Clarify which scope the tool is approved for, whether the vendor can access or use data for its own purposes, which info is truly needed for the summary, and who will receive outputs.

**Handling:** Prefer tools approved by the organization for that data classification; strip or replace unneeded identifiers; limit sensitive content; review processing, retention, and sharing conditions; never unilaterally upload documents holding others' info to an unapproved public service at work.

The following prompt reduces data compared to pasting raw minutes verbatim:

~~~text
Summarize the decisions and next action items from these notes,
which have removed full names, emails, phone numbers, and personal critiques.
Return only action items, owners by role code, and due dates.
~~~

Replacing names with role codes **reduces exposure**, yet the summary may still relate to individuals if roles or context suffice to link them. This is not an anonymization guarantee.

## 8. Rights of people who do not directly use the service

People whose data appears in inputs may still hold rights under applicable law, even if they were not the submitter, have no account, or never saw the service UI. Depending on the case, rights may include information, access, rectification, deletion or restriction of processing, objecting to certain purposes, and other statutory rights.

To fulfill rights responsibly, organizations should maintain a workflow:

1. **Receive requests:** let involved people locate a contact channel; do not force them to create a new account when unnecessary.
2. **Proportionate verification:** verify the requester proportionately to risk; do not demand excessive ID documents.
3. **Locate relevant data:** search records, attachments, and accessible systems; account for copies and recipients.
4. **Weigh rights and exceptions:** evaluate the request under law, others' rights and interests, retention duties, and practical limits.
5. **Execute and respond:** fulfill within applicable deadlines, explain handled scope, and retain minimal audit trail for accountability.

One challenge is **a single file holding multiple people's data**. When fulfilling B's access request, do not by default hand over entire conversation threads containing A's or C's private data. Evaluate all parties' rights and appropriate redaction measures.

Another challenge is that requesters may not know the record ID or who uploaded their data. Organizations should design searchability sufficient to fulfill valid requests without turning lookup tools into a leak vector for unauthorized people.

## 9. Privacy by Design for systems receiving inputs

### 9.1. At the UI layer

- **Constrain input fields:** request only data needed for the task; use structured choices instead of free-form text where reasonable.
- **Timely prompts:** when users upload images/files, guide them to check for others' info and mask unrelated sections.
- **Data preview:** let users confirm content before submitting and remove unnecessary parts.
- **Separate purposes:** if wanting to use data for analytics, training, or new purposes, design a separate review workflow.
- **Understandable info:** explain recipients, purposes, and contact channels in plain language.

### 9.2. At the service and storage layer

- **Duty-based permissions:** restrict viewing, downloading, and exporting files; avoid public links or overly broad default permissions.
- **Minimize duplication:** consider storing only references or needed results instead of cloning whole files across multiple stores.
- **Secure file handling:** scan/validate files, encrypt appropriately, and manage temp files, previews, search data, and logs.
- **Manage recipients:** clarify who runs infrastructure, who analyzes data, who sets purposes, and data transfer conditions.
- **Time-bound retention:** enforce expiry, deletion, or anonymization; plan for backups and statutory retention holds.
- **Monitor changes:** re-evaluate when integrating new tools or generating inferred data from initial inputs.

### 9.3. In operational processes

- Define when staff must redact data before escalating support cases.
- Create channels for data-exposure incidents and requests from people outside the system.
- Train staff that “customer-submitted” documents can still contain multiple people's data.
- Place privacy gates before using file stores as test data, demos, or AI model inputs.
- Document responsibilities across product, security, operations, legal, and receiving units.

Automated detection scales controls yet does not replace contextual judgment; systems still need ways to handle false positives and missed items.

## 10. If unexpected data was received, what should be done?

Typical case: a user submits a file to report a bug, containing personal profiles of 30 unrelated people. The handling team must not keep circulating the file widely just to ask whether to keep it.

### Recommended workflow

**Step 1 — Halt unnecessary spread.** Restrict access permissions and avoid creating extra copies while processing scope is unclear.

**Step 2 — Identify contents and impact.** Assess data types, number of involved people, original purpose, identifiability, and everywhere the file has traveled. If signs of exposure or unauthorized access appear, trigger the corresponding incident response workflow.

**Step 3 — Check necessity and basis.** Separate information needed for the initial request from unrelated parts; engage privacy contacts when needed.

**Step 4 — Minimize appropriately.** Consider requesting a redacted copy, editing/removing unneeded portions, deleting items lacking valid purpose, or restricting processing per rules. If evidence or logs must be kept to comply with obligations, isolate scope and protect appropriately.

**Step 5 — Check related systems.** Determine whether the file reached third parties, search indexes, reports, or backups; coordinate corresponding actions.

**Step 6 — Prevent recurrence.** Adjust UI, guidance, access controls, or workflows to lower the risk of receiving excess data next time.

**Do not unilaterally delete irreversibly** a record currently under legal preservation or investigation workflows; decisions to retain, restrict, or delete must have grounded reasons and an accountable owner.

## 11. Scenario exercise: learning assistant receiving a group survey file

**Prompt:** A learning platform lets teachers upload survey spreadsheets so an AI assistant builds a satisfaction report. A teacher uploads this table:

~~~csv
respondent_code,team,comment,contact_email
S-101,Team A,"Helpful lesson",member101@example.invalid
S-102,Team A,"Colleague P often misses class because they are undergoing treatment",member102@example.invalid
S-103,Team B,"Want more hands-on examples",member103@example.invalid
~~~

Emails and character names are fictional sample data. The stated purpose of the feature is **summarizing feedback themes to improve the course**.

### Layer-by-layer analysis

| Layer | Observation | Decisions to examine |
|---|---|---|
| Submitter | Teacher uploads spreadsheet and requests summary. | Determine operational authority, feature scope, and upload guidance. |
| Respondents | Rows contain response codes and emails. | Assess whether emails are needed to summarize themes; check linkability of codes to people. |
| Mentioned person | Row S-102 mentions colleague P. | Identify P as someone whose data appears outside the respondent role; info may be highly sensitive. |
| AI provider | May receive file or excerpts for processing. | Determine approved tools, transmitted data, purpose, retention, and usage terms. |
| Output report | Might accidentally repeat verbatim info about P. | Reduce granularity and avoid outputting personal info beyond theme summarization. |

### Better input design

For theme analysis, design the workflow to strip emails when unneeded, screen comments mentioning others, and pass only content serving course quality evaluation. Example input after assessment and minimization:

~~~json
{
  "purpose": "Summarize course feedback themes",
  "comments": [
    "Helpful lesson",
    "Learners wish for flexible study options",
    "Want more hands-on examples"
  ],
  "output": "Summarize themes at group level only; do not list individuals"
}
~~~

This is an **illustrative example of edited data**. Never silently alter respondent feedback and present it as verbatim quotes; if generating summarized or transformed data, clearly distinguish it from the original and maintain appropriate processing records. Before using either original files or transformed versions, processing basis and residual risk must still be assessed.

### Discussion questions

1. How many data subject groups exist in the initial table?
2. Are respondent emails necessary for summarizing themes?
3. What issues does the line mentioning P raise when using an AI tool?
4. If the teacher wants to send the raw spreadsheet to many other teachers, what must be checked?
5. How should the original file, minimized version, and output report be retained?

**Guidance:** At least respondents and the mentioned person; also examine the teacher's role and recipients. Analyze necessity, identifiability, highly private info, processing purpose, access permissions, sharing conditions, and suitable retention limits.

## 12. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| “The user uploaded it, so they bear all responsibility.” | The receiving organization must still define purposes, roles, bases, and safeguards within its processing scope. |
| “Someone without an account is not a data subject.” | Mentioned individuals can still be data subjects if info relates to them. |
| “Notifying only the input submitter suffices.” | Transparency duties toward mentioned people may arise, depending on applicable rules and exceptions. |
| “Masking names guarantees anonymity.” | Codes, context, rare attributes, or auxiliary data may still enable identification. |
| “Files are only for support, so they don't affect privacy.” | Support content may hold unrelated data, sensitive data, or get replicated across systems. |
| “AI just summarizes, so sending the raw file is fine.” | Check which data is needed, tool terms, recipients, retention, and output contents. |
| “Others' data appears only when full names are typed.” | Photos, voices, identifiers, critiques, and inferences can also relate to others. |
| “Deleting a file in the UI deletes it everywhere.” | Check copies, indexes, logs, partners, and each system's deletion mechanisms. |

## 13. Self-check understanding

**Q1.** A customer sends a screenshot showing a colleague's email address. Is the colleague considered a data subject in this activity?

**Guidance:** Potentially yes. A mentioned person need not directly use the service to be a data subject.

**Q2.** A user confirms “I agree to the terms”. Can the organization treat this as valid consent from everyone whose info is in the file?

**Guidance:** Cannot assume so by default. Evaluate the submitter's role, processing basis, and actual conditions under applicable rules.

**Q3.** To investigate an error code, does support need to forward the entire private chat inside the screenshot to developers?

**Guidance:** Typically no, if the chat is unnecessary to fix the bug. Minimize info and limit recipients.

**Q4.** An AI assistant receives meeting minutes containing evaluations of colleagues. What points must be checked before using it?

**Guidance:** Purpose, necessity, others' data, tool and vendor terms, sharing limits, retention, content sensitivity, subject rights, and output impact.

**Q5.** Someone without an account contacts the organization asking whether it holds their info in files uploaded by others. What should the organization do?

**Guidance:** Receive the request via a suitable channel, verify proportionately, locate data within feasible scope, apply statutory rights and exceptions, protect others' info, and respond within an appropriate timeframe.

## 14. Conclusion

**One person's input can contain many people's data.** The submitter is not always the sole subject, and people not directly using the service can still be affected by the organization's collection, storage, analytics, sharing, and deletion decisions.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, the consistent approach is: accurately identify **whose data appears**, collect only what is needed for an **evaluated purpose**, ensure **appropriate basis and transparency**, restrict **access and recipients**, support **data subject rights**, manage **retention and deletion**, and assess impact when risk rises.

Right when designing forms, file uploads, or AI flows, ask: **“Besides the submitter, who else might appear in this input, and how do we protect them?”**

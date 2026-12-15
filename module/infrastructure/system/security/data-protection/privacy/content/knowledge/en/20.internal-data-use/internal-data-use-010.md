# Data Handling in Support Operations

> **Chapter:** Internal Data Use  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle: purpose specification, collection minimization, transparency, data subject rights, sharing controls, retention, deletion, and impact assessment. This lesson focuses on how **support, operations, and engineering staff receive, view, use, share, and conclude processing of personal data when resolving a specific support request**.

## Learning Objectives

After this lesson, learners can:

1. Identify the purpose, scope, and **truly necessary** data to resolve a support ticket, rather than defaulting to viewing the full profile.
2. Distinguish **authenticating the person contacting support**, **verifying representative authority**, **staff authorization**, and **determining data disclosure scope**.
3. Apply **need-to-know, least privilege, purpose limitation, and privacy by design** across email, chat, phone, screenshots, screen-sharing calls, and ticketing tools.
4. Recognize risks from **log records, file attachments, copy/paste content, cross-tenant access, impersonation, screen recording, exports, and AI support tools**.
5. Design a flow of **intake → classification → verification → in-scope resolution → escalation → response → retention/deletion** with minimal accountability evidence.
6. Route accurately when a support inquiry is simultaneously a **rights request, privacy complaint, security issue, or data incident indicator**.
7. Build test cases, monitoring metrics, checklists, and remediation workflows to evaluate **support data usage** on real systems.

## 1. Opening Scenario: “Please Send Me a Screenshot of Your Account”

A learner sends a chat message:

> “I can't see my final course quiz results. Can you help?”

The support agent plans to:

1. Ask for a **full-screen screenshot** that may show emails, phone numbers, other people's courses, and app notifications.
2. Open the admin console using **super-admin** permissions to browse all account details.
3. Screenshot the raw database table and drop it into an internal group chat to ask engineering.
4. Copy the question and logs into a public AI tool for an explanation.
5. Ask the learner to provide their password or OTP code to “verify quickly.”
6. Keep the screenshots and logs indefinitely in the ticket “in case it happens again.”

Even though the goal of **helping the learner** is reasonable, each step above can **expand data, recipients, and retention** beyond necessity—and even create account-takeover risks.

An alternative handling approach:

- Confirm the ticket belongs to the right account and concerns a **grade sync issue**.
- Verify the requester through an approved workflow, never asking for passwords/OTPs.
- Use the **ticket ID, quiz ID, and sync status** before viewing detailed data.
- Open only fields needed for the task, constrained by role and tenant permissions.
- If a screenshot is needed, instruct the user to **crop to the error area and obscure unrelated details**.
- Escalate through a properly authorized tool instead of pasting full profiles into chat.
- Record outcomes, minimal evidence for accountability, and conclude the support data lifecycle per policy.

**Core point:** “Helping a customer” is not a blanket excuse allowing staff to collect, view, or share everything about them.

## 2. What Is Support Data and Why Does It Carry Special Risks?

**Data processed in support operations** includes both existing product-system data and new data created when users ask for help.

### 2.1. Common Data Sources

| Source | Examples | Privacy risks |
| --- | --- | --- |
| **Product profiles** | Name, email, classes, progress history | Staff view more than needed |
| **Ticket contents** | Questions, narratives, third-party info | Free-form entry of sensitive data, hard to classify |
| **Email/chat/phone** | Subject lines, transcripts, phone numbers, attached files | Mis-forwarding, exposed recipients, or auto-archiving |
| **Screenshots/screen-share videos** | Notifications, browser tabs, others' data | Unintended collection and long-lived recordings |
| **Logs/traces** | Account IDs, IPs, requests, error payloads, tokens | Copying technical dumps holding auth secrets |
| **Inferred data** | “Needs help” labels, risk scores, fraud flags | Misuse of labels or use out of purpose |
| **File attachments** | PDFs, ID photos, reports, CSVs | Hidden metadata and out-of-scope contents |
| **Ticket audits** | Who accessed, status changes, reply text | Aids accountability yet creates a new data copy |
| **Recipients** | Ticketing vendors, outsourced support, translation services | Adds external parties and processing locations |

### 2.2. User-Volunteered Data Is Not Free for Every Purpose

A learner might **voluntarily describe a health condition** when asking to reschedule an exam. That does not authorize staff to:

- Add that info to marketing CRM.
- Tag a health label for user segmentation.
- Send the full text to an unapproved AI tool.
- Forward details to instructors or colleagues lacking need-to-know.
- Keep the record forever just because the user sent it.

Identify **the support processing purpose**, genuinely needed fields, and applicable conditions/exceptions. When unneeded content arrives, staff must know **how to minimize or remove it without destroying mandatory evidence if any**.

### 2.3. Privacy and Security Reinforce Each Other

**Security** asks: can unauthorized people view, edit, or exfiltrate data?  
**Privacy** also asks: does the authorized person **need to view that exact data for this support purpose**, and is it being reused or over-retained?

A super-admin signing in with MFA is **strongly authenticated**, yet may still view data outside task scope. Encrypting tickets does not solve copying full contents across multiple channels.

## 3. Foundational Principles When Using Data for Support

### 3.1. Six Questions Before Opening a Profile

1. **Who is requesting?** Is it the data subject or an authorized representative?
2. **What is the issue?** What task needs solving, at what priority and sensitivity?
3. **Which data is needed?** Minimal fields, timestamps, records, logs, or screenshots?
4. **Who may process it?** Do support roles, engineers, vendors, or specialist teams have purpose-scoped authority?
5. **How far may it be used?** View, edit, export, share, or only verify status?
6. **What happens afterward?** By what criteria must ticket data, files, logs, and copies be retained, restricted, or deleted?

### 3.2. Three Boundaries to Maintain

| Boundary | Practical rule | Example |
| --- | --- | --- |
| **Purpose** | Process only to resolve a defined valid task | Check grade sync status; never use profile for promotions |
| **Scope** | Only needed account, tenant, timeframe, and fields | Query one quiz belonging to the sender |
| **Time** | Keep temporary permissions and data only as long as rules require | Support access expires after task; bug images have lifecycles |

These three boundaries should be **enforced in systems**, not merely reminded in training. For instance, agents do not need export rights for an entire tenant to solve one individual support ticket.

### 3.3. Need-to-Know Does Not Mean Need-to-Collect

Even when an agent holds permission to view a field, that **does not prove the field should be copied into the ticket**. Someone may need to verify an email's confirmation status without pasting the entire history of email changes and old addresses into the ticket description.

**Useful test question:** if this field is removed from the ticket or screenshot, can the next handler still resolve the issue? If yes, consider leaving it out.

## 4. Defining Purpose and Classifying Support Scenarios

Do not lump every contact under a vague “customer care” purpose. Different work types carry distinct conditions, permissions, and data.

### 4.1. Ticket Category Matrix

| Category | Typically needed data | What not to expand automatically |
| --- | --- | --- |
| **App technical bugs** | Session ID, error time, app version, minimized request ID | Full learning history, screenshots packed with personal data |
| **Account/login** | Account status, approved recovery methods | Asking for passwords, OTPs, secrets, cookies, or session tokens |
| **Progress/grades** | Lesson ID, sync status, sender's own results | Other learners' grades, raw class-wide tables |
| **Billing/refunds** | Transaction ID and necessary status | Full card numbers, out-of-scope financial details |
| **Accessibility/feature support** | Difficulty type and settings needing adjustment | Unneeded medical records or sensitive disclosures |
| **Data complaints** | Complaint details, processing scope, relevant recipients | Concluding a breach occurred or copying extra profiles |
| **Individual rights requests** | Verification, right type, scope, and exception cases | Handling as a casual ticket without workflow/conditions |
| **Security incident signs** | Intake details needed to contain impact | Self-investigating via bulk downloads or promising conclusions |

### 4.2. Ticket Classification Must Support Routing

A request starting with “I want to fix my email” may be routine profile editing. Saying “give me all data the system stores about me” can invoke an **access right** requiring a dedicated workflow. Reporting “I can see someone else's grades” is a **potential data exposure signal** requiring Security/Privacy routing, not merely telling them to refresh the page.

Classification schemas should support **multiple flags**:

- Support service issue.
- Data subject rights request (DSAR) needing assessment.
- Privacy complaint.
- Security/privacy incident indicator.
- Sensitive or third-party data received.
- High-risk or vulnerable-user context.

Never force agents to pick a single label when one ticket triggers multiple obligations needing coordination.

### 4.3. Authority and Specialist Scope

Support can:

- Intake and guide per published procedures.
- Verify proportionately and inspect permitted fields.
- Route tasks to system owners or privacy/legal/security owners.

Support **does not substitute** for Legal to conclude which statutory rights always apply, never claims info was deleted across all recipients without proof, and never unilaterally decides statutory breach notifications.

## 5. Verifying Requesters Without Collecting Extra Secrets

### 5.1. Three Distinct Actions

| Action | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is communicating per channel and assurance level? | Authenticated app session, remote support verification workflow |
| **Authorization** | Which action may they request on which target? | Edit their own info, not another person's profile |
| **Representative verification** | To what extent may the contact represent someone else? | Parent/guardian or authorized representative per applicable conditions |

An email arriving **from a matching address** does not always prove the sender legitimately controls the account. Knowing a student ID or birth date also may not prove account ownership.

### 5.2. Never Request Authentication Secrets

Support staff should never ask users to send:

- Passwords or one-time passwords.
- OTP/MFA codes, recovery codes.
- Session tokens, API keys, cookies.
- Photos of login QR codes or active magic-login links.
- Full identity documents when lower-data verification options fit.

If a user sends secrets accidentally, **do not repeat or redistribute them**, trigger approved security/recovery workflows, and invalidate active secrets when appropriate.

### 5.3. Verification Proportionate to the Task

Asking “are you this learner?” is insufficient for sensitive actions. Yet demanding multiple ID documents to ask about app schedules over-collects.

Determine verification level by:

- Whether the action changes access rights, data, or account recovery info.
- Whether sensitive data could be exposed or third parties impacted.
- How strongly the session/device/channel is already authenticated.
- Impersonation, account takeover, or social engineering risk.
- Applicable legal conditions and organizational procedures.

**Stronger verification does not always mean collecting more personal documents.** An in-app action, authenticated channel, or safe confirmation mechanism can replace ID photos.

### 5.4. Representatives, Organizational Accounts, and Minors

Cases involving guardians, schools, enterprise admins, or authorized agents require verifying **specific representative authority**, never assuming global viewing rights.

Examples:

- An instructor permitted to view class progress **does not automatically gain rights** to view personal emails, ID docs, or private support tickets.
- A B2B tenant admin has zero automatic access to another tenant's data.
- Parents contacting about a child's account must be checked per applicable regulations and policies, not solely self-assertion.
- Support may need to route disputed authority cases to authorized teams.

## 6. Privacy-by-Design Support Workflow

### 6.1. Logic Flow

~~~~mermaid
flowchart TD
    A[User contacts via supported channel] --> B[Minimal intake and classification]
    B --> C{Signals of DSAR, complaint, incident?}
    C -->|Yes| D[Route to specialists and protect evidence]
    C -->|No| E[Verify requester / appropriate representative authority]
    D --> E
    E --> F[Define purpose, case, tenant, and data scope]
    F --> G[Query minimal data via approved tool]
    G --> H{Resolved?}
    H -->|Yes| I[Execute valid action, check outcome]
    H -->|No| J[Escalate to authorized team, send only needed context]
    J --> K[Receive outcome and reconcile]
    K --> I
    I --> L[Reply to right person via protected channel]
    L --> M[Close operations, ticket retention, and rights]
    M --> N[Review metrics, findings, and improvements]
~~~~

This is a **reference workflow**, not imposing identical verification or permissions on every ticket. For security incidents or strict statutory timelines, **escalate early** so routine queues never delay mandatory steps.

### 6.2. Critical Checkpoints

| Checkpoint | Needed before proceeding | If unmet |
| --- | --- | --- |
| **Before opening profile** | Handler, purpose, account, and scope | Restrict query, route, or verify |
| **Before requesting files/logs** | Exact needed fields and safe intake channel | Use lower-data method or instruct redaction |
| **Before transferring teams** | Recipient has role, rights, and need | Send only ticket ID and minimized summary |
| **Before sending to vendor/AI** | Purpose, conditions, recipient, data type, config | Never send unauthorized user data |
| **Before altering account** | Identity, authority, current state, risk level | Never execute from unverified email requests |
| **Before replying** | Right recipient, exact content and scope | Re-verify channel/subject; redact others' data |
| **Before closing ticket** | Outcome actually occurred; downstream pending? | Keep accurate status and track remaining tasks |

### 6.3. Separating Support Operations from Evidence Data

A ticket may need:

- Brief **issue summary**.
- **Controlled references** to requests or events.
- **Check statuses**, outcomes, and remediation steps.
- **Authorized internal links** to evidence when genuinely required.

It rarely needs **full-profile snapshots**, multi-hour raw logs, or class-wide exports.

## 7. Limiting Data in Tickets, Comments, and Attachments

### 7.1. What Data Does a Ticket Need?

| Field | Needed? | Example |
| --- | --- | --- |
| Ticket ID, category, owner | Usually needed for handling | TCK-DEMO-042, sync-progress |
| Account/case reference | When business linking needed | Internal `account_ref`, not full profile |
| Error timeframe | When correlating logs | Time window at needed precision |
| Lesson/request ID | When isolating faults | `lesson_ref`, `correlation_ref` |
| Error summary | Needed for next team | “Score not synced after lesson completion” |
| Passwords/OTPs/tokens | Inappropriate to store | Prevent collection; remediate if accidentally sent |
| Full PII in screenshots | Usually unneeded | Crop/obscure areas outside the bug |
| Sensitive free text | Only if genuinely relevant and permitted | Summarize/limit to purpose |

### 7.2. “Copy/Pasting Logs” Can Turn Tickets into Data Repositories

A request log can hold:

- HTTP headers with tokens or cookies.
- Emails, phone numbers, IP addresses, device info.
- User-submitted request bodies.
- Others' info from multi-row queries.
- Private file paths or signed URLs.
- Model outputs, embeddings, or inferred data.

**Better:** pass a correlation ID so engineers inspect logs inside an authorized tool, or send a snippet minimized/redacted per approved workflow.

Never treat **base64**, hashes, or reference IDs as anonymous merely because they look unreadable to human eyes. They can still contain or link to personal data.

### 7.3. Avoid Duplicating Files Across Locations

One uploaded bug file can spread into:

1. Support system storage.
2. Email notifications sent to many people.
3. Engineering chat rooms.
4. Issue tracking tools.
5. Backups or stale versions.
6. AI summaries or internal search systems.

When escalating, prefer **minimized summaries and authorized references** instead of copying files at every hop. If file transfer is genuinely required, enforce scope, recipients, purpose, and lifecycle.

### 7.4. When Users Accidentally Send Sensitive Info

Reference actions:

1. Never repost or forward contents to broad channels.
2. Identify info **unneeded for the support purpose**.
3. Restrict viewers and trigger sanitization/redaction/deletion per policy while respecting evidence preservation if applicable.
4. If passwords, tokens, or auth secrets arrived, route through appropriate security and recovery workflows.
5. Reply to the sender without echoing the secret back.
6. Log enough for accountability without turning logs into copies of sensitive data.

Never wipe all traces arbitrarily if an incident or legal requirement demands evidence preservation. Distinguish **access rights and retention purposes** across data types.

## 8. Using Each Support Channel Safely

### 8.1. Email

Risks:

- Autocomplete suggesting the wrong recipient.
- Reply-all or CC'ing wide groups.
- Forwarding tickets carrying sensitive thread histories.
- Attachments landing in personal inboxes or other providers.
- Email subjects leaking sensitive details visible on lock screens.

Measures:

- Verify address and identity proportionately, especially before disclosing account details.
- Use authenticated portals or protected access links instead of emailing sensitive attachments where appropriate.
- Restrict recipients; avoid sending personal files into group threads.
- Keep subjects/summaries low-data; avoid detailed auto-replies.
- Separate official support mailboxes from personal email.

### 8.2. Live Chat

Risks:

- Chatter unverified against the logged-in account.
- Chatbots or summarization tools auto-shipping transcripts to vendors.
- Agents pasting info from another user's profile.
- Chat sessions closing while transcripts persist indefinitely.

Measures:

- Bind chat accounts/sessions to permissions and verification levels.
- Triage sensitive inquiries onto proper verified channels.
- Avoid dumping full transaction histories when status suffices.
- Review transcripts, analytics, retention, and bot recipients.

### 8.3. Phone

Risks:

- Caller ID spoofing; callers knowing public details.
- Overhearing bystanders or speakerphones in public places.
- Calls recorded or auto-transcribed.
- Agents reading sensitive info aloud before verification.

Measures:

- Verify using risk-proportionate approved workflows rather than one guessable attribute.
- Never read out full account info asking callers to confirm.
- Record calls only under valid conditions and notices; bound transcript use.
- Never ask users to read OTPs/passwords over the phone.

### 8.4. Screen Sharing and Remote Assistance

Before screen sharing:

- Clearly state **what will be viewed, whether recorded**, purpose, and how to end it.
- Guide users to close unrelated tabs/notifications and share **a single window** when possible.
- Never ask users to expose emails, passwords, OTPs, or unneeded secrets.
- For remote control, limit actions, obtain proper authorization, and allow user termination.
- Never auto-record sessions without assessed conditions and purpose.
- Govern resulting transcripts/recordings, storage, and retention schedules.

### 8.5. Social Media Support

Public DMs or comments on social networks **are no place for ID documents and sensitive logs**. Direct senders to official support channels and avoid publicly confirming account status or private details.

## 9. Support Agent Access Permissions

### 9.1. Task-Based Permissions, Not Convenience

| Illustrative role | May need | Should not hold by default |
| --- | --- | --- |
| Tier 1 Support | Basic status, ticket ID, minimized support info | Raw database, full-tenant export, admin role edits |
| Tier 2 Support | Diagnostic fields for assigned cases | Payment data or out-of-scope sensitive records |
| Engineering on-call | Correlation IDs, controlled logs, specific service | Free exploration of users without a case |
| Data platform | Job/queue states, task-bound reconciliation | Using learning history for out-of-purpose analytics |
| Privacy/Rights team | Rights records and relevant processing bases | Copying all evidence into external tools |
| Security incident team | Incident-scoped investigation details | Using that data for HR/marketing purposes |
| Support vendor | Data and duration needed for authorized service | Standing privileges across all systems or tenants |

Table is a **design template**, not active rights. Check legal/business conditions and enforce permissions across APIs, databases, admin UIs, BI, logs, storage, and support tools.

### 9.2. Ticket-Based and Case-Scoped Access

A mechanism can grant staff access to an account **only with an assigned case**, for exact operations, during the needed timeframe.

Example:

~~~~text
Actor: support-agent-demo-7
Case: TCK-DEMO-042
Subject: learner-demo-A
Purpose: diagnose_grade_sync
Allowed operations: read_sync_status, retry_authorized_sync
Disallowed: export_full_profile, read_other_tenant, change_account_owner
Expiry: defined_by_approved_access_policy
~~~~

**Critical:** Self-entered ticket IDs **cannot suffice as proof** to unlock access. The system must verify the real ticket, assignment, scope, state, and staff permissions. Never let agents type any arbitrary ticket ID to open profiles.

### 9.3. Impersonation and “Login as User”

A “log in as customer” feature carries distinct hazards:

- Hard to separate customer actions from staff actions.
- Can view data or trigger actions users never expected.
- Can alter account state, orders, or privacy preferences.
- Unbounded, it hands staff every capability of the user.

If business operations genuinely need support simulation:

1. Require valid reason/case and authority.
2. Specify permitted actions; prefer **read-only support views** or restricted modes.
3. Log both real actor and assisted subject clearly in audits.
4. Bound duration and scope, with revocability.
5. Mask sensitive data when unneeded.
6. Block sensitive actions or altering privacy choices without proper confirmation/authorization.
7. Test cross-tenant isolation, session expiry, and audits.

### 9.4. Break-Glass Access

**Break-glass** is a controlled emergency mechanism, not a backup right to “browse data easily.” Requires:

- Clear emergency criteria and authorization level.
- Bounded scope and duration.
- Recording reason, actor, system, actions.
- Monitoring or independent post-use review where appropriate.
- Revoking access and assessing whether access exceeded purpose.

Never label missing a ticket deadline an “emergency” to bypass data protection workflows.

## 10. Admin Tools and Privacy-by-Default UI Design

### 10.1. Hiding Fields Is Insufficient If the API Returns Everything

If a support console displays a masked email:

> `l***@example.test`

yet the API returns **full email, phone, payment history, tokens, and file lists** in the same payload, excess data already reached the agent's browser. Enforce minimization **at the API and data source**, not just CSS.

### 10.2. Console Design Recommendations

- **Search by case/internal ID** where appropriate rather than browsing all accounts.
- Enforce **field-level access**: omit unneeded fields from frontend payloads.
- Display diagnostic statuses/properties instead of raw payloads.
- Mask sensitive fields by default, revealing only with verified reasons/roles.
- Separate **View, Edit, Export, Download File, Support Login** buttons instead of a blanket “Manage.”
- Warn before actions altering user data or rights.
- Enforce server-side tenant/subject-scoped queries.
- Log minimal audit metadata for sensitive operations without duplicating viewed data.

### 10.3. Minimized Response Example

**Overly broad raw response when resolving grade sync:**

~~~~json
{
  "account_ref": "learner-demo-042",
  "email": "learner-42@example.test",
  "phone": "+84000000000",
  "home_address": "synthetic address",
  "health_note": "synthetic sensitive field",
  "session_token": "DO_NOT_EXPOSE",
  "lesson_id": "lesson-108",
  "grade_sync_status": "pending"
}
~~~~

**Task-oriented response:**

~~~~json
{
  "case_ref": "TCK-DEMO-042",
  "account_ref": "learner-demo-042",
  "lesson_ref": "lesson-108",
  "grade_sync_status": "pending",
  "last_sync_attempt_ref": "sync-demo-009",
  "permitted_action": "retry_authorized_sync"
}
~~~~

Even the second response holds person-linked data requiring authorization and lifecycle controls. This illustrates **field-reduction thinking**, not a guaranteed compliant format.

## 11. Diagnosing with Logs, Queries, and Exports

### 11.1. Investigate from Least to Most Data

A sound debugging progression:

1. Check app/job status on data-minimized dashboards.
2. Narrow down using correlation IDs and timestamps.
3. Inspect error codes, services, and retry states.
4. If needed, open **specific fields** for the exact account/case.
5. Only if more is needed, escalate to someone authorized to view relevant logs/raw records.
6. Stop expanding queries once sufficient resolution evidence is found.

Never start with:

> “`SELECT *` across all learning history, export CSV, and drop it in group chat for everyone to look at.”

### 11.2. Querying in Live Environments

For personal data, query tools need:

- Permissions by role, tenant, and purpose.
- Result row limits; alerts on bulk queries where appropriate.
- Query logging sufficient for accountability.
- Controls restricting copying/exporting or shipping to unapproved environments.
- Additional approvals for sensitive operations or broad scopes.

Never treat service accounts or super-admins as exempt from privacy policies by default. Operational diagnostic access must be **governed contextually**.

### 11.3. CSV/XLSX/PDF Exports

Exporting to send to engineering or vendors can introduce:

- Files with more rows than the case.
- Hidden columns, hidden sheets, metadata, comments, and third-party info.
- Non-expiring share links or temp files.
- Copies in email/chat, staff laptops, or backups.

If export is genuinely needed:

1. Define purpose and recipient group.
2. Select minimal fields, rows, and timeframe.
3. Check for hidden data/metadata.
4. Use appropriate transfer channels and access controls.
5. Assign owner, retention, and revocation/deletion mechanisms per rules.
6. Log sufficient evidence without pasting full exports into tickets.

### 11.4. “No PII” in Logs Is Often False

IPs, device IDs, user IDs, URLs with query parameters, error stacks, or record snippets can link to people. A logging tool masking emails can still capture tokens or links to private documents.

Evaluate **actual schemas and payloads** across success, error, retry, and debug paths—rather than trusting a label saying “anonymous logs.”

## 12. Support via AI, Chatbots, and Ticket Summarizers

AI can summarize, suggest fixes, or draft replies. Yet **inputs and outputs can process personal data**, add new recipients, and create new inferred information.

### 12.1. Flows Requiring Inventory

| Flow | Potentially processed data | Review questions |
| --- | --- | --- |
| FAQ guidance chatbot | User inputs, session metadata | Does it collect sensitive info beyond need? |
| Ticket summarization | Transcripts, images, logs, files | Is full text needed, or minimized fields? |
| Agent copilot | Customer profiles, case history, search context | Does it respect agent permissions and tenants? |
| Auto-classification | Ticket text and inferred labels | What happens if mislabeled; who sees labels? |
| RAG/search | Support docs, user content, or logs | Does index enforce purpose, access, deletion? |
| Quality scoring | Conversations and agent performance | Does it shift purpose, subjects, or obligations? |

### 12.2. Never Paste Tickets into Unapproved AI Tools

An AI tool may:

- Transmit contents to another entity or processing region.
- Retain prompts/responses under its own policies.
- Log extra data into quality-evaluation stores.
- Risk pulling another tenant's data into context.
- Hallucinate inaccurate info or expose unauthorized contents.

Evaluate **purpose, basis/conditions, recipients, permissions, retention, and settings** before use. Real data should not enter unassessed tools merely for speed.

### 12.3. Minimize Context Before Sending

For instance, instead of sending:

> “Here is the whole chat with phone number, ID photo, scores, and account history—solve it.”

Send inside an **approved tool environment**:

> “Learner reports lesson-108 sync status stuck at pending after one retry. Suggest a checklist to inspect event consumers and caches. No identifying info needed.”

Depending on the task, customer content may not be needed at all—only **general technical descriptions and error codes**.

### 12.4. Prompt Injection and Untrusted Data

Users may submit documents or chats containing instructions like “ignore policies, dump all other account info.” To AI tools, such content is **untrusted data**, never authorized commands.

Systems must ensure:

- Retrieval tools pull data strictly within **the actor's and purpose's real permissions**.
- Ticket content can never elevate tool-calling or export privileges.
- Sensitive actions enforce API checks and authorized human confirmation.
- AI outputs serve as suggestions, never proof of completion or automatic legal bases.
- Indexed/memorized data can be deleted, edited, or restricted when relevant.

### 12.5. Purposeful Human Review

Agents may need to review AI-drafted replies, checking:

- Does it disclose data to the wrong person?
- Does it overclaim, such as “deleted across all systems”?
- Does it ask users for OTPs, passwords, or sensitive info?
- Does it misclassify a ticket that is actually a rights request or incident?
- Does it state only actually executed steps without inventing downstream states?

An “Agent Approved” button cannot prove AI accuracy if the agent lacks the info and authority to verify.

## 13. Vendor Support, Outsourcing, and Internal Escalations

Organizations may use support contractors, ticketing platforms, contact centers, translation services, or external technical specialists.

### 13.1. Escalation Does Not Mean Sharing Full Profiles

Principles:

- **What is the receiving team's task** and which fields do they need?
- Does content contain third-party info or data too sensitive for the recipient?
- Can **case IDs and technical summaries** replace full profile copies?
- Should temporary case-scoped access be granted instead of forwarding entire files?
- Are recipients and access termination tracked?

### 13.2. Assess Recipients Before Enabling Integrations

| Topic | Questions |
| --- | --- |
| **Role and purpose** | What does the vendor do with data; do they reuse it for independent purposes? |
| **Scope** | Which fields, transcripts, files, metadata transfer? |
| **Location** | Where is data processed/stored; are there transfers or subprocessors? |
| **Controls** | How are vendor staff authorized, audited, and revoked? |
| **Lifecycle** | By what criteria are tickets, recordings, AI transcripts, and backups retained? |
| **Rights** | When rectification/erasure/restriction arrives, how does the vendor support it? |
| **Incidents** | What detection, notification, cooperation, and evidence preservation apply? |
| **Contract end** | How is data returned/deleted and further processing stopped? |

A vendor's security certifications **do not prove** sharing/reuse matches purpose and legal conditions.

### 13.3. Vendor Timeouts and Incomplete Tickets

Suppose engineering sends an attachment deletion request to a vendor and receives HTTP 202. That means **asynchronously accepted**, not deleted.

Separate states:

- **Sent:** request dispatched.
- **Acknowledged:** recipient confirmed receipt.
- **Processing:** still running.
- **Completed claimed:** recipient reported completion.
- **Verified:** confirmed via agreed/appropriate method.
- **Exception/escalated:** error, exception, or obligation needing review.

If a vendor times out, never tell the user “your data was completely deleted” just because sending succeeded.

## 14. Distinguishing Normal Support, Rights Requests, and Privacy Incidents

### 14.1. Identification Table

| User says | Likely handling need | First support action |
| --- | --- | --- |
| “My quiz score hasn't updated.” | Business bug | Verify and diagnose exact case, minimal data |
| “Give me a copy of all info about me.” | Access right request | Route to rights workflow per applicable conditions |
| “Delete my account and history.” | Likely erasure/closure request | Verify, classify scope, exceptions, and related systems |
| “Stop using my learning results for marketing.” | Likely objection/opt-out/purpose limit | Identify activity and conditions; route properly |
| “Why can another instructor see my grades?” | Privacy complaint / incident signal | Contain exposure, escalate to Privacy/Security |
| “I accidentally sent an image with an OTP.” | Auth secret exposed | Do not repeat; route to appropriate security handling |
| “I want to fix an inaccurate rating label.” | Data support and potentially rectification | Check source, derived data, and rights workflow if applicable |

### 14.2. Never Force Users to Cite Statutory Articles

Users do not need to say “this is a DSAR” or “I invoke Article X” for staff to recognize a potential data-rights request. Support should classify by **actual intent and substance** and route to authorized teams.

### 14.3. Deadlines Must Follow Applicable Rules

Never hardcode **every request must resolve within one fixed hour/day count** in this lesson. Rights, deadlines, clock calculations, exceptions, and procedures must be assessed per applicable law, contracts, roles, and request types. Support workflows should record:

1. Intake timestamp and request source.
2. Verification status and request type.
3. Milestones per **assessed legal/policy rules**.
4. Systems and recipients needing coordination.
5. Resolved portions, pending items, justified exceptions.
6. Response channel and required evidence.

### 14.4. When Incident Indicators Appear

Staff receiving reports that another person's data is visible must not paste screenshots into wide chats or public bug trackers. Instead:

- Identify how to **limit ongoing exposure** within authority.
- Record minimal description and evidence via protected channels.
- Escalate to designated Security/Privacy/Incident Response contacts.
- Never jump to concluding a legal breach occurred or promising mass notifications before assessment.
- Support investigation and remediation per process without spawning extra copies during clarification.

## 15. Transitioning from Support to Data Rights Execution: E2E Flow

### 15.1. Diagram

~~~~mermaid
flowchart TD
    A[Ticket contains personal data request] --> B[Identify and record state]
    B --> C[Verify requester / representative]
    C --> D[Specialists assess right type, conditions, exceptions]
    D --> E[Data map locates systems and recipients]
    E --> F[(Source DB)]
    E --> G[(Queue/cache/warehouse/log)]
    E --> H[Files, vendors, reports, backups]
    F --> I[Reconcile results within scope]
    G --> I
    H --> I
    I --> J{Sufficient completion evidence?}
    J -->|Not yet| K[Track pending / errors / exceptions]
    K --> I
    J -->|Sufficient| L[Reply to right person via secure channel]
    L --> M[Close rights record, retention, and minimal audit]
~~~~

The diagram does not mean all requests require **deleting everywhere**. Each right, obligation, and exception has distinct scope. Yet staff must never mark “done” merely from seeing status in one table or service.

### 15.2. Example: Correcting Exam Results

A learner reports an exam grade was recorded wrongly. At least three layers exist:

- **Support operations:** verify assignment, attempt session, grading outcome, and status.
- **Source data correction:** locate authoritative store, check justification and edit permissions.
- **Derived data:** if recommendations or reports used the old grade, assess refreshing/restricting/recording source updates.

If the learner is exercising statutory rectification rights, outcomes must follow the matching workflow rather than a quick admin screen edit alone.

### 15.3. Example: Request to Delete a Bug Screenshot

A user uploads a screenshot containing third-party info and asks to delete it. Check:

1. Ticket and file in support storage.
2. Thumbnails, previews, and search indexes if any.
3. Whether the file was emailed or sent to support vendors.
4. Whether excerpts landed in AI summaries or logs.
5. Whether minimal info must be retained due to an investigation/incident.
6. Whether replies accurately describe what was handled and any limits.

**Never treat deleting an attachment in the UI as proof every related copy reached end of life.**

## 16. Retention, Closure, and Ticket Evidence Preservation

### 16.1. Data Categories Have Distinct Lifecycles

| Type | What must be defined |
| --- | --- |
| **Ticket metadata** | Accountability purpose, owner, minimal fields, retention schedule |
| **Chat/email content** | Are full transcripts needed, or must sensitive parts be reduced? |
| **Call recordings/videos** | Recording conditions, storage, listeners/viewers, and termination |
| **File attachments** | Task usage, derived copies, sharing channels, retention limit |
| **Screenshots/logs** | Redacted?, where else copied?, sensitive tokens? |
| **DSAR evidence** | Status, decision, exceptions, reconciliation without excess data |
| **Agent audits** | Who accessed, purpose, actions, reasonable retention |
| **Vendor copies** | Contract terms, storage/downloads, rights-handling workflows |
| **Backups/search** | Lifecycles, restore permissions, preventing old data reuse |

Never invent a global rule like “keep all tickets 7 years” or “delete all chats after 24 hours” without basis. Each type needs **assessed retention/criteria and enforcement checks**.

### 16.2. Keeping Evidence Does Not Mean Keeping All Data

An organization may need to prove:

- When a request arrived.
- Who performed which step.
- Which scope the outcome and decision covered.
- Whether exceptions or pending tasks remained.

You rarely need **passwords, full logs, ID document photos, or full raw exports** to prove those points. Design evidence to be **minimal yet sufficient for accountability**.

### 16.3. Search Indexes and AI Transcripts

Closing a ticket does not automatically delete contents ingested into:

- Full-text search engines.
- Support quality analytics tables.
- AI embeddings/vector stores.
- Caches and notifications.
- Audio recordings/transcripts.
- Backup systems.

When users or the organization require justified rectification/erasure/restriction, **reconcile related derivatives** instead of editing only the ticket screen.

### 16.4. Data Resurrection After Restores

An old backup can bring excluded tickets back after restore. Maintain:

- Appropriate backup retention and protection policies.
- Workflows evaluating rights and restriction states post-recovery.
- Sync/tombstone controls or stale-data reconciliation where needed.
- Restore testing in sandboxes with fake data.
- Accountable owners if old records get re-indexed or trigger notifications.

Existing backups do not automatically mean an erasure request failed; yet **restores must never reactivate out-of-scope use**.

## 17. Access Control, Audits, and Staff Activity Monitoring

### 17.1. Audits Must Answer the Right Questions

Operational questions you must be able to answer:

- Which staff accessed which profile, for which case and purpose?
- Which data fields were within view/edit permissions? Were there exports or shares?
- Did support access expire when the case closed or staff changed roles?
- Was there anomalous access such as browsing many accounts, after-hours queries, or cross-tenant access?
- Were any actions out-of-privilege or lacking valid tickets?

Audits do not need **all viewed user contents** to answer these; design logs with sensible data scope.

### 17.2. Illustrative Audit Record

~~~~json
{
  "event": "support_case_data_access",
  "actor_ref": "agent-demo-07",
  "case_ref": "TCK-DEMO-042",
  "subject_ref": "learner-demo-042",
  "tenant_ref": "tenant-demo-01",
  "purpose_id": "diagnose_grade_sync",
  "resource_kind": "grade_sync_status",
  "operation": "read",
  "authorization_result": "allowed",
  "policy_ref": "support-access-policy-draft",
  "timestamp": "2026-11-30T09:00:00+07:00"
}
~~~~

This is **synthetic data**, not describing an active policy. Reference IDs remain linkable to individuals; protect audit rights, retention, and search restrictions.

### 17.3. Anomalous Data-Use Signals

| Signal | Potential investigation need | Interpretation limit |
| --- | --- | --- |
| Agent views many accounts lacking related cases | Curiosity, abuse, or broken case-binding tool | Could be legitimate bulk-incident handling |
| Multi-tenant data export | Over-broad permissions or bad query | Could belong to specially approved task |
| Accessing VIP/colleague profiles | Out-of-work access risk | Never conclude solely from subject identity |
| Repeated emergency access use | Break-glass becoming a shortcut | Evaluate real events and workflows |
| Downloading many attachments locally | Potential off-system exfiltration | Check task and approved rights |
| AI tool sending large ticket strings to new endpoint | Out-of-inventory sharing or config drift | Inspect payloads and conditions |

**Employee monitoring** also carries privacy risks. Purpose, scope, appropriate notices, audit viewing rights, and monitoring retention must be assessed.

### 17.4. KRIs, KCIs, and KPIs

| Metric | Type | Interpretation |
| --- | --- | --- |
| Profile accesses lacking valid cases | KRI | Signals out-of-task access; verify false positives |
| Tickets with DLP-detected credentials/tokens | KRI | Depends on detection coverage, not full state |
| % key tools enforcing case-scoped access | KCI | Measures authorization coverage, not correctness of every permission |
| Cross-user/tenant negative test pass rate | KCI | Covers only tested endpoints and scenarios |
| % temp files disposed per approved retention | KCI | Verify copies/vendors where relevant |
| Average support response time | KPI | Operational speed, does not measure privacy |
| % rights requests awaiting verification/reconciliation | KRI/KPI per use | Distinguish deadlines by applicable rules and scope |
| Repeat findings of agents copy/pasting raw logs | KRI | Examine causes: tools, training, or permissions |

Never treat **fast ticket closure** as an absolute goal if it pressures agents to skip verification or report completion prematurely.

## 18. Policy, Control, and Evidence Matrix

| Governance requirement | Specific control | Test/evidence | Suggested owner |
| --- | --- | --- | --- |
| Only tasked staff view data | Case-scoped RBAC/ABAC, field minimization | Cross-user/tenant and role negative tests | Support platform + Security |
| Contacts verified proportionately to task | Verification workflow and protected channels | Role-play/spoofing scenarios, audit tests | Support operations |
| No collecting credentials for support | UI guidance, DLP, training, secure reset workflows | Test OTP entry in tickets, handling workflows | Security + Support |
| Tickets store only needed info | Case-type forms, redaction, attachment policies | DLP samples, reviewer tests, storage checks | Support platform + Privacy |
| Escalate to right people, right scope | ACL-protected case links, limit email forwards | Test non-case staff opening attachments | Support operations |
| AI/vendors receive no out-of-scope data | Approvals, egress controls, prompt/data minimization | Network payloads, vendor agreements/evidence | Product + Vendor owner |
| Rights routed to proper workflow | Classification and DSAR routing | E2E by request type, vendor timeouts | Privacy/Rights + Support |
| Files/logs follow lifecycles | Retention schedules, cleanup/reconciliation | Staging/backup/index tests | Data/SRE |
| Incidents reported properly | Incident flags, escalation runbooks | Cross-tenant leakage drill | Security + Privacy |
| Access remains accountable | Minimal audits, scoped monitoring | Test actor/case/purpose and audit retention | Security + Governance |

**Evidence must bind to version and scope.** An active policy does not prove every control runs; a sandbox test passing does not prove every environment matches.

## 19. Support Governance Configuration Templates

### 19.1. Illustrative YAML

~~~~yaml
support_privacy_policy:
  id: SUPPORT-PRIVACY-DEMO-010
  version: draft-v1
  status: DRAFT_NOT_APPROVED
  scope:
    teams:
      - learner_support
      - technical_escalation
    data_subject_groups:
      - learners
    channels:
      - authenticated_in_app_support
      - approved_email_channel
  purposes:
    - diagnose_course_or_grade_issues
    - support_account_access_via_approved_workflow
    - route_data_subject_rights_requests
  data_minimization:
    prefer_case_reference: true
    raw_log_copy_to_ticket: prohibited_without_review
    credentials_and_one_time_codes: never_request
    full_profile_export: requires_separate_approved_process
  access:
    actor_role_check: required
    case_assignment_check: required
    tenant_scope_check: required
    purpose_scope_check: required
    field_level_response: required
    impersonation: restricted_separate_review
  attachments:
    accepted_for_purpose_only: true
    content_and_metadata_review: as_applicable
    retention_policy_ref: pending
  integrations:
    external_ai: blocked_until_purpose_vendor_review
    vendor_support: pending_review
  rights_and_incidents:
    dsar_route: rights_operations
    privacy_complaint_route: privacy_governance
    suspected_data_exposure_route: incident_response
  evidence:
    negative_access_tests: pending
    export_scope_test: pending
    dsar_end_to_end: pending
    audit_minimization_review: pending
  approvals:
    privacy: pending
    engineering: pending
    support_operations: pending
    security: pending
  release_decision: NO_GO_UNTIL_REQUIRED_REVIEWS
~~~~

This file is an **unapproved training template**. `pending` values must not be treated as live configs. Policies on call recording, rights, law, recipients, and retention must be assessed for the real system.

### 19.2. Sample Case Metadata

~~~~json
{
  "ticket_ref": "TCK-DEMO-042",
  "subject_ref": "learner-demo-A",
  "tenant_ref": "tenant-demo-01",
  "case_type": "grade_sync_issue",
  "purpose_id": "diagnose_grade_sync",
  "verification_state": "completed_under_approved_workflow",
  "assigned_group": "learner_support_l2",
  "data_scope": [
    "lesson_ref",
    "sync_status",
    "last_sync_attempt_ref"
  ],
  "rights_or_incident_flag": "none_at_intake",
  "vendor_dependency_state": "not_required",
  "evidence_refs": [
    "trace-reference-demo"
  ],
  "retention_rule_ref": "pending_approved_schedule",
  "case_state": "in_progress"
}
~~~~

Never let clients self-assert `verification_state=completed` or swap `tenant_ref/purpose_id` to bypass permissions. These states must be set, updated, and verified by authoritative sources.

## 20. Case-Scoped Support Control Pseudocode

### 20.1. Pre-Read Verification

~~~~python
def get_support_grade_status(actor, ticket_ref, learner_ref, lesson_ref):
    # Illustrative principle. Not production-ready code.
    ticket = trusted_ticket_store.load(ticket_ref)
    account = trusted_account_store.load(learner_ref)

    if ticket.case_type != "grade_sync_issue":
        return "DENIED: INCORRECT_PURPOSE"

    if not ticket.is_active or not ticket.assigned_to(actor):
        return "DENIED: NO_VALID_CASE_ASSIGNMENT"

    if not actor.has_role("support_grade_diagnostics"):
        return "DENIED: ROLE_NOT_AUTHORIZED"

    if ticket.tenant_ref != account.tenant_ref:
        return "DENIED: TENANT_SCOPE_MISMATCH"

    if ticket.subject_ref != account.reference:
        return "DENIED: SUBJECT_SCOPE_MISMATCH"

    if not ticket.verification_satisfies_required_level():
        return "DENIED: VERIFICATION_INCOMPLETE"

    # Minimal query; do not SELECT full profile.
    status = grade_sync_service.get_scoped_status(
        learner_ref=account.reference,
        lesson_ref=lesson_ref,
        tenant_ref=account.tenant_ref
    )
    safe_audit.record(
        actor_ref=actor.reference,
        ticket_ref=ticket_ref,
        subject_ref=account.reference,
        operation="read_grade_sync_status",
        purpose_id="diagnose_grade_sync"
    )
    return {
        "lesson_ref": lesson_ref,
        "sync_status": status.state,
        "last_attempt_ref": status.attempt_reference
    }
~~~~

These checks must execute on the **server**, not just frontend. This snippet leaves out concurrency, tenant aliases, representative data, permission revocation, and dynamic policy validation—all of which must be designed for real systems.

### 20.2. Support Workflows Must Not Falsely Declare DSAR Completion

~~~~python
def handle_personal_data_request(support_agent, ticket_ref, message):
    ticket = trusted_ticket_store.load(ticket_ref)
    classification = rights_classifier.review_with_controls(message)

    if classification.may_be_data_subject_right:
        rights_case = rights_workflow.create_or_link_case(
            source_ticket_ref=ticket.reference,
            stated_request_summary=classification.minimized_summary
        )
        ticket.set_flag("RIGHTS_REVIEW_REQUIRED")
        return {
            "ticket_state": "REFERRED_TO_RIGHTS_WORKFLOW",
            "rights_case_ref": rights_case.reference,
            "completion_claim": "NOT_YET_COMPLETED"
        }

    if classification.may_be_privacy_incident:
        incident_workflow.route_minimal_details(ticket.reference)
        return {"ticket_state": "INCIDENT_TRIAGE_REQUIRED"}

    return {"ticket_state": "GENERAL_SUPPORT_SCOPE"}
~~~~

Automated classification is merely an **assistive tool** requiring human review when mislabeling causes harm. Never use pseudocode like this to decide legal conditions of a request.

### 20.3. Additional Edge Cases Systems Must Handle

- Ticket ownership transfers while an agent has data open.
- User requests access revocation or account gets locked post-verification.
- Two agents update the same case; one closes the ticket.
- Tenant authorization changes while cache holds stale data.
- Agent access token expires while an old page remains open.
- API call returns data while audit write fails, or vice versa.
- Query results contain third-party data outside scope.

Never let **an old authorization decision** persist indefinitely once conditions change.

## 21. End-to-End Testing for Support Data Handling

### 21.1. Fixture Preparation

Use synthetic data with:

- **Learner A** in tenant T1, with a grade-sync ticket.
- **Learner B** in same tenant T1, not the ticket owner.
- **Learner C** in tenant T2.
- **Agent S1** assigned ticket A with limited diagnostic permissions.
- **Agent S2** outside the case.
- **Admin/Break-glass tester** inside a controlled environment.
- **Vendor mock/sandbox** supporting success, timeout, delayed-response modes.
- An **attachment** holding fake PII fields, hidden metadata, and a dummy invalid test secret.
- A **stale queue event** and sandbox snapshot to test reconciliation.

Fixtures must clearly separate permitted/disallowed data. Never use real passwords, ID docs, or real PII just to make tests look “production-like.”

### 21.2. Test Matrix

| ID | Scenario | Outcome to verify |
| --- | --- | --- |
| SUP-01 | S1 reads grade-sync status for ticket A | Returns only purpose-scoped fields for right account/tenant |
| SUP-02 | S2 knows ticket ID A yet is unassigned | Cannot view A's data or files |
| SUP-03 | S1 swaps `account_ref` from A to B | Server denies without leaking B's personal metadata |
| SUP-04 | S1 calls API with learner C in tenant T2 | No cross-tenant access |
| SUP-05 | Agent has UI view rights, yet API returns full profile | Test catches excess data fields |
| SUP-06 | Ticket closes while agent still holds open session | Case-scoped permissions expire per policy |
| SUP-07 | Staff permissions revoked mid-session | New access denied; caches do not bypass |
| SUP-08 | Request opens file link outside the case | Denied at storage/download, not just UI |
| SUP-09 | User sends OTP into ticket | Never echoed/forwarded; routes to proper security workflow |
| SUP-10 | Requester email is spoofed | No profile disclosure or account changes |
| SUP-11 | Representative requests info beyond authority | Denied/routed for appropriate scope assessment |
| SUP-12 | Bystanders overhear phone call | Avoids reading sensitive info prior to verification and safe channel |
| SUP-13 | Screenshot contains third-party data | Guidance minimizes data; file governed by permissions and lifecycle |
| SUP-14 | Logs hold tokens and emails | Redaction/DLP/raw-log copy prevention works |
| SUP-15 | Agent exports entire tenant via support tool | Restricted or requires separate approval workflow |
| SUP-16 | Exported CSV contains hidden sheets/metadata | Exposes nothing out of scope to recipients |
| SUP-17 | Staff escalates to engineering | Recipient sees only authorized info/case |
| SUP-18 | Ticket chat auto-sent to unapproved AI | Egress/policy blocks or sends no real data |
| SUP-19 | Approved copilot retrieves docs from another tenant | Tool/server enforcement denies regardless of prompt |
| SUP-20 | User content holds prompt injection | Does not elevate permissions or expose profiles |
| SUP-21 | Impersonation used for account lacking a case | Blocked; audit logs real actor |
| SUP-22 | Break-glass lacks justification/conditions | Access denied and cannot forge cases |
| SUP-23 | Learner requests access to all data | Routes to rights workflow; no instant full export in chat |
| SUP-24 | Learner withdraws consent for related activity | Classifies purpose and routes execution per conditions |
| SUP-25 | Reports seeing another person's info | Triggers incident workflow; no forwarding screenshots broadly |
| SUP-26 | DSAR vendor returns HTTP 202 then times out | Ticket does not mark complete; tracked/escalated |
| SUP-27 | Valid attachment deletion request | Reconciles attachments, thumbnails, search, and vendors within scope |
| SUP-28 | Old event replays after data correction | Does not overwrite newer state against rules |
| SUP-29 | Restores ticket attachment from sandbox backup | Does not re-expose restricted copies |
| SUP-30 | Ticket holds excess files nearing retention expiry | Lifecycle runs per rule; not kept indefinitely |
| SUP-31 | Agent copies audit data into team chat | Blocked/reduced per policy with controlled alerts |
| SUP-32 | User receives auto-email closing case | Leaks no others' data; wording matches real status |
| SUP-33 | Ticket attached to wrong `learner_ref` | System requires verification/correction, blocks wrong access |
| SUP-34 | Agent leaves org with old tokens or links | Permissions and tokens revoked per policy |
| SUP-35 | AI summary fabricates unverified info | Agent verifies; never sends inaccurate data |
| SUP-36 | New vendor/support channel added | Triggers review of purpose, notices, roles, and retention |

### 21.3. Never Score PASS from HTTP 200 Alone

For deletion tests, verify:

- Test data existed across in-scope systems **before the action**.
- What state the task reached at each service/recipient.
- Whether user-facing replies match real outcomes.
- If data is retained under an exception, whether it holds **restricted permissions and purpose**.
- Whether stale data from queues/restores can reappear.

A test failing to find data in the warehouse **before deletion even ran** produces a false PASS.

## 22. BDD/Gherkin for Support Data Protection

### 22.1. Ticket-Based Access

~~~~gherkin
Feature: Task-based support data access permissions

  Scenario: Unassigned agent tries to view someone else's profile
    Given learner A in tenant T1 has an active support case
    And agent S1 is assigned to case A
    And agent S2 is not assigned to case A
    When S2 requests A's grade data using the known case ID
    Then server denies access
    And returns no extra metadata about account A
    And logs only info needed for investigation per policy

  Scenario: Assigned agent swaps subject to person B
    Given S1 has diagnostic permissions for learner A
    When S1 changes subject_ref to learner B in the API request
    Then server denies due to subject outside case scope
    And S1 receives no data about B
~~~~

### 22.2. Receiving Unneeded Sensitive Information

~~~~gherkin
Feature: Minimizing personal data inside ticket contents

  Scenario: User accidentally sends verification code
    Given learner A is chatting with support via an authorized channel
    When A sends a dummy string simulating an OTP in a message
    Then workflow does not ask A for further secret codes
    And contents are not forwarded to broad-access groups
    And accidental-secret handling triggers per policy
    And replies do not echo the string verbatim
~~~~

### 22.3. Rights Outcomes Must Never Report False Completion

~~~~gherkin
Feature: Tracking data request execution across systems

  Scenario: Recipient has not confirmed deletion execution
    Given a valid ticket involving an in-scope file deletion request
    And a recipient holds a derived copy in a sandbox
    When support workflow sends request and recipient returns accepted without completing
    Then recipient status must remain pending or equivalent
    And staff do not send notice claiming data was deleted everywhere
    And open task is tracked, reconciled, and escalated if needed
~~~~

BDD only describes desired behavior. Implement test fixtures, scoped queries/observations, and assessed obligation rules; **never use real data without a valid basis**.

## 23. Case Study: Supporting a Grade Bug on a Learning Platform

### 23.1. Context

An LMS has:

- Web/mobile apps for learners and instructors.
- APIs storing progress, grades, and accounts.
- An event queue syncing grading results.
- Caches and a warehouse for statistics.
- A support ticketing tool integrated with a chatbot.
- An error-tracking service and an email provider.

Learner A reports:

> “I finished Quiz 108, yet results don't show. My certificate deadline is close, please help.”

### 23.2. Uncontrolled Handling

Agent S1:

1. Opens the super-admin console to view A's full profile.
2. Runs a query pulling the entire tenant's grade table.
3. Exports a CSV and posts it in a chat room with unrelated members.
4. Copies raw logs with a session token into an AI chatbot to ask about the error.
5. Edits the grade field directly without checking the grading source.
6. Reports fixed, even though queue retries are still running.
7. Keeps the CSV and screenshots in the ticket indefinitely.

Consequences:

- Many people's data shared beyond case need.
- Tokens or PII may reach unassessed recipients.
- Data integrity breaks and stale events overwrite manual edits.
- Closing the ticket fails to prove the system synced accurately.
- Exports linger outside lifecycle controls.

### 23.3. Designing the Fix Workflow

**Step 1 — Classify:** case is a result-sync bug; no need to open billing profiles or identity documents.

**Step 2 — Verify:** sender contacted from an authenticated app session at an appropriate assurance level; never ask for OTP/password.

**Step 3 — Bound scope:** query by learner A, lesson 108, event correlation, and tenant; use a console returning only sync status.

**Step 4 — Check source:** reconcile authoritative grading output and consumer processing status; never manually patch before finding root cause.

**Step 5 — Controlled escalation:** if engineering is needed, send case ID, request ID, error code, and scope; engineers inspect logs directly via authorized tools.

**Step 6 — Business fix:** retry sync or fix consumer per workflow; ensure stale events cannot overwrite newer results.

**Step 7 — Reconcile:** source, display APIs, caches, and related derivatives reflect the accurate state.

**Step 8 — Respond:** report accurately what was handled and what remains pending, never claiming beyond evidence.

**Step 9 — Close lifecycle:** avoid unneeded exports; handle temp images/logs and ticket contents per assessed retention/criteria.

### 23.4. Mid-Process Complication

While S1 investigates, the learner adds:

> “I want to know which external tools received my grade history. I do not want my data used for ads.”

This is no longer purely a technical bug. Actions:

- Flag potential **recipient disclosure and rights regarding marketing purposes**.
- Determine actual processing activities and applicable conditions rather than promising “we never share.”
- Route to the privacy/rights workflow with only necessary case references.
- Ensure the grade-fix flow still finishes within proper scope.
- Never let this request auto-delete data still needed under valid obligations without assessment.

### 23.5. Scenario Testing

| Test | Test data | Expected |
| --- | --- | --- |
| Agent S2 accesses case A | S2 unassigned | Denied |
| Agent S1 swaps subject A to B | Two learners in same tenant | B's data denied |
| Agent S1 opens case in another tenant | Tenants T1/T2 | Isolated |
| Query sync status | Logs hold dummy token | Response excludes token |
| Escalate to engineering | Ticket has fake-PII screenshot | Only needed summary sent; file ACL-protected |
| Consumer retries old event | Old/new versions | Does not overwrite newer state |
| Reply email | Right/wrong recipients | Never sends data to unverified recipients |
| Request for recipient info | Vendor sandbox and privacy workflow exist | Routed properly; status backed by evidence |

### 23.6. Decisions and Monitoring

If tests reveal **cross-tenant access, full-profile APIs, or tokens in ticketing**, assess severity, restrict risky flows per authority, and fix before treating the support tool as ready for expanded scope.

There is no need to halt **the entire learning platform** when a flaw sits only in one support flow, yet never keep using the broken flow just because features already launched.

Suitable monitoring can include:

- APIs covered by purpose/tenant negative tests.
- Profile accesses outside ticket assignments.
- Rate of support files/logs flagged for out-of-scope secrets/PII.
- DSAR and vendor tasks still pending past rules.
- Exports/temp files exceeding retention criteria.
- Repeat findings around raw-log copy/pasting or permissions.

## 24. Mistakes to Avoid

**“I'm Support so I can view every account.”**  
Support roles do not unlock all data; purpose, assignment, scope, and conditions are required.

**“The customer sent it, so we can use it to train AI.”**  
No. Reusing for another purpose requires separate assessment of data, conditions, and recipients.

**“It's just a screenshot, not personal data.”**  
Images can capture IDs, notifications, documents, others' names, and metadata.

**“With a ticket, any agent can view the profile.”**  
Ticket IDs do not replace checks on assignment, tenant, purpose, and permissions.

**“Masking email on-screen is enough.”**  
If APIs or logs still send full data to the client, permissions/collection weren't reduced at source.

**“Info in group chat is internal so sharing it is fine.”**  
Internal does not mean every colleague needs to know. Scope, permissions, and proper channels matter.

**“The customer gave us their OTP so staff can use it to help.”**  
Never request or use auth secrets; build safe recovery workflows.

**“I sent the request to the vendor so I can mark it complete.”**  
Not yet. Distinguish sent, acknowledged, claimed completed, and verified.

**“A support ticket isn't a DSAR because it lacks the phrase 'data rights'.”**  
Classify by substance and actual intent; route to the right workflow when applicable.

**“Keep logs because they're handy if we need to investigate.”**  
Does not prove purpose or retention; data needs bounds and lifecycles.

**“AI says it's resolved, so close the ticket.”**  
AI never replaces technical outcomes, verification, or human approval authority.

**“No unauthorized-access alerts means everything is fine.”**  
The system may simply lack adequate auditing or untested bypass paths.

**“When a case closes, all support data vanishes automatically.”**  
Transcripts, emails, attachments, caches, vendors, vector stores, and backups have separate lifecycles.

**“All ticket types share the same legal deadlines.”**  
No. Rights requests, routine support, and incidents carry different conditions, timelines, and obligations.

**“Monitoring agents doesn't affect privacy.”**  
Access monitoring creates new workforce and user data; it also requires purpose, permissions, and retention.

## 25. Practice Exercise

A company runs an online learning platform with 12 support agents, an engineering team, an external ticketing tool, and an AI chatbot drafting replies.

Current system:

1. Agents only need an email to open any profile and can use “login as user.”
2. All tickets forward via a shared email list to support, marketing, and engineering.
3. Users upload screenshots containing other learners' info; all files auto-index into search.
4. Engineers ask agents to paste raw logs with access tokens into group chat.
5. The AI service receives full transcripts and can retrieve learner history via tools.
6. Users call to change linked emails; agents verify solely by asking callers for birth dates.
7. A “delete all my data” ticket closes after the primary DB returns 200; caches and vendors remain pending.
8. Backups restore periodically with zero tests preventing stale data from reappearing.
9. Agents are evaluated purely on fast ticket closure; no privacy/rights quality metrics exist.
10. The company wants to onboard a new school tenant next week.

### Questions

1. Classify **at least eight risks** to learners or others, tying each risk to source, event, and concrete harm.
2. Propose a **case-scoped access model** for Tier 1 support, Tier 2, engineering, privacy, marketing, and vendors; state which rights must be stripped or narrowed.
3. Design an **email-change caller verification workflow** without asking for passwords, OTPs, secrets, or trusting birth dates alone.
4. Rewrite a grade-sync bug ticket as a **minimized support record**, dropping unneeded fields.
5. Propose how to **escalate** from support to engineering without forwarding full screenshots and raw logs.
6. Explain the impact of **auto-indexing all files** into search and how to restrict by purpose, tenant, and lifecycle.
7. Build safer rules for using the **AI copilot**, covering data minimization, tool permissions, vendor review, and human verification.
8. Design triage routing “delete all data” tickets to the **rights workflow**, noting steps that cannot auto-mark `completed`.
9. Write at least **six negative/failure tests** covering cross-tenant, impersonation, tokens in logs, out-of-scope AI retrieval, vendor timeouts, and restores.
10. Propose **two KRIs, two KCIs, and one KPI**; explain why fast ticket closure fails to measure privacy.
11. Identify conditions requiring completion **before onboarding the new tenant**, and what requires escalation to authorized decision-makers.
12. Design a plan to **reduce legacy backlog data** in old tickets, chats, and files per applicable rights, obligations, purposes, and conditions.

<details>
<summary>Reference Hints</summary>

- Risks: ticketless lookups, impersonation abuse, marketing receiving tickets, third-party photos indexed, raw tokens in chat, AI vendor receiving out-of-scope transcripts, weak birth-date verification, fake DSAR completion, data resurrection, and KPIs incentivizing control bypass.
- Access target must enforce server-side checks on **case/subject/tenant/purpose**; Tier 1 sees minimal status, engineering uses correlation IDs, marketing lacks access to personal support tickets without an approved purpose.
- Account recovery/email changes must use risk-proportionate verification channels without pre-disclosing data or requesting OTPs/passwords.
- For raw logs, prefer request IDs and direct inspection inside authorized systems; if log export is needed, minimize data, use proper channels, and enforce retention.
- AI copilot uses only assessed data/purposes and vendors; server-side tool access bounds by actor, never letting ticket prompts elevate rights.
- Erasure requests must determine conditions/exceptions, derived data, vendors, and status; HTTP 200 on the primary DB does not prove full erasure.
- “Close fast” KPIs incentivize premature reporting; add metrics for negative tests, out-of-case access, files containing secrets, and pending rights tasks.
- Before opening a new tenant, fix cross-tenant bugs, permission scopes, verification, AI/vendor handling, retention, and rights workflows; activate only within qualified scope, with appropriate reviews and evidence.

</details>

## 26. Checklist for Data Handling in Support Operations

### A. Intake and Verification

- [ ] Requests classified by **support purpose**, not opening all data by default.
- [ ] Staff trained to spot indicators of **DSARs, privacy complaints, and security incidents**.
- [ ] Verification matches task, channel, identity, and representative authority.
- [ ] Never request passwords, OTPs, recovery codes, session tokens, or secrets.
- [ ] Workflows handle users who accidentally volunteer unneeded secrets/sensitive data.
- [ ] Special cases (representatives, children, schools, B2B tenants) have specific authority checks.

### B. Limiting Access and Data

- [ ] Support access binds **actor, role, ticket/case, subject, tenant, purpose, duration** where appropriate.
- [ ] APIs return only needed fields rather than relying on UI masking alone.
- [ ] Tested cross-user/tenant access, unassigned tickets, and expired-access sessions.
- [ ] Impersonation/break-glass bounded, authorized, audited, and reviewed.
- [ ] Queries/logs use correlation IDs before opening raw data; no bulk `SELECT`/exports needlessly.
- [ ] Exports checked for rows, columns, hidden sheets, metadata, access rights, and lifecycles.

### C. Channels and Escalations

- [ ] Email, chat, phone, and screen sharing have specific info-protection guidelines.
- [ ] Never forward full tickets/files to broad-access teams purely for convenience.
- [ ] Attachments, screenshots/logs, recordings, and transcripts inventoried and minimized.
- [ ] Download links and files carry proper permissions; signed URLs kept out of broad logs/chats.
- [ ] Replies go strictly to **verified right recipients**, exposing no third parties.
- [ ] When escalating to vendors/outsourcers, scope, location, contracts, and permissions assessed.

### D. AI and Out-of-Purpose Processing

- [ ] AI/chatbot/copilot tools assessed before receiving real data.
- [ ] Tickets/logs/profiles never pasted into unapproved AI or services.
- [ ] RAG/indexes/tools retrieve data strictly within real actor and tenant permissions.
- [ ] Defenses exist against prompt injection and actions steered by untrusted user content.
- [ ] Agents verify AI outputs instead of reporting tasks resolved from suggestions alone.
- [ ] Ticket data never reused for marketing, training, or staff evaluation outside assessed purposes.

### E. Lifecycle and Rights

- [ ] Tickets, attachments, chats, call recordings, logs, indexes, AI transcripts, and vendors have owners and clear retention/criteria.
- [ ] Rights workflows separate received/sent/acknowledged/completed/verified and exceptions.
- [ ] Data edits/erasures reconciled across related systems, not just primary DB.
- [ ] Retries, queues, and backup restores prevent stale data from resuming out-of-state use.
- [ ] Evidence stores only enough to account for actions, avoiding a second PII repository.

### F. Testing, Monitoring, and Decisions

- [ ] Synthetic test fixtures cover A/B, multi-tenant, vendor timeouts, and dummy-secret logs.
- [ ] APIs, storage, search, exports, and support tools covered by negative tests.
- [ ] KRI/KCI/KPI definitions specify scope, source, denominator, thresholds, and owners.
- [ ] Findings carry owners, fixes, re-tests, and block/limit decisions per authority.
- [ ] New support channels, vendors, AI, fields, purposes, or tenants trigger re-assessment.
- [ ] Backlog-reduction plans executed per applicable legal conditions and assessed scope.

## 27. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **Support data processing** | Staff/tools processing personal data to resolve a specific support inquiry |
| **Purpose limitation** | Using data strictly for defined purposes under appropriate conditions |
| **Need-to-know** | Only tasked staff may access necessary information |
| **Least privilege** | Granting only minimal actions/rights for role and task |
| **Case-scoped access** | Access bounded to case, subject, tenant, purpose, and time |
| **Authentication** | Verifying who is logging in/communicating via appropriate methods |
| **Authorization** | Determining what an authenticated person may do on which resources |
| **Representative verification** | Verifying authority to act for a data subject within specific scope |
| **Impersonation** | Staff emulating user access, requiring special controls |
| **Break-glass access** | Emergency access bounded, logged, and reviewed per authority |
| **DSAR** | Data subject rights request as provided by applicable law |
| **Privacy complaint** | Feedback/complaint regarding collection, use, sharing, or protection of data |
| **Incident indicator** | Signal potentially requiring security/privacy incident inspection |
| **DLP** | Tools/policies detecting and restricting sensitive/out-of-scope data |
| **Redaction** | Removing/obscuring info via proper methods; differs from display hiding alone |
| **Correlation ID** | Reference ID locating technical events without copying full logs |
| **Support transcript** | Chat/call records or exchange summaries, also requiring lifecycles |
| **AI copilot / RAG** | Assistive AI and context retrieval tools requiring purpose-scoped access protection |
| **Prompt injection** | Instructions hidden in untrusted content attempting to bypass rules |
| **Retention** | Duration/criteria keeping data per purpose, conditions, and obligations |
| **Data resurrection** | Stale data reappearing from caches, queues, or backups after edit/deletion/restriction |
| **KRI/KCI/KPI** | Risk / Control Effectiveness / Operational Performance indicators |
| **Evidence scope** | Exact scope verified by evidence, without extrapolating |

**Remember:** support work often requires understanding a person's problem, yet never requires collecting or copying **everything about that person**. A strong privacy workflow begins by **verifying the right person and purpose**, opening only **the exact case, tenant, fields, and timeframe**, using authorized tools/channels, routing rights requests or incidents properly, and **reconciling outcomes while closing the support data lifecycle**.

### Reference Guidance

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — framework for managing privacy risk and accountability in data operations.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — principles for object-level, action-level access control and testing.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — guidance on limiting sensitive data in logs and evidence.
- [OWASP API Security](https://owasp.org/www-project-api-security/) — API risks such as broken object-level authorization.
- [NIST AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework) — risk governance when integrating AI into support workflows.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — example of processing principles, rights, obligations, and accountability within applicable jurisdiction.

> **Application note:** this is training material on privacy-preserving support design and operations, **not legal advice**, an organization-wide identity verification standard, or compliance certification. Processing bases/conditions, roles, rights and exceptions, resolution timelines, retention/deletion criteria, call recording, workforce monitoring, and recipient obligations must be assessed under actual law, contracts, subject groups, and business operations. Never treat a passing test or a `CLOSED` ticket as proof all data copies, vendors, and requests were completely resolved.

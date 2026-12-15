# Preventing Disclosure to the Wrong Person

## 1. Why Can Handling Privacy Requests Cause Data Breaches?

When an individual requests access, a copy, rectification, erasure, restriction, or another right, the organization typically must **identify the requester, locate relevant data, cross-reference multiple sources, and send a response**. Every step carries a risk of disclosing personal data to **someone unauthorized to receive it**, even though the original intent is supporting rights.

For example, a learner requests a copy of their progress data. A support agent searches by name and accidentally exports the profile of a namesake learner. The system sends a file containing grades, email, support history, and personal inference labels to the exact email address the agent typed—yet **that is not the data subject**. Unprotected rights-fulfillment features can become large-scale leakage channels.

The lesson **Preventing Disclosure to the Wrong Person** belongs to the **Request Intake and Handling** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. It connects directly to privacy protection across the full data lifecycle: purpose and legal-basis definition, data minimization, transparency, Privacy by Design, data subject rights, sharing governance, retention, deletion, and privacy impact assessment.

**The goal is not to make exercising rights hard for users.** The goal is a workflow with **proportionate verification, accurate data retrieval, precise scope filtering, and delivery to the right person, through the right channel, at the right time**, verifiable and remediable when errors occur.

### Learning Outcomes

After this lesson, learners can:

1. Recognize different modes of wrong-person disclosure across rights request intake and handling.
2. Distinguish **identification**, **authentication**, **authority verification**, and **data access authorization**.
3. Choose requester verification proportionate to risk without demanding unreasonable documents or personal data.
4. Prevent mislinking profiles across accounts, devices, organizations, and individuals with similar names or emails.
5. Design retrieval, review, and delivery workflows with **access controls, redaction, and final recipient verification**.
6. Apply secure response methods across web portals, download links, email, or conditional channels.
7. Manage temporary files, tokens, caches, vendors, and working copies used during request fulfillment.
8. Design testing, monitoring, incident response, and impact assessments for a privacy rights system.

> **Legal Notice:** GDPR is used as a structured reference framework, notably Article 12(6) on confirming identity where reasonable doubts exist, Article 15(4) on rights and freedoms of others, Article 32 on security of processing, and Articles 33–34 on breach notification under applicable conditions. Vietnamese law and other jurisdictions have their own provisions, deadlines, rights, exceptions, and obligations. Do not treat these articles as universal law for all cases; implementations must rely on **currently effective legislation and concrete context**.

## 2. “Wrong Person” Is More Than Just Mistyping an Email

A request submitted via a user portal can still cause misdisclosure if the system retrieves the wrong records or grants wrong permissions. At least four layers—and multiple failure types—must be distinguished:

| Mismatch Type | Example | Primary Consequence |
| --- | --- | --- |
| **Wrong requester** | Impostor submits a request under another learner’s name | Organization discloses data to an unauthorized person |
| **Wrong extracted profile** | Learner A receives B’s export due to faulty legacy email mapping | Leaks another person’s data even when sent to the right requester |
| **Wrong delivery recipient** | Mis-typed email address or publicly accessible download link | Outsiders can download the data |
| **Wrong content inside right profile** | Group project file holds B and C’s data, unredacted in A’s DSAR file | Discloses third-party data inside A’s package |
| **Wrong representative authority** | Relative, teacher, or colleague requests on someone’s behalf without valid authority | Leaks data to an acquaintance lacking authorization |
| **Wrong organizational boundary** | Admin of School X downloads data belonging to School Y | Breaks multi-tenant isolation |
| **Wrong access duration** | Download link never expires or stays active after case closure | Past link holders retain ongoing access |
| **Wrong purpose or scope** | Support vendor uses DSAR export packages for marketing analytics | Unauthorized disclosure and secondary use |

In design, “recipient” encompasses **downloaders, viewers, accounts, organizations, services, systems, and partners**. Even a link emailed to the right address can be accessed by others without proper controls.

### 2.1. Why Rights-Fulfillment Data Carries Elevated Risk

An access-request response package can consolidate vast data in one place: account info, progress, instructor comments, contacts, support history, logs, inferred labels, marketing choices, sources, and recipients. If leaked, harm can far exceed exposure of a single isolated record.

Risk rises sharply when exports contain:

- Data of children or vulnerable individuals.
- Health, accessibility accommodation, or especially sensitive details.
- Financial/payment information within disclosable scope.
- Location history, behavioral logs, or inferred labels.
- Group files containing information about others.
- Internal IDs, tokens, or technical details susceptible to abuse.

**Human impact** must anchor design decisions, not merely byte counts or file numbers.

## 3. Four Core Principles to Prevent Wrong-Person Disclosure

A secure rights workflow rests on four pillars:

1. **Right subject and authority:** Know who is asking and whom they are authorized to represent.
2. **Right data and scope:** Retrieve only data linked to the verified subject; account for others’ rights and valid exceptions.
3. **Right recipient and channel:** Deliver data only to an authenticated, protected, controlled endpoint.
4. **Right lifecycle:** Access, links, tokens, working copies, and service accounts exist only as long as needed, backed by evidence and error recovery.

These principles must live **in the UI, backend, downstream systems, and support workflows**, not merely inside a staff checklist.

### 3.1. Security Does Not Replace Rights Fulfillment

Never solve leakage risks by **auto-rejecting every request**, forcing everyone to submit government IDs, or stalling indefinitely. Rights fulfillment and data security are dual obligations balanced under law. Verification steps require clear justification, criteria, and fallback paths for legitimate requesters.

### 3.2. Measure Both Over-Disclosure and False Rejections

A program tracking only “zero misdeliveries” can miss an unintended harm: rightful users failing to complete requests due to heavy verification hurdles. Measure **wrong-person disclosures** alongside **barriers to legitimate requesters**.

## 4. Threat Model Across Request Stages

~~~mermaid
flowchart LR
    A[Requester] --> B[Intake & identification]
    B --> C[Identity/authority verification]
    C --> D[Correct profile/data mapping]
    D --> E[Multi-source retrieval]
    E --> F[Content & third-party review]
    F --> G[Packaging & recipient check]
    G --> H[Secure channel distribution]
    H --> I[Revoke access, purge temp files]
    I --> J[Post-audit & accountability]
~~~

| Stage | Threat | Priority Control |
| --- | --- | --- |
| Intake | Impersonation, phishing, spoofed email | Verified channels; never trust display names |
| Verification | Attacker knows guessable personal details | Choose risk-proportionate evidence |
| Profile mapping | Duplicate names, shared emails, bad merges | Stable IDs and evidence-backed linkage |
| Retrieval | Unscoped tenant queries, faulty joins | Least privilege; subject/tenant predicates in queries |
| Review | Documents containing others’ data | Review, redaction, and exception assessment |
| Packaging | Mixing outputs of two cases, misnamed files | Case IDs, manifest checks, isolated staging |
| Distribution | Misdelivery, public links, leaked tokens | Recipient checks, link TTL, access control |
| Case closure | Files left in shared folders, unrevoked access | TTL, cleanup, session/token expiry |
| Post-audit | Unknown who downloaded or which version sent | Minimal audit trail, anomaly alerting |

Good design layers **independent checks**. Relying solely on a staff member glancing at a recipient name at the end is insufficient.

## 5. Distinguishing Identification, Authentication, Authority, and Authorization

Four concepts are often conflated:

| Concept | Question | Example |
| --- | --- | --- |
| **Identification** | Who does the requester claim to be? | “I am learner ID L102.” |
| **Authentication** | Is there reasonable proof the sender controls that identity/account? | Signing in with an accepted authentication mechanism. |
| **Authority** | Does this person have the right to act on another subject’s behalf? | Valid power of attorney or statutory representation. |
| **Authorization** | What data and actions may the authenticated person access? | Downloading only personal data tied to the verified case. |

### 5.1. Knowing a Student ID Does Not Prove Rights

Student IDs may be printed on cards, class rosters, or emails. Entering a matching name, birth date, and student ID does not guarantee entitlement to view records. Assess evidence quality, especially for sensitive data.

### 5.2. Valid Login Does Not Grant Another Person’s Rights

An instructor signed in to grade submissions cannot automatically request or download **a learner’s entire private dossier**. Role-based job access differs from authority to exercise data rights on someone’s behalf.

### 5.3. Authorized Representatives Have Bounded Scope

A representative may hold authority for certain activities without being entitled to view every private detail across all contexts. Examine the authorization instrument/conditions and the subject’s own rights, particularly for children or vulnerable individuals.

## 6. Risk-Proportionate Identity Verification

**More verification data does not automatically mean greater safety.** Demanding ID scans, biometrics, or home addresses for every request creates new risks and burdens rightful individuals.

Under **GDPR Article 12(6)**, where the controller has reasonable doubts concerning the identity of the natural person making a rights request, it may request **additional information necessary** to confirm identity. This is not a license to demand ID documents in every scenario.

### 6.1. Suggested Verification Matrix

| Situation | Risk | Options to Consider |
| --- | --- | --- |
| Logged-in user, freshly authenticated session, requesting routine profile info | Lower if session is trustworthy | Leverage current authentication and deliver inside portal |
| User emailing from an unlinked address or stating only a name | Impersonation risk | Verify control over known account/channel appropriately |
| Exporting health data or sensitive records | High impact if leaked | Proportionate step-up authentication and delivery checks |
| User lost old device or email | Hard to verify via legacy channel | Controlled recovery flow with multiple suitable signals |
| Representative acting for a child or another person | Wrong-authority risk | Verify identity and scoped representation grounds |
| System detects bursts of anomalous requests | Account takeover or abuse risk | Extra review, rate limits, anti-automation where appropriate |

This matrix does not mandate one universal auth method across all laws. Privacy, security, and product owners must weigh **sensitivity, submission context, session reliability, and feasibility for legitimate users**.

### 6.2. Caution with Email Verification

An email address appearing to match a file record is insufficient when:

- Display names are spoofed.
- The user’s email changed or was compromised.
- The address is a shared family or group inbox.
- Staff mistyped the address on record.
- Systems auto-fill an outdated address no longer controlled by the user.

For sensitive cases, bind delivery to an **authenticated channel** with proper destination confirmation rather than trusting an email string alone.

### 6.3. Never Request Passwords or Secrets via Support

Staff must never ask for login passwords, active OTPs, or recovery keys via email or chat. Verification must **prove identity without passing authentication secrets to staff**.

## 7. Representation Authority, Children, and Special Relationships

Acquaintances, relatives, teachers, or managers do not automatically possess authority to view someone’s full personal data.

### 7.1. Scenarios to Distinguish

- **Legal guardians/representatives** of a child within applicable statutory limits.
- **Authorized agents** with explicit scope and validity periods.
- **Technical support** tasked solely with account recovery.
- **Instructors** permitted to view academic data for teaching, not medical records by default.
- **Employers/training partners** holding distinct roles over portions of records.
- **Relatives listed as emergency contacts**, who carry no default entitlement to full data exports.

### 7.2. Authority Verification Workflow

1. Identify **who the data subject is** and **who submitted the request**.
2. Inspect the invoked relationship and governing document/conditions.
3. Verify the sender’s identity proportionately.
4. Determine the **scope of data/rights** the representative may request.
5. Consider independent privacy rights of the child/represented person and applicable limits.
6. Deliver only via a secure channel to the verified person.
7. Record minimal authority evidence with a retention schedule.

### 7.3. Expired Representation

Authorizations can expire or be revoked. Systems should never rely on a permanent `representative=true` flag; manage **expiry, scope, and active validity**. When authority changes, already-generated download links must also be reviewed or revoked if no longer valid.

## 8. Finding the Right Profile: Duplicate Names and Multiple Identifiers

One person’s records may span old emails, legacy accounts, device IDs, CRM codes, and partner IDs. Meanwhile, two different people may share **the same name, birth date, or family address**.

### 8.1. Never Use Display Name as Retrieval Key

Suppose a system contains:

| Learner | Display Name | Account ID | Email |
| --- | --- | --- | --- |
| A | Nguyen An | learner-102 | an.a@example.invalid |
| B | Nguyen An | learner-207 | an.b@example.invalid |

If staff search “Nguyen An” and export the first match, risk is high. A **verified subject reference** must anchor lookups; if sources lack a shared ID, use evidence-backed mappings.

### 8.2. Evidence-Backed Data Linkage

Profile linkage can rely on:

- Verified email change history.
- Audited account migration mappings.
- Provider ID links established during trusted integration flows.
- Account-control evidence rather than mere name matches.
- Extra verification steps for ambiguous cases.

A **high-probability** join is not enough when mismerging causes severe harm. Set confidence thresholds and route ambiguous cases to manual review instead of guessing.

### 8.3. Do Not Build Universal Surveillance Profiles Just to Answer Rights

Identity mapping should leverage existing necessary links under strict access controls. Building a “global tracking ID” stitching all user behavior together increases privacy risk. Design for **accurate retrieval** while **avoiding out-of-purpose data linking**.

## 9. Tenant Isolation and Access Control in Multi-Organization Systems

A learning platform may serve multiple schools, companies, or organizations. School A’s manager may handle learners within their authority, but must never look up School B’s data simply because rows share database tables.

### 9.1. Common Vulnerability

An export API accepts:

~~~text
GET /privacy/export?learner_id=102
~~~

If the backend checks only that the caller is logged in—without checking **account, tenant, representation authority, and request scope**—callers can swap IDs to pull others’ data. This is **Broken Object Level Authorization (BOLA/IDOR)**.

### 9.2. Secure Retrieval Principles

Enforce in the backend:

1. Session/request is properly authenticated.
2. Subject derives from verified state, never trusting raw client-supplied IDs.
3. Requester’s tenant and role match the target resource.
4. Specific representative authority checked if acting for another person.
5. Case scope defines which data categories may be queried.
6. All queries to adapters and providers enforce the same subject/tenant constraints.
7. Outputs undergo review prior to distribution.

### 9.3. Authorization Check Pseudocode

~~~text
function getPrivacyExport(request, case):
    requester = authenticate(request)

    if not case.isVerifiedFor(requester):
        return DENY

    if not case.hasApprovedSubjectBinding():
        return DENY

    if not case.authorizesRequestedScope(request):
        return DENY

    subject = case.verifiedSubjectReference
    tenant = case.verifiedTenantScope

    data = queryUsingLeastPrivilege(subject, tenant, case.scope)
    return sendToRestrictedReviewWorkspace(data)
~~~

This is an illustrative example, not production code. Beyond permission checks, systems still require third-party content review, valid restriction handling, and secure delivery checks.

### 9.4. Never Let Frontend Enforce Permissions

Hiding Learner B’s export button in the UI is insufficient. Backends, async jobs, download APIs, and storage layers must re-verify permissions. Any account can call endpoints directly bypassing frontend UI controls.

## 10. Binding Case – Subject – Scope – Recipient

Subtle bugs occur when rights systems store attributes loosely:

- Correct case ID.
- Subject ID correct in one step, altered later by a UI filter.
- Export file contains the right data under the wrong filename.
- Recipient email edited at the final step.
- Download link checks only possession of the URL.

To lower risk, treat **case, requester, data subject, approved scope, response version, and delivery destination** as a unified binding throughout the workflow.

### 10.1. Illustrative Control Data Model

~~~yaml
# Educational example, not a mandatory schema.
case_id: dsar-case-example-101
right_type: access
requester_ref: authenticated_requester_101
subject_ref: verified_subject_101
representative:
  status: none
verified_tenant_scope: tenant_example_alpha
approved_scope:
  - account_profile
  - learning_progress
recipient:
  type: authenticated_subject_portal
  subject_ref: verified_subject_101
package:
  manifest_status: pending_review
  third_party_redaction: pending_review
delivery:
  authorization_check: required_at_download
  expiry: policy_controlled
audit:
  purpose: rights_request_fulfilment
  retention: approved_schedule
~~~

`pending_review` values must be resolved before a package can move to releasable status. The `recipient` field must never be a free-text email string editable without re-verification.

### 10.2. Cross-Checks Prior to Release

An approval gate should compare:

- Post-verification request subject.
- Subject in metadata from every data source.
- Tenant and scope.
- Package/file ID and approved version.
- Final destination and recipient authentication mechanism.
- Redaction status, content inspection, and exceptions.
- Access expiry and cleanup schedule.

If any binding mismatches, **halt release** to investigate rather than picking “what looks closest.”

## 11. Multi-Source Data Collection Without Mixing Profiles

A rights request can pull from learning DBs, CRMs, support tickets, logs, analytics warehouses, email providers, and AI systems. Each source carries its own schema and identifiers.

~~~mermaid
flowchart TD
    A[Verified case] --> B[Identity/tenant binding]
    B --> C[Least-privilege DSAR orchestrator]
    C --> D[Account adapter]
    C --> E[Learning adapter]
    C --> F[Support/CRM adapter]
    C --> G[Analytics/AI adapter]
    C --> H[Processor adapter]
    D --> I[Per-case isolated staging]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J[Verify subject, tenant, sources & redaction]
    J --> K[Approved data package]
    K --> L[Authenticated, expiring delivery]
~~~

### 11.1. Adapters Must Know Their Boundaries

An adapter must never return every record sharing a display name. Outputs can carry review metadata:

~~~json
{
  "case_ref": "dsar-case-example-101",
  "source": "learning_progress",
  "verified_subject_ref": "learner_101",
  "tenant_ref": "tenant_example_alpha",
  "record_count": 2,
  "data": [
    {
      "lesson_code": "PRIVACY-INTRO",
      "progress": "completed"
    },
    {
      "lesson_code": "SECURITY-FOUNDATIONS",
      "progress": "in_progress"
    }
  ]
}
~~~

This is mock data. In real systems, metadata does not replace access control and content validation, especially where sources contain faulty IDs or manually entered values.

### 11.2. Isolating Cases

A shared staging folder across all requests risks:

- Case A’s outputs merging into Case B’s package.
- Older files with identical names overwriting newer files.
- Staff downloading the wrong ZIP archive.
- Retry jobs picking up stale output from a prior run.

Use **immutable case IDs, isolated storage paths, unambiguous package names, per-case permissions, and manifest checks**. Never rely solely on naming files after a user’s name.

## 12. Preventing Third-Party Data Leaks Inside Multi-Person Records

Identifying the right requester does not automatically validate disclosing everything in a record. A group project, instructor note, support email, or chat thread may contain personal data of **multiple people**.

### 12.1. Group Project Example

Learner A requests a copy of group assignment evaluations. The document contains:

- A’s grades, feedback, and participation notes.
- B’s email and phone number.
- Private feedback about C.
- Instructor operational details.

Sending the raw document may leak B and C’s data outside A’s rights. Redacting everything leaves A without meaningful access to their own data.

### 12.2. Part-by-Part Assessment

1. Identify personal data **relating to A**.
2. Identify other individuals’ data in the same context.
3. Assess the rights and freedoms of others alongside applicable legal exceptions.
4. Choose **extraction, redaction, or separation** approaches preserving useful content.
5. Check the processed copy via tooling and human review when needed.
6. Document limitation grounds to an accountable standard.

Under **GDPR Article 15(4)**, the right to obtain a copy shall not adversely affect the rights and freedoms of others. This rule **does not permit blanket automatic refusal** whenever mixed data appears; proportionate measures and applicable law must be evaluated.

### 12.3. Redaction Must Truly Remove Content from Exports

In PDFs, images, or electronic documents, drawing a black rectangle over text often leaves underlying text **copyable, searchable, or extractable**. Use true redaction tools and inspect text layers, metadata, comments, edit histories, and embedded attachments.

For CSV/JSON files, do not merely hide columns in the UI while leaving fields in the downloadable payload. For images, inspect metadata and masked regions. For high-risk exports, **inspect the final deliverable** exactly as a recipient opening, searching, and extracting it would.

## 13. Reviewing Sensitive Data and Dangerous Technical Fields

A personal data copy might inadvertently capture auth tokens, session cookies, API keys, passwords pasted into support notes, internal storage paths, or highly sensitive attributes.

### 13.1. Balancing Principle

Never strip content arbitrarily just because it looks unflattering to the organization, yet **never transmit live technical secrets over uncontrolled channels**. Assess whether fields fall within rights scope, what valid limits apply, and whether useful information can be delivered through safer representations.

### 13.2. Fields Requiring Special Inspection

| Content Type | Risk | Handling Direction |
| --- | --- | --- |
| Session tokens or password-reset links | Account takeover if leaked | Avoid logging initially; protect/invalidate tokens, assess disclosure scope |
| Passwords or secrets inside tickets | Account/system compromise | Treat as security incident; do not export raw by default |
| Health information | High privacy impact | Risk-proportionate step-up verification and delivery channel |
| Children’s data | Significant harm if exposed | Verify representative authority and suitable channel |
| Lists of others’ emails | Out-of-scope disclosure | Redact or split records |
| Addresses, location, activity logs | Can reveal private life | Deliver only to authorized recipients within scope |
| Vendor identifiers | Risk of cross-linking or secret exposure | Evaluate disclosable details and meaningful explanation |
| Investigation notes | May contain others’ data or legal exceptions | Review applicable statutory clauses; avoid blanket refusal |

### 13.3. Never Pad Packages with Extra Data “Just to Be Safe”

A reply about newsletter subscription status may only need status, preference history, and relevant processing metadata. Do not dump the entire marketing platform or other contacts. **Minimization at handoff** limits fallout from any misdelivery.

## 14. Delivering Data via a Self-Service Portal

A **self-service portal** can be a secure channel when engineered properly, though calling something a “portal” does not prove tight authorization.

### 14.1. Controls to Consider

- Users must **authenticate appropriately** for the sensitivity of data downloaded.
- Backend verifies **exact subject and case** when package creation is requested.
- Backend **re-checks permissions at download time**, not only at link creation.
- Packages are bound to the requester and approved scope.
- Changing case/file IDs must never expose another person’s package.
- Download sessions enforce timeouts, session protections, and suitable device policies.
- Download links never appear in pages or tools accessible to unauthorized parties.
- Packages expire and purge from staging on schedule.
- Action logs capture what is needed for investigation and accountability.

### 14.2. Separating Status Viewing from Data Downloading

A support agent may need to check **case progress** without needing to read the full response file containing sensitive data. Define separate permissions for:

- Viewing case status.
- Performing identity verification.
- Querying/compiling data.
- Reviewing redactions and exceptions.
- Approving packages.
- Delivering packages to subjects.
- Viewing logs and post-audits.

**Least privilege** mitigates risks from curious staff, compromised staff accounts, or operator mistakes.

## 15. Download Links, Tokens, and Access Expiry

Sending a download link is convenient, yet **links can be forwarded, screenshotted, or recorded in logs, browser histories, and analytics tools**.

### 15.1. Is the Link the Sole “Key”?

A URL containing an unguessable random token reduces guessing risk, but if **anyone holding the link can download**, the link becomes a **bearer credential**. Depending on sensitivity, bind links to an **authenticated user/case, scope, expiry window, download limit, or extra confirmation**.

### 15.2. Illustrative Technical Safeguards

| Measure | Purpose | Caveat |
| --- | --- | --- |
| HTTPS/TLS | Protects data in transit | Does not stop sending the right file to the wrong recipient |
| Unguessable token | Reduces link-guessing | Does not replace verification and authorization |
| Expiring link | Shrinks exposure window | Links can still leak before expiration |
| Backend auth checks | Prevents IDOR/BOLA | Never enforce solely on frontend |
| One-time or capped links | Limits reuse where suitable | Requires handling failed downloads and UX gracefully |
| Link revocation | Cuts off access upon detecting errors | Must take effect across storage, CDN, and caches |
| Encrypted packages | Limits risk if file is forwarded | Passwords/keys must travel over an independent appropriate channel |
| Package TTL | Reduces lingering data copies | Avoid unmanaged temporary backups |

### 15.3. Keep Tokens Out of Observability Pipelines

Never send full download URLs containing tokens into analytics, crash reporting, HTTP referrers, standard logs, or broad tickets. Never attach full download URLs to a “user downloaded” telemetry event.

### 15.4. Test Revocation Workflows in Advance

If a link is misdelivered, teams must know **where revocation happens**, how fast it propagates, and whether caches/CDNs keep serving the object. Never claim “revoked” after toggling a UI flag while the underlying storage object stays publicly downloadable.

## 16. Delivering Data via Email and Other Channels

Email is convenient yet error-prone due to autocomplete, forwarding, shared mailboxes, stale addresses, or compromised accounts/devices.

### 16.1. Models to Consider

- Send a **readiness notification** prompting the user to log into a secure portal to download.
- Send an **encrypted file** over an approved channel while transmitting decryption credentials via an appropriate independent channel.
- Use an **authenticated, expiring document-exchange service** if portal capabilities are unavailable.
- Send directly only in scenarios assessed as acceptable risk under valid legal and technical conditions.

**No channel is 100% secure.** Evaluate sensitivity, user accessibility, recipient control, and exposure risk.

### 16.2. Checking Addresses Means More Than Reading a String

If an email differs from the verified address on file, do not use it automatically simply because a requester typed it in a form. Verify destination control based on risk.

Check:

1. Is the address reliably linked to the verified person?
2. Is it personal email, corporate email administered by another organization, or a shared inbox?
3. Did the sender intentionally choose this channel?
4. Does the payload include third-party data or highly sensitive details?
5. Is a lower-risk secure portal option available?

### 16.3. Watch Out for CC, BCC, and Group Chats

Support requests often circulate in multi-recipient email threads. Replying with an export attachment to the thread can expose data to everyone copied. **Separate status communication channels** from **personal data delivery channels**, and avoid auto-replying all.

Never drop DSAR packages into broad group chats or shared folders without verified access controls and revocation.

## 17. Response Packages and Pre-Delivery Checks

A properly built package can still be misdelivered if **filenames, case IDs, or attachments** get mixed up. Enforce finished-package inspection.

### 17.1. Internal Manifest

~~~yaml
# Illustrative internal manifest; do not send raw to users if it holds unneeded secrets.
package_id: pkg_example_101_v2
case_id: dsar_case_101
subject_ref: learner_101
requester_ref: requester_101
tenant_ref: school_alpha
version: 2
datasets:
  - account_profile
  - learning_progress
review:
  third_party_content: checked
  sensitive_data_scope: checked
  exceptions: documented_if_any
  intended_recipient: verified_requester_101
  approval: required_before_release
delivery:
  method: authenticated_portal
  authorization_at_download: required
  expiry: defined_by_policy
~~~

**Meaning:** Every source inside the package must match the verified subject and tenant, and the intended recipient is locked to verification results. Never assume a filename reading “A” guarantees the contents belong exclusively to A.

### 17.2. Four-Eyes Review for High-Risk Cases

An independent second reviewer helps when:

- The package holds health, children’s, or especially sensitive data.
- Data is stitched across multiple systems with complex identity mapping.
- Third-party content requires redaction.
- Multiple namesakes, shared emails, or complex representation exist.
- Large record exports or non-standard delivery channels are used.

**Not every simple request** requires two manual signatures. Apply controls proportionate to risk and automate machine-verifiable binding checks where possible.

### 17.3. Reducing Manual Human Error

An agent downloading three files all named `response.zip` into Downloads and attaching the first one causes incidents. Tools should **disallow arbitrary local file selection**, instead pulling the exact approved package ID from staging bound to the verified recipient.

## 18. Two-Stage Workflow Design: Preparation and Release

Never combine **broad data gathering** and **immediate delivery to the user** in one unchecked automated step.

### 18.1. Preparation Stage

- Verify subject and scope.
- Query from least-privilege sources.
- Assemble data in per-case isolated staging.
- Handle third-party records, secrets, and exceptions.
- Reconcile source completeness and accuracy.
- Generate manifest and response version.

### 18.2. Release Stage

- Verify required approvals.
- Re-check **case – subject – recipient – scope**.
- Provision authenticated, time-limited delivery.
- Send minimal notification without attaching sensitive content unnecessarily.
- Log delivery event without copying full data into logs.
- Revoke and purge temporary files upon completion.

### 18.3. When to Automate?

A simple data export for a logged-in account can be automated if **right subject, right data, no third-party overlap, and right channel** are programmatically verified. Complex cases demand human review. The goal is **safety and timely rights fulfillment**, not maximizing manual friction.

## 19. Handling Asynchronous Requests and Changing State

DSAR retrieval across systems takes time. Meanwhile:

- Users change emails or accounts.
- Representatives have authority revoked.
- Cases get reassigned to new staff.
- Packages undergo multiple versions.
- Vendors return data late.
- Access rights or request scope change.
- Stale jobs finish after case closure.

### 19.1. Preventing Stale Results from Overwriting Newer Versions

Every package needs **case ID, version, and release state**. Late jobs delivering Version 1 must never overwrite reviewed Version 2 packages; retries must never resend links or emails after a package is revoked.

### 19.2. Checking Permissions at Delivery Time

If an agent held valid authority initially that expires before download, the system must re-evaluate under applicable rules. **Permission at request creation does not guarantee perpetual permission for a download link**.

### 19.3. Avoiding TOCTOU

**Time-of-check to time-of-use (TOCTOU)** is the gap between checking a condition and acting on it. Example: recipient is verified at package creation, then an operator edits the recipient address right before dispatch. Version critical fields and re-validate immediately prior to dispatch/download.

## 20. Managing Temp Files, Caches, Logs, and Backups

Wrong-person disclosure can happen before the user ever receives a reply: temp files holding multiple learners’ data placed in a shared drive, or exports automatically dumped into widely readable logs.

### 20.1. Locations Requiring Control

| Location | Risk | Control |
| --- | --- | --- |
| Staff workstation | Files left in Downloads or shared drives | Limit local downloads, TTL/cleanup, device management |
| Backend staging | Object permission bugs or filename collisions | Case isolation, narrow permissions, encryption |
| Object storage | Public buckets or overly permissive presigned URLs | Access control, expiry, auth at appropriate layer |
| Processing queues | Payloads with raw data, stuck messages | Minimal metadata, restricted permissions, TTL |
| Email/chat | Misdelivery, forwarding, broad history | Secure delivery channel; avoid excess attachments |
| Logs/APM | Logging response bodies, tokens, or links | Source redaction, metadata allowlists |
| CDN/cache | Files still served after revocation | Cache control, purging, revocation testing |
| Backups | Temp exports unintentionally backed up | Separate backup/retention scope, safe cleanup and restore |
| Vendors | Files lingering in vendor tickets or storage | Contracts, support workflows, deletion, and evidence |

### 20.2. Minimal Evidence Retention Principle

Log **who handled, which case, which version delivered, when, status, and confirmation**, without archiving complete DSAR packages forever “just in case of audit.”

Audit logs can themselves constitute personal data requiring their own purpose, permissions, retention, and protection.

### 20.3. Backup Restores Must Not Re-Expose Old Links

Restoring a system must never resurrect expired download tokens, revoked permissions, or stale packages. Test restores and ensure logic reads the **current authoritative state**.

## 21. Vendors, Processors, and Partners: Preventing Chain Leakage

Privacy teams may ask email, analytics, LMS, or AI vendors to retrieve data. Sending a **learner’s entire profile** to a vendor that only needs a subject reference creates unnecessary exposure.

### 21.1. Determining Roles

- **Controller:** responsible for determining processing purposes/conditions and rights mechanisms under applicable law.
- **Processor:** processes on instructions and corresponding obligations, assisting with data retrieval when needed.
- **Subprocessor:** authorized sub-processor bound by relevant terms.
- **Independent controller:** determines its own purposes/means within its scope; holds independent duties requiring coordination/explanation.

Never rely solely on the word “vendor” to decide who gets access to what.

### 21.2. Requests Sent to Vendors

Support tickets sent to processors should carry **case reference, subject/vendor reference, system, data categories to retrieve, and secure reply channel**; never attach passport scans or full profiles by default.

### 21.3. Contractual and Operational Controls

Key clauses and practices:

- Verify controller representatives before accepting instructions.
- Reconcile subject ID and tenant cleanly.
- Restrict vendor staff allowed to view data.
- Encrypted or authenticated data return channels.
- Internal SLAs enabling the controller to meet statutory deadlines.
- Prohibition on unauthorized secondary use of DSAR data.
- Governance of subprocessors, copies, logs, and temp-file deletion.
- Notification/coordination if the vendor discovers misdelivery.
- Control test results and execution evidence.

A good contract never replaces **testing APIs, permissions, payloads, and staff workflows**.

## 22. Multi-Channel Requests and Social Engineering Risks

Malicious actors exploit urgency, sympathy, or support procedures to obtain others’ data—posing as parents, lawyers, school directors, or “emergency contacts.”

### 22.1. Signals to Watch

- Request to send data to an email differing from the verified account, paired with urgency.
- Demand to bypass verification or use uncontrolled links.
- Requester knows many personal facts without proof of account control.
- Messages impersonating senior staff or authorities.
- Account recently altered recovery methods and immediately requests data export.
- Bulk requests about many individuals from one source or unusual channel.

Do not presume every anomaly is fraud; legitimate users lose access, move, or need help. Apply **safe fallback flows and human review**.

### 22.2. Controlled Support Reply Template

> “To protect personal information, we must verify the data subject or representative authority before providing copies. Please complete verification via our secure support channel. We will only ask for information necessary for verification.”

Never reply by revealing extra personal data to confirm identity, such as “Are you the person taking Class X with medical condition Y?” over an unverified channel.

### 22.3. Requests from Authority Figures

Orders from executives or major partners never override processing conditions. Verify authority and applicable law; formal legal or regulatory demands follow their dedicated legal workflow rather than being treated as ordinary data subject access requests.

## 23. Rights Deadlines and Security Must Be Tracked Together

Organizations must not use security as an excuse to stall indefinitely. Conversely, deadline pressure must never cause staff to send unverified data packages.

### 23.1. GDPR Example

GDPR Article 12(3) requires controllers to provide information on action taken **without undue delay and within one month of receipt**, with conditional extensions for complex or numerous requests. Article 12(6) covers requesting necessary additional information when reasonable doubts exist about identity.

Never reduce these rules to: “if two days remain until deadline, send data right away.” Use milestone tracking, early alerts, and tiered prioritization to stay both timely and safe. Do not assume GDPR’s one-month period is the statutory deadline in Vietnam.

### 23.2. Setting Internal SLAs

Internal milestones can track:

- Intake and triage time.
- Verification routing time.
- Data-source discovery time.
- Redaction and exception review time.
- Vendor response time.
- Delivery-channel verification time.
- Error handling and escalation time.

Internal targets must serve real statutory deadlines; never create incentives to “close tickets inside SLA” before data is actually safely delivered.

## 24. Technical Testing: Right Person, Right Data, Right Permission

Tests must prove from the backend that unauthorized users **cannot** read or download another’s data, even if they know IDs, URLs, or filenames.

### 24.1. Technical Test Suite

| Test Case | Test Action | Expected Outcome |
| --- | --- | --- |
| **Cross-user export** | A attempts to fetch B’s case/package | Denied; no data or sensitive existence leaked |
| **Cross-tenant export** | School A admin uses School B IDs | Blocked at backend and adapters |
| **Recipient tampering** | Client swaps recipient email in final request | Requires workflow verification/auth; never sent arbitrarily |
| **Expired link** | Use link past expiry | Download blocked |
| **Revoked link** | Use freshly revoked link | Blocked including across caches/CDNs |
| **Logout/session switch** | A logs out, B logs in and uses A’s link | Denied access to A’s data |
| **Case version mismatch** | Late job outputs older package version | Cannot release over approved version |
| **Duplicate job** | Retry package-creation event | No duplicate or wrong package sent |
| **ID collision** | Namesakes or shared family emails | Profiles never auto-merged |
| **Representative expiry** | Authority expires prior to download | Current active permissions enforced |
| **Third-party content** | Group work holding B/C data | Protected beyond permitted scope |
| **PDF redaction** | Attempt copying/searching text under black boxes | Masked content is unrecoverable |
| **Vendor return** | Vendor sends cross-tenant data | Detected and quarantined |
| **Link in logs** | Inspect logs and HTTP referrers | No tokens or sensitive URLs exposed |

### 24.2. Test Data Must Be Safe

Use **synthetic/mock data** to simulate namesakes, multi-tenant records, stale emails, and group files. Never copy real user data into QA environments just to test misdelivery bugs.

### 24.3. Property-Based Testing Instead of Only “Happy Paths”

Useful invariants:

~~~text
For every delivered package:
    package.subject == verified_case.subject
    package.tenant == verified_case.tenant_scope
    recipient.authorized_for(verified_case, package)
    package.version == approved_version
    package.third_party_review == complete
    download.authorization_check == passed
    download.not_expired == true
~~~

Whenever an invariant fails, **halt release** and log enough context to investigate without dumping payload data.

## 25. Operational Monitoring and Drift Indicators

Systems need visibility into post-deployment anomalies.

| Metric | Signal to Watch | Caveat |
| --- | --- | --- |
| Denied downloads for subject/tenant mismatch | Possible attack or mapping bug | Do not log package contents |
| Cases requiring step-up verification | Measures impersonation risk | Never equate directly with fraud |
| Vendor identifier mismatch rate | Data mapping quality | Check migration/ID change bugs |
| Packages revoked | Handoff reliability risk | Investigate root causes, not just counts |
| Links surviving past TTL | Persistent access risk | Inspect storage/CDN and caches |
| Redaction defects | Exports exposing others’ data | Improve review and redaction tooling |
| Staging file lifespan | Excessive lingering copies | Enforce policy-driven TTLs |
| On-time response rate | Ensures rights are fulfilled | Track alongside quality and safety |
| Legitimate users failing verification | Rights barrier | Improve fallback channels |
| Misdelivery / wrong-recipient incidents | Actual impact | Report and remediate per workflow |

Never build DSAR monitoring by warehousing full personal contents of every request inside new analytics tables. Use minimal, aggregated metadata and need-to-know case access.

## 26. Incident Response When Data Was Sent to the Wrong Person

Even with controls, mistakes happen. Response must prioritize **limiting harm, preserving necessary evidence, and fulfilling notification duties**.

### 26.1. Response Flow

~~~mermaid
flowchart TD
    A[Suspected or detected misdelivery] --> B[Stop further distribution & preserve needed traces]
    B --> C[Revoke links, lock permissions, restrict files if possible]
    C --> D[Identify exposed data, affected subjects & recipients]
    D --> E[Assess actual access, sensitivity & impact]
    E --> F[Coordinate privacy, security, legal & recipients]
    F --> G[Assess notification obligations under law/contracts]
    G --> H[Fix mapping, permissions, workflows & tooling]
    H --> I[Post-mortem & regression tests]
~~~

### 26.2. Immediate Questions to Ask

- Which package was sent and **what data categories** did it contain?
- Who is the unintended recipient, and could they have opened, downloaded, or forwarded it?
- Are links still active or objects reachable via another path?
- Is children’s, health, financial, or especially sensitive data involved?
- How many individuals are affected?
- Did data appear in email threads, chat, caches, or logs?
- Which vendors hold copies?
- Should the unintended recipient be contacted to request cessation/deletion appropriately?
- Which regulatory or individual notification duties are triggered under applicable frameworks?
- What process fixes prevent recurrence?

### 26.3. Never Claim Full Containment Without Evidence

Revoking a link stops **future downloads**, but cannot prove the wrong recipient did not download or copy the file beforehand. Distinguish “link disabled,” “zero download logs observed,” and “no possibility data was accessed”—those are very different claims.

### 26.4. Notification Obligations

GDPR Articles 33 and 34 set specific conditions and timelines for notifying **personal data breaches** to supervisory authorities and data subjects. Not every incident triggers identical reporting, yet misdelivery must never be brushed off as a “minor support typo” bypassing assessment. Vietnamese and other applicable laws must be checked independently.

## 27. Children’s, Vulnerable Individuals’, and Highly Sensitive Data

For young learners, disability accommodations, health records, abuse histories, or content causing severe harm if exposed, misdelivery carries far heavier impact than routine progress logs.

### 27.1. Risk-Adjusted Extra Controls

- Context-specific verification of representative authority.
- Never assume “any parent can view all data.”
- Screen mixed third-party records, sensitive notes, and group files.
- Minimize details in status alerts so sensitive topics are not inadvertently revealed.
- Use appropriately strengthened authenticated delivery channels.
- Consider independent pre-release review.
- Tighten access durations, temp copies, and download logs.
- Support individuals lacking tech skills or normal account access.

### 27.2. Family Relationships and Children’s Rights

Parents may carry care responsibilities while access rights still depend on law, age, service context, and the child’s best interests. Never configure systems to blindly send all learner account data to a parent’s email regardless of age or data type.

### 27.3. Separating Operational Info from Clinical Records

Class organizers may need to know a learner needs captions, accessibility support, or extra exam time—without needing raw medical records. When answering requests, clarify who the data subject is and who is authorized to receive **details**.

## 28. Privacy by Design: Preventing Leaks at the Architecture Level

Privacy by Design is about more than encryption. It means engineering rights workflows so **misdelivery is hard even when staff make mistakes**, while genuine users can still exercise rights smoothly.

### 28.1. Implementation Principles

1. **Minimal collection:** Do not retain unneeded data; less sensitive data shrinks error impact.
2. **Purpose limitation:** Use data inside rights workflows strictly for valid purposes.
3. **Strong identity binding:** Bind cases to verified subjects and representation scopes.
4. **Least privilege:** Each role views only what its task requires.
5. **Defense in depth:** Enforce checks at intake, retrieval, review, and download.
6. **Default deny for mismatches:** Whenever subject/tenant/recipient bindings fail, block release.
7. **Secure-by-default delivery:** Never default to unauthenticated public download links.
8. **Short-lived copies:** Enforce expiry and cleanup across staging, links, and exports.
9. **Auditability:** Maintain accountability without retaining excessive sensitive data.
10. **Usability:** Legitimate rights-holders always have a practical verification and delivery path.

### 28.2. Independent Control Layers

For example, a system can combine:

- Case-level authorization check before retrieval.
- Subject/tenant-scoped adapters.
- Manifest matching contents and metadata.
- Third-party content review.
- Recipient verification and release approval.
- Re-verification at download time.
- TTL and revocation.
- Error monitoring and incident response.

If one layer slips, remaining layers prevent disclosure. Never provide an uncontrolled “override button” to all staff just for speed.

## 29. Privacy Impact Assessment (PIA/DPIA) for Rights Systems

A DSAR system centralizes data from many sources, creating **surveillance and leakage potential exceeding individual source systems**. Screen for PIA/DPIA under workflow rules and applicable law, especially for sensitive data, children, or large scale.

### 29.1. Sample Risk Register

| Activity | Potential Harm | Mitigation |
| --- | --- | --- |
| Searching profiles by similar name | Wrong-person disclosure of grades/private life | Verify subject ID and evidence-backed mapping |
| Auto-merging across multiple systems | Conflating two individuals’ personal data | Linkage verification and human review for ambiguity |
| Multi-tenant export via shared admin | Cross-organization data leak | Tenant isolation and least privilege |
| Sending via auto-filled email | Wrong address or shared inbox | Authenticated portal or destination confirmation |
| PDFs masked with black boxes | Hidden text remains extractable | True redaction and output file testing |
| Non-expiring download links | Long-term unauthorized access | Proper tokens, auth, TTL, revocation |
| Vendor secondary use of DSAR exports | Uncontrolled purpose creep | DPAs, minimal payloads, recipient coordination |
| Unpurged centralized staging | Creates a new sensitive honey pot | TTL, permissions, encryption, cleanup monitoring |
| Excessive verification | Unnecessary ID/biometric collection | Risk-proportionate models and alternatives |
| Delaying rights out of fear | Eligible users blocked from rights | SLAs, escalation, safe fallback options |

A sound PIA/DPIA documents **purpose, legal grounds/conditions, data, stakeholders, real individual risks, less intrusive options, safeguards, residual risk, owner, and evidence**. The table above is educational material, not a substitute for concrete assessments.

## 30. End-to-End Case Study: Misdelivered Learning Export

### 30.1. Fictional Context

The **EduFlow** platform serves two schools, Alpha and Beta. Two learners share the name “Tran Minh”:

- **Minh A** belongs to Alpha, learner ID AL-104, email verified on Alpha’s account.
- **Minh B** belongs to Beta, learner ID BE-209, with a similar name and enrolled in a public course.

Minh A requests a data copy. Support searches by name, exports progress and support records, and encounters a duplicate match. A legacy tool names the file `TranMinh_export.zip`. Support downloads it to a personal laptop and emails an object-storage link to User A.

The package contains part of Minh B’s grades and a group assignment exposing other learners’ emails. The object-storage link requires no login and has no expiration.

### 30.2. Failures to Spot

| Step | Defect | Why Dangerous |
| --- | --- | --- |
| Search | Searched by name instead of verified subject | Two learners can be confused |
| Retrieval | Missing tenant constraint | Beta data leaked into Alpha |
| File naming | Generic filename | Easy to mis-attach or overwrite |
| Review | No third-party check | Exposed peers’ emails |
| Handoff | Unauthenticated, non-expiring link | Freely forwardable / persistent access |
| Staging | Stored on staff laptop | Uncontrolled local copy |
| Audit | Recorded only “email sent” | Cannot tell which data went to whom |

### 30.3. Redesigned Workflow

~~~mermaid
flowchart TD
    A[Minh A submits request] --> B[Verify Alpha account]
    B --> C[Lock case to subject AL-104 & tenant Alpha]
    C --> D[Retrieve via tenant-scoped adapters]
    D --> E[Isolated staging with per-case manifest]
    E --> F[Review Minh A data & third-party content]
    F --> G[Validate approved package version]
    G --> H[Notify Minh A via verified channel]
    H --> I[Minh A signs in to download under restricted auth]
    I --> J[Link expires, purge temp copies, post-audit]
~~~

### 30.4. Actions If the Incident Already Occurred

- Immediately revoke the link and verify no alternate object-storage paths remain open.
- Identify exact file/version sent and which records belonged to Minh B or others.
- Inspect access logs to check whether the link was opened/downloaded; never claim nobody accessed it without evidence.
- Check whether copies sit in email threads, personal laptops, backups, CDNs, or vendors.
- Coordinate privacy, security, and legal teams to assess notification duties and protective steps for affected individuals.
- Redesign lookup keys, tenant isolation, redaction review, portal delivery, and TTLs.
- Record minimal evidence and add regression tests for namesakes and multi-tenancy.

### 30.5. Case Takeaway

A **correct email address** cannot save a package holding the **wrong subject’s data**. A package holding the **right data** is still unsafe if the link lets an **unauthorized person** download it. You must verify **both the data and the recipient**.

## 31. Mini Case: Parent Requesting Full Child Records

A parent requests downloading all chat history, lessons, and support notes for a child on an education platform. The parent account is linked to view class schedules, with no configuration granting full record downloads.

### 31.1. Mandatory Questions

- How old is the child and which law applies?
- How was the guardian/representative relationship verified?
- Do existing parent permissions cover only schedule viewing or exercising data rights on the child’s behalf?
- Which data categories carry independent privacy rights for the child?
- Do documents include data of teachers, classmates, or third parties?
- What valid restrictions or exceptions apply?
- Which delivery channel and download controls match the risk?

### 31.2. Two Opposite Mistakes

**Mistake A:** Assuming a linked parent account automatically entitles viewing every record of the child, including sensitive items.

**Mistake B:** Rejecting every request from guardians despite valid authority and statutory permission.

Implement **authority verification, scope evaluation, and context-aware rights protection**. Systems should never decide across all data types using a simplistic `parent=true` flag.

## 32. Mini Case: User Changed Email and Lost Access

A learner changed email after graduation. They request a data copy from their new address, while CRM and email-provider records still link to the old address.

### 32.1. Risks

- Sending the link to the old email no longer controlled by the user.
- Blindly trusting the new address without verification, enabling impersonation.
- Searching only by the new email and missing older records.
- Merging profiles solely on matching full name and birth date.
- Staff replying “no data found” due to incomplete source queries.

### 32.2. Handling Design

- Provide a secure, proportionate identity recovery/verification path.
- Confirm the original account through suitable evidence.
- Check verified email change history and evidence-backed links.
- Anchor the case to a stable subject reference rather than mutable current email.
- Deliver via a channel the user controls post-verification.
- Where linkage to a source lacks confidence, quarantine for review instead of guessing.
- Communicate status and steps truthfully within statutory timelines.

Takeaway: **accessing an old mailbox** and **being the data subject** are not always identical; workflows must address both without erecting unreasonable barriers.

## 33. Pre-Release Checklist for Data Packages

### A. Request and Identity

- [ ] Request classified to applicable rights under governing law.
- [ ] Requester verified proportionately to data sensitivity.
- [ ] Where acting for another, representative authority verified within scope.
- [ ] No excessive documents, passwords, OTPs, or unneeded info collected.
- [ ] Trusted subject ID and tenant determined.
- [ ] Display name or unverified email never used as sole lookup key.
- [ ] Case has clear owner and processing deadlines.

### B. Data Discovery and Preparation

- [ ] Required sources checked against data inventory.
- [ ] Adapters/queries enforce subject and tenant checks on backend.
- [ ] Vendor outputs reconciled for identity and scope.
- [ ] No mixing across cases or job versions.
- [ ] Third-party data checked.
- [ ] Sensitive fields, secrets, and valid exceptions handled via workflow.
- [ ] Redaction verified on final output files.
- [ ] Package manifest/metadata matches case and subject.
- [ ] Package resides in staging with proper permissions and TTL.

### C. Delivery to Recipient

- [ ] Final recipient verified via evidence-backed mechanism.
- [ ] Delivery channel security matches risk level.
- [ ] Backend re-checks authorization at actual download time.
- [ ] No public unauthenticated links without proper limits.
- [ ] Tokens/URLs excluded from logs, referrers, analytics, and support tools.
- [ ] Links expire, can be revoked when needed, and revocation is tested.
- [ ] Exact package version and recipient confirmed right before release.
- [ ] Sensitive packages never sent into multi-recipient email threads or group chats.
- [ ] Delivery status logged alongside user support path for follow-up.

### D. Post-Completion

- [ ] Permissions and links revoked/expired per policy.
- [ ] Staging, Downloads, queues, and controllable temp copies purged.
- [ ] Minimal audit retained without storing full data beyond schedule.
- [ ] Vendors and processors checked for lingering copies.
- [ ] Anomaly alerting enabled for suspicious access.
- [ ] Incident response screened if any wrong-person disclosure occurred.
- [ ] Remediation owner and regression tests assigned.

## 34. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| “Sending to the requester’s email is safe enough.” | Packages may hold third-party data, or the email may be compromised/managed by others. |
| “Logged-in users can download any case.” | Backend must enforce subject, tenant, scope, and permissions. |
| “Knowing full name and birth date completes verification.” | Easily known/guessed facts require risk review and trusted sources. |
| “Parents can see all child data in every context.” | Must evaluate age, authority, and statutory limits. |
| “Instructors view grades so they can get full DSARs.” | Job permissions differ from acting as subject representative. |
| “If data sits at a vendor, no checks are needed.” | Must coordinate roles, retrieval, and secure handoff. |
| “Black boxes over PDF text block extraction.” | True redaction and final-file inspection are mandatory. |
| “Unguessable links are safe forever.” | Links can be forwarded; limits and revocation are needed. |
| “One UI check is enough.” | Backend, adapters, and download endpoints must re-check. |
| “To be certain, demand ID scans from everyone.” | Over-verification adds risk and blocks legitimate rights. |
| “Right filename means right person.” | Names collide and contents can be mixed. |
| “Disabling the link proves nobody got the data.” | Files may have been downloaded before revocation. |
| “Manual review is always safer than automation.” | Manual copy/paste introduces errors; combine automated bindings with risk-based review. |
| “A rights request allows exporting company-wide data.” | Retrieve only data within verified, necessary scope. |
| “Only outgoing files matter; staging doesn’t.” | Staging, logs, queues, and laptops are prime leak points. |
| “Tighter security lets us reject every request.” | Data security and accessible rights fulfillment are dual legal duties. |
| “One misdelivery isn’t a data breach.” | Assess incident nature, impact, and statutory reporting duties. |
| “Keeping exports forever is great audit proof.” | Evidence must be minimal, purpose-bound, and retained on schedule. |

## 35. Self-Check Questions

**Question 1.** Two learners share a name, and staff export the first search hit. Which control is missing?

**Hint:** Verified subject ID and evidence-backed profile linkage; never use display name as sole key.

**Question 2.** A logged-in user alters a query parameter to download someone else’s package. What bug is this?

**Hint:** Missing object-level authorization (IDOR/BOLA); enforce authorization bindings on backend and download endpoints.

**Question 3.** Why is checking the recipient email at package creation insufficient?

**Hint:** Recipient, authority, or package version can change between check and send; re-check at delivery time.

**Question 4.** Under GDPR Article 12(6), when can extra info be requested to confirm identity?

**Hint:** When reasonable doubts exist about identity; extra info must be necessary. Never demand ID scans by default for all cases.

**Question 5.** A PDF masks classmates’ data with black rectangles, yet highlighting and copying still extracts the text. Did redaction succeed?

**Hint:** No. Content must be removed from the file’s data layer and verified on the finished export.

**Question 6.** If a download link uses only an unguessable token without login or expiry, what risks remain?

**Hint:** Anyone holding the link can forward it; tokens leak via logs/referrers. Enforce auth checks, TTLs, and revocation.

**Question 7.** A parent has a linked account to view a child’s timetable. Can they automatically download all private chats of the child?

**Hint:** No. Evaluate representative authority, age, scope, and the child’s privacy rights under applicable law.

**Question 8.** Why should you avoid sending a full DSAR package to a vendor just to ask whether they hold data on a learner?

**Hint:** Causes excessive sharing; send only necessary identifiers/references over a protected channel.

**Question 9.** After revoking a misdelivered link, can the organization claim with certainty no data was exposed?

**Hint:** Not without evidence. The link may have been opened, downloaded, or copied prior to revocation.

**Question 10.** A user lost their old email and requests data access. Should the request be denied because they cannot log in?

**Hint:** Not by default. Provide a proportionate recovery/verification flow and secure alternative delivery channel.

**Question 11.** In a multi-tenant system, School A’s admin sees School B learners’ names in the export API. Is this only a UI bug?

**Hint:** No. It is a backend, query/adapter, and tenant-isolation failure requiring end-to-end enforcement.

**Question 12.** Why does keeping a centralized archive of all DSAR packages for years increase risk?

**Hint:** Creates a highly sensitive data concentration and extra copies; use temporary staging, strict permissions, and proper retention schedules.

## 36. Case Exercise: Designing a “Zero-Misdelivery” Workflow

**Context:** Training platform **LearnSafe** serves three organizations, with namesake learners, shared family emails, child learners, and accessibility records. Data spans account, progress, CRM, support, analytics, logs, email service, and backups. Learners can request data copies via account, email, or representatives.

Currently LearnSafe:

- Lets staff search freely by name or email.
- Generates ZIPs into a shared Downloads folder on support workstations.
- Names ZIPs by requester name without case IDs.
- Emails object-storage links requiring no login and never expiring.
- Exports group assignments without masking classmates’ data.
- Receives some vendor records keyed by device IDs lacking confident account linkage.
- Has no playbook when a link is misdelivered.

### Assignment Requirements

1. **Threat model:** List at least eight ways data can reach the wrong person across intake, mapping, export, and delivery.
2. **Verification:** Design tiered verification for logged-in users, lost-email users, representatives, and health-data requests.
3. **Authority:** Specify how to check parent/representative authority without assuming family ties suffice.
4. **Identity mapping:** Design stable lookup keys, tenant scoping, and handling of namesakes/shared emails.
5. **Backend:** Describe authorization checks needed on package-generation and download APIs.
6. **Adapters:** Design how vendors query by trusted IDs and how uncertain links are handled.
7. **Staging:** Propose case separation, versioning, manifests, TTLs, and access control.
8. **Redaction:** Distinguish requester data from others’ data in group work, tickets, and PDF/JSON files.
9. **Delivery:** Choose secure portal, token/link, expiry, revocation, and minimal logging designs.
10. **Concurrency:** Handle recipient edits, expired authority, job retries, and stale results.
11. **Incident response:** Detail actions upon discovering a misdelivered link was downloaded before locking.
12. **PIA/DPIA:** Assess impacts on individuals and mitigation controls.
13. **Testing:** Write at least ten test cases covering cross-user, cross-tenant, PDF redaction, shared email, expired link, wrong vendor ID, and backup restore.
14. **Rights and UX:** Explain how to prevent verification from becoming a barrier blocking legitimate users.

### Passing Criteria

The design must demonstrate that **every package is locked to the verified subject and tenant, holds only valid scoped data, and is delivered solely to authorized recipients via an appropriate channel**, supported by revocation and incident response. Include test evidence for these invariants and UX improvement plans—never settle for vague claims like “train staff to be careful” or “encrypt data” while skipping verification, record binding, and recipient checks.

## 37. Key Takeaways

**Preventing disclosure to the wrong person** is a core requirement in data subject rights intake and handling. Risk goes well beyond mistyped email addresses: it arises from **impersonation, wrong profile lookups, faulty identity linkage, broken tenant boundaries, unredacted third-party data, unprotected download links, staging copies, and vendors**.

A trustworthy workflow ensures **proportionate identity and authority verification, accurate data retrieval, backend access enforcement, content review, authenticated time-bound delivery, copy cleanup/revocation, and accountability**. Privacy by Design embeds these controls into architecture; PIA/DPIA, testing, and incident response prove they work. **Privacy rights fulfillment truly protects data subjects only when data reaches the right authorized person without exposing anyone else.**

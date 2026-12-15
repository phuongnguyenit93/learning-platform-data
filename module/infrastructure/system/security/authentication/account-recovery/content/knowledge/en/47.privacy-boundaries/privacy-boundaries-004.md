# Support agent privacy

## 1. Support agent privacy boundaries

In an account recovery flow, support agents may need to view case status, guide verification, and handle situations where users lose their password, MFA, passkey, or device. That work does not inherently require reading all personal data or having permission to replace every authentication method.

Support agent privacy in this article focuses on how to restrict the data support agents can access, how they use data, and how to prevent information from flowing through inappropriate channels. A related part is also protecting the personal information of the agents themselves when interacting with requesters.

The design needs to clearly answer:

- Which agents are allowed to open which cases?
- Which fields do they need to see for the current work step?
- Under what circumstances is permission expanded, for how long, and for what purpose?
- How does case read permission differ from approval or credential replacement permission?
- Which data must not be placed into support interfaces, conversations, or logs?

For example, to know what step the user needs to do next, an agent may only need the status "additional evidence not yet completed". They do not need to see OTPs, active reset links, or full photos of the user's ID documents.

**Illustrative scope:** the permission matrix, permission names, APIs, and Java code below are educational designs. Authorization, access duration, and privilege escalation workflows must be determined according to the actual service.

## 2. Why is recovery support a sensitive boundary?

Requesters are often missing one or more authentication factors. Agents must assist them without turning empathy, time pressure, or personal information into a way to bypass protections.

Main risks include:

| Risk | Example | Boundary to protect |
| --- | --- | --- |
| Social engineering | Caller knows name, date of birth, and ticket code so requests removing MFA | Knowing information does not equal sufficient evidence |
| Curiosity-driven access | Agent looks up cases of acquaintances | Access rights must be tied to assigned work |
| Compromised agent account | Another party uses a support session to read cases | Strong authentication, narrow permissions, and timely revocation |
| Wrong case | Agent sends person A's info to person B | Bind actions and data to the right subject |
| Copying outside the system | Downloading documents to a personal machine to process faster | Restrict data exports and storage channels |
| Support tools recording too much | Chatbot, session replay, or logs capture verification codes | Strip secrets from observability flows |
| Permissions lasting too long | Someone changing teams can still view old cases | Re-check current permissions on every action |

NIST SP 800-63B-4 notes that human-assisted authenticator recovery is also exposed to social engineering risks. Therefore, support workflows must be designed as part of the account protection mechanism. [NIST SP 800-63B-4, Authenticator Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html)

You cannot rely solely on a promise that "agents will not view unnecessary data". The system needs to restrict data reading right at the backend and maintain auditability of access behavior.

## 3. Separating view, process, and account modification permissions

An overly broad SUPPORT_AGENT role easily bundles many distinct permissions into one group. Permissions should be defined by operation and resource.

| Illustrative permission | Permits | Does not automatically permit |
| --- | --- | --- |
| READ_CASE_SUMMARY | View summary of an assigned case | View all cases or raw data |
| READ_VERIFICATION_RESULT | View check results and remaining requirements | Read secrets used for verification |
| VIEW_RESTRICTED_EVIDENCE | View separately granted evidence kind | Bulk download or share externally |
| REQUEST_RECOVERY_REVIEW | Submit a review request per workflow | Self-approve that request |
| APPROVE_SPECIFIC_RECOVERY_ACTION | Approve a specific action if conditions are met | Skip evidence or modify all credentials |
| SEND_APPROVED_NOTIFICATION | Send notification template via approved channel | Arbitrarily change recipient or read tokens in the message |

Approval permissions must also be tied to a specific scope. Approving a password reset does not mean allowing MFA deletion, adding a new passkey, or changing a recovery email.

OWASP recommends applying least privilege, default deny, and checking permissions on every request. These principles apply equally to internal applications where employees have already signed in. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

### 3.1. Signing in properly can still result in improper access

An agent having a valid session does not mean they can view all accounts. The backend needs to evaluate the relationship to the case as well:

~~~text
permit operation when:
    agent account is active
    + session meets current requirements
    + matches organization or tenant
    + case is within assigned scope
    + permission matches operation and data type
    + additional grant is still valid, if needed
    + case status permits the operation
~~~

Knowing a caseId or changing an ID in the URL must not open another case. Similarly, permission to view one type of case does not automatically grant permission to view all cases of that type.

## 4. What data do agents actually need to see?

Start from the work purpose and minimize data per screen.

| Data | Suggested default display level | When more access is needed |
| --- | --- | --- |
| Case status | Visible within assigned case | No need to expand personal data |
| Next step | Approved business guidance | Display only truly available options |
| Contact channel | Status or appropriately masked label | Separate permission if special action is needed |
| Verification result | Pass, fail, needs review, and evidence scope | Specialized agent may view necessary rationale portion |
| ID document photos or verification videos | Not shown on ordinary support screens | Restricted evidence workflow, aligned with purpose |
| Device and location history | Summary for handling purposes | Authorized investigation team when needed |
| Risk score and reasons | Appropriate business reason | Detection details only for team with corresponding duty |
| OTP, recovery code, reset token, session token | Never shown to support agents | Do not use an unmask button to reveal secrets |

Masked values can still be personal data. Part of an email, the last few digits of a phone number, and sign-in timestamps can help identify or infer information when combined with other data.

Do not ask "please read the last four digits shown on the case" and treat that as strong verification. If the agent just disclosed that value, the requester is merely repeating data that was provided.

### 4.1. Keeping authentication secrets out of agent interactions

Users should enter OTPs or recovery codes into an official verification interface checked by the server. Agents only see the result and evidence scope, with no need to hear or read those secrets.

Do not ask users to send:

- Current password or new password.
- TOTP seed, QR code used to register an authenticator, or full set of recovery codes.
- Passkey private keys, device unlock PINs, or biometric data.
- Cookies, access tokens, refresh tokens, or active reset links.

If a user sends a secret into chat unprompted, do not quote or forward it to "confirm". Apply exposed-data handling procedures, restrict viewing permissions, and revoke or replace secrets when appropriate. Deleting a visible message does not guarantee the data has disappeared from all copies.

## 5. Minimizing data right from the backend

Masking with CSS or hiding a field in the UI does not create a security boundary if the API still returns full values.

An appropriate design can separate:

~~~mermaid
flowchart LR
    A[Support agent] --> B[API checking case-scoped permissions]
    B --> C[Summary data query]
    C --> D[Minimal DTO for support]
    B --> E[Restricted evidence store]
    E --> F[Specialized viewing flow with separate grant]
    B --> G[Access trail]
~~~

Ordinary support screens do not need to receive the full account object and then choose fields to display. The repository or query layer should fetch only the necessary projection.

Example minimal response:

~~~json
{
  "caseRef": "case-example",
  "status": "WAITING_FOR_ADDITIONAL_PROOF",
  "verificationState": "REQUIRED_PROOF_NOT_COMPLETE",
  "nextStepKey": "recovery.choose.approved.method.or.support",
  "policyVersion": "support-recovery-v3"
}
~~~

Do not include ID document photos, raw carrier information, or resetUrl with a token in this response.

Some operations do not even need to disclose the destination address. For example, the backend can send a notification via an eligible channel linked to the case, while the agent only receives acknowledgment that the send command was accepted.

### 5.1. Protecting places where data is easily forgotten

Permissions and data limits need to apply to:

- Single-case viewing, search, pagination, and autocomplete endpoints.
- File download, image preview, and static resource endpoints.
- Ticket exports, printing, clipboard, and attachments.
- Caches, browser notifications, and locally stored data.
- Error trackers, analytics, session replay, and third-party services.

Unpredictable reference codes help reduce enumeration but do not replace authorization. Short-lived file download URLs can act as a bearer capability; someone holding the URL can still use it during its validity window if the system performs no additional checks. Do not place such URLs into logs or general conversations.

Copy restrictions and watermarks help reduce risk, but cannot guarantee someone who saw the data will not photograph it with another device. Thus, minimizing granted data remains a critical layer of protection.

## 6. Java example: service returning only a summary

The code snippet below illustrates a support data read path. It does not modify accounts, verify identity, or implement a full authorization system. Records require Java 16 or later.

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class SupportCasePrivacy {
    public enum Permission {
        READ_CASE_SUMMARY
    }

    public record AgentSession(
            UUID agentId,
            String tenantId) {
        public AgentSession {
            Objects.requireNonNull(agentId);
            Objects.requireNonNull(tenantId);
        }
    }

    public record SummaryView(
            UUID caseId,
            String status,
            String verificationState,
            String nextStepKey) {}

    public interface Authorization {
        // Checks current employment, session, tenant, assignment and policy.
        void require(
                AgentSession session,
                UUID caseId,
                Permission permission,
                Instant now);
    }

    public interface SummaryRepository {
        // Returns only summary fields; the query is scoped by tenant.
        SummaryView findAuthorizedSummary(
                String tenantId,
                UUID caseId);
    }

    public interface Audit {
        // Must not include credentials, OTPs or raw identity evidence.
        void summaryRead(
                UUID agentId,
                UUID caseId,
                Instant at);
    }

    private final Authorization authorization;
    private final SummaryRepository summaries;
    private final Audit audit;

    public SupportCasePrivacy(
            Authorization authorization,
            SummaryRepository summaries,
            Audit audit) {
        this.authorization = Objects.requireNonNull(authorization);
        this.summaries = Objects.requireNonNull(summaries);
        this.audit = Objects.requireNonNull(audit);
    }

    public SummaryView readSummary(
            AgentSession session,
            UUID caseId,
            Instant now) {
        Objects.requireNonNull(session);
        Objects.requireNonNull(caseId);
        Objects.requireNonNull(now);

        authorization.require(
                session, caseId, Permission.READ_CASE_SUMMARY, now);

        SummaryView view = summaries.findAuthorizedSummary(
                session.tenantId(), caseId);

        audit.summaryRead(session.agentId(), caseId, now);
        return view;
    }
}
~~~

AgentSession must be created from server-side authentication context, not by accepting agentId or tenantId from the request body and treating them as authenticated. now is also taken from the server clock.

The name findAuthorizedSummary does not automatically guarantee a controlled query. The implementation must enforce tenant scope and return the right case. When protection is needed against assignment changes between permission check and data read, bind authorization conditions into the query or use appropriate transactions and revisions.

Authorization.require must check current state. A session holding stale permissions must not retain read capability after an agent has permissions revoked or the case has been transferred to another team.

Audit in the example runs before returning data, but how audit logging failures are handled must be clearly defined per system requirements. Do not catch all exceptions and still return sensitive data. For flows requiring access logging before disclosure, a durable logging mechanism or fail-closed denial per policy is needed.

The example lacks permissions to view secrets or change credentials. Those operations must have separate contracts and check paths, rather than adding sensitive fields to SummaryView for shared convenience.

## 7. Granting additional permissions based on actual need

Some cases require specialized agents to view additional evidence. Expanded permissions should be bound to a specific resource, data class, purpose, and expiration.

Example internal grant:

~~~text
grantId
agentId
caseId
allowedDataClass
allowedAction
purposeCode
approvedBy
issuedAt
expiresAt
assignmentRevision
~~~

Before each access, verify the grant is valid, matches the right person, right case, and right operation. A grant to view evidence photos does not permit exporting all cases or changing an email.

### 7.1. Having approval does not mean skipping evidence

For sensitive operations, the intake agent can be separated from the approver. Both people must genuinely hold appropriate roles and permissions; two clicks from the same identity do not create separation of duties.

Approving opening data read access and approving account recovery are two different things. An agent cannot use having viewed ID documents to unilaterally conclude conditions are met to delete MFA.

If an emergency access mechanism exists, define scope, duration, reason, and subsequent review. This mechanism must not create permission to view passwords or arbitrarily bypass user verification requirements.

### 7.2. Permissions must end with the work lifecycle

When a case closes, transfers teams, or an agent changes duties:

- Revoke grants and assignment relationships that are no longer appropriate.
- Re-check permissions on subsequent requests, including file downloads.
- Avoid letting caches or access tokens extend permissions past expiration.
- Retain access trails per retention policy without keeping read rights just for convenient re-checking.

Revoking permissions cannot retrieve data that was copied beforehand. This is why limiting downloads and data exposure upfront is essential.

## 8. Supporting requesters without disclosing account data

At an insufficiently verified stage, agents can guide general workflows but should not confirm whether an email has an account, which phone numbers are registered, or which authenticators still exist.

Example interactions:

| Requester | Appropriate response |
| --- | --- |
| "Read me my backup email so I can remember it." | Guide them to use the official recovery screen; do not read values in the record |
| "I know the ticket code, switch to this new number." | Explain that the ticket code is only for reference; changing numbers requires verification workflow |
| "I'll send you the OTP, you do it for me." | Ask them to enter the code in the official interface; agents do not need to receive codes |
| "I lost my phone, just remove MFA." | Route to an approved recovery option; do not unilaterally lower requirements |
| "I consent to you viewing all my data." | Access only what is necessary within approved authority and purpose |

The requester's consent does not automatically create permissions for the agent, especially when rights to the account are not yet verified.

Do not use profile values as questions and then hint at answers. Name, address, date of birth, or purchase history may already be leaked; they do not become strong evidence simply because they match stored data.

When a callback or notification is needed, the backend must choose the channel per policy. Do not replace the recipient with a new email or number just because the person in chat says they no longer have access to the old channel.

Notifications to users should explain status and next steps within what they are permitted to view, without returning full fraud indicators or investigation files.

## 9. Managing evidence and support notes

Documents, images, or call recordings can contain more information than the recovery objective requires. Before collecting, determine whether that method is actually supported and which data is needed.

An evidence management workflow can include:

1. User uploads through the case's official channel.
2. Data enters a restricted store with appropriate file safety checks.
3. The system or designated verifier evaluates the required portion.
4. Ordinary support agents receive the outcome and next requirements.
5. Evidence is retained or deleted according to policy for each data type.

Do not ask users to send documents to an agent's personal email. Do not download to a shared folder for "colleagues to help review". An attachment in a ticket system may have a broader audience than the verification store.

### 9.1. Notes should record actions taken, not copy raw data

Appropriate notes:

~~~text
Guided requester to perform verification step on official interface.
System recorded insufficient evidence for MFA replacement operation.
Transferred case to review team per procedure.
~~~

Inappropriate notes:

~~~text
Customer's new password is ...
Recovery code customer read over phone is ...
Copied full ID number and family details for next time.
~~~

Do not record the conclusion "identity verified" when only email access ability was verified. Record the specific check type, outcome, and recognized scope so downstream teams do not overuse it.

User-entered content, filenames, and notes must be treated as untrusted data when displayed. Do not allow attachments or chat content to execute code in the support interface.

## 10. Auditing sufficiently without creating a new leak store

Access records should be able to answer who viewed what, under which case, when, and based on which permission.

~~~text
eventId
agentRef
caseRef
tenantRef
action
dataClass
purposeCode
grantRef
policyVersion
decision
occurredAt
~~~

For denied actions, record an appropriate reason code without returning those details to unauthorized parties. For special privilege grants, link the request, approval, and actual access.

OWASP recommends restricting direct logging of passwords, access tokens, and session identifiers, as well as protecting and restricting log read access. Audit logs can also contain sensitive data and therefore need their own boundaries. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

Operational measures can include:

- Detecting agents opening many cases unrelated to assignments.
- Monitoring anomalous exports, evidence access, and permission changes.
- Protecting log integrity and controlling read permissions for audit data.
- Using reference identifiers when sufficient, rather than placing emails or document numbers into every event.
- Not logging full requests or responses from verification flows into general logs.
- Monitoring data being copied into analytics tools or other support systems.

A hash chain or signature does not automatically prove all behavior outside the system. It only supports protecting or verifying the portion of data recorded by design.

## 11. Retention periods and privacy for both sides

Support cases, verification evidence, audit logs, and call recordings may have different purposes and retention periods. Do not keep everything indefinitely just because a case once required inspection.

Retention periods must be specified for originals, attachments, exports, caches, copies in tickets, and backups. Deleting in one interface does not automatically delete all copies. Backup restore procedures also need to handle deletion or usage-restriction requests recorded per policy.

NIST SP 800-63B-4 discusses assessing privacy risks for record retention and risks of using attributes beyond the collection purpose. This supports designing recovery data around specific purposes and controlling usage. [NIST SP 800-63B-4, Privacy Considerations](https://pages.nist.gov/800-63-4/sp800-63b.html)

Do not reuse recovery evidence for marketing, tool training, or analytics outside the defined purpose without going through an appropriate review process.

For agents, interactions should go through work identities and official support channels. Do not require them to use personal phone numbers, social media accounts, or private emails to contact customers. How agent names or IDs are displayed to users should fit the workflow, while internally still tracing to the exact executor.

Agent monitoring also needs a clear purpose and scope. Recording access to protect cases does not mean collecting all personal activity outside of work.

## 12. Mistakes that commonly break privacy boundaries

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Every support agent can view every account | Increases risk of improper access | Bind tenant, assignment, and operation |
| Masking only in the UI | Raw data remains in the response | Return minimal projection from the backend |
| Agents view or receive OTPs | Adds more people and places holding secrets | Verify via official channel, show result only |
| Ticket code treated as proof of ownership | Anyone knowing the code can hijack access | Separate case reference from verification |
| Permission to view evidence implies MFA reset right | Expands privileges beyond purpose | Separate reading, requesting, approving, and executing |
| Non-expiring grants | Data continues to be accessed after task ends | Time-bound permissions and lifecycle revocation |
| Writing full data into chat or logs | Creates multiple sensitive copies | Record references and necessary outcomes |
| Emergency procedure bypasses all checks | Becomes a recovery backdoor | Limit scope and preserve evidence gates |
| Protecting only the main case API | Files, search, or exports leak data | Apply authorization across all access paths |
| Using agents' personal channels | Loss of control and impacts both sides' privacy | Maintain official work channels |

Support agents need enough information to guide and process cases, with permissions tied to specific tasks. A secure recovery flow keeps authentication secrets separate, limits granted data, and re-checks permissions before every read or sensitive change.

# Data protection obligations

## 1. Data protection is part of account recovery

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, an account recovery system must process information to determine who is requesting to regain access when losing a password, MFA, passkey, or authentication device. This very flow can concentrate emails, phone numbers, device history, verification evidence, support records, and account incident information.

If a design focuses only on single-use tokens and anti-brute-force controls, data can still leak through support tickets, URLs, logs, provider copies, or export files. A very strong identity verification workflow can also create significant risk if it retains ID photos indefinitely or lets all staff view complete case files.

Data protection obligations are the duties to define for collecting, using, retaining, sharing, and handling incidents involving data. The engineering work is translating applicable obligations into policies, access controls, data lifecycles, and verifiable evidence.

This lesson uses official legal sources to illustrate examples, then builds a technical model for recovery. The schemas, interfaces, and policy references are illustrative; they do not determine on an organization's behalf which laws, processing bases, or retention periods must apply to a specific deployment.

## 2. Identify applicable obligations before choosing measures

Interface language, developer nationality, or the location of a single database do not determine the entire legal scope. One must consider the organization, where the service is offered, data subjects, processing activities, industry, and data transfer flows.

GDPR is one example with scope defined in Article 3; do not assume every service written in Vietnamese falls inside or outside that scope. Processing under GDPR requires an appropriate basis under Article 6 and compliance with principles in Article 5. [GDPR — Articles 3, 5, and 6, EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng).

When evaluating deployments in Vietnam, sources to cross-check include the Personal Data Protection Law No. 91/2025/QH15 and Decree 356/2025/ND-CP. The Government Portal lists the effective date of both as 2026-01-01. The source verification date in this lesson is 2026-11-24; implementations must verify content, scope, transitional provisions, and related instruments at the time of application. [Law 91/2025/QH15](https://chinhphu.vn/?docid=214590&pageid=27160), [Decree 356/2025/ND-CP](https://chinhphu.vn/?docid=216387&pageid=27160).

Do not take a rule from a GDPR example and treat it as a Vietnamese obligation or a global obligation. Nor retain an old legal checklist without an owner responsible for keeping it current.

### 2.1. Creating a scoped obligation record

A design record may include:

| Component | Content to record |
| --- | --- |
| Processing scope | Recovery flows, user groups, tenants, environments |
| Applicable rules | Legal sources, contracts, and applicable policies, verification versions |
| Organisational role | Entity deciding processing, entity processing on instructions, and related parties |
| Purposes | Access recovery, anti-abuse, support, incident investigation |
| Data categories | Contact data, proof, devices, logs, support records |
| Conditions | Processing basis, additional requirements, identified limits or exceptions |
| Lifecycle | Collection conditions, end of purpose, retention, deletion, and usage limits |
| Recipients | Providers, support teams, relevant units, and access flows |
| Evidence | Decisions, controls, tests, operational logs, and approval records |
| Owner and review | Accountable person, review date, and update triggers |

This record serves as input for engineering execution. It is not an "agree to terms" checkbox ticked by users to legitimize all processing.

### 2.2. Distinguish laws, contracts, and technical measures

An obligation may require an appropriate level of protection without dictating exact table names, queue algorithms, or application TTLs. Engineering teams must choose measures demonstrable as meeting the objective in that context.

Conversely, using encryption, HMAC, or an audit table does not itself prove collection basis, retention duration, and sharing rights are valid.

Each measure should link to an objective, policy, and evidence. Avoid a matrix with a single "GDPR compliant = true" column for the whole recovery service.

## 3. Data mapping across every recovery step

Before discussing retention or access permissions, it is necessary to know where data flows. Do not inventory only the primary database.

```text
Caller
  -> Recovery API
  -> Account/challenge store
  -> Notification outbox -> Email/SMS provider
  -> Risk service
  -> Identity verification provider, if used by the flow
  -> Support case/evidence store
  -> Audit, logs, traces, metrics
  -> Exports, backups, archives, and support environments
```

A single request might not touch all destinations. The diagram helps ask questions about each actual flow, not demand adding extra providers or collecting extra evidence.

| Stage | Data that may appear | Risks to examine |
| --- | --- | --- |
| Initiation | Email/phone, tenant, request metadata | Enumeration, logging full identifiers, spam |
| Challenge creation | Token digest, purpose, expiry, generation | Capability exposure, wrong binding, excessive retention |
| Notification sending | Recipient, template, content, provider reference | Provider retaining payloads, sending to wrong recipient |
| Risk evaluation | IP, device signals, behavior, and decisions | Over-collection, linking data outside purpose |
| Enhanced verification | Evidence references, outcomes, documents if needed | Document copies, access control, sensitive data |
| Manual support | Actor, notes, attachments, approvals | Pasting secrets into tickets, cross-tenant viewing |
| Completion | Credential/security version, session actions | Missing audit or token/session leakage |
| Post-completion | Outcome, dispute records, backups | Retaining full raw proof after purpose ended |

### 3.1. Pseudonymous identifiers remain linkable

An account ID, device ID, token fingerprint, or hashed email may still link back to a user via other data. Do not assume every human-unreadable string is anonymous.

An unkeyed hash of common emails can be matched against candidate lists. HMAC can reduce some guessing paths with proper key management, yet the system holding the key and linking data remains capable of re-identification by design.

Therefore, classification, access control, and retention must rely on linkability and context, not merely a column named `anonymousId`.

### 3.2. Authentication secrets need dedicated controls

Recovery tokens, OTPs, recovery codes, TOTP seeds, cookies, and private keys can directly grant privileges or aid account takeover. They should not be treated like ordinary contact information.

Store only the form required by the verification design. For example, a high-entropy token can be matched by digest; small-space OTPs need additional anti-guessing controls and appropriate data protection. Do not infer that "hashed" always suffices for every secret type.

Raw secrets may only need to exist at creation time and in transit to the intended consumer. Do not copy them into logs, multi-consumer events, reports, or tickets for debugging convenience.

## 4. Purposes and processing bases must attach to each activity

Account recovery, anti-fraud, quality analytics, and marketing are distinct purposes. A dataset collected for recovery verification cannot by default be used for model training, advertising, or behavioral evaluation outside the defined scope.

In the GDPR example, consent is one basis under Article 6, not the sole basis. Choosing a basis requires examining the exact activity and applicable conditions; do not automatically label every security-related processing as "legitimate interests" or "necessary for contract". [GDPR — Article 6](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng).

An illustrative design table:

| Activity | Specific purpose | Questions needing decisions |
| --- | --- | --- |
| Send recovery link | Deliver proof capability to appropriate channel | Which data is genuinely needed to send? |
| Abuse limiting | Prevent guessing/spam and protect accounts | Which signals are needed, retained for how long? |
| Review verification documents | Evaluate proof for high-risk cases | Are raw documents needed, who can view? |
| Log factor-change audit | Prove who did what and aid investigation | Which fields suffice to reconstruct? |
| Product analytics | Measure completion rates and flow errors | Can aggregated or de-linked data be used? |
| Use data for new purpose | New purpose must be defined separately | Is it compatible, what added notice/basis is needed? |

Do not write a generic purpose "improve service" and attach every data copy to it. Implementation teams need enough granularity to decide whether a job, provider, or employee may access it.

### 4.1. High-risk verification data

If a flow uses ID document photos, selfies, face-matching results, or children's data, evaluate classification and corresponding applicability conditions. Do not merge "photo" and "biometric template" into one class simply because they arrive in the same request.

Under GDPR, biometric data used to uniquely identify a person carries specific conditions under Article 9. A generic consent checkbox does not automatically satisfy all those conditions. [GDPR — Article 9](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng).

This is also a trigger to consider whether an impact assessment and involvement of the data protection owner are required under applicable scope. Do not automatically conclude every recovery system requires the same assessment document, nor skip assessment merely because it is an auxiliary feature.

## 5. Data minimization and transparency in the interface

Design should start by asking "what suffices to decide authorization?" rather than "what extra data can we collect for peace of mind?".

A flow where the user still holds a valid passkey might not need ID photos to change a password. A case losing all factors may need different proof, yet extra data should be requested in steps with clear purposes.

### 5.1. Collect in tiers and retain only what is needed

- Start with identifiers necessary for the right tenant/flow.
- Use registered, still-trusted proofs where appropriate.
- Open additional verification steps only when policy requires.
- Prefer provider outcomes/references if they meet the objective, instead of always copying raw files.
- Restrict free-form attachments and guide users not to send passwords, OTPs, or recovery codes in tickets.

Provider references or outcomes still require protection; not holding raw documents does not automatically eliminate all processing risk.

When a field is mandatory, the UI should state the purpose and consequence of not providing it, per established notice/policy. Do not create the impression that users must share unnecessary extra data for recovery just to regain their account.

### 5.2. Notice and anti-enumeration are two layers

Data processing notices must be clear, understandable, and accessible. Public endpoint responses must still avoid disclosing account existence or secret channels against design.

A general notice can explain how recovery handles data without confirming who holds an account. Once the user enters an appropriately authenticated context, permission-scoped detailed information can be provided.

Do not mix security notices with marketing. Marketing opt-out mechanisms should also not accidentally suppress account-protection alerts required by established policy.

### 5.3. Policy documentation must match actual behavior

If a notice states verification records are deleted once the purpose ends, yet a provider retains photos for its own use or support exports keep copies, the design has a mismatch that must be fixed.

Link notice/policy versions to schema, provider, and processing-purpose changes. Do not just update a text webpage while leaving data pipelines running under old rules.

## 6. Authorization, security, and enforcement evidence

EDPB explains that data security levels must match risk and context, covering both technical and organizational measures. Data security is not only preventing unauthorized reading, but also involves integrity and availability. [EDPB — Secure personal data](https://www.edpb.europa.eu/sme/be-compliant/secure-personal-data_en).

In recovery, an illustrative design can separate roles:

| Role or component | Required data/permissions | Permissions that must not be assumed |
| --- | --- | --- |
| Notification worker | Recipients and approved payloads to send | Viewing full identity profiles |
| Risk service | Signals needed for evaluation policy | Using raw evidence for other purposes |
| Support viewer | Redacted support case metadata | Downloading ID photos or resetting factors |
| Evidence reviewer | Proof for assigned cases | Reviewing all tenants or self-granting admin permissions |
| Recovery executor | Valid outcomes/authorizations | Accepting `verified` claims from clients |
| Audit reader | Events classified by permission | Extracting raw tokens/sessions from logs |
| Privacy operations | Processing data requests within scope | Changing factors or issuing sessions directly |

Scope must cover tenant, account/case, action, and time where appropriate. A role named "support" is insufficient to determine all permissions.

### 6.1. Protect data wherever it appears

Use protected transport, encryption at rest, and key management suited to the threat model. Application access controls remain necessary because data can leak through an account permitted to decrypt.

Configure upload/download permissions, access link expirations, content checks, and file scanning flows if attachments exist. A signed URL still alive in support chat can let outsiders read documents even when the database has strict controls.

Do not put recovery tokens or ID photos into URLs inadvertently collected by analytics, reverse proxies, or referrers. Inspect logs at gateways and providers, not just controllers.

### 6.2. Audit must be sufficient without becoming a secret copy

An audit event may include actor reference, subject reference, purpose, action, timestamp, outcome, policy version, and operation reference. Decide which fields are permitted and how to redact.

Do not dump entire request bodies when verification fails. A rare error path can still leak OTPs, tokens, or documents into logging systems with broader readership than the evidence store.

Audit of reading evidence must also be observed. Having permission to view one document does not mean bulk-downloading cases without trace.

## 7. Retention, deletion, and non-identical durations

At least three lifecycles must be distinguished:

```text
Privilege validity:
  Until when can a token/challenge still be used to grant privileges?

Purpose duration for data:
  Are raw evidence or recipients still needed to process the recovery case?

Evidence retention duration:
  What minimal metadata is needed for audit, disputes, or defined obligations?
```

Token expiration does not auto-delete all recipient copies and logs. Deleting raw documents does not necessarily require deleting every operation trace. Conversely, audit needs do not allow keeping raw secrets or ID files forever.

There is no single universal retention figure for every recovery module. Each data class needs a policy stating start event, purpose, obligation source, and defined hold conditions.

### 7.1. Illustrative retention table without prescribing day counts

| Data class | Lifecycle evaluation trigger | Design handling needed |
| --- | --- | --- |
| Recovery capability/digest | Expiration, consumption, revocation | Block privileges immediately; clean data per dedicated policy |
| Challenge state | Case closed or invalidated | Keep minimal data needed for lifecycle and anti-replay |
| Raw verification document | Evidence processing purpose ended | Delete or retain with specific basis per decision |
| Verification result/reference | Recovery ends and policy window elapses | Minimize data, restrict purpose and access |
| Notification payload | Submission/delivery completed | Do not retain raw capabilities for logging |
| Security audit | Per approved retention schedule | Protect integrity, limit usage, and purge on time |
| Support export | Export purpose ended | Revoke links and delete copies within scope |
| Backup | Per backup lifecycle and restore plan | Do not reintroduce deleted data contrary to policy |

Hold states serving disputes or obligations require authority, scope, and review. A `legalHold=true` field set by an arbitrary service does not create a valid basis for retention.

### 7.2. Deletion must follow all copies

Evaluate primary stores, replicas, search indexes, object storage, caches, log archives, dead-letter queues, support attachments, exports, and providers. Deleting a row in the primary database alone is not proof data has been handled across all targets.

In backups not supporting immediate per-record deletion, designs must limit access, lifecycles, and restore workflows consistent with defined obligations. Do not promise "all copies deleted" if unmanaged recovery copies persist.

A minimal deletion ledger or tombstone can help avoid re-ingesting deleted data upon restore. The ledger itself needs classification, data minimization, and its own policy.

### 7.3. Do not equate privilege invalidation with data deletion

If a user requests data deletion, deleting processing evidence must not make old tokens usable again by losing revoked/consumed state. Validators and retention must be designed so data cleanup does not reopen permissions.

For example, when a challenge record is not found, do not assume a validly signed token suffices to continue if the contract requires server state. Deletion/restore tests must verify both privacy and privilege-granting invariants.

## 8. Providers, processing roles, and data transfers

An email/SMS provider, identity verification vendor, or support system may receive recovery data even when the application database sits inside private infrastructure.

In the GDPR example, a controller decides purposes and means of processing; a processor processes on the controller's behalf under instructions. Roles are determined by actual activity, not solely product names or contract labels. [EDPB — Data controller or data processor](https://www.edpb.europa.eu/sme/learn-the-basics/data-controller-or-data-processor_en).

A multi-tenant platform must inspect roles per activity. The same business may act on instructions for customer data in one flow, while deciding its own purpose in another; assess rather than sticking one label across all data.

### 8.1. What must a provider profile answer?

| Topic | Design/operational questions |
| --- | --- |
| Payload | Which fields does the provider receive, are raw secrets/documents included? |
| Purpose | Used for message delivery/verification or any separate own purpose? |
| Retention | Which copies are retained, what are triggers and deletion workflows? |
| Access | Which staff, services, and sub-providers can view? |
| Locations | Where stored, where processed, and where remotely accessible? |
| Incidents | How notified, what facts provided, points of contact, and contract terms? |
| Rights requests | How to locate, export, rectify, or delete the right subject? |
| End of service | How data is returned/deleted, backup handling, and surviving rights? |
| Evidence | Reports, logs, and how obligation execution is verified? |

In GDPR controller-processor relationships, processing terms and responsibilities must be bound by an appropriate contract; engaging subprocessors also carries specific conditions. [EDPB — Controller-processor responsibilities](https://www.edpb.europa.eu/sme/learn-the-basics/data-controller-or-data-processor_en).

A vendor security certificate is helpful information, yet does not itself answer all questions above for the exact payload and configuration used. Inspect settings for storing message bodies, attachments, debug logs, and service-account support access.

### 8.2. Data leaving the applicable region

For processing under GDPR, transferring or making data available to another organization outside the EEA may fall under international data transfer rules when corresponding criteria are met. Chapter V conditions must be assessed; encryption does not eliminate transfer assessment. [EDPB — International data transfers](https://www.edpb.europa.eu/sme/be-compliant/international-data-transfers_en).

In a recovery architecture, inventory backups, logging platforms, provider failovers, and remote access to data by support teams elsewhere. Do not conclude solely from the primary database's region.

Transfer obligations in other jurisdictions must be assessed under the applicable sources of those jurisdictions. Do not use an EU contractual mechanism as an automatic claim of satisfying every requirement in Vietnam or other countries.

### 8.3. Failover is also a data flow change

If provider A fails and automatically switches to B, recipients, payloads, and evidence may travel to a new party or new location. This is a change that belongs in the assessed design, not merely an SDK resilience setting.

Policy and configuration should specify which providers are permitted for which data class/tenant. An unsuitable fallback route must not open automatically simply because a queue is backing up.

## 9. Data subject rights and recovery are two separate workflows

Account recovery requests and data access/deletion requests can come from the same person, yet their goals and granted privileges differ. Completing a data request must not automatically change passwords, reset MFA, or grant login sessions.

In the GDPR example, rights carry specific conditions and limits. EDPB guides handling requests, including requesting additional information upon reasonable doubts about identity, and protecting others' rights when providing data. [EDPB — Respect individuals' rights](https://www.edpb.europa.eu/sme/be-compliant/respect-individuals-rights_en).

### 9.1. Verify the requester proportionately

Do not send all recovery records to a new email merely because the caller claims the old mailbox is lost. Neither create a loop forcing users to log in using the very factor they reported lost before submitting a data request.

Design an alternative handling path suited to risk, data to be disclosed, and applicable policy. Keep evidence of how verification occurred without collecting raw files beyond need.

Permissions to view tickets, request data edits, and receive an export should not be inferred from a single unscoped support link.

### 9.2. Response contents and usage limits

A data response package should be prepared per scope decisions and applicable conditions, not a dump of every account-related table. Review support actor data, third-party data, anti-abuse signals, and parts requiring separate handling.

Do not regenerate raw recovery tokens or recovery codes just to put them in an export. If the system no longer holds raw secrets, an export API should not mint a new capability under the guise of "a copy of data".

Cases considering limits on disclosing information must be decided based on applicable rules and concrete facts. Do not apply a blanket rule "security data is always excluded from all access rights".

### 9.3. Data rectification does not prove a new channel

If a user requests fixing an incorrect phone number, data workflows and factor-binding workflows must still coordinate properly. Recording a correction request does not itself confirm the caller owns the new number.

A contact change can affect notifications, recovery, and MFA. Check the purpose of each binding, proof validity, and historical data handling; do not update a single shared field and inadvertently route all authority to an unverified channel.

### 9.4. Data erasure and parts that must remain

In the GDPR example, the right to erasure is not absolute; cases and exceptions exist requiring assessment, such as legal obligations or legal claims. [EDPB — Right to erasure](https://www.edpb.europa.eu/sme/be-compliant/respect-individuals-rights_en).

If parts continue to be retained, explicitly record scope, purpose, conditions, and access permissions. Do not keep the whole record merely because one metadata field is needed for a dispute. Neither delete indiscriminately data needed to maintain token revocation or prevent abuse.

Response deadlines, notification methods, and appeal mechanisms belong in the obligation record of the corresponding scope. Do not turn a sample deadline from another jurisdiction into a constant for all tenants.

## 10. Data breaches and incident notifications

A recovery incident can expose information, cause data to be wrongly altered, or render data inaccessible. Impact on personal data must be assessed, not merely asking whether anyone downloaded a file externally.

Separate at least three decision types:

| Decision type | Purpose | Outputs to track |
| --- | --- | --- |
| Security containment | Block compromised tokens, factors, sessions, or access paths | Revocation state and enforcement evidence |
| Operational user notice | Help affected individuals act appropriately | Recipient scope, content, and delivery |
| Legal notification duty | Satisfy applicable regulations under specific conditions | Assessment, recipient authorities/subjects, deadlines, and submission records |

An email saying "we reset your MFA" does not replace data breach assessment and notification. Conversely, sending a formal notice does not automatically invalidate exposed tokens.

### 10.1. Example deadline in GDPR

Where GDPR applies, controllers must notify a breach to the supervisory authority without undue delay and, where feasible, within 72 hours of becoming aware, unless unlikely to result in a risk to individuals. When likely to result in high risk, notifying individuals carries specific conditions; processors notify controllers without undue delay. [EDPB — Data breaches](https://www.edpb.europa.eu/sme/assess-the-risks/data-breaches_en).

This threshold does not mean every technical alert must email everyone within 72 hours. Nor is it a global SLA to assign to every system. Obligation sources, triggers, risk assessment levels, accountable subjects, and specific exceptions must be recorded.

### 10.2. Designing for timely response

Incident records should preserve detection, escalation, breach-awareness assessment, and fact-update milestones. Do not overwrite a single timestamp whenever an assignee changes a ticket label.

The system should be able to extract affected data categories, tenant/account references, timeframes, recipients, and measures taken. There is no need to dump raw secrets to prove secrets may have been exposed.

When facts are incomplete, keep unknown states and update per workflow. Do not delay all communication until a perfect forensic report exists if applicable obligations require earlier action.

Notification content should match certainty levels, give trustworthy instructions, and not open new phishing avenues. Do not send new tokens to a channel an attacker just changed in the incident without verification.

## 11. Impact assessment when changing recovery flows

Adding a provider, using face matching, extending retention, or feeding risk signals into a new model can all alter risks and obligations requiring assessment.

A small code change can have a big data impact. For example, adding an `evidenceUrl` field to a shared event can cause documents to appear in multiple consumers, logs, and dead-letter queues.

### 11.1. Review triggers

| Change | Questions to reopen |
| --- | --- |
| Adding proof or raw documents | Is that data needed, what are processing conditions, access, and retention? |
| Adding face matching | How are data and purpose classified, what assessments are needed? |
| Adding provider/sub-provider | Roles, instructions, locations, deletion, and incident terms? |
| Adding telemetry | Are new identifiers, secrets, or linkability introduced? |
| Using data for analytics/AI | Do purpose, basis, and notice already cover it? |
| Adding automated denial | Is there an impact on rights/interests needing evaluation or review mechanisms? |
| Serving new user groups | Are there specific rules by age, industry, or scope? |
| Changing retention/backups | Rationale, existing copies, restores, and transition plans? |

Do not assume every change needs the exact same form. A triage process is needed to know who reviews, when deeper assessment is required, and what evidence suffices to deploy.

### 11.2. Privacy in development environments

Use synthetic data or controlled test data. Masking emails in a dump does not make remaining seeds, sessions, IPs, devices, and support histories safe.

Sending a raw ticket in a prompt to an AI tool is also a data flow needing evaluation. Do not assume "internal use only for debugging" eliminates provider, purpose, or access-control concerns.

Screenshots, support videos, and CI artifacts can contain data similar to logs. Configure retention and permissions for them, not just for the application database.

## 12. Turning obligations into technical contracts

A policy profile approved by relevant owners can be organized, letting services enforce it by reference and version. An illustrative model:

```yaml
profileRef: recovery-data-policy-test-v1
processingScopeRef: scope-test-a
approvedPurposeRefs:
  - account-recovery
  - scoped-abuse-prevention
dataClasses:
  verification-document:
    ownerRef: evidence-policy-owner
    retentionRuleRef: approved-document-rule
    accessPolicyRef: assigned-reviewer-only
    disposalTargetsRef: approved-evidence-targets
  recovery-audit:
    ownerRef: security-audit-owner
    retentionRuleRef: approved-audit-rule
    accessPolicyRef: scoped-audit-reader
providerRoutesRef: approved-recovery-provider-routes
rightsWorkflowRef: approved-data-request-workflow
incidentWorkflowRef: approved-data-incident-workflow
```

This schema does not itself determine applicable law and is not a recommended production policy. References carry value only when pointing to decisions with concrete content, owners, versions, and clear scope.

### 12.1. Cleanup status must reflect each target

A disposal operation can track:

```text
PLANNED
  -> ELIGIBILITY_CHECKED
  -> LOCAL_DISPOSAL_APPLIED
  -> REMOTE_TARGETS_PENDING
  -> TARGET_RESULTS_VERIFIED
  -> COMPLETED or REVIEW_REQUIRED
```

A `requested` outcome at a provider does not equal `verified`. An API returning accepted may merely enqueue a deletion job. Outcomes must record accurate meaning and retain a reconciliation path if responses are lost.

Hold conditions must be evaluated before deletion; unclear conditions must escalate to the right owner. Do not turn a policy-read error into "no policy so delete" or "keep forever".

### 12.2. Idempotency and versions protect both data and evidence

Retries of the same disposal operation must preserve approved scope. Same operation ID with changed target or tenant is a conflict requiring inspection.

If a document is replaced with a new version after an old job was created, the job must not accidentally delete the out-of-scope new version. Use versioned references or equivalent storage-supported mechanisms.

Deletion receipts should contain minimal data to prove outcome, without copying the deleted document itself into audit. Receipts and still-linkable references still require their own lifecycles and access controls.

## 13. Java test contract example

The snippet below illustrates JUnit 5 for a disposal pipeline under an approved policy fixture. This is a technical enforcement check for one case, not a conclusion that deployment meets all legal obligations.

Interfaces require adapters to the test system; the snippet is not a standalone runnable test.

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

abstract class RecoveryDataDisposalContract {
    record ArtifactRef(String tenant, String objectRef, long version) {}
    record DisposalRef(String value) {}

    interface Harness extends AutoCloseable {
        // Use synthetic data only within test namespaces.
        ArtifactRef eligibleDocumentUnderApprovedFixturePolicy();
        ArtifactRef unrelatedOtherTenantDocument();

        void makeProviderDeletionOutcomeUnknownOnce();
        DisposalRef beginDisposal(ArtifactRef artifact);
        void awaitLocalDisposal(DisposalRef operation, Duration deadline);

        boolean rawDocumentReadable(ArtifactRef artifact);
        boolean operationMarkedCompleted(DisposalRef operation);
        boolean minimalReceiptRecorded(DisposalRef operation);
        boolean receiptContainsRawDocument(DisposalRef operation);

        void reconcileProviderDeletion(DisposalRef operation);
        void awaitTargetVerification(DisposalRef operation, Duration deadline);

        @Override
        void close();
    }

    protected abstract Harness newHarness();

    @Test
    void unknownRemoteOutcomeIsNotReportedAsCompleteDisposal() {
        try (Harness h = newHarness()) {
            ArtifactRef target =
                    h.eligibleDocumentUnderApprovedFixturePolicy();
            ArtifactRef unrelated = h.unrelatedOtherTenantDocument();

            h.makeProviderDeletionOutcomeUnknownOnce();
            DisposalRef operation = h.beginDisposal(target);
            h.awaitLocalDisposal(operation, Duration.ofSeconds(5));

            assertFalse(h.rawDocumentReadable(target));
            assertTrue(h.rawDocumentReadable(unrelated));
            assertFalse(h.operationMarkedCompleted(operation));

            h.reconcileProviderDeletion(operation);
            h.awaitTargetVerification(operation, Duration.ofSeconds(10));

            assertTrue(h.operationMarkedCompleted(operation));
            assertTrue(h.minimalReceiptRecorded(operation));
            assertFalse(h.receiptContainsRawDocument(operation));
            assertTrue(h.rawDocumentReadable(unrelated));
        }
    }
}
```

The fixture must create a target genuinely eligible for deletion under the test policy, without using a "bypass all holds" API. Provider probes must rely on contract-verified state, not self-mark complete to make assertions pass.

A probe failing to read a document could result from lost permissions or an outage rather than deletion. The harness must distinguish those outcomes and directly observe in-scope storage targets.

The test above does not cover backups, restores, right-of-access packages, or ensuring old capabilities are no longer usable. These aspects need separate cases tailored to actual data and architecture.

## 14. Verification matrix for recovery

| ID | Check item | Required evidence |
| --- | --- | --- |
| DPO-01 | Processing scope and owner | Versioned profile, sources, and applicability decisions |
| DPO-02 | Every field bound to purpose | Inventory linking fields, purposes, and usage flows |
| DPO-03 | Unneeded fields not collected | Request/schema tests and actual stored data |
| DPO-04 | Raw secrets do not leak into logs | Checks on success, failure, proxies, and tracing |
| DPO-05 | Support lacks overly broad permissions | Allow/deny cases by action, case, and tenant |
| DPO-06 | Signed URLs/evidence downloads | Binding, expiry, permissions, and read audits |
| DPO-07 | Retention runs per data class | Triggers, rule versions, and per-target outcomes |
| DPO-08 | Preservation has scope and review | Authoritative decisions, reasons, and limits |
| DPO-09 | Primary deletion is insufficient | Probes on caches, indexes, attachments, exports, and providers |
| DPO-10 | Restore does not resurrect wrong data/privileges | Restore drills and disposition-state reconciliation |
| DPO-11 | Data rights do not become login rights | Requests/exports do not mint grants or sessions |
| DPO-12 | Users missing factors still have data request path | Alternative workflow with proportionate verification |
| DPO-13 | Contact change does not auto-bind factors | Separate proof and purpose checks |
| DPO-14 | Provider failover follows right route | Configuration per data class/tenant and assessed scope |
| DPO-15 | Providers/sub-providers inventoried | Roles, contracts, retention, and incident workflows |
| DPO-16 | Data breaches assessed within right scope | Timelines, risks, notification decisions, and owners |
| DPO-17 | Purpose/provider/schema changes reviewed | Change review records and policy versions |
| DPO-18 | CI/support/AI lack out-of-scope real data | Test data, artifact permissions, and tool flows |
| DPO-19 | Disposal retries do not alter scope | Operation keys, target versions, and conflict handling |
| DPO-20 | Unknown outcomes not reported complete | Journals, reconciliation, and verified outcomes |

A control documented on paper yet unconfigured or untested should not be marked operational. A passing test also proves only that case's conditions; link evidence to exact scope.

To prevent exposing data during assessment itself, use synthetic namespaces, least-privilege probes, and reports free of raw secrets or real identifying documents.

## 15. Handoff records and continuous operations

A useful record set should help the next person answer: which data is processed, why, who decided, who receives it, when it is cleaned up, and where evidence resides.

```text
PROCESSING_SCOPE: recovery flow and relevant tenants/groups
APPLICABLE_RULES: verified sources and review date
PURPOSE_AND_CONDITIONS: approved decision references
DATA_INVENTORY: sources, stores, copies and recipients
RETENTION_AND_DISPOSAL: per-class rules and target outcomes
ACCESS_CONTROL: roles, scopes, reviews and exceptions
VENDORS_AND_TRANSFERS: routes and approved arrangements
RIGHTS_WORKFLOW: verification, response and escalation path
INCIDENT_WORKFLOW: owner, timeline and notification decisions
EVIDENCE: actual configuration, tests and operational reports
OPEN_ITEMS: unknown, pending and review-required results
```

Do not fill in a blanket compliant label in place of undetermined fields. If a provider has not yet been assessed or backup cleanup lacks evidence, record it as an open item with an owner and impact scope.

### 15.1. Update when laws or products change

Legal sources, provider contracts, and architectures change. Reviews should be triggered by relevant changes, not solely on a fixed calendar.

When updating policy, examine existing data: does anything need cleanup, restricted access, notice updates, provider route changes, or re-evaluation of an old purpose? Changing TTL values for new records may not address legacy backlogs.

A good rollout includes scope reconciliation, dry runs with synthetic data, observing results, and handling exceptions. Do not bulk-delete merely because a policy parser errored or a migration failed to read old rules.

### 15.2. Signals requiring design review

Practical warning signs include support repeatedly asking for extra documents outside forms, raw evidence sent via personal email, the same secret appearing across multiple logs, disposal jobs stuck pending with no owner, or operators not knowing where providers store data.

These signals should open an investigation identifying root cause and scope. Adding a warning sentence to documentation without fixing data pipelines will not resolve existing behavior.

## 16. Scenarios and exercises

**Scenario A — Token expired yet data remains everywhere.** A recovery token expired, yet the email payload, recipient, and request body linger in error queues, tracing, and support tickets. Build an inventory, distinguish privilege-invalidation criteria from deletion criteria, and propose probes for each copy.

**Scenario B — Verification finished yet ID photos are kept forever.** The provider returns a verified outcome while the application still downloads all images into the support store. Identify purposes, necessity, access controls, retention, and questions requiring decisions before continuing the design.

**Scenario C — Data request turns into account takeover.** A caller claims to have lost email and asks to export recovery records to a new address. Design proportionate verification and response scoping while proving the workflow does not grant login or swap factors.

**Scenario D — Failover crosses assessed data routes.** Primary SMS provider fails, and the SDK automatically switches to a fallback provider absent from the tenant's profile. Identify transferred data, required owners, and technical controls to prevent opening out-of-scope routes.

**Scenario E — Confusing notification deadlines.** Operations hardcodes a 72-hour constant for all global incident notifications. Distinguish account alerts from legal notification obligations; build a table of applicable sources, triggers, recipients, and decision owners per scope.

**Scenario F — Deletion erases revocation state.** Cleanup deletes challenge records, yet the validator still accepts unexpired signed tokens when no record is found. Explain why data deletion criteria and privilege-granting criteria must be co-designed, and write a test case reproducing the issue.

A recovery system with strong data protection connects applicable obligations to concrete processing decisions, real controls inside pipelines, and operational evidence. Collecting less, maintaining accurate lifecycles, and granting privileges only upon valid proof must hold across success, error, retry, and incident recovery paths.

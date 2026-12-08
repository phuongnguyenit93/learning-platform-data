# Personal Data and Consent

## 1. Two Assets That Must Be Protected Together

In the **Business Assets** chapter of the **Business Logic Security** module, personal data is an asset requiring control over both access and usage. A system might never leak a database table and still process data unlawfully or erroneously: sending advertisements after a user withdrew consent, using a shipping address to build marketing lists, or exporting a person's data on an unverified request.

**Consent** is a scoped decision by a data subject or a policy-verified representative. The consent record itself is also a business asset: corrupting this record can unlock data processing the subject never permitted, or destroy evidence of a prior decision.

This lesson focuses on technical design and illustrative policies. Do not assume all data processing relies on consent. For each processing activity, the organization must determine the lawful basis and applicable rules; the system must enforce that exact choice rather than using a single consent flag as a blanket license.

After this lesson, you should be able to:

- Identify personal data, subject relationships, and usage boundaries.
- Distinguish operator access rights from purpose-based processing rights.
- Model consent by subject, purpose, scope, version, and time.
- Protect granting, withdrawing, and enforcing consent against forged requests, retries, concurrency, and lagging data sync.
- Test business outcomes, including queued tasks and downstream receiving systems.

## 2. Identifying Data and Subject Relationships

Personal data is not limited to full names or national ID numbers. A value can relate to a person when combined with other data in the system context.

| Data Group | Examples | Business Risks to Consider |
| --- | --- | --- |
| Contact information | Email, phone number, delivery address | Out-of-purpose use, misdirected delivery, modifying info to hijack data flows |
| System identifiers | Account ID, customer ID, device ID | Linking activities or picking the wrong subject during processing |
| Transactions and behavior | Orders, usage history, delivery locations | Inferring or profiling users outside defined scope |
| Preferences and inferred profiles | Interest segments, classification scores, behavioral predictions | Generating new data without applying corresponding controls |
| Documents and high-sensitivity data | Verification records, support documents, health data in applicable products | Broader impact surface and higher harm from misuse |
| Decision evidence | Consent history, withdrawals, notice versions | Forging processing permission or exposing privacy choices |

Do not assume encrypted or pseudonymized data is anonymous. As long as linkage back to a subject remains possible via keys or mapping tables, the system must still control that relationship. Encryption protects confidentiality at certain boundaries; it does not decide whether data may be used for a new campaign.

### 2.1. One Account Does Not Always Equal One Subject

Common relationships:

- One person holds multiple accounts or multiple contact addresses.
- One corporate account acts on behalf of multiple individuals.
- A buyer enters a gift recipient's details.
- Support staff acts on behalf of a customer.
- A verified representative acts within a defined scope.

Knowing an email does not prove ownership of that email; owning an account does not automatically prove authority to decide for every piece of data entered into the account. If a buyer enters a recipient's phone number, do not automatically infer that the recipient consented to marketing.

Models should separate subject identity, login account, contact information, and representative relationships. Contact details can change or be recycled; do not rely solely on a phone number string as evidence for all historical decisions.

### 2.2. Tenant Scope Is Part of the Relationship

The same person may appear across multiple tenants with different relationships. Rights or consents recorded in tenant T1 are not implicitly effective in T2.

If sharing mechanisms exist across units or services, clearly document the consuming party, purpose, data scope, and basis for sharing. Do not infer sharing permission merely because two services share infrastructure.

## 3. Separating Access Rights from Purpose-Based Usage Rights

There are at least three independent questions:

1. **Is the actor permitted to invoke the function and act on this object?**
2. **Does the processing activity match the defined purpose, scope, and basis?**
3. **Do current conditions—such as active consent or retention window—still hold?**

An employee authorized to view addresses to fulfill deliveries does not automatically gain permission to use those addresses for any campaign. Conversely, a customer consenting to marketing does not mean every employee may download all of their data.

| Activity | Object-Level Authorization Check | Processing Condition Check |
| --- | --- | --- |
| View support ticket | Staff belongs to right tenant, assigned to right ticket | Use only fields needed for the support task |
| Send email campaign | Service account authorized to run approved campaign | Matches purpose, channel, scope, and consent state if consent-based |
| Export data for subject | Right person or authorized representative, right target subject | Matches requested scope and verification/delivery conditions |
| Withdraw consent | Caller authorized to manage that subject's choices | Transitions state properly and blocks subsequent usage per policy |
| Send transactional notice | Service authorized on relevant order and recipient | Content truly belongs to transactional flow per policy, not relabeled marketing |

**Consent does not replace authorization. Authorization does not replace purpose checks.** Both mechanisms must meet wherever data is read, exported, sent, or provided to another system.

Do not let clients send a string like `purpose=ORDER_SERVICE` and skip consent checks. Purpose must bind to server-approved functions and policies. If an endpoint genuinely serves multiple purposes, each path must enforce its own conditions and prevent callers from picking an easier path to perform the same prohibited action.

### 3.1. Do Not Use Consent Failure as an Arbitrary Basis Fallback

Suppose campaign M is designed around consent. When consent is absent, the program must not automatically assign another legal/policy basis just to keep sending.

Processing activities relying on other bases must be defined independently with their own conditions, permissions, and purposes. Designs should make that explicit in the processing activity catalog rather than adding a fallback branch “if no consent, allow anyway”.

Similarly, withdrawing marketing consent does not necessarily cancel every transactional relationship or all retention obligations. Each activity must be evaluated under its actually applicable policy, rather than using one toggle to turn the whole system on or off.

## 4. Running Example: Withdrawing Consent While Emails Are Queued

Consider an illustrative policy:

- Sending marketing email requires consent for purpose `MARKETING_EMAIL`.
- Consent for email does not automatically allow SMS or providing data to another partner.
- Withdrawal takes effect in the authoritative system once the withdrawal transaction commits.
- Tasks that have not crossed the final dispatch authorization boundary must check current state.
- Tasks already handed off externally must be tracked and apply whatever cancel or stop capabilities the integration supports; do not promise recalling an already-sent email.

Buggy flow:

~~~text
09:00  Job snapshots consented users and creates 10,000 tasks.
09:05  User U1 withdraws consent; primary record updates.
09:10  Worker sends to U1 based on the 09:00 snapshot list.
~~~

The withdrawal API may have technically returned success. Yet the business objective is broken if workers treat an old snapshot as still-valid usage permission.

Two tasks must be separated:

- The 09:00 list identifies candidate targets to process.
- Checking close to the send point determines whether that task is still permitted to execute.

Snapshots, caches, or messages carrying a `consent=true` flag do not remain valid indefinitely.

### 4.1. Decisions Must Bind to the Exact Scope

A consent-based processing right should typically identify:

~~~text
tenant
subject
purpose
data scope or processing category
channel and recipients per policy
accepted notice version
current status
decision revision
effective timestamp and conditions
~~~

Not all of these must be columns in a single table. They can reference a purpose catalog and an immutable snapshot. What is mandatory is that the enforcer understands the exact scope rather than broadening meaning by inspecting a single boolean.

### 4.2. Changing Purpose Is Not Changing a Label

If a new notice version adds data recipients or analytics activities, evaluate whether the prior decision covers that change under policy. Do not simply update UI labels and treat all old records as having accepted the new terms.

On the other hand, not every punctuation edit forces recreating every consent. Classify material changes and define clear compatibility rules with traceable versions.

## 5. Consent Records and Provenance Evidence

A current-state record supports fast checks. An immutable history explains why the system believes the current decision is valid. Both needs should be designed together.

| Component | Illustrative Content | Purpose |
| --- | --- | --- |
| Scope key | Tenant, subject, purpose, and scope | Avoid misapplying decisions |
| Decision | Grant, deny, withdraw, or require reconfirmation | Do not interpret missing evidence as consent |
| Revision | Authoritatively managed monotonic revision | Prevent overwriting with stale decisions |
| Notice evidence | ID and version of displayed content, snapshot reference | Know what was presented to the user |
| Acting subject | Decision maker, account, and verified representative relation if any | Explain authority |
| Ingestion source | Channel, workflow, or request reference | Distinguish direct choice, manual entry, and integration |
| Validity | Recorded timestamp, expiration if any, related conditions | Check whether decision is currently usable |
| Operational trail | Correlation ID, sync tasks, and receiver acknowledgements | Track enforcement |

Do not automatically log IP addresses, device fingerprints, or full request payloads to fabricate “strong evidence”. Store only data necessary for the defined goal, protect it, and apply appropriate retention periods.

A server-side record with `accepted=true` only proves the system recorded that value via its mechanism. Reliability also depends on whether the actor was verified, content was displayed accurately, and the workflow allowed a meaningful choice. Hashes or signatures cannot fix a pre-ticked UI checkbox recorded as a fresh choice.

When importing legacy data, “missing consent column” does not equal “consented”. Keep an unknown or ungranted state per model and handle via an approved transition policy.

## 6. Invariants and Lifecycle of a Consent Decision

Key invariants for the illustrative policy:

~~~text
Absence of valid consent must never be interpreted as consented.
Consent covers only the exact defined subject, tenant, purpose, and scope.
Only the subject or a verified authorized party may modify choices.
Stale decisions must not overwrite newer decisions merely by arriving later.
Withdrawal must take effect on processing paths relying on that consent.
Recreating an account or re-importing contacts must not auto-restore withdrawn consent.
Every processing effect must have a valid basis under its own policy.
~~~

An illustrative state machine:

~~~mermaid
stateDiagram-v2
    [*] --> NOT_GRANTED
    NOT_GRANTED --> GRANTED: New choice with valid evidence
    GRANTED --> WITHDRAWN: Verified withdrawal request
    GRANTED --> EXPIRED: Expired per policy
    GRANTED --> RECONFIRM_REQUIRED: Change requiring reconfirmation
    WITHDRAWN --> GRANTED: Valid new re-grant choice
    EXPIRED --> GRANTED: Valid new choice
    RECONFIRM_REQUIRED --> GRANTED: Acceptance of applicable terms
    RECONFIRM_REQUIRED --> WITHDRAWN: Withdraw
~~~

`NOT_GRANTED`, `WITHDRAWN`, `EXPIRED`, and `RECONFIRM_REQUIRED` all deny permission for activities requiring active consent. They still carry distinct historical meanings.

Never bind target statuses from JSON directly onto entities while bypassing state transition conditions. For example, a profile-update endpoint must not accept `consentStatus=GRANTED` to bypass the entire choice-recording workflow.

### 6.1. Revisions Distinguish Old from New

Example:

~~~text
revision 41: GRANTED
revision 42: WITHDRAWN
~~~

A stale message carrying revision 41 arriving later must not revert a replica back to `GRANTED`. Receivers must apply revision rules per exact scope key and ignore older updates.

Never rely solely on client-declared timestamps or message arrival times as the ordering basis. Clock skew, retries, and network delays can invert order. Revisions must be managed by the authoritative source using consistent updates.

If multiple sources can mutate the same decision, designate a primary source or a clear conflict-resolution protocol. Incrementing local counters at each source and comparing larger numbers does not create a reliable global order.

### 6.2. Withdrawal and Re-Grant Must Be Distinguished

Retrying an old grant request is not a fresh re-grant choice. Re-granting after withdrawal requires a new action with evidence valid for the current state.

One design pattern binds grant actions to the base revision, notice content, and selection context. If an old form is resubmitted after state changed, the system requires reconfirmation rather than reactivating access.

For withdrawal, you can choose to apply to the current state after locking instead of forcing the user to know the latest revision. What matters is preventing concurrency bugs where the system reports withdrawal succeeded while the actual record still permits usage.

Re-grant eligibility and how new choices are proven must follow the defined workflow. Neither permanently ban solely due to prior withdrawal nor treat any profile edit as a re-grant.

## 7. Transactions, Idempotency, and Change Notifications

### 7.1. Recording State and History Together

Within a local transaction, a consent-changing operation should include:

1. Identify tenant and caller from the authenticated context.
2. Verify the caller is authorized to manage the target subject's choices.
3. Load and lock the exact scope record or use conditional updates.
4. Check state transition conditions.
5. Increment revision on meaningful state changes.
6. Persist history and current state consistently.
7. Write an outbox event so consumers learn of the change.
8. Save request-processing outcome per replay-protection rules if needed.

Updating state and publishing messages after commit risks crashing before publishing. An outbox preserves notification intent inside the local transaction.

Outboxes do not update every downstream subsystem instantaneously. Receivers must handle duplicates, check revisions, and report sync status if the workflow requires tracking.

### 7.2. Idempotency Does Not Replace Business Conditions

Replaying a withdrawal request must not create meaningless extra mutations or roll back state. Same request key with a different subject or scope must be treated as a conflict per the API contract.

Switching to a new request key also must not turn an old grant request into fresh evidence. You must guard the grant operation itself, revisions, and evidence sources—not merely store idempotency keys.

If the record is already withdrawn, a withdrawal retry can return current state without bumping the revision again. Request receipt can be logged separately if needed, without turning every retry into a new grant or withdrawal business event.

### 7.3. Java Code Illustration for Withdrawal

The snippet below is an **architectural skeleton**, not a standalone runnable application. It assumes an authoritative choice-management service with repositories, transactions, and outbox implemented per contract.

~~~java
record WithdrawConsentCommand(
        String subjectReference,
        String purposeId,
        String scopeId) {}

record ConsentReceipt(
        String consentId,
        long revision,
        String status) {}

public ConsentReceipt withdrawConsent(
        ActorContext actor,
        WithdrawConsentCommand command) {

    validateCommand(command);

    return transactions.required(() -> {
        var subject = subjects.resolveForConsentManagement(
                actor, command.subjectReference());

        var purpose = purposes.requireManageablePurpose(
                actor.tenantId(), command.purposeId(), command.scopeId());

        var key = new ConsentKey(
                actor.tenantId(),
                subject.id(),
                purpose.id(),
                command.scopeId());

        var consent = consents.lockOrCreateNotGranted(key);
        permissions.requireCanManageConsent(actor, subject, consent);

        // Returns no change only when already withdrawn.
        var transition = consent.withdrawIfNeeded(
                actor.subjectId(), serverClock.instant());

        if (transition.changed()) {
            consents.saveCurrentAndAppendHistory(consent, transition);
            outbox.appendConsentChanged(
                    consent.id(),
                    key,
                    consent.revision(),
                    consent.status());
        }

        return new ConsentReceipt(
                consent.id(),
                consent.revision(),
                consent.status().name());
    });
}
~~~

Key contracts:

- `resolveForConsentManagement` verifies authority to manage the subject or representative relationship in the exact tenant. Never treat `subjectReference` as proof of authority.
- `lockOrCreateNotGranted` relies on a scope-unique key. If two transactions create concurrently, the repository must handle contention via database mechanisms and appropriate retries; do not merely check existence and then insert.
- Initial record creation must never produce a granted state. Unauthorized requests must roll back all changes.
- `withdrawIfNeeded` transitions to withdrawn and increments revision consistently. If already withdrawn, it creates no additional transition. It does not delete historical evidence.
- Current state, history, and outbox are committed together.
- Re-grant operations must lock the same scope or use a compatible concurrency mechanism while verifying a valid new choice. The skeleton does not implement that operation.
- Function success confirms recording the decision at the authoritative source. It does not prove every consumer has updated or every external effect has stopped.

In implementation, responses can include propagation status if the product distinguishes “recorded” from “confirmed processed at downstream parties”. Never report synchronous completion when only a message was emitted.

## 8. Enforcing at the Point of Data Usage

### 8.1. An Allow Decision Requires Exact Context

At the point of exporting, sending, or querying data, the system must evaluate:

~~~text
is the actor authorized to execute the task?
are the object and tenant correct?
which defined purpose does the task belong to?
which data fields are truly necessary?
what is the processing basis and its corresponding conditions?
if consent-based: do current scope and state permit it?
are any retention holds, usage bans, or expirations currently active?
~~~

An `ALLOW` result should not be reused for another task merely because the subject is the same. Results can bind to purpose, data scope, recipient, evaluated revision, and an appropriate short TTL. If immediate revocation effect is required, short TTL alone is insufficient; stronger state checking at the execution boundary is necessary.

When the decision source is unavailable, consent-dependent activities must not default to allow. Waiting, retrying, or denying must follow the contract; never silently continue on stale caches if mandatory conditions require current state.

### 8.2. Queues Should Carry References Rather Than Full Data When Possible

If a message embeds full email, behavioral profile, and consent flag at creation time, workers might process without re-checking the source. The message also becomes another data copy to manage.

A design can place `taskId`, `subjectId`, `purposeId`, scope, and needed references on the queue. Workers load minimal data after verifying conditions.

If embedding data in payloads is unavoidable, protect read access, retention limits, and invalid-task handling. Deleting the primary record does not automatically erase data copied into queues, temporary files, or dead-letter queues.

### 8.3. Checking Right Before Sending Still Has a Race Window

Simply calling `hasConsent()` before a network call does not provide atomicity:

~~~text
Worker checks: GRANTED
User withdraws and transaction commits
Worker sends to provider
~~~

You must define the **final authorization or handoff boundary** and how it interacts with withdrawal. For example, the withdrawal transaction and the dispatch-claiming transaction can share the same status record, lock, or version to establish order. Tasks authorized before withdrawal are classified as in-flight; tasks arriving after must be blocked.

A previously created dispatch record does not equal already-sent data. If policy requires canceling all tasks not yet truly handed off, workers must check cancelability at the handoff step and coordinate with the integration rather than treating every outbox item as sent.

Database transactions do not span external email systems or partners. Never promise absolute prevention of every post-commit effect solely via a database check. Truthfully define in-flight states, cancelability, unknown outcomes, and external confirmation mechanisms.

The goal is maintaining a verifiable rule on ordering and validity, handling outbound items per contract, while preventing unprocessed stale tasks from continuing indefinitely.

## 9. Propagation Scope: Replicas, Caches, Campaigns, and Partners

A system may hold data or processing permissions in multiple places:

| Storage or Usage Location | Risk After Consent Withdrawal | Control to Define |
| --- | --- | --- |
| Choice cache | Continues returning granted state | Revisions, invalidation, and point-of-use check strategy |
| Campaign lists | Stale list continues being used | Re-check before effect, mark excluded tasks |
| Analytics or feature store | Continues using data for consent-dependent purposes | Stop-use scope, deletion, or reprocessing per policy |
| Export files and staging | Data persists outside primary tables | Expiration, download authorization, and copy tracking |
| External providers | Unaware of change or mid-processing | Update commands, correlation IDs, confirmations, and retries |
| Backups and recovery environments | Restores old state, reviving permissions | Procedure to re-apply newer decisions before serving |

Do not treat a successfully sent message as proof that the receiver stopped processing. If policy requires confirmation, separately track emitted, received, applied, or intervention-needed states.

When a consumer receives revision 42 and then 41, it must not revert to the older state. When restoring a backup holding only revision 41, the system must replay effective subsequent decisions before allowing permission-dependent processing.

A minimal suppression list can prevent re-importing someone who withdrew. However, that list itself holds data or identifiers requiring protection, dedicated purpose, and retention rules. Never retain full profiles indefinitely just to power suppression checks.

## 10. Withdrawing Consent, Stopping Processing, and Deleting Data Are Distinct Operations

Do not implement every privacy request using the same flag or the same delete command.

| Operation | Business Objective | What Must Be Distinguished |
| --- | --- | --- |
| Withdraw consent | Stop relying on that consent decision | Does not automatically resolve all copies or activities under other bases |
| Stop a processing type | Block activity within defined scope | May not require deleting all transaction records |
| Delete or minimize data | Remove fields or copies no longer retained per policy | Must consider relations, derived data, and approved retention conditions |
| Export data for subject | Deliver exact data to verified requester | Must not export others' data or send to an unverified new address |
| Rectify data | Update accurate info and propagate as needed | Must not be used to spoof identity or erase decision history |

Retention schedules and legal-hold conditions must be determined by the applicable context. This lesson does not prescribe one universal retention period for all data types.

### 10.1. Do Not Turn Data Requests into Unauthorized Data Exfiltration

A “download all my data” endpoint still requires verifying the subject and data relationship. Do not trust a client-supplied `subjectId` and export the corresponding full profile.

For asynchronous jobs:

1. Verify the requester and representative scope if applicable.
2. Lock in target subject, scope, and purpose of the request.
3. Create a job with status, access permissions, and correlation ID.
4. Filter data by relationship, avoiding mixing in other people's information.
5. Check permissions when collecting results, not only when creating the job.
6. Deliver via verified channels and manage temporary file lifetimes.
7. Record appropriate audit trails without copying exported contents into logs.

Never let callers swap the destination email right before sending while skipping verification. If using tokenized download links, those links are capabilities requiring protection: bind scope, expiration, and usage limits or conditions by design. Delivery link choices do not replace validating file contents.

### 10.2. Data Deletion Requires Knowing Copies and Relationships

A delete on the customer table does not prove data vanished from search indices, analytics stores, export files, or providers. Workflows require an inventory of storage locations and per-location processing status.

Conversely, do not blindly purge references in ways that corrupt financial ledgers or erase evidence retained under defined policies. Classify data, active purposes, and anonymization/minimization techniques where appropriate.

If an account is deleted and later re-registered, do not automatically carry old decisions over to the new subject merely because the same email is reused. If re-adding withdrawn users to campaigns must still be prevented, the matching mechanism needs its own purpose, basis, and rules; never conflate new account profiles with old evidence.

## 11. Abuse Paths to Design Against

| Abuse Pattern or Logic Flaw | Why Standard Checks Fall Short | Protection Direction |
| --- | --- | --- |
| Send `marketingConsent=true` via profile edit API | User is authorized to edit profile while endpoint skips choice workflow | Separate commands and validate evidence source |
| Manage consent using someone else's ID | Authentication does not prove authority over subject | Object-level authorization and representative relationship |
| Use email consent to send SMS | Boolean fails to capture channel and scope | Bind exact processing scope |
| Self-label advertisements as “transactional notices” | Caller picks a laxer policy | Purpose bound to controlled functions and content |
| Import contacts defaulting to consented | Possessing data does not equal valid decision | Verify origin; keep unknown state when evidence is missing |
| Replay old grant command after withdrawal | Short-term idempotency cannot stop old permissions from reviving | Revisions, re-grant conditions, and fresh evidence |
| Use long-lived caches or tokens | Permission may already be withdrawn at source | Freshness checks matching enforcement point requirements |
| Delete from only one list | Data remains in campaigns, queues, or external parties | Track propagation scope and confirmations |
| Send data export to newly changed email | Account or contact field may be hijacked | Verify recipient to required assurance level |
| Restore backup then run workers immediately | Newer decisions have not been re-applied | Sync effective changes before serving |
| Log excessive evidence | Audit logs become a broad-access data store | Minimization, access control, and appropriate retention |

If choices are modified via browsers using session cookies, architecture-appropriate anti-CSRF protections are also required. A syntactically valid request does not prove the subject intentionally initiated the action. For unauthenticated preference-management links, tokens must be unguessable, tightly scoped, and never expandable into profile viewing or unintended permissions.

## 12. Testing by Prohibited Processing Outcomes

Tests must inspect both decision records and where data is actually used. HTTP 200 from a withdrawal endpoint does not prove workers stopped sending.

| Scenario | Action in Test Environment | What Must Be Proven |
| --- | --- | --- |
| No consent yet | Create subject without grant evidence, run consent-based campaign | Not selected or sent as consented |
| Wrong subject or tenant | Use valid ID belonging to another person or tenant | No choice modified, no unauthorized data disclosed |
| Wrong scope | Consent for email, try sending SMS or sharing with out-of-scope partner | No broadened interpretation |
| Account enters another recipient | Buy product with gift recipient's contact info | No automatic marketing consent granted for recipient |
| Withdraw after queuing | Create task at revision 41, withdraw at revision 42 before final auth boundary | Uncommitted tasks blocked per policy |
| Out-of-order messages | Consumer receives revision 42 then 41 | Stale state does not revert |
| Concurrent grant and withdraw | Synchronize two requests on the same scope | Authoritative ordering preserved, no lost update |
| Replay grant action | Replay old choice after withdrawal, even with new request key | Not treated as a new re-grant choice |
| Withdrawal retries | Resend multiple times or multiple workers process same event | State stays stable, no bogus transitions |
| Missing decision source | Make consent source unavailable at point of use | Activities needing active consent do not default-allow |
| Notice change | Add new scope then rely on old record | Applies compatibility rules or requires reconfirmation |
| External task in progress | Hand off before withdrawal, then send cancel and receive late result | Status reflects actual cancelability, no false completion |
| Import or recovery | Import stale copy or restore backup before running workers | Does not revive withdrawn permissions |
| Data export request | Create job for another subject or swap result recipient | No unauthorized export or misdelivery |
| Deletion and copies | Process request with queues, files, and secondary stores | Outcomes match policy per location, tracking pending items |

For concurrency, use synchronization barriers so transactions genuinely contend. Mock repositories do not prove locking, uniqueness, or rollback semantics. Test with databases and simulated infrastructure capable of exhibiting latency, duplication, and reordering.

Beyond current state, check:

- Do revisions and history match accepted decisions?
- Were any outbox events lost or stale events reapplied?
- Did workers actually send, export, or read data after losing permission?
- Do excluded tasks still retain unnecessary data in temp files or queues?
- Did downstream receivers confirm the change or only acknowledge a network call?
- Are activities under other bases blocked or allowed per their own policies?

You can add sequence-generation tests: grant, edit scope, withdraw, retry, expire, import, recover, and execute tasks. After each commit step, the current decision must never be replaced by stale evidence; every effect must carry valid scoped basis.

## 13. Audit Trails, Monitoring, and Feedback Information

A useful correlation chain:

~~~text
subjectId + purposeId + scopeId
  -> consentRevision
  -> processingDecisionId
  -> taskId or exportJobId
  -> downstreamAcknowledgement
~~~

Audit trails should help answer who requested, how the system decided, based on which revision, and how far data propagated within tracked scope. Never turn correlation chains into data access shortcuts: readers of history still require authorization.

Useful investigation signals:

- Tasks using stale revisions after source recorded a newer decision.
- Grant events lacking corresponding evidence source or notice reference.
- High rate of choice edits via staff accounts or import flows.
- Downstream receivers failing to confirm stop-processing within operational SLOs.
- Export files remaining accessible past configured lifetimes.
- Withdrawn decisions flipping to granted without a valid new choice.

Do not log full personal data in every audit event. Use references and minimal facts while controlling access to evidence stores.

UIs should accurately distinguish request statuses: received, recorded at source, propagating, or needing manual follow-up if the product tracks those steps. Feedback must reflect what the system actually achieved, especially with external integrations.

## 14. Self-Check Exercises

### Exercise 1: One consent flag for every activity

A system has a `consent=true` column. Email, SMS, and analytics services all use it to decide processing.

**Suggested answer:** The model fails to express which purpose, channel, and scope the subject authorized. You need an activity catalog, scope keys, and traceable notice versions. Also check permissions of calling services; never treat consent as generic access authority.

### Exercise 2: Withdrawal succeeded but worker still sends

The withdrawal API committed, while a worker uses a list built an hour ago without re-checking the consent source.

**Suggested answer:** The old list is only candidates, insufficient to prove current permission. Check at the defined authorization or handoff boundary, coordinate with withdrawal ordering, cancel unauthorized tasks, and track outbound tasks. Even checking once before a network call leaves a race window that needs explicit design.

### Exercise 3: Stale update arrives later

A consumer applied `WITHDRAWN` at revision 42, then receives `GRANTED` at revision 41.

**Suggested answer:** Do not reapply the stale update. Revisions must be compared within the same scope and authoritative source. If multiple writers exist, a conflict model is required; client-declared timestamps cannot replace that ordering.

### Exercise 4: Does deleting an account mean deleting all data?

A job deletes the account record, while export files, an analytics store, and a provider still hold data.

**Suggested answer:** Completion across the full scope cannot yet be claimed. You need a storage map, per-data-group policies, execution statuses, and confirmation mechanisms. Also avoid blindly deleting data retained under separate policies; you must explain what was deleted, stopped, or still in progress.

## 15. Key Takeaways

Personal data and consent evidence are assets bound to subject, purpose, scope, and time. Protecting data confidentiality alone does not guarantee data is used properly in business flows.

A verifiable design separates authorization from processing conditions, manages decisions by scope and revision, protects evidence provenance, and enforces checks where data is actually used. Transactions and idempotency preserve local consistency; outboxes, version checks, and downstream confirmations aid propagation; they do not automatically form an atomic transaction across every partner.

The core question is: **At the moment this data is used, what active basis does the system hold for the exact subject, purpose, and scope, and how is that basis kept consistent up to the real-world effect?**

# Identity archival

## 1. Retaining history without keeping access permissions

A contractor finishes a contract with an enterprise. They can no longer log into the project portal, yet past approval decisions still need to be explainable: who approved, in what capacity, and when. Deleting every record immediately breaks the link between history and subject. Keeping the account intact with credentials and permission groups leaves an unneeded access path open.

**Identity archival** is placing an identity profile whose active use has ended into controlled storage, retaining necessary information for defined purposes within an appropriate period. Archived records support historical lookup, auditing, or justified inquiries; they do not remain a source granting service access.

In IAM, archival sits within the identity lifecycle and relates to account closure, permission revocation, credential management, data retention, and data erasure. These activities must coordinate yet serve distinct goals. Moving a row to an `archived_users` table does not prove the account lost permissions or that data is properly governed.

This lesson uses an enterprise example with an IdP, directory, project portal, and audit store. State names, schemas, and workflows are illustrative designs, not a mandatory archival definition across all systems.

After this lesson, learners can:

1. Distinguish identity archival from suspension, permission revocation, deletion, and backups.
2. Identify data to retain, data to remove, and how to preserve historical links.
3. Design conditions to move profiles to archival without leaving active access paths behind.
4. Manage archive read access, retention periods, and justified deletion holds.
5. Prevent sync, JIT, or backup restores from reviving closed accounts.

## 2. Distinguish archival from closely related operations

| Operation | Primary goal | What cannot be inferred |
| --- | --- | --- |
| Suspend or disable | Temporarily block usage per policy | Sessions, tokens, and target accounts are necessarily invalidated |
| Deprovision | Remove or end unneeded accounts, relationships, and permissions | Which historical data must be kept and until when |
| Close or terminate | End account usage relationship per workflow | All data copies have been erased |
| Archive | Keep necessary historical records in controlled archival mode | Does not create login rights and does not mean permanent retention |
| Delete or purge | Remove data or resources within defined scope | An API success does not prove backups and out-of-scope copies are erased |
| Backup | Hold copies for disaster recovery | Does not replace historical lookup, retention, or access control systems |
| Pseudonymize | Reduce direct identifiability via replacement codes or references | Does not make data anonymous if still linkable |

NIST SP 800-63A-4 ties handling post-termination subscriber account information to documented retention and disposal requirements. Thus, closing an account is not a default basis for keeping all information indefinitely. [NIST: Subscriber Account Suspension or Termination](https://pages.nist.gov/800-63-4/sp800-63a/accounts/#subscriber-account-suspension-or-termination).

An account locked due to suspected compromise may still be in a valid usage relationship. That case should not automatically be interpreted as completed identity archival. Conversely, an archived profile must not reopen simply because someone completed a password reset flow.

## 3. Define the exact closure scope

One person may have multiple relationships in the same organization: employee, partner representative, project member, or separate administrator. Ending one relationship does not always mean ending all identities and accounts of that person.

For the contractor example, establish:

- Which contract and project memberships have ended.
- Whether independent relationships remain valid in the tenant.
- Which accounts belong in closure scope.
- Which admin accounts or special privileges accompanied the ended relationship.
- Which assets, tasks, and pending approvals need ownership transfer.
- Which historical data must be kept and in which systems.

Do not use email as the sole basis to sweep every account into one archival pass. Rely on managed identifiers and mappings within the right tenant and trust domain.

Workloads must also be distinguished from the person who created them. When an owner leaves, still-needed service accounts may require ownership transfer, rotating related credentials, or closing out-of-purpose workloads. Never delete a production service just because its creator's name appeared in a contract termination event.

Clear scope prevents two opposite mistakes: missing accounts that must close, and erroneously closing a relationship that remains valid.

## 4. Conditions so archival leaves no active access path

### 4.1. Permission revocation must take real effect

Access blocking must begin at termination time or risk-response workflow trigger, without waiting for archival storage to finish. When pre-revocation permission evidence is needed, record states and events in the workflow rather than extending access for someone whose authority ended just to finish exporting a record.

Before marking a profile archival-complete, designs must verify access paths within the committed scope:

| Path or object | What to verify |
| --- | --- |
| Login at IdP and directory | Blocking state effective, alternative login paths reviewed |
| Local accounts in applications | No local password path left to bypass blocked SSO |
| Application sessions | Sessions revoked or no longer accepted per chosen enforcement mechanism |
| Access tokens and refresh tokens | Scope, revocation capability, and validity windows handled per policy |
| API keys, personal access tokens, SSH keys | Credentials attached to account handled at exact target systems |
| Memberships and direct permissions | Roles, groups, direct grants, and special rights evaluated |
| Pending recovery and invitations | No tokens or flows left capable of unexpectedly reopening access |
| App grants and delegations | Existing delegated access permissions reviewed separately |

An issued JWT does not alter itself when a profile becomes `ARCHIVED`. Clearing cookies in one browser does not invalidate tokens across devices. Enforcement may need current status checks, grant revocation, or token lifetime caps; choices depend on architecture and latency requirements.

### 4.2. Store closure evidence, not still-usable entitlements

The archive may store events stating a role was once granted and revoked, if an appropriate purpose exists. It must not store a membership configuration that could sync back as an active desired state.

Similarly, credential reference IDs or revocation events can be kept for auditing. Never copy passwords, OTP seeds, recovery codes, private keys, or still-usable tokens into archive packages just to have a "complete copy."

If a target system has not finished processing, the profile can be staged for archival and data protected, while completion status reflects missing items. Never flip a label to "safely archived" just to close a ticket while a critical permission remains unverified as ended.

## 5. Select retained data by purpose

Practical guidance is to identify which historical questions need answering, then select minimal data supporting those answers. Never start by copying the entire users table and every joined table.

| Data category | Considerations in archived profile | Notes |
| --- | --- | --- |
| Internal identifier and scope | Keep sufficient reference to link events within needed scope | Never reuse ID for another subject |
| Termination details | Keep timestamp, decision source, scope, and appropriate reason code | Limit sensitive details not serving lookup purposes |
| Permission history | Keep authoritative events or summaries of past permissions | Separate from active entitlement provisioning configs |
| Target system mappings | Keep items needed for reconciliation or explaining history | Define retention, read permissions, and disposal when no longer needed |
| Personal info | Keep only attributes truly needed with defined basis and period | Name, email, or ID numbers need not accompany every event by default |
| Proofing evidence | Manage per specific evidence policy | Never copy ID photos or biometrics to archive by default |
| Credentials and secrets | Revoke and purge per matching workflow | Never keep secrets for convenient account reopening |
| Business documents | Handle per ownership and retention of business systems | Archiving an identity does not erase contracts, invoices, or project designs |

For instance, knowing who approved a design document may require the subject reference, timestamp, role at approval time, and approval event. It does not necessarily require ID document photos or a list of every phone number the person ever used.

Data in other stores does not lose governance responsibility just because it sits outside the archive. If proofing evidence, mailboxes, or application logs carry separate retention policies, orchestration records must know which system is responsible rather than claiming one archive package covers all user data.

## 6. Preserve history without misattributing to new users

### 6.1. Historical identifiers must not be reassigned

Past events must keep referencing the exact subject within their scope. If an old user ID is reassigned to a new hire, reports may display the new person as having performed past actions.

In SCIM, RFC 7643 specifies resource `id` as a stable identifier that must not be reassigned. Distinguish that from usernames or emails, which may be subject to different reuse policies. [RFC 7643: Common Attributes](https://www.rfc-editor.org/rfc/rfc7643.html#section-3.1).

The non-reassignment rule does not mean keeping entire personal profiles forever. Non-reusable IDs can be maintained alongside minimal linking data while separately managing retention or removal of identifying attributes by purpose.

### 6.2. Historical display labels need scope

If reports always look up current names to display all past events, name changes or profile deletions can make reports confusing. A design can capture necessary historical labels at event time or use an access-controlled historical lookup service.

However, a historical label can still be personal data. Decide which reports genuinely need names and which need only a subject ID or a "closed account" label. Never copy full names and emails into every system merely for display convenience.

When correcting an error in an archived record, preserve a trail of the correction and reason. Never silently alter the author of a past event to match whoever currently holds the same username.

### 6.3. Pseudonymization is not anonymization

If an archive uses replacement codes yet a mapping table remains capable of re-identifying individuals, the data remains linkable. Mapping tables require dedicated access controls and lifecycles.

Hashing emails or ID numbers does not guarantee anonymity. Guessable values or values reused identically across systems still allow lookup and correlation. Choose measures based on actual linkability-reduction goals rather than merely renaming a column to `anonymous_id`.

## 7. Designing archive records and operational blocking markers

Not every system needs a physically separate archival store. However, semantically separate records serving history from records able to participate in authentication or authorization.

An illustrative structure using hypothetical data:

```json
{
  "archiveId": "archive-demo-009",
  "tenantRef": "tenant-demo-A",
  "subjectRef": "identity-demo-042",
  "archiveState": "SEALED",
  "closureDecisionRef": "closure-demo-018",
  "closureVersion": 12,
  "accessState": "DENIED",
  "revocationEvidenceRef": "revocation-report-demo-018",
  "historyPackageRef": "archive-object-demo-009",
  "manifestRef": "manifest-demo-009",
  "retentionItems": [
    {
      "category": "identity-closure-history",
      "policyRef": "retention-policy-demo-v3",
      "eligibilityStatus": "NOT_DUE",
      "holdRefs": []
    }
  ],
  "readPolicyRef": "case-scoped-archive-reader"
}
```

This is a self-defined application schema. Real systems also need timestamps, acting person or service, per-target status, expiration rules, and appropriate integrity checks. `accessState` is a tracking result; actual blocking must still be enforced at access points.

A **tombstone** is a minimal record indicating a resource or relationship ended, alongside info needed to handle references and late tasks. It is not a full profile copy and still needs an appropriate data policy.

Tombstones help reject stale update commands trying to set an account back to active. Code must enforce that rule; the mere presence of an `archived_at` column does not prevent connectors from overwriting state.

## 8. Archival transition workflow

```mermaid
flowchart TD
    A["Closure decision within defined scope"] --> B["Block access and handle related permissions"]
    B --> C["Record per-system results and missing items"]
    C --> D["Select historical data by purpose and retention"]
    D --> E["Create archive package with manifest and references"]
    E --> F["Verify completeness, integrity, and readability"]
    F --> G{"Eligible to close workflow?"}
    G -->|"No"| H["Hold pending state and resolve gaps"]
    G -->|"Yes"| I["Seal archive and blocking markers in operational systems"]
    I --> J["Minimize or purge operational data per plan"]
    J --> K["Monitor access, expiration, and holds"]
    K --> L["Dispose data once retention end criteria met"]
```

### 8.1. Lock down an explainable scope and version

An archive package must know which identity, relationship, and point in time it reflects. If the workflow spans a longer duration, additional revocation events or missed accounts may emerge. Append them using a versioned mechanism without invalidating the meaning of earlier records.

A manifest can describe retained items, export source, reference IDs, versions, and check results. Never put secrets into manifests. A hash helps detect tampering when backed by a trusted comparison reference, yet a hash alone does not prove the data source was right or the exporter held authority.

### 8.2. Do not delete source before verifying the archive

If opting to move data instead of only flagging state, verify the archive package contains expected contents and is readable using maintained tools. A non-zero file size does not prove all fields, events, or working decryption keys are present.

Once the archive is accepted, operational data minimization runs under its own plan. Never cascade-delete relational references without evaluating business data constraints.

### 8.3. Handle duplicate tasks and state changes

Local transactions can persist the archive decision, accepted manifest, minimal state, and sync intents. External operations require retries, idempotency, and reconciliation; never assume directory, object storage, and applications share one transaction.

Illustrative pseudocode for sealing the profile:

```text
finalizeArchive(actor, tenant, request):
    authorize(actor, tenant, "identity:archive")

    begin transaction:
        identity = loadCurrentIdentity(tenant, request.subjectRef)
        requireExpectedLifecycleVersion(identity, request.expectedVersion)
        requireClosureDecisionStillApplies(identity, request.closureRef)
        requireMandatoryRevocationResultsAreSufficient(identity)
        requireArchivePackageAccepted(request.packageRef)
        requireCurrentRetentionPlanApproved(request.retentionPlanRef)

        if sameArchiveAlreadyFinalized(request.archiveKey):
            return authorizedExistingResult(request.archiveKey)

        recordArchiveReferencesAndClosureState(identity, request)
        recordMinimalBlockingState(identity)
        appendArchiveAuditEvent(actor, identity, request)
        appendApprovedCleanupIntents(identity, request)
    commit transaction

    return archiveResultWithTrackedFollowUp
```

The pseudocode does not execute deletion directly. Each cleanup task must re-check current policy and conditions, especially if legal/data holds appear or scope changes. Completing the seal step does not replace evidence that subsequent tasks finished.

## 9. Protecting the archive store by least privilege

### 9.1. Reading the archive is a separate permission

Support staff may need to know an account is closed without viewing full history or personal details. Auditors may need specific events of one tenant and case, without searching every profile.

RBAC and ABAC can combine to restrict by role, tenant, purpose, case, and time. Rights to read, export, decrypt, modify retention policies, and execute purges should be separated by accountability and risk.

A service account writing archives does not implicitly need permission to reopen accounts. A login authorization service also does not implicitly need permission to read documents or data inside historical storage.

Meaningful access should be appropriately logged: who read or exported, which scope, for what purpose, and what outcome. Archive download links must control recipients and lifetime; never use a long-lived shared link as the sole access control mechanism.

### 9.2. Preserve confidentiality, integrity, and usability

Data must be protected in transit and at rest with appropriate key management and decryption rights. If the store uses immutability or WORM/tamper-resistance, still govern who holds configuration rights, durations, and external exports.

Immutability does not automatically solve privacy. Locking data against modification for too long can prevent executing chosen disposal policies. Design data units and retention lifetimes before applying retention locks.

OWASP recommends minimizing sensitive data in logs, protecting access permissions, and governing copy lifecycles. Apply the same mindset when selecting log slices for archive records: retain needed evidence without turning the store into a concentration of secrets. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

Archives must also remain readable later: formats, schemas, keys, and lookup tools must be maintained. A surviving package that cannot be decrypted or parsed fails audit purposes.

## 10. Retention periods and justified hold requirements

### 10.1. Set retention per data category

No single retention period fits all IAM records. Policies must reflect usage purpose and requirements applicable to the organization, data category, and system. This lesson avoids prescribing fixed day or year counts for examples.

A retention plan should define:

| Element | Questions to answer |
| --- | --- |
| Data category | Account closure info, permission history, logs, or proofing evidence? |
| Purpose and basis | Retained to serve what concrete need, and who is accountable for confirming it? |
| Retention start trigger | From relationship end, event timestamp, or another business milestone? |
| Duration and review | When is it eligible for removal, and when must it be re-evaluated? |
| Copy scope | Which primary stores, exports, indices, caches, backups, and external systems apply? |
| Disposal method | Deletion, field minimization, mapping removal, or another accepted measure? |
| Execution evidence | How does the system store results and unfinished items? |

Two categories in the same profile can have different periods. Never keep ID document photos just because an audit event needs to survive longer.

OWASP emphasizes that retention disposal must account for logs, temporary data, and copies or exports. This avoids leaving the same data sitting in an unmanaged downloaded report after purging the primary store. [OWASP: Disposal of Logs](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#disposal-of-logs).

### 10.2. Holds are a distinct state, not forever-retention for everything

An authoritative data-retention demand, commonly called a hold, can temporarily pause disposal of a scoped set of data for a specific case or obligation. The workflow must record the authorizing party, scope, reason, timestamp, and review or termination conditions.

Never interpret a hold for one case as license to retain all data on that person or across all tenants. Out-of-scope data continues under its matching policy. Holds also never restore the subject's login rights.

When a hold ends, recompute retention eligibility per approved rules. Never automatically restart the entire retention clock merely due to a status update unless policy explicitly requires it on solid grounds.

The IAM team enforces hold and disposal decisions within systems; parties accountable for the underlying request must verify its basis. Never allow an arbitrary flag submitted by an end user to disable deletion indefinitely.

## 11. End of retention and copy management

Reaching expiration does not mean deleting immediately without checks. Before disposal, confirm data category, current policy, active holds, job authorization, and processing scope.

Conditions must be checked close to execution time. If a new hold appears while a job runs, coordination mechanisms are needed to halt subsequent steps per scope and log processed parts. A single boolean check at the start of a long-running job fails to resolve this race.

Distributed erasure is rarely atomic across all systems. Track separately:

- Data in primary archive stores and related object versions.
- Search indices, caches, thumbnails, or extracted data.
- Case exports and copies managed by other units.
- Data at service providers within integration contract scope.
- Backups, snapshots, and workflows ensuring expired data does not return to active use.

Never claim "all data deleted" after deleting one SQL row. Reporting must reflect completed scope, items pending per copy lifecycles, and needed tracking evidence.

If using cryptographic erasure to render data unreadable, verify key scope, key copies, and data existing in other forms. Never destroy a key shared across multiple profiles or retained data merely to dispose of one identity.

Final outcomes may leave a minimal trail noting disposal occurred, if backed by appropriate purpose and lifetime. That trail must not reconstruct the full removed information.

## 12. Prevent sync and restores from reviving identities

### 12.1. SCIM DELETE is not proof of complete data erasure

RFC 7644 allows a service provider not to permanently hard-delete resources upon DELETE, though deleted resources must be treated as gone via the API per protocol requirements. Therefore, check each target system's retention and erasure behavior rather than inferring it from HTTP responses. [RFC 7644: Deleting Resources](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.6).

SCIM defines no universal archival state across products. `active: false`, DELETE, and vendor-specific archive features can behave differently. Connectors need explicit mappings and verification criteria per target.

### 12.2. Block stale tasks and unintended JIT

After closure, an old HR event or retry job may still carry active status. Workers must check current lifecycle state and version before applying; never let stale payloads overwrite closure markers.

If the user can still log in at another IdP, application JIT must not automatically recreate a terminated membership simply because authentication succeeded. Successful authentication does not prove an authorized relationship remains.

Returning to work requires a new business decision and a controlled reconciliation workflow. Historical links can be connected when justified, while permissions, relationship duration, and authenticators are evaluated under current policy. Never unpack an archive and restore all old groups and credentials.

### 12.3. Backup restores must reapply closure state

A backup created prior to account closure may contain active status and old credentials. Restoring directly into a user-serving environment can reopen closed accounts.

Recovery workflows need staging/control zones, sufficiently fresh lifecycle decision sources, and reconciliation steps before opening services. Blocking, revocation, and due-disposal decisions must be reapplied within appropriate scope.

Sources holding closure decisions or data-disposal lists must also be protected and recoverable; never rely solely on the old backup currently being restored. Restoring decryption keys is also no reason to bring past-due data back into use.

## 13. End-to-end example: archiving a contractor profile

Suppose a contractor with internal identifier `identity-demo-042` participated in project Alpha and approved several design changes. After contract end, the enterprise still needs to look up those approvals within defined retention policy.

| Event or request | Handling in illustrative design |
| --- | --- |
| Contract ends | Finalize exact relationship, block access paths, and orchestrate revocation of linked accounts |
| One app retains active sessions | Keep incomplete status, handle session validity; never treat IdP lock as sufficient |
| Need author of past approvals | Retain historical reference and minimal needed info, with appropriate read access |
| ID document photos in proofing system | Handle per separate policy; never auto-copy into identity archive |
| Contractor created a still-used pipeline | Transfer ownership and handle related credentials per workload management decision |
| Archive package created and verified | Record manifest, scope, version, retention, and permission closure state; then run approved cleanup |
| A case requires holding a set of events | Apply scoped hold, log basis, and do not reopen contractor permissions |
| Historical lookup requested | Check reader, tenant, purpose, and scope; log read or export |
| Stale active event arrives late | Reject or ignore by version and lifecycle state; do not re-grant membership |
| Contractor returns under a new contract | Execute new onboarding, authoritative identity reconciliation, and permission grant for current needs |
| Portion of data reaches disposal time | Check holds and process per data category, tracking copies as well |

The desired outcome is that history stays explainable as long as needed, old permissions hold no effect, and out-of-purpose data is disposed per policy. Measure these three outcomes separately.

## 14. Completion criteria and operational accountability

An archival workflow needs owners for closure decisions, per-app revocation, data storage, read authorization, and expiration disposal. Assigning everything generically to "IAM" risks leaving exports or out-of-directory accounts unattended.

Practical criteria before marking complete include:

1. Scope of closed subject, tenant, and relationships is clearly defined.
2. Mandatory access paths verified, with gaps handled proportional to risk.
3. Retained data has clear purpose, retention class, and accountable owner.
4. Archive package is readable, carries source references, and has appropriate integrity checks.
5. Credentials are unusable and never copied into the store for convenient reopening.
6. Permissions to read, export, and edit store policies are restricted and audited.
7. Sync, JIT, and backup restores include safeguards against unintended re-granting.
8. Operational data, copies, and due data have trackable disposal plans.

Useful indicators include profiles with unconfirmed permission revocation, unreadable archive packages, unauthorized access attempts, overdue data volumes, unowned holds, and unintended account recreation events.

Identity archival achieves its goal when the organization keeps the exact history required, in the right scope and timeframe, while isolating that history from any mechanism capable of granting active permissions. It is part of data and identity lifecycle governance, requiring coordinated design alongside permission revocation and end-of-life data handling.

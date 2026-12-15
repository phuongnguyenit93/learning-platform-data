# PAM admins auditing themselves

## 1. The problem: the operator in control also signs off the check

PAM admins administer the privileged access control system: vault configs, approval policies, connectors, session recording mechanisms, and related administrative permissions. Consequently, PAM admins are themselves privileged subjects requiring oversight.

The anti-pattern occurs when the same person can alter how PAM operates, select the evidence, evaluate that change, and conclude that controls remain effective. When that happens, reports may look formally complete yet lack a sufficiently independent party to spot discrepancies.

For example, an administrator temporarily disables session recording while troubleshooting, then exports a report of recorded sessions and signs off that "all administrative sessions are monitored." The report matches the selected data, yet fails to prove completeness of actual activity.

The core issue is not assuming PAM admins are dishonest. People overlook their own mistakes, face pressure to restore services, or interpret risk-acceptance conditions differently. A sound verification mechanism must retain value even when operators err, face conflicts of interest, or deliberately conceal actions.

In this lesson, "independent audit" means inspection and conclusion by a subject who does not evaluate work they own, has appropriate access to evidence, and maintains a sufficiently independent reporting line. This is a control design principle; it does not imply internal audit must execute every daily review.

After this lesson, learners should be able to:

- Identify privileges allowing PAM admins to control both behavior and evidence.
- Distinguish operational self-checks, security monitoring, resource-owner reviews, and independent audits.
- Design separation of duties suited to organizational scale.
- Build an evidence chain sufficient to inspect completeness, config changes, and finding closure.
- Handle emergency exceptions while preserving accountability.

## 2. Which activities still require PAM admin participation?

A PAM review struggles for quality if operations teams are excluded entirely. PAM admins generally understand permission flows, credential rotation mechanics, connector errors, recording limits, and recent changes.

PAM admins providing information or running self-checks does not automatically create the anti-pattern. Conflict arises when they simultaneously hold final authority over inspection scope, accepted evidence, and conclusions regarding their own work.

| Activity | What PAM admins can perform | Independence requirement to ensure |
|---|---|---|
| Connector health checks | Run checks, gather errors, propose fixes | Failures causing control loss must be visible to stakeholders |
| Explaining vault configs | Supply configs, explain intent and impact | Reviewers can verify against authoritative sources |
| Exporting requested data | Assist technical extraction per agreed scope | Must not omit records or supply cherry-picked slices |
| Investigating privileged sessions | Clarify operational context, contact system owners | Must not self-certify their own behavior as valid |
| Remediating findings | Fix configs, revoke rights, add monitoring | Re-tester and finding closer differ from the fixer |
| Evaluating control effectiveness | Provide input, challenge technical inaccuracies | Must not sign final conclusions on controls they manage |

Distinguish four tiers of work:

1. **Operational self-checks:** the PAM team confirms services run, rotation jobs execute, sessions open, and errors get handled. This provides useful signals.
2. **Security monitoring:** monitoring teams watch for anomalous events, permission changes, missing logs, or sessions needing investigation.
3. **Resource-owner or control-owner reviews:** confirm access remains necessary, approvers were right, and exceptions stay justified.
4. **Independent audit:** assesses design, execution, and control evidence within a defined scope.

A read-only account does not make its user independent if they still evaluate their own work. Conversely, someone independent by job title who receives only screenshots handpicked by the auditee still lacks conditions for a trustworthy conclusion.

## 3. Why do PAM admin privileges create major conflicts?

A PAM system can centralize many control points inside one management plane. Depending on product and architecture, one PAM admin or admin group can affect:

- Who can request access and who approves.
- Which rights are standing versus JIT.
- Which credentials enter the vault and get rotated.
- Which sessions pass through proxies, get recorded, and what data is saved.
- Who can read, delete, or change retention of evidence.
- Which connectors are active, paused, or excluded from scope.
- Which emergency accounts exist and who may use them.
- Access to PAM's own reports and administration tools.

Never assume a product lets one account do all of these automatically; inventory actual rights. However, each combination below warrants scrutiny because it can erode independence:

| Privilege combination | Resulting risk | Reasonable separation |
|---|---|---|
| Edit policies and self-approve changes | Self-legitimizing control relaxation | Control owner approves; operator implements |
| Exercise privileges and self-review own sessions | Deciding which of one's own behaviors are acceptable | Reviewer differs from session actor |
| Administer log sources and monopolize log delivery | Can omit unfavorable parts or hide gaps | Reviewers access independent sources with completeness checks |
| Modify retention and manage evidence store | Can shorten investigation windows | Storage permissions, retention locks, and change approvals segregated |
| Remediate and self-close findings | Incomplete fixes marked as done | Re-tester verifies prior to closure |
| Create reviewer accounts and use them personally | Two accounts, one human deciding | Bind human identity to actor |

These relationships must also be checked outside PAM. For instance, OS admin rights on recording servers, cloud admin rights hosting logs, or IdP admin rights can let someone bypass separation configured inside the PAM UI.

Splitting two roles inside PAM while assigning both roles to the same person does not solve the conflict. Separating two people while giving one permission to reset or hijack the other's login without extra controls can also defeat separation.

## 4. A typical scenario

An enterprise uses PAM to manage production server admin accounts. The PAM team both operates the vault and builds monthly audit reports. The person preparing reports also holds permissions to configure session recording.

During an incident, this person lets some connections take a fallback access path. Session recording policies were not applied to that path. The change was described as "temporary," yet lacked an explicit end time.

At month-end, the report is exported from successful recordings. Sessions lacking recordings do not appear in that dataset. The report owner sees every recording plays back cleanly and concludes session monitoring passes requirements.

The failure chain contains multiple links:

1. One person holds rights to alter controls.
2. Another party did not verify the change's impact and deadline.
3. Report input included only successfully recorded sessions.
4. No reconciliation occurred against session-open events or target login logs.
5. The implementer also concluded the control was effective.
6. Nobody was assigned to track whether the fallback path remained open.

The easily missed flaw is step 3. Even if recordings sit in immutable storage, that recording set fails to prove every in-scope session was recorded.

Better design stores access requests, approvals, grants, session starts, and session ends separately, while tracking recording status. Reviewers reconcile across sources by ID and time, investigating discrepancies before drawing conclusions.

Not every connection produces the same recording format. An interactive UI session, API call, and service credential retrieval require different evidence. Control scope must specify which subjects require video/terminal recording and which are checked via events or target system logs.

## 5. Designing separation of duties from actual permissions

### 5.1. Identify which decisions must be separated

Do not start with a complex org chart of job titles. Identify sensitive decisions:

- Who proposes privileged access policy changes?
- Who accepts risk and business operational impacts?
- Who executes changes?
- Who verifies changes were deployed properly?
- Who inspects evidence periodically?
- Who may accept exceptions or residual risk?
- Who may close findings post-remediation?

One person can perform multiple fitting operational tasks, yet should not self-approve or independently sign off on their own sensitive actions.

Also inspect backups/delegates, service accounts, and inherited group permissions. If an employee assigned as reviewer still inherits a PAM admin role via another group, the paper role matrix fails to reflect reality.

### 5.2. Reference responsibility matrix

The table below illustrates one division of duties; team names and headcounts can vary by organization.

| Task | PAM operator | Resource/control owner | Security monitoring | Assigned reviewer/auditor |
|---|---|---|---|---|
| Propose technical config | Executes | Supplies requirements | Inputs monitoring needs | May evaluate design |
| Approve relaxing access controls | Never self-approves | Decides within authority | Provides risk input as needed | Inspects afterward per scope |
| Deploy configuration | Executes | Monitors outcomes | Monitors sensitive changes | Reads evidence during audit |
| Review PAM operator sessions | Explains context | Confirms business need | Investigates anomalous signals | Another person performs assigned review |
| Remediate findings | Executes technical fixes | Owns risk resolution | Watches for recurrence | Re-tests per scope |
| Close findings | Supplies evidence | Confirms actions within scope | Confirms monitoring aspects if relevant | Verifies and closes per defined workflow |

Security monitoring is not automatically an independent auditor. If they also administer the log pipeline under assessment, that piece still requires another checker or suitable compensating control.

Likewise, do not turn auditors into daily operational approvers. If independent assessors directly decide and operate controls, they may end up auditing designs they own next cycle. Advisory, operational, and attestation roles must stay clearly separated.

### 5.3. Grant reviewer permissions under least privilege

Reviewers need to see in-scope evidence, not full PAM administration rights.

Permissions may cover reading relevant configs, change history, request/approval events, grant/revocation logs, and authorized recordings. Never grant rights to read plaintext credentials just because someone is an auditor.

Recordings and logs can contain sensitive data. Viewing rights should be scoped by subject, timeframe, and purpose; viewing, downloading, or exporting data must itself be logged.

When an inspection requires elevated access, grant JIT with fitting duration and approval. JEA or feature restrictions help reviewers run only needed inspection actions. Granting audit rights must not open a new path to standing privilege.

## 6. How independent must evidence be?

### 6.1. Separate activity generators from evidence modifiers

A common architecture ships PAM events to a collection pipeline and evidence store managed by another team. PAM admin rights do not automatically entail modifying or deleting archived logs at the destination.

```mermaid
flowchart LR
    A["PAM operator makes change"] --> B["PAM emits events"]
    B --> C["Collection pipeline"]
    C --> D["Protected evidence store"]
    E["IdP and target systems"] --> C
    D --> F["Authorized reviewer"]
    F --> G["Findings and remediation requests"]
    G --> A
    H["Control owner approves"] --> A
```

The diagram shows logical responsibilities. To evaluate independence, still verify who holds rights on every component, including cloud accounts, OS hosts, CI/CD pipelines deploying collectors, and encryption keys.

"Sending logs to SIEM" is insufficient if PAM admins still administer the SIEM, edit ingestion rules, or delete indices holding their own data. Examine the full permission chain and ability to disrupt evidence flows.

### 6.2. Distinguish integrity from completeness

**Integrity** answers: have stored records been altered?

**Completeness** answers: were all required in-scope events actually collected?

A file with a valid checksum can still have dropped records before checksum calculation. A storage bucket with retention locks can still miss events if an agent was stopped or log sources disabled.

Therefore, combine appropriate controls:

- Protect archives against unauthorized modification or deletion per chosen storage model and features.
- Monitor collector health, backlogs, forwarding errors, and latest event timestamps.
- Detect changes to audit configs, filters, retention, and store permissions.
- Reconcile access requests, PAM sessions, and target system logins.
- Synchronize clocks and store both event time and ingest time where possible.
- Record data source, query version, and time range when exporting reports.

Never conclude "concealment occurred" solely from a single log gap. A gap is an issue requiring investigation; causes may be technical bugs, valid maintenance, timezone errors, or deliberate actions. Additional evidence is needed to tell them apart.

### 6.3. Minimum evidence set for a sensitive change

For a PAM policy change, a record may comprise:

| Evidence group | Required contents | Question reviewer answers |
|---|---|---|
| Request | Purpose, scope, resources, requester | Why was this change necessary? |
| Approval | Approver, timestamp, conditions, duration | Did an authorized person approve before execution? |
| Before/after config | Old and new values or verifiable diff | What exactly changed? |
| Deployment event | Actor identity, account, timestamp, outcome | Who actually deployed it? |
| Effectiveness check | Allow/deny tests, grant/revocation tests, logging status | Does the control work as intended? |
| Exception closure | Expiration, rollback, or authorized renewal decision | How was the temporary change concluded? |

If a tool cannot generate all evidence types, clearly document the limit and design supplemental collection. Never stamp "PASS" in place of missing evidence.

## 7. Review process to avoid self-auditing

### 7.1. Define scope and data sources

Before sampling, reviewers must know the activity population to inspect, such as:

- Every approval policy change during the period.
- Every PAM admin role assignment.
- Every break-glass account usage.
- Privileged sessions within mandatory recording scope.
- Reads or exports of credentials flagged sensitive.
- Changes to log sources and evidence stores.

Scope needs timeframes, systems, identity groups, and accepted exclusions. When testing only a sample, conclusions must state sample limits; never turn a handful of sessions into a blanket claim that all activity is compliant.

### 7.2. Check conflicts before assigning reviewers

Match human identities, not just account names.

One person may own a standard account, an admin account, and an emergency account. Comparing username strings alone can treat three accounts as three distinct people.

For service accounts, identify owners, pipeline editors, and secret retrievers. The service owner may not have personally executed every call, yet remains the accountable point to record.

When conflicts emerge, reassign the reviewer or apply defined compensating controls. Never let someone re-pick samples to dodge conflicted work and still label the result an independent full-scope review.

### 7.3. Reconcile data rather than reading summary reports alone

Suppose a session under mandatory recording shows these fields:

```yaml
sessionId: session-demo-204
actorPersonId: person-demo-17
actorAccount: pam-admin-demo
targetAsset: server-prod-demo
requestId: request-demo-618
approvalId: approval-demo-392
startedAt: "2026-10-15T02:10:00Z"
recordingRequired: true
recordingState: missing
changeId: change-demo-087
```

This is illustrative data, not a mandatory product schema. Reviewers must reconcile at least:

1. Does the request exist for the right asset and timeframe?
2. Did the approver hold proper authority without conflict?
3. Did granted rights match the request, duration, and policy?
4. Did the session actually start in PAM and on the target system?
5. Why is the recording missing? Was there an approved exception?
6. Were privileges revoked after the session or upon expiration?
7. Did related changes weaken controls on other sessions?

Not every source shares a common sessionId. When correlating by identity, asset, and timestamp, record confidence levels, clock skew, and cases that cannot be matched with certainty.

### 7.4. Conflict-detection rules in pseudocode

```text
for each review_item in review_scope:
    actor = resolve_person(review_item.actor_identity)
    reviewer = resolve_person(review_item.reviewer_identity)

    if actor is unknown or reviewer is unknown:
        flag("IDENTITY_NOT_RESOLVED")
        require_manual_review()

    else if actor == reviewer:
        flag("SELF_REVIEW_CONFLICT")
        assign_independent_reviewer()

    if review_item.affects_audit_configuration:
        require_change_evidence()
        require_independent_verification()

    if review_item.recording_required and review_item.recording_missing:
        flag("MISSING_REQUIRED_EVIDENCE")
        investigate_exception_or_collection_failure()
```

These rules detect signals needing handling; they do not automatically adjudicate fraud. Comparing identities does not catch all collusion, account sharing, or service-account misuse. Combine with login controls, account permissions, and investigative context.

### 7.5. Close findings via re-testing

PAM admins implement fixes and supply evidence. Reviewers re-test against agreed criteria, such as:

- Policy restored with change history.
- New in-scope sessions generate required evidence.
- Log collection flows and log-loss alerts tested.
- Conflicting reviewer/admin permissions separated.
- Temporary exceptions expired or properly renewed under authority.

If historical gaps cannot be recovered, explicitly record the missing evidence. Fixing configuration today does not recreate yesterday's unrecorded session.

Closing a finding confirms remediation meets criteria or residual risk was accepted by authorized decision-makers. It does not erase history of the old finding.

## 8. Difficult real-world cases

### 8.1. Small team with only one PAM admin

Having one operator does not mean that person must be the sole reviewer. System owners, security managers, a technical peer from another team, or an external assessor can execute checks aligned with competence and authority.

Compensating controls can include shipping logs to a store managed by someone else, control-owner approval for sensitive changes, alerts routed directly to independent recipients, and risk-based periodic reviews.

If the organization cannot yet achieve desired independence, document limitations, compensating scope, risk acceptor, and review date. Never mark "duties separated" merely because one admin uses two different accounts.

### 8.2. Emergency incident handling

During incidents, organizations may need break-glass privileges or rapid config changes. Procedures should pre-define who activates, scope, duration, notifications, and post-event review requirements.

The person who used emergency rights supplies narrative and rationale, yet someone else inspects appropriateness. If pre-approval was impossible under defined emergency conditions, evidence must reflect that; never backdate approval timestamps to make records look pre-approved.

Even if session recording failed, logs may survive at the IdP, target OS, cloud platform, or change-management tool. Those sources assist investigation yet do not automatically equal missing recordings.

### 8.3. Vendor-operated PAM

Outsourcing operations does not eliminate control accountability. Know what rights the vendor holds, who internally approves access, where evidence resides, and who can access it during investigations.

Vendor reports provide useful input, yet do not replace verifying service scope, exceptions, and privileged activities touching organizational environments. Avoid scenarios where a vendor operates PAM, selects logs, and self-certifies all their own activity as compliant.

### 8.4. Reviewer needing technical help from PAM admins

Assistance is normal, especially for complex data queries. Sound practice agrees on query scope, saves filters and export timestamps, notes data sources, and enables reviewer cross-checks.

If PAM admins must run queries due to tool permission constraints, reviewers can witness execution, cross-check results against independent sources, and document access limits. Never conceal this dependency in conclusions.

### 8.5. Reviewing the storage or monitoring team itself

When inspection shifts to the log pipeline, SIEM, or evidence store permissions, those teams become the auditees. Independence cannot rely solely on team names.

Re-apply the principle: control executors or owners supply information; someone else with proper authority and skill evaluates, re-tests, and concludes. Independence must be assessed per control and per assignment.

## 9. Fixes that sound right yet keep the anti-pattern alive

| Practice | Why it falls short | Necessary adjustment |
|---|---|---|
| Give admin an extra auditor account | Human identity and conflict remain unchanged | Assign a different reviewer and verify actual roles |
| Just require admins to sign attestations | Adds no detection or prevention against tampering | Separate rights and add independent reconciliation |
| Export monthly PDF reports | Reports may omit activities or verification sources | Save sources, filter criteria, and run completeness checks |
| Store immutable logs and stop there | Stored logs may be unaltered yet events dropped before storage | Monitor ingestion pipelines and cross-check sources |
| Have managers sign without inspecting evidence | Signature does not prove review occurred | Define inspection questions and save reconciliation outcomes |
| Change reviewers yet admins can edit results | Operators still control review outputs | Separate permissions to edit, close, and approve outcomes |
| Audit only target-host admin accounts | Misses rights on PAM and evidence infrastructure | Include PAM management plane, IdP, and log stores |
| Auto-mark PASS when zero alerts fire | Zero alerts may mean missing data or broken rules | Verify data flow and detection rule health |

Automation can help catch self-reviews, pick samples, and correlate events. However, know who edits rules, approves changes, and inspects excluded cases. If PAM admins govern the very code checking themselves, conflicts merely migrate from manual reports into source code.

## 10. Tracking metrics and how to interpret them

No single ratio proves audit independence. Combine metrics across permissions, evidence, and finding remediation.

| Metric | Definition | Pitfalls when reading results |
|---|---|---|
| Identity-conflicted review rate | Reviews where actor and reviewer are the same person / identity-resolved reviews | Ignoring unmapped identities |
| Unresolved-identity reviews | Items failing to link actor or reviewer to an accountable subject | Dropping them from reports to beautify conflict rates |
| Sessions missing required evidence | Sessions lacking mandated evidence type / total in-scope sessions | Using total successful recordings as denominator |
| Unverified sensitive changes | Changes missing mandated review step | Counting only closed tickets |
| Log-loss detection latency | Time from log pipeline interruption to detection | Assuming "zero events" always means normal |
| Reopened or recurring findings | Findings with the same root cause returning post-closure | Treating ticket closures as proof of effective remediation |

For instance, if 100 reviews show 8 cases of same actor and reviewer while 30 reviews have unresolved identities, never report "self-review rate is only 8%" while ignoring the unknowns. Publish both numbers and state denominators clearly.

Review cadence should track risk, rate of change, and detection capabilities. Events like granting PAM admin rights, disabling recording, altering retention, or invoking break-glass usually warrant inspection sooner than periodic summaries. This lesson sets no single fixed cadence for every organization.

## 11. Design exercise

### Scenario

A team has two PAM admins, An and Binh. Both hold rights to modify policies, manage recording, and export reports. An reviews Binh's activity, and Binh reviews An's. Logs ship to a cloud store, yet both remain members of the subscription admin group hosting that store.

Management looks solely at the count of successfully recorded sessions. One recording disablement during a maintenance window went unlogged as an exception; after maintenance, recording was never re-enabled.

### Questions

1. Which conflicts did An and Binh's peer review resolve, and what remains missing?
2. Which cloud permissions must be inspected before declaring the log store independent?
3. How can sessions missing recordings be detected if current reports list only successful recordings?
4. Who should re-test re-enabling recording, and who holds authority to accept the lost evidence gap?
5. What evidence must be retained so someone outside the PAM team understands what happened?

### Analysis hints

Peer review eliminates one person signing off on their own session if identity mapping and scoping are accurate. However, both admins still jointly hold rights to edit data, configs, and evidence infrastructure. Consider collusion potential, cross-impact, and power to alter review outcomes.

For the cloud store, inspect both data-plane and control-plane rights: who can re-grant permissions, alter retention, reroute collection, touch encryption keys, or delete resources. An app-level "read-only" label does not capture these impact paths.

To spot missing recordings, construct the in-scope session population from initiation/connection events and target system sources, then match against recordings. Unmatched cases require investigation, never silent omission from datasets.

An appropriate reviewer outside the implementation work needs to confirm configuration restoration and test a fresh session. The risk owner holds authority to decide how to handle unrecoverable evidence gaps. Those two actions relate yet are not the same conclusion.

Records should retain before/after configs, actor identities, timestamps, impact scope, evidence-stream loss and restoration events, reconciliation results, findings, and residual risk decisions.

## 12. Conclusion

PAM admins can perform operational self-checks and supply evidence, yet should not serve as the sole evaluator and final arbiter on the controls they administer.

A sound design separates sensitive decisions, verifies effective rights across both PAM and supporting infrastructure, protects evidence, and checks data completeness. Implementers supply outcomes; another qualified party re-tests before closing findings.

The design test question is: if a PAM admin makes an erroneous change or omits information, who can detect it, using which sources, and who holds authority to require remediation?

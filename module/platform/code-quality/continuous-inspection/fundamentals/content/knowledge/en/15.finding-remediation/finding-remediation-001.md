# Alert Intake and Ownership Assignment

Continuous code analysis produces findings at many points: when a developer runs local checks, when a commit is pushed to a repository, when a pull request (PR) is created or updated, and in scheduled CI pipelines. For an alert to lead to real improvement, the team must receive it systematically, verify the right context, identify the accountable owner, and track it through to a verified outcome.

If an alert only appears in a dashboard without an owner, it is easily forgotten. If every alert is automatically assigned to the commit author, the team may assign the wrong person, especially when the code belongs to another module or requires security expertise. If duplicate notifications are sent across multiple CI runs, recipients gradually ignore the signal. A good intake process ensures every finding has a clear identifier, context, priority, owner, and status.

## Goals of the Intake Step

Intake is the step that turns raw output from a scanner or CI into a manageable piece of work. It typically includes the following activities:

1. Ingest the finding from the right repository, project, commit, and pipeline.
2. Normalize the information so teams can read and process it consistently.
3. Check whether the finding is new, valid, and whether it duplicates an issue already being tracked.
4. Classify the issue type, severity, blast radius, and priority.
5. Identify the team or individual accountable for handling it.
6. Record response expectations, deadlines, or service levels according to organizational policy.
7. Track remediation, verification, and finding closure with evidence.

The goal is not to assign as many tickets as possible. The goal is to ensure important issues have an accountable owner, that person understands what needs to be done, and the team can see where the finding stands in its remediation lifecycle.

## Intake Sources and When Findings Are Created

Findings can come from multiple sources:

| Source | Typical information | How it is used |
|---|---|---|
| Local analysis in IDE | Rule, file, line, and fix suggestions. | Helps developers address issues early before committing; not always the central system of record. |
| Scanner in PR CI | Project, commit, PR, new findings, severity, and Quality Gate status. | Primary source for reviewing and deciding whether to merge changes. |
| Main branch analysis | Findings on the post-merge snapshot. | Detects issues that exist or remain on the main branch. |
| Scheduled / full-repository scan | Findings on legacy code, dependencies, or areas not recently changed. | Populates the existing risk backlog and supports improvement planning. |
| Testing or security checks | Test failure, hotspot, vulnerability, or other risk signals. | Routes each issue type to the test owner, code owner, or security specialist. |

A finding may appear across multiple analysis runs because the same underlying issue persists. Do not create a new ticket on every run. The intake system should identify a finding stably by project, rule, location, or scanner issue ID; when a tool changes locations or identifiers, a reconciliation step is needed to avoid duplicates or accidental closures.

## Gathering Sufficient Context Before Assignment

An alert with only a title such as “possible null dereference” is rarely enough for the assignee to act on. A finding record should capture the following details when available:

- **Project identity:** repository, project key, service, or module.
- **Code version:** branch, commit SHA, PR ID, and analysis timestamp.
- **Location:** file path, line or code range, and relevant symbol/function.
- **Rule:** rule ID, description, finding type, and Quality Profile version.
- **Severity:** tool-assigned severity along with confidence/evidence details if available.
- **Scope:** new code or legacy code, which module the file belongs to, and whether it is in the current PR.
- **Evidence:** data flow, source/sink, relevant code snippet, logs, tests, or report link.
- **Status:** new, under verification, assigned, in progress, pending confirmation, or closed.
- **Work links:** existing ticket, PR, incident, or related finding.

Do not copy sensitive data into tickets or broad notifications unnecessarily. For security findings, share exploit details, customer data, or sensitive configuration only through channels with appropriate access controls. The record usually only needs the location, risk type, and a link to the access-controlled system.

## Verifying a Finding Before Assigning an Owner

Intake does not mean trusting every alert mechanically. Before assigning work, the triage person should run a brief check:

1. **Right snapshot:** does the finding belong to the latest commit and branch? If the PR has newer commits, stale results may no longer reflect the current code.
2. **Right scope:** does the file belong to the expected repository and module? Is it intentionally excluded or generated source?
3. **Right type:** is this a bug, vulnerability, code smell, security hotspot, test failure, or CI infrastructure error?
4. **Is it a duplicate:** does the finding already have an open ticket or issue for the same root cause?
5. **Is there sufficient evidence:** are the rule and location clear? Does a specialist need to verify it before treating it as a confirmed defect?
6. **Is there urgent impact:** could the finding affect data, access permissions, a running service, or an upcoming release?

If analysis data is missing or does not match the commit, fix the data source before assigning a code-fix task. If an alert requires domain expertise to conclude, assign it to a triager or security reviewer for verification rather than immediately assigning a developer to change code.

## Severity, Priority, and Response Levels

Severity describes how serious the issue is according to a rule or classification scheme. Priority reflects the handling order the team decides after considering likelihood, impact, exposure, blast radius, and release timing.

For example, a high-severity vulnerability on a public endpoint handling sensitive data usually requires high priority. A low-severity code smell in a rarely changed module can go into the backlog. However, a medium finding in a checkout flow about to be released may need early remediation because of risk and timing.

Teams can use internal priority levels such as:

| Priority | Reference scenario | Response approach |
|---|---|---|
| **P0 / Critical** | Signs of active exploitation, critical vulnerability with a clear exploit path, or defect causing major impact to service/data. | Trigger the incident/security response process; notify the owner and accountable lead directly. |
| **P1 / High** | Significant risk, impacts a critical flow, or must be resolved before an upcoming release. | Assign an owner immediately, agree on a plan, and set a short remediation milestone per policy. |
| **P2 / Medium** | Real issue with more limited scope or likelihood. | Schedule into a sprint/backlog with an owner and review date. |
| **P3 / Low** | Code smell or maintainability improvement without immediate risk. | Address when touching the related area or as part of technical planning. |

This is an example of naming priorities, not a mandatory scale. Each organization must define criteria, response times, and escalation authority that fit its context. Do not invent a universal SLA for every type of finding; timelines must be grounded in security, operational, and product commitments.

## Identifying the Right Owner

The owner is the person or team accountable for ensuring the finding is investigated and brought to resolution. The owner is not necessarily the person who first wrote the line of code or made the most recent commit.

Common roles include:

- **Triage owner:** receives findings, checks data quality, performs initial classification, and coordinates routing to the right team.
- **Code owner/module owner:** accountable for quality and changes in a code area or module.
- **Remediation owner:** the person who directly implements the code, test, or configuration fix.
- **Security owner/reviewer:** verifies vulnerabilities, hotspots, or security risk mitigation decisions.
- **CI/platform owner:** resolves scanner, pipeline, artifact, analysis configuration, or SCM metadata issues.
- **Risk approver:** the person authorized to approve exceptions or residual risk.

In small teams, one person may hold multiple roles. Still, final accountability must remain clear: who tracks the finding until it is verified and closed?

### Routing Signals

When selecting an owner, prioritize signals directly tied to technical accountability:

1. **CODEOWNERS or repository ownership mechanisms:** maps file paths to accountable teams or reviewers.
2. **Module/service ownership registry:** identifies the team that operates and maintains the component.
3. **Service catalog metadata:** owner, criticality, support channel, and dependency relationships.
4. **Rule domain/expertise:** vulnerabilities need security specialists; pipeline failures need platform/CI owners; test failures need the test owner or feature team.
5. **PR and change history:** recent authors or reviewers can provide context, but are supporting signals only and do not automatically determine ownership.
6. **On-call rotation or escalation paths:** used when an issue is urgent and the regular owner does not respond.

Do not assign a finding to someone via blame merely because Git attributes the line to them. Blame shows the most recent commit attributed to the current line; it does not prove that person owns the module, understands the system, or is responsible for fixing it. Likewise, the PR author does not necessarily own every affected file.

### Illustrative Routing Matrix

| Finding signal | Appropriate initial owner | Collaborators needed |
|---|---|---|
| Bug in module logic | Code owner/module owner | Fixing developer, module reviewer. |
| Vulnerability or hotspot | Security triage or security owner | Code owner, security specialist, risk approver if an exception is needed. |
| Code smell/duplication/complexity | Area code owner | Developer and reviewer; architect if module boundaries are affected. |
| Tests not running or missing coverage report | CI/test owner depending on the failing step | Test author, platform team, or scanner owner. |
| Scanner cannot find source/SCM metadata | CI/platform owner | Repository admin or build owner. |
| Finding in generated code | Owner of the generator/schema or codegen pipeline | Output code owner and security owner if generated runtime code carries risk. |

## Assignment Workflow and Owner Confirmation

An assigned finding should not be just a notification. The assignment record must help the recipient understand their accountability and next step.

1. **Select the accountable team:** use ownership metadata and issue type to identify the team.
2. **Select the assignee:** the owning team assigns an appropriate developer with the right skills and access.
3. **State a clear objective:** describe the issue, trigger conditions, impact, file/line, rule, and evidence.
4. **Set priority and response milestone:** based on risk, release schedule, internal SLA, and capacity.
5. **Require acknowledgment:** the receiving person or team confirms ownership and status; if misrouted, return it with a reason and suggested team.
6. **Escalate when unowned:** route to the module lead, engineering manager, or security/platform lead based on issue type.
7. **Track through verification:** do not close simply because a ticket was accepted or a PR was opened.

Ownership must be explicit. A ticket assigned generically to an entire group without a named tracker is easily dropped. You can assign a primary accountable team and an individual assignee, while listing other teams as collaborators or reviewers.

## Template for an Actionable Finding

A good record typically answers: where is the issue, why does it matter, who is accountable, and what evidence confirms the fix?

```text
Title: [P1] Verify access control on profile lookup API

Project: customer-profile-service
Commit/PR: <source-sha> / PR-123
Location: src/api/ProfileController.java:84
Rule: <rule-id> - object-level access control check
Type: Vulnerability candidate
Severity: High
Priority: P1

Description:
Scanner detected a path from the profileId parameter to a profile read operation.
Authorization checks in the service layer are not fully confirmed.

Impact to verify:
Can a user read profiles outside their authorized scope?

Owner:
Team Customer Profile (module owner)
Security reviewer: <security-owner>

Action items:
1. Trace profileId from the request to the repository.
2. Confirm ownership/authorization is enforced on every call path.
3. Add tests for both authorized and denied access.
4. Re-run analysis on the fix commit.

Evidence:
<link-to-analysis> / <link-to-pull-request>
```

This is a structural example, not data from a real finding. Do not record sensitive details or full exploit instructions in broadly accessible tickets.

## Finding Status Lifecycle

Status should reflect actual progress. A simple model can be:

```text
New
 |
 v
Triaged -----> Duplicate / Not applicable
 |
 v
Assigned
 |
 v
In progress -----> Blocked / Needs specialist review
 |
 v
Resolved
 |
 v
Verified -----> Closed
```

Beyond the main flow, a finding can transition to `Accepted risk`, `Deferred`, or `False positive` with proper justification and approval. Do not use these statuses interchangeably:

| Status | Meaning |
|---|---|
| **New** | Newly recorded by the system; not yet triaged. |
| **Triaged** | Context, issue type, and initial priority have been verified. |
| **Assigned** | An accountable team/person has been designated. |
| **In progress** | Investigation or remediation is underway. |
| **Blocked** | A dependency or missing access/data prevents progress; record the blocker and who can unblock it. |
| **Resolved** | A fix or remediation measure is in place, awaiting verification. |
| **Verified** | Tests, scanner, or reviewer confirmed the result on the new version. |
| **Closed** | Handling process is complete and evidence is stored. |
| **False positive** | The finding does not apply or is an inaccurate alert, with technical justification. |
| **Accepted risk** | Risk is confirmed or cannot yet be eliminated, and is approved by an authorized person. |
| **Deferred** | The issue is postponed with an owner, rationale, and review date. |

A `Resolved` status does not mean `Closed`. For instance, a developer may have changed the code, yet the scanner still detects the issue on the new commit, or tests have not run. Close only with proper evidence. If a finding is marked false positive, the rationale must be clear enough that future triage does not have to investigate from scratch.

## Handling Duplicate and Relocated Findings

A single issue may be detected by multiple rules or across multiple runs. The intake system should distinguish:

- **Same finding across snapshots:** keep one logical record, updating the commit, last-seen timestamp, and status history.
- **Multiple findings with the same root cause:** can be grouped under a parent issue or remediation task while preserving links to every location for complete verification.
- **Similar alerts on different flows:** do not merge if conditions, owners, or impacts differ.
- **Finding moved by refactoring:** match on rule, symbol, file history, and diff to avoid creating unnecessary new records or accidentally closing old issues.
- **Finding reappearing after closure:** reopen or link as a regression per policy, retaining history from the prior handling.

Do not deduplicate by title alone. Two findings with the same name may reside in two different services; two findings in the same file may reflect two independent data paths. Identification should combine project, rule, location/symbol, snapshot, and scanner metadata.

## Escalating When Ownership Cannot Be Determined

Having no owner is a process risk state. If automatic routing fails, a fallback flow is needed:

1. Check `CODEOWNERS` and the module/service registry.
2. Ask the repository owner or platform team if the path has no mapping.
3. If it is a security finding, route to security triage to determine scope and technical ownership.
4. If a module is shared across teams, designate one coordinating team and record dependent teams.
5. For high-priority findings, use escalation channels or on-call rotations; do not wait for a scheduled triage meeting.
6. After resolution, update ownership metadata so future routing works automatically.

Do not temporarily assign an individual without fix authority just to avoid leaving the assignee field blank. If the owner is not yet known, keep the state `Unassigned`/`Needs ownership` with a temporary coordinator and an escalation deadline.

## Integrating Intake with PRs and CI

In PRs, new findings should appear near the diff with links to the rule and remediation guidance. The system can automate:

- Receiving scanner results after analysis completes.
- Attaching source SHA, target SHA, and PR ID.
- Matching findings against open issues to avoid creating duplicates.
- Routing based on `CODEOWNERS` or service ownership.
- Sending appropriate notifications by priority and finding type.
- Updating Quality Gate status and linking failing conditions.
- Feeding old findings from scheduled scans into the corresponding owner's backlog.

Automation needs fallback handling when mapping is uncertain. If a file is co-owned by multiple teams or a finding requires a security specialist, the system can route it to a triage queue instead of picking an individual automatically. Suggested owners must be able to confirm or reassign with a reason.

Do not send a separate notification for every finding on every run. Batch findings by PR/module, notify only on meaningful status changes or new discoveries, and link to the detailed list. For urgent priorities, use direct alert channels per on-call policy.

Quality Gate and ownership are related but are two distinct decisions. The gate decides whether a PR meets automated criteria; ownership decides who must investigate and resolve the issue. A gate may fail while a finding is still unconfirmed, and a serious finding in legacy code may require an owner to act even if it does not fail the current PR's gate.

## Example: Intaking a Finding in a PR

A PR modifies an API that retrieves customer information. The scanner raises a finding about access control checks in `ProfileService`. CI attaches the finding to the new commit, and the Quality Gate fails on the new-vulnerability condition.

The workflow can proceed as follows:

1. The intake system receives the finding, checks source SHA and PR ID, and matches it against open issues.
2. Triage confirms the file belongs to the Customer Profile module, the finding is a vulnerability candidate, and dataflow inspection is needed.
3. `CODEOWNERS` identifies Team Customer Profile; the rule domain requires a security reviewer to participate.
4. The team assigns a developer as remediation owner, and the security reviewer verifies access control.
5. The developer traces the request to the service/repository, discovers an internal call path bypassing authorization checks, and adds enforcement along with tests for authorized and unauthorized users.
6. CI re-runs on the new commit. The scanner no longer reports the finding, and tests confirm unauthorized access is properly denied.
7. The reviewer confirms the diff and evidence; the finding moves to Resolved, then Verified/Closed per process.

If analysis shows every call path has reliable authorization checks, the security reviewer can conclude false positive with evidence. In that case, document the protective layer and reviewed scope explicitly; do not close the finding merely because existing tests pass.

## Tracking Intake Process Effectiveness

To know whether the intake process works, the team can track:

- Time from finding creation to triage.
- Percentage of findings assigned an owner within policy timelines.
- Number of unowned findings or findings bounced back due to misrouting.
- Time from Assigned to In progress, and from Resolved to Verified.
- Number of duplicate findings merged and regressions reopened.
- Age of open P0/P1 findings and number of unreviewed exceptions.
- False-positive rate by rule/profile to improve configuration quality.
- Number of new findings resolved directly in the PR versus deferred to the backlog.

Do not use closed ticket counts or declining alert counts as the sole success metric. Tickets can be closed with the wrong status, and findings can disappear due to profile or analysis-scope changes. Audit samples of decisions, verify supporting evidence, and track whether issues reappear.

## Intake and Ownership Assignment Checklist

- [ ] Finding is linked to the exact repository, project, branch, commit, and PR/snapshot.
- [ ] Rule, finding type, severity, location, and evidence are fully recorded.
- [ ] New/legacy code scope and owning module have been identified.
- [ ] Finding has been matched against open issues to avoid duplicates.
- [ ] Alerts needing verification are distinguished from confirmed defects.
- [ ] Priority is decided based on impact, likelihood, and timing.
- [ ] Owning team is identified from ownership metadata or specialist triage.
- [ ] A single accountable person is tracking it, along with necessary collaborators.
- [ ] Assignee has acknowledged receipt, or escalation exists when unowned.
- [ ] Status and response milestones reflect actual progress.
- [ ] Fix is verified on the new commit via tests, scanner, or appropriate review.
- [ ] False positive, accepted risk, and deferred entries have rationale, approval, and review dates where needed.
- [ ] Notifications do not cause spam and do not expose sensitive data.

Alert intake and ownership assignment bridge automated analysis and team action. A finding needs the right snapshot, evidence, issue type, priority, and accountable person. Routing by module ownership alongside required expertise, confirming accountability, and tracking through to verified outcomes prevent alerts from being forgotten, avoid misassignment, and establish a measurable code-quality feedback loop.

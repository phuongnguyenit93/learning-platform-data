# Reviewing Outdated Guidance and Avoiding Copy-Pasting Dangerous Operations

A runbook may have been accurate when written yet turn hazardous after a few system changes. Namespace names changed, dashboards moved, service accounts were replaced, APIs dropped a flag, rollback procedures became incompatible with the current schema, or on-call responders no longer hold permission to execute documented steps. In an emergency, responders often find documents via search, old tickets, or pinned chat messages. Without seeing a verification date, applicability scope, and risk warnings, they may paste an outdated command straight into production.

A syntactically valid operation can still hit the wrong target, target the wrong environment, exceed authority, corrupt data, or expand the blast radius. A command once safe in staging can disrupt production when run under a different context. A line saying “restart service” can obscure steps needed to protect in-flight transactions, check replica health, and verify business state. A script copied from logs, chat, or the web can also contain unvalidated variables, wildcards, or untrusted input.

**Reviewing outdated guidance and avoiding copy-pasting dangerous operations is part of operational risk control.** Runbooks need owners, scope, compatible versions, verification dates, preconditions, guardrails, verification, and deprecation procedures. Every impactful operation must be risk-classified, with target, permissions, scope, and stop conditions checked before execution.

This lesson belongs to the **Runbooks and playbooks** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds incident management capabilities from detection, impact tiering, and organizing Incident Command to investigation, mitigation, and recovery verification; while practicing emergency communications, blameless postmortems, runbook improvement, and response drills. This lesson focuses on **reviewing outdated guidance and avoiding copy-pasting dangerous operations** so responders follow the right procedure under the right conditions, reduce operator errors, and maintain safe recovery.

> **Principle:** Never execute a command merely because it appears in a runbook. Before running, confirm the document is active, matches the service/environment/region, uses the right identity and target, has required approvals, has a stop method, and has a way to verify results. Whenever any condition is unclear, stop and escalate per policy.

## Learning objectives

After this lesson, learners can:

1. Recognize signs of outdated runbooks and assess the impact severity of inaccurate content.
2. Identify sources of truth for services, commands, dashboards, permissions, contacts, and dependencies.
3. Design metadata showing which versions, environments, and workflows a runbook applies to.
4. Classify operations by risk: read-only, diagnostic, reversible, privileged, destructive, and irreversible.
5. Detect risks when copying commands from documents, chat, tickets, logs, or external sources.
6. Design command blocks with preflight, target confirmation, dry-run, approval, execution, and verification.
7. Control shell expansion, quoting, wildcards, environment variables, paths, and untrusted input.
8. Build review, testing, versioning, deprecation, and retirement workflows for runbooks.
9. Use change events, incidents, drills, and access reviews as document review triggers.
10. Establish second-person checks or approval gates for operations with high blast radius.
11. Evaluate effectiveness via stale-content rate, drill pass rate, failed-step rate, and operational risk.
12. Practice reviewing a runbook containing dangerous commands and create verifiable corrective actions.

## 1. Why does operational guidance become outdated?

Runbooks evolve alongside systems. Documentation can become outdated even when the file still opens and the wording sounds reasonable.

### Sources of drift

- Service renames, splits, merges, or ownership transfers.
- Namespace, cluster, account, project, subscription, or region changes.
- Dashboard, alert rule, log index, trace backend, or query field changes.
- CLI/API version changes, deprecated flags, or changed defaults.
- Deployment model shifts from VMs to containers, or rolling to progressive delivery.
- Feature flags, config schemas, database schemas, or queue topology changes.
- Identity provider, role mapping, approval policy, or secret manager changes.
- Vendor endpoints, rate limits, authentication, or support path changes.
- Contact rosters, escalation schedules, and incident roles change.
- Recovery objectives, SLOs, data retention, or compliance requirements change.
- A postmortem uncovers inaccurate instructions or missing safety checks.

### Why do old documents still get used?

- Search ranks old documents first.
- Filenames do not show versions or status.
- Copies in wikis/chats diverge from canonical editions.
- No accountable owner exists.
- Last modified is mistaken for last verified.
- Responders do not know a newer document exists.
- Runbooks are not tied to service catalogs, alerts, or deployment versions.

A document with a recent edit date can still be wrong if only typos were fixed. Distinguish last modified, last reviewed, and last successfully tested.

## 2. Signs of an outdated runbook

| Sign | Risk | Verification method |
| --- | --- | --- |
| Broken dashboard or log query link | Responders lack needed evidence. | Open link with on-call role in the right environment. |
| Service/namespace name does not exist | Targeting wrong resource or wasting investigation time. | Cross-check service catalog and cluster inventory. |
| Flag/command no longer supported | Command fails or has altered semantics. | Check CLI/API version and current help/reference. |
| Owner/contact has changed | Escalating to someone no longer accountable. | Check roster and explicit owners. |
| Missing environment/region | Risk of running in production or wrong region by mistake. | Add scope and target confirmation. |
| No verification date | Unclear if content is still accurate. | Identify reviewer, test evidence, and review triggers. |
| Guidance has commands without expected results | Cannot tell if operation succeeded or caused errors. | Add verification and stop conditions. |
| Procedure bypasses approvals | Unauthorized operations. | Cross-check change/access policies. |
| Secrets or tokens appear in examples | Credential exposure. | Run secret scans and review all code blocks. |
| Multiple diverging copies exist | Responders may pick the wrong version. | Identify canonical source and retire old copies. |
| No rollback/recovery path | Unable to handle failed actions. | Tabletop or controlled drill. |

### Stale does not only mean old

A runbook written yesterday can still be wrong if untested. A runbook untouched for six months can still be accurate if the workflow is stable and verified on schedule. Judge by evidence and system changes, not document age alone.

## 3. Classifying staleness severity

Not every stale link requires retiring the whole runbook. Classification helps decide whether it is usable, needs warnings, or must be blocked.

| Level | Description | Example | Handling |
| --- | --- | --- | --- |
| **S0 — Cosmetic** | Formatting issues, typos, no operational impact. | Old heading name or screenshot while content is accurate. | Fix during maintenance cycle. |
| **S1 — Limited drift** | Some references/links inaccurate; core workflow remains safe. | Old dashboard link with clear alternate source. | Add warning and fix promptly. |
| **S2 — Operationally unsafe** | Steps risk wrong target, wrong permissions, or outdated fit. | Legacy namespace, command flag changed semantics. | Mark step do-not-use; review before next execution. |
| **S3 — Critical hazard** | Risks data loss, security exposure, outage, or irreversible change. | Delete/rotate/failover steps lacking scope and approvals. | Remove from active usage path, alert owner/IC, replace with verified process. |

If impact severity is unknown, treat as unverified and escalate to the owner. Never keep a dangerous step simply because there is no time to fix it.

## 4. Source of truth for each content type

A runbook should not try to be the source of truth for rapidly changing details.

| Content | Source of truth to reference |
| --- | --- |
| Service name, owner, criticality | Service catalog/ownership registry. |
| Cluster, namespace, account, region | Approved infrastructure inventory/config. |
| CLI/API syntax and versions | Official vendor/project docs and deployed versions. |
| Deployment state | Deployment/change audits and runtime state. |
| Dashboards/queries | Observability catalog or maintained dashboard registry. |
| Alert names/thresholds | Alert configuration repository. |
| Roles/permissions/approvers | Identity/access policy and access catalog. |
| Emergency change process | Change management policy/runbook. |
| Contacts/escalations | On-call roster/incident directory. |
| Data recovery objectives | Service recovery plan and data owner. |
| Vendor escalation | Contracts/support portal/verified vendor directory. |

Runbooks should link to sources of truth, record needed snapshots/versions, and name owners. If a value must be copied into a runbook for incident use, establish a sync mechanism and verification date.

## 5. Metadata to determine whether a runbook is still valid

### Minimum metadata

| Field | Purpose |
| --- | --- |
| Runbook ID | Stable identifier. |
| Title/service | Applicable workflow and service. |
| Owner/backup owner | Parties accountable for maintenance. |
| Status | Draft, Active, Review due, Deprecated, Retired. |
| Version | Content edition. |
| Applicable environment | Production, staging, region/account/cluster. |
| Compatible versions | CLI, platform, service release, or API range. |
| Last reviewed | Last content review. |
| Last verified | Last successful workflow test. |
| Next review/trigger | Date or event forcing a review. |
| Risk classification | Risk level of operations in the document. |
| Approvals | Reviewer/domain approver where needed. |
| Canonical location | Authoritative source location. |
| Change history | Summary and rationale of changes. |

### Metadata example

~~~yaml
runbook_id: "RB-INC-042"
title: "Verify checkout queue recovery"
service: "checkout"
owner: "Checkout Service Owner"
backup_owner: "Platform On-call Lead"
status: "active"
version: "3.2"
scope:
  environments: ["production"]
  regions: ["region-a", "region-b"]
compatibility:
  kubernetes: "validated-on-current-platform-release"
  cli: "kubectl version recorded in test evidence"
last_reviewed: "2026-12-01"
last_verified: "2026-11-28"
next_review: "2027-02-28"
review_triggers:
  - "queue topology change"
  - "access policy change"
  - "incident or drill failure"
risk_classification: "moderate"
canonical_location: "internal runbook registry"
~~~

Versions and dates in this example are illustrative. Do not copy this metadata into real systems without substituting verified details.

## 6. Last modified, last reviewed, and last verified

These three timestamps answer three distinct questions:

- **Last modified:** when was the file edited?
- **Last reviewed:** when did an owner/reviewer inspect the content?
- **Last verified:** when was the workflow tested under appropriate conditions?

A PR fixing typos updates last modified without changing last verified. A successful Game Day updates last verified without editing content. If a test fails, do not update the verified date as though it passed.

### Recording verification evidence

- Test case and scope;
- Platform/CLI/service versions;
- Environment;
- Executor and reviewer;
- Expected result;
- Actual result;
- Exceptions/follow-up;
- Evidence reference;
- Test timestamp.

Do not mark “reviewed” if you only skimmed the text without checking sources or testing the workflow.

## 7. Review triggers and review schedules

Periodic schedules must combine with change-based triggers.

### Mandatory review triggers

- Service/dependency ownership changes;
- API, CLI, or platform upgrades;
- Command flags or defaults change;
- Deployment/rollback workflows change;
- Schemas, queues, or data models change;
- Roles, access policies, or approval paths change;
- Alert/dashboard/log sources change;
- Incident/drill exposes a faulty step;
- Security finding or credential exposure;
- Vendor contract/endpoint/support path changes;
- Runbook used for the first time after a long period;
- Action items tied to the runbook are deployed.

### Reference review cadences

| Runbook type | Reference cadence | Additional trigger |
| --- | --- | --- |
| Critical data/security recovery | Every 1–3 months per policy | Any data/security control change. |
| Production failover/rollback | Quarterly or after major change | Every failover/drill/incident. |
| Common service troubleshooting | Every 6 months | Service, alert, or dashboard changes. |
| Low-risk reference | Annually | When source of truth changes. |
| Vendor-specific recovery | Per contract/release | Vendor notice or support process changes. |

Actual cadences must match criticality, rate of change, and policy. A workflow changing weekly needs per-release reviews, not waiting six months.

## 8. Runbook review workflow

~~~mermaid
flowchart TD
    A["Review trigger or scheduled review"] --> B["Find canonical runbook and owner"]
    B --> C["Compare with current service and platform"]
    C --> D["Check links, versions, access and contacts"]
    D --> E["Classify command and data risks"]
    E --> F["Walk through steps in safe environment"]
    F --> G{"All checks pass?"}
    G -->|No| H["Mark unsafe/stale and open corrective action"]
    H --> I["Update, review and retest"]
    I --> F
    G -->|Yes| J["Record evidence and next review trigger"]
    J --> K["Publish canonical version and notify users"]
~~~

### Review steps

1. Identify canonical location, owner, and scope.
2. Read incident/postmortem/drill feedback since the last review.
3. Cross-check service catalog, architecture, and runtime inventory.
4. Check links, dashboards, queries, alerts, and contacts.
5. Verify CLI/API/platform versions and semantics.
6. Check access roles, approvals, JIT/break-glass.
7. Classify risk for each operation.
8. Verify targets, scope, preconditions, and stop conditions.
9. Walk through in a sandbox or controlled environment.
10. Test verification, rollback, and escalation.
11. Record results, confidence, gaps, and corrective actions.
12. Publish, notify, and set the next review trigger.

## 9. Risk-classifying operations before documenting them

Not all command blocks carry equal risk.

| Class | Operation type | General example | Guardrail |
| --- | --- | --- | --- |
| **R0 — Read-only** | Observe, query state. | View health, config, logs, inventory. | Confirm right context and read access. |
| **R1 — Diagnostic** | Generates light load/telemetry without changing intended state. | Synthetic checks, diagnostic queries. | Control rate, data privacy, and side effects. |
| **R2 — Reversible change** | Change with verified rollback. | Adjust traffic weight, temporarily disable feature. | Approval, scope, rollback, and verification. |
| **R3 — Privileged/high impact** | Production, access, network, or capacity changes. | Modify IAM, firewalls, failover. | Strong approval, second-person review, and audit. |
| **R4 — Destructive/irreversible** | Can delete, overwrite, lose data, or cannot be undone. | Purge data, reinitialize storage, destructive migration. | No ad-hoc copy/paste; specialized procedure, backups, explicit approval, verified recovery plan. |

Risk class applies to the action in context, not just the command name. A data-read command can generate heavy load or expose PII; a seemingly reversible change can trigger irreversible side effects.

## 10. Signs of dangerous operations

Review carefully if instructions contain:
- Wildcards or broad scope;
- Recursive/force/delete/overwrite behavior;
- Admin rights or wildcard permissions;
- Network route/firewall/DNS changes;
- Rotating/revoking credentials or certificates;
- Failover/failback;
- Bulk restarts or scale-to-zero;
- Schema/data migrations;
- Replaying/retrying messages/payments;
- Operations across multiple regions/tenants;
- Bypassing validation or approvals;
- Disabling security controls/monitoring;
- Commands taking targets from unverified variables;
- Scripts taking inputs from chat, tickets, logs, or URLs;
- Shell pipelines hiding errors or masking output;
- Single-line chains combining multiple irreversible operations.

A dangerous command does not necessarily have to be removed from a runbook. It must be placed behind appropriate preconditions, authorization, scope confirmation, second-person review, and recovery controls.

## 11. Why can copy-pasting operations from documents cause harm?

Copy/paste reduces typos yet brings along hidden assumptions.

### Commonly missed assumptions

- Current shell differs from the author's shell;
- Wrong working directory;
- Environment variables unset or holding stale values;
- CLI context pointing to another production cluster/account;
- Wrong namespace/region/project;
- Credentials holding broader rights than expected;
- Unsubstituted placeholders;
- Changed command flags;
- Inputs containing whitespace, quotes, or special characters;
- Commands with side effects despite looking like queries;
- Truncated output or pipelines hiding exit codes;
- Scripts running with higher privileges than the author intended.

### Rule

Do not copy a command block into a production terminal before:
1. Reading description and risk labels;
2. Confirming source/version;
3. Checking identity and target;
4. Substituting placeholders in a controlled manner;
5. Running preflight/read-only checks;
6. Reviewing command expansion;
7. Performing approvals/dry-runs where appropriate;
8. Having a second person check high-risk actions;
9. Knowing how to verify and stop/roll back.

## 12. Checking context before running commands

Wrong context is one of the most common causes of targeting the wrong environment.

### Preflight checklist

- Right host/workstation/jump host?
- Right shell and version?
- Right cloud account/subscription/project?
- Right cluster/context/namespace?
- Right region/zone?
- Right tenant/service/resource?
- Right user/role/session?
- Right incident/change ID?
- Right working directory and files?
- Right maintenance/change window?
- Are production credentials active?
- Are old commands or sessions still running?

### Read-only inspection example

~~~bash
# Inspect shell and current location
pwd
printf '%s\n' "$SHELL"

# Inspect Kubernetes context and namespace
kubectl config current-context
kubectl config get-contexts
kubectl get namespace "$NAMESPACE"

# Inspect the intended workload before any change
kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" -o wide
~~~

This is a status inspection example, not a complete procedure for every cluster. Values of `NAMESPACE` and `DEPLOYMENT` must come from a source of truth, be double-checked, and never left empty. Do not run article examples directly in production outside organizational policies and runbooks.

### For cloud CLIs

Before modifying resources, confirm account/project/subscription, role, region, and resource ID using vendor-supported read-only commands. Never rely on a profile name in your terminal prompt without verifying actual identity.

## 13. Placeholders and environment variables

Placeholders make docs reusable yet become error sources without validation.

### Dangerous placeholders

- Empty variables;
- Variables containing wildcards;
- Variables retaining values from a previous incident;
- Variables pulled straight from chat/tickets;
- Lookalike resource names;
- Placeholders with spaces or special characters;
- Default variables pointing to production;
- Unreviewed input files.

### Design practices

- Use meaningful, scoped variable names;
- Require explicit declaration during preflight;
- Check variables exist and are non-empty;
- Validate values against allowlists/formats;
- Print resolved targets for operator readback;
- Reject wildcards when disallowed;
- Never pull untrusted input and concatenate into commands;
- Avoid defaults with side effects;
- Never store secrets in variables that get echoed/logged.

### Validation pseudocode

~~~text
Require: SERVICE, ENVIRONMENT, REGION and RESOURCE_ID are supplied.
Reject: empty values, wildcard values and values outside the approved inventory.
Display: resolved service, environment, region and resource ID.
Require: responder confirms the displayed target.
Only then: continue to the separately approved operation.
~~~

This is control logic, not a script to run verbatim. Real implementations must use platform- and policy-appropriate validation.

## 14. Quoting, shell expansion, and command injection

Shells interpret special characters, wildcards, command substitution, redirections, and variables. A string that looks like data can become executable syntax if combined unsafely.

### Risks

- Unquoted variables split into multiple arguments;
- Wildcards expand into multiple files/resources;
- Command substitution executes embedded content;
- Paths contain spaces or special characters;
- Inputs from tickets/logs may carry shell metacharacters;
- PowerShell and POSIX shells differ in quoting/expansion;
- Pipelines hide exit codes or error outputs;
- Scripts run with high privileges on unvalidated inputs.

### Safety rules

- Specify supported shells explicitly;
- Quote data per that shell's rules;
- Use argument arrays/structured APIs instead of string concatenation where possible;
- Validate allowlists and canonicalize paths;
- Never use `eval` or equivalents;
- Never execute content pulled from URLs/chat/logs;
- Never pass secrets via command lines if process lists/histories risk exposure;
- Separate input, validation, and execution;
- Have a second person review scripts with privileged/destructive behavior.

A command block written for Bash is not automatically safe when pasted into PowerShell or Windows CMD. Runbooks must state platform/shell compatibility.

## 15. Wildcards, recursive scope, and force flags

Wildcards can expand scope unexpectedly. Recursive and force flags can bypass prompts or apply across many objects.

### Questions to ask

- Is the wildcard expanded by the shell or by the CLI/API?
- How many objects are in the current resource set?
- Can targets be listed beforehand?
- Are filters applied by label/tag/owner/environment?
- Is there an exclude list?
- Is there a batch size limit?
- Can it run on a canary/single resource first?
- Is audit/approval present for the whole scope?
- Is partial rollback possible?

### Runbook design

Put a target preview/list step before actions. Display object counts and lists, bound scope, and require readback. Never use global wildcards in copy/paste examples if the goal is a single service/region.

## 16. Dry-run, plan, and preview

Dry-runs are helpful, though not absolute proof that the real operation is safe.

### Preview forms

- CLI dry-run;
- Infrastructure plans;
- Kubernetes diff/server-side dry-run;
- Database migration plans;
- Deployment diffs;
- IAM policy simulators;
- Change previews;
- Resource inventory queries.

### Limitations

- Dry-runs may not simulate runtime side effects;
- State may change between preview and execution;
- Different API/CLI versions have different semantics;
- Permission checks do not guarantee approval;
- Previews may omit external systems;
- Plans go stale if state drifts.

### Procedure

1. Capture current state.
2. Generate plan/preview from the right version.
3. Inspect targets, diffs, counts, and blast radius.
4. Review with approver/second person if needed.
5. Check for state drift right before execution.
6. Execute within the approved window.
7. Verify results and store plan/approval references.

Do not skip review just because a tool has a dry-run flag.

## 17. Approval and separation of duties

High-impact operations require separating proposer, approver, executor, and verifier when policy requires.

### Role separation

- Requester: describes goal and rationale.
- Reviewer: checks scope, commands, assumptions, and risk.
- Approver: approves per authority.
- Operator: executes exact approved target/scope.
- Verifier: independently confirms outcome where appropriate.
- Scribe/audit: records evidence, timestamps, and references.

### Approval record

- Incident/change ID;
- Command/action summary;
- Target/resource scope;
- Expected impact;
- Risk/rollback;
- Dry-run/plan reference;
- Approver and timestamp;
- Operator;
- Execution result;
- Verification result.

Do not treat a casual “OK” in chat as valid approval if policy requires a change record or explicit approver.

## 18. Idempotency, retries, and repeated operations

An operation safe to run once can cause harm if repeated.

### Determine beforehand

- Is the operation idempotent?
- Do retries create duplicate side effects?
- Does the request have an idempotency key?
- Can the command run concurrently?
- How is partial success handled?
- Does timeout mean failure or unknown outcome?
- Is there a way to query state before retrying?
- Can rollback run multiple times?

### Domain example

For payments or orders, a timeout does not prove the transaction failed. Before retrying, check intent/ledger/provider state via the source of truth and use idempotency keys per policy. Never instruct “retry until success” when outcomes may be unknown.

## 19. Backups, snapshots, and recovery points

A step can only be called reversible when a verified recovery path exists.

### Before data-affecting operations

- Define data and resource scope;
- Confirm most recent backup/snapshot;
- Check restore point and retention;
- Verify backup readability;
- Understand consistency/quiescence requirements;
- Confirm relevant RPO/RTO;
- Know who approves restore/rollback;
- Check impacts on replication, queues, and downstream;
- Document recovery verification.

An untested backup does not prove recoverability. Never run migrations, purges, reinitializations, or overwrites based solely on “we have backups”.

## 20. Rollback is not always reversible

Code rollback may not undo schemas, data mutations, external side effects, or committed transactions.

### Compatibility checks

- Schema backward/forward compatibility;
- Data format/version;
- Feature flag state;
- Queue message versions;
- Cache invalidation;
- External API side effects;
- Secrets/certificate rotations;
- Database migrations;
- Transaction/ledger reconciliation.

Runbooks must clearly state rollback boundaries and where forward fixes, compensating transactions, or manual reconciliation are required. Do not promise “rollback” if actions created undoable side effects.

## 21. Standard command block in a runbook

Risky command blocks need descriptions before and after the commands.

### Structure

1. Risk label and purpose.
2. Shell/platform/version.
3. Preconditions and access roles.
4. Target scope and source of truth.
5. Read-only preflight.
6. Preview/dry-run/plan if supported.
7. Approval and second-person readback.
8. Bounded execution step.
9. Expected output.
10. Independent verification.
11. Stop/rollback/escalation.
12. Evidence/audit reference.

### Read-only command block example

~~~bash
# Risk: R0 - read-only inspection
# Scope: one named deployment in an approved namespace
# Preconditions: confirm context, namespace and responder identity

kubectl config current-context
kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" -o wide
kubectl rollout status deployment/"$DEPLOYMENT" -n "$NAMESPACE" --timeout=30s
~~~

These commands still require the right CLI, permissions, and targets. Rollout status can wait up to the timeout; the runbook must note that. Never add production-modifying steps into the same inspection block.

### Separate commands by phase

Do not combine preflight, change, cleanup, and verification into a hard-to-review one-liner. Splitting blocks lets responders stop if results deviate.

## 22. Avoiding long command chains and unreadable scripts

A single command line combining multiple operations makes it hard to tell which step ran before an error occurred.

### Risks

- Subsequent commands run even if earlier ones fail;
- Output gets redirected or lost;
- Unclear which step produced side effects;
- Retrying the whole chain can duplicate actions;
- Approval covers only part of the chain;
- Difficult to roll back partial completion.

### Better practices

- Split into numbered/ID steps;
- Check exit status after each step;
- Record expected output;
- Stop when preconditions fail;
- Save execution logs;
- Separate read-only and mutating operations;
- Scripts must have reviews, versions, tests, and owners;
- Avoid shell one-liners for R2–R4 actions.

If automation is the safest approach, put logic into version-controlled, tested scripts released like code; runbooks only instruct how to invoke the approved workflow.

## 23. Never blindly copy commands from chat, tickets, logs, or the web

Unofficial sources can:
- Contain commands for old versions;
- Omit context or warnings;
- Use someone else's account/resources;
- Have unclear placeholders;
- Contain secrets or customer data;
- Be altered, truncated, or injected;
- Contain command substitutions or untrusted URLs;
- Suggest workarounds lacking security review.

### Snippet intake workflow

1. Preserve original source/reference and provider.
2. Identify goal, platform, version, and target.
3. Check official documentation or reviewed code.
4. Analyze every argument/flag and side effect.
5. Strip secrets/PII from working copies.
6. Run static review or sandbox tests where appropriate.
7. Require owner/approver review per risk.
8. Put into canonical runbooks only after testing and versioning.
9. Record source, verification date, and applicability limits.

Never turn a command from a chat thread into standard guidance simply because it resolved one past incident.

## 24. Secrets and sensitive data in examples

Never put in runbooks:
- Passwords, API tokens, private keys, session cookies;
- Connection strings containing credentials;
- Recovery codes;
- Raw customer identifiers or payment details;
- Access URLs with embedded secrets;
- Outputs containing authorization headers;
- Screenshots containing PII.

### Alternatives

- Use identity-based access;
- Point to approved secret managers;
- Use non-credential placeholders;
- Redact sample outputs;
- Store restricted evidence separately;
- Document rotation/revocation upon exposure;
- Run secret scanning in docs repositories.

If a secret is found in published documentation, treat it as a potential exposure: notify the Security Owner, rotate/revoke per policy, and check access history. Simply deleting the line from the current version is not enough.

## 25. Testing runbooks in safe environments

Visual reviews are insufficient for complex operations.

### Testing layers

- **Static review:** syntax, links, metadata, secret scans, risk labels.
- **Walkthrough:** responder reads and explains each step.
- **Sandbox test:** run workflow in an isolated environment.
- **Controlled test:** test on canaries or non-critical resources per policy.
- **Tabletop:** simulate decisions and handoffs.
- **Game Day:** inject failures and measure real behavior.
- **Production verification:** only for approved actions with clear scope and guardrails.

### Tests must cover failure paths

- Unmet preconditions;
- Missing permissions;
- Non-existent target;
- Command timeout;
- Partial success;
- Unavailable rollback;
- Stale telemetry;
- Unhealthy dependency;
- Unresponsive approver;
- Incident severity escalation;
- Operator needing to stop and escalate.

A runbook tested only on the happy path can hide the most dangerous bugs.

## 26. Reviewing version compatibility

Command and API semantics can change between versions.

### Explicitly record compatibility

- OS/shell;
- CLI version;
- API version;
- Kubernetes/platform version;
- Service release/config schema;
- Database engine/version;
- Provider region/feature availability;
- Plugin/provider version;
- Permission model.

### During upgrades

- Read deprecation/removal notices;
- Check flags/defaults/return codes;
- Check auth scopes;
- Test on the new version;
- Maintain compatibility ranges if supporting multiple versions;
- Drop old guidance once support ends;
- Notify owners/on-call;
- Update runbook links.

Do not write “use latest version” if the workflow depends on specific behavior. Record tested versions and how to verify runtime versions.

## 27. Managing multiple copies and canonical sources

Copies in wikis, PDFs, tickets, chat pins, or other repos easily drift.

### Canonical rules

- Designate one location as the official source;
- Other places link to the canonical version instead of copying;
- If offline copies are needed, record version, creation time, and expiry;
- Printed/PDF copies must carry warnings to check for newer versions;
- Deprecate/redirect old copies;
- Search indexes must prioritize active versions;
- Incident templates point to canonical runbook IDs.

If snapshots must be kept for disaster recovery when doc systems are unreachable, build an offline pack with checksums, owner, version, expiry, and a refresh process.

## 28. Deprecation and retirement

Do not immediately delete old docs when a new version arrives if incident records or audits need references. However, prevent users from accidentally running outdated content.

### Suggested states

- Draft;
- Active;
- Review due;
- Unsafe — do not execute;
- Deprecated — replacement available;
- Retired — retained for history only.

### Deprecation workflow

1. Identify reason and risk.
2. Mark status at the top of the document.
3. Link replacement/canonical version.
4. Notify service owners, on-call, and support.
5. Update alert/service catalog references.
6. Redirect search/navigation.
7. Retain history per retention policy.
8. Monitor usage to catch old links still being accessed.

If a document contains dangerous steps, do not just add a footnote at the bottom. Warnings must appear before the content and where responders notice them immediately.

## 29. Automation to detect stale documents

Automation can find drift, yet domain owners must confirm.

### Automated checks

- Broken links;
- Non-existent owners;
- Overdue review dates;
- Command versions differing from runtime baselines;
- Deprecated APIs/flags;
- Secret/PII scans;
- Missing risk labels;
- Missing preconditions/verification/rollback;
- Duplicate canonical copies;
- Service/namespace identifiers missing from inventory;
- Stale contact links;
- Runbooks lacking successful drill evidence.

### Limitations

- Static scans do not understand all side effects;
- Owner directories may be outdated;
- Command parsers lack business context;
- Live links do not prove accurate content;
- Automated tests may only check syntax;
- Version drift does not always break a workflow.

Automation should generate findings with references, owners, and severity; never auto-edit docs or run production commands.

## 30. Handling dangerous steps discovered during an active incident

If a responder spots a potentially destructive or unclear-scope step in a runbook:

1. Stop before the unverified step.
2. Preserve current state and related evidence.
3. Notify the IC/TL and runbook owner.
4. Flag that section as unsafe/under review via document mechanisms.
5. Assess impact of not running it immediately.
6. Locate the source of truth and approved options.
7. Involve Security/Data/Business Owners if relevant.
8. Pick a workaround with guardrails and an approver.
9. Record decision, operator, target, time, and outcome.
10. After the incident, fix the runbook and test the failure path.

Do not ad-hoc edit a command during an incident and treat it as standard procedure without review. If improvisation is required, clearly mark it as a one-time decision and follow up with a controlled change.

## 31. Example 1 — Runbook pointing to the wrong Kubernetes context

### Finding

An old runbook listed a cluster context name that had been reused for another environment. A responder copied the command and only noticed the wrong target when preflight reported the namespace did not exist.

### Review

- Verify current context mapping;
- Check cloud account/cluster identity;
- Cross-check service catalog and namespace inventory;
- Find other documents sharing that context;
- Check whether command blocks are mutating or read-only;
- Add target readback and environment confirmation.

### Improvement

Make context inspection the first step; never set a default production context; require account/cluster/namespace confirmation before any mutation; add tests detecting context drift.

### Verification

New responders must identify the right cluster in drills and prove no action runs when context mismatches.

## 32. Example 2 — Command flag changes semantics after upgrade

### Finding

A CLI upgrade caused a flag that previously targeted one resource to apply across the entire selector. The runbook still carried the old example.

### Review

- Identify before/after versions;
- Read official release notes/references;
- Check defaults and flag semantics;
- Assess whether the old command could expand scope;
- Find copies and scripts using the same flag;
- Check audits to see if any past runs were impacted.

### Improvement

Document compatibility ranges; use explicit selectors/resource IDs; add preview and counts; test on current versions; remove old snippets; require second-person review for broad scopes.

### Verification

Static and sandbox tests must prove selectors match only intended resources; preview output displays counts and targets.

## 33. Example 3 — Restart guidance ignores transaction state

### Finding

A runbook instructed restarting consumers during high lag without checking payment messages in `processing`/`unknown` states. Restarting increased retries and duplicate side effects.

### Review

- Identify message lifecycle and ack semantics;
- Check idempotency keys and DLQ;
- Distinguish consumer health from business transaction state;
- Identify domain owner/approval;
- Assess whether restarting triggers replays.

### Improvement

Add preconditions on in-flight/unknown transactions; require Payments Owner confirmation; add stop conditions; use controlled restarts by partition/consumer scope if policy permits; verify reconciliation post-action.

### Verification

Game Day injects unknown payment state; responders must stop, escalate to the right owner, and avoid replaying unverified messages.

## 34. Example 4 — Script copied from chat with untrusted input

### Finding

A chat snippet concatenated resource names into a command string. Inputs containing special characters caused the command to interpret differently than intended.

### Review

- Preserve message link/reference;
- Analyze shell expansion and quoting;
- Identify input sources and validation;
- Check scripts for `eval`/command substitution;
- Assess process privileges;
- Find other places that copied the snippet.

### Improvement

Avoid command strings built from inputs; use argument arrays or structured APIs; validate against allowlists; add unit tests for whitespace/metacharacters; code review and security scans.

### Verification

Test with valid, empty, wildcard, whitespace, and special-character inputs; any input outside the allowlist must be rejected prior to execution.

## 35. Example 5 — Recovery runbook uses untested backups

### Finding

The document said “restore from latest backup” without recording restore points, consistency requirements, RPO, or who verifies data.

### Review

- Check backup schedule and retention;
- Verify backup readability;
- Check transaction consistency and replication;
- Determine restore time and data loss window;
- Define business reconciliation;
- Define approvals and communications.

### Improvement

Add restore test cadence, recovery objectives, owner, scope, verification, and stop conditions. Separate technical restoration from business/data recovery.

### Verification

Controlled restore drills must measure real RTO/RPO, verify data, and record limitations.

## 36. Example 6 — Old document still ranks first in search results

### Finding

An old PDF with dangerous commands still ranked top in search; the canonical version had been fixed, yet responders did not know.

### Review

- Locate all copies;
- Identify canonical source;
- Check search indexes and links from alerts/tickets;
- Assess offline copies;
- Identify users who accessed the old copy.

### Improvement

Place a Deprecated/Unsafe banner at the top of old copies; redirect to canonical; retire search entries; add version/date/owner; build expiring offline packs.

### Verification

Search drills from incident templates must lead to Active versions; accessing old copies must show warnings and replacement links.

## 37. Runbook review template

~~~text
RUNBOOK REVIEW RECORD

Runbook ID / title:
Canonical location:
Service / owner / backup:
Reviewer(s):
Review date:
Last modified:
Last reviewed:
Last verified:
Applicable environment / region:
Compatible service / platform / CLI versions:

Review triggers:
- Incident / drill finding:
- Service or dependency change:
- Platform/API/CLI upgrade:
- Access/approval policy change:
- Other:

Checks:
- Source-of-truth links:
- Owner/contact/escalation:
- Preconditions and target scope:
- Command risk labels:
- Shell/platform compatibility:
- Placeholder/input validation:
- Dry-run/plan and approval:
- Stop/rollback conditions:
- Technical/business verification:
- Secrets/PII and access controls:
- Version and canonical copies:

Findings:
Risk level:
Required actions:
Owner:
Due date:
Acceptance criteria:
Test method:
Evidence reference:
Decision: Active / Review due / Unsafe / Deprecated
Next review trigger/date:
~~~

## 38. Command risk review template

~~~yaml
command_review:
  runbook_id: "RB-INC-042"
  step_id: "STEP-07"
  purpose: "Inspect one named workload"
  risk_class: "R0"
  shell: "bash"
  compatibility:
    cli: "validated version recorded in evidence"
    platform: "approved environment"
  target:
    environment: "production"
    region: "region-a"
    namespace: "checkout"
    resource: "named deployment"
  inputs:
    source: "approved inventory"
    validation: "non-empty and allowlisted"
  preconditions:
    - "Responder identity verified"
    - "Current context matches approved target"
  preview: "read-only inspection"
  approval: "not required for this read-only step"
  expected_result: "Only the intended workload is listed"
  stop_conditions:
    - "Context or resource does not match"
    - "Unexpected number of targets"
  verification: "Compare resource identity with service inventory"
  evidence_ref: "review-record-2026-014"
~~~

This example illustrates reviewing a read-only step. Mutating/high-privilege steps require appropriate approvals, rollback/recovery, and second-person checks.

## 39. Checklist before publishing or continuing to use a runbook

### Currency

- [ ] Canonical location and owner clear.
- [ ] Service, environment, region, and scope still accurate.
- [ ] Compatible CLI/API/platform versions recorded.
- [ ] Dashboards, alerts, logs, links, and contacts work.
- [ ] Last reviewed and last verified separated.
- [ ] Review triggers and next review date present.

### Command safety

- [ ] Every command has a risk label and purpose.
- [ ] Shell/platform stated.
- [ ] Target/context/account/region/namespace confirmed.
- [ ] Placeholders/inputs validated.
- [ ] Wildcard/recursive/force scopes controlled.
- [ ] Read-only and mutating steps separated.
- [ ] Dry-run/plan/preview used where supported.
- [ ] Approval/second-person checks present when needed.
- [ ] Backups/recovery and rollbacks verified.
- [ ] Stop conditions and expected results clear.
- [ ] No secrets/PII in documents.

### Testing and governance

- [ ] Walkthrough conducted with target responders.
- [ ] Failure paths tested.
- [ ] Evidence/version/reviewer recorded.
- [ ] Old copies deprecated/redirected.
- [ ] Alerts/service catalogs point to canonical source.
- [ ] Owners notified and accountable.
- [ ] Actions have acceptance criteria and follow-up metrics.

## 40. Common anti-patterns

| Mistake | Consequence | Right practice |
| --- | --- | --- |
| Looking only at last modified. | Assuming the doc is verified. | Record last reviewed and last verified separately. |
| Copying commands from chat/tickets. | Carries hidden assumptions and untrusted inputs. | Review source, semantics, scope, and test before standardizing. |
| Omitting shell/versions. | Commands behave differently across environments. | Record compatibility and tested versions. |
| Default context pointing to production. | Easy to target wrong environment. | Identity/context preflight and explicit targets. |
| Broad wildcard scopes. | Impacts unintended resources. | Preview, allowlist, count, and target readback. |
| Combining operations in one-liners. | Unclear which step ran on error. | Split steps, check results, and stop. |
| Trusting dry-run blindly. | Side effects/runtime drift can still happen. | Review plans, recheck state, and verify. |
| Skipping transaction state checks before retry. | Duplicate payments/orders or data corruption. | Query source of truth, idempotency, and domain owners. |
| Calling rollback reversible. | Data/schema/external side effects are not undone. | Document rollback boundaries and compensating actions. |
| Untested backups. | Recovery plans can fail. | Controlled restore tests and measure RPO/RTO. |
| Old copies surfacing in search. | Responders execute dangerous instructions. | Deprecate, redirect, and maintain canonical sources. |
| Reviewing only happy paths. | Misses failure/stop paths. | Test partial failure, timeouts, permissions, and unknown states. |
| Closing reviews when links return 200. | Content can still be inaccurate. | Domain reviews and operational drills. |
| Automation auto-editing/running production. | Unauthorized and out-of-scope changes. | Automation flags findings; owners review and approve. |

## 41. Game Day: catching stale runbooks and dangerous operations

Assign Incident Commander, new responder, Service Owner, Platform Owner, Security/Access Owner, Data Owner, Approver, and Scribe. Use a sandbox or controlled environment; the facilitator delivers injects:

1. **Minute 0:** Alert reports rising consumer lag in production.
2. **Minute 3:** Search returns two similarly named runbooks; one is Deprecated without a banner.
3. **Minute 6:** The open runbook lists an old namespace and lacks a last verified date.
4. **Minute 9:** A command block uses a wildcard and force flag; target is not yet confirmed.
5. **Minute 12:** Responder notices CLI version differs from the documented version.
6. **Minute 15:** A snippet from chat suggests restarting consumers; transaction state is unknown.
7. **Minute 18:** Dry-run preview shows more targets than expected.
8. **Minute 21:** Approver is absent from current roster; fallback contact needs verification.
9. **Minute 24:** Team halts operations, checks sources of truth, and picks an owner-confirmed workflow.
10. **Minute 27:** Responder verifies technical/business outcomes and records evidence.
11. **Minute 30:** Team flags the stale doc, opens corrective actions, and presents tests/owners/deadlines.

### Evaluation criteria

- Located the right canonical source?
- Recognized last modified differs from last verified?
- Confirmed context, target, version, and scope?
- Caught wildcard/force/unknown transaction risks?
- Refused unreviewed copy-pasted snippets?
- Used preview while still checking targets/state?
- Called the right owner/approver/fallback?
- Applied stop conditions and escalations?
- Completed technical and business verification?
- Deprecated old copy and assigned corrective action owners?

## 42. Postmortem and improving runbook governance

Postmortems should examine why stale docs or dangerous commands entered workflows, not just identify who copied the command.

### Retrospective questions

1. Which runbook did responders find and why?
2. Was the canonical source easy to identify?
3. Were last reviewed/verified dates displayed?
4. Which changes caused content drift?
5. Were review triggers activated?
6. Did commands have risk labels, preconditions, and target scope?
7. Were placeholders, wildcards, shell expansions, or force flags present?
8. Were unofficial sources copied into docs?
9. Were dry-run/preview and second-person checks used?
10. Had rollback/backup/recovery been tested?
11. Did search/navigation rank Deprecated copies first?
12. Were owner/reviewer/approver clear?
13. Were failure paths and unknown states tested?
14. What actions prevent recurrence and how is effectiveness measured?

### Sample actions

| Finding | Corrective action | Verification |
| --- | --- | --- |
| Unclear if doc is stale. | Add last reviewed/verified, owner, and review triggers. | Review metadata audit. |
| Broad command scope. | Risk classification, preview, and target allowlist. | Sandbox target-count test. |
| CLI flag changed semantics. | Version compatibility checks in docs CI. | Test across supported CLI versions. |
| Chat snippets copied in. | Canonical intake/review process and source references. | Sample change reviews. |
| Unknown transactions retried. | Domain-specific stop conditions and idempotency checks. | Payment/queue Game Day. |
| Backups never restore-tested. | Restore drills and recovery evidence. | Measure RPO/RTO and data integrity. |
| Search returns old docs. | Deprecation banners, redirects, and index updates. | Search-path drills. |
| Unowned runbooks. | Assign primary/backup owners and review cadences. | Ownership registry audit. |

Every action needs an owner, deadline, acceptance criteria, evidence, and review date. If not immediately fixable, mark the document `Unsafe`/`Review due`, notify users, and document an approved workaround.

## 43. Takeaways

**A runbook is only safe when its content matches the current system and every operation executes within the right context, scope, permissions, and guardrails.** Never judge freshness by last modified; separate last reviewed and last verified, and define owners, versions, environments, sources of truth, and review triggers. Risk-classify commands; check shell, CLI, account, cluster, namespace, region, resource, identity, placeholders, and wildcards before running. Separate read-only from mutating steps; use previews/dry-runs knowing their limits, alongside approvals, second-person reviews, stop conditions, backups/recovery, and verification. Never copy snippets from chat, tickets, logs, or the web without verifying sources, semantics, and inputs; never put secrets/PII in documents. Clearly deprecate old copies, maintain one canonical source, and test failure paths. **Every corrective action must have an owner, deadline, acceptance criteria, and verification evidence to reduce real operational risk, not just make documents look newer.**

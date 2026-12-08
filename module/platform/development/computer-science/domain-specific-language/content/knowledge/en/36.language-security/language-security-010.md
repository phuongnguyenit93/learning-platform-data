# Incident Response

## 1. What Is Incident Response in DSL Security?

In a Domain-Specific Language (DSL) platform, a **security incident** is an event that exposes, alters, destroys, or causes unauthorized use of DSL source, data, compilers, runtimes, plugins, host applications, or execution infrastructure.

**Incident response** is an organized process to detect, assess, contain, eradicate root causes, recover operations, and capture lessons learned after an incident.

A DSL platform has distinct attack surfaces:

- DSL source submitted by users or tenants.
- Lexers, parsers, type checkers, and compilers.
- Plugins, extensions, and dependencies.
- Runtimes executing rules, workflows, or scripts.
- Host APIs connecting to databases, files, networks, and external services.
- Configurations, secrets, and policies.
- Generated artifacts such as code, queries, bytecode, or workflow plans.
- Editors, Language Servers, build services, and CI/CD.
- Registries, package repositories, and extension distribution systems.

For example, a DSL lets users declare workflows. A malicious file might force the parser to consume excessive memory, invoke host functions beyond allowed permissions, read another tenant's data, or trigger a tampered plugin. Incident response must address source, runtime, host, and affected data together.

Goals of incident response:

1. Protect people, data, and critical assets.
2. Limit the scope and impact of the incident.
3. Preserve sufficiently trustworthy evidence for investigation.
4. Eliminate root causes and entry paths.
5. Recover services safely.
6. Notify the right people at the right time.
7. Reduce the likelihood of similar incidents recurring.

Incident response must be prepared before an incident happens. An organization should not wait until the runtime is exploited to figure out who is authorized to halt executions or revoke plugins.

## 2. Incident Response Lifecycle

A common process consists of these phases:

~~~text
Prepare
   |
   v
Detect and Report
   |
   v
Triage and Analyze
   |
   v
Contain
   |
   v
Eradicate
   |
   v
Recover
   |
   v
Lessons Learned
~~~

Phases can iterate. For example, if investigation uncovers another affected tenant, responders loop back to triage and expand containment.

| Phase | Key question | Expected outcome |
|---|---|---|
| Prepare | Who does what during an incident? | Plans, tools, permissions, and playbooks |
| Detect | Are there abnormal indicators? | Alerts or incident reports |
| Triage | What are the severity and scope? | Severity, owner, and initial scope |
| Contain | How do we stop impact from spreading? | Attack paths restricted |
| Eradicate | What root causes must be removed? | Compromised components remediated |
| Recover | Can services reopen safely? | System restored and monitored |
| Learn | What must change? | Corrective actions with owners and deadlines |

Not every incident requires shutting down the entire platform. Choose measures proportional to risk and evidence.

## 3. Preparing Before an Incident

Preparation determines whether the team can respond quickly and safely.

### 3.1 Identifying Critical Assets

Inventory:

- DSL source and repositories.
- Secrets, signing keys, and credentials.
- Compiler/runtime artifacts.
- Plugins and dependencies.
- Host APIs and service identities.
- Tenant data and persisted workflow state.
- Build pipelines, package registries, and deployment systems.
- Logs, traces, audits, and backups.

Assign owners, criticality, storage locations, and dependencies to each asset.

### 3.2 Defining Roles

A role model may include:

| Role | Responsibility |
|---|---|
| Incident commander | Coordinates, prioritizes, and decides escalation |
| Security responder | Investigates compromise indicators and scope |
| DSL/platform engineer | Analyzes compiler, runtime, plugins, and host APIs |
| Infrastructure operator | Isolates networks, compute, storage, and identities |
| Data owner | Assesses affected data |
| Communications lead | Coordinates internal/external notifications |
| Legal/privacy contact | Evaluates contractual and notification obligations |

In small teams, one person may hold multiple roles. However, key decisions and accountability must still be documented.

### 3.3 Preparing Emergency Permissions

Pre-define who is authorized to:

- Stop an execution or worker pool.
- Disable a DSL function or capability.
- Revoke a plugin or package.
- Block a tenant or API key.
- Rotate credentials.
- Switch traffic to read-only mode.
- Restore from backups.

Emergency permissions must be protected, audited, and periodically tested.

### 3.4 Preparing Playbooks

Playbooks describe concrete execution steps for specific scenarios. Each playbook should specify triggers, owners, data to collect, containment decisions, recovery conditions, and escalation paths.

### 3.5 Drills

Tabletop exercises help teams practice scenarios such as malicious plugins, leaked signing keys, cross-tenant access, or parser denial of service before real incidents occur.

## 4. Detection and Incident Reporting

Incidents can be detected via automated alerts, user reports, audit reviews, vendor notifications, or security test findings.

### 4.1 Indicators in the Compiler and Parser

- Parser crashes on a specific source.
- Abnormal increases in parse duration.
- AST depth or node counts far beyond normal.
- A file continuously spiking CPU or memory.
- Compiler emitting artifacts mismatched with source.
- Diagnostics or stack traces containing unusual data.

### 4.2 Indicators in the Runtime

- An execution invoking unusual host functions.
- Sudden spikes in resource read/write frequency.
- Multiple executions hitting timeouts or retries.
- A tenant accessing resources belonging to another tenant.
- Workflows producing unexpected side effects.
- Workers spawning unexpected processes or network connections.

### 4.3 Indicators in the Plugin Ecosystem

- Package versions or checksums changing outside release schedules.
- Plugins requesting new capabilities without justification.
- Invalid signatures.
- Dependencies replaced or flagged in compromise advisories.
- Plugins sending data to unfamiliar endpoints.
- Extensions registering undeclared listeners or tasks.

### 4.4 Indicators in Identities and Secrets

- API keys used from unusual locations or times.
- Secrets read by unrelated services.
- Tokens used after revocation.
- A principal altering policies or permissions outside normal history.

### 4.5 Reporting Channels

Users and engineers need to know where to report, minimum details to supply, and how to mark urgency. Never ask reporters to send secrets or personal data over insecure channels.

### 4.6 Distinguishing Alerts from Incidents

An alert is a signal requiring review. An incident is a confirmed or reasonably substantiated situation requiring coordinated response. Alerts can be false positives, yet closure reasons must be recorded.

## 5. Triage and Severity Classification

Triage establishes priority, initial scope, and next steps.

### 5.1 Information to Determine

- Affected assets or services.
- Start time and detection time.
- Involved tenants, users, or executions.
- Nature: confidentiality, integrity, or availability.
- Evidence of unauthorized access.
- Whether credentials or signing keys were exposed.
- Whether impact is ongoing or stopped.
- Whether the event can be reproduced or verified.

### 5.2 Severity

An illustrative classification:

| Level | Scenario | Response |
|---|---|---|
| SEV-1 Critical | Broad privilege compromise, major secret leak, data destruction, or multiple tenants affected | Activate incident command immediately |
| SEV-2 High | One tenant or critical service compromised with spread potential | Rapid containment and escalation |
| SEV-3 Medium | Narrow scope, signs of exploitation with bounded impact | Investigate and remediate per playbook |
| SEV-4 Low | Suspicious alert without confirmed impact | Monitor, verify, and document |

This is an example. Organizations must define criteria and response SLAs tailored to their environment.

### 5.3 Severity Can Change

If additional affected tenants or secrets are discovered, escalate severity. Do not keep the initial rating merely because the incident opened at a lower level.

### 5.4 Incident Records

Record incident ID, coordinator, timestamps, severity, involved systems, current hypotheses, decisions, and action owners. Distinguish verified facts from hypotheses.

## 6. Impact Scope Analysis

Scope determines what has been or could be affected.

### 6.1 Identifying Entry Points

Entry paths can include untrusted DSL source, plugins or packages, Host API endpoints, user or service credentials, build pipelines, configurations, or third-party dependencies.

### 6.2 Tracing Data Flows

~~~text
User / Tenant
    |
    v
DSL source upload
    |
    v
Parser and compiler
    |
    v
Compiled artifact
    |
    v
Runtime worker
    |
    v
Host API
    |
    v
Database / external service
~~~

At each stage, identify identities, permissions, logs, storage locations, and potentially affected data.

### 6.3 Determining Tenant Scope

Check tenant IDs, workspaces, process instances, and resource IDs in logs/audits. Do not assume a bug triggered in one tenant affected only that tenant if service identities or caches are shared.

### 6.4 Determining Time Windows

Find the earliest indicator and latest suspicious activity. Factor in log retention, backups, token lifetimes, and artifact publish timestamps.

### 6.5 Determining Blast Radius

Assess affected tenant and user counts, executions or workflows, read/modified/deleted data, potentially accessed credentials, distributed artifacts or plugins, and external systems receiving requests.

### 6.6 Do Not Conclude Too Early

Absence of logs does not mean absence of access. Document visibility gaps, retention windows, and unavailable data sources.

## 7. Preserving Evidence

Investigation requires sufficiently reliable data to reconstruct events.

### 7.1 Evidence Sources

- Application logs and structured audits.
- Compiler diagnostics and execution traces.
- Host API access logs.
- Identity provider and token audits.
- Network flow and gateway logs.
- Plugin manifests, package checksums, and signatures.
- Build artifacts, commits, and release metadata.
- Database audits, backups, and change histories.
- Worker/container metadata.

### 7.2 Preserving Originals

Keep read-only copies of critical data. Record hashes, collection timestamps, sources, and collectors. Never alter originals for analysis convenience.

### 7.3 Chain of Custody

For evidence supporting formal investigations, record Evidence ID, source and location, collector, timestamp, hash/checksum, transfers, and access permissions.

### 7.4 Time Synchronization

Logs across services need reliable timestamps. Document timezones, clock sources, and known drift. Correlation IDs help link events when clocks are not strictly synchronized.

### 7.5 Avoid Disturbing the Scene

Do not immediately delete containers, plugins, or logs upon spotting compromise indicators without considering evidence collection. However, if impact is ongoing, containment may take priority; record actions and timestamps.

### 7.6 Sensitive Data

Collect only what is needed, restrict access, and protect with encryption. Never copy secrets into tickets or public chat channels.

## 8. Containment: Isolating and Limiting Impact

Containment stops an incident from spreading while preserving investigative and recovery capabilities.

### 8.1 Short-Term Containment

Measures may include:

- Stopping exploited executions.
- Disabling risky functions or capabilities.
- Blocking suspect plugins/packages.
- Revoking tokens or API keys.
- Pausing exploited endpoints or routes.
- Throttling queues, workers, or tenants.
- Switching certain operations to read-only.

### 8.2 Long-Term Containment

Once scope is clearer, move workloads to clean worker pools, deploy patched runtimes, rotate credentials and signing keys, isolate tenants or service accounts, block malicious dependencies/endpoints, and add temporary policies.

### 8.3 Choosing Isolation Scope

Do not shut down the entire DSL platform if a single plugin can be safely disabled. Conversely, if a shared host API is compromised, isolating a single worker may be insufficient.

### 8.4 Kill Switches

The host should have kill switches to stop accepting new executions, halt a group of functions, disable a plugin, block a tenant, or revoke capabilities. Kill switches must be protected and tested.

### 8.5 Suspend vs. Delete

Disabling or quarantining generally preserves evidence better than immediate deletion. Deletion decisions must weigh backups, forensics, and recoverability.

### 8.6 Monitoring Containment

After applying controls, verify suspicious traffic, executions, and side effects actually stopped. Never treat a successful command submission as proof the system is isolated.

## 9. Eradication: Eliminating Root Causes

After containment, remove entry paths and compromised components.

### 9.1 Malicious DSL Source

Identify source, version, author/submitter, and executions used. Disable or quarantine the source; fix validators or policies that allowed exploitation.

### 9.2 Parser/Compiler Vulnerabilities

Patch the parser/compiler, update dependencies, build clean artifacts, and verify hashes/signatures. Inspect caches or artifacts generated by compromised compilers.

### 9.3 Plugin Compromise

Revoke packages or versions, inspect signing keys, dependencies, and build provenance. Rebuild plugins from trusted source and rotate potentially exposed credentials.

### 9.4 Host API Abuse

Fix authorization, capability mappings, tenant isolation, or validation. Review all requests made by compromised identities.

### 9.5 Secret Compromise

Rotate secrets, revoke tokens, revoke certificates, and audit where credentials were used. Update secret providers and dependent workloads.

### 9.6 Persistence Mechanisms

Check scheduled tasks, startup hooks, plugin registries, modified configs, service accounts, deployment manifests, and CI pipelines for persistence backdoors.

### 9.7 Do Not Remove Symptoms Only

Deleting a malicious file without fixing the permissions or vulnerability that allowed it invites recurrence.

## 10. Recovery: Restoring Safely

Recovery brings the system back to controlled operation.

### 10.1 Choosing Recovery Points

Select artifacts, data, and configurations from trusted sources. Verify backups were taken prior to compromise and were not altered by the same compromised identity.

### 10.2 Clean Rebuilds

For suspect compilers, runtimes, or plugins, rebuild from verified sources and dependencies in a clean environment.

### 10.3 Restoring Data

Compare backups against audit/change logs to determine data to restore. Avoid overwriting legitimate transactions that occurred after the backup.

### 10.4 Canary Recovery

Reopen a small group of workers or tenants first. Monitor error rates, access permissions, resource consumption, and anomalous indicators before scaling out.

### 10.5 Credential Rotation

Restore traffic only after required credentials have been rotated/revoked and services use the new credentials.

### 10.6 Reconcile Side Effects

Inspect external transactions such as payments, emails, webhooks, or events. Reconciliation, deduplication, or compensation may be needed.

### 10.7 Heightened Monitoring

Post-recovery, set more sensitive alerts for related indicators and watch executions exhibiting similar patterns.

## 11. Responding to Malicious DSL Source Incidents

DSL source may be submitted by untrusted users. It can exploit the parser or trigger dangerous behavior at runtime.

### 11.1 Parser Denial of Service

Indicators include deeply nested source, extremely long strings or expressions, grammars causing heavy backtracking/recursion, spiking AST node counts, and compiler processes continuously saturating CPU/memory.

Response:

1. Identify source and compiler version.
2. Throttle or block the offending source.
3. Apply parser/resource limits to reduce impact.
4. Preserve samples and traces.
5. Patch the parser or grammar.
6. Check for similar requests.

### 11.2 Injection into Generated Code

If a DSL emits SQL, shell, JavaScript, or templates, inputs can inject unintended code.

Response:

- Halt distribution of suspect artifacts.
- Identify affected artifacts and executions.
- Audit outputs for context encoding/parameterization.
- Identify side effects that occurred.
- Patch the generator and regenerate artifacts from verified source.

### 11.3 Authorization Bypass

If source can call functions outside granted capabilities:

- Revoke capabilities or disable the function.
- Identify accessed executions and resources.
- Verify host API authorization at runtime.
- Never rely solely on compiler checks.
- Fix policies and test tenant isolation.

### 11.4 Data Exfiltration

If a DSL can read and transmit data:

- Block outbound destinations or data-sending functions.
- Identify data sources and recipients.
- Inspect logs, network flows, and audits.
- Rotate credentials if exposure is possible.
- Assess notification obligations under regulations and contracts.

## 12. Responding to Compromised Plugins or Dependencies

Plugins can run in-process or hold privileges to invoke host APIs.

### 12.1 Identify the Package

Record plugin ID, version, checksum, signature, repository, build provenance, and dependency tree.

### 12.2 Quarantine

Halt distribution and activation of affected versions. Where possible, retain the package and metadata in quarantine for investigation.

### 12.3 Verify the Signing Chain

Check signing keys, certificates, pipelines, and identities authorized to publish. If a key is compromised, revoke and issue new keys per procedure.

### 12.4 Inspect Installed Plugins

Identify which host instances installed affected versions, which plugins were loaded, and which capabilities were exercised.

### 12.5 Dependency Compromise

Inspect transitive dependencies, lockfiles, package sources, and artifact download timestamps. A clean plugin can be compromised via a malicious dependency.

### 12.6 Recovery

Release only plugins rebuilt from verified sources, freshly signed, and dependency-checked. Consider invalidating old caches or artifacts.

## 13. Responding to Host API or Identity Compromise

Host APIs are the gateway to real application resources.

### 13.1 Exposed Tokens or API Keys

- Revoke tokens or keys.
- Identify identity and scope.
- Locate requests authenticated with the credential.
- Audit accessed/modified resources.
- Issue new credentials with minimal scope.

### 13.2 Hijacked Service Accounts

Disable or rotate the identity, inspect workloads using that account, and distinguish legitimate requests from anomalies.

### 13.3 Authorization Bypass

Temporarily disable commands or restrict resource scopes. Fix permission checks at host boundaries and verify every adapter uses the updated policy.

### 13.4 Cross-Tenant Access

Isolate affected request paths, identify source and target tenants, inspect cache keys, database queries, background worker contexts, and shared service registries.

### 13.5 Compromised Host Services

If a core service is compromised, assess downstream systems accessible to that service. Rotate credentials and check for lateral movement.

## 14. Data Management and Privacy During Incidents

Security incidents may involve personal data, customer data, or trade secrets.

### 14.1 Data Classification

Identify data types: public, internal, confidential, personal data, secrets, or regulated data.

### 14.2 Data Minimization

Collect only necessary evidence. Avoid copying full payloads, source repositories, or database dumps when subsets suffice.

### 14.3 Access Control

Incident workspaces require restricted access. Record who viewed or downloaded sensitive evidence.

### 14.4 Encryption

Protect evidence and backups at rest and in transit. Manage keys separately from the protected data.

### 14.5 Retention

Retain evidence according to legal, contractual, and investigative policies. Do not keep it indefinitely without basis.

### 14.6 Notification Assessment

Legal/privacy contacts assess obligations to notify customers, regulators, or partners under applicable laws and contracts. Technical teams supply facts without guessing legal deadlines.

## 15. Communications During an Incident

Inconsistent communication complicates response.

### 15.1 Single Source of Truth

Use one primary incident record or coordination channel. Record decisions, status, owners, and update timestamps.

### 15.2 Update Contents

Useful updates cover verified facts, items under investigation, known impact, containment actions, affected services/teams, next steps, and next update time.

### 15.3 Distinguish Facts from Hypotheses

Never present hypotheses as conclusions. When scope is unknown, explicitly state what remains unverified.

### 15.4 Spokespersons

Only designated spokespersons communicate externally. Staff must not post logs, source, or exploit details to public channels.

### 15.5 User Notifications

Notifications should clarify impact, required user actions, and support channels. Avoid disclosing details that help attackers re-exploit before remediation.

## 16. Incident Playbooks for a DSL Platform

Playbooks provide concrete execution guides. Below are templates organizations can customize.

### 16.1 Exploited Parser or Compiler

Trigger: abnormal parser crashes, resource-exhausting source, or compiler producing unauthorized output.

Steps:

1. Open an incident and identify compiler version.
2. Collect source sample, request ID, traces, and worker metadata.
3. Throttle uploads or disable the affected processing path.
4. Search for similar executions/sources.
5. Identify the vulnerability and patch the parser/compiler.
6. Rebuild artifacts in a clean environment.
7. Canary deploy and monitor resource usage.

### 16.2 Malicious Plugin

Trigger: invalid signature, altered package, or plugin invoking unusual capabilities.

Steps:

1. Record plugin ID, version, and checksum.
2. Quarantine package and halt activation.
3. Identify host instances where it is installed.
4. Collect capability and network audits.
5. Revoke signing keys if compromise is possible.
6. Rebuild and re-sign package from trusted source.
7. Update plugin registry and monitor.

### 16.3 Exposed Secret

Trigger: secret appears in logs, repositories, or exhibits anomalous usage.

Steps:

1. Identify secret, scope, and consuming services.
2. Revoke/rotate credential.
3. Inspect access logs across the relevant window.
4. Locate where the secret was copied or cached.
5. Delete or redact copies per evidence procedures.
6. Update secret provider and verify services.
7. Add scanning and redaction controls.

### 16.4 Cross-Tenant Access

Trigger: an execution reads or writes resources outside its tenant context.

Steps:

1. Pause affected routes or functions.
2. Identify tenant, execution, resource, and identity.
3. Preserve access logs, query traces, and cache metadata.
4. Inspect context propagation and cache keys.
5. Fix authorization at the host boundary.
6. Test tenant isolation.
7. Reconcile accessed or modified data.

### 16.5 Runtime Causing Unauthorized Side Effects

Trigger: DSL execution sends emails, payments, or data mutations not requested.

Steps:

1. Stop affected executions or capabilities.
2. Identify source, compiled artifact, runtime version, and host functions.
3. Cross-check execution traces against business audits.
4. Prevent automatic retries or replays that could trigger more side effects.
5. Reconcile external systems and execute controlled compensation.
6. Fix policy/function mappings.
7. Verify idempotency and replay protection.

## 17. Evidence Timeline and Incident Reports

Timelines reconstruct event order.

| UTC Time | Event | Source | Verification |
|---|---|---|---|
| 01:10 | New plugin version published | Registry audit | Verified |
| 01:22 | Host downloaded package | Deployment log | Verified |
| 01:30 | Sensitive function calls spiked | Host API log | Verified |
| 01:35 | Alert generated | Monitoring | Verified |
| 01:42 | Plugin disabled | Incident record | Verified |

Never alter timestamps to make log sources look synchronized. Document timezone sources and drift if needed.

Post-incident reports should include an executive summary, timeline and scope, affected assets/tenants, root cause and contributing factors, potentially impacted data or credentials, containment/eradication/recovery actions, evidence and investigation limits, notifications made, and preventive actions with owners and deadlines.

## 18. Post-Incident Recovery and Verification

Before closing an incident, verify:

- Entry points are closed or controlled.
- Running runtimes/compilers/plugins are trusted artifacts.
- Affected secrets are revoked or rotated.
- Policies and permissions are fixed.
- Data is reconciled or restored.
- No suspicious executions or scheduled tasks remain.
- Alerts and monitoring are operational.
- System owners accept the recovered state.

### 18.1 Increased Monitoring

For a period post-recovery, watch indicators seen during the incident and similar behaviors.

### 18.2 Reopen Criteria

Define conditions to reopen the incident, such as recurring indicators, discovering additional affected tenants, or continued use of old credentials.

### 18.3 Closing Does Not Mean All Work Is Done

An incident can close once impact is controlled, while long-term actions continue to be tracked separately with owners and deadlines.

## 19. Post-Incident Review and Improvement

Once stabilized, understand why the incident could occur and how to reduce recurrence.

### 19.1 Blameless Reviews

Focus on systemic conditions, processes, and decisions leading to the incident. Never use reviews to blame individuals.

### 19.2 Root Causes and Contributing Factors

Distinguish root causes, contributing factors, detection gaps, and response gaps. Document core causes, impact amplifiers, reasons for slow detection, and reasons for slow containment/recovery.

### 19.3 Five Whys

Ask "why" repeatedly to move from symptoms to systemic causes. Do not stop at "user misconfigured it" if the UI, validation, or permissions allowed that mistake.

### 19.4 Corrective Actions

Actions may include patching parser/runtime, restricting host capabilities, improving tenant isolation, adding signing/provenance, rotating or scoping secrets, adding alerts/audits, updating playbooks, and re-running drills.

### 19.5 Owners and Deadlines

Every action needs an owner, priority, deadline, and completion criteria. Never leave review outcomes as an unowned list of ideas.

### 19.6 Sharing Lessons

Share useful takeaways with engineering and operations while stripping secrets, personal data, and sensitive exploit details.

## 20. Incident Response Metrics

Metrics evaluate detection and response capability.

| Metric | Meaning |
|---|---|
| MTTD | Mean Time to Detect: average time to detect |
| MTTA | Mean Time to Acknowledge: time from alert to responder acknowledgement |
| MTTC | Mean Time to Contain: average time to contain impact |
| MTTR | Mean Time to Recover/Resolve: average time to restore or resolve |
| Reopen rate | Rate of incidents requiring reopening |
| False-positive rate | Rate of alerts that are not incidents |
| Action completion rate | Rate of corrective actions finished on time |

Start and end points for each metric must be consistent. Never optimize metrics by closing incidents early while impact remains uncontrolled.

## 21. Integrating Incident Response into DSL Architecture

Effective incident response requires architectural support from the start.

### 21.1 Kill Switches and Policy Enforcement

The runtime should support halting new executions, disabling capabilities, and throttling tenants without modifying DSL source.

### 21.2 Structured Auditing

Record execution ID, tenant, principal, DSL version, compiler/runtime version, function ID, capability, and affected resources.

### 21.3 Artifact Provenance

Each artifact should carry source revision, compiler version, plugin versions, dependency identities, and build provenance to trace origin.

### 21.4 Immutable Execution Records

Persist critical state and applied policies for executions. Avoid losing or overwriting logs when workers restart.

### 21.5 Resource Isolation

Run untrusted DSLs in workers with resource limits, network policies, and distinct identities. Avoid granting broader host process permissions than necessary.

### 21.6 Safe Defaults

If authorization services or policy stores are unavailable, decisions for sensitive operations must fail closed per contract. Never grant permissions on dependency failure.

### 21.7 Replay Controls

Support controlled replays with distinct identities and audits. Never replay commands with side effects without verifying idempotency or compensation plans.

## 22. Common Mistakes

### Reacting Only at the Infrastructure Layer

Containers get restarted while malicious source, compromised plugins, or tokens remain active.

**Fix:** investigate the full chain across source, compiler, artifacts, runtime, host APIs, and identities.

### Deleting Evidence Too Early

Logs, packages, or workers are deleted before scope is established.

**Fix:** preserve copies and metadata before cleanup, unless urgent action is needed to halt ongoing impact.

### Revoking One Token While Forgetting Related Tokens

Credentials may have been copied to pipelines, plugins, or other workers.

**Fix:** trace secrets across issuance, storage, consumers, and scopes.

### Patching Only the Compiler

Previously released malicious artifacts can keep running.

**Fix:** identify and remediate artifacts, caches, executions, and plugins built from affected versions.

### Skipping External Side-Effect Checks

Workflows stopped, yet payments, emails, or events already fired.

**Fix:** reconcile external systems, deduplicate, and perform appropriate compensation.

### No Owners for Corrective Actions

Reviews finish while vulnerabilities linger.

**Fix:** give every action an owner, deadline, and completion evidence.

### Closing Incidents When Only Alerts Stop

Alerts vanish while persistence or credential compromise remains.

**Fix:** enforce recovery criteria and verify root causes were removed.

## 23. Sample Incident Handling Workflow for a DSL Platform

Upon receiving a report indicating unauthorized DSL execution:

1. **Open incident:** assign ID, pick commander, and record start time.
2. **Determine severity:** base on data, privileges, and tenant scope.
3. **Build timeline:** gather alerts, execution IDs, source revisions, and host API logs.
4. **Identify entry point:** source, plugin, credential, build pipeline, or host service.
5. **Contain impact:** stop executions, disable capabilities, or quarantine packages.
6. **Preserve evidence:** save logs, artifacts, checksums, and metadata.
7. **Determine blast radius:** tenants, resources, secrets, workflows, and external systems.
8. **Eradicate causes:** patch, revoke, rotate, rebuild, and fix policies.
9. **Reconcile side effects:** inspect databases, payments, events, and notifications.
10. **Recover under control:** canary, monitor, and expand traffic.
11. **Communicate:** update stakeholders using verified facts.
12. **Review:** document root cause, contributing factors, and corrective actions.

## 24. Comprehensive Example: DSL Plugin Exfiltrating Data

Suppose a host application installs a new plugin providing `host.customer.export`. After a release, monitoring detects the plugin sending large data volumes to an unapproved endpoint.

### 24.1 Detect

Alerts originate from network egress monitoring and abnormal spikes in `export` function calls.

### 24.2 Triage

The team identifies plugin ID, version, checksum, host instances, tenants, and active window. Severity is set based on the scope of data that may have left the system.

### 24.3 Contain

The host disables the suspect plugin version and revokes the `export` capability. Affected workers stop accepting new executions. The team preserves the package and logs for investigation.

### 24.4 Analyze

Inspect manifest, dependencies, signing metadata, function invocation traces, and network flows. Determine that the plugin may have used a service identity to read customer data.

### 24.5 Eradicate

Quarantine the package, revoke signing keys if compromise is evidenced, rotate credentials, and rebuild the plugin from verified source. Fix allowlists so export requires a dedicated capability.

### 24.6 Recover

Deploy the clean plugin to a small group of hosts. Monitor egress, function invocations, and error rates. Then expand tenant by tenant.

### 24.7 Lessons Learned

The team adds package provenance, alerts for new outbound destinations, per-tenant export limits, approval requirements for sensitive capabilities, and re-runs the plugin compromise playbook drill.

## 25. Self-Check Questions

1. Which components can a security incident in a DSL platform affect?
2. What are the primary phases of incident response?
3. Why must roles, emergency permissions, and playbooks be prepared before an incident?
4. What indicators might suggest the parser or runtime is being exploited?
5. What details must triage establish?
6. How should severity change when new evidence emerges?
7. How do you determine blast radius across tenants and executions?
8. What roles do evidence preservation and chain of custody play?
9. How does short-term containment differ from eradication?
10. Why is disabling a plugin generally better than immediately deleting a suspect package?
11. When must secrets be rotated or signing keys revoked?
12. How does responding to parser denial of service differ from plugin compromise?
13. Why must external system side effects be checked after halting workflows?
14. What criteria should be satisfied before restoring service?
15. What are the responsibilities of the incident commander and technical responders?
16. What does a blameless post-incident review focus on?
17. What intervals do MTTD, MTTA, MTTC, and MTTR measure?
18. How do kill switches, audits, and artifact provenance support response?
19. Why does missing logs not equate to no access?
20. What details does a corrective action need to track through completion?

Incident response is an essential operational capability of a secure DSL platform. When an organization prepares roles and playbooks, detects indicators across source/compiler/runtime/plugin/host, preserves evidence, isolates with proper scope, and recovers under control, incidents can be resolved faster with less impact. Lessons from every incident must translate into concrete changes in architecture, policy, and process.

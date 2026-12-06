# Defining Procedures for Handling Vulnerabilities and Exposed Credentials

Security vulnerabilities and exposed credentials can both create unauthorized access paths into services, data, or infrastructure. However, the response procedures for the two incident types differ. For a vulnerability, the team must identify affected components, exploitability, exposure scope, mitigations, and a verified fix. For credential exposure, the team must assume the credential may already have been used by others, revoke or disable access, replace the credential, investigate related activity, and check every place depending on that credential.

In `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, security handling is an operational capability requiring an owner, prioritization, deadlines, emergency privileges, evidence, and a handoff process. A scanner alert is not yet remediation; removing a secret from a file does not mean the credential is no longer exposed. An Operational Readiness Review (ORR) must verify that the team can intake, triage, contain, remediate, validate, and close a security issue traceably.

## 1. Scope and Handling Principles

The procedures in this lesson apply to two categories of issues:

- **Vulnerability:** A flaw in an application, library, runtime, container image, operating system, configuration, platform service, or deployment workflow that could be exploited to affect confidentiality, integrity, or availability.
- **Credential exposure:** A password, API token, access key, private key, certificate, signing key, session token, database credential, or other authentication secret made public, stored improperly, sent by mistake, written to logs, or showing signs of unauthorized access.

Operational principles:

1. **Prioritize reducing active risk:** If exploitation is likely or an exposed credential remains active, containment must be considered immediately.
2. **Determine scope before concluding:** An affected package does not mean every service is exploitable; a token appearing in a repository does not reveal exactly who has used it.
3. **Do not treat absence of evidence as evidence of safety:** If it is unverified whether an exposed credential was used, proceed under a conservative assumption.
4. **Preserve service availability:** Choose measures that reduce risk without triggering a new outage; for critical keys or credentials, prepare rotation and consumer cutover.
5. **Preserve evidence:** Retain audit logs, timestamps, digests, findings, and decisions; never paste raw secrets into tickets or chat.
6. **One accountable owner until closure:** Security, service, platform, data, and business teams may participate, yet one coordinator and final accountable owner must exist.
7. **Verify by outcome:** Close only after proving the patch/control is effective and any remaining risk is accepted under proper authority.

## 2. Security Issue Handling Lifecycle

A unified workflow ensures on-call teams know an issue's current state and who owns the next step.

~~~mermaid
flowchart TD
    A[Finding or exposure reported] --> B[Create security record]
    B --> C[Triage severity and scope]
    C --> D{Active or urgent risk?}
    D -->|Yes| E[Contain and escalate]
    D -->|No| F[Plan remediation]
    E --> F
    F --> G[Patch, rotate or mitigate]
    G --> H[Validate fix and access state]
    H --> I{Risk reduced and evidence complete?}
    I -->|No| F
    I -->|Yes| J[Close with owner approval]
    J --> K[Review and improve controls]
~~~

States should be clearly defined:

| State | Meaning | Transition Condition |
|---|---|---|
| New | Finding or exposure newly received | Record and detection source exist |
| Triaging | Determining severity, assets, and scope | Investigation owner assigned |
| Containing | Restricting exploitability or credential use | Containment measures and executor recorded |
| Remediating | Patching, reconfiguring, revoking, or rotating | Plan and deadline established |
| Validating | Verifying the fix and access state | Tests/evidence available |
| Exception | Cannot yet remediate; time-bound risk acceptance active | Approver, compensating controls, and review date exist |
| Closed | Remediated and verified | Evidence, owner sign-off, and follow-ups complete |

Never move directly from New to Closed simply because a scanner stopped reporting the finding. Determine why it disappeared, which version was scanned, and whether the scan scope was accurate.

## 3. Finding Intake and Record Creation

Detection sources may include:

- SAST, DAST, SCA, container scans, infrastructure scans, or secret scanners.
- Vendor advisories, CVE feeds, or cloud provider notices.
- Penetration tests, security assessments, or audits.
- Monitoring, WAF, EDR, SIEM, or anomalous behavior alerts.
- Reports from developers, operators, support, or users.
- Credential scanners detecting secrets in repositories, artifacts, logs, or tickets.
- Incident response uncovering signs of unauthorized access.

Each finding needs a unique record linking investigation, remediation, changes, and evidence. At minimum, a record includes:

- Security issue ID, and incident ID if an incident was declared.
- Issue type: vulnerability, exposed credential, suspicious access, or policy violation.
- Detection source and timestamp.
- Service, asset, environment, region, and owner.
- Finding ID, CVE/advisory, or credential type; never store the secret value.
- Relevant component version, image digest, or config revision.
- Impact description and redacted evidence.
- Initial severity, exploitation status, and exposure scope.
- Triage owner, approver, deadline, and status.
- Links to remediation tickets, change records, deployments, and validations.

If a finding contains a raw secret, restrict access to the record and replace the value with a safe reference. Never copy tokens or private keys into an issue "to make checking easier for the team."

## 4. Assessing Vulnerabilities: Not by Score Alone

CVSS helps describe the technical severity of a vulnerability, but does not by itself determine priority in a specific environment. Teams must combine exploitability, exposure, asset criticality, affected data, and existing controls.

Triage questions:

- Which component or version is affected?
- Is that component actually deployed or loaded at runtime?
- Is the vulnerable code path enabled in the current configuration?
- Does the service have public exposure or sit strictly on an internal network?
- What privileges or conditions does an attacker need?
- Is there evidence of active exploitation or signs of compromise?
- Are sensitive data, administrative privileges, or critical business flows involved?
- Are active, verified mitigations in place?
- Is there an official patch, workaround, or risk-reducing configuration?

### Illustrative Priority Matrix

| Tier | Indicators | Operational Action |
|---|---|---|
| Critical | Actively exploited or very high risk; affects public/critical assets, data, or elevated privileges | Trigger security incident, immediate containment, emergency remediation, and continuous updates |
| High | Exploitable under realistic conditions, large impact scope, or significant access path | High priority, clear owner, short policy deadline, and progress tracking |
| Medium | Constrained exploitation conditions or bounded impact | Plan remediation within the defined cycle |
| Low | Low exploitability, limited impact, or effective controls in place | Place in backlog with owner, deadline, and periodic checks |
| Informational | Hardening recommendation or finding without proven practical risk | Record, evaluate, and improve per plan |

Specific tiers and deadlines must follow organizational policy. This table is a reference framework; do not apply it as a default SLA across all environments.

### Combining Exploitability and Business Impact

A vulnerability with a high technical score present only in an undeployed image carries a different priority than a lower-scored flaw actively exploited on a public endpoint. Conversely, an internal component can become a lateral movement path once an attacker gains a foothold.

Assessments must weigh:

- Exploit maturity and signs of real-world exploitation.
- Asset criticality and exposure.
- Data classification and privilege boundaries.
- Blast radius if exploited.
- Detection and containment capabilities.
- Time needed to patch and risk introduced by the patch itself.

Never downgrade severity simply because logs do not show exploitation. Logs may be missing or already tampered with.

## 5. Determining Affected Asset Scope

Before patching, know where the finding lives and where else it persists. A library can appear across multiple images, services, functions, workers, or build artifacts.

Scoping sources:

- SBOMs and dependency graphs.
- Container registries and image digests.
- Runtime inventories or deployment inventories.
- Package managers, lockfiles, and build manifests.
- CMDB/service catalogs and owner mappings.
- IaC repositories and configuration inventories.
- Cloud asset inventories and identity inventories.
- Endpoints, hostnames, regions, accounts, and network exposures.

### Distinguishing Direct and Transitive Dependencies

Direct dependencies are declared by the application. Transitive dependencies are pulled in by another package. A scanner may report an affected package even if the application never calls the relevant code path; verify usage, but never ignore a finding solely because a dependency is transitive.

### Checking Running Artifacts

Do not scan only the current repository. An older image may still run in production, an infrequently deployed worker may miss the patch, or one region may have an incomplete rollout.

Reconcile:

- Source revision and dependency versions.
- Built artifact digests.
- Actual digests in runtime.
- Running environments/regions/instances.
- Rollout status and instances still running old versions.
- Artifacts in registries or caches that could be redeployed.

A finding is fully remediated only once every in-scope deployment is patched, removed, or covered by an approved exception.

## 6. Assessing Credential Exposure

Credential exposure occurs when authentication material appears where unauthorized parties can access it or shows signs of unauthorized use. You do not need proof that someone downloaded the secret before acting.

### Classifying Credentials

| Type | Examples | Primary Risk |
|---|---|---|
| User password | Admin account or service account | Unauthorized login, cross-system reuse |
| API token | SaaS or service API access token | API calls under granted permissions |
| Cloud access key | Access key/service account credential | Cloud resource access and unauthorized provisioning |
| Database credential | Password or connection credential | Data read/modification/deletion |
| SSH/private key | Host or automation access key | Machine and downstream system access |
| TLS private key | Server/client certificate key | Endpoint impersonation or decryption depending on key type |
| Code-signing key | Package/image/release signing key | Signing forged artifacts that appear trusted |
| Session/refresh token | Cookie or session token | Hijacking user or workload sessions |
| Encryption key | Data encryption key | Compromises data confidentiality and availability |
| Recovery/bootstrap secret | Secret used for recovery or initialization | Opens broad access during emergencies |

### Determining Permission Scope

For each credential, identify:

- Identity or principal owning the credential.
- Issuer/provider and account/tenant.
- Scope, roles, permissions, and accessible resources.
- Expiration, status, and revocation mechanism.
- Dependent services, jobs, pipelines, or users.
- Where the credential is stored or used.
- When the credential could first have been exposed.
- Which logs/audits can verify activity.

Never record the secret value in the case file. Use fingerprints, key IDs, credential IDs, or system-issued references for identification.

### Acting Under a Conservative Assumption

If a credential appeared in a public repository, widely shared logs, artifacts, or unmanaged devices, treat it as potentially compromised until revoked/rotated and verified. Deleting the file or revoking access to the secret's storage location does not eliminate copies already downloaded.

## 7. Vulnerability Handling Workflow from Triage to Closure

### Step 1: Confirm the Finding

- Check finding ID, package/component, and version.
- Confirm source/artifact/runtime actually contains that component.
- Confirm advisories, affected ranges, and fixed versions from trusted sources.
- Check for false positives, saving evidence if excluding.
- Record exploit status and exposure.

Do not close a finding simply because a scanner fails to reproduce it in one run. Verify scanner version, database freshness, targets, and scan configuration.

### Step 2: Assess Impact and Priority

- Identify the service owner and asset criticality.
- Evaluate public/internal exposure and trust boundaries.
- Identify affected data, permissions, and journeys.
- Check exploitation signs and related telemetry.
- Set severity, response deadlines, and escalation.

### Step 3: Containment

If active risk exists, choose interim measures:

- Disable the affected feature or endpoint.
- Block routes or restrict access at the gateway/WAF.
- Isolate workloads or segment networks per runbook.
- Downgrade privileges, revoke tokens, or block principals.
- Increase relevant logging/monitoring to detect related activity.
- Shift traffic to patched components if a safe option exists.

Containment must have a scope, owner, expiration, and removal criteria. Avoid overly broad blocking rules that take down the service without meaningfully reducing risk.

### Step 4: Select Remediation

Options may include:

- Upgrading packages/runtimes to fixed versions.
- Applying verified vendor patches or hotfixes.
- Changing insecure configurations.
- Disabling or removing unnecessary components.
- Adding appropriate input validation or policies.
- Replacing the dependency with a supported component.
- Executing migrations or rebuilding artifacts.

Prefer official patches and traceable build pipelines. Never download binaries from unknown sources or manually patch production packages outside controlled processes.

### Step 5: Test and Deploy

- Review diffs and dependency changes.
- Run unit/integration/regression tests commensurate with impact.
- Re-scan the new artifact.
- Check compatibility, performance, and data migrations.
- Save source SHA, build run, artifact digest, and approvals.
- Roll out with guardrails, canaries, or batches where appropriate.

### Step 6: Verify Remediation

- Verify runtime runs the fixed artifact/config.
- Re-scan the right environment and scope.
- Confirm the finding is gone across in-scope assets.
- Confirm containment is no longer needed or converted into a formal long-term control.
- Check SLIs, error rates, and business journeys after the change.
- Monitor for signs of exploitation or anomalous access.

### Step 7: Close and Improve

Record remediation evidence, owner sign-off, residual risk, closed exceptions, and recurrence prevention actions. If the vulnerability stemmed from outdated dependencies or missing patch processes, update pipelines, inventories, and scanning schedules.

## 8. Exposed Credential Handling Workflow

Credential exposure requires rapid response because credentials can stay valid even after the file is deleted. Sequencing depends on credential type and consumer cutover capability, yet must cover the following steps.

### Step 1: Create Incident and Limit Spread

- Create a security incident or credential exposure record.
- Restrict access to the location holding the secret.
- Do not share the credential value further in chat, tickets, or email.
- Record location, discovery time, credential ID/fingerprint, and discoverer.
- Preserve logs/audits and redacted references.
- Identify owner, issuer, scope, and dependent consumers.

If the credential has high privileges, public exposure, or signs of unauthorized use, escalate immediately via the security incident process. Do not wait to finish the entire investigation before starting containment.

### Step 2: Revoke or Disable the Old Credential

If the credential may be used without authorization, revoke or disable it per the issuer's procedure. For tokens with sessions or refresh tokens, consider revoking the related session/token family as well. For access keys, disable the key and check generated roles/sessions.

Some systems require a brief overlap to avoid outages during cutover. If an old credential must stay active during transition, assess the risk, strictly limit the window, and monitor closely. Never let overlap become a permanent state.

### Step 3: Create a Secure Replacement Credential

- Generate the new credential through a managed secret manager, KMS, or identity provider.
- Grant exact scope and least privilege.
- Prefer short-lived credentials/workload identities if architecture supports them.
- Never reuse old secrets or share credentials across services.
- Record credential ID/version, never the secret value.

### Step 4: Cut Over Consumers

List workloads, jobs, pipelines, services, and operators using the credential. Update secret references, deploy, or reload per runbook. Verify each consumer uses the new credential and no longer calls with the old one.

### Step 5: Verify and Complete Revocation

- Verify with the issuer that the old credential is revoked/disabled.
- Perform a controlled access test confirming the old credential is rejected, if policy permits.
- Confirm consumers operate properly with the new credential.
- Check logs/audits after revocation time for continued usage attempts.
- Revoke temporary privileges and delete unnecessary secret copies.
- Update inventory, owner, and rotation metadata.

### Step 6: Investigate Credential Usage

Search activity by identity, key ID, principal, source IP, device, region, API action, and timestamp. Compare against legitimate baselines; identify accessed resources, data, or permissions. If signs of compromise appear, escalate into a security incident per intrusion response procedures.

Do not inspect logs solely from the discovery timestamp forward. Determine earliest known exposure and how long the credential may have existed in a public place.

## 9. Rotation Sequence to Minimize Downtime

Rotation is more than creating a new secret. Every consumer must switch over and have no remaining dependency on the old credential.

A common sequence when the system supports two concurrent credentials:

1. Confirm owner, consumer inventory, and rollback/contingency plans.
2. Create the new credential with least-privilege scope.
3. Store the new credential in the secret manager.
4. Update a test or canary consumer.
5. Verify authentication, authorization, and business behavior.
6. Cut over remaining consumers in batches.
7. Monitor authentication errors and audit events.
8. Confirm no consumers remain on the old credential.
9. Revoke the old credential.
10. Re-verify consumers and audits post-revocation.

If the old credential is actively exposed and usage risk is high, maintaining overlap may be unacceptable. Prioritize rapid revocation, use an approved interim option, or accept controlled downtime. The decision must come from an authorized incident/security owner.

### Dependencies to Account For

- Secret caches or environment variables that update only on restart.
- Connection pools retaining connections authenticated with the old credential.
- Long-running workers that have not reloaded secrets.
- CI/CD variables or scheduled jobs holding old copies.
- External providers requiring propagation time.
- Certificate trust chains with separate overlap/expiry windows.
- Credentials embedded in backups, images, or snapshots.

Never declare rotation complete just because the secret manager holds a new version. Verify live runtime consumers actually use that version.

## 10. Handling by Credential Type

### User or Service Account Passwords

- Reset the password via the identity provider.
- Revoke sessions and refresh tokens where possible.
- Check password reuse and systems sharing the credential.
- Verify MFA, recovery methods, and trusted devices.
- For service accounts, update all workloads and jobs.
- Check login history, failed attempts, and permission changes.

Never send new passwords over routine chat channels. Use the organization's secure provisioning/reset mechanism.

### API Tokens and SaaS Tokens

- Identify token ID, issuer, scope, expiry, and owner.
- Revoke the old token; if needed, revoke the associated token family or sessions.
- Create a new token with minimal scope and appropriate expiry.
- Update consumers, webhooks, integrations, and scheduled jobs.
- Inspect audit logs by API action and resource.
- Verify the old token no longer works.

If the token belongs to a third-party application, verify revocation capabilities, validity windows, and provider contact procedures.

### Cloud Access Keys and Workload Identities

- Identify principal, account/project/subscription, and permissions.
- Disable/revoke the exposed access key.
- Inspect sessions, role assumptions, or tokens derived from that key.
- Inspect control-plane and data-plane audit logs.
- Look for newly created resources, policy changes, new keys, or unusual role bindings.
- Migrate workloads to short-lived identities or federation where possible.
- Verify new permissions and workload health.

Disabling an access key does not always immediately invalidate every session already created from it. Follow the provider's session semantics and execute revocation/expiration procedures accordingly.

### Database Credentials

- Identify database, schema, role, and read/write/DDL privileges.
- Revoke or change the password/credential.
- Update secret references and connection pools.
- Check for open connections using the old credential.
- Inspect query/audit logs across the exposure window.
- Verify privileges do not exceed service needs.
- Reconcile data if signs of unauthorized access or alteration exist.

Do not change the password in just one place if the credential is also stored in workers, migration jobs, backup tools, or BI connectors.

### SSH/Private Keys

- Identify public key fingerprint, accounts, and permitted hosts.
- Remove the public key from authorized keys/identity inventories.
- Revoke certificates or key authorizations if using an SSH CA.
- Replace credentials for automation and deployment systems.
- Inspect login/audit logs on affected hosts.
- Verify the old key does not remain in images, configs, or bootstrap scripts.

### TLS Certificates and Private Keys

- Identify certificate serial, subject/SAN, issuer, expiry, and consumers.
- Revoke the certificate if the private key may be exposed and PKI procedures support it.
- Generate a new key pair and issue a new certificate via the CA.
- Update servers, clients, load balancers, service meshes, and trust configurations.
- Verify certificate chains and client compatibility.
- Verify the old certificate is no longer accepted per policy.

For mTLS, check both client certificates and server trust stores. Replacing a server certificate while forgetting consumer trust bundles can cause an outage.

### Code-Signing Keys and Artifact-Signing Identities

These credentials carry particularly severe impact because they can sign forged artifacts or releases.

- Pause signing pipelines if key compromise is suspected.
- Determine timestamps and artifact digests signed with the affected key.
- Revoke or replace the signer identity/certificate per procedure.
- Inspect KMS/HSM and signing service audit logs.
- Determine which artifacts require re-signing or re-release.
- Update trust policies to reject the revoked signer.
- Verify downstream verifiers received the trust update.

Never simply rotate the key and resume the pipeline without assessing artifacts signed during the exposure window.

### Encryption Keys

Encryption key exposure can affect data confidentiality even without signs of anomalous access. Assess key type, protected data, decryption capability, key versions, and re-encryption procedures. Rotating an encryption key may require retaining the old key in decrypt-only state for historical data—a different decision than authentication credentials. Data owners and security approvers must participate.

## 11. Secrets in Git, Logs, Artifacts, and Collaboration Tools

Credentials can exist in many copies:

- Git commits, branches, tags, forks, and pull requests.
- CI logs, build arguments, test reports, or caches.
- Container layers, packages, binaries, or source maps.
- Shell history, debug output, and crash dumps.
- Chat, tickets, email, or shared documents.
- Backups, snapshots, artifact retention, and developer workstations.
- Monitoring labels, trace attributes, or structured logs.

### Handling Committed Secrets

1. Revoke/rotate the credential before or concurrently with containment.
2. Identify repositories, commits, branches, tags, and forks that may hold the secret.
3. Check whether the credential is used in CI or production.
4. Remove the secret from current source and move it to a secret manager.
5. Scrub Git history if policy requires and it can be done safely.
6. Notify contributors/consumers who must resynchronize the rewritten repository.
7. Inspect related clones, caches, artifacts, and logs.
8. Add secret scanning and policies blocking new credential commits.

Removing a secret from Git history does not invalidate the old credential. Rewriting history can disrupt branches, tags, and clones; coordinate beforehand. Rotation remains mandatory if the credential could have been exposed.

### Secrets in Logs or Telemetry

Do not merely delete logs and consider the incident closed. Determine who had read access to logs, retention, export destinations, and forwarded copies. Apply redaction/filters to prevent recurrence while checking whether the credential was accessed.

If a secret was shipped to an external log platform, assess the provider's retention and deletion workflows. Never assume deleting a record at the source deletes all downstream copies.

## 12. Investigating Signs of Credential Usage

Rotation stops the old credential from authenticating new access, yet does not automatically undo consequences of compromise. Determine what activity happened during the exposure window.

### Evidence Sources

- Identity provider sign-in and token issuance logs.
- Cloud audit/control-plane logs.
- Database authentication, query, and audit logs.
- API gateway, application access logs, and provider audits.
- SSH authentication and host security logs.
- KMS/HSM key usage and signing audits.
- CI/CD pipeline, runner, deployment, and artifact registry logs.
- Network flow, DNS, and endpoint telemetry.

### Indicators to Check

- Logins from unusual source IPs, regions, devices, or times.
- Creation of new access keys, tokens, users, roles, or policies.
- Changes to IAM, firewalls, network routes, or security groups.
- Data access outside normal patterns.
- Creation of resources, snapshots, exports, or workloads without clear owners.
- Changes to pipelines, signing identities, or artifacts.
- Disabling logging, alerts, or security controls.
- Deleting logs or altering retention.

Do not conclude compromise solely from one unfamiliar IP; likewise, do not rule out compromise simply because no alert fired. Cross-check baselines, change records, owners, and multiple log sources. If signs of unauthorized access appear, expand into full incident response per policy.

### Preserving Evidence

- Record discovery time and earliest known exposure.
- Store logs using integrity and access-controlled procedures.
- Record queries, time ranges, identities, and investigators.
- Never modify original log records.
- Redact secrets when creating shared copies.
- Maintain chain of custody if legal investigation requires it.

## 13. Emergency Changes and Deploying Remediation

Actively exploited vulnerabilities or exposed high-privilege credentials may require emergency changes. However, urgency does not mean abandoning all controls.

Emergency change records should include:

- Incident/security ID and emergency justification.
- Severity, assets, and impact.
- Containment already applied.
- Source/config revision and change scope.
- Authorized reviewer/approver.
- Tests/scans run and checks deferred.
- Artifact digest or config revision.
- Rollout strategy, stop conditions, and rollback/roll-forward plans.
- Assigned watchers, dashboards, and observation window.
- Post-deploy validation and exceptions requiring closure.

### Rollout and Guardrails

Choose canary, rolling, or targeted rollouts where blast radius can be bounded. For credential rotation, switch consumers in batches. For security blocks stopping exploitation, monitor false-positive blocking rates on legitimate traffic as well.

Guardrails may include:

- Error rates and latency.
- Authentication failures and authorization denials.
- Database connection failures.
- Service availability and business transaction success.
- Data integrity/reconciliation.
- Unexpected access attempts post-revocation.
- Runtime versions and policy compliance.

If guardrails degrade, pause rollout or switch to an approved contingency. Never automatically roll back a security control if doing so returns the system to an exploitable state; roll-forward or alternative mitigations may be needed.

## 14. Post-Patch or Post-Rotation Verification

An issue is considered resolved only when evidence covers the exact assets and scope.

### For Vulnerabilities

- New build/artifact has a verified version and digest.
- Runtime inventory confirms instances received the fix.
- Scanners re-scan the new image/package/config and report no remaining in-scope findings.
- Regression/security tests verify fixed behavior.
- Interim containment is removed or promoted to a controlled long-term policy.
- SLIs and business journeys show no degradation.
- No old instances or redeployable vulnerable artifacts remain.

### For Credential Exposure

- Issuer confirms the old credential is revoked/disabled.
- Consumers have migrated to the new credential.
- Runtimes and pipelines no longer use the old credential.
- Logs/audits show no successful activity using the old credential after revocation, or every remaining case is investigated.
- New credential has minimal scope and appropriate expiry.
- Secret is removed from improper storage and secret scanning is active.
- Dependent sessions/tokens are revoked or expired per policy.
- Compromise indicators are assessed and follow-ups assigned to owners.

Never use "secret scan clean" as the sole proof of credential rotation. A scanner only proves the scanned location no longer matches the pattern; it does not prove the old credential was invalidated.

## 15. Exceptions and Time-Bound Risk Acceptance

Sometimes immediate patching is impossible due to missing vendor fixes, compatibility, maintenance windows, or data-loss risks. In those cases, manage a formal exception rather than an indefinite backlog item.

Exceptions require:

- Finding ID and affected assets.
- Reason remediation cannot happen now.
- Severity and business impact.
- Threat/exploitability assessment.
- Implemented compensating controls.
- Technical owner and risk owner.
- Authorized approver.
- Expiration date and re-review date.
- Conditions for early cancellation of the exception.
- Final remediation plan.

Compensating controls may include network restrictions, disabled features, reduced permissions, WAF rules, heightened monitoring, or component isolation. Prove the controls operate and cannot be trivially bypassed.

Never use an exception to keep an exposed credential alive if it remains valid and can be revoked/rotated. Where immediate revocation is blocked by dependencies, enforce containment, a short transition window, an explicit risk acceptor, and heightened monitoring.

### Tracking Exceptions

Security dashboards should surface expiring, overdue, ownerless exceptions, or exceptions with untested compensating controls. Upon expiration, issues escalate per policy; never auto-renew.

## 16. Role Assignments and Responsibilities

| Role | Responsibility |
|---|---|
| Security team / security incident lead | Triage, severity, threat assessment, containment guidance, and security verification |
| Service owner | Determine runtime scope, plan remediation, test, and verify service health |
| Platform/cloud owner | IAM, networking, runtime, secret manager, KMS, and auditing |
| Developer/repository owner | Fix code/dependencies, review, and run regression tests |
| Data owner | Assess data, database credentials, integrity, and reconciliation |
| Release/change approver | Approve production changes and exceptions within authority |
| On-call/operations | Execute runbooks, observe, log timelines, and hand off |
| Risk/business owner | Accept residual risk and business impact when required |

For each issue, designate one accountable owner responsible for coordination until closure. Multi-team participation must not dilute final accountability.

## 17. Observability, Metrics, and Security Operations Reporting

Processes work only when teams can see backlogs, turnaround times, and overdue issues.

| Metric | Meaning |
|---|---|
| Open vulnerabilities by severity | Count of open findings per severity tier |
| Time to triage | Time from discovery to classification |
| Time to contain | Time from discovery to containment |
| Time to remediate | Time from discovery to verified remediation |
| SLA breach count | Count of issues overdue per policy |
| Assets affected | Count of services/artifacts/runtimes still in scope |
| Credential rotation completion | Percentage of consumers migrated to the new credential |
| Revocation verification | Count of credentials confirmed invalidated by the issuer |
| Secret recurrence | Count of times secrets reappear after remediation |
| Exceptions expiring/overdue | Exceptions nearing expiration or past due |
| Reopen rate | Findings reopened after closure |
| Unowned findings | Findings lacking an accountable owner |

Do not optimize metrics by closing findings prematurely without verification. Track reopen rates, runtime scope, and evidence quality to avoid "green dashboards" hiding lingering risk.

### Internal Security SLIs/SLOs

Organizations can set targets for triage, containment, remediation, and rotation times by severity. Numbers must be approved against risk appetite, legal obligations, and operational capacity. Reporting should separate:

- New vs. confirmed findings.
- Findings currently under containment.
- Patched findings not yet fully rolled out.
- Rotated credentials not yet verified across all consumers.
- Time-bound exceptions.
- Closed findings with complete evidence.

## 18. Vulnerability Handling Runbook

### Intake

1. Create a security issue linked to its detection source.
2. Identify service, asset, owner, and environment.
3. Verify component/version and affected range.
4. Assess exploitability, exposure, business impact, and signs of exploitation.
5. Set severity, deadline, and escalation.

### Containment/Remediation

1. Apply immediate risk-reduction measures if needed.
2. Identify all affected artifacts/runtimes.
3. Choose a verified patch or workaround.
4. Create a change record, review, and test per risk.
5. Build the new artifact, record digest, and capture scan evidence.
6. Roll out under guardrails and monitor.

### Closure

1. Verify fixed runtime version/config.
2. Re-scan the exact scope and check for regressions.
3. Check for old instances, old images, and incomplete deployments.
4. Confirm containment can be removed or converted into a long-term control.
5. Record residual risk, owner sign-off, and evidence.
6. Update backlog, policies, or pipelines to prevent recurrence.

## 19. Credential Exposure Runbook

### Detection

1. Do not copy or spread the secret further.
2. Create a security incident, recording credential ID/fingerprint and exposure location.
3. Identify issuer, owner, scope, expiry, and consumers.
4. Assess public exposure, privileges, and usage indicators.
5. Escalate if the credential holds high privileges or shows anomalous activity.

### Containment/Rotation

1. Restrict access to the secret's location.
2. Revoke/disable the old credential per urgency.
3. Create a new credential in the appropriate management system.
4. Update consumers per inventory and verify each group.
5. Revoke related sessions/tokens as needed.
6. Verify the old credential is no longer accepted.
7. Monitor authentication/audit logs and investigate activity.

### Closure

1. Confirm all consumers migrated to the new credential.
2. Confirm the secret is absent from active source/logs/artifacts.
3. Record exposure window and audit scope.
4. Reconcile resources/data if compromise indicators existed.
5. Revoke emergency privileges and update inventory.
6. Record evidence, owner sign-off, and follow-ups.

## 20. Example: Library Vulnerability in a Public API

A scanner flags a vulnerable version of a request-handling library in `catalog-api`. The service is public, accepts user input, and runs across two regions.

**Triage:** The service owner confirms the dependency exists in the running image. Security checks the affected range and exploitation conditions rather than relying solely on the lockfile. Inventory reveals one region still runs an older instance from a prior rollout. Policy classifies the finding as High because the endpoint is public and processes customer data.

**Containment:** The team restricts a risky route via a tested gateway policy while increasing error-request monitoring. The rule has an owner and expiration so it does not become unmanaged temporary configuration.

**Remediation:** Developers upgrade the dependency to the fixed version, review diffs, and run unit, integration, regression, and security scans. The pipeline builds a new image, recording commit SHA, build run, and digest. Staging tests confirm compatibility.

**Rollout:** Production deploys by region and batch. Dashboards track error rates, latency, rejected requests, and runtime digests. The team verifies every instance runs the new image, including workers and low-traffic replicas.

**Closure:** The scanner re-scans the image/runtime inventory and confirms the finding is gone from scope. The gateway mitigation is removed once the patch is verified. The security issue closes with scan reports, deployment records, test evidence, and owner sign-off.

## 21. Example: Cloud Access Key Committed to a Repository

A developer spots a service account access key in an internal repository commit. The repository has many contributors and is mirrored to CI. There is no definitive proof yet of unauthorized use.

**Containment:** The team opens a security incident, restricts repository access, and notifies security channels. The credential is treated as potentially exposed; the cloud owner disables the old key per procedure without waiting for Git history rewriting.

**Rotation:** A narrower-scoped identity/credential is created, stored in the secret manager, and rolled out to CI/workload consumers. Pipelines test successfully under the new identity. The team confirms no jobs use the old key, revokes it completely, and checks audits.

**Investigation:** Cloud audit logs are queried by principal/key ID from the earliest commit until revocation. The team checks for key creations, role changes, storage access, and unusual resource provisioning. No unauthorized activity appears in available logs; log gaps are explicitly noted.

**Cleanup:** The secret is removed from current source and Git history is scrubbed per repository procedures. Related CI logs, mirrors, artifacts, and caches are inspected. Secret scanning is enabled at pre-commit/CI and policies blocking credential commits are strengthened.

**Closure:** The record logs credential ID, disable/revoke timestamps, consumer migration evidence, audit query references, scan results, and follow-ups. The key value is never written into the ticket. Absence of anomalous activity is not interpreted as proof the key was never accessed.

## 22. Sample Vulnerability Handling Record

~~~yaml
security_vulnerability:
  id: "VULN-2026-042"
  incident_id: "[incident reference if applicable]"
  source: "container-scan"
  finding:
    advisory: "[CVE or vendor advisory]"
    component: "example-library"
    affected_version: "[detected version]"
    fixed_version: "[verified fixed version]"
    artifact_digest: "[affected digest]"
  asset:
    service: "catalog-api"
    environments:
      - "production"
    owner: "Catalog Platform"
    exposure: "public"
  assessment:
    severity: "high"
    exploit_status: "not_confirmed"
    business_impact: "[impact assessment]"
    evidence: "[restricted evidence reference]"
  response:
    containment: "[control and timestamp]"
    remediation_change: "[change ID]"
    source_revision: "[commit SHA]"
    build_run: "[pipeline run]"
    fixed_artifact_digest: "[new digest]"
    rollout_status: "verified"
  validation:
    rescan: "passed"
    runtime_inventory: "all affected instances updated"
    regression_tests: "passed"
  closure:
    owner: "[accountable owner]"
    approved_by: "[security approver]"
    closed_at: "[timestamp]"
~~~

## 23. Sample Credential Exposure Record

~~~yaml
credential_exposure:
  id: "CRED-2026-018"
  incident_id: "[security incident]"
  credential:
    type: "cloud-access-key"
    credential_id: "[provider key ID or fingerprint]"
    principal: "catalog-deployer"
    issuer: "[cloud account reference]"
    scope: "[permission summary]"
    secret_value_stored: false
  exposure:
    location: "source-control"
    repository: "[repository reference]"
    first_known_at: "[timestamp]"
    detected_at: "[timestamp]"
    access_scope: "[who could read it]"
  response:
    old_credential_disabled_at: "[timestamp]"
    new_credential_reference: "[secret manager reference]"
    consumers_migrated: "[inventory/report reference]"
    sessions_revoked: "[result]"
    old_credential_revoked: true
  investigation:
    audit_window: "[start/end]"
    suspicious_activity: "under_review"
    evidence_reference: "[restricted log reference]"
  validation:
    old_credential_rejected: true
    new_consumers_verified: true
    secret_scan: "passed"
  closure:
    owner: "[accountable owner]"
    security_approver: "[approver]"
    follow_up: "[actions and due dates]"
~~~

The two templates above illustrate record structure only. Use access-controlled references for logs, reports, and the secret manager; never embed passwords, tokens, private keys, or sensitive exploit details in YAML.

## 24. Evidence Required in Operational Readiness Review

ORR must verify the team can handle vulnerabilities and credential exposures from discovery through verified closure.

| Topic | Evidence to Review | Assessment Question |
|---|---|---|
| Ownership | Service catalog, security contacts, and escalation roster | Who holds final accountability when a finding arises? |
| Intake | Finding records, scan/advisory sources, and incident linkage | Can issues be intaken and traced? |
| Triage | Severity, exploitability, exposure, and asset impact | Are issues prioritized by real-world risk? |
| Asset scope | SBOMs, runtime inventories, registries, and dependency graphs | Can every affected artifact/instance be found? |
| Containment | WAF/network/feature/IAM changes and audits | Can risk be reduced immediately with controlled blast radius? |
| Remediation | PRs, fixed versions, tests, scans, and change records | Are fixes properly reviewed and tested? |
| Credential inventory | Credential IDs, owners, scopes, issuers, and consumer mappings | Do we know where credentials are used? |
| Revocation/rotation | Issuer confirmations, secret versions, and consumer migration reports | Are old credentials invalidated and consumers migrated? |
| Investigation | Identity/cloud/database/API audit logs and time windows | Are credential usage and exploitation assessed? |
| Release evidence | Build runs, artifact digests, deployments, and runtime checks | Is production running the verified build? |
| Exceptions | Risk acceptances, compensating controls, approvers, and expiries | Do remaining risks have owners and deadlines? |
| Runbooks/testing | Vulnerability/credential drills and exercise outcomes | Can on-call staff execute procedures under pressure? |
| Metrics | Triage/remediation/rotation times, overdue counts, and reopen rates | Can the team see backlogs and bottlenecks? |
| Closure | Validation reports, owner sign-offs, and follow-ups | Do issues close only with evidence? |

### Minimum Readiness Criteria

Before handing off a service, prove:

- Service owner, security contact, and escalation paths exist.
- Findings carry IDs, assets, severities, deadlines, and accountable owners.
- Triage evaluates exploitability, exposure, business impact, and signs of compromise.
- Inventories can locate affected components, artifacts, runtimes, and consumers.
- Containment and emergency change paths exist with controlled privileges.
- Vulnerability remediation is reviewed, tested, scanned, and verified at runtime.
- Credentials are identified by ID/reference without storing raw secrets in records.
- Procedures exist to revoke/rotate, migrate consumers, and verify old credentials fail.
- Audit logs can be queried and evidence preserved.
- Exceptions have approvers, compensating controls, expiries, and reviews.
- Runbooks are tested and tracked via dashboards/alerts.
- Closure requires evidence and owner sign-off.

If the team does not know where a credential is used or cannot verify an old credential was revoked, exposure handling cannot be declared complete. Document the readiness gap and assign an owner to resolve it.

## 25. Common Mistakes

**Relying solely on CVSS.** Scores do not fully reflect exposure, asset criticality, or active exploitation. Combine threat context and business impact.

**Scanning only current source.** Older images or un-updated instances can still contain vulnerabilities. Reconcile registries and runtime inventories.

**Deleting secrets from Git without rotating.** Historical commits, forks, and clones may persist. Revoke/rotate credentials before or alongside cleanup.

**Waiting for investigation to finish before containment.** Credentials may still be actively abused. For high-risk cases, containment and investigation run in parallel.

**Creating new credentials without locating consumers.** Legacy jobs or workers may keep using exposed keys. Maintain consumer inventories and verify runtime.

**Changing only the secret manager version.** Processes, connection pools, or CI jobs may not have reloaded. Check each consumer.

**Failing to revoke related sessions/tokens.** A disabled access key may have spawned still-valid sessions. Check issuer semantics.

**Skipping activity investigation across the exposure window.** Rotation does not erase prior access trails. Query audits by identity and time window.

**Closing findings when scanners stop alerting.** Scanners may miss assets or runtime may still hold old builds. Verify scope and digests.

**Expiring-never exceptions.** Temporary risk becomes permanent. Mandate owners, approvers, compensating controls, and expirations.

**Removing containment too early.** Patches may not have finished rolling out or been verified. Remove only once exit criteria pass.

## 26. Review Closure Checklist

Before ORR confirms vulnerability and credential exposure handling is ready, check:

- Intake channels, incident linkage, and security owners exist.
- Vulnerabilities are assessed by exploitability, exposure, asset criticality, and business impact.
- Credentials are cataloged by issuer, principal, scope, expiry, and consumers.
- Runtime/artifact/dependency inventories can pinpoint affected scope.
- Severities, deadlines, escalations, and decision authorities are defined.
- Containment can execute rapidly with auditing.
- Patches/remediation include reviews, tests, scans, and artifact digests.
- Credential exposures have revoke/rotate and consumer migration procedures.
- Related sessions, token families, certificates, or signing identities are addressed.
- Audit logs and evidence are preserved across the right time windows.
- Secrets do not appear in tickets, chat, logs, or artifacts post-remediation.
- Live runtime and consumers are verified after changes.
- Exceptions have owners, approvers, compensating controls, and expirations.
- Vulnerability and credential exposure runbooks have been drilled.
- Dashboards track backlogs, SLAs, rotations, and overdue issues.
- Closure requires evidence, residual risk, and owner sign-off.

Strong operational security procedures let teams know where issues reside, what to prioritize, who has authority to act, and which evidence proves risk was reduced. For vulnerabilities, verify fixes across the entire runtime scope. For credential exposures, invalidate old credentials, migrate all consumers, investigate potential prior activity, and validate post-rotation state. When those steps carry clear owners, deadlines, and traceable records, services can handle security incidents faster while preserving operability and auditability.

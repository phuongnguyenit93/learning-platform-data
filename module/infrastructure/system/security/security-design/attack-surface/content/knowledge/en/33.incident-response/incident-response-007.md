# Containment

## Objective

Containment is the set of actions taken to limit the scope, spread rate, and impact of a security incident once sufficient grounds exist to suspect or confirm an incident. The goal is to reduce an attacker's ability to maintain access, move laterally, cause damage, or exfiltrate data, while preserving evidence needed for investigation and recovery.

Containment frequently occurs when information is still incomplete. An isolation decision made too slowly can let the incident spread; an overly aggressive decision can disrupt critical services or destroy evidence. Therefore, the response team must evaluate confidence levels, impact scope, asset value, attack paths, and business impact before selecting measures. Actions must have an accountable owner, timestamp, scope, success criteria, and removal plan.

After this lesson, learners can:

- Distinguish containment from root cause eradication and system recovery.
- Determine isolation scope based on assets, identities, networks, and data flows.
- Choose short-term and long-term measures appropriate to the incident type.
- Preserve evidence and investigative capability while reducing impact.
- Verify containment effectiveness and track conditions for lifting it.

## 1. Role of containment in incident response

An incident may begin with a compromised account, an exploitable server, a malicious dependency, a cloud misconfiguration, or unauthorized data access. If only the first detection point is handled, the attacker may continue using tokens, login sessions, intermediate servers, or other connections to maintain access.

Containment sits between initial detection/analysis and eradication/recovery activities. In practice, phases overlap: the response team may need to lock credentials immediately upon spotting abuse indicators while continuing to gather data to map full scope.

Distinguish three activity groups:

- **Containment:** limit ongoing harm—for example, isolating workloads, revoking tokens, or blocking network flows.
- **Eradication:** remove root causes and persistence traces—for example, removing persistence, replacing compromised images, or patching weaknesses.
- **Recovery:** return services to a trusted operational state, monitor closely, and confirm controls are working.

Do not treat blocking one IP address or rebooting a server as complete containment if other accounts, tokens, or access paths remain valid.

## 2. Confirming signals and determining initial scope

Before taking high-impact actions, confirm signals are sufficient to act. The response team must record detection source, time, involved assets, observed behavior, confidence level, and open assumptions. When severe harm is imminent, cautious temporary measures can be applied while verification continues.

Scope around these questions:

- Which assets show signs of compromise or impact?
- Which accounts, roles, service principals, API keys, tokens, and sessions were used?
- Which systems do the assets connect to, which secrets do they share, or which data can they access?
- Are there signs of lateral movement, new account creation, policy changes, or persistence?
- Which data may have been viewed, modified, deleted, or transmitted outward?
- Do the same indicators appear on other hosts, images, repositories, tenants, or network segments?

Use asset inventory, identity logs, cloud audits, EDR, DNS, proxy, firewall, CI/CD, and data management systems to trace relationships. Clearly document confirmed scope, suspected scope, and unobserved scope. Do not infer an asset is safe solely because no alert fired.

## 3. Selecting a containment strategy

Measures must be proportional to risk and impact. They can be categorized as:

| Strategy | Purpose | Examples |
|---|---|---|
| Block access | Cut off entry paths being abused | Revoke tokens, lock accounts, block malicious endpoints or IPs |
| Isolate assets | Prevent assets from communicating further with other systems | Quarantine endpoints, workloads, containers, or subnets |
| Reduce privileges | Limit actions available to suspected identities | Temporarily remove roles, disable credentials, or narrow scopes |
| Protect data | Stop continued data access or transfer | Pause exports, limit queries, close sharing paths |
| Disable functionality | Remove a specific attack vector | Disable affected endpoint, feature, or integration |
| Control releases | Prevent dangerous code or artifacts from entering operations | Stop pipelines, revoke artifacts, and block deployments |

Short-term measures may prioritize speed and reversibility, such as blocking a network flow or revoking a credential. Long-term measures may require re-segmenting architecture, replacing images, migrating workloads, or switching vendors. Both must be documented in the same incident record.

Before isolating, assess impact on critical services, human safety, in-flight transactions, and operational continuity. If full shutdown is impossible, look for restrictive measures such as allowing only essential traffic, switching to read-only mode, or isolating zone by zone. During severe ongoing threats, the incident commander may decide to prioritize preventing damage and notify service owners immediately afterward per emergency procedures.

## 4. Containment by asset layer

### Identities and access sessions

When an account or credential is suspected compromised, identify credentials potentially exposed and their privilege scope. Revoke or rotate passwords, API keys, access tokens, refresh tokens, certificates, and related secrets. Invalidate active sessions when needed; inspect service principals, machine accounts, SSH keys, and federation mechanisms. After rotation, update secret stores and verify legitimate workloads use the new credentials.

Changing a user's password alone may be insufficient if refresh tokens, session cookies, keys, or copied credentials remain valid. Inspect token issuance logs, MFA changes, device registrations, and newly created identities. Ensure emergency accounts are strictly managed and monitored.

### Endpoints, servers, and workloads

Place suspected compromised hosts into EDR isolation or restrict communication via network policies. If forensic investigation is required, coordinate with responders to preserve memory, logs, and process state before powering off. Avoid deleting files or rebuilding before determining evidence collection requirements. For containers or cloud workloads, record image digest, instance ID, metadata, volumes, and network attachments before replacement.

If service continuity is required, traffic can shift to verified clean instances while isolating suspect instances. Never return a clone of a suspected compromised workload to the pool merely because health checks pass.

### Networks and external services

Block or restrict flows to identified command infrastructure, separate affected segments, and inspect egress paths. Block using specific, controlled indicators to avoid disrupting legitimate services sharing infrastructure. If DNS, proxy, or gateway abuse is suspected, inspect configurations and logs before making changes. For partners or SaaS, revoke integration permissions, webhook secrets, or restrict API keys within the affected scope.

### Applications, APIs, and data

Disable exploited endpoints or features, restrict query permissions, and pause export flows when data exfiltration threatens. Identify involved requests, users, objects, and records. Preserve audit logs and access metadata. If switching an application to read-only mode, inspect background processes, queues, and integrations that might continue writing data.

### Supply chain and pipelines

When malicious code or dependencies are suspected, pause related pipelines and releases; isolate runners showing signs of compromise; revoke build/deploy tokens; block artifacts by digest; inspect caches, registries, and distributed packages. Identify artifacts already deployed from affected sources. Do not merely delete a dependency from a repository if old images or release bundles are still running.

## 5. Preserving evidence during containment

Containment must not destroy the ability to determine root cause and scope. Before or during actions, record:

- Detection timestamp, decision timestamp, and executor.
- Affected assets, identities, addresses, tokens, or artifacts.
- Pre-change state: configurations, processes, connections, image digests, and access sessions.
- Collected logs, alerts, snapshots, memory captures, or other evidence.
- Commands or operations executed, results, and errors encountered.
- Service impact and notifications sent to owners.

Keep originals or controlled copies, record source and collection time, restrict access, and ensure integrity per organizational forensic procedures. Never send secrets or sensitive data into unapproved communication channels. If immediate credential revocation is needed, record identifiers and preservable evidence prior to revocation, without delaying urgent protective action just to finish paperwork.

## 6. Coordination, approval, and communication

Designate an incident commander or containment coordinator. This role maintains the action list, priorities, status, owners, and decisions needing approval. Every action must have a specific scope, executor, verifier, and completion criteria.

Notify service owners, operations, security, legal, privacy, or customer relations teams as appropriate to the incident's nature and policy. Communications should state what is known, what is unconfirmed, current impact, ongoing actions, and the next update time. Avoid speculating on cause or scope without evidence.

For high-disruption actions, identify decision authorities and fallback plans. In emergencies, runbooks should authorize rapid action within delegated scope while requiring documentation and post-action review. Prevent multiple teams from executing conflicting changes without central coordination.

## 7. Verifying containment effectiveness

After each action, verify the objective was achieved. Examples:

| Action | Verification method |
|---|---|
| Revoke token | Old token is no longer accepted; related sessions are invalidated |
| Lock account | New logins and current sessions are denied; no unhandled alternative credentials remain |
| Isolate host | Host cannot communicate outside authorized investigation channels |
| Block network flow | Testing from relevant source confirms connection is blocked; legitimate flows still work |
| Pause pipeline | No jobs or runners continue publishing artifacts from affected sources |
| Disable endpoint | Affected requests are no longer served; other safe functions are verified |
| Restrict data | Export/query permissions are narrowed and audit logs record the decision |

Continue monitoring to detect attackers switching infrastructure, credentials, or access paths. If new activity emerges, expand containment scope and update investigative hypotheses. Do not declare containment complete just because one indicator stops appearing in a single log source.

## 8. Conditions for lifting containment and moving to recovery

Lift isolation only with evidence that the threat is controlled and the asset is fit to return to operations. Before reopening connections or enabling features, confirm:

- Incident scope is sufficiently understood to make decisions.
- Root cause or abused access path has been removed or controlled.
- Affected credentials and sessions have been revoked or rotated.
- Workloads, images, or applications have been rebuilt from trusted sources and tested.
- Permissions, network policies, logging, and protective configurations are verified.
- Someone is accountable for heightened monitoring and rollback-to-containment criteria.

Lift measures incrementally, favoring low-risk zones or canaries. Retain rapid re-isolation capability if anomalous signals return. Document rationale, evidence, approver, and timestamp for lifting each measure.

## 9. Example: compromised cloud workload

Monitoring detects a cloud workload opening connections to an unfamiliar endpoint and using a service account to read object storage beyond normal behavior. The response team confirms the workload runs in production with access to multi-customer data.

The incident commander orders saving instance metadata, image digest, cloud audit logs, network connections, and session information prior to isolation. The cloud team restricts the workload's egress, strips broad read permissions from the service account, and revokes active tokens. Operations shifts traffic to clean instances built from verified images. The data team inspects object storage access logs to identify read objects and preserve evidence.

After initial containment, the team finds similar credentials used by a CI job. Scope expands to inspect runners, pipelines, secret stores, and published artifacts. Once related credentials are rotated, suspect runners quarantined, and clean images deployed, the team verifies no unauthorized access remains. Isolation measures are lifted incrementally per plan while heightened monitoring continues.

This example demonstrates containment must cover workloads, identities, data, and pipelines together. Isolating only the first instance leaves valid credentials able to open another attack path.

## 10. Common errors

- **Handling only the first detection point:** misses related tokens, accounts, hosts, or access paths. Expand investigation along asset and identity relationships.
- **Powering off hosts immediately without assessing evidence:** can lose memory or runtime state needed. Coordinate evidence collection when the situation allows.
- **Blocking IPs only:** attackers can change infrastructure or use valid credentials. Combine identity, endpoint, network, and data controls.
- **Revoking one credential while missing other sessions:** refresh tokens, certificates, or service accounts may remain valid. Inventory related credentials and sessions.
- **Over-broad isolation:** causes unnecessary disruption. Use the smallest effective scope that still stops harm.
- **Not verifying post-action:** configurations may not propagate or alternative paths exist. Test from relevant sources and identities.
- **Lifting containment too early:** assets may revert to a vulnerable state. Set clear criteria and reopen in stages.
- **Failing to log decisions:** hinders investigation, auditing, and lessons learned. Maintain a unified timeline and action record.

## 11. Containment checklist

- [ ] Confirmed signal, recorded source, and confidence level.
- [ ] Identified related assets, identities, data, and connection paths.
- [ ] Selected measures proportional to risk and operational impact.
- [ ] Assigned commander, executor, and verifier.
- [ ] Collected evidence prior to or alongside changes when conditions permit.
- [ ] Revoked at-risk credentials, tokens, and sessions.
- [ ] Isolated hosts, workloads, networks, functions, or pipelines within scope.
- [ ] Verified each action and monitored for access path switching.
- [ ] Documented impact, decisions, notifications, and current status.
- [ ] Defined containment-lifting, rollback, and heightened monitoring criteria.

## Conclusion

Containment limits harm while the response team continues determining incident root cause and scope. Effective measures must cover related access paths and identities, preserve evidence, weigh business impact, and be verified after execution. Lift isolation only with grounds that the cause is controlled and systems can resume operations under appropriate monitoring.

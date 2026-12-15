# Post-incident attack surface review

Post-incident attack surface review is the activity of re-examining the attack surface after a security incident has been detected, contained, and handled to the necessary degree. The goal is to identify assets, entry points, data flows, identities, trust boundaries, and dependencies that enabled the incident; find similar attack paths still existing; and turn incident lessons into verifiable changes in design, operations, and monitoring.

An incident often reveals only part of the problem. Logs might show an attacker entered through an API, yet deeper causes may be an unowned legacy endpoint, an overly privileged service account, shared secrets, direct access paths bypassing a gateway, or monitoring missing DNS changes. If only the initial exploit point is patched, attack paths sharing the same conditions may still exist.

Post-incident review must combine technical evidence, timeline, asset inventory, data flow diagrams, identity relationships, and configuration changes. Outputs must show what happened, why controls failed to prevent or detect in time, which surfaces remain exposed, who is accountable, and how improvements will be verified. This activity focuses on systems and conditions creating risk, not blaming individuals.

This lesson covers scoping, preserving evidence, reconstructing attack paths, reviewing all related surfaces, evaluating controls, prioritizing remediation, updating inventory, and verifying post-incident changes.

## Learning objectives

After this lesson, learners can:

- Explain the purpose and timing of a post-incident attack surface review.
- Distinguish incident response, root cause analysis, lessons learned, and attack surface review.
- Scope assets, identities, entry points, data flows, and dependencies involved in an incident.
- Reconstruct timeline and attack paths from preserved evidence.
- Analyze direct causes, contributing factors, and missing or bypassed controls.
- Locate similar assets and attack paths that may not yet have been detected.
- Evaluate changes across cloud, network, API, identity, endpoint, vendor, and software supply chain.
- Convert findings into remediation with owner, priority, deadline, and verification criteria.
- Update inventory, data flows, trust boundaries, threat models, and detection coverage.
- Measure completion of post-incident actions and check recurrence risk.

## 1. What is a post-incident attack surface review?

A post-incident attack surface review is a structured review after an incident to understand how the attack surface enabled the incident to occur, expand, or persist. Scope does not stop at the directly exploited server or endpoint. It examines assets and relationships that could enable an attacker to enter, elevate privileges, move laterally, access data, maintain presence, or return.

A solid review answers these questions:

1. Which assets were impacted, served as entry points, or lay along the attack path?
2. Which entry points were reachable from the Internet, internal networks, partners, or other workloads?
3. Which identities and credentials were used, exposed, or abused?
4. Which data crossed which trust boundaries?
5. Which controls prevented, detected, limited, or failed?
6. Are there similar assets or attack paths not yet inspected?
7. What changes are needed to reduce the attack surface and prevent recurrence?
8. What evidence will prove the changes took effect?

Reviews can start once containment and urgent actions have stabilized. For prolonged incidents or multi-system involvement, reviews can be phased: rapid review to close existing exposure, followed by deeper analysis once evidence and scope clarify.

## 2. Distinguishing incident response and attack surface review

Incident response focuses on detection, analysis, containment, eradication, recovery, and handling coordination. Attack surface review uses those outputs to identify systemic conditions that created or amplified risk and similar surfaces needing inspection.

| Activity | Core question | Output |
|---|---|---|
| Incident response | How is the incident unfolding and how must it be controlled? | Timeline, containment, eradication, recovery, and incident record. |
| Root cause analysis | What underlying conditions led to the incident? | Root causes, contributing factors, and causal evidence. |
| Lessons learned | What must the organization improve? | Lessons, decisions, and action items. |
| Attack surface review | Which assets, entry points, flows, and relationships created or sustain attack paths? | Asset delta, attack paths, control gaps, remediation, and verification plan. |
| Retest | Have measures reduced or eliminated exposure? | Verification evidence and finding status. |

Activities may share evidence and participants, but goals must not be conflated. An incident may be contained while the attack surface still remains. Conversely, some remediation needs planning after investigation wraps up to avoid destroying evidence or disrupting systems.

## 3. Principles for conducting reviews

Post-incident reviews should follow these principles:

- **Evidence first:** conclusions rely on evidence with clear origin, timestamps, and limitations.
- **System focused:** analyze technical, procedural, and control conditions instead of blaming individuals.
- **Scope aware:** explicitly state assets and time windows inspected, and where data was insufficient.
- **Least disruption:** prefer read-only collection and coordinate changes through standard workflows.
- **Traceability:** every finding links to evidence, owner, action, and verification criteria.
- **Risk based:** prioritize attack paths with high impact and high recurrence likelihood.
- **No premature closure:** do not treat a single patch as complete if similar attack paths remain.
- **Continuous update:** update inventory, diagrams, and threat models as new evidence emerges.

A review may conclude that some initial hypotheses are unsupported by evidence. Explicitly noting this prevents turning speculation into fact in reports and follow-up actions.

## 4. Determining timing and scope

Begin the review once urgent operations are stable enough for the team to analyze without hindering containment. Do not wait for all recovery work to finish before listing exposures needing remediation.

Scope should consider:

- Incident scope and timeframe.
- Directly compromised or altered assets.
- Assets linked via identity, network, API, data flow, and dependency.
- Potentially affected accounts, tokens, certificates, keys, and service identities.
- Related cloud services, containers, endpoints, databases, storage, and SaaS.
- Vendors, managed services, CI/CD, and software supply chain.
- Production, staging, development, and disaster recovery environments connected to the incident.
- Copies, replicas, images, backups, or templates capable of recreating vulnerable state.

Scope needs clear boundaries: what is verified, what is under investigation, and what could not be checked. If evidence shows a dependent system may be affected, expand scope per procedure and record the reason.

## 5. Gathering inputs and preserving evidence

Reviews rely on evidence from incident response and operational sources. Before analyzing, determine which sources were collected, who manages them, collection times, integrity, and limitations of each source.

Commonly useful sources:

- Incident timeline, incident ticket, and containment decisions.
- Alerts, SIEM events, EDR telemetry, and cloud audit logs.
- Network flows, DNS queries, proxy, firewall, and load balancer logs.
- API gateway, application, authentication, and authorization logs.
- IAM policies, role assignments, service accounts, and token issuance records.
- Container runtime, orchestration events, image digests, and deployment history.
- Database audits, query logs, object access logs, and storage policies.
- Secret managers, KMS, certificate issuance, and key rotation records.
- CI/CD pipelines, source control, build provenance, and artifact registries.
- Change management, service catalogs, asset inventory, and ownership records.
- Vendor notices, support cases, and third-party access records.

Preserve evidence per incident response procedures. Record source, collector, timestamp, method, hash, or integrity mechanism where appropriate. Never edit originals during analysis. Working copies for investigation must reside in storage with appropriate access control and retention.

### 5.1. Evidence register

| Field | Description |
|---|---|
| Evidence ID | Unique reference identifier. |
| Source | System or person providing the evidence. |
| Time range | Time window covered by the data. |
| Collected at | Collection timestamp. |
| Collector | Person or service identity executing collection. |
| Method | Export, API query, image acquisition, or log collection. |
| Integrity | Hash, signature, or integrity assurance mechanism. |
| Scope | Relevant asset, tenant, region, or system. |
| Limitations | Retention gaps, clock skew, missing fields, or sampling. |
| Storage reference | Controlled storage location. |

Never place plaintext secrets, tokens, or personal data inside review documents. Use references, safe fingerprints, or redacted copies.

## 6. Reconstructing the incident timeline

The timeline forms the foundation linking observations into a testable sequence of actions. Timestamps across systems can vary due to time zones, clock drift, ingestion delay, or log buffering.

Milestones to locate:

- Reconnaissance or initial access activity.
- First anomalous request, exploit attempt, or authentication.
- When credentials were abused or tokens were issued.
- Changes to permissions, configurations, DNS, routes, or firewalls.
- Lateral movement between services or network segments.
- Data access, queries, or exports.
- Persistence, scheduled tasks, new accounts, or unusual deployments.
- First alert and analyst confirmation time.
- Containment, credential revocation, host isolation, or route blocking.
- Eradication, recovery, and service verification.
- Post-incident emergency changes.

Each event should include raw timestamp, time zone, log source, asset, actor, action, and confidence level. When normalizing to UTC, retain original values for traceability. Do not assert exact ordering if clock skew or log retention does not allow it.

~~~mermaid
flowchart TD
    A[Initial access] --> B[Execution on exposed asset]
    B --> C[Credential or token abuse]
    C --> D[Privilege expansion]
    D --> E[Lateral movement]
    E --> F[Data access or impact]
    F --> G[Detection and containment]
    G --> H[Eradication and recovery]
    H --> I[Attack surface review]
    I --> J[Remediation and verification]
~~~

The diagram is an illustrative model. Real timelines may have parallel branches, multiple entry points, or unconfirmed steps. Use confirmed, probable, and unknown statuses to distinguish confidence levels.

## 7. Identifying impacted and related assets

Do not inspect only the host named in an alert. An asset may be an entry point, pivot, credential store, data processor, or dependency leveraged by an attacker.

Inventory:

- Public IPs, domains, subdomains, endpoints, and certificates.
- VMs, containers, pods, serverless functions, and workloads.
- APIs, gateways, ingress, reverse proxies, and load balancers.
- Databases, queues, caches, object storage, and search indexes.
- Identity providers, directories, roles, groups, and service accounts.
- CI/CD runners, build agents, source repositories, and artifact registries.
- SaaS, support portals, vendor connections, and remote access.
- Backups, snapshots, images, templates, and disaster recovery assets.
- Network devices, user endpoints, and administrative systems.
- Shadow IT assets or unowned assets uncovered in evidence.

For each asset, record a stable asset ID, owner, environment, criticality, exposure, processed data, dependencies, active timeframe, and inventory source. Single IPs or hostnames can change; maintain mapping history to avoid misassigning owners.

## 8. Reviewing initial entry points

An entry point is where an attacker first had the ability to interact with the system or where evidence indicates unauthorized access began.

Entry point groups to examine:

- Public web and API endpoints.
- VPN, remote desktop, SSH, bastions, and remote management.
- Identity federation, SSO, OAuth applications, and password resets.
- Email, collaboration platforms, and file sharing.
- Public cloud services, storage, control planes, and metadata endpoints.
- Vendor access, support accounts, and managed services.
- CI/CD webhooks, package registries, and build pipelines.
- DNS, certificates, subdomains, and domain takeover conditions.
- Network appliances, firmware, management interfaces, and exposed protocols.
- User endpoints, browser extensions, and software distribution.

Cross-check entry points against pre-incident inventory and network exposure. Look for unowned endpoints, legacy routes, old API versions, public test environments, expired vendor accounts, or services directly reachable outside gateways.

Do not assume the first entry point is the sole cause. An attacker may have obtained credentials earlier or entered via a third-party system. Clearly state which evidence confirms initial access and which hypotheses remain unproven.

## 9. Building attack paths from evidence

An attack path describes the sequence of conditions and actions enabling an attacker to move from an access point to a target asset or impact.

An attack path may include:

1. Reachable entry point.
2. Vulnerability, weak configuration, or exposed credential.
3. Actor's initial privileges.
4. Crossed trust boundary.
5. Subsequent permissions or identities used.
6. Connections to other services or data stores.
7. Data access, configuration modification, or persistence.
8. Final impact.

~~~mermaid
flowchart LR
    E[Exposed API] --> V[Authorization weakness]
    V --> U[Low privilege user context]
    U --> S[Over-privileged service]
    S --> D[(Sensitive data store)]
    S --> Q[Queue or worker]
    Q --> X[Secondary system]
    D --> I[Data exposure]
    X --> I
~~~

When constructing paths, separate observed actions from inferred steps. For instance, logs prove a service account queried a database; that alone does not prove the attacker read every table. Supplemental evidence on queries, results, exports, or data access is required.

A path can be blocked at multiple points. Record effective controls too so working defenses are retained.

## 10. Reviewing identities and credentials

Identity often links multiple assets. One broadly privileged or shared credential can turn a minor entry point into a lateral movement path.

Review:

- User accounts, privileged accounts, and service accounts appearing in the timeline.
- Roles, groups, permissions, and policies before/after the incident.
- Token issuers, audiences, scopes, expiries, and delegations.
- API keys, access keys, SSH keys, certificates, and client secrets.
- Workload identities and service-to-service authentication.
- MFA, conditional access, and session lifetimes.
- Inactive, orphaned, shared, or vendor accounts.
- Issuance, rotation, revocation, and break-glass procedures.
- Support, operator, and automation privileges.
- Trust relationships across domains, tenants, cloud accounts, and identity providers.

Check whether credentials were reused, over-privileged, non-expiring, stored in artifacts, or usable at other audiences. Determine which tokens or keys were revoked and which copies might remain valid.

If a service account was abused, find every workload and pipeline using the same identity. Changing a secret in one service is insufficient if the old credential remains stored in workers, backups, or other environments.

## 11. Reviewing privilege escalation and lateral movement

Beyond the initial entry point, attackers can exploit broad permissions, trust relationships, network configurations, or workload control rights to expand scope.

Paths to check:

- Local privilege escalation and OS administrative rights.
- Cloud IAM role assumptions and permission escalation.
- Kubernetes service accounts, RBAC, secrets, and control plane access.
- Broadly scoped service-to-service tokens.
- Shared administrator credentials or SSH keys.
- Cross-tenant, cross-domain, cross-subscription, or cross-account trusts.
- Network segments permitting unnecessary connectivity.
- CI/CD runners with production access.
- Backups or management planes with broad permissions.
- Workers, queue consumers, and automation leveraging service permissions.

Look for similar attack paths across assets in the same group, image, template, or policy. Do not patch only a specific account if the root cause is a role assigned across a whole workload group.

## 12. Reviewing data flows and trust boundaries

A data breach or unauthorized modification incident must be examined across the full data flow: source, processing, storage, transit, and consumption.

Determine:

- Which data was accessed, modified, or at risk of exposure.
- Data sources and downstream systems.
- API, queue, event, file transfer, or replication paths.
- Boundaries between the Internet, DMZ, application, data layer, and vendors.
- Encryption in transit and at rest.
- Authorization at each service and data store.
- Caches, exports, backups, analytics, and search indexes.
- Data retention, deletion, and recovery capability.
- Data classification and tenant separation.

~~~mermaid
flowchart LR
    A[External request] --> B[API gateway]
    B --> C[Application service]
    C --> D[(Primary database)]
    C --> E[Event broker]
    E --> F[Analytics worker]
    F --> G[(Analytics store)]
    C --> H[Object storage]
    D --> I[Backup]
    H --> I
    style B fill:#e8f1ff,stroke:#4776b8
    style C fill:#e8f1ff,stroke:#4776b8
~~~

Data flow diagrams must show trust boundaries and identities at every hop. If an attacker accessed data via an export job or analytics store, locking down only the initial endpoint is insufficient.

Do not assume data was deleted just because primary records are gone. Inspect replicas, caches, backups, logs, data lakes, and file exports against retention policies.

## 13. Reviewing cloud, network, and configuration surface

Incidents can stem from cloud or network configurations exposing services, permitting unexpected access, or creating bypasses around central controls.

Inspect:

- Security groups, firewalls, network ACLs, and route tables.
- Public IPs, load balancers, ingress, and private endpoints.
- Cloud accounts, projects, subscriptions, and regions.
- IAM policies, resource policies, permission boundaries, and trust policies.
- Public buckets, snapshots, images, and object ACLs.
- Metadata services, control planes, and management endpoints.
- DNS records, dangling CNAMEs, and certificate SANs.
- Kubernetes ingress, network policies, RBAC, and admission controls.
- Configuration drift, IaC state, and recreation templates.
- Bastions, VPNs, peering, transit gateways, and private connectivity.
- Monitoring, metrics, debug, and health endpoints.

Compare configurations pre-incident, during the incident, and post-containment. An emergency change may temporarily close exposure without fixing the source generating the configuration. Locate pipelines, templates, or policies capable of reapplying old configs.

## 14. Reviewing applications, APIs, and runtime

For applications and APIs, reviews must inspect public routes, internal routes, old versions, administrative functions, and asynchronous flows.

Review:

- API inventory and route discovery.
- Authentication, authorization, and object-level access.
- Input validation, deserialization, and injection sinks.
- File upload, download, preview, and export.
- Error handling, stack traces, and debug modes.
- CORS, caching, cookies, and security headers.
- GraphQL resolvers, WebSocket channels, and gRPC methods.
- Legacy API versions, undocumented endpoints, and test routes.
- Feature flags, plugins, extensions, and dynamic code loading.
- Runtime dependencies, packages, and image digests.
- Secrets/configuration in bundles, environments, and logs.
- Rate limits, abuse controls, and workflow states.

Compare current routes and configs with those at incident time. If a route was removed, check other API versions or origin endpoints providing equivalent functionality.

## 15. Reviewing endpoints, email, and user devices

If an incident began at an endpoint or user account, examine devices, software, and configuration distribution paths.

Inspect:

- EDR coverage and sensor status.
- Patch levels, OS builds, and vulnerable software.
- Local admins, credential caches, and browser sessions.
- Extensions, scripts, macros, and application allowlisting.
- Email gateways, attachment handling, and link protection.
- Device management, compliance state, and disk encryption.
- Remote support tools and vendor access permissions.
- USB, removable media, and peripherals within incident scope.
- Local secrets, SSH keys, certificates, and developer credentials.
- Endpoint backups and restore mechanisms.

Search for other devices sharing the same image, policy, software version, or users with matching privileges. If the incident originated on an unmanaged endpoint, assess inventory gaps and how new devices are detected.

## 16. Reviewing vendors and software supply chain

Third parties can be entry points, data stores, build components, or trust relationships. Reviews must capture risks crossing organizational boundaries.

Review:

- Vendor identities and support accounts.
- Partner VPNs, remote access, API keys, and certificates.
- Scope of data vendors are allowed to access.
- SaaS integrations, OAuth consents, and webhooks.
- Source repositories, CI/CD runners, and build artifacts.
- Package registries, dependencies, container base images, and plugins.
- SBOMs, provenance, signing keys, and release processes.
- Access revocation when contracts or support engagements end.
- Incident notices from vendors and when the organization received them.
- Contractual notification, retention, and investigation right terms.

If a dependency was compromised, identify which artifacts contain it, which builds used it, and which workloads run it. If a vendor account was abused, check accounts, tokens, and integrations sharing the same trust model.

Do not blame a vendor solely because a request originated from vendor infrastructure. Evidence on identity, requests, permissions, and each party's responsibilities is required.

## 17. Checking persistence and return paths

Containment may block known entry points while attackers retain persistence or alternative access paths.

Areas to check within incident scope:

- New or unusually altered user and service accounts.
- New SSH keys, authorized keys, certificates, and API tokens.
- Scheduled tasks, cron jobs, startup items, and services.
- Container images, sidecars, init containers, and deployment manifests.
- Cloud access keys, role trusts, policies, and automation.
- OAuth apps, refresh tokens, webhooks, and integrations.
- DNS records, proxies, firewall rules, and remote access configs.
- CI/CD pipelines, runners, build hooks, and artifacts.
- Backups, snapshots, or templates capable of restoring persistence.
- Mail forwarding, inbox rules, and delegation.
- Modified monitoring agents or security tools.

Use approved evidence and investigative methods. Never perform destructive actions or delete artifacts before the incident response team preserves evidence. Post-eradication, retest return paths to confirm persistence is gone and no self-recreation mechanism remains.

## 18. Evaluating effective controls and control gaps

Do not list only what failed. Identify which controls limited impact, detected behavior, or aided recovery.

Evaluate across stages:

| Stage | Controls to review |
|---|---|
| Prevention | Secure configuration, patching, MFA, least privilege, segmentation, input validation. |
| Detection | EDR, SIEM, cloud audits, anomaly detection, DNS/network monitoring. |
| Containment | Network isolation, token revocation, account disablement, firewall blocking. |
| Eradication | Image rebuilds, secret rotation, persistence removal, policy corrections. |
| Recovery | Restore validation, integrity checks, access reviews, heightened monitoring. |
| Learning | Asset inventory, threat models, detection rules, runbooks, and training. |

For each control, document:

- What was the control designed to prevent or detect?
- On which assets was it deployed?
- Was it active at the time of the incident?
- Did the attacker bypass it, evade it, or never touch it?
- What evidence demonstrates effectiveness or failure?
- Which conditions prevented coverage?
- How can coverage or signal quality be improved?

A control failing to alert could stem from uncollected logs, broken parsers, missing retention, uncovered rules, or untriaged alerts. Distinguish these causes to choose the right action.

## 19. Analyzing root causes and contributing factors

Root cause analysis must go deeper than writing "server unpatched" or "user clicked link." Identify technical and organizational conditions that enabled the incident to occur and persist.

Common factor groups:

- Assets uninventoried or unowned.
- Long-lived exposures unreviewed.
- Broadly privileged identities or shared credentials.
- Unclear or unenforced trust boundaries.
- Internal services trusting requests from internal networks.
- Dependencies or images lacking update processes.
- Insufficient logging to attribute actions.
- Alerts lacking owners or SLAs.
- Change processes omitting DNS, cloud, and vendors.
- Backups or templates retaining old configs.
- Exceptions without expiry or review.
- Lack of testing for secondary access paths.

Use causal chains to connect conditions and outcomes. Avoid stopping at one factor when evidence shows multiple conditions were jointly necessary.

For example: an admin endpoint was Internet-reachable due to a broad security group; the endpoint did not enforce MFA; the service account had read rights across tenants; logging omitted the actor; no alert fired because the route was missing from inventory. Each factor contributed part of the attack path.

## 20. Finding similar assets and attack paths

A finding on one asset may simply manifest a common configuration pattern or workflow.

Search for similar groups:

- Same image, package, base image, or deployment template.
- Same security group, IAM role, trust policy, or network segment.
- Same API gateway, framework, middleware, or route pattern.
- Same service account, secret, or certificate authority.
- Same vendor, SaaS integration, or CI/CD runner.
- Same DNS zone, domain registrar, or certificate profile.
- Same storage policy, backup config, or export workflow.
- Same environment, region, tenant, or business unit.
- Same owner team or change workflow.

Use stable attributes to scope, rather than searching solely by hostname or service name. Search results must be verified because identically named assets may differ in config and ownership.

If the same root cause is found on other assets, create separate findings or link under a parent issue depending on tracking systems. Every asset still needs an owner, scope, deadline, and retest evidence.

## 21. Assessing impact and prioritization

Prioritize remediation by how easily attackers can reuse the attack path, exposure level, and organizational impact.

Factors:

- Internet exposure and reachability from untrusted sources.
- Asset and data criticality.
- Permissions of involved identities or workloads.
- Lateral movement potential and blast radius.
- Access paths to control planes or security tooling.
- Prevalence of the root cause across multiple assets.
- Credentials or keys usable across multiple systems.
- Evidence of exploitation or data access.
- Likelihood of recreating vulnerable configs.
- Duration of existence and current detection level.
- Vendor dependencies or external coordination lead time.

A matrix can be used:

| Exposure | Impact | Priority direction |
|---|---|---|
| Public, easily reachable | Critical/high | Handle urgently, verify containment, and locate similar assets. |
| Internal, broad privileges | High | Restrict identities, segment, and inspect lateral movement paths. |
| Limited access, sensitive data | High | Inspect authorization, data flows, and audits. |
| Low exposure, low impact | Medium/low | Place into backlog with owner, deadline, and tracking. |
| Unclear exposure or impact | Unknown | Collect rapid evidence to reduce uncertainty before lowering priority. |

Do not downgrade severity merely because the initial entry point was blocked. Credentials, secondary routes, or copies may remain.

## 22. Building a post-incident remediation plan

Each action must address a specific condition and define how results are verified.

A remediation record should contain:

- Finding or review item ID.
- Issue description and evidence.
- Asset, owner, and scope.
- Root cause or contributing factor.
- Specific action.
- Priority and rationale.
- Implementing owner and reviewer.
- Due date and dependencies.
- Expected risk reduction.
- Pass/fail criteria.
- Evidence to preserve.
- Rollback or disruption handling plan.
- Status and retest schedule.

Action groups may include:

- Removing unnecessary endpoints or assets.
- Patching packages, rebuilding images, and completing full rollout.
- Reducing IAM, service account, and token scopes.
- Rotating/revoking credentials and certificates.
- Tightening firewalls, security groups, and network routes.
- Adding authorization inside resource-owning services.
- Blocking direct access paths bypassing gateways.
- Fixing data flows, encryption, storage policies, and retention.
- Improving logging, alerts, inventory, and ownership.
- Fixing IaC/templates so old configs do not reappear.
- Updating vendor access and software supply chain controls.

Avoid vague actions like "harden security" or "improve monitoring." Write explicit changes, assets, owners, and test methods.

## 23. Updating inventory, data flows, and threat models

After review, architecture documentation must reflect the verified state.

Update:

- Asset inventory and ownership.
- External exposures and service endpoints.
- Identity inventory, roles, and trust relationships.
- Data flows, storage, replication, and exports.
- Trust boundaries and network segmentation.
- API catalog and version lifecycle.
- Cloud accounts, resources, and dependencies.
- Vendor integrations and access paths.
- Software components, SBOMs, and build provenance.
- Threat models, attack trees, and abuse cases.
- Detection coverage and telemetry sources.
- Exceptions, accepted risks, and review dates.

Each update should carry date, evidence source, and owner. Preserve history so pre-incident diagrams can be compared against post-remediation state. Never edit diagrams to an idealized state before deployment or verification.

## 24. Improving detection and monitoring

A worthwhile review converts lessons learned into earlier detection capability.

Improvements may include:

- Alerts when public exposure changes outside change windows.
- Detecting new DNS records, certificate SANs, or subdomains.
- Tracking role, group, policy, and service account modifications.
- Alerts when workloads call endpoints or resources outside baseline.
- Logging API actions, actors, tenants, and resource IDs.
- Monitoring secret issuance, rotation, and revocation.
- Checking image digests, packages, and deployment drift.
- Detecting new public storage, snapshots, and artifacts.
- Adding telemetry for queues, workers, and service-to-service traffic.
- Improving correlation across identity, network, and data access.
- Defining owner, severity, and response runbook for each alert.

Every new detection requires data sources, logic, test cases, owner, expected response, and limitations. Untested rules can introduce new false positives or false negatives.

## 25. Verifying remediation and testing non-recurrence

Once an action is reported complete, verify on live assets. Deployment evidence does not automatically prove risk reduction.

Retests can include:

1. Checking in-scope assets and instances.
2. Verifying configurations, packages, identities, or endpoints changed.
3. Confirming the original attack path no longer works.
4. Checking similar paths and alternative routes.
5. Confirming old credentials are revoked.
6. Verifying templates, images, and pipelines do not recreate old configs.
7. Testing that logs and new detection rules fire properly.
8. Running appropriate negative and regression tests.
9. Recording evidence, limitations, and reviewer.
10. Updating findings and residual risk.

If an action only reduces exposure without eliminating the root cause, explicitly record residual risk and deadlines. Do not mark an action fixed without sufficient evidence.

## 26. Managing residual risks and exceptions

Some legacy systems or vendor dependencies cannot change immediately. Risk acceptance must be time-bound and conditional.

An exception record should include:

- Remaining risk and attack path.
- Affected assets and data.
- Reason remediation cannot yet occur.
- Applied compensating controls.
- Evidence verifying control effectiveness.
- Risk owner and approver.
- Start date, expiry, and review schedule.
- Conditions invalidating the exception.
- Migration or root cause elimination plan.
- Triggers to reopen if threats or exposure change.

Never use risk acceptance to replace long-term remediation without explicit decisions and deadlines. Re-evaluate immediately when new exploitation evidence or exposure changes arise.

## 27. Facilitating reviews and avoiding blame

Effective reviews require participation from incident response, security engineering, platform, application owners, cloud/network, identity, data owners, and vendor management as relevant.

Facilitation practices:

- Designate a facilitator and owners per workstream.
- Use a shared, access-controlled timeline and evidence base.
- Separate facts, hypotheses, and unknowns.
- Record disagreements and supplemental evidence needed.
- Avoid placing unnecessary sensitive data in meeting notes.
- Identify action owners holding authority to implement changes.
- Escalate when actions span multiple teams or vendors.
- Track blockers and time-bound decisions.
- Acknowledge controls that performed well so they are maintained.
- Focus on improving systems, permissions, tooling, and processes.

Never use reviews to assign personal blame for a missed alert or an under-documented change without understanding context, responsibilities, and control design. The aim is building conditions where similar errors are harder to make and easier to catch.

## 28. Post-incident review tracking metrics

Measurements should focus on tangible changes to the attack surface and control effectiveness, not merely closed action counts.

| Metric | Meaning |
|---|---|
| Review coverage | Percentage of in-scope assets and trust boundaries reviewed. |
| Unknown asset count | Number of newly discovered or unowned assets uncovered. |
| Exposure reduction | Number of public endpoints, ports, or permissions eliminated/restricted. |
| Privilege reduction | Reduction in broad privileges or shared credentials. |
| Attack path closure | Percentage of attack paths with evidence confirming blockage. |
| Remediation aging | Open duration of actions by priority. |
| Retest pass rate | Percentage of remediations passing retest criteria. |
| Recurrence rate | Rate at which root causes or vulnerable configs reappear. |
| Detection coverage | Percentage of critical assets/flows with appropriate telemetry and alerts. |
| Evidence completeness | Percentage of findings with complete evidence, owner, and decisions. |
| Exception aging | Active exception duration and overdue reviews. |
| Time to detect | Time from relevant behavior to valid detection. |

Report by asset class, owner, root cause, and control type. Never treat an action marked done as proof of risk reduction without retesting.

## 29. Practical scenario: API abused to access another tenant's data

A SaaS platform discovers a user in tenant A read documents belonging to tenant B by altering the document ID. Incident response confirms requests passed through the API Gateway, and the Document Service queried storage using a service identity permitted to read the entire bucket. Storage audit logs did not retain the original actor. The Export Worker also used the same service identity.

### 29.1. Reconstructing the attack path

- Entry point is an Internet-reachable API endpoint.
- Authentication verifies the user, yet Document Service fails to check per-document ownership.
- Service identity holds read access across the entire bucket.
- Export Worker pulls document IDs from a queue using the same broad permissions.
- Storage logs record only the service identity, without full linkage to the initiating user.
- Older API versions still use the same data access library.

### 29.2. Reviewing related surfaces

Locate all endpoints reading documents, attachments, previews, history, and exports. Inspect all tenants, API versions, workers, regions, caches, and storage buckets. Identify which service accounts hold similar permissions, which tokens can access the bucket, and whether direct storage call paths exist.

### 29.3. Remediation and verification

- Add object-level authorization inside Document Service.
- Restrict storage access by service and prefix/tenant where architecture allows.
- Separate identities for Document Service and Export Worker.
- Attach actor, tenant, and correlation context to jobs; re-verify at consumers.
- Secure older API versions and remove unsupported routes.
- Check caches, signed URLs, and already-issued export files.
- Update auditing to link the originating actor with workload actions.
- Retest positive and cross-tenant negative cases across all routes and workers.
- Scan other services using the same identity or library.

Closure is considered only when cross-tenant access paths are blocked across the entire scope and evidence proves workloads run the new policies.

## 30. Practical scenario: vendor credential abused

A vendor support account is used outside maintenance windows. The account has remote access rights to a network segment housing administrative systems. Incident response disabled the account and terminated the session.

The review must determine:

- Whether the account was assigned to an individual or shared.
- Whether MFA, session expiry, and approval were enforced.
- Which hosts and ports the vendor could reach.
- Whether credentials or certificates were used on other systems.
- Whether other sessions, API tokens, or keys remain valid.
- Whether logs capture actor, device, source IP, and actions.
- Whether the account could be automatically re-provisioned via identity sync.
- Whether other vendors share the same configuration and permissions.

Actions may include switching to named identities, JIT access, MFA, ticket-based approval, host/port restrictions, appropriate session recording, automatic expiry, and periodic vendor access reviews. Retesting must verify the old account no longer has access, re-provisioning paths are controlled, and similar vendor accounts have been reviewed.

## 31. Post-incident attack surface review checklist

### Preparation

- [ ] Containment and evidence preservation requirements coordinated.
- [ ] Incident scope, time window, and owner defined.
- [ ] Evidence register contains source, time, integrity, and limitations.
- [ ] Facts, hypotheses, and unknowns distinguished.
- [ ] Participants and facilitator designated.

### Attack surface analysis

- [ ] Timeline built from multiple sources with normalized timestamps.
- [ ] Impacted and related assets inventoried.
- [ ] Entry points, routes, ports, and endpoints identified.
- [ ] Identities, credentials, roles, and trust relationships reviewed.
- [ ] Privilege escalation and lateral movement analyzed.
- [ ] Data flows, storage, replication, and trust boundaries inspected.
- [ ] Cloud, network, application, endpoint, and vendor surfaces reviewed.
- [ ] Persistence and return paths checked.
- [ ] Similar assets and reused configurations searched.

### Improvement and verification

- [ ] Root causes and contributing factors backed by evidence.
- [ ] Effective controls and control gaps documented.
- [ ] Remediation has owner, priority, deadline, and pass/fail criteria.
- [ ] Inventory, data flows, threat model, and detections updated.
- [ ] Related credentials, policies, templates, and images handled.
- [ ] Retesting covers original and similar attack paths.
- [ ] Residual risks and exceptions have owners, expiry, and reviews.
- [ ] Closure evidence preserved and auditable.
- [ ] Recurrence monitoring and action tracking established.

## 32. Completion criteria

A post-incident attack surface review meets quality standards when it demonstrates:

- Review scope and evidence limitations are clearly documented.
- Timeline cites sources and confidence levels for each key event.
- Related assets, entry points, identities, data flows, and trust boundaries are inventoried.
- Attack paths are built from evidence, separating facts from hypotheses.
- Root causes and contributing factors explain why the incident occurred or persisted.
- Similar assets and attack paths have been assessed.
- Effective controls, control gaps, and detection gaps are documented.
- Remediation has owners, priorities, deadlines, and verification criteria.
- Inventory, architecture, threat models, and monitoring are updated to reflect reality.
- Related credentials and persistence paths are handled and verified.
- Retesting proves in-scope attack paths are closed or risk-reduced under authorized decisions.
- Residual risks and exceptions have deadlines, owners, and review schedules.
- Action tracking and recurrence monitoring exist after review completion.

If evidence is insufficient to establish an attack path or conclude a root cause, clearly record unknowns and supplemental collection actions. Never turn hypotheses into conclusions just to finish a report.

## Key terms to remember

- **Post-incident review:** post-incident examination to determine causes and improve systems.
- **Attack surface:** set of assets, entry points, and interaction paths that can be exploited.
- **Attack path:** sequence of conditions and actions leading from an access point to a target asset or impact.
- **Initial access:** point or method an attacker uses to gain initial access.
- **Lateral movement:** moving from one system or identity to another.
- **Privilege escalation:** gaining privileges beyond those originally granted.
- **Persistence:** mechanism enabling an attacker to maintain or regain access.
- **Trust boundary:** boundary where identity, data, or permissions must be verified.
- **Data flow:** path data takes across system components and boundaries.
- **Contributing factor:** condition contributing to an incident occurring or escalating impact.
- **Root cause:** underlying cause requiring remediation to reduce recurrence likelihood.
- **Evidence register:** catalog of evidence with source, time, integrity, and limitations.
- **Containment:** action limiting incident scope or impact.
- **Eradication:** removing root causes, persistence, or malicious components.
- **Residual risk:** risk remaining after treatment measures.
- **Recurrence:** reappearance of an incident or vulnerable condition.

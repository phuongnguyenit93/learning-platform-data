# Attack path impact

## Lesson Objectives

After this lesson, you will be able to assess impact when an attack path is successfully exploited; identify affected assets and business capabilities; analyze confidentiality, integrity, availability, safety, privacy, and legal obligations; estimate blast radius across tenants, customers, regions, and dependencies; distinguish impact from likelihood and exploitability; build conditional, evidence-backed scenarios; and prioritize remediation based on actual risk. You will also know how to document direct, indirect, and cascading impacts; validate assumptions about privileges, data, and recoverability; and verify that remediation reduced the attack path's impact.

## 1. What is attack path impact?

**Attack path impact** is the consequence that can occur when an actor successfully exploits a chain of steps from a starting point across components/trust boundaries to an asset or business capability. Impact assessment answers: if this path succeeds, what can be read, modified, disrupted, taken over, or propagated to other systems?

An attack path typically includes:

- Starting position and entry point.
- Exploitation steps or trust assumptions.
- Intermediate components and identities/permissions.
- Target asset or executable actions.
- Conditions required to achieve impact.
- Controls that can prevent, limit, or detect.

Impact is not just the value of the final node. A compromised service may allow reading secrets, spoofing identities, altering data, publishing artifacts, or calling downstream services. Impact can materialize across multiple assets and continue propagating through dependencies.

For example, an exploited file-import endpoint can lead to worker code execution. The worker has permission to read object storage and send events to the billing service. Impact could include file disclosure, event spoofing, invoice state manipulation, and multi-tenant customer effects. An assessment stating only "remote code execution on worker" fails to reflect the full consequences.

## 2. Why assess impact per attack path?

A single vulnerability or entry point does not show full impact without knowing which assets an attacker can reach and with what permissions.

Assessing by attack path helps:

- Connect technical flaws to affected data and business operations.
- Identify intermediate component privileges and pivot capabilities.
- Determine how many tenants, customers, regions, or services could be affected.
- Distinguish an isolated flaw from a path leading to a shared control plane.
- Prioritize remediation based on real consequences instead of merely counting CVEs.
- Identify controls that reduce impact even when entry points cannot yet be eliminated.
- Plan incident response, containment, and recovery.
- Explain risk to owners and exception approvers.

A high-exploitability flaw affecting only test data may carry lower impact than a harder-to-exploit path leading to signing keys, an identity provider, or a production control plane. Conversely, an asset labeled "critical" does not prove every path to it carries maximum impact; verify actual permissions and actionable operations.

## 3. Distinguishing impact, likelihood, exploitability, and risk

These factors are related but not synonymous:

- **Impact:** consequence if the attack path succeeds.
- **Likelihood:** probability or plausibility of the scenario occurring within a defined timeframe or condition set.
- **Exploitability:** ease of executing the exploitation steps, considering required skill, privileges, conditions, and reliability.
- **Exposure:** degree to which an entry point is reachable from the Internet, partners, internal networks, or privileged channels.
- **Risk:** combined evaluation of likelihood and consequence according to organizational methodology.

Do not collapse all factors into a single score without preserving explanations. A risk score can aid task ordering, yet reviewers need impact, likelihood, and confidence separately.

A general conceptual expression:

\[
Risk \approx Likelihood \times Impact
\]

This is a conceptual model, not a mandatory quantitative formula. Organizations may use qualitative matrices, scoring rubrics, or quantitative methods; publish scoring criteria, weights, and limitations.

## 4. Identifying affected assets and business capabilities

Before scoring impact, list assets reachable by the path and the business functions depending on them.

Asset groups to consider:

- **Data:** PII, customer records, payment data, contracts, source code, audit logs, backups.
- **Identity:** user accounts, service accounts, workload identities, signing keys, sessions, and federation trusts.
- **Application:** APIs, web services, workers, admin consoles, serverless functions.
- **Infrastructure:** VMs, containers, clusters, networks, DNS, load balancers, and control planes.
- **Storage:** databases, object buckets, caches, file shares, search indexes, and data warehouses.
- **Supply chain:** source repositories, CI runners, artifacts, package registries, and signing services.
- **Business capability:** payments, order processing, identity lifecycle, tenant provisioning, production releases.
- **Recovery capability:** backups, restore credentials, key management, DR environments, and incident tooling.

An asset record for impact assessment should capture:

| Field | Questions to answer |
|---|---|
| Asset identity | Which exact asset or capability is impacted? |
| Owner | Who is business/technically accountable? |
| Classification | What sensitivity level applies to the data? |
| Criticality | How does loss of C/I/A affect the service? |
| Tenant/customer scope | How many tenants or customers are involved? |
| Dependencies | Which services depend on the asset? |
| Privileges | Can the attacker read, write, delete, sign, grant privileges, or deploy? |
| Recovery | Are backups, restores, and alternate paths available? |
| Evidence | Which sources prove permissions and dependencies? |

Do not assess impact based solely on asset names or CMDB criticality. Verify actual data, access permissions, dependencies, and business owners.

## 5. Impact dimensions: CIA and beyond

### 5.1. Confidentiality

Confidentiality impact occurs when data or information is disclosed to an unauthorized actor.

Evaluate:

- Data type: public, internal, confidential, restricted, or regulated.
- Record, user, and tenant counts, plus duration of access.
- Can data be bulk-exported or only viewed one record at a time?
- Can secrets/keys enable reaching other assets?
- Do logs, metadata, aggregates, or backups disclose sensitive information?
- Is data encrypted, and are decryption keys reachable along the same path?

An endpoint returning only metadata can expose tenant existence or relationships; a secret might not hold customer data directly yet unlock database access or service impersonation.

### 5.2. Integrity

Integrity impact occurs when an attacker can alter data, configurations, policies, artifacts, or business decisions.

Evaluate:

- Which records can be created, updated, deleted, or approved?
- Can owner, tenant, role, permission, or billing state be altered?
- Can artifacts, packages, images, deployment manifests, or signing metadata be tampered with?
- Can audits, logs, metrics, or evidence be falsified?
- Can payment, refund, order, or entitlement outcomes be altered?
- Are transactions, versioning, approvals, and reconciliation enforced?

Integrity impact can exist even if the attacker cannot read data. For instance, modifying routing or DNS can divert traffic to spoofed endpoints; altering IAM policies can establish persistent access.

### 5.3. Availability

Availability impact is the ability to disrupt or degrade services, data, or recovery workflows.

Evaluate:

- Which services or business processes can be halted?
- How many users/tenants/regions are affected?
- Can DoS, queue backlogs, cache stampedes, or resource exhaustion be triggered?
- Can data be deleted, accounts locked, backups destroyed, or the control plane broken?
- Can RTO/RPO and failover plans still be met?
- Does recovery require manual intervention, vendors, or specific keys?

Do not measure availability solely by downtime duration. Queue delays, stale data, degraded features, or inability to ship patches can also cause substantial impact.

### 5.4. Safety and physical impact

For systems controlling devices, OT, IoT, healthcare, or physical operations, assess potential harm to people, equipment, and the environment. Perform assessments only within applicable domains; do not infer safety impact if a system controls no physical functions.

## 6. Privacy, legal, and contractual obligations

An attack path can expose or alter personal data, financial data, or contractually protected information.

Evaluate:

- Data subjects and involved data categories.
- Locations where data is stored, transmitted, and processed.
- Notification obligations, deadlines, and recipients.
- Contracts with customers, processors, vendors, and partners.
- Retention, deletion, residency, and audit requirements.
- Ability to prove the scope of affected data.
- Costs of investigation, notification, support, and remediation.

Do not draw legal conclusions solely from technical diagrams. Document facts regarding data types, volumes, timeframes, and scope; hand off to legal/privacy owners to assess applicable obligations.

## 7. Business impact and operational processes

Technical assets must be tied to business capabilities. A database might support payments, identity, order management, or internal operations; impact depends on that role.

Questions:

- Which processes stop or produce wrong outcomes if the asset is affected?
- Can customers continue using core functions?
- Are manual fallback procedures available, and for how long can they sustain operations?
- How does an incident affect revenue, fulfillment, customer support, or partner settlement?
- Could deadlines, SLAs, or contractual commitments be breached?
- Is the ability to release, roll back, or recover affected?

Distinguish technical impact from business impact. For example, a worker might be down for only a few minutes, yet if it drains the sole transaction queue, the resulting backlog could last hours and disrupt settlement.

## 8. Direct, indirect, and cascading impacts

- **Direct impact:** immediate result at the exploited asset, such as reading a customer table or deleting objects.
- **Indirect impact:** consequences via dependencies, such as a service losing processing capability because a credential was revoked.
- **Cascading impact:** incident spreading across services/regions/tenants due to shared dependencies or retry behaviors.
- **Second-order impact:** consequences triggered by response actions, such as mistakenly rotating a key causing outages or restoring backups holding stale data.

Example of a compromised shared identity provider:

1. Attacker accesses signing keys or federation configurations.
2. Forged tokens are accepted by multiple resource servers.
3. Multiple services trust false identities.
4. Customer data and admin functions are affected.
5. Incident response must revoke sessions, rotate keys, and verify logs across many systems.
6. Revocation can interrupt logins while trust is rebuilt.

When modeling cascades, do not assume every dependency is compromised. Document each propagation condition, control, and potential stopping point.

## 9. Blast radius

**Blast radius** is the maximum scope that can be affected if a node or attack path is successfully exploited under established conditions.

Assess across multiple dimensions:

- Number of users, tenants, and customers.
- Number of services, workloads, and environments.
- Number of accounts, subscriptions, projects, and regions.
- Number of records, files, secrets, or artifacts.
- Number of credentials/roles abusable.
- Number of downstream systems and partners.
- Duration an attacker can maintain access.
- Potential to spread to backups, DR, or control planes.

Blast radius does not automatically equal every connected system. Calculate it based on actual permissions, segmentation, tenant scopes, and data policies.

### 9.1. Shared services and risk concentration

Identity providers, DNS, KMS, secret managers, package registries, CI/CD platforms, and central logging commonly serve many workloads. An incident at a shared service can affect many attack paths. Record dependency fan-out, privileges the service can grant, and fallback options.

### 9.2. Cross-tenant impact

If a service has permission to read multi-tenant data, determine whether an attacker can pick arbitrary tenants or only the tenant bound in context. Inspect shared databases, caches, queues, search indexes, and exports. Never assume a flaw in one tenant affects only that tenant if service identities or query scopes are overly broad.

## 10. Impact by identity and privilege

Intermediate component privileges frequently determine greater impact than the initial actor's privileges.

Record:

- Principals and credentials at each hop.
- Specific permissions and resource scopes.
- Permissions to assume roles, impersonate, or delegate.
- Ability to read secrets, signing keys, or other tokens.
- Ability to create identities, grant roles, or alter trust policies.
- Ability to deploy code, images, or configurations.
- Permissions to access backups, audits, or recovery systems.
- Whether permissions are scoped by tenant, environment, or time.

A workload needing read access to one bucket can cause major impact if that bucket holds backups for all customers. A service account with `*` permissions on a cloud project can open paths to many assets even if the initial entry point is merely a business API.

## 11. Data impact and data scope

When an attack path reaches a data store, determine exact access capabilities:

- Read one object, one row, one tenant, or the entire dataset?
- Write which fields, alter which states, or delete what?
- Can data be bulk-exported/streamed?
- Can indexes, replicas, caches, or backups be accessed?
- Can audit trails be altered or evidence deleted?
- Is data tokenized, masked, or encrypted?
- Are decryption keys reachable along the same path?

Record-count estimates should rest on query scope, permissions, and data inventories. If exact numbers are unknown, state an estimated range, assumptions, and confidence; never fabricate false precision.

## 12. Integrity impact on the software supply chain

Attack paths via repositories, runners, registries, or deployments can impact numerous consumers.

Evaluate:

- Can source code or workflows be modified?
- Can build runner tokens/secrets be extracted?
- Can forged packages/images be published or digests swapped?
- Can provenance/signatures be forged?
- Can reviews, approvals, or deployment gates be bypassed?
- How many services/tenants consume the artifact?
- Can persistence survive across new releases or caches?

A compromised package can impact downstream consumers far beyond the original repository. Link artifact lineage, provenance, and deployment inventories to estimate blast radius.

## 13. Availability impact and recovery capability

Availability assessment must include recovery mechanics, not just how services fail.

Record:

- Service criticality and dependency chains.
- RTO/RPO per business owners.
- Backup frequency, integrity, and isolation.
- Most recent restore test.
- Dependencies on KMS, identity providers, DNS, or vendors.
- Capacity and failover regions.
- Queue retention, retries, and DLQs.
- Ability to roll back or redeploy trusted artifacts.
- Access controls on recovery accounts and break-glass processes.

Backups have no recovery value if an attacker can also delete backups or compromise restore credentials. An attack path to the backup control plane can sharply amplify availability impact.

## 14. Time, persistence, and detection window

Impact can grow the longer an attacker retains access.

Evaluate:

- How long do credentials/tokens remain valid?
- Can persistence be established via accounts, keys, webhooks, or scheduled tasks?
- Can logs/audits be altered or disabled?
- How quickly do alerts detect activity?
- Can data be exfiltrated in small batches to evade thresholds?
- Does revocation propagate to every region/service?
- Is there a mechanism to verify the attacker has been completely evicted?

Distinguish maximum configured access duration from observed actual access duration. Without evidence of persistence, do not assert the attacker maintained long-term access; describe the capability and conditions.

## 15. Scenario analysis

A strong scenario states concrete conditions, actions, and consequences.

Descriptive framework:

1. Starting actor/position.
2. Entry point and exposure.
3. Vulnerability/misconfiguration/trust assumption.
4. Intermediate components and identities.
5. Reachable permissions and assets.
6. Actions the attacker can execute.
7. Direct impact.
8. Indirect/cascading impact.
9. Existing controls and stopping points.
10. Evidence, confidence, and missing assumptions.

Short example:

```text
Starting point: unauthenticated Internet client
Entry point: document preview API
Weakness: archive parser accepts crafted input
Intermediate asset: preview worker
Identity: worker role can read tenant document bucket
Target: stored documents and preview output
Direct impact: unauthorized document access
Possible cascade: worker token reaches shared metadata service
Impact boundary: depends on bucket scope and metadata restrictions
Evidence needed: parser version, worker IAM, bucket policy, runtime logs
```

Scenarios must explicitly say "could" when assumptions remain. Use "occurred" only when confirmed by incident evidence or authorized testing.

## 16. Attack path impact matrix

Each dimension can be assessed on a qualitative scale, such as Low/Moderate/High/Critical. Define criteria for each level so teams score consistently.

| Dimension | Low | Moderate | High | Critical |
|---|---|---|---|---|
| Confidentiality | Public/low-sensitivity content | Limited internal data | Significant customer/sensitive data | Large volumes of restricted data or platform secrets |
| Integrity | Trivial changes, easily restored | Controlled modification of a small record set | Critical transactions/permissions/configs | Trust roots, signing keys, IAM/control planes, or core ledgers |
| Availability | Brief disruption of secondary features | One service/user group affected | Business-critical service or multiple tenants | Core platform/multi-region or recovery broken |
| Privacy/legal | No significant personal data | Limited scope, low obligations | Many data subjects or notification obligations | Large scale, special data categories, or severe obligations |
| Blast radius | One isolated component | One service/tenant | Multiple services/tenants | Shared control plane or multiple accounts/regions |
| Recovery | Rapid automated recovery | Requires planned manual steps | Prolonged recovery or vendor dependency | No reliable restore or trust root lost |

This table is an example for building a rubric. Organizations must tailor it to their industry, data, obligations, and risk tolerance. Never apply the Critical label without matching criteria and evidence.

## 17. Aggregating impact without hiding details

An overall impact level can be summarized after scoring individual dimensions. Common approaches:

- Take the highest level when one dimension entails unacceptable consequences.
- Apply weights based on business criticality and regulatory obligations.
- Use scenario-based scoring to evaluate conditions occurring together.
- Use quantitative estimates when reliable data exists on downtime, record counts, or financial exposure.

Do not take a simple average if it masks a severe dimension. For instance, low availability impact does not offset critical confidentiality impact in a major data breach.

Record both the aggregate level and every individual dimension. If a reviewer overrides an impact level, record the rationale, evidence, and owner approval.

## 18. Quantitative estimates and limits

When data is sufficiently reliable, estimate:

- Number of affected tenants/customers.
- Number of accessible records/files.
- Number of disrupted services/regions.
- Downtime or backlog duration.
- Recovery, support, and operational costs.
- Financial transaction value subject to tampering.
- Time required to rotate credentials and rebuild trust.

Document sources, timeframes, assumptions, and uncertainty bounds. For example, "up to 12 tenants based on observed IAM scope" is far more meaningful than an unsourced figure. Never multiply an assumed financial figure across all customers without proving a path to that data or those transactions.

## 19. Path likelihood and exploitability

Impact must be considered alongside the likelihood that the path is exploited.

Likelihood/exploitability factors:

- Is the entry point public or does it require an account/partner identity?
- Which prior permissions or interactions does the attacker need?
- Does the vulnerability have a public exploit or active exploitation?
- Are technical conditions stable and repeatable?
- Must multiple independent controls be bypassed?
- Does it depend on race conditions, timing, or rare configurations?
- Do detection, rate limits, or approvals reduce success probability?
- At what cost can an attacker acquire the credential/starting position?

Never confuse "Critical impact" with "Critical risk." A high-impact, low-likelihood path still requires management; a high-likelihood, moderate-impact path may also warrant early prioritization.

## 20. Confidence and evidence

Every impact conclusion requires a confidence level and evidence.

Evidence sources:

- IAM policies, role trusts, and effective permissions.
- Database query scopes, RLS, bucket policies, and cache keys.
- Network routes, firewalls, security groups, and flow logs.
- API routes, middleware, code paths, and test reports.
- Queue producer/consumer configurations.
- Data classifications, owner records, and dependency inventories.
- Backup/restore tests, RTO/RPO, and business impact analyses.
- Incident records or verified threat intelligence.

Confidence classifications:

- **Confirmed:** permissions, data paths, or impacts proven within scope.
- **Strongly supported:** supported by multiple independent sources with some conditions untested.
- **Hypothesis:** plausible scenario needing verification of permissions or dependencies.
- **Disproved:** evidence shows a key condition does not exist in the current scope.

Confidence does not replace severity. High impact with low confidence should prompt rapid verification; never automatically downgrade to Low solely because an exploit test has not been run.

## 21. Controls that reduce impact

Entry points cannot always be closed immediately. Impact can be reduced by narrowing permissions and asset scopes reachable by the path.

### 21.1. Least privilege

- Scope service identities to exact resources and actions.
- Separate read, write, delete, export, admin, and deploy permissions.
- Use short-lived credentials with narrow audiences and scopes.
- Reduce wildcard permissions and cross-account trusts.
- Separate runtime identities from build/deploy identities.

### 21.2. Segmentation and isolation

- Separate management plane, data plane, and build plane.
- Restrict east-west traffic according to dependencies.
- Isolate tenant data/caches/storage via policies.
- Restrict egress and metadata/control-plane access.
- Bound blast radius by account, namespace, and region.

### 21.3. Data minimization

- Supply only data fields needed by the service.
- Mask/tokenize data where appropriate.
- Limit bulk exports and query volumes.
- Separate secrets from application data.
- Shorten retention and delete unneeded data.

### 21.4. Resilience and recovery

- Immutable backups or separated delete permissions.
- Restore tests and dedicated recovery accounts.
- Rate limits, circuit breakers, and queue quotas.
- Redundant services and controlled failover.
- Runbooks to revoke credentials, isolate workloads, and rebuild trust.

### 21.5. Detection and response

- Audit data access and privilege changes.
- Alert on bulk exports, anomalous tenant access, and role escalation.
- Monitor key/credential usage and deployment provenance.
- Store logs in systems with separated modification rights.
- Drill containment and recovery for shared assets.

Impact-reducing controls must be tested on the real path. For example, restricting a worker's permissions only helps if the worker cannot obtain another credential or call a broader-privileged service on its behalf.

## 22. Attack paths and control failure

When assessing impact, consider controls that can be bypassed or share a common root of trust.

Examples:

- WAF and gateway rely on the same altered route config.
- Multiple services share a single signing key.
- Backups and production share an admin identity.
- Logging and application share a credential able to delete audits.
- Tenant filter exists at the API, yet cache/data export lacks tenant scope.
- Approval pipeline is bypassed by a service account authorized to deploy directly.

If multiple controls depend on the same identity or control plane, do not count them as independent defensive layers. Record shared dependencies and analyze failure scenarios.

## 23. Example: attack path from file import to customer data

A SaaS app accepts file imports via a public API. The API saves files to object storage and emits events to a worker. The worker parses files, reads mappings from a database, and writes results to a tenant data store. The worker identity can read a shared bucket and access a secret to call the database.

Impact scenario:

1. Attacker submits a crafted archive through the upload entry point.
2. Parser can be exploited if validation/decompression is unsafe.
3. Worker execution context is compromised.
4. Attacker exercises worker permissions to read files in the bucket or call downstream services.
5. If the worker role is not tenant-scoped, multiple tenants' data could be affected.
6. If the secret grants broad database privileges, the attacker could read or alter many records.

Impact analysis:

- **Confidentiality:** imported files and customer records could be read.
- **Integrity:** imported data or record states could be modified.
- **Availability:** workers/queues could be overloaded or backlogged.
- **Privacy/legal:** could involve personal data across multiple tenants.
- **Blast radius:** depends on bucket policies, worker roles, tenant filters, and database credentials.
- **Recovery:** requires revoking worker credentials, isolating queues, verifying data integrity, and safely reprocessing jobs.

Assumptions to verify: does the parser have an actual vulnerability; under which permissions does the worker run; what is the secret's scope; does the database enforce tenant isolation; can audits prove which records were read/modified? Never conclude the entire customer database was breached without evidence.

Remediation may include sandboxing the parser, limiting file sizes/decompression, scoping workers by tenant or job, narrowing bucket/database permissions, short-lived identities, verifying event provenance, and alerting on anomalous access.

## 24. Example: CI/CD path to production signing key

A workflow runs for pull requests and uses runners able to access an artifact signing secret. If an untrusted contribution can run code in a job holding that secret, an attacker could steal the signing key or produce forged artifacts. Artifacts trusted by the deployment pipeline could propagate to many production services.

Impact to evaluate:

- Does the signing key sign all artifacts or only one project?
- How many consumers could receive published artifacts?
- Does deployment check provenance, digests, and signer identity?
- Can the key be revoked and artifacts signed by it identified?
- How quickly can rebuild/re-sign and redeploy occur?
- Do audits link commits, build runs, artifacts, and deployments?

Consequences can include widespread integrity compromise, persistence across releases, and high trust-recovery costs. If the key is scoped only to test artifacts and independent deploy gates verify provenance, blast radius may be lower. Prove actual scope.

## 25. Example: attack path through a shared identity provider

An identity provider issues tokens for multiple APIs. If an attacker can alter application registrations or signing configurations, multiple resource servers may trust invalid tokens.

Potential impacts include:

- Spoofing user or workload principals.
- Accessing multi-tenant data per identity permissions.
- Altering role/claim mappings.
- Bypassing audit attribution if subjects are spoofed.
- Login disruption when revoking keys or disabling federation.
- Difficulty restoring trust if many services cache JWKS/token state.

Controls to examine include admin MFA, privileged role separation, approvals for signing key/config changes, key rotation, issuer/audience validation, token lifetimes, independent auditing, and recovery procedures. Assess IdP admin privileges separately from token consumption permissions at resource servers.

## 26. Prioritizing attack paths by impact

A prioritization table can include:

| Path | Primary impact | Likelihood/exploitability | Confidence | Suggested priority |
|---|---|---|---|---|
| Public API → worker → shared secret → customer DB | High confidentiality, cross-tenant | Depends on parser and worker role | Needs DB permission verification | High if broad rights confirmed |
| PR workflow → runner → signing key → production artifact | Integrity and supply chain | Depends on trigger/secret exposure | Based on workflow/IAM evidence | High if untrusted code sees key |
| Internal admin route → tenant export | Privacy and data exposure | Requires privileged identity | Verifiable via policy | High depending on data/export scope |
| Public static page → isolated content bucket | Low impact if truly isolated | Easily reachable but minimal rights | Needs bucket policy verification | Low to moderate |

This table illustrates reasoning, not an assessment of a specific system. Final prioritization must follow organizational rubrics and owner reviews.

## 27. Recording impact findings

A finding should record:

- Path ID and starting position.
- Entry point, exposure, and vulnerability/trust assumption.
- Components, identities, and permissions at each hop.
- Target asset, business capability, and owner.
- CIA/privacy/safety/business impacts.
- Direct, indirect, and cascading impacts.
- Tenant/customer/region blast radius.
- Recovery dependencies, RTO/RPO, and persistence window.
- Likelihood, exploitability, and confidence separately.
- Evidence, assumptions, and unverified conditions.
- Existing controls, control gaps, and remediation options.
- Priority, owner, due date, and retest result.

| Finding pattern | Impact to clarify | Key evidence |
|---|---|---|
| Public route → shared database | Data scope, tenant count, read/write | IAM/query policy, route auth, DB scope |
| Workload → cloud control plane | Permissions, accounts/regions, secret access | Workload identity, role trust, audits |
| CI runner → signing key | Artifact consumers, trust root, recovery | Workflow trigger, secret scope, signer policy |
| Queue → privileged worker | Business side effects, replay, cross-tenant | Producer auth, worker role, event schema |
| Backup control path | Restore capability, data loss, recovery | Backup IAM, immutability, restore tests |

Never write "entire system compromised" if evidence only proves one service or one tenant. Record the confirmed scope and the parts that remain hypotheses.

## 28. Controlled impact testing

Testing must define paths, assets, data classes, test identities, and allowed side effects. Prefer config review, synthetic data, and sandboxes; avoid causing real harm merely to prove a scenario is possible.

Reference workflow:

1. Confirm scope, owner, and starting position.
2. List potentially impacted assets and business capabilities.
3. Verify each component's permissions via policy/config review.
4. Use test tenants/resources to verify data scope and cross-tenant boundaries.
5. Use canary secrets or harmless markers to test secret access paths.
6. Test read/write/delete/export limits in test environments.
7. Measure queue backlogs, rate limits, or failover using approved load.
8. Test backup/restore in a recovery test environment.
9. Verify detection, audits, and containment signals.
10. Document evidence, timestamps, and test conditions.
11. Clean up artifacts, revoke test credentials, and restore environment state.
12. Update impact, confidence, and remediation based on results.

Never perform real data exfiltration, alter production ledgers, delete backups, or publish forged artifacts in production. Capabilities can be verified via configuration permissions, test fixtures, and canary controls.

## 29. Remediation and verifying impact reduction

After remediation, do not only verify that the vulnerability was patched. Re-evaluate the entire path and asset impact.

Retest questions:

- Does the entry point still exist with the same exposure?
- Can the attacker still achieve a similar starting position?
- Are trust boundaries enforced properly?
- Do intermediate components still retain broad privileges?
- Is the target asset still reachable via an alternative path?
- Are tenant/data scopes constrained?
- Are detection and containment functioning?
- Did blast radius shrink, or merely shift to another dependency?
- Can recovery execute independently of the compromised identity?

Good remediation can reduce impact even without eliminating the entire path—such as isolating workers by tenant, narrowing bucket permissions, and removing shared secrets. Record before/after impact levels, evidence, and residual risk.

## 30. Tracking changes that can increase impact

Impact can shift even when a vulnerability is unchanged, because assets, permissions, or dependencies change.

Monitor:

- New data introduced into assets or classification changes.
- Service identities granted extra permissions.
- Services transitioning from single-tenant to shared multi-tenant.
- New APIs/workers authorized to call existing assets.
- Shared secrets or signing keys adopted by more consumers.
- CI/CD pipelines gaining production deployment capabilities.
- Changes to backups, logging, or recovery controls.
- Added regions, accounts, partners, or third-party dependencies.
- Changes to RTO/RPO, SLAs, and business criticality.
- Degradation in detection coverage or response capabilities.

When a shared asset adds consumers, re-check the blast radius of all related attack paths. When privileges narrow or segmentation improves, impact may be updated, preserving history and evidence.

## 31. Metrics and governance

Useful metrics:

- Number of confirmed attack paths to critical assets.
- Percentage of paths with documented CIA/privacy/business impacts.
- Percentage of paths with blast radius and recovery assessments.
- Number of paths with shared identities or control-plane dependencies.
- Time from path discovery to impact review.
- Time to remediation and retest.
- Percentage of impact assessments with evidence/owner reviews.
- Number of overdue unverified impact assumptions.
- Number of high-impact exceptions and expiration dates.
- Reduction in tenant/service/account scope post-remediation.

Governance should define who approves impact ratings, who accepts risk, re-review schedules, and how to handle ownerless critical assets. For impacts involving privacy, safety, or legal obligations, involve domain specialists.

## 32. Common misconceptions

- **"Impact is the CVSS score."** CVSS is one input for scoring vulnerabilities; impact also depends on assets, privileges, tenants, and business processes.
- **"Critical impact means risk is definitely Critical."** Likelihood, exploitability, and confidence must be considered separately.
- **"Only the final asset determines total impact."** Intermediate components, shared dependencies, and cascades matter too.
- **"Cannot read data means no impact."** Attackers can modify, delete, sign, grant privileges, or disrupt services.
- **"One tenant affected means only one tenant."** Service identities or shared caches can broaden scope.
- **"Backups guarantee recoverability."** Backups can be deleted, altered, or depend on compromised credentials.
- **"No logs means no exfiltration."** Logging may be missing, disabled, or fail to record that activity.
- **"Shared services are just operational dependencies."** They can be trust roots and blast-radius concentration points.
- **"Fixing the first node removes all paths."** Alternative entry points or downstream routes may remain.
- **"An exact number is better than a range."** Unsourced estimates create false precision.
- **"Impact stays fixed as the system grows."** Adding tenants, permissions, or consumers expands blast radius.

## 33. Attack path impact review checklist

- [ ] Are starting position, entry point, and all path steps clear?
- [ ] Are target assets and related business capabilities identified?
- [ ] Are asset owners and data classifications verified?
- [ ] Are confidentiality, integrity, and availability evaluated separately?
- [ ] Are privacy, legal, contractual, or safety impacts relevant?
- [ ] Have direct, indirect, cascading, and second-order impacts been considered?
- [ ] Is blast radius clear across tenants, customers, services, accounts, and regions?
- [ ] Are privileges of intermediate identities/components verified?
- [ ] Are data scope, read/write/delete/export, and secret access backed by evidence?
- [ ] Have recovery dependencies, backup integrity, RTO/RPO, and restore capabilities been assessed?
- [ ] Are likelihood, exploitability, exposure, impact, and confidence kept distinct?
- [ ] Are assumptions and unverified conditions explicitly documented?
- [ ] Have shared dependencies and control failures been examined?
- [ ] Does remediation reduce impact or blast radius on the real path?
- [ ] Did retesting check alternative paths and control enforcement?
- [ ] Does the impact assessment have owner review, evidence, and update timestamps?
- [ ] Do metrics and change monitoring detect impact drift?

## Conclusion

Assessing attack path impact requires tracing from the starting position through each component, identity, and trust boundary to affected assets and business capabilities. Evaluate confidentiality, integrity, availability, privacy, safety, business continuity, and recovery separately, while accounting for direct and cascading impacts as well as blast radius across tenants, services, accounts, and regions. By separating impact from likelihood, exploitability, and confidence, tying conclusions to evidence, and re-evaluating after remediation, organizations can prioritize the right attack paths and demonstrate measurable risk reduction.

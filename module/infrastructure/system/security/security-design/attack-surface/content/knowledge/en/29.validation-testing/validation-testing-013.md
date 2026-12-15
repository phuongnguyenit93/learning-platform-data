# Penetration Test

## Learning Objectives

After this lesson, you will be able to:

- Explain the objectives, scope, and limitations of penetration testing in attack surface management.
- Distinguish penetration testing from vulnerability scanning, security assessments, and red team exercises.
- Establish scope, Rules of Engagement (ROE), stop criteria, and communication protocols prior to testing.
- Plan testing around assets, entry points, data flows, identities, and trust boundaries.
- Validate vulnerabilities using controlled methods that minimize impact on live systems and real data.
- Collect evidence, evaluate impact, write reports, and propose verifiable remediations.
- Perform cleanup, retest, and update inventories and attack paths after testing.

## 1. What is a penetration test?

A penetration test (commonly called a pentest) is an authorized security evaluation in which testers simulate adversary behavior within an agreed scope to determine whether weaknesses can be exploited and lead to real-world impact.

A pentest does not merely find vulnerable software versions. It examines the chain of conditions from an entry point to a target asset: reachability, authentication, authorization, configuration, trust boundaries, workload privileges, data flows, and detection controls. A finding is valuable when backed by sufficient evidence explaining exploitation preconditions, blast radius, and how to reduce risk.

In the SECURITY_SECURITY_DESIGN_ATTACK_SURFACE module, pentesting supports validating the attack surface of applications, APIs, cloud infrastructure, identities, networks, and supply chains. Results must connect to asset inventories, entry points, data flows, trust boundaries, and attack paths to prioritize hardening, scoped testing, and change monitoring.

A pentest is a bounded testing activity, not blanket permission to attack any system. Execute it only with explicit authorization, valid scope, Rules of Engagement, and safeguards for systems and data.

## 2. Distinguishing pentesting from other activities

| Activity | Primary Objective | Characteristics |
|---|---|---|
| Vulnerability scanning | Broadly detect signs of vulnerabilities and weak configurations. | Automated, runs frequently; can produce false positives with little exploitation context. |
| Security assessment | Evaluate design, configuration, processes, and compliance. | May include document reviews, interviews, configuration checks, and evidence reviews. |
| Penetration test | Validate exploitability and impact of weaknesses under control. | Includes active testing, multi-step chains, and in-scope exploitation evidence. |
| Red team exercise | Evaluate defensive readiness against a broader simulated objective. | Typically tests people, processes, detection/response, and multiple technical layers. |
| Bug bounty | Intake vulnerability reports from the community under program rules. | Scope, conditions, and rewards are governed by program policy. |

These activities complement each other without fully replacing one another. Scanners may flag thousands of outdated packages; pentesting validates whether key findings genuinely form an exploitable path in context. Red teaming tests org-wide detection and response, whereas pentesting typically focuses on a clear technical scope and objective.

## 3. Objectives and testing questions

Before starting, define the questions the pentest must answer. For example:

- Which endpoints can an Internet user reach and which actions can they execute?
- Can a regular user access data belonging to another tenant?
- Do APIs enforce authorization at the object, function, and field levels?
- Which secrets, databases, or control planes can a compromised workload reach?
- Are boundaries enforced between public, application, data, and management zones?
- Do CI/CD workflows or dependencies allow unauthorized artifact modification?
- Do logging, alerting, and response controls detect testing activity?

Objectives must be measurable and tied to assets. Avoid vague goals such as "check if the whole system is secure". Define scope, test types, success criteria, required evidence, and impact bounds.

## 4. Authorization, scope, and Rules of Engagement

This is mandatory before any active testing. Authorization and ROE documents must be agreed upon by system owners, operations teams, and testers.

### 4.1 Minimum scope details

- Project name, objectives, approvers, and points of contact.
- Authorized domains, IP ranges, applications, APIs, cloud accounts, subscriptions, projects, clusters, or environments.
- Whether third-party, SaaS, vendor, or partner assets are authorized for testing.
- Out-of-scope components, including shared systems and management infrastructure.
- Permitted test types: external, internal, authenticated, unauthenticated, API, web, cloud, mobile, or network.
- Timeframe, timezone, change windows, and rate limits.
- Provided test accounts, roles, tenants, and synthetic data.
- Evidence storage mechanisms, sensitive data handling, and deletion timelines.
- Communication rules, escalation, stop criteria, and incident response procedures.

### 4.2 Rules of Engagement

ROE describe how testing proceeds to avoid disruption or overstepping boundaries. They must specify:

1. Permitted activities and prohibited activities.
2. Aggressiveness, concurrency limits, request rates, and duration.
3. Whether testing authentication, authorization, uploads, SSRF, injection, or privilege boundaries is permitted.
4. Whether exploitation is permitted up to proving access or limited to validating safe indicators.
5. Prohibition on destructive tests, denial of service, data deletion, data encryption, persistence, or real data exfiltration without separate approval and safeguards.
6. Handling of test accounts, secrets, tokens, and test data.
7. Communication channels when critical findings or service-impact signs arise.
8. Pause conditions, rollback plans, and authorized decision-makers.

### 4.3 Identifying proper authorization authority

Having access to a system does not equate to permission to pentest it. Confirm authorization from the asset owner or an authorized representative. If targets run on cloud/SaaS or belong to a provider, check provider testing terms and policies; never assume a service agreement permits pentesting.

Never test third-party systems simply because they appear in DNS, certificates, network routes, or attack paths. Test only within authorized scope and coordinate with relevant owners.

## 5. Pre-testing preparation

Thorough preparation reduces false positives, minimizes impact, and improves evidence quality:

1. Review objectives, scope, ROE, and confirm on-call contacts.
2. Reconcile scope against asset inventories, service catalogs, DNS, networks, and cloud resources.
3. Identify production, staging, test environments, and shared dependencies.
4. Verify test accounts, roles, tenants, and test data carry the intended permissions.
5. Confirm maintenance windows, performance baselines, and metrics to monitor.
6. Prepare stop and rollback plans for bugs or unexpected impact.
7. Synchronize tool and system clocks for log correlation.
8. Set up evidence storage with access controls, encryption, and clear retention.
9. Verify tools, versions, configs, and scan targets; remove out-of-scope targets.
10. Send required notifications to SOC, NOC, service owners, or support teams per agreement.

Avoid using production data as test data when synthetic data can be created. If testing behavior on real data is unavoidable, define minimization, record caps, and approvers.

## 6. Pentest methodology and phases

A pentest typically follows these phases. Depending on the target, some phases may iterate or not apply.

### 6.1 In-scope reconnaissance

Gather information on authorized assets and entry points: domains, endpoints, apps, APIs, ports, services, certificates, public versions, and technologies. Distinguish public data, client-supplied data, and data gathered via active checks.

The goal is understanding the test surface, not expanding to unauthorized assets. If related domains or IPs appear outside scope, record them and ask approvers before interacting.

### 6.2 Mapping and enumeration

Map routes, APIs, methods, roles, tenants, features, network segments, service identities, and dependencies. For applications, trace login, session, upload/download, webhook, callback, and admin flows. For cloud, inspect in-scope resources, roles, policies, and network paths.

Enumeration must stay bounded. Never send excessive requests or perform unbounded resource discovery. Use approved endpoint lists, test accounts, and rate limits.

### 6.3 Vulnerability analysis

Evaluate versions, configurations, input handling, authentication, authorization, cryptography, sessions, dependencies, and trust boundaries. Combine scanner findings with manual inspection to confirm real preconditions. A lone version banner or error message is insufficient proof of exploitability.

### 6.4 Controlled exploitation verification

When permitted by ROE, use minimal checks to confirm vulnerabilities. Prefer non-destructive evidence, synthetic data, and test accounts. Proof must stop at the point needed to confirm impact without expanding privileges or reading extraneous data.

Examples of safe evidence:

- Confirming an endpoint returns a test object not owned by the current principal, without retrieving real customer records.
- Demonstrating a test role can invoke an admin action on a synthetic resource without modifying production configurations.
- Confirming a network boundary permits connections to a test service without scanning into out-of-scope subnets.
- Using a benign marker to prove input handling behavior without running destructive actions.

### 6.5 Impact and blast radius assessment

Determine attainable privileges, accessible data types, dependent assets, and pivot potential. Check follow-on relationships only if authorized. Never automatically equate foothold on one host with access to an entire network or cloud account.

### 6.6 Reporting and retesting

Compile findings, evidence, preconditions, impact, confidence levels, recommendations, and priorities. After responsible teams remediate, retest under the exact original conditions and related bypass paths.

~~~mermaid
flowchart TD
    A[Authorization and ROE] --> B[Scope validation]
    B --> C[Recon and mapping]
    C --> D[Weakness analysis]
    D --> E{Safely verifiable?}
    E -- Yes --> F[Controlled validation]
    E -- No --> G[Record limits and alternative evidence]
    F --> H[Assess impact and attack paths]
    G --> H
    H --> I[Report and remediation]
    I --> J[Retest and close]
~~~

## 7. Testing across attack surface layers

### 7.1 Web applications

- Verify authentication, session lifecycles, logout, timeouts, and reset flows.
- Test authorization at function, object, field, and tenant levels using test accounts across roles.
- Test input validation, output encoding, uploads/downloads, and error handling.
- Review CSRF, CORS, caching, redirects, SSRF, and business logic per scope.
- Check debug, admin, health endpoints, and legacy API versions.
- Verify returned data is minimized and leaks no secrets.

### 7.2 APIs and microservices

- Enumerate routes, methods, versions, and consumers.
- Check token audience, issuer, scope, expiry, and revocation mechanisms.
- Verify object-level and function-level authorization.
- Check rate limits, quotas, pagination, batch operations, and resource caps.
- Assess webhooks, callbacks, signature validation, and replay protection.
- Verify service-to-service identities, mTLS, and workload privileges.
- Test schema validation and untrusted data handling.

### 7.3 Networks and infrastructure

- Check reachability of in-scope listeners from defined trust zones.
- Reconcile firewalls, security groups, routes, network ACLs, and NetworkPolicies.
- Verify segmentation across public ingress, application, data, and management planes.
- Check administrative services and unnecessary ports per ROE.
- Evaluate TLS configurations, protocol versions, and certificates.
- Verify no unintended paths exist via IPv6, VPN, bastions, or secondary interfaces.

### 7.4 Cloud and control plane

- Inspect IAM roles, trust policies, federation, and workload identities.
- Evaluate overly broad permissions, cross-account trusts, and role assumption rights.
- Check storage exposure, snapshots, backups, and secret access.
- Assess public endpoints, load balancers, serverless triggers, and metadata access using approved methods.
- Verify audit logging, organization policies, and change detection.
- Never attempt to delete resources, alter production policies, or install persistence without separate approval.

### 7.5 Identity and access

- Test MFA, password resets, account recovery, and enrollment.
- Evaluate sessions, refresh tokens, API keys, and service accounts.
- Verify separation of duties, role assignments, and deprovisioning.
- Check privileges of regular users, operators, administrators, and workloads.
- Use only test accounts; never run credential stuffing or password spraying against real users without a dedicated plan and approval.

### 7.6 Supply chain and CI/CD

- Check access permissions on repositories, artifact registries, build runners, and deployment environments.
- Verify branch protection, code reviews, artifact signing, and provenance.
- Check secret exposure using test data or approved tools.
- Evaluate pipeline permissions into cloud and production.
- Verify dependencies and images are pinned, updated, and origin-checked.
- Never alter pipelines or push artifacts to production during testing unless explicitly included in ROE.

## 8. Evidence and proof standards

Evidence must allow others to re-verify findings without introducing further risk. Each finding should store:

- Finding ID and affected asset.
- Timestamp, timezone, tester, and environment.
- Redacted endpoint, request/response, or relevant configuration.
- Test account/role used, without saving plaintext passwords or secret tokens.
- Preconditions and minimal reproduction steps within scope.
- Expected result and observed result.
- Redacted screenshots or logs.
- Confidence level and testing limitations.
- Links to asset inventory, business service, and attack path.

Collect no more data than needed to prove the issue. If real data outside test accounts is encountered, stop accessing it, do not download or copy it, record only minimal required metadata, and report per ROE.

### Distinguishing verified findings from hypotheses

| Status | Meaning | Reporting Approach |
|---|---|---|
| Confirmed | Direct in-scope evidence proves preconditions and impact. | Present evidence, preconditions, and impact. |
| Likely | Multiple consistent indicators exist, but safe verification or privileges were insufficient. | State assumptions and unverified portions. |
| Potential | Scanner or review flagged indicators without confirming preconditions. | Note that additional validation is required. |
| Not reproducible | Could not reproduce under current test conditions. | Do not declare absence of vulnerability; state limitations. |
| False positive | Evidence shows the finding does not apply to the asset/version/conditions. | Document exclusion rationale and preserve history. |

## 9. Operational safety during testing

Pentests can generate load, trigger alerts, alter state, or touch sensitive data. Follow these principles to reduce risk:

- Interact only with authorized assets during approved windows.
- Apply suitable rate limits, concurrency, and timeouts; ramp load gradually if allowed.
- Avoid DoS, stress tests, destructive payloads, and disruptive actions.
- Use test accounts, tenants, records, and files; avoid real customer identities or data.
- Never read, download, or copy data beyond the minimal approved target.
- Never plant persistence, backdoors, scheduled tasks, or new accounts to maintain access.
- Never alter firewalls, IAM, DNS, databases, or production settings out of scope.
- Monitor health, latency, error rates, and alerts throughout the test window.
- Halt immediately upon signs of availability, integrity, or unintended data impact.
- Notify contacts and record stop time and reason.

If an active incident or signs of real intrusion are discovered, do not expand testing on your own. Preserve minimal evidence and transition to the organization's incident response process.

## 10. Penetration test reporting

Reports must serve both technical teams and decision-makers. Suggested structure:

1. **Executive summary:** objectives, scope, timeframe, key conclusions, and top risks.
2. **Scope and ROE:** tested assets, test types, limits, and exclusions.
3. **Methodology:** approach, high-level tools, data sources, and limits.
4. **Overall results:** finding counts by severity and verification status.
5. **Attack paths:** verified chains of weaknesses, privileges, trust boundaries, and target assets.
6. **Detailed findings:** descriptions, assets, preconditions, evidence, impact, likelihood, and confidence.
7. **Business impact:** affected services, data, customers, operations, and blast radius.
8. **Recommendations:** prioritized remediations, proposed owners, and completion criteria.
9. **Positive observations:** well-functioning controls or effectively protected areas.
10. **Limitations:** untested assets, missing permissions, time constraints, and assumptions.
11. **Appendix:** timeline, evidence index, test account classes, and glossary.

### Finding structure template

| Field | Contents |
|---|---|
| Finding ID / Title | Short, searchable identifier and title. |
| Asset / Service | Asset ID, endpoint, environment, and business service. |
| Severity | Technical rating and scoring methodology. |
| Business impact | Realistic consequences or grounded scenarios. |
| Preconditions | Required privileges, configurations, and conditions. |
| Evidence | Redacted requests/responses, logs, screenshots, or configs. |
| Attack path | Entry point, privilege transitions, and target asset. |
| Recommendation | Root-cause remediation and compensating controls. |
| Retest criteria | Specific outcomes needed to confirm remediation. |

Never include screenshots or payloads containing real secrets in reports. Store full evidence in an access-controlled vault and put only sanitized versions into widely distributed reports.

## 11. Remediation prioritization

Prioritize across multiple dimensions:

- Technical severity and finding confidence.
- Exploitability, public exploits, and active exploitation signs.
- Exposure from the Internet, partners, user zones, or management plane.
- Business criticality, data sensitivity, and attainable privileges.
- Blast radius, tenants, and dependencies.
- Effectiveness of verified compensating controls.
- Remediation effort, rollback feasibility, and exposure window.

An Internet-exploitable vulnerability in an authentication service or customer data API typically outranks an equal-severity finding on an isolated test asset. However, never downgrade solely because of an environment label; verify the asset holds no secrets, real data, or production permissions.

When immediate remediation is impossible, record interim mitigations, owner, approver, expiration, and review conditions. Risk acceptances must be time-bound and approved per organizational policy.

## 12. Retesting and remediation verification

Retesting confirms remediation genuinely eliminates the root cause without introducing new bypasses:

1. Reference the original finding, asset, version, and reproduction steps.
2. Confirm the fix deployed to the right environment and scope.
3. Repeat original test cases using the same roles, tenants, and preconditions.
4. Run negative cases to confirm unauthorized access is denied.
5. Check bypass vectors or similar endpoints/versions in scope.
6. Verify valid functionality continues working with no regressions.
7. Save before/after evidence, config versions, and retest timestamp.
8. Update finding status: fixed, partially fixed, not fixed, accepted, or unable to retest.

Never close a finding merely because a ticket closed or a package version changed. Verify live behavior and underlying preconditions. If retesting is not possible, clearly state the reason and unverified status.

## 13. Cleanup and engagement wrap-up

Before concluding, reconcile all resources created or modified by testers:

- Delete permitted test accounts, tokens, keys, files, markers, and test data.
- Revoke test credentials and confirm access is removed.
- Remove any temporary allowlists, firewall exceptions, or engagement configs.
- Stop testing agents or services per approved plan.
- Confirm no unintended test sessions, jobs, or processes remain.
- Hand over evidence, reports, timelines, and finding lists to owners.
- Confirm test data is retained or purged per agreed retention rules.
- Record any incidents, disruptions, or ROE deviations.

Cleanup must be evidenced. Never delete operational logs or audit trails to "tidy up" testing activity; operational audit logs must be preserved per policy.

## 14. Practical example: testing API authorization

An order management API serves data by order ID. The goal is verifying users cannot read or modify orders belonging to other accounts.

Safe plan:

1. Owner provisions two test accounts and synthetic orders belonging to each account.
2. ROE permits testing object-level authorization in staging without real customer data.
3. Tester logs into account A and accesses A's test order to establish a valid baseline.
4. Using A's session, attempts to access B's test object within permitted bounds.
5. Records sanitized responses and confirms whether the server denies or leaks unauthorized data.
6. If cross-account access occurs, stops at the synthetic object without enumerating other IDs or downloading real data.
7. Inspects API routes, roles, tenant context, and server-side authorization checks.
8. Recommends per-request permission checks rather than relying on hard-to-guess IDs or hidden UI buttons.
9. Retests both positive access for A and negative access by A on B's order.

A sound result is that the server returns only data within the principal's permitted scope; changing IDs or bypassing the UI does not escalate access. Evidence must demonstrate conditions and behavior without exposing real data.

## 15. Practical example: testing network segmentation

An application is designed with three zones: public ingress, application, and database. The goal is confirming only application workloads can connect to the database.

- Identify in-scope subnets, security groups, routes, network policies, and listeners.
- Use approved test vantage points in the public ingress and application zones.
- Verify legitimate traffic from application workloads to the database succeeds.
- Verify unauthorized sources cannot establish database connections.
- Reconcile results against firewall logs and flow logs.
- Never scan or attempt connections to out-of-scope subnets.
- If an unintended path is found, record source, destination, protocol, timestamp, and matching rules without destructive actions.

Results must link to trust boundaries and zone owners. A firewall rule that looks right on paper is insufficient; actual network behavior must be verified from representative vantage points.

## 16. Common mistakes

| Mistake | Why It Is Dangerous | Improvement |
|---|---|---|
| Starting without clear authorization | Risks exceeding authority or breaching contracts. | Confirm owner, scope, ROE, and authorization in writing. |
| Relying solely on scanners | Misses business logic and creates false positives. | Combine scanners, manual review, and controlled validation. |
| Skipping out-of-scope checks | Risks impacting vendors, tenants, or shared infrastructure. | Cross-check every target against the approved list. |
| Exploiting to maximum impact | Risks corrupting data or disrupting services. | Use minimal proof and explicit stop criteria. |
| Using real data as proof | Increases leakage and privacy violation risk. | Use synthetic accounts, tenants, and test data. |
| Omitting testing limitations | Readers may mistakenly assume 100% of the system was tested. | Document coverage, exclusions, and unverified areas. |
| Reporting only CVSS | Fails to explain impact on services and the organization. | Link findings to assets, business impact, and attack paths. |
| Failing to clean up | Test credentials or configs become new exposures. | Reconcile resources, revoke access, and record cleanup evidence. |
| Closing findings without retesting | Root cause may persist or leave bypasses open. | Retest positive/negative cases and check regressions. |

## 17. Penetration test checklist

### Pre-test

- [ ] Written authorization obtained from an authorized owner.
- [ ] Scope, out-of-scope items, ROE, timeframe, and rate limits agreed.
- [ ] Testing rights verified for cloud, SaaS, vendor, and third-party services.
- [ ] Contacts, escalation paths, stop criteria, and rollback plans established.
- [ ] Test accounts, tenants, data, and tools verified.
- [ ] Operational baselines, evidence vault, and data-handling rules ready.

### During test

- [ ] Interactions restricted strictly to in-scope assets.
- [ ] Recon, enumeration, and validation adhere to ROE limits.
- [ ] Minimal, non-destructive proof used without collecting excess data.
- [ ] Health, logs, and alerts monitored throughout the test window.
- [ ] Timestamps, preconditions, results, and confidence recorded per finding.
- [ ] Halted and reported immediately on unexpected impact or out-of-scope findings.

### Post-test

- [ ] Report includes executive summary, scope, methodology, findings, and limitations.
- [ ] Findings link to assets, services, owners, data flows, and attack paths.
- [ ] Recommendations cover root causes, priorities, and retest criteria.
- [ ] Test credentials, markers, and temporary configs cleaned up or excepted with approval.
- [ ] Evidence protected, sanitized, and stored per retention policy.
- [ ] Retesting executed and finding statuses accurately updated.

## 18. Self-check

**Scenario 1:** A subdomain appears in certificate transparency logs but is outside the pentest scope. Can the tester automatically scan that subdomain?

**Suggested answer:** No. Record it as a signal and escalate to the owner/approver to verify scope. Test only after receiving explicit supplemental authorization.

**Scenario 2:** A tester discovers an API returning a real customer record outside the test account. Should they continue enumerating to measure scale?

**Suggested answer:** No. Stop accessing data, do not download or copy more records; preserve only permitted minimal evidence, notify per ROE, and await guidance from authorized contacts.

**Scenario 3:** The development team reports a vulnerability fixed and closes their ticket. Can the pentest finding be closed immediately?

**Suggested answer:** Not yet. Retest original preconditions, verify negative and regression cases, confirm the right environment/version, and save evidence. If retesting is infeasible, keep an unverified status and note the limitation.

**Applied exercise:** Pick a staging API or application controlled by your organization. Draft a concise scope and ROE, defining two test roles, synthetic data, entry points, and trust boundaries. Design at least five test cases covering authentication, object authorization, input validation, rate limiting, and logging. For each test, document safe verification steps, minimal evidence, stop criteria, and retest criteria. Never test outside authorized environments.

## Conclusion

Penetration testing provides controlled validation of whether weaknesses on the attack surface form real exploitation paths. Pentest quality depends on authorization, scope, ROE, evidence, impact limits, and linking findings to assets, services, data, and attack paths. Testing must use minimal proof, protect data, verify cleanup, and retest after fixes. A strong report not only lists vulnerabilities but explains risk, limitations, and actions required to shrink the attack surface.

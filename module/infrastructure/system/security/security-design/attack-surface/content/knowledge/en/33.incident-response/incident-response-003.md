# Unexpected public endpoint

## Context

An endpoint unexpectedly appearing on the Internet can be a sign of an asset deployed outside standard procedures, an expanded network configuration, a decommissioned-pending test service, or a legitimate change not yet updated in inventory. The endpoint may be an administrative port, API, dashboard, debug service, storage, cloud control interface, or a new hostname pointing to a resource with an unclear owner.

An unexpected public endpoint is an access point reachable from the Internet that is not part of the organization's approved exposure state or lacks complete baseline information. Detection must be treated as a security event: verify the endpoint and target asset, assess reachability and data, identify the owner, decide on mitigation measures, preserve evidence, and re-verify after handling.

Not every public endpoint is an incident. A website, API, or CDN may be designed to serve the Internet. The anomaly lies in the discrepancy between the observed state and the approved architecture, inventory, policy, and intent. Conversely, an endpoint missing from inventory does not mean it is harmless. An accidentally exposed administrative service or database can create a direct attack path to critical assets.

The response must be fast yet controlled. Shutting down the wrong endpoint can disrupt services; delaying action on a sensitive endpoint can prolong exposure. The response team must combine technical evidence, ownership, asset criticality, and change decision authority to choose the right course of action.

## Target outcomes

After this lesson, learners can:

- Identify and verify an unexpected public endpoint.
- Distinguish approved endpoints from endpoints arising outside the baseline.
- Identify target assets, owners, dependent services, and exposure scope.
- Assess risk by service type, authentication, data, permissions, and exploitation indicators.
- Choose safe containment, coordinate changes, and preserve evidence.
- Verify the endpoint has been addressed and update inventory, baseline, and change management workflows.

## 1. What is an unexpected public endpoint?

An endpoint is a point to which a client or another system can connect to use a function or exchange data. Within the attack surface scope, an endpoint may be identified by hostname, IP address, port, protocol, URL, API route, or cloud service identifier.

An endpoint is considered unexpected when its observed exposure state does not match the approved state. Examples:

- A cloud administrative port appears on an Internet address even though the design requires access via VPN or bastion.
- A test API is deployed on a public hostname and returns staging environment data.
- A monitoring dashboard or metrics page allows access from any address.
- A database, cache, or message broker listens on a public IP.
- A debug, profiling, or diagnostics service is enabled in production.
- A new load balancer receives Internet traffic without an owner in the service catalog.
- An old hostname still resolves to a recreated or reassigned cloud resource.
- A vendor endpoint is published via a CNAME or custom domain without being recorded.

The endpoint may be a legitimate but misconfigured asset, a forgotten test asset, an asset created by another team, or a resource outside the organization's control. Accurate classification helps select appropriate measures and avoid changing the wrong service.

## 2. Detection sources and alert signals

Unexpected endpoints can be detected via multiple sources:

| Source | Signal | Items to cross-check |
|---|---|---|
| External attack surface monitoring | New IP, port, or hostname responding from the Internet | Compare against baseline and list of approved public assets |
| Cloud audit log | New security group, firewall rule, load balancer, or public IP | Creator, change ticket, account, and resource owner |
| DNS monitoring | New A/AAAA/CNAME/NS record or changed target | Zone, hostname owner, and target resource |
| Network telemetry | Internet traffic to an unregistered service | Destination, port, protocol, source, and start time |
| Certificate transparency and certificate inventory | New hostname or certificate | Domain ownership, service catalog, and deployment records |
| API gateway and service registry | New route or listener | API owner, authentication policy, and version |
| Cloud configuration posture | Resource transitioned from private to public | Before/after configuration and cause of change |
| User or partner reports | Unfamiliar interface reachable from the Internet | URL, timestamp, access location, and reporter evidence |

A single signal may be a false positive. An IP might belong to a CDN, reverse proxy, or vendor; a port might respond without an application service; a hostname might have been intentionally changed. Verify with multiple independent sources and authoritative records before concluding.

## 3. Activating the response process

When an unexpected endpoint is detected, create an incident or security event per internal procedures. Record detection time, alert source, endpoint, environment, confidence level, and assignee. Do not wait until an owner is found before starting to document.

Trigger emergency response when one or more signs are present:

- An administrative, database, storage, or control plane endpoint is publicly accessible outside design.
- Missing authentication, weak authentication, or overly broad access permissions.
- Responses contain sensitive data, credentials, or valuable internal metadata.
- Signs of anomalous logins, data access, configuration changes, or exploitation.
- The endpoint connects to critical assets or creates a path to other systems.
- The endpoint lacks an owner, has an unclear purpose, and cannot be quickly verified.

If it is simply an approved public endpoint missing from inventory, handle it as an asset management or change record discrepancy per procedure. If unclear, maintain an "under verification" status and apply a conservative priority based on potential impact.

## 4. Safe endpoint verification

The first goal is to confirm the endpoint exists, is in scope, and how it is exposed. Use approved discovery sources and minimal checks. Record:

1. Hostname or IP, port, protocol, and URL if available.
2. Observation timestamp and network source used for verification.
3. Service or banner identified to the necessary extent.
4. Connection behavior: open, closed, timeout, redirect, or authentication prompt.
5. TLS certificate, DNS records, and related CNAME chains.
6. Evidence showing whether the endpoint responds from the Internet or only from a test network.

Prioritize passive checks, DNS, cloud configurations, network rules, and logs. If requests must be sent, use read-only methods, low rate, and known in-scope paths. Do not attempt logins with unauthorized credentials, brute-force passwords, bulk download data, send exploit payloads, or expand scans to neighboring IPs.

If the endpoint responds with sensitive data, save only a minimal masked sample as proof. Stop deeper access and notify the incident lead and owner per playbook. Do not retrieve additional records or files to estimate impact scale without an approved investigation plan.

## 5. Identifying target asset and owner

An endpoint may sit behind multiple layers such as a CDN, WAF, load balancer, reverse proxy, API gateway, or NAT. The public address is not necessarily the actual server. Trace relationships to identify the service and accountable team.

Lookup sources include:

- CMDB, asset inventory, and service catalog.
- Cloud account, project, subscription, resource ID, and tags.
- DNS zones, registrars, and certificate issuance records.
- Infrastructure as Code, pipelines, and deployment history.
- Network flow logs, firewall rules, and load balancer configurations.
- API catalogs, repositories, deployment manifests, and container registries.
- Change tickets, maintenance schedules, and vendor lists.

Clearly note the technical owner, service owner, operations team, and change approver. If the asset has no owner, have the incident commander coordinate ownership assignment. Do not let an ownership gap delay containment when risk is high.

## 6. Assessing exposure and risk

Assess in context, not just based on an open port. Key factors:

| Factor | Assessment question | Priority indicators |
|---|---|---|
| Service type | Does the endpoint serve a website, API, admin, database, or infrastructure protocol? | Control plane, database, remote administration, or sensitive services |
| Reachability | Is it reachable from the broad Internet or only restricted sources? | Any address or unidentified sources can connect |
| Authentication | Does it require strong identity and server-side authorization checks? | No authentication, default credentials, or weak mechanisms |
| Data | Which data can be read or modified? | Personal, financial, secret, or critical operational data |
| Permissions | Does the endpoint allow administration or sensitive actions? | Privileged actions, deployment, IAM changes, or multi-asset access |
| Exploitation status | Do logs or telemetry indicate anomalous access? | Unusual logins, data queries, account creation, or configuration changes |
| Criticality | Does the service impact critical business processes? | Production, shared systems, or platform components |
| Exposure duration | How long has the endpoint existed and when could it be observed? | Prolonged exposure, lack of monitoring, or unknown start time |

Distinguish "reachable" from "unauthorized access occurred." A public endpoint may have no evidence of exploitation yet; that does not remove the need to reduce exposure. Conversely, do not declare a data breach solely from an open port without evidence.

## 7. Preserving evidence and building a timeline

Before modifying configurations, save evidence that could be lost or altered:

- Original alert, detection time, and verification results.
- DNS records, certificates, endpoint metadata, and current exposure configuration.
- Related security groups, firewalls, listeners, routes, and resource policies.
- Audit logs of resource creation or modification, actor, and access source.
- Network flow logs, WAF, reverse proxy, application, and authentication logs.
- Deployment manifests, commits, pipeline runs, and related change tickets.
- Configuration captures or exports per evidence preservation procedures.

Record timestamps in a consistent time zone or store both UTC and operational time zones. Ensure logs are preserved via system mechanisms, restrict access, and record the collector. Do not copy secrets, tokens, or personal data into regular tickets; use an access-controlled evidence store and reference by ID.

Build a timeline covering: resource creation, public rule addition, DNS update, endpoint first responding, alert appearance, first anomalous access (if any), containment, and post-change verification. If the start time cannot be determined, clearly document the unknown window.

## 8. Selecting containment measures

Containment aims to reduce reachability while preserving investigative capability and maintaining required operations. Select measures based on architecture and urgency:

| Measure | When appropriate | Checks required |
|---|---|---|
| Narrow firewall or security group | Need to immediately restrict access sources | Allow only approved management sources or gateways; avoid breaking legitimate health checks |
| Disable listener or public IP | Endpoint does not need to be public and can be safely stopped | Owner confirms dependencies, impact, and recovery plan |
| Place behind VPN, bastion, or access gateway | Service requires remote administrative access | Gateway enforces MFA, logging, and appropriate permissions |
| Block route at WAF/API gateway | Need to reduce exposure of a specific route | Policy applies to the right hostname, method, and path; does not block other valid functions |
| Revoke or restrict credentials | Signs of exposed credentials or overly broad permissions | Identify consumers, rotate, and verify operations post-change |
| Isolate workload or subnet | Signs of exploitation or unauthorized access | Preserve telemetry, identify required flows, and coordinate with incident lead |
| Remove DNS record | Hostname is no longer needed or points to an uncontrolled resource | Verify owner, dependencies, TTL, and dangling DNS risks |

Do not choose a measure solely because it is fast to execute. For example, deleting DNS does not close a public IP if the endpoint remains directly reachable; disabling a load balancer may affect multiple applications; blocking all CDN IPs can cause widespread disruption. Identify the right control layer and verify results from an external perspective.

If signs indicate active exploitation, the incident commander may decide on emergency containment within delegated authority. Record timestamp, approver or basis for emergency authority, changes made, and observed impact.

## 9. Phased response workflow

### Phase 1: Intake and triage

Create an incident, record the detection source, identify the endpoint, and confirm confidence level. Check whether the endpoint is on the approved public list. If unclear, provisionally classify it as exposure needing verification and assign a coordinator.

### Phase 2: Verification and scoping

Cross-check DNS, cloud, network, service catalog, and change history. Identify target service, owner, data, permissions, exposure start time, and related endpoints. Collect evidence prior to changes when conditions allow.

### Phase 3: Risk assessment and decision

The incident lead and owner assess impact, exploitation signs, dependencies, and disruption level from containment. Select measures based on risk and record the decision, accountable owner, deadline, and stop conditions.

### Phase 4: Containment and notification

Apply access restrictions, disable listeners, or execute appropriate measures. Notify the owner, operations, SOC, and relevant stakeholders per severity. If data or customers may be affected, escalate to legal, privacy, and communications roles per playbook.

### Phase 5: Investigation and root cause remediation

Analyze logs, audit trails, pipelines, and configurations to identify root causes: manual changes, flawed IaC, overly broad permissions, unowned assets, stale DNS, or release processes lacking checks. Fix the configuration source and address credentials or data if evidence shows impact.

### Phase 6: Verification, recovery, and closure

Test the endpoint from the Internet and authorized sources, confirming only approved exposure remains. Ensure legitimate services operate, monitor errors, and update baseline, inventory, tickets, and post-incident lessons.

```mermaid
flowchart TD
    A[Detect new public endpoint] --> B[Create incident and record evidence]
    B --> C[Cross-check baseline, DNS, cloud, and network]
    C --> D{Exposure approved?}
    D -- Yes --> E[Update inventory or change record]
    D -- Unclear / No --> F[Identify owner, service, and data]
    F --> G[Assess auth, permissions, and exploit signs]
    G --> H{Risk requires immediate containment?}
    H -- Yes --> I[Restrict access or isolate under control]
    H -- Not yet --> J[Monitor and verify further]
    I --> K[Investigate root cause and remediate]
    J --> K
    K --> L[Re-test from Internet]
    L --> M[Update baseline, owner, and lessons]
    E --> M
```

## 10. Owner coordination and communication

Initial notifications must be concise enough for action and accurate enough to avoid false conclusions. Include:

- Incident ID, timestamp, and detection source.
- Verified hostname/IP, port, protocol, environment, and target asset.
- What is anomalous compared to baseline or design.
- Exposure level and potentially related data/functions.
- Observed exploitation indicators or "no evidence yet" status.
- Recommended or applied temporary measures.
- Action required from the owner, deadline, and coordination contact.
- Link to evidence in an access-controlled store.

Do not send sensitive endpoint addresses, customer data, tokens, or detailed configurations to broad channels. Use verified incident channels and adhere to data classification. If the owner does not respond by the deadline, escalate to service management or the incident commander; do not let a lack of response prolong high-risk exposure.

## 11. Example: cloud administrative port exposed publicly

Monitoring detects a new public IP in a production cloud account with a VM administrative port responding from the Internet. Baseline only permits administration via VPN and bastion. CMDB lists the VM under the platform team, but no matching change ticket exists.

The response team creates an incident, saving the alert, resource ID, security group, flow logs, and observation timestamp. They confirm the IP belongs to the organization's account, cross-check tags and deployment manifests, and contact the owner. The owner confirms the VM was created during an earlier incident response, and the temporary rule was never removed.

Because the administrative port does not need public access, cloud operations narrows the rule to the approved bastion and VPN. The response team tests from an external Internet source to confirm direct connections are denied while verifying gateway administration still works. They review logs for unwanted connections during exposure; no unauthorized access evidence is found, so the report explicitly documents that limitation.

After containment, the platform team fixes the IaC module, adds a policy blocking public administrative ports, and updates the incident checklist. Security re-checks configuration, baseline, and audit logs, then closes the incident once owner confirmation and test evidence are recorded.

## 12. Handling vendor-owned or unowned endpoints

If the endpoint points to SaaS, CDN, or vendor-operated infrastructure, identify the contractual relationship and managing account. Contact the approved point of contact, provide minimal evidence, and request confirmation of resource status. Do not attempt to claim, re-register, or alter third-party resources to test control.

If no owner can be found:

- Keep the finding and evidence in the incident, labeled owner unknown.
- Look up cloud accounts, DNS zones, certificates, repositories, and change history.
- Ask platform administration teams or domain owners to determine management paths.
- Assess containment feasibility at layers the organization controls.
- Escalate per risk level if the endpoint is sensitive or can access data.
- Assign clear responsibility and a deadline to establish ownership.

Do not treat an unowned endpoint as abandoned property free to delete. Ownership and dependencies must be verified before making changes that could affect services.

## 13. Verifying containment and recovery

After containment, verify from multiple appropriate perspectives:

1. From an external Internet source, the endpoint is no longer reachable in unauthorized ways.
2. From legitimate administrative sources, the service continues operating as designed.
3. DNS, load balancer, firewall, security group, and WAF reflect the desired configuration.
4. No alternative route or IP accidentally exposes the same service.
5. No other CNAME, wildcard, or listener creates a similar access path.
6. Logs show the endpoint does not reappear via pipelines or autoscaling.
7. Monitoring alerts and drift control policies are configured.

If a public endpoint must be restored, it must have an owner, purpose, approval, authentication mechanism, source restrictions, monitoring, and review date. Reopen only after acceptance conditions are confirmed. Do not treat restored service availability as sole proof that risk has been addressed.

## 14. Root cause analysis and recurrence prevention

Common causes:

- Infrastructure as Code or templates containing overly broad ingress rules.
- Development teams creating resources or hostnames outside registration workflows.
- Temporary incident response configurations not reverted.
- Pipelines having permission to create listeners or public IPs without policy checks.
- Asset inventory and service catalog not updated on deployment.
- Accounts or roles having overly broad network administration permissions.
- Test, debug, or staging endpoints promoted to production.
- DNS, CDN, or storage configured with public defaults.
- Vendors changing routing or resources without organizational monitoring.

Preventive measures must address the source creating endpoints:

- Require owner, purpose, environment, and exposure labels on asset creation.
- Enforce policy-as-code to block public administrative ports and data services outside approved exceptions.
- Check security groups, listeners, public IPs, and storage policies in pipelines.
- Apply least privilege and separate resource creation permissions from exposure approval permissions.
- Integrate cloud inventory, DNS, and API catalogs into the baseline.
- Alert on events when an asset transitions from private to public.
- Require tickets and expiration times for temporary rules.
- Automatically review or decommission temporary endpoints at end of lifecycle.

Do not merely manually patch the detected resource. If the IaC source or pipeline remains misconfigured, the next deployment can reopen the endpoint.

## 15. Tracking metrics

Evaluate response effectiveness using metrics:

- Time from detection to endpoint verification.
- Time from exposure confirmation to containment.
- Number of new public endpoints without an owner or change record.
- Percentage of public endpoints tagged with owner, purpose, and exposure classification.
- Number of sensitive endpoints exposed outside baseline.
- Percentage of incidents with before- and after-containment evidence.
- Percentage of remediations verified from Internet and management sources.
- Number of endpoints recurring due to IaC, pipeline, or drift.
- Percentage of invalid public configurations successfully blocked by policy-as-code.
- Number of overdue public exceptions or exceptions without a review date.

Discourage closing incidents quickly by shutting down services without verifying dependencies. Track exposure reduction time, disruption levels, recurrence, and inventory update quality.

## 16. Common mistakes

**Treating every public endpoint as malicious.** It may be a service designed to be public. Cross-check baseline, owner, and purpose before concluding.

**Looking only at the IP without tracing the target asset.** The IP may belong to a shared CDN or load balancer. Identify hostname, listener, backend, and owner.

**Closing ports immediately without assessing impact.** Changes can disrupt critical services. Coordinate with owners and use targeted restriction measures; for urgent risks, act under defined response authority.

**Testing only from the internal network.** An endpoint may be blocked internally yet open from the Internet, or vice versa. Verify from an appropriate external perspective.

**Deleting DNS and considering it contained.** The IP or listener may still be directly reachable. Check the network layer and target service.

**Skipping pre-change evidence.** Logs or configurations may be lost when resources are deleted. Preserve necessary evidence prior to containment when conditions allow.

**Not fixing IaC and processes.** The endpoint may reappear after the next deploy. Fix the configuration source and add preventive controls.

**Declaring compromise solely from an open port.** Distinguish exposure from exploitation evidence; clearly record what is known and unknown.

## 17. Unexpected public endpoint response checklist

- [ ] Incident or security event created with timestamp and detection source.
- [ ] Hostname, IP, port, protocol, and scope verified.
- [ ] Endpoint cross-checked against baseline and approved public list.
- [ ] Target asset, owner, dependent services, and environment identified.
- [ ] Authentication, permissions, data, and exploitation signs assessed.
- [ ] Configuration, DNS, audit log, and network telemetry evidence preserved.
- [ ] Containment measure has an accountable owner and impact assessment.
- [ ] Owner and stakeholders notified via appropriate channels.
- [ ] Endpoint re-tested from the Internet after containment.
- [ ] Legitimate access paths and business functions verified.
- [ ] Root cause, IaC, pipeline, and resource creation permissions addressed.
- [ ] Inventory, baseline, ticket, and drift alerts updated.
- [ ] Residual risks, exceptions, and follow-up actions have owners and deadlines.

## 18. Applied exercise

Monitoring detects a hostname `ops-preview.example.invalid` with a public HTTPS port. The hostname does not appear in the baseline. A valid certificate was recently issued; DNS points to a load balancer in production cloud. The page returns a login screen, and headers indicate an internal administrative application. Cloud audit logs record the listener was created two days ago by a pipeline service account. There is no evidence yet of successful login or data access.

Build a response plan:

1. Identify the evidence to collect to verify the hostname, load balancer, backend, and service account.
2. Describe how to identify the owner and check whether the listener was approved.
3. Assess risk based on application type, exposure, authentication, and accessible data.
4. Propose controlled containment, stating impacts to verify before making changes.
5. Identify logs and time windows to review for signs of anomalous access.
6. Write verification criteria from the Internet and legitimate management paths after containment.
7. Find the root cause in the pipeline and propose a policy preventing similar listeners from being recreated.
8. State information to update in inventory, baseline, and the incident report.

Outputs must include timeline, owner, priority, containment decision, evidence, verification criteria, and preventive actions. Do not conclude a breach occurred when available data only confirms an unexpected public endpoint.

## Conclusion

Unexpected public endpoints require a response process grounded in evidence and clear ownership. Verify the access point, trace the target asset, compare against baseline, evaluate authentication and data, and select containment proportional to risk and operational impact. After re-testing from the Internet, fix root causes in IaC, pipelines, and asset management so endpoints do not reappear outside design.

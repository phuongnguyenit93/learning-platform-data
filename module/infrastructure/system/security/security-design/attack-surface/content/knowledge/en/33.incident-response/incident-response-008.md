# Disable exposed surface

Within the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, this lesson belongs to the **Incident response** chapter. It guides how to rapidly restrict an exposed point facilitating attack activity while maintaining investigative capability and unaffected service operations. When an exposed endpoint, network port, administrative interface, account, or data flow is detected, the response team must scope accurately, choose proportional containment, record evidence, and verify the access path is controlled.

## 1. What is disabling an exposed surface?

**Disabling an exposed surface** is the action of temporarily disabling, restricting, or blocking an access point exposing assets to exploitation risk. It is a containment measure in incident response. The immediate goal is to reduce an attacker's ability to continue interacting with the entry point, pivot to other systems, or extract additional data.

An attack surface may be:

- HTTP/API endpoints, legacy routes, administrative interfaces, debug consoles, or test pages.
- TCP/UDP listeners, public IPs, load balancers, ingress, security groups, or firewall rules.
- Cloud services, buckets, databases, dashboards, or control planes permitting broad access.
- Exposed accounts, service accounts, API keys, tokens, certificates, or trust relationships.
- Webhooks, callbacks, queue subscriptions, integrations, or abusable egress flows.
- Vulnerable application features, plugins, protocols, or data processing paths.

Disabling can be accomplished by turning off routes, blocking access sources, narrowing policies, disabling credentials, pausing features, or isolating workloads. The appropriate measure depends on exposure type, exploitation level, affected assets, and business disruption risk.

Disabling is containment, not automatically remediation. Underlying vulnerabilities in code or base configurations may persist and must be addressed after the emergency is controlled.

## 2. When should an exposed surface be disabled?

Containment may be needed when:

- A public endpoint is actively exploited or receiving anomalous requests capable of causing compromise.
- An administrative interface or internal service is unexpectedly exposed to the Internet.
- A bucket, object, database, or dashboard allows public access.
- Credentials are exposed, stolen, or used from invalid sources.
- A vulnerable API or feature permits data access, unauthorized actions, or resource exhaustion.
- An attacker is using a compromised workload to connect to other systems.
- An integration or webhook receives spoofed messages altering business state.

Not every finding requires shutting down an entire service. If only one route, network source, or specific permission is exposed, narrow containment can reduce risk while preserving remaining functionality. However, if scope cannot be determined or spread indicators appear, prioritize limiting impact and escalate response level.

## 3. Containment decision principles

Before making changes, rapidly evaluate these factors:

1. **Exposure:** is the entry point reachable from the Internet, partners, internal networks, or only a single workload?
2. **Exploit status:** is there evidence of active exploitation, malicious requests, credential misuse, or accessed data?
3. **Asset criticality:** which data, identities, payments, control planes, or critical services does the entry point lead to?
4. **Scope:** how many endpoints, tenants, instances, regions, or users are affected?
5. **Dependency:** which components depend on the endpoint or flow being blocked?
6. **Containment effectiveness:** does the measure truly cut the attack path, or do bypasses exist via IPv6, hostnames, proxies, other APIs, or other credentials?
7. **Operational impact:** what disruptions, data loss, or halts to critical processes could disabling cause?
8. **Evidence:** which logs, configurations, snapshots, or session details must be collected before making changes?

Prioritize measures with clear effectiveness, the smallest scope sufficient to block the attack path, and verifiability. If threats are ongoing and delay could cause severe harm, execute emergency containment per response authority defined by the organization; document the decision and notify relevant owners as soon as possible.

## 4. Workflow to disable an exposed surface

```mermaid
flowchart TD
    A[Detect exposed point] --> B[Verify asset, exposure, and exploitation signs]
    B --> C[Assess scope, dependencies, and impact]
    C --> D[Collect necessary evidence]
    D --> E[Select narrow, verifiable containment]
    E --> F[Apply disable / restrict / revoke / isolate]
    F --> G[Test access paths and telemetry]
    G --> H{Attack path blocked?}
    H -->|No| E
    H -->|Yes| I[Monitor, remediate, and recover under control]
    I --> J[Re-evaluate and close incident]
```

Operational steps:

1. Record detection time, alert source, asset ID, hostname, endpoint, principal, and environment.
2. Verify the exposed point using trusted data sources: cloud inventory, gateway, firewall, DNS, IAM, logs, or runtime configuration.
3. Determine exploitation indicators, asset scope, and potential continuing attack paths.
4. Collect necessary evidence prior to changes if doing so does not delay urgent containment.
5. Select an appropriate measure and authorized executor.
6. Apply changes via approved control planes or response processes; record exact before/after configurations.
7. Test from the perspective of blocked access sources and related zones.
8. Monitor logs, alerts, and business impact post-containment.
9. Assign owners to fix root cause, verify remediation, and recover only when conditions are met.

## 5. Selecting measures by attack surface type

| Exposure type | Containment measures to consider | Verification requirements |
|---|---|---|
| Public API or route | Disable route, restrict methods, require additional auth, or block at gateway/WAF | Secondary routes, other API versions, caches, and internal call paths |
| Admin/debug endpoint | Remove from public ingress, restrict to management network, or disable feature | DNS, IPv4/IPv6, proxies, ports, and remaining active accounts |
| Network port | Narrow security group/firewall to needed sources and ports | Inherited rules, NAT, load balancers, and host-level rules |
| Public storage | Disable public access, narrow ACL/policy, pause sharing | Inherited policies, signed URLs, replicas, snapshots, and access logs |
| Exposed credential | Disable or rotate credential, revoke sessions/tokens and related trust | Legitimate consumers, duplicate credentials, refresh tokens, and inherited permissions |
| Compromised workload | Isolate network, restrict egress, block workload identity, or drain traffic per playbook | Forensic evidence, persistence, other workloads sharing node/secrets |
| Webhook/integration | Pause subscription, require signature verification, or block invalid sources | Pending events, retries, replays, and already-triggered side effects |
| Exploitable feature | Disable feature flag or restrict function server-side | Alternative call paths, older clients, and state consistency |

A WAF or IP allowlist can be a helpful containment layer, but does not replace authentication, authorization, and fixing application flaws. IP blocking alone may fail if attackers use proxies, IPv6, content delivery networks, or compromised legitimate sources.

## 6. Preserving evidence before and during disabling

Containment can destroy runtime state or traces needed for investigation. When conditions permit, record before changing:

- Timestamp with time zone, discoverer, alert source, and incident ID.
- Related DNS, hostname, IP, port, route, security group, firewall rules, and gateway configuration.
- Request IDs, trace IDs, access logs, WAF events, authentication events, and audit events.
- Principal, role, token metadata, usage timestamps, and permission change history; do not record secret values.
- Snapshots or forensic copies per approved procedures, along with hashes and chain of custody as needed.
- Service, deployment, pod, process, queue states, and suspicious connections.
- Before/after configuration, executor, commands or change ID, and applied timestamp.

Do not delete logs, images, disks, or suspected compromised resources just for fast cleanup. If isolation is needed, prefer network separation or permission restriction while preserving investigative data. Collection must comply with access rights, privacy policies, and organizational evidence handling procedures.

## 7. Reducing risk when disabling endpoints and network paths

When blocking an endpoint, inspect all equivalent access paths: secondary hostnames, older API versions, internal routes, direct origins, other load balancers, IPv6, and endpoints in other regions. Disabling a route at the gateway does not guarantee the origin cannot be reached directly.

When changing firewalls or security groups:

- Identify exact resource IDs and specific rules; avoid accidentally modifying shared resources.
- Prefer narrowing source, destination, and port rather than deleting entire network policies.
- Check both ingress and egress rules, stateful return traffic, routes, and NAT.
- Verify policies propagated to all instances or deployment zones.
- Monitor denied legitimate connections to catch unknown dependencies.

If egress must be blocked to stop exfiltration or C2, identify necessary flows first for logging, identity, backups, and orchestration. An overly broad policy can blind telemetry or lock responders out of systems.

## 8. Revoking credentials and access sessions

If the attack surface involves credentials, containment must also remove reuse capability:

- Disable or rotate API keys, client secrets, and service account credentials.
- Revoke access tokens, refresh tokens, sessions, and delegated grants per platform capability.
- Revoke affected certificates or trust relationships; reissue identities as needed.
- Verify roles, group memberships, and inherited permissions no longer allow access.
- Identify legitimate services or jobs sharing credentials and transition them to new credentials.
- Inspect logs post-revocation to catch continued usage attempts or unhandled credentials.

Do not just change one account's password if the attacker may hold previously issued sessions, refresh tokens, API keys, or OAuth grants. Map the full credential lifecycle and revocation mechanics of each platform.

## 9. Isolating workloads and protecting dependent systems

When a server, container, or workload shows signs of compromise, isolation can stop attackers from moving laterally. Measures include moving the workload into a quarantine network, blocking east-west connections, restricting egress, or draining new traffic. Before stopping or recreating instances, weigh the need to capture memory, disk, and process evidence per playbook.

Assess blast radius:

- Does the workload share nodes, hosts, kernels, service accounts, or secrets with other systems?
- Does it have access to metadata services, control planes, databases, or object storage?
- Does it connect to queues, caches, identity providers, or partner networks?
- Were credentials or tokens copied to other workloads?
- Could images, deployment templates, or pipelines recreate the compromised configuration?

If a workload shares infrastructure, isolating one pod may be insufficient. Assess related nodes, namespaces, clusters, and workload identities. Every action must coordinate with SRE and service owners to avoid out-of-scope impact.

## 10. Example: admin endpoint exposed on the Internet

An administrative dashboard intended solely for internal staff is misconfigured through a public load balancer. Logs show numerous requests probing login paths and several unusual authentication failures.

**Verification:** identify hostname, load balancer, target group, route, listener, IPv4/IPv6, request sources, principals, and assets the dashboard can administer. Check whether any successful requests or suspicious configuration changes occurred.

**Containment:** if public access is unnecessary, remove the route from the public listener or restrict sources via an approved management access path. Check direct origins and secondary hostnames. If signs show credentials were tried or used, revoke suspicious sessions and apply account protection workflows.

**Evidence preservation:** save load balancer, WAF, identity provider logs, audit events, and before/after configurations. Do not delete the dashboard or host before assessing forensic requirements.

**Verification:** test access from the Internet and management network; Internet sources must be blocked while legitimate users still access via approved channels. Check IPv6, DNS, secondary routes, and post-change logs. Monitor alerts and transition to remediation to fix the IaC or configuration that caused public exposure.

Example containment record:

```text
incident_id: IR-2026-021
asset: admin-dashboard-prod
exposure: public-load-balancer
evidence: lb-access-log,waf-events,identity-audit
action: remove-public-route
secondary_action: restrict-to-approved-management-path
owner: platform-oncall
change_ref: EMERGENCY-CHANGE-184
verification:
  internet_access: blocked
  management_access: available
  ipv6_and_origin: checked
status: contained_pending_root_cause_fix
```

This is an illustrative example. Actual field names and workflows must follow the organization's incident management system. Do not include passwords, tokens, or personal data in records.

## 11. Coordination, communication, and emergency change management

Containment can affect users, partners, payment systems, or operational workflows. Designate an incident commander or coordinator, technical owner, security lead, and change approver per internal processes.

Information to communicate:

- Exposed point and affected assets.
- Actions taken, timestamp, and scope.
- Which functions are restricted and expected impact.
- Alternative channels for users or operations if available.
- Conditions for restoration and next update time.
- Accountable owner and escalation path if new signs appear.

For emergency changes, record rationale, executor, approver, before/after configurations, and verification results. Complete post-change review per rules. Do not bypass auditing simply because an action occurred during an incident.

## 12. Post-containment monitoring and controlled recovery

After disabling the exposed point, continue monitoring to catch remaining attack paths or pivots to other endpoints:

- Requests to old hostnames, IPs, or routes.
- Attempts to use revoked credentials or logins from unusual principals.
- Anomalous egress traffic, DNS queries, east-west connections, and data access.
- Webhook retries, queue messages, or scheduled jobs continuing to call old functions.
- Resources automatically recreated by IaC, autoscaling, or deployment controllers.
- Alerts or telemetry lost after containment.

Restore endpoints or flows only when root causes are fixed, new configurations are reviewed, security tests pass, and owners approve. Recover in stages, limit sources, monitor closely, and keep rollback ready. Do not reopen solely due to operational pressure if risk remains unassessed.

## 13. Testing and verifying disable effectiveness

Containment is considered effective only when dangerous access paths are blocked in the live environment. Checks should include:

1. Access the endpoint from sources considered untrusted; confirm no unexpected functional response remains.
2. Test secondary hostnames, direct origins, IPv4, IPv6, other regions, and related internal routes.
3. Verify firewalls, security groups, gateways, WAFs, or policies have the right effective values.
4. Test revoked credentials/tokens; confirm denial and no stale sessions remaining valid outside policy.
5. Confirm isolated workloads cannot reach unauthorized assets.
6. Check that logging, alerts, and telemetry remain operational after containment.
7. Check legitimate consumers, queues, webhooks, and scheduled jobs to assess dependency impact.
8. Monitor new requests and connections post-change to detect bypasses or resource recreation.
9. Confirm before/after evidence, incident records, and change records are complete.
10. Re-run tests after remediation before restoring functionality.

## 14. Disable exposed surface checklist

- [ ] Identified asset, owner, endpoint, access sources, and exploitation level.
- [ ] Assessed scope, dependencies, blast radius, and business impact.
- [ ] Selected the smallest-scope containment measure sufficient to be effective.
- [ ] Collected needed evidence prior to changes when conditions permit.
- [ ] Disabled/restricted routes, listeners, firewalls, public access, or features with proper scope.
- [ ] Handled related credentials, sessions, tokens, certificates, and trust.
- [ ] Isolated compromised workloads and checked lateral movement paths.
- [ ] Verified DNS, IPv4/IPv6, origin, proxies, and secondary endpoints leave no bypass.
- [ ] Preserved logs, audits, monitoring, and investigative capability.
- [ ] Notified owner, approver, incident commander, and dependent parties.
- [ ] Verification confirmed dangerous access paths are blocked.
- [ ] Established clear remediation plan, recovery conditions, and rollback.
- [ ] Post-containment monitoring watches for resource recreation or redirection behavior.

## Conclusion

Disabling an exposed surface is a containment measure aimed at rapidly cutting a risky access path. Accurately verify assets and scope, choose proportional actions, preserve evidence, coordinate with owners, and test all equivalent access paths. Once containment is effective, proceed to fix root causes and restore only after verifying safety. This approach limits incident impact while preserving investigative capability and operational control.

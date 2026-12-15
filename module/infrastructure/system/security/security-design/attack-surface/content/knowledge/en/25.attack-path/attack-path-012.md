# Path mitigation

## Learning Objectives

After this lesson, you will be able to:

- Explain path mitigation and distinguish mitigating an attack path from fixing a single vulnerability.
- Analyze attack graphs to identify nodes, edges, preconditions, targets, and alternative routes.
- Prioritize breakpoints capable of severing multiple paths or reducing privileges and blast radius.
- Select appropriate preventive, containment, detective, response, and resilience controls.
- Apply least privilege, segmentation, egress control, isolation, and data protection to constrain attacker movement.
- Design compensating controls when root causes cannot yet be fixed.
- Evaluate residual risk, control dependencies, and common-mode failures.
- Plan rollouts, test effectiveness, and monitor control drift.
- Measure reductions in exposure, reachability, privilege, and detection time.
- Maintain mitigations throughout the system lifecycle and update them when attack paths change.

## 1. What is path mitigation?

**Path mitigation** is the set of measures that reduces an attacker's ability to progress from a starting point to a target along an attack path. Measures may eliminate a weakness, block a transition, narrow permissions, isolate assets, improve detection, or lower consequences if a step still occurs.

An attack path typically spans multiple assets and trust boundaries. Consequently, mitigation must address the entire chain. For instance, if a public endpoint can invoke an internal service using an overly broad workload identity, patching the endpoint alone may not suffice if another route exists or credentials were already exposed. You may simultaneously need to restrict destinations, block egress, narrow the identity, enforce authorization at the target service, and monitor storage access.

Path mitigation belongs to the **attack path** domain because the goal is to reduce the feasibility of completing the attack path and its ultimate impact. A measure is considered effective when it changes the actual conditions of the path, is verified, and remains enforced after system changes.

### 1.1. Mitigation vs. remediation

- **Remediation:** eliminating the root cause or fixing a weakness, such as upgrading a vulnerable library or fixing authorization logic.
- **Mitigation:** reducing exploitability or impact while the root cause is not yet fully resolved, such as restricting network routes or disabling a feature.
- **Containment:** limiting blast radius when signs of compromise already exist.
- **Detection:** spotting behaviors or conditions indicating a path is being exercised.
- **Recovery:** returning systems to a trusted state after an incident.

Remediation is typically the long-term objective. Mitigation can serve as a temporary step, an added defensive layer, or a durable control reducing blast radius.

### 1.2. Mitigation is not just adding a security product

A firewall, WAF, EDR, CSPM, or SIEM is useful only when configured specifically for the edges requiring protection. Path mitigation starts by understanding which conditions an attacker needs, selecting controls that alter those conditions, and verifying the outcome.

### 1.3. Goals of mitigation

- Make entry points harder to reach or less functional.
- Prevent transitions across trust boundaries.
- Reduce privileges of principals or workloads.
- Protect targets even when earlier steps are bypassed.
- Detect paths earlier and respond faster.
- Shrink the number of assets, tenants, and data reachable.
- Sustain controls as configurations, identities, and deployments evolve.

## 2. From attack path to mitigation plan

Before choosing measures, establish a clear enough model of the path to know what must change.

### 2.1. Components to describe

- Entry conditions and attacker capabilities.
- Weakness, asset, and principal nodes.
- Edges/transitions between nodes.
- Trust boundaries and privilege changes at each step.
- Preconditions that must hold simultaneously.
- Target, data classification, and business impact.
- Current controls and evidence of effectiveness.
- Alternative paths and shared dependencies.
- Owner, remediation deadline, and residual risk.

### 2.2. Attack path pattern

~~~text
External request
      |
      v
Public application
      |
      | weak input restriction
      v
Internal service
      |
      | broad workload identity
      v
Sensitive data store
      |
      v
Data disclosure
~~~

Mitigations can be placed at the public application, network boundary, service identity, data store, or monitoring. Do not assume there is only one place to fix.

### 2.3. Defining scope

Explicitly record environment, tenant, region, version, route, principal, and resource. A mitigation applied in staging does not prove production is protected. A rule for one subnet does not automatically protect workloads in other subnets or accounts.

### 2.4. Baseline before changing

Save pre-mitigation configurations, permissions, routes, test results, telemetry, and graphs. Baselines help verify what changed and detect if controls are rolled back or drift.

## 3. Classification of mitigation controls

A strong plan combines multiple control types.

| Control type | Purpose | Examples |
|---|---|---|
| Preventive | Prevent an attack step from occurring | Authorization, validation, segmentation |
| Containment | Limit scope during compromise | Isolate workload, revoke tokens |
| Detective | Detect anomalous transitions | Identity/network/data access alerts |
| Response | Halt paths and handle fallout | Disable routes, quarantine data |
| Recovery/resilience | Restore trusted state | Rebuild, restore, rotate secrets |
| Governance | Sustain controls over time | Owners, approvals, expiries, reviews |

### 3.1. Preventive controls

These are typically prioritized because they stop the attacker from taking the next step. Place controls at the right boundaries and verify fail-closed behavior.

### 3.2. Detective controls

Detection cannot block every initial step, yet shortens dwell time. Ensure telemetry is sufficient to correlate actor, workload, request, resource, and outcome.

### 3.3. Containment and response

Once a path begins, organizations must be able to isolate assets, revoke credentials, block egress, and preserve evidence. Prepare these actions beforehand with clear runbooks and operational authorities.

### 3.4. Resilience

Resilience preserves service continuity and enables recovery after a control is bypassed. Backups, immutable artifacts, restore tests, and credential rotation belong to resilience—they do not replace prevention.

## 4. Identifying breakpoints and cut sets

A breakpoint is a node or edge that, once controlled, stops the path from reaching the target under modeled conditions. A cut set is a collection of controls or edges whose removal severs the paths under consideration.

### 4.1. Single breakpoints

If every path to a target passes through one service identity, narrowing that identity's permissions can mitigate multiple paths simultaneously. Still, verify that no alternative identities or routes exist.

### 4.2. Multiple breakpoints

A chain may contain multiple OR branches. For example, a target may be reachable via an API, queue worker, or admin tool. This requires multiple breakpoints or a control placed at the destination protecting all incoming paths.

### 4.3. Selecting breakpoints

Evaluate:

- Number of affected paths.
- Control certainty.
- Ease of deployment and rollback.
- Business impact.
- Dependencies and common-mode failures.
- Verifiability.
- Residual risk after application.

### 4.4. Do not pick only the easiest fix

A simple rule may have low friction yet barely lower risk if attackers have alternative routes. Prioritize controls that shrink reachability or privileges to the target, even when cross-team coordination is required.

## 5. Risk-based mitigation prioritization

Not all paths require the same speed and investment.

### 5.1. Prioritization factors

- Whether the entry has public exposure or requires a valid account.
- Whether exploits or abuse have been observed.
- How many preconditions must exist simultaneously.
- What privileges the principal gains after each transition.
- How critical the target's data or capability is.
- How many tenants, accounts, and regions are affected.
- Whether existing controls have operational evidence.
- Whether alternative paths or common-mode dependencies exist.
- Time needed to deploy mitigations and fix root causes.

### 5.2. Reference priority table

| Level | Situation | Handling direction |
|---|---|---|
| Urgent | Path can reach control plane or sensitive data with active exploitation | Isolate/block immediately, revoke credentials, incident response |
| High | Public entry, broad privileges, and critical target | Short-term mitigation, explicit owner and deadline |
| Medium | Path requires multiple conditions or has reliable controls | Strengthen controls, schedule remediation, and monitor |
| Monitor | Path unproven or target has low exposure | Gather evidence, resolve uncertainty, and re-review |

This table is guidance. Organizational risk policies, legal obligations, and incident evidence determine exact SLAs.

### 5.3. Do not mechanically add scores

Do not sum CVSS scores of multiple weaknesses into a single path score. Use CVSS, EPSS, KEV, exposure, and business impact as input signals, then describe causality and assumptions.

### 5.4. Owners and deadlines

Every mitigation requires an owner authorized to change the control, a risk owner accepting residual risk, and a deadline. When multiple teams own nodes/edges, assign an end-to-end coordinator.

## 6. Reducing entry point exposure

Lowering an attacker's ability to reach a path is a key breakpoint.

### 6.1. Shrinking the public surface

- Disable unnecessary routes, ports, listeners, and features.
- Place management endpoints behind private gateways or trusted access paths.
- Restrict allowed methods, content types, and operations.
- Enforce strong authentication on APIs and webhooks.
- Remove debug endpoints and test interfaces from production.
- Minimize information disclosed in errors and banners.

### 6.2. Input controls

Enforce server-side schema validation, allowlists, canonicalization, and business validation. Set appropriate size, depth, timeout, and rate limits. Validate data at sinks in context; gateway validation does not replace consumer validation.

### 6.3. Abuse protection

Rate-limit by principal, tenant, action, and resource. Use quotas, concurrency limits, and idempotency for batches or side-effecting operations. Avoid relying solely on IP if many users share proxies.

### 6.4. When an entry point cannot be shut down

Constrain routes by network, identity, scope, feature flags, and timeframes. Add alerts for anomalous usage and plan deprecation once the feature is no longer needed.

## 7. Identity and least privilege

Reducing effective privileges typically lowers a path's impact substantially.

### 7.1. Dedicated workload identities

Separate identities by service, environment, and job type. Never share administrator credentials or catch-all roles across workloads.

### 7.2. Resource- and action-level scoping

Separate read, write, export, decrypt, assume-role, and administer permissions. Apply resource-level policies, tenant scopes, and environment conditions.

### 7.3. Token lifetime and audience

Use short-lived tokens, specific audiences, and verified issuers. Never forward raw tokens to every downstream service. When delegated access is needed, constrain scope and preserve actor context.

### 7.4. Credential hygiene

Never store secrets in source code, logs, images, environments, or temporary files outside policy. Use secret managers, rotation, and revocation. When credential exposure is suspected, identify all affected consumers and sessions.

### 7.5. Revalidating at the destination

The destination must check principal, action, and resource. Do not blindly trust that the source already authorized the request. Policies may change between job submission and worker execution.

## 8. Segmentation and egress control

Network controls can sever edges among public, application, data, and management zones.

### 8.1. Functional segmentation

Separate ingress, application, data, build, management, and integration zones. Open only required connections by source, destination, protocol, and port.

### 8.2. Egress allowlists

Restrict outbound destinations per service. Block metadata endpoints, control planes, or unnecessary private ranges. Inspect DNS, redirects, proxies, and alternate interfaces.

### 8.3. East-west policies

Service-to-service traffic requires authentication and authorization, even inside a cluster/VPC. Use mTLS or workload identities where appropriate and enforce policies per workload.

### 8.4. Private endpoints

Use private endpoints/private links when they lower exposure and ownership is clear. Check routes, DNS, and resource policies so no unintended broad access path is introduced.

### 8.5. Verifying alternative routes

After adding firewall or egress rules, check proxies, NATs, peering, service meshes, legacy subnets, and secondary interfaces. A rule blocking one route does not prove the entire path is severed.

## 9. Protecting data flows and trust boundaries

Data can continue traveling through multiple services even after an entry point is hardened.

### 9.1. Preserving provenance

Record source, producer identity, event ID, tenant context, schema version, and transformations. Critical metadata must be generated by trusted components or integrity-protected.

### 9.2. Authorization across boundaries

Enforce authorization at source and destination. Do not let intermediate services exercise broad permissions on behalf of callers. Verify tenant context via server-side identity or mapping.

### 9.3. Data minimization

Transmit only necessary fields. Mask/tokenize data when destinations do not require raw values. Do not export full records merely because an endpoint supports it.

### 9.4. Integrity and replay protection

Use signatures/MACs or appropriate integrity mechanisms. Apply event IDs, nonces, timestamps, and idempotency to curb replay and duplicates. Do not assume broker delivery guarantees ensure end-to-end exactly-once semantics.

### 9.5. Protecting sinks

Parameterized queries, path containment, output encoding, SSRF egress policies, and parser isolation must sit where data is consumed. Do not assume passing through a gateway suffices.

## 10. Isolating workloads and reducing blast radius

When one node is compromised, isolation prevents the attacker from using that workload as a springboard.

### 10.1. Runtime isolation

- Run as non-root when appropriate.
- Cap CPU, memory, processes, and filesystem access.
- Drop unnecessary capabilities.
- Avoid privileged mode and host sockets.
- Run verified images/artifacts.
- Isolate workers processing untrusted inputs from high-privilege services.

### 10.2. Network isolation

Restrict workloads to connecting only to required downstream targets. Prevent parsers or import workers from reaching management networks unnecessarily.

### 10.3. Data isolation

Isolate tenants, storage prefixes, keys, and access policies. Avoid shared worker identities able to read all tenants. Inspect caches, temporary files, and backups as well.

### 10.4. Failure domains

A single compromised workload or control plane should not impact the entire cluster/account. Separate admin planes, signing keys, backups, and recovery credentials across failure domains.

## 11. Protecting control planes and cloud permissions

Control planes typically hold power to alter resources, identities, and network policies.

### 11.1. Management access

Place management APIs behind private access paths, MFA/step-up, and dedicated roles. Disable unneeded management routes and restrict allowed sources.

### 11.2. Cloud roles

Narrow permissions by resource, action, and condition. Avoid wildcard resources/actions without approved justification. Separate read, write, deploy, and security administration roles.

### 11.3. Trust relationships

Inspect role assumptions, federation, service principals, and cross-account trusts. Restrict subject, audience, external ID, or platform-appropriate conditions.

### 11.4. Change protection

Changes to IAM, networks, keys, and policies require approvals, auditing, and drift detection. Use policy-as-code and protected deployment pipelines where appropriate.

### 11.5. Emergency access

Break-glass requires separate identities, MFA, expiration, narrow scope, alerts, and post-use reviews. Never let emergency roles turn into everyday operational credentials.

## 12. Protecting secrets, keys, and sessions

Secrets are often the links allowing attackers to pivot from one asset to another identity.

### 12.1. Secret storage

Use appropriate secret managers or KMS. Restrict who can read secrets and from which workloads. Never put secrets into images, repositories, tickets, or logs.

### 12.2. Key separation

Separate keys by environment, tenant, and purpose when appropriate. Restrict decrypt permissions and audit decrypt events. Signing keys or roots of trust require dedicated failure domains.

### 12.3. Rotation and revocation

Maintain key/token rotation procedures and consumer inventories. Revoke affected old tokens, sessions, and credentials. Verify caches or replicas no longer accept revoked credentials.

### 12.4. Session protection

MFA, session lifetimes, reauthentication, and device/context signals reduce stolen session risks. Do not allow admin sessions to persist longer than needed.

### 12.5. Credential exposure response

When a secret leaks, determine scope, principals, permissions, and exposure window. Rotate/revoke before merely deleting files or logs containing the secret.

## 13. Mitigation for vulnerability and dependency chains

An attack path can begin at a vulnerable component and move to other privileges or assets.

### 13.1. Patching and upgrading

Prioritize patched versions, rebuild artifacts, and redeploy. Verify running image digests or packages have actually been replaced.

### 13.2. Temporary mitigations

If patching isn't immediately possible, disable features, constrain inputs, restrict routes, isolate processes, or block network paths. Document what the mitigation covers and what remains exposed.

### 13.3. Dependency isolation

Isolate vulnerable parsers, plugins, or native components into minimally privileged workers. Restrict files, networks, and secrets accessible to the process.

### 13.4. Vulnerability intelligence

Track CVEs, vendor advisories, KEVs, and exploit evidence. When exploit status changes, re-evaluate paths and deadlines. Do not rely solely on a node's CVSS score.

### 13.5. Verifying runtime

Scanning source code or build artifacts is insufficient. Reconcile digests and runtime inventories to verify deployments actually run the fixed release.

## 14. Detective controls and correlation

Detection must recognize when multiple individual events are forming a chain.

### 14.1. Minimum telemetry

- Actor and workload identities.
- Request, trace, job, and correlation IDs.
- Source/destination assets.
- Action, resource, tenant, and result.
- Network egress and DNS destinations.
- Token exchanges, role assumptions, and secret accesses.
- Data exports, decryptions, and permission changes.
- Configuration changes and control decisions.

### 14.2. Behavioral baselines

Establish baselines by service, principal, tenant, and time. A service that normally reads one bucket suddenly accessing many buckets can signal an advancing chain.

### 14.3. Transition-based alerts

Alert on privilege changes, network pivots, cross-tenant accesses, unusual data exports, or sequences of denied requests followed by a success. Correlate events across services instead of alerting solely on individual events.

### 14.4. Detection does not replace prevention

Good alerts help catch issues early, yet do not guarantee preventing side effects. For dangerous actions, pair with preventive controls and fail-closed behavior.

## 15. Containment and response readiness

Mitigations must prepare ways to halt chains if prevention fails.

### 15.1. Containment actions

- Disable routes or features.
- Revoke tokens, sessions, and workload credentials.
- Block egress or isolate workloads.
- Disable queue consumers or pause jobs.
- Quarantine files, messages, or datasets.
- Narrow IAM/resource policies.
- Disable trust relationships or integrations.

### 15.2. Authority and approvals

Define who holds authority to execute each action, emergency conditions, and auditing. Do not force incident responders to wait days to revoke a compromised credential.

### 15.3. Evidence preservation

Preserve logs, traces, snapshots, image digests, policy versions, and audit trails. Never purge queues or artifacts before capturing necessary evidence.

### 15.4. Recovery

Rebuild from trusted sources, rotate credentials, restore data, verify policies, and check alternative paths. Reopen routes only after controls are tested.

## 16. Compensating controls and residual risk

When root causes cannot be fixed immediately, compensating controls temporarily reduce risk.

### 16.1. Requirements for compensating controls

- Reduce a specific precondition or edge.
- Backed by evidence showing the control works.
- Have an operational owner and monitoring.
- Do not share the same failure mode as the missing control.
- Have explicit scope, environment, and expiration.
- Paired with a long-term remediation plan.

### 16.2. Example

If a vulnerable parser cannot yet be upgraded, you can temporarily disable unneeded formats, restrict uploaders, quarantine files, run the parser in a sandbox with no egress, and cap CPU/memory. These measures reduce likelihood and impact without eliminating the bug inside the parser.

### 16.3. Exceptions

Exceptions require a risk owner, approver, rationale, evidence, compensating controls, expiration, and review date. An exception for one service or image digest does not automatically apply to all deployments.

### 16.4. Residual risk

Clearly record which paths remain feasible, which conditions persist, remaining impact, and when to re-evaluate. Never mark risk closed merely because a new control was turned on.

## 17. Control dependencies and common-mode failures

Multiple mitigation layers may rely on the same underlying platform. If the shared dependency fails, multiple controls can lose effectiveness at once.

### 17.1. Common-mode examples

- Gateway and application both trust a compromised identity provider.
- Firewall and service mesh policies depend on one control plane.
- Multiple workloads share one service account.
- Logs and alerts depend on a single pipeline with edit/delete permissions.
- Multiple regions share signing keys or recovery credentials.

### 17.2. Evaluating independence

Determine failure domains, administrative privileges, and evidence sources for each control. Place independent controls at critical boundaries where appropriate.

### 17.3. Fallback behavior

Define behavior when policy services, identity providers, or logging pipelines are unavailable. For privileged actions or sensitive data, prefer failing closed or holding pending rather than allowing by default.

### 17.4. Checking control drift

Monitor changes to rules, roles, exceptions, routes, and feature flags. Periodically verify mitigations have not been disabled by out-of-band changes.

## 18. Rollout and change management

Mitigations can cause disruptions if dependencies and legitimate traffic are not assessed.

### 18.1. Planning rollouts

- Identify owners and service consumers.
- Record baseline and expected behavior.
- Choose test environments and canary scopes.
- Define success/failure metrics.
- Prepare rollback plans and incident contacts.
- Choose timing and change windows.

### 18.2. Canary and staged rollouts

Roll out controls to small cohorts when feasible. Watch denied requests, error rates, latency, and business workflows. Expand once results are clean.

### 18.3. Controlled rollback

Rollbacks must not inadvertently reopen attack paths. If a temporary rollback is needed, constrain duration, scope, and compensating controls, with approval and alerting.

### 18.4. Change records

Record control version, policy diff, approver, timestamp, test results, and affected assets. Link changes to chain IDs to support retesting.

## 19. Measuring mitigation effectiveness

A configured control does not mean the path has been reduced.

### 19.1. Technical metrics

- Number of paths still reachable to targets.
- Number of edges severed or constrained.
- Number of broad-privilege principals narrowed.
- Number of unnecessary routes/ports/destinations closed.
- Number of assets and tenants in the blast radius.
- Coverage of logs, traces, and alerts.
- Time to detect and revoke credentials.
- Percentage of workloads running patched artifacts.

### 19.2. Operational metrics

- Time from finding to mitigation.
- Time from mitigation to remediation.
- Active exceptions and overdue exceptions.
- Percentage of mitigations retested on schedule.
- Number of control drifts or rollbacks.
- Impact on availability and business errors.

### 19.3. Evidence-based closure

Close mitigation tasks only with appropriate test results, policy/configuration evidence, runtime verification, and owner confirmation. A merged PR or created rule is not enough to prove a control is effective.

### 19.4. Reassessing over time

Reassess when assets, identities, routes, data flows, vulnerability intelligence, or the threat landscape change. Attack graphs must reflect current state.

## 20. Scoped testing of path mitigations

Testing must define chain, breakpoint, assets, identities, environments, targets, and impact limits. Use test accounts/resources; do not move laterally or access real data outside approved scope.

| Category | Case to verify | Expected result |
|---|---|---|
| Entry | Calling restricted route from out-of-scope source | Denied |
| Identity | Workload uses token with wrong audience | Destination rejects |
| Privilege | Service account has only required scope | Cannot access out-of-scope resources |
| Network | Egress to unauthorized destination | Blocked and logged |
| Segmentation | Workload tries connecting to another zone | Only allowed flows work |
| Data | Tenant context altered through intermediary | Destination rejects |
| Parser | Malformed test input | Sandbox/limits preserve safety |
| Secret | Test credential revoked | Consumer no longer accepts it |
| Alternative path | Calling via alias, proxy, or legacy route | Control not bypassed |
| Detection | Generating synthetic test event sequence | Alerts/correlation fire |
| Containment | Isolating test workload | Out-of-scope connections blocked |
| Recovery | Deploying patched artifact | Runtime digest verified |
| Drift | Changing policy outside baseline | Drift detection alerts |
| Availability | Control enabled in canary | Legitimate business flows succeed |

### 20.1. Retesting after remediation

- Verify the original path is no longer reachable.
- Search for alternative paths and shared credentials.
- Verify target policies retain no excess permissions.
- Check logs/alerts and response actions.
- Verify mitigations exist in all relevant environments.
- Record residual risk and next review date.

### 20.2. When is retesting needed?

When changing routes, roles, service accounts, networks, parsers, dependencies, storage policies, gateways, feature flags, cloud accounts, tenant models, or incident response workflows.

## 21. Example: mitigating a chain from public API to storage

An application provides a URL-fetch feature. The workload has permission to read object storage to retrieve internal documents.

### 21.1. Initial path

~~~text
Public API
   |
   v
URL fetch without destination limits
   |
   v
Internal metadata/network
   |
   v
Workload credential
   |
   v
Overly broad IAM role
   |
   v
Sensitive storage
~~~

### 21.2. Layered mitigations

1. Allowlist destination, scheme, and port; inspect redirects and DNS resolution.
2. Block workload access to the metadata endpoint if unneeded.
3. Issue a dedicated workload identity with narrow scope.
4. Restrict IAM by bucket, prefix, and action.
5. Separate sensitive storage from the application's network zone.
6. Enforce authorization at the storage/data service.
7. Correlate API requests, egress, identity, and data access.
8. Alert when workloads access destinations or objects outside baseline.

### 21.3. Verification

Use test destinations and test identities. Verify the endpoint does not fetch hosts outside the allowlist, the workload cannot reach metadata outside policy, the role cannot read out-of-scope objects, and storage audits log the correct principal. Check that proxies or alternative workers do not create another path.

### 21.4. Residual risk

If the application must still fetch external content, risks from DNS rebinding, redirects, or parsers still require ongoing monitoring. Mitigations reduce the modeled path yet do not prove every URL or parser bug is safe.

## 22. Common mistakes

- **Fixing only the first node:** attackers can use alternative routes or credentials.
- **Adding only a WAF:** does not address broad permissions or downstream network pivots.
- **Adding only a firewall:** does not stop confused deputies or broken in-service authorization.
- **Sharing one service account:** one compromised workload affects multiple systems.
- **Failing to verify alternative paths:** paths survive via proxies, legacy APIs, or queues.
- **Treating mitigation as remediation:** root causes and vulnerabilities may remain.
- **No expirations on temporary controls:** exceptions and emergency rules persist indefinitely.
- **Not measuring effectiveness:** unknown whether reachability or blast radius decreased.
- **Relying on configs without testing:** policies may not be enforced at runtime.
- **Ignoring common-mode failures:** multiple control layers may depend on one identity/control plane.
- **Failing to keep evidence:** hard to prove mitigation effectiveness or investigate incidents.
- **Rollbacks reopening paths:** operational changes can accidentally restore attack paths.
- **Not updating attack graphs:** assessments rapidly go stale.
- **Closing tasks on PR merge:** production artifacts or workloads may still run old builds.

## 23. Path mitigation review checklist

- [ ] Attack paths clearly record entry, nodes, edges, preconditions, target, and impact.
- [ ] Evidence and confidence are documented for every edge.
- [ ] Alternative paths and AND/OR conditions have been considered.
- [ ] Breakpoints are selected based on path coverage and blast radius.
- [ ] Mitigations are classified as preventive, detective, containment, response, or resilience.
- [ ] Entry points are constrained by route, method, identity, and rate.
- [ ] Workload identities, token scopes, audiences, and lifetimes are restricted.
- [ ] Authorization checks action/resource/tenant at destinations.
- [ ] Network segmentation and egress allowlists are verified.
- [ ] Parsers, workers, and workloads are isolated with resource limits.
- [ ] Secrets, keys, sessions, and credentials have rotation/revocation plans.
- [ ] Data flows have provenance, minimization, encryption, and integrity.
- [ ] Backups, caches, queues, and temporary copies are protected.
- [ ] Control dependencies and common-mode failures are evaluated.
- [ ] Compensating controls have owners, evidence, scopes, and expiries.
- [ ] Residual risk is documented and accepted by the risk owner.
- [ ] Rollouts include canaries, metrics, rollbacks, and change records.
- [ ] Detection correlates identity, network, requests, and data access.
- [ ] Runbooks cover revoke, isolate, block, preserve evidence, and recover.
- [ ] Breakpoints and alternative paths are tested within approved scope.
- [ ] Runtime artifacts/configurations are verified post-remediation.
- [ ] Mitigations are retested after changes and on schedule.
- [ ] Attack graphs, owners, deadlines, and evidence are updated.

## Conclusion

Path mitigation reduces an attacker's ability to complete an attack path by severing transitions, narrowing permissions, isolating assets, protecting targets, and improving detection/response. Control selection must rest on attack graphs, preconditions, alternative paths, blast radius, and evidence rather than individual finding severity alone. Temporary mitigations require owners, scopes, compensating controls, and expiries; long-term remediation must be tracked until runtime artifacts and configurations are actually updated. Post-rollout, test breakpoints, search for alternative paths, measure residual risk, and monitor drift to ensure paths stay controlled as systems change.

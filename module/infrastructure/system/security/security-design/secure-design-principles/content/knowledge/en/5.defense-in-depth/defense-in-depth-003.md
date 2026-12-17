# Coordinating Different Control Types in Defense in Depth

## 1. Why Coordinate Multiple Control Types?

In **secure design**, a single protection measure can be bypassed, misconfigured, fail, or work as intended yet still leave risks uncovered. **Defense in depth** organizes multiple security controls at different points to reduce the likelihood of a successful attack, increase detection capability, shorten response time, and limit damage when an incident occurs.

For example, a system whose API gateway enforces rate limiting is not thereby safe against an authenticated user accessing another company's invoices. Protecting data requires combining **object-level authorization checks**, **permission limits at the database**, **access behavior monitoring**, and **permission revocation procedures**. Each control addresses a different part of the risk chain.

In the **Defense in depth** chapter of the **Secure Design Principles** module, coordinating different control types means selecting and structuring measures by **function**, **enforcement point**, **trust boundary**, and **failure mode**. This connects directly to:

- **Least privilege:** grant only necessary permissions to users, services, and tasks, reducing impact if one layer is compromised.
- **Secure by default:** deny unpermitted operations by default; incomplete configurations must not automatically broaden permissions.
- **Fail securely:** failures in authentication, authorization, or policy services must not turn into allow decisions.
- **Minimize attack surface:** remove unnecessary ports, endpoints, identities, and features to reduce what needs protecting.

The goal of this lesson is to understand **why complementary controls must be chosen**, design them onto a concrete architecture, and verify effectiveness using both normal scenarios and scenarios where one defense layer fails.

## 2. Two Control Classification Axes to Understand

**Control types** can be classified by *function* or by *implementation method*. These are two distinct axes; a single control may belong to multiple groups.

### 2.1. Classification by Function in the Incident Lifecycle

| Function | Purpose | Example | Key Limitations |
|---|---|---|---|
| **Preventive** | Stop unauthorized actions or reduce exploitation opportunities | Object-level authorization, IAM restrictions, blocking public access, segmentation | Cannot stop every attack technique or every misconfiguration |
| **Detective** | Identify suspicious behavior or state for investigation | Audit logs, bulk download detection, configuration drift checks | Useful only if the right events are collected and someone or a system acts on them |
| **Responsive/Corrective** | Stop an ongoing attack and address the root cause | Token revocation, workload isolation, key disabling, policy fixes | Wrong response decisions can disrupt the system; requires permission controls and testing |
| **Recovery** | Restore functionality, integrity, and data after an incident | Suitable immutable backups, restore drills, rebuilding from trusted sources | Backups cannot recover data already stolen; untested restores may fail |

A single control sometimes plays multiple roles. For instance, a system detecting an account sending excessive requests may temporarily block it automatically: **detection** is the anomaly signal, while **response** is the blocking decision. During analysis, separate the two steps to verify whether each works.

### 2.2. Classification by Enforcement Method

| Group | Characteristics | Examples in Secure Design |
|---|---|---|
| **Technical** | Policies, code, configurations, and tools acting directly on the system | API authorization, database row-level security, IAM, TLS, telemetry, secret managers |
| **Administrative/Procedural** | Rules defining responsibilities, decision-making, and operations | Permission approvals, threat modeling, configuration reviews, response drills, change management |
| **Physical** | Protecting people and assets in physical environments | Server room access control, device locks, managing physical access to sensitive areas |

**Do not conflate the two axes.** A technical control can be both preventive and detective; an administrative process can support prevention or recovery; a physical control can prevent access and provide detection signals.

In a pure cloud service, physical controls may be handled by the provider under the shared responsibility model. That does not remove the application team's responsibility for logical access permissions, data configurations, and recoverability under their management.

## 3. How "Multiple Layers" Differs from "Multiple Security Products"

Counting tools or rules does not reflect defensive depth. Two measures with the same failure point can still be neutralized simultaneously.

**Example lacking diversity:** placing two WAFs sharing the same ruleset in front of an API. If the flaw is a missing permission check on invoices and the access request is syntactically valid, both WAFs may let it through. Those two tools may help against malicious payloads, but do not create an object-level authorization layer.

**Better complementary example:** the API gateway inspects traffic and limits request rates; the application checks permissions per resource; the data-querying identity is tenant-scoped; auditing detects anomalous access patterns; operations can revoke sessions and isolate actors. These controls block or handle **different steps** in the attack chain.

To evaluate a combination, ask:

1. **Which threat** does each control mitigate?
2. **Where is the control located** relative to trust boundaries and assets to protect?
3. **Which part of an incident** does it prevent, detect, respond to, or recover from?
4. If that control **is disabled, misconfigured, or bypassed**, what other measure remains effective?
5. Do the controls depend on **the same identity, policy, secret store, log channel, or configuration mechanism**?
6. **Can actual behavior** of each layer and of the whole combination be tested?

Not every threat necessarily requires all four functions. Quantity and independence must be proportional to **risk level**, operational capacity, and cost. Nevertheless, an approach relying solely on prevention without detection or failure handling typically leaves major gaps for sensitive data.

## 4. Starting from Attack Paths and Trust Boundaries

Suppose an invoice management system serves multiple enterprises (*tenants*). A user in tenant A logs in and tries to read an invoice of tenant B by altering the identifier in the URL.

**Assets:** invoice contents, user identities, administrative privileges, contact information, and payment data.

**Assumed attack path:** untrusted client → public API → processing service → database. The attacker may already hold a valid login session. Therefore, merely checking token existence is insufficient.

~~~mermaid
flowchart LR
    U["Client / Low-Trust Network"] --> G["Gateway: TLS, Rate Limit, Request Filtering"]
    G --> A["API: Authentication and Object-Level Authorization"]
    A --> D["Data: Tenant Scope and DB Permissions"]
    A --> E["Audit Event"]
    D --> E
    E --> M["Monitoring: Detect Anomalous Access"]
    M --> R["Response: Revoke Session, Investigate, and Isolate"]
    D --> B["Backup and Restore Capability"]
~~~

In the diagram, the **audit → monitoring → response** flow helps detect and contain incidents; the **backup** branch serves scenarios of data loss or corruption. Neither **replaces** permission checks on the API read path.

A layered diagram is only useful when it identifies enforcement points and assets. Clearly mark the following boundaries in the design:

- **Client → gateway/API:** the client controls URL, body, and headers, and may send invalid tokens.
- **Gateway → application:** identity headers are only trusted if the gateway has verification and anti-spoofing mechanisms, and the application verifies origin/format appropriately.
- **Application → data store:** the application may have business bugs or be compromised; the DB identity must have its own permission scope.
- **Service → logging/monitoring system:** events must be transmitted securely, protected against unauthorized modification/deletion, and limit sensitive data.
- **Operations → production system:** permissions to modify policies, query data, and revoke sessions must be provisioned, authenticated, approved, and audited appropriately.

## 5. Designing a Control Combination by Role

### 5.1. Preventive Layer: Block the Right Actions and Limit Impact

Against cross-tenant invoice reading:

1. **Gateway:** validate input conditions, enforce TLS for protected transport, rate-limit, and expose only required routes.
2. **API:** authenticate callers and check **per-invoice permissions** on every request based on verified identity/context.
3. **Data layer:** scope queries by tenant, apply appropriate DB permissions; row-level security may be used if supported by the design and database.
4. **IAM:** application identities must not hold admin permissions or access every data store unnecessarily.
5. **Default configuration:** missing policies or authorization check failures must deny sensitive operations; admin APIs must not be public by default.

These measures differ in scope: the gateway reduces traffic/common attacks; the API enforces **business permission decisions**; the data layer limits consequences when application logic fails; IAM reduces the blast radius of a compromised service identity.

### 5.2. Detective Layer: Spot What Prevention Misses

Significant events may include: repeated denied accesses to IDs of other tenants, abnormal spikes in authorization errors, bulk data export queries, IAM policy changes, or a workload starting to access unusual resources.

Good monitoring needs:

- **Signal sources**: application audits, access logs, IAM events, critical queries, or relevant telemetry.
- **Context**: verified identity, action, resource type, tenant, and result, with masking or avoiding excessive collection of secrets and private data.
- **Detection rules**: testable alert conditions, avoiding reliance purely on request counts while ignoring business impact.
- **Alert recipients (human or automated)**: defined escalation path, priority, and response actions.

**Having logs does not mean having detection.** If events are dropped, sent to the wrong store, lack alerts, or have no one acting on them, this layer barely reduces attacker dwell time.

### 5.3. Responsive Layer: Limit Damage When Signals Appear

When confirming a user or service identity is being abused, you can:

- Revoke compromised sessions, tokens, or credentials; rotate keys per procedure.
- Temporarily suspend access for the specific identity, isolate the workload, and block related network paths.
- Update policies to block dangerous operations, record and preserve forensic evidence.
- Inspect affected data and fix the root cause in the application.

Permissions to execute response actions must also follow **least privilege**. An alerting account should not automatically have permission to delete production data. If automatically locking accounts, account for false positives and restoring legitimate operations.

### 5.4. Recovery Layer: Return to a Trusted State

In scenarios where data is tampered with, deleted, or encrypted by malware, backups or system rebuild capabilities are needed:

- Backups sufficiently independent from production identities that could be compromised.
- Retention policies and restricted delete permissions; immutability capabilities can be used per requirements and platform.
- Periodic testing of **actual restoration**, data integrity, and recovery time.
- Business-aligned Recovery Point Objective (**RPO**) and Recovery Time Objective (**RTO**) definitions.

Backups **cannot recover data that was already stolen**. They are especially critical for availability and integrity, so they must be matched to the exact risks they address.

## 6. Detailed Example: Handling an Invoice Read Request

### 6.1. Linking Risks, Requirements, and Controls

| ID | Risk / Requirement | Primary Control | Complementary Control | Verification Method |
|---|---|---|---|---|
| R1 | User in tenant A must not read tenant B's invoice | Object-level permission check at API | Tenant-filtered queries, DB permission limits | Cross-tenant tests across every endpoint and export flow |
| R2 | Authorization service failure must not auto-allow access | Deny by default, explicit timeout handling | Data-layer permission limits, policy error alerts | Fault injection, verify no side effects |
| R3 | Sequential ID abuse or bulk data scraping must be detectable | Audit read/denied actions | Threshold and access-pattern monitoring, rate limiting | Generate simulated request sequence and verify alerts |
| R4 | Compromised identity must have impact-reduction options | Revoke sessions/permissions, isolate if needed | Reasonable session lifetime, least privilege | Revocation drills, verify old permissions are denied |
| R5 | Unauthorized deletion/tampering of invoices must be recoverable within business targets | Backups and restore procedures | Restrict write/delete permissions, change audits | Restore drills and data reconciliation |

**R1 and R2** prioritize prevention. **R3** strengthens detection; **R4** provides a response path; **R5** protects recoverability. These requirements relate to each other but do not replace one another.

### 6.2. Pseudocode for Two Control Points at Application and Data

~~~python
def read_invoice(request, invoice_id):
    # authenticate returns principal only after verifying identity.
    principal = authenticate(request)
    if principal is None:
        return response(401)

    # Tenant scope comes from verified identity/context.
    # Repository enforces constraint on queried data.
    invoice = repository.find_one(
        invoice_id=invoice_id,
        tenant_id=principal.tenant_id,
    )
    if invoice is None:
        return response(404)

    try:
        permitted = policy.can(principal, "invoice:read", invoice)
    except PolicyUnavailable:
        # Never turn a system error into ALLOW.
        audit.policy_error(principal.id, "invoice:read")
        return response(503)

    if not permitted:
        audit.access_denied(principal.id, "invoice:read", invoice_id)
        return response(404)  # Policy to avoid leaking existence.

    audit.access_granted(principal.id, "invoice:read", invoice_id)
    return response(200, serialize_allowed_fields(invoice))
~~~

This is only **pseudocode for layer analysis**, not a complete production implementation. In a real system, verify that tenant membership is current rather than an expired stale claim; DB queries must prevent omitting constraints; audit data must exclude tokens or sensitive info; DB errors must also be handled safely. Test all read paths including APIs, batches, exports, background jobs, and storage access.

If requested permissions are checked at the API but the DB account can read all tenants, that remains a **residual risk** when the API is exploited. Depending on needs and architecture, isolation can be strengthened via DB row policies, dedicated accounts/identities, or separated data architectures. You cannot claim "two independent layers of defense" if both checks rely on the same client-forged tenant value.

### 6.3. Testing Behavior When Each Control Fails

| Test Scenario | Control Intentionally Faulted or Bypassed | What Must Remaining Controls Do? | Expected Evidence |
|---|---|---|---|
| An API endpoint forgets object-level permission check | API permission check | Data layer still scopes data by tenant if designed as an independent defense layer | Does not return other tenant's data; flaw caught via review/tests |
| Policy service unresponsive | Policy check yields no result | API denies sensitive operation; data layer does not broaden permissions | Safe error response, no unauthorized access, no side effects created |
| Valid account tries many unauthorized IDs | Account passes identity authentication | Authorization blocks; audit and alert detect abuse pattern | No content leaked; alert generated and routed properly |
| User permissions revoked between two calls | Old session or claim still exists | Policy must enforce permission freshness per design; revocation limits exposure window | Post-revocation requests denied within committed SLA |
| Service identity stolen | Identity protection layer neutralized | IAM/data/network limit scope; monitoring and response detect and isolate | Privilege escalation attempts fail; detection and revocation drill passes |

In tests that break a layer, execute them only in **authorized environments** using synthetic data. A PASS result must be based on observation, not inferred from configurations "looking right."

## 7. Coordinating Different Control Types for Other Threats

A matrix helps avoid applying the same set of tools to every risk:

| Scenario | Preventive | Detective | Responsive | Recovery / Damage Limitation |
|---|---|---|---|---|
| **Admin account compromised** | Appropriate MFA, least privilege, sensitive action restrictions | Audit privilege changes, unusual login signs | Revoke sessions, lock or reduce permissions, review changes | Restore configurations/policies from trusted source if altered |
| **Object-level authorization bug** | Per-object authorization and DB controls | Denied access logs, bulk download detection | Block behavior, fix permission checks, investigate exposure scope | Restore tampered/deleted data if any; leaked data cannot be "recalled" via backup |
| **Workload exploited** | Least-privilege workload identity, network isolation, egress limits | Process/network behavior telemetry, secret access alerts | Isolate workload, revoke credentials, patch vulnerability | Rebuild from trusted image, restore required data |
| **Ransomware or data deletion** | Restrict write/delete permissions, host access controls | Bulk deletion alerts, backup tampering or traffic anomaly alerts | Isolate affected accounts/systems | Restore from protected, tested backups; verify integrity |
| **Exposed admin interface** | Private by default, network restrictions, authN and authZ | Exposure checks, invalid access logs | Close entry path, rotate exposed credentials, fix config | Restore valid config from source of truth and re-verify |

You cannot use a PASS in one column to substitute for other columns. For example, **encryption in transit** protects data on the wire but does not replace API permission checks; a **SIEM** collects logs but does not block access on its own; **backups** do not undo secret leaks that already happened.

## 8. Independence, Shared Dependencies, and Cascading Failures

Effective defense in depth depends on multiple layers **not collapsing together from a single cause**. Analyze shared dependencies (*common-mode failures*):

| Shared Dependency | Risk | Design Improvement |
|---|---|---|
| API and database both trust client-supplied tenant ID directly | Forging one value bypasses both layers | Verify tenant from identity and check permissions at appropriate boundaries |
| Gateway and application both trust a role header settable by clients | Client forges role and passes both layers | Strip/overwrite untrusted headers; verify origin and tokens properly |
| All services share one admin IAM account | One leaked secret allows crossing many layers | Dedicated workload identities, per-service permission scopes, rotation |
| Audit logs can be deleted by the same application account | Attacker exploits and erases traces simultaneously | Forward logs to a separately managed store with tamper/delete protection |
| Backups can be deleted by the same identity writing production data | During ransomware, backups may also be lost | Separate delete permissions, retention/immutability policies, and restore drills |
| Two detection tools pull from a single telemetry source | If telemetry source drops, both go "blind" | Monitor pipeline health, consider independent event sources |
| Multiple policies pushed from one misconfigured source | Misconfiguration propagates to every layer | Policy validation, canary, review, and verified rollback capability |

**Diversity does not mean every layer must use a different technology or vendor.** What must be evaluated is: how many layers can a single bug, compromised identity, or configuration change disable? Using different tools that depend on the same secret, IAM, or configuration source rarely brings true independence.

### When One Layer Fails: Fail Securely

Specify the state when a dependency is unavailable:

- If identity cannot be verified, do not perform operations requiring identity.
- If a valid authorization decision is not received, do not default to ALLOW.
- If audits cannot be sent, define behavior per sensitivity and policy: some operations must halt, others may queue durably to write later; never silently lose traces of actions that strictly require auditing.
- If a detection tool temporarily stops, do not assume everything is normal; provide health signals and telemetry-loss monitoring.
- If recovery fails, protect remaining data copies and verify integrity before returning the system to service.

**Fail securely does not mean the entire system must always halt.** Separate sensitive functions from safe functions that can continue, and document availability trade-offs explicitly.

## 9. Organizing Design Reviews and Testing Control Combination Effectiveness

### 9.1. Practical Verification Matrix

For each significant threat or risk, the design team should document:

| Field | Sample Content |
|---|---|
| **Threat ID** | T-01: User A reads tenant B's invoice |
| **Asset / Boundary** | Invoice; client → API → DB |
| **Requirement** | Only users with valid permission on the invoice may read it |
| **Preventive Controls** | C-P1: object-level authorization; C-P2: tenant limits at data layer |
| **Detective Controls** | C-D1: audit denied accesses; C-D2: anomaly pattern detection rule |
| **Responsive Controls** | C-R1: revoke actor session/keys, alert handling runbook |
| **Recovery Controls** | C-REC1: restore if invoice deleted/tampered; never use backup to "fix" leaked data |
| **Failure Modes to Test** | Bypass middleware; policy timeout; compromised identity; log pipeline loss |
| **Evidence** | Test names, actual results, version and environment; IAM/DB review; alert drills |
| **Residual Risk** | Permissions revoked while cached token hasn't expired; must cap token TTL |

IDs in the table are illustrative, not test results from a specific system.

### 9.2. Testing Levels to Combine

1. **Architecture review:** identify assets, attack scenarios, trust boundaries, identities, enforcement points; flag controls with shared dependencies.
2. **Unit and integration tests:** verify authorization, default deny, data-layer permission limits, and error/timeout handling.
3. **End-to-end attack-flow tests:** test valid logins lacking permission, cross-tenant IDs, secondary API paths, and background jobs.
4. **Controlled fault injection:** simulate failures in the gateway, policy service, audit pipeline, or specific protections; observe which layers remain effective.
5. **Detection and response drills:** generate simulated events, measure time to detect and respond, verify permission revocation and evidence preservation.
6. **Recovery drills:** restore from backups and confirm recovery time, integrity, and permissions of the restored environment.
7. **Pre- and post-deployment configuration checks:** compare manifests against effective configurations; detect drift in IAM, network, storage, and audit.

Not every test must run in production; disruptive experiments belong in test environments with synthetic data and clear procedures. Verifications that can only run in production must limit impact and have proper operational approval.

### 9.3. Evaluating Effectiveness with Appropriate Metrics

Useful measurements:

- **Preventive capability:** pass rate of unauthorized access denial tests, number of uncovered access paths, discovered over-privileged permissions.
- **Detective capability:** percentage of test scenarios generating alerts, time from event to detection, false-positive rate in a measured environment.
- **Responsive capability:** time to revoke permissions, time to isolate, probability of executing the runbook accurately in drills.
- **Recovery capability:** restore success rate, actual RPO/RTO measured during appropriate drills.

Do not interpret a metric like "100% tests green" as "zero vulnerabilities remaining." Record **the scenarios tested**, version, environment, and uncovered risks. Control effectiveness degrades over time as architecture, personnel, permissions, and data evolve.

## 10. Common Control Coordination Mistakes

### 10.1. Stacking Same-Type Controls Sharing the Same Weakness

Two input-filtering layers at the gateway cannot handle business authorization flaws. Add permission checks where the system understands **who may do what to which resource**.

### 10.2. Investing Only in Prevention

If service permissions are stolen via an unknown bug, without telemetry or revocation paths an attacker can persist for a long time. Coordinate at least minimal detection signals and response actions proportional to the risk level.

### 10.3. Using Detection to Replace Prevention

Logs and alerts can indicate data is being accessed improperly, but do not guarantee preventing data from being read. Authorization, data isolation, and least privilege remain essential controls.

### 10.4. Defaulting to Allow When a Security Layer Fails

If the application treats a policy engine timeout as ALLOW, the permission check vanishes at the exact moment protection is needed. Designs must define safe fallbacks, failure-mode tests, and operational accountability.

### 10.5. Overly Complex Defense with Unclear Ownership

Many unowned tools, missing maintenance plans, or unacknowledged alerts create a false sense of security. Every control needs an **owner**, specific requirements, health checks, and a failure-handling plan.

### 10.6. Backups Exist but Never Restored

Backups that look complete can still fail restoration due to delete permissions or formatting issues. Test restoration independently, measure RPO/RTO, and verify integrity.

## 11. Hands-on Exercise: Designing Defense for a Report Export Service

A SaaS service lets users request reports containing financial data. The API enqueues a job; a worker reads data and uploads the file to object storage. Currently:

- The API verifies the user is logged in, **but does not check** whether the user has permission on the specific report.
- The worker uses a cloud account with permissions to read all data stores and write/delete all buckets.
- Storage allows downloading files via long-lived URLs; logs only capture system errors.
- Backups exist, but no recovery drills have been held.

**Practice requirements:**

1. Identify at least three trust boundaries and two plausible exploitation paths.
2. Propose a control combination covering preventive, detective, responsive, and recovery; explain which risk each control addresses.
3. Point out at least two common failure points causing multiple layers to fail together.
4. Write three negative test cases and one test for either detection or recovery.

### Suggested Solution

**Boundaries:** client → API; API → queue/worker; worker → DB/storage; downloader → storage. Exploitation paths include altering the report ID to export another tenant's report, or compromising the workload identity to read over-privileged data; leaked download URLs can also let unauthorized users access files.

| Role | Proposed Control | Rationale |
|---|---|---|
| Preventive | Per-report permission check at API, trusted context verification at worker | Avoids relying solely on holding a login token |
| Preventive | Least-privilege workload identity, scoped data queries and bucket access, private objects | Reduces consequences when the worker or job is abused |
| Preventive | Appropriately scoped/time-limited download URLs, or downloads proxied via API checking current permissions | Reduces exposure of leaked URLs; requires clear revocation model |
| Detective | Audit job creations/file downloads, alert on bulk exports or wrong-tenant access | Observes anomalous behavior and aids investigation |
| Responsive | Revoke sessions, invalidate relevant URLs/permissions per available mechanism, isolate worker | Cuts abuse paths and reduces incident duration |
| Recovery | Independently protected backups and restore drills | Recovers when data is corrupted or deleted; cannot recall content already read |

**Common failure points:** If both API and worker trust a client-populated tenant ID in the job, a single spoof can bypass two layers. If the same cloud credential can access the DB, storage, and delete backups, compromising that credential can disable both data protection and recovery.

**Negative tests:** user A requesting report B must be denied without creating a job; a job with a forged tenant ID must be rejected at the worker; an unauthorized user attempting to download the object must fail. **Detection test:** generate a simulated sequence of anomalous export requests using synthetic data and confirm alerts arrive at the right destination. **Recovery test:** delete test data in a controlled manner then restore, compare checksums/business results, and measure time.

## 12. Checklist When Evaluating Architectural Decisions Before Deployment

- [ ] Critical assets, attack paths, and trust boundaries are listed.
- [ ] Requirements to uphold are documented, including failure and misconfiguration cases.
- [ ] Controls are classified into **preventive, detective, responsive, recovery** with specific enforcement points.
- [ ] Evaluated whether a single bug, misconfigured policy, or compromised credential disables multiple layers together.
- [ ] Each service's identity follows **least privilege** and default configuration follows **secure by default**.
- [ ] Decided how to **fail securely** when losing authentication, authorization, auditing, or dependent controls.
- [ ] Every alert has an owner and handling procedure; recoverability is tested in practice where needed.
- [ ] Test cases exist for privilege escalation, bypass, component failure, telemetry loss, and recovery matching the risks.
- [ ] Verification evidence exists in the target environment/version, along with residual risks and re-evaluation conditions.

**Core takeaway:** Defense in depth is effective when **controls with different roles and different failure points coordinate to protect the same assets**. Design around concrete attack paths, using preventive controls to block and restrict permissions, detective controls to spot deviations, responsive controls to reduce damage, and recovery controls to restore when appropriate. Every decision must be validated by **observed behavior and tests when one defense layer fails**, rather than counting installed tools.

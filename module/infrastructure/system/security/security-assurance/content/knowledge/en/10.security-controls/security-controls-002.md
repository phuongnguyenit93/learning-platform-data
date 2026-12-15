# Preventive Controls: Proactive Risk Prevention in Security Assurance

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain what a **preventive control** is, where it acts on risk, and how it differs from **detective**, **corrective**, and **recovery controls**.
2. Link a risk scenario to **control objectives**, enforcement points, preventive mechanisms, failure behaviors, and accountable owners.
3. Select and design controls such as **authentication, resource-level authorization, least privilege, input validation, data protection, secrets management, network segmentation, and change control**.
4. Identify ways preventive controls can be bypassed: internal call paths, events/workers, administrative privileges, configuration changes, race conditions, caches, or external dependencies.
5. Distinguish **sound design**, **complete implementation**, and **verified effectiveness**; identify the evidence required at each level.
6. Evaluate strengths, limitations, and trade-offs of prevention; combine preventive controls with detection, response, and recovery under a *defense in depth* mindset.
7. Practice designing, testing, and reporting the assurance level of preventive controls for a Java/Spring Boot transaction-processing application.

This lesson belongs to the **Security control** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module focuses on **evidence-based evaluation** that a system meets its security objectives: from risk analysis, requirements, and security controls to testing, auditing, and finding remediation. Therefore, this lesson does not treat "turning on a security feature" as final success; every preventive control must be tied to **the risk to reduce, operating conditions, and methods to verify effectiveness across development and operations**.

## 2. What Is a Preventive Control?

A **preventive control** is a control designed to **stop an unwanted event from occurring, make an unauthorized action impossible to complete under defined conditions, or reduce the likelihood that an attack/failure path leads to consequences**.

Examples:

- Checking permissions on each account before allowing a funds transfer, preventing users from acting on assets they do not own.
- Requiring multi-factor authentication for privileged actions per policy, reducing the likelihood of account takeover using a leaked password.
- Restricting a worker identity to access only the exact databases and secrets it needs, reducing privilege abuse paths.
- Context-aware data validation and parameterized queries, preventing a class of query injection attacks.
- Restricting production deployment capability to approved pipelines/roles, reducing the likelihood of pushing arbitrary builds into the system.
- Enforcing consistent transfer state transitions and appropriate idempotency mechanisms, preventing duplicate processing from causing duplicate financial impact.

The key point is that **the control acts before or at the point where an action can create consequences**, rather than only alerting after the damage has occurred.

### 2.1. Prevention Does Not Mean Complete Risk Elimination

A single control usually blocks only **one or a few attack paths**. For example:

- MFA reduces the risk of logging in with a stolen password, but does not by itself resolve all session hijacking, real-time phishing, or internal privilege abuse scenarios.
- TLS protects certain properties of data in transit over a properly established channel, but does not replace resource authorization or protect an already compromised endpoint.
- Network segmentation limits connection paths, but does not automatically ensure a service allowed to connect cannot abuse privileges.
- Input validation reduces invalid inputs, but does not guarantee all queries, data patterns, or business logic are safe.
- A WAF can block certain suspicious requests, but is insufficient to replace authorization checks and business correctness in the backend.

A preventive control can lower **likelihood** and sometimes limit **impact**, but **residual risk must be evaluated based on reality and evidence**.

## 3. Distinguishing Types of Security Controls

Classifying controls by purpose helps avoid misplaced expectations on any single measure.

| Control Type | Direct Objective | Examples | Verification Question |
| --- | --- | --- | --- |
| **Preventive** | Prevent harmful behavior/events from succeeding or reduce likelihood | Object-level authorization, MFA, least privilege, parameterized queries | Is unauthorized behavior blocked **before impact**? |
| **Detective** | Recognize anomalous behavior or erroneous state | Anomalous login alerts, integrity monitoring, SIEM rules | Is the event observed and recognized in a timely manner? |
| **Corrective** | Fix the root cause or condition after a problem is found | Patch vulnerabilities, adjust IAM, fix faulty handlers | Does the action restore the control to a passing state? |
| **Responsive** | Contain or handle an ongoing incident | Lock compromised accounts, revoke tokens, isolate workloads | Can spread be limited and the playbook executed? |
| **Recovery** | Return data/services to an acceptable state after an incident | Backup restoration, failover, transaction reconciliation | Are recovery objectives and integrity checks met? |
| **Compensating** | Reduce risk when the desired control is unavailable or unfeasible | Feature restrictions, extra approvals, conditional heightened monitoring | Does it reduce the specific risk and hold scoped approval? |

A single measure can serve multiple roles depending on purpose and timing. **Rate limiting** can prevent certain forms of resource abuse while also providing events for detection. **Key rotation** can be a periodic preventive measure as well as a responsive measure after key compromise.

### 3.1. Block Upfront or Reduce Damage Afterward?

Suppose user B attempts to modify user A's transfer schedule:

1. **Preventive:** the backend denies the request because B lacks permission on A's schedule; data and events remain unchanged.
2. **Detective:** the application logs a security event and alerts if there are signs of probing multiple schedules.
3. **Responsive:** the response team locks the account or adjusts policies upon severe abuse.
4. **Corrective:** the team fixes another endpoint missing authorization and re-tests.
5. **Recovery:** if transactions were modified without authorization, reconciliation and recovery follow approved procedures.

If step 1 works, direct damage can be prevented. But if B has an alternate path through a batch job, the remaining layers are needed to limit impact and support remediation.

## 4. Role of Preventive Controls in Risk Management

A control must have a rationale tied to **assets and risk scenarios**. Analysis chain:

```mermaid
flowchart TD
    A["Assets and security objectives"] --> B["Threat scenario + impact"]
    B --> C["Risk level and control points"]
    C --> D["Preventive control objective"]
    D --> E["Design + owner"]
    E --> F["Implement across entry points"]
    F --> G["Testing + versioned evidence"]
    G --> H["Assess effectiveness and residual risk"]
    H --> I["Monitor, remediate, reassess"]
    I --> B
```

Example:

| Component | Concrete Example |
| --- | --- |
| Asset | Integrity of funds transfer orders |
| Risk scenario | An authenticated user uses someone else's `accountId` to create an order |
| Consequence | Unauthorized transactions, financial loss, difficult reconciliation |
| Objective | Only authorized subjects execute orders on the source account |
| Preventive controls | Backend object-level AuthZ, deny by default, verify every execution path |
| Enforcement point | Before DB changes and before emitting events / calling providers |
| Failure behavior | If permissions cannot be verified, deny the sensitive operation |
| Evidence | Negative tests across subjects/resources, entry-point and build-specific config reviews |
| Residual risk | Unverified paths, inconsistent permission data, or concurrent permission-change bugs |

If a control is proposed but not yet implemented or tested, reporting should state **planned** only—never lower the current risk level as if it were already operating.

## 5. Selecting Controls by Scenario and Point of Impact

To design preventive controls, do not start with a product list. Ask **"at which step does harmful behavior become reality?"**

Recommended process:

1. **Identify the asset:** funds, personal data, keys, service availability, or build integrity.
2. **Map the harmful path:** actor → entry point → boundary → component → impact-causing action.
3. **Locate the must-block point:** where full information exists to make the decision (e.g., service layer with both resource and identity).
4. **Define pass criteria:** authorized subjects are permitted; unauthorized subjects are denied **with no side effects**.
5. **Select primary and supporting controls:** main control, bypass restriction, least privilege, input validation, data protection.
6. **Design failure behavior:** timeouts, unavailable identity source, broker redelivery, stale cache, expired keys.
7. **Verify:** negative tests, boundary/failure tests, config and runtime reviews.
8. **Evaluate trade-offs:** latency, availability, cost, operations, user experience, emergency handling.

For example, placing a rule "only the account owner may edit schedules" in the frontend **does not stop direct requests** to the backend. Placing the rule at the API Gateway may be insufficient if the gateway does not know account ownership or a worker calls the database directly. A control has value when it **sits at a trusted boundary and covers all impact-generating paths**.

### 5.1. Prioritizing Controls by Consequence

| Scenario | Primary Preventive Control | Why |
| --- | --- | --- |
| User accesses another tenant's data | Tenant isolation, backend object-level AuthZ | Decisions bind to real resources without trusting client IDs |
| Forged API token | Verify signature/issuer/audience/expiry and applicable policy | Rejects callers unable to prove trusted identity |
| Duplicate transaction from retry | Idempotency and cross-system state consistency | Prevents one operation from causing multiple unintended effects |
| Secret leaked from repository | Externalized secrets management, scoped access, CI secret checks | Reduces likelihood of secrets being exposed or misused |
| Pipeline abused to deploy forged code | Branch protection, approvals, artifact provenance, deploy IAM | Blocks unauthorized paths to modify the system |
| Database exposed to the internet | Network controls, private access, identity, and least privilege | Reduces attack surface and exploitable permissions |
| Sensitive data copied via export | Data minimization, authorization, export flow controls | Reduces out-of-purpose access and sharing |

Each row is a **design suggestion**, not a substitute for risk assessment and real system context.

## 6. Design Principles for Preventive Controls

### 6.1. Deny by Default

When explicit permission is absent or cannot be verified for a sensitive operation, the system should **deny according to its designed safe policy**. Do not default to "allow to preserve user experience" when the authorization service fails.

Example: a request to modify a transfer schedule must be denied if permission lookup fails. However, availability must be analyzed and recovery mechanisms designed rather than silently bypassing checks.

### 6.2. Least Privilege

User identities, services, workers, and administrative accounts should be granted only the permissions needed, for the right environment and appropriate duration. A worker that only needs to emit events should not hold permission to delete all audit logs.

### 6.3. Complete Mediation

Every sensitive action must undergo permission checks at a **defensible enforcement point**, not only at one UI path or initial request. APIs, batch jobs, events, CLIs, admin interfaces, and background jobs must all be examined.

### 6.4. Separation of Duties

High-impact actions may require separating creator, reviewer, approver, and deployer; for example, modifying production IAM or releasing artifacts containing transaction logic. Separation should be proportional to capacity and risk level.

### 6.5. Defense in Depth

Do not rely entirely on a single control at a single layer. Identity validation, authorization, data-layer constraints, IAM, and monitoring can work together to reduce the likelihood that a single flaw causes consequences.

### 6.6. Secure Defaults and Attack Surface Minimization

Do not enable unnecessary endpoints, services, permissions, or network exposure; new configurations should default to secure states and provide drift detection.

### 6.7. Simple and Verifiable Controls

Overly complex structures can introduce implementation bugs and operational difficulty. Prefer clear control points, consistent policies, observability, and practical verification methods.

Principles are **design guidance**. They do not by themselves state how much risk has been reduced without examining implementation and evidence.

## 7. Identity and Authentication as the Foundational Preventive Layer

**Authentication (AuthN)** verifies the subject's identity; **authorization (AuthZ)** determines which actions that subject may perform on which resources. A valid access token **does not equal** permission to execute every transaction.

Authentication-related preventive controls:

- Multi-factor authentication for accounts or actions carrying risk per policy.
- Verifying credentials from trusted sources: token signatures, issuer, audience, expiration, and conditions accepted by the system.
- Processes for issuing, rotating, and revoking credentials.
- Limiting credential lifetimes, preventing out-of-context reuse, and risk-based session control.
- Separating user identities, service/workload identities, and administrative accounts.
- Protecting privileges over identity systems and policy update paths.

### 7.1. Failure Example: Checking Token Signature but Skipping Audience

An API that only verifies a token was signed by the organization without checking the matching **audience** may accept tokens issued for a different service under misconfigured conditions. The control must validate **the attributes required by the trust model**, not merely parse the token or check its signature.

Evidence may include reviewing JWT validation config, negative tests with wrong issuer/audience/expiry tokens, and testing the API's behavior in the target environment. Calling the Identity Provider over the network on **every request** is unnecessary if the token model allows verifying signatures and trusted claims locally, provided keys and revocation conditions are properly managed.

### 7.2. MFA Is a Preventive Control, Not a Silver Bullet

MFA appropriately reduces the risk of using a stolen factor. For privileged or sensitive actions, phishing-resistant mechanisms, step-up authentication, device policies, and session monitoring may be considered.

One should not conclude "we have MFA, so account takeover risk is gone." Factors used, recovery paths, session management, service accounts, exceptions, and behavior when a factor is lost must all be examined.

## 8. Resource-Level Authorization: Blocking Before Side Effects

A common flaw is **BOLA/IDOR**: a valid user supplies another resource's ID to operate on it. The control here must evaluate **caller, action, resource, and context** completely.

| Decision Element | Question |
| --- | --- |
| Caller | What is the authenticated identity from a trusted system? |
| Action | Read, create, update, approve, delete, export data, or execute a transaction? |
| Resource | Which account/schedule/tenant, who owns it, and in what state? |
| Context | Role, delegation relationship, monetary limit, time, status, or approval requirement? |
| Decision | Allow or deny, made by whom/which policy? |
| Enforcement | Does the check execute before any DB writes, events, and external calls? |

### 8.1. Java/Spring Boot Pseudocode

The following example is **service-layer pseudocode**, intentionally omitting transaction management, exception mapping, and concurrency handling to highlight the enforcement point:

```java
public TransferResult createTransfer(
        AuthenticatedPrincipal principal,
        TransferCommand command) {

    Account source = accountRepository.findRequired(command.sourceAccountId());

    // principal comes from a trusted authentication context,
    // never from a client-supplied subjectId in the request body.
    boolean allowed = authorizationPolicy.canTransfer(
            principal.subjectId(),
            source.id(),
            command.amount());

    if (!allowed) {
        securityEvents.recordAuthorizationDenied(
                principal.subjectId(), source.id(), "TRANSFER");
        throw new AccessDeniedException("Transfer not permitted");
    }

    return transferExecution.executeAuthorizedCommand(
            principal.subjectId(), source, command);
}
```

Things that must be verified **beyond the code snippet**:

1. Do all entry points that trigger transfers enforce equivalent authorization checks?
2. Does the authorization check depend on permission data that could be tampered with or stale?
3. Is there a race condition between check time and execution time that invalidates the result?
4. Can workers, webhooks, batch jobs, or admin endpoints bypass this logic?
5. When the policy service is unreachable, does the system fail closed or follow a designed/approved fallback?
6. When denied, are **no data writes and no impact-bearing events emitted** as required?

A test returning HTTP `403` **is not enough** if the request had an expired token or the transaction had already been modified before throwing the error.

### 8.2. Multi-Tenant Isolation

In multi-tenant systems, preventive controls must maintain boundaries from API through query, cache, search, storage, events, and background processing:

- Tenant identity must come from a trusted source, not merely a self-asserted header.
- Every sensitive query/resource must be bound to the right tenant and permissions.
- Service accounts with cross-tenant privileges must receive special review and monitoring.
- Export/bulk paths, cache keys, event topics, and admin jobs must be tested.
- Behavior when tenant context is missing or unverifiable must be defined.

Tenant checks in the frontend do not block direct API access; API checks do not automatically protect workers reading the database with broad privileges.

## 9. Input Validation, Parsing, and Safe Data Processing

Input validation is a preventive control when it rejects malformed, out-of-range, or business-invariant-violating data **before it is used**.

Typical layers include:

- **Schema/type validation:** type, length, encoding, format, item count.
- **Semantic validation:** whether the value is valid for business logic, e.g., positive amount, supported currency.
- **Authorization-aware validation:** whether the caller is allowed to use that account or data.
- **State validation:** whether the transaction/schedule is in a state permitting the operation.
- **Boundary validation:** data from brokers, webhooks, and vendors must also be treated as untrusted input requiring validation.
- **Safe processing:** parameterized queries, context-appropriate output encoding, safe parsers, and avoiding executing strings as commands.

### 9.1. SQL Injection Example

**Unsafe:** concatenating input strings into SQL allows untrusted data to become part of command syntax.

**Preventive design:** use prepared statements or data-access layer binding mechanisms along with purpose-appropriate validation; restrict the application's database privileges.

```java
// Illustrates parameter binding, not a complete repository implementation.
var accounts = jdbcTemplate.query(
        "SELECT id, owner_id FROM accounts WHERE id = ?",
        accountRowMapper,
        requestedAccountId);
```

Parameterized queries protect the **query syntax boundary** but do not determine whether the caller has permission to read `requestedAccountId`. Resource-level authorization is still required.

### 9.2. Validation Can Be Bypassed If Only on the Client

A form may restrict amounts to 1–1000 in the UI, but the API must still enforce business limits on the server. In asynchronous systems, consumers must also verify event data, state, and idempotency per design. **Client-side validation only aids UX**, and does not replace preventive controls at trusted boundaries.

## 10. Data Protection and Cryptography

Some preventive controls focus on stopping **unauthorized reading, use, or modification of data**:

| Threat | Preventive Control | What to Verify |
| --- | --- | --- |
| Data in transit read/altered on the wire | Properly configured TLS and peer verification per trust model | TLS/cert config, endpoint behavior, invalid cert scenarios |
| Data at rest accessed without authorization | IAM, data segregation, appropriate encryption, key management | Storage IAM, encryption/key config, sample access tests |
| App/worker reads data outside scope | Object/tenant authorization, data minimization | Query/permission reviews, negative tests |
| Secrets appear in logs | Logging schema, masking, filtering sensitive fields | Log inspection, testing error and debug paths |
| Backups/snapshots accessed outside authority | Separation of privileges, encryption, restore and copy controls | Backup policy, access review, restoration procedure |
| Data retained beyond purpose | Retention/deletion controls per data requirements | Data lifecycle rules, deletion verification |
| Decryption keys broadly accessible | Key IAM, key lifecycle, workload identity | KMS access review, rotation/revocation evidence |

**Encryption does not replace authorization.** If a legitimate application has permission to decrypt all data but the backend fails to check user permissions, an attacker can still read the data through the application.

### 10.1. Using Vetted Cryptography and Proper Key Management

Security architects should determine:

- Purpose: confidentiality, integrity, origin authentication, or digital signature?
- Are algorithms and configurations aligned with standards/libraries approved by the organization?
- Who creates, uses, stores, rotates, revokes, and recovers keys?
- Which workloads are allowed to use the keys and under what conditions?
- Is data in logs, caches, backups, or exports protected accordingly?
- Upon key loss or KMS outage, what are the recovery capabilities and failure modes?

Avoid rolling custom cryptography or treating an "encryption enabled" flag as sufficient evidence. Both **keys and plaintext access paths** must be inspected.

## 11. Secrets Management and Workload Identity

Database passwords, API keys, private keys, and tokens can unlock broad access. Preventive controls aim to reduce the likelihood of leakage and limit impact if compromised.

- Never place secrets in source code, public documentation, build artifacts, container images, or logs.
- Use a secret manager/vault or appropriate platform mechanism with permissions scoped by workload and environment.
- Prefer short-lived credentials / workload identities where applicable instead of long-lived static secrets.
- Restrict service accounts to access only the exact secrets and APIs required.
- Establish rotation/revocation procedures when personnel, permissions, systems, or incidents change.
- Control who/what can view or modify secrets across pipelines, operators, and break-glass accounts.
- Attach alerts/audits to access or modification of critical secrets.

### 11.1. A Dangerous Scenario

A funds transfer worker only needs a secret to connect to a payment provider, yet is granted permission to **read the entire secret store**. Even with TLS and auth tokens, a compromised worker can read credentials belonging to many other systems.

**Control objective:** secret access permissions are scoped by function, environment, and workload.

**Verification:** inspect runtime IAM policies, test access to allowed/disallowed secrets in a controlled environment, review grant history, and observe revocation. Repository secret scanners only help partially; they do not prove runtime IAM is right.

## 12. Network, Infrastructure, and Cloud Preventive Controls

Infrastructure controls focus on **reducing the attack surface and limiting lateral movement paths**:

- Private networking and ingress/egress rules aligned with approved data flows.
- Segmentation across environments, services, and security zones.
- Firewall/network policies based on access need; no ports open by default.
- Service/workload authentication and authorization at boundaries.
- Cloud IAM roles restricting permissions to create/modify high-impact resources.
- Managing infrastructure via IaC, reviews, policy checks, and drift detection.
- Protecting administrative paths, break-glass access, and contractor access.
- Configuration/hardening baselines tailored to the platform and actual risks.

Example diagram:

```mermaid
flowchart LR
    U["Internet client"] --> EDGE["Edge / Gateway"]
    EDGE --> API["Transfer API"]
    API --> DB[("Transaction DB: private access")]
    API --> MQ["Broker: scoped producers"]
    MQ --> WK["Worker: scoped consumer"]
    WK --> PAY["Payment Provider"]
    IAM["Workload IAM / Secrets"] -. "least privilege" .-> API
    IAM -. "least privilege" .-> WK
    CI["Controlled deployment"] -. "approved artifact" .-> API
    CI -. "approved artifact" .-> WK
```

**Never assume "private network = trusted network."** A service with network connectivity may still lack permission to read a specific database table or send payment instructions. Authentication, authorization, and data validation are needed at appropriate boundaries.

### 12.1. Preventing Abuse of Administrative Paths

Admin privileges, CI/CD, and cloud accounts often carry a large **blast radius**. Preventive controls should consider:

1. Granting access by role, duration, and task.
2. MFA or step-up verification for sensitive actions per policy.
3. Approval or dual control when modifying release capabilities, deleting data, or disabling logging.
4. Restricting permissions to create credentials and broad roles.
5. Controlling emergency access paths and ensuring events are recorded.
6. Verifying that production configuration and permission changes adhere to baselines.

At the same time, handling paths must be designed for when a control blocks a legitimate emergency operation, avoiding turning security measures into uncontrolled outage points.

## 13. Preventive Controls in the Software Supply Chain and CI/CD

A key part of prevention is ensuring **uncontrolled code and configuration cannot silently become production**.

| Point to Protect | Preventive Control | Valuable Evidence |
| --- | --- | --- |
| Source repository | Permissions on critical branches, reviews, branch protection | Repository policies, PR review records |
| Dependencies | Managed dependency sources, appropriate verification workflows | Dependency records, SCA results, exception reviews |
| Build pipeline | Permissions to execute/edit pipelines, separation across environments | Pipeline IAM, configuration reviews |
| Secrets in pipeline | Job-scoped provisioning, limited scope, excluded from logs | Access policies, secret scanning, log inspection |
| Artifacts | Bind builds to trusted sources and workflows | Build metadata, provenance, or signature checks where applicable |
| Deployment | Only authorized identities and artifacts enter production | Deploy approvals, IAM, runtime artifact checks |
| IaC | Policy checks and peer reviews prior to apply | IaC reviews, deployment drift comparisons |

**A scanner is part of prevention when used to block non-compliant builds before deployment**, though scanning can also serve a weakness-detection role. It must be defined how the pipeline behaves when a scanner fails, who can bypass it, and how exceptions are governed.

### 13.1. Three Commonly Missed Scenarios

- A pipeline runs SAST, yet a deploy token still lets any developer push artifacts outside the pipeline.
- An artifact is built cleanly, but production pulls a mutable tag without verifying digests/provenance.
- IaC reviews pass, yet cloud permissions are edited directly after release with no mechanism to detect or block drift.

Preventive controls must cover **the actual deployment path**, not just one step in the repository.

## 14. Preventive Controls for Transaction Integrity

Preventive controls are not limited to "stopping hackers." In critical business flows, concurrency bugs, retries, or failovers can cause severe consequences even without a malicious actor.

Example: a broker redelivers an event because it missed an acknowledgement; two workers execute the same payment operation concurrently. If each worker only checks duplicates in local memory, **duplicate financial impact** can occur.

The control objective here is **maintaining business correctness**.

Components that may need to be combined:

1. Business operation ID / idempotency key with a clearly defined origin and lifecycle.
2. Ensuring duplicate-prevention operations are atomic or use appropriate consistency mechanisms.
3. Transaction state machine design: pending, executing, confirmed, unknown, failed, etc.
4. Analyzing transaction boundaries across database, broker, and provider.
5. Bounded retries, timeouts, backoff, and mechanisms preventing unintended reprocessing.
6. Reconciliation when provider state is unknown.
7. Verifying permissions when creating/approving the operation and defining authorization policy at worker execution time.
8. Audit trail linking request → event → worker → provider.

### 14.1. What the Control Must Actually Guarantee

One should not write "the queue supports exactly-once delivery, so no duplicate transfers happen." It must be determined whether **external side effects** are protected. With a payment provider, a timeout status does not prove the provider did not process the command.

Evidence must cover **concurrency, duplicate delivery, crash/restart, timeouts, and reconciliation** within defined scope. A test that simply sends an event once is insufficient.

### 14.2. Distinguishing Preventive from Detective/Recovery

| Action | Primary Role |
| --- | --- |
| Block duplicate processing before creating impact | Preventive |
| Detect suspected duplicate orders during reconciliation | Detective |
| Disable retry capability or isolate worker on suspected incident | Responsive |
| Fix faulty idempotency logic and re-test | Corrective |
| Restore data state and handle consequences post-incident | Recovery/Corrective |

Prevention must pair with reconciliation and recovery because one cannot assume every failure mode is blocked absolutely.

## 15. Human and Process Preventive Controls

Security controls are not solely technology. Some risks are reduced in **approval workflows, access provisioning, and change reviews**.

Examples:

| Risk | Preventive Measure | Points to Verify |
| --- | --- | --- |
| New hire granted overly broad access | Need-based access approval workflow, role baselines | Sample access grant records, IAM reconciliation |
| Departing employee retains access | Offboarding, revoking accounts and credentials | Termination records, actual access post-revocation |
| One person writes and deploys critical change alone | Separation of duties, reviews, and approvals | PR/pipeline audits, exception privileges |
| Contractor accesses data out of purpose | Contracts, scoped/time-bound accounts, access reviews | Contracts, IAM, access reviews |
| Selecting a vendor with severe gaps | Supplier security assessment prior to integration | Risk records, contract terms, action plans |
| Staff accidentally share secrets | Training, data-handling policies, export restrictions | Operational spot checks and accompanying technical controls |

**Awareness training** can help prevent mistakes, but should not be treated as the sole measure against very high-consequence attack paths. Specifically, for production access, policies should be paired with enforceable technical controls.

### 15.1. Manual Control Assessment Pattern

Example objective: "Every privileged IAM change must be reviewed by an authorized party before application."

Must verify all of the following:

- Policy stating when approval is required and who may approve.
- Technical mechanisms blocking changes lacking approval on standard paths.
- Records of actual changes over the assessment period.
- Potential bypasses via cloud console, break-glass, or service accounts.
- Emergency handling conditions and post-action reviews.

Having only a PDF policy **does not prove the control operates in practice**.

## 16. Preventing Availability and Resilience Risks

Some controls prevent **local failure events from causing widespread disruption**:

- System-wide input/request size bounds, concurrency limits, and rate limits.
- Resource quotas, backpressure, and queue capacity controls.
- Timeouts, bounded retries, and circuit breakers to avoid cascade failures.
- Isolation of resources and critical dependencies.
- Dead-letter queues for failed messages with appropriate permissions/retention.
- Health checks and safe failover configurations where needed.

For instance, unbounded retries can overload a payment provider even further. Bounded retries and backoff help **reduce the risk of self-inflicted failure amplification**. However, failover and restore are often more recovery-oriented than preventive; each control's exact role should be stated accurately.

### 16.1. Security and Availability Can Conflict

If the authorization service goes down:

- **Fail open** can increase availability, but allows unauthorized operations.
- **Fail closed** blocks dangerous actions, but may halt service functionality.

Do not choose arbitrarily. For sensitive funds transfers, organizations typically need to guarantee operations do not proceed without a valid permission decision, while also designing cache policies, resilience, or operating modes to reduce disruption. **Risk analysis and business requirements must define failure behavior before implementation**, along with verification tests.

## 17. Preventive Controls with Third Parties and Shared Responsibility

A service may rely on cloud providers, Identity Providers, payment providers, or SaaS. Prevention must consider **permissions and data flows across organizational boundaries**.

Questions:

1. Which assets and data does the vendor process? What access level is granted?
2. Which controls belong to the provider, and which belong to the customer under the service model/contract?
3. Do connection paths have appropriate authentication, authorization, data protection, and access limits?
4. Are there requirements for webhooks, event integrity, replay, timeouts, or side effects?
5. Is it possible to revoke credentials, terminate integrations, and delete/migrate data per obligations?
6. Does vendor-supplied evidence match **the exact scope, period, control type, and limitations**?

For example, a managed database may offer storage encryption capabilities, yet the application team must still **configure IAM, authorization, and data lifecycle**. Using a certified provider does not automatically prove all customer-side controls are properly configured.

### 17.1. Controlling Integration Paths

For a payment API:

- Issue and protect credentials with minimal scope.
- Verify counterparty identity and certificate/token conditions per contract.
- Limit outbound data to purpose.
- Define failure behavior and request/response idempotency.
- Protect log data and reconciliation mechanisms.
- Consider fallback plans or integration circuit-breaking when a third party suffers an outage.

Evidence includes controlled integration tests, config reviews, contracts/protocol specs, and error-state tests permitted between both parties.

## 18. Designing for Control Failure or Bypass

A quality preventive control must state its **assumptions, operating conditions, dependencies, and bypass paths**.

### 18.1. Four Cases Requiring Analysis

| Case | Example | Design/Verification Required |
| --- | --- | --- |
| **Control missing on secondary path** | HTTP API checks AuthZ, batch job writes DB directly | Inspect all entry points; protect domain operations |
| **Control exists but misconfigured** | JWT validator skips audience; overly broad IAM | Configuration reviews, negative tests, drift checks |
| **Control breaks on dependency failure** | Policy service times out, KMS loses connection | Failure behavior, appropriate fail closed, resilience |
| **Control degrades over time** | New role added, stale permission cache, provider changes retry behavior | Change triggers, periodic reviews, and regression tests |

A control that only "works" when tested on the happy path may be insufficient to reduce the primary risk.

### 18.2. Trust Boundaries and Timing of Enforcement

A crucial design question: **does the check happen before or after the impact?**

For example, if code saves the transaction and then checks permissions, throwing an exception may not undo all side effects—especially emitted events or orders already received by a provider. Enforcement order, transaction boundaries, and external actions that cannot be simply rolled back must be analyzed.

### 18.3. Checking for Unauthorized Bypass

For the objective "every command must pass through authorization":

- List routes, RPCs, queue consumers, batch jobs, admin CLIs, and internal operations capable of creating orders.
- Identify the caller and permission context on each path.
- Inspect service account privileges on the DB and provider.
- Test unauthorized behavior on valid paths within an authorized environment.
- Confirm all error paths deny **before any side effects**.
- Retain verification evidence and document untested paths.

This constitutes **authorized technical review and negative testing**, not encouragement to access others' systems.

## 19. Design Effectiveness and Operating Effectiveness

**Sound control design** and **effective control operation** are two distinct conclusions.

### 19.1. Design Effectiveness

Question: if the control is implemented exactly as designed, does it reduce the risk scenario within the scope to be protected?

Inputs to review:

- Threat models and data-flow diagrams.
- Control objectives, requirements, acceptance criteria.
- Security architecture, ADRs, and failure behavior.
- Bypass analysis, least privilege, and layer coordination.
- Whether planned test methods can falsify critical assumptions.

For example, designing authorization only in the frontend cannot meet the objective of stopping direct user requests; this is a **design flaw** detectable before development.

### 19.2. Operating Effectiveness

Question: has the control actually executed properly within the relevant release and assessment period?

Evidence may include:

- Functional and security test results on the appropriate build.
- Code, IAM, network, policy, and runtime config reviews.
- Sample change/approval records within the period.
- Logs/telemetry showing the control is invoked and denies as expected.
- Regression/failure tests and drift assessments.
- Retest results after remediation.

For instance, the architecture describes least privilege, yet the production worker policy still has access to the entire secret store: **design may be sound, while the operating control fails**.

### 19.3. Evidence Quality and Conclusion Conditions

| Status | Meaning | How to Report |
| --- | --- | --- |
| Planned | Required control has been identified | Do not treat as an implemented mitigation |
| Designed/reviewed | Design has been evaluated | Do not infer runtime compliance |
| Implemented | Code/config/process has been deployed | Requires verification |
| Verified in scope | Evidence exists on tested build/conditions | Conclude with scope and limitations |
| Failed | Tests/reviews show criteria violation | Finding, owner, action, and retest |
| Not assessed/insufficient evidence | No sufficiently reliable verification yet | Do not mark pass or low risk |
| Accepted exception | Not fully met, but approved under authority | Keep residual risk, conditions, and expiry explicit |

A status table should record **approver, method, date, and version**—not merely green/yellow/red labels.

## 20. Designing Tests for Preventive Controls

To prove preventive impact, verify **what must not be allowed to happen**, while ensuring legitimate functionality continues to work.

### 20.1. Positive and Negative Testing

- **Positive test:** authorized users are permitted; valid functional conditions still succeed.
- **Negative test:** unauthorized users, invalid tokens, bad data, cross-tenant resources, and unapproved paths are blocked.
- **Failure test:** policy service failure, timeout, retry, state change, or duplicate input.
- **Boundary test:** roles and states right at permission/limit boundaries.
- **Cross-path test:** REST APIs, workers, batch jobs, and admin paths align consistently with the objective.
- **Concurrency test:** two concurrent requests/workers do not break business invariants.
- **Configuration test:** deployment target actually uses the reviewed policies and artifacts.

### 20.2. Illustrative Testing Matrix

| Control | Test Scenario | Expected Result | Evidence to Retain |
| --- | --- | --- | --- |
| Object-level AuthZ | User A acts on account A | Permitted per business rules | Test result, build, role |
| Object-level AuthZ | User B acts on account A | Denied, no DB/event changes | Negative integration test and side-effect check |
| Token validation | Token with wrong issuer/audience/expiry | Denied at appropriate boundary | Test data, validator config |
| Tenant isolation | Tenant X requests tenant Y's data | Cannot read or modify Y's data | Integration tests / DB verification |
| Workload least privilege | Worker reads an unauthorized secret | Denied | IAM policy / runtime permission test |
| Controlled deploy | Unauthorized identity deploys artifact to production | Deployment fails | Pipeline/IAM audit |
| Idempotency | Two workers receive the same operation | No duplicate financial impact | Concurrent tests and reconciliation |
| Input constraints | Invalid amount/format/state | Denied before side effects | Validation tests, appropriate logs |
| Fail closed | Policy lookup times out | Sensitive operation denied, required event logged | Fault injection and state inspection |

### 20.3. A 403 Test Is Not Enough

A `403 Forbidden` result does not prove object-level AuthZ if the request was rejected due to an **expired token**, nonexistent route, another CSRF rule, or system error. Ensure that:

1. The subject was validly authenticated.
2. The resource exists and does not belong to the subject.
3. A user authorized for the same type of resource can perform the operation.
4. The denial decision occurs in the exact permission logic, prior to any state change.
5. Other in-scope routes/workers are also tested.

### 20.4. Evidence Must Bind to Test Conditions

Record at least test ID, requirement/control ID, build/commit, configuration, environment, test identity/role, test data, timestamp, outcome, executing person/tool, scope, limitations, and access-controlled artifact links.

## 21. Measuring Effectiveness Without Creating "False Safety"

Preventive controls should be measured by **outcomes blocking dangerous behavior**, coverage, and reliability.

| Suggested Metric | Value | Risk of Misinterpretation |
| --- | --- | --- |
| % of sensitive paths with verified enforcement | Shows how well critical flows are covered | Path inventory may be incomplete |
| Negative tests by actor/resource/state | Coverage of unauthorized scenarios | Many duplicate tests do not equal more risks protected |
| IAM/config drift detected and remediated | Measures baseline maintenance | Zero reported drift may mean nobody is checking |
| Service identities with overly broad permissions | Identifies escalation/lateral movement paths | Permissions "currently in use" are not necessarily least privilege |
| Production changes bypassing approval | Measures preventive process bypasses | Low numbers may reflect lack of auditing/telemetry |
| % of controls with valid current evidence | Confidence in assurance conclusions | Having an attachment does not mean the control passes |
| Open/overdue preventive findings | Risk-based remediation prioritization | Rising finding counts may result from better testing |
| Incidents revealing preventive control failure | Surfaces flawed assumptions or weak defense layers | Zero known incidents does not prove absolute security |

**Do not use total control counts or passing scan results as the sole safety metric.** A single missed permission path can cause major harm even when most of a checklist passes.

## 22. Case Study: Preventive Controls for a Funds Transfer Platform

### 22.1. Hypothetical System

A payment platform comprises:

- Mobile client and API Gateway.
- Java/Spring Boot Transfer API.
- Identity Provider and account authorization mechanism.
- Database storing accounts, transactions, and transfer schedules.
- Message broker, scheduler, transfer worker.
- External payment provider.
- Secret manager, IAM, CI/CD, and logging system.

The system supports instant transfers and **recurring transfers**. Key objectives are preventing unauthorized transactions, preventing duplicate financial processing, and protecting data/credentials.

### 22.2. Diagram of Preventive Points

```mermaid
flowchart LR
    U["User"] --> G["Gateway: authn + request controls"]
    G --> A["Transfer API: object AuthZ + validation"]
    A --> D[("DB: state constraints + least privilege")]
    A --> Q["Broker: producer authorization"]
    Q --> W["Worker: event validation + idempotency"]
    W --> P["Payment provider: scoped credential"]
    S["Secrets / IAM"] -. "scoped workload access" .-> A
    S -. "scoped workload access" .-> W
    C["CI/CD: controlled release"] -. "approved artifact" .-> A
    C -. "approved artifact" .-> W
```

The diagram reflects **design intent**. Every control label must be backed by code/config/tests on the real version to yield assurance.

### 22.3. Risk-to-Control Matrix

| Risk ID | Asset / Consequence | Preventive Controls | Key Evidence |
| --- | --- | --- | --- |
| R-01 | Another user modifies schedule and executes unauthorized transfer | Trusted AuthN, object-level AuthZ, deny before side effects | Positive/negative A/B tests, review batch/API paths |
| R-02 | Duplicate event causes two financial impacts | Operation ID, atomic duplicate handling, state transitions, and provider reconciliation | Retry/concurrency/failure tests, reconciliation |
| R-03 | Compromised worker leaks credentials of other systems | Managed secrets, workload IAM least privilege, egress limits | IAM/runtime access reviews, secret handling tests |
| R-04 | Unapproved deployment | Protected branches, approvals, artifact/deploy controls | Pipeline/IAM reviews, build–deployment trace |
| R-05 | Client causes excessive load and exhausts resources | Rate limits, resource quotas, backpressure, bounded retries | Load/failure tests, config/telemetry |
| R-06 | API or logs leak customer data | Resource AuthZ, data minimization, log masking, storage access policy | Data-flow reviews, log tests, permission reviews |

### 22.4. Prioritizing Control R-01: Authorization

Design:

1. Principal comes from a verified auth context.
2. Every schedule/account operation checks permissions at the service boundary.
3. Permissions are evaluated on the real resource and business context.
4. If permissions cannot be verified, the operation is denied.
5. No DB writes, events emitted, or provider calls occur before the permission decision.
6. The worker executes the operation based on protected data/commands under appropriate policy, never blindly trusting a forgeable message.
7. IAM restricts service accounts and protects internal call paths.

**Evidence:** test A edits A's schedule successfully; B editing A's schedule is denied; B cannot delete or export A's schedule; no state change occurs when the auth source fails; code/config reviews across all entry points.

### 22.5. Prioritizing Control R-02: Duplicate Processing

The control requires that a *business operation* cannot create multiple unintended financial impacts, even if the broker redelivers, a worker crashes, or the provider times out.

Analysis:

- Is duplicate detection atomic within the data and transaction scope as designed?
- Is the operation ID stable across retries, restores, and replays?
- Can the worker execute a side effect before recording reliable state?
- Does the provider support an idempotency key or equivalent confirmation/reconciliation mechanism?
- Can a timeout cause an **unknown** state to be mistakenly treated as "not executed"?
- Are there tests for concurrency, race conditions, restarts, and recovery?

This is a **control preventing integrity loss**, yet it still needs detective/reconciliation controls because one cannot assume every provider side effect can be rolled back.

### 22.6. Finding During Testing

Suppose testing on a release candidate reveals that user B can invoke a bulk schedule-update endpoint belonging to A because that endpoint bypasses service authorization.

Assessment:

- **Objective:** only authorized users may modify schedules.
- **Finding:** the bulk endpoint lacks full enforcement.
- **Risk:** unauthorized schedule edits leading to unintended payment orders.
- **Root cause:** design/implementation fails to protect every path.
- **Treatment:** move authorization to the trusted domain operation point; review other paths.
- **Verification:** re-test the bulk endpoint, single-item API, and related workers on the fixed build.
- **Residual risk:** re-evaluate based on evidence; out-of-scope scenarios must be explicitly stated.
- **Decision:** risk owner and release authority act per policy; never silently delete the finding.

Passing tests on a standard endpoint **cannot compensate** for missing enforcement on a bulk endpoint.

### 22.7. Post-Release Updates

After release, Platform changes the worker's IAM role to support a new integration. This is a reassessment trigger:

1. Inventory the worker's new permissions/secrets.
2. Scope the impact on assets and other services.
3. Re-verify least privilege, egress, auditing, and rotation.
4. Update the threat model / control mapping and evidence.
5. Assess residual risk; if permissions are overly broad, remediate first or process through a valid exception mechanism.
6. Preserve history so old IAM evidence is not reused for the new configuration.

That is how preventive controls participate in **continuous security assurance**, not just in one pre-release test pass.

## 23. Structured Preventive Control Template

The YAML template below merely illustrates a preventive control record. It is **not executed evidence** and does not require projects to use this exact format.

```yaml
security_control:
  id: CTRL-AUTHZ-TRANSFER-01
  name: "Object-level authorization before transfer actions"
  type: preventive
  control_objective: "CO-TRANSFER-AUTHZ"
  risks: ["R-UNAUTHORIZED-TRANSFER"]
  assets: ["transaction-integrity", "customer-account-data"]

  scope:
    service: "transfer-api"
    release: "<target-build-or-commit>"
    environment: "<target-environment>"
    entry_points:
      - "POST /api/transfers"
      - "POST /api/schedules"
      - "PATCH /api/schedules/{id}"
      - "authorized background execution paths"

  enforcement:
    trust_boundary: "authenticated caller -> transaction domain"
    decision_inputs: ["subject", "account", "resource", "action", "context"]
    behavior: "Deny unapproved access before DB/event/provider side effects"
    on_policy_unavailable: "deny protected operation"
    on_insufficient_context: "deny protected operation"

  ownership:
    risk_owner: "<authorized-role>"
    control_owner: "<engineering-team>"
    platform_owner: "<platform-team>"
    assessor: "<security-or-QA-team>"

  requirements:
    - "REQ-AUTHZ-TRANSFER-01"
    - "REQ-AUTHZ-SCHEDULE-01"

  verification:
    - test: "Owner can modify own schedule"
      result: pending
    - test: "Another user cannot modify or delete schedule"
      result: pending
    - test: "Denied request causes no DB/event side effects"
      result: pending
    - test: "Worker/bulk/admin entry points follow approved policy"
      result: pending
    - test: "Policy dependency failure does not allow protected action"
      result: pending

  evidence:
    artifact: "<protected-link-to-build-specific-results>"
    build_id: "<build-id>"
    configuration_ref: "<runtime-config-reference>"
    tested_at: "<UTC-time>"
    limitations: ["<roles-or-flows-not-covered>"]

  lifecycle:
    design_status: reviewed
    implementation_status: pending
    operating_effectiveness: not_assessed
    residual_risk: not_assessed
    review_triggers:
      - "New API, role, tenant, batch job or event consumer"
      - "AuthN/AuthZ or policy/data source change"
      - "New finding, incident, or config drift"
```

To avoid misinterpretation, `design_status: reviewed` does not automatically make `operating_effectiveness` *verified*. The `result` and `residual_risk` fields may only be updated when backed by appropriate evidence and assessment.

## 24. Ownership and Cross-Team Coordination

Preventive controls typically require multiple teams to participate, yet **who makes decisions and who verifies** must be stated clearly.

| Role | Responsibilities |
| --- | --- |
| Business/Service Owner | Defines business outcomes and impact if the control fails |
| Risk Owner | Decides risk treatment/acceptance within granted authority |
| Security Architect | Designs boundaries and control layers; evaluates control objectives and trade-offs |
| AppSec/Security Engineer | Advises on approaches, secure coding, reviews, and test scenarios |
| Engineering | Implements permission checks, validation, idempotency, and business logic in code |
| Platform/SRE | Implements IAM, networking, secrets, CI/CD, observability, and control maintenance |
| QA/Assessor | Tests controls, supplies evidence, and records conclusion limitations |
| CISO/Security Leadership | Sets policy direction, risk thresholds, and oversees significant exceptions |
| Audit | Independently evaluates records, design, or operating effectiveness within scope |

### 24.1. Short RACI Example

| Activity | Service/Risk Owner | Security Architect | Engineering/Platform | Assessor/AppSec |
| --- | --- | --- | --- | --- |
| Select objectives and protection levels | **A** | **R** | C | C |
| Design controls and failure behavior | **A** | **R** | **R** | C |
| Implement code/IAM/config | I | C | **A/R** | C |
| Assess effectiveness and collect evidence | I | C | C | **A/R** |
| Remediate findings | **A** | C | **R** | C |
| Retest and issue technical conclusion | I | C | C | **A/R** |
| Accept residual risk | **A/R** within authority | C | C | C |

This illustrative table must be tailored to the organization's approval authority and independence requirements, especially for high-risk systems.

## 25. From Preventive Control to Release Decision

A control can be in states **designed**, **implemented**, **tested/verified**, **failed**, **exception**, or **not assessed**. A release gate needs to examine:

- Which critical control objectives apply to the release?
- Are risk scenarios linked to controls and owners, including new paths?
- Does evidence match the build, environment, IAM/config, and risk conditions?
- Are critical findings open, fixed awaiting retest, or verified?
- Which out-of-scope parts, third-party dependencies, and failure conditions remain unverified?
- What is the current/residual risk compared to the acceptance threshold?
- If an exception exists, who approved it, for how long, with what compensating measures and triggers?

For example, if **AuthZ passes** on the single-item API while **bulk update fails**, the objective "all schedule operations are authorized" is not met. High counts of passing tests must not mask an unresolved critical-risk failure.

### 25.1. Minimum Decision Record

| Field | Content |
| --- | --- |
| Release ID/scope | Build, configuration, and features under review |
| Control objectives | Mandatory protective outcomes |
| Evidence summary | Tests/reviews executed, scope, results |
| Findings/open risks | Failed or untested scenarios |
| Treatment plan | Owner, due date, acceptance criteria, retest |
| Residual risk | Current assessment and confidence |
| Decision | Approve/block/conditional per policy |
| Authority | Decision maker and rationale |
| Reassessment | Triggers requiring reopening the decision |

Testers can provide technical conclusions, but do not automatically hold authority to accept every business risk. **Approving an exception does not mean the preventive control is working well**.

## 26. Mistakes to Avoid

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Treating a preventive control as a tool name | Unclear which risk scenario it reduces | Bind control to asset, threat, outcome, and evidence |
| Checking only in the frontend | Direct requests can bypass it | Enforce at appropriate server/trust boundary |
| Assuming a JWT grants permission for every action | BOLA/IDOR and cross-tenant access | Object-level authorization and negative tests |
| Checking only one endpoint | Workers/batch/bulk/admin paths may bypass | Complete mediation and review all entry points |
| Assuming internal network is trusted | Compromised service can abuse privileges | Workload identity, least privilege, internal authz |
| Using TLS instead of data authorization | Abused endpoint still returns data | Defense in depth and resource-level permissions |
| Blocking data on client while trusting input on backend | Easy to send requests outside the UI | Server validation and state/policy checks |
| Rolling custom cryptography | Prone to severe flaws hard to verify | Use vetted libraries/configs and key management |
| Logging secrets in CI logs or images | Credential exposure and larger blast radius | Secret manager, scoped access, and log scans/checks |
| Unbounded retries | Self-inflicted DoS or duplicate side effects | Bounded retry, backoff, idempotency/reconciliation |
| Claiming "exactly once" from queue | Ignores external side effects and concurrency | Design transaction boundaries + test thoroughly |
| Reporting control pass based solely on policy | Code/config/runtime may diverge | Separate design and operating effectiveness |
| Marking pass without testing failure behavior | Control may fail open | Fault injection and negative tests |
| Using evidence from old releases | Conclusion does not apply to current release | Versioned evidence, diffs, and retests |
| Conflating planned with verified | Risk reported as reduced before remediation | Lifecycle statuses and evidence gates |
| Closing findings upon code merge | Flaw may remain in deployment | Retests, config checks, and residual-risk reviews |
| Failing to assign owner, expiry, and triggers | Controls drift or get forgotten | RACI, metrics, periodic/event reviews |
| Preventing without detecting/recovering | Blind when prevention fails | Combine detective, response, and recovery controls |

## 27. Preventive Control Verification Checklist

Before claiming a preventive control is implemented and effective, verify:

- [ ] Are the **security objective, asset, and specific risk scenario** defined?
- [ ] Are the disallowed behavior and **point prior to side effects** clearly specified?
- [ ] Are actor, resource, action, trust boundary, and required permissions identified?
- [ ] Have relevant HTTP, worker, event, batch, admin, CI/CD, and external integration paths been examined?
- [ ] Are deny by default, least privilege, and dependency-failure behavior designed?
- [ ] Have concurrency states, retries, event replays, and bypass possibilities been reviewed?
- [ ] Does the control have an owner, requirements, acceptance criteria, and operational plan?
- [ ] Has design effectiveness been evaluated via threat model and architecture review?
- [ ] Is the control actually configured/deployed in the target version/environment?
- [ ] Are positive/negative/failure tests in place verifying **no unauthorized side effects occur**?
- [ ] Does evidence include build, config, environment, timestamp, verifier, and limitations?
- [ ] Have fixed findings been **re-tested** and residual risk reassessed?
- [ ] Are controls in planned, merged, or not-assessed states prevented from being reported as "verified"?
- [ ] Are logging/detection and corrective/recovery plans in place if prevention fails?
- [ ] Are third-party boundaries and shared responsibilities clearly defined?
- [ ] Are triggers set to review the control when data, permissions, architecture, providers, or threats change?
- [ ] If exceptions remain, do they have authorized approval, expiration dates, and appropriate compensating controls?

A checklist is a quality-assurance aid, not a substitute for risk analysis, actual testing, or regulations applicable to a specific system.

## 28. Practice Exercises

**Exercise 1 — Control classification.** Distinguish the preventive/detective/corrective/recovery roles of: MFA, anomalous login alerts, backup restoration, post-incident token revocation, parameterized queries, and request rate limiting. Can a single control hold multiple roles?

**Exercise 2 — Blocking point.** An API allows modifying orders; the backend writes to the DB before checking permissions. Identify the risk, propose a new enforcement location, explain transaction/side-effect considerations, and design verification tests.

**Exercise 3 — Valid token, unauthorized action.** Alice and Bob both have valid tokens. Bob submits an order using Alice's account ID. Design the objective, primary control, supporting controls, negative tests, failure conditions, and required evidence.

**Exercise 4 — Overprivileged worker.** A worker only needs to read one secret yet holds permission to read all secrets and write all audit logs. Analyze the blast radius, design IAM controls, a revocation plan, and runtime permission tests.

**Exercise 5 — CI/CD bypass.** The pipeline passes SAST, yet production still accepts manual artifact deployments from personal accounts. Identify the missing preventive control, risk, requirements, evidence, and remediation steps.

**Exercise 6 — Retries and idempotency.** Two workers process the same event; the provider times out after receiving the command. Design a preventive solution against duplicate financial impact, list states that cannot be conclusively determined, and outline reconciliation.

**Exercise 7 — Fail open / fail closed.** The authorization service loses connectivity. Evaluate both options for (a) reading a public announcement page and (b) modifying transfer limits; state business impact, security objective, and verification.

**Exercise 8 — Evidence gap.** A team states "we have a secret manager so credentials are safe" without reviewing IAM or operator access. Write an accurate assurance statement, limitations, and the list of additional evidence needed.

**Exercise 9 — Prevention and monitoring.** A system has a control blocking repeated wrong-password logins. Add necessary detective/response controls and explain why automatic account lockout alone should not be relied upon in every scenario.

**Exercise 10 — Release decision.** In a new release, 20 security tests pass, but a test updating another tenant's schedule fails. Build a risk–control–evidence table, propose remediation, and draft a summary for the risk owner outlining the decision required.

## 29. Conclusion

A **preventive control** is a measure aimed at **stopping unauthorized behavior or harmful events from completing within a defined scope**, particularly before data, transactions, permissions, or configurations are impacted. Preventive controls can be technical mechanisms, process-enforced policies, or a combination of defense layers.

In **SECURITY_SECURITY_ASSURANCE**, a preventive control delivers value when it is traceable across **asset → risk → control objective → enforcement point → requirement → implementation → testing/audit → evidence → residual risk assessment**. Merely "enabling" or "designing" a control is insufficient; it must be proven to operate on **the right paths, the right version, and under risk conditions**, while recognizing limitations and coordinating with detection, response, correction, and recovery to sustain continuous assurance.

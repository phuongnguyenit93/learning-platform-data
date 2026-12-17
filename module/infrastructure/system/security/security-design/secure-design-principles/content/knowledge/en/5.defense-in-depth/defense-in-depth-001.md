# What Is Defense in Depth?

## 1. The Concept of Defense in Depth

**Defense in depth** is a security design principle that uses **multiple complementary layers of control** to protect critical assets. When one layer is bypassed, misconfigured, or temporarily unavailable, other layers still have the opportunity to **prevent, contain, detect, and support recovery**.

In secure system design, you cannot place all your trust in a single barrier such as a firewall, API Gateway, user authentication, or database encryption. A valid user can still send an unauthorized request; a token can be stolen; a library can have a vulnerability; a service account can be granted excessive privileges. Defense in depth requires the architecture to still have mechanisms to control risk when these situations occur.

For example, an API storing student data needs to combine:

- **Authentication:** knowing the identity of the principal sending the request.
- **Authorization at the API:** verifying whether the principal has permission for the *specific record*.
- **Privilege limits at the database:** the service account can only perform necessary operations; row/tenant-level controls can be included where appropriate.
- **Data protection:** TLS in transit, encryption at rest, private backup repositories, and restricted decryption permissions.
- **Monitoring, response, and recovery:** detecting anomalous access, revoking sessions or keys, investigating logs, and restoring data when needed.

These layers protect against **different failure modes**. If the API accidentally returns the wrong object while the database still has broad read permissions, disk encryption will not save that data; therefore, you must choose layers capable of actually preventing or containing the threat scenario under consideration.

### 1.1. What Defense in Depth Tries to Achieve

| Objective | Question to Answer | Example |
| --- | --- | --- |
| **Prevent** | Can improper behavior be blocked before causing impact? | Object-level authorization, deny by default, request validation. |
| **Contain** | If a component is compromised, what is the blast radius? | Least-privilege IAM, network segmentation, tenant and service account isolation. |
| **Detect** | When anomalous behavior occurs, who knows and where is the evidence? | Audit logs, cross-scope access alerts, permission and traffic monitoring. |
| **Respond** | Can the attack path be neutralized and spread limited? | Token revocation, credential disabling, workload isolation. |
| **Recover** | Can functionality and data integrity be restored after an incident? | Protected backups, restore drills, business state recovery procedures. |

**Defense in depth does not mean a system is unattackable.** It reduces the probability or scope of success of an attack chain while creating opportunities for detection and recovery. Each layer needs a specific responsibility and evidence that it works.

## 2. Why One Layer of Defense Is Not Enough

Suppose an application deploys HTTPS and requires login. These two measures are helpful, but they do not guarantee that user A can only read A's data:

- **HTTPS** protects the transport channel; it does not determine read permissions for individual records.
- **Successful login** proves identity; it does not prove permission for an object.
- **Hiding a download report button in the UI** does not stop a user from calling the API directly.
- **Database encryption at rest** does not stop an API with decryption permissions from returning the wrong data.

If the `GET /students/{student_id}/results` API only checks whether the caller has a valid token without checking `student_id`, changing the ID can expose someone else's grades. This is an example of **Broken Object Level Authorization (BOLA/IDOR)**. Adding another firewall does not fix a permission check flaw at the business layer.

Defense in depth leads to two mandatory questions during a design review:

1. **If layer X fails or is bypassed, what other layer can protect the asset against the same scenario?**
2. **Are those layers truly independent in terms of permissions, configuration, and failure modes?**

Two mechanisms sharing the same flawed decision can fail together. For instance, if both the Gateway and the API blindly trust the `tenant_id` value sent by the client, "checking twice" still provides no meaningful separation of responsibility. The API layer must rely on verified identity and object access policies rather than repeating an untrusted assumption.

## 3. Visualizing Defense Layers in an Architecture

Consider a multi-tenant learning platform consisting of learners, business services, a database, and a document repository:

```mermaid
flowchart LR
    U["User / Internet"]
    subgraph L1["Edge Layer"]
        G["Gateway / TLS / Rate Limiting"]
    end
    subgraph L2["Identity and Application Layer"]
        A["API: Authentication, Object-Level Authorization"]
    end
    subgraph L3["Internal Service Layer"]
        W["Workload Identity / Network Segmentation"]
    end
    subgraph L4["Data Layer"]
        D[("DB: Least Privilege")]
        O[("Object Storage: Private")]
    end
    subgraph L5["Observability and Recovery Layer"]
        M["Audit / Alerting"]
        B[("Backup / Restore")]
    end
    U --> G
    G --> A
    A --> W
    W --> D
    W --> O
    G -.-> M
    A -.-> M
    W -.-> M
    D -.-> B
    O -.-> B
```

The diagram only illustrates control locations. In practice, a request may go straight from the API to the database or pass through several other services; **every trust boundary** along the path must be evaluated. An arrow does not mean that data or permissions from the caller are automatically trusted.

### 3.1. Typical Defense Layers and Their Responsibilities

| Layer / Scope | Common Controls | What Does It Prevent/Contain? | What Does It Not Replace? |
| --- | --- | --- | --- |
| **People and Processes** | Change approval, MFA for sensitive accounts, training, and access governance | Privilege abuse, mistaken grants, uncontrolled changes | Business authorization checks in each API |
| **Internet Edge** | TLS, rate limiting, risk-based request filtering, route control | Eavesdropping, anomalous requests, certain forms of automated abuse | Resource-level authorization, internal protection if the edge is bypassed |
| **Identity and Session** | Authentication, risk-based MFA, token verification, scope and session limits | Principal spoofing, misuse of sessions/tokens under invalid conditions | Read/write authorization for specific objects |
| **Application and API** | Validation, object-level authorization, business state policies, safe error handling | Unauthorized access, data tampering, feature abuse | Least privilege at the OS, database, or CI/CD level |
| **Network and Service Connectivity** | Segmentation, ingress/egress policies, mTLS where appropriate | Lateral movement, unauthorized service calls, traffic eavesdropping | Business rules inside the service |
| **Runtime and Operating System** | Non-root execution, dropping capabilities, sandboxing, patching, secret protection | Privilege escalation or blast radius expansion when a process is compromised | User authorization over application data |
| **Data and Keys** | Database permissions, encryption, key management, tenant isolation, private storage | Data exposure via overly broad permissions, snapshots, backups, public objects | The API returning wrong data when it holds valid read permissions |
| **Operations and Software Supply Chain** | Least-privilege CI/CD, artifact control, configuration checks, logging, and response | Unauthorized changes, malicious software, configuration drift | Ensuring every application control is correct |
| **Recovery** | Isolated backups, restore testing, incident response procedures | Prolonged data loss, disruption after destruction | Preventing information leaks that have already occurred |

Not every system necessarily needs every technology in the table. The set of controls should be chosen based on **risk, data sensitivity, privileges, attack paths, and operational requirements**.

## 4. Classifying Defense Layers by Function

Placing layers by architectural location helps visualize the request path; organizing them by **function** helps uncover gaps in defensive capability.

| Control Type | Primary Behavior | Example | Verification Method |
| --- | --- | --- | --- |
| **Preventive** | Blocks or impedes improper behavior before impact occurs | Authorization checks, default `deny` configuration, network restrictions, data encryption | Attempt unauthorized access, inspect enforced rules |
| **Detective** | Identifies signs or events that have already occurred | Sensitive operation logs, unusual login alerts, IAM change tracking | Generate test events and observe the alerting system |
| **Containment** | Reduces the spread when a component is already compromised | Environment separation, dedicated service accounts, network policies, quotas | Simulate a compromised workload and attempt out-of-scope access |
| **Responsive** | Stops ongoing activity and preserves evidence | Token revocation, key disabling, component isolation, investigation | Incident drills and verifying permissions to execute response actions |
| **Recovery** | Restores services and data to a verified state | Immutable backups where appropriate, independent restoration, RTO/RPO plans | Restore drills and integrity verification |

A single control can serve multiple functions, but that **does not mean it is complete**. Rate limiting helps reduce some forms of abuse, yet it is not a mechanism to prevent all DoS attacks. Audit logs can aid investigations, yet without alerts or responders, an incident may not be detected in time.

### 4.1. Defense in Depth vs. Multiple Copies of the Same Control

**Multi-layered** does not simply mean installing two tools with the same capability. Consider three cases:

- Installing two filters at the same Gateway, both relying on one flawed rule: abuse resistance may not increase significantly.
- Enforcing TLS on client → Gateway and Gateway → backend: two hops are protected against eavesdropping across two network domains; authentication and authorization are still required at the backend.
- Checking permissions at the API **and** restricting the service account's permissions at the database: the two layers can contain different types of failures; if the API is abused, the DB account still should not have full administrative privileges.

When speaking of **independent** layers, you must consider at least: do they share the same untrusted data source, the same configuration, the same credential, or the same administrator? Is there a shared weakness that could cause both to fail? Not every control is completely independent, but shared dependencies must be explicitly documented in the risk assessment.

## 5. Connecting Defense in Depth with Other Secure Design Principles

Defense in depth works effectively when combined with core principles:

### 5.1. Least Privilege: Limiting Permissions If One Layer Is Bypassed

A `Notification Worker` that only needs to read a notification queue and call an email provider should not by default have permission to read grade tables, access admin accounts, or delete backups. If the worker is exploited, a service account with only minimal permissions reduces the scope of affected assets.

Least privilege must apply to **users, applications, service accounts, CI/CD, secrets, and administrative operations**. Identity authorization at the Gateway does not replace permission limits at the workload or database level.

### 5.2. Secure Defaults: A Safe Starting Point

New accounts, new endpoints, new buckets, and new workloads should start in a **private/deny by default** state, opening only the behaviors required for approved functionality. This is the foundation so layers take effect immediately upon deployment, before manual configuration occurs.

### 5.3. Fail Securely: One Layer's Failure Must Not Become a Bypass Path

If the authentication service cannot determine permissions due to a timeout, sensitive APIs must deny or return a controlled error; they must not fall back to `allow`. If a TLS handshake fails, the client must not fall back to plaintext. If KMS is unavailable, the program must not use a hardcoded fallback key and continue processing real data.

### 5.4. Complete Mediation: Checking at Every Access Path

Not only `GET /reports/{id}`, but also exports, batch jobs, GraphQL resolvers, caches, administrative paths, and webhooks can access the same data. Defense in depth fails if a secondary path bypasses a critical control.

### 5.5. Minimizing Attack Surface

Disabling test endpoints, restricting ports, removing unused credentials, avoiding wildcard IAM grants, and publishing only necessary APIs result in **fewer paths to attack**. This is often a cheaper and clearer risk-reduction measure than adding numerous detection tools onto an overly open system.

### 5.6. Trust Boundaries: Where Verification Responsibility Changes

A request going from browser to Gateway, from Gateway to service, from service to database, or to a partner each introduces new trust assumptions. Internal data can also be spoofed or replayed. Every boundary must define: **who sends, who receives, what permissions are required, what data is trusted, and what control re-verifies it**.

## 6. Illustrative Scenario: Protecting Student Grade Records

A multi-tenant platform has a `Learning API` serving grades via the endpoint `GET /grades/{grade_id}`. Users must log in, but they can modify `grade_id` in the URL. The database uses a single read/write account for all tenants; data is encrypted at the volume level.

**Threat scenario:** logged-in user A attempts to view user B's grades. If the application only checks for a valid token, A can mistakenly read B's data, even though the system uses HTTPS and volume encryption.

Appropriate layering approach:

| Layer | Specific Responsibility | What If This Layer Fails? |
| --- | --- | --- |
| **Identity** | Verify token, issuer, audience, expiration, and appropriate session/role | Not sufficient to distinguish A's grades from B's; object-level authorization layer is needed |
| **Learning API** | Check that A has permission to view the *specific grade record* and belongs to the right tenant | Must restrict queries/credentials on the data side and detect anomalous operations |
| **Database** | Restrict operations, schemas/views, and tenant scope where the architecture supports it; avoid admin accounts | Limits the blast radius of the service account |
| **Storage and Backups** | Encryption, private access, least privilege, copy access controls | Reduces exposure via snapshots or copies unrelated to the API |
| **Observability** | Audit sensitive access and detect anomalous cross-scope queries | Supports detection/investigation, but does not replace blocking mechanisms |
| **Response** | Revoke sessions/keys, restrict accounts, fix rules, and assess exposed data | Reduces further impact and supports recovery |

### 6.1. Request Handling at the API

A **pseudocode** processing flow:

```python
def get_grade(request, grade_id):
    actor = verify_identity(request)
    if actor is None:
        raise Unauthorized()

    # tenant_id must come from the verified identity context.
    grade = grades.find_one(
        id=grade_id,
        tenant_id=actor.active_tenant_id,
    )
    if grade is None:
        raise NotFound()

    decision = policy.can_read_grade(actor, grade)
    if decision is not True:
        # DENY, UNKNOWN, and authorization check errors all disallow reading.
        raise Forbidden()

    audit.record_access(actor, "grade.read", grade.id, "allowed")
    return serialize_visible_fields(actor, grade)
```

This is an example illustrating the concept, not production-ready code. You must implement error handling, safe logging, avoid leaking resource existence through responses, check other access paths, and verify all tenant/permission values from a trusted source. If high data control is required, database-level scope controls such as row-level security can be used according to a reviewed design; this **complements** rather than exempts business authorization checks at the API.

### 6.2. Verifying with Both Valid and Unauthorized Cases

| Test Case | Expected Result |
| --- | --- |
| A views a grade record authorized for A | Succeeds; returns only the allowed fields. |
| A views a `grade_id` belonging to B in the same tenant without permission | Denied; does not reveal B's data. |
| A views a record belonging to another tenant | Denied, even if the ID is known. |
| Expired token, tampered signature, or wrong audience | Not authenticated; does not query/return sensitive data. |
| Authorization service unresponsive | Does not fall back to allow; error is logged appropriately. |
| API's DB account attempts to drop tables or read unnecessary schemas | Blocked according to granted permissions. |
| Another account attempts to read backups of the grade table | Blocked at the storage layer and key management permissions per policy. |
| Anomalous reading behavior occurs continuously | Verified monitoring/alerting events are generated with a handling procedure. |

The strongest evidence is not simply having a "six-layer" diagram, but **knowing which failure mode each layer prevents and being able to test that the attack path remains blocked or contained when a single layer is insufficient**.

## 7. Second Scenario: Compromised Worker

Suppose a service receiving assignment submission files calls a worker to convert formats and save results. The worker uses a third-party file-processing library and has permission to read input files, write output files, and call several internal APIs.

If the library has a vulnerability and an attacker takes control of the worker process, the layers should operate as follows:

1. **Before processing:** validate input type/size, restrict upload invocation paths, and scan files based on risk; this layer reduces risk but does not guarantee every malicious file is blocked.
2. **At runtime:** run the worker as an unprivileged user, do not mount administrative sockets, and restrict filesystem access and required capabilities.
3. **At the network:** the worker is only allowed to connect to storage and services needed for the task, not freely reach the entire internal network.
4. **At service permissions:** a dedicated credential with permission only to read the designated source and write outputs to the target area; no permission to delete backups or modify IAM.
5. **At data:** separate storage areas per tenant and check permissions at the URL-issuing or metadata service.
6. **At observability/response:** detect anomalous outbound traffic, isolate the workload, revoke secrets, and investigate what data may have been read.

**Practical limitation:** if a legitimate worker has permission to read files across a broad scope, an attacker controlling the worker can exploit those very legitimate permissions. Therefore, you must narrow the scope of each job, credential lifetime, and the amount of data accessible at once. Adding an input file scanner cannot compensate for overly broad worker privileges.

## 8. Designing Defense Layers from a Threat Model

Do not start with the question "what additional tools should we buy?", but start with **assets, scenarios, and conditions to protect**.

### Step 1. Identify Assets and Consequences

Specify which data, transactions, functions, or administrative privileges are valuable; classify sensitivity and impact if read, modified, deleted, manipulated, or disrupted. For example: grades, payment information, signing keys, tenant data, and submission recovery capability.

### Step 2. Map Data Flows and Trust Boundaries

List entry/exit points, identities and credentials of each component, service call paths, queues, webhooks, DBs, object storage, logs, backups, and CI/CD. Mark where trust changes. You must consider **operational and background processing paths**, not just browser requests.

### Step 3. Build Concrete Threat Scenarios

Examples:

- A user guesses an ID and accesses unauthorized resources.
- A valid access token is stolen and used to bulk-export data.
- A worker's service account is leaked and used to move laterally to another database.
- An admin or deployment pipeline misconfigures a bucket as public.
- Ransomware or operator error deletes data and backups.

STRIDE (Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege) can be used to prompt scenarios; business context and practical prioritization must be added.

### Step 4. Set Testable Security Objectives

Write protection conditions rather than just naming technologies. For example:

> `OBJ-GRADE-01`: All grade read or export operations must be restricted by verified user, specific permission, and verified tenant; no public access path or background processing path may bypass policy; unauthorized attempts must be denied and leave appropriate evidence.

A related objective could be "if the worker is compromised, the worker's account cannot read grade tables outside its scope or modify deployment permissions." A broad objective must be broken down into clear requirements for each component.

### Step 5. Select Complementary Layers and Differentiate Failure Modes

Map a scenario across layers **before, at, and after the point of exploitation**:

| Question | Example Answer |
| --- | --- |
| What prevents the behavior right at the entry path? | Session checks and object-level permissions at the API. |
| If the application has a vulnerability, what limits remain? | Least-privilege DB role, tenant-scoped policies, restricted network. |
| If a service account is exposed, what is the blast radius? | Dedicated per-workload credentials with appropriate scope and lifetime. |
| If an attack has occurred, how is it detected? | Audit logs free of secrets, alerts on bulk operations. |
| Once detected, how is it isolated/revoked? | Operational capability to invalidate tokens and isolate workloads. |
| If data is modified or deleted, how is it recovered? | Protected copies and rehearsed restores. |

If all layers call a shared authorization service, you must also consider the case where that service is misconfigured or unavailable. The goal is not to make every layer operate completely independently, but to **clearly know the shared dependencies and avoid creating a default-allow path when they fail**.

### Step 6. Assign Owners, Acceptance Criteria, and Evidence

A defense layer is only considered effective when it has an accountable owner and a verification method. A short template can be used:

```text
Asset / Threat scenario:
Security objective:
Trust boundary:
Control 1: goal, location, owner
Control 2: goal, location, owner
Control 3: detection, response, or recovery
Shared dependencies / assumptions:
Positive test:
Negative / failure test:
Evidence and test date:
Residual risk / risk acceptor:
```

Integrate configuration checks into CI/CD or IaC where appropriate, test authorization and error handling at the API, test IAM/database permissions, and run response/recovery drills. Scenarios change when adding new endpoints, tenants, microservices, partners, or permissions, which must trigger a review update.

## 9. Common Misconceptions and Pitfalls

### "Adding more tools automatically makes it safer"

More layers can increase cost, complexity, latency, and operational burden. Layers without clear objectives can overlap, create noisy alerts, or introduce conflicting configurations. Prioritize **controls that are effective against real scenarios** and verification evidence rather than counting tools.

### "Having a WAF and firewall is enough"

A WAF does not fully understand a user's business permissions and cannot guarantee blocking every exploit. The endpoint `/grades/other-user-id` can be a completely normal HTTP request syntactically. Object-level authorization must reside where sufficient business context exists.

### "Encrypting data means access control is protected"

TLS and disk encryption protect against specific risk types. If an API or service account is authorized to read plaintext data and behaves improperly, encryption does not prevent unauthorized data return. Access checks, permission limits, and export path controls are required.

### "The internal network is always trustworthy"

Compromised workloads, leaked credentials, or misconfigured network policies can turn internal services into attack paths. Service identities must be verified, connection permissions restricted, and authorization enforced at the called resource.

### "Checking twice equals two independent layers"

Two services both trusting a client-submitted `is_admin=true` claim share the same trust flaw. Each layer must make decisions based on verified data and its own responsibilities; if sharing a policy source, the shared dependency risk must be assessed.

### "Prevention is all we need; no need to prepare for compromise"

Every preventive layer has limits. Lacking logs, credential revocation procedures, backups, and restore drills turns a small flaw into a prolonged incident. Defense in depth requires **detection, response, and recovery** capabilities.

### "With multiple layers, we don't need to patch vulnerabilities"

Compensating controls only reduce part of the risk; they do not automatically replace fixing source flaws, updating libraries, reducing the attack surface, or addressing root causes. Residual risk must be documented and evaluated.

## 10. Evaluating Effectiveness and Balancing Costs

Defense in depth is useful when it can answer **how safe do we remain if one layer fails?** Review criteria:

| Criterion | How to Evaluate |
| --- | --- |
| **Scenario coverage** | Does every high-priority scenario have preventive/containment layers and appropriate detection/response plans? |
| **Relative independence** | Do layers share the same credentials, assumptions, data sources, or error-prone configurations? |
| **Fail-secure capability** | Does a failure in the policy engine, KMS, TLS, network, or logging create an unauthorized access path? |
| **Blast radius** | What can a compromised account or container read/modify outside its assigned task? |
| **Detectability** | Is there evidence for investigation and are alerts tested? Is someone accountable for responding? |
| **Recoverability** | Are backups restorable without relying entirely on compromised credentials? |
| **Cost and operations** | Are latency, false positives, configuration complexity, and on-call capacity proportional to the risk? |

You can track the pass rate of unauthorized access tests, unapproved wildcard roles, alert handling time, credential revocation time, restore drill results, and configuration drift from baseline. Metrics must drive improvement actions; **the number of layers or alerts** alone does not prove a system is secure.

A layer can increase latency or introduce availability risk. For example, inserting a synchronous check into every request requires timeout design, scalability, and error handling paths, while ensuring **no sensitive permissions are granted when verification fails**. Security and availability risks must be evaluated together.

## 11. Applied Exercise

An online learning system has the following components:

- `Public Gateway` receives requests from the Internet.
- `Document API` serves course materials and student submissions.
- `Document Store` holds files for multiple schools (tenants).
- `Conversion Worker` reads submitted files to convert formats.
- `Audit Service` records access events.

Currently, the Gateway checks that the user is logged in, but `Document API` simply takes `file_id` and returns the file. The worker uses a credential with read/delete permissions across all buckets. Buckets are encrypted at rest, and alerting only monitors HTTP 500 errors.

**Tasks:**

1. Identify at least three places where a current defense layer can be bypassed or fails to cover the right scenario.
2. Write a security objective protecting files across tenants.
3. Propose at least one preventive layer at the API, one containment layer at storage/worker, one detective layer, and one response plan.
4. Give an example of a **shared dependency** that causes two seemingly independent layers to fail together.
5. Write two negative tests, one failure test, and one recoverability test.

### Suggested Solution

| Component / Layer | Design Change | Evidence |
| --- | --- | --- |
| **Document API** | Authorize on `file_id`, verified user, permissions, and tenant; all download/export paths enforce checks. | Tenant A user downloading tenant B file is denied; authorized user downloads assigned file. |
| **Document Store** | Private buckets, service account permissions scoped to resources/operations, verify signing URL policies if any. | Anonymous identities and out-of-scope service accounts cannot download/delete files. |
| **Conversion Worker** | Dedicated credential, read only needed source / write needed destination, unprivileged runtime, restricted network paths. | Worker attempts to delete buckets, read out-of-scope files, and modify IAM are all denied. |
| **Audit/Detection** | Log download actions, tenant, principal, object, and outcome; alert on bulk or unauthorized access. | Generate test requests and confirm signals/alerts are handled. |
| **Response/Recovery** | Ability to isolate worker, revoke credentials, and restore deleted/tampered files from protected backups. | Response drill, file restoration, and post-restore permission verification. |

**Shared dependency example:** Both Gateway and Document API trust a self-declared `tenant_id` in a header. Both might "check tenant" yet fail together when the header is forged. Tenant must come from verified identity/permissions, the actual object must be checked, and an independent data-layer permission restriction should be considered.

**Failure test:** when the authorization system is unavailable, sensitive file download paths must return a controlled error and not fall back to allow. **Recovery test:** delete a test file in a safe environment, restore from a copy with restricted permissions, and verify content and access permissions after restoration.

## 12. Checklist When Reviewing a Defense-in-Depth Architecture

- [ ] Critical assets, consequences of disclosure/modification/deletion, and owners are identified.
- [ ] Data flows, trust boundaries, and machine/human identities are documented.
- [ ] Each critical risk scenario has a clear protection objective and is prioritized by impact.
- [ ] Appropriate controls exist at the edge, application, data, and privileged components.
- [ ] Complementary controls mitigate **different failure modes**, rather than just repeating the same assumption.
- [ ] Deny by default, least privilege, and fail-secure error paths are applied.
- [ ] New resources do not open ports, permissions, or public data stores beyond approved needs.
- [ ] Negative tests exist at every sensitive access path along with tests for security dependency failures.
- [ ] Logs/alerts are sufficient for detection without recording unnecessary secrets or sensitive data.
- [ ] Means exist to isolate, revoke credentials, investigate, and recover; at least one relevant scenario has been tested.
- [ ] Shared dependencies, limitations of each layer, and residual risks are documented.
- [ ] Design decisions are re-evaluated when adding new endpoints, services, tenants, integrations, or permissions.

**Key takeaway:** Defense in depth is the practice of **distributing protection responsibilities across attack paths and trust boundaries**. A good architecture does not stop at saying "we have many layers," but specifies which asset each layer protects, what happens if that layer fails, and how to prove other layers still prevent, contain, detect, or support recovery. This mindset helps evaluate architectural decisions before deployment and reduces impact when a security assumption no longer holds.

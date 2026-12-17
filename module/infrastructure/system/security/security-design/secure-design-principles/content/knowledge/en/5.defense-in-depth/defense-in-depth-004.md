# Avoiding a Single Point of Complete Compromise

## Learning Objectives

After this lesson, you will be able to:

1. Explain how a **single point of complete compromise** (a compromised point that can lead to total loss of control) differs from a *single point of failure* (a point whose failure disrupts service).
2. Identify concentrations of privilege, secrets, data, and control authority that allow multiple defense layers to be bypassed together.
3. Design **defense in depth** with multiple barriers featuring independence, permission limits, trust segmentation, and narrowed blast radius.
4. Evaluate **common-mode failure** cases: measures that seem independent yet share an identity, key, control plane, or security assumption.
5. Validate via concrete compromise scenarios and document architectural decisions, trade-offs, and residual risks prior to deployment.

## 1. The Architectural Problem: One Link Compromised, Entire System Compromised

In the **Defense in depth** chapter of secure design, the purpose of multiple defense layers is to make an attack harder to succeed **and** limit consequences if one layer has already failed.

Suppose a multi-tenant document management platform has three layers that appear secure:

- The Gateway checks login tokens.
- The API checks user roles.
- The database allows connections only from a private network.

Yet if the API uses **a database account with full read, write, and delete permissions across all enterprises**, while also accessing all secrets and cloud admin accounts, achieving code execution on the API could let an attacker bypass all three layers. Those layers mainly prevent unauthorized external access; they do not restrict the API's own privileges after compromise.

That concentration is a candidate **single point of complete compromise**: a component, identity, secret, or control point whose compromise can become a sufficiently short path to break most critical security guarantees.

This concept is an **architectural risk analysis approach**, not a standardized security label with rigid boundaries. "Complete" must be defined relative to specific assets and systems: all tenants, all sensitive data, the entire production environment, or even auditing and recovery functions.

> **Core question:** If just one server, service account, key, controller, or deployment pipeline is compromised, what independent boundaries must an attacker still cross to control the most critical assets?

If the answer is "no boundaries remain," the system must be redesigned to restrict privilege scope or add independent control layers.

### 1.1. Distinguishing Single Point of Failure from Single Point of Complete Compromise

| Situation | Focus | Example | Remediation Direction |
| --- | --- | --- | --- |
| **Single point of failure (SPOF)** | Availability when one component stops working | A single server fails, making the API unresponsive | Redundancy, failover, backups, recovery |
| **Single point of complete compromise** | Confidentiality, integrity, and control when one point is compromised | One admin key allows reading every tenant, editing IAM, and deleting logs | Least privilege, isolation, separation of duties, independent control layers |
| **Common-mode failure** | Multiple layers fail together due to a shared dependency | Gateway and API both trust a leaked JWT signing secret | Separate dependencies/keys, restrict permissions, monitor and respond to secret leaks |

Adding API replicas can improve availability but **does not narrow permissions** if all replicas use the same admin key. Conversely, separating permissions and data stores can shrink the compromise scope yet not prevent outages if all services rely on one unrecoverable control plane.

## 2. Defining What "Complete Compromise" Means for Your System

Before selecting protection measures, define the assets and loss-of-control criteria. Otherwise, a team can only count defense layers without knowing what they protect.

For a multi-tenant SaaS:

| Asset / Capability | Consequence of Losing Control | Inspection Question |
| --- | --- | --- |
| Document data | Reading or altering every tenant's documents | Can any identity read all data without crossing an additional boundary? |
| Identities and permissions | Creating admin accounts, granting privileges, impersonating users | Can a single key or account self-grant every permission? |
| Encryption keys and secrets | Decrypting data, signing tokens, or connecting to all dependencies | Are production secrets concentrated in one process or a store lacking purpose-based access control? |
| CI/CD and artifacts | Replacing code, config, or images across the entire system | Can a single pipeline token deploy every service and edit policies? |
| Auditing system | Erasing traces, hiding actions | Can a suspected actor simultaneously disable and delete its own logs? |
| Backups and recovery | Destructive deletion, encryption, or tampering with recovery data | Can a routine operational account delete both primary data and backups? |
| Network and control plane | Opening paths to other data/privilege zones | Can a single network misconfiguration break all remaining boundaries? |

A compromise need not destroy every asset to be severe. Prioritize by business impact: leaking data for one sensitive customer can be catastrophic even before reaching "complete" compromise.

## 3. Defense in Depth Does Not Mean Stacking Layers Sharing the Same Weakness

Defense in depth is often illustrated as concentric rings. Yet **layer count does not automatically equal strength**. The more important question is whether bypassing one layer helps bypass the others.

### 3.1. Three Criteria for Evaluating Independence

A defense layer helps reduce the risk of complete compromise when:

1. **It does not rely entirely on the same trust evidence.** For example, two checks using the same client-submitted role string are not two independent controls.
2. **It is enforced at a boundary that a potentially compromised component cannot easily alter or bypass.** A compromised service must not be allowed to modify its own network policies or database grants.
3. **It has its own permission scope and monitoring mechanism.** Compromising one account must not implicitly grant permission to read all secrets, assign new roles, and delete all traces.

Independence is only **relative**: layers may still share physical infrastructure, an IdP, a key distribution system, or an administrative team. Architects should document shared dependencies and assess risks rather than claiming layers are "completely independent."

### 3.2. Example: Three Layers Sharing One Failure Point

Suppose both the Gateway and the Document API read the same `isAdmin` field from a token forgeable because a shared signing key leaked; meanwhile, the API's DB account has permission to read all records.

```mermaid
flowchart LR
    X["Shared token signing key leaked"]
    T["Forged token with isAdmin"]
    G["Gateway trusts token"]
    A["API trusts same claim"]
    DB[("Full-privilege DB account")]
    ALL["All tenant data"]
    X --> T --> G --> A --> DB --> ALL
```

Checking the same token twice does not guarantee two independent pieces of evidence. A private network does not stop an API that already holds permission to connect to the database. Remediation must change **permissions and boundaries**, not just add another claim read.

### 3.3. Signs of Common-Mode Compromise

- Multiple services share **the same admin account**, secret, or overly broad IAM role.
- Gateway, API, and workers can modify the security policies protecting themselves.
- One repository/pipeline can modify application code, IAM, network, audit policies, and backups without independent approval gates.
- All backups share credentials that allow deleting both primary data and copies.
- An intermediary service issues identities or access capabilities without verifying permissions on the target resource.
- Multiple permission-checking layers depend on the same data that the requester can self-declare or alter.
- Emergency access privileges exist permanently without tracking or revocation.

## 4. Designing Boundaries So One Component Does Not Hold All Authority

A multi-tenant document architecture can separate the following responsibilities:

- **Gateway:** verify session/token validity and apply request limits; do not unilaterally authorize all data types when lacking resource context.
- **Document Service:** apply policies to specific actions and documents.
- **Data Access Boundary:** restrict how services access data, read/write rights, and tenant scope; where appropriate, separate database roles, schemas, databases, or data access services.
- **Authorization/Policy Service:** manage and evaluate permission decisions from trusted data, with restricted policy-modification rights.
- **Key Management:** control key usage with specific identities and purposes; ordinary services must not have permissions to export full keys.
- **Audit Pipeline:** store sensitive events in a system that regular application accounts cannot arbitrarily alter/delete.
- **Administration/Deployment Plane:** separate operational and deployment permissions with review and auditing.

```mermaid
flowchart LR
    U["User"]
    G["Gateway<br/>Auth + Quota"]
    S["Document Service<br/>Object-Level AuthZ"]
    P["Policy Service<br/>Permission Decisions"]
    DA["Data Access Boundary<br/>Dedicated Identity and Scope"]
    DB[("Document Data<br/>Partitioned / Scoped Permissions")]
    A[("Audit Store<br/>Controlled Append")]
    K["Key Service<br/>Narrow Key Usage"]
    CP["Control Plane<br/>Admin and Deployment"]

    U --> G --> S
    S --> P
    S --> DA --> DB
    S --> K
    S -->|"Data-scoped events"| A
    CP -. "Reviewed and authorized changes" .-> P
    CP -. "Controlled deployment" .-> S
```

The diagram only shows **proposed control points**, not proof of operational independence. When evaluating, answer: Who administers each component? Who owns the secrets? Can a compromised service call an admin path to grant itself more permissions? Can the control plane be steered using the application's own token?

### 4.1. Trust Boundaries Must Be Enforced, Not Just Drawn

Boundaries such as Internet → Gateway, Gateway → API, API → data store, production → backups, and application → management plane all require enforcement mechanisms: authentication, authorization, connection restrictions, target verification, data partitioning, network policies, or independent controls.

An internal IP address is **not** proof of identity. Likewise, "all requests pass through the Gateway" is an assumption requiring verification; webhooks, queue consumers, background tasks, maintenance jobs, or legacy APIs may take other paths.

### 4.2. Least Privilege Across Space and Time

Least privilege must constrain:

| Dimension | Question | Design Direction |
| --- | --- | --- |
| **Who** | Which identity is exercising the permission? | Dedicated service identities and operational accounts; no shared root |
| **What** | Does it need read, write, delete, or admin? | Task-scoped action permissions, avoid wildcards |
| **Which resource** | One document, one tenant, one region, or all data? | Resource/tenant scoping, data segmentation |
| **When** | Does the permission need to persist long? | Short-lived tokens, just-in-time grants, and revocation |
| **From where / how** | Which channels are allowed? | Peer verification on receiving side, network/egress limits |
| **Who can change permissions** | Can it escalate its own privileges? | Separate runtime permissions from policy, IAM, and control plane edits |

Not every system can enforce per-document grants at the data layer. Where infeasible, the team must state the residual risk of a shared DB account, add controls at other layers, and maintain a roadmap to narrow broad privileges.

## 5. End-to-End Scenario: Preview-Generation Service Compromised

Suppose users upload PDF files. A worker generates preview images using a file-processing library. The file may contain malicious input, and the library may harbor a remote code execution vulnerability.

### 5.1. Design Allowing Lateral Spread

```text
Malicious PDF
    ↓
Worker compromised
    ↓
Environment variables hold full-privilege service account credentials
    ↓
Read/modify all documents + access other secrets + disable/delete logs
    ↓
Nearly the entire platform impacted
```

When the worker is the only point that must be compromised, authentication layers at the UI and Gateway offer little help. The worker **already sits behind those layers** and uses a broadly trusted identity.

### 5.2. Design to Contain Scope When the Worker Is Compromised

| Control Area | Architectural Decision | Which Risk Is Limited? |
| --- | --- | --- |
| Job permissions | Worker can only read the input file and write output for the specific job | Cannot arbitrarily query all documents |
| Service identity | Dedicated identity without IAM or policy modification rights | Cannot self-grant admin permissions via valid APIs |
| Network | Only calls services/destinations needed for the task | Reduces lateral movement and control plane access |
| Process | Appropriate sandboxing and OS/container privilege limits | Restricts access to host resources |
| Resources | Timeouts, quotas, isolated worker pools, concurrency limits | Reduces cascading failures and resource exhaustion |
| Keys/secrets | Do not issue unneeded keys to the worker | Reduces leaked data and capabilities upon worker compromise |
| Auditing | Store critical logs where the worker account cannot delete them | Preserves evidence for detection and investigation |
| Recovery | Ability to stop, revoke permissions, and replace the worker independently | Reduces compromise duration and impact on primary APIs |

Important note: **job-scoped permissions are only strong when enforced outside the worker**. If the worker holds an all-powerful key and merely sets an `allowedDocumentId` variable itself, an attacker controlling the worker can modify the variable or skip the check. Data boundaries must genuinely restrict credentials, grants, or access requests at the data store.

### 5.3. Narrow-Scope and Time-Limited Grants

One approach is issuing a temporary **capability**/grant permitting only reading a single object or writing to a specific output location:

```json
{
  "audience": "document-store",
  "action": "document:read-for-preview",
  "tenant_id": "tenant-A",
  "document_id": "doc-123",
  "expires_in_seconds": 120
}
```

This is an **illustrative structure**, not a production-ready security token. The grant issuer must verify the job and requester's permissions; the data store must verify the grant's signature/validity, audience, action, resource, and expiration. The worker must not hold the secret to sign unlimited grants itself.

Short-lived grants reduce exposure window and scope, though if the worker is compromised while a grant is active, the attacker can still access the granted resource. Combine with volume limits, monitoring, revocation, and risk-appropriate handling of sensitive data.

## 6. Multi-Layer Authorization Example: Knowing the Extent of Independence

Consider a document-reading endpoint in a multi-tenant application. Checking permissions in the service and enforcing tenant constraints in the query provide solid defense against ordinary coding bugs:

```ts
type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
};

async function readDocument(
  principal: VerifiedPrincipal,
  documentId: string
) {
  // principal is constructed only from server-verified authentication info,
  // never taken directly from client-sent body/query.
  if (!principal.userId || !principal.tenantId) {
    throw new UnauthorizedError();
  }

  const document = await documentRepository.findOne({
    id: documentId,
    tenantId: principal.tenantId
  });

  if (!document || !(await documentPolicy.canRead(principal, document))) {
    throw new NotFoundError(); // Avoid leaking existence of unauthorized documents
  }

  return document;
}
```

This snippet is **illustrative pseudocode**. It combines two conditions: querying within the tenant and checking permissions on the resource. Yet both depend on the same `principal.tenantId`, the same running code, and the repository's permissions.

Therefore:

- If there is simply a "forgot permission check" bug in one API branch, the query's tenant constraint can reduce damage.
- If `principal` is constructed from spoofed data, both checks can be fooled together.
- If the API process is compromised **and** the DB account holds full privileges, an attacker can bypass both code checks and query directly.

To defend against stronger scenarios, additional independent boundaries may be needed: restricted DB credentials, data partitioning, a data-access service verifying grants not self-issued by the API, or storage-layer access policies. **Genuine independence** must be assessed within the concrete threat model.

### 6.1. Understanding the Limits of Row-Level Security

In database management systems supporting **Row-Level Security (RLS)**, policies can restrict rows by tenant. This is a useful layer, particularly against missing filter clauses in application queries.

However, if a compromised service can arbitrarily set tenant context or uses an account bypassing RLS, this layer **does not independently isolate against full malicious code execution on the service**. You must examine owner roles, bypass privileges, how verified identity reaches the data layer, connection isolation, and limits on application privileges.

For highly sensitive data, separating databases or accounts per tenant/tenant-group can create a stronger boundary, though at the cost of operational, migration, and key management complexity. Decisions must rest on risk and verifiability, not merely the RLS feature name.

## 7. Do Not Forget the Control Plane and Policy-Change Permissions

A system may protect the data path very well yet allow CI/CD accounts, management systems, or operators to alter every barrier. Then, the **control plane** becomes a path around the **data plane** defenses.

Privileged operations requiring separate scrutiny:

- Creating or modifying IAM roles, service accounts, policies, and database permissions.
- Modifying admission policies, network rules, ingress, or firewalls.
- Deploying new images, changing environment variables, or altering secrets.
- Granting usage permissions, rotating, or deleting encryption keys.
- Disabling, altering/deleting audit logs; changing retention policies.
- Deleting backups, modifying recovery configurations, and failover zone access permissions.

### 7.1. Separation of Duties and Restricting Administrative Paths

Measures that can be combined:

1. **Separated roles:** runtime accounts cannot modify IAM permissions, security configurations, or the pipeline that provisioned them.
2. **Approval for sensitive changes:** altering high privileges, network configs, keys, or policies requires risk-appropriate review; where appropriate, require two independent parties.
3. **Just-enough and time-bound privileges:** emergency privileges are provisioned with purpose, logging, and revocation.
4. **Protecting the deployment pipeline:** restrict who can modify workflows, artifacts, security variables, and release branches.
5. **Separate audit trail:** restrict the ability of application/CI accounts to erase evidence of their own actions.
6. **Checking actual runtime state:** detect when IAM, network, or runtime are modified outside declared sources.

No process is "unbypassable"; the requirement is that an attack must cross additional auditable privilege boundaries while isolation and recovery options remain intact.

### 7.2. Caution When Sharing an Identity Provider

Centralized identity brings strong manageability yet can become a shared dependency. If an IdP admin account can grant permissions across the entire cloud, CI, and secret stores, apply privileged access management, strong authentication, role separation, scope limits, and monitoring.

"Two authentication systems" are not enough if the same administrator or secret can modify both. When adding a control layer, ask **who has the right to alter or disable that layer**.

## 8. Backups, Keys, and Logs: Three Targets Easily Compromised Together

Some attacks aim not only to read data but also to **erase recoverability and traces**. Therefore, assets outside the primary processing path must be evaluated.

| Asset | Design Prone to Complete Compromise | Scope-Reducing Design |
| --- | --- | --- |
| **Encryption keys** | All services can read/export the same master key | Task-scoped key usage rights, separation of management and usage roles, clear key lifecycle |
| **Secrets** | One secret stored in every container granting system-wide access | Per-workload secrets, narrow scope, access control, and rotation |
| **Audit logs** | Application has write, read, and historical log delete rights | Restricted event-write path, log store with separate permissions and retention policy |
| **Backups** | Same credential can delete primary data and all copies | Separate permissions and retention domains, protection against unintended edit/delete, restore drills |
| **Failover infrastructure** | Standby environment shares all exposed secrets and permissions | Assess independence of identities, keys, delete rights, and activation procedures |

Never claim encrypted data is "safe" if an attacker can seize both the data and decryption privileges. Similarly, having backups does not guarantee recovery if a compromised account can delete all backups.

The objective is to reduce **simultaneous attack paths**: compromising one service must not automatically lead to losing secrets, losing audit trails, and losing recoverability.

## 9. Evaluation Method: Assume One Point Is Compromised

Instead of asking broadly "do we have enough defense layers?", conduct a **compromise-path review** using actual data-flow diagrams and permission tables.

### 9.1. Six-Step Process

1. **Select the target asset:** all-tenant data, production admin privileges, keys, backups, or the logging system.
2. **Pick a compromised starting point:** an API, worker, container, pipeline token, service account, administrator, host, or secret.
3. **Assume the attacker holds the actual permissions of that point:** reading files, calling APIs, using credentials, accessing networks, editing permitted configs.
4. **Trace paths toward the target asset:** which permissions and dependencies carry the attacker to the next step?
5. **Identify boundaries that still block:** is the control independent of the compromised component? Can it be bypassed using already held permissions?
6. **Record results:** blast radius, controls to strengthen, residual risks, and tests to execute.

### 9.2. Single-Point Compromise Test Matrix

| Assumed Compromise | Attacker's Goal | Boundaries That Must Block or Narrow | Required Evidence |
| --- | --- | --- | --- |
| Web/API service | Read all tenants' documents | Scoped DB permissions and data access; resource authorization at independent points | Scoped credential tests; cross-tenant access attempts |
| PDF-processing worker | Steal admin secrets and read out-of-job data | Identity, secret scope, network, job permissions | Runtime permission checks and denied access flows |
| CI/CD token | Alter IAM, delete logs, and deploy all systems | Narrow pipeline permissions, review gates, separate admin accounts | IAM review and tests of prohibited actions |
| Operations account | Delete primary data and all backups | Delete authorization, isolated backups, independent auditing | Controlled deletion and recovery drills |
| Token signing key | Forge platform-wide admin privileges | Audience, scope, and time limits; resource policies; revocation/key rotation | Out-of-scope token tests and revocation drills |
| A node/container | Access other workloads and control plane | Network segmentation, dedicated identities, OS/container privileges | Network flow tests and unauthorized access attempts |

Protection effectiveness cannot be inferred from a single row in the table. Evaluate multiple starting points as well as **shared dependencies**. For example, a well-scoped API does not prevent widespread impact if a pipeline token can deploy new images and assign broad IAM roles.

### 9.3. Attack Paths and Security "Cut Points"

Each step an attacker must overcome can be modeled as an edge in a graph. Look for **cut points** capable of blocking paths from the compromised point to the target asset.

```mermaid
flowchart LR
    X["Worker compromised"]
    S["Obtain credentials"]
    DB["Access data store"]
    C["Change cloud permissions"]
    L["Delete logs / backups"]
    A["Complete compromise"]
    B1["Block: per-job secrets"]
    B2["Block: resource-scoped DB"]
    B3["Block: runtime IAM cannot edit policies"]
    B4["Block: separate permissions for logs and backups"]

    X --> S
    S --> DB --> A
    S --> C --> L --> A
    B1 -. "Limits" .-> S
    B2 -. "Limits" .-> DB
    B3 -. "Limits" .-> C
    B4 -. "Limits" .-> L
```

In this example, limiting permissions and secrets reduces certain paths after the worker is compromised; protecting logs and backups limits the attacker's ability to hide tracks and destroy data. If a single shared secret can disable all four barriers, that remains the top priority to fix.

## 10. Safe Error Handling and Monitoring Help Limit Damage

Defense in depth applies not only when an attacker actively compromises a system. Bugs in authentication, authorization, configuration, and dependencies can also cause multiple layers to lose effectiveness together.

**Fail securely:** If the authorization system returns an error or cannot verify a signature, sensitive operations must be denied per policy. Never use `catch { return true; }` for permission checks. Pre-defined non-sensitive functions may remain available.

**Secure defaults:** New resources are private by default; service accounts do not receive admin permissions; operational ports are not public. When configuration is missing, the system must not fall back to an open-permission mode.

**Detection and response:** Monitor IAM changes, key usage, out-of-scope data access, unusual network connections, policy edits, and log or backup deletions. Alerts are only useful if people and procedures exist to isolate, revoke, rotate keys, and recover.

**Drift review:** A design starting with narrow permissions can erode over time through "temporary admin grants to fix an issue" or new deployment configs. Compare actual state against baseline and detect long-lived excessive privileges.

Defense in depth does not require halting the entire system when one layer fails. It requires classifying functions so **operations that remain safe can continue**, while operations whose permissions or integrity can no longer be guaranteed stop cleanly.

## 11. Architectural Trade-Offs and Limitations

| Decision | Benefit | Cost/Limitations to Evaluate |
| --- | --- | --- |
| Separate DB permissions per service/tenant | Reduces leaked data if credentials are compromised | Complex role, schema, migration, and connection management |
| Short-lived per-job grants | Limits permission scope and duration | Adds issuing/verification service; must handle revocation and errors |
| Separate control plane from runtime | Reduces risk of a service self-escalating privileges | More complex operational and approval workflows |
| Resource and network partitioning | Limits lateral movement and cascading failures | Increases policies, monitoring cost, and misconfiguration risk |
| Separate logs and backups from runtime permissions | Strengthens forensics and recoverability | Storage cost, permission administration, and drills |
| Multiple independent check points | Increases opportunity to detect/stop abuse | Latency and dependencies; requires fail-secure error design |

Do not add components merely to increase the number of "layers." Each layer must have a **specific threat, clear ownership, failure behavior, and verification evidence**. If a barrier makes the system too complex to administer, that complexity itself can create new attack paths.

### 11.1. Limits of the "No Single Point of Complete Compromise" Goal

In reality, certain supreme authorities still exist, such as root keys, infrastructure providers, identity system administrators, or emergency response teams. You cannot claim every compromise of a single component is harmless.

A good design must:

- Minimize the number of points holding broad, system-wide authority.
- Restrict who can exercise those privileges and apply appropriate separation of duties.
- Require extra controls for highly sensitive operations.
- Increase observability, revocation, and recovery when privileged points are compromised.
- Document unavoidable cases as **residual risks** for active management.

## 12. Writing an Architecture Decision Record (ADR)

Example ADR for the document management platform:

```text
ADR-014: File-processing worker must not be a path to platform-wide data

Context:
- The worker receives untrusted input and runs a file-processing library.
- The system stores private documents for multiple organizations.
- A code-execution bug on the worker is plausible.

Decision:
- Separate the worker identity from Document API and control plane.
- Do not supply admin DB, IAM, secrets, or root key credentials.
- Issue per-job read/write grants with specific resource, action, and expiration.
- The data store verifies grants right at the data boundary.
- Restrict egress, resources, and access to logs/backups.
- Ability to revoke permissions and stop the worker independently upon anomalies.

Options considered:
- Share the same full-privilege service account with the API for convenience.

Why not chosen:
- Compromising one worker would give a short path to every tenant's data,
  secrets, and critical operational functions.

Trade-offs:
- Must manage grant issuance, token lifecycles, and network policies.
- A job may be rejected if the permission-verification dependency is down.

Required evidence:
- Worker cannot read documents outside its granted job.
- Worker cannot modify IAM, network policies, or delete audits/backups.
- Tests for expired grants, wrong audience, wrong action, and retries.
- Worker isolation and credential rotation drills.

Residual risk:
- Documents of the active job can still be exposed if the worker is compromised.
- The control plane and grant-issuing system require independent evaluation.
```

An ADR specifies **what must be prevented**, which boundary is accountable, and which tests prove the design meets its objective. Documentation does not replace actual permission testing.

## 13. Hands-on Practice: Finding Paths to Complete Compromise

### Context

A company provides a SaaS data analytics service. The architecture is described as:

```text
Web UI → API Gateway → Analytics API → PostgreSQL
                        └─────────────→ Job Worker → Object Storage

CI/CD Pipeline → deploy API + Worker

Audit Log / Backup → shares cloud account with API
```

Initial findings:

1. Both Gateway and API verify tokens generated by the same signing key; the token signing secret is also in the worker's environment variables.
2. The worker reads customer-uploaded CSV files, runs a parser library, and uses a database credential with permission to read all tenants.
3. The CI/CD token has permissions to create IAM roles, modify security groups, and deploy all production components.
4. The same operational account can edit/delete the primary database, delete backups, and turn off audit logs.
5. The team calls this architecture "defense in depth" because it has a gateway, TLS encryption, a private network, and user authentication.

**Tasks:**

1. Choose at least **three assumed compromise points** and trace the path from each point to the most critical assets.
2. Identify at least **two common-mode failures** causing multiple layers to be bypassed together.
3. Propose independent boundaries to restrict reading all tenants, altering IAM, and erasing evidence.
4. Write two negative permission test cases: actions a worker or pipeline **must not be permitted** to perform.
5. Document residual risks after adding layers; explain why "absolute security" cannot be claimed.

### Solution Guidance and Discussion

**Point 1 — Worker compromised:** a malicious CSV file exploits the parser, grabs the database credential to read all tenants; it can simultaneously grab the token signing key and impersonate users. Mitigate by separating secrets, per-job/tenant permissions, verification at data boundaries, and network isolation.

**Point 2 — Pipeline token exposed:** an attacker can swap images, grant IAM roles, and open networks. Narrow pipeline permissions per product/environment, restrict IAM editing rights, add reviews and artifact verification, and protect the deployment pipeline.

**Point 3 — Operational account compromised:** an attacker deletes data, backups, and logs simultaneously. Separate permissions and storage locations, use backup protection mechanisms, audited privileged management, and recovery drills.

Two obvious shared dependencies: **the token signing key residing inside the worker** makes worker compromise break the authentication boundary too; **centralized cloud privileges** allow one account to destroy data, logs, and recovery paths.

Example verification criteria: using the worker identity in a test environment, attempt to read documents outside the job scope and call IAM management APIs; both must be denied. Test the CI/CD account attempting to alter audit policies or delete backups; operations must be blocked and generate appropriate traces. These tests verify **real permissions** rather than relying solely on diagrams.

## 14. Pre-Deployment Design Review Checklist

- [ ] Stated which assets constitute "complete compromise" if control is lost.
- [ ] Have a data-flow diagram, trust boundaries, accounts, and permissions at each boundary.
- [ ] Checked paths from a compromised API, worker, token, operator, and pipeline to critical assets.
- [ ] Full-privilege credentials are not shared across components with different attack surfaces.
- [ ] Service and data-layer authorization do not rely on the same forgeable data.
- [ ] Runtime permissions do not implicitly allow editing IAM, network, audit, backups, or security policies.
- [ ] Sensitive data, secrets, and keys have defined usage scopes, limited lifetimes, and restricted access.
- [ ] Logs and backups are protected against ordinary application or operational accounts.
- [ ] Capable of isolating, revoking, rotating keys, and recovering a component without widening system-wide privileges.
- [ ] Identified common-mode failures and shared dependencies that could disable multiple layers simultaneously.
- [ ] Negative permission tests and single-component compromise scenarios exist.
- [ ] Every high-privilege exception has an owner, expiration, and compensating measures.
- [ ] Trade-offs and residual risks are recorded in an ADR or design document.

## 15. Self-Assessment Questions

1. Why does deploying three replicas for an API fail to solve the risk of a leaked full-privilege credential?
2. Are a gateway and a service checking the same token two independent defense layers? Under what conditions do they still add value?
3. Why can a DB token used only by a file-processing worker still become an attack path to all tenants?
4. Which CI/CD and operational account permissions can neutralize controls in the data plane?
5. What is *common-mode compromise*? Give two distinct examples.
6. Does filtering by `tenantId` at the query layer prevent every type of service compromise? Why or why not?
7. Why is protecting backups and audit logs part of defense in depth?
8. How would you test whether a boundary truly restricts the privileges of a compromised component?

**Key takeaway:** **Defense in depth is effective when a single flaw or compromised component still encounters other boundaries with separate permissions and enforcement mechanisms.** Reduce a "single point of complete compromise" by narrowing privileges, separating control rights from usage rights, segmenting data and networks, protecting keys/logs/backups, designing safe error handling, and testing real attack paths before deployment. The goal is to limit the blast radius and protect detection and recovery even when one layer has failed.

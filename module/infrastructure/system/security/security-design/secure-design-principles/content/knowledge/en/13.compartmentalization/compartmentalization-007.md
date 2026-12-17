# Limiting Lateral Movement

An e-commerce system has three services: web frontend, order processing, and payments. A bug in the frontend service lets an attacker control the application process. If all services sit on the same flat network, share infrastructure accounts, and can read one another's secrets, controlling one process becomes access to the orders database, the payments service, and the backup system.

**Lateral movement** is the process by which an attacker, after gaining a foothold in an environment, expands access to **other identities, hosts, workloads, services, networks, or resources**. Lateral movement can combine **privilege escalation**, credential theft, abusing trust relationships, or misusing legitimate administrative protocols.

Within the **Compartmentalization** chapter, **limiting lateral movement** means dividing a system into zones with **trust boundaries and least-privilege access**, so that when one zone is breached, the attacker does not automatically traverse into other zones. This is a core architectural decision in *Secure Design Principles*, working alongside **secure defaults, least privilege, defense in depth, attack surface reduction, and fail-secure error handling**.

The goal is neither trusting "the internal network is safe" nor adding subnets just so diagrams look professional. The goal is answering and verifying:

> If **workload A is completely compromised within its own scope**, which assets can the attacker reach, over which network paths, under which identity, and with what privileges?

## 1. How does lateral movement differ from initial access and privilege escalation?

Three concepts often appear together yet are distinct:

| Concept | Question | Example |
| --- | --- | --- |
| **Initial access** | How does the attacker enter the environment? | Exploiting a web app vulnerability or leaked credential |
| **Lateral movement** | From an existing foothold, how do they reach other systems or identities? | Calling internal APIs from a web container, connecting to another host, or reusing an exposed service credential |
| **Privilege escalation** | How do they obtain higher privileges than initially held? | Pivoting from a read-only service account to an admin role or cluster-control rights |

An attack chain can involve all three:

```text
Upload bug in web app
    ↓
Compromise web process
    ↓
Extract shared secret
    ↓
Call internal API of payments service
    ↓
Abuse service account privileges to alter transactions
```

Not every lateral step requires exploiting a new vulnerability. If an internal service trusts any request arriving from a shared subnet, the attacker simply uses the **network reachability** already inherited from the entry point. If workloads share credentials, the attacker moves ahead using a legitimate identity.

### Blast radius: impact scope after compromise

**Blast radius** is the range of resources and operations that can be impacted when a component is compromised.

- **Wide blast radius:** a secret or role allowing reads across all tenants, access to every database, and modification of all deployment configurations.
- **Narrower blast radius:** a workload holding read rights only for required rows in its own database, unable to connect to services outside approved APIs, and unable to read other workloads' secrets.

No design guarantees a compromised workload causes zero harm. The goal is **restricting reachability, limiting propagation, and maintaining independent defense layers**.

## 2. What is Compartmentalization?

**Compartmentalization** splits a system into zones with defined responsibilities, data, identities, and access rights. Each zone has an explicit **communication contract** with other zones rather than implicitly inheriting neighboring privileges.

A "compartment" can be:

- Production separated from staging/development.
- A tenant, business unit, or data tier with its own access policy.
- Payment services separated from the frontend and reporting systems.
- Namespaces/clusters/network segments for workloads of differing trust levels.
- Cloud accounts, cloud projects, or subscriptions with separate IAM policies.
- Hosts, containers, processes, or sandboxes dedicated to untrusted code.
- Vaults/key spaces, buckets, queues, or databases with dedicated access rights.
- Operations control plane separated from the application data plane.

**Zones are not defined solely by physical placement or subnets.** Two services on different networks sharing one full-privilege admin key still have a cross-boundary path. Conversely, two workloads in the same cluster can be cleanly separated when identities, network policies, data rights, and control-plane rights are properly bounded.

### Dimensions of an effective boundary

| Dimension | What to control? | Why one layer alone is not enough |
| --- | --- | --- |
| **Network** | Who can connect to which host/port/service? | Allowed connectivity does not prove business authorization |
| **Identity** | Which workload/user is calling? | Authenticated identity does not grant access to every resource |
| **Authorization** | Which action on which object is allowed? | API policies can be bypassed via jobs or direct DB access |
| **Credentials** | Which secrets/tokens may be used? | Shared secrets open multiple zones simultaneously |
| **Compute isolation** | What can a process/container do to the host and sibling workloads? | Separate networks do not block abusing privileged runtimes |
| **Data isolation** | Which records, buckets, backups, and keys can be read/written/deleted? | A compromised service can abuse broad DB credentials |
| **Control plane** | Who edits policies, deployments, and mints identities? | Cluster-control rights can disable many other layers |
| **Observability** | Can cross-zone attempts be detected? | Missing signals let policy flaws persist unseen |

Good architectures pick **isolation proportional to risk**, rather than insisting every microservice needs its own dedicated server or cloud account.

## 3. Example: a flat network widens the attack surface

Consider an ordering system:

- `web-frontend` serves users and only needs to call `orders-api`.
- `orders-api` reads/writes orders and sends payment requests.
- `payments-service` processes transactions with the payment partner.
- `reporting-worker` runs periodically and needs only bounded reporting data.
- Databases, object storage, and secret manager are distinct assets.

### Before compartmentalization

```mermaid
flowchart TD
    Internet --> W[Web frontend]
    W --> O[Orders API]
    W -. Direct connection possible .-> P[Payments service]
    W -. Connection possible .-> D[(Shared database)]
    W -. Shared credentials .-> S[Secret store]
    O --> P
    P --> D
    R[Reporting worker] --> D
    S --> P
    S --> R
```

Dashed lines represent **capabilities unnecessary for the task**. A bug on the web tier can reach the payments service, database, or secrets because networking and identities are too broad.

### After compartmentalization by responsibility

```mermaid
flowchart LR
    U[User] --> E[Edge]
    E --> W[Web frontend]
    W -->|Allowed API| O[Orders API]
    O -->|Verified payment command| P[Payments service]
    O -->|Orders role| OD[(Orders DB)]
    P -->|Payments role| PD[(Payments DB)]
    P -->|Payment-scoped credential| X[Partner]
    R[Reporting worker] -->|Allowed view/reports| RD[(Reporting data)]
    O -. X .-> PD
    W -. X .-> PD
    W -. X .-> X
```

The second diagram is a **logical target**: frontend cannot connect directly to the payments database or payment partner. `orders-api` can only send business requests to `payments-service`; `payments-service` **must still authenticate the caller and validate transaction contents**. The `X` marks denote unwanted paths blocked by real enforcement mechanisms, not just drawn lines.

Achieving this requires coordinating network policies, IAM, database privileges, service-to-service authentication, business policies, and configuration controls.

## 4. Start from the threat model, not the number of subnets

A compartmentalization design should begin with **assets and consequences**, then select technical boundaries.

### Step 1 — Identify sensitive assets

List assets whose loss of control creates major impact:

- Money and authority to issue transfers/refunds.
- Customer records and personal data.
- Secrets, API keys, private keys, KMS keys, and tokens.
- IAM, container orchestration, and CI/CD admin privileges.
- Primary databases, backups, audit logs, and data exports.
- Authentication, authorization, and identity-management systems.

### Step 2 — Identify assumed entry points

Look beyond the public Internet. Initial footholds can include:

- Vulnerable public web/API endpoints.
- Compromised employee laptops or developer accounts.
- Workloads running plugins or parsing external files.
- Tampered build pipelines, dependencies, or deployment artifacts.
- Leaked vendor/partner credentials.
- Workers consuming messages from insufficiently trusted sources.

### Step 3 — Map paths from foothold to assets

For each edge in the attack graph, ask:

```text
Source -> Target:
  - Is network reachability present?
  - Which identity/credential is used?
  - Which actions and resources are allowed?
  - Can stronger credentials be extracted or self-granted?
  - Are there admin, queue, storage, or secret bypass paths?
```

### Step 4 — Choose boundaries to enforce

Instead of a vague "block east-west traffic," write task-specific policies:

> `web-frontend` may call only `orders-api` on the required application port; it has no connectivity to the payments database, holds no credentials to read payment secrets, and cannot create refund jobs.

### Step 5 — Define pre-deployment evidence

A good decision proves **valid paths work** and **invalid paths are blocked**. For example:

- Frontend calls orders API successfully.
- Frontend attempting to call the database or payments API directly is denied.
- If orders service is compromised, it can request payments service only through an API enforcing object-level authorization, limits, and state checks.
- Reporting worker cannot read/modify unnecessary payment tables.
- Frontend deployment account cannot alter IAM permissions of payments service.

## 5. Microsegmentation and controlling east-west traffic

**East-west traffic** is communication between internal workloads or components, as opposed to north-south traffic entering from outside via the edge. If every workload can reach every other workload, one compromised point can probe or invoke unneeded internal services.

**Microsegmentation** restricts connections by source, destination, port, protocol, identity, or workload attributes. It can be implemented via firewalls, security groups, cloud network policies, service meshes, and container network policies.

### A minimal allow matrix

| Source | Destination | Required connection | Default for other paths |
| --- | --- | --- | --- |
| Public edge | Frontend | HTTPS | DENY |
| Frontend | Orders API | Defined API port | DENY |
| Orders API | Orders DB | DB port and right identity | DENY |
| Orders API | Payments API | Required business endpoints | DENY |
| Payments API | Payments DB | DB port and dedicated identity | DENY |
| Payments API | Payment partner | Controlled destination/port | DENY |
| Reporting worker | Reporting data | Only needed reporting source | DENY |
| Regular workloads | Control plane / other workloads' secrets | Not needed | DENY |

This is an illustration, not a copy-paste port list. Account for DNS, monitoring, token issuance, time sync, service discovery, and actual dependencies—ensuring **every exception has a rationale, owner, and scope**.

### Network policies do not replace authorization

A compromised service can still call every API permitted by the network. Therefore **workload identity authentication and action/resource authorization** remain required at the target service. mTLS authenticates peers and secures the channel; it does not answer whether a service is allowed to refund a specific order.

Network segmentation reduces **reachability**, whereas service authorization reduces **executable actions** across permitted connections.

## 6. Kubernetes example: deny-by-default ingress and egress

Kubernetes `NetworkPolicy` restricts L3/L4 connections between Pods and network targets. This enforces nothing unless **the network plugin/CNI supports it**; creating a `NetworkPolicy` object in a cluster without enforcement has no effect.

The examples below assume Pods live in the `checkout` namespace.

### 6.1. Namespace-wide default deny

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: checkout
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This policy selects every Pod in the namespace and places them in isolated ingress/egress posture under Kubernetes `NetworkPolicy` rules. **Other allow policies are additive**; this default deny does not override an active allow rule.

Note: applying this directly in production without mapping needed paths can break DNS, API calls, telemetry, or database access. Build a communication matrix, test in staging, and roll out safely.

### 6.2. Allowing only frontend to call orders API

Permit ingress to `orders-api` from Pods labeled `app: checkout-frontend` in the same namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-allow-frontend
  namespace: checkout
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: checkout-frontend
      ports:
        - protocol: TCP
          port: 8080
```

Because the namespace also enforces default-deny egress, frontend needs a matching egress rule:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-allow-orders-egress
  namespace: checkout
spec:
  podSelector:
    matchLabels:
      app: checkout-frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 8080
```

**Common pitfalls:**

1. `podSelector` above selects Pods in the **same namespace**. For cross-namespace traffic, design `namespaceSelector` and `podSelector` carefully using trusted labels without overly broad selectors.
2. Policies are **additive**: multiple policies combine connection rights. Inspect the **effective merged policy**, not just the file you just added.
3. A connection between two isolated Pods typically requires both **egress at the source** and **ingress at the destination**.
4. DNS, health checks, telemetry, time sync, and architecture-required API/metadata paths need explicit policies; never open all egress just to fix DNS errors.
5. Basic `NetworkPolicy` does not inspect HTTP paths, app identities, SQL queries, or tenant rights. Evaluate host networking, node traffic, and platform networking behavior against your real CNI/infrastructure.
6. Labels control workload selection; restrict **who can create/edit Pods and labels**. If an actor can relabel a Pod or deploy a Pod claiming another service's identity, logical boundaries lose effect.

These manifests are illustrative examples, **not complete production-ready configs**. Before production, verify CNI compatibility, real ports, cross-namespace policies, service mesh ingress paths, DNS, and approved exceptions.

## 7. Workload identities: blocking lateral movement via credentials

Restricting the network while sharing one secret across services creates an identity bypass path. An attacker compromising frontend can steal the token and call other services from an allowed host, or use the credential against cloud control APIs.

### Designing task-scoped identities

- Each critical service has a dedicated **workload identity** instead of sharing a `backend-admin` account.
- Tokens carry explicit `audience`, scopes, and lifetimes; target services validate token source and context.
- Worker credentials hold only the minimum permissions to call required dependencies.
- Service-to-service rights are defined by **caller + action + resource**, never network location.
- Secrets are scoped to the **right workload**, avoiding mounting shared secrets into every Pod.
- Privileges are revoked when services retire, change environments, or change roles.

Example identity table:

| Workload | Privileges to grant | Should not have |
| --- | --- | --- |
| `web-frontend` | Call UI-serving orders APIs | Reading payment secrets, modifying IAM, direct DB access |
| `orders-api` | Scoped order reads/writes, valid payment requests | Self-editing admin roles, reading all partner accounts |
| `payments-service` | Access needed transactions, call defined payment APIs | Reading marketing data or deleting org-wide backups |
| `reporting-worker` | Read allowed reporting data, write target bucket/prefix | Altering transactions, changing policies, minting admin tokens |
| `deploy-checkout` | Update checkout deployment resources | Editing payments IAM, reading other systems' production secrets |

**Losing one credential must not compromise every data store.** Audit `AssumeRole`, cross-account delegation, token-minting, and policy-edit capabilities as indirect escalation paths.

### Workload identity and mTLS alone are insufficient

mTLS verifies peer certificates/identities and encrypts the channel; API permissions must still be bounded by business rules. `orders-api` being allowed to reach `payments-service` does not mean it can execute `refund.execute` on any order. Payments service must verify tenant, state, limits, approval, and idempotency.

## 8. Service authorization: eliminating "internal = trusted"

Anti-pattern:

```ts
// WRONG: caller-sent headers or network location
// do not prove business authorization.
app.post("/internal/refunds/execute", async (req, res) => {
  if (req.headers["x-internal"] === "true") {
    await executeRefund(req.body.paymentId);
    return res.sendStatus(204);
  }
  return res.sendStatus(403);
});
```

When requests can originate from a compromised workload, an `x-internal` flag is not sufficient proof. Verify service identity and transaction-level authorization.

```ts
// Pseudocode: mTLS/JWT/policy/transaction must be genuinely implemented.
async function executeApprovedRefund(req, res) {
  const caller = await requireVerifiedWorkload(req);
  if (!caller) return res.sendStatus(401);

  const refundId = parseRefundId(req.params.refundId);
  if (!refundId) return res.sendStatus(400);

  const refund = await refunds.readTrusted(refundId);
  if (!refund) return res.sendStatus(404);

  const decision = await policy.evaluate({
    principal: caller,
    action: "refund.execute_approved",
    resource: refund,
    context: {
      tenantId: refund.tenantId,
      status: refund.status,
      approvedVersion: refund.approvedVersion
    }
  });
  if (decision !== "ALLOW") return res.sendStatus(403);

  // Business service re-verifies state/approval inside an atomic
  // update/claim mechanism.
  const result = await refundService.executeOnce(refund, caller);
  return res.status(200).json({ operationId: result.operationId });
}
```

To genuinely limit lateral movement, protect these invariants at the **actual decision point** across direct calls, queues, batch jobs, and admin tools. If a worker can write `APPROVED` directly into the DB via broad credentials, a well-protected service API can still be bypassed.

## 9. Data compartmentalization and limiting "paths to data"

A service vulnerability causes far less damage when the service cannot use its DB credentials to reach tables, tenants, or objects outside its job.

### Data and privilege models

| Separation tier | Meaning | Protection scope |
| --- | --- | --- |
| Per-service DB role | Each workload holds only needed `SELECT`/`INSERT`/`UPDATE` | Reduces blast radius if one service is compromised |
| Schemas/tables/views | Separate data groups and query surfaces | Does not isolate tenants if queries/roles remain broad |
| Row-Level Security (RLS) | Restricts rows by tenant/attribute when properly configured | Supplementary layer; depends on roles/context and bypass paths |
| Separate databases | Isolates connections, roles, backups/replication by scope | Requires managing admin rights and cross-DB integrations |
| Separate cloud accounts/projects | Separates IAM/resource boundaries | Must guard cross-account roles, control plane, and logging |
| Separate key spaces/KMS keys | Bounds decryptable assets on one credential leak | Depends on key-usage policies and secret lifecycles |

### Example database permissions for the reporting service

```sql
-- Directional PostgreSQL example: adapt to actual schemas and privileges.
CREATE ROLE reporting_reader LOGIN;
GRANT CONNECT ON DATABASE shop TO reporting_reader;
GRANT USAGE ON SCHEMA reporting TO reporting_reader;
GRANT SELECT ON TABLE reporting.daily_summary TO reporting_reader;

-- Do not grant transaction writes or read access to payment secret tables.
-- Manage credentials/roles via a trusted system in production.
```

Granting `SELECT` on a reporting table still exposes **every row and column in that table** without further restrictions. If a report holds multi-tenant data, apply views, query scoping, RLS, per-tenant roles, or compliant partitioning. Never declare "the DB has its own role" sufficient if that role reads every tenant.

### Object storage and data copies

Compartmentalization does not stop at the primary DB:

- Buckets/prefixes holding exports must restrict owner/tenant and actions.
- Workers have no reason to hold `DeleteObject` over an entire bucket when they only write new files.
- Download links, CDNs, caches, and copies must never turn private data public.
- Backups, snapshots, and logs can hold sensitive data; separate and govern their access.
- Secrets used to encrypt or fetch copies must be scoped by zone and lifecycle.

A system with clean DB separation but one broad-access bucket holding all customer CSVs still leaves an open **lateral path to data**.

## 10. Isolating workload compute and secrets

`NetworkPolicy` cannot stop a process with host-level rights from reading secret files or tampering with sibling containers. Combine OS and runtime compartmentalization.

Constraints to consider:

- Run processes under non-root identities where feasible.
- Avoid mounting host filesystems, container runtime sockets, or privileged devices unless strictly needed.
- Never grant `privileged`, extra capabilities, or host networking arbitrarily.
- Use runtime/sandbox policies and read-only root filesystems when supported.
- Separate processes handling untrusted data (uploads/parsers/plugins) from services holding secrets and high privileges.
- Use a secret manager to inject only needed credentials, keeping broad secrets out of images and shared environment variables.
- Restrict access to cloud metadata/credential APIs per platform capabilities.

**Example:** an image-processing service accepting Internet files faces parser flaws. It needs only to read uploaded files and write thumbnails to a designated store; it does not need payment secrets or policy-edit privileges. Running the parser in a compartment with restricted egress prevents turning a file-parsing flaw into access to other assets.

### Never let workload-control permissions undo compartmentalization

If a compromised account can launch new Pods, pick a stronger service account, mount other secrets, or edit `NetworkPolicy`, Pod-level separation stops holding. Protect:

- RBAC rights to create/edit deployments, Pods, secrets, and service accounts.
- Rights to modify labels, namespaces, or network policies.
- Rights to view tokens/credentials or exec into other Pods.
- Rights to swap images, admission policies, or node configurations.
- Deployment accounts and pipelines capable of reaching production.

These are **control-plane privileges** and often matter far more than a single TCP rule.

## 11. Control plane as a special lateral movement path

The control plane can alter the very controls protecting the data plane. For example, a CI account might modify the payments service's role or launch a workload using payments' identity. Even with zero direct network path to the payments DB, it still holds an **indirect path** to the asset.

### Indirect paths to model

| Initial privilege | Resulting cross-boundary path | Measures to consider |
| --- | --- | --- |
| Edit production deployments | Mount secrets, swap images, or switch service accounts | Restricted RBAC/IAM, workload config protection |
| Edit IAM policies | Self-grant data/secret read access | Separation of duties, independent approvals, auditing |
| Mint tokens/credentials | Impersonate other services or principals | Restrict token issuance, scope/audience, revocation |
| Edit build pipelines | Inject code into privileged services | Change reviews, pipeline and credential hardening |
| Edit network policies | Open blocked east-west paths | Dedicated policy-edit rights, change verification |
| Read another service's secrets | Use credentials to enter another zone | Secret scoping, IAM, per-workload issuance |
| Edit queue or job contents | Trigger privileged worker on wrong task | Broker ACLs, trusted job store, worker authorization |
| Administer backups/snapshots | Extract data bypassing APIs | Dedicated backup rights, encryption, auditing |

**No "unreachable over the network" claim proves isolation if an actor can rewrite connectivity policies or mint new identities.** Architecture reviews must cover permissions to alter defensive controls.

## 12. Environment boundaries: production is not an extension of development

A frequent design flaw is sharing cloud accounts, secrets, or broad trust across development, staging, and production.

Suppose a test pipeline can read production secrets because developers wanted to reuse config. If a test dependency is compromised, an attacker pivots from the **weaker environment** into production.

Design direction:

1. Separate identities, secrets, and IAM permissions by environment.
2. Never allow development credentials to reach production by default.
3. Anonymize or synthesize test data where possible; avoid copying sensitive production data to less protected environments.
4. Build and deployment pipelines use scoped identities; build artifacts need no direct access to read the production DB.
5. Production deploy/policy-change rights may require approvals or time bounds.
6. Test cross-environment paths to verify staging tokens are rejected by production APIs without explicit authorization.

Separating environments is more than naming distinct namespaces. Reconcile **cloud account privileges, network peering, secrets, CI runners, registries, and data-access policies**.

## 13. Do not overlook queues, crons, webhooks, and admin paths

Even systems with well-protected main APIs can suffer lateral movement over asynchronous paths:

```text
Low-privilege workload
  → publishes message to shared queue
  → worker holding multi-tenant read rights
  → worker generates export or updates data
```

Enforce boundaries on every path:

- **Queues:** allow only approved producers and consumers; workers verify job type, source, scope, and state from trusted storage.
- **Crons/schedulers:** system jobs have dedicated identities; editing schedules or scopes must not automatically grant authority to run arbitrary tasks.
- **Webhooks:** authenticate sources per contract; bind events to business objects/states; enforce anti-replay and idempotency.
- **Admin scripts:** scoped privileges, audited, never bypassing data invariants.
- **DLQ replays:** replaying messages must respect authorization and current job version/state; never add an unbounded "admin force run" button.
- **Exports/caches/search:** secondary data still needs read/delete rights, retention, and tenant bounds.

These link to **non-bypassability**: every path able to perform the same sensitive action must preserve mandatory controls. Compartmentalization stops a weak workload from turning a privileged queue or worker into a bridge to other assets.

## 14. Temporary privileges and incident response

Some tasks need elevated privileges temporarily, such as restoring services, investigating incidents, or fixing production configs. Never abandon compartmentalization by leaving permanent super-admin access enabled.

Use managed **just-in-time (JIT) access** or break-glass workflows:

- Who can request and who must approve?
- Which actions, on which resources/environments?
- For how long, and tied to which ticket/incident?
- Are MFA, managed devices, session recording, or two-person integrity required?
- How do privileges expire and get revoked?
- Are logs/audits and post-use reviews performed?

An emergency path **must not be a shared admin secret or a permanent "allow any" network rule**. Preserve recoverability while keeping emergency privileges inside the threat model.

## 15. Compartmentalization aids detection, not just prevention

Even strong boundaries can suffer misconfigurations, zero-days, or leaked credentials. **Defense in depth** needs signals detecting boundary-crossing attempts.

### Signals worth observing

| Signal | Possible indication | Investigation step |
| --- | --- | --- |
| Frontend tries connecting to payments DB | Out-of-task lateral movement path | Verify Pod/identity source and recent changes |
| Service A gets repeated `403` from API B | Misconfiguration or privilege probing | Cross-check principal, endpoint, resource, and deploy log |
| Workload tries reading secret in another namespace | IAM/RBAC drift or anomalous behavior | Inspect privileges and control-plane activity |
| Service token used on unexpected audience | Credential misused out of scope | Review issuance, token exchange, and token storage |
| Sudden spike in east-west connections | Service expanding flows or abused | Compare against baseline and destination allowlists |
| Unexpected Role/NetworkPolicy change | Control weakened or new deployment | Review author, approval, and config diff |
| Out-of-workflow multi-tenant export job | Worker/queue abuse possible | Inspect producer, scope, and job records |
| Off-schedule backup/snapshot access | Potential out-of-band data extraction | Identify actor, ticket, and permissions at that time |

Avoid writing tokens, raw secrets, or sensitive data payloads into logs. Capture **actor/service identity, source, destination, action, resource scope, decision, correlation ID, and timestamp** within policy bounds.

### Do not mistake every blocked connection for a confirmed attack

Policy denials can stem from a new deployment missing an updated dependency or changed service discovery. Security signals need context; yet unexpected denials remain valuable for spotting **workloads attempting to step outside their known mission**.

## 16. Strategy for migrating from a flat network to compartmentalization

Turning on block-everything rules immediately often causes outages. Safe zoning requires **discovering dependencies, rolling out carefully, and verifying**.

### Step 1 — Inventory and assign owners

Catalog services, workloads, namespaces, subnets, secrets, IAM roles, databases, queues, storage, and environments. Assign an owner and legitimate task to each component.

Cross-check **source code, deployment manifests, live traffic, DB connections, IAM, and cron/job schedules**. Never rely solely on short-term traffic metrics, which miss monthly batch jobs, restores, or rare webhooks.

### Step 2 — Map dependencies and classify risk

Build a source–destination–action–resource–rationale table. Separate business traffic from administration, monitoring, and recovery traffic. Pinpoint sensitive assets and paths from public or low-trust workloads toward them.

### Step 3 — Design the target state

Define:

- Which zones are separated?
- Which workload identity belongs to each zone?
- Which ingress/egress flows are genuinely needed?
- Which APIs may be called, with what permissions?
- How are DB, object storage, and secrets scoped?
- Who may alter policies without bypassing compartmentalization?
- How does the system deny when identity/permissions are missing or policies fail?

### Step 4 — Roll out in controlled stages

Start with network observation or existing audit logs where available, apply deny-by-default to lower-risk workload groups, explicitly allow required paths, verify, and expand. Not every platform supports true "audit only" or shadow mode; understand real mechanics so you never assume an observed-only policy is enforcing.

### Step 5 — Test both allowed and forbidden paths

Do more than ping from Pod to Pod. Verify:

- Do valid source–destination–port connections work?
- Are out-of-matrix connections blocked?
- Over allowed connections, does the API still deny unauthorized actions/resources?
- Can a simulated compromised workload read out-of-scope secrets/DBs?
- Do CI/CD or admin tools hold rights to alter another zone's protections?
- Do queues, DNS, telemetry, webhooks, and backups still work properly?

### Step 6 — Monitor and retire temporary exceptions

Watch connection errors, added latency, policy denials, and unexpected behavior. Any temporary exception added to prevent disruption must carry an **owner, ticket, scope, expiration, and revocation criteria**. If an "allow all" rule remains months later due to unknown dependencies, compartmentalization has not succeeded.

## 17. Sample Architecture Decision Record (ADR)

**Context:** A checkout application runs on a Kubernetes cluster. Frontend serves Internet traffic, orders API handles orders, and payments API calls payment partners. Currently every Pod can call every Pod; both services share a DB credential.

**Threat:** Compromising a frontend Pod could allow direct access to the payments database or stealing shared secrets; a pipeline account could modify payments service permissions.

**Proposed decision:**

1. Give each workload its own service account and identity.
2. Enforce default-deny ingress/egress in relevant namespaces, then allow network paths per matrix.
3. Permit only orders API to call payments API on defined endpoints; payments API authenticates callers and verifies business authorization.
4. Payments database and object storage use dedicated credentials/roles; frontend holds no secrets or direct connectivity.
5. Checkout pipeline IAM/RBAC cannot modify payments secrets, roles, or `NetworkPolicy`.
6. Enable auditing on policy changes, IAM privileges, secret accesses, and payment actions.
7. Include functional tests, out-of-scope privilege tests, dependency tests, and a rollback plan that never leaves permissions open indefinitely.

### Trade-offs

| Benefit | Operational cost / risk |
| --- | --- |
| Cuts lateral spread from frontend to payments | Requires accurate inventory of internal calls |
| One leaked service secret does not unlock other services | More identities and credentials to manage |
| Easier attribution of out-of-purpose connections | Potentially more logs, alerts, and triage work |
| Data permissions bound damage scope | Requires adjusting queries, DB roles, RLS/tenant models where applicable |
| Separating control plane blocks policy bypasses | Deploy pipelines and incident workflows need careful design |

**Acceptance criteria:** legitimate payments continue working; frontend cannot reach the payments database or payments secrets; orders identity cannot trigger unauthorized transactions; checkout pipeline cannot widen payments privileges; zero unauthorized side effects occur when policies cannot be verified.

## 18. Lateral-movement containment test matrix

| Scenario | Expected outcome |
| --- | --- |
| Frontend calls permitted orders API | Succeeds when actor and request are valid |
| Frontend connects directly to payments DB | Denied by network/IAM; reads zero data |
| Frontend tries fetching payments secrets | Denied by secret/RBAC/IAM |
| Frontend spoofs `X-Internal: true` calling admin API | Service does not treat header as authority; denies |
| Orders API calls payments API with valid identity but wrong action | Denied by business authorization |
| Staging token presented to production | Rejected on wrong issuer/audience/scope per design |
| Reporting worker attempts `UPDATE` on payments table | Denied by DB role |
| Compromised workload tries publishing payment job to unauthorized queue | Denied by broker ACL; worker does not run forged job |
| Pod tries relabeling itself to join an allowed group | Actor without workload/label-edit rights is blocked |
| Frontend pipeline tries binding payments service account to its Pod | Denied by RBAC/admission/IAM per policy |
| Service A's cloud role tries `AssumeRole` to B's admin role | Denied by trust/permission policy |
| Temporary admin privilege expires | Subsequent special actions rejected |
| Policy service unresponsive | Privileged actions are not auto-permitted |
| File-processing container connects to unlisted host/port | Denied by egress/network policy |
| Regular workload accesses backups or snapshots | Denied by IAM/storage policy |
| Out-of-process `NetworkPolicy` change | Triggers appropriate audit/alert |
| DNS, monitoring, and health checks after enabling default-deny | Continue operating per approved matrix |
| Tenant A knows tenant B's resource ID | Denied at service/data layer even on valid network path |

### Controlled simulation testing

A safe test can launch a test workload inside an **authorized environment**, assign it the exact identity and namespace of the frontend, and probe **both permitted and forbidden targets**. Avoid exploit payloads; test connectivity, authentication, and authorization directly.

```text
Test 1: test-frontend -> orders-api:8080
  Expected: Network connection succeeds; API still enforces business authorization.

Test 2: test-frontend -> payments-db
  Expected: Cannot establish policy-prohibited connection.

Test 3: test-frontend -> payments-api:admin-action
  Expected: Even if network path is valid for other purposes,
            service denies unauthorized action.

Test 4: test-frontend -> secret manager (payments secret)
  Expected: Frontend credential lacks permission to fetch that secret.

Test 5: test-ci-checkout -> alter payments role/deployment
  Expected: Control plane denies out-of-scope operation.
```

Inspect **logs/decisions at enforcement points** to distinguish network blocks from IAM or application blocks. A timeout alone does not prove a policy worked: the target service might simply be down. Gather evidence from policy engines, identity/authz logs, and connectivity matrices.

## 19. Metrics to track progress

Never measure solely by counting subnets or `NetworkPolicy` objects. Track:

| Metric | Meaning | Limitation |
| --- | --- | --- |
| Percentage of east-west paths documented with owners | Visibility into dependencies | Does not prove all privileges are minimal |
| Count of workloads with unneeded broad egress | Potential open paths | Targets may still block via IAM/app policies |
| Count of credentials/roles shared across zones | Identity-propagation risk | Indirect trust chains may still exist |
| Count of roles able to edit policies or mint identities | Control-plane escalation surface | Must evaluate combined privileges and approvals |
| Out-of-scope path test pass rate | Proof boundaries are enforced | Covers only tested scope/environment |
| Count of out-of-matrix access attempts | Misconfiguration or anomaly signal | May reflect uninventoried legitimate traffic |
| Privilege revocation time on service incident | Containment and recovery capability | Requires drills, not just paperwork |
| Tenant data/backup isolation level | Bounds data impact | Depends on DB, keys, policies, and export paths |

A verifiable statement reads: **"In production, frontend has no egress to the payments DB and no permission to read payments secrets; payments API accepts only authorized identities and enforces per-transaction authorization."** That is far stronger evidence than "we split the system into five subnets."

## 20. Mistakes to avoid

**"Same VPC/cluster means trusted."** Network location is not proof of authorization. Authenticate workloads and verify privileges at target services.

**"We have NetworkPolicy so we don't need authorization."** Network policies normally operate at L3/L4. Requests on allowed paths can still be unauthorized actions.

**"Separating namespaces means total separation."** RBAC, service accounts, secrets, egress, and control-plane rights can still allow cross-zone access.

**"mTLS stops lateral movement."** mTLS authenticates peers and protects transport; it does not enforce object-level authorization, tenants, amounts, or role-granting limits.

**"Sharing one secret across services is simpler."** Shared secrets propagate compromise when one workload falls. Scope identities and privileges per task.

**"Closing ports is enough."** Attackers can pivot through queues, storage, control plane, CI/CD, or credentials without touching blocked ports directly.

**"A read-only role is harmless."** Reading secrets, sensitive records, or backups still causes severe damage. Bound read scope too.

**"More subnets means safer."** With `allow all` rules, broad peering, or global IAM, subnet counts do not reflect effective boundaries.

**"Keeping one shared admin service for exceptions is convenient."** Blanket admin paths defeat multiple zones. Emergency privileges need scope, expiration, auditing, and review.

**"Block all east-west traffic now and fix breakage later."** That breaks DNS, backups, payments, and monitoring. Use dependency maps, testing, and staged rollouts.

**"No deny logs means no attack paths."** Telemetry may be missing, policies unenforced, or tests unrun. Gather evidence from runtime, configuration, and negative tests.

## 21. Scenario exercises

### Scenario A — Compromised web frontend

Frontend only needs to call orders API yet has cluster-wide egress `NetworkPolicy` and a secret shared across all services.

*Task:* list at least three lateral movement paths and propose changes across network, identity, service authorization, and secret manager.

*Hint:* do not stop at closing ports; check whether credentials can be reused from another host.

### Scenario B — Worker reading cross-tenant data

A reporting worker holds `SELECT` on the system-wide invoices table. Jobs receive `tenantId` from the queue without provenance checks.

*Task:* design a trusted tenant source, suitable DB privileges, producer authentication, job verification, and data authorization.

*Hint:* reading from a queue does not prove job authorization; if RLS uses app-set context, protect the context source as well.

### Scenario C — CI/CD crossing boundaries

A pipeline deploys only frontend yet holds rights to alter every service account and Pod in the production cluster.

*Task:* explain how a pipeline flaw can indirectly compromise payments service even without a direct network route.

*Hint:* examine workload deploy rights, secret mounts, identity changes, and `NetworkPolicy` edits as control-plane escalation paths.

### Scenario D — Isolated network, wide-open API

Orders API is allowed to call payments service. Payments service trusts all requests from orders and permits `refund.execute` without approval.

*Task:* add business invariants, caller authentication, and action/resource authorization limits.

*Hint:* compartmentalization does not replace separation of duties, object-level authorization, or transaction-state checks.

### Scenario E — Environment separation

Development and production live in different namespaces yet share an IAM role able to read all secrets.

*Task:* identify which boundary is purely cosmetic and how to separate workload identities, IAM privileges, secrets, pipelines, and environments.

### Scenario F — NetworkPolicy change breaks DNS

After enabling default-deny egress, services fail name resolution and operations plans to add `allow all egress`.

*Task:* explain why that defeats the goal; propose identifying the exact DNS resolver, port/protocol, and minimal allow policy with verification tests.

### Scenario G — Overly broad backup privileges

One backup account can read and delete all database snapshots; every ops team can retrieve that credential.

*Task:* separate backup, restore, delete, and data-access roles; consider immutable backups, lifetimes, and auditing per threat model.

## 22. Pre-deployment architecture review checklist

1. Have assumed entry points and protected assets been identified via threat modeling?
2. Is there a map of **workloads, tenants, data, secrets, and control plane** with clear owners?
3. Have paths from public or low-trust workloads to sensitive assets been traced?
4. Does each service have its own task-scoped identity and rights, or do shared secrets/admin accounts persist?
5. Does the ingress/egress matrix state **source–destination–port–rationale** and deny all other paths by default?
6. Are `NetworkPolicy`/firewalls/security groups actively enforced without unintended widening from other allow rules?
7. Do permitted paths still enforce **service authentication and action/resource authorization**, rather than trusting network location?
8. Can a compromised service read/edit secrets, buckets, queues, DBs, or data of other tenants?
9. Does the control plane let the same actor alter identities, deployments, policies, and audits to cross boundaries?
10. Do CI/CD, developers, staging, and production have unnecessary cross-environment grant paths?
11. Do async paths, webhooks, crons, admin tools, and DLQs preserve controls matching the main API?
12. Are DB privileges, RLS, keys/secrets, and backups designed as complementary boundaries?
13. Are workloads processing untrusted data restricted in runtime privileges, filesystems, networking, and secrets?
14. Do emergency actions have bounded, expiring, audited, and post-reviewed JIT/break-glass mechanisms?
15. When policies cannot be verified or identities expire, does the system **refuse to auto-open privileges**?
16. Have valid paths plus **out-of-scope connectivity, data rights, credentials, and control-plane actions** been tested?
17. Have post-compromise behaviors for leaked credentials/workloads been checked rather than only external Internet tests?
18. Is telemetry capturing east-west flows, denials, secret accesses, and policy edits?
19. Does phased rollout include a dependency map, safe rollback, and a plan to retire temporary exceptions?
20. Is every compartmentalization decision captured in an ADR with **mitigated risks, operational cost, and acceptance evidence**?

## Takeaways

- **Lateral movement** is expanding from an initial foothold to other identities, workloads, or resources; containing it shrinks the **blast radius**.
- **Compartmentalization** enforces real boundaries across **network, identity, API authorization, data, secrets, runtime, and control plane**, not just splitting subnets.
- **Network segmentation** blocks unnecessary connections; **service authorization and least privilege** block out-of-task actions on allowed connections.
- **Admin privileges and CI/CD** create indirect paths via modifying identities, policies, or deployments; evaluate them alongside runtime boundaries.
- **Queues, webhooks, backups, exports, CDNs, and secret stores** are all paths to assets; never exclude them from isolation models.
- Prove boundaries with **negative tests**, effective-policy inspection, and assumed-compromise drills while keeping legitimate flows working.

When reviewing an architecture, ask: **"If frontend is compromised today, which independent boundaries stop the attacker from reaching payment data, other services' secrets, or infrastructure control?"** Those boundaries must be enforced and testable—not merely drawn on a diagram.

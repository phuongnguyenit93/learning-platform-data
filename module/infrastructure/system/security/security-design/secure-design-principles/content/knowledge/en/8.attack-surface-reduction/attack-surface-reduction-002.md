# Removing Unnecessary Components

An order management system has a primary API serving customers, yet still runs a legacy admin console, an unused email worker, and a network-accessible diagnostic tool. Even if these components are rarely accessed, they can still harbor outdated libraries, secrets, endpoints, or data access privileges. Attackers do not need to use them as intended; they only need to find one path left open.

**Removing unnecessary components** is a core technique of **attack surface reduction**: identifying components that no longer serve an approved need, then removing them along with their associated reachability, permissions, and dependencies. When a dangerous capability truly no longer exists in the environment, there is no longer a need to maintain dedicated protections for that capability itself.

In the *Secure Design Principles* module, this technique pairs with **least privilege**, **secure by default**, **defense in depth**, **fail-secure error handling**, **trust boundary identification**, and **evaluating architectural decisions before deployment**. The goal is not to delete as much as possible, but to retain **only the necessary capabilities** within a controllable operational scope and risk profile.

## 1. What Are the Attack Surface and a Component?

The **attack surface** is the set of points, paths, features, data, and capabilities with which an actor can interact or exploit to cause unintended impact on the system.

In practice, a component can expand the attack surface across multiple dimensions:

- **Entry points:** HTTP endpoints, network ports, admin interfaces, control protocols, webhooks, message queues.
- **Execution capabilities:** Command-running APIs, file processors, plugins, shells, native libraries, third-party code.
- **Access privileges:** Identities, credentials, tokens, read/write/delete data permissions, OS or IAM privileges.
- **Data paths:** Partner integrations, background jobs, caches, search indices, replicas, backups, and export capabilities.
- **Dependencies:** Runtime packages, libraries, images, external services, and update mechanisms that can be exploited when flawed.

A **component** can be a service, application module, API, worker, plugin, dependency, container, host, network port, or infrastructure resource. To evaluate it, define **the unit under review** and **the capabilities that component brings**. Deleting an uncalled library differs from deleting a service that still acts as a shared authentication source.

### Attack Surface Is More Than Endpoint Count

Suppose System A has 100 endpoints reading public documentation; System B has 10 endpoints, one of which allows executing admin commands from the Internet. System B has fewer endpoints yet may still carry greater risk.

When selecting components to remove, examine **reachability, privileges, data sensitivity, input types, degree of isolation, and consequences if exploited**. Component count is an inventory signal, not a sufficient security metric.

## 2. Why Can "Unused" Still Be Dangerous?

A processing path that no user has clicked in months can still be active:

1. An old route remains registered in the web server, even though the UI menu was removed.
2. A debug port continues listening on a network interface and is opened by a security group.
3. An old library or plugin remains packaged and can be loaded at runtime.
4. A worker has stopped receiving routine tasks yet still holds credentials to read data.
5. An integration account is no longer in the business flow yet its token has not been revoked.
6. Old deployments, replicas, staging environments, or a rarely used tenant still retain the service.
7. A cron job runs only monthly/quarterly, so short-term observation shows it as "unused."

Every runnable component creates an **operational obligation**: patching, monitoring, authorization, configuration review, testing, and incident response. Unnecessary components tend to become long-term weak points because few people take ownership of maintaining them.

However, **no traffic does not mean safe to delete**. An endpoint for disaster recovery, seasonal webhooks, or periodic compliance tasks can still be essential. Deletion decisions require verifying purpose, dependencies, and operational criteria.

## 3. Distinguishing Removal, Disabling, Isolation, and Privilege Reduction

It is not always possible to delete a component immediately. Measures vary in effectiveness:

| Measure | What Changes | Residual Risk | When Appropriate |
| --- | --- | --- | --- |
| **Complete removal** | Remove code/artifacts, deployments, endpoints, privileges, and dependency paths | Mistakes in teardown, leftover data or credentials | Functionality is no longer needed and dependencies are resolved |
| **Exclude from packaging** | Drop modules/packages from release builds or runtime images | May remain in other pipelines or environments | Dev-only tools not needed in production |
| **Feature disablement** | Keep code but disable activation/routes via config | Misconfiguration can re-enable it; dependencies remain | Transition period or controlled rollback need |
| **Isolation** | Allow access only from private network/identity, sandbox | Component still runs and can be exploited within allowed zone | Feature needed, but public exposure is not |
| **Privilege reduction** | Narrow DB/IAM permissions, secrets, or command execution capabilities | Code vulnerabilities remain; blast radius may be smaller | Component still needed by business |
| **Replacement** | Use a controlled mechanism to retire the risky legacy path | Risks of the new mechanism and transition phase | Functionality needed, but legacy implementation creates large surface |

**Scoped removal** usually reduces the attack surface more strongly than merely blocking traffic. Yet when unsure whether a component can be removed, isolating it, reducing privileges, and scheduling retirement lowers risk during transition.

For example, removing the admin page icon from the UI **does not make the admin route disappear**. Even blocking the route at the gateway does not mean internal services cannot reach that route. You must verify from **runtime capability to the entire call path**.

## 4. Inventorying Components and Assigning Ownership

To remove the right component, you must first know **where it exists and who is responsible for it**.

A minimal inventory table:

| Attribute | Meaning | Example |
| --- | --- | --- |
| Identifier | Component name and related artifacts/deployments | `legacy-report-worker` |
| Type | Service, route, package, agent, plugin, datastore, job | Scheduled worker |
| Purpose | Approved business/technical need | Send legacy reports |
| Owner | Person/team authorized to make lifecycle decisions | Reporting team |
| Environment & Scope | Production, staging, tenant, region, host | Production, Region A |
| Entry/Exit Points | API, queue, port, webhook, DNS, integration | Queue `report.generate` |
| Identity & Privileges | Service account, secret, DB/IAM, network | Read report tables, write bucket |
| Data Used | Sensitivity, owner, lifecycle | Customer data |
| Dependencies | Callers, cron, batch, libraries, external systems | Quarterly job |
| Usage Evidence | Logs, metrics, deployment inventory, owner confirmation | 0 calls in 90 days, runs quarterly |
| Lifecycle Plan | Keep, replace, disable, remove; decision deadline | Disable after migration |

Do not rely on a single inventory source. Cross-check **source code, deployment manifests, runtime processes, container images, network configs, service registries, job schedules, cloud inventory, and telemetry**. In dynamic systems, also examine runtime-loaded plugins and feature flags enabled for specific tenants.

### Boundary Diagram to Inventory

```mermaid
flowchart LR
    U[User / Partner] --> G[Gateway / Edge]
    G --> A[Primary Service]
    G -.-> L[Legacy admin API]
    A --> Q[Queue]
    Q --> W[Legacy Worker]
    A --> D[(Database)]
    L --> D
    W --> D
    W --> O[Object storage]
    W --> X[External partner]
```

Dashed lines represent entry paths that must be verified as active or inactive. The goal of inventorying is to see that deleting `legacy admin API` or `worker` may require handling **routes, queues, credentials, buckets, dependencies, and callers** simultaneously, not just deleting a source directory.

## 5. How to Spot Removal Candidates

A component may be a candidate when:

- It has no remaining business purpose, no owner, or exists only from a concluded experiment.
- Functionality has been replaced by another API/service and all valid callers have migrated.
- It carries unnecessary dangerous capabilities like debug endpoints, shells, remote management, rare format uploads, or arbitrary plugins.
- Packages or modules are bundled yet have no valid execution path in production scope.
- A service exists solely for a legacy protocol/version that customers have stopped using.
- Images contain build tools, debuggers, or dev dependencies unneeded at runtime.
- Accounts, tokens, or secrets belonging to a closed integration remain valid.
- A temporary datastore holds copied data with no remaining retention requirement.

Distinguish **"looks unused"** from **"proven unnecessary."** Questions before deciding:

1. Who confirms the business need and who owns operations?
2. Can the component be invoked by timers, webhooks, events, low-activity tenants, emergency tasks, or recovery procedures?
3. Are there callers not captured by primary metrics, such as legacy clients, partner apps, admin scripts, or direct jobs?
4. Must data/state owned by the component be migrated, retained per policy, or securely destroyed?
5. Do any security components depend on it (authentication, auditing, backup, monitoring, secret issuance, approvals)?
6. After removal, will necessary functionality shift onto a less secure path?

**Do not delete a component solely because it has many vulnerabilities** if it serves as a mandatory protective layer. For instance, removing an authentication or audit logging system without a replacement can **increase overall risk**.

## 6. Example 1: Removing a Legacy Admin API

Suppose an application has two administrative mechanisms:

- A new Admin Console using strong authentication, resource-level authorization, auditing, and approval workflows.
- `/internal/admin-legacy` from an earlier version, capable of exporting all data and running maintenance actions. Its UI was removed, yet the service still registers the route.

A temporary workaround might restrict the route at the gateway. However, direct access via internal networks or runtime privileges may still exist. If the old functionality is fully replaced, **remove the execution capability**.

### Before and After Design

```mermaid
flowchart LR
    subgraph Before[Before]
      I1[Client / internal network] --> G1[Gateway]
      G1 --> N1[New Admin Console]
      G1 --> O1[Legacy Admin API]
      O1 --> D1[(Database)]
      N1 --> D1
    end
    subgraph After[After]
      I2[Authorized client] --> G2[Gateway]
      G2 --> N2[New Admin Console]
      N2 --> D2[(Scoped-privilege Database)]
    end
```

The "After" diagram is only a logical target. Verify the legacy component is gone from **builds, container images, routing configs, ingress, hosts, registries, and internal call points**.

### Things That Must Change Together

1. Confirm which administrative tasks previously used the old API; ensure they have approved handling in the new API.
2. Record usage by route and identity, cross-checking with owners and job schedules. Do not use a raw "0 requests" metric alone to draw conclusions.
3. Migrate callers and operational runbooks to the supported API; announce protocol deprecation where needed.
4. Deregister the route/handler and remove legacy admin capability code from production releases.
5. Delete gateway rules, DNS, load balancers, firewall exceptions, and service discovery entries no longer needed.
6. Revoke service accounts, API keys, DB roles, or tokens dedicated solely to the old component; narrow shared permissions if they cannot be revoked immediately.
7. Remove unused packages/runtime dependencies after verifying the dependency graph.
8. Re-test both direct paths and gateway paths; the old endpoint must **no longer execute functionality**, while valid admin features still work.

**Note:** Returning `404` from a "disabled" handler can serve as a transition step, but it does not prove the old code and privileges are gone. As long as old handlers, credentials, and deployments exist, the security burden remains.

## 7. Example 2: Runtime Images Containing Unnecessary Tools

A web app only needs to run compiled JavaScript, yet the production container includes the full compiler, test runner, source-fetching tools, and build-only libraries. These inflate image size, increase packages requiring updates, and give attackers additional capabilities if the process is compromised.

Designs commonly **separate build and runtime stages**:

```dockerfile
# Illustrative multi-stage structure; adapt to the real application.
FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY package*.json ./
RUN npm ci --omit=dev
COPY --from=build /app/dist ./dist
USER node
CMD ["node", "dist/server.js"]
```

**Security significance** of this separation:

- Places only runnable output and production dependencies into runtime.
- Avoids copying source code, tests, caches, build credentials, or dev tools into the final image.
- Runs as a non-root user by default, provided the application can operate with those privileges.
- Enables further narrowing of the base image and filesystem based on actual needs.

**Limitations of the example:** This is an illustrative Dockerfile and does not prove a production image is secure. Verify `dist`, native libraries, configuration, CA certificates, non-root compatibility, base image provenance, and reproducibility. In real builds, pin versions/image digests appropriately, manage dependency updates, and scan the final artifact. Do not arbitrarily delete system packages required for TLS, timezones, or file processing.

Nor is stripping packages from the image sufficient if production still mounts tools/secrets into the container or grants overly broad host privileges. **Runtime components** must be evaluated alongside privileges and environment.

## 8. Example 3: Retiring a Worker and External Integration

A weekly report-generation worker was replaced by a new service, yet the old version still has cron schedules, a queue consumer, partner API keys, data read privileges, and an output bucket.

Deleting the worker's source files does not automatically delete:

- Schedules in the orchestrator or scheduler.
- Consumers active in other environments.
- Queues, dead-letter queues, or unprocessed messages.
- Secrets and access tokens still valid at the partner.
- DB and object storage permissions.
- Previously exported data with retention/deletion rules.
- Related dashboards, alerts, or automations.

The sequence must respect work consistency:

```text
Verify replacement service fulfills the mission
    ↓
Inventory producers, consumers, cron, and pending messages
    ↓
Stop generating new work into the legacy worker
    ↓
Let in-flight jobs finish / hand off / cancel cleanly
    ↓
Disable consumer, confirm no jobs remain to run
    ↓
Remove deployments and legacy connection paths
    ↓
Revoke credentials, access rights, and handle residual data
    ↓
Verify new path, monitor errors, and close decommissioning
```

If messages carry side-effecting transactions, account for **idempotency**, replay, processing state, and reconciliation before purging queues. Deleting a queue with pending tasks can cause data loss or corrupt business outcomes. Conversely, keeping the old consumer indefinitely creates a write path outside the new policy.

## 9. Which Components Should Not Be Deleted Just Because They Are "Rarely Called"?

Some components run rarely yet are vital:

| Component | Why Rarely Used? | What to Verify Before Removal |
| --- | --- | --- |
| Data recovery tools | Used only during incidents | Has a replacement DR/restore procedure been built and tested? |
| Period-end reconciliation jobs | Run monthly/quarterly | Financial calendar, business audit trail, unreconciled data |
| Key or credential revocation mechanisms | Used only during rotation/emergencies | Does post-incident secret revocation still work? |
| Audit systems | End users never call them directly | Do regulatory/forensic event flows have an equivalent mechanism? |
| Emergency deployment tools | Rarely executed | Is there an approved, least-privileged, audited recovery workflow? |
| Partner callback endpoints | Partners invoke on events | Contracts, callback destinations, integration state, and transition plan |
| Historical data converters | Used only during migrations | Has legacy data finished processing and do retention rules still apply? |

Removing a recovery or audit mechanism can increase **availability, integrity, or forensic** risk. In architectural reviews, look at **system-wide impact**, not just component count reduction.

## 10. Safe Decommissioning Process Before Deploying Changes

A teardown plan must be clear enough to review, test, and recover if a missed dependency surfaces.

### Step 1 — Define Scope and Invariants

State explicitly which component is being removed, why it is no longer needed, and **which features must continue working**.

Example:

> Remove `legacy-export-worker` from production; new reports run via `report-service`; no valid pending jobs lost, no legacy worker service account retaining data store read access, and no endpoints routing to the legacy worker.

State applicability boundaries: environments, regions, tenants, API versions, and data paths. Do not claim "removed system-wide" while staging or standby regions still run it.

### Step 2 — Build Inbound and Outbound Dependency Maps

**Inbound dependencies:** Who calls the component? Users, APIs, webhooks, cron, queues, automations, CLIs, partners, recovery jobs?

**Outbound dependencies:** What does the component call? Databases, object storage, caches, secret managers, IAM, external partners, internal networks?

**Hidden dependencies:** Feature flags, reflection/dynamic imports, plugin loaders, runtime config, rare jobs, legacy clients, ops scripts, or startup ordering?

A diagram can help:

```mermaid
flowchart TD
    C[Callers and schedules] --> L[Component slated for removal]
    L --> S[(Data/state store)]
    L --> I[Identities and secrets]
    L --> Q[Queues / events]
    L --> E[Endpoints / partners]
    L --> M[Metrics, alerts, audit]
    R[Replacement component] -.-> S
```

Reviewers need to know **which paths are migrated, which are blocked, and which data/privileges are revoked**.

### Step 3 — Assess Impact and Select an Approach

Place options side by side: keep and maintain, isolate, reduce privileges, replace with another service, or remove. Evaluate against:

- Does the business purpose still hold value?
- Security impact (entry points, privileges, dependencies, data)?
- Disruption likelihood and recoverability?
- Maintenance cost versus migration cost?
- Testability, monitoring, and ownership?
- Data retention, audit, contractual, and operational obligations?

For components without a valid purpose, removal is usually preferred once evidence suffices. For necessary components with overly broad permissions, **narrowing scope** may beat deletion.

### Step 4 — Prepare Controllable Changes

Create an ADR or decommissioning plan specifying:

1. Component and versions/environments to remove.
2. Owner and rationale for deletion.
3. Evidence that no valid dependencies remain.
4. Changes across code, build, deployment, ingress, IAM, secrets, data, and integrations.
5. Plan for migrating callers, draining messages, and migrating data.
6. Checkpoints, abort criteria, and recovery strategy.
7. Tests/metrics proving replacement functionality and post-removal state.

Rollbacks must be realistic: **able to restore valid functionality without unconditionally reopening dangerous surfaces**. For instance, if old tokens were revoked, a code rollback might need to issue fresh, scoped credentials after verification rather than keeping old secrets alive.

### Step 5 — Execute in Dependency Order

A typical sequence:

- Deploy the replacement path and verify compatibility.
- Migrate callers, new configuration, and operational runbooks.
- Stop accepting new work on the legacy component and drain pending state.
- Block invalid usage paths and remove legacy routes/features/APIs.
- Remove deployments/artifacts/packages from runtime and delete unused infrastructure.
- Revoke IAM roles, tokens, secrets, network rules, webhooks, and integrations exclusive to the old component.
- Handle residual data per policy; update diagrams and related docs.
- Monitor post-removal signals; re-verify reachability and privileges.

Exact ordering depends on system model: public ingress may be blocked immediately if active exploitation risk exists, yet data/state must not be hastily wiped before assessing impact.

### Step 6 — Assess Residual Risk

After deletion, **equivalent points** may persist: a new endpoint sharing the same dangerous capability as the old one, a credential still holding broad permissions, or a package lingering in another image. Component removal only matters when the attack capability is eliminated or constrained across **the entire declared scope**.

## 11. Testing: Proving the Component Is Truly Inactive

Good verification includes both **negative evidence** (legacy paths unusable) and **positive evidence** (required functions continue working normally).

| Verification Layer | Checks to Perform | Expected Evidence |
| --- | --- | --- |
| Source/build | Do routes, modules, packages, artifacts still enter the build? | Build graph and actual image lack the legacy component |
| Runtime | Are processes, containers, cron, queue consumers still running? | Runtime inventory has no old versions/instances |
| Network | Do ports, ingress, DNS, service discovery, ACLs still route to it? | Legacy path no longer reaches removed capability |
| API | What happens when old clients call the deleted route? | No legacy action executed; appropriate error returned |
| IAM/secrets | Are the legacy component's credentials still valid? | Revoked/scoped with change logs |
| Data/storage | Were old tables, buckets, objects, queues handled per lifecycle? | No unrequired residual data; recovery functions remain usable |
| Business | Do new callers, batches, partners, seasonal flows work? | Integration tests and owner sign-off |
| Observability | Any new errors, queue backlogs, requests to legacy endpoints? | Metrics and alerts detect regressions/bypasses |
| Security | Do other paths carry similar dangerous capabilities? | Updated threat model and post-change config checks |

### Sample Acceptance Criteria

```gherkin
Scenario: Legacy admin endpoint can no longer execute
  Given the legacy admin API has been removed from production releases
  When a client attempts to call the legacy endpoint via gateway or internal paths
  Then no legacy administrative operation is executed
  And anomalous access events are logged per policy

Scenario: Legacy worker credentials are revoked
  Given the legacy reporting worker has been decommissioned
  When the worker's prior credentials are tried against the data API
  Then the system denies access
  And other legitimate services continue performing their tasks

Scenario: Replacement functionality still operates
  Given all valid callers have migrated to the new reporting service
  When the weekly report schedule triggers or a valid request arrives
  Then the system generates the report with accurate data and permissions
  And no valid jobs are lost or duplicated due to the migration

Scenario: No build tools remain in the final image
  Given the production image is built via the new pipeline
  When inspecting the package inventory and files inside the published image
  Then development-only tools are absent from runtime scope
  And the application starts, handles requests, and performs TLS normally
```

**Note:** A network scan showing no open ports is insufficient to claim a component was removed; ports might merely be unreachable from the scan vantage point. Combine evidence from code, images, infrastructure, IAM, and testing across trust boundaries.

## 12. Trade-Offs and Common Implementation Pitfalls

### 12.1. Deleting Code While Leaving Privileges Behind

An old IAM role, API key, or credential survives after the service is deleted. Attackers can use it via another path. Audit both component-specific and shared privileges; then revoke or narrow accordingly.

### 12.2. Closing Endpoints Only at the Edge

Ingress no longer points to the endpoint, yet the service remains callable via internal networks, queues, or debug ports. Verify direct paths, remove the deployment/route, and tighten network policies.

### 12.3. Blindly Trusting Short-Term Usage Metrics

Zero requests in 30 days while a job runs quarterly, or a partner client rarely sends webhooks. Cross-check business calendars, contracts, clients, and owners instead of inferring from one-dimensional stats.

### 12.4. Stripping Dependencies Without Considering Dynamic Features

Static analysis misses dynamic imports, reflection, native plugins, or per-tenant libraries. Check integration tests, deployment configs, and relevant runtime flows.

### 12.5. Removing Protective Layers to "Simplify"

Dropping an auth proxy, audit trail, backup, or secret rotation because few users hit it creates security or resilience gaps. **Replace with a verified alternative** before removing any component serving a mandatory protective role.

### 12.6. Residual Data and Forgotten Resources

An old object storage bucket stays public; logs retain tokens; DNS pointing to released addresses risks subdomain takeover if leftover config persists. Handle all artifacts, data, DNS, credentials, and retention policies post-decommission.

### 12.7. Replacing With Another Component That Still Has Overbroad Privileges

The new service has fewer endpoints yet uses admin credentials and a global export API. Code footprint shrinks while risk remains high. Evaluate **the effective capability of the new path**, not just service names or counts.

### 12.8. Rushed Deletion Disrupting System Safety

Removing a worker with in-flight tasks, deleting unreplaced backups, or revoking shared credentials breaks legitimate functions. Verify dependencies, split identities, and prepare a controlled rollout.

## 13. Measuring After Reducing the Attack Surface

Do not set simplistic goals like "cut package count by 50%" unanchored to risk and function. Track instead:

| Indicator | Interpretation | Limitation |
| --- | --- | --- |
| Active public endpoints, ports, and services | External reachability | One high-privilege endpoint remains dangerous |
| Maintained services, packages, and images | Maintenance volume and dependency risk | Fewer components does not ensure fewer flaws |
| Unowned credentials and permissions | Residual access surface | Must inspect effective permissions and re-issuance paths |
| Verified decommissioned legacy components | Surface narrowing progress | Must verify legacy capabilities do not reappear |
| Independent paths to sensitive data | Data isolation and caller restriction | Requires accurate data flow modeling |
| Recovery and business test status | Transition quality | Tests may not cover rare tasks |
| Runtime vulnerabilities/dependencies in final artifact | Remaining supply-chain risk | Scanners miss certain bugs or exploit paths |

A verifiable conclusion should be concrete: **"Removed legacy admin API across all production deployments, closed ingress, revoked dedicated credentials, verified no valid callers remain, and confirmed equivalent functionality operates on the new Admin Console."** That is stronger than saying "the system is completely secure."

## 14. Practice Scenarios

### Scenario A — Debug Endpoint

A production service has a `/debug/exec` endpoint hidden from the UI. A developer suggests just adding an internal IP check.

*Hint:* Ask whether the feature is truly needed in production. If not, remove the execution path from build and runtime; delete related endpoints, ports, secrets, or permissions. If diagnostics are needed, design a separate operational path with authentication, least privilege, and auditing rather than retaining arbitrary command execution.

### Scenario B — Library With Vulnerability Alert

A dependency triggers a security alert, yet the repository does not directly import that package.

*Hint:* Check the dependency tree, transitive/dynamic imports, and runtime artifacts. If unused, remove it from the dependency graph and verify the final build lacks it. If still invoked via another package, update/replace the actual dependency chain rather than merely deleting a line in the manifest.

### Scenario C — Quarterly Job

A worker sees zero traffic for 90 days. The infrastructure team wants to delete it to cut costs.

*Hint:* Ask the owner about business schedules, reconciliation processes, queues, seasonal run evidence, and replacement services. Do not equate "no regular traffic" with "no remaining value."

### Scenario D — Replaced Admin Console

The old admin endpoint stays running after the new UI ships. Security adds a WAF rule and declares the risk eliminated.

*Hint:* A WAF is a supporting layer; locate callers, cut them over, remove the old route and deployment, close internal ports, revoke privileges, and verify legacy execution is gone.

### Scenario E — Deleting a Protective Component

An audit-log forwarding agent is rarely accessed yet increases the image footprint. The team wants to delete it without another audit channel in place.

*Hint:* Identify traceability obligations, risks, and owners. Never remove a mandatory protective layer before a verified replacement meets invariants; consider optimizing the implementation or reducing the agent's privileges instead.

## 15. Architecture Review Checklist Before Removing a Component

1. Does the component have a specific business/technical purpose, owner, and clear deployment scope?
2. Have all **inbound callers**—including users, legacy tenants, webhooks, cron, queues, jobs, and emergency tasks—been identified?
3. Have all **outbound dependencies**—including DBs, caches, object storage, network egress, secrets, and partners—been identified?
4. Will removal eliminate security functions such as authentication, auditing, recovery, or privilege revocation?
5. Can it be removed outright, or does it require a staged disable/isolate/reduce-privilege phase first?
6. Does the plan remove **source, build, image, runtime, routing, DNS, IAM, credentials, and residual data**?
7. Do shared permissions or credentials need splitting before revocation so other services are not disrupted?
8. Have pending messages/jobs and data requiring migration, retention, or deletion per policy been handled?
9. If cutover fails, does the rollback mechanism restore business operations while preserving mandatory protections?
10. Are there **negative tests** proving the old path no longer works and **positive tests** proving valid paths still work?
11. Have direct calls via internal networks, workers, or edge-bypassing paths been tested?
12. Have owners updated the threat model, ADR, operational runbooks, and monitoring post-change?

## Takeaways

- **Removing unnecessary components** shrinks the entry points, privileges, and execution capabilities the system must defend.
- **Hiding from the UI, blocking at the gateway, or toggling a feature flag** differs from **stripping dangerous capabilities out of runtime along with their dependencies and permissions**.
- Removal decisions must rest on **purpose, ownership, dependencies, data, trust boundaries, and usage evidence**, not raw traffic counts.
- Protect essential capabilities like **authentication, auditing, backups, and recovery**; never delete a protective layer without a verified replacement.
- Post-removal, verify **the old path no longer executes** and **the new path satisfies business needs**, while revoking permissions/secrets and handling residual data.

When designing or reviewing a system, ask: **"If this component vanished completely, what legitimate feature would break, and what attack capability would vanish with it?"** The answer separates routine code cleanup from genuine **attack surface reduction**.

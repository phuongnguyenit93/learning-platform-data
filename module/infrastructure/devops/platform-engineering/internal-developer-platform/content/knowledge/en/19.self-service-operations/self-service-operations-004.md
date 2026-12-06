# Controlling Interactive Access to Production Processes or Environments

## Objectives, Scope, and Scenario

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, we build the **Internal Developer Platform (IDP)** as an **internal product**: developers self-create services and provision resources using templates, a service catalog, and self-service APIs; deploy via golden paths; enforce policy guardrails; and measure experience quality by user outcomes. For the **Self-Service Operations** chapter, a hard question arises once applications hold real users and live data: **Who is allowed to open a direct interactive session into a production process, container, host, runtime, or environment, under what conditions, and what evidence proves the session was controlled?**

Interactive access can include:

- Opening a shell or terminal into a container, VM, or runtime environment.
- Running commands inside a running process/container via mechanisms like Kubernetes `exec`.
- Attaching to a process's stdin/stdout, interacting with a live console.
- Opening temporary access tunnels such as port-forward, tunnels, or sessions to internal-only endpoints.
- Running a debugger or dynamic profiler able to inspect memory, processes, and connections.
- Creating an ephemeral debug container/environment alongside a production workload.
- Opening an interactive console to a managed database/queue or data-mutating admin tool.

These capabilities **differ** from viewing logs, metrics, or traces, or running typed, bounded diagnostic actions. A terminal lets a user pick commands and targets in real time; even when the initial intent is read-only, the user can modify files, alter state, read secrets, generate load, make network calls, or disrupt business flows. Therefore, **a “read-only shell” is not inherently a safe read-only permission**.

This lesson helps you:

1. Determine when interactive access is genuinely needed versus when telemetry, diagnostic actions, or a safe replica should be used.
2. Classify shell/exec/attach/port-forward/debugger sessions by **actual capability** rather than button names.
3. Design a flow covering **request → permission/risk check → approval → bounded session → monitoring → revocation → post-use review**.
4. Apply identity verification, MFA/SSO, just-in-time (JIT) access, least privilege, service/environment scoping, and separation of duties.
5. Design a **session broker**, credential isolation, runtime controls, network constraints, auditing, and duration limits.
6. Understand what Kubernetes RBAC and session recording **can and cannot guarantee**.
7. Control break-glass access, sensitive data, state-mutating actions, and access-tooling outages.
8. Write negative tests, failure-handling models, and metrics measuring recovery/debugging effectiveness without granting standing admin rights.

**Running scenario:** The **inventory-api** service belongs to **team-inventory** and runs in production, built from the HTTP API golden path. After a release, a subset of requests fails, yet metrics and logs do not pinpoint why. A developer asks: “Let me open a terminal into the production pod to check.” The IDP must guide them down the **least-privileged diagnostic path**; if interactive access is truly justified, there must be an accountable owner, narrow session scope, impact controls, and clean termination. A second scenario with **notification-worker** illustrates the risks of attaching to or restarting stateful message-processing processes.

Product names, endpoints, action IDs, error codes, and numbers below are **design examples**, not actual organizational permissions or configurations. Implementations must align with local policies, threat models, runtimes, and data-protection requirements.

## 1. Why Production Interactive Access Differs from Routine Day-2 Actions

### 1.1. Risk Scales with Actual Capability

A properly designed “View logs” button bounds service, time range, fields, record counts, exports, and data sanitization. A “Run connectivity check” button accepts a registered dependency and executes a read-only probe with timeouts and egress policies. **An interactive terminal lacks comparable semantic boundaries if the backend simply forwards a shell session.**

| Capability | Typical Permissions and Impact | Key Considerations |
|---|---|---|
| View metrics/health | Read aggregated signals | Scope, sensitive metadata, completeness |
| View filtered logs | Read potentially sensitive events/payloads | Authz, redaction, retention, export |
| Run schema-typed diagnostic | Run a predefined test | Target allowlist, timeout, rate, output, policy |
| Read runtime state via API | View deployment/config/resource | RBAC/ABAC, secret data, resource scope |
| Exec/interactive shell | Read/write files, run binaries, use runtime identity | Secret exposure, tampering, network access, service disruption |
| Attach to process | Can interfere with I/O and alter process behavior | Unpredictable interaction, state, reliability |
| Port-forward/tunnel | Opens direct client path to internal services | Bypasses expected proxy/policy layers, exposes data/admin endpoints |
| Interactive debugger | Reads memory / controls execution flow | Data sensitivity, process pauses, latency impact |
| DB/queue admin console | Can directly alter data or messages | Consistency, audit, approval, recovery |

A permission advertised “for debugging” does not mean it can only be used for debugging. **Evaluate access by what the principal, process, and network actually allow**, not by intent or button labels.

### 1.2. Escalation Ladder from Least to Most Privilege

When `inventory-api` fails, prioritize in this order:

1. Inspect the **service catalog**, health, owner, deployment timeline, and runbook.
2. View permissioned logs/metrics/traces correlated by request/trace/operation ID.
3. Run **typed diagnostics**: config revision checks, resource checks, dependency health, connectivity permissions.
4. Attempt reproduction in **staging/sandbox** using appropriate synthetic data and matching artifacts.
5. If insufficient, offer a **more constrained debug capability than a shell**: filtered diagnostic snapshots, approved heap/thread metrics, read-only runtime APIs.
6. Only with documented necessity, request a **narrowly scoped interactive session** under JIT authorization and risk policy.
7. If state changes are required, use a **contract-bound day-2 action** rather than turning debug sessions into an operational channel.

This is an **escalation ladder**, not a bureaucratic wall blocking incident response. During a severe incident, workflows can jump directly to pre-approved emergency access—still enforcing scope limits, auditing, and post-use review.

### 1.3. When Can Interactive Access Be Justified?

A request should be able to answer:

- **What problem remains unsolved?** E.g., inspecting a runtime condition uncaptured by existing telemetry.
- **Why are lower-privilege mechanisms insufficient?** Which signals or diagnostics were tried, and what did they show?
- **What actions are needed?** Inspecting process state, running a controlled debugger, or checking filesystem metadata?
- **Where is the exact target?** Service ID, environment, deployment revision, instance, and data classification.
- **Who needs access and for how long?** Identity, team/role, incident/change ID, TTL.
- **What are the real capabilities inside?** Process identity, network reachability, file permissions, possible write paths.
- **What happens if something goes wrong?** Downtime, sensitive data exposure, non-GitOps config edits, lost/duplicate work.
- **Who monitors and handles fallout?** Approver, on-call, workload owner, and platform owner.
- **What evidence must be preserved?** Access grant, session events, audit trail, resulting changes, and findings.

Never accept “because it's faster” as sole grounds for permanent production shell access. One approval must never set a precedent for standing privileges.

## 2. Ownership, Environment, and Data Boundaries

### 2.1. Service Catalog Is the Entry Point, Not an Access Grant

A user selects **inventory-api/production** in the portal. The catalog can surface:

- Service ID, owning team, criticality, lifecycle, and support boundary.
- Golden path/workload type, runtime adapter, deployment/cluster/namespace.
- Environment, region, data classification, and compliance boundary.
- Current artifact digest/version, instance IDs, change/incident timeline.
- Alerts/SLIs, logs/traces/diagnostics, runbooks, and escalations.
- Existing access policies, supported session capabilities, and authorized approvers.

**Catalog metadata can be stale.** Before opening a session, the broker must resolve the resource from an authoritative source, verify its binding to service/environment/tenant, and target the specific runtime ID. Never rely on display names or client-supplied namespaces to grant production access.

### 2.2. Who Owns What?

| Role | Typical Responsibility | Not Automatically Permitted |
|---|---|---|
| Application/service owner | Business code, app state, and runbooks | Cluster admin or accessing other teams' data |
| Authorized on-call | Scoped incident investigation and mitigation | Permanent access or bypassing security policies |
| Platform/runtime owner | Broker, cluster controls, runtime capabilities, session support | Reading all customer data without data authorization |
| Data/security owner | Data rights, security, audits, sensitive exceptions | Directly altering business releases out of process |
| Incident commander/change approver | Coordinating emergency access and policy approvals | Automatic shell access or secret reading |
| IAM/PAM owner | Identity, JIT, revocation, policy lifecycle | Making business decisions on behalf of service owners |

In smaller organizations, one person may wear multiple hats, yet **approval accountability and execution privileges must still prevent unauthorized self-granting**.

### 2.3. Session Scope Is Multi-Dimensional

A session request should bind:

~~~text
session_scope = {
  actor, team, role, approval_reference,
  service_id, environment, tenant, region,
  resource_id, runtime_instance_id,
  capability: observe | constrained_exec | interactive_shell | ...
  data_classification, network_policy_profile,
  requested_duration, incident_or_change_reference,
  recording_and_audit_policy
}
~~~

This is a **conceptual representation**, not a standard token format or policy language. A grant reading “production access” without target, capability, and TTL is far too broad to be safe.

### 2.4. Separating Log Viewing, Exec, Attach, and Port-Forward

A principal allowed to read logs must not automatically get `exec`. A principal allowed to `exec` into a pod must not automatically get `port-forward` to all internal services. For example:

| Illustrative Permission ID | Capability | Primary Risk |
|---|---|---|
| **service.logs.read** | Query logs by service/environment | Sensitive data, query scope |
| **service.runtime.status.read** | View metadata, health, deployments | Metadata/owner/secret references |
| **service.diagnostic.run** | Run allowlisted checks | Probe impact, SSRF if poorly designed |
| **service.process.exec.constrained** | Run specific tools on approved instances | Out-of-scope commands, wrong target |
| **service.process.shell.interactive** | Open scoped interactive terminal | Write/delete, secrets, networking, identity |
| **service.process.attach** | Attach to process I/O streams | State and availability impact |
| **service.network.portforward** | Tunnel to approved target/port | Data exfiltration and exposing admin paths |
| **service.debug.ephemeral** | Launch temporary debug container | Namespace/process visibility, privileges, cleanup |

Having distinct permissions does not mean every runtime supports them. For serverless or managed services without shells, the IDP should provide **managed diagnostics** rather than pretending interactive access is uniform.

## 3. Threat Model for Production Interactive Access

### 3.1. Assets and Risk Vectors

Assets to protect include business and customer data, workload identity tokens, secrets, config/release integrity, network paths to dependencies, availability, audit trails, and trust in platform policies.

| Threat | Example Consequence | Core Control |
|---|---|---|
| **Excess privilege** | Developer uses cluster-admin to enter another team's workload | Scoped access, least privilege, no standing admin |
| **Confused deputy** | Privileged broker runs user-chosen targets/commands | Typed intent, verified target, server-side authz |
| **Secret exposure** | Shell reads mounted env/volumes; debugger reads process memory | Isolate privileged paths, data policies, high-risk approval |
| **Untracked mutation** | Direct file/runtime edits overwritten by GitOps or causing drift | Prefer declarative actions; audit and detect mutations |
| **Session hijack** | Token/session URL reused from another device | Short-lived scoped credentials, binding/revocation, strong auth |
| **Data exfiltration** | Copying data via tunnels or command stdout | Egress controls, output limits/inspection, export policies |
| **Availability harm** | Debugger pauses process, kills/restarts, or exhausts resources | Capacity guardrails, session limits, approvals |
| **Lateral movement** | Container reaches broader network/control plane than intended | Network segmentation, workload identity, minimal host privileges |
| **Audit gaps** | Knowing a session happened without knowing commands/side effects | Multi-layer audit, session events, detection and review |
| **Unrevoked access** | IAM role or SSH key stays active after incident | TTL, live session termination, credential invalidation, verification |
| **Bypass via alternate path** | Portal hides button, yet user calls kube API/SSH directly | Enforcement at control plane, IAM, and network boundaries |

**No single control solves everything.** Session recording does not stop someone from reading in-memory secrets; Kubernetes RBAC cannot restrict individual commands inside an `exec`; MFA does not stop an authenticated principal from making destructive mistakes.

### 3.2. Container Privileges Differ from Cluster Privileges, Yet Remain Dangerous

An `exec` session inside a container might lack host root or Kubernetes admin. Even so, it can still:

- Read files, environment variables, and secrets mounted to the process.
- Send requests using the workload's network identity and egress policies.
- Access a mounted service account token if present and privileged.
- Write to writable filesystem paths or affect sockets/processes.
- Generate CPU/memory load impacting the production instance.

Thus, **“only entering my own service's container” does not guarantee safety**. Workload identity design, secret delivery, container hardening, admission policies, and network segmentation remain essential. For sensitive systems, policy may **prohibit production interactive shells entirely**, offering diagnostics or isolated copies instead.

### 3.3. Access Modes and Auditability

| Capability | How Controllable Is Access? | Practical Audit Limitations |
|---|---|---|
| Standardized read-only API | Fairly clear per resource/action | Must ensure complete logs and data scoping |
| Schema-typed diagnostic | Can constrain target/args and outputs | Cannot prove probe side effects if adapter is flawed |
| One-shot constrained command | Can restrict command/args if shell-free | Side effects still depend on the binary and runtime |
| Full interactive shell | Hard to restrict commands/paths via IAM alone | TTY, binary I/O, command chaining, subshells make transcripts incomplete |
| Attach/debugger | Hard to capture full process interaction | Runtime audit does not automatically record semantic actions |
| Port-forward/tunnel | Can limit target/port and duration | Tunnelled payload traffic may be opaque or contain sensitive data |

Never promise “session recording = knowing every action.” Depending on protocol, TTY, and tooling, recordings capture terminal output but miss internal side effects or tunnelled data volumes. Combine **control-plane audits, access logs, runtime/application telemetry, and provider logs** alongside preventive controls, with documented limitations.

## 4. Designing the JIT Experience: Short-Lived, Narrowly Scoped, Purpose-Driven

### 4.1. User Journey

~~~mermaid
flowchart TD
    Need["Developer / on-call needs production investigation"] --> Alternatives["Portal suggests logs, traces, typed diagnostics, staging"]
    Alternatives --> Necessary{"Is interactive access truly needed?"}
    Necessary -- "No" --> Safe["Use self-service diagnostics and save evidence"]
    Necessary -- "Yes" --> Request["Select service/env/instance, capability, reason, TTL"]
    Request --> Validate["SSO/MFA, device policy, owner, risk, target resolution"]
    Validate --> Approve{"Policy + approval satisfied?"}
    Approve -- "No" --> Deny["Deny with reason and escalation"]
    Approve -- "Yes" --> Grant["Issue short-lived, scope-bound JIT grant"]
    Grant --> Broker["Session broker opens controlled session"]
    Broker --> Monitor["Monitor duration, anomalous behavior, audit"]
    Monitor --> End["Close session / TTL expiry / revoke"]
    End --> Verify["Verify access revoked, target state, audit, and aftercare"]
~~~

Before opening a session, **“Request interactive access”** should display: granted capabilities, usable permissions, potentially visible sensitive data, session scope, duration, approvals, session recording notice, and user accountability.

### 4.2. JIT Grants vs. Standing Access

- **Standing access:** persists indefinitely, expanding blast radius if credentials leak or people change teams.
- **Just-in-time access:** requested on demand, bound to target/role/capability, and auto-expiring.
- **Just-enough access:** even with JIT, constrain allowed actions to the minimum runtime capability. Granting cluster-admin for 15 minutes is still excessive power.
- **Break-glass:** emergency path when standard flows cannot meet response SLAs, carrying stricter scoping, auditing, and post-use review—never the default.

Enforcement can use IAM/PAM, a session broker, Kubernetes API authorization, SSH certificates, or equivalent mechanisms. **Depending on runtime, a JWT or approval record does not enforce itself at the control plane**; the broker must integrate real enforcement.

### 4.3. Session Request Contract Input

~~~yaml
# Illustrative Platform AccessRequest; not a standard Kubernetes CRD.
apiVersion: platform.example/v1
kind: InteractiveAccessRequest
metadata:
  requestId: access-req-309
spec:
  serviceId: inventory-api
  environment: production
  target:
    kind: application-instance
    selectorRef: deployment/dep-502
  capability: constrained-process-debug
  purpose:
    category: incident-investigation
    incidentRef: INC-321
    explanation: "Inspect runtime state after non-invasive checks"
  requestedDurationMinutes: 20
  dataScope: operational-only
  restrictions:
    allowPortForward: false
    allowPrivilegeEscalation: false
    allowArbitraryHostAccess: false
  evidenceRefs:
    - diag/diag-441
    - trace/trace-159
~~~

Restriction flags in a request are **declarative intent**. Setting two booleans cannot guarantee blocking port-forwarding or privilege escalation; decisions must be translated into enforcement across IAM, broker, runtime, network, and admission layers.

### 4.4. Risk-Based Approval Rules

| Case | Typical Risk Level | Recommended Handling |
|---|---|---|
| View redacted logs for staging service | Low to medium | Scoped standing permission or lightweight policy-based JIT |
| Run certified read-only diagnostic in production | Low/medium if certified | Policy-based grant, budgets, and auditing |
| Constrained exec on one production instance | Higher | JIT, preflight, owner/on-call approval as required |
| Production interactive shell with potential secret access | High | Strictly limited, independent approval, short TTL; may be unsupported |
| Port-forward to admin endpoint or database | High | Do not grant via generic shell; specialized capability or deny |
| Debugger reading memory or pausing processes | Very high depending on data/SLO | Safety review, maintenance/incident plan, may be prohibited |
| Host-level privileged debug or cluster-admin | Very high | Dedicated SRE/security workflow; excluded from default self-service |

Do not send every request to the same manual approval queue. Safe, bounded checks can auto-approve after policy validation; high-impact interactive access needs at least one risk-appropriate approval layer. Conversely, letting anyone self-approve admin rights defeats the control.

## 5. Session Broker: One Gateway for Granting, Connecting, and Revoking

### 5.1. Key Components

~~~mermaid
flowchart LR
    User["Developer / on-call"] --> Portal["IDP portal / CLI"]
    Portal --> Access["Access API + Request/Approval state"]
    Access --> ID["SSO, MFA, device posture"]
    Access --> Catalog["Catalog, owner, target resolver"]
    Access --> Policy["Policy engine / PAM / JIT"]
    Policy --> Broker["Session broker / controlled gateway"]
    Broker --> Runtime["Runtime API / bastion / debug adapter"]
    Runtime --> Target["Approved production target"]
    Broker --> Audit["Session events / audit pipeline"]
    Runtime --> Audit
    Audit --> Review["Security/on-call review + retention"]
    Access --> History["Grant history + incident link"]
    Audit --> History
~~~

The **session broker** is a managed access gateway, not tied to one specific vendor product. It can:

- Verify user identity alongside MFA and device posture policies.
- Validate actor, approval, scope, runtime resource, and constraints.
- Establish **short-lived** credentials/sessions without sending raw admin secrets to the browser.
- Connect to the resolved target through an adapter, never allowing users to specify arbitrary hosts.
- Enforce duration, concurrency, and capability limits (where supported by the runtime).
- Tag audit streams with session ID, actor, target, timestamps, and policy decisions.
- Terminate active sessions upon revocation/expiration if supported by the underlying mechanism.
- Surface session status, outcomes, and owned error paths.

Never leave standing admin privileges behind a broker assuming the broker is the sole defense. **Direct paths bypassing the broker must be blocked or equally controlled at IAM/network/runtime boundaries.**

### 5.2. Separating Control Plane and Data Plane

JIT **control plane**: receives requests, authenticates, approves, issues grants, logs history, and revokes.

**Session data plane:** terminal/attach/port-forward streams between user and target through the gateway or API. It requires channel protection, disconnect handling, TTL enforcement, data classification, and dedicated auditing.

An `APPROVED` request does not guarantee a live session exists or stayed bound to the right target. Track **grant issued → session opened → session ended → access revoked** as independent milestones.

### 5.3. Credential Models and Session Risks

Preferred patterns:

- **Federated identities and short-lived credentials** over static, shareable keys.
- **Session-scoped authorization** bound to user/service/environment/action, non-reusable elsewhere.
- **No raw credential distribution** to clients when the broker can establish the session directly.
- **Strong authentication:** policy-defined MFA/identity assurance and device posture when applicable.
- **Session TTL and idle timeout:** enforce cleanup/revocation even when a browser disconnects unexpectedly.
- **Revocation:** kill active sessions, invalidate tokens/certs, and verify role/binding removal.
- **Concurrency limits:** prevent excessive concurrent debug sessions or targets from degrading reliability.

Mechanisms vary across Kubernetes `exec`, SSH, and managed services. Never promise enforcement features that the active API/runtime does not actually provide.

### 5.4. Cross-Team Isolation Controls

An access grant for `inventory-api` must never grant access to `pricing-api` just because they share a cluster or namespace. Ensure:

1. Resolve targets from the service catalog and resource inventory.
2. Verify ownership/team/tenant against the **real resource ID**, not user-mutable labels.
3. Scope credentials/roles and network policies to the right cluster/namespace/resource.
4. Where native permissions are too coarse, use a **broker/adapter with additional enforcement or deny**.
5. Revalidate if a pod/container recreates or deployment changes versions while waiting.
6. Record complete target bindings in session history to investigate resource changes.

A Kubernetes namespace Role does not isolate two services sharing that namespace. If target-level isolation is infeasible with the current mechanism, adjust namespace architecture, policies, or offer a safer diagnostic instead.

## 6. Kubernetes: Reading State Differs from Exec, Attach, Port-Forward, and Debug

### 6.1. Subresources Carry Different Meanings

In Kubernetes, multiple API subresources relate to troubleshooting. Permissions on `Pod` objects **do not equal** permissions on interactive subresources:

| Resource / Subresource | Typical Capability | Warnings |
|---|---|---|
| **pods** (`get`/`list`/`watch`) | View info, status, container names, Pod spec | Metadata can still be sensitive; listing whole namespaces isn't always needed |
| **pods/log** (`get`) | Read container logs via API | Logs may expose data; query permissions differ from redaction policies |
| **pods/exec** | Run processes/commands inside container | Arbitrary execution within process identity bounds |
| **pods/attach** | Attach to a running process/container | Can interact with stdin/I/O, not read-only log tailing |
| **pods/portforward** | Connect/tunnel to a Pod port | Opens internal paths bypassing expected application policy layers |
| **pods/ephemeralcontainers** | Update ephemeral debug containers when supported | Expands process/network visibility; image/privilege policies are critical |

**Note on HTTP verbs and client versions:** interactive operations may use different connection methods depending on client and Kubernetes version. Some map to `create` permissions on subresources; never guess permissions from words like “get” or “create.” Inspect real API requests and audit logs in supported environments. RBAC rules must match the **actual executed API requests**, reinforced by supplementary policies.

### 6.2. Minimal RBAC for Observation, Without Exec

An **illustrative** Role for viewing Pod status and logs in one team's namespace; not complete for clusters holding sensitive data:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: service-runtime-observer
  namespace: inventory-staging
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

This Role **does not grant `pods/exec`, `pods/attach`, `pods/portforward`, or `pods/ephemeralcontainers`**. Still, it allows reading logs across all Pods in the namespace and viewing metadata a team shouldn't see if the namespace is shared. Enforce namespace isolation or use a service-scoped query broker with stronger filtering/authorization. Moreover, a Role grants nothing by itself: it needs a RoleBinding to the right subject. Every real manifest must be checked against your organization's RBAC, admission, network, and data policies.

Never grant `secrets get/list`, `impersonate`, or wildcard verbs/resources just to view logs and status. Avoid bundling read-only viewing and privileged debugging into one default Role.

### 6.3. Why Kubernetes RBAC Alone Cannot Control a Shell

RBAC decides which principal can invoke which API resource/subresource, verb, and namespace. It **does not natively restrict**:

- Specific commands run inside `exec`.
- Stdin inside a TTY or child processes spawned after a shell opens.
- Files/secrets readable by the container's process user.
- Network destinations reachable by the workload's identity.
- How long an open session stays alive unless the runtime enforces session controls.
- Bytes transferred or data copied over an interactive channel.
- Files written or side effects caused via an otherwise permitted binary.

Specifically, RBAC **`resourceNames`** cannot serve as a general solution to constrain commands, images, pod selectors, or dynamic scopes; support depends on API operation and target locking feasibility. Never assume a namespace Role isolates individual services. When stricter target-level enforcement is needed, use a broker, segregated namespaces, short-lived credentials, runtime-layer policies, or refuse uncontrollable session types.

### 6.4. Additional Control Layers

A defense-in-depth model for production Pod `exec`:

1. **Identity:** user SSO, MFA, and subject-specific JIT grant.
2. **Policy:** owner/service/environment, incident context, TTL, risk approval.
3. **Target resolution:** select only Pods/containers belonging to the verified deployment/service.
4. **Kubernetes authorization:** minimally scoped role/binding or proxy authorization.
5. **Admission/runtime hardening:** Pod Security Standards/admission policies, non-root users where feasible, read-only filesystems, secret isolation, no unneeded host privileges.
6. **Network:** egress policies and workload identity permissions; do not allow every Pod to reach the control plane or metadata endpoints by default.
7. **Session:** gateway/broker enforces TTL, idle timeout, auditing, and termination.
8. **Aftercare:** check runtime drift, change events, secret exposure risks, and escalation owners.

No layer fully replaces another. A well-hardened container can still hold sensitive application data in memory, while a recorded session can still disrupt service availability.

### 6.5. Exec, Attach, and Port-Forward Must Not Be One Permission

**Exec** spawns a new command process in a container. **Attach** hooks into a running process's I/O. **Port-forward** builds a data tunnel between client and internal port. These have distinct failure modes:

- Attaching to a sensitive process can disrupt stdin, terminal state, or execution.
- Port-forwarding to a database/admin port can bypass application gateway/boundary controls.
- A new debug process consumes resources and shares filesystem/network context.
- A regular log viewer needs none of the above permissions.

Therefore, the action catalog should define **separate capability IDs and approval policies**, never bundling everything into one “debugger” role. A session approved to inspect process info must never be able to open tunnels to other dependencies.

### 6.6. Ephemeral Debug Containers: Convenient, Not Policy-Exempt

Kubernetes offers **ephemeral containers** to aid debugging when application images lack tools. They are not automatically isolated sandboxes and are never implicitly “read-only.”

Before allowing ephemeral debuggers in production:

- Images must come from approved registries/scopes with provenance and policy scans.
- Specify user, capabilities, privilege escalation, namespaces, volumes, and process access.
- Bound resource impact and session counts where runtime supports it.
- Verify Pod, target container, admission/security policies, and subresource permissions.
- Disclose that debugging may access process/network info and sensitive data.
- Audit creator, image, Pod UID, timestamp, and purpose.
- Understand cleanup mechanics: do not assume ephemeral container traces disappear immediately from Pod specs when a session closes.
- Never allow arbitrary privileged debugger creation in the name of developer productivity.

If process observation can be met with **managed-agent snapshots/tracing/metrics**, that usually carries a far smaller blast radius.

## 7. SSH, Bastions, VMs, and Managed Services

### 7.1. VM Shells Need the Same JIT Contract

For VMs or non-Kubernetes hosts, the equivalent of interactive `exec` may be SSH or remote management sessions. Organizations can use:

- SSO/federated identity instead of long-lived shared keys.
- Policy-governed short-lived SSH certificates or credentials.
- Managed bastions/session gateways, avoiding public SSH exposure when unnecessary.
- Host identities and roles scoped per server/service, never default `sudo`/root.
- Session TTLs, auditing, and termination when grants are revoked.
- OS-level egress/firewall policies and data permissions.
- Host patching/hardening and monitoring for risky behavior.

A bastion using a shared root account and one shared private key **is not equivalent to individual-identity access**. If audits only show a generic user, accountability and per-person revocation break down.

### 7.2. Production Is Not an Interactive Experimentation Environment

An engineer wanting to test long commands or heavy debuggers should prefer:

- Sanitized data copies in staging/sandbox.
- Scoped canary or representative workloads when appropriate.
- Reference services running the same image/runtime profile.
- Verified non-pausing diagnostic captures.
- Replay/test harnesses using synthetic data rather than copying customer payloads.

Moving a command that worked in staging to production still requires **evaluating data, load, and configuration differences**. Any copy holding real data must follow data-handling policies, never assumed safe just because it lives in staging.

### 7.3. Managed Services and Serverless May Not Offer Shells

In many managed services, users cannot log into hosts or attach to processes. That may be an **intentional security boundary**, not a missing feature.

The platform should offer:

- Permissioned provider-specific health/diagnostic APIs.
- Logs/traces/metrics tagged with service/version and deployment.
- Time- and data-bounded debug logging toggles.
- Sanitized snapshots or support bundles if policy allows.
- Escalation paths to capability owners/provider support.
- Isolated replicas/resources for testing.

**Do not force SSH access onto a managed database just to “unify the experience.”** Consistency belongs in **how permissions are requested, limits explained, evidence returned, and support delivered**—not in forcing a single access protocol.

### 7.4. Port-Forward and Tunnels Are Network Permissions, Not Harmless Tools

Port-forwarding opens paths to endpoints meant only for cluster/private networks. If required:

- Allow only registered targets, allowlisted ports/protocols, and verified owners.
- Issue short-lived scopes bound to actor/service/environment.
- Prevent users from retargeting tunnels to out-of-contract DBs/admin UIs.
- Apply network segmentation and egress/ingress controls.
- Bind session tokens to client/broker where feasible.
- Limit concurrent sessions, bandwidth, or traffic when needed.
- Audit session start/end, target, byte counts; govern traffic contents per data policy.
- Upon expiry, terminate the actual connection rather than just hiding the UI button.

Notably, **terminal recording does not inspect protocol traffic inside a tunnel**. Controlling the data plane requires controls and tools at the right layer; never rely on CLI transcripts to detect tunnelled data access.

## 8. Session Design: States, Timeouts, and Revocation

### 8.1. Complete State Flow

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATING
    VALIDATING --> DENIED: Invalid scope / policy
    VALIDATING --> AWAITING_APPROVAL: Risk requires approval
    VALIDATING --> GRANTING: Eligible for auto-approval
    AWAITING_APPROVAL --> GRANTING: Approved, revalidate
    AWAITING_APPROVAL --> DENIED: Rejected / expired
    GRANTING --> GRANTED: Credential / entitlement issued
    GRANTING --> GRANT_FAILED: Broker/IAM error
    GRANTED --> ACTIVE: Session opened on verified target
    GRANTED --> EXPIRED: Unused within TTL
    ACTIVE --> CLOSING: User end / TTL / revoke
    ACTIVE --> INTERRUPTED: Network/broker failure
    INTERRUPTED --> CLOSING: Revoke, terminate or reconcile
    CLOSING --> CLOSED: Session ended and grant revoked
    CLOSING --> REVOCATION_PENDING: Could not verify revocation
    REVOCATION_PENDING --> CLOSED: Reconciled / verified
    DENIED --> [*]
    GRANT_FAILED --> [*]
    EXPIRED --> [*]
    CLOSED --> [*]
~~~

**Grant success differs from session success.** Likewise, **TTL expiration** does not prove access ended if tokens, SSH keys, or role bindings linger and open TCP/stream sessions remain alive. Explicit **revoke/terminate and verify** steps are required.

### 8.2. Distinguishing Timeout Types

- **Grant TTL:** how long the entitlement allows starting a new session.
- **Session maximum duration:** maximum time an opened session may remain active.
- **Idle timeout:** disconnects on inactivity when the transport supports accurate detection.
- **Approval TTL:** when re-approval is needed if the grant has not been used.
- **Credential expiration:** actual token/cert lifetime honored by the control plane.
- **Reauthorization interval:** whether identity/permissions/incident state must be rechecked during long sessions.

These limits **must not be treated as a single clock**. A grant may stop issuing new sessions after 15 minutes while an established session continues for an hour without active termination. Storing an expiry timestamp in a portal database alone never enforces safety.

### 8.3. Revocation Must Be Evidenced

When expired or when a user's role changes:

1. Reject any new sessions under the old grant.
2. Terminate active sessions via adapter mechanisms.
3. Revoke or invalidate credentials/JIT bindings.
4. Verify at the control plane/runtime that no out-of-policy permissions remain effective.
5. Record revoke reason, timestamps, target, and result events.
6. If verification fails, transition to **REVOCATION_PENDING**, alert the owner, and follow the runbook.

Never claim instant revocation if systems have propagation delays; disclose and monitor that risk. If a long-lived credential was copied externally, closing the portal guarantees nothing.

### 8.4. Revalidate When the Target Changes

Between approval and session start, a Pod may be recreated, a new deployment rolled out, or service ownership transferred. Ensure:

- Bind sessions to specific target resource identities/revisions when appropriate.
- Re-resolve/reauthorize immediately before opening the connection.
- Deny or require re-approval if target/environment/owner changed meaningfully.
- Never let a session automatically “follow” onto a different pod outside its initial scope.
- Record actual target IDs at both session start and end.

An “`inventory-api` production” access request must never become permission to enter any Pod carrying an `inventory` label if labels are untrusted or forgeable.

## 9. Session Recording, Auditing, and Evidence Protection

### 9.1. Minimum Audit Trail

Even when every command cannot be recorded, capture at minimum:

| Evidence Type | Required Contents |
|---|---|
| **Request** | Request ID, actor/team, target/service/env, purpose, incident/change |
| **Identity** | Authentication context, role, MFA assurance, device policy result if used |
| **Policy** | Policy version, access decision, scope, and rationale |
| **Approval** | Approver identity, timestamp, TTL, constraints, non-self-approval |
| **Grant** | Grant ID, capability, credential reference, duration |
| **Connection** | Session ID, broker, runtime target, start/end, transport type |
| **Runtime audit** | Control-plane API calls and observed effects |
| **Recording** | Transcript/stream reference if permitted, integrity, redaction, and retention |
| **Revocation** | Termination/credential revocation result, expiry, exceptions |
| **Aftercare** | Notes, findings, incident links, follow-up/possible drift |

Audit stores must be trustworthy and protected against tampering/deletion. Never store history exclusively in a database modifiable by the same person holding production shell access without independent protections.

### 9.2. What Transcripts Cannot Prove

A terminal transcript records characters sent and received in a session, yet:

- Commands can invoke scripts or spawn child processes with opaque side effects.
- TTY control codes, binary streams, and full-screen interactive apps make transcripts hard to parse.
- Secrets may appear in output, creating **a new sensitive data store**.
- Network connections and port-forwarding payloads do not necessarily appear in transcripts.
- File transfers can occur via side channels outside the terminal.
- Direct API calls made when users hold alternate permissions bypass the broker.
- Audit data can drop segments during agent or network failures.

Therefore, **session recording is supplementary evidence, not a sandbox or preventive control**. Prevent harm using permissions, network, runtime controls, and application side-effect detection.

### 9.3. Protecting Recordings and Personal Data

Recordings can contain source code, system internals, customer data, and engineers' personal information. You must:

- Notify users and publish recording policies clearly.
- Restrict who can view, search, export, or download recordings.
- Encrypt at rest and in transit; manage retention, residency, deletion, and legal holds.
- Filter or avoid capturing secrets and sensitive data where feasible.
- Protect integrity/tamper-evidence and audit access to the recordings themselves.
- Never repurpose recordings into individual performance surveillance tools.
- Have a data-leak response procedure if a secret unexpectedly appears in a transcript.

Avoid claiming “100% redaction” via pattern matching. If a session can read raw credentials, the primary defense is **reducing that read access**, not hoping to mask it after capture.

### 9.4. When Recording Fails Mid-Session

Have a **pre-decided policy**:

- For sensitive sessions requiring mandatory recording, refuse to open the session if auditing/recording is down.
- If recording drops mid-session, detect it, safely terminate per published rules, and alert.
- For break-glass during severe incidents, a fallback audit path may exist if policy allows—never silently skip all logging.
- Afterward, reconcile session history, access grants, and runtime audits; document evidence gaps explicitly.

Never mask a recording failure behind a green “Completed” status. Audit quality is part of the support contract.

## 10. Emergency Break-Glass: A Special Path, Never the Default

### 10.1. When Is It Justified?

Break-glass is appropriate when a critical incident requires immediate mitigation and standard JIT/approval flows are unavailable or too slow, per organizational policy. It is **not meant for**:

- Reading logs already available in the portal.
- Arbitrarily bypassing quotas or network blocks.
- Skipping approval because a developer doesn't want to explain a reason.
- Testing unverified commands or technologies in production.
- Granting standing privileges to an “on-call” group.

### 10.2. Mandatory Break-Glass Controls

A responsible program defines:

1. **Eligibility:** authorized roles, incident severity classes, and preconditions.
2. **Identity assurance:** strong authentication and individual (non-shared) accounts.
3. **Scope:** narrowest feasible target/resource/capability.
4. **Timebox:** short TTL, no indefinite auto-extension; forced expiry and termination.
5. **Justification:** incident ID, reason, and reviewable purpose.
6. **Notifications:** immediate alerts to owners/security/on-call per policy.
7. **Audit:** access decision, session events, evidence/revocation.
8. **Post-use review:** who did what, any side effects/drift, confirmed access closure.
9. **Recovery:** handling IAM/broker/control-plane outages.
10. **Non-bypassable guardrails:** mandatory data and security policies cannot be skipped unless a lawful exception path exists.

If an organization maintains an emergency account, credentials must be tightly controlled with strict issuance/revocation and user-identity attribution—never turning a shared password into daily operations.

### 10.3. Incident Self-Service Does Not Mean Zero Approval

On-call engineers can have **pre-approved recovery actions**: fetching sanitized support bundles, viewing advanced metrics, running read-only debug checks, or rolling back within guardrails. These are faster and safer than a shell.

High-impact interactive access may still require independent approval/monitoring unless an explicit emergency lane applies. **Optimize recovery speed** by building typed, evidenced actions rather than defaulting to admin shells during incidents.

## 11. Self-Service API Contracts for Production Interaction

### 11.1. Separating Request, Approval, Grant, and Session

An API must never immediately hand out a cluster-admin kubeconfig or SSH credential just because a user clicked “Open terminal.” Separate:

- **Access request:** purpose, actor, target, capability, and duration.
- **Policy evaluation:** identity, risk, data classification, owner, and constraints.
- **Approval:** authorized approver, scope, and expiry bound to the request.
- **Access grant:** entitlement issued to a specific subject and target, typically short-lived.
- **Session:** active connection opened, with start/heartbeat/end/termination.
- **Revocation verification:** connection closed and entitlement confirmed inactive?

An approved grant does not mean a session is open; closing a browser tab does not mean credentials expired.

### 11.2. Illustrative Access Request

~~~http
POST /platform/v1/interactive-access/requests
Content-Type: application/json

{
  "serviceId": "inventory-api",
  "environment": "production",
  "target": {
    "selectorRef": "deployment/dep-502",
    "containerRole": "application"
  },
  "capability": "constrained-process-debug",
  "requestedDurationMinutes": 20,
  "reason": {
    "category": "incident-investigation",
    "incidentRef": "INC-321",
    "summary": "Inspect runtime state not visible through approved diagnostics"
  },
  "evidenceRefs": ["diag/diag-441", "trace/trace-159"]
}

HTTP/1.1 202 Accepted
Location: /platform/v1/interactive-access/requests/access-req-309
Content-Type: application/json

{
  "requestId": "access-req-309",
  "state": "PENDING_EVALUATION",
  "statusUrl": "/platform/v1/interactive-access/requests/access-req-309"
}
~~~

This is a **hypothetical IDP API**, not a standard Kubernetes/SSH/Backstage endpoint. The server must resolve targets and verify permissions; never trust client-supplied hosts, namespaces, roles, or containers.

### 11.3. Policy/Approval Evaluation Result

~~~json
{
  "requestId": "access-req-309",
  "state": "AWAITING_APPROVAL",
  "resolvedTarget": {
    "serviceId": "inventory-api",
    "environment": "production",
    "workloadType": "http-service",
    "deploymentId": "dep-502",
    "resourceRevision": "rv-502"
  },
  "grantedCapabilityIfApproved": "constrained-process-debug",
  "effectiveRestrictions": {
    "maxDurationMinutes": 15,
    "allowPortForward": false,
    "allowHostAccess": false,
    "requiresRecording": true,
    "requiresSessionBroker": true
  },
  "approval": {
    "policy": "production-interactive-high-risk",
    "requiredApproverRole": "authorized-production-responder",
    "expiresAt": "2027-01-15T10:30:00Z"
  }
}
~~~

Restriction fields in JSON **do not enforce themselves**; the broker, IAM, runtime, and network layers must enforce those decisions. Approvals must resist tampering/reuse and bind actor, target, capability, parameters, and TTL. If owner/deployment/policy changes, revalidate or re-approve.

### 11.4. Opening a Session from a Grant

Opening a session should:

1. Reverify subject, MFA/device posture, and unexpired grant.
2. Resolve and verify live target revision.
3. Confirm broker, audit/recording, and runtime adapter readiness.
4. Establish connection with short-lived, grant-scoped credentials.
5. Never hand privileged credentials to the browser/CLI if the broker can hold them safely.
6. Enforce session count limits, TTL, idle timeout, and transport type.
7. Record session ID, actor, target, audit reference, and start time.

~~~http
POST /platform/v1/interactive-access/requests/access-req-309/sessions
Content-Type: application/json

{
  "requestedMode": "constrained-process-debug",
  "acknowledgedRestrictions": true
}

HTTP/1.1 201 Created
Location: /platform/v1/interactive-access/sessions/sess-781
Content-Type: application/json

{
  "sessionId": "sess-781",
  "state": "CONNECTING",
  "serviceId": "inventory-api",
  "environment": "production",
  "expiresAt": "2027-01-15T10:42:00Z",
  "connectionRef": "broker-session/sess-781",
  "auditRef": "audit/sess-781"
}
~~~

If `connectionRef` is a signed URL or token, treat it as a **sensitive credential**: enforce TLS, TTL, subject/session binding, and replay protection where possible. Never treat a predictable URL as authorization.

### 11.5. Terminating a Session and Revoking

~~~http
POST /platform/v1/interactive-access/sessions/sess-781/terminate
Content-Type: application/json

{
  "reason": "Investigation completed"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/interactive-access/sessions/sess-781
~~~

**202 Accepted** only acknowledges the termination request, not that the connection is closed. Terminal states can be `CLOSED` or `REVOCATION_PENDING`. Never display success while credentials remain active.

~~~json
{
  "sessionId": "sess-781",
  "requestId": "access-req-309",
  "state": "CLOSED",
  "openedAt": "2027-01-15T10:27:00Z",
  "endedAt": "2027-01-15T10:38:00Z",
  "terminationReason": "USER_REQUEST",
  "accessGrantRevoked": true,
  "runtimeConnectionClosed": true,
  "auditEvidenceRef": "audit/sess-781",
  "targetStateReview": "PENDING"
}
~~~

History must enforce read permissions; never store plaintext credentials in responses, transcripts, or approval metadata.

## 12. Defense-in-Depth Policies and Supported Actions

### 12.1. Decisions Must Be Enforced at Every Stage

| Stage | Checks | Risk If Skipped |
|---|---|---|
| Request | Identity, team, service, data class, reason, capability | Wrong scope or metadata disclosure |
| Approval | Independent approver, target, TTL, policy version | Self-approval or overly broad grant |
| Grant | Scoped JIT credential/role | Privileges beyond intent |
| Session creation | Revalidate resource revision, actor, device, broker/audit readiness | Time-of-check/time-of-use race |
| During session | Runtime/egress controls, idle/max duration, monitoring | Long-lived sessions and out-of-scope actions |
| Termination | Disconnect active session, revoke credential, verify | Access persists after UI shows closed |
| Aftercare | Audit, incident link, drift/secret exposure review | Unnoticed side effects |

Conceptual policy model:

~~~text
decision = evaluate(
    verified_actor_identity,
    verified_team_and_role,
    identity_assurance_and_device_context,
    requested_capability,
    service_id_and_environment,
    resolved_runtime_target,
    data_classification_and_criticality,
    incident_or_change_reference,
    requested_duration,
    approval_and_policy_version,
    telemetry_and_audit_readiness
)
~~~

Never trust client-declared roles, environments, incident severities, or resource ownership. Authoritative systems must confirm them.

### 12.2. Capability Profiles Avoid a Single Shell Permission

| Profile | Allowed Activities | Enforcement to Prove |
|---|---|---|
| **observability-read** | Scoped logs/traces/metrics | Data redaction, query/auth scope |
| **runtime-diagnostic** | Schema-typed health/config/dependency checks | Typed adapter, no arbitrary commands |
| **process-snapshot** | Bounded process metadata capture | Memory data controls, CPU/time budgets, approval |
| **constrained-exec** | Run fixed tools with typed inputs | Broker restricts binary/args; no full exec outside this path |
| **interactive-shell-jit** | Broad-capability shell | Risk approval, hardened target, broker, audit/revocation |
| **network-tunnel-jit** | Tunnel to approved target/port | Destination/port, traffic controls, TTL |
| **privileged-debug** | Deep host/process namespace access | Dedicated platform/security procedure |

**A UI label saying `constrained-exec` does not magically turn Kubernetes `pods/exec` into single-command execution.** If runtime or broker enforcement cannot back it, do not offer the profile under that name.

### 12.3. Useful Error Codes

| Code | Meaning |
|---|---|
| `TARGET_NOT_FOUND` | Could not locate resource matching service/environment |
| `TARGET_CHANGED` | Deployment/owner/revision changed after approval |
| `ACTION_UNSUPPORTED` | Runtime/policy does not support that mode |
| `APPROVAL_REQUIRED` / `APPROVAL_EXPIRED` | Needs approval or re-approval |
| `ACCESS_DENIED` | Actor lacks permission for target/capability |
| `IDENTITY_ASSURANCE_INSUFFICIENT` | Requires matching MFA/device assurance |
| `AUDIT_UNAVAILABLE` | Cannot open session while mandatory recording/audit is down |
| `SESSION_LIMIT_EXCEEDED` | Exceeds session count/budget |
| `BROKER_UNAVAILABLE` | Unable to establish managed gateway channel |
| `REVOCATION_PENDING` | Revocation requested but verification incomplete |

Never expose internal hostnames, tokens, or sensitive policy logic in error messages. Every error should offer a **valid next step** or support owner.

### 12.4. Closing Broker Bypass Paths

Inventory all paths into production: kubeconfigs and the Kubernetes API, SSH/VPN/bastions, cloud consoles, service-account tokens, CI/CD robot credentials, debug endpoints, port-forwards, database admin consoles, and emergency accounts. If users can bypass the broker, portal controls are insufficient.

Every path must enforce **equivalent identity, scoping, timeboxing, enforcement, and auditing**, or be disabled when obsolete. Avoid leaving long-lived credentials without owners or periodic reviews.

### 12.5. Debugging Permission Does Not Equal Config Mutation Permission

If an investigation uncovers a misconfiguration, users should **record evidence and switch to a day-2 action** such as config/GitOps update, release rollback, secret rotation, or IAM request. An observation-only interactive grant does not authorize out-of-contract mutations.

When emergency in-session changes are unavoidable and allowed by policy, require **an incident ID, explicit authorization, change auditing, verification, and reconciliation back to the source of truth** so Pods/VMs are never left in an unreproducible hand-edited state.

## 13. Case Study: `inventory-api` Failing in Production After a Release

### 13.1. Situation

`inventory-api` (`team-inventory`) experiences intermittent HTTP 503s. Logs and traces reveal prolonged connection pool checkouts; metrics alone cannot distinguish a runtime leak from a dependency fault.

A developer asks: “Open a terminal to the production Pod so I can look directly and fix it.”

### 13.2. Diagnostic Path Before Granting Access

1. Catalog confirms owner, environment, deployment, and artifact digest.
2. Developer inspects metrics, traces, and logs filtered by deployment and request ID.
3. Runs certified diagnostics for database connectivity and config diff.
4. Attempts reproduction in staging if data/tests fit.
5. If still insufficient, captures a bounded, pre-redacted process snapshot.
6. Only if still needed, requests an interactive capability citing incident ID and `evidenceRefs`.

The platform team should not force users into a shell when a schema-typed check suffices—nor prohibit a legitimate escalation path without support alternatives.

### 13.3. Controlled JIT Flow

| Stage | Action | Result/Evidence |
|---|---|---|
| Request | Developer provides reason, env, target, duration, diagnostic evidence | Access request with identity and correlation |
| Policy | Verifies owner/on-call, MFA, classification, risk | Policy decision and required approval |
| Approval | Authorized responder approves exact scope | Audit of approver, TTL, and contract |
| Grant | Broker creates short-lived credential for resolved target | Grant ID/expiry, no raw credentials output |
| Session | Approved mode only, time-bounded, monitored/audited | Session ID, actual target, start/end |
| Result | Saves sanitized findings, linked to incident | Complete evidence; no secrets copied to tickets |
| Aftercare | Terminate/revoke, check drift and residual access | Honest `CLOSED` or `REVOCATION_PENDING` |

### 13.4. When Configuration Needs Fixing

If a connection pool setting is wrong, use the configuration update action through **schema and GitOps/source of truth**, then verify rollout and SLIs. Never edit files directly inside a Pod and walk away: edits vanish upon recreation, cause drift, and lack change auditing.

When a production runtime has no shell or policy forbids process memory access, return **UNSUPPORTED_BY_RUNTIME/POLICY_DENIED** and suggest managed diagnostics, sanitized support bundles, or coordinating with the capability owner—never instruct users to “turn off security.”

### 13.5. True Outcome

The developer's desired outcome is **finding root cause, fixing via a supported path, and recovering the application with evidence**—not “getting inside a container.” Completing triage without ever opening a shell is often an IDP success.

## 14. Case Study: `notification-worker` and Accessing Stateful Processes

### 14.1. Why HTTP API Debugging Patterns Do Not Transfer Directly

A **notification-worker** pulls queue messages, holds leases/offsets, and triggers side effects on downstream providers. Seeing queue lag rise, a developer wants to attach a debugger directly to the live consumer.

The risk goes beyond process read access. Attaching, pausing, editing memory, or restarting at the wrong moment can:

- Expire message leases, causing the broker to redeliver the same messages.
- Cause duplicate side effects when downstream succeeded before ack completed.
- Trigger consumer group rebalances, spiking queue lag abruptly.
- Abandon uncheckpointed tasks requiring controlled recovery.
- Spike retries/DLQ or overload an already struggling dependency.
- Expose sensitive message payloads when the debugger inspects memory.

Consequently, an `interactive-shell` capability supported for stateless HTTP APIs is **not automatically supported** for queue workers. The support matrix must evaluate workload runtimes and semantics.

### 14.2. Least-Privilege Investigation Path

1. Check lag, processing rate, retries, DLQ, consumer group state, and deployment timeline.
2. Filter logs by sanitized message correlation ID.
3. Run queue health/consumer status checks via read-only capability adapters.
4. Check downstream latency, consumer permissions, config, and resource saturation.
5. Replay synthetic messages in a test queue or sandbox for reproduction.
6. If interactive debugging is still required, verify pause/drain/checkpoint behavior and disruption thresholds upfront.
7. If the goal is retry/replay/purge or consumer restart, transition to a **separate state-changing day-2 action**.

### 14.3. Additional Preconditions If Interaction Is Required

| Condition | Rationale |
|---|---|
| Documented broker delivery and ack semantics | Never assume exactly-once message processing |
| Verified idempotency/transaction boundaries | Ensures safe handling of duplicate side effects |
| Tested graceful drain and pause/resume | Avoids stalling the entire consumer group indefinitely |
| Queue lag/DLQ monitoring | Detects degradation caused by the debugger |
| Short session TTL and process limits | Prevents pausing processes past lease timeouts |
| Data classification on message payloads | Protects customer data in memory/transcripts |
| Incident runbook and owner | Ensures someone can recover if a worker fails to resume |
| Narrow target/network scope | Prevents using worker identity to scan other services |
| Recovery path | Valid resume/restart/replay mechanism on failure |

**Sometimes the right call is refusing production debugger access.** A synthetic-data replica and typed diagnostics often deliver sufficient evidence with far less transactional risk.

### 14.4. Dependency Ownership Is an Independent Boundary

The `notification-worker` team does not automatically get admin credentials for databases or queue consoles. Operations like **purge, replay, manual ack, or data edits** carry business side effects requiring separate approvals, idempotency, and auditing. Never let diagnostic sessions turn into a backdoor for those actions.

## 15. Testing Production Interactive Access Before Declaring It Supported

Interactive paths carry high blast radius; safety is never proven by one engineer successfully clicking “Connect” in staging. Test **permissions, scoping, runtime isolation, session lifecycle, audit accuracy, and failure handling**.

### 15.1. Layered Test Matrix

| Test Area | Happy Path | Negative/Failure Case |
|---|---|---|
| **Identity** | User SSO/MFA, valid role | Expired token, insufficient MFA, revoked user |
| **Catalog/target** | Resolved service/env/resource | Cross-team, name collision, recreated Pod |
| **Approval** | Authorized approver and scope | Policy-violating self-approval, reused or expired approval |
| **Grant** | JIT bound to actor/target/capability | Grant opens wrong resource or persists past TTL |
| **Kubernetes authz** | Subresource matches permission | Exec/attach/portforward outside allowlist |
| **Capability** | Constrained action truly constrained | Restricted profile still grants full shell |
| **Network** | Only approved routes/ports | Tunnel to another dependency/admin endpoint |
| **Session lifecycle** | Connect, heartbeat, close, revoke | Browser disconnect, worker crash, orphaned session |
| **Timeouts** | TTL/idle/max duration enforced | Session stays alive after expiry |
| **Recording/audit** | Complete events, data protected | Recorder drops connection, audit gaps |
| **Data protection** | No out-of-scope exposure | Synthetic secrets in files/env/recordings |
| **Availability** | Debugging respects guardrails | Process pause, memory/CPU spike |
| **Break-glass** | Incident scope and post-use review | Missing reason, missing TTL, broad scope |
| **Aftercare** | Revocation and drift checks | IAM binding remains active, out-of-GitOps config edits |

### 15.2. Priority Negative Tests

1. A user from `team-orders` requests `exec` into production `inventory-api` without authorization → **DENIED** before issuing a grant.
2. A developer with log-read permission directly calls `pods/exec` or `port-forward` → runtime/control plane rejects; UI hiding is never treated as protection.
3. Request approved for staging is altered to production → approval invalidated.
4. Approval issued to actor A is reused by actor B via request ID → cannot open session.
5. Deployment is recreated after approval → target revision/UID mismatch forces revalidation.
6. User requests constrained diagnostics yet asks for interactive shell or privileged container → rejected.
7. MFA/device posture falls short → must satisfy valid assurance flow, never falling back to weaker security.
8. Mandatory audit/recording disconnects → policy fails closed or follows published emergency rules.
9. Port-forward requested to target/port outside allowlist → no data-plane connection allowed.
10. Two services share a namespace: team A tries using its Role to `exec` into service B → detects unenforceable boundary and requires policy/architecture redesign.
11. Session stays open when JIT grant expires → broker/adapter terminates it or flags risk if unsupported.
12. Browser client disconnects abruptly → cleanup/TTL and credential revocation execute.
13. Concurrent sessions exceed limits → rate/concurrency controls enforce cap.
14. Broker restarts mid-session → reconciles active sessions without leaving orphaned access.
15. Unapproved ephemeral debug image requested → admission and image policies block.
16. Synthetic secret appears in output → recording/export controls protect it and tests catch leakage.
17. User's role is revoked mid-session → terminates session and logs control-plane audit.
18. Break-glass requested without valid incident context → denied per policy.
19. Revocation cannot be verified → **REVOCATION_PENDING**, alerts owner; never reports `CLOSED`.
20. User edits config during an observation-only debug session → defense-in-depth, detection, and follow-up detect/contain it.
21. Client alters TTL or resource after approval → server catches via request fingerprint.
22. Session token replayed from another device/actor → token/auth binding blocks per capability.
23. Target changes owner while awaiting approval → reauthorizes before granting.
24. Recorder captures sensitive content → retention/access controls and data-incident workflow engage.

**Never perform destructive tests, unauthorized intrusions, or live production data reads.** Use authorized sandboxes, mock workloads, synthetic credentials, and controlled fault injection. Where a runtime cannot enforce a capability constraint, **publish it as a support limitation** rather than masking it with a green test.

### 15.3. Access Infrastructure Fault-Tolerance Testing

- Can the broker restart while multiple sessions are open without losing audit records?
- Could a slow policy/approval service cause a request timeout while still issuing a grant?
- Can a dropped session channel reconnect, and does reconnection reverify permissions and TTL?
- If an IAM/role binding is removed while a connection is open, does the system detect and terminate it?
- When the control plane cannot verify revocation, are alerts/escalations and isolation procedures triggered?
- If recording storage hits quota, does the system refuse opening sessions requiring recording?
- When audit collectors arrive late/out-of-order, does correlation by session ID remain accurate?
- If a debugger spikes CPU/memory, do resource caps/kill switches protect availability?
- If the broker fails during an incident, is there a reliable low-privilege diagnostic and escalation path?

The **outcome of fault testing** is not just handling errors, but **never escalating privileges, never leaving orphaned sessions, and never claiming revocation succeeded without proof**.

### 15.4. Supported/GA Readiness Criteria

Before marking an interactive capability Supported for production, require:

1. Clear user jobs and support scope by workload/runtime/environment.
2. Completed threat model, data classification, and risk review.
3. Verified identity, target resolution, policy/approval, and IAM enforcement.
4. Evidenced JIT grants, active session termination, and revocation verification.
5. Configured audit/recording/retention with published limitations.
6. Passing negative tests for cross-team, bypass, stale target, privilege escalation, and audit failure.
7. Support owner, on-call, runbooks, and broker/IdP outage plans.
8. Versioned API contracts, compatibility matrices, deprecation, and migration paths.
9. Pilot with real developers/on-call within authorized scope; UX and safety feedback gathered.
10. Metrics tracking incident impact, session counts, access exceptions, and revocation lag.

A working terminal in staging **is never enough to declare interactive production access production-ready**.

## 16. Measuring Self-Service by User Outcomes and Risk

### 16.1. The North Star Is Not Terminal Session Volume

If a platform team boasts “500 production terminal sessions per month,” that may signal **DX lacks good logs and diagnostics**, not success. A better goal:

> Developers/on-call **identify root causes and recover services along supported paths**, with least privilege, controlled duration, and bounded impact—without standing credentials or out-of-scope access.

Do not maximize interactive sessions. A golden path with strong observability and typed diagnostics should **reduce the need for shells**.

### 16.2. Product and Safety Metrics

| Category | Metric | Purpose |
|---|---|---|
| **Task outcome** | Rate of triage jobs gathering sufficient evidence to act | Measures users solving problems |
| **Self-service** | Rate of jobs resolved without platform engineers acting on users' behalf | Reduces manual dependency |
| **Time to evidence** | Time to useful evidence by incident/workload | Identifies UX bottlenecks |
| **Escalation ladder** | Rate of jobs solved via logs/diagnostics before shell | Guides investment in lower-privilege tools |
| **JIT hygiene** | Ratio of short-lived grants vs. standing privileged grants | Tracks exposure window |
| **Grant lifecycle** | Pending/approved/denied rates, session open latency | Improves policy/approval UX |
| **Revocation** | Time from close/expiry to confirmed revocation | Measures orphaned-access risk |
| **Policy conformance** | Unauthorized attempts blocked, target mismatches, audit completeness | Ensures guardrails hold |
| **Session reliability** | Connect success, broker errors, lost audits, orphan sessions | Operational health of access tooling |
| **Side effects** | Access-related incidents/drift/data exposures | High-priority risk reviews |
| **Developer confidence** | Do users understand permissions, limits, and next steps? | Task studies/feedback |
| **Total support cost** | Is approval/review effort justified relative to reduced downtime? | Balances product investment |

**Never treat raw `DENIED` counts as bad performance:** accurate denials protect data. Classify denials by cause: mandatory policy, stale catalog ownership, missing valid permissions, confusing UX, or unsupported needs.

### 16.3. Job-Based Metric Formulas

~~~text
self_service_triage_completion_rate =
  valid_triage_jobs_where_developer_gathers_evidence_and_meets_DoD
  / valid_triage_jobs_with_full_observation_window

interactive_escalation_rate =
  triage_jobs_requiring_production_interactive_session
  / valid_triage_jobs_with_full_observation_window

confirmed_revocation_rate =
  sessions_with_confirmed_connection_termination_and_access_revocation
  / sessions_reaching_termination_within_observation_window

revocation_latency =
  timestamp_revocation_verified
  - timestamp_expiry_or_termination_requested_per_definition
~~~

Never turn client retries into separate jobs, nor force pending end-of-period jobs into failures. Sessions lacking verified revocation must surface as a **risk backlog**, never dropped from the denominator to make dashboards look cleaner.

### 16.4. Hypothetical Data Example

Suppose 100 valid production triage jobs had full observation windows:

| Completion Path or Status | Job Count |
|---|---:|
| Completed via logs/metrics/diagnostics without interactive access | 57 |
| Completed using a scoped JIT interactive session | 13 |
| Completed, but required platform/SRE intervention | 18 |
| Did not reach investigation outcome | 12 |
| **Total** | **100** |

Triage completion rate is **88%**; self-service rate is **70%**. Interactive escalation in this example is **13%** across all jobs. These are illustrative numbers; they **do not prove** 88% of incidents were resolved, since the outcome measured here is isolation and evidence collection.

If 13 sessions opened yet only 12 have verified revocation evidence, the confirmed revocation rate is **12/13 ≈ 92.3%** in that cohort. The unverified session requires investigation—it cannot be assumed revoked just because the UI timer ran out.

### 16.5. Interpretation Caveats

- **Incidents vary:** simple dependency glitches and complex data incidents take different times.
- **Selection bias:** experienced on-call engineers may be assigned the hardest incidents.
- **Metric gaming:** cutting shell sessions by hiding the button without providing diagnostics drives MTTR up.
- **Missing audits:** “no record” never means “nobody accessed it.”
- **Incident severity:** cohort by severity and data classification rather than comparing raw averages unconditionally.
- **Privacy:** never use session recordings for individual grading; analyze by job/team/cohort where appropriate.

Scorecards must place **DX outcomes alongside security/reliability guardrails**. Speeding up triage while leaking data or destabilizing production is not an acceptable improvement.

## 17. Common Anti-Patterns and Alternatives

| Anti-Pattern | Why It Is Dangerous or Poor UX | Better Design |
|---|---|---|
| **Every developer holds production kubeconfig** | Standing privileges, hard to revoke and audit per job | SSO/JIT via broker, permissions by service/capability |
| **A debug group has `cluster-admin`** | Can impact all tenants and the control plane | Minimal roles, segregated scopes, separate privileged procedures |
| **Hiding the Terminal button only in frontend** | Direct API/SSH still grants access | Enforce at IAM, Kubernetes/runtime, network, and broker |
| **UI-labeled “Read-only shell”** | Real shell can read secrets/write files/make network calls | Typed read-only diagnostics; avoid misleading labels |
| **One namespace Role shared across sensitive services** | Allows entering other Pods in the same namespace | Tenant isolation, target enforcement, or namespace redesign |
| **Granting `exec` implies `attach` and `port-forward`** | Capabilities carry distinct impact profiles | Separate permissions/actions and approvals |
| **Shared root/SSH private keys** | No actor attribution, hard to revoke individually | Federated/short-lived identities and auditing |
| **JIT token expires while session stays active** | Real privileges linger past deadline | Active session termination + confirmed revocation |
| **Reusing approvals for new targets** | Skips risk and permission review | Bind approvals to actor/target/action/revision/TTL |
| **Launching into Pods by user-entered labels** | Target spoofing, namespace/tenant confusion | Resolve trusted UIDs/references and revalidate |
| **Forcing everyone to request shell just for logs** | Ticket toil and unnecessary privileges | Catalog log viewer, typed diagnostics, runbooks |
| **Treating port-forward as read-only** | Can expose admin UIs or exfiltrate data | Destination/port scoping, network controls, data-plane audit |
| **Arbitrary ephemeral debug images** | Bypasses provenance, hardening, and resource limits | Approved images/profiles and admission controls |
| **Treating recording as a sandbox** | Transcripts neither block commands nor show all side effects | Runtime/network/IAM prevention + multi-layer audit |
| **Storing raw recordings indefinitely** | Builds an unmanageable trove of leaked secrets | Retention, encryption, access controls, redaction policies |
| **Pasting raw transcripts into public tickets** | Leaks code, credentials, or customer data | Permissioned links and sanitized metadata/evidence |
| **Break-glass without incident ID or TTL** | Becomes standing admin access | Scope, TTL, strong auth, alerts, post-use review |
| **Banning all interactive access without diagnostics** | Developers build workarounds; MTTR rises | Escalation ladder, managed diagnostics, support |
| **Editing production config inside a shell** | Drift, lost edits on recreate, unreviewed changes | Contract-bound self-service config/GitOps actions |
| **Marking `CLOSED` when browser closes** | Credentials/runtime connections may persist | Revoke, terminate, verify, and `REVOCATION_PENDING` |
| **Service ownership = reading all customer data** | Violates data classification and privacy policies | Separate data authorization, least privilege |
| **Counting terminal sessions as success** | Incentivizes heavy privileges over solving jobs | Task outcomes, safe diagnostics, revocation hygiene |
| **Fail-open on audit/broker outage** | Loses control right when risk peaks | Policy-defined fail-closed or pre-designed emergency fallback |
| **One debug tool for all workloads** | Ignores state, broker semantics, managed services | Support matrix by runtime/workload/capability |

### 17.1. “Removing the Shell Button” Is Not Enough If Standing Access Remains

A platform team might hide the interactive access button while leaving every developer with an existing `cluster-admin` token. The product **looks safer** while real privileges remain unchanged. Rollout must inventory existing credentials, roles, SSH keys, and bastion paths with owners, reviews, and removal plans.

### 17.2. “Allowing Shells If Everything Is Recorded” Is Also Insufficient

Recording aids investigation yet creates sensitive data liabilities and never prevents side effects. Before supporting shells, determine the **actual process, filesystem, network, data, and host permissions** inside a session. If you cannot constrain them sufficiently, offer managed diagnostics or isolated replicas instead.

## 18. Roadmap for Rolling Out Interactive Access Controls

### Phase 1 — Discover Needs and Existing Access Paths

1. Interview developers/on-call about past production logins; identify what jobs they actually needed to do.
2. Review incident tickets, logs, and runbooks for observability/diagnostic gaps.
3. Inventory all production access paths: Kubernetes, SSH, cloud consoles, IAM roles, CI credentials, port-forwards, debug consoles.
4. Classify targets, data sensitivity, owners, runtimes, and potential side effects.
5. Write a threat model stating non-negotiable organizational hard constraints.
6. Pick one or two genuine interactive-access scenarios while steering the rest to self-service diagnostics.

**Output:** access inventory, categorized user jobs, and an owned threat model.

### Phase 2 — Define Contracts, Policies, and Per-Runtime Support

1. Design permission/action IDs for read-only, diagnostic, constrained exec, full shell, attach, port-forward, and privileged debug.
2. Define scopes: actor, service/environment, target, data class, incident, TTL, and device assurance.
3. Select JIT/PAM/SSO/broker patterns per runtime.
4. Define risk-based approvals, separation of duties, break-glass, and support paths.
5. Design APIs for request/approval/grant/session/terminate and an error taxonomy.
6. Lock in genuinely enforceable constraints: network, OS, Kubernetes RBAC, admission, credential scope.
7. Publish a support matrix explicitly listing capabilities that cannot be safely provided.

**Output:** versioned access contract and verifiable policies.

### Phase 3 — Build Broker and Test Boundaries

1. Connect catalog/resource resolver to trusted runtime sources using resource UIDs/revisions where appropriate.
2. Integrate identity/MFA, short-lived grants, and approval records.
3. Build the session gateway, auditing, mandatory recording, and session lifecycle.
4. Block or equivalently constrain direct paths bypassing the broker.
5. Implement TTLs, idle timeouts, session limits, active termination, and orphan-session reconciliation.
6. Run negative/fault tests covering stale targets and policy updates.
7. Test data access permissions and secret exposure via process memory/debuggers.
8. Document runbooks for broker outages, audit failures, and pending revocations.

**Output:** a sandbox/staging access path proven across successes, denials, and revocations.

### Phase 4 — Risk-Based Production Pilot

1. Select a representative cohort of on-call responders, services, and runtimes with monitoring/incident response.
2. Enable the **least-privileged capability** in the support matrix—never enabling full shells everywhere at once.
3. Verify identity, approval, actual targets, recording, TTLs, and revocation on authorized production paths.
4. Collect feedback: do users understand permissions, limits, and when to use logs vs. shells?
5. Track denied requests, policy friction, session errors, orphaned grants, and access-related incidents.
6. Review data/privacy, support ownership, and session termination during broker failures.
7. Expand capabilities only based on evidenced need and acceptable risk.

**Output:** explicit Supported/Conditional/Preview or Unsupported decisions per runtime/environment.

### Phase 5 — Improve the Product and Reduce Shell Demand

1. Categorize production sessions by reason and evidence gaps without grading individuals.
2. Turn repetitive shell needs into logs/metrics/traces/typed diagnostics or safe day-2 actions.
3. Measure time to evidence, self-service diagnosis, and interactive escalation rate.
4. Retire unused credentials/roles, expired unrevoked access, and legacy bypasses.
5. Version policies/APIs/adapters and publish deprecations/migrations on behavior changes.
6. Periodically review break-glass usage, audit quality, recording retention, and runtime isolation.
7. Feed improvements back into golden paths so new services launch with strong telemetry and runbooks.

**Output:** an IDP enabling on-call responders to resolve jobs **with fewer privileges and fewer direct production logins**.

### 18.1. Role and Responsibility Assignment

| Role | Responsibility |
|---|---|
| **Platform product owner** | Prioritizing needs, product scope, trade-offs, and outcome measurement |
| **IAM/PAM owner** | Identity assurance, JIT grants, TTLs, and revocation |
| **Runtime/platform owner** | Broker/adapters, Kubernetes/SSH/cloud authz, auditing, availability |
| **Service owner / developer** | Justifying need, target, application safety, and investigation outcomes |
| **On-call / incident commander** | Coordinating incident sessions, protecting SLOs, and aftercare |
| **Security/data owner** | Risk reviews, data/secrets policies, break-glass, and recording rules |
| **Compliance/privacy owner (as needed)** | Retention, residency, audit access, and data-use governance |
| **SRE/support** | Runbooks, troubleshooting, monitoring broker, handling unrevoked sessions |

These do not require eight separate teams. What matters is **assigning clear ownership for every decision** with zero gaps between who grants access, who uses it, who owns the resource, and who resolves failed revocations.

## 19. Checklist for Evaluating an Interactive Access Path

### 19.1. Needs and Support Scope

- [ ] Specific user job defined with evidence of why logs/typed diagnostics are insufficient.
- [ ] Classified clearly into constrained diagnostics, shell, attach, port-forward, or debugger.
- [ ] Non-goals and prohibited scenarios are published.
- [ ] Service catalog records owner, environment, runtime type, version, sensitivity, and support contacts.
- [ ] Target resource resolves from an authoritative source; never trusts client-supplied names or labels.
- [ ] Support matrix clearly defines supported paths/runtimes/environments/capabilities with owners.
- [ ] Safe alternative investigation paths exist where interactive access is unsupported.

### 19.2. Authentication, Authorization, Issuance, and Revocation

- [ ] Individual identity verified with risk-appropriate SSO/MFA.
- [ ] Permissions evaluate actor, team, service, environment, data classification, and capability.
- [ ] Access grants carry appropriate TTL, approval, and purpose/incident references.
- [ ] No standing cluster-admin or shared root credentials by default.
- [ ] Approvals cannot be reused across different actors/targets/actions.
- [ ] Revalidation runs if target/owner/revision changes before opening a session.
- [ ] Broker/gateway genuinely enforces scope rather than relying on UI labels.
- [ ] Direct kube API/SSH/cloud console paths are equivalently controlled.
- [ ] `exec`, `attach`, and `port-forward` permissions are separated.
- [ ] Maximum session duration and idle timeouts are enforced where supported.
- [ ] Active session termination and credential revocation verification exist.
- [ ] Unverified revocations never falsely report `CLOSED`; owner/escalation triggers.

### 19.3. Runtime, Data, and Stability

- [ ] Process identity, root/privilege escalation, mounts, and secret exposure evaluated.
- [ ] Runtime/network egress is scoped; out-of-contract admin endpoints remain blocked.
- [ ] Ephemeral debugger images/provenance/privileges are governed if enabled.
- [ ] Resource/session budgets bound workload impact.
- [ ] Data classification governs terminal output, memory, recordings, and exports.
- [ ] Recording is never treated as a mechanism preventing side effects.
- [ ] Policy covers outages of mandatory auditing/recording.
- [ ] Runtimes without interactive access are documented clearly rather than bypassed.
- [ ] Runbooks cover debugging causing pauses, restarts, lag, or drift.

### 19.4. Auditing, Testing, and Operations

- [ ] Logs access requests, identity, policy/approvals, grants, sessions, termination, revocation, and aftercare.
- [ ] Audits/recordings enforce access controls, retention, integrity, and privacy policies.
- [ ] Negative tests cover cross-team, stale targets, privilege escalation, and session bypasses.
- [ ] Fault tests cover broker crashes, network drops, audit outages, and pending revocations.
- [ ] API contracts and state machines define clear error codes.
- [ ] Broker has an accountable support owner/on-call and access-incident runbooks.
- [ ] Processes exist to review break-glass usage and unrevoked privileges.
- [ ] KPIs track triage completion, escalation rate, revocation latency, and safety incidents.
- [ ] Note: domain QA validates accuracy/scenarios; this document defines a design framework.

## 20. Practical Exercises

### Exercise A — Evaluating a Production Shell Request

A developer for **inventory-api** reports HTTP 503 errors and asks for a production kubeconfig with `cluster-admin` for 24 hours “for easier debugging.”

Propose:

1. Jobs-to-be-done questions and evidence to gather first.
2. Escalation ladder from logs/traces/diagnostics to interactive access.
3. A valid `AccessRequest`: subject, service, environment, target, capability, duration, incident, and approval.
4. Permissions that must never be bundled with log reading.
5. How to revalidate if the deployment recreates after approval.
6. How to close the session, revoke the JIT grant, and verify zero residual access.
7. Three denial scenarios and their appropriate support paths.

**Passing criteria:** solves the triage need without granting standing `cluster-admin` or cross-service access.

### Exercise B — Kubernetes RBAC Is Not a Command Policy

A team has permission to read Pods and logs in `inventory-staging` and now wants to run a diagnostic command inside a container. Do the following:

- Distinguish `pods`, `pods/log`, `pods/exec`, `pods/attach`, and `pods/portforward`.
- Explain why a log-reading Role must not implicitly include `exec`.
- Identify capabilities and limits of native RBAC for restricting specific commands.
- Propose a typed diagnostic action with output schema and timeout to replace a shell where possible.
- Describe one risk when a namespace hosts Pods from multiple services.
- Describe testing denial when a caller invokes the Kubernetes API directly outside the portal.
- Explain why ephemeral debuggers are not automatically safe just because they are temporary.

### Exercise C — Designing a JIT Broker and Lifecycle

Using an architecture with a portal, catalog, policy engine, broker, Kubernetes API, and audit store, design:

1. State machine from `REQUESTED` to `CLOSED` or `REVOCATION_PENDING`.
2. Request/approval/grant/session contracts bound to specific actor and target.
3. Grant TTL, session duration, idle timeout, and revocation handling.
4. Flow when a user's role is revoked mid-session.
5. Flow when the browser loses network connectivity while the session remains live.
6. Recording protection and handling when auditing drops mid-session.
7. At least six negative/fault tests proving the broker leaves no orphaned privileged access.

**Passing criteria:** portal expiration times match actual termination and verification of **real underlying privileges**.

### Exercise D — Debugging a Stateful Queue Worker

`notification-worker` has rising queue lag while processing transactional messages. An on-call responder wants to attach a debugger to all production consumers to inspect state.

Write an assessment covering:

- Which log/metric/trace/queue-health signals to examine first.
- Which read-only diagnostics can replace a debugger.
- Risks of pausing/attaching to leases, acks, retries, duplicate side effects, and DLQs.
- When debugging must be prohibited or deferred.
- Which runbooks/owners/monitors are needed if a constrained session is allowed.
- Why worker debug access never authorizes queue purge/replay.
- What constitutes investigation DoD, distinct from “session opened successfully.”

### Exercise E — Correcting Metrics and Exposing JIT Gaps

A system recorded 100 production triage jobs: 57 completed without an interactive session, 13 self-completed with a JIT session, 18 required platform operator intervention, and 12 remain incomplete. Among the 13 sessions, only 12 have revocation evidence.

Do the following:

1. Calculate triage completion rate and self-service completion rate.
2. Calculate interactive escalation rate across all jobs.
3. Calculate confirmed revocation rate and explain why one missing revocation matters.
4. Explain why “13/13 sessions closed in UI” does not prove safety.
5. Design a workflow and ownership for `REVOCATION_PENDING`.
6. Choose two observability improvements to reduce shell demand next period.
7. Define one non-bypassable security guardrail that cannot be traded off for faster KPIs.

*Hint:* 88/100 = **88%** triage completion; (57+13)/100 = **70%** self-service; 13/100 = **13%** interactive escalation; 12/13 ≈ **92.3%** confirmed revocation in that session cohort. These are hypothetical numbers, not live operational data.

### Self-Check Questions

1. Why does a “read-only shell” not guarantee read-only behavior?
2. When should telemetry or typed diagnostics be used instead of an interactive shell?
3. The service catalog helps select resources, so why is it insufficient for authorization?
4. Which capabilities must be separated from `pods/log` in Kubernetes?
5. Why is native RBAC not a command-allowlist tool inside a shell?
6. What risks can port-forward introduce even without modifying manifests?
7. Through which paths can an ephemeral debugger access processes/secrets depending on runtime?
8. How do JIT grant TTL, session TTL, idle timeout, and credential expiry differ?
9. Why does closing a browser fail to prove the session and credentials were revoked?
10. Can an existing approval apply to a new Pod if the deployment recreates?
11. What blind spots exist in session recording?
12. Why must recordings themselves be strictly protected data?
13. When is break-glass used, and who is responsible for post-use review?
14. Why does a debug session not grant permission to change production configuration?
15. How do you prevent cross-team access when services share a namespace?
16. What should on-call do when the broker cannot verify revocation?
17. How is an `INCONCLUSIVE` diagnostic more useful than a false `PASS`?
18. Why does lowering terminal sessions by disabling the button rarely improve DX?
19. How do you measure triage completion without surveilling individual performance?
20. What conditions must be met before labeling an interactive capability Supported?

**Completion criteria:** designs must connect **developer job → evidence/alternatives → verified actor and target → JIT permission/grant → bounded session → audit → confirmed revocation → investigation outcome**, with guardrails for data and availability.

## Conclusion

**Controlling interactive access to production processes or environments** is simultaneously a security, operations, and developer-experience challenge. An IDP treating developers as product users neither forces them to request admin rights just to read logs nor turns production terminals into unrestricted self-service buttons.

The right path starts from the **service catalog, logs, traces, and typed diagnostics**. When deep interaction is required, the platform must grant access to the right person, service/environment, capability, and duration—combining SSO/MFA, JIT grants, risk-based policies, a session broker, runtime/network controls, and auditing. Capabilities like **Kubernetes `exec`/`attach`, `port-forward`, SSH, and ephemeral debuggers carry distinct limits and side effects**, so they must never be bundled into one “debug” permission. **Closing a UI does not equal revoking access**; active sessions must be terminated and real credentials verified inactive.

Ultimately, value lies not in the number of shell sessions opened, but in enabling developers/on-call to **gather evidence, recover, or take responsible next steps—cutting incident duration while safeguarding data and production integrity**. Measuring true outcomes and continuously converting recurring needs into safe diagnostic actions is how an IDP matures as an internal product.

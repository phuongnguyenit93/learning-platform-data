# Disable Unnecessary Features

## Learning Objectives

After this lesson, you can:

- Explain why unused features, services, network ports, or permissions still create risk even when no legitimate user uses them.
- Distinguish **disabling a feature**, **restricting access**, **hiding UI**, and **removing a component** when designing **secure defaults**.
- Identify capabilities that should be disabled by default across applications, APIs, containers, operating systems, networks, databases, and cloud resources.
- Design intentional feature enablement mechanisms with defined scope, ownership, and verification.
- Verify post-deployment configuration and respond safely when configuration is missing, malformed, or altered unexpectedly.

## 1. Why Is an "Unused" Feature Still a Risk?

A system can be attacked through any point where it **accepts requests, processes data, or holds permissions**, including points outside main business workflows. For example:

- An experimental API remains deployed and directly callable even though it does not appear in the UI.
- An internal diagnostics page returns environment variables or connection details when someone hits the right URL.
- Sample accounts, default plugins, or remote-control services remain active even though operations never use them.
- A database listens on a public network interface while the application only connects over a private network.
- A worker is permitted to send traffic to any Internet address even though it only needs to call one internal service.

All these capabilities contribute to the **attack surface**: the set of points where attackers can interact, exploit misconfigurations, or abuse privileges.

The principle here is: **if it is not needed, do not enable it; without clear justification and protective conditions, do not expose it**. Only when a feature is genuinely required does the design team allow it to operate within minimal scope.

This connects directly to secure design principles:

| Principle | Connection to Disabling Unnecessary Features |
|---|---|
| **Secure defaults** | Initial state is disabled or denied until an approved configuration exists. |
| **Minimize attack surface** | Eliminate unnecessary endpoints, listeners, protocols, permissions, and components that could be exploited. |
| **Least privilege** | Components are permitted only the operations and connections needed for their tasks. |
| **Defense in depth** | Disabled features are reinforced by network, identity, and authorization controls to contain single configuration errors. |
| **Fail secure** | Missing enable flags, invalid configs, or config-system errors do not automatically open sensitive features. |

**Reducing the attack surface does not mean disabling things indiscriminately.** Authentication, security event logging, service health checks, or patching mechanisms may be critical operational requirements. Decisions must be grounded in actual need, risk, and impact of disabling.

## 2. Distinguishing Four Ways to Handle a Feature

The same feature can be restricted in multiple ways, with differing levels of protection.

| Approach | What Changes? | Example | Limitation to Remember |
|---|---|---|---|
| **Hide UI** | Remove buttons or links from the UI. | Hide the "Export all data" button. | Backend API may still be callable; this is not a security control. |
| **Restrict access** | Feature exists but requires matching network, identity, or permissions. | Admin endpoint accepts only authorized operators. | Handler code and entry point still exist and require maintenance and testing. |
| **Disable feature** | Component is not initialized, endpoint is not registered, or service does not listen. | Register diagnostic routes only in authorized dev environments. | Must verify actual runtime state to avoid ineffective config flags. |
| **Remove component** | Do not package or install code, plugins, or services that are no longer needed. | Exclude demo/debug tools or extra daemons from production images. | Review dependencies and recovery needs before removal. |

**Prefer removing** anything that has no reason to exist in the system. If a capability is needed in certain environments, disable it by default and enable it explicitly in the right environment. If it must run in production, restrict its access, permissions, and operational scope.

For example, removing the "Admin" button from the UI does not stop direct HTTP requests to admin routes. To truly disable it, the server must not register that route or must deny consistently; meanwhile, permitted routes must still enforce authentication and authorization.

## 3. Inventory Features Before Deciding to Disable

You cannot systematically disable what has not been identified. During architecture reviews, list both business features and platform-bundled capabilities.

| Layer | Items to Inventory | Examples Often Disabled or Restricted |
|---|---|---|
| **UI and APIs** | Routes, HTTP methods, test endpoints, API docs, upload, export, webhooks. | Demo APIs; debug routes; unreleased export features; unused HTTP methods. |
| **Application process** | Plugins, optional modules, background tasks, schedulers, profilers, dev mode. | Debuggers, profilers, interactive consoles, unused maintenance jobs. |
| **Containers and hosts** | Preinstalled packages, daemons, extra shells or admin tools, listeners, accounts. | Sample daemons, extra ports, default accounts, unneeded remote access services. |
| **Network** | Public ingress, listening ports, egress, inter-workload connections. | Never expose DB to Internet; block outbound paths not serving business needs. |
| **Database** | Accounts, extensions, admin functions, special privileges, direct connections. | Delete demo accounts; withhold extension-creation rights from app accounts. |
| **Cloud services** | Public access, management APIs, service accounts, sharing features, integrations. | Keep buckets non-public; disable external org sharing if unneeded. |
| **Supply chain** | Libraries, base images, build tools, plugins, testing tools. | Exclude dev-only dependencies and tools from production artifacts. |

For each item, record at a minimum:

1. **Purpose and owner:** who needs this capability, and for which task?
2. **Applicable environments:** local, test, staging, or production?
3. **Reachability:** Internet, internal network, browser, queue, or system account?
4. **Permissions and data:** what can it read, modify, or send?
5. **Recommended default:** remove, disable, conditionally enable, or required?
6. **Verification condition:** what observation proves the chosen state?

The inventory must include **secondary paths** such as scheduled tasks, health endpoints, webhooks, admin sessions, file stores, data export features, and feature-flagged capabilities.

## 4. Designing Default State with Explicit Allow Policies

Consider an orders service with the following capabilities:

- `GET /orders/{id}`: required in production, requires authentication and authorization.
- `POST /orders`: required in production, requires authentication and authorization.
- `/dev/diagnostics`: for diagnostics only in protected development environments.
- `/admin/export-all`: administrative feature not yet approved for production.
- Profiler UI and debug port: needed only during controlled development sessions.

Expected state:

```mermaid
flowchart TD
    D["Service startup"] --> C["Read config from trusted source"]
    C --> B["Mandatory business capabilities"]
    C --> F{"Optional feature explicitly permitted?"}
    B --> P["Initialize with minimal permissions and config"]
    F -->|"No / missing / invalid"| X["Do not register feature"]
    F -->|"Yes"| E{"Approved environment and controls present?"}
    E -->|"No"| X
    E -->|"Yes"| R["Enable only within approved scope"]
    P --> V["Verify runtime state"]
    R --> V
    X --> V
```

Secure defaults must be reflected in **application code, deployment configuration, and infrastructure permissions**, not just documentation. An "undeclared" state must have a clear meaning; for sensitive features, the default should be **off**.

### Separating Enablement from Access Authorization

Two independent questions:

1. **Is the feature initialized in this environment?** This is the *enablement* decision.
2. **Is the caller permitted to perform the specific action?** This is the *authorization* decision.

Even when an export feature is enabled, not every user may export. Feature flags do not replace authentication, authorization, or data-scope controls.

## 5. Implementation Example: Intentionally Enabled Diagnostic Endpoint

A FastAPI example using configuration passed when constructing the application. The goal is for the diagnostic endpoint and API documentation UI to appear only in development when specific conditions are met.

```python
from typing import Mapping
from fastapi import FastAPI


def flag_enabled(config: Mapping[str, str], name: str) -> bool:
    # Missing or unfamiliar values are interpreted as disabled.
    return config.get(name, "").strip().lower() == "true"


def create_app(config: Mapping[str, str]) -> FastAPI:
    # Only the exact string "development" receives dev mode.
    is_dev = config.get("APP_ENV", "").strip().lower() == "development"

    app = FastAPI(
        debug=False,
        docs_url="/docs" if is_dev else None,
        redoc_url="/redoc" if is_dev else None,
        openapi_url="/openapi.json" if is_dev else None,
    )

    @app.get("/health/live")
    def live():
        return {"status": "ok"}

    if is_dev and flag_enabled(config, "ENABLE_DEV_DIAGNOSTICS"):
        @app.get("/dev/diagnostics")
        def diagnostics():
            # Return only harmless status; never return secrets or user data.
            return {"diagnostics": "enabled"}

    return app
```

Key points to note:

- **Without the flag** `ENABLE_DEV_DIAGNOSTICS`, the route is not registered; typing the URL cannot invoke it.
- **With the flag** set but `APP_ENV=production` or an invalid `APP_ENV`, the route still does not appear.
- Only the value `true` is accepted as enabled. Values like `yes`, `1`, or typos cannot accidentally turn it on.
- `debug=False` is a separate setting: disabling an optional endpoint **does not automatically disable** framework debug mode.
- This example only illustrates enable/disable management. If a diagnostic endpoint in development is network-accessible, it still requires network restrictions, appropriate authentication/authorization, and must never emit sensitive data.

Disabling OpenAPI docs in production in this example is an **operational choice for a specific system**, not a mandatory rule for all APIs. API documentation may be intentionally published when serving a product; in that case, review published data and access controls.

### Behavior Matrix to Test

| `APP_ENV` | `ENABLE_DEV_DIAGNOSTICS` | Expected for `/dev/diagnostics` |
|---|---|---|
| Undeclared | Undeclared | Does not exist (404) |
| `production` | `true` | Does not exist (404) |
| `prod` (non-standard value) | `true` | Does not exist (404) |
| `development` | Undeclared | Does not exist (404) |
| `development` | `TRUE` | Registered, but used only in a protected environment |
| `development` | `invalid` | Does not exist (404) |

In a real product, include these cases in automated tests at build time or pre-deployment. Also verify that production *artifacts* do not contain unnecessary development tools.

## 6. Disabling Features at Infrastructure and System Layers

Not registering an endpoint in the app is only one layer. A secure architecture also requires minimizing ports, permissions, and operational capabilities outside the application.

### 6.1. Ports and Listeners

A service using only HTTP on an internal port behind a reverse proxy does not need an admin console, debug port, or database port exposed to the Internet.

A sound strategy includes:

1. Declare an allowlist of **permitted listening ports** per environment and service.
2. Put into load balancers or ingress only endpoints that genuinely need to be exposed.
3. Block unjustified connections with firewalls, security groups, or network policies.
4. Inspect actually listening ports and test connections from network locations of different trust levels.

**Not exposing a port publicly** does not mean the process stopped listening on localhost or the internal network. If the process is unneeded, stop the service entirely; if needed, explicitly define which network scopes may reach it.

### 6.2. Default Deny Traffic Example for Kubernetes Workloads

The NetworkPolicy template below selects all Pods in the policy's namespace and defaults to blocking both ingress and egress:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: production
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This is a **starting point**, not a complete deployment config. Separate allow policies must be declared for required business flows, such as ingress to API, API to DB, DNS, or monitoring. A NetworkPolicy is enforced only if the cluster's CNI supports it; verify behavior after deployment.

A NetworkPolicy does not disable handler code and does not replace in-app authorization. It reduces exploitable network paths if a component is compromised.

### 6.3. Containers, Operating Systems, and Libraries

- Choose minimal base images meeting runtime needs; exclude build tools, debuggers, and dev-only packages from production images if unneeded.
- Disable daemons and services not serving the host/container's role. For systems needing admin SSH, restrict access paths, identities, and logging; never open to the Internet by default.
- Remove demo accounts, sample passwords, and unused default plugins; do not let experimental admin tools start merely because they ship in the package.
- Do not enable database extensions, OS command execution mechanisms, file export capabilities, or special privileges when the application does not need them.
- Remove unused dependencies to reduce maintenance load and bug exposure. Removing libraries must be paired with functional and dependency tests.

**Note:** patching, time synchronization, authentication, backups, auditing, and system observability may be essential security capabilities. Disabling them by mistake can increase risk; distinguish "unused features" from "background security controls."

### 6.4. Cloud Resources and Permissions

For object storage holding internal reports, disable public access by default, grant read/write permissions only to designated workloads, and do not enable public sharing unless required. For service accounts, grant only required APIs and actions; if a job does not need to create resources or manage keys, withhold those permissions.

You cannot protect a bucket simply by "not giving users the URL" if the resource itself allows public access. Verify effective permission policies from the outside.

## 7. Temporary Enablement Must Have Boundaries and Expiration

A common operational mistake is enabling a sensitive feature "just during incident troubleshooting" and forgetting to turn it off. Enablement must be treated as a **controlled architectural and operational decision**.

For example, if a team needs a diagnostic endpoint in staging to investigate a bug, the plan should specify:

| Item | Example Decision |
|---|---|
| **Purpose** | Investigate an identified order-sync bug. |
| **Scope** | Staging only, Order API service only, not production. |
| **Who may enable** | Authorized operator following the configuration change process. |
| **Access conditions** | Only from admin network or authorized identity; return no sensitive data. |
| **Expiration and revocation** | Defined shutoff time or incident-end condition; auto-expire if appropriate. |
| **Evidence** | Change history, requester, enable/disable timestamps, endpoint verification result. |

Store sensitive configuration in an audited, access-controlled configuration management system. Avoid manual edits on a single host leaving other instances inconsistent. Across multiple replicas, confirm all running instances share the same policy.

**Feature flags are release-control tools, not automatic security boundaries.** When a flag controls sensitive capabilities, protect flag modification permissions, test behavior when config cannot be fetched, and maintain authorization on the endpoint.

## 8. End-to-End Scenario: Report Export Service

A team operates a multi-tenant sales service. The development build includes:

- Public orders API via gateway.
- `/admin/export-all` endpoint exporting all orders to help generate test data.
- `/debug/config` endpoint returning config for developer troubleshooting.
- PostgreSQL and a DB admin tool listening on a shared network.
- Report worker permitted to write to all buckets, even though it uses only one report storage area.

Preparing for production, the team decides:

```mermaid
flowchart LR
    U["Internet Users"] --> G["Gateway: only required routes"]
    G --> A["Order API: authorized business logic"]
    A --> D[("DB: private connection")]
    A --> Q[("Approved job queue")]
    Q --> W["Worker: scoped permissions"]
    W --> S[("Private report store")]
    X["Experimental debug / export-all"] -. "Not registered in production" .-> A
    N["Public DB port / admin console"] -. "Not exposed" .-> D
```

Decisions to capture in the design:

1. **Remove or do not register** `/debug/config` and experimental `/admin/export-all` in production. If legitimate data export is needed, design a separate API with tenant-scoped authorization and resource limits.
2. **Exclude debug tools from production artifacts** if unneeded. Retain safe observability like redacted logs, metrics, or access-controlled tracing.
3. **Restrict listeners and network paths:** DB accepts connections only from authorized workloads; admin console, if still needed, resides only on an appropriate operational channel.
4. **Reduce worker permissions:** read only authorized data scopes and write only to the designated report bucket; no cloud-admin privileges.
5. **Default-off configuration:** all flags for experimental tools evaluate to false when undeclared or invalid.
6. **Bypass testing:** try calling URLs directly, via gateway, from Pods in the same cluster, and connecting to unused ports.

### Why Blocking Only at the Gateway Is Not Enough

The gateway may block Internet access to `/debug/config`, yet a compromised internal service could call the Order API's IP directly if the route still exists. Removing the route at registration eliminates that internal call path as well. Gateway blocking, route omission, and network controls reinforce one another.

### Pre-Release Acceptance Criteria

| Test | Expectation |
|---|---|
| Call `/debug/config` from Internet via gateway | Inaccessible; no config leaked. |
| Call that route directly from the app network | Does not exist in production runtime. |
| Access DB admin tool from unauthorized network | Connection refused or unroutable. |
| Use worker identity to write to a different bucket | Action denied. |
| Omit all environment variables enabling debug | Debug feature remains disabled. |
| Config has wrong type or typo | Optional feature does not turn on automatically. |
| Execute valid business tasks | Succeeds; essential observability and audit remain active. |

The last item is crucial: a security change is acceptable only when required functionality continues working along permitted paths.

## 9. Process for Embedding the Principle into the Delivery Lifecycle

### Step 1 — Define the Allowed Capability Set

From business specs and architecture diagrams, inventory endpoints, ports, services, permissions, plugins, and tasks. Record the owner and where each is required to run. Treat any capability lacking an owner or clear rationale as a candidate for disabling and verification, rather than keeping it by default.

### Step 2 — Choose Enforcement Points for Disabling

Some controls take effect at **build time** (not packaging debug tools), some at **startup** (not registering endpoints), and others at **deploy/runtime** (not opening listeners, denying connections, scoping IAM). Document where each is enforced to avoid "flag is off, yet the port is still open."

### Step 3 — Define Safe Behavior on Missing or Invalid Config

For sensitive features:

- Missing config key → off.
- Value outside accepted list → off, or fail startup and alert depending on criticality.
- Unable to reach flag distribution system → use a defined safe fallback, never flip to on.
- Unable to retrieve access permissions → deny sensitive operations.
- Undetermined environment → choose the most restrictive configuration; enable dev features only when environment is declared cleanly.

For capabilities **required for safe operation** such as authentication or critical auditing, "unconfigured" may need to fail startup rather than disabling the control. Distinguish optional feature flags from mandatory security conditions.

### Step 4 — Verify Across Multiple Layers

Combine code checks, infrastructure config, and runtime state. For example:

| Verification Layer | Evidence to Seek |
|---|---|
| **Code and build** | Optional routes unregistered; unapproved plugins or tools excluded from packages. |
| **IaC / deploy config** | Only required ingress, services, policies, and IAM roles created; buckets non-public. |
| **Runtime** | Running routes/ports/processes match the allowlist. |
| **External tests** | Requests to disabled features fail as expected; no sensitive data returned. |
| **Internal tests** | Cannot bypass gateway via direct connection or unprivileged service accounts. |
| **Regression tests** | Business features, monitoring, and essential recovery mechanisms still run. |

Do not rely solely on port-scan results: an endpoint can share port 443 with valid APIs. Conversely, route reviews will not catch an admin port opened by another process. Inspect **entry points, execution capabilities, and permissions** together.

### Step 5 — Monitor Configuration Drift

Post-release, a config change, image upgrade, new plugin, or operator's temporary toggle can reopen a disabled feature. Detect drift with IaC policies, periodic config checks, or resource-change monitoring. When an anomalous feature appears, it must be clear who evaluates it and restores the approved state.

## 10. Common Trade-offs When Disabling Features

| Situation | Trade-off | How to Handle |
|---|---|---|
| Disabling API docs in production | Harder for customers/partners to look up APIs. | If docs are a needed product feature, publish intentionally, strip sensitive info, and protect restricted parts. |
| Disabling debug/profiler | Harder to troubleshoot bugs. | Maintain safe logs/metrics/traces; use bounded diagnostic procedures in suitable environments. |
| Default-deny egress | Can break DNS, external API calls, updates, or required telemetry. | Inventory dependencies, add minimal allowlists, and test at runtime. |
| Removing tools from containers | Harder to debug directly in production. | Prepare controlled incident-response methods and temporary policy-governed tooling. |
| Disabling legacy admin endpoints | Familiar operational tasks interrupted. | Migrate to an authenticated, authorized, audited administrative channel. |
| Blocking features on missing flags | Config rollout bugs can prevent timely activation. | Validate configs before deploy and monitor planned rollout percentages. |

Never use "hard to operate" as an excuse to leave every door open. Instead, design a **valid operational path** with minimal privileges and clear access time bounds.

## 11. Common Design Mistakes and How to Spot Them

**Mistake 1 — Only hiding the feature in the UI.** A button disappears, yet the API remains registered. Check by calling the API directly from an independent client and inspecting the server's route table.

**Mistake 2 — Defaulting config to enabled.** For instance, interpreting "any value other than false is true." Test missing variables, mixed case, wrong types, and unexpected values.

**Mistake 3 — Letting one flag turn on debug in production.** A single config slip can expose diagnostic capabilities. Require an allowed environment condition, strip tools from the image if unneeded, and control separate access paths.

**Mistake 4 — Disabling at the gateway while forgetting internal paths.** Test from inside the network or cluster while inspecting the application's direct configuration.

**Mistake 5 — Keeping unused accounts and permissions "just in case."** High-privilege identities can be abused even without a public endpoint. Review effective permissions and remove ownerless identities or roles.

**Mistake 6 — Accidentally disabling essential security controls.** Turning off auditing or update mechanisms to save cost can amplify damage. Clearly separate optional business features from controls needed for system safety.

## 12. Practice Exercise and Review Checklist

### Exercise

A platform deploys across three environments: local, staging, and production. The current image contains:

1. Purchasing and order-lookup API.
2. Technical dashboard showing queue stats and health.
3. HTTP-callable runtime configuration change endpoint.
4. Remotely attachable debugger.
5. Hourly exchange-rate update job.
6. Sample customer data generator tool.
7. Cloud account with full management rights over all buckets.

Create a table with columns: *feature*, *needed environments*, *decision (keep/disable/remove/restrict)*, *enablement condition*, *verification method*. Compare with these design hints:

| Component | Design Suggestion |
|---|---|
| Purchasing API | Keep in production; authenticate, authorize, and scope data per business rules. |
| Technical dashboard | Keep if needed for monitoring; restrict by role/network, expose no secrets. |
| Runtime config API | Prefer removing if unneeded; if mandatory, use an authenticated, authorized, strictly audited admin flow. |
| Remote debugger | Do not package/listen in production; use controlled alternative investigation methods. |
| Exchange-rate job | Keep if business depends on it; allow only required data source and write operations. |
| Sample data generator | Exclude from production artifacts; run only in controlled test environments. |
| Full-access cloud account | Replace with workload identities having minimal permissions per function. |

### Pre-Release Checklist

- [ ] Inventory exists for features, endpoints, listeners, jobs, accounts, permissions, and integrations by environment.
- [ ] Unused features are removed or disabled at the **actual enforcement point**, not just hidden from UI.
- [ ] Sensitive flags default to off when missing, malformed, or unreachable.
- [ ] Debug mode, profilers, sample accounts, and test consoles do not activate automatically in production.
- [ ] Only approved ports, routes, network connections, and service permissions exist.
- [ ] Required features enforce authorization, authentication, and data-scope controls.
- [ ] Test evidence from both external and internal networks covers sensitive access paths.
- [ ] Safe temporary enablement exists with change logging, time limits, and return to default state.
- [ ] **Essential** features and security controls remain functional after hardening.
- [ ] Ownership and drift detection exist to catch unintended reactivation.

**Conclusion:** Disabling unnecessary features is a design decision making a system safe from its initial state. It must be applied consistently from application code to infrastructure configuration, with an explicit allowlist, controlled enablement, and behavioral verification. When fewer unneeded capabilities are exposed, attackers have fewer points to probe and exploit.
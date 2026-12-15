# Actuator endpoint exposure — Specifying administrative surface control requirements

## 1. Objective and scope

Spring Boot Actuator provides application observability and management capabilities such as health checks, metrics viewing, reading operational info, or modifying certain runtime states. These capabilities help operations yet also create additional attack surface if exposed to the wrong audience or via the wrong access path.

An endpoint that modifies no data can still reveal application structure, dependency service names, configuration, or in-memory data. A state-modifying endpoint can increase log volume, degrade resources, or affect availability. Thus, security requirements cannot stop at "enable Actuator for monitoring."

In the **Configuration security** chapter, this lesson guides translating information security goals and threat models into concrete requirements for the Actuator surface: which endpoints may exist, over which channels they are exposed, who may access them, which operations are permitted, and how to verify.

After this lesson, learners can:

- Distinguish an endpoint existing, being exposed on an admin channel, and being accessible to a principal.
- Inventory endpoints along with their data, impact, and sensitivity level.
- Specify network, authentication, authorization, logging, and recovery controls.
- Design minimal health probes sufficient for routing without exposing operational details.
- Link requirements to architecture, test criteria, and pre-release evidence.

Endpoint names and paths in this lesson are examples. Endpoint capabilities, HTTP methods, configuration properties, and security behavior must be confirmed against the actual version, dependencies, and deployment. The lesson does not assume a framework's defaults are always right for every system.

## 2. Exposure is a chain of conditions

### 2.1. Four questions to separate

When evaluating an endpoint, answer four questions:

1. **Does it exist?** Do dependencies, configuration, or custom code create that capability?
2. **Over which channel is it exposed?** Do HTTP, JMX, or another admin mechanism make it available?
3. **Is the access path reachable?** Do ingress, reverse proxy, Service, management port, bind address, and network policy permit connections?
4. **Who may use it?** Do authentication and authorization control the right principal, operation, and environment?

Misunderstanding just one layer can leave an endpoint unintentionally accessible. Conversely, receiving HTTP 401 at a path does not prove the endpoint actually exists, as the authentication layer may block before routing.

| Measure | What it achieves | What else needs verification |
| --- | --- | --- |
| Do not create or disable unneeded capabilities | Reduces exploitable functionality | No alternate path or other channel provides equivalent capability |
| HTTP endpoint allowlist | Limits endpoints exposed over HTTP | JMX, custom endpoints, aliases, and other ports |
| Separate management port or network | Narrows connectable paths | Whether port is accidentally published or reachable from unauthorized workloads |
| Authentication | Identifies principal | Whether that principal holds the right permissions for the endpoint and action |
| Authorization | Restricts permitted actions | Whether policy applies across all paths and deployed versions |

Changing the base path to an obscure string does not replace the layers above. Likewise, a port named "internal" does not by itself become a security boundary.

### 2.2. Read-only endpoints still carry security impact

| Illustrative capability group | Potential data or impact | Requirement direction |
| --- | --- | --- |
| Health | Overall status, components, and dependency errors | Return only detail level appropriate to caller |
| Info | App metadata, build, or source info depending on config | Disclose only approved fields |
| Metrics and collector formats | Component names, traffic patterns, labels, and resource state | Restrict collector identities and control label data |
| Environment and configuration properties | Property names, structure, and possibly sensitive values | Do not expose unless needed; value masking is only an extra layer |
| Mappings, beans, or structural info | Routes, component types, and internal relationships | Restrict per diagnostic need |
| Thread dump or heap dump | Runtime context, stacks, in-memory data | Classify as highly sensitive and control resource consumption |
| Loggers or state-changing admin actions | Altering runtime behavior | Per-operation permissions, audit, and emergency workflow |
| Shutdown or lifecycle control capabilities | Stopping or disrupting the service | Do not provide without an approved need |

Specific capabilities depend on the deployment. Never infer that every endpoint in the table is available or enabled.

Masking configuration values does not make the entire endpoint safe to make public. Property names, structure, and component info can remain sensitive; masking mechanisms also do not guarantee removing all secret data.

## 3. Running example and threat model

Suppose a payment service has a customer-facing API, a metrics collector, and an operations team. The system needs health checks to route traffic but has no need to provide memory dumps over HTTP.

Target architecture:

```mermaid
flowchart LR
    U["Internet or clients"] --> I["Public API ingress"]
    I --> A["Application port"]
    Q["Approved probe source"] --> H["Minimal health"]
    M["Authenticated collector"] --> N["Management network"]
    O["Operator via controlled path"] --> N
    N --> G["Management port: auth and authz"]
    G --> P["Allowlisted endpoints"]
    G --> L["Audit and security metrics"]
    A --> B["Payment business logic"]
    H --> S["Disclosable status"]
```

The diagram shows intent. During implementation, define which port health sits on, who can connect, and whether equivalent routes exist elsewhere.

Key threats:

| Risk ID | Scenario | Impact |
| --- | --- | --- |
| R-ACT-01 | Internet accesses config or dump endpoints | Exposure of secrets, customer data, or internal structure |
| R-ACT-02 | Another workload connects directly to management port, bypassing ingress | Bypassing controls placed only at the gateway |
| R-ACT-03 | Monitoring credentials used for management write operations | Escalation from observation to state modification |
| R-ACT-04 | Health returns errors or dependency names to unauthorized callers | Topology disclosure aiding reconnaissance |
| R-ACT-05 | Resource-heavy diagnostic operations called repeatedly | Availability degradation or exhausting storage |
| R-ACT-06 | Dependency or profile upgrade opens additional endpoints | Surface expansion outside approval workflow |
| R-ACT-07 | Data fetched from endpoints saved to logs, caches, or support tools | Secondary leakage despite authenticated initial access path |

The goal is limiting both access capability and blast radius after a credential or workload is compromised.

## 4. Establishing an endpoint contract before configuring

Each environment needs an approved endpoint catalog. The catalog must not just list names; it must describe real interfaces and users.

| Attribute | Questions to answer |
| --- | --- |
| Capability and access path | Which endpoint, which base path, which port, and are there aliases? |
| Channel | HTTP, JMX, or another management channel? |
| Method or operation | Read, write, generate artifacts, alter state, or lifecycle control? |
| Purpose | Probe, metrics, diagnostics, or incident response? |
| Data | Does it contain internal metadata, personal data, or secrets? |
| Principal | Which collector, probe, on-call operator, or service account? |
| Permissions | What are the permissions by endpoint, operation, and environment? |
| Resources | What rate, concurrency, size, and processing-time limits fit? |
| Trail | Which events are audited, where stored, and for how long? |
| Lifecycle | Who owns it and when must it be reviewed? |

An illustrative policy:

| Capability | Payment service policy |
| --- | --- |
| Minimal health | Only for approved probe sources; returns no component details |
| Operational metrics | Only authenticated collectors; read-only |
| Approved build info | Internal operations only if genuinely needed |
| Environment, config properties, mappings | Not exposed over HTTP in normal deployments |
| Heap dump and thread dump over HTTP | Not provided in the example's normal operational configuration |
| Logger changes | Only via scoped, audited emergency diagnostic workflow |
| Stopping service via Actuator | Not provided; use controlled orchestration mechanisms |

Do not copy this table as a universal policy for every system. Another system may need thread dumps, but must specify corresponding permissions, access paths, resource limits, and artifact handling.

### 4.1. Use allowlists and default deny

Requirements should rely on an approved set of capabilities rather than exposing everything and excluding a few known names.

> **ACT-EXP-01:** Production deployments may expose over HTTP only endpoints and operations in the approved catalog. New endpoints added by dependencies, configuration, or custom code must not automatically become accessible.

Verification criteria must compare the actual surface against the catalog, not just read an include property. Account for custom endpoints, subpaths, aliases, separate ports, and proxy-exposed routes.

Do not check only the root path or discovery page. Disabling the endpoint-listing page does not make the underlying endpoints disappear.

### 4.2. Controlling non-HTTP channels

> **ACT-CHN-01:** Every non-HTTP management channel must have explicitly defined enablement status, reachability, and auth/authz mechanisms. Channels without an approved operational purpose must not be exposed outside permitted scope.

If JMX is used, distinguish a local MBean existing from an accessible remote connector. HTTP configuration does not replace JMX evaluation, and disabling a web endpoint does not prove the corresponding capability was removed from every channel.

Do not auto-enable remote management merely for testing convenience. Evidence must include effective configuration and real reachability of the exact deployment.

## 5. Network, authentication, and authorization requirements

### 5.1. Network boundaries require evidence

Separating the management port can support network controls without preventing access by itself. Examine bind addresses, Services, ingresses, proxies, host ports, firewalls, and inter-workload policies.

> **ACT-NET-01:** The management port must not be reachable from the Internet or from workloads outside the approved source set. All direct or proxied paths must obey the same restriction.

Acceptance criteria should include:

- Testing from outside the system boundary.
- Testing from an unauthorized internal workload.
- Testing from an authorized collector or operations source.
- Testing direct paths to the management port when architecture permits executing that test.
- Testing proxy routes, including rewrites and aliases.
- Confirming policy still holds on scale-out or instance replacement.

If access is restricted to loopback only, state clearly which components sharing the network namespace or host can connect. Loopback does not isolate processes with matching access rights and may prevent remote collectors from working.

For paths crossing network boundaries needing protection, require TLS and appropriate peer verification. Specify where TLS terminates and which segments remain; do not assume the segment from proxy to application is already protected.

### 5.2. Monitoring identities must have narrow permissions

> **ACT-ID-01:** Collectors must use a dedicated identity with an appropriate credential lifecycle and access scope. This identity may read only approved observability capabilities and must not perform state-modifying admin operations.

Separate identities by environment and function where feasible. Do not use one shared admin account for collectors, dashboards, and operators.

If tokens are used, specify verification, lifetime, scope, and revocation suited to the token type. If mTLS is used, specify trust stores, certificate identity mapping, and granted permissions. Holding a valid certificate does not automatically mean reading every endpoint.

Credentials must not be placed in URLs, source code, or logs. Rotation workflows must verify new credentials work and old credentials are rejected within the chosen target deadline.

### 5.3. Authorize by operation, not just by prefix

A policy of "logged in means access to all management paths" is usually broader than needed. An identity reading metrics should not automatically have permission to alter loggers or take dumps.

> **ACT-AUTHZ-01:** For each exposed endpoint, the system must check permission for the exact operation and environment before executing or returning data. Subpaths must obey matching policies.

Example logical policy, not configuration for a specific framework:

```text
probe identity or approved probe source:
    allow only minimal health read

metrics collector:
    allow only approved metric read

diagnostic operator:
    allow only approved diagnostic actions
    require incident context for high-impact actions

all other endpoint/action combinations:
    deny
```

If the application uses multiple security filter chains or a separate management context, inspect which chain actually processes each request. A broad chain matched earlier can prevent the policy meant for management endpoints from being applied.

Likewise, an application security customization can alter behavior that operations assumes the framework provides by default. Evidence must come from testing the running build with its effective configuration.

### 5.4. State-modifying management operations

If state-changing operations are provided, also specify:

- Accepted methods and content types.
- Dedicated authentication and permissions for the operation.
- Input value validation, change scope, and resource limits.
- Audit of actor, change, and outcome.
- Approval conditions or emergency privilege usage.
- How to restore state after diagnostics.

If browsers can submit actions with automatically attached credentials, evaluate CSRF and protect accordingly. Never disable CSRF broadly just to make one admin action work. Conversely, do not assume every machine-to-machine model shares the same credential behavior as browser sessions.

CORS also does not replace authentication or network controls. Non-browser clients are not constrained by browser CORS policies.

## 6. Minimal health probes without over-disclosure

### 6.1. Separating minimal status from diagnostic details

Probes usually only need to know whether to keep running or route traffic to the instance. They do not need passwords, stack traces, or database names.

> **ACT-HEALTH-01:** Health responses for callers lacking diagnostic privileges must contain only status and approved minimal fields. Component lists, internal error messages, connection URLs, or stack traces must not be returned.

Example minimal response per the system's contract:

```json
{
  "status": "UP"
}
```

This is an example of permitted data, not a requirement that every framework return the exact same body.

If detailed health is needed for operations, it must have separate verifiable permissions or access paths. Check health groups, subpaths, and aliases as well; hiding details at the root path does not prove every branch hides them.

### 6.2. Liveness and readiness serve different purposes

- **Liveness** helps decide whether the process is still capable of running or needs restarting.
- **Readiness** helps decide whether the instance is ready to receive traffic.

Do not mechanically put every external dependency into liveness. When a shared service fails, mass-restarting instances can worsen the incident without recovering that dependency.

Readiness must reflect serving capability per the concrete architecture. Not every dependency failure removes all serving ability, and a readiness probe falsely returning "ready" can keep sending traffic to an unserviceable instance.

Example requirement for the illustrative system:

> **ACT-PROBE-01:** When losing a dependency that cannot be recovered by restarting the application, liveness must not transition to a restart-triggering state merely due to that dependency's failure. Readiness and business behavior must follow the designed degradation policy.

Verification criteria must simulate dependency failure and observe probe outputs, orchestrator behavior, and actual impact. Checking health JSON alone is insufficient.

### 6.3. Do not "permit the whole prefix" to open probes

If probes cannot use standard login mechanisms, allow only the exact minimal endpoint and the exact source scope. Do not open the entire management path just to let a health check pass.

The contract must define allowed methods, post-rewrite paths, status codes, and bodies. For exposed management endpoints requiring auth, 401 may be specified for missing/bad credentials and 403 for insufficient privileges. For unexposed capabilities, verify no usable route exists; do not infer solely from a status code.

## 7. Data, resources, and logging

### 7.1. Controlling data after reading

A dump or diagnostic response can persist in browser downloads, proxy caches, object storage, ticketing systems, or logs. Requirements must therefore cover the full data lifecycle.

> **ACT-DATA-01:** Diagnostic artifacts that may contain sensitive data must be classified, reader-restricted, protected at rest and in transit, and have retention limits plus deletion procedures. Artifacts must not be attached to unapproved support channels.

If collecting dumps is unnecessary, the better choice is not providing that capability on normal access paths. When an emergency need exists, use a controlled workflow with explicit data and privilege bounds.

For sensitive HTTP responses, specify matching cache policies and proxy configs, e.g., not storing diagnostic responses in shared caches. Checking headers alone is insufficient if an intermediary has override rules.

Metrics are data too. Never use emails, tokens, URLs containing sensitive info, or unbounded user IDs as metric labels. High-cardinality labels can also strain the collection system.

### 7.2. Resource limits matched to capacity

Rate and concurrency limits must fit each endpoint:

- Probes must operate reliably under load without becoming a resource-exhaustion path.
- Metrics need cost and size bounds appropriate for scrape intervals.
- Artifact-generating operations must account for CPU, memory, disk space, and resource-hold time.
- Proxy timeouts do not guarantee resource-heavy server-side work has stopped.

For instance, project requirements might specify at most one resource-intensive diagnostic task running per instance at a time, or ban that capability over HTTP altogether. Limits must have load-test or capacity evidence.

Do not set a shared quota so low that unauthorized callers can cause legitimate probes to be rejected. Consider separating sources, identities, and resources dedicated to each purpose.

### 7.3. Audit sufficient for investigation without copying sensitive data

Audits for sensitive operations should include:

- Principal identity or source info matching the auth model.
- Environment, service, instance, and endpoint or action type.
- Authentication, authorization, and execution outcomes.
- Timestamp, correlation ID, and incident ID if any.
- Reference to a controlled artifact rather than artifact contents.

Never log Authorization headers, session cookies, credentials, full heap dumps, or complete config responses. Inspect logs across gateways, applications, HTTP clients, tracing, and audit systems.

Source info is trustworthy only when extracted from the right layer. If using address-forwarding headers, specify which proxies are trusted; do not treat arbitrary client-sent values as real addresses.

Example alerting requirement:

> **ACT-OBS-01:** When a sensitive management operation occurs outside approved windows or repeated access denials exceed threshold, the system must alert on-call responders within the specified deadline with filtered metadata.

Thresholds and deadlines must be populated numerically in the project specification. Tests must confirm alerts reach recipients, not just that logs exist.

## 8. Matrix tracing requirements, architecture, and evidence

| Requirement ID | Primary risk | Mandatory behavior | Enforcement point | Representative evidence |
| --- | --- | --- | --- | --- |
| ACT-EXP-01 | R-ACT-01, R-ACT-06 | Expose only approved endpoints and operations | Effective config and custom endpoints | Compare catalog against running build's surface |
| ACT-CHN-01 | R-ACT-02 | Control HTTP and other admin channels | Channel and connector config | Inspect configs, ports, and reachability |
| ACT-NET-01 | R-ACT-02 | Restrict management sources and entry paths | Network, proxy, bind, and Service | Probes from allowed and disallowed sources |
| ACT-ID-01 | R-ACT-03 | Dedicated monitoring identity with lifecycle | Credential issuance and auth | Check scopes, rotation, and revocation |
| ACT-AUTHZ-01 | R-ACT-03 | Permissions by endpoint, action, and environment | Security chain or authz layer | Metric-reading identity cannot run write actions |
| ACT-HEALTH-01 | R-ACT-04 | Minimal health contains no sensitive details | Health responder and proxy | Inspect body on root path, groups, and aliases |
| ACT-PROBE-01 | R-ACT-05 | Probes do not amplify dependency failures | Health logic and orchestration | Simulate failure, observe readiness, liveness, and restarts |
| ACT-DATA-01 | R-ACT-07 | Control diagnostic data lifecycle | Artifact store, cache, and support workflow | Verify read rights, retention, and deletion |
| ACT-OBS-01 | R-ACT-01, R-ACT-03 | Usable audit and alerting | Observability pipeline | Test events trigger alerts to right recipients |

Each requirement needs an owner, priority, applicability conditions, and evidence location. Unmet limitations must be recorded as residual risks with an accountable person and review deadline.

Never mark a requirement met merely because "Spring Security is used" or "management port is separated." Prove the required behavior on the actual deployment.

## 9. Verification before release and on change

### 9.1. Verification suite from principal perspectives

A meaningful verification suite must test multiple identities and network positions:

| Scenario | Result to verify |
| --- | --- |
| External client calls management endpoint | Cannot access out-of-policy data or operations |
| Unauthorized internal workload calls management port directly | Cannot cross the defined boundary |
| Unauthenticated call to protected endpoint | Rejected per contract; returns no sensitive data |
| Valid identity lacking endpoint permission | Rejected; no side effects |
| Collector calls approved metrics | Reads needed data within resource limits |
| Collector tries state-modifying operation | Rejected via both proxy and relevant direct paths |
| Probe reads minimal health | Receives right status and only permitted fields |
| Unauthorized user tries detailed health or subpath | Receives no extra components, internal errors, or topology |
| New dependency or custom endpoint added | Does not automatically appear outside allowlist |
| Credential revoked | Cannot keep being used past specified deadline |

For operations capable of stopping services or generating sensitive artifacts, use isolated test environments and permitted test data. Never use real secrets or customer data to prove exposure is possible.

### 9.2. Checking routing and effective configuration

These variants easily make policy diverge from intent:

- Profiles or environment variables overriding artifact configuration.
- Base path changed or proxy rewriting to another path.
- Management port appearing in an unintended Service or publish rule.
- Health exposed additionally via alias on the application port.
- Different security filter chains between main context and management context.
- Trailing slashes, subpaths, or encoded path forms handled differently across layers.
- Custom endpoints or controllers providing management data outside expected Actuator groups.

Check path-handling consistency between proxies and applications to prevent the blocking layer checking one path while the backend receives another. Do not rely on unconstrained prefix string matching.

A 200 response can be an error page or HTML fallback, not an active endpoint. A 401 response can also come from a generic protection layer. When concluding, verify actual content, side effects, and handling point, not status codes alone.

### 9.3. Selecting evidence per requirement

- Automated tests fit authorization, health formats, and permitted data fields.
- Integration tests fit security chains, real endpoints, and effective configuration.
- Deployment checks fit network paths, TLS, Services, and proxies.
- Drills fit credential revocation, emergency access, and incident response.
- Config and dependency reviews fit risks of exposing new capabilities on upgrade.

Mock endpoints do not prove production builds expose no other capabilities. Port scans also do not prove monitoring identities hold the right permissions. Each evidence type answers only part of a requirement.

Re-evaluate when upgrading frameworks, swapping dependencies, adding endpoints, changing profiles, changing proxies, editing security chains, or changing network models. These changes can expand the surface even when business code is unchanged.

## 10. Incident response and emergency diagnostic access

If a sensitive endpoint is discovered reachable outside policy, a runbook must clearly specify:

1. Block the affected access path while preserving needed observability.
2. Identify exposed endpoints, methods, environments, and exposure window.
3. Revoke suspected credentials or sessions; assess which secrets may have been exposed.
4. Inspect audits and logs across layers while preserving evidence.
5. Assess data that could have been read, downloaded, or modified.
6. Restore verified configuration and re-test relevant access paths.
7. Monitor post-recovery and close requirement or test gaps.

Closing an endpoint does not recall already-downloaded data. If memory dumps or configurations potentially containing credentials were read, evaluate and rotate relevant credentials per incident scope.

For emergency access, state opened endpoints, authorized users, duration, network sources, action limits, and closure method. Temporary configurations must leave trails and be verified ended.

For example, a project target might be revoking emergency diagnostic privileges within 15 minutes of ending a support session. Drill actual timing, accounting for permission caches, still-valid tokens, proxies, and open sessions. Never remove someone from a group and assume privileges vanished at every layer.

## 11. Practice exercise

An order-processing service needs health for load balancers, metrics for collectors, and the ability to change log levels when investigating bugs. The development team proposes exposing all endpoints on an internal port for operational convenience.

Build an alternative specification containing:

1. Catalog of approved endpoints, operations, data, and purposes.
2. Diagram of access paths from outside, internal workloads, collectors, and operators.
3. At least five threats, covering data exposure, gateway bypass, privilege misuse, and resource exhaustion.
4. Eight requirements with IDs, owners, enforcement points, and acceptance criteria.
5. Policies for minimal health and detailed health, plus behavior on dependency failure.
6. Procedure for time-bounded log level changes, audit, and returning to operational config.
7. Evidence suite allowing conclusion that the deployment opens no unlisted endpoints.

Self-check the specification with three questions: what can a co-networked unauthorized workload do; how far can a stolen collector credential cause damage; and after an upgrade, what evidence confirms the management surface stays within approved scope. Answers must tie to verifiable behavior and concrete enforcing components to become security requirements usable in design, development, and operations.

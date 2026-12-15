# Debug setting: controlling debug configuration and attack surface

## 1. Learning objectives

After this lesson, you can:

- Explain the role of debug settings in application development, testing, and operations.
- Identify debug configurations that expose information or open additional entry points.
- Distinguish debug mode, diagnostic endpoints, verbose logging, source maps, and remote debugging.
- Design environment-specific configurations following secure-by-default principles.
- Control permissions to enable, disable, and modify debug settings.
- Reduce the risk of exposing secrets, personal data, stack traces, and internal details.
- Integrate debug setting checks into builds, deployments, and runtime monitoring.
- Verify effective configurations and respond when debug mode is found enabled unexpectedly.

## 2. What are debug settings?

### 2.1. Concept

Debug settings are configuration options controlling the observability, diagnostics, and debugging capabilities of an application or infrastructure. They help developers and operators understand what an application is doing, why a request failed, or how internal state changes.

Common debug settings:

- Enabling debug mode in frameworks or runtimes.
- Returning stack traces and exception details.
- Enabling verbose logging or request/response logging.
- Publishing source maps and debug symbols.
- Exposing diagnostic endpoints or health details.
- Allowing remote debuggers or profiling agents.
- Enabling SQL query logging.
- Displaying environment variables or runtime configuration.
- Enabling feature flags or test routes for diagnostics.
- Exposing actuators, admin consoles, or management interfaces.

These capabilities can reveal application structure, file paths, libraries, versions, queries, tokens, or user data. Some also open extra ports, endpoints, or access paths.

### 2.2. Debugging is not a single switch

An application may disable the `DEBUG` variable while still:

- Returning detailed stack traces on exceptions.
- Writing request bodies into logs.
- Publishing source maps containing source code.
- Exposing management endpoints on public interfaces.
- Allowing remote profiling agents.
- Logging SQL parameters containing sensitive data.
- Enabling test routes controlled by other settings.

Therefore, every setting and observation path must be inventoried, effective config sources identified, and runtime state verified.

### 2.3. Debug settings across the application lifecycle

| Environment | Debugging purpose | Required controls |
|---|---|---|
| Local development | Direct debugging | Dummy data, localhost-only binding, dev secrets |
| Shared development | Team collaboration | Authentication, auditing, log redaction |
| Test / QA | Diagnosing test failures | Controlled datasets, restricted permissions |
| Preview | Reviewing PR changes | No broad debug privileges, TTLs, and access policies |
| Staging | Pre-production verification | Production-like config, controlled diagnostics |
| Production | Incident diagnosis | Public debug disabled, approved time-bound diagnostics |

Production still needs observability. The goal is maintaining safe telemetry and diagnostics while limiting sensitive data and access permissions.

## 3. Example scenario

### 3.1. Hypothetical application

NovaPay operates a payment API and an administrative portal. A recent deployment caused transaction confirmation errors. The development team requested enabling debug mode to gather more data.

The application comprises:

- Public API gateway.
- Payment API and transaction service.
- Admin portal.
- Identity provider.
- Database and message queue.
- Centralized logging.
- Kubernetes workloads.
- CI/CD pipelines and configuration store.
- Monitoring dashboards and diagnostic endpoints.

Current configuration observations:

- Debug flag is read from an environment variable.
- When debug is on, the API returns stack traces in responses.
- Request logging can record bodies.
- Management endpoints are published through ingress.
- Some source maps are uploaded to the static asset server.
- Operators can modify settings via the config store.

### 3.2. Discovered risks

1. A production workload's debug flag is currently enabled.
2. Stack traces display source paths and dependency names.
3. Request logs capture portions of authentication data.
4. Management endpoints are reachable from broad networks.
5. No clear audit exists showing who modified debug settings.
6. Temporarily enabled diagnostics have no automatic TTL.

### 3.3. Remediation goals

- Retain sufficient information to diagnose transaction errors.
- Prevent public users from receiving internal details.
- Keep secrets and sensitive data out of logs.
- Restrict permissions to enable diagnostics.
- Enforce expiration, ownership, and auditing on temporary changes.
- Verify effective state after rollbacks or expirations.

## 4. Step 1 — Inventory the debug surface

### 4.1. Configuration groups to inspect

| Group | Example | Risk |
|---|---|---|
| Runtime mode | DEBUG, development mode | Exposing internal information |
| Error handling | Verbose exceptions, stack traces | Revealing file paths, queries, and dependencies |
| Logging | Request/response bodies, SQL logs | Exposing tokens, personal data |
| Diagnostic endpoints | Actuator, detailed metrics, config endpoints | Exposing configuration and internal state |
| Remote debug | Debug ports, profiler listeners | Opening direct access paths |
| Source maps | JavaScript source maps | Revealing source code and application structure |
| Test features | Test routes, mock modes | Bypassing security flows or creating fake behavior |
| Admin settings | Runtime config consoles | Unauthorized setting modifications |
| Infrastructure | Cloud debug agents, node diagnostics | Expanding control-plane privileges |

### 4.2. Configuration sources

Inspect where settings are defined and where final values take effect:

- Source code and default values.
- Environment-specific config files.
- Environment variables.
- Secret or configuration stores.
- Helm values, manifests, and deployment templates.
- Container images and build arguments.
- Feature flag platforms.
- Runtime admin consoles.
- Framework or application server defaults.
- Sidecars, agents, and observability collectors.

Values in a repository are not always runtime values. Environment variables, config stores, or command-line arguments can override defaults. Verify effective configuration on workloads.

### 4.3. Sample inventory

| ID | Setting | Source | Scope | Owner |
|---|---|---|---|---|
| DBG-01 | Runtime debug mode | Environment variable | Payment API | Application team |
| DBG-02 | Verbose error response | Framework config | Public API | API team |
| DBG-03 | Request body logging | Logging config | Gateway | Platform team |
| DBG-04 | Management endpoint | Service config | Admin service | SRE |
| DBG-05 | Remote profiler | Runtime argument | Worker | Runtime team |
| DBG-06 | Source map publish | Build pipeline | Frontend | Web team |
| DBG-07 | SQL parameter logging | ORM config | Transaction service | Data team |

The inventory should include environment, current value, allowed values, source of truth, access policy, expiration if temporarily enabled, and inspection evidence.

## 5. Step 2 — Analyze attack paths

### 5.1. Stack traces returned to clients

1. A user sends a request triggering an exception.
2. The debug handler returns exception details in the response.
3. The response contains file paths, class names, framework versions, or queries.
4. An attacker uses the information to map application structure and identify related weaknesses.
5. If exceptions include request data or secrets, sensitive data leaks.

Appropriate controls:

- Generic error responses at public boundaries.
- Correlation IDs for internal lookup.
- Stack traces restricted to controlled logs.
- Redaction and access controls on diagnostic logs.
- Testing exception handling on production builds.

### 5.2. Verbose logging exposing secrets

1. Debug logging records entire requests or responses.
2. `Authorization` headers, cookies, or API keys enter logs.
3. Logs ship to centralized systems and remain under long retention.
4. Anyone authorized to read logs or downstream systems can access the secrets.
5. Credentials are abused outside their original scope.

Appropriate controls:

- Allowlist logged fields.
- Redact at the application or collector layer.
- Never log authorization headers, cookies, passwords, or secrets.
- Restrict log viewing permissions.
- Inspect logs before releasing new configurations.

### 5.3. Publicly exposed diagnostic endpoints

1. Administrative or diagnostic endpoints are enabled.
2. Ingress or service bindings expose the endpoints to wide networks.
3. Endpoints return configuration, environment details, or runtime information.
4. Attackers harvest information and may execute actions if endpoints support state changes.
5. Risk amplifies if authentication or authorization is weak.

Appropriate controls:

- Never expose diagnostic endpoints on public ingress.
- Bind to loopback or private interfaces where appropriate.
- Use access gateways or private management networks.
- Separate authentication and dedicated roles.
- Separate read-only diagnostics from mutating operations.

### 5.4. Exposed remote debuggers or profilers

1. Debug ports are opened for operators to attach debuggers.
2. Ports are published through services or firewalls.
3. Unauthorized users connect to the runtime process.
4. Depending on tools and permissions, they can inspect memory, threads, requests, or affect execution.
5. Secrets and in-flight data can be exposed.

Appropriate controls:

- Disable remote debugging in production by default.
- Never publish debug ports to the Internet.
- Require authenticated, approved, and audited admin access sessions.
- Keep sessions short-lived, restricted by source and operator.
- Close listeners and verify after diagnostic sessions.

### 5.5. Unintended source map publication

1. Build pipelines generate source maps.
2. Source maps get uploaded alongside static assets.
3. Public web servers serve those files.
4. External parties can view source code, comments, and internal structure.
5. If bundles contain sensitive data via build-time injection, impact increases.

Appropriate controls:

- Define source map policies per environment.
- Upload privately to error monitoring when needed.
- Never embed secrets into frontend builds.
- Inspect artifacts before publishing.
- Remove or restrict access to old source maps.

## 6. Step 3 — Design secure defaults

### 6.1. Foundational rules

- Debug settings default to disabled in production.
- Production builds never fall back to debug when config is missing.
- Invalid configs must fail closed per policy.
- Public error responses contain no internal details.
- Diagnostic endpoints are never public by default.
- Remote debugging is enabled only under time-bound exception workflows.
- Logs must enforce data minimization and redaction.
- Every sensitive setting change requires an owner and audit.
- CI/CD checks configuration before deployment.
- Runtime monitoring detects drift.

### 6.2. Environment-specific configuration

| Setting | Development | Test / Preview | Staging | Production |
|---|---|---|---|---|
| Runtime debug | May be enabled locally | Off or restricted | Off | Off |
| Verbose application logs | Controlled | Per tests | Temporary with approval | Off by default |
| Detailed errors to clients | Local only | No | No | No |
| Diagnostic endpoints | Local/private | Private | Private | Private management only |
| Remote debugger | Local only | Restricted | Time-bound exception | Off by default |
| Source maps | As needed | Restricted | Private | Private upload or public disabled |
| SQL parameter logs | Dummy data | Dummy data | Redacted | Off or redacted |

Do not copy entire development configurations to production. Maintain explicit production configurations and verify effective values.

### 6.3. Fail-safe on missing or invalid configuration

For example, if `DEBUG` is undeclared:

- Production must choose the safe value: disabled.
- Development may choose values appropriate for local policy.
- If the config store is unreachable, do not enable diagnostics automatically.
- If the feature flag service fails, retain the defined safe state.
- Alert when effective values differ from baselines.

Never treat empty strings, ambiguous values, or parse errors as permission to enable debugging.

## 7. Step 4 — Protect error handling

### 7.1. Public responses vs. internal diagnostics

Public responses should provide:

- Stable error codes.
- Brief, user-appropriate messages.
- Correlation IDs or request IDs.
- Support contact guidance if needed.

Internal diagnostics may contain:

- Exception classes.
- Stack traces.
- Components and build versions.
- Trace IDs.
- Filtered request metadata.
- Related dependencies and operations.
- Timestamps and environments.

Diagnostics must only be written to systems with proper authentication, authorization, encryption, and retention.

### 7.2. Example safe response

~~~json
{
  "error": {
    "code": "PAYMENT_PROCESSING_FAILED",
    "message": "Unable to process transaction at this time.",
    "correlationId": "req-8f21c4"
  }
}
~~~

Detailed information is looked up via the correlation ID inside log systems with appropriate access permissions.

### 7.3. Verify exception paths

Test:

- Validation errors.
- Database errors.
- Dependency timeouts.
- Authentication and authorization failures.
- Payload parsing errors.
- Unexpected errors.
- Background worker failures.

Each test must verify responses expose no stack traces, file paths, queries, tokens, or sensitive data.

## 8. Step 5 — Protect logging and telemetry

### 8.1. Design allowlists

Select fields to log by purpose:

- Timestamp.
- Request ID and trace ID.
- Service name and version.
- Route templates instead of full URLs containing data.
- Status code and duration.
- Error category.
- Actor ID processed per policy.
- Dependency name and outcome.

Avoid logging:

- Passwords and reset tokens.
- Authorization headers and session cookies.
- API keys and signing secrets.
- Full payment card data.
- Unnecessary request bodies.
- Personal data lacking clear purpose.
- SQL parameters containing sensitive data.

### 8.2. Layered redaction

Apply redaction as close to the source as possible. Collectors provide defense in depth, yet if an application emits secrets into logs, secrets may linger in buffers, queues, or intermediate systems.

Inspect:

- Application loggers.
- HTTP middleware.
- Reverse proxies.
- API gateways.
- ORMs and database drivers.
- Tracing instrumentation.
- Error reporting agents.
- CI logs and build output.

### 8.3. Log access permissions

- Grant permissions by team and purpose.
- Separate log viewing permissions from logging platform administration.
- Audit queries and exports of sensitive logs.
- Restrict retention and exports.
- Protect logging agent API tokens.
- Alert on changes to log sinks or access policies.

## 9. Step 6 — Protect diagnostic endpoints and remote debugging

### 9.1. Endpoint classification

| Endpoint | Data or action | Control |
|---|---|---|
| Liveness | Process alive | Minimal response |
| Readiness | Ready for traffic | No secrets or detailed topology |
| Metrics | Operational metrics | Private scrape or authenticated |
| Health detail | Dependency and component status | Authorized operators only |
| Config view | Effective configuration | Restricted, redacted, read-only |
| Thread / heap dump | Sensitive runtime data | Break-glass workflow, encrypted, retention |
| Admin action | Runtime modification | Dedicated role, approval, and auditing |

### 9.2. Remote debugging

Remote debuggers grant deep visibility into processes. Therefore:

- Never bind debug listeners on public interfaces.
- Never maintain long-lived port-forwards.
- Use authenticated and audited administrative channels.
- Scope access by workload, operator, and duration.
- Never allow attaching debuggers to sensitive workloads without approval.
- Record start and end timestamps.
- Close listeners and revoke sessions immediately upon completion.
- Verify no temporary listeners or rules remain.

### 9.3. Diagnostic artifacts

Heap dumps, thread dumps, core dumps, and profiler snapshots can contain secrets, tokens, transaction data, or request contents. Handle them as sensitive data:

- Store in private storage.
- Encrypt in transit and at rest.
- Restrict who can download them.
- Keep short, purpose-bound retention.
- Audit every access and export.
- Delete per procedure after investigation concludes.

## 10. Step 7 — Manage source maps and debug symbols

### 10.1. Frontend source maps

Source maps translate minified bundles back to original source for debugging. Decide:

- Are public source maps needed?
- Can they be uploaded privately to error monitoring instead?
- Do they contain internal source or comments?
- Could build-time variables accidentally embed secrets?
- Are old source maps retained after releases?

If public exposure is unnecessary, never publish source maps to public static assets. Private uploads still require access controls and appropriate retention.

### 10.2. Debug symbols for native applications

Debug symbols aid crash analysis yet can disclose symbol names, functions, and internal structures. Store symbols in separate artifact repositories accessible only to authorized operations teams.

### 10.3. Inspect build artifacts

Before publishing:

- Scan map files and debug symbols.
- Verify bundles contain no secrets.
- Verify source map policies per environment.
- Confirm artifacts came from expected commits.
- Record artifact digests and symbol storage locations.
- Confirm public asset servers do not serve out-of-policy files.

## 11. Step 8 — Manage debug setting changes

### 11.1. Procedure for temporarily enabling diagnostics

A request to enable diagnostics in production requires:

1. Reference incident or ticket.
2. Specific purpose and scope.
3. Target setting and affected workloads.
4. Owner and approver.
5. Level of data that may appear.
6. Start time and expiration.
7. Rollback plan.
8. Verification method after disabling.
9. Change logs and evidence.

Never enable verbose mode system-wide when observing a single service or request path suffices.

### 11.2. Restricting scope

- Enable only on instances or replicas under investigation.
- Limit to specific routes or components if supported by tools.
- Use sampling or short durations.
- Do not capture sensitive bodies or headers.
- Restrict who can access diagnostic data.
- Maintain a kill switch to disable rapidly.

### 11.3. TTL and automatic expiration

Temporary configurations must have enforced expirations. Expiring tickets or operators going off-shift must never leave settings enabled indefinitely.

### 11.4. Example change record

~~~yaml
debug_change:
  id: DBG-2026-014
  environment: production
  service: payment-api
  setting: diagnostic_sampling
  value: enabled
  scope:
    instance: payment-api-replica-3
    sampling_percent: 5
    sensitive_fields_redacted: true
  owner: payment-oncall
  approver: incident-commander
  reason: investigate-latency-incident
  expires_at: "2026-11-28T23:30:00+07:00"
  rollback:
    value: disabled
    verify_effective_config: true
~~~

Example illustrates a change record only. Never include secrets or customer data in change records.

## 12. Step 9 — Integrate checks into CI/CD

### 12.1. Pre-deployment checks

Pipelines can verify:

- Production debug flags are disabled.
- Error responses contain no stack traces.
- Diagnostic endpoints are not published over public ingress.
- Remote debug ports are closed.
- Logging configs prohibit secret fields.
- Source maps comply with policy.
- Container images and manifests exclude unnecessary debug tools.
- Configuration diffs are reviewed.

### 12.2. Configuration check policy

~~~yaml
debug_security_policy:
  production:
    runtime_debug: false
    verbose_error_response: false
    request_body_logging: false
    remote_debug_listener: false
    public_diagnostic_endpoint: false
    public_source_map: false
    secret_redaction: required
    temporary_diagnostic:
      approval_required: true
      expiry_required: true
      maximum_duration_minutes: 60
  preview:
    runtime_debug: false
    verbose_error_response: false
    diagnostic_endpoint: private_only
    production_secret_access: denied
~~~

This is a conceptual policy. Translate it into rules appropriate for your framework, pipeline, and deployment platform.

### 12.3. Checking runtime drift

CI only proves configuration inside artifacts or manifests at build time. Runtimes can be altered via config stores, consoles, or operator actions. Reconcile effective settings against baselines post-deployment and periodically.

## 13. Step 10 — Monitor and detect anomalies

Track events:

- Debug flags flipping from false to true.
- Diagnostic endpoints created or published.
- New debug ports or listeners appearing.
- Unusual increases in logging levels.
- Request body logging enabled.
- Source maps uploaded to public storage.
- Permissions to view logs or diagnostic artifacts altered.
- Config stores or feature flags edited outside change records.
- Diagnostic settings failing to auto-expire.
- Runtime configs differing from baselines.

Alerts should include service, environment, actor, source of change, timestamp, and change ID. Never include secret values or sensitive payloads in alerts.

## 14. Step 11 — Responding when debug settings are enabled unexpectedly

1. Identify workload, setting, timestamp, and source of change.
2. Assess what information may have been returned to clients or written to logs.
3. Disable debug mode or diagnostic exposure per procedure.
4. Block endpoints or listeners published outside policy.
5. Verify effective configuration after disabling.
6. Inspect logs, source maps, dumps, and artifacts for secrets or sensitive data.
7. If credentials may have leaked, revoke and rotate them per procedure.
8. Preserve audits and required evidence.
9. Identify root cause: bad default, override, manual change, or pipeline.
10. Add policies and regression tests to prevent recurrence.

If logs or diagnostic artifacts contain secrets, disabling debug does not erase existing copies. Assess retention, access permissions, exports, and credential revocation.

## 15. Case study: NovaPay addressing production debug mode

### 15.1. Current state

The Payment API returned stack traces for certain errors. Request logging recorded partial headers, and management endpoints were published over broad internal ingress. A debug flag was enabled on one replica to investigate latency without an expiration.

### 15.2. Analysis

- Stack traces leaked internal details in public responses.
- Header logging risked recording credentials.
- Management endpoints exposed excessive runtime data.
- Debug settings lacked owners, expirations, and complete audits.
- No post-deployment effective config checks existed.

### 15.3. Measures

- Switched public error responses to generic error codes and correlation IDs.
- Kept stack traces inside private logs with redaction.
- Stripped authorization headers and cookies from logs.
- Moved management endpoints to a private management network.
- Restricted diagnostic roles and audited access.
- Disabled the debug flag after collecting needed evidence.
- Added expirations and automatic rollbacks for temporary diagnostics.
- Added CI policies and runtime drift detection.

### 15.4. Acceptance criteria

| Check | Expected outcome |
|---|---|
| Request triggering exception | Response contains no stack trace |
| Request logs | Contain no tokens or cookies |
| Public ingress | Cannot reach management endpoints |
| Operator without role | Cannot view diagnostic details |
| Debug flag expires | Automatically reverts to safe state |
| Runtime config | Matches production baseline |
| Source maps | Not public outside policy |
| Setting change | Records actor, approver, and audit |

### 15.5. Residual risk

Diagnostic logs can still capture sensitive data if schemas or redaction change. Management networks and identity providers remain critical dependencies. Conduct periodic reviews, redaction tests, and access audits on diagnostic artifacts.

## 16. Assessment metrics

| Metric | Meaning |
|---|---|
| Production debug compliance | Percentage of workloads matching baseline debug settings |
| Public diagnostic exposure | Number of diagnostic endpoints exposed publicly outside policy |
| Sensitive log findings | Findings of secrets or sensitive data in logs |
| Temporary debug expiry compliance | Percentage of temporary settings auto-expiring on time |
| Runtime config drift | Workloads differing from baseline |
| Error response disclosure | Responses containing internal diagnostics |
| Source map exposure | Public source maps outside policy |
| Diagnostic access review | Percentage of diagnostic permissions reviewed |
| Debug port exposure | Unauthorized debug listeners or ports |

Metrics must be measured per workload and environment. A high aggregate score can mask critical gaps on payment or identity services.

## 17. Debug setting control checklist

- [ ] Inventoried runtime debug, error handling, logging, and diagnostic endpoints.
- [ ] Identified sources of truth and effective values for each setting.
- [ ] Production debug mode disabled by default.
- [ ] Public responses contain no stack traces or internal details.
- [ ] Request logging enforces allowlists and redaction.
- [ ] Passwords, tokens, cookies, and secrets are never logged.
- [ ] Diagnostic endpoints accessible only via protected channels.
- [ ] Remote debuggers and profiler listeners not public.
- [ ] Source maps and debug symbols stored per policy.
- [ ] Debug setting changes have owners, approvers, and audits.
- [ ] Temporary diagnostics enforce TTLs and automatic rollback.
- [ ] CI/CD checks configuration before deployment.
- [ ] Runtime monitoring detects drift.
- [ ] Tests cover exceptions, log redaction, and endpoint exposure.
- [ ] Diagnostic artifacts are protected and deleted per retention.
- [ ] Procedures exist if secrets enter logs or dumps.

## 18. Self-check exercises

**Exercise 1 — Stack traces**

A production API returns stack traces on database timeouts. Identify what data may leak and propose how to preserve investigative capability.

Hint: return error codes and correlation IDs; store exception details in private logs; enforce access control, retention, and redaction.

**Exercise 2 — Request logging**

A team wants to log entire request bodies to troubleshoot payment failures. Analyze the risks and design an appropriate allowlist.

Hint: identify fields strictly required for diagnosis; strip tokens, cookies, payment details, and personal data; use sampling and short retention; test redaction.

**Exercise 3 — Diagnostic endpoints**

Management endpoints are intended only for operators, yet ingress publishes them across a wide network. Propose how to narrow exposure and verify.

Hint: private management network, authentication, dedicated roles, ingress policies, auditing, and direct testing from unauthorized network zones.

**Exercise 4 — Temporary debugging**

The incident commander requests enabling diagnostic sampling for 30 minutes. Specify required fields in the change record and how to verify the setting turns off.

Hint: service, instance, setting, scope, owner, approver, reason, expiry, rollback, audit; read effective runtime config and inspect listeners/log levels after expiration.

## 19. Conclusion

Debug settings aid diagnostics yet can open extra endpoints, listeners, and information leakage paths. Effective control requires inventorying every debug source, putting production in a safe default state, separating public error responses from internal diagnostics, minimizing logged data, and restricting privileges and durations when enabling temporary capabilities. CI/CD prevents misconfigurations pre-deployment, while runtime monitoring catches post-deployment changes. Evidence of effective configuration, access audits, and diagnostic teardown ensures debugging capability remains available without creating an uncontrolled attack surface.

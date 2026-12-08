# Configuration drift and automated checks

In the **Security misconfiguration** chapter of the `SECURITY_API_SECURITY` module, security configuration must be managed as part of API design. An endpoint can be implemented correctly yet still become vulnerable if deployment configuration changes: production opens a debug route, the gateway drops rate limiting, CORS turns into a wildcard, ingress loses TLS, or a service account receives broader permissions than intended.

**Configuration drift** is the condition where the actual deployed configuration diverges from the approved state. Drift can arise from manual edits, hotfixes, changed defaults during version upgrades, environment variable overrides, cloud provider actions, or partial changes applied to only part of a cluster. Reviewing configuration files in Git alone without inspecting running state can still leave dangerous configurations in place.

This module focuses on API security per endpoint, data object, and business flow. Therefore, the baseline must capture conditions such as who may call an endpoint, who may act on which objects, what data may pass through, what resource limits apply, and how the system must respond on error.

## How does configuration drift affect API security?

Drift is not merely a difference in configuration values. A small change can silently remove a control layer from a business flow:

| Area | Expected configuration | What drift can introduce |
|---|---|---|
| Authentication | Sensitive endpoints require valid tokens with matching issuer/audience | Gateway skips authentication or accepts untrusted issuers |
| Authorization | Every request checks functional and object-level permissions | A route drops out of policy, or a service account can read another tenant's data |
| CORS | Allow only specific origins, methods, and required headers | Allows all origins or reflects arbitrary origins with credentials |
| TLS and ingress | Mandatory TLS, valid certificates, authenticated upstreams | Public HTTP listener, weak TLS configuration, or disabled upstream verification |
| Rate limits | Enforced by identity, endpoint, and resource | Policy removed, quota raised too high, or enforced on only one replica |
| Request parsing | Limits on body size, headers, depth, and content types | Permits oversized payloads, CPU/memory-exhausting parser inputs, or unwanted content types |
| Error handling | No stack traces, queries, or internal configs returned | Debug mode enabled in production; errors leak sensitive information |
| Management endpoints | Expose only necessary operational endpoints with access control | Actuator, admin API, Swagger UI, or debug routes exposed publicly |
| Logging and data | Mask tokens, minimize personal data, clear retention periods | Logs full requests/responses, stores secrets or sensitive data too long |
| Outbound integrations | Egress allowlists and timeouts enforced | API can call internal networks, metadata services, or arbitrary hosts |

For example, an API `GET /accounts/{accountId}` may validate JWTs and enforce ownership checks. Yet if gateway configuration accidentally routes `/accounts/**` to a legacy upstream lacking object-level authorization, gateway authentication alone fails to protect the data. Likewise, sound rate-limit config in one environment does not guarantee production runs the same policy.

## Distinguishing baseline, actual configuration, and legitimate changes

To detect drift, first define which state serves as the authoritative baseline. A practical operational model comprises three layers:

- **Desired state (baseline):** reviewed and approved configuration stored in version control or a governed configuration source.
- **Applied state:** configuration that the platform confirms has been applied to deployments, gateways, ingresses, identity providers, network policies, and related components.
- **Effective runtime state:** the behavior or configuration actually in force when a request is processed, including overrides from environment variables, secret/config stores, feature flags, dynamic policies, or software version defaults.

These three states can diverge. Manifests in Git may be accurate while deployment has not finished rolling out; cluster config may be accurate while the gateway caches an old policy; or an environment variable may override a file setting. Checks must therefore identify which layer is being compared and verify whether configuration has actually taken effect.

Not every difference is dangerous drift. Replica counts, hostnames, certificate fingerprints, or secret versions naturally change during operations. Classify settings into:

1. **Security invariants:** non-negotiable conditions that must never relax, such as mandatory TLS, no public admin endpoints, and no wildcard origins with credentials.
2. **Environment-specific:** values intentionally differing across dev, staging, and production while adhering to the same security principles.
3. **Dynamic/rotating:** regularly changing values such as secret versions, certificates, replica counts, or controlled feature flags.
4. **Time-bound exceptions:** differences approved for a specific purpose, with an owner, justification, scope, compensating controls, and expiration date.

Exclude only explicitly defined differences from comparisons. Never use broad ignore lists to mask drift; in particular, never exclude entire network, identity, CORS, TLS, or authorization sections merely because they change often.

## Building a testable security baseline

A baseline should describe the required security properties rather than merely copying a giant configuration file. Each rule needs a scope, expected value, verification method, and responsible owner.

### 1. Inventory by endpoint and business flow

Do not place policies solely at the application-wide level. For each endpoint group, document:

- Method and route; whether the endpoint is public, partner-only, or internal-only.
- Authentication mechanism: token type, issuer, audience, lifetime, and signature verification.
- Functional permissions: required roles, scopes, or permissions.
- Object permissions: tenant/owner conditions, caller-to-resource relationships, and permitted operations.
- Data classification: public, internal, sensitive, or personal data; encryption, log masking, and retention requirements.
- Resource limits: body size, pagination, timeouts, concurrency, quotas, and request rates.
- Error behavior: status codes, response schemas, and details that must never be disclosed.
- Outbound dependencies: hostnames, ports, protocols, timeouts, and egress policies.

For a workflow such as payments, document callbacks/webhooks, status-query endpoints, refund endpoints, and service-to-service permissions. The baseline must reflect the full data path, not just the initial route.

### 2. Managing configuration from a single source of truth

Keep application, gateway, ingress, IAM, network policy, and infrastructure configurations under version control wherever tools support it. Use pull requests, mandatory reviews, and change histories to answer who changed what, why, and when it was approved.

Principles to follow:

- Use explicit settings for critical security properties. Do not depend on defaults that may shift across framework or image upgrades.
- Separate environment values through controlled overlays. Avoid copying and hand-editing nearly identical files.
- Promote the same built artifact across environments; vary only permitted configuration. Avoid compiling a separate binary for production without corresponding verification evidence.
- Store secrets in a secret manager or protected store; never commit secrets to Git, and never print secrets in drift report outputs. Compare versions, metadata, or securely designed fingerprints rather than raw secret values.
- Document the owner and source of each setting. When a value can originate from files, environment variables, remote configs, and command-line flags, define precedence and inspect effective values without exposing secrets.
- Record emergency changes back into the source of truth after mitigation; otherwise the next reconcile may overwrite a hotfix or leave drift lingering.

### 3. Choosing fail-safe defaults

Baselines should favor denying access when mandatory security configuration is missing. For example: without an issuer or audience, reject tokens; without an origin allowlist, do not enable broad CORS; without an egress policy, block arbitrary outbound calls; never let administrative endpoints become public simply because no rule was declared.

Avoid a single `security.enabled=false` switch covering multiple controls. Each control should be configured independently with a clear name and tests proving it works. Exceptions must be narrowly scoped by endpoint, service, or environment and carry an expiration date.

## Automated checking layers

A reliable approach combines checks before merge, during deployment, and at runtime. No single layer catches every form of drift.

```mermaid
flowchart TD
    A[Pull request changing config] --> B[Schema, lint, and secret scan]
    B --> C[Policy as code and IaC scan]
    C --> D[Unit/contract tests for security policy]
    D --> E[Review and approval]
    E --> F[Deploy verified artifact + reviewed config]
    F --> G[Smoke tests on live environment]
    G --> H[Read applied/effective state]
    H --> I[Compare against baseline]
    I --> J[Continuous drift monitoring]
    J -->|Discrepancy detected| K[Alert, triage, and remediate]
    K --> H
```

### 1. Static checks in CI

Before merging, automatically verify:

- Configurations conform to schemas with no misspelled keys or unsupported values.
- No secrets, private keys, tokens, or credentials are committed.
- Debug mode, stack traces, management endpoints, or API docs are not publicly enabled against policy.
- No disallowed CORS wildcards or arbitrary origin reflection.
- TLS is enabled on public listeners and upstreams; certificate/hostname verification is not disabled.
- IAM roles, service accounts, security groups, and network policies adhere to least privilege.
- Timeouts, body limits, pagination, concurrency, and rate limits sit within approved bounds.
- Sensitive endpoints have matching authentication and authorization policies.

Use schema validators, linters, secret scanners, IaC scanners, and policy-as-code tools appropriate to your stack; review scanner findings in context to avoid false positives or overly broad rules. Any suppressed finding requires a justification, owner, and expiration date—never a permanent `ignore` annotation.

### 2. Environment-rendered policy and config checks

After rendering Helm/Kustomize templates or generating infrastructure execution plans, check the final configuration that the target environment will actually receive. Scanning isolated source files can miss errors introduced by overlays, templates, variables, or defaults.

For example, an application can define a shared baseline with environment overrides:

```yaml
# api-security-baseline.yaml - illustrative policy model
api:
  publicIngress:
    tlsRequired: true
    allowedHosts:
      - api.example.com
  cors:
    allowedOrigins:
      - https://app.example.com
    allowCredentials: true
    allowedMethods: [GET, POST, PATCH, DELETE]
  errors:
    exposeStackTrace: false
    exposeInternalMessages: false
  management:
    publicExposure: false
  limits:
    maxRequestBytes: 1048576
    requestTimeoutSeconds: 10
    maxPageSize: 100
  outbound:
    allowedHosts:
      - payment.partner.example
```

This is an illustrative baseline structure expressing requirements, not property names you can drop directly into every framework. Project adapters or policy tests must map these properties to the real configurations of your gateway, application, and platform.

Check cross-field invariants as well: if `allowCredentials` is `true`, origins must be an explicit list; if public ingress is enabled, TLS must be mandatory; if management endpoints exist, they must sit on a management network with dedicated authentication; if an endpoint accepts large payloads, appropriate body limits, timeouts, and quotas must apply.

### 3. Testing configuration as a contract

Write tests confirming policies are attached to the exact routes and methods. Testing merely that a security filter or middleware bean initialized is not enough. Send requests and assert behavior:

- No token: private endpoint returns `401`.
- Valid token lacking functional permission: returns `403`.
- User with functional permission who does not own the object: cannot read or modify another user's data.
- Token with wrong issuer/audience or expired: rejected.
- CORS preflight from an unallowlisted origin: denied access.
- Oversized payload, excessive pagination, or quota exceedance: cleanly bounded.
- Debug routes and management endpoints unreachable from public networks.
- Errors omit stack traces, secrets, SQL, or internal paths.
- Outbound requests to non-allowlisted hostnames are blocked.

Test negative cases and side effects. For instance, a rejected request must not create orders, change state, send emails, or invoke payment providers. For object-level authorization, test with at least two principals and two objects across different tenants to prove no cross-tenant access occurs.

### 4. Post-deployment smoke tests

Once deployment finishes, run tests from network vantage points matching real users. Exercise the full path through DNS, CDN/WAF, load balancer, API gateway, ingress, and application. Testing pods or internal services directly can bypass the very configuration layers under verification.

Smoke tests should verify TLS/certificates, redirects, security headers, CORS, authentication, authorization, rate limits, body limits, error responses, and management route reachability. Use scoped test accounts and test data; never perform write operations against production data without a safe design.

Smoke tests prove behavior at a single point in time. They do not replace continuous configuration checks, because drift can be introduced right afterward via operational edits or dynamic config updates.

### 5. Runtime drift detection

Periodically or on events, collect live state from authoritative sources: cloud provider APIs, Kubernetes APIs, gateway control planes, identity providers, service meshes, secret managers, and applications. Compare against the baseline rendered for that exact version and environment.

A comparator should:

1. Match resources reliably by stable IDs, not merely display names.
2. Normalize data before comparing: element ordering, default values, boolean representations, time units, and platform-generated fields.
3. Selectively exclude defined volatile fields while continuing to evaluate security invariants.
4. Distinguish `missing`, `unexpected`, `changed`, and `unreadable`. Unreadable state must be reported as an observability gap, never treated as no drift.
5. Compare safe fingerprints or metadata for secrets; never emit raw secrets into logs, alerts, or CI artifacts.
6. Correlate findings with commit, image digest, release ID, environment, resource owner, and observation timestamp.

If the application exposes an internal health or diagnostics endpoint, return only minimal metadata to authenticated monitoring systems. Never create a public endpoint that dumps the entire effective configuration for drift detection.

## Example CI/CD verification workflow

A deployment pipeline can structure gates as follows:

```text
1. Validate source config
   - schema/lint
   - secret scan
2. Render config for target environment
   - resolve overlays and templates
   - check defaults and mandatory variables
3. Evaluate security policy
   - ingress/TLS/CORS/IAM/network
   - endpoint authn/authz and resource limits
4. Review plan and approve
5. Deploy immutable artifact + reviewed config
6. Wait for rollout and verify applied state
7. Run black-box security smoke tests
8. Record release fingerprint and baseline version
9. Continuous drift detection post-deploy
```

Gates must fail explicitly when a critical control cannot be verified. For instance, if the pipeline cannot reach the gateway control plane, it must never mark the gateway check as `PASS`. Distinguish `PASS`, `FAIL`, and `UNKNOWN`; `UNKNOWN` must trigger retries or policy handling rather than defaulting to `PASS`.

With Terraform-managed infrastructure, execution plans help review intended changes before `apply`. However, a plan does not prove post-apply state or guard against later manual edits; re-read live resources and run independent drift detection. In Kubernetes, diffing rendered manifests against cluster objects is valuable provided API-server and controller-managed fields are normalized.

## Responding when drift is detected

Do not automatically reconcile every difference immediately. Automated self-healing might overwrite an active incident hotfix, disrupt live traffic, or clobber a legitimate change not yet merged into the baseline. Respond by risk level:

1. **Verify:** which resource drifted, in which environment, which value changed, when did it start, and are related requests or incidents occurring?
2. **Classify:** does the drift weaken authentication, authorization, TLS, network boundaries, data protection, or resource limits? Is it an approved change, accidental change, or unknown origin?
3. **Mitigate:** if an exploitable exposure is open, prioritize blocking routes, narrowing permissions, disabling public exposure, or rolling back via tested runbooks.
4. **Restore source of truth:** fix configuration in the repository or configuration system, review, and redeploy. Never patch live environments and forget the source of truth.
5. **Verify remediation:** re-read applied/effective state, run smoke tests, and inspect logs/audit events to confirm controls are restored.
6. **Prevent recurrence:** identify root causes such as overly broad edit permissions, bypassed pipeline gates, missing template properties, shifting defaults, or hotfix processes lacking synchronization.

For temporarily accepted drift, create a scoped exception with an expiration date. Alert before expiration and automatically transition overdue exceptions back to actionable status. Never promote an exception into the new baseline without security review.

## Alert prioritization and operations

Not all discrepancies carry the same severity. Prioritize by impact:

| Severity | Examples | Action |
|---|---|---|
| Critical | Public admin/debug endpoints; disabled authentication; public storage or cross-tenant data access routes | Isolate or roll back immediately per runbook, notify owning team, preserve evidence |
| High | Disabled TLS, overly broad CORS with credentials, dropped authorization or egress allowlists | Remediate urgently; assess access history and potentially affected data |
| Medium | Relaxed rate limits, body size/timeouts exceeding baseline, error details leaking extra internal info | Open time-bound incident/task, assess exposure, and adjust |
| Low | Metadata drift not affecting security invariants or differences covered by valid exceptions | Record, track, and update baseline if appropriate |

Track operational metrics: open drift count by severity, mean time to detect, mean time to remediate, false-positive rate, overdue exceptions, gate pass rate across deployments, and recurring drift counts. Alerts must carry resource ID, environment, violated rule, baseline version, owner, and remediation guidance—never attach secrets or raw sensitive configs.

Audit logs must be sufficient to trace which user or service modified configuration, when, from what source, and with what result. Read/write access to production configuration must follow least privilege; sensitive changes require approvals or audited break-glass procedures.

## Common mistakes

- Scanning only files in Git without checking rendered configs and live runtime state.
- Sharing one baseline across all environments and piling on ownerless exceptions.
- Ignoring all dynamic fields and accidentally ignoring critical security fields.
- Treating unreadable runtime state as absence of drift.
- Auto-remediating every drift without evaluating impact on live traffic or ongoing incidents.
- Testing authentication only at the gateway without verifying object-level authorization in the app.
- Printing full effective configurations for debugging, accidentally exposing tokens, passwords, private keys, or infrastructure details.
- Allowing expirable-less exceptions or permanent ignore rules.
- Treating a green pipeline as proof that production security remains intact indefinitely post-deploy.

## Implementation checklist

- [ ] Maintain an inventory of endpoints, services, gateways, ingresses, identities, and outbound dependencies.
- [ ] Maintain a versioned baseline with clear owners and security reviews.
- [ ] Separate security invariants from environment-specific and dynamic values.
- [ ] Declare critical security configurations explicitly rather than relying on unstable defaults.
- [ ] Ensure secrets never appear in source code, logs, alerts, or drift reports.
- [ ] Run CI checks for schemas, secrets, IaC, and policies on environment-rendered configs.
- [ ] Maintain negative tests for authentication, function/object authorization, CORS, TLS, rate limits, body limits, and error handling.
- [ ] Run post-deploy smoke tests through realistic public/client access paths.
- [ ] Run continuous runtime drift detection from applied/effective state, reporting `UNKNOWN` when unobservable.
- [ ] Maintain procedures to triage, remediate, verify, and prevent recurring drift.
- [ ] Track every exception with an owner, justification, scope, compensating controls, and expiration date.
- [ ] Ensure audit logs and alerts do not disclose sensitive data.

Configuration drift is a continuous risk because configuration can change after code has been reviewed and deployed. Controlled baseline management, automated CI/CD gates, post-deployment behavioral verification, and runtime state comparisons catch changes that weaken API security early. The goal is keeping endpoint, data-object, and business-flow controls aligned with what was approved throughout the entire operational lifecycle.

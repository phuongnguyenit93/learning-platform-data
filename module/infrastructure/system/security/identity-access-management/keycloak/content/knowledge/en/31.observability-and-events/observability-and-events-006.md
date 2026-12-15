# Health Checks Differ from End-to-End Login Journey Checks

A Keycloak cluster can report healthy while users still cannot log in. The database remains connected and the process still handles requests, yet the public hostname is wrong, an external IdP is failing, a theme breaks the form, or an API stops accepting tokens. These test layers answer different questions and must be operated together.

**Health checks** help decide whether a component has started, is still alive, or should receive traffic. **End-to-end login checks** traverse a representative authentication journey to prove a user or client can obtain a result and use it per policy.

This lesson aims to design both checks for their proper roles, avoiding substituting infrastructure signals for identity experience and avoiding using a heavy login journey as a condition to restart processes.

## 1. A Login Journey Traverses Many Layers

A typical OIDC flow may include:

```text
Browser or application
→ DNS and TLS of the public hostname
→ proxy/load balancer
→ Keycloak and client configuration
→ login flow, theme, MFA
→ database or external user source
→ federated IdP if any
→ application callback
→ code exchange and token verification
→ protected resource
```

Not every step occurs on every login. An existing SSO session can skip credential prompts. A cached user may not follow the same lookup path as a new user. Machine-to-machine clients do not use themes or browsers.

An internal health endpoint usually sees only part of that chain, depending on checks enabled in the deployed version and configuration. It does not drive a browser, complete MFA, or verify authorization at an application API.

## 2. Three Roles of Infrastructure Probes

### 2.1. Startup: Has Initialization Finished?

A startup probe distinguishes a legitimately starting process from a hung one. Startup can take longer than usual due to resource initialization, dependency connections, or planned deployment tasks.

Too short a deadline can cause the platform to repeatedly kill the process before it finishes starting. Too long a deadline delays detecting genuine failures. Deadlines should be based on measurements at the right scale and startup scenario, with reasonable margin.

Do not stretch a startup probe just to mask an unrunbooked database migration or a recurring configuration error.

### 2.2. Liveness: Is the Process Still Capable of Operating?

A liveness probe drives the decision of whether to restart an instance. This signal should be tied to states that restarting the instance has a reasonable chance of fixing.

If liveness depends directly on a failing external LDAP, every node could enter a restart loop while LDAP remains down. Restart loops destroy remaining capacity, add load, and complicate investigation.

Evaluate carefully which dependencies belong in liveness. Do not treat every login error as proof that the Keycloak process must be replaced.

### 2.3. Readiness: Should the Instance Receive Traffic Right Now?

A readiness probe drives adding or removing an instance from the traffic-receiving pool. A process may be alive yet not ready to serve under defined conditions.

Readiness should reflect conditions meaningful for traffic routing. However, if a cluster-wide shared dependency fails, removing every instance from load balancing will not restore that dependency. Know your load balancer behavior, behavior when zero backends remain, and how incidents are signaled.

Do not use readiness as a guarantee that every realm, client, and external IdP is functioning properly.

### 2.4. Comparison Table

| Check | Main question | Typical associated action |
|---|---|---|
| Startup | Has the instance completed its startup phase? | Grant more time or handle startup failure |
| Liveness | Is the instance still operating per checked conditions? | May replace/restart instance per policy |
| Readiness | Should the instance receive traffic? | Adjust backend pool membership |
| Synthetic login | Does a representative authentication journey complete? | Alert, localize failure, assess user impact |
| Real-traffic observation | How are real users succeeding or failing? | Assess scope, trends, and response priority |

## 3. Reading Keycloak Health Results Correctly

Keycloak can provide health endpoints when enabled via the deployed version's mechanisms. Paths such as `/health/live` and `/health/ready` are common examples; port, serving interface, path, and component checks must be confirmed against actual configuration.

Do not assume health endpoints sit on the same port as user-facing interfaces or are forwarded by public proxies. Also do not expose the management interface publicly solely for monitoring convenience if it can be accessed via an appropriate operational network.

### 3.1. Aggregate Status Covers Only Present Checks

When reading a health result, understand:

- Which checks are actually enabled and present.
- What each check measures and its dependency conditions.
- Timeouts and polling intervals.
- Which version or features affect check presence.
- Whether the endpoint represents one node, a proxy, or the entire service.

A healthy aggregate status does not prove nonexistent checks. If there is no check for an external IdP, you cannot interpret that result as the external IdP working.

### 3.2. Distinguish Per-Node Checks from Public-Path Checks

Direct node checks identify failing instances. Load-balanced checks examine the service entry path. Both perspectives complement each other.

For example:

```text
Per-node health: all pass
Public-path health: unreachable

Investigation direction:
  DNS, TLS, proxy, routing, firewall, or load balancer
```

Conversely, if public checks always land on healthy nodes, one failing node in the cluster may stay hidden. Maintain both per-instance and whole-service checks with clear purposes.

### 3.3. HTTP Success Is Not Login Success

A login page returning HTML with a success code only proves an asset loaded. It does not prove the form submits, MFA works, or the application accepts callbacks.

A valid login flow may involve multiple redirects. A secure rejection case may return a protocol error and still be a passing security test. Therefore, do not apply an “every response must be 200” rule to authentication journeys.

## 4. How Far Should End-to-End Login Checks Go?

The ending boundary should match what needs assurance. Levels can be divided as:

| Level | Endpoint | What it proves |
|---|---|---|
| Reachability | Loads public hostname and required assets | DNS/TLS/routing and part of UI |
| Protocol initiation | Discovery or valid auth request initiation | Endpoints and part of client config |
| Auth completion | Completes flow per policy | Representative authentication path works |
| App receives identity | Callback, code exchange, and token validation succeed | Contract between client and Keycloak works |
| Resource usage | Authorized read-only test action succeeds | Tokens and permissions are enforced by app/API |
| Denial check | Out-of-scope action is blocked | Access is not expanded beyond policy in representative case |

A critical synthetic check should end on a clear business signal—for instance, the application recognizing the expected synthetic user and the API allowing a read-only test operation designed for verification.

Do not call it “end-to-end login” if the check only fetches discovery or obtains an access token without verifying the application consumes it.

## 5. Designing a Representative OIDC Synthetic Check

### 5.1. Choosing Test Client and Account

Use a dedicated, managed synthetic client and user with least privilege. The client must mirror mechanisms real users rely on, including PKCE policies, scopes, mappers, and relevant flows.

A test client may use a simpler authentication path to diagnose one slice of the system. However, that result must not substitute for a real client that uses MFA, external IdPs, or custom flows it bypassed.

### 5.2. Sample Verification Sequence

```text
1. Open a clean browser context per test intent.
2. Start login from the test application.
3. Send authorization request with flow protections.
4. Complete credentials and MFA if included in the case.
5. Receive callback at the registered URI.
6. Validate state and flow bindings.
7. Exchange authorization code per client method, including PKCE when applicable.
8. Verify ID token and required OIDC checks, including nonce when used.
9. Call a read-only resource using the appropriate access token.
10. Verify expected identity and permissions; terminate session per plan.
```

Verification steps must use standard libraries or client mechanisms rather than merely decoding payloads and trusting contents. The API must still check tokens per its own policy, including issuer, audience, and signatures.

### 5.3. Separate Fresh Login from SSO Reuse

If a subsequent check reuses an old cookie, it may always pass without crossing password, MFA, or external IdP steps. A broken authentication path could remain masked for hours.

Have at least two case types when needed:

- **Fresh login**: intentionally start from a clean state to exercise all verification steps.
- **Existing session**: test SSO experience, refresh, or session continuation per contract.

Do not clear cookies haphazardly and still call it an existing-session check. Case preconditions must be controlled and documented.

## 6. MFA, Federation, and SAML Need Dedicated Cases

### 6.1. Controlled MFA Testing

If MFA is required for critical users, include a case proving that requirement is enforced. Synthetic accounts used for MFA checks must be protected; related secrets or devices must never appear in logs and reports.

Do not add a global MFA bypass just to make synthetic runs easy. A case using an MFA-exempt account only proves the exempt path works.

Some authentication factors require hardware or interactions hard to automate fully. Combine frequent synthetic runs for automatable parts with human-executed device checks on a schedule and after changes. Reports must state clearly what remained untested in each run.

Periodically test negative cases too, such as wrong codes, canceled actions, or unmet factors. Negative tests must be safely bounded so they do not lock fixtures or create attack noise.

### 6.2. Testing Federation and External IdPs

An imported or cached user may take a different path than a new user. To catch identity source failures:

- Choose fixtures forced through the configured connection path to test.
- Have cases for existing users and lookup/new-login cases where appropriate.
- Test connection failures, timeouts, and external source states per drill schedules.
- Do not arbitrarily sync or write to production directories just to refresh fixtures.

When Keycloak brokers to an external IdP, the synthetic run must actually visit the IdP and return if the goal is assuring the full path. An existing session at the IdP can skip checks just like an SSO session at Keycloak.

### 6.3. Testing SAML at the Service Provider

For SAML, an appropriate endpoint is the service provider accepting the response/assertion per contract and opening the expected test identity. Verify required constraints such as signatures, entity ID, audience, recipient endpoint, user identifier, and validity periods per active flow.

Fetching metadata does not prove the service provider holds the right certificate or accepts new assertions. If federated logout is a committed feature, it requires its own test case.

## 7. Limiting Privileges and Impact of Synthetic Checks

Synthetic tests against production are real operations: they can create sessions, events, emails, or application records. Design them to be safe and recognizable.

Practical principles:

- Synthetic accounts have least privilege and are isolated from real user resources.
- Application actions are read-only or have explicit cleanup capability.
- Rate-limit runs, retries, and concurrent sessions.
- Store credentials in an appropriate vault; maintain rotation and revocation processes.
- Redact passwords, OTPs, tokens, cookies, and codes from test logs, videos, or screenshots.
- Restrict access to browser runner systems and their artifacts.
- Distinguish synthetic traffic in analytics without exempting it from all protections.

If automation detection blocks a test source, evaluate the test's purpose. A narrow exception may be needed, but synthetic runs bypassing WAF or risk policies no longer fully represent users crossing those controls.

## 8. Choosing Frequency, Locations, and Timeouts

### 8.1. Do Not Use the Same Frequency for Every Layer

Health probes are typically lightweight for fast instance-level reactions. Login journeys consume more resources, touch external IdPs, and create records, so they need different cadences.

An illustrative design:

| Layer | Example frequency | Purpose |
|---|---|---|
| Instance probes | Short interval per platform | Lifecycle control and traffic admission |
| Lightweight public-path check | Every minute | Detect DNS/TLS/routing failures |
| Synthetic OIDC login | Every few minutes | Test critical path to application |
| Extra MFA/federation cases | Cadence matching cost and risk | Cover specialized dependencies |
| Device or manual experience checks | Scheduled and after related changes | Cover interactions not closely automatable |

These values are illustrative only. Real frequencies must reflect desired detection time, impact, quotas, and operational capacity.

### 8.2. Measure from Where Users and Clients Operate

Testing from the same internal network as Keycloak misses Internet failures, regional DNS issues, partner routes, or corporate proxies. For critical services, consider multiple representative vantage points.

Distinguish single-location failures from whole-service failures. Also monitor the health of the synthetic runner itself; a runner losing network access does not mean Keycloak is down for everyone.

### 8.3. Timeouts Must Help Localize Failures

Set per-step limits as well as overall journey limits. A single long total timeout makes reports unable to distinguish IdP waits from application callback waits.

Record durations for DNS resolution, TLS handshake, page load, authentication completion, code exchange, and API calls where tools support it. Do not feed minutes of deliberate human tester idle time into automated latency metrics without explanation.

## 9. Defining Success Metrics Honestly

For a defined synthetic check type:

```text
Success rate
  = runs completing all mandatory conditions
    / runs eligible for evaluation
```

Explicitly document how “eligible for evaluation” is defined. A run skipped due to runner failure should be recorded as missing data or test-system error, never automatically counted as success. A disabled check likewise provides no proof the service works.

Separate outcomes at minimum into:

- Passed all conditions.
- Failed at an identified step.
- Inconclusive due to tooling, fixture, or missing data.

Do not arbitrarily merge dissimilar checks into a single ratio. If one critical client always fails while many test clients pass, an average can hide severe impact.

Synthetic tests also do not replace real-user experience metrics. They sample controlled journeys; real traffic shows true impact scale, device mix, and behaviors beyond scripted cases. View both side by side.

## 10. Layered Alert Design

An alerting strategy can combine:

- Single-node probe failure: handled at instance level per platform policy.
- Multiple nodes not ready: infrastructure and serving capacity alert.
- Critical synthetic check failing consecutively or from multiple locations: service experience alert.
- Real-traffic error rate or latency exceeding thresholds: user impact evaluation.
- Missing scheduled synthetic results: observability system alert.

Consecutive failure counts and duration windows must reflect detection goals and acceptable noise. For instance, requiring multiple confirmations reduces transient flaps but delays detection; no single threshold fits every system.

Notifications should include client/realm, runner location, failed step, start time, path to redacted evidence, and runbook. Do not attach tokens or screenshots containing credentials.

### Do Not Use Synthetic Checks to Trigger Cluster-Wide Restarts

A synthetic failure may stem from DNS, certificates, clients, themes, external IdPs, or target apps. Restarting every node fixes few of these causes and adds disruption.

Synthetic checks fit triggering investigation, halting rollouts, or prompting procedural operational decisions. Stronger automated actions require sufficiently proven causes and supported tooling, rather than a direct link “login failure → restart.”

## 11. Matrix for Localizing Typical Failures

| Internal health | Synthetic | Additional symptoms | Initial investigation direction |
|---|---|---|---|
| Pass | Cannot load URL | DNS/TLS errors | Hostname, certificate, network, and proxy |
| Pass | Page renders but form fails | Browser errors or missing fields | Theme, scripts, form, and content policy |
| Pass | Internal users pass, external IdP fails | Timeouts or broker errors | IdP connectivity, callback, metadata, and linking |
| Pass | MFA does not complete | Only MFA case fails | Flow policy, device, time sync, and fixture |
| Pass | Callback or code exchange fails | Client/redirect/PKCE errors | Client config and app protocol handling |
| Pass | API rejects token | Wrong issuer/audience/key/permissions | Token contract, JWKS, mappers, and API config |
| Fail | Widespread failures | Multiple instances hit same dependency error | Database, resources, or shared dependency |
| Pass | Only one runner fails | Runner cannot reach multiple services | Runner system and runner network path |
| Pass | Synthetic passes, real users fail | Only one device/tenant group affected | Fixture coverage, browsers, realms, and access path |

The table guides investigation; it is insufficient to conclude root cause without evidence. Retain technical logs, user/admin events, and application metrics for the same window to cross-check.

## 12. Example Multi-Layer Testing Policy

The following template is organization-defined, not a Keycloak configuration or out-of-the-box orchestrator config:

```yaml
identity_monitoring:
  instance_probes:
    startup:
      purpose: allow-supported-startup-to-complete
    liveness:
      purpose: detect-instance-failure-recoverable-by-restart
    readiness:
      purpose: control-traffic-admission
  journeys:
    - id: customer-fresh-login
      entry_point: public-application-url
      initial_state: clean-browser-context
      protocol: oidc-code-with-pkce
      fixture_reference: customer-synthetic-user
      required_end_conditions:
        - callback-accepted
        - identity-validated
        - read-only-resource-access-succeeds
        - unrelated-admin-access-denied
    - id: workforce-external-idp-mfa
      entry_point: public-workforce-application-url
      initial_state: explicitly-defined-session-state
      required_end_conditions:
        - external-idp-path-completes
        - required-mfa-policy-enforced
        - expected-workforce-identity-received
  evidence:
    keep: [step-timings, redacted-error, deployment-reference]
    exclude: [password, otp, token, cookie, authorization-code]
  unknown_results:
    classify_separately: true
    alert_on_missing-scheduled-results: true
```

A production policy must add frequencies, timeouts, alert thresholds, owners, and fixture management workflows. Every check must validate preconditions rather than running under an accidental session and declaring a fresh authentication path working.

## 13. Verifying Monitoring Through Drills

A monitoring system also needs testing. In an appropriate environment, simulate controlled failures such as:

- A node unready or process unresponsive.
- DNS or TLS error on a test path.
- Client with wrong redirect URI or mapper.
- Test IdP/LDAP disconnected.
- Test theme failing to complete a step.
- Test API rejecting wrong audience or key.
- Runner stopping result delivery.

For each fault, confirm which layer detects it, detection latency, where alerts land, whether diagnostic data suffices, and whether the wrong component gets restarted automatically.

After upgrades, hostname migrations, flow/MFA changes, IdP swaps, or key rotations, rerun affected journeys. A passing health check after a change is necessary in many designs, but opening traffic requires evidence at the experience layer too.

## 14. Criteria for a Complete Check Design

An adequate design satisfies:

- Startup, liveness, and readiness have clear roles and actions.
- Actual health check contents are verified against the running version and config.
- Both public-path and per-instance checks exist with clear purposes.
- Critical journeys reach the application or protected resource.
- Fresh login, SSO, MFA, federation, and SAML are covered per usage scope.
- Synthetic accounts, secrets, artifacts, and side effects are controlled.
- Unknown results and missing data are tracked separately.
- Alerts help localize failures and do not turn every login error into a restart command.
- Synthetic data is cross-checked against real user experience.

Health checks tell you what state a part of the system is in. End-to-end login checks tell you whether an identity journey works. When both sources are designed and interpreted accurately, operations teams can react at the instance level while still seeing errors that surface only at the intersection between Keycloak, users, and applications.
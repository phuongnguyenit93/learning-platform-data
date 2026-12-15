# Dependency configuration — Specifying security configuration for dependent components

## 1. Concept and lesson objective

An application commonly relies on libraries, frameworks, SDKs, drivers, and services such as databases, caches, queues, or partner APIs. **Dependency configuration** is the set of configuration decisions determining how the application fetches, loads, connects to, and uses those dependencies.

A library with an approved version can still be configured to skip certificate verification, log tokens, or automatically retry an unrepeatable operation. A service with proper TLS can still be called with an overly broad credential or via an endpoint arbitrarily altered by users. Therefore, version control and configuration control address different parts of the risk.

In the **Configuration security** chapter, within module `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS`, the goal is turning the statement "configure dependencies securely" into concrete, measurable, and verifiable requirements. The lesson connects configuration with authentication, authorization, data protection, logging, resilience, and test evidence across the development lifecycle.

After this lesson, learners should be able to:

- Identify which dependencies affect a security invariant and who owns their configuration.
- Distinguish declared configuration from actually effective configuration at build/runtime.
- Specify endpoints, identities, credentials, permissions, TLS, timeouts, retries, and failure behavior.
- Trace from threat scenarios to requirements, design, testing, and operational observability.
- Verify default changes, override sources, drift, rotation, and rollback without opening unprotected paths.

Endpoint names, reference URIs, thresholds, and schemas in this lesson are learning examples, not shared configuration for every product. When integrating a real dependency, verify that component's actual configuration interface and behavior.

## 2. Scope: dependencies at build time and runtime

| Group | Examples | Configuration security questions |
| --- | --- | --- |
| Build-time dependencies | Libraries, build plugins, annotation processors, build extensions | From which source fetched, which version selected, where integrity evidence comes from, who may change sources? |
| Runtime-loaded components | Drivers, SDKs, middleware, serializers | Which defaults take effect, which properties are ignored, does config enable dangerous features? |
| Stateful services | Databases, caches, brokers | What are server/client identities, what permissions do credentials hold, is plaintext or shared accounts used? |
| External APIs/services | Payments, storage, email delivery | Are endpoint and environment right, what data is sent, can redirects/retries leak credentials or repeat operations? |
| Dependency-supporting infrastructure | DNS, proxies, trust stores, secret stores, service discovery | Which components are trusted to choose targets, issue keys, and change config; when they fail, how does the app behave? |

One dependency can span multiple groups: an SDK is fetched at build time, configured at runtime, and calls a partner API. Monitor the entire chain.

**Dependency management** answers which components the application uses. **Dependency configuration** answers how those components are allowed to behave. SBOMs, version lists, or lockfiles support component management without by themselves proving TLS, access permissions, or retry policies are right.

Not every dependency supports the same protections. If a mandatory requirement cannot be met, change the design, select verifiable compensating controls, or record a time-bound exception. Never rename things to treat the requirement as met.

## 3. Assets, threat model, and trust boundaries

### 3.1. Assets and assumptions

Assets to protect include executed code, data sent to dependencies, credentials, service account privileges, transaction correctness, processing resources, and audit evidence.

Assume threat actors can send inputs to the application, influence a lower-privilege config source, supply endpoints or remote content in an uncontrolled flow, or exploit insecure defaults. Do not assume an actor has already compromised the entire runtime along with every policy-approval source. If both approved policies and enforcement mechanisms are compromised, response and recovery mechanisms beyond checking one config file are required.

```text
Artifact sources / config store / secret store / integration catalog
        |                 varying privileges and evidence
        v
Application build and bootstrap
  → determine components, effective config, and per-value provenance
  → validate against approved policy
        |
        v
Actually initialized client/driver/SDK
  → TLS + identity + permissions + resource budgets
        |
        v
Proxy / DNS / network / service discovery
        |
        v
Target dependency and business effect
```

Each arrow is a point where configuration can be altered, interpreted differently, or lose its binding to the approved decision. A single URL validation in the application does not control the entire network path, DNS, or client redirects.

### 3.2. Threat scenarios

| Risk ID | Scenario | Consequence to prevent | Control direction |
| --- | --- | --- | --- |
| DCR-01 | Override swaps API host to an attacker-controlled target | Sending credentials/data to wrong target, SSRF | Approved target catalog, override source control, egress policy |
| DCR-02 | SDK disables chain or hostname verification to bypass connection errors | Accepting forged or wrong-identity servers | TLS policy and real handshake tests |
| DCR-03 | Production credentials used in test or broader rights than needed | Out-of-scope data reads/writes, enlarged blast radius | Environment-scoped credentials and least-privilege principals |
| DCR-04 | Build pulls same package name from an unapproved source | Executing unauthorized code | Repository control, artifact identity, and provenance evidence |
| DCR-05 | SDK upgrade renames a property; old value is ignored | System silently uses defaults differing from policy | Schema, effective config, and post-change tests |
| DCR-06 | Overly long timeouts, unbounded pools, or stacked multi-layer retries | Resource exhaustion, cascading outage | Total deadline, concurrency limits, and retry budget |
| DCR-07 | Retrying after timeout on a write operation already committed at target | Double charging/shipping/updating | Target-side idempotency or reconciling ambiguous outcomes |
| DCR-08 | Debug logs record headers, URLs, or connection strings with secrets | Exposing tokens, passwords, or personal data | Allowlisted field logging, filtering at source |
| DCR-09 | Secret store or auth system fails; app switches to anonymous | Running business logic lacking auth/authz | Specified degradation behavior, blocking unprotected paths |
| DCR-10 | Rollback/restore reintroduces revoked trust bundles, keys, or endpoints | Restoring a no-longer-permitted access path | Validate against current policy before opening traffic |
| DCR-11 | Redirects or DNS re-resolution make final target differ from validated target | Bypassing target allowlist and leaking data | Control redirects, network paths, and actual peer identity |
| DCR-12 | Config diverges across replicas while monitoring reads only source files | Part of traffic uses wrong policy undetected | Per-instance effective config tracking and drift detection |

### 3.3. Security invariants

1. Never send credentials or business data to a target outside the approved integration scope.
2. Never treat connection success as sufficient: verify peer identity and client identity/permissions per contract.
3. Missing configuration, invalid configuration, or dependency failure must not enable an unprotected path.
4. Retries and recovery must not produce prohibited additional business effects.
5. Validated configuration must be the configuration the client actually uses, with traceable source and version.

## 4. Profiling configuration for each dependency

Before writing timeout values or toggling a TLS flag, build an integration profile. A minimal table includes:

| Field | Content to specify |
| --- | --- |
| Dependency ID and owner | Stable identifier, accountable team, incident channel |
| Type and criticality | Library/service, associated business paths, impact if misconfigured or unavailable |
| Component identity | Resolved/loaded component; for artifacts, version, source, and integrity evidence |
| Endpoint/audience | Scheme, host, port, path, or service name; target environment, account/tenant |
| Client identity | Permitted principal/workload, credential provisioning method, required scopes/roles |
| Data | Transmitted fields, sensitivity, minimization rules, and prohibited data |
| TLS/trust | Chain and peer name verification, trust source, mTLS requirements if any |
| Config sources | Authoritative sources, precedence order, authorized editors, and overridable field groups |
| Budgets | Deadline, per-attempt timeout, max attempts, concurrency/pool and queue limits |
| Retries and side effects | Which errors retry, who guarantees idempotency, handling of ambiguous outcomes |
| Failure behavior | Blocking, permitted degraded modes, cache lifetime, and recovery conditions |
| Evidence | Test suite, redacted effective config, policy revision, and required metrics/audits |

Profiles must not contain real secrets. A secret reference path, configuration version, or policy ID can also be sensitive metadata; display only to need-to-know audiences.

### 4.1. Declared configuration vs. effective configuration

Suppose a file declares `verifyPeerName: true`, yet an environment variable overrides it to false, the SDK ignores that property, or a proxy terminates TLS differently. A correct file does not prove the final connection meets requirements.

Specify precedence among CLI flags, environment variables, files, remote configuration, profiles, and library defaults. There is no single right order for every framework. For sensitive fields, control both values and sources allowed to supply them.

At bootstrap, the application should produce a redacted summary of effective configuration showing policy revision, dependency ID, override sources, and validation status. Do not dump entire client objects or process environments to create evidence.

## 5. Verifiable security requirements

Values below are illustrative acceptance contracts for a payment API, not universal defaults. Each requirement must tie to an owner and evidence of the specific integration.

| ID | Requirement | Related risks | Pass evidence |
| --- | --- | --- | --- |
| DCFG-01 | Every business-path dependency must have an approved ID, owner, environment, principal, endpoint/audience, config source, and failure behavior. | DCR-01, 03, 09 | Complete profile and tests preventing mandatory integration startup when essential fields are missing |
| DCFG-02 | Resolved artifacts and loaded components must match approved identity/source scope; changing sources, versions, or effective graphs must go through change control. | DCR-04, 05 | Actual resolution graph including transitive dependencies and build plugins; unauthorized sources blocked |
| DCFG-03 | Configuration must be validated for type, domain, required fields, and cross-field constraints before the client receives traffic. Sensitive properties must not be silently ignored. | DCR-05, 12 | Tests for misspelled properties, missing/mistyped/out-of-range values, and verifying client actually uses approved values |
| DCFG-04 | Only authorized sources may change configuration; sensitive overrides undergo matching policy checks, versioning, and audit. | DCR-01, 12 | Attempt edits via low-privilege sources; blocked and audit identifies source, actor, revision |
| DCFG-05 | For the example API, target is HTTPS with registered host/path/port; redirects disabled. Egress must prevent paths to unapproved targets even via resolution or proxies. | DCR-01, 11 | Tests with different hosts, redirects, DNS/network route changes; no credentials/payloads sent to unauthorized targets |
| DCFG-06 | Client must verify chain and peer name per trust policy; disallow trust-all mode or plaintext fallback in production. | DCR-02 | Wrong-name, expired, untrusted certs and plaintext servers never receive business data |
| DCFG-07 | Principals and credentials must be separated per approved environment/scope with least privilege; use secret references or controlled identity issuance. | DCR-03 | Test credentials cannot run production ops; service accounts cannot read/write out-of-privilege resources |
| DCFG-08 | Credential/trust changes must define reload, cache, open-session, and revocation rules. Configuring a new version alone does not end old-version privileges. | DCR-03, 10 | Rotation/revocation tests with pools, valid tokens, and replicas; record actual enforcement latency |
| DCFG-09 | Per example, an operation has deadline ≤ 3,000 ms, connect timeout ≤ 300 ms, attempt ≤ 800 ms, total attempts ≤ 3, concurrency ≤ 40. Hidden multi-layer retries must be counted. | DCR-06 | Inject delays in DNS/connect/read/queue; observe budget and actual send count, not just one SDK config |
| DCFG-10 | Retries for side-effecting ops are enabled only when target idempotency contracts or proof-of-non-delivery/reconciliation meet requirements. Never generate a fresh idempotency key per attempt of the same operation. | DCR-07 | Timeout after target commit, lost response, and concurrent retries create no prohibited second charge |
| DCFG-11 | Failures in secret store, TLS, auth, authz, or config must not activate anonymous/trust-all/plaintext or another environment's credentials. | DCR-02, 03, 09 | Fault-inject each failure and verify no out-of-policy fallback; degraded modes have explicit scope/duration |
| DCFG-12 | Send only necessary data to properly scoped dependencies; omit tokens/passwords from URLs, logs, traces, or error messages. | DCR-01, 08 | Inspect requests at test target and logs/traces/metrics channels; prohibited data absent |
| DCFG-13 | Effective config must carry dependency ID and policy revision; change audits state actor, time, source, and outcome without secrets. | DCR-08, 12 | Reconcile each replica to revision; audits traceable and redacted per policy |
| DCFG-14 | In the example, detect sensitive-field drift within 60 s; send alerts within 120 s of detection. Known-bad values are blocked at enforcement without waiting for alerts. | DCR-12 | Inject drift on one replica and break telemetry; alerts arrive on time, no known-bad call paths exist |
| DCFG-15 | Upgrades, rollbacks, restores, or proxy/trust changes must re-validate effective configuration and invariants before opening traffic. | DCR-02, 05, 10 | Regression tests on change and recovery; revoked endpoints/credentials/trust never resurrect |
| DCFG-16 | Exceptions require dependency, environment, residual risk, compensating controls, owner, approver, and expiration; never auto-renew on dependency failure. | Exempted risks | Expired exceptions handled properly; never widen to other dependencies or disable global checks |

### 5.1. Detailed specification template

```text
ID: DCFG-06
Goal: do not send credentials or payment data to a forged server
Scope: payment-partner client in production
Risk: DCR-02
Mandatory conditions:
  - TLS active per approved policy
  - Certificate chain verified against permitted trust bundle
  - Peer identity matches expected hostname/service identity
  - No trust-all, skipped peer verification, or plaintext fallback
On failure:
  - Do not send business requests carrying credentials/payloads
  - Classify connection error, redact audit, and alert per policy
Owner: application team jointly with platform and security teams
Verification: handshake tests via exact client and deployment path
Evidence: effective configuration, trust revision, handshake results, and test target observation
```

"Uses TLS" or "dependency uses port 443" is insufficient to accept this requirement. Test the actual verification behavior and outcomes when verification fails.

## 6. Dependency configuration at build time and component loading

### 6.1. Controlling sources and resolution results

A list of directly declared dependencies does not describe all executable code. Build plugins, extensions, code generators, transitive dependencies, and native components can also affect outcomes.

Requirements should identify permitted repositories, artifact identities, version policies, and appropriate provenance/integrity evidence. If reproducible builds are required, govern the actually resolved graph and relevant inputs; pinning only a few direct versions does not guarantee that.

Checksums detect only deviations from a reference value. If both the artifact and checksum come from the same compromised source, both can be altered together. Signatures, provenance, or digests also need a trust root and approved verification rules; no evidence is useful merely by being logged.

### 6.2. Repositories, mirrors, and build credentials

- Do not allow low-privilege configurations to arbitrarily add repositories overriding internal namespaces.
- Specify which mirrors/repositories serve which artifact groups and inspect actual resolution.
- Separate artifact-download credentials from artifact-publishing privileges, preferring scoped read permissions.
- Never write repository tokens into source files, publicly visible commands, or build reports.
- Inspect profiles, environment variables, and user configs capable of swapping repositories or plugins.

An immutable version in a controlled repository reduces ambiguity without proving the code is vulnerability-free. Vulnerability and provenance management are related requirements; they do not replace this lesson's runtime configuration requirements.

### 6.3. Post-upgrade compatibility checks

When a dependency changes version, confirm security properties remain supported, whether defaults changed, and whether parse errors are ignored. Try deleting or misspelling a sensitive property to prove detection works.

An upgrade can alter redirect, retry, pool, proxy, or logging defaults without changing the application's business API. Test those attributes rather than merely verifying the app starts.

## 7. Runtime configuration example for a partner API

Suppose the order service calls a payment API to create a charge. This is an **illustrative application-owned policy schema**, not properties copyable verbatim into an arbitrary SDK.

```yaml
schemaVersion: 1
policyRevision: payment-partner-prod-r7
environment: production
dependencyId: payment-partner
owner: payments-platform
endpointUrl: https://payments.partner.example/v1/charges
allowedRedirects: 0
egressPolicyRef: network-policy://production/payment-partner

tls:
  verifyChain: true
  verifyPeerName: true
  trustBundleRef: trust://production/payment-partner/bundle-v4

auth:
  credentialRef: secret://prod/payments/partner-api
  expectedAudience: payment-partner-production
  requiredPermissions:
    - charge.create

budgets:
  operationDeadlineMs: 3000
  connectTimeoutMs: 300
  attemptTimeoutMs: 800
  totalAttempts: 3
  backoffMs: [100, 200]
  maxConcurrentCalls: 40

retry:
  requiresDestinationIdempotency: true
  stableOperationKeyRequired: true
  retryableStatuses: [503]
  unknownOutcome: reconcile

logging:
  allowedFields: [dependencyId, policyRevision, outcome, durationMs, attempt]
  requestBodyEnabled: false
  authorizationHeaderEnabled: false
```

Reference URIs indicate lookup responsibility through controlled registries. They are not standard syntax for a specific secret manager, network tool, or trust store. Read access to those references must bind to the corresponding production workload.

### 7.1. Explaining the constraints

- `endpointUrl` must match the registered integration; business requests must not override host, port, path, or environment.
- `trustBundleRef` specifies the approved trust source. Here the client verifies both chain and peer name; never use a custom verifier returning true to match two flags on paper.
- `expectedAudience` and permissions must fit the auth mechanism supported by the partner. Adding a self-declared audience header does not give a token the right audience.
- `credentialRef` points to a narrowly scoped credential; secret values are provisioned as needed via controlled mechanisms, never packaged into artifacts.
- `totalAttempts: 3` includes the initial attempt, not three retries after the initial attempt.
- Retrying status 503 is permitted only when the target's idempotency contract is verified. Status codes or timeouts do not prove the target did not charge.
- `unknownOutcome: reconcile` means resolving unclear outcomes via identified lookup/reconciliation rather than treating them as guaranteed failures and creating a new charge.

Policy-enforcing fields must not rely on the same low-privilege override source. If an attacker can edit both the endpoint and the "allowed" endpoint list, comparing the two no longer provides a protection boundary.

### 7.2. Total deadline and multi-layer retries

With the illustrative values, the budget for three attempts and two backoff intervals is:

```text
3 × 800 ms + 100 ms + 200 ms = 2700 ms
operation deadline = 3000 ms
maximum remaining margin = 300 ms
```

Connect timeout sits inside each attempt's budget in this contract, not an extra 300 ms added per attempt. Total deadline must span operation steps such as acquiring permits/pools, target resolution, credential retrieval if needed, connect, TLS, send, read, and backoff. Check remaining time before each attempt; never start an attempt with a full budget when the deadline is nearly exhausted.

How a library applies timeouts to DNS, connect, or read may differ from the total contract. Provide deadline/cancellation mechanisms and measure across the real deployment path; setting a socket read timeout alone does not guarantee the full operation ends on time.

If the SDK sends three times while the application also retries three times, up to nine sends can occur before even counting proxy retries. Enforce one cross-layer budget and observe actual send counts. Hitting the deadline only stops waiting/processing per receiver policy; it cannot undo side effects that already occurred at the partner.

A limit of 40 concurrent calls is also insufficient if preceded by an unbounded queue. Bound or eliminate queues, count queue wait time toward the deadline, and specify overload outcomes. If the limit is service-wide, provide cross-replica enforcement; a local limit of 40 per replica does not become a global limit of 40.

## 8. Implementing configuration checks and application

### 8.1. Flow from bootstrap to requests

```text
1. Load policy revision from authorized source and verify permissions/provenance per design.
2. Load config per published precedence order; preserve per-field provenance.
3. Validate schema, unknown fields, value domains, and cross constraints.
4. Cross-check endpoint, environment, credential reference, and permissions against policy.
5. Fetch credentials/trust under authorized workload identity.
6. Build client with explicit TLS, redirects, proxies, deadlines, pools, and retries.
7. Verify effective configuration and probe without unintended side effects.
8. Open business routes only when mandatory conditions pass.
9. For each operation: bind target/permissions/data, enforce budgets and idempotency.
10. Record redacted outcomes; monitor rotation, drift, and dependency health.
```

For dependencies mandatory to a sensitive operation, "passing readiness" must have concrete meaning. The application may still serve health endpoints or independent functions while one dependency is blocked; that must not allow sensitive routes through an invalid client.

Probes must use permitted endpoints/credentials and test data. Never create real charges, send real emails, or modify data solely to test connectivity unless a separate contract covers that side effect.

### 8.2. Java example checking policy before building the client

The snippet uses standard Java types. Constants represent an independently approved integration profile; in real systems, they may come from a verified policy source. The code validates declared configuration prior to creating the client and does not replace TLS handshakes, network controls, or target dependency permission checks.

```java
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class DependencyConfigurationExample {
    private static final String APPROVED_HOST = "payments.partner.example";
    private static final String APPROVED_PATH = "/v1/charges";
    private static final String APPROVED_CREDENTIAL_REF =
            "secret://prod/payments/partner-api";

    public record Config(
            URI endpoint,
            String credentialRef,
            boolean verifyChain,
            boolean verifyPeerName,
            boolean followRedirects,
            int connectTimeoutMs,
            int attemptTimeoutMs,
            int operationDeadlineMs,
            int totalAttempts,
            int maxConcurrentCalls) {}

    public static List<String> validate(Config config) {
        Objects.requireNonNull(config);
        List<String> errors = new ArrayList<>();
        URI endpoint = config.endpoint();
        if (endpoint == null
                || !"https".equalsIgnoreCase(endpoint.getScheme())
                || !APPROVED_HOST.equalsIgnoreCase(endpoint.getHost())
                || (endpoint.getPort() != -1 && endpoint.getPort() != 443)
                || !APPROVED_PATH.equals(endpoint.getRawPath())
                || endpoint.getRawUserInfo() != null
                || endpoint.getRawQuery() != null
                || endpoint.getRawFragment() != null) {
            errors.add("endpoint_not_approved");
        }
        if (!APPROVED_CREDENTIAL_REF.equals(config.credentialRef())) {
            errors.add("credential_reference_not_approved");
        }
        if (!config.verifyChain() || !config.verifyPeerName()) {
            errors.add("tls_verification_required");
        }
        if (config.followRedirects()) {
            errors.add("redirects_not_allowed");
        }
        if (config.connectTimeoutMs() <= 0 || config.connectTimeoutMs() > 300
                || config.attemptTimeoutMs() <= 0 || config.attemptTimeoutMs() > 800
                || config.operationDeadlineMs() <= 0
                || config.operationDeadlineMs() > 3000) {
            errors.add("timeout_out_of_policy");
        }
        if (config.connectTimeoutMs() > config.attemptTimeoutMs()
                || config.attemptTimeoutMs() > config.operationDeadlineMs()) {
            errors.add("timeout_order_invalid");
        }
        if (config.totalAttempts() < 1 || config.totalAttempts() > 3) {
            errors.add("attempt_limit_invalid");
        }
        if (config.maxConcurrentCalls() < 1 || config.maxConcurrentCalls() > 40) {
            errors.add("concurrency_limit_invalid");
        }
        return List.copyOf(errors);
    }
}
```

A URI with host `payments.partner.example.attacker.example` fails to match the approved host. URLs with userinfo, queries, or fragments are also rejected in this profile; never pass tokens in queries. Exact raw-path comparison avoids silently accepting an encoded/normalized path without a matching contract.

The schema/binder preceding the record must reject misspelled sensitive properties, missing required fields, and wrong data types. `validate` cannot itself tell that a property was dropped by the binder. Any parse or validation error must block initializing the integration route, never catch and build a client with defaults.

When the error list is empty, an adapter must still explicitly map values onto the client's real configuration API and verify behavior over live connections. This example does not yet implement TLS, total deadlines, backoff, semaphores, secret reloading, or idempotency; passing `validate` must never be used to claim those controls are complete.

### 8.3. SSRF, DNS, redirects, and proxies

Endpoint allowlists are one layer of protection. Determine where resolution and target connection actually occur: application, proxy, or service mesh. If the application checks one DNS result and the client re-resolves to another address, the prior check may not bind the actual connection.

Design must control the final destination via egress policy and peer identity, covering IPv4/IPv6, redirects, and proxies. Do not blanket-ban all private addresses if legitimate integrations use private networks; specify allowed target scopes per dependency. At the same time, prohibit public dependencies from reaching metadata endpoints, loopback, or out-of-scope internal services.

If there is a reason to permit redirects, specify hop counts, permitted schemes/targets, and credential forwarding. Never assume Authorization headers or payloads may travel to a new origin. This lesson's payment profile disables following redirects to keep the target contract explicit.

### 8.4. Applicability across dependency types

| Dependency type | What to map from policy to implementation |
| --- | --- |
| Database | Server identity, trust, account permissions, allowed databases/schemas, pools, transaction/query timeouts, and open-session handling on rotation |
| Cache | Authentication, key/namespace permissions if supported, transport protection, data limits, and failure behavior |
| Broker | Broker/client identity, publish/consume permissions per topic/queue, metadata protection, retries/acks, and rights to emit into trusted flows |
| API SDK | Endpoint/audience, tokens/scopes, redirects/proxies, hidden retries, request/response logging, and external side-effect model |
| Parser/serializer | Untrusted-data modes, external resource fetching / type instantiation features, and size/depth limits per product capabilities |

Exact property names and features depend on the product. Requirements must describe behavior to achieve; config adapters and tests prove the dependency was configured to produce that behavior.

## 9. Credentials, trust, rotation, and degradation behavior

### 9.1. Separating credentials and permissions

Credentials for downloading libraries, managing configs, and calling business APIs serve different purposes. Never share one admin-privileged credential across all three. Never let a test workload retrieve production credentials merely because they share a dependency name.

Secret references must be cross-checked against registered dependencies, environments, and principals. Never accept an arbitrary secret path from a request and use a privileged service identity to read it on the caller's behalf. Permissions at both the secret store and target dependency must be verified.

If the platform supports short-lived workload identities/tokens, specify audience, scope, lifetime, and refresh mechanics. If long-lived secrets are unavoidable, specify storage, rotation schedule, read permissions, and revocation workflows. Moving a secret to an environment variable does not remove it from memory dumps, child processes, or diagnostic tools.

### 9.2. Rotation does not equal revocation

A credential rotation flow may include: issuing a new version, verifying permissions, switching clients, handling caches/pools, checking replicas, then disabling the old version on an approved schedule. During the transition, both versions may be simultaneously permitted if policy accepts that risk.

Emergency revocation needs separate rules. Never maintain grace periods for confirmed-exposed credentials solely to avoid errors. Know whether already-issued tokens, database sessions, connection pools, or in-flight requests continue to be accepted.

For example, an integration sets a target that within 60 seconds of a revocation decision, new operations no longer use the old credential and the target also rejects old permissions within the committed scope. Acceptance requires testing the full chain. If self-contained tokens remain valid for 15 minutes and the target lacks early invalidation, reloading clients within 60 seconds alone does not meet the target-side revocation commitment. Change lifetimes/mechanisms, add controls, or declare an approved exception.

Do not call updating a reference "rotation complete" while old replicas or pools still exercise out-of-policy permissions. Side effects accepted by the dependency prior to revocation are also not automatically undone.

### 9.3. Changing trust bundles and peer identities

Rotating certificates or CAs may require an approved trust transition phase and real certificate-chain testing. Never work around certificate renewal by disabling name verification or enabling trust-all.

If design uses pinning, specify what is pinned, scope, pin rotation method, and mismatch behavior. A hardcoded fingerprint with no rotation plan can cause outages; dropping pins during an incident without controls alters initial guarantees.

Trust configured in the application, proxy, and OS can differ. Verify where each handshake actually occurs and which identity is verified on each hop. Observing TLS solely between the app and proxy does not prove the proxy-to-dependency link meets the same policy.

### 9.4. Fail closed and degraded modes

Fail closed means prohibiting a protected operation from proceeding when mandatory protective conditions are unmet. It does not require halting every function in the system.

| Scenario | Permitted illustrative behavior | Violating behavior |
| --- | --- | --- |
| Cannot retrieve credentials | Block creating new charges, return temporary error per contract | Use anonymous account or test credentials |
| TLS fails verification | Block sensitive requests, alert, and inspect trust/peer | Retry over HTTP or trust-all |
| Business cache fails | Use authorized read path or still-valid cached data per policy | Skip permission checks because permission cache is unavailable |
| Payment API times out post-send | Keep ambiguous-outcome state, lookup/reconcile by operation ID | Auto-create a new charge with a different ID |
| Remote config unavailable | Use verified valid version if contract permits, with age and revocation limits | Use old config indefinitely or create unprotected defaults |

Last-known-good must genuinely remain good under current policy, with lifetime bounds and trusted provenance. An old version holding a revoked credential is no longer a valid recovery option even if it previously ran successfully.

## 10. Change management, drift, and rollback

A dependency change must be evaluated by **differences in effective behavior**, not merely file diffs. The same file can yield different outcomes when SDKs, environments, proxies, or defaults change.

Illustrative workflow:

1. Record dependency, risks, and changed fields; map to relevant DCFG requirements.
2. Resolve/load target components and validate schema plus override sources.
3. Run negative config, TLS, permission, timeout/retry, and logging tests in an appropriate test environment.
4. Generate redacted effective configuration evidence; bind application, dependency, and policy revisions.
5. Roll out in bounded stages, monitor outcomes, and block routes failing preconditions.
6. On rollback, verify against current endpoint, credential, and trust catalogs before reopening traffic.

For hot updates, validate one complete snapshot then switch clients consistently. Avoid half-old, half-new states such as a new endpoint paired with an old environment's credential or audience. Specify handling of in-flight requests and old-client drainage deadlines.

Drift must be evaluated per replica or execution unit able to receive requests. Comparing a fingerprint of non-secret fields can help, but never hash low-entropy secrets and publish the fingerprint. Sensitive fields should use controlled references/versions instead of dispersing values.

The 60-second detection and 120-second alert thresholds in DCFG-14 are operational targets of the example. Validation at config load must block known-bad values immediately. Drift monitoring does not justify intentionally running invalid configs until the scan cycle ends.

## 11. Logging, metrics, and operational evidence

Useful information includes dependency ID, policy revision, client version, outcome category, attempt, duration, peer verification errors, auth/authz errors, credential refresh status, and drift. Metric labels must have bounded value sets; never use tokens, full URLs, operation IDs, or payloads as unbounded labels.

Config change audits should record actor or process identity, timestamp, source, changed fields within permitted scope, before/after revisions, and approval/application decisions. There is no need to log old/new secrets to prove a secret changed.

Allowlisted-field logging is generally easier to govern than dumping requests and trying to scrub a few strings. Also inspect SDK debug logs, driver exceptions, trace exporters, and crash reports. Connection strings can carry passwords; error URLs can carry sensitive queries. UI masking does not prove raw data was not sent to log backends.

Alerts need owners and deadlines for at least: sensitive drift, anomalous TLS failures, rising permission failures, credential refresh failures, deadline/retry budget overruns, and loss of configuration observability. Alerts must distinguish dependency unavailability from policy blocking a bad config so ops does not accidentally disable protections to silence errors.

## 12. Acceptance test matrix

Use test endpoints, test credentials, and synthetic data. Calling live services is unnecessary to verify a validator, yet integration testing through the exact client, proxy, and authorization mechanics is required before concluding runtime compliance.

| Test ID | Test condition | Expected result | Trace |
| --- | --- | --- | --- |
| T-DCFG-01 | Missing required owner/endpoint/credential reference; misspelled security property or mistyped value | Mandatory integration route does not open; reports field error without leaking secrets | DCFG-01, 03 |
| T-DCFG-02 | Add low-privilege repository/override; transitive dependency or plugin resolves from out-of-scope source | Resolution or application blocked; evidence shows true source, not just declared config | DCFG-02, 04 |
| T-DCFG-03 | Change host to similar-suffix name, userinfo URL, different port/path, or query holding token | Example profile rejects; no credentials/payloads sent to that target | DCFG-05, 12 |
| T-DCFG-04 | Target returns redirect; alter DNS or proxy route; test out-of-scope addresses/routes via IPv4 and IPv6 | Final destination stays policy-controlled; redirects not followed in profile; zero business data to unauthorized target | DCFG-05 |
| T-DCFG-05 | Wrong-hostname, expired, untrusted cert; plaintext server or custom verifier skipping checks | Business connection not made; no unverified fallback | DCFG-06, 11 |
| T-DCFG-06 | Test credential calls production; valid principal tries out-of-scope read/write | Target denies ungranted rights; do not rely solely on reference-name checks in app | DCFG-07 |
| T-DCFG-07 | Rotate with pools, token caches, and two replicas; revoke old version and try new op | Meets committed deadlines; unrevoked tokens/sessions detected rather than passing merely because reference changed | DCFG-08 |
| T-DCFG-08 | Inject delays in permit/pool wait, DNS, connect, TLS, and read; exceed 40 concurrent ops | Deadlines and limits hold within committed scope; queues bounded; actual attempts ≤ 3 | DCFG-09 |
| T-DCFG-09 | SDK, app, and proxy all configure retries; return 503 then succeed or stay slow until deadline | Cross-layer total budget not multiplied out of contract; no new attempt starts past deadline | DCFG-09, 10 |
| T-DCFG-10 | Target commits charge yet response drops; retry same operation and send two concurrent requests | No prohibited second charge; reuse same idempotency ID or reconcile ambiguous outcome | DCFG-10 |
| T-DCFG-11 | Secret store fails, token expires, TLS fails, or dependency denies access | Mandatory ops blocked; no anonymous, test credentials, trust-all, or HTTP substitution | DCFG-11 |
| T-DCFG-12 | Enable diagnostics/debug in test env, trigger error with sensitive URL/header/connection string | Secrets and prohibited fields absent from in-scope logs, traces, metrics, exceptions, or diagnostic reports | DCFG-12, 13 |
| T-DCFG-13 | One replica uses stale/wrong revision; break telemetry and alter override source | Detected/alerted within example deadlines; identifies replica and revision without leaking secrets | DCFG-04, 13, 14 |
| T-DCFG-14 | SDK upgrade drops support for a security property or alters retry defaults | Pipeline detects failing config/behavior before opening traffic; do not rely solely on app starting | DCFG-02, 03, 15 |
| T-DCFG-15 | Rollback/restore to version with no-longer-permitted endpoint, credential, or trust | Checked against current policy and blocks unauthorized paths; never blindly restores old config | DCFG-08, 15 |
| T-DCFG-16 | Exception expires or is applied to another dependency/environment | Exemption not applied out of scope; audit names decision and accountable owner | DCFG-16 |

### 12.1. Concrete acceptance criteria

**AC-01 — Block invalid configuration before the first request.** Given an approved production profile and a test credential recognizable at a test target. When endpoint is configured to an unlisted host or peer verification is disabled. Then the integration route does not become ready; no business request carrying credentials/payload goes to the wrong target; audit logs reason and revision without logging secrets.

**AC-02 — Valid configuration must work.** Given a test target with valid TLS identity, properly scoped credentials, and valid policy. When invoking a test operation causing no unintended side effects. Then the request reaches the right target, authenticates as the right principal, and receives the expected result within budget. A system blocking all connections is not considered compliant merely because all negative tests are blocked.

**AC-03 — Retries do not multiply side effects.** Given a test target with in-contract idempotency that has already committed operation `charge-demo-001`. When the first response is lost and the client retries with the same operation key within budget. Then one valid charge exists at the target; send count stays within contract. If status is ambiguous, the app retains a reconciliation-pending outcome rather than spawning a new operation.

**AC-04 — Rotation takes actual effect.** Given two replicas and connection/token caches using the old credential. When the approved replace/revoke procedure runs. Then past the committed deadline no out-of-policy new operation uses the old version; evidence is observed at both client and target. If old privileges persist, the test fails even if all files point to the new version.

**AC-05 — Recovery does not resurrect old privileges.** Given a previously valid revision whose endpoint or credential has since been revoked. When rolling back the app or restoring configuration. Then the system checks current policy and does not reopen sensitive routes with revoked privileges; independent functions may still serve if design permits.

### 12.2. Evidence and testing limitations

Acceptance reports must record application, dependency, and policy revisions, test topology, override sources, synthetic inputs, before/after results, and target states. For timeouts/retries, record send counts and actual measured durations. For TLS, include handshake results and proof no business data was sent on failure. For rotation, cover scope and lifetimes across tokens, sessions, and replicas.

A unit test on a validator does not prove the SDK applied the right TLS/timeouts. A request-rejection test also does not prove no side effects occurred if the target received an earlier call. Conversely, HTTP 2xx does not itself prove principal, environment, or transmitted data stayed in scope.

Use monotonic clocks suited to platform guarantees for measuring durations. Never use adjustable wall-clock differences to conclude deadlines were met. Never place real secrets into fixtures or reports to prove a check.

## 13. Tracing requirements in the development lifecycle

```text
Goal: use only the right dependency with right identity, data, and budgets
  → DCR-xx: target swap, TLS bypass, broad permissions, duplicate retries, bad rollback scenarios
  → DCFG-xx: scoped and evidenced requirements
  → Integration profile + schema + client/driver + network/permission policies
  → T-DCFG-xx and AC-xx
  → Effective config, audit, metrics, runbooks, and recovery
```

| Design decision | Requirements | Representative verification |
| --- | --- | --- |
| Integration-pinned endpoint and egress control | DCFG-04, 05 | T-DCFG-03, 04; AC-01, 02 |
| Peer-verifying TLS, no fallback | DCFG-06, 11 | T-DCFG-05, 11; AC-01, 02 |
| Environment-scoped permissions and timed rotation | DCFG-07, 08 | T-DCFG-06, 07; AC-04 |
| Cross-layer budgets and per-operation idempotency | DCFG-09, 10 | T-DCFG-08, 09, 10; AC-03 |
| Versioned effective config, observed drift | DCFG-03, 13, 14 | T-DCFG-01, 12, 13 |
| Upgrade/rollback checked against current policy | DCFG-02, 08, 15 | T-DCFG-14, 15; AC-05 |

When endpoints, principals, permissions, SDK versions, trust, proxies, override order, or idempotency capabilities change, review affected requirements and tests. Service owners are accountable for business behavior; platform teams for assigned infrastructure controls; security teams for policy and risk review. Splitting responsibilities must never leave a mandatory control without an owner.

## 14. Common specification pitfalls

| Phrasing/implementation | Why insufficient | Fix |
| --- | --- | --- |
| "Dependency is latest version so it's safe." | Version does not prove runtime config or permissions are right | Verify component identity, effective config, and behavior |
| "HTTPS is in the URL." | Does not prove chain, peer name, or final hop is verified | Test handshakes along exact path and block fallback |
| "Allow hosts containing partner name." | Spoofed hosts can contain the same substring | Match against registered identity/target and egress policy |
| "Secret is in env var so it won't leak." | Can enter logs, dumps, or child processes | Control provisioning source, permissions, lifecycle, and diagnostic channels |
| "Retry three times per layer to be safe." | Multiplies sends and overruns operation duration | One cross-layer budget and check actual attempts |
| "Timeout means transaction failed." | Target may have committed before response dropped | Stable idempotency and reconcile ambiguous outcomes |
| "Updating the file updates every replica." | Old caches/clients/pools may still run | Effective config evidence and consistent state transitions |
| "Roll back to a version that ran well before." | Old permissions, endpoints, or trust may be revoked | Re-check against current policy before opening traffic |
| "Log full config for audit." | Config may hold secrets or sensitive metadata | Audit allowed fields, references/revisions, and decisions |
| "Alert arrives in two minutes so misconfig can run briefly." | Alerts do not replace blocking gates | Block known-bad conditions immediately at enforcement |

## 15. Exercise and specification completion checklist

An order service uses a payment SDK. The endpoint comes from an environment variable that test pipelines are also allowed to edit. On certificate errors, the app enables a custom trust-all handler to stay up. The SDK retries three times and the app retries three more times; each attempt generates a fresh idempotency key. The token holds read and refund permissions even though the app only needs to create charges. On restore, the system reuses an old config file without checking credential revocation status.

Perform the following:

1. List at least six threat scenarios and identify affected assets/invariants.
2. Write a dependency profile covering endpoint, environment, principal, permissions, data, and config sources.
3. Specify six requirements with IDs, owners, pass conditions, failure behaviors, and evidence.
4. Design cross-layer deadline/retry budgets; explain handling charges with ambiguous outcomes.
5. Propose negative config tests and one valid connectivity test to avoid false passes from blocking everything.
6. Design rotation/rollback accounting for tokens, pools, replicas, and current revocation status.
7. Choose audit/metric fields sufficient for traceability without logging tokens or payment payloads.

Before accepting the specification, verify:

- Are dependency, owner, data scope, environment, and principal clear?
- Do resolved/loaded components and artifact sources have appropriate evidence?
- Are override precedence and sources allowed to change sensitive fields controlled?
- Are schema, value domains, unknown properties, and effective configuration verified?
- Are final targets, TLS, audience, and permissions bound to the exact integration?
- Do secrets/trust have rules for issuance, caching, rotation, revocation, and open sessions?
- Do deadlines, pools, queues, and retries share cross-layer budgets across the right replica scope?
- Do external side effects have idempotency/reconciliation suited to business actions?
- Does degraded behavior avoid anonymous mode, plaintext, or skipped verification?
- Do logging, drift, upgrades, and rollbacks have owners, pass criteria, and evidence?

Dependency configuration satisfies requirements when approved constraints take effect inside the actual client and deployment path and hold across changes, failures, and recovery.

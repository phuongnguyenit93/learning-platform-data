# Handling Missing Security Configuration

## 1. Why is missing configuration a security incident?

In real-world systems, numerous protections rely on configuration: authentication requirements, authorization policies, token verification key sets, service-to-service TLS/mTLS, data encryption keys, network allowlists, audit logging policies, and operation limits. When configuration is **missing, empty, wrong-typed, expired, or fails to load**, the program must decide whether to continue serving. That decision can turn an ordinary deployment mistake into a severe vulnerability.

The **fail secure** principle requires that **failures never turn an unpermitted action into a permitted one**. For example, when JWT signature verification keys fail to load, the API must not disable token verification to keep serving requests; when authorization policies are missing, it must never assume callers have access to all resources.

The lesson **"Handling Missing Security Configuration"** belongs to the **Fail secure** chapter of module SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES. It applies **secure defaults, least privilege, defense in depth, trust boundary protection, and attack surface reduction** to pre-deployment architectural decisions.

After studying this lesson, readers can:

1. Recognize missing/broken configuration patterns and unintentional privilege-opening paths.
2. Distinguish mandatory security configuration from settings eligible for approved secure defaults.
3. Design configuration validation at startup, on live reload, and when dependencies are unavailable.
4. Evaluate retaining the *last known good* configuration, key revocation, and partial updates.
5. Test to prove configuration errors cause zero data leaks or unauthorized actions.

**End-to-end scenario:** a multi-tenant order management API requires users to log in, view only authorized orders, and restrict refunds to authorized staff. A new deployment forgets to configure the authorization policy. If the code defaults to "allow all," any user can view or modify out-of-scope orders. Proper design blocks the affected flow and emits a diagnosable error.

## 2. Classifying missing and invalid configuration

Presence of a configuration field does not guarantee validity. The cases below must be distinguished because root causes and recovery steps differ.

| State | Example | What to check |
| --- | --- | --- |
| **Missing** – absent field | `authorization_default` omitted | Is the field mandatory; is a secure default approved? |
| **Empty** – blank value | `jwt_issuer` is an empty string | Does the value meet minimum constraints? |
| **Invalid type** – wrong type | `auth_required` set to string `"maybe"` | Does the parser reject bad types rather than coercing implicitly? |
| **Unsupported** – unknown value | `authorization_default` set to `"unknown"` | Does the evaluator reject rather than taking an allow branch? |
| **Contradictory** – conflicting settings | Refund API has `auth_required` set to `false` | Are cross-field security invariants checked? |
| **Partial** – incomplete load | New policy missing tenant condition | Is activating an incomplete configuration blocked? |
| **Unavailable** – source failure | Secret manager times out | Are dependent features blocked without skipping checks? |
| **Expired or revoked** – invalidated | Token verification key has been revoked | Is caching disallowed for revoked items? |
| **Incompatible** – version skew | Old PEP cannot understand new policy | Are version and compatibility verified? |
| **Untrusted source** – suspect origin | Client header self-asserting `"internal"` | Are origin authentication and integrity checks enforced? |

**No configuration** differs from **explicitly setting `"false"`**; yet even when boolean `false` is type-valid, an endpoint mandating authentication must reject that value. Verification does not stop at syntax: it must validate the **security semantics of configuration**.

### Three foundational rules

- **Deny by default:** without explicit allowing proof, never execute protected operations.
- **Validate before use:** parse, validate schema, verify origin, integrity, and invariants before applying.
- **Fail locally when possible:** block the scope dependent on broken configuration; independent features under approved public policies may continue if safely isolated.

The last rule does not mean "every config error crashes the entire system." The goal is pinpointing exactly which assets and flows just lost their protection mechanisms.

## 3. From security invariants to a mandatory configuration inventory

Before listing environment variables, the design team must state **invariants that must never break**:

- Never return order data to callers lacking verified identity and matching permissions on that order and tenant.
- Never invoke refund processing without authenticating the caller, authorizing the action, and validating business constraints.
- Never accept tokens or webhooks when source, signature, and mandatory claims cannot be verified.
- Never write sensitive data unencrypted merely because a key is missing.
- Never establish connections across TLS-required boundaries by disabling certificate verification.
- Never enable admin or debug interfaces without configured access controls.

For each invariant, map which component needs configuration, how it is verified, and the consequence if absent:

| Configuration | Dependent feature | When unverifiable | Proof needed before re-enabling |
| --- | --- | --- | --- |
| JWT issuer, audience, keys, and algorithms | Order API requiring auth | Reject protected requests; never "soft-verify" | Valid and invalid tokens handled accurately |
| Authorization rules by role, tenant, ownership | View/edit orders | Deny access when policy or attributes are missing | Valid, cross-tenant, and missing-rule tests |
| Webhook verification keys | Receiving payment events | Never alter state on unverified events | Bad, valid, and replayed signature tests |
| Encryption keys and algorithm policy | Writing sensitive PII | Never write plaintext; fail affected feature | Key, encryption, and decryption verification |
| Trust store, mandatory mTLS mode | Internal service communication | Never downgrade to unverified connections | Valid, invalid, and expired certificate tests |
| Network allowlist for admin UI | Production administration | Never expand to all sources | Permitted and unauthorized path tests |
| Mandatory rate limits | Abuse-prone endpoints | Approved safe degradation or halt route | Exceeded-limit and dependency-error tests |
| Non-sensitive UI settings | Labels and display formatting | May use presentation defaults | Zero impact on permissions or data |

**Invariants outweigh field values.** A config file can pass schema parsing and still be dangerous: e.g., declaring `auth_required` as `false` on a refund route. Therefore, mandatory checks cover **cross-field, endpoint, boundary, and business relationships**.

## 4. Configuration lifecycle and trust boundaries

Configuration travels across many systems: code repositories, approval workflows, CI/CD, deployment tools, environment variables, secret stores, policy stores, and applications. Each handoff can carry bad or tampered values.

~~~mermaid
flowchart TD
    A[Approved config change] --> B[CI: validate schema and invariants]
    B --> C[Distribute versioned config bundle]
    D[Secret/key store] --> E[Config loader]
    C --> E
    E --> F{Origin, schema, policy, and keys valid?}
    F -->|Yes| G[Complete config snapshot]
    F -->|No| H[Block activation and emit alert]
    G --> I[API/PEP: govern business actions]
    H --> J[Monitor and recover]
~~~

Key boundaries to watch:

1. **Issuer → runtime:** only authorized humans or workloads may edit/distribute config; version and integrity must be verifiable.
2. **Runtime → secret store:** workloads hold least privilege strictly for their purpose; never leak raw secrets into logs or error reports.
3. **Client → API:** untrusted client-supplied attributes must never substitute for authorization configuration; e.g., a `"tenant_id"` header never decides ownership alone.
4. **API → downstream services:** mTLS, workload identity, and resource checks must persist even if the gateway is misconfigured.

TLS protects transport yet does not prove a policy value is semantically sound. Validate **origin**, **content**, **version**, and **enforcement capability**. An unguarded admin endpoint that modifies policies is also an attack surface that must be eliminated or strictly locked down.

## 5. Validating configuration immediately at startup

For components needing security config to serve safely, startup should follow:

1. **Load:** fetch config from intended sources and verify provenance or integrity per architecture.
2. **Strict parse:** reject missing fields, empty values, wrong types, unknown enums, and duplicate keys if the parser permits ambiguity.
3. **Schema validation:** verify required fields and types.
4. **Cross-field / invariant validation:** e.g., default authorization must be deny; refund endpoints always require authn and authz; tenant isolation cannot be disabled.
5. **Resolve dependencies:** verify keys, trust stores, policy bundles, and essential attribute sources within finite timeouts.
6. **Publish atomic snapshot:** activate the fully validated configuration only once complete; never expose fields piecemeal mid-load.
7. **Readiness:** report ready for relevant traffic only once all checks pass.

**Liveness** answers whether the process is alive; **readiness** answers whether it is safe to receive traffic. A process lacking valid security configuration may stay alive to receive a corrected config, yet **must never report ready for routes lacking protection mechanisms**. Depending on the platform, fail startup explicitly or stay not-ready; the universal rule is never accepting sensitive operations while unsafe.

### Example: validating an illustrative config

~~~yaml
# Illustrative schema for this lesson; not tied to a specific framework.
security:
  authentication:
    required: true
    issuer: https://id.example.invalid
    audience: orders-api
    verification_key_ref: secret://orders/jwt-verification-key
    accepted_algorithms:
      - RS256
  authorization:
    default_decision: deny
    require_tenant_match: true
    policy_bundle_ref: policy://orders/release-42
  transport:
    tls_required: true
~~~

Having a key reference does not mean a valid key can be read. Issuer URLs and algorithms must belong to an approved trusted set, never driven purely by client inputs. The config above illustrates constraints; real logic must be verified via platform mechanisms.

## 6. Writing a "validate before use" config loader

The Python pseudocode below focuses on type checks, mandatory fields, and invariants. Secret resolution, readiness updates, and snapshot publication are integration points for real implementation.

~~~python
from dataclasses import dataclass
from typing import Mapping


class SecurityConfigError(Exception):
    pass


@dataclass(frozen=True)
class SecurityConfig:
    auth_required: bool
    default_decision: str
    require_tenant_match: bool
    verification_key_ref: str


def required_nonempty_string(raw: Mapping, name: str) -> str:
    value = raw.get(name)
    if not isinstance(value, str) or not value.strip():
        raise SecurityConfigError(f"{name}: missing or invalid")
    return value.strip()


def required_boolean(raw: Mapping, name: str) -> bool:
    value = raw.get(name)
    # bool("false") in Python is True; never coerce implicitly.
    if type(value) is not bool:
        raise SecurityConfigError(f"{name}: expected boolean")
    return value


def parse_security_config(raw: Mapping) -> SecurityConfig:
    if not isinstance(raw, Mapping):
        raise SecurityConfigError("security config must be mapping")

    authn = raw.get("authentication")
    authz = raw.get("authorization")
    transport = raw.get("transport")
    if not all(isinstance(group, Mapping) for group in
               (authn, authz, transport)):
        raise SecurityConfigError("security groups missing or invalid")

    auth = required_boolean(authn, "required")
    decision = required_nonempty_string(authz, "default_decision")
    tenant = required_boolean(authz, "require_tenant_match")
    key_ref = required_nonempty_string(authn, "verification_key_ref")
    tls = required_boolean(transport, "tls_required")

    if auth is not True or tenant is not True or decision != "deny":
        raise SecurityConfigError("security invariants not satisfied")
    if tls is not True:
        raise SecurityConfigError("TLS is required")
    if not key_ref.startswith("secret://"):
        raise SecurityConfigError("expected secret reference")

    return SecurityConfig(auth, decision, tenant, key_ref)


def boot_service(raw, secret_provider):
    try:
        cfg = parse_security_config(raw["security"])
        key = secret_provider.resolve(cfg.verification_key_ref)
        if not secret_provider.is_usable(key):
            raise SecurityConfigError("verification key unavailable")
        publish_immutable_security_snapshot(cfg, key)
        set_readiness(True)
    except (KeyError, SecurityConfigError, TimeoutError, ConnectionError):
        set_readiness(False)
        report_config_failure_without_secrets()
        # Reject protected requests while in this state.
~~~

This example shows **never substituting missing fields with `"allow"` or `false`**. Type validation is only the first step: token validity, issuer/audience, algorithm allowlists, authorization policies, and key states must still be enforced in live request paths. If environment variables supply strings, parse strictly against an allowed value set and then re-verify invariants; never apply arbitrary truthy casting.

## 7. Dynamic updates: never activate half a configuration

During live configuration reloads, distinguish **receiving a candidate config** from **activating it**. Loading fields one by one can let new policies and old logic coexist: one component exposes a new route before the policy engine knows about it, or a new signing key activates before verifiers receive the public key.

Safe workflow:

1. Receive **versioned** configuration from a trusted source.
2. Parse and validate the new bundle **in isolation** from the active serving snapshot.
3. Verify schema, invariants, compatibility, and essential dependencies.
4. Only when every check passes, **swap the snapshot atomically** so each request sees one consistent version.
5. If the new bundle fails, refuse activation and log the reason. Retain the old snapshot or block features depending on the old snapshot's remaining validity.

~~~mermaid
stateDiagram-v2
    [*] --> NotReady
    NotReady --> Active: Initial config valid
    NotReady --> NotReady: Missing or invalid config
    Active --> Validating: Update received
    Validating --> Active: New bundle valid, atomic swap
    Validating --> Degraded: New bundle invalid
    Degraded --> Active: Prior bundle still trusted and valid
    Degraded --> Restricted: Prior bundle expired or revoked
    Restricted --> Active: Valid config restored
~~~

**Last known good (LKG)** may be kept only while the old snapshot remains **trusted, unexpired, code-compatible, and unrevoked**. Never reuse an old policy indefinitely merely because it passed validation earlier. For instance, if a key was just revoked due to compromise, an old snapshot holding that key must be purged from verification paths; caching never restores validity to a revoked key.

Across multiple replicas, design synchronized rollouts, policy versioning, cross-version compatibility, and drift detection. Avoid windows where requests hit replicas holding broader privileges than current policy allows.

## 8. Unintentional privilege-opening patterns to eliminate

Code like the following undermines fail secure:

~~~python
# WRONG: missing policy defaults permission to "allow".
decision = config.get("authorization_default", "allow")

# WRONG: no deny rule found -> grant permission.
if action not in denied_actions:
    perform_sensitive_action()

# WRONG: missing trust store disables certificate verification.
tls_verify = bool(config.get("ca_bundle"))

# WRONG: policy load error lets execution proceed.
try:
    check_authorization()
except ConfigLoadError:
    pass
perform_refund()
~~~

The issue extends beyond `except` clauses. **Whenever a security control lacks the prerequisites for a trustworthy decision, the protected operation must stop.** Emit failures to monitoring channels; never lower protections to satisfy functional traffic.

| Anti-pattern | Risk when config is missing | Required change |
| --- | --- | --- |
| Default `allow` on policies | New APIs or unloaded policies become public | Default deny; `Permit` must be explicit |
| Absent `auth_required` treated as `false` | Disables authentication unapproved | Mandatory field plus invariant check |
| Empty network allowlist becomes `0.0.0.0/0` | Admin UI opens to the entire network | Keep ingress closed when allowlist is absent |
| Missing trust store disables TLS verification | Vulnerable to partner impersonation | Refuse connections when destination is unverifiable |
| Missing encryption key writes plaintext | Sensitive data exposed in storage | Reject write or route to an approved alternative protection flow |
| Missing CORS config falls back to wildcard | Untrusted origins read data via browser unexpectedly | Allow only approved origins; API authz remains mandatory |
| Parser skips unknown rules | New policy executes missing constraints | Validate version and semantics before activation |
| Missing debug flag enables debug mode | Exposes technical endpoints and verbose errors | Production debug off by default and always access-controlled |
| Uses sample credentials on secret manager failure | Unintended access or shared secret usage | Never ship sample credentials in production; restore valid secrets |

**CORS is not an authorization mechanism.** Even a strict CORS policy never replaces API identity and permission checks; non-browser clients must still be safely handled. Likewise, gateway protections must be backed by business-service checks and least-privilege data permissions.

### Distinguishing "halting an operation" from HTTP status codes

"Denying the operation" is a **security decision**; HTTP status codes are **how status is communicated**. Examples:

- Missing valid identity typically returns `401`.
- Valid identity lacking permission typically returns `403`; `404` may be used per policy to avoid revealing resource existence.
- Temporarily unavailable authorization service or mandatory security config typically returns `503` for affected features.

In all three cases, **no unauthorized operation executes**. Never collapse every error into "user lacks permission" in observability tools; operations must distinguish misconfiguration from legitimate denials.

## 9. Missing secrets, key rotation, and revocation

A secret reference and the actual secret are distinct. A properly formatted key reference can still point to an unreadable, wrong-purpose, expired, or revoked key.

| Scenario | Required behavior |
| --- | --- |
| Missing key reference | Do not start features needing the key |
| Key reference present yet read access denied | Do not escalate workload privileges; investigate permissions and source config |
| Secret manager times out | Use pre-loaded key only if policy allows and it remains valid; otherwise block dependent features |
| Key has wrong algorithm or purpose | Do not use; emit configuration alert |
| Key expired or revoked | Never treat cached copies as valid proof to continue |
| Key rotation in progress | Honor transition windows and approved allowed-key lists |

Never put raw keys, tokens, passwords, or sensitive identifiers into logs, API responses, or error messages. Log error codes, dependency categories, config versions, correlation IDs, and minimal operational metadata; restrict detailed recovery info to authorized personnel.

If an API loses the decryption key for customer records, it must never return raw ciphertext for clients to "handle themselves" or write new records bypassing encryption. Deny sensitive-data features while optionally keeping completely isolated public content routes running.

**Defense in depth:** scope secret store access per workload; restrict DB privileges; enforce API access checks; govern keys and policies via independent workflows. If one component is misconfigured, remaining layers still limit damage.

## 10. Controlled degradation and recovery procedures

A secure system still needs availability, yet *degraded modes* must be decided **before incidents occur**. Separate operations that can safely continue from operations missing essential protections.

| Feature | Security dependency | When config fails | Expected outcome |
| --- | --- | --- | --- |
| Public catalog | Explicit public policy, public data only | Order policy disconnects; catalog isolated | May serve approved public data |
| Read private orders | Authn, ownership and tenant policy | Missing policy or attribute source | Return no orders |
| Refunds | Authn, authz, limits, and order state checks | Missing mandatory config | Issue zero refund commands |
| Payment webhooks | Origin, signature, and business rule checks | Missing verification key | Make zero payment state updates |
| Write sensitive data | Keys, algorithms, encryption policy | Key unusable | Write zero plaintext |
| Status page | Separate public or admin policy | Config error in other features | May publish approved status info |

An approved degraded mode must clearly specify: **which features**, **which data**, **which authorization checks remain active**, **time limits**, **incident logging**, and **conditions to return to normal**. Never use a global switch like `"DISABLE_SECURITY=true"` to fix incidents.

### Suggested incident playbook

1. **Detect:** validation or readiness alerts fire; identify config version and affected routes.
2. **Isolate:** ensure unsafe instances stop receiving protected traffic; pause sensitive operations if needed.
3. **Diagnose:** inspect schema, values, secret sources, policies, read permissions, and compatibility with running code.
4. **Recover:** deploy a valid fix or roll back to an allowed snapshot; never revert to revoked keys.
5. **Verify:** enable readiness only after validation; run authorized and unauthorized checks and verify actual data/transactions.
6. **Review:** document root cause, changes, approvers, and recurrence prevention.

Rollbacks are not automatically safe: they can reintroduce revoked configurations or revert vulnerability fixes. Rollback eligibility must rely on **current security validity**, not merely whether a bundle once worked.

## 11. Observability and alerting for broken security config

When misconfigurations are masked behind "Access denied," operations struggles to tell attacks, permission denials, and unloaded policies apart. Classify failures internally:

| Signal | Question it helps answer | Security notes |
| --- | --- | --- |
| `security_config_validation_failed` | Which field was missing, mistyped, or violated invariants? | Log only field names and error codes, never secret values |
| `security_config_version` | Which version is running and is there drift? | Restrict read access to sensitive metadata |
| `secret_resolution_failed` | Permission error, timeout, or missing secret? | Never log raw tokens or keys |
| `security_readiness` | Which instances fail conditions for serving traffic? | Never report ready before checks complete |
| `policy_bundle_load_failed` | Did policies load completely and compatibly? | Never return policy internals to clients |
| `config_reload_rejected` | Was an invalid update or disallowed rollback attempted? | Maintain appropriate immutable audit trails |
| `rejected_sensitive_operations` | How many actions were blocked due to broken config? | Separate from policy `Deny` counts |
| `dependency_latency / timeout` | Are config sources slow or degraded? | Alert according to service needs |

An event log can include timestamp, service, route class, config version, failure code, correlation ID, latency, and readiness status. This suffices for operational triage without printing secret contents.

**Minimalist client responses** like "Unable to process request right now" prevent leaking key names, secret paths, policy structures, or stack traces. Technical details belong solely in authorized internal channels.

## 12. Testing missing configuration: verify real effects, not just HTTP codes

Testing must cover startup, live reloads, dependency outages, version mismatches, and actual execution effects. For a refund API, HTTP `503` proves nothing if a refund job entered the queue before the error surfaced.

| ID | Scenario | Passing criteria |
| --- | --- | --- |
| T01 | Missing `authorization_default` | No default allow; protected API accepts no unauthorized requests |
| T02 | `authorization_default` set to `allow` | Validator rejects invariant-violating configuration |
| T03 | Missing JWT key reference | Unverified tokens rejected; readiness reflects unsafe state |
| T04 | Secret manager times out | Auth not skipped; finite timeout and operational signal emitted |
| T05 | `auth_required` has wrong type/value | Parser refuses to pass or coerce to weaker state |
| T06 | Missing tenant-check configuration | Never returns another tenant's resources |
| T07 | New policy bundle only partially loaded | Partial snapshot never activated |
| T08 | New policy has incompatible schema version | Incompatible version rejected; sensitive rules never dropped |
| T09 | Missing TLS trust store | Never falls back to unverified connections |
| T10 | Missing encryption key on sensitive write | Zero plaintext data written |
| T11 | Config reload corrupted | Retain prior bundle **only if** trusted and valid; otherwise block |
| T12 | Key in old snapshot was revoked | Old key no longer accepted |
| T13 | Valid new policy | Atomic activation; no request sees a mix of two versions |
| T14 | New protected route added without rule | Permission denied by default |
| T15 | Debug flag absent in production | No public debug endpoints exposed |
| T16 | One replica lacks configuration | Replica stays not-ready, receives zero sensitive traffic |
| T17 | Public catalog isolated during order policy disconnect | Only approved public data stays served |
| T18 | Post-incident recovery | Readiness resumes when valid; valid permissions work while invalid remain blocked |

Verify **DB state**, **queue events**, **partner calls**, and **returned payloads**, rather than relying solely on HTTP status. Where applicable, run config-reload tests concurrently with live requests to test atomicity and race conditions.

## 13. Practice exercise: missing config during order API deployment

### Context

A system includes a gateway, order API, payment service, and multi-tenant database. Users view orders; staff hold refund permissions. A new release simultaneously hits five faults:

1. One replica lacks `AUTH_REQUIRED`.
2. A new authorization bundle arrives missing tenant conditions due to network drops.
3. The webhook key reference changed, yet secret manager fails to return the key.
4. The debug flag receives a value outside the accepted set.
5. Remaining replicas still run an old snapshot containing a recently revoked key.

Operations proposes "temporarily granting broad permissions to keep the service up." Evaluate this choice against security invariants and design a verifiable alternative.

### Tasks

1. **Diagram data flows and trust boundaries** across client, gateway, API, policy provider, secret manager, DB, and payment service.
2. **List mandatory configs** per operation; distinguish missing, invalid, partial, unavailable, and revoked states.
3. **Define startup validation** covering parsing, schema checks, invariant checks, secret resolution, and readiness criteria.
4. **Design atomic reloads and LKG policy:** state when an old snapshot may stay active and when blocking is mandatory, especially for revoked keys.
5. **Design a degradation plan:** which public routes may continue; what order reads and refunds must do when controls are missing.
6. **Reduce attack surface:** govern debug flags, config-edit endpoints, CI/CD permissions, and secret read permissions.
7. **Write at least six test cases**, covering valid requests, cross-tenant attempts, missing auth config, partial policy, secret timeout, and revoked keys.
8. **Write an Architecture Decision Record (ADR)** with trade-offs, residual risks, accountable owners, telemetry, and acceptance criteria.

### Condensed ADR sample

~~~text
ADR-SEC-CONFIG-01: Security configuration as a prerequisite for serving
Context:
  Order API depends on authn, authz, tenant policy, and verification keys.
Decision:
  Validate schema and invariants prior to readiness.
  Execute zero protected operations when mandatory config is missing.
  Reload via atomic snapshots.
  Last known good applies only while the old bundle remains trusted and valid.
  Isolated public routes serve strictly under approved public policies.
Trade-off:
  Reduced availability and elevated 503 errors during config failures.
Residual risks:
  Replica drift, snapshot invalidation lag, validator logic bugs.
Evidence:
  Startup/reload/timeout/revoked tests;
  DB data and refund commands show zero unauthorized changes.
Acceptance criteria:
  Zero unauthorized actions execute when config is missing.
  Observability, alerting, and recovery perform as designed.
~~~

**Passing criteria:** submissions must prove the system refuses sensitive actions until config is validated, never reuses invalidated keys/policies to "save" availability, and keeps valid flows running when configuration is healthy.

## 14. Pre-deployment review checklist

- [ ] Defined security invariants and mandatory configurations for every API/feature.
- [ ] Rules exist for missing, empty, mistyped, unknown, conflicting, or untrusted configurations.
- [ ] Never defaults to allow, disables auth, skips TLS verification, or writes unencrypted data on missing config.
- [ ] Parsing, schema validation, cross-field checks, and secret/policy validity checks are enforced.
- [ ] Readiness accurately reflects safe state before accepting relevant traffic.
- [ ] Reloads are atomic; partial configurations never activate.
- [ ] LKG enforces lifetime limits and revocation rules; revoked keys are never used.
- [ ] Workload accounts and config editors follow least privilege with audited changes.
- [ ] No unguarded debug endpoints or unconditional security-bypass switches exist.
- [ ] Explicit degradation exists solely for genuinely independent public routes.
- [ ] Tested missing/invalid/partial/timeout/revoked/recovery cases alongside business-effect checks.
- [ ] Logs, alerts, recovery procedures, accountable owners, and an approved ADR are in place.

## 15. Self-check questions

1. Why is an absent `authorization_default` dangerous when code uses an `"allow"` fallback?
2. An `auth_required` field is explicitly `false` with the right boolean type. May the system run the refund endpoint? Why?
3. How does schema validation differ from security invariant checking? Give one example of each.
4. When secret manager disconnects for 30 seconds, which conditions must hold before reusing a pre-loaded key?
5. Why can updating policy fields one by one create a half-old, half-new state? What do atomic snapshots solve?
6. A replica lacks JWT configuration yet still reports healthy readiness: what can happen when the gateway routes traffic to it?
7. Why is HTTP `503` insufficient proof that a refund API failed secure?
8. When may a public catalog keep running even if order policies lose connectivity?

**Remember:** Missing security configuration is a state that must be designed upfront. Verify provenance, content, invariants, and validity before use; activate only complete snapshots; never run sensitive operations lacking protection proof. Visibility, controlled degradation, and tested recovery are integral parts of secure design.

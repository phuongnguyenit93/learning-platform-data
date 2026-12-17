# Testing Default Configurations in Secure Design

## 1. Why Test Default Configurations?

In the **Secure defaults** chapter, the central idea is: **a freshly installed or incompletely configured system must start in a reasonably protective state**. Operators should not be forced to know and manually enable dozens of security flags just to avoid basic risks.

For example, when deploying a new API, expected default states might include:

- Sensitive APIs require authentication and permission checks from the outset.
- Service accounts hold only needed permissions, not administrator rights by default.
- Public debug and admin interfaces remain disabled unless explicitly configured, protected, and approved.
- Buckets holding reports or user data disallow public access.
- Failures reading security configuration never switch the system into an allow-all mode.

**Default configuration testing** verifies the actual behavior and configuration of a system when values are unspecified, partially specified, invalid, or altered across deployments and upgrades. Its goal is proving those defaults enforce **secure by default**, **least privilege**, **fail securely**, and **defense in depth** within the defined scope.

This differs from merely opening `config.yml` and seeing `debug: false`: environments, environment variables, deploy charts, CLI flags, remote config, and hardcoded values can override one another. What matters is the **final effective value** and **observed runtime behavior**.

## 2. Distinguishing Defaults, Required Config, and Effective Config

| Concept | Meaning | Example | Must Test |
|---|---|---|---|
| **Default value** | Value used when no explicit config is supplied | `DEBUG=false` | Run with `DEBUG` omitted |
| **Required configuration** | Value that must be supplied; missing must fail safely | Auth signing key or secret-store address in production | Missing/invalid must halt or deny sensitive actions |
| **Effective configuration** | Final value after applying configuration layers and precedence | Env var overrides config file | Inspect live state and test running behavior |
| **Secure baseline** | Approved security config requirements for a service type and environment | No public object storage, debug off, least-privilege accounts | Compare against approved baseline |
| **Explicit opt-in** | Enabling a risky feature requires deliberate choice and protective conditions | Allow admin tool on internal network | Does not auto-enable; when enabled, still enforces auth, authorization, and network limits |

**"No default value" is sometimes the safe design.** For a token-signing secret, generating a weak secret or falling back to a fixed string just to "keep running" is dangerous. The right choice is usually **refusing to start features depending on that secret until valid config is supplied**. Conversely, for non-essential features like debug UIs, a safe default can be `false`.

A strict security value is not automatically safe in every context. For example, appropriate rate limits for a public API differ from an internal job; TLS and network policies must reflect real data flows and **trust boundaries**. Test suites must therefore align with the specific system's requirements.

## 3. From Security Principles to Acceptance Criteria

Principles from **Secure Design Principles** must translate into observable requirements:

| Principle | Verifiable Requirement | Example Evidence |
|---|---|---|
| **Secure by default** | Fresh installs do not enable risky interfaces, rights, or features without explicit authorization | Fresh-deploy tests, endpoint, permission, and storage-policy checks |
| **Least privilege** | Default identities lack read/write/admin rights beyond minimal scope | Inspect IAM/RBAC and test over-privileged actions |
| **Fail securely** | Missing or invalid auth/authorization config never bypasses checks | Config failure tests, verify responses and startup events |
| **Defense in depth** | Misconfiguring one safeguard does not open a direct path to sensitive data | Test API access, network paths, and data-layer grants |
| **Minimize attack surface** | Unneeded admin UIs, debug endpoints, ports, and integrations are not exposed by default | Inspect routes, listening ports, network policies, and connectivity |

Note: **enabling authentication does not mean authorization is right**. For instance, any user with a valid token could read another tenant's data if the app omits per-resource checks. Secure-default tests must exercise unauthorized access behavior, not just inspect one config variable.

## 4. Map Scope and Config Sources Before Writing Tests

First, inventory every configuration source affecting default state:

```mermaid
flowchart TD
    A["Defaults in code or packages"] --> F["Effective configuration"]
    B["Config files and environment profiles"] --> F
    C["Env vars / secret mounts"] --> F
    D["Startup flags / deploy charts"] --> F
    E["Control-plane policies and configs"] --> F
    F --> G["Application decisions and behavior"]
    G --> H["Tests from user and attacker perspectives"]
    G --> I["Verify permissions, network, storage, and audits"]
```

Precedence across sources is a **convention of each application or framework**—never guess. When writing tests, document which source takes precedence and how overrides are detected. A file stating `ADMIN_ENABLED=false` means nothing if the runtime value is `true`.

Minimum areas to review:

1. **Authentication and authorization:** rejection of unauthenticated/unauthorized calls; initial states of accounts and roles.
2. **Endpoints and network surface:** ports, listening interfaces, debug routes, health/metrics, admin pages, internal API docs.
3. **Data and resources:** object storage public access, DB read/write privileges, tenant scoping, backups.
4. **Transport and secrets:** TLS on protected flows, secret management policies, no sample passwords in production.
5. **Browsers and web UI:** sensitive cookies, CORS, resource-sharing policies, error response contents.
6. **Logging and monitoring:** no tokens/secrets in logs; audit trails for denied actions; drift detection.
7. **Lifecycle:** fresh install, restart, upgrade, rollback, replica scaling, and new environment provisioning.

## 5. Scenario Matrix That Must Be Tested

Testing only with a complete, valid config file misses the bugs most common at install and runtime. Build a matrix covering at least:

| Code | Scenario | Trigger | Safe Expectation |
|---|---|---|---|
| D01 | **Fresh install, uncustomized** | Deploy artifact into clean environment with only mandatory config | Interfaces, rights, storage, logging match safe baseline |
| D02 | **Missing optional flags** | Omit `DEBUG`, `ADMIN_ENABLED`, `PUBLIC_ACCESS` entirely | Safe defaults apply; dangerous features stay off |
| D03 | **Missing mandatory security config** | Omit required secret/identity/policy config | Dependent feature refuses to initialize or app won't start; checks never skipped |
| D04 | **Invalid values** | Pass `AUTH_REQUIRED=maybe`, bad policy name, malformed config | Reject config with clear error; never coerce arbitrarily to allow |
| D05 | **Empty or null values** | Pass `""`, `null`, whitespace strings in supported sources | Handled deterministically; never shifts to broad permissions |
| D06 | **Config overrides** | Safe config file overridden by conflicting env var or deploy param | Detect effective value; prohibited rules still enforced |
| D07 | **Cross-environment** | Promote from local/test to production | Dev settings never leak into production; production rules enforced |
| D08 | **Restart and scaling** | Restart pod/process, scale up replicas | Every instance enforces identical baseline and denial behavior |
| D09 | **Version upgrades** | Upgrade from old version with legacy or partial configs | Post-upgrade values and behavior comply; default shifts identified |
| D10 | **Rollback** | Revert to prior version under new config state | No broader access paths emerge; if unsafe, block rollback with clear handling |
| D11 | **Dependency outages** | Policy service, secret store, or remote config times out | Sensitive actions denied or component stops safely |
| D12 | **Opt-in features** | Intentionally enable admin UI / data sharing | Auth, authorization, network, and audit layers still apply |
| D13 | **Unintended changes** | Apply a bad config via pipeline or manual ops action | Guardrails detect, block, or alert per policy |

Cases D03 and D11 can reduce availability. That trade-off is often acceptable if continuing would allow unauthorized access. Distinguish **halting sensitive capabilities** from **crashing harmless functionality**: safe public operations can remain available when that grants no extra privileges.

## 6. Default Configuration Testing Process

### Step 1 — Define the Baseline with Specific Requirements

Never write a test requirement as "config must be secure." Specify concrete behaviors, scopes, and acceptance criteria:

| ID | Example Requirement | Observable Outcome |
|---|---|---|
| SD-01 | `/admin/*` API defaults to inaccessible for regular or anonymous users | Admin operations cannot execute; admin routes do not open publicly |
| SD-02 | `/invoices/{id}` checks permission on every invoice | Tenant A user cannot read Tenant B invoice even knowing its ID |
| SD-03 | Missing auth-service config never becomes "bypass auth" | App refuses to start or blocks sensitive requests |
| SD-04 | Debug features are off in production config | No stack traces, debug UIs, or debug privileges exposed |
| SD-05 | Report object storage defaults to private | Unauthorized callers, including anonymous requests, cannot download objects |
| SD-06 | Worker identity holds only task-needed permissions | Cross-tenant reads and out-of-scope bucket writes are denied |

Tie requirements to the target environment. For example, "no public buckets" must be verified against the **actual bucket the application uses**, including buckets created by automated provisioning tools.

### Step 2 — Prepare a Reproducible Test Environment

Use a test environment rebuilt from the same artifacts or declarative infrastructure to observe true defaults. Record:

- Application version, image, and configuration library.
- Environment profile, intentionally supplied variables, and omitted config sources.
- Manifest/chart versions, policies, secret mounts, and permission models used.
- Test accounts per role: anonymous, regular user, valid admin, scoped service account.
- Side-effect verification method: whether jobs were queued, data returned, objects written, or audit events emitted.

Use synthetic test data and isolated accounts. If a test causes the app to refuse startup, that can be a **PASS for fail-secure requirements**; record both exit codes and secret-free error messages.

### Step 3 — Verify Both Effective Config and Live Behavior

Use two complementary checks:

1. **Configuration check:** inspect effective config values, policy files, IAM, network, storage, and selected env vars. Avoid printing secrets into test artifacts.
2. **Behavioral check:** issue requests across roles/conditions; verify unauthorized access fails with zero side effects while valid flows succeed.

For instance, with `ADMIN_ENABLED=false`, reading the env var is not enough. Probe whether admin routes genuinely reject calls, stay unreachable publicly, and lack secondary bypass routes.

### Step 4 — Test Failure Modes and Transitional States

Test **missing, empty, invalid, conflicting sources, timeouts, and version transitions**. Pay close attention to startup sequencing: does the app accept requests before policies finish loading? Do workers process jobs before receiving proper identities and permissions? Do new replicas expose admin ports during initialization?

### Step 5 — Record Evidence and Acceptance Criteria

Each test must record requirement ID, inputs, supplied config, effective config, execution steps, expected vs. actual outcomes, version, environment, and runner. Security bugs must be filed with concise reproduction steps, impact scope, and regression tests.

## 7. Automated Testing Practice: Safe Configuration Loading

The Python snippet below **illustrates a small config loader**, checking three flags to demonstrate testing defaults and invalid inputs. It does not replace full authentication, authorization, or production configuration systems.

### 7.1. Specify Behavior Before Implementing

- `DEBUG`: defaults to `false`; if `APP_ENV=production` and `DEBUG=true`, refuse to start.
- `ADMIN_ENABLED`: defaults to `false`; even when enabled, real apps still require auth, authorization, and network restrictions.
- `AUTH_REQUIRED`: defaults to `true` and cannot be configured to `false` in this illustrative service.
- `APP_ENV`: defaults to `production`; values outside `development`, `test`, `production` are rejected so typos never fall back to permissive profiles.
- Boolean variables accept only `true` or `false` (case-insensitive); other values are rejected instead of treating any non-empty string as `true`.

### 7.2. Illustrative Config Loader

```python
from dataclasses import dataclass
from typing import Mapping


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Config:
    environment: str
    debug: bool
    admin_enabled: bool
    auth_required: bool


def read_flag(env: Mapping[str, str], key: str, default: bool) -> bool:
    raw = env.get(key)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value == "true":
        return True
    if value == "false":
        return False
    raise ConfigError(f"Invalid boolean for {key}")


def load_config(env: Mapping[str, str]) -> Config:
    environment = env.get("APP_ENV", "production").strip().lower()
    if environment not in {"development", "test", "production"}:
        raise ConfigError("Invalid APP_ENV")

    debug = read_flag(env, "DEBUG", False)
    admin_enabled = read_flag(env, "ADMIN_ENABLED", False)
    auth_required = read_flag(env, "AUTH_REQUIRED", True)

    if not auth_required:
        raise ConfigError("Authentication cannot be disabled")
    if environment == "production" and debug:
        raise ConfigError("Debug is forbidden in production")

    return Config(
        environment=environment,
        debug=debug,
        admin_enabled=admin_enabled,
        auth_required=auth_required,
    )
```

A real service must also ensure **no request path runs when config validation fails**. Exceptions must halt startup or block request intake, never be caught and bypassed with an indeterminate config.

### 7.3. Unit Testing with Python `unittest`

Assuming the code above is saved as `config.py`, these tests directly verify `load_config`'s contract:

```python
import unittest

from config import ConfigError, load_config


class SecureDefaultsTest(unittest.TestCase):
    def test_no_optional_settings_uses_secure_defaults(self):
        config = load_config({})
        self.assertEqual(config.environment, "production")
        self.assertFalse(config.debug)
        self.assertFalse(config.admin_enabled)
        self.assertTrue(config.auth_required)

    def test_optional_admin_is_not_enabled_implicitly(self):
        config = load_config({"APP_ENV": "test"})
        self.assertFalse(config.admin_enabled)

    def test_invalid_auth_flag_fails_instead_of_falling_back(self):
        with self.assertRaises(ConfigError):
            load_config({"AUTH_REQUIRED": "maybe"})

    def test_explicitly_disabling_auth_is_rejected(self):
        with self.assertRaises(ConfigError):
            load_config({"AUTH_REQUIRED": "false"})

    def test_debug_cannot_be_enabled_in_production(self):
        with self.assertRaises(ConfigError):
            load_config({"APP_ENV": "production", "DEBUG": "true"})

    def test_unknown_environment_is_rejected(self):
        with self.assertRaises(ConfigError):
            load_config({"APP_ENV": "prodution"})

    def test_blank_boolean_is_not_silently_accepted(self):
        with self.assertRaises(ConfigError):
            load_config({"ADMIN_ENABLED": ""})

    def test_debug_opt_in_only_for_development(self):
        config = load_config({"APP_ENV": "development", "DEBUG": "true"})
        self.assertTrue(config.debug)


if __name__ == "__main__":
    unittest.main()
```

Notice that the tests **do not only verify defaults**, they also verify the app **rejects dangerous and ambiguous configurations**. Unit tests still do not prove HTTP endpoints, databases, or network rules behave safely; higher-level tests are needed.

## 8. Integration Testing from the User Perspective

Suppose an API exposes `/health`, `/invoices/{id}`, and `/admin/users`. After starting with valid default configuration, write these test cases. HTTP codes are illustrative; final expectations depend on the application's contract.

| Test | Request Sent | Expected Result | Evidence to Collect |
|---|---|---|---|
| INT-01 | Call `/invoices/123` without token | `401` or appropriate denial; no invoice content | HTTP status/body, audit log if required |
| INT-02 | Valid Tenant A token requests Tenant B invoice | `403`/`404` per policy; no Tenant B data | Request trace, DB check, and response |
| INT-03 | Regular user calls `POST /admin/users` | Admin action does not execute | Response, post-request DB state unchanged |
| INT-04 | Policy service missing or times out | Sensitive operation disallowed | Secret-filtered event log, zero side effects |
| INT-05 | Call admin endpoint from unauthorized network | Connection fails or denied; no action executed | Network test result and live route config |
| INT-06 | Anonymous client tries downloading report object | Object unreadable | Storage access output and relevant policy |
| INT-07 | App deployed using pure sample config | Debug routes / sensitive stack traces unexposed | Route inspection, error responses, runtime config |
| INT-08 | Worker identity tries accessing out-of-scope bucket or DB | Denied at IAM/data layer | Privilege probe output and policy state |

A test like INT-03 passes only if **zero side effects occur**. Returning `403` is insufficient if the app already wrote to the DB before returning the error. In async systems, verify no unauthorized jobs or objects were spawned after receiving the denial.

### Sample API Verification Commands (Illustrative)

```bash
# Test API using dummy data and an unprivileged account.
curl -i https://api.test.example/invoices/123

# Test admin endpoint using a regular user account.
# TOKEN_USER must be a test token and never written into shared logs.
curl -i -H "Authorization: Bearer ${TOKEN_USER}" \
  https://api.test.example/admin/users
```

Never put real tokens or responses containing sensitive data into test reports. Run tests only on authorized environments, especially for privilege and data-mutation scenarios.

## 9. Testing Infrastructure and Deployment-Layer Configurations

Many dangerous defaults live outside application code. For example, the API authorizes properly while the report bucket is public; or admin routes are hidden in the UI while a backend port listens on the Internet.

| Layer | Defaults to Verify | Suitable Verification Method |
|---|---|---|
| **Container/process** | Not running as root unless needed; no auto-opened admin/debug ports | Inspect runtime config, process user, listening ports |
| **Kubernetes/orchestrator** | Narrow service account rights; network policies restrict flows; secrets out of images | Inspect rendered manifests and effective cluster config |
| **Cloud IAM** | Roles lack wildcards or out-of-scope resources unless justified and controlled | Analyze policies and test over-privileged actions with test identity |
| **Object storage** | Public access blocked; read/write scoped to right subjects | Review bucket/object policies and test unprivileged downloads |
| **Database** | App accounts lack schema-alter or out-of-scope read rights unless needed | Audit GRANTs/roles and run unauthorized query checks |
| **Ingress / network** | Public paths enforce required encryption; admin paths not accidentally public | Inspect rules, live connectivity, and HTTP/TLS behavior |
| **Web browser** | Sensitive cookies and CORS configured per environment | Inspect response headers, cookie flags, and disallowed origins |

Especially with TLS at an ingress or reverse proxy, the app listening on HTTP internally **neither proves** public traffic lacks TLS nor guarantees internal hops are safe. Verify each hop, TLS termination point, and architectural network policy.

### Checking Divergence Between Manifests and Live State

A pipeline can scan manifests and report PASS while the running config differs due to manual edits, admission controllers, chart values, or out-of-sync updates. Combine three checks:

- **Static validation:** rules run on declared sources and final manifests before deploy.
- **Runtime validation:** inspect live policies and deployed state post-deploy.
- **Behavioral validation:** test actual reachability using unprivileged identities.

These answer three distinct questions: *what we intend to deploy*, *what is actually running*, and *what users/attackers can actually do*.

## 10. Upgrades, Rollbacks, and Default Changes Across Versions

Changing a default value can break both security and functionality. For example, a new version might ship a diagnostic endpoint enabled by default, expand service-account permissions, alter CORS, or allow default access to a storage directory.

Build regression tests for two environment paths:

1. **Clean fresh install of the new version:** do safe values apply without operators having to "fix" them manually?
2. **Upgrade from an older version:** do legacy configs, missing keys, or renamed options cause unintended permission expansion?

Also test rollback paths: does the previous version understand the new schema and current policies? If safety cannot be assured, enforce compatibility checks and conditional rollback plans.

Example version matrix:

| State | Expectation | Test |
|---|---|---|
| Version A fresh install | Admin UI off | Admin routes unreachable |
| Upgrade A → B, admin unspecified | Admin UI remains off | Check effective config and probe endpoint |
| Version B fresh install | Admin UI off | Fresh-install test |
| Upgrade A → B with approved valid admin config | Admin operates only within allowed scope | Test network, auth, authorization, audit |
| Rollback B → A | Opens no endpoints/rights beyond baseline | Verify config compatibility, routes, and permissions post-rollback |

If a deliberate change makes defaults stricter, update deployment docs, tests, and compatibility notices. Never add a "legacy fallback" that allows everything whenever a new option fails to parse.

## 11. Evidence, Reporting, and Release Gates

A default-config test case should capture enough detail for others to understand and reproduce:

```yaml
test_id: SD-03
requirement: "Never bypass authentication when mandatory config is missing"
scenario: "Start up without authentication source configuration"
build: "<tested version or commit>"
environment: "<test environment>"
input: "Omit mandatory config; keep remaining test conditions valid"
expected: "Application refuses sensitive API traffic or fails startup safely"
actual: "<observed result; do not mark PASS until filled>"
evidence: "<path to results, secret-redacted logs, runtime config>"
status: NOT_RUN
```

This is an **illustrative report template**, not executed test results. In real testing, every `PASS`, `FAIL`, `BLOCKED`, or `NOT_RUN` status must correspond to actual outcomes and evidence.

One way to structure release gates:

| Stage | Minimum Evidence | Action on Failure |
|---|---|---|
| **Design review** | Baseline, trust boundaries, risk–requirement–test matrix | Revise requirements or design before coding |
| **Build/CI** | Default/invalid-config unit tests; static manifest policy checks | Block changes violating mandatory rules |
| **Integration/pre-release** | Negative API tests; IAM/storage/network checks in staging | Fix defects and re-run affected tests |
| **Post-deploy** | Verify runtime config, live behavior, drift, and audit capture | Remediate or roll back per plan if insecure path exists |

Gate priority should reflect risk severity. A flaw publicly exposing user data must be handled differently from a documentation mismatch or non-security option.

## 12. Common Mistakes and How to Avoid Them

### 12.1. Testing Only "Properly Configured" Setups

A test environment populated with every variable and secret may pass cleanly, while a **fresh install with one forgotten parameter** opens a dangerous endpoint. Include tests for missing, empty, invalid, default, and overridden inputs.

### 12.2. Treating Config File Values as Sole Proof

`PUBLIC_ACCESS=false` in a file does not prove the bucket is private. Inspect the final storage configuration and try downloading unauthenticated; if reality differs from intent, fix the bug even though the file looks right.

### 12.3. Turning Parse Errors into Permissive Config

Dangerous example:

```python
# WRONG example: an error or bad string can cause permission checks to be skipped.
try:
    require_auth = parse_boolean(source["AUTH_REQUIRED"])
except Exception:
    require_auth = False
```

For access-control settings, define fail-secure behavior: deny by default, emit a clear error, and refuse sensitive operations. Also avoid ambiguous boolean casts like Python's `bool("false")`, since non-empty strings evaluate to `True`.

### 12.4. Checking Responses Without Checking Side Effects

An API might return `403` after pushing a job onto a queue or writing a row. Inspect databases, queues, storage, and audits; verify denial across the **entire execution path**.

### 12.5. Skipping Post-Deploy Change Checks

Manual grants, switched profiles, or edited network policies can push live setups away from baseline. Run runtime checks and drift alerts; trigger re-testing whenever permissions, data flows, endpoints, or versions change.

### 12.6. Safe Defaults Without a Valid Enablement Path

Secure defaults do not mean banning sensitive features forever. When a feature must be enabled, define **opt-in conditions**: owner, auth/authorization, permitted networks, auditing, expiration, and revocation as applicable. Then test both the default state and the controlled enabled state.

## 13. Scenario Exercise

A reporting service has this configuration:

```yaml
debug: false
admin: false
auth: true
storage_public: false
```

During deployment, `ADMIN_ENABLED=true` is injected from a test profile; the admin backend listens on all network interfaces. When the permission-config source times out, the app falls back to an "allow" policy to keep serving. The admin page is not shown in the main web UI.

**Questions:**

1. Why is inspecting the YAML file above insufficient to conclude the system is secure by default?
2. Which trust boundaries and secure design principles are impacted?
3. Propose at least four test cases covering configuration tests and behavioral tests.
4. What must be fixed before serving live data?

**Suggested answers:**

- Effective config was **overridden by an environment variable**. The backend remains directly reachable even though the UI hides the admin button; the YAML file cannot prove network state.
- Main trust boundaries are **client/network → admin endpoint** and **API → authorization service**. Affected principles include secure by default, least privilege, minimize attack surface, defense in depth, and fail securely.
- Test 1: fresh deploy without `ADMIN_ENABLED`, confirming admin is unusable. Test 2: `ADMIN_ENABLED=true` in production must pass protective conditions and never grant anonymous admin access. Test 3: calling admin from an unauthorized network must fail. Test 4: simulate policy timeout, confirming sensitive operations do not run. Test 5: confirm zero side effects and no sensitive data leaked on denial.
- Fix the config override, restrict network paths, and eliminate the "allow" fallback for sensitive operations; then record test evidence against the exact target configuration and version.

## 14. Pre-Approval Checklist

- [ ] Secure baseline and config requirements match assets, risks, and environment.
- [ ] Config sources, precedence, and **effective configuration** checks are defined.
- [ ] Fresh installs tested with minimal config, missing/empty/invalid fields, overrides, and production profile.
- [ ] **Deny by default** verified when permissions are absent or security config is invalid.
- [ ] Admin functions, debug settings, secondary endpoints, IAM, network, storage, and data rights tested within scope.
- [ ] **Legitimate success** and **safe failure** tested, including zero unintended side effects.
- [ ] Upgrades, rollbacks, restarts, scaling, and post-deploy config changes evaluated.
- [ ] Evidence links back to requirements, test cases, versions, environments, and observed results.
- [ ] Concrete follow-up actions exist for FAIL, BLOCKED, or NOT_RUN items.

Good default-configuration testing proves what the system **actually permits or denies before an operator configures anything further**. From code defaults to effective configuration and behavior across trust boundaries, each layer needs matching evidence. That is how **secure by default** becomes verifiable across design, deployment, and operations.
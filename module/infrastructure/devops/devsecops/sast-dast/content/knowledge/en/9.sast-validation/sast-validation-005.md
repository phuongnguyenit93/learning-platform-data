# Checking Configuration Conditions That Alter Exploitability

A SAST report points out untrusted data flowing into a dangerous call, yet the developer replies: “That code only runs when a feature flag is enabled; production has it turned off.” This observation **can alter current exposure**, yet it is not enough to conclude a false positive or that the vulnerability no longer exists. Feature flags can differ across environments, get overridden at deployment, be enabled for a subset of users, or another code branch might also invoke the sink.

Conversely, a SAST rule might alert assuming a method invokes raw data, whereas the library's configuration or actual implementation always parameterizes queries. In that case, verifying execution conditions can help rule out a **false positive** on solid grounds. The goal of verification is to distinguish **risky code patterns**, **executable paths**, **attacker reachability**, **controls**, and **evidence for the exact deployed version**.

This lesson belongs to the **SAST Validation** chapter of the **DEVSECOPS_SAST_DAST** module. It guides how to check configuration conditions that alter exploitability, read and verify results from **Semgrep/CodeQL**, handle false positives, use **OWASP ZAP** dynamic testing in authorized environments, and bring these checks into **CI/CD**.

**After this lesson, you can:**

- Identify the conditions required for a SAST data path to genuinely become an exploitable bug in a specific environment.
- Map effective configuration from profiles, environment variables, feature flags, build options, infrastructure, and network controls.
- Distinguish “unactivated code path,” “mitigated,” “verified unexploitable in this environment,” and “false positive.”
- Gather evidence of artifact versions, configurations, access privileges, execution paths, compensating controls, and unknowns.
- Write tests for enabled/disabled configurations, avoid missing cases when rollouts change, and tie these conditions to CI/CD quality gates.

> **Principle:** Configuration conditions change the **reachability or impact** of a vulnerability. Silence from SAST or DAST and a configuration line in a repository are insufficient to prove a running system is safe.

## 1. Separating Four Questions When Validating SAST

A SAST finding typically indicates code location, rule, risk type, and sometimes a path from **source** to **sink**. Reaching a conclusion requires answering sequentially:

| Question | What Needs to Be Proven | Example |
|---|---|---|
| **Does the code have a buggy pattern?** | Dangerous data flow and how the sink handles the data | Concatenating `request.getParameter("code")` into an SQL statement |
| **Is that code deployed/executed?** | Build target, Spring profile, bean, route, feature flag, runtime branch | Controller is only instantiated when `features.legacy-report-enabled` is enabled |
| **Can an actor reach the sink?** | Entry point, network exposure, authentication, authorization, business conditions | Can the endpoint be called from the internet with a buyer account? |
| **Is there an effective control at the danger point?** | Parameter binding, allowlist, object-level permissions, network policy, library patch, runtime limits | Driver truly binds parameters or server API limits data choices |

A “no” to the second or third question **can reduce exploitability in the tested environment**, yet does not automatically make dangerous code safe. Configurations can change in another release, or another unexamined entry point may exist.

### Exploitability Is Not a Single Boolean Flag

Illustrative dependency diagram:

```mermaid
flowchart TD
    A["SAST finding: suspicious source → sink"] --> B{"Is code in artifact/target?"}
    B -->|No| C["Not applicable in this artifact; check other targets"]
    B -->|Yes| D{"Is branch/bean/flag enabled?"}
    D -->|No| E["Inactive at configuration snapshot"]
    D -->|Yes or unclear| F{"Can attacker reach source and sink?"}
    F -->|No| G["No exploit path seen yet; verify boundaries"]
    F -->|Yes or unclear| H{"Does security control block bug condition?"}
    H -->|With evidence| I["Mitigated or false positive per root cause"]
    H -->|No / unclear| J["Continue verification, prioritize fix"]
```

This diagram is an **evidence assessment workflow**, not an automated algorithm declaring exploitable/unexploitable. An unclear branch must be recorded as **Unknown / Needs verification**; never silently flip it to “no.”

## 2. Configuration Layers That Can Alter Exploitability Conditions

| Condition Layer | Example | Effect on SAST Results | Verification Needed |
|---|---|---|---|
| **Build/compile** | Maven/Gradle profile, `#ifdef` macro, target, generated code | Code may be absent from artifact, or statements compiled differently | Check commit, build command, build profile, artifact, and extracted source |
| **App initialization** | Spring `@Profile`, `@ConditionalOnProperty`, bean autoconfiguration | Controller/service may or may not be created at startup | Verify **effective** startup profiles/properties, bean states, and routes |
| **Runtime feature flags** | Remote flag systems, rollout ratios per user/tenant | Some users or requests enter risky branches; state can change without deploys | Record flag version, scope, rollout, edit permissions, and history |
| **Entry points / network** | Ingress, API gateway, security groups, firewalls, load balancers | Sink exists yet may not be reachable from the internet | Inspect actual topology and policies of the exact environment, plus internal paths |
| **Authentication / authorization** | Spring Security filter chain, method security, roles, tenants, ownership | Same route yet different user groups take different paths | Test with accounts having varying privileges and data relationships |
| **Library configuration** | JDBC prepared mode, XML parsers, Jackson polymorphism, template escaping | Similar API names yet different safety semantics per config | Check providers, versions, actual parameters, and behavior tests |
| **Execution environment** | JDK, frameworks, dependency versions, sandboxes, OS privileges | Differences in patches, classpath, file/network rights, available gadgets | Compare SBOM/dependencies and privileges of the running artifact |
| **External controls** | Egress policies, WAF, proxies, CSP, rate limits | Can limit exploit paths or bug impact | Verify enforcement mechanism, coverage scope, bypass paths, and monitoring |
| **Business state** | Approved order, resource owner, payment deadline | Bug only surfaces when data is in a specific state | Create test data and test flows before/after state transitions |

**Watch out for environment drift:** Staging might enable debug or mock authentication, while production runs multiple replicas with differing configurations. A single test on staging does not confirm production configuration, and vice versa.

### Source Code Differs from Effective Configuration

A file like `application-prod.yml` is only **one declared configuration source**. Final values can also come from:

- Base configuration, profile-specific configuration, environment variables, system properties, or command-line arguments.
- Kubernetes ConfigMaps/Secrets, Helm values, image environments, deployment manifests, and centralized config stores.
- Runtime feature flag systems, including rollouts by tenant, user group, or request.
- Startup arguments, code defaults, framework/library configs, and bean-loaded options.
- Differing pod/instance versions during rolling or blue-green deployments.

**Do not guess default overrides in your head.** Look up the property precedence and merging rules for the framework/version in use, then confirm the **effective value** at the exact instance and verification time.

To avoid leaking secrets, record only **non-sensitive** values of relevant control flags. Do not expose endpoints reading the entire environment; diagnostic APIs like Spring Actuator must be protected, access-restricted, and configured to mask secrets.

## 3. Spring Example: Feature Flag Alters Path to SQL Sink

Suppose a legacy reporting feature is only instantiated when enabled by configuration:

```java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
@ConditionalOnProperty(
    prefix = "features",
    name = "legacy-report-enabled",
    havingValue = "true",
    matchIfMissing = false
)
class LegacyReportService {
    private final JdbcTemplate jdbc;

    LegacyReportService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    // UNSAFE EXAMPLE, solely to learn finding verification.
    public Object findByCode(String codeFromRequest) {
        String sql =
            "SELECT * FROM reports WHERE code = '" + codeFromRequest + "'";
        return jdbc.queryForList(sql);
    }
}
```

A controller calling `findByCode(request.getParameter("code"))` can create an SQL injection flow. **Semgrep/CodeQL** can detect string concatenation from HTTP input to the query, even if this bean is not created in a running configuration.

Facts to check:

1. `@ConditionalOnProperty` is evaluated by Spring Boot during bean creation; in this example, the bean is registered only if `features.legacy-report-enabled` matches `"true"`. `matchIfMissing=false` indicates the bean is not enabled when the property is absent; **do not infer actual values solely from annotation defaults**.
2. If the bean does not exist yet a controller still has a mandatory dependency on it, the app might fail to start; bean conditions alone are insufficient to infer **endpoint** state. Verify full configuration, dependency injection, and actual routes.
3. If the bean exists, check **who can invoke** the feature, whether input is user-controlled, and whether the query executes raw SQL strings.
4. If the bean is off in production today, still check whether the feature flag can be toggled by operators/tenants/remote config, whether any other deployment enables it, and whether the buggy branch is used by background jobs.
5. If code still concatenates SQL unsafely, the root fix is **parameterizing the query**, not merely turning off the flag.

Example replacing the database API with parameter binding:

```java
public Object findByCode(String codeFromRequest) {
    String sql = "SELECT * FROM reports WHERE code = ?";
    return jdbc.queryForList(sql, codeFromRequest);
}
```

This is an illustrative `JdbcTemplate` form; use the right overload and driver in the project to guarantee value binding. Dynamic table/column names require separate **identifier allowlists**, since placeholders generally bind **values** rather than replacing SQL syntax.

### Declared Values and Deployment Variants

Suppose there are three configurations:

```yaml
# application.yml
features:
  legacy-report-enabled: false
```

```yaml
# application-staging.yml (example)
features:
  legacy-report-enabled: true
```

```text
# Example environment override set at startup:
FEATURES_LEGACY_REPORT_ENABLED=true
```

When deployed, the **effective value** depends on active profiles and property source precedence. Therefore, reading `false` in `application.yml` is **insufficient** to conclude the bean does not exist. Even the shown env var name is only illustrative; verify relaxed binding rules and effective values for your exact Spring Boot version, especially for complex properties.

Do not draw conclusions from “production profile” without checking which profiles are active. Applications can activate multiple profiles, use includes/groups, or apply CLI overrides.

## 4. Verifying Feature Flags with Controlled Tests

Instead of guessing, write Spring Boot tests for **bean registration conditions** independent of a real database:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import static org.assertj.core.api.Assertions.assertThat;

// Fixture verifying whether the bean is registered by config.
class LegacyFlagConditionTest {
    private final ApplicationContextRunner runner =
        new ApplicationContextRunner()
            .withUserConfiguration(FeatureConfiguration.class);

    @Configuration(proxyBeanMethods = false)
    static class FeatureConfiguration {
        @Bean
        @ConditionalOnProperty(
            prefix = "features",
            name = "legacy-report-enabled",
            havingValue = "true",
            matchIfMissing = false
        )
        MarkerService legacyFeatureBean() {
            return new MarkerService();
        }
    }

    static class MarkerService {}

    @Test
    void disabledWhenMissing() {
        runner.run(context ->
            assertThat(context).doesNotHaveBean(MarkerService.class));
    }

    @Test
    void disabledWhenFalse() {
        runner.withPropertyValues("features.legacy-report-enabled=false")
            .run(context ->
                assertThat(context).doesNotHaveBean(MarkerService.class));
    }

    @Test
    void enabledWhenTrue() {
        runner.withPropertyValues("features.legacy-report-enabled=true")
            .run(context ->
                assertThat(context).hasSingleBean(MarkerService.class));
    }
}
```

This test proves **basic configuration conditions**; it does not prove the real application's controller is blocked from access, does not prove SQL is parameterized, and does not prove production is in `false` mode. Supplement with integration tests using **real beans/controllers** across relevant profiles/environments.

### When Flags Change at Runtime

`@ConditionalOnProperty` is typically evaluated when Spring builds the application context; to change an endpoint's behavior via a remote feature flag **right at runtime**, the app may use custom conditions inside the handler/service:

```java
if (!featureClient.isEnabled("legacy-report", currentTenant)) {
    throw new FeatureDisabledException();
}
return legacyReportService.findByCode(input);
```

Verify flags per **request/user/tenant**, cache state, refresh intervals, fallback behavior when the flag service fails, and multi-instance deployments. You cannot simply claim “flag defaults to false” when the system runs a 5% tenant rollout or an enabled test cohort.

For high-risk code, an access-restricting flag should be treated as a **temporary supplementary control**. Whenever possible, remove or fix dangerous code so safety does not depend on flag state.

## 5. Build Profiles and Deployed Code

The same repository can produce multiple artifacts:

- Java/Kotlin code packaged into different modules/services by build target.
- C/C++ code compiled under `#ifdef`, compiler flags, or platform features.
- Frontend branches removed via tree shaking while backend endpoints persist.
- Sources generated in a different build profile, or native libraries present on only one platform.
- Different container image versions sharing the same mutable tag like `latest`.

Example C++ code appearing in only one variant:

```cpp
void processLegacy(const std::string& input) {
#ifdef ENABLE_LEGACY_HANDLER
    // Illustrates a dangerous command if input is externally controlled.
    std::system(input.c_str());
#else
    safeHandler(input);
#endif
}
```

Source-only SAST can see `std::system` and report potential risk. A build-context-aware analyzer may observe only the branch matching macros enabled in that build. Neither alone can tell which branch **every artifact deployed by the organization** uses.

When verifying:

1. Record **commit SHA and artifact/image digest**, not just branch names or mutable tags.
2. Identify build commands, targets, profiles, compilers/SDKs, dependencies, and macros/feature flags.
3. Verify whether code or symbols exist in the corresponding artifact when needed; if source and binary diverge, investigate.
4. Confirm the system runs the **exact inspected artifact**, including instances, background jobs, or auxiliary services.
5. With multiple platforms/targets, explicitly note what was inspected and what was not.

Do not close an alert repository-wide just because **one build** lacks the snippet. You can mark “not applicable to artifact X at time Y” with evidence, while preserving evaluation for other artifacts or maintained branches.

## 6. Do Network, Authentication, and Authorization Reduce Exploitability?

An endpoint listening solely on loopback or an internal network may shrink the reachable actor set, yet you must answer: **who has access to the internal network**, which proxies/gateways forward requests, which workers call that API, and are there SSRF or service-to-service paths?

Similarly, an endpoint requiring login can still be exploited by **normal accounts**. Authentication changes the actor set, yet does not make a user's data trustworthy for SQL concatenation. **Authorization** checks must also verify the exact **role, owner, tenant, state, and action**.

| SAST Finding | Configuration Condition Cited | What Must Be Verified Before Lowering Priority |
|---|---|---|
| SQL injection in reporting API | Endpoint requires login | Can a buyer call it? Does input reach raw SQL? Are internal roles easily compromised? |
| SSRF in URL import feature | Egress policy blocks private IPs | Does policy apply to the right pod/host? How are DNS, redirects, proxies, IPv6, and internal paths handled? |
| Path traversal | Service runs as low-privilege user | Can sensitive files be read within current permissions? Are mounts/configs/secrets exposed? |
| XSS | Content Security Policy exists | Is the policy actually enforced by browsers on affected responses? Are there `unsafe-inline`/bypasses/contexts? |
| Information disclosure on debug route | Ingress does not expose route publicly | Is the route reachable from VPN, workers, internal network, or secondary API gateways? |
| XXE in XML parser | No outbound internet access | Can it read local files, access metadata/internal services, or cause entity-expansion DoS? |

**Compensating controls can reduce impact or likelihood**, yet should not automatically count as “fixing the bug at the source.” Conversely, if a library/API genuinely separates data as parameters, an SQL injection alert may be a **semantic false positive**, even with the endpoint enabled.

### Check Server-Side, Not Frontend UI

Hiding buttons or screens with frontend flags does not prove the backend rejects requests. When a feature is disabled, test the API directly in an authorized manner, checking status codes **and side effects**. An API returning `403` yet still writing data, publishing events, or generating export files has not properly enforced policy.

## 7. Process for Verifying a Finding Condition-by-Condition

Suppose CodeQL or Semgrep reports a finding at `LegacyReportService.findByCode`. Record **assessments per artifact/environment**, as conclusions for production and staging may differ.

### Step 1 — Save Initial SAST Evidence

Collect rule/query ID, CWE or bug class, file and line, source, sink, data path, confidence level, and scanner version. Read the surrounding code region and wrapper implementations; do not rely solely on the highlighted line.

### Step 2 — Identify Version and Deployment Path

Record commit, build target, image digest, environment, deployment, and instances. Separate code merely sitting in the repository from code actually packaged in the artifact. With build-mode CodeQL, confirm the database extracted the required modules/targets.

### Step 3 — Prove Effective Configuration

Document properties controlling the path: Spring active profiles, deployment flags, per-tenant/role remote flags, servlet/route configs, libraries, proxies/ingress, and network rules. Use **trusted, authorized sources** such as deployment inventories, managed configs, secret-filtered startup diagnostics, or bean-state checks in test environments.

Do not copy entire `/actuator/env`, environment variables, or ConfigMaps/Secrets into SAST reports. Those sources may contain credentials. Store only **selected condition-relevant values** and appropriate source/access evidence.

### Step 4 — Test Reachability and Business Conditions

Choose authorized scenarios in staging: matching accounts and roles, valid resources, proper business states, right content types. For disabled endpoints, run valid tests to confirm the API performs no side effects; for enabled endpoints, observe whether requests reach the controller/handler and relevant sink.

If permissions are missing or the environment is inaccessible, keep the conclusion “unverified,” rather than inferring from unrun tests.

### Step 5 — Verify Mitigation at the Sink

For SQL: does the query actually use parameter binding or merely a function named `sanitize`? XXE: does the actual factory block DTD/external access? SSRF: does the allowlist control redirects and connections? Even an effective network control is not equivalent to parameter binding or validation at the point of data use.

### Step 6 — Conclude by Scope, Re-Verify After Fixing

Conclusions should specify **environment, artifact, role, config state, and verification date**. Attach executed regression cases and untested conditions. If fixed at the source, re-run SAST; if reliant on runtime conditions, test enabled/disabled variants and DAST/APIs along the relevant paths.

Record template:

```yaml
finding: SAST-LEGACY-REPORT-01
risk: SQL injection (candidate)
source: HTTP query parameter code
sink: LegacyReportService.findByCode / JdbcTemplate.queryForList
artifact: image digest / commit SHA (fill during verification)
environment: staging (fill during verification)
conditions:
  build_target: unknown
  feature_flag_effective: unknown
  route_reachable: unknown
  authenticated_roles: unknown
  parameter_binding_at_sink: no
evidence:
  sast: rule ID, file, line, data flow
  config: verified deployment/profile/flag snapshot
  runtime: staging test case ID and result
classification: NEEDS_VERIFICATION
owner: service owning team
next_action: verify flag and permissions, fix SQL via parameter binding
```

This is a **note template**, not confirmed data from a real environment. `unknown` values must be replaced with evidence before making a final decision.

## 8. Proper Classification: False Positive, Not Applicable, Mitigated, Vulnerable

Do not use only two labels—“true positive/false positive”—for every configuration condition. A clearer triage taxonomy:

| Status | Evidence-Based Criteria | Handling |
|---|---|---|
| **Confirmed vulnerability** | Dangerous data path and relevant reachability/exploit conditions verified | Prioritize root-cause fix, write regression tests |
| **Potential/Needs verification** | SAST signals exist yet lack evidence on flags, permissions, providers, reachability, or sink | Assign owner, verify missing details |
| **Conditionally unreachable** | Specific evidence code/route is disabled or excluded from artifact X at inspection time | Document validity scope, monitor config/target changes, retain risk if code stays maintained |
| **Mitigated / compensating control** | Underlying bug persists yet another control reduces exploitability/impact | Document control, reliability, maintainer, residual risk |
| **False positive** | SAST rule/model is wrong about data flow or sink semantics; bug condition genuinely absent | Document code/driver evidence, tune rule or apply narrow suppression |
| **Fixed** | Root cause fixed and regression tests verified on new artifact | Close finding after verifying deployed version |
| **Accepted risk** | Real vulnerability/risk accepted per policy with explicit deadline and owner | Maintain time-bound ticket/waiver, do not disguise as false positive |

**Important distinctions:**

- `features.legacy-report-enabled=false` in **one deployment**: may be *conditionally unreachable*, not yet a false positive if SQL-concatenating code truly exists.
- `jdbc.queryForList(sql, code)` genuinely uses prepared parameters and the rule mistook the value parameter: may be *false positive* once overload and driver binding behavior are verified.
- Endpoint has SQL injection yet a WAF blocks certain character strings: may be recorded as *compensating control*, not automatically considered fixed.
- Release build completely removed legacy code and related artifacts no longer contain it: finding is not applicable to **that release**; update scope and check whether code removal is complete across the repository.

Never use “false positive” merely to lower alert counts or make the pipeline green.

## 9. Practice: Building a Configuration and Evidence Matrix

A verification matrix should use **True / False / Unknown** for each condition. Never assign “False” simply because the verifier has not yet found evidence of “True.”

Example with the legacy report endpoint:

| Configuration/Scenario | Legacy Flag | Endpoint in Artifact | Network Path to Endpoint | Data Enters Raw SQL | Required Action / Conclusion |
|---|---|---|---|---|---|
| Local development | True | Yes | Local developer | Yes | Fix bug; keep detection test |
| Staging for security testing | True | Yes | Authorized tester | Yes | Controlled verification and record evidence |
| Production snapshot A | False (verified) | Yes | Route exists | Not triggered from that route | Not exploitable via this route in snapshot A; retain latent risk |
| Production snapshot B | True for a tenant cohort | Yes | Route exists | Unknown | Prioritize verifying exact rollout cohort |
| Release build excluding legacy module | Not applicable | No | No | No | Not applicable to inspected artifact; assess other artifacts |
| Reading only `application.yml` | False (declared value only) | Unknown | Unknown | Unknown | **Needs verification** since effective config is unknown |

The table uses **hypothetical scenarios**. For a real system, one cannot claim “Production snapshot A” without evidence linking the exact image digest, instance, and timestamp.

### Testing Variants via Condition Matrix

Instead of writing a single test for the default configuration, test at minimum:

1. Property absent and corresponding `matchIfMissing`.
2. Property explicitly `false`.
3. Property explicitly `true`.
4. Different profiles and overrides from higher-precedence configuration sources.
5. Runtime flag changes for rollout user/tenant cohorts.
6. When flag is off, requests produce no side effects; when flag is on, access policies and input validation still hold.
7. If config service fails, what is the fallback; could a network error accidentally **enable the risky feature**?

Use pure config tests to check whether beans register, integration tests to check whether routes are callable and data mutates, and DAST/API tests for behavior on deployed artifacts. Each test layer answers a different question.

## 10. Using Semgrep, CodeQL, and ZAP to Cross-Check Conditions

### Role of SAST

**Semgrep** can find risky code patterns, API usages, and custom rules tied to annotations/configs. **CodeQL** can provide source → sink code flows in many cases when supported by queries, models, and languages. Yet scanners reading code do not always know **effective runtime flags, caller roles, or ingress policies** of the running environment.

Example source scan command (requires tools and matching rules installed):

```bash
semgrep scan --config auto --json --output semgrep-results.json .
```

When reviewing Semgrep results, record rule ID, path, line, code snippet, input data, and inspect wrappers/annotations. With CodeQL, inspect call paths, data propagation steps, database source coverage, and links to configuration files. If the same CWE appears in both tools, **do not assume it is a single bug** until confirming the same data path/root cause.

You can supplement with **config scanning/IaC scanning** to inspect declarations in manifests, Helm, Kubernetes policies, or Spring configurations. However, scanned config files **do not replace** runtime evidence. Even a Semgrep rule matching `@ConditionalOnProperty` only shows constraints in code; it does not know whether the flag is enabled on each instance.

### Role of DAST

**OWASP ZAP** inspects running applications/APIs, so it can confirm which requests are reachable, HTTP responses, headers, cookies, and partial behavior of in-scope endpoints. For testing this topic:

- Prepare staging with **configuration matching the target build**, test accounts/roles, and synthetic data.
- Determine which routes/endpoints the scanner actually reached; check sessions, authentication, authorization, and API inventory.
- For disabled endpoints, confirm requests are blocked and create no data changes; for enabled endpoints, verify inputs and sinks with safe test cases.
- Combine ZAP with integration tests or scripts to check flags, object permissions, business states, and side effects.

**Negative DAST does not prove a feature is off or SQL is safe.** Scanners may lack permissions, miss the right route, lack request formats, or fail to trigger conditions inside processing branches.

### How to Read Conflicting Results

| Observation | Sound Interpretation |
|---|---|
| SAST has finding, staging DAST sees none | Could be due to disabled flag, missing route in scan, wrong session, or unexploitable finding; condition verification needed |
| SAST has finding, staging reproduces wrong behavior | Strong evidence to remediate; tie exact commit/artifact and source-to-sink |
| SAST has no finding, DAST sees unauthorized data access | May be logic/authorization bug or missing SAST model; add regression tests per role/owner/tenant |
| SAST has finding in undeployed code | Evaluate which release artifacts contain the code; do not attach bug to unrelated artifacts |
| Neither SAST nor DAST reports | Conclude only not detected within scanned scope, not a safety certification |

## 11. Integrating Configuration Verification into CI/CD

For every change affecting flags, profiles, permissions, ingress, or library configs, inspect both **code** and **configuration applied to the code**.

```mermaid
flowchart LR
    A["Pull request / config change"] --> B["SAST + finding review"]
    B --> C["Build artifact, record commit/digest"]
    C --> D["Test true/false config + roles"]
    D --> E["Deploy staging with target config"]
    E --> F["Verify effective config + routes"]
    F --> G["ZAP / API regression"]
    G --> H{"Quality gate passed?"}
    H -->|No| I["Fix code, config, or tests"]
    I --> B
    H -->|Yes| J["Approve promote / release"]
```

**In pull requests:** run fast SAST, review locations with dangerous sinks, test enabled/disabled config conditions when changed. Even if a PR modifies only Helm values without touching Java source, it can **dramatically change exploitability**; trigger the relevant tests.

**At build:** record versions of code, dependencies, profiles, targets, and artifact digests; do not treat scanner success as proof all modules were scanned. When using build-aware CodeQL, confirm the database covers the right targets.

**After staging deploy:** verify **non-sensitive** effective values, routes/controllers, and network access for configurations under test. If production uses rolling rollouts/remote flags, also document impact scope and post-change check plans.

**Before promote:** do not block solely on raw severity. Inspect newly verified findings, actual exploit conditions, impact level, re-enableable configurations, and time-bound exceptions. On scanner/coverage errors, treat as **scan incomplete**, not “0 findings.”

### Sample Quality Gate

| Situation | Suggested Rule |
|---|---|
| Verified SQL injection on reachable production path | Block release until fixed or granted policy-approved exception |
| Flag off in production yet injection code remains | Record latent risk, owner, and activation conditions; prioritize fix; verify rollout and flag change permissions |
| Cannot verify effective value | Do not flip to false positive; keep needs-verification status and handle per risk level |
| Parser/driver config differs from tested build | Re-run tests on exact provider/version or lower conclusion confidence |
| `enabled=false` test passes, `enabled=true` test fails | Pipeline has not proven enabled path safe; assess by rollout likelihood |
| Scanner fails / database misses modules | Fail or mark coverage gap; do not treat as clean report |
| Root cause fixed, regression tests pass on new artifact | Can close finding after verifying deployed fix |

**Do not turn flags into a mechanism to bypass quality gates.** Processes should detect when a flag is switched to expand attack surface, whether the change comes from a config repo, remote flag system, or deployment pipeline.

## 12. Exercise: Verifying Three Configuration Conditions

**Context:** You receive three SAST findings in a Spring service. The repo has Java sources and deployment configs; staging has test accounts and synthetic data. You have no permission to alter production. The objective is to identify **required evidence** and draw accurately scoped conclusions.

### Case A — SQL Injection Hidden Behind a Feature Flag

Code uses `LegacyReportService.findByCode`. The `features.legacy-report-enabled` flag is `false` in default source config, whereas a staging deployment enables `true`.

**Requirements:** verify effective values on each instance and roles allowed to call the endpoint, write `false/true` tests; assess raw SQL, propose parameter binding; record production status as **Unknown** if runtime evidence is absent. Do not close the finding based solely on `application.yml`.

### Case B — SSRF and Egress Policy

An API accepts URLs and sends requests via an HTTP client. Operations states that “egress forbids internal access.”

**Requirements:** confirm the network policy on the exact workload, proxies, redirects/DNS, and deployed version; check whether the app enforces URL/host allowlists, scheme limits, and checks resolved destination IPs and redirects. Use only test endpoints within authorized environments. An effective egress policy reduces risk yet still requires checking URL controls at the source.

### Case C — Provider-Dependent XML Parser

SAST finds `DocumentBuilderFactory`; the developer claims “newer JDKs are safe by default.”

**Requirements:** identify the parser provider and version, DTD/external entity/external access configs on the used instance, alongside a benign small DOCTYPE XML test confirming policy. Do not treat “newer JDK” or merely enabling `FEATURE_SECURE_PROCESSING` as sufficient without evidence the parser rejects the external mechanisms needing blocking.

### Result Form to Fill

| Field | Guidance |
|---|---|
| Finding ID | Rule/query ID + source/sink location |
| Artifact | Commit SHA + image/artifact digest |
| Environment | Staging/production and instance/rollout scope |
| Build condition | Target/profile/library versions, is code in artifact? |
| Runtime condition | Effective flag/profile/bean, route path, role, network |
| Control at sink | Parameter binding, URL allowlist, parser settings, etc. |
| Evidence | Secret-filtered config snapshot, test IDs, valid logs, SAST/DAST reports |
| Conclusion | Confirmed / Needs verification / Conditionally unreachable / Mitigated / False positive / Fixed |
| Conclusion limits | Which tenants, instances, versions, or conditions were not checked? |
| Next actions | Fix code, update config, add regression, monitor flag |

### Self-Check Questions

1. **Finding is real in source, flag is off in production. Is this a false positive?** Not necessarily. It may be an unactivated branch in a specific snapshot; check re-enabling capability and other deployments.
2. **`application-prod.yml` sets `false`. Does that prove the production flag is off?** No. Must cross-check active profiles, higher-precedence property sources, remote flags, and running instances.
3. **Endpoint requires login. Is SQL injection resolved?** No. Authenticated users can still control input; fix at the sink and assess access controls.
4. **DAST finds no bugs on staging. Can SAST severity be lowered?** Only with concrete evidence of scan coverage, configuration, reachability, and protective controls; never rely on the absence of alerts.
5. **A C++ branch is disabled in the Linux build yet enabled in the Windows build. Can the finding be closed repo-wide?** No. Conclusions must match the exact inspected target/artifact.
6. **When flipping a feature flag from false to true without changing code, is retesting needed?** Yes. Exploitability can change even though the source commit is unchanged.
7. **SQL bug fixed via parameter binding, yet WAF remains on. What status fits?** If the fix is genuinely deployed and regression tests pass, it can be marked Fixed; WAF is only a supplementary control.

## 13. Checklist Before Concluding Exploitability

- [ ] Verified finding has specific source, sink, and data flow; do not decide solely by severity.
- [ ] Tied conclusion to exact **commit, artifact digest, environment, instance, and timestamp**.
- [ ] Checked build targets, profiles, feature flags, and config sources able to override defaults.
- [ ] Confirmed code/bean/route existence and caller reachability under tested conditions.
- [ ] Assessed permissions by role, owner, tenant, and business state, not treating authentication as sanitization.
- [ ] Evaluated sink-level blocking separately from compensating network/WAF/UI controls.
- [ ] Marked all unclear values as **Unknown**, never auto-filling “false.”
- [ ] Tested both enabled and disabled configs, routes, and side effects upon rejection.
- [ ] Ran DAST/ZAP and integration tests in authorized environments; did not draw negative conclusions from unclear coverage.
- [ ] Each suppression/accepted risk includes rationale, owner, scope, expiration date, and re-verification triggers.
- [ ] Pipeline treats scan failures or coverage gaps as a distinct status, not 0 findings.
- [ ] Config/flag changes can trigger re-verification even without source code changes.

**Conclusion:** SAST validation must go beyond reading a dangerous line of code and a single config value in a repository. What must be verified is the **effective configuration of the exact artifact**, whether the code branch executes, whether actors can reach it, and which control genuinely prevents impact at the sink. By recording conditions alongside evidence and conclusion boundaries, DevSecOps teams can cut false positives, catch risks appearing only under certain configs, and design CI/CD that detects risk the moment a feature flag, profile, or deployment changes.

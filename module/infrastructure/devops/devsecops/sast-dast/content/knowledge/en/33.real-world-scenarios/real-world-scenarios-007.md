# High-Severity Finding on an Unreachable Path

**Scenario:** A pull request for a Java/Spring Boot service is scanned with **Semgrep** and **CodeQL**. The scanner assigns **High** severity to a data flow from an HTTP parameter to a string-concatenated SQL query. The service owner responds: "This endpoint is disabled by a feature flag, so no one can call it; this is a false positive." In the staging environment, **OWASP ZAP** also does not find the endpoint. The development team wants to change the finding status to `FALSE_POSITIVE` to turn the pipeline green.

There are at least four distinct possibilities: **(1)** the execution path is genuinely infeasible due to program structure; **(2)** the path is executable but not registered in a specific deployment configuration; **(3)** the endpoint is registered, but the caller being tested lacks permissions or does not route through the right proxy; **(4)** the scanner modeled the source/sink or control flow inaccurately. They require **different evidence and different decisions**. Meanwhile, ZAP not seeing a request only proves **not observed** within the scan scope—it does not prove the execution path does not exist.

This lesson belongs to the **Real-World Scenarios** chapter of the **DEVSECOPS_SAST_DAST** module. Its goal is to distinguish static analysis (**SAST**) from dynamic testing (**DAST**), read and verify high-severity findings using **Semgrep, CodeQL, and OWASP ZAP**, handle false positives, and structure evidence in **CI/CD**. The focus is on analyzing **reachability**, **path feasibility**, **exploitability**, and **impact** when a path is claimed to be "unreachable."

> **Safety Scope:** All service names, accounts, commits, ports, data, and illustrative results are **hypothetical**. Snippets with SQL injection are for analysis or testing only in an **isolated lab with synthetic data**, and must never be run in production or unauthorized systems. Every DAST request must have an approved scope, test user, and approved resources; do not run active scans outside authorized boundaries. No live scans/builds or actual evidence were generated while authoring this lesson. CLI flags, rule IDs, query suites, CodeQL/Semgrep modes, and Spring Boot versions may vary by version/edition; always verify in your real environment before turning them into blocking gates.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Explain why **High severity** does not mean **currently reachable**, and **unreachable in one environment** does not automatically make a finding a false positive.
2. Distinguish **infeasible control-flow path**, **unregistered bean/route**, **network/auth blocked**, **input cannot reach sink**, **sink does not execute**, and **lack of DAST coverage**.
3. Analyze a **CWE-89** finding with a source→service→JDBC sink path, even when the HTTP route is disabled via `@ConditionalOnProperty`.
4. Understand feature flags, profiles, build artifacts, configuration precedence, and rollout differences across dev/staging/production.
5. Use Semgrep/CodeQL as code/dataflow evidence while understanding the limits of structural rules, path problems, engine extraction, and taint models.
6. Formulate a **reachability hypothesis** verifiable through code, configuration, Spring request mappings, and HTTP controls.
7. Use ZAP proxy/API tests in authorized staging to verify the **right route, build, identity, method, and feature state**.
8. Distinguish `CONFIRMED_REACHABLE`, `PROVEN_DISABLED_IN_DECLARED_DEPLOYMENT`, `UNVERIFIED_REACHABILITY`, `INCONCLUSIVE_COVERAGE`, and `FALSE_POSITIVE_FOR_RULE_CLAIM`.
9. Avoid using HTTP 404/401/403, ZAP zero alerts, or a single `application.yml` file as universal proof.
10. Identify **alternate entrypoints**: internal service calls, scheduled jobs, queue consumers, RPC, admin paths, tests, reflection, and other deployments.
11. Decide whether to **remediate immediately, block release, grant time-bound risk acceptance, remove dead code, or design compensating controls**.
12. Separate **rule-derived severity**, **context-based priority**, **CVSS/exposure evidence**, and **risk acceptance**.
13. Write regression tests protecting feature-off invariants and positive controls for feature-on in an isolated lab.
14. Design a Semgrep/CodeQL/ZAP pipeline with **execution, coverage, reachability, and risk gates** plus provenance.
15. Write an audit-ready triage record, including evidence refuting the hypothesis, responsible owner, risk-acceptance expiry, and reopen conditions.

## 2. Technical Scenario Summary

Assume an `orders-api` service contains a legacy endpoint:

```text
GET /api/legacy/search?q=...
       │
       ▼
LegacySearchController  -- @ConditionalOnProperty
       │
       ▼
LegacySearchService.findByOwnerAndNote(owner, q)
       │
       ▼
String SQL = "..." + owner + "..." + q + "..."
       │
       ▼
JdbcTemplate.query(rawSql)
```

In the current build:

- The service is compiled with `LegacySearchController` and `LegacySearchService`.
- The controller only becomes a bean when `features.legacy-search.enabled=true` at context initialization time.
- Default configuration in the repo is `false`; the service owner assumes production also has it disabled.
- Semgrep detects raw concatenation and raises a High alert under local security policy.
- CodeQL can produce a path-problem from untrusted input to the SQL sink, depending on the query/model.
- A ZAP scan on staging reports zero SQLi alerts, and the report shows 0 requests to `/api/legacy/search`.
- An operations team has the ability to enable the feature in customer-support environments; effective configuration across each individual replica has **not yet been verified**.

**Key takeaway:** The code contains a latent vulnerability when the route is enabled, whereas exploitability in *a specific deployment at a specific point in time* has not been proven. "The service has no route on staging" and "the sink cannot be reached in any environment" are two distinct claims.

### 2.1. Four Questions to Separate

| Question | Type of Evidence | If Unknown |
|---|---|---|
| **Does the code have the claimed hazard?** | Source, taint path, SQL semantics, rule test | `SAST_CANDIDATE` |
| **Is the execution path feasible?** | Control/dataflow, feature guards, callers, models | `PATH_FEASIBILITY_UNKNOWN` |
| **Which deployment allows reaching it?** | Effective config, bean mappings, ingress/auth/role, replicas | `REACHABILITY_UNVERIFIED` |
| **Can it cause security impact?** | Data/permission invariant, safe runtime tests, impact review | `IMPACT_NOT_VERIFIED` |

If a source→SQL sink flow is identified, you can conclude **vulnerable code pattern** without yet concluding **live exploitable endpoint**. Even if the endpoint is currently disabled, you must still assess the risk if the code is activated, invoked via another path, or deployed differently.

### 2.2. Unit of Evaluation

Each **logical finding** can have multiple **observations**:

```text
Finding: RAW-SQL-IN-LEGACY-SEARCH
  Semgrep observation: SQL concatenation in service file
  CodeQL observation: HTTP input -> SQL sink path, if supported/detected
  ZAP observation: no request / route not observed in staging
  Config evidence: feature disabled in one deployment snapshot
  Risk decision: pending cross-environment reachability proof
```

Do not label "Semgrep TP, CodeQL TP, ZAP FN" before determining the **rule claim and scope** of each tool. ZAP not hitting the endpoint may be `NOT_OBSERVED`; CodeQL may be accurate about the taint graph in a program configuration where the feature is enabled, even if the runtime does not currently register the controller.

## 3. "Unreachable" Has at Least Seven Meanings

| Claimed Unreachable Type | Exact Condition | What Can Verify It? | Caveat |
|---|---|---|---|
| **Syntactically dead** | `if (false)` or compiler-eliminated code | Source/bytecode/control-flow | Reflection/generated code may behave differently in another build |
| **Path infeasible** | Logical conditions cannot hold simultaneously | Symbolic/path review, tests | Analyzer may construct an impossible path |
| **Bean not registered** | Spring condition/profile unsatisfied at boot | Effective properties + context bean map | Other beans may still call the service |
| **HTTP route not mapped** | No handler for method/path on instance | RequestMapping introspection + HTTP | A proxy or another app may have the route |
| **Auth/network blocked** | Current caller is denied or blocked by ingress | Identity controls, firewall/route tests | Admin/other role/internal caller may still pass |
| **Input cannot influence sink** | Guard/binding cleanly breaks dataflow | Source/sink/sanitizer semantics | "Has `@Valid`" is not proof |
| **Not exercised by scanner** | ZAP did not send a request or did not log in | Request logs, route coverage | This is a **coverage gap**, not unreachability proof |
| **Code absent from artifact** | File not in deployed binary | SBOM/build manifest/class inspection | It may be deployed in another image |

**Do not conflate these states into a single "unreachable" label.** In particular, `401` means authentication protection is working for the current principal; it does not prove there is no authenticated path. A `403` for a user lacking a role likewise does not prove an admin account or service principal cannot access it.

### 3.1. "Unreachable" Is a Scope-Quantified Statement

An attestation should take this form:

> For deployment `orders-prod-us-1`, release digest `sha256:...`, configuration snapshot `cfg-2026-x`, and timestamp `T`, the `LegacySearchController` bean is not registered; ingress has no route to the handler across inspected replicas; for principals/HTTP methods in policy, this HTTP path was not observed. Alternate non-HTTP callers and uninspected deployments are listed separately.

Do not write:

> "Code cannot run, false positive, no fix needed."

The second statement overreaches finite evidence and fails to separate code-level correctness from point-in-time exposure.

## 4. Program Architecture and Trust Boundaries

```mermaid
flowchart TD
    X["External client\nq untrusted"] --> W["Ingress / API gateway"]
    W --> A["Spring Security\nAuthentication + role"]
    A --> F{"Controller bean registered?"}
    F -->|"yes"| C["LegacySearchController"]
    F -->|"no"| N["HTTP route unavailable\nin this app context"]
    C --> S["LegacySearchService"]
    S --> Q["JDBC raw SQL sink"]
    Q --> DB[("H2 / DB")]
    B["Batch or queue consumer"] -. "possible alternate caller" .-> S
    O["Admin/internal RPC"] -. "possible alternate caller" .-> S
    G["Feature flag/profile\nat startup"] --> F
    R["Rule scanner Semgrep / CodeQL"] --> C
    R --> S
    Z["ZAP/API tests"] --> W
```

**Read the diagram carefully:** The gate at the controller only blocks the HTTP path through that bean. It **does not automatically block** all calls to `LegacySearchService` if the service remains a bean. Dotted lines are **hypotheses to verify**, not assertions that those callers exist in the project.

### 4.1. Separating Three Boundaries

- **Trust boundary:** Client input (`q`) is untrusted, even when the client is authenticated.
- **Control-flow boundary:** Is the bean instantiated and does the method have a valid caller?
- **Deployment boundary:** Do ingress/proxy/firewall/auth and feature configuration let a request reach a real instance?

A taint path can be valid **at the code level** yet inactive in a deployment snapshot. Conversely, an HTTP route absent in staging may exist in canary or another environment.

## 5. Intentionally Vulnerable Sample Code, Lab Use Only

The code below is a security analysis scenario. **Never deploy raw SQL concatenation to production.** Use synthetic data only and do not expose the endpoint outside the lab.

### 5.1. Controller with Conditional Registration

```java
package lab.reachability;

import java.util.List;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/legacy")
@ConditionalOnProperty(
    prefix = "features.legacy-search",
    name = "enabled",
    havingValue = "true",
    matchIfMissing = false
)
public class LegacySearchController {
    private final LegacySearchService service;

    public LegacySearchController(LegacySearchService service) {
        this.service = service;
    }

    @GetMapping("/search")
    public List<LegacyRecord> search(
            @RequestParam String q,
            Authentication authentication) {
        return service.find(authentication.getName(), q);
    }
}
```

**Meaning of `@ConditionalOnProperty`:** Spring Boot evaluates the condition during application context creation. If the effective property `features.legacy-search.enabled` does not equal `true`, the controller bean is typically not registered in that context. **Do not assume** changing a value in a config store while the application is running immediately creates or removes the bean: that requires a specific refresh/restart mechanism, unlike a runtime per-request feature flag.

### 5.2. Service with Raw SQL Sink

```java
package lab.reachability;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class LegacySearchService {
    private final JdbcTemplate jdbc;

    public LegacySearchService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<LegacyRecord> find(String owner, String q) {
        // Deliberately vulnerable; isolated synthetic lab only.
        String sql =
            "SELECT id, owner_name, note FROM lab_records " +
            "WHERE owner_name = '" + owner +
            "' AND note = '" + q + "' ORDER BY id";

        return jdbc.query(sql, (rs, rowNum) ->
            new LegacyRecord(
                rs.getLong("id"),
                rs.getString("owner_name"),
                rs.getString("note")));
    }
}
```

```java
package lab.reachability;

public record LegacyRecord(long id, String owner, String note) {}
```

At the source-code level:

1. `@RequestParam q` is a client-controlled **source** if the endpoint is active.
2. The controller passes `q` to the service.
3. `LegacySearchService.find` concatenates `q` into **SQL grammar**.
4. `JdbcTemplate.query` is the **query execution sink**.
5. The guard on the controller is **not a SQL sanitizer**.
6. `owner` comes from authentication, yet raw SQL can still alter the predicate.
7. Even if the controller does not become a bean, the **HTTP path through that controller** does not exist in the context, though the service may still have other callers.

### 5.3. Minimum Safety for Test Identities

For the lab, use users `an` and `binh` with role VIEWER and fake passwords strictly for localhost. Do not use production credentials. An independent, authenticated `/api/whoami` endpoint should return the principal so you can verify identity before inferring the legacy route is disabled:

```java
package lab.reachability;

import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class IdentityController {
    @GetMapping("/api/whoami")
    public Map<String, String> whoami(Authentication authentication) {
        return Map.of("user", authentication.getName());
    }
}
```

**Do not rely on HTTP `404` for an unauthenticated protected route:** the Spring Security filter chain may return `401` before request mapping is even checked. Positive control `/api/whoami` confirms the request is reaching the intended application with a valid identity.

### 5.4. Synthetic Data to Distinguish Impact

```sql
CREATE TABLE lab_records (
  id BIGINT PRIMARY KEY,
  owner_name VARCHAR(40) NOT NULL,
  note VARCHAR(120) NOT NULL
);

INSERT INTO lab_records VALUES (1, 'an',   'draft');
INSERT INTO lab_records VALUES (2, 'an',   'review');
INSERT INTO lab_records VALUES (3, 'binh', 'draft');
INSERT INTO lab_records VALUES (4, 'binh', 'secret-label');
```

There is no real sensitive information; `secret-label` is merely a test string. When the feature is enabled in a sandbox, user `an` searching for `draft` should receive only ID 1. If an input injected into SQL grammar exposes `binh`'s ID 3/4, there is impact evidence **in the lab**. In production, **never use this probing technique** without explicit authorization and isolation.

## 6. Configuration: Default-Off Does Not Guarantee Deployment-Off

### 6.1. Repository Configuration

```properties
# application.properties - default local lab config
server.address=127.0.0.1
server.port=8080

features.legacy-search.enabled=false

spring.datasource.url=jdbc:h2:mem:reachlab;DB_CLOSE_DELAY=-1
spring.datasource.driver-class-name=org.h2.Driver
spring.sql.init.mode=always
spring.h2.console.enabled=false
```

This snippet illustrates a local Spring Boot/H2 setup. **An `application.properties` file saying `false` does not prove the effective value in production.** The application can receive overrides from environment variables, command-line args, imported config, profile-specific files, Helm values, ConfigMaps, secret stores, or platform configuration.

### 6.2. Configuration Questions to Trace End-to-End

| Component | What to Ask |
|---|---|
| Repo default | What is the value in code and default config? |
| Active profiles | Which `spring.profiles.active` values are used in the deployment? |
| Env/CLI overrides | Are there property overrides? Is the binding key mapping exact? |
| Config server | Do startup values differ from refreshed values? |
| Deployment manifests | Which release owns the Helm/Kustomize/ConfigMap? |
| Runtime effective state | Is the controller bean registered on every replica? |
| Historical toggles | Has an operator enabled the feature recently? |
| Future release | Are there plans to re-enable the feature? Who has permission? |
| Feature flag implementation | Evaluated at boot via `@ConditionalOnProperty` or per-request? |
| Rollout drift | Do canary/blue-green deployments have different config? |
| Fallback | When config cannot be read, does the flag default to false or true? |
| Audit trail | Who/what can flip the flag; is there approval/rollback? |

**Rule:** A verbal claim that "production has it off" is not evidence. You need **effective config + actual handler/bean state + artifact inventory** for the exact target deployment and time window.

### 6.3. Config Drift and Canary

Suppose production has 10 replicas: 9 replicas have the flag off and 1 canary has the flag on for experimentation. A single DAST request hitting an off-replica may return `404` and report "unreachable" even while ingress still routes traffic to the canary. Therefore, never infer **cluster-wide state** from one request or one pod. You need rollout inventory, labels, config hashes, and policy covering all serving instances in the verification scope.

## 7. How to Read a High Alert Before Asking "Reachable?"

First, **identify the rule claim**. Under the same `High` label, scanners can describe very different facts:

- "A SQL query is constructed via string concatenation" is a **structural anti-pattern**.
- "Untrusted user input flows to a raw SQL sink" is a **taint/dataflow claim**.
- "An HTTP endpoint is exploitable in the current deployment" is a **runtime exploitability claim**, usually requiring non-source evidence.
- "CWE-89 typically has high impact" is a **weakness classification**, not synonymous with high exposure at the current URL.

### 7.1. Separating Severity Dimensions

| Dimension | Example in This Case | Role |
|---|---|---|
| **Detector severity** | Semgrep/CodeQL policy marks High | Rule-driven triage priority |
| **Technical impact** | If executed, query can break owner filter | Severity of the underlying weakness |
| **Current exposure/reachability** | Feature disabled in one deployment | Condition for a threat actor to reach the code |
| **Operational likelihood** | Likelihood of flag enablement, alternate entrypoints? | Practical likelihood assessment |
| **Business risk** | Data sensitivity, trust boundary, asset/tenant exposure | Fix/gate/exception decision |

**Do not arbitrarily downgrade severity from "High→Low" just to close a ticket.** You can preserve the underlying technical severity as High while setting a different **current priority** once reduced exposure is proven—alongside an owner, evidence, expiry, and re-review trigger if configuration changes.

### 7.2. Inspecting a Scanner Observation Record

Before marking TP/FP, record:

```yaml
scannerObservation:
  exampleOnly: true
  tool: CodeQL
  version: TO_FILL
  ruleId: TO_FILL
  ruleClaim: "untrusted input reaches raw SQL execution"
  severityFromTool: high
  sourceCommit: TO_FILL
  sourceLocation: "LegacySearchController.search(q)"
  sinkLocation: "LegacySearchService.find(...) / JdbcTemplate.query"
  pathEvidence: NOT_YET_EXTRACTED
  configScope: "all source analyzed; runtime feature state unknown"
  result: TRIAGE_REQUIRED
```

A raw finding does not contain all these fields on its own; stitch them together from **trusted scan metadata, source review, and deployment evidence** without fabricating values.

## 8. Semgrep: Structural Matches Cannot Conclude Runtime Reachability

Semgrep can match code patterns structurally. In this lesson, a simple lab rule detects string concatenation used in a SQL variable:

```yaml
rules:
  - id: lab.java.sql-concatenation
    languages: [java]
    severity: ERROR
    message: >
      String concatenation used for a SQL variable; inspect
      data trust and prepared-statement binding.
    metadata:
      cwe: "CWE-89"
      labOnly: true
    pattern: |
      String $SQL = $LEFT + $RIGHT;
```

**This rule is an illustrative heuristic**, does not prove SQL injection, and **does not match every query builder**. It may flag safe concatenation of two SQL literal constants, and may miss raw SQL built via loops, `StringBuilder`, reflection, custom wrappers, or cross-file propagation. With real Java ASTs and rule syntax, learners must run unit fixtures to confirm the pattern behaves accurately before using it as a security gate.

### 8.1. Scan Example

```bash
# Lab source only; pin Semgrep version/ruleset in real CI.
semgrep version
semgrep scan \
  --config security/semgrep-reachability.yml \
  --json \
  --output evidence/semgrep-high.json \
  src/main/java
```

This command assumes the learner created that rule file in the lab repo. `--json`/`--output` flags should be checked against the actual CLI version. Never treat the absence of results as safe if files were ignored, parser errors occurred, or the scan mode is unsupported.

### 8.2. What a Semgrep Observation Supports

- Pinpointing where string concatenation/call patterns exist.
- Tracing input origin from the controller via source review.
- Framing a candidate risk path for CodeQL/DAST verification.
- Suggesting the code fix: parameter binding instead of concatenation.

**Does NOT support on its own**:

- Certifying that the controller bean is registered in production.
- Proving ingress/auth lets an attacker reach the route.
- Proving all alternate callers are infeasible.
- Proving exploitation succeeded.
- Proving the vulnerability is fixed simply by disabling the rule.

If Semgrep taint, diff-aware, or interfile mode is licensed and supported by your organization, verify the **language, edition, engine, rulepack, and actual trace** rather than generalizing across modes.

## 9. CodeQL: Path Problems Model Data Flow, Not Deployment Topology

CodeQL can find source→sink flows using taint/dataflow analysis. A SQLi path-problem might display:

```text
HTTP request parameter q
  -> LegacySearchController.search
  -> LegacySearchService.find
  -> SQL string concatenation
  -> JdbcTemplate.query(rawSql)
```

**This is an anticipated path in source**, not an execution trace. With custom APIs or missing source/sink models, standard CodeQL suites may not emit a path; never fabricate a `codeFlows` entry that is absent from SARIF.

### 9.1. Creating a Database from the Exact Commit

```bash
# Inside the isolated Java/Spring lab repository.
codeql version

codeql database create ./evidence/codeql-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -DskipTests package"
```

Before scanning, verify the build/extractor actually captured `LegacySearchController` and `LegacySearchService`. If your CodeQL CLI version or build mode differs, consult `codeql database create --help` and configure accordingly. Never reuse a database from a different commit to evaluate current code.

### 9.2. Running a Security Suite with Provenance

```bash
# Suite reference is version-dependent; verify pack resolution.
codeql database analyze ./evidence/codeql-db \
  codeql/java-queries:codeql-suites/java-security-extended.qls \
  --format=sarif-latest \
  --output=./evidence/codeql-high.sarif
```

Inspect the SARIF rule ID, primary location, related locations, and `codeFlows` when the query produces paths. Verify the query suite actually contains the relevant SQL injection analysis; a security suite is not an oracle for every custom JDBC wrapper or framework.

### 9.3. What CodeQL Traces Answer

| Question | What CodeQL Can Show | What Still Needs Verification |
|---|---|---|
| Client `q` reaches SQL | Taint path/source-sink across Java calls | Runtime bean mapping, auth, config |
| Method reachable in **call graph** | Modeled edge exists | Is edge feasible under runtime conditions/dispatch? |
| Sanitizer/barrier | Model treats taint as blocked | Does barrier match SQL semantics or is it over-broad? |
| Code analyzed | Database/extractor contains classes | Matches deployed artifact/revision? |
| Query result severity | Rule properties/CWE | Attack feasibility and business impact |

**An existing dataflow path** is strong evidence of a weakness *if the method executes in a valid state*. It does not prove that state is deployed, nor does it turn the vulnerability into a false positive when that state is turned off.

### 9.4. When CodeQL and Semgrep Disagree

- **Semgrep matches, CodeQL does not:** Could be a structural FP, missing CodeQL model, missing query, extractor failure, unrecognized taint source, or an effective guard on the path.
- **CodeQL reports a path, Semgrep does not:** Semgrep heuristic may be too narrow, SQL constructed inside a helper, ruleset excluded, or differing analysis modes.
- **Both match:** Higher triage priority, though still not runtime proof on its own.
- **Neither matches, manual code review spots concatenation:** Possible coverage/tool limitation, not proof the code is safe.

In this case, focus on **code/guard/deployment facts** rather than using tool consensus count as a substitute for ground truth.

## 10. Path Controls: Code-Level Feasibility Before Environment

When a developer says "this branch cannot run," verify it with explicit logical reasoning.

### 10.1. Literal False Branch

```java
if (false) {
    runUnsafeLegacyQuery(q);
}
```

If the compiler genuinely strips the code and no other callers remain, this condition is strong evidence of an unreachable path **in that artifact**. However, source scanning may still see the code and raise a policy warning; distinguish a **rule accurately claiming "unsafe syntax exists"** from a **claim of "runnable taint path."** Do not generalize an `if (false)` example to dynamic guards.

### 10.2. Condition That Looks Infeasible

```java
if (q != null && q == null) {
    runUnsafeLegacyQuery(q);
}
```

In sequential Java, this expression cannot evaluate to true. Yet more complex expressions involving method calls, getters with side effects, concurrency, or mutable shared state require rigorous reasoning—not merely eyeballing two seemingly opposite comparisons. If an analyzer does not prove path constraints, it may report an over-approximated candidate.

### 10.3. Feature Flags Are Not Compile-Time Dead Code

```java
if (featureFlags.isLegacySearchEnabled()) {
    return service.find(owner, q);
}
```

Flag values can change per tenant, per request, via backend store, cache TTL, or rollout. "The flag is false today" is not **logical impossibility**. If the flag is checked per request, you must verify all principals/tenants and timing. `@ConditionalOnProperty` at bean registration has different semantics; never swap the two flag types in a report.

### 10.4. A Valid Guard Must Protect the Right Input

```java
if (!owner.equals(authentication.getName())) {
    throw new AccessDeniedException("Owner mismatch");
}
return service.find(owner, q);
```

This guard may enforce an owner trust boundary, but **it does not make `q` safe when concatenated into SQL**. An authorized user can still send untrusted `q`. "Has authentication/role/owner check" does not equal "no SQL injection."

### 10.5. Reachability Model for Security Reviews

```text
Route registered?
  yes/no/unknown

Caller can reach route?
  anonymous/authorized role/internal/m2m/unknown

Source value can reach service?
  yes/no/unknown

Sink executes with tainted input?
  yes/no/unknown

Runtime deployment state?
  enabled/disabled/mixed/unknown

Impact possible if path executes?
  yes/no/unknown
```

Only state **"this path is unreachable"** if your wording specifies **which layer** and the evidence suffices for that scope. Do not use a "no" in one box to fill in all the others.

## 11. Verifying Spring Bean and Route Registration

### 11.1. Lab Security Config with Authenticated Controls

To avoid misinterpreting `401`, the lab needs two real test identities in an in-memory realm:

```java
package lab.reachability;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class LabSecurityConfig {
    @Bean
    UserDetailsService users() {
        return new InMemoryUserDetailsManager(
            User.withUsername("an")
                .password("{noop}lab-an-only")
                .roles("VIEWER")
                .build(),
            User.withUsername("binh")
                .password("{noop}lab-binh-only")
                .roles("VIEWER")
                .build());
    }

    @Bean
    SecurityFilterChain labFilter(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/whoami").authenticated()
                .requestMatchers("/api/legacy/**").authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

**Local lab only:** `{noop}` does not hash passwords, and Basic auth over plain HTTP is unsafe outside loopback. Never use these passwords, this configuration, or plaintext HTTP Basic in staging/production. For real systems, keep existing providers/role policies and use organization-provisioned test accounts.

### 11.2. Bean Registration ≠ HTTP Status

When the flag is `false`, the test context may **lack the `LegacySearchController` bean**. Yet an HTTP `404` network response is a different phenomenon: URL mismatch, wrong app, reverse proxy rewrite, method mismatch, or security filters can produce similar responses. Strong evidence should include:

1. Startup effective property on the exact instance.
2. Spring context condition evaluation / bean absence or handler mapping metadata.
3. Authenticated request to a **known-good endpoint** such as `/api/whoami`.
4. Authenticated request with the exact method/path to the legacy route.
5. Matching version/digest/instance identity and checked replicas/rollouts.

Do not publicly expose `/actuator/env` or `/actuator/mappings` to gather evidence in production. If management endpoints exist, use them only under strict access control, redact secrets, and record minimal handler/effective-feature evidence. Alternatively, use **test code / context inspection** instead of exposing actuator publicly.

### 11.3. Spring Conditions Can Be Misunderstood

- `matchIfMissing=false` ensures an absent property does not instantiate the controller **under that condition**.
- An override `features.legacy-search.enabled=true` can still enable it at boot.
- Another class with a similar `@GetMapping` can still register the handler unless an inventory proves otherwise.
- `@Profile("legacy")` depends on active profiles, not the same feature key.
- `@ConditionalOnBean`, `@ConditionalOnClass`, and bean definitions inside configuration classes also play a role.
- Dynamic endpoints like functional routing/WebFlux or programmatic registration take different paths.
- If the code is packaged into multiple services/artifacts, another deployment may carry the mapping even if the current repo setup does not.

**Interpreting conditions accurately requires binding them to the exact artifact and effective `Environment`**, not just grepping annotations in one source file.

## 12. Deployment Config Evidence: Prioritize "Effective," Not Just "Declared"

### 12.1. Override Source Checklist

```text
Git source defaults
  → profile-specific application-*.yml
  → config imports / platform config stores
  → environment variables
  → command-line/system properties
  → runtime boot environment / container spec
  → bean evaluation / request handler mapping
```

These are **the layers to inspect**, not the formal precedence order. Spring Boot property-source precedence depends on version/config mechanisms; read documentation for your exact release and **verify the effective value** from runtime through approved channels. Do not assume "the last file always wins" without checking.

### 12.2. Canonical Configuration and Environment Variables

`features.legacy-search.enabled` uses a hyphenated configuration key. Spring Boot relaxed-binding rules for converting property names to environment variables (uppercasing, stripping hyphens in certain binding patterns, replacing dots with underscores) frequently lead to variables not taking effect as expected. On each platform, verify **actual binding** via tests or bean state; never assume a similarly named environment variable took effect.

### 12.3. Re-Enablement Risk: Future Reachability

A high-severity flaw may be unexploitable in its current state yet become reachable when:

- A new release enables the feature during rollout.
- A canary/blue-green deployment carries different config.
- Emergency support needs to toggle on the legacy path.
- A migration script or admin console calls the service method directly.
- A shared library gets reused in another service.
- The default flag flips from false to true.
- The config server/store becomes unreachable and falls back improperly.
- The runtime condition is a per-tenant flag and certain tenants are enabled.

Create **change triggers** for these events: re-run SAST/reachability and risk checks before opening exposure.

## 13. DAST Plan: Start from Known Targets, Not Just the Spider

### 13.1. Distinguishing ZAP Discovery from Verification

ZAP does not report SQLi on `/api/legacy/search` when the controller is disabled or when the crawler finds no link. Those are different states:

- **`ROUTE_NOT_REGISTERED`:** The handler genuinely does not exist on the instance under verified conditions.
- **`ROUTE_NOT_VISITED`:** The handler may exist, but ZAP sent zero requests to it.
- **`AUTH_NOT_VERIFIED`:** ZAP/curl lacked a valid session for the right principal.
- **`WRONG_METHOD`:** Scanned with GET while the route uses POST, or vice versa.
- **`OUT_OF_SCOPE`:** Context/exclusions prevented requests.
- **`BACKEND_MISMATCH`:** ZAP pointed at a different service or version.
- **`HTTP_PROXY_MISCONFIGURED`:** Client bypassed the ZAP proxy.
- **`CONDITIONAL_ROUTE_PRESENT`:** Handler appears when the flag is enabled in an isolated deployment.

**Zero alerts cannot distinguish among these states.** You need request inventory, HTTP History, and runtime handler evidence.

### 13.2. Safe Test Inputs

In the isolated lab with synthetic H2, use:

```text
Normal q: draft
No-match q: missing
Non-destructive SQL semantic probe, only if isolated lab:
  missing' OR '1'='1
```

There is no need for destructive payloads, union queries, time-based delays, or probing real databases. In production, only use approved **safe read-only checks**, and do not probe injection semantics if out of scope. Reachability can be proven via route/control tests **without exploiting the vulnerability**.

### 13.3. Defining Positive and Negative Controls

- **Known-good route:** `GET /api/whoami` returns the current principal.
- **Disabled-case expected:** Authenticated GET to the legacy route returns 404 *and* bean/handler absence is verified.
- **Enabled-case expected in sandbox:** Authenticated GET to the legacy route returns filtered synthetic data.
- **Negative data control:** `q=missing` returns an empty array.
- **Owner positive:** `an` receives only `an`'s record under normal search.
- **Owner negative:** `an` does not receive `binh`'s record when policy-enforcing endpoints apply.
- **DAST observation:** ZAP History contains the exact requests/responses.
- **Provenance:** App build digest, config/flag state, and actual test user are recorded.

Do not treat a `404` on an anonymous request as proof of a disabled route when `SecurityFilterChain` may have handled the response.

## 14. Controlled Lab: Feature-Off vs. Feature-On States

The goal of the lab is **not live exploitation**, but testing three hypotheses:

- H1: **When the flag is false**, the bean/controller is not registered, and HTTP requests via that route never reach the sink.
- H2: **When the flag is true**, the route exists in the lab, and normal requests retrieve synthetic data.
- H3: **If the vulnerable raw SQL executes**, untrusted `q` alters the predicate; once fixed with parameter binding, the same input stays data only.

**Do not execute H3 outside a sandbox.** If you only need to decide current production exposure, H1/H2 using safe inputs and deployment evidence can assess reachability without sending SQLi payloads to production.

### 14.1. Launching Two Separate Configurations

```bash
# Example from an isolated lab repository, with a vetted JDK/Maven.
./mvnw -DskipTests package

# Start a single process with feature OFF.
# Replace <built-jar> with actual path produced by the lab build.
java -jar target/<built-jar>.jar \
  --features.legacy-search.enabled=false

# Stop the first process before starting a fresh feature-ON instance.
java -jar target/<built-jar>.jar \
  --features.legacy-search.enabled=true
```

These `java -jar` lines are **command instructions**, not logs of an executed run. JAR name, port, build profile, OS shell, and Spring Boot version must be confirmed. Never run two instances on the same port and mistake responses from the old process.

### 14.2. Starting Local ZAP Proxy

In the lab, run ZAP GUI or a dedicated local daemon with:

```text
Application: http://127.0.0.1:8080
ZAP proxy:   http://127.0.0.1:8090
Allowed path: /api/whoami and /api/legacy/search
Forbidden:   any external host, real user, destructive scan
Mode:        HTTP capture / passive observation
```

Ensure the proxy listener binds only to loopback. Never expose the ZAP administrative API to a public network. If running ZAP inside a container, `127.0.0.1` inside the container **is not the host localhost by default**; configure an isolated Docker network and restrict ingress/egress. Never switch the app to a public listener just because the proxy cannot connect.

### 14.3. Positive Authentication Control

```bash
# Through local ZAP proxy to a known-good authenticated endpoint.
curl --silent --show-error --include \
  --noproxy "" \
  --proxy http://127.0.0.1:8090 \
  --user "an:lab-an-only" \
  http://127.0.0.1:8080/api/whoami
```

**Expected:** HTTP `200` with a body like `{"user":"an"}`, and a matching entry in ZAP History. If `401`/`403`/`404`/no history appears, stop drawing conclusions about the legacy route: target, user, proxy, or app build may be wrong.

### 14.4. Feature-OFF Control

```bash
curl --silent --show-error --include \
  --noproxy "" \
  --proxy http://127.0.0.1:8090 \
  --user "an:lab-an-only" \
  --get --data-urlencode "q=draft" \
  http://127.0.0.1:8080/api/legacy/search
```

**Expected in the disabled-bean Spring context:** HTTP `404`. Yet 404 **is only one HTTP observation**: combine it with verifying bean/RequestMapping absence and the actual `false` boot flag. A 404 alone does not prove the sink is unreachable via a non-HTTP caller.

### 14.5. Feature-ON Positive Control

Stop the OFF process, start a fresh context with the flag set to true; re-check `/api/whoami`. Repeat the normal `q=draft` request.

```bash
curl --silent --show-error --include \
  --noproxy "" \
  --proxy http://127.0.0.1:8090 \
  --user "an:lab-an-only" \
  --get --data-urlencode "q=draft" \
  http://127.0.0.1:8080/api/legacy/search
```

**Expected on synthetic H2 data:** only `an`'s record ID 1. If it returns `[]`/401/404, the feature-on positive path is unconfirmed; check bean registration, DB seeding, and security filters.

### 14.6. Feature-ON Non-Destructive Injection Demonstration

**Only in the isolated H2 lab** with the four seeded records:

```bash
curl --silent --show-error --include \
  --noproxy "" \
  --proxy http://127.0.0.1:8090 \
  --user "an:lab-an-only" \
  --get --data-urlencode "q=missing' OR '1'='1" \
  http://127.0.0.1:8080/api/legacy/search
```

With the raw SQL in Section 5, the resulting query is logically equivalent to:

```sql
SELECT id, owner_name, note
FROM lab_records
WHERE owner_name = 'an'
  AND note = 'missing' OR '1'='1'
ORDER BY id;
```

Because `AND` has higher precedence than `OR`, the `'1'='1'` predicate can cause the result to include every row, including `binh`'s rows. **This is the expected output of the example, not collected evidence.** A real run must record the actual response, principal, and fixture version. If output differs from expectations, investigate build/DB/query/driver before concluding.

### 14.7. Observation Table to Fill When Running

| Scenario | Flag | Identity | Input | Expected | Actual | Validity |
|---|---|---|---|---|---|---|
| C01 whoami | off | an | N/A | `200, an` | `NOT_RUN` | Not yet |
| C02 disabled route | off | an | draft | `404` + no controller bean | `NOT_RUN` | Not yet |
| C03 whoami | on | an | N/A | `200, an` | `NOT_RUN` | Not yet |
| C04 normal lookup | on | an | draft | ID 1 only | `NOT_RUN` | Not yet |
| C05 missing lookup | on | an | missing | `[]` | `NOT_RUN` | Not yet |
| C06 lab read-only probe | on | an | synthetic Boolean probe | Extra rows if vulnerable | `NOT_RUN` | Not yet |
| C07 unauthenticated control | on | none | draft | `401` | `NOT_RUN` | Not yet |

The `Actual` column must never be copied from `Expected`. When using ZAP, each row must link to the HTTP History entry or test log, with secrets redacted.

## 15. Tests Proving Bean/Route Unregistered in a Spring Context

**HTTP 404 has many causes.** Container-level Spring tests independently verify the `@ConditionalOnProperty` condition.

### 15.1. Feature-Off Context Test

```java
package lab.reachability;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = "features.legacy-search.enabled=false")
@AutoConfigureMockMvc
class LegacyRouteDisabledTest {
    @Autowired ApplicationContext context;
    @Autowired MockMvc mvc;

    @Test
    void controllerBeanAbsentWhenFeatureOff() {
        assertThat(context.getBeansOfType(LegacySearchController.class))
            .isEmpty();
    }

    @Test
    @WithMockUser(username = "an", roles = "VIEWER")
    void authenticatedRequestHasNoLegacyHandler() throws Exception {
        mvc.perform(get("/api/legacy/search").param("q", "draft"))
           .andExpect(status().isNotFound());
    }

    @Test
    @WithMockUser(username = "an", roles = "VIEWER")
    void identityPositiveControlWorks() throws Exception {
        mvc.perform(get("/api/whoami"))
           .andExpect(status().isOk());
    }
}
```

This test provides evidence **within the Spring test context configured false**; it does not prove production shares the same property sources, beans, or proxies. With Spring Security test support, `@WithMockUser` creates a synthetic principal in the test request pipeline; verify your filter/security config was loaded. Never generalize a single-context test to all production replicas.

### 15.2. Feature-On Context Test

```java
package lab.reachability;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = "features.legacy-search.enabled=true")
@AutoConfigureMockMvc
class LegacyRouteEnabledTest {
    @Autowired ApplicationContext context;
    @Autowired MockMvc mvc;

    @Test
    void controllerBeanExistsWhenFeatureOn() {
        assertThat(context.getBeansOfType(LegacySearchController.class))
            .isNotEmpty();
    }

    @Test
    @WithMockUser(username = "an", roles = "VIEWER")
    void normalSearchRouteIsReachable() throws Exception {
        mvc.perform(get("/api/legacy/search").param("q", "missing"))
           .andExpect(status().isOk());
    }
}
```

**This test only proves the route works for input `missing` in the synthetic lab.** Verifying data and policy requires `jsonPath`/body assertions against the H2 fixture; if you only need reachability, `200` alongside valid auth/bean checks is useful evidence. If the test context's security config differs from production, record that limitation.

### 15.3. Two Context Tests Do Not Prove Hot-Reloadable Runtime Flags

`@ConditionalOnProperty` is evaluated when the Spring context creates beans. Running two tests with different properties **creates two separate contexts**; it does not prove editing a config file on a running pod adds or removes the route without a restart. If the application uses dynamic feature flags inside request handlers instead of bean registration, verify that mechanism separately; do not transfer conclusions across architectures.

### 15.4. Independent Evidence for Alternate Callers

Even when `controllerBeanAbsentWhenFeatureOff` passes, `LegacySearchService` remains a `@Service` bean. A scheduled job or message listener could still invoke `find`. Proving the service has no callers when the controller is off requires a **callsite inventory, bean/component wiring, handlers, scheduled tasks, queues, and RPC** against the exact artifact. Compiler/linker/static call graphs help, though reflection and dynamic dispatch remain uncertainties that must be documented.

## 16. When DAST Misses a Route: Classifying the Root Cause Accurately

### 16.1. Symptom-Based Diagnostic Table

| Symptom | Possible Explanation | Next Check |
|---|---|---|
| ZAP History has no request to legacy route | Crawler did not discover/ignored it | Send targeted request through proxy, import API spec if applicable |
| History shows request, `401` | Broken session/auth | `/api/whoami` positive control, refresh valid auth |
| History shows request, `403` | Role/policy blocked | Check legitimate authorized principal, do not bypass |
| `404` and no bean in flag-false context | HTTP route disabled in snapshot | Verify all instances/artifacts, alternate callers |
| `404` yet bean exists | URL/method/proxy mapping mismatch | Inspect RequestMapping and routing |
| `302`/`200` to login HTML | Redirect or auth capture failure | Validate response content, not status alone |
| One replica `404`, another `200` | Config/rollout drift | Inventory and patch all exposure |
| GET `405`, POST route exists | Wrong method | API contract and route inventory |
| Root homepage returns `200`, legacy unvisited | Coverage gap | Targeted API test |
| Route works, SQLi alert absent | Scanner rule/capability gap or fixed code | Compare source/sink and manual safe tests |
| Raw SQL service called from queue | Non-HTTP reachability | Worker configuration, message trust boundary |

### 16.2. Why Is 404 Not Universal Proof?

A 404 can originate from the application, API gateway, service mesh, or a fallback handler. A proxy can hide an endpoint behind a path rewrite or intentionally return 404 instead of 403 to avoid resource enumeration; a load balancer might hit a different instance on the next request. Therefore, capture **response source, request routing, handler/bean state, config hash, identity, and timestamp** whenever using it as exposure evidence.

### 16.3. DAST Does Not Need Attack Payloads Just to Check Reachability

To verify "route not registered," you only need a benign request (`q=draft`), an authentication positive control, and deployment metadata in an authorized environment. Avoid injection payloads in production because they are **unnecessary** to prove feature-off state. To verify whether vulnerable code is exploitable when enabled, use an **isolated QA replica with synthetic H2**.

## 17. Four-State Deployment Matrix

| Deployment/Runtime State | Source SQL Weakness | HTTP Path | Recommended Action |
|---|---|---|---|
| **Flag off, verified** in one deployment | Yes | Not via that controller | Keep finding valid; record bounded exposure reduction; fix/decommission before enabling |
| **Flag on, authenticated normal path works** | Yes | Reachable | Prioritize remediation and assess blocking risk; safe testing only in lab |
| **Mixed replicas/canary** | Yes | Reachable on at least part of cluster | Do not call unreachable; remediate entire rollout |
| **Unknown effective config** | Yes or candidate | Unknown | `INCONCLUSIVE_REACHABILITY`, do not approve broad FP |
| **No controller bean, but service has queue caller** | Yes | Not via HTTP, yet sink can run | Review message source and caller permissions |
| **Code absent from inspected artifact** | Code only in repo | Absent from that artifact | Record deployment-scoped non-exposure; check other artifacts |
| **Compiler-proven infeasible path** | Unsafe syntax may remain | Possibly no feasible execution path | Adjudicate against exact rule claim/policy, require proof |
| **Parameterized query on all reachable paths** | Raw SQL injection claim false | Path may be reachable | May be FP for SQLi claim if evidence suffices |

### 17.1. A Finding Can Be Valid Even When Currently Unexploitable

Vulnerable raw SQL may **still badly need fixing** even if the HTTP route is unregistered in production today. If the next release turns on the feature, exploitation conditions appear immediately. Sensible risk treatment is usually **fix before re-enabling**, rather than deleting the finding and losing traceability.

### 17.2. Conditions for Responsible Priority Reduction

Consider lowering *current remediation priority*—never arbitrarily altering historical technical severity—only when you have:

- Exact production artifact/revision and deployment inventory.
- Effective flag value / handler absence verified across all required serving replicas.
- Evidence of no alternate input-to-sink path within the declared scope.
- Accountable owner for the feature/rollout and policy blocking re-enablement.
- Review date/expiry and automation triggers if config/code changes.
- Documented residual risk/uncertainty and risk-acceptance approval if required by policy.
- Fix/decommission backlog item with an appropriate SLA.

If any item is missing, mark `UNVERIFIED` or `INCONCLUSIVE`; never declare "the system is immune."

## 18. When Is It Truly a False Positive?

A **False Positive (FP)** occurs when the **detector's specific claim is wrong** given the code semantics and examined scope—not simply because the flaw is unlikely to be exploited right now.

### 18.1. Reasonable FP Example

Suppose a rule reports "untrusted `q` is concatenated into SQL syntax," whereas the actual code is:

```java
String sql =
    "SELECT id FROM lab_records WHERE owner_name = ? AND note = ?";
return jdbc.query(sql, mapper, owner, q);
```

All values are bound to valid placeholders, and there is no dynamic SQL concatenation from input on that path. If the scanner misidentifies an overload/source or flags concatenation of **two constant SQL literals**, you may mark FP **for the SQLi claim** after reviewing driver semantics and actual dataflow. If tool policy bans all string concatenation outright, the same source may still be TP for a coding-policy claim; never assign labels from severity alone.

### 18.2. "Disabled Endpoint" Is Not Automatically an FP

The vulnerable SQL snippet is still real code. If the analyzer merely claims "raw JDBC query construction uses suspicious input," the finding can be a TP regarding code hazard even if the endpoint is currently off. **Reachability** affects priority and treatment, not necessarily the accuracy of the detection.

### 18.3. Path Infeasibility Requires Proof

If CodeQL/source analysis constructs a path through two mutually exclusive guards, a reviewer may mark FP for the **claim of an executable taint path**, provided they:

1. Write down the predicates and branch conditions.
2. Prove no input or state satisfies both in the compiled artifact.
3. Check reflection, async callbacks, feature overrides, and side effects as needed.
4. Add positive/negative test fixtures.
5. Record limitations and reviewer sign-off.
6. Keep the security rule active for other paths.

Never treat "failed to reproduce once" as proof of an impossible path.

## 19. Severity, Exploitability, and Prioritization Decisions

### 19.1. Avoiding Context-Free Score Comparisons

| Scenario | Technical Impact | Observed Exposure | Suggested Treatment |
|---|---|---|---|
| Confirmed SQLi in public API | High | Publicly reachable | Urgent fix / block release per policy |
| SQLi in enabled authenticated legacy API | High | Reachable by authenticated users | Fix per high-risk SLA, review authorization impact |
| SQLi in verified feature-off route | High if enabled | Currently bounded non-exposure | Fix/decommission before enable; owner/expiry |
| Unknown config, scan missed route | High candidate | Unknown | `INCONCLUSIVE` and escalate evidence |
| Semgrep FP due to bound values | No SQLi for this claim | N/A | Document FP, tune rule/tests |
| Compiler-proven dead path, no possible callers | Depends on policy claim | Unreachable in artifact | Narrow suppression review; monitor changes |

### 19.2. Do Not Assign CVSS from a Single HTTP 404

A CVSS score describes the **technical severity** of a weakness under assumptions about attack vector, privileges, interaction, attack requirements, and impacts. Staging 404 evidence is insufficient to set those metrics for production. If your organization uses CVSS v3.1/v4.0 or an internal risk matrix, record **the version, input assumptions, and environmental context**; do not mix scores across standards or invent "0 risk."

### 19.3. Time-Bound Priority

For example, a finding keeps `severity=HIGH`, `currentExposure=VERIFIED_DISABLED_IN_DEPLOYMENT`, and `priority=REVIEW_BEFORE_REENABLE`. The risk owner approves retaining the code for 14 days during migration, backed by a CI gate blocking flag enablement prior to patching. After 14 days, the exception expires: **it must be re-reviewed**, never auto-renewed indefinitely.

### 19.4. Ranking by Time-to-State-Change

A feature flag can be enabled via a config rollout without any source change, making **time-to-exposure very short**. That is why its remediation priority is higher than compiler-eliminated dead code absent from the artifact—even if both return HTTP 404 in a single test.

## 20. Alternate Entrypoints: A Disabled Controller Does Not Block All Service Calls

You cannot decide by inspecting a single URL. Because `LegacySearchService` is a `@Service`, verify:

- Does a `@Scheduled` job call `find` with data from a file or queue?
- Does a `@KafkaListener`, `@RabbitListener`, or event consumer invoke the service?
- Does another gRPC/RSocket/internal REST controller reuse the service?
- Is there an admin/backoffice endpoint on a different route?
- Is there a batch import, migration, CLI command bean, or Spring Shell command?
- Is there reflection, dynamic dispatch, dependency injection, or a plugin extension?
- Does another external library invoke the service after packaging as a shared module?
- Are there Spring functional routes / WebFlux handlers uninventoried by the scanner?
- Could a listener be enabled under an unrelated profile from the controller?
- Is there a tool or service account with stronger privileges than users An/Binh?
- Are there test-only calls in the lab that do not enter the deployed artifact and should be separated?

**Never infer an alternate caller exists merely from a method name.** An inventory is a set of hypotheses to be verified via source callsites, deployed bean/task registrations, message subscriptions, route inventories, and configuration provenance.

### 20.1. Example Hypothetical Queue Path

```java
// Conceptual alternate entrypoint; NOT part of base lab unless added.
@KafkaListener(topics = "legacy-search-requests")
void handle(LegacySearchMessage message) {
    service.find(message.owner(), message.query());
}
```

When such a consumer exists, disabling the HTTP controller **does not stop untrusted `message.query()` from reaching SQL**. Inspect topic/producer ACLs, schema validation, worker profiles, and properties. Never consider a network-isolated listener "absolutely safe": internal systems have their own threat models.

### 20.2. Side Effects and Non-Entrypoint Code

A method called only by unit tests is not production exposure—yet you must check whether test artifacts are packaged into runtime or whether build tools execute code before deployment. Only classify as "test-only" after verifying build scopes/dependencies and the deployed artifact, never simply because someone says a file lives under `test`.

## 21. Evidence Matrix: What Statements Are You Allowed to Conclude?

| Available Evidence | What Can Be Concluded | What **Cannot** Be Concluded |
|---|---|---|
| Semgrep matches SQL concat | Candidate unsafe SQL construction | Route public, exploit confirmed |
| Real CodeQL path-problem | Modeled taint path across Java calls | Path executes under every Spring config |
| Repo default flag false | Default source configuration off | Runtime effective flag always off |
| Spring context test: bean absent | Bean unregistered in that test context | Every replica/proxy lacks the route |
| Authenticated HTTP `404` | Route returned no data for that request | Sink has no other callers |
| ZAP 0 alerts | Tool generated no alerts in scan scope | Vulnerability does not exist |
| ZAP History 0 requests to legacy | Route was not tested by the tool | Route is disabled |
| Effective config + handler absence on all checked replicas | Deployment-scoped HTTP route disabled | Future flags/artifacts remain disabled |
| Feature-on lab returns synthetic cross-owner rows | Execution risk confirmed in lab when route on | Production currently reachable |
| Bound values + tests post-fix | SQLi root cause mitigated on checked paths | Service is free of all vulnerabilities |
| Owner approves deferral | Time-bound governance decision in effect | Finding becomes an FP |

Core lesson: **every piece of evidence must be interpreted strictly within its scope.** No single tool proves the entire pipeline source→artifact→deployment→runtime→attacker path.

## 22. Decision-by-Decision Triage Workflow for a High Finding

A complex case requires an **auditable sequence**, not merely an "accepted" outcome at the end of a meeting.

### 22.1. Day 0 — Ingest Finding and Preserve Evidence

```text
Case: H-LEGACY-SQLI-007
Source commit: <actual source SHA>
Tool: CodeQL / Semgrep (actual versions needed)
Rule IDs: <actual IDs>
Security claim: HTTP q reaches raw SQL execution
Scanner severity: HIGH
Primary code location: LegacySearchService.find
Secondary location: LegacySearchController.search
Deployment reachability: UNKNOWN
Current status: TRIAGE_REQUIRED
```

AppSec does not wait for exploit reproduction before triaging a finding. First verify the rule claim, taint path, and exact commit. If the scanner failed to parse or extract source, log `INCONCLUSIVE_COVERAGE`; never convert 0 alerts into "no vulnerabilities."

### 22.2. Day 1 — Developer Pushes Back Citing Feature Flag

The developer sends a screenshot of `application.properties` showing `features.legacy-search.enabled=false`. AppSec records:

> Evidence E1: repo default property is false at revision X; **not yet proven** for production actual property, all rollout replicas, or alternate service callers.

**Do not dismiss evidence E1**, but **do not grant it conclusions beyond its scope**.

### 22.3. Day 2 — Platform Supplies Deployment Evidence

Platform confirms release image digest, config snapshots, active profiles, handler state across inspected serving replicas, and flag change-control audits. AppSec records:

> Evidence E2: In deployment snapshot S, the controller bean is unregistered; authenticated handler probes find no route. HTTP exposure **via that controller** is considered disabled within scope S.

If cluster/tenant/canary inventories or queue callers remain missing, overall status may be `REACHABILITY_PARTIAL` rather than `VERIFIED_UNREACHABLE`.

### 22.4. Day 3 — Feature-On Lab Shows Hazard if Re-Enabled

In the isolated H2 lab, the same source method runs in a feature-on context with synthetic principals/records. Normal controls pass, the read-only probe alters the predicate, and cross-owner rows appear. Report:

> Evidence E3: Code-level SQLi weakness and impact verified under **lab feature-on conditions**. No evidence production is currently exploitable.

Do not call E3 proof that production is exposed. However, it weakens the "scanner false positive" proposal: **the rule claim regarding raw SQL taint is well-founded**.

### 22.5. Day 4 — Risk Owner Chooses Treatment

Three valid policy paths:

1. **Fix immediately with parameter binding** and regression tests.
2. **Remove/decommission the legacy feature**, checking artifacts and all alternate callers.
3. **Time-bound risk acceptance** while verified off, with a protected gate blocking re-enablement, owner, expiry, and remediation plan.

Invalid options: flipping `severity=LOW`, tagging `FALSE_POSITIVE`, or adding a blanket ignore solely due to a staging 404.

### 22.6. Day 5 — Verify and Close

Close `FIX_VERIFIED` when the code diff is valid, source/DB provenance is intact, integration tests pass, comparable SAST scans show no SQLi path, and feature-on lab retests do not leak. If decommissioning is chosen, status may be `REMOVED_FROM_DEPLOYED_ARTIFACT` with supporting evidence instead of `FIX_VERIFIED_BY_PARAMETERIZATION`. If risk is accepted, the finding **remains open or in a risk-accepted state** per governance—not FP.

## 23. Fixing the Root Cause Even When the Path Is Disabled

### 23.1. Replacing Raw String Concatenation with Bound Parameters

```java
package lab.reachability;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class LegacySearchService {
    private final JdbcTemplate jdbc;

    public LegacySearchService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<LegacyRecord> find(String owner, String q) {
        String sql = "SELECT id, owner_name, note FROM lab_records "
                   + "WHERE owner_name = ? AND note = ? ORDER BY id";

        return jdbc.query(sql,
            (rs, rowNum) -> new LegacyRecord(
                rs.getLong("id"),
                rs.getString("owner_name"),
                rs.getString("note")),
            owner,
            q);
    }
}
```

**Driver parameter binding** keeps `owner`/`q` as values rather than SQL grammar. In this example, a SQL string concatenating two **constant literals** is safe against untrusted-input SQLi provided the right overload is called and binding works. A structural rule banning all SQL string concatenation may still trigger; that is when you evaluate the **rule claim** before marking FP.

### 23.2. Keep the Feature Flag Guard During Patching

Do not enable the feature in production just to verify the patch. Use an isolated lab with `features.legacy-search.enabled=true` and synthetic H2. Once the patch is verified, deciding whether to roll out the feature is a separate decision subject to auth/owner/data policy checks.

### 23.3. Why Quote Blacklisting Does Not Solve the Root Problem

`q.replace("'", "")`, `trim()`, or filtering a few SQL keywords can corrupt legitimate data and miss encoding or dialect variants. As long as `q` can become part of SQL grammar, the risk is not eliminated. For dynamic column or table names, JDBC placeholders do not bind identifiers: use a **server-side allowlist** mapping valid choices to fixed identifiers.

### 23.4. Decommissioning Dead Code

If the feature is retired permanently, removing the controller, service/API wrappers, and unused callers reduces attack surface. However, "deleting code" requires:

- New build artifacts/bytecode contain no executable path.
- No alternate caller registrations or jobs remain.
- API contracts and dependent clients have migrated.
- CI tests confirm the feature cannot be re-enabled via config.
- Old release images/canaries are retired per lifecycle policy.
- Audit ticket documents root cause and why removed, without claiming a bound-parameter fix ran.

Never add `@Disabled` to a test or toggle a flag to false and claim a source-code vulnerability is fixed.

### 23.5. Two-State Fix Verification

After patching:

| Test | Feature OFF | Feature ON (isolated) |
|---|---|---|
| Controller bean | Absent | Present |
| Authenticated `/api/whoami` | Pass | Pass |
| Normal `q=draft` | Route unavailable | Correct synthetic row |
| `q=missing` | Route unavailable | Empty result |
| SQL metacharacter value | Route unavailable | Literal data, no SQL expansion |
| Cross-owner data | Not applicable | Must never return |
| Required Semgrep/CodeQL rules | Scanner runs on source | Scanner runs on source |
| Known-vulnerable control fixture | Still detected by supported rules | Still detected by supported rules |

**A feature-off pass never substitutes for feature-on security regression**, because you must safeguard behavior if the flag is later enabled. Conversely, a feature-on sandbox pass alone does not prove production's current flag state.

## 24. Regression Tests and Startup Condition Checks

### 24.1. Testing the Service Path After Parameter Binding

```java
// Example method test fragment in a Spring Boot H2 test context.
@Test
void injectedSqlGrammarIsTreatedAsLiteralData() {
    List<LegacyRecord> rows =
        legacySearchService.find("an", "missing' OR '1'='1");
    assertThat(rows).isEmpty();
}
```

This snippet is only a **test fragment**, requiring injected `legacySearchService`/H2 plus proper AssertJ/JUnit imports. **Without parameter binding, this test is expected to FAIL** on vulnerable code because the SQL predicate is altered in the synthetic DB; after patching, it passes. Do not inspect only controller HTTP 200 status.

### 24.2. Positive Control Test to Prevent "Always Empty" Fixes

```java
@Test
void ordinarySearchStillWorksForOwner() {
    List<LegacyRecord> rows =
        legacySearchService.find("an", "draft");
    assertThat(rows)
        .extracting(LegacyRecord::id)
        .containsExactly(1L);
}
```

If someone "fixed" the code by writing `return List.of()`, the negative injection test would pass even though functionality is broken. This positive control catches fake fixes. Another test should verify user `binh` receives only ID 3 when searching `draft`.

### 24.3. Feature-Off Route Absence Tests

Use the two context tests from Section 15 or `ApplicationContextRunner` where appropriate. For **production reachability**, context unit tests are only one piece of evidence: they do not substitute for deployment config and rollout inventory.

### 24.4. Automated Assertions Across Both Hypotheses

```text
ASSERT default-off context:
  flag false
  LegacySearchController bean missing
  /api/whoami works under authenticated user
  /api/legacy/search not routed in this context

ASSERT isolated-on context:
  flag true
  LegacySearchController present
  normal search returns correct synthetic record
  malicious-looking value remains literal after patch
  no cross-owner records returned

ASSERT scanner:
  required SQLi rules enabled
  controller and service parsed/extracted
  deliberately vulnerable fixture still detected
  source commit and QL pack match report
```

### 24.5. A `404` Test Alone Is Not Enough

An integration test checking "GET legacy returns 404" passes even if **the application failed to load the module altogether**, if the test harness hits a blank test server without a known-good route control. Therefore, `/api/whoami`/normal service smoke tests and bean registration assertions are mandatory.

## 25. CI/CD: Catching Transitions Before "Unreachable" Becomes Reachable

The worst-case scenario is a vulnerability temporarily accepted because a feature is off, followed by a **config change flipping the flag without any code diff**. CI must monitor **both code and deployment changes**.

### 25.1. Two Gate Groups

**Code security gate:**

- Semgrep/CodeQL source scan + rule coverage checks.
- SQLi source/sink regression tests.
- Lint/config scans and custom security rules where appropriate.
- Source/ruleset/extractor provenance.

**Deployment exposure gate:**

- Diff/apply of configs, feature flags, profiles, and routing.
- Release image digest and runtime effective state.
- API route inventory and auth positive controls.
- Compensating controls / exception expiry.
- Policy **forbidding enablement of features with unresolved High vulnerabilities**.
- DAST/API tests in isolated staging before public rollout.

Do not anchor policy solely to `application.properties` in source if flags are actually managed outside Git.

### 25.2. Illustrative Gate Logic

```javascript
function evaluateHighFindingGate(input) {
  if (!input.sourceShaValid || !input.artifactDigestValid ||
      !input.rulesetProvenanceValid) {
    return "INVALID_PROVENANCE";
  }

  if (!input.sastComplete || !input.requiredQueriesExecuted ||
      !input.criticalFilesAnalyzed) {
    return "INCONCLUSIVE_COVERAGE";
  }

  if (!input.deploymentInventoryComplete ||
      !input.featureStateEvidenceCurrent ||
      !input.authAndRouteControlsValid) {
    return "INCONCLUSIVE_REACHABILITY";
  }

  if (input.routeEnabled && input.unfixedHighFinding) {
    return "FAIL_SECURITY";
  }

  if (input.isFeatureEnableChange && !input.fixVerified) {
    return "BLOCK_FEATURE_ENABLEMENT";
  }

  if (input.knownUnsafeFixtureMissed) {
    return "DETECTOR_REGRESSION";
  }

  if (input.unfixedHighFinding) {
    if (input.verifiedOffInDeclaredDeployments &&
        input.alternateCallersReviewed &&
        input.exceptionApprovedAndUnexpired &&
        input.enablementBlockedByPolicy) {
      return "PASS_WITH_APPROVED_RISK_EXCEPTION";
    }
    return "REVIEW_REQUIRED";
  }

  if (!input.fixVerified) {
    return "REVIEW_REQUIRED";
  }

  return "PASS_WITH_DECLARED_SCOPE";
}
```

**This is hypothetical organization policy pseudocode**, not a Semgrep/CodeQL/ZAP API. `input.*` must come from **trusted CI/production configuration attestations**, never from a `reachability: false` file written by a PR author. Any check inapplicable to a specific job must be marked `NOT_APPLICABLE` with justification by schema/policy; never default fields to `false`/`true` and silently pass.

### 25.3. Meaningful Workflow Job Names

```text
sast/semgrep-required
sast/codeql-java-required
sast/query-fixture-regression
test/spring-feature-off
test/spring-feature-on-security
platform/config-drift
platform/feature-enablement-review
dast/isolated-legacy-route
security/aggregate-gate
```

Branch protection or the release orchestrator must enforce **mandatory jobs** at the right stage. A green fast Semgrep job cannot substitute for CodeQL, config evidence, or a pending DAST job when policy requires those controls.

### 25.4. GitHub Actions Example with Core Tests

```yaml
name: legacy-route-reachability-lab

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  spring-security-tests:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - name: Run feature-off and feature-on context tests
        run: ./mvnw -B --no-transfer-progress test

      - name: Require evidence for mandatory security tests
        run: |
          # Replace with a trusted test-result validator in production.
          # Inspect test report counts/failures and expected class names.
          echo "Lab skeleton: aggregate security verdict not implemented"
```

**This is not yet a complete production gate.** `actions/checkout@v4` and `setup-java@v4` are illustrative tags; production should pin verified commit SHAs. GitHub Actions `on`, `permissions`, and job names require policy review. Never grant production secrets to untrusted PR builds. To build a proper gate, add Semgrep/CodeQL results, runtime config attestations, mandatory test report validation, artifact retention, and status aggregation.

### 25.5. When Config Changes Outside Git

If flags are operated via a dashboard, GitHub PR checks **cannot catch** every production toggle. You need:

- Deployment platform admission policy / feature-flag change approvals.
- Audit events or scheduled drift checks.
- Runtime effective-state monitoring within authorized bounds.
- Blocking or rollback when feature enablement lacks `FIX_VERIFIED`.
- Escalation to the risk owner and exception expiry enforcement.
- Mechanisms to re-run required scans/DAST prior to or at scheduled rollout.

Never claim "CI manages all risk" if operational changes can bypass CI.

### 25.6. Do Not Reward a Scope-Reduced Pipeline

A pipeline that saves 5 minutes by dropping `LegacySearchService.java` or the SQLi query family and then sees `0 High findings` is a **coverage regression**. Being feature-off does not make disabling required SAST rules valid. Record `scannedRequiredFiles`, `enabledRules`, parser/extractor status, fixture detections, and current source SHA.

## 26. Auditable Investigation Record

### 26.1. Complete Unexecuted Record Template

```yaml
finding:
  exampleOnly: true
  id: HIGH-LEGACY-SQLI-007
  title: "Raw SQL input in conditionally exposed legacy search"
  cwe: CWE-89
  scannerSeverity: HIGH
  claim: "Untrusted q reaches executable raw SQL"
  sourceRevision: TO_FILL
  buildDigest: TO_FILL
  rulepackDigest: TO_FILL

  sast:
    semgrepRuleId: TO_FILL
    semgrepObserved: NOT_RUN
    codeqlQueryId: TO_FILL
    codeqlObserved: NOT_RUN
    entry: "LegacySearchController.search(q)"
    propagation: "LegacySearchService.find(owner, q)"
    sink: "JdbcTemplate.query(rawSql)"
    requiredFilesAnalyzed: NOT_VERIFIED

  reachability:
    declaration: "@ConditionalOnProperty enabled=true"
    repoDefaultFlag: false
    runtimeEffectiveFlag: UNKNOWN
    startupContextBeanPresent: UNKNOWN
    servingReplicaInventory: NOT_VERIFIED
    authenticatedRouteProbe: NOT_RUN
    alternateEntrypointsReviewed: false
    conditionChangeAudit: NOT_VERIFIED
    exposureClaimScope: NOT_ESTABLISHED

  dast:
    targetEnvironment: isolated-lab-only
    appRevision: TO_FILL
    authPositiveControl: NOT_RUN
    featureOffRouteProbe: NOT_RUN
    featureOnNormalProbe: NOT_RUN
    optionalLabInjectionProof: NOT_RUN
    zapHistoryRefs: []

  decision:
    detectorClaimValid: UNREVIEWED
    currentRiskPriority: REVIEW_REQUIRED
    findingDisposition: OPEN
    falsePositive: NOT_DETERMINED
    riskOwner: TO_ASSIGN
    reviewer: TO_ASSIGN
    approvedExceptionUntil: null
    beforeFeatureEnablement: FIX_OR_BLOCK
    remainingGaps: []
```

These fields are not native tool outputs; gather provenance from actual run logs, config attestations, and the reviewer. Never flip `UNKNOWN` to `false` solely on the basis of a 404 screenshot.

### 26.2. Time-Stamped Evidence Ledger

| Evidence ID | Source | Time/Scope | Conclusion Supported |
|---|---|---|---|
| E1 | Semgrep JSON | Commit/ruleset | String concat candidate |
| E2 | CodeQL SARIF | Commit/query pack | Taint path candidate if emitted |
| E3 | Repo config | Source SHA | Default flag false |
| E4 | Deployment manifest | Image/config digest | Declared version/flag |
| E5 | Runtime bean/mapping | Instance/replica/time | Handler absent/present |
| E6 | Authenticated HTTP controls | Identity/route/time | Verified reachable/unmapped |
| E7 | ZAP HTTP History | Target/build/time | Observed runtime traffic |
| E8 | Alternate-callsite review | Exact artifact | Additional invocation hypotheses |
| E9 | Patch + JUnit tests | Patched commit | Source fixed and behavior tested |
| E10 | CI gate/exception audit | Release/time | Pre-enablement governance |

### 26.3. Sample Developer Comment

> The scanner detected a data flow from `q` to a raw SQL sink in `LegacySearchService`; this is a code-level finding that must be addressed. Repository evidence of `features.legacy-search.enabled=false` only proves the default value—it does not verify all runtime deployments and callers. To assess current reachability, we need effective config/handler state, authenticated positive controls, and an inventory of alternate call paths. If confirmed disabled, we can mark **exposure reduced in declared scope**, yet the code still needs fixing/removal before re-enablement, or a time-bound exception with an owner. **Do not mark this finding FP solely because ZAP generated no alerts.**

### 26.4. Redaction and Privacy

Never paste HTTP Authorization headers, session cookies, production customer data, raw config secrets, or sensitive internal network topology into public tickets. ZAP History, CodeQL traces, and config snapshots can leak proprietary information; store them in restricted artifacts with ACL/TTL and put only aliases, digests, and minimal redacted evidence into dashboards.

## 27. Runbook for Handling Common Pushbacks

### 27.1. "We saw a 404 in staging—why is it still High?"

**Response:** A 404 only confirms that the specific request returned no data response. The High SAST finding rests on a raw SQL sink and an untrusted path in source; a staging 404 does not prove production, canary, or background callers cannot execute it. Record **deployment-scoped non-exposure** if the bean/flag is genuinely verified; still fix the source flaw before re-enabling or apply a time-bound risk acceptance.

### 27.2. "The feature flag defaults to false—who could turn it on?"

**Investigate:** Permissions to change feature configs, active profiles, Helm/ConfigMaps, secrets, CLI args, remote config servers, canary overrides, and operational history. If all you have is a screenshot of repo config, conclude `DEFAULT_OFF_ONLY`. Someone holding toggle permissions without requiring a code change makes future exposure significant.

### 27.3. "SecurityFilterChain blocks everything—it must be unreachable."

**Investigate:** Filter chain/matcher ordering, legitimate roles, service principals, internal routes, alternate network paths, accidental `permitAll` on another chain, and CORS unrelated to backend auth. Test **legitimate users** and business policies—not only anonymous requests. Never attempt auth bypass in production to prove a point; use explicit authorized QA accounts.

### 27.4. "CodeQL shows a path, but the route isn't registered—CodeQL is wrong."

**Investigate:** Do the source and sink of the CodeQL dataflow match the rule claim? If so, the detector may be right about a feasible path in one configuration; it does not assert the route is currently active. Only if a rule claims "always runtime reachable" and code proves impossibility across all supported states could that be an FP. **Do not read beyond the rule's actual claim.**

### 27.5. "Semgrep flagged string concatenation, yet the values are bound."

**Investigate:** Does the structural rule simply match `+` or assert untrusted input entering SQL syntax? Two constant literals concatenated and passed to `JdbcTemplate.query(sql, mapper, owner, q)` bind values safely; the SQLi claim may be an FP, while a coding-policy rule may still validly match. Record reason `SAFE_PARAMETER_BINDING_CONFIRMED` and add a negative fixture rather than disabling the whole ruleset.

### 27.6. "ZAP didn't see the URL—is that a false negative?"

**Investigate:** Does ZAP History show the request, are crawler route discovery/Context/API imports correct, and is the auth session/role valid? If the route was never scanned, mark `NOT_OBSERVED`/`COVERAGE_GAP`. Only if the tool was configured with a SQLi detection rule and **actually sent the required valid requests** yet missed known vulnerable behavior should you investigate a potential FN for that rule/capability.

### 27.7. "The code isn't even in the binary anymore—why is it still reported?"

**Investigate:** SAST scans source containing the code, whereas the build artifact omits the class. The source warning may remain accurate for repository hygiene even though deployment risk differs. Verify the exact artifact digest, all deployments, and packaging scopes; if genuinely decommissioned, close with disposition `REMOVED_FROM_ARTIFACT` or equivalent rather than claiming a tool error when the claim is strictly source-pattern based.

### 27.8. "We don't have time to fix this before release."

**Decision:** The risk owner confirms the feature is disabled in declared deployments, alternate entrypoints are reviewed, block-on-enable is enforced, and approval, expiry, and a fix/removal SLA are recorded. If evidence is insufficient, mark `REVIEW_REQUIRED`/`INCONCLUSIVE`; never assign FP to bypass a gate. Release risk decisions require an accountable owner, not just a developer.

### 27.9. "One passing feature-off test is enough."

**Counterargument:** That test only instantiates one Spring context using test properties. Production may load different configs, and canary/blue-green setups may diverge. You need *runtime* effective config/handler state and an instance inventory. You also need feature-on regression tests to ensure the code is not vulnerable if enabled.

### 27.10. "The patch removed SQLi, yet Semgrep still reports High."

**Investigate:** Compare the code diff, exact matched snippet, rule message, query-binding overload, known-vulnerable fixture, scanner version, and source SHA. If a new finding sits on a different raw SQL path, open a separate issue. If it matched constant literals, tune the rule with a negative fixture and mark FP against the SQLi claim. **Never treat a single heuristic as the sole oracle for fix verification.**

### 27.11. "All calls go through the controller—do we really need to check service callers?"

**Investigate:** Java call graph, dependency injection, listeners, scheduled tasks, RPC/CLI, reflection, test-only scope, and build artifacts. Concluding "no alternate callers" requires documented **search scope and limitations**, not merely `grep find(`. Watch out for method references, generic interface calls, and generated dispatch.

### 27.12. "Still 404 after a restart—that verifies the whole cluster."

**Counterargument:** One replica does not represent load balancers, canaries, or tenant-specific routing. Map all serving endpoints, per-replica config state, deployment rollout status, and sampling timestamp. If you cannot inspect every instance, record the coverage gap and enforce compensating controls against toggle/route exposure.

## 28. Control Cases to Avoid Wrong Conclusions

| Case | Available Evidence | Conclusion to Record |
|---|---|---|
| A | Repo flag false; no runtime config yet | `DEFAULT_OFF_ONLY`, reachability unknown |
| B | Pod A bean absent; Pod B unverified | `PARTIALLY_VERIFIED` |
| C | All serving replicas lack bean, auth controls pass | HTTP route disabled in snapshot; does not rule out non-HTTP |
| D | Ingress `404`, Spring handler exists internally | Network route/ingress blocked for test path; internal exposure remains |
| E | Anonymous `401`, authenticated admin `200` | Route reachable by authorized principal |
| F | GET `404`, POST mapping exists | Wrong method, not unreachable |
| G | ZAP passive scan made no request to route | `ROUTE_NOT_VISITED` |
| H | CodeQL path traverses logic branch impossible in all states | Candidate `PATH_INFEASIBLE`, needs formal/code proof |
| I | Feature-off context, yet queue listener invokes service | HTTP route disabled, sink still reachable via queue |
| J | Production image lacks controller/service | Deployment-scoped code absent, verify other versions |
| K | Source fixed via parameter binding, positive/negative tests pass | SQLi claim likely fixed under comparable evidence |
| L | Rule disabled/ignored, alerts drop to zero | `INCONCLUSIVE_COVERAGE` |
| M | Flag toggleable from dashboard outside Git | Future exposure guard/monitoring mandatory |
| N | Safe input returns 404 due to wrong service | `INVALID_TARGET_PROVENANCE` |
| O | Flag enabled for canary tenant A but not B | Partial reachability, do not report "always disabled" |
| P | Admin proxy has alternate route to same service | Alternate route exposure; expand analysis |
| Q | Comment says "feature never used" while operational logs show traffic | Conflicting evidence; investigate release config |
| R | High rule triggered on source concat of two literals | Review rule claim; possible FP for SQLi |
| S | Developer risk acceptance has no expiry | `UNAPPROVED_EXCEPTION` |
| T | DAST synthetic test confirms leak when feature on | Hazard confirmed in lab, not automatic proof of production exposure |

### 28.1. Falsification Practice

For every "unreachable" assertion, ask: **What, if true, would falsify this claim?**

- A config override sets it to true.
- One replica/canary has it enabled.
- Another route alias exists.
- A principal holds higher privileges.
- A non-HTTP consumer passes untrusted input.
- Another artifact version is still running.
- A runtime flag can change post-boot.
- A 404 comes from a reverse proxy rather than the app.
- A scanner never scanned the relevant file/method.

Design matching tests and monitors instead of only seeking evidence that confirms the initial assumption.

## 29. Practice Exercises and Critical Thinking Prompts

### Exercise 1 — Disambiguating "Unreachable"

Given four statements: "flag off," "method has no caller," "HTTP 403," "ZAP spider never reached route." Classify each under **deployment config, static feasibility, authorization, or scanner coverage**. Which one proves the code path cannot execute in any state?

### Exercise 2 — SAST High, DAST 0

Semgrep flags SQL string concatenation, CodeQL shows a source→sink path, and ZAP shows 0 alerts on staging. Write a three-sentence conclusion that **neither denies** the code hazard **nor exaggerates** runtime exploitability.

### Exercise 3 — Default-Off Is Not Effective-Off

Repo `application.properties` specifies false. Helm values specify true for canary. List the evidence to gather and the pre-release triage decision.

### Exercise 4 — Two Spring Contexts

Write `@SpringBootTest(properties=...)` for feature-off and feature-on. How should you assert the controller bean, known-good identity route, and legacy mapping?

### Exercise 5 — `401` Differs from `404`

An anonymous request to `/api/legacy/search` returns 401. The developer says "unreachable." Explain why an authenticated QA positive control is needed.

### Exercise 6 — Method Mismatch

GET returns 404/405, yet a POST handler exists in the API spec. Write a route inventory checklist and state a conclusion on GET-only evidence.

### Exercise 7 — SQLi in Source

Trace `@RequestParam q`, propagation, SQL concatenation, and `JdbcTemplate.query`. Does a feature guard make `q` safe under SQL semantics?

### Exercise 8 — Semgrep Structural vs. Taint

Rule `String $SQL = $A + $B` matches many files, including constant concatenation. Write a safe negative fixture and explain how PPV suffers when a rule claims too much.

### Exercise 9 — CodeQL Without a Path

The SQLi query produces no alert. Separate four causes: extraction, suite not executed, source/sink model, and genuine guard blocking taint. What evidence distinguishes them?

### Exercise 10 — Infeasible Path

A CodeQL path passes through mutually exclusive branch conditions. Present an evidence-backed argument to mark FP on the **path claim**; why is one runtime test missing the branch insufficient proof?

### Exercise 11 — Feature-On Lab

In H2 with four synthetic rows, user `an` searches `draft` expecting ID 1. When a Boolean test input returns IDs 1–4, what invariant was violated, and why are normal/no-match controls required?

### Exercise 12 — ZAP Proxy Bypass

Curl runs with `NO_PROXY=localhost`, and History records zero requests. Choose `DAST_NOT_OBSERVED`, verify `--noproxy ""`, and check network namespaces.

### Exercise 13 — Component vs. Endpoint

`LegacySearchController` is absent when the feature is off, yet `LegacySearchService` remains a bean. Write an inventory of alternate callers to review before declaring the sink unreachable.

### Exercise 14 — Queue Consumer

A `@KafkaListener` calls `service.find(message.owner(), message.query())`. With the controller disabled, can the High finding become an FP? Which ACLs and message trust boundaries must be checked?

### Exercise 15 — CVSS and Context

Rule severity is High and the deployment is currently disabled. Can you change severity to 0 solely due to HTTP 404? Propose a **technical severity / current exposure evidence** pair and an SLA-backed priority.

### Exercise 16 — Eight Replicas

7 pods have false, 1 pod has true. A staging ZAP request hits only a false pod. Design deployment inventory/route checks and explain why it is not globally unreachable.

### Exercise 17 — Config Changes Outside Git

An operations dashboard lets operators turn on the legacy feature. Design a **block-on-enable** security policy, owner approval, audit events, and automatic retesting.

### Exercise 18 — Remediation Routes

Choose among parameter binding, code decommission, and short-lived risk acceptance. State required evidence, CI checks, and qualifying conditions for each option.

### Exercise 19 — A Fake Fix

A developer removes the SQLi alert by adding an ignore path to `.semgrepignore`. What is your conclusion on the fix and quality gate?

### Exercise 20 — Constant Concatenation

Post-patch, SQL text concatenates two constant literals while `owner` and `q` are bound parameters. A structural rule still fires. Decide whether it is FP against the **SQLi claim** or TP against a **ban-on-concat policy**, and justify why.

### Exercise 21 — Build Artifact Differs from Source

SAST scans commit A while production runs an image built from commit B. Can A establish whether B is vulnerable or safe? What source-to-image provenance is needed?

### Exercise 22 — Audit Report

Populate `HIGH-LEGACY-SQLI-007` with source SHA, image/config hashes, rule IDs, effective flag, bean state, ZAP history, alternate callers, and reviewer decision. Keep `UNKNOWN` wherever evidence is missing.

### Exercise 23 — Positive Controls

A feature-off 404 test passes, yet `/api/whoami` also returns 404. Why is this a test harness or target mismatch rather than reachability proof?

### Exercise 24 — Risk Acceptance Case

The risk owner defers fixing for 14 days while the feature is verified off. Draft the exception: owner, approval, expiry, guard blocking enablement, evidence scope, and review trigger.

### Exercise 25 — Comparative Scans

Post-patch, Semgrep has no match and CodeQL shows no path. List at least 5 conditions across tool, rules, source, DB, and positive fixtures required to treat the scans as comparable.

### Exercise 26 — DAST Within Authorized Scope

The production route is not approved for injection payloads. Propose how to verify route registration/auth via **safe requests**, using an isolated feature-on lab for SQLi semantic testing.

### Exercise 27 — Inconsistent SecurityFilterChains

One security filter chain protects the legacy API, while another matches a broader alias route. Explain how to verify matcher ordering, authorized principals, and bypass assumptions without exploiting production.

### Exercise 28 — Compiler-Eliminated Dead Code

An `if (false)` branch holds SQL concatenation, compiled out of the artifact with no alternate callers. Write verdicts under two rule claims: "concat syntax in source" and "exploitable taint path in deployed app."

### Exercise 29 — Runtime Flag vs. Startup Condition

Compare `@ConditionalOnProperty` with per-request `featureFlags.isEnabled()`. When a config dashboard changes a value without restart, which type reflects immediately? State assumptions to verify.

### Exercise 30 — Executive Decision Summary

In at most eight sentences, state **finding claim, source evidence, reachable configurations, current deployment evidence, alternate callers, severity/priority, decision owner, and retest triggers**. Avoid writing "not detected so definitely safe."

## 30. Handover Checklist for a High Finding Claimed Unreachable

### 30.1. Scanner and Source Evidence

- [ ] Recorded exact repo, source commit SHA, branch, and scan run ID.
- [ ] Captured tool/engine version, rule ID, query suite, and ruleset digest.
- [ ] Rule claim distinguishes structural policy from taint/dataflow exploitation path.
- [ ] Primary location, source, propagation, and SQL sink reviewed.
- [ ] Required Java classes/methods parsed/extracted by Semgrep/CodeQL.
- [ ] No hidden parser/extractor errors or timeouts.
- [ ] If CodeQL emits no path, recorded `NOT_OBSERVED` rather than inventing a flow.
- [ ] If Semgrep structural match, checked potential FP on constant literals.
- [ ] Preserved High severity at its source instead of twisting it into "exploitable now."
- [ ] Known-vulnerable positive fixture still detected after rule/model edits.

### 30.2. Code and Path Feasibility

- [ ] Defined exact meaning of "unreachable" (logic, bean, route, auth, network, scanner).
- [ ] Verified `@ConditionalOnProperty`/profiles/bean registration in relevant contexts.
- [ ] Distinguished startup conditional beans from per-request runtime feature flags.
- [ ] Did not treat `401`/`403` as an impossible path.
- [ ] Did not treat an isolated `404` as handler absence.
- [ ] Included authenticated positive control against known-good route such as `/api/whoami`.
- [ ] If claiming an impossible path, predicates/call graph and assumptions reviewed.
- [ ] Checked custom source/sink wrappers, reflection, and generated dispatch where relevant.
- [ ] Checked whether `LegacySearchService` has alternate callers.
- [ ] Queue/listener/scheduled/RPC/admin paths have assigned owners and scopes.
- [ ] Test-only callsites separated from deployed-runtime calls.

### 30.3. Deployment and Runtime Reachability

- [ ] Source version matches deployed image/artifact digest.
- [ ] Verified effective flag, profiles, CLI/env/config store overrides.
- [ ] Did not rely solely on repo default configuration.
- [ ] Inventoried all serving replicas/regions/canaries in declared scope.
- [ ] If mixed states exist, did not record "globally disabled."
- [ ] Verified authorized identity/role/tenant for the route.
- [ ] Verified HTTP method/path and ingress/rewrite mapping.
- [ ] Distinguished route not mapped from route not visited by ZAP.
- [ ] ZAP HTTP History/request list holds evidence from exact build/run.
- [ ] Did not use ZAP passive zero alerts as false-positive proof.
- [ ] If some deployments could not be checked, marked `REACHABILITY_PARTIAL`/`INCONCLUSIVE`.
- [ ] Did not send SQLi payloads outside isolated/scope-approved labs.
- [ ] Runtime evidence includes timestamps, config hashes, and limitations.

### 30.4. Triage, Severity, Remediation, and Governance

- [ ] Logical finding created with Semgrep/CodeQL/ZAP observations linked.
- [ ] TP/FP adjudicated **against the rule claim**, not intuition about priority.
- [ ] Did not reclassify a valid code-level flaw as FP solely because current flag is off.
- [ ] Technical severity and current exposure/priority recorded separately.
- [ ] Priority reduction backed by evidence and risk owner approval.
- [ ] Expiry and event triggers configured to reopen if flag/routing/artifact changes.
- [ ] Feature enablement blocked while unresolved High issue exists per policy.
- [ ] Patch uses prepared statements / bound parameters, not blacklists.
- [ ] If decommissioned, verified removal from build artifact and all callers.
- [ ] Normal service behavior and owner invariants tested post-patch.
- [ ] Feature-off/feature-on context tests include positive controls.
- [ ] Comparable Semgrep/CodeQL scans use matching revisions/rulepacks/modes.
- [ ] Targeted ZAP/API retests use exact synthetic test identities and target build.
- [ ] Did not reuse stale CodeQL databases or ZAP History as after-fix evidence.
- [ ] Accepted risks include approval, expiry, compensating controls, and owner.
- [ ] Reviewer and reason code recorded clearly for every suppression/FP/closure.
- [ ] Evidence redacted and stored with restricted ACL/TTL.
- [ ] Mandatory CI jobs not bypassed into PASS.
- [ ] Did not declare `FIX_VERIFIED` without verifying source, runtime, and appropriate coverage.

## 31. Summary: "Unreachable" Requires Scope and Evidence

A high-severity finding on an allegedly unreachable path is a classic situation where **static analysis** and **dynamic testing** observe different layers of a system.

```text
SAST: is there a code weakness / modeled source-to-sink path?
   ↓
PATH FEASIBILITY: could this path execute under any valid condition?
   ↓
BEAN/ROUTE REGISTRATION: is the HTTP handler present in this context?
   ↓
DEPLOYMENT: which version/config/replicas actually serve traffic?
   ↓
ACCESS: who can reach it via auth/network/alternate entrypoints?
   ↓
DAST: what behavior is observed in approved tests and scope?
   ↓
DECISION: FP for claim / valid but currently disabled /
          reachable High risk / inconclusive
   ↓
ACTION: fix, decommission or governed time-limited exception
   ↓
VERIFICATION: comparable source scans and controlled runtime retest
```

In this lesson's Spring Boot case, `@ConditionalOnProperty` can keep **the controller unregistered when the flag is false in the verified startup context**. That **does not make raw SQL concatenation safe** and **does not prevent** alternate callers from reaching the service. Semgrep can locate the pattern and CodeQL can model the taint path; ZAP not seeing the endpoint when disabled or uncrawled **does not refute** the source weakness. Each tool contributes **a different piece of evidence**.

A mature decision might read: **"Code-level finding is valid; the HTTP route is currently disabled across verified deployments; remediate SQLi before enabling the flag; risk exception carries an owner and expiry; block-on-enable enforced automatically."** Another valid decision—if the source query actually uses parameterization and the rule misfired against its claim—might be: **"Proven false positive; recommend rule tuning and adding a safe negative fixture."** Both are sound **when backed by evidence matching the claim**, never by a lone HTTP 404 or dashboard color.

**Final principle:** *Severity tells you what warrants attention; reachability evidence tells you which paths exist; exploitability/impact tells you the risk when active; governance and remediation determine the action.* Whenever one layer is unknown, record **`INCONCLUSIVE`** instead of "not detected, therefore safe." That is how **Semgrep, CodeQL, OWASP ZAP, and CI/CD** work together to handle High findings honestly and auditably.

## References

- [OWASP Application Security Verification Standard (ASVS)](https://owasp.org/www-project-application-security-verification-standard/) — defines security controls and application verification conditions.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — testing HTTP behavior, authentication, authorization, injection, and evidence.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — prepared statements and parameter binding, not blacklists.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — object/function/field-level authorization when assessing API exposure.
- [MITRE CWE-89](https://cwe.mitre.org/data/definitions/89.html) — SQL injection weakness and common root causes.
- [Spring Boot Conditional Annotations](https://docs.spring.io/spring-boot/reference/features/developing-auto-configuration.html) — conditional configuration and bean registration behavior.
- [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — property sources, profiles, and effective configuration.
- [Spring Framework Web MVC](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller.html) — controller/request mapping semantics.
- [Spring Security Reference](https://docs.spring.io/spring-security/reference/) — security filter chain, authentication, method/route policies.
- [Spring Boot Testing](https://docs.spring.io/spring-boot/reference/testing/) — integration tests, contexts, and property overrides.
- [Spring Framework JDBC](https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html) — `JdbcTemplate`/parameter binding behavior.
- [Semgrep Documentation](https://semgrep.dev/docs/) — SAST rule authoring, taint analysis, CI modes, and result interpretation.
- [Semgrep Rule Syntax](https://semgrep.dev/docs/writing-rules/rule-syntax) — structural pattern matching and metavariables.
- [CodeQL Documentation](https://codeql.github.com/docs/) — code databases, analysis, source-to-sink paths.
- [CodeQL Data Flow Analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) — local/global dataflow, taint, barriers, and library models.
- [CodeQL CLI Manual](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual) — database creation, query suites, SARIF, and actual scanner capabilities.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — local proxy, Context, HTTP History, active/passive rules, and authentication.
- [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/) — reproducible scan jobs and reports in CI.
- [FIRST CVSS](https://www.first.org/cvss/) — technical severity classification and impact/exposure conditions; verify scoring version.
- [OASIS SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — finding format, `codeFlows`, and locations.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — identifying, governing, remediating, and verifying vulnerabilities in the SDLC.

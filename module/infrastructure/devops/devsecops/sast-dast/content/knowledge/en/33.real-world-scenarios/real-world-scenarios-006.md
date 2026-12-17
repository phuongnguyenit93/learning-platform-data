# The Same Bug Appears Across Multiple Tools and Multiple Deployments

## 1. Context: Do Ten Alerts Mean Ten Vulnerabilities?

A hypothetical SaaS company's **Orders API** service exposes a keyword order-search endpoint. The DevSecOps team runs **Semgrep** on pull requests, **CodeQL** on the main branch, and **OWASP ZAP** on staging. After a deployment, the alert board lists many nearly identical rows: Semgrep flags direct SQL string concatenation, CodeQL traces data from an HTTP parameter to a JDBC query, and ZAP records a suspicious response while probing the search parameter. Within the same week, **staging**, **canary**, and **production** are running different versions.

If you sum every alert, operations reports "10 vulnerabilities." If you blindly merge them and close one ticket once staging is patched, the dashboard claims "100% resolved." **Both approaches fail** without verifying which signals share a root cause, which are independent issues, which builds actually contain the flawed code, and which environments are already running the fix.

This scenario belongs to the **Real-World Scenarios** chapter, lesson **"The Same Bug Appears Across Multiple Tools and Multiple Deployments"** of the **DEVSECOPS_SAST_DAST** module: distinguishing SAST from DAST, verifying vulnerabilities with Semgrep, CodeQL, and OWASP ZAP, and integrating checks into CI/CD. It presents an **end-to-end case study** rather than merely listing individual scanner features.

> **Safety and reliability:** All domains, IDs, builds, logs, and figures are simulated; no live tests were executed. Run active DAST exclusively in authorized staging/labs using harmless fixtures. Never use SQL payloads to read unauthorized data, and never scan production or canary without explicit authorization. In production, rely on deployment/configuration provenance, approved read-only functional checks, and owner verification.

### Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **raw result**, **alert instance**, **canonical finding**, **root cause**, **affected deployment**, and **remediation task**.
2. Prove when Semgrep, CodeQL, and ZAP reflect **the same flaw** and when they must remain separate.
3. Maintain an evidence chain from source commit, scanner run, and HTTP request to the running build.
4. Reconcile deployments via **immutable artifact digests**, not merely tags or environment names.
5. Define deduplication criteria that preserve security impact across roles, API routes, and tenants.
6. Distinguish **SAST confidence**, **DAST runtime observation**, and **verified security impact**.
7. Verify SQL injection safely in a lab using benign data and checks without treating a warning as exploit proof.
8. Track fixes, merges, builds, deployments, and per-environment retests.
9. Design quality gates and reports capturing coverage, health, unresolved findings, and residual risk.
10. Analyze false positives, false negatives, reappeared alerts, stale reports, and scanner upgrade impacts.
11. Count canonical issues and deployment exposures across distinct metrics.
12. Hand off triage records, provenance, regressions, and owner-assigned tasks.

## 2. Simulated Scenario: Orders Search

The mock service exposes an operation:

```http
GET /api/v2/orders/search?q=blue&limit=10 HTTP/1.1
Host: staging.orders.example.test
Authorization: Bearer <synthetic-lab-token>
Accept: application/json
X-Test-Run-Id: CASE-MULTITOOL-006
```

This is an illustrative request against an `example.test` domain, not a live public endpoint. Authenticated users may search **only orders within their own tenant**. Written in Java/Spring JDBC, the service invokes a shared query layer. Parameter `q` from the URL must be treated as **data**, never SQL syntax.

Components involved:

| Component | Role | Boundary |
|---|---|---|
| `OrdersController.search` | Accepts `q`, performs basic syntactic validation. | User-controlled input. |
| `OrderSearchService.search` | Resolves tenant and executes search. | Authorization/business policy. |
| `OrderRepository.search` | Runs JDBC statement. | SQL interpreter/sink. |
| API gateway | Routes requests; may enforce WAF/rate limits. | Does not replace backend checks. |
| Database | Holds lab synthetic orders, tenants A/B. | Data isolation. |
| CI | Semgrep/CodeQL scan source per commit. | Static evidence. |
| Staging ZAP | Sends requests via test accounts and fixtures. | Runtime evidence. |

### 2.1. A Hypothetical Root Cause

The vulnerable revision contains (simplified):

```java
// INTENTIONALLY UNSAFE CODE — for understanding the finding only.
// Never run with real data or copy to production.
public List<Order> search(
        Connection connection, String tenantId, String query)
        throws SQLException {

    String sql =
        "SELECT id, tenant_id, title FROM orders " +
        "WHERE tenant_id = '" + tenantId + "' " +
        "AND title LIKE '%" + query + "%'";

    try (Statement statement = connection.createStatement();
         ResultSet results = statement.executeQuery(sql)) {
        return mapOrders(results);
    }
}
```

**Root cause:** `query` arrives from an HTTP parameter, is concatenated into an SQL string, and passes to `Statement.executeQuery`. Creating a statement after string concatenation offers zero protection against **SQL injection**. If `tenantId` is also concatenated, that adds a second risk surface; even when tenant ID comes from a server-validated session, parameterizing both values remains standard practice.

**Do not jump immediately to real-world impact:** cross-tenant access potential, DB dialect, DB account privileges, gateway behavior, upstream escaping, and runtime variations all require verification. A suspicious snippet alone never proves exploitability.

## 3. Two Evidence Streams: Source and Runtime

```mermaid
flowchart LR
    I["HTTP q parameter"] --> C["OrdersController"]
    C --> S["OrderSearchService"]
    S --> R["OrderRepository.search"]
    R --> DB[("JDBC database")]
    SG["Semgrep scan"] -. "Rule/code match" .-> R
    CQ["CodeQL analysis"] -. "Potential source-to-sink path" .-> S
    Z["ZAP authorized staging"] -. "Runtime request/response" .-> C
    DEP["Deployment manifests"] -. "Commit/digest mapping" .-> C
    TRI["Canonical issue record"] --> SG
    TRI --> CQ
    TRI --> Z
    TRI --> DEP
```

SAST operates on **source** and, depending on tool capability, matches patterns or dataflows; DAST observes **HTTP behavior of a running deployment**. Deployment provenance bridges these two evidence streams.

### 3.1. What to Keep Distinct

| Evidence | Can Support | Does Not Prove Alone |
|---|---|---|
| Semgrep rule match | Code matches a suspicious pattern. | Input is user-reachable across all runtime paths. |
| CodeQL path | Dataflow path exists from source to sink per query/model. | All preconditions hold or exploit succeeds. |
| ZAP alert | Runtime responded anomalously to test on a specific host/build. | Every deployment or tenant shares identical behavior. |
| Gateway WAF block | An edge control blocked a test request. | Backend code is patched. |
| Merged pull request | Source branch contains the fix. | Fix is currently running in canary/production. |
| Container tag `release-2.4.8` | Operational label exists. | Artifact is immutable and matches scanned commit. |
| Image digest + SBOM | Specific artifact identity proof. | Runtime configs do not diverge. |
| Valid staging retest | Flaw no longer reproduces within tested staging scope. | Canary/production are necessarily safe. |

## 4. Scenario Timeline

Times are illustrative in **UTC**:

| Milestone | Event | Evidence |
|---|---|---|
| 2026-11-02 | Build `2.4.7` built from commit `c47`, image digest `sha256:img47`. | Signed/attested CI build record. |
| 11-03 08:10 | Semgrep on `c47` alerts in `OrderRepository.search`. | SAST run `SG-301`. |
| 11-03 08:25 | CodeQL on `c47` traces dataflow from `q` to `executeQuery`. | CodeQL run `CQ-771`. |
| 11-03 10:00 | Staging deploys image `sha256:img47`. | CD manifest. |
| 11-03 11:30 | Lab ZAP scans staging with test user/fixtures; raises runtime alert to verify. | `ZAP-421`. |
| 11-04 | Canary runs same `sha256:img47` without active scanning. | Deployment image digest verified. |
| 11-04 | Production runs `2.4.6`, digest `sha256:img46`. | Provenance exists; code impact unchecked. |
| 11-05 | AppSec verifies single root cause; creates canonical issue `SEC-184`. | Triage + correlation log. |
| 11-07 | Fix `c48` merged, builds `2.4.8` digest `sha256:img48`. | CI run and patch. |
| 11-08 | Staging deploys new build; SAST and staging regression pass. | `SG-315`, `CQ-790`, `ZAP-438`, test assertions. |
| 11-08 | Canary still runs `sha256:img47`. | CD inventory. |
| 11-10 | Canary updates to `sha256:img48`, runs approved read-only/telemetry checks. | Deployment + verification records. |
| 11-10 | Production still on `sha256:img46`; classification lacks evidence. | `EXPOSURE_UNKNOWN`, owner follow-up. |

This is **not** data from a real company. Digests like `sha256:img47` are symbolic labels; real Docker/OCI digests are full 64-hex-character SHA-256 hashes.

### 4.1. Why the Timeline Matters

Merging fix `c48` on Nov 7 does not resolve the finding across all three environments:

- Source/`main`: updated; SAST must rerun.
- Staging: new build deployed and retested.
- Canary: still running the old build on Nov 8.
- Production: running a different version requiring separate code/dependency inspection and policy.

**An issue can be `source fixed` while still carrying `deployment exposure outstanding`.** Never flatten everything into one `fixed: true` boolean.

## 5. Separating Three Identification Levels

| Level | Question | Counting Unit |
|---|---|---|
| **Tool observation** | What did which scanner see on which run? | Raw Semgrep result, CodeQL path, ZAP alert. |
| **Canonical security issue** | Which shared control flaw requires fixing? | `SEC-184`. |
| **Deployment exposure** | Where is the artifact/config running, and is it still exposed? | `SEC-184 × staging/canary/production × digest`. |

Relationship model:

```text
Canonical issue SEC-184
  Root cause: unsafe construction of SQL in OrderRepository.search
  Observations:
    Semgrep SG-301: rule match at repository line
    CodeQL CQ-771: user input q -> SQL sink
    ZAP ZAP-421: suspicious runtime behavior on staging
    Manual LAB-012: authorized fixture-level verification
  Deployment exposures:
    staging sha256:img47 -> confirmed affected before fix
    canary sha256:img47 -> code-likely affected; runtime validation scoped
    production sha256:img46 -> unassessed/unknown until provenance review
    staging sha256:img48 -> fixed and regression-verified
```

One **canonical issue** links to many tool observations and many deployment exposures. Tool alert count, issue count, and exposed environment count are **three distinct KPIs**—never add them together.

## 6. Sample Input Data from Three Tools

Suppose after noise filtering, we have:

| Observation ID | Tool | Build / Target | Rule / Route | Initial State |
|---|---|---|---|---|
| SG-301 | Semgrep | `c47` | `java.sql.string-concat` at repository | Likely pattern. |
| SG-302 | Semgrep | `c47` | Custom rule flagging same sink via helper method | Candidate duplicate. |
| CQ-771 | CodeQL | `c47` | User-controlled `q` → JDBC sink | Dataflow alert. |
| CQ-772 | CodeQL | `c47` | Additional dataflow path to **same sink** | Candidate same root cause. |
| ZAP-421 | ZAP | Staging `img47` | `GET /orders/search?q=...` | Suspicious runtime alert. |
| ZAP-422 | ZAP | Staging `img47` | Same route/param under another session | Candidate duplicate, verify. |
| REV-012 | Manual review | `c47`, staging `img47` | Code + approved fixture | Correlation evidence. |
| GATE-014 | API gateway | Canary `img47` | Request rejected by WAF | Compensating control; not fix. |

All IDs and rule names are **synthetic**. Do **not** assume `SG-301` or `CQ-771` are official tool rule IDs or expect identical counts when running real rules.

### 6.1. Verify Before Merging

- Do SG-301 and SG-302 genuinely target the exact same `executeQuery` sink/method?
- Do CQ-771 and CQ-772 share the same source-to-sink endpoint or represent paths with different root causes?
- Do ZAP-421 and ZAP-422 share the same endpoint, param, role, tenant, build, and behavior?
- Was GATE-014 merely a WAF denial, revealing nothing about whether the backend handles input safely?
- Is any report stale, failed, or from a different build?
- Have URLs/roles/tenants crossing **different authorization boundaries** been kept distinct?

Only afterward attach **`duplicate`/`corroborating evidence`** links. Keep raw rows intact without deleting original results.

## 7. When Do Multiple Alerts Form One Canonical Finding?

An auditable heuristic:

1. **Same violated security boundary:** untrusted search string treated as SQL syntax.
2. **Same sink and fix mechanism:** `OrderRepository.search` builds SQL by concatenation; fixed via bound parameters.
3. **Same code ownership:** one owning team and one direct code patch.
4. **Matching artifact lineage:** SAST on `c47` and DAST against a build of `c47`.
5. **Matching test conditions:** ZAP request reached the exact handler with valid role/tenant/fixture.
6. **Consistent evidence:** source map, runtime trace, and release manifest align.
7. **Split when different:** distinct sinks, policies, sensitive data classes, or independent remediations.
8. **Reviewer retains split/merge control:** links record confidence, rationale, and audit trail.

**Rule:** "Same CWE" or "same URL" is **not enough**. Two SQLi flaws at two query sinks are two canonical findings if patched independently, even though both share CWE-89.

## 8. When Must You Never Merge?

| Similar-Looking Alerts | Why Keep Separate |
|---|---|
| SQLi in `searchOrders` and in `exportInvoices` | Different sinks, functions, and remediation ownership. |
| BOLA on `/orders/{id}` and `/payments/{id}` | Different object policies and data impact. |
| Param `q` on old production and new staging | Same root cause, yet **exposure per deployment** must stay separate. |
| CodeQL flags test code, Semgrep flags production source | Non-equivalent scope/assets. |
| ZAP alert via WAF vs. backend code flow | WAF behavior may be a separate issue or false attribution. |
| XSS in email template vs. browser-rendered page | Different output contexts and encoding sinks. |
| Two endpoints sharing a library with different authz/DB privileges | May warrant separate manifestations/risk records despite shared patch. |
| Same endpoint with two independent taint sources hitting two sinks | Needs evidence before deciding to split. |

**Deduplication must never obscure prioritization for high-exposure environments.** You can track one root-cause patch alongside multiple remediation/deployment tasks.

## 9. Why Fingerprints Are Not Absolute Keys

SARIF `ruleId`, `partialFingerprints`, and file paths help platforms track alerts across edits; they are not the absolute definition of a vulnerability. Refactoring can move `OrderRepository.java:102` to `OrderSearchRepository.java:158` while sink and risk stay identical.

Correlation logic should weigh:

- Repository and component ownership.
- Canonical rule class, and CWE where appropriate.
- AST/function/dataflow/source/sink context.
- File rename/move/line history across commits.
- Vendor-provided stable alert IDs when present.
- Runtime route/method/parameter and principal/tenant.
- Artifact digest, branch, and deployment environment.
- Reviewer decisions tied to matching-logic version.

Never overwrite fingerprints or delete event logs just to make dashboards tidy. If a tool upgrade replaces `SG-301` with `SG-999`, log **`POTENTIAL_REKEY`** and verify before reporting a bug fixed and newly introduced.

## 10. SAST Does Not Bind Automatically to Running Environments

When Semgrep/CodeQL scans commit `c47`, it analyzes a **source tree** and configs. Linking that to a running deployment requires verifying the chain:

```mermaid
flowchart LR
    SRC["Commit c47"] --> CI["Reproducible CI build"]
    CI --> ART["OCI image digest img47"]
    ART --> DEP1["Staging deployment"]
    ART --> DEP2["Canary deployment"]
    DEP1 --> T1["DAST runtime evidence"]
    DEP2 --> T2["Approved read-only/telemetry evidence"]
```

Prove:

1. Build record binds exact commit, submodules, and dependencies.
2. Artifact digest belongs to the released image.
3. Deployment actually runs that digest, not a mutable tag.
4. Entry points and relevant code paths exist in the packaged artifact/config.
5. Runtime flags, DB privileges, edge policies, and auth conditions affecting exploitability.
6. Sidecars/gateways/proxies that can introduce or mask alerts.
7. Traffic split / canary ratio when multiple replicas/revisions run concurrently.
8. Scan report belongs to that exact commit, not a stale cache.

**SBOMs and signed provenance** help, yet do not replace runtime validation; a binary containing a vulnerable method is not automatically reachable by every production request.

## 11. Impact Differs by Environment

| Deployment | Simulated Digest | Exposure | Evidence | Classification on Nov 4 |
|---|---|---|---|---|
| Staging | `img47` | Test accounts and synthetic data only | ZAP + worker logs + matching digest | `CONFIRMED_IN_LAB`. |
| Canary | `img47` | Subset of user/test traffic per rollout | Shared digest; WAF denies; no active probe | `CODE_AFFECTED_RUNTIME_UNVERIFIED`. |
| Production | `img46` | Likely public/customer traffic | Different version; source lineage unverified | `UNKNOWN_REQUIRES_REVIEW`. |

Never mark `production vulnerable` merely because staging failed: production may run different code. **Nor mark production safe** because it went unscanned. Both leaps exceed the evidence.

### 11.1. Minimum Deployment Metadata

```yaml
# Internal case-study schema, not a GitOps/OCI standard.
deployment_observation:
  service: "orders-api"
  environment: "canary"
  deployment_id: "canary-rollout-20261104"
  image_digest: "sha256:<full-real-digest-required>"
  source_commit: "c47-example"
  config_revision: "<config-sha>"
  authn_policy_revision: "<policy-sha>"
  gateway_revision: "<gateway-sha>"
  rollout_percentage: "10% (example, must verify)"
  observed_at_utc: "2026-11-04T11:00:00Z"
  evidence_ref: "<restricted-deployment-manifest>"
  state: "CODE_AFFECTED_RUNTIME_UNVERIFIED"
```

`<...>` are placeholders; real records need full digests and commit SHAs. Never guess rollout percentages when schedulers or traffic routers split traffic dynamically.

## 12. Reading Semgrep Findings Without Jumping to Conclusions

A Java Semgrep rule may match SQL string concatenation or, with taint mode, trace dataflow depending on rulepack/engine. On the sample code:

- `Statement.executeQuery(sql)` is the query execution site.
- `sql` concatenates two parts, with `query` user-controlled.
- SAST highlights string building without necessarily inspecting auth sessions.
- Pattern rules may alert on **safe constant** SQL strings; source triage is required.
- A custom rule matching only `executeQuery` can raise many FPs when parameterization happens elsewhere.
- Local `semgrep scan` and platform `semgrep ci` differ in targeting, engines, and exit semantics.

**Minimum review steps:**

1. Capture Semgrep version, engine, rule ID/version, and config digest.
2. Capture repo commit and languages/targets.
3. Read matched code context and data origins.
4. Confirm the file is not out-of-scope test/generated/vendor code.
5. Check for ignores, timeouts, skips, or incomplete scans.
6. Link source–sink to the canonical issue once evidence holds.
7. If false positive, preserve verdict and narrow logic exceptions.
8. Never disable all SQLi rules just to trim duplicate alerts.

References: [Semgrep CLI Reference](https://semgrep.dev/docs/cli-reference), [Semgrep rules](https://semgrep.dev/docs/writing-rules/overview).

## 13. Reading CodeQL Paths vs. Semgrep Matches

CodeQL's Java query pack provides data-flow queries including SQL injection checks. In the simulated case, it may trace:

```text
Source: parameter q at OrdersController.search
    -> OrderSearchService.search(query)
    -> OrderRepository.search(query)
    -> SQL string built by concatenation
Sink: Statement.executeQuery(sql)
```

**This is an illustrative dataflow**, not a promise that a given CodeQL version hits exact methods/lines without proper extractors/models. Check:

- Did `database create` extract all Java/Spring code?
- Do query pack/version and analysis category match?
- How does the CodeQL path explain source → sink?
- Is there an actual sanitizer/validator in a layer unmodeled by the query?
- Are there multiple paths to one sink or multiple independent sinks?
- Are results on `main` or an unmerged PR branch?
- Does SARIF contain complete `ruleId`, `locations`/`codeFlows`, and result identifiers?
- Were there query timeouts, extraction errors, or failed report uploads?

**Two paths to the same sink** may be two equivalent trajectories of **one root cause**, or two distinct trust boundaries. Deduplicate semantically, not by path counts.

Sources: [CodeQL code scanning](https://docs.github.com/en/code-security/code-scanning/introduction-to-code-scanning/about-code-scanning-with-codeql), [CodeQL query help for Java](https://codeql.github.com/codeql-query-help/java/).

## 14. OWASP ZAP for Runtime: What Fact Was Actually Observed?

On **authorized staging** using fake data, testers prepare:

- User Alice in tenant `north`, Bob in tenant `south`, plus admin if needed.
- Two synthetic order fixtures and owner-confirmed expected outputs.
- Route `GET /api/v2/orders/search` with valid `q`.
- Read-only query baseline capturing status, Content-Type, and response shape.
- Gateway + app logs with correlation IDs and redacted tokens.
- Owner-approved safe validation tests; zero payloads seeking unauthorized data.

A ZAP alert claiming SQLi or anomalous behavior is **scanner suspicion evidence**. To verify:

1. Confirm target build `img47` and exact route.
2. Verify Alice's session via protected `/me`.
3. Confirm requests reached the backend handler, not just WAF or login pages.
4. Read redacted request/response evidence, rule ID, risk, and confidence.
5. Run positive/negative controls using allowed synthetic inputs.
6. Inspect server logs for error details or query parameter binding via approved tracing.
7. Cross-check code sinks and SAST paths; never conclude from a bare 500.
8. Separate `SCANNER_ALERT`, `RUNTIME_ANOMALY`, and `VERIFIED_SECURITY_FINDING`.

**There is no need to place data-exfiltrating SQL injection payloads in this document** to achieve the learning goal. Detailed exploit testing requires separate explicit authorization from the system owner.

## 15. ZAP Risk/Confidence and Business Impact Are Separate Axes

| Axis | Source | Example |
| --- | --- | --- |
| Rule classification | ZAP alert `pluginId`, `risk`, `confidence` per version | "SQL Injection candidate — High risk / Medium confidence." |
| Evidence quality | HTTP request/response, valid session, backend trace | "Verified request reached exact query path." |
| Exploit prerequisites | User role, input reachability, deployment, network | "Only authenticated users can invoke search." |
| Business impact | Data sensitivity, tenant breach, DB privileges, SLA | "Potentially affects cross-tenant order data; unproven." |
| Remediation ownership | Source component and deployment pipeline | "OrderRepository owner + CD owners." |

**ZAP High risk ≠ proven Critical exploit.** Semgrep or CodeQL severity labels likewise never replace runtime evidence and asset context. Record a dedicated triage decision.

## 16. A WAF Blocking Probes Does Not Fix the Code

In canary, a gateway rule blocks a probe pattern with `403`. That is a **compensating control**; `OrderRepository.search` still holds unparameterized SQL in artifact `img47`.

Proper reporting:

```text
Canonical issue SEC-184: OPEN
Source risk in c47/img47: confirmed from code lineage
Canary exploitation under tested edge path: blocked/unknown
Compensating control: gateway rule GATE-014
Control validation: limited to approved tested path
Residual risk: alternate route/bypass/reconfiguration still needs review
Remediation required: parameterized SQL in code + rollout
```

Never delete a finding because the WAF returned a `403` once. Conversely, do not assert maximum exploitability if only static evidence exists and the WAF blocks testing.

## 17. Runtime Attribution: Did ZAP Actually Reach the Right Backend?

An HTTP response can come from:

- CDN cache.
- API gateway.
- WAF.
- Login redirect.
- Service mesh proxy.
- Application worker.
- Even a different mock fixture server.

Correlate request IDs across layers:

```text
CI target:      orders-api staging / build img47
ZAP request:    CASE-MULTITOOL-006-REQ-17
Gateway log:    forwards to orders-api service instance 7
App trace:      controller.search -> repository.search
DB trace:       query execution with safe diagnostic metadata
ZAP response:   application/json from intended app
```

These lines are **illustrative data**; never log raw tokens or SQL parameters containing sensitive data. If app traces are missing and only a WAF block appears, verdict is `EDGE_BLOCKED / BACKEND_NOT_REACHED`, never `FIXED`.

## 18. When Is Evidence Sufficient for a Canonical Issue?

Use three tiers:

| Tier | Content | Conclusion |
|---|---|---|
| **Suspected** | Isolated Semgrep/CodeQL or ZAP alert, uncorrelated | Candidate issue, triage required. |
| **Correlated** | SAST source/sink, build digest, ZAP route, and trace align | Same root-cause evidence strengthened. |
| **Verified** | Owner/tester confirms property violation per policy on authorized fixtures | Canonical finding verified in bounded scope. |

Pipelines may elevate confidence from `SUSPECTED` to `CORRELATED`, yet **must never auto-promote to `VERIFIED`** without verifying impact preconditions. Confidence increases with corroborating evidence, not by summing three tools' risk scores.

## 19. Canonical Finding Records Must Preserve All Links

Internal record example:

```yaml
# Illustrative triage data model, not a native scanner schema.
canonical_finding:
  id: "SEC-184"
  title: "Unsafe SQL construction in Orders search"
  security_property: "Untrusted q must not alter SQL syntax"
  cwe: "CWE-89"
  owner: "orders-api-team"
  affected_component: "OrderRepository.search"
  sink: "java.sql.Statement.executeQuery"
  first_observed_at_utc: "2026-11-03T08:10:00Z"
  state: "OPEN_CONFIRMED_IN_STAGING"
  confidence: "HIGH_AFTER_MANUAL_CORRELATION"
  risk_priority: "P1_PENDING_ENV_REVIEW"
  linked_observations:
    - {source: semgrep, id: "SG-301", commit: "c47"}
    - {source: semgrep, id: "SG-302", commit: "c47"}
    - {source: codeql, id: "CQ-771", commit: "c47"}
    - {source: codeql, id: "CQ-772", commit: "c47"}
    - {source: zap, id: "ZAP-421", deployment: "staging-img47"}
    - {source: zap, id: "ZAP-422", deployment: "staging-img47"}
  validated_manifestations:
    - "GET /api/v2/orders/search?q (staging; synthetic tenant)"
  deployment_exposures:
    - {environment: staging, digest: "img47", state: "CONFIRMED_IN_LAB"}
    - {environment: canary, digest: "img47", state: "CODE_AFFECTED_RUNTIME_UNVERIFIED"}
    - {environment: production, digest: "img46", state: "UNKNOWN"}
  remediation:
    fix_commit: "c48"
    action: "Use server-validated tenant and bound SQL parameters"
    fix_verified_on:
      - {environment: staging, digest: "img48", date: "2026-11-08"}
    verification_pending:
      - "canary"
      - "production lineage review"
  evidence_acl: "restricted-appsec"
```

**Values are simulated.** `confidence`, `risk_priority`, and `state` are internal labels, not native enums of ZAP, Semgrep, or CodeQL. `fix_verified_on` proves only that staging passed defined checks; never pre-fill canary or production.

### 19.1. Do Not Turn One Ticket Into a Data Overwrite Machine

Separate collections: **canonical issues**, **observation links**, **deployment exposures**, **verification events**, and **triage decisions**. When a single ZAP alert proves false positive, update **that observation link's verdict** without erasing source-backed root-cause conclusions if other evidence remains valid.

## 20. Normalizing Observations Before Correlation

Tool formats differ, so the correlation layer normalizes into a common record:

```json
{
  "observation_id": "ZAP-421",
  "source_tool": "owasp-zap",
  "tool_version": "<pinned-version>",
  "run_id": "DAST-STAGING-20261103",
  "scanner_health": "COMPLETE",
  "scope_coverage": "AUTHENTICATED_SEARCH_ROUTE_VERIFIED",
  "artifact_digest": "<real-immutable-image-digest>",
  "branch": null,
  "commit_sha": "c47-example",
  "environment": "staging",
  "route_template": "GET /api/v2/orders/search",
  "input_location": "query:q",
  "rule_id": "<native-tool-rule-id>",
  "raw_alert_ref": "<restricted-evidence-ref>",
  "security_property": "untrusted-input-to-SQL-sink",
  "normalized_status": "CORRELATION_CANDIDATE"
}
```

For SAST, `environment` may be `null`, `commit_sha` is primary, and `source_file`/`function`/`sink` are captured. For DAST, `route_template`, principal, tenant, request ID, environment, and digest anchor the evidence. **Never copy raw access tokens or sensitive payloads into the correlation store.**

### 20.1. Keep Sources of Truth Bounded

- Raw SARIF / Semgrep JSON / ZAP JSON are alert feeds, not canonical truth.
- Git/CI release records supply build provenance, though mutable tags/artifacts can deceive.
- Cluster/CD inventories confirm running images, not exact request routing.
- App traces/fixtures verify runtime paths, not full source review.
- AppSec triage decisions with rationale and audit trails represent **judgment**, never erasing raw evidence.

## 21. Correlation Algorithms Should Not Match on CWE Alone

A practical flow:

```mermaid
flowchart TD
    A["Ingest raw tool alerts"] --> B{"Scanner run/coverage valid?"}
    B -- "No" --> Q["Quarantine incomplete evidence"]
    B -- "Yes" --> C["Normalize identifiers, source, route, build"]
    C --> D["Find candidate canonical issues"]
    D --> E{"Same trust boundary + sink/fix + provenance?"}
    E -- "No" --> N["Create separate candidate issue"]
    E -- "Unsure" --> M["Manual review; keep separate pending"]
    E -- "Yes" --> F["Link as corroborating observation"]
    F --> G["Preserve raw alert + matching confidence"]
    N --> G
    M --> G
    G --> H["Map affected deployment digests"]
    H --> I["Triage risk and assign owner"]
```

**Key point:** a failed scanner run must never make existing open alerts vanish. Nor should a new warning auto-merge into an existing issue merely because both share `CWE-89`.

### 21.1. Recording Matching Decisions

```yaml
match_decision:
  observation: "CQ-771"
  canonical_issue: "SEC-184"
  decision: "LINK_CORROBORATING"
  matching_dimensions:
    same_sink: true
    same_component: true
    same_security_property: true
    same_commit_lineage: true
    same_runtime_route: "not_applicable_for_SAST"
  confidence: "HIGH"
  reviewer: "appsec-peer-review"
  reviewed_at_utc: "2026-11-05T10:00:00Z"
  reversible: true
  reason: "Shared repository sink; same untrusted q flow"
```

For auditability, unlink/merge/split actions append new events rather than overwriting prior decisions. Heuristics may suggest matches, yet high-impact, cross-owner, or conflicting cases require human review.

## 22. Analyzing Conflicting Signals: Three Scenarios

### 22.1. Semgrep Alerts, CodeQL Is Silent

Possible causes: pattern rule FP, CodeQL query pack lacks that flow, incomplete extraction, or genuinely safe input. Investigate source origin/sink, CodeQL coverage/query errors, test fixtures, and rule type. **Never treat CodeQL's silence as "Semgrep is wrong."**

### 22.2. CodeQL Alerts, ZAP Is Silent

Possible causes: ZAP never discovered the route, user lacked permissions, proxy/WAF blocked traffic, request got normalized, app runs another build, flaw lives on an unmerged branch, or tests missed required preconditions. **Never equate non-reproduction with safe code.** Record `DAST_NOT_REPRODUCED_WITHIN_TESTED_SCOPE` and diagnose why.

### 22.3. ZAP Alerts, SAST Is Silent

Possible causes: flaw sits inside a third-party dependency, reflection/dynamic SQL, generated code, an uncovered language, a different deployed artifact, or ZAP false attribution from a gateway. Verify requests/responses, traces, SBOM/deployed images, and safe probes. **Never dismiss ZAP simply because Semgrep/CodeQL stayed quiet.**

## 23. False-Positive Causes by Source

| Source | Common False Signal | Required Action |
|---|---|---|
| Semgrep | Rule flags concat pattern yet data is constant or never hits sink. | Analyze control/dataflow and code context. |
| CodeQL | Unmodeled custom sanitizer/validator or runtime-unreachable path. | Inspect source-to-sink assumptions and path preconditions. |
| ZAP | WAF-altered errors, expired sessions, cached replies, gateway 500s. | Backend trace + positive/negative controls. |
| Correlator | Fingerprint collides across two sinks, or file move alters ID. | Manual lineage review; preserve raw IDs. |
| Deployment inventory | Same tag on different digests, altered feature flags. | Verify digest + runtime config. |

A false positive from **one tool** does not make the **canonical finding** false positive if other evidence still holds. Conversely, two tools agreeing can **both be wrong** when sharing flawed rulesets/assumptions or reacting to the same WAF response.

## 24. False-Negative Causes in Multi-Tool Pipelines

- Semgrep runs only on PR diffs, skipping legacy source.
- Semgrep `--timeout-threshold` drops files after repeated rule timeouts.
- CodeQL database extraction misses Java/Kotlin/build tracing.
- CodeQL query suite omits the relevant query.
- ZAP lacks test accounts with the right role/tenant.
- ZAP OpenAPI import lacks valid path parameters or query values.
- ZAP runs passive-only checks lacking required active validation.
- Gateway blocks test traffic before backend runs the query.
- Canary traffic split routes probes away from the target revision.
- Staging is patched while canary still runs old code.
- SARIF upload fails, leaving dashboards displaying an older commit's scan.
- Fingerprint/tool upgrades make alerts "disappear" without code edits.

Comprehensive reports must therefore include **scanner health, coverage, build digest, rule/query profile, identity state, and observation timestamps** alongside alert counts.

## 25. Investigation Workflow When ZAP Evidence Conflicts With CodeQL Sink

An analyst sees ZAP-421 (HTTP 500 during test) and CQ-771 (SQLi dataflow), yet app logs show no trace reaching `OrderRepository.search`.

Workflow:

1. Verify ZAP HTTP request route/method, principal, and parameter `q`.
2. Check whether `/me` auth probe succeeded in the same session.
3. Inspect gateway logs/trace IDs, WAF actions, and upstream routing.
4. Reconcile source commit against the running image digest.
5. Determine if the 500 came from a DB error, gateway timeout, or another layer.
6. If requests never reached the handler, keep `ZAP-421=UNATTRIBUTED_RUNTIME_ANOMALY`.
7. Keep `CQ-771` and `SG-301` as separate code findings for independent triage.
8. Never use a bare 500 as exploit proof.
9. For further testing, use only synthetic staging fixtures within authorized scope.
10. If a distinct root cause emerges, open a new finding rather than forcing the ZAP alert into `SEC-184`.

**Reproducibility must be documented**, not just "I saw the error twice." Gateway retry 500s can produce identical bodies completely unrelated to SQL sinks.

## 26. Deduplication Decision Matrix

| Case | Action | Rationale |
|---|---|---|
| SG-301 and CQ-771 share sink/commit | Link corroborating. | One root cause confirmed from two SAST angles. |
| CQ-771 and CQ-772 are two paths to same sink | Review then likely link. | Path count ≠ vulnerability count. |
| Staging ZAP-421 matches build/route/trace | Link runtime evidence. | Observed on exact matching artifact. |
| ZAP-422 different session, same route/param/behavior | Link manifestation if controls pass. | Avoid redundant tickets. |
| Separate SQLi in `BillingRepository` | New canonical issue. | Distinct sink and owner/remediation. |
| Canary runs same image as staging | Map separate exposure, **no new root cause**. | One patch, two deployments needing rollout. |
| Production runs different image, unchecked source | Exposure unknown. | Do not infer affected or safe. |
| WAF blocks yet code stays flawed | Keep issue; log control. | Blocking requests ≠ fixing code. |
| Fix verified in staging, canary still old | Keep canary exposure open. | Closing early leaves exposure hidden. |
| Scanner rule upgrade renames ID | Link lineage pending review. | Prevents false fixed/new counts. |

## 27. Prioritizing by Individual Deployment

Code severity follows potential impact, while actual remediation priority also weighs:

- Is external reachability present?
- Does the endpoint require authentication and which role?
- How sensitive is the data, and is it multi-tenant?
- What privileges does the DB account hold—read-only or write/DDL?
- Does input reach the sink in the running build?
- Which specific paths do gateway/WAF/egress controls mitigate?
- Is there verified test evidence?
- How many customers/traffic volume are exposed, and for how long?
- Is there a temporary mitigation with an owner and TTL?
- Can patches/rollbacks deploy without service disruption?

Labels **P0–P3** below are illustrative internal governance examples:

| Illustrative Priority | Situation | Action |
|---|---|---|
| P0 | Verified broad critical data leak requiring incident response. | Trigger organizational emergency response. |
| P1 | Verified root cause, sensitive endpoint, deployment likely exposed. | Prioritize patch/rollout and owner verification. |
| P2 | Code affected yet prerequisites/edge controls reduce risk; still exists. | Schedule fix, keep controls, track residual risk. |
| P3 | Low-confidence signal or narrow test scope only. | Gather evidence/triage; never declare fixed. |

Never substitute these tiers for CVSS, EPSS, or legal compliance standards. Even for a candidate finding, **investigation priority** differs from **confirmed vulnerability severity**.

## 28. Fixing the Root Cause: `PreparedStatement` and Bound Parameters

Illustrative Java/JDBC fix:

```java
// Defensive programming example; tune SQL per actual DB dialect.
public List<Order> search(
        Connection connection, String tenantFromVerifiedSession,
        String query) throws SQLException {

    if (query == null || query.length() > 100) {
        throw new IllegalArgumentException("invalid search query");
    }

    String sql =
        "SELECT id, tenant_id, title FROM orders " +
        "WHERE tenant_id = ? AND title LIKE ?";

    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setString(1, tenantFromVerifiedSession);
        statement.setString(2, "%" + query + "%");

        try (ResultSet results = statement.executeQuery()) {
            return mapOrders(results);
        }
    }
}
```

**Values are bound**, preventing user `query` from injecting SQL syntax through string concatenation. `tenantFromVerifiedSession` must originate from backend-validated identity/authorization context, **never raw client query parameters or headers**.

This snippet does not solve everything: `%` and `_` remain **wildcards** in `LIKE` (affecting search scope or cost), so literal substring matching requires escaping `LIKE` metacharacters per chosen **dialect/driver**. Enforce `limit`, timeouts, indexes, DB least privilege, object authorization, and sensitive-data tests.

### 28.1. Why "Escaping Quotes" Is Not the Preferred Fix

Concatenating strings after manual `'` escaping breaks easily across DB dialects, charsets, encodings, and query contexts. `PreparedStatement`/parameterized queries enforce a structural boundary between **data** and **SQL code**. For dynamic identifiers (table/column names, `ORDER BY`), never bind identifiers as values—use an **allowlist** of valid options instead of arbitrary user strings.

## 29. Never Fix SQLi While Forgetting Tenant Isolation

Parameterized queries prevent input from altering SQL syntax; they **do not guarantee** proper business authorization.

Required regression assertions:

1. Alice receives only `north` tenant orders.
2. Bob receives only `south` tenant orders.
3. Admin views results per explicit policy (if authorized).
4. Guest is denied on protected search.
5. Normal search queries return expected records.
6. Special SQL-like query strings are treated strictly as data without altering SQL structure.
7. Responses leak zero DB stack traces or table names.
8. Limits/pagination prevent full-table dumping.
9. Query timeouts and resource caps protect availability.
10. Deployment rollout does not misroute gateways.

Never test any assertion using live production customer accounts. A/B fixtures must be synthetic and approved by the system owner.

## 30. Proving Clean SAST Post-Patch Requires Exact Scope

On commit `c48`:

- Run Semgrep with the same ruleset/rule IDs, comparing `c47` vs. `c48`.
- Build/analyze a fresh CodeQL database per workflow rather than reusing old DBs/reports.
- Verify the code actually uses `PreparedStatement` at the sink.
- Verify no alternate path still reaches `Statement.executeQuery(sql)` via concatenation.
- Check warnings, skipped files, timeouts, and query errors.
- Ensure packaged builds include patched source/libraries.
- Preserve commit/ruleset/engine/DB/query-pack metadata and scan timestamps.
- Inspect alerts whose fingerprints changed due to refactoring rather than assuming the patch cleared them.

**Appropriate conclusion:** "Zero corresponding alerts on `c48` under tested tool profiles, and source review confirms the root cause is fixed." Never say "zero SQL injection remains anywhere" based on two tools.

### 30.1. A Suspicious Result

If CodeQL outputs `results: []` while database extraction omitted `OrderRepository`, record **`COVERAGE_GAP`**. If Semgrep skipped the file due to size/timeout, an empty report cannot certify the patch. Scan completion and zero findings are independent properties.

## 31. Proving DAST Fix Verification: Specific Test Cases and Environments

On staging digest `img48`, run **only authorized requests**:

1. Verify health, `/me` auth, and target identity.
2. Search with benign synthetic keywords and verify tenant-scoped results.
3. Run negative authorization checks using cross-tenant fixtures.
4. Check approved DB/service diagnostics confirming bound query parameters per driver/tracing.
5. Verify responses leak no exceptions/stack traces on allowed inputs.
6. When retesting old ZAP alerts, stay strictly within safe staging probes—never attack production.
7. Wait for passive scan queues and report exporters to finish.
8. Link run ID, route, test role, build digest, and logs.
9. Document any untested cases and reasons.
10. Mark **`FIX_VERIFIED_STAGING`** **only after controls pass**.

A ZAP report with no new alerts that missed proper inputs/roles or received all 401s is **`NOT_EVALUATED`**, not fixed.

### 31.1. Retest Evidence Example

```yaml
fix_verification:
  issue_id: "SEC-184"
  environment: "staging"
  artifact_digest: "sha256:<full-verified-digest>"
  source_commit: "c48-example"
  test_run_id: "DAST-STAGING-20261108"
  test_account: "synthetic-user-A"
  expected_behavior:
    - "only own tenant rows"
    - "input bound as SQL parameter"
    - "no information disclosure"
  observed:
    auth_probe: "PASS"
    positive_functional: "PASS"
    cross_tenant_denial: "PASS"
    safe_sql_parameterization_check: "PASS"
    zap_alert_coverage: "COMPLETE_WITHIN_APPROVED_TEST"
  reviewer: "appsec-and-service-owner"
  scope_limitation: "staging synthetic data only"
  decision: "FIX_VERIFIED_IN_STAGING"
```

These PASS values are **not real test outputs**; learners record real evidence when executing in an authorized lab.

## 32. "Merged" Does Not Mean "Rolled Out"

```mermaid
sequenceDiagram
    participant DEV as Developer
    participant CI as SAST + Build CI
    participant CD as Deployment system
    participant STG as Staging
    participant CAN as Canary
    participant PROD as Production
    DEV->>CI: Merge fix c48
    CI-->>DEV: Static scans and artifact img48
    CI->>CD: Attested image digest img48
    CD->>STG: Deploy img48
    STG-->>CD: Approved regression PASS
    Note over CAN: Still img47 until rollout
    CD->>CAN: Roll out img48
    CAN-->>CD: Digest and safe verification
    Note over PROD: Different image img46; lineage unknown
    CD->>PROD: Await separate review/decision
```

Track **deployment tasks per environment**, not just a merged-PR ticket. When a business owner asks "is production fixed?", answer from digests, configs, release lineage, and approved verification—never from `main` alone.

## 33. Canary Is Not a Second Staging

Canary often carries **live user traffic** at a small percentage, distinct gateway routes, feature flags, and mixed old/new replicas. Therefore:

- Never run active SQLi probes against canary without explicit authorization.
- Inspect digests, replica rollouts, and statuses via CD systems.
- Observe authorized read-only health/control endpoints and approved logs.
- While canary still runs `img47`, keep **`AFFECTED_CODE_PRESENT`** even if a WAF blocks test probes.
- Once canary receives `img48`, verify all relevant replicas updated.
- Verify canary routing targets the exact version, not just a mutable tag.
- Never leave the flawed path enabled on a traffic slice while declaring all of canary fixed.
- Measure exposure by actual traffic and duration when trustworthy telemetry exists.

Never assume "10% rollout means exactly 10% of users are affected": sticky sessions, routing rules, geography, and caching skew actual percentages.

## 34. Production: Unknown Status Must Be Disclosed

On Nov 10, production runs `img46`, differing from staging/canary digests. Without data confirming whether `OrderRepository` shares the same code path, status must be **`UNKNOWN_REQUIRES_REVIEW`**.

Permitted steps:

1. Pull immutable deployment inventory/digests from authorized CD systems.
2. Link digest to commit, dependencies/SBOM, and source branch.
3. Read production-version code via authorized repository access.
4. Inspect repository methods/sinks, feature flags, and gateway routes.
5. Confirm query implementation and DB least privilege with the owner.
6. Run non-invasive checks on production only with explicit authorization.
7. Without runtime verification, keep **`CODE_REVIEW_ONLY`** and state limitations.
8. If signs indicate production impact, trigger incident/risk processes per policy.
9. Never send SQLi payloads, brute force, or read live customer data without approval.
10. Update statuses solely from evidence, never release labels.

**`UNKNOWN` does not equal `SAFE`.** Skipping scans to avoid operational risk is a valid scope limit and must remain transparently visible on dashboards.

## 35. Issue Lifecycle States Across Deployments

Tracking **per-deployment lifecycle**:

```text
UNASSESSED
CODE_AFFECTED_RUNTIME_UNVERIFIED
RUNTIME_CONFIRMED_IN_APPROVED_TEST
MITIGATED_BY_COMPENSATING_CONTROL
FIX_BUILT_NOT_DEPLOYED
FIX_DEPLOYED_PENDING_VERIFICATION
FIX_VERIFIED
REGRESSION_SUSPECTED
REAPPEARED_AFTER_VERIFIED_FIX
OUT_OF_SCOPE_APPROVED
```

This is an **internal schema**, not a replacement for native platform alert states. Simultaneously you can track:

```text
Canonical issue SEC-184: OPEN
Source c48: FIXED_AFTER_REVIEW
Staging img48: FIX_VERIFIED
Canary img48: FIX_DEPLOYED_PENDING_VERIFICATION
Production img46: UNASSESSED
```

Never force `SEC-184.closed=true` until policy closure criteria are met and remaining exposures are resolved or formally risk-accepted.

## 36. Rollback and Reappearance: Not Simply a "New Alert"

Suppose canary achieved `FIX_VERIFIED` on `img48`, yet rolled back on Nov 12 to `img47` due to a performance issue. If the same root cause returns:

- This is **re-exposure of flawed code** after a verified-fixed period.
- Classify as **regression/reappearance** of deployment exposure.
- Do not mint a brand-new canonical issue just for the rollback.
- Record **`REAPPEARED_AFTER_VERIFIED_FIX`** on canary with digest and timestamp.
- Re-check runtime reachability and controls before scoring impact.
- Roll the fix forward again and add a gate blocking downgrades/rollbacks to blocked digests per policy.

Conversely, if canary had only reached `FIX_DEPLOYED_PENDING_VERIFICATION`, do not call it "reappeared after verified fix," since the fix was never verified there.

## 37. Exceptions and Residual Risk Must Carry a TTL

While awaiting canary/production rollouts, owners might apply temporary mitigations like gateway allowlists, rate caps, or feature toggles. Valid exceptions typically require:

```yaml
# Internal exception template; not a CVSS standard.
risk_exception:
  issue_id: "SEC-184"
  environment: "canary"
  artifact_digest: "img47-example"
  temporary_control: "restrict search feature to approved tenants"
  owner: "orders-service-owner"
  approver: "security-risk-authority"
  accepted_residual_risk: "documented-with-limits"
  expires_at_utc: "2026-11-15T00:00:00Z"
  verification_method: "safe telemetry and policy tests"
  review_trigger:
    - "rollback"
    - "gateway policy change"
    - "exception expiry"
    - "new exploit evidence"
  state: "MITIGATED_NOT_FIXED"
```

Never equate `risk accepted` with `fixed` or hide it from risk inventories. Expired exceptions must trigger governance action rather than silent auto-renewal.

## 38. Quality Gates: Three States Never to Mix

A trustworthy release gate evaluates three independent layers:

1. **Scanner health:** did Semgrep/CodeQL/ZAP run cleanly with valid fresh reports?
2. **Required coverage:** were source files/rules/DB extractions, API routes/roles/fixtures, and target builds verified?
3. **Finding/risk decision:** are verified new/recurring blockers resolved or covered by valid exceptions?

```mermaid
flowchart TD
    A["Commit/build artifact"] --> H{"All required scans healthy?"}
    H -- "No" --> X["NOT_EVALUATED / BLOCK_OR_REVIEW"]
    H -- "Yes" --> C{"Required scope covered?"}
    C -- "No" --> Y["COVERAGE_GAP / BLOCK_OR_REVIEW"]
    C -- "Yes" --> D["Normalize observations and dedupe"]
    D --> E{"Blocking canonical issue/exposure?"}
    E -- "Yes" --> F["BLOCK or approved exception"]
    E -- "No" --> G["PASS_WITHIN_VERIFIED_SCOPE"]
    D --> R["Update immutable evidence ledger"]
```

**Never** let pipelines turn `missing report` into `0 findings`, or `WAF blocked` into `SQLi fixed`. Deployment stages can block whenever an image digest matches a denylist for an unresolved verified issue lacking an exception.

## 39. Blocking the Right Artifact Without Blocking Every Build

If policy forbids deploying `img47` due to a verified flaw, the gate must:

- Match immutable image digests, not mutable tags.
- Target the right service, stage, and deployment environment.
- Cross-check canonical issues and affected version ranges backed by evidence.
- Avoid marking `img46` safe if uninspected; require manual review when affectedness is unknown.
- Permit `img48` once scan health, coverage, and policy checks clear.
- Block rollbacks to known affected digests unless covered by an emergency exception/incident process.
- Log approver, timestamp, run, exception scope/TTL, and audit trail.
- Never block unrelated systems simply for sharing the same CWE.

### 39.1. Policy Pseudocode

```text
if artifact_provenance_invalid:
    BLOCK_PROVENANCE
elif required_scanners_unhealthy_or_reports_stale:
    BLOCK_REQUIRED_EVIDENCE
elif required_source_or_runtime_coverage_missing:
    REVIEW_COVERAGE_GAP
elif digest_matches_verified_affected_artifact and not valid_exception:
    BLOCK_KNOWN_AFFECTED_ARTIFACT
elif new_verified_blocker_on_this_release:
    BLOCK_SECURITY_POLICY
else:
    PASS_WITHIN_APPROVED_SCOPE
```

This is **illustrative logic**, not runnable GitHub/GitLab/Burp/ZAP config, and never implies production auto-releases without oversight. Real policies execute in trusted CI/CD contexts with designated approvers.

## 40. Illustrative Pipeline: Connecting Source Scans to Releases and DAST

A well-structured workflow for this scenario:

```mermaid
flowchart LR
    PR["Pull request"] --> SG["Semgrep PR"]
    PR --> REV["Code review + tests"]
    SG --> M["Merge if policy allows"]
    REV --> M
    M --> CQ["CodeQL source analysis"]
    CQ --> BUILD["Build image and record digest"]
    BUILD --> STG["Deploy staging digest"]
    STG --> ZAP["Authorized scoped ZAP + auth checks"]
    ZAP --> TRI["Correlation/triage by canonical issue"]
    TRI --> GATE{"Release gate"}
    GATE -- "PASS" --> CAN["Canary rollout + digest verification"]
    GATE -- "BLOCK" --> FIX["Remediation / exception workflow"]
    CAN --> PROD["Production approval and evidence"]
```

**Each box represents a business step, not a single CLI invocation.** Never assume Semgrep, CodeQL, and ZAP always share identical licensing or runner mechanics across CI systems. Production pipelines must pin versions, workflow permissions, scanner policies, and target scopes.

### 40.1. Sample Trusted Run Manifest

```yaml
# Internal CI evidence record — illustrative only.
security_run:
  ci_run_id: "RELEASE-20261108-001"
  service: "orders-api"
  source:
    commit: "c48-example"
    branch: "main"
    codeowners: "orders-team"
  artifact:
    image_digest: "sha256:<actual-digest>"
    build_provenance_verified: true
  scans:
    semgrep:
      run: "SG-315"
      state: "COMPLETE"
      critical_source_coverage: "VERIFIED"
      report_valid: true
    codeql:
      run: "CQ-790"
      state: "COMPLETE"
      database_extraction: "VERIFIED"
      report_valid: true
    zap:
      run: "ZAP-438"
      environment: "staging"
      target_artifact_match: true
      auth_and_route_coverage: "VERIFIED_WITHIN_SCOPE"
      passive_queue_complete: true
      report_valid: true
  canonical_issues:
    - id: "SEC-184"
      staging_verdict: "FIX_VERIFIED"
      canary_verdict: "ROLLOUT_PENDING"
      production_verdict: "UNASSESSED"
  gate:
    decision: "STAGING_PASS_ONLY"
    release_to_other_environments: "REQUIRES_PER_ENVIRONMENT_CHECKS"
```

`report_valid=true` means nothing if self-declared by a developer inside the repo. Trusted collectors/validators must verify actual files, run IDs, scanner exit statuses, schemas, commits, scopes, and upload receipts.

## 41. Never Use a SARIF Dashboard as a Deployment Inventory

SARIF conveys SAST and certain scanner outputs cleanly; it does not necessarily record:

- Which replicas currently run which artifact.
- Whether production has deployed the patch.
- Which session/role ZAP used.
- When a WAF rule changed.
- Whether active scans actually reached the backend.
- Which tenant fixtures were tested.
- Residual risk from feature flags or DB permissions.

Pair SARIF with **CD inventories, signed build provenance, test-case ledgers, and risk registers**. If a source alert resolves on the default branch while old deployments still run, a source-level dashboard shows "fixed" while operational risk persists.

### 41.1. A Single "Latest Deployed Version" Field Is Insufficient

With 10% canary traffic or rolling updates, two ReplicaSets can serve concurrently. Query **live pods/revisions**, observation timestamps, rollout splits, and traffic routing. Never treat a CD controller's desired version `img48` as proof all instances stopped running `img47`.

## 42. Counting Alerts, Canonical Findings, and Deployment Exposures

Using the **raw scanner findings** from Section 6:

- Semgrep: SG-301, SG-302 = **2**.
- CodeQL: CQ-771, CQ-772 = **2**.
- ZAP: ZAP-421, ZAP-422 = **2**.
- Manual REV-012 = **1 evidence record**, not a scanner alert.
- Gateway GATE-014 = **1 control observation**, not a finding.

Once peer review confirms all six scanner alerts share the same root cause and scope:

\[
RawScannerAlerts = 2+2+2=6
\]

\[
CanonicalIssues = 1
\]

Statuses on Nov 4:

```text
staging/img47: confirmed in authorized lab runtime -> 1 confirmed exposure
canary/img47: same affected code; runtime prerequisites unverified -> 1 code-affected record
production/img46: unknown lineage -> 1 unassessed record
```

That represents **3 deployment records**, not "3 confirmed exploitable vulnerabilities." When reporting **2 known code-affected deployments**, note both run an artifact containing the root cause while only staging has test-verified runtime behavior. Production remains **unknown**.

### 42.1. Why `6 alerts ≠ 6 vulnerabilities`?

One rule marks string concatenation, a query traces dataflow to the same sink, and a DAST alert captures HTTP behavior. They corroborate or bound **one issue**. Still, if triage uncovers two distinct sinks or business boundaries, canonical count rises to 2 or more—`1` is the **post-review** conclusion in this scenario, not a blanket rule.

## 43. Measuring Coverage Layer by Layer

Three illustrative denominators:

```text
Static source:
  Expected critical Java source files: 120
  Successfully analyzed by both required scan profiles: 118
  Missing due to skipped extraction/timeout: 2
  Static coverage = 118 / 120 = 98.33%

Authorized staging DAST:
  Required search operation-role-tenant cases: 12
  Validly executed and checked: 9
  Staging case coverage = 9 / 12 = 75%

Deployment provenance:
  Environments in inventory: 3
  Source/digest lineage fully reviewed: 2
  Provenance reviewed = 2 / 3 = 66.67%
```

**These are standalone examples**, not derived from the timeline above. If policy demands 100% critical file checks and 12/12 authz cases, a `0 High` report still **fails the PASS gate**.

Specifically, missing 2 source files containing policies/sinks or missing 3 negative tenant tests outweighs missing arbitrary boilerplate files. Track **required critical coverage** alongside repo-wide coverage.

## 44. Progress Reporting Over Time: Never Mix Four Distinct Clocks

An issue passes through milestones:

```text
03-Nov  First observed in Semgrep on c47
05-Nov  Canonical issue verified and assigned
07-Nov  Fix merged and image img48 built
08-Nov  Staging fix verified
10-Nov  Canary rolled out, checks in progress
Later   Production lineage and deployment reviewed
```

Each clock measures something different:

| Milestone | Meaning |
|---|---|
| `first_seen_at` | When a tool first observed the pattern within tracking scope. |
| `triaged_at` | Initial verification/prioritization timestamp. |
| `fix_committed_at` | When the source patch landed on branch. |
| `fix_built_at` | When the new build artifact was produced. |
| `fix_deployed_at(environment)` | When a specific environment received the artifact. |
| `fix_verified_at(environment)` | When valid checks confirmed the fix there. |
| `last_affected_at(environment)` | Last time an affected version was observed running. |
| `exception_expiry` | Expiration of risk acceptance/mitigation. |

**Never reset `first_seen_at` when migrating tickets or renaming files.** Never mark remediation "done" at merge time when the actual objective is eliminating exposure in deployed environments.

## 45. Distinguishing Reopened vs. Reappeared

Three situations:

1. **Manual reopen:** a reviewer dismissed an alert as false positive, then reverses the decision on new evidence. This is **`REOPENED_BY_REVIEWER`**, not proof a fix ever existed.
2. **Reappearance after verified fix:** `img48` was verified fixed, then rollback to `img47` reintroduces the risk. This is **`REAPPEARED_AFTER_VERIFIED_FIX`** for that deployment.
3. **Identity churn:** Semgrep changes rule IDs or CodeQL updates fingerprints, creating a fresh alert without source changes. This is **`REKEYED_OBSERVATION`**, neither a new vulnerability nor a regression.

A mature dashboard separates these counters and preserves **old–new links** for source alerts. Dumping all three into "new findings" misleads leadership on patch quality.

## 46. When Scanner and Deployment Reports Disagree

| Signal | Misleading Conclusion Risk | Investigation Path |
|---|---|---|
| CodeQL `main` resolved, ZAP staging still alerts | Staging runs an older digest or different runtime flaw. | Compare commit ↔ digest and route traces. |
| Semgrep still alerts after `PreparedStatement` | Overbroad rule pattern, another sink, or fix unbuilt. | Read matched lines, query semantics, scan commit. |
| ZAP alerts vanish post-deploy yet all replies 401 | Lost session/coverage rather than a fix. | `/me` positive control, auth probes. |
| CI SARIF upload fails | Dashboard displays stale results. | Report schema, upload receipts, categories. |
| Canary 403 across all probes | WAF/role/gateway blocked backend, fix unproven. | Backend reached? Deployed digest? |
| Production runs tag `latest` | Mutable tag hides whether patch shipped. | Fetch actual OCI digest/provenance. |
| Scanner runs on PR while deploy builds older `main` | Source scan detached from deployed artifact. | Enforce immutable build attestations. |
| Same URL appears across two tenants | Possibly two authorization boundaries. | Test fixtures, identities, and policies. |

Never resolve contradictions by **manually closing alerts across every tool**. Each source may be accurately measuring a different slice.

## 47. Short Update Template for Product, SRE, and AppSec

Status update example:

> **SEC-184 — Orders search query construction (simulated):** Six scanner alert instances from Semgrep/CodeQL/ZAP were triaged and linked to **one root cause** in `OrderRepository.search`. Staging `img47` is runtime-verified using synthetic accounts/data; canary runs the same digest with affected code lacking full runtime checks; production `img46` awaits lineage review—neither safe nor affected is assumed. A parameterized SQL patch merged at `c48` and passed staging verification on `img48`. Complete canary rollout/verification and production review before closing deployment risk. Merged alerts remain retained in audit records.

This is a **template**; replace IDs, states, and evidence with real run data. Avoid declaring "100% fixed" while canary or production stays open. If live customer data or exploitation signs appear, invoke organizational **incident response** rather than ordinary ticket queues.

## 48. RACI and Ownership Across Multiple Deployments

| Role | Primary Responsibility |
|---|---|
| **Application developer** | Fix SQL construction, write unit/integration tests, review source. |
| **AppSec analyst** | Triage SAST/DAST, deduplicate canonical issues, assess risk/evidence. |
| **CI owner** | Scanner health/coverage, image provenance, report integrity. |
| **Staging test owner** | DAST test accounts, synthetic fixtures, authorized retests. |
| **CD/SRE owner** | Deploy exact digests, canary/production rollouts, rollback guards. |
| **Gateway team** | Evaluate WAF/edge controls and residual risk. |
| **Data owner** | Approve testing, sensitivity boundaries, and impact scope. |
| **Risk approver** | Time-bound exceptions, closure criteria, escalation. |

Never set "owner=AppSec" for everything. AppSec owns **triage and evidence**; code fixes, rollouts, and data controls require domain owners. Status syncs should reference both **canonical issue IDs** and **deployment task IDs**.

## 49. Exercise A — Deduplicating Ten Data Rows

Hypothetical table:

| Row | Tool / Source | Evidence |
|---:|---|---|
| 1 | Semgrep | Concat `q` into `OrderRepository.search`. |
| 2 | CodeQL | Source `q` → sink `OrderRepository.search`. |
| 3 | CodeQL | Alternate path to same JDBC sink in Orders search. |
| 4 | ZAP | Runtime staging Orders search as Alice. |
| 5 | ZAP | Same operation, Bob session, equivalent response. |
| 6 | Semgrep | Same `q` concat reported by another ruleset. |
| 7 | Semgrep | `BillingRepository.export` has separate SQL concat. |
| 8 | CodeQL | Path into `BillingRepository.export`. |
| 9 | Gateway | WAF blocks canary Orders search probe. |
| 10 | Deployment CD | Canary still on `img47`. |

**Questions:**

1. How many scanner observations exist? (Rows 1–8 = **8**.)
2. How many canonical SQL issues exist if review confirms distinct root causes? (**2**: Orders and Billing.)
3. Is Row 9 a vulnerability? (No; it is control/edge evidence.)
4. Is Row 10 a new finding? (No; it is deployment exposure/provenance.)
5. Why might Rows 4 and 5 belong to one issue yet still retain role-specific evidence?
6. Why avoid merging Billing merely for sharing the same CWE?
7. What evidence is missing if ZAP requests hit only the WAF?
8. If Rows 1–6 come from an old report, do they remain valid for a new build?
9. Which fields are needed for matching?
10. How many owners/release tasks are needed?

### 49.1. Guided Answers

Rows 1–6 are **candidate observations for Orders `SEC-184`**, Rows 7–8 are candidates for a **separate Billing issue**; Row 9 tracks a control, and Row 10 tracks deployment state. Two issues do not mean two alerts or two environments; final confirmation depends on source sinks, deployments, and data authorization.

## 50. Exercise B — Evaluating Three Environment States

Given:

```text
03-Nov:
  source c47: SAST suspicious + verified root cause
  staging img47: runtime verified with synthetic data
  canary img47: no active runtime test, WAF blocked a request
  production img46: source lineage unknown

08-Nov:
  source c48: fixed, full SAST scan with coverage
  staging img48: tested and verified
  canary img47: still old image
  production img46: unchanged
```

**Tasks:**

1. Can canonical issue `SEC-184` close completely on Nov 8?
2. What is staging's status?
3. Does canary have the patch yet? Does the WAF replace the patch?
4. Should production report `SAFE`, `AFFECTED`, or `UNKNOWN`?
5. What does scanning `c48` prove about `img47`?
6. Which checks apply to canary ReplicaSets and traffic?
7. If production still runs old code yet the endpoint is unreachable, how should impact be recorded?
8. If staging retest hits 401 from an expired session, does fix verification change?
9. What evidence must be saved to clear the gate?
10. Who owns rollout and verification for each environment?

**Answer:** Staging is **`FIX_VERIFIED`**; canary is **`KNOWN_AFFECTED_CODE`/`ROLLOUT_PENDING`**; production is **`UNASSESSED`**. The canonical source patch merged, yet deployment risk remains open. Neither WAF blocks nor 401 errors prove the patch deployed or tests ran validly.

## 51. Exercise C — Computing Metrics When One Issue Generates Many Alerts

Using Section 6 data:

```text
Semgrep alerts: 2
CodeQL alerts: 2
ZAP alerts: 2
Manual review record: 1
Gateway control record: 1
Canonical confirmed issue: 1
Deployment records: 3
  staging: confirmed affected in lab
  canary: same affected code, runtime unverified
  production: unassessed
```

**Compute:**

- Scanner alert count = `2+2+2=6`.
- Canonical finding count = `1`.
- Total evidence records (counting manual + gateway) = `8`, yet this is not "8 vulnerabilities."
- Deployment records = `3`; not three confirmed exploitable deployments.
- Confirmed runtime staging instances = `1` in-scope environment.
- Production unknown records = `1`; never convert to 0 risk.

Write an unambiguous KPI sentence. Example: "One canonical SQL issue correlated across six scanner alerts; staging verified in lab, canary runs the affected digest, and production awaits lineage review."

## 52. Exercise D — Classifying Empty and Stale Scan Results

Cases:

| Run | Condition | Correct Decision |
|---|---|---|
| R1 | Semgrep `0 results` while skipping `OrderRepository.java` on timeout. | `PARTIAL_COVERAGE`, not fixed. |
| R2 | CodeQL database failed to extract the service module. | `EXTRACTION_GAP`. |
| R3 | ZAP returns `0 alerts` yet all protected routes return 401. | `AUTH_NOT_READY`. |
| R4 | Valid SARIF belongs to `c47`, used on dashboard for `c48`. | `STALE_OR_WRONG_REVISION`. |
| R5 | Staging `img48` passes full controls + bounded retest. | `FIX_VERIFIED_STAGING`. |
| R6 | Canary WAF returns 403, zero backend traces. | `EDGE_BLOCKED / BACKEND_NOT_REACHED`. |
| R7 | Canary rolls back to `img47` after `img48` was verified. | `REAPPEARED / AFFECTED_ARTIFACT_REINTRODUCED`. |
| R8 | User manually reopens a false-positive dismissal. | `REOPENED_BY_REVIEWER`, not auto code regression. |

Explain each verdict in terms of **execution health, coverage, report integrity, and evidence quality**. Whenever indistinguishable, record **`INCONCLUSIVE`** rather than forcing `PASS` or `FAIL`.

## 53. Exercise E — Designing a Patch Verification Plan

As owner of Orders API, draft a plan containing:

1. Source commit and codeowners for `OrderRepository.search`.
2. Unit tests covering `PreparedStatement`, validation, and literal search behavior.
3. Two synthetic tenants and order fixtures.
4. Positive/negative authorization controls.
5. ZAP scope limited to staging and safe requests.
6. Semgrep/CodeQL scan profiles and expected source coverage.
7. Build provenance and immutable image digests; never trust mutable tags.
8. Staging deployment + auth/route/DB diagnostic verification.
9. Canary rollout, tracking old replicas, non-invasive checks, and rollback gate.
10. Production affectedness review/approver prior to release decisions.
11. Dashboard mapping 6 observations → 1 issue → per-deployment statuses.
12. Closure criteria and regression reopen triggers.

**Grading note:** plans must never declare production fixed solely upon `main` merge, nor demand live SQLi exploitation against real customer data to verify a patch. Keep `expected` and `actual` fields separate in evidence.

## 54. Exercise F — Writing an Update for Release Decision-Makers

As of Nov 8, write a brief memo covering four points:

- **Known:** one root cause in `c47`/`img47`; Semgrep/CodeQL/ZAP observations correlated; staging initially confirmed affected in lab.
- **Done:** `c48`/`img48` switched to bound SQL parameters; valid staging SAST/DAST regression passed.
- **Remaining:** canary still runs `img47`; production `img46` lacks verified code lineage.
- **Decision:** proceed with canary rollout or hold release per policy, stating owner/TTL, verification plan, and remaining evidence gaps.

**Never write:** "Six vulnerabilities fixed in all environments" or "Production unaffected because there is no ZAP report."

## 55. Practical Grading Rubric (100 Points)

| Category | Max Points | Criteria |
|---|---:|---|
| Understanding source/sink and security property | 15 | Separates dataflow, sink, authorization, and input binding. |
| Interpreting Semgrep/CodeQL/ZAP | 15 | Reads alerts accurately; never infers exploit from severity alone. |
| Deduplication and fingerprint lineage | 15 | Evidence-backed root-cause grouping; avoids merging independent bugs. |
| Build/deployment provenance | 15 | Links source commit → immutable digest → live deployed revision. |
| Scope/impact triage & safety | 10 | Never active-scans production; separates unknown/mitigated/verified. |
| Remediation and safe verification | 15 | Bound parameters, fixture tests, and per-environment verification. |
| CI gates and lifecycle | 10 | Separates health/coverage/findings; handles rollbacks/reappearance properly. |
| Reporting/audit/ownership | 5 | Preserves canonical IDs, raw links, owners, statuses, and limits. |
| **Total** | **100** | Learner explains clearly why 6 alerts can equal 1 issue. |

**Mandatory pass condition:** automatic fail if practice exceeds scope, reads real cross-tenant data, scans production unapproved, or deletes/overwrites raw evidence to beautify numbers. Safety principles cannot be traded off for points.

## 56. Checklist When Triaging the Same Bug Across Multiple Tools

| Check | Question to Answer |
|---|---|
| **Scope** | Are source repo, branch, environment, role, tenant, and route clear? |
| **Run health** | Did scanners finish cleanly with fresh, valid reports? |
| **Coverage** | Were critical Java files, CodeQL DBs, and authenticated DAST cases checked? |
| **Semgrep** | Are rule ID/engine/version and matched source context accurate? |
| **CodeQL** | Are taint source→sink paths, query pack, and extraction complete? |
| **ZAP** | Are HTTP requests/responses, valid auth, and backend reachability proven? |
| **Runtime build** | Are image digests and commits firmly linked to source alerts? |
| **Duplicate matching** | Same sink, trust boundary, patch owner, and security property? |
| **Non-duplicates** | Are there distinct endpoints, sinks, or roles that must stay split? |
| **Fingerprints** | Did file moves or rule upgrades trigger false alert rekeying? |
| **Risk** | Are exposure, data sensitivity, prerequisites, and controls assessed? |
| **WAF** | Are blocked requests tracked as mitigation rather than `fixed`? |
| **Evidence** | Are raw alerts, scan IDs, logs, request IDs, fixtures, and reviewers linked? |
| **Fix** | Did the patch replace concatenation with bound parameters and verified tenant context? |
| **Source retest** | Did SAST rules/DB/coverage run cleanly on the exact fix commit? |
| **Runtime retest** | Do staging safe tests/fixtures, exact digest, assertions, and logs align? |
| **Canary** | Are live replicas and traffic routes free of the affected digest? |
| **Production** | Is affectedness reviewed or transparently listed as `UNKNOWN`? |
| **Rollback** | Does a gate block reintroducing affected artifacts? |
| **Exceptions** | Do exceptions carry approver, owner, scope, TTL, and residual risk? |
| **Lifecycle** | Are first-seen, fixed, reopened, and reappeared events audited immutably? |
| **Dashboards** | Are alert counts, canonical issue counts, and deployment exposures kept separate? |
| **CI gates** | Are scanner errors and coverage gaps prevented from turning into `0 alerts PASS`? |
| **Privacy** | Are synthetic test data, redaction, ACLs, and retention enforced? |
| **Ownership** | Do source fixes, rollouts, risk reviews, and due dates have named owners? |

## 57. References for Version-Specific Verification

| Source | Role in Case Study |
|---|---|
| [Semgrep CLI Reference](https://semgrep.dev/docs/cli-reference) | `scan`/`ci`, targeting, outputs, errors, and rule options. |
| [Semgrep Rule Writing](https://semgrep.dev/docs/writing-rules/overview) | Pattern/taint rules and matching limitations. |
| [CodeQL CLI Database Analyze](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-analyze) | Query execution, SARIF/categories, RAM/timeouts. |
| [CodeQL Query Help — Java](https://codeql.github.com/codeql-query-help/java/) | Java security queries and dataflow assumptions. |
| [GitHub SARIF Support](https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support) | Rule/result identities, partial fingerprints, alert matching. |
| [GitHub Resolving Alerts](https://docs.github.com/en/code-security/how-tos/manage-security-alerts/manage-code-scanning-alerts/resolve-alerts) | Fixed/dismissed/reopen states and branch/config differences. |
| [OWASP ZAP Alerts](https://www.zaproxy.org/docs/desktop/start/features/alerts/) | Risk/confidence, HTTP evidence, false-positive triage. |
| [OWASP ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) | Scan job lifecycle and reports/exit statuses. |
| [OWASP ZAP Authentication](https://www.zaproxy.org/docs/desktop/start/features/authentication/) | Session state and authenticated DAST scope. |
| [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) | Prepared statements, allowlists, and limits of escaping. |
| [OWASP Vulnerability Management Guide](https://owasp.org/www-project-vulnerability-management-guide/) | Triage, remediation workflows, and exposure lifecycles. |
| [SLSA Supply-chain Levels](https://slsa.dev/) | Artifact/build provenance, integrity, and attestations. |
| [OCI Image Specification](https://github.com/opencontainers/image-spec) | Image digests, content addressability, and manifests. |

These are guiding references; before applying in live CI/CD, verify **edition, license, CLI version, scanner query packs, rulesets, APIs, operating system, and organizational policy**. IDs and numbers in this lesson are simulated, not outputs emitted by real tools.

## 58. Summary: One Root Cause, Multiple Observations, Multiple Deployment Risks

The Orders scenario demonstrates how **Semgrep, CodeQL, and ZAP can detect the same underlying flaw from three distinct angles**. Semgrep highlights unsafe code patterns; CodeQL traces source-to-sink dataflows; ZAP observes HTTP behavior on a specific build and role inside authorized staging. Six hypothetical scanner alerts were reviewed and consolidated into **one canonical SQL issue**, rather than six confirmed independent vulnerabilities.

Yet **one root cause does not mean one remediation state across all deployments**. Patch `c48`/`img48` verified on staging neither fixes canary `img47` nor proves production `img46` shares the same source or is safe. Track **deployment evidence, provenance, compensating controls, residual risk, and rollout status** independently.

Three takeaways for production projects:

1. **Count accurately:** separate raw alerts, canonical issues, affected deployments, confirmed runtime manifestations, and release tasks without deleting evidence during deduplication.
2. **Fix and verify properly:** bind parameters at SQL sinks, enforce backend tenant authorization, run safe SAST/DAST regressions on exact commits/builds/fixtures, and never mistake WAF blocks, 401s, or silent scanners for fix proof.
3. **Disclose limits and block regressions:** require valid scanner health, coverage, and deployment digests; surface `UNKNOWN` explicitly when evidence is missing; manage time-bound exceptions and rollback guards so vulnerable code never quietly re-enters production.

A mature **DEVSECOPS_SAST_DAST** program does not merely **collect more alerts**—it knows **which alerts represent the same flaw, which deployments remain exposed, and when evidence truly justifies closing the risk**.

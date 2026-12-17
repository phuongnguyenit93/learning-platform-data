# Distinguishing Duplicate Alerts from Distinct Risk Paths

In a SAST scan, the same piece of code can generate multiple alerts: Semgrep detects string concatenation into SQL, CodeQL points out an HTTP data path reaching a query call, and another rule highlights the same sink under the corresponding CWE. **Three alerts are not necessarily three independent vulnerabilities.** Yet if the same dangerous function is called through two APIs with different authorization mechanisms, collapsing all results into a single line and ignoring the second path can also hide significant risk.

This lesson belongs to the **SAST Validation** chapter of the **DEVSECOPS_SAST_DAST** module. The objective is to help learners **distinguish duplicate alerts from distinct risk paths**, read source–sink evidence, verify exploitability conditions, classify false positives, and manage results from **Semgrep, CodeQL**, combined with DAST/API testing using **OWASP ZAP** in CI/CD.

## 1. Three Objects That Must Be Separated: Alert, Root Cause, and Path

### 1.1. An Alert (Finding Instance) Is a Tool Reporting Unit

A *finding* typically includes: tool/rule, issue type, file/line, tool-assigned severity, description, and sometimes a trace from *source* to *sink*. The same bug can be recorded by two tools with different files/lines or rule IDs.

**Do not infer vulnerability count by counting lines in JSON/SARIF.** Line counts depend on rule configuration, trace generation, granularity, and scan scope.

### 1.2. Root Cause Is What Needs to Be Fixed

The *root cause* is the design decision or code snippet making the bug possible, for example:

- A function building an SQL statement by concatenating untrusted input.
- An API returning a resource without checking tenant/owner permissions.
- A function constructing an OS command taking HTTP arguments and using a shell.
- A template rendering user-entered content while bypassing context-aware encoding.
- An HTTP client to another service skipping TLS verification when server authentication is required.

**A single fix at the right root locus can eliminate multiple findings.** However, the property of “fixing the same line” does not automatically prove every exploitation scenario is identical.

### 1.3. A Risk/Exploit Path Is How the Bug Is Triggered

A path must describe at minimum:

```text
Entry point / Source
    → data propagation steps (controller → service → repository)
    → branch conditions, access permissions, guards/sanitizers
    → Sink / sensitive operation
    → data or resources that can be affected
```

For example: the same `ReportRepository.searchUnsafe()` can be called from a public search API and an admin-only report export API. The two paths have **different inputs, identities, access conditions, and exposure levels**, despite sharing one root cause in the repository.

A useful way to document this:

```mermaid
flowchart LR
    A["Semgrep Alert"] --> R["Root cause\nConcatenated SQL"]
    B["CodeQL Alert"] --> R
    R --> P1["Path 1\nGET /reports/search\nordinary user"]
    R --> P2["Path 2\nPOST /reports/export\nadmin"]
    P1 --> T1["Regression testing\nlow privilege"]
    P2 --> T2["Regression testing\nhigh privilege"]
```

During triage, **merge duplicate alerts under the same root cause when sufficient evidence exists, without losing the list of paths and their corresponding tests**.

## 2. Five Relationships Between Two Alerts

| Classification | Characteristics | Handling |
|---|---|---|
| **True duplicate reporting** | Two alerts describe the same bug, same flow, and same exploit conditions; differ in tool/rule/displayed location | Consolidate reports, keep references and evidence from both |
| **Same root cause, multiple paths** | Same sink or buggy function yet multiple entry points/roles/tenants/branches | Can share one root-cause fix ticket, **keep each path and test** |
| **Independent bugs despite same file or sink** | Differ in conditions, data, remediation, or impact; not fully resolved by one shared fix | Track as separate issues or distinct fix items |
| **False positive / infeasible** | Trace stems from analysis approximation; path unreachable or proper protection verified | Classify as false positive with evidence; do not merge to “hide” |
| **Insufficient evidence / scope gap** | Missing code flow, missing test permissions, undetermined profile, scan skipped module | Keep as `INCONCLUSIVE` or `COVERAGE_GAP`; gather more evidence |

**Sharing “same CWE,” “same rule ID,” “same line,” or “same severity” is insufficient to determine a duplicate.** Conversely, different rule IDs or different displayed files/lines do not prove two bugs are independent.

### 2.1. “One Ticket” Does Not Mean “One Exploit Path”

An organization may choose **one shared fix ticket** for a root cause, attaching multiple paths as subtasks, test cases, or evidence. That is a work-management choice, **not deduplication that discards security data**.

Maintain three separate metrics:

1. **Raw alerts:** number of reports emitted by tools.
2. **Unique root causes:** number of verified root causes needing remediation.
3. **Distinct risk paths:** number of distinct entry paths/exploit contexts needing review and regression testing.

One root cause can have **many** paths; one path can contain **many** weaknesses. No simple mathematical rule “2 alerts = 1 vulnerability” applies across all systems.

## 3. Java/Spring Example: Same Sink, Two Entry Points

Suppose a Spring application has a repository using a concatenated query:

```java
@Repository
class ReportRepository {
    private final JdbcTemplate jdbcTemplate;

    ReportRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    List<Map<String, Object>> searchUnsafe(String title) {
        String sql =
            "SELECT id, title FROM reports WHERE title = '" + title + "'";
        return jdbcTemplate.queryForList(sql);
    }
}
```

The `title` data can alter the SQL statement structure. This is a code pattern **requiring remediation** via parameterization. Suppose two controller methods call the same repository:

```java
@RestController
@RequestMapping("/reports")
class ReportController {
    private final ReportRepository repository;

    ReportController(ReportRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/search")
    List<Map<String, Object>> search(@RequestParam String q) {
        return repository.searchUnsafe(q);
    }

    @PreAuthorize("hasRole('ADMIN')")
    @PostMapping("/export")
    List<Map<String, Object>> export(@RequestParam String filter) {
        return repository.searchUnsafe(filter);
    }
}
```

**Analysis assumptions:** method security is enabled and working properly; route `GET /reports/search` permits ordinary users, while `POST /reports/export` is admin-only. Verify in practice because a `@PreAuthorize` annotation does not by itself prove valid runtime method security configuration.

### 3.1. Alerts That May Appear

| ID | Tool/Rule (Illustrative) | Source | Displayed Sink | Initial Assessment |
|---|---|---|---|---|
| A-01 | Semgrep, rule finding unsafe SQL concat | `q` via `search()` | `queryForList(sql)` | Path exists from search API |
| A-02 | CodeQL, SQL-injection query | `q` via `search()` | `queryForList(sql)` | **Duplicate candidate** with A-01 |
| A-03 | CodeQL, SQL-injection query | `filter` via `export()` | Same `queryForList(sql)` | **Same root cause, different path** |
| A-04 | Local rule flagging raw SQL | String concatenation site in repository | Line building `sql` | Likely supplementary report on same root cause |
| A-05 | Controller authorization rule | `POST /reports/export` | `@PreAuthorize` or route | Different issue class, must be evaluated independently |

A-01 and A-02 **can** be merged if their traces are genuinely equivalent (same entry point, same variable, same sink, same conditions, and same fix). A-03 should not be deleted merely because the sink matches A-02: even though the fix locus is shared, the entry path and authorization mechanism differ.

A-05 does not become an “SQL injection duplicate” simply because it shares the handler. If an alert concerns authorization, inspect execution privileges, security filter scope, tenants, and side effects separately. A request blocked for lacking permissions **does not prove** the underlying SQL is safe for authorized users.

### 3.2. Diagram of the Two Paths

```mermaid
flowchart TD
    S1["HTTP GET\n/reports/search?q=..."] --> C1["Controller.search(q)\nordinary user"]
    S2["HTTP POST\n/reports/export?filter=..."] --> G{"Method security\nADMIN?"}
    G -->|"Authorized"| C2["Controller.export(filter)"]
    G -->|"Insufficient privilege"| DENY["Denied"]
    C1 --> REPO["ReportRepository.searchUnsafe(title)"]
    C2 --> REPO
    REPO --> SQL["JdbcTemplate.queryForList\nConcatenated SQL"]
```

**Exposure risk:** the search path open to many users may merit higher priority, yet the admin export path still deserves verification because admins can be tricked into actions, admin accounts can be compromised, or the export API may be broadened later. Priority must rest on impact, privileges, exploitability, and real data; never assume an admin path is safe.

### 3.3. Fix the Root Cause, Verify Every Path

Example using `JdbcTemplate` parameter binding:

```java
List<Map<String, Object>> searchByTitle(String title) {
    String sql = "SELECT id, title FROM reports WHERE title = ?";
    return jdbcTemplate.queryForList(sql, title);
}
```

This fixes the **shared root cause**. After fixing:

- Run repository unit tests verifying the query uses bind parameters.
- Test `GET /reports/search` with valid users and synthetic data.
- Test `POST /reports/export` with a valid admin; under-privileged users must be denied.
- Re-run Semgrep and CodeQL on the exact build/source.
- Verify no other raw SQL paths remain in the repository.

**Do not close A-03 simply because A-01 no longer appears**: confirm that the export endpoint actually invokes the fixed implementation and no other branch/overload exists.

## 4. Same Sink Yet Independent Bugs: When Must They Be Split?

Two paths invoking **one sink function** are not necessarily the same bug. Inspect values, conditions, operation types, and actual protection mechanisms.

### 4.1. Two Data Sources Into Two Different Queries

```java
List<Map<String, Object>> byTitle(String title) {
    String sql = "SELECT * FROM reports WHERE title = '" + title + "'";
    return jdbcTemplate.queryForList(sql);
}

List<Map<String, Object>> byOwner(String owner) {
    String sql = "SELECT * FROM reports WHERE owner = '" + owner + "'";
    return jdbcTemplate.queryForList(sql);
}
```

Both use `queryForList` and may sit in the same file, yet **there are two separate SQL construction sites**. Fixing one method does not remove the risk in the other. Therefore, maintain two root causes or at least two non-interchangeable fix items.

### 4.2. Same Processing Input Yet Different Sensitive Sinks

A `fileName` input can flow to both `Files.readString(path)` and `Files.delete(path)`. Both operations can have path traversal flaws, yet **the impacts differ**: unauthorized data read versus data deletion. Even when sharing a path-building helper, verify each operation and its distinct permissions.

### 4.3. Same Alert Location Yet Different Branch Conditions

Example function handling queries by report mode:

```java
String buildQuery(String key, boolean adminMode) {
    if (adminMode) {
        return "SELECT * FROM reports ORDER BY " + key;
    }
    return "SELECT * FROM reports WHERE title = '" + key + "'";
}
```

Here there are **two SQL construction mechanisms**: a column name used in `ORDER BY` and a value in `WHERE`. Standard bind parameters pass **data values**, not safely substituting all **identifiers** like column names; the `ORDER BY` branch needs an identifier allowlist or fixed queries, whereas the `WHERE` branch needs bind parameters.

An alert at the caller receiving the SQL string might merge both branches into one trace, yet **the remediations differ**. Never mark “fixed” merely because one branch uses a placeholder while the remaining branch still concatenates client column names.

### 4.4. Different Roles, Tenants, or Trust Boundaries

When the same repository is called from an API restricted to tenant Alpha and a public API, inspect:

- Which customer provides the data source, and is it controlled?
- Which path requires authentication or specific roles?
- Do authorization filters/middleware/method security actually execute at runtime?
- Which tenant do the data or operations affect?
- Is one path blocked by a context-appropriate guard?
- Does one path have different side effects or bypass authorization checks?

**Different exposure is not necessarily two root bugs**, yet it is certainly **two contexts to preserve in the record** until evidence justifies how to group them.

## 5. Identifying Duplicates by Trace, Not Line Location

### 5.1. Minimum Data of a Trace

Even across differing report formats, aim to normalize each finding into:

| Attribute | Example | Used For |
|---|---|---|
| **Commit / build** | `abc1234` | Comparing within the same source state |
| **Tool / rule** | `Semgrep/rule-x`, `CodeQL/query-y` | Recording detection origin; not as a unique key |
| **Weakness** | `CWE-89` or injection family | Candidate filtering, insufficient for dedup |
| **Source** | `ReportController.search#q` | Identifying input and trust boundary |
| **Propagation** | Controller → Service → Repository | Understanding traversed layers |
| **Sink** | `ReportRepository.searchUnsafe` / `queryForList` | Identifying sensitive operation |
| **Path conditions** | Route, role, feature flag, branch | Distinguishing feasible paths |
| **Sanitizer / guard** | Bind parameter, `@PreAuthorize`, tenant check | Verifying protection effectiveness |
| **Resource / impact** | SQL database, customer info | Assessing impact |
| **Fix locus** | `ReportRepository.searchUnsafe` | Knowing where to fix |
| **Evidence status** | `CONFIRMED`, `INCONCLUSIVE`, `FALSE_POSITIVE` | Managing certainty |

**Absence of a source or trace does not mean the path matches another finding.** Some rules report only the sink without identifying inputs; if data is insufficient to compare, mark as “candidate duplicate” and review further.

### 5.2. Four Crucial Comparisons

When two alerts point to the same sink:

1. **Input:** same HTTP parameter or two distinct sources (API, message queue, file upload)?
2. **Propagation:** same method/overload calls and branches? Does one path pass a different sanitizer?
3. **Access conditions:** same route, HTTP method, role, tenant, profile, and feature flag?
4. **Fix outcome:** does one change eliminate **both buggy paths** without extra work?

If the answer on any key point is “different” or “unknown,” **do not automatically merge as a confirmed duplicate**.

### 5.3. Normalizing Paths Before Matching

Usually required:

- Convert to relative paths from the repository root, stripping absolute path differences across runners.
- Normalize directory separators appropriately without erasing case sensitivity if the filesystem/language requires it.
- Distinguish human-written files from generated sources; trace to the generator source if the same bug shows up in interfaces/stubs and implementations.
- Use functions/expressions or symbols as more stable anchors than line numbers when refactoring shifts code.
- Distinguish the **same finding across two scan runs** from **two findings within a single scan run**.

A fingerprint strictly tied to line numbers breaks easily when comments are inserted. Conversely, using only function names can wrongly merge two sinks/branches in the same method.

## 6. How to Read Semgrep and CodeQL/SARIF Results

### 6.1. Semgrep: Rule, Location, and Context

Depending on version and run mode, Semgrep JSON output typically includes details like:

```json
{
  "results": [
    {
      "check_id": "example.sql-concat",
      "path": "services/report/src/ReportRepository.java",
      "start": { "line": 18, "col": 10 },
      "end": { "line": 18, "col": 50 },
      "extra": {
        "message": "Review dynamic SQL construction"
      }
    }
  ]
}
```

**This is illustrative JSON, not a complete schema for every Semgrep version.** Depending on engine/rule, metavariables, metadata, fingerprints, traces, or taint info may appear. A pattern finding only states “a call/expression matches the pattern”; **do not infer source→sink from a syntax-only rule**.

When comparing two Semgrep alerts:

- Check `check_id` and rule version/metadata.
- Read the code snippet and the issue type each rule looks for.
- Check whether the two patterns point to the **same SQL concatenation** or different sites.
- For taint findings, compare source, sink, propagation, and feasibility.
- If suppressing a finding, record a specific reason; **never ignore an entire file or entire rule** just to reduce counts.

### 6.2. CodeQL/SARIF: Rule ID, Primary Location, and Code Flows

CodeQL results are usually exported in SARIF; important fields can include:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "CodeQL",
          "rules": [{ "id": "java/sql-injection" }]
        }
      },
      "results": [
        {
          "ruleId": "java/sql-injection",
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/ReportRepository.java"
                },
                "region": { "startLine": 20 }
              }
            }
          ],
          "codeFlows": []
        }
      ]
    }
  ]
}
```

**Example is truncated.** With path queries, `codeFlows`/`threadFlows` can describe sequences of data-flow locations; some findings lack full paths. SARIF also has `partialFingerprints` or tracking IDs to follow results, yet **no fingerprint may replace evaluating source/sink/context**.

Distinguish:

- **Primary location:** where the tool chooses to display the alert.
- **Related locations:** supplementary relevant locations.
- **Code flow:** data/control steps per the tool's modeling capabilities.
- **Fingerprint/tracking ID:** for matching across scan runs; does not prove two exploit paths are identical.

CodeQL may report multiple paths sharing source/sink with differing traces due to modeling. **A dataflow path in a report is not guaranteed proof that all path conditions are feasible**; inspect contradicting branches, reachability, and framework configuration.

### 6.3. Different Tools Does Not Mean Different Bugs

If both Semgrep and CodeQL indicate:

```text
Source: GET /reports/search, parameter q
Flow: ReportController.search → ReportRepository.searchUnsafe
Sink: JdbcTemplate.queryForList(sql concatenated from q)
Fix: Replace concatenation with bind parameter
```

this is a very strong duplicate candidate for the **same path and same root**. You can create one consolidated finding with **two independent evidence references**, rather than two separate fix tickets.

However, if CodeQL also points out `POST /reports/export` passing through the same repository, retain this path as supplementary evidence, even if the dev team chooses one shared fix ticket.

## 7. Grouping Rule: Candidates First, Confirmation Second

### 7.1. Never Use a Single Field to Dedup

These simplistic keys easily over-merge:

| Grouping Key | Possible Distortion |
|---|---|
| `ruleId` only | Merges all bugs of the same type into one |
| `file + line` only | Two independent paths/sources ending at the same line get erased |
| `CWE` only | Merges all SQL injections across the entire app |
| `sink symbol` only | Merges differing routes, branches, and data |
| `message` only | Standardized rule messages match even when code differs |
| Tool-generated `fingerprint` only | Depends on tool algorithm/version; incompatible cross-tool |
| `severity` only | Carries no root cause or exploitation info |

Instead, create **candidate clusters** by similarity of risk family and fix locus, then evaluate deeper to confirm duplicate versus independent paths.

### 7.2. Two-Level Model to Prevent Data Loss

```mermaid
flowchart TD
    A["Raw findings\nSemgrep, CodeQL, other rules"] --> B["Normalize\ncommit, file, rule, source, sink"]
    B --> C["Candidate clusters\nCWE + fix locus + sink"]
    C --> D["Review equivalence\nsource, conditions, role, impact"]
    D --> E["Root-cause record\nfix anchor"]
    E --> F["Path A\nroute, identity, conditions"]
    E --> G["Path B\nroute, identity, conditions"]
    F --> H["Regression test A"]
    G --> I["Regression test B"]
```

Within a ticket, each path should preserve despite sharing a root cause: ID, entry point, role/tenant, received data, sink, conditions, evidence, expected result, and verification status.

### 7.3. Pseudocode for a Conservative Clustering Algorithm

```python
def candidate_key(finding):
    # Creates candidate groups ONLY, does NOT confirm duplicates.
    return (
        finding.weakness_family,
        finding.normalized_fix_locus,
        finding.normalized_sink_symbol
    )

groups = group_by(raw_findings, candidate_key)

for candidates in groups.values():
    for a, b in candidate_pairs(candidates):
        if confirmed_equivalent_path(
            source=a.source,
            other_source=b.source,
            entrypoint=a.entrypoint,
            other_entrypoint=b.entrypoint,
            guards=a.guards,
            other_guards=b.guards,
            conditions=a.path_conditions,
            other_conditions=b.path_conditions,
            impact=a.impact,
            other_impact=b.impact
        ):
            mark_same_path_duplicate(a, b)
        else:
            keep_both_paths_for_review(a, b)
```

This is **design pseudocode**, not a runnable library/command. `confirmed_equivalent_path` requires evidence; you cannot write a simple string comparison that automatically proves every branch and business policy matches.

**Do not automatically convert `keep_both_paths_for_review` into “two confirmed vulnerabilities.”** The outcome may be same root cause with different paths, two independent bugs, false positives, or insufficient evidence.

### 7.4. Symmetry and Transitivity Are Not Always Obvious

For example, A and B share a sink; B and C share a source; that **does not prove A and C are equivalent in exploit path**. If an algorithm merges on “shares at least one field,” using union-find over link chains can build **false mega-clusters**.

Only merge **same-path duplicates** when equivalence criteria are verified for every member; otherwise use a hierarchy of root cause → paths → raw alerts instead of a flat “duplicate” label.

## 8. Verify False Positives Before Merging or Dismissing Alerts

Before deciding a path is duplicate or non-risky, distinguish:

- **True positive:** verified unsafe structure/data flow matching the rule's goal and context.
- **False positive:** tool reports an issue yet evidence shows that violation does not occur in the evaluated scope.
- **Inconclusive:** missing data on branches, permissions, configuration, or flows to decide.
- **Coverage gap:** files, modules, routes, rules, builds, or environments needing checks were not covered.
- **Same issue, new occurrence:** an existing finding re-scanned on a new commit, not necessarily a new vulnerability.

### 8.1. Example of Two Paths, One Blocked by a Guard

Suppose a helper has two callers:

```java
@GetMapping("/public/search")
Object publicSearch(@RequestParam String q) {
    return repo.searchUnsafe(q);
}

@GetMapping("/internal/report")
Object internalReport(@RequestParam String q) {
    if (!currentUser.canManageReports()) {
        throw new AccessDeniedException("No permission");
    }
    return repo.searchUnsafe(q);
}
```

The `publicSearch` path can be invoked with low privilege; `internalReport` requires high privilege if the guard works properly. **An authorization guard does not sanitize SQL injection** for users permitted to call the internal endpoint. Therefore, do not close the internal alert as a false positive solely because `canManageReports()` is present.

Conversely, if a trace passes two **contradictory and invariant** conditions (e.g., the same flag must be both true and false), it may be a false positive from path-insensitive analysis. Check whether variables are reassigned, runtime configs, side effects, and framework dispatch before suppressing.

### 8.2. Sanitizers Only Matter for the Right Sink

An `htmlEscape()` function does not neutralize SQL injection; parameter binding does not replace authorization; checking `isAuthenticated()` does not prove a user has rights on tenant B's resources.

Two alerts with similar sinks where one path binds parameters and one path concatenates strings **should not be merged into two true positives**. Verify each path individually: one may be a false positive while the other is a real bug.

### 8.3. “Not Exploitable in Staging” Does Not Mean Duplicate or False Positive

A route unreached by a ZAP crawler may be due to authentication, feature flags, missing data, or network blocking. This is typically a **coverage gap**, not proof that the route equals another route or does not exist.

If proving exploitability is required, run tests in an authorized environment with synthetic data and record result limitations clearly. Never try dangerous payloads on production or unauthorized resources.

## 9. Cross-Checking SAST and DAST to Verify Each Path

SAST inspects executable-candidate code per an analysis model; DAST sends requests to a **running application**. When multiple paths enter the same sink, DAST/API testing can verify **which entry points are actually accessible** and what privilege levels apply.

### 9.1. Test Matrix for the Reports Example

| Path ID | Identity | Request | Security Expectation | Evidence |
|---|---|---|---|---|
| P-SEARCH | Ordinary user | `GET /reports/search?q=...` | Value q is bound, does not alter SQL structure | Query/bind behavior from test harness, valid response |
| P-EXPORT-ADMIN | Valid admin | `POST /reports/export` | Authorized, filter data is also bound | Auth context, query/bind, functional output |
| P-EXPORT-USER | User lacking admin role | `POST /reports/export` | Denied, sensitive operation not invoked | HTTP status, safe logs / appropriate spy |
| P-SEARCH-ANON | Anonymous | `GET /reports/search` | Follows actual public/login policy | Match route against approved policy |

**No need to simulate SQL injection exploits to prove a query is parameterized:** unit/integration tests can inspect the query statement and passed arguments. If DAST is needed to verify risky behavior, use only isolated environments, approved test payloads, and synthetic data.

### 9.2. What Does ZAP Tell You, and What Does It Not?

- **ZAP passive scan:** helps spot certain issues in observed requests/responses; does not automatically prove all source→sink paths are safe.
- **Authenticated ZAP active scan:** can probe certain bug classes on reachable endpoints, yet still depends on context, login, data types, and scope.
- **Business-oriented API/integration testing:** suitable for confirming paths requiring roles/tenants, branches, side effects, or specific data constraints.
- **SAST/CodeQL traces:** help locate source code and data paths; scanners may not understand every guard/framework.

**Never use “ZAP reported no SQL injection” to close all alerts sharing a sink.** ZAP might reach the search path yet fail to authenticate into the export path; both paths still require separate tracking.

### 9.3. Minimum Evidence per Path

Record following the template:

```yaml
pathId: P-EXPORT-ADMIN
environment: staging
buildId: reports-build-1234
entrypoint: POST /reports/export
identity: qa-admin
role: ADMIN
input: filter
flow: ReportController.export -> ReportRepository.searchByTitle
sink: JdbcTemplate.queryForList
rootCauseId: RC-SQL-001
expected: "Query uses bind parameter and authorized user can export"
observed: "Validated by integration test; attach redacted artifact"
status: VERIFIED_AFTER_FIX
evidenceRef: "secure-artifacts/P-EXPORT-ADMIN-redacted.json"
```

This is a documentation example, **not an executed result**. For real reports, include verifiable logs/test artifacts free of tokens, cookies, personal data, real customer information, or configuration secrets.

## 10. Step-by-Step Triage Workflow

### Step 1 — Confirm Scan Validity

Before deduplicating, verify:

- Exact commit, build, source root, language, and rule/query versions.
- Semgrep/CodeQL genuinely covered necessary controllers, services, repositories, and generated code.
- No parser, extractor, or exclude errors dropped paths.
- Reports from different commits are not merged without a verified tracking mechanism.

**Missing scope is not duplication.** If a path does not appear because the scanner failed to analyze the file, you cannot take “only one alert” to claim the app has only one risky path.

### Step 2 — Normalize Raw Findings

Convert into a common data language: normalized path, rule/CWE, source, sink, method, entry point, role, branch, sanitizer, metadata, and reference to raw artifacts. Data missing from reports must remain **unknown**, never guessed.

### Step 3 — Cluster Candidates

Use a combination of **weakness family + root-cause/fix locus + sink** to group alerts that should be reviewed together. Tool-provided fingerprints can assist tracking within the same tool.

### Step 4 — Verify Path Equivalence

Compare pairs across source, route, method, propagation, guard, role/tenant, branch, sink, and impact. If they represent the same security trace, mark `DUPLICATE_REPORT` and link both evidence sources to the shared path.

If sharing a root cause yet **differing in entry point or conditions**, keep paths separate inside the same root-cause ticket. If the code needing fixes differs, create separate issues or non-interchangeable subtasks.

### Step 5 — Verify Reachability and Risk Level

Check whether requests can reach the handler in the right profile/build; whether branch conditions are feasible; whether guards/sanitizers match the risk class; whether the bug causes side effects or data leaks. Avoid two extreme conclusions:

- “There is a trace from source to sink, so it is definitely exploitable.”
- “There is an auth guard or it didn't reproduce in ZAP, so there is no risk left.”

### Step 6 — Choose Fix Locus and Regression Tests

A root fix can be implemented once, yet **issue closure criteria must include all active paths**. If one path remains untested, set status to `INCONCLUSIVE` or `NOT_RUN` with an owner, rather than marking PASS based on another path's result.

### Step 7 — Produce Two-Level Reports and Track in CI/CD

```text
Root cause RC-SQL-001: Query uses concatenated user data
  Raw alerts: A-01 (Semgrep), A-02 (CodeQL), A-03 (CodeQL)
  Path P-SEARCH: GET /reports/search, ordinary user
    Evidence: SAST trace + integration test
    Status: Fixed and verified
  Path P-EXPORT: POST /reports/export, ADMIN
    Evidence: CodeQL trace + admin API test
    Status: Fixed and verified
  Closure rule:
    Both paths verified AND no unsupported implementation remains
```

A clear two-level record prevents **inflating alert counts** without **under-counting risk paths**.

## 11. Handling Generated Code, Wrappers, and Multi-Rule Detections

### 11.1. Generated Code Shifts Reported Locations

For example, OpenAPI Generator produces controller interfaces; the team's implementation calls a repository. One tool flags the generated stub; another flags the implementation. Both alerts may share the HTTP source and SQL bug, yet **must be traced back to the generating source** to confirm.

- Do not rush to edit `target/generated-sources` files overwritten on every build.
- Find the schema/template, handler, or method the team actually controls.
- Check whether generated code was analyzed when the scanner ran.
- Record the mapping from generated location to original source in the ticket.

### 11.2. Wrappers Change Sink Names

One tool may report `customDb.executeUnsafe(sql)` in the service; another digs deeper and reports `JdbcTemplate.queryForList(sql)` in the wrapper. **Different displayed sink names do not necessarily mean different root causes.** Inspect whether they share the same call and data path.

Conversely, the same wrapper might invoke **two different drivers/overloads** depending on runtime conditions; collapsing everything into one line can omit a path existing only in one profile.

### 11.3. Multiple CWEs/Rule IDs on One Line

An API may simultaneously lack **authorization** and concatenate data into **raw SQL**. Same code line yet differing mechanisms, impacts, and fixes: adding `@PreAuthorize` does not sanitize SQL injection for authorized users; parameterizing SQL does not protect tenant B from unauthorized reads.

**Do not merge issues of fundamentally different natures merely because they share a line or file.** Tickets can be linked via “same component” or “same business flow” without deleting independent fix items.

## 12. Quality Rules for Merging Alerts in CI/CD

Raw alert counts can rise or fall after upgrading an engine or rule pack, even when the true number of root causes is unchanged. Therefore, security gates should assess **new issues, impact, evidence, and coverage**, not merely compare before/after alert counts.

### 12.1. Recommended Pipeline

```mermaid
flowchart TD
    A["PR / commit"] --> B["SAST Semgrep + CodeQL\nright source and build"]
    B --> C["Normalize SARIF/JSON\nstore raw artifacts"]
    C --> D["Check scan scope\nextraction/skip errors"]
    D --> E["Cluster candidates\nrule, source, sink, fix locus"]
    E --> F["Triage\nduplicate vs distinct vs insufficient"]
    F --> G["Root-cause tickets\nwith all risk paths"]
    G --> H["Fix + unit/integration tests"]
    H --> I["Authorized DAST/API tests\nexact role/tenant/path"]
    I --> J["Re-scan + closure gate\nno coverage loss"]
```

### 12.2. Do Not Let Dedup Wrongly Lower Priority

A cluster combining a public API and an admin API calling the same buggy sink **must not average** severities into a “lower” ticket. The safe approach is evaluating each path by accessibility and impact, then prioritizing the root-cause ticket at least according to the **highest-risk path** and organizational policy.

If new findings arrive with a new entry point yet the same old root cause:

1. Update the root-cause ticket with the new path.
2. Assess the exposure of the new path.
3. Add corresponding regression tests.
4. Re-examine the “fixed” status of the root cause if the new path proves the fix was incomplete.

### 12.3. Metrics Worth Tracking

| Metric | Meaning | Note |
|---|---|---|
| `raw_alerts` | Total scanner-emitted findings | Volatile across rules/tools |
| `candidate_groups` | Clusters awaiting review | Not yet confirmed root causes |
| `confirmed_root_causes` | Verified root causes | Reflects root-fix workload |
| `distinct_risk_paths` | Paths to preserve for testing | Not necessarily equal to ticket count |
| `duplicate_report_instances` | Findings merged as truly same path | Must have trace/evidence |
| `false_positives` | Alerts proven not to violate rule goal | Must not mix with duplicates |
| `inconclusive_paths` | Paths lacking evidence | Never mark PASS |
| `coverage_gaps` | Unverified modules/files/routes | Do not infer from 0 findings |
| `verified_paths_after_fix` | Paths with passing regression tests | Basis for ticket closure |

**Do not use “high duplicate rate” as a standalone success KPI.** Aggressive merging can shrink dashboard alert counts while erasing distinct risk paths; quality must be judged by traceability and regression testing.

### 12.4. Data Template for Root Cause + Paths

```yaml
rootCauseId: RC-SQL-001
weakness: CWE-89
fixLocus: ReportRepository.searchUnsafe
status: IN_PROGRESS
rawFindingRefs:
  - semgrep:A-01
  - codeql:A-02
  - codeql:A-03

paths:
  - id: P-SEARCH
    source: ReportController.search.q
    entrypoint: GET /reports/search
    access: ordinary-user
    sink: ReportRepository.searchUnsafe
    rawFindingRefs: [semgrep:A-01, codeql:A-02]
    duplicateReportsConfirmed: true
    verification: PENDING

  - id: P-EXPORT
    source: ReportController.export.filter
    entrypoint: POST /reports/export
    access: admin
    sink: ReportRepository.searchUnsafe
    rawFindingRefs: [codeql:A-03]
    duplicateReportsConfirmed: false
    verification: PENDING

closurePolicy: "All applicable paths tested after root-cause fix"
```

Note that `duplicateReportsConfirmed: false` for P-EXPORT **does not mean false positive**: it is a distinct path sharing the root cause yet not an exact duplicate of P-SEARCH.

## 13. Mistakes to Avoid

1. **“Same line of code means definitely duplicate.”** False if one sink receives data across multiple routes, conditions, and permissions.
2. **“Two tools reporting means definitely two vulnerabilities.”** False if both reports describe the same source→sink→path.
3. **“Different CWE means unrelated.”** Some rules classify differently; read the actual meaning of each alert.
4. **“One shared fix means only one test is needed.”** Insufficient if multiple entry paths or affected features exist.
5. **“Authentication exists, so the injection alert is a false positive.”** Authentication limits callers; it does not make concatenated queries safe for authorized users.
6. **“Not reproducible via ZAP means duplicate or harmless.”** ZAP may lack permissions, requests, data, or access routes.
7. **“Same fingerprint means no need to check trace.”** Fingerprints assist tracking, not proving security equivalence.
8. **“After merging, 1 ticket means 1 path.”** Tickets and paths are two separate data dimensions.
9. **“No alert on the new scan means the fix succeeded.”** Check source coverage, rules, builds, and regression tests.
10. **“Ignoring generated code cuts duplicates without losing anything.”** May lose critical entry points/models; verify impact.
11. **“False positive is a duplicate.”** Two different states: duplicate describes reporting relationships; false positive describes correctness of the security claim.
12. **“Low-feasibility paths can be deleted.”** Record assumptions on profiles, permissions, and conditions; many rare paths can still occur.

## 14. Practical Exercises

### Exercise 1 — Classify Four SQL Alerts

Given the illustrative list:

```text
F1: Semgrep, GET /reports/search?q
    → ReportRepository.searchUnsafe → JdbcTemplate.queryForList
F2: CodeQL, GET /reports/search?q
    → ReportRepository.searchUnsafe → JdbcTemplate.queryForList
F3: CodeQL, POST /reports/export?filter (ADMIN)
    → ReportRepository.searchUnsafe → JdbcTemplate.queryForList
F4: Semgrep, GET /users?name
    → UserRepository.lookupUnsafe → JdbcTemplate.queryForList
```

**Questions:** how many root-cause candidates, how many risk paths? Can F1–F4 be merged into one ticket because they share `queryForList`?

**Guided answer:** F1/F2 are likely duplicates of the **same path**. F3 shares a root cause with F1/F2 yet is a **distinct path** by route/privilege. F4 has its root cause in a different repository; never merge solely for sharing the API sink. Under the assumptions, there are at least **two root causes** and **three paths** (P-SEARCH, P-EXPORT, P-USERS) requiring specific verification.

### Exercise 2 — One Line, Two Fixes

`buildQuery` has two branches: `ORDER BY` accepts a user-chosen column name; `WHERE` accepts a search value. Scanners point both traces to the same execute call.

**Question:** should both be closed if only `WHERE` is switched to bind parameters?

**Guided answer:** No. Dynamic column names need an identifier allowlist or fixed queries; `WHERE` values use bind parameters. The two paths require different fixes; keep both open until tested.

### Exercise 3 — Alert Without Trace

Semgrep flags `subprocess.run(..., shell=True)` on a line; CodeQL reports command injection on the same line with an HTTP input trace.

**Question:** can we confirm they are duplicates?

**Guided answer:** Not enough yet. The Semgrep rule may solely check shell usage, while the CodeQL query checks untrusted input; rule goals do not completely match. They can be managed inside one root-cause ticket if appropriate, yet both evidence types must be recorded and checked so independent shell-usage policies are not dropped.

### Exercise 4 — Running Across Two Tenants

A service calls `findById(id)` for tenants Alpha and Beta. One alert reports BOLA from `GET /api/orders/{id}`, another from `GET /api/admin/orders/{id}`.

**Requirements:** build a table of entry points, roles, tenants/owners, resources, existing permission checks, and output data. Decide whether the repository/service can share a fix, yet preserve both paths if policies/conditions differ. Design Alpha viewer, Beta viewer, and tenant admin tests with synthetic fixtures.

### Exercise 5 — Dashboard After Dedup

A scan has 24 raw alerts. After review, the team confirms 7 duplicate alerts on the same path, 3 false positives, 2 inconclusive, and the remaining findings belong to 5 root causes with multiple paths.

**Question:** can we report “5 confirmed vulnerabilities remaining”?

**Guided answer:** Should not. Check how grouping was done, verification status of each path, metric sources, and root-cause independence. You can report **5 tracked root-cause groups**, along with counts of distinct paths, false positives, and inconclusive items; do not infer “5 exploitable vulnerabilities” while paths remain unverified.

### Exercise 6 — Designing a Quality Gate

Write a minimal CI workflow: run Semgrep and CodeQL → check scan scope → normalize findings → group candidates → review paths → fix root causes → test all paths → re-run. Specify conditions blocking ticket closure when a path remains untested and how to handle new findings with altered fingerprints after refactoring.

## 15. Checklist for Every SAST Alert Merge

- [ ] Confirmed same commit/build or a valid comparison mechanism across verified versions.
- [ ] Confirmed tools scanned the right sources without skipping critical modules/routes.
- [ ] Distinguished pattern audit rules from taint/injection rules by purpose.
- [ ] Preserved raw alerts linked to clusters; never deleted original evidence.
- [ ] Normalized repository paths, code locations, and method/sink names appropriately.
- [ ] Compared source, propagation, sink, and branch conditions instead of only rule ID/line.
- [ ] Considered roles, tenants, HTTP methods, profiles, feature flags, and trust boundaries.
- [ ] Distinguished shared root cause from **same-path** duplicates.
- [ ] Verified sanitizers and guards match the right risk class.
- [ ] Checked reachability; never treated “DAST did not touch” as “infeasible path.”
- [ ] Preserved paths with differing impacts or fixes as separate verification units.
- [ ] Listed clear entry points/paths and owners inside root-cause tickets.
- [ ] Included positive and negative permission tests; checked responses and side effects where appropriate.
- [ ] Upon fixing, re-ran Semgrep/CodeQL and verified no drop in scan coverage.
- [ ] Regression-tested **all active paths** before closing the root cause.
- [ ] Classified duplicate, true positive, false positive, inconclusive, and coverage gap separately.
- [ ] CI/CD reports display raw alerts, unique root causes, and distinct paths separately.
- [ ] Never lowered severity by averaging paths or hiding high-risk paths.

**Conclusion:** **Duplicate alerts** are multiple reports of the same issue and the same path context; **distinct risk paths** are ways data sources reach sensitive operations with conditions, permissions, handling points, or impacts requiring independent verification. A root cause can be fixed once yet require multiple regression tests. Maintaining **raw alerts – root causes – risk paths** reduces SAST noise without hiding real bugs, producing strong data for triage and CI/CD quality.

## References

- [Semgrep Documentation](https://semgrep.dev/docs/) — result structure, pattern/taint rules, and finding management.
- [CodeQL Documentation](https://codeql.github.com/docs/) — dataflow, path queries, queries, and trace-reading methods.
- [SARIF 2.1.0 Specification](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — `runs`, `results`, `locations`, `codeFlows`, and `partialFingerprints` models.
- [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — triage and verification of weaknesses based on source code.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — observing runtime behavior and building authorized tests.
- [OWASP API Security Top 10:2023 – Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — examples of object-level authorization risks.

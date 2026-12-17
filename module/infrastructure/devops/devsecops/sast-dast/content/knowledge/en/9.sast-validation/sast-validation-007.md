# Creating Minimal Reproducible Examples and Controlled Testing

A SAST alert usually starts with a **hypothesis**: “Untrusted data can reach a dangerous operation” or “This processing path may lack a permission check.” To decide whether to fix code, dismiss a false positive, or raise priority, the tester needs to **reproduce the alerted condition** and observe evidence.

In the **SAST Validation** chapter of the **DEVSECOPS_SAST_DAST** module, this lesson guides building **minimal reproducible examples** (MREs), testing in isolated environments, cross-checking Semgrep/CodeQL findings against actual behavior, and verifying fixes. Examples focus on SQL injection and object-level authorization (BOLA/IDOR), along with principles applicable to XSS, SSRF, and file-handling bugs. OWASP ZAP is placed in its proper role: inspecting the behavior of the **running application**, without replacing an understanding of data paths in code.

This lesson does not aim to exploit out-of-scope systems. We operate strictly with **code we control, in-memory databases, synthetic data, and authorized staging**.

After studying, you can:

- Turn a SAST finding into a testable hypothesis: **input → processing path → failure point → observable outcome**.
- Build an MRE small enough to isolate the cause while retaining critical security conditions such as principals, permissions, sanitizers, and frameworks.
- Write both **positive tests** (confirming right behavior) and **negative tests** (proving prohibited behavior is blocked).
- Separate a **demo proving code is buggy** from a **regression test verifying code is fixed**.
- Use logs, data paths, test reports, and version metadata as triage evidence without placing secrets/PII in reports.
- Recognize non-reproduction caused by missing permissions, missing data, mis-scoped rules, or scan revision mismatches with deployed builds.
- Integrate verification steps with SAST, unit/integration tests, and controlled DAST in CI/CD.

## 1. What Does “Reproducible” Mean?

An alert can be examined across four distinct evidence levels:

| Level | Evidence Example | Sound Conclusion | What Remains Unproven |
| --- | --- | --- | --- |
| **Rule match** | Semgrep flags string concatenation in an SQL query | Code structure matches rule condition | Whether the data is actually untrusted |
| **Static flow** | CodeQL shows a path from a request parameter to `execute` | A suspected data path exists in the analysis model | Whether the execution path can run in deployment |
| **Controlled reproduction** | In-memory SQLite test shows input alters query semantics | Bug can be demonstrated in the test model | Impact across all drivers, privileges, and production environments |
| **Validated application behavior** | Staging, exact commit, test accounts, and route yield policy-violating result | Bug confirmed within deployed scope and tested scenario | That all other variants/roles/endpoints were checked |

A good MRE must **answer the exact question being verified**. If the question is “is a function concatenating untrusted data into SQL risky?”, an isolated SQLite lab already provides strong evidence. If the question is “can Alice view Bob's order in the production Spring API?”, you need **authentication, authorization, routing, and owner-scoped data**; a stripped-down Python function is insufficient to conclude about the real system.

### 1.1. Components of an MRE

An MRE typically has:

1. **Input conditions:** code revision, language, libraries, configuration, and assumptions.
2. **Initial data:** a tiny dataset, completely synthetic, with state sufficient to expose the bug.
3. **Test action:** minimal function call, request, or event triggering the path under review.
4. **Actual observation:** return value, HTTP status, recorded effects, sanitized log lines.
5. **Security expectation:** behavior that should occur per policy, not merely per current code.
6. **Control comparison:** changing one factor to show root cause, e.g., using parameterized queries or owner checks.
7. **Repeatability:** execution commands, dependencies, tests, and results verifiable by someone else.

**“Minimal” does not mean “strip all context.”** If a vulnerability depends on roles, tenants, transactions, reverse proxies, or sanitizers, keep that factor in the MRE.

## 2. Safety Boundaries Before Reproducing

Before creating any test, document scope and stop conditions.

| Component | Recommended Setup | Avoid |
| --- | --- | --- |
| **Source code** | Authorized repo/lab, small copy containing only relevant logic | Copying keys, tokens, or internal data into test code |
| **Database** | SQLite `:memory:` or staging DB with synthetic data | Running destructive checks on customer DBs |
| **Running application** | Localhost or owner-authorized staging | Sending probes to production or out-of-scope hosts |
| **Accounts** | User A/B, test admin matching scenario roles | Using real people's accounts or sharing admin tokens |
| **HTTP requests** | Approved methods, endpoints, rates, and operations | Unapproved fuzzing/active scans on side-effecting features |
| **Evidence** | Synthetic values, masked credentials, minimal test logs | Saving cookies, bearer tokens, PII responses in artifacts |
| **Duration** | Scan window, timeouts, and stop controls | Letting scanners run endlessly or exceed approved windows |

**Stop rule:** if requests exceed authorized hosts, modify out-of-scenario data, cause widespread errors, or require unapproved privileges, halt the test and note unverified items. Do not expand testing just to “make the bug show up.”

### 2.1. SAST and DAST Need Different Environments

SAST can analyze a file **without running an API**. DAST requires a running application, routing, and matching accounts/test data. Therefore:

- **MRE for SAST:** can be a Java/Python/TypeScript file and a specific rule.
- **MRE for behavioral bugs:** may need API tests or a Spring application context.
- **MRE for runtime configuration:** may need reverse proxies, cookies, gateways, or auxiliary services.
- **MRE for object authorization:** needs at least **two identities and two differently owned objects**.

A result **not reproduced** in an oversimplified model is insufficient to close a finding as a false positive.

## 3. Minimization Workflow from a Real Finding

Read the finding in order:

```mermaid
flowchart TD
    A["SAST finding: rule, location, code flow"] --> B["Confirm exact commit / rule / language"]
    B --> C["Identify source, sink, or permission check"]
    C --> D["List conditions needed for buggy path to occur"]
    D --> E["Build lab with synthetic data and least privilege"]
    E --> F["Run reproduction + control tests"]
    F --> G{"Observation matches hypothesis?"}
    G -- "Yes" --> H["Fix root cause + regression test"]
    G -- "No" --> I["Inspect assumptions, scope, dataflow, and test bugs"]
    H --> J["Re-scan + verify on deployed build if needed"]
    I --> K["Triage: inconclusive / evidenced false positive / coverage gap"]
```

### 3.1. Step-by-Step Minimization Pattern

Suppose CodeQL reports `request parameter → formatSQL() → database.execute()`:

1. **Keep** the input-receiving function, SQL-building function, database call, and governing conditions.
2. **Trim** UI, unrelated logging, emails, caches, and infrastructure not affecting the buggy path.
3. **Replace** the real DB with in-memory SQLite if tested behavior is equivalent; document limits when SQL dialects differ.
4. **Use** two or three synthetic records, never copying real data.
5. **Choose** minimal input distinguishing “string as data” from “string interpreted as syntax.”
6. **Add** a variant fixed via the right mechanism as a control.
7. **Save** commands and run results: Python version, MRE commit or version, rule ID, and test outcomes.

### 3.2. Do Not Accidentally Remove Bug-Causing Conditions

| If Suspecting… | Must Retain in MRE… | If Removed, You Get… |
| --- | --- | --- |
| SQL injection via wrapper function | Query-building function, input source, and DB sink | Broken source–sink path |
| BOLA/IDOR | Object ID, principals A/B, owner/tenant, and policy | Single-user test cannot prove cross-access |
| XSS on render | HTML/attribute/DOM sink context | Seeing raw JSON misses browser interpretation |
| SSRF via redirect | URL policy, redirects, and isolated test network | Fails to reflect actual destination path |
| Spring `@PreAuthorize` flaw | Spring context, proxies, method invocation style | Calling a plain Java object bypasses interceptor |
| Transaction bug | Multi-step write order, DB state, and rollbacks | Missing side effects needing inspection |

**Preservation principle:** after removing each component, re-run a small test. If the phenomenon vanishes, the removed piece may be an essential condition or minimization altered the bug's nature.

## 4. Fully In-Memory Lab: SQL Injection and BOLA

We will create a file `lab_orders.py` using **only the Python standard library** (`sqlite3` and `unittest`). No server, network, external database, or credentials are involved. The lab illustrates three functions:

- `find_order_unsafe`: uses string concatenation in SQL—an intentionally unsafe example.
- `find_order_parameterized_only`: SQL is parameterized yet lacks owner checks—helps distinguish injection from authorization.
- `find_order_authorized`: SQL is parameterized and binds owner from verified identity—expected behavior of the “view only own orders” use case.

### 4.1. Complete Sample File

```python
# lab_orders.py -- FOR ISOLATED LAB USE ONLY
import sqlite3
import unittest


def make_db():
    """In-memory database using entirely synthetic data."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE orders (
            id TEXT PRIMARY KEY,
            owner_id TEXT NOT NULL,
            total_cents INTEGER NOT NULL
        );
        INSERT INTO orders VALUES ('A1', 'alice', 120000);
        INSERT INTO orders VALUES ('B2', 'bob',   180000);
    """)
    return conn


def to_dict(row):
    return dict(row) if row is not None else None


def find_order_unsafe(conn, order_id):
    """Intentionally unsafe example: concatenates input into SQL."""
    sql = (
        "SELECT id, owner_id, total_cents "
        "FROM orders WHERE id = '" + order_id + "'"
    )
    return to_dict(conn.execute(sql).fetchone())


def find_order_parameterized_only(conn, order_id):
    """Does not concatenate SQL, yet lacks ownership checks."""
    row = conn.execute(
        "SELECT id, owner_id, total_cents FROM orders WHERE id = ?",
        (order_id,),
    ).fetchone()
    return to_dict(row)


def find_order_authorized(conn, order_id, verified_user_id):
    """
    Assumes verified_user_id comes from the server's auth context,
    not arbitrarily from client query/body.
    """
    row = conn.execute(
        "SELECT id, owner_id, total_cents FROM orders "
        "WHERE id = ? AND owner_id = ?",
        (order_id, verified_user_id),
    ).fetchone()
    return to_dict(row)


class ControlledReproductionTests(unittest.TestCase):
    def setUp(self):
        self.conn = make_db()

    def tearDown(self):
        self.conn.close()

    def test_01_unsafe_sql_interprets_input_as_query_syntax(self):
        # Strictly a harmless probe against the in-memory DB.
        probe = "' OR '1'='1"
        observed = find_order_unsafe(self.conn, probe)
        # Function should not find an ID literally matching the probe.
        # Returning a row illustrates the SQL condition changed.
        self.assertIsNotNone(observed)

    def test_02_safe_sql_does_not_interpret_probe(self):
        probe = "' OR '1'='1"
        observed = find_order_authorized(
            self.conn, probe, "alice"
        )
        self.assertIsNone(observed)

    def test_03_parameterization_alone_does_not_enforce_owner(self):
        # Suppose Alice can call this function with Bob's ID.
        observed = find_order_parameterized_only(
            self.conn, "B2"
        )
        self.assertEqual(observed["owner_id"], "bob")

    def test_04_alice_cannot_read_bobs_order(self):
        observed = find_order_authorized(
            self.conn, "B2", "alice"
        )
        self.assertIsNone(observed)

    def test_05_alice_can_read_own_order(self):
        observed = find_order_authorized(
            self.conn, "A1", "alice"
        )
        self.assertEqual(observed["id"], "A1")
        self.assertEqual(observed["owner_id"], "alice")


if __name__ == "__main__":
    unittest.main()
```

Run on a lab machine with Python 3 and no external packages needed:

```bash
python -m unittest -v lab_orders
```

**Expectation:** five tests pass when the example and environment match as written. This **does not mean `find_order_unsafe` is safe**. Test 01 intentionally verifies that vulnerable behavior *exists* in the unsafe function. Test 03 intentionally demonstrates the missing owner check when calling the SQL-parameterized-only function.

### 4.2. Reading Each Test's Meaning Accurately

| Test | Condition | Evidence | Interpretation |
| --- | --- | --- | --- |
| 01 | Probe on in-memory DB calls unsafe function | Outcome differs from exact ID lookup | Illustrates SQL affected by input |
| 02 | Same probe with parameterized and owner-scoped query | No row found | Fix does not interpret probe string as syntax |
| 03 | Calling ID-only lookup with Bob's order | Returns Bob-owned record | Parameterization **does not replace authorization** |
| 04 | Alice requests Bob's order via owner-scoped function | No data returned | Query path prevented cross-access in the test model |
| 05 | Alice requests Alice's order | Valid record returned | Fix does not block authorized functionality |

A **vulnerability reproduction test** may PASS when it observes dangerous behavior. Meanwhile, a **security regression test for CI gating** must PASS when the system **blocks the dangerous behavior**. Never use tests 01/03 as “application is safe” product criteria; they demonstrate buggy variants, while tests 02/04/05 check the desired policy on the fixed version.

### 4.3. Why Does a Minimal Probe Work?

In the unsafe function, input is concatenated into:

```sql
SELECT id, owner_id, total_cents
FROM orders
WHERE id = '' OR '1'='1'
```

The `OR '1'='1'` expression alters the filter condition. In the lab, returning a row proves input entered **SQL syntax**, no longer treated solely as an ID value.

In the safe function:

```sql
SELECT id, owner_id, total_cents
FROM orders
WHERE id = ? AND owner_id = ?
```

The driver passes inputs as **parameter values**, so the probe string does not become SQL structure. The `owner_id = ?` condition solves a distinct problem: restricting results to the server-verified principal.

This example **does not need** destructive payloads, admin privileges, system queries, or real data. Driver behavior, SQL dialects, and execution mechanics may differ from the application's DB; that limitation must be noted in the MRE report.

## 5. Turning Reproduction Results into Regression Tests

A proper fix workflow does not stop at “showed the bug.” You must ensure prohibited conditions are rejected **after every code change**.

### 5.1. Testing Security Invariants

For the order-reading use case, define invariants:

1. **Input is data, not SQL syntax.** Any arbitrary ID string must not alter query structure.
2. **Users see only objects within allowed scope.** Bob's order must never be returned to Alice.
3. **Valid cases continue working.** Alice can view her own order.
4. **Error states do not leak secrets.** In real APIs, bodies must not contain SQL statements or sensitive stack traces.
5. **Auxiliary resources remain unaltered.** A read request must not cause unintended side effects.

These invariants can become unit/integration tests. When adding admin, support, or tenant roles, expand the matrix rather than assuming the owner condition fits every use case.

### 5.2. “Red → Green” for Fixes

| Step | Action | Expected Result |
| --- | --- | --- |
| **Red** | Write a test asserting Alice cannot view Bob's order on current code | Test **fails** if code lacks owner checks |
| **Fix** | Switch query to parameterized query + appropriate object permissions | Bug cause eliminated |
| **Green** | Re-run negative/positive tests | Cross-access rejection and valid read tests both pass |
| **Rescan** | Scan SAST with the same rules on the fix commit | Finding resolved or explained if rule still triggers |
| **Runtime verify** | Test staging API deploying fix commit, within permitted scope | HTTP behavior and data comply with policy |

A test asserting only that an error returns `500` **is not** an SQL injection fix test. It may prove the app crashes on input; assert safe behavior at the right layer.

### 5.3. Tests Must Separate Injection Flaws from Authorization Flaws

A common flawed fix: using parameterized queries while still calling `findById(id)` without checking the caller. Injection is fixed, yet BOLA persists. Conversely, adding `owner_id` into concatenated SQL still leaves SQL injection exposed.

Therefore, always maintain **two independent test suites**:
- **SQL boundary:** input cannot interfere with SQL statement structure.
- **Authorization boundary:** principal cannot act outside assigned owner/tenant/permission boundaries.

## 6. Static MREs and Scanner Results: What to Reproduce?

Not every SAST alert requires running a full web app to verify. For a structural rule, you can create a **small code sample** and run that exact rule.

Fake unsafe source example:

```python
# unsafe_case.py
def query_bad(conn, raw_id):
    sql = "SELECT id FROM orders WHERE id = '" + raw_id + "'"
    return conn.execute(sql).fetchall()
```

Fixed example:

```python
# safe_case.py
def query_safe(conn, raw_id):
    return conn.execute(
        "SELECT id FROM orders WHERE id = ?",
        (raw_id,),
    ).fetchall()
```

A good rule test suite checks:
- The scanner **detects** the unsafe case if the rule promises to catch that shape.
- The scanner **does not alert** the safe case due to parameterization.
- The rule does not merely match comments, documentation string literals, or unrelated method names.
- If the rule promises taint/dataflow, tests include data flowing through intermediate variables and wrapper functions.
- If the scanner lacks support for a syntax/framework form, the unverified scope is explicitly recorded.

**Do not judge a rule accurate just because it matches one file written to “fit the pattern.”** Negative cases are needed to measure rule quality and prevent false positives.

### 6.1. Tying Hypotheses to a Specific Rule

Triage table:

| Field | Example | Must Verify |
| --- | --- | --- |
| Rule ID | `python.sql-string-concat` | Is the rule enabled and loaded properly |
| CWE | `CWE-89` | Does it match the actual injection mechanism |
| Location | `repository.py:42` | Which commit owns the file/line |
| Source | HTTP query/body or function parameter | Is it controlled by the caller |
| Sink | `cursor.execute` | Is it genuinely an SQL-executing API |
| Propagation | String concat/format/via helper | Which steps can the tool track |
| Sanitizer/control | Prepared statement, allowlist | Does protection fit the sink |
| Reproducer | `lab_orders.py`, tests 01/02 | Does the MRE retain bug-causing conditions |
| Outcome | Confirmed / FP / inconclusive | Is there enough evidence for the conclusion |

If a rule attaches CWE-89 to every `execute` call, it may falsely flag constant queries or parameterized queries. Analyze metadata, rule implementation, and data paths before confirming.

## 7. Practice with Semgrep in a Test Repository

Assume Semgrep is installed and `lab_orders.py` sits inside an authorized test directory. One source scan command is:

```bash
semgrep scan --config auto --json \
  --output semgrep-lab.json lab_orders.py
```

**Reading the command accurately:**
- `--config auto` selects matching rules per your version/platform mechanism; it **does not guarantee** detecting all SQL injection patterns.
- `lab_orders.py` limits scan input; it is not the entire repository.
- `--json --output` writes the report; reviewers must still read logs/warnings regarding parsers, rules, and analyzed file counts.
- If the result shows **0 findings**, check whether rules actually include matching patterns and the code was scanned. Never conclude the MRE is safe from the number 0 alone.

### 7.1. When the Rule Misses the MRE

Follow in order:

1. Did the scanner command succeed? Were there config/parser errors?
2. Were CWE-89 rules loaded?
3. Does the rule inspect only local syntax or include dataflow?
4. Does code use string concatenation, f-strings, ORM, prepared statements, or wrappers outside the rule pattern?
5. Was the source ignored/excluded?
6. Does the rule require languages/frameworks or options missing in the environment?

If the scanner misses a lab-proven vulnerability, that is a **detection limit of the evaluated rule/config**, not automatically proof that all SAST is useless. Expand rule tests, add queries, or use alternative methods while documenting uncovered areas.

### 7.2. False Positives Need Safe Controls

Example query built from a constant set:

```python
SORT_COLUMNS = {
    "newest": "created_at",
    "amount": "total_cents",
}

def list_orders(conn, sort_key):
    column = SORT_COLUMNS.get(sort_key)
    if column is None:
        raise ValueError("Unsupported sort key")

    # Column name is a constant selected from a closed allowlist.
    sql = "SELECT id FROM orders ORDER BY " + column
    return conn.execute(sql).fetchall()
```

A rule looking solely for string concatenation near `execute` may flag CWE-89. During triage, inspect **every assignment path** to `column` to prove it accepts only app-defined constant column names. This can be a false positive of an overly broad rule; do not rush to disable the rule repository-wide.

Key point: SQL parameterization is for **data values**, not placeholder substitution for column names/identifiers in every driver; a closed allowlist fits SQL structural portions that must be selected.

## 8. Practice with CodeQL: Keeping the Right Analysis Environment

CodeQL builds a **code database** and runs queries. Inter-procedural reproduction requires a database holding sufficient code, dependencies, language versions, and matching queries.

Illustrative CLI example on a Python project, given CodeQL CLI and corresponding query pack:

```bash
codeql database create ./codeql-db \
  --language=python --source-root=.

codeql database analyze ./codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql-lab.sarif
```

A finding with code flow can help trace:

```text
Input from request
    → parseOrderId(...)
    → service.lookup(...)
    → buildQuery(...)
    → cursor.execute(...)
```

**Checkpoints:**

- Was the database extracted from the exact **revision** and source root?
- Were there extraction, language parser, dependency errors, or skipped modules?
- Which query suite ran, and does it cover the sink type under review?
- Does code flow traverse any sanitize/allowlist or authorization functions?
- Does SARIF point to the right source file/line, not a different checkout?
- Did a finding vanish after a fix because of **remediation logic** or because rule/analysis scope changed?

Empty SARIF results do not prove an application is bug-free when queries or source sets are inappropriate.

### 8.1. Building an MRE for Inter-Procedural Dataflow

If a real finding spans three layers controller → service → repository, **do not shrink it into a single string concatenation** and claim you verified inter-procedural engine capabilities. For that capability, retain at minimum:

- Source-creating function or entrypoint.
- Functions passing, returning, or transforming data.
- Target sink.
- Sanitizers/guards if present.
- Calls and types sufficient for the tool to resolve inter-procedural relationships.

You can build a first stripped-down version **to verify the vulnerability** and a second version **to test the detection capability of inter-procedural rules**. Two distinct questions need not share one MRE.

## 9. Authorization Flaws: Reproducing at Service and HTTP Levels

For BOLA/IDOR, a unit MRE proves a function reads objects by ID without owner scope. Yet to confirm an application bug, check **whether users can actually call that path**, and whether policies exist in middleware, database RLS, or another layer.

### 9.1. Minimal Two-User Matrix

Suppose the test database has:
- Order `A1` owned by `alice`.
- Order `B2` owned by `bob`.
- Principals `alice` and `bob` authenticated in tests, not self-declared by callers.

| Caller | Object | Expectation | Bug Condition |
| --- | --- | --- | --- |
| Alice | A1 | Allowed | If denied, policy or test setup needs inspection |
| Alice | B2 | Must not return Bob's data | If B2 data is returned, BOLA indicated |
| Bob | B2 | Allowed | Patch must not break legitimate cases |
| Bob | A1 | Must not return Alice's data | Ensures bidirectional control |
| Anonymous | A1/B2 | Blocked per auth policy | Distinguish auth failures from object-permission flaws |
| Test admin | A1/B2 | Per declared admin rules | Never assume admins inherently have rights to all data |

With multiple tenants, add records and accounts from **another tenant**; for updates/deletes, add checks verifying **no data changes** after rejected requests.

### 9.2. Spring Security MREs Need Application Context When Testing Annotations

Example alert on internal calls:

```java
@Service
class OrderService {
    public OrderDto readOrder(long id) {
        return this.readRestricted(id);
    }

    @PreAuthorize("hasAuthority('ORDER_READ')")
    public OrderDto readRestricted(long id) {
        // Illustrative query or object read.
        throw new UnsupportedOperationException();
    }
}
```

With **Spring AOP proxy-based** method security, `this.readRestricted(id)` may bypass the security interceptor. To verify accurately:

1. Run tests inside a Spring application context with method security enabled.
2. Call the method **through the bean/proxy** for the protected case.
3. Call the entrypoint containing `this.readRestricted(...)` and observe behavior.
4. Use principals with/without `ORDER_READ`; capture response or exception outcomes.
5. Fix by placing permissions on the invoked entrypoint or restructuring beans appropriately; retest.

A unit test using `new OrderService()` directly bypasses proxies and drops the tested condition. Conversely, merely reading annotations does not prove checks take effect.

### 9.3. When Can a BOLA False Positive Be Excluded?

Only when evidence proves the authorization policy **is genuinely enforced**, such as:
- Repository query filters by owner/tenant from a server-verified principal.
- Service-layer authorization policy is always invoked before returning/writing objects.
- DB Row-Level Security operates properly on the app's connection/role and cannot be bypassed.
- Integration tests with two identities confirm cross-access is blocked.

Saying “the controller has `@PreAuthorize`” is insufficient if the annotation only checks a broad role or a call path bypasses the interceptor.

## 10. Controlled Dynamic Testing and the Role of ZAP

SAST proves hypotheses from source/IR. DAST sends requests to an **actual deployment** to verify behavior. A baseline/passive ZAP pass can help inspect certain responses, headers, and configs, yet **does not thoroughly test SQL injection or BOLA on its own**.

If the project permits dynamic testing, a sound workflow:

1. Choose isolated staging/local sandbox, record deployment ID or image digest and commit.
2. Confirm permitted hosts, routes, HTTP methods, and scan types.
3. Seed synthetic data; create Alice/Bob accounts and required roles.
4. Verify login via safe endpoints or reliable session markers; avoid mistaking `401` responses for security outcomes.
5. Send **specific test scenarios** matching the API contract with predefined inputs.
6. Compare responses and side effects against expectations; do not check status codes alone.
7. Revoke secrets/sessions, clean up test data, and store sanitized evidence.

### 10.1. Conceptual Request Example

```http
GET /api/orders/B2 HTTP/1.1
Host: staging.example.test
Accept: application/json
Cookie: session=<redacted-alice-test-session>
```

Expectation when Alice lacks rights to view B2: API returns none of Bob's data; status may be `403` or `404` per contract. What must be verified is **no content leak, no side effects, and the session genuinely belongs to Alice**.

`staging.example.test` is a hypothetical host. Do not copy real cookies into issues. Do not send requests to systems outside authorized scope.

### 10.2. When Using ZAP

Passive baseline example in authorized staging:

```bash
zap-baseline.py -t https://staging.example.test -J zap-baseline.json
```

This result is **insufficient** to close SQL injection or BOLA findings without appropriate scenarios/access paths. For authenticated scans, configure authentication, contexts, users, session handling, and route/API schemas matching the app. Run active scans only with explicit scope and side-effect controls.

**Never take a scanner's “0 alerts” as negative proof** if it failed to log in, failed to crawl the right endpoints, or failed to trigger required business states.

## 11. False Positives: How to Prove with Grounds?

A false positive is a **finding that does not reflect a real bug in the verified context**, not simply an alert hard to reproduce.

### 11.1. Example: Rule Sees SQL Concatenation Yet Input Comes Strictly from an Allowlist

```python
ALLOWED_ORDER = {
    "latest": "created_at DESC",
    "oldest": "created_at ASC",
}

def order_by_sql(key):
    clause = ALLOWED_ORDER.get(key)
    if clause is None:
        raise ValueError("Unknown ordering")
    return "ORDER BY " + clause
```

String concatenation occurs, yet `clause` comes solely from an app-defined constant set, assuming no other assignment paths. An overly broad rule may report SQL injection.

To conclude false positive:

1. Confirm all calls to `order_by_sql` and inputs to `key`.
2. Verify the dictionary is genuinely controlled, receiving no dynamic user entries.
3. Verify the result is not concatenated with other data before the sink.
4. Write negative tests with inputs outside allowed keys.
5. Document evidence and review rules/intervals.

Do not dismiss a finding solely because a function is named `sanitize` or because testing with one input caused no error.

### 11.2. “Not Yet Reproduced” Situations Differ from False Positives

| Status | Evidence | Conclusion to Record |
| --- | --- | --- |
| Cannot run MRE due to missing dependencies | Build/extraction error | **Blocked / incomplete**, not FP |
| Code path exists yet feature flag is off on staging | Staging config | **Not reproduced in this deployment**, check other environments |
| SAST reports source→sink, test lacks authorized user | Missing session or test data | **Inconclusive**, missing conditions |
| Rule flags string derived strictly from constant allowlist, all paths proven | Code and tests confirm | **Substantiated false positive** |
| Rule flags real bug in code yet route is internal-admin only | Access path restricted | **Finding needing risk assessment**, not automatically FP |
| Finding vanishes after rule/exclude change | Scan metadata differs | **Coverage/config changed**, fix not proven |

### 11.3. Avoid Overly Broad Suppressions

If suppressing a proven false finding:
- Suppress only the specific location/rule, never disable an entire CWE or module.
- Record owner, rationale, verification evidence, and review triggers.
- Add rule tests to prevent recurring false positives where possible.
- Preserve visibility into new findings of the same class elsewhere.
- Revisit suppressions whenever code or frameworks change.

## 12. False Negatives: When the Lab Has a Bug Yet the Scanner Is Silent

This is an opportunity to improve **rule coverage**, not a reason to discard the lab.

Common causes:

- Source code falls outside scanner scope.
- Rule disabled, config load failed, or language unsupported.
- Scanner catches only direct concatenation inside `execute`, missing intermediate variables.
- Data passes through wrappers, reflection, callbacks, or async unmodeled by the engine.
- Actual sink is a custom library API not yet recognized.
- Code built from different branches/profiles, or CodeQL DB missed modules.
- Rule assumes sanitizers/validation mismatched with the application.

To investigate, maintain **a test pair**:

```text
P1: Untrusted input -> SQL concat -> execute   (expect rule to alert)
N1: Untrusted input -> placeholder -> execute  (expect rule not to alert)
```

Then expand:
- P2: data passes through a wrapper function.
- P3: data passes through intermediate variables/fields.
- N2: column name chosen strictly via constant allowlist.
- N3: code sits in comments or demo strings, not runtime calls.

If the scanner drops P2/P3, document **current limits** clearly rather than overstating full inter-procedural dataflow coverage.

## 13. Evidence Trail: Reproducible Without Exposing Secrets

Another person must be able to read the issue and repeat the outcome **in an authorized environment**, without needing real secrets.

### 13.1. Reproduction Record Template

```yaml
# Illustrative report form, not a scanner schema.
reproduction:
  finding_id: "SAST-EXAMPLE-007"
  rule_id: "example/sql-concat-to-execute"
  cwe: "CWE-89"
  conclusion: "confirmed-in-isolated-lab"
  source_revision: "commit-sha-of-code-being-reviewed"
  scanner:
    name: "Semgrep-or-CodeQL"
    version: "record-actual-version"
    ruleset: "record-actual-ruleset-and-version"
  scope:
    source_file: "lab_orders.py"
    test_environment: "local-sqlite-memory"
    real_services_contacted: false
  hypothesis: >
    ID data concatenated into SQL can alter query structure.
  setup: "Python 3; only standard library; fake rows A1/B2"
  command: "python -m unittest -v lab_orders"
  observed:
    vulnerable_variant: "Returns a row for a non-existent ID probe"
    corrected_variant: "No row for same probe"
  expected_security_behavior: >
    ID treated strictly as value; users cannot view out-of-privilege objects.
  limitations:
    - "In-memory SQLite, not production database"
    - "Real HTTP endpoints or sessions not yet tested"
  verification:
    - "unit-and-negative-tests-passed"
    - "sast-rescan-on-fix-commit-pending"
  owner: "backend-team"
```

All values are illustrative. For real findings, replace with measured data. Marking `confirmed-in-isolated-lab` **must not** automatically escalate into “confirmed production exploit.”

### 13.2. What Should and Should Not Be Attached

**Should save:**
- Commit SHA, module, scanner/rule version, relevant errors/warnings.
- MRE using only synthetic data, test files, and run commands.
- Expected vs. actual, assertions, status codes, or sanitized values.
- Prerequisites: roles, feature flags, DB types, routing, required configs.
- Patches, regression tests, re-scan results, and remaining gaps.

**Should not save:**
- Cookies, bearer tokens, passwords, private keys, or DB connection strings.
- Real user data/PII in HTTP responses and screenshots.
- Full proxy histories if containing credentials.
- Payloads or queries modifying/deleting data outside the lab.
- Claims that “all environments are safe” after running only local tests.

## 14. Classifying Results and Next Decisions

```mermaid
flowchart TD
    A["Ran MRE / tests?"] --> B{"Environment and preconditions complete?"}
    B -- "No" --> C["Inconclusive / blocked: record what is missing"]
    B -- "Yes" --> D{"Reproduced policy-violating behavior?"}
    D -- "Yes" --> E["Confirmed in scope; fix + regression test"]
    D -- "No" --> F{"Proven code path is safe?"}
    F -- "Yes" --> G["False positive with evidence"]
    F -- "No" --> H["Not reproduced; expand conditions/testing"]
    E --> I["SAST rescan + verify on deployed build"]
    G --> J["Narrow suppress / improve rule"]
```

### 14.1. Decision Rules

| Outcome | Appropriate Action |
| --- | --- |
| **Confirmed** | Prioritize by impact, fix exact mechanism, add regression tests, re-scan and re-test |
| **False positive** | Document controls and evidence; tune rule or narrowly suppress |
| **Inconclusive** | State missing conditions, assignee, and how to collect next evidence |
| **Not reproducible in tested environment** | Do not generalize; cross-check feature flags, principals, configs, revisions, and data |
| **Scanner did not detect known lab issue** | Investigate rule/scope/engine; add rule tests or manual analysis |
| **Fixed in code but not deployed** | Verify build/artifact/release received patch before closing runtime status |

### 14.2. Severity Does Not Come from How “Impressive” a Probe Looks

A probe yielding surprising output is technical evidence, yet prioritization must weigh:

- Internet-accessible path, internal-only, or background task.
- Login requirement, specific permissions, and required data/feature flags.
- Impact on confidentiality, integrity, or availability.
- Database/service privileges and network controls.
- Attacker ability to control input and practicality of the exploit path.
- Affected permissions and data in the operating app version.

Never use a rule's severity score as the final word on CVSS or impact level.

## 15. Common Mistakes When Writing MREs

| Mistake | Why It Causes Wrong Conclusions | How to Fix |
| --- | --- | --- |
| MRE overly minimal, strips all auth | Removes BOLA-producing conditions | Retain two principals, differently owned data, and policies |
| Writing only success tests | Fails to test prohibited behavior | Add negative, cross-user, and cross-tenant tests |
| Writing tests just so scanner “goes red” | Depends on rule shape, fails to measure correctness | Test behavior independently of scanners too |
| Testing with only an admin account | Admins may legitimately view all objects per policy | Use buyers A/B, admin, and matching data |
| Unit test calls `new Service()` then concludes Spring annotations don't run | Lacks proxies/application context | Add integration tests via Spring-managed beans |
| Scanner silent so code called safe | Rules or scope may be missing | Verify scanner health/capabilities; retain bug-proving lab |
| MRE uses real DB | Causes side effects and leaks data | In-memory SQLite or isolated test DB |
| Treating `500` errors as certain proof of injection | 500 can stem from many causes | Check source→sink and verify semantic changes |
| Closing immediately because finding vanished | File/rule might have been excluded from scan | Compare scope/rules and regression tests |
| Putting full responses and cookies into tickets | Leaks data, widens incident scope | Redact at source, minimal artifacts |
| Testing only UI-driven paths | Client-side validation can mask server bugs | Direct unit/API tests within authorized scope |
| Copying demo payloads to production | Outside safety boundaries, service risk | Keep tests in approved lab/staging |

## 16. Integrating Reproduction and Verification into CI/CD

CI/CD aims to turn one-off manual verification into **repeatable, small, reliable tests** while keeping SAST/DAST properly scoped.

### 16.1. Proposed Workflow

```mermaid
flowchart LR
    A["PR / commit"] --> B["SAST: Semgrep/CodeQL"]
    B --> C["Triage finding and build isolated MRE"]
    C --> D["Write negative/positive regression tests"]
    D --> E["Fix code and run unit/integration"]
    E --> F["Re-scan SAST on exact revision"]
    F --> G["Deploy isolated staging"]
    G --> H["Controlled DAST/API scenarios"]
    H --> I["Report evidence, coverage, and release decision"]
```

**DAST is not required for every finding.** For flaws manifesting purely in local code or message workers, proper unit/integration tests provide better evidence. For bugs depending on gateways/sessions/headers or multi-role authorization policies, verify real runtime paths.

### 16.2. Separating Three Types of Failures

| Group | Example | Gate Significance |
| --- | --- | --- |
| **Scanner failure** | Semgrep fails to load rules; CodeQL extractor fails or source root empty | Analysis incomplete; never treat as 0 findings |
| **Security test failure** | Alice reads Bob's order post-fix; query no longer parameterized | Security regression; must fix |
| **Environment/test fixture failure** | Test DB fails to init; staging token expired | Insufficient evidence; fix fixture/session and re-run |

A job exiting 0 while the scanner skipped critical files remains a **coverage** issue. Conversely, a demo test intentionally observing buggy behavior can pass without reflecting product safety.

### 16.3. Pipeline Pseudocode

```yaml
# Policy pseudocode; not a specific CI's executable configuration.
security_validation:
  pr:
    run:
      - sast_scan_exact_commit
      - unit_security_regression_tests
      - relevant_integration_tests
    require:
      - scanner_completed_with_expected_scope
      - security_invariants_pass
    store:
      - tool_and_rule_versions
      - file_and_module_coverage
      - findings_with_redacted_evidence

  staging:
    preconditions:
      - approved_target_and_time_window
      - isolated_test_data
      - scoped_test_accounts
      - deployment_matches_fix_commit
    run:
      - targeted_api_authorization_tests
      - approved_dast_checks
    always:
      - redact_reports
      - revoke_test_credentials_if_applicable
      - clean_test_data

  triage:
    statuses:
      - confirmed
      - false_positive_with_evidence
      - inconclusive
      - not_reproduced_in_scope
    require_owner_and_rationale: true
```

When converting into real workflows, pick a fitting CI, configure secret stores, set timeouts, artifact permissions, and cleanup logic on failed or canceled jobs. Never store credentials in source or test fixtures.

## 17. Self-Practice Exercises

### Exercise A — Scanner Reports SQL Injection Yet Tests See Nothing

**Prompt:** CodeQL traces input → `execute`. Local SQLite tests fail to reproduce because the product's database uses an API with different placeholders.

**Analysis:** identify differences between lab and runtime (driver, SQL dialect, placeholders, wrappers, query builders). An SQLite MRE only verifies an equivalent mechanism, not replacing how the product driver actually calls SQL. Adjust the test environment or add integration tests on an authorized test DB. Do not auto-close as false positive.

### Exercise B — Parameterized Query Present Yet Users Still Cross-Read

**Prompt:** API calls `findById(id)` with JPA; no concatenated SQL strings remain, yet Alice can view Bob's order.

**Analysis:** this is an **object-level authorization** flaw, not SQL injection evidence. Enforce owner/tenant checks from a verified principal, testing A→B and B→A alongside legitimate A→A/B→B functionality.

### Exercise C — Rule Has False Positive Due to Allowlist

**Prompt:** Semgrep flags concatenated `ORDER BY` yet column names come solely from a constant mapping.

**Analysis:** trace all paths creating the value, ensure no dynamic mapping mutations, write tests verifying unknown inputs are rejected. Once sufficiently proven, record false positive with evidence and improve the rule/narrow exception.

### Exercise D — MRE Dropped Middleware

**Prompt:** A developer copies a Spring method into a unit test, instantiates with `new`, and proves `@PreAuthorize` does not fire.

**Analysis:** that test lacked Spring-managed proxies. Write an integration test with application context and properly configured method security, testing calls via bean and self-invocation to determine whether a real bypass exists.

### Exercise E — DAST Reports 0 Alerts Due to Session Expiration

**Prompt:** ZAP scans staging for 40 minutes while the test token expires after 15 minutes; many routes return `401`.

**Analysis:** cannot conclude private routes are safe. Record coverage gap, add controlled session healthcheck/renewal or split scan passes, and re-run within approved scope.

### Exercise F — Patch Merged Yet Staging Still Fails

**Prompt:** Regression tests on the new commit pass, yet staging returns wrong data.

**Analysis:** check image digest, build commit, caches, feature flags, deployment rollout, and routing to the service; staging may still run an old artifact. Never infer from tests on a new commit to an unupdated deployment.

### Exercise G — Flaky Tests Due to Shared State

**Prompt:** Cross-user tests intermittently pass and fail because parallel tests write to a shared staging DB.

**Analysis:** isolate fixtures, reset data and record identifiers, avoid run-order dependencies; if isolation is impossible, mark tests inconclusive and fix the environment. Never use flaky results to claim absence of bugs.

### Exercise H — Alert Cannot Reproduce in Staging

**Prompt:** SAST finding sits in code disabled by a feature flag on staging; on release branches the flag can be enabled.

**Analysis:** record “not reproduced in tested staging configuration,” never delete the finding. Assess environments, timing, and risk if the flag changes; review code and test once an appropriate environment is available.

## 18. Practice Checklist

### Before Reproducing

- [ ] Recorded exact rule ID, expected CWE, file/line, commit, and scanning tool.
- [ ] Understood source, sink, sanitizer/permission checks, and branch conditions.
- [ ] Obtained authorized test permissions, target hosts, and approved time window.
- [ ] MRE uses synthetic data, least privilege, and no real tokens.
- [ ] Retained sufficient components to reflect root cause; did not strip auth, tenant, or framework interceptors.
- [ ] Defined **expected security behavior** before running.

### During Reproduction

- [ ] Included tests demonstrating buggy behavior and safe control tests.
- [ ] Distinguished demo tests intentionally passing on bugs from security regression tests.
- [ ] Included negative tests for prohibited behavior and positive tests for valid features.
- [ ] Recorded actual results, commands, environment, and scope limits.
- [ ] Did not treat isolated `401`/`403`/`500` codes as sufficient proof of bug mechanics.
- [ ] Stopped and documented reasons if preconditions failed or unintended side effects occurred.

### After Fixing

- [ ] Fixed exact root cause: parameterization, authorization, encoding, or other control.
- [ ] Re-ran regression tests on the new commit.
- [ ] Re-scanned SAST with matching scope/rules; checked errors and skipped files.
- [ ] If needed, verified on staging matching the exact artifact with valid test accounts.
- [ ] Recorded confirmed / false positive / inconclusive / not reproduced status and evidence.
- [ ] Excluded credentials, PII, sensitive payloads, and real data from issues/reports.
- [ ] Matched patch against the actual deployed application version.

### Key Takeaways

- **An MRE is a hypothesis-testing tool**, not a clone of the entire app. It must be small yet preserve bug-inducing conditions.
- **A demo test may PASS when proving code is vulnerable**; security regression tests must ONLY pass when prohibited behavior is blocked.
- **SQL injection** and **BOLA/IDOR** differ: parameterized queries do not automatically enforce object-level permissions.
- **Semgrep/CodeQL** give code evidence; if a rule misses a proven bug, inspect rules, source scope, and analysis capabilities.
- **ZAP/DAST** require a running environment, right permissions, and data; passive/anonymous results do not replace authenticated multi-user scenarios.
- **Non-reproducibility is not automatically a false positive**. Close findings only with evidence fitting the conclusion's scope.
- **Controlled testing** requires synthetic data, clear authorization, bounded duration, sanitized evidence, and post-test cleanup.

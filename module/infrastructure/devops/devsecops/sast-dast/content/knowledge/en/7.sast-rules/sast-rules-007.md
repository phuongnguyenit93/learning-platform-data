# Mapping Rules to CWE and Remediation Guidance

A SAST result might read "Potential SQL injection," "Unsafe HTML output," or "Missing authorization check." To read reports consistently across languages, tools, and projects, we need to **map findings to standardized weakness categories**. **CWE (Common Weakness Enumeration)** provides a catalog of software and hardware weakness types. In DevSecOps, attaching CWEs helps learners and reviewers understand *which mechanism caused the flaw*, select *which remediation applies*, and design *which regression tests are needed*.

Within the **SAST Rules** chapter of the **DEVSECOPS_SAST_DAST** module, this lesson guides you from rules to CWEs and from CWEs to actionable code fixes, using scenarios with Semgrep, CodeQL, and dynamic verification via OWASP ZAP where appropriate.

After this lesson, you will be able to:

- Explain the relationships among **SAST rule, finding, CWE, CVE, CVSS, and OWASP Top 10**.
- Select a sufficiently specific CWE from the failure mechanism rather than guessing from keywords or severity levels.
- Understand when one rule relates to multiple CWEs and when findings should be separated.
- Author CWE metadata for an illustrative Semgrep rule and inspect a finding's data path.
- Propose root-cause fixes for SQL injection, XSS, command injection, path traversal, SSRF, authorization flaws, exposed secrets, and other weakness classes.
- Verify false alerts, add regression tests, and integrate triage/remediation workflows into CI/CD.

## 1. What Is CWE and What Does It Not Tell You?

**CWE** is a structured catalog describing **weakness types**, for example:

- **CWE-89:** improper neutralization of special elements used in a SQL command, commonly leading to SQL injection.
- **CWE-79:** improper neutralization of input during web page generation, commonly leading to cross-site scripting (XSS).
- **CWE-78:** improper neutralization of special elements used in an OS command, commonly leading to OS command injection.
- **CWE-862:** missing authorization.
- **CWE-798:** use of hard-coded credentials.

CWE classifies **the flaw mechanism** rather than proving a specific system is exploitable.

### 1.1. Distinguishing Related Terms Around CWE

| Concept | Question Answered | Example or Meaning |
| --- | --- | --- |
| **SAST Rule** | What condition does the tool use to detect suspicious patterns/flows? | Rule detecting HTTP request strings entering `executeQuery` |
| **Finding / alert** | What did the rule report at a specific location or data path? | Alert at `OrderRepository.java`, line 37 |
| **CWE** | Which weakness class does it belong to? | CWE-89: SQL injection |
| **CVE** | What publicly disclosed, uniquely identified vulnerability exists in a specific product/version? | A `CVE-YYYY-NNNN` ID assigned to a concrete vulnerability |
| **CVSS** | What severity score and vector apply under the scoring criteria? | A vector/score for a vulnerability per the corresponding CVSS spec |
| **OWASP Top 10** | Which common web application risk category does it align with? | Injection or Broken Access Control category in a given Top 10 edition |
| **Remediation** | How must the design, code, or config be fixed? | Parameterized queries, server-side authorization checks, output encoding |

**CWE is not a severity score, CVE, or payload list.** Two findings tagged CWE-89 can have vastly different impacts depending on execution path, caller privileges, data sensitivity, and exploitability. A CWE ID also does not prove every matching alert is a true positive.

### 1.2. CWE Has a Hierarchical Structure

The CWE catalog includes broader parent entries and narrower child entries. One weakness may be a specialization of, or related to, others. For example:

- **CWE-20 – Improper Input Validation** describes input validation issues broadly.
- **CWE-89 – SQL Injection** describes the specific mechanism involving SQL command construction and execution.
- **CWE-22 – Path Traversal** describes paths accessing resources outside an intended directory boundary.
- **CWE-862 – Missing Authorization** describes omitting an authorization check on a protected operation.

When evidence points to SQL injection, **CWE-89** is far more helpful than tagging only **CWE-20**. "Improper input validation" is too broad and can invite wrong fixes, such as stripping a few characters from a SQL string instead of using parameterization.

**Principle:** choose the most specific CWE **genuinely supported by the evidence**. If you only know "there may be unvalidated data" without identifying a sink or mechanism, do not prematurely assign an overly narrow CWE.

## 2. From Rule to CWE: Mapping by Failure Mechanism

A SAST rule does not inherently "know" CWEs in the sense of verifying all context. Rule authors or tool vendors craft detection criteria and attach CWE metadata based on **the weakness class the rule targets**.

### 2.1. Six-Step Mapping Process

1. **Describe the risky behavior:** which call or data path is suspected? For example, HTTP query-string data reaching a SQL engine.
2. **Identify the trust boundary:** who controls the input, can the data alter syntax or operations, and what controls sit in between?
3. **Identify the sink and consequence:** SQL, shell, HTML, filesystem, outbound HTTP request, authorization decision, or sensitive logging?
4. **Pick a specific CWE:** base it on the underlying mechanism, not the rule name or severity. Cross-check the CWE entry's description, scope, examples, and relationships.
5. **Validate with positive/negative examples:** does the rule detect genuinely vulnerable code and avoid alerting on properly controlled code?
6. **Attach remediation and test criteria:** CWE metadata must lead to actionable fixes and verification criteria, not serve as a mere label.

```mermaid
flowchart TD
    A["Rule or finding"] --> B["Are input and source untrusted?"]
    B --> C["Which layers do data/conditions pass through?"]
    C --> D["Which sink or access control is affected?"]
    D --> E["Specific weakness mechanism"]
    E --> F["Select CWE and check code scope"]
    F --> G["Remediation guidance + regression test"]
    G --> H["Re-triage and verification scan/test"]
```

### 2.2. Can One Rule Map to Multiple CWEs?

Yes, provided it is interpreted properly:

- **One rule, one primary CWE:** typical when a rule targets a single mechanism, e.g., untrusted data concatenated into SQL → CWE-89.
- **One rule, several related CWEs:** rules aggregating multiple patterns or signaling issues classifiable at multiple levels; explain why each ID applies.
- **Multiple rules, same CWE:** different languages/frameworks often require separate rules to catch the same weakness.
- **One code snippet, multiple independent weaknesses:** e.g., unsafe SQL concatenation combined with missing owner-level authorization → may involve both **CWE-89 and CWE-862/CWE-639**, with distinct fixes.

Avoid stuffing many CWE IDs onto a finding "just to cover all bases." A long, unsubstantiated CWE list degrades report quality and leaves developers unsure what the core defect is.

### 2.3. Common Mapping Examples

| Observed Situation | CWE Typically Considered | Condition for Accurate Assignment |
| --- | --- | --- |
| HTTP input concatenated into SQL and executed | **CWE-89** | Data can influence SQL structure; not properly parameterized |
| Untrusted data inserted into HTML/DOM at dangerous sink | **CWE-79** | Rendering context lacks proper escaping/sanitization |
| User string affects shell command syntax | **CWE-78** | Shell command receives untrusted string with insufficient controls |
| User-controlled path escapes allowed directory | **CWE-22** | App allows file access outside intended directory |
| User dictates URL requested by server to sensitive resource | **CWE-918** | SSRF risk, considering network/destination policy and redirects |
| Sensitive endpoint lacks authorization check | **CWE-862** | Missing authorization enforcement at protected action |
| Authorization check exists with flawed condition | **CWE-863** | Authorization present yet inaccurate or insufficient |
| Changing object ID accesses another user's object | **CWE-639** | Authorization bypass via user-controlled key; check broader cause |
| Password/key hardcoded in source | **CWE-798** | Real authenticating credential is hardcoded |
| Token or sensitive data written to logs | **CWE-532** | Sensitive info actually enters accessible logs |
| Untrusted data deserialized via dangerous mechanism | **CWE-502** | Safety invariants are not upheld during deserialization |
| Uncontrolled redirect to user-supplied target | **CWE-601** | User controls redirect to untrusted destination |
| Broken/risky cryptographic algorithm used for protection | **CWE-327** | Algorithm usage genuinely introduces security risk |

**Classification note:** this table is a triage starting point, not an automatic assignment formula. For instance, **CWE-639** describes authorization bypass via a user-controlled key; **CWE-862** and **CWE-863** describe missing or incorrect authorization checks. Sometimes one code serves as primary and others as related, depending on evidence and taxonomy conventions.

## 3. Distinguishing Three Levels: Rule Match, Weakness, and Confirmed Vulnerability

Consider the expression:

```python
sql = "SELECT * FROM orders WHERE id = " + order_id
cursor.execute(sql)
```

A rule looking solely for string concatenation alerts immediately. Yet conclusions must separate three layers:

| Level | Interpretation | What Remains Missing |
| --- | --- | --- |
| **Pattern matched** | Tool sees SQL built via string concatenation | Uncertain whether `order_id` is user-controlled |
| **Weakness plausible** | Path from untrusted input to SQL structure lacks proper control | Uncertain whether code is reachable or practically impactful |
| **Confirmed vulnerability** | Feasible execution path with evidence of flaw preconditions and impact in evaluated scope | Assess priority, fix, and retest |

A rule can carry **CWE-89** metadata from its definition, while the finding still requires verification. **High severity in a rule does not turn a hypothesis into fact.**

### False Positives and False Negatives

- **False positive:** the rule reports a weakness class where the code truly lacks that weakness in verified context—for instance, concatenation uses only a selection from a trusted constant set with proof no arbitrary string can enter.
- **False negative:** a real vulnerability exists yet the rule stays silent—for instance, data travels through wrappers, callbacks, or framework glue the analyzer cannot trace.
- **Unchecked:** the scanner hits parse errors, missing modules, disabled rules, or excluded files. This is a **coverage gap**, not "no vulnerabilities."

Do not disable an entire rule upon seeing one false positive. Improve rule conditions, add rule tests, and use narrow, justified exclusions if genuinely necessary.

## 4. CWE-89 — SQL Injection: Fix at the Query Layer

### 4.1. Vulnerable Pattern

```python
# Intentionally unsafe example.
def find_order_bad(conn, order_id):
    query = "SELECT id, owner_id, total FROM orders WHERE id = " + order_id
    return conn.execute(query).fetchone()
```

If `order_id` comes from a URL/API and is handled as a user-controlled string, it can alter SQL structure. **CWE-89** accurately describes the flaw mechanism: untrusted data becomes part of the SQL command.

### 4.2. Remediation

Use **prepared statements / parameterized queries**; never manually escape quotes, strip special characters, or concatenate strings after superficial validation.

```python
# sqlite3 example using ? placeholders for values.
def find_order_safe(conn, order_id: int, current_user_id: int):
    return conn.execute(
        "SELECT id, owner_id, total "
        "FROM orders WHERE id = ? AND owner_id = ?",
        (order_id, current_user_id),
    ).fetchone()
```

Two **distinct** security controls appear together here:

1. Placeholder `?` separates data from SQL syntax → prevents SQL injection.
2. Condition `owner_id = ?` uses server-verified identity → enforces object-level access control when users may only view their own orders.

**Fixing injection alone does not fix BOLA/IDOR.** A parameterized query filtering only by `id = ?` still lets User A read User B's order unless authorization is enforced elsewhere.

For SQL parts that do not support value parameterization—such as column names in `ORDER BY`—use an **allowlist mapping user choices to system-defined constant column names**, never raw user strings.

### 4.3. Required Regression Tests

| Test | Expected |
| --- | --- |
| Valid ID owned by current user | Returns the matching order |
| Valid ID owned by another user | Does not return unauthorized data |
| Malformed ID | API returns input error per contract |
| String containing special characters | Does not alter SQL structure; no unexpected errors |
| SAST rescan on fixed revision | Concatenation path into SQL syntax is gone; triage any remaining alerts |
| Authorized staging DAST/API test | Query handling and access control behave properly |

## 5. CWE-79 — XSS: Fix at Render Site and by Context

### 5.1. Vulnerable Pattern

Suppose an API returns a seller-entered product name and the frontend inserts it into the DOM:

```javascript
// Dangerous if product.name is untrusted data.
nameNode.innerHTML = product.name;
```

Assigning untrusted data to `innerHTML` can cause the browser to parse unintended HTML, depending on content and context. A rule finding this DOM sink maps to **CWE-79**.

### 5.2. Remediation

If only plain text display is needed, use a DOM API that does not parse HTML:

```javascript
nameNode.textContent = product.name;
```

When user-supplied HTML is genuinely needed, apply **policy- and context-appropriate sanitization**, combined with exact output encoding. No single escape function is safe everywhere: HTML text, HTML attributes, URLs, and JavaScript blocks obey different rules.

When server-rendering templates, use the template engine's auto-escaping properly and audit bypasses like "safe/raw" helpers. **CSP (Content Security Policy)** can limit blast radius in some scenarios, but does not replace fixing unsafe sinks.

### 5.3. Verification Tests

- Data renders strictly as text, creating no unintended nodes or scripts.
- Check every rendering context receiving the same data: list views, detail pages, notifications, HTML emails.
- For multi-path apps, verify on staging using targeted DAST/DOM scenarios.
- Never "rule out CWE-79" just because one spot uses `textContent`; other sinks may remain.

## 6. CWE-78 — OS Command Injection: Never Concatenate Shell Commands

### 6.1. Vulnerable Pattern

```python
import subprocess

def count_files_bad(directory):
    command = "find " + directory + " -type f"
    return subprocess.run(command, shell=True, capture_output=True, text=True)
```

If `directory` is user-controlled, it can alter shell syntax. A rule maps to **CWE-78** when finding paths from input to OS commands.

### 6.2. Remediation

Prefer **library APIs** over invoking shells. If a subprocess is unavoidable, pass the executable and **separate argument list**, avoiding `shell=True` whenever possible, while enforcing privileges and path boundaries.

```python
from pathlib import Path

def list_files(root: Path):
    # Implemented via Python API without constructing a shell command.
    return [p for p in root.rglob("*") if p.is_file()]
```

Using `subprocess.run(["program", "arg1", user_value], shell=False)` prevents the shell from interpreting special characters, yet you **still** must prevent option injection (when a child binary treats arguments starting with `-` as flags) and restrict permitted executables/paths.

### 6.3. Verification Tests

Strings containing spaces, special characters, or leading `-` are processed as data or rejected per policy, never triggering extra shell execution. Enforce timeouts, process privileges, and permitted directories.

## 7. CWE-22 — Path Traversal: Protect Filesystem Boundaries

### 7.1. Vulnerable Pattern

```python
from pathlib import Path

ROOT = Path("/srv/app/uploads")

def read_upload_bad(filename):
    return (ROOT / filename).read_bytes()
```

If `filename` comes from a request, relative or absolute path syntax can escape the uploads directory. **CWE-22** describes failing to properly confine resource paths.

### 7.2. Remediation

- Best: **never let users pick real file paths**: use opaque IDs to look up metadata and map to server-managed filenames.
- If relative paths must be accepted, canonicalize and verify directory containment using platform-appropriate mechanisms.
- Restrict process filesystem permissions, handle symlinks, and account for concurrent modifications.
- Do not merely block `../`: encodings, OS-specific separators, symlinks, and absolute paths bypass naive substring checks.

Simple example for controlled environments (does not solve all race/symlink concerns):

```python
from pathlib import Path

ROOT = Path("/srv/app/uploads").resolve()

def path_under_root(relative_name: str) -> Path:
    candidate = (ROOT / relative_name).resolve()
    if not candidate.is_relative_to(ROOT):
        raise ValueError("Outside upload directory")
    return candidate
```

`Path.is_relative_to` requires Python 3.9+. **Check-then-open** can suffer from race conditions if symlinks swap between steps; high-assurance systems need OS-safe file opening primitives, least privilege, and directory ownership rules.

### 7.3. Verification Tests

Test in-bounds paths, escaping relative paths, absolute paths, alternate OS separators, symlinks, and nonexistent files—strictly inside an authorized test directory.

## 8. CWE-918 — SSRF: Controlling Server-Side Outbound Destinations

An API accepts a URL and the server fetches content via an HTTP client:

```python
# Risk illustration: target URL is chosen by the client.
def fetch_preview_bad(http_client, supplied_url):
    return http_client.get(supplied_url)
```

If the URL comes from a user, the server could reach internal endpoints or services unintended for callers. **CWE-918** covers server-side request forgery.

### Remediation

- Prefer **opaque IDs or predefined choices** over arbitrary URLs.
- Enforce allowlists of permitted hosts, schemes, ports, and services.
- Block internal ranges, loopback, link-local, and metadata endpoints via **network-layer egress controls** alongside destination policies.
- Account for DNS resolution and HTTP redirects: an initially allowed URL can redirect to a forbidden host, or DNS can change between check and connect.
- Set timeouts, response size caps, and never automatically attach server tokens/credentials to user-selected targets.

**No single URL regex eliminates SSRF.** Rules mapped to CWE-918 should inspect sources, HTTP client sinks, and genuinely effective destination/redirect/network controls.

## 9. CWE-862, CWE-863, and CWE-639 — Authorization Flaws

Three IDs commonly conflated in SAST triage:

| CWE | Focus | Illustrative Scenario |
| --- | --- | --- |
| **CWE-862 – Missing Authorization** | Required permission check is absent | API reads sensitive data while checking only authentication, not permission |
| **CWE-863 – Incorrect Authorization** | Check exists yet is applied wrongly | Wrong role condition or check enforced only on some branches |
| **CWE-639 – Authorization Bypass Through User-Controlled Key** | User alters key/ID to access another's resource | Changing `order_id` to view someone else's order (BOLA/IDOR) |

### 9.1. Example of Missing Authorization

```python
# Assumes API is authenticated, yet does not scope object ownership.
def get_order_bad(repository, order_id, current_user):
    return repository.find_by_id(order_id)
```

A SAST rule may flag an ID-based lookup lacking owner/tenant checks, yet **you must verify** whether authorization is enforced in middleware, repositories, policy services, or another layer. Seeing `find_by_id` alone does not confirm CWE-862.

### 9.2. Remediation

```python
def get_order_safe(repository, order_id, current_user):
    # current_user must come from server-side authentication.
    return repository.find_by_id_and_owner(
        order_id, current_user.id
    )
```

Enforce permissions by **object and action**, server-side, using verified identity. When sharing, admin roles, or multi-tenant policies apply, enforce explicit policies instead of assuming single-owner semantics.

### 9.3. How to Verify

Use test accounts A, B, and admin in an authorized environment:

| Scenario | Expected Outcome |
| --- | --- |
| A views A's order | Succeeds |
| A views B's order | Denied or not found per design |
| B views A's order | Denied or not found |
| A calls admin endpoint | Denied |
| Admin calls endpoint per policy | Behaves per policy |
| B alters ID/path/parameter | No bypass path exists |

Here, **DAST or multi-role API testing** strongly complements SAST: a 200/403 from a single account cannot prove all authorization relationships hold.

## 10. CWE-798 and CWE-532 — Credentials, Logs, and Incident Handling

### 10.1. Hardcoded Credentials

```python
# Do not use in production.
DB_PASSWORD = "example-fixed-password"
```

If this is a real credential used for authentication, it fits **CWE-798**. Distinguish documentation examples, dummy test strings, and live credentials. Secret scanners complement detection via patterns or authorized verification; SAST detects hardcoded credentials under specific rules.

**Remediation:**
1. Remove credentials from source and committed config files.
2. Supply via secret managers, workload identity, or appropriate CI secret stores.
3. **Revoke/rotate** old credentials if they ever entered repositories, history, or shared locations; deleting a line of code does not invalidate an exposed secret.
4. Scope permissions, TTLs, and monitor audit logs.

### 10.2. Sensitive Information in Logs

```python
# Unsafe example.
logger.info("Login token: %s", access_token)
```

**CWE-532** covers writing sensitive information to logs. Distinguish logging a non-sensitive event ID from writing tokens, session cookies, passwords, or excessive PII.

**Remediation:** avoid logging secrets at the source; middleware/collector redaction is only defense in depth. Restrict log viewers, retention, artifact downloads, and audit exposed logs. If real credentials leaked, treat as a secret exposure incident rather than merely deleting logs.

## 11. Other CWEs Commonly Seen in SAST

| CWE | Pattern to Watch | Meaningful Remediation |
| --- | --- | --- |
| **CWE-502 – Deserialization of Untrusted Data** | Untrusted data deserialized via mechanisms capable of arbitrary objects/side effects | Avoid deserializing arbitrary objects; use safe data formats/schemas and restrict allowed classes/types |
| **CWE-601 – Open Redirect** | URL parameter controls external redirect target | Use predefined targets or allowlists; do not trust arbitrary URLs |
| **CWE-327 – Use of a Broken or Risky Cryptographic Algorithm** | Cryptographic algorithm unsuitable for protection goal | Choose currently recommended primitives/modes; use maintained libraries and sound key management |
| **CWE-20 – Improper Input Validation** | Input accepted violating format/constraints per policy | Validate type, length, range, structure, and semantics server-side; prefer a more specific CWE once sink is known |
| **CWE-200 – Exposure of Sensitive Information to an Unauthorized Actor** | Sensitive data disclosed to unauthorized actors | Restrict response/log fields, enforce authorization, and identify the exact mechanism involved |

### 11.1. Example of Unsafe Deserialization

```python
import pickle

# Dangerous if raw_bytes comes from an untrusted party.
def load_untrusted_bad(raw_bytes):
    return pickle.loads(raw_bytes)
```

**Never** use `pickle.loads` on untrusted external data. To exchange ordinary data structures, use JSON with schema and field-type checks:

```python
import json

def load_profile_json(raw_text: str):
    obj = json.loads(raw_text)
    if not isinstance(obj, dict):
        raise ValueError("Expected JSON object")
    if not isinstance(obj.get("display_name"), str):
        raise ValueError("Invalid display_name")
    return {"display_name": obj["display_name"]}
```

This example only illustrates using a data parser and minimal schema validation; production apps also need size caps, nesting depth limits, string length bounds, and data policies. **Switching from pickle to JSON** eliminates pickle's arbitrary object instantiation, but does not automatically solve every input-handling flaw.

### 11.2. Why Is There No Universal "Sanitize Input" Fix?

For each CWE, the proper control sits at a **different boundary**:

- SQL injection → **parameterized queries**, allowlists for SQL identifiers.
- XSS → **context-appropriate encoding / safe DOM APIs**.
- Command injection → **avoid shell when unnecessary**, separate argument arrays, restrict operations.
- Path traversal → **directory confinement and safe file-opening primitives**, not just stripping `../`.
- SSRF → **destination and egress controls**, handling redirects and DNS.
- Authorization → **object- and action-level checks** anchored to server-verified identity.
- Hardcoded secrets → **externalize secrets and rotate/revoke**.
- Unsafe deserialization → **avoid dangerous deserializers**, permit only safe structures/types.

A field can pass type validation and still trigger a flaw if the sink is misused.

## 12. Writing CWE Metadata in an Illustrative Semgrep Rule

Suppose we want to detect **direct string concatenation right inside an `execute` call in Python**. This is a structural illustrative rule, not a complete detector for all SQL injection.

```yaml
rules:
  - id: training.python.sql-concat-at-execute
    languages:
      - python
    severity: WARNING
    message: >-
      SQL is concatenated at the execute call; check the data source
      and switch to a parameterized query if SQL structure is controlled.
    metadata:
      category: security
      cwe:
        - "CWE-89"
      remediation: >-
        Use parameterized queries; do not concatenate untrusted input into SQL.
    pattern: $DB.execute($LEFT + $RIGHT)
```

Code *likely matched*:

```python
# Illustrative rule matches concatenation directly at execute.
conn.execute("SELECT * FROM users WHERE name = '" + supplied_name + "'")
```

Example without direct concatenation at the sink:

```python
conn.execute(
    "SELECT * FROM users WHERE name = ?",
    (supplied_name,),
)
```

### 12.1. What Metadata Proves and Does Not Prove

- `id` is the rule identifier for managing and triaging findings; it does not have to match the CWE number.
- `metadata.cwe` records the intended weakness class; metadata does not confirm input is untrusted.
- `severity: WARNING` is the rule's signal priority, **not CVSS**, and does not prove exploitability.
- `pattern` matches only concatenation inside `execute`'s argument. If code concatenates SQL in another variable or function, this rule may **miss it**.
- If both operands are system-defined constant strings, the rule still alerts → triage and refine the rule.
- The name `execute` appears in many non-SQL APIs; a local rule does not fully resolve `$DB`'s type.
- String/list metadata formats and non-standard fields (like `remediation`) must be verified compatible with your scanner version and organizational report aggregators.

**Do not copy this training rule directly as a default security gate.** Effective CWE-89 detection requires rules tested against project languages/frameworks, source/sink models, dataflow, and real parameterization patterns.

### 12.2. Running in a Test Project

Assuming the rule is saved in `security/sql-rule.yml` in an authorized test repository:

```bash
semgrep scan --config security/sql-rule.yml --json \
  --output semgrep-sql-findings.json .
```

Afterward, verify:
1. Did the scanner load the rule and support its syntax?
2. How many Python files were actually scanned and how many were skipped?
3. Do findings align with the intended code positions/shapes?
4. Do parameterized query examples falsely trigger?
5. Are queries concatenated in earlier variables or helper functions missed?

Never use "0 findings" as proof of safe code if rules failed to load, parsers errored, or target files were excluded from scope.

## 13. CodeQL and Reading CWEs in Reports

**CodeQL** builds a code database and executes queries. A security query or query pack can produce findings tagged with CWE weakness types, security categories, and dataflow details, depending on the query and version.

**Reference** CLI example on a Python project with CodeQL CLI and an appropriate query pack installed:

```bash
codeql database create ./codeql-db --language=python --source-root=.
codeql database analyze ./codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql-findings.sarif
```

SARIF output typically contains:
- **Rule/query ID:** which check emitted the finding.
- **Message:** problem description and recommendation.
- **Location:** file path and source coordinates.
- **Severity/level and metadata:** rule-set rating; may include CWE tags/taxonomies as exported by the tool.
- **Code flow (if provided by query):** path from data source to sink across variable steps.
- **Tool/analysis metadata:** identifies which scan run produced the results.

Do not guess CWEs solely from a report filename or a "high" label. If a query lacks reliable CWE mapping, compare its detection criteria against CWE definitions before tagging manually. Tag structures and CWE representation in SARIF vary by tool/version; report ingestion pipelines should normalize carefully without losing mapping provenance.

### 13.1. Reading a Finding with a Data Path

Illustrative interpretation:

```text
Rule ID: training/sql-injection
Expected CWE: CWE-89
Source: HTTP query parameter "name"
Step 1: controller.search(name)
Step 2: repository.make_query(name)
Sink: sql_client.execute(query)
Location: repository.py, query construction line
```

Evidence to check:

1. Does `name` genuinely originate from the request and remain controllable by callers?
2. Do intermediate functions replace the value with constants or allowlist lookups?
3. Is `query` at the sink structurally influenced by the input?
4. Is `execute` truly a SQL execution API lacking parameterization?
5. Is the code path reachable in the application build under evaluation?
6. After fixing, if the rule still fires, is it due to old code, missing rule context, or a remaining risky flow?

When real impact verification is needed, use unit/integration tests and DAST/API tests on an **authorized environment**; never fire payloads at out-of-scope systems.

## 14. Building Actionable Remediation Guidance

A finding saying only "Fix CWE-89" is hard to act on. Good remediation guidance answers:

1. **Root cause:** which data or condition crosses a trust boundary?
2. **Where to fix:** frontend, controller, service, repository, proxy config, or pipeline?
3. **Expected change:** safe API, authorization policy, destination limits, avoiding command execution, rotation, etc.
4. **What NOT to do:** common flawed "fixes" like manual SQL escaping, frontend-only validation, or a single regex on URLs.
5. **Proof of fix:** appropriate unit/integration/DAST tests, plus SAST rescan on the new revision.
6. **Residual risk:** alternate code paths, other environments, previously exposed secrets, DB account privileges, or independent business-logic issues.

### 14.1. Sample Finding/Triage Record

```yaml
# Example triage record, not a mandatory Semgrep/CodeQL schema.
finding:
  rule_id: training.python.sql-concat-at-execute
  primary_cwe: CWE-89
  source: http_query_parameter
  sink: database_execute
  location: src/repository.py
  status: confirmed
  evidence: >
    Value received from request participates in SQL syntax via string concatenation.
  impact_context: >
    Endpoint is callable by authenticated users in staging tests.
  remediation: >
    Switch to parameterized queries and enforce object-level authorization separately.
  verification:
    - unit_test_special_characters
    - integration_test_query_parameterization
    - sast_rescan_on_fix_commit
    - authorized_staging_api_regression
  owner: backend_team
```

In real reports, store exact **commit, scanner/rule version, verifier, reproducible evidence, and resolution date**, while keeping tokens/PII out of findings. `status: confirmed` in the example is an assumption of the training scenario, not a conclusion about a live system.

### 14.2. Separating "Code Edited" from "Verified"

For SQL injection:
- **Code fix:** replace concatenated string with parameterized query.
- **Rescan:** SAST no longer shows the concatenation path there, or remaining results are explained.
- **Regression tests:** valid inputs and special-character inputs both behave properly.
- **Authorization check:** test with two accounts to verify another user's objects are never returned.
- **Deployment check:** confirm staging/release runs the artifact containing the patch.

Seeing an alert disappear is not enough: rules could be disabled, files excluded, scanners broken, or scan scope altered.

## 15. Assessing Severity and Remediation Priority After CWE Mapping

CWE mapping aids classification, whereas **prioritization** demands context. Within the same CWE-89:

- An internet-facing endpoint with broad DB permissions and sensitive data may require urgent remediation.
- A branch running only inside an internal tool on dummy data with compensating controls may hold a different priority once verified.
- A rule firing falsely on constant-only code calls for rule/mapping fixes or triage, not an emergency incident.

A useful evaluation framework:

| Factor | Question |
| --- | --- |
| **Detection confidence** | Does the rule trace full dataflow or only match syntax? Verified via code/tests? |
| **Reachability** | Is the path open to unauthenticated users, normal users, or admins only? |
| **Preconditions** | Are special privileges, data states, victim interaction, or specific features needed? |
| **Impact** | Is there risk of data leakage, data tampering, code execution, or service disruption? |
| **Mitigations** | Are parameterization, authorization, network controls, CSP, or sandboxing genuinely effective? |
| **Current exposure** | Is it in the shipped artifact and production environment? |
| **Fixability** | Is there a clear patch, regression test, and responsible owner? |

**CWE is a flaw-type label, not a fixed priority ranking.** Do not rank every CWE-79 finding above every CWE-862 finding or vice versa without assessing attack surface and impact. CVSS scores, if applied, must match the exact vulnerability and scoring spec version rather than being guessed from a CWE ID.

## 16. Integrating CWE Mapping and Remediation into CI/CD

Typical workflow:

```mermaid
flowchart LR
    A["Developer / PR"] --> B["SAST: Semgrep, CodeQL"]
    B --> C["Finding + rule + CWE metadata"]
    C --> D["Triage: verify flaw path and context"]
    D --> E["Root-cause fix + regression test"]
    E --> F["SAST rescan on exact commit"]
    F --> G["DAST/API test on staging if appropriate"]
    G --> H["Block/approve release per policy"]
```

### 16.1. Layers of Result Management

- **At the rule:** declare goal, languages, detection condition, intended CWE, remediation guidance, and test examples.
- **At the scanner run:** record revision, rule version, scanned files, parse/extraction errors, and report. Never ignore scanner failures.
- **At the finding:** record location, source/sink, evidence, CWE, triage status, owner, and fix commit link.
- **At the gate:** enforce policy based on **verified new findings or clearly defined risk criteria**, not solely on CWE counts.
- **At release:** verify open backlog, time-bound exceptions, and proof that patches landed in the actual runnable artifact.

A SAST tool may scan the entire codebase yet **display only new findings** compared to a baseline. Distinguish filtering report output from scanning only modified files; diff-only scanning can miss sinks in unchanged files.

### 16.2. Conceptual Policy Example

```yaml
# Pseudocode for policy design, not runnable configuration.
security_gate:
  pull_request:
    require_scanner_success: true
    require_valid_scope: true
    review_new_findings: true
    block:
      - confirmed_high_risk_new_issues
    allow_exception_only_with:
      - owner
      - evidence
      - reason
      - expiry_date

  release:
    require_full_scope_review: true
    require_regression_tests_for_fixed_findings: true
    review_open_high_risk_findings: true

  reporting:
    keep:
      - rule_id_and_version
      - primary_cwe
      - source_and_sink_evidence
      - scanner_and_commit
      - triage_status
      - remediation_and_verification
```

Do not paste this pseudocode verbatim into GitHub Actions or other CI tools. Translate it into your platform's syntax and verify how tools actually export CWE/metadata fields.

### 16.3. When Does DAST Add Value?

| SAST Result | Where Dynamic Verification Helps | Limitation |
| --- | --- | --- |
| CWE-89, request flow to SQL | Exercise API on staging, check responses and special-character regressions | Endpoint must be reachable with test data |
| CWE-79, data reaching DOM sink | Check render/DOM with authorized test inputs | Must follow exact workflow and browser context |
| CWE-862/CWE-639, suspected missing authz | Test A/B/admin across distinct objects | Automated single-account scanners often miss these |
| CWE-918, server fetches URL from request | Verify allowlist/network controls in isolated test environment | Never probe out-of-scope targets |
| CWE-798, hardcoded credential | Prioritize code verification and secret rotation | DAST does not replace secret lifecycle handling |
| CWE-532, token in logs | Inspect logging/redaction pipeline and log access permissions | Avoid generating extra copies of live tokens |

**Never assume DAST can verify every SAST finding.** Some code paths execute only in workers, background jobs, or internal tools; test those via appropriate interfaces or manual review.

## 17. Testing the Rules Themselves and CWE Mapping Accuracy

A good rule needs corresponding **positive tests** and **negative tests**.

### 17.1. Sample Test Dataset for a Simple SQL Rule

| Case | Code / Behavior | Expectation for CWE-89 Detection Rule |
| --- | --- | --- |
| P1 | `conn.execute("SELECT ..." + user_input)` | Direct pattern rule can alert |
| P2 | `query = "SELECT ..." + user_input; conn.execute(query)` | Direct pattern rule may miss; requires dataflow rule |
| N1 | `conn.execute("SELECT ... WHERE id = ?", (id,))` | Should not report SQL injection since query structure is parameterized |
| N2 | Column name picked from constant allowlist then concatenated into `ORDER BY` | Should not treat as injection if closed allowlist and no alternate assignment are proven |
| N3 | SQL strings inside comments/docs only | Should not emit runtime flaw alerts |
| P3 | Request string passes through two functions before query | Appropriate interprocedural rule should detect when dataflow supports it |

If a local rule catches P1 yet misses P2/P3, do not call it a complete SQL injection detector. Report it accurately as a **limited-coverage rule** that can be supplemented by taint analysis or full queries.

### 17.2. Metadata Quality Also Needs Testing

Alongside scan output tests, verify:
- Rule ID is unique, stable, and clearly describes detection criteria.
- CWE fits the exact flaw class identified by the rule; no unfounded generic tags.
- Guidance recommends remediation matching the CWE, not just "validate input."
- Reference links point to credible, maintained sources.
- Rule/query version updates do not abruptly wipe dashboard finding history without traceability.
- CWE reporting across JSON/SARIF/CI preserves metadata without intermediate systems dropping it.
- When changing CWE mappings, document the rationale and review reclassifying open findings.

## 18. Self-Practice Scenarios

### Scenario A — Parameterized Query Lacking Authorization

```python
def get_order(conn, order_id):
    return conn.execute(
        "SELECT id, owner_id FROM orders WHERE id = ?",
        (order_id,),
    ).fetchone()
```

**Question:** should CWE-89 be attached? If User A can read User B's order, which IDs fit better?

**Analysis:** the query uses parameterization, so SQL injection cannot be concluded from the ID input here. If no authorization check exists elsewhere and A accesses B's order by altering the ID, consider **CWE-639** and missing/incorrect authorization **CWE-862/CWE-863**. Fix at server-side authorization policies and test across multiple accounts.

### Scenario B — Nicely Named Sanitizer for the Wrong Sink

```python
def clean(value):
    return value.replace("'", "")

def search(conn, raw):
    sql = "SELECT id FROM users WHERE email = '" + clean(raw) + "'"
    return conn.execute(sql).fetchall()
```

**Question:** can the CWE-89 alert be dismissed?

**Analysis:** do not conclude safety merely because a function strips one character, especially given differences in SQL dialects, encodings, contexts, and syntax forms. Fix with parameterization, then test valid/special-character inputs and rescan.

### Scenario C — Upload Directory Script

A backend takes `filename` from requests and joins it with `uploads`. The scanner flags CWE-22; the developer says `../` was blocked.

**Analysis:** inspect canonicalization, absolute paths, separators, and symlinks; recommend mapping opaque IDs to server-managed filenames or enforcing safe path containment. Blocking `../` alone is rarely enough.

### Scenario D — Scanner Tags CWE-79 on Text-Only Output

A rule alerts because API data enters the DOM, yet code uses `textContent`.

**Analysis:** verify the sink: `textContent` renders text without parsing strings as HTML. If no other risky rendering path exists, this is likely a false positive or overly broad rule. Refine the rule or add a narrow evidenced exclusion—never disable all CWE-79 checks.

### Scenario E — Proxy API Fetching External URLs

A service accepts `url` from clients and fetches it with an HTTP client. SAST tags CWE-918. The developer adds `url.startsWith("https://")`.

**Analysis:** checking the HTTPS scheme is insufficient: the destination could be an internal host or redirect to a disallowed resource. Enforce destination allowlists, DNS/redirect handling, and egress policies; test only inside an authorized isolated environment.

### Scenario F — Test Token in Repository

A secret scanner flags an API-key-like string; the developer says "it's just for testing."

**Analysis:** verify token type and context **without reposting the secret value**. If a real token was ever active, revoke/rotate it and audit access. CWE-798 applies to active hardcoded credentials; dummy sample data is not a vulnerability on its own. Secret scanning and triage complement SAST rules.

### Scenario G — New Finding After Rule Update

Code did not change, yet an updated ruleset reports new CWE-89 findings in legacy code.

**Analysis:** "newly detected finding" does not mean "vulnerability introduced by this PR." Record rule version, baseline, and commit. Triage real flaws while separating pre-existing security debt from new regressions.

### Scenario H — One Endpoint with Both SQL Injection and BOLA

```python
def get_order(conn, order_id, current_user):
    return conn.execute(
        "SELECT * FROM orders WHERE id = " + order_id
    ).fetchone()
```

**Analysis:** if `order_id` is untrusted input, evaluate CWE-89. If the endpoint lets User A read User B's order because authorization is absent elsewhere, an authorization weakness also exists. Fix **both** the SQL query and the access policy; each issue requires separate verification.

## 19. Checklist for CWE Mapping and Finding Remediation

### When Choosing a CWE

- [ ] Know exactly **which code structure or data flow** the rule matches.
- [ ] Identified the matching source, sink, or missing authorization control.
- [ ] Chosen CWE is specific and evidence-backed, not guessed from keywords.
- [ ] Distinguished CWE from CVE, CVSS, internal severity, and OWASP Top 10.
- [ ] If multiple CWEs apply, each is justified; primary CWE is designated if required by workflow.
- [ ] Aware of rule limitations and likely false-positive/false-negative cases.

### When Triaging a Finding

- [ ] Recorded commit, file/line, rule ID/version, scanner, and scan scope.
- [ ] Checked dataflow, branch conditions, sanitizers, and real sink.
- [ ] Verified permissions, roles, tenants, data sensitivity, and deployment environment.
- [ ] Did not mistake failed/incomplete scans for 0 findings.
- [ ] Did not print or copy tokens, cookies, or PII into reports.
- [ ] Recorded triage status, responsible owner, and decision evidence.

### When Remediating

- [ ] Fixed using the right mechanism: parameterization, output encoding, authorization, allowlists, or secret management.
- [ ] Avoided using one generic "sanitize" function across all sink classes.
- [ ] Added unit/integration/regression tests for both vulnerable paths and valid cases.
- [ ] Rescanned the exact commit and verified the rule remained active and files remained in scope.
- [ ] If using DAST, tested strictly against authorized hosts, roles, and dummy data.
- [ ] Verified the deployed artifact contains the patch; checked similar code paths.
- [ ] Updated guidelines/rules when recurring patterns or mis-mappings appear.

### Key Takeaways

- A **SAST rule** defines detection conditions; a **finding** is a result in specific code; a **CWE** describes a weakness class. None of the three alone equals a confirmed vulnerability.
- CWE mapping must rest on **flaw mechanisms and evidence**, preferring accurate specific entries over overly broad labels.
- **CWE is neither a severity rating nor a CVE.** Remediation priority also depends on reachability, impact, data sensitivity, and real controls.
- Remediation must match **the right boundary**: SQL injection uses parameterized queries; XSS uses context-appropriate safe output; authorization runs server-side; exposed secrets are revoked/rotated.
- **Semgrep and CodeQL** detect issues and attach security metadata; reviewers must still verify, fix, add regression tests, and pair with DAST when runtime evidence is needed.
- DevSecOps reporting quality combines **accurate CWE mapping, evidence-backed triage, concrete remediation, and transparent coverage**.

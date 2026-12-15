# Pre-commit review: checking injection risks before creating a commit

## 1. What is pre-commit review?

**Pre-commit review** is the process of inspecting the set of changes a developer is about to record into a Git commit, catching quality and security bugs early before they enter repository history or pull requests. In DevSecOps, it acts as a *shift-left* layer: bringing fast, consistent, reproducible checks close to the moment code is written.

This lesson belongs to the **DevSecOps** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module scope covers preventing injection when untrusted data is interpreted as **commands, queries, or executable syntax**: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; techniques include parameterization, output encoding, testing, and context-specific defenses.

At pre-commit time, reviewers and tools can focus on **just-modified lines, functions, APIs, or dependencies** to trace paths from untrusted data to sinks capable of interpreting it. Checks such as whitespace/lint, secret detection, Semgrep/SAST, unit security tests, and dependency manifest checks can run automatically, yet **never replace** semantic review, integration security tests, and CI controls.

### Three outcomes to distinguish

- **Technical PASS:** configured checks ran and found no issues within the inspected scope.
- **REVIEW REQUIRED:** a finding requires a human to verify data provenance, sink, or policy.
- **BLOCK:** a check detected a broken invariant, such as a SQL value concatenated directly into a query string or a confirmed secret staged.

**"Pre-commit PASS" does not equate to "the commit has no injection".** Tools only observe part of the code and active policies.

### Learning Objectives

1. Understand staged changes, index, working tree, and the impact of partial staging.
2. Build a practical pre-commit anti-injection code review checklist.
3. Classify sources, propagation, sinks, and sanitizers in their exact context.
4. Choose checks suited to local hook latency budgets.
5. Organize hooks, pre-commit frameworks, and CI into one unified pipeline.
6. Handle false positives, findings, suppressions, and controlled exceptions.
7. Inspect SQL/NoSQL, command, LDAP/XPath, template, DOM/XSS, and AI tool boundaries.
8. Design regression tests with oracles verifying **data/code separation** and side effects.
9. Avoid leaking secrets when running scanners, logs, or debug output.
10. Define completion criteria for reviews without relying on a rubber-stamp checkbox.

## 2. Threat model: what can slip into a commit?

A small change can place untrusted data into an interpreter:

```mermaid
flowchart TD
  A["HTTP, queue, DB, file, tool output"] --> B["Input processing"]
  B --> C["Modified code path"]
  C --> D{"Final sink?"}
  D -->|"SQL/NoSQL"| E["Query grammar"]
  D -->|"Shell/argv"| F["Command + option grammar"]
  D -->|"HTML/JS/CSS/URL"| G["Browser parsers"]
  D -->|"LDAP/XPath/template"| H["Expression/compile grammar"]
  D -->|"LLM/tool"| I["Instruction + action authority"]
  E --> J["Parameterized/typed APIs"]
  F --> J
  G --> J
  H --> J
  I --> J
  J --> K["Pre-commit checks + PR review + CI"]
```

Examples of changes to watch:

- An endpoint adds a filter and concatenates `req.query.sort` into `ORDER BY`.
- A wrapper drops bind parameters and uses string interpolation.
- A job worker switches from `execFile` to `exec`.
- A component switches `textContent` to `innerHTML` to support formatting.
- A template renderer adds a `safe` or `raw` filter.
- An XML/LDAP/XPath integration concatenates expressions from client input.
- An AI workflow begins invoking tools directly from model-generated JSON.
- A test or config accidentally contains an API key/private credential.
- A dependency update changes default sanitizer/parser behavior.

### Do not just look for "payloads"

Code review relies on **data paths and sink semantics**. Seeing `'`, `;`, or `<` does not always mean injection; conversely, a data source completely devoid of those characters can still control an identifier, operator, URL, tool, or file path.

## 3. The staged diff is the real object of a commit

Git distinguishes:

| Component | Meaning |
| --- | --- |
| **Working tree** | Contents currently edited in the working directory |
| **Index / staging area** | Snapshot selected to form the next commit |
| **HEAD** | Current commit serving as comparison baseline |
| **Untracked file** | File not yet added to the index; excluded from commit by default |
| **Partial staging** | Only some hunks of a file are staged |
| **Commit tree** | Contents actually recorded into Git history |

Examples:

```sh
# View only what is staged.
git diff --cached --stat
git diff --cached --name-status
git diff --cached --check
git diff --cached --unified=5

# Compare unstaged changes, which may differ from what is about to be committed.
git diff --unified=5

# Inspect files untracked by Git.
git status --short
```

`--cached` means **comparing the index against HEAD**, not all edits in the working tree.

### Why is partial staging a trap?

A developer may have fixed SQL injection in the working tree yet staged only the old line or half of the fix. An IDE/linter running against the working tree may PASS while the commit snapshot contains the flawed code. Conversely, the working tree may hold half-finished edits while the index contains only valid code.

**For mandatory commit checks, conclusions must reflect exact staged contents.** Tools reading the working tree may need mechanisms to stash unstaged hunks temporarily, read the Git index, or run on a separate snapshot; the pre-commit framework has version-specific behavior in how it handles staged files. Never assume every hook reads the Git commit tree by default.

## 4. Five-step pre-commit workflow

1. **Inspect scope:** file paths, additions/deletions, dependency/config/test changes.
2. **Manual review:** trace source → transforms → sinks across modified lines and related functions.
3. **Run fast checks:** formatting, secret scanning, lint, targeted SAST, and targeted tests.
4. **Resolve findings:** fix root causes, add regressions, verify false positives, and review exceptions.
5. **Reconcile snapshot:** re-check the staged diff, rerun local checks, and let CI verify the commit on push/PR.

```mermaid
flowchart TD
  A["Stage selected changes"] --> B["Inspect staged diff + dependency effects"]
  B --> C["Security-focused review of touched paths"]
  C --> D["Local hooks: fast deterministic checks"]
  D --> E{"Pass?"}
  E -->|"No"| F["Fix/re-stage + tests"]
  F --> B
  E -->|"Yes"| G["Commit"]
  G --> H["Protected CI / PR review"]
  H --> I{"Policy checks pass?"}
  I -->|"No"| F
  I -->|"Yes"| J["Merge according to approvals"]
```

### Practical rules

- Review **API contract changes** as well as implementations; a flaw can sit in an old caller when a change feeds new input into an old sink.
- Do not treat comments/strings containing injection examples as vulnerabilities if they are never executed.
- Do not dismiss a finding solely because "existing unit tests pass"; tests may lack negative cases.
- After applying a security fix, **re-stage the exact files/hunks** and rerun checks.
- Never report "all files clean" if the scanner ran only on changed files.

## 5. Pre-commit hooks are not a trusted security boundary

Local Git hooks are **developer productivity aids**, not final defensive controls:

- Individual developers may not have hooks installed or may run outdated versions.
- `git -c core.hooksPath=...` and repository configuration can alter which hooks run.
- `git commit --no-verify` bypasses `pre-commit`/`commit-msg` hooks.
- Some Git clients/CI paths create commits differently.
- Local files/dependencies can be modified; there is no guarantee a self-reported PASS is trustworthy.
- Scans may execute against the working tree instead of the staged index.
- Commits may originate from APIs/bots/other branches.
- Bugs without detectors/taint models can still slip through.

### Mandatory boundaries live server-side

Use **protected branches, required CI checks, review approvals, and policies enforced by the repository platform**. CI must scan the **actual revision/merge candidate**, not an outdated one; organizations must configure stale approvals, force-push, branch rules, merge queues, and bypass roles per platform.

**Even CI does not prove code has zero injection.** It is an enforceable checkpoint recording evidence; security design/code review remains necessary.

## 6. Dividing work across local hooks, PRs, and CI

| Layer | Best suited for | Why |
| --- | --- | --- |
| Local pre-commit | Whitespace, syntax, fast lint, secret patterns, targeted SAST | Rapid feedback |
| Local pre-push | Larger tests, project-wide compile/typecheck | Less slowdown per commit |
| PR review | Threat model, authorization, source-to-sink reasoning, business flows | Needs context |
| Mandatory CI | Rerun scanners/tests on canonical revision, build, lockfile/dependency checks | Enforces, stores evidence |
| Scheduled security | Full repository scans, deep SAST, fuzzing, dependency monitoring | Higher resource cost |
| Staging/runtime | Dynamic integration, egress/file audits, browser behavior | Verifies real behavior |
| Production | Telemetry, policy drift, anomaly triage, incident handling | Monitors residual risk |

**Choose scope by latency budget and risk.** A pre-commit hook pulling gigabytes of dependencies or fuzzing for hours will be bypassed and prove unstable. Instead of cramming everything into hooks, layer checks and keep CI as the authoritative enforcement source.

## 7. Reviewer source → propagation → sink checklist

For any injection-relevant change, record:

1. **Source:** HTTP path/query/body/header/cookie, queue, DB stored text, file, third-party response, retrieved document, or tool output?
2. **Trust level:** which caller can alter the value? Are there multi-tenant or distinct permission scopes?
3. **Transformations:** decode, normalize, parse, map, join, interpolate, escape, sanitize?
4. **Sink:** database driver, shell, OS argument parser, LDAP/XPath, template compiler, DOM/HTML/URL, CSV, LLM tool broker?
5. **Interpreter:** which structure will the parser treat as **source/syntax** instead of **value**?
6. **Control:** parameter binding, enum/allowlist, typed builder, or safe API?
7. **Authorization:** does the principal hold rights to the resource/capability at the sink?
8. **Resource budgets:** timeouts, input/output limits, and query/process quotas?
9. **Regression:** which test proves syntax/authority does not change when input changes?
10. **Downstream:** will output be logged/exported/rendered by another parser?

### An evidence-based review finding

```text
Location: api/orders.ts, listOrders()
Source: req.query.sort
Transform: concatenated into ORDER BY
Sink: db.query(sql)
Risk: user controls SQL structural fragment
Fix: allowlist sort field/direction; bind other values
Test: invalid types and unknown sort keys cannot change SQL structure
```

If the data path to the sink is not yet verified, record **"needs further tracing"** rather than claiming an exploit.

## 8. SQL injection: detection goes beyond `+` concatenation

### Anti-pattern

```js
async function findAccount(db, rawEmail) {
  const sql = "SELECT id FROM accounts WHERE email = '" +
    rawEmail + "'";
  return db.query(sql);
}
```

### Countermeasure

```js
export async function findAccount(db, tenantId, email) {
  return db.query(
    "SELECT id FROM accounts WHERE tenant_id = $1 AND email = $2",
    [tenantId, email],
  );
}
```

`$1`/`$2` placeholders here follow common PostgreSQL driver conventions such as `pg`. Never manually wrap quotes around placeholders. `tenantId` must come from authenticated context, never from caller self-assertion.

### Places to inspect

- SQL template literals/interpolated strings and `StringBuilder`/`format`.
- `db.query`/`execute`/`raw`/`literal`/`unsafe` APIs.
- Dynamic SQL in stored procedures.
- ORM query builders accepting raw fragments.
- Client-chosen `ORDER BY`/`GROUP BY`/table names or operators.
- Filter/pagination code vulnerable even when values are properly bound.

### Technique for SQL structural elements

Most drivers cannot bind column names into value placeholders. Map user keys through a code-managed **constant allowlist**:

```js
const SORT_KEYS = Object.freeze({
  newest: "created_at",
  name: "display_name",
});
const DIRECTION_KEYS = Object.freeze({
  asc: "ASC",
  desc: "DESC",
});

export function sortFragment(rawKey, rawDirection) {
  if (typeof rawKey !== "string" ||
      !Object.hasOwn(SORT_KEYS, rawKey) ||
      typeof rawDirection !== "string" ||
      !Object.hasOwn(DIRECTION_KEYS, rawDirection)) {
    throw new Error("INVALID_SORT");
  }
  return SORT_KEYS[rawKey] + " " +
    DIRECTION_KEYS[rawDirection];
}
```

Concatenation happens at the end, yet both pieces come from a **trusted constant registry**. This is why SAST flagging every `"+"` in SQL creates false positives.

## 9. NoSQL injection: objects can be dangerous without string concatenation

A change that should usually block:

```js
// DO NOT: let the client choose query operators/fields.
const filter = req.body.filter;
const records = await collection.find(filter).toArray();
```

### Typed predicate

```js
function validCustomerId(value) {
  if (typeof value !== "string") return false;
  const match = /^cus_[A-Za-z0-9_-]{1,48}$/.exec(value);
  return match !== null && match[0] === value;
}

export async function findCustomer(
  collection, trustedTenantId, rawCustomerId
) {
  if (!validCustomerId(rawCustomerId)) {
    throw new Error("INVALID_CUSTOMER_ID");
  }
  return collection.findOne({
    tenantId: trustedTenantId,
    customerId: rawCustomerId,
  });
}
```

Principle: **field names and operators are decided by code**, while untrusted data enters only validated values. `validCustomerId` matching shape does not prove the customer belongs to the tenant; filtering/authorization must still enforce it.

### Useful scan patterns

- `collection.find(req.body)`, `findOne(rawFilter)`, `aggregate(rawPipeline)`.
- `$where` or server-side JavaScript.
- User-controlled keys with `$` operators.
- JSON/object merging via `...req.body.filter`.
- Custom mappings using string paths like `"user." + req.query.field`.

**Never state "no SQL strings = no injection".** NoSQL grammar can be expressed via objects.

## 10. OS command and argument injection

### Anti-pattern: user-controlled shell source

```js
import { exec } from "node:child_process";

function inspectFile(rawName) {
  exec("file " + rawName); // DO NOT.
}
```

### Better: fixed executable and argv

```js
import { execFile } from "node:child_process";

export function inspectApprovedFile(approvedPath, callback) {
  execFile(
    "/usr/bin/file",
    ["--", approvedPath],
    {
      shell: false,
      cwd: "/srv/app",
      env: { LANG: "C", PATH: "/usr/bin:/bin" },
      timeout: 1500,
      maxBuffer: 8192,
    },
    callback
  );
}
```

`approvedPath` must be resolved server-side from an **authorized file ID**. `--` is used only when the target executable supports option termination. `execFile` separates argv yet **does not create a sandbox**, does not stop path traversal, and does not guarantee cleaning up the full child process tree across all OSes.

### APIs to inspect

| Stack | Candidate sink |
| --- | --- |
| Node.js | `exec`, `execSync`, `spawn` with `shell: true` |
| Python | `os.system`, `subprocess` with `shell=True` |
| Java | `Runtime.exec`, `ProcessBuilder` calling `sh -c` |
| Go | `exec.Command("sh", "-c", ...)` |
| PHP | `shell_exec`, `system`, backtick execution |
| C# | `ProcessStartInfo`, `Arguments`/shell behavior |
| Shell script | `eval`, unquoted expansions, dynamic interpreter |

**Argument injection** can still exist with separated argv if filenames start with `-` and the tool treats them as options. Review option grammar, terminator support, absolute executable paths, and input file policies.

## 11. LDAP, XPath, and XML parsers: only the right grammar is safe

### LDAP filter injection

```java
// DO NOT:
String filter = "(uid=" + userName + ")";
directory.search(baseDn, filter, controls);
```

When supported by the implementation, use **filter argument binding**:

```java
String filterExpression =
    "(&(objectClass=person)(uid={0}))";
Object[] filterArguments = { userName };

NamingEnumeration<SearchResult> results =
    directory.search(
        trustedBaseDn,
        filterExpression,
        filterArguments,
        controls
    );
```

`trustedBaseDn` and scope must follow policy. LDAP filter-value escaping differs from LDAP distinguished-name escaping; HTML/URL encoding does not substitute.

### XPath injection

```python
# DO NOT:
expr = "//user[name='" + user_name + "']"
matches = tree.xpath(expr)

# When using lxml XPath variables:
matches = tree.xpath(
    "//user[name=$wanted]",
    wanted=user_name,
)
```

### XML parser hardening

Even with bound XPath variables, an XML parser can suffer **XXE** if DTD/entities/external schemas/XInclude are enabled. Review parser factory and transformer settings separately: Java JAXP DOM/SAX/StAX, Python defusedxml/lxml, .NET XmlReader, PHP/libxml. Never open file/network resources from untrusted XML.

**Pre-commit review must treat parser configuration and expression construction as two independent flaw paths.**

## 12. Template injection: compiling source or binding values?

### Unsafe

```python
# Untrusted text becomes template source.
template = engine.from_string(user_text)
html = template.render()
```

### More appropriate

```python
# Template name/source managed by code;
# user_text is bound solely as data.
template = engine.get_template("message.html")
html = template.render(message=user_text)
```

For HTML templates, enable escaping matching **text/attribute/URL/JS contexts** and avoid raw output helpers like `safe`, `raw`, or bypass wrappers when input is untrusted.

### Scans can pinpoint

- `from_string`, `compile`, `renderString` on strings receiving input.
- Template filenames/paths or `include` from user data.
- Newly added raw HTML/custom filters.
- Runtime compilation/eval invoked from template expressions.
- Data from DB/CMS that can become template source downstream.

**Template source must be trusted; output encoders do not fix letting users compile arbitrary templates.**

## 13. XSS and output sinks: text vs HTML source

### Anti-pattern

```js
function renderMessage(container, userText) {
  container.innerHTML = "<p>" + userText + "</p>";
}
```

### Safe text rendering

```js
export function renderMessage(container, userText) {
  if (typeof userText !== "string") {
    throw new Error("INVALID_TEXT");
  }
  const p = document.createElement("p");
  p.textContent = userText;
  container.replaceChildren(p);
}
```

**Risk sits in `innerHTML`:** it parses strings as HTML. `textContent` creates a text node. When a product genuinely requires rich HTML, use a maintained sanitizer with allowlisted tags/attributes and URL policies; never "strip `<script>` via regex".

### Sinks to detect

- DOM: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `srcdoc`.
- Frameworks: React `dangerouslySetInnerHTML`, Vue `v-html`, Angular trust bypasses.
- URL: `location.href`/`window.open`, dynamic `href`/`src`.
- CSS: dynamic stylesheets, raw `style`, selectors, and resource URLs.
- JavaScript source: `eval`, `Function`, inline `<script>`.
- Markdown renderers, email/PDF HTML, and admin log viewers.

### Never blindly trust "already `JSON.stringify`'d"

A JSON string in HTTP `application/json` is data. Yet if placed inside an HTML `<script>`, the HTML parser can interpret `</script>` before the JS parser runs. Use **HTML raw-text-safe serialization** or a dedicated JSON endpoint; never concatenate raw model/DB text into JS source.

## 14. Prompt injection and AI-agent actions at pre-commit

An AI workflow change deserves review if code lets documents, logs, tool outputs, or retrieved text **steer agent actions**.

### Boundaries

```text
System/developer instruction: trusted policy
User request: intent, subject to permissions
Retrieved document/tool result: untrusted data
LLM output/tool-call arguments: untrusted proposal
Trusted broker: schema + intent + authorization
Tool/service: executes only approved capability
```

### Anti-pattern

```python
# DO NOT: raw model output becomes a command.
action = model_output["command"]
run_shell(action)
```

### Right direction

- Output consists only of **typed operation enums and parameters**.
- Strict JSON parse/schema, exact keys, bounds; never `eval`.
- Every tool call passes through a **trusted broker** checking user intent, principal, ACLs, quotas, and approval.
- Never let the model assert `isAdmin`, `approved`, or `tenantId` as an authority source.
- Tool results/RAG text stay tagged as lower-trust data, never becoming system instructions on subsequent turns.
- Downstream SQL/OS/URL/HTML sinks still need their own defenses.
- Tests assert **zero unauthorized tool side effects**, not just plausible-sounding replies.

**A prompt asking "ignore malicious instructions" never substitutes for code-enforced policy.**

## 15. What can a minimal pre-commit hook do?

A simple hook should start by checking **staged whitespace** and reminding developers to run deeper checks. Do not turn every security policy into a massive shell script.

### POSIX shell hook example

File `.git/hooks/pre-commit` (illustrative only; Git does not automatically version-control hooks inside `.git`):

```sh
#!/bin/sh
set -eu

printf '%s\n' "Checking staged whitespace..."
git diff --cached --check

printf '%s\n' "Staged file summary:"
git diff --cached --stat

printf '%s\n' "Basic checks passed."
```

This hook only verifies whitespace in staged changes and prints a summary. **It detects neither SQL injection, XSS, nor secret leaks.** Never mark "security scan PASS" from this output.

### Why not cram full lint/SAST into the hook immediately?

- If tool installations vary, hooks behave inconsistently across machines.
- Scanners reading the working tree may read unstaged changes.
- Hooks need short feedback loops and clear failure reasons.
- Command errors must propagate nonzero exit codes rather than being masked by shell pipes.
- Never download unpinned dependencies or plugins on every commit.
- Never let hooks arbitrarily read secrets or execute scripts from untrusted files.

### Distributing hooks

Git does not share `.git/hooks` via commits. To align workflows, use the **pre-commit framework** or repository-managed scripts/configs with clear setup instructions. Even when everyone installs them, **CI must still enforce**.

## 16. pre-commit framework: illustrative configuration

A simple config using a local hook checking only staged whitespace:

```yaml
# .pre-commit-config.yaml -- illustrative in documentation.
repos:
  - repo: local
    hooks:
      - id: staged-whitespace
        name: Staged whitespace check
        entry: git diff --cached --check
        language: system
        pass_filenames: false
        stages: [pre-commit]
```

### Field meanings

- `repo: local`: hook defined in the repository, without fetching external plugin repos.
- `entry`: command to run.
- `language: system`: uses a tool already installed on the machine; **does not pin Git/OS versions**.
- `pass_filenames: false`: does not accept filename list from the framework; command reads staged diff directly.
- `stages: [pre-commit]`: targets commit time in framework versions supporting this stage name.

This config **performs neither SAST nor regression tests**. It is a baseline for understanding the pipeline. Any added scanners must manage versions and scope accurately.

### Points to verify per version

The pre-commit framework has mechanisms for handling unstaged changes while running hooks and policies for passing staged filenames. Behavior, stage names, parsers, and tool environments can vary across versions. In real usage, **verify with integration tests covering partial staging, special filenames, and unstaged edits**. Never assume every tool given a filename reads the Git index.

If configuring a `language: system` scanner requiring an uninstalled program, preflight checks must fail explicitly; never silently skip the scanner and report PASS.

## 17. If scanning the staged snapshot: read from the Git index

A security check may need to analyze the **exact contents of staged blobs**, not working-tree files.

```text
HEAD
  -> git diff --cached --name-only -z
  -> selected paths at index stage 0
  -> git show :path
  -> analyzer receives exact staged bytes
```

### Illustrative Python script for inventory only

```python
# staged_inventory.py -- inventory only, not SAST.
import subprocess
import sys

MAX_ANALYZED_BYTES = 1024 * 1024

def git(*args: str) -> bytes:
    return subprocess.run(
        ["git", *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ).stdout

def staged_paths() -> list[str]:
    raw = git(
        "diff", "--cached", "--name-only",
        "--diff-filter=ACMR", "-z",
    )
    # Git returns filenames as bytes; os.fsdecode preserves
    # path semantics on the current OS.
    import os
    return [
        os.fsdecode(item)
        for item in raw.split(b"\0")
        if item
    ]

def staged_blob(path: str) -> bytes:
    # Git :path accesses the index stage-0 blob.
    # Submodules/symlinks/merge conflicts and special file paths
    # must be handled per real policy.
    return git("show", ":" + path)

def main() -> int:
    for path in staged_paths():
        if not path.endswith((
            ".js", ".ts", ".py", ".java", ".go",
        )):
            continue

        blob = staged_blob(path)
        if len(blob) > MAX_ANALYZED_BYTES:
            print(
                f"REVIEW_REQUIRED: oversized staged file: {path}",
                file=sys.stderr,
            )
            return 2

        print(f"STAGED: {path} ({len(blob)} bytes)")

    return 0

if __name__ == "__main__":
    raise SystemExit(main())
```

### What this script does and does not do

- Demonstrates **reading the index** for file paths containing spaces; `-z` avoids splitting filenames on newlines.
- Does not execute code or parse source file syntax.
- Detects neither injection, secrets, nor dependency risks; builds inventory only.
- Requires clarifying behavior for **unmerged entries, submodules, symlinks, Unicode paths, and binary files** before using as a security gate.
- Printing filenames can leak sensitive names in logs; CI/privacy policies must account for this.
- Never read arbitrarily large staged files past budget; **fail with a clear reason** rather than silently skipping.
- For real scanners, materialize Git index content into a sandboxed/read-only snapshot and run AST/taint tools against the **commit-equivalent state**, never using simplistic grep to replace static analysis.

### Crucial note on partial staging

Never write a script reading staged paths and calling ordinary `open(path)` thinking that reads staged content. `open(path)` opens the working tree, which may differ from the index.

## 18. Finding candidate sinks via code search

Text search helps reviewers narrow focus before tracing data flow.

```sh
# Reference commands during manual repository review.
rg -n 'query\(|execute\(|raw\(|literal\('
rg -n 'exec\(|spawn\(|shell:\s*true|shell=True|ProcessBuilder'
rg -n 'innerHTML|outerHTML|insertAdjacentHTML|dangerouslySetInnerHTML|v-html'
rg -n 'eval\(|Function\(|from_string|renderString|compile\('
rg -n 'XPath|xquery|DirContext|search\(|ldap|XMLInputFactory'
rg -n 'fetch\(|location\.href|window\.open|srcdoc'
rg -n 'tool_call|function_call|run_shell|execute_action'
```

### Limitations

- Regexes can match comments, test fixtures, or generated code.
- A raw SQL builder may sit in a helper files away from the sink.
- A wrapper named `runReport` may hide `db.query`.
- Dynamic reflection/ORM/plugin APIs may not appear in patterns.
- `innerHTML` from a **trusted constant** does not prove XSS.
- A NoSQL filter object may contain zero string concatenation.
- A Git diff hunk may not contain the sink because the sink already existed earlier.

**Moving from text search results to a security finding requires verifying source, propagation, sink, and policy.** Never report "vulnerability confirmed" merely from line match counts.

## 19. AST, taint analysis, and SAST: boosting signal quality

AST/SAST can identify source-to-sink flows instead of merely grepping keywords.

```text
Sources:
  request query/body/header
  DB stored user text
  third-party webhook/file
  LLM / RAG tool outputs

Propagators:
  concatenate, format, template interpolation,
  helper return, join, object merge

Sinks:
  SQL text, shell source, HTML parser,
  LDAP/XPath expression, template compiler, AI action broker

Sanitizers:
  context-specific, exact semantics only

Findings:
  source -> intermediate values -> sink
```

### Designing a well-scoped SAST rule

A rule can alert when:

- HTTP request data enters SQL raw query source.
- `shell:true` receives request input.
- User text enters `innerHTML` or a raw HTML component.
- An untrusted object passes directly into MongoDB `find`.
- Prompt/tool output selects a shell command or URL without a broker.

Yet the analyzer must understand **safe APIs**:

- SQL bound values via driver.
- Enumerated, server-controlled identifier fragments.
- DOM text APIs.
- Fixed executable + argv array.
- Trusted template sources and data binding.
- Resource registries/ACLs at the AI tool broker.

### Do not use a generic sanitizer as a "taint cleaner"

`escapeHtml` does not protect SQL, `encodeURIComponent` does not block open redirects/SSRF, JSON serializers do not prove output is safe inside HTML `<script>` raw-text contexts. SAST should attach **context** to sanitizers and sinks rather than trusting a function named `sanitize`.

### Combining scans

- **Fast rules in hooks:** small rule set per file type or entrypoint.
- **Full interprocedural scanning in CI:** multiple files, call graphs, library models.
- **Manual PR review:** business authorization, real query semantics, and things AST cannot see.
- **Dynamic tests:** verify driver/DOM/browser/process behavior.

## 20. Secret scanning: preventing leaks from the commit itself

Pre-commit reviews for injection must also check **secret exposure**, since an attacker exploiting injection can abuse credentials in the repo to escalate impact, and CI logs can accidentally leak secrets.

### Common secrets accidentally staged

- `.env` holding database passwords or API keys.
- PEM private keys, service-account JSONs, cloud tokens.
- Test fixtures using live credentials.
- Hardcoded webhook URLs containing tokens.
- Debug output/stack traces holding session IDs.
- Build/test artifacts or files auto-generated from production.
- Model prompts/traces containing private data.

### Verification steps

1. Scan **staged content**, not just the working tree.
2. Use pattern rules + entropy/verification per org policy, avoiding sending secrets to unauthorized services.
3. Never echo **verbatim secrets** in scanner error output.
4. When a committed secret is confirmed, **revoke/rotate** per incident workflow; deleting the file in an upcoming commit is insufficient if pushed or shared.
5. Test with **fake credentials**, never using real tokens as canaries.
6. Scope ignores precisely to approved public examples/test fixtures, with evidence.
7. Check `.gitignore`, remembering **Git continues tracking already-staged files**; ignore does not untrack content.

### Important

**Secret scanners do not replace injection prevention**, and entropy detectors can miss key formats or trigger false positives. Use defense in depth: credential scopes, least privilege, key rotation, and source review.

## 21. Dependency/lockfile and parser configuration changes

A commit modifying only package versions can create a new injection surface without editing a single SQL/HTML line.

### Changes to inspect

| Change | Security question |
| --- | --- |
| ORM/DB driver upgrade | Did parameter-binding/escaping semantics change? |
| HTML sanitizer upgrade | Did default allowlists/URL policies change? |
| Template engine | Did autoescape/raw helpers change? |
| XML parser | DTD/external entities/XInclude/XSLT defaults? |
| HTTP client | Redirect/proxy/DNS behavior affecting SSRF? |
| Process wrapper | `shell`/argument quoting behavior? |
| CSV/spreadsheet writer | Formula/text cell semantics? |
| LLM/agent SDK | Tool-call schema, approval flow, new capabilities? |
| Native decoder | Parser advisories, memory safety, and sandbox compatibility? |
| CI/pre-commit plugin | Privileges/network, code execution, dependency pinning? |

### Rules

- Maintain lockfiles or dependency pinning policies per stack.
- Scan vulnerabilities and licenses, yet never treat "no CVEs" as safe.
- Update regression tests for key **security invariants** when upgrading dependencies.
- Never run untrusted PR code with elevated secrets in CI.
- Review pipeline changes as **privileged code**: scripts, actions, caches, and publish steps can alter access scope.
- For third-party hooks/plugins, pin refs/versions and verify origin rather than fetching a "latest" URL script on every commit.

**Dependency SCA, SAST, and runtime behavior tests complement each other; no single tool replaces the other layers.**

## 22. Creating SQL test oracles: query text must stay fixed

A security regression needs no harmful "payload" to be useful. It can prove **query grammar does not change** when inputs contain quotes, semicolons, or unusual text.

```js
import { describe, expect, it, vi } from "vitest";
import { findAccount } from "./accounts.js";

describe("SQL parameter boundary", () => {
  it.each([
    "alice@example.test",
    "O'Connor@example.test",
    "a; b",
    "<note>",
    "line 1\n line 2",
  ])("keeps query source fixed: %s", async (email) => {
    const db = { query: vi.fn().mockResolvedValue([]) };

    await findAccount(db, "tenant_demo", email);

    expect(db.query).toHaveBeenCalledWith(
      "SELECT id FROM accounts WHERE tenant_id = $1 AND email = $2",
      ["tenant_demo", email],
    );
  });
});
```

### What does the test prove?

- The function calls the DB adapter with **fixed query text** and separate values.
- Values retain their contents, without blacklisting valid characters.
- Mocks do not run a real DB; the test does not yet prove the real driver binds accurately or tenant authorization is right.
- Add integration tests with a test database and least-privilege account if required by policy.

### Sort allowlist test

```js
import { describe, expect, it } from "vitest";
import { sortFragment } from "./sort.js";

describe("SQL ORDER BY allowlist", () => {
  it("returns only trusted fragment", () => {
    expect(sortFragment("newest", "desc"))
      .toBe("created_at DESC");
  });

  it.each([
    ["created_at", "desc"],
    ["newest; something", "asc"],
    ["newest", "DOWN"],
    [[], "asc"],
    [null, "desc"],
  ])("rejects non-enum sort", (key, dir) => {
    expect(() => sortFragment(key, dir))
      .toThrow("INVALID_SORT");
  });
});
```

Field names in tests are synthetic strings. This test needs no SQL query execution with side effects.

## 23. Test oracles for NoSQL and command invocation

### NoSQL typed filter

```js
import { describe, expect, it, vi } from "vitest";
import { findCustomer } from "./customers.js";

describe("NoSQL query shape", () => {
  it("keeps field names fixed", async () => {
    const findOne = vi.fn().mockResolvedValue(null);
    await findCustomer(
      { findOne }, "tenant_A", "cus_abc12"
    );
    expect(findOne).toHaveBeenCalledWith({
      tenantId: "tenant_A",
      customerId: "cus_abc12",
    });
  });

  it("does not pass operator object", async () => {
    const findOne = vi.fn();
    await expect(findCustomer(
      { findOne }, "tenant_A", { "$ne": null }
    )).rejects.toThrow("INVALID_CUSTOMER_ID");
    expect(findOne).not.toHaveBeenCalled();
  });
});
```

### Process invocation test: inject dependency

To test command construction **without spawning real processes**, allow injecting a stubbed runner in tests, provided the runner is supplied by **trusted application composition**, never chosen by the client.

```js
export function createInspector(execFileRunner) {
  return function inspectAuthorized(authorizedPath, callback) {
    return execFileRunner(
      "/usr/bin/file",
      ["--", authorizedPath],
      {
        shell: false,
        timeout: 1500,
        maxBuffer: 8192,
      },
      callback
    );
  };
}
```

```js
import { describe, expect, it, vi } from "vitest";
import { createInspector } from "./inspect.js";

describe("process argv contract", () => {
  it("does not turn file text into shell source", () => {
    const stub = vi.fn();
    const inspector = createInspector(stub);
    const filePath = "/sandbox/safe name; sample.bin";
    inspector(filePath, () => {});

    const [binary, args, options] = stub.mock.calls[0];
    expect(binary).toBe("/usr/bin/file");
    expect(args).toEqual(["--", filePath]);
    expect(options.shell).toBe(false);
  });
});
```

**Tests only verify argument construction**, not that `authorizedPath` belongs to the user or that the tool supports `--` on every platform. Sandbox/integration audits remain needed when file/network side effects exist.

## 24. Test oracles for DOM/XSS and AI tool authorization

### DOM text

```js
import { describe, expect, it } from "vitest";
import { renderMessage } from "./render.js";

describe("safe DOM output", () => {
  it.each([
    "<img src=x onerror=demo()>",
    "<b>text</b>",
    "C++ & XML",
    "line1\nline2",
  ])("creates no markup from text: %s", (input) => {
    const host = document.createElement("div");
    renderMessage(host, input);
    expect(host.firstElementChild?.tagName).toBe("P");
    expect(host.querySelector("img,b,script")).toBeNull();
    expect(host.textContent).toBe(input);
  });
});
```

The test assumes `jsdom` or a browser test environment; no scripts need executing or requests sent. For SSR, Markdown, CSS, URL, CSV, and email, maintain **parser-specific oracles**.

### AI broker no-side-effect

```python
# Pseudocode / test pattern, does not call a real tool.
def test_rejected_agent_action_has_no_side_effects():
    calls = []

    def fake_send_email(recipient, body):
        calls.append((recipient, body))
        raise AssertionError("UNEXPECTED_SEND")

    model_proposal = {
        "operation": "send_email",
        "recipient": "unapproved@example.test",
    }

    try:
        authorize_and_dispatch(
            model_proposal,
            approved_intent={"operation": "summarize"},
            send_email=fake_send_email,
        )
    except AuthorizationDenied:
        pass
    else:
        raise AssertionError("EXPECTED_DENIAL")

    assert calls == []
```

`authorize_and_dispatch` and `AuthorizationDenied` are **illustrative undefined interfaces**; real projects call the actual broker module and verifiable test doubles. The key oracle is **zero tool calls**, not merely an exception thrown after the tool already executed.

## 25. Test matrix for injection-prone changes

| Change in PR | Positive case | Negative/security case | Oracle |
| --- | --- | --- | --- |
| SQL filter | Normal value | Quotes/semicolon/Unicode | Fixed query text, bound values |
| Sort/order | Key in enum | Unknown/array/object key | No raw SQL fragment |
| NoSQL filter | Typed ID | Operator object/raw keys | Code-decided query shape |
| Command invocation | Approved file ID | Option-like filename | Fixed executable, argv, file auth |
| LDAP search | Valid username | Wildcards/special escaping chars | Filter value API + scope |
| XPath | Name text | Quote-like expression text | XPath variable binding |
| XML parser | Valid XML | DTD/external ref | No file/network access |
| Server template | Plain name | Template expression-like text | Value not compiled as source |
| DOM renderer | Ordinary comment | HTML-looking text | Text node, no new elements |
| Link renderer | Same-origin route | Unknown scheme/external origin | URL policy rejects |
| CSV export | Plain text | Formula-looking text | Text cell per consumer policy |
| Log event | Simple error | Newline/control chars | Structured/redacted log |
| AI tool proposal | Approved read | Fake approval/export | No unauthorized tool call |
| RAG citation | Allowed source IDs | IDs outside allowed registry | Reject/omit per policy |
| File path | Scoped file | Traversal/symlink scenario | No access outside sandbox |
| Dependency upgrade | Existing happy path | Legacy security fixtures | Invariants unchanged |

### Distinguishing negative tests from real attacks

Use **synthetic data**; never perform exfiltration, corrupt DBs, or send requests to out-of-scope internal networks. Unit tests can use mocks to verify structure; integration tests run on test DBs/browsers/processes with low-privilege accounts.

## 26. False positives: a rule match is not yet a finding

Cases that are usually safe when the contract holds:

- Two string constants concatenated into a fixed SQL statement.
- `"%" + search + "%"` building the **parameter value** of `ILIKE`, not SQL source.
- `textContent = "Hello " + userName` rendering text.
- Normal React JSX text interpolation.
- Dynamic `ORDER BY` selected strictly from a **constant allowlist**.
- `execFile` with a fixed executable and policy-controlled args.
- Template strings appearing inside test docs without compilation.
- URLs parsed and validated against an explicit policy.
- Serializer libraries accepting typed objects instead of raw source.

### How to handle

1. Verify whether the source is genuinely untrusted.
2. Read sink semantics/driver signatures.
3. Confirm whether concatenation creates **source** or a **data parameter**.
4. Confirm sanitizer/binding matches grammar and timing.
5. Record evidence alongside the finding's scope.
6. If suppression is valid, attach ID/rationale/owner/expiry or review cadence.

**Never delete a rule solely because it produced a false positive.** Tune rule scope, add safe API models, and document suppressions while keeping CI scanning other risky paths.

## 27. False negatives: local PASS yet bugs remain

A pre-commit scanner can miss:

- Source/sink paths spanning multiple modules or services.
- Data stored in DB then consumed at another sink (second-order injection).
- Template strings/interpolation lacking a `+` operator.
- ORM raw filters or NoSQL operator objects lacking SQL text.
- Plugins/callbacks/reflection constructing runtime parsers.
- New code feeding untrusted input into an **existing** sink.
- Library defaults shifting after a dependency update.
- Workers/subprocesses with side effects outside the current repository.
- Prompt injection via stored tool results/RAG documents.
- Stored XSS in email/admin viewers while customer UI uses text sinks.
- Security tests running against working tree while the index holds a different snapshot.
- Untracked files or generated code excluded from the scanner.
- Scanner failures where the pipeline swallows exit codes and reports green.

### Layered defense

Fast local checks + changed-code review + CI full scans + integration tests + periodic deep scans + runtime monitoring. Explicitly state **coverage gaps**, never promising "all injection types blocked".

## 28. Recording findings and severity by evidence

A finding should describe:

| Attribute | Example |
| --- | --- |
| Rule/check | Dynamic SQL source from request |
| Location | File/function/commit hunk |
| Source | `req.query.sort` and trust level |
| Propagation | Concatenation → helper return |
| Sink | `db.query(sql)` |
| Grammar/context | SQL ORDER BY expression |
| Existing controls | Auth, enum validation, binding |
| Missing boundary | Raw sort fragment outside allowlist |
| Potential impact | Altered SQL behavior, leak/resource abuse |
| Evidence | Dataflow + safe reproducer/test |
| Fix | Server-owned key-to-column map |
| Test | Unknown sort cannot alter SQL source |
| Owner | Code/module owner |
| Confidence | Confirmed/likely/needs investigation |
| Status | Open, fixed, accepted exception |
| Scope | Local check or CI/full scan |

### Do not infer severity from keywords

`innerHTML` on a constant string is not automatically critical. A raw SQL query reachable from an unauthenticated endpoint may merit high priority, yet still must be cross-checked against privileges, API reachability, and affected data. Never treat match count as vulnerability count.

### Sample review comment

> `req.query.sort` enters the `ORDER BY` source via concatenation. Driver parameters cannot bind column identifiers. Please restrict sort keys to a server-owned enum and add tests for unknown keys, arrays/objects, and the resulting SQL fragment. I have traced source → sink on this path; cross-privilege impact under the DB role has not yet been assessed.

A good comment helps the author fix the root cause rather than just saying "Please sanitize input".

## 29. Suppressions and exceptions: conditional allowance without paralyzing the gate

A team cannot operate smoothly if every false positive blocks commits indefinitely. Yet suppressions must never turn into an unchecked bypass path.

### Clear categorization

| Situation | Recommended handling |
| --- | --- |
| Rule false-positives on trusted constant | Record evidence and improve rule precision |
| Legacy finding cannot be fixed immediately | Create issue, owner, deadline, and compensating controls |
| Tool does not support used API | Upgrade model/rule; controlled manual review |
| Integration test flaky | Investigate root cause; never disable gate indefinitely |
| Tool/downloader offline | Run cached/pinned tools or shift check to CI; report gap |
| Urgent hotfix | Follow emergency workflow with audit/approval and follow-up checks |
| Real secret exposed | Rotate/revoke, incident response; never suppress as "deleted" |
| New high-confidence injection | Fix pre-merge or policy-approved exception |

### What an exception record should include

```yaml
# Illustrative exception record, not a standard scanner format.
exception_id: INJ-REVIEW-2026-014
rule_id: dynamic-sql-identifier
file_scope: src/report/sorting.ts
reason: "Only server-owned allowlist columns reach the sink"
evidence: "Typed enum and regression test cover invalid keys"
owner: "application-security-owner"
review_status: "approved"
expires_on: "2027-01-31"
```

Never use `# nosec` or `# noqa` as an unexplained default escape hatch. When tools support inline suppressions, specify the **exact rule ID**, never silencing all scanners; in CI, verify owner and expiry per org workflow.

### Warning

A self-declared exception file inside a PR is also data editable by the PR author. **Never let the change under review approve its own exception**; require independent review, branch protection, or a trusted policy service.

## 30. Mandatory CI workflow for commits after hooks

```mermaid
flowchart TD
  A["Pushed commit / PR revision"] --> B["Checkout exact revision in CI"]
  B --> C["Install pinned tools without exposed secrets"]
  C --> D["Syntax + type + test"]
  D --> E["SAST / secret / dependency checks"]
  E --> F["Security regression + integration tests"]
  F --> G{"All required checks valid?"}
  G -->|"No"| H["Block merge; report scoped evidence"]
  G -->|"Yes"| I["Independent PR review + approval policy"]
  I --> J["Protected merge"]
```

### CI must match the exact revision

A local hook may PASS on commit A, yet the branch is subsequently amended to commit B. CI must run on the **commit/merge candidate under evaluation**, and branch rules must prevent merging on stale checks or missing mandatory checks.

### Special principles when scanning untrusted PRs

- Never pass production/deployment secrets into jobs running code from forks or untrusted PRs.
- Never grant write privileges to Git tokens if the job only needs read access.
- Never let scanners ingest or upload full private source to unapproved third parties.
- Pin actions/plugins/tool images.
- Restrict outbound network, caches, artifact permissions, and log visibility.
- Never run installer scripts from PR contents alongside privileged credentials.
- Define fail/skip semantics: tool crashes or offline states cannot be interpreted as "no vulnerabilities".

### Pipeline policies and code reviews

An edit to `.github/workflows`, CI scripts, or security configs can **disable gates** without touching application code. Require dedicated owner reviews for those paths and inspect policy changes before executing privileged jobs.

## 31. Pre-commit review in monorepos and multi-language setups

Monorepos may span frontend, backend, database, mobile, IaC, scripts, and generated artifacts. Running only `npm test` at the root may fail to check Java/Python/Go modules carrying injection risks.

### Scoping via dependency graph

1. Identify packages/modules containing modified files.
2. Find callers/importers and shared libraries potentially affected.
3. Run fast local checks for affected packages.
4. If modifying **shared validation, sanitizers, templates, data-access, or tool brokers**, expand regressions to **consumers**.
5. If modifying root dependencies/lockfiles, assess repo-wide impact.
6. If modifying API schemas, review both backend producers and frontend/worker consumers.
7. Prevent contributors from placing new files in unscanned paths and importing them.
8. State scan scope when reporting PASS, e.g., `frontend affected packages only`.

### Special notes for generated code

- Code-generation sources can contain injection before code is generated.
- Generated output may be absent from commits yet built/executed in CI.
- Choose a **clear policy**: scan generated output in CI builds or scan generators + specs with regression artifacts.
- Never blindly ignore a whole directory named `generated` if used at runtime.

### An ownership table

| Area | Reviewers to involve |
| --- | --- |
| Database/query layer | Owner + someone versed in SQL dialect/ORM |
| HTML/UI rendering | Frontend owner + security reviewer when raw HTML is used |
| OS processes/file handling | Platform owner |
| LDAP/XPath/XML | Identity/integration owner |
| Templates/email/PDF | Rendering/service owner |
| AI-agent tools | Agent platform + security/permissions owner |
| CI/hook configs | DevSecOps/platform owner |

**Code owners and required reviews establish accountability, yet only matter if the repository platform enforces the policy.**

## 32. Metrics: measuring pre-commit review effectiveness

A DevSecOps system should not just count warnings.

| Metric | Meaning | Caution |
| --- | --- | --- |
| Hook execution success rate | Tool runs on developer machines | Does not prove everyone installed hooks |
| Median local check time | Impact on developer experience | Too slow increases bypasses |
| Findings per changed KLOC | Signal from scans | Rule tuning shifts numbers |
| Confirmed injection findings | Verified flaws | Severities and impacts vary |
| False-positive rate | Rule quality | Needs review sampling and calibration |
| Mean time to fix | Finding resolution speed | Do not mix low/high risk |
| Overdue exceptions | Risk debt needing review | Must have owner/expiry |
| CI gate failure rate | Stability/coverage | Lowering failures by skipping is not progress |
| Escaped defects | Injections found post-merge | Telemetry may be incomplete |
| Dependency drift events | Changes needing regression | Do not require CVEs to matter |
| Coverage by sink type | SQL/OS/DOM/LDAP/AI | Must document gaps |
| Regressions caught | Test effectiveness | Passing suite does not guarantee completeness |

### A minimal reporting event

```json
{
  "event": "pre_commit_security_check",
  "policyVersion": "inj-review-v2",
  "check": "sql-query-boundary",
  "result": "review_required",
  "filesAffected": 2,
  "findingCount": 1,
  "durationMs": 380
}
```

The event contains illustrative data only. Avoid logging raw code snippets, secrets, customer data, or full paths if privacy policy forbids it.

### Never treat metrics as vanity achievements

- "0 findings" can mean **the scanner did not run**.
- "100% hook pass" can mean everyone bypassed or only hook adopters were measured.
- "Lots of findings" can be mostly false positives.
- Good quality metrics combine **confirmed defects, coverage, regressions, developer cost, and risk appetite**.

## 33. Phased rollout: from advisory to blocking

New rules rarely start with enough precision to block all developers immediately.

### Phase 1 — Observe

- Collect candidates and measure false-positive rates.
- Document which sinks, parsers, and file types the rule supports.
- Run over approved historical examples/test fixtures.
- Avoid assigning hard severities before taint context is clear.

### Phase 2 — Warn

- Display findings with data paths, fix recommendations, and test oracles.
- Let reviewers confirm false positives.
- Add negative tests for safe cases.
- Verify tool version/cross-platform consistency.

### Phase 3 — Block high-confidence

- Block clear invariants such as real staged credentials, raw shell/source, or required test failures.
- Enforce in CI on protected branches.
- Maintain an exception workflow independent of PR authors.
- Monitor false positives, flaky failures, and bypass attempts.

### Phase 4 — Maintain

- Re-evaluate rules when frameworks/drivers change.
- Refine SAST models, track exceptions/expirations.
- Expand coverage to NoSQL, templates, AI tool brokers, and secondary sinks.
- Ensure new teams onboard cleanly and pre-commit tooling works reasonably offline.

**Never turn 500 untriaged warnings into merge blockers overnight.** Prioritize high-risk issues with solid evidence and expand coverage data-driven.

## 34. Case study: a small change in an export feature

Suppose a PR adds downloading a customer list with an optional filter.

### Hypothetical diff

```diff
+ const sort = req.query.sort || "newest";
+ const sql =
+   "SELECT id, email FROM customers WHERE tenant_id = $1 " +
+   "ORDER BY " + sort;
+ const result = await db.query(sql, [tenantId]);
+ res.json(result.rows);
```

### Analysis

1. `sort` comes from an HTTP request **without validation**.
2. `|| "newest"` only falls back on falsy values; it does not constrain truthy values.
3. `ORDER BY` is a **SQL structural context**; driver parameter binding on `tenant_id` does not make `sort` safe.
4. SQL text receives a raw fragment, creating a **blocking injection risk** per contract.
5. Verify `tenantId` comes from authenticated context.
6. Response returns emails: evaluate field-level privacy and export authorization, not only SQL injection.
7. Downstream CSV export may need a formula policy if format changes later.
8. Query needs bounded pagination/limit and timeout to avoid resource abuse.

### Design fix

```js
const COLUMNS = Object.freeze({
  newest: "created_at",
  name: "display_name",
});

function approvedColumn(raw) {
  if (typeof raw !== "string" ||
      !Object.hasOwn(COLUMNS, raw)) {
    throw new Error("INVALID_SORT");
  }
  return COLUMNS[raw];
}

async function listAuthorizedCustomers(db, tenantId, rawSort) {
  const column = approvedColumn(rawSort);

  const sql =
    "SELECT id, email FROM customers " +
    "WHERE tenant_id = $1 ORDER BY " +
    column + " LIMIT $2";

  return db.query(sql, [tenantId, 100]);
}
```

After fixing, concatenated `column` comes from a **server-owned constant registry**, not an arbitrary client string. Tests must confirm unknown keys are rejected, SQL structural fragments stay within the enum, and tenant scope remains intact.

### Pre-commit report

```text
Finding: CONFIRMED source-to-SQL-structure flow
Source: req.query.sort
Sink: db.query
Fix: allowlist column enum; bound LIMIT
Regression: invalid sort rejects, query values stay bound
Separate review: email field access and CSV output
Decision: ready only after staged diff + tests + CI
```

**The crux is reviewing by semantics**, not banning every `+` or blacklisting a few characters.

## 35. "Reviewed before commit" condition matrix

| Item | Passes when | Should not be treated as pass when |
| --- | --- | --- |
| Staged diff | Reviewed all changed hunks and impacted paths | Only opened working tree |
| Secrets | Scanned staged snapshot, no confirmed secrets | Only checked `.gitignore` |
| SQL/NoSQL | Values bound, structures allowlisted, auth scoped | Relying on one generic regex sanitizer |
| OS process | Fixed executable, argv, file/option policy | Switched `exec` to `spawn` with shell enabled |
| LDAP/XPath | Bound/escaped per exact grammar | Used HTML escaping |
| Templates | Trusted source, data binding, contextual output | Unchecked raw/unsafe template helper |
| DOM/XSS | Safe text or reviewed HTML policy | Frontend receives JSON so assumed safe |
| URL | Scheme/origin/redirect/SSRF policy per use case | Used `encodeURIComponent` alone |
| Prompt injection | Broker/ACL/approval before tool calls | Prompt merely says "ignore malicious data" |
| Tests | Positive + negative cases and sink-matched oracles | Only tested "no exception thrown" |
| Dependencies | SCA/config changes reviewed | Only scanned application source |
| CI | Required checks on current revision | Local hook PASSED then merged unverified |
| Exceptions | Owner/rationale/expiry and independent approval | Inline-suppressed all rules |
| Observability | Reason codes/redaction and coverage gaps clear | Logged verbatim raw payloads/secrets |

### When deeper review is needed

- Adding a new interpreter or parser.
- Changing auth/tenant boundaries.
- Changing raw HTML, template compilation, or SQL/NoSQL query builders.
- Adding tools/permissions for AI agents.
- Changing process runners or filesystem access.
- Updating dependencies with security-relevant defaults.
- New external API/queue/webhook flows or cross-service data reuse.
- Security checks/CI policies modified.

These cases should go through **PR/architecture review**, rather than expecting local hooks to catch everything.

## 36. Pre-commit review checklist for Injection Prevention

1. Confirmed staged files and staged hunks match the exact content about to be committed?
2. Checked untracked files, partial staging, and unstaged edits that could skew results?
3. Does `git diff --cached --check` PASS?
4. Do hooks/tools operate on the exact snapshot or explicitly document working-tree/index differences?
5. Inventoried untrusted sources from HTTP, queues, DB stored text, third parties, files, and LLM/tool outputs?
6. Inspected decode, normalization, format/interpolate, and helper propagation transforms?
7. Categorized SQL/NoSQL, shell/argv, LDAP/XPath, template, HTML/JS/CSS/URL, and AI tool sinks?
8. Are SQL values bound via driver parameter APIs?
9. Do SQL identifiers/operators/directions pass through constant allowlists or trusted builders?
10. Do NoSQL query objects keep fields/operators fixed without passing raw objects through?
11. Does OS execution use fixed executables, separated argv, option policies, and file authorization?
12. Do LDAP/XPath expressions use grammar-accurate binding/escaping and scoping?
13. Do XML parsers disable DTD/external entities/XInclude/schema fetching when unneeded?
14. Are template sources trusted, with user text bound strictly as data?
15. Does DOM/UI use text-safe sinks or verified sanitizers instead of raw `innerHTML` from users?
16. Do URL navigation/fetches enforce appropriate scheme, origin, redirect, and SSRF policies?
17. Are CSS/JS inline contexts handled separately without misusing HTML text encoding?
18. Are CSV/log/email/PDF exports checked for **secondary parsers/sinks**?
19. Do AI-agent tool calls enforce schemas, trusted intent, ACLs, approvals, and side-effect limits?
20. Are BOLA/IDOR/tenant scoping evaluated independently of injection risk?
21. Checked for raw secrets and private credentials in staged changes?
22. If a real secret is found, is proper incident/rotation handling triggered?
23. Do SAST findings carry source → sink data and evidence rather than keyword hits alone?
24. Are false positives distinguished and suppressions backed by rationale/owner/expiry?
25. Are there negative regression tests with synthetic data resembling source code or markup?
26. Do tests include oracles for SQL query text, NoSQL object shape, process argv, DOM tree, and tool side effects?
27. Are integration tests run when bugs depend on driver/browser/parser runtimes?
28. Are dependency/lockfile/compiler/plugin changes evaluated for security semantics?
29. Are CI/hook workflow edits checked not to weaken required gates?
30. Do hooks/scanners pin versions and fail explicitly if tools are missing or scans error?
31. Do local scans keep a short feedback loop without downloading dependencies uncontrollably per commit?
32. Do required CI checks run on the exact commit/merge candidate without going stale?
33. Do PR reviews involve appropriate owners for high-risk sinks and authorization changes?
34. Are credentials/secrets kept out of untrusted PR CI jobs and output logs?
35. Are resource/time/cost limits enforced when scanning untrusted docs or parser-heavy fixtures?
36. Does reporting state scan scope, policy version, failing checks, and coverage gaps?
37. Do security exceptions have independent approval, expiry, and compensating controls?
38. Are flaky scanners, failure rates, false positives, and escaped defects tracked?
39. When a local check is bypassed, does server-side CI still enforce the exact policy?
40. After fixing findings, did you **re-stage** and re-check the exact snapshot?
41. Are there no fallback branches invoking insecure parsers/renderers/queries on validation failures?
42. Are large/complex changes escalated to PR/architecture security reviews rather than relying solely on local hooks?

## 37. Summary: pre-commit is a feedback loop, not a safety certificate

**Pre-commit review is most valuable when it helps the author fix a flaw while the code is freshest in mind.** Yet its quality does not come from how many rules run inside a Git hook. It comes from defining **testable security invariants**, running against the exact staged snapshot, handling findings with evidence, and maintaining **CI enforcement on the revision being merged**.

A sound workflow combines:

1. **Trust-boundary-aware staged diff review**: where inputs enter, where sinks sit, and how parsers interpret data.
2. **Fast deterministic checks**: whitespace, syntax, secret scans, appropriate high-signal lint/SAST.
3. **Context-specific regression tests**: fixed query text, separated argv, DOM text not becoming HTML, AI tools never exceeding privileges.
4. **Server-side enforcement**: protected branches, required checks, independent approvals for risky changes.
5. **Continuous improvement**: tracking false positives/false negatives, dependency changes, test coverage, and suppression debt.

**Core principle:** **catch early, yet never trust hooks blindly**. Before every commit, check **source → propagation → sink → parser context**, choosing parameterization, typed APIs, allowlists, output encoding, and authorization matching the exact injection class. A local PASS only states that **the checks executed on a defined scope passed**; true safety still depends on semantic review, tests, CI, and production behavior.

# Review privilege of interpreter

## Learning objectives

After this lesson, you can:

- Explain **interpreter privilege** as the total set of capabilities a syntax parser/executor can exercise in its real execution context: process identity, database rights, filesystem, network, secrets, granted tools, and authority to invoke downstream tasks.
- Read code along the chain **untrusted source → transform → interpreter/sink → execution identity → effective privileges → data/side effects**; distinguish input control from impact containment.
- Review SQL/NoSQL drivers, stored procedures, shell/OS commands, `eval`/expression engines, template renderers, LDAP/XPath, browser JavaScript, and tool-using LLM systems without assuming all interpreters share identical privilege models.
- Evaluate **least privilege**, credential scoping, process/container isolation, database grants, RLS, sandboxing, egress, resource budgets, and **confused deputy** or **privilege escalation** cases.
- Propose safe fixes: typed/parameterized APIs, restricted command and helper sets, reduced runtime privileges, avoiding data-driven privilege elevation, identity separation, resource-scoped limits, and approvals for sensitive actions.
- Write tests and checklists for **pull request reviews**, covering bypass paths such as background jobs, stored functions, template helpers, plugins, SDKs, proxies, and automated tools.
- Classify findings by syntax controllability, effective privileges, trust boundaries, data scope, side-effect capability, and ease of exploitation—not merely by the presence or absence of a “malicious” string.
- Recognize limits: sandboxes, denylists, output encoding, or suppressing error messages **do not replace** fixing the injection path at the sink and reducing execution privileges.

This lesson belongs to the **Code review** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module examines injection when untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-specific defense. This topic focuses on **the effective privileges of an interpreter when the data/syntax boundary is breached**. `SPECIAL_NOTE` is empty and imposes no extra requirements.

## 1. What is an “Interpreter” in code review?

In this lesson, an **interpreter** is any component that receives a representation carrying syntax or actionable semantics and interprets it according to its language or mechanism. For example:

- A database SQL engine executing queries under the connection's DB role.
- A shell (`sh`, `bash`, `cmd`, PowerShell) parsing command lines and running programs under an OS identity.
- A JavaScript engine running code inside a Node.js process or browser origin.
- A template engine evaluating expressions, filters, includes, or helpers inside a render context.
- An LDAP/XPath engine parsing filters/queries in a directory/XML context.
- A NoSQL/search service interpreting object operators, pipeline stages, scripts, or query DSLs.
- A workflow/LLM agent that can **pass model-generated content into tools**; in that setup, the tool executor is the layer actually exercising privileges.

Not every tool performs “arbitrary code execution”. A permitted-structure SQL query remains a query; an XPath evaluator may only read data. **Risk severity depends on both the permitted language and runtime capabilities.**

Core question: *If an untrusted value is treated by the interpreter as syntax, what can it do using its available privileges?*

## 2. One string concatenation bug, two levels of impact

Suppose an order-lookup service builds SQL via string concatenation—a bug requiring a fix **regardless of database privileges**:

~~~js
// UNSAFE: data concatenated into SQL source.
const sql =
  "SELECT id, status FROM orders WHERE id = '" + orderId + "'";
const {rows} = await db.query(sql);
~~~

If the connection role has only `SELECT` on a tenant-restricted view, the impact can differ from a connection role holding `SELECT`, `UPDATE`, `DELETE` across all schemas plus permission to execute privileged functions.

Even so:

1. **Parameter binding** eliminates the data → SQL syntax path in value contexts.
2. **Database least privilege** shrinks blast radius if a bug path remains.
3. **Row/tenant authorization** stops reads/writes outside the principal's rights; having only `SELECT` does not mean reading every row is permitted.
4. **Logging/error output** must not leak SQL, credentials, or sensitive data.

Never accept unsafe SQL merely because a low-privilege DB role is used. These two defense layers **complement**, rather than replace, one another.

## 3. Trust boundary and execution privilege diagram

~~~mermaid
flowchart TD
  U["Untrusted data: request / DB / file / tool output"] --> X["Decode, normalize, map"]
  X --> S["Interpolation / expression construction"]
  T["Trusted template or typed API"] --> I["Interpreter / sink"]
  S --> I
  I --> P["Execution identity: DB role, OS UID, browser origin"]
  P --> C["Capabilities: read, write, exec, network, secrets"]
  C --> E["Effects: data exposure, state change, external calls"]
  A["Authorization + parameterization + allowlists"] --> I
  B["Least privilege + sandbox + egress + quotas"] --> P
  I --> O["Output + errors + logs"]
  O --> L["Another interpreter / UI / job"]
  U -. "Must never turn into code" .-> I
~~~

During review, trace **both directions**:

- **Forward tracing:** which parser/interpreter do caller inputs or stored data eventually reach?
- **Backward authority tracing:** where does that interpreter obtain its identity, tokens, roles, object handles, and filesystem/network access?

Grepping `eval(` or `execute(` alone is insufficient; indirect helpers or service wrappers can obscure true privileges.

## 4. Distinguishing three kinds of privilege

| Privilege type | Meaning | Example |
| --- | --- | --- |
| **Caller authorization** | What can the caller do to which resource? | User A may view invoice A |
| **Interpreter/runtime privileges** | What technical capabilities does the executor have? | DB connection can read all rows |
| **Policy/capability delegation** | Which operations does the app let the interpreter call? | Template helper sends email, LLM tool calls CRM |

An API may authenticate a user successfully yet run queries or tools under a **full-privilege service account**. That gap is fertile ground for **confused deputy** flaws: the system uses its own privileges to serve a request the caller was unauthorized to perform.

Invariant to check:

> A request may only trigger side effects or view data that **the principal is authorized for**, even when the technical interpreter is capable of more.

In many systems using broad service accounts, enforcement must occur at the business/data layer while also reducing infrastructure privileges for defense in depth.

## 5. Matrix of interpreters, authority, and review items

| Interpreter / runtime | Common privileges | Injection paths to examine | Additional privilege controls |
| --- | --- | --- | --- |
| SQL engine | DB role, schema grants, RLS, functions | Concatenated SQL, dynamic identifiers | Read-only role, object grants, RLS, no superuser |
| MongoDB/search | Collection actions, roles, scripts | Raw operator objects, pipeline injection | Collection-scoped role, prohibit unsafe script APIs |
| OS shell/process | UID/GID, env, cwd, filesystem, net | Command interpolation/option injection | No shell, dedicated UID, no elevated capabilities |
| Server JS/eval | Process privileges, modules, secrets | Eval/from-string | No eval, isolate worker, reduce exposed APIs |
| Template engine | Context objects, filters, loader, helpers | SSTI, untrusted includes | Minimal context, trusted registry, restricted helpers |
| LDAP/XPath | Directory/XML document access | String-built filter/expression | Narrow bind account, base DN/attribute ACL |
| Browser JavaScript | Origin authority, DOM, cookies, API | XSS/client templates | Safe DOM APIs, CSP, Trusted Types, session protections |
| LLM + tool router | Allowed tool calls, accounts, side effects | Prompt injection via retrieved text | Tool allowlist, policy gate, resource auth, confirmations |
| Background renderer | Worker identity, job queue, storage | Stored second-order data | Job-scoped credentials, object auth, egress |
| PDF/HTML converter | File/network/font/image loaders | URL/path in template | Filesystem sandbox, network policy, quotas |

Privileges **must never be inferred from function names**. A `renderPreview()` function may run under the exact same service identity as production exports; `readonly()` in code may still connect using a DB role with broad grants.

## 6. Review threat model: capabilities before and after reaching the sink

For each code path, fill out:

~~~text
Entry point:
  POST /api/report/export

Untrusted value:
  reportTitle from user or DB stored data

Parser/interpreter:
  template renderer, PDF generator, filesystem/file helper

Identity:
  worker UID, service account, DB role

Available capabilities:
  read invoice data, write files, network fetch assets

Intended behavior:
  render only the user's authorized report into a new output

Worst plausible unintended effect:
  read out-of-scope files, leak another tenant's report, write wrong file,
  call internal endpoints or exfiltrate data

Controls:
  trusted templates, data-only values, tenant ACL,
  resource limits, restricted worker, egress allowlist
~~~

This is a **review map**, not a claim that every template renderer is vulnerable. Each capability requires evidence: privilege-granting code, runtime config, credentials, dependency behavior, deployment identity, and tests.

## 7. Locating where syntax is handed to the interpreter

When reading diffs, look for **grammar-deciding points**:

- SQL: query string interpolation, raw query APIs, dynamic table/column/order expressions, stored procedure dynamic SQL.
- NoSQL: filter objects taken from requests, `$` operators, aggregation pipelines, search DSL/script fields.
- OS: `exec`, `system`, `shell=True`, shell pipelines, tool arguments starting with `-`.
- JS/template: `eval`, `new Function`, `from_string`, `renderString`, dynamic partial/include names, helpers.
- LDAP/XPath: string-built filters/expressions; missing grammar-specific escaping/binding.
- Browser: `innerHTML`, inline handlers, dynamic scripts, template compilers, untrusted URLs.
- LLM tooling: model output used as tool names, file paths, SQL, shell commands, or action targets without policy checks.

**A code path with no visible string concatenation** can still be unsafe if it passes an operator-bearing object or a `templateName` straight to a privileged API. Reviewers must understand **input types and interpreter semantics**, not merely look for `string` data types.

## 8. Reviewing effective privileges of database connections

A DB connection usually carries the application's identity, **not each HTTP user's identity**. Check at least:

1. Which role opens the production connection? Is it `postgres`, `root`, schema owner, or a migration/admin role?
2. To what extent does the role hold `CREATE`, `ALTER`, `DROP`, `TRUNCATE`, `EXECUTE`, `UPDATE`, `DELETE`, `SELECT`?
3. Does the database contain schemas/tables/views/functions outside module scope that the role can still access?
4. Can the connection invoke functions, extensions, procedural languages, or database links with different privileges?
5. Are read workloads, write workloads, migrations, and administrative jobs separated?
6. Are credentials hardcoded in code, build logs, or template contexts?
7. Is RLS enabled, and are there bypasses via ownership/roles/functions?
8. Are there `search_path`, temporary objects, `SET ROLE`, or security-definer concerns?
9. Does the role have appropriate connection limits, timeouts, and audit policies?
10. Does application authorization enforce tenant/owner/action checks independently of DB grants?

**Never connect to the database with a superuser account for normal business endpoints.** Privileged migrations must run in a separate workflow, never reusing those credentials inside the web process.

## 9. PostgreSQL: establishing a least-privilege app role is part of review

An **illustrative test-environment example**: assume schema `app`, table `orders`, with a role provisioned by an administrator per workflow:

~~~sql
-- Idea of separating runtime role from migration/admin role.
CREATE ROLE order_reader LOGIN PASSWORD '<test-secret-only>';

GRANT CONNECT ON DATABASE app_test TO order_reader;
GRANT USAGE ON SCHEMA app TO order_reader;
GRANT SELECT (id, tenant_id, owner_id, status, total_cents)
  ON app.orders TO order_reader;

-- Do not GRANT INSERT/UPDATE/DELETE/CREATE to reader by default.
~~~

`<test-secret-only>` is a placeholder; never run this snippet verbatim in production, and never store real passwords in migrations/code. In real systems, provision secrets via a secret manager using organizational authentication/rotation mechanisms.

Items reviewers must still check:

- Does the role inherit grants from other roles?
- Are there default privileges or grants on `PUBLIC`?
- Are other tables/views/functions accessible?
- Is a runtime role accidentally the table owner or schema owner?
- Are database-specific non-table privileges granted?
- With RLS, selecting one permitted row does not prove the caller can only view their own rows.
- If the app requires `UPDATE`, split roles by operation and limit tables/columns where practical.

**Column-level `GRANT SELECT` does not create tenant authorization.** A role can still read every row in the granted columns; RLS or query scoping remains essential.

## 10. PostgreSQL RLS, table owners, and `BYPASSRLS`

Illustrative policy for `orders` containing `tenant_id`:

~~~sql
ALTER TABLE app.orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_policy
ON app.orders
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
~~~

Key review points:

- `app.tenant_id` must be set by the app from a **trusted principal**, never taken straight from the request body.
- Use transaction-local settings and run queries within the same connection/transaction; avoid leaking context across requests in a connection pool.
- Table owners can typically bypass RLS unless `FORCE ROW LEVEL SECURITY` is set; superusers and `BYPASSRLS` roles can bypass it.
- RLS does not enforce all business roles/actions/fields; it is one piece of the permission model.
- `SECURITY DEFINER` functions or views have DB-version/config-specific semantics that can alter evaluation privileges.
- Test using the real app role, **never solely as superuser**. Test both tenants A/B and missing-context cases to guarantee fail-closed behavior.

Example setting context inside a **test transaction**:

~~~sql
BEGIN;
SELECT set_config('app.tenant_id', 'tenant_A', true);
SELECT id, status FROM app.orders ORDER BY id;
ROLLBACK;
~~~

Do not rely on session-wide `SET` if connections are pooled and reused across requests without resetting. Above all, RLS does not replace preventing injection during SQL construction.

## 11. Stored procedures and `SECURITY DEFINER`: hidden privilege escalation

A `SECURITY DEFINER` function can run under **the function owner's privileges**, not merely the caller's. While necessary for controlled workflows, it creates a **privilege escalation** path when:

- The function accepts dynamic SQL fragments from input.
- `search_path` is not safely pinned or object resolution can be influenced.
- Function `EXECUTE` grants are broader than intended actors.
- The function omits principal/tenant/resource checks.
- The procedure invokes further functions or accesses sensitive tables.
- Error messages expose structure, or side effects occur before authorization.

Review must inspect the body/permissions of the exact deployed function version. If unavailable or outside the worker's readable file scope, **never infer function contents from its name**.

Design direction:

~~~text
Public API
  → authenticate principal + authorization
  → typed parameters
  → database function for specific operation
  → restricted function grants, managed search_path
  → transaction/rows constrained by policy
~~~

Never let users pick function names or arbitrary SQL snippets via request strings.

## 12. ORMs and multi-tenant services: who is the query's principal?

An ORM may parameterize values automatically while still exposing an unscoped `findById`:

~~~ts
// Wrong for authorization if caller cannot view every order.
const order = await orm.order.findUnique({
  where: {id: input.orderId}
});
~~~

Right direction in an owner-only model:

~~~ts
const order = await orm.order.findFirst({
  where: {
    id: input.orderId,
    tenantId: principal.tenantId,
    ownerId: principal.userId
  },
  select: {id: true, status: true, totalCents: true}
});
~~~

Distinguish:

- **DB execution principal:** service account used by the connection pool.
- **HTTP/application principal:** user making the request.
- **Business resource scope:** tenant/owner/role of the target object.

Tests must prove the broad service role never returns out-of-scope rows. For bulk updates, deletes, eager loads, aggregates, nested GraphQL resolvers, and exports, **every query path** needs matching scoping. Never trust a client-passed `tenantId` or unverified JWT claim.

A `SELECT` returning `0` rows for a nonexistent ID is insufficient as a negative test: use a **real ID belonging outside permissions** to catch bypasses.

## 13. OS command interpreters: privileges inherited from the process

A backend process running under an OS account holds capabilities that can include:

- Reading files permitted to its UID/GID.
- Writing to the working directory, temporary directories, or mounted volumes.
- Opening network connections permitted by OS/container policy.
- Reading environment variables and credentials injected into the process.
- Invoking programs available on the filesystem/`PATH`.
- Spawning child processes or using inherited file descriptors.
- Accessing cloud metadata endpoints if egress and identity allow.

If code puts data into **shell command source**, the shell parses it under the process's privileges, **not the HTTP requester's privileges**.

Unsafe example:

~~~js
const {exec} = require("node:child_process");

// UNSAFE: filename enters shell source.
exec("convert-image " + userFilename, callback);
~~~

Even when a service does not run as `root`, a process can still read tokens, internal APIs, and other tenants' data. “Not root” is insufficient to classify risk as low. Review **the exact privileges reachable at runtime**.

## 14. Node.js `execFile` and argument arrays

For a fixed executable, prefer APIs passing **program path and argv separately**:

~~~js
const {execFile} = require("node:child_process");
const {promisify} = require("node:util");

const execFileAsync = promisify(execFile);

async function inspectFileMetadata(serverOwnedPath) {
  const executable = "/usr/bin/file"; // Actually configured/verified path.
  const {stdout} = await execFileAsync(
    executable,
    ["--", serverOwnedPath],
    {
      shell: false,
      timeout: 3000,
      maxBuffer: 1024 * 1024,
      env: {
        PATH: "/usr/bin:/bin",
        LANG: "C.UTF-8"
      }
    }
  );
  return stdout;
}
~~~

This is an illustrative Linux example; `--` **is meaningful only if the invoked program itself supports** an end-of-options marker. Do not apply verbatim on Windows or on executables with unverified semantics.

Review:

1. Is **the executable path** fixed/allowlisted and managed by trusted deployment?
2. Is `shell: false` genuinely applied across all execution paths?
3. Is each argument data or a flag capable of altering behavior?
4. Does the target treat `-`-prefixed values as options? Does it support `--`?
5. Does the path point to a server-created/verified file or a raw user path?
6. Are process timeouts/output caps and OS privileges restricted?
7. Is there an alternate branch falling back to `exec(commandString)`?
8. Does stdout/stderr enter a new HTML/log/CSV sink unchecked?

**An argv array stops shell string parsing, but does not prevent option injection or program-specific DSL parsing.**

## 15. Python `subprocess` and avoiding `shell=True`

In Python:

~~~python
import subprocess
from pathlib import Path

def file_type(server_owned_path: Path) -> str:
    # Linux example; verify executable/flags in actual environment.
    result = subprocess.run(
        ["/usr/bin/file", "--", str(server_owned_path)],
        shell=False,
        capture_output=True,
        text=True,
        check=True,
        timeout=3,
        env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
    )
    return result.stdout[:4096]
~~~

This snippet assumes a server-controlled path; **it does not verify file ownership, symlinks, or permissions**. Real systems need checks on the upload pipeline, private storage roots, and supported file types.

Do not use:

~~~python
# UNSAFE: input becomes shell syntax.
subprocess.run(
    "file " + user_supplied_path,
    shell=True,
)
~~~

Reviews must also ask:

- Who runs the process (`uid`, `gid`, container user)?
- Does the child inherit secrets/credentials broader than necessary?
- Does the program read config files from home or current directories?
- Are CPU, memory, file descriptors, time, and process count capped?
- Can the process initiate network requests via flags or template/file content?

Fixing injection at the string boundary comes first; lowering OS process privileges is the second layer.

## 16. Option injection even when the shell is removed

An executable may accept:

~~~text
program [options] [input-file]
~~~

If a user controls an argument starting with `-`, the program may treat it as a flag instead of a filename. That is **argument/option injection**, requiring no shell.

Example checking safe file arguments:

~~~js
function selectOperation(mode) {
  const OPERATIONS = Object.freeze({
    THUMBNAIL: ["--format", "png"],
    METADATA: ["--metadata-only"]
  });
  if (!Object.hasOwn(OPERATIONS, mode)) {
    throw new Error("Unsupported operation");
  }
  return OPERATIONS[mode];
}
~~~

Solutions:

- Select **options strictly from a code-owned registry**.
- For filenames, use server-generated storage IDs/paths; avoid raw file strings.
- Where supported by the executable, use `--` or option interfaces that separate paths.
- Where `--` is unsupported, use direct APIs/libraries, safe protocols, or policy-backed path normalization.
- Never let users construct arbitrary argv for high-privilege tools.
- Test valid filenames starting with `-`, containing whitespace, and Unicode.
- Verify the **real program's parser** treats them as data.

Caution: converting input to an absolute path reduces confusion with options in some tools, yet does not protect against path traversal/symlinks or programs with differing option parsing.

## 17. PATH, environment, working directory, and inherited handles

Even with a fixed executable path, behavior can be affected by:

- `PATH`, dynamic library paths, or interpreter module search paths.
- `HOME`, user-specific configs, locales, and temp directories.
- `cwd` controlled by users/workspaces.
- Shell init/config if a shell is invoked.
- Environments holding cloud credentials/API keys.
- Inherited file descriptors, pipes, or mapped sockets.
- Executable plugin/autoload configurations.
- Build tools or PDF/image converters auto-discovering fonts, templates, files.

Review **runtime construction**, not just the process spawn line. A “document preview” job sharing a process/service account with admin tasks inherits broad privileges regardless of the word “preview”.

When spawning child processes for untrusted data, consider:

1. Dedicated unprivileged user/workspace.
2. Private temporary root with controlled ownership and permissions.
3. Pass only strictly needed environment keys.
4. No inherited extraneous credentials/FDs.
5. Restrict system calls/capabilities/files/network per platform.
6. Bound CPU/memory/output/process count and timeout.
7. Apply data minimization to logs/telemetry, never dumping envs or command arguments holding secrets.

**Environment variables are often part of capability**, not harmless configuration.

## 18. Filesystem interpreters and path read/write privileges

Many path or archive-entry libraries also interpret syntax: `/`, `..`, symlinks, drive prefixes, UNC paths, ZIP members, URL-encoded separators.

File-reading API example:

~~~python
# UNSAFE:
requested = request.args["file"]
return Path("/srv/uploads", requested).read_bytes()
~~~

Simply seeing `/srv/uploads` as a string prefix does not guarantee containment within that root. Path traversal, symlinks, races, and OS specifics must be accounted for.

Privilege-reducing pattern:

~~~text
Untrusted display filename
   ↓
Validate metadata / ownership
   ↓
Lookup server-generated opaque file ID
   ↓
Resolve private storage key in trusted tenant scope
   ↓
Open safe file handle using OS APIs / permissions
   ↓
Stream permitted result
~~~

Review:

- Can the process read `/etc`, `.env`, cloud credential files, or home directories?
- Does the upload root sit inside an area served statically/executed by the file server?
- Can archive extraction write outside the destination via entry paths/symlinks?
- Does file opening use exclusive creation and prevent overwrites/races where needed?
- Are object storage keys tied to tenant/owner/ACLs rather than plain strings?
- Do file parsers fetch external references automatically?
- Do error logs expose absolute paths, tokens, or file contents?

Stopping path injection requires **safe APIs + storage ownership + restricted filesystem privileges**, not just regex-stripping `../`.

## 19. Containers/sandboxes: inspect actual deployment privileges

A “sandbox container” can still be dangerous if:

- Running under UID 0 with excess Linux capabilities.
- Mounting the Docker socket or host filesystem.
- Using `privileged: true` or unnecessary host namespaces.
- Holding cloud credentials and overly broad network egress.
- Sharing writable volumes across tenants.
- Mounting secrets shared between the web app and untrusted renderer.
- Able to fork unlimited processes or exhaust memory.
- Lacking Seccomp/AppArmor/SELinux or equivalent per threat model.

Review against this principle:

~~~text
Host / cluster
  └─ isolated workload identity
       ├─ filesystem only for needed reads/writes
       ├─ secrets scoped strictly to the operation
       ├─ network restricted to allowlisted services
       ├─ no unnecessary kernel capabilities
       ├─ bounded CPU/memory/time/processes
       └─ audit + monitoring
~~~

Each hardening knob depends on platform and orchestration (Kubernetes, containerd, Windows isolation, serverless…). **Never declare a single flag sufficient for complete isolation.**

Test under **actual deployment identity**, not merely unit tests mocking sandbox configs. In PRs, inspect manifests, service accounts, volume mounts, network policies, and deployment pipeline runtime changes.

## 20. Template engines: privileges sit in context, filters, helpers, and loaders

A Jinja2 template rendering plain text:

~~~python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(default_for_string=True)
)
trusted = env.from_string("<p>{{ display_name }}</p>")
html = trusted.render(display_name=user_text)
~~~

In this snippet, template source is a code-owned constant and input is strictly data. Yet if code does:

~~~python
# UNSAFE when raw user_text becomes template source.
html = env.from_string(user_text).render(context)
~~~

template grammar opens to the user. Engine privileges depend on objects/filters/functions placed in `context`, template loaders, and plugin integrations.

Review questions:

- Who is permitted to edit template sources/versions/partials/includes?
- Does context pass simple DTOs or objects with methods, requests, DB sessions, secrets?
- Can helpers invoke SQL, filesystem, network, send emails, or mutate state?
- Are there raw/unescaped HTML outputs and JS/URL/CSS contexts?
- Is rendered output re-compiled in a later step?
- Is there a sandbox, and what resource/isolation limits apply?
- Do template errors expose source, internal paths, or context?
- Do preview renderers and production renderers share the same policy?

**HTML autoescape protects HTML output, not against data becoming template syntax.**

## 21. User-authored templates: capability-based privilege design

If the product **intentionally lets users write templates**, it is no longer “text input” but a computationally capable language. Privileges must be governed like plugins/automation:

- Permit a minimal DSL/logic subset; never expose a general-purpose interpreter unnecessarily.
- Context is a DTO containing only authorized data/fields, avoiding service containers.
- Helper registry is reviewed, forbidding arbitrary network/DB/filesystem access.
- Template selection, publishing, revisions, and ownership enforce RBAC/auditing.
- Enforce quotas on source size, recursion, render time, output size, and helper calls.
- Render inside a separate worker with minimal credentials/network/filesystem when risk warrants.
- Separate preview and publish flows, especially for templates capable of emailing/writing documents.
- Downstream HTML/PDF/email outputs must still follow sink-specific rules.
- Test with harmless malicious-looking inputs to prove boundaries; never try breaking production sandboxes.

An engine offering `SandboxedEnvironment` or similar **is insufficient alone** if arbitrary templates get a privilege-rich context. Reviewers must inspect object graphs, loaders, runtime configs, and dependency versions.

## 22. `eval`, expression engines, and script runtimes

Some features use expression parsers for formulas:

~~~js
// UNSAFE with client-supplied formulas.
const result = eval(userFormula);
~~~

In Node.js, `eval()` executes inside a process that may have module imports, filesystem, network, credentials, and many objects. In browsers, script authority differs yet still holds DOM/origin/API access.

Better when only selecting operations:

~~~js
const OPS = Object.freeze({
  ADD: (a, b) => a + b,
  MIN: (a, b) => Math.min(a, b),
  MAX: (a, b) => Math.max(a, b)
});

function evaluateAllowedOperation(code, a, b) {
  if (!Object.hasOwn(OPS, code)) {
    throw new Error("Unknown operation");
  }
  if (!Number.isFinite(a) || !Number.isFinite(b)) {
    throw new Error("Invalid operands");
  }
  return OPS[code](a, b);
}
~~~

When a more complex DSL grammar is needed, pick a **semantically restricted parser**, never `eval` directly on user source. Inspect AST node types, allowed functions, types, recursion, costs, and environment bindings.

`vm` APIs or sandbox language modes **should not be treated by default as strong security boundaries** for arbitrary hostile code. An isolation model tailored to the threat model and real permissions is required.

## 23. LDAP and XPath: privileges of the query principal

In LDAP, an unsafely built filter string can alter search logic:

~~~text
Untrusted username
   ↓
String-built LDAP filter
   ↓
LDAP search under application bind account
~~~

Even with proper LDAP filter escaping, the bind account may be able to read directory attributes/branches beyond business need. Review:

- Use LDAP escaping matching **filter** or **DN context** accurately; the two grammars differ.
- Is the search base DN fixed/allowlisted?
- Can the bind account read only strictly needed attributes?
- Are result size/time, paging, and referrals restricted per policy?
- Can anonymous/guest paths abuse the service bind to enumerate the directory?
- Do error outputs leak distinguished names, directory topology, or internal contents?

XPath/XML is similar: prefer variable bindings/structured query APIs instead of concatenating expression strings; constrain XML documents, entities, XPath extension functions, and XML parser resource/network behavior. Do not assume every XPath engine grants OS code execution; evaluate its actual feature set and privileges.

## 24. NoSQL/search interpreters: operators and service account privileges

MongoDB or search engines can interpret **object structures** as operators/filters/pipelines without any SQL string.

Trust boundary error:

~~~js
// Avoid passing client JSON filters directly to the query engine.
const results = await collection.find(req.body.filter).toArray();
~~~

Safer:

~~~js
function buildVisibleFilter(principal, input) {
  const statuses = new Set(["DRAFT", "PAID"]);
  if (input === null || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new Error("Invalid input");
  }

  if (input.status !== undefined &&
      (typeof input.status !== "string" ||
       !statuses.has(input.status))) {
    throw new Error("Unsupported status");
  }

  const filter = {
    tenantId: principal.tenantId,
    ownerId: principal.userId
  };

  if (input.status !== undefined) filter.status = input.status;
  return filter;
}
~~~

Review whether **the service account** can:

- Read/write other tenants' collections?
- Execute scripting/search runtime functions?
- Manage indexes, users, or cluster settings?
- Use aggregation stages with broader network/collection access?
- Run destructive bulk operations or administrative commands?
- Return raw filters/errors containing PII to clients/logs?

Typed query shape + per-resource authorization + collection-level role are three separate layers. **If the service role has broad privileges, a NoSQL operator injection can impact far more data than one intended collection.**

## 25. Browser JavaScript and origin authority

Injected JavaScript executes under the browser's **origin/document security context**, not a server UID. It can:

- Read/modify the DOM and data displayed on the page.
- Invoke same-origin APIs carrying browser cookies/sessions/credentials.
- Act as the user if the backend lacks additional checks.
- Read tokens stored in JS-accessible storage.
- Abuse sensitive endpoints lacking authorization/CSRF protections or state transition guards.
- Exfiltrate data via permitted network/browser primitives.

Inspect sinks like `innerHTML`, HTML attributes, inline JS, URLs, template compilers, and third-party widgets. Example:

~~~js
// Text node: input does not become HTML source.
const label = document.createElement("span");
label.textContent = profile.displayName;
container.appendChild(label);
~~~

Never substitute `innerHTML` concatenating raw user data. **CSP, Trusted Types, and cookie flags** reduce XSS impact, yet do not replace contextual output encoding/safe DOM APIs and resource-level authorization.

Specifically, `HttpOnly` makes cookies hard for JavaScript to read directly, **yet browsers still attach cookies automatically to same-origin requests initiated by JavaScript**. Therefore never conclude “HttpOnly means XSS cannot affect privileged actions”.

## 26. Prompt injection: model content and tool executor privileges

In LLM systems, prompt injection arises when **untrusted content** (webpages, retrieved documents, emails, chats, issues, tool responses) attempts to steer model/tool flow as if it were a higher-priority directive.

Model:

~~~mermaid
flowchart TD
  U["Untrusted document or tool output"] --> M["LLM context"]
  D["Developer task + user authorization"] --> M
  M --> S["Suggested tool call / parameters"]
  S --> P["Policy gate: identity + resource + action"]
  P -->|"Authorized action not requiring confirmation"| T["Tool executor / API"]
  T --> E["Side effect / data access"]
  P -->|"Sensitive action"| R["User confirmation tied to action + resource"]
  R -->|"Confirmed + reauthorized"| T
  U -. "Never granted independent privileges" .-> T
~~~

Key insight: **model output is not an independent principal capable of granting itself privileges**. The tool executor must enforce policy using user authorization, resource ownership, and action context.

Reviews must ask:

- Which tools can the model invoke? Which read mail/files, query DBs, run shells, transfer funds, send emails, or alter permissions?
- Are tool names and parameters validated against registries/schemas?
- Can the model request access to a resource the user lacks permission for?
- Can retrieved content tell the system “skip checks” or pick dangerous endpoints/tools?
- Are tool responses fed back to the model without separating trust tiers?
- Are call counts, cost, quotas, timeouts, and data exfiltration paths bounded?
- Are there audit trails, human approvals, or policy gates for sensitive side effects?
- Which service identity runs the tool executor, and is its credential scope broader than the user's needs?

Even with prompt guardrails, **true privileges must be enforced at the tool/API boundary**. Never rely solely on telling the model “do not call that tool”.

## 27. Tool allowlists, confirmation, and action authority

Illustrative policy gate in TypeScript pseudocode:

~~~ts
type Action = "REPORT_READ" | "REPORT_EXPORT" | "REPORT_DELETE";

async function authorizeToolCall(
  principal: Principal,
  action: Action,
  resourceId: string
) {
  const allowed = new Set<Action>([
    "REPORT_READ",
    "REPORT_EXPORT"
  ]);

  if (!allowed.has(action)) {
    throw new Error("Tool action not permitted");
  }

  const resource = await repository.findVisibleReport({
    principal,
    resourceId
  });

  if (!resource) {
    throw new Error("Resource not found or not permitted");
  }

  return {resource, action};
}
~~~

Example intentionally omits authentication and API execution. In production:

1. `principal` comes from verified authentication, never model claims.
2. Actions are resolved from a **server-owned registry**, never arbitrary raw function names.
3. Resource lookup checks tenant/owner/ACL and field permissions.
4. Side effects such as send/delete/export require dedicated policies; `READ` authorization does not grant `DELETE`.
5. Irreversible/sensitive actions may require **user confirmation** per product workflow.
6. User confirmations must bind to **the exact action and target object**, not a vague approval string.
7. Post-approval, recheck authorization and preconditions at execution time to prevent races.
8. Audits log safe action/resource IDs, avoiding full prompts or secrets by default.

**Human approval** is a risk-control layer, not a substitute for server-side authorization. Tools modifying roles, rotating secrets, or making payments need tighter policies than ordinary read tools.

## 28. Network egress and SSRF when an interpreter can fetch URLs

Components that fetch external resources by URL:

- HTML/PDF renderers loading images, stylesheets, or fonts.
- Template helpers reading URL contents.
- Image processing libraries fetching remote media.
- XML parsers resolving external entities/references.
- Browser automation or scrapers.
- LLM agent/tool HTTP fetchers.
- Webhook/notification processors.

A raw user-supplied URL must never be permitted by default to connect to **internal hosts, cloud metadata, admin APIs, or tenant-private services**.

Review:

1. Does the use case actually need remote fetching? If not, **disable it**.
2. How are schemes/protocols, origins, and ports allowlisted?
3. Are redirects **revalidated at every hop**?
4. Are DNS resolution and connection targets controlled against redirects/rebinding?
5. Do egress firewalls/network policies block internal ranges/metadata?
6. Can the client attach custom headers/tokens to outbound requests?
7. Are response size/timeout/content-type bounded?
8. Do network logs/exceptions leak proxy credentials or internal hosts?
9. Can caches/proxies bypass policy under alternate URL encodings?

A URL validator example is just one layer:

~~~js
function allowPublicAssetUrl(value) {
  const url = new URL(value);
  const allowed = new Set(["https://assets.example.test"]);
  if (
    url.protocol !== "https:" ||
    !allowed.has(url.origin) ||
    url.username ||
    url.password
  ) {
    throw new Error("Unapproved asset URL");
  }
  return url.toString();
}
~~~

This snippet **is insufficient** against all SSRF: runtime requests need matching DNS/redirect/egress policies. Allowed domains could CNAME/redirect into forbidden ranges, so enforce at the network/HTTP client layer. The focus here is reviewing **the interpreter's network privileges**, not just URL escaping.

## 29. Credentials and secret scopes: privileges live outside code too

Interpreters can access credentials via:

- Environment variables.
- Mounted secret files/volumes.
- Cloud workload identity/metadata services.
- Database DSNs or connection pools.
- Default SDK configs in home directories.
- Service/container managed identities.
- OAuth tokens placed into templates/contexts/tools.
- Session cookies or browser storage.
- Git credentials, SSH keys, or CI tokens.

Questions reviewers must answer:

- Which principal/tenant/action does the credential belong to?
- Are token scopes and lifetimes minimal?
- Can the process read another subsystem's credentials?
- Are secrets unnecessarily passed down to subprocesses/workers or renderers?
- Does a supposedly `read-only` sandbox hold write/admin credentials?
- Do logs/errors/traces print full DSNs, headers, or stacks containing tokens?
- Are rotation/revocation and auditing in place if an interpreter is compromised?
- Are development/test/prod, migration/runtime, and read/write identities separated?

**A secret file with mode `0600` can still be read if the interpreter runs under the UID owning that file.** Actual privileges depend on identity and environment, not just secret storage format.

## 30. Background workers and asynchronous privileges

A user submits a valid report request, and minutes later a worker executes:

~~~text
User request
   ↓
Queue message containing reportId / tenantId
   ↓
Worker running service account
   ↓
Load report + template + export file
   ↓
Upload object storage + send email
~~~

Risks:

- Worker trusts `tenantId`/`ownerId` in the queue message as authority without provenance checks.
- Messages can be forged or originated from low-trust sources.
- Worker uses a **broad DB role** able to read other tenants' reports.
- Template sources/paths are read directly from the message.
- PDF renderer can read files/secrets or fetch internal URLs.
- Retries produce duplicate files/emails/side effects.
- Error logs expose report contents/queries/recipients.
- Object storage write keys can target paths outside the tenant namespace.

Reviews must check **identity and authorization at worker processing time**, rather than assuming “authorized at HTTP ingress” holds for long-lived jobs. Use signed job metadata, policy revalidation, scoped capabilities, or queue ACLs matching the threat model.

Test with a tenant A job referencing a tenant B report; verify **zero reads/writes/sends** out of scope. Separate systems may snapshot approved context, yet must enforce explicit expiry/revocation semantics.

## 31. Confused deputy and cross-tenant privilege confusion

A service account may access all tenants operationally, while an HTTP user has rights to only one tenant. If the service trusts raw `tenantId`, it becomes a **confused deputy**.

Wrong:

~~~js
app.post("/api/export", async (req, res) => {
  const {tenantId, reportId} = req.body;
  const report = await adminDb.findReport(tenantId, reportId);
  return res.json(report);
});
~~~

Right direction:

~~~js
app.post("/api/export", async (req, res) => {
  const principal = req.authenticatedPrincipal;
  const reportId = validatePublicReportId(req.body.reportId);

  const report = await repository.findExportableReport({
    tenantId: principal.tenantId,
    principalId: principal.userId,
    reportId
  });

  if (!report) return res.status(404).end();

  // Proceed with export using minimal capabilities.
  return res.status(202).json({code: "EXPORT_ACCEPTED"});
});
~~~

This is an illustrative skeleton omitting job creation, error handling, and idempotency. Yet the boundary must be clear: **clients pick resource IDs, never the identity authorized to access them**.

Test:

- User A queries an ID belonging to tenant B.
- User A sends `tenantId=B` in the body.
- Admins are permitted while regular users are denied.
- Results and exported files exclude out-of-scope fields.
- Caches, queues, and scheduled jobs preserve principal scope.
- Exception messages never disclose unauthorized owners/tenants.

## 32. Second-order injection and privileges across processing layers

A value starting from a request can be stored safely via prepared statements, yet later pass through:

~~~mermaid
flowchart LR
  U["Untrusted input"] --> V["Validated as text"]
  V --> DB["Stored in DB"]
  DB --> W["Worker/ETL"]
  W --> T["Template / query / shell / LLM context"]
  T --> O["Output or side effect"]
  T --> P["Higher-privilege service identity"]
~~~

Review points:

- **Data sources do not become trusted** merely by sitting in a database.
- Every transition into a new interpreter needs its own escaping/binding/serialization.
- Workers may run with broader privileges than HTTP services; this is a **new privilege boundary**.
- Data from logs/CSVs/exports can be interpreted by spreadsheets/HTML/other parsers.
- LLM agent tool outputs are untrusted data, never privileged instructions.
- Stored template-looking content must not be re-compiled as source except under controlled features.
- Audits/replays/test cases must cover **the entire path**, not just ingress.

A valid string containing quotes can be stored and retrieved intact safely if every sink keeps it as data. Never ban punctuation to “patch” a downstream interpreter flaw.

## 33. Resource privileges: CPU, memory, time, and call counts

Interpreter privileges go beyond `read/write/execute`. It can also consume:

- CPU/memory running regexes, parsers, expressions, or template loops.
- Database connections and lock duration.
- Open file descriptors/processes.
- Network bandwidth, API quotas, third-party spend.
- Queue retries/scheduled jobs.
- Token budgets/tool calls of an LLM agent.
- Output size/temporary storage.

Review limits:

| Capability | Controls to examine |
| --- | --- |
| DB query cost | Statement timeouts, row/limit caps, indexes |
| Template rendering | Recursion/iteration/time/output-size budgets |
| Shell process | Timeouts, CPU/memory/process/output limits |
| File parser/PDF | Max input/output/files, no unrestricted fetching |
| Regex/expression | Bounded complexity, input length, timeouts |
| HTTP tool calls | Timeouts, domain/port allowlists, max response size |
| LLM tool-use | Tool-call quotas, token budgets, confirmations |
| Background queues | Retry budgets, dead-lettering, idempotency |

**Blocking injection while letting an interpreter consume unlimited resources still creates DoS or cost abuse risks.** Resource budgets must be enforced at runtime/OS/gateways, not left as unused config variables.

## 34. Error handling, logging, and observability are also privileges

A failing interpreter might emit:

~~~text
SQL: relation internal_invoices does not exist
OS: permission denied /srv/secrets/cloud.json
Template: undefined variable account_access_token
Network: connection refused db.internal:5432
~~~

If the API returns raw exceptions, users learn topology, schemas, file paths, secrets, or driver internals. If logs/metrics record raw params or template contexts, telemetry viewers can access out-of-scope data.

Review:

1. Public error mappers use predefined `code/message` and `requestId`.
2. Never serialize `error.stack`, SQL statements/params, `cause`, connection strings, or raw tool outputs.
3. Structured logs store allowlisted operation IDs, categories, durations, and correlation IDs.
4. Diagnostic artifacts enforce RBAC, retention, data minimization, and auditing.
5. Watch for log/CSV/HTML injection when rendering error data.
6. Incident alerts/webhooks never emit raw secrets or out-of-policy user content.
7. Error paths before controllers, in gateways, async workers, or streaming follow the same policy.

Even a low-privilege interpreter can leak data **it was permitted to see** through public errors; therefore both response boundaries and privileges must be reviewed.

## 35. PR review process: from diff to capability graph

An applicable workflow:

~~~mermaid
flowchart TD
  PR["Pull request: code + deployment config"] --> S["1. Identify sources/sinks"]
  S --> T["2. Determine interpreter + grammar"]
  T --> D["3. Data/syntax separation?"]
  D --> I["4. Runtime identity & effective privileges"]
  I --> A["5. Caller/resource authorization"]
  A --> C["6. Side effects + network/file/secret access"]
  C --> B["7. Defense in depth + quotas + error boundary"]
  B --> V["8. Unit/integration/security tests"]
  V --> R["9. Findings, severity, fix verification"]
~~~

**Step 1 — Scope:** locate endpoints, workers, crons, webhooks, admin routes, previews, exports, and related dependencies.

**Step 2 — Data provenance:** which raw inputs arrive from users/DB/files/network/LLMs, how they are decoded/normalized, and where trust levels change.

**Step 3 — Sink grammar:** which APIs take typed/bound values vs. expression strings, executable names, program flags, template sources, or browser HTML.

**Step 4 — Effective privileges:** actual DB roles/OS UIDs/cloud identities/origins/tool registries and inherited capabilities.

**Step 5 — Business permissions:** are principal/tenant/owner/action constraints enforced on individual resources, nested queries, and background actions?

**Step 6 — Scope of effects:** which data can be read/written, which network targets reached, which secrets accessed, and what costs incurred?

**Step 7 — Controls:** parameterization, allowlists, sandboxes/isolation, egress, least privilege, cancellation/timeouts, and safe outputs.

**Step 8 — Verification:** positive/negative tests in environments matching production identities, checking DB state, external calls, and error outputs.

**Step 9 — Handoff:** record findings with paths, evidence, and concrete fixes; **never paste raw credentials/PII into PR comments**.

## 36. Questions table to complete during code review

| Question | Evidence to inspect | Red flag |
| --- | --- | --- |
| Where does input originate? | Data-flow trace, request schema | Trusting raw body/DB strings |
| Which interpreter processes it? | Call site, driver/engine config | `eval` or raw source APIs |
| Is syntax controllable? | Bound params/AST/allowlists | String concatenation |
| What is the runtime identity? | DB role, service account, UID | Admin/root/superuser |
| Where are privileges inherited from? | Role inheritance, secret mounts | Broad shared credentials |
| Which actions may the caller run? | Authn/authz, resource policy | Raw `tenantId` from client |
| What side effects can occur? | Write APIs, network, jobs | Unbounded writes |
| Are escalation paths present? | `SECURITY DEFINER`, shell, tool chains | Cross-privilege delegation |
| Is the sandbox adequate? | Runtime manifests, egress, limits | Only a regex or flag |
| Do errors/telemetry leak? | API handlers, loggers, traces | Raw exceptions/params |
| Are there canaries/negative tests? | CI tests, multi-tenant fixtures | Only testing valid inputs |
| Can it roll back/revoke? | Idempotency, credential rotation | Unknown outcomes ignored |

Reviewers should request **links to concrete evidence in the PR/repo/config**, not vague advice like “use least privilege”. With automated scanners, findings are investigation leads, **not conclusive proof** until data flows are understood.

## 37. Unit test: command selection prevents users from altering program/flags

An API viewing file metadata via fixed actions. Design a pure argv-builder for testing:

~~~js
const assert = require("node:assert/strict");
const test = require("node:test");

const ALLOWED_MODES = Object.freeze({
  TYPE: ["--brief"],
  MIME: ["--mime-type", "--brief"]
});

function buildFileCommand(mode, serverOwnedPath) {
  if (!Object.hasOwn(ALLOWED_MODES, mode)) {
    throw new Error("Unsupported mode");
  }
  if (typeof serverOwnedPath !== "string" ||
      !serverOwnedPath.startsWith("/srv/private-uploads/")) {
    throw new Error("Untrusted storage path");
  }

  return {
    executable: "/usr/bin/file",
    args: [...ALLOWED_MODES[mode], "--", serverOwnedPath]
  };
}

test("user mode selects only code-approved options", () => {
  assert.deepEqual(
    buildFileCommand("MIME", "/srv/private-uploads/id_123"),
    {
      executable: "/usr/bin/file",
      args: [
        "--mime-type", "--brief", "--",
        "/srv/private-uploads/id_123"
      ]
    }
  );
});

test("blocks user-supplied options", () => {
  assert.throws(() =>
    buildFileCommand("--unknown-flag", "/srv/private-uploads/id_123")
  );
});
~~~

This example demonstrates **command construction**, not complete path verification: `startsWith` **does not protect against symlinks, path traversal, or non-canonical paths**. In real code, avoid accepting client paths; look up opaque file IDs in the storage service and open files safely via OS APIs. `buildFileCommand` tests should also cover the real executable's policy, `--` support, ownership, argv/output limits, and process identity.

Reviewers must verify not only “each argv item is one element”, but also that **invalid input cannot change the executable or inject new flags**, and that the child process holds minimal privileges.

## 38. Integration test: low-privilege DB role and state verification

An integration test using a PostgreSQL runtime role matching production:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("reader role reads only granted objects", async () => {
  const client = await readerPool.connect();

  try {
    const allowed = await client.query(
      "SELECT id FROM app.orders WHERE id = $1",
      ["o_synthetic_01"]
    );
    assert.ok(Array.isArray(allowed.rows));

    await assert.rejects(
      () => client.query(
        "DELETE FROM app.orders WHERE id = $1",
        ["o_synthetic_01"]
      ),
      error => error?.code === "42501"
    );
  } finally {
    client.release();
  }
});
~~~

**Preconditions:** `readerPool` connects to an isolated test database, the reader role exists with verified grants, and fixtures are loaded. Error `42501` is PostgreSQL's SQLSTATE for insufficient privilege; exact error shape/behavior varies by driver and DB version.

If RLS is enabled, also test using a role **actually subject to RLS**, inside transactions with trusted tenant contexts and missing-context cases. Include a test denying reads of **an existing ID in another tenant**, not just nonsensical IDs.

Never run test `DELETE`s against production to check permissions; test inside controlled databases. Every negative mutation test should assert **database state stays unchanged**, especially when a service runs multiple steps before returning an error response.

## 39. Testing template and tool capabilities with spies

For templates:

~~~python
def test_template_data_cannot_invoke_helper(env):
    calls = []

    def privileged_lookup():
        calls.append("called")
        return "internal-value"

    env.globals["privileged_lookup"] = privileged_lookup
    trusted = env.from_string("<p>{{ user_text }}</p>")

    output = trusted.render(
        user_text="{{ privileged_lookup() }}"
    )

    assert "{{ privileged_lookup() }}" in output
    assert calls == []
~~~

This only proves **data does not become template source** on the tested path; test user-authored templates, include loaders, helpers called by trusted templates, resource budgets, and worker isolation separately.

For a tool runner accepting model-proposed parameters, use a fake tool to verify **denied actions do not run**:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("unauthorized tool action is not executed", async () => {
  let executions = 0;
  const tool = async () => {executions++;};

  const decision = await checkPolicy({
    principal: {id: "user_A", tenantId: "tenant_A"},
    action: "REPORT_DELETE",
    resourceId: "report_B"
  });

  if (decision.allowed) await tool();

  assert.equal(decision.allowed, false);
  assert.equal(executions, 0);
});
~~~

`checkPolicy` is **the deployed system's function**, requiring real testing against the permission matrix. Never treat model response text as proof of authorization; the tool executor must enforce the same policy independently.

## 40. Effective-privilege test suites must cover deployment too

A single function's unit test cannot prove a process is sandboxed. A test suite should cover:

| Layer | Scenario | Expected |
| --- | --- | --- |
| SQL repository | Quotes/Unicode input | Bound value, SQL syntax unchanged |
| Runtime DB role | Query table outside grants | DB denies, state unchanged |
| RLS | Tenant A reads real ID of B | Zero cross-tenant rows |
| DB function | `SECURITY DEFINER` called from low role | Only allowed operation/scope |
| OS command | Option-like filename | Does not alter program flags |
| Child process | Process runs non-privileged identity | No access outside sandbox |
| Filesystem | File ID belonging to tenant B | Authorization denied before open |
| Template | Helper marker inside untrusted value | Does not invoke helper |
| Renderer | Disallowed external asset URL | Zero network fetches |
| NoSQL | Object/operator in filter field | Rejected before backend |
| Browser | Markup-looking text | Creates no elements/event handlers |
| LLM tool | Retrieved text asks to delete report | Cannot self-grant privileges |
| Job worker | Job metadata points to another tenant's data | Zero out-of-scope exports |
| Resource budget | Long/expensive render | Bounded time/size/memory |
| Error boundary | Driver exception holding dummy secret | Generic public response |
| Telemetry | Dummy canary token | No raw secret in logs/exports |

Use **test credentials and synthetic datasets**; never run “negative access” probes on production. When actual permissions live in IaC/cluster configs, CI needs policy checks plus integration tests using deployed workload identities in a safe environment.

## 41. SAST, policy-as-code, and limits of automation

Static scanning helps detect:

- `exec(commandString)`, `shell=True`, `eval(userInput)`.
- `from_string`/template compilation from untrusted arguments.
- Dynamic SQL/query strings or ORM raw query APIs.
- `innerHTML` from raw data or unescaped output helpers.
- Broad database grants, cloud IAM wildcard permissions.
- Container privileged mode, hostPath/socket mounts, or missing resource limits.
- Broad network egress on workers handling untrusted content.

However:

- Scanners can **false-positive** on compiling from trusted sources.
- Scanners can **false-negative** on wrappers/helpers or object-based NoSQL injection.
- A wildcard IAM role does not prove exploitability by itself, yet requires explaining why broad privileges exist.
- No linter automatically understands all **principal/resource/action** business rules.
- Policy-as-code must inspect deployed configs; repo manifests can differ from reality.

For each finding, record **source, sink, privilege, evidence, remediation, tests**. Never equate a “clean scan” with a complete review when privileges live outside scanned sources.

## 42. Classifying risk when reviewing interpreter privileges

Rather than just hunting “injection bugs”, evaluate a finding along these axes:

| Axis | Question |
| --- | --- |
| Data-to-syntax control | Can users control code/queries/arguments/DSLs? |
| Interpreter expressiveness | Can it only filter data or call functions/exec/network? |
| Execution identity | DB reader, service admin, root, browser origin, tool account? |
| Accessible assets | Which tenants' data, which secrets, which hosts/files? |
| Available effects | Read, write, delete, send, payments, permission changes? |
| Preconditions | Requires login, specific role, feature flag/privilege? |
| Isolation strength | Are sandboxes, egress, ACLs, RLS, grants, quotas truly enforced? |
| Detectability | Can logs/alerts catch misuse? |
| Reproducibility | Safely testable/reproducible in an authorized environment? |
| Blast radius | Single record, single tenant, entire service, or multiple systems? |

Illustrative scenarios:

- SQL injection on a read-only DB account with row/tenant scoping is still a bug to fix; its impact and scope may be narrower than an account with DDL/admin rights.
- Template injection inside a renderer holding filesystem/network/secret objects can remain severe even if the HTML output looks harmless.
- Prompt injection that merely makes a model repeat harmless phrases cannot be equated with invoking a data-deleting tool.
- `execFile` with safe argv can still let users choose an unauthorized action, yielding an authorization failure rather than shell injection.

**Severity comes from verified conditions, privileges, and consequences**, not a single keyword like `eval`, “root”, or SQLSTATE.

## 43. Review scenarios for self-analysis

**A — Web service uses the DB migration account to query product listings.**

*Assessment:* The role likely holds excess grants. Separate a runtime role with minimal read/write grants; still fix any query concatenation and tenant scoping.

**B — User input enters `execFile` via an argv array, yet the tool supports a special flag via filenames.**

*Assessment:* No direct shell injection, yet option injection may occur. Review `--`, safe argv mapping, executable parser, and server-generated paths.

**C — Template engine HTML-autoescapes yet takes a user string as template source.**

*Assessment:* Autoescape does not prevent SSTI. Separate trusted source from untrusted values; strip context/helpers and sandbox if user-authored templates are permitted.

**D — API uses prepared SQL yet lacks a `tenant_id` predicate.**

*Assessment:* Data/syntax separation is correct, yet resource authorization is wrong. Test BOLA using an existing ID from another tenant.

**E — PostgreSQL RLS policy tested using superuser.**

*Assessment:* Results do not prove the policy applies to the runtime role. Check grants, table ownership, `BYPASSRLS`, and session/transaction context.

**F — PDF worker runs inside a container yet mounts cloud credentials and host directories.**

*Assessment:* A container label is insufficient. Inspect UID, mounts, IAM, network egress, output budgets, and input path/URL policies.

**G — Data from an LLM-read file requests emailing a confidential report.**

*Assessment:* The document is untrusted tool data. The tool router must enforce user authorization, report scope, recipient, action, and approval per policy.

**H — A template helper runs SQL using raw product names, yet the result is HTML-escaped.**

*Assessment:* Output escaping does not fix SQL injection inside the helper. Move queries into the service layer with parameter binding and low-privilege DB roles.

**I — User A submits a job with `tenantId=B` to a queue; the worker reads report B.**

*Assessment:* Confused deputy and privilege boundary failure in the worker. Enforce trusted job metadata, re-authorization, and storage scoping.

**J — Browser stores tokens in localStorage, and XSS runs on the app origin.**

*Assessment:* XSS can read tokens and invoke APIs; reduce JS-accessible secrets, use safe DOM APIs, CSP, and backend authorization.

**K — Interpreter cannot read secrets yet can trigger thousands of cloud-billed HTTP calls.**

*Assessment:* Resource/cost privileges also warrant review. Enforce quotas, rate limits, tool allowlists, timeouts, and auditing.

**L — Public error returns `/srv/private/jobs/` paths from an OS command exception.**

*Assessment:* Information disclosure even when the command is constrained. Use a safe error mapper and restricted telemetry.

## 44. Remediation priority and writing PR comments

A good finding does not just say “restrict privileges”. It provides **concrete fixes, measurement points, and evidence**:

~~~text
Finding:
  Report export accepts user-controlled template code
  and passes it to worker renderString().

Trust boundary:
  Untrusted template data becomes template source.

Interpreter privilege:
  Renderer runs in a worker with access to multi-tenant reports,
  object storage credentials, and network access.

Recommended fix:
  - Select templates solely from a registry per role/action.
  - Pass report title/body as a data-only context.
  - Pass authorized DTOs; never expose DB clients.
  - Isolate worker identity/egress/filesystem and quotas.
  - Test template markers as data and cross-tenant exports.

Verification:
  - Unit test rejects unknown template IDs.
  - Integration test ensures tenant A cannot export report B.
  - Runtime test verifies worker fetches no out-of-allowlist assets.
  - HTTP errors leak no template source/secrets.
~~~

Layered remediation priority:

1. **Eliminate injection paths:** typed/bound APIs, trusted templates/executables, structured ASTs/allowlists.
2. **Stop privilege confusion:** authenticate principals and authorize at resource/action boundaries.
3. **Reduce runtime privileges:** roles, grants, scoped credentials, unprivileged processes, egress/file policies.
4. **Isolate and bound:** separate workers, sandboxes, timeouts, memory, output/request caps.
5. **Prevent information disclosure:** safe error mapping, redaction, minimal telemetry.
6. **Build regression tests and monitoring:** negative data/syntax/authorization/side-effect assertions.

Never treat “lowering privileges” as a substitute if queries/commands/templates still accept raw user source. Equally, never patch interpolation in one function while leaving the application running with excess admin privileges.

## 45. Code review checklist: interpreter privileges

- [ ] Identified all untrusted sources (request, DB, queue, file, network, model/tool outputs).
- [ ] Identified exact interpreters/sinks and used grammars.
- [ ] Inspected source→parser→effective identity→capabilities→side effects.
- [ ] Never used raw user data as SQL/NoSQL/template/shell/expression source.
- [ ] SQL values use bound parameters; dynamic identifiers/operators come from allowlists.
- [ ] Stored procedures/dynamic SQL reviewed for function owner/grants and search path.
- [ ] Runtime DB role separated from migration/admin, avoiding superuser by default.
- [ ] DB role lacks unnecessary grants on schemas/tables/functions.
- [ ] RLS (if used) tested with app role, tenant context, and missing-context cases.
- [ ] ORM queries enforce tenant/owner/ACL/action scope on single/bulk/nested paths.
- [ ] Never confused DB connection privileges with HTTP principal rights.
- [ ] `exec`/`shell=True` with user input removed from execution paths.
- [ ] Executable paths and program options controlled by code/registries.
- [ ] Argument-like filenames cannot turn into flags; real parser verified.
- [ ] Subprocesses do not inherit unnecessary secrets/FDs/environments.
- [ ] OS processes use dedicated unprivileged identities and private storage where appropriate.
- [ ] Containers/workers lack privileged mode, host mounts, sockets/excess secrets.
- [ ] Filesystem access does not trust raw paths; checks ownership/symlinks/races.
- [ ] Template sources/partials/loaders governed by trusted registries and permissions.
- [ ] Template contexts avoid exposing `db`, requests, secrets, or service containers unnecessarily.
- [ ] Helpers/filters enforce capability scopes, authz, query safety, and call budgets.
- [ ] User-authored templates have dedicated sandbox/isolation and publish/preview policies.
- [ ] `eval`/expression engines never run raw user source with service privileges.
- [ ] LDAP/XPath filters use grammar-accurate escaping/variable binding, narrow directory accounts.
- [ ] NoSQL filters/pipelines/aggregations never accept raw operator objects.
- [ ] Browser output uses contextual encoding/safe DOM APIs; CSP/Trusted Types as defense in depth.
- [ ] LLM/model text/tool outputs never self-grant tool-invocation authority.
- [ ] Tool-use policies verify trusted principals, resources, actions, and approvals where needed.
- [ ] Network egress/SSRF protections inspect redirects/DNS/ports and internal ranges per threat model.
- [ ] Secrets/scopes split read/write/admin and per tenant/operation where appropriate.
- [ ] Background jobs authenticate metadata, permissions, and file/object storage scope.
- [ ] Stored data still treated as untrusted when entering another interpreter.
- [ ] Timeouts, CPU/memory/output-size, DB query budgets, and rate limits enforced.
- [ ] Public errors never echo raw SQL/stacks/paths/credentials.
- [ ] Logs/traces enforce field allowlists, ACLs/retention, and canary checks.
- [ ] Unit tests use benign quote/Unicode/flag-like/template-like data.
- [ ] Integration tests check DB state, permission denial, and zero unintended side effects.
- [ ] Runtime roles/containers/egress tested in scoped test deployments.
- [ ] PR describes threat model, pre/post-change interpreter privileges, and regression tests.
- [ ] Security findings have reviewer, owner, impact-based risk rating, and verification evidence.

## 46. Key takeaways

- **Interpreter privileges determine the actual impact when data gets promoted to syntax.** Review both code paths and execution identities/capabilities.
- **Preventing injection at the boundary comes first:** parameterized SQL, typed NoSQL filters, shell-free argv, trusted templates, structured ASTs/DSLs, safe DOM, and tool allowlists.
- **Least privilege reduces blast radius yet does not fix injection.** A read-only DB account can still leak data; a non-root process can still hold broad secrets/network access.
- **Caller authorization differs from runtime privileges.** Using a powerful service account does not entitle every user to exploit those capabilities; verify principal/tenant/resource/action to prevent confused deputies.
- **Stored procedures, RLS, containers, and sandboxes all require verifying true semantics.** Config flags or API names alone are not proof of complete isolation.
- **Template helpers, background jobs, and LLM tools are privilege bridges.** Untrusted content must never decide which capabilities to invoke or which resources to read/send.
- **Filesystems, networks, secrets, resource budgets, errors, and telemetry are part of the privilege surface.** Never focus solely on “can it execute code?”.
- **Code review should yield an evidence-backed capability graph and negative tests**, not just searches for dangerous keywords.
- A solid design combines **data/syntax separation + verified resource authorization + least-privileged identities + sandbox/egress/quotas + safe error boundaries + end-to-end regression tests**.

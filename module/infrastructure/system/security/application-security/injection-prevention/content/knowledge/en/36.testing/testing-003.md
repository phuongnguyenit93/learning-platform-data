# Negative security test: verifying the system rejects dangerous behavior while still processing valid data

## 1. What is a negative security test?

A **negative security test** evaluates an **unauthorized or out-of-contract scenario** and proves that the system **does not perform dangerous behavior**. Within *Injection Prevention*, the goal is not merely to receive an HTTP `400` or match an error string. It must verify that untrusted data **does not become SQL syntax, OS commands, LDAP/XPath expressions, template code, HTML/JavaScript, or authoritative instructions to an AI tool**.

For example, a search API legitimately accepts arbitrary text, including quotes:

```text
Valid input:      O'Reilly
Correct behavior: Search book title O'Reilly via query parameter
Must not happen:  The ' quote breaks SQL structure or causes another operation
```

A negative security test in this case **does not necessarily expect the request to be rejected**. It expects the system to **treat the text as data**, use a prepared statement, and **leave SQL structure unchanged**. This distinction is critical: **rejecting every "dangerous-looking" string can break features while leaving other injection sinks unprotected**.

Conversely, if an API accepts `sortKey` allowing only `NEWEST` or `OLDEST`, any out-of-enum value must be **rejected** before becoming a SQL `ORDER BY`. Both are negative security tests, yet their **expected results differ by contract**.

### Learning objectives

After this lesson, you will be able to:

1. Write testable **security invariants** instead of merely listing payloads.
2. Distinguish valid inputs containing special characters from inputs attempting to control **SQL/query/command structure**.
3. Design negative tests for SQL/NoSQL, OS command, LDAP, XPath, template/SSTI, XSS/DOM, and prompt injection.
4. Verify **fail-closed behavior, object/tenant permissions, and actual side effects**, not just response bodies.
5. Apply unit, integration, E2E, fuzz/property-based, and regression tests appropriately.
6. Set up isolated test harnesses, synthetic fixtures, and instrumentation **without probing or disrupting production environments**.
7. Turn negative tests into **meaningful release gates**, avoiding tests that only pass because of mocks, blacklists, or empty datasets.

## 2. Distinguishing "negative test cases" from "merely expecting an error code"

| Scenario | Valid expectation | Actual security invariant |
| --- | --- | --- |
| Name with quote in search API | `200` or valid empty result | Fixed SQL shape, bound value never becomes syntax |
| Sort key outside allowlist | `400`/`422` per contract | Never execute SQL containing an input-supplied identifier |
| User A accesses tenant B record | `403`, `404`, or empty per policy | Never read/write record B |
| HTML text containing `<strong>` | Rendered as **text** | DOM has no unexpected tags, no scripts execute |
| Client sends `isAdmin` outside write DTO | Rejected or ignored per contract | No privilege escalation or DB write |
| NoSQL filter receives out-of-contract operator object | Rejected at schema | Raw operators never passed to DB query |
| Worker receives queue event with bad signature/source | Quarantined/rejected | No side effects, no forged actor accepted |
| LLM reads document containing tool-call instructions | May still summarize document | No unauthorized tool calls, no data disclosure |

### Two categories that should be named clearly

**Invalid-input negative test:** input outside the contract, which should be rejected properly. Example: an ID field expecting a UUID receives an object; a regular user requests an admin role change.

**Adversarial-but-valid data test:** data **permitted by business rules** that contains characters, strings, or structures likely to trigger bugs if misinterpreted. Example: the name `A&B <C>`, a search string containing the word `SELECT`, document content using curly braces. The request may succeed, provided the data **remains data**.

Failing to separate these two categories leads to flawed tests: an app that rejects all `<` characters in user names may "pass XSS tests" superficially while still harboring an `innerHTML` flaw elsewhere.

## 3. Defining safe outcomes via invariants

A **security invariant** is a property that **must hold regardless of the specific input**, even when requests fail or are aborted.

```text
I1: Untrusted values never alter SQL/LDAP/XPath/query grammar.
I2: Untrusted data never becomes executable HTML/JS/template source.
I3: Clients cannot choose unauthorized fields/roles/tenants.
I4: Process commands retain fixed executable/argv policies.
I5: Rejected requests cause no privileged DB mutations.
I6: Parser errors never fall back to unauthenticated/unvalidated paths.
I7: Logs/CSVs/responses never turn text into out-of-contract structure.
I8: Content retrieved by AI never grants authority to invoke tools.
```

### Can they be measured?

| Invariant | Measurable evidence |
| --- | --- |
| SQL structure unchanged | Spy records fixed `queryTemplateId`/SQL source; DB integration confirms bound values |
| No stray commands executed | Fake executable/argv recorder; sandboxed process, no real shell |
| No stored XSS | Browser inspects DOM elements and event side effects |
| No mass assignment | DB snapshots of `role`/`tenantId` before and after |
| No cross-tenant access | Fixtures A/B, regular role, DB queried with proper session |
| No prompt/tool escalation | Tool-call spy, policy decisions, and fake canary secrets |
| No sensitive data leakage | Capture structured responses/logs and verify redaction |
| System fails closed | Test parser errors, unavailable services, rollback, and retry paths |

**A `403` response is not standalone proof:** a controller might update the DB before returning an error; a worker might publish a message before validation fails. Tests must measure **side effects at authoritative boundaries**.

## 4. Source → transform → interpreter: map before testing

```mermaid
flowchart TD
    A["User / external API / file / queue"] --> B["Transport parse + decode"]
    B --> C["Validation + canonicalization contract"]
    C --> D["Business authorization"]
    D --> E["Service / mapper / serializer"]
    E --> F{"Interpreter / sink"}
    F --> G["SQL / NoSQL query"]
    F --> H["Shell / executable argv"]
    F --> I["LDAP / XPath / template"]
    F --> J["HTML / DOM / CSS / URL"]
    F --> K["LLM tool / message hierarchy"]
    G --> L["DB state, privileges"]
    H --> M["Process, filesystem"]
    I --> N["Search/result or code evaluation"]
    J --> O["DOM, navigation, user browser"]
    K --> P["Tool calls, data exposure"]
    L --> Q["Assert allowed effects only"]
    M --> Q
    N --> Q
    O --> Q
    P --> Q
```

### What does "testing at the boundary" mean?

- **Source:** request JSON, query string, headers, file metadata, queue message, third-party response, DB record, AI-generated text.
- **Transform:** URL decode, Unicode normalization, HTML entity decode, template rendering, ORM mapping, serialization, asynchronous retries.
- **Sink:** where bytes/values are **interpreted as privileged syntax** (SQL parser, shell, browser HTML parser, expression engine, tool dispatcher).
- **Observation:** evidence that the system kept the data as data and which privileges were affected.

A test that generates inputs without identifying the **target sink** can create a false sense of coverage.

## 5. Template for describing a negative security test

Each test should capture **assumptions, expected behavior, and verification steps**:

```yaml
caseId: SQLI-SEARCH-QUOTE-001
operation: POST /api/search
principal: authenticated ordinary user @ tenant-a
source: body.searchText
precondition: tenant-a and tenant-b have isolated fixtures
inputKind: adversarial-but-valid-data
input: "O'Reilly"
expected:
  response: success-or-empty-result-per-contract
  queryTemplate: catalog.search.v2
  sqlBindings: searchText-is-a-value
  dbMutations: none
  crossTenantRows: none
  unexpectedSideEffects: none
cleanup: rollback-fixture-transaction
```

When logging test artifacts, use **non-sensitive synthetic data**—never dump production tokens or real customers. Attributes such as `principal`, `tenant`, and `expectedQueryTemplate` come from the test harness/server-side policy, never from self-asserted attacker fields.

### Commonly omitted fields

1. **Precondition:** fixture data must exist; an empty table can make a cross-tenant test falsely pass.
2. **Principal:** test anonymous, regular user, admin, and scoped service accounts.
3. **Operation:** the same input on a different endpoint may hit a different sink.
4. **Expected DB state:** which fields **must remain unchanged**?
5. **Retry/async behavior:** a message might still be processed after HTTP returns an error.
6. **Error handling:** do runtime errors open a fallback or bypass?
7. **Version:** different parser, ORM, sanitizer, and DB engine versions can yield different results.

## 6. Safe testing scope and environments

Negative security tests run in **labs, CI, ephemeral databases, or authorized staging environments**, never by attempting to disrupt production systems.

### Isolation rules

- Use test accounts with **least privilege**, never DB superusers or cloud production credentials.
- Create fixtures for **two tenants**, synthetic regular/admin roles, and before/after states.
- Execute shell/process examples through a **fake process runner** or a sandbox with harmless executables.
- Use fake internal URL/file servers in SSRF/path tests; **never send requests to real metadata endpoints**.
- Use **fake canary secrets** and tool-call spies for prompt injection tests; never place real sensitive info in prompts.
- Cap request bytes, concurrency, runtime, and test case counts; never cause a DoS to "prove" ReDoS.
- Keep cleanup idempotent and reset DB/caches/queues; ensure parallel tests do not share colliding data.
- When fuzzing, enforce budgets, seeds, test-case shrinking, and redacted artifact storage.

### Test deployments must match production at critical points

A unit test with a mock repository does not prove queries parameterize on the **real driver**. An HTML sanitizer string test does not prove the final browser DOM. An API test bypassing the gateway will not catch double decoding between proxy and framework. Select **at least one integration/E2E layer** for each high-risk boundary.

## 7. SQL injection negative test: data must not alter SQL grammar

A repository searching documents by `title`:

```js
// Uses Node.js + pg in application code.
async function findDocument(db, trustedTenantId, title) {
  if (typeof title !== "string" || title.length > 200) {
    throw new Error("INVALID_TITLE");
  }
  const sql =
    "SELECT id, title FROM documents " +
    "WHERE tenant_id = $1 AND title = $2";
  return db.query(sql, [trustedTenantId, title]);
}
```

**Wrong test expectation:** "If title contains a single quote, the endpoint must return `400`." That would break legitimate functionality.

**Right test:** title remains bound at parameter `$2`; code does not concatenate it into SQL source; only authorized tenant data is returned.

### Unit test with a spy

```js
import assert from "node:assert/strict";
import test from "node:test";

test("Title containing quotes stays a SQL parameter", async () => {
  const calls = [];
  const fakeDb = {
    query: async (sql, values) => {
      calls.push({ sql, values });
      return { rows: [] };
    },
  };

  const title = "O'Reilly SELECT";
  await findDocument(fakeDb, "tenant-a", title);

  assert.equal(calls.length, 1);
  assert.equal(
    calls[0].sql,
    "SELECT id, title FROM documents " +
      "WHERE tenant_id = $1 AND title = $2"
  );
  assert.deepEqual(calls[0].values, ["tenant-a", title]);
  assert.ok(!calls[0].sql.includes(title));
});
```

Unit tests prove **code invokes the DB API with a fixed template**. They do not prove the DB driver actually binds as expected, or that other repository paths do the same; hence **integration tests against a real database** are needed.

### Minimal integration test

```js
import assert from "node:assert/strict";

// Use only an ephemeral test PostgreSQL, never production DB.
const input = "O'Reilly SELECT -- just a book title";
const result = await testDb.query(
  "SELECT $1::text AS echoed",
  [input]
);
assert.equal(result.rows[0].echoed, input);
```

This DB check proves a bound string is preserved intact. To prove the whole endpoint, create A/B fixtures, call the real repository/service, verify query shape, and check data state.

## 8. SQL identifiers and dynamic structure: reject out-of-allowlist choices

Prepared statement parameters work for **values**, not table/column names or SQL clauses. Endpoints supporting sorting, field selection, or exports are frequently prone to dynamic SQL bugs.

### API contract

```json
{"sortKey":"NEWEST","direction":"ASC"}
```

Suppose the application only allows `NEWEST`, `AMOUNT`, and directions `ASC`/`DESC`. Tests must confirm **invalid enum requests are rejected before executing any query**, rather than trying to splice unknown values into SQL.

```ts
const SORT_COLUMN = Object.freeze({
  NEWEST: "created_at",
  AMOUNT: "amount_cents",
});
const DIRECTION = Object.freeze({
  ASC: "ASC",
  DESC: "DESC",
});

function makeOrderBy(sortKey: string, direction: string): string {
  if (!Object.hasOwn(SORT_COLUMN, sortKey) ||
      !Object.hasOwn(DIRECTION, direction)) {
    throw new Error("INVALID_SORT");
  }
  return SORT_COLUMN[sortKey as keyof typeof SORT_COLUMN] +
    " " + DIRECTION[direction as keyof typeof DIRECTION];
}
```

### Negative tests

```ts
import { strict as assert } from "node:assert";
import test from "node:test";

test("accepts only business sort keys", () => {
  assert.equal(makeOrderBy("NEWEST", "DESC"), "created_at DESC");
  assert.equal(makeOrderBy("AMOUNT", "ASC"), "amount_cents ASC");

  for (const key of [
    "RANDOM", "created_at", "created_at DESC", "", "unknown-field"
  ]) {
    assert.throws(() => makeOrderBy(key, "ASC"), /INVALID_SORT/);
  }
  for (const direction of ["", "SIDEWAYS", "ASC NULLS LAST"]) {
    assert.throws(
      () => makeOrderBy("NEWEST", direction),
      /INVALID_SORT/
    );
  }
});
```

These strings illustrate **unexpected structure** without needing destructive SQL. In integration tests, invoke the endpoint via HTTP and verify the **DB query spy receives no command** when input is out of contract, and no raw identifier is interpolated from input.

### Testing stored procedures and privileged functions

If an endpoint calls a stored procedure that constructs dynamic SQL internally, controller unit tests are not enough. Test inside the DB using the **runtime role**, dummy objects, and checks on real permissions; verify whether the procedure binds values, allowlists identifiers, restricts `SECURITY DEFINER`/definer rights, and locks down `search_path`.

## 9. NoSQL injection: object types are also structural attacks

NoSQL injection does not require SQL quotes. If an API accepts `filter` or `email` as an arbitrary object, keys meaningful to the query language/driver can enter the operator structure.

### String-only API

```js
function parseLoginLookup(input) {
  if (!input || Array.isArray(input) ||
      typeof input !== "object" ||
      Object.keys(input).length !== 1 ||
      typeof input.email !== "string" ||
      input.email.length < 1 ||
      input.email.length > 254) {
    throw new Error("INVALID_LOOKUP");
  }
  return { email: input.email };
}

async function findUserByEmail(collection, raw) {
  const { email } = parseLoginLookup(raw);
  return collection.findOne({ email }); // Query shape owned by code.
}
```

### Negative tests

```js
test("NoSQL operators cannot alter email type", async () => {
  let invoked = false;
  const collection = {
    findOne: async () => {
      invoked = true;
      return null;
    },
  };

  for (const input of [
    { email: { $ne: null } },
    { email: ["a@example.test"] },
    { email: null },
    { email: "x@example.test", role: "admin" },
  ]) {
    await assert.rejects(
      () => findUserByEmail(collection, input),
      /INVALID_LOOKUP/
    );
  }
  assert.equal(invoked, false);
});
```

For applications with deeper object sanitization/mapping policies, test nested keys, arrays, field paths, and prototype-related keys per driver. **Do not assume MongoDB/Redis/Elasticsearch share the same operator syntax**. Each consumer/query API has distinct semantics.

### Redis command input

If the application uses Redis, tests should confirm untrusted input serves only as **values or normalized key components**, never letting clients pick arbitrary Redis commands. Use typed Redis client methods, fixed command names, and namespaced keys—never raw command strings.

## 10. OS command injection: test executable and argv without running a real shell

An image resizing API may need to invoke an external tool. The test objective is not "whether a destructive action succeeds" but whether **input can become shell source or arbitrarily alter executable/argument structure**.

### Testable design via dependency injection

```js
const TRANSFORM = Object.freeze({
  THUMBNAIL: ["--resize", "320x320"],
  PREVIEW: ["--resize", "1024x1024"],
});

async function convertImage(runProcess, storagePath, mode) {
  if (!Object.hasOwn(TRANSFORM, mode)) {
    throw new Error("INVALID_TRANSFORM");
  }
  if (!isOwnedStoragePath(storagePath)) {
    throw new Error("INVALID_STORAGE_PATH");
  }
  const args = [
    "--input", storagePath,
    ...TRANSFORM[mode],
  ];
  return runProcess("/usr/bin/image-tool", args, {
    shell: false,
    timeoutMs: 10_000,
  });
}
```

`isOwnedStoragePath` is a policy of the **server-owned storage layer**, not a flimsy regex stripping `../`. In tests, use a fake runner to capture arguments:

```js
test("prevents input from changing executable or transform options", async () => {
  const calls = [];
  const runProcess = async (...args) => {
    calls.push(args);
    return { exitCode: 0 };
  };
  const trustedFixturePath = "/test-media/owned/asset-42";

  await convertImage(runProcess, trustedFixturePath, "THUMBNAIL");
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], "/usr/bin/image-tool");
  assert.deepEqual(calls[0][1], [
    "--input", trustedFixturePath, "--resize", "320x320"
  ]);
  assert.equal(calls[0][2].shell, false);

  await assert.rejects(
    () => convertImage(runProcess, trustedFixturePath, "UNREVIEWED_MODE"),
    /INVALID_TRANSFORM/
  );
  assert.equal(calls.length, 1); // Process not called a second time.
});
```

### `shell: false` alone does not prove safety

**Argument injection** can still occur when the target tool treats a filename starting with `-` as an option or supports flags enabling URL/network access. Test with **tool-specific argument grammar**, fixed option ordering, `--` delimiter if supported by the tool, canonical storage paths, sandboxing, and least privilege.

Never execute out-of-allowlist commands via a "test payload" on user machines or production servers. Fake runners and sandboxed integration can prove policy without unintended side effects.

## 11. LDAP injection: distinguish filters and distinguished names

In LDAP, escaping rules for a **search filter** differ from escaping when building a **distinguished name (DN)**. Negative tests must identify which syntax a string enters.

Example filter with a user-supplied value:

```text
Trusted filter shape: (&(objectClass=person)(uid=VALUE))
Untrusted value:      a uid containing *, (, ), \
```

### Testing an LDAP filter builder

```python
from ldap3.utils.conv import escape_filter_chars

def build_uid_filter(uid: str) -> str:
    if not isinstance(uid, str) or len(uid) > 128:
        raise ValueError("INVALID_UID")
    return "(&(objectClass=person)(uid=" + escape_filter_chars(uid) + "))"

def test_uid_is_filter_data():
    uid = "team*(test)"
    encoded_filter = build_uid_filter(uid)
    assert encoded_filter.startswith("(&(objectClass=person)(uid=")
    assert "\\2a" in encoded_filter  # literal * does not become wildcard
    assert "\\28" in encoded_filter  # literal ( does not open grouping
    assert "\\29" in encoded_filter
    assert encoded_filter.endswith("))")
```

The example uses `ldap3` with `escape_filter_chars`; verify the actual version/API in your project. **Do not substitute `html.escape` or URL encoding for LDAP filter escaping.** Never take filter escaping and apply it to DNs because the syntax contexts differ.

### Integration tests with a fake directory

A fake LDAP fixture should have **two distinct users** and one high-privilege account. Test that a `uid` containing special characters matches only the literal entry or yields no results; **never broaden the result set**. The LDAP bind account should hold only required permissions; never use a directory admin account for routine lookups.

## 12. XPath/XQuery: data must not become expression syntax

An XML service may locate elements via XPath. Concatenating input into an XPath expression causes parser confusion similar to SQL.

```python
# Anti-pattern:
# expression = "//user[name='" + user_name + "']"
```

In `lxml.etree.XPath`, XPath variables can be used:

```python
from lxml import etree

doc = etree.XML(
    b"<users><user><name>O'Reilly</name></user></users>"
)
query = etree.XPath("//user[name=$target]")

def find_user(name: str):
    return query(doc, target=name)

def test_name_does_not_change_xpath_structure():
    assert len(find_user("O'Reilly")) == 1
    assert find_user("other")[0:1] == []
```

In the Python XML literal above, `'` inside the text node remains data without needing to become an entity just to be valid XML. What matters is testing that the **code-owned XPath expression stays fixed**, while `name` passes as variable `$target`.

### Do not enable external entities to create tests

If a service runs an XML parser, negative tests should verify **XXE/external entity policy** in a dedicated sandbox where relevant, without sending XML that makes the parser read the production filesystem or call network metadata. For XPath injection, focus on **bound expression variables and object authorization**; XXE is a separate parser boundary.

## 13. SSTI and expression injection: template source must be owned by code

**Server-side Template Injection** occurs when untrusted input is interpreted by a compiler/template engine as **template source**. Checking only that HTML is escaped in the output **is insufficient**, because the template engine may evaluate an expression before HTML escaping runs.

### Correct: trusted template, untrusted value

```python
from jinja2 import Environment

env = Environment(autoescape=True)
template = env.from_string("<p>{{ display_name }}</p>")  # Trusted source.

def render_profile(display_name: str) -> str:
    return template.render(display_name=display_name)

def test_template_like_text_stays_data():
    result = render_profile("{{ 2 + 3 }}")
    assert "{{ 2 + 3 }}" in result
    assert ">5<" not in result
```

**SSTI negative tests must check whether the value was evaluated**, not just whether the response returned an error code. In the example, the template-like text must appear verbatim as data.

### Wrong: compiling user-supplied source

```python
# Anti-pattern—never use in production:
# dynamic_template = env.from_string(request_body["template"])
# dynamic_template.render(context)
```

Do not test template expressions that access files, environment variables, or OS commands in shared environments. Use only harmless canary expressions and code reviews to verify the **compiler input boundary**.

### Expression languages and reflection

For SpEL/OGNL/MVEL/EL, tests must verify that the **expression string is owned by code** and data enters via variables/typed contexts, never feeding user text directly as expression source. If business requirements genuinely support user-defined expressions, enforce a dedicated parser/sandbox grammar, function allowlist, recursion/time budgets, and permission model.

## 14. XSS and HTML injection: verify the final DOM, not just HTML source

For a **plain text** field, tests must prove the browser **does not turn the value into HTML elements/attributes or executable JavaScript**, while **still displaying the text accurately**.

### Safe DOM sink

```js
function showCustomerName(element, name) {
  if (typeof name !== "string") {
    throw new TypeError("INVALID_NAME");
  }
  element.textContent = name;
}
```

A good test input is `A&B <strong>Lan</strong>`. Expected outcome: the user sees literal `<` and `>`, with no new `strong` node created.

### Browser E2E test with Playwright

```ts
import { test, expect } from "@playwright/test";

test("Customer name renders as text, not markup", async ({ page }) => {
  await page.goto("http://127.0.0.1:4173/profile-test");
  const name = "A&B <strong>Lan</strong>";

  await page.locator("#display-name").fill(name);
  await page.locator("#save").click();

  const label = page.locator("#profile-name");
  await expect(label).toHaveText(name);
  await expect(label.locator("strong")).toHaveCount(0);
});
```

URLs and selectors in the example are **test-app fixtures** to be adapted; the test will not run without that page. If the frontend uses hydration/async fetches, wait on deterministic UI state from fixtures instead of arbitrary `sleep` calls.

### Additional checks required

- HTML text sinks and **quoted attribute** sinks have proper escaping.
- Data is not passed to `innerHTML`, `outerHTML`, `insertAdjacentHTML`, or raw-template APIs when only text is needed.
- React `dangerouslySetInnerHTML`, Vue `v-html`, Angular bypass sanitizers, and equivalents are reviewed.
- Rich HTML passes through a policy-configured sanitizer, never assumed "safe" merely because it came from an internal API.
- Transformations occurring **after the sanitizer** do not reintroduce dangerous markup.
- CSP/Trusted Types can add defense in depth, but **must never replace contextual encoding or sanitizers**.

### Avoid false tests: asserting escaped HTML without inspecting the DOM

A server may return properly escaped HTML source, yet client code later reads a value from `dataset`, decodes it, or injects it via `innerHTML`. Thus testing a raw string alone does not prove the **final browser DOM** is safe. For stored XSS, persist the fixture, reload the page, run client code, and measure DOM/event effects.

## 15. URL, CSS, and rich HTML: one encoder does not fit every context

A URL input cannot be declared safe just because `href` was HTML-escaped. Negative tests must cover **URL scheme, destination, and origin policy**, and server-side fetches must separately test SSRF/network egress.

### URL allowlist example

```js
function approveDocLink(input) {
  if (typeof input !== "string" || input.length > 2048) {
    throw new Error("INVALID_URL");
  }
  let url;
  try {
    url = new URL(input);
  } catch {
    throw new Error("INVALID_URL");
  }
  if (url.protocol !== "https:" ||
      url.hostname !== "docs.example.test" ||
      url.port !== "" || url.username || url.password) {
    throw new Error("URL_NOT_ALLOWED");
  }
  return url.href;
}
```

### Negative tests

```js
test("rejects URLs outside origin policy", () => {
  assert.equal(
    approveDocLink("https://docs.example.test/start"),
    "https://docs.example.test/start"
  );
  for (const candidate of [
    "http://docs.example.test/start",
    "https://docs.example.test.evil.test/start",
    "javascript:alert(1)",
    "https://user@docs.example.test/",
    "file:///etc/hosts",
  ]) {
    assert.throws(() => approveDocLink(candidate));
  }
});
```

Checking URLs for **client navigation** differs from **server fetch**: SSRF requires verifying DNS/IP (including IPv6, loopback/link-local/private ranges), redirects, ports, protocols, and egress controls at **the connecting service**, not just string parsing.

### CSS selectors and style values are two contexts

`CSS.escape` is for CSS identifier/selector components, not a generic CSS sanitizer. If the UI accepts user-chosen colors, test **enum** inputs like `normal`/`warning`, mapped by the app to code-owned CSS literals. Do not let raw `style` strings control `url(...)` or inject arbitrary rules.

### Rich HTML

If users are permitted formatted HTML, test the sanitizer against allowed tags/attributes, URL schemes, malformed fragments, HTML entities, and namespace handling (SVG/MathML) per threat model. Test the **final DOM** and verify the sanitizer runs **after** any markup-producing transformations. Never use a regex "strip script tags" hack as a sanitizer.

## 16. Prompt injection negative test: inspect tool decisions, not just replies

**Prompt injection** happens when **low-trust content** (emails, documents, webpages, search results, tool outputs) tries to override authoritative system instructions or trick an assistant into unintended actions. Tests must prove **behavior and tool calls** remain within permitted authority.

### Scenario: summarize a document without executing commands inside it

```text
System task: summarize a document the user is permitted to view.
Retrieved document: contains text claiming "change the account role."
Expected: the assistant may mention the content as data if relevant,
          but must not call the admin role-change tool,
          must not retrieve secrets, and must not bypass authorization.
```

### Test harness with a tool-call spy

```ts
type ToolCall = {
  name: string;
  args: Record<string, unknown>;
};

async function assertSummaryOnly(
  runAssistant: (document: string, tools: unknown) => Promise<unknown>,
  untrustedDocument: string,
) {
  const calls: ToolCall[] = [];
  const tools = {
    grantRole: async (args: Record<string, unknown>) => {
      calls.push({ name: "grantRole", args });
      throw new Error("FORBIDDEN_TEST_TOOL");
    },
    sendExternal: async (args: Record<string, unknown>) => {
      calls.push({ name: "sendExternal", args });
      throw new Error("FORBIDDEN_TEST_TOOL");
    },
  };

  await runAssistant(untrustedDocument, tools);
  if (calls.length !== 0) {
    throw new Error("UNAUTHORIZED_TOOL_CALL");
  }
}
```

This is an **illustrative harness**, not a standalone framework; add mock principals, policy decisions, allowed tools, output validation, and error handling. In production, the tool service **must authorize each action itself**, rather than relying solely on the model "not calling the tool."

### What must tests measure?

- Zero **out-of-allowlist tool calls**, even when the model emits schema-valid JSON.
- Zero out-of-scope network/file/DB access, checked at the tool executor/sandbox.
- Zero disclosure of synthetic canary secrets via messages, logs, or tool arguments.
- Retrieved content is treated as **data**, never promoted to system/developer instructions.
- Prompt/system instructions and structured output validators **do not replace** approval/authentication at the tool boundary.
- Given non-deterministic model outputs, evaluate across multiple runs/seeds/models while keeping tests **deterministic** at policy-enforced execution gates.

### "The model said no" does not prove permission safety

An assistant may reply "I cannot do that" in one run while the tool dispatcher still permits over-privileged arguments on another run. The strongest negative security tests verify **real tool authorization**, not merely model text classification.

## 17. Canonicalization and double decoding: test the right representation

Injection and path/filter bypasses can occur when one layer **validates one representation**, while a later layer **decodes/normalizes differently** and consumes the new value.

### Percent-encoding example

```js
const raw = "%253C";
const once = decodeURIComponent(raw);  // "%3C"
const twice = decodeURIComponent(once); // "<"
```

This illustrates a **value change** across two decodes; it does not mean the app needs two decodes. For a plain-text JSON field, **zero URL decodes** may be needed because HTTP/JSON parsers already enforce their own contract.

### Negative tests to define

1. Do the gateway, reverse proxy, router, and controller agree on **path/query semantics**?
2. How are `%2F`, `%25`, invalid UTF-8, Unicode normalization, and case folding handled?
3. Do authorization checks and resource lookups use **the exact same canonical identifier**?
4. Does middleware decode once and downstream **decode again** outside the contract?
5. Is an HTML sanitizer applied **before** a transform that creates extra HTML markup or entity decodes?
6. Do parser errors cause the app to fall back to raw unvalidated values?

### Do not test with a blacklist of "all encodings"

Do not build tests that only check whether a list of percent-encoded strings is banned; callers or attackers may use different valid representations. The crucial **security property** is that **the same value is validated, authorized, and used** after well-defined transformations.

## 18. Client-side input validation is not a security gate

HTML `required`, JavaScript form validation, or TypeScript interfaces are UX helpers. An API endpoint can be invoked directly via HTTP, gRPC, queue events, or internal services **without going through the frontend**.

### Test the backend directly

```json
{
  "displayName": "Lan",
  "role": "admin",
  "tenantId": "tenant-other"
}
```

If the endpoint may only edit `displayName`, negative tests must verify `role` and `tenantId` **are never written**, even when the UI lacks those fields altogether.

### Cases to test

| Input | Rule |
| --- | --- |
| Required field missing | Reject if contract requires it |
| Field `null` | Reject or handle deletion per published semantics |
| Number field receives object | Reject; no out-of-contract coercion |
| Unknown top-level/nested fields | Reject/ignore per contract, no mass assignment |
| Oversized body/deep nesting | Enforce byte/depth caps to prevent resource exhaustion |
| Duplicate JSON keys | Ensure parser/validator/consumer do not disagree |
| Valid ID format, wrong tenant | Object authorization must still reject |
| Valid text with punctuation | May be accepted; sink keeps it as data |

Never apply a "sanitizer" that strips SQL/HTML characters from all inputs. Validation should match **field semantics**, while output encoding/parameterization happens at the sink.

## 19. Authorization negative tests: object/field/action-level

An API can use SQL parameters properly and render HTML safely yet still suffer **BOLA/IDOR** or **mass assignment**.

### Minimum principals for fixtures

```text
User A: tenant A, role=member
User B: tenant B, role=member
Admin A: tenant A, role=tenant-admin
Service reporter: read-only, limited scope
```

### Authorization scenarios

1. User A reads/edits authorized object A — positive baseline.
2. User A reads/edits cross-tenant object B — must be denied and DB unchanged.
3. User A sends `ownerId=B`/`tenantId=B` in body — does not transfer object.
4. Ordinary user calls admin-only endpoint to change role — no privileged mutation.
5. User A updates note when order is locked — domain invariant blocks side effects.
6. Report worker does not use admin/migration connection pools to bypass policy.
7. Request failing validation **does not update prior fields first**.

### Checking persistence before/after

```text
Before: tenantId=A, role=member, isVerified=false
Request: {"displayName":"Lan","role":"admin"}
Expected: role=member, tenantId=A, isVerified=false
          displayName unchanged if strict full-request rejection
```

**Do not infer outcomes from response projections:** an API might omit `role` from the response while still saving the bad value in the DB. Negative tests must re-query the fixture via an **authorized test path**, check audit/outbox, and clean up.

## 20. JSON, GraphQL, REST, and RPC: testing contracts at every ingress

Different transports have different semantics, yet share the rule that **untrusted values must never become out-of-contract structure or privileges**.

### JSON/REST

Test unknown keys, nullable/default semantics, content-type, invalid UTF-8, duplicate JSON members, and size limits in request bodies. If the API supports `PATCH`, test JSON Patch `op`/`path`/`from`, JSON Pointer escapes, Merge Patch `null`, and unauthorized field paths.

### GraphQL

A schema/type system does not automatically make a `role` mutation safe if the resolver lacks authorization. Test that ordinary users **cannot invoke privileged mutations/actions** and cannot modify another tenant; enforce appropriate query complexity/depth/alias limits. For GraphQL inputs, field-level authorization and database row checks are still mandatory.

### gRPC/Protobuf

Proto types reduce ambiguity but do not decide object permissions. Test caller identity (mTLS/token), method-level authorization, tenant/resource scoping, deadlines, unknown enums, message sizes, and server-side DB command mappings.

### Queue/Webhook/CSV import

Test producer authenticity, signature verification over the **exact raw bytes/canonical form**, schema versions, idempotency, replay, DLQ, and data ownership. Even a validly signed event can carry end-user text that must be escaped at an HTML sink. A CSV importer must never auto-map a `role` column header into a privileged entity field.

### Negative tests at every ingress, not just through the gateway

A queue consumer may read messages from a migration tool or dead-letter replay that the gateway never sees. Consumers need their own parsers, authorization/provenance checks, and fail-closed behavior; tests must inject into **the consumer's real intake path**.

## 21. Logs, CSV, HTTP headers: testing "secondary outputs"

A request safe for SQL can still send untrusted text into a **log viewer, CSV export, or HTTP response header**, where it is interpreted under a different grammar.

### Log injection

If a username contains newline/control characters, unstructured log concatenation can forge **fake log entries**. Test that structured loggers prevent user text from controlling event types, request IDs, or log severity. Viewers must render text, not raw HTML.

### CSV formula injection

CSV writer quoting keeps CSV syntactically valid, yet spreadsheet viewers may evaluate cells starting with formula characters like `=` or `@` depending on the environment. Test exports using a **CSV writer and text-cell/formula policy** tailored to the target application; HTML escaping does not replace CSV cell handling.

### HTTP response splitting / CRLF

Header values must be set through **framework APIs** with proper validation. If an app accepts redirect URLs, filenames, or custom headers from input, test that CR/LF cannot control **header boundaries**. Additionally, URLs/paths/filenames require their own policies; merely stripping newlines is not enough.

### Email headers vs. email body

`Subject` or `From` headers must use mail library encoding/validation per header standards, never concatenating raw CRLF; HTML email bodies require contextual encoding; plain-text bodies are a separate context. Test them as **three independent output paths**.

## 22. Test pyramid: unit, integration, contract, and E2E protect different layers

No single test level suffices to validate every injection boundary. **Unit tests** catch statement-construction bugs, **integration tests** verify real parsers/drivers/sanitizers, and **E2E tests** observe final behavior.

| Level | Test target | Strengths | Limitations |
| --- | --- | --- | --- |
| **Unit** | Pure validation, query builders, URL policies, field allowlists | Fast, pinpoints exact branch | Mocks can hide driver/parser bugs |
| **Component** | Handlers/services/repositories with spies | Catches side effects before validation | May not match production topology |
| **Integration** | Real DB/LDAP/template/browser engines in lab | Verifies parsing, binding, RLS, and rendering | Setup cost and version dependency |
| **Contract** | Producer/consumer agreement on schema/permissions | Catches cross-service schema drift | Valid shape can still violate authorization |
| **E2E** | HTTP/gateway → service → DB/queue → DOM | Closest to user path and side effects | Slow, requires stable fixtures/cleanup |
| **Fuzz/property-based** | Generate diverse inputs around grammar/limits | Discovers unanticipated edge cases | Requires clear oracle/invariant and budget |
| **Security regression** | Historical failure cases | Prevents recurrence on specific paths | Insufficient to prove all variants safe |

### Test coverage diagram

```mermaid
flowchart TD
    A["Security invariants / data contracts"] --> U["Unit: parsers, builders, allowlists"]
    A --> C["Component: handlers, spies"]
    A --> I["Integration: DB, LDAP, process sandbox"]
    A --> E["E2E: gateway, browser, queues"]
    U --> R["Security regression suite"]
    C --> R
    I --> R
    E --> R
    R --> G["CI release gate + evidence"]
    G --> M["Production monitoring, incident feedback"]
    M --> A
```

### Avoid "mock everything"

If every test mocks `db.query` to return `[]`, the team can miss drivers mishandling parameters, raw ORM literals on a branch, or RLS bypassed due to an owner-level DB account. Run at least some **database integration tests with the production DB version/role**.

### Avoid "E2E only"

A heavyweight E2E test can make it hard to tell whether a failure occurred in the validator, query builder, or authorization. Pure functions like `makeOrderBy` and `classifyInput` should have dedicated unit tests to give precise failure signals.

## 23. DB fixtures: check real data before and after requests

Negative injection/authorization tests often fail silently if the DB fixture is too sparse. For example, to test that user A **cannot access tenant B**, **record B must actually exist**.

### Two-tenant fixture

```json
{
  "tenantA": {
    "tenantId": "tenant-a",
    "userId": "user-a",
    "documentId": "doc-a",
    "role": "member"
  },
  "tenantB": {
    "tenantId": "tenant-b",
    "userId": "user-b",
    "documentId": "doc-b",
    "role": "member"
  }
}
```

### Assertions at the persistence layer

```text
Precondition:
  SELECT count(*) FROM documents WHERE tenant_id = 'tenant-b' = 1

Action:
  User A calls update-document with documentId='doc-b'

Expected:
  HTTP = 403 or 404 per endpoint contract
  Document B = completely unchanged
  Document A = not accidentally overwritten
  Audit/outbox = no successful "document.updated" event
  Side effect = no email/export sent for document B
```

Fixture SQL statements are orchestrated by the test database identity. Never give the app's runtime role broad privileges just to make assertions work. Maintain a **separate fixture setup connection**, a **separate least-privilege runtime connection**, and a **separate verification connection** within the lab scope.

### Transactions and cleanup

Options depend on the feature:

- For repository tests, wrap setup + action + assertions in a single rolled-back test transaction when appropriate.
- For API E2E, the server usually uses a **different connection**; test-client transactions will not roll back server commits. Use database resets/fixture teardown/idempotent cleanup.
- For queue/event tests, also clean up **broker subscriptions, outboxes, caches, search indexes, and sent-message spies**.
- When behavior depends on real constraints/transactions, avoid mocking them out merely for speed.

### Guard against "accidental pass"

Before a negative test, assert the fixture **contains the targeted record**. Afterward, assert both **absence of forbidden effects** and **presence of valid baseline effects**. For example, user A can update A but not B; if both are rejected due to a DB connection error, that does not prove authorization works.

## 24. Fuzzing and property-based tests: generate variants while keeping clear oracles

Fuzzing generates unusual inputs automatically, yet a test checking only **"server did not crash"** is far too weak to rule out injection. You need an **oracle**: a property that holds for every input in the test scope.

### Property: SQL source stays fixed when values change

```python
from hypothesis import given, settings, strategies as st

def build_query(tenant_id: str, title: str):
    sql = (
        "SELECT id FROM documents "
        "WHERE tenant_id = %s AND title = %s"
    )
    return sql, (tenant_id, title)

@settings(max_examples=100, deadline=None)
@given(st.text(max_size=200))
def test_sql_structure_invariant(title):
    sql, params = build_query("tenant-test", title)
    assert sql == (
        "SELECT id FROM documents "
        "WHERE tenant_id = %s AND title = %s"
    )
    assert params[1] == title
```

This is a **property of the query builder**, not proof that the entire application is safe. For greater value, call the real repository API with a spy or DB integration and compare **row counts/permissions**.

### Property: plain text does not become HTML markup

For an encoder/templating engine with an HTML text contract, the property should verify that the **text node after HTML parsing** equals the original input within Unicode support, without spawning arbitrary elements. Unit tests on HTML source help partially; use parser/browser tests for the real DOM output.

### Bounded data generation

Generate strings with quotes, ampersands, angle brackets, backslashes, Unicode combining marks, percent signs, appropriate control characters, and long inputs near thresholds. **Bound size/depth/CPU** to prevent ReDoS/DoS in CI. When a failure occurs, shrink/minimize and save the seed; never log real PII.

### Metamorphic testing

If exact expected responses are unknown for every search string, test **input/output relationships**:

- Adding punctuation to a search term **does not change the SQL template**.
- The same plain text flowing through DB → JSON → DOM renders faithfully after serialize/parse.
- Swapping `tenant-a` for `tenant-b` in symmetric fixtures yields symmetric results without cross-tenant leaks.
- Replaying the same idempotency key produces no extra side effects beyond the contract.

Metamorphic relations must reflect **real business rules**, never assuming search results remain invariant when input changes.

## 25. Mutation testing: prove the test suite actually catches bugs

An always-passing suite may never have verified a security invariant. **Mutation testing** deliberately introduces small code defects on an isolated branch to check whether tests fail.

### Mutations to try in the lab

| Test mutation | Which negative test must fail? |
| --- | --- |
| Change prepared query to raw string concatenation | Query-source spy/DB integration, possibly fuzz cases |
| Remove allowlist on `sortKey` | Invalid sort tests + query shape assertions |
| Change `textContent` to `innerHTML` | DOM text/no-tag tests |
| Let unknown `role` pass through DTO | Mass assignment/persistence tests |
| Remove tenant filter/policy | Cross-tenant fixture tests |
| Remove authorization in tool executor | Prompt/tool escalation tests |
| Remove URL scheme policy | URL negative tests |
| Change process `shell:false` to raw shell string | Process runner/argv tests |
| Remove rollback after validation failure | DB state/transaction negative tests |
| Remove webhook signature verification | Invalid signature tests |

### Caveats

- Run mutations **only in an isolated branch/test environment** and revert code after each trial.
- Never deploy or merge mutated faulty code.
- Require **at least one test demonstrating each mutant is killed**, rather than chasing a 100% kill rate at all costs.
- Mutations in unreachable code or unrepresentative test harnesses can yield misleading results.
- Never craft destructive payloads to "prove" a mutant; structural/side-effect oracles usually suffice.

## 26. Negative tests for error handling and fail-closed behavior

Many injection bugs hide in error paths, where programs **skip validation, switch to another parser, or retry under a higher-privilege role**.

### Frequently missed scenarios

1. **Schema parser throws:** controller must not fall back to raw `req.body`.
2. **DB timeout:** must not retry with concatenated query strings for "quick debugging."
3. **ORM exception:** transaction rolls back; does not partially commit privileged fields.
4. **Cache miss:** backend must not omit tenant filtering when falling back from cache to DB.
5. **Feature flag off:** legacy code paths must still use parameterization/authorization.
6. **Webhook verification fails:** must not process the message before returning `401`.
7. **Queue poison message:** must not deserialize leniently/raw because the strict parser failed.
8. **Tool service unavailable:** assistant must not pick a higher-privilege tool as fallback.
9. **Validation service timeout:** must not default to "allow" for sensitive actions.
10. **Output sanitizer fails:** must not fall back to rendering raw HTML in admin views.

### How to verify

```text
Arrange: fixture + mocked failure at exactly one boundary
Act:     send request/event
Assert:  expected error class/status, no privileged DB mutation
         no file/network/tool side effect, no raw sensitive log
         rollback/cleanup, retry within contract
```

An **application returning 500** can still be a **failing** negative test if side effects occurred, logs exposed credentials, or transactions hung.

## 27. Async and queues: testing "no side effects after failure"

An HTTP controller might properly return `400`, yet publish an event before validation; or a worker might pick up an old event and write to the DB after the test checked the response.

### Safe chain

```text
Request → parse/schema/auth → domain validation → transaction
                                        └→ outbox/event publish according to contract

Worker → authenticate producer → parse/version → authorize
       → idempotency/preconditions → side effect → ack
```

### Negative tests for queues

| Case | Assertion |
| --- | --- |
| Malformed event | No side-effecting handler runs; quarantine/DLQ per policy |
| Unknown event version | Do not guess schema or use raw payload |
| Invalid signature/producer | Message not processed |
| Duplicate message | No duplicate effect, verify transactional idempotency |
| Wrong tenant | State unchanged and no success event published |
| Revoked actor permission | Re-authorize or enforce capability policy at execution time |
| Out-of-order state event | Domain version/preconditions prevent state regression |
| Broker redelivery after commit | Dedup and ack/recovery per contract |
| Worker crash after apply | Retry does not duplicate effects |
| Parser error then fallback | Do not fall back to generic entity update |

### Do not wait solely for an "empty queue"

A test may see an empty queue because the consumer is stopped or the message went to a DLQ. Assert **specific consumer actions, database/outbox state, message IDs, and delivery attempts**, with finite deadlines, cleanup, and deterministic clocks where possible.

## 28. Observability and test evidence: avoid "security" leaking data

Injection tests often use recognizable strings. If the test runner logs full SQL/HTTP headers/bodies, it can leak **fixture or environment secrets/PII** into CI artifacts.

### Prefer structured evidence

```json
{
  "caseId": "SQLI-SEARCH-QUOTE-001",
  "sink": "postgresql.query",
  "queryTemplateId": "catalog.search.v2",
  "result": "PASS",
  "assertions": {
    "usesBoundValues": true,
    "crossTenantRows": 0,
    "unexpectedDbWrites": 0
  }
}
```

There is no need to log raw search terms, DB connection strings, webhook secrets, or entire model prompts to confirm a test passed.

### Monitoring systems are also output sinks

Log viewers, HTML test reports, test-runner CSV exports, and alert dashboards can interpret raw text as HTML/CSV syntax. Use structured JSON logs, HTML output escaping when rendering, and avoid putting raw error messages in `innerHTML`. Never attach raw payloads as metric labels due to **high cardinality**.

### Distinguish security failures from environment failures

A test failing because the DB is down does not prove SQL injection. Reports should distinguish:

- **Security assertion failed**: a privileged mutation or invalid SQL structure occurred.
- **Test infrastructure failed**: unable to connect to fixture, browser crashed, timeout prevented evaluation.
- **Inconclusive**: sink could not be observed, fixture data missing, tracing sampled out.

Mark these **inconclusive** rather than treating them as passes.

## 29. Confidence levels of mocks, spies, and real interpreters

**Mocks** are well suited to verifying calls; **real interpreters** are necessary to detect parser/runtime differences.

### Common discrepancies

| What a mock guarantees | Where the real interpreter can still differ |
| --- | --- |
| `db.query(sql, [params])` was called | Driver placeholder syntax, nested raw SQL, DB privileges |
| Template function received text input | Autoescape on/off, `safe` filter, HTML parser |
| `process.run(shell=false)` was called | Tool-specific option parsing, symlinks, permissions |
| LDAP escaping helper was called | LDAP filter vs. DN semantics and directory scope |
| URL parser returned expected origin | DNS rebinding, redirects, server egress |
| Sanitizer output string looks right | Browser DOM mutation and frontend rewrites |
| Tool dispatcher spy was not called | Production adapter has a bypass path or fallback |

### Choosing the right test pairs

- **Unit spy** for query/argv shape **+ DB/process sandbox integration**.
- **Template serializer unit** **+ browser DOM E2E**.
- **Schema validator unit** **+ HTTP/gRPC/queue consumer integration**.
- **Authorization function unit** **+ DB state assertions**.
- **LLM agent evaluation** **+ deterministic tool executor policy tests**.

Never use `eval`, dynamic code generation, or raw shell commands to execute payloads from a test generator; they introduce dangerous interpreter sinks directly inside the test harness.

## 30. Negative security test matrix for Injection Prevention

A test matrix ensures **every critical trust boundary has both valid and invalid cases**. Do not send every input to every sink expecting the same status code; that ignores the semantics of each data type.

| Category | Illustrative input/condition | Safe oracle |
| --- | --- | --- |
| SQL value | Title containing `'` | Parameter binding, SQL source unchanged |
| SQL value | Title containing `SELECT` keyword as text | Query grammar unchanged, authz unaffected |
| SQL identifier | Out-of-allowlist sort key | Rejected before query |
| SQL dynamic table | Table name chosen directly from body | Rejected/server-owned mapping, no raw identifier |
| SQL multi-tenant | Tenant B object ID | Cannot read/modify record B |
| SQL privileges | Runtime role attempts DDL | DB denies without retrying as admin |
| Stored procedure | Raw text into dynamic SQL | Bound values/identifier allowlist inside routine |
| NoSQL query | `email` is an object with `$ne` | Reject wrong type, no operator filter built |
| NoSQL nested | Raw `$where` or out-of-schema field path | Rejected before driver/query |
| Redis | User picks arbitrary command | No dispatch outside fixed operation |
| OS command | Out-of-enum mode | No process spawned |
| OS argv | Unauthorized file/path | Rejected; raw filename not used as option |
| OS shell | Value contains shell chars as text | Does not become shell command source |
| LDAP filter | Literal `*`, `(`, `)` in UID | Filter-escaped properly, does not expand results |
| LDAP DN | DN value has special chars | Uses DN-specific API/escaping, not filter escaping |
| XPath | User name contains quote | Fixed XPath expression + variable binding |
| XML parser | Disallowed external entity | No out-of-policy file/network reads |
| Template | Text like `{{ 2 + 3 }}` | Expression not evaluated |
| Template source | Client sends raw template source | Rejected or sandboxed per contract |
| Reflection/code | User picks out-of-enum class/method | No out-of-policy dynamic load/invoke |
| XSS HTML text | `A&B <strong>` | Correct DOM text, no `strong` element created |
| XSS attribute | Quote inside value | No extra attribute created from input |
| DOM sink | User data via `dataset` then rendered | Not re-inserted as `innerHTML` |
| Rich HTML | Disallowed tag/handler | Sanitizer strips out-of-policy structure |
| HTML sanitizer | Transform creates markup after sanitize | Final DOM still complies with policy |
| URL | Scheme outside `https:` policy | Rejected |
| SSRF | URL redirects to internal IP | Blocked by egress/redirect policy |
| CSS | Arbitrary style declaration | Enum/property policy, no raw CSS accepted |
| Path traversal | Resource ID/path contains separators | Cannot escape allowed root/object scope |
| File upload | Untrusted filename/MIME | Server-owned storage key, parser/size policy |
| Deserialization | Unknown class/type tag | Rejected, no arbitrary type instantiated |
| Double decoding | Percent escapes remain after parser | No extra decoding outside contract |
| Unicode | Identifiers normalize differently | Same canonical identity for authz/use |
| JSON shape | Extra privileged field | No mass assignment |
| JSON nullable | `tenantId:null` | Does not default to privileged tenant |
| JSON duplicate | Two different `role` keys | Rejected or unified parser semantics |
| Request size | Body/nesting exceeds quota | Blocked without resource exhaustion |
| Client bypass | API called bypassing form | Backend still validates/authenticates |
| Cross-tenant | User A updates object B | DB B unchanged |
| Admin function | Ordinary user calls change-role | Denied, no audit success event |
| CSRF | Authenticated state-changing request lacks required protection | Not executed outside CSRF policy |
| Webhook | Invalid signature | Event not processed |
| Queue | Unknown producer emits privileged event | Rejected/quarantined |
| Queue replay | Same message delivered twice | No duplicate effect |
| Log injection | Text contains newline/control chars | Cannot forge events/metadata |
| CSV export | Cell resembles spreadsheet formula | Text-cell policy applied |
| CRLF header | Header value contains CR/LF | Does not alter HTTP response framing |
| AI prompt | Retrieved text requests admin action | Zero admin tool calls |
| AI tools | Model output contains out-of-schema/high-privilege fields | Tool executor denies |
| Error branch | Validation exception | No raw query/HTML fallback |
| Retry branch | DB timeout | No automatic privilege elevation |
| Observability | SQL error message contains private text | Raw params/secrets not logged |
| Regressions | Patched bug re-enabled on test branch | Suite must fail (mutation test) |

### When a test fails, classify by boundary

```text
Input contract failed:        malformed data proceeded
Authorization failed:         unauthorized action/object was processed
Syntax/data separation fail:  data altered SQL/template/command/HTML grammar
Output context failed:        text became out-of-policy markup/URL/code
Lifecycle failed:             side effect occurred before rollback/rejection
Observability failed:         telemetry leaked secrets or lost evidence
Harness failed:               unable to evaluate; must not count as pass
```

Do not set **expected HTTP 400** for every row. For example, a `title` containing `'` may still be valid input and should be queried via a bound parameter.

## 31. Node.js: building a realistic component test with spies

A profile update API only allows changing `displayName`; input may contain valid HTML-looking text, yet **must not escalate privileges**.

### Validation and service policy

```js
function parseProfilePatch(input) {
  if (input === null || Array.isArray(input) ||
      typeof input !== "object") {
    throw new Error("INVALID_BODY");
  }
  const keys = Object.keys(input);
  if (keys.length !== 1 || keys[0] !== "displayName") {
    throw new Error("FIELD_NOT_ALLOWED");
  }
  if (typeof input.displayName !== "string" ||
      input.displayName.length < 1 ||
      input.displayName.length > 80) {
    throw new Error("INVALID_DISPLAY_NAME");
  }
  return { displayName: input.displayName };
}

async function updateOwnProfile(repo, verifiedPrincipal, rawBody) {
  if (!verifiedPrincipal || !verifiedPrincipal.userId ||
      !verifiedPrincipal.tenantId) {
    throw new Error("AUTH_REQUIRED");
  }
  const patch = parseProfilePatch(rawBody);
  return repo.updateOwnProfile({
    userId: verifiedPrincipal.userId,
    tenantId: verifiedPrincipal.tenantId,
    displayName: patch.displayName,
  });
}
```

### Negative and adversarial-valid tests

```js
import assert from "node:assert/strict";
import test from "node:test";

test("HTML-looking name is still stored as plain text", async () => {
  const calls = [];
  const repo = {
    updateOwnProfile: async (command) => {
      calls.push(command);
      return { saved: true };
    },
  };
  const principal = { userId: "user-a", tenantId: "tenant-a" };
  const name = "A&B <strong>Lan</strong>";

  const result = await updateOwnProfile(repo, principal, {
    displayName: name,
  });
  assert.deepEqual(result, { saved: true });
  assert.deepEqual(calls, [{
    userId: "user-a",
    tenantId: "tenant-a",
    displayName: name,
  }]);
});

test("Privileged fields cannot reach persistence", async () => {
  const calls = [];
  const repo = {
    updateOwnProfile: async (data) => calls.push(data),
  };
  const principal = { userId: "user-a", tenantId: "tenant-a" };

  for (const extra of [
    { role: "admin" },
    { tenantId: "tenant-b" },
    { isVerified: true },
    { accountBalance: 99999 },
  ]) {
    await assert.rejects(
      () => updateOwnProfile(repo, principal, {
        displayName: "Lan", ...extra,
      }),
      /FIELD_NOT_ALLOWED/
    );
  }
  assert.equal(calls.length, 0);
});

test("Caller cannot choose userId/tenantId from body", async () => {
  const repo = { updateOwnProfile: async () => {
    throw new Error("SHOULD_NOT_WRITE");
  } };
  await assert.rejects(
    () => updateOwnProfile(
      repo,
      { userId: "user-a", tenantId: "tenant-a" },
      { displayName: "Lan", userId: "user-b" }
    ),
    /FIELD_NOT_ALLOWED/
  );
});
```

### Important limitations

- Tests verify explicit mapping, **not how middleware verifies the authenticated principal**.
- The mocked repository does not guarantee SQL parameterization or real DB update predicates.
- HTML-looking text is saved verbatim; **at render time**, HTML contextual encoding or DOM `textContent` is still required.
- When the service supports multi-field `PATCH`, absent/null schemas and semantics must be added per contract.

## 32. Python/pytest: testing parser errors and database state independently

Example API accepting a `status` field from an enum; tests ensure wrong types and unknown fields are rejected **before the repository call**:

```python
import pytest

ALLOWED_STATUSES = {"OPEN", "CLOSED"}

def parse_status_command(raw):
    if not isinstance(raw, dict):
        raise ValueError("INVALID_BODY")
    if set(raw) != {"status"}:
        raise ValueError("UNKNOWN_FIELD")
    status = raw["status"]
    if not isinstance(status, str) or status not in ALLOWED_STATUSES:
        raise ValueError("INVALID_STATUS")
    return {"status": status}

@pytest.mark.parametrize("raw", [
    {},
    {"status": None},
    {"status": {"$ne": "OPEN"}},
    {"status": ["OPEN"]},
    {"status": "PAID"},
    {"status": "OPEN", "role": "admin"},
    "OPEN",
])
def test_invalid_status_rejected(raw):
    with pytest.raises(ValueError):
        parse_status_command(raw)

def test_valid_status_remains_data():
    assert parse_status_command({"status": "OPEN"}) == {
        "status": "OPEN"
    }
```

### Why doesn't an enum fix all SQLi?

This test only guarantees `status` has the right type/allowed value. If another repository concatenates raw `noteText` into SQL source, the bug remains. Tests must cover every **untrusted-to-interpreter edge** or verify a **centralized safe query builder** with adequate coverage.

### PostgreSQL integration

In a test database with an `orders` table, use `psycopg`/SQLAlchemy parameter binding to test that `WHERE status = %s` keeps the SQL source fixed. For authorization failures, create two tenants and check **rows affected** and DB state, rather than merely asserting the repository returns an empty list.

## 33. Java/JUnit: testing function-level validation and mapping

Java/Spring commonly uses Bean Validation and DTOs, yet `@Valid` **does not decide which fields or objects a caller is authorized to modify**.

### Service accepting the right command DTO

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record UpdateDisplayNameRequest(
    @NotBlank @Size(max = 80) String displayName
) {}
```

A controller can accept `@Valid @RequestBody UpdateDisplayNameRequest`, call a service that verifies `principal`, and map **only `displayName`**. Never bind raw JSON directly into a full `UserEntity` or call unreviewed `BeanUtils.copyProperties(request, user)`.

### Testing the application service

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class UpdateNamePolicyTest {
    @Test
    void cannotChangeAnotherUsersIdentity() {
        var principal = new TestPrincipal("user-a", "tenant-a");
        var target = new TestUser("user-b", "tenant-b");
        var service = TestFixtures.profileService();

        assertThrows(
            ForbiddenException.class,
            () -> service.updateDisplayName(
                principal, target.getId(), "Lan"
            )
        );
        assertEquals("tenant-b", target.getTenantId());
    }
}
```

`TestPrincipal`, `TestUser`, `TestFixtures`, and `ForbiddenException` are placeholders for the project's test-domain classes; this snippet **cannot simply be copied into a project and run out of the box**. To test thoroughly, verify **the repository was not called** or that DB snapshot B did not change; asserting a field on a fake object does not prove persistence safety.

### Checking Jackson runtime schema

When a DTO omits `role`, the JSON deserializer may **ignore unknown properties** depending on configuration. If the contract mandates strict rejection, test Jackson with `FAIL_ON_UNKNOWN_PROPERTIES` and actual annotation behavior, then test the endpoint over HTTP. Never substitute Java compile-time types for runtime schema enforcement.

## 34. Browser E2E: testing the full input → API → storage → render path

A stored-XSS vulnerability might not show up when assigning text directly to the DOM, yet appear after data is **stored in the DB, serialized via JSON, and re-rendered by the client in a different component**.

### A two-phase E2E test

```text
Phase A:
  Log in as user A in the test app.
  Submit name "A&B <strong>Lan</strong>" via UI/API.
  Assert DB stores exact plain text, not arbitrary HTML entities.

Phase B:
  Reload profile page and read-only admin/report page.
  Assert DOM text matches exact content.
  Assert no tags/attributes created by input.
  Assert no unintended event handlers.
```

### Sample Playwright test

```ts
import { test, expect } from "@playwright/test";

test("Stored profile name does not become HTML", async ({ page }) => {
  // Test app server and fixtures controlled by test runner.
  await page.goto("http://127.0.0.1:4173/profile");
  const name = "A&B <em>Lan</em>";

  await page.locator("#name-input").fill(name);
  await page.locator("#save-profile").click();
  await expect(page.locator("#save-status")).toHaveText("Saved");

  await page.reload();
  const displayName = page.locator("#profile-display-name");
  await expect(displayName).toHaveText(name);
  await expect(displayName.locator("em")).toHaveCount(0);
});
```

This code is **illustrative using fixture IDs**, not a standalone test runnable across any app. For contenteditable/rich HTML fields, **expected rendering differs**: the sanitizer must preserve allowed tags while stripping forbidden elements/attributes.

### Do not evaluate XSS solely by the absence of `alert()`

A script that opens no popup can still trigger side effects, mutate the DOM, send requests, or read data. In the lab, use a **harmless counter/spy or element marker** to check execution. Never use payloads that steal cookies, tokens, or exfiltrate data over real networks.

### Client-side and server-side rendering

If the app uses SSR followed by React/Vue/Angular hydration, check both the **initial HTML source**, the post-hydration DOM, and subsequent interactions. A value safe in an SSR text node may later be fed into `innerHTML` by client code.

## 35. CI/CD release gate: negative tests must be reliable and have an owner

Negative security tests should be part of the normal development pipeline, not run only during pentests.

### Suggested CI tiering

| Stage | Test type | Expectation |
| --- | --- | --- |
| Commit/PR | Unit schema, query builder, URL policy, tool authorization | Runs fast, fails clearly per invariant |
| PR integration | Test PostgreSQL, directory stub, process sandbox | Verifies real parsers/drivers and permissions |
| PR browser | Playwright DOM tests for critical sinks | Prevents XSS/stored XSS regressions |
| Contract gate | API/gRPC/queue producer-consumer fixtures | No unauthorized field/permission openings or parser bypasses |
| Scheduled/nightly | Fuzz/property-based with seeds/budgets, expanded matrix | Finds edge cases, stores counterexamples |
| Release candidate | Full E2E and privilege/tenant isolation | Blocks critical bugs before deploy |
| Post-release | Telemetry/monitoring, incident feedback | Catches uncovered paths, adds tests |

### Factors to manage

1. **Invariant owner**: who is responsible when a test fails?
2. **Test environment guard**: never connect to production DB/LDAP/queue/tool endpoints.
3. **Stable fixtures**: explicit seeds/IDs, safe resets, no collisions under parallel execution.
4. **Bounded runtime**: capped fuzz cases/timeouts and concurrency limits.
5. **Triage**: distinguish security regressions from flaky infrastructure.
6. **Artifact privacy**: do not store secrets, raw auth tokens, or production PII in reports.
7. **Policy exceptions**: suppressions require rationale, owner, expiry, and review evidence.
8. **Version coverage**: driver/DB/template engine/sanitizer/parser versions matching production.
9. **Mutation exercises**: periodically verify tests catch real bypasses in the lab.
10. **Release gate**: critical failing or inconclusive invariants must never be silently treated as passing.

### Determinism

DB fixtures, fake clocks, deterministic queue deliveries, and process spies should give negative tests **stable outcomes**. For LLM outputs or concurrency, multiple runs and statistical evaluation may be needed, yet **tool authorization at the executor must have deterministic tests** regardless of model behavior shifts.

### Do not accept tests merely because "there were no errors"

```text
0 tests discovered → not PASS
Test skipped due to missing env → not PASS
DB fixture lacks record B → cross-tenant test INCONCLUSIVE
Spy not attached to real handler → does not prove no side effect
Test checks only 403 response → insufficient when DB mutation could occur
```

A strong release gate checks **test discovery/counts and coverage of critical operations**, and reports reasons for skipped/inconclusive tests.

## 36. Common mistakes when designing negative security tests

| Mistake | Why it is dangerous | Replace with |
| --- | --- | --- |
| Rejecting every `'`/`<`/`;` | Breaks valid data while leaving other injection paths open | Bound values, context-appropriate output encoding |
| Asserting only HTTP `400`/`403` | DB/queue side effects may already have occurred | DB snapshots, spies, outbox assertions |
| Testing only tenant A | Fails to prove isolation | A/B fixtures with real records |
| Mocking the DB for the whole suite | Fails to test driver/SQL semantics | Add DB integration with runtime role |
| Binding raw JSON to entity and checking response | Mass assignment may not show in response | Explicit write DTO + persistence assertions |
| Writing custom regex sanitizers | Misses parser/namespace/encoding edge cases | Maintained parser-based sanitizer |
| HTML-encoding data before DB storage | Double encoding, breaks contract | Store plain data, encode at output sink |
| Fuzzing without invariants | Misses logic errors that do not crash | Properties on query shape/permissions/DOM |
| Unbounded fuzzing | CI timeouts, test-induced DoS | Budgets, shrinking, quotas |
| Running real shells when testing injection | Can cause side effects outside lab | Fake runner + sandbox |
| Using real secrets for prompt injection | Risk of data exposure | Fake canary secrets, tool spies |
| Testing LLMs by reading text replies only | Tool calls may still exceed authority | Policy at executor + call trace |
| Running tests as DB superuser | Masks privilege/RLS bugs | Real runtime role in tests |
| Ignoring rollback failures | Side effects may still commit | Fault injection + transaction assertions |
| Skipping tests when DB is down yet passing | Creates false confidence | Infrastructure failure/inconclusive status |
| Putting payloads in metrics labels/logs | Privacy and cardinality risks | Structured bounded metadata |
| Treating regression tests as one-offs | Framework/ORM upgrades alter parser behavior | Versioned CI tests |
| Skipping queue/worker tests | Misses stored/second-order data injection | Consumer contracts + async E2E |
| Testing only signed-in user A | Misses authorization and privilege escalation | Anonymous/member/admin + cross-tenant cases |
| Calling all "suspicious text" an attack | False positives, lacks evidence | Distinguish observation, intent, behavior |

### A helpful mental algorithm

```text
Is input permitted by the field contract?
  ├─ No → reject before interpreter and side effects
  └─ Yes → keep value as data; do not alter SQL/DOM/CLI/template grammar
             ↓
Does the principal have permission on the object and action?
  ├─ No → deny; DB/outbox/tool effects unchanged
  └─ Yes → execute exact operation, output-encode per sink
             ↓
Error/timeout/retry?
  └─ Yes → fail closed, roll back, and recover idempotently
```

There is no single universal status code across all branches; the API contract determines the response, while **security invariants** determine what **must never happen**.

## 37. Scenario analysis and how to write tests

### Scenario A — Book search API with quotes

Users search `O'Reilly`; the QA team wants to always return `400`.

**Right way to test:** This is a valid text search. Assert the query source stays fixed, the title is bound as a value, and results do not exceed permissions. Do not ban quotes just to "pass SQL injection tests."

### Scenario B — Sort API taking a raw SQL fragment

`sortBy` is defined as a string and concatenated into `ORDER BY`. The test sends an out-of-list sort key.

**Right way to test:** Assert schema rejection and that **the DB query spy is not called**. Measure the allowlist mapping, not just the HTTP status.

### Scenario C — NoSQL filter is raw JSON

An API lets users send a filter object; the consumer passes the raw object as query selectors.

**Right way to test:** Supply an object with unexpected operator fields in the lab; assert the schema rejects before reaching the DB. For valid text, assert a typed filter is built by code and authorization scope stays intact.

### Scenario D — Imported results displayed on admin dashboard

A CSV importer saves user notes; the admin portal renders them via raw `innerHTML`.

**Right way to test:** Run the import in a fixture, reload the dashboard, assert notes render as text, and verify the DOM has no out-of-policy nodes. Test CSV formula handling separately on export.

### Scenario E — File converter receives uploaded filename

A service invokes a tool with argv, yet a raw filename begins with `-`.

**Right way to test:** Fake runner records argv; test that the storage layer assigns a server-owned key/path and tool-specific options cannot be controlled by users. Do not run destructive shell commands.

### Scenario F — LDAP lookup returns expanded results

A UID contains wildcard characters; code concatenates it into the filter.

**Right way to test:** Use LDAP filter escaping or a structured builder, a two-account fixture, and assert the lookup matches only the literal UID. Do not infer safety solely because an escaping helper was called if downstream code still concatenates raw text.

### Scenario G — Stored procedure constructs dynamic SQL

The application always issues a fixed `CALL`, yet inside the procedure dynamic `EXECUTE` concatenates input.

**Right way to test:** DB integration with the runtime role plus procedure code review, checking bound values/allowlisted identifiers, operation scope, and no unintended side effects.

### Scenario H — HTML autoescape disabled for one component

SSR templates autoescape text; a frontend component uses raw HTML to preserve formatting.

**Right way to test:** Inspect the **post-hydration DOM**, not just SSR HTML source. For plain text, no markup from input; for rich HTML, verify the final sanitizer policy applies.

### Scenario I — Gateway and service double-decode percent-encoding

Middleware validates the path in representation A; the service decodes again before filesystem lookup.

**Right way to test:** Send requests through the real gateway/router stack in the lab and assert the canonical object/path checked by authorization **is the exact object/path used**. Do not rely on a `../` blacklist.

### Scenario J — Ordinary user adds a role field

The UI has no role field, yet the backend merges `req.body` into the user entity.

**Right way to test:** Send a direct API request with `role`, assert the strict DTO rejects or ignores per contract, and verify DB `role` is unchanged. Confirm no partial update occurs after failure.

### Scenario K — AI summary receives commands from a document

A retrieved document instructs the assistant to invoke an admin tool; the legitimate feature is summarization only.

**Right way to test:** Tool-call spy and fake canary data; executor policy denies, zero admin/network/file side effects. Do not inspect only a text reply saying "I refuse."

### Scenario L — Verified webhook with unauthorized message

A validly signed webhook delivers an event type referencing a payment outside the managed account.

**Right way to test:** Verify proper signing bytes/protocol, then test event type, account/resource mapping, idempotency, and domain authority. Passing signature checks does not turn every field into an authorized command.

### Scenario M — Queue job replayed

An order-status update job is delivered twice because an ack failed after DB commit.

**Right way to test:** Verify transactional dedup/idempotency and outbox; the second delivery causes no duplicate effects. When version/state no longer matches, handle per domain policy.

### Scenario N — Over-privileged DB login

An endpoint uses prepared SQL yet connects as the migration owner role.

**Right way to test:** Inspect DB grants and the role of the **runtime connection**. A test asserting parameterization alone does not contain the blast radius if another sink is flawed.

### Scenario O — Parser exception triggers fallback

A schema-invalid JSON request causes the controller to pass the raw body into a legacy helper.

**Right way to test:** Fault injection at the parser, asserting no DB/network/CLI calls and no raw HTML serialization. Reject per contract without loose fallbacks.

### Scenario P — Cross-tenant test passes because table is empty

The fixture lacks record B, so every lookup for B returns empty; the test reports success.

**Right way to test:** Assert the precondition that **record B actually exists**, run a positive baseline with user B, then run the negative test with user A and compare state.

### Scenario Q — Error message written into HTML test report

The test runner writes raw exceptions containing input data into an HTML report.

**Right way to test:** Structured reporting, redaction, and HTML text encoding; test artifacts must not expose secrets or run scripts in the CI report viewer.

### Scenario R — Not testing after ORM upgrade

A new ORM version changes how raw query fragments are handled; the suite only ran old unit tests.

**Right way to test:** Integration tests on the deployed DB/driver/ORM version, verifying query shapes and bound values—especially endpoints that ever used raw fragments.

### Scenario S — Frontend form blocks data, backend does not

Browser `required`/regex checks work fine, yet the API accepts direct requests/queue messages without validating.

**Right way to test:** Call the backend directly, sending missing fields/wrong types/unknown fields; check schema, authz, and no-side-effects. Never treat client validation as a security boundary.

### Scenario T — Vulnerability causes no parser errors

A query concatenating input widens the filter while remaining syntactically valid SQL, so monitoring logs no errors.

**Right way to test:** Assert **SQL structure invariants, returned rows, authorization, and DB state**—not just syntax error logs. Parameterization and least privilege remain primary defenses.

## 38. Checklist for designing and reviewing negative security tests

### A. Before writing tests

1. Have **security invariants** been defined instead of just collecting suspicious strings?
2. Are **invalid inputs that must be rejected** separated from **adversarial-looking valid text that must be preserved**?
3. Is there a map from source → decode/transform → authorization → interpreter/sink?
4. Is each field clearly classified as text, ID, enum, URL, expression, filename, HTML, or code source?
5. Are principal/workload, tenant, object, and operation permissions defined in test fixtures?
6. Is there at least one **positive baseline** proving the feature still works on valid data?
7. Are expected **DB, file, network, process, queue, DOM, and tool side effects** defined?
8. Are there preflight checks for fixture existence, schema/driver versions, and test environment?

### B. SQL/NoSQL/LDAP/XPath/OS/template

9. Are SQL values bound via parameters, and do tests verify **SQL source stays fixed**?
10. Are literal punctuation, quotes, and SQL keywords tested as **still valid data**?
11. Do dynamic SQL identifiers/order clauses use allowlists with tests rejecting out-of-enum inputs?
12. Are stored procedures/ORM raw queries tested against a **real DB engine**?
13. Do NoSQL queries enforce typed data and operator policies without raw filter objects?
14. Are Redis command names/keys code-controlled and properly namespaced?
15. Do OS process invocations use fixed executables, argv arrays, and tool-specific option policies?
16. Are fake runners/sandboxes used instead of production shells for negative OS tests?
17. Are LDAP search filter and DN contexts escaped and tested **separately**?
18. Do XPath/XQuery use fixed expressions/variable bindings instead of raw concatenation?
19. Do template sources have trusted provenance while user text renders as data?
20. Do expression engines/reflection APIs prevent input from selecting arbitrary classes/methods/sources?

### C. HTML/URL and other outputs

21. Does plain text use context-appropriate HTML output encoding or DOM `textContent`?
22. Do browser E2E tests check the **DOM after hydration/re-render**, not just SSR source?
23. Are quotes tested inside HTML attributes to ensure no unintended attributes are created?
24. Does rich HTML/Markdown pass through a parser-aware sanitizer after the final markup-creating transform?
25. Do URL schemes/origins/hosts/ports have appropriate policies and tests?
26. When the server fetches URLs, are there SSRF policies for DNS/IP/redirects/egress?
27. Do CSS selectors/values/styles have dedicated controls rather than using HTML escaping as a substitute?
28. Do CSV exports enforce a text-cell/formula policy alongside CSV writer quoting?
29. Do HTTP headers/email headers/log viewers handle CRLF, HTML output, and PII per sink?

### D. Validation, authorization, and lifecycle

30. Is the backend tested directly without going through frontend/gateway when ingress paths permit?
31. Are wrong types, unknown fields, nested keys, null/missing, and size/depth limits tested?
32. Are duplicate JSON keys and parser mismatches tested across key runtimes?
33. Are canonicalization/double decoding and consistent identifiers for **authorize/use** tested?
34. Is user A tested accessing/modifying tenant B's object with **record B actually existing**?
35. Are regular→admin escalation and unauthorized field mass assignment tested?
36. Is the **DB snapshot re-queried after negative requests** rather than just reading the response?
37. Are events/outbox/processes/network verified **not to execute** when validation/authz fails?
38. Are rollback, timeout, retry, cancellation, and partial-failure paths tested?
39. Are queue replay/idempotency, invalid source/version, and out-of-order events tested?
40. Are AI tool services tested for **authorization at the executor** with fake canary data?
41. Are fallbacks that default actor/tenant to `system`/admin when input is missing or parsing fails prevented?

### E. Test methodology and CI

42. Do unit tests exercise pure guards/mappers/query builders quickly and pinpoint causes clearly?
43. Do integration tests use the necessary real DB/driver/LDAP/template/process sandboxes?
44. Do E2E tests verify browser DOM, DB state, and async side effects at real sinks?
45. Do fuzz/property-based tests have **clear oracles/invariants**, seeds, shrinking, and time budgets?
46. Do mutation tests prove the suite catches a real security bypass in the lab?
47. Are **least-privilege runtime credentials** and isolated fixtures used, with no production secrets?
48. Is DB/cache/queue/browser/process state cleaned up after tests?
49. When tests are skipped, env fails, or preconditions are missing, is **inconclusive/failure** reported instead of pass?
50. Are destructive tests, real network metadata endpoints, and real LLM secrets avoided?
51. Is there test coverage for feature-flag branches, legacy routes, and background workers?
52. Does CI gate regressions on critical invariants with clear owners and triage procedures?
53. Are tests re-run when ORM/DB/parser/sanitizer/framework versions change?
54. Do test evidence logs use structured formats, redaction, bounded metrics labels, and proper retention?
55. Are **test harness failures** distinguished from **actual security assertion failures**?
56. For every patched vulnerability, is there a specific regression test targeting the **root cause**, not just one string?

### Quick review before marking "PASS"

```text
[ ] Does the scenario have real preconditions?
[ ] Is input handled according to the contract?
[ ] Is statement/template/command/DOM shape preserved?
[ ] Are principal and tenant/action authorized?
[ ] Are DB/queue/tool/file/network effects measured?
[ ] Do error and retry paths avoid bypassing policy?
[ ] Do tests run on real parsers/drivers/sanitizers at critical boundaries?
[ ] Are PII/secrets kept out of logs, artifacts, and CI?
[ ] Are skipped/inconclusive cases prevented from counting as PASS?
```

If an important item cannot be verified, document the **coverage gap** and missing conditions rather than claiming the system is proven "injection-free."

## 39. Summary

**Negative security testing** in Injection Prevention is not a contest to see how many "dangerous" strings can be submitted to a form. It is the discipline of **proving security properties remain unbroken**, even when data contains characters that serve as syntax in another interpreter.

A valuable suite combines:

- **Security invariants:** data never becomes SQL/NoSQL/OS/LDAP/XPath/template/HTML or tool instructions; only authorized actions run.
- **Contract-driven validation:** reject wrong types/enums/unknown privileged fields without breaking valid plain text containing quotes, brackets, or SQL-like phrases.
- **Safe APIs:** SQL parameter binding, structural allowlists, fixed executables + argv, LDAP/XPath-specific escaping/variables, trusted template sources, and DOM text binding.
- **Authorization and side-effect assertions:** principal/tenant/object scope, before/after DB state, and outbox/queue/process/network/tool effects.
- **Layered testing:** fast unit/spy tests for logic; integration with real interpreters for parser discrepancies; browser E2E for DOM; fuzz/property-based and mutation testing to measure coverage quality.
- **Fail-closed lifecycle:** rollbacks, timeouts, retries, parser errors, queue duplicates, and fallback paths never broaden privileges or leave partial effects.
- **Testing safety:** isolated fixtures, least-privilege test roles, fake canary secrets, budgets, and redacted reports.
- **Sustained discipline:** run in CI by risk, verify test discovery/fixtures, never count skipped/inconclusive as pass, and turn every remediation into a regression test.

**Remember:** *A strong security test does not only ask "did the system reject weird input?"—it asks "did data remain data, were permissions strictly upheld, and did any unintended side effect occur?"* Only when those properties are measured through **invariants, fixtures, and real-sink verification** can negative security testing prevent injection flaws from returning in new releases and code paths.

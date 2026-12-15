# Dependency update

## Learning Objectives

After this lesson, you can:

- Explain why **dependency updates are a DevSecOps injection-prevention activity**, not merely incrementing version numbers or clearing scanner alerts.
- Identify libraries sitting on the **data → syntax boundary**: SQL/NoSQL drivers, ORMs, query builders, LDAP/XPath clients, shell/process wrappers, template engines, HTML sanitizers, URL parsers, CSV writers, deserializers, GraphQL, and LLM/tool SDKs.
- Distinguish **direct dependencies, transitive dependencies, development/build dependencies, runtime dependencies**, bundled components that never actually execute, and components inside containers/base images.
- Build a workflow from **inventory/SBOM → advisory/impact analysis → choosing a fix → evaluating semantic differences → testing → controlled release → monitoring → closing findings**.
- Understand the limitations of CVE/CVSS, semver, dependency bots, vulnerability scanners, lockfiles, and SBOMs: each mechanism provides one kind of evidence, and none proves code is safe against injection by itself.
- Design regression tests confirming **data remains data** when upgrading libraries: parameter binding, allowlisted SQL/NoSQL structure, HTML/URL context, template rendering, shell argv, schema validation, and tool execution permissions.
- Reduce supply-chain risk via **trusted package sources, pinning, integrity/provenance verification where available, changelog reviews, avoiding unnecessary scripts, and least-privilege CI**.
- Handle emergency updates for exploited vulnerabilities, alongside temporary mitigations, compatibility matrices, canary rollouts, rollbacks, and time-bound exceptions.
- Build checklists for pull requests, CI/CD pipelines, and operations, tying meaningful metrics to actual remediation effectiveness.

This lesson belongs to the **DevSecOps** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection when untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defense. This lesson focuses strictly on **Dependency update** within that lifecycle. No additional constraints apply since `SPECIAL_NOTE` was passed empty.

## 1. What problem do dependency updates solve?

Applications do not implement every parser, serializer, or query driver from scratch. They use libraries to:

- Turn JSON/HTTP bytes into objects.
- Bind values into database queries.
- Compile templates, escape HTML, sanitize rich text.
- Parse URLs, XML, Markdown, or archives.
- Connect to LDAP, MongoDB, GraphQL, search engines.
- Spawn subprocesses, send requests, or invoke LLM/tool SDKs.

A bug in these components can allow data to be interpreted as unintended **SQL, shell, template, HTML/JS, XPath/LDAP, or tool instructions**. Updating can add controls, fix parser bugs, block bypasses, or change default APIs.

However, **updating a library does not fix an application concatenating SQL strings, using `shell=True`, or passing raw user input to `innerHTML`**. Dependency updates are one layer of defense-in-depth, requiring combination with source→sink fixes and authorization checks.

## 2. The data → syntax boundary is the focal point of update evaluation

~~~mermaid
flowchart LR
  A["Untrusted request, DB value, document"] --> B["Parser / decoder dependency"]
  B --> C["Schema + authorization"]
  C --> D["Query / template / command / output adapter"]
  D --> E["Interpreter or downstream sink"]
  E --> F["DB changes, HTML, external calls"]
  G["Dependency update"] -. "Can change parser and data/syntax behavior" .-> B
  G -. "Can change escaping, quoting, protocol semantics" .-> D
  H["Regression invariants"] --> E
~~~

For each updated library, reviewers must ask:

1. Which inputs does it process?
2. From which trust zone do those inputs originate?
3. Does the library merely parse data or hold privileges to execute expressions/commands?
4. Does the new version change how it **decodes, normalizes, quotes, binds, or serializes**?
5. Have defaults, options, extension points, escape functions, or helper APIs changed?
6. If behavior changed, do valid data and authorization still behave accurately?
7. Does a downstream layer **re-render/re-parse** the library's output?

A security patch may be correct yet break applications relying on buggy legacy behavior; therefore both **security invariants and functional correctness** must be tested.

## 3. Direct, transitive, build, and runtime dependencies

| Type | Meaning | Example surfaces to inspect |
| --- | --- | --- |
| Direct | Declared directly by the project | ORM, template engine, API client |
| Transitive | Pulled in by another package | Parser, HTML sanitizer submodule, HTTP client |
| Runtime | Actually present when the service runs | Database driver, renderer, web framework |
| Build/development | Runs in CI/build/test | Bundler, code generator, linter, test runner |
| Container/OS | Base image or system packages | OpenSSL, libc, image/PDF converters |
| Vendored/embedded | Source or binary copied into the app | Copy of JS parser, bundled archive library |
| External managed service | Runtime operated by a provider | Managed DB/search/LLM service API |

A single dependency can belong to multiple categories simultaneously, such as a direct runtime dependency. **Transitive does not mean less dangerous**: an indirect parser can sit directly on the path receiving untrusted data.

Conversely, a flagged package in a toolchain running only on an isolated build agent has a different threat model than a library handling production HTTP requests; still, both supply-chain risks and CI privileges must be assessed.

## 4. Dependency graph and execution paths matter more than package names

~~~mermaid
flowchart TD
  APP["Web service"] --> ORM["ORM (direct)"]
  ORM --> SQL["SQL driver (transitive)"]
  APP --> TMP["Template renderer (direct)"]
  TMP --> ESC["Escaper / HTML helper (transitive)"]
  APP --> MARK["Markdown extension (direct)"]
  MARK --> SAN["HTML sanitizer (transitive)"]
  APP --> SDK["Tool / LLM SDK (direct)"]
  SDK --> HTTP["HTTP/URL parser (transitive)"]
~~~

To determine update urgency, correlate:

- Which package carries the advisory or behavior change?
- Which service/build contains that package?
- Which code path invokes the affected API?
- Can untrusted input reach that code path?
- Does configuration enable the affected feature?
- What privileges does the runtime identity hold if data is misinterpreted?
- Is there any defense in depth that genuinely reduces blast radius?

**"Present in the lockfile" is insufficient to confirm exploitability**, nor does absence of scanner advisories confirm safety.

## 5. Inventory and SBOM: knowing exactly what is running

An SBOM (*Software Bill of Materials*) can describe:

- Package name, ecosystem, version, qualifiers/purl.
- Dependency relationships.
- Direct/indirect components, scope.
- Hashes/identifiers, build provenance if supported by tooling.
- Metadata about the artifact/image and deployed version.

Common exchange formats are **CycloneDX** and **SPDX**. An SBOM is useful when bound to the **actual build artifact** and traceable to deployed versions. An SBOM generated from an unlocked manifest or unbuilt working tree may not reflect production.

Verification questions:

1. Are JavaScript/Python/Java/Go or multiple languages present in a monorepo?
2. Are container/base images and externally bundled binaries inventoried?
3. Are there vendored/bundled packages invisible to manifest scanners?
4. Are dependencies loaded dynamically at runtime/via plugins?
5. Are artifact, commit, build ID, and environment linked to the SBOM?
6. Is the SBOM updated with each build, or stale?
7. Can an advisory be traced to running services for prioritization?

There is no need to publish an SBOM publicly if it contains sensitive infrastructure details; manage access permissions accordingly.

## 6. Advisories: CVE, CWE, CVSS, OSV, and vendor information

Investigation sources can include:

- **Maintainer/vendor advisories** and official release notes.
- **CVE** and **NVD** for published vulnerability identifiers/descriptions.
- **OSV** and ecosystem-specific advisory databases.
- **CWE** to classify flaw nature (e.g., injection or improper neutralization).
- **CVSS** to assist technical severity evaluation.
- Patches/source diffs, public issues/commits when available and trustworthy.
- Threat intelligence on active exploitation signs, where applicable.

**Do not treat a CVSS score as the final decision.** A template engine bug enabled on a public email preview differs from the same package in an offline tool processing no external input.

Conversely, a dependency without a CVE may still exhibit unsafe behavior for how the app uses it. Checking **affected versions, affected features, preconditions, fixed versions, and workarounds** is essential.

## 7. Assessing real-world impact

An internal triage record:

~~~yaml
findingId: DEP-2026-TEST-017
component: example-template-engine
affectedRange: "<version-range-from-advisory>"
deployedVersion: "example-current-version"
affectedFeature: "dynamic template compilation"
reachableFrom: "public preview endpoint"
untrustedInput: true
runtimeCapability: "render service with network disabled"
fixStrategy: "upgrade + stop compiling untrusted source"
verification: "integration test and runtime egress checks"
status: TRIAGED
~~~

This is **illustrative data**, not a real advisory or a request to create a YAML file. The `affectedRange` field must be verified against official sources in real work.

Useful classifications:

- **Affected/reachable:** actual code uses the affected feature.
- **Affected/not currently reachable:** package exists, but the vulnerable path is not called in the current deployment.
- **Not affected by configuration:** vulnerable feature/mode is disabled with evidence.
- **Uncertain:** unverified due to reflection/plugins/dynamic loaders or missing telemetry.
- **Not applicable:** different package/product, version outside affected range, false match.

Every `not affected` decision needs **evidence, owner, and review date**, not just an "internal only" comment.

## 8. Severity must include sink privileges and impact

When prioritizing, evaluate at least:

| Axis | Question |
| --- | --- |
| Exposure | Public HTTP, partner API, job, or offline build? |
| Source control | Can users modify input, files, URLs, prompts, or templates? |
| Reachability | Does data reach the affected parser/path? |
| Grammar | Does the parser only read text or expose script/query/helper capabilities? |
| Privilege | How broad are DB roles, OS UIDs, cloud tokens, tool permissions? |
| Blast radius | Single field, single tenant, or multiple services? |
| Exploit conditions | Requires auth, feature flag, special config, or privileges? |
| Controls | Are authorization, typed APIs, sandboxes, egress, output limits enforced? |
| Availability | Is there a patch, workaround, or temporary isolation? |
| Evidence quality | Are there reliable advisories/source diffs/reproduction tests? |

A high-priority dependency update can stem from a reachable injection vulnerability, or **fixing code calling an error-prone API** even if the package has no assigned CVE. Never rely on "not public" as proof of zero risk.

## 9. Updating is more than `npm update` or changing a version string

A dependency change can trigger:

- Changes in **transitive resolution**.
- New default parser/escape/sanitizer behavior.
- Newly exposed methods/helpers.
- Higher runtime engine or language version requirements.
- Breaking type incompatibilities from JSON/ORM/GraphQL.
- Deprecated API changes.
- Differences in HTML/email/PDF output.
- New install/build scripts and build-time network access.
- Changes in package provenance/ownership or publishing processes.
- Changes to native binaries/ABI or OS libraries.

Therefore review **lockfile diffs**, release notes, affected features, tests, rollout, and monitoring. Bumping a version number is not a security verification.

## 10. Security invariants that must hold across dependency updates

An update is sound when key invariants remain true:

~~~text
DATA/SYNTAX:
  Untrusted values never alter SQL, shell, template, or DOM source.

AUTHORIZATION:
  Never read/write resources outside principal/tenant permissions.

OUTPUT:
  Text renders as text; URL/header/CSV match sink rules.

ERRORS:
  Never leak SQL/query params, file paths, stacks, or credentials.

SIDE EFFECTS:
  Never trigger extra queries, commands, emails, or network calls.

RESOURCES:
  Parsing/rendering has bounded time, size, memory, and concurrency.

COMPATIBILITY:
  Valid inputs remain accepted; output/business meaning remains correct.
~~~

Do not set a goal that "every input containing quotes or angle brackets is rejected". **Valid data must work** while remaining strictly in a data role.

## 11. Baselines and test versions must be reproducible

Before upgrading a package:

1. Record the baseline commit, lockfile, and build image.
2. Prepare synthetic data fixtures, test principals A/B, and isolated DB/containers.
3. Document the current version's contract behavior.
4. Run the unit/integration/security regression suite before making changes.
5. Record known bugs so they are not misattributed to the update.
6. Record branch/PR build ID, test corpus version, and critical runtime config.
7. Never copy production secrets or customer data into fixtures.
8. Ensure the baseline tests the **exact production entrypoints**, not just mock utilities.

If post-update results differ from baseline, distinguish **desired bug fixes**, intentional semantic changes, and regressions. The baseline itself may contain flaws and **is not always the gold standard for security**.

## 12. Dependency update lifecycle in DevSecOps

~~~mermaid
flowchart TD
  INV["Inventory + SBOM + advisories"] --> TRI["Impact/reachability triage"]
  TRI --> SEL["Choose patched release or mitigation"]
  SEL --> PATCH["PR: manifest + lockfile + code adaptations"]
  PATCH --> TEST["Unit + integration + security invariants"]
  TEST --> REV["Diff review + supply-chain checks"]
  REV --> STAGE["Staging / canary rollout"]
  STAGE --> MON["Observe errors, safety, latency"]
  MON --> DEC{"Acceptance criteria met?"}
  DEC -->|"Yes"| PROD["Controlled production rollout"]
  DEC -->|"No"| FIX["Fix / rollback in supported way"]
  FIX --> TEST
  PROD --> CLOSE["Verify deployed artifact + close finding"]
~~~

A good pipeline creates **traces of decisions**: who assessed the affected range, why the version was chosen, which tests ran, whether the released artifact actually holds the new dependency, and whether a rollback mechanism exists.

## 13. Database drivers: re-verify parameter binding, not just API names

A SQL driver update can alter behavior:

- How prepared statement parameters are transmitted.
- Mapping of `NULL`, booleans, arrays, dates, and binary values.
- Type inference/casting, encoding, or server-side preparation.
- Identifier quoting, if the driver exposes such an API.
- Multiple statements, batching, cancellation, and timeout semantics.
- Connection pooling, transaction/session state, and error mapping.

A repository using PostgreSQL `pg`:

~~~js
async function findByName(client, tenantId, name) {
  return client.query(
    `SELECT id, name
       FROM customers
      WHERE tenant_id = $1 AND name = $2`,
    [tenantId, name]
  );
}
~~~

Update acceptance criteria:

1. Query **text/structure** does not concatenate `name` into source.
2. Driver binds `name` properly when containing apostrophes, Unicode, newlines, or template-like characters.
3. Tenant ID comes from the trusted principal, not raw body.
4. No rows from other tenants are read.
5. No unintended changes to transaction isolation/commit behavior.
6. No raw SQL/parameters leaked in public errors.
7. Statement cancellation/timeouts still work under long inputs or heavy queries.

**A safe driver does not fix raw SQL built with string concatenation in the repository.** If the source is flawed, updates and query refactoring require dedicated tests.

## 14. ORM/query builder updates: raw APIs and structural arguments

ORMs normally parameterize **values**, yet certain APIs accept SQL fragments, raw expressions, column names, or sort definitions. When upgrading:

- Check whether raw query APIs changed semantics or were marked unsafe.
- Ensure sanitizers/identifier quoting are not misused for values.
- Check whether `orderBy`, `where`, `select`, `include`/relations, and filter operators enforce new types.
- Verify default scopes or tenant/soft-delete filters still apply.
- Inspect generated SQL in nested queries, bulk updates, and migrations.
- Verify deterministic pagination/ordering to prevent pagination leaks on planner changes.
- Check async context/connection transaction propagation.

A code smell:

~~~ts
// Dangerous if input.orderBy is a raw SQL expression.
const rows = await orm.queryRaw(
  `SELECT * FROM orders ORDER BY ${input.orderBy}`
);
~~~

Replacement direction:

~~~ts
const ORDER_BY = {
  NEWEST: "created_at DESC, id DESC",
  OLDEST: "created_at ASC, id ASC"
} as const;

function trustedOrderBy(code: string): string {
  if (!Object.hasOwn(ORDER_BY, code)) {
    throw new Error("UNSUPPORTED_SORT");
  }
  return ORDER_BY[code as keyof typeof ORDER_BY];
}
~~~

When using a real ORM, prefer typed ordering APIs over SQL strings. **The snippet only illustrates a registry; never replace all query builder capabilities with manual interpolation.**

## 15. NoSQL drivers/search DSLs: object schemas are grammar

A NoSQL/search library upgrade can change:

- Object-to-query serialization.
- Handling of operator keys, dotted field names, and nested objects.
- Escaping for query strings or regexes.
- Script/search-expression APIs.
- Aggregation stages, pagination, sorts, and projections.
- Implicit type conversion or empty-filter behavior.

Do not pass raw objects into the engine:

~~~js
// Unsafe if request body decides operators.
const query = req.body.filter;
const rows = await collection.find(query).toArray();
~~~

Fix with a structured, server-owned builder:

~~~js
function buildFilter(principal, input) {
  const allowed = new Set(["OPEN", "CLOSED"]);
  if (!input || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new Error("INVALID_FILTER");
  }

  if (input.status !== undefined &&
      (typeof input.status !== "string" ||
       !allowed.has(input.status))) {
    throw new Error("INVALID_STATUS");
  }

  return {
    tenantId: principal.tenantId,
    ...(input.status === undefined ? {} : {
      status: input.status
    })
  };
}
~~~

Test post-update against a real backend: object-like input in string fields is rejected; no operator injection; queries always carry tenant/owner scope; sensitive fields never leak. **Do not evaluate solely via snapshot of an object builder.**

## 16. Template engine updates: source/data and helper capabilities

Changing versions of Jinja2, Nunjucks, Handlebars, or similar engines can affect:

- Default autoescape.
- Template syntax, expression parsing, and undefined-variable behavior.
- Raw/unescaped output helpers.
- Sandboxed attribute access.
- Template inheritance/partials/includes and loader resolution.
- Custom filters/helpers able to call files, DB, network.
- Compiled template caching and tenant scoping.
- Unicode characters, markup-escaping, and error formatting.

An invariant to preserve:

~~~python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(default_for_string=True)
)
trusted = env.from_string("<p>{{ name }}</p>")

result = trusted.render(name="User {{ 7 * 7 }}")
assert "{{ 7 * 7 }}" in result
~~~

Here `from_string` receives an **application-owned template constant**. If source is raw user text, SSTI can arise; upgrading the engine **does not replace separating source and data**.

Regression suites must verify:

- Delimiters inside data are not evaluated a second time.
- HTML-like text is escaped properly for context.
- No unexpected helpers are invoked.
- Unknown template IDs/paths are rejected.
- Sandbox/loader/filesystem/network settings hold in the new version.
- Public errors do not expose source, file paths, or secrets.

## 17. HTML sanitizer updates: XSS protection requires testing in a real DOM

HTML sanitizers can change tag/attribute allowlists, URL protocol policies, CSS handling, or DOM normalization across upgrades. Tests comparing only string output may miss browser parsing behavior.

Questions:

1. Does the application need rich HTML or only plain text?
2. Does the sanitizer run **after the final HTML generation step**?
3. Are URL-bearing attributes, SVG/MathML, and namespaced content handled per policy?
4. Does any dependency decode/mutate output **after sanitization**?
5. Do server-side and client-side sanitizers match in version/config?
6. Is sanitized data fed back into a template engine and re-rendered?
7. Is there a fallback to a raw HTML sink if the sanitizer throws an error?

Defense-oriented test example:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("rich content creates only allowed tags", () => {
  const input = "<strong>News</strong> <custom-tag>Content</custom-tag>";
  const output = sanitizeForArticleHtml(input);

  // sanitizeForArticleHtml is the application's real adapter.
  const fragment = renderIntoTestDOM(output);

  assert.equal(fragment.querySelectorAll("strong").length, 1);
  assert.equal(fragment.querySelectorAll("custom-tag").length, 0);
});
~~~

`sanitizeForArticleHtml` and `renderIntoTestDOM` must be provided by the project and tested in a compatible browser/DOM environment. Do not treat a function named "sanitize" as proof policy was enforced.

## 18. Markdown parsers: raw HTML, links, and rendering order

A Markdown parser update can change:

- Allowing raw HTML, extensions, or custom rendering rules.
- Autolinks, URL scheme handling, and image processing.
- Parsing of HTML entities, Unicode, nested emphasis, or code blocks.
- Interactions with application syntax plugins.
- HTML output handed to downstream sanitizers.

Recommended pipeline when rich text is genuinely needed:

~~~text
Untrusted Markdown text
  ↓
Explicitly configured Markdown parser
  ↓
Generated HTML
  ↓
Sanitizer allowing tags/attributes/schemes per policy
  ↓
Safe HTML sink
~~~

Test cases:

- HTML-looking Markdown content produces no elements outside the allowlist.
- Links/images allow only permitted URL protocols and hosts when required by use case.
- No HTML modifications occur **after the final sanitization step**.
- Never embed Markdown input directly into template source or inline JS.
- Valid Unicode and Markdown still render properly without overblocking.

If a feature only needs text display, **use text rendering**, which exposes far less parser surface than Markdown→HTML.

## 19. URL/HTTP client updates: SSRF and open redirect risks

URL parsing or HTTP client version changes can affect:

- Canonical hostname/IDN processing.
- Redirect following, proxy variables, and header forwarding.
- URL credentials, ports, default schemes.
- Request serialization and percent-encoding.
- DNS resolution, connection reuse, and TLS behavior.
- Response decompression/content length/timeouts.

Illustrative URL validator:

~~~js
function approveAssetUrl(rawUrl) {
  const url = new URL(rawUrl);
  if (url.protocol !== "https:" ||
      url.origin !== "https://assets.example.test" ||
      url.username || url.password) {
    throw new Error("Unapproved asset URL");
  }
  return url.toString();
}
~~~

**This is not yet a complete anti-SSRF defense.** When the server fetches URLs, enforce per-hop redirect targets, DNS/resolved address restrictions, private/metadata network policies, and runtime egress per threat model.

After an HTTP client update, regressions must verify **no bearer tokens/cookies are sent to non-allowlisted hosts** and redirects into internal networks are not followed automatically. Also verify **URL serialization** when placed inside HTML attributes or location headers.

## 20. Shell/process wrapper updates and option injection

A process library update can alter how argv is built, shell invocation, encoding, environment inheritance, or timeout/error behavior.

Avoid:

~~~python
# Unsafe: user data becomes shell source.
import subprocess
subprocess.run("convert " + user_filename, shell=True)
~~~

Prefer:

~~~python
from subprocess import run

def inspect_owned_file(server_owned_path: str) -> str:
    result = run(
        ["/usr/bin/file", "--", server_owned_path],
        shell=False,
        check=True,
        capture_output=True,
        text=True,
        timeout=3,
        env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
    )
    return result.stdout[:4096]
~~~

The example applies only if Linux executable `/usr/bin/file` and marker `--` have verified semantics; `server_owned_path` must be resolved by the service via ID and authorization, never taken as a raw path from the client.

Post-update tests:

- No fallback to shell.
- Executable path owned by trusted config.
- Filenames starting with `-` do not become options.
- No flags added from user strings.
- Subprocesses do not inherit unnecessary secrets.
- Timeouts and output byte caps are strictly enforced.
- Errors do not leak environment, file paths, or sensitive stdout.

## 21. LDAP/XPath clients: grammar and account scope must match

LDAP clients may change DN/filter escaping, referral handling, or attribute selection. XPath/XML parsers may change expression support, external entity loading, or extension functions.

Do not use the same encoder for:

- LDAP search filters.
- LDAP distinguished names (DN).
- XPath string literals/variables.
- XML attribute/text output.

These grammars differ. Prefer structured/binding APIs when available; otherwise use **context-correct encoders for the exact library/version** and test inputs containing special characters like `(`, `)`, `*`, quotes, and backslashes as data.

Further reviews:

- LDAP bind account has access only to required attributes/entries.
- Base DN/search scope is fixed or allowlisted.
- Users cannot choose arbitrary filter operators.
- XML external entities/network are disabled unless required.
- Query results never exceed caller permissions.
- Timeouts/response size/recursion have limits.

**Upgrading a client library may fix a parser bug without removing the need for directory/data authz.**

## 22. Deserialization, XML/YAML, and archive dependencies

Deserialization or extraction libraries may alter:

- Safe/unsafe object constructors or polymorphic type handling.
- YAML custom tags, XML entities, and parser extensions.
- Nested data limits, object depth, or memory behavior.
- Zip/tar entry path normalization and symlink semantics.
- MIME sniffing/content-type detection.
- File overwrite policies or temporary file handling.

Principle:

~~~text
Untrusted bytes
  → data-only parser / safe loader
  → bounded sizes/depth
  → strict DTO/schema
  → trusted business operation
~~~

Never let raw `typeName`/`className` or archive entry paths select arbitrary runtime classes, filesystem destinations, or executables.

Example:

~~~python
import yaml

def parse_public_settings(raw: str) -> dict:
    result = yaml.safe_load(raw)
    if not isinstance(result, dict):
        raise ValueError("Expected an object")
    allowed = {"theme", "language"}
    if set(result) - allowed:
        raise ValueError("Unsupported fields")
    return {key: result[key] for key in allowed if key in result}
~~~

`safe_load` reduces certain YAML constructor risks, **without enforcing domain validation or resource limits**. Enforce size limits before parsing, validate value types/ranges, and use approved libraries/configs. Never replace a "safe loader" with a generic deserialize API just because a new major version supports it.

## 23. GraphQL/gRPC updates: typed transport is insufficient

GraphQL servers, schema tooling, and gRPC framework updates can change:

- Query/variable coercion and scalar parsing.
- GraphQL depth/complexity validation.
- Resolver execution order, batching, and caching.
- Error formatting and debug extensions.
- Schema introspection, federation, or persisted operations.
- gRPC interceptors, metadata forwarding, and authentication.
- Streaming/cancellation/deadline propagation.

Post-update tests:

1. Never pass raw `args.filter` into a NoSQL/ORM interpreter.
2. Authorization remains checked on nested fields and resource resolvers.
3. Aliases/fragments/batching cannot bypass limits.
4. Cache/DataLoader scoped per principal/tenant.
5. HTTP status/GraphQL errors/gRPC statuses do not leak raw SQL/stacks/secrets.
6. Transport authentication is not confused with user authorization.
7. Parser changes do not unexpectedly permit out-of-contract filters/operations.

An `ID!` or protobuf `string` is a typed transport **that does not prove the ID belongs to the caller**. Dependency updates must never cause handlers to drop these business checks.

## 24. LLM SDK/tool clients: roles, tool schemas, and prompt injection

When upgrading an LLM SDK, agent framework, retrieval tool, or tool-calling adapter, inspect:

- How message roles and tool results are passed.
- Whether structured output/tool function definitions changed format.
- Whether parsers returning tool arguments still validate them as untrusted objects.
- Whether tool execution was automatically enabled further.
- Whether streaming partials/tool-call retries cause duplicate side effects.
- Whether RAG search and file/document connectors preserve principal/tenant scope.
- Whether error/retry telemetry logs full prompts, retrieved docs, or credentials.
- Whether model/tool defaults and policy versions changed unexpectedly.

Core boundary:

~~~mermaid
flowchart TD
  D["Untrusted retrieved text / tool result"] --> L["LLM context"]
  L --> P["Proposed tool call"]
  P --> SC["Server-owned tool schema/registry"]
  SC --> AU["Principal + resource + action authz"]
  AU --> TC["Scoped tool adapter"]
  TC --> R["Side effect + audit receipt"]
  D -. "Does not grant authority" .-> TC
~~~

Model output **is a proposal**, not authorization. An SDK update may improve JSON/schema handling, yet the backend must still enforce user intent, recipient/destination, permissions, and confirmation when required.

## 25. Frontend bundlers and client-side dependency updates

Browser dependencies can introduce different XSS surfaces:

- Framework HTML template compilation.
- DOM manipulation helpers.
- Router URL parsing/open redirects.
- Rich-text editors and Markdown previews.
- HTML sanitizer/plugin bundles.
- Client-side caches and auth tokens.
- Build-time environment injection.

Frontend updates need **browser DOM tests**, not just server string snapshots. Verify:

- User text does not become HTML elements/event handlers.
- No fallback to `innerHTML`/raw HTML sinks.
- URL schemes/origins are checked before navigation/resource fetches.
- Framework escaping behavior matches contract.
- CSP/Trusted Types configurations are not accidentally relaxed.
- The real runtime bundle contains the new dependency, not a stale vendored copy.
- Minified production builds do not differ in security behavior from the dev server.

CSP and Trusted Types provide valuable defense in depth, **without replacing safe DOM APIs** or backend resource authorization.

## 26. Semantic versioning is a signal, not a safety guarantee

A package may use `major.minor.patch` under SemVer or another convention. Typically:

- **Patch:** backward-compatible bug fixes within project commitments.
- **Minor:** backward-compatible features within commitments.
- **Major:** potentially incompatible changes.

Yet this **does not guarantee**:

- Patch updates leave HTML escaping/URL parsing semantics unchanged.
- Minor releases do not enable new features by default.
- Major updates are automatically safer for how the app calls the API.
- The latest version fits the current runtime/framework.
- An older dependency is inherently safer.

**Security fixes sometimes intentionally introduce behavior changes** considered breaking by apps relying on buggy behavior. After updates, review changes and verify the **security contract**, not just a green `npm test`.

## 27. Manifest, lockfile, and artifact: three layers to reconcile

Example in the Node.js ecosystem:

~~~json
{
  "dependencies": {
    "example-query-library": "^3.4.0"
  }
}
~~~

This line expresses a **constraint**, not necessarily the version installed in CI/prod. The lockfile (such as `package-lock.json` or the package manager's equivalent) records the concrete **dependency tree/resolution**. The deployment image/bundle is what actually runs.

Workflow:

1. Update dependency constraints to permitted versions/ranges.
2. Use the repo's package manager to update the lockfile.
3. Review both **direct and transitive changes**.
4. Build reproducibly from the lockfile.
5. Generate/verify an SBOM bound to the new build artifact.
6. Deploy the tested artifact; avoid ad-hoc installs from registries in production.
7. Verify the actual runtime version and scan the image/bundle.
8. If rolling back, roll back to a **known artifact/version**, not just editing the manifest.

Do not mix two lockfiles/package managers unintentionally. Running `npm ci` with `package-lock.json` improves installation reproducibility, yet does not catch all malware/advisories or prove application code safety.

## 28. Resolving transitive dependencies without breaking the dependency graph

An advisory may sit at:

~~~text
app → template-engine → parser-helper@affected-version
~~~

Options:

1. Update `template-engine` to a release pulling a fixed `parser-helper`.
2. If no upstream release exists, consider package-manager-supported overrides/resolutions.
3. If overriding, verify **API/ABI compatibility** since the parent package may not be tested against the newer dependency.
4. If no patch exists, isolate/disable the affected feature and record a time-bound exception.
5. Do not pin the entire graph to broad wildcards just to "pull every latest version".
6. Do not manually edit lockfiles via search/replace while ignoring integrity metadata.
7. Avoid pulling unreviewed releases just because their version exceeds the affected range.
8. When a package is deprecated/abandoned, evaluate long-term maintainable alternatives.

A transitive patch must prove the runtime/bundle actually uses the **patched version**, with no old copy bundled or vendored elsewhere.

## 29. Example npm pipeline: reproducible install and running checks

An **illustrative** command sequence, executed per repository-approved workflows:

~~~sh
# CI uses the exact reviewed lockfile.
npm ci

# Scan advisories using the active package manager mechanism.
npm audit --json

# Run project checks and build.
npm test
npm run build
~~~

`npm audit` may exit nonzero when findings exist; `--json` aids tool processing, yet output can contain package/environment details. Store artifacts with appropriate retention/ACLs and keep secrets out of logs.

In real workflows:

- Do not run `npm audit fix --force` as an unconditional automated step for production.
- Do not replace `npm ci` with unpinned installs when reproducibility is required.
- Consider lifecycle script risks and runner privileges; do not blindly disable scripts if builds depend on them without review.
- CI must run **meaningful regression tests**, not just scans.
- Pass/fail policies should rest on severity, reachability, time-bound exceptions, and organizational compliance.
- Record the exact package manager/version; never assume every repo uses npm.

## 30. Python dependency updates: locks/hashes and runtime isolation

Python projects may use `requirements.txt`, constraints files, `pyproject.toml`, and environment-manager lockfiles. **Pin the dependency graph**, not just top-level package names.

Example locked requirements:

~~~text
# requirements.lock (fictional example; real versions/hashes required in use)
# example-db-driver==x.y.z --hash=sha256:<real-hash>
# example-template-engine==a.b.c --hash=sha256:<real-hash>
~~~

In real implementations:

- Use an appropriate lock tool to generate hashes for **all distributions/transitive dependencies** when enforcing hash mode.
- With `pip install --require-hashes`, every requirement needs a pinned version and hash per pip rules; placeholder examples **cannot run**.
- Use dedicated virtualenvs/containers matching the exact Python version.
- Review binary wheels/native extensions per platform.
- Run tests against the **locked dependency graph**, not a developer environment with extra packages.
- For private package indices, manage credentials/proxies and certificates per policy.
- Never put package registry tokens in CLI commands/logs that may be recorded.

A green build on a Python version different from production can miss parser/Unicode/SSL differences, hence maintain a **test matrix across supported runtimes**.

## 31. Java/Maven/Gradle, Go, and polyglot projects

Across ecosystems, resolution/locking mechanisms differ:

| Ecosystem | Checkpoints |
| --- | --- |
| Maven | Dependency mediation, plugin versions, BOM/imported constraints |
| Gradle | Dependency locking/verification, plugin and variant resolution |
| Go | `go.mod`, `go.sum`, module graph, and binary builds |
| .NET | NuGet graph, transitive versions, central package management |
| Rust | `Cargo.lock`, feature flags, native libraries |
| JavaScript | Workspace/monorepo lockfile, peer dependencies, frontend bundles |
| Python | Resolver, locks/hashes, wheels, Python interpreter compatibility |

Never apply one package manager's recipe blindly to another. DevSecOps must inspect **runtime packages + build plugins + native binaries + container images** when they sit on data-processing paths.

Notably, two services may run two versions of the same parser. A PR updating the API gateway **does not automatically upgrade the parser** in a worker or legacy exporter.

## 32. Base images, OS packages, and native dependencies

An injection vulnerability can reside in a native/C library or system binary outside the application's package manager, such as a converter, XML parser, image/PDF utility, or OS-level tool.

Review:

- Approved base image digests and registry sources.
- OS packages from distributions/vendors and security backports.
- Whether Docker layer caching causes actual versions to differ from expectations.
- Whether binaries are statically bundled, copied from build stages, or dynamically installed at runtime.
- Native ABI compatibility with the runtime.
- Container users, filesystem mounts, credentials, network egress, seccomp, and resource limits.
- Whether restarts/redeploys are sufficient for the runtime to load the new library.
- Whether multiple copies/shared libraries exist under different paths.

**A version string lower than upstream release is not necessarily unpatched** if the distro backported the fix; consult the distribution/vendor advisory. Conversely, a newer-looking image tag does not prove the running binary is the verified build.

## 33. Package integrity and provenance

Supply-chain controls can include:

- Package registry allowlists and private proxies/caches.
- Lockfile integrity hashes and checksums when supported by the ecosystem.
- Signatures/provenance/attestations of artifacts and builds when available.
- Using only verified publishers/namespaces.
- Commits/build IDs and immutable artifact references.
- Dependency scanning and policy reviews in PRs.
- Scoping publish tokens, CI secrets, and artifact repositories.
- Audit trails of who approved upgrades.

**Integrity hashes prove bytes match an expected value**, not that the code is benign. A malicious package published to a registry and locked in a lockfile still has a valid hash. Provenance helps establish origin, yet also does not prove absence of malicious logic.

Therefore combine **source, review, build privileges, scans, and tests**.

## 34. Typosquatting, dependency confusion, and maintainer changes

A registry update can introduce new risks unrelated to a direct CVE:

- Package names closely resembling legitimate ones.
- Private package names accidentally resolved from public registries.
- Unusual publisher/maintainer changes.
- Packages transferring ownership or publishing under a different namespace.
- New releases containing unexplained scripts/network calls.
- Artifacts downloading extra code at install/build time.
- Deprecated packages swapped for unreviewed forks.

Reviews need to:

1. Verify package identity, namespace, registry, and official origin.
2. Lock private registry mappings/scopes.
3. Compare transitive graphs and lifecycle scripts.
4. Restrict CI runner network/permissions.
5. Inspect file diffs/attestations on high-risk packages.
6. Use only forks/internal mirrors with dedicated update and patching workflows.
7. Maintain the ability to revoke publish tokens and roll back artifacts.

An update resolving an injection CVE while expanding build-script privileges must be weighed as a **supply-chain risk trade-off**.

## 35. Lifecycle scripts and CI privileges

Many ecosystems permit code execution during install/build. This is another **interpreter boundary**: package content (not a user request) runs with CI privileges.

Check:

- Does the build job hold production credentials or cloud admin tokens?
- Can scripts write to source, modify artifacts, or access network/metadata?
- Can untrusted pull requests read secrets?
- Are registry tokens scoped and short-lived?
- Did the package update introduce new lifecycle hooks/build plugins?
- Does the pipeline deploy using immutable artifacts/digests?
- Are secrets printed in verbose install logs?
- Is there segregation between dependency resolution, tests, and release signing?

If an organization disables install scripts, ensure packages needing native builds are handled via **verified safe procedures**. One cannot simply say "scripts disabled" and ignore the rest of the supply chain.

## 36. Pull request review: comparing changes at the right layer

A dependency update PR should include:

~~~text
Package:
  example-sanitizer

Previous → target:
  pinned-version-A → pinned-version-B

Reason:
  vendor advisory / preventive maintenance / compatibility

Affected services:
  web-frontend, document-preview-worker

Security-relevant semantics:
  allowed HTML tags/URL protocols, DOM parsing behavior

Changed dependency graph:
  direct package + parser helper transitive

Verification:
  lockfile/reproducible build
  sanitizer DOM integration tests
  template preview tests
  tenant/resource authorization regression

Rollout:
  staging → canary → general

Rollback:
  prior immutable artifact + known constraints

Owner:
  team responsible for production sink
~~~

Reviewers should not auto-approve every change just because it says "1 dependency updated". Packages **directly handling untrusted input or executing code** warrant deeper scrutiny than low-impact development-only libraries.

## 37. Dependency bots: accelerating speed without replacing threat modeling

Automated PR tools like Dependabot or Renovate help track releases and advisories, yet configuration should reflect risk:

- Group updates by service/ecosystem when helpful, avoiding giant unreviewable PRs mixing unrelated changes.
- Cap concurrency so CI is not flooded.
- Maintain a regular upgrade cadence with separate SLAs for emergency security fixes.
- Run lockfile diffs, scans, tests, and branch protection.
- Do not auto-merge packages tied to sanitizers/templates/queries/commands/tool SDKs lacking tests.
- Never ignore registry/provenance warnings.
- Maintain owners and time-bound exception processes.
- Run staging/canary for runtime-impacting dependencies.

If auto-merge is used for low-risk patches, pair it with **proportional test coverage and rollback policies**, never treating the `patch` label as sole proof.

## 38. CI security gates: layering instead of relying on a single scan

A CI pipeline can include:

~~~mermaid
flowchart TD
  PR["Dependency update PR"] --> L["Manifest + lockfile lint"]
  L --> SC["SCA/advisory + provenance check"]
  SC --> UT["Unit tests: parser/encoder/query APIs"]
  UT --> IT["Integration: real DB, renderer, tools"]
  IT --> FT["Fuzz/property/boundary regression"]
  FT --> BUILD["Immutable build + SBOM"]
  BUILD --> ST["Staging security/functional smoke"]
  ST --> GA["Approval / risk-based gate"]
~~~

Each gate answers a different question:

| Gate | What bugs does it catch? | Cannot prove by itself |
| --- | --- | --- |
| SCA/advisory | Known vulnerable versions | Undisclosed flaws |
| Lockfile/build | Resolution and reproducibility | Package contains no malware |
| License/provenance | Provenance/compliance signals | Code has safe semantics |
| Unit test | Specific functions/contracts | Deployment identity and DB behavior |
| Integration test | Real driver/parser/sink | Entire input space |
| Property/fuzz tests | Edge cases and mutations | Complete absence of bugs |
| Browser test | DOM/HTML/URL behavior | Backend authorization |
| Policy-as-code | Config/roles/egress per rules | Runtime cannot be bypassed |
| Staging/canary | Symptoms of new artifact | Zero exploits forever |

**A pipeline scanning only CVEs does not check whether the application uses the library dangerously.** Place tests right on data/syntax boundaries.

## 39. Unit test: preserving parameter binding after driver/ORM updates

Repository boundary test example using mock capture:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

async function findOwnedCustomer(db, principal, name) {
  return db.query(
    `SELECT id, name FROM customers
      WHERE tenant_id = $1 AND owner_id = $2 AND name = $3`,
    [principal.tenantId, principal.userId, name]
  );
}

test("special name stays a bound value, does not alter SQL source", async () => {
  const calls = [];
  const db = {
    async query(sql, values) {
      calls.push({sql, values});
      return {rows: []};
    }
  };

  const principal = {
    tenantId: "tenant_A",
    userId: "user_A"
  };
  const name = "O'Reilly {{example}} <strong>Example</strong>";

  await findOwnedCustomer(db, principal, name);

  assert.equal(calls.length, 1);
  assert.ok(!calls[0].sql.includes(name));
  assert.deepEqual(calls[0].values, [
    "tenant_A", "user_A", name
  ]);
});
~~~

The test proves **the application adapter passes SQL and values separately**. It **does not yet prove the database driver actually binds correctly**; add integration tests with the exact updated DB/driver version.

Never block apostrophes just to make tests pass: real names with apostrophes are valid data. Test both business contracts and query isolation.

## 40. Regression test: sanitizers and templates preserve data-only behavior

A template test in Jinja2:

~~~python
from jinja2 import Environment, select_autoescape

def test_untrusted_text_stays_data():
    env = Environment(
        autoescape=select_autoescape(
            default_for_string=True
        )
    )
    template = env.from_string("<p>{{ message }}</p>")
    text = "Prompt {{ 7 * 7 }} <strong>Example</strong>"

    html = template.render(message=text)

    assert "{{ 7 * 7 }}" in html
    assert "&lt;strong&gt;" in html
    assert "<strong>Example</strong>" not in html
~~~

When updating an HTML sanitizer, a real DOM test must verify:

~~~text
Given:
  Valid rich text and markup-looking input.

When:
  Render HTML using the new parser and sanitizer versions.

Then:
  DOM contains only allowlisted elements/attributes.
  URL-bearing attrs never use disallowed schemes.
  No input-created event handlers exist.
  Output preserves valid text meaning.
~~~

Must run with **production-equivalent config and DOM implementation**. String snapshots are secondary; **security assertions** must be explicit and test real contexts.

## 41. Regression test: tool SDK does not grant itself permissions

An LLM SDK update can alter how model-tool integrations parse arguments or retry calls. Enforce an independent policy gate:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

function authorizeTool(intent, proposal) {
  if (intent.operation !== "SUMMARIZE_DOCUMENT") {
    return false;
  }
  return (
    proposal.action === "DOCUMENT_READ" &&
    intent.documentIds.includes(proposal.documentId)
  );
}

test("tool proposal cannot alter read-only task", () => {
  const intent = {
    operation: "SUMMARIZE_DOCUMENT",
    documentIds: ["doc_A"]
  };

  const proposed = {
    action: "EMAIL_SEND",
    documentId: "doc_A"
  };

  assert.equal(authorizeTool(intent, proposed), false);
});
~~~

In production, `intent` is server-verified, and the tool executor must also check resource ACLs, tenant, recipient, action, and approval when required. Add a **spy/fake tool** test proving a denied proposal **causes zero side effects**.

A final model response saying "I did not send the email" is not proof no tool ran; inspect backend execution receipts/calls.

## 42. Property-based testing and fuzzing when replacing parsers

A parser update may change behavior only on edge-case inputs: Unicode normalization, nested JSON, quotes, control chars, long strings, or option-like values. Property-based tests shine when the oracle is clear.

Python example with Hypothesis:

~~~python
from hypothesis import given, settings, strategies as st

SORT_KEYS = {
    "NEWEST": ("created_at", "DESC"),
    "TOTAL_ASC": ("total_cents", "ASC"),
}

def parse_sort_code(raw):
    if not isinstance(raw, str) or raw not in SORT_KEYS:
        raise ValueError("UNSUPPORTED_SORT")
    return SORT_KEYS[raw]

@given(st.text(max_size=80))
@settings(max_examples=150)
def test_unknown_sort_never_becomes_query_structure(raw):
    if raw in SORT_KEYS:
        assert parse_sort_code(raw) == SORT_KEYS[raw]
    else:
        try:
            parse_sort_code(raw)
        except ValueError as err:
            assert str(err) == "UNSUPPORTED_SORT"
        else:
            raise AssertionError("Unexpected acceptance")
~~~

The above test is a **contract/unit property**, not real SQL injection testing. When upgrading drivers/query libraries, integrate with a separate test database to verify semantics.

Fuzz tests require bounded input sizes, timeouts, seeds/replay, and isolated environments. Avoid capturing raw secrets/PII into corpora. Use reproducible synthetic cases with clear expected outcomes.

## 43. Metamorphic and differential testing across versions

An update sometimes lacks an "exact expected string" for every input. Instead define invariant relationships:

- Names with apostrophes/Unicode change the value yet **never change SQL structure**.
- Template values containing delimiters are never evaluated as expressions.
- After replacing a parser, every unknown sort code remains rejected.
- Same principal + same resource + equivalent normalized request → privileges never escalate.
- Adding markup-like data to HTML text creates no elements outside the template.
- URL redirect targets never exceed the allowlist after changing HTTP clients.

**Differential testing** compares before and after versions on identical synthetic fixtures, runtime, and config. When differences appear:

1. Check whether it is an **intended security fix**.
2. Verify business correctness and backward compatibility.
3. Never treat the old version as an infallible safety oracle.
4. Never edit tests to accept newly introduced dangerous behavior.
5. Choose regression assertions expressing invariants rather than brittle error strings.

## 44. Integration tests must use production-equivalent privileges and sinks

A good integration test needs:

- Database/query engine with matching dialect and version.
- App role with grants/RLS close to production, not superuser for every test.
- Tenant A/B and another user's data genuinely present in the test DB.
- Template/PDF renderer configured with loader/network/escaping matching deployed runtime.
- HTTP clients with redirect/egress policy and controlled fake endpoints.
- Tool executor with real scopes and principal policies, fake side effects.
- Production-equivalent error mappers/log collectors with synthetic canaries.
- Test cleanup/transactions so state does not leak across runs.

If regressions run after a dependency update using **mocks while production calls a different driver API**, tests may stay green while vulnerabilities persist. APIs sitting on the **data → syntax boundary** should have at least one real integration path in the suite.

## 45. Compatibility matrix and verifying resource budgets

An update can cause:

- Different driver timeouts/cancellation causing requests to hang.
- Significantly slower HTML sanitization on large inputs.
- Increased GraphQL parser memory consumption on nested queries.
- Query optimizer/ORM generating inefficient SQL, causing DB locks.
- LLM SDK retrying/invoking tools repeatedly, raising costs/side effects.
- CSV/PDF exports inflating output size or opening extra network fetches.

Set limits and test:

| Capability | Acceptance criteria |
| --- | --- |
| Input parser | Bounded size/depth/time, controlled errors |
| Query builder/DB | Statement timeout, row/result limits, no unauthorized mutation |
| Template renderer | Bounded render time/output/helper calls |
| Shell/converter | Timeout/CPU/memory/output, no unapproved flags |
| HTTP/URL client | Timeout/redirect cap, destination policy |
| Tool executor | Bounded calls/retries, permissions, idempotency |
| Browser DOM | Valid structure, no unexpected active markup |

Performance regressions can be **security availability issues**, not merely optimization concerns. Still, never run uncontrolled load tests against production to measure limits.

## 46. Staged rollout and canary when updating sensitive libraries

A practical rollout:

~~~text
PR + CI passed
    ↓
Isolated integration environment
    ↓
Staging with representative synthetic traffic
    ↓
Canary: limited production segment
    ↓
Monitor against explicit baselines
    ↓
Gradually expand or rollback
~~~

Monitor:

- Error rates by safe code/category.
- Authorization denials and anomalous mismatches.
- SQL/NoSQL query failures and DB driver connections/timeouts.
- XSS/sanitizer/browser render regression signals.
- Template/PDF export errors and resource usage.
- Unexpected tool invocations, retry counts, and idempotency conflicts.
- Memory/CPU/time/connection pools and customer-facing functionality.
- Service versions, dependency artifact hashes, and feature flags.

**Never log raw injection test payloads or user content** into broad dashboards just to analyze rollout.

## 47. Rollback must genuinely restore a safe state

Rollback is not merely `git revert` on a manifest:

- Redeploy a verified **immutable artifact**.
- Carry over config/feature flags compatible with the older version.
- Are database migrations reversible, or is a forward fix needed?
- Are cache schemas/serialized data compatible?
- Do client and server versions maintain mixed-mode compatibility?
- Is there a CVE making rolling back to the old version **unacceptable**?
- If rolling back to a vulnerable package, is mitigation strong enough during remediation?
- Is there capability to revoke/rotate credentials if compromise via update is suspected?
- Do SBOM/deployment inventories reflect the actual rollback?

Sometimes a **forward fix** or disabling the affected feature is safer than rolling back to a vulnerable release. Decisions must rest on verified risk/impact and organizational playbooks.

## 48. Emergency patches: responding to critical injection alerts

An incident/emergency update breaks down into:

**Verify:** affected package/range, reachable path, deployment scope, advisory source, and exploitation signs.

**Temporary mitigation:** if no patch exists, disable affected feature/code path, tighten authorization/egress isolation, limit public exposure, isolate worker identity, or apply a **verified** vendor workaround.

**Root fix:** upgrade to the appropriate version, eliminate raw interpreter paths in code, and reduce privileges if needed.

**Prioritized testing:** go straight to the **vulnerable sink**, use synthetic regressions, verify public errors and side effects, then run critical smoke tests.

**Deploy:** staged rollout calibrated to urgency/confidence, with monitoring and rollback/forward-fix plan.

**Post-verification:** confirm **deployed version**, revoke credentials if exposure is possible, add regressions, and update inventory/SBOM.

Do not delay a necessary patch just because a long fuzz suite cannot finish; yet document which tests ran/did not run and residual risk limits. Never test exploits against unauthorized systems.

## 49. Temporary patches and time-bound exceptions

Sometimes a dependency cannot be upgraded yet because:

- Upstream has no fix yet.
- The fix only exists in a breaking major release.
- Vendor/distro backport is pending.
- The library is unmaintained.
- Updating requires major backend/runtime changes.

An exception/risk acceptance should record:

~~~yaml
exceptionId: DEP-EXAMPLE-009
component: example-parser
affectedService: export-worker
reason: "No compatible upstream fix currently available"
mitigation: "Disable untrusted template compilation"
runtimeRestriction: "Worker has no external egress"
owner: "security-and-export-team"
reviewBy: "specific future date set by team"
exitCriteria: "Patched release deployed and regression passes"
status: OPEN
~~~

This is **example data**. Never treat a workaround or exception as "patched". A sound exception has an owner, review deadline, evidence, monitoring, privilege restrictions, and a retirement plan.

Never configure a scanner suppress-all rule that hides other advisories too. Suppressions must **bind to package/advisory/service/version** and be reviewed regularly.

## 50. Dependency upgrade review scenarios

**Scenario A — Database driver update:** PR only bumps version; mock query tests are green; service uses raw string interpolation in the search endpoint.

*Assessment:* A driver update does not fix unsafe SQL construction. Require parameter binding at the repository and integration tests against a real DB; use least-privilege role and tenant scoping.

**Scenario B — HTML sanitizer update:** Release notes mention changed handling of URL attributes; product renders customer rich text in email and web.

*Assessment:* Review scheme/attribute allowlists, ordering relative to Markdown renderers, DOM/browser tests, and HTML email behavior. Do not auto-merge solely because it is a semver patch.

**Scenario C — LLM agent SDK update:** Tool-calling format changed; an adapter invokes a sender twice on streaming retries.

*Assessment:* This poses side-effect/cost risk and can be abused via prompt injection to steer tools. Test schema, policy gates, recipient authz, idempotency, and execution receipts; never trust model text as proof.

**Scenario D — URL client update:** HTTP library starts auto-following redirects; image proxy has internal network access.

*Assessment:* Verify per-hop redirects, DNS/IP/egress policies, credential forwarding, and timeouts. Pre-request URL validation alone is insufficient.

**Scenario E — Transitive parser advisory:** Scanner flags a vulnerable parser present only in a dev dependency.

*Assessment:* Assess how build tools use the parser and CI privileges; never auto-mark `not applicable`. If it runs only on synthetic fixtures in isolated CI, priority differs from public runtime exposure.

**Scenario F — Base image with backported fix:** Scanner only sees the old upstream version string.

*Assessment:* Cross-check distribution security advisories and installed package builds; do not judge from raw version strings. Also verify an actual image rebuild/redeploy occurred.

## 51. Checklist for dependency update PRs

- [ ] Package, ecosystem, current/resolved/target versions, and affected services identified.
- [ ] Update reason clear: advisory, bug fix, preventive maintenance, or compatibility.
- [ ] Affected/fixed ranges cross-checked against trustworthy sources.
- [ ] Reachability analysis completed for inputs/sinks and affected runtime features.
- [ ] Exposure, privileges, tenant scope, side effects, and blast radius assessed.
- [ ] Release notes, API/default behaviors, and security-relevant changes reviewed.
- [ ] Direct/transitive dependency graph and lockfile diff inspected.
- [ ] SBOM/inventory bound to the new build artifact.
- [ ] Registry/package identity and provenance/integrity checked according to risk level.
- [ ] No unreviewed new install scripts/build privileges introduced.
- [ ] Manifest/lockfile/package manager consistent and build reproducible.
- [ ] Containers/base images/native binaries assessed if on the execution path.
- [ ] SQL/ORM driver tests confirm bound values and stable query structure.
- [ ] NoSQL/search tests block raw operators and preserve resource scopes.
- [ ] Template tests maintain trusted sources + data-only values, safe loaders/partials.
- [ ] HTML/Markdown sanitizer tests include DOM/URL/sink assertions.
- [ ] URL/HTTP client tests protect redirects, credential forwarding, and SSRF boundaries.
- [ ] Shell/argv tests confirm no shell/option injection, code-owned flags.
- [ ] LDAP/XPath/deserializer tests follow exact grammar and safe loader configs.
- [ ] GraphQL/gRPC tests verify nested authorization, complexity, and safe errors.
- [ ] LLM SDK/tool tests enforce action/resource/recipient policies and zero unauthorized calls.
- [ ] Valid inputs with Unicode/quotes still work without overblocking.
- [ ] Unit tests and integration tests exist against real interpreters/DBs/browsers/tools.
- [ ] Cross-tenant/owner tests and zero-side-effect tests after denied requests exist.
- [ ] Resource budgets (timeouts, size, memory, retries) remain enforced.
- [ ] Public errors/traces do not leak SQL, credentials, file paths, or raw prompts.
- [ ] CI SCA/provenance/contract/security tests have appropriate gates.
- [ ] Staging/canary has acceptance criteria and versioned monitoring.
- [ ] Rollback/forward-fix plan exists, recognizing limits if rolling back to a vulnerable version.
- [ ] Post-deploy, **actual deployed dependency** verified and finding closed with evidence.
- [ ] Every suppression/exception has owner, scope, expiry, and remediation plan.

## 52. Takeaways

- **Dependency updates are a verified change cycle**, not merely bumping versions and running scanners.
- **Injection is a data → syntax boundary failure.** Libraries provide parsers, bindings, sanitizers, and safe APIs, yet application code must still use them properly.
- **Inspect direct/transitive/runtime/build/native dependencies**, tying inventory/SBOMs to the actually deployed artifact.
- **Advisories, CVSS, semver, and scanners are signals**, never replacing reachability analysis, privilege assessment, or tests.
- **Lockfiles, registries, provenance, and CI isolation** reduce supply-chain risk, yet a valid hash does not prove a package is non-malicious.
- **Upgrading libraries on interpreter boundaries requires semantic checks**: SQL/NoSQL binding, template source/data, HTML sanitizers, URL redirects, shell argv, deserialization, and LLM tool policy.
- **Preserve both security and functional invariants:** valid punctuated data stays data, tenant/resource permissions stay intact, side effects do not grow, and errors do not leak.
- **Test in layers:** unit/contract, property/fuzz, real-sink integration, browser/worker/tool tests, and policy-as-code.
- **Release with control:** reproducible artifacts, staged rollout, canary, minimal telemetry, actionable rollback or forward fix.
- **Never delay handling reachable vulnerabilities because an upgrade has compatibility friction**; apply mitigations/time-bound exceptions and track until the patch is deployed.
- A mature DevSecOps workflow combines **inventory + triage + pinned builds + semantic regression tests + least privilege + controlled rollout + deployed-version verification**.

# Dependency version: Managing library and framework versions to maintain injection defenses

## 1. Why are dependency versions an application security concern?

An application may use anti-injection APIs correctly yet still remain exposed to risk when **the libraries, drivers, frameworks, or parsers actually running in production** differ from what the developer assumed. For example:

- An HTTP framework changes how it parses query parameters, duplicate keys, or proxy headers after a version upgrade.
- An SQL driver/ORM has differences in parameter binding, escaping, identifier quoting, or raw-query APIs.
- An HTML sanitizer or template engine fixes a flaw in how it handles an unusual markup, encoding, or DOM case.
- An XML parser changes defaults for DTDs, external entities, entity expansion, or resource loading.
- A NoSQL/search client package changes serialization of filter objects and query operators.
- A GraphQL stack updates its parser, error masking, validation, or query-complexity support.
- A transitive dependency contains a security flaw, even though the application does not import that package directly.

**Dependency version** management is the set of decisions for **selecting, locking, verifying, upgrading, monitoring, and deploying** third-party software versions. In injection security, the core question is not just "is the package on the latest version?", but rather:

> Which version is running, which API is being called, what parser semantics apply, does that version have relevant advisories, and have the invariants preventing data from becoming executable syntax been verified after the change?

This lesson belongs to the **Framework operations** chapter of the module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module explains vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax — SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, prompt injection — along with parameterization, output encoding, testing, and context-aware defense. Within this scope, dependency management is a **supporting operational control**, not a replacement for using safe APIs.

### Learning objectives

After this lesson, learners can:

1. Distinguish direct, transitive, runtime, build-time, optional, and platform dependencies.
2. Explain why manifest version ranges **do not always tell you the actual version** installed and deployed.
3. Understand the relationship between lockfiles, artifact digests, container images, SBOMs, and production inventory.
4. Accurately evaluate advisories: affected versions, prerequisites, reachability, exploitability, and impact.
5. Identify sensitive anti-injection boundaries when upgrading SQL/NoSQL drivers, ORMs, HTML sanitizers, templates, XML, LDAP, GraphQL, and search libraries.
6. Use dependency locking, integrity verification, controlled registries, and review of package scripts to reduce supply-chain risk.
7. Establish an upgrade process based on **risk-based prioritization**, avoiding both ignoring patches and upgrading blindly.
8. Design regression tests proving parser/encoding/binding/authorization remain correct on the new version.
9. Distinguish patch workarounds, compensating controls, rollbacks, and time-bound risk acceptance.
10. Build dependency governance across CI/CD, staging, production, and incident response.

## 2. An old version does not automatically mean injection; a new version does not guarantee safety

There are two opposite fallacies:

**"The package is old, so the application definitely has SQL injection."** False. SQL injection occurs when untrusted data is placed into SQL source or query structure against policy. An old library may or may not have a specific vulnerability. Advisories must be evaluated according to the exact product, version range, and exploitation prerequisites.

**"We updated the framework to latest, so there is no more injection."** Also false. If the application still concatenates `request.query.sort` into `ORDER BY`, upgrading the ORM does not automatically turn a raw string into an allowlisted identifier. If the frontend still uses `innerHTML` with untrusted content, updating the package manager does not automatically create output encoding.

Two parallel lines of defense are needed:

| Line of defense | Question answered | Examples |
| --- | --- | --- |
| **Application-controlled defense** | Does the code keep data out of syntax and protect permissions? | SQL bind parameters, typed filters, output encoding, authz |
| **Dependency/platform hygiene** | Does the parser/driver/framework have known flaws or default/API drift? | Patched sanitizer, secure XML parser, locked dependency graph |

A secure product needs **both**. Dependency management primarily reduces risks caused by third-party code and semantic changes, while code review and tests prevent self-inflicted application flaws.

### 2.1. Flaws that directly depend on version

Do not cite CVE names without verifying current advisories. However, common **classes of flaws** worth watching include:

- An HTML sanitizer improperly handles an unusual DOM or attribute form.
- An XML parser has an entity expansion, external resource access, or nested structure bug.
- A template engine/escaping helper has a bug handling a specific context or encoding.
- A URL parser/canonicalizer parses hostname, scheme, or percent encoding inconsistently with the HTTP client.
- An SQL/NoSQL driver has an escaping/binding bug or a flaw in a specific API overload.
- A framework parser accepts duplicate parameters under new semantics that cause validation and use to diverge.
- A serialization/deserialization library is abused before schema validation.

Based solely on the flaw list above, **you must not conclude a specific package/version is affected**; evidence from advisories, release notes, code, and tests is required.

### 2.2. Injection can still pass through multiple parsers

```mermaid
flowchart LR
    A["Untrusted data"] --> B["HTTP parser / router"]
    B --> C["App schema + authorization"]
    C --> D["ORM / query builder"]
    D --> E["SQL / NoSQL interpreter"]
    C --> F["Template / HTML sanitizer"]
    F --> G["Browser parser"]
    C --> H["URL / XML / search processor"]
    I["Pinned and verified dependency versions"] --- B
    I --- D
    I --- F
    I --- H
```

Each parser has its own grammar and threat model. A version upgrade can change the behavior of **one** boundary, but it does not erase responsibility at the other boundaries.

## 3. Dependency categories to distinguish

| Type | Definition | Security-relevant examples |
| --- | --- | --- |
| Direct | Declared directly by the project | Express, SQLAlchemy, Hibernate, XML library |
| Transitive | Dependency of another package | Parser helper inside a template package |
| Runtime | Loaded or executed when the service handles requests | DB driver, sanitizer, deserializer |
| Build-time | Used during compile/bundle/build | Babel plugin, bundler, code generator |
| Dev/test | Used in lint, test, fuzzing, local dev | Jest, pytest plugin, test fixtures |
| Optional | Installed by feature/platform/condition | Native parser accelerator |
| Peer/plugin | Version compatibility specified by framework/plugin | Extension of a template or ORM |
| Platform | Runtime, operating system, JDK, libc, OpenSSL, DB engine | TLS, URL parser, XML/JVM defaults |
| External managed | External service with vendor-controlled version/behavior | Hosted search/DB/AI provider |

### 3.1. Transitive dependencies matter because execution code lives there

An application may only import `framework-A`, yet parsing may be performed by `parser-B` and escaping by `codec-C`. An affected version of B can exist **without a single `import B` line in source**.

Therefore, review must cover the **resolved dependency graph**, not just the list of direct declarations.

### 3.2. Dev dependencies are not automatically harmless

A malicious or vulnerable build plugin can run in CI, read secrets, modify artifacts, or alter the output bundle. Even though that package does not run in production, **the build pipeline is still a security boundary**.

Categorizing dependencies helps assign different remediation priorities, but does not allow ignoring build-time risk completely.

### 3.3. The runtime platform also has versions

Identical library code running on different runtimes can behave differently:
- Node/Python/JVM/.NET/Go versions.
- OS and libc inside the container.
- DB server version/dialect.
- Browser engine for a DOM sanitizer.
- Reverse proxy/API gateway.
- Managed service version and feature flags.

**"Pinning an npm package" does not mean the entire parser stack has been pinned or verified.**

## 4. Four different questions about versions

When a reviewer asks "what version is being used?", you must clarify:

1. **Declared:** What versions does the project allow in the manifest?
2. **Resolved:** Which exact version did the package manager choose in the graph?
3. **Built:** Which binary/container/artifact was created with which graph?
4. **Running:** Which pod/process/browser/client is **actually serving users**?

Manifest example:

```json
{
  "dependencies": {
    "example-parser": "^4.2.0"
  }
}
```

`^4.2.0` is a **version range** in the common SemVer system. It does not prove production is running `4.2.0`. The lockfile may resolve to a different patch/minor; an old container may still use an earlier artifact; a browser may cache an old JS bundle.

### 4.1. A source repository is not production inventory

A PR may bump a version in the manifest, yet:
- The lockfile was not updated.
- The Docker build used cache from an old lock.
- The new image has not rolled out everywhere yet.
- A separate worker/service is still running the old image.
- Mobile clients or CDN assets still retain an old distribution.

When triaging an advisory, you need a **build→artifact→deployment map**, not just a look at commit HEAD.

### 4.2. Identifying versions at runtime from trustworthy sources

Depending on the ecosystem, you can use:
- An SBOM attached to the build artifact.
- The package graph from the dependency resolver.
- Container image digests.
- Build provenance/attestations.
- Runtime startup metadata generated by the build pipeline.
- Deployment inventory from the orchestrator.
- Verified package metadata inside the artifact.

Do not expose full environment/secrets or sensitive dependency metadata in public error responses. Version details are generally internal operational information.

## 5. SemVer, version ranges, and the limits of "compatible"

Under conventional SemVer, a version `MAJOR.MINOR.PATCH` expresses compatibility expectations:
- Major: changes that may be breaking.
- Minor: typically adds backward-compatible functionality.
- Patch: typically fixes bugs backward-compatibly.

However, **SemVer is an expectation contract, not an absolute guarantee of security or runtime compatibility**. A patch can accidentally cause a regression; a major release may contain a needed fix. Pre-1.0 releases have special semantics, and versioning in each ecosystem/package has its own conventions.

### 5.1. Declaration strategies

| Expression | Common meaning in npm SemVer | Trade-off |
| --- | --- | --- |
| `"4.2.7"` | Exact requested version | Rarely changes automatically, requires proactive updates |
| `"^4.2.7"` | Allows compatible minor/patch within major 4 | Easy to receive fixes, but outcome depends on resolver/lock |
| `"~4.2.7"` | Usually allows compatible patches within minor 4.2 | Narrower than caret |
| `">=4.2.7 <5"` | Explicitly specified range | Can match many releases |
| `"*"` | Unconstrained range by comparison | Usually too broad for production controls |
| Pre-release tags | Alpha/beta/rc per ecosystem rules | Requires separate evaluation |

**This table illustrates npm SemVer semantics and does not apply directly to Python PEP 440, Maven ranges, Gradle, Go modules, or image tags.** For each ecosystem, read its actual resolver and lock behavior.

### 5.2. An exact version in the manifest is not enough if transitives are unpinned

A project may pin direct dependencies while transitive dependencies still change when the resolver runs. A lockfile/graph or artifact pinning helps make builds reproducible, though installability from the chosen registry/artifact store must also be evaluated.

### 5.3. Do not use "latest" as the sole criterion

When a package is unmaintained, the highest version may still have known defects. Similarly, a legacy stable branch may receive supported security backports. Criteria to consider:
- Is there upstream maintenance/security support?
- In which version/branch is the fix present?
- Is there a reliable advisory/patch backport?
- What are the API/config changes?
- Are the dependency graph and tests compatible?
- Which version is each service running?

## 6. Lockfiles: snapshot of the dependency graph

A lockfile generated by a package manager typically records **resolved versions** and may include integrity/digest/source metadata, depending on the ecosystem:

- npm: `package-lock.json`.
- pnpm: `pnpm-lock.yaml`.
- Yarn: lockfile format depends on Yarn version.
- Python: `poetry.lock`, `uv.lock`, or compiled requirements with hashes when configured.
- Ruby: `Gemfile.lock`.
- Rust: `Cargo.lock`.
- Go: `go.mod` selects module versions, `go.sum` stores checksum metadata; Go does not use an npm-style lockfile for every case.
- Maven/Gradle: resolved dependency graph, dependency locking/version catalogs/BOM depending on configuration.
- Containers: image digests instead of mutable tags when artifact pinning is needed.

### 6.1. Benefits

A lock/resolution record helps:
- Reproduce a dependency graph during builds.
- Review diffs when updates happen.
- Prevent the resolver from silently picking an untested newer release.
- Correlate advisories to actual resolved versions.
- Build SBOMs and provenance.
- Roll back to an artifact with known composition.

### 6.2. Limitations

A lockfile **does not by itself prove**:
- That a package has not been tampered with.
- That the registry/artifact source is trustworthy.
- That build scripts are harmless.
- That native/system dependencies are also pinned.
- That production is deploying the right artifact.
- That a package cannot have runtime code injection bugs.
- That the build is hermetic/reproducible byte-for-byte.

A good lockfile needs to be paired with integrity verification, secure builds, artifact identity, and deployment inventory.

### 6.3. Lock drift is a process defect

A pull request that edits only the manifest without updating the lockfile can:
- Fail during frozen/clean installs.
- Cause local development and CI to resolve differently.
- Mislead reviewers into thinking a patch was installed.

For applications using lockfiles, review the manifest and lockfile together; CI should enforce **clean/frozen installs** to detect drift.

## 7. Dependency version as part of the "parser contract"

An API with the same name across versions does not necessarily have the same semantics. Changes can come from:
- Default options.
- Parser strictness.
- Unicode/encoding handling.
- Duplicate key/header behavior.
- Callback/promise error handling.
- Escaping algorithms.
- Auto-detection of text vs syntax.
- URL normalization/redirect rules.
- Content decoding.
- Template autoescape.
- XML external entity settings.
- Query-builder overload/placeholder syntax.

A safe upgrade should define **the invariants the application depends on**. For example:

| Boundary | Invariant to preserve |
| --- | --- |
| HTTP query parser | Duplicate security-critical keys handled consistently |
| SQL driver | User values stay in bound params, never in SQL text |
| ORM raw API | Unsafe overloads are not called with raw fragments |
| MongoDB driver | Client JSON does not implicitly become query operators |
| HTML sanitizer | Output contains only approved markup/attrs/protocols |
| Template engine | Untrusted content is variable data, not compiled template source |
| XML parser | Does not load external entities/resources when policy forbids it |
| URL parser/HTTP client | Canonical host/IP/destination policy consistent across redirects |
| GraphQL | Field/resource authz and query complexity remain enforced |
| Log formatter | Control characters, size, and sensitive fields handled properly |
| LLM tool adapter | Untrusted prompts are not granted authority to alter tool policy |

**Version regression tests should verify these invariants**, rather than just confirming the server still starts.

## 8. SQL drivers and ORMs: version changes needing careful review

### 8.1. Value binding and raw query escape hatches

A parameterized API:

```python
def get_customer(conn, email: str):
    return conn.execute(
        "SELECT id FROM customers WHERE email = ?",
        (email,),
    ).fetchall()
```

`?` is the placeholder in this SQLite example. With PostgreSQL psycopg you may use `%s`, with Node pg `$1`, and an ORM has its own typed expression API.

Before/after an upgrade, check:
1. Has placeholder syntax or the API contract changed?
2. Does the driver create bound params rather than performing app-side interpolation?
3. Have implicit type conversions, arrays, decimals, or Unicode handling changed?
4. Do raw `execute`/`query` overloads have new semantics?
5. Does identifier quoting/helpers differ for the DB dialect?
6. Did the ORM change generated SQL in a way that breaks tenant predicates or authorization constraints?
7. Have statement timeout/cancellation or pool behaviors changed?

**A driver update does not make `"SELECT ... " + userInput` safe.**

### 8.2. Testing at the driver call boundary

Node `pg` example:

```javascript
async function findByEmail(pool, email, principal) {
  return pool.query({
    text: "SELECT id FROM users " +
          "WHERE email = $1 AND tenant_id = $2",
    values: [email, principal.verifiedTenantId],
  });
}
```

When upgrading versions, test the object passed to the driver and run integration tests against the target DB version. Data containing valid apostrophes must remain preserved as data, and the SQL text must not contain raw email text. `verifiedTenantId` must come from an authenticated context.

### 8.3. ORM migrations can alter raw-query paths

An ORM may rename APIs or add `raw`, `literal`, or `unsafe` methods. An accidental refactor switching from a safe tagged/interpolated API to a plain string/raw API can lose binding.

Review by **generated SQL + parameters** and source→sink flow. Do not evaluate solely by method name or the assumption that "using an ORM is safe."

### 8.4. Dynamic structure still requires allowlists

SQL values can be bound, whereas table/column names, sort directions, and operators typically need:
- A server-owned allowlist.
- A typed query builder/AST.
- Dialect-aware identifier APIs.
- Field-level business authorization.

A new dependency version does not automatically allow users to pick arbitrary DB columns just because identifiers are quoted.

## 9. NoSQL, search libraries, and GraphQL dependencies

### 9.1. A NoSQL query object is not just JSON data

A MongoDB/NoSQL client accepts filter objects containing operator semantics. If the application forwards `req.body.filter` verbatim, upgrading the driver version does not make that behavior safe.

```javascript
// DO NOT: let untrusted JSON control query structure.
const rows = await db.collection("orders")
  .find(req.body.filter)
  .toArray();
```

Better: typed DTOs, fixed query operators/fields, and server-controlled tenant scope.

When changing versions, check:
- Serialization of nested objects/operators.
- Defaults of query APIs.
- Raw/aggregation/stage APIs.
- Object spread/merge behavior in the application.
- Result/cost/cursor limits.
- Server/client compatibility matrix.

### 9.2. Search DSLs and query-string grammars

A search client may change generated query DSL syntax or parser strictness. Even when an SQL database uses binding, a user search query-string may still be interpreted into operators/field selectors inside the search engine.

When upgrading:
- Verify field/operator allowlists.
- Verify wildcard/regex/query-string semantics.
- Verify size/depth/expensive query budgets.
- Ensure tenant filters cannot be overridden.
- Verify result fields and visibility.
- Verify engine/plugin version compatibility.

### 9.3. GraphQL framework/parser versions

GraphQL libraries may change:
- Schema validation/strictness.
- Resolver execution and error masking.
- Query depth/complexity policy integration.
- Fragment handling/operation selection.
- Scalar parsing and limits.
- Default introspection/transport behavior per framework/config.

**GraphQL variables prevent data from becoming GraphQL query source**, yet resolvers still need SQL/NoSQL parameter binding and field/resource authorization. Regressions must exercise **resolver→DB**, not just GraphQL document parsing.

## 10. HTML sanitizers, templates, and browser contexts

### 10.1. Sanitizer versions are sensitive due to DOM/parser behavior

If an application allows rich-text HTML, a sanitizer typically maintains an allowlist of tags/attributes/protocols. An update can:
- Add/fix handling of markup edge cases.
- Change default allowed tags/attributes.
- Change URL protocol policies.
- Change SVG/MathML handling.
- Depend on a different DOM parser/runtime version.
- Change serialized output, causing display bugs or reopening an injection sink.

When triaging a sanitizer advisory, check **the exact version and accompanying DOM/runtime**, without assuming all XSS issues come from the sanitizer.

### 10.2. Context-aware output encoding remains mandatory

An ordinary text field does not need "HTML sanitization" to be used as plain text if output passes through:
- Template autoescape matching the HTML context.
- `textContent`/safe DOM APIs.
- Context-aware encoding for attribute/URL/JS/CSS when genuinely needed.

Conversely, `innerHTML = untrustedString` is a dangerous sink without corresponding rich-HTML controls. Updating a sanitizer package **does not automatically fix** places where the app bypasses the sanitizer.

### 10.3. Template engine versions and autoescape defaults

A template engine may differ in:
- Default autoescaping.
- Safe-string markers/taint.
- HTML/attribute context awareness.
- Template inheritance/include behavior.
- Expression evaluation capabilities.
- User-supplied template source handling.
- Sandbox restrictions.

However, **a template sandbox must not be treated as an absolute security boundary**. If users can compile arbitrary template source, dedicated capability restrictions and a trust model are required; simply upgrading the sandbox version is not enough.

### 10.4. Sanitizer/template upgrade checklist

1. Pin the package and its DOM/parser transitive dependencies accurately.
2. Read release notes/advisories and allowed markup changes.
3. Run tests with plain-text inputs containing special characters.
4. Run rich-text policy tests with allowed/disallowed tags/attrs/protocols.
5. Verify actual output in the browser DOM and the right frontend rendering APIs.
6. Test how previously saved HTML renders after the upgrade.
7. Verify server-side rendering/hydration semantics.
8. Ensure there is no fallback `dangerouslySetInnerHTML`/`innerHTML` bypass.
9. Separate app-level output encoding bugs from library CVEs.
10. Monitor clients for false positives or formatting changes.

## 11. XML, LDAP, XPath, and URL parsers

### 11.1. XML parser defaults must be configured explicitly

XML risks worth reviewing:
- DTD handling.
- External entities.
- Remote/local resource resolution.
- Entity expansion.
- XInclude.
- Document depth/size.
- External references in schema validation.

A version upgrade can change defaults or API options, so **never rely on defaults regardless of version**. Declare explicit secure parser settings, test with a controlled XML fixture on the supported runtime, and bound resource use.

### 11.2. XPath/XQuery cannot be handled by XML escaping

XPath/XQuery strings have their own grammar. Use variable binding or fixed expressions; if users choose selectors, an allowlist is required. An XML parser update does not make a user-concatenated expression safe XPath.

### 11.3. LDAP filters and DNs are two distinct contexts

Upgrading an LDAP client requires checking helper functions for:
- Filter value escaping.
- DN escaping.
- Unicode/encoding.
- Base DN/scope.
- Search result/time limits.

**Do not use a single shared escaping function for both filters and DNs.** Test with valid text containing special characters and verify semantics.

### 11.4. URL parsers, redirects, and SSRF

A new URL library can change how it parses:
- Hostname normalization.
- IPv4/IPv6 literals.
- Scheme/port.
- Percent encoding.
- Credentials inside URLs.
- IDNA/Unicode domain names.
- Redirect resolution.

If the application validates a URL with parser A while the HTTP client executes with parser B, divergent semantics can lead to SSRF or policy bypass. Regressions must evaluate **the same canonical destination** across validation, DNS/IP policy, and redirects — not just test a regex allowlist on a string.

## 12. OS commands, process helpers, and serialization

### 12.1. Process-spawning APIs

When upgrading the runtime/framework:
- Check `shell=True`/shell strings vs argv arrays.
- Option parsing and argument escaping.
- Working directory, environment, and PATH resolution.
- Timeout/cancellation.
- File/path handling and privileges.
- Error logging not exposing raw command args.

A new version of a subprocess wrapper does not automatically prevent argument injection if the application passes user-selected options without an allowlist.

### 12.2. Serialization/deserialization dependencies

Version changes can affect:
- Polymorphic type resolution.
- Unsafe object deserialization.
- Duplicate keys.
- Allowed classes/types.
- Parser recursion/depth/size limits.
- YAML tags and implicit constructors.
- Encoding/normalization.

Prefer data-only formats/typed schemas; do not deserialize arbitrary objects from untrusted sources using APIs capable of instantiating unintended types. **Trusting a dependency does not turn raw untrusted bytes into a safe object graph.**

### 12.3. Logs and error formatting

A framework upgrade can change how exceptions are rendered:
- Default debug tracebacks.
- Raw SQL/parameters in error output.
- Whether the log formatter escapes control characters.
- Headers/status codes.
- Request ID propagation.

Regressions should verify the public error contract does not leak stack traces, SQL, file paths, or secrets; structured logs must have redaction and bounded cardinality.

## 13. LLM/prompt-injection libraries and tool integrations

An application using an LLM may depend on:
- Model SDKs and streaming parsers.
- Tool-calling adapters.
- Prompt/template libraries.
- RAG document loaders.
- HTML/PDF/document parsers.
- Vector-store/search clients.
- Workflow/orchestration plugins.

A version change can alter:
- Tool-call schema validation.
- How instructions and untrusted text are serialized.
- Default tool permissions.
- Retry/parallel tool execution.
- How retrieved content is formatted.
- Token/context truncation.
- Whether error output contains secrets/prompts.

### 13.1. Do not treat a version upgrade as a complete prompt-injection mitigation

Prompt injection occurs when untrusted content influences model/agent behavior across trust boundaries. Even with a patched SDK, the app must:
- Separate trusted instructions from retrieved/user content.
- Scope tool permissions to the principal/task.
- Avoid placing unnecessary secrets into contexts.
- Require approval for privileged/external side effects.
- Validate tool arguments via schema and authorization.
- Log audits and bound tool-call budgets.

### 13.2. Testing when upgrading SDKs

In a sandbox with synthetic fixtures:
- Untrusted document text does not trigger privileged tools on its own.
- Tool arguments must pass schema validation.
- Cross-tenant data isolation holds.
- Retries do not duplicate side effects.
- Output streaming errors do not leak private context.
- Context truncation does not strip required policy controls.
- Adapters do not silently turn plain text into tool instructions.

Test cases must be maintained alongside workflow versions; **do not assume behavioral equivalence simply because the package API still compiles**.

## 14. From package lists to operational dependency inventory

A high-quality dependency inventory should contain:
- Service/application and owner.
- Artifact/build ID.
- Declared and resolved versions.
- Direct/transitive relationship.
- Runtime/build/dev scope.
- Package ecosystem, name, and namespace.
- Integrity/source location (when available).
- Container/base image and language runtime.
- Relevant platform/OS/DB/parser dependencies.
- Advisory matches and triage status.
- Support lifecycle/EOL.
- Deployment environments currently running that artifact.
- Changelog of upgrade/rollback decisions.

Not every field is a **public asset**; treat this as operational data with appropriate access control and retention.

### 14.1. What is an SBOM?

A **Software Bill of Materials (SBOM)** lists the components of a software artifact. Common formats include SPDX and CycloneDX. Depending on tooling/SBOM depth, it can record:
- Component name/version.
- Package identifier.
- Dependency relationships.
- Integrity hashes.
- Artifact/build identity.
- Licenses/provenance.
- Vulnerability associations enriched by other tools.

An SBOM **does not guarantee** that components are safe. It answers **"what is inside this artifact?"**; answering **"is it exploitable or does it need patching?"** requires security advisories, context, and tests.

### 14.2. Inventory per artifact, not just per branch

One repository may build multiple services/images from a monorepo. The SBOM of a worker image differs from the API image; the frontend bundle differs from the server runtime; staging differs from production if deployments are not yet synchronized.

Each artifact needs an identifier and deployment mapping. If an advisory targets a package present only in test tooling, exposure differs from a package in a public API process.

### 14.3. Product identity and naming

An identical package name in two ecosystems does not necessarily denote the same product. Mapping advisories requires exact **ecosystem, namespace, package ID, and version**; simple regex matching on a name string can raise false positives or miss real matches.

## 15. Advisories, CVEs, GHSAs, and alert sources: reading scope accurately

A vulnerability notification typically contains:
- Advisory ID/CVE ID (if assigned).
- Package/product and affected version ranges.
- Description of flaw/impact.
- Prerequisites and affected APIs/configurations.
- Fixed version or workaround.
- Publication/update date.
- Severity, CVSS/EPSS, or other prioritization data.
- References to upstream maintainers and issues/patches.

Sources may include upstream vendor/security advisories, GitHub Security Advisories, OSV, NVD, language ecosystem advisories, and distro/container vendor notices.

**Do not use a CVE ID as automatic proof that the application is exploitable.** It is a signal to determine relevant conditions, actual versions, and exposure.

### 15.1. Fields to verify

| Attribute | Question to answer |
| --- | --- |
| Ecosystem | npm, PyPI, Maven, NuGet, Go, RubyGems, OS package? |
| Package identity | Is it the exact package/group/artifact/name? |
| Affected range | Does the **resolved** version fall within the affected range? |
| Fixed version | Is there a patch/backport on the branch in use? |
| Vulnerable function | Does the application call that API/code path? |
| Prerequisites | Which configs/defaults, input formats, privileges, or platforms are required? |
| Exposure | Internet-facing route, authenticated endpoint, CI-only task? |
| Trust boundary | Does user data reach the corresponding parser/API? |
| Impact | XSS, SQL injection, SSRF, XXE, DoS, secrets leak, or another issue? |
| Mitigations | Binding, allowlist, sandbox, network policy, least privilege? |
| Operational status | Has the patch been deployed across all relevant artifacts? |
| Evidence | Which test/trace/review supports the reachability conclusion? |

### 15.2. CVSS does not replace application context

A high-severity advisory in an HTML-parsing package may be unreachable if the application does not render HTML with that package, yet carry high risk if a public rich-text endpoint uses that exact code path.

Conversely, a low finding under generic scoring still needs priority when the application uses that function on sensitive data with broad privileges. Evaluate based on **asset exposure, exploit preconditions, data sensitivity, compensating controls, and business impact**.

### 15.3. Fixed version does not mean deployed

After bumping a version:
1. The lockfile is resolved properly.
2. CI builds with a clean install.
3. The artifact is created and scanned.
4. The artifact is promoted to the target environment.
5. Rollout completes across pods/workers/scheduled jobs.
6. Telemetry confirms the running version/behavior.
7. Residual old images/caches/clients are handled per policy.

If the last steps are missing, reporting "patched in production" may be inaccurate.

### 15.4. Advisories evolve over time

An initial advisory may later update its affected version range, severity, or prerequisites. The triage workflow should record:
- Time of analysis.
- Advisory source/revision.
- Dependency graph/build ID.
- Owner.
- Conclusion and rationale.
- Next review date.

Do not assign a permanent `NOT_AFFECTED` label merely because no code path was seen at an earlier time.

## 16. Reachability and exploitability: do not equate "installed" with "exploitable"

A dependency can be:
- **Present** in the artifact.
- **Loaded** at runtime.
- **Reachable** from a code path.
- **Exposed** to untrusted input.
- **Exploitable** when additional prerequisites are met.

These are distinct concepts.

```mermaid
flowchart TD
    A["Advisory matches resolved package/version"] --> B{"Artifact deployed?"}
    B -->|"No"| C["Build/dev exposure review"]
    B -->|"Yes"| D{"Vulnerable API reachable?"}
    D -->|"Unclear"| E["Investigate graph + instrumentation"]
    D -->|"Yes"| F{"Untrusted input/config prerequisites?"}
    F -->|"Yes"| G["Prioritize patch + controlled mitigation"]
    F -->|"No"| H["Document evidence and residual risk"]
    E --> I["Time-bound triage + rescan"]
    H --> I
    C --> I
    G --> J["Upgrade / verify / deploy"]
    J --> K["Confirm running versions and regression"]
```

### 16.1. Examples

**Sanitizer vulnerability:** The package is in the bundle, but does the rich-text component use the affected API? Does input come from users or trusted pre-rendered content? Which DOM implementation/version is used?

**XML parser issue:** Does the parser enable external entity resolution? Is DTD disabled? Does XML input come from public upload or only from a signed source? What files/network resources could be read with the process permissions?

**SQL driver bug:** Does the app use the recommended binding API or an affected raw escape path? Do query values arrive from HTTP? Which DB dialect/encoding is used?

**Build tool flaw:** The package does not run in API pods, yet it can execute in CI with registry tokens/secrets. Thus exposure is supply-chain rather than end-user HTTP injection.

### 16.2. Do not use reachability analysis as an excuse for indefinite delay

Static call graphs can miss:
- Reflection/dynamic imports.
- Serialization callbacks.
- Plugin hooks.
- Code generation.
- Dependency-internal invocations.
- Feature flags enabled in production.
- Worker jobs or indirect runtime paths.

A "not reachable" conclusion needs **evidence and confidence boundaries**, not just a tool failing to find a reference.

### 16.3. Some flaws trigger without an explicit API call

If a package runs lifecycle scripts during install/build, execution occurs before any runtime business call graph. Hence supply-chain/build risk reachability cannot be measured by searching `import` statements in application source code.

## 17. Triage and risk-based upgrade prioritization

An illustrative rubric:

| Factor | Lower | Higher |
| --- | --- | --- |
| Runtime exposure | Build-only in an isolated runner | Public API parser |
| Input control | Trusted static files | Anonymous upload/request |
| Sensitive data | Public catalog | Secrets, tenant-private records |
| Code path | Unreachable with evidence | Directly reachable vulnerable API |
| Privileges | Least-privilege isolated process | Broad DB/filesystem/network rights |
| Detection/containment | Verified guard + alert | No logging/monitoring |
| Available remediation | Easy-to-deploy patch + tests | No fix, hard major migration |
| Operational blast radius | One internal service | Many internet-facing services |

### 17.1. Handling tiers

- **Urgent:** Upstream reports an issue with practical exploitability and a clear exposed path; execute containment, patch/disable the feature, or restrict access per incident policy.
- **High priority:** An affected version is running at an untrusted boundary; patch available or verifiable workaround.
- **Scheduled cycle:** Security maintenance/compatibility patch with lower exposure; add to an update schedule with an owner.
- **Conditional monitoring:** Not affected per verified version, or code path unreachable with evidence; must rescan if dependencies/features change.

This is guidance, **not a universal SLA**. Organizations may have fixed SLAs based on criticality, regulatory obligations, or exploited-vulnerability policies.

### 17.2. Do not mix two distinct issue classes into one conclusion

1. **Application vulnerability:** e.g., raw `ORDER BY` concatenated from HTTP.
2. **Third-party vulnerability:** e.g., a parser with an advisory affecting the current version.

Both can exist at the same time. Updating the parser solves the second issue (if patched properly) but **does not automatically fix** the first.

### 17.3. Update-induced disruption risk also needs management

If a major ORM upgrade breaks the query builder and tenant scoping, a rushed patch can cause an authorization bug. The goal is **reducing overall risk**:
- Use staging environments.
- Test authorization/injection invariants.
- Use canary releases.
- Have a rollback plan.
- Prefer backports/security-supported branches when appropriate.
- Set temporary compensating controls with an expiration date and responsible owner.

Never keep a known vulnerable dependency forever just because regression tests have not been written yet; prioritize building the tests and remediation plan.

## 18. Choosing an upgrade strategy: patch, minor, major, replace, isolate

### 18.1. Small-scope patch/minor

Usually the first option if a fixed release sits on a supported branch and semantics are preserved. Workflow:
1. Read release notes and advisories.
2. Inspect the transitive graph.
3. Update the lockfile and run a clean build.
4. Run contract/security regressions.
5. Deploy canary and observe.
6. Promote per rollout policy.

### 18.2. Major upgrade or dependency replacement

When a package is no longer supported, the fix is only in a major version, or the API is deprecated:
- Analyze breaking changes.
- Isolate behind an adapter/wrapper to contain impact.
- Write **behavioral tests before migrating**.
- Re-review secure defaults and raw escape hatches.
- Check performance/cost on representative workloads.
- Plan migration across services/call sites.
- Have an approved rollback/migration fallback.

### 18.3. Workarounds do not replace patches long term

A workaround may involve:
- Disabling the vulnerable parser feature.
- Restricting untrusted input paths.
- Temporarily disabling rich-text editing.
- Switching to a fixed schema/typed parser.
- Network egress restrictions.
- Reducing role privileges and adding resource limits.
- Temporarily routing through another verified feature.

**Workarounds require a threat model, tests, an owner, and an expiration/review date** — never write "WAF blocks it so the dependency needs no update" indefinitely.

### 18.4. Rollback does not equal returning to a safe state

If the old version has a known issue while the new version causes a regression, rollback is an **incident trade-off**. You need:
- Additional containment for the old version if exposure remains.
- Actions to fix the regression.
- Time-bound risk acceptance documentation.
- Monitoring and follow-up priority.

Do not destroy data or apply incompatible migration rollbacks without checking schema/data changes first.

## 19. npm/Node.js: manifest, lockfile, and clean install

Example `package.json`:

```json
{
  "name": "secure-api",
  "private": true,
  "dependencies": {
    "express": "^5.0.0"
  }
}
```

**Names/versions are syntax examples only, not a recommendation that the version in the snippet is currently latest or secure.** In real use, choose a verified supported release per release notes and advisories.

### 19.1. Inspection commands (run in authorized repositories)

```bash
# View the resolved graph for the package under investigation.
npm ls express

# Read advisories against resolver/registry metadata.
npm audit

# Check dependency updates suggested by the package manager.
npm outdated

# CI/production build from the existing lockfile, without arbitrary re-resolution.
npm ci
```

**Do not use `npm audit fix --force` as a default production step.** The tool may suggest major bumps or graph changes that require review. Do not run `npm install` unconditionally in CI when a frozen lock is required.

### 19.2. Distinguishing `npm ci` and `npm install`

Typically `npm ci` requires the lockfile and package manifest to be consistent and performs a clean install from the lock; `npm install` may update the lockfile/resolution as needed. Check the npm version and accompanying install flags because behavior can depend on configuration.

**Do not assume `npm ci` protects against malicious install scripts or a compromised registry.** It helps control the resolved graph, whereas provenance/integrity and script policies are additional concerns.

### 19.3. `overrides` and transitive dependencies

If an advisory affects a transitive package, npm provides `overrides` to adjust the graph when appropriate. However:
- Verify the replacement version is truly compatible with its parent.
- Avoid forcing a version that breaks API behavior.
- Run tests and review the lockfile diff.
- Do not use overrides to mask an unsupported package indefinitely.
- Record the rationale and a schedule to remove the override.

### 19.4. Frontend bundles and sanitizers

Even when the server-side npm graph is patched, a frontend build may remain cached in a CDN or users may be running an old bundle. Track static asset versions/digests and enforce appropriate cache invalidation/release policies.

### 19.5. Install scripts and token exposure

Package scripts can execute commands during install/build. CI should:
- Use minimal credentials.
- Avoid granting unnecessary production secrets to install jobs.
- Review packages with native/postinstall behaviors.
- Consider script restrictions where compatible.
- Pin registry/source and integrity.
- Manage cache and provenance.

**Blocking all scripts globally can break building some native packages**; evaluate per pipeline rather than treating a single flag as sufficient.

## 20. Python: version constraints, hashes, and security scanning

The Python ecosystem has multiple workflows: `pip`, `pip-tools`, Poetry, uv, lock/resolve files. There is no single npm-like mechanism for all projects.

### 20.1. `requirements.txt` and constraint pins

Example:

```text
# Illustrative example, not a recommended version list.
example-parser==2.7.1
example-client==1.4.3
```

Pins clarify requested versions, yet you still need to know:
- Transitive graph and platform markers.
- Build isolation dependencies.
- Wheels vs source distributions.
- Native/system libraries.
- Python interpreter version.
- Lock/reproducibility tooling in use.

### 20.2. `pip --require-hashes`

In an appropriate pip workflow, hashed requirements can enforce that packages have hashes matching allowed artifacts. However, all transitive dependencies/hash entries and platform builds must be managed completely; do not add the flag before requirements support it only to disable checks later because builds fail.

Illustrative command shape:

```bash
python -m pip install --require-hashes -r requirements.txt
```

Prepare requirements with pinned versions and valid hashes. **Do not treat hash integrity by itself as proof a package has no vulnerabilities**: a malicious artifact still has a valid hash if that artifact's own hash was accepted without trusted provenance.

### 20.3. Advisory scanning

`pip-audit` and equivalent ecosystem tools can analyze packages/advisories. Example (when the tool is chosen/installed in the pipeline):

```bash
python -m pip_audit
```

Tool versions/flags/availability must be verified per environment; scanner reports still need human evaluation of reachability/exposure — never treat "0 findings" as an absolute safety certification.

### 20.4. Python parser/security nuances

When upgrading:
- SQLAlchemy/psycopg: binding, textual SQL, typed expressions, dialect.
- YAML deserializer: safe loader vs arbitrary constructors.
- Jinja/templates: autoescape, safe strings, expression policies.
- XML lxml/ElementTree: parser features, entity/network behavior.
- URL/httpx/requests: redirects, decoding, proxies, host validation.
- Markdown/HTML sanitizers: allowlists and downstream DOM semantics.

**Do not conflate Python interpreter version with package graph**: manage both.

## 21. Java/Maven/Gradle and dependency mediation

### 21.1. Maven BOM/dependencyManagement

Maven offers `dependencyManagement`/BOMs to coordinate versions, but:
- Effective versions can be influenced by parent POMs, dependency mediation, and overrides.
- A dependency appearing with multiple versions in the graph must be checked for its effective version.
- Plugins/build classpath also carry dependency risk.
- App server/JDK runtimes sit outside the POM.

A command supporting graph inspection (on authorized projects):

```bash
mvn dependency:tree
```

For security response, check both direct/transitive dependencies and whether the JAR actually lands in the deployed artifact.

### 21.2. Gradle dependency locking and verification

Gradle supports mechanisms such as:
- Dependency constraints/version catalogs.
- Dependency locking.
- Dependency verification (checksums/signatures per configuration).
- Resolution reports/insight.
- Build scans/provenance depending on tooling.

Example dependency inspection commands:

```bash
./gradlew dependencies
./gradlew dependencyInsight --dependency example-library
```

**Tasks/commands depend on build scripts, wrappers, and project configuration**; do not assume running every command is safe or offline. In the current worker workflow, commands are documentation only and are not executed.

### 21.3. Framework upgrades and secure defaults

With Spring Boot/Hibernate or Java XML frameworks:
- Parser configurations/security filters/exception handling may change.
- `@Query` APIs vs raw native SQL have different semantics.
- Template engine autoescape needs testing.
- Jackson/YAML polymorphic deserialization needs type constraints.
- Servlet/WebFlux proxy/header/URL parsing may differ.

Write integration tests against the actual JDK/app server/DB/dialect, not just unit tests of your own code.

### 21.4. Do not override a transitive JAR merely for a higher version number

A framework BOM typically defines a compatibility matrix. Forcing an upgrade of an individual package outside the matrix can cause runtime exceptions, classpath conflicts, or behavior drift. If a security fix requires an override, obtain vendor guidance, run tests, and plan a compatible platform release upgrade.

## 22. Go modules, .NET/NuGet, Rust/Cargo, and container images

### 22.1. Go

The Go module graph is typically managed by `go.mod` and checksummed in `go.sum`. Commands that help inspect it:

```bash
go list -m all
go mod graph
```

Security evaluation must examine:
- Module versions selected by Go's module version selection.
- Go toolchain version and standard library issues.
- Native/system integration.
- Whether affected code is reachable in the binary.
- Dependency replacements/forks and source trust.

`go.sum` holds checksum records; it is not by itself a complete list of all linked code or a guarantee of a vulnerability-free runtime. For Go binaries, binary/module metadata and SBOMs help link to the deployed artifact.

### 22.2. .NET / NuGet

In .NET:
- PackageReference versions and the transitive restore graph.
- `packages.lock.json` when lock-file mode is enabled.
- Target framework/runtime version.
- EF Core/raw SQL API behavior.
- Hosting/reverse proxy configuration.
- NuGet package sources, signatures, and cache.

A .NET runtime release with a security fix differs from a NuGet dependency upgrade; both runtime and packages must be managed.

### 22.3. Rust/Cargo

`Cargo.toml` holds constraints; `Cargo.lock` records resolved versions per use case. `cargo audit`/RustSec ecosystem tools can support triage when configured, though patches still require testing/compatibility checks. `unsafe` code, FFI, and native libraries carry risks outside Rust's type safety.

### 22.4. Container/base images

Reference example:

```dockerfile
# Demo format: digest is illustrative only, do not use for builds.
FROM python:3.13-slim@sha256:EXAMPLE_DIGEST
```

**Do not use literal `EXAMPLE_DIGEST` in real builds.** Production images require an exact digest verified by tooling/vendor. Digest pinning fixes artifact identity, yet:
- It does not automatically receive security patches when the base image updates.
- Digests must be rebuilt/bumped periodically.
- OS packages/runtimes have their own advisories.
- Multi-stage builds have multiple surfaces.
- SBOMs should distinguish base/runtime/app layers.
- CI provenance and registry policies are still needed.

### 22.5. Mutable image tags

`latest` or `stable` can point to different artifacts over time. When reproducibility is needed, pin the image digest and maintain a policy for tracking upstream updates so vulnerable old digests are not kept indefinitely.

## 23. Supply-chain controls: the right version is not enough, artifact origin also matters

Related threats:
- Dependency confusion/typosquatting.
- Registry/package-account compromise.
- Malicious install/build scripts.
- Unreviewed transitive updates.
- Mutable tags/URLs.
- Credential theft in CI.
- Compromised build runners.
- Poisoned caches/artifact repositories.
- Lack of provenance/signature/integrity verification.

### 23.1. Trust boundaries in dependency retrieval

```mermaid
flowchart LR
    A["Manifest + reviewed lock"] --> B["Resolver"]
    B --> C["Approved registry / mirror"]
    C --> D["Integrity + provenance checks"]
    D --> E["Isolated build"]
    E --> F["Artifact + SBOM + attestations"]
    F --> G["Scanned / signed deployment"]
    G --> H["Runtime inventory + monitoring"]
    I["Review rules / access control"] --- B
    I --- E
    I --- G
```

### 23.2. Pinning vs provenance

- **Version pinning:** specifies the desired package release.
- **Artifact hash:** verifies received bytes match the recorded digest.
- **Signature/provenance:** provides evidence of source, build process, or publisher under trust roots/policy.
- **SBOM:** describes components.
- **SCA/advisory scan:** maps components to known issues.
- **Runtime verification:** identifies what artifact is running.

Each control solves a different problem; none replaces all the others on its own.

### 23.3. Do not treat stale caches as "patch applied"

A CI cache speeds up builds, yet can retain old artifacts/versions or undesired sources. Cache keys must be scoped by lockfile/toolchain, paired with integrity checks and an invalidation/purge policy during incidents.

### 23.4. An unmaintained package

If there is no upstream security support:
1. Check whether a fork/community maintainer is trustworthy.
2. Evaluate replacing the dependency with a more minimal API.
3. Evaluate isolating the vulnerable parser in a restricted service.
4. Check whether unnecessary features/formats can be removed.
5. Set a migration timeline and owner.
6. Never equate "no published CVE" with "no bugs."


## 24. Regression suite for injection-related dependency upgrades

A dependency update should never be verified only by testing "the server still returns 200." **Test the invariants the application relies on**: data does not become executable syntax, permissions do not change, parsers block dangerous structures accurately, and errors do not leak sensitive info.

### 24.1. Four test categories to distinguish

1. **Positive semantic tests:** Valid text containing apostrophes, Unicode, HTML-special characters, and JSON delimiters remains preserved as data.
2. **Negative grammar tests:** Users cannot choose SQL fragments, NoSQL operators, XPath selectors, template expressions, or URL destinations against policy.
3. **Authorization tests:** Tenant/principal/resource/field scopes remain enforced after query, render, or tool call.
4. **Resource/error tests:** Body/depth/query limits, timeouts, cleanup, safe error envelopes, and redacted logs.

| Dependency boundary | Positive case | Negative/security case |
| --- | --- | --- |
| SQL driver | Apostrophes/Unicode are bound | Raw interpolation does not enter SQL text |
| ORM | Approved filters return right results | User sort does not become an arbitrary column |
| MongoDB | Scalar string keeps its literal meaning | Raw operator-like object is rejected |
| HTML sanitizer | Allowed rich markup stays intact | Disallowed attributes/schemes are stripped |
| Template engine | Special-char text renders accurately | User content does not compile as template |
| XML parser | Valid XML parses | DTD/external resource access disabled |
| URL parser/client | Approved URL works | Redirect/private network policy enforced |
| LDAP | Filter value with special characters works | Cannot alter filter grammar/DN |
| XPath | Variable binding returns right node | Out-of-allowlist selector is rejected |
| GraphQL | Variables/scalars preserve semantics | Field authz/depth limits remain intact |
| Search client | Valid keyword search works | Query-string operators cannot be abused |
| LLM tool adapter | Valid structured args execute | Untrusted content cannot change tool rights |
| Logging/error layer | Stable codes, redaction | No echo of SQL/stack/token |
| Multipart/parser | Within-limit body passes | Oversized/deep input rejected early |

**Never replace the entire test suite with a payload blacklist.** Each dependency has its own interpreter and grammar.

### 24.2. Boundary testing in authorized environments

For body/field/array/depth limits, test `N-1`, `N`, `N+1` using small synthetic fixtures. For URL redirects, use a local fake HTTP client/server; for XML, use a controlled resolver in a sandbox. Where ReDoS or decompression risks exist, enforce deadline/CPU/RAM budgets; never run unbounded payloads against production.

### 24.3. A mock does not replace the real dependency

- **Unit test:** verifies code calls the right API and passes the parameter collection.
- **Component test:** runs the real parser/driver/sanitizer on synthetic fixtures.
- **Integration test:** exercises gateway→app→DB/browser/worker in a test environment.
- **Canary:** verifies compatibility/observability after a limited rollout.

If an upgrade touches a parser library, testing only a mock of that very library **fails to test the implementation that just changed**.

## 25. Python example: testing binding at the application boundary

```python
from dataclasses import dataclass

@dataclass
class CapturedQuery:
    text: str
    params: tuple

class FakeConnection:
    def __init__(self):
        self.calls = []

    def execute(self, text, params):
        self.calls.append(CapturedQuery(text, tuple(params)))
        return []

def lookup_user(conn, email, trusted_tenant):
    if type(email) is not str or len(email) > 254:
        raise ValueError("Invalid email")

    return conn.execute(
        "SELECT id FROM users " +
        "WHERE email = ? AND tenant_id = ?",
        (email, trusted_tenant),
    )

def test_apostrophe_is_bound_value():
    connection = FakeConnection()
    email = "o'connor@example.com"

    lookup_user(connection, email, "tenant-A")

    assert len(connection.calls) == 1
    command = connection.calls[0]
    assert command.text == (
        "SELECT id FROM users "
        "WHERE email = ? AND tenant_id = ?"
    )
    assert command.params == (email, "tenant-A")
    assert email not in command.text

def test_invalid_type_rejected_before_db():
    connection = FakeConnection()

    try:
        lookup_user(connection, {"unexpected": 1}, "tenant-A")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected input validation failure")

    assert connection.calls == []
```

**Limitations:** This test proves only that **the app sends SQL text and params separately to the API**. It does not prove the driver version binds properly during real execution, and `trusted_tenant` must come from an authenticated principal in production. Supplement with database integration tests on the real engine/version and BOLA/IDOR tests.

### 25.1. Query structure tests for dynamic sorting

For a sorter allowing `created` and `total`, test:
- Allowed options produce the right trusted identifiers.
- Unknown options are rejected before the DB call.
- Direction accepts only approved enum values.
- Field-level permissions remain enforced.
- No raw value appears in the SQL source.

Testing the property **"unapproved input cannot influence query grammar"** is stronger than stripping a few characters and checking for crashes.

## 26. HTML/template parser regression after a version bump

A plain-text output sink can use `textContent`:

```javascript
import assert from "node:assert/strict";

function renderPlainText(node, value) {
  node.textContent = value;
}

const node = { textContent: "" };
const value = "<b>Report & notes</b>";
renderPlainText(node, value);

assert.equal(node.textContent, "<b>Report & notes</b>");
```

This is an **adapter unit test**; it does not test the real browser DOM. For a rich HTML sanitizer, post-sanitization component/browser tests are needed:
- Tags/attributes/protocols outside the allowlist are absent from the output DOM.
- Allowed rich content still displays accurately.
- SVG/MathML/URL contexts are handled per policy.
- Previously saved HTML remains compatible and does not turn into XSS.
- Sanitizer cannot be bypassed via raw HTML rendering helpers.

**Do not compare exact serialized HTML strings alone**, because a patch may change attribute ordering or escaping while preserving DOM semantics. When needed, parse the output in the same target browser/runtime and assert invariants.

### 26.1. Autoescape does not protect all contexts equally

A template engine may support HTML text escaping, yet JavaScript literals, CSS, URLs, and DOM sinks have different requirements. Version upgrades do not change:
- User text must be treated as data.
- Never compile untrusted template source.
- URL scheme validation is required before output.
- Do not use `innerHTML` for plain text.
- Do not use safe-string/raw markers on untrusted content.

## 27. XML and URL compatibility tests

### 27.1. XML parser configuration

In isolated component tests, verify:
- DTD/external entities are disabled when policy does not require them.
- No outbound network/file access occurs from parsing input.
- Expansion/depth/byte limits are enforced.
- Valid XML still parses properly.
- No raw stack trace leaks in API errors.

**Never infer secure parser settings from one version's defaults**; explicitly configure options and test on the target runtime.

### 27.2. URL parser and HTTP client must agree

An SSRF guard might parse the host with URL library A while executing the request with client B. After an upgrade, test:
- Approved scheme/host/port.
- Canonical hostname, IPv4/IPv6 literals, and Unicode domain policy.
- Redirects to denied destinations.
- DNS/IP rules and connection-time checks per threat model.
- No logging of queries containing tokens.
- No unbounded redirects/timeouts.

Do not simply test an allowlist regex on a URL string. **What must be protected is the actual destination connected to by the client**, including redirects and name resolution.

### 27.3. Inspecting the proxy chain

If production runs CDN→gateway→app, test HTTP parsing and request-size/duplicate parameter semantics on an equivalent topology. A unit test of the application parser alone cannot prove the CDN/gateway does not interpret inputs differently.

## 28. CI/CD pipeline for dependency updates

```mermaid
flowchart TD
    A["Advisory / scheduled update"] --> B["Review graph and lock diff"]
    B --> C["Verify sources, integrity, provenance"]
    C --> D["Generate artifact SBOM"]
    D --> E["SCA + risk triage"]
    E --> F["Isolated clean build"]
    F --> G["Unit + parser contract tests"]
    G --> H["Integration: injection + authz + budgets"]
    H --> I["Versioned artifact with digest"]
    I --> J["Staging + limited canary"]
    J --> K["Verify running version + SLO"]
    K --> L["Promote and close change"]
    M["Rollback / investigate"] --- G
    M --- H
    M --- J
```

### 28.1. Verifiable gates

| Gate | Requirement | Why |
| --- | --- | --- |
| Manifest + lock review | Changes are explained | Prevents hidden transitive upgrades |
| Clean/frozen install | Reproduces resolved graph | Prevents dev/CI divergence |
| Source/integrity | Approved packages | Supply-chain boundary |
| SBOM | Artifact→components mapping | Incident/advisory lookup |
| SCA | Findings have triage owners | Prevents ignored warnings |
| Unit/component | Bind/encode/parser semantics | Reduces regressions |
| Integration | Authz/DB/browser behavior | Protects real flows |
| Artifact identity | Image/package digest | Knows exact running build |
| Canary | SLO and error behavior | Limits blast radius |
| Runtime inventory | Running version matched | Confirms remediation deployed |

### 28.2. When a scanner fails or the advisory database is stale

Do not treat "scanner failed to run" as "zero vulnerabilities." Record scan freshness and clear policies for release gates/exceptions. Critical releases can be blocked or allowed with risk approval depending on environment; **never silently ignore uncertain data**.

### 28.3. Time-bound waivers

A finding may be a false positive or an unreachable package backed by evidence. If an exception/waiver is issued:
- Clear artifact/version scope.
- Owner/approver.
- Rationale and evidence.
- Expiration/review date.
- Does not completely hide metrics/advisories.
- Re-evaluated automatically if code paths/versions change.

## 29. Canary, rollback, and actual post-deploy version

Canaries help detect:
- Increased parser rejections or 5xx errors.
- Changes in query latency/DB errors.
- Sanitizer/render compatibility issues.
- Authz field/tenant behavior drift.
- GraphQL resolver cost changes.
- Worker restarts/memory pressure.
- Client SDK incompatibility.

However, a canary cannot replace a security regression suite when a bug triggers only on edge-case inputs absent from live traffic.

### 29.1. Rollback must consider stateful changes

A rollback plan must check:
- Are DB schemas/migrations backward compatible?
- Are serialized queue messages compatible with old workers?
- Do frontend bundles/CDN caches still retain the new version?
- Have feature flags changed?
- Does the old runtime image have unpatched known advisories?
- Are services/cron jobs switched back in sync?

If rolling back returns the system to a known vulnerable release, that is a **risk trade-off** requiring containment, alerting, and a forward-fix plan; never call it completely safe.

### 29.2. Do not close a ticket simply because the PR merged

A remediation is complete when:
1. The resolved graph holds the fixed/mitigated version.
2. Builds/tests pass.
3. Artifact identity is recorded.
4. Target deployment environments are updated.
5. Runtime inventory confirms no relevant affected artifacts remain.
6. Security behavior and telemetry are stable.
7. Residual waivers/gaps have owners.

A worker and API may use different images; frontend bundles may still be cached. Evaluate closure across **all deployed surfaces**.

## 30. Risk acceptance and compensating controls

When a version cannot be upgraded immediately, you can:
- Disable the vulnerable parser feature.
- Temporarily disable rich-text uploads/editors.
- Restrict network egress or untrusted imports.
- Move the parser into an isolated process.
- Reduce DB/service account privileges.
- Limit input sizes/depth/time.
- Enforce a validated schema and tighter authorization.

A risk record might look like:

```yaml
# Illustrative record; not required metadata.
finding_id: ADVISORY-EXAMPLE
component: example-parser
affected_artifact: report-worker
status: temporary_mitigation
owner: platform-security
temporary_controls:
  - disable_untrusted_xml_import
  - outbound_network_restriction
  - parser_size_limits
validation:
  - negative_parser_contract_tests
  - verified_running_artifact
review_date: 2026-12-15
```

**The dates/IDs in the example are not a real advisory or a deadline imposed on users.** Manage governance according to your organization's security SLAs and approvals.

### 30.1. No permanent exceptions

Every waiver should have an owner, affected artifacts/versions, evidence, approval, expiry, next action, monitoring, and re-evaluation trigger. **Never improve scores by removing packages from the SBOM or disabling the scanner.**

### 30.2. WAFs are defense in depth, not patch replacements

A WAF can block certain input patterns, yet cannot prove every payload/context is prevented. If a parser has a confirmed advisory, patch or mitigate at the right boundary; a WAF is generally only a supplemental compensating control.

## 31. Dependency governance in operations

### 31.1. Cadence and ownership

- On every PR: Review manifest/lock graph, package sources, and build-script changes.
- Periodically: Scan deployed SBOMs/advisories and EOL/support status.
- Upon a new security advisory: Triage affected versions/exposure, schedule remediation with a deadline.
- Before release: Run security/parser contract tests and artifact scans.
- After deploy: Verify runtime graph and observe SLOs.
- Before major migrations: Write behavioral tests and a rollback plan.

The exact cadence must reflect threat models, SLAs, and applicable regulations; there is no universal schedule for everyone.

### 31.2. Owners and responsibilities

| Role | Responsibility |
| --- | --- |
| Service owner | Define APIs/call sites/behavior contracts |
| Platform/build | Registry, lock, CI, provenance, artifacts |
| Security | Advisory triage and risk decisions |
| QA | Regression suite, test fixtures, compatibility |
| SRE/ops | Canary, monitoring, rollback |
| Data/DB owner | Driver compatibility, DB rights, migrations |

### 31.3. Health metrics

Track:
- Share of deployed artifacts with SBOMs/provenance.
- Count of affected running artifacts by risk tier.
- Count of overdue waivers.
- Time to patch issues with real exposure.
- Share of runtimes/frameworks still under support.
- Rate of clean/frozen installs and deterministic builds.
- Share of security tests running against actual drivers/parsers.
- Number of rollbacks/regressions caused by version changes.

**Never incentivize a "0 advisories" target in a way that encourages deleting packages from inventory or turning off scanners.**


## 32. Case study A: upgrading the HTML sanitizer while the frontend still has a bypass sink

### 32.1. Context

An application supports customer notes in rich HTML. The backend stores policy-validated markup, and the frontend displays it in a dashboard. Dependency inventory detects a sanitizer release advisory affecting certain versions.

**Goal:** Verify the version, assess XSS risk, upgrade, and test without breaking rich-text functionality.

### 32.2. Common mistake

A team updates the sanitizer in the backend and closes the advisory ticket. Yet the frontend has two render paths:

```javascript
// Path A: policy-compliant rich content goes through the sanitizer.
const cleaned = sanitizeRichHtml(note.html);
richPanel.innerHTML = cleaned;

// Path B: legacy shortcut bypasses the sanitizer completely.
legacyPanel.innerHTML = note.rawHtml;
```

Even once the new sanitizer package fixes its bug, **Path B remains dangerous in application code**.

### 32.3. Dataflow to audit

```mermaid
flowchart TD
    A["User-supplied rich text"] --> B["Server input policy"]
    B --> C["Stored note"]
    C --> D{"Frontend path"}
    D -->|"Modern panel"| E["Updated sanitizer"]
    E --> F["Browser HTML sink"]
    D -->|"Legacy panel"| G["Raw innerHTML bypass"]
    G --> H["Application-level XSS risk"]
    I["SBOM + bundle version"] --- E
    J["Code review + DOM security tests"] --- D
```

Questions:
1. Is the advisory-affected sanitizer actually in the resolved frontend/backend artifact?
2. Is the affected code path reachable?
3. Does the sanitized output pass through the expected library/DOM parser version?
4. Does `legacyPanel` run in production and receive untrusted content?
5. Is output checked against allowed tags, attrs, and URL schemes?
6. Are old browser bundles still cached?

### 32.4. Remediation

- Upgrade the sanitizer and related graph per the advisory.
- Remove raw `innerHTML` paths for untrusted content.
- Use `textContent` for plain text.
- For rich HTML, enforce a **single reviewed sanitize/render boundary** per policy.
- Restrict allowed tags/attrs/protocols.
- Write component/browser tests against a real DOM.
- Verify new artifacts and frontend cache invalidation.
- Monitor render errors and security reports.

**Lesson:** Patching a library fixes **a library flaw**, without removing **unsafe application sinks** where the library is never called.

## 33. Case study B: upgrading ORM/SQL driver and changing a raw-query API

### 33.1. Context

A team upgrades an ORM to resolve a security advisory and support a new DB version. Prior to migration, the search API used a typed query builder and SQL binding.

After refactoring, a new helper appears:

```javascript
// DO NOT: user sort goes straight into SQL source.
async function getOrders(db, principal, sortField) {
  const text =
    "SELECT id FROM orders WHERE tenant_id = $1 ORDER BY " +
    sortField;

  return db.query({
    text,
    values: [principal.verifiedTenantId],
  });
}
```

A new driver version cannot help if `sortField` is raw user data concatenated into query text.

### 33.2. The problem consists of **two independent tasks**

**Task A:** Confirm the ORM/driver upgrade applied the fix properly and artifacts no longer carry the affected version.

**Task B:** Review raw query helpers, move dynamic sorting to an allowlist/AST; bind all scalar values, verify tenant/field access and result limits.

A PR fixing a dependency can **simultaneously introduce a new injection flaw**. Version review must inspect functional changes at adapters/call sites, not approve just because the scanner report is clean.

### 33.3. Fixing dynamic query construction

```javascript
const SORTS = Object.freeze({
  created: "created_at",
  total: "total_amount",
});

async function getOrders(db, principal, sortField) {
  if (
    typeof sortField !== "string" ||
    !Object.hasOwn(SORTS, sortField)
  ) {
    throw new TypeError("Unsupported sort");
  }

  const text =
    "SELECT id FROM orders " +
    "WHERE tenant_id = $1 ORDER BY " + SORTS[sortField];

  return db.query({
    text,
    values: [principal.verifiedTenantId],
  });
}
```

Here `SORTS` holds server-controlled literals; add business field-level authorization if `total_amount` is accessible only to certain principals.

### 33.4. Test acceptance

1. Patched DB driver/ORM version confirmed in the resolved graph.
2. SQL text contains no user-selected raw expression.
3. Allowed sorts map to the right approved fields.
4. Unknown sorts are rejected before querying.
5. Tenant comes from the authenticated context.
6. Principal A cannot view B's documents.
7. Query duration/rows remain within budget.
8. Unexpected SQL errors do not expose raw details.
9. Rollout does not break schemas/serialization against contract.
10. Old app pods/workers are handled per deployment plan.

**Lesson:** Updating a dependency is a **security-sensitive code change**, not just bumping a version number in a manifest.

## 34. Case study C: transitive XML parser dependency in an import worker

### 34.1. Architecture

A service accepts XML via file import:

```text
Authorized upload
  -> API body-size limit
  -> queue event
  -> report-worker
  -> document processing library
  -> transitive XML parser
  -> storage/DB write
```

An advisory appears for the XML parser pulled in **through the document processing library**, not declared directly.

### 34.2. The flaw in looking only at manifests

The API service does not import the XML parser directly. Searching source code for `import xml-parser` or reading only the direct packages list could mislead the team into concluding "not affected."

To triage accurately:
1. Resolve the worker dependency graph.
2. Inspect the selected XML parser version.
3. Match against advisory affected ranges and APIs/features.
4. Check whether the worker parses untrusted uploads.
5. Inspect parser options and process network/filesystem permissions.
6. Check whether the fix comes from updating the parent library or a reliable override/backport.
7. Run controlled parser tests in an isolated worker.
8. Bump the version and build a new worker artifact.
9. Confirm queue consumers are running the fixed artifact.
10. Monitor retries, partial imports, and error behavior.

### 34.3. Compensating controls when patching cannot happen immediately

Options:
- Temporarily disable XML import.
- Accept only a minimal schema with streaming/size/depth limits.
- Disable DTD/external entities/XInclude per policy.
- Restrict network egress and filesystem permissions.
- Isolate the parser worker and cap CPU/RAM.
- Quarantine unsupported inputs and fail with a safe error code.

These controls have value only when **verified on the real parser and topology**. Do not close a finding as "fixed" based solely on a config option on paper.

### 34.4. Post-patch testing

- Valid XML samples parse properly.
- Controlled fixture with an external resource is rejected/makes no network call.
- Deep/oversized XML is rejected within budget.
- The queue does not infinitely retry a poison message.
- Failed imports do not commit partial data against contract.
- File contents/secrets are not logged.
- The worker uses only least-privilege credentials.
- Dependency graph/artifact SBOM confirms the new version.

**Lesson:** A transitive dependency without a direct import can still process untrusted data inside a highly privileged worker.

## 35. Decision tree: when a package with a security alert is found

```mermaid
flowchart TD
    A["Scanner/advisory identifies package"] --> B["Confirm package + ecosystem + version"]
    B --> C{"Present in deployed artifact?"}
    C -->|"No"| D["Check CI/build-only exposure; document scope"]
    C -->|"Yes"| E["Read advisory: affected API + prerequisites"]
    E --> F{"Path reachable from untrusted input?"}
    F -->|"Yes / strong suspicion"| G["Contain + schedule verified patch"]
    F -->|"No evidence"| H["Document and time-box review"]
    F -->|"Unclear"| I["Trace call graph / instrument in sandbox"]
    G --> J["Lock + build + component tests"]
    H --> K["Rescan on code/version changes"]
    I --> J
    J --> L["Staging + canary + runtime verification"]
    L --> M["Close with evidence and residual risk"]
```

### 35.1. Questions to avoid premature conclusions

- Is it the exact package/vendor/version?
- Has the advisory updated its impacted version range?
- Is the package in build/dev or an internet-facing runtime?
- Which configuration does the code path require?
- Does untrusted input actually reach that path?
- Is there a patch/backport for the supported branch?
- Do regression tests cover parser semantics?
- Which artifacts are deployed? Have workers/background jobs also updated?
- Have compensating controls been tested?
- What data/process privileges exist if exploitation succeeds?

### 35.2. For application flaws without an advisory

If code review finds raw SQL concatenation, **do not wait for a CVE**: fix the code with binding/allowlists, add tests, and review permissions. A clean dependency scanner never refutes a flaw in application source code.

## 36. Anti-patterns: flawed dependency management

| Anti-pattern | Why is it dangerous? | Replacement |
| --- | --- | --- |
| "Using latest means safe" | Latest may regress or be unsupported | Supported verified release + tests |
| "Old package surely has injection" | Lacks affected path/evidence | Advisory + reachability |
| "Clean scanner means safe code" | SCA misses app SQL concatenation | Code review/DAST/unit tests |
| "Lockfile guarantees supply chain safety" | Locks do not prove provenance | Integrity, approved registry, CI isolation |
| Inspecting only manifests | Unknown resolved/transitive graph | Inspect lock/SBOM/artifact |
| Scanning only main branch | Production may run older images | Runtime deployment inventory |
| Updating API only, forgetting workers | Transitive issue persists | Asset/artifact mapping |
| Blindly forcing transitive overrides | Compatibility regressions | Vendor guidance + tests |
| Running force auto-fix unreviewed | Hidden major API changes | Controlled diff/review |
| Disabling scanner to ship | Loses security signal | Time-bound exception |
| Renaming packages to evade CVEs | Masks real risk | Remediation/waiver |
| Not testing sanitizer after upgrade | DOM behavior drift | Browser component tests |
| Trusting template autoescape for every context | JS/URL/CSS have different grammars | Context-aware encoding |
| Upgrading ORM while keeping raw sort | App injection unchanged | Allowlisted identifiers |
| Assuming XML parser defaults are safe | Version/config drift | Explicit config + tests |
| Seeing fixed version in PR and stopping | Artifact not yet deployed | Runtime confirmation |
| Keeping an image digest forever | Misses upstream patches | Tracked digest refresh |
| Mutable `latest` image tag | Unreproducible build/deploy | Immutable digest + update policy |
| Ignoring install scripts | CI supply-chain attack | Credential isolation + script policy |
| Plain hash without provenance | Hash may belong to an untrusted artifact | Approved source + attestation |
| Non-expiring waivers | Known risk lingers indefinitely | Owner/review date/expiry |
| Unconditional rollback | Old version has issues/migration mismatch | Risk-aware rollback |
| Testing only HTTP 200 | Misses parser/security drift | Contract/security regression |
| Testing only mock drivers | Does not test patched implementation | Component/integration tests |
| Logging raw SQL/errors on upgrade | Discloses secrets/structure | Redacted diagnostics |
| Ignoring EOL because no CVE exists | No security support left | Replace/isolate/migrate |
| Not tracking artifact→service | Unknown where vulnerability remains | SBOM + deployment inventory |
| Treating WAF rules as patches | Parser still has the bug | Patch/disable feature/restrict scope |
| Dropping authz because binding is right | Injection and access control differ | Principal/tenant policies |

## 37. Code review checklist: Dependency versions

1. Are manifest, lock/resolved graph, and running artifacts identified?
2. Are version ranges understood per the ecosystem/tool?
3. Have both direct and transitive packages been examined?
4. Are runtime, build-time, dev, optional, and platform deps classified?
5. Are package sources/registries/mirrors trustworthy and approved?
6. Does the lockfile match the manifest and clean/frozen installs?
7. Are integrity/provenance/signatures checked per policy?
8. Do build/install scripts run with minimal privileges?
9. Are CI runners free of unnecessary production secrets?
10. Are container/base image digests and runtime versions inventoried?
11. Does the build artifact carry an SBOM linked to its exact ID?
12. Does the scanner use fresh advisory data and fail loudly when lookups fail?
13. Do affected package IDs/version ranges match reality?
14. Have prerequisites and vulnerable APIs in the advisory been read?
15. Is there reachability evidence from untrusted input?
16. If marked "not reachable," are assumptions and review expiry explicit?
17. Are all affected services/workers/frontends/CLIs listed?
18. Is there an owner and remediation timeframe per SLA?
19. Have release notes/changelogs and breaking changes been reviewed?
20. Have default parser/escaping changes been checked?
21. Do SQL values continue to bind properly per driver/dialect?
22. Were ORM raw/unsafe APIs refactored dangerously?
23. Are dynamic sort/table/column/query fragments still allowlisted?
24. Do tenant/resource authorization and DB roles remain accurate?
25. Do NoSQL filter/operator objects refuse arbitrary client structures?
26. Do search DSL/query-string grammars have guards and cost budgets?
27. Are LDAP filter and DN escaping context-appropriate?
28. Do XPath/XQuery variable bindings and external resources stay safe?
29. Is XML DTD/entity/XInclude/depth/size policy explicit?
30. Are URL parsing and DNS/IP/redirect policies consistent across layers?
31. Does HTML sanitizer tag/attr/protocol policy have regression tests?
32. Have browser DOM/legacy frontend sinks been checked?
33. Do template autoescaping/raw/safe markers match context?
34. Is arbitrary type/object construction in deserializers restricted?
35. Are OS argv/shell/process timeouts and option policies reviewed?
36. Have GraphQL depth/cost/field authz/resolver queries been tested?
37. Do AI tool adapters preserve trust boundaries, tool permissions, and approvals?
38. Do loggers/error mappers avoid exposing raw stack traces, SQL, PII, or tokens?
39. Do security tests cover both positive and negative cases?
40. Has the real parser/library implementation been component-tested?
41. Do integration tests run on the real DB/runtime/framework versions?
42. Do tests bound bytes/CPU/time and use synthetic fixtures?
43. Are there canary metrics for query errors, rejections, and latency?
44. Is there post-deploy artifact/graph verification?
45. Have all workers/cron/frontend assets been updated or covered by scoped exceptions?
46. Does the rollback plan account for schema/queue/client compatibility?
47. Does the rollback version retain any known issues?
48. Do waivers specify owner, scope, expiry, and evidence?
49. Is there a plan to retire EOL/unmaintained packages?
50. Does patch closure carry evidence rather than merely a merged PR?
51. Are advisory updates and subsequent upstream releases tracked?
52. Are app-owned injection bugs distinguished from library CVEs?

**A checklist marked "PASS" does not replace evidence of running on the exact artifact/parser version.** Every critical point must tie to a verifiable test, configuration, dependency graph, or decision record.


## 38. Self-assessment questions

1. In what ways can a library version affect prevention even when application code has not changed?
2. Why does an old package not automatically imply injection?
3. Why does the latest package not automatically fix raw SQL concatenation?
4. Distinguish **declared**, **resolved**, **built**, and **running** versions.
5. What does a `package.json` with a version range tell you, and what does it leave unknown?
6. Does SemVer guarantee that a patch release cannot be breaking?
7. Does an exact direct dependency in a manifest automatically pin all transitive versions?
8. What role does a lockfile play in build reproducibility?
9. Why do lockfiles not replace integrity and provenance checks?
10. What does an SBOM tell you about an artifact, and what does it not prove?
11. Why should an SBOM be tied to a build ID/container digest rather than only a branch?
12. How can a transitive parser with no direct import still create risk?
13. How do runtime, build-time, and dev dependencies differ in exposure?
14. Why can a build plugin be dangerous even if it does not run in an API process?
15. When should runtime/JDK/DB/OS versions be triaged alongside application packages?
16. What information does an advisory require before concluding something is affected?
17. How does "present" differ from "loaded," "reachable," "exposed," and "exploitable"?
18. Why is a call graph failing to find a vulnerable API insufficient proof of unreachability?
19. Which conditions and options must be checked for an HTML sanitizer advisory?
20. How can an XML parser upgrade change DTD/external entity behavior?
21. Why should secure parser settings be configured explicitly rather than relying on defaults?
22. How do DB driver parameter binding and raw query fragments differ?
23. How can a new ORM break safe binding when changing raw-query overloads?
24. Can an `ORDER BY` column name be bound like an ordinary value?
25. Why is identifier quoting insufficient if users can pick private fields?
26. How can a JSON object entering a NoSQL driver carry query operators?
27. After upgrading a search client, why must `query_string` and `match` be distinguished?
28. Do GraphQL variables protect SQL inside resolvers?
29. If a template engine has autoescape, what risk remains with an `innerHTML` bypass?
30. Why must output encoding match HTML text/attribute/URL/JS/CSS contexts?
31. Can LDAP filter escaping be used in place of DN escaping?
32. How should user values be passed into an XPath expression?
33. Why must a URL validator and HTTP client agree on canonical destination?
34. When upgrading a subprocess helper, what `shell`, argv, and option policies should be checked?
35. How does a deserializer with a safe typed schema differ from arbitrary object construction?
36. Why does updating an AI/LLM tool adapter not solve prompt injection by itself?
37. Is a scanner reporting a "high" CVE sufficient to conclude public exploitability?
38. When must an immediate fix be prioritized even with zero scanner findings?
39. What evidence/assumptions must a "not reachable" package record?
40. Why must a false-positive waiver carry an expiration date?
41. How do `npm ci` and `npm install` differ in lockfile behavior?
42. Why should `npm audit fix --force` not be an automated production step?
43. In Python, what does `--require-hashes` help with and what does it leave unsolved?
44. Why is overriding a transitive JAR outside a framework BOM risky?
45. Is Go's `go.sum` an SBOM of the running binary?
46. Why does a pinned image digest still require a scheduled refresh?
47. Why does testing against a mock driver fail to prove a patched driver handles input properly?
48. Should contract tests for a sanitizer check DOM semantics or exact strings alone?
49. Why is testing that a parser "still returns 200" insufficient to approve an upgrade?
50. When can a canary miss an injection regression?
51. Why can a patch ticket not be closed while workers still run an old image?
52. What decisions are required when rolling back from a buggy new release to one with a known vulnerability?
53. If the scanner advisory backend is unavailable, how should the release state be recorded?
54. What risk can a CI pipeline using a frozen lock still face if it runs malicious install scripts?
55. Why should raw SQL/PII/tokens not be logged when measuring upgrade compatibility?
56. How can a dependency update altering a GraphQL/URL/XML parser indirectly affect authorization?
57. How does supply-chain source verification differ from dependency version matching?
58. When is replacing an unmaintained dependency more sensible than trying to pin a very old version?
59. What data is needed to prove a patch is running across all production surfaces?
60. Name three injection controls that **must remain enforced** even when all dependencies are up to date.

## 39. Summary

**Dependency version** management is part of application security operations: an application must know **which components it uses**, **which versions are actually resolved and deployed**, **what untrusted data those components handle**, and **whether relevant advisories or behavior changes affect parser boundaries**. An accurate repository manifest does not mean production is patched; conversely, an advisory match does not prove an application is exploitable until actual version, code path, config, and trust context are assessed.

A sound workflow connects **manifest → dependency graph/lockfile → build artifact + SBOM → source/integrity/provenance → advisory triage → code review → unit/component/integration tests → staging/canary → runtime verification**. Each step plays its role:
- **Lock/resolution** identifies which versions were chosen.
- **Integrity/provenance** helps evaluate whether artifacts came from trusted sources.
- **SBOM/inventory** locates affected artifacts.
- **Advisories/SCA** detect known issues, while requiring reachability and risk assessment.
- **Contract/security tests** prove API behavior at the exact driver/parser version.
- **Canary/observability/rollback** limit update incidents and confirm deployment.

For injection prevention, upgrading **SQL/NoSQL drivers, ORMs, template engines, HTML sanitizers, XML/LDAP/XPath parsers, URL/HTTP clients, GraphQL/search stacks, and AI tool adapters** must go hand in hand with reviewing core invariants: user data enters only bound values, dynamic structures go through allowlists/typed builders, output encoding matches context, external resources are controlled, resource budgets are explicit, and principal/tenant authorization stays unchanged. An update can fix a library bug yet also expose a long-standing application bug or create a new regression.

**There is no magic version that prevents injection.** Prepared statements, safe query construction, parser-appropriate escaping/binding, authorization, least privilege, output encoding, input constraints, and defense-in-depth remain the application's responsibility. Likewise, confirmed patches must never be delayed indefinitely; when workarounds or rollbacks are needed, document scope, approval authority, tests, expiry, and next remediation steps.

**The most important review question:** "Which exact versions are actually running on untrusted-data processing paths, and do we have evidence that **before and after the update, data stays data, permissions remain correct, and parsers do not open unintended execution capabilities**?"

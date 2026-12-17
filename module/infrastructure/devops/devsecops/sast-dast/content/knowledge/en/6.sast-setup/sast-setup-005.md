# Analyzing Multi-Module Projects and Monorepos

## 1. The SAST Setup Challenge on Large Codebases

In a small project, running SAST on one source folder is often enough to begin. When an application consists of multiple modules or is organized as a **monorepo** (a single Git repository holding multiple apps, libraries, and tools), choosing **scan scope, build configuration, languages, rules, ownership, and CI/CD execution points** becomes central to detection quality.

This lesson belongs to the **SAST Setup** chapter of **DEVSECOPS_SAST_DAST**. SAST analyzes structure and data flows in code; DAST tests running applications. **Semgrep** can apply rules matching syntactic patterns and taint, while **CodeQL** uses code databases and queries to analyze relationships in code. Both support early security checks, yet results remain valid only for the code, languages, and flows the scan run actually covers.

After this lesson, learners will be able to:

1. Distinguish **multi-module projects**, **monorepos**, and **multi-repos**, identifying build boundaries and inter-module dependencies.
2. Build an **inventory** of languages, frameworks, shared code, generated code, owners, and build commands required for SAST.
3. Design **whole-repo**, **per-module**, or **hybrid** scan scopes, and handle changes in shared libraries.
4. Run Semgrep and configure CodeQL analysis for a polyglot monorepo example; understand the limits of each result.
5. Design a CI/CD matrix, centralized reporting, duplicate-finding policies, and gates for new issues.
6. Verify with evidence that no critical modules are missed when scan configurations change.

The most important point: **a job reporting success does not mean the entire monorepo was analyzed**. A job can pass because it scanned only one folder, skipped shared libraries, failed to build mandatory modules, or applied rulesets incompatible with the active languages.

## 2. Terminology and Structures to Recognize

| Concept | Meaning | Implication for SAST setup |
| --- | --- | --- |
| **Module / package** | Code unit with its own config, API, or build lifecycle | May need separate rules, languages, owners, and build commands |
| **Multi-module project** | Multiple modules managed by one build mechanism, e.g., Maven multi-module or Gradle multi-project | Must identify dependency graph and modules built together |
| **Monorepo** | One version-controlled repo holding multiple apps, services, packages, or libraries | Scanner must manage scope, scale, ownership, and per-module reporting |
| **Multi-repo** | Multiple independent repositories | Must inventory and aggregate cross-repo reports; cannot infer relationships from one checkout |
| **Workspace** | Group of co-managed packages, e.g., npm/pnpm workspaces | Internal libraries and root configs can affect multiple apps |
| **Build graph** | Graph of build steps and inter-module dependencies | Can dictate which code enters a CodeQL database |
| **Dependency graph** | Library/module usage relationships | Changes in a shared package may require rescanning consumers |
| **Scan scope** | Set of paths/files/languages fed into a scanner | This set must be recorded, checked, and tracked |
| **Rule pack / query suite** | Collection of executed security rules | Determines which bug classes can be detected |
| **Baseline** | Set of known, classified findings | Helps focus on fixing new issues while tracking security debt |
| **SARIF** | Static analysis interchange format shared between tools and code scanning systems | Must preserve tool, location, rule, and fingerprint info for correlation |

**Multi-module does not equal monorepo.** A multi-module Java app may be a single build system; a monorepo may house Java, TypeScript, Python apps, and infrastructure scripts without a shared build. A monorepo can also contain multiple polyglot projects, each split into multiple modules.

## 3. Running Example: Online Store Monorepo

Suppose a development team has this illustrative layout:

~~~text
shop-monorepo/
├── apps/
│   └── storefront/                 # TypeScript frontend
├── services/
│   ├── orders/                     # Java, Maven
│   ├── catalog/                    # Python
│   └── notifications/              # TypeScript
├── packages/
│   ├── common-auth/                # Java library
│   └── shared-types/               # TypeScript package
├── generated/
│   └── clients/                    # Code generated from API contracts
├── infra/                          # Deployment and CI configs
├── security/                       # Rule conventions and example outputs
└── README.md
~~~

This is a **hypothetical directory tree for learning**, not the real structure of the repository containing this lesson. Commands in later sections must be adapted to actual projects.

An order-lookup request can traverse multiple modules:

~~~mermaid
flowchart LR
    A["apps/storefront"] --> B["services/orders"]
    B --> C["packages/common-auth"]
    B --> D[("Order database")]
    A --> E["packages/shared-types"]
    B --> F["services/notifications"]
    F --> G["Email / event adapter"]
~~~

Risks to inspect are not confined to a single folder:

- **Input from frontend** may be validated there, yet the backend must revalidate it; data entering an API does not become trusted just because it passed through the UI.
- **Authorization** may live in **common-auth**. Any change there affects every service consuming it.
- **Injection** can occur when a controller in `orders` invokes a repository or helper in another module.
- **Sensitive data** can leak into logging inside `notifications`, even though the initial source was an HTTP request to `orders`.
- **Deployment configurations** can introduce new risks appearing only at runtime; application-code SAST does not replace IaC, SCA, secret scanning, and DAST checks.

## 4. Step 1: Build an Inventory Before Running Tools

A minimal inventory table should include:

| ID | Path | Language/stack | Build/test | Owner | Criticality |
| --- | --- | --- | --- | --- | --- |
| FE | apps/storefront | TypeScript, frontend | Workspace build | Frontend team | UI handling user data |
| ORD | services/orders | Java, Maven | Maven root + module | Orders team | Payments/orders |
| CAT | services/catalog | Python | Python test/packaging | Catalog team | Search and data filtering |
| NOTI | services/notifications | TypeScript, Node.js | Workspace build | Platform team | Sending emails and events |
| AUTH | packages/common-auth | Java library | Shared reactor with Java consumers | Security/platform | Shared permission checks |
| TYPES | packages/shared-types | TypeScript | Workspace build | Frontend/platform | Contract types and clients |
| GEN | generated/clients | Auto-generated code | Code generation | Platform team | Potentially called at runtime |
| INFRA | infra | YAML/HCL and configs | IaC validation | Infrastructure team | Permissions and deployment config |

**An inventory is not just a folder list.** Record further:

1. **Is the module deployed?** Is it a live service, linked library, operational script, or sample code?
2. **Where are trust boundaries?** HTTP controllers, RPC handlers, message consumers, background workers, or cron jobs.
3. **Who are the consumers?** Which modules use a shared library? Which build flows are affected by changes to it?
4. **What is the real build path?** Is pre-build codegen, annotation processor plugins, or offline dependency resolution needed?
5. **Are there multiple copies of code?** Vendored source in another folder, generated code, symlinks, Git submodules, or external dependencies?
6. **Which vulnerabilities need checking?** Injection, access control, XSS, SSRF, secrets, weak configs; which rules support that stack?
7. **Who triages?** Every finding needs an owner when appearing in shared code or when one issue impacts multiple services.

This information shapes scope and policy. Without an inventory, a team can report exact alert counts while having **no denominator for coverage**.

## 5. Step 2: Choose a Scanning Strategy

### 5.1. Scanning from Repository Root

**Pros:** easy to start, single commit, covers many paths in one run, lower risk of forgetting new modules if the scanner auto-discovers languages. **Cons:** resource-intensive, many rules do not apply to all languages, duplicate alerts, and harder to assign ownership.

Root-wide scanning suits **initial inventorying**, scheduled scans, and independent audits to spot gaps in a per-module matrix. However, a single CodeQL pass cannot automatically infer build methods across every language and module. Appropriate database/extraction steps must be defined.

### 5.2. Scanning Individual Modules Separately

**Pros:** rules and builds tuned to each stack, clear ownership, distributed CI resources, fast pull request feedback. **Cons:** can overlook shared libraries, cross-module flows, or newly registered modules.

If taint analysis traces a **source in a controller** to a **sink in a called library**, scanning only the controller may miss the full path. Detection depends on interprocedural/cross-file analysis capability, type info, and whether library source is inside the same analysis scope. Scanning two modules independently and summing their reports does not yield a cross-module trace.

### 5.3. Hybrid Mode

For complex monorepos, a helpful combination is:

| Scan tier | Scope | Trigger | Purpose |
| --- | --- | --- | --- |
| **Fast PR** | Changed modules and related libraries/consumers | Every pull request | Quick feedback on new issues |
| **Language/build-graph scan** | Related modules placed in the same analysis scope | PR or main depending on cost | Preserves context for taint analysis and deep queries |
| **Full-repo scan** | All supported modules/code per inventory | Scheduled or before milestones | Catches vulnerabilities missed by path filters |
| **Specialized checks** | IaC, dependencies, secrets, and runtime | Per separate policy | Covers risks outside application-code SAST |

Hybrid mode only works when **the full-repo scan can genuinely catch missed modules** and its results are monitored. Do not use an unmonitored "periodic" cron job to justify skipping new code on PRs.

## 6. Step 3: Define Includes, Excludes, and Shared Code

### 6.1. Parts Typically Requiring Inspection

- **Live execution code:** controllers, handlers, services, repositories, middleware, parsers, workers, and privileged operational scripts.
- **Internal libraries:** authentication, authorization, serialization, database helpers, HTTP clients, logging, and code reused across apps.
- **Security-relevant test code:** fixtures or test helpers containing mock secrets and unsafe APIs; can be checked separately per policy to avoid mixing production alerts with test code.
- **Runtime and deployment configs:** app config files, containers, CI, and infrastructure may need dedicated rulesets.
- **Code generation templates:** if team-controlled templates generate runtime code, a bug in a template can repeat across many locations.

### 6.2. Parts Conditionally Excludable

Directories such as **node_modules**, build caches, binary artifacts, log files, unmodified downloaded libraries, and auto-generated sources often create noise or high cost. However:

- Exclude only after identifying **their generation source**, whether they are deployed, and whether compensating controls exist.
- **Auto-generated code** can still hold security bugs. If template/generator inspection is insufficient, a pass over generated code may be needed, especially where manually customized.
- **Third-party libraries** require SCA and dependency governance; skipping vendored copies in SAST does not eliminate dependency risks.
- **Test**, **script**, and **deployment config** files sometimes hold credentials or dangerous logic; do not exclude mechanically by folder prefix.

**Do not assume Git ignore files are applied identically by all scanners.** Semgrep, CodeQL, CI path filters, and other tools have distinct ignore/include mechanisms. Check documentation for your exact version and verify the **actual analyzed file list**.

### 6.3. Intentional Scope Examples

Suppose you want a fast Semgrep run on Java `orders` and the `auth` library:

~~~bash
semgrep scan --config auto services/orders packages/common-auth
~~~

This run **cannot be used to claim the entire monorepo was scanned**. If checking cross-module data flows, also verify Semgrep's ability to trace flows across calls and files with your active version/engine. Passing paths in the command puts code **in scope**, without guaranteeing all flows are linked in the analysis model.

For a full-repo run:

~~~bash
semgrep scan --config auto .
~~~

**`auto`** may fetch rules over the network; ruleset contents and scanner behavior can change over time. In CI, use selected, tested, and pinned rulesets. For JSON output:

~~~bash
semgrep scan --config auto --json --output semgrep-results.json .
~~~

This is an illustrative command, not a complete production policy. Read **skipped files, unsupported files, and analysis errors** if emitted by the tool; never read finding counts alone.

## 7. Step 4: Setting Up CodeQL for Multi-Module Projects

### 7.1. Why Does the Build Determine Coverage?

CodeQL builds a **code database** and runs queries against it. Database creation varies by language and build tool; for many compiled projects, the build directly controls extracted sources and type/call relationships. If the build only compiles one module while a finding lies in another, results may lack expected context.

For a polyglot monorepo, determine:

- Which languages CodeQL supports and which build/extraction mode applies.
- Do modules share a build system, or do they need separate databases or jobs?
- Does the build command pull in dependent modules and generated sources?
- Does the environment require special JDKs/SDKs/compilers, private dependencies, or generated code?
- Does the database actually contain expected packages, or did the build only partially succeed?

**One repository does not necessarily map to one CodeQL database.** In practice, organize databases and jobs by **language, build command, and module scope**; maintain a catalog of modules covered by each database.

### 7.2. Java Multi-Module Example with Maven

Suppose Java modules can be built from the Maven root. With CodeQL CLI and appropriate query packs installed, in a compatible shell you can run:

~~~bash
codeql database create codeql-db-java \
  --language=java \
  --source-root=. \
  --command="mvn -pl services/orders -am -DskipTests compile"

codeql database analyze codeql-db-java codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-java.sarif
~~~

Here:

- **`--source-root=.`** selects the repository root as source root for database creation.
- **`-pl services/orders`** tells Maven to select the `orders` module, while **`-am`** builds additional modules required by reactor/dependencies within the Maven configuration scope.
- **`--command`** specifies the build command CodeQL observes/extracts. The example command only works when the monorepo has a properly configured Maven reactor runnable from root.
- **`codeql/java-queries`** is an illustrative query pack name for Java analysis; pack version and distribution must match your active CodeQL CLI.

Point to verify: **which modules did Maven actually build?** If `packages/common-auth` is outside the reactor or pulled only as a precompiled artifact from outside the repo, the database may lack the library's source. Using **`-am`** does not automatically pull in every source outside the current project.

If the monorepo has **multiple independent Java build systems**, supply tailored build commands/jobs per group and reconcile against the inventory. Avoid running a single default build and reporting "Java coverage: 100%."

### 7.3. Other Languages

For a TypeScript/JavaScript portion, a general example:

~~~bash
codeql database create codeql-db-js \
  --language=javascript-typescript \
  --source-root=.

codeql database analyze codeql-db-js codeql/javascript-queries \
  --format=sarif-latest \
  --output=codeql-js.sarif
~~~

Not every language requires the same build mode; database creation workflows, build modes, and supported features change across CodeQL versions. The commands above illustrate a supported project in a configured CodeQL environment, **and do not replace checking version-specific documentation for your language**.

In our monorepo example containing Python, an appropriate Python analysis config/job is needed alongside Java and TypeScript. Creating only Java + JavaScript databases leaves **`services/catalog` (Python) unanalyzed by CodeQL**, even if both jobs succeed.

### 7.4. When a Database Builds Successfully Yet Lacks Content

Check holistically:

1. **Build log:** did it build expected modules? Were any skipped due to profiles, caches, or environment conditions?
2. **Database content:** are expected source files/languages and queryable entities present?
3. **Query coverage:** does the query pack include rules for the target frameworks/risks?
4. **Dependencies:** is internal library code included in extraction scope, or only binary artifacts?
5. **Generated code:** was it generated before/during the build and extracted?
6. **Warnings/errors:** are there extraction or query errors? Never convert tool errors into a "no vulnerabilities" conclusion.

Note: **a CodeQL database is the artifact of a single extraction**, not automatically updated per commit. It must be recreated/updated properly for new source versions when analyzing changes.

## 8. Analyzing Data Paths Crossing Multiple Modules

Illustrative Python example:

~~~python
# services/catalog/api.py
from flask import request
from packages.query_helpers import build_query

@app.get("/products")
def products():
    name = request.args.get("name", "")  # HTTP source
    sql = build_query(name)              # call into internal library
    return jsonify(db.execute(sql).fetchall())
~~~

~~~python
# packages/query_helpers.py
def build_query(name):
    return "SELECT * FROM products WHERE name = '" + name + "'"
~~~

The dangerous path crosses file/module boundaries:

~~~text
request.args["name"]
  -> services/catalog/api.py : name
  -> packages/query_helpers.py : build_query(name)
  -> SQL string concatenated from name
  -> services/catalog/api.py : db.execute(sql)
~~~

If only **`services/catalog`** is scanned while **`packages/query_helpers.py`** is out of scope, the engine may fail to link the full taint path. Yet even when both files are in scope, detection still depends on cross-file/interprocedural capability, call-graph precision, and whether rules accurately model sources/sinks.

The safe fix is **separating data from SQL syntax**:

~~~python
# Instead of building SQL strings from client data:
sql = "SELECT * FROM products WHERE name = ?"
rows = db.execute(sql, (name,)).fetchall()
~~~

Depending on the rule, SAST may flag the library or the caller; triage must identify **the module owning the root cause**, rather than blaming every bug on the module exposing the URL.

### 8.1. What Remains Beyond Static Inference?

A monorepo may contain REST/GraphQL/gRPC services communicating over the network. SAST analyzing a single repository does not automatically stitch every data path **across HTTP, message queues, or databases**. Combine with:

- API contract checks and inter-service trust boundary reviews.
- Source/sink models for frameworks/libraries and custom wrappers.
- Integration tests or controlled DAST to verify runtime behavior.
- Code review for object-level authorization, business logic, and unmodeled flows.

**SAST** does not replace **DAST**; nor does DAST with OWASP ZAP automatically verify an entire monorepo merely by scanning a few HTTP endpoints. Every result must be tied to its actual scope.

## 9. Step 5: Design Rulesets and Configs by Module

An effective strategy pairs a **shared core** for common bugs with **specialized rules** per language/framework:

| Config layer | Scope | Priority examples |
| --- | --- | --- |
| General policy | Whole repository where supported | Secrets, hardcoded credentials, language-specific dangerous APIs |
| Java/backend | `services/orders` and `common-auth` | SQL injection, deserialization, file I/O, authorization in controllers/services |
| Python/backend | `services/catalog` | Flask request sources to SQL/file/HTTP sinks |
| TypeScript frontend | `apps/storefront` | DOM XSS, untrusted data handling, data leaks |
| TypeScript backend | `services/notifications` | SSRF, command injection, logging, input validation |
| IaC/config | `infra` | Cloud permissions, container configs, exposed services via appropriate tools |

Setup notes:

1. **Stable rule IDs:** allow tracking alerts across runs.
2. **Version pinning:** lock tested scanner and rule/query pack versions before gating.
3. **False positive tuning:** properly model wrappers, sanitizers, and frameworks; suppress narrowly with justification rather than disabling rules repo-wide due to noise in one module.
4. **Preserve finding origin:** code may reside in a shared library yet pose risk only along one call path; reports should track both the detection module and affected modules.
5. **Exception governance:** require an accountable owner, technical evidence, review date, and specific path/rule scope.

For instance, an SQL injection rule using Flask-specific sources will not automatically recognize Spring controller inputs. Even under the same vulnerability name, **taint rules must model the corresponding framework/language APIs**.

## 10. Step 6: Organize CI/CD with a Matrix

### 10.1. Job Matrix

~~~mermaid
flowchart TD
    PR["Pull request"] --> C["Classify changed modules + dependencies"]
    C --> S["Semgrep by path/rules"]
    C --> J["CodeQL Java build graph"]
    C --> T["CodeQL TypeScript"]
    C --> P["CodeQL Python if present"]
    S --> R["Aggregate results and check scan coverage"]
    J --> R
    T --> R
    P --> R
    R --> G{"Policy gate"}
    G -->|Actionable findings| F["Triage + fix + rescan"]
    F --> PR
    G -->|Pass| M["Merge / deploy per process"]
~~~

**Changes in a shared library must trigger affected consumers**. For example:

| Changed file/path | At minimum, consider running |
| --- | --- |
| `services/orders/**` | Scan `orders` and related Java flows |
| `packages/common-auth/**` | Scan `auth` and **all services consuming** the library |
| `apps/storefront/**` | Scan frontend and matching TypeScript rules |
| `packages/shared-types/**` | Scan package and related frontend/backend consumers |
| Root build files, lockfiles, CI, or security configs | Consider rescanning dependent modules and verifying configs |
| New module folder added | Update inventory and matrix, add job for new stack |

These path patterns are illustrative examples describing job-selection logic. **Do not rely entirely on changed-files filters** without verifying dependency graphs accurately; changes to root configs, generators, shared code, or build definitions can affect files that were not directly modified.

### 10.2. GitHub Actions Example: Splitting Semgrep by Module

The illustrative workflow below runs three Semgrep jobs via a matrix on pull requests. All modules are explicitly defined, JSON reports have distinct names, and jobs do not cancel one another when one fails:

~~~yaml
name: monorepo-sast
on:
  pull_request:

jobs:
  semgrep:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    strategy:
      fail-fast: false
      matrix:
        include:
          - id: orders
            path: services/orders
          - id: catalog
            path: services/catalog
          - id: common-auth
            path: packages/common-auth
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Install Semgrep
        run: python -m pip install semgrep
      - name: Scan selected module
        run: semgrep scan --config auto --error --severity ERROR --json --output semgrep-${{ matrix.id }}.json ${{ matrix.path }}
      - name: Store result for triage
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: semgrep-${{ matrix.id }}
          path: semgrep-${{ matrix.id }}.json
          if-no-files-found: warn
~~~

**Limitations of this example explained:**

- This illustrative workflow **does not yet cover all modules** in the example tree; add jobs and CodeQL configs for the remaining stacks before claiming full coverage.
- **`--error`** fails the job if findings match scan policy; **`--severity ERROR`** filters by severity declared on the Semgrep rule. This is a simplistic gate; production should evaluate new findings, confidence, and approved exceptions.
- **`auto`** and unpinned tool installs do not lock versions; production CI must pin Semgrep versions, pin actions by trusted release/commit, and use vetted rulesets. Govern network access and job secrets per policy.
- Three isolated scan jobs can detect local patterns, **without guaranteeing cross-module taint flows** between `orders` and `common-auth` are connected. Deep analysis must run across the appropriate cross-module scope.
- An artifact may not be generated if the scanner fails before emitting the report. **Missing artifact** does not equal "no alerts"; separate scanner failures from valid scan results.
- Depending on Semgrep version, ignore settings and rule loading affect scanned file counts. Record **file counts and skipped reasons** when aggregating.

### 10.3. CodeQL in CI and the Build Graph

Platform-native CodeQL integrations or the CodeQL CLI can build databases per language/build group. For multi-module Java, the job prepares JDK and dependencies, then builds relevant modules alongside shared libraries. For TypeScript, prepare workspace environments and appropriate analysis commands; for Python, provide a dedicated language job.

**Never run concurrent jobs writing to the same database or artifact directory.** Each job needs a distinct output path, commit identifier, and scope metadata. When merging reports, preserve original rules and locations; do not rewrite all paths relative to disparate modules in ways that obscure correlation.

## 11. Aggregating Reports and Handling Duplicate Findings

One underlying issue can appear:

- In a **shared library** and across multiple services using it.
- In both **generated code** and the template generating it.
- In **Semgrep and CodeQL** under different rules for the same root cause.
- Across multiple modules due to overlapping scan scopes.

**Do not blindly delete findings sharing a rule name or line number.** Two alerts at the same site can carry distinct data paths or exploitability conditions. Preserve:

| Field | Purpose |
| --- | --- |
| Tool + rule/query ID | Identifies analyzer and model scope |
| Repo + commit + normalized path | Traces back to exact version and location |
| Build module and affected module | Routes to proper owner, tracks blast radius |
| Source/sink/trace or request context | Distinguishes vulnerable paths |
| Tool-supplied fingerprint | Helps track a finding across changes |
| Severity, confidence, and triage conclusion | Prioritizes by context rather than rule name alone |
| Remediation/exception status | Distinguishes new, fixed, or accepted findings |

**SARIF** aids result exchange, yet each tool calculates fingerprints and maps locations differently; you cannot equate two issues simply by concatenating **rule ID + file + line**. You can group them into a single remediation issue while linking back to **each original finding** to preserve evidence.

When addressing shared-library alerts, prioritize fixing the **root cause** in the library, rerun tests/scans on affected consumers, and retain matching evidence. A temporary suppression in consumer A alone must never silently mask a bug still impacting consumer B.

## 12. Assessing Coverage and Catching Missed Modules

To publish **SAST coverage**, report both **source scope** and **analysis capability**, not merely total file counts:

| Metric | Question answered |
| --- | --- |
| Module inventory | How many modules exist and have owners? |
| Scanned modules | Which modules have valid scan runs on the current commit? |
| File/language coverage | Which files/languages did the scanner actually read and support? |
| Build/extraction coverage | Which modules were built/extracted into CodeQL databases? |
| Rule coverage | Do the stack's main CWE/risk groups have matching rules/queries? |
| Scan health | Were there rule-loading errors, parser errors, timeouts, or extraction failures? |
| Cross-module coverage | Were shared code and consumers analyzed together in needed context? |
| Triage/remediation | How many new findings, proven FPs, fixed bugs, and active exceptions exist? |

Example of honest reporting:

~~~text
Commit: abc123 (illustrative)
Inventory: 7 application/library modules
Semgrep:
  - 6/7 modules scanned successfully
  - 1 module missing because newly added; matrix must be updated
CodeQL:
  - Java database: orders + common-auth (build log verified)
  - TypeScript database: storefront + shared-types
  - Python catalog: not yet configured
Conclusion:
  - Incomplete coverage; do not apply "monorepo SAST passed" label
~~~

These ratios are illustrative examples, **not metrics from a real repository**.

If a scanner skips a module due to an unsupported language, set its status to **not analyzed by that tool**, then pick another rule/tool or manual review. If a scanner fails due to connectivity, missing dependencies, or crashes before completion, record **scan failure**; never record "zero findings."

## 13. Triaging False Positives and False Negatives Across Monorepo Scope

| Case | Possible cause | How to verify |
| --- | --- | --- |
| Finding in shared helper with no production call path | Rule lacks reachability info or code is test-only | Trace consumers and call paths; check other environments |
| Many identical findings in generated code | Single template repeats the flaw | Inspect template, generation source, and all deployed copies |
| Single-service scan misses bug caught by root scan | Missing shared library or rule/scope differences | Compare file lists, source/sink traces, scanner versions |
| CodeQL build passes without expected findings | Wrong build graph, DB missing source, or unsuitable queries | Check build logs, database, queries, and source models |
| SAST reports flow through wrapper that actually parameterizes SQL | Engine lacks context-aware sanitizer model | Read implementation and contract, test safe sample |
| Root scan floods alerts from vendor code | Unclassified scope | Separate first-party/vendor, apply SCA and clear policy |
| PR edits shared package but pipeline scans only that package | Changed-path filter misses consumers | Update dependency-graph triggers and periodic full scans |

**False positives (FP)** must be verified with technical evidence; "it's in a shared folder so it doesn't matter" is not a valid reason. **False negatives (FN)** arise when scanners fail to see code, rules lack sources/sinks, taint tracking is limited, or build graphs are truncated. Test **known-vulnerable code samples** to evaluate rules and scope, then reconcile with DAST/integration tests in a safe environment.

## 14. End-to-End Rollout Process: Zero to Operations

### Phase A — Initialization

1. Build the inventory and dependency graph from project layout, manifests/build configs, and owners. Mark deployed modules, shared code, and generated code.
2. Select Semgrep/CodeQL per stack, define rulesets/query suites and versions. Verify actual licensing/capabilities of the tool environment.
3. Run a root-level scan to observe file coverage, skipped files, warnings, and baseline; construct CodeQL build commands per module group.
4. Verify two small samples: **one known bug** and **one safely handled snippet** to gauge rule noise and limits.

### Phase B — Pull Request Integration

1. Add SAST jobs with clear reports and scan statuses.
2. Build a module/stack matrix with rules triggering consumers whenever shared libraries or root configs change.
3. Add dedicated scans for CodeQL and languages lacking coverage.
4. Establish new-finding triage workflows, owners, and time-bound suppressions.
5. Proactively test adding a new module on a lab branch: the pipeline must **detect the un-inventoried module** or have reliable auto-registration rules.

### Phase C — Operations

1. Run full scans on schedule/release milestones and reconcile coverage against the latest inventory.
2. Track failed scans, runtimes, skipped files, duplicate alerts, evidenced FP/FNs, and time to remediate.
3. Update rules/query packs through a tested process; never swap rulesets silently across all PRs without knowing the impact.
4. When adding languages, frameworks, or build systems, assign owners and add SAST jobs before declaring coverage met.
5. Correlate source findings with **DAST** (e.g., OWASP ZAP on authorized staging) to verify runtime behavior, never using DAST as a substitute for unscanned code.

## 15. Self-Assessment Lab

Suppose the team has the **`shop-monorepo`** from Section 3. A pull request modifies:

~~~text
packages/common-auth/src/PermissionService.java
services/orders/src/main/java/OrderController.java
packages/shared-types/src/order.ts
~~~

Perform on a **self-controlled lab/fixture repository**:

1. Complete the inventory table, marking owners, languages, and dependencies across `orders`, `common-auth`, `storefront`, and `notifications`.
2. Select mandatory modules to scan because the PR modifies **`common-auth`** and **`shared-types`**; explain why scanning just the three changed files may be insufficient.
3. Construct Semgrep commands scanning `orders` and `common-auth`; run another pass from root to compare file counts and findings, noting skipped paths.
4. Prepare a CodeQL Java command matching the Maven reactor; check build logs to prove both `orders` and `common-auth` are extracted per intended scope.
5. For the TypeScript frontend, create appropriate databases/jobs and mark unscanned parts (e.g., Python `catalog`).
6. Pick one finding with a source in a controller and a sink in a library; read the trace, identify root cause, fix, and rescan.
7. Design a CI matrix ensuring shared-package changes trigger consumers; output both individual and aggregated reports.
8. Write a coverage conclusion stating **scanned modules, unscanned modules, and cross-module analysis limits**, rather than merely writing "SAST pass."

**Acceptance Sheet Template:**

| Criterion | Evidence to submit |
| --- | --- |
| Valid inventory | List of modules, languages, owners, and dependency graph |
| Correct scope | List of files/modules covered by Semgrep and CodeQL |
| Correct build | CodeQL build/extraction logs and query outcomes |
| Effective rules | One true-positive sample + one safe sample testing accuracy |
| Readable results | Findings with rule, source, sink, owner, and triage conclusion |
| CI catches shared code | Trigger matrix tested against shared-package modifications |
| Honest reporting | Unscanned parts and scanner failures clearly recorded |

## 16. Review Questions and Suggested Answers

**Question 1.** Why might scanning **`services/orders`** with Semgrep fail to show a taint flow passing through **`packages/common-auth`** or another helper?

**Question 2.** A CodeQL Java job succeeds while building the `orders` module without extracting the `auth` module. Can you report the entire Java monorepo as covered?

**Question 3.** A PR changes only **`packages/shared-types`**, which both frontend and backend apps use. Should consumer scans be skipped simply because no files changed inside the consumers?

**Question 4.** When a root scan detects many bugs in vendored third-party libraries, should you delete all alerts and ignore dependencies?

**Question 5.** When two tools report the same file/line, can you automatically delete one alert based solely on file/line?

**Question 6.** A scan job runs yet fails to download rules over the network, returning an empty artifact. Is the conclusion "no findings" or "scan failure"?

**Suggested Answers:**

1. The flow may cross outside the scanned code scope; even when both files are present, interprocedural/cross-file tracking depends on the engine and rule models.
2. No. Verify which modules were built/extracted; a database missing `auth` does not prove `auth` is secure.
3. Do not skip by default. Shared contract changes can impact consumers; rely on the verified dependency graph and trigger policies.
4. No. Classify origins, use SCA to check dependencies, and maintain governance over deployed vendored code.
5. No. Inspect tools, rules, sources/sinks, data paths, and exploitability conditions; keep links to original findings.
6. Scan failure. An empty artifact is not evidence of valid scan results.

**Key Takeaway:** SAST for monorepos requires **inventory → defining build/dependency graphs → setting stack-appropriate scopes and rules → running Semgrep/CodeQL with verified scope → aggregating reports with provenance → triaging and gating on new findings → reconciling coverage periodically**. Success is measured by the ability to detect and remediate vulnerabilities across **every critical module**, alongside transparently reporting unanalyzed regions.

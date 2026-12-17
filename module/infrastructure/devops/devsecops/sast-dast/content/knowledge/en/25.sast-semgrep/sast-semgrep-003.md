# Configuring Included Paths, Exclusions, and Generated Code

A SAST pipeline can report **0 alerts** while a file containing a vulnerability **was never analyzed by Semgrep**. The reason can be simple: the command scanned only `src/main` while the real source lived in `services/orders/src`; a file was excluded from targets by `.gitignore`; `.semgrepignore` contained an overly broad glob; or generated code sat in `generated`, dismissed as "not worth scanning" even though the application compiles and executes it.

Conversely, feeding **every file in a monorepo** to Semgrep is not always optimal either: thousands of generated/protobuf/vendored files can create duplicate findings, spike parse errors, and consume CI time. The challenge is not simply scanning broadly or narrowly, but **selecting the right source to control, knowing exactly what was skipped, and having evidence verifying the decision**.

The lesson **"Configuring Included Paths, Exclusions, and Generated Code"** belongs to the **SAST with Semgrep** chapter in the **DEVSECOPS_SAST_DAST** module. Its objective is to design and operate accurate SAST scan scopes, read results and triage false positives, while connecting Semgrep with **CodeQL, OWASP ZAP**, and CI/CD quality gates when additional codeflow or runtime behavior verification is needed.

**After this lesson, you can:**

1. Distinguish **scan roots/targets**, file discovery, `--include`, `--exclude`, `.semgrepignore`, `.gitignore`, and per-rule `paths`.
2. Build an inventory table of **required**, **optional**, **out-of-scope**, and **unverified** directories in a multi-module application.
3. Design policies for **first-party handwritten code, generated code, vendored code, build files, test fixtures, and deployment configs**.
4. Avoid false negatives caused by broad globs or skipping generated code that handles real requests, serialization, or validation.
5. Run Semgrep commands with deliberate targets and rulepacks; inspect scanned-file info and skip reasons.
6. Test the **include/exclude policy** itself using positive/negative fixtures containing no real data.
7. Separate fast **PR scans** from **periodic full scans**, with coverage verification so fake "0 findings" never occur.
8. Author a CI/CD manifest recording commit, ruleset, command, roots, exclusions, skip count, owner, and fail-closed conditions.
9. Assess when CodeQL cross-file/dataflow, staging ZAP DAST, or additional code review is needed because Semgrep cannot see excluded parts.

> **Principle:** Illustrative commands are used only on authorized repositories/environments. Never scan data or sources outside organizational authorization. Never use real credentials as test fixtures; Semgrep JSON/SARIF files may contain source snippets, so restrict access or produce sanitized derived reports before sharing.

## 1. "Scan Succeeded" Does Not Mean "The Right Files Were Scanned"

Distinguish three assertions:

- **Tool execution success:** the Semgrep process exited per the invocation's status code convention.
- **Target coverage success:** the set of files actually received/analyzed by Semgrep matches the **mandatory inventory** and approved exceptions.
- **Security policy success:** after scan health, coverage, and finding triage pass, no quality-gate violations remain within the scanned scope.

An output with `results: []` (no findings) does not prove **target coverage success**. If `services/orders/src/main/java` was excluded upfront, Semgrep cannot detect flaws inside it.

### An Easy Mistake to Make

```bash
# Hypothetical repo located at /workspace/shop-monorepo.
# If backend source lives under services/, this command misses it completely.
semgrep scan --config rules/security.yml frontend/src
```

The command can still produce a valid result for `frontend/src`. Yet if policy requires scanning the Java backend too, reporting "full SAST PASS" is wrong.

**Takeaway:** Every scan command must pair with an **expected target inventory** and a **check verifying targets actually seen**, not just a plausible-looking relative path.

## 2. Semgrep's Path-Selection Layers

Think in two phases: **selecting target files** and then **selecting rules applicable to each file**.

```mermaid
flowchart TD
    A["Repository snapshot + working directory"] --> B["Roots/targets passed on CLI"]
    B --> C["File discovery + Git/ignore/config filters"]
    C --> D["CLI includes/excludes and target policy"]
    D --> E{"File still in target set?"}
    E -->|No| F["Skipped: needs reason and coverage check"]
    E -->|Yes| G["Parser recognizes language + tool limits"]
    G --> H["Selected security rulepack"]
    H --> I{"Rule paths/language apply?"}
    I -->|No| J["File scanned by other rules if any"]
    I -->|Yes| K["Pattern / taint / analysis"]
    K --> L["Findings + diagnostics + scan manifest"]
```

**Note:** This is a conceptual model. Exact processing order, precedence across ignore/CLI include/exclude, VCS interaction, and how skip reasons are recorded vary across Semgrep **versions, editions, and modes**. Do not treat diagram arrows as a strict precedence spec. Whenever filters overlap, **test on the pinned version** and inspect the actual target list.

| Layer | Effect | Where typically configured |
|---|---|---|
| **Scan roots** | Locates where Semgrep starts inspecting files | Trailing command arguments, e.g., `.` or `services/orders` |
| **Git/VCS discovery** | May affect tracked/untracked/ignored files depending on mode | Git state and engine options |
| **Repository-level ignore** | Common ignore patterns for the repo or Semgrep | `.gitignore`, `.semgrepignore` where supported by version/mode |
| **CLI path filters** | Restrict/exclude targets for a specific run | `--include`, `--exclude` |
| **Rule-level path filters** | Apply a given rule only to matching files | `paths.include`, `paths.exclude` in rule YAML |
| **Language/parse limits** | A selected file may still fail analysis | Parser, file type, size/time limits, unsupported syntax |
| **CI reporting filters** | May display or gate only new alerts | PR baseline, backend/service policy, report consumer |

**Do not conflate these layers**: a selected target file may still have **no matching rules**; a rule matching a file leaves a gap if the parser fails; a full scan may **analyze the entire repo** yet report only new findings on PRs.

## 3. Start with an Approved Inventory

Suppose a Java/Spring and React monorepo has this structure:

```text
shop-monorepo/
├── services/
│   ├── orders/
│   │   ├── src/main/java/com/example/orders/
│   │   │   ├── api/OrderController.java
│   │   │   ├── service/OrderService.java
│   │   │   ├── repo/OrderRepository.java
│   │   │   └── security/OwnerPolicy.java
│   │   ├── src/test/java/.../
│   │   ├── build/generated/sources/annotationProcessor/.../
│   │   ├── build/classes/.../
│   │   └── build.gradle.kts
│   ├── billing/
│   │   └── src/main/java/.../
│   └── notifications/
│       ├── src/main/kotlin/.../
│       └── src/main/resources/application.yml
├── web/
│   ├── src/components/OrderView.tsx
│   ├── src/api/orders.ts
│   ├── src/generated/openapi-client.ts
│   ├── dist/
│   └── node_modules/
├── shared/
│   └── security/src/main/java/.../
├── api-spec/
│   └── openapi/orders.yaml
├── infra/
│   ├── k8s/orders-deployment.yaml
│   └── terraform/main.tf
├── vendor/
│   └── external-library-snapshot/
├── fixtures/
│   └── synthetic-data.json
├── .gitignore
├── .semgrepignore
└── rules/
    └── security/
```

**This is a hypothetical directory tree for learning, not a user project that was inspected.**

### Group Classification

| Group | Example | Initial policy |
|---|---|---|
| First-party production source | `services/**/src/main/**`, `web/src/**` | **Mandatory** when matching languages and rules exist |
| Shared security libraries | `shared/security/**` | **Mandatory**, even when PRs edit only another service |
| Test code | `src/test/**`, `web/tests/**` | Depends on rules/risk; may contain detector fixtures/secrets |
| Production configs | `application.yml`, K8s YAML, Terraform | Scan with suitable rules; do not skip because "not Java" |
| Generated and compiled code | `build/generated/**`, generated clients | **Evaluate by generator source and runtime impact**; do not auto-skip |
| Build outputs/binaries | `build/classes/**`, `dist/**`, binaries | Typically excluded from **source SAST**; separate checks if deployed |
| Third-party vendored | `vendor/**`, `node_modules/**` | Typically handled via vendor policy/SCA/provenance |
| Test fixtures | `fixtures/**` | Selective: avoid noise while keeping relevant secret/policy tests |
| Repository scan rules | `rules/security/**` | Manage/review rules; scan with appropriate rules when needed |
| Unknown | New folders or unclear generated code | **Review before excluding** |

**The inventory drives the coverage gate.** If CI scans 90% of files while the missing 10% are `shared/security` and the payment controller, 90% cannot pass.

## 4. Choosing the Right Scan Root and Working Directory

Semgrep takes paths passed as targets; relative paths are normally resolved from the command's **working directory**. In CI, changing `working-directory` can make identical commands cover different scopes.

### Scanning from Repository Root

```bash
# Run at the example shop-monorepo root.
semgrep scan --config rules/security .
```

Intent: inspect the entire repo and apply appropriate filter layers. **This does not mean every file under `.` is analyzed**: ignores, extensions, file size, parsers, rule languages, and flags still apply.

### Scanning from a Subdirectory

```bash
# Illustrative only; run from services/orders.
semgrep scan --config ../../rules/security .
```

This command does not automatically cover `services/billing`, `shared/security`, or `web`. If the pipeline requires full-source scanning, changing `working-directory` is a **security scope change** that must be reviewed.

### Dot Paths and Explicit Roots

You can pass explicit roots if supported by your tool version and shell:

```bash
# Run from repository root; every root verified to exist.
semgrep scan --config rules/security \
  services/orders/src/main \
  services/billing/src/main \
  shared/security/src/main \
  web/src
```

**Drawback of explicit roots:** A new service like `notifications` can be forgotten. Conversely, scanning `.` broadly without controlled ignores causes noise and can lose critical targets via bad globs.

Prefer an **inventory declaring mandatory targets** and a **coverage check comparing against it** rather than trusting a static command list forever.

### Shell Syntax Precautions

- PowerShell, Bash, and Windows CMD handle quoting and glob expansion differently.
- Example commands use backslashes `\` for POSIX shell line continuation; **do not copy verbatim** into PowerShell since continuation syntax differs.
- In CI YAML, use syntax matching the runner's shell.
- Globs are single-quoted in Bash so Semgrep receives raw patterns; verify quoting behavior on the real runner.

## 5. `--include`: Scoping Targets Deliberately

Depending on Semgrep CLI version, `--include` accepts glob/path patterns to restrict candidate target files. Use it when a job is assigned a subset of the repo or to skip large unrelated trees.

Example for a frontend job:

```bash
# From repository root, select only web/src per example glob.
semgrep scan \
  --config rules/security \
  --include 'web/src/**' \
  .
```

Example for targeted application regions:

```bash
semgrep scan \
  --config rules/security \
  --include 'services/**/src/main/**' \
  --include 'shared/**/src/main/**' \
  --include 'web/src/**' \
  .
```

**Verify pattern semantics on the pinned Semgrep version**, especially when combining includes, ignores, or scan roots: a misplaced `**` can yield an empty target set.

### Common Mistakes

- Including `**/*.java` while missing `.kt`, `.tsx`, `.yaml`, and `.tf` when required by scope.
- Including only `src/main/java` and forgetting `src/main/kotlin`.
- Including `web/src/components/**` while omitting client API code in `web/src/api/**`.
- Including `services/orders/**` while forgetting a shared library holding auth guards.
- Using `generated/**` and assuming it catches every generated subtree.
- Using relative patterns with a working directory different from CI.
- Setting `--include` while `--exclude`/ignore still drops critical files afterward.

### When Should You Narrow with `--include`?

- A fast PR job **explicitly** scoped to one module with its own coverage policy.
- Sharding a monorepo by team/service with a top-level manifest covering all shards.
- Testing a new rule against selected sources/fixtures.
- Re-scanning a specific finding path during triage—**never** as proof of full coverage.

**Do not use a narrow `--include` to "save time" while keeping the job named `full-security-scan`.** Whenever scope narrows, names, manifests, quality gates, and dashboards must reflect it.

## 6. `--exclude`: Reducing Noise Without Creating Blind Spots

`--exclude` typically removes files or directories that do not belong in a Semgrep scan, such as build outputs or dependency caches.

```bash
# Run from the example repository root.
semgrep scan \
  --config rules/security \
  --exclude 'web/node_modules/**' \
  --exclude '**/build/classes/**' \
  --exclude 'web/dist/**' \
  .
```

Common candidates to evaluate:

| Directory | Why exclude | Condition |
|---|---|---|
| `node_modules/**` | Large dependency tree; not first-party source | Separate SCA/lockfile inventory exists |
| `build/classes/**`, `target/classes/**` | Bytecode/binaries; unsuitable for Semgrep source parsing | Corresponding source is still scanned |
| `dist/**` | Bundled/minified outputs typically cause noise | Do not drop first-party source not scanned elsewhere |
| `coverage/**` | Test coverage artifacts | Not production source |
| `.gradle/**`, `.cache/**` | Tool caches | Caches only, not source of truth |
| `vendor/**` | Third-party snapshots | Clear provenance/ownership/SCA exists |
| `fixtures/big-dumps/**` | Synthetic data, not code | Holds no critical source/policies |

### Warning: Broad Excludes Are Dangerous

```bash
# SUSPICIOUS EXAMPLE: may drop every folder named generated,
# including source actually compiled and containing glue logic.
semgrep scan --config rules/security --exclude '**/generated/**' .
```

A folder named `generated` is not guaranteed harmless. It may hold:

- OpenAPI server stubs edited directly by the team.
- Security filters or serialization adapters generated from internal templates.
- Generated SQL query builders with improper input concatenation.
- Sources passing requests into taint-relevant sinks.
- Files deployed directly even if the generator lives in another repo.

**Every exclude is a security coverage decision**, not merely a performance tweak. Answer: does the file run in the artifact, where is its source of truth, and what controls remain?

### Verify Globs Empirically

When a glob feels uncertain, create sample paths in an **authorized demo/fixture repo**, run the scan, and check which files were picked. Do not extrapolate purely from how `.gitignore` matches paths; Semgrep CLI/rule/ignore glob capabilities and precedence can vary across versions.

## 7. `.gitignore` and `.semgrepignore`: Avoiding Misconceptions

**`.gitignore`** belongs to Git: it mainly tells Git how to handle untracked/ignore-candidate files. A tracked file can remain in the repository even when matching an ignore pattern. **`.semgrepignore`** is Semgrep's target-scope ignore mechanism in supported versions/modes.

### Points to Verify on the Runner

- Does the running Semgrep CLI/version read `.gitignore`, and under what rules?
- Is `.semgrepignore` supported at root/subdirectories, and from where are paths resolved?
- How do nested ignores, negations, and explicit includes/excludes interact?
- Are tracked files previously committed to Git still scanned if matched by `.gitignore`?
- Are untracked files, post-build generated files, or submodules evaluated?
- Does file discovery differ between `semgrep scan` and `semgrep ci`?
- What default skips, size limits, or language limits exist beyond both ignore files?
- Are there flags altering VCS ignore behavior, and does any CI wrapper inject them silently?

**Never assume a single fixed precedence order across all versions.** The safe approach is **pinning the CLI version and testing against the actual target list**.

### Example Repo `.gitignore`

```gitignore
# Typical Git policy example:
node_modules/
**/build/
**/target/
web/dist/
.env.local
```

If `**/build/` is ignored, Semgrep might not see source generated after build under `build/generated` (depending on mode/flags). Adding `--include '**/build/generated/**'` also **cannot be assumed** to override every ignore. Check tool output/skip reasons on the version in use.

### Example Reviewed `.semgrepignore`

```gitignore
# Example: exclude only classified artifacts/caches.
web/node_modules/
web/dist/
**/build/classes/
**/target/classes/
**/.cache/
coverage/
```

Do not add `**/generated/**` to `.semgrepignore` before inventorying. A rigorous policy states **which generated code is excluded and why**, rather than using a blanket pattern based on folder name.

### When Should `.gitignore` Not Be Altered?

`.gitignore` serves developer/build workflows. Sometimes generated source is needed for compilation without being committed. Do not rewrite Git rules solely for Semgrep. Alternatives include:

- Creating an **appropriate source copy** in a scanner-dedicated workspace per policy.
- Scanning the **template/generator source** that is the source of truth.
- Configuring exact Semgrep targets in a dedicated job for security-sensitive generated code.
- Using complementary CodeQL analysis/extraction when dataflows through generated code are critical.
- Reporting a **coverage gap** if mandatory regions cannot be analyzed, rather than faking PASS.

**Never copy generated artifacts containing real credentials into workspaces or public artifacts** merely to make them visible to a scanner.

## 8. Rule-Level `paths.include` and `paths.exclude`

Sometimes you want to **scan a file with some rules while skipping one specific rule there**. Use `paths` inside rule config rather than dropping the file from all checks.

Example rule checking dangerous DOM sinks applied only to the specified frontend:

```yaml
rules:
  - id: frontend-raw-html-sink-review
    languages: [javascript, typescript]
    severity: WARNING
    message: Review data origin and sanitization for HTML-parsing sink.
    patterns:
      - pattern-either:
          - pattern: $ELEMENT.innerHTML = $DATA
          - pattern: $ELEMENT.insertAdjacentHTML(..., $DATA)
    paths:
      include:
        - web/src/**
      exclude:
        - web/src/generated/**
```

**Explanation:** `paths.include/exclude` filters **a rule's applicability scope**, not a guarantee that files are excluded from all other rules. Pattern syntax, path semantics, and interaction with CLI filters must be tested with `semgrep test`/scan on your team's pinned version. This simple rule **only identifies review points** and does not prove DOM XSS on its own.

### Appropriate Uses for Rule-Level Exclusions

- A rule meaningful only in `web/src/**`, not backend code.
- A rule tailored for Spring controllers that does not fit generated DTOs.
- A rule checking `System.out.println` calls in production code without flagging test-fixture logging.
- A rule for SQL query builders excluded from sample docs.
- A rule checking security annotations on production APIs excluded from test stubs.

### Risk of Using `paths.exclude` to Hide Findings

If a real SQLi exists inside `web/src/generated/**`, excluding the HTML rule there is fine, whereas **excluding every security rule** creates a coverage hole. When a rule produces noise, evaluate whether to:

1. Fix the pattern/taint model.
2. Narrow rule scope via `paths` with justification.
3. Apply an evidence-backed suppression for the specific finding.
4. Exclude the entire file only after proving source SAST is unneeded there.

**Never use rule path exclusions as an automated tool to "cut alert counts" without assessing false negatives.**

## 9. Classifying Generated Code Instead of Excluding by Name

**Generated code** is code produced by tools, templates, IDLs, or schemas, whether committed or created at build time. It is not synonymous with **binary artifacts**, **vendor libraries**, or **test fixtures**.

### First Four Questions

1. **Generator source:** `.proto`, OpenAPI, GraphQL schema, ORM metamodel, annotation processor, template generator, or third-party library?
2. **Real artifact:** is the generated code compiled/executed in production? Could it act as a network/controller/serialization sink?
3. **Editability:** does the team edit generated files directly, or edit **schemas/templates/generators** and regenerate?
4. **Compensating controls:** are template/IDL sources and runtime integration tests scanned/tested sufficiently?

### Practical Classification

| Group | Example | Recommended scope |
|---|---|---|
| **G1 — Pure data/declarative** | Plain TypeScript API types, DTO field definitions | Prioritize scanning spec sources and suitable rules; don't exclude unverified |
| **G2 — Live runtime glue code** | HTTP client wrappers, router stubs, serializers | Check for sources, sinks, or credential handling |
| **G3 — Generated code with security policy** | Custom auth filters, validation adapters, query builders | **Prioritize keeping coverage** or reliable alternative checks |
| **G4 — Build output** | Minified JS bundles, `.class`, compiled assets | Usually not a Semgrep source-SAST target; scan source first |
| **G5 — Vendored third-party** | External SDK source snapshots | Assess vendor/SCA and any internal patches |
| **G6 — Hand-edited generated code** | `generated` file patched directly by engineers | Treat as **first-party source** for risks introduced |

**Do not treat G1–G6 labels as permanent conclusions**; one folder can mix file types. Inventory down to patterns, file types, modules, and owner responsibilities.

### Concrete Risk Example

An OpenAPI client has a method adding auth headers automatically:

```java
// LAB ONLY: never copy real tokens into logs.
class GeneratedOrdersClient {
    void call(String token) {
        // If generated code logs tokens directly -> needs verification.
        logger.debug("Authorization header: {}", token);
    }
}
```

Even though the file is "generated," if it is actually deployed and writes credentials to logs, **the risk is real**. Remediation may mean fixing the generator/template and regenerating, plus adding canary tests; excluding the folder from Semgrep does not remove the risk.

## 10. Generated Code and the "Source of Truth"

If a bug appears across 100 files generated from one template, patching each output file is unsustainable. Yet scanning only templates without evaluating outputs can miss generator or compiler transformations.

```mermaid
flowchart LR
    A["OpenAPI / Proto / IDL / Templates"] --> B["Generator + version"]
    B --> C["Generated source"]
    C --> D["Compiler / bundler"]
    D --> E["Deployed artifact"]
    A --> F["Spec/schema checks"]
    C --> G["Selective Semgrep SAST"]
    C --> H["CodeQL/compile-aware analysis when needed"]
    E --> I["Runtime API/DAST tests"]
    F --> J["Security coverage evidence"]
    G --> J
    H --> J
    I --> J
```

### Three-Layer Strategy

- **Scan the source of truth:** template/generator code, OpenAPI specs, schemas, and build configs with appropriate rules.
- **Scan security-meaningful generated source:** pick classes executed at runtime containing sources/sinks/policies; consider deduplicating findings by generator/template.
- **Verify behavior:** staging API/browser tests/ZAP confirm generated controllers/clients/serializers enforce safety conditions.

If deciding **not to scan generated source**, record **rationale + compensating control + approver + review date**. Never permit a blanket statement that "generated code should always be ignored."

### When Generated Code Appears Only After Build

For example, `build/generated/sources/**` does not exist at initial checkout. Semgrep running **before codegen** will miss those files. If a dedicated job is tasked with scanning security-sensitive generated source, it must:

1. Generate it using a pinned/versioned generator.
2. Check file counts and output provenance.
3. Confirm Semgrep/ignore filters admit the targets.
4. Run suitable rules and report target coverage separately.
5. Never treat a generated-code scan as proof every path executes identically at runtime.
6. Clean the workspace and avoid leaking secrets/debug files.

**CI timing is part of target selection.** Running the exact same command before vs. after codegen can see different file sets.

## 11. Spring Boot: Generated Java, Resources, and Config Files

### Common Generated Java Code

- Annotation processor outputs such as mapper implementations, JPA metamodels, DTO mappers.
- OpenAPI server/client generated controllers and model classes.
- Code generated by protobuf/gRPC, schemas, and serialization frameworks.
- Build tool glue and classpath-generated sources.

Distinguish **classes implementing business logic** from standard DTO mappers. A generated mapper can copy sensitive fields like `tenantId` or `isAdmin`; if an API binds directly to entities, mass assignment risks can still arise even in generated code.

### Do Not Skip Security Configs in `resources`

```text
services/orders/src/main/
  java/com/example/orders/security/SecurityConfig.java
  resources/application.yml
  resources/application-prod.yml
  resources/templates/order.html
  resources/db/migration/V002__orders.sql
```

If a job uses `--include '**/src/main/java/**'`, it can miss:

- Spring configuration `application.yml` holding security-relevant values.
- Thymeleaf `.html` templates with unescaped output.
- SQL migrations changing permissions or schemas.
- Other YAML/properties files affecting headers, sessions, and logging.

**These file types need matching language rules**; never assume Semgrep automatically finds every flaw in YAML/HTML/SQL. A Java rule will not run on HTML templates. Select rulepacks by file format, framework, and objective.

### Distinguish Generated SQL from SQL Migrations

A `db/migration` folder may be the **first-party source of truth** for database deployments. Never exclude all of `resources` just because it holds a few build artifacts. If migrations are risky, they may need dedicated rules, database review, or schema testing—not necessarily Java SQLi rules.

## 12. TypeScript/React: Generated Types Do Not Equal Generated Runtime

Frontends have several "generated" locations:

- OpenAPI-generated TypeScript types.
- API clients containing request logic, auth headers, and base URLs.
- GraphQL-generated hooks, resolvers, and types.
- JavaScript bundles under `dist` or `build`.
- Storybook/static documentation outputs.
- CSS modules / generated CSS identifiers.

### What Should Be Kept?

**Types-only outputs** carry lower direct runtime risk, yet if type declarations drive runtime validators/serializers, inspect the generator/source.

**Generated API clients** are runtime code that can manage auth tokens, redirects, URL composition, or error display. If a client is hand-modified, its risk approaches first-party code.

**Bundles/minified assets** often cause duplicate alerts and map back to source files; prioritize scanning source and runtime/browser tests. However, if production deploys a bundle **materially different** from scanned source (e.g., built from external packages), verify artifact provenance; having `web/src` does not automatically prove `dist` is safe.

### Example False Positive from Duplicate Generated Clients

The same `innerHTML` pattern gets injected into 50 generated files. You should:

1. Verify whether **untrusted input** is accepted.
2. Trace back to the generator/template or shared helper.
3. Log one canonical finding and impacted outputs if sharing one root cause.
4. Fix the template, regenerate, and retest.
5. If the rule matches a trusted constant, create a narrow suppression with evidence.
6. Never turn off all JavaScript/TypeScript rules due to noise from generated code.

## 13. Vendor Code, Dependencies, and Generated Code Are Not the Same Thing

These categories are often lumped under a single `vendor/**` pattern, causing mistakes.

| Group | Who owns the code? | Primary strategy | Things to note |
|---|---|---|---|
| First-party source | Development team | Full/PR SAST, code review | Must have owners and regressions |
| Generated first-party | Generator/schema owners | Selective SAST + generator/source checks | Fix templates instead of outputs |
| Third-party packages | Vendor/upstream | SCA/dependency advisories, pin/update | Source SAST may add noise but does not replace SCA |
| Modified vendored forks | Team also owns the forked changes | SAST on modifications + SCA/patch tracking | Do not auto-exclude as pure vendor |
| Build artifacts | Build pipeline | Source scan + artifact provenance/runtime checks | Not a typical source-SAST target |
| Synthetic fixtures | QA/security | Rule tests aligned to purpose | Must not create FPs in product findings |

**A vulnerable dependency version is not resolved by Semgrep finding zero alerts in `node_modules`.** That belongs to SCA/dependency management. However, **custom patches** inside vendored code can introduce vulnerabilities owned by the organization and require matching coverage.

## 14. Tracked, Untracked, Ignored Files, and Submodules: Inspecting the Real Snapshot

A path existing on disk is not guaranteed to be selected by Semgrep; conversely, a Git-tracked file can still be excluded by Semgrep under a separate policy.

### Four File States to Check

| File state | Example | Question |
|---|---|---|
| **Tracked** | Committed controller | Is it excluded by Semgrep ignore or CLI exclude? |
| **Untracked** | Newly created file in working tree | Does the scan mode inspect it, or only tracked files? |
| **Ignored by Git** | `build/generated/…`, `.env.local` | Skipped by VCS filters; are other controls needed? |
| **Submodule or linked workspace** | Separate shared auth library | Did CI check out/fetch the exact commit; does the target exist? |

A PR pipeline may operate only on the **checkout repository snapshot**; post-checkout codegen files, modules outside sparse checkouts, or unfetched Git submodules will not be inspected even if `--include` patterns look right.

### Git Status Investigation Commands (Run in Authorized Repos)

```bash
# List tracked files in a hypothetical directory.
git ls-files -- services/orders/src/main

# Check why Git ignores a specific untracked path.
git check-ignore -v -- services/orders/build/generated/sources/example.java

# Inspect working tree for uncommitted or modified files.
git status --short
```

**Limitation:** `git ls-files` lists files known to Git, not a list guaranteed scanned by Semgrep. `git check-ignore` explains only Git rules; skips caused by `.semgrepignore`, CLI exclusions, parser/size limits, or rule path filters require inspecting **Semgrep diagnostics** separately. Depending on version, tracked files may not behave identically to untracked files under `check-ignore`; do not use one command as an oracle for all targets.

### Security Risk of Ignored Files Containing Secrets

A `.env.local` holding real credentials must never be fed into source SAST merely to prove target coverage; it **must never be committed or packaged into artifacts**. Maintain proper secret-exposure detection and response, audit Git history, and manage secrets via approved vaults. The fact that a file is skipped by a scanner **does not** make its contents safe to share.

## 15. Monorepos and Multi-Module Repos: Scoping by Ownership

Suppose a monorepo has 6 services and 2 shared libraries. Two common approaches exist:

- **One full scan from repo root**, with per-language and path-type rulepacks, using target diagnostics to report coverage.
- **Multiple shards by service/language**, with an aggregator manifest confirming every mandatory shard completed.

### Sharding by Service

```mermaid
flowchart TD
    A["Inventory services + shared modules"] --> B["Orders scan"]
    A --> C["Billing scan"]
    A --> D["Notifications scan"]
    A --> E["Shared security scan"]
    B --> F["Aggregator"]
    C --> F
    D --> F
    E --> F
    F --> G{"All required targets analyzed?"}
    G -->|No| H["SCAN_INCOMPLETE"]
    G -->|Yes| I["Normalize findings + policy gate"]
```

A shard scanning only `services/orders/**` may fail to detect source-to-sink flows crossing `shared/security/**`. Evaluate whether your engine/mode supports interfile analysis across that scope; passing files into two independent jobs **does not create cross-job dataflow**.

### Avoiding Missed Modules When Services Are Added

Do not hardcode `orders` and `billing` in workflows forever. When `services/notifications` appears, have a process to:

1. Update inventory and ownership.
2. Check language, framework, and build.
3. Add it to target scopes and rulepacks.
4. Add the expected module to the coverage gate.
5. If detector support is missing yet, report `COVERAGE_GAP` with an owner and deadline.
6. Review the corresponding DAST/runtime surface.

### Sharding by Language

A Java security-rules job is not proof that React TypeScript was checked, and vice versa. You can run separate rules:

```bash
# Two illustrative commands from repository root for approved scopes.
semgrep scan --config rules/java-security.yml services/orders/src/main
semgrep scan --config rules/ts-security.yml web/src
```

Call the outcome "whole repo" only if **every mandatory scope** has its corresponding job and the aggregator catches missing jobs. Coverage must account for Java, Kotlin, JS, TS, YAML, HTML, and all languages actually present in the inventory.

## 16. Building an Explicit Path Policy Instead of Stacking Arbitrary Globs

A sound configuration answers both **why we scan** and **why we do not scan**.

### Sample Classification Table

| Glob / path | Decision | Rationale | Owner |
|---|---|---|---|
| `services/**/src/main/java/**` | REQUIRED | First-party Java production source | Backend |
| `services/**/src/main/kotlin/**` | REQUIRED | First-party Kotlin production source | Backend |
| `shared/security/**` | REQUIRED | Shared auth/authorization helpers | Platform/AppSec |
| `web/src/**/*.{ts,tsx}` | REQUIRED | Client-side logic and DOM | Frontend |
| `services/**/src/main/resources/templates/**` | REQUIRED_WITH_RULES | SSR output contexts | Web/AppSec |
| `services/**/src/main/resources/application*.yml` | REQUIRED_WITH_RULES | Security-relevant configs | Platform |
| `api-spec/**` | REQUIRED_WITH_RULES | API contracts, input surface | API owner |
| `infra/k8s/**` | SEPARATE_POLICY | Deployment/IaC, separate rules | DevOps |
| `web/node_modules/**` | EXCLUDED_FROM_SOURCE_SAST | Third-party packages | SCA owner |
| `web/dist/**` | EXCLUDED_FROM_SOURCE_SAST | Build artifact built from scanned source | Frontend |
| `services/**/build/classes/**` | EXCLUDED_FROM_SOURCE_SAST | Binary artifacts | Build owner |
| `services/**/build/generated/**` | REVIEW_BY_GENERATOR | Generated source may contain runtime logic | Service owner |
| `vendor/modified-forks/**` | REQUIRED_OR_SEPARATE_JOB | Organization-maintained fork | Library owner |
| `fixtures/**` | SELECTIVE | Test data / rule fixtures | QA/AppSec |

**This is a sample inventory, not a Semgrep config file.** Patterns like `**/*.{ts,tsx}`, brace expansion, or nested globs may not be supported identically by every layer's glob parser compared to a learner's shell; verify with a PoC on the pinned tool version. Avoid mechanically copying inventory entries into CLI flags.

### Four Design Principles

1. **Critical paths first:** list `REQUIRED` targets directly from the threat model.
2. **Justified exclusions:** exclude only when proven low value or covered by compensating controls.
3. **Classify by nature, not folder name:** `generated` and `vendor` can hold first-party edits.
4. **Automated verification:** whenever path rules or ignores change, test target discovery and track coverage drift.

An incomplete policy may be safer than one assumed complete without measuring actual targets: the first makes gaps visible, while the second breeds false confidence.

## 17. When a File Was "Selected" Yet Remains Unanalyzed

Target selection is only **the first gate**. Other reasons can prevent a file from contributing findings:

- File extension/language does not match any active rule.
- Parser cannot handle the language version or framework syntax.
- File exceeds size limits, is binary, or hits resource caps.
- Timeouts, parse errors, or engine errors.
- Rule-level `paths.include` fails to match even though the scan root includes the file.
- Rules are too specific to catch the real pattern.
- The file holds metadata only, while the flaw sits in separate generated runtime code.
- Custom wrappers, sanitizers, or taint propagation are unmodeled.
- PR scope displays only **new findings**, hiding existing alerts even though they exist.
- File was not generated/copied into the container when the scanner ran.
- A wrapper script scanned an empty directory by mistake.

### Distinguishing Four States

| Status | Meaning | Action required |
|---|---|---|
| `SELECTED_AND_ANALYZED` | File passed through parser and relevant rules | Findings can be evaluated |
| `SELECTED_BUT_NO_RELEVANT_RULE` | Target present, no applicable rules | Assess rule coverage |
| `SKIPPED_BY_POLICY` | File dropped by ignore/include/exclude | Review intent and risk |
| `FAILED_OR_UNPARSED` | File not processed properly | Report coverage gap, fix parser/budget |
| `MISSING_FROM_SNAPSHOT` | File absent from workspace | Fix checkout/codegen/build timing |

These are **team-defined governance statuses**, not verbatim Semgrep CLI enums. When generating reports, document mappings from the tool version's real diagnostics.

### "Zero Findings" Is Not Enough

Even in `SELECTED_AND_ANALYZED` state, a rule may fail to model source–sink paths across wrappers. You need **positive fixtures for priority flaw classes** plus triage with CodeQL/DAST to understand detection limits.

## 18. Observing Actual Targets and Skip Reasons

A `semgrep scan` command can provide scanned-file counts, skipped files, and diagnostics depending on mode, CLI version, and output format. Reliable operation **collects evidence from the pinned version** rather than trusting plain "success" text.

### Illustrative Investigation Commands

```bash
# From the lab repository root.
semgrep scan --config rules/security --verbose .

# Export JSON to a restricted location for version-aware pipeline parsing.
semgrep scan --config rules/security \
  --json \
  --output restricted-semgrep-results.json \
  .
```

**Note:** `--verbose` can print paths and context into CI logs; restrict access if the repo holds sensitive info. `restricted-semgrep-results.json` can contain snippets/secret literals; do not upload it to public artifacts.

### What to Inspect?

| Data | Question |
|---|---|
| Tool version/mode | Is it the expected CLI and rule engine? |
| Scan roots | Are the repository directory and target arguments accurate? |
| Scanned paths | Are all required source files present? |
| Skipped paths/reasons | Due to `.semgrepignore`, `.gitignore`, CLI flags, size/parse, or something else? |
| Rules loaded | Did the rulepack load cleanly, or were there invalid configs? |
| Language/parser warnings | Did Java/Kotlin/TSX/YAML error out or get skipped? |
| Errors/exit status | Did it fail while a wrapper swallowed the error? |
| Findings | Do they carry location, rule ID, severity, and provenance? |
| Output manifest | Were commit/ruleset/coverage saved for future comparison? |

Semgrep JSON may include path/error fields varying by version; **do not hardcode production parsers around unverified fields**. Test with fixtures having deliberately skipped files, inspect the real schema, and write schema validation for that version.

### Strange Path Investigation Playbook

Suppose `services/orders/src/main/java/OrderController.java` exists yet the scanner stays silent despite containing a canary detector:

1. Verify the file actually existed in the workspace when the scan ran.
2. Check working directory, scan roots, and CLI arguments.
3. Check `.gitignore`/`.semgrepignore` and exclude/include patterns.
4. Check that the rulepack loaded and `languages` includes `java`.
5. Check parse diagnostics and target size/time limits.
6. Scan the single file in the **lab** with a trusted probe rule.
7. If the probe matches in isolation but not during repo scans, investigate target discovery/ignores.
8. If the probe fails even in isolation, investigate rule syntax/parser/language.
9. After fixing, run full tests and verify what other files the glob affects.
10. Record the root cause in coverage policy rather than applying a temporary command hack.

## 19. Self-Testing Path Configs with a Harmless Probe Rule

You do not need to inject a dangerous vulnerability into a repo to test includes/excludes. Create **a tiny Java fixture** in the **lab** with an easily recognized pattern and a rule used purely to measure file discovery.

### Exercise-Only Probe Rule

```yaml
# rules/target-probe.yml - LAB/TEST USE ONLY
rules:
  - id: java-target-reached-probe
    languages: [java]
    severity: INFO
    message: Test-only marker: this Java source reached the rule.
    pattern: System.out.println("TEST_ONLY_SEMGREP_TARGET_PROBE")
```

### Mandatory-to-Scan Fixture File

```java
// services/orders/src/main/java/lab/RequiredProbe.java
// Synthetic fixture file; never used in production.
class RequiredProbe {
    static void probe() {
        System.out.println("TEST_ONLY_SEMGREP_TARGET_PROBE");
    }
}
```

### Fixture File Used to Test Exclusions

```java
// services/orders/build/generated/lab/GeneratedProbe.java
// Exists only in an isolated PoC workspace.
class GeneratedProbe {
    static void probe() {
        System.out.println("TEST_ONLY_SEMGREP_TARGET_PROBE");
    }
}
```

### Trial Runs in a Demo Sandbox/Repo

```bash
# In the demo repo matching the structure above.
semgrep scan --config rules/target-probe.yml --json \
  --output probe-full.json .

# Test an intentional exclude without altering production sources.
semgrep scan --config rules/target-probe.yml \
  --exclude 'services/orders/build/generated/**' \
  --json \
  --output probe-excluded.json .
```

**Expected:** When the probe file exists and is not ignored, the Java rule should locate the marker in `RequiredProbe.java`. The outcome on `GeneratedProbe.java` depends on current file-discovery rules; if `.gitignore` already skips it, even the full run may miss it upfront. Do not assert it will appear without verifying VCS/ignore behavior.

### Reading Results Properly

- **Required probe missing:** signal to investigate rules, file discovery, or parser; production source cannot be claimed covered.
- **Generated probe missing in both runs:** likely ignored upfront, missing file, or rule mismatch; does not yet prove the exclude flag worked.
- **Generated probe present in full run but absent in excluded run:** evidence the flag affected this fixture.
- **Other files unexpectedly dropped:** exclude pattern is too broad or rule scopes are unclear; fix the policy.
- **Marker appears in output from a different file:** check for identical strings elsewhere using finding `path` and distinct probe IDs if needed.

**Probe fixtures prove only that a file path can reach a rule under the tested configuration**, not that the production ruleset catches every flaw. After the PoC, remove/avoid packaging fixtures into runtime, or keep them in managed test areas excluded from production builds per policy.

## 20. Testing with Real Flaw Cases and Safe Controls

Once target selection is verified, test whether the rulepack **actually detects priority flaw classes**. Both Java cases below are strictly for static labs and must never be deployed publicly.

### Java Source SQL Injection Risk Case

```java
// LAB ONLY: intentionally flawed example for scanner analysis.
class UnsafeOrdersSearch {
    private final org.springframework.jdbc.core.JdbcTemplate jdbc;

    UnsafeOrdersSearch(org.springframework.jdbc.core.JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    Object find(String userInput) {
        String sql =
            "SELECT id FROM orders WHERE code = '" + userInput + "'";
        return jdbc.queryForList(sql);
    }
}
```

### Safe Parameter-Binding Control Case

```java
class SafeOrdersSearch {
    private final org.springframework.jdbc.core.JdbcTemplate jdbc;

    SafeOrdersSearch(org.springframework.jdbc.core.JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    Object find(String userInput) {
        return jdbc.queryForList(
            "SELECT id FROM orders WHERE code = ?",
            userInput
        );
    }
}
```

### Checklist When Running Real Semgrep Rulesets

1. Are both files in the target set and did the Java parser run?
2. Did the SQLi rule run on them?
3. Did `UnsafeOrdersSearch` alert? If not, was it path or rule logic?
4. Did `SafeOrdersSearch` emit a false alert?
5. If input crosses multiple functions, does the detector support dataflow?
6. If SQL concatenation occurs inside generated source, is it still scanned?
7. If you exclude generated source and scan only generator templates, is runtime codeflow still visible?
8. Are complementary CodeQL queries/models needed for cross-file flows?
9. If staging DAST misses SQLi, was the endpoint actually called with valid auth and fixtures?
10. Was the fix verified with the exact same rulepack, artifact, and coverage?

**Never treat a Semgrep finding as proof of exploitation.** Pattern detection is a signal; confirming SQLi requires source-to-sink evidence and real runtime/parameterization conditions. Run DAST strictly within authorized scope with synthetic data, never sending impactful payloads to unowned systems.

## 21. CI Example: Separating Scan Commands from Coverage Checks

Below is a GitHub Actions skeleton illustrating root configuration and control checks. **It is not yet a security-ready pipeline**: paths/rulesets are illustrative and coverage checkers must be implemented by the project.

### Illustrative Workflow

```yaml
name: semgrep-source-scope-review

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  semgrep:
    runs-on: ubuntu-latest
    timeout-minutes: 35
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Setup Python for Semgrep CLI
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install approved Semgrep CLI
        run: |
          # Illustrative: real CI must pin version.
          python -m pip install semgrep

      - name: Verify expected directories exist
        run: |
          test -d services/orders/src/main
          test -d shared/security/src/main
          test -d web/src

      - name: Scan approved source roots
        run: |
          mkdir -p restricted-output
          semgrep scan --config rules/security \
            --json \
            --output restricted-output/semgrep.json \
            services/orders/src/main \
            shared/security/src/main \
            web/src

      - name: Verify report is present
        run: |
          test -s restricted-output/semgrep.json

      - name: Gate coverage before publication
        run: |
          # In a real system: parse report/diagnostics per version schema,
          # compare scanned files against inventory.
          # FAIL on missing required files/modules or parser errors.
          echo "Replace with approved coverage-check program"
```

### What This Workflow Demonstrates and What It Does Not Prove Yet

**Demonstrated:** roots must be explicit, raw Semgrep output must not go straight into public artifacts, and scan vs. coverage steps are separated.

**Not yet guaranteed:** pinned rulepack and CLI versions, branch protection, parser/skip validation, sanitized reporting, full source inventory, CodeQL/DAST coverage, or severity gates. Since the last step is only `echo`, **running the skeleton as-is and seeing PASS must not be treated as a passing security gate**.

### Additional Requirements for Real Deployment

- Pin action versions to immutable commits and CLI images/packages per supply-chain policy.
- Validate rulepack provenance and `rules/security` scope.
- Source the inventory from owner-reviewed records; never let PR authors edit expected targets to bypass gates.
- Parse Semgrep output against a verified schema, inspecting `errors`/diagnostics and actual scanned targets.
- Ensure target roots/ignore rules do not accidentally drop `application.yml`, templates, or shared libraries.
- Distinguish new findings, legacy debt, false positives, and accepted risks.
- Never upload JSON containing source snippets/secrets; publish sanitized summaries only.
- Tune rulepacks and depth for PRs; let scheduled full scans cover paths omitted from PR scopes.
- If the scanner job fails, downstream jobs may collect **restricted** diagnostics, yet the gate must not PASS.

## 22. PR Scans, Changed Files, and Full Scheduled Scans

A PR scan does not necessarily scan only modified files. At least three models exist:

1. **Changed-file scan:** scans only files in the diff (fast, yet risks missing shared libraries or cross-file source-to-sink flows).
2. **Full analysis + PR-only findings:** scans broadly while gating only new alerts against a baseline.
3. **Incremental engine scan:** engine optimizes via cached analysis state, potentially still needing files outside the diff.

### Impact of Include/Exclude in Each Mode

| Mode | What to watch | Risk |
|---|---|---|
| Changed files | Base/head diff, renames, deletions, shared dependencies | Misses sinks in unchanged files |
| Full analysis / PR reporting | Target inventory and baseline | Tool runs full yet reporting gets misread as "diff-only scan" |
| Incremental engine | Cache invalidation, versions, intact scope? | Stale results or misconfigured cache paths |
| Scheduled full | All mandatory targets, generated code, rules, CI budget | Cron runs while missing a module |
| Release verification | Matching commit/deploy artifact and profiles | Code and report cannot be reconciled |

### When PRs Modify These Files, Expand Scope If Needed

- Shared authentication/authorization helpers.
- Dependency/build/version configs.
- Generator templates or OpenAPI schemas.
- Framework security configurations.
- Ignore files, rulesets, or CI scripts.
- API gateway, proxy, session, or route mappings.
- DTO validation or serialization helpers.
- Compiler/codegen upgrades altering outputs.

**A PR editing only `.semgrepignore` can introduce major risk**: it modifies a **security control**, not "just a config file." Require AppSec/code-owner review for ignore edits and run coverage tests.

## 23. Governing `.semgrepignore` and Scope Changes Like Security Code

Certain PR types should be flagged as security-sensitive:

| Change | Risk | Suggested review policy |
|---|---|---|
| Adding `--exclude services/orders/**` | Loses an entire service | Block without approval and alternate coverage |
| Narrowing `--include` to frontend only | Backend loses scanning | Coverage diff + owner review |
| Adding `**/generated/**` to ignore | Loses generated security logic | Review G1–G6 inventory |
| Rule-level `paths.exclude` on controllers | Rule stops inspecting HTTP sources | Run rule fixture tests and get owner review |
| Changing `working-directory` | Roots and relative globs shift | Re-run target inventory check |
| Upgrading Semgrep CLI | Ignore/target/schema behavior can shift | Pin and compare versions |
| Changing codegen output location | Generated targets vanish | Update inventory and scan health |
| Dropping `src/main/resources/**` | Loses template/config findings | Is there a replacement policy? |
| Dropping a shared module from PR scans | Loses inter-module coverage | Add full/impact tests |

### Review Controls

1. Make diffs to ignore files, CLI flags, and rule paths clearly visible.
2. Show reviewers **before/after target counts and any lost required files**.
3. Require a rationale, owner, effective scope, and review cadence for every new exclusion.
4. Include fixture tests proving the glob behaves as intended.
5. Retain scan evidence on both head and baseline commits where comparable.
6. Prevent "silent waivers" via ignore edits.
7. Never let a drop in finding counts justify approving a scope reduction.

### "Unknown" Paths Must Not Auto-Pass

A new service appearing at root that fails to match `--include` should trigger `NEW_TARGET_REVIEW_REQUIRED`, not automatically count as "out of scope" if it sits inside the product inventory. When enforcing module/service ownership policies, separate exception approval authority from code authors so teams cannot exempt their own code from checks.

## 24. Scan Manifest: Recording Scope and Exclusion Rationales

A **scan manifest** record establishes the technical basis of a scan result:

```yaml
# Example internal schema, NOT a direct Semgrep config file.
scan_id: SAST-SEMGREP-SCOPE-003
service: orders-platform
trigger: scheduled-full
mode: semgrep-scan
commit_ref: approved-test-commit
tool:
  name: Semgrep
  version: approved-pinned-version
rulepack:
  ref: approved-rules-digest
working_directory: repository-root
requested_roots:
  - services/orders/src/main
  - services/billing/src/main
  - shared/security/src/main
  - web/src
targets:
  required_inventory_ref: appsec-source-inventory-v2
  expected_required_modules: 4
  analyzed_required_modules: PENDING
  scan_status: PENDING
ignore_policy:
  semgrepignore_ref: approved-commit
  gitignore_ref: approved-commit
  cli_exclusions:
    - web/node_modules/**
    - web/dist/**
generated_code:
  - path: services/orders/build/generated/**
    classification: REVIEW_BY_GENERATOR
    coverage_decision: PENDING
report:
  raw_storage: restricted
  published_summary: BLOCKED_UNTIL_VALIDATED
  parser_validation: PENDING
  coverage_validation: PENDING
owner: appsec-team
```

**This is synthetic data.** `PENDING` fields must never flip to `PASS` without actually reconciling diagnostics against the inventory. A manifest pre-filled solely from the command line **does not substitute for proof the scanner actually ran**.

### Why Maintain a Manifest?

- Reproduce why any file was included or omitted in a run.
- Distinguish new findings caused by code edits from rule/target changes.
- Catch **coverage drift** when new modules appear.
- Avoid closing legacy findings simply because they "disappeared" after an exclude.
- Trace who approved skipping a generated directory.
- Link Semgrep with CodeQL and DAST where blind spots appear.
- Supply sufficient evidence to quality gates without exposing raw code or tokens.

## 25. Useful Coverage Metrics and Their Limitations

### Module/File Metrics

You can measure:

\[
C_{\text{modules}} =
\frac{\text{required modules analyzed successfully}}
{\text{required modules in approved inventory}}
\]

\[
C_{\text{files}} =
\frac{\text{required source files analyzed}}
{\text{required source files in approved snapshot}}
\]

**Important:** `analyzed` requires an operational definition. A file passing discovery without an applicable parser or rule cannot count as **coverage for that vulnerability class**.

### Rule and Control Metrics

- Count of security rules loaded and executed cleanly on the right languages.
- Count of target parse errors, timeouts, or file-size skips.
- Count of required modules and paths ignored.
- Share of security-critical generated code with explicit coverage decisions.
- Count of positive/negative rule fixtures still passing.
- Verified new Semgrep/CodeQL findings, FPs, and manual-review FNs.
- Approved vs. unapproved target scope changes.
- Successful scheduled full scans and freshness.
- Verified DAST routes/roles when supplementing runtime coverage.

### Never Optimize Blindly by File Count

One `SecurityConfig.java` file carries far greater security weight than 200 empty generated DTOs. Thus, 99% file coverage still fails if the missing 1% is the authentication route or SQL builder.

**Use both mandatory checklists and quantitative metrics.** If `shared/security/**` is mandatory, missing that directory is a **FAIL**, regardless of high overall percentages.

## 26. Scenario-Based Troubleshooting: Why Are Findings Missing?

| Scenario | Likely cause | Confirmation check |
|---|---|---|
| `results=[]` despite known SQL concat fixture | File ignored or rule mismatched | Target probe + rule fixture |
| Java controllers report findings, Kotlin service silent | Kotlin outside include/ruleset | Inventory + parser/rule languages |
| CodeQL catches flow, Semgrep misses | Interfile/model or rule differences | Compare queries/rules and scope |
| Generated source un-scanned | Not built pre-scan or Git-ignored | Check build timing, target diagnostics |
| PR clean yet full scan flags old helper | PR scanned changed files only or new reachability | Check scan root, dataflow, and commit |
| 0 findings after switching working directory | Relative root changed | Check `pwd`/working-directory and args |
| XSS rule skips Thymeleaf | Language/rule paths mismatched | Review template rules and `paths` |
| Alerts vanish after excluding all `resources` | Dropped templates, configs, SQL migrations | Diff target lists |
| Scan crawls due to `node_modules` | Third-party tree / duplicates | Selective ignore, separate SCA |
| Editing `.semgrepignore` drops 300 alerts | Coverage regression, not remediation | Compare before/after paths |
| Flood of SQL alerts in generated clients | Duplicate pattern or generator root cause | Triage + normalize canonical findings |
| Semgrep passes yet CodeQL fails Gradle extract | Different scan integrity | Don't merge tools into "full pass" |
| ZAP 0 alerts despite Semgrep HTML sink | DAST never reached auth/route/DOM | Guided staging journey + context assertions |
| Semgrep report exposes key in snippet | Publication safety failure | Sanitize/restrict; rotate if real secret |
| Untracked source absent in CI | Checkout/commit/codegen mismatch | Verify snapshot and expected paths |

**Triage methodology:** always separate **target discovery → parsing/rule selection → detection → runtime verification → reporting**. Jumping straight to "Semgrep false negative" when the file was never even targeted sends the team fixing the wrong thing.

## 27. Hands-On Exercise: Designing Ignores/Includes for a Hypothetical Monorepo

**Context:** Application `orders-platform` has a Java Spring backend, Kotlin notification worker, TypeScript SPA, and generated OpenAPI client code. The team runs a blanket command:

```bash
semgrep scan \
  --config rules/security \
  --exclude '**/build/**' \
  --exclude '**/generated/**' \
  --exclude '**/src/test/**' \
  .
```

This command **may** filter unnecessary files, yet it can also drop critical generated security glue and necessary test fixtures while offering no proof of runtime/module coverage.

### Task 1 — Build the Inventory

Complete the table for these paths:

| Path | Data type | Runs in production? | Recommended decision |
|---|---|---|---|
| `services/orders/src/main/java/**` | First-party Java | Yes | REQUIRED |
| `services/notify/src/main/kotlin/**` | First-party Kotlin | Yes | REQUIRED if supported by tool/rules |
| `shared/security/src/main/**` | Shared policy | Yes | REQUIRED |
| `web/src/**` | Frontend TypeScript | Yes | REQUIRED |
| `web/src/generated/client.ts` | Generated API client | Yes | REVIEW_BY_GENERATOR |
| `services/orders/build/generated/sources/**` | Codegen/annotation processor | Depends on file | REVIEW_BY_GENERATOR |
| `services/orders/src/main/resources/templates/**` | SSR templates | Yes | REQUIRED_WITH_RULES |
| `services/orders/src/main/resources/application.yml` | Runtime config | Yes | REQUIRED_WITH_RULES |
| `web/node_modules/**` | Dependencies | Bundled, not first-party source | EXCLUDE_FROM_SOURCE_SAST + SCA |
| `web/dist/**` | Build output | Deployed | Exclude if source/provenance controlled |
| `fixtures/test-only/**` | Synthetic test data | No | SELECTIVE |
| `vendor/custom-fork/**` | Modified third-party code | Yes | REQUIRED/SEPARATE_JOB |

Never fill in "generated = harmless" before inspecting source of truth and runtime behavior.

### Task 2 — Draft a Policy Tightening Broad Exclusions

Propose:

- Keep excludes for verified build binaries and caches.
- Drop blanket `**/generated/**` until classified.
- Assign a dedicated job/coverage decision for `build/generated/sources/**` and `web/src/generated/**`.
- Use rule `paths` to curb contextual noise rather than dropping targets from all rules.
- Retain source security configs and templates even though they are not Java.

### Task 3 — Verify Against Fixture Files

Create **2 test-only Java probe files** in a demo repo: one in first-party source, one in generated source. Run `rules/target-probe.yml` from Section 19 with and without `--exclude`. Inspect which files Semgrep actually reports as matched/skipped; diagnose causes if output differs from predictions.

### Task 4 — Test Real Detection Rules

Run the approved rulepack against `UnsafeOrdersSearch` and `SafeOrdersSearch` (Section 20); record observed results and reasons. If Semgrep finds nothing, check **targets/rules** before blaming detector false negatives.

### Task 5 — Design the CI Gate

Requirements:

- Java modules, Kotlin (when supported by rules/models), shared security, and TS production source must have profile-appropriate coverage.
- Unknown generated code requires owner review.
- Parse errors or skipped required files → `SCAN_INCOMPLETE`.
- Rulepack load failure → `SCAN_FAILED`.
- Confirmed new high/critical findings → gate per policy.
- Never upload raw Semgrep JSON containing source/secrets.
- Periodic full scans cover gaps left by narrowed PR scopes.

### Task 6 — Decision Report

```yaml
exercise_id: SAST-SEMGREP-PATHS-003
service: orders-platform
status: DESIGN_ONLY
scan:
  tool: Semgrep
  version: pinned-in-real-ci
  working_directory: repository-root
  scope: approved-source-inventory
targets:
  required: [orders-java, notify-kotlin, shared-security, web-ts]
  generated_review: [openapi-client, java-annotation-output]
  excluded_with_reason: [node_modules, build-binaries, dist]
tests:
  target-probe: NOT_RUN
  sql-positive: NOT_RUN
  sql-negative: NOT_RUN
coverage:
  required_modules: NOT_VERIFIED
  parse_and_rule_health: NOT_VERIFIED
publication: sanitized-summary-only
owner: appsec-and-service-teams
```

**`DESIGN_ONLY` means only a plan exists**, not that Semgrep actually executed successfully.

## 28. Self-Check Questions

1. **Does `semgrep scan .` guarantee every file in the repo is scanned?** No. Ignores, languages/rules, parser/size limits, and workspace state still apply.
2. **What does `--include` do?** Restricts targets by pattern for that run; test its semantics alongside other filters.
3. **What does `--exclude` do?** Drops targets by pattern; overly broad patterns create blind spots.
4. **Are `.gitignore` and `.semgrepignore` identical?** No. They serve different mechanisms; their interaction depends on version/mode.
5. **Will Semgrep definitely scan a tracked file even if `.gitignore` matches it?** Never assume so; verify the actual target set.
6. **Does rule `paths.exclude` always remove a file from all rules?** No; it constrains only that rule's scope.
7. **If Semgrep reports 0 alerts, is SQLi definitely absent?** No, if files, rules, or parsers failed to run properly.
8. **Should all of `generated/**` be excluded?** Not before classifying runtime behavior and generators/sources of truth.
9. **Should we care if generated OpenAPI client code logs tokens?** Yes; generated runtime code can still leak data.
10. **Can we scan only generator templates?** Depends on risk; evaluate generated outputs and verify behavior.
11. **Does excluding `node_modules` from source SAST mean dependencies are safe?** No; use SCA and dependency management.
12. **Are HTML template files scanned by Java rules?** Not by default; matching rules/languages are required.
13. **Does CI working directory affect targets?** Yes. Relative roots and globs can change meaning.
14. **Does a file entering the target set prove SQLi rules ran on it?** No; language, rule paths, and models also matter.
15. **Why use a probe fixture?** To prove files reach parsers/rules under the active configuration.
16. **If a probe does not match, does that prove the directory was excluded?** Not necessarily; rules, parsers, or the file itself may be missing/mismatched.
17. **Is a file skipped due to a parse error a TN?** No; it is a coverage gap.
18. **Should PRs editing `.semgrepignore` require security review?** Yes; they can make real findings vanish.
19. **If two shards PASS, was the full repo definitely scanned?** No, if the inventory includes a third shard/module that never ran.
20. **Should an alert be marked fixed when it vanishes after an ignore edit?** No; check coverage and root cause.
21. **Do Semgrep and CodeQL replace ZAP DAST?** No; SAST analyzes code while DAST observes runtime.
22. **Are 0 ZAP alerts trustworthy when routes only return 401?** No; authentication coverage is incomplete.
23. **What makes a good coverage metric?** Combining required paths/modules, parser/rule health, and risk-sensitive targets—not raw file count alone.
24. **Can raw Semgrep JSON be published directly on shared tickets?** Not by default; source snippets or secrets may leak.
25. **Why schedule periodic full scans alongside PR scans?** To cover changed-file blind spots, rule updates, and target-scope drift.

## 29. Checklist Before Locking Semgrep Scope

- [ ] Inventoried services/modules, languages, frameworks, and key file formats.
- [ ] Identified actual working directory and scan roots on CI runners.
- [ ] Distinguished target discovery, rule-level paths, parsing, and detection.
- [ ] Used `--include` deliberately without accidentally dropping backend/shared security.
- [ ] Reviewed `--exclude` per group without blanket patterns to reduce alerts.
- [ ] Verified `.gitignore`, `.semgrepignore`, and target-affecting flags on the pinned version.
- [ ] Accounted for tracked/untracked/ignored files, submodules, and generated outputs in the snapshot.
- [ ] Covered Java/Kotlin/TS production sources, templates, and configs with appropriate rules.
- [ ] Classified generated code by generator source, runtime role, and ownership.
- [ ] Separated generated DTOs/types from generated HTTP/security/query runtime logic.
- [ ] Documented rationale, owner, compensating controls, and review date for any generated code excluded from SAST.
- [ ] Avoided lumping vendor/SCA, build artifacts, and test fixtures together with generated source.
- [ ] Tested rule `paths.include/exclude` with fixtures and confirmed no blind spots for other rules.
- [ ] Tested positive/negative probes and a real security rule case using synthetic data.
- [ ] Inspected scanned/skipped/errors in diagnostics for the pinned tool version.
- [ ] Never equated exit code 0 or `results=[]` with whole-source safety.
- [ ] Scan integrity and coverage gates distinguish `SCAN_FAILED`, `SCAN_INCOMPLETE`, and `PASS_WITHIN_SCOPE`.
- [ ] CI writes manifests capturing commit, tool, rulepack, roots, ignores, coverage, and owner.
- [ ] Changes to ignores, roots, or rule paths require code-owner/AppSec review.
- [ ] Fast PRs define analysis/reporting scope explicitly; periodic full scans cover the rest.
- [ ] Never marked findings fixed merely because target filters changed.
- [ ] Protected raw Semgrep reports; shared only sanitized summaries.
- [ ] Defined escalation paths to CodeQL/DAST or manual review when sources/rules/parsers are unsupported.
- [ ] Established revalidation procedures when repos/modules, codegen, or Semgrep versions change.

**Conclusion:** Configuring paths for Semgrep is a **security control-scope decision**, not merely a runtime optimization. `--include`, `--exclude`, `.semgrepignore`, `.gitignore`, scan roots, and rule-level `paths` must be understood and **verified against the actual snapshot, tool version, working directory, and rulepack**. Generated code must be classified by runtime role and source of truth; never assume a `generated` folder is harmless. Reliable results require a **mandatory inventory, scanned/skipped/parse-error data, fixture-backed PoCs, and a fail-closed coverage gate**. By pairing Semgrep with CodeQL for complex dataflows and ZAP for staging behavior verification, DevSecOps teams can cut duplicate noise without losing sight of critical source code in CI/CD.

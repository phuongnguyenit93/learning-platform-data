# Identifying the Repository, Project, Modules, Languages, and Branches to Analyze

Before running continuous code quality analysis, the team needs to identify the exact code that the tool will read and evaluate. The analysis scope includes the repository, project, modules, languages, source directories, test directories, and the branch or revision being checked. If the scope is wrong, results may miss files, double-count code, overlook issues, or apply the wrong quality profile and quality gate.

In the **Continuous Inspection Fundamentals** module, defining the scope is the foundational step for integrating quality evaluation into commits, pull requests (PRs), and CI. A clear scope helps the team track new code quality, read coverage, duplication, and complexity accurately, and know which code owners are responsible for handling a warning.

## 1. What is analysis scope and why define it upfront?

The analysis scope is the set of files and revisions included in an analysis run, together with how the tool classifies those files. The scope typically answers the following questions:

- Which repository and root directory does the code live in?
- Which project or modules need to be checked?
- Which languages appear within that scope?
- Which directories and file types are production source, test code, generated code, or third-party dependencies?
- Which branch, commit, or PR changes does the tool need to analyze?
- Which baseline revision is used to identify new code?

These decisions directly affect the results. For example, if a directory containing test code is classified as production source, metrics may misrepresent the purpose of the code. If a generated code directory is included in the analysis as team-written code, the report may contain many warnings that are difficult to act on. If CI analyzes the wrong branch or lacks Git history, the tool may compare new code inaccurately.

The scope needs to be broad enough to cover the code the team is responsible for, yet clear enough to properly exclude files that are not evaluation targets. Exclusions must have a rationale and be documented; overly broad exclusions can hide real quality issues.

## 2. Distinguishing repository, project, and module

These three concepts are related but not identical. Understanding the structure properly helps select the right root directory and avoid configuring an analysis run that covers too much or too little code.

| Concept | Meaning | Example |
|---|---|---|
| Repository | Git repository storing source code and change history | `customer-platform` |
| Project | Software product or unit developed, built, and released | Customer management platform |
| Module | Component with functional or build boundaries inside a project | `customer-api`, `customer-web`, `shared-library` |

A repository can contain one simple project, multiple independent projects, or one large project made up of many modules. Conversely, a product can also be split across multiple repositories. Therefore, analysis boundaries should not be inferred solely from the repository name.

### 2.1. Identifying the repository and root directory

The repository root is usually where the `.git` directory resides or the working directory that CI checks out. This is the reference point for understanding relative paths, directory structure, and Git history.

Several commands help verify the repository in a development environment:

```bash
git rev-parse --show-toplevel
git status --short --branch
git remote -v
git rev-parse HEAD
```

These commands respectively show the root path, current status and branch, configured remotes, and the current commit hash. In CI, verify whether the checkout actually retrieves the expected repository and revision. Do not rely on the workspace directory name because runners may assign different directory names between runs.

If CI checks out a repository into a subdirectory of a larger workspace, clearly identify which directory serves as the project base directory used by the analysis tool. Source paths, test paths, coverage reports, and configuration files must be resolved using the same convention.

### 2.2. Defining project boundaries

Project boundaries should reflect how the team develops, builds, tests, and takes ownership of the software. You can rely on:

- Build or workspace configuration files, such as `pom.xml`, `settings.gradle`, `build.gradle`, `package.json`, solution files, or equivalent workspace configurations.
- Release boundaries: which components are packaged or deployed together?
- Ownership boundaries: which team owns the code, reviews changes, and resolves warnings?
- Dependency relationships: which module depends on which module?
- CI structure: which components are built/tested together and can be analyzed independently?

Not every directory has to be a separate project. If split too finely, the team may lose dependency context and find it hard to aggregate product-level metrics. If grouped too broadly, results may be hard to assign to owners and analysis time increases. Choose boundaries that make sense for how the project is developed and managed.

### 2.3. Recognizing modules in a multi-component repository

Example of a monorepo-style repository:

```text
customer-platform/
├── services/
│   ├── customer-api/
│   │   ├── src/
│   │   └── tests/
│   └── billing-api/
│       ├── src/
│       └── tests/
├── web/
│   ├── customer-portal/
│   └── admin-portal/
├── libraries/
│   └── shared-contracts/
├── build-tools/
└── README.md
```

In this structure, the team can analyze the entire repository for a holistic view, or organize analysis projects by component such as `customer-api`, `billing-api`, `customer-portal`, and `admin-portal`. The decision depends on multi-language analysis capabilities, how the tool manages projects, the degree of library sharing, and reporting needs.

If analyzing each module separately, agree on how shared code is handled. A library may belong to its own project and be consumed by modules; or it may be counted within a larger project's scope. Avoid analyzing the same file as independently owned code across multiple projects if the tool or reporting process does not support that accounting, as it can skew aggregated metrics and complicate issue handling.

## 3. Identifying languages and appropriate analyzers

A project may contain multiple languages. For example, the backend uses Java, the frontend uses TypeScript, deployment scripts use Python, and infrastructure configuration uses YAML. The tool must recognize each file's language accurately to apply the corresponding parser, rules, and quality profile.

Do not determine languages solely from the project name or framework. Inventory the actual files in scope, identify primary languages, secondary languages, and configuration file types. Distinguish statically analyzable code from documentation, data, generated files, or packaged dependencies.

### 3.1. Mapping languages by directory

Example:

| Path | Content | Expected classification |
|---|---|---|
| `services/customer-api/src/main/java/` | Java backend code | Production source, Java profile |
| `services/customer-api/src/test/java/` | Java unit/integration tests | Test code |
| `web/customer-portal/src/` | TypeScript and CSS | Frontend code; use corresponding analyzers |
| `scripts/` | Python or shell scripts | Analyze if in scope and appropriate rules exist |
| `deploy/` | YAML, Dockerfile, deployment configuration | Classify according to tool support |
| `vendor/` | Third-party library code | Usually excluded from team-owned code scope |

This is an example classification, not a rigid rule for every repository. A `scripts/` directory might contain production scripts requiring inspection or temporary scripts used only during development. Review the contents and ownership before deciding.

### 3.2. Checking analyzer capabilities

For each language, verify:

1. Does the tool have a parser and rules suited to the language version in use?
2. Are a compiler, SDK, runtime, or build information needed for accurate analysis?
3. Does the tool support the project's frameworks, new syntax, or module structure?
4. Do source, test, binary, or external report paths need to be configured?
5. Which quality profile will be applied, and who manages that profile?

Some analyzers require compilation information or build configuration files to understand dependencies and data types. If you skip the build step or fail to provide the required information, analysis may run in a limited mode and miss certain classes of issues. Read the requirements of the analyzer in use and inspect the logs to verify whether it detected the language, version, and project structure properly.

### 3.3. Multi-language projects

In a multi-language project, ensure every file is recognized consistently. A file with an unusual extension or generated from a template may be misidentified or unrecognized. Configuration files may also have their own analyzers, though not every file type is source code that belongs in the same metrics.

Maintain a list of languages and corresponding owners. When adding a new language to the repository, update the analysis configuration, profiles, build/test steps, and related reports. If you only add code without updating the pipeline, the new code may go uninspected even though CI reports success.

## 4. Classifying production source, test code, and out-of-scope files

After identifying the project and languages, classify paths. This is one of the most important configuration steps because many tools apply different rules and metrics to production source, test code, and other file groups.

### 4.1. Production source and test code

Production source implements functionality that is released or deployed. Test source verifies the behavior of production code. For example, a Java project following Maven conventions may place production code in `src/main/java/` and tests in `src/test/java/`; another project may use its own layout.

Proper classification helps the tool:

- Apply appropriate rules to production code and test code.
- Calculate coverage on the exact set of code to be measured.
- Avoid counting test helpers as part of production code.
- Surface issues in a context the team can act on.

Do not assume every directory named `test` contains only tests or every `src` directory is production code. Verify the actual structure, build conventions, and test runner configuration.

### 4.2. Inclusions and exclusions

Inclusions specify files or paths brought into analysis. Exclusions specify files or paths omitted from part or all of the analysis. Property names and scope of effect depend on the tool; some tools have separate configurations for source code, tests, coverage, duplication, and security analysis.

Conceptual configuration example, not tied to any specific product syntax:

```yaml
analysis_scope:
  project_root: .
  production_sources:
    include:
      - services/customer-api/src/main/**
      - web/customer-portal/src/**
    exclude:
      - "**/generated/**"
      - "**/vendor/**"
  test_sources:
    include:
      - services/customer-api/src/test/**
      - web/customer-portal/tests/**
```

When translating this example to a real tool, use the exact property names, glob syntax, and include/exclude precedence rules defined by that tool. In particular, never assume an exclusion used for coverage automatically excludes files from issue or duplication analysis.

Prefer explicitly declaring paths to analyze. If using an overly broad pattern like `**/*`, check whether it pulls in generated files, dependencies, fixtures, documentation, or unrelated experimental code.

### 4.3. Generated code, vendor, and configuration files

File types that typically require separate consideration:

- **Generated code:** code generated by a compiler, schema generator, ORM, or other tool. If the team does not edit it directly, counting every issue in this code toward handwritten code quality can create noise. However, you still need to assess risks of generated code when it is part of the product and can affect security or operations.
- **Vendor/third-party code:** external library code stored inside the repository. Typically the team is not responsible for editing it directly, but must manage versions and dependency vulnerabilities through an appropriate process.
- **Build output and caches:** directories such as `build/`, `dist/`, `.gradle/`, `node_modules/`, or similar caches are generally not sources to be re-analyzed as team-written code.
- **Test fixtures and sample data:** may contain mock code or mock data. Decide which checks apply to them and avoid leaking real data.
- **Documentation and configuration:** may require checks by specialized tools, but should not by default be counted in the same metrics as application source code.

Do not exclude a directory simply because it has many warnings. Every exclusion should have a rationale, an owner, a specific path scope, and a review schedule where appropriate. For generated code that affects the product, decide whether to inspect at code-generation time, check the source schema, or inspect the final artifact.

### 4.4. Avoiding overly broad exclusions

Patterns such as `src/**`, `**/service/**`, or `**/*.java` can accidentally remove most of the code needing evaluation. After changing configuration, check the analyzed file counts by language and inspect several representative paths.

If an analysis run suddenly shows zero files, missing coverage, or a sharp drop in lines of code, check inclusions/exclusions before concluding that quality changed. Comparing logs and configuration with the most recent successful run helps pinpoint the cause.

## 5. Selecting branches, commits, and revisions to analyze

Scope is not only a set of directories; it also includes the source code version being checked. A correct path configuration running on the wrong branch still produces results that do not represent the change under review.

### 5.1. Main branch and development branches

The main branch usually represents the stable integration state of the project. Feature branches contain changes under development. Depending on the goal, the team may analyze:

- The main branch to monitor overall quality and serve as a baseline for new code.
- A feature branch or PR to evaluate changes before merging.
- Maintenance or release branches to verify versions being maintained.
- A specific commit to investigate or reproduce an analysis result.

Branch names can vary between repositories, such as `main`, `master`, `develop`, or release branches. Do not hard-code a name if the actual repository uses another. Configure the main branch accurately in the analysis system and ensure CI sends the right branch/ref.

### 5.2. PR analysis

PR analysis focuses on proposed changes and links results to the corresponding PR. Depending on the platform, CI may check out the source branch's head commit or a temporary merge revision. Analysis configuration must send the correct repository, source branch, target branch, and PR identifier required by the tool.

When reading results, check whether the analyzed commit SHA matches the latest revision of the PR. If the PR has new commits while the report is still attached to an older commit, the check status may not reflect current changes.

### 5.3. Baseline branch and new code definition

New code is typically defined in one of several ways: comparing against a baseline branch, comparing against a previous version, or using a configured time period/start point. The definition method depends on the tool and team policy.

The baseline branch must be the branch into which changes will be integrated or a reference point agreed upon by the team. Selecting the wrong branch can cause the tool to under- or over-evaluate new code. For repositories with multiple long-lived branches, clearly define the corresponding baseline for each release or maintenance branch type.

Git-based analysis also needs sufficient history. A shallow clone may omit parent commits or blame data. If the tool requires full history, CI must fetch enough commits and the baseline branch. Follow the specific requirements of the tool rather than assuming either a shallow checkout or a full checkout always works.

### 5.4. Not confusing branch with revision

A branch is a named reference that can move as new commits arrive; a revision/commit is a specific state in history. A pipeline needs to record the analyzed commit SHA for traceability and reproducibility. Recording only the branch name is insufficient when the branch changes continuously.

For example, two runs on the same `feature/validate-input` branch may analyze two different commits. When comparing results, cross-check the commit SHA, run timestamp, baseline branch, and analysis configuration version.

## 6. Organizing scope in monorepos and multi-repos

Two common repository layouts present different scoping challenges.

### 6.1. Monorepo

A monorepo stores multiple components or services in one repository. Benefits include easy library sharing, synchronized changes, and unified version management. Challenges are that the scope can be very large and a PR often touches only a small part.

Common organizational approaches:

1. **One analysis project for the entire repository:** fits when the tool supports multiple languages and the team needs a unified report. Requires clear management of modules, owners, and paths.
2. **Multiple analysis projects per component:** fits when services have separate lifecycles, owning teams, or quality gates. Requires avoiding double-counting shared code and ensuring PRs trigger the affected projects.
3. **Portfolio/aggregate project and subprojects:** can work when the tool supports project hierarchies or report aggregation. Define how metrics are aggregated to avoid misinterpretation.

If running analysis only for changed directories, the pipeline must account for inter-module dependencies. A change in `shared-library` may affect multiple services even if service directories did not change. Rules for detecting affected components must rely on actual dependencies, not just the list of changed files.

### 6.2. Multi-repo

In a multi-repo model, each service or library has its own repository. Scope is usually easy to bound per repository, but cross-repository dependencies can require a change to coordinate multiple pipelines. The team must agree on:

- Which analysis project corresponds to which repository?
- Which version of internal libraries is used during build?
- Are quality results tracked per repository or aggregated at the product level?
- When shared API contracts or schemas change, which repositories need to be re-checked?

Do not merge repositories into a virtual scope if the tool cannot accurately trace revisions, blame, and ownership. When product-level reporting is needed, project results can be aggregated by explicit identifiers and revisions.

## 7. Example of defining scope for a project

Suppose a team develops an order system in a repository containing a Java API, a TypeScript frontend, and a shared library:

```text
order-system/
├── api/
│   ├── src/main/java/
│   └── src/test/java/
├── storefront/
│   ├── src/
│   └── tests/
├── shared/
│   └── contracts/
├── generated/
├── vendor/
├── build/
└── .git/
```

Before configuring the tool, the team can build a decision table:

| Component | Language/type | Include in scope? | Rationale and handling |
|---|---|---|---|
| `api/src/main/java/` | Java, production code | Yes | Backend code owned by the team |
| `api/src/test/java/` | Java, test code | Yes, classified as test | Used to evaluate tests and receive coverage reports |
| `storefront/src/` | TypeScript, production code | Yes | Frontend code owned by the team |
| `storefront/tests/` | TypeScript, test code | Yes, classified as test | Run tests and link corresponding reports |
| `shared/contracts/` | Schema/contract definitions | Depends on analyzer | Identify schema checker or appropriate analyzer |
| `generated/` | Generated code | Review separately | Identify generation source and appropriate inspection point |
| `vendor/` | Third-party code | Usually not counted as team-written code | Track dependencies and vulnerabilities with appropriate process |
| `build/` | Build artifacts | No | Temporary outputs, not input source |

Next, the team specifies the revision: analyze the main branch to establish a baseline, then analyze PRs for `feature/discount-rule` against the target branch the PR will merge into. CI must check out the exact PR commit, run build/test, export reports, and send branch/PR metadata according to the tool's configuration.

When a warning appears in `api/src/main/java/`, the backend team owns resolving it. When a warning lies in `storefront/src/`, the frontend team is responsible. If a warning relates to `shared/contracts/`, identify the team managing the contract and the affected consumers. Ownership assignment should be agreed upon beforehand so issues are not dropped between teams.

## 8. Documenting and managing scope configuration

Analysis scope is part of a project's technical configuration. Manage configuration alongside the repository or in a version-controlled configuration system so changes can be reviewed, traced, and reproduced.

A scope record should capture at least:

| Item | Question to answer |
|---|---|
| Repository/project key | Which repository and project do the results belong to? |
| Project base directory | What root directory is used to resolve paths? |
| Production source | Which paths are production source code? |
| Test source | Which paths are test code? |
| Language | Which languages are detected and which analyzers handle them? |
| Exclusions | Which files are excluded, from which steps, and why? |
| Main branch | Which main branch serves as the tracking baseline? |
| PR/branch mapping | How does CI pass branch, PR, and commit metadata? |
| New code baseline | Against what baseline is new code determined? |
| Ownership | Which team is responsible for each project/module? |

When directory structures change, modules are added, languages change, repositories move, or the main branch changes, review the scope. A configuration that was once accurate can become outdated after the project evolves.

## 9. Common scope errors and how to spot them

| Symptom | Possible cause | How to check |
|---|---|---|
| Analyzed code count is 0 or drops sharply | Wrong project base directory, overly broad include/exclude, or incomplete source checkout | Inspect root path, file discovery logs, and per-language statistics |
| Warnings appear in dependency directories | Vendor or package install directory not properly excluded | Check actual paths and exclusion rules |
| Tests counted as production code | Test source configuration is incorrect | Compare test structure against build and analyzer configuration |
| Coverage has no data | Tests did not run, report not generated/read, or source mapping failed | Check test logs, report files, and configured paths |
| PR results attached to an old commit | CI sent wrong revision or check status not updated | Compare SHA in CI with latest SHA of the PR |
| New code calculated incorrectly | Wrong baseline branch or insufficient Git history | Check target branch, fetch depth, and baseline |
| One issue appears across multiple projects | Shared files included in multiple scopes | Review project ownership and module partitioning |
| New language has no issues | Analyzer unsupported or files unrecognized | Check language detection logs and analyzer configuration |

When investigating, change one configuration group at a time and compare before/after results. Changing base directory, exclusions, baseline branch, and profile simultaneously makes it hard to determine which factor altered the metrics.

## 10. Practical workflow for defining scope

You can use the following sequence before enabling a quality gate for a repository:

1. **Verify the repository.** Check root path, remote, branch, and commit that CI will check out.
2. **Map the project structure.** List projects, modules, inter-module dependencies, and owning teams.
3. **Inventory languages.** Identify extensions, frameworks, versions, and corresponding analyzers.
4. **Classify paths.** Separate production code, tests, generated code, vendor, build outputs, documentation, and configuration.
5. **Set inclusions/exclusions.** Use specific paths, document the reason for each exclusion, and verify tool precedence rules.
6. **Choose branches and baseline.** Define the main branch, PR target branches, and how new code is defined.
7. **Configure CI.** Ensure exact revision checkout, sufficient history if needed, branch/PR metadata passing, and test/coverage report generation.
8. **Run a trial and reconcile.** Check file counts, languages, paths, test reports, coverage, and sample issues.
9. **Review scope with owners.** Confirm the responsible team for each project/module and agree on exceptions.
10. **Store versioned configuration.** Put changes under review and periodically verify when repository structure changes.

## 11. Checklist before the first analysis

- [ ] Repository root and project base directory are correctly identified.
- [ ] Projects and modules within scope are identified.
- [ ] Languages are listed and analyzers verified to support the versions in use.
- [ ] Production source is separated from test source.
- [ ] Generated code, vendor, build outputs, caches, fixtures, and documentation have been reviewed.
- [ ] Inclusions/exclusions use clear paths and have documented reasons.
- [ ] No broad exclusion drops important source directories.
- [ ] Main branch, PR target branch, and revision to analyze are defined.
- [ ] New code baseline definition is agreed upon.
- [ ] CI checks out the exact commit and has sufficient Git history per tool requirements.
- [ ] Test/coverage reports are generated, transferred, and mapped to the right source.
- [ ] Shared code is not unexpectedly double-counted.
- [ ] Every project/module has an owning team or person to handle warnings.
- [ ] Scope configuration is stored, reviewed, and reproducible.

## 12. Key terms to remember

| Term | Meaning |
|---|---|
| Repository root | Root directory of the Git repository |
| Project base directory | Root directory used by the tool to resolve analysis paths |
| Project | Software unit managed and reported for quality |
| Module | Component within a project or repository |
| Monorepo | Single repository containing multiple projects or modules |
| Multi-repo | Separate repositories for components or services |
| Production source | Source code implementing product functionality |
| Test source | Test code verifying product behavior |
| Inclusion | Rule bringing files into scope |
| Exclusion | Rule removing files from part or all of analysis |
| Generated code | Code automatically generated from schemas, templates, or tools |
| Main branch | Primary branch used as the project tracking baseline |
| Revision | Specific code state, usually identified by commit SHA |
| New code baseline | Reference point used to determine new code |

Only when the repository, project, modules, languages, paths, and revisions are clearly defined do analysis results accurately reflect the code the team is responsible for. Accurate scope ensures rules and quality profiles are applied properly, makes coverage and duplication meaningful, and allows quality gates to evaluate new changes against a consistent baseline. Treat scope configuration as part of the development workflow: review it when structure changes, verify it using logs and statistics, and update it alongside the repository and pipeline.

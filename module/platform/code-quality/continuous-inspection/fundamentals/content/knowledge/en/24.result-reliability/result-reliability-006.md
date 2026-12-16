# Path Differences Across Runners, Containers, and Local Machines

## 1. Why Can Paths Skew Analysis Results?

In continuous inspection, pipelines typically build code, run tests, generate coverage reports, and then submit data to a scanner or analysis server. These steps may run in different environments: a developer's machine, a Windows or Linux CI runner, a build container, a scanner container, and an artifact storage server.

A single file can be referenced by many different paths depending on the environment:

| Environment | Example path |
|---|---|
| Developer Windows machine | `C:\Users\dev\work\shop\order\src\main\java\OrderService.java` |
| Windows CI runner | `D:\agent\_work\42\s\order\src\main\java\OrderService.java` |
| Linux container | `/workspace/shop/order/src/main/java/OrderService.java` |
| Developer Linux machine | `/home/dev/work/shop/order/src/main/java/OrderService.java` |

These paths can point to the exact same file in the same commit, yet the scanner cannot infer that solely from the filename. If a coverage report contains a path from a container while the scanner looks for sources on a Windows runner, mapping can fail. As a result, coverage goes missing, files go unrecognized, findings attach to wrong locations, or analysis fails with errors.

Therefore, paths must be managed as part of the data contract across build, test, report, and scanner. The goal is to ensure every report links to the exact source snapshot, even when steps execute across different filesystems.

## 2. Distinguishing Logical Paths from Physical Paths

A **physical path** is the location of a file in a specific environment's filesystem, such as `D:\agent\_work\42\s` or `/workspace/shop`.

A **logical path** is how the project identifies a file within the repository structure, such as `order/src/main/java/OrderService.java`.

Logical paths remain consistent when code runs across operating systems. Physical paths frequently change depending on the machine, runner, container mount, or workspace.

Prefer logical paths relative to the repository root as the exchange identifier when report formats and scanners support them. Physical paths are still needed to open files in the current environment, but should not be treated as global identifiers.

Example:

~~~text
Repository root:
  D:\agent\_work\42\s

Logical path:
  order/src/main/java/OrderService.java

Resolved path on Windows runner:
  D:\agent\_work\42\s\order\src\main\java\OrderService.java

Resolved path in Linux container:
  /workspace/shop/order/src/main/java/OrderService.java
~~~

When two environments check out the same commit, the logical path serves as the bridge mapping from the report-producing environment's root to the scanner environment's root.

## 3. Common Situations That Cause Path Mismatches

| Situation | What happens? | Common symptoms |
|---|---|---|
| Build on Windows, scan in Linux container | Drive letters do not exist inside the container | Scanner reports source not found |
| Test in container, scan on runner | Report records `/workspace/...`, runner has `D:\...` | Coverage XML fails to map |
| Build and scan in two different workspaces | Checkout roots differ | Source paths have mismatched prefixes |
| Report artifact downloaded to another directory | Report retains original path from the producer job | Scanner reads XML but cannot locate source files |
| Multi-module with separate base directories | Report is relative to module while scanner uses another root | Some modules lose coverage |
| Symlinks or junctions | Two distinct paths point to the same directory | Files recognized twice or outside scope |
| Case sensitivity differences | Windows is typically case-insensitive, Linux is case-sensitive | Files work locally but fail on CI |
| Paths with spaces or Unicode | Script string handling or quoting is improper | Build/scan commands misread paths |
| Cache contains stale reports | Report points to an old workspace or prior commit | Coverage mismatches current source |

When errors occur, do not fix them by arbitrarily replacing all slashes or stripping drive letters. First determine where the report was generated, where the scanner reads sources from, and what path rules the tool expects.

## 4. Establishing the Repository Root as the Common Anchor

Every build and analysis run must have a clearly defined root. The root is usually the directory containing the repository or the Maven/Gradle aggregator project.

Record:

- Repository root in the report-producing job.
- Repository root in the scanner job.
- Module base directory if it is a multi-module project.
- Working directory of each command.
- Commit SHA of the source snapshot.
- Report path and report format.
- Runner/container operating system and filesystem.

Do not assume the current working directory is always the repository root. A command run from a submodule directory can produce reports with module-relative paths. A script run from the root might read the same file via a different path.

Example structure:

~~~text
shop/
  pom.xml
  common/
  order/
  payment/
~~~

If Maven module `order` creates a report relative to `shop/order` while the scanner uses base directory `shop`, configure the mapping explicitly. The path `src/main/java/OrderService.java` is meaningful only when you know which root serves as the anchor.

## 5. Understanding Path Formats

### 5.1. Absolute Paths

An absolute path specifies an exact location within an operating system's namespace:

- Windows: `D:\agent\_work\42\s\order\src\main\java\OrderService.java`
- Linux: `/workspace/shop/order/src/main/java/OrderService.java`

Absolute paths make opening files easy within the same environment, but are typically not portable across machines.

### 5.2. Relative Paths

A relative path resolves from a base directory:

- `order/src/main/java/OrderService.java`
- `src/main/java/OrderService.java` when the base directory is module `order`.

Relative paths are more portable, yet only meaningful when the base directory and resolution rules are known. Two reports with the same string `src/main/java/Foo.java` can refer to two different modules.

### 5.3. URIs and File URLs

Some reports or tools use URIs such as `file:///workspace/shop/...`. URIs have dedicated encoding rules; never handle them as plain filesystem strings. For instance, spaces may be encoded as `%20`, and Unicode characters may use UTF-8 percent-encoding.

Use the language's path/URI library or tool APIs instead of manually decoding or concatenating strings.

### 5.4. Symlinks, Junctions, and Mount Points

A path may traverse a symlink on Linux or a junction/reparse point on Windows. Two distinct path strings can point to the same physical file. Conversely, the same path string across two containers can point to two different volumes.

When the scanner compares source roots, verify whether the tool resolves symlinks and whether those rules stay consistent across steps.

## 6. Differences Between Windows and Linux

Windows and Linux paths differ in syntax and filesystem behavior.

| Property | Windows | Linux |
|---|---|---|
| Root | Drive letters such as `C:\` or UNC | `/` |
| Common separator | `\` | `/` |
| Case sensitivity | Typically case-insensitive on default NTFS | Typically case-sensitive |
| Network share | `\\server\share\...` | Usually via mount points |
| Path separator in lists | Usually `;` | Usually `:` |
| Access permissions | ACLs and Windows permissions | Unix permissions, owner/group, ACLs |
| Special characters | Set of forbidden filename characters | Different rules, though `/` and NUL are forbidden |

Do not simply replace `\` with `/` and assume conversion is complete. Drive letters, UNC paths, case sensitivity, URI encoding, and base directories still need to be handled.

### 6.1. Case Sensitivity

On Windows, `OrderService.java` and `orderservice.java` are generally treated as the same filename on default filesystems. On Linux, they can be two distinct filenames.

A bug may not surface on a Windows developer machine yet occur in a Linux container if Java imports or build configurations have mismatched casing. Keep filenames and packages consistent with source control, and run checks in a Linux environment if pipelines run on Linux.

### 6.2. Drive Letters and UNC Paths

The path `D:\agent\_work\42\s` has no meaning inside a Linux container unless that directory is mounted and mapped. Similarly, `/workspace/shop` is not a native path on a Windows host.

For UNC paths like `\\buildshare\repo`, verify the runner identity has share access permissions and the container runtime supports mounting that source. Do not rely on a mapped network drive from a user login session if the service runner cannot see that drive mapping.

## 7. CI Runner Workspaces Can Change Between Runs

CI runners typically create dedicated workspaces per job, agent, or pipeline run. For example:

~~~text
D:\agent\_work\41\s
D:\agent\_work\42\s
D:\agent\_work\43\s
~~~

It is the same repository, yet the root changes across runs. If a report stores an absolute path from a previous run and is reused via cache, the new run's scanner may fail to find sources.

Proper organization:

- Each job determines its root via CI provider environment variables or APIs.
- Generate reports within the current workspace.
- Tag reports with run ID and commit SHA.
- Do not reuse reports containing absolute paths from old workspaces without remapping and verification.
- Pass explicit source roots to the scanner.
- Store artifacts per run rather than overwriting a shared path.

Do not hardcode paths like `D:\agent\_work\1\s` in scripts. Use CI provider workspace variables or derive the root from the checked-out repository location.

## 8. Paths Inside a Container Are a Separate Namespace

Containers have an isolated filesystem namespace. Host paths appear inside a container only when bind-mounted or attached as volumes.

For example, the host checks out at:

~~~text
D:\agent\_work\42\s
~~~

The container launches with mount:

~~~text
D:\agent\_work\42\s  ->  /workspace/shop
~~~

Inside the container, the build tool sees `/workspace/shop`, not `D:\agent\_work\42\s`.

If the scanner runs in a different container, it must mount the exact same source snapshot at a readable path. Two containers sharing the string `/workspace/shop` does not automatically prove they see the same data; inspect mount sources and commits.

### 8.1. Keep Mount Paths Consistent When Possible

An easy-to-operate option is mounting the repository at the same container path for both build and scanner:

~~~text
Host checkout
  D:\agent\_work\42\s
       |
       +---- build container: /workspace/shop
       |
       +---- scanner container: /workspace/shop
~~~

This allows reports containing `/workspace/shop/...` to be recognized by the scanner if it reads the same mount and the report format uses that path.

If build and scanner must run in separate containers, verify both source mounts and report mounts. Do not mount only the report XML; the scanner also needs to read source files and sometimes bytecode/class files.

### 8.2. Container Images Do Not Automatically Carry Host Source

An image having a `/workspace/shop` directory does not mean source already exists there. You must COPY source into the image or bind-mount the workspace. In CI, bind-mounting is usually appropriate so the scanner reads the exact current checkout; COPY into an image suits standalone build images, provided you ensure the scanner receives the exact built image/artifacts.

## 9. When Build, Test, and Scan Run in Different Containers

A pipeline may split into:

1. Build container compiles Java and runs tests.
2. Test container generates JUnit XML and coverage reports.
3. Scanner container reads sources, bytecode, and reports.
4. Analysis server processes results.

Containers may have different working directories. Agree on one of two strategies:

### Strategy A: Identical Mount Paths

Mount the same source snapshot at the exact same absolute path across relevant containers. Reports are generated from `/workspace/shop`, and the scanner reads sources at `/workspace/shop`.

Advantage: minimal path remapping needed. Disadvantage: requires coordinating volumes and appropriate access permissions.

### Strategy B: Mapping from Report-Producing Root to Scanner Root

If two environments use different paths, define an explicit mapping:

~~~text
Build source root:
  /workspace/shop

Scanner source root:
  /scan/src

Logical file:
  order/src/main/java/OrderService.java

Mapped scanner path:
  /scan/src/order/src/main/java/OrderService.java
~~~

Remap only fields actually holding filesystem paths according to the report schema. Do not replace every matching substring in XML/JSON, as a string might be a package name, class name, URI, or non-path metadata.

### 9.1. Do Not Detach Reports from Source Snapshots

Even after path remapping, the scanner must read the exact source content that tests ran against. Verify the commit SHA or artifact digest at both build and scan steps. Path mapping resolves file locations, not file content differences.

## 10. Paths in Coverage Reports

Coverage reports represent sources differently depending on tools and formats.

For example, one format might store relative filenames:

~~~xml
<coverage>
  <sources>
    <source>/workspace/shop</source>
  </sources>
  <packages>
    <package name="com/example/order">
      <classes>
        <class filename="order/src/main/java/com/example/order/OrderService.java">
          <!-- line coverage data -->
        </class>
      </classes>
    </package>
  </packages>
</coverage>
~~~

Another format might store packages and source files separately, or store only filenames relative to source roots. JaCoCo XML typically models package/class/sourcefile per the report structure; how the scanner maps them back to source depends on the integration and configured base directory.

Therefore, inspect the actual report schema and scanner documentation. Do not assume every coverage XML has a `filename` or `source` field.

### 10.1. Checking Sources and File Paths in Reports

Before uploading, check:

- Which commit generated the report.
- Which source root is recorded in the report.
- Whether referenced files exist in the scanner workspace.
- Whether any modules/packages are missing.
- Whether the report contains absolute paths from an old runner/container.
- Whether XML parses cleanly and matches a format supported by the scanner.

If a report has no absolute paths, the scanner may still need source roots or module base directories to resolve package/sourcefile names.

### 10.2. Do Not Confuse Report Paths with Source Paths

There are two independent path types:

- Path to the report itself, e.g., `build/reports/jacoco/test/jacocoTestReport.xml`.
- Paths to sources described inside the report, e.g., `order/src/main/java/.../OrderService.java`.

The scanner may locate the report file yet fail to map the sources inside it. Thus, a "coverage report found" message does not prove coverage was imported properly.

## 11. Maven and Gradle: Keeping Base Directories Consistent

Maven and Gradle manage module base directories and output directories independently.

### 11.1. Maven

Maven modules have `project.basedir` and outputs in `target`. When the scanner runs at the root or in a submodule, determine which project the report paths are relative to.

Example structure:

~~~text
repo/
  pom.xml
  order/
    pom.xml
    src/main/java/
    target/
      classes/
      site/jacoco/jacoco.xml
  payment/
    pom.xml
    src/main/java/
    target/
      classes/
      site/jacoco/jacoco.xml
~~~

If the scanner runs at the root, configuration must specify each module's reports or an aggregate report per tool capabilities. If the scanner runs inside module `order`, the path `target/site/jacoco/jacoco.xml` is relative to that module.

Do not copy reports to the root while stripping module metadata if doing so breaks source mapping.

### 11.2. Gradle

Gradle projects/subprojects have separate project directories and build directories. A subproject may generate reports in `module/build/reports/...`; a root aggregate task may generate a report in root `build/reports/...`.

When the scanner runs in another container or workspace, pass exact report locations and source roots. Confirm the report task ran in the same build and does not use outputs from an old subproject or build run.

### 11.3. Running the Scanner Outside the Build Tool

Some integrations invoke the scanner inside the Maven/Gradle lifecycle to inherit module metadata and classpath. If splitting the scanner into a standalone job, pass all metadata the plugin previously collected automatically—such as module directories, bytecode locations, test scope, and coverage report paths.

Simply copying the source folder to the scanner job may be insufficient to analyze Java accurately if the scanner needs bytecode or build metadata.

## 12. Example Source Root Configuration for Scanners

Property names depend on the scanner. For tools configuring project base directory, source roots, binary directories, and coverage report paths, set values according to the actual workspace of the running job.

Illustrative example for a scanner with similar properties:

~~~properties
projectBaseDir=/workspace/shop
sources=common/src/main/java,order/src/main/java,payment/src/main/java
tests=common/src/test/java,order/src/test/java,payment/src/test/java
javaBinaries=common/target/classes,order/target/classes,payment/target/classes
coverageReportPaths=order/target/site/jacoco/jacoco.xml,payment/target/site/jacoco/jacoco.xml
~~~

This is a conceptual example, not universal property names across all scanners. If using SonarScanner, check the exact property names and scanner/plugin version in use, such as project base directory, source/test scope, Java binaries, and JaCoCo XML report paths.

Never copy local machine paths verbatim into pipelines. Use relative paths under the base directory or runner environment variables to construct configuration for the current workspace.

## 13. Normalizing Paths Safely

Path normalization converts paths into a consistent representation following the target environment's rules. Perform this using filesystem libraries rather than naive string replacements.

A conceptual process:

1. Identify path fields per the report schema.
2. Identify the source root of the report-producing environment.
3. Resolve relative paths against the exact base directory.
4. Normalize separators and `.`/`..` segments using filesystem rules.
5. Confirm the file stays within the permitted repository root.
6. Compute the relative path from the build root.
7. Resolve the relative path under the scanner root.
8. Confirm the target file exists and belongs to the right commit.
9. Record the mapping or error if unresolvable.

Pseudo-code:

~~~text
build_file = resolve(build_root, report_source_path)
assert is_within(build_file, build_root)

logical_path = relative_to(build_file, build_root)
scanner_file = resolve(scanner_root, logical_path)

assert is_within(scanner_file, scanner_root)
assert exists(scanner_file)
~~~

Function names are illustrative. Use standard path APIs of your implementation language.

### 13.1. Verify Paths Do Not Escape the Root

An untrusted report may contain `../../outside/file`. Never resolve a path and read arbitrary files outside the workspace. After normalizing, verify the path remains inside the permitted root.

Handle symlinks too: a path appearing inside the root may point outside via a symlink. For data coming from untrusted PRs, never use report paths to read arbitrary files on the runner.

### 13.2. Do Not Blindly Alter Casing

Never lowercase all paths to "normalize" them. On Linux, casing can be part of the real filename. Apply case-insensitive rules only when the target filesystem and tool genuinely operate that way.

### 13.3. Do Not Replace Every Separator in Every String

In XML/JSON, `/` or `\` characters can appear in regexes, packages, URLs, or normal strings. Modify only fields defined as paths, and use proper parsers.

## 14. Handling Symlinks, Junctions, and Workspace Mappings

Symlinks can create short paths, share sources, or mount dependencies. However, scanners and build tools may handle symlinks differently.

Verify:

- Does the scanner follow symlinks when scanning sources?
- Are symlinks resolved to real paths or kept as logical paths?
- Does the same source appear twice under two paths?
- Do container mounts preserve valid symlink targets?
- Do symlinks point outside the repository?
- Are Windows junctions mapped by the container runtime as expected?

If the same file appears via multiple paths, it can cause duplicate analysis or unstable finding mappings. Pick one source root convention and avoid putting both symlinked and real paths in scope if the tool lacks deduplication.

## 15. Paths in Multi-Module Projects

With Maven reactors or Gradle multi-projects, each module can have its own base directory. An aggregate report can contain files from multiple modules.

Example:

~~~text
repo/
  common/src/main/java/...
  order/src/main/java/...
  payment/src/main/java/...
~~~

If the scanner uses `repo` as root, logical paths should preserve module prefixes:

- `common/src/main/java/...`
- `order/src/main/java/...`
- `payment/src/main/java/...`

If each module is analyzed as a separate project, the base directory can be the module directory and relative paths start from `src/main/java/...`.

Do not mix the two models. A report created with a module root but resolved by the scanner against a repository root leads to wrong paths or missing sources.

### 15.1. Module Reports vs. Aggregate Reports

For aggregate coverage, check which root the report uses. If each module has its own report, scanner configuration must map each report to the right module base directory. If an aggregate report exists, confirm it contains source references compatible with the scanner's project base directory.

Do not infer that an aggregate report automatically knows the scanner's workspace. Inspect XML contents and import outcomes.

## 16. Preserving Structure When Transferring Artifacts Between Jobs

When build/test and scan run in separate jobs, reports are typically uploaded and downloaded via an artifact store. Preserve meaningful directory structures.

Example artifact:

~~~text
analysis-input/
  manifest.yml
  reports/
    order/jacoco.xml
    payment/jacoco.xml
    tests/order-junit.xml
  classes/
    order/...
    payment/...
~~~

The manifest can record:

~~~yaml
source:
  commit: 8f2c123...
  logical_root: .
build:
  os: linux
  source_root: /workspace/shop
  toolchain: jdk-21
scanner:
  expected_source_root: /scan/src
reports:
  coverage:
    - reports/order/jacoco.xml
    - reports/payment/jacoco.xml
~~~

This is a reference structure. Artifacts must contain the exact reports, bytecode, or metadata the scanner requires. Uploading full sources is unnecessary if the scanner job checks out the exact commit; however, ensure source checkout and reports share the same commit.

### 16.1. Do Not Use Temporary Paths as Artifact Contracts

Do not rely on `C:\Users\runner\AppData\Local\Temp\...` or `/tmp/job-123/...` after a job ends. Use artifact-relative paths or metadata resolvable in the consuming job.

When downloading artifacts, confirm files actually exist and have reasonable sizes before running the scanner. A properly configured report path still fails if the artifact was never downloaded.

## 17. Supporting Both Local and CI Runs with One Logical Configuration

Developers need to run checks locally to debug issues. However, local paths differing from runner paths is normal.

Structure scripts to accept roots via parameters or environment variables instead of hardcoding:

~~~text
REPOSITORY_ROOT=<determined at runtime>
REPORT_DIR=<report path under workspace>
SCANNER_SOURCE_ROOT=<source root seen by scanner>
~~~

Scripts can detect the repository root from build file locations or build tool APIs, then resolve report paths relatively. Local and CI use the same logic while supplying different roots.

Example:

~~~text
Local:
  REPOSITORY_ROOT = C:\Users\dev\work\shop

CI:
  REPOSITORY_ROOT = D:\agent\_work\42\s

Container:
  REPOSITORY_ROOT = /workspace/shop
~~~

Do not require developers to mirror CI's exact directory paths on their personal machines. What must match is the logical repository structure, commit, and analysis configuration.

## 18. Diagnosing Path Mapping Errors

When the scanner cannot find sources or fails to import coverage, check in order:

1. **Confirm report:** does the report exist, parse cleanly, and match the expected format?
2. **Confirm source snapshot:** do the report and scanner share the same commit SHA?
3. **Confirm source roots:** which roots were used when generating the report and when scanning?
4. **Confirm path semantics:** are paths absolute, relative, or URIs?
5. **Resolve paths:** after applying base directories, does the target file exist?
6. **Check casing and separators:** do filenames match exact uppercase/lowercase?
7. **Check container mounts:** does the scanner see the same source volume?
8. **Check module roots:** does the report belong to another module?
9. **Check symlinks/permissions:** does the file lie outside root or lack read permissions?
10. **Check caches/artifacts:** did the report originate from an old run?

Log resolved roots and relative paths, while avoiding logging sensitive personal machine details if logs are widely shared. For public logs, use logical paths rather than full usernames or home directories.

## 19. Symptoms and Resolution Table

| Symptom | Common cause | Resolution |
|---|---|---|
| Scanner reports file does not exist | Absolute path from another environment | Remap from build root to scanner root |
| Coverage report found, yet coverage is 0 or missing | Source paths inside report fail to map | Inspect XML source references and base directories |
| Only some modules have coverage | Wrong module base directory or report path | Check each module and aggregate inputs |
| Works locally, fails on Linux CI | Case sensitivity or separators | Check filenames/imports and paths |
| Container scan does not see sources | Source not mounted into container | Bind-mount the right workspace/commit |
| Report points to deleted `/tmp` | Report generated in temporary workspace | Save artifacts and pass report-relative paths |
| Paths with spaces split into multiple arguments | Missing quotes in scripts | Use argument arrays or shell-proper quoting |
| Unicode paths break | Encoding or URI escaping mismatch | Use UTF-8 and URI/path libraries |
| Files appear twice | Symlink and real path both in scope | Normalize roots and deduplicate per configuration |
| Old report maps, yet current code differs | Cache or artifact from wrong commit | Tag run ID/SHA and generate fresh reports |
| Scanner reads report but not bytecode | Only XML transferred, missing class outputs | Transfer proper binaries/classes or build metadata |
| Windows runner cannot access UNC | Service identity lacks share permissions | Check identity and filesystem permissions |

## 20. Security When Processing Paths from Reports

Paths in reports may originate from contributor-controlled code or tools running on untrusted data. Never treat every path as safe.

Principles:

- Read files only inside allowed source roots or artifact directories.
- After normalizing, verify paths do not escape the root.
- Handle symlinks to prevent access outside the workspace.
- Never use report paths to delete or write arbitrary files.
- Never execute shell commands by concatenating unvalidated paths.
- Quote/escape paths per shell rules or pass argument arrays via APIs.
- Minimize logging full absolute paths containing usernames or hostnames.
- Verify artifacts come from trusted pipeline runs.

If reports contain internal build machine absolute paths, they can leak usernames, hostnames, project directories, or infrastructure layout. Store logical paths in shared reports when full paths are unnecessary, and keep full paths in appropriately restricted logs.

## 21. Complete Example: Building on Windows, Scanning in a Linux Container

Suppose CI checks out the repository at:

~~~text
D:\agent\_work\42\s
~~~

Build/test runs on Windows and produces reports. The scanner runs in a Linux container with sources mounted at:

~~~text
/scan/src
~~~

A safe workflow:

1. Build job confirms commit SHA is `8f2c123...`.
2. Tests generate coverage reports and save artifacts with commit SHA.
3. Report source paths are identified per schema—e.g., absolute paths under `D:\agent\_work\42\s` or relative paths under repository root.
4. Artifact job saves reports and manifest, not standalone XML files alone.
5. Scanner job checks out exact SHA `8f2c123...` into `/scan/src`.
6. Scanner job downloads reports and resolves paths per configured mapping.
7. Each logical path is computed relative to the build root, e.g., `order/src/main/java/...`.
8. Paths are resolved under `/scan/src` and verified to exist.
9. Scanner ingests coverage and sources; logs confirm modules/files mapped.
10. Analysis result is bound to commit SHA and pipeline run.

Illustrative mapping:

~~~text
D:\agent\_work\42\s\order\src\main\java\...
                 |
                 | relative to build root
                 v
order/src/main/java/...
                 |
                 | resolve under scanner root
                 v
/scan/src/order/src/main/java/...
~~~

If the report format does not support direct remapping, use the scanner's source root/path mapping features or generate compliant reports per tool documentation. Do not edit XML via naive global string replacement without understanding schema and encoding.

## 22. Portable Path Design Checklist

### Source and Workspace

- [ ] Each job determines repository root at runtime.
- [ ] Reports and scanner use the same commit SHA.
- [ ] Module base directories are explicitly recorded.
- [ ] No hardcoded personal machine or runner workspace paths.
- [ ] Root-relative logical paths are preferred when supported by formats.

### Containers and Artifacts

- [ ] Sources are properly mounted/copied into the scanner container.
- [ ] Build and scanner share the exact same source snapshot.
- [ ] Both reports and sources are present in the consuming job.
- [ ] Artifacts preserve directory structures and required metadata.
- [ ] No reliance on temporary directories of finished jobs.

### Path Mapping

- [ ] Known whether reports use absolute paths, relative paths, or URIs.
- [ ] Mapping explicitly defines build root and scanner root.
- [ ] Only fields defined as filesystem paths are remapped.
- [ ] Normalized paths remain within permitted roots.
- [ ] Casing, symlinks, separators, spaces, and Unicode are tested.
- [ ] Reports are not taken from old commits or old workspaces.

### Scanner and Reporting

- [ ] Scanner receives accurate source roots and module roots.
- [ ] Java binaries/class files are supplied if needed.
- [ ] Coverage XML is well-formed and parsed cleanly.
- [ ] Drill-down from measures to source files works.
- [ ] Logs record logical paths and causes of mapping failures.
- [ ] Sensitive absolute paths are not needlessly exposed.

## 23. Long-Term Operational Principles

Physical paths vary by machine, runner, and container; the repository's logical structure is the stable anchor across environments. Define repository root, module base directories, and commit snapshots for every job. When reports are produced in a different environment than the scanner, establish explicit mappings or share common mount paths.

Use filesystem libraries to resolve and normalize, verify paths stay within allowed roots, preserve metadata across artifact transfers, and confirm the scanner actually reads sources. In multi-module projects, keep module prefixes or project boundaries consistent. When errors arise, compare report paths, source roots, scanner roots, commits, and mounts before altering configurations.

## 24. Conclusion

Path discrepancies across runners, containers, and local machines are fundamentally issues of namespaces and base directories. An absolute path only makes sense in the environment that created it; a relative path only makes sense when its resolution root is known. Coverage reports and scanners must agree on how sources, modules, and commits are identified so results are neither lost nor misattributed.

By anchoring on logical paths, defining clear source roots, keeping source snapshots consistent, managing container mounts and metadata-backed artifacts, and normalizing paths with safe APIs, continuous inspection runs reliably across heterogeneous environments while preserving exact per-file and per-commit traceability.

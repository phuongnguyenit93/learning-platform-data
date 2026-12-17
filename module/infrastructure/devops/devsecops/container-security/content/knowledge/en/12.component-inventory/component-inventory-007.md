# Limitations of SBOMs for Bundled or Dynamically Loaded Software

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Component Inventory  
> **Topic:** Limitations of SBOMs for Bundled or Dynamically Loaded Software  
>
> **Core Scenario:** A container image has a valid SBOM, and the scanner reports zero high-severity CVEs. At runtime, the application fetches a plugin from object storage and uses a library bundled inside an executable. Why does the image SBOM fail to reflect both components adequately? How can you prove **what the SBOM covers, what it misses, and where supplemental evidence belongs**?

## 1. Learning Objectives and Knowledge Boundaries

A **Software Bill of Materials (SBOM)** is an inventory of software components with identities, versions, and relationships depending on format, tooling, and generation method. SBOMs support dependency tracking, CVE lookup, license review, and supply-chain governance. However, a well-formatted document **does not guarantee complete visibility of every component executed at runtime**.

For containers, two scenarios are especially challenging:

1. **Bundled/packed software (bundled, shaded, embedded, statically linked, packed):** library code lives inside an executable, JAR, JavaScript bundle, Python executable, or archive; original package metadata may no longer exist.
2. **Dynamically loaded or acquired software:** the application invokes `dlopen`, `importlib`, `import()`, or fetches plugins, modules, or binaries over the network/volumes **after the image was built**; a pre-deploy image scan cannot see those future bytes.

After this lesson, learners can:

- Explain the **unit and time of observation** of an SBOM: source, build, analyzed image, deployed environment, and runtime.
- Distinguish *missing metadata*, *component absent from artifact*, *component unexecuted during an observation window*, and *non-existent component*.
- Describe SBOM limitations with JavaScript bundlers, Java shaded/uber JARs, Python wheels/PyInstaller, Go/Rust/C++ static linking, native plugins, and archives.
- Distinguish **load-time dynamic linking** from **post-startup remote code fetching**, and pick appropriate evidence for each.
- Build a scope matrix spanning source graphs, builders, final OCI images, volumes, runtime-loaded libraries, and external services.
- Run appropriate **read-only** commands to inspect archives, binary metadata, image indexes, and runtime maps in a lab environment.
- Use Syft and equivalent tools within their true scope, explaining when analyzers miss code and why source/image outputs diverge.
- Design pipelines combining **build SBOMs, artifact SBOMs, dependency evidence, deployment inventories, and runtime observations** without claiming omniscience for any single source.
- Bind SBOMs to image/child digests, signatures/provenance, plugin digests, observation windows, vulnerability analysis, and response plans.
- Define auditable policy states `PASS/FAIL/MISSING/UNKNOWN/MANUAL_REVIEW/ACCEPTED_EXCEPTION`.
- Execute labs safely without fetching untrusted code, executing suspect binaries, or altering production.

This connects directly to **DEVSECOPS_CONTAINER_SECURITY** topics covering image design, Dockerfiles, SBOMs/CVEs, registry security, Linux privileges, Pod/Kubernetes policies, egress restrictions, secrets, runtime monitoring, and incident response.

## 2. An SBOM Is Not a Complete Snapshot of Execution State

### 2.1. Two Questions That Must Be Asked Separately

- **Which components are inside the distributed image?** This asks about artifact bytes, metadata, and dependency relationships at a build/release point.
- **Which components has the running workload loaded or can it load?** This asks about deployment config, mounts, code loading, plugin lifecycles, network fetching, and observation windows.

An SBOM generated from the final image filesystem can answer much of the first question well. It **does not automatically observe** a Pod mounting a plugin from a volume or pulling a fresh library over HTTPS after boot.

### 2.2. Precision Language When Describing Results

| Statement | Valid When? | Must Not Infer |
|---|---|---|
| "Scanner detected 42 packages" | Scanner read defined sources and returned 42 matches | Only 42 components exist |
| "Package `foo` absent from image SBOM" | `foo` was not cataloged under this method/version/tool | `foo` is not bundled/statically linked |
| "`foo` absent from inventoried final rootfs" | Defined file/layer scope was inspected | Pod cannot receive `foo` from volumes/network |
| "`foo` not observed loading in this test" | Runtime telemetry over a defined window/test scope | `foo` is never invoked in rare branches |
| "Zero CVE findings" | DB/tool/filter matching yielded 0 findings | Zero vulnerabilities or malware |
| "Schema-valid SBOM" | Validated against exact SPDX/CycloneDX version | Component list is complete |
| "Signed artifact" | Signature and signer identity verified | SBOM is accurate, code is safe, or plugins cannot swap |

**Rule:** always state *subject, timestamp, tool, scope, confidence, and unmeasured gaps*.

### 2.3. "SBOM of What?" Matters More Than "Do We Have an SBOM?"

A service may involve multiple related SBOMs:

- Source dependency SBOM from manifests/lockfiles.
- Build SBOM for builders/toolchains and dependency resolution.
- Final-image SBOM from the OCI image rootfs.
- Platform-specific SBOM per child manifest.
- Deployment inventory adding init containers, sidecars, volumes, and host/runtime dependencies.
- Runtime-instrumented inventory of actually loaded/executed libraries/modules/processes.
- Plugin registry catalog or external-service dependency inventory.

These cannot be flattened into **one unlabeled list**, because their states, contexts, and evidence differ.

## 3. Terminology: Bundled, Packed, Static, Dynamic, and Remote Code

### 3.1. Technical Classification

| Concept | Meaning | Example | SBOM Challenge |
|---|---|---|---|
| **Bundled** | Code from multiple packages merged into output | Webpack/Vite production JS | Loses `node_modules` directory structure |
| **Minified/obfuscated** | Renames, compacts, or transforms code | Minified JS, obfuscated .NET | Hard to recover original names/versions |
| **Shaded/relocated** | Packages/classes copied and renamed into new namespaces | Java shaded JAR | Direct Maven coordinates vanish |
| **Fat/uber archive** | Bundles multiple archives/components together | Spring Boot executable JAR, WAR | Requires nested-archive inspection |
| **Static linking** | Library object code linked into executable | Go, Rust, C/C++ static binary | No separate `.so` files remain |
| **Dynamic linking** | Binary relies on libraries loaded by linker/loader | ELF `DT_NEEDED` | Actual loaded file can vary by runtime path |
| **Runtime plugin load** | Process loads modules conditionally after startup | `dlopen`, Python `importlib` | Chosen plugin unknown during image scan |
| **Runtime acquisition** | Fetches code/artifacts after container startup | HTTPS plugin download, auto-updater | Bytes are absent from prebuilt image |
| **External dependency** | Remote service/API called over network | SaaS, DB driver service, API | Never mislabel external services as files inside the image |

A component can span **multiple categories**: e.g., a dynamically downloaded JAR plugin containing shaded dependencies.

### 3.2. Packaging Differs from Executable Behavior

"Packaged" does not equal "executed." A bundle can include unreachable code under current configuration; a runtime-loaded component might serve only one rare endpoint. Vulnerability triage also requires reachability and exploit conditions.

Conversely, "unobserved execution" does not prove code will never run tomorrow when a feature flag toggles or a different input arrives. **Test coverage** is independent of SBOM coverage.

## 4. SBOM Types by Point in Time and Generation Method

### 4.1. Evidence Source Diagram

```mermaid
flowchart TD
    SRC["Source manifests / lockfiles"] --> BUILD["Resolve + compile + bundle / vendor"]
    BUILD --> IMG["Final OCI image filesystem"]
    IMG --> DEPLOY["Deployment: mounts + init/sidecars + config"]
    DEPLOY --> RUN["Runtime: dlopen / dynamic imports / download"]
    SRC -.-> S1["Source / build SBOM"]
    BUILD -.-> S2["Build evidence + builder SBOM"]
    IMG -.-> S3["Analyzed image SBOM"]
    DEPLOY -.-> S4["Deployed-environment inventory"]
    RUN -.-> S5["Runtime observations / runtime SBOM"]
    S1 --> CORR["Correlate subjects, scope, confidence"]
    S2 --> CORR
    S3 --> CORR
    S4 --> CORR
    S5 --> CORR
```

In SBOM practice, phases are categorized as design, source, build, analyzed, deployed, and runtime. Labels vary across specifications, so track **when and how data was collected**, not merely the label.

### 4.2. Strengths and Blind Spots Table

| Source | Sees Well | Easily Misses |
|---|---|---|
| Source manifests/lockfiles | Declared/resolved dependencies | OS packages, runtime-fetched code, generated binaries |
| Build-time graph/provenance | Toolchains, resolved graphs, compilation inputs | Deployment/volume-only files and post-build code |
| Artifact image scan | Installed OS/app packages, supported archives/files | Components hidden inside bundles, runtime downloads |
| Nested/archive/binary analysis | Some shaded JARs, wheels, Go build info, linked libs | Obfuscated/encrypted blobs, stripped exact versions |
| Deployed inventory | Image + init/sidecars/volumes/config | Conditional plugins fetched post-event |
| Runtime instrumentation | Components actually loaded/executed during window | Unactivated branches, rare events, short-lived processes |
| Provider plugin registry inventory | Approved plugin versions, provenance, hashes | Plugins fetched externally or swapped post-check |

### 4.3. Illustrative Example

Source `package-lock.json` lists `library-A@2.0`. The build emits `dist/main.js` without `library-A/package.json`. The image scanner detects Node runtime and a few OS packages without naming `library-A`. At runtime, the app fetches `plugin-B@1.4` from an internal server.

Three pieces of evidence are needed:

1. Source/build graph confirming `library-A` entered the bundle.
2. Final image file hash and provenance confirming `main.js` came from the approved build.
3. Plugin catalog and runtime fetch/load events confirming `plugin-B` version/hash in use.

**Never manually edit the image SBOM to pretend `plugin-B` lives inside the image rootfs.** Create linked BOMs/attestations for the plugin and link them to the release/runtime environment under a valid schema.

## 5. Why Does Bundling Erase Package Identity?

### 5.1. Catalogers Rely on Metadata

Package catalogers typically scan for:

- Distro package databases (dpkg/rpm/apk).
- `package.json`, `package-lock.json`, `*.dist-info`, `pom.properties`, `META-INF`.
- Filenames, manifest names, archive layouts, and package IDs.
- Go binary build info and select compiler metadata.
- File hashes, ELF headers, signatures, or binary heuristics.

When a bundler outputs one consolidated file, metadata may be stripped. Scanners see **one large file**, unable to tell which slices belong to which package without supplemental mapping/evidence.

### 5.2. Irreversible Transformations

Minification, dead-code elimination, relocation, link-time optimization, tree-shaking, and binary stripping alter bytes, paths, and symbol names. No universal algorithm can **uniquely and accurately reconstruct** every original package and version from an arbitrarily transformed binary.

Two package versions can emit identical slices of code, or a forked/backported package can keep the same version string with altered code. **Heuristic signature matching** helps, yet requires explicit uncertainty and false-positive handling.

### 5.3. Diagrammatic Illustration

```mermaid
flowchart LR
    P1["package-A@1.2"] --> TRANS["Bundler / compiler / optimizer"]
    P2["package-B@3.0"] --> TRANS
    P3["vendored fork C"] --> TRANS
    TRANS --> BIN["single app.bundle.js / server executable"]
    BIN --> SCAN["Artifact scanner"]
    SCAN --> KNOWN["Can detect runtime/file"]
    SCAN --> GAP["Missing per-component names/versions"]
    PROV["Build lockfile + provenance"] --> RECON["Correlate known build inputs to output"]
    BIN --> RECON
    KNOWN --> RECON
    GAP --> RECON
```

Without trustworthy input-to-output mapping in the build pipeline, you cannot assert "this bundle contains exact packages X/Y/Z" merely from a source SBOM on a same-named branch.

## 6. JavaScript/TypeScript: Bundling, Tree-Shaking, and Dynamic Imports

### 6.1. Bundles Can Hold Code Without Package Names

Tools like Webpack, Rollup, esbuild, or Vite merge npm dependencies, mangle variables, split chunks, and eliminate dead code. Inside the final container only these remain:

```text
/app/public/assets/index-abc123.js
/app/public/assets/vendor-def456.js
/app/public/index.html
```

`node_modules` and `package-lock.json` may have been omitted from the runtime image. Scanners relying solely on installed npm metadata have a blind spot for code bundled inside `*.js`.

### 6.2. Static vs. Dynamic Imports

```javascript
import { parseInvoice } from "./invoice.js";

async function loadFormatter(locale) {
  if (locale === "ja") {
    return import("./formatters/ja.js");
  }
  return import("./formatters/default.js");
}
```

Illustrative code only. **`import()` does not automatically mean downloading from the Internet.** Bundlers may emit chunks already sitting in the image/web assets, or browsers may fetch chunks over HTTP from a CDN. The inventory question is: **which chunks exist in build outputs, which chunks are served by which deployment, and which library versions live inside each chunk?**

### 6.3. Source Maps and Build Manifests

Source maps or bundler manifests can link output chunks back to source modules and package paths, yet:

- Source maps may be disabled or stripped in production.
- Source maps do not necessarily capture full dependency versions or suppliers.
- Publicly exposing source maps may leak source code or internal paths per threat model.
- `asset-manifest.json` maps chunks rather than forming a standard SBOM.
- CDNs may cache chunk versions differing from the current image.

Recommended path: generate **build-time dependency inventory** from resolved lockfiles/compilation graphs; retain manifests with chunk hashes; verify the final image contains exact chunks and record CDN release assets if applicable.

### 6.4. Tree-Shaking Causes Both False Positives and False Negatives

- Source SBOMs may list declared packages whose code was completely eliminated from production output; that does not prove vulnerable code is reachable.
- Image-only scanners may miss bundled packages and overlook CVEs.
- A multi-submodule package may bundle only one function while advisories target the whole package version; usage/reachability triage is needed.
- Patched/forked libraries stripped of metadata can cause mis-matching.

Never delete a package from an SBOM solely because tree-shaking *might* omit it; use build output/graph evidence and record **scope** clearly.

### 6.5. CDNs and Remote Imports Are a Separate Boundary

If browsers fetch JS from a CDN outside the container:

```text
Container image digest I → index.html
Browser → https://cdn.example.invalid/release/chunk.js
```

That chunk is a **deployment dependency**, not necessarily a file inside image `I`. Governance controls:

- Pin versions and content hashes/SRI where appropriate.
- Protect CDN publish permissions and cache invalidations.
- Inventory release assets from CDN/build outputs.
- Enforce allowed script origins via CSP and network policies.
- Never serve unverified `latest`/mutable URLs without integrity validation.

**SRI/CSP apply only in browser/web contexts; they cannot govern Java plugins or native `dlopen`.**

## 7. Java: Shaded JARs, Uber JARs, Spring Boot, and Class Loading

### 7.1. Packaging Formats

| Artifact Type | Structure | Inventory Consequence |
|---|---|---|
| Plain JAR | Classes, `META-INF/MANIFEST.MF` | Maven metadata may or may not be present |
| Spring Boot executable JAR | `BOOT-INF/classes` and nested `BOOT-INF/lib/*.jar` | Scanners must support nested JAR discovery |
| Shaded JAR | Merged classes with relocated packages | Original POM/library identity can be lost |
| WAR/EAR | Web libraries + app classes + server-provided components | App server/runtime also brings dependencies |
| GraalVM native image | Java AOT-compiled to native executable | JAR structure absent from final artifact |

Never confuse **nested JARs keeping filenames/versions** with **shaded bytecode** stripped of package boundaries.

### 7.2. Shaded/Relocated Classes Example

Suppose Maven Shade Plugin or Gradle Shadow rewrites:

```text
org.vendor.json.Parser
→ com.mycompany.shadow.json.Parser
```

The original bytecode moves namespaces and undergoes optimization. Scanners matching by package name may fail to link it back to Maven coordinates `org.vendor:json-lib:...`.

Supplemental sources:

- Maven/Gradle resolved dependency graph at that exact build.
- Build plugin relocation configurations.
- Signed provenance binding JAR digest and source commit.
- Build-stage SBOMs or project dependency SBOM plugins.
- Archive/class metadata and heuristic fingerprints when needed.

### 7.3. Class Loaders and Plugin Architectures

Java apps can use `ServiceLoader`, `URLClassLoader`, or extension directories. Loading JARs from a post-deploy mounted `/plugins` directory leaves them **invisible to the main image SBOM**.

For Spring Boot plugin architectures or OSGi:

- Inventory core artifacts and plugin artifacts separately.
- Record plugin versions, hashes, sources, and class loader scopes.
- Distinguish pre-bundled plugins from runtime mounted/downloaded ones.
- Enforce acceptance policies for plugin manifests, signatures, dependencies, and licenses.
- Collect runtime class-loading telemetry where useful; never assume default logs capture every loaded class.

### 7.4. Read-Only Archive Inspection Commands

In an **authorized lab workspace**:

```bash
jar tf app.jar
```

Or where `unzip` is available:

```bash
unzip -l app.jar
```

These list entries without executing application code, yet untrusted archives must still be inspected inside resource-limited sandboxes to defend against malformed ZIP edge cases. Never run `java -jar` on suspect artifacts just to "inspect packages."

### 7.5. Limits of Reading `pom.properties`

A JAR may hold `META-INF/maven/group/artifact/pom.properties` revealing Maven coordinates, yet shaded builds can strip, alter, or misrepresent it. **Self-asserted metadata** must be reconciled against build inputs and hashes when used as security evidence.

## 8. Python: Wheels, Zipapps, PyInstaller, Nuitka, and Dynamic Imports

### 8.1. Installed Packages vs. Frozen Executables

In standard Python, `site-packages/*.dist-info` exposes installed distribution names and versions. When packed into an executable or archive via PyInstaller, zipapp, Nuitka, or similar bundlers:

- `.dist-info` metadata may be altered, compressed, or omitted.
- Platform-specific `*.so`/`*.pyd` native extensions are embedded.
- Import hooks and runtime loaders may extract code to temp directories at startup.
- Scanners may recognize the output only as an opaque generic executable.
- Python interpreter and stdlib may be bundled or come from the base image.

Never assume every PyInstaller file opens via `unzip -l`; `onefile` executables are not necessarily plain ZIP files.

### 8.2. Dynamic Imports and Runtime Conditions

```python
from importlib import import_module

def load_approved_plugin(name: str):
    allowlist = {"csv": "app.plugins.csv", "json": "app.plugins.json"}
    if name not in allowlist:
        raise ValueError("unsupported plugin")
    return import_module(allowlist[name])
```

This example uses an allowlist to illustrate restricting plugin names without remote downloads. Static source scanners searching only for `import foo` can miss strings passed to `import_module`. Conversely, an analyzer inspecting `allowlist` might detect candidate dependencies even if `csv` never loaded during tests.

### 8.3. Native Wheels and Two Dependency Layers

A Python wheel can contain:

- Python modules and package metadata.
- Compiled `.so`/`.pyd` extensions.
- Vendored `libcrypto`, `libstdc++`, or codecs.
- Entry points for plugin registration.
- Dependencies conditional on Python version/OS/architecture.

Therefore, combine wheel metadata/`RECORD`, installed environment, native file analysis, and platform mappings. A source lockfile on AMD64 never proves identical binary bytes in the final ARM64 artifact.

### 8.4. Inventorying Runtime Extraction

With PyInstaller one-file or self-extracting apps:

- Image scanners may see only a **packed executable**.
- Running processes unpack modules to temporary paths.
- Runtime inventory sees unpacked files or loaded libraries.
- Temp paths/filenames do not confirm package origin/version without build provenance.
- Extraction layouts can vary by build/runtime version and permissions.

**Never build an "image SBOM" by blindly mixing extracted temp files**; record the runtime method, link to the executable digest, and prevent duplicate counting.

### 8.5. Security Note

Never execute an untrusted packed binary on a host just to unpack or read metadata. Prefer static tools in sandboxes and builder-provided inventories. If an artifact is encrypted or obfuscated, accept the status **unable to recover package identities from current evidence**.

## 9. Go, Rust, C/C++: Static Linking and Symbol Stripping

### 9.1. Why One Binary Can "Contain an Entire Dependency Tree"

A Go server built with CGO disabled embeds Go standard library code and numerous modules inside one executable. C/Rust static linking folds library object code directly into executables without separate `libfoo.so` files. Link-time optimization and stripping remove symbols and metadata.

A `scratch` image holding `/app/server` with zero dpkg/rpm/apk DBs can still carry **many embedded third-party components**.

### 9.2. Go Build Info

If analyzing an authorized Go binary on a **lab host** with the Go toolchain:

```bash
go version -m /path/to/server
```

This reveals the main module, dependency modules, and build settings when Go build info is preserved and recognized. However:

- It is not an OS base package list.
- Main module version may read `(devel)`.
- Metadata can be stripped, altered, or unparseable.
- Go build info shows dependency metadata, not proof of **reachability**.
- Only trustworthy provenance confirms the file was built from a reviewed source/commit.

### 9.3. C/C++/Rust Binary Analysis

```bash
file /path/to/server
readelf -h /path/to/server
readelf -d /path/to/server
```

With binutils and ELF binaries, `readelf -d` typically shows `DT_NEEDED` entries for **dynamically linked libraries**. Absence of a dynamic section **does not prove** absence of statically linked or third-party code.

`ldd` carries risks depending on loader/implementation for untrusted binaries; **never run `ldd` on untrusted artifacts** for inventory. Use static metadata analysis and sandboxed environments.

### 9.4. Build Graphs Are Key Compensating Evidence

Evidence to retain:

| Input | Why Needed? |
|---|---|
| `go.mod`/`go.sum`, `Cargo.lock`, Conan/vcpkg lock | Dependency resolution |
| Compiler, linker, build flags | Static/native target and output transformations |
| Source commit and build job | Maps inputs→binary bytes |
| Artifact digest/file hashes | Binds build evidence to exact files |
| Vendor archives and checksums | Libraries copied outside package managers |
| Native ABI/architecture | CVE matching and compatibility |
| Build-time SBOM | Captures component graph before metadata loss |
| Signed provenance/attestation | Establishes trusted origin; does not replace completeness review |

A source SBOM tied only to a commit without proving that exact **binary digest** came from that commit leaves an artifact correlation gap.

## 10. Compressed Archives, Encryption, Obfuscation, and Nested Packaging

### 10.1. Commonly Missed Forms

- Nested ZIP/TAR files, JAR-inside-JAR, or compressed resources.
- Proprietary installer archives / embedded resource sections.
- Compressed executable packers and encrypted payloads.
- Base64/hex-embedded scripts or self-extracting installers.
- Archives unpacked only when users trigger specific features.
- Multi-stage builds creating archives in builders and copying to final rootfs.
- Model/tool assets carrying plugin code or runtime shared libraries.

### 10.2. Limits of Archive Analyzers

A scanner might:

- Recognize `.zip`/`.jar` extensions yet fail to parse custom formats.
- Skip nested archives exceeding depth/size limits.
- Fail to inspect encrypted archives without keys.
- Read filenames while missing package versions/PURLs.
- Inspect only the merged filesystem, missing layer history or remote fetches.
- Match partial fingerprints and return **low-confidence guesses**.

**Never disable archive size/depth limits arbitrarily**, especially on untrusted artifacts; ZIP bombs, path/symlink traversals, and resource exhaustion require sandboxing and quotas.

### 10.3. Diagnose with Evidence Instead of Guessing

An inventory may need fields such as:

```yaml
unresolved_artifact:
  location: "/app/bin/opaque-plugin.pkg"
  sha256: "<ACTUAL_FILE_HASH>"
  observed_type: "vendor-packed-binary"
  parser: "unsupported"
  component_identity: "UNKNOWN"
  origin: "<APPROVED_VENDOR_OR_UNKNOWN>"
  scope: "final-image"
  disposition: "MANUAL_REVIEW"
```

This is an **illustrative internal schema**, not standard SPDX or CycloneDX. In production, store real values, owners, and triage dispositions; never guess package versions from filenames.

### 10.4. Packed Files Are Not Automatically Malware

A size-packed native executable can be completely legitimate, yet uninspectable contents lower **security assurance**. Evaluate via origin, signatures, compiler pipelines, sandbox analysis, and policy. Never label a file "malicious" solely because a scanner lacks format support; nor grant unconditional `PASS`.

## 11. Dynamic Linking Differs from Runtime Downloads

### 11.1. ELF Loader and `DT_NEEDED`

An ELF executable may declare:

```text
NEEDED: libssl.so.3
NEEDED: libc.so.6
```

These are **library names the dynamic loader searches for**, not full identities of runtime bytes. Loader search paths, `RPATH`/`RUNPATH`, `LD_LIBRARY_PATH`, symlinks, and volume mounts influence which file gets loaded.

| Check | Answers | Does Not Prove |
|---|---|---|
| `readelf -d` | Which libraries does the main binary declare? | All runtime plugins |
| Image filesystem scan | Which files sit in the final image? | Which files processes actually load |
| `/proc/<pid>/maps` or runtime audit | Which libraries did the process map during a window? | Unexecuted code paths never load that file |

### 11.2. `dlopen` Is a Separate Loading Path

C example **for review only** (no need to compile/run):

```c
#include <dlfcn.h>

void load_optional_codec(int enabled) {
    if (!enabled) return;
    void *h = dlopen("libcodec_optional.so", RTLD_NOW);
    if (h) {
        /* use a symbol under application policy */
        dlclose(h);
    }
}
```

`libcodec_optional.so` may not appear in the main executable's `DT_NEEDED` list. Still, if the file resides inside the image, an image scanner with appropriate analyzers **can still find it**. Only recognize that a single binary's `DT_NEEDED` does not enumerate every load path.

### 11.3. File Paths Do Not Confirm Package/Version

Two Pods may both use `/app/plugins/libcodec.so` backed by different bytes via volumes. Capture **file hash, supplier, builder metadata, platform, load time, and provenance**. A path is only an observation point, not a secure identity.

## 12. Post-Startup Code Fetching Creates a Temporal Gap for SBOMs

### 12.1. Hypothetical Startup Sequence

```text
1. Start app image digest I
2. Read approved plugin version from config
3. Fetch plugins/analytics-$VERSION.tar.gz from internal registry
4. Verify artifact digest + trusted publisher signature
5. Unpack into writable plugin volume
6. Load plugin and handle specialized requests
```

Image `I`'s pre-startup SBOM **cannot know future plugin bytes** if remote locations or versions change. This is a **scope/timing** boundary, not a flaw in SPDX or CycloneDX.

### 12.2. Distinct Component Sources

| Operation | Present in Final Image? | Supplemental Evidence Needed |
|---|---|---|
| `RUN curl` at Docker build, output copied | Yes if shipped | Image scan + build provenance |
| Builder downloads dependency, not copied to final | Not by default | Builder/source BOM |
| Entrypoint fetches JAR post-startup | Absent from prebuilt image | Plugin artifact and runtime acquisition logs |
| Init container writes plugin into `emptyDir` | In runtime volume | Init image + volume/file inventory |
| Sidecar writes to shared volume | Can change in real time | Sidecar SBOM + file monitoring |
| Browser loads chunk from CDN | Potentially outside server image | CDN release asset manifest |

### 12.3. Secure Plugin Distribution

When dynamic loading is mandatory:

- Approved registries, TLS identity, and allowlisted egress.
- Exact plugin version **and content digest**.
- Signature/publisher verification with explicit trust policies.
- Read-only credentials scoped to exact paths and short TTLs.
- SBOM/CVE/license assessment **of plugin artifacts**, not only the app image.
- Registry retention, rollback, and revocation.
- Runtime hashes/loads correlated to the plugin catalog.

Pinning image `I` **does not pin** plugin `P` if `P` is fetched externally. Pin, sign, scan, and audit **both**. Avoid `curl URL | sh` or auto-installing `latest` at startup.

## 13. Plugin Registries, Versioning, and Auto-Update

### 13.1. Lifecycle States to Separate

- **Available:** artifact exists in the registry.
- **Approved:** passes release policy.
- **Configured:** Pod/feature flags permit usage.
- **Downloaded:** bytes fetched.
- **Installed:** unpacked/copied as files.
- **Loaded:** process mapped/loaded the plugin.
- **Executed:** code ran during the observation window.
- **Removed:** file may vanish while process/cache retains state.

Never say "downloaded" merely because a plugin is available. Never say "non-existent" just because a test saw `NOT_OBSERVED` without triggering the plugin.

### 13.2. Illustrative Plugin Metadata

```yaml
plugin_record:
  plugin_id: codec-optional
  version: "<VERIFIED_VERSION>"
  artifact_uri: registry.example.invalid/plugins/codec
  sha256: "<ACTUAL_ARTIFACT_HASH>"
  publisher_identity: "<VERIFIED_IDENTITY>"
  workload_image_digest: "sha256:<APP_IMAGE_DIGEST>"
  platform: linux/amd64
  configured: true
  downloaded: UNKNOWN
  loaded: NOT_OBSERVED
  evidence_source: "<REGISTRY_AND_RUNTIME_REFERENCE>"
```

This is an **internal schema**, not CycloneDX BOM JSON. Without telemetry, record `UNKNOWN` rather than guessing booleans.

### 13.3. Loaders Vary Widely

- Java `ServiceLoader`, `URLClassLoader`, OSGi/JAR plugins.
- Python `importlib` and package entry points.
- Node.js `require()`, `import()`, and native `*.node`.
- C/C++ `dlopen` and codec/GPU device plugins.
- APM/profiling agent injection.
- CDN-delivered frontend scripts.
- Database extensions, ML model runners, and vendor modules.

Know the package source, loader API, filesystem/network privileges, and enforce signer/hash validation along the load path.

### 13.4. Self-Modifying Containers Break Immutable Release Assumptions

A Pod keeping `image@sha256:I` can run fresh plugin code after an auto-update. Consequences:

- Cannot reproduce from image digest alone.
- Old image SBOM no longer reflects loaded bytes.
- Rolling back the image does not roll back the plugin.
- Two replicas of the same image can run different plugin versions.
- Writable runtime paths give attackers a place to swap binaries.

Prefer immutable image rebuilds/rollouts. For independently updated plugins, govern them as **release artifacts with hashes, scans, signatures, approvals, retention, and monitoring**.

## 14. Kubernetes: Software Sources Outside the App Image

### 14.1. Deployed/Runtime Component Diagram

```mermaid
flowchart TD
    APP["App image digest A"] --> POD["Pod runtime"]
    INIT["Init image digest I"] --> VOL["emptyDir/PVC"]
    CSI["CSI/external volume"] --> VOL
    REG["Plugin registry"] --> VOL
    VOL --> POD
    SIDE["Sidecar image digest S"] --> POD
    HOST["Node kernel/drivers/runtime"] -.-> POD
    APP -.-> SA["App image SBOM"]
    INIT -.-> SI["Init image SBOM"]
    SIDE -.-> SS["Sidecar SBOM"]
    POD --> OBS["Effective deployed/runtime inventory"]
    SA --> C["Linked evidence"]
    SI --> C
    SS --> C
    OBS --> C
```

App image `A`'s SBOM does not automatically include packages from `I`, `S`, the node kernel, or volume bytes. That is a **valid scope boundary** when the tool was asked to scan `A`.

### 14.2. Init Container Populating `emptyDir` with Plugins

Example **for review only; do not deploy verbatim**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: plugin-demo
  namespace: lab
spec:
  initContainers:
    - name: prepare-plugins
      image: registry.example.invalid/demo/preparer@sha256:<INIT_DIGEST>
      command: ["/bin/preparer", "--output", "/plugins"]
      volumeMounts:
        - name: plugins
          mountPath: /plugins
  containers:
    - name: app
      image: registry.example.invalid/demo/app@sha256:<APP_DIGEST>
      volumeMounts:
        - name: plugins
          mountPath: /app/plugins
          readOnly: true
  volumes:
    - name: plugins
      emptyDir: {}
```

Init containers can write JARs/ELFs into `emptyDir` before the app starts. Mounting `readOnly: true` on the app container **does not make the plugin trustworthy**. Check init image provenance, plugin hashes, signed catalogs, and runtime loader allowlists.

### 14.3. Sidecar Injection and Node Artifacts

Mutating admission controllers can inject sidecars, agents, or volumes absent from source Deployment YAML. Inspect the **post-admission** PodSpec and runtime-resolved image identities. Node kernels, containerd/runc, CNI/CSI, GPU drivers, and `hostPath` mounts belong to host/deployment inventory, not app image packages.

### 14.4. Never Put Secret Values into SBOMs

Secret volumes, projected tokens, and CSI secret mounts are also runtime inputs, yet **never record raw passwords, private keys, or API tokens inside SBOMs**. Record only reference type/path/policy metadata when needed, enforce ACLs on metadata, and manage secret values inside secrets managers.

## 15. Multi-Platform Images and Architecture-Specific Native Plugins

### 15.1. An Index Does Not Imply Identical Binaries

```text
OCI index I
  linux/amd64 -> child manifest M1
  linux/arm64 -> child manifest M2

Dynamic plugin:
  amd64 -> codec-x86_64.so hash P1
  arm64 -> codec-aarch64.so hash P2
```

Like image children M1/M2, plugins P1/P2 can differ in libc, ABI, and native dependencies. A catalog entry reading only `codec@1.2` cannot specify bytes, architecture, or CVE exposure.

### 15.2. CPU Features and Runtime Branches

A `linux/amd64` image may load CPU-optimized paths (e.g., AVX) on newer nodes and fall back on older nodes. Testing one node does not prove every code path was loaded. Capture node/platform/feature scopes and native plugin variants in runtime inventories.

### 15.3. Attestation Entries Are Not Runnable Platforms

An image index may carry metadata/attestation descriptors (sometimes shown as `unknown/unknown`). Never treat every descriptor as a CPU architecture. Inspect media types/annotations, verify exact child manifests for release platforms, and validate provenance/attestations by subject.

## 16. SBOM Schemas Express Evidence; They Do Not Discover Components

### 16.1. Collection Limits vs. Format Limits

SPDX and CycloneDX represent components/packages, hashes, references, and relationships per **spec version**. They do not unpack opaque binaries or predict code downloaded tomorrow. Two separate questions exist:

1. **Representation:** which schema validly records known data?
2. **Evidence acquisition:** how do we know that data truly matches the artifact and scope?

An SBOM can be **schema-valid yet incomplete or inaccurate** due to generator or analysis limits. Signatures verify issuer/identity and integrity of the record, not missing package discovery.

### 16.2. Multiple Linked BOMs May Be Required

Conceptual model:

```text
image-index I
   CONTAINS image-child M1 (amd64)
   CONTAINS image-child M2 (arm64)

image-child M1
   CONTAINS /app/server (file hash B)
   GENERATED_FROM build job J / source commit C

plugin P (file hash H)
   APPROVED_BY plugin catalog
   DEPLOYED_WITH workload release I
   OBSERVED_LOADING by Pod Q at time T
```

These relationship labels are **illustrative**, not exact SPDX/CycloneDX syntax. Systems can maintain separate BOM files for images, plugins, and nodes/deployments linked via digests, external references, and attestations per supported schemas/tools.

### 16.3. Never Record Guessed Versions

```yaml
unresolved_component:
  file: "/plugins/libcodec.so"
  sha256: "<ACTUAL_FILE_HASH>"
  file_type: "ELF shared object"
  suspected_family: "codec-lib"
  package_version: UNKNOWN
  discovery_method: "runtime-file-metadata"
  evidence_confidence: low
  disposition: MANUAL_REVIEW
```

This is an internal investigation record, not a standard SBOM. Never write `codec-lib@2.0` into a production SBOM merely because the filename looks similar: CVE matching can suffer both false positives and false negatives.

### 16.4. Minimum Correlation Keys

- Source commit/tree digest.
- Builder identity, job ID, toolchain, and build time.
- Final OCI index/child manifest digest and platform.
- Output binary/file hashes.
- SBOM document ID/digest, tool/version/format.
- Plugin artifact URI, exact digest, signer identity.
- Kubernetes workload, Pod UID/node/namespace, UTC runtime event.
- Policy version and acceptance decision.

**Every piece of evidence must bind to its exact subject.** Never attach a runtime plugin from release R2 to image SBOM R1 just because they share a service name.

## 17. SBOM Completeness, Accuracy, and Confidence

### 17.1. Never Invent "95% Complete"

A claim like "SBOM covers 95%" means nothing unless **the denominator is defined and measurement is verified**. With opaque binaries and unexecuted runtime plugins, the true total of components may be **unknown**. High ungrounded numbers create false confidence.

Use a **coverage matrix and evidence confidence** rather than an arbitrary score.

### 17.2. Example Matrix

| Component/Scope | Source | Build | Image Scan | Runtime | Verdict |
|---|---|---|---|---|---|
| Debian packages | Not relevant | Base metadata | dpkg recognized | Shared libs loaded | CONFIRMED for OS image scope |
| npm code bundled as JS | Lockfile present | Bundler graph | Missing npm metadata | Insufficient module mapping | PARTIAL |
| Go modules in binary | `go.mod` | Build info | Partially detected | Binary executed | PARTIAL/CONFIRMED per provenance |
| Remote plugin P | Plugin catalog | Absent from build | Absent | Loaded file hash H | OBSERVED; verify P↔H |
| Proprietary packed binary | Absent | File hash | Parser unsupported | Feature untested | UNKNOWN |
| Sidecar packages | Sidecar source | Sidecar builder | Absent from app image | Sidecar running | Different artifact scope |

### 17.3. Three Attributes to Separate

**Coverage** answers which artifact types, paths, platforms, and timeframes were checked.  
**Confidence** reflects evidence strength for a package match.  
**Correctness** indicates whether names, versions, and relationships are accurate.

For example, confirming file hash `H` exists at runtime without knowing package name/version means **high file identity confidence**, **low component identity confidence**.

### 17.4. Suggested Statuses

- `CONFIRMED`: detected with trusted evidence within scope.
- `PARTIAL`: file or component family known, missing version/relationships.
- `UNKNOWN`: insufficient data.
- `NOT_OBSERVED`: unseen within the observation window.
- `NOT_IN_ARTIFACT`: absent from inspected artifact under stated method.
- `MISSING`: mandatory report absent.
- `NOT_APPLICABLE`: control out of scope with rationale.
- `ACCEPTED_EXCEPTION`: approved risk gap with owner/expiry.
- `FAIL`: confirmed policy violation.

`NOT_OBSERVED` **must never become** "the plugin will never load." `UNKNOWN` **must never become** PASS simply because a tool reported zero CVEs.

### 17.5. Review Flow

```mermaid
flowchart TD
    A["Collect image/source/runtime evidence"] --> B["Verify subject digest, platform, scope"]
    B --> C{"Component identity has metadata?"}
    C -->|"Yes"| D["Cross-check lockfile/vendor/build evidence"]
    C -->|"No"| E["File hash/binary/archive review"]
    D --> F{"Version/source certain?"}
    E --> F
    F -->|"Yes"| G["CONFIRMED + CVE/license analysis"]
    F -->|"Not yet"| H["UNKNOWN/PARTIAL, owner + follow-up"]
    G --> I["Link deployment/runtime observations"]
    H --> I
    I --> J["Release gate: approve/block/exception"]
```

## 18. Syft: Why Source and Image Scans Can Differ

### 18.1. Catalogers Vary by Input Type

Syft uses **catalogers** to match file patterns and package metadata. Per Syft documentation, default catalogers can differ between **container images** and **source directories**. Image scans lean toward installed packages; directory scans may examine declared dependencies.

Therefore:

```bash
# Illustrative; run only on lab machines with approved Syft installed.
syft dir:/path/to/source -o syft-json
syft registry.example.invalid/team/app@sha256:<REAL_DIGEST> -o syft-json
```

The two reports need not list identical packages or versions. Commands are valid only against real authorized sources/images; `<REAL_DIGEST>` is not runnable.

Reference guide: [Syft Package Catalogers](https://oss.anchore.com/docs/guides/sbom/catalogers/).

### 18.2. Cataloger Options Require Version Checks

```bash
syft --version
syft --help
# On supporting Syft versions and lab source directories:
syft dir:/path/to/source --select-catalogers java,go
```

Overriding defaults with a narrow cataloger set **can accidentally skip OS/Python/JS packages**. To compare two reports, record exact catalogers/configs and warning/error messages. Never assume the scanner ran "all analyzers" solely from exit code 0.

### 18.3. Seeing a Binary/File Does Not Mean Its Package Was Cataloged

In a final image holding only `app.bundle.js`, a shaded JAR, or a packed executable, Syft may observe the file without recovering all original package versions. Some Go binaries and JARs expose readable metadata; actual results depend on analyzers, byte structure, and versions.

The remedy is not always switching scanners—supplement with **build-time dependency graphs, bundle manifests, provenance, file hashes, and plugin catalogs**.

### 18.4. Never Union Two BOMs into "Final-Image Contents"

Source SBOMs may list devDependencies stripped via tree-shaking from runtime. Image SBOMs include OS packages absent from source manifests. Merging both sets and labeling everything "contained in final image" creates false positives.

Instead, retain scope labels **SOURCE_DECLARED, BUILD_RESOLVED, IMAGE_FOUND, EMBEDDED_WITH_EVIDENCE, MOUNTED, RUNTIME_OBSERVED** internally and map exact relationship semantics when exporting standards.

## 19. Archive/Binary Analysis: Useful Yet Bounded

### 19.1. Methods and Results

| Tool | Evidence | Limitations |
|---|---|---|
| `file` | Magic bytes / file format and architecture | Lacks package source/version |
| `readelf -h` | ELF machine type | Does not identify publisher |
| `readelf -d` | `NEEDED`/loader metadata | Misses static code / `dlopen` plugins |
| `jar tf`/`unzip -l` | Archive entries / nested JAR paths | Does not guarantee components / shaded origins |
| `go version -m` | Embedded Go build/module info | May be missing or `(devel)` |
| `sha256sum` | Artifact byte identity | Lacks package semantics |
| Build SBOM | Resolved build inputs | Does not guarantee final output without digest binding |
| Binary fingerprint | Possible match | Risk of false matches / version ambiguity |

### 19.2. From File Hash to Package Name Is Evidence-Backed Inference

```text
File hash H
   ↳ build artifact output from job J
   ↳ job J used source commit C and lockfile L
   ↳ verified provenance links H to J
   ↳ build BOM records library-X@1.2
   ↳ final artifact scan confirms bytes H
```

Without provenance/digest mapping, seeing `libX.so` does not guarantee version 1.2. Vendors may fork, rebuild, or backport code without renaming files.

### 19.3. Safety When Inspecting Untrusted Archives

Archives can carry `../` path traversals, absolute paths, symlinks, ZIP bombs, huge file counts, or malformed headers. List metadata first and inspect inside read-only sandboxes with resource quotas. **Never run `unzip -o` on shared host workspaces**, and never execute `java -jar` or untrusted packed binaries solely to enumerate packages.

### 19.4. SBOMs Also Contain Sensitive Metadata

BOMs can leak private package names, internal registry URLs, source paths, or product architectures. Enforce ACLs, retention, and redaction policies; never upload raw private SBOMs to public services without authorization. Never place secret values inside inventories.

## 20. What Can Runtime Observability See and What Does It Miss?

### 20.1. Process Memory Maps

On Linux, `/proc/<pid>/maps` exposes a process's memory mappings, including executables, shared objects, and anonymous regions. A **read-only** command on a lab host:

```bash
cat /proc/self/maps
```

This inspects the `cat` process, **not an application server**. Inspecting an app requires matching PID namespace/permissions and replacing `self` with the authorized PID.

### 20.2. Observation Limitations

- Point-in-time snapshot only; already unloaded libraries may be missed.
- Files deleted/replaced after mapping leave paths misaligned with disk bytes.
- JIT/anonymous executable memory lacks clear package names/versions.
- Pure Python/JS modules do not create per-package `.so` mappings.
- Short-lived processes or rare error paths may go unobserved.
- Kernel `hidepid`/namespace/ptrace controls may restrict visibility.
- A path `/plugins/libX.so` alone does not prove publisher or version.

Loader tracing, `auditd`/eBPF, or approved EDR can collect historical load events, yet assess resource overhead, tenant privacy, and node privileges. Never deploy privileged monitoring agents in production just to run a lab.

### 20.3. Observation Windows and Workload Test Matrices

A smoke test calling only `/healthz` will not prove a payment codec plugin loads. Test coverage may require:

- Critical API endpoints.
- Configurations and feature flags.
- Tenant-specific and platform code paths.
- Scheduled jobs and error/retry fallbacks.
- Startup/shutdown/hot reload.
- GPU/CPU feature variants.
- Plugin update/revocation flows.

Even a full test matrix leaves unexecuted paths; runtime inventory is **evidence of what was observed**, not proof of what can never run.

### 20.4. Correlating Runtime Files to Releases

If telemetry shows a process loading `/plugins/libcodec.so`:

1. Record workload, Pod UID, node, platform, PID, and timestamp.
2. Identify source: image, volume, host mount, or download.
3. Capture **file content digest** while available, preserving chain of custody.
4. Reconcile against plugin catalog, signer, and approved versions.
5. Link the loaded-file event to the release image digest and policy version.
6. Open a gap if the path vanished, bytes are gone, or artifact origin is `UNKNOWN`.
7. Assess CVEs/licenses and respond per blast radius.

Never infer package versions solely from pathnames or process-map lines.

## 21. Linking Multi-Artifact SBOMs into One Deployment Picture

### 21.1. Never Cram Every Component into One Image BOM

Suppose a service consists of:

- App image `A`, digest `I`.
- Sidecar image `S`.
- Init image `J`, populating plugins into a volume.
- Separately fetched plugin artifact `P`.
- Linux node `N` with container runtime.
- Browser assets from CDN release `C`.

These are **distinct subjects**. Recording every component under image `I` with a "contained" relationship is false if it lives only on the node or in a plugin volume.

### 21.2. A Deployment Inventory Can Map Multiple Subjects

```yaml
deployment_inventory:
  workload: "reporting-api"
  environment: "production"
  namespace: "reports"
  observed_at_utc: "<UTC_TIME>"
  app:
    image_digest: "sha256:<APP_INDEX>"
    platform: linux/amd64
    child_manifest_digest: "sha256:<APP_CHILD>"
    sbom_reference: "<APP_SBOM_DIGEST>"
  init:
    image_digest: "sha256:<INIT_IMAGE>"
  sidecar:
    image_digest: "sha256:<SIDECAR_IMAGE>"
  plugins:
    - artifact_hash: "<PLUGIN_HASH>"
      source: "<APPROVED_PLUGIN_REGISTRY>"
      version: "<VERIFIED_VERSION>"
      loaded: OBSERVED
  node:
    inventory_reference: "<NODE_INVENTORY_ID>"
  runtime_evidence:
    report_reference: "<RUNTIME_EVENTS_ID>"
  known_gaps:
    - "one optional encrypted plugin unavailable to scanner"
```

This is an **illustrative internal schema**, not a standard CycloneDX or SPDX object. Production pipelines must map components/relationships accurately to organizational standards while keeping secrets out of records.

### 21.3. Which Links Need Integrity?

- **Source→builder→output:** signed build provenance or equivalent trusted evidence.
- **Output→image:** file hashes and OCI manifest/child digests.
- **Image→SBOM:** verified SBOM subject and signature/attestation.
- **Deployment→image:** Pod spec, resolved runtime `imageID`/child mapping.
- **Plugin catalog→downloaded file:** content digest, signature/publisher, policy decision.
- **File→loaded process:** runtime event, file hash, Pod UID/time/node.
- **Node→workload:** node inventory, host kernel/runtime versions.

Without linking these chains, you may hold many SBOMs yet **not know which one describes the code actually running**.

### 21.4. Do Not Assume Raw Logs Are Trustworthy

A compromised Pod can emit fake logs or wipe local traces. For security-critical verification, rely on registry/CI attestations, admission logs, provider audits, or out-of-workload tamper-resistant telemetry. Preserve UTC timestamps and actor identities.

## 22. SBOM, VEX, and Reachability: Limits of Each Source

### 22.1. Having a Package Does Not Equal Exploitable Vulnerability

An SBOM shows a package/library was **detected** within an artifact/scope. Vulnerability scanners match it against advisories. Exploitability still depends on:

- Whether vulnerable code was compiled/retained in the bundle.
- Reachability from untrusted inputs.
- Which runtime branch loads the library.
- Whether the plugin is enabled in that tenant/environment.
- Presence of patched vendor forks/backports.
- Host/runtime privileges and network exposure.
- Accuracy of version/advisory matching.

**Never conclude** "unreachable" just because a healthcheck never loaded the library.

### 22.2. VEX Has a Distinct Role from SBOMs

**Vulnerability Exploitability eXchange (VEX)** expresses impact status and justification for a vulnerability on a product/artifact. It does not recover hidden component identities or detect dynamically loaded code.

If a VEX claims "not affected" because code is absent/unreachable, it requires **evidence, subject, author/issuer, and review expiry**. A plugin added post-build can invalidate that verdict even while the image digest remains unchanged.

### 22.3. Four Scenarios to Distinguish

| SBOM | Runtime Plugin | CVE Context | Handling |
|---|---|---|---|
| X in source BOM | X tree-shaken out of output | Potentially absent at runtime | Require build-output evidence before issuing VEX |
| X bundled, metadata stripped | X code inside binary | Scanner misses X | Use build graph/provenance; never assume clean |
| Plugin Y absent from app image | Y loaded from volume | Y's CVE impacts runtime | Link plugin BOM; scan/patch Y |
| Plugin Z approved, not yet loaded | Z loads via feature flag | Conditional exposure | Review potential attack paths; do not treat `NOT_OBSERVED` as safe |

### 22.4. New CVEs Do Not Change Old Digests

Artifact `I` keeps identical bytes even as advisory DBs disclose new CVEs. Re-evaluate SBOMs/plugin catalogs and active deployments. When remediation requires changing binaries, build, verify, and roll out a new plugin/image. **Re-scanning never patches bugs.**

## 23. Designing Release Gates with Bundled Code and Dynamic Components

### 23.1. Gates Must Account for "Hard-to-See" Components

A pipeline may execute:

```mermaid
flowchart LR
    SRC["Source/lockfiles"] --> BUILD["Build + bundle + provenance"]
    BUILD --> IMG["Push final OCI image digest"]
    BUILD --> BBOM["Build dependency graph + BOM"]
    IMG --> SCAN["Image SBOM + binary/archive analysis"]
    SCAN --> COR["Correlate binary output / build evidence"]
    BBOM --> COR
    PLUG["Approved plugin versions + digests + BOM"] --> COR
    COR --> GATE{"Coverage + CVE/license + trust policy?"}
    GATE -->|"Pass"| DEP["Deploy digest-pinned"]
    GATE -->|"Unknown/Fail"| HOLD["Block or approved time-limited exception"]
    DEP --> OBS["Runtime file/module observations"]
    OBS --> DRIFT["Alert unexpected plugin or bytes"]
```

This is a conceptual model and does not enforce itself without configuring RBAC/IAM/admission/plugin loaders/telemetry.

### 23.2. Mandatory Inputs

1. Source commit + trusted builder identity.
2. Exact final image digest/platform/child manifests.
3. Resolved build dependency graph and bundler configuration.
4. Image SBOM for cataloged rootfs/files.
5. Evidence for bundled/static components from source/build/binary.
6. Allowlisted plugins, exact plugin digests, and sources.
7. SBOM/CVE/license triage for plugin artifacts per policy.
8. Runtime/deployment constraints: mounts, egress, allowlists, Pod security.
9. Signature/provenance verification for images and external artifacts.
10. Policy owners, approvals, known gaps, and retention.

### 23.3. Gate Pseudocode

```text
require release.image_digest is present
require source_commit and approved_builder verified
require image_sbom.subject == inspected_image_manifest_digest
require all_target_platform_children_have_SBOM
require build_BOM linked to output_binary_hashes
require bundled_component_gaps triaged with owner

for each configured_dynamic_plugin:
  require plugin exact_digest and approved_source
  require signature/trust policy satisfied
  require component_inventory / CVE review for plugin artifact
  require loader enforced hash+origin allowlist

require deployment mounts and egress comply with plugin policy
require runtime telemetry/attestation sufficient for drift detection
require exceptions have approver, justification and expiry

if required_evidence_missing: HOLD
if confirmed_policy_violation: BLOCK
otherwise: RELEASE
```

This is **pseudocode**, not production commands. A deployment disallowing plugins can mark the entire plugin section `NOT_APPLICABLE` given evidence the loader cannot pull external code.

### 23.4. Gates Must Defeat Tag Races

If a pipeline scans `:staging` pointing to D1 and the tag shifts to D2, D1's results do not validate D2. Bind scans/SBOMs/provenance to **exact digests**, deploy by digest, and verify runtime-resolved identities.

The same applies to plugins: `plugin:stable` never substitutes for content hash P1, and approving P1 never auto-approves P2.

## 24. Designing Runtimes to Prevent Unexpected Code Execution

### 24.1. Preferred Preventive Controls

**The simplest way to shrink inventory gaps** is often prohibiting apps from fetching/writing executable code post-deploy. Where operational realities permit:

- Immutable image digests and regular base image patching.
- Read-only root filesystems where apps support them.
- No unnecessary writable code mounts.
- Drop capabilities, `allowPrivilegeEscalation: false`, and seccomp `RuntimeDefault`.
- Non-root UID/GID and tight file permissions.
- Network egress allowlists restricted to approved plugin providers.
- Admission rules covering images, volumes, init containers, and sidecars.
- Restricted ServiceAccounts, CSI/`hostPath`, and runtime sockets.
- Plugin allowlists enforced **before loading**, not merely audited afterward.
- Signature/hash verification on downloaded artifacts.
- Runtime file/load telemetry for high-risk systems.

### 24.2. Controls Do Not Substitute for One Another

| Control | Mitigates | Does Not Guarantee |
|---|---|---|
| Read-only rootfs | Writes to rootfs | Writes to writable volumes |
| NetworkPolicy/egress | Reachable endpoints | Loading plugins already in volumes |
| Non-root container | Certain process privileges | Reading already-permitted plugin files |
| Seccomp/LSM | Syscall/file/resource operations | Signer identity or software version |
| Image digest pinning | Image object swaps | Remote plugin pinning |
| SBOM+scan | Visibility / vulnerability tracking | Approval or runtime enforcement |
| Signature verification | Identity/bytes per policy | Absence of CVEs in components |
| Runtime monitoring | Detecting certain loads/drift | Blocking attacks without enforcement policies |

### 24.3. When Apps Genuinely Require Writable Plugin Volumes

Dedicate a **volume/path strictly for approved plugins**, restricting who can write to it; the app container can mount it read-only once the plugin-preparer finishes. Still, if the plugin loader can pull code into another path or use memory-only execution, volume policies alone are insufficient.

Threat-model the exact plugin loader, artifact origins, and process permissions instead of assuming Kubernetes YAML blocks all dynamic code.

### 24.4. CPU, ABI, and Runtime-Loaded Dependencies

If a plugin uses native libraries, acceptance tests must run against the exact OS/architecture/libc/driver. A plugin hash `P` approved for AMD64 is not automatically approved for ARM64. Apply scans, tests, and signer policies to each binary artifact individually when they differ.

## 25. Drift: Distinguishing Component Drift from Risk Drift

### 25.1. Three Types of Change

**Artifact drift:** Pod runs an image digest differing from the approved release.

**Runtime component drift:** image digest stays fixed, yet plugins, volume files, or injected agents change; processes load code outside the approved inventory.

**Risk drift:** bytes stay unchanged, yet new CVEs emerge, vendors revoke signatures, or publisher trust changes.

### 25.2. Signal Matrix

| Signal | Initial Interpretation | Action |
|---|---|---|
| Pod resolved image digest differs from approved | Rollout or tag movement | Audit deployment and registry |
| Loaded plugin hash outside allowlist | Unapproved code or version drift | Contain; verify artifact origin |
| Runtime load event from `/tmp` | JIT/legitimate extraction or malicious injection | Triage origin/process/permissions |
| Source SBOM shows package absent from final bundle | Source vs. artifact scope difference | Build-output correlation |
| Signed plugin P1 still running, new CVE drops | Risk drift | Re-evaluate and patch/mitigate |
| Scanner suddenly reports 0 packages | Tool config/DB/source bug or altered rootfs metadata | Inspect scanner warnings |
| ARM64 child differs from expected SBOM | Platform mix-up or rebuild change | Verify index/child mapping |

### 25.3. Continuous Observation Does Not Mean Re-Scanning Every File Continuously

Instead of expensively re-scanning entire image filesystems continuously:

- Cache SBOMs by immutable digest.
- Periodically re-evaluate vulnerability data.
- Collect runtime file-load events and hash loaded artifacts.
- Monitor plugin registry publishes, signature changes, and deployments.
- Re-scan whenever plugin/image digests or policies change.
- Audit exceptions to catch silent expirations.

Hashing a file `P1` that swaps to `P2` before loading is a **TOCTOU problem** unless verifier and loader operate on identical bytes. Enforce digests from content stores or trusted loaders rather than measuring and logging at disjoint times.

### 25.4. Runtime Observation Gaps

Sensors can miss short-lived processes, unusual languages, in-memory modules, deleted files, and uninstrumented paths. Report detector coverage by node/runtime/version and **never treat zero alerts as proof of absent code**.

## 26. Incident Response When Unexpected Components Appear Outside Inventory

### 26.1. Scenario

Runtime monitoring spots `/app/plugins/payment-driver.so` loaded by a Pod running image digest `I`. Neither the image SBOM nor the plugin registry allowlist contains artifact hash `H`. This is an **unknown/unapproved** finding; do not assume malware before triage, yet treat it with urgency appropriate for executable code inside a payments workload.

### 26.2. Runbook

```mermaid
flowchart TD
    ALERT["Unexpected loaded component hash H"] --> ID["Map process/Pod/node/platform/time/image I"]
    ID --> EVID["Preserve load event, file hash, Pod spec, registry/build audit"]
    EVID --> SOURCE{"Artifact source & signer verified?"}
    SOURCE -->|"No"| CONTAIN["Contain plugin update/egress/workload per IR policy"]
    SOURCE -->|"Yes"| TRIAGE["Review scope, vulnerabilities, change approvals"]
    CONTAIN --> SCOPE["Check other Pods/tenants, credentials & lateral paths"]
    TRIAGE --> SCOPE
    SCOPE --> FIX["Rebuild/replace or approve documented plugin artifact"]
    FIX --> VERIFY["Retest: inventory, signatures, CVE, native runtime & deny tests"]
    VERIFY --> MON["Update allowlist/SBOM linkage, alerts and retention"]
```

### 26.3. Evidence to Preserve

- Image index/child digests and signer/provenance identities.
- Plugin path/hash, source, signature/publisher, timestamp.
- Node OS/architecture, Pod UID/namespace, process identity.
- Init/sidecar image IDs and mounted volume/PVC details.
- Loader logs, runtime load events, and network download traces.
- Registry/plugin catalog publish history and approval changes.
- Source/build SBOMs, vulnerability scan DB, and tool versions.
- Workload's relevant secrets/IAM permissions.
- Runtime policies, network egress logs, and observed behavior.
- Owner, risk decision, containment, credential rotation, and postmortem.

Never print raw tokens/private keys inside incident reports. For host/registry/signing compromises, broaden the investigation rather than merely deleting the plugin file or rebuilding one image.

### 26.4. Containment vs. Evidence

If a plugin may exfiltrate credentials, prioritize containment per runbook and risk level while preserving trusted external evidence before destroying ephemeral Pods or volumes when feasible. A deleted file may remain memory-mapped in a process; **deleting the file does not necessarily halt running code**.

## 27. Product Architecture Decisions and Risk Acceptance

### 27.1. Four Distribution Models

| Model | Ease of Inventory | Primary Risk | Recommendation |
|---|---|---|---|
| All dependencies inside immutable image | Relatively easy | Bundled/opaque code may still hide | Build BOM + image scan + digest pinning |
| Digest-pinned plugin fetched from trusted registry | Moderate | Runtime availability, verification bypass | Plugin BOM + allowlist/signatures + runtime audit |
| Mutable plugin URL/tag, runtime auto-update | Difficult | Drift, supply-chain hijack | Restrict or redesign lifecycle |
| User-supplied arbitrary plugins/scripts | Very difficult | Untrusted tenant code execution | Strong sandbox, tenant isolation, explicit risk acceptance |

### 27.2. When Can `UNKNOWN` Be Temporarily Accepted?

An unidentified component version can be temporarily accepted only when the organization has:

- Owner/approver and documented business need.
- Verified supplier/source artifact hash.
- Compensating controls: isolation, zero secrets, restricted egress, quotas.
- Monitoring/alerts and patch notification process.
- Exception expiry and plan to obtain metadata.
- Tested rollback/kill switch.
- Decision trail bound to the release artifact digest.

**Never** use `ACCEPTED_EXCEPTION` as a fake package version report or technical `PASS`.

### 27.3. Prioritization Guidance

| Finding | Suggested Priority |
|---|---|
| Runtime fetches unsigned executable from arbitrary URL | High; likely block |
| Loaded plugin hash differs from approved artifact | High; investigate immediately |
| Opaque binary from trusted vendor lacking SBOM | Manual review with deadline |
| Non-public sourcemap, verified build BOM | Acceptable if coverage meets policy |
| Scanner misses nested JAR, complete source graph exists | Output correlation and spot checks needed |
| Library not observed loading in a 20-second test | Insufficient to declare "not affected" |

Priorities are illustrative; weigh service exposure, secrets, privileges, environment, and asset criticality.

## 28. Lab 1 — Comparing Source Dependencies Against a JavaScript Bundle

### 28.1. Objective and Environment

Understand why `package.json`, lockfiles, source imports, and final bundles **are not the same inventory**. Can be completed on paper. If using a lab workspace, **never run `npm install` or build scripts from untrusted repositories**; they can execute lifecycle scripts and hit the network.

### 28.2. Simulated Data

Source manifest:

```json
{
  "name": "bundle-lab",
  "private": true,
  "dependencies": {
    "ui-format": "1.2.0",
    "date-lib": "3.0.0"
  },
  "devDependencies": {
    "test-runner": "5.0.0"
  }
}
```

```text
package-lock:
  ui-format@1.2.0 → transitive parse-core@2.1.0
  date-lib@3.0.0
  test-runner@5.0.0

Final image:
  /srv/assets/app-a1b2c3.js  (minified JS; no node_modules)
  /srv/assets/app-a1b2c3.js.map (not distributed)
  /srv/index.html

Deployed frontend:
  app-a1b2c3.js on image
  plugin-extra.js optionally loaded from CDN when feature enabled
```

Names and versions are **hypothetical**, not verified real packages.

### 28.3. Tasks

Complete the matrix:

| Component | Declared | Resolved | Evidence in Bundle | Runtime Availability |
|---|---|---|---|---|
| `ui-format` | Yes | Yes | No verified mapping yet | Possible |
| `parse-core` | Indirect | Transitive | UNKNOWN | Possible |
| `date-lib` | Yes | Yes | May be tree-shaken | Possible |
| `test-runner` | Dev dependency | Yes | Must not assume present in final | Not needed |
| `plugin-extra.js` | Absent from lockfile | No | Not part of image | Only when CDN loads |

Document **how to confirm** which parts of `app-a1b2c3.js` came from which libraries: bundler module manifests, build SBOMs, output hashes, source/provenance, and access-controlled source maps if applicable.

### 28.4. Guided Questions and Answers

1. Can `test-runner` be called a final-image package simply because the source manifest lists it? **No.**
2. Does an image scanner missing `parse-core` prove its code was not bundled? **No.**
3. Does a smoke test not loading `plugin-extra.js` prove production never loads it? **No.**
4. How should CDN plugins be governed? **Pin content hashes/versions, trusted sources, manifests, and deployment integrity policies.**
5. Are public source maps always good for security? **No; weigh exposure of proprietary code and internal paths.**

**Passing criterion:** never merge source, final output, and runtime-loaded code into one falsely authoritative list.

## 29. Lab 2 — Java Nested JARs vs. Shaded Dependencies

### 29.1. Two Artifact Models

**Artifact A:**

```text
app-boot.jar
  BOOT-INF/classes/com/example/App.class
  BOOT-INF/lib/spring-core-*.jar
  BOOT-INF/lib/json-helper-*.jar
```

**Artifact B:**

```text
app-shaded.jar
  com/example/App.class
  com/company/shadow/json/Parser.class
  META-INF/MANIFEST.MF
  (no separate json-helper.jar)
```

These are two **illustrative models**, not real JAR inventories. Artifact A preserves nested JARs; artifact B renamed/relocated packages.

### 29.2. Read-Only Commands for Trusted Lab Files

```bash
jar tf app-boot.jar
jar tf app-shaded.jar
```

Or:

```bash
unzip -l app-boot.jar
unzip -l app-shaded.jar
```

List entries only; never run `java -jar`. On untrusted archives, enforce sandboxes/quotas and avoid extracting to shared directories.

### 29.3. Tasks

- List nested JAR packages a scanner **could** identify in A.
- For B, explain why relocated classes cannot reliably reconstruct Maven coordinates.
- Record the build Maven/Gradle graph, Shade/Shadow config, and artifact digest needed for verification.
- Identify which classloader plugin paths could load **JARs external to artifact B**.
- Distinguish package inventory from runtime-loaded classes.

### 29.4. Tough Scenario Test

Scanner reports:

```text
A: json-helper 2.3 from BOOT-INF/lib/json-helper-2.3.jar
B: unknown classes com/company/shadow/json/*
```

Can you conclude B removed `json-helper` and its CVEs? **No.** The library may have been shaded/modified; build provenance and bytecode analysis with appropriate confidence are required.

**Passing criterion:** clearly articulate nested archives vs. shaded bytecode without fabricating versions.

## 30. Lab 3 — Python Wheels/Zipapps vs. Packed Executables

### 30.1. Scenario

A team holds three artifacts:

```text
A: wheels/client_lib-1.0.0-py3-none-any.whl
B: app.pyz (zipapp archive containing modules)
C: app-onefile (PyInstaller or other packed executable)
```

Assume A/B/C come from an **approved lab build** containing no sensitive files.

### 30.2. Read-Only Checks

```bash
# List entries of standard wheel and zipapp without executing code.
unzip -l wheels/client_lib-1.0.0-py3-none-any.whl
unzip -l app.pyz

# Check format/machine type of final binary where Linux tools exist.
file app-onefile
```

For wheels, inspect `*.dist-info/METADATA`, `WHEEL`, and `RECORD` when preserved. `RECORD` can store file hashes per wheel conventions; still verify actual bytes/hashes.

### 30.3. Limitations to State

- B can contain code without installed `dist-info` for every dependency.
- C cannot necessarily be listed with `unzip -l` because PyInstaller `onefile` is not a plain ZIP.
- C may extract libraries to temp paths at runtime; image-only scans may see only the packed executable.
- If runtime downloads Python plugins over the network, A/B/C inventories will not cover them.
- Never execute `app-onefile` solely to discover packages when the binary is untrusted.

### 30.4. Submission Table

| Artifact | Detected via Which Metadata? | Risk of Missing Components | Supplemental Evidence |
|---|---|---|---|
| Wheel A | `.dist-info` / wheel tags | Bundled/native libs | File hashes, wheel metadata, scanner |
| Zipapp B | ZIP entries and source/build data | Lost distribution boundaries | Resolved lockfile, build BOM |
| Packed exe C | PE/ELF, tool-specific metadata | Hidden embedded modules | Provenance, build artifacts, safe analysis |

**Passing criterion:** never extrapolate a wheel's `unzip -l` output into the inventory of a packed executable.

## 31. Lab 4 — Go Binaries and Dynamically Loaded Libraries

### 31.1. Two Types of Evidence

Suppose a `scratch` lab image holds only `/app/server`, yet the build used Go modules and the process can dynamically load a native codec plugin via library bindings.

An image scanner reports "0 installed OS packages." That **does not prove** the app lacks third-party code.

### 31.2. Read-Only Commands on Authorized Lab Binaries

```bash
file /path/to/server
readelf -h /path/to/server
readelf -d /path/to/server
go version -m /path/to/server
```

These commands use host/lab tools without running the binary or installing toolchains in the final image. Output depends on the actual file; if Go build info or dynamic sections are absent, record `UNKNOWN`/`NOT_PRESENT` by evidence type instead of passing.

### 31.3. Reasoning Exercise

- `go version -m` shows module A: is the package guaranteed reachable? **No**, code/path analysis is required.
- `readelf -d` omits `libcodec.so`: can the plugin definitely not load? **No**, it may load via `dlopen` or custom plugin mechanisms.
- Final image has a single ELF file: does low OS package count mean low dependency count? **No.**
- If the binary's metadata is stripped, what do you do? **Record hash, source commit, build graph/provenance, and coverage gap.**
- If an ARM64 plugin binary appears in an AMD64 workload, what do you review? **ABI/architecture mismatch and platform-specific artifact selection.**

### 31.4. Report Template

```text
App image/child digest:
Binary file path/hash:
ELF machine/format:
Dynamic NEEDED list:
Go build info source and confidence:
Source/build lockfiles:
Runtime plugin path/hash/source:
Known unknowns:
Next validation step:
```

**Passing criterion:** distinguish static dependency evidence from runtime-loaded file evidence.

## 32. Lab 5 — Reading Runtime Library Maps Without Over-Inferring

### 32.1. Scenario and Safety Rules

This lab inspects **the learner's own process in a Linux lab** without privileged access, without accessing other Pods' or users' `/proc`, and without installing eBPF kernel probes. The goal is understanding observation windows, not inspecting secrets in process memory.

You may run:

```bash
cat /proc/self/maps
```

These are the memory maps of **`cat`**, not a payments server. Focus on address ranges, permission flags, offsets/devices/inodes, and path entries.

### 32.2. Hypothetical Trace Data

```text
t=10:00:00 process 125 loaded /usr/lib/libssl.so.3
t=10:01:02 process 125 dlopen /app/plugins/codec.so
t=10:01:15 process 125 dlclose /app/plugins/codec.so
t=10:02:00 /proc/125/maps snapshot: libssl.so.3, no codec.so
```

### 32.3. Questions

1. Why does the 10:02 snapshot omit `codec.so`? **The plugin may have been unloaded.**
2. Is `codec.so` enough proof of codec package name and version? **No**; file hash + provenance are needed.
3. If the `codec.so` path is deleted, is the process guaranteed free of its code? **No**; memory mappings/copies may persist depending on loader/runtime.
4. For an imported pure-Python module, does `/proc/<pid>/maps` always show a `.py` file? **No**.
5. Does a runtime trace showing only `libssl.so.3` cover all code paths? **No**.
6. What if you lack permissions to read another process? Record **`NOT_RUN`/permission boundary**; never use `sudo` or `--privileged` to bypass policy.

### 32.4. Minimum Evidence

```text
Process and container identity:
PID namespace / host:
Observation start/end UTC:
Collector/version:
Event type: map/load/unload
File path at event time:
File hash if safely available:
Source artifact/plugin catalog:
Possible missed events:
Confidence and next action:
```

**Passing criterion:** distinguish **process mapping snapshots** from **load history** and **the complete set of loadable plugins**.

## 33. Lab 6 — Checking Whether a Pod Can Receive Software Outside the App Image

### 33.1. Prerequisites

Read-only access to an **authorized lab namespace**. Do not read Kubernetes Secret objects, do not `kubectl exec` into production, do not mount `hostPath`, and do not create new Pods. If no cluster is available, work from the YAML template in Section 14.

### 33.2. Observing Pods and Architectures

```bash
kubectl config current-context
kubectl get pods -n lab -o wide
kubectl get nodes -L kubernetes.io/arch,kubernetes.io/os
```

Where permitted, inspect container names/images:

```bash
kubectl get pod plugin-demo -n lab \
  -o jsonpath='{.spec.initContainers[*].image}'

kubectl get pod plugin-demo -n lab \
  -o jsonpath='{.spec.containers[*].image}'

kubectl get pod plugin-demo -n lab \
  -o jsonpath='{.spec.volumes[*].name}'

kubectl get pod plugin-demo -n lab \
  -o jsonpath='{.status.containerStatuses[*].imageID}'
```

`plugin-demo` is an example name; substitute an authorized real Pod. `imageID` may use manifest/config/CRI-specific formatting rather than matching top-level index digests.

### 33.3. Tasks

From the Pod spec (or sample YAML), build:

| Component | Source Artifact | Runtime Location | In App-Image SBOM? |
|---|---|---|---|
| Application | App image digest A | App container rootfs | Possibly, if cataloged |
| Init container | Init image digest I | Init container | Not automatically in SBOM A |
| Plugin output | Init process / registry | Shared `emptyDir` | Absent from prebuilt image A |
| Sidecar | Sidecar image digest S | Sidecar rootfs | Not automatically in A |
| CSI-host artifacts | Driver/provider/node | Mounts/node | Needs separate inventory |

Never run `kubectl get secret -o yaml` or print env values. Code/artifact inventory never requires exposing credentials.

### 33.4. Questions to Answer

- Who is permitted to edit `initContainers` and `volumes`?
- From which registry does the plugin-preparer pull code, and are digests/hashes pinned?
- Does the app loader verify signatures and plugin allowlists?
- Does `readOnly` mounting in the app container actually stop updates from sidecar/init processes?
- Are plugin hashes identical across two Pod replicas and two architectures?
- What evidence confirms the plugin actually loaded, not merely sat in the volume?

**Passing criterion:** never claim an app image SBOM covers all software inside a Pod.

## 34. Lab 7 — Reconciling Syft Source/Image Outputs with Plugin Artifacts

### 34.1. Prerequisites and Scope

Syft installed via organization-approved methods. One **lab** source directory and one readable **lab** image. If registry access is needed, use only authorized networks and credentials.

### 34.2. Sample Commands

```bash
syft version

# Scan lab source directory: may detect declared dependency metadata.
syft dir:./lab-source -o syft-json > source-sbom-lab.json

# Scan lab image: typically detects installed components.
syft secure-lab:review -o syft-json > image-sbom-lab.json
```

If the image does not exist or Syft lacks permission to read the Docker daemon/registry, stop and record `NOT_RUN`. Never use real public tags for internal products or publish proprietary SBOM contents to public channels.

### 34.3. Exercise

Assume hypothetical results:

```text
Source SBOM:
  npm dependencies: A, B, C, D
  dev-only package: T

Image SBOM:
  OS package base: O1, O2, O3
  Bundled binary: app.js, no npm names identified

Runtime:
  app loaded plugin-P from approved registry with hash H
```

Classify into:

- **DECLARED:** source A/B/C/D/T.
- **RESOLVED:** only when lockfile/resolver evidence exists.
- **FOUND_IN_IMAGE:** O1/O2/O3 and artifact file `app.js`.
- **EMBEDDED:** A/B/C/D **uncertain**; needs build-output mapping.
- **EXTERNAL_PLUGIN:** plugin-P hash H, requires separate BOM/scan.
- **OBSERVED:** load event for plugin-P with timestamp and Pod identity.
- **UNKNOWN:** unidentified components due to packed format or missing parser.

### 34.4. Quality Tasks

1. Record Syft tool version and input sources.
2. Check cataloger lists/configs for that version.
3. Never treat count differences as proof of tool error.
4. Reconcile output hashes against build/provenance.
5. Propose a plugin inventory record without **injecting P into the image rootfs SBOM out of scope**.
6. Record at least three uncertainties and owners needing follow-up.

**Passing criterion:** produce a correlation report without unioning all source/image/plugin packages into one "shipped in image" set.

## 35. Lab 8 — Release Gate When an Out-of-Inventory Plugin Is Detected

### 35.1. Tabletop Scenario

A production release has:

```text
App image index: I
AMD64 child: M1
ARM64 child: M2

Build BOM: source C with libs A, B
Image SBOM M1: Debian packages + /app/server
Image SBOM M2: Alpine packages + /app/server

Approved plugin:
  name: telemetry-codec
  digest: P1
  signer: trusted-publisher

Runtime observed on ARM64:
  /plugins/telemetry-codec.so
  hash: P2 (P2 != P1)
  source: unknown
  first seen: 2026-12-14T10:12:00Z

CI gate:
  scan only M1
  plugin allowlist checks file name, not content hash
```

Hashes are symbolic. Timestamps serve only this hypothetical scenario, not a real incident.

### 35.2. Minimum Findings

- ARM64 child `M2` lacks vulnerability/complete inventory evidence.
- Runtime plugin hash **differs** from approved digest `P1`.
- Source/signer of `P2` is unverified.
- Filename-only loader policy can be bypassed by swapped bytes.
- Unknown what `P2` did or whether secrets leaked.
- Sharing index `I` does not auto-approve plugin `P2`.

### 35.3. Redesigned Gate

```text
Build:
  verified source C + builder
  capture image index I and child M1/M2
  build BOM linked to each output binary

Assessment:
  require image SBOM + native tests on M1, M2
  require plugin P1 exact digest + signer + SBOM/CVE review
  require runtime loader checks signature/hash before load

Deployment:
  pin index digest I
  restrict writable plugin directories and egress
  admission policy for init/sidecars/volumes
  maintain approved plugin digest set per platform

Runtime:
  collect file-load hash + Pod UID/node/time
  if loaded artifact not approved: alert/contain
  periodically re-evaluate CVEs of I and P1
```

### 35.4. Decisions by Status

| Control | Status | Outcome |
|---|---|---|
| M1 SBOM | Present | Eligible for PASS if schema/coverage valid |
| M2 SBOM | MISSING | Block multi-platform release or withhold ARM64 |
| P1 signature | Verified | Does not approve P2 |
| P2 signer/source | UNKNOWN | Contain/review |
| Filename-only runtime loader policy | FAIL | Fix enforcement |
| Incident scope | Unknown | Triage Pod secrets/egress/other nodes |
| Rollback | Untested | Verify registry/plugin artifact retention |

### 35.5. Questions

1. Should P2's report be deleted to turn CI green? **No**, preserve evidence and fix the root cause.
2. What if P2 came from a legitimate release whose allowlist update lagged? **Still unapproved until reconciled**, requires approval/verification rather than assuming malware immediately.
3. If P2 loaded on an ARM64 node, is AMD64 guaranteed unaffected? **No**, check inventories and runtime events across both pools.
4. Does deleting the plugin file stop already loaded code? **Not guaranteed**; code may stay in process memory.
5. Does rebuilding image `I` automatically revoke plugin `P2`? **No**, if remote registries/plugin loaders still serve `P2`.
6. If vulnerability DBs change post-release, what should happen? **Re-evaluate inventory artifacts and patch/mitigate per policy**.

**Passing criterion:** articulate a release policy covering **images, plugin artifacts, and runtime drift** with transparent handling of missing evidence.

## 36. SBOM Verification Checklist for Bundled or Dynamically Loaded Software

### 36.1. Defining Subject and Point in Time

- [ ] Exact service, source commit, and build job identified.
- [ ] Final OCI index/manifest digest and registry repository confirmed.
- [ ] Runnable child manifests and `os/arch/variant` enumerated for multi-platform images.
- [ ] Image ID/config digest distinguished from registry manifest/index digest.
- [ ] Source/snapshot/tool/version/UTC timestamp recorded on every BOM.
- [ ] Source BOM, build BOM, image BOM, deployed inventory, and runtime observations separated.
- [ ] Build output binary hashes linked back to source/build dependency graphs.
- [ ] BOM schema validated for exact version; signatures/provenance verified per policy.
- [ ] Never assert all source dependencies are "contained in final image" by guesswork.

### 36.2. Bundling and Package Identity

- [ ] Frontend JS bundles/chunks linked to source/build mappings.
- [ ] Nested Java JARs, shaded/relocated classes, and app-server dependencies reviewed.
- [ ] Python wheels, zipapps, packed executables, and native extensions reviewed.
- [ ] Go/Rust/C/C++ build/link metadata extracted where available.
- [ ] Static libraries distinguished from dynamic `DT_NEEDED` dependencies.
- [ ] Plugins/loaders absent from main binary import lists evaluated.
- [ ] Hash/source/confidence recorded for unknown binary artifacts.
- [ ] Never infer package versions solely from filenames, SONAMEs, or symbols.
- [ ] Never treat empty package manager DBs in distroless/`scratch` as zero dependencies.
- [ ] Never execute untrusted executables or unpack dangerous archives on production hosts.
- [ ] Archive size/depth limits and resource quotas enforced during scans.

### 36.3. Runtime Acquisition and Deployment Scope

- [ ] Init containers and sidecar image digests inventoried separately.
- [ ] `emptyDir`, PVC, CSI, `hostPath`, and shared writable mounts reviewed.
- [ ] Catalog maintained for remote plugins with exact hashes and signer identities.
- [ ] Plugin loaders enforce approval prior to loading, not merely logging afterward.
- [ ] Runtime egress and plugin sources enforce tight allowlists.
- [ ] No arbitrary code fetched from unsigned/mutable `latest` tags in production.
- [ ] Injected APM/agents and CDN chunks mapped to exact deployment scope.
- [ ] Separate host kernel/runtime/driver inventory maintained if impacting workloads.
- [ ] No Secret values or private keys written into SBOMs or runtime evidence.
- [ ] Platform-specific plugin records and native compatibility tests maintained.
- [ ] Hot reloads/updates and out-of-allowlist plugin handling tested.
- [ ] Runtime observations include window, method, node, PID/workload identity, and gaps.

### 36.4. CVE/Risk Gates and Operations

- [ ] Vulnerability reports target exact SBOM subjects and record advisory DB version/timestamp.
- [ ] Vendor patches, forks/backports, and actual code reachability considered.
- [ ] VEX/`not_affected` statements carry valid evidence and exact subjects when used.
- [ ] Unknown/missing components never treated as PASS.
- [ ] Owners, approvers, and expiry dates assigned to all exceptions.
- [ ] Plugin/image signatures, trusted publishers, and release provenance verified.
- [ ] Registry retention preserves images, child blobs, and plugin artifacts for rollback.
- [ ] Artifact drift, runtime component drift, and risk drift monitored.
- [ ] Negative tests block plugins with invalid signers/digests.
- [ ] Runbooks exist for investigating runtime-loaded code absent from SBOMs.
- [ ] Production actually deploys verified image/plugin versions, not mutable tags.
- [ ] Code changes update BOMs, scans, tests, approvals, and rollout records.

## 37. Common Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| "An SPDX/CycloneDX-valid SBOM means complete." | Schema validity never guarantees discovery completeness. |
| "Library absent from SBOM means absent from executable." | May be bundled, shaded, statically linked, or obfuscated. |
| "Package in source lockfile means present in final image." | Dev-only or tree-shaken dependencies may not ship. |
| "One bundle file equals one component." | It can embed code from dozens of libraries. |
| "Minified JS has no CVEs because package names vanished." | Vulnerable code can still reside in the bundle. |
| "Source maps automatically prove package versions." | Must verify source/build/provenance and map generators. |
| "JS `import()` always downloads over the Internet." | May load local prebuilt chunks or remote assets depending on build/deployment. |
| "A Spring Boot JAR is the same as a shaded JAR." | Nested JARs keep some boundaries; shaded classes can erase Maven identities. |
| "`pom.properties` is always trustworthy." | Metadata can be missing or self-declared; reconcile with build. |
| "PyInstaller executables are plain ZIPs." | Onefile formats differ; use proper analyzers. |
| "`site-packages` from builder will be in final image." | Multi-stage/packing steps can alter or omit it. |
| "Static Go binaries have zero dependencies." | Modules and standard library code remain linked inside. |
| "`readelf -d` omits libX, so the app doesn't use libX." | Could be statically linked or loaded dynamically via `dlopen`. |
| "Everything ending in `.so` gets loaded." | File presence does not prove process loading. |
| "`/proc/pid/maps` is a permanent inventory." | Snapshot only; misses earlier loads/unloads. |
| "Plugin unseen in smoke test cannot execute." | Feature flags/tenants/error paths may stay untriggered. |
| "Hard-to-scan packed files are definitely malware." | Assess origin/trust/evidence rather than jumping from missing metadata. |
| "Hard-to-scan packed files are harmless." | `UNKNOWN` requires manual review and compensating controls. |
| "A scanner supporting JARs reads every nested/encrypted archive." | Depends on analyzer settings, depth, format, and size limits. |
| "Disable all decompression limits to boost coverage." | ZIP bombs and memory/disk exhaustion are real risks. |
| "Image digest I locks plugins fetched from URLs." | Only locks the image object; plugins need their own digests/policies. |
| "Plugin in registry means approved plugin." | Available differs from approved, downloaded, loaded, and executed. |
| "Valid plugin filename means valid binary." | Requires exact hash and trusted signature/origin. |
| "App image SBOM covers init containers/sidecars." | Those are distinct image artifacts requiring their own BOMs. |
| "`readOnlyRootFilesystem` blocks PVC plugins." | Writable volumes can still carry code; enforce mount/loader policies. |
| "Kubernetes Secrets must be copied into SBOMs for runtime inventory." | Never log secret values; manage via secrets infrastructure. |
| "Same OCI index digest means ARM64 and AMD64 run identical bytes." | Index selects distinct child manifests. |
| "One AMD64 SBOM suffices to verify ARM64." | Native libraries and plugins can differ by platform. |
| "`unknown/unknown` index entry is a new CPU." | Typically an attestation/metadata descriptor. |
| "Unioning source BOM and image BOM is always better." | Causes false positives via wrong scopes/relationships. |
| "CVE scanner reports zero findings, so zero CVEs exist." | DBs, coverage, identification, and reachability all have limits. |
| "VEX `not affected` means the library doesn't exist." | Inspect exact status/justification, subject, and evidence. |
| "Verified signature means zero vulnerabilities." | Signatures verify origin/integrity per policy, not security quality. |
| "Zero runtime alerts means zero dynamic code." | Sensors have observation windows and blind spots. |
| "Runtime-loaded file path suffices to identify package/version." | Same path can back different bytes. |
| "Deleting a plugin file stops loaded code immediately." | Process memory can retain mapped code; proper containment is required. |
| "SBOM unchanged means risk unchanged." | Advisories, vendor trust, and attack intelligence evolve. |
| "Re-scanning an old image fixes vulnerabilities." | Actual patching, rebuilding, redeploying, or mitigation is needed. |

## 38. Review Questions with Guided Answers

1. **What is an SBOM?** An inventory of software components and relationships with metadata matching a schema and generation method.
2. **Why can a schema-valid SBOM be incomplete?** Schemas validate representation, not discovery of all code.
3. **What is bundling?** Combining multiple modules/dependencies into a consolidated output artifact.
4. **How does minification complicate inventory?** Module/package names and boundaries can vanish.
5. **How does a shaded JAR differ from a nested JAR?** Shaded JARs relocate/merge classes; nested JARs preserve individual JAR entries.
6. **Does the source graph always match final runtime?** No, due to dev-only dependencies, tree-shaking, and multi-stage builds.
7. **Does an image holding only a static `server` contain zero third-party code?** No.
8. **What does `go version -m` help uncover?** Embedded Go build/module metadata when present.
9. **What should you do if Go build info is stripped?** Link provenance/source build graphs and document coverage gaps.
10. **What does `DT_NEEDED` show?** Dynamic libraries declared directly by the main ELF, not all plugins.
11. **Why is `dlopen` hard to inventory?** Plugins are selected dynamically at runtime and may not appear in ELF `NEEDED`.
12. **How do runtime downloads differ from build downloads?** Runtime bytes may be absent from the final OCI image.
13. **How do Kubernetes init containers matter?** They can populate executables into shared volumes before the app runs.
14. **Does an app image SBOM automatically cover sidecars?** No; sidecars are separate image artifacts.
15. **Is a read-only mounted plugin automatically trusted?** No; verify origin, hash, and signature.
16. **Is JS `import()` always a remote download?** No.
17. **If JS loads chunks from a CDN, where are they cataloged?** Deployment/CDN asset manifests + release integrity.
18. **Is a PyInstaller onefile executable always a plain ZIP?** No.
19. **Can `libfoo.so.1` alone prove patched version status?** No.
20. **Why hash the actual loaded file?** Paths and names do not lock content.
21. **Is `/proc/<pid>/maps` a complete history of all library loads?** No, primarily a snapshot of current mappings.
22. **If runtime testing never hits an endpoint, does that prove a plugin doesn't exist?** No.
23. **Why are JIT/anonymous memory apps hard to inventory?** They lack direct file-to-package mappings.
24. **How should a scanner classify encrypted archives lacking metadata?** `UNKNOWN`/`MANUAL_REVIEW`.
25. **Should untrusted archives be unpacked directly on hosts?** No; use resource-quota sandboxes.
26. **Can source SBOMs serve as final-image BOMs?** Not without correlating to build output.
27. **Can PURLs/versions be guessed from bundled code?** Never; evidence is required.
28. **Do two differing Syft scans always indicate a bug?** Not necessarily; source/image catalogers and scopes differ.
29. **What is the risk of blindly overriding Syft catalogers?** Missing entire ecosystems/packages.
30. **What is a trustworthy package metadata source for Go?** Build info/provenance when verified.
31. **Can one index digest `I` point to two distinct child binaries?** Yes.
32. **Is plugin `P` on amd64 automatically identical to `P` on arm64?** No; platform-specific hashes are needed.
33. **Is an `unknown/unknown` attestation entry a runtime platform?** Not by default.
34. **Does "plugin available" equal "approved"?** No.
35. **Does "approved" equal "loaded"?** No.
36. **Does "loaded" equal "executed on every request"?** No.
37. **What is needed to prove a plugin was not swapped?** Exact digest/signature verification enforced along the load path.
38. **If an image SBOM omits external plugin `P`, is the image SBOM wrong?** No if `P` lives outside the image, though deployment inventory is incomplete without `P`.
39. **Can VEX find hidden dependencies?** No; VEX communicates vulnerability impact from existing evidence.
40. **Can a new plugin invalidate an existing `not_affected` VEX?** Yes, if the plugin changes scope or reachability.
41. **What is risk drift?** Advisory/threat intelligence changing even while artifact bytes remain fixed.
42. **What is component drift?** Runtime executing code/plugins outside the approved inventory.
43. **What is artifact drift?** Running image/plugin digest differing from the approved release.
44. **Does one hash of a multi-module bundle name all modules inside?** No.
45. **Why maintain build-to-output binary hash mappings?** To bind source/build BOMs to exact shipped bytes.
46. **Can keeping only tag `stable` prove artifact identity?** No; tags are mutable.
47. **What does a positive runtime trace prove?** The file/module was observed within that window and scope.
48. **What does a negative runtime trace prove?** Unobserved during that window, not permanent absence.
49. **Does plugin monitoring replace SBOMs?** No; it supplements runtime visibility.
50. **What closes the gap best when dynamic plugins are unnecessary?** Prohibit runtime fetching/execution of arbitrary code; rebuild immutable images.
51. **What is needed when dynamic plugins are mandatory?** Approved registries, digests/signatures, plugin BOMs/scans, loader enforcement, and runtime audits.
52. **Can an app image with `readOnlyRootFilesystem` still load new code from a volume?** Yes, if the volume is writable.
53. **Should raw tokens go into BOMs to document runtime config?** No.
54. **What should you do when a plugin hash outside the allowlist loads?** Triage/contain, preserve evidence, check origin and incident scope.
55. **Why is merely deleting the plugin file insufficient remediation?** Code may persist in memory, and root sources/policies remain unfixed.
56. **What is the final lesson goal?** Understand SBOMs by **artifact + scope + time + evidence**, and supplement properly with runtime/plugin metadata.

## 39. References and Conclusion

Verify tool behavior against **exact versions of Docker, Kubernetes, SPDX/CycloneDX, Syft, compilers, bundlers, and scanners**. Never treat illustrative package versions as current:

- [CISA — Software Bill of Materials](https://www.cisa.gov/sbom) — SBOM context, usage, and supply-chain visibility.
- [SPDX Specification](https://spdx.dev/specifications/) — BOM models, packages/files, and relationships.
- [CycloneDX Specification](https://cyclonedx.org/specification/overview/) — BOM components, dependencies, evidence/relationships per schema.
- [CycloneDX — Vulnerability Exploitability eXchange](https://cyclonedx.org/capabilities/vex/) — vulnerability impact statements and justifications.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifests, indexes, configs, and layers.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — content-addressed artifact distribution.
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — distinct build/runtime artifacts.
- [Docker — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/) — architecture-specific child images.
- [Docker Buildx — imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/) — image indexes and manifests.
- [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/) — provenance/SBOM attestations and image metadata.
- [Syft](https://github.com/anchore/syft) — software package catalogers and SBOM generation.
- [Syft — Package Catalogers](https://oss.anchore.com/docs/guides/sbom/catalogers/) — catalogers by input and configuration.
- [Syft — Configuration Reference](https://oss.anchore.com/docs/reference/syft/configuration/) — parser/cataloger settings and archive limits.
- [Syft — Go Support](https://oss.anchore.com/docs/capabilities/go/) — Go build/module metadata extraction.
- [Grype](https://github.com/anchore/grype) — vulnerability matching against images/SBOMs.
- [Trivy Documentation](https://trivy.dev/latest/docs/) — image/SBOM vulnerability scanning and mode limitations.
- [Webpack — Code Splitting](https://webpack.js.org/guides/code-splitting/) — chunks and dynamic imports during bundling.
- [Maven Shade Plugin](https://maven.apache.org/plugins/maven-shade-plugin/) — class relocation/shading and JAR contents.
- [Python importlib](https://docs.python.org/3/library/importlib.html) — dynamic imports.
- [PyInstaller — Operating Mode](https://pyinstaller.org/en/stable/operating-mode.html) — one-file/frozen Python executables.
- [Go Command — Embedded Build Info](https://pkg.go.dev/cmd/go#hdr-Print_Go_version) — `go version -m`.
- [Kubernetes — Init Containers](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/) — init workloads before app startup.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — shared/ephemeral/persistent volume scopes.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image digests, runtime pulls, and platforms.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — privilege/UID/rootfs controls.
- [Sigstore — Verify Signatures](https://docs.sigstore.dev/cosign/verifying/verify/) — signing identity/trust verification.
- [SLSA Framework](https://slsa.dev/) — build provenance and trusted output identity.

### 39.1. Closing Mental Model

```text
SOURCE:
    manifests, lockfiles, dependency graph
          ↓
BUILD:
    bundler/compiler, shading, static linking, transformation
          ↓
FINAL IMAGE:
    OCI digest + files + OS packages + identifiable binaries
          ↓
ARTIFACT SBOM:
    discovered components with known coverage/unknowns
          │
          ├── Deployment: init/sidecars, CSI/PVC, node/driver
          └── Runtime: dynamic imports, dlopen, plugin download, CDN
                            ↓
    Linked plugin/deployment/runtime evidence
                            ↓
    CVE/license/VEX + provenance/signature + release policy
                            ↓
    Monitoring: unexpected code, component drift, risk drift, IR
```

### 39.2. Three Concluding Principles

**First: never mistake "observed" for "everything that can exist."** An image SBOM describes artifacts within what tooling can collect. A runtime trace describes what was observed. Both carry blind spots, so document timestamps, platforms, and methods.

**Second: gather evidence before assigning package identity.** For bundles, shaded JARs, static executables, or encrypted plugins, use source/build graphs, output hashes, trusted provenance, and safe static analysis. When gaps remain, `UNKNOWN/PARTIAL` is far better than a fabricated version.

**Third: code outside the image needs independent policies and inventory.** Init/sidecar binaries, volume-mounted or network-fetched plugins, and CDN assets have distinct lifecycles. Pinning the image digest does not pin those artifacts; enforce plugin registry/publisher trust, digest verification, deployment references, runtime telemetry, and revocation/rollback capabilities.

**Conclusion:** **An SBOM is a scoped inventory shaped by its generation method, not a guarantee of every line of code that has run or will run.** With bundled or dynamically loaded software, DevSecOps must connect **source/build evidence → final image digest/child platform → SBOM coverage → bundled output hashes → plugin provenance/digests → deployed/runtime observations → CVE/VEX policies → monitoring and incident response**. By articulating these limits openly and blocking unauthorized code loading, organizations unlock real SBOM value without creating false confidence in container security.

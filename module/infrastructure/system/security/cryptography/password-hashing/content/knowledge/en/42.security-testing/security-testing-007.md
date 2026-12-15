# Test dependency vulnerability: testing dependency vulnerabilities in password hashing systems

## 1. Why do dependency vulnerabilities affect password security?

A secure password hashing system depends on many components outside the login code itself: Argon2id/bcrypt/scrypt/PBKDF2 libraries, runtimes, native bindings, underlying cryptographic libraries, verifier format parsers, package managers, build images, and release pipelines. A flaw in any of these components can weaken password verifier generation or verification, leak data, bypass authentication, or cause service outages.

The **"Test dependency vulnerability"** lesson belongs to the **Security Testing** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module focuses on storing and verifying passwords securely against **offline guessing** risks, distinguishing password hashing from standard encryption, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, practicing salting, tuning computational costs, upgrading hashes, and protecting the login flow.

For example, an application may call the Argon2id API properly, yet the installed package has a bug handling edge-case inputs. Or a high-level Python package has no direct advisory, yet its binary wheel links an affected native library. Even a seemingly harmless package in a lockfile can pull in an outdated transitive dependency.

> **Principle:** Dependency testing must identify exactly what is built and deployed, check every component against trusted advisories, assess exploitability based on how the application actually uses it, update dependencies in a controlled manner, and re-verify authentication behavior. A "zero CVEs found" report does not by itself prove the system is secure.

### Learning objectives

After this lesson, you will be able to:

1. Inventory direct dependencies, transitive dependencies, native libraries, runtimes, and base images of a password/auth stack.
2. Read lockfiles, SBOMs, and advisories to determine exact packages and versions in use.
3. Use SCA scanners and vulnerability databases to detect packages with published vulnerabilities.
4. Distinguish affected versions, fixed versions, vulnerable code paths, and exploitability.
5. Prioritize remediation by severity, exposure, reachability, and impact on authentication.
6. Spot supply-chain risks such as typosquatting, dependency confusion, maintainer takeovers, and tampered artifacts.
7. Verify signatures, provenance, checksums, lockfile integrity, and package sources.
8. Upgrade dependencies safely, test compatibility with legacy verifiers, and maintain rollback plans.
9. Enforce CI/CD security gates with transparent exceptions, expirations, and owners.
10. Monitor dependencies across runtimes, containers, and production artifacts.

## 2. What is a dependency in a password hashing system?

A dependency is any package, library, module, binary, or service an application relies on to build or run. Distinguish among:

| Category | Example in an auth system | Why it must be inventoried |
| --- | --- | --- |
| **Direct dependency** | Argon2id/bcrypt package, auth framework, JWT library | Declared directly by the app and invoked explicitly |
| **Transitive dependency** | Parser, encoding, or crypto helper packages pulled in by a KDF library | Can contain vulnerabilities even when undeclared by the app |
| **Native binding/library** | C extensions, Rust/C/C++ bindings, OpenSSL or system libraries | Memory safety, ABI, or crypto implementation flaws affect runtime |
| **Runtime/platform** | Python/Node/JVM, libc, OS crypto providers | Executes application code or supplies underlying primitives |
| **Build/test dependency** | Compilers, code generators, test runners, plugins | Can tamper with source/artifacts even outside the runtime graph |
| **Container/base image** | OS packages, runtime images, CA bundles | Can introduce CVEs outside the language package manager |
| **Build action/tooling** | CI actions, plugins, package registry clients | Can alter artifacts, steal secrets, or compromise pipelines |
| **External service** | KMS, secret managers, identity providers | Not a package, yet an operational dependency of password verification |

### 2.1. Direct dependencies are not the full dependency tree

For example, an application declares an Argon2 binding package. That package may pull in helper packages, native extensions, and system libraries. Inspecting only direct manifests misses what actually executes.

A package may be:

- Imported directly in source code;
- Present strictly as a transitive dependency;
- Included only in dev/test/build groups;
- Installed via the OS package manager instead of a language package manager;
- Copied into the container from a build stage;
- Present in the production artifact while absent from the current lockfile.

### 2.2. Both build and runtime dependencies carry risk

Build dependencies may never ship in the production image, yet still have access to CI secrets, source code, and signing credentials. A malicious build package can tamper with artifacts prior to signing. Runtime dependencies can be exploited while the service processes passwords or login requests.

Therefore, SCA must scan both **source/build environments** and **the actual deployed artifact**, prioritizing based on each component's reachability and privileges.

## 3. Threat model for password hashing dependencies

Dependency vulnerabilities can cause a range of impacts:

| Impact | Example | Consequence |
| --- | --- | --- |
| **Authentication bypass** | Verify/parser bug causes wrong candidates to be accepted | Account takeover |
| **Verifier disclosure** | Memory leak or debug endpoint exposes encoded hashes | Offline password guessing |
| **Weak cryptographic behavior** | Salt/nonce/randomness broken or weak primitive used | Reduced guessing resistance or forgery |
| **Timing side channel** | Non-constant-time comparison in secret-handling code | Information leakage via timing |
| **Denial of service** | Parser/KDF accepts abnormal costs or allocates huge buffers | CPU/RAM exhaustion, login outage |
| **Memory corruption** | Native binding suffers buffer overflow/use-after-free | Crash, code execution, or data leak |
| **Supply-chain compromise** | Package maintainer account hijacked to push malicious release | Arbitrary code execution in build/runtime |
| **Secret exfiltration** | Install script reads tokens/KMS credentials | Exposure of signing keys, peppers, or production secrets |
| **Integrity failure** | Artifact or dependency swapped after scanning | Deployed code differs from inspected code |
| **Availability failure** | Update breaks ABI/format compatibility | Passwords fail to verify; logins break |

### 3.1. Identifying trust boundaries

For every dependency, ask:

- Does it execute at build time, test time, or production runtime?
- Does it process candidate passwords, encoded verifiers, salts, peppers, or tokens?
- Can it read environment variables, filesystems, networks, or CI secrets?
- Does it run inside a process permitted to read credential databases or call KMS?
- Can its inputs be controlled by users or attackers?
- If compromised, could an attacker tamper with artifacts or steal signing credentials?

A parser reading PHC strings from a database may process records created by legacy migrations or backup restores. If the parser fails to bound cost parameters, an attacker might trigger DoS even when submitting wrong candidate passwords.

## 4. Dependency inventory and lockfiles

Before scanning, establish the **exact packages, versions, sources, and dependency graph** of the build under evaluation.

### 4.1. Manifests and lockfiles

| Ecosystem | Common manifest | Common lock / resolution file |
| --- | --- | --- |
| Python | `pyproject.toml`, `requirements.in`, `setup.cfg` | `uv.lock`, `poetry.lock`, pinned `requirements.txt`, `pip-tools` output |
| Node.js | `package.json` | `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock` |
| Java/JVM | `pom.xml`, Gradle build files | Dependency lock/verification metadata per build tool |
| Go | `go.mod` | `go.sum` |
| Rust | `Cargo.toml` | `Cargo.lock` |
| .NET | Project files | `packages.lock.json` or resolved assets |
| OS/container | Dockerfile / base image | Image digest, OS package inventory, SBOM |

A manifest specifies dependency constraints; a lockfile records resolved exact versions. A range like `>=1.0` does not tell you which exact version went into a given build.

### 4.2. Why commit lockfiles?

Lockfiles enable:

- Reproducible builds with identical dependency graphs;
- Reviewing exact version and transitive dependency diffs;
- Scanners matching exact package/version pairs;
- Catching unexpected newly introduced packages;
- Preventing resolvers from picking a different release on the next build.

A lockfile alone does not prove packages are safe. An attacker can modify both the manifest and lockfile or slip a malicious package into the graph. Review diffs, verify integrity/sources, and scan final artifacts.

### 4.3. Inspecting lockfile diffs

When a PR updates dependencies, review:

1. Which direct packages changed?
2. Which transitive dependencies were added, removed, or changed version?
3. Did any package keep the same name while switching registries or sources?
4. Were new install/build scripts introduced?
5. Are there unexpected binary/native wheels for other platforms?
6. Are there unusual changes in license, maintainer, or repository URL?
7. Was any package swapped for a fork or lookalike name?
8. Did algorithms, verifier formats, defaults, or input semantics change?

Never review only the top-level version line. A minor bump can pull in dozens of transitive changes.

## 5. Software Composition Analysis (SCA)

**SCA** encompasses techniques for inventorying dependencies and matching packages/versions against vulnerability, license, or policy databases. Scanners can inspect manifests/lockfiles, SBOMs, filesystems, or container images.

### 5.1. Types of checks

| Check type | Objective | Example finding |
| --- | --- | --- |
| Dependency inventory | List packages, versions, and transitive trees | Native bcrypt binding present in runtime |
| Vulnerability matching | Compare versions against advisories | Installed version falls within affected range |
| License policy | Detect disallowed licenses | New dependency introduces a restricted license |
| Malware/package reputation | Spot malicious package indicators | Typosquatting or suspicious release activity |
| SBOM comparison | Compare inventories across builds/releases | Artifact contains package absent from approved SBOM |
| Container scanning | Scan OS and application packages | Vulnerable OpenSSL/libc inside image |
| Reachability analysis | Estimate whether vulnerable code is callable | Affected parser function called on login path |

### 5.2. Python scanning example

For a Python project with a lockfile or pinned requirements, you can use `pip-audit`:

```bash
# Scanner installed from a pinned tool image or virtualenv.
pip-audit -r requirements.txt
```

If the project uses Poetry, `uv`, or a custom virtual environment, use the mode and input supported for that exact lockfile or environment. Avoid scanning a different requirements file than the one CI builds from.

### 5.3. Node.js scanning example

```bash
npm ci
npm audit
npm audit --json
```

`npm ci` installs strictly from the lockfile for reproducible CI builds. `npm audit` checks the dependency tree against npm's advisory source. Never run `npm audit fix --force` automatically in production pipelines without reviewing major version bumps and compatibility.

### 5.4. Filesystem and container scanning example

```bash
trivy fs --scanners vuln .
trivy image registry.example.invalid/auth-service:build-tag
```

Scanning source filesystems and container images covers different scopes. Image scanning catches OS packages and dependencies bundled into the final artifact. Record results against immutable image digests rather than mutable tags.

### 5.5. Scanner limitations

Scanners may:

- Fail to distinguish internal vs. public registries;
- Miss vendored/manually copied dependencies or native libraries lacking metadata;
- Report false positives on vendor forks or backported patches;
- Not know whether vulnerable code paths are actually called;
- Miss cryptographic logic flaws that lack published advisories;
- Not verify package release authenticity;
- Only know advisories published up to the database update timestamp.

Therefore, SCA is only one testing layer. Pair it with code review, SBOMs, provenance checks, code-path analysis, and behavioral testing.

## 6. SBOM: knowing exactly what an artifact contains

A **Software Bill of Materials (SBOM)** is a structured inventory of software components in an application or artifact. Common formats include SPDX and CycloneDX.

SBOMs help when:

- A new CVE drops and you must find every release/image containing the affected package;
- Transitive packages are renamed or vendor-backported;
- Multiple services share a cryptographic library;
- You need proof that the scanned artifact matches the deployed artifact;
- You need an inventory of OS packages, native components, and dependencies absent from app manifests.

### 6.1. Bind SBOMs to exact artifacts

Do not generate only one generic SBOM for a repository. Generate an SBOM per **specific build artifact or container image**, recording:

- Artifact digest;
- Build ID and source commit;
- Generation timestamp;
- SBOM generator tool and version;
- Package name, version, and ecosystem;
- Dependency relationships where available;
- Package URL (PURL) or equivalent identifier;
- License and supplier metadata where available;
- Signature/attestation binding the SBOM to the artifact.

### 6.2. SBOM generation example

```bash
syft dir:. -o cyclonedx-json=sbom.cdx.json
syft registry:registry.example.invalid/auth-service@sha256:IMAGE_DIGEST -o spdx-json=release.spdx.json
```

These commands are syntax examples; verify your installed Syft version and authorized image sources. An SBOM generated from a source directory can differ from the final container image SBOM, so one cannot substitute for the other.

### 6.3. Diffing SBOMs between releases

When shipping a new release, check:

- Which dependencies were added?
- Which dependencies were removed?
- Which versions changed?
- Are any packages missing known sources or checksums?
- Were any new native components added?
- Does the SBOM match the exact deployed artifact digest?

Any unexpected new package requires explanation before release, even if scanners report zero CVEs for it.

## 7. Reading advisories and determining affected versions

An advisory typically includes:

- Identifier (CVE, GHSA, OSV ID, or vendor ID);
- Package ecosystem and name;
- Affected version ranges;
- Fixed version or workaround;
- Vulnerability description and exploitation conditions;
- Severity/CVSS vector;
- References, patches, commits, or release notes;
- Publication and update timestamps.

### 7.1. Never compare versions with string sorting

Versions may include pre-releases, epochs, build metadata, vendor suffixes, or backports. Lexical string comparison such as `"1.10" < "1.9"` is wrong. Use an ecosystem-aware version parser and read the advisory's exact affected ranges.

### 7.2. Fixed versions and workarounds

| Status | Meaning |
| --- | --- |
| Clear fixed version | An upstream release includes the patch |
| Patch/backport | Vendor backported the fix into an older branch |
| Workaround | Reduces exploitation conditions while vulnerable code may remain |
| No fix available | Must isolate, reduce exposure, or replace the dependency |
| Advisory withdrawn/disputed | Review rationale and authoritative sources before closing finding |

Never assume a higher version number is always safer. Vendors may backport fixes to older branches; conversely, newer releases can introduce regressions or new vulnerabilities.

## 8. Triage: severity and exploitability

Not every high-CVSS finding carries equal priority across all apps. Conversely, never dismiss a finding just because a scanner labels it a "dev dependency" if that package accesses CI secrets or shapes build artifacts.

### 8.1. Triage questions

1. **Affected?** Does the resolved version strictly fall inside the affected range?
2. **Present?** Is the package actually included in the running build/artifact/runtime?
3. **Reachable?** Can application code paths or build pipelines invoke the vulnerable code?
4. **Attacker control?** Can attackers control inputs reaching the vulnerable function?
5. **Privileges?** What permissions does the package run with, and which secrets can it read?
6. **Exposure?** Does the component have public endpoints, network reachability, or external build triggers?
7. **Impact?** Could it bypass password verification, leak verifiers, expose peppers, achieve RCE, or cause DoS?
8. **Exploitation evidence?** Are public exploits, active exploitation, or vendor alerts reported?
9. **Fix?** Is a compatible fixed release or vendor-supported workaround available?
10. **Compensating controls?** Can risk be temporarily reduced via input bounds, isolation, or disabling code paths?

### 8.2. CVSS, EPSS, and known exploitation

- **CVSS** describes technical severity vectors, not your deployment's actual risk.
- **EPSS** estimates statistical exploitation probability; it is a prioritization signal, not proof of active attack.
- **Known exploited catalogs** and vendor/agency alerts indicate active real-world exploitation.
- **Reachability/exposure** determines whether your application provides the necessary conditions.

Combine these signals with internal context. Never use a raw CVSS score alone as the sole justification to patch or suppress.

### 8.3. Triage examples in a password service

| Hypothetical finding | Context | Handling priority |
| --- | --- | --- |
| Parser bug in KDF package called on DB verifiers | Login path handles records that could come from restores/edits | High; validate cost, patch quickly, test malformed verifiers |
| RCE bug in build plugin running only on fork PRs | CI job holds signing token access | High; isolate untrusted builds and remove secrets from untrusted jobs |
| CVE in test formatter absent from runtime image | Runs strictly in isolated test environments | Still track per policy, but prioritize below runtime auth paths |
| Flaw in native crypto library inside production base image | Auth process links that library | High; rebuild image, verify ABI and KDF regressions |
| False positive due to vendor backport | Older package version with backported patch | Verify via vendor bulletin, package metadata, and evidence |

### 8.4. Reachability does not justify skipping inventory

Static reachability tools can miss dynamic imports, reflection, plugins, native calls, or runtime configuration. If concluding "not reachable," preserve evidence:

- Call graphs and source locations;
- Build profiles and feature flags;
- Runtime configuration;
- Tests or instrumentation proving the path is uncalled;
- Deployment scope and review expiration date.

If plugins, configuration flags, or build scripts can enable the package, re-evaluate the threat model rather than relying on `grep` for imports.

## 9. Dependencies specific to password hashing

A flaw in a KDF package can undermine credential security directly. During triage, inspect these specifics:

### 9.1. Argon2id

Verify:

- Does the library implement the policy-approved Argon2id variant and version?
- Does the PHC parser bound length, field count, and cost parameters?
- Can an attacker control memory/time/parallelism via stored verifiers?
- Are salts generated via CSPRNG with adequate length?
- Do native bindings have memory-safety or ABI bugs?
- Does `verify` clearly return mismatch and handle malformed hashes separately?
- Does upgrading the library change encoded formats or behavior?

### 9.2. bcrypt

Verify:

- Does the package use a maintained implementation from a trusted publisher?
- Are prefix and cost parsing safe?
- Can abnormal costs cause CPU exhaustion?
- Is the 72-byte input handled consistently with the version that created legacy verifiers?
- Does upgrading change rejection vs. truncation behavior for long inputs?
- Are native extensions or underlying crypto backends kept updated?

### 9.3. scrypt

Verify:

- Are `N`, `r`, `p`, and `dkLen` validated before allocating resources?
- Is an explicit memory limit enforced?
- Does the native implementation suffer integer overflows or allocation bugs?
- Can large inputs or abnormal parameters OOM the process?
- Do runtime versions differ on `maxmem` defaults or exceptions?

### 9.4. PBKDF2

Verify:

- Is the PRF/HMAC algorithm on the allowlist?
- Do iterations and `dkLen` enforce policy minimums and maximums?
- Are salts and encodings parsed accurately?
- Does the implementation rely on an affected OpenSSL/provider or crypto backend?
- Can APIs accidentally fall back to low default iterations or deprecated digests?

### 9.5. CSPRNG, constant-time, and parsers

KDF packages are not the only sensitive components. Inspect dependencies handling salt generation, random tokens, digest comparison, encoding, and parsing:

- Do salts/API keys use the runtime/library CSPRNG properly?
- Never use simulation PRNGs or timestamps for secrets;
- Are digest/token comparisons implemented with appropriate constant-time APIs?
- Do parsers avoid truncating strings, skipping fields, or accepting duplicate parameters?
- Do encoding, base64, and UTF-8 behaviors match between enrollment and verification?
- Does error handling avoid turning parse failures into matches or fallbacks?
- Are zeroization/memory lifetimes evaluated realistically for the runtime?

### 9.6. Crypto APIs and defaults

A CVE-free package can still be misused. Review:

- Do default costs meet policy?
- Does the API auto-generate salts or require callers to supply them?
- Does `verify` validate full versions and parameters?
- Are legacy algorithms used via defaults or compatibility modes?
- Do overloaded APIs risk callers picking SHA-1 or an unintended mode?
- Are input bytes and Unicode handled consistently?

Dependency scanners catch published advisories; code reviews and behavioral tests catch misconfigurations and API misuse.

## 10. Native libraries and runtimes

Python, Node, and JVM packages frequently invoke native code or rely on system libraries. Examples:

- Python packages with C extensions or binary wheels;
- Node packages with native addons;
- JVM providers using native crypto backends;
- Linux images containing OpenSSL, libc, libstdc++, or OS packages;
- Runtimes providing PBKDF2, scrypt, or TLS primitives.

### 10.1. Why source scanning alone is insufficient

Source repositories rarely contain runtime binaries. Scanners reading only manifests can miss libraries copied into images during build stages or installed via OS package managers.

### 10.2. Scanning the final image

Your pipeline should scan:

1. Source/lockfiles prior to build;
2. Build environments and build tools;
3. The final container image;
4. Signed artifacts prior to deployment;
5. Runtime inventories if packages are installed dynamically.

Record image digests so scan results are never confused with a mutable tag later reassigned to another image.

### 10.3. Runtime drift

If production installs packages dynamically after container startup or hosts are patched manually, artifact scans diverge from runtime reality. Prefer immutable images deployed by digest; if runtime installs occur, maintain runtime inventories and scans.

## 11. Supply-chain attacks and package integrity

Dependency risks go beyond accidental bugs in published code. Attackers can inject malicious code into packages or build pipelines.

### 11.1. Common attack vectors

| Attack vector | Description | Mitigation |
| --- | --- | --- |
| **Typosquatting** | Package name mimics a popular library | Allowlists/namespaces, review package sources and maintainers |
| **Dependency confusion** | Resolver fetches a public package matching an internal name | Private namespaces, registry priority, and source pinning |
| **Maintainer account takeover** | Maintainer account compromised to publish trojanized release | MFA, release provenance, monitor unusual releases |
| **Compromised release** | Registry artifact differs from reviewed source | Verify signatures, provenance, and checksums |
| **Malicious install script** | Install-time script steals secrets or alters environment | Restrict lifecycle scripts, isolate builds, withhold secrets |
| **Repo compromise** | Source/release workflow tampered with | Protected branches, reviews, signed commits/tags, CI hardening |
| **Registry compromise** | Package artifacts swapped or metadata altered | Trusted registries, integrity verification, immutable artifacts |
| **Build tool compromise** | Plugin/compiler/action alters output | Pin action/tool versions, provenance, and isolated builders |

### 11.2. A package name does not prove origin

A package named like an official library does not guarantee official authorship. Inspect:

- Registry/namespace;
- Repository URL;
- Publisher/maintainer;
- Package URL and ecosystem;
- Release history;
- Install scripts;
- Signatures/provenance;
- Checksums or integrity hashes in lockfiles;
- Unusual diffs between releases.

### 11.3. Install scripts

Install/build scripts execute with the CI user's privileges. Never expose production secrets to jobs installing untrusted dependencies. In ecosystems supporting lifecycle scripts:

- Review new or modified scripts;
- Run inside isolated sandboxes/containers;
- Never expose signing keys, cloud tokens, or peppers;
- Restrict unnecessary network egress;
- Use caches with provenance and scoped write permissions;
- Never run scripts from untrusted pull requests in jobs holding publish credentials.

## 12. Signatures, checksums, and provenance

These concepts answer distinct verification questions:

| Mechanism | Question answered | What it does not prove |
| --- | --- | --- |
| **Checksum / integrity hash** | Does the artifact match a known checksum? | Who built it, or whether the code is safe |
| **Digital signature** | Was the artifact/metadata signed by a trusted key? | That the code inside is bug-free |
| **Build provenance / attestation** | Which source and build process produced the artifact per signed claim? | That the source or builder itself was never compromised |
| **SBOM** | Which components does the artifact declare? | That zero unknown flaws or trojans exist |

### 12.1. Lockfile integrity

Several ecosystems store archive checksums/integrity hashes inside lockfiles. Package managers use them to catch swapped archives. Protecting lockfiles and reviewing diffs is mandatory; if an attacker edits both the lockfile and source of truth in the same PR, checksums inside that PR are not an independent trust anchor.

### 12.2. Artifact provenance

A solid pipeline binds together:

- Source commit/repository;
- Builder identity;
- Build workflow/version;
- Dependency lock/SBOM;
- Artifact digest;
- Test and scan results;
- Signatures/attestations;
- Target deployment environment.

Production should deploy only artifacts built and verified by trusted pipelines. Never rebuild after scanning and deploy the un-scanned result without re-scanning and re-attesting.

### 12.3. Do not confuse package signatures with code review

A valid signature proves the artifact came from a key trusted by policy. If that signing key is stolen or a maintainer ships malicious code, the signature remains valid. Protect signing keys, review releases, verify provenance, and inspect behavior.

## 13. Vulnerability databases and advisory feeds

SCA tools typically query multiple advisory feeds:

- CVE/NVD;
- GitHub Security Advisories;
- OSV database;
- Vendor security bulletins;
- Distribution-specific security trackers;
- Ecosystem registry advisories.

### 13.1. Why can scanners disagree?

- One feed has not ingested a newly published advisory yet;
- Forked/backported packages carry version strings that obscure patches;
- Ecosystems format package names or versions differently;
- Affected version ranges in advisories are updated over time;
- CVEs are disputed or withdrawn;
- One scanner uses an outdated database snapshot;
- Package aliases or PURLs fail to match.

When two scanners disagree, never cherry-pick the less severe result blindly. Check the authoritative upstream vendor/maintainer advisory, actual installed version, and build evidence.

### 13.2. Timestamp scan data

Reports should record:

- Scanner name and version;
- Vulnerability database/feed timestamp;
- Scan execution timestamp;
- Source commit or artifact digest;
- Lockfile/SBOM hash;
- Policy version;
- Active suppressions/exemptions.

An old scan does not certify an artifact against vulnerabilities disclosed after the scan date.

## 14. Safe remediation workflow

Never blindly run "fix all" and deploy immediately. Dependencies on password/auth paths require compatibility testing.

### 14.1. Remediation steps

1. **Confirm:** verify the exact affected package, ecosystem, version, and artifact.
2. **Triage:** assess severity, reachability, exposure, privileges, exploitation evidence, and impact.
3. **Choose fix:** select a maintainer fixed release/backport or vendor-supported workaround.
4. **Review diff:** check transitive updates, API/default changes, scripts, licenses, and provenance.
5. **Reproduce:** build synthetic fixtures/tests simulating the vulnerable condition when safe and feasible.
6. **Patch:** update dependencies and lockfiles under review.
7. **Test:** run unit, integration, regression, compatibility, performance, and security tests.
8. **Build:** produce a fresh artifact, new SBOM, scan, and sign/attest.
9. **Deploy:** roll out via canary/staged deployment while monitoring login errors and resources.
10. **Verify:** rescan the deployed artifact, confirm fixed versions, and verify the vulnerable path is closed.
11. **Document:** close findings with evidence, commit, artifact digest, and owner.

### 14.2. Selecting upgrade versions

Prefer:

- Fixed versions designated by maintainers/vendors;
- Vendor-supported patches/backports;
- Actively maintained versions compatible with your runtime;
- Releases with trustworthy provenance and sources;
- Updates that avoid pulling in unvetted transitive risks.

Avoid:

- Guessing a version that "looks newer";
- Installing packages from unverified forks;
- Disabling scanners to make pipelines green;
- Applying untested version overrides;
- Upgrading only direct packages while leaving transitive ones vulnerable;
- Manually patching binaries inside containers without updating SBOMs/inventories.

### 14.3. Temporary workarounds

When no fixed release exists, consider:

- Disabling the affected feature or code path;
- Blocking malicious input patterns at gateways or application boundaries;
- Restricting network access or process privileges;
- Separating the workload from secrets or signing credentials;
- Reducing exposure or restricting callers;
- Pinning to a vendor-supported backport;
- Migrating to a maintained alternative implementation.

Every workaround requires an owner, expiration date, tests, and removal criteria. Input validation alone cannot always stop memory corruption or bugs deep inside native libraries.

## 15. Regression tests after upgrading dependencies

Upgrading crypto packages can alter APIs, encoded formats, cost defaults, exception types, or input boundaries. Test both **the patched flaw** and **backward compatibility of authentication**.

### 15.1. KDF compatibility tests

- Correct passwords still MATCH legacy verifiers;
- Wrong passwords still MISMATCH legacy verifiers;
- Newly generated verifiers verify cleanly;
- New salts remain unique;
- Formats/PHC/modular crypt strings parse accurately;
- Parameters/costs are not silently downgraded;
- Legacy algorithms remain handled per transition policy;
- Rehashing occurs strictly after MATCH;
- CAS conflicts do not overwrite recently reset passwords;
- Errors in parsers or dependencies never fall back to weaker checks.

### 15.2. Library behavior tests

Explicitly verify:

- Exception types thrown on wrong passwords;
- Exception types thrown on malformed verifiers;
- Handling of oversized and Unicode inputs;
- Parser handling of duplicate or unknown parameters;
- Changes in default costs or API defaults;
- Constant-time comparison paths where documented;
- Memory allocation and concurrency behavior;
- Native wheel, platform, and ABI compatibility;
- KMS/pepper adapter behavior;
- Transitive dependencies and runtime shared libraries.

### 15.3. Golden test vectors

Golden vectors catch unintended behavioral shifts:

- Encoded verifier fixtures generated by older library versions;
- Matching and mismatching passwords for each fixture;
- Expected parsed metadata;
- Expected verification outcomes;
- Expected rejections for malformed or unsupported versions.

Never use production passwords or production verifiers as test vectors. Generate verifier fixtures from synthetic inputs and record exact algorithm, version, and cost metadata.

### 15.4. Never assert new hash strings equal old hash strings

Random salts ensure newly generated verifiers produce different encoded strings every time. Regression tests should assert:

- New verifiers conform to policy formats and parameters;
- Correct passwords verify successfully;
- Wrong passwords are rejected;
- Salts are independent;
- Zero secrets are logged.

Never compare an entire newly salted hash string against a constant.

## 16. CI/CD security gates

CI must catch vulnerable dependencies before artifacts are published or deployed.

### 16.1. Recommended pipeline

```mermaid
flowchart TD
    A["Pull request / source commit"] --> B["Resolve from lockfile"]
    B --> C["Dependency inventory + SCA"]
    C --> D["Secret / static analysis"]
    D --> E["Unit + integration + KDF regression"]
    E --> F["Build immutable artifact"]
    F --> G["Generate SBOM + provenance"]
    G --> H["Scan final image / artifact"]
    H --> I{"Policy gate passed?"}
    I -- "No" --> J["Block release; owner triages finding"]
    I -- "Yes" --> K["Sign artifact / attest"]
    K --> L["Deploy by digest"]
    L --> M["Runtime monitoring + scheduled rescan"]
```

### 16.2. Policy-driven gates

Policies should block:

- Critical/high findings on runtime authentication paths;
- Known exploited vulnerabilities in exposed packages;
- Packages lacking acceptable sources or provenance;
- Manifests out of sync with lockfiles;
- Artifact digests mismatching SBOMs/attestations;
- Dependencies with disallowed licenses;
- Secrets detected in source or build artifacts;
- Missing scans or stale advisory databases.

Do not block blindly on a single CVSS threshold without a triage process. Equally, never allow developers to self-suppress findings past gates without an owner, expiration, and approval.

### 16.3. Example pipeline shell commands

```bash
# Illustrative example for a Python repository with pinned requirements.
python -m pip install --upgrade pip-audit
pip-audit -r requirements.txt

# Project unit and integration suite.
pytest -q

# Scan the built container image.
trivy image --scanners vuln registry.example.invalid/auth-service:ci-build
```

In production CI, pin scanner/tool versions, target exact lockfiles, save reports as build artifacts, fail jobs on policy violations, and withhold production secrets from jobs executing untrusted fork code.

### 16.4. Never let scanners auto-mutate dependencies in CI

CI verifies and reports failures. Version and lockfile updates belong in reviewed PRs so teams can:

- Inspect the full dependency graph diff;
- Run regression tests;
- Assess API/ABI compatibility;
- Check package provenance;
- Maintain clean rollback paths.

Automated dependency bots may open PRs, while merging and deploying still enforce policies and tests.

## 17. Managing exceptions and suppressions

Not every finding can be fixed immediately. Suppressions may be warranted for false positives, vendor backports, or unreachable code—but every exception demands evidence.

### 17.1. Required metadata

| Field | Content |
| --- | --- |
| Finding ID | CVE, GHSA, OSV, or advisory ID |
| Package/version | PURL or exact identifier |
| Artifact | Commit, image digest, or build ID |
| Reason | False positive, backport, unreachable, or accepted risk |
| Evidence | Vendor bulletin, source path, runtime config, test results |
| Compensating control | Network restrictions, disabled feature, input bounds |
| Owner | Responsible team or individual |
| Approver | Security/product approver per policy |
| Expiry | Mandatory expiration date |
| Review trigger | Fixed release, config change, or advisory update |

### 17.2. Exceptions do not delete findings

Keep findings in the inventory, flagged with exception status and review dates. Upon expiration, pipelines must alert or block releases per policy. If the package, version, or artifact changes, prior exceptions must not silently carry over.

### 17.3. False positives require evidence

For example, in a vendor backport, the upstream version falls within the affected range yet the vendor applied the patch. Archive the vendor advisory, package release metadata, and evidence confirming the build uses that patched package. Never just add a `"false positive"` comment.

## 18. Runtime monitoring and vulnerability response

CI scanning is insufficient because new advisories are published after artifacts are deployed.

### 18.1. Continuous monitoring

- Store SBOMs indexed by deployed artifact digest;
- Watch new advisories affecting inventoried packages;
- Identify which workloads run affected packages;
- Track deployed image digests and actual runtime versions;
- Alert if runtime packages drift from approved artifacts;
- Assign owners and SLAs based on risk;
- Rescan registry images and active workloads on a schedule.

### 18.2. When a new CVE hits production

1. Locate affected artifacts/services using SBOMs and inventories;
2. Confirm exact affected ranges and deployed versions;
3. Triage reachability, exposure, and active exploitation;
4. Identify impacted password, login, registration, and reset paths;
5. Select a patch or workaround;
6. Build, test, scan, and attest a new artifact;
7. Roll out and verify;
8. Inspect logs/telemetry for signs of exploitation;
9. If verifier/pepper/token exposure is possible, trigger a dedicated credential incident;
10. Update inventories, exceptions, and post-incident reviews.

### 18.3. Dependency vulnerabilities can require credential response

If a flaw allows attackers to read process memory or databases, patching stops future exploitation—it does not undo data already stolen. Assess:

- Could encoded password verifiers have been exposed?
- Could peppers, HMAC keys, or KMS secrets have been accessed?
- Could session, access, or refresh tokens have been stolen?
- Must sessions be revoked, keys rotated, or passwords force-reset based on risk?
- Do backups, logs, or artifacts hold exposed secrets requiring cleanup?

Do not automatically force-reset all passwords solely because a dependency has a CVE. Base actions on impact and evidence, while never skipping credential response when secrets may have leaked.

## 19. Rollback and compatibility

Rolling back a package is not always safe. Older versions can reintroduce the patched vulnerability, and newer schemas/verifier formats might be unreadable by older binaries.

### 19.1. Before upgrading

- Confirm fixed versions and runtime compatibility;
- Review release notes, API/ABI changes, and deprecations;
- Prepare backup and restore plans;
- Maintain golden verifier fixtures for older formats;
- Verify old and new binaries can read records during rolling updates;
- Define the minimum version permitted post-migration;
- Prepare feature flags or canary rollouts if needed.

### 19.2. Rollbacks must not silently weaken security

If forced to roll back to a vulnerable version due to a regression:

- Isolate the workload or disable the affected feature;
- Bound the rollback's duration and blast radius;
- Do not reopen public endpoints without formal risk acceptance;
- Never downgrade KDF parameters or verifier formats;
- Assign an owner and remediation deadline;
- Record an approved exception with compensating controls.

### 19.3. Dependency updates and verifier migrations are distinct changes

Upgrading an Argon2id library does not automatically require rehashing every account. When formats remain compatible, continue verifying existing verifiers; if policy calls for higher costs or new formats, rehash after MATCH via a separate workflow. Never generate new hashes from candidates prior to verification.

## 20. Comprehensive test matrix

| Category | Scenario | Expected outcome |
| --- | --- | --- |
| Inventory | Direct and transitive dependencies | All listed with exact versions and sources |
| Lockfile | Manifest/lockfile mismatch | CI detects and blocks per policy |
| SCA | Version inside affected range | Finding identifies exact package and artifact |
| Triage | Vendor backport | Documented evidence; never judged solely by version string |
| Reachability | Vulnerable parser on login path | Classified exposed and prioritized accordingly |
| Crypto | Argon2id package advisory | Affected/fixed versions confirmed and regression-tested |
| Crypto | bcrypt input behavior changes after upgrade | Caught by regression tests |
| Crypto | Invalid scrypt parameters | Rejected prior to allocation/KDF |
| Crypto | PBKDF2 default iterations change | Tests enforce explicit policy/cost |
| Native | Vulnerable OS crypto library in image | Detected by image scan |
| SBOM | Deployed artifact differs from SBOM | Gate rejects deployment |
| Provenance | Artifact lacks valid attestation | Blocked from publish/deploy |
| Integrity | Package checksum mismatch | Install/build fails immediately |
| Supply chain | Lookalike package name | Caught by review/allowlists |
| Supply chain | Install script reads CI secrets | Sandbox/secret isolation prevents access |
| CI | Unexempted critical finding | Release blocked |
| Exception | Expired suppression | Pipeline alerts or blocks |
| Upgrade | Fixed version installed | SCA confirms finding resolved |
| Regression | Valid/invalid passwords against old verifiers | Compatibility preserved |
| Regression | Rehash after MATCH | Verifiers untouched on MISMATCH |
| Runtime | Image digest mismatches scanned artifact | Deployment rejected |
| Incident | Post-release CVE | Inventory identifies affected workloads |
| Rollback | Vulnerable prior version | Rollback requires approval and compensating controls |
| Credential | Dependency capable of memory disclosure | Verifier, pepper, and token exposure assessed |

## 21. Example finding response runbook

```text
RUNBOOK: dependency vulnerability in password/auth service

1. Receive finding:
   - advisory ID, package URL, affected range
   - scanner/database version and timestamp
   - commit/image digest/SBOM reference

2. Verify:
   - is the package/version actually in the artifact?
   - direct/transitive/native/runtime?
   - fixed release or vendor backport?
   - is the vulnerable function reachable?
   - is input attacker-controlled? what secrets does the process hold?

3. Classify:
   - impact on password verify, verifiers, peppers, sessions, or availability?
   - exploitation evidence and exposure?
   - SLA/owner/approver?

4. Remediate:
   - update lockfile
   - review dependency diff/provenance
   - run KDF/auth regressions
   - build image + SBOM + scan + attest

5. Deploy:
   - canary/staged rollout
   - verify image digest and runtime version
   - monitor login failures, KDF latency, memory, and crashes

6. Close:
   - evidence of fixed version
   - scan report and artifact digest
   - tests/approval/deployment references
   - close exception or set new expiry if residual risk remains

7. If compromise suspected:
   - trigger credential incident response
   - revoke/rotate affected secrets
   - assess verifier/token/session exposure
```

## 22. Scenario exercises with solutions

### Exercise 1 — Scanner reports zero CVEs, yet package has an unfamiliar maintainer

**Prompt:** A new dependency is added to the lockfile; scanners report zero vulnerabilities, yet the package recently changed publishers and added a new install script. Can we merge?

**Solution:** Not yet. SCA only checks against known advisories. Audit the package source, maintainer, release history, install script, and provenance; confirm it is the intended library. If unexplained, block the change and use a verified source.

### Exercise 2 — High CVSS in a dev dependency

**Prompt:** A critical finding sits inside a build plugin absent from the runtime image, yet CI runs fork PRs with access to signing tokens. Can it be downgraded as dev-only?

**Solution:** No. Build plugins can read secrets and tamper with artifacts. Isolate untrusted jobs, strip secrets from those jobs, assess build reachability, and patch or disable the plugin.

### Exercise 3 — Old version with vendor backport

**Prompt:** A scanner flags an old package version inside an affected range; the vendor states the patch was backported. How do you close the finding?

**Solution:** Obtain the vendor bulletin/advisory, confirm the build uses that exact vendor release, archive package metadata/patch evidence, and run relevant tests. Create a time-bound exception with an owner if the scanner cannot recognize the backport.

### Exercise 4 — Scanning manifests only

**Prompt:** Source scans are clean, yet the production image ships an outdated OpenSSL from the base image. Why?

**Solution:** App manifests do not capture OS packages or native system libraries. Scan final images by digest, update the base image, and rebuild.

### Exercise 5 — Upgrading Argon2 package breaks logins

**Prompt:** After upgrading, all legacy verifiers fail even for valid passwords. Which tests should have run pre-release?

**Solution:** Golden fixtures generated by the old version, positive/negative verifications, PHC parser checks, exception handling, platform/ABI checks, and cross-version compatibility tests. Ship only when both current and legacy records satisfy policy.

### Exercise 6 — Running `npm audit fix --force`

**Prompt:** CI automatically runs force-fix to turn green, bumping a major version with API changes while tests cover only the happy path. What is the risk?

**Solution:** Auth regressions or altered cryptographic behavior. Open a dedicated PR, inspect lockfile diffs, update code cleanly, and run negative, legacy, and performance tests before deploying.

### Exercise 7 — New advisory after deployment

**Prompt:** An image passed scanning last week; today a CVE is disclosed affecting a bundled package. Is last week's scan still valid?

**Solution:** No. Query SBOMs/artifact digests to locate affected workloads, triage the new advisory, and rescan artifacts and deployed inventories.

### Exercise 8 — Vulnerable transitive package

**Prompt:** The app never imports the package directly, yet its KDF library pulls in the buggy parser. Can it be ignored?

**Solution:** No. Transitive dependencies execute inside the process and may sit on the login path. Trace reachability, upgrade the parent package or apply a supported override, and test.

### Exercise 9 — SBOM mismatches deployed image

**Prompt:** An SBOM was generated for build A, while deployment uses a tag later overwritten with build B. Can you rely on SBOM A?

**Solution:** No. Bind SBOMs and attestations to immutable artifact digests and deploy by digest. Scan and sign the exact artifact that runs.

### Exercise 10 — KDF parser bug triggers DoS

**Prompt:** A database verifier carries a massive memory cost, causing every login attempt to OOM the process. Is patching the package alone enough?

**Solution:** Patch the package if vulnerable, and also enforce cost bounds before invoking the KDF, cap inputs/queues/concurrency, and audit verifier records. Never let untrusted metadata dictate unbounded resource allocation.

### Exercise 11 — Compromised package signing key

**Prompt:** A maintainer's key was compromised and used to sign a release. Does a valid signature prove the package is clean?

**Solution:** No. Signatures verify only that the key signed it. Investigate the compromise window, release provenance, and artifact hashes; revoke trust if needed and move to a verified clean release.

### Exercise 12 — Rolling back to a vulnerable release

**Prompt:** A patch increased login latency, and the team wants an immediate rollback to the CVE-affected version. What are the minimum requirements?

**Solution:** Assess exposure and exploitability, secure time-bound exception approval, add compensating controls, use canary/feature isolation, and set a fix deadline. Never roll back silently or bypass scan gates.

### Exercise 13 — CVE exists in an unreachable code path

**Prompt:** A scanner flags a vulnerable function, yet the module is never called in the current build. Can it be suppressed permanently?

**Solution:** No. Record call-graph, config, and build-profile evidence, assess dynamic-loading/plugin risks, assign an owner, and set an expiration. Re-review whenever code/configs change or a fix ships.

### Exercise 14 — CVE could expose the pepper

**Prompt:** A native library flaw allows reading auth-service process memory. Besides upgrading the package, what else is required?

**Solution:** Determine whether the process held peppers, DEKs, tokens, or verifiers; inspect logs/telemetry and exposure windows. If secret theft is plausible, trigger credential incident response, rotate keys, and revoke sessions based on impact.

### Exercise 15 — No fixed release available

**Prompt:** A dependency is unmaintained with no patch. The team wants to suppress the scanner to ship. Is that reasonable?

**Solution:** No. Isolate or disable the code path, restrict exposure, adopt a vendor-supported fork/replacement, or migrate to a maintained implementation. Any exception needs an owner, expiration, evidence, and compensating controls.

## 23. Dependency vulnerability testing checklist

- [ ] Inventoried direct, transitive, native, runtime, build, test, and OS/container dependencies.
- [ ] Manifests and lockfiles stay synchronized, diff-reviewed, and used for reproducible builds.
- [ ] SCA scans target exact lockfiles and final artifacts/container images.
- [ ] SBOMs bind to artifact digests, source commits, build IDs, and timestamps.
- [ ] Advisories verified by ecosystem, package identity, affected ranges, and fixed releases.
- [ ] Triage considers severity, reachability, attacker-controlled inputs, exposure, privileges, and exploitation evidence.
- [ ] KDF-specific dependency aspects checked: parsers, parameters, salts, CSPRNG, comparisons, native bindings, and defaults.
- [ ] Package sources, maintainers, release histories, install scripts, and registries reviewed.
- [ ] Lockfile integrity, signatures, provenance, and artifact digests verified per policy.
- [ ] Untrusted PR builds isolated from production, signing, and KMS secrets.
- [ ] Fixed versions/backports confirmed via vendor/maintainer advisories.
- [ ] Upgrades reviewed for transitive diffs, API/ABI shifts, defaults/costs, and licenses.
- [ ] Regression suites cover valid/invalid passwords, legacy verifiers, malformed formats, Unicode, and bcrypt boundaries.
- [ ] Never rehash before MATCH; never fall back to weaker verifiers when dependencies fail.
- [ ] Cost bounds, KDF concurrency, memory usage, and DoS behavior tested.
- [ ] CI gates enforce policy, preserve reports, assign owners, and track finding resolution.
- [ ] Suppressions include evidence, approver, expiration, and review triggers.
- [ ] Artifacts are built, scanned, signed/attested, and deployed by digest.
- [ ] Runtime inventories reconciled against SBOMs with scheduled rescans for new advisories.
- [ ] Rollbacks cannot silently reintroduce vulnerable dependencies or downgrade verifier policies.
- [ ] Potential verifier/pepper/token leaks trigger the appropriate credential incident response.
- [ ] Scan results, tests, artifact digests, approvals, and remediations archived for auditing.

**Completion criteria:** You can execute an end-to-end **dependency vulnerability testing** workflow for a password hashing/auth stack: accurately inventory dependencies and artifacts, detect and triage advisories, evaluate reachable/exploitable code paths, verify package provenance, upgrade safely, run verifier and login-flow regressions, and block non-compliant artifacts from reaching production. You also know when a finding requires immediate patching, when a time-bound workaround fits, and when suspected secret exposure demands a credential incident response.

### References

- [OWASP Dependency-Check](https://owasp.org/www-project-dependency-check/): dependency analysis and vulnerability database matching.
- [OWASP Software Component Verification Standard (SCVS)](https://owasp.org/www-project-software-component-verification-standard/): software component verification controls.
- [OWASP Software Supply Chain Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Software_Supply_Chain_Security_Cheat_Sheet.html): protecting software supply chains.
- [OWASP Vulnerable Dependency Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Vulnerable_Dependency_Management_Cheat_Sheet.html): managing vulnerable dependencies.
- [OSV — Open Source Vulnerabilities](https://osv.dev/): advisory database for open-source packages.
- [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final): secure software development practices.
- [CycloneDX](https://cyclonedx.org/): SBOM and supply-chain metadata standard.
- [SPDX](https://spdx.dev/): software component and license exchange standard.
- [SLSA](https://slsa.dev/): framework for strengthening provenance and build supply-chain security.
- [pip-audit](https://github.com/pypa/pip-audit): auditing Python dependencies against advisories.
- [npm audit](https://docs.npmjs.com/cli/commands/npm-audit): auditing dependencies in the npm ecosystem.
- [Trivy](https://trivy.dev/): scanning filesystems, container images, and artifacts.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password KDF, salt, pepper, and work factor requirements.

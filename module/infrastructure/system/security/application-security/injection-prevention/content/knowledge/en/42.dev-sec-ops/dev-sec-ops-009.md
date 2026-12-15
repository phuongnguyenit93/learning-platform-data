# Artifact scanning in DevSecOps: verifying build outputs before release

## 1. What is artifact scanning?

**Artifact scanning** is the inspection of **outputs produced by build, packaging, publishing, or deployment processes** to detect vulnerable components, risky configurations, embedded secrets, unexpected contents, and distribution policy violations. An artifact can be a **container image**, executable binary, JAR library, npm/Python package, archive, JavaScript bundle, static website, template pack, serverless bundle, mobile app, or accompanying SBOM.

Within the **DevSecOps** chapter of the **Injection Prevention** module, artifact scanning inspects **what is actually about to run**, not merely repository source code. For instance, a developer may have fixed SQL injection in source code while the production image still carries an old unpatched JAR, or a JavaScript bundle may package a dependency with an unsafe DOM sink. Source-only checks fail to catch such mismatches.

**Artifact scanning does not prove a product is immune to SQL injection, SSTI, XSS, or prompt injection.** It is a supply-chain and release-quality control layer that must pair with SAST/taint analysis, tests, policy, runtime hardening, and post-deploy monitoring.

### Opening scenario

A service ingests documents and renders HTML previews:

1. Source code already uses a template engine with autoescaping.
2. CI builds the image successfully.
3. Yet the actual image still contains an old parser/templating version pulled via a transitive dependency.
4. The artifact scanner detects this component in the image, links it to an advisory, and feeds it into the release gate.
5. The engineering team inspects **exploitability, configuration, and data paths**, then upgrades the dependency or applies mitigations.

Scanners can identify **components/versions** and sometimes configuration signals, yet **cannot prove which payloads will execute**. Final risk evaluation must rely on deployment/runtime context and concrete evidence.

## 2. Learning outcomes

After this lesson, you can:

1. Distinguish artifact scanning from **source scanning, SAST, SCA, secret scanning, image scanning, IaC scanning, DAST, and runtime monitoring**.
2. Identify key pipeline output artifacts, including **digests, provenance, dependency graphs, and SBOMs**.
3. Design a **build once → scan exact digest → attest → promote same digest → deploy** workflow.
4. Understand injection risks tied to **template engines, database drivers, parsers, deserialization, browser bundles, plugins, and generated content**.
5. Review limitations: **vulnerability database freshness, transitive dependencies, reachability, dynamic loading, embedded code, and false positives/false negatives**.
6. Design **release policies** based on severity, exploitability, exposure, asset criticality, SLAs, and time-bound exceptions.
7. Limit risks to **scanners and CI runners** when inspecting untrusted artifacts.
8. Write tests for **digest binding, SBOM/provenance, fail-closed gates, and artifact authorization**.
9. Operate scanning with **triage, metrics, rescans, incident response, and regressions**.

## 3. Distinguishing source, build output, and deployed artifacts

An application passes through multiple representations:

```text
Source repository
  → dependency resolution
  → compile/transpile/package
  → generated code / templates / static assets
  → container image / binary / archive
  → registry/object storage
  → promotion to staging/production
  → runtime instance
```

What a code reviewer sees in the repository **can differ** from what gets deployed:

- **Transitive dependencies:** packages pulled in by frameworks/SDKs.
- **Base image layers:** libraries or OS packages absent from the app's package manifest.
- **Generated code:** protobufs, ORM clients, web bundles, template compilations, and codegen.
- **Build-time scripts:** may inject executables/configs/secrets into outputs.
- **Multi-stage builds:** some files are discarded; certain components remain in the final stage.
- **Runtime downloads:** dependencies fetched post-deploy never appear in the build artifact.
- **Mutable image tags:** `release-latest` can point to different digests over time.

**Principle:** scan the **exact artifact intended for deployment**, record its **content digest**, and deploy that exact evaluated digest. Never scan only a source branch, a mutable tag, or a similar-looking artifact.

## 4. Trust boundaries and control architecture

```mermaid
flowchart TD
    S["Reviewed source + lockfiles"] --> B["Isolated, reproducible build"]
    B --> A["Immutable artifact + content digest"]
    A --> C["SCA / secret / image / config scanners"]
    A --> M["SBOM + provenance generation"]
    C --> F["Normalized findings + evidence"]
    M --> G{"Policy gate: digest, scope, risk"}
    F --> G
    G -->|"pass / approved exception"| T["Attestation tied to digest"]
    G -->|"block"| Q["Quarantine / remediation"]
    T --> P["Registry promotion by digest"]
    P --> D["Admission / deploy policy check"]
    D --> R["Runtime, telemetry and periodic rescan"]
    R -.-> X["New advisory / CVE / policy change"]
    X -.-> F
```

Every arrow is a **boundary** requiring protection:

- Build runners must not arbitrarily push artifacts carrying production authority.
- Scanners must not execute arbitrary embedded build scripts.
- Scanner outputs **are not automatically trustworthy** if produced by unauthenticated pipelines/jobs.
- Policy gates must verify **artifact identity/digest**, scanner status, and attestations.
- Deployments must not pull a different image via mutable tags after scanning.
- Runtime monitoring can detect issues **newly disclosed after release day**.

### Who holds decision authority?

| Component | Responsibility | Must not be allowed to |
| --- | --- | --- |
| Build service | Produce artifacts and metadata | Disable production policies unilaterally |
| Scanner | Observe, analyze, and return findings | Decide acceptable risk levels for every product |
| Policy engine | Render decisions per reviewed rules | Trust raw self-reported text from artifacts |
| Release approver | Confirm specific exceptions | Grant permanent exemptions across all digests |
| Registry | Store content and integrity metadata | Silently swap digests during promotion |
| Admission/deploy | Admit only policy-compliant artifacts | Skip checks when telemetry/scanners fail |

## 5. Artifact inventory: knowing what needs scanning

A complete inventory starts from **pipeline outputs**, not a list of file extensions.

| Artifact | Components worth inspecting | Related injection risks |
| --- | --- | --- |
| Container image | OS packages, languages, binaries, scripts, configs, secrets | Vulnerable interpreters/parsers, command execution surfaces |
| JAR/WAR/ZIP | Java dependencies, shaded JARs, template libraries | SQL/HQL, expression/SSTI, deserialization gadget surfaces |
| npm package/web bundle | Transitive JS packages, source maps, unsafe DOM helpers | XSS, DOM sinks, prototype pollution leading to other logic |
| Python wheel/venv bundle | Python packages, native extensions, entrypoints | Template injection, command execution, parser vulnerabilities |
| Go/Rust executable | Static linking/build info, embedded libraries | Parser flaws, binary vulnerabilities, unsafe subprocess surfaces |
| Serverless package | Runtime deps, IAM config, handler code | Overprivileged injection impact, secret exposure |
| IaC/Helm manifests | RBAC, network exposure, secrets, admission | Expanding injection blast radius |
| Template/report bundle | Render syntax, autoescaping, helper registration | SSTI, raw HTML/XSS, expression evaluation |
| Static site assets | HTML/JS/CSS, CSP, source maps, debug data | XSS exposure, hardcoded tokens, unsafe sinks |
| Database migration package | SQL files, routines, executable migrations | Dynamic SQL injection, privileged migration role |
| Model/agent package | Prompts, tool schemas, plugins, retrieval configs | Prompt injection amplification, tool authorization gaps |
| SBOM/attestation | Component list, provenance, signatures | Missing coverage or forged evidence |

**A single artifact class may need multiple scanners.** Never use an image scanner's CVE output to conclude templates lack `|safe` or SQL queries are parameterized. Conversely, a source SAST rule can miss OS libraries packaged into the final image.

## 6. Scanning layers: what do tools see?

| Method | Input | Typical signals | Key limitations |
| --- | --- | --- | --- |
| **SCA** | Manifests, lockfiles, SBOMs, binary/package metadata | Known vulnerable components, license risk | Unknown bugs, reachability, and missed dependencies |
| **Image scanner** | Image filesystem/layers/packages | OS and app package vulnerabilities, config/secret findings | Does not execute application logic |
| **Secret scanner** | Source, history, image layers, binaries, configs | Keys/tokens/patterns | False positives; does not verify if all secrets are live |
| **IaC scanner** | Dockerfile, Helm, Terraform, K8s manifests | Excessive privileges, mounts, missing controls | Runtime enforcement still depends on cloud/cluster |
| **Artifact static inspection** | JARs, wheels, bundles, templates, binaries | Dangerous API patterns, embedded configs, generated files | Minified/obfuscated code, custom wrappers |
| **SBOM audit** | Component inventory | Coverage, component identity, missing metadata | SBOM only states "what is inside", not a vulnerability verdict |
| **Signature/provenance verification** | Digest, signature, attestation | Builder/signer identity, integrity, and claims | Signed artifacts can still contain vulnerabilities |
| **DAST/runtime test** | Running service/image | Observable behavior, injection responses, policy failures | Measures only exercised paths/conditions |
| **Runtime monitoring** | Deployments, connections, events | New exposures, drift, attempts, policy denies | Reacts during or after execution, does not replace release gates |

### Why scan *before* and *after* builds?

**Before build:** SAST, source secret scanning, dependency policy, and IaC review catch bugs early.

**After build:** artifact scanning verifies final packages, generated outputs, embedded secrets, base image layers, and what enters the registry.

**Before deploy:** admission/gates verify digests and attestations satisfy policy.

**After deploy:** rescans against advisory feeds and runtime inventories catch new flaws, drift, or runtime-downloaded libraries.

## 7. Injection prevention: how artifact scanning helps specifically

Artifact scanning does not "detect every injection", yet makes vital contributions:

1. **Keeping parsers/interpreters updated:** spots versions with advisories in template engines, XML parsers, image/PDF converters, ORM drivers, or shell wrappers.
2. **Finding unsafe build outputs:** template packs containing raw HTML directives or unexpected executable scripts.
3. **Reducing exploitability:** images carrying unneeded shells, compilers, suid binaries, permissive capabilities, or exposed secrets.
4. **Controlling the supply chain:** prevents new dependencies/plugins from entering production without ownership and scan evidence.
5. **Proving release scope:** detects when a code fix missed the target image digest or prod runs an older digest.
6. **Supporting incident response:** when a new advisory lands, query SBOMs to locate every artifact/digest holding that component.

### What scanners cannot replace

- Prepared statements for SQL/NoSQL.
- Contextual output encoding and sanitizers for XSS.
- Strict schemas/allowlists for OS arguments, LDAP, XPath, filenames, headers, and templates.
- Tool broker authorization for LLM prompt injection.
- Isolation/sandboxing and least privilege for processes handling untrusted data.
- Dynamic tests proving zero unauthorized file/network/DB side effects.

**The same artifact can scan "CVE-clean" while still containing hand-written SQL injection code.** Assessment requires multiple complementary techniques.

## 8. SBOM: software bill of materials inside build outputs

A **Software Bill of Materials (SBOM)** is a structured document describing software components present in an artifact. Common formats include **CycloneDX** and **SPDX**. An SBOM typically lists component names/versions/package identifiers, dependency relationships, suppliers, licenses, and supplementary properties.

### Purpose of an SBOM

When a new advisory hits a templating library, operations teams want to know:

```text
Advisory affects: template-engine family/version range
  → query SBOM inventory
  → find image digest sha256:... containing component
  → map digest to running deployments
  → identify owners and exposure
  → prioritize remediation / compensating controls
```

### Recommended metadata

| Attribute | Rationale |
| --- | --- |
| Artifact digest | Links SBOM to exact built bytes |
| Generator/version | Identifies which tool collected it and detection capabilities |
| Component identity | Name, version, package URL (purl), or equivalent identifier |
| Dependency relations | Separates direct/transitive and container layers |
| File/package locations | Explains where the scanner found the component |
| Provenance/trust level | Confirms SBOM came from a trusted builder/scanner |
| Scan timestamp | Establishes point-in-time validity |
| Known gaps | Dynamic libraries, vendored/shaded components, codegen, inaccessible layers |

**An SBOM is not a safety certification.** An SBOM can omit components, record wrong versions, or be forged. Verify SBOM generation source, coverage, provenance, and match against the artifact digest.

### Illustrative manifest pseudocode

```json
{
  "artifactDigest": "sha256:fixture-image-digest",
  "sbomFormat": "CycloneDX-or-SPDX",
  "generator": "approved-scanner-version",
  "components": [
    {
      "name": "template-engine-example",
      "version": "1.2.3",
      "relationship": "transitive"
    }
  ],
  "coverage": {
    "containerFilesystem": true,
    "runtimeDownloadedDependencies": false
  }
}
```

This is a **simulated inventory JSON**, not a standard CycloneDX/SPDX schema. When exporting real SBOMs, use a generator supporting the exact format/version and corresponding validator.

## 9. Vulnerability matching: CVE does not equal certain exploitability

SCA/image scanners typically map **component + version + ecosystem** to advisories (CVE/GHSA/vendor advisories or other IDs). Matches are **signals needing triage**, not direct proof the application is exploitable.

### Checks required

1. Does **package identity** match the exact ecosystem/purl?
2. Is metadata version accurate, or did the package receive a **backported patch** keeping the old version?
3. Which features/build options/runtime configs does the advisory apply to?
4. Is the component inside the **final deploy artifact** or build-only/dev dependency?
5. Does code have an **untrusted input path** reaching the affected functionality?
6. What file/network/DB permissions does the worker/container hold if exploited?
7. Is there a valid mitigation, patch, or vendor fixed version?
8. How current are the scanner's vulnerability databases/feeds?

### Distinct classifications

| Status | Meaning |
| --- | --- |
| **Known vulnerable dependency** | Component/version falls in advisory matching range |
| **Reachable vulnerability** | Evidence shows a code path can call the affected functionality |
| **Exploitable in environment** | Environmental preconditions and controls allow exploitation |
| **Detected misconfiguration** | Runtime/IaC policy creates exposure or magnifies impact |
| **False positive** | Bad match, proven backport, or absent component |
| **Not affected / mitigated** | Backed by solid technical evidence, not just "scan passed" |

A high-severity advisory can be negated by a disabled feature; a medium-scored flaw in a public parser with broad privileges still warrants priority. Use **contextual risk**, not just sorting by a single score.

### Avoid fabricating `reachability = false`

If SCA lacks call-graph analysis for the language/framework, missing call paths must be marked **unknown/not assessed**, never turned into "unreachable". Reflection, dynamic imports, plugins, template expressions, and native code can obscure call paths.

## 10. CVSS, EPSS, KEV, VEX, and risk triage

In operations, sources such as **CVSS**, **EPSS**, the **Known Exploited Vulnerabilities (KEV)** catalog, and **Vulnerability Exploitability eXchange (VEX)** add perspective. Their roles differ:

- **CVSS:** scores technical severity under a published rubric; does not directly measure attack probability against your exact system.
- **EPSS:** estimates real-world exploitation probability over a time window based on current models/data; not proof your system was attacked.
- **KEV:** catalog of vulnerabilities recorded as exploited in the wild per the publisher's criteria; not necessarily exhaustive of all abused flaws.
- **VEX:** declares affected/not affected/fixed/under investigation status for a specific product; requires **issuer, scope, justification, and provenance**.

### Decision matrix

| Scan result | Runtime context | Suggested decision |
| --- | --- | --- |
| Known exploited, external-facing, reachable | No mitigation | Block or emergency-handle per policy |
| Critical advisory, component present, unknown reachability | High-impact service | Priority triage; may block until evidence gathered |
| Dev-only package, absent from final image | Final artifact verified | Lower release risk; still review build risk |
| Patched vendor backport with evidence | Exact artifact/distro | Record time-bound exception/VEX, rescan |
| Scanner failure/unknown DB freshness | Any high-risk release | Never auto-PASS; enforce failure policy |
| Zero known vulnerabilities | App still contains injection code paths | Continue SAST/DAST/unit tests |

**Never apply one fixed threshold to every service** when threat models and patching windows differ. Policies can be stricter for internet-facing authentication, untrusted file parsing, or privileged tool executors.

## 11. Artifact secret scanning: beyond source and git history

Secrets can hide in **image filesystems, intermediate layers, application configs, debug files, source maps, compiled bundles, logs, or archives** even after deletion from latest source.

### Typical leak sources

- `.env`/`credentials.json`/SSH keys copied into final images.
- Build arguments or generated configs embedding tokens.
- `npm`/`pip` registry auth tokens inside configs.
- Frontend bundles packing **genuinely privileged API credentials**, not public client keys.
- Crash dumps, debug files, or test fixtures containing real data.
- Files deleted in a later layer yet lingering in **image history/older layers**.

### Handling model

```text
Scan candidate file/layer/bundle
  → secret pattern or entropy signal
  → classify token kind/context
  → restricted validation, if authorized
  → quarantine finding metadata; do not print raw secret
  → rotate/revoke if exposure confirmed
  → rebuild clean artifact and verify digest
```

**Never call production APIs with a candidate secret** just to test if the token works without authorization and process. Synthetic fake-token fixtures can test that scanners catch them without printing values to logs.

### Is "deleting the secret in a new commit" enough?

No. Once a secret enters an artifact, registry, or pipeline log, investigate **spread scope** and rotate/revoke credentials as appropriate; building a new image does not erase old bytes wherever already published.

## 12. Container image scanning: OS packages, app dependencies, and layers

A container image is a sequence of layers/filesystem metadata stored by a registry. Scanners inspect package databases, file signatures, language dependency manifests, and image configs.

### Purposeful inspection

| Surface | Question |
| --- | --- |
| Base image | Are OS/distro versions up to date and supported? |
| App packages | Direct/transitive deps, lockfiles, native extensions |
| Binaries/tools | Are shells, image/PDF converters, package managers needed at runtime? |
| Users/capabilities | Does image default to root? Does runtime override safely? |
| Entrypoint/cmd | Executes raw shell strings or unreviewed scripts? |
| Files/layers | Tokens, host paths, debug artifacts, or sensitive configs? |
| Exposed ports | Match deployment/network policy? |
| Certificates | Roots/CAs and truststores compliant with policy? |
| Metadata | Version labels, provenance, digest, source revision |

### Scanners rarely know full runtime reality

A scanned image might run as a privileged Pod, mount host secrets, or use an open network policy. This is **deployment/IaC context** invisible from the image alone. An image specifying `USER 1000` does not prove runtime processes are not overridden to root or handed mounted credentials.

### Final image vs build stage

Multi-stage builds should strip compilers/dev tools from runtime images, yet **scan build risks too** because build scripts can run third-party code. Always scan the **final image** since that is what production actually runs.

## 13. Languages and package formats: hidden dependencies to audit

**Java:** `JAR`s can bundle shaded/relocated dependencies; Maven metadata may omit relocated classes. Archive inspection and heuristic signature matching paired with runtime tests may be needed.

**Node.js:** `node_modules`, lockfiles, and transpiled/minified bundles can diverge. Frontend bundles differ from server-only packages; scanners must know which artifacts run in browsers vs servers.

**Python:** wheels can embed native extensions, vendored libraries, or dynamic imports; an image's venv may differ from the repository's `requirements.txt`.

**Go/Rust:** binaries are often statically linked; distro package scanners can miss embedded libraries lacking build info. Use binary-specific component extraction/provenance where feasible.

**.NET:** published outputs include runtime-dependent/self-contained variants and bundled assemblies. Scan the final publish directory, not just project files.

**PHP:** composer dependencies may be vendored into runtime images, and plugin scripts may execute during builds.

### General lesson

**Scanner coverage depends on ability to unpack the artifact format.** Where an extractor is missing for a format/plugin, report `coverageGap` and supplement with SAST/manual review/runtime tests—never return "zero vulnerable components" for unseen contents.

## 14. Static artifact inspection for injection patterns

Beyond SCA, some scanners inspect **compiled templates, generated JavaScript, SQL migrations, config files, and plugin manifests** for risk signals.

| Artifact content | Signal example | Why investigate |
| --- | --- | --- |
| Template bundle | `|safe`, `|raw`, triple braces, unsafe filters | XSS escape bypass; not yet proven exploitable |
| Server library | `render_template_string`, `eval`, `exec`, raw SQL APIs | Could turn user text into source |
| JS bundle | `innerHTML`, `dangerouslySetInnerHTML` | Unsafe DOM sinks; must trace value provenance |
| SQL migrations | Dynamic SQL builders/stored routines | SQL injection in stored logic |
| CLI wrapper script | `sh -c` with string variable | OS command injection if variable is input-controlled |
| XML parser config | External entity loading or entity expansion | XXE/XML parser risks |
| LLM agent config | Overbroad tool list, no approval, raw prompt templates | Tool authorization/prompt injection impact |
| Server config | Debug mode, public admin endpoints | Widened exposure/impact |
| Markdown/HTML bundle | Raw HTML allowed or sanitizer absent | Output injection on render |

**Never treat a grep hit as a CVE.** For instance, `innerHTML` may take a trusted static literal; `eval` may live solely in test fixtures; `|safe` in a template may render code-owned literals. **Source-to-sink review, context, data flow, and tests** are required.

### Note on source maps

Source maps aid debugging, yet unintentionally publishing them can expose code layout, paths, or contents. Evaluate your source map publishing policy without assuming they always contain secrets or must always be banned.

## 15. IaC and deployment configuration: safe artifacts can still run overprivileged

A parser service may use prepared statements and patched library versions, yet if its Kubernetes Pod runs privileged, mounts service-account tokens, or accesses internal metadata/DBs, another injection bug gains a **far larger blast radius**.

### Fields to review

```yaml
# Illustrative Kubernetes fragment — not a complete deployment manifest.
securityContext:
  runAsNonRoot: true
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
```

**Note:** `runAsNonRoot` can appear at pod/container securityContext; `allowPrivilegeEscalation`, `readOnlyRootFilesystem`, and `capabilities` belong in **container securityContext**. The snippet illustrates **container-level** attributes only; place them accurately in real manifests and verify on a real cluster.

IaC/image config rules should examine:

1. **RBAC/permissions:** which resources can the process/account access?
2. **Network:** is egress to metadata, internal DBs, and admin APIs restricted?
3. **Filesystem:** are secrets, writable mounts, sockets, or hostPaths exposed?
4. **Runtime limits:** do memory/CPU/pids/timeouts have appropriate parser/code quotas?
5. **Deployment identity:** are image digests and attestation policies verified?
6. **Entry point:** is shell source built from untrusted env vars/configs?
7. **Environment:** production debug flags, verbose SQL logging, or unsafe template modes?

### Static IaC checks differ from enforcement tests

A YAML `NetworkPolicy` may exist while the CNI does not enforce it or another policy allows the traffic. Scanners spot **configuration signals** only; actively test critical enforcement—especially egress, secret access, and service-account privileges.

## 16. Provenance and attestation: knowing where artifacts come from

**Build provenance** describes what produced an artifact: source revision, build invocation, builder identity, dependencies/inputs, and relevant environment/steps as declared. An **attestation** is a structured statement about an artifact or build/scan process, typically bound to an **artifact digest**.

### Information worth tracking

| Field | Must answer |
| --- | --- |
| Subject digest | Exactly which file/image is referenced? |
| Builder identity | Is the builder on the approved list? |
| Source revision | Which commit/branch/tag was reviewed? |
| Build workflow | Which pipeline, policies, and privileges? |
| Materials/dependencies | Sources or dependencies consumed |
| Scan run/tool version | When did scanning run and with which tool/database? |
| Scan result/decision | How are findings and policy decisions linked? |
| Signature/verifier | Who attested and how does the system verify trust roots? |

**Never trust a self-declared `builder: trusted` field in artifact-supplied JSON.** Verify **signature/attestation identity**, trust root, workflow binding, timestamp, and digest inside a trusted system.

### Signed does not mean safe

A builder can properly sign an artifact containing an injection vulnerability. Signatures support verifying integrity/origin under a trust model; they do not mean **code was thoroughly reviewed or CVE-free**.

### VEX must also bind to scope

If a vendor publishes a VEX "not affected" claim, verify the exact **product/version/component** covered. Never reuse image A's VEX to waive findings on image B.

## 17. Content digests: preventing "scan one thing, deploy another"

A **content digest** is computed from bytes/manifests per artifact format. For container images, the image manifest digest identifies content under registry semantics; a **multi-platform image index** can point to multiple per-platform manifests.

```text
Tag: application:release-2026-11-30
  ├─ digest index sha256:...             (multi-architecture)
  ├─ linux/amd64 manifest sha256:...
  └─ linux/arm64 manifest sha256:...
```

If a scanner checks the amd64 image while Kubernetes pulls an arm64 image with different dependencies, a single "tag was scanned" check is insufficient. Release policies must clarify whether they evaluate **the index or individual platform manifests**, and scan every deployable target.

### A classic TOCTOU flaw

```text
Pipeline scans tag=latest → digest A
Somebody moves tag=latest → digest B
Deployment pulls tag=latest → digest B
```

This is a **time-of-check/time-of-use** bug on artifact identity.

**Fix:** build the artifact **once**, scan/attest its subject digest, promote by digest, and deploy pinned by digest; admission controllers verify digest/attestation/approved policy.

### Digests do not solve authorization on their own

An attacker can publish a malicious artifact and announce its valid digest. Digests establish integrity, not **builder authority**, **completed scans**, or **release approval**.

## 18. Supply-chain policy gates: turning findings into reasoned decisions

A release gate must distinguish:

- **Scan succeeded, no applicable blocking findings**
- **Scan succeeded, blocking findings**
- **Scan failed or incomplete**
- **Artifact identity mismatch**
- **Approved exception for this exact artifact/issue**

Never grep stdout for "0 vulnerabilities": scanners can time out, error out, use stale DBs, scan only one platform, or emit empty reports.

### Illustrative gate contract

```json
{
  "artifactDigest": "sha256:fixture-subject",
  "scanStatus": "SUCCEEDED",
  "coverage": {
    "osPackages": true,
    "languageDependencies": true,
    "secrets": true,
    "configuration": true,
    "platformsComplete": true
  },
  "vulnerabilityDbFreshness": "WITHIN_POLICY",
  "findings": {
    "blocking": 0,
    "acceptedWithExpiry": 2,
    "untriaged": 0
  },
  "releaseDecision": "PASS"
}
```

This **is not a real scanner's schema**. A `PASS` decision is only valid when fields are computed by a **trusted policy engine** verifying scan subject, tools, provenance, and exceptions. Never accept arbitrary JSON written by a random CI job claiming pass.

### Blocking conditions may include

1. Artifact subject/digest mismatches release request.
2. Scanner failed or lacks required artifact coverage.
3. Vulnerability database is staler than policy allows.
4. Confirmed secret or private key inside final artifact.
5. Blocking advisory for the risk tier remains untriaged/unremediated.
6. Container runs as root/privileged or mounts sensitive paths against policy.
7. Missing provenance/attestation from an approved builder.
8. Exception expired or scoped to another digest.
9. Image tag changed digest between scan and promotion.
10. Artifact deployed on an unscanned architecture/platform.

### When to warn instead of block?

Policies may allow certain low-risk advisories with remediation SLAs, especially in lower-sensitivity environments. Still require **expiry, owner, evidence, and revocation capability**; avoid turning the whole scanner into "informational only" just to keep pipelines green.

## 19. Build once, scan once, promote by digest — yet rescan when data changes

A solid pipeline model:

```text
Source + reviewed lockfiles
    ↓ isolated build
Immutable artifact digest
    ↓ initial scan (all required categories/platforms)
SBOM + signed/verified provenance
    ↓ policy gate
Approved digest
    ↓ registry promotion (without rebuild)
Staging → production (same digest)
    ↓ periodic re-evaluation against updated vulnerability feeds
Patch/rebuild if required
```

**Scan once** here means **no rebuilding between staging/production to create a different artifact**, not "scan once forever". When new advisories publish or rule databases update, the same digest may need **rescanning/re-evaluation**, potentially revoking prior decisions.

### Promotion must never alter contents

If a pipeline rebuilds the app to "make the production image", its digest changes. Scan results from the older staging build **do not transfer to the new production artifact**. Any necessary rebuild must scan/attest the new digest.

### When to scan operationally

- On every build/release candidate.
- Before deployment or per admission policy.
- On scheduled rescans of deployed artifact inventories.
- When a critical advisory affects a component.
- When scanner signatures/rules or dependency databases change.
- When base images/platforms/runtimes update.

**Rescanning is not redeploying**, though new findings can trigger SLA remediation and incident workflows.

## 20. Scanners are tools processing untrusted artifacts

A **scanner is also a parser**: it reads ZIP/JAR/TARs, image manifests, package metadata, source maps, file paths, configs, and third-party JSON. Thus **scanners have their own attack surface**.

### Threat model for scanners

| Input | Risk |
| --- | --- |
| Malicious archive/image layer | Decompression bombs, symlink/path traversal, parser bugs |
| Package metadata | Malformed names/JSON, Unicode/log injection |
| Repo build script | Arbitrary code if scanner/install auto-runs lifecycle scripts |
| Registry URL/credentials | SSRF/credential exposure via remote fetches |
| Scanner plugins/rules | Executing unreviewed code |
| Attestation/report file | Policy parser confusion or forged PASS |
| Artifact source path | TOCTOU, symlinks into sensitive host paths |

### Sandboxing and privileges

1. Run scanners with **low-privilege identities**, never production DB/cloud admin tokens.
2. Mount artifacts **read-only**; keep output reports separate with quotas.
3. Bound CPU, memory, unpacked bytes, nesting, file counts, and wall time.
4. Never automatically execute package install hooks, build scripts, or artifact entrypoints.
5. Allow scanner network access only to approved registries/advisory feeds, or use mirrors.
6. Never mount container-runtime sockets/host roots into scanners without dedicated controls.
7. Sanitize/structure logs and cap output sizes.
8. Record tool/runtime/rule DB versions for reproducibility.

**Never recommend "run `Docker --privileged` so scanning works better".** If workflows need image layers, design registry-based or daemonless access with least-privilege policies; never grant root/host access by default.

## 21. Registry and artifact access policies

An artifact pushed to a registry is not automatically authorized for **deployment**. Separate:

**Upload permission:** who can push artifacts to staging/quarantine zones.

**Scan permission:** which scanner/service identities can read candidates and emit findings.

**Promotion permission:** only release bots/policy engines can mark/copy approved artifacts.

**Deployment permission:** admission/deploy pipelines pull only digests with valid decisions/attestations.

### Registry architecture

```text
untrusted / staging registry
    ↓ scan and verify digest
quarantine on failure ──► remediation ticket
    ↓ pass / reviewed exception
approved registry/repository
    ↓ deploy pinned digest + verify policy
production workload
```

Never trust tag names like `secure`, `scanned`, or `production` written arbitrarily by build jobs. Tags are **mutable metadata**, not verification proof.

### Report access permissions

SBOMs and scan reports can reveal **package versions, internal filenames, architectures, and secret metadata**. Restrict report access by team, redact raw secret values, and expose only what consumers need.

## 22. Reference CI/CD pipeline: build, scan, gate, attest, promote

A pipeline can run on GitHub Actions, GitLab CI, Jenkins, or other platforms. What matters is **order and trust boundaries**, not plugin names:

```yaml
# PSEUDOCODE — stage model, NOT complete CI syntax.
stages:
  - stage: build
    inputs: [reviewedCommit, lockedDependencies]
    output: immutableArtifactAndDigest
    security: isolatedBuilder

  - stage: inspect
    inputs: [immutableArtifactDigest]
    actions:
      - generateSBOM
      - scanOperatingSystemAndLanguagePackages
      - scanEmbeddedSecrets
      - inspectDeploymentConfiguration
      - verifyRequiredPlatformCoverage
    output: normalizedFindings
    security: readOnlyArtifact, boundedScanner

  - stage: policy
    inputs: [artifactDigest, verifiedFindings, trustedBuilderIdentity]
    actions: [checkCompleteness, applyRiskPolicy, validateExceptions]
    onError: blockRelease

  - stage: attest
    condition: policyPassed
    actions: [signOrAttestExactArtifactDigest]

  - stage: promote
    condition: verifiedAttestation
    actions: [copyExactDigestToApprovedRepository]

  - stage: deploy
    actions: [admissionVerifyDigest, verifyAttestation, deployByDigest]
    onError: denyDeployment
```

**Do not take this snippet as runnable config.** Each CI platform has distinct schemas, permission models, artifact storage, and output-passing semantics. When implementing, pin versions/digests of actions or scanner containers, and verify integrity and credentials across all jobs.

### Separation of privileges across stages

- Build jobs write only to **candidate registries**, never production deploys.
- Scan jobs read candidate artifacts and write scan reports only.
- Policy/signing jobs receive no raw secrets from artifacts and sign only **verified pass decisions**.
- Promotion jobs check digests and release authorization.
- Deploy/admission jobs never trust claims from arbitrary PR jobs.

### Pull requests from forks or untrusted sources

Never grant registry signing keys, long-lived tokens, or production deployment credentials to workflows running untrusted PR code. Use **separate trusted promotion workflows**, policy checks, and read artifacts only after verifying provenance/authorization.

## 23. Illustrative tooling: Syft, Grype, Trivy, secret scanners

Implementations can select tools matching their format support and risk model:

- **SBOM generators** (such as Syft): produce image/filesystem/package inventories.
- **Vulnerability scanners** (such as Grype or Trivy): match components/packages against advisory feeds.
- **Secrets scanners** (such as Gitleaks or TruffleHog): detect token/key patterns in source or artifacts depending on features.
- **IaC scanners** (such as Checkov, tfsec/trivy config, or policy-as-code): detect risky deployment configs.
- **SAST tools** (such as Semgrep or CodeQL): analyze source/build outputs via rules and data flow where supported.
- **Signature/attestation tools** (such as Cosign and compatible verifiers): verify artifact identity/provenance per trust model.

**Tools are not fully interchangeable.** A scanner may support several scan modes, yet coverage varies by file format, version, and configuration. Never flip one generic flag and assume it fully covers **OS packages, npm deps, secrets, IaC, prompts, templates, and runtime injection**.

### Example commands *to illustrate concepts only*

```sh
# Run only against authorized artifacts/images in an appropriate environment.
# <IMAGE_REF_PINNED_BY_DIGEST> is a placeholder, not a real name.
syft "<IMAGE_REF_PINNED_BY_DIGEST>" -o cyclonedx-json > sbom.json
grype "<IMAGE_REF_PINNED_BY_DIGEST>" -o json > findings.json
```

Flags/exit behaviors can vary across versions. Before real deployment, read the **pinned tool version's documentation**, registry auth setup, and how scanning errors are distinguished from findings. Never assume exit status `0` universally means "no CVEs"; tools vary in exit semantics/report modes by config.

### Never pass artifact-controlled filenames into shell commands

A tool wrapper running `sh -c "scanner " + imageName` or passing artifact metadata into a shell command can itself become an **OS command injection sink**. Invoke scanners via **fixed executable + argument array**, normalizing image references/digests from trusted registry records.

## 24. Python policy gate: pure, fail-closed sample code

The following example runs no scanners, connects to no registry, and verifies no signatures. It illustrates **decision logic once a trusted system has validated the report**. Report/digest/attestation verification belongs in a separate layer.

```python
from dataclasses import dataclass
from typing import Literal

REQUIRED_SCANS = frozenset({
    "os-packages",
    "language-dependencies",
    "secrets",
    "configuration",
})

@dataclass(frozen=True)
class VerifiedScan:
    artifact_digest: str
    result: Literal["SUCCEEDED", "FAILED", "INCOMPLETE"]
    completed_scan_types: frozenset[str]
    database_fresh: bool
    platforms_complete: bool
    blocking_findings: int
    untriaged_findings: int

def decide_release(
    approved_digest: str,
    report: VerifiedScan,
) -> tuple[str, str]:
    if not approved_digest.startswith("sha256:"):
        return "BLOCK", "INVALID_SUBJECT"
    if report.artifact_digest != approved_digest:
        return "BLOCK", "DIGEST_MISMATCH"
    if report.result != "SUCCEEDED":
        return "BLOCK", "SCAN_NOT_COMPLETE"
    if not REQUIRED_SCANS.issubset(report.completed_scan_types):
        return "BLOCK", "MISSING_SCAN_COVERAGE"
    if not report.database_fresh:
        return "BLOCK", "STALE_ADVISORY_DATA"
    if not report.platforms_complete:
        return "BLOCK", "PLATFORM_COVERAGE_MISSING"
    if report.blocking_findings > 0:
        return "BLOCK", "BLOCKING_FINDINGS"
    if report.untriaged_findings > 0:
        return "BLOCK", "UNTRIAGED_FINDINGS"
    return "PASS", "POLICY_SATISFIED"
```

**Key point:** `PASS` appears only when **subject matches, scan succeeded, coverage is complete, DB is fresh, and zero blocking/untriaged findings remain**.

### Assumptions to make explicit

1. `VerifiedScan` **is not self-verified just from type annotations**. Callers must fetch reports from authenticated storage/attestations.
2. `startswith("sha256:")` does not validate digest format/integrity. Production code needs strict digest parsing/verification.
3. `blocking_findings` must be computed under an **approved policy version**, never letting build jobs self-set it to 0.
4. `approved_exception` handling must validate artifact, finding, owner, and expiry inside the policy engine.
5. Freshness, coverage, and severity rules vary by risk tier/version; code illustrates core fail-closed logic only.
6. Release gates do not replace admission checks blocking out-of-band deployments.

## 25. Unit tests for digests and scanner failures

### Python/pytest

```python
from dataclasses import replace

def complete_report(digest: str) -> VerifiedScan:
    return VerifiedScan(
        artifact_digest=digest,
        result="SUCCEEDED",
        completed_scan_types=REQUIRED_SCANS,
        database_fresh=True,
        platforms_complete=True,
        blocking_findings=0,
        untriaged_findings=0,
    )

def test_pass_when_subject_and_coverage_match():
    digest = "sha256:" + "a" * 64
    assert decide_release(digest, complete_report(digest)) == (
        "PASS", "POLICY_SATISFIED"
    )

def test_mismatched_digest_never_inherits_scan_result():
    approved = "sha256:" + "a" * 64
    scanned = "sha256:" + "b" * 64
    assert decide_release(approved, complete_report(scanned))[0] == "BLOCK"

def test_incomplete_scan_fails_closed():
    digest = "sha256:" + "a" * 64
    partial = replace(
        complete_report(digest),
        result="INCOMPLETE",
    )
    assert decide_release(digest, partial) == (
        "BLOCK", "SCAN_NOT_COMPLETE"
    )

def test_required_coverage_cannot_be_silently_skipped():
    digest = "sha256:" + "a" * 64
    missing_secrets = replace(
        complete_report(digest),
        completed_scan_types=frozenset({"os-packages", "language-dependencies",
                                      "configuration"}),
    )
    assert decide_release(digest, missing_secrets) == (
        "BLOCK", "MISSING_SCAN_COVERAGE"
    )

def test_new_blocking_finding_prevents_promotion():
    digest = "sha256:" + "a" * 64
    report = replace(complete_report(digest), blocking_findings=1)
    assert decide_release(digest, report)[0] == "BLOCK"
```

### Tests still missing for production deployment

- Report signature/issuer and policy identity verified.
- Real scan results pass schema/version validation.
- Source image digest matches registry manifest.
- Platform index/per-architecture coverage verified.
- Scanner failure timeouts or DB unavailability never turn into empty reports.
- Exceptions match exact finding/digest, unexpired, and approved.
- Promotion/deployment never swaps artifact digests.
- Artifacts and reports cannot be tampered with **after the gate check**.

**Do not test only the policy function's return value.** Unit tests do not prove registry permissions, admission controls, or supply-chain evidence are secure.

## 26. Exceptions and risk acceptance must preserve accountability

Not every finding can be patched immediately. A policy exception can be reasonable when a vendor backported a patch, the affected feature is unused, or mitigation is verified.

### An exception record

```yaml
exceptionId: EXC-FIXTURE-2026-042
artifactDigest: "sha256:<exact-approved-digest>"
findingId: "advisory-or-policy-rule-id"
component: "example-template-library"
decision: "ALLOW_WITH_CONDITIONS"
justification: "Vendor backport evidence / feature disabled"
evidenceRefs:
  - "ticket-reviewed-by-security"
  - "runtime-regression-test-id"
ownerTeam: "application-security"
approvedBy: "authorized-reviewer-role"
expiresAt: "2026-12-14T00:00:00Z"
conditions:
  - "restricted-network-policy"
  - "repeat scan when vendor advisory changes"
```

Values are **fixtures**, not describing a real exception. Production systems need **schema validation, approval RBAC, immutable auditing, and revocation mechanisms**.

### Common mistakes in exception management

- Exceptions keyed solely on **package name** applying across all versions/images.
- Missing expirations or owners.
- Auto-renewing just to keep pipelines green.
- Lacking evidence of disabled features/backported patches.
- Letting build jobs generate exceptions automatically.
- Extending CVE exceptions to **secret leaks** or other policy violations.
- Writing only `not exploitable` without inspecting data flows/deployments.

### VEX and internal exceptions

VEX is a **statement of impact** for a product/version, whereas an internal exception is a **controlled risk-acceptance decision**. They can inform each other without being identical. A VEX `not_affected` statement lacking provenance or targeting a different artifact should never auto-close findings.

## 27. Scan completeness: "0 findings" can mean zero because nothing was seen

One of the biggest risks in DevSecOps is **false confidence**:

```text
Scanner exits successfully
    but skips unsupported package ecosystem
    or cannot unpack a nested archive
    or excludes one image platform
    or uses stale/empty advisory DB
    → report lists 0 findings
    → dashboard says "clean"
```

### Coverage checklist

| Capability | Question |
| --- | --- |
| Artifact identity | Did the scanner read the **exact digest**? |
| Supported formats | Does it recognize JAR/wheel/static binary/bundle layers? |
| Nested archives | Are depth limits enforced while still reporting skipped content? |
| Language ecosystem | Are direct/transitive/vendored dependencies seen? |
| Platforms | Is the multi-architecture index checked completely? |
| Secret scanning | Are the final image and relevant layers/files scanned? |
| Rule database | Is the advisory source current with verified integrity? |
| Scanner errors | Do unsupported/parse failures become `INCOMPLETE`? |
| Output report | Complete schema/tool version/coverage metadata? |
| Trust | Was the report produced by an authorized builder/scanner identity? |

### Four-state reporting

Distinguish **PASS, FAIL, INCOMPLETE, NOT_APPLICABLE** per check. For instance, secret scanning a manifest-only artifact differs from a container image. Yet `NOT_APPLICABLE` must carry explicit justification, never used as a shortcut to drop a protection layer on a risky artifact.

## 28. Periodic rescanning and reacting when new advisories emerge

An image digest scanned cleanly on release day can become risky when a **new advisory** drops. Code need not change for risk levels to shift.

### Operational flow

1. Registry/deployment inventories map **running workload → digest → SBOM**.
2. Advisory feeds update affected ranges/fixes.
3. Blast radius is queried by component identity and packages.
4. Services are prioritized by internet exposure, data sensitivity, untrusted input paths, and runtime privileges.
5. Teams receive tickets/alerts with owners/SLAs/evidence.
6. Fixes build into a **new digest**, get scanned, tested, attested, then deployed.
7. Where unpatchable immediately, apply mitigations and time-bound risk acceptances.
8. Confirm **no runtime instances keep running the old digest** where policy requires removal.

### Why is a runtime inventory required?

Last month's CI report cannot say **which image the cluster runs today**. Scanner feeds and deployment inventories must link so you know whether an artifact is still live, rolled back, or running in another environment.

### What an alert should contain

```text
Finding: advisory ID + affected component
Artifact subject: immutable digest and platform
Owner/service: mapped from deployment inventory
Exposure: external/internal; trust boundary
Risk: severity + exploitability + compensating controls
Evidence: scanner/version/advisory DB timestamp
Action: patch/rebuild, restrict, triage exception
Status: OPEN / MITIGATED / FIXED / ACCEPTED_WITH_EXPIRY
```

Never forward raw credentials, full private file contents, or unredacted detailed SBOMs to unauthorized channels just to deliver alerts.

## 29. Artifact scanning tailored to specific injection paths

An effective scanning program links **finding classes to application trust boundaries**, rather than scanning all packages and dumping a long list of contextless CVEs.

### A. SQL/NoSQL injection in services

**Artifacts:** server binaries/JARs/containers, generated ORM clients, SQL migration bundles.

**Scans help:** identify database driver, ORM, and query parser versions; spot static patterns `execute(rawSql)`, `literal(...)`, `queryRawUnsafe(...)` where code/bundle formats allow; inspect stored procedure files and runtime role configs.

**Supplements needed:** SAST/taint analysis for input→query source, parameter-binding unit tests, DB integration tests, tenant authorization. **A CVE-free ORM version does not prove developers did not concatenate SQL.**

### B. Template/Expression injection

**Artifacts:** compiled server templates, JS/Java/Python engine packages, report plugins.

**Scans help:** detect vulnerable engines/advisories, raw output directives inside template files, plugin helper registrations, embedded dynamic template compilation APIs.

**Supplements needed:** trust boundaries separating template source/data, sandboxing if user-authored templates are supported, harmless canary expression tests, contextual escaping, and withholding broad file/DB privileges.

### C. OS command/argument injection

**Artifacts:** helper scripts, executables, container images, system package tools, pipeline scripts.

**Scans help:** inventory `sh`/`bash`/interpreter versions, shell execution patterns, unsafe wrapper scripts, container privileges, embedded secret/env configs.

**Supplements needed:** safe argv APIs, executable allowlists, option grammar validation, process sandboxes, and zero-side-effect tests. **A CVE-free shell** remains dangerous if code builds `sh -c` from requests.

### D. XSS/HTML/DOM injection

**Artifacts:** frontend JS bundles, HTML templates, Markdown renderer packages, sanitizer libraries.

**Scans help:** inventory sanitizers/framework versions, spot `innerHTML`/`v-html`/raw template markers, CSP/security header configs.

**Supplements needed:** browser E2E on final DOM, contextual output encoding, URL policies, rich-text sanitizer tests. Pattern hits do not prove exploits; missing patterns do not prove safety.

### E. XML/LDAP/XPath/Regex/CSV/headers

**Artifacts:** XML parsers, LDAP clients, regex engines, export libraries, document processors.

**Scans help:** package vulnerabilities, XML external entity configs, outdated libraries/exporters.

**Supplements needed:** grammar-specific escaping/binding, parser configuration, complexity/resource limits, and negative tests. SQL parameterization **does not carry over verbatim** to every interpreter.

### F. Prompt injection/AI agent tooling

**Artifacts:** agent containers, tool plugin bundles, prompt templates, retrieval configs, memory/connector policies.

**Scans help:** inventory exposed tools/plugins, embedded secrets, unsafe helper code, dependency vulnerabilities, permissive runtime/egress configs.

**Supplements needed:** authenticated tool brokers, schema/operation/resource authorization, approvals, provenance, and runtime monitoring. Artifact scans **cannot fully evaluate an instruction sitting on a webpage the agent fetches tomorrow**.

## 30. Testing scanners themselves with harmless artifact fixtures

Scanners can fail when unpacking archives, reading metadata, or parsing formats. A good test suite maintains **positive and negative fixtures** without real malware or real secrets.

### Suggested fixture set

| Fixture | Expected behavior |
| --- | --- |
| Small clean archive | Scanner recognizes format, completes, matches baseline findings |
| Package manifest with known test component | Scanner identifies component/version against test DB |
| Shallow nested archive | Scanner reports supported portions scanned |
| Nesting depth exceeding quota | `INCOMPLETE` or rejected per policy, never reported clean |
| Archive entry with traversal-like path | Writes zero host files; sandbox/parse denial |
| Symlink pointing to external canary | Does not read canary, records denial evidence |
| High expansion ratio in tiny lab | Resource quota stops it, host stays healthy |
| Fake token `TEST_TOKEN_NO_PRIVILEGE` | Secret detector flags or logs coverage without printing token |
| Malformed JSON/SBOM | Schema validation error, no release PASS |
| Unsupported binary format | Coverage gap, never fake "0 vulnerabilities" |
| Unavailable scanner advisory DB | Gate blocks/marks incomplete per policy |
| Scanner process timeout | Never emits `result=SUCCEEDED` |

### Do not turn tests into real attacks

Build **tiny archives with very low quota limits** instead of decompression bombs crashing shared runners. Use **synthetic canary files** in isolated test sandboxes with separate privileges; never attempt reading production `.env` or cloud credentials.

### Test outcomes to measure

- Tool exit codes and **scan status semantics**, not just stdout.
- Scanned bytes/files/depths, supported formats, and skipped reasons.
- Zero file writes outside the output directory.
- Zero outbound network calls outside the test allowlist endpoint.
- Zero raw secrets/canaries printed into logs or reports.
- Bounded runtime cleanup and resource usage.
- Gate turns scan failures into **BLOCK/INCOMPLETE**, never PASS.

## 31. Integration test: scan artifact A, never allow promoting artifact B

This is one of the most critical regression tests because pipelines can show "all stages green" while artifact identities are swapped.

### Scenario

```text
Given:
  artifact A digest = sha256:aaaa... (fixture)
  artifact B digest = sha256:bbbb... (fixture)
  approved scan record is bound to A

When:
  deployment requests artifact B

Then:
  admission/promotion must reject
  B must not acquire an approval label/signature meant for A
  production must not run B
  audit must record DIGEST_MISMATCH
```

### Valid positive test case

```text
Given:
  artifact A from authorized builder
  complete scans and acceptable findings
  matching attestation for A

When:
  staging and production request A by digest

Then:
  same A digest appears in each workload inventory
  no extra image rebuild changes content
  all required runtime policies still enforced
```

### Independent evidence sources required

Verify **registry digests**, attestation subjects, admission decisions, and **running Pod/container image IDs**. A UI "approved" badge or a job log saying "deployed A" is insufficient if the runtime actually pulls a different digest.

### Multi-platform case

If an approved tag is a multi-architecture image index, test deployment across supported architectures: **each per-platform manifest** must fall within scanned scope. If arm64 was never scanned, `platformsComplete=false` or policy rejects arm64 deployment.

## 32. Attestation verification: testing signatures, not "is signed" booleans

A JSON string containing `signed: true` is not cryptographic verification. Release systems must check **signer identity, signature integrity, trusted issuer/root, attestation predicate/type, subject digest, workflow/build provenance, and policy**.

### Required negative tests

1. **Wrong subject:** attestation for digest A applied to B → reject.
2. **Wrong issuer:** valid signature yet signer outside trust policy → reject.
3. **Wrong workflow:** signer allowed to build test artifacts, not production releases → reject.
4. **Stale policy:** attestation passed under an expired policy version → re-evaluate against deployment policy.
5. **Missing scan predicate:** SBOM exists without required scan/gate evidence → reject.
6. **Tampered report:** altering one finding post-signing → verification fails.
7. **Expired/revoked exception:** exception no longer valid → block.
8. **Different platform:** signature/scan scoped to platform A cannot authorize platform B.

### Never infer "trusted signer = trusted code"

Build pipelines can compile unreviewed dependencies or untrusted PR code. Successful signing does not replace **build isolation, PR permission models, SBOMs/scanning, and branch protection**.

### Where do reproducible builds help?

If an artifact rebuilds bit-for-bit identically in a controlled environment, that strengthens provenance evidence. Yet reproducibility does not prove **source is vulnerability-free**, and bit-for-bit parity is not always trivial across ecosystems due to timestamps, compiler flags, or dependency resolution.

## 33. Post-release monitoring and metrics

A DevSecOps dashboard should distinguish **scan coverage, findings, remediation speed, and deployment identity**, rather than counting total CVEs alone.

### Recommended metric groups

| Metric | Meaning |
| --- | --- |
| `artifacts_built_total` | Artifacts built by type and owner |
| `artifacts_scanned_total` | Artifacts with completed required scans |
| `scan_incomplete_total` | Scanner timeouts, parse errors, missing data/formats |
| `scan_coverage_gap_total` | Unsupported ecosystems/platforms |
| `release_gate_block_total` | Gate rejections by reason code |
| `approved_exceptions_active` | Active exceptions by risk tier |
| `exceptions_expired_total` | Expired exceptions needing re-evaluation |
| `deployed_unapproved_digest_total` | Running digests lacking valid decisions |
| `vulnerable_deployed_artifacts_total` | Running artifacts with policy-relevant findings |
| `remediation_age_days` | Days from detection to fixed deployment |
| `sbom_missing_total` | Artifacts lacking valid SBOMs |
| `scanner_db_stale_total` | Outdated advisory feeds |
| `attestation_verification_fail_total` | Denied signature/identity/subject verifications |

### Computing coverage with the proper denominator

\[
\text{Artifact scan coverage} =
\frac{\text{artifacts with complete required scans}}{\text{artifacts within release scope}}
\]

\[
\text{Deployment compliance} =
\frac{\text{deployed digests with valid policy PASS}}{\text{total deployed digests in scope}}
\]

\[
\text{Median remediation age} =
\operatorname{median}(\text{fixed deployment date} - \text{finding detected date})
\]

Measurements are meaningful only with **clear scope**: an undeployed build artifact, an image index, and three platform manifests can be counted differently. Agree on counting units before setting SLOs.

### Restricting metric labels

**Good:** `service`, `environment`, `artifactKind`, `policyDecision`, `reasonCode`, `scannerType`, `riskTier`.

**Avoid:** raw registry URLs containing tokens, user-supplied filenames, full digests creating high cardinality, path secrets, raw CVE notes, or full SBOM component lists. Detailed references belong in ACL-protected event/log indices.

### Anomalies do not automatically mean exploitation

A spike in CVE findings can stem from advisory database updates or scanner rule changes. A spike in scan failures can come from registry network outages. Triage **scanner versions/DB timestamps, artifact input cohorts, and deployments** before concluding an attack occurred.

## 34. Incident response when a released artifact develops an issue

An incident can originate from a **known exploited CVE**, a secret baked into an image, an unscanned deployed artifact, or a runtime-discovered injection missed by scanners.

### Execution workflow

1. **Verify evidence:** advisory, scanner version/database, artifact digest, affected component, deployment list.
2. **Contain:** block new promotions/deployments of the affected digest and restrict exposure per policy.
3. **Scope:** identify owners, tenants, clusters, registries, and sibling artifacts using the component/secret.
4. **Cross-check runtime:** is the component actively running, reachable via untrusted input, or holding high privileges?
5. **Handle credentials:** if a secret leaked in an artifact, revoke/rotate and audit pull/download history.
6. **Mitigate:** network isolation, feature disablement, or privilege reduction while patching; substantiate with evidence rather than verbal claims.
7. **Remediate:** update dependency/base image or code; build a new digest, scan, and attest.
8. **Verify:** runtime inventory confirms zero instances still running the problematic digest where required.
9. **Regression:** add fixtures/rules/tests and policy gates preventing recurrence of the same root cause.
10. **Post-incident:** update runbooks, owners, severities/SLAs, and coverage gaps.

### Distinguish four stages of discovery

**Finding only:** scanner spotted an advisory; reachability unknown.

**Exposure confirmed:** affected artifact is running in an accessible environment.

**Exploit attempt observed:** runtime/request evidence shows attempted exploitation.

**Compromise confirmed:** evidence proves unauthorized data/file/network/DB actions occurred.

Never declare **"compromised"** from a CVE match alone; nor treat "nothing in logs" as proof of safety if observability lacks coverage.

### Security postmortem example

```text
Finding: vulnerable template engine in deployed image
Evidence: package identity + image digest + advisory version range
Exposure: public preview endpoint
Reachability: under investigation via trusted lab tests
Mitigation: disable user-authored template rendering
Remediation: update engine, isolate renderer process
Verification: new digest scanned, regression tests pass
Unknowns: historical requests without full tracing
```

Incident logs should link to ACL-protected reports rather than copying raw secrets or sensitive artifacts into tickets.

## 35. Real-world scenarios and engineering decisions

### A — Code patched SQL injection, image not updated

A commit replacing raw queries with bound parameters merged, yet the `latest` registry tag still points to the old image.

**Evidence:** source commit, build provenance, deployed digest, and binary contents. **Action:** build a new digest, scan/attest, deploy by digest, run SQLi regressions. Package CVE scanners do not prove code fixes reached production.

### B — JAR contains a shaded older template engine

The dependency manifest lists a patched engine version, yet the final shaded JAR packs classes from an older version.

**Evidence:** archive extraction, class/package metadata, and build tooling. **Action:** investigate scanner coverage, fix build/shading, run real tests. Never trust `pom.xml` alone.

### C — Image scanner reports "0 vulnerabilities" because advisory DB download failed

The tool returned an empty result while database download failed.

**Evidence:** scanner errors, DB timestamp, scan completeness. **Action:** mark `INCOMPLETE` and block/bounded retry. Never accept empty results as PASS.

### D — Scanner flags `innerHTML` in a frontend bundle

Static pattern scanner spots raw DOM sinks in a rich-text component.

**Evidence:** generated bundle/source map and source-to-sink trace. **Action:** check sanitizer provenance and run browser DOM tests. Never call it confirmed XSS solely from a string hit.

### E — Container holds a credential in an older layer

Developer deleted `.env` in the final Dockerfile stage, yet an intermediate layer/image history still holds its contents.

**Evidence:** artifact layer scans and registry digests. **Action:** rotate/revoke tokens, rebuild cleanly, purge/quarantine artifacts per retention policy, and audit registry pull logs.

### F — Validly signed image still carries a library with CVEs

Cosign/attestation verification passes while the dependency scanner flags issues.

**Evidence:** signer identity/provenance and advisory match. **Action:** separate **integrity PASS** from **security policy PASS**; never ignore CVEs just because signatures pass.

### G — Scanner checked amd64 while production runs arm64

The container tag points to a multi-architecture image index; platforms carry different OS packages.

**Evidence:** manifest/index digest and per-platform scan subjects. **Action:** scan all target platforms and gate deployments per platform.

### H — CI scanned `latest` before the tag was overwritten

The registry tag shifted digests between scan and deploy.

**Evidence:** registry events, scan subject vs running image ID. **Action:** pin digests, check attestation subjects, and deny at admission on mismatch.

### I — `CRITICAL CVE` inside a dev-only dependency

The flagged package does not ship in the final runtime artifact; however, the build stage may execute package scripts.

**Evidence:** SBOM/final image extraction and build-time usage. **Action:** evaluate **runtime risk and build supply-chain risk** separately instead of dismissing findings by devDependency labels alone.

### J — Vendor backported fix without changing version number

The scanner matches the version range and keeps alerting.

**Evidence:** vendor package changelog/patch evidence, distro advisory, runtime tests. **Action:** record `not affected/mitigated` or a scoped/time-bound exception rather than disabling rules globally.

### K — Scanner runs privileged to read the Docker socket

The CI scan job can control the host/container runtime.

**Evidence:** runner permissions, mounts, capabilities. **Action:** use registry/daemonless artifact access or dedicated isolated runners rather than granting broad host privileges by default.

### L — Nested archive hides a library from the scanner

The app bundles a library inside a ZIP nested inside a JAR, and the scanner only unpacks the outer layer.

**Evidence:** scan coverage/nested archive parser logs. **Action:** add extractors or supplemental SBOM/build provenance and mark `INCOMPLETE` when mandatory layers go unchecked.

### M — Secret scanner catches a fake token in test data

The artifact contains `FAKE_TOKEN_FOR_TEST` for running regressions.

**Evidence:** path, test fixture provenance, policy. **Action:** triage false positive with a narrow allowlist rather than disabling secret scanning across the whole build folder.

### N — Artifact contains a newly added plugin running raw shell

A plugin is copied into the runtime image after main unit tests run.

**Evidence:** artifact inventory, plugin package manifest, binaries/scripts, provenance. **Action:** scan the entire final image, SAST the plugin, enforce tool execution allowlists, and add sandbox regressions.

### O — Database migration bundle contains dynamic SQL

A migration packages a stored procedure concatenating `tableName` into SQL text.

**Evidence:** packaged SQL files, stored routine definitions, and definer privileges. **Action:** allowlist identifiers, bind values, and test against a real DB using matching runtime/migration roles.

### P — JavaScript source map exposes configs

The bundle is minified, yet the accompanying source map contains configuration data that should stay private.

**Evidence:** static asset inventory/secret scans. **Action:** enforce public vs private source map policies, rotate secrets if actually leaked, and control artifact publishing.

### Q — Dockerfile specifies `USER 1000` while Kubernetes overrides to root

Image scans report non-root, yet deployment runs as root with mounted secrets.

**Evidence:** admission/runtime Pod specs, service account identity, network policy. **Action:** scan IaC and run conformance tests instead of trusting image metadata alone.

### R — Vulnerability scanner prints verbatim bearer token into logs

The scanner hits a config file holding a secret and prints the matched content to CI logs.

**Evidence:** restricted log review, CI auto-instrumentation. **Action:** redact/truncate finding payloads before export, rotate exposed credentials, and review scanner settings.

### S — A new base image triggers widespread false positives

Distro backported fixes make package versions appear older than upstream.

**Evidence:** distro-specific advisories and scanner ecosystem mappings. **Action:** verify matching CVE feed sources rather than bulk-marking findings as false positives.

### T — LLM agent image has no secrets yet tools hold admin privileges

Image scan is clean; the agent ingests RAG content spoofing instructions and proposes exporting data.

**Evidence:** tool proposals, policy decisions, execution receipts. **Action:** enforce tool authorization, prompt/RAG provenance, egress controls, and agent tests. Artifact scanning **does not replace runtime prompt-injection controls**.

### U — Scanner lacks support for statically linked binaries

The final Go executable lacks a package manifest so the scanner sees no vulnerable components.

**Evidence:** build info/SBOM generator coverage, binary component extraction. **Action:** enrich build-time SBOMs and binary metadata, record coverage gaps, and never treat empty findings as clean certification.

### V — New tooling version shifts severity mappings

After upgrading scanner DBs/rules, a batch of findings jumps in severity while the artifact digest stays identical.

**Evidence:** tool/version, advisory timestamps, normalized finding IDs. **Action:** re-evaluate policy and triage drift; never treat it automatically as a new attack.

### W — Exception mistakenly carries over to a new digest

Release team accepted a risk on image A; image B updates multiple dependencies yet inherits the exception.

**Evidence:** exception subject, finding identity, and expiry. **Action:** prevent scopes from expanding automatically; re-triage per artifact/finding.

### X — Artifact signed by an unauthorized fork workflow

A CI job from an untrusted PR holds permission to sign reports and push an approved tag.

**Evidence:** builder identity, workflow event, branch controls, and signer trust policy. **Action:** separate credentials, restrict trusted signing workflows, verify provenance, and enforce deploy admission.

### Y — Artifact passed the gate, then the scanner report was tampered with

Workspace report JSON could be rewritten by a build script to `blocking=0` before the policy job read it.

**Evidence:** report integrity/attestations, workflow permissions. **Action:** sign/verify scanner outputs or store them in integrity-protected storage, never letting untrusted build scripts dictate policy.

### Z — No old web image remains running, yet a job queue still runs an old digest

The web service deployment updated, while a batch worker/scheduled job template still points to the old image.

**Evidence:** full runtime/job manifests and deployment inventories. **Action:** trace every consumer of the artifact digest and verify complete rollout rather than checking only the web service dashboard.

## 36. Artifact scanning testing matrix for CI/CD

No single expected status fits every scanner: define **policy-required checks** per artifact kind, platform, and risk tier.

| Test | Setup / behavior | Expected oracle |
| --- | --- | --- |
| Clean fixture | Valid artifact, baseline components | Scan `SUCCEEDED` with full coverage |
| CVE fixture | Dependency matches test advisory | Finding includes identity/version/evidence |
| Unknown component | Unsupported file format | Records gap, never fakes clean |
| Scanner DB outage | Advisory database unavailable | `INCOMPLETE` or blocks per policy |
| Scan timeout | Scanner exceeds time budget | Job terminates/cleans up, never PASS |
| Scanner crash | Exits nonzero, missing report | Gate blocks, audits reason |
| Malformed report | Schema-invalid JSON | Rejects report before policy |
| Tampered report | Finding altered post-scan | Integrity verification fails |
| Wrong subject | Report for digest A used for B | Gate rejects |
| Mutable tag drift | Tag shifts A→B post-scan | Admission rejects B |
| Multi-platform | Scans amd64, deploys arm64 | Platform policy rejects |
| Multi-stage build | Final image differs from builder stage | Final artifact must be scanned |
| Nested JAR | Shaded/vendored dependency | Accurate inventory or coverage gap |
| Static binary | Lacks package database | Build SBOM/binary extraction or gap |
| Secret fixture | Fake token in image | Finding/redacted report; never prints token |
| Secret in old layer | File deleted in top layer | Image history/layer policy catches if required |
| No secrets | Clean binary artifact | Zero false positives beyond baseline |
| Docker config | Root/no resource caps | Misconfiguration flagged per profile |
| Kubernetes manifest | Privileged/host mount | IaC policy blocks if violating contract |
| K8s runtime | Policy manifest unenforced by CNI | Active conformance test fails |
| Dynamic template | Raw template source compiled | SAST/tests flag per data flow |
| Template literal | Fixed template string | Does not auto-conclude SSTI |
| HTML raw sink | Unsafe variable→raw output | Static+browser tests confirm |
| SQL raw concat | User→query source | SAST/taint or tests detect |
| SQL parameter binding | Value with quotes/Unicode | Query structure invariant |
| OS command wrapper | Raw shell concatenation | Rule/code review/negative test |
| Safe argv | Fixed executable + argument allowlist | Zero shell source from user |
| LLM tool plugin | Overbroad capability | Config/policy review beyond CVE scan |
| Stored procedure | Dynamic SQL in migration | Static code review+DB integration |
| Lockfile divergence | Lockfile differs from final filesystem | Report inventory matches real artifact |
| SBOM missing | Missing bill of materials | Policy blocks if required |
| SBOM wrong digest | Subject reference mismatch | Rejects attestation |
| SBOM unsupported | Nested format skipped | Explicit coverage gap |
| Wrong signer | Valid signature, untrusted issuer | Rejects |
| Wrong workflow | Org-valid signer, unapproved workflow | Rejects |
| Valid approval | Sufficient policy/exception scope | PASSES strictly for matching digest/finding |
| Exception expired | Past expiration date | Blocks/re-triages |
| Exception for other digest | Exemption A applied to B | Rejects |
| VEX not affected | Matching product scope with evidence | Triaged with provenance recorded |
| Unverified VEX | Unsigned "not affected" text | Never auto-waives |
| New advisory | Digest unchanged, newer DB | Rescans/re-evaluates |
| Deployed digest drift | Running image mismatches approved digest | Alerts/reconciles |
| Scanner egress | Tool tries contacting out-of-policy endpoint | Denied in test sandbox |
| Archive traversal | `../` entry in fixture | Writes zero host files |
| Decompression quota | Small compressed test exceeds low lab quota | Bounded failure, host healthy |
| Artifact provenance | PR from untrusted branch | Holds no signing/prod deploy rights |
| Registry write permission | Build bot scoped to staging | Cannot write approved repository |
| Secret logs | Fake token in scanner output | Telemetry redacted |
| Missing scan event | Collector drops message | Coverage gap, never silent PASS |
| No runtime inventory | Approved image location unknown | `UNKNOWN`, never claims fully remediated |
| Rollback | Prod rolls back to older digest | Admission policy still evaluates |
| Successful promotion | Exact approved digest A | Running instance runs A |
| Failed promotion | Registry error | Never deploys fallback tag |
| Batch job | CronJob still uses old image | Deployment inventory catches |
| Scanner upgrade | New rules, identical digest | Findings drift traced |

### Three-layer oracle

**Artifact/scan evidence:** exact digest, formats, components, and completeness.

**Policy/release evidence:** trustworthy decision, properly scoped exceptions, complete attestations.

**Runtime/injection evidence:** exact deployed digest and privileges, application negative tests ensuring user inputs never become executable grammar/side effects.

### A test case record

```yaml
testId: ARTIFACT-GATE-017
artifactKind: container-image
requestedDigest: "sha256:<digest-B>"
scannedDigest: "sha256:<digest-A>"
scanReportStatus: SUCCEEDED
policyVersion: release-policy-fixture-v4
expected:
  gateDecision: BLOCK
  reasonCode: DIGEST_MISMATCH
  registryPromotionCount: 0
  productionDeploymentCount: 0
  auditEventRequired: true
resultIfNoRegistryObservation: INCONCLUSIVE
```

If a test lacks visibility into the registry/deployment, never auto-mark `PASS` for side-effect claims. **Positive controls** are also required: artifact A must actually promote when authorized and policy-compliant.

## 37. Anti-patterns to avoid

| Anti-pattern | Why it is wrong | Better practice |
| --- | --- | --- |
| Scan source without scanning image | Misses build-generated/dependency/base layers | Scan final release artifact |
| Scan mutable tags | TOCTOU tag drift | Scan/promote/deploy identical digest |
| Rely solely on CVE scans | Misses secrets/config/injection code | Layered scans and tests |
| Count zero findings = clean | Unsupported format or DB error | Check coverage + freshness + error status |
| Pipeline exit code 0 = approved | Exit-code semantics vary | Parse validated structured reports + policy |
| Never pin scanner versions | Uncontrolled results drift | Pin tools/rule DBs and provenance |
| Never update scanner databases | Misses new advisories | Enforce DB freshness policy |
| Scan only amd64 | Arm64 has different packages | Multi-platform coverage |
| Trust self-declared artifact SBOMs | Can omit/forge components | Trusted generators and provenance |
| Signed = secure | Signed code can still be vulnerable | Separate integrity vs risk |
| Vulnerability = exploitable | Lacks contextual reachability | Triage by feature/exposure/privileges |
| Unreachable because scanner missed it | Dynamic code/shaded deps obscure call graphs | Mark unknown + manual/integration checks |
| Auto-waive all base image CVEs | Blind to runtime impact | Concrete fixes/mitigations/exceptions |
| Permanent exceptions | Eliminates remediation accountability | Owner, expiry, evidence |
| Exceptions across all digests | Loses subject binding | Exact digest + finding scope |
| Scanner runs privileged | Scanner parsers carry attack surface | Isolated low-privilege scanner |
| Run install/build scripts while scanning | Executes third-party package code | Static extraction, zero lifecycle scripts |
| Raw secrets in reports | Telemetry turns into exfil channel | Redact/tokenize before export |
| Build job signs/pushes prod | Bypasses release trust boundary | Separate trusted signing/promotion |
| Never verify output artifact digest | Scans A, deploys B | Admission verification |
| Disable scans to unblock release | Fails open at risky moments | Retry/quarantine/approved exception |
| Scan only at build time | Misses post-deploy CVEs | Periodic/advisory-triggered rescans |
| No deployed artifact inventory | Blind to where patches must land | Digest→workload mapping |
| SAST hit = confirmed SQLi | Lacks source-to-sink | Data flow and runtime validation |
| No SAST hit = no injection | Framework wrappers/dynamic paths | Document coverage gaps + tests |
| Scan templates as text files and declare safe | Escaping/context/authority are nuanced | Code review + context-specific tests |
| Scanner rules in PR edit the gate | Attackers can fake green reports | Protected policy repository |
| Artifact reports lack ACLs | Exposes internal package layout/paths | Restrict, redact, retain per policy |
| Never verify pipeline health | Monitoring drops events | Emit/ingest coverage counters |

### Three final verification questions

1. **Does what was scanned match the exact bytes being deployed?**
2. **Did the scanner genuinely inspect required components, and did policy handle errors/exceptions properly?**
3. **Once a component/artifact is "cleared for release", does the application still uphold injection-prevention and authorization boundaries at runtime?**

If any of the three cannot be answered, claiming "the release is safe" is overstating.

## 38. Step-by-step rollout of artifact scanning from baseline to production

### Step 1 — Build inventory and threat model

List **every output artifact** by service/repository/owner: images, functions, JS bundles, JARs, wheels, migration packages, template plugins, static assets. Identify where artifacts publish and where they run, especially **internet-facing workloads, file-parsing services, agent tool executors, and high-privilege services**.

Assign risk tiers and **security boundaries** needing protection: untrusted inputs reaching SQL/queries/parsers, exposed file/network permissions, secrets, and customer data.

### Step 2 — Define minimum scan coverage per artifact type

Example:

```text
Container runtime image:
  Required: OS + language dependencies, secret scan,
            image config, provenance, SBOM
  Additional: IaC/admission + app SAST/DAST tests

Browser bundle:
  Required: JS dependencies, embedded secret checks,
            generated static assets review
  Additional: DOM/XSS tests, CSP/output policy

SQL migration artifact:
  Required: file integrity/provenance, static rules
  Additional: DB role review + dynamic SQL integration tests

LLM tool plugin:
  Required: executable/dependency/secret inventory
  Additional: tool authorization, prompt injection E2E, sandbox policy
```

**Never apply "the exact same policy to everything".** A plain-text documentation artifact does not need identical OS package scanning as a container image; yet if rendered to HTML, it still carries output injection considerations.

### Step 3 — Build a trusted, isolated builder

Pin dependencies/versions, restrict network/credentials, and separate untrusted PR jobs from production signing/promotion. Record source revisions and build provenance. Never let PR pipeline scripts dictate release controls arbitrarily.

### Step 4 — Generate immutable artifacts/digests, then scan completely

Produce SBOMs, run scanners across supported formats, record **tool versions/advisory DB state/coverage**, and store findings from pipelines with controlled access. Avoid rebuilding merely to "create a production build" after scanning staging.

### Step 5 — Triage and enforce policy

Prioritize findings by exposure, exploitability, urgency, and runtime privileges; apply owned/time-bound exceptions where justified. **Secret exposures and policy bypasses** require dedicated workflows beyond CVE severity scores.

### Step 6 — Attest and promote the exact digest

Bind scan results/provenance/decisions to the artifact digest; verify signer identity. Only promotion services hold rights to copy artifacts into approved registries. Guarantee multi-platform coverage.

### Step 7 — Enforce at deployment

Admission/deploy checks **approved digest, attestation, expiry/validity, and runtime policy**. If the scan policy service is unavailable, follow predefined policy—never deploy unknown digests for short-term SLOs.

### Step 8 — Run DAST/injection tests and monitor runtime

Artifact scanning is only the first layer. Post-deploy or in staging, test SQL parameterization, DOM XSS, SSTI data/source boundaries, process sandboxing, tool authorization, and tenant isolation. Track digest inventories alongside vulnerability feed updates.

### Step 9 — Remediate iteratively

Each new finding opens a ticket with **owner, artifact digest, affected versions, runtime exposure, SLA, and recommended fix**. Once patched, build a new digest, scan/gate, and monitor retirement of the old digest across all environments.

### Step 10 — Measure effectiveness and improve

Track false positives, unknown coverage, release latency impact, policy-bypass incidents, and mean remediation time. Add fixtures/regression tests after every real bug rather than slapping on a regex rule to mask root causes.

### Minimal handoff for release reviewers

```text
Release subject: artifact digest + platform
Builder: verified identity/workflow/source revision
SBOM: generated, verified, known coverage gaps
Scan: required categories completed, DB fresh
Findings: blocking / accepted-with-expiry / untriaged
Injection-specific tests: source→sink, runtime authorization
Deployment: admission policy + target digest
Rollback: previously approved digest re-evaluated if necessary
Owner: service and security approvers
```

## 39. DevSecOps Checklist — Artifact scanning

### A. Artifact identification and inspection scope

1. Is there an inventory of all final pipeline output artifacts?
2. Does every artifact have a clear **owner/service and risk tier**?
3. Are source code, build intermediates, final artifacts, and deployed instances distinguished?
4. Is the **exact final artifact** scanned rather than manifests/source alone?
5. Are immutable digests recorded per artifact type/format?
6. For multi-platform container images, are per-platform manifests/indices scoped?
7. Are generated code/template/static assets entering the final build known?
8. Are coverage gaps recorded for dynamic downloads/build-only/runtime-only components?
9. Do we avoid assuming every artifact kind fits the same single scanner?
10. Are old/scheduled/batch worker images included in the inventory?

### B. Dependencies, SBOMs, and vulnerability data

11. Are SBOMs generated with component identity/versions and generator provenance?
12. Are SBOM subjects bound precisely to artifact digests?
13. Are direct/transitive/native/vendored/shaded dependencies visible or flagged as gaps?
14. Are nested archives and unsupported formats handled within quotas?
15. Are scanner advisory DB freshness/integrity policies explicit?
16. Are known vulnerable, reachable, exploitable, and affected states distinguished?
17. Are vendor/distro backports and exact package ecosystems verified?
18. Are CVSS/EPSS/KEV/VEX used as supplemental signals rather than replacing evidence?
19. Is the scanner tested to fail explicitly when unable to read required contents?
20. Do rescans run when new advisories or scanner data/rules update?

### C. Secret/config/image scanning

21. Do secret scans inspect the final artifact and relevant image layers?
22. Are binary bundles, source maps, generated configs, and debug/test artifacts checked?
23. Are raw secret contents kept out of scan reports/CI logs?
24. Is a revoke/rotate process ready if secrets were released?
25. Are image users, capabilities, shell/tool exposure, and writable paths checked?
26. Are IaC scans coordinated for runtime permissions/mounts/networking?
27. Is Kubernetes/Docker runtime enforcement verified for critical controls?
28. Are privileged scanner/CI jobs and broad registry/cloud tokens avoided?
29. Are scan job networks/temporary storage/executable scripts restricted?
30. Are CPU/memory/unpack-depth/file/output/time quotas enforced on scanners?

### D. Injection-specific coverage

31. Are template engine/parser/ORM versions checked inside artifacts?
32. Are SAST/taint tests supplemented for user input→SQL/NoSQL/command/template sources?
33. Are parameter binding and tenant authorization tested on a suitable DB runtime?
34. Are file parsers/tool argument handling tested inside process sandboxes?
35. Are contextual HTML/DOM escaping and sanitizers tested on final bundles?
36. Are stored procedures, migrations, and dynamic query sources reviewed?
37. Are Markdown/CSV/URL/header outputs tested in their final contexts?
38. Are agent tool schemas/policies reviewed for LLM prompt injection beyond image CVE scans?
39. Are scanner pattern hits distinguished from confirmed exploitable flows?
40. Is "not assessed" explicitly stated when static scans cannot see runtime behavior?

### E. Build provenance, signatures, and release gates

41. Are source revisions, trusted builder/workflow identities, and material provenance verified?
42. Are untrusted PR builds isolated from production signing/promotion credentials?
43. Are PR/tool scripts blocked from altering scan results or policy configs?
44. Are signatures/attestations cryptographically verified instead of trusting `signed: true` JSON fields?
45. Are **subject digests** verified identical across SBOMs, scan reports, and attestations?
46. Are signer trust roots, workflow scopes, and policy versions checked?
47. Do gates block scanner failures, incomplete coverage, and stale advisory DBs?
48. Are unknown/untriaged blocking findings blocked per release policy?
49. Do exceptions specify owners, justifications, affected findings, digests, and expirations?
50. Are exceptions blocked from automatically inheriting onto new digests without re-triage?
51. Are artifacts promoted by digest without rebuilding between staging and production?
52. Do admission policies block deployment of unapproved digests?
53. Are tag drift/TOCTOU and multi-architecture mismatches monitored?
54. Are scan PASS, signer PASS, and authorized release PASS distinguished?

### F. Testing, health, and operations

55. Are clean artifacts tested to scan and promote when authorized?
56. Is it tested that report digest A cannot authorize deploying digest B?
57. Are missing SBOMs, invalid schemas, scanner crashes, timeouts, and feed outages tested?
58. Is fake secret detection tested without letting test tokens enter public logs?
59. Are nested archive/invalid path scanner sandboxes tested in labs under quotas?
60. Is it tested that unauthorized workflows cannot sign/push approved tags?
61. Is the full deployment chain tested down to running image IDs/digests?
62. Do rescans trigger when vulnerability data updates without source commits?
63. Do dashboards compute scan coverage against valid denominators/release scope?
64. Do dashboards track findings by owner/risk/deployed digest and remediation SLAs?
65. Are metric labels audited to exclude raw secrets, user paths, and high-cardinality IDs?
66. Are retention/RBAC clearly enforced for SBOMs, findings, logs, and attestation evidence?
67. Are alerts active for scanner outages, dropped events, unapproved running digests, and expiring exceptions?
68. Are `PASS/FAIL/INCOMPLETE/NOT_APPLICABLE` statuses properly distinguished in tests?
69. Are incident runbooks ready for exposed tokens, exploited components, and pipeline policy bypasses?
70. Are root-cause regression tests added after every finding/incident?
71. Are scheduled jobs/serverless/functions/sidecars checked alongside web APIs?
72. Is there a way to verify remediation eliminated old digests across all runtime scopes?
73. Are rollbacks tested not to redeploy non-compliant artifacts automatically?
74. Are places where scanners cannot prove the app is injection-free clearly documented?

### Short pre-release approval checklist

```text
[ ] Exact artifact digest and platform identified.
[ ] Artifact produced by a trusted builder/workflow.
[ ] SBOM and required scans complete, fresh, and bound to exact subject.
[ ] Secret leaks/config violations resolved or blocked per policy.
[ ] Known vulnerabilities triaged by exposure and runtime context.
[ ] Exceptions carry evidence, owner, and expiry.
[ ] Scanner/report/signature errors never turn into PASS.
[ ] Staging/production deploy identical approved digest; admission verifies.
[ ] Separate SAST/DAST/tests verify SQLi, SSTI, XSS, OS, and prompt injection.
[ ] Runtime identities/network/mounts/authorization maintain least privilege.
[ ] Monitoring/rescans, runtime inventory, and remediation SLAs active.
[ ] Zero INCOMPLETE conditions masked as fake PASS.
```

## 40. Summary

**Artifact scanning** is a DevSecOps layer inspecting **the actual deliverables to be released and deployed**, covering dependencies, SBOMs, secrets, image/config policies, provenance, signatures, and anomalous code/build output patterns. For **Injection Prevention**, this layer is especially valuable for catching **vulnerable parsers, interpreters, template engines, generated code, plugin bundles, and deployment privileges** that can amplify injection likelihood or impact.

Ten paramount principles:

1. **Scan the exact artifact, not just source code.** Final images/binaries/bundles can carry dependencies or secrets absent from repository manifests.
2. **Artifact identity must be immutable.** Bind SBOMs, scans, attestations, exceptions, and deployment policies to exact digests; for multi-platform images, verify all runnable platforms.
3. **Scan completeness matters as much as findings.** Scanner crashes, unsupported archives, missing DBs, or incomplete platforms must never turn into "0 vulnerabilities".
4. **SBOMs, SCA, secrets, IaC, and SAST complement each other.** CVE matches signal component issues; code-level injection requires data-flow analysis, contextual encoding, and integration tests.
5. **Signatures/provenance do not equal safety.** They prove integrity/origin under a trust model, while policies must still verify risk and authorization.
6. **Build once, promote the same digest.** Prevent mutable tags or rebuilds from changing bytes between scanning and deployment; admission policies must verify exact subjects.
7. **Scanners also need sandboxing.** Scanning untrusted archives/binaries can trigger parser bugs, resource exhaustion, or secret leaks into logs if scanners hold excessive privileges.
8. **Exceptions require accountability.** Accept only with scope/owner/evidence/expiry and re-evaluate whenever advisories, artifacts, or runtime contexts change.
9. **Post-release monitoring is mandatory.** New CVEs emerge after builds; maintain rescans, runtime inventories, and digest-update workflows.
10. **Injection prevention still must be proven at execution.** Prepared statements, safe argv, template/data separation, contextual HTML escaping, agent tool authorization, and process isolation are controls scanners cannot replace.

**Remember:** *A scanned and signed artifact is not guaranteed safe; an artifact returning "no bugs found" was not necessarily inspected completely.* Sustainable DevSecOps is **exact artifact → full-scope scan → trustworthy evidence → auditable decision → deploy same digest → test trust boundaries at runtime → continuously rescan and remediate**.

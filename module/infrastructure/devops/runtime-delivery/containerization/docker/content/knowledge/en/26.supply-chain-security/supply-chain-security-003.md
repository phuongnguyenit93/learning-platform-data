# Image Vulnerability Scanning and Interpreting Results in Usage Context

A container image may report **12 HIGH vulnerabilities**, yet that alone does not answer: **can the running service actually be exploited in the disclosed ways, and which issue needs to be fixed first?** Conversely, a report showing **0 CVEs** does not prove an image is safe: the tool may fail to detect custom-compiled libraries, lack advisories for new bugs, misparse distro versions, or the application may have logic and configuration flaws outside the scan's scope.

Within the **Supply Chain Security** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, this lesson guides you through **Docker image vulnerability scanning, checking result quality, and prioritizing remediation in usage context**. Concepts connect to Docker Engine, Dockerfiles, BuildKit/multi-stage builds, image layers, registries, Compose, resource/network controls, and operational security practices.

**Overarching principle:** scan results are **signals for investigation**, not standalone proof that an image has been exploited or is completely free of risk. Decisions must rely on **the right artifact**, **exact packages/versions**, **actual exploitability**, **exposure paths to attackers**, **business impact**, and **remediation feasibility**.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish vulnerability scanning, Software Bill of Materials (**SBOM**), secret scanning, misconfiguration checks, image signing, and runtime monitoring.
2. Identify the exact image reference, **digest**, platform (`linux/amd64` or `linux/arm64`), and scope of base image vs. application dependencies to scan.
3. Run inspection commands using **Docker Scout**, **Trivy**, or **Grype** when installed and authorized to access the image.
4. Read package name, installed version, fixed version, distro namespace, vulnerability ID, advisory, severity, confidence, and package location within the image.
5. Explain differences between **CVSS**, **EPSS**, **CISA KEV**, reachability, exposure, business impact, and **VEX**.
6. Distinguish **true positives not exploitable in this context**, **false positives**, **false negatives**, **unfixed issues**, and **backported patches**.
7. Build a remediation priority table for internet-facing APIs, internal workers, build-only dependencies, privileged images, or services holding sensitive data.
8. Propose sound remediation: upgrading base images, upgrading libraries, removing unnecessary packages, rebuilding/redeploying by digest, reducing privileges, or applying temporary mitigations.
9. Integrate scanning into CI/CD with fail gates, scanner error handling, time-bound exceptions, and re-scanning when advisories/databases update.
10. Complete an illustrative build–SBOM–scan–triage–remediate–rescan lab **without fabricating CVEs** and without relying on a fixed finding count.

## 1. What is image vulnerability scanning really?

An image is constructed from a Dockerfile, base image, `RUN` instructions, package managers, application libraries, and files `COPY`ed into runtime. A scanner attempts to **identify software components** (name, version, ecosystem, origin) and match them against **vulnerability/advisory databases**.

~~~mermaid
flowchart TD
    A["Dockerfile + source + lockfile"] --> B["BuildKit: build OCI/Docker image"]
    C["Base image and OS packages"] --> B
    B --> D["Image by digest + platform"]
    D --> E["Analyze packages / SBOM"]
    E --> F["Match against CVE, GHSA, OS vendor advisories"]
    F --> G["Findings: package, version, severity, fix"]
    G --> H["Triage: deployment, reachability, impact, KEV/EPSS"]
    H --> I["Fix / mitigation / substantiated VEX"]
    I --> J["Rebuild and rescan new artifact"]
    J --> K["Deploy + monitor new advisories"]
~~~

A scanner **does not** normally test exploits, prove attack paths, or know which users a running configuration serves. Results are **matches** between the image's inventory and vulnerability data, each carrying its own confidence level and limitations.

### 1.1. Different types of checks

| Check type | Question it can answer | What it does not automatically guarantee |
| --- | --- | --- |
| **Vulnerability scan** | Which software in the image has known advisories? | That the advisory is definitely exploitable in this app |
| **SBOM** | Which components, versions/PURLs exist? | That those components are safe or CVE-free |
| **Secret scan** | Are there signs of credentials/keys in files/layers? | That all secrets were found or keys revoked |
| **Misconfiguration scan** | Do Dockerfile/image configs show risky patterns? | That network/Compose/runtime are completely safe |
| **Image signature/attestation** | Who signed/attested the artifact, and what provenance exists? | That the content contains no vulnerabilities |
| **Runtime detection** | Does the process show abnormal behavior/connections while running? | Detection of all dormant vulnerabilities |
| **Penetration test/code review** | What are concrete attack paths and logic flaws? | That all dependencies with CVEs are patched |

Techniques **complement each other**. If a CVE scan finds no bugs, you still need to check auth, input validation, secret handling, network segmentation, and health/observability.

### 1.2. Why can the same Dockerfile produce different scan results?

Because:

- `FROM python:3.13-slim` is a **mutable tag**; pulling at two different times can point to different content.
- A multi-architecture tag has manifests for `linux/amd64` and `linux/arm64` containing different binaries/packages.
- Scanner CVE databases and vendor advisory feeds **update over time**.
- Scanner A and B differ in package detection, CPE/PURL mapping, distro backport awareness, and confidence.
- One scan inspects all historical layers, while another inspects only the **final filesystem/runtime**.
- One scan uses an old local image; another pulls the same-named tag from the registry.
- A scanner may not support a specific package ecosystem, bundled binary, or SBOM format.

**Therefore, to compare results, fix the artifact, platform, scanner version/config, timestamp, and data sources.** Do not simply compare HIGH counts from two scans with different inputs.

## 2. Identify the exact artifact before reading findings

### 2.1. Tag, image ID, and manifest digest are not identical

Example:

~~~text
registry.example.com/team/api:1.2.3
registry.example.com/team/api@sha256:<manifest-digest>
local image ID: sha256:<image-config-digest>
~~~

A **tag** is a convenient reference name that can change in a registry if there is no immutable tag policy. A **registry/manifest digest** identifies manifest (or multi-platform index) content, whereas a local **image ID** is usually the image config digest—never assume these two fields are always equal.

Inspection commands:

~~~bash
docker image inspect --format '{{.Id}}' IMAGE_REF
docker image inspect --format '{{json .RepoDigests}}' IMAGE_REF
docker image inspect --format '{{.Os}}/{{.Architecture}}' IMAGE_REF
~~~

Replace `IMAGE_REF` with a real tag/digest. Locally built, unpushed images may have empty `RepoDigests`; that is normal, not a `docker image inspect` error.

When an image is in a registry, prefer recording the **immutable reference** so everyone scans the exact deployed artifact. For multi-architecture image indices, save both the **index digest** and the **specific runtime platform**.

### 2.2. Multi-platform: do not scan amd64 and conclude arm64 is safe

An image can contain:

~~~text
image index
  ├── linux/amd64 -> manifest A -> OS packages A
  └── linux/arm64 -> manifest B -> OS packages B
~~~

A scanner may default to the analysis host's architecture. If the system deploys both architectures, scan **each platform explicitly** and attach findings to the matching platform. Docker Scout/Trivy provide `--platform` on applicable commands; check tool version if unsupported.

For example, with a published image:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.2.3
docker scout cves --platform linux/amd64 registry.example.com/team/api:1.2.3
docker scout cves --platform linux/arm64 registry.example.com/team/api:1.2.3
~~~

This is a **syntax example with a hypothetical registry**; do not run verbatim unless you own that image. Verify the manifest index includes the requested platform. If an image only has amd64, requesting an arm64 scan may fail; that indicates a **non-existent artifact/platform**, not proof of zero CVEs.

### 2.3. Build stage vs. final runtime image

~~~dockerfile
FROM golang:1.25 AS build
WORKDIR /src
COPY . .
RUN go build -o /out/app .

FROM scratch
COPY --from=build /out/app /app
ENTRYPOINT ["/app"]
~~~

This is a **structural example**—it lacks application source code and does not guarantee fully static compilation across all OSes. Key takeaway: compilers/toolchains and packages in the **build stage** are not automatically present in the **final image**.

If a CVE belongs only to the compiler in the builder stage and the final binary does not include the affected library, **a CVE reported in the builder image does not mean the vulnerability exists in the runtime image**. Still, build-stage risks must be assessed separately: build-time RCE, malicious toolchains, artifact tampering, CI credentials, and supply-chain integrity.

Conversely, a “small final image” does not automatically prove safety: Go/Rust/C binaries or JARs can **embed dependencies** without package manager databases for scanners to inspect.

### 2.4. Is the package actually in the final image?

Questions to ask for every finding:

1. Is the package in the **final image filesystem** or only in a build stage?
2. Was it deleted in a later layer? Is the scanner inspecting the final merged filesystem or all layers?
3. Is the package an **OS package** (apk/dpkg/rpm), **language package** (pip/npm/Maven), or static binary?
4. Can the package be invoked at runtime, or is it an unused debug tool?
5. Did the scanner properly recognize a vendor **backported patch**?
6. Are there multiple versions of the same dependency at different paths?

**Security note:** deleting a secret file in a later Dockerfile layer does not remove the secret from earlier layers. A vulnerability scanner inspecting only the final filesystem may also miss data risks in layer history; secret/layer checks must be done separately.

## 3. Understand finding fields before ranking

A vulnerability scan result typically includes:

| Field | What to verify | Common misinterpretation |
| --- | --- | --- |
| `VulnerabilityID` / CVE/GHSA | Advisory/vulnerability identifier | Assuming one ID always maps to a single package |
| `PkgName` | Matched package | Confusing builder packages with runtime packages |
| `InstalledVersion` | Version detected by scanner | Ignoring distro revisions, epochs, backports |
| `FixedVersion` | Version reported as having a fix | Treating blank as “a fix will never exist” |
| Package ecosystem/type | `apk`, `deb`, `rpm`, `npm`, `pypi`, `maven`, `golang`… | Comparing package versions across ecosystems with generic rules |
| Distro/namespace | Alpine, Debian, Ubuntu, RHEL… and release | Applying upstream NVD CVEs to vendor-backported packages |
| Severity/CVSS | Technical severity per data source | Equating it with likelihood of exploitation in your deployment |
| Advisory source | OS vendor, GHSA, NVD, OSV… | Thinking all sources use identical criteria/freshness |
| Match type/location | Direct/heuristic match, path/layer | Skipping confidence checks, wrong CPE |
| Fix state | Fixed/not fixed/unknown/won't-fix | Automatically ignoring unfixed items |
| SBOM/PURL | How component and origin are identified | Treating SBOM as complete even when binaries are bundled |

### 3.1. An illustrative finding, not a real CVE

~~~text
Finding ID: LAB-FINDING-01                  (exercise data only)
Image: example/api@sha256:<hypothetical-digest>
Platform: linux/amd64
Package: libexample-http
Installed version: 1.4.0
Affected version range: < 1.4.3
Fixed version: 1.4.3
Severity: HIGH (vendor source)
Path: /usr/lib/libexample-http.so
Status: reachability unverified
~~~

**No real CVE is asserted here.** The goal is to practice separating **scanner-reported detections** from **triage conclusions**. Package name, version, and path in this box are all hypothetical.

From a single entry like this, you cannot yet conclude that the public API calls `libexample-http`, that an attacker controls input to the buggy API, or that `1.4.3` is available in the exact distro repository being used.

### 3.2. Fixed version is a source hint, not an unconditional upgrade order

If a scanner reports “fixed in version X”, check:

- Does X belong to the **exact distribution/repository**, or is it a different upstream release?
- Was the fix **backported** into a lower version with a different distro revision?
- Is the dependency direct or transitive—can the package manager upgrade it individually or must the base image be updated?
- Does upgrading to X introduce breaking changes, ABI/API shifts, or runtime errors?
- Was a fix released **before the scan time** while the scanner DB had not updated yet?

For OS vendor-distributed packages, the **vendor security advisory + package changelog** are often essential to confirm a package is patched even if the upstream version looks old. Never assume a backport occurred without vendor evidence.

## 4. Severity differs from practical remediation priority

Do not order fixes simply by sorting from `CRITICAL` down to `LOW`. Scoring models help narrow investigation, but **organizational risk** also depends on reachability of vulnerable code, container privileges, data, and target systems.

### 4.1. CVSS: technical severity

The **Common Vulnerability Scoring System (CVSS)** describes technical characteristics and potential impact via metrics. CVSS v3.x and v4.0 differ in scoring/metric groups; do not mix scores without noting the version.

Commonly examined factors:

- **Attack vector**: exploitable over network, adjacent network, local, or physical.
- **Attack complexity/requirements**: are complex conditions or special states needed?
- **Privileges required**: what permissions must the attacker hold first?
- **User interaction**: must a user trigger an action?
- **Impact**: to what degree are confidentiality, integrity, and availability affected?

A high CVSS base score reflects a vulnerability that **can be severe when exploitation conditions are met**—it does not measure the probability of attack against your specific service. If a scanner uses vendor severity instead of NVD, HIGH/CRITICAL labels may differ; record both `SeveritySource` and the advisory.

### 4.2. EPSS: observed exploitation probability, not CVSS

The **Exploit Prediction Scoring System (EPSS)** published by FIRST estimates the probability a CVE will be observed exploited in the wild within the **next 30 days**, on a scale from `0` to `1`, updated daily.

**Hypothetical** example: an EPSS of `0.40` means the model estimates roughly a 40% probability across the observed population—**not** that 40% of your containers will be compromised. EPSS percentile is a relative rank, **not a probability**. EPSS does not know your Docker Compose network, protected assets, or controls in place.

**Do not use a low EPSS to dismiss remediation duties** when active exploitation evidence exists or when systems hold highly sensitive assets. EPSS scores change over time; record the retrieval date when citing them in decisions.

### 4.3. CISA KEV: evidence of active exploitation

CISA's **Known Exploited Vulnerabilities (KEV)** catalog aggregates CVEs with evidence of real-world exploitation under catalog criteria. If a finding is in KEV and actually affects the image/service in use, that is a **high-priority signal**, even if its CVSS score is not among the highest.

**Accurate distinctions:**

- In KEV → evidence of exploitation exists under CISA criteria; it does **not** mean your instance is already compromised.
- Not in KEV → does **not** prove the CVE has never been exploited.
- Low EPSS yet CVE is in KEV → do not ignore KEV.
- No CVE/advisory yet → scanners may not know about the bug even if exploits already exist.

Do not confuse KEV remediation deadlines mandated for certain government agencies with an **automatic SLA applicable to all organizations**. Organizations must set their own policies and legal/contractual obligations.

### 4.4. Reachability and exposure provide context

For a CVE in an HTTP parser, distinguish:

1. Is the package present in the final runtime image?
2. Does the application **load/call** the vulnerable function?
3. Is there an **attacker-controlled** request/input path reaching the vulnerable function?
4. Is the service exposed to the Internet, only on a private subnet, or receiving zero untrusted input?
5. Is special authentication/role required before reaching the exploit path?
6. Are defenses effective and tested? E.g., WAF/validation, seccomp, read-only filesystem, dropped capabilities.
7. Can an attacker pivot from the container to the host, DB, cloud identity, or secrets?

**Having no published host port does not mean a package is unexploitable.** An internal-only backend still receives data from other HTTP APIs, queue messages, uploaded files, artifact registries, or user-controlled data.

### 4.5. Frame risk in business impact

| Deployment context | Signals to prioritize |
| --- | --- |
| Public API receiving untrusted input | Pre-auth RCE, deserialization, parser bugs, auth bypass; KEV |
| Internal worker processing file uploads | File decoder/parser vulnerabilities, even without a published host port |
| Sidecar with broad network/host permissions | Lateral movement impact and runtime privileges |
| Service holding sensitive database credentials | Secret reading, data access, persistence risk |
| Image build tool running in CI | Build-time exploits, CI tokens, and artifact tampering |
| Image contains only a binary unused by alerted package | Investigate component/reachability; document VEX if proven |
| EOL distro no longer receiving advisory updates | Vulnerabilities may be **missed**; plan distro upgrade |

**Key question:** “If this vulnerability is triggered on this specific instance, what is the worst-case outcome and blast radius?” A medium flaw in a privileged service holding production secrets may take higher priority than a high flaw in a component with a verified unreachable path.

### 4.6. Multi-factor triage matrix rather than a single number

| Factor | Example signal increasing priority | Example signal lowering priority after verification |
| --- | --- | --- |
| Exploitation | KEV, credible exploit evidence, active exploitation | Lack of evidence does not mean safe |
| Exposure | Internet input, untrusted files, user-controlled queues | Code path cannot receive attacker input per tested design |
| Reachability | Vulnerable function invoked, parser exposed to input | Library present yet vulnerable code proven off execution path |
| Privilege | Root, `--privileged`, host mounts/network, cloud credentials | Verified non-root, dropped caps, seccomp, least privilege |
| Impact | Customer data/PII, payments, production secrets | Non-sensitive lab/test data only |
| Fix feasibility | Official patch, easy upgrade, base refresh | No fix yet; requires mitigation + tracking |
| Confidence | Direct package match, distro-aligned vendor advisory | Heuristic/CPE mismatch requiring verification |
| Exposure duration | Long-lived internet-facing service, long-pinned version | Short-lived task, though inputs/credentials during runtime still matter |

Do not invent a composite score like “risk = CVSS × EPSS” and enforce it rigidly everywhere without modeling and validation. The two signals measure **different dimensions**; record your criteria and reasoning explicitly.

## 5. Scanning tools: Docker Scout, Trivy, and Grype

You only need to choose one suitable tool to start; for critical images, you can use a second tool or an independent SBOM to compare coverage. **Do not assume all three are preinstalled** in the Docker CLI. Versions, registry permissions, internet access for vulnerability DB updates, and organizational policies affect execution.

| Tool | Typical usage | Strengths/context |
| --- | --- | --- |
| **Docker Scout** | `docker scout cves IMAGE` | Integrated with Docker ecosystem, SBOM, CVEs, base recommendations, EPSS/KEV/VEX features |
| **Trivy** | `trivy image IMAGE` | Scans images, OS/language dependencies, outputs JSON/SARIF/SBOM; CI policies |
| **Grype** | `grype IMAGE` | Package vulnerability matching, scanner/SBOM cross-checks, JSON/SARIF, and gates |

### 5.1. Docker Scout: quickview, details, base image

With an **illustrative public image version**, or a locally built image:

~~~bash
docker scout version
docker scout quickview alpine:3.21
docker scout cves alpine:3.21
docker scout cves --details alpine:3.21
docker scout recommendations alpine:3.21
~~~

Finding counts may be **0, a few, or change over time**. Do not hardcode a fixed number into documentation or assert that Alpine `3.21` definitely has a specific CVE. If the Scout command is missing, check plugin/permissions/connectivity; do not confuse a tool setup error with “the image has zero vulnerabilities”.

Docker Scout distinguishes local and registry sources using prefixes:

~~~bash
docker scout cves local://image-scan-lab:1
docker scout cves registry://docker.io/library/alpine:3.21
~~~

`local://` uses only the local image store; `registry://` queries the registry directly. For mutable tags, the two sources can hold **different bytes**, so always record both source and digest.

Filter for **investigation**, not to hide overall findings:

~~~bash
docker scout cves --only-severity critical,high alpine:3.21
docker scout cves --only-fixed alpine:3.21
docker scout cves --only-cisa-kev alpine:3.21
docker scout cves --epss alpine:3.21
~~~

- `--only-fixed` shows only findings with a scanner-known fix; it does **not** mean unfixed CVEs pose no risk.
- `--only-cisa-kev` prioritizes KEV vulnerabilities; it does **not** mean other CVEs can be ignored.
- `--epss` adds a predictive signal; it does **not** replace deployment impact analysis.
- `--only-severity` filters presentation by the tool's severity source; it does not guarantee those are the only urgent risks.

Export structured reports for CI when needed:

~~~bash
docker scout cves --format sarif --output scout-report.sarif alpine:3.21
~~~

Report files can contain package paths, private repository/image names, and sensitive architectural metadata. Store them in controlled artifact stores rather than publishing publicly; the command above only writes a file **when you actually run the lab**—do not create files inside this module repository.

### 5.2. Trivy: vulnerability scanning with clear scope

If Trivy is installed from an official source:

~~~bash
trivy --version
trivy image --scanners vuln alpine:3.21
trivy image --scanners vuln --severity HIGH,CRITICAL alpine:3.21
trivy image --scanners vuln --format json --output trivy-report.json alpine:3.21
~~~

Trivy supports multiple scanner types (vulnerability, secret, misconfiguration, license depending on version/config). Use `--scanners vuln` in this lesson to ensure **intentional vulnerability scanning**, without confusing a secret finding for a CVE.

CI gate example:

~~~bash
trivy image --scanners vuln --severity HIGH,CRITICAL --exit-code 1 alpine:3.21
~~~

When findings fall within the filter scope, the command can return exit code `1` as configured, failing CI. Do not assume **any non-zero exit code always means a finding**: DB download failures, network/auth/parse errors can also cause the command to fail. Distinguish errors and verify scan results were **actually produced**.

Do not use `--ignore-unfixed` as a “guaranteed pass” button. It merely filters out vulnerabilities the scanner assesses as lacking a fix. Unfixed KEVs or public-facing RCEs require mitigations and tracking even more urgently.

### 5.3. Grype: independent cross-check tool

Example when Grype is available:

~~~bash
grype version
grype alpine:3.21
grype alpine:3.21 -o json
grype alpine:3.21 --fail-on high
~~~

`--fail-on high` triggers a policy failure when vulnerabilities of severity high or above exist (per current CLI/DB semantics); it does not verify whether the service has an exploit path. Grype can analyze images/SBOMs and supports filters/VEX configurations depending on version.

If two tools report differently:

1. Pin the image digest/platform.
2. Check scanner versions and when vulnerability DBs were last updated.
3. Compare package inventory/PURL, distro namespace, and OS/language ecosystem.
4. Check advisory sources, match confidence, and vendor backports.
5. Read the original advisory rather than dismissing a finding simply because the other scanner missed it.

**The right conclusion is “cross-check the data”**, not picking whichever result shows fewer CVEs as the truth.

### 5.4. Image scanning differs from host/container runtime scanning

Running `trivy image` or `docker scout cves` on an image **does not automatically inspect** all properties of a running container:

- Whether Docker Compose publishes sensitive ports on `0.0.0.0`.
- Whether the container runs `--privileged`, attaches the Docker socket, or mounts host filesystems.
- Whether the deployed image matches the exact digest you scanned.
- Runtime data, secrets, dynamically downloaded plugins, or packages generated at startup.
- Whether the host kernel has its own vulnerabilities or network policy allows lateral movement.

To triage accurately, **combine scan reports with deployment inventory, Compose/Engine configuration, and observability**. That is the essence of “interpreting in usage context”.

## 6. Lab A — Build an image, establish inventory, and scan for vulnerabilities

This lab intentionally **does not install a library version with known CVEs**. Scan results may show few, many, or zero findings depending on timing: what matters is learning the **process**, not manufacturing a predetermined vulnerability count. All URLs, ports, and data below are for learning environments only.

**Prerequisites:** Working Docker Engine/BuildKit; one of Docker Scout, Trivy, or Grype installed from official instructions. To run all three, all three must be installed. No new accounts/credentials are required if scanning public/local images in a supported environment, though individual tools may need network or registry authentication to update DBs/fetch artifacts.

### 6.1. Create a self-contained directory and files

~~~text
image-scan-lab/
├── Dockerfile
├── app.py
└── .dockerignore
~~~

Contents of `app.py`:

~~~python
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            status, body = 200, b"ok\n"
        else:
            status, body = 404, b"not found\n"
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", 8080), Handler)
    print("server listening on 0.0.0.0:8080", flush=True)
    server.serve_forever()
~~~

Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
EXPOSE 8080
CMD ["python", "-u", "/app/app.py"]
~~~

`.dockerignore` file:

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
__pycache__/
*.pyc
*.log
reports/
~~~

This is a demo API using the **Python standard library**, without `pip install` or tokens. `USER 10001:10001` illustrates non-root execution; the rest of the runtime configuration still needs evaluation. `EXPOSE 8080` is metadata only and does not publish a host port. Tag `python:3.13-slim` is an **illustrative version tag**, not to be assumed the newest/safest option at all times.

### 6.2. Build the image and record evidence

Inside `image-scan-lab`:

~~~bash
docker build --pull -t image-scan-lab:1 .
docker image inspect --format '{{.Id}}' image-scan-lab:1
docker image inspect --format '{{.Os}}/{{.Architecture}}' image-scan-lab:1
docker image inspect --format '{{json .RepoDigests}}' image-scan-lab:1
docker image inspect --format '{{.Config.User}}' image-scan-lab:1
~~~

Record non-sensitive information: tag name, **image ID**, OS/architecture, base reference, build date, Docker version, and platform. `RepoDigests` may be empty for locally built images. If an immutable registry artifact is required, a separate push/sign/provenance pipeline is needed; **do not** infer manifest digest from image ID.

`--pull` instructs Docker to check for a newer base when building; it **does not mean** dependencies inside the base image or app are guaranteed to be upgraded to safe versions.

### 6.3. Run the service and record runtime configuration

Before using host port `18088`, verify it is free and run only on a lab host:

~~~bash
docker run -d --name image-scan-lab \
  -p 127.0.0.1:18088:8080 \
  --read-only \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  image-scan-lab:1
~~~

**This is a template for Linux containers**; some security options vary across Docker Desktop/backends/OSes. Python `HTTPServer` and this example app do not write application files; if you add real libraries requiring temporary filesystem writes, `--read-only` may need an appropriately permissioned tmpfs.

Verify:

~~~bash
docker ps --filter name=image-scan-lab
docker inspect --format '{{.Image}} {{.Config.User}}' image-scan-lab
docker inspect --format '{{json .HostConfig.PortBindings}}' image-scan-lab
curl --connect-timeout 2 --max-time 8 http://127.0.0.1:18088/healthz
~~~

Expected `/healthz` returns `ok` when the container runs properly; do not claim execution succeeded unless you actually ran the lab. If the container fails to start, inspect `docker logs image-scan-lab`; do not hastily change `--read-only` to `--privileged`.

**Two different types of evidence:** scan reports tell you which components have advisories; `docker inspect`/Compose config and test requests tell you part of the **runtime context**. Do not use a `/healthz` response to dismiss a CVE.

### 6.4. Scan the local image with an available tool

Choose **one or more** options; no need to run all three if uninstalled:

~~~bash
# Docker Scout, if plugin is available:
docker scout cves local://image-scan-lab:1
docker scout sbom local://image-scan-lab:1

# Trivy, if binary is available:
trivy image --scanners vuln image-scan-lab:1

# Grype, if binary is available:
grype image-scan-lab:1
~~~

Verify the scanner reports **successful analysis** and provides a package inventory or matching image digest info. Errors like `command not found`, `unauthorized`, `failed to download vulnerability DB`, or `no such image` are **scan execution failures**, not a safe result.

If the tool cannot resolve the local image, use the source syntax supported by that tool, check Docker context/image store, or switch to a controlled registry artifact. Never push private images to a public registry just for a scan lab.

### 6.5. Save reports for comparison

For example, with Trivy:

~~~bash
trivy image --scanners vuln --format json --output trivy-before.json image-scan-lab:1
~~~

With Docker Scout:

~~~bash
docker scout cves --format sarif --output scout-before.sarif local://image-scan-lab:1
~~~

Reports are created **in the learner's working directory**, not inside this lesson module; this document only describes commands. Reports can reveal package paths, internal metadata, and vulnerability exposure—protect them like security artifacts.

Record in triage notes:

~~~text
Image reference : image-scan-lab:1
Image ID        : sha256:<read from docker image inspect>
Platform        : <actual OS/architecture>
Scanner/version : <actual command and version>
Vuln DB date    : <timestamp from logs or tool metadata>
Report path     : trivy-before.json / scout-before.sarif
Deployment      : loopback-only lab, non-root, no-new-privileges
Observed result : <actual finding count, do not prefill>
~~~

### 6.6. Evaluate rather than just count

For each finding (if any), record:

1. Package name/version/ecosystem and **original advisory**.
2. Is it in the **final runtime filesystem**?
3. Is a fix available in the **exact repo/distro**?
4. Is it related to the demo HTTP app or `/healthz` request path?
5. Is it simply a package not loaded at runtime? **Is there evidence?**
6. Where does application input originate? Is the container published on host loopback or the Internet?
7. If moving the exact same image to a public production API, does the priority change?

**If the report has zero findings:** explain possible reasons such as uncovered software, undisclosed zero-days, and runtime configurations not analyzed by image scanners. Do not fabricate CVEs or intentionally install an outdated buggy package just to get non-zero findings.

### 6.7. Clean up the lab container safely

~~~bash
docker stop image-scan-lab
docker rm image-scan-lab
~~~

These commands remove **only that container**. Do not delete registry images, credentials, or Docker caches of other projects. If the local image is no longer needed, you may remove only tag `image-scan-lab:1` after confirming no other container uses it:

~~~bash
docker image rm image-scan-lab:1
~~~

Do not use `docker system prune -a --volumes` to clean up a lab.

## 7. Lab B — Contextual triage of a simulated report

To practice without relying on daily changing CVE counts, examine the **completely hypothetical** table below. Identifiers `LAB-A` through `LAB-F` are **not** real CVEs, package names are fictional, and scores are purely for comparing reasoning.

| ID | Simulated finding | Deployment | Additional context |
| --- | --- | --- | --- |
| **LAB-A** | HTTP parser, CRITICAL, fix available | Internet-facing input API | Vulnerable function on request path; assumed exploit/KEV evidence exists |
| **LAB-B** | Compiler package, HIGH | BuildKit builder stage only | Affected package/binary absent from final image; CI risk needs review |
| **LAB-C** | Image file parser, MEDIUM | Worker without published host port | Reads customer-uploaded files; holds object storage access credentials |
| **LAB-D** | Optional library, HIGH | Private network backend | No execution path found yet; no evidence to declare not affected |
| **LAB-E** | OS library, HIGH, no fix yet | Production public API | Distro vendor has not released a patch; exposure can be reduced |
| **LAB-F** | Package with backported fix, scanner still reports HIGH | Internal service | Vendor advisory confirms current distro revision is patched |

### 7.1. Provide justified prioritization

A reasonable triage order:

- **LAB-A:** urgent priority. Untrusted input exists, code path is triggerable, high severity, and assumed active exploitation evidence. Verify the running service actually uses the vulnerable version, check compromise indicators, apply patch/redeploy, and initiate incident response if compromise signs exist.
- **LAB-C:** do not automatically downgrade to “low because internal”. User uploads can pass through the API to the worker; the parser touches untrusted data. Assess impact on object storage credentials and file-processing flaws.
- **LAB-E:** having no fix **does not** permit ignoring it. Monitor the vendor and apply mitigations: disable the vulnerable feature if available, restrict input/network, isolate privileges, check upstream workarounds, and assign an owner and review schedule.
- **LAB-D:** continue verifying whether the package truly exists at runtime, whether the function is called, and whether attacker-controlled input reaches it. Insufficient evidence to issue VEX `not_affected`.
- **LAB-F:** once exact distro/revision/vendor backport advisory is verified, the scanner match may be inaccurate or missing data. Can document false positive with evidence and re-scan when DB updates.
- **LAB-B:** separate from **runtime image risk**, yet still assess toolchain/CI trust because the builder executes code and could affect binaries/credentials.

There is no immutable numerical order for every organization. For example, if `LAB-D` is unexpectedly found running in a privileged container with an internet-exposed API, its priority must be raised. If worker `LAB-C` only reads files already normalized by an intermediary server and runs in a tested sandbox, exploitability may decrease—but there must be **evidence**, not guesswork.

### 7.2. Sample triage record for one finding

~~~yaml
finding_id: LAB-C                    # Hypothetical example, not a CVE
image_digest: "sha256:<manifest-digest>"
platform: linux/amd64
package: image-parser-demo
installed_version: "2.4.0"
advisory_source: "vendor-advisory"
severity_source: "vendor"
scanner_status: "affected"
exposure: "worker processing user-uploaded files"
reachable_code_path: "verifying"
privileges: "non-root; object storage read permission"
evidence:
  - "SBOM: package present in final image"
  - "Code: handler invokes parser on files downloaded from upload store"
decision: "prioritize fix/mitigation per policy"
owner: "application-security + service-owner"
next_review: "per triage deadline"
~~~

This is a **recording template**, not a Compose file, and cannot build an image. In practice, vulnerability ID, vendor advisory URL, digest, commit/build, deployment, asset, and issue tracker must be linked **specifically**. Do not include customer data/secrets in the record.

### 7.3. Ask the right questions instead of chasing “0 CVEs”

1. The scanner reports the package exists—what is the **detection confidence**?
2. Is the package vulnerable in the **vendor-distributed version** or only upstream?
3. Is the code path used **when the container serves requests/jobs**?
4. Can an attacker supply input to that code path?
5. Does the container mount the Docker socket, run as root/privileged, or hold high-privilege secrets or data?
6. Is there real-world exploitation, KEV listing, and how is EPSS trending?
7. Is a safe patch available; if not, which mitigations are actionable and measurable?
8. Who owns remediation, when is the next check, and what is the closure evidence?

A finding can legitimately be closed because it is **patched**, **package removed**, **verified not affected with evidence**, or **risk-accepted by proper authority with a time limit**. Never equate “scanner no longer shows it” with “risk is gone”.

## 8. Reasons for false positives, false negatives, and uncertainty

Vulnerability scanning matches software data against advisories; it is not an oracle. Results must include **evidence quality assessment**.

### 8.1. Distro vendor backports: “older” versions can still be patched

Illustrative example:

~~~text
Upstream vulnerable: libfoo < 5.8
Debian package:      libfoo 5.4-1+debXsecurityY
Vendor advisory:     fixed in distro revision +debXsecurityY
Scanner:             naive upstream version check -> HIGH
~~~

Names/versions above are **fictional**. Distro vendors can apply **security backports** without bumping upstream major/minor numbers to preserve ABI/API compatibility. A scanner using upstream version comparisons or the wrong namespace can report incorrectly.

How to verify:

1. Identify the actual distro and release from the image (not just the tag name).
2. Identify the name/epoch/revision of the **actual vendor package**.
3. Read the **vendor security advisory** and changelog listing the CVE fix.
4. Compare the installed package against the fixed distro revision.
5. If confirmed patched, record evidence, update scanner/advisory feeds, or record a time-bound exception per policy.

**Never** treat `apt list --upgradable` or `apk upgrade` showing nothing as proof a package is safe; the repository may be EOL, out of metadata, or pointing to a stale mirror.

### 8.2. CPE/PURL and package misidentification

Advisory DBs can identify components via CPE, PURL, or package manager namespace. Names like `openssl`, `libxml2`, or `netty` appearing across multiple ecosystems/builds can be mismatched if a scanner lacks exact provenance/version info.

For an unclear finding:

- Is there package manager metadata, or only a filename heuristic?
- Did the scanner use the right **ecosystem** and package vendor?
- Is this a custom build/vendor fork with custom patches?
- Was a JAR containing nested dependencies or shaded/relocated classes identified accurately?
- Are native/static binaries mapped to the right advisories?

When suspecting a false positive, **do not blindly delete the record**: open an issue to verify with maintainers/vendors, saving the package hash, file path, and advisory link.

### 8.3. False negatives: not found does not mean non-existent

Components scanners can miss:

- Manually built binaries copied into the image without package metadata.
- Libraries vendored or shaded into a large JAR/application.
- Static binaries whose linked libraries are hard to determine.
- Dependencies **downloaded at container startup**, absent during build-time image scans.
- Packages from ecosystems or formats the scanner does not yet support.
- **Undisclosed** vulnerabilities or advisories not yet in the DB.
- EOL base distros where vulnerability data feeds are no longer complete.
- Platforms other than the one analyzed by the scanner.

Thus, check **SBOM completeness**, lockfiles, build provenance, runtime dependencies, and sometimes combine multiple tools/deeper testing.

### 8.4. One vulnerability across multiple packages

A single CVE can involve multiple packages or multiple versions of the same library within an image. Conversely, one package can map to multiple advisories/CVE IDs.

Do not simply count **lines in a scanner report** as unique vulnerabilities or remediation progress. When comparing, use an appropriate key such as:

~~~text
image_digest + platform + package_identity + installed_version + vulnerability_id
~~~

For a multi-platform image, the same CVE may appear in multiple platform-specific manifests, yet it is **not** multiple distinct CVEs in advisory terms. Still, in risk management, you must know **how many deployed assets** are affected.

### 8.5. Vulnerabilities in packages deleted from the final layer

Docker images have immutable layers. A package installed in an earlier layer and deleted in a later layer may disappear from the **final root filesystem**, yet its bytes can remain in layer history and image size.

Triage implications depend on scanner scope:

- A package absent from the final filesystem typically cannot be loaded by processes at that path at runtime.
- Yet data in older layers can still be extracted by anyone reading the image; this is especially dangerous for **credentials/secrets** and sensitive artifacts.
- Some scanners support scanning all layers; do not unconditionally merge all-layer results with runtime-only findings.

Risk reduction: design **multi-stage builds**, install and clean up within the same `RUN` when appropriate, avoid copying tools/build caches/secrets into the final stage, and inspect the real final image.

### 8.6. End-of-life distros make “low CVE” results suspicious

When a distro stops receiving security advisories, reports may show **fewer findings** because data feeds are missing or scanner policies differ—not because it is safer. Old/EOL base images are a **lifecycle risk** requiring an upgrade plan to a supported distro, compatibility testing, and deadline tracking.

**Never choose an EOL base image just because the scanner reports fewer CVEs.**

## 9. Remediation workflow: fix at the source, rebuild, and verify

Do not remediate by exec-ing into a running container, running `apt upgrade` manually, and assuming the fleet is patched. Recreated containers revert to the old image if the Dockerfile/registry artifact has not changed.

### 9.1. Separate base image issues from application issues

| Where is the finding? | Typical sound remediation |
| --- | --- |
| OS package brought in by base image | Select refreshed base image, apply proper distro/security updates, rebuild |
| Library installed via `pip/npm/Maven/Gradle` | Update dependency/lockfile, rebuild, test |
| Transitive dependency | Upgrade direct dependency/BOM or appropriate constraint/resolution |
| Dev/toolchain package leaked into final image | Switch to multi-stage build, copy only runtime artifacts |
| Custom-compiled runtime binary | Update toolchain/modules, rebuild binary and final image |
| Unneeded package | Remove from runtime to reduce attack surface |
| No fix available | Mitigation, hardening, reduce exposure, monitor, track vendor timeline |
| Wrong match / vendor backport already patched | Document evidence, appropriate VEX/exception, and review |

### 9.2. Refresh the base image and avoid cached old tags

Example after selecting an appropriate new base:

~~~bash
docker build --pull --no-cache -t image-scan-lab:after .
docker scout cves local://image-scan-lab:after
~~~

In CI, `--pull` ensures checking the current base reference; `--no-cache` forces rebuilding steps though it costs time/resources. **Not every remediation requires disabling cache**: with digest pinning and standard cache management, builds remain reproducible; choose build policy based on audit needs.

If the base tag **has not changed** and upstream has not patched, rebuilding may produce the same vulnerability. If changing the base release/minor/major version, verify compatibility, package manager, libc, CA certificates, timezone, permissions, and architectures.

**Do not run `docker image prune` to make CVEs vanish from reports**: deleting local images only removes local copies and does not fix registry/production artifacts.

### 9.3. Upgrading application dependencies

A package update plan:

1. Determine whether the package is direct or transitive, and identify the source manager and lockfile.
2. Review fixed version/changelog/advisory and compatibility.
3. Upgrade the dependency in **source/manifest**, not by running upgrades inside a running container.
4. Regenerate reproducible lockfiles and run unit/integration/regression tests.
5. Rebuild the image, export a new SBOM, and re-scan the **final artifact**.
6. Deploy the tested digest/version and observe logs/health/metrics.

When fixing a transitive dependency with overrides/constraints, do not force versions without testing ABI/API compatibility. You may need to upgrade the calling library or framework.

### 9.4. Multi-stage reduces packages in the final image

~~~dockerfile
# Model example, assuming a Go project with valid source and go.mod/go.sum.
FROM golang:1.25 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -o /out/service .

FROM scratch
COPY --from=build /out/service /service
USER 10001:10001
ENTRYPOINT ["/service"]
~~~

This **requires a matching Go project**, not a standalone runnable Dockerfile. Reducing OS packages in the final stage lowers attack surface and some findings; however, scanners still need to analyze **Go modules embedded** in the binary if supported. Even a `scratch` final image is unsafe if the application holds vulnerable code.

Real needs such as CA trust, timezone, non-root UID, DNS/TLS, and shared libraries must be properly designed; do not switch to `scratch` merely to show “0 CVEs” on a report.

### 9.5. When no fix exists

Every unfixed finding should have:

- Advisory/vendor link and verification date.
- Which services/images/platforms are affected.
- Exposure/input paths capable of triggering it.
- Implemented mitigations (request limits, disabling features, least privilege, isolation, WAF if appropriate).
- Owner, review milestone, reopening conditions, and response SLA.
- Plan to update when the vendor releases a fix or when KEV/EPSS changes.

**Do not “fix by ignoring”** without analysis. And never assume a firewall rule/WAF automatically blocks every exploit variant; evaluate effectiveness, test bypass paths where appropriate, and monitor.

### 9.6. Re-scans must target the exact deployed artifact

A solid pipeline tracks:

~~~text
Source commit -> Build metadata -> Image digest/platform
                                      |
                                      +-> SBOM + scan report
                                      |
                                      +-> CI gates/test results
                                      |
                                      '--> Registry digest -> Deployment
                                                                  |
                                                       Registry/runtime reconcile
                                                                  |
                                                          Continuous re-scan
~~~

It is not enough for a developer to scan `myapp:latest` on a laptop while production runs a different digest. When deploying via Compose, confirm the `image:`/digest the Engine actually runs; for multi-platform, record platform resolution.

### 9.7. New CVEs can appear even when code has not changed

Even when the commit and image digest stay the same, a new advisory can be published tomorrow for a package inside the image. Therefore, scanning **only at build time** is insufficient; deployed images must be scanned periodically and new findings handled by risk level.

**Distinguish two events:**

- A new finding because the **advisory DB gained new entries** against an old image.
- A new finding because a **different image** (package/version/platform/build) was deployed.

Track these two events separately to avoid blaming a deployment when only the advisory feed updated.

## 10. VEX, exceptions, and controlled risk acceptance

**Vulnerability Exploitability eXchange (VEX)** is a mechanism for recording structured statements about a vulnerability's status for **a specific product/artifact**. It communicates assessments of `affected`, `not_affected`, `fixed`, or `under_investigation` with supporting evidence/justification.

VEX is **not** a tool that actually removes a CVE from a package, nor does it replace patching. In some tools/policies, VEX `not_affected` suppresses a finding when trusted; that changes **how it is presented/decided**, not the bytes of the image.

### 10.1. When can something be marked not affected?

Valid grounds after verification may include:

- The vulnerable component is **absent** from the corresponding final artifact.
- The vulnerable code is **absent** in the installed version/vendor package.
- The vulnerable function lies on no reachable execution path, backed by analysis/testing evidence.
- An attacker **cannot control input** to the vulnerable function under exploit preconditions, given verified controls.
- An inline mitigation effectively prevents the exploit under the stated conditions and scope.

Justifications must conform to the specific VEX schema. **A developer saying “we probably don't use this library” is insufficient** to conclude `not_affected`.

### 10.2. VEX must bind to a specific artifact and scope

Required information template:

~~~text
Product: image digest + platform
Vulnerability ID: actual CVE
Status: affected | not_affected | fixed | under_investigation
Justification: rationale per schema/policy
Evidence: SBOM/package version + code path + deployment controls
Author/reviewer: accountable person
Issued/updated: timestamp
Review trigger: image change, advisory change, code/config change
~~~

Do not apply a VEX statement from `linux/amd64` to `linux/arm64` or to another digest without evaluating scope. If the threat model/Compose runtime changes, the reachability conclusion may no longer hold.

### 10.3. VEX differs from waivers and risk acceptance

| Action | Actual assertion | Requirements |
| --- | --- | --- |
| **Fix** | New artifact is no longer affected per advisory | Upgrade/rebuild/test/re-scan |
| **VEX not_affected** | Vulnerability does not affect the **specific artifact/scope** | Technical evidence and scope |
| **VEX under_investigation** | Impact not yet determined | Owner and re-evaluation milestone |
| **Mitigation** | Reduces exploitability/impact even while CVE remains | Verify control and monitor |
| **Risk acceptance/waiver** | Organization **accepts the remaining risk** | Approver, rationale, TTL, compensating controls |
| **Ignore filter** | Scanner output filtered from screen/report | Should not be treated as a security decision without a record |

**Do not use VEX `not_affected` to mean “no fix yet”, “no time to patch”, or “too many findings in scan”.** In those cases, use investigation, mitigation, or policy-governed risk acceptance.

### 10.4. Docker Scout supports evaluating VEX during analysis

Once a **valid** VEX document is approved through your process, reference it with:

~~~bash
docker scout cves --vex-location ./approved-vex IMAGE_REF
~~~

The path and `IMAGE_REF` are placeholders; do not run without a valid VEX document. Check results **with and without VEX applied** and store evidence. Never add a blanket `not_affected` statement for all CVEs just to pass CI.

### 10.5. Exceptions must have an expiration and accountable owner

For unfixed findings, an exception record should capture:

~~~yaml
finding: "<vulnerability-id>"
image: "<immutable-digest-and-platform>"
reason: "approved mitigation or risk acceptance"
evidence: ["issue link / vendor advisory / test"]
owner: "security-owner"
approved_by: "risk-approver"
expires_at: "<expiration date per policy>"
reopen_when: "KEV/advisory/EPSS/exposure/deployment changes"
~~~

This is a **field template**, not a standard VEX schema or scanner config file. In practice, exception systems must enforce review/expiry without erasing vulnerability history.

## 11. Integrating vulnerability scanning into CI/CD without creating false confidence

A solid policy has at least two flows:

1. **Build-time scan:** every newly built artifact requires inventory/SBOM, scanning, and policy enforcement before release.
2. **Continuous re-scan:** **deployed** image digests are re-scanned when vulnerability data, KEV/EPSS, or environments change.

### 11.1. Illustrative pipeline

~~~mermaid
flowchart TD
    A["Source + Dockerfile + lockfiles"] --> B["Build reproducible image"]
    B --> C["Verify image digest/platform"]
    C --> D["Generate SBOM / scan known CVEs"]
    D --> E{"Scanner succeeded?"}
    E -->|No| F["Report infrastructure / DB / auth error; do not claim 0 CVEs"]
    E -->|Yes| G["Classify KEV, severity, fix, exposure"]
    G --> H{"Unaccepted policy violation?"}
    H -->|Yes| I["Block release, create ticket and remediation"]
    H -->|No| J["Test + sign/attest + release by digest"]
    J --> K["Deploy + smoke test + runtime controls"]
    K --> L["Continuous re-scan + review VEX/waivers"]
    L --> G
~~~

Important: **“scanner exited 0”** does not mean an image is safe if the CLI defaults to printing findings while returning 0. Each scanner has its own policy-enforcement flags.

### 11.2. Gate example with Trivy

~~~bash
# 1. Capture full inventory for investigation; if command errors, CI must stop.
trivy image --scanners vuln --format json --output scan-full.json IMAGE_REF

# 2. Apply sample policy: fail when HIGH/CRITICAL found in scanned scope.
trivy image --scanners vuln --severity HIGH,CRITICAL --exit-code 1 IMAGE_REF
~~~

Replace `IMAGE_REF` with the **exact artifact's** image/digest. In a CI shell, check the exit code of **every command** rather than ignoring the first and relying only on the last. Some CI wrappers/pipelines swallow errors during redirects or pipes; check `pipefail`/`$LASTEXITCODE` semantics per shell.

**This illustrative policy is severity-only**; production needs KEV, exposure, criticality, fix availability, and an exception process. If the enterprise requires addressing actively exploited CVEs regardless of HIGH classification, a gate filtering only HIGH/CRITICAL is **insufficient**.

### 11.3. Gate example with Docker Scout

~~~bash
# Full report for tracking.
docker scout cves --format sarif --output scan-scout.sarif IMAGE_REF

# Sample gate, evaluating only HIGH/CRITICAL per CLI filter options.
docker scout cves --only-severity high,critical --exit-code IMAGE_REF
~~~

Per Docker Scout documentation, `--exit-code` can return **exit code 2** when vulnerabilities are detected in the evaluated scope. Do not conflate that code with failures to fetch the image/DB/registry. When running in CI, log the tool version and diagnostic codes rather than mapping every non-zero exit to “CVEs found”.

### 11.4. Gate example with Grype

~~~bash
grype IMAGE_REF -o json
grype IMAGE_REF --fail-on high
~~~

When findings are HIGH or above per Grype semantics, `--fail-on high` returns a policy error code; failures to download the image/DB must be classified separately. Do not run all three tools in the same pipeline without an owner and deduplication rules: differing false positives and sources create noise.

### 11.5. Fail-open vs. fail-closed rules must be explicit

| Scenario | Behavior to define clearly |
| --- | --- |
| Policy-blocking CVE present | Do not release; remediation/exception ticket per authority |
| Scanner cannot run due to DB/network/auth | Do not report “0 CVEs”; bounded retry, alert; release per fail-closed/exception policy |
| Database too stale | Mark scan as failing freshness, require refresh/recheck |
| Zero findings | Continue testing, yet do not treat as absolute safety certification |
| Unfixed CVE present | Still triage; mitigation/risk acceptance with expiry |
| Valid VEX not_affected present | Apply exception strictly to matching artifact/scope, keep audit trail |
| New KEV on deployed image | Urgent re-evaluation without waiting for next build |

For high-security production, **silent fail-open when the scanner breaks is a major risk**. Policy may allow emergency releases via dedicated approval when business continuity demands it; that must be a **recorded exception**, not an unconditional `|| true` in a CI script.

### 11.6. Baselines and limiting only “new vulnerabilities”

Some organizations block only **new** findings relative to a baseline to avoid halting all legacy releases. This supports gradual improvement yet carries pitfalls:

- A **newly disclosed** CVE on an old image still needs review, even without code changes.
- Do not maintain indefinite baselines for known vulnerabilities.
- Do not count only totals; one KEV on a public service can outweigh 20 LOWs.
- Comparisons must match platform, scanner scope, and advisory sources.
- Baselines/waivers require owners, deadlines, and caps against exceeding risk thresholds.

If gating only fixable CVEs, maintain a **separate track** for KEV/unfixed items and mitigations. “No fixed version” is not a safety signal.

### 11.7. Protect the scan pipeline itself

Scanners may download image layers, read SBOMs, generate artifacts, and access registry credentials. Therefore:

- Use read-only registry tokens for scanning; avoid push/delete scopes.
- Pin controlled scanner binaries/images and verify publisher origins.
- Do not execute scripts inside untrusted images just to scan package metadata unless necessary.
- Do not upload private images or SBOMs to external services outside policy.
- Do not write tokens, credential-bearing registry URLs, or environment secrets into reports.
- Store scan reports with regulated retention/access control; they can contain paths, package inventories, and sensitive info.

**Not all scanners run alike**: some analyze images/layers offline, while others use cloud/registry integrations. Understand what data is sent before enabling them in your organization.

## 12. Limitations of image scans for runtime risk conclusions

### 12.1. Same image, different deployments

Consider the **exact same digest** used in three environments:

~~~text
Environment A: local development
  - bind host 127.0.0.1:18088
  - test data
  - non-root, no-new-privileges

Environment B: production API
  - Internet-facing through reverse proxy
  - handles user uploads and authentication
  - access to customer database

Environment C: batch worker
  - no published host port
  - pulls user-submitted files from object storage
  - broad storage read permission
~~~

A scanner will report the **same findings** since image bytes are unchanged, yet **exploitability and impact** differ. For a file-processing library, Environment C can be dangerous despite having no ingress port. For a pre-auth HTTP parser bug, Environment B typically needs urgent triage if the code path is truly reachable.

### 12.2. Additional runtime context needed

A triage record may need the following data:

| Context type | Question |
| --- | --- |
| Ingress | Which route/host port/reverse proxy receives traffic? |
| Authentication | Can the vulnerable function be reached pre-authentication? |
| Input | Does payload come from user uploads, queues, or a trusted system? |
| Network | Which frontend/backend networks is the container on; does it have Internet egress? |
| Identity | UID/GID, Linux capabilities, user namespaces, seccomp, AppArmor/SELinux? |
| Host access | Any bind mounts to host directories, `/var/run/docker.sock`, or `--privileged`? |
| Credentials | What permissions and lifecycles do tokens/DB roles/secrets have? |
| Data | Holds PII, payments, internal reports, or test data? |
| Availability | Would a container crash break business flows or cause a system-wide outage? |
| Operations | Are healthchecks, rate limits, logs, incident detection, and rollbacks present? |

**Never use a single configuration control to mark `not_affected` without proving it blocks the specific exploit.** For example, running non-root reduces the impact of some exploits, yet it does not neutralize all RCEs within a non-root application.

### 12.3. Image scans do not sufficiently cover the host/kernel

Containers share the host kernel in the common Linux container model. An image does not contain the running host's kernel package; vulnerabilities in the **host kernel/runtime (runc/containerd/Docker Engine)** must be assessed at the **host layer** and cannot be inferred from image scans.

Similarly, Docker Desktop runs a Linux backend/VM in some configurations; scanning an Alpine image does not mean the Windows/macOS host is security-patched. Vulnerability management needs inventories across **images, runtime engines, kernels/OSes, networks, and CI builders**.

### 12.4. “Small” and “distroless” images do not eliminate all CVEs

Removing unnecessary packages usually helps:

- Fewer components requiring updates.
- Reduced attack surface and package matches.
- Smaller image size and faster distribution.

However:

- Static binaries still have dependency bugs.
- Distroless runtimes still contain libraries needing patches.
- App logic, secrets, and auth flaws do not disappear.
- Minimal images can be harder to debug, requiring external observability.

Do not pick `scratch`/distroless solely to get 0 CVEs on a dashboard while forgetting CA trust, timezone, non-root, signal handling, readiness, or binary scannability.

### 12.5. Scanners do not prove supply-chain integrity

An image with zero known CVEs can still suffer from a **malicious package update**, injected build script commands, mutated registry tags, leaked credentials, or unverified builds without provenance. You must add:

- Pinning/verifying dependencies and artifact digests.
- Signed images/attestations and policy verification when appropriate.
- BuildKit secret mounts, build provenance, and SBOMs.
- SCA/lockfile reviews and trusted base image sources.
- Runtime controls, auditing, and integrity checks.

**“Zero CVEs” does not mean “non-malicious”, nor does it mean “signed by the right party”.**

## 13. Triage runbook: from scanner report to action decision

When CI or monitoring alerts on a new vulnerability, the first step is not “delete the error line”, but **gather the right evidence**.

### 13.1. Step-by-step triage

~~~mermaid
flowchart TD
    A["A new finding"] --> B{"Scan succeeded and right digest/platform?"}
    B -->|No| C["Fix scanner/registry/DB/scope and rescan"]
    B -->|Yes| D{"Package match right distro/ecosystem?"}
    D -->|Unclear| E["Read vendor advisory, check SBOM/PURL and version"]
    D -->|Yes| F{"Package in final runtime artifact?"}
    F -->|No| G["Classify build-only/all-layers; assess CI risk separately"]
    F -->|Yes| H{"KEV/credible exploit/reachable?"}
    H -->|Yes| I["High priority, fix/mitigation, consider incident response"]
    H -->|Unclear| J["Verify data path, code path, privileges, and impact"]
    I --> K{"Suitable fix available?"}
    J --> K
    K -->|Yes| L["Upgrade, rebuild, test, scan right digest, then deploy"]
    K -->|No| M["Mitigation, owner, expiry, track vendor"]
    L --> N["Close with evidence and continue monitoring"]
    M --> N
~~~

**Do not** treat this flow as a rigid script for all organizations: an actively exploited vulnerability may require **immediate service isolation or incident response** without waiting for full inventory steps. In principle, however, evidence must be retained so there is no ambiguous “fixed” state.

### 13.2. Minimum dataset for a ticket

A useful issue records:

~~~text
Asset/service       : service/project/environment name
Image                : registry/repo@sha256:<digest>
Platform             : linux/amd64 or linux/arm64
Source commit        : commit/build pipeline ID
Scanner              : name + version + DB timestamp
Finding              : CVE/GHSA/advisory + package/PURL/version
Severity source      : vendor/NVD and CVSS version if applicable
Exploitation signals : KEV, EPSS probability + date
Exposure             : public/internal/queue/upload/dependency
Reachability         : confirmed / unconfirmed / disproven + evidence
Impact               : data/secrets/availability/privilege
Fix                  : available version + right distro?
Decision             : patch / mitigation / investigate / VEX / waiver
Owner                : accountable service/security owner
Due / review date    : per policy
Proof of closure     : new digest + test/scan results + deployment evidence
~~~

**Do not** put customer data, passwords, tokens, private key configurations, or full environment variables into tickets. Internal paths/registry URLs may also need restricted read access.

### 13.3. Sample priority classes (not a universal SLA)

| Priority tier | Illustrative criteria | Action |
| --- | --- | --- |
| **P0 / urgent** | CVE actively exploited, affected, and reachable in a critical service | Consider isolation, urgent mitigation, incident triage, and emergency patch |
| **P1 / high** | Feasible public pre-auth exploit or severe data/secret impact | Fix within short policy window, test, and prioritize rollout |
| **P2 / scheduled** | Verified affected finding with limited exposure and patch available | Schedule upgrade, track, and prevent regression |
| **Investigation** | Unclear package match, unverified code path, or scanner disagreement | Gather evidence, assign owner, triage deadline |
| **Substantiated not affected** | Vendor backport or exact-artifact VEX with proof | Store/approve statement, re-evaluate upon change |
| **Time-bound accepted risk** | Unfixed, approved mitigations/assessment | Approval, expiry, monitoring, review reminder |

Tier names P0/P1/P2 and deadlines **must be defined by the organization** according to assets, legal obligations, and operational capacity. Do not use an illustrative table as mandatory compliance.

### 13.4. When a KEV is detected on a production image

If an advisory is in KEV **and** the image is verified affected:

1. Determine how many instances/environments run that digest, and whether Internet ingress or attacker-controlled inputs exist.
2. Check exploit conditions, logs/telemetry, and indicators of compromise per the incident response plan.
3. If risk is urgent, consider pausing the feature, reducing exposure, increasing monitoring, or isolating the workload per authority.
4. Upgrade the package/base image, rebuild, test, and release a new artifact via the emergency patch process.
5. Verify containers have been **recreated** with the new digest; `docker restart` on an old-image container does not change packages.
6. Retain tickets/evidence and monitor advisory/KEV updates.

**A scanner is not a forensic tool.** If there are signs a service was compromised, merely rebuilding the image does not prove the host, credentials, data, and persistence are clean; a separate incident response process is required.

### 13.5. When no fix exists: verified mitigations

Temporary remediation may include:

- Blocking a specific endpoint/parser or restricting file types/sizes if the exploit requires those inputs.
- Enforcing authentication/authorization at the boundary before the vulnerable path when feasible.
- Dropping Linux capabilities, using non-root, removing Docker socket mounts, configuring appropriate seccomp/user namespaces.
- Narrowing ingress/egress/network segmentation; note backends can still receive untrusted data from queues.
- Deploying **tested** rate limits, proxy validation, or WAF rules rather than enabling defaults blindly.
- Enabling alerting for exploit-related behavior and tracking vendor advisories.

Mitigations only reduce **risk in specific circumstances**; never mark `FixedVersion` as patched while the package bytes remain vulnerable.

### 13.6. What evidence is required to close a finding?

| Conclusion type | Minimum evidence |
| --- | --- |
| Package patched | Advisory + installed fixed version + new SBOM/image digest |
| Component removed | Final image inventory/paths and runtime verification |
| Not affected | VEX/technical assessment bound to digest and explicit conditions |
| Compensating controls | Configuration, effectiveness testing, owner, expiry |
| Wrong scanner match | Clearly cross-checked package identity/version/vendor advisory |
| Accepted risk | Decision by proper authority, time limit, monitoring |

**Never take a screenshot showing “0 vulnerabilities”** as proof to close all tickets if that report filtered with `--ignore-unfixed` or targeted the wrong image.

## 14. Advanced interpretation scenarios

### 14.1. “Critical CVE in a JSON library, yet the API has only one endpoint”

Safety cannot be inferred from endpoint count. Check whether the endpoint's body, query parameters, headers, or data from databases/queues pass through the affected JSON parser. If the parser runs in authentication middleware, **every request** may hit it.

**Action:** use dependency graphs, code search, tracing/coverage, and exploit preconditions from the advisory; if reachable, prioritize fixing. If unreachable, prove it via tests/code and record a scoped VEX/exception rather than guessing.

### 14.2. “CVE is in the build image's compiler; production runs scratch”

Distinguish **runtime exploitability** from **build supply-chain compromise**. If a compiler vulnerability triggers when processing untrusted source/code and the CI builder runs pull request code, an attacker can target the **pipeline**, not the HTTP service. Lacking the compiler in the final image shrinks runtime attack surface, not build-time risk.

**Action:** scan the final runtime image and builder/toolchain separately; isolate CI tokens, restrict network egress, update toolchains, and verify provenance.

### 14.3. “Scanner reports HIGH on old OpenSSL, yet vendor says backported”

Do not arbitrarily pick “scanner is wrong” or “vendor is wrong” by gut feel. Cross-check the **installed distro package revision** against the **vendor security advisory** and severity/match source. A vendor-patched `openssl 1.x` differs from unpatched upstream despite matching version prefixes.

**Action:** if the backport is properly applied, document evidence and report a scanner false positive; if the image uses a package outside vendor repos, that advisory may not apply.

### 14.4. “No fix exists, so ignore all unfixed findings”

`--ignore-unfixed` is merely a filter for findings with immediate upgrades. It shrinks visible rows **without shrinking actual exposure**. An unfixed CVE with active exploits or KEV listing requires mitigation/reassessment even more urgently.

**Action:** maintain a dedicated triage track for unfixed findings, monitoring vendors and deadlines/waivers.

### 14.5. “Same tag, yet Docker Desktop and CI report different CVE counts”

CI might scan `linux/amd64` while an Arm Mac scans `linux/arm64`; the registry tag may have changed; DB caches differ; or scanner metadata differs.

**Action:** record digest/platform and DB timestamp; scan the identical artifact; compare ecosystem/distro. Never compare only tags and CVE counts.

### 14.6. “Worker publishes no ports, so HIGH bugs can be skipped”

If the worker processes PDFs/images/archives/emails from users or queues, malicious payloads still reach the vulnerability. The worker may hold access to databases, storage, or cloud APIs.

**Action:** evaluate **payload** trust boundaries, reachability, sandboxing, credentials, and output side effects; never use “internal” as a blanket exemption.

### 14.7. “Updated the Dockerfile, yet production still shows the CVE”

Perhaps the Dockerfile changed, yet:

- The new image was not built or built from the wrong Dockerfile/stage.
- CI built it without pushing/publishing the new digest.
- Compose/Kubernetes still deploys the old image digest.
- Some replicas were not recreated/rolled out.
- The CVE comes from another dependency rather than the changed package.
- A newer scanner DB added an advisory for a still-present package.

**Action:** trace source commit → build → registry digest → deployment digest → scan target. Do not simply run `docker restart` expecting CVEs to disappear.

### 14.8. “Image scans 0 CVEs, yet the app leaks database credentials”

A credential may sit in an image layer, environment variable, log, or Kubernetes/Compose config; vulnerability scanners only check **known dependency advisories**. Secret exposure and DB privilege flaws are not covered by CVE scans.

**Action:** secret scanning, rotation, least privilege, and forensic review per incident plan; do not let a 0 CVE report delay action.

## 15. Practice exercises and review questions

### Exercise A — Scan the exact built image

1. Create `Dockerfile`, `app.py`, and `.dockerignore` as shown in Section 6.
2. Build tag `image-scan-lab:1` and record local image ID and OS/architecture.
3. With at least **one installed scanner**, scan the local image and record tool version, DB timestamp, and recognized OS/language package counts.
4. Record at least five fields of an actual finding **if present**. If zero findings, note that explicitly and move to the **simulated report in Section 7** for triage practice; do not fabricate CVEs.
5. Run the container non-root publishing only `127.0.0.1:18088`, and inspect runtime config with `docker inspect`.
6. State three things an image scanner **cannot** verify from scan results alone, even when the container runs cleanly.
7. Clean up only the lab container/image without deleting Docker caches/volumes of other projects.

**Question:** why can local image ID differ from registry manifest digest? Why does using a tag without noting platform make two scans hard to compare?

### Exercise B — Triage from simulated data

Using `LAB-A` through `LAB-F` in Section 7:

1. Select which finding requires immediate action if an internet-facing service has an active exploit.
2. Explain why a file-upload parser bug in an internal worker can still be severe.
3. Distinguish assessing a vulnerability in the builder stage vs. final runtime.
4. For `LAB-D`, what evidence must be gathered before marking `not_affected`?
5. For unfixed `LAB-E`, propose mitigations, owner, and review milestone.
6. For `LAB-F`, identify what backport evidence would prove the scanner match inaccurate.

**Criteria:** every decision must include **artifact, package, input, reachability, impact, evidence, and action**—never just a severity label.

### Exercise C — Distinguish CVSS, EPSS, and KEV

Assume three **fictional** vulnerabilities:

| Sample | CVSS severity | Hypothetical EPSS | Hypothetical CISA KEV | Deployment |
| --- | --- | --- | --- | --- |
| **X** | CRITICAL | 0.02 | No | Runtime package call status unclear; private API |
| **Y** | HIGH | 0.76 | Yes | Internet-facing, code path verified |
| **Z** | MEDIUM | 0.31 | No | Worker file parser holding cloud access token |

Answer:

- Why should X not necessarily be fixed before Y solely due to CRITICAL?
- Why should Y be prioritized despite having a lower CVSS than X?
- Why cannot Z be ignored just because the worker publishes no host ports?
- What does EPSS `0.76` say about the **next 30 days** in observed data?
- If Z has a tested sandbox control, how does that affect the risk assessment?
- If vulnerability X appears in KEV tomorrow, what must change in prioritization?

**Note:** all three vulnerabilities, EPSS scores, and KEV statuses in this table are **academic assumptions**, not representative of any real CVE.

### Exercise D — Upgrade the image and compare findings

1. Record the original image's tag/image ID/scan report.
2. Update the base tag **in your lab branch**, selecting a supported release without intentionally installing outdated packages.
3. Rebuild with `docker build --pull` and a different tag, e.g., `image-scan-lab:after`.
4. Scan with the same scanner/config/platform and save results; check if the new image actually changed.
5. If total CVEs dropped, verify specifically which packages/versions changed; did any new CVEs appear?
6. If total CVEs stayed the same, list at least four possibilities other than build failure.
7. Explain why testing the application's `/healthz` and functional tests remains required alongside scanning.

**Never** pick a base image solely by CVE count. An old/EOL base or an inappropriately stripped-down image can make a scan look clean while increasing operational risk.

### Exercise E — Audit an “unusually clean” report

A pipeline yields:

~~~text
Scanner report: 0 HIGH, 0 CRITICAL
Command: trivy image --ignore-unfixed --severity HIGH,CRITICAL ...
Production: public API, base distro already end-of-life
~~~

Analyze:

1. Which **types of findings did the report filter out**?
2. How can an EOL distro skew coverage?
3. Did the scanner necessarily analyze the exact deployed digest/platform?
4. Can unfixed vulnerabilities appear in KEV?
5. What steps must occur before declaring the image safe to release?
6. How must full reports and exception lists be stored for auditability?

### Exercise F — Write an operational CI policy

Design a policy for a Docker Compose project containing `api`, `worker`, and `db`:

- Scan at build time, recording SBOM and image digest.
- Include a gate prioritizing KEV/reachable critical vulnerabilities.
- Define scanner DB freshness rules and scanner timeout behavior.
- Distinguish public `api` from `worker` handling user file uploads.
- Include an approved exception/VEX `not_affected` process with expiry.
- Include continuous re-scanning of **currently deployed** images, not just new source commits.
- Define accountability across security owner, service owner, and production approver.
- Plan exposure reduction/feature disablement when no fix exists.

No platform-specific CI YAML is needed; clearly describe **inputs, outputs, exit conditions, owners, and evidence**. If illustrating a pipeline, use a diagram as in Section 11.

### Exercise G — Verify a VEX exception

A team wants to write `not_affected` because “nobody has seen an exploit yet”:

1. Explain why this is **not** evidence for `not_affected`.
2. Contrast “package absent”, “vulnerable code absent”, “code path unreachable”, and “hard to exploit due to mitigations”.
3. Which image digest/platform and advisory link must the assertion bind to?
4. Who must review, and what triggers re-evaluation when code/Compose/network changes?
5. If the business lacks time to patch right now, should risk acceptance/waiver or VEX `not_affected` be used?
6. Why must **VEX-applied** scan reports be stored alongside raw reports during investigations?

### Exercise H — Respond to a new CVE on a production image

Suppose a scanner just detected a new advisory while the production image digest did not change. Write an incident triage note covering:

1. CVE/advisory, installed package/version, affected range, and fix.
2. Affected data/applications, ingestion paths, and runtime privileges.
3. KEV/EPSS/CVSS with dates/sources and caveats.
4. Copies of the image by digest/platform across dev/staging/prod environments.
5. Exploitability, indicators of compromise, and immediate mitigation steps.
6. Patch/rebuild/test/rollout strategy and rollback conditions.
7. Evidence verifying the new final image and that the deployment actually switched.

**Question:** why does a scanner finding a new vulnerability not necessarily mean a developer just introduced that flaw into the source code?

### Lesson completion criteria

A learner meets expectations when they can:

- Use a scanner to scan an image by **exact reference/platform**, distinguishing scan success from tool errors.
- Explain at least five data fields from a finding verifiable against the original advisory.
- Distinguish CVSS, EPSS, KEV, VEX, and deployment-specific risk.
- Explain differences among base/OS packages, language dependencies, build stages, and final runtime.
- Propose actionable remediation/mitigation and then **re-scan the new digest**.
- Never hide unfixed CVEs or treat 0 CVEs as an absolute security certification.
- Produce a ticket with clear owner, evidence, deadline, and closure criteria.

## 16. Review checklist before releasing or accepting risk

| Item | Question | Expected evidence |
| --- | --- | --- |
| Artifact | Scanned the right image digest/tag and platform? | Registry manifest/index, image scan metadata |
| Build | Are Dockerfile, lockfile, and provenance linked? | Commit/build ID, SBOM |
| Scan execution | Did the tool succeed, or is the report empty due to errors? | Exit code, scanner logs |
| DB freshness | Was the vulnerability DB/advisory updated recently? | Version/timestamp and retry policy |
| Package coverage | Are OS and language packages, binary/static artifacts covered? | SBOM/PURL, scanner coverage notes |
| Match confidence | Are package/version/distro/backport verified? | Vendor advisory, changelog |
| Threat intel | Present in KEV, EPSS, and exploit reports? | Source and check date |
| Exposure | Internet, internal API, queue, file upload, or build-time? | Data-flow/network diagrams |
| Reachability | Can the vulnerable code path be triggered? | Code/test/tracing evidence |
| Privileges | UID/GID, mounts, capabilities, cloud secrets? | Compose/runtime policy |
| Business impact | Impact on data, integrity, availability? | Asset classification |
| Fix | Is there a fixed version in the right ecosystem/vendor? | Changelog, fixed version |
| Mitigation | If unfixed, are compensating controls effective? | Config/test/log/monitoring |
| VEX/waiver | Justified, bound to digest/scope, approved, with expiry? | Approved record |
| Rebuild | Image rebuilt with new packages? | New digest, new SBOM |
| Test | App still works, API/worker/health/Compose unbroken? | Unit/integration/smoke tests |
| Deployment | All replicas running the new digest? | Runtime inventory |
| Monitoring | Continuous re-scan and new advisory alerting active? | Scan schedule/dashboard |
| Incident readiness | Owner/runbook ready if new KEV/exploit emerges? | Ticket/escalation policy |
| Secrets | Do scan reports/build logs expose sensitive info? | Access/retention review |

## 17. Quick reference summary

| Statement | True or false? | Explanation |
| --- | --- | --- |
| A CVE in an image means the app was hacked | **False** | Scanners identify advisories, not compromises |
| Image showing 0 CVEs is 100% safe | **False** | Coverage, zero-days, code/config/secrets are outside scope |
| HIGH/Critical must always take absolute priority by label | **False** | Needs KEV, reachability, exposure, impact, confidence |
| EPSS 0.70 means 70% of org containers will be hacked | **False** | EPSS forecasts observed exploitation across the population in 30 days |
| CVE in KEV is a high-priority signal | **True** | Active exploitation evidence exists, yet still verify affected asset |
| Not publishing ports means worker parser bugs are harmless | **False** | Workers still process untrusted inputs from queues/files |
| Refreshing base image tag auto-patches production | **False** | Must rebuild, push, and redeploy exact digest |
| Vendor backports can fix CVEs while keeping upstream version prefix | **True** | Cross-check distro revisions and vendor advisories |
| `--ignore-unfixed` patches unfixed CVEs | **False** | Only filters the report |
| VEX `not_affected` can be recorded before enough evidence exists | **False** | Requires proper justification/assessment bound to artifact |
| Re-scan deployed images after advisory DB updates | **Necessary** | New CVEs can emerge on an unchanged image digest |
| SBOM, scanning, signing, and runtime hardening replace each other | **False** | They answer different security questions |

**Conclusion:** image scanning is an essential step in Docker supply-chain security, yet **the real value lies in interpreting results properly**. Pin the **exact image digest and platform**, verify **package + advisory**, prioritize **KEV/EPSS within the context of reachability, exposure, privilege, and impact**, remediate via **source/base update → rebuild → test → rescan → redeploy**, and maintain transparent VEX/waiver/monitoring records. Never trade away real security just to display “0 CVEs” on a dashboard.

### Official references

- [Docker Scout: docker scout cves command](https://docs.docker.com/reference/cli/docker/scout/cves/)
- [Docker Scout: Quickview, SBOM, and subcommands](https://docs.docker.com/reference/cli/docker/scout/)
- [Docker Scout: Base image upgrade recommendations](https://docs.docker.com/reference/cli/docker/scout/recommendations/)
- [Docker Scout: Create and verify VEX exceptions](https://docs.docker.com/scout/how-tos/create-exceptions-vex/)
- [Docker Scout: Quickstart guide](https://docs.docker.com/scout/quickstart/)
- [Trivy: trivy image CLI configuration](https://trivy.dev/docs/latest/references/configuration/cli/trivy_image/)
- [Trivy: Vulnerability detection and vendor severity](https://trivy.dev/docs/latest/scanner/vulnerability/)
- [Anchore Grype: Vulnerability scanning](https://oss.anchore.com/docs/guides/vulnerability/)
- [Anchore Grype: CLI and fail-on](https://oss.anchore.com/docs/reference/grype/cli/)
- [FIRST: Exploit Prediction Scoring System (EPSS)](https://www.first.org/epss/)
- [FIRST: EPSS FAQ and probability interpretation](https://www.first.org/epss/faq)
- [CISA: Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog)
- [FIRST: CVSS specifications](https://www.first.org/cvss/)
- [NVD: National Vulnerability Database](https://nvd.nist.gov/)
- [OSV: Open Source Vulnerabilities](https://osv.dev/)
- [Dockerfile reference and multi-stage](https://docs.docker.com/reference/dockerfile/)
- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker: Image digests](https://docs.docker.com/dhi/core-concepts/digests/)
- [Docker: BuildKit provenance/attestations](https://docs.docker.com/build/metadata/attestations/)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker: Bridge/network security](https://docs.docker.com/engine/network/packet-filtering-firewalls/)

# Tracking Base Images and Vendor Security Advisories

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Updates and Remediation  
> **Topic:** Establishing trusted sources to track **base images, OS package patches, and vendor security advisories**, linking alerts to actual running images, and rebuilding/redeploying with evidence.  
> **Guiding principle:** Never equate **"an advisory exists,"** **"the image contains a listed package,"** **"the workload is exploitable,"** and **"remediated across the entire runtime."**

## 1. Learning objectives and opening scenario

After completing this lesson, learners can:

1. Identify **all base images** used by a service, including across multi-stage Dockerfiles, application images, sidecars, and init containers.
2. Distinguish **image publishers**, Linux distribution vendors, upstream projects/packages, language/runtimes, and registries; locate the appropriate security advisory source for each layer.
3. Establish an advisory tracking schedule capturing source, timestamp, ID, product/release/package, fixed version, status, and evidence.
4. Explain differences among `CVE`, advisory IDs like DSA/USN/RHSA/ALAS, scanner data, CISA KEV, EPSS, SBOM, and VEX.
5. Interpret vulnerability scanner results accurately when vendors **backport patches** without changing upstream versions.
6. Link advisories to **base image digests, OCI index/manifests, SBOM package ecosystems**, and deployed workload sets.
7. Classify `affected`, `not affected`, `fixed`, `under investigation`, and `unknown` based on the exact vendor/release advisory rather than generic version strings.
8. Design remediation prioritization policies using real-world exploitation, data/privilege/network exposure, and patch availability; manage time-bound exceptions.
9. Practice **read-only** Docker/Kubernetes inspection and **offline** synthetic CVE data analysis without pulling or running suspect images.
10. Author release gates to **rebuild from approved base images, re-scan, sign/pin digests, canary deploy, and reconcile runtime `imageID`**.
11. Handle incidents when image tags shift, upstream hits end-of-support, scanners report false positives, or vulnerabilities lack patches.
12. Maintain RACI/SLO tables, checklists, and auditable reports for DevSecOps container security.

**Scenario:** An API runs image `registry.example.invalid/payments/api:stable`, built from a base image tagged `python:3.x-slim`. The scanner flags an OS package with a critical CVE. The upstream project lists fixed version `2.4.9`, while the distribution shows version `2.4.7-...+securityfix`. A developer concludes "unpatched"; another team merely runs `docker pull ...:stable` on a build machine and declares production updated. Meanwhile, an old un-rolled Pod still runs the `imageID` from before the base was fixed.

The lesson must answer **four independent questions**: what the real advisory states for this **distribution/release**; which base/image digests actually contain the component; whether **vendor backport/fix** evidence exists; and whether **currently running containers** have transitioned to the new artifact.

**Safety scope:** Labs use synthetic data and authorized metadata reads. Do not run exploits, touch production registries/tags, delete Pods, or alter cluster permissions to prove a vulnerability.

## 2. What is a base image and what does "updating the base" actually change?

### 2.1. Image inheritance tree

```mermaid
flowchart TD
  U["Upstream packages / language runtime"] --> DIST["Distribution package repository + security patches"]
  DIST --> BASE["Base image artifact + OCI digest"]
  BASE --> APP["Application image build + dependencies"]
  APP --> REG["OCI registry / signed release"]
  REG --> DEP["Deployment / Job / container runtime"]
  DEP --> SBOM["Runtime inventory + SBOM / vulnerability matching"]
  DIST --> ADV["Vendor security advisories"]
  ADV --> MATCH["Reconcile advisory to exact release/package/digest"]
  SBOM --> MATCH
  MATCH --> PATCH["Rebuild, sign, deploy and readback"]
```

A **base image** is the image named in a build stage's `FROM` instruction (or an equivalent foundation image/pack used by a build platform). A Dockerfile may have:

- **Builder base:** carries compilers, package managers, SDKs, and toolchains.
- **Runtime/final base:** carries runtime libraries, TLS stacks, shells, or utilities needed when the container runs.
- **Helper/sidecar/agent image:** not a stage of the app image itself, yet still a **deployed image** with its own attack surface.
- **`FROM scratch`:** no distribution image beneath the final stage, yet every **copied-in** binary/shared library still carries component provenance and CVEs to track.
- **Distroless/minimal/Wolfi-like:** fewer shells/package tools; **does not mean CVE-free** or exempt from SBOMs.

Updating only the builder base can leave copied artifacts in the final stage carrying outdated libraries. Conversely, if a toolchain vulnerability affects only the builder without entering runtime, assess **build compromise/supply-chain risk** separately rather than claiming the tool is definitely running in the Pod.

### 2.2. Image tag, digest, and point in time

| Information | Meaning | Mistake to avoid |
|---|---|---|
| `FROM debian:bookworm-slim` | References tag at **build time** | Tag does not auto-update built images |
| `FROM ...@sha256:<digest>` | Pins artifact content identity per registry | Digest pinning does not fetch new patches automatically |
| `docker image ID` | Local engine/model image identity | Not automatically the OCI index digest |
| `PodSpec spec.containers[].image` | Container image intent | Where a tag points now does not prove what runtime used |
| `status.containerStatuses[].imageID` | Kubelet/CRI-reported image identity for instance | `imageID` format varies across CRI/engines |
| `SBOM package version` | Component per analyzer/ecosystem | Do not infer patch status from upstream version alone |
| `Vendor advisory` | Status per product/release/fix scope | Advisories for other distros do not apply automatically |
| `Scanner finding` | Match per DB/rules/crawl time | Subject to false positives/negatives and stale DBs |
| `Rebuild/redeploy event` | Action pushing out a new image | Does not prove all old Pods left production |

A digest can remain **valid, immutable, and signed** yet become **security-outdated** once a new CVE is disclosed. Never "patch" a running container's filesystem and treat the system as updated; the standard practice is **rebuilding to produce a new image digest** and updating workloads.

## 3. Who is the vendor? Distinguishing four layers of responsibility

### 3.1. Image vendor differs from package vendor

A `python:3.12-slim` base may combine:

1. **Image maintainer/publisher:** team publishing the language image, choosing the Dockerfile/base and publish cadence.
2. **Distribution:** e.g., Debian, providing package security updates for the OS layer in that specific image.
3. **Language upstream/runtime:** e.g., Python project/PSF, releasing fixes for the interpreter/runtime.
4. **Registry:** hosts OCI artifacts/tags/audit; the registry does not determine **CVE status for every package**.

With a cloud vendor's base image, OS distribution and image publisher may belong to the same ecosystem yet still have distinct **products, support windows, and feeds**. For "distroless" bases, verify the image publisher, OS/package source, artifact SBOM, and update cadence rather than assuming a guessed Debian release.

### 3.2. Required source fields in inventory

| Field | Illustrative label | Why |
|---|---|---|
| `publisher` | vendor-image-team | Assigns publish/retag/base release accountability |
| `imageRepository` | registry.example.invalid/platform/base | Locates exact artifact, prevents name spoofing |
| `imageRefRaw` | base:stable | Traces deployment/build intent |
| `baseDigestDeclared` | sha256:... | Base artifact built from |
| `finalArtifactDigest` | sha256:... | Final image requiring redeployment |
| `osId` | debian / ubuntu / alpine / rhel / amzn | Selects matching advisory ecosystem |
| `osVersionId` | exact version/release | Selects exact branch/support window |
| `packageEcosystems` | deb, apk, rpm, pypi, npm... | Single image can span multiple advisory sources |
| `languageRuntime` | python/node/java/go... | Tracks runtime CVEs independently of OS |
| `architecture/platform` | linux/amd64, linux/arm64 | Multi-arch has distinct packages/manifests |
| `sourceAndBuild` | commit, Dockerfile stage, CI run | Traces provenance and update ownership |
| `supportEndDate` | verified vendor policy | Detects EOL and lack of patches |
| `artifactOwner` | team/service catalog | Routes tickets to the right team |

**Classification sources:** inspect SBOMs, image metadata, and build evidence; distroless/scratch images may lack an accessible `/etc/os-release` at runtime, so "os-release not found" means **UNKNOWN**, never assume "uses no OS packages."

## 4. Map of official security advisory sources

> The sources below are **starting points for verification**, not a guarantee that every vendor keeps identical API formats/URLs indefinitely. Always match your environment's exact distro, version, support tier, and data distribution policy.

| Ecosystem | Authoritative sources | What to check |
|---|---|---|
| **Debian** | Debian Security Advisories (**DSA**), Debian Security Tracker, LTS advisories (**DLA**) where applicable | Source/binary package, Debian release, fixed version, supported/LTS scope, security/point update status |
| **Ubuntu** | Ubuntu Security Notices (**USN**), Ubuntu CVE Tracker, Ubuntu Pro/ESM notices where applicable | Series, package version, Universe/Main, ESM coverage, fix status, kernel vs. container userspace |
| **Red Hat / RHEL / UBI** | Red Hat Security Advisories (**RHSA**), Red Hat CVE database, OVAL/errata feeds per entitlement/scope | RHEL major/minor streams, UBI package origin, fixed **RPM NEVRA**, backports, vendor severity |
| **Alpine Linux** | Alpine SecDB, security advisories, package repositories for stable branches | `v3.x` branch, package name/pkgver, fixed `-rN` revision, support life |
| **Amazon Linux** | Amazon Linux Security Advisories (**ALAS**), AL2/AL2023 package metadata | Exact Amazon Linux generation, release stream, and RPM build version |
| **SUSE / SLES** | SUSE security announcements, CVE/patch channels, OVAL | Product/service pack, entitlement, and fixed package version |
| **Google distroless** | Distroless release/build metadata, upstream distribution security feeds, image SBOMs where available | Runtime image variants, package origin, release cadence, rebuild digest |
| **Chainguard / Wolfi** | Vendor security status/SBOM/rebuild feeds, Wolfi package advisories/data | Package build, advisory fix state, image provenance, and support contract |
| **Docker Official Images** | Official Images repository/library definitions, language/image maintainer release notes | Image tag variant, parent lineage, publish cadence, image digest; does not replace distro vendor advisories |
| **Language libraries** | GitHub Advisory Database/GHSA, OSV, upstream release/security advisories, package registries | pip/npm/Maven/Go/Rust ecosystem, exact dependency version, and patched ranges |
| **Threat intelligence** | CISA KEV catalog, EPSS, NVD, and vendor exploit notes | Exploited-in-the-wild evidence, likelihood, CVSS context; does not override vendor fixed-version truth |

**Explanation of key IDs:**

- **CVE ID** identifies a cataloged vulnerability; a CVE alone does not specify patches across every distribution.
- **DSA/USN/RHSA/ALAS** are vendor-issued advisories; one advisory can cover **multiple CVEs and multiple packages**, and one CVE can span multiple advisories.
- **GHSA/OSV** are especially useful for application-level dependencies; the right source depends on ecosystem/package.
- **NVD/CVSS** provide general descriptions and severity scores, but may lag behind vendors and do not reflect distro backports.
- **KEV** catalogs known exploited vulnerabilities; check CVE entries and dates/requirements in the live feed rather than assuming every critical CVE is in KEV.
- **EPSS** estimates exploitation probability by model/timestamp; it is not proof of an active exploit against a specific container.

**Designate the vendor as authoritative** for *distro/release package fix status*, while still using threat intel and scanners to catch risks not yet tagged by the vendor. A vendor may rate `not affected` because vulnerable code is **not built into the package**, even when the upstream CVE cites a broad version range.

## 5. Understanding version-specific advisories: backports, EOL, and status

### 5.1. Why are backported patches easily misunderstood?

Enterprise/stable distributions often **retain the upstream major/minor version** for ABI stability and **cherry-pick/backport security patches** into their package revisions. A **completely synthetic** example:

```text
Upstream project:
  vulnerable:  4.2.0 .. 4.2.7
  fixed:       4.2.8

Distribution "distro-x" branch "stable-y":
  installed:   4.2.5-3+vendorfix2
  vendor note: CVE-20XX-01234 fixed in build 4.2.5-3+vendorfix2

Naive scanner:
  compares 4.2.5 < 4.2.8 => "vulnerable"

Vendor-aware analysis:
  reads distro package revision + official security advisory
  => "fixed for distro-x/stable-y" if evidence matches
```

These versions/advisories are **synthetic**; never use them to verify real vulnerabilities. The point is not to "ignore the scanner," but to **compare within the exact vendor's package ecosystem**, retain backport evidence, and correct scanner/vulnerability DB mappings when needed.

### 5.2. At which layers can a package patch differ?

- **Upstream fixed version:** source version released by the original project.
- **Distribution fixed package build/version:** `epoch:version-release` (RPM) or Debian/Ubuntu version including revision/epoch where present.
- **Image digest fixed:** **OCI artifact** rebuilt/published after incorporating the fixed package.
- **Running workload fixed:** **actual** Pod/container instance running the image digest containing the fixed package.
- **Exploit exposure reduced:** Pod `securityContext`/IAM/egress controls reduce impact, but do not replace patch-status evidence.

**Never compare versions lexicographically as strings** (for example, `"1.10" > "1.9"` fails under naive string ordering). Use the comparator for the exact package manager/vendor feed; RPM uses epoch/version/release, Debian has its own version ordering, and APK has its own revision rules.

### 5.3. Vendor fix status differs from "package available"

| Status | Proper interpretation | Next action |
|---|---|---|
| `affected`, fix available | Fixed package/build exists for the series and source | Rebuild image, verify scanner, roll out |
| `affected`, no fix available | Vulnerable, no vendor fix yet for the target | Mitigations, isolate, monitor, vendor escalation, time-bound exception |
| `not affected` | Vendor confirms build/feature is unaffected | Store advisory justification, verify package/release |
| `fixed` | Exact package build/release already contains the fix | Verify image uses that build and is redeployed |
| `under investigation` | Inconclusive | Record UNKNOWN; monitor feed and apply temporary protection |
| `won't fix` | Vendor does not plan to patch this product/branch | Assess migration/rebase/compensating controls and risk acceptance |
| `EOL / unsupported` | Patches no longer guaranteed per contract/branch | Migrate to a supported release; do not wait indefinitely |
| `scanner disagrees` | Vendor/scanner/version inference mismatch | Reconcile SBOM, package version, DB timestamp; never delete findings without evidence |

### 5.4. When a distro has multiple support channels

Ubuntu Pro/ESM, Debian LTS/ELTS, RHEL streams/subscriptions, and extended support tiers have **specific product/entitlement scopes**. A security fix existing in a feed your image is not configured to consume **does not mean your image has the fix**. Ask:

1. Which OS release/series, main/universe/channel/repository?
2. What is the package source and **installed version/revision inside the image**?
3. Which branch/support tier does the vendor security notice apply to?
4. Does the build pipeline hold valid credentials/repo access/update methods?
5. Does the new image digest actually contain the fixed package and pass scan/attestation?
6. Are actual Pods/tasks running the new digest or still the old digest?

## 6. Normalizing advisories into machine-readable structure

### 6.1. A normalized record

```json
{
  "advisoryId": "VENDOR-SAMPLE-2026-001",
  "publishedAt": "2026-12-14T00:00:00Z",
  "lastModifiedAt": "2026-12-14T02:00:00Z",
  "sourceType": "distribution-vendor-advisory",
  "sourceUrl": "https://example.invalid/advisory",
  "cveIds": ["CVE-20XX-01234"],
  "product": {
    "osId": "distro-x",
    "osRelease": "stable-y",
    "supportChannel": "vendor-security",
    "architectureScope": ["amd64", "arm64"]
  },
  "package": {
    "ecosystem": "deb",
    "sourceName": "libexample",
    "fixedVersion": "4.2.5-3+vendorfix2"
  },
  "status": "fixed",
  "severity": {
    "vendor": "high",
    "cvss": "UNKNOWN"
  },
  "evidence": {
    "fetchedAt": "2026-12-14T03:00:00Z",
    "verifiedPublisher": false,
    "contentDigest": "UNKNOWN"
  }
}
```

**This is synthetic data**; CVE IDs containing `20XX` are invalid for querying real CVEs. The `verifiedPublisher:false` field intentionally reminds you that **a URL string alone does not authenticate the publisher**. Production feeds must be fetched over approved domains/credentials/TLS/policies; if signed/CSAF/OVAL content is supported, record verification level explicitly.

### 6.2. Attributes to retain when feeds update

- Publisher/source URL, product/release/architecture, advisory ID, and CVE mappings.
- `publishedAt` vs. `lastModifiedAt` vs. `fetchedAt` timestamps; advisories can be amended retroactively.
- Affected/fixed package names, source vs. binary packages, ecosystems, and version schemes.
- Status (`under investigation`, `not affected`, `fixed`) plus justification if supplied.
- Severity/risk metrics (vendor, CVSS, KEV/EPSS with separate source dates).
- Package fix availability per repository/channel; superseded/withdrawn advisories.
- Parser/version/schema contract, plus signature/trust if supported by the source.
- Evidence snapshot/hash/version in retained storage.
- Alert ID and dedup key so feed re-publications do not open duplicate tickets.

### 6.3. Do not treat RSS/email alerts as the sole source of truth

Email/RSS/webhooks are great for **detecting changes**, but content may be abbreviated; reconcile against official advisory/package metadata before marking `fixed`. Some providers lack standard webhooks for all packages; poll using ETag/Last-Modified/API contracts/acceptable rate limits per product. Never scrape indefinitely or violate terms of service.

## 7. SBOM, provenance, and VEX: bridging advisories to artifacts

Advisories typically speak in terms of packages and distribution releases. SBOMs identify components inside an image, while provenance links an artifact to its base digest, source commit, and build process.

### 7.1. From affected package to running workload

```text
Vendor advisory → distro/release/package/fixed build
  → SBOM package (ecosystem, installed version, PURL)
    → base image digest + app image digest (provenance)
      → Pod UID/containerID/imageID or managed task/revision
        → trusted service owner and on-call
```

Investigation data should distinguish:

- **Runtime SBOM:** packages, binaries, and shared libraries in the final image.
- **Build-time SBOM/materials:** compilers, package managers, builder containers; vulnerabilities may affect build security without entering runtime.
- **Base image SBOM:** package lineage shared across images built from the same parent digest.
- **Application dependency SBOM:** npm/PyPI/Maven/Go modules require GHSA/OSV/upstream feeds, not Debian/RPM version comparators.
- **Provenance:** subject digest of the final artifact, actual resolved base digest, builder/source identity, and build inputs.

A Dockerfile stating `FROM base:stable` is **not enough** to know which digest the builder resolved. `scratch`/distroless images may lack package manager metadata yet still contain vulnerable binaries/libraries; inspect build manifests and file/binary artifacts.

### 7.2. Distinguish "not seen" from "proven absent"

| Observation | Permitted inference | Unwarranted inference |
|---|---|---|
| Scanner flags package affected | Finding requires vendor-aware assessment | Exploit definitely occurred |
| SBOM does not list package | Tool did not detect package within its coverage | Vulnerable code definitely absent |
| Tool exists only in builder stage | Build/supply-chain exposure exists | Tool definitely runs in final container |
| Package has vendor fixed build | Vendor fixed that specific release per advisory | App image/Pod runs that build |
| VEX `not_affected` with signer/evidence | Assertion can be verified | Every image variant/version is immune |

Package-DB-only SBOMs can miss copied libraries, statically linked binaries, vendored code, or downloads fetched during build. Where coverage is incomplete, record `INVENTORY_INCOMPLETE` and gather additional evidence instead of marking "not affected."

### 7.3. VEX is not an automatic exemption

VEX (*Vulnerability Exploitability eXchange*) can represent `not_affected`, `affected`, `fixed`, or `under_investigation` per schema. A credible assertion must specify the exact subject digest/product/architecture, vulnerability ID, justification, issuer/signer, timestamp, evidence, and invalidation conditions. Verify whether configuration/image changes invalidate the conclusion.

**Never use unverified self-declared VEX files to suppress CVEs across all images.** Risk owners approve exceptions by scope, expiry, and re-evaluation triggers.

## 8. Designing a vendor advisory monitoring system

### 8.1. Ingestion → matching → patch → runtime pipeline

```mermaid
flowchart TD
  V["Official vendor notices + distro package metadata"] --> ING["Fetch/verify; retain timestamps"]
  T["OSV/GHSA/NVD + CISA KEV + EPSS"] --> ING
  SB["Base/final digests + SBOM/provenance"] --> MATCH["Match distro/release/package/arch"]
  ING --> MATCH
  MATCH --> TRI["Risk triage + affected fleet"]
  TRI --> DEC{"Fix status?"}
  DEC -- "Fix available" --> B["Rebuild using fixed base/packages"]
  DEC -- "No fix/EOL/unknown" --> M["Mitigation + risk owner + follow-up"]
  B --> S["Rescan + sign + provenance"]
  S --> DEP["Canary + rollout immutable digest"]
  DEP --> RB["Readback runtime imageIDs/revisions"]
  RB --> E["Evidence, monitoring and closure"]
  M --> E
```

### 8.2. Five independent triggers

1. **New/updated vendor advisory:** re-evaluate all artifacts with matching packages/releases, including digests that previously scanned PASS.
2. **New OCI artifact:** register digest, SBOM/provenance, scan results, and service owner.
3. **Base tag updated:** compare parent digest/contents; a tag move is a **signal** to review, not a fix by itself.
4. **Workload rollout/new task:** update per-container `imageID` and ownership.
5. **Distribution/base EOL:** open migration tickets per support policy timing; do not wait for an unpatchable CVE.

### 8.3. Bidirectional inventory

| From | To | Evidence |
|---|---|---|
| Base digest | Final image digests | CI provenance/materials + build graph |
| Final image digest | Pods/tasks/revisions | Live/historical runtime `imageID` |
| Workload | Service owner | Controller UIDs + trusted service catalog |
| Advisory/package | Base/final images | SBOM distro/release/package match |
| Vendor fixed build | Approved rebuild | Package inventory, CI/signing/scanner |
| New artifact | Runtime instances | Rollout readback per container/platform |
| CVE/KEV/EPSS | Priority queue | Timestamped intelligence + exposure |
| Exception | Evidence/expiry | Scoped, approved risk ticket/VEX |

The system must answer both "Which final images include base digest X?" and "Which **actually running** Pods/tasks are impacted by advisory Y?"

### 8.4. Feed quality and permissions

- Prefer official vendor APIs/RSS/OVAL/CSAF as supported, with source verification and auth/rate limits.
- Store `publishedAt`, `lastModifiedAt`, and `fetchedAt` separately.
- If a feed fails, flag `STALE_FEED`, annotate historical snapshots, and **never emit a fresh unconditional PASS**.
- Deduplicate by vendor + advisory ID + product/release/package, not CVE ID alone.
- When advisories are superseded/withdrawn, retain history and prior decisions.
- Monitor parser/schema changes, latency, and missed events.
- Advisory ingestion jobs need read-only permissions only—never deploy or delete from registries.

## 9. Matching CVEs to packages by exact ecosystem

### 9.1. Necessary conditions

```text
advisory ID + CVE
vendor/product/release/channel
source/binary package identity + ecosystem
architecture and installed package version
vendor affected range/fixed build/status
SBOM component location and image digest
observation timestamp and scanner DB version
```

A CVE in `openssl` does not mean every component with "openssl" in its name is affected. Distinguish source vs. binary packages, release-specific builds/backports, and exact package manager comparators. `/etc/os-release` helps but is not immutable or always present in distroless; scanners should report detector/method/coverage.

### 9.2. Decision tree

```mermaid
flowchart TD
  A["CVE/advisory"] --> B{"Exact distro/release/package known?"}
  B -- "No" --> U["UNKNOWN + inventory request"]
  B -- "Yes" --> C{"Package present with reliable coverage?"}
  C -- "No, proven" --> NA["Not applicable with evidence"]
  C -- "Unknown" --> U
  C -- "Yes" --> D{"Vendor status?"}
  D -- "Not affected" --> N["Keep vendor justification"]
  D -- "Fixed build installed" --> F["Verify digest and rollout"]
  D -- "Affected, fix available" --> R["Rebuild, test, sign, deploy"]
  D -- "No fix/under investigation/EOL" --> M["Mitigation + risk owner"]
```

### 9.3. Scanner–vendor disagreements

| Situation | Resolution |
|---|---|
| Scanner reports vulnerable, distro backported | Verify distro release/exact package build/official notice; request scanner DB correction |
| Scanner PASS yet new vendor CVE | Re-scan with current DB, inspect SBOM and fixed build |
| Vendor `under investigation` | Keep UNKNOWN, mitigate according to risk |
| Base fixed but app copied old lib | Check final SBOM/files and Dockerfile `COPY` |
| Upstream version "old" yet vendor says fixed | Use vendor package version comparator |
| CVE only in builder tooling | Assess CI/build compromise vs. runtime separately |
| Fix available for only one architecture | Resolve OCI platform manifests and nodes |
| Advisory on EOL branch | Migrate/rebase; do not assume a patch will arrive |

**False positives/negatives are hypotheses requiring evidence**, not excuses to close tickets arbitrarily.

## 10. Prioritizing patches by exploitability and exposure

CVSS alone is not a complete work queue. Prioritization must weigh:

- **Exploit evidence:** KEV/vendor known-exploited/threat intel at a specific timestamp.
- **Reachability:** public ingress, untrusted inputs, code paths, and process privileges.
- **Blast radius:** secrets, IAM, hostPath/runtime sockets, sensitive data, multi-tenancy.
- **Affected fleet:** Pods/Jobs/tasks and actual digests across production/staging.
- **Fix status:** vendor fixed build/replacement availability, distro/EOL status.
- **Quality:** SBOM completeness, backport proof, `imageID` confidence.
- **Compensating controls:** non-root, RO rootfs, seccomp, drop caps, least-privilege network/IAM; these reduce risk, **they do not replace patches**.

| Case | Handling direction |
|---|---|
| Known exploited, public workload, package affected | Urgent containment and patch/IR |
| Critical upstream, distro build fixed | Verify vendor package/advisory and scanner discrepancy |
| Builder-only CVE | Patch builder/harden CI, review provenance |
| Vulnerable sidecar with hostPath/privileged | Raise priority, coordinate with Platform |
| EOL base in production | Migrate/rebase, scoped short-lived exception |
| Verified VEX `not_affected` | Store subject/evidence/expiry, re-evaluate |
| Base patch published, Pods still on old digest | Rebuild/redeploy and runtime readback |

**No single default patch SLA fits every CVE.** Organizations must approve SLAs by risk tier and exploit evidence; exceptions require owners/expiries.

## 11. Remediation lifecycle: from advisory to new image digest

### 11.1. Ten-step workflow

1. **Detect:** ingest official vendor advisories and scanner/KEV/EPSS updates.
2. **Classify:** identify exact distro/release/channel/package/version/architecture and fix status.
3. **Scope:** link base digest → final image digests → live/historical Pods/jobs/tasks/revisions.
4. **Prioritize:** exploitable risk, privilege/data impact, fix availability, and owner.
5. **Plan:** choose patched base/OS packages, compatibility tests, rollback, and decision gates.
6. **Rebuild:** use trusted builders and source; bump base digest without in-place container mutation.
7. **Verify:** new SBOM, vendor package build, scanner, provenance/signature, and policy.
8. **Release:** push approved immutable app image digest; update manifests/task definitions/revisions.
9. **Readback:** inspect per-container `imageID` and architecture, canaries, old replicas/Jobs/revisions.
10. **Close/reopen:** retain evidence, enforce deadlines, reopen if vendor status or vulnerability DB changes.

### 11.2. Four "updated" claims that are not equivalent

| Claim | Required evidence |
|---|---|
| Vendor fixed the CVE | Advisory fixed build for the specific distro/release/channel |
| New base image contains the fix | Package inventory/SBOM and exact new base digest |
| App rebuilt from fixed base | CI build provenance/materials and scanned/signed new app digest |
| Production remediated | **All affected workloads** switched to corresponding `imageID`/revision; traffic/Jobs verified |

Never mark `DONE` simply because the vendor released a patch before CI built, or because a registry tag was retargeted while Pods still run the old digest.

### 11.3. When no vendor patch exists yet

If exploit evidence exists or a workload is heavily exposed, the incident commander may reduce network exposure, disable vulnerable functionality, narrow IAM, swap base/vendor, or isolate the service under change control. Record risk owner, deadline, vendor escalation, and verification of compensating controls. **Never disable scanners/admission or alter the DB to claim fixed.**

## 12. Dockerfiles: from mutable base to controlled rebuilds

### 12.1. Anti-pattern

```dockerfile
# ANTI-PATTERN: mutable tag and unlocked dependencies.
FROM python:latest
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
CMD ["python", "app.py"]
```

Risks: `latest` is non-reproducible; base may change OS release outside review; dependencies lack pins/hashes; `COPY . .` can leak secrets/build outputs into the image; lacks non-root default.

### 12.2. Controlled template, not ready to build directly

```dockerfile
# CONCEPTUAL: replace digest with a real digest verified per policy.
FROM python:3.12-slim@sha256:<approved-base-digest>

WORKDIR /app

# Template assumes a Debian-based image supporting these commands.
RUN addgroup --system appgroup \
    && adduser --system --ingroup appgroup --uid 10001 app

COPY --chown=app:app requirements.lock /app/requirements.lock

# requirements.lock must use requirements format with valid hashes
# for ALL transitive dependencies.
RUN pip install --no-cache-dir --require-hashes \
    -r requirements.lock

COPY --chown=app:app app/ /app/app/
USER 10001:10001
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
CMD ["python", "-m", "app"]
```

This is a **template** with a placeholder digest so it does not run verbatim; in practice, choose a supported base version, pin platform-accurate digest/index, verify signer/SBOM, and validate pip/lockfile versions. Non-root lowers privileges but does not fix CVEs in Python/libc. Read-only rootfs, capabilities, seccomp, egress, and IAM belong to runtime policy rather than appearing automatically from a Dockerfile.

### 12.3. Installing packages in Debian/Ubuntu-based images

```dockerfile
# Illustrative only when repo/channel/version are project-approved.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
```

`apt-get update` must run **in the same `RUN` as install** to avoid stale index caching. This is **not** an auto-patch strategy for every CVE; base digest, repository snapshots/versions, lockfiles, and artifact provenance must be governed. Do not put `apt` commands in Alpine/RHEL images, and never run package managers inside live workloads to "patch an image."

## 13. Multi-stage builds: both builder and runtime need security lifecycles

### 13.1. Go + minimal final image example

```dockerfile
# BUILD DIAGRAM with placeholders; do not build verbatim.
FROM golang:<supported-version>@sha256:<verified-builder-digest> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/api ./cmd/api

FROM gcr.io/distroless/static-debian12:nonroot@sha256:<verified-runtime-digest>
COPY --from=build /out/api /api
USER nonroot:nonroot
ENTRYPOINT ["/api"]
```

- Builder base contains the Go compiler, TLS libraries, package manager, and module cache; builder CVEs may also need patching.
- Final stage does not inherit all builder packages automatically, yet copied binaries can embed static/vendored vulnerable code.
- `CGO_ENABLED=0` reduces some native-link dependencies, but does not prove the Go standard library or binary is CVE-free.
- Distroless/scratch reduces attack surface without exempting the image from scanners/SBOMs and runtime base advisories.
- When the final base lacks a shell/package database, capture provenance and metadata **at build time** rather than installing tools into production just to inspect.
- When a security fix in Go/toolchain alters the binary, rebuild the app even if the runtime base digest did not change.
- When a CVE exists only in a build-stage dependency, evaluate **supply-chain compromise** risk separately from runtime package exposure.

### 13.2. Patching one image is not enough

A service may deploy a `db-migrate` init container, sidecar proxy, log shipper, and primary runtime image. CVEs in init/sidecars can still compromise data or nodes even when the app image is patched. Image inventory must cover **all regular/init/ephemeral containers** and related Job/CronJob templates; scanning the app alone does not represent the entire Pod.

## 14. OCI multi-architecture: one tag can hold multiple patch states

```mermaid
flowchart TD
  IDX["Approved OCI index digest I"] --> AMD["linux/amd64 manifest M1"]
  IDX --> ARM["linux/arm64 manifest M2"]
  AMD --> P1["Package build A"]
  ARM --> P2["Package build B"]
  P1 --> VEN["Vendor advisory status by arch/release"]
  P2 --> VEN
```

A multi-arch image release can have a patched package on amd64 while arm64 remains `under investigation`, or scanner coverage can differ. Never close a finding just because the CI index is signed if a real platform manifest remains affected.

| OS/architecture | Artifact | Package state | Conclusion |
|---|---|---|---|
| linux/amd64 | Index I-NEW → M-AMD-NEW | Fixed build, verified | PASS for amd64 **if** runtime `imageID` matches |
| linux/arm64 | I-NEW → M-ARM-NEW | Under investigation | UNKNOWN for arm64 |
| Old running Pod | I-OLD → M-AMD-OLD | Affected | FAIL; rollout/containment needed |
| Future scheduled Job | Planned I-NEW | CI scanner PASS, not started | NOT YET RUNTIME VERIFIED |

These are **synthetic IDs**. When runtime `imageID` differs from the CI index digest, determine OCI mediaType, per-platform manifest, image config digest, or CRI format before comparing. Store raw `imageID`, registry mappings, runtime version/source, and confidence; do not treat formatting differences alone as supply-chain compromise.

## 15. CI/CD patch gates by artifact and by workload

### 15.1. Verification gates

| Stage | PASS when |
|---|---|
| Base inventory | Publisher, distribution/release/support, and parent digest known |
| Feed freshness | Vendor notices and package metadata synced reliably |
| SBOM completeness | OS/runtime/language packages and copied components meet coverage policy |
| Vulnerability matching | Distro-aware backports and fixed builds reconciled |
| Risk gate | No affected unaccepted findings exceed risk threshold |
| Provenance | Build source/builder/base digest/materials verified |
| Signing | Output digest signed by approved signer/identity; attestation subject matches |
| Registry | Immutable digest published with IAM, retention, and audit |
| Deployment config | Pod/task/revision pins approved digest; secrets/network context reviewed |
| Compatibility | Smoke, integration, ABI/TLS, DB/CSI, latency/resource tests pass |
| Canary | Partial rollout with metrics/rollback plan |
| Runtime verification | All containers/statuses/revisions in scope run the new digest |
| Evidence closure | Advisory → image digest → runtime workloads → owner/ticket recorded |

### 15.2. Release evidence record

```yaml
# SAMPLE RECORD, not a Kubernetes resource.
basePatchRelease:
  serviceId: invoice-api
  advisoryIds: ["VENDOR-SAMPLE-2026-001"]
  osId: distro-x
  osRelease: stable-y
  previousBaseDigest: "sha256:<old-digest>"
  approvedBaseRef: "registry.example.invalid/base@sha256:<new-base-digest>"
  newAppDigest: "sha256:<new-app-digest>"
  sbomEvidenceRef: "secure-store://release/sbom"
  vendorFixEvidence: "approved-advisory-ref"
  scannerPolicyVerdict: PASS
  provenanceVerification: PASS
  signerVerification: PASS
  compatibilityTests: PASS
  canaryStatus: PENDING
  productionImageIdReadback: PENDING
  owner: team-invoice
```

The PASS values are **sample values**, not real test results. Never switch production status to PATCHED while `canaryStatus` or `productionImageIdReadback` remains PENDING.

## 16. Kubernetes/OCI rollout and verifying patched runtime

### 16.1. Three distinct states to verify

1. **Desired state:** Helm/GitOps/Deployment/CronJob templates updated with the approved image digest.
2. **Controller reconciliation:** Deployments/ReplicaSets/Jobs/DaemonSets create workloads matching desired state with healthy rollout status.
3. **Observed runtime:** `containerStatuses[].imageID`, `initContainerStatuses[].imageID`, and managed-task/revision equivalents reflect the artifact containing patched packages.

A Kubernetes Deployment often has multiple ReplicaSets/Pods during a rolling update; scaling/canaries can retain old images until complete. StatefulSets have rolling update/partition behaviors; DaemonSets run across heterogeneous nodes; CronJobs only create new Jobs on future schedules while older Jobs may still be running.

### 16.2. Before/after checks without losing evidence

- Before rollout: snapshot `imageID`, Pod UIDs, node architecture, release/controller UIDs, secrets/IAM/network privileges, and CVE evidence.
- After deploy: check conditions/available replicas and **per-container** status; `kubectl apply succeeded` alone is insufficient.
- For no-fix/EOL: never treat a migration plan as an applied fix.
- If rolling back to an old digest, check whether the old build retains CVEs, schema/data compatibility, and owner approval.
- For deleted Kubernetes Pods/Jobs: rely on historical `imageID`/CRI/security telemetry rather than attributing a new Pod's `imageID` to an old event.
- For managed serverless: track actual revisions/tasks, traffic splits, background jobs, and provider API readback instead of assuming node/Pod APIs.

### 16.3. Closure statements must bound scope

An appropriate statement:

> "In cluster `prod-a` at 10:30 UTC, all regular/init containers of Pods owned by Deployment UID X checked via Pod status are running `imageID`s belonging to approved index I-NEW for amd64. CronJobs have not yet spawned new Jobs and namespace B lacks full evidence, so overall service status is **PARTIAL**, not fleet-wide PATCHED."

This is a **report structure example**, not a real result. Closure must separate artifact verified, runtime verified, and unknowns/exceptions cleanly.

## 17. When immediate patching is impossible: exceptions and compensating controls

### 17.1. Exceptions must bind to the exact artifact

An exception saying "ignore CVE-XXXX on all containers" is dangerous. Structure records like this:

```yaml
# Illustrative governance record, NOT a Kubernetes API.
remediationException:
  id: PATCH-EXC-001
  cve: CVE-20XX-01234
  advisory: VENDOR-SAMPLE-2026-001
  serviceId: invoice-api
  imageDigest: "sha256:<approved-exception-scope>"
  osRelease: "distro-x/stable-y"
  package: libexample
  affectedStatus: affected-no-vendor-fix
  runtimeExposure: "public-api-with-validated-inputs"
  compensatingControls:
    - "Restrict inbound to approved API gateway"
    - "Limit network egress and runtime IAM"
    - "Disable vulnerable feature where possible"
  owner: invoice-service-owner
  securityApprover: security-reviewer
  decision: CONDITIONAL
  expiresAt: "2027-01-15"
  reopenWhen:
    - "Vendor releases fixed package"
    - "New exploit evidence"
    - "Image/runtime configuration changes"
```

Fields are **sample data**; enforce through the organization's real policy/admission/ticketing engine. Never classify as `not_affected` solely because mitigations were applied; the software remains *affected* under active risk treatment.

### 17.2. Candidate compensating controls

- **Input:** restrict file/upload types, parser paths, request size; disable vulnerable features.
- **Network:** internal-only ingress where feasible, WAF/API gateway, NetworkPolicy/CNI, outbound allowlist.
- **Identity:** non-root, minimal ServiceAccount, drop capabilities, no privilege escalation, limited cloud IAM.
- **Data:** restrict secrets/bucket permissions, token rotation, and access logs.
- **Runtime:** read-only rootfs, seccomp RuntimeDefault/hardened profile where supported, no hostPath/runtime sockets.
- **Monitoring:** additional detection rules, IOC/egress/privilege alerts, and anomaly reviews.
- **Placement:** segregate workloads/node pools/risk tiers if required by threat model.
- **Response:** containment/rollback runbook and designated decision owner.

These layers can shrink the **blast radius**, but do not replace a fixed package; avoid marking "patched" just for reducing exposure.

### 17.3. Exception boundaries

| Condition | Handling |
|---|---|
| Exception expired | Automatically reopen finding, review fix status and mitigations |
| New image digest with similar config | Do not carry over old exception if subject scope differs |
| CVE added to KEV | Reassess severity/priority; potentially revoke exception |
| Public exposure or permissions change | Reassess exploitability and risk |
| Vendor releases patch | Schedule rebuild/rollout; do not retain exception indefinitely |
| Scanner data differs from vendor | Re-verify distro package/advisory/scan DB |
| Support channel hits EOL | Migrate or escalate; never normalize no-fix |

## 18. Ownership and responsibilities when an advisory arrives

### 18.1. RACI by step

| Control | Responsible | Accountable | Consulted |
|---|---|---|---|
| Track official vendor feeds | Security/Vulnerability Management | Security lead | Platform |
| Maintain base image catalog | Platform/Base Image Team | Platform owner | App |
| Reconcile scanner vs. vendor backport | Security + Base Image Team | Security lead | Vendor/OS maintainer |
| Build/update base digest | Base Image/CI Team | Base image owner | Security |
| App rebuild and update dependencies | App/Release Team | Service owner | Platform |
| Maintain builder/CI trust and signing | Build/Release Platform | Release owner | Security |
| Assess runtime exposure | App/SOC/IAM | Service/data owner | Security |
| Kubernetes/managed rollout | SRE/Platform | Service owner | App |
| Verify Pods/Jobs/old revisions | Platform/Telemetry | Service owner | SOC |
| Emergency incident | IR/SOC/Incident commander | Incident commander | All stakeholders |
| Risk exceptions and deadlines | Security + Risk Owner | Data/Service owner | Platform |

**Do not confuse:** OS/base image publishers may be responsible for releasing package fixes; cloud providers may manage host kernels/compute; **customers** remain responsible for rebuilding app images and redeploying their workloads.

### 18.2. Lineage-based ownership rules

- Base images are shared assets; Platform governs parent/base patch cadence.
- Every app/final image digest has a service/repository owner, not just the base maintainer.
- If a shared sidecar/agent image is injected automatically, Platform/vendor owners participate alongside the app owner.
- If a CronJob already deleted its Pod, service/data owners must still assess processed outputs.
- Self-declared, unenforced `team=...` labels must not be the sole source for auto-routing or containment.
- When an owner is missing, route to SOC/Platform fallback so critical findings are not dropped.

## 19. Designing SLIs/SLOs for the update cycle

### 19.1. Measure each stage, not just "open CVEs"

| Metric | Meaning |
|---|---|
| Advisory ingestion lag | From published/modified time to feed ingestion |
| Feed freshness | Most recent successful sync per vendor/branch |
| Base coverage | % base digests with known OS release, publisher, support status |
| SBOM coverage | % final/base digests with policy-compliant SBOMs |
| Affected fleet identification time | From advisory to list of affected services/owners/Pods |
| Scanner–vendor conflict backlog | Findings awaiting backport reconciliation |
| Fix availability lag | From vendor fix release to new approved base digest |
| Rebuild lead time | From fixed base to scanned/signed app image digest |
| Canary verification time | From release to functional/security tests and rollout evidence |
| Runtime patch completion | % affected active instances off the old digest |
| EOL workload backlog | Count of images/workloads on unsupported bases |
| Exception age / expiry | Count of overdue risk exceptions |
| Reopened CVEs | Findings previously closed where vendor/scan DB changed |
| Unknown package/arch cases | Unverified due to missing SBOM/OCI mapping |
| Incident MTTR | Time from exploitable finding to proven mitigation |

Do not set 100% targets or fixed deadlines without surveying scope, release policies, and runtime support. Maintain separate SLOs for exploited/KEV, internet-facing, high-risk tenants, and no-fix/EOL cases.

### 19.2. What a dashboard should display

- **Advisory source:** official publisher, OS version, advisory ID, and last sync.
- **Vulnerability state:** affected/fixed/not affected/unknown, CVE, package, fixed build.
- **Artifact lineage:** base digest → app digest → scanner/CI signer records.
- **Runtime exposure:** clusters/namespaces, owner, container name, `imageID`, node/platform.
- **Deadlines:** fix release date, ticket due date, exception expiry.
- **Impact:** host privileges, IAM scope, public ingress, sensitive data, and latest incident/alert.
- **Verification:** new `imageID` coverage, old revisions/tasks, canary results, and open gaps.

A dashboard showing "green" solely because a scanner sees no CVEs gives false confidence if feeds are stale, images lack SBOMs, or old Pods still run pre-patch digests.

## 20. Security advisories do not come only from the OS

### 20.1. Language runtimes and dependencies

For instance, Node/Python/Java/Go images have fewer OS packages yet still face vulnerabilities in the interpreter/JVM, app modules, TLS/HTTP libraries, or copied native dependencies. Monitor in parallel:

- OS vendor fixes (distribution package ecosystems).
- Runtime/language project security releases.
- Language dependency advisories via GHSA/OSV/upstream and package registries.
- Container image publisher release/tag/digest updates.
- CI/builder images and build tool package advisories.
- Kubernetes/CRI/CNI/CSI/base host advisories managed by Platform/cloud provider per deployment model.
- Registry/signing/attestation tooling vulnerabilities affecting integrity.

**A host kernel security notice does not mean glibc inside an image is patched**, and vice versa. In self-managed Kubernetes, node/containerd/kubelet patching is separate from app images. In managed serverless, providers handle portions of host patching per product terms without fixing customer Dockerfiles.

### 20.2. Mapping dependency ownership

| Component | Primary advisory source | Update owner |
|---|---|---|
| Debian/Ubuntu packages in base | DSA/USN and distro metadata | Base image/App owner |
| RHEL/UBI RPM packages | RHSA/Red Hat security metadata | Base image/App owner |
| Alpine apk packages | Alpine SecDB/branch repos | Base image/App owner |
| Amazon Linux packages | ALAS by release | Platform/App owner |
| Python/pip dependencies | Python upstream/OSV/GHSA/PyPI ecosystem | App/Release |
| Node/npm dependencies | Node upstream/GHSA/OSV/npm ecosystem | App/Release |
| Java/Maven dependencies | GHSA/OSV/upstream vendor/security bulletins | App/Release |
| Go compiler/stdlib/modules | Go security advisories/OSV/GHSA | Build/App owner |
| Containerd/Kubelet/Host OS | Kubernetes/CRI/vendor advisories | Cluster/Node Platform |
| Cloud managed compute host | Cloud provider product advisories | Provider + customer impact tracking |
| Admission/signing tools | Project/vendor release notes | Platform/Security |

If an app team builds internal base images, it inherits responsibility for publishing base releases with provenance and notifying downstream consumers rather than waiting passively on external registries.

## 21. Incident drill A — Advisory has a fix, yet all Pods still run old base

**Synthetic scenario:** Security receives vendor advisory `VENDOR-2026-041` for `libdemo` in `distro-x stable-y`, with a fixed package build. The base maintainer updates tag `stable` to digest B2 and announces "patched." The API app still uses final image digest A1 built from base B1; the Kubernetes Deployment still specifies A1. A Pod restarts but keeps running A1 because the app image ref did not change.

### 21.1. Claims to verify

| Claim | Conclusion |
|---|---|
| "Base tag `stable` points to B2" | True **at check time**, does not prove the app uses B2 |
| "A1 was built from B2" | Unproven; requires build provenance |
| "Pod restarted so it is patched" | False; inspect Pod `imageID` |
| "Current scanner flags A1 affected" | Requires vendor-aware matching; assume finding verified |
| "Vendor released fixed package" | May be true per advisory, not equivalent to production patched |

### 21.2. Investigation workflow

1. Verify the vendor notice applies to the exact distro/release/package and fixed build.
2. Compare B1/B2 SBOMs to confirm which base contains the fixed package.
3. Inspect A1 build provenance; if parent is B1, it has not been rebuilt with the fix.
4. Locate all app image digests depending on B1, not just the API.
5. Collect workload inventory per-container `imageID` and owners.
6. Base owner publishes verified B2; App team rebuilds A2 and scans/signs.
7. CI/Platform deploys A2 via rollout with canary and rollback.
8. Read back all Pods/Jobs/revisions; confirm old image A1 is gone outside exceptions.
9. Record timeline: vendor fix → base update → app rebuild → runtime adoption and lead times.

**Do not run** `kubectl rollout restart` in production just to test; restarting with the old image does not resolve the CVE.

## 22. Incident drill B — Scanner flags CVE despite distro backport

**Synthetic scenario:** Scanner uses upstream fixed version `4.2.8`, sees package version `4.2.5`, fails to parse `-3+vendorfix2`, and flags high. The vendor advisory for the specific distro/branch states `4.2.5-3+vendorfix2` is fixed. Developers propose disabling the scanner rule across all images.

### 22.1. Why global suppression is dangerous

- The scanner may be right for a **different distro** or older build `4.2.5-3+vendorfix1`.
- The image might contain a manual copy of the vulnerable upstream lib outside the distro package.
- The vendor advisory covers only one series/support channel, not all variants.
- The backport fix might not yet be inside the running digest; check actual installed package versions.
- Global suppression can mask new findings appearing later.

### 22.2. Decision runbook

1. Capture scanner ID, DB version, package evidence/location, and current image digest.
2. Identify distro ID/release/channel and package version **per package manager**.
3. Read vendor advisory/errata, fixed build, and architecture impact.
4. Verify the exact package build in the final image SBOM and binary/source provenance if needed.
5. Issue a vendor-aware VEX/finding exception scoped only to the exact artifact digest/product/release with evidence/expiry.
6. Report missing backport metadata to the scanner vendor/DB maintainer.
7. Keep monitoring advisory updates and recheck when image rebuilds or OS series change.
8. Update dashboard status to `VENDOR_FIXED_VERIFIED` (in scope) without claiming **all images are fixed**.

**Outcome:** prioritize vendor/package evidence over naive upstream version comparisons without abusing it to skip patching.

## 23. Incident drill C — Base release hits EOL with no remaining patches

**Synthetic scenario:** A team operates a legacy API on an EOL distro branch. The vendor no longer issues security updates under the current entitlement; the scanner flags multiple CVEs; the app relies on an old library for compatibility. The team wants to keep the digest pinned because "it has been stable for a year."

### 23.1. Risk breakdown

- Pinning a digest reproduces the artifact; **it does not create patches** after EOL.
- No new advisories does not prove zero vulnerabilities—only that support may have ended.
- Backports from unrelated branches/community forks are not automatically vendor-supported.
- If the container is internet-facing with broad runtime IAM, residual risk grows even while the app looks healthy.
- Migration may require updating runtimes, ABIs, DB drivers, TLS stacks, and library compatibility.

### 23.2. Remediation plan

1. Verify end-of-support status from vendor/entitlement per product/series.
2. Inventory packages, capabilities, and blockers for moving to a supported base.
3. Choose a supported base image/provider and verify publisher/provenance/SBOM.
4. Rebuild app in CI/staging, run integration tests, and check backward compatibility.
5. If immediate migration is blocked, restrict ingress/egress/IAM/data, add telemetry, and file a short-lived risk exception.
6. Design canary/rollback so it neither reintroduces the EOL image nor corrupts data.
7. Read back the new runtime deployment across all clusters/architectures/jobs.
8. Close the exception with migration evidence and configure EOL alerts before the next support deadline.

### 23.3. When is a "won't fix" decision valid?

Only when the risk owner holds full evidence, impact analysis, compensating controls, scope/expiry, and policy-compliant approvers. You cannot turn EOL into `fixed` with an arbitrary label or by deleting CVEs from the scanner DB.

## 24. Lab A — Inventorying base images from a Dockerfile without building

**Objective:** identify all build stages, distinguish builder/runtime bases, and list advisory feeds to track. This lab uses a **synthetic Dockerfile** created by the learner in a personal directory; do not pull or run images.

### 24.1. Illustrative Dockerfile

```dockerfile
# Lab data; symbolic digests are NOT valid for building.
ARG RUNTIME_BASE=registry.example.invalid/base/runtime@sha256:<runtime-digest>
FROM golang:<supported-version>@sha256:<builder-digest> AS builder
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM $RUNTIME_BASE AS app
COPY --from=builder /out/server /server
USER 10001:10001
ENTRYPOINT ["/server"]
```

Mark the following:

- `builder`: Go toolchain/base digest, builder OS packages, and Go/module advisories.
- `app`: runtime base can come from a build ARG; require the actual value used by CI.
- Copied binary: may carry static/vendored vulnerable code; final SBOM must cover it.
- Without provenance/SBOM, runtime base `osId/osVersion` is **UNKNOWN**—never set `fixed`.
- Builder and runtime base may belong to two different distributions; do not apply one vendor comparator to both.
- If CI overrides the build ARG, record the resolved digest in build provenance rather than trusting the Dockerfile default.

### 24.2. Learner completion table

| Component | Base/reference | Feed to monitor | Missing evidence |
|---|---|---|---|
| Builder OS | Go builder digest | OS vendor security tracker | OS release, installed source packages |
| Go compiler | Go version | Go security releases | Toolchain version/module SBOM |
| Final runtime | runtime base digest | Publisher + distro vendor feeds | Exact `osId`, release, package builds |
| Static app binary | copied from builder | Go/upstream/modules | Source/CI provenance and binary SBOM |
| Sidecar/agent | Not in Dockerfile | Sidecar publisher/advisories | Deployed Pod/task image inventory |

**PASS:** looks beyond the final `FROM`, explicitly identifies `UNKNOWN`s and required data sources.

## 25. Lab B — *Read-only* Docker image metadata inspection on a lab host

**Objective:** understand limits of the local Docker cache; do not pull/run suspect images and do not access a production Docker daemon.

```bash
# ONLY on an authorized Docker lab host.
docker context show
docker image ls --digests

# Pick a ref already in lab cache; do not use random images.
docker image inspect <approved-local-image-reference> \
  --format '{{json .RepoDigests}}'

docker image inspect <approved-local-image-reference> \
  --format '{{.Id}}'

docker image inspect <approved-local-image-reference> \
  --format '{{json .Config.Labels}}'
```

| Field | What it tells you | What cannot be inferred |
|---|---|---|
| `RepoTags` | Local attached tags | Where a tag pointed in the registry last week |
| `RepoDigests` | Digest refs stored by Docker engine | That every manifest is signed |
| `Id` | Local image identity, usually tied to config digest | OCI index digest |
| `Config.Labels` | Build/publisher-declared metadata | That the publisher is trusted without verification |
| `Created` | Image metadata timestamp | Date vendor released a CVE fix |
| `RootFS.Layers` | Engine/model layer diffIDs | Package versions and fixed state |

The Docker socket holds sensitive privileges; use only an authorized lab daemon. `docker image inspect` is not a full scanner/SBOM. **PASS:** retains raw values, marks unknown digest types clearly, and recognizes the need for vendor advisories + package SBOM + actual runtime `imageID`.

## 26. Lab C — Joining vendor advisories with SBOMs using offline data

**Objective:** use `jq` to find candidate findings by **distro/release/ecosystem/package**, without string-based version comparison. Learners save the two JSON files below in a private lab directory without cloud access.

### 26.1. File `advisories.json`

```json
[
  {
    "advisoryId":"LAB-ADV-001",
    "osId":"distro-x",
    "osRelease":"stable-y",
    "ecosystem":"deb",
    "package":"libdemo",
    "cve":"CVE-20XX-01001",
    "status":"affected",
    "affectedInstalledVersion":"2.1.0-vendor1",
    "fixedVersion":"2.1.0-vendor2"
  },
  {
    "advisoryId":"LAB-ADV-002",
    "osId":"distro-z",
    "osRelease":"branch-3",
    "ecosystem":"apk",
    "package":"libdemo",
    "cve":"CVE-20XX-01001",
    "status":"affected",
    "affectedInstalledVersion":"2.1.0-r0",
    "fixedVersion":"2.1.0-r2"
  },
  {
    "advisoryId":"LAB-ADV-003",
    "osId":"distro-x",
    "osRelease":"stable-y",
    "ecosystem":"deb",
    "package":"libother",
    "cve":"CVE-20XX-01002",
    "status":"under_investigation",
    "affectedInstalledVersion":"UNKNOWN",
    "fixedVersion":"UNKNOWN"
  }
]
```

### 26.2. File `images.json`

```json
[
  {
    "image":"team/api@sha256:SYMBOLIC-A",
    "osId":"distro-x",
    "osRelease":"stable-y",
    "packages":[
      {"ecosystem":"deb","name":"libdemo","version":"2.1.0-vendor1"},
      {"ecosystem":"deb","name":"libother","version":"1.0"}
    ]
  },
  {
    "image":"team/worker@sha256:SYMBOLIC-B",
    "osId":"distro-x",
    "osRelease":"stable-y",
    "packages":[
      {"ecosystem":"deb","name":"libdemo","version":"2.1.0-vendor2"}
    ]
  },
  {
    "image":"team/edge@sha256:SYMBOLIC-C",
    "osId":"distro-z",
    "osRelease":"branch-3",
    "packages":[
      {"ecosystem":"apk","name":"libdemo","version":"2.1.0-r0"}
    ]
  }
]
```

`CVE-20XX-...` and `sha256:SYMBOLIC-...` are **synthetic tokens, not valid IDs for querying real registries/advisories**.

### 26.3. Joining candidate advisories

```bash
# On a lab machine with jq; reads only the two synthetic JSON files.
jq -n \
  --slurpfile adv advisories.json \
  --slurpfile imgs images.json '
  $imgs[0][] as $img
  | $img.packages[] as $pkg
  | $adv[0][]
  | select(
      .osId == $img.osId
      and .osRelease == $img.osRelease
      and .ecosystem == $pkg.ecosystem
      and .package == $pkg.name
    )
  | {
      image: $img.image,
      advisory: .advisoryId,
      installedVersion: $pkg.version,
      vendorStatus: .status,
      affectedExampleVersion: .affectedInstalledVersion,
      vendorFixedVersion: .fixedVersion,
      versionComparison: "NOT_PERFORMED"
    }
'
```

**Expected output:**

| Image | Advisory | Installed | Status |
|---|---|---|---|
| SYMBOLIC-A | LAB-ADV-001 | vendor1 | Candidate affected |
| SYMBOLIC-A | LAB-ADV-003 | 1.0 | UNKNOWN, vendor investigating |
| SYMBOLIC-B | LAB-ADV-001 | vendor2 | Candidate vendor-fixed, real package status unverified |
| SYMBOLIC-C | LAB-ADV-002 | r0 | Candidate affected |

This command **does not** compare versions/fixed ranges; production requires Debian/RPM/APK comparators and official vendor metadata. Candidate matches differ from verified affected/fixed determinations.

### 26.4. Negative tests

- Change A's `osRelease` → no longer matches old branch.
- Change ecosystem from `deb` to `apk` with the same package name → no match.
- Change A's distro to Z → must not apply vendor X.
- Change version to `2.1.0-vendor10` → never compare lexicographically against `vendor2`.
- Deliberately omit a package from SBOM → empty output **does not prove** a fix.
- Add a different scanner DB timestamp → report must record source and staleness.

**PASS:** joins by exact distro/release/ecosystem, preserves candidate status, and does not report patched without package-version/fix evidence.

## 27. Lab D — Comparing package versions/backports with the right tools

**Objective:** understand distro-specific version ordering. Run only on a lab machine with suitable tools; never run `apt upgrade`/`dnf update` in production.

### 27.1. Debian/Ubuntu (synthetic strings only)

```bash
if dpkg --compare-versions '2.1.0-1+vendorfix2' ge '2.1.0-1+vendorfix1'; then
  printf 'VERSION_ORDER_OK\n'
fi

if dpkg --compare-versions '1.10-1' gt '1.9-1'; then
  printf 'SEMANTIC_VERSION_ORDER_OK\n'
fi
```

Expect both OK lines per Debian version semantics. **Version ordering is only one check**; it does not prove a package came from the right repository/advisory or contains the backport.

### 27.2. Other ecosystems

RPM uses NEVRA/epoch/version/release compared via `rpmvercmp`; Alpine APK has its own package version/revision rules. Never use `dpkg --compare-versions` to evaluate RPM/APK, and never compare versions using JS/lexicographic string comparison. Images lacking package managers may need SBOM/build metadata.

```text
CVE/advisory: ...
OS ID/release/channel: ...
Installed source/binary package and full build: ...
Vendor fixed build and source: ...
Comparator/tool and version: ...
Result: AFFECTED/FIXED/NOT_AFFECTED/UNKNOWN
Confidence and missing evidence: ...
```

**PASS:** recognizes ecosystem-dependent comparators and reconciles version ordering with official advisory status rather than concluding from version numbers alone.

## 28. Lab E — Inspecting `imageID` of every container in Kubernetes (read-only)

**Objective:** identify app, init/sidecar, and ephemeral containers **actually running** before and after a base patch. Lab creates/deletes no Pods and touches no host sockets.

**Prerequisites:** `kubectl`, `jq`, and `get/list pods` permissions in an authorized lab namespace. If RBAC denies access, use offline labs; never request `cluster-admin`.

### 28.1. Preflight

```bash
kubectl config current-context
ns="patch-lab"
kubectl -n "$ns" get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase'
```

### 28.2. Container status across all container types

```bash
ns="patch-lab"

kubectl -n "$ns" get pods -o json |
jq -r '
  .items[] as $p
  | (
      (($p.status.containerStatuses // [])
        | map(. + {"_kind":"regular"}))
      + (($p.status.initContainerStatuses // [])
        | map(. + {"_kind":"init"}))
      + (($p.status.ephemeralContainerStatuses // [])
        | map(. + {"_kind":"ephemeral"}))
    )[]
  | [
      $p.metadata.namespace,
      $p.metadata.name,
      $p.metadata.uid,
      ($p.spec.nodeName // "UNSCHEDULED"),
      ._kind,
      .name,
      (.containerID // "UNKNOWN_CONTAINER_ID"),
      (.image // "UNKNOWN_IMAGE"),
      (.imageID // "UNKNOWN_IMAGE_ID"),
      (.restartCount | tostring)
    ] | @tsv
'
```

`imageID` does not necessarily match the CI OCI index digest format. It can be a per-platform manifest/config ID or runtime-specific string. Container restarts change `containerID` while Pod UID may remain. If Pending/image not pulled, record UNKNOWN; never use PodSpec `image` as runtime proof.

### 28.3. Declared images in PodSpec

```bash
kubectl -n "$ns" get pods -o json |
jq -r '
  .items[] as $p
  | (
      (($p.spec.containers // []) | map(. + {"_kind":"regular"}))
      + (($p.spec.initContainers // []) | map(. + {"_kind":"init"}))
      + (($p.spec.ephemeralContainers // []) | map(. + {"_kind":"ephemeral"}))
    )[]
  | [$p.metadata.name, $p.metadata.uid, ._kind, .name, .image] | @tsv
'
```

Join both tables **by cluster/Pod UID/container name/kind and timestamp**. Never print env/Secret values. Live results reflect current state only; historical jobs/revisions need snapshots/CRI/CI records.

### 28.4. PASS criteria

| Check | PASS when |
|---|---|
| Pod identity | Includes UID, not Pod name alone |
| Per-container image | Captures raw `imageID` for exact app/init/sidecar/debug |
| Runtime digest mapping | Reconciles OCI index/manifest and node architecture with evidence |
| Rollout fixed | Zero remaining affected `imageID`s in inspected active scope |
| Historical Jobs | Historical snapshot captured or explicit `FORENSIC_GAP` noted |
| Safety | `get`/`list` only; no exec/delete/rollout restart |

## 29. Lab F — Auditing Deployment/Job/CronJob templates

**Objective:** catch old images still declared in **future workloads** even after current Pods were replaced.

### 29.1. Extracting image refs from controller templates

```bash
ns="patch-lab"

kubectl -n "$ns" get \
  deployments,statefulsets,daemonsets,jobs,cronjobs \
  -o json |
jq -r '
  .items[] as $o
  | (
      if $o.kind == "CronJob"
      then $o.spec.jobTemplate.spec.template.spec
      else $o.spec.template.spec
      end
    ) as $s
  | (
      (($s.containers // []) | map(. + {"_kind":"regular"}))
      + (($s.initContainers // []) | map(. + {"_kind":"init"}))
    )[]
  | [
      $o.kind,
      $o.metadata.name,
      $o.metadata.uid,
      ._kind,
      .name,
      .image
    ] | @tsv
'
```

This query covers only the listed workload kinds; custom operators/CRDs have separate PodSpec paths. Ephemeral debug containers do not appear in controller templates. Namespace RBAC may prohibit listing all kinds; mark UNKNOWN rather than escalating privileges.

### 29.2. Recording ownerRefs by UID

```bash
kubectl -n "$ns" get pods -o json |
jq -r '
  .items[] as $p
  | ($p.metadata.ownerReferences // [])[]
  | select(.controller == true)
  | [
      $p.metadata.name,
      $p.metadata.uid,
      .kind,
      .name,
      .uid
    ] | @tsv
'
```

Pods owned by a Deployment typically follow Pod → ReplicaSet → Deployment; CronJob Pods follow Pod → Job → CronJob. Match `ownerReferences.uid`, not name alone. Deleting and recreating a controller with the same name produces a different UID.

### 29.3. Templates vs. running workloads

| Source | Reveals | Does not replace |
|---|---|---|
| Deployment/CronJob template | Intended image for new Pods | Historically executed images |
| ReplicaSet/Pod status | `imageID` of existing instances | Full GC'd history |
| CronJob template | Future Job images | Completed Job effects |
| Helm/GitOps release | Desired state and review | Runtime `imageID`/traffic |
| Managed task/revision API | Provider deployments/revisions | K8s `ownerReferences` (if service lacks that API) |

**PASS:** never marks production patched if current Pods are clean while CronJob templates or old revisions still reference the flawed digest.

## 30. Lab G — OCI index and per-architecture patch coverage (offline)

**Objective:** observe how an image index holds multiple platform manifest descriptors without querying a registry.

### 30.1. File `oci-index-lab.json`

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:SYMBOLIC-AMD64",
      "size": 1000,
      "platform": {"os": "linux", "architecture": "amd64"}
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:SYMBOLIC-ARM64",
      "size": 1100,
      "platform": {"os": "linux", "architecture": "arm64"}
    }
  ]
}
```

`sha256:SYMBOLIC-...` are **invalid synthetic labels by digest format** and cannot serve as cryptographic evidence.

### 30.2. Filtering platforms with jq

```bash
jq -r '
  .manifests[]
  | [
      (.platform.os // "UNKNOWN"),
      (.platform.architecture // "UNKNOWN"),
      (.platform.variant // "-"),
      .mediaType,
      .digest
    ] | @tsv
' oci-index-lab.json

jq -r '
  .manifests[]
  | select(.platform.os == "linux"
           and .platform.architecture == "arm64")
  | .digest
' oci-index-lab.json
```

Expect the second command to output `sha256:SYMBOLIC-ARM64`.

### 30.3. Exercise

Suppose the distro fixed `linux/amd64` while arm64 is `under investigation`:

- **amd64:** candidate fixed, still needs package build/runtime `imageID` evidence.
- **arm64:** UNKNOWN, do not close finding fleet-wide.
- **Pending Job:** CI-approved index, runtime not yet verified.
- **Old Pod:** if `imageID` maps to the affected manifest, still vulnerable.
- **Signed index:** signature does not turn an unpatched package into fixed.

Real verification requires OCI index/manifest bytes and digests/hashes, mediaType, signer subject, and `imageID`/CRI mapping; do not treat example JSON as cryptographic proof.

## 31. Lab H — Checking CI gates and finding closure conditions (offline)

**Objective:** demonstrate that "scanner PASS" and "base fixed" are still insufficient if Pods/Jobs run old images. No real CI/cloud connection.

### 31.1. File `release-evidence.json` (synthetic data)

```json
{
  "service": "invoice-api",
  "advisoryStatus": "fixed",
  "vendorPackageEvidence": true,
  "baseDigestVerified": true,
  "sbomAndScannerPass": true,
  "signerAndProvenancePass": true,
  "compatibilityTestsPass": true,
  "canaryCompleted": true,
  "allAffectedRuntimeImageIdsVerified": false,
  "oldTrafficAndJobsChecked": false,
  "exceptionApproved": false
}
```

### 31.2. Checking gates with jq

```bash
jq '
  . as $r
  | {
      artifactGate: (
        $r.vendorPackageEvidence
        and $r.baseDigestVerified
        and $r.sbomAndScannerPass
        and $r.signerAndProvenancePass
        and $r.compatibilityTestsPass
      ),
      productionClosureGate: (
        $r.vendorPackageEvidence
        and $r.baseDigestVerified
        and $r.sbomAndScannerPass
        and $r.signerAndProvenancePass
        and $r.compatibilityTestsPass
        and $r.canaryCompleted
        and $r.allAffectedRuntimeImageIdsVerified
        and $r.oldTrafficAndJobsChecked
      )
    }
' release-evidence.json
```

**Expected:** `artifactGate=true`, `productionClosureGate=false`. Flip `allAffectedRuntimeImageIdsVerified` to true while `oldTrafficAndJobsChecked=false` → production closure remains false. An approved exception does not produce a patch; exceptions belong to a **separate risk acceptance branch**.

### 31.3. Negative tests

| Simulated change | Valid outcome |
|---|---|
| `sbomAndScannerPass=false` | Artifact gate FAIL |
| `signerAndProvenancePass=false` | Artifact gate FAIL |
| `canaryCompleted=false` | Production closure FAIL |
| `allAffectedRuntimeImageIdsVerified=false` | Production closure FAIL |
| `oldTrafficAndJobsChecked=false` | Production closure FAIL |
| `exceptionApproved=true` | Must not mark "PATCHED" without runtime proof |

**PASS:** articulates differences among artifact verified, rollout verified, and risk exception.

## 32. Lab I — Controlled rebuild in Docker lab (optional)

**Objective:** produce a **new final image digest** from an updated base and record evidence prior to deployment. Supports **two modes**.

### 32.1. Default offline mode

Consider the synthetic facts:

```text
Base B1: sha256:OLD (vendor reports affected)
Base B2: sha256:NEW (fixed package verified for branch)
App A1: built from B1; active Pod imageID matches A1
App A2: candidate rebuild from B2, CI scan/sign PASS
Deployment desired: A2; active Pod still A1
```

Answer:

1. Does B2 belong to the right distro release/fixed package build and an approved publisher?
2. Does A2's CI provenance record **resolved base digest B2**?
3. Does A2's SBOM include OS/runtime components and a fresh scan DB?
4. Do signatures/attestation subjects match artifact A2?
5. Do smoke/integration/ABI/TLS/DB tests PASS?
6. Do rollout/canaries have a rollback plan and owner?
7. Has runtime moved completely off A1? **If not, production is not patched.**

### 32.2. Optional local build mode

In an isolated Docker lab with **provided** Dockerfile/source/approved base digest, you may run the general command:

```bash
# ONLY on an authorized lab machine. May pull base and run build steps.
# Dockerfile.patch-lab must exist with a REAL verified digest.
docker build \
  --file Dockerfile.patch-lab \
  --pull \
  --tag patch-lab:review \
  .

# Inspect local lab identity of the built image.
docker image inspect patch-lab:review \
  --format '{{.Id}}'
```

`docker build --pull` is **not read-only**: it contacts registries, downloads bases, executes build steps, and writes to the local Docker cache. Use only with trusted source/bases and approved network/budget/lab scope; otherwise complete offline. Never `docker run` suspect images and never push tags to production.

### 32.3. What to test after rebuild?

- **Artifact:** SBOM/fixed package build, vendor-aware scanner, signer/subject/build provenance.
- **Function:** API status, DB migrations/drivers, CA certificates, TLS/crypto, file permissions, startup.
- **Security negative:** no new `privileged`/hostPath/runtime sockets, least-privilege IAM/egress preserved, no secrets in logs.
- **Performance:** cold start, memory/CPU, concurrency, and network/storage integration.
- **Deployment:** Helm/manifest/task/revision pins new digest; rollback does not restore policy-violating CVE digests.
- **Runtime:** accurate per-container `imageID`s across all architectures, old traffic/Jobs checked.

**PASS:** understands rebuilding creates a new app artifact; updating a base tag or running `apt-get upgrade` inside a live container is **not** equivalent to releasing a patch.

## 33. Lab J — Building a response timeline when an advisory updates

**Objective:** connect advisory publish/update, base rebuild, app rebuild, and runtime rollout to calculate remediation lag. Uses synthetic data only; no registry access.

### 33.1. Illustrative timeline

```text
2026-12-14T07:00Z  Vendor publishes notice N1: package P affected, no fix
2026-12-14T09:00Z  Security fetches notice N1, opens ticket T1
2026-12-14T10:00Z  Vendor updates N1: fixed build P2 for distro-x/stable-y
2026-12-14T11:00Z  Base image team builds B2 using P2, verifies SBOM
2026-12-14T12:00Z  App team rebuilds A2 from B2, signs artifact
2026-12-14T13:00Z  Staging/canary A2 PASS
2026-12-14T14:00Z  Production rollout starts
2026-12-14T15:00Z  Remaining old Pod A1 still Running (FAIL)
2026-12-14T16:00Z  Last old Pod removed; imageID readback PASS
```

### 33.2. Conclusion table

| Milestone | Completed work | Must not claim |
|---|---|---|
| 07:00 | Affected/no fix known | Fixed |
| 10:00 | Vendor fixed build published | Base/app images patched |
| 11:00 | Base B2 contains P2 per evidence | App A1 auto-updated |
| 12:00 | App A2 artifact built/signed | Production runs A2 |
| 13:00 | Canary function PASS | Fleet-wide rollout complete |
| 15:00 | Part of production still A1 | Patch complete |
| 16:00 | Runtime readback of all scoped instances PASS | All other components have zero CVEs |

Each milestone carries its own `eventTimeUtc` and `evidenceRef` in production. Record both advisory **published** and **modified** times because fixed builds may arrive after initial CVE disclosure.

### 33.3. Negative test on historical state

Suppose a CronJob finished at 08:00 using A1 and its Pod was cleaned up. Even though active Pods at 16:00 are clean, historical CVE exposure may have occurred and data impact needs review—especially if exploited-in-the-wild. Runtime patch closure and incident impact closure are **two separate decisions**.

**PASS:** computes intervals across detection → vendor fix → base rebuild → app rebuild → rollout completion without collapsing everything to one "updated" timestamp.

## 34. Lab K — Reviewing exceptions and vendor status changes

**Objective:** determine whether an exception must be reopened when feeds change, without running cluster operations.

### 34.1. Synthetic case

```text
Exception ID: EX-007
Image digest: APP-A1
Vendor status at approval: affected, no fix
Workload: internal parser; network egress restricted
Expiry: 2027-01-15
New event: vendor fixed package released
New event: parser is exposed to untrusted external payload
Current scanner database: updated
Current workload imageID: APP-A1
```

### 34.2. Required questions

- Is the exception still valid once a fixed package exists? **Must re-evaluate**; never extend automatically.
- Did runtime exposure change? **Yes**, untrusted input raises risk.
- Has image A1 been patched? **No**, digest is unchanged and still running.
- Should the entire service be shut down? Decided by incident/risk owner based on severity, availability, and compensating controls—never act unilaterally.
- Next steps? Verify vendor fix, rebuild from patched base, scan/sign, compatibility tests, canary, and runtime readback.
- If immediate rebuild is impossible? Add mitigations/tests; risk owner sets expiry and emergency deadline.

**PASS:** exception record includes exact digest, distro/release, advisory ID, expiry, reopen triggers, evidence, and owner. Never use "approved exception" as proof the artifact is fixed.

## 35. Operational runbook: receiving advisory → handling → verifying remediation

### 35.1. Upon receiving a vendor security notice

```mermaid
flowchart TD
  A["Vendor advisory or scan alert"] --> B["Authenticate source, release and affected package"]
  B --> C["Join SBOM → base/app digest → deployed workload"]
  C --> D{"Fix available and compatible?"}
  D -- "Yes" --> E["Build new base/app digest with trusted CI"]
  D -- "No/unknown" --> F["Contain/mitigate, risk owner, exception expiry"]
  E --> G["Verify package build, SBOM, scan, provenance, signer"]
  G --> H["Test compatibility, rollout canary"]
  H --> I["Readback all container imageIDs and old traffic/jobs"]
  I --> J{"All affected scope verified?"}
  J -- "No" --> K["PARTIAL/UNKNOWN, continue remediation"]
  J -- "Yes" --> L["Document closure and monitoring"]
  F --> K
```

### 35.2. Step 1 — Verify source and classify

1. Capture official vendor advisory URL/source, ID, and `published`/`modified` timestamps; confirm exact product/OS release.
2. Identify CVE, source/binary packages, fixed build, architecture, and support channel.
3. Record current risk evidence: KEV/EPSS/vendor exploit status, scanner DB timestamp, and detection confidence.
4. Check feed updates/superseded/withdrawn status; avoid trusting an incomplete screenshot of an advisory.
5. If vendor says `not affected`/backport fixed, capture justification and exact package build.
6. If vendor says EOL/no fix/under investigation, never mark PATCHED; route to mitigation/risk lane.

### 35.3. Step 2 — Scope analysis

7. Use SBOM/base inventory to list app images built from the affected base digest.
8. Check whether app images contain static/copied/linked dependencies invisible to package managers.
9. Check init/sidecar/ephemeral images, batch/Job/CronJob, and Helm/GitOps references.
10. Resolve OCI index/platform manifests; never treat one patched manifest as covering all architectures.
11. Use active Pod/task/revision `imageID`s to find workloads **actually** running affected artifacts.
12. Map from `ownerReferences`/controller UID or managed-service ID to the service catalog and on-call.
13. Audit historical workloads during the vulnerability window if the CVE has exploit evidence or data impact.
14. If metadata/SBOM is missing, record UNKNOWN and prioritize filling it; do not ignore unidentified services.

### 35.4. Step 3 — Urgent handling and patch planning

15. Triage by reachability, privileges/IAM/secrets/data; high risk may require an incident commander.
16. If needed, restrict ingress/egress, disable vulnerable features, and check suspicious activity per authorized runbook.
17. Choose vendor fixed base/package or supported replacement; verify image publisher/trust.
18. Plan compatibility, data/DB schemas, rollback and canary, deployment window, and change approval.
19. If vendor has no fix, set scoped exception/mitigations/expiry and advisory follow-up.
20. Never run exploits or patch running containers in-place to "prove a fix."

### 35.5. Step 4 — Trusted rebuild and artifact verification

21. Record builder/source/materials/base digest in provenance.
22. Run clean CI rebuild creating a new final image digest; never reuse mutable tags as release identity.
23. Generate/update SBOM and scan with a fresh DB and distro-aware matching (vendor backports).
24. Verify signature/provenance subject, signer identity, builder/source, and policy.
25. If scanner and vendor disagree, document finding with scoped vendor evidence/VEX.
26. Separate OS packages vs. language dependencies vs. builder-only vulnerabilities.
27. Verify the image index and every relevant platform manifest, not just the CI runner's architecture.

### 35.6. Step 5 — Deployment, verification, and closure

28. Run canary workload and integration tests: startup, TLS, DB/CSI, network, secrets/IAM, metrics, latency.
29. Roll out approved digest with audit; monitor Deployment/StatefulSet/DaemonSet/Jobs/CronJobs and managed revisions/tasks.
30. Verify per-container runtime `imageID`s, Pod UIDs, node/platform, old replicas, traffic splits, and background jobs.
31. Do not "close" while the app image is fixed yet a sidecar/Job template remains vulnerable.
32. Check configuration drift: `imagePullPolicy`, manifest pins, registry signer trust, runtime IAM/privileges.
33. SOC/IR reviews exploitable incidents; never equate "patched" with "no data exfiltration occurred."
34. Retain timeline, official advisory status, release/CI evidence, scanner/VEX exceptions, and approvals.
35. Reopen on advisory updates, new exploit evidence, new image variants/architectures, or expired exceptions.

### 35.7. Ticket report template

```text
Finding ID: ...
Source: vendor advisory URL/ID + fetchedAt/lastModifiedAt
CVE(s): ...
Affected OS/release/channel/architecture: ...
Package(s) + installed full builds: ...
Vendor affected/fixed/not_affected status: ...
KEV/EPSS/vendor exploit evidence (source+date): ...
Base digest(s) affected: ...
Final artifact digest(s)/SBOM/provenance: ...
Clusters/Pods/tasks/revisions, container imageIDs: ...
Business/service owner and on-call: ...
Exposure/privileges/data context: ...
Mitigation or exception/expiry: ...
Approved new base digest and app digest: ...
CI scan/attestation/signer policy verdict: ...
Canary and compatibility tests: ...
Runtime readback incl. Jobs/sidecars/old revisions: ...
Open gaps/unknowns: ...
Decision: PATCHED_VERIFIED / MITIGATED / EXCEPTION / PARTIAL / UNKNOWN
Approved by / dateUTC / evidence refs: ...
```

No single column `CVE resolved=true` can substitute for the full evidence chain.

## 36. Production checklist for base and vendor advisory tracking

### 36.1. Feeds and classification

- [ ] Every base image records publisher, repository, owner, digest, and OS ID/release/channel.
- [ ] Support/EOL windows known for each distro/image variant and language runtime.
- [ ] Official vendor feed/tracker integrated for Debian/Ubuntu/RHEL/Alpine/Amazon Linux or applicable ecosystem.
- [ ] Separate feeds tracked for image publisher release notes and upstream runtime advisories.
- [ ] GHSA/OSV/upstream tracked for app-level dependencies without mixing into OS feeds.
- [ ] KEV/EPSS/NVD used to aid risk triage, not replace official fixed-package truth.
- [ ] Sync/ETag/API schedules, `published`/`modified`/`fetched` timestamps, and feed freshness monitoring active.
- [ ] Parser ownership and schema drift detection prevent silently dropping advisories.
- [ ] Feed source provenance protected with least-privilege access.
- [ ] Withdrawn/superseded/updated advisories maintain history and re-evaluation policy.
- [ ] Every external advisory matched by CVE + vendor advisory ID/product/release/package.
- [ ] EOL/unmaintained images trigger migration tickets even before new CVEs appear.

### 36.2. SBOM and artifact lineage

- [ ] Final artifact SBOM covers OS + runtime/language dependencies per coverage policy.
- [ ] Builder-only tools and copied/native/static dependencies inventoried per threat model.
- [ ] Base image digest and final app digest captured in verified CI provenance.
- [ ] All regular/init/sidecar/ephemeral images and Jobs/task definitions inspected.
- [ ] Registry artifacts pinned by immutable digest; tag mutations never serve as historical identity.
- [ ] OCI index → platform manifest mapping accurately resolves by architecture.
- [ ] Raw `imageID` stored verbatim per CRI with `digestType` confidence.
- [ ] Image config digest never mistaken for index digest.
- [ ] Signing/attestation subjects and builder/source trust verified.
- [ ] Package names/ecosystems/source-vs-binary mappings match vendor conventions.
- [ ] Scanner DB/version/timestamp/coverage recorded alongside findings.
- [ ] Findings/exceptions/VEX bound to exact artifact digest; never suppressed by repo wildcard.
- [ ] Vendor backport fixed versions verified using exact distro package comparators.
- [ ] "Package not found" requires coverage/absence proof before marking `not_affected`.

### 36.3. Risk triage and remediation

- [ ] Risk policy prioritizes exploited/KEV, public workloads, and privileged/IAM/data-sensitive services.
- [ ] Severity, exploitability, and confidence tracked distinctly.
- [ ] Owner/champion assigned per CVE/finding with escalation when unowned.
- [ ] Vendor no-fix/under-investigation/EOL cases have mitigations and a risk decision owner.
- [ ] Exceptions specify subject digest, distro/channel, justification, expiry, and reopen triggers.
- [ ] New vendor fixes or exploit evidence reopen exceptions automatically as needed.
- [ ] Controlled base patches and app rebuilds avoid in-place production filesystem edits.
- [ ] Fixed package build confirmed in new base/final image SBOM.
- [ ] Conflicts between scanner status and vendor advisory status reconciled.
- [ ] Artifacts built by trusted CI, signed, and released by immutable digest.
- [ ] Compatibility smoke/integration/tests, TLS/DB/CSI, performance, and rollback reviewed.
- [ ] Seccomp, privileged/hostPath, IAM, or registry protections never weakened to make a patch run.
- [ ] Emergency containment approved by IR/SRE while preserving risk evidence.

### 36.4. Runtime verification

- [ ] Both declared image and runtime `imageID` read back for the exact container.
- [ ] Pod UID, full `containerID`, node/architecture, and timestamp captured for correlation.
- [ ] Deployment/ReplicaSet/StatefulSet/DaemonSet/Job/CronJob templates audited.
- [ ] Running Pods and **future Jobs** use approved references.
- [ ] Old ReplicaSets, jobs, canary/traffic/revisions/tasks off affected digests outside exceptions.
- [ ] Historical snapshots exist for deleted Pods/Jobs or explicit `FORENSIC_GAP` logged.
- [ ] Managed serverless services queried via provider revisions/tasks/traffic APIs rather than assuming Kubernetes Pod APIs.
- [ ] Multi-arch index/manifest membership and package fix state verified per platform.
- [ ] Remediation never closed solely on registry tag or Deployment template updates before `imageID` changes.
- [ ] Runtime security monitoring active to detect abuse/exploitation during the vulnerability window.

### 36.5. Evidence, reporting, and SLOs

- [ ] Lead time metrics tracked: vendor published → ingested → base rebuilt → app rebuilt → runtime verified.
- [ ] Dashboard displays affected digests/services/fleets/owners and feed staleness.
- [ ] Tickets/evidence reference advisory, scanner, SBOM, CI, signature, and runtime snapshots.
- [ ] Logs/snapshots exclude Secret values, tokens, and unnecessary user data.
- [ ] Evidence stored with appropriate ACLs, retention, and tamper-evidence.
- [ ] Statuses clearly distinguish `VERIFIED_PATCHED`/`PARTIAL`/`UNKNOWN`/`NOT_AFFECTED`/`EXCEPTION`.
- [ ] Incident impact assessment handled independently from deploying the fix.
- [ ] Every `UNKNOWN` has an owner/next action/deadline and is never hidden from dashboards.
- [ ] Risk owner/IR/Security approve closure or scoped residual risk.
- [ ] Re-evaluation triggered when distro/vendor support windows end or upstream/security policies change.

## 37. Common misconceptions when tracking base images

**"The base image has a new tag, so the app container is patched."** False. Old app images do not rebuild themselves; old Pods do not change `imageID`.

**"Digest pinning automatically picks up all security patches."** False. Pinning freezes content; you must actively release new digests.

**"A SHA256 digest proves the image is CVE-free."** False. A digest only identifies bytes; it says nothing about code safety or signatures.

**"An image with a PASS signature has no vulnerabilities."** False. Signing/provenance and vulnerability status are separate controls.

**"The scanner saw zero CVEs yesterday, so it's clean today."** False. Vendor advisories/databases can change after a scan.

**"NVD's upstream fixed version is newer than the distro package, so it's definitely unpatched."** False. The distro may have backported the patch into an older package revision.

**"Every `openssl 1.x` across every distribution shares the same CVE status."** False. Check exact distro release, source/binary package, build, advisory, and feature context.

**"Vendor `not_affected` means no evidence needs to be kept."** False. Retain affected scope/justification/subject/version and watch for updates.

**"Any VEX file stating `not_affected` can be trusted."** False. Verify signature/publisher, subject digest, and approved justification.

**"No package database in distroless means no OS CVEs."** False. Component files/binaries may still contain vulnerable code.

**"A final image `FROM scratch` uses no dependencies."** False. Copied binaries/libraries carry dependencies and build provenance.

**"Builder-only vulnerabilities never matter."** False. They can compromise CI/build artifacts even if absent from final runtime.

**"The builder was patched, so the app doesn't need rebuilding."** Not necessarily. If code/artifacts built on the old builder were affected, rebuild from trusted inputs.

**"One Pod has one image."** False. App, init, restartable sidecars, and ephemeral debug containers have distinct identities.

**"A signed OCI index means all platform manifests are fixed."** False. Signing verifies artifact trust; patch status can vary between amd64 and arm64.

**"Checking the image on an amd64 node covers arm64."** False. Verify platform-specific manifest package versions and scanner coverage.

**"`imageID` in Kubernetes status is always the index digest."** False. CRI may report a manifest/config/local ID depending on implementation.

**"Restarting a container pulls the new base tag."** False. Container image reference/pull policy governs pulls; the base inside the built app does not update itself.

**"Running `docker pull base:stable` patches Kubernetes production."** False. You must rebuild the final app image and roll out the release.

**"Running `apt upgrade` inside a live Pod is a durable patch."** False. Containers are ephemeral; registry images and other Pod replicas remain unpatched.

**"Only distro CVEs matter."** False. Language runtimes, app dependencies, CI builders, and runtime tools have their own advisories.

**"A CVE in a package definitely means an exploit occurred."** False. Check reachability/observability/incident evidence.

**"CVSS Critical automatically means delete all Pods."** False. IR determines containment based on exploit evidence, data impact, continuity, and evidence preservation.

**"CISA KEV lists all dangerous vulnerabilities."** False. It lists known exploited CVEs, not all risks.

**"High EPSS means the workload was exploited."** False. EPSS is a predictive model, not a forensic observation.

**"No vendor fix yet means turn off the scanner to pass CI."** False. Mitigations, exceptions, and risk owners must remain transparent.

**"An EOL image is fine if the app runs smoothly."** False. Lack of security support creates long-term risk and requires migration.

**"One scanner suppression can apply cluster-wide."** Not without exact artifact scope, vendor status, risk approval, and expiry.

**"Helm/GitOps updated the image, so every Pod changed."** False. Old replicas, CronJobs, and canary/managed revisions may remain.

**"A completed Job doesn't need CVE review."** False. The Job may have written data or processed untrusted inputs before exiting.

**"Patch acceptance only requires the API returning 200."** False. Functional checks do not prove `imageID` or vulnerability status.

**"No runtime alerts means the image is clean."** False. Detection coverage and package remediation are different layers.

**"Cloud-managed base registry means the cloud patches customer app images."** Not by default. Shared responsibility depends on the service; customers usually must rebuild/redeploy.

## 38. Self-check questions and answers

1. **Why track both the image publisher and the distro vendor?**  
   The publisher produces/updates artifacts and tags; the distro confirms package CVEs/fixed builds per release.
2. **How does an advisory ID like USN differ from a CVE?**  
   USN is a vendor notice linking products/packages/fixes; CVE identifies the vulnerability itself.
3. **Which ecosystem uses DSA and DLA?**  
   Debian security advisories and Debian LTS advisories within their support windows.
4. **What is RHSA used for?**  
   Verifying Red Hat security errata/fixes per RHEL/product/package stream.
5. **What does Alpine SecDB help reconcile?**  
   Package/advisory status per Alpine release branch and version.
6. **Which vendor corresponds to ALAS?**  
   Amazon Linux, distinguishing release/generation.
7. **Why not use NVD as the sole fixed-version truth?**  
   Distro backports and release-specific package builds can differ from upstream versions.
8. **What is a backport patch?**  
   Applying a security fix to a stable package version without upgrading to a newer upstream major/minor release.
9. **Why do RPM NEVRA/epoch matter?**  
   Version/fixed build ordering cannot be compared as plain strings.
10. **When should `under investigation` be recorded?**  
    When the vendor has not concluded affected/fix status; keep UNKNOWN and follow up.
11. **Why isn't pinning a base digest sufficient for long-term security?**  
    An immutable digest does not automatically receive new security fixes.
12. **Do SBOMs completely cover static binaries?**  
    Not by default; depends on tooling/build metadata and file analysis.
13. **What does provenance help locate during a base image CVE?**  
    Which final image digests were built from that base digest, along with builder/source and materials.
14. **Does VEX `not_affected` require a signer/evidence?**  
    Yes, along with artifact subject and scoped justification.
15. **What can a CVE in a builder-only tool impact?**  
    Build integrity/supply chain, even if the tool is absent from the runtime image.
16. **Why check Python/Node/Go advisories in addition to distro advisories?**  
    Language runtimes and dependencies have independent CVE/fix sources.
17. **What is the purpose of an OCI image index?**  
    Listing manifests across multiple platforms/architectures.
18. **Does a runtime `imageID` differing from the index digest prove compromise?**  
    No. It may be a per-platform manifest/config; verify the mapping.
19. **If a release index has amd64 fixed and arm64 unknown, can it close fleet-wide?**  
    No; keep status as PARTIAL/UNKNOWN.
20. **Why doesn't `docker image inspect` verify fixed packages?**  
    It provides image metadata, not a full SBOM/advisory match.
21. **Why not compare package versions as strings?**  
    Debian/RPM/APK each have specific semantic ordering, epochs, and revisions.
22. **How is CISA KEV used in patch prioritization?**  
    As a signal of known exploitation, verifying source/date/context.
23. **Is EPSS proof that a workload was exploited?**  
    No; it is a probability model for exploitation.
24. **What must be confirmed before rebuilding?**  
    Vendor fixed build/distro/branch, base publisher/digest, test scope, rollback, and owner.
25. **What artifact evidence is needed after rebuilding?**  
    New digest, SBOM, scanner results, provenance, signature/attestation, and compatibility tests.
26. **Why pin the final app digest rather than just updating the base tag?**  
    Pods deploy the final app image; changing a base tag does not alter built artifacts.
27. **How do you verify which image a Pod is actually running?**  
    Read per-container status `imageID` alongside Pod UID/node/time; resolve digest type.
28. **Do CronJob templates affect patch closure?**  
    Yes; future Jobs may run the old digest even if current Pods are clean.
29. **What does traffic still hitting an old canary/managed revision mean?**  
    The vulnerable workload may still be reachable; patching is incomplete.
30. **What distinguishes scanner PASS from production PATCHED?**  
    Artifact scanning is one gate; production requires verified rollout/runtime `imageID`/traffic.
31. **What if the vendor has not released a fix yet?**  
    Mitigate, track advisories, escalate, plan migration, and apply short-lived risk exceptions.
32. **Can an EOL base be accepted indefinitely because the app runs fine?**  
    No; support migration or time-bound risk acceptance is required.
33. **Which fields must an exception attach?**  
    Exact digest/service, distro/release, advisory, justification, owner, expiry, and reopen triggers.
34. **Which events must reopen an exception?**  
    Vendor fix, new KEV/exploit, config/exposure change, expiry, or new artifact.
35. **When can a finding be closed?**  
    When vendor/package status and the new artifact are verified, relevant active/historical scope is read back, and the risk decision is approved.

## 39. Official references and how to use them

The resources below are **product/version lookup endpoints**, not live status for any synthetic CVE in this lesson. In production, always consult current official vendor notices rather than relying on synthetic example versions/statuses.

### 39.1. Linux distributions and image publishers

- [Debian Security](https://www.debian.org/security/) — Debian Security Advisories and security announcements.
- [Debian Security Tracker](https://security-tracker.debian.org/tracker/) — CVEs, Debian release/source package/fix tracking.
- [Ubuntu Security Notices](https://ubuntu.com/security/notices) — Ubuntu USNs and supported series.
- [Ubuntu CVE Tracker](https://ubuntu.com/security/cves) — Package/release/CVE status.
- [Red Hat Security Updates](https://access.redhat.com/security/security-updates/) — RHSA/errata and product support.
- [Red Hat CVE Database](https://access.redhat.com/security/cve/) — CVE and product-specific status.
- [Alpine SecDB](https://secdb.alpinelinux.org/) — Alpine branch security database.
- [Amazon Linux Security Center](https://alas.aws.amazon.com/) — ALAS notices across Amazon Linux generations.
- [SUSE Security](https://www.suse.com/support/security/) — Product/security update resources.
- [Docker Official Images](https://github.com/docker-library/official-images) — Official Image definitions, variants, maintainers.
- [Google Distroless Project](https://github.com/GoogleContainerTools/distroless) — Minimal runtime images and build/release notes.
- [Chainguard Academy](https://edu.chainguard.dev/) — Wolfi/Chainguard image security and SBOM background; verify feeds/products per vendor support.

### 39.2. CVE/advisories, threat intelligence, and SBOM/VEX

- [OSV](https://osv.dev/) — Package ecosystem vulnerability records.
- [GitHub Advisory Database](https://github.com/advisories) — GHSA and ecosystem findings.
- [NVD Vulnerabilities](https://nvd.nist.gov/vuln) — Vulnerability enrichment/CVSS context.
- [CISA Known Exploited Vulnerabilities](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — Known-exploited CVEs.
- [FIRST EPSS](https://www.first.org/epss/) — Exploit Prediction Scoring System.
- [SPDX](https://spdx.dev/) — SBOM/package identity standards.
- [CycloneDX](https://cyclonedx.org/) — SBOM formats/component metadata.
- [OpenVEX](https://openvex.dev/) — VEX concepts and status model.
- [SLSA Framework](https://slsa.dev/) — Supply-chain assurance and provenance.
- [Sigstore](https://docs.sigstore.dev/) — Artifact signatures and attestation verification.

### 39.3. OCI, Docker, Kubernetes, and operations

- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Image index, manifest, config/layer digests.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — Registry content-addressed APIs.
- [Docker Build Best Practices](https://docs.docker.com/build/building/best-practices/) — Controlled rebuilds, image layering, base maintenance.
- [Docker Image Inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — Local image metadata.
- [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/) — Tags, digests, pull policies.
- [Kubernetes Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Container `imageID`/status and lifetimes.
- [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — ReplicaSet/rollout behavior.
- [Kubernetes CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) — Future batch workload templates.
- [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Least-privilege inventory agents.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.
- [NIST SP 800-61](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — Incident response lifecycle.

**Quick correlation rule:** distro package fixes use official vendor advisories + exact package builds; risk triage uses KEV/EPSS/context; artifact identity uses SBOM/provenance/OCI digests; production closure uses workload `imageID`/revision readback. Never substitute one source for another.

## 40. Capstone exercise and conclusion

### 40.1. Final exercise

Select a simulated service whose image derives from Debian/Ubuntu/Alpine/RHEL/UBI/Amazon Linux or another base. Using lesson data or a read-only authorized lab namespace, compile a record:

```text
Service/team/on-call: ...
Base image publisher/repo/reference/digest: ...
OS ID/release/support/channel: ...
Language runtime and dependencies: ...
Advisory source, ID, published/modified/fetched UTC: ...
CVE(s) and package source/binary names: ...
Installed package build and architecture: ...
Vendor affected/fixed/not affected justification: ...
Scanner DB/version and matching confidence: ...
SBOM/VEX/provenance evidence refs: ...
KEV/EPSS/exposure/privileges/data impact: ...
Affected final image digests and dependency graph: ...
Active/historical Pod/task/revision imageIDs: ...
Patch/mitigation/exception decision and owner: ...
Approved new base and app digest: ...
CI builder/source/signer/scan policy verdict: ...
Smoke/integration/security tests and canary: ...
Old Jobs/traffic/sidecars checked: ...
Post-deploy per-container imageID and platform readback: ...
Unknowns, expiry, next action and deadline: ...
Closure: PATCHED_VERIFIED / MITIGATED / EXCEPTION / PARTIAL / UNKNOWN
```

### 40.2. Evaluation criteria

1. **Right source:** advisory matches exact vendor, distribution release/branch/channel; `published` and `modified` tracked.
2. **Right version:** avoids naive upstream string comparisons when vendors backport; uses distro-specific comparators.
3. **Right artifact:** parent/base digest and final digest have provenance; SBOM meets coverage.
4. **Right architecture:** distinguishes indexes and manifests; never attributes amd64 fixes to arm64 without evidence.
5. **Right risk:** severity/KEV/EPSS/exposure/privileges/data impact evaluated independently without assuming exploitation.
6. **Right workflow:** new image rebuilt/tested/scanned/signed rather than editing running containers or merely retagging.
7. **Right runtime:** proof that all active app/init/sidecar/Jobs/revisions adopted the patched artifact within closure scope.
8. **Right exceptions:** no-fix/EOL/unknown cases carry risk owner, compensating controls, expiry, and re-evaluation.
9. **Safety:** no suspect images executed, no root/`cluster-admin` granted, no production/registry altered during labs.
10. **Right evidence:** raw data preserved with ACLs/retention; zero secrets inside reports.

### 40.3. Core conclusion

Base image maintenance is not merely "checking for a new tag" or "running a one-off CVE scan." It is a **continuous, auditable cycle**:

**Vendor publishes notice → understand product/package release and backports → reconcile SBOM/base lineage → assess real risk → rebuild image from trusted source → scan/sign/test → canary deploy → verify runtime `imageID` across all related workloads → retain evidence and keep monitoring.**

**Remember:** *A security advisory only states the vendor identified a condition; a new base digest only states an artifact was produced; only when the **final image and every actual container runs the verified build** within scope can you declare remediation complete.* For anything unproven, mark **UNKNOWN/PARTIAL** with an owner and next action—never turn missing data into a PASS.

# Triaging Impact by Package, Version, and Practical Exploitability

Image vulnerability scan results often list numerous findings with CVSS scores, package names, and affected versions. If operations teams sort solely by CVSS score or finding count, they risk missing an actively exploited flaw on a public-facing service while wasting effort on a package absent from runtime or already patched via a distribution backport. Proper prioritization requires verifying the exact package and version, checking publisher advisories, evaluating exploitability and application reachability, and weighing workload criticality alongside remediation feasibility.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on interpreting and triaging security findings in images by package, version, and practical exploitability to establish an evidence-based remediation order.

## 1. Why Can't We Rely Solely on CVSS Scores?

A scanner can report dozens or hundreds of vulnerabilities in a single image. CVSS describes the technical severity of a vulnerability across attributes such as attack vector, attack complexity, privileges required, user interaction, and impact on confidentiality, integrity, and availability.

However, a CVSS Base Score does not fully answer operational questions:

- Is the affected package actually present in the final image?
- Does the running version fall within the affected range per the exact distribution's advisory?
- Did the distribution backport the patch while retaining an older upstream version number?
- Does the application actually invoke the vulnerable component?
- Can the exploit path be reached from the network or untrusted input?
- Is the image deployed in production, testing, or used only during builds?
- Does the container hold elevated privileges, host mounts, secrets, or sensitive data?
- Is there a public exploit, active exploitation evidence, or an available patch?

A CVSS 9.8 finding in a build-only library absent from the runtime image can be less urgent than a lower-CVSS vulnerability that is actively exploited, resides in an Internet-facing service, and has a reachable call path to the vulnerable function.

CVSS remains an important input. It must be combined with exploitation intelligence, deployment context, and remediation feasibility.

## 2. Distinguishing Concepts Used for Evaluation

| Concept | Question Answered | Example |
|---|---|---|
| Vulnerability severity | How severe could the impact be under a technical model? | CVSS 9.8 |
| Exploit likelihood | How likely is the flaw to be exploited in the wild? | High EPSS, public exploit |
| Known exploitation | Is there evidence the flaw is actively exploited in the wild? | Listed in CISA KEV |
| Applicability | Are the package and version in the image actually affected? | Version falls within vendor advisory range |
| Reachability | Can data or execution flow reach the vulnerable code? | Public endpoint invokes flawed parser |
| Exposure | Where and across which boundaries can the workload be accessed? | Public API, internal service, offline job |
| Business impact | If exploited, which assets and operations are affected? | Customer data, payments, production |
| Remediation feasibility | Is a patch or viable mitigation available? | New image build with fixed package |

Do not equate **severity** with **priority**. Severity describes the technical gravity of a flaw; priority is the order an organization must address findings based on risk to a specific environment.

## 3. Identifying the Exact Package Inside an Image

Before evaluating a vulnerability, accurately identify the component detected by the scanner. Package naming varies across ecosystems:

- Debian/Ubuntu use `.deb` packages, package names, and distributor revisions.
- Alpine uses `apk` packages, typically with distinct release suffixes.
- Fedora/RHEL and RPM systems use epoch, version, release, and architecture.
- Java uses Maven coordinates or Gradle modules.
- Node.js uses package names, lockfile versions, and dependency trees.
- Python uses distribution names and versions from package metadata.
- Go uses module paths and versions, sometimes statically compiled into binaries.

Do not record only a display name like `openssl` or `libxml2`. Each finding should map to a package identity clear enough to cross-reference advisories:

- Package name.
- Ecosystem/package manager.
- Detected version.
- Distribution version or release.
- Architecture if advisories distinguish by architecture.
- Package source or repository.
- Layer/image digest containing the package.
- PURL (Package URL) or equivalent identifier if supplied by the scanner.

PURLs distinguish packages sharing the same name across different ecosystems. For instance, an OS `curl` package and a similarly named package in a language registry are not necessarily the same component.

## 4. Reading Affected Version Ranges

Advisories typically specify affected versions using one or more conditions:

- Versions earlier than a fixed release.
- An inclusive/exclusive version range.
- Separately maintained branches.
- A specific operating system package release.
- A defined set of architectures or package variants.

Illustrative example:

~~~text
Component: lib-example
Upstream affected: 2.4.0 up to before 2.4.7
Upstream fixed: 2.4.7
~~~

If the image has `2.4.5`, that version likely falls in the affected range. If the image has `2.4.8`, according to this upstream info it may already be fixed. Still, final conclusions require checking the distributor's advisory and how patches were packaged.

Never use simple string comparisons to compare versions. Version comparison has ecosystem-specific rules for epochs, prereleases, revisions, and release suffixes. Use the ecosystem's package manager or version-comparison library.

## 5. Upstream Version vs. Distributor Version

Linux distributions often backport security patches into maintained package branches without bumping to the latest upstream version.

Illustrative example:

~~~text
Upstream version: 1.2.3
Vendor package:   1.2.3-4ubuntu0.5
Advisory:         CVE patch backported in revision 4ubuntu0.5
~~~

A scanner comparing only `1.2.3` against upstream releases may flag a vulnerability even though the vendor package already includes the patch. Conversely, some packages with newer-looking versions may still carry an affected patch set or configuration.

When an image uses packages from Debian, Ubuntu, Alpine, RHEL, or another distributor:

1. Identify the exact distribution and release.
2. Retrieve the full package version, release, and epoch.
3. Cross-check the distribution's official security advisory.
4. Verify the package revision containing the fix.
5. Record the verification source and finding status.

Never mark a false positive merely because the upstream version looks old. Likewise, never assume a package is safe just because its version number looks higher if an advisory notes branch or variant exceptions.

## 6. Inspecting Actual Packages Inside an Image

You can use package managers inside an image or offline image analysis tools.

On Debian/Ubuntu:

~~~bash
dpkg-query -W
~~~

On Alpine:

~~~bash
apk info -v
~~~

On RPM-based systems:

~~~bash
rpm -qa --qf '%{NAME}\t%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n'
~~~

These commands require an environment holding the corresponding package database. Distroless or minimal images may lack shells and package managers; in those cases, use scanners or SBOM generators that inspect image filesystems and metadata directly.

Example generating an SBOM with Syft:

~~~bash
syft example/api:1.0 -o cyclonedx-json > sbom.cdx.json
~~~

Example scanning vulnerabilities with Trivy:

~~~bash
trivy image --scanners vuln example/api:1.0
~~~

Or with Grype:

~~~bash
grype example/api:1.0
~~~

Field names, ecosystem coverage, and detection methods depend on tool versions and vulnerability database feeds. An SBOM inventories detected components; it does not prove a package is safe or exploitable.

## 7. Cross-Checking Scanner Results Against Publisher Advisories

Scanners combine package metadata with vulnerability databases. Results can be inaccurate or incomplete due to:

- Misidentifying the distribution/release.
- Misinterpreting revisions or backports.
- SBOMs missing packages embedded inside binaries.
- Dependencies vendored into source or binaries.
- Stripped package metadata.
- Stale vulnerability databases or updated advisories.
- Inaccurate CPE/PURL mappings.

Cross-checking workflow:

1. Record the original finding: CVE/GHSA, package, version, image digest, and scanner.
2. Open the official upstream or vendor advisory.
3. Confirm affected/fixed ranges and applicability conditions.
4. Check whether the fix was backported.
5. Verify against the SBOM and package metadata of the exact image digest.
6. Record the conclusion: affected, fixed, not affected, under investigation, or equivalent VEX status.

If evidence is insufficient, leave the status undetermined and continue investigating. Never close a finding simply because a scanner failed to reproduce it on one run.

## 8. CVSS: Technical Severity

CVSS (Common Vulnerability Scoring System) provides scores and vectors describing vulnerability characteristics. In common CVSS versions, Base scores typically map to severity tiers:

| CVSS Base Score | Severity Level |
|---:|---|
| 0.0 | None |
| 0.1–3.9 | Low |
| 4.0–6.9 | Medium |
| 7.0–8.9 | High |
| 9.0–10.0 | Critical |

Always record both the CVSS version and vector string. Never mix CVSS v3.1 and v4.0 scores as if computed under the same methodology. CVSS v4 uses different metric groups and scoring interpretation than v3.1.

CVSS Base describes generic vulnerability attributes without knowing whether your system enables the vulnerable feature or exposes sensitive data. Environmental and Threat metrics can refine contextual assessment when sufficient data exists.

## 9. EPSS: Real-World Exploitation Probability

EPSS (Exploit Prediction Scoring System) estimates the probability that a CVE will be exploited in the wild over the next forecast window, usually interpreted over a 30-day period. An EPSS score is a probability, not an impact measure.

Example:

| EPSS | Interpretation |
|---:|---|
| 0.02 | Model estimates lower exploitation probability than high-scoring CVEs |
| 0.45 | Notable predicted probability; evaluate alongside exposure |
| 0.90 | Very high predicted probability; investigate and prioritize quickly |

These numbers merely illustrate how to interpret probabilities, not universal action thresholds. EPSS scores evolve over time as new data arrives. Record the retrieval date so decisions remain explainable.

A high EPSS does not prove a specific workload is under attack. A low EPSS does not guarantee zero risk, especially for brand-new flaws with sparse data or narrowly targeted exploits.

## 10. KEV and Evidence of Known Exploitation

The CISA Known Exploited Vulnerabilities (KEV) catalog lists vulnerabilities with evidence of active exploitation in the wild per CISA criteria. Appearance in KEV is a strong signal to escalate remediation priority.

When checking KEV, note:

- Whether the CVE is in the catalog.
- Date added.
- Due date or recommended actions if applicable to the organization.
- Notes on exploitation behavior and mitigations.
- Whether your systems hold the matching package and vulnerable conditions.

KEV does not mean every instance of a package is exploitable. Applicability, version, configuration, and exposure still require verification. Still, a CVE with real-world exploitation evidence generally warrants higher priority than findings lacking similar signals.

## 11. Public Exploits and Exploit Maturity

Alongside EPSS and KEV, evaluate exploit status:

- No known public exploit.
- Technical write-up or proof of concept (PoC) exists.
- PoC runs under restricted conditions.
- Exploit is integrated into common tooling.
- Reports exist of active exploitation or attack campaigns.
- Signs exist of exploitation targeting your specific organization/sector.

Not every PoC works across every version, architecture, or configuration. A PoC might require local privileges, a rare race condition, or a disabled module. Document exploit prerequisites rather than slapping on an "exploit available" label.

Never download and run untrusted exploits directly against production to verify. Prefer advisories, sandboxes, and isolated test environments.

## 12. Applicability: Is the Package Actually Affected?

A finding warrants treatment as an active vulnerability only when the component inside the artifact truly falls under affected conditions.

Verify:

1. Is the package inside the deployed image digest?
2. Does it match the right ecosystem and publisher?
3. Does the version/release lie inside the affected range?
4. Does the advisory apply to that distribution and architecture?
5. Did the vendor backport a fix to the package?
6. Does the flaw depend on compile options, modules, or feature flags?
7. Does the finding belong only to a build stage stripped from the final image?

For example, a multi-stage build might use compilers and build tools in an initial stage while copying only the binary into the runtime image. Findings in the build stage must be categorized according to organizational artifact policy; do not present them as packages running in production if absent from the final image.

Nevertheless, build environments carry their own risk: a compromised toolchain can output a malicious artifact. Separate runtime image risk from build pipeline risk rather than ignoring the build stage completely.

## 13. Reachability: Can the Vulnerable Code Be Called?

Reachability analysis investigates whether an application has an execution path to the vulnerable package, function, or code block.

Examples:

- A parser library has a flaw, yet the application never calls that parser.
- A dependency is installed, yet used exclusively in tests.
- A plugin module is packaged, yet disabled.
- A public endpoint accepts user-uploaded files and passes data directly to the vulnerable parser.

The last case exhibits a clear reachable path and generally demands high priority.

Reachability can be evaluated at multiple levels:

| Level | Evidence |
|---|---|
| Package presence | Package appears in SBOM or filesystem |
| Dependency path | Package resides in the application's dependency tree |
| Code path | Vulnerable function or module can be invoked |
| Input reachability | Untrusted data can flow to that code segment |
| Runtime observation | Telemetry or traces record the execution flow |

Finding no call path does not guarantee exploitation is impossible. Reflection, dynamic loading, plugins, native libraries, code generation, and runtime configurations can hide call paths from static analysis.

## 14. Exposure: Can Attackers Reach the Workload?

Code reachability must be paired with service exposure:

- Internet-facing: endpoints directly reachable from the Internet.
- Internal network: reachable only from internal networks or authorized services.
- Restricted management plane: accessible only to administrators or control systems.
- Offline batch: receives no direct network requests, yet may process untrusted files or messages.
- Build-only: component exists strictly in the build environment.

An offline workload still carries risk if it processes archives, uploaded files, artifacts, or messages from untrusted sources. Never label something unexploitable simply because no network port is open.

Check:

- Published ports and interfaces.
- Ingress, gateways, reverse proxies, and firewalls.
- Network policies or segmentation.
- Input data sources.
- Service-to-service authorization.
- Access to metadata services or control planes.

## 15. Impact: What Happens If Exploited?

Impact evaluation must cover both technical and business dimensions:

- **Confidentiality:** leaks of secrets, customer data, tokens, or internal info.
- **Integrity:** tampering with data, artifacts, configurations, or processing outputs.
- **Availability:** service outages, resource exhaustion, or cascading failures.
- **Privilege escalation:** gaining higher rights inside the container, onto the host, or into other workloads.
- **Lateral movement:** using a compromised service as a pivot to other systems.
- **Supply-chain impact:** injecting malicious code into images, dependencies, or released artifacts.

Impact severity depends on container privileges and attached resources:

- A container running non-root, read-only, with no host mounts has a different blast radius than a privileged container.
- A container with the Docker socket, writable host paths, or production secrets can magnify consequences.
- Workloads handling sensitive data may require high priority even if strictly internal.

## 16. Context of the Deployed Image and Container

Each finding must bind to the exact artifact:

- Image name and tag.
- Immutable image digest.
- Registry/repository.
- Build timestamp and source revision.
- Base image and base image digest.
- SBOM for the exact digest.
- Deployment environment and workloads using the image.
- Number of running instances/replicas.

Tags like `latest` or `1.0` can be moved to a different digest. Yesterday's scan of a tag may not describe today's running image. Use digests to match scanned artifacts with deployed artifacts.

If one image digest runs across multiple environments, patching it may require updating multiple workloads. Document every deployment using that digest before closing the finding.

## 17. Combining Signals to Determine Priority

No single numeric formula fits every organization. A qualitative matrix can be used:

| Signal | Effect on Priority |
|---|---|
| CVSS Critical/High | Increases baseline technical severity |
| Listed in KEV or real-world exploitation evidence | Strongly increases urgency |
| High EPSS or mature exploit | Increases likelihood of exploitation |
| Package/version confirmed affected | Confirms finding applicability |
| Untrusted input reaches vulnerable code path | Increases exploitability |
| Internet-facing service | Increases exposure |
| Privileged container, host mounts, or critical secrets | Increases impact |
| Production workload or critical data | Increases business impact |
| No patch available with viable mitigation | May require immediate containment |
| Vendor-backported fix or confirmed not affected | Lowers/closes finding with evidence |
| Package confined to build stage, absent from runtime | Adjusts scope and remediation owner |

Remediation ordering must be explainable. Example rubric:

1. **Critical / Immediate:** confirmed affected vulnerability, actively exploited or credible exploit, realistic reachable path, and high impact.
2. **High:** severe vulnerability, affected package, production workload with exposure or critical data, even without active exploitation evidence yet.
3. **Medium:** constrained exploitation conditions, lower exposure, or effective compensating controls.
4. **Low / Monitor:** package unreachable per current evidence, limited to build/test, or minimal impact; still monitor config changes and advisories.
5. **Not applicable / Remediated:** evidence confirms not affected, backport applied, or artifact updated; store rationale and verification timestamp.

Rubrics must be tuned to organizational SLAs, industry regulations, compliance mandates, and risk appetite.

## 18. Example Comparing Two Findings

Suppose there are two findings:

| Attribute | Finding A | Finding B |
|---|---|---|
| CVSS | 9.8 Critical | 8.1 High |
| EPSS | 0.03 | 0.82 |
| KEV | No | Yes |
| Package | Build-tool library | Runtime API parser |
| Version | Possibly affected, needs vendor check | Confirmed affected |
| Reachability | Absent from final runtime image | File-upload endpoint calls parser |
| Exposure | Restricted build environment | Internet-facing API |
| Impact | Depends on build pipeline compromise | Potential read/write of production data |

Finding A has a higher CVSS score yet may be absent from the deployed runtime image. Finding B has a lower CVSS score yet has active exploitation evidence, an affected package, a reachable code path, and a public endpoint. Finding B typically takes higher priority.

That does not mean ignoring Finding A. If a build pipeline holds signing and publishing rights, a build-tool vulnerability can still threaten the supply chain. Categorize build and runtime risks separately.

## 19. Backport and False Positive Example

Suppose a scanner reports:

~~~text
CVE-20XX-12345
Package: libfoo
Detected version: 2.1.4-3vendor2
Scanner conclusion: affected
~~~

The vendor's advisory states the fix was backported in revision `2.1.4-3vendor2`. If the image actually uses that exact packaged build and the advisory applies to the corresponding distribution/release, the finding can be marked `not affected` or `fixed` per internal VEX procedures.

Verification steps:

1. Identify distribution and release from the image.
2. Confirm full package name, architecture, and version.
3. Consult the official advisory.
4. Confirm the revision includes the fix.
5. Check the SBOM or package database of the exact image digest.
6. Record the advisory link, verification date, and verifier.

Never use verification from one distribution to close a finding for another distribution simply because the package name and upstream version match.

## 20. VEX and Impact Status

VEX (Vulnerability Exploitability eXchange) provides a structured way to express a product's impact status for a vulnerability.

Common statuses:

- **Affected:** the product/package is affected.
- **Not affected:** evidence confirms the product is not affected.
- **Fixed:** the product contains the fix.
- **Under investigation:** insufficient data to conclude.

Additional justifications can note:

- Vulnerable code is not invoked.
- Vulnerable component is not built or absent from the artifact.
- Configuration disables the affected feature.
- Fix was backported.
- Mitigations render the exploit path infeasible within the defined scope.

VEX must not be used as a blanket waiver label. Each statement needs explicit product scope, version/digest, CVE, justification, evidence source, and review timestamp. When the image or configuration changes, conclusions may need re-evaluation.

## 21. Assessing Remediation Feasibility

Priority depends not only on risk, but also on actionable remediation paths:

- Is a fixed package version already in the repository?
- Does the base image have a newly patched release?
- Is a major version bump or library replacement required?
- Does the patch alter APIs/ABIs or application behavior?
- Can the image be rebuilt right away or must it wait for a release window?
- Can the vulnerable feature be temporarily disabled?
- Can endpoints be blocked, inputs restricted, or privileges tightened for containment?
- Is a rollback plan needed in case the patch introduces regressions?

If no patch exists yet, establish mitigations with an owner and review deadline. Never treat a workaround as `fixed`. When the vendor releases a patch, update the image, deploy, and verify the new digest.

## 22. Workflow for Triaging Scanner Findings

A practical workflow:

1. Scan the exact image digest built or staged for deployment.
2. Export the SBOM and finding list.
3. Normalize package identity, ecosystem, version, release, and CVE.
4. Deduplicate findings by package/CVE/artifact while preserving links to affected images.
5. Cross-check affected ranges and vendor advisories.
6. Verify backports, patch status, and configuration conditions.
7. Look up CVSS, EPSS, KEV, and exploit maturity.
8. Evaluate reachability, exposure, privileges, and business impact.
9. Identify patches or mitigations.
10. Assign priority, owner, SLA, and evidence.
11. Rebuild the image, rescan, and verify the new digest.
12. Confirm all deployments have transitioned to the fixed digest.

Never scan only development tags. Scan the artifact matching the exact image digest pushed to the registry and deployed.

## 23. Example Auditable Finding Record

A useful record should include:

| Field | Example Value |
|---|---|
| CVE | `CVE-20XX-12345` |
| Package | `pkg:deb/debian/libfoo@2.1.4-3` |
| Image | `registry.example/app/api@sha256:...` |
| CVSS | `8.1 High`, CVSS version and vector |
| EPSS | Score and retrieval date |
| KEV | Yes/No, check date |
| Applicability | Affected / fixed / not affected / under investigation |
| Reachability | Relevant endpoint or call path |
| Exposure | Public / internal / restricted / offline |
| Impact | Data, services, and privileges potentially affected |
| Remediation | Fixed package version or base image |
| Priority | Immediate / High / Medium / Low |
| Owner | Accountable team |
| SLA | Policy deadline |
| Evidence | Vendor advisory, SBOM, scan report, VEX, and verification date |

Never store fabricated data as real verification evidence. The example above merely illustrates record structure; digests, CVEs, and scores must come from actual findings.

## 24. Setting Priority-Based SLAs

SLAs must be defined by the organization based on operational capacity and risk tolerance. Illustrative example:

| Priority | Response Target | Illustrative Resolution Target |
|---|---:|---:|
| Immediate | Within hours | Mitigate/patch within 24–72 hours |
| High | Within 1 business day | Within 7 days |
| Medium | Within 5 business days | Within 30 days |
| Low | Per review cycle | Within 90 days or maintenance cycle |

These timelines are not universal mandatory standards. Organizations must tailor them to legal mandates, customer SLAs, security policies, release velocity, and exposure levels.

Vulnerabilities with active exploitation evidence or KEV inclusion may require dedicated expedited timelines, even when their CVSS score is below Critical.

## 25. From Finding to Patched Image

When a package needs upgrading:

1. Update the base image or dependency manifest/lockfile.
2. Rebuild the image from trusted sources.
3. Generate a new SBOM.
4. Rescan the exact new digest.
5. Confirm the CVE is gone or its status changed with valid evidence.
6. Run functional and compatibility tests.
7. Sign/attest the artifact per organizational process if applicable.
8. Deploy the new digest.
9. Confirm production workloads are running the fixed digest.
10. Close the finding with build, scan, and deployment evidence.

Never close a finding solely because a tag was updated. A tag may point to a new image in the registry while running containers still execute the old digest.

## 26. Common Mistakes in Impact Triage

| Mistake | Consequence | Fix |
|---|---|---|
| Sorting strictly by CVSS | Ignores real exploitation and exposure | Combine EPSS, KEV, reachability, and impact |
| Comparing versions as strings | Wrong affected/fixed conclusions | Use ecosystem/vendor version semantics |
| Ignoring backports | Labels patched packages as vulnerable | Consult advisories for the exact distribution/release |
| Blindly trusting scanners | Misses false positives or false negatives | Cross-check SBOMs, advisories, and package metadata |
| Treating package presence as reachability | Misprioritizes unused dependencies | Analyze dependencies and call paths |
| Treating "unreachable" as zero risk | Misses dynamic loading or hidden input paths | Document evidence limits and re-evaluate on changes |
| Ignoring the build stage | Leaves toolchain/build pipeline risks unmanaged | Separate build and runtime artifact triage |
| Scanning tags instead of digests | Scan report mismatches running image | Bind findings to immutable digests |
| Closing findings on local rebuild | Production may still run old digest | Track deployments and verify runtime digests |
| Treating mitigations as patches | Risk mistaken for fully fixed | Track mitigation status separately with review dates |

## 27. Triage and Prioritization Checklist

Before closing or assigning priority to a finding, verify:

- Image digest and deployment environments are identified.
- Package, ecosystem, version, release, and architecture are identified.
- Affected range from the appropriate advisory is cross-checked.
- Vendor backports and package revisions are checked.
- Confirmed whether the package is in the final image or only the build stage.
- CVSS version, score, and vector are recorded.
- EPSS checked with retrieval date recorded.
- KEV and exploit availability checked.
- Code reachability and untrusted input paths evaluated.
- Exposure, privileges, secrets, and affected assets evaluated.
- Fixed version or mitigation identified.
- Owner, priority, SLA, and evidence assigned.
- When remediating, rebuilt, rescanned, and verified deployment uses the new digest.
- Any `not affected`/false positive conclusion has justification and verification sources.

## Conclusion

Impact triage for image vulnerabilities starts with accurate package and version identification, followed by cross-checking the exact distributor's advisory for affected ranges and backports. CVSS conveys technical severity; EPSS, KEV, and exploit status signal exploitation likelihood; reachability, exposure, container privileges, and business impact reveal risk in the live environment. Binding findings to image digests, SBOMs, evidence, owners, and SLAs enables operations teams to prioritize defensibly, patch the right artifacts, and verify production workloads run the fixed build.

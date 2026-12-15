# Package integrity — Specifying Software Package Integrity Requirements

## 1. Objectives and scope

Applications commonly use libraries, plugins, build tools, and various components downloaded from external sources. If a component's contents are altered along the distribution path, in a repository, or in a cache, the system may execute code different from what was reviewed and approved.

Package integrity is the ability to verify that package contents in use match approved contents under a defined trust policy. This requirement must answer both questions: “Are the bytes right?” and “On what basis do we trust those expected contents?”.

In the **Dependency and supply chain** chapter, this lesson focuses on translating package substitution risks into concrete, measurable, and verifiable security requirements. Requirements need to link to distribution architecture, source authentication, repository access controls, trust data, logging, testing, and recovery when the supply chain is compromised.

After this lesson, learners can:

- Distinguish digests, signatures, build provenance, dependency locks, and SBOMs.
- Define trust anchors for packages alongside relevant metadata.
- Specify pre-use verification, including plugins and transitive dependencies.
- Control repositories, caches, exceptions, and verification key lifecycles.
- Tie each requirement to risks, enforcement points, and evidence.

Examples use a Java project context, yet principles apply more broadly. Package names, schemas, and thresholds in this lesson are illustrative and require adjustment to real systems.

## 2. Integrity does not equate to absolute safety

### 2.1. Defining the exact object to protect

A package is not identified solely by name and version. In a specific distribution system, the object may need identification by:

- Namespace or group, package name, and version.
- Artifact type, classifier, variant, or platform.
- Permitted repository or provisioning source.
- Approved content digest.
- Metadata governing how the package is resolved and used.
- Publisher or builder identity if required by policy.

For example, two artifacts with the same version but different classifiers are not automatically interchangeable. A repository can also serve different contents under the same coordinates if immutability controls are absent.

### 2.2. Different evidence answers different questions

| Mechanism | What it helps prove | What it does not by itself prove |
| --- | --- | --- |
| Cryptographic digest | Observed contents match an expected value | That the expected value came from a trusted source |
| Digital signature | Content was signed by a subject corresponding to a verified key or identity | That the subject is authorized to publish this package, or the package lacks malware |
| Dependency lock | Dependency resolution outcome is fixed per tool mechanism | That all artifacts have valid contents or legitimate publishing sources |
| Provenance | Verifiable claims about an artifact's origin and creation process | That all inputs were good, build process uncompromised, or evidence fully complete |
| SBOM | Component inventory bound to a product if accurately generated and linked | That components passed integrity verification or lack vulnerabilities |
| TLS | Protects channel and authenticates peer per configured trust | That the repository, publishing account, or package at the other end is uncompromised |

A validly signed package can still contain vulnerabilities or malware introduced by the publisher itself. Conversely, a matching digest only proves content alignment with a reference point, not that the reference point was approved.

Integrity requirements must accompany vulnerability management, dependency evaluation, and build/runtime privilege limits, without claiming to replace those controls.

### 2.3. The “downloading package and checksum from the same place” trap

If an attacker alters both the package and the checksum file at the repository, fetching both files and comparing them can yield a complete match.

Therefore, expected digests must reside within a trust chain, such as an approved and protected manifest, or metadata authenticated via an independently established trust root.

Checksums downloaded beside artifacts can detect transmission errors or data corruption in certain scenarios. Do not assume they defeat compromise of the publishing source.

## 3. End-to-end threat model

Suppose a Java project uses internal libraries, public libraries, parents/BOMs, build plugins, and code generation tools. CI fetches components through a repository proxy, uses caches, and publishes artifacts to deployment environments.

Assets to protect include code executed in CI, pipeline credentials, released artifact contents, and traceability of which product used which packages.

| Threat | Impact | Requirement direction |
| --- | --- | --- |
| Artifact altered in repository | Build or runtime executes different code | Check contents against manifest or trusted evidence |
| Checksum metadata altered alongside artifact | Digest comparison still passes on forged content | Protect source of expected values |
| Internal namespace resolved from public source | Wrong package pulled due to dependency confusion | Bind namespaces to permitted repositories |
| Plugin or processor altered | Malware runs during build prior to app checks | Cover build-time executing components |
| Shared cache poisoned | Subsequent jobs use unapproved contents | Verify upon use and isolate write rights |
| Signing key stolen | Forged artifacts carry seemingly valid signatures | Identity, scope, revocation, and re-evaluation policies |
| Old valid package reintroduced | Disallowed component used again | Current approved version or digest policies |
| Auto-generating check metadata from untrusted fetch | Legitimizes altered contents | Independent onboarding and approval workflow |
| Package swapped after check yet before use | Checks right file yet executes another file | Protect verified objects and avoid TOCTOU gaps |

Models must also account for accidental errors: mis-synced mirrors, corrupted caches, or publishing processes accidentally overwriting artifacts can also cause content mismatches.

### 3.1. Scope must cover both build and runtime

Direct dependencies are only a subset. Control scope may cover:

- Transitive dependencies and variant-specific artifacts.
- Parents, BOMs, and metadata affecting resolution outcomes.
- Build plugins alongside plugin dependencies.
- Annotation processors and code generators.
- Build tool distributions and bootstrap mechanisms.
- Platform components or libraries packaged into final products.
- Dynamically loaded post-deployment components if the application supports them.

Do not call a build “dependency verified” if code-executing plugins are still fetched outside policy.

## 4. Establishing trust chains and package contracts

### 4.1. Trust roots must be deliberately established

Trust roots can include approved keys, publishing identities, verification policies, or manifests containing reviewed digests. Protect both their contents and the permissions to alter them.

> **PKG-TRUST-01:** The system must define trusted sources for digests, signatures, and package acceptance policies. Changes to trust roots or expanding permitted identities must be authenticated, authorized, approved commensurate with impact, and audited.

Do not automatically fetch keys from an unverified URL and treat all signatures by those keys as trustworthy. Similarly, a valid certificate in an identity system does not prove the identity holder is permitted to publish every namespace.

With short-lived certificate or pipeline identity models, policies may need to bind issuer, subject, repository, workflow, and publishing context. Do not check only an overly broad organization or domain name.

### 4.2. Manifests must bind identity to content

An approval record must show which artifact is allowed to have which digest, from which source, and under which decision.

Learning schema:

```yaml
approvalId: DEP-APPROVAL-042
component:
  ecosystem: maven
  group: vn.example
  name: payment-client
  version: "2.4.1"
  type: jar
  classifier: none
source:
  repository: approved-internal-proxy
content:
  algorithm: SHA-256
  digest: "<64-hex-characters-from-approved-evidence>"
trust:
  policy: payment-client-publisher-policy
status: approved
```

The digest value in the example is a placeholder and must not be used as real configuration. The schema does not belong specifically to any single dependency management product.

One package may need multiple records for related artifacts and metadata. Do not use a JAR's digest to conclude its POM, variant metadata, or other classifier artifacts were also verified.

### 4.3. Onboarding new packages is a trust decision point

Package onboarding processes should specify:

1. Need and owner.
2. Package identity, provisioning source, and namespace collision risks.
3. Content and publishing source evidence.
4. Transitive dependencies alongside build-time execution components.
5. Relevant risk assessment results.
6. Manifest or verification metadata to be protected.
7. Approvers and re-review conditions.

Tools can draft digests or metadata to reduce manual toil. Those drafts must not automatically become approval evidence solely because the tool downloaded the package successfully.

Untrusted initial downloads remain a point needing evaluation. If relying solely on trust-on-first-use, explicitly state limitations and residual risks rather than claiming publisher authentication.

## 5. Specifying pre-use verification

### 5.1. Digests and signatures must match policy

> **PKG-VERIFY-01:** Every in-scope artifact must be verified per policy prior to being passed to any step capable of executing or using that content. Missing mandatory metadata, digest mismatches, invalid signatures, or unaccepted trust sources must block usage.

For digests, specify approved algorithms, encodings, and hashed byte contents. Do not invent custom cryptographic algorithms.

For signatures, specify:

- Signed content and binding level to artifact coordinates.
- Permitted identities or keys for the exact namespace.
- Trust root source, time policies, and revocation rules.
- Permitted algorithms and formats.
- Behavior when evidence cannot be fetched or verified.
- Accepted cases for multiple signatures or key transitions.

Do not merely check “signature file exists”. Do not accept arbitrary keys supplied by the package itself lacking an appropriate trust relationship.

If policies use timestamps or historical evidence to assess signatures, specify reliable time sources. A self-declared timestamp field in metadata does not prove a package was signed before a key was compromised.

### 5.2. Checks must precede code execution points

In build ecosystems, plugins or processors can run prior to application packaging. Verifying after the build finishes is too late to protect CI from those components.

Distinguish candidate discovery from usage authorization:

- Untrusted metadata is parsed only via bounded mechanisms and must not auto-grant code execution rights.
- Artifacts must pass policy before corresponding classes, plugins, or hooks execute.
- Initial resolution environments need restricted privileges, credentials, and network targets.
- If current tools run code before check points, change the workflow or document the control gap.

> **PKG-ORDER-01:** Processes must specify and verify verification ordering for all executable components in a build. A check occurring after a component has already executed does not satisfy preventive requirements.

Do not supply production credentials to resolution or build environments merely because packages will be scanned afterward. Privilege limits and build isolation remain necessary when upstream sources can be compromised.

### 5.3. Version pinning is insufficient to pin content

Fixed versions help limit changes in resolution outcomes, yet do not prove artifacts under that version are immutable.

Requirements may include:

- Do not use dynamic versions or version ranges for release builds, absent scoped exceptions.
- Resolution outcomes must be recorded or locked per chosen mechanisms.
- Artifacts must bind to approved digests.
- Metadata influencing resolution must also belong to policy.
- Graph changes must be reviewed as dependency changes.

In Java projects, declaring a version for a direct dependency does not fix all transitive dependencies, plugins, and related metadata. Accurately define the scope that locking or verification tools truly cover.

### 5.4. Preventing rollback to disallowed contents

An old package with a valid digest and signature may still have been removed from acceptance policies.

> **PKG-ROLL-01:** Usage decisions must check against currently approved artifact sets, including revoked or blocked states. Content with valid signatures that is no longer permitted must not be auto-reused.

Do not resolve via a “always choose highest version” rule, because version comparisons and release semantics vary by ecosystem. Valid rollbacks require an approved decision for specific content, with risks reviewed.

## 6. Repositories, caches, and verified objects

### 6.1. Binding sources by namespace

> **PKG-SOURCE-01:** Each package group must resolve from permitted repository sets. Internal namespaces must not auto-fall back to public sources when internal repositories lack content or are unreachable.

Consider repositories declared in root configs, plugins, dependency metadata, or sources addable during builds. A clean repository list in the main file does not suffice if other components can expand download sources.

Internal proxies centralize access and controls yet do not guarantee all internal contents are trustworthy. Know whether the proxy validates, stores evidence, and enforces immutability per policy.

Separate publish and download identities by function. Read-only build accounts should not overwrite packages or alter approval metadata.

Do not forward repository credentials to new hostnames upon redirects. Download policies need to control actual targets and protect channels while keeping content verification independent of TLS.

### 6.2. Caches are data sources needing verification

A package can be altered inside a cache after a valid fetch. Thus, “verified at download” does not suffice if the storage area still allows untrusted actors to alter contents.

> **PKG-CACHE-01:** Artifacts retrieved from caches must be verified against current content and policy before use, or served from immutable stores with proven equivalent protection mechanisms. Cache hits must not skip integrity controls.

Measures can include:

- Isolating caches by trust domain or appropriate job.
- Limiting write permissions and controlling cache-creating actors.
- Storing blobs by digest, verifying digests of actual contents.
- Preventing untrusted jobs from modifying caches used for releases.
- Recording verification sources and timestamps.
- On cache errors, re-fetching only from permitted sources and continuing verification.

A filename containing a digest does not prove the bytes inside match the digest. Content-addressed stores still need verification mechanisms and write protection.

Build caches holding job outputs also need separate policies. A valid dependency cache does not prove outputs pulled from a build cache were produced by a permitted pipeline.

### 6.3. Avoiding checking one file and using another

Suppose a verifier checks a path, then another process swaps the file at that path before the compiler or JVM reads it. The verified digest no longer represents executed content.

Designs must ensure the used object is the verified object, such as moving checked blobs into immutable areas, using read-only snapshots, or tool-appropriate equivalents.

Also consider symlinks, concurrent writes, and extraction handling. Digest-valid content must still go through safe parsers or extractors with size limits and path controls. Integrity does not replace archive traversal or resource exhaustion defenses.

### 6.4. Offline builds must not waive trust

An offline build can meet policy only if it holds all artifacts alongside still-permitted evidence.

If fresh revocation info or trust policies are needed, define maximum freshness and responses when overdue. Do not treat “offline” as grounds to accept keys or packages indefinitely.

For example, a project may mandate syncing policies every 15 minutes and disallowing trust bundles older than 4 hours. That is a risk-window choice; it does not mean every compromised key is blocked system-wide after 15 minutes, especially on offline workers.

If revocation targets require faster action, offline architectures and policies must adjust accordingly.

## 7. Linking build inputs to released artifacts

### 7.1. Reference workflow

```mermaid
flowchart LR
    A["Dependency requests and candidate graph"] --> R["Permitted repository sources"]
    R --> Q["Restricted-privilege download area"]
    T["Approved manifest and trust policy"] --> V["Verify identity and content"]
    Q --> V
    V --> C["Verified object store"]
    C --> B["Isolated build and least privilege"]
    B --> O["Artifact with digest-bound evidence"]
    O --> P["Check prior to promotion or deployment"]
    P --> D["Use exact approved artifact"]
    V --> L["Filtered audit logs"]
    P --> L
```

Every arrow is a boundary needing assessment. If candidate graphs or resolution tools can execute code, corresponding authorization points must sit before that action.

### 7.2. Pseudocode for verification step

```text
preparePackageForUse(requestedComponent):
    policy = loadTrustedCurrentPolicy()
    resolvedIdentity = resolveWithinApprovedSources(requestedComponent)

    approval = findApplicableApproval(
        identity = resolvedIdentity,
        policy = policy
    )
    requireApprovalIsActiveAndInScope(approval)

    candidate = fetchAsUntrustedBoundedContent(resolvedIdentity)
    requireDigestMatchesApprovedValue(candidate, approval)
    verifyRequiredSignaturesAndPublisherBinding(candidate, approval, policy)
    verifyRequiredMetadataAndProvenance(candidate, approval, policy)

    verifiedObject = commitToProtectedContentStore(candidate)
    recordFilteredVerificationEvidence(
        resolvedIdentity,
        verifiedObject.digest,
        approval.id,
        policy.revision
    )

    return handleToTheSameVerifiedObject(verifiedObject)
```

Pseudocode does not describe built-in APIs of a package manager. Real workflows must also control metadata used in resolution and ensure candidate code does not run prior to authorization.

Do not handle digest mismatches by updating approved values to the newly fetched digest. When re-downloading, contents must still be checked against independently decided trust anchors.

### 7.3. Provenance adds context, not replacing digests

If provenance is required, specifications must state exact claims to check:

- Does the subject bind to the digest of the artifact under review?
- Who issued the evidence and are they trusted by policy?
- Are the builder, code source, and build context within approved scope?
- Which critical inputs are recorded and verified?
- Does evidence bind to the specific build run and artifact?

A signed provenance speaking about another artifact fails requirements. A validly identified workflow can still execute unapproved code if policy fails to bind appropriate context.

Do not assume provenance lists all inputs, or that a pipeline able to sign evidence cannot be compromised. Assess generation mechanisms, isolation levels, and evidence limits.

### 7.4. Preserving content identity during promotion

> **PKG-PROMOTE-01:** Verified, approved, and deployed artifacts must be linked by digest or equivalent content identifier. Promotion must not silently swap in a rebuilt artifact lacking corresponding evidence.

Rebuilding from the same source code can yield different bytes due to tools, dependencies, timestamps, or environments. If opting to rebuild, evaluate and record the new artifact per corresponding workflows.

SBOMs and build evidence should bind to final product digests. Dependency lists from declaration files do not reliably reflect all packaged or dynamically loaded components.

## 8. Responding to verification failures and trust source changes

### 8.1. Block usage, preserve appropriate evidence

When digests or signatures fail, the system needs to:

1. Keep content out of executable or release steps.
2. Classify failures and log sufficient investigative data.
3. Quarantine candidates if required by policy, with clear read rights and retention periods.
4. Check repositories, caches, trusted metadata, and jobs that touched related content.
5. Retry only within permitted limits; do not arbitrarily switch sources or relax checks.
6. Resume workflows once valid content and evidence are available.

Suspected artifacts should not be freely copied into tickets or operator workstations. Sample storage must comply with untrusted-code handling policies.

### 8.2. Distinguishing content errors from evidence errors

| Situation | Appropriate conclusion | Illustrative response |
| --- | --- | --- |
| Digest differs from approved value | Content mismatches trust anchor | Block, quarantine, and investigate |
| Missing signature when policy mandates one | Missing acceptance condition | Block; do not auto-downgrade to checksum-only |
| Valid signature yet signer wrong namespace | Unauthorized signing source | Block per policy |
| Trust metadata expired | Insufficient current evidence | Block or apply explicitly approved mode |
| Cache corrupted while repo provides valid copy | Recoverable from permitted source | Replace cache post-verification; record cause |
| Policy rejects previously approved artifact | Trust decision changed | Do not keep accepting solely due to cache hit |

Do not label every failure “malware”. Evidence only shows which conditions went unmet; concluding an attack requires further investigation.

### 8.3. Compromised keys or publishing accounts

> **PKG-REVOKE-01:** When an identity or key is revoked by a trust decision, the system must update policies and block covered cases within defined deadlines. Used artifacts must be traced and evaluated for impact.

Handling scope depends on evidence: which packages, what timeframes, which digests, and which systems used them. One cannot simply look at previously valid signatures and ignore new compromise notices.

Steps may include:

- Pausing related publishing or promotions.
- Revoking affected repository or CI credentials.
- Updating trust roots, allowlists, or blocklists.
- Reconciling build graphs, SBOMs, and released artifact digests.
- Evaluating replacements, rebuilds, or safe rollbacks.
- Checking credentials potentially readable by untrusted build code.

Blocking new builds does not automatically fix deployed applications. Response plans must cover running products and occurred impacts.

### 8.4. Exceptions must be bounded

Exceptions need package, digest, source, environment, rationale, owner, alternative controls, and end date. There are no blanket exceptions like “skip all integrity checks across the entire repository” just to quick-fix a build.

Exception expiration must trigger re-evaluation or policy blocking. Do not auto-convert actively used content into permanently approved content.

For unsigned packages, policies can utilize digest anchors approved through alternate workflows. State clearly the assurance achieved; do not report “publisher authenticated” if knowing only that contents match an internal digest.

## 9. Audits, permissions, and metrics

### 9.1. Evidence needing linkage to decisions

Each significant verification decision should record:

- Full component identity within applicable scope.
- Content digest and algorithm.
- Download source, cache source, and observation time.
- Approval ID, policy revision, and checked evidence types.
- Signer or builder identity in appropriate form.
- Result, reason code, and related job or product.
- Applied exceptions if any.

Do not log repository passwords, access tokens, authentication headers, pipeline secrets, or credential-bearing URLs. Build tool and HTTP client logs must also fall under filtering scope.

Audits need read rights, write rights, and protection against unauthorized modification. Actors holding publish rights should not implicitly hold rights to edit approval manifests and erase all related trails.

### 9.2. Metrics requiring clear denominators

Track:

- Ratio of artifacts in actual graphs with valid acceptance evidence.
- Count of unclassified or out-of-tool-scope components.
- Failure rates by content, signature, policy, and freshness.
- Time from revocation decision to blocking at usage points.
- Count of active or overdue exceptions.
- Count of cache hits still verified and cache errors.
- Count of products lacking links to used dependencies and digests.

“100% of direct dependencies version-locked” is not equivalent to “100% of build components integrity-verified”. Reports must state denominators and uncovered areas.

If trust metadata fails to update or verifiers fail to run, that is a missing-control state requiring observation, not evidence that no packages were altered.

## 10. Traceability and verification matrix

| ID | Primary risk | Enforcement point | Typical acceptance criteria |
| --- | --- | --- | --- |
| PKG-TRUST-01 | Trust anchors altered unauthorizedly | Policy source and approvals | Unauthorized actors cannot alter accepted digests or signers |
| PKG-VERIFY-01 | Invalid content or evidence | Pre-use verifier | Altering one byte or omitting mandatory evidence blocks artifact |
| PKG-ORDER-01 | Code runs prior to checks | Resolver and build workflows | Unapproved plugins or processors do not execute |
| PKG-SOURCE-01 | Dependency confusion, substitute sources | Resolver and repository proxy | Internal namespaces do not fetch from public when internal fails |
| PKG-CACHE-01 | Cache poisoning or skipped checks | Cache and artifact provisioning layer | Altered caches unused even when dependency locks stay fixed |
| PKG-ROLL-01 | Replay of disallowed packages | Current policy | Old artifacts blocked even when signatures still verify |
| PKG-PROMOTE-01 | Releasing content different from approved | Promotion and deployment | Post-check artifact swaps detected via digest bindings |
| PKG-REVOKE-01 | Continuing to trust compromised signers | Policy distribution and enforcement points | Post-revocation, covered content ceases acceptance past deadlines |
| PKG-EVID-01 | Missing traceability or secret leaks in logs | Audit and evidence stores | Locate builds using digests; test credentials absent from logs |

Evidence IDs must expand into requirements with specific owners, retention deadlines, and storage locations. Similarly, each policy deadline must anchor to measurable start and end points.

### 10.1. Test scenarios to prioritize

1. Alter one byte of a JAR while keeping version identical.
2. Alter both a JAR and its accompanying downloaded checksum while trusted manifests stay fixed.
3. Supply a valid signature from a key unauthorized for the namespace.
4. Alter POMs or metadata making graphs diverge even when direct JARs stay fixed.
5. Publish a package with an internal name to a public source and make internal sources fail.
6. Alter cache contents after the initial verification pass.
7. Introduce concurrent swaps between verification and usage.
8. Add an out-of-catalog plugin or annotation processor.
9. Replay an artifact removed from policy yet still sitting in caches.
10. Expire trust bundles or sever revocation update channels.
11. Supply provenance with valid signatures yet subject digests differing from artifacts.
12. Swap final output after verification steps prior to promotion.
13. Let an exception expire while the pipeline retains stale metadata.
14. Confirm all error paths leak zero test credentials.

Tests must use authorized test packages and infrastructure. Do not publish fake packages into third-party public namespaces to test dependency confusion.

Mock verifiers prove only part of the logic. To prove pre-execution ordering, test real build paths inside isolated environments and observe that unapproved test code does not execute.

### 10.2. Selecting evidence by layer

- Logic tests for identity mapping, digests, signers, and policies.
- Integration tests for resolvers, caches, and execution ordering.
- Deployment checks for repository permissions, networking, and trust root protection.
- Drills for signer revocation, product tracing, and recovery.
- Final product checks for artifact links, evidence, and release decisions.

Do not use a single successful build as proof that blocking policies work. Cases expected to be rejected must be tested.

## 11. Application across the development lifecycle

At requirements stage, define component types and needed assurance levels. Design stage selects trust sources, verification points, permissions, and evidence stores.

When implementing controls, bring plugins, processors, and bootstrap tools into appropriate scope. At release, maintain links from approved graphs to actual products.

In operations, monitor trust changes, exceptions, new dependencies, and products using blocked contents. When upgrading build tools or switching repositories, re-verify verification scope and execution order.

When retiring a package, retain evidence needed for still-supported products. Removing a package from new configurations does not erase its presence in deployed versions.

## 12. Applied exercise

A Java project uses internal libraries, public libraries, build plugins, and annotation processors. CI uses a shared cache; developers believe fixed versions and HTTPS suffice to guarantee package content.

Build a specification containing:

1. In-scope component catalog, including metadata and build-time execution tools.
2. Threat model covering repositories, caches, namespaces, and publishing identities.
3. Trust sources for digests and signers, plus onboarding workflows for new packages.
4. Eight requirements with IDs, owners, enforcement points, and acceptance criteria.
5. Blocking, exception, offline, and revocation policies.
6. Traceability matrix from dependencies to released artifacts.
7. Three tests covering altered artifacts, poisoned caches, and swapped metadata.
8. Runbook when a signer is compromised and affected products must be identified.

The specification must answer who decides expected content, what stops unauthorized code from running, and what evidence confirms products use exact approved artifacts. Answers with clear scope, measurable behavior, and enforcement points turn package integrity into a verifiable security requirement across the supply chain.

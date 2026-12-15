# Container image security — Specifying Security Requirements for Container Images

## 1. Objectives and scope

Container images package application code, libraries, runtimes, and metadata required to instantiate containers. When deploying an image, systems ingest both developer-written software and components from base images, package repositories, and build processes.

An image can boot functionally yet still contain credentials, unapproved dependencies, unnecessary tools, or code differing from what passed checks. Control over images can therefore become the power to introduce code into production environments.

In the **Dependency and supply chain** chapter, this lesson translates those risks into concrete, measurable, and verifiable security requirements. The focus is linking requirements to threat models, build architectures, registries, origin authentication, release permissions, sensitive data, logging, testing, and recovery.

After this lesson, learners can:

- Identify exact images alongside digests and platforms needing protection.
- Specify requirements for base images, builds, scanning, signatures, and origin evidence.
- Design registry controls, promotions, and deployment-authorization decisions.
- Distinguish image properties from runtime execution policies.
- Trace risky images to running workloads and specify recovery evidence.

System names, policies, and thresholds in this lesson are learning examples. Projects must tailor them to real data, risk levels, and tool capabilities.

## 2. Identifying the exact object needing verification

### 2.1. An image is not just a name and tag

An image typically involves a manifest, configuration, and layers. For multi-platform images, an index or manifest list references child manifests for different platforms.

Identifier types to distinguish:

| Identifier or component | Meaning | Limits to note |
| --- | --- | --- |
| Repository and tag | Human-friendly name to locate or release images | Tags can point to different contents unless controlled |
| Manifest digest | Identifies manifest content per algorithm | Does not by itself prove who built the image or whether it is safe |
| Multi-platform index digest | Binds index contents and child manifest references | Does not prove every platform was scanned or tested |
| Image configuration | Metadata such as default user, entrypoint command, and env | Many attributes can be overridden at deployment |
| Layers | Packaged filesystem changes | Files deleted in later layers can still reside in earlier layers |

Requirements must specify which object type a digest belongs to. Do not compare a config digest to a manifest digest and conclude an image was altered solely because strings differ.

### 2.2. Fixed tags and fixed content differ

A tag like `payment:release-42` helps humans, yet that name is insufficient content evidence. If a tag is overwritten between scanning and pulling, actual images can differ from approved images.

> **IMG-ID-01:** Release and deployment decisions must bind to content identifiers of images. Workloads must run the exact evaluated contents, not merely the same tag.

If permitting tags at an input step, systems must resolve them to digests via controlled processes and ensure those exact digests reach execution points. Checking a tag only at approval time leaves an alteration gap afterward.

### 2.3. Multi-platform images need matching coverage evidence

A signed index can bind child digests, yet scan evidence for one child manifest does not cover another manifest. Two platforms can hold different packages or versions.

Requirements must define:

- Which platforms are permitted.
- Corresponding child manifests per platform.
- Which objects scan and test evidence apply to.
- How to prevent nodes from selecting unapproved variants.
- How to link runtime observations to decided manifests.

Do not use one platform's report to conclude for an entire multi-platform image lacking corresponding evidence.

## 3. End-to-end lifecycle threat model

Suppose a Java payment service builds in CI, pulls base images from approved sources, pushes images to an internal registry, and deploys via an orchestration platform.

Critical assets include executed code, build and registry credentials, customer data, release integrity, and the ability to determine which instance runs which image.

| Stage | Threat | Impact |
| --- | --- | --- |
| Input selection | Base image or packages altered | Unapproved code enters product |
| Build | Pipeline altered or untrusted code reads secrets | Credential leaks, Trojanized images built |
| Packaging | Secrets, internal files, or excess tools enter layers | Leaks and expanded attack surface |
| Storage | Registry account stolen or tag overwritten | Deployers pull different content |
| Verification | Scan report bound to stale tag or wrong platform | Misapproving wrong image |
| Promotion | Image rebuilt or contents altered post-approval | Broken link between evidence and product |
| Deployment | Policy-bypassing paths or unapproved images used | Ineligible code runs in production |
| Runtime | Image runs with high privileges or sensitive mounts | Amplified blast radius on app compromise |
| Recovery | Rollback to old revoked image | Reintroducing risks into system |

Models consider more than external attacks. Faulty Dockerfiles, pipeline misconfigurations, or accidental overwrites can also break security assumptions.

### 3.1. Distinguishing four assurance levels

- **Integrity:** contents match expected objects.
- **Provenance:** evidence of who built or published and in what context.
- **Approved:** contents satisfy active policy for intended environments.
- **Run securely:** workloads execute with properly bounded privileges, networks, and data.

Digests, signatures, scanning, and runtime policies support different layers. No single signal replaces all four levels.

## 4. Requirements for base images and build processes

### 4.1. Selecting and managing base images

> **IMG-BASE-01:** Base images must come from approved sources, be content-identified, and have lifecycle-tracking owners. Base image changes must produce evaluation evidence for new application images.

Record:

- Source, digest, and platform.
- Needed runtime components.
- Update policies and end-of-support criteria per project assessment.
- Owners and handling paths for risk notices.
- Application images inheriting that base image.

Digest pinning locks inputs yet can preserve stale base images without update processes. Requirements need both single-build immutability and controlled update lifecycles.

Smaller images typically reduce unnecessary components, yet small size does not prove safety. Shell-less images can still hold flawed apps or swapped dependencies.

### 4.2. Protecting build environments and pipeline identities

> **IMG-BUILD-01:** Only approved pipelines and build identities may publish images into production scope. Untrusted code must not use signing/push credentials or access production data.

Distinguish contexts such as untrusted pull requests, approved branch builds, and official releases. A valid pipeline identity does not mean all code that pipeline runs is approved.

Requirements should cover:

- Least privilege for builders and appropriately scoped credential lifetimes.
- Network target restrictions needed for builds.
- Change controls on pipeline definitions and signing configs.
- Job or trust-domain isolation when sharing caches and workers.
- Pre-execution verification of dependencies, plugins, and build tools per policy.
- Recording code sources, inputs, and tool versions needed for traceability.

Do not treat build environments as safe merely because they precede production. Builders can hold power to push code to production and reach valuable credentials.

### 4.3. Keeping secrets out of images or build history

Common leak paths include copying whole repositories, passing secrets via unsuitable build args, or printing tokens inside commands appearing in logs and metadata.

Faulty design example:

```dockerfile
COPY . /workspace
RUN rm -f /workspace/.env
```

Once a secret file enters an earlier layer, deleting it in a later layer does not remove those bytes from distributed images.

> **IMG-SECRET-01:** Credentials, private keys, and production data must not exist in layers, configs, history, labels, build artifacts, or logs in release scope. Secret-provisioning mechanisms for builds must limit retention and leaks via executed commands.

Control build contexts via suitable ignore lists and preferably pass only needed inputs. Still, ignore files do not replace checking final outputs.

Ephemeral secret mounts in build tools reduce layer storage risks. They do not stop untrusted scripts from printing secrets or sending them over networks; privileges, executed code, and networks still need controls.

Multi-stage builds separate build tools from runtime, yet secrets can linger in caches, intermediate artifacts, or builder logs. Policies must cover those places too.

### 4.4. Minimizing components and default privileges

Runtime images should hold only components serving approved purposes. Debug tools, package managers, or unnecessary source files need review per risk and operational need.

Requirements may specify:

- Default non-privileged user without unnecessary rights.
- Critical executables and configs non-writable by app-running users.
- Writable directories explicitly identified.
- Entrypoints and run commands spawn no unexpected services.
- Metadata holds no sensitive data or weak defaults.

Running non-root is one privilege-reduction layer; it does not solve capabilities, namespaces, mounts, or external service access rights. Container root and host root also cannot be equated while ignoring runtime settings.

If platforms assign dynamic UIDs, design compatible filesystem permissions rather than demanding an incompatible fixed UID. What needs proving is that effective permissions suffice without exceeding needs.

## 5. Inventorying and evaluating images

### 5.1. Checking the final product

> **IMG-SCAN-01:** Released images must have evaluation results bound to exact digests and in-scope platforms. Results must satisfy freshness, risk-level, and exception policies before deployment is permitted.

Evaluation scope may include:

- OS packages.
- Application libraries and internally bundled components.
- Runtime environment components.
- Signs of secrets or unlisted files.
- Image configurations and default permissions.
- Evidence of unapproved code or contents per tool capability.

Scanning a source directory does not replace inspecting packaged images. Final images can add packages, drop components, or hold artifacts differing from expectations.

For Java apps, verify whether tools detect packaged libraries, nested dependencies, and runtimes within actual scope. Do not generalize scan capability from one package type to all packaging styles.

### 5.2. Scan results require context

A policy stating merely “no critical flaws” lacks vital details:

- Tool and data version used for assessment.
- Scan timestamp and maximum accepted age.
- Scope of identifiable components.
- Severity, impact likelihood, and applicability conditions.
- Available fixes or needed alternative measures.
- Owned exceptions with end dates.

Unidentified packages or scanner errors must never count as issue-free. Zero-finding results reflect only the scope and intelligence available to tools at that moment.

For instance, a project requirement may mandate reports no older than 24 hours prior to release decisions for sensitive services. Numbers must match risk and intelligence-refresh cadence rather than universal thresholds for all images.

### 5.3. SBOMs and provenance serve distinct roles

SBOMs inventory components; provenance supplies claims on origin and creation processes. Both must bind to the exact image object under review.

Do not treat SBOMs as proof every component passed verification or every vulnerability was detected. Also do not assume provenance logs every input or that a validly identified builder cannot be compromised.

If policies require specific fields like code source, builder, or base image, check them per contract. Signed evidence describing a different digest fails requirements.

## 6. Authenticating publishers and protecting registries

### 6.1. Signatures must bind to identity policies

> **IMG-SIGN-01:** Mandatory-scope images must carry content authenticity evidence from identities authorized to release. Verifiers must check digests, identities, scopes, and trust states per current policy.

Requirements must state:

- Whether signed objects are manifests, indexes, or subject-specific statements.
- Which keys, issuers, or identities are trusted.
- Which repositories, environments, and contexts identities may publish for.
- Algorithm, time, and revocation policies.
- Trust root rotation procedures.
- Behavior when evidence is missing, invalid, stale, or unverifiable.

“Valid signature” is insufficient if the signer lacks rights to release that service. Similarly, labels saying “official” or “scanned” are merely self-declared metadata lacking verified evidence.

Signatures do not prove images lack malware. If trusted publishing accounts or builders are compromised, dangerous images can still be validly signed technically.

### 6.2. Registry access control and credential lifecycles

> **IMG-REG-01:** Registries must scope permissions by function and scope. Workload pull identities must not implicitly hold push, policy-edit, or artifact-delete rights.

Separate permissions:

- Read or pull.
- Push to build areas.
- Promotion to production scope.
- Tag creation or mutation.
- Image and evidence deletion.
- Repository administration, retention, and access rights.

Credentials must be protected, rotated, and revoked per suitable identity models. Never embed registry credentials in images, source code, or manifests readable out of scope.

Registry connections need peer authentication and channel protection per policy. Never skip TLS certificate verification on errors just to keep pulling.

Internal registries do not automatically make all stored content trustworthy. Publishing controls, content verification, and usage policies remain required.

### 6.3. Promotion preserves content and evidence links

> **IMG-PROMOTE-01:** Verified, approved, and promoted images must link via defined content identifiers. Changes to contents or manifest structures during transfers must be detected and re-evaluated.

Do not assume copying between two registries always preserves all digests or all evidence. Verify behavior of real tools and registries.

Rebuilding to release must be treated as a new product needing matching evidence. Identical commits do not guarantee identical images when inputs, tools, or build environments changed.

Scan evidence, SBOMs, provenance, and signatures need management alongside product lifecycles. Retention policies must consider investigations and rollbacks, not merely saving disk space.

## 7. Deployment authorization decisions

### 7.1. Policies must enforce across every workload creation path

> **IMG-ADMIT-01:** Before allowing workloads in protected environments to run images, systems must check sources, content identifiers, and mandatory evidence per policy. Missing or unverifiable mandatory conditions must trigger defined blocking policies.

Scope must cover:

- Application containers.
- Init containers and sidecars.
- Jobs, cron tasks, and operational tools.
- Diagnostic containers or workload update paths if platform-supported.
- Alternate deployment pipelines or direct operations able to bypass standard paths.

A CI check alone does not prove all production workloads passed through it. Users with rights to create workloads directly may need platform-level controls constraining them.

Also state limits: actors holding rights to edit or disable platform policies sit in a different trust boundary. Never claim policies stop all administrators if they can alter the enforcement mechanism itself.

### 7.2. Policies are contracts, not status labels

Learning schema:

```yaml
policyId: PROD-PAYMENT-IMAGE-01
scope:
  environment: production
  workloadGroup: payment
identity:
  requireContentDigest: true
  allowedRegistries:
    - registry.example.internal
evidence:
  publisherPolicy: approved-payment-release-identity
  requireProvenance: true
  requireComponentInventory: true
  maximumAssessmentAgeHours: 24
platforms:
  requireAssessmentForSelectedManifest: true
failure:
  missingRequiredEvidence: DENY
  unsupportedEvidenceFormat: DENY
exceptions:
  requireOwnerAndExpiry: true
```

This is an illustrative schema, not a drop-in configuration for a real product. Risk thresholds, algorithms, and verification details must be populated in deployed policies.

A report containing a “passed” field is not self-trustworthy. Verify who generated the report, which digest it covers, which policy, and whether evidence remains valid.

### 7.3. Pseudocode for evaluation step

```text
evaluateWorkloadImage(request, trustedEnvironmentContext):
    policy = loadApplicableTrustedPolicy(trustedEnvironmentContext)
    reference = requireContentBoundReference(request.image)

    requireRegistryAllowed(reference.registry, policy)
    subjects = resolveManifestAndPlatformSubjects(reference, request.platform)

    for subject in subjects.requiredByPolicy:
        verifyPublisherAuthorization(subject, policy)
        verifyRequiredProvenance(subject, policy)
        verifyAssessmentSubjectAndFreshness(subject, policy)
        evaluateFindingsAndApplicableExceptions(subject, policy)

    requireReferenceUsedByWorkloadMatchesApprovedSubjects(reference, subjects)
    recordFilteredDecision(reference, subjects, policy.revision)
    return ALLOW
```

When nodes or platforms are unknown at evaluation time, policies must define handling: allow only a platform set holding full evidence, or enforce subsequent checks before running. Never skip child manifest checks just because variant selection is deferred.

### 7.4. Avoiding gaps between verification and use

If checking a tag while workloads still pull by that tag, contents can shift. Bind decisions to immutable objects or equivalent content-guaranteeing mechanisms.

Beyond images, bind exact environments and workloads. A test-environment exception must never bypass production policies.

When observing runtimes, understand whether systems report manifest digests, config digests, or other identifiers. Reconcile via verified mappings rather than comparing mismatched string types.

## 8. Related runtime requirements outside the image alone

Images with proper default users can still run under different privileges. Hence separate image-building requirements from workload-configuration requirements.

| Property | What images can support | What runtimes must enforce |
| --- | --- | --- |
| User | Define user and suitable filesystem permissions | Prevent overrides to unpermitted privileges |
| Filesystem | Organize files and writable directories | Read-only root filesystem if applicable; writable mounts explicitly granted |
| System privileges | Require no unneeded privileges | Restrict capabilities, privileged flags, and escalation paths |
| Host resources | Rely on no sensitive mounts outside design | Control host paths, namespaces, and admin sockets |
| Network | Package only needed networking capabilities | Connection policies, segmentation, and service identities |
| Secrets | Keep secrets out of images | Provision secrets by workload, privilege, and lifecycle |
| Diagnostic tools | Minimize unneeded components | Authenticated, scoped, audited debug workflows |

> **IMG-RUN-01:** Workloads must comply with approved runtime privilege baselines. Default image attributes must not serve as substitute evidence for effective container configurations and privileges.

Never mount container admin sockets or sensitive host resources merely for operational convenience without approved needs and controls.

Lacking a shell does not immunize apps against arbitrary code execution. App and runtime code can still read data or call networks within granted privileges.

If debugging is needed, use controlled workflows rather than baking high-privilege tools and credentials into every production image. Debug tools also fall under image policies and runtime privilege controls.

Mounted files or post-start dynamically loaded components can alter executed contents outside the initial image. If allowed, separate control requirements are needed; image digests do not automatically cover them.

## 9. Logging, alerting, and response

### 9.1. Storing evidence by content object

Every key release or deployment decision should log:

- Service, environment, workload, and acting identity.
- Registry, digest, object type, and relevant platform.
- Policy revision and evidence sources.
- Source verification, risk evaluation, and exception results.
- Rationale for allowance or denial.
- Timestamp and correlation IDs for build, promotion, or deployment.

Never log registry tokens, signing keys, build credentials, or raw sensitive data found in layers. When scanners detect secrets, logs and tickets should carry only enough handling details under proper read controls without copying secret values.

Audits must be protected against unauthorized edits or deletion per policy. Image push rights should not implicitly enable policy edits and erasing all evidence about that image.

### 9.2. Measuring coverage and unknown states

Useful metrics:

- Count of in-scope images and manifests with valid evidence.
- Count of workloads running images with undetermined status.
- Count of rejected decisions by cause category.
- Evidence age and time from detection to remediation.
- Count of active or overdue exceptions.
- Ratio of observed workloads matching approved decisions.
- Propagation time of revocation decisions to enforcement points.

Denominators must be clear: statistics covering only scanned images can miss images deployed outside standard paths. Reconcile registry catalogs, deployment decisions, and actual workload states.

Scanner errors, unidentified components, or stalled evidence systems must report missing data per policy rather than “no risks detected”.

### 9.3. Handling images no longer permitted

> **IMG-REVOKE-01:** When an image or publishing identity loses trust within a defined scope, systems must block new deployments within specified deadlines and locate workloads running affected contents for action.

Response steps may include:

1. Block promotion or deployment of affected images.
2. Revoke registry, builder, or signer credentials as needed.
3. Identify affected digests, platforms, and timeframes.
4. Trace potentially affected workloads, product versions, and data.
5. Evaluate isolation, image replacement, or rollback per business impact.
6. Verify replacement images and post-recovery runtime state.
7. Retain investigative evidence in controlled stores.

Deleting tags does not ensure contents are blocked: nodes may retain caches, workloads may reference digests, and artifacts may exist in other registries.

Blocking new deployments also does not stop already-running workloads. Handling existing workloads needs separate policies balancing risk against disruption.

### 9.4. Rebuilds and rollbacks require re-verification

A previously approved image is not automatically a safe rollback choice. It may be revoked, hold disallowed components, or be incompatible with current data.

If secrets are discovered in an image, deleting the layer in a new build does not revoke exposed secrets. Evaluate and rotate corresponding credentials.

Rebuilding from a fixed base image also fails if apps still pull old dependencies or pipelines are compromised. New products must traverse all relevant requirements.

## 10. Requirement and evidence traceability matrix

| ID | Primary risk | Enforcement point | Typical acceptance criteria |
| --- | --- | --- | --- |
| IMG-ID-01 | Running content differing from approved image | Release and workload references | Changing tags post-check does not run different contents |
| IMG-BASE-01 | Unmanaged inputs | Base image catalog and builds | Out-of-policy sources or digests rejected |
| IMG-BUILD-01 | Untrusted builds holding release rights | CI, identities, and registries | Untrusted jobs get zero signing or production push credentials |
| IMG-SECRET-01 | Secrets persisting in images or logs | Build contexts, layers, and pipelines | Test secrets caught; deleting in later layers does not evade checks |
| IMG-SCAN-01 | Stale or mismatched-target evidence | Final product assessment | Wrong-digest, wrong-platform, or stale reports rejected |
| IMG-SIGN-01 | Forged images or out-of-scope signers | Verifiers and trust policies | Valid signatures from unauthorized identities still rejected |
| IMG-REG-01 | Unauthorized overwrites or deletions | Registries and credential management | Pull identities cannot push, edit tags, or delete |
| IMG-PROMOTE-01 | Lost links post-promotion | Release workflows | Content-altered images detected and re-evaluated |
| IMG-ADMIT-01 | Bypassing policies when creating workloads | Deployment platforms | Direct APIs, jobs, init containers, and debug paths cannot skip checks |
| IMG-RUN-01 | Good images running over-privileged | Runtime policies | User overrides, mounts, or baseline-violating privileges blocked |
| IMG-REVOKE-01 | Continued use of revoked images | Policy distribution and inventories | New deployments blocked and related workloads located within target deadlines |

Each requirement needs added owners, applicability scopes, priorities, deadlines, and evidence storage locations. Never mark passing solely because an image-signing product or scanner is installed.

## 11. Verification across the development lifecycle

### 11.1. Before building and releasing

From threat models, select mandatory conditions per environment. Test environments can carry different policies than production yet still require boundaries and suitable data.

Designs must define where evidence is created, where verified, and who can modify it. If a single account can build, self-approve policies, and delete audits, assess the risk of concentrated privileges.

When adding platforms or changing base images, expand test scopes accordingly. Never extrapolate one architecture's results to all remaining architectures.

### 11.2. Test scenarios to prioritize

| Scenario | Evidence to observe |
| --- | --- |
| Tag moved post-scan | Workloads still use approved content or decision rejects |
| Manifest or layer content altered | Integrity mismatch caught at relevant points |
| Image validly signed yet wrong publishing identity | Policy rejects per signer scope |
| Scan report covers another digest | Rejected for authorization |
| Index has one platform lacking sufficient evidence | Variant disallowed out of policy |
| Secret copied then deleted in later layer | Checks still identify risk per design scope |
| Pull credential tries pushing or deleting | Permission denied and properly audited |
| Untrusted job tries obtaining release credential | Receives zero credentials or equivalent rights |
| Workload created via direct path or auxiliary container | Image policy still enforced |
| Image defaults non-root yet workload requests privileged | Runtime policy enforces baseline |
| Evidence stale or verification service errors | Specified failure response applied, never implicitly passed |
| Revoked image remains cached on nodes | New out-of-policy deployments blocked; existing workloads tracked separately |
| Promotion alters content identifiers | Old evidence does not auto-approve new contents |
| Scanner log encounters test secret | Alert never leaks actual secret value |

Tests must use authorized test images, credentials, and infrastructure. Never embed production credentials in images just to prove tools find them.

Scanning untrusted images also needs safe processing environments: parsers and extractions can hit malicious payloads or exhaust resources. Never run suspect images on operator machines to see what they do.

### 11.3. Separating evidence by layer

- Logic tests for digest mappings, signers, policies, and exceptions.
- Integration tests for builds, registries, promotions, and deployment evaluations.
- Environment checks for permissions, networks, and bypass paths.
- Runtime observations confirming workloads run intended contents and privileges.
- Drills for revocation, tracing, rebuilds, and recovery.

A single successful deployment proves only the happy path ran. Cases expected to be blocked must also be tested.

### 11.4. Post-release maintenance

Risk information can shift even when images stay static. Re-evaluate active images per policy, monitor notices from relevant sources, and preserve rebuild capability.

Remediation deadlines should rest on impact, exploitability, data, and mitigations. If fixes are unavailable, record risk decisions and plans rather than merely writing “waiting on upstream”.

When retiring images, update registries, retention, permissions, and inventories. Keep evidence needed for supported products or investigations per approved durations.

## 12. Applied exercise

A Java team proposes using `latest` tags, scanning images pre-release, signing every image from the same CI account, and running containers with elevated privileges to avoid filesystem errors.

Build a replacement specification containing:

1. How to identify images and permitted platform variants.
2. Threat model covering base images, CI, registries, promotion, and runtime.
3. Eight requirements with IDs, owners, enforcement points, and acceptance criteria.
4. Policies for scan evidence, signatures, SBOMs, and provenance.
5. Role separation for pull, push, promotion, admin, and deletion.
6. Test suite for swapped tags, out-of-scope signers, and untested variants.
7. Runtime requirements limiting privileges while still meeting data-write needs.
8. Runbooks for secrets found inside images and revoking deployed digests.

Specifications must answer which image actually runs, why evidence applies to that exact content, and what limits blast radius if code inside images is compromised. When answers tie to risks, enforcement points, and concrete checks, container image security becomes an actionable requirement set across development and operations.

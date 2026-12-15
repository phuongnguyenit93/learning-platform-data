# Base image update

## 1. What outcome must a base image update achieve?

A **base image** is an image serving as input to a stage when building a container image. It can supply userspace OS components, runtimes, build tools, native libraries, trusted certificates, and default config files. Those components become part of the attack surface or application production chain.

A **base image update** is the process of selecting an accepted new input, rebuilding application images, verifying, and replacing workloads needing updates. Merely editing a `FROM` line, moving a tag in a registry, or pulling new images onto nodes does not prove production processes use fixed components.

In the **Dependency and supply chain** chapter of the security requirements module, the goal is turning risks from stale or untrusted base images into concrete, measurable, evidence-backed requirements. A requirement like “always use the latest image” fails to define sources, compatibility, supported versions, remediation deadlines, or how to prove deployment.

Example: a Java API uses a base runtime containing a userspace library confirmed affected by an advisory. The team edits the tag in the Dockerfile yet pipelines still build from cached old digests, or created new images while periodic workers went unrolled. Config edits happened, yet residual risk in running environments remained unhandled.

### Learning objectives

After this lesson, learners can:

1. Distinguish tags, digests, application images, and running workload states.
2. Determine update scopes across build stages, runtime stages, and deployment architectures.
3. Write requirements for trust sources, inventories, impact assessments, and rebuild evidence.
4. Design compatibility testing, canaries, rollbacks, and exception handling.
5. Trace from advisories to image digests, deployments, and acceptance criteria.

## 2. Objects to distinguish

### 2.1. Base images, application images, and running containers

| Object | Meaning | What remains unproven when changing only this object |
|---|---|---|
| `FROM` reference | Input requested by build | That the build used exact new bytes and succeeded |
| Base image by digest | Specific chosen base content | That application images were rebuilt from that base |
| Application image by digest | Build output with deterministic content | That all workloads transitioned to this output |
| Desired deployment config | Image and config requested by controller | That existing processes were successfully replaced |
| Actual workload state | Image/platform instances are running | That no jobs, workers, or other sites still run old builds |

Running containers do not swap root filesystems simply because a matching tag in a registry now points to new content. Conversely, patching packages inside running containers creates drift away from managed images, risks vanishing upon recreation, and leaves provenance failing to reflect that state fully.

This lesson's reference profile uses **rebuild then redeploy immutable images**. If systems support other live-patching mechanisms, specify inventory, durability, audits, and rollbacks for them rather than assuming equivalence to a base update.

### 2.2. Tags and digests serve different purposes

Tags are reference labels permitted to change per registry rules. Digests identify contents of corresponding image/manifest objects. Digest pinning specifies exact inputs; it does not pull new patches into applications automatically.

Illustrative example:

```text
registry.internal.example/platform/java-runtime:approved
    time T1 → BASE_A
    time T2 → BASE_B

Dockerfile pinning BASE_A keeps using BASE_A
until the reference changes and a verified build executes.
```

`BASE_A` and `BASE_B` are symbolic digest placeholders in the lesson, not literal values for tools. Tags help humans understand release streams, yet release decisions must bind to specific digests. Never use image creation dates, tag names containing “patched”, or higher version numbers as sole proof an advisory was fixed.

### 2.3. Multi-architecture images

One reference can identify an image index/manifest list holding images for multiple platforms. Index digests and child image digests are distinct objects. Fixing one platform does not prove remaining platforms share identical package sets or passed verification.

If supporting `linux/amd64` and `linux/arm64`, dossiers must record published indexes, chosen child manifests per platform, and corresponding inventory/test outcomes. Runtime-reported image statuses may identify child images; never compare those strings mechanically against index digests and falsely conclude workloads run the wrong image.

### 2.4. Multi-stage builds

In multi-stage builds, build-stage bases might stay out of runtime root filesystems, yet tools in that stage can read code, build binaries, or affect final artifacts. Two matching assessments are required:

- Build-stage base and dependencies: what code can run, which CI privileges apply, and how outputs could be altered.
- Runtime-stage base: which userspace, runtimes, libraries, configs, and data enter running apps.

Do not assume build bases are unimportant just because runtime scanners miss their packages. Equally do not count every build package as if all reside in production with identical exploit paths.

## 3. Threat model and responsibility scope

### 3.1. Assets to protect

Assets include process data and privileges, build secrets/credentials, application images, registries, provenance evidence, runtime configs, and rollout availability. A maliciously altered base compromises both data security and ability to prove where artifacts came from.

Base images hold userspace; standard containers share the host environment's kernel per deployment architecture. Updating bases does not automatically patch host kernels. Requirements must delineate ownership across base/runtime, application, and infrastructure teams rather than using rebuilds as a cure-all for every update layer.

### 3.2. Primary scenarios

| Risk ID | Scenario | Control objective |
|---|---|---|
| R1 | Old base holds affected or end-of-support components | Detect, assess, replace/mitigate within deadlines |
| R2 | Base from wrong source, content altered, or pulled via uncontrolled tag | Verify source, digest, evidence, and release authority |
| R3 | Config changed while caches/builds/promotions use another image | Bind build inputs, artifacts, and promote decisions |
| R4 | New image breaks compatibility or requests widened privileges | Test runtime contracts and preserve security invariants |
| R5 | Missing platforms, workers, periodic jobs, or sites | Complete inventory and actual rollout checks |
| R6 | Rollbacks or exceptions reintroduce dangerous bases | Current policy, time-boxed exceptions, and recovery options |
| R7 | Missing or out-of-context scanners/feeds/inventories yield clean conclusions | Full-scope, fresh evidence and clear undetermined states |

### 3.3. Trust boundaries

```mermaid
flowchart LR
    U["External base vendors and metadata"] --> C["Approved base catalog by digest/platform"]
    C --> B["Controlled builder"]
    S["Application code and configs"] --> B
    B --> A["Application image + inventory + evidence"]
    A --> G["Gate verifying exact artifact/policy"]
    G --> R["Registry and digest-based rollout"]
    R --> W["Real workloads: API, workers, jobs, sites"]
    W --> O["Observe versions, safety, and availability"]
    V["Advisories and support changes"] --> C
    V --> O
```

Internal catalogs need to inspect and govern inputs rather than merely mirroring external tags. Internal registries can also suffer misconfigured permissions or integrity loss; internal storage does not replace digest and publisher identity checks.

## 4. Selecting bases and proving accepted origins

### 4.1. Contract per base stream

A managed base record needs:

- Permitted vendor/registry source, OS/runtime stream, and intended purpose.
- Index digests and child images per supported platform, plus metadata for reconciliation.
- Owner, support status, review timestamp, and retirement conditions.
- Suitable inventory/SBOM, advisory data, and related impact/exception decisions.
- Provenance/signature evidence if policy requires, plus trusted builder or publisher identities.
- Runtime contract: user, paths, CA trust, native libraries, crypto, configuration style, and needed bounds.

Support status and end-of-life schedules must rely on authoritative intelligence for the exact base stream. Do not infer long-term support just because registries still serve the image or tags contain “stable”.

### 4.2. Signatures, provenance, and digests prove different things

Digests identify contents; signatures can prove an actor signed an object; provenance describes origins and build steps per attested contents. Consumers must verify actors, issuers/trust roots, subject digests, and attributes policy actually demands.

A signed image can still contain vulnerabilities or malware if trusted sources were compromised. Valid provenance also falls short if that builder sits outside permitted sets. Combine source, content, configuration, and release-chain privilege checks.

Never fetch artifacts and checksum strings from the same unauthenticated source and treat their match as vendor proof. Approval catalogs must store decisions and verification material enabling independent re-checks.

## 5. Inventory and impact assessment of updates

### 5.1. Checking final images, not bases in isolation

Dockerfiles can install extra packages, fetch runtimes from alternate archives, copy native libraries, or add packaged code into images. Updating bases does not auto-fix copies added in later layers, JAR dependencies, or previously used build tools.

Dossiers must reconcile at least:

| Scope | Required evidence |
|---|---|
| Old and new base | Digest/platform, changed components, advisories, and support status |
| New application image | Actual packages/runtimes, app/native libraries, configs, and artifact digests |
| Build chain | Build bases, executing tools, and inputs capable of affecting artifacts |
| Active workloads | Active digests/platforms, deployment configs, and owners |

Scanning a clean base while final images retain a copied old runtime fails requirements addressing that runtime. Conversely, advisories appearing in reports do not prove exploit paths apply; assess exact packages, environments, and conditions.

### 5.2. Interpreting scanner results in context

Package metadata, tool detection capabilities, and how vendors backport fixes into package streams all impact results. Never merely compare version strings against generic lists while ignoring distribution- or artifact-specific fix evidence.

Minimal or package-manager-less images can still hold vulnerable libraries. Missing metadata is not proof packages are absent. Use suitable inventory methods and clearly state unidentified areas; mandatory unknowns must never auto-mark as passing.

Alert counts can fluctuate due to advisory sources or scanner updates even when image digests stay identical. Records must keep digests, tool/policy versions, data snapshots, and timestamps to separate content changes from knowledge changes about content.

### 5.3. File views and layers need clear scopes

Deleting files in later layers does not strip their bytes from earlier layers inside distributed images. For credentials or secret material, inspect all in-scope layers/outputs to avoid shipping accidentally introduced data.

For library vulnerabilities, distinguish components active in effective filesystems from bytes lingering in layers or copies elsewhere. Do not assume all layer alerts share identical exploitability, yet never ignore copies loadable or extractable via application features.

## 6. Controlled rebuilds and configuration examples

### 6.1. Pin to know inputs; update pins to receive fixes

A minimal illustrative Dockerfile:

```dockerfile
ARG BASE_IMAGE
FROM ${BASE_IMAGE}

WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

In the example, pipelines must supply `BASE_IMAGE` from approved bindings formatted as `registry.internal.example/platform/java-runtime:approved@sha256:<digest>`. `<digest>` is a placeholder needing replacement by a valid digest; this is not a verbatim runnable reference. Base images must supply runtimes and satisfy example user/path contracts.

`app.jar` is an application artifact built via managed processes. If a build stage produces the JAR, that stage needs separate sources, digests, and verification. The Dockerfile snippet neither implements full supply chain policies nor replaces signature checks and testing.

Never trust arbitrary build argument values from unauthorized pipelines. Gates must verify images actually used approved bases via build evidence rather than merely reading a CI UI variable.

### 6.2. Caches and build flags do not replace evidence

When pinning an old digest, flags forcing pulls like `--pull` still do not pick new patch digests. Bypassing layer caches like `--no-cache` also does not turn old inputs into new inputs. Change approved references and inspect actual inputs used by builders.

Caches may be used if controlled and outputs bind cleanly to new bases. Demanding “always build without cache” fails to prove right sources, right graphs, or that final artifacts deployed. The goal is catching drift and rejecting old artifacts masquerading under new-input evidence.

### 6.3. Reference build and gate workflow

```text
update_application_base(application, approved_base_set):
    for platform in application.supported_platforms:
        base = approved_base_set.exact_child_for(platform)
        verify_source_digest_and_required_attestations(base)
        context = record_source_config_builder_and_platform(application)
        image = build_with_exact_approved_inputs(context, base)
        inventory = inspect_final_image(image, platform)
        assessment = evaluate_content_and_runtime_contract(inventory, image)
        require required_evidence_complete_and_policy_satisfied(assessment)
        run_compatibility_and_security_acceptance(image, platform)
        bind_release_evidence(image.digest, base.digest, context, assessment)

    release = assemble_and_verify_supported_platform_release()
    authorize_promotion_for_exact_release_digests(release)
```

Functions represent responsibility contracts, not self-guaranteeing APIs. If builds use indexes to select child images, evidence must capture both indexes and actual selections. If only one platform exists, policies must block deploying to unverified platforms rather than silently picking another image.

Claiming byte-for-byte reproducible builds demands controlling far more inputs like tools, extra downloads, artifact contents, and time factors. For base update goals, the minimum requirement is identifying and verifying exact inputs/outputs; never self-label “reproducible” just for pinning `FROM`.

## 7. Compatibility testing and preserving security invariants

### 7.1. Runtime contracts needing tests

| Test group | Examples of conditions to observe |
|---|---|
| Startup and lifecycle | Entrypoint, readiness, shutdown, signal handling, and in-flight work |
| Runtime/language | Supported versions, runtime flags, class/module loading, and memory limits |
| Native/ABI | Native libraries, CPU architectures, dynamic loaders, and JNI if present |
| Filesystem permissions | Effective user/group, temp paths, volumes, write rights, and read-only FS per design |
| Protected channels | CA trust, hostname verification, mTLS, and contracted crypto settings |
| Data and environment | Timezones, locales, encodings, fonts, and import/export formats |
| App functionality | APIs, background jobs, error handling, and changed runtime dependency paths |
| Resources and ops | CPU/RAM, latency, error rates, logs/metrics, and version observability |

Switching OS families, libc types, major runtimes, or filesystem layouts can cause major compatibility shifts even when Dockerfiles change a single line. Classify scope before selecting test suites and rollout plans.

### 7.2. Never fix compatibility by dropping controls

If new images fail directory writes due to changed user/group mappings, fix path/permission contracts properly. Never switch to root or grant whole-filesystem writes just to make pipelines green again. If permission changes are truly required, provide formal requests, reviews, and evidence.

If new trust stores distrust an endpoint, verify target identities and configure authoritative CAs. Never disable TLS verification, accept all certificates, or switch to unencrypted channels to finish updates.

Invariants like unprivileged users, capabilities, sandbox policies, tenant isolation, and secret protection must be re-tested when impacted. Reducing CVE counts while widening runtime privileges is not automatically a security improvement.

### 7.3. Testing on exact target platforms

Pure Java tests might pass on one platform while missing native library bugs or package differences on another. Every supported production platform needs appropriate evidence, including tests on real environments or approved methods for measured assurances.

Never mark an entire index passing solely because one child image cleared scanners and a smoke test. When remaining platforms lack sufficient evidence, block releasing those portions or narrow support scope under control.

## 8. Rollouts and verifying actual workloads

### 8.1. Inventories must cover everything able to spawn workloads

Impact catalogs must link application images to services, environments, sites/clusters, platforms, controllers, and owners. Scope extends beyond active traffic-serving API deployments to workers, running jobs, cron schedules, task templates, and scale-to-zero workloads.

An old template can spawn old-base containers after main rollouts finish. Completion criteria must check both active instances and configs creating future instances. Historical records of finished jobs can preserve old digests for audits; that differs from active jobs or future launches using blocked images.

Observations must distinguish requested image indexes, per-platform child images, and actual runtime-loaded images. Do not grep tag strings in manifests. Registries holding new images or controllers holding updated desired states do not prove all instances transitioned.

### 8.2. Canaries with locked-in criteria

An illustrative API setup routes 5% representative traffic to the exact candidate digest, observing at least 30 minutes and at least 1,000 representative requests. Proceed only when both time and sample conditions pass; low traffic requires extending windows or using approved verification methods rather than dropping sample conditions.

Example thresholds: error rate increases by at most 0.5 percentage points and p95 latency stays within 110% of pre-selected baselines under comparable load. Tune values per product and measurement method. Never shift baselines after seeing outcomes to make canaries pass.

Security functions need controlled testing: zero unauthorized escalation probes accepted, TLS verification active, runtime users/rights matching contracts, and secrets absent from outputs. Do not assume zero alerts over 30 minutes proves zero vulnerabilities.

Workers and batch jobs need matching criteria on throughput, data accuracy, retries, duplicates, and job shutdowns; never substitute API HTTP request counts for their checks. Drains/shutdowns must follow contracts so image swaps neither drop nor duplicate tasks out of design.

### 8.3. Rollbacks under current policy

Before rollouts, define recoverable artifacts and configs, trigger conditions, owners, and handling of altered data/tasks. Roll back strictly to digests still accepted by current policies or valid scoped exceptions.

If old images hold blocked risks, rebuilding prior app code on newly accepted bases or applying mitigations/feature toggles may be required. Such rebuilds yield new artifacts requiring fresh evidence; they never inherit old digests' signatures or test results automatically.

Never use undefined “previous” tags for recovery. Rollback decisions must preserve digests, platforms, configs, and risk states; avoid restoring availability by silently reintroducing prohibited risks into production.

## 9. Deadlines, exceptions, and audits

### 9.1. Illustrative timing profile

Values below are example service targets, not universal mandatory standards:

| Condition | Measurable requirement |
|---|---|
| Tracking production digests | Evaluate inventories/advisories at least every 24 hours and upon relevant new signals |
| Triage relevant signals | Complete within 24 hours from when management system receives signals |
| Confirmed applicable criticals lacking satisfactory controls | Block new promotes; fix or apply evidenced mitigations within 72 hours of impact confirmation |
| Organizationally approved routine base updates | Rebuild and roll out in-scope workloads within 7 days of approval |
| Data freshness at gate | Latest successful advisory refresh <=24h; received new signals must not be ignored |
| Exceptions | Max 7 days from issuance, bound to exact digest/platform/deployment, no auto-renewal |

Risk-driven stricter deadlines take priority; 7-day routine windows never extend 72-hour critical windows. When patches are unavailable, teams still meet handling requirements via verified mitigating controls or authorized non-compliance/exceptions rather than waiting indefinitely “waiting on upstream”.

When signs of exploitation or base/build chain tampering appear, trigger incident workflows and controls immediately rather than waiting out SLOs. Investigate privileges/secrets used in builds and potentially impacted data, not merely swapping images and closing incidents.

### 9.2. Missing evidence requires clear status

Scanner failures, stale feeds, missing platform inventories, or failed mandatory provenance checks represent unassessed statuses under policy. Never turn them into “0 vulnerabilities” or reuse reports from other platforms.

In this profile, missing mandatory checks or stale data block new promotions. Handling running workloads needs separate operational processes balancing real-world impact; never shut down all of production merely due to brief scanner outages.

Exceptions need risk/advisory, digest and platform, environment/workload, rationale, mitigations, accountable owner, approving authority, expiration timestamp, and exit plan. Never grant exceptions across entire tags or all future images in a repository.

### 9.3. Audits from signal to deployment

Record advisories/signals, impact scopes, base choices, sources/digests/platforms, commits/configs, builders, final image digests, inventories, test/gate outcomes, exceptions, and rollouts/rollbacks. Evidence must suffice to answer which instances updated and which remain within remediation windows.

Never log registry tokens, build credentials, secret-bearing URLs, or raw environment dumps. Inventory reports can disclose architecture, so read/edit/delete permissions and audit retention must be system-specified.

Useful metrics include ratio of workloads running accepted digests, stale templates still able to spawn workloads, platforms missing evidence, bases nearing end-of-support, time from confirmation to remediation, and expiring exceptions. Counting only newly built images fails to reflect production risk reduction.

## 10. Verifiable security requirements matrix

“Must” in the table describes reference profile obligations. Base owners own sources and support streams; app teams own compatibility/functionality; build/release teams own evidence and gates; ops own inventories/rollouts. Assign these responsibilities to concrete parties on adoption.

| ID / risk | Requirement | Enforcement point | Acceptance evidence |
|---|---|---|---|
| BI-01 / R1, R2 | Bases must come from accepted sources/support streams with digests, platforms, and owners; signing/builder identities verified if policy demands. | Base catalog, registry, and gates | AC-01: unapproved sources, signers, or streams rejected; valid bases proceed. |
| BI-02 / R2, R3 | Builds must use exact approved base digests; mutable tags or caches must never inject unverified inputs. | Builder and provenance reconciliation | AC-02: changing tags/caches never lets old artifacts pass under new base bindings. |
| BI-03 / R5, R7 | Every released platform must have child digests and matching inventories/tests; indexes alone do not replace per-platform evidence. | Multi-arch builds and gates | AC-03: only one platform passing blocks promoting platforms lacking evidence. |
| BI-04 / R1, R7 | Assess final images and in-scope build chains; extra fetched/copied packages and unknowns must not be skipped. | Inventory, scanners, and context assessment | AC-04: clean base yet affected final image still caught and handled. |
| BI-05 / R3 | Final images, inventories, build/test/policy evidence, and promote decisions must bind exact digests/contexts. | Gates and deploy tools | AC-05: different artifacts sharing names/versions or another release's reports rejected. |
| BI-06 / R4 | Updates must pass contracted functional/runtime/native tests across supported platforms. | Test pipelines and verification environments | AC-06: ABI, trust store, encoding, or job errors fail candidates. |
| BI-07 / R4 | Never drop TLS verification, switch to root, or widen out-of-contract privileges to make updates run. | Config checks and security tests | AC-07: unapproved privilege-widening changes blocked by gates. |
| BI-08 / R4, R5 | Canaries/rollouts must measure locked-in criteria; confirm both running instances and future workload templates. | Controllers/deploy and monitoring | AC-08: updated APIs alongside old workers/jobs/templates leave rollouts incomplete. |
| BI-09 / R1, R7 | Triage in 24h, handle applicable criticals in 72h; approved routine bases roll out in 7 days unless valid exceptions hold. | Risk management and ops inventories | AC-09: clocks measure accurately, prioritize short deadlines, and catch overdue items. |
| BI-10 / R6, R7 | Gates must block missing/stale mandatory evidence; exceptions max 7 days, exact digest/platform/scope, no auto-renewal. | Gates and exception systems | AC-10: stale feeds, missing platforms, or expired exceptions never mark clean. |
| BI-11 / R6 | Rollbacks/recovery use only artifacts permitted by current policy; recovery rebuilds require fresh evidence. | Deploy and incident workflows | AC-11: prohibited digest rollbacks rejected; valid recovery paths retain full evidence. |
| BI-12 / R2, R3, R5 | Audits must trace signal → base → build → final digest → workload; release zero secrets in layers/logs/diagnostics. | Builders, registries, deploy, and audits | AC-12: full chain reconciles with zero fixture secret markers in in-scope outputs. |

## 11. Tests and acceptance criteria

### 11.1. Fixture sets and observation points

Use team-controlled test registries, builders, base images, and workloads. Advisory code `ADV-DEMO-BASE-01`, symbolic digests, and example packages are simulated data describing no real vulnerabilities. Fixtures can contain benign components flagged as affected by test metadata; never put live exploits or production secrets in tests.

Observe at base selection, created artifacts, gates, and runtime/controllers. Include valid control paths. Gates rejecting all images due to broken test registries do not prove they distinguish valid from invalid bases.

### 11.2. Acceptance cases

**AC-01 — Origins and trust chains, tracing BI-01.**

Given one valid base and fixtures with wrong sources, signers, or support streams; when submitted to approval flows; then only policy-compliant bases are selected. Signatures with mismatched subject digests or untrusted publishers must be rejected even if format-valid. Results preserve digests/platforms and decision reasons.

**AC-02 — Tags, pins, and caches, tracing BI-02.**

Pin `BASE_A`, point the illustrative tag to `BASE_B`, then build: evidence must still reflect actual inputs without claiming B was used. After approving and changing pins to B, test stale caches or old A outputs; those artifacts must fail under B evidence. Valid caches for B remain allowed provided input/output links verify.

**AC-03 — Multi-architecture, tracing BI-03.**

Create an index with two platforms where only child `amd64` passes policy or holds full tests. Gates must block releasing the evidence-lacking `arm64` slice. When both pass, test deploying on each platform and match exact child digests; do not mechanically treat index digests differing from child image IDs as mismatches.

**AC-04 — Fixed base, unfixed final image, tracing BI-04.**

Build candidates from approved bases while copying an old fixture runtime/library in later layers, plus a variant embedding code in artifacts. Inventories/assessments must flag components and risks rather than relying solely on base scans. Add a variant lacking package metadata: mandatory unknowns must never yield clean results. Build-stage assessments must exist separately for non-runtime tools.

**AC-05 — Exact artifact bindings, tracing BI-05.**

Check image A then try promoting B sharing tags yet differing digests; gates must reject. Repeat with SBOMs, test results, or provenance from wrong contexts/platforms. Control case promotes the exact candidate digest with valid evidence, then confirms controllers demand that exact release.

**AC-06 — Functional compatibility, tracing BI-06.**

Run contracted API, reporting, job, shutdown, and error-handling flows. Include native/JNI fixtures if applicable, plus needed encoding/timezone/font data per platform. Candidates that boot yet corrupt reports or break workers fail; single smoke tests do not substitute for full required evidence.

**AC-07 — Security invariants, tracing BI-07.**

Simulate directory permission failures and trust store failures post-update. Candidates running only as root, adding out-of-contract capabilities, or disabling TLS checks must be blocked. After fixing configs/permissions/authoritative trust properly, re-verify valid TLS connections alongside bad-cert rejections, runtime users, write rights, and scoped authorization tests.

**AC-08 — Canaries and full-scope rollouts, tracing BI-08.**

Run canaries with exact digests and pre-locked baselines. Use controlled clocks/traffic checking both 30 minutes and 1,000 requests, error/latency bounds, and profile security checks. Insufficient samples or breached bounds must never auto-advance. Post-API rollout, deliberately leave one worker, cron schedule, or scale-0 template on old digests; inventories must report incomplete. Once fully addressed, all active instances and new-launch templates in scope point to accepted releases.

**AC-09 — Deadlines and unpatched windows, tracing BI-09.**

Emit fixture signals at `t_receive`, confirm applicable criticals at `t_confirm`, and approve new bases at `t_approve`. Measure 24h triage, 72h remediation, and 7-day routine rollouts independently. Seven-day windows must never override shorter critical deadlines. When fixtures lack patches, dossiers preserve active remediation/authorized exception states or evidenced mitigating controls rather than marking complete just because tickets exist.

**AC-10 — Missing data and exceptions, tracing BI-10.**

Induce scanner failures, >24h advisory snapshots, or missing child-image inventories; gates must never interpret them as risk-free. Issue max 7-day exceptions then test applying them to other digests/platforms, past expiration, or after condition changes invalidate assumptions; old exceptions must reject or trigger re-evaluation per policy. Newly received relevant advisories must not be skipped merely because older snapshots sit under 24 hours.

**AC-11 — Rollbacks and recovery, tracing BI-11.**

After candidate compatibility failures, attempt rolling back to previously running digests now blocked by policy; deploy must reject. Next test still-accepted artifacts or rebuilds of old app code on new bases; recovery paths must create/keep full evidence for actual used digests. Verify drained tasks, data, and workload state post-recovery rather than merely “rollback succeeded” messages.

**AC-12 — Audits and secrets in outputs, tracing BI-12.**

Run a complete update and reconcile advisories/decisions, base indexes/children, commits/builds, final digests, gates, and runtimes. Use fixture secret markers to inspect layers, build logs, registry errors, and in-scope diagnostics; markers must not ship. Markers deleted from effective filesystems yet lingering in distributed layers still fail secret-protection cases. Evidence must pinpoint incomplete rollouts without logging live credentials.

### 11.3. Acceptance completion criteria

Dossiers conclude compliance only when BI-01–BI-12 hold owners, enforcement configs, exact digest/platform evidence, and AC-01–AC-12 outcomes on deployed architectures. Cases here are test specifications, not claims any specific system already ran and passed.

Explicitly document unknowns, exceptions, and unsupported scopes. When changing base families, major runtimes, builders, registries, signing styles, platforms, or rollout topologies, update risk models and re-run impacted cases. Prior passes on old digests never carry forward automatically to new digests.

## 12. Example tracing from advisory to operational outcome

Consider `report-service` holding APIs, report-export workers, and nightly aggregation schedules across two platforms. `ADV-DEMO-BASE-01` hypothetically affects a library inside `BASE_A`; internal catalogs verified `BASE_B` meets fixture remediation criteria.

A complete remediation record must link:

1. Inventories pinpoint which final images stem from A, which packages actually reside inside, and which workloads/templates run them; note data gaps.
2. Base owners verify B's source/digest/platform and evidence; app owners assess impacted native, trust, and report-formatting contracts.
3. Pipelines update pins via reviews, rebuild both platforms, verify final images, and retain input–output evidence rather than merely shifting tags.
4. Functional and security tests pass, canaries clear locked criteria; any trust errors are fixed via proper trust configs without disabling TLS checks.
5. Roll out APIs, workers, and job schedules; reconcile actual states alongside future templates, clearly tagging finished historical jobs so they are not confused with risky active workloads.
6. Close remediation upon meeting profile conditions and deadlines, or hold incomplete items under properly scoped statuses/exceptions; monitor future advisories and support lifecycles.

Editing `FROM` changes an input. Build evidence shows where new images came from. Fresh runtime and inventory evidence confirms protected scopes transitioned to accepted versions. Linking all three makes base image update requirements deliver verifiable safety and availability outcomes.

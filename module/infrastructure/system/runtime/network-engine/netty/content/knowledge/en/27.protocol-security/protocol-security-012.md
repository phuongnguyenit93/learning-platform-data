# Tracking Dependencies and Handling Security Advisories in Netty Applications

## 1. Why Does Protocol Security Depend on Libraries?

A Netty server may validate message sizes itself, use TLS, and avoid blocking the `EventLoop`, yet remain vulnerable if a protocol-decoding library has a flaw. Weaknesses can live in Netty, a *transitive dependency*, native TLS libraries, the JDK, or packages bundled in the container. Network inputs are untrusted data: attackers can send abnormal HTTP headers, invalid HTTP/2 frame sequences, oversized WebSocket frames, or crafted TLS handshakes designed to trigger bugs.

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, we build asynchronous clients/servers with `EventLoop`, `Channel`, pipeline handlers, codecs, TCP/UDP, `ByteBuf`, backpressure, TLS, and `EmbeddedChannel`. Therefore, protocol protection does not end with writing good handlers: operators must know **which library code actually runs in production, which advisories affect network ingestion paths, what needs fixing, and what evidence proves the fix is deployed**.

Objectives after this lesson:

- Inventory direct, transitive, and native dependencies related to Netty.
- Distinguish **listed in a vulnerability database**, **present in a release**, and **exploitable in the running configuration**.
- Intake, triage, prioritize, and remediate security advisories with clear owners and deadlines.
- Upgrade, apply temporary mitigations, run regression tests, deploy, and retain evidence for closing alerts.
- Integrate dependency tracking into development, release, and live-production monitoring workflows.

## 2. Scope of Assets to Track

### 2.1. Do Not Look Only at Direct Dependencies

For example, a service accepting HTTPS, handling HTTP/2, and bridging to WebSocket may involve:

| Layer | Examples to Inventory | Why Relevant |
| --- | --- | --- |
| Netty core/transport | `netty-common`, `netty-buffer`, `netty-transport` | `ByteBuf`, connection management, data transport, and resource lifecycles |
| Protocol codecs | `netty-codec-http`, `netty-codec-http2`, `netty-codec` | Parsing externally controlled network data |
| Channel protection | `netty-handler` and pipelines with `SslHandler` | TLS, timeouts, and related handlers |
| Native transport/TLS | `netty-transport-native-*`, `netty-tcnative`, native libs loaded at runtime | Platform-specific behavior, ABI, and TLS engine |
| Runtime/packaging | JDK, OS, base images, libraries shaded into JARs | Can contain affected versions even if absent from build manifests |
| Integrated components | Server frameworks, HTTP gateways, SDKs using Netty transitively | Can pull a different Netty version set into runtime |

This list is illustrative; inventory only components actually used. Notably, **a dependency on the compile classpath is not necessarily in runtime**, while repackaged JARs (*shaded/fat JARs*) can make package-name scans incomplete.

For each component, record at least: canonical coordinates (group/artifact), *resolved* version, dependency path, usage scope, artifact digest if available, OS/architecture, application version, and deployment target. Inventories must reflect the **released artifact**, not just desired versions in build files.

### 2.2. BOM, Dependency Tree, and SBOM Serve Different Roles

- **BOM (Bill of Materials in build tool version management):** aligns versions across modules in the Netty family; a BOM does not prove the entire artifact is safe.
- **Dependency tree:** explains why a library is present, what pulled it in, and which version won conflict resolution.
- **SBOM (Software Bill of Materials):** machine-readable component inventory, typically CycloneDX or SPDX, tied to a specific build/release. SBOMs help trace impact when new advisories appear.
- **Runtime/container inventory:** adds JDK, native libraries, and OS packages invisible to Java dependency trees.

For instance, a build file might declare `netty-handler` version A while another framework pulls `netty-codec-http2` version B. Always verify the **final resolved version** before drawing conclusions. Also verify which modules have patches: swapping a single JAR off-branch can cause incompatibilities.

## 3. Collecting Advisories and Assessing Relevance

Do not rely on a single tool or notification feed. Inputs typically include:

1. Maintainer security advisories and ecosystem databases (such as the Netty project's GitHub Security Advisories).
2. Vulnerability feeds from OSV, NVD, GHSA, and SCA (*Software Composition Analysis*) tools.
3. Alerts from dependency-management platforms or CI jobs when lockfiles, SBOMs, or artifact registries change.
4. Bulletins from JDK vendors, Linux distributions, and bundled TLS/native libraries.
5. Production signals: spikes in decode errors, abnormal connection counts, rising direct memory, CPU, TLS handshake failures, or signs of protocol abuse.

Sources update at different times. A CVE may not yet map cleanly to Maven coordinates, affected version ranges may be revised, or a patch may be out before scanners recognize it. Record **advisory ID, source, check date, affected version range, and rationale for every decision**.

> Distinguish three levels: **detected** (tool flags potential version match), **confirmed present** (component exists in running artifact), and **confirmed exploitable** (exploit preconditions match config, data path, and environment). Never conflate these three.

### 3.1. Looking Along the Protocol Attack Path

When triaging a Netty advisory, ask concrete questions:

| Question | Evidence to Collect |
| --- | --- |
| Which component is affected? | Dependency coordinates, resolved version, checksum/SBOM, upstream-published patch |
| Is the component loaded in production? | Runtime classpath, JAR/container contents, loaded native libraries |
| Is the protocol enabled? | HTTP/1.1, HTTP/2, WebSocket, custom TCP, UDP, TLS/ALPN, and actual pipeline config |
| Can malicious input reach the affected code? | `ChannelPipeline` flow, decoders/aggregators, upstream proxies, auth, and input limits |
| Do advisory preconditions hold? | JDK version, transport, frame size, compression mode, Internet reachability |
| Is active exploitation occurring? | Exploitation bulletins, log/metric signals, known-exploited catalogs if applicable |
| What are the potential consequences? | DoS, data leak, request parsing discrepancy, trust-boundary bypass, code execution… per advisory |

For example, a bug in `netty-codec-http2` does not carry the same exposure for a service running only custom TCP and never loading HTTP/2 codecs. However, concluding "not affected" requires proving the runtime never activates that path; **you cannot rely solely on not seeing `Http2FrameCodec` in one source file** when frameworks may assemble pipelines indirectly.

## 4. End-to-End Advisory Handling Workflow

```mermaid
flowchart TD
    A["Receive advisory or SCA finding"] --> B["Normalize ID, version, scope"]
    B --> C["Cross-check SBOM and running artifacts"]
    C --> D{"Component present?"}
    D -- "No" --> E["Record exclusion evidence, monitor changes"]
    D -- "Yes" --> F["Analyze reachability, exposure, and impact"]
    F --> G["Assign priority, owner, deadline"]
    G --> H{"Suitable patched version available?"}
    H -- "Yes" --> I["Upgrade consistently and test"]
    H -- "No" --> J["Temporary mitigation or time-boxed exception"]
    I --> K["Rescan + protocol and load tests"]
    J --> K
    K --> L{"Sufficient safety evidence?"}
    L -- "No" --> F
    L -- "Yes" --> M["Deploy, monitor, and close ticket"]
```

This workflow closes a ticket only with evidence from the **deployed build**. Editing a dependency file without deploying does not reduce risk on old versions serving live traffic.

### Step 1 — Intake and Normalize

Create a dedicated tracking item. Deduplicate alerts for the same flaw while preserving links to sources and affected apps. Record *affected* and *fixed* versions, patch availability, and confidence; never assume the latest release is automatically the required fix.

### Step 2 — Cross-Check Against Running Releases

Pull dependency trees, SBOMs, and release/environment inventories. Check whether production, staging, and each region/cluster still run older builds. If multiple services share the component, scope impact and assign owners per service.

### Step 3 — Assess Contextual Severity

CVSS helps describe vulnerability properties; EPSS estimates exploitation probability; observed exploitation and service exposure also matter. **Never make decisions from a single CVSS number.** An Internet-reachable DoS flaw may demand faster action than a same-score finding affecting only a build tool absent from production.

Illustrative priority framework (teams must define their formal SLAs):

| Level | Typical Situation | Suggested Action |
| --- | --- | --- |
| Urgent | Active exploitation, Internet input reaches vulnerable code, severe impact | Trigger incident response, apply immediate mitigation, expedite patch and continuous monitoring |
| High | Credible advisory, feasible attack conditions, patch available | Prioritize patch, focused testing, deploy within tight deadline |
| Medium | Component present yet needs extra conditions or has verified blocking layers | Schedule time-boxed fix, retain assessment evidence |
| Low/Not Applicable | Absent from running artifact or fails verified exploit preconditions | Document reason, evidence, and re-evaluation triggers |

Every level needs an **owner**, deadline, ticket status, and overdue escalation rules. When facts are still uncertain, mark "under investigation" with next investigative steps; never close as false positive just to clean up dashboards.

### Step 4 — Choose Action

The usual preference is upgrading to a **patched version in a compatible branch**, testing, and deploying. If immediate patching is blocked, consider disabling affected features (e.g., turning off HTTP/2 if the product allows), blocking traffic sources, tightening connection/frame limits, configuring timeouts, and monitoring anomalies. These are **mitigations** that must be verified to actually cut off the attack path; frame limits do not automatically fix every parser bug.

If a temporary risk exception is required, record approver, rationale, scope, compensating controls, expiration date, and reopening triggers. Exceptions must never become permanent alert suppression.

### Step 5 — Verify and Close

Rescan the built artifact, run appropriate functional and security tests, deploy with rollback readiness, check runtime signals, and confirm the new version across instances. Close the ticket with build ID, commit, SBOM/digest, environment, test results, and decision links.

## 5. Inventorying and Upgrading with Gradle

Java applications using Gradle can leverage Netty's BOM to keep module versions synchronized. The snippet below illustrates **declaration structure**, managing versions via `gradle.properties` or a dependency management system; pick patched versions based on current advisories and your project's compatible branch.

```groovy
// build.gradle (illustrative)
plugins {
    id 'java'
}

def nettyVersion = providers.gradleProperty("nettyVersion").get()

dependencies {
    implementation(platform("io.netty:netty-bom:${nettyVersion}"))
    implementation("io.netty:netty-transport")
    implementation("io.netty:netty-handler")
    implementation("io.netty:netty-codec-http")
    implementation("io.netty:netty-codec-http2") // declare only if app uses HTTP/2
    testImplementation("io.netty:netty-transport")
}
```

To inspect the **exact resolved version in Gradle** and what pulled a dependency in:

```bash
# Run in a real project; replace :app with your module.
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight \
  --dependency io.netty:netty-codec-http2 \
  --configuration runtimeClasspath
```

On Windows, use `gradlew.bat`. If the module does not use HTTP/2, substitute an artifact that actually appears in the report.

When reviewing an upgrade PR:

1. Verify the reason for change and linked advisory; avoid bundling unrelated dependency bumps.
2. Inspect the post-upgrade dependency tree, confirming all related `io.netty` modules align with the BOM without conflicting version constraints.
3. Check integrated frameworks, TLS engines, native classifiers, and deployment platforms; version bumps may alter APIs or JDK support.
4. Regenerate the SBOM from the built artifact and run SCA on the packaged build or container.
5. Attach results to the PR and re-verify upon deployment.

**Note:** a BOM does not enforce versions on native libraries outside Gradle's dependency resolution. A container can still ship outdated system libraries. For fat/shaded JARs, use inventory tooling capable of inspecting repackaged components.

## 6. Designing Security Tests Around What Changed

Fixing a CVE can alter parser behavior or protocol limits. Unit tests via `EmbeddedChannel` are useful for deterministic decoder/handler checks, yet do not replace real network, TLS, or native transport tests. Choose tests matching the advisory's exploit conditions.

| Affected Area | Tests to Add/Run |
| --- | --- |
| HTTP/1.1 parser, aggregation | Headers, chunked requests, malformed requests, over-limit bodies, keep-alive connections |
| HTTP/2 | Malformed frames, stream resets, concurrent stream caps, flow control, and CPU/memory consumption |
| WebSocket | Handshakes, masking, fragmentation, frame/message sizes, ping/pong |
| TLS/`SslHandler` | Successful/failed handshakes, certificates, SNI/ALPN, closes, timeouts; test both JDK and native providers if used |
| `ByteBuf`/custom codecs | Reference counts, release on exceptions, frame boundaries, truncated/abnormal-length payloads |
| Transport/timeouts | High connection counts, abnormal disconnects, backpressure, event-loop latency, leak detection in test envs |

Example baseline limits for an HTTP/1.1 pipeline:

```java
// Illustrative inside Netty ChannelInitializer.
// Assumes TLS handler is placed appropriately if this is an HTTPS port.
ChannelPipeline pipeline = ch.pipeline();
pipeline.addLast("readTimeout", new ReadTimeoutHandler(15));
pipeline.addLast("httpCodec", new HttpServerCodec());
pipeline.addLast("aggregator", new HttpObjectAggregator(64 * 1024));
pipeline.addLast("application", new MyHttpHandler());
```

`HttpObjectAggregator` bounds aggregated HTTP content here; `ReadTimeoutHandler` detects periods with no read activity. The 64 KiB and 15-second values **are illustrative only**: choose them from API contracts and client behavior. Nor do they guarantee blocking any specific vulnerability; for example, a client sending data slowly yet steadily may avoid a read timeout. For HTTP/2/WebSocket or custom TCP, apply limits and tests suited to each codec.

When testing a decoder with `EmbeddedChannel`, feed valid payloads, truncated payloads, oversized payloads, and payloads with inconsistent declared lengths. Assert exceptions, channel state, accumulated byte counts, and `ByteBuf` release state. When testing TLS or multi-stream HTTP/2 behavior, add client/server integration tests and load tests in isolated environments.

Key post-patch checks: normal connectivity remains unbroken, zero leaks or runaway memory growth, `EventLoop` never blocks, size limits and backpressure still hold, malicious payloads are safely rejected, and performance stays acceptable.

## 7. Integrating Continuous Tracking into CI/CD and Operations

A practical control cadence looks like:

| Moment | Activity | Artifacts to Retain |
| --- | --- | --- |
| On PR open | Scan manifests/lockfiles; catch new dependencies, licenses, or relevant advisories | Scan output, resolved versions, reviewer notes |
| On release build | Scan artifact/container, generate SBOM tied to digest and build ID | SBOM, SCA report, build provenance |
| Scheduled | Match SBOMs of live releases against fresh advisory feeds | Newly discovered tickets, affected service list |
| On critical alert | Proactive triage by exposure and runtime evidence | Owner, deadline, remediation plan |
| Post-deployment | Confirm runtime runs patched build, watch protocol errors and resources | Deployment proof, dashboards/metrics, closure decision |

Dependabot/Renovate can propose upgrade PRs, paired with SCA tools like OWASP Dependency-Check, OSV-Scanner, Grype, or equivalents in pipelines. Every scanner has ecosystem, database, and component-detection limits; pick tools matching actual artifact formats. Never treat a "green scan" as sole proof: feed updates lag, and native or shaded dependencies can be missed.

A sensible CI policy blocks releases on **confirmed-impact Urgent/High vulnerabilities** unless a valid approved exception exists. Avoid blindly blocking on every unverified finding, which leads teams to ignore scanner output. Also ensure logs and dashboards never record raw attack payloads containing tokens, cookies, or sensitive data.

## 8. Illustrative Scenario: HTTP/2 Advisory in a Netty Gateway

Suppose a system runs an HTTPS gateway using ALPN to negotiate HTTP/2. An SCA tool reports a **hypothetical alert** `SEC-DEMO-042` against a version of `netty-codec-http2`. The advisory describes resource exhaustion when receiving a specially crafted frame sequence. This is a scenario for practicing the workflow, **not a real CVE ID**.

**Initial intake record**

```yaml
alert_id: SEC-DEMO-042
component: io.netty:netty-codec-http2
detected_in: gateway-service
environment: production
source: "SCA + maintainer advisory"
presence: confirmed-in-runtime
protocol_enabled: "HTTP/2 on public HTTPS port"
reachability: "Internet input reaches HTTP/2 frame decoder"
priority: urgent
owner: "Gateway team"
action: "Select appropriate patched version, deploy with verification"
closure_evidence:
  - "patched dependency tree and SBOM"
  - "frame/stream, CPU, memory test results"
  - "build ID and confirmation instances updated"
```

**Handling steps**

1. Cross-check upstream affected/fixed ranges against `runtimeClasspath` and production artifacts; confirm HTTP/2 is enabled on the gateway.
2. Analyze traffic and current limits, check for exploitation signals; if needed, apply immediate gateway/edge mitigations while preparing the patch.
3. Upgrade related Netty modules to an upstream-confirmed patched version. Run HTTP/1.1, HTTP/2, ALPN, backpressure, and multi-connection load tests.
4. Repackage, scan artifacts, update SBOM; canary deploy while watching p95/p99 latency, CPU, direct memory, connection counts, stream resets, and error rates.
5. Confirm zero stale instances remain. Close the ticket with records proving the change reached runtime.

If the gateway intends to support only HTTP/1.1, the team must still verify whether a framework enables HTTP/2 implicitly via ALPN or another listener. A "not exploitable" conclusion is trustworthy only when backed by verifiable runtime/config evidence, and must be re-evaluated if feature flags or architecture change.

## 9. Reusable Triage Record Template

A good ticket lets someone audit the decision weeks later:

| Field | Minimum Content |
| --- | --- |
| Alert identity | CVE/GHSA/OSV or internal ID, advisory URL, last-updated timestamp |
| Scope | Application, environment, artifact digest, present version, dependency path |
| Exploitability | Enabled protocols, reachability, preconditions, existing defense layers |
| Risk assessment | Impact, exposure, exploitation signals, confidence, priority level |
| Decision | Patch, disable feature, mitigate, not applicable, or time-boxed exception |
| Accountability | Owner, security reviewer if needed, due date, review date |
| Verification | Dependency tree, SBOM, tests, scans, build/deploy ID, and runtime observations |

When marking false positive, explain *why* the tool misflagged: e.g., Maven coordinates absent from the deployed artifact, or version confirmed outside affected range by maintainers. Save trace results and re-evaluate when dependencies or advisory ranges change. Never silence alerts by removing scanners from pipelines.

## 10. Mistakes to Avoid

- **Editing only the manifest:** resolved versions or production artifacts may still ship the old version.
- **Looking only at CVSS:** ignores Internet parser reachability, exploit feasibility, and actual impact.
- **Scanning only Java dependencies:** misses JDK, OS, native TLS/transport, or shaded libraries.
- **Mixing Netty versions arbitrarily:** risks linking/API errors, runtime bugs, or inconsistent protocol handling.
- **Equating mitigations with patches:** timeouts, frame caps, or WAFs have specific scopes and must be verified.
- **Closing tickets on PR merge:** production instances may not be upgraded yet; verify running builds.
- **Trusting a single scanner blindly:** advisory feeds update over time; results can miss items, err, or lack context.
- **Omitting exception expiry dates:** risks linger across releases without an accountable owner.

## 11. Practice Exercises

**Exercise 1 — Inventory.** Given a Netty app using `netty-handler`, HTTP/1.1, and WebSocket, trace dependency paths to the codecs used. Specify how to verify versions inside the JAR/container, and draft minimal SBOM plus runtime fields.

**Exercise 2 — Triage.** A scanner flags a flaw in `netty-codec-http2`; the service claims to run only custom TCP. List the evidence to verify before classifying "not applicable". Hints: runtime classpath, framework-assembled pipelines, listener ports, and ALPN config.

**Exercise 3 — Patch plan.** A public-facing service uses `SslHandler` with a native TLS provider, and an advisory releases a fix. Build a checklist covering Netty versions, `netty-tcnative`/TLS engine, JDK, handshake testing, rollback readiness, and post-deploy version verification.

**Self-Check Questions**

1. Why are BOM, dependency tree, and SBOM all useful without replacing one another?
2. When is an SCA finding considered "present" versus confirmed "exploitable"?
3. Why is `EmbeddedChannel` great for decoders yet insufficient to verify a native TLS patch?
4. What evidence is required to close a critical advisory after upgrading?

**Suggested answers:** (1) BOM aligns versions; dependency tree explains resolved versions; SBOM lists components in a build/release. (2) Presence requires checking artifacts/runtime; exploitability requires proving advisory preconditions and a matching data path. (3) `EmbeddedChannel` tests handlers in memory without simulating full TLS handshakes, JNI/native code, or real network transport. (4) Correctly chosen fix, updated dependency tree/SBOM, appropriate tests and scans, build/deploy IDs, confirmation production runs the new build, plus monitoring results.

## 12. Reference Resources

- [Netty — Security Advisories](https://github.com/netty/netty/security/advisories): check project announcements and guidance.
- [OSV](https://osv.dev/), [GitHub Advisory Database](https://github.com/advisories), [NVD](https://nvd.nist.gov/): cross-check vulnerability feeds and affected/fixed ranges.
- [Gradle — Viewing and debugging dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): inspect dependency trees and version resolution reasons.
- [CycloneDX](https://cyclonedx.org/) and [SPDX](https://spdx.dev/): SBOM formats.
- [OWASP Dependency-Check](https://owasp.org/www-project-dependency-check/): reference dependency analysis option.

The thread to maintain across the entire workflow is **linking advisory → actually running component → exposure → patch/mitigation → post-deployment evidence**. With Netty, every link must be verified against the system's concrete protocol, pipeline, and runtime environment.

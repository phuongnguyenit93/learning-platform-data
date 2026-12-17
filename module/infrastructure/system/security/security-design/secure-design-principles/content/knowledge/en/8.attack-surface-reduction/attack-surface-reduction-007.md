# Reducing Unnecessary Dependencies

## Learning Objectives

After this lesson, you can:

- Explain why an unnecessary **dependency** can expand the **attack surface**, even when the application exposes no extra public endpoints.
- Distinguish direct, transitive, runtime, build/CI, development, and external-service dependencies.
- Inventory dependencies and associated trust boundaries; analyze privileges, data flows, entry points, and failure modes for each dependency.
- Decide when to **remove**, **narrow**, **replace**, **update**, **isolate**, or **keep** a dependency based on functional need and real risk.
- Build a dependency removal plan with testing, rollback capability, and verification criteria proving the attack surface shrank while required functions remain intact.

## 1. What Is a Dependency in Secure Design?

In software development, a **dependency** is any library, software package, runtime component, tool, or service that a system relies on to build, deploy, or perform a function. Dependencies are not limited to entries in `package.json`, `requirements.txt`, or build files. They also include processes, integrated systems, SaaS platforms, or tools authorized to act on source code and infrastructure.

For instance, a document upload API might rely on a PDF reading library, image processor, storage SDK, logger, file-scanning service, database, and notification system. Each component can receive data, access resources, use machine identities, open network connections, or pull in further components.

**Reducing unnecessary dependencies** means identifying and removing dependencies that **no longer serve an approved goal**, or redesigning to meet the same goal with fewer entry points, fewer privileges, and fewer trust boundaries. This is part of the **attack surface reduction** principle in secure design.

> **Key Point:** A lower dependency count does not automatically prove a system is more secure. A vetted, well-maintained cryptographic library can be far safer than custom homegrown code. Optimize for **necessity, exposure, privileges, trustworthiness, and controllability** of dependencies rather than chasing the lowest package count.

### Types of Dependencies to Distinguish

| Type | Example | Why Does It Affect the Attack Surface? |
| --- | --- | --- |
| **Direct** | API declares a PDF parsing library or cloud SDK | Application invokes capabilities directly; library may process untrusted input or hold credentials. |
| **Transitive** | PDF library pulls in decompression, crypto, and image libraries | Code may still be packaged and executed even if the app never declared it directly. |
| **Runtime/production** | DB driver, HTTP library, document conversion engine | Processes live requests/data in user-facing environments. |
| **Build and CI/CD** | Build plugins, code generators, pipeline actions | Runs in environments holding source code, artifacts, release tokens, or signing keys. |
| **Development/testing** | Test runners, linters, mock servers | Can affect developer machines and CI; should not be assumed harmless just because they stay out of production. |
| **External services** | Content-recognition service, analytics SaaS, messaging API | Adds data flows, credentials, egress, trust contracts, and operational dependencies. |
| **System components** | Image binaries, shell utilities, OS base images | Can expose execution/file-read/network interfaces or be invoked from input-handling code. |

A dependency **not directly called at runtime** can still pose supply-chain risk if it runs scripts during install or build. Conversely, a package present in a lockfile yet excluded from production packaging does not carry the same runtime attack surface. Distinguish **declared, installed, packaged, loaded into memory, and actually callable**.

## 2. How Do Dependencies Expand the Attack Surface?

A dependency can introduce executable code, accepted input formats, APIs or admin interfaces, system privileges, outbound connections, and operational dependencies. Consequently, it adds attack paths **beyond the HTTP endpoint list**.

| Surface Expansion Mechanism | Example | Assets or Consequences to Assess |
| --- | --- | --- |
| **Code handling untrusted data** | Decompressor or parser reading user-uploaded files | Unintended code execution, memory/CPU exhaustion, out-of-scope file reads |
| **Privileges and identity** | Integration SDK running under a service account with full-bucket rights | A compromised component can read, edit, or delete more data than its task requires. |
| **Network links and data recipients** | Telemetry SDK sending event attributes to a third-party service | Data flows, secrets, privacy, egress restriction needs, and external trust. |
| **Supply chain** | Package release hijacked or malicious install script | Unauthorized code executes on dev machines, pipelines, or released products. |
| **Transitive dependencies** | One library pulling in numerous extra parsers or runtimes | Increases components to track, patch, and inventory; may add execution paths. |
| **Default behaviors** | Plugin auto-opening debug ports, fetching updates, or enabling unneeded modules | New entry points or unexpected runtime actions. |
| **Availability coupling** | Login flow depending on an optional analytics service | Outages in external services cascade into core functionality if unisolated. |

Not every risk above exists in every package. What matters is checking **where the dependency sits, what data types it accesses, under what privileges it runs, and where it connects**. Parsing a user-supplied file carries very different risk than using a pure math library strictly on verified internal data.

### Relationship to Secure Design Principles

- **Least privilege:** Constrain transitive library privileges via the process, service identity, filesystem, and network rights it runs under.
- **Secure defaults:** Optional integrations, debug endpoints, and external connections should default to disabled or bounded to approved needs.
- **Defense in depth:** When retaining parsers for untrusted files, isolate processes, bound resources, validate input, and withhold secret-reading or broad network rights.
- **Fail secure:** If a mandatory scanning service fails, never skip the security check for lack of the dependency—for example, never serve unscanned files automatically.
- **Threat modeling:** Assess new flows introduced by dependencies, impact if compromised or returning bad results, and how removal/replacement decisions are verified.

## 3. Mapping Dependencies by Path and Trust Boundary

Consider a service accepting documents, extracting info, and generating previews. The app installs a multi-format converter, an external analytics SDK, and a telemetry package—even though business rules now accept only PDFs and extract just a few metadata fields.

```mermaid
flowchart LR
    U["User"] -->|"Upload PDF"| A["Document API"]
    A -->|"Write file"| S[("Object storage")]
    A -->|"Processing job"| Q["Queue"]
    Q --> W["Document worker"]
    W --> C["Multi-format converter"]
    C --> P["Numerous transitive plugins/parsers"]
    W -->|"Send content"| X["External analysis service"]
    A -->|"Telemetry"| T["Third-party service"]
    W --> S
```

Boundaries to inspect here include: **client → API**, **API → storage/queue**, **queue → worker**, **worker → parser with process privileges**, **worker → external service**, and **API → external telemetry**. Even without opening a network port, the `parser` package is part of the attack surface because it ingests untrusted data inside a process carrying host permissions.

Before removing a package, answer concrete questions:

1. Which feature requires the dependency? Is that feature still used or in product scope?
2. In which environments is the dependency **installed, packaged, loaded, and called**? Are there hidden execution paths via plugins, reflection, dynamic imports, or background jobs?
3. What input does it accept from users or external sources? Does it handle files, URLs, templates, compressed data, or scripts?
4. Under which identity does it run, and can it read secrets, write files, spawn shells, access sockets, or call external networks?
5. What transitive dependencies does the direct package bring? Are unused features still packaged?
6. If the dependency fails, overloads, or gets compromised, which protective layers and business functions keep working?

**Dependency reduction is not just deleting imports.** Inspect configs, binaries, container images, pipelines, egress, secrets, IAM roles, log policies, and operational runbooks tied to that dependency.

## 4. Inventorying Dependencies Before Deciding to Remove

An effective review creates a traceable inventory rather than relying on developer memory. Inventory sources can include package manager manifests and lockfiles, SBOMs (*Software Bill of Materials*), image configs, Dockerfiles, pipelines, integration configs, and runtime observation.

| Info to Record | Purpose |
| --- | --- |
| Package/service name and actual version | Know which component runs and which version ships. |
| Direct vs. transitive; who depends on it | Trace impact when removing or swapping upstream packages. |
| Execution environment and timing | Separate runtime, build/CI, test, and optional components. |
| Function and owner | Confirm who still needs it and owns maintenance. |
| Inputs/outputs; network connections | Spot expanded trust boundaries. |
| Resource and secret permissions | Assess blast radius if the dependency or process is compromised. |
| Maintenance health, updatability, security advisories | Weigh supply-chain risk and ongoing maintenance burden. |
| Tests and rollback mechanism | Enable controlled removal/replacement without breaking features or failing open. |

### Reading the Dependency Graph Properly

For instance, a JavaScript project might use the following commands as **reference** to inspect the dependency tree and why a package is present; availability depends on tooling versions:

```bash
# Run in an npm project with valid manifest/lockfile.
npm ls --all
npm explain some-package
npm ls --omit=dev
```

`npm ls --all` shows packages currently visible to npm in the tree, while `npm explain` helps trace installation reasons. `--omit=dev` helps inspect install groups, yet **does not prove** what gets bundled or executed in production. On other stacks, use the ecosystem's equivalent analyzer and inspect final images and artifacts as needed.

Static import analysis, test coverage, module load logs, or profiling help spot unused packages. Still, **finding zero imports** does not suffice to conclude a package is unused: plugins may load via config, build tools via CLI, or code only along rare error paths. Confirm with feature owners and runtime/test evidence.

### When Is an SBOM Useful?

An SBOM inventories software components in a product, typically including names, versions, dependency links, and metadata. It supports **before-and-after** comparisons, spotting lingering transitive packages, and tracing during security advisories. Formats such as SPDX or CycloneDX can be used depending on team tooling and workflow.

A fuller SBOM does not by itself prove code is secure or a vulnerability is exploitable; it answers **which components are present**, while execution paths, exploitability conditions, and impact require separate analysis.

## 5. Deciding to Keep, Remove, Replace, Narrow, or Isolate

Not every problematic dependency should be stripped immediately. The right choice preserves essential functions, control effectiveness, and long-term maintainability.

| Decision | When to Consider | Checks Before Deciding |
| --- | --- | --- |
| **Remove completely** | Feature unused or package serves only a retired capability | Do hidden code paths, migrations, legacy jobs, configs, or artifacts still need it? |
| **Replace with platform stdlib** | Simple requirement where standard APIs match behavior | Any differences in semantics, Unicode, locale, performance, or data compatibility? |
| **Replace with narrower component** | Swiss-army package dragging along unused modules | Is the replacement maintained, safe with inputs, and compatible? |
| **Reduce integration scope** | Only one API/format/feature of an external service is needed | Can plugins be disabled, scopes narrowed, outbound data and egress capped? |
| **Update or patch** | Required dependency runs an outdated version with known risks | Are there API, schema, file format, privilege, or business flow changes? |
| **Isolate and constrain privileges** | Must keep a complex binary or parser for untrusted input | Can it move to a dedicated worker/sandbox with CPU/memory/filesystem/network caps? |
| **Keep and monitor** | Required dependency with trusted maintenance beating custom code | Are owner, update policy, negative tests, and residual risk documented? |

For example, **do not hand-roll cryptographic algorithms or complex token verifiers just to drop one library**. Custom implementations often carry larger attack surfaces and subtler defects than dedicated maintained libraries. Dependency reduction must be a verified design choice, not a contest to shrink manifest lines.

## 6. Detailed Example: Removing an Unneeded Document Converter

Suppose the document system above once converted 12 formats to PDF. Product requirements changed: **accept only PDFs and render only a first-page thumbnail**. Yet the worker still bundles the universal converter with many plugins and lets it access the Internet to fetch resources referenced inside documents.

### Before State and Proposed Design

| Aspect | Before Review | After Dependency Reduction |
| --- | --- | --- |
| Feature | Accepted 12 formats, though clients now send only PDFs | API declares PDF as the sole supported format; validates both extension and content properly. |
| Processor | General-purpose converter binary with many transitive plugins | Retains only vetted PDF reading/rendering component. |
| Worker privileges | Broad file reads, arbitrary directory writes, unrestricted egress | Reads only assigned object/job, writes output to isolated area; bounds filesystem, network, CPU, and memory. |
| External flows | Can fetch URLs referenced inside documents | Blocks external URL fetching if business rules don't need it; tightly controls if required. |
| Error path | On parser error, serves original file as checked | Holds `pending`/`blocked` until mandatory checks finish; never auto-approves. |
| Evidence | Tested only with one normal PDF | Tests valid PDFs, malformed PDFs, spoofed files, huge files, parser failures, timeouts, and out-of-scope access. |

The key shift is not merely "fewer plugins," but **fewer input formats, less triggerable code, fewer privileges, and fewer data flows crossing trust boundaries**. If complex PDFs still need handling, test any replacement library against a representative document corpus and failure cases; a lighter library is not automatically safer at parsing PDFs.

```mermaid
flowchart TD
    U["User uploads document"] --> A["API validates type/size"]
    A --> B["Private file store: pending"]
    B --> Q["Queue with scoped job"]
    Q --> W["Isolated PDF worker"]
    W --> P{"Processing & checks succeeded?"}
    P -->|"Yes"| C["Write thumbnail and set permitted status"]
    P -->|"No / timeout"| D["Keep blocked status, record error"]
    C --> E["API checks permissions before serving data"]
    D --> R["Bounded retry or manual handling"]
```

### Threat Scenarios and Expected Outcomes

| Scenario | Before Reduction | Post-Change Controls | How to Prove |
| --- | --- | --- | --- |
| Non-PDF file triggers legacy format plugin | Could invoke unneeded converter | Format rejected upfront; legacy plugins and binaries absent from artifact | Inspect final artifact and send multiple invalid file types. |
| Malicious PDF crashes/exploits parser | Worker holds broad privileges/resources | Isolated, resource-capped, lacks admin credentials | Test malformed files in staging, verify no secret/out-of-scope reads. |
| File content causes worker to call external URL | Unrestricted egress | No egress access if unneeded | Simulate external URL, verify zero outbound connections. |
| Worker timeout | File might be served pre-check | System keeps file unservable | Force timeout, probe all view/download paths. |
| Removing dependency affects legacy users | Old documents might rely on retired handler | Assess historical data; migrate or offer bounded support | Test legacy docs, migration, and rollback plan. |

Deleting only the package declaration while leaving the binary in the container and network open for the worker means attack surface reduction may **remain incomplete**. Verification must inspect artifacts, configs, runtime privileges, and real behavior.

## 7. Second Example: Optional External-Service Dependency

A sales API embeds an analytics SDK to send user-behavior events. After a product shift, the team only needs aggregate counts of completed transactions, yet the SDK is still invoked on every checkout and requires an API key sent to the external service.

If data and business goals allow, the team can move to **minimal event collection within existing observability** or remove the unneeded event entirely. Review and update:

- **Data flow:** Are customer details, transaction IDs, addresses, or sensitive attributes still shipped externally?
- **Identity/secrets:** Can the analytics token be revoked and scrubbed from runtime, CI, secret stores, and old configs?
- **Network rights:** Does the API still need to reach the analytics domain, or can egress be narrowed?
- **Availability:** Does checkout still depend on analytics latency or errors?
- **Features and data:** Does the new setup satisfy minimal reporting and data retention/deletion rules?

Merely setting `analytics_enabled: false` at runtime while the SDK stays installed, loaded in-process, or still initializes connections may fail to actually shrink the surface. Inspect **the final artifact, network traffic, and secrets**, while ensuring removal does not drop operational data needed for fraud or incident investigation.

## 8. Safe End-to-End Dependency Removal Process

### Step 1 — Confirm Business Need

Find the dependency's owner and purpose. Check whether it still serves rare flows, legacy customers, scheduled jobs, error handling, migrations, or ops support tools. Distinguish **unobserved usage** from **safe to remove**.

### Step 2 — Scope Dependencies and Blast Radius

Trace all direct/indirect consumers, bundled binaries, install hooks, CI configs, outbound API calls, secrets, network permissions, storage, and database tables. Sketch old and new paths to identify changing boundaries.

### Step 3 — Choose the Reduction Strategy

Prefer deleting unused features, using standard APIs for simple work, narrowing modules, or isolating privileged processes. Keep essential components if custom replacements carry higher risk. Record the decision and residual risk.

### Step 4 — Execute Controlled Changes

Remove imports, package declarations, plugins, binaries, configs, tokens, access permissions, and connections exclusive to that dependency. Regenerate lockfiles and artifacts via proper tooling; never hand-edit lockfiles to "hide" a package still pulled in elsewhere.

### Step 5 — Test Both Success and Failure Paths

Verify supported functionality, legacy data compatibility, negative tests, timeouts, malformed inputs, retries, and performance. If dropping a dependency removes a security check, **never fail open**; add an alternative control or keep the feature unserved until resolved.

### Step 6 — Verify Artifacts, Privileges, and Network Flows

Inspect the actually released package/container/image, new dependency tree, service accounts, secrets, ports, and egress domains. Observe in a representative environment to ensure old call paths disappear and new protections work.

### Step 7 — Monitor and Complete Lifecycle

Roll out matched to risk, monitoring errors, latency, data compatibility, and security events; prepare controlled rollback. Revoke credentials, disable integration accounts, and update SBOMs, architecture docs, runbooks, and owners.

A decision record can be brief yet complete:

```yaml
# Illustrative design record; not product configuration.
dependency: legacy-document-converter
business_need: no-longer-required-for-current-pdf-only-flow
affected_paths:
  - upload-api-to-conversion-worker
  - worker-to-external-resource-fetch
current_privileges:
  - broad-storage-read
  - unrestricted-egress
decision: remove-and-replace-with-scoped-pdf-processor
security_goal:
  - remove-unused-parsers
  - restrict-worker-storage-scope
  - disable-unneeded-egress
verification:
  - check-final-artifact-and-sbom
  - negative-tests-for-unsupported-formats
  - timeout-keeps-file-unavailable
  - worker-cannot-read-outside-assigned-scope
owner: document-service-team
residual_risk: pdf-parser-still-processes-untrusted-input
```

## 9. Evaluating Real Gains vs. Misleading Metrics

Saying "removed 30 packages" poorly describes risk reduction. Combine **structural indicators and behavioral evidence**:

| Metric or Evidence | What It Tells You | Caveat to State Clearly |
| --- | --- | --- |
| Direct/transitive dependencies in artifact | Scale of bundled components | Does not reveal which paths are reachable; packages differ in risk. |
| Supported input parsers/formats | Scope of code handling untrusted data | One remaining parser can still hold critical flaws. |
| Removed external links and secrets | Data, credential, and egress boundaries shrank | Must verify via live configs and network observation. |
| Worker IAM/DB/filesystem privilege scope | Potential blast radius on worker compromise | Paper policies must match effective enforced rights. |
| Negative test and fault-injection outcomes | Deny behavior holds under errors or bad input | Tests prove only the scenarios exercised. |
| Open security findings | Backlog requiring triage/patching and owners | Low alert count does not prove zero risk; check reachability and sensitivity. |

Instead of claiming "attack surface dropped 40%" from deleted package counts, state what was observed: *"The new release no longer bundles the multi-format converter or telemetry service; the worker has zero Internet egress; worker identity reads only its assigned scope; malformed PDFs and scan failures remain blocked."* Those claims are verifiable via artifacts, policies, and tests.

### Common Mistakes

| Mistake | Why It Is Insufficient | Better Practice |
| --- | --- | --- |
| Delete one `import` and assume the package is gone | Another package may still pull it in, or it remains in the image | Inspect dependency tree, lockfile, and release artifact. |
| Look only at runtime and ignore CI | Build plugins may access release tokens/secrets | Inventory toolchain, CI privileges, and package sources. |
| Disable a feature yet leave credentials/egress | Integration paths and privileges remain exploitable | Revoke unneeded secrets, network rules, and integration accounts. |
| Rewrite security libraries just to shrink package count | Easily introduces subtle design/implementation flaws | Use needed trusted components, bound privileges, and keep updated. |
| Remove parser while keeping "skip check" fallback | Dependency reduction strips essential controls | Keep default deny/fail secure; replace control before opening flow. |
| Count only scanner-reported vulnerabilities | Alerts may lack context or miss business logic | Combine SBOM, threat modeling, reachability, and negative tests. |
| Drop legacy feature ignoring historical data | Old jobs/migrations or users break | Plan compatibility, migration, or controlled sunset. |

## 10. Threat Modeling Practice: Should an SDK Be Removed?

**Context:** An invoicing application has a report export API. It uses a third-party SDK to automatically send "analytics events" containing invoice IDs and customer names. Business owners report the dashboard no longer uses that data. The SDK remains installed at runtime, pulls an API key from the secret store, and makes outbound HTTP calls inline during report generation. Occasional SDK timeouts slow down exports.

Complete five tasks:

1. **Identify the dependency:** direct, transitive parts, execution site, transmitted data, credentials, egress rights, and owner.
2. **State at least three risk scenarios** tied to the data flow, SDK identity, and timeouts; name assets and trust boundaries.
3. **Decide to remove, replace, or keep** based on business need; state evidence to gather first.
4. **Draft a change plan:** source code, manifest/lockfile, secrets, egress rules, vendor account, architecture docs, and rollback.
5. **Write at least four test criteria**, covering no calls to analytics endpoint, no use of old secret, accurate reports, and dependency faults not weakening invoice access control.

**Suggested Answer:** Risks include unnecessarily shipping customer metadata externally; a compromised SDK or supply chain acting inside a process authorized to read invoices; and SDK faults degrading latency or availability. Once owners confirm zero remaining requirement and historical needs are addressed, removing the SDK and event flow is justified. Verification must check **the actual artifact**, HTTP traffic, service keys/accounts, report exports when the third-party endpoint is unreachable, and that Tenant A users still cannot export Tenant B data. If the SDK previously supported a mandatory control like auditing or anti-fraud, replace that control before removal—never simply skip checks on error.

## 11. Checklist for Reducing Unnecessary Dependencies

- [ ] Listed direct, transitive, runtime, build/CI, binaries, external services, and dynamically loaded features.
- [ ] Every key dependency has an owner and business rationale; distinguished unobserved usage from confirmed unneeded.
- [ ] Identified inbound/outbound data, trust boundaries, host/filesystem/network/secret rights, and compromise impact.
- [ ] Remove/replace/update/isolate decisions weigh benefit, maintainability, residual risk, and data compatibility.
- [ ] Essential security components are not replaced with unvetted custom code merely to lower package count.
- [ ] Upon removal, stripped imports, manifests/lockfiles, plugins/binaries, configs, secrets, IAM roles, and egress exclusive to it.
- [ ] Compared post-change production artifacts and SBOMs against before; no removed component lingers transitively or in stale images.
- [ ] APIs, workers, jobs, migrations, and historical data still work within supported feature scope.
- [ ] Negative tests confirm unauthorized data stays unexposed, bad input is blocked, and timeouts/faults never fail open.
- [ ] Verified effective privileges and network paths; machine identity permissions narrowed to least privilege.
- [ ] Metrics, alerts, rollout/rollback plan, and updated design docs/owners maintain the post-change state.

## Conclusion

In **attack surface reduction**, removing unnecessary dependencies eliminates code paths, input formats, privileges, connections, and trust relationships the system must defend. Real value lies in eliminating **attack paths and blast radius**, not merely reducing deleted package counts. Inventory direct/transitive dependencies and external services thoroughly, apply threat modeling to scope changes, constrain privileges with least privilege, maintain secure defaults and fail-secure error handling, and verify across artifacts, infrastructure, and runtime behavior before broad rollout.

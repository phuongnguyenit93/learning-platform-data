# Third-party SDK

A third-party SDK (Software Development Kit) is a set of libraries, API clients, frameworks, or tools released by an external vendor for an application to integrate a service or capability. An SDK may include source code, binaries, native libraries, JavaScript bundles, packages, plugins, documentation, code generators, and runtime components. Common examples include SDKs for payments, maps, analytics, advertising, authentication, crash reporting, cloud storage, push notifications, databases, AI inference, and IoT devices.

SDKs are typically embedded directly into applications or execute within the same process as the application. Consequently, an SDK can inherit access to data, networks, filesystems, cameras, locations, credentials, and resources granted to the application. An analytics SDK can observe numerous events; a payment SDK can process transaction tokens; a native SDK can execute code with application privileges. If an SDK is compromised, releases a malicious update, or sends data to uncontrolled endpoints, the impact can spread across every application integrating it.

In supply chain attack surface management, each SDK must be treated as a dependency with its own behavior and trust boundary. The fact that an SDK appears on a popular package registry, is widely used, or carries a valid signature does not by itself prove the code is safe, data is handled properly, or the vendor maintains appropriate controls. It is necessary to verify origin, maintainers, versions, runtime permissions, collected data, contacted endpoints, update policies, licenses, vulnerabilities, and the ability to replace or remove it.

This lesson guides how to inventory and evaluate third-party SDKs; classify vendors and integration purposes; verify packages, binaries, signatures, and provenance; restrict access permissions and data; control telemetry, networks, and credentials; manage versions/updates; protect CI/CD and builds; monitor runtime behavior; and conduct scoped SDK testing.

## Learning objectives

After this lesson, you will be able to:

- Explain why third-party SDKs create a trust boundary in the software supply chain.
- Build an SDK inventory by application, platform, version, vendor, and owner.
- Verify package sources, binaries, maintainers, signatures, digests, and provenance.
- Evaluate runtime permissions, accessed data, and collection purposes.
- Analyze network endpoints, telemetry, remote configurations, and update channels.
- Mitigate risks of dependency confusion, typosquatting, package takeovers, and malicious updates.
- Manage API keys, tokens, certificates, and credentials used by SDKs.
- Control SDKs across web, mobile, desktop, backend, and IoT.
- Assess vulnerabilities, licenses, privacy impact, and vendor risk.
- Design approval, version pinning, rollout, rollback, and removal processes.
- Integrate SBOMs, scanning, provenance, and policy gates into CI/CD.
- Establish monitoring, incident response, and controlled tests for SDKs.

## 1. Third-party SDKs in application architecture

An SDK typically provides an abstraction layer for an application to call external services. Instead of implementing protocols or API handling from scratch, the application adds the SDK to its dependency graph and invokes functions provided by the vendor.

Reference flow:

~~~mermaid
flowchart LR
    A[Application source] --> B[Build and dependency resolution]
    B --> C[Third-party SDK package]
    C --> D[Application runtime]
    D --> E[Vendor API / service]
    D --> F[Local data and device capabilities]
    G[Vendor release and update channel] --> C
    H[CI scanning and provenance] --> B
    I[Identity, policy and approval] --> B
    J[Runtime monitoring and audit] <-->|Events| D
~~~

An SDK can connect directly to vendor services or route through the organization's backend. Some SDKs dynamically load additional modules, models, configurations, or scripts at runtime. These flows must be included in data flow and attack surface inventories, even if the initial package has already been reviewed.

### 1.1. How does an SDK differ from a custom-written API client?

SDKs often include extra logic beyond sending HTTP requests:

- Session initialization and management.
- Telemetry or crash data collection.
- Local caching and data persistence.
- Automatic retries or batching.
- Device identifier generation.
- Callback or background task registration.
- Loading remote configurations or modules.
- Performing encryption, serialization, or file handling.
- Integrating native code and platform permissions.

Therefore, SDK evaluation must cover auxiliary behaviors and side effects, not solely the list of APIs the application explicitly calls.

### 1.2. Common SDK categories

| SDK category | Example functionality | Surface to examine |
|---|---|---|
| Authentication/identity | OAuth, SSO, biometrics | Tokens, redirects, sessions, device identity |
| Payment/financial | Payments, wallets, fraud detection | Payment tokens, transaction data, callbacks |
| Analytics/advertising | Event tracking, attribution, ads | PII, identifiers, profiling, consent |
| Maps/location | Maps, geolocation, geocoding | Location, background access, API keys |
| Push notification | Push tokens, in-app messaging | Device tokens, notification content |
| Crash/performance | Crash reports, tracing, profiling | Stack traces, memory data, source paths |
| Cloud/storage | Object storage, databases, messaging | Credentials, data access, network |
| AI/ML | Inference, model runtime, embeddings | Prompts, documents, models, telemetry |
| IoT/device | Bluetooth, sensors, device control | Local network, firmware, hardware access |
| UI/media | Video, camera, document rendering | File parsing, camera, media buffers |

## 2. SDK inventory and ownership

SDK risk cannot be managed if the organization does not know which SDKs are integrated, in which applications, and who is accountable. The inventory should combine dependency manifests, lockfiles, SBOMs, build artifacts, and runtime evidence.

Fields to record:

| Group | Information |
|---|---|
| SDK identity | Name, package coordinate, bundle ID, module name |
| Vendor | Vendor, maintainer, website, and support contact |
| Purpose | Business use case, utilized functionality |
| Application | Application, service, platform, environment |
| Version | Declared version, resolved version, binary digest |
| Source | Registry/repository, download URL, source commit if available |
| Build | Builder, pipeline, toolchain, build ID |
| Provenance | Signature, attestation, signer, source reference |
| Permissions | Runtime permissions, capabilities, API scopes |
| Data | Data categories, fields, purpose, retention |
| Network | Hostname, port, protocol, region, endpoint owner |
| Identity | API key, OAuth client, workload identity, certificate |
| Update | Release channel, auto-update, remote config |
| Security | SBOM, vulnerabilities, scans, exceptions |
| License | License type, obligations, distribution restrictions |
| Lifecycle | Approval, owner, review date, deprecation, removal |
| Consumer | Application, downstream SDKs, transitive dependencies |

Do not store secrets, tokens, private keys, or personal data in the inventory. Use secret references, key identifiers, principal references, and de-sensitized metadata.

### 2.1. Inventory by application and platform

A vendor may distribute different SDKs for Android, iOS, web, desktop, backend, and IoT. Sharing a product name does not mean packages, permissions, and behaviors are identical.

Record at a minimum:

- Package coordinate and ecosystem.
- Declared version and actual version after dependency resolution.
- Direct or transitive dependency status.
- Enabled modules or features.
- Platform, CPU architecture, and minimum OS/runtime.
- Bundled native libraries and binaries.
- Whether the SDK loads modules or configs at runtime.
- Which apps/services use the SDK.
- Accountable owner for integration and updates.

### 2.2. Discovering SDKs outside the inventory

Reconcile sources:

- Package manifests and lockfiles.
- SBOMs of build artifacts.
- Mobile application packages and native library inventories.
- JavaScript bundles and source maps.
- Container images, binaries, and plugin directories.
- Build logs and dependency resolution reports.
- CI caches and package registry access logs.
- Runtime network telemetry.
- Mobile permission usage and app privacy manifests.
- Vendor dashboards and integration configurations.

Do not inspect only direct dependencies. SDKs can be pulled in by other SDKs, plugins, frameworks, or build tools. Distinguish direct dependencies from transitive dependencies and determine which components are actually packaged into the product.

## 3. Trust boundaries and threat model for SDKs

SDKs typically execute with the privileges of the enclosing process. When an application imports a library, the trust boundary between organizational code and vendor code can blur. Document the data, permissions, and actions the SDK can perform.

### 3.1. Trust boundaries

- Organizational source repository.
- Package registry or vendor download site.
- Vendor source/build/release infrastructure.
- CI runners and dependency caches.
- Signing services and release identities.
- Application process and device permissions.
- SDK backend, telemetry endpoints, and remote configs.
- Third-party subprocessors or downstream services.
- Data stores and analytics platforms receiving SDK data.

### 3.2. Threat scenarios

| Threat | Attack path | Potential impact |
|---|---|---|
| Package takeover | Compromised maintainer or registry account | Malicious SDK published |
| Dependency confusion | Incorrect resolution of identically named package | Build integrates counterfeit code |
| Malicious update | Auto-update or remote module | Unreviewed behavior executed |
| Credential theft | SDK reads keys/tokens from app | API abuse or data access |
| Data exfiltration | Telemetry sends unnecessary fields | PII or internal data leak |
| Endpoint substitution | DNS/config alters destination | Data sent to rogue server |
| Vulnerable parser | SDK parses untrusted files/messages | Crash, memory corruption, or code execution |
| Supply chain compromise | Vendor build/signing compromised | Malicious artifact with forged provenance |
| License violation | SDK carries incompatible terms | Legal and distribution risks |
| Abandoned SDK | No active maintainer/security fixes | Persistent unpatched vulnerabilities |

### 3.3. Assessing by impact

Prioritize SDK evaluation based on:

- Sensitivity of accessible data.
- Runtime permissions and native code execution capability.
- Scope of applications and number of affected users.
- Outbound connectivity and target endpoints.
- Capability to self-update or load code/configs.
- Privilege level of credentials.
- Criticality of business functions relying on the SDK.
- Ability to replace, disable, or roll back.

An analytics SDK may access broad data despite lacking admin privileges; a native SDK parsing media may pose memory safety risks; a payment SDK directly impacts transactions. Evaluate based on actual behavior and data rather than vendor marketing categories.

## 4. Vendor due diligence and SDK provenance

Before integrating an SDK, verify the vendor, release source, and vulnerability handling process. Do not assume packages downloaded from public registries are official.

### 4.1. Verifying the vendor

- Legal entity name and official domain.
- Official distribution channels and package namespaces.
- Maintainers and ownership change history.
- Security contact and vulnerability disclosure policy.
- Release notes and changelogs.
- Support policy and version support windows.
- Incident notification process.
- Subprocessors and data processing locations.
- Privacy, retention, and deletion policies.
- License and commercial usage terms.

### 4.2. Verifying package sources

Download SDKs from approved registries or vendor endpoints. Verify package coordinates, publisher identities, versions, checksums, and signatures if available. For directly downloaded binaries, record URL, timestamp, digest, signer, and verification evidence.

Never use SDK files shared via email, chat, personal drives, or unverified mirrors for production. If a vendor offers multiple channels such as Maven, CocoaPods, Swift Package Manager, npm, or ZIP archives, choose the channel with the strongest metadata and provenance, then pin the source.

### 4.3. Maintainer and ownership changes

Monitor changes to maintainers, publishers, signing certificates, domains, and repositories. A package with a good track record can still have its publishing rights hijacked. Ownership or signing identity changes must be reviewed before automatically accepting new releases.

## 5. Package integrity, signatures, and provenance

Digests identify package contents; signatures verify a package was signed by an identity trusted under policy. Provenance describes which source and builder created the package.

### 5.1. Integrity

- Compute or verify SHA-256 digests when downloading and storing artifacts.
- Record digests in the dependency inventory or release records.
- Compare digests when caching, replicating, and promoting.
- Pin versions and checksums in lockfiles/package verification.
- Detect content changes under the same coordinate/version.
- Never use filenames or tags as integrity proof.

### 5.2. Signature verification

Check:

- Is the signature valid over the package bytes?
- Is the certificate chain or key trusted?
- Does the signer identity match the vendor/package namespace?
- Is the signing key valid and unrevoked?
- Was the signature produced via the published release process?
- Does the artifact subject/digest match the integrated package?

A valid signature only proves an artifact was signed by an identity holding the corresponding private key. If a vendor's signing key or release pipeline is compromised, signatures can still be cryptographically valid. Evaluate signer identity, provenance, and release context.

### 5.3. Provenance and attestations

Provenance should link:

- Package name/version and digest.
- Source repository and immutable commit.
- Build system, workflow, and builder identity.
- Toolchains, dependencies, and build parameters.
- Release event and signer.
- SBOM or component inventory.
- Security scan and policy results if available.

If a vendor does not provide provenance, document the gap and strengthen other controls such as digest pinning, binary inspection, sandboxing, release note reviews, and runtime permission limits. Do not fabricate provenance on a vendor's behalf by merely logging the download URL.

## 6. Dependency graphs and transitive SDKs

An SDK can pull in many dependent packages. Reviewing an SDK does not mean all of its dependencies have been reviewed. Construct the dependency graph and identify components capable of affecting runtime.

### 6.1. Direct and transitive dependencies

- Direct dependency: explicitly declared by the application.
- Transitive dependency: pulled in by another dependency.
- Optional dependency: used only when a specific feature or platform is enabled.
- Build-time dependency: runs during the build, may not be packaged.
- Runtime dependency: included in the artifact and runs in the application.

Build-time dependencies can still hold permissions to read source, secrets, and caches in CI. Do not exclude them from the threat model merely because they are absent from the final binary.

### 6.2. Dependency graph review

- Identify actual versions from the lockfile.
- Document dependency paths from the application to the SDK.
- Look for identically named packages or similar namespaces.
- Inspect broad version ranges.
- Check for unmaintained dependencies.
- Evaluate native transitive libraries and platform-specific artifacts.
- Detect duplicate versions and class/library conflicts.
- Monitor dependencies pulled from multiple registries.

### 6.3. Pinning and lockfiles

Use lockfiles and ecosystem-appropriate version constraints. Avoid unbounded ranges for sensitive dependencies. Lockfiles must be reviewed when modified; production pipelines should use frozen/locked mode so new versions are not resolved outside review.

Pinning aids build reproducibility but does not replace security updates. Maintain a proactive process to upgrade versions when patches are released.

## 7. Runtime permissions and capability minimization

SDKs usually run in the same process as the application and can invoke any API permitted to that process. Evaluate which permissions/capabilities are genuinely needed for the use case.

### 7.1. Mobile SDKs

Review permissions:

- Camera and microphone.
- Foreground/background location.
- Contacts, calendar, and photo library.
- Bluetooth, nearby devices, and local network.
- Motion/activity sensors.
- Notifications and device identifiers.
- Clipboard, file access, and storage.
- Background execution and task scheduling.

Request permissions only when users trigger the needed feature. Do not grant broad permissions merely because an SDK might use them in an unenabled feature. Inspect both application-declared permissions and actual SDK behavior.

### 7.2. Browser/web SDKs

- Limit DOM reading and browser storage access.
- Never expose secrets or privileged tokens in JavaScript bundles.
- Inspect cookie, `localStorage`, `sessionStorage`, and IndexedDB access.
- Review Content Security Policy and allowed script origins.
- Restrict third-party scripts and dynamic code loading.
- Determine whether the SDK reads form fields or page contents.
- Control iframes, `postMessage` origins, and callbacks.
- Prevent SDKs from accessing admin pages or sensitive data beyond scope.

JavaScript SDKs running in the application's origin can access the DOM and data readable by the page. Public API keys may be designed for client embedding, but must be restricted by domain, API scope, quota, and abuse protections, and never used instead of backend secrets.

### 7.3. Backend/server SDKs

- Use a dedicated service identity for SDK integrations.
- Restrict database, object storage, and cloud API permissions.
- Limit filesystem and subprocess access.
- Restrict network egress to vendor endpoints.
- Run processes/containers with least privilege.
- Do not pass system-wide credentials to an SDK when only a narrow scope is needed.
- Isolate integration services if an SDK requires high privilege or has low trust.

### 7.4. Native code and FFI

SDKs with native libraries or foreign function interfaces can introduce memory safety risks, ABI mismatches, and crashes. Verify architectures, binary origins, symbols, code signing, and compatibility. Never dynamically load native modules from unverified sources.

## 8. Data access, minimization, and privacy

An SDK should receive only data required for its approved purpose. Data can be transmitted via API calls, automatic instrumentation, event listeners, crash reports, or background telemetry.

### 8.1. Data inventory

For each SDK, record:

- Data elements read or generated.
- Data sources and relevant subjects.
- Processing purpose.
- Whether data is transmitted to the vendor.
- Destination and region.
- Retention and deletion.
- Subprocessors/recipients.
- Consent or legal basis per policy.
- Whether fields can be disabled, redacted, or aggregated.

### 8.2. Data minimization

- Transmit only necessary fields.
- Disable unnecessary automatic collection.
- Redact tokens, passwords, emails, phone numbers, and payment data.
- Do not send full URLs if query strings carry sensitive data.
- Do not include documents, prompts, or user content in default telemetry.
- Use pseudonymous identifiers where appropriate.
- Aggregate events prior to transmission if the use case allows.
- Restrict retention and access in vendor dashboards.

### 8.3. Consent and user choice

Analytics, ads, location, or tracking SDKs must honor user consent and preferences under legal/policy requirements. Do not initialize collection before consent status is determined if policy requires opt-in. When users withdraw consent, verify the SDK halts collection and does not transmit queued stored data out of policy.

### 8.4. Data deletion

Determine how data is deleted from SDK local storage, vendor backends, analytics exports, and backups. Removing an SDK from the app does not automatically delete previously transmitted data. Confirm whether the vendor supports deletion APIs, retention controls, and completion verification.

## 9. Telemetry, analytics, and crash reporting

Many SDKs automatically collect telemetry to improve services or assist debugging. This behavior requires separate review.

Check:

- Events automatically enabled upon initialization.
- Device IDs, advertising IDs, and installation IDs.
- IP addresses, approximate locations, and locales.
- Screen/view names and navigation paths.
- Crash stack traces, breadcrumbs, and log buffers.
- Memory snapshots, attachments, and diagnostic bundles.
- Network request metadata and response codes.
- User properties and custom events.
- Session replay, screen capture, or interaction tracking.
- Data sampling and batching.
- Offline queuing and retries upon reconnection.

Do not assume a "disable analytics" option turns off all telemetry. Read configurations and test network behavior to verify which events are actually transmitted. Verify whether the SDK collects data prior to initialization/configuration completion.

### 9.1. Crash reports

Crash reports can contain stack traces, source paths, method names, request context, memory values, or breadcrumbs. Never attach raw requests/responses, tokens, or sensitive user input. Use scrubbers before sending and verify scrubbers apply to both automatic and custom events.

### 9.2. Session replay and screen capture

Session replay can record forms, interactions, and UI contents. Mask sensitive fields at the source, not only in the dashboard. Verify login screens, payment screens, personal profiles, and admin pages are excluded. Ensure masks do not break when the UI changes.

## 10. Network egress and endpoint control

SDKs can initiate connections to vendor APIs, telemetry, CDNs, remote configs, crash collectors, or module-download endpoints. Maintain a list of hosts and protocols per feature.

### 10.1. Endpoint inventory

Record:

- Hostname/FQDN and domain owner.
- Port and protocol.
- Direction and connection trigger.
- Data categories sent/received.
- Region or data residency.
- TLS certificates and validation.
- Redirect/CDN behavior.
- Proxy requirements.
- Whether endpoints change via remote config.
- Fallback hosts and retry behavior.

### 10.2. Egress allowlists

For backends or workloads with controllable networks, restrict egress to necessary domains/services. Avoid broad wildcard domain allowlists when an SDK needs only specific endpoints. Monitor DNS changes and certificate rotations; do not rely solely on IP pinning if the vendor uses CDNs or dynamic endpoints.

On mobile/web clients, strict firewall egress control is harder. Reduce risk via CSP, platform network security configs, proxy domain allowlists, certificate validation, and reviewing SDK endpoint behavior.

### 10.3. Redirects and endpoint substitution

Verify whether the SDK follows redirects to other hosts, accepts endpoints from remote configs or responses, or permits callers to pass arbitrary URLs. Prevent untrusted input from controlling destinations. For backend SDKs, mitigate SSRF via egress policies and destination allowlists.

## 11. Credentials, API keys, and tokens

SDKs can use API keys, OAuth clients, access tokens, refresh tokens, certificates, or device credentials. Distinguish public identifiers safe for client embedding from secrets carrying authentication privileges.

### 11.1. Public keys and secrets

Some vendors label every credential an API key. Determine which keys are designed to be public and which must remain secret. Public keys need domain/package restrictions, API scopes, quotas, and abuse protection. Secret keys must never be embedded in mobile apps, JavaScript bundles, desktop binaries, or container images.

### 11.2. Credential handling

- Store backend secrets in a secret manager.
- Issue short-lived tokens following least privilege.
- Bind OAuth scopes and audiences.
- Never write tokens into logs or crash reports.
- Never pass credentials via query strings.
- Rotate/revoke upon suspected compromise.
- Restrict refresh tokens and store them securely.
- Separate credentials per environment and integration.
- Verify the SDK does not cache credentials in plaintext.

### 11.3. Token delegation

Do not pass user or service credentials into an SDK if the SDK does not need them. When an SDK acts on a user's behalf, use delegation mechanisms with appropriate scopes, audiences, expiries, and consent. The backend should hold vendor secrets and provide intermediary APIs for clients when credentials require protection.

## 12. Remote configuration, feature flags, and dynamic code

Some SDKs receive remote configuration to alter behavior without releasing a new app version. Remote configs can control endpoints, features, collection, sampling, or experiments. Some systems also load scripts, plugins, models, or code modules at runtime.

### 12.1. Remote config trust

- Authenticate config sources and TLS.
- Verify signatures/integrity if supported by the platform.
- Restrict fields/settings permitted to change.
- Prevent remote configs from enabling permissions or data collection beyond consent.
- Prevent configs from selecting arbitrary URLs or code sources.
- Version, audit, and roll back configs.
- Monitor anomalous changes and rollout percentages.
- Verify config caching and offline behavior.

### 12.2. Dynamic code loading

Dynamic code alters the execution surface after the application has been reviewed. Prohibit SDKs from downloading executable code from unverified sources or bypassing platform policies. If a feature requires plugins/modules, enforce signature verification, source allowlists, compatibility checks, sandboxing, and approvals. Evaluate model files or scripts capable of controlling behavior.

### 12.3. Feature flags

Feature flags can activate untested code paths or increase data collection. Sensitive flags require authorization, auditing, rollout limits, and kill switches. Never allow clients to submit flag states capable of altering business permissions or security controls.

## 13. SDK updates, version pinning, and release management

SDK updates can patch vulnerabilities yet also alter APIs, permissions, telemetry, endpoints, or behavior. A repeatable update and rollback workflow is necessary.

### 13.1. Version policy

- Explicitly pin versions for production.
- Use lockfiles and frozen dependency resolution.
- Review changelogs, release notes, and breaking changes.
- Monitor security advisories and end-of-life notices.
- Avoid automatically updating to every new version in production.
- Classify patch/minor/major updates by risk.
- Record resolved versions and digests in build records.

### 13.2. Update review

Each update must inspect:

- Package source, publisher, and signature.
- Source or binary diffs where available.
- New dependency tree.
- Permission and manifest changes.
- Endpoint/telemetry changes.
- Native binaries and architectures.
- License changes.
- CVEs fixed/introduced.
- New provenance/SBOM.
- Compatibility and rollback plan.

### 13.3. Staged rollout

Deploy across dev, test, staging, canary, then production. Monitor crashes, latency, network egress, data events, and permissions. Use a kill switch or feature flag to disable integrations if an SDK exhibits anomalous behavior.

### 13.4. Rollback

Retain previously verified artifacts/versions. Rollback must pin the exact package version/digest and verify schema/config compatibility. If a version was compromised, do not revert to an older version without evaluating vulnerabilities or root causes.

## 14. CI/CD and build isolation

Dependency resolution and SDK builds can execute scripts, plugins, or native build steps. Therefore, treat SDKs as untrusted code in CI until verified.

Controls:

- Use ephemeral runners for builds.
- Do not grant production secrets during dependency download/install steps.
- Separate untrusted pull requests from release credentials.
- Restrict egress to approved registries/vendor endpoints.
- Use lockfiles and caches segmented by trust domain.
- Pin builder images and toolchains.
- Scan packages prior to entering builds.
- Inspect install/build scripts and native build phases.
- Never execute SDK binaries from unverified caches.
- Record source, version, digest, and build identity in provenance.

### 14.1. Cache poisoning

Dependency caches can be poisoned if pipelines of differing trust levels share caches or cache keys omit appropriate platforms/lockfiles/versions. Separate caches between forks/untrusted PRs and protected releases. Verify digests before using cached artifacts; never treat caches as authoritative sources.

### 14.2. Reproducible builds

Strive to reproduce builds with pinned versions, toolchains, and dependencies. Compare digests or build outputs where feasible. For closed-source binary SDKs, explicitly document that source-level reproducibility cannot be verified and add binary/provenance checks.

## 15. Web SDKs and third-party JavaScript

Web SDKs are typically added via package managers or `<script>` tags. Loading scripts directly from CDNs risks receiving new code whenever the vendor updates them.

### 15.1. Package-managed SDKs

- Pin versions and lockfiles.
- Bundle into reviewed build artifacts.
- Scan dependencies and source maps.
- Check dynamic imports and runtime downloads.
- Review tree-shaking and optional modules.
- Never expose server secrets in bundles.
- Check CSP and allowed connect/script origins.

### 15.2. Scripts from CDNs

When using external scripts:

- Prefer immutable versioned URLs.
- Use Subresource Integrity where supported by the CDN and resource.
- Configure explicit CSP `script-src`/`connect-src`.
- Restrict script privileges by origin.
- Review redirects and caching behavior.
- Monitor content hash changes.
- Maintain a fallback/disable plan if vendor endpoints are compromised.

SRI helps verify script contents match a declared hash, but is unsuitable for continuously changing resources or dynamically loaded scripts lacking integrity metadata. Do not use wildcard CSPs to resolve integration errors without assessment.

### 15.3. Browser storage and the DOM

SDKs can read the DOM, forms, cookies, or browser storage within the same origin. Limit sensitive data on the client, use `HttpOnly`/`Secure`/`SameSite` cookies appropriately, and avoid placing bearer secrets in `localStorage` when safer options exist. Inspect whether the SDK attaches event listeners or intercepts network requests.

## 16. Mobile SDKs: Android and iOS

Mobile SDKs are typically packaged with the app and may request permissions, background execution, or native capabilities. Review manifests, entitlements, privacy declarations, and network behavior.

### 16.1. Android

Review:

- `AndroidManifest` merging and SDK-added permissions.
- Exported Activities/Services/Receivers/Providers.
- Intent filters and deep links.
- Network Security Config and cleartext traffic.
- `ContentProvider` authorities and file sharing.
- WebView bridges and JavaScript interfaces.
- Native `.so` libraries and ABIs.
- Background services, `JobScheduler`, and `WorkManager`.
- Gradle plugins, build scripts, and transitive dependencies.
- ProGuard/R8 rules and reflection.

SDKs should not automatically add exported components or unnecessary permissions. Inspect the final merged manifest of the build, as dependencies can modify manifests outside application files.

### 16.2. iOS

Review:

- `Info.plist` usage descriptions and privacy manifests.
- Entitlements and capabilities.
- URL schemes, universal links, and callbacks.
- Keychain access groups.
- App Transport Security exceptions.
- Background modes and push notifications.
- Frameworks/dylibs and architectures.
- Swift Package/CocoaPods dependencies.
- Privacy tracking declarations and required reason APIs.
- SDK initialization prior to consent.

Inspect the final archive and effective entitlements. Do not review only pre-build project settings.

### 16.3. Device identifiers and advertising

Analytics/ad SDKs may read advertising identifiers, vendor identifiers, or generate installation IDs. Verify purpose, consent, reset behavior, platform policies, and data retention. Do not combine identifiers to re-identify users against policy.

## 17. Backend SDKs and cloud integrations

Backend SDKs can hold access to cloud accounts, databases, message brokers, storage, or identity providers. This poses major risk if credentials have broad scopes.

Ensure:

- Use workload identity instead of long-lived access keys where supported.
- Separate service accounts per SDK/use case.
- Grant only necessary API actions/resources.
- Restrict regions, buckets, databases, or namespaces.
- Restrict network egress and DNS.
- Set timeouts, retry budgets, and circuit breakers.
- Prevent SDKs from automatically following redirects to arbitrary hosts.
- Do not log sensitive requests/responses.
- Monitor SDK versions and API permission changes.

If an SDK only needs to upload one object type, do not grant bucket-wide or account-wide admin permissions. If an SDK calls APIs on behalf of a user, verify authorization on the server before forwarding.

## 18. AI/ML SDKs and model integrations

AI SDKs can send prompts, documents, embeddings, images, audio, or telemetry to vendors. Model runtimes or plugins can process data and generate outputs affecting the application.

Ensure:

- Classify prompts, attachments, and outputs.
- Determine whether data is retained or used to improve models.
- Verify regions, retention, and subprocessors.
- Never transmit secrets or out-of-purpose data.
- Restrict tools/functions callable by the SDK.
- Verify model downloads, checksums, and signatures.
- Protect vector store credentials and endpoints.
- Validate outputs before using them in business decisions.
- Never treat model outputs as trusted commands or policies.
- Monitor model versions and remote configurations.

If an SDK supports function calling or plugins, register only allowlisted tools and enforce backend authorization. Never allow model outputs to determine access rights.

## 19. SDK vendors, subprocessors, and contractual controls

Technical controls must accompany vendor assessments and terms of service. SDKs can transfer data to vendors or other subprocessors.

Verify:

- Data processing agreements where needed.
- Purpose limitations and data categories.
- Data residency and cross-border transfers.
- Subprocessor lists and change notifications.
- Retention/deletion and backups.
- Encryption and access controls.
- Incident notification timelines.
- Vulnerability disclosure and patch SLAs.
- Security audit/certification evidence.
- Business continuity and end-of-life notices.
- Licenses, attribution, and redistribution rights.
- Audit rights or contractual evidence requests.

Vendor certifications are one piece of evidence in an evaluation, not a replacement for reviewing the specific SDK and actual data flows. A vendor with strong corporate security can still release an SDK with permissions or telemetry unsuitable for the application.

## 20. Licenses and legal review

SDKs may carry open source, commercial, source-available, or custom licenses. Licenses affect binary distribution, modifications, attribution, source disclosure, and commercial use.

Ensure:

- Identify licenses of the SDK and transitive dependencies.
- Inspect license files and notices.
- Document attribution/copyright obligations.
- Review copyleft or linking obligations.
- Check redistribution and sublicensing rights.
- Assess export or usage restrictions if applicable.
- Monitor license changes across versions.
- Assign an owner to handle exceptions.

Do not infer licenses solely from repository names or package registry metadata. Retain the exact license/terms applicable to the specific version.

## 21. Vulnerability management and security advisories

SDKs can have CVEs in the main package or transitive dependencies. Vendors may publish advisories via websites, mailing lists, Git repositories, or package registries.

Ensure:

- Monitor vendor and ecosystem advisories.
- Scan SBOMs by digest/version.
- Assess exploitability and reachable code.
- Identify applications and releases running affected versions.
- Prioritize flaws with public exploits or affecting data/credentials.
- Maintain version upgrade SLAs by severity.
- Record exceptions with owners and expiries.
- Verify vendor-released patches carry valid signatures/provenance.
- Track end-of-life and unsupported versions.

Do not rely solely on CVE scanners. Closed-source binary SDKs may lack metadata; combine vendor advisories, binary inventories, and runtime evidence.

### 21.1. Vendor does not release a patch

If a vendor lacks support or has not patched, options include disabling the feature, reducing permissions, blocking endpoints, isolating the integration, replacing the SDK, or accepting a time-bound exception with compensating controls. Document the risk owner and review conditions.

## 22. SDK behavior monitoring and runtime detection

Static reviews cannot uncover every SDK behavior across all features/configurations. Observe runtime behavior in test and production environments per policy.

Signals to monitor:

- DNS lookups and new outbound destinations.
- TLS certificate/hostname changes.
- Outbound data volumes and event types.
- Permission accesses and background activities.
- Anomalous file/system accesses.
- Loaded SDK versions or modules.
- Remote config and feature flag changes.
- Crashes, CPU, memory, and battery impact.
- Unexpected retries or request bursts.
- API scope/credential usage.
- Telemetry after user opt-out.
- Unexpected endpoints or regions.

### 22.1. Runtime baselines

Establish baselines per SDK version, feature, and environment. When upgrading versions, compare endpoints, request counts, payload categories, permissions, and behavior. Do not rely solely on hostnames; vendor domains may use CDNs or shifting subdomains. Record certificates, DNS ownership, request metadata, and data classification.

### 22.2. Kill switches

For critical SDKs, design a mechanism to disable the integration or feature from a protected server/config. Kill switches must fail safe: when remote config is unavailable, the application must not re-enable collection or open permissions outside policy. Disabling an SDK can impact business functionality, so define fallbacks and owners.

## 23. SDK removal and decommissioning

Removing an SDK requires removing both the dependency and any remaining side effects.

Checklist:

- Remove direct dependencies and inspect remaining transitive dependencies.
- Remove plugins/build phases and code generators.
- Remove unneeded permissions, entitlements, and manifest components.
- Delete API keys, tokens, and certificates.
- Remove endpoints from egress allowlists/CSPs.
- Remove remote configs and feature flags.
- Verify no lingering telemetry or background jobs remain.
- Delete local caches/data per policy.
- Request vendor processing/deletion of transmitted data if required.
- Update SBOMs, inventories, and release records.
- Verify final binaries contain no residual SDK code.
- Revoke integration credentials and vendor permissions.

Do not merely delete imports from source code. An SDK may remain in transitive dependencies, static libraries, native binaries, or script bundles.

## 24. Logging, auditing, and monitoring

Record activities related to adding, updating, configuring, and using SDKs without storing secrets or sensitive payloads.

Events to monitor:

- SDK/package added, removed, or version changed.
- Registry/source/maintainer changes.
- Digest/signature/provenance verification results.
- Permission/manifest/entitlement changes.
- New network endpoints or domains.
- API key/token issuance, rotation, and revocation.
- Remote config/feature flag updates.
- Data collection/consent configuration changes.
- Vulnerability findings, exceptions, and patches.
- Vendor advisories and incident notifications.
- SDK disable/rollback/removal.
- CI build identities and dependency resolution.

### 24.1. Useful metrics

| Metric | Purpose |
|---|---|
| SDK count by application | Tracks dependency footprint |
| Unapproved SDK count | Detects out-of-process integrations |
| SDK version age | Detects outdated dependencies |
| Vulnerable SDK instances | Identifies affected applications |
| Signature/provenance failures | Detects untrusted package sources |
| New permissions by release | Detects capability expansion |
| New outbound domains | Detects endpoint drift |
| Telemetry event volume | Detects anomalous data collection |
| Credential age and rotation status | Tracks secret hygiene |
| SDK crash/error rate | Tracks post-update stability |
| Remote config changes | Detects behavior changes |
| Unsupported/EOL SDK count | Tracks vendor support risk |
| Removal completion status | Verifies decommissioning |

Do not include user IDs, tokens, or raw payloads in metric labels. Use SDK name/version, approved internal app ID, environment, and bounded-cardinality event categories.

## 25. Example: integrating an analytics SDK into a mobile app

A mobile application wants to use an analytics SDK to measure screen opens and application errors. The SDK runs inside the application process, can generate an installation ID, and transmits events to the vendor.

| Component | Decision | Control |
|---|---|---|
| SDK package | Select official package | Pin version, verify source/digest |
| Initialization | Only after consent per policy | Consent gate and startup tests |
| Events | Screen categories and error codes | Event/field allowlist |
| Identifier | Pseudonymous installation ID | Do not send account/email by default |
| Network | Vendor collection endpoint | TLS, endpoint inventory |
| Credential | Public client key if designed that way by vendor | Domain/app restrictions, quotas |
| Updates | Review new releases before rollout | Changelog, scan, staged rollout |
| Removal | Disable integration and remove package | Revoke keys, remove permissions/data per policy |

Reference workflow:

1. Product owner defines analytics purpose and minimal events.
2. Security/privacy review evaluates data categories, consent, and vendor terms.
3. Developer adds the package from the official registry with a pinned version.
4. CI verifies lockfile, digest, SBOM, and vulnerability policy.
5. Team reviews permissions, initialization, auto-collection, and endpoints.
6. SDK initializes only after appropriate consent status is determined.
7. Only allowlisted events are sent; sensitive fields are redacted at source.
8. QA tests network traffic, offline queuing, opt-out, and data deletion behavior.
9. Canary rollout monitors endpoints, event volume, crashes, and battery impact.
10. Upon out-of-policy behavior, disable the feature/integration, revoke credentials, and investigate.

If the SDK begins transmitting raw URLs or new device identifiers after an update, the inventory and runtime baseline detect the change. Disabling collection must be verified via network captures and vendor configuration, not solely by a dashboard toggle.

## 26. Sample third-party SDK control record

The YAML below illustrates an inventory record for an analytics SDK. Replace values with verified configurations.

~~~yaml
third_party_sdk:
  id: mobile-analytics-sdk
  owner: mobile-platform-team
  vendor:
    name: approved-vendor
    package_source: approved-registry
    security_contact: vendor-security-channel
    support_status: supported
  integration:
    application: customer-mobile-app
    platforms:
      - android
      - ios
    purpose: aggregate_product_usage
    initialization: after_consent_evaluation
    version_policy: pinned_and_reviewed
  artifact:
    coordinate: vendor.analytics.sdk
    version: policy_approved_version
    digest: verified_sha256_reference
    signature: required_when_available
    provenance: reviewed_or_gap_recorded
    sbom: required
  permissions:
    camera: false
    microphone: false
    location: false
    contacts: false
    background_access: policy_defined
  data:
    classification: internal_or_policy_defined
    allowed_events:
      - screen_category
      - application_error_code
    prohibited_fields:
      - password
      - access_token
      - payment_data
      - raw_user_identifier
    consent_gate: required
    retention: vendor_policy_reviewed
  network:
    allowed_endpoints:
      - approved-analytics-domain
    tls: required
    endpoint_change_review: required
  credentials:
    key_reference: managed_client_key_reference
    scope: application_restricted
    rotation: required
  operations:
    vulnerability_monitoring: required
    runtime_baseline: required
    remote_config_audit: required
    kill_switch: available
    removal_runbook: documented
  review:
    last_verified: "2026-11-28"
    test_suite: third-party-sdk-security
~~~

Fields such as `consent_gate`, `allowed_events`, `endpoint_change_review`, and `runtime_baseline` are reference control metadata, not a standard vendor SDK schema. Map them onto code, platform manifests, vendor consoles, CI policies, and runtime monitoring.

## 27. Testing third-party SDKs within approved scope

Testing uses approved applications, SDK versions, test accounts, synthetic data, and granted endpoints. Never send real user data to vendor sandboxes or production without approval; never alter credentials or enable collection outside scope.

### 27.1. Inventory and provenance

- Identify direct/transitive SDK dependencies.
- Reconcile versions against lockfiles and SBOMs.
- Verify package sources, publishers, and digests.
- Check signatures/provenance per vendor capabilities.
- Inspect maintainers, release notes, and security advisories.
- Determine whether the SDK loads runtime modules/configs.

### 27.2. Permissions and data access

- Compare permissions/entitlements before and after integration.
- Verify the SDK accesses only necessary capabilities.
- Use synthetic data to inspect events and payloads.
- Verify tokens, PII, and secrets are not transmitted.
- Check automatic collection and background collection.
- Verify consent/opt-out is respected.
- Check crash reports, breadcrumbs, and attachment masking.

### 27.3. Network and credentials

- Record hostnames, protocols, ports, and data categories.
- Verify TLS and certificate validation.
- Test redirects and remote endpoint changes.
- Verify public keys/client keys have appropriate restrictions.
- Verify secrets are absent from client bundles or binaries.
- Verify egress policies and CSP/network security configs.
- Verify the SDK stops sending data after the feature is disabled.

### 27.4. Runtime behavior

- Compare network traffic before/after integration.
- Observe files, storage, background tasks, and permission usage.
- Test retries, offline queues, and batching.
- Observe CPU, memory, battery, and crashes.
- Test remote config and feature flag changes.
- Verify the SDK does not load code outside policy.
- Test behavior when endpoints are unavailable or certificates are invalid.

### 27.5. Updates and removal

- Test version updates in a test branch.
- Compare dependency trees, permissions, endpoints, and data behavior.
- Verify rollback to an approved version.
- Test credential revocation in a test environment.
- Remove the SDK and verify binaries/manifests contain no residual components.
- Verify background tasks and telemetry have stopped.
- Update inventory and SBOM after removal.

### 27.6. Stop conditions

Halt testing if the SDK transmits unauthorized real data, accesses out-of-scope permissions, downloads code from unverified endpoints, exposes credentials, or impacts production transactions/data. Record application ID, SDK/version, principal, endpoint, data category, timestamp, and result; do not store secrets or sensitive payloads. Report to contacts per the Rules of Engagement.

## 28. Common mistakes

**Reviewing only called SDK APIs.** SDKs can collect telemetry, run background tasks, or load remote configs. Review whole-package and runtime behavior.

**Trusting a package because it is on a popular registry.** Package takeovers or dependency confusion can still occur. Verify namespaces, publishers, digests, and provenance.

**Granting every permission an SDK requests.** SDKs may request privileges exceeding the use case. Grant minimal capabilities and verify actual behavior.

**Placing secrets inside mobile or JavaScript clients.** Binaries and bundles can be inspected. Keep secrets on the backend and use short-lived scoped tokens.

**Not checking default telemetry.** SDKs may automatically transmit identifiers, URLs, or crash context. Inspect network payloads and disable unnecessary collection.

**Using only a dashboard toggle to prove opt-out.** SDKs may retain queues or background events. Inspect post-opt-out traffic and offline behavior.

**Allowing SDKs to auto-update without review.** Updates can alter permissions, endpoints, and code. Pin versions, review releases, and perform staged rollouts.

**Treating a signature as sufficient.** Signers can be compromised or mismatched to vendor identity. Verify identity, provenance, and release context.

**Ignoring transitive dependencies.** SDKs can pull in vulnerable native libraries or parsers. Use SBOMs and dependency graphs.

**Sharing credentials across applications.** One compromised app can affect the entire integration. Separate keys/tokens per app and environment.

**Failing to restrict network egress.** SDKs can contact unexpected endpoints. Inventory destinations and apply appropriate allowlists.

**Not evaluating vendors/subprocessors.** Data may be forwarded or stored in other regions. Review terms, data flows, and retention.

**Lacking a kill switch or removal plan.** When a vendor is compromised, organizations struggle to halt collection rapidly. Prepare disable, revoke, and decommission runbooks.

**Scanning only when adding the SDK.** New CVEs and vendor advisories appear post-release. Monitor versions and rescan periodically.

**Removing imports while leaving binaries and credentials behind.** SDKs may remain in bundles, native libraries, or transitive dependencies. Verify final artifacts and revoke credentials.

## 29. Third-party SDK review workflow

A review cycle can follow this sequence:

1. List direct/transitive SDKs across applications, services, plugins, and build tooling.
2. Record vendor, purpose, owner, package source, version, digest, and platform.
3. Verify maintainers, release channels, signatures, provenance, and SBOMs.
4. Map the dependency graph and identify build-time/runtime components.
5. Review permissions, capabilities, API scopes, and credentials.
6. Classify data read, generated, stored, and sent by the SDK; check consent and retention.
7. Inventory endpoints, TLS, redirects, remote configs, and dynamic code.
8. Review vendor security contact, advisories, subprocessors, licenses, and support lifecycle.
9. Check CI isolation, lockfiles, caches, scanning, and provenance.
10. Compare runtime behavior against baselines: network, data events, permissions, and resource usage.
11. Evaluate vulnerabilities, exceptions, updates, rollbacks, kill switches, and removal plans.
12. Perform controlled tests using synthetic data and granted identities.
13. Record findings, evidence, owners, priorities, and remediation deadlines.
14. Update the attack surface inventory whenever SDKs, versions, permissions, endpoints, or data purposes change.

Every SDK needs an owner, purpose, version, source, digest, permissions, data categories, endpoints, credentials, vendor contact, support status, scan/provenance evidence, and removal plan. When the inventory connects to SBOMs, build records, and runtime telemetry, an organization can trace an SDK from its release source to running applications and assess blast radius when a vendor or package is compromised.

## Conclusion

Third-party SDKs extend application functionality while bringing external vendor code, runtime privileges, data flows, and update channels inside organizational trust boundaries. Securing SDKs requires inventorying direct/transitive dependencies; verifying vendors, package sources, digests, signatures, and provenance; limiting permissions, API scopes, and data; controlling telemetry, network endpoints, remote configs, and dynamic code; protecting credentials and CI/CD; tracking vulnerabilities, licenses, and vendor lifecycles; and preparing staged updates, rollbacks, kill switches, and removal. Reviews must cover runtime behavior and actually transmitted data, not merely APIs called in source code. When the SDK inventory links with SBOMs, build evidence, and monitoring, organizations can detect unexpected changes and contain the impact of software supply chain incidents.

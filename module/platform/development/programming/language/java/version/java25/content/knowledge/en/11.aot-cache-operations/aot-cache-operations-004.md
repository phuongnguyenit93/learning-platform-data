# Managing Provenance, Access Permissions, and Sensitive Data of Cache Artifacts

> **Chapter:** AOT Operations  
> **Module:** `JAVA_VERSION_JAVA25` — Java 25 features applicable in modern development, including compact source files, module imports, flexible constructor bodies, `ScopedValue`, Key Derivation Function API, AOT cache, and JFR observability.  
> **Focus:** Building, storing, verifying, and releasing an AOT cache file as a software artifact; controlling who creates/reads/replaces the cache, what data can enter the cache, and how to respond if the cache is exposed or tampered with.

## 1. Why Must an AOT Cache Be Governed as a Release Artifact?

An AOT cache is typically generated in CI or during application packaging, and then loaded by the JVM in the deployment environment. It is not a harmless temporary file merely because its primary goal is accelerating startup.

In Java 25, an AOT cache can contain class metadata, eligible archived heap objects, and method profiling information for optimization. Stored objects can originate from what the application initialized during the training run. Consequently, the cache can reveal internal structure, class names, library details, and in some application designs, data held within archivable objects. **One must neither assume the entire heap or every object in training is saved**, nor assume the cache file is guaranteed to contain no sensitive data. [Oracle JDK 25 `java` command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)

An uncontrolled cache release can create several issues:

- A cache is built from a different commit or library set than the running application.
- The `.aot` file is replaced in the artifact registry or an image layer without detection.
- Users without deployment privileges can overwrite the cache file on the runtime host.
- Training inadvertently loads tokens, passwords, customer data, or secret configurations into potentially archivable objects.
- A cache is shared across dev, staging, and production despite differences in classpath, JDK, or platform.
- A stale cache continues to be deployed after the application or libraries have changed.
- `.aotconfig` files, training logs, or old caches remain in the CI workspace after the pipeline finishes.

**The governance objective** is to ensure every cache has verifiable provenance, is protected throughout its lifecycle, is used only with a compatible application, and does not carry data that artifact recipients are not authorized to read.

## 2. What Does an AOT Cache Contain and Why Review Sensitive Data?

The AOT cache was introduced in JDK 24 via JEP 483. Java 25 continues supporting this workflow and adds method profiling via JEP 515. The JVM can use the cache to reduce startup work and let the JIT start with profiling data collected during training.

A cache can contain the following data groups:

| Data group | Purpose | Security perspective |
|---|---|---|
| Classes and related metadata | Support class loading/linking | Can reveal package names, classes, application structure, and dependencies |
| Eligible archived heap objects | Reuse certain pre-prepared objects | Must review whether objects retain strings, configs, or sensitive data |
| Method execution profiles | Give the JIT information on executed methods | Can reveal processing paths, usage levels, and workload characteristics |
| Other JDK-specific AOT optimizations | Support appropriate runtime optimizations | Specific contents depend on JDK release and implementation |

The AOT cache **is not a heap dump** and is not a snapshot of the entire process. The JVM only stores artifacts eligible under the AOT mechanism. However, if the application loads secrets into static fields or long-lived objects during training, the development team must assess whether those values could appear in archived objects rather than assuming the cache holds only benign bytecode.

### 2.1. Data that should not appear in training

Do not use real production data to create a cache without approved justification. In particular, avoid:

- Passwords, API keys, access tokens, refresh tokens, private keys, and database credentials.
- Login session cookies, session IDs, or user authentication information.
- Personal data, payment information, customer records, or confidential business payloads.
- Connection strings containing usernames/passwords or internal URLs with embedded credentials.
- Secrets loaded from environment variables and retained in static singletons or internal caches.
- Test data copied verbatim from production without de-identification.

Use synthetic data, dedicated training service accounts with least privilege, mock endpoints, or test doubles. If training needs to connect to a database/cache/message broker to initialize code paths, issue short-lived credentials and restrict network egress; do not use production credentials with write/delete permissions.

### 2.2. Training runs can trigger unintended connections

With Spring Boot, `-Dspring.context.exit=onRefresh` causes the application to exit after `ApplicationContext` refresh. However, bean creation and initialization callbacks can trigger database or external service access before the application begins its normal lifecycle. Spring Boot recommends adjusting the training configuration to avoid unnecessary remote interactions. [Spring Boot — Preventing Remote Services Interaction During the Training Run](https://docs.spring.io/spring-boot/how-to/aot-cache.html)

Separate the training configuration, for example:

```text
application.yml
application-aot-training.yml
```

In the training profile:

- Use mock endpoints or local containers instead of production systems.
- Do not enable jobs that send emails, process payments, publish messages, or sync real data.
- Do not place production secrets in `JAVA_TOOL_OPTIONS`, `JDK_AOT_VM_OPTIONS`, or configuration files.
- Restrict the runner's network access.
- Document which external services training actually needs to call.
- Clean up temporary data and credentials after the cache is created.

## 3. Threat Model for `.aot` Artifacts

Cache governance begins by identifying the assets to protect, the actors who can interact with them, and the consequences if controls fail.

| Asset | Threat | Impact |
|---|---|---|
| `.aot` file | Unauthorized read | Exposure of internal structure or potentially archived data |
| `.aot` file | Modification/replacement | Runtime receives an unauthenticated, incompatible, or tampered artifact |
| `.aotconfig` file | Accessed or retained too long | Exposure of training, classpath, and build configuration metadata |
| Training environment | Runner has overly broad privileges or connects to production | Real data/secrets enter training, unintended side effects |
| Artifact registry | Unrestricted push/pull permissions | Unauthorized actor replaces caches or downloads artifacts |
| Release manifest | Hash/provenance not verified | Cannot prove the cache belongs to the exact application |
| Container image | Cache remains in an old layer or image is unsigned | Old cache could still be retrieved even after a new file replaces it |
| Runtime filesystem | Application user has write access to cache | Cache can be altered after image approval |

### 3.1. Trust boundaries

A release pipeline can be divided into trust boundaries:

```mermaid
flowchart LR
    A["Source + dependency lock"] --> B["CI build runner"]
    B --> C["Training environment"]
    C --> D["AOT assembly"]
    D --> E["Cache + manifest + signature"]
    E --> F["Artifact registry"]
    F --> G["Deployment controller"]
    G --> H["Runtime JVM"]
    H --> I["Read-only cache"]
```

Each boundary needs clear answers:

- Who is authorized to trigger training?
- Who is authorized to change dependencies or JVM options?
- Who signs artifacts and who verifies signatures?
- Which secrets can the runner access?
- Which paths can the runtime identity read and write?
- Who has permission to replace images or caches in the registry?
- How is a released cache revoked?

### 3.2. Distinguishing compatibility from authenticity

The JVM verifies AOT cache compatibility with the application, JDK release, OS/CPU, and certain JVM options. If the cache is missing, inaccessible, or incompatible, loading may fail. `auto` mode lets the JVM continue running without the cache; `on` mode stops immediately if the cache cannot be loaded. [Oracle JDK 25 — AOT Cache options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)

Those checks **do not replace provenance verification**:

- Successful cache loading does not prove the file was built by trusted CI.
- A compatible cache does not prove it belongs to an approved release.
- A file with a checksum does not prove the checksum came from a trusted source.
- A valid signature only proves the artifact was signed by that identity; policy must still verify whether that identity is authorized to release.

Therefore, combine JVM compatibility checks with provenance, hashes, signatures, access controls, and release approval workflows.

## 4. Cache Provenance: Recording the Exact Application, JDK, and Training Run

An AOT cache is tied to the application (classpath, JAR, or module path), JDK release, OS, and CPU architecture. Changing any of these requires recreating the cache. With Spring Boot extracted JARs, classpath order and JAR timestamps must also be preserved for the cache to function properly. [Oracle JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) · [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html)

A manifest accompanying the cache should record at least:

| Field | Example | Purpose |
|---|---|---|
| Application name/version | `orders-service`, `2.8.1` | Identify release |
| Source revision | Git commit SHA | Trace back to source |
| Application artifact digest | SHA-256 of JAR/image | Prove which artifact the cache accompanies |
| AOT cache digest | SHA-256 of `.aot` | Verify exact cache file |
| JDK vendor/build | Vendor, `25.0.x+build` | Identify runtime that created the cache |
| OS/CPU architecture | Linux x86_64 | Verify platform |
| Classpath/module path | JAR list and order | Reproduce training conditions |
| Training profile | `aot-training` | Identify runtime configuration |
| Training workload revision | Version of test/load harness | Explain method profiles |
| Builder identity | CI workflow/runner identity | Identify who created it |
| Build timestamp | UTC timestamp | Support audits and incident response |

Illustrative manifest example:

```json
{
  "schemaVersion": 1,
  "application": {
    "name": "orders-service",
    "version": "2.8.1",
    "sourceRevision": "4f6c1b8...",
    "artifactSha256": "..."
  },
  "aotCache": {
    "file": "orders.aot",
    "sha256": "..."
  },
  "runtime": {
    "vendor": "Example OpenJDK distribution",
    "version": "25.0.x+build",
    "os": "linux",
    "architecture": "x86_64"
  },
  "training": {
    "profile": "aot-training",
    "workloadRevision": "training-suite-12",
    "dataset": "synthetic-orders-v4"
  },
  "builder": {
    "workflow": "release/orders-service",
    "runId": "..."
  },
  "createdAt": "2026-11-27T00:00:00Z"
}
```

This is an illustrative internal schema, not a JVM-prescribed manifest format. You may also store an SBOM and build provenance per organizational standards. The manifest should not contain secrets, tokens, request payloads, or customer data.

### 4.1. Hashes must be generated after assembly

The proper workflow is:

1. Build the application artifact.
2. Train and assemble the AOT cache from that exact artifact.
3. Compute the digests of the application artifact and the generated cache.
4. Create the manifest linking both digests with environment metadata.
5. Sign the cache/manifest or container image per supply chain policy.
6. Push the verified artifact set to the registry.

Do not generate a manifest from an old cache file and then overwrite it with a new cache. Do not reuse a checksum from a previous build simply because the filename has not changed.

## 5. Isolating the Training Run and Minimizing Data Allowed into the Cache

The training run should execute in an environment with lower privileges than production. The goal is to load sufficient classes and exercise representative workflows, not to replicate the full operational configuration or real data.

### 5.1. Separating the training profile

Example using a Spring Boot extracted executable JAR:

```bash
java -Djarmode=tools -jar orders.jar extract --destination application
cd application

umask 077
java -XX:AOTCacheOutput=orders.aot \
     -Dspring.profiles.active=aot-training \
     -jar orders.jar
```

This is a general training example. If you only want to build a cache for startup, you can use `-Dspring.context.exit=onRefresh`; if you want more representative method profiles in Java 25, run safe business workloads while the training process is active and then stop gracefully. Spring Boot requires using the extracted form when using an AOT cache with an executable JAR. [Spring Boot — AOT Cache](https://docs.spring.io/spring-boot/reference/packaging/aot-cache.html)

The `aot-training` profile should:

- Replace databases, message brokers, email, payment, and HTTP dependencies with test instances or appropriate stubs.
- Disable schedulers, data-sending jobs, and tasks with real side effects.
- Use version-pinned synthetic data for reproducibility.
- Use dedicated, short-lived credentials with read-only permissions or write access restricted to a test area.
- Avoid passing all production environment variables into training.
- Avoid writing secrets, tokens, payloads, or PII to console logs or test reports.
- Enforce timeouts and CPU/RAM/network quotas on the runner.

### 5.2. Controlling external service connections

For CI runners, prefer blocking outbound network access by default and opening only necessary endpoints. If training does not need a real database, do not grant routes or credentials to the production database. If integration testing is needed, use a dedicated staging database with synthetic data and restricted permissions.

A training configuration may initialize the Spring context and instantiate singletons, yet still invoke remote services via constructors or `@PostConstruct`. Therefore, check bean side effects during startup. Simply adding `spring.context.exit=onRefresh` does not automatically prevent external connections.

### 5.3. Managing temporary files and AOT configuration

When separating training and assembly, `.aotconfig` is intermediate data written in the record step and read in the create step. Protect this file while the pipeline runs, exclude it from public artifacts if unnecessary, and delete it from the workspace after assembly when no longer needed for diagnostics.

```bash
java -XX:AOTMode=record \
     -XX:AOTConfiguration=orders.aotconfig \
     -Dspring.profiles.active=aot-training \
     -jar orders.jar

java -XX:AOTMode=create \
     -XX:AOTConfiguration=orders.aotconfig \
     -XX:AOTCache=orders.aot \
     -jar orders.jar

rm -f orders.aotconfig
```

The record and create phases must use the same classpath and compatible runtime. For simpler Java 25 workflows, `-XX:AOTCacheOutput=orders.aot` can be used; there is no need to maintain a separate `.aotconfig` file if the pipeline does not need to split the two steps. [Oracle JDK 25 — AOT modes](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)

## 6. Read/Write Access Control Following Least Privilege

Separate permissions across three identity groups:

| Identity | Required permissions | Should not have |
|---|---|---|
| CI training/assembly | Read source/dependencies, write cache to workspace, upload signed artifacts | Production login rights, reading production secrets, modifying published releases |
| Release publisher | Read created artifacts, sign and publish new versions | Permission to modify files in the runtime filesystem |
| Runtime service account | Read application and cache, execute JVM | Permission to overwrite cache, push to registry, sign artifacts, or modify images |

### 6.1. File permissions on Linux/containers

The following example sets the cache directory owner to `root`, group `app`, granting read-only file access to the group:

```bash
install -d -o root -g app -m 0750 /opt/orders/cache
install -o root -g app -m 0440 orders.aot /opt/orders/cache/orders.aot
```

- `0750` grants owner read/write/traverse, group read/traverse, and no access to other users.
- `0440` grants owner/group read access, denying write access to the runtime user.
- The runtime process must belong to group `app` to read the cache.
- Do not grant `0777`, and do not place the cache in a shared temporary directory writable by other users.

This is a POSIX example; adjust owner/group according to the actual image and deployment platform. On Windows, apply equivalent ACLs: the service identity receives Read-only permission, while Administrators or the release identity hold permission to replace the file.

### 6.2. Packaging the cache in an immutable container image

Illustrative Dockerfile example:

```dockerfile
RUN install -d -o root -g 10001 -m 0750 /opt/orders/cache

COPY --chown=0:10001 --chmod=0440 orders.aot \
    /opt/orders/cache/orders.aot

USER 10001:10001

ENTRYPOINT ["java", \
  "-XX:AOTCache=/opt/orders/cache/orders.aot", \
  "-jar", "/opt/orders/orders.jar"]
```

The image runs as a non-root user; the cache is mounted/packaged read-only via filesystem permissions. In Kubernetes, a read-only root filesystem can be enabled, without mounting a writable volume over the cache directory. If the cache is mounted from a separate volume, the volume should be read-only and its source strictly controlled.

**Do not modify the cache inside a running container.** When a new cache is needed, build a new image/release and deploy by digest; this ensures each instance uses the exact application–cache pair.

### 6.3. Access control in the artifact registry

- Only the CI release identity may push to cache/release repositories.
- Runtime/deployment identities may only pull.
- Separate read/write permissions by environment; developers should not have write access to production repositories by default.
- Use immutable tags or deploy by image digest, rather than relying on the `latest` tag.
- Enable audit logging for pull, push, delete, and policy changes.
- Limit retention of temporary artifacts and clean up CI workspaces after jobs finish.

If `.aot` is released separately rather than inside the image, the registry must store caches keyed by application version/digest and platform. Do not use a mutable path like `orders/current.aot` across multiple concurrent releases.

## 7. Verifying Integrity and Signatures Before Use

### 7.1. Checksums detect modifications, but do not authenticate the source

Example of generating a checksum manifest after cache completion:

```bash
sha256sum orders.jar orders.aot > SHA256SUMS
```

When receiving the artifact:

```bash
sha256sum -c SHA256SUMS
```

If a single byte of the JAR or cache changes, the check will fail. However, if an attacker can replace both the files and `SHA256SUMS`, the checksum no longer proves origin. Therefore, the manifest must be signed or attached to build provenance/attestation verified against a trusted builder identity.

### 7.2. Signing the manifest with Sigstore Cosign

One approach is signing the checksum file containing digests of both the application and the cache:

```bash
cosign sign-blob SHA256SUMS \
    --bundle SHA256SUMS.sigstore.json
```

At verification time, check against the authorized CI release identity:

```bash
cosign verify-blob SHA256SUMS \
    --bundle SHA256SUMS.sigstore.json \
    --certificate-identity="https://ci.example.com/workflows/release.yml@refs/heads/main" \
    --certificate-oidc-issuer="https://issuer.example.com"

sha256sum -c SHA256SUMS
```

The identity/issuer values above are placeholders; replace them with the actual OIDC identity of your build system. Only accept signer identities approved by policy. [Sigstore — Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/)

If the cache is inside a container image, you can sign the image by digest and verify the signature before deployment. If the cache is a separate file, sign the manifest or the `.aot` file itself, while verifying the manifest binds the cache to the exact JAR and platform.

### 7.3. Combining build provenance and SBOM

Provenance describes which source, when, by which builder, and with which dependencies an artifact was created. SLSA Build Provenance provides a model for recording that information as an attestation. [SLSA — Build Provenance](https://slsa.dev/spec/v1.1/build-provenance)

For an AOT cache, provenance should link:

- Source revision and dependency lock.
- JAR/image digest.
- `.aot` digest.
- JDK vendor/release/build, OS, and CPU architecture.
- Classpath/module path along with order.
- Training profile, workload revision, and builder identity.
- Critical JVM options affecting compatibility.

An SBOM describes the application's libraries and dependencies; provenance describes the artifact creation process. The two documents complement one another and do not replace signatures or access controls.

**Note:** signatures verify origin and integrity; they do not encrypt the file. If a cache is considered confidential data, storage/registries and transit channels must still be protected using platform encryption mechanisms.

## 8. Integrating Provenance and Signatures into CI/CD

The pipeline should create the cache alongside the application release, rather than creating a cache on a developer machine and uploading it to production. The build pipeline is where source, dependencies, JDK, platform, and training workload can be accurately recorded.

### 8.1. Reference pipeline

```mermaid
flowchart TD
    A["Checkout commit + lock dependencies"] --> B["Build application artifact"]
    B --> C["Create isolated training environment"]
    C --> D["Training workload using synthetic data"]
    D --> E["Assembly AOT cache"]
    E --> F["Compute digests: JAR + cache"]
    F --> G["Create manifest + SBOM + provenance"]
    G --> H["Sign artifact/manifest"]
    H --> I["Push to immutable registry"]
    I --> J["Verify signature + provenance"]
    J --> K["Deploy image by digest"]
    K --> L["Runtime reads cache read-only"]
```

A pipeline can separate responsibilities:

1. Build identity only has permission to read source/dependencies and write to the build workspace.
2. Training identity runs the isolated profile without access to production secrets.
3. Release identity generates the manifest, signs, and publishes artifacts.
4. Deployment controller verifies the signer, digest, and policy before deploying.
5. Runtime identity only pulls images or reads caches mounted read-only.

Do not grant a single credential permission to build, sign, push, and deploy to production across all steps. Separation of duties limits the blast radius if a runner or job is compromised.

### 8.2. Using Spring Boot Buildpacks

Spring Boot supports building images with an AOT cache via Cloud Native Buildpacks. With Java 25 or later, you can enable:

```bash
BP_JVM_AOTCACHE_ENABLED=true
```

The buildpack performs training, saves the cache into the image, and uses the cache on launch. Training-specific options can be passed via `TRAINING_RUN_JAVA_TOOL_OPTIONS`; treat this as configuration affecting the cache and do not place secrets or tokens in this variable. [Spring Boot — AOT Cache with Buildpacks](https://docs.spring.io/spring-boot/how-to/aot-cache.html)

If using Buildpacks:

- Verify the selected builder/buildpack version and JDK vendor/build.
- Record the final image digest; do not deploy using mutable tags.
- Inspect training logs to confirm the right profile ran and no production services were called.
- Ensure the cache and application reside in the same release image.
- Sign the image after the build completes, then verify the signature before deploying.

### 8.3. Using a custom Dockerfile

If writing a custom Dockerfile, create the cache in the same pipeline and the same extracted layout that runtime will use. Do not take an `.aot` file from a builder image with a different OS/CPU and copy it into the current runtime image without checking compatibility.

A good pattern is building the cache in the builder stage (or runtime stage), copying the exact file to the runtime stage, setting owner/group and read-only mode, and signing the **final image**. Retain training metadata in provenance rather than necessarily embedding `.aotconfig` in the image.

## 9. Pre-Deployment Verification Workflow

Before promoting a cache to production, check in order:

| Gate | Question | Evidence |
|---|---|---|
| Source | Does the cache belong to the exact released commit? | Source revision in provenance |
| Application | Does the JAR/image digest match the manifest? | `sha256sum -c` or equivalent verifier |
| Cache | Does the `.aot` digest match the manifest? | SHA-256 and signature |
| Builder | Was the cache created by an approved CI identity? | Signature, OIDC identity, SLSA provenance |
| Runtime | Are JDK release, OS, and CPU compatible? | Image/runtime metadata |
| Classpath | Are layout, JAR order, and timestamps accurate? | Build manifest and extracted layout |
| Training | Were profile and workload approved? | Training run ID, dataset revision |
| Secret | Did training use real credentials/data? | Policy check, logs, and config review |
| Permissions | Does runtime have read-only cache access? | Image filesystem/ACL scan |
| Deployment | Are app and cache deployed under the same digest? | Image digest and release record |

### 9.1. Verify signatures before the JVM loads the cache

Example in the release verification step:

```bash
cosign verify-blob SHA256SUMS \
    --bundle SHA256SUMS.sigstore.json \
    --certificate-identity="$EXPECTED_RELEASE_IDENTITY" \
    --certificate-oidc-issuer="$EXPECTED_OIDC_ISSUER"

sha256sum -c SHA256SUMS
```

Do not let `EXPECTED_RELEASE_IDENTITY` or the issuer be arbitrarily chosen from the unverified artifact itself. They must come from a trusted deployment policy. If using image signatures, verify the image digest and signer identity before the controller permits deployment.

### 9.2. JVM compatibility is an additional gate

After verifying provenance, test loading the cache in staging:

```bash
java -XX:AOTCache=orders.aot \
     -XX:AOTMode=on \
     -Xlog:aot \
     -jar orders.jar
```

`AOTMode=on` requires the JVM to load the cache; if incompatible, the JVM reports an error and stops. Use this to catch mismatches during testing. In production, `auto` is usually more suitable because the JVM can continue running without the cache if loading fails. [Oracle JDK 25 — AOT cache loading](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)

Note: `AOTMode=on` only checks cache loadability; it does not verify signatures, provenance, or artifact ownership. Complete the supply-chain verification steps beforehand.

## 10. Cache Lifecycle, Replacement, and Revocation

The cache must be treated as part of the release, sharing its lifecycle with the application.

### 10.1. When must it be recreated?

Recreate the cache whenever any of the following changes occur:

- Source code or application artifact changes.
- Dependencies are added, removed, upgraded, or replaced.
- JDK release changes; a safe policy also regenerates when changing vendor/build/patch.
- OS or CPU architecture changes.
- Classpath/module path, JAR order, or extracted layout changes.
- Critical JVM options affecting compatibility change.
- Training workload or profile changes significantly.
- Suspected presence of sensitive data or tampering in the cache.

Do not keep a cache indefinitely simply because the JVM still starts. The cache is an optimization artifact tied to the exact application and environment that created it.

### 10.2. Secret rotation and cache rotation

If a secret is only supplied at runtime after the cache is created and is not placed into archived objects, rotating the secret does not necessarily require recreating the cache. However, if training ever loaded a secret into an archivable object:

1. Rotate/revoke the secret in the source system.
2. Create a new cache from a training profile containing no secrets.
3. Verify the digest/signature of the new cache.
4. Release a new image and roll out by digest.
5. Revoke access and delete the old cache per retention policy.
6. Check image layers, CI artifact stores, build caches, and registries to locate where the old version still resides.

Do not assume deleting the `.aot` file in a new Docker layer removes its contents from earlier layers. If a sensitive cache entered an image layer, build a clean image and perform registry retention/garbage collection per platform policy.

### 10.3. Do not update caches in place

Do not overwrite `orders.aot` while it is actively used by multiple instances. Create a new artifact with its own version/digest, verify it, and release it with the corresponding application. Rollbacks must revert **both the application and cache** of the same release; do not pair an old application with a new cache.

## 11. Responding to Data Exposure or Cache Tampering Incidents

### 11.1. Suspecting the cache contains secrets

- Halt release or distribution of the suspected cache.
- Identify which training run, runner, profile, and artifact created the cache.
- Rotate/revoke secrets potentially loaded during training; prioritize high-privilege or long-lived credentials.
- Identify which registries, images, nodes, CI artifact stores, or users downloaded the cache.
- Recreate the cache using synthetic data and a fixed training configuration.
- Release a new image, delete/revoke the old artifact per retention policy, and inspect remaining layers.
- Document the incident, timeline, scope, and remediation decisions.

Do not upload `.aot` files to public analysis services or paste binary contents into tickets. If deep investigation is needed, use an internal forensic environment with restricted access.

### 11.2. Invalid signature or checksum

Do not deploy a cache when the signature is invalid, the digest mismatches, or the signer identity is outside policy. Remediation steps:

1. Quarantine the artifact and retain a copy for investigation.
2. Inspect audit logs of the registry, CI run, and signing identity.
3. Compare the manifest/provenance against the approved source revision and release.
4. Recreate the cache from a trusted pipeline if origin cannot be verified.
5. Revoke credentials or signing identities if compromise is indicated.
6. Allow deployment only once a newly verified artifact is available.

Do not "quick-fix" by generating a new checksum for a file of unknown origin. That only creates a new hash without restoring trust in the release source.

### 11.3. Disabling the cache to restore service

If the cache needs to be bypassed during an investigation, you can run the JVM without the AOT cache:

```bash
java -XX:AOTMode=off -jar orders.jar
```

Or remove `-XX:AOTCache=...` from the command line. Because the AOT cache is a performance optimization, a compliant application can still run normally without the cache. Monitor startup/latency after disabling the cache and continue investigating the root cause.

`AOTMode=auto` can automatically fall back when a cache is incompatible, but fallback does not replace the procedure for revoking a suspected artifact. If a cache is exposed or untrusted, prevent its further distribution and usage.

## 12. Common Governance Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Right cache name, wrong release | Registry uses mutable tags or overwrites files | Release by version/digest, link JAR and cache in manifest |
| Runtime cannot read cache | Wrong file owner/mode or volume ACL | Grant Read permission to runtime identity, keep Write in release pipeline |
| Cache altered after deployment | Runtime user has write permission or writable volume | Use read-only files, rootless runtime, and immutable images |
| Valid signature, wrong app artifact | Only verified signer, didn't check manifest/digest | Verify signer identity, claims, and SHA-256 of both JAR and cache |
| Training accidentally calls production API | Used production config/profile | Create training profile, mock dependencies, and enforce network egress policy |
| Secret exposed via cache artifact | Training used real credentials/data | Rotate secret, regenerate cache, and purge old version |
| Old cache persists in image registry | Deleted file in new layer while old layer remains | Build a clean image and apply registry retention/garbage collection |
| Cache rejected at JVM startup | Mismatched JDK, OS/CPU, classpath, or JVM options | Create new cache from exact runtime/platform |
| Unstable rollback startup | Mixed application and cache from different releases | Roll back the exact verified image/artifact pair |
| `AOTMode=on` prevents production startup | Fail-fast mode encountered incompatible option/agent | Test in staging; use `auto` when production needs fallback |

## 13. Hands-On Exercises and Completion Criteria

### Exercise 1 — Building a provenance manifest

An `inventory-api` service has `inventory.jar` and `inventory.aot`. Design a manifest containing source revision, JAR/cache digests, JDK vendor/build, OS/CPU, classpath, training profile, and builder identity. Explain why an unsigned hash is insufficient to verify origin.

### Exercise 2 — Training with secret exposure risk

In `@PostConstruct`, a bean reads `PAYMENT_API_TOKEN` from the environment and stores it in a static field for reuse. The training run uses the same environment variables as production. Assess the risk to archived heap objects, design a safe training profile, and describe the steps required if the cache has already been published.

### Exercise 3 — File permissions

Runtime runs as user `10001`, and the cache is created by root in the image. Propose owner/group/mode settings so runtime can read but cannot write to the cache. Explain why `chmod 777` or mounting a writable volume is inappropriate.

### Exercise 4 — Signature verification

A cache has a matching checksum, but the manifest signature was created by an identity not on the authorized release signer list. What should the deployment controller do? Why must it not be accepted just because the JVM can load the cache?

### Exercise 5 — Rollback and cache rotation

Release `2.8.1` runs JDK 25 on Linux x86_64; release `2.8.2` updates dependencies and switches to Linux ARM64. Identify which cache can be used for each release, what must be recreated, and how to roll back the exact pair.

### Exercise 6 — Incident response

An old image contains an `.aot` file that potentially stored sensitive data. The team removed the file in a new image, yet the old image remains in the registry. Draft a plan to handle old layers, rotate credentials, audit pull access, and release a clean image.

### Passing criteria

You complete this lesson when you can:

1. Explain why `.aot` is an artifact requiring protection for confidentiality, integrity, and provenance.
2. Identify sensitive data risks from archived heap objects and design training without production secrets/data.
3. Record manifests linking application digest, cache digest, JDK/platform/classpath/training workload, and builder identity.
4. Separate permissions across training, release publisher, and runtime; runtime only reads the cache.
5. Verify signatures, signer identity, provenance, and digests before deployment.
6. Package the cache in an immutable image, deploy by digest, and roll back the exact application–cache pair.
7. Identify when a cache must be regenerated, revoked, and purged.
8. Establish an incident response procedure when a cache is exposed, tampered with, or loses verifiable provenance.

### References

1. [Oracle JDK 25 — The `java` Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): cache contents, compatibility conditions, `auto`, `record`, `create`, `on`, `off` modes, and fallback behavior.
2. [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): cache architecture, training/assembly/production, and consistency across runs.
3. [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): simpler cache creation in Java 25.
4. [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): method profiles and the role of the training workload.
5. [Spring Boot — AOT Cache](https://docs.spring.io/spring-boot/reference/packaging/aot-cache.html): extracted executable JARs and caching on Java 25+.
6. [Spring Boot — AOT Cache How-to](https://docs.spring.io/spring-boot/how-to/aot-cache.html): Buildpacks and avoiding external service interactions during training.
7. [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): classpath, timestamps, training, and cache verification.
8. [SLSA — Build Provenance](https://slsa.dev/spec/v1.1/build-provenance): describing artifact source and creation process.
9. [Sigstore — Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/): verifying blob/container signatures and signer identity.

> **Current note:** This lesson focuses on the JDK 25 AOT cache and active supply-chain practices. Do not use legacy CDS guides as the primary workflow for Java 25; Spring Boot recommends the AOT cache when the runtime supports it. Hashes, signatures, provenance, file permissions, and encryption address different risks; combine them according to your system's threat model.

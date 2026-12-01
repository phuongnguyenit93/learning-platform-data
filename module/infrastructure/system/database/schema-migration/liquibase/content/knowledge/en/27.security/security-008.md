# Controlling Supply Chain Security for Libraries, Extensions, and Container Images

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we learn how to manage schema and data changes using Liquibase with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. In the **Security** chapter, controlling the supply chain of libraries, extensions, and container images ensures the migration process runs only verified components with clear provenance, updated according to security policies.

A Liquibase runner has permission to read database credentials and execute DDL/DML. Consequently, a tampered library, JDBC driver, extension, installation script, or image can leak secrets, alter schemas, read data, or exfiltrate information. Even a carefully reviewed changelog can be executed inside a compromised runtime if dependencies or container images are untrusted.

The goal is to control the entire chain from source code to execution environment:

1. Source dependencies and images solely from approved origins.
2. Pin versions and verify the integrity of both direct and transitive dependencies.
3. Check vulnerabilities, licenses, and build provenance.
4. Generate SBOMs, provenance, and signatures for artifacts.
5. Package Liquibase alongside extensions/JDBC drivers inside immutable images.
6. Deploy only verified artifacts, with minimal secrets and database permissions.

## 1. The Software Supply Chain of a Migration

A production migration typically traverses multiple components:

~~~text
Source repository
  | changelogs, SQL, extension source, build config
  v
Build system
  | Maven/Gradle, plugins, dependency resolver
  v
Package repository
  | Liquibase core, JDBC driver, extensions, libraries
  v
Build artifact
  | migration bundle / JAR / container image
  v
Security checks
  | tests, SCA, SBOM, provenance, signature
  v
Artifact registry
  | immutable version + digest
  v
CI/CD deployment runner
  | verify signature + policy + secret injection
  v
Liquibase process
  | changelogs + extensions + JDBC driver
  v
Target database
  | DATABASECHANGELOG + schema + data
~~~

Every arrow represents a trust boundary. If a build agent pulls the wrong package, a registry permits overwriting artifacts, an image tag shifts to new content, or a runner receives secrets from an untrusted pull request, changelog review controls alone cannot protect the system.

### 1.1. Which Components Can Impact the Database?

| Component | Role | Risk If Tampered |
|---|---|---|
| Liquibase core/CLI | Reads changelogs, coordinates changesets, records metadata | Alters how migrations are interpreted or executed |
| JDBC driver | Opens connections and sends commands to the DBMS | Reads/writes data, abuses connections, or triggers unintended behavior |
| Liquibase extension | Adds change types, preconditions, parsers, or executors | Runs custom code inside the migration process |
| Transitive libraries | Support runtime and extensions | Vulnerabilities or unwanted behavior pulled in indirectly |
| Build plugins/actions | Resolve, compile, package, scan, or publish | Can read secrets, alter artifacts, or publish rogue packages |
| Container base image | Provides OS/JRE/base tools | May contain malicious binaries or OS vulnerabilities |
| Changelogs and SQL | Describe database changes | Can destroy data or grant overly broad permissions |
| Deployment runner | Supplies secrets and environment connectivity | Can leak credentials or target the wrong environment |

An extension loaded in the same JVM as Liquibase typically holds the permissions of that process. Never treat an extension as passive data configuration. Review and verify it as executable library code with access to the filesystem, network, environment, and database connections granted to the runner.

## 2. Defining Trust Boundaries and Threat Model

Before choosing scanning tools, identify the assets to protect and potential threat actors.

**Critical assets:**

- Migration and runtime database credentials.
- Data, schemas, metadata, and audit history.
- Changelogs, SQL, CSVs, and release artifacts.
- Artifact signing keys, registry tokens, and CI/CD secrets.
- Build agents, container registries, and deployment runners.
- Integrity of `DATABASECHANGELOG` and changeset contents.

**Scenarios to account for:**

- Typosquatted packages with names closely resembling real dependencies.
- Transitive dependencies containing CVEs or replaced by malicious versions.
- Misconfigured or compromised repository proxies.
- Build plugins/actions downloading unreviewed scripts.
- New extensions with permissions to read credentials or make outbound network calls.
- Image tags overwritten after staging testing passed.
- Pull requests from forks able to read pipeline secrets.
- Artifacts published without SBOMs/provenance or signatures.
- Runners granted Docker socket access, host mounts, or unnecessary root privileges.
- Logs containing URLs, usernames, passwords, SQL literals, or sensitive data.

### 2.1. Assessing by Impact Potential

Not every vulnerability in a dependency carries equal risk. Examine:

- Is the dependency actually included in the migration runtime?
- Is the affected code path invoked by Liquibase or an extension?
- What network egress does the runner have?
- On which databases does the credential hold DDL privileges?
- Does the artifact run in production or only in testing?
- Are there public exploits, exploitation conditions, and mitigations?
- Can it be upgraded without altering migration behavior?

Exploitability analysis helps prioritize remediation, yet must never be used to dismiss severe vulnerabilities in high-privilege components.

## 3. Managing Liquibase Dependencies

An application or migration runner may depend on:

- Liquibase core or CLI.
- JDBC drivers matching the DBMS.
- Official or internal extensions.
- Logging, YAML/XML parser, and utility libraries.
- Build, testing, and packaging plugins.
- Java runtime and OS system libraries inside containers.

Inventory the actual runtime dependency list rather than only reading direct dependency declarations. A library can enter through multiple transitive paths.

### 3.1. Pinning Exact Versions

Never use dynamic versions such as `latest`, release ranges, or `SNAPSHOT` in production migration runtimes. Maven example:

~~~xml
<properties>
    <liquibase.version>PINNED_LIQUIBASE_VERSION</liquibase.version>
    <jdbc.driver.version>PINNED_DRIVER_VERSION</jdbc.driver.version>
    <custom.extension.version>PINNED_EXTENSION_VERSION</custom.extension.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.liquibase</groupId>
        <artifactId>liquibase-core</artifactId>
        <version>PINNED_LIQUIBASE_VERSION</version>
    </dependency>

    <dependency>
        <groupId>com.example.database</groupId>
        <artifactId>database-jdbc-driver</artifactId>
        <version>PINNED_DRIVER_VERSION</version>
    </dependency>

    <dependency>
        <groupId>com.example.liquibase</groupId>
        <artifactId>approved-liquibase-extension</artifactId>
        <version>PINNED_EXTENSION_VERSION</version>
    </dependency>
</dependencies>
~~~

The `groupId`, `artifactId`, and version values above are placeholders; substitute real approved packages. Never copy an unowned dependency into a project simply because it quickly solves one change type.

Version pinning makes builds more reproducible, yet is not enough on its own: the same package coordinates can still have their contents replaced if a repository allows overwrites. Combine pinning with checksum verification, repository policies, and artifact immutability.

### 3.2. Locking Transitive Dependencies

The dependency graph must be recorded and verified. Use lockfiles or dependency locking/verification mechanisms supported by your build tool to record resolved transitive versions.

Guiding principles:

- Every runtime dependency has a fixed version.
- Transitive dependencies have lock/verification metadata.
- Graph changes are reviewed in pull requests.
- Never auto-update the entire graph during an emergency migration release.
- Unused dependencies are excluded from runtime packages.
- Build plugins are locked and controlled like runtime dependencies.

Pinning only `liquibase-core` while letting a parser or transitive extension pick the latest version still allows artifacts to change between two builds.

### 3.3. Avoiding Dependency Confusion and Typosquatting

Before adding a new package, verify:

- Does the namespace/groupId belong to the expected publisher?
- Is the release repository an official source or an organization-controlled proxy?
- Are package name, website, source repository, and release history consistent?
- Has the package been abandoned or changed ownership?
- Does an equivalent organization-approved dependency already exist?
- Does the package request unnecessary permissions or network access?

Never adopt a package solely based on search results or a name similar to a familiar extension.

## 4. Use Only Approved Dependency Repositories

Builds should fetch packages from managed proxy repositories or internal registries rather than allowing every runner unrestricted Internet access.

A repository policy can:

- Allowlist required Maven/NuGet/npm repositories or registries.
- Block unknown repositories and out-of-policy mirrors.
- Cache verified packages.
- Log publishers, coordinates, versions, and checksums.
- Block `SNAPSHOT` packages or dynamic versions in releases.
- Scan packages before admitting them into internal repositories.
- Restrict who can publish/overwrite artifacts.
- Enforce a quarantine workflow when suspicious packages are detected.

### 4.1. Repository Proxies Do Not Automatically Guarantee Safety

A proxy that blindly forwards every package from the Internet can still cache malicious packages. Control upstreams, publish rights, checksums, scanning, and approval workflows.

Never allow developers or build agents to add arbitrary repository URLs to release configurations without review. An untrusted repository can serve a package at the same coordinates as a desired package if resolution precedence is uncontrolled.

### 4.2. Separating Read and Publish Permissions

Ordinary build jobs need only read access to dependencies. Only approved release jobs should publish artifacts. Use separate tokens per function, with minimal scope and short lifetimes where registries support them.

Never share a single token with read, write, and delete permissions across all packages for every developer and pipeline.

## 5. Verifying Dependency Integrity

Checksums detect when a package's contents differ from approved contents. The checksum source must be trustworthy; downloading both a package and its checksum from the same compromised origin provides no independent assurance.

Controls:

- Dependency verification metadata reviewed and committed in source control.
- Internal repositories storing verified checksums.
- Package signatures verified when publishers provide verifiable signatures.
- Failing builds on checksum mismatches.
- Requiring review and clear justification for checksum updates.
- Never auto-accepting new checksums when downloads fail.

### 5.1. Artifact Checksums Differ from Liquibase Checksums

Distinguish between two types of checksums:

| Type | Target Checked | Purpose |
|---|---|---|
| Dependency/artifact checksum | JAR, extension, driver, image, or bundle | Verifies package contents match the approved artifact |
| Liquibase changeset checksum | Changeset content as calculated by Liquibase | Detects when historical changesets were modified |

A Liquibase checksum does not prove a JDBC driver or container image is safe. Conversely, a valid image digest does not prove the SQL in a changelog is business-safe. Both layers require control.

### 5.2. Never Use `clear-checksums` to Fix Supply Chain Errors

If a checksum mismatch appears after dependencies, Liquibase versions, or resources change, investigate artifact provenance and changeset history. Never run `clear-checksums` simply to silence warnings.

`clear-checksums` causes Liquibase to recalculate checksums for already-deployed changesets. It does not verify that a new package is trustworthy and cannot fix a tampered artifact. Use it only with a dedicated engineering plan, review, and corresponding evidence.

## 6. Controlling Liquibase Extensions

Extensions can supply custom change types, preconditions, parsers, snapshot generators, database support, or executors. They expand Liquibase's capabilities while also expanding the attack surface.

### 6.1. Why Do Extensions Require Strict Review?

Extensions typically load inside the Liquibase process. Their code can:

- Read environment variables or system properties.
- Access files and directories containing changelogs.
- Open network connections.
- Read database configuration details.
- Execute SQL or construct statements.
- Log data that they process.
- Alter how Liquibase parses or executes changesets.

Therefore, extensions must be evaluated like application code holding migration privileges, not merely as configuration files.

### 6.2. Extension Allowlist

Maintain a registry of approved extensions:

| Field | Details to Record |
|---|---|
| Name/package | Exact artifact coordinates |
| Publisher | Verified publishing organization/individual |
| Version | Pinned version |
| Digest/checksum | Verified package fingerprint |
| Source repository | Source URL and corresponding commit/tag |
| Functionality | Provided change types/preconditions/executors |
| Required permissions | Filesystem/network/database access |
| Approver | Technical and security owners |
| Review date | Timestamp of most recent review |
| Status | Approved, deprecated, or blocked |

Disallow automatically loading new extensions just because a JAR appears in a `lib` directory. Extension discovery via Java service loaders or similar mechanisms must be governed by package and classpath controls.

### 6.3. Writing Internal Extensions

If an extension must be authored internally:

- Store source code in a protected repository.
- Require pull request reviews from people knowledgeable in Liquibase and security.
- Write unit/integration tests verifying generated SQL and failure behavior.
- Never read secrets or make network calls without clear justification.
- Never execute shell commands from changelog data.
- Never concatenate SQL strings from unvalidated input.
- Handle exceptions safely without logging credentials.
- Build artifacts with versions, SBOMs, digests, and signatures.
- Assign an owner and dependency update plan.

Never treat an internal extension as implicitly trustworthy. It still requires the same controls as external packages.

### 6.4. Evaluating Compatibility When Upgrading Extensions

Upgrading an extension version can alter generated SQL, parser behavior, or precondition evaluation. Before upgrading:

1. Read release notes and breaking changes.
2. Compare dependency graphs and vulnerability findings.
3. Run tests against a representative database.
4. Inspect `update-sql`.
5. Test historical changesets against a database copy.
6. Verify rollbacks/forward-fixes.
7. Build a new image and re-scan.
8. Promote the exact tested artifact.

Avoid upgrading Liquibase core, JDBC drivers, and multiple extensions simultaneously when changes can be separated to ease root-cause isolation.

## 7. Managing JDBC Drivers and Database Clients

The JDBC driver is a critical execution component because it receives credentials, opens connections, and transmits statements to the DBMS.

Policies should include:

- Selecting drivers from trusted publishers and repositories.
- Pinning versions aligned with supported DBMS versions.
- Reviewing CVEs and release notes.
- Enforcing TLS certificate validation and hostname verification.
- Never enabling trust-all certificate modes in production.
- Never embedding credentials in JDBC URLs or logs.
- Excluding unused drivers from packaging.
- Testing migrations using the exact driver slated for production.

If a migration runner supports multiple DBMSs, bundle only drivers needed for the target or explicitly control the classpath. Extra drivers enlarge the attack surface and can cause classloading conflicts.

### 7.1. TLS and Database Connections

Migration connections must verify database identity over TLS per DBMS/driver configuration. Avoid disabling certificate or hostname verification as a quick fix for connection failures.

Credentials should be fetched from a secret manager or an appropriate workload identity mechanism. When logging errors, redact JDBC URLs and parameters that may contain usernames, passwords, tokens, or internal details.

## 8. Vulnerability Analysis and Dependency Updates

SCA (Software Composition Analysis) checks resolved dependencies against vulnerability databases and license policies. Scan application dependencies, migration runtimes, extensions, and images alike.

### 8.1. When to Scan

- When pull requests modify dependencies.
- When building release artifacts.
- On a recurring schedule even when source code has not changed.
- When new CVEs affect currently used dependencies.
- Prior to promoting an image to production.
- When upgrading the Java runtime, Liquibase, JDBC drivers, or extensions.

A package that is clean at build time can have a vulnerability disclosed weeks later. Scanning only once is insufficient for long-lived systems.

### 8.2. Prioritizing by Severity and Exploitability

When a finding arises, document:

- CVE/advisory and affected package.
- Current version and fixed version.
- Direct or transitive dependency.
- Presence inside the runtime image.
- Whether affected code paths are reachable.
- Which database/network/filesystem privileges the runner holds.
- Public exploits or signs of active exploitation.
- Available temporary mitigations.
- Owner and remediation deadline.

Never close a finding solely because a package is transitive or marked unreachable by a scanner. Document the rationale, evidence, and review expiration date.

### 8.3. Time-Bound Exceptions

If an immediate upgrade is blocked by compatibility:

- Issue an approved exception.
- Specify the exact package/version/CVE.
- Document impact and exploitation conditions.
- Tighten network/secret/privilege controls to reduce impact.
- Assign an owner, deadline, and expiration date.
- Track in dashboards.
- Open an issue to upgrade and test.

Never grant indefinite exceptions or wildcard waivers covering every CVE in a library.

### 8.4. Safe Upgrades

Upgrading dependencies is a change that requires testing, especially with Liquibase:

1. Create a branch for version updates.
2. Compare release notes, dependency trees, and CVEs.
3. Build a new artifact.
4. Run `validate` and `update-sql`.
5. Test fresh-install and upgrade paths.
6. Test on a representative DBMS/version.
7. Verify `DATABASECHANGELOG`/checksums do not shift unexpectedly.
8. Scan the SBOM and image.
9. Sign and publish the new artifact.
10. Promote that artifact across environments.

Never swap JARs directly inside a production container or patch libraries on a running runner. Build a new image with a new digest.

## 9. SBOM: Knowing Exactly What an Artifact Contains

An SBOM (Software Bill of Materials) inventories software components inside an artifact. For a Liquibase runner, the SBOM should include:

- Liquibase core/CLI and version.
- JDBC driver.
- Extensions and transitive dependencies.
- Java runtime/base image.
- OS packages inside the container.
- Additional tools or libraries.
- Licenses and publisher information where available.

Common formats include CycloneDX and SPDX. Pick the format supported by your organization's scanners, registries, and audit workflows.

### 9.1. Generating SBOMs for Both Dependencies and Containers

An SBOM generated solely from `pom.xml` can miss packages inside runtime images or OS layers. Generate/verify SBOMs from the actual built artifact and published image digest.

Reconcile:

- Declared dependencies against actual classpath dependencies.
- Presence of extension JARs inside the image.
- Exact JDBC driver version.
- Base image and OS packages listed.
- Any unexplained binaries or unfamiliar packages.
- Binding of the SBOM to the exact artifact digest.

### 9.2. Storing SBOMs Alongside Releases

Store SBOMs, digests, and provenance alongside artifacts in the registry or release management system. When a new CVE emerges, you can locate every artifact containing the affected package without guessing from current source code.

An SBOM does not prove a package is safe; it provides component visibility for scanning, investigation, and response.

## 10. Provenance and Reproducible Builds

Provenance describes which source built an artifact, by which pipeline, using which builder and dependencies, and under which process. It distinguishes artifacts built by trusted repositories/pipelines from manually uploaded files.

A provenance record should link:

- Source repository and commit.
- Build workflow and build identity.
- Builder image/version.
- Dependency lock/verification metadata.
- Non-sensitive build parameters.
- Artifact name/version/digest.
- SBOM and scan results.
- Build timestamp and triggering human/identity.
- Related test results and approvals.

### 10.1. Reproducible Builds

The goal is for identical source and locked dependencies to produce identical artifacts—or explainable differences. To move toward this goal:

- Pin toolchains and builder images.
- Pin dependencies and plugins.
- Avoid downloading unversioned scripts.
- Never use untracked environment variables to alter build output.
- Control timestamps and resource filtering.
- Use internal repositories with checksum verification.
- Persist build logs and artifact digests.

Not every JAR/container is bit-for-bit reproducible by default. Measure and document actual capabilities; never claim reproducibility without verification.

### 10.2. Attestations Do Not Replace Reviews

A build attestation proves an artifact was produced by a given workflow/identity; it does not prove changelog business correctness or absence of vulnerable dependencies. Combine source reviews, tests, SCA, SBOMs, and approvals.

## 11. Signing and Verifying Artifacts

Digital signatures verify that an artifact came from a trusted publisher/identity and that contents remained unaltered after signing.

Items that can be signed:

- JARs or migration bundles.
- Container images.
- SBOMs.
- Provenance/attestations.

Workflow:

1. Build the artifact in a trusted pipeline.
2. Compute the digest.
3. Generate the SBOM and provenance.
4. Scan and enforce policies.
5. Sign the artifact/attestation using protected keys or workload identity.
6. Publish to an immutable registry.
7. Before deployment, verify signature, signer identity, and digest.
8. Run only if all mandatory policies pass.

### 11.1. Protecting Signing Keys

- Never commit private keys to repositories.
- Restrict who can use signing identities.
- Use KMS/HSM or keyless signing with proper trust policies where supported.
- Separate build rights from release approval rights when needed.
- Maintain rotation and revocation procedures.
- Audit every signing event.
- Never allow untrusted pull requests to access signing secrets.

A signature is only trustworthy when public keys/trust roots and signer identities are protected. Never verify using a public key pulled from the same source an attacker could modify.

### 11.2. Verifying Digests During Promotion

An image tag like `release-2.8.0` can be repointed to a different image if a registry allows overwrites. Deployments should reference immutable digests:

~~~text
registry.example.com/platform/liquibase-runner@sha256:<verified-image-digest>
~~~

If systems display tags for readability, still resolve tags to digests and verify signatures/digests before execution. Staging and production must run the exact tested digest.

## 12. Securing Liquibase Container Images

A container image packages the Liquibase runtime, JDBC driver, extensions, and changelog resources. It also contains OS packages, the Java runtime, and supporting tools. Thus, the image is part of the migration supply chain.

### 12.1. Choosing Trusted Base Images

- Choose official publishers or approved internal registries.
- Prefer minimal images containing only the needed runtime.
- Pin base images by digest, not tag alone.
- Verify signatures/provenance if provided by the publisher.
- Scan OS packages and runtime libraries.
- Track base image lifecycles and security updates.
- Never adopt an image from an unknown source merely for small size.

Minimal images reduce unnecessary packages without automatically guaranteeing security. Understand how to update CA certificates, timezone data, and runtime dependencies required by Liquibase/JDBC.

### 12.2. Pinning Both Base Images and Final Images

If a Dockerfile uses `FROM image:tag`, the same Dockerfile can yield different contents when the tag updates. Use digests for base images and publish final images with digests recorded in release manifests.

Example:

~~~dockerfile
FROM registry.example.com/platform/liquibase-runtime:4.x@sha256:<approved-base-digest>

WORKDIR /workspace

COPY --chown=10001:10001 changelog/ /workspace/changelog/

USER 10001:10001

ENTRYPOINT ["/opt/liquibase/liquibase"]
~~~

This is a structural example; executable paths and base images must match your chosen image. Placeholder digests must be replaced with verified digests. Never place passwords or JDBC URLs containing credentials inside a Dockerfile.

### 12.3. Using Multi-Stage Builds When Compiling Extensions

If an internal extension needs compilation, use a separate build stage holding compilers/toolchains and a runtime stage holding only the JRE, Liquibase, drivers, extensions, and needed resources. Never copy Maven caches, source trees, SSH keys, build tokens, or unnecessary toolchains into the runtime image.

Copy only verified artifacts. Scan the final image because dependencies can appear in the runtime stage even when absent from initial source manifests.

### 12.4. Never Install Packages via Unverified Scripts

Avoid patterns that download arbitrary scripts and pipe them straight into a shell. When installing Liquibase or drivers:

- Fetch packages from approved sources.
- Verify checksums/signatures.
- Pin versions.
- Store build recipes.
- Inspect packages before copying into runtime.
- Never give installation scripts tokens with broader rights than necessary.

## 13. Hardening Container Runtimes

A clean image can still be exploited if the container runs with excessive privileges.

Runtime settings to consider:

- Run as a non-root UID/GID.
- Use a read-only root filesystem where possible.
- Mount only required changelogs/configs.
- Use `tmpfs` or bounded temporary directories if Liquibase needs write scratch space.
- Drop unnecessary Linux capabilities.
- Never mount the Docker socket.
- Never use privileged mode.
- Never mount broad host filesystems.
- Apply appropriate seccomp/AppArmor/SELinux policies.
- Enforce CPU, memory, process, and execution-time limits.
- Restrict network egress solely to required databases, secret providers, and registries.
- Never allow containers to download dependencies at startup.

### 13.1. Separating Build Containers and Migration Containers

Build containers may need compilers, package managers, source trees, and repository read access. Migration containers need only the runtime and released artifacts.

Do not run production migrations inside full build containers unnecessarily. Reducing tools and packages in the runtime image shrinks the attack surface and the number of CVEs to track.

### 13.2. Prevent Containers from Modifying Approved Artifacts

Mount changelogs read-only whenever feasible. Keep temporary output/log directories separate from artifact directories. After execution, the artifact's digest must remain unchanged.

Disallow startup scripts from modifying changelogs, downloading new extensions, or swapping JDBC drivers based on dynamic URLs.

## 14. Managing Secrets for Migration Runners

Migration credentials typically hold DDL privileges, making them higher value than ordinary runtime credentials.

Principles:

- Retrieve secrets from a secret manager or workload identity.
- Issue secrets solely to approved jobs.
- Use separate credentials per database/environment.
- Prefer short-lived tokens/credentials where supported by the DBMS and platform.
- Never store secrets inside images, JARs, changelogs, committed properties, or SBOMs.
- Never pass secrets as command-line arguments exposed in process lists/logs.
- Redact logs and errors.
- Revoke/rotate after incidents or when runners no longer need access.
- Never allow fork PRs to receive production credentials.

### 14.1. Runtime Secret Injection

Illustrative configuration example:

~~~yaml
liquibase:
  url: MIGRATION_JDBC_URL_FROM_SECRET_PROVIDER
  username: MIGRATION_DB_USER_FROM_SECRET_PROVIDER
  password: MIGRATION_DB_PASSWORD_FROM_SECRET_PROVIDER
  changeLogFile: changelog/db.changelog-master.yaml
~~~

This is a conceptual representation; property binding depends on the CLI, Spring Boot, or wrapper used. Secret values are supplied by the runtime secret provider. Never place files containing real values into image layers.

### 14.2. Minimizing Database Privileges

The migration role should hold privileges only on the database/schema the artifact must modify:

- Create/alter/drop objects in owned schemas.
- Read/write Liquibase metadata tables.
- Required DML for specific data migrations.
- No server administration rights or access to unrelated databases unless needed.
- Never use the runtime application user for DDL when separation is possible.
- Separate approval process for destructive changesets.

If a migration requires special privileges, grant them temporarily or via a specialized role following DBA procedures; never keep superuser privileges in every pipeline.

## 15. Secure CI/CD for Dependencies and Images

A pipeline can be structured as:

~~~text
Pull request
   |
   v
Review changelogs + build config + extensions
   |
   v
Resolve dependencies from allowlisted repositories
   |
   v
Verify versions/checksums/locks
   |
   v
Build migration artifact and container image
   |
   v
Generate SBOM + provenance
   |
   v
SCA + image scan + license policy
   |
   v
Tests: validate / fresh install / upgrade path
   |
   v
Sign artifact + publish immutable digest
   |
   v
Approval + verify signature/policy
   |
   v
Inject short-lived secret
   |
   v
Run Liquibase with least-privilege identity
   |
   v
Post-checks + audit evidence
~~~

### 15.1. Separating Build Jobs from Deploy Jobs

Build jobs should not hold production database credentials. They need only permission to read dependencies and publish artifacts to authorized repositories.

Deploy jobs receive published artifacts, verify digests/signatures, and only then receive secrets to connect to the database. This prevents pull request code from reading production secrets.

### 15.2. Never Run Untrusted Pull Requests with Release Privileges

- Fork PRs must never receive signing keys or publish tokens.
- Never execute PR scripts on runners holding production privileges.
- Use ephemeral runners or clean workspaces between jobs.
- Pin CI actions/plugins by reviewed version or commit.
- Enforce branch protections and environment approvals.
- Separate publish, sign, and deploy permissions.
- Deny build jobs access to the host Docker socket unless required.

### 15.3. Pre-Production Policy Gates

Block deployments when:

- Images are not pinned by digest.
- Signatures are invalid or signers are not allowlisted.
- SBOMs are missing or not bound to the exact digest.
- CVEs exceed policy thresholds without approved exceptions.
- Extensions are unapproved.
- Artifact provenance fails checks.
- Images run as root or violate privileged settings.
- Preview SQL does not match the signed artifact.
- Deployment target or migration role is out of scope.

Policies should clearly report findings, owners, and remediation steps. Never turn scanners into blind gates: preserve evidence, time-bound exceptions, and review workflows.

## 16. Managing Licenses and Package Origins

Beyond CVEs, dependencies may carry licenses incompatible with organizational policy or unclear origins. For Liquibase extensions and JDBC drivers, check:

- License identifiers and distribution obligations.
- Publisher and source repository.
- Source availability when required by license.
- Absence of unexplained binaries inside packages.
- Notices/attributions required alongside artifacts.
- Prohibited packages or license exceptions.

Never assume a free package implies an acceptable license. If a license cannot be determined, escalate for review instead of guessing.

## 17. Monitoring and Responding When a Dependency Is Compromised

If an extension, JDBC driver, or base image is discovered to be malicious or critically vulnerable:

1. Identify all artifacts/images containing that package/version/digest via SBOMs and registry metadata.
2. Halt promotions and suspend affected migration runners.
3. Revoke potentially exposed tokens/credentials.
4. Inspect CI/CD, registry pull, deployment, and network egress logs.
5. Determine which databases were accessed by those runners.
6. Inspect changeset history, schemas, grants, and DBMS audit logs.
7. Preserve evidence for investigation; never overwrite old images/artifacts.
8. Rebuild from verified dependencies on clean runners.
9. Generate fresh SBOMs/provenance/signatures.
10. Deploy the new artifact through the approval workflow.
11. Rotate secrets and review permissions.
12. Document root cause and update allowlists/policies.

### 17.1. Never Just Bump a Version and Declare the Incident Over

If a malicious package ran with DDL privileges, investigate database state and potential data exfiltration or tampering. Bumping a version does not automatically revert executed SQL or recover stolen credentials.

Liquibase `DATABASECHANGELOG` records only changesets logged by Liquibase; it is not a complete audit log of every statement an extension or process could execute. Cross-check database audits, network logs, runner logs, and registry records.

## 18. Common Mistakes in Supply Chain Controls

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Today's build differs from yesterday's | Dynamic versions or unlocked transitive dependencies | Lock graph, pin plugins, and verify checksums |
| New extension appears at runtime | Classpath auto-loads JARs outside allowlist | Inspect image contents and enforce extension allowlist |
| Source scan clean, image has CVEs | OS packages or runtime layers un-scanned | Scan image digests and generate container SBOMs |
| Staging image tag differs from production | Tag overwritten or resolved at different times | Promote immutable digests |
| Valid signature, wrong artifact | Trust policy allows overly broad signers | Bind signer identity/repository/workflow |
| SBOM mismatches image | SBOM generated from source instead of final artifact | Bind SBOM to digest and scan actual image |
| Secrets appear in image layers | `Docker ARG`/`ENV` or `COPY` of properties with secrets | Use runtime secret injection; rebuild clean image |
| PR can read tokens | Runner exposes secrets to untrusted code | Separate jobs/runners and scope secrets by environment |
| CVEs ignored indefinitely | Exceptions lack owners/deadlines | Specific, expiring, periodically reviewed exceptions |
| JDBC TLS disabled to connect | Trust-all configured or hostname checks skipped | Install proper CA and enable cert/hostname verification |
| Rollback fails to fix malicious package | SQL already ran or data was accessed | Incident response, DB audit, secret rotation, recovery plan |

## 19. Lab Exercise: Building a Verifiable Migration Image

**Goal:** Package a Liquibase runner with pinned dependencies, an immutable image digest, an SBOM, and pre-run verification. Use only a lab registry and lab database.

### Step 1. Create a Dependency Manifest

Record:

- Liquibase version.
- JDBC driver version.
- Approved extensions and versions.
- Java runtime.
- Build plugins and versions.
- Source repository.
- Checksum verification metadata.

Exclude unused dependencies from the runtime image.

### Step 2. Review Extensions

For each extension, verify publisher, source repository, version, digest, license, CVEs, and required permissions. For internal extensions, review code and test change types/preconditions/executors.

Never place experimental-only extensions into production images.

### Step 3. Build Image from a Pinned Base Image

Use an approved base image digest. Copy the Liquibase runtime, driver, extensions, and built changelog artifact. Run as a non-root user; never copy secrets, build caches, or source credentials into the image.

### Step 4. Scan and Generate SBOM

Generate an SBOM from the final image. Scan OS packages, Java dependencies, and extensions. Store results alongside the image digest. Remediate findings per policy or issue time-bound, owned exceptions.

### Step 5. Sign and Publish

Produce the image digest, sign with a protected signing identity, and publish to an immutable registry. Store provenance, SBOM, and scan results linked to the digest.

### Step 6. Verify Before Running

The deployment job:

- Selects the image by digest.
- Verifies the signature and signer.
- Checks SBOM/provenance.
- Checks CVE/license policies.
- Checks non-root, capabilities, mounts, and network policies.
- Only after passing injects lab database secrets.

### Step 7. Run Migrations in the Lab

Use the verified image to run:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
liquibase history
~~~

Verify changesets, schema, data, and metadata. Store the image digest, dependency manifest, SBOM, signature verification result, and deployment ID.

### Step 8. Test Promotion

Promote the exact same image digest to a second lab database with its own secrets/config. Do not rebuild or use a new tag pointing to different content. Confirm both runs used the exact same image digest and root changelog.

## 20. Pre-Release Security Checklist

- [ ] Liquibase, JDBC drivers, extensions, and build plugins have pinned versions.
- [ ] Transitive dependencies are locked and checksum-verified.
- [ ] Only approved repositories/registries are used.
- [ ] Publishers and sources of extensions are verified.
- [ ] Extensions are on the allowlist and have assigned owners.
- [ ] No dynamic/`SNAPSHOT` dependencies appear in production releases.
- [ ] SCA and license scans ran against actual resolved dependencies.
- [ ] SBOM is generated from the final artifact and image.
- [ ] CVEs are remediated or covered by specific exceptions with owners and expirations.
- [ ] Base images are pinned by digest from trusted sources.
- [ ] Runtime images contain no unnecessary build tools/caches/secrets.
- [ ] Containers run non-root, non-privileged, and without mounting the Docker socket.
- [ ] Filesystems, capabilities, network egress, and resource limits are controlled.
- [ ] Artifacts carry digests, provenance, and signatures.
- [ ] Deployments verify signer identity and digest prior to execution.
- [ ] Build jobs and deploy jobs have separated privileges.
- [ ] Untrusted pull requests never receive secrets or signing tokens.
- [ ] Migration credentials are injected at runtime with minimal scope.
- [ ] JDBC TLS verifies certificates and hostnames.
- [ ] Logs contain no passwords, tokens, or sensitive data.
- [ ] Fresh-install/upgrade-path tests run using the released image.
- [ ] An incident response plan exists for compromised dependencies/images.
- [ ] Artifacts and SBOMs are retained for investigation per retention policy.

## 21. Conclusion

Supply chain control for Liquibase must cover **dependencies, extensions, JDBC drivers, build pipelines, container images, and deployed artifacts**. Pinning versions, locking transitive dependencies, verifying checksums, using trusted repositories, and allowlisting extensions reduce the risk of tampered packages or unreviewed code loading. SCA, SBOMs, provenance, and signatures provide evidence of components, vulnerabilities, origins, and release integrity.

Containers must be built from verified base images, pinned by digest, minimal, run non-root, and restricted in filesystem/network/capabilities. Deployments should run only images verified by digest, inject secrets at runtime, and use least-privilege migration roles. When a compromised package is discovered, investigate the runner, credentials, and accessed databases alike; merely bumping a version cannot undo changes or protect already-exposed data. Combining these controls with changelog reviews, Liquibase testing, and audited CI/CD makes migrations trustworthy across the entire release lifecycle.

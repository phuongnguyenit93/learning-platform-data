# Verifying Library Provenance, Coordinates, and Potentially Confusing Names

When adding a JVM dependency, a single declaration such as **com.acme.libs:acme-json:2.1.0** can bring thousands of lines of external code into both the application and the build environment. If an artifact with a lookalike name is chosen by mistake, a dependency is fetched from an untrusted repository, or it cannot be verified who produced the binary, malicious code can execute directly in CI or end up in the released product. This risk applies to direct libraries, transitive dependencies, and build plugins.

In the **Supply Chain Security** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson guides you through checking library provenance, Maven coordinates, and potentially confusing names. Learners will inspect GAV coordinates and namespaces, identify name confusion/dependency confusion, determine which repository actually provides an artifact, verify checksums/signatures, control dependencies in Maven and Gradle, and record SBOMs and build provenance. The goal is to make evidence-based decisions before trusting a library and before publishing your own library to Maven Central.

## 1. Library Supply Chain Risk Model

The software supply chain involves multiple parties and multiple points where tampering can occur:

~~~mermaid
flowchart LR
    A["Source repository"] --> B["Maintainer / release account"]
    B --> C["CI build platform"]
    C --> D["Artifact + POM"]
    D --> E["Signing key / provenance"]
    E --> F["Maven Central or private repository"]
    F --> G["Maven / Gradle consumer"]
    G --> H["Application or downstream library"]
~~~

A library is only safe when critical links in the chain can be verified. A downloaded artifact with a valid checksum can still be a fake package if the checksum was retrieved from the same compromised source. A valid PGP signature is also insufficient if the public key does not belong to the publisher the team intends to trust. A verified namespace does not prove the source code is free of vulnerabilities or that the build was not tampered with.

| Threat | What happens? | Consequence |
| --- | --- | --- |
| Name confusion / typosquatting | An attacker creates an artifact with a name very similar to a popular library | A developer adds the wrong dependency |
| Namespace impersonation | A publisher impersonates another organization or project | Users trust the wrong publishing source |
| Dependency confusion | An internal package name is exposed and a package with the same coordinates exists in a public repository | The build may resolve an unintended package |
| Repository shadowing | An untrusted repository serves an artifact with the same coordinates or metadata | The binary does not come from the intended source |
| Account/key compromise | A maintainer account, token, or signing key is compromised | Malicious artifacts can be published under a legitimate identity |
| Dependency compromise | An artifact or transitive dependency is modified/injected with malicious code | Malicious code enters the build and product |
| Build compromise | A CI runner, action, plugin, or build script is tampered with | The output artifact no longer reflects the reviewed source |

OWASP classifies a group of these risks as **Name Confusion Attacks**: package names can mimic legitimate names, spoof authors, or exploit naming conventions across ecosystems. Gradle also warns about name squatting and repository shadowing in its dependency security documentation. See [OWASP — Top 10 Risks for Open Source Software](https://owasp.org/projects/top-10-risks-for-open-source-software) and [Gradle — Securing Dependencies](https://docs.gradle.org/current/userguide/securing_dependencies.html).

## 2. Read GAV Accurately, Do Not Trust Display Names

Maven identifies a component using three coordinates:

- **groupId:** the organization or project namespace.
- **artifactId:** the component name within the namespace.
- **version:** the specific version of the component.

Example:

~~~text
com.acme.libs:acme-json:2.1.0
~~~

GAV coordinates map to the Maven Repository Layout:

~~~text
com/acme/libs/acme-json/2.1.0/
    acme-json-2.1.0.pom
    acme-json-2.1.0.jar
    acme-json-2.1.0-sources.jar
    acme-json-2.1.0-javadoc.jar
~~~

Dotted segments in groupId are converted into directories when forming the repository path. Consumers must check all three fields, not just artifactId. Many organizations can publish components named json, http-client, or logging; having the same artifact name does not mean the same publisher or the same API.

The POM is metadata describing the component. When reviewing a library, cross-check:

- Do groupId, artifactId, and version match the exact coordinates requested?
- Do name, description, and url accurately describe the project?
- Does licenses specify an appropriate license?
- Does scm point to the official source repository and corresponding release tag?
- Are developers or maintainer details reasonable for the project?
- Do the dependencies in the POM match the documentation and expected functionality?
- Do artifact classifiers such as sources and javadoc belong to the same component/version?

Do not treat the display name, logo, description, or URL in the POM as independent proof. Metadata can be declared by the publisher itself; cross-check it against the project's official website, source repository, and release information.

## 3. Distinguishing groupId from Maven Central Namespace

groupId is part of the GAV that consumers use to select a component. **Namespace** in the Central Publisher Portal is the publishing permission scope managed for a publisher. The two concepts are related, not synonymous.

Sonatype requires publishers to verify control over a namespace, typically through DNS domain verification or an account on a source code hosting service. This mechanism helps prevent others from claiming a namespace representing an organization or project they do not control.

For example, an organization owning acme.example can use a namespace matching its verified domain according to Central Portal guidelines. For hosting-provider-based namespaces, the publisher must prove control of the repository/account through the verification steps provided by the Portal. Do not assume that simply writing com.acme in a POM grants publishing rights.

Understand the limitations of namespace verification:

- It proves the publisher has the right to use the namespace under the Portal's verification mechanism.
- It helps consumers distinguish first-party artifacts from third-party components.
- It does not prove the source code is safe, free of vulnerabilities, or that the build was not compromised.
- It does not replace PGP signatures, checksums, or build provenance.
- Namespace access and account administrative privileges still need to be protected with MFA, access control, and offboarding procedures.

Before trusting a component, compare the groupId with the project's verified namespace and check that the source repository path matches. References: [Sonatype — Register a Namespace](https://central.sonatype.org/register/namespace/) and [Sonatype — GroupId vs Namespace](https://central.sonatype.org/faq/namespaces-vs-groupids/).

## 4. Identifying Potentially Confusing Names

A suspicious package name may differ by only a few characters or a single namespace segment. Illustrative examples:

| Expected coordinates | Confusing coordinates | What to check |
| --- | --- | --- |
| com.acme.libs:acme-json:2.1.0 | com.acrne.libs:acme-json:2.1.0 | Letter m replaced with rn |
| com.acme.libs:acme-http:1.4.0 | com.acme.lib:acme-http:1.4.0 | Differs by one groupId segment |
| org.example:date-utils:3.0.0 | org.example:date-util:3.0.0 | Similar singular/plural name |
| com.acme.libs:acme-json:2.1.0 | Same GAV but fetched from a different repository | Verify repository origin and digest |

The examples above are hypothetical and are not accusations against any real package.

When reviewing a new dependency:

1. Compare the literal groupId:artifactId:version string against the coordinates from the project's official documentation.
2. Check dots, hyphens, singular/plural forms, letter casing, and word order.
3. Be cautious of names containing words like official, secure, patched, or an organization's name without confirmation from that organization.
4. Prefer simple ASCII names for new artifacts; if you encounter Unicode characters or homoglyphs, check code points and the publishing source.
5. Open the source repository from the official website; do not pick a result simply because the package has high download counts or a polished description.
6. Check release history, maintainers, issues, pull requests, and how the project publishes security advisories.
7. Verify signatures using a key confirmed through an independent channel.

Download counts, package creation dates, maintainer names, or a complete POM can assist evaluation, but each individual factor can be forged or manipulated. OWASP recommends inspecting both code characteristics and project characteristics, as well as verifying signatures from a trusted party when the ecosystem supports it.

## 5. Dependency Confusion and Repository Shadowing

Dependency confusion occurs when a build searches for an internal component in a public repository or mistakenly fetches a component with the same name from an unintended source. For example, an organization uses an internal dependency:

~~~text
com.acme.internal:billing-client:1.0.0
~~~

If the build exposes these coordinates to multiple repositories and a public repository contains a component with the same name, the build may query or resolve from the wrong source. Exposing internal dependency names also reveals to attackers which packages can be targeted.

Repository shadowing can occur when an earlier-declared or loosely configured repository supplies metadata/artifacts for the same coordinates. Repository order, mirrors, plugin repositories, and user-level or build-machine-level configurations can all cause results to differ from what developers expect.

Do not rely on secret package names as a security control. Restrict resolution sources through repository configuration and repository manager policies.

## 6. Controlling Repositories in Maven

Maven can inherit repositories from multiple places: settings.xml, the project POM, parent POMs, the Super POM, and the dependency path. Inspect the effective configuration rather than reading only the open pom.xml file.

Inspection commands:

~~~bash
./mvnw help:effective-settings
./mvnw help:effective-pom -Dverbose
./mvnw dependency:tree -Dverbose
~~~

In an organizational environment, Maven can be forced through an internal repository manager using a mirror with mirrorOf=*:

~~~xml
<settings>
    <mirrors>
        <mirror>
            <id>acme-repository-manager</id>
            <name>Approved Maven proxy</name>
            <url>https://repo.acme.example/repository/maven-public/</url>
            <mirrorOf>*</mirrorOf>
        </mirror>
    </mirrors>
</settings>
~~~

The URL in the example is a placeholder. The repository manager must be configured to proxy approved sources, manage private repositories, enforce policies, and log download sources. Mirror * causes Maven to use a single matching mirror for all repository requests; it does not merge multiple mirrors. Therefore, the internal endpoint must provide or proxy all artifacts and plugins the build is permitted to use.

Operational principles:

- Use only HTTPS for remote repositories.
- Restrict arbitrary repository and pluginRepositories declarations in POMs.
- Check repositories used to resolve plugins as well, because plugins and plugin dependencies also execute code during the build.
- Do not embed usernames/passwords in POMs; use server credentials in settings.xml or a secret store.
- Inspect help:effective-settings and help:effective-pom whenever CI resolves coordinates from an unexpected source.
- The repository manager should enforce group-based allow/deny policies, audit logging, and a quarantine workflow for suspicious artifacts.

Maven applies mirror configuration before downloading artifacts and uses matching rules based on mirrorOf; mirrorOf=* is commonly used to route all requests through an internal repository manager. See [Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html) and [Maven — Setting up Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html).

## 7. Controlling Repositories in Gradle

Gradle searches for dependencies across declared repositories. If multiple repositories can serve the same coordinates, the build must specify which repository is allowed to provide that group. Do not rely solely on declaration order.

For private namespaces, exclusiveContent can force internal groups to resolve only from the internal repository:

~~~kotlin
// settings.gradle.kts
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = "acmeInternal"
                    url = uri("https://repo.acme.example/maven")
                }
            }
            filter {
                includeGroupAndSubgroups("com.acme.internal")
            }
        }

        mavenCentral()
    }
}
~~~

This example assumes the organization owns the entire com.acme.internal group and the internal repository provides the modules in that group. For another group or specific individual modules, adjust the filter to the exact scope. exclusiveContent means coordinates matching the filter are searched only in the designated repository; Gradle will not query other repositories for those coordinates.

A regular content { includeGroup(...) } block only filters the contents of a single repository; it does not create exclusivity on its own. When you need to guarantee a group is never fetched from a public fallback, use exclusive content or an equivalent tested configuration.

You must also manage repositories for plugins in pluginManagement.repositories inside settings.gradle(.kts). Build plugins execute code during configuration/build; controlling dependencies while ignoring plugin repositories leaves another entry point open.

References: [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html) and [Gradle — Filtering Repository Content](https://docs.gradle.org/current/userguide/filtering_repository_content.html).

## 8. Pinning Versions and Locking Dependency Resolution Results

Do not use dynamic versions for critical dependencies in release builds if reproducible results are needed. Forms such as 1.+, latest.release, or version ranges can resolve to different versions in subsequent builds. SNAPSHOTs can also change content even when coordinates stay the same.

For Maven:

- Declare explicit versions or manage them via BOM/dependencyManagement.
- Inspect the dependency tree and effective POM in CI.
- Do not use version ranges or dynamic versions in release paths without a control policy.
- Manage explicit Maven plugin versions; plugins are also dependencies that can execute code.

For Gradle, dependency locking records the resolved versions for configurations:

~~~kotlin
// build.gradle.kts
configurations.configureEach {
    resolutionStrategy.activateDependencyLocking()
}
~~~

Generate/update lock state in the build:

~~~bash
./gradlew test --write-locks
~~~

Commit generated lockfiles and review diffs when updating dependencies. Locking fixes the **resolved version**; it does not prove the artifact bytes are correct or that the publisher is trustworthy. It must be combined with dependency verification.

Gradle documents dependency locking at [Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html).

## 9. Verifying Dependency Checksums and Signatures

These two checks answer two different questions:

| Evidence | Question | Limitation |
| --- | --- | --- |
| SHA-256 checksum | Do the downloaded file bytes match the expected digest? | If both the artifact and checksum are replaced together, the checksum cannot verify the publisher |
| PGP signature | Does the file have a valid signature from a key chosen to be trusted? | A valid signature does not prove the key actually belongs to the project if the fingerprint has not been verified |
| Provenance attestation | Which builder created the artifact, from which source/inputs, and through which process? | Only valuable if the builder is trusted and fields are verified against policy |

For Maven Central artifacts, publishers must provide PGP signatures as a publishing requirement. Consumers can download the artifact and signature and verify them:

~~~bash
gpg --verify acme-json-2.1.0.jar.asc acme-json-2.1.0.jar
gpg --verify acme-json-2.1.0.pom.asc acme-json-2.1.0.pom
~~~

Beforehand, obtain the public key and compare the **full fingerprint** through an independent channel, such as the official release page or a key announcement signed by a trusted maintainer. Do not automatically trust a key just because a keyserver returns a key with the same name or email. When a publisher team rotates keys, there must be a verification process and announcement of the new fingerprint.

Compute the SHA-256 of the artifact:

~~~bash
sha256sum acme-json-2.1.0.jar
~~~

On macOS you can use:

~~~bash
shasum -a 256 acme-json-2.1.0.jar
~~~

Compare the digest against the value stored in the release record or a trusted independent source. If you only fetch the artifact and sidecar checksum from the same suspected repository, both files could have been replaced simultaneously.

Maven Central requires PGP signatures for published files (except checksum files) and publishes checksums to support integrity checks. Do not treat checksums as proof of identity; verifying signatures together with the fingerprint is what helps verify the publisher. See [Maven — Guide to Uploading Artifacts to the Central Repository](https://maven.apache.org/repository/guide-central-repository-upload) and [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/).

## 10. Enabling Gradle Dependency Verification

Gradle provides a mechanism to verify checksums and PGP signatures for dependencies downloaded during a build. When the file gradle/verification-metadata.xml exists at the project root, Gradle applies verification according to its contents for artifacts/metadata resolved by the dependency management engine, including plugins and transitive dependencies.

Initialize metadata for an already inspected build:

~~~bash
./gradlew --write-verification-metadata sha256,pgp help
~~~

The command creates or updates:

~~~text
gradle/verification-metadata.xml
~~~

After generating the file:

1. Review each component/version and artifact name.
2. Cross-check critical checksums against independent sources.
3. Cross-check PGP fingerprints against verified publishers.
4. Check for unknown keys, ignored keys, or unusual signatures.
5. Commit the metadata to version control.
6. When upgrading dependency versions, review metadata changes alongside dependency changes.

A section of the file may look like:

~~~xml
<component group="com.acme.libs" name="acme-json" version="2.1.0">
    <artifact name="acme-json-2.1.0.jar">
        <sha256 value="REPLACE_WITH_VERIFIED_SHA256"/>
        <pgp value="REPLACE_WITH_TRUSTED_FULL_FINGERPRINT"/>
    </artifact>
</component>
~~~

The REPLACE_WITH_... values are placeholders only, not usable checksums or fingerprints. Gradle requires a full 40-character fingerprint for PGP keys in verification metadata. Do not automatically accept all bootstrapped values simply because Gradle just downloaded them; metadata generated from a compromised dependency can record the malicious artifact itself.

Gradle supports SHA-256/SHA-512 checksums and PGP verification. Checksums verify content; signatures verify whether the artifact was signed by a trusted key. Reference: [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html).

## 11. Inspecting Dependency Graphs, Plugins, and Build-Time Executable Code

A single direct dependency can pull in dozens of transitive dependencies. Maven/Gradle plugins, annotation processors, compiler plugins, build scripts, and CI actions can also execute code in the build environment.

Useful inspection commands:

~~~bash
# Maven: view the dependency graph
./mvnw dependency:tree -Dverbose

# Maven: filter a specific coordinate
./mvnw dependency:tree -Dincludes=com.acme.libs:acme-json

# Gradle: view the runtime dependency graph
./gradlew dependencies --configuration runtimeClasspath

# Gradle: explain why a module/version was selected
./gradlew dependencyInsight --dependency acme-json --configuration runtimeClasspath
~~~

Review questions:

- Which artifacts are resolved directly and which come from transitive dependencies?
- Are there two different libraries sharing the same package/class name?
- Are there outdated, unmaintained versions, or versions with security advisories?
- Are there dependencies/plugins coming from unapproved repositories?
- Are there dynamic versions, SNAPSHOTs, or version ranges in release builds?
- Which plugins have access to files, network, environment variables, or secrets?
- Are there unnecessary dependencies that can be removed?

For plugins and build extensions, verify publisher, version, source, signatures, and repository just like runtime dependencies. Do not inspect only the final JAR; malicious code can run at build time and inject content into the JAR.

## 12. SBOM: Recording What Is Inside the Artifact

A Software Bill of Materials (SBOM) is an inventory of components and dependencies that make up software. For a JVM library, an SBOM can record:

- Component names and GAV coordinates.
- Direct and transitive dependency versions.
- Package URL (PURL) or corresponding component identifiers.
- Supplier/author if known and data source.
- Licenses, checksums, and dependency relationships.
- Information needed to cross-reference vulnerability advisories.

Two common formats are **CycloneDX** and **SPDX**. An SBOM helps the team answer "which dependencies does this artifact contain?" and supports reviewing vulnerabilities, licenses, recalled components, or outdated dependencies.

SBOMs have limitations:

- They do not prove the artifact is free of malicious code.
- They do not prove dependencies were fetched from the right repository.
- They do not prove the binary was built from reviewed source.
- They can miss dependencies if the SBOM generation tool does not observe the full build/runtime graph.
- An SBOM must be bound to the digest of a specific artifact; do not reuse one generic SBOM across all versions.

Generate the SBOM from the resolved dependency graph of the exact release build, review anomalous components, and store the SBOM alongside the release record. If the SBOM is distributed separately, sign it or include its digest in an attestation so consumers know which artifact it describes.

## 13. Build Provenance and Artifact Origin

Build provenance is verifiable information about **where, when, by what process, and from what inputs an artifact was created**. For a Maven library, useful provenance should link:

- Source repository and commit SHA.
- Git tag or release reference.
- Builder/CI platform and workflow identity.
- Build type, toolchain, parameters, and resolved dependencies.
- Digests of the JAR, POM, sources/Javadoc, or other published outputs.
- Build timestamp and metadata needed to reproduce the process.

SLSA defines build provenance as an attestation linking outputs to the build definition, builder, and resolved dependencies. SLSA Build levels progressively increase requirements for the existence, authenticity, and completeness of provenance as well as tamper resistance of the build platform. Do not claim a SLSA level unless the corresponding requirements are met.

When verifying provenance, do not merely check that an attestation file exists. Verify:

1. Does the subject digest in the attestation match the SHA-256 of the downloaded JAR?
2. Do the source repository and commit match the expected project and release tag?
3. Is the builder identity on the list of accepted builders?
4. Do the workflow and event match the protected release workflow?
5. Do external parameters match the expected release configuration?
6. Are input dependencies complete according to the builder's assurance level?
7. Is the attestation signature verifiable and bound to the right identity?

Provenance does not replace testing, code review, vulnerability scanning, or artifact signatures. It gives consumers evidence to compare the actual artifact against the artifact the organization expects. References: [SLSA — Build Provenance](https://slsa.dev/spec/v1.2/build-provenance) and [SLSA — Build Requirements](https://slsa.dev/spec/v1.2/build-requirements).

## 14. Protecting CI/CD and Publishing Privileges

The build pipeline is part of the supply chain. If an attacker modifies a workflow, compromises a runner, or obtains a publishing token, they can publish malicious artifacts even when the Git tag and POM look legitimate.

Controls to apply:

- Pin the Maven/Gradle Wrapper and verify the distribution checksum; pin build plugin versions.
- Pin GitHub Actions or CI actions to organization-approved commit SHAs.
- Grant publishing tokens and signing capabilities only to the release jobs that need them.
- Do not expose secrets to builds triggered from pull requests or untrusted sources.
- Use short-lived/ephemeral runners and restrict network, filesystem, and cache access.
- Protect branches, release tags, and environments; require approval before publishing.
- Separate build/test from signing and upload jobs; accept only artifacts built and verified within the trusted pipeline.
- Do not print tokens, private keys, passphrases, or the entire environment into logs.
- Use least-privilege tokens and rotate them when a maintainer leaves the team or compromise is suspected.
- Monitor for unusual changes in dependencies, plugins, workflows, release keys, and repository configurations.

For artifact signing, private keys should not reside in the repository or build configuration files. Use an organization-approved secret manager, signing service, or key management mechanism; restrict which jobs can request signing. When possible, use workload identities/short-lived credentials instead of long-lived tokens.

## 15. Workflow for Reviewing a New Dependency

A practical review workflow can proceed in the following order:

~~~mermaid
flowchart TD
    A["Request to add dependency"] --> B["Verify exact GAV"]
    B --> C["Cross-check namespace and official source"]
    C --> D["Check repository origin"]
    D --> E["Review POM, release history, and maintainers"]
    E --> F["Verify checksum and PGP fingerprint"]
    F --> G["Review dependency graph and vulnerabilities"]
    G --> H["Update lock / verification metadata"]
    H --> I["Update SBOM and build evidence"]
    I --> J["Review changes before merge"]
    J --> K["Monitor advisories and new releases"]
~~~

Review checklist:

- [ ] GAV obtained from the publisher's official documentation.
- [ ] groupId belongs to an appropriate namespace and the publisher has rights to use it.
- [ ] artifactId is not a lookalike name for another package.
- [ ] Explicit version, not a dynamic version or SNAPSHOT in release.
- [ ] Repository providing the artifact is approved.
- [ ] POM/SCM/source repository match the project.
- [ ] Release history and maintainer activity are reasonable.
- [ ] Checksum obtained from a trusted source.
- [ ] PGP signature is valid and fingerprint has been independently confirmed.
- [ ] Transitive dependencies, plugins, and licenses have been reviewed.
- [ ] Lockfile/verification metadata and SBOM have been updated.
- [ ] Reason for adding the dependency and approver are recorded.

If a key piece of evidence is missing, explicitly document what remains unverified and do not treat the dependency as approved just because the build succeeded.

## 16. Responding When a Suspicious Artifact or Dependency Is Detected

If a dependency has a confusing name, an unexpected checksum change, an invalid signature, or mismatched provenance:

1. Stop the release or build using that dependency.
2. Do not automatically accept a new checksum or add a new key to the trusted list.
3. Record full coordinates, repository URL, version, digest, signature fingerprint, and resolution timestamp.
4. Preserve CI logs, lockfiles, verification metadata, SBOM, and provenance for investigation.
5. Check dependency caches and build runners; if execution of the artifact is suspected, evaluate potentially affected runners/credentials.
6. Notify maintainers and repository manager administrators through official channels; follow internal procedures to quarantine the coordinates.
7. If a publishing token or signing key may be compromised, revoke/rotate it and audit related releases.
8. Build a fix from verified source, release a new version, and update the BOM/consumer guidance.

Maven Central does not arbitrarily modify or delete published components. If a released version has a defect, the publisher must usually create a new version with the fix, publish impact information, and guide users to upgrade. Do not attempt to overwrite the same GAV to replace files because consumers require that an artifact downloaded yesterday is identical to the artifact served tomorrow. See [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/).

## 17. Practice Exercise and Self-Check Questions

**Exercise.** A JVM application needs to add a dependency to call a payment service. A developer receives two very similar coordinates:

~~~text
com.acme.payments:payment-client:1.4.0
com.acrne.payments:payment-client:1.4.0
~~~

The team also has an internal dependency com.acme.internal:billing-contract:2.0.0 served from a private repository. Tasks:

1. Identify the official sources to check in order to select the right payment client coordinates.
2. Compare the namespace, POM SCM URL, source repository, maintainers, and release notes of the two coordinates.
3. Verify which repository actually supplies the artifact.
4. Design Gradle exclusiveContent for com.acme.internal.
5. Describe how to configure a Maven mirror mirrorOf=* through the internal repository manager.
6. Verify the SHA-256 checksum and PGP signature using a confirmed fingerprint.
7. Inspect the dependency graph and update lock/verification metadata.
8. Generate an SBOM for the release build and store the digest.
9. Describe the response if the downloaded artifact has a checksum different from the release record.

**Question 1.** Why does an identical artifactId not mean two dependencies are the same library?

**Answer:** A component is identified by all three coordinates: groupId, artifactId, and version. Two different groupIds create two different GAV coordinates, which may belong to two different publishers and sources.

**Question 2.** Does a verified namespace in the Central Portal replace PGP signatures?

**Answer:** No. Namespace verification checks publishing rights for a namespace. PGP signatures verify that files match a signing key; the two mechanisms complement each other.

**Question 3.** Does a matching SHA-256 checksum prove the publisher is legitimate?

**Answer:** No. It proves the file matches a known digest. If the digest comes from the same compromised source, both the artifact and checksum could have been replaced together. A trusted checksum source and signatures are needed to verify identity.

**Question 4.** Why should exclusiveContent be used for internal groups in Gradle?

**Answer:** It forces coordinates belonging to the specified group to resolve only from the internal repository, preventing public repositories from acting as a fallback source for internal dependencies.

**Question 5.** Does dependency locking replace dependency verification?

**Answer:** No. Locking records resolved versions; verification checks checksums/signatures of artifacts and metadata. Both are needed if you want to control both versions and downloaded content.

**Question 6.** Does an SBOM prove an artifact was built from the release commit?

**Answer:** No. An SBOM lists components/dependencies present in the product. Build provenance is what links output digests to source, builder, workflow, and build inputs.

**Question 7.** If a PGP signature is valid but the fingerprint does not belong to the expected publisher, should the artifact be accepted?

**Answer:** No. A signature only proves the file was signed by the corresponding key; you must verify that the key belongs to the expected publisher through an independent channel before trusting it.

---

## Official References

- [Sonatype — Register a Namespace](https://central.sonatype.org/register/namespace/)
- [Sonatype — GroupId vs Namespace](https://central.sonatype.org/faq/namespaces-vs-groupids/)
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/)
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html)
- [Apache Maven — Setting up Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html)
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html)
- [Gradle — Filtering Repository Content](https://docs.gradle.org/current/userguide/filtering_repository_content.html)
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html)
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html)
- [OWASP — Top 10 Risks for Open Source Software](https://owasp.org/projects/top-10-risks-for-open-source-software)
- [SLSA — Build Provenance](https://slsa.dev/spec/v1.2/build-provenance)
- [SLSA — Build Requirements](https://slsa.dev/spec/v1.2/build-requirements)

The GAV, domain, repository, and fingerprint examples in this lesson are hypothetical data. When applying them in practice, obtain information from the Central Portal, official project websites/source repositories, and your organization's trust policy. Maven, Gradle, Sonatype, OWASP, and SLSA documentation may change across versions; always cross-check current documentation before implementation.

**Application principle:** Verify the exact GAV and namespace ownership before adding a library; restrict which repositories can serve coordinates; verify checksums and signatures using trusted sources; lock the dependency graph; and store SBOMs and provenance bound to artifact digests. Never let a plausible package name or a passing build substitute for proof of provenance.

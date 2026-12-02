# Linking Artifacts to Source, Build Outputs, and Software Bill of Materials

## 1. Why Link Source to Published Artifacts?

A JVM library on Maven Central is identified by Maven coordinates:

~~~text
com.example:telemetry-core:1.5.0
~~~

GAV tells you the group, name, and version of the component. Yet when you need to investigate a vulnerability, verify provenance, or prove which commit produced a release, GAV alone is not enough. The team must be able to answer:

- From which repository and commit was this artifact built?
- Does the release tag point to the exact approved commit?
- On which platform, and with which workflow and toolchain, did the build run?
- Which direct and transitive dependencies participated in the build?
- Does the actual JAR file on Maven Central have the exact digest of the build output?
- Who or which system generated the signatures and provenance attestation?

To answer these questions, the release process must link four groups of evidence:

1. **Package identification:** GAV and Package URL (PURL).
2. **Source and build outputs:** repository, commit, tag, builder, workflow, input dependencies, and build invocation.
3. **Component inventory:** Software Bill of Materials (SBOM), describing components and dependency relationships.
4. **Integrity and authenticity:** artifact digests, signatures, provenance attestations, and verification evidence.

In the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this evidence connects POM preparation, artifact signing, deployment bundle upload, and release verification back to the source code and dependencies that produced them.

### Learning Objectives

After this lesson, learners can:

1. Distinguish GAV, PURL, SBOM, and build provenance.
2. Link published artifacts to Git tags, commits, and build invocations.
3. Generate an SBOM for a Maven project, including direct and transitive dependencies.
4. Read the structure of an in-toto Statement and SLSA Build Provenance.
5. Compare the SHA-256 of an artifact downloaded from Maven Central with the subject digest in provenance.
6. Verify signatures and builder identity before trusting provenance.
7. Retain release evidence to support audits, vulnerability response, and supply chain investigations.

## 2. GAV, PURL, SBOM, and Provenance Are Different Things

These terms complement one another without replacing each other:

| Concept | Question answered | Example |
| --- | --- | --- |
| GAV | Which Maven component is published? | `com.example:telemetry-core:1.5.0` |
| PURL | Standardized package identifier for cross-tool exchange? | `pkg:maven/com.example/telemetry-core@1.5.0` |
| SBOM | Which components make up the product and how do they relate? | CycloneDX JSON or SPDX document |
| Build provenance | From which source, builder, and input dependencies was the artifact built? | SLSA Provenance v1 |
| Artifact digest | Which exact bytes does a specific file contain? | SHA-256 of the JAR |
| Artifact signature | Which key signed this file? | Detached PGP `.asc` signature |
| Attestation signature | Who attests to this provenance/SBOM statement? | Signature over an in-toto/DSSE envelope |

GAV helps Maven and consumers resolve dependencies. PURL helps SBOM tools, vulnerability databases, and policy engines reference components in a common format. For Maven, the PURL namespace is `groupId`, the name is `artifactId`, and the version is the Maven version.

Example:

~~~text
GAV:  com.example:telemetry-core:1.5.0
PURL: pkg:maven/com.example/telemetry-core@1.5.0
~~~

When classifiers or file types must be distinguished, Maven PURLs can use qualifiers such as `?classifier=sources` or `?type=pom`. GAV/PURL identify the component; the digest identifies the exact file contents.

## 3. Model for Linking Evidence From Source to Maven Central

A release can be modeled as follows:

~~~mermaid
flowchart TD
    A["Git repository"] --> B["Protected tag + commit SHA"]
    B --> C["Trusted CI builder / workflow"]
    D["Build tools + resolved dependencies"] --> C
    C --> E["JAR, POM, sources, Javadoc"]
    C --> F["SBOM: direct + transitive components"]
    C --> G["Build provenance"]
    E --> H["SHA-256 digest"]
    H --> I["GAV + PURL + digest"]
    I --> J["Maven Central deployment"]
    F --> K["SBOM attestation / release evidence"]
    G --> L["Signed provenance attestation"]
    J --> M["Download artifact from Central"]
    M --> N["Recompute digest and verify signatures"]
    N --> O["Compare against provenance subject"]
    K --> P["Policy / audit / vulnerability analysis"]
    L --> P
    O --> P
~~~

The goal is to establish a verifiable chain of comparison:

~~~text
Git commit
   |
   v
Build invocation + trusted builder
   |
   v
Artifact output + SHA-256
   |
   v
GAV / PURL
   |
   v
Maven Central published file
   |
   v
Consumer verification
~~~

SBOM and provenance play different roles in this chain. SBOM describes components; provenance describes input sources and how outputs were created. Both must be bound to digests or unambiguous identifiers of the released artifacts.

## 4. Recording Traceable Source Revisions

Before building, the pipeline must pin the source:

- Official repository URL.
- Protected release Git tag.
- Full commit SHA pointed to by the tag.
- Checked-out branch or ref.
- Clean working tree state or explicitly declared modifications.
- CI run ID and workflow revision.

Example:

~~~text
Repository: https://github.com/example/telemetry-core
Git tag:    v1.5.0
Commit:     8d9c4f... (full SHA stored in release record)
GAV:        com.example:telemetry-core:1.5.0
~~~

Do not record only the tag name. Tags can be moved if a repository is unprotected; the commit SHA is the specific revision. A release pipeline should:

1. Run only on protected release tags.
2. Resolve the tag to a commit SHA and record the full SHA.
3. Check out that exact commit.
4. Never build from a workspace with unrecorded modified files.
5. Include the repository URI and commit SHA in provenance.

If building from a source archive or source mirror, record the URI and digest of the archive rather than assuming it is a direct Git checkout.

## 5. Build Provenance: Recording How the Artifact Was Created

**Build provenance** is verifiable metadata describing how an artifact was created. SLSA Build Provenance standardizes information such as:

- Output artifact (subject) and digest.
- Build type/template defining the build process.
- External input parameters (external parameters).
- Resolved input dependencies (resolved dependencies).
- Builder identity.
- Build invocation and execution timestamps.

SLSA uses an in-toto Attestation Statement to bind the provenance predicate to the subject artifact. The current predicate type of SLSA Build Provenance v1 is:

~~~text
https://slsa.dev/provenance/v1
~~~

The statement has a subject containing the artifact name and digest; the predicate contains build information. This allows verifiers to determine which exact file the provenance refers to, instead of relying only on a release name.

### How Important Is Builder Identity?

A JSON file self-declaring "built from commit X" does not automatically become trustworthy provenance. If an untrusted script itself creates that JSON, an attacker can write anything into it.

Verifiers must determine:

- Is the builder a CI system trusted by the organization?
- Which identity signed the attestation?
- Is that identity authorized to produce provenance for this repository/workflow?
- Does the build process have appropriate trust boundaries and assurance levels?
- Are workflow-declared fields independently verified?

SLSA distinguishes the builder platform from the build process. Assurance levels depend on the builder's capabilities, not merely on whether a file contains SLSA-named fields.

## 6. Example Provenance Content for a Maven JAR

Abbreviated illustrative example following in-toto Statement v1 and SLSA Provenance v1:

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "telemetry-core-1.5.0.jar",
      "digest": {
        "sha256": "<sha256-of-published-jar>"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://ci.example.com/buildtypes/maven-release/v1",
      "externalParameters": {
        "repository": "https://github.com/example/telemetry-core",
        "ref": "refs/tags/v1.5.0",
        "groupId": "com.example",
        "artifactId": "telemetry-core",
        "version": "1.5.0",
        "mavenGoals": ["clean", "verify", "deploy"]
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://github.com/example/telemetry-core",
          "digest": {
            "gitCommit": "<full-commit-sha>"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.com/builders/release"
      },
      "metadata": {
        "invocationId": "<ci-run-id>",
        "startedOn": "<utc-start-time>",
        "finishedOn": "<utc-finish-time>"
      }
    }
  }
}
~~~

Values in angle brackets are placeholders. This example illustrates structure and is not an attestation issued by a specific builder. In real provenance:

- `subject.digest.sha256` must be the digest computed from the exact output file.
- `buildType` must identify the build template actually used and have documentation describing it.
- `externalParameters` must record inputs controllable by the caller.
- `resolvedDependencies` must describe input dependencies to the extent of the builder's capabilities.
- `builder.id` must identify a trusted builder platform.
- `invocationId` must link back to corresponding logs/build records.

Do not assign a well-known `builder.id` or a SLSA level unless the build system satisfies that level's guarantees. Provenance must accurately reflect the actual builder.

## 7. Which Components Does an SBOM Describe?

A **Software Bill of Materials (SBOM)** is an inventory of software components in a product or package. For a Maven library, an SBOM can describe:

- Root component: `com.example:telemetry-core:1.5.0`.
- Direct dependencies.
- Transitive dependencies.
- Component versions, PURLs, and hashes when available.
- Suppliers, licenses, and provenance details when data is available.
- Dependency relationships among components.
- SBOM generation metadata, creation timestamp, and generator tool.

Two common SBOM standards are:

- **CycloneDX:** BOM format focused on components, dependencies, vulnerabilities, and supply chain security use cases.
- **SPDX:** standard for exchanging information about packages, files, licenses, relationships, and related software topics.

Select a format supported by downstream systems, and pin schema and generator tool versions. There is no need to export both formats without a specific compatibility requirement.

An SBOM is not a list of "everything guaranteed to be safe." It is an inventory generated from build/analysis data. Quality depends on the tool observing the dependency graph and data sources. An incomplete SBOM or one generated under the wrong profile can still miss components.

## 8. Generating a CycloneDX SBOM with Maven

The CycloneDX Maven Plugin provides these goals:

- `makeBom`: generates an SBOM for each Maven module.
- `makeAggregateBom`: generates an aggregate SBOM at the build root for multi-module projects and can also generate per-module SBOMs.
- `makePackageBom`: generates a package-level SBOM for certain packaging types such as WAR/EAR.

The plugin can produce XML and JSON; by default, the SBOM is attached to the Maven project with classifier `cyclonedx` during install/deploy. Plugin documentation lists outputs such as `artifactId-version-cyclonedx.xml` and `.json`.

Example plugin configuration in a POM:

~~~xml
<properties>
    <cyclonedx.maven.plugin.version>REPLACE_WITH_APPROVED_RELEASE_VERSION</cyclonedx.maven.plugin.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.cyclonedx</groupId>
            <artifactId>cyclonedx-maven-plugin</artifactId>
            <version>${cyclonedx.maven.plugin.version}</version>
            <executions>
                <execution>
                    <phase>package</phase>
                    <goals>
                        <goal>makeAggregateBom</goal>
                    </goals>
                </execution>
            </executions>
            <configuration>
                <projectType>library</projectType>
                <outputFormat>all</outputFormat>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

This is a sample configuration; replace the placeholder with an organization-tested and pinned plugin version. For multi-module projects, run from the aggregator root to collect modules in the reactor:

~~~bash
mvn -B clean verify
~~~

Inspect outputs in the build directory, typically:

~~~text
target/bom.xml
target/bom.json
~~~

Output names/directories can be configured. If the plugin attaches the SBOM to the Maven deployment, verify the SBOM artifact is included in the bundle, has the right GAV/classifier, and passes release checksum/signature policies. If the organization stores the SBOM as separate release evidence, archive it with the release record and reference the digest of the artifact it describes.

### Per-Module SBOM vs. Aggregate SBOM

For multi-module library suites:

- Per-module SBOMs help consumers understand the components of each individual GAV artifact.
- An aggregate SBOM helps the development team see the full dependency graph of the build run.

The two types do not necessarily replace each other. When publishing multiple independent JARs, ensure SBOMs bind to each artifact with clear identifiers/digests; do not force consumers to guess which module an aggregate SBOM describes.

## 9. Linking SBOMs to GAV, PURL, and Digests

An SBOM must identify the root component it describes. For a Maven package:

~~~text
GAV:  com.example:telemetry-core:1.5.0
PURL: pkg:maven/com.example/telemetry-core@1.5.0
SHA-256: <digest-of-telemetry-core-1.5.0.jar>
~~~

In CycloneDX, component metadata should describe the root component and dependency components with their relationships. When supported by the tool, include PURLs, versions, hashes, and supplier/license data. In SPDX, use package identities and relationships to describe components and links.

### Why Does an SBOM Also Need a Digest?

PURL/GAV identifies a package/version yet does not prove which byte-for-byte file is being referenced. When an SBOM describes a published artifact, there must be a hash of the original artifact or a release manifest linking:

- PURL/GAV.
- Filename/classifier.
- File SHA-256.
- Digest of the SBOM.
- Schema version and generator tool.

The SBOM's digest identifies the exact inventory document that was reviewed. The artifact's digest identifies the exact binary file described by the inventory. Do not confuse these two digests.

## 10. SBOM and Provenance Do Not Replace Each Other

| Question | SBOM | Build provenance |
| --- | --- | --- |
| Which dependencies does the artifact contain? | Yes | Can list input dependencies, yet does not replace an inventory |
| Which dependency versions were resolved? | Yes, if the SBOM was generated properly | Can record resolved dependencies |
| Which source commit built the artifact? | May hold metadata, yet not its primary focus | Yes |
| Which builder/workflow ran? | May record tool metadata | Yes |
| Which digest does the output artifact have? | Can describe it | Required to bind subject to digest |
| Does it prove who built it? | Not on its own | Only when the attestation is verified and the builder is trusted |
| Does it assess vulnerabilities? | Not on its own | No |

An SBOM can be signed to prove the inventory document was not altered, yet that signature does not prove the inventory is complete or came from the right build. Provenance can record the source commit and build inputs yet does not replace a readable SBOM for dependency analysis.

Publish both when requirements call for inventory and traceability. They must reference the same artifact subject or the same digest in the release manifest.

## 11. Generating Digests and Tying Them to Published Artifacts

After the final JAR/POM is produced, compute SHA-256. Linux example:

~~~bash
sha256sum target/telemetry-core-1.5.0.jar
~~~

On PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "target/telemetry-core-1.5.0.jar"
~~~

Record the digest alongside filename and GAV in the release record. After the Portal reports PUBLISHED, re-download the file from Maven Central:

~~~bash
curl --fail --location --output telemetry-core-1.5.0.jar \
  https://repo.maven.apache.org/maven2/com/example/telemetry-core/1.5.0/telemetry-core-1.5.0.jar

sha256sum telemetry-core-1.5.0.jar
~~~

Compare the downloaded digest against:

1. The stored build output digest.
2. The digest in the provenance subject.
3. The digest in the release manifest or SBOM metadata if present.

All three values must match for the exact same file. If they do not match, halt release acceptance and investigate whether a classifier, version, file, or deployment was mixed up. Do not compare filenames alone, because two files with identical names can still have different contents.

## 12. Artifact Signatures and Attestation Signatures

In Maven Central workflows, detached PGP `.asc` signatures are typically generated for artifacts such as JARs and POMs. They verify that a file corresponds to the signing key. Provenance/SBOM attestations may be signed using a separate attestation mechanism, such as envelope signatures in the in-toto/DSSE ecosystem or a signing mechanism supported by the builder.

| Evidence | What is signed/verified? | How to verify |
| --- | --- | --- |
| telemetry-core-1.5.0.jar.asc | JAR contents | GPG verify against trusted public key/fingerprint |
| telemetry-core-1.5.0.pom.asc | POM contents | GPG verify against trusted public key/fingerprint |
| Provenance attestation | Statement linking subject digest to build predicate | Verify envelope/signature and builder identity |
| SBOM attestation | SBOM contents and component subject per predicate | Verify signature, digest, and SBOM generation policy |

A JAR's PGP signature does not sign provenance; a provenance signature does not verify that the JAR has a valid `.asc`. When both mechanisms exist, verify each piece of evidence separately.

**Never store private keys or passphrases in SBOMs, provenance, release records, or CI logs.** Only public keys/certificates and signer identity details are used for verification.

## 13. Verifying Provenance Before Accepting an Artifact

Consumers or release verifiers should perform these steps:

1. Download the artifact from Maven Central and compute SHA-256.
2. Download the provenance attestation and verify its signature/envelope.
3. Determine whether the signer identity and builder ID belong to the trust policy.
4. Check that the subject digest matches the just-downloaded file.
5. Check that the source repository and commit match the approved repository/tag.
6. Check that the build type/workflow and builder comply with policy.
7. Check that resolved dependencies or referenced SBOMs have matching digests.
8. Check that the invocation ID correlates with the CI run and logs.
9. Verify the attestation was not altered after signing.

Example policy:

| Provenance field | Sample policy condition |
| --- | --- |
| Subject SHA-256 | Matches digest of JAR downloaded from Maven Central |
| Source repository | On the official repository allowlist |
| Git ref | Is a protected release tag |
| Commit | Matches an approved commit |
| Builder ID | Is the organization's release builder |
| Build type | Is a reviewed release workflow |
| Invocation ID | Exists in CI and is tied to the release record |
| Dependency/SBOM digest | Matches the archived and verified SBOM |

Inspecting JSON content alone does not authenticate provenance. If provenance is unsigned or the signer/builder cannot be verified, treat it as unverified reference metadata, not trusted evidence.

## 14. Linking Dependencies and Risk Analysis Results

SBOMs help downstream tools locate components and cross-reference vulnerability databases. For Maven, components are typically represented by PURLs:

~~~text
pkg:maven/org.slf4j/slf4j-api@2.0.16
pkg:maven/com.fasterxml.jackson.core/jackson-databind@2.18.2
pkg:maven/com.example/telemetry-core@1.5.0
~~~

When a new advisory arrives, the team can search GAV/PURLs in SBOMs to determine which releases are affected and whether the dependency appears directly or transitively.

However:

- Having an SBOM does not mean all dependencies have been scanned for vulnerabilities.
- Scanner results depend on timestamp, database, configuration, and SBOM completeness.
- A dependency with a CVE does not automatically prove the application is exploitable; version, call paths, and usage conditions must be assessed.
- License metadata may be missing or inaccurate; a separate inspection policy is needed.
- Dependencies declared in a POM are not always identical to actual dependencies across all profiles/runtimes.

Save scan results alongside timestamp and scanner/database versions if release decisions must be reproducible. Do not embed a "zero vulnerabilities" claim into an SBOM simply because a scanner returned no findings at generation time.

## 15. CI/CD Workflow for Generating Release Evidence

A pipeline can execute in the following sequence:

~~~mermaid
flowchart TD
    A["Protected tag + source commit"] --> B["Preflight repository, tag, GAV"]
    B --> C["Trusted isolated build"]
    C --> D["Tests + Maven package"]
    D --> E["Generate per-module and aggregate SBOM"]
    D --> F["Compute artifact SHA-256"]
    E --> G["Validate SBOM and component identities"]
    F --> H["Create SLSA provenance subject"]
    G --> I["Record SBOM digest"]
    I --> H
    H --> J["Sign provenance / SBOM attestations"]
    F --> K["Sign Maven artifacts"]
    J --> L["Create release evidence manifest"]
    K --> M["Create Maven Central bundle"]
    L --> M
    M --> N["Upload and publish"]
    N --> O["Download published artifacts"]
    O --> P["Recompute digest + verify PGP"]
    P --> Q["Verify provenance and SBOM links"]
    Q --> R["Store verified release record"]
~~~

### Key Steps

1. **Preflight:** confirm tag, commit, GAV, namespace, and publishing privileges.
2. **Build:** use an isolated runner, pinned toolchain, and pinned plugin versions.
3. **Test:** run required tests; archive logs/test reports.
4. **SBOM:** generate per-module and/or aggregate BOMs from the resolved dependency graph.
5. **Digest:** compute SHA-256 for every output artifact.
6. **Provenance:** generate a statement with subject digest, source commit, builder, build type, invocation, and resolved dependencies.
7. **Attest:** sign provenance/SBOM according to the builder's or organization's trust model.
8. **Package:** sign Maven artifacts, generate checksums, and build the deployment bundle.
9. **Publish:** upload, validate, and approve/publish per policy.
10. **Verify:** re-download published artifacts, compare digests, signatures, provenance, and SBOMs.
11. **Archive:** retain the release manifest and evidence long enough for investigations.

Never generate provenance before knowing the final output digest. If an artifact changes after provenance is generated, the subject digest no longer matches. In that case, regenerate digests and attestations from the final output.

## 16. Release Evidence Manifest

An internal manifest can tie all evidence together:

~~~json
{
  "release": {
    "gav": "com.example:telemetry-core:1.5.0",
    "purl": "pkg:maven/com.example/telemetry-core@1.5.0",
    "gitRepository": "https://github.com/example/telemetry-core",
    "gitTag": "v1.5.0",
    "gitCommit": "<full-commit-sha>",
    "ciRun": "<ci-run-id>"
  },
  "artifacts": [
    {
      "file": "telemetry-core-1.5.0.jar",
      "sha256": "<artifact-sha256>",
      "pgpSignature": "telemetry-core-1.5.0.jar.asc"
    },
    {
      "file": "telemetry-core-1.5.0.pom",
      "sha256": "<pom-sha256>",
      "pgpSignature": "telemetry-core-1.5.0.pom.asc"
    }
  ],
  "sbom": {
    "file": "telemetry-core-1.5.0-bom.json",
    "format": "CycloneDX",
    "schemaVersion": "1.7",
    "sha256": "<sbom-sha256>"
  },
  "provenance": {
    "file": "telemetry-core-1.5.0-provenance.json",
    "predicateType": "https://slsa.dev/provenance/v1",
    "subjectSha256": "<artifact-sha256>",
    "builderId": "https://ci.example.com/builders/release",
    "attestationBundle": "telemetry-core-1.5.0-provenance.bundle"
  },
  "portal": {
    "deploymentId": "<deployment-uuid>",
    "state": "PUBLISHED"
  }
}
~~~

This is an illustrative template, not a mandatory Maven Central schema. Crucially, every referenced file must be archived and digests must be computed from those exact files. For multi-module releases, use an artifact list rather than a single GAV; each module needs clear mapping of GAV/PURL, files, digests, and corresponding SBOM.

Never write Portal tokens, passwords, private keys, passphrases, or CI secrets into the manifest. If release evidence is published publicly, check that metadata does not contain internal URLs, sensitive runner names, user information, or security configurations that should not be disclosed.

## 17. What Needs Protection in the Build Environment

Provenance is useful only when the builder and build inputs are controlled. Basic practices:

- Protect release branches/tags and require review for workflow changes.
- Use isolated or ephemeral runners for release jobs.
- Pin the Maven Wrapper, JDK image, plugins, and actions/tools to approved versions; pin digests where supported.
- Restrict dependency repositories via an allowlist and log dependency sources.
- Never allow untrusted pull requests to access Portal tokens or signing keys.
- Issue short-lived secrets and only to jobs that need them.
- Store logs, test reports, SBOMs, provenance, and digests in an access-controlled evidence store.
- Avoid SNAPSHOTs or dynamic dependency versions in release builds.
- Review changes to POMs, plugins, and build scripts because they can execute code in CI.

A compromised build runner can produce a malicious artifact and self-declared provenance. Therefore, trust policies must rely on the builder platform and how the builder issues attestations, not merely on whether the pipeline produces a JSON file.

## 18. Common Limitations and Mistakes

| Scenario | Risk | Remediation |
| --- | --- | --- |
| Recording only GAV, not digests | Cannot identify which exact file bytes were published | Compute SHA-256 for every artifact |
| SBOM lists only direct dependencies | Misses transitive dependencies | Generate SBOM from the resolved dependency graph and inspect contents |
| SBOM omits PURL/GAV of root component | Unclear which release the inventory describes | Add root component metadata and hashes |
| Provenance records only branch name | Does not identify a specific commit | Record the full Git commit SHA |
| Provenance self-generated by untrusted script | Can be forged | Verify signatures and builder identity |
| Subject digest is the SBOM digest instead of the JAR | Fails to prove provenance applies to the binary | Put the JAR/POM artifact properly in subject; reference SBOM separately |
| Artifact changed after provenance generation | Subject digest mismatches | Regenerate digests and attestations from final files |
| SBOM exists without signature/attestation | Cannot verify who issued the document | Sign or protect the SBOM per policy |
| PGP signature valid yet signer fingerprint untrusted | Publisher identity is unconfirmed | Cross-check fingerprint via an independent channel |
| Maven Central has JAR yet provenance is missing | Consumers lack build evidence | Distribute provenance via release evidence/attestation store or published artifact classifier |
| Scanner finds zero CVEs | May simply reflect missing data at scan time | Record scanner/database versions and assessment timestamp |

### Does Maven Central Automatically Generate Provenance?

Do not assume publishing a JAR to Maven Central automatically generates SLSA provenance or an SBOM. The Publisher Portal processes deployment bundles and validation per publishing requirements; provenance/SBOMs must be generated, signed, stored, and published by the organization's pipeline or release system as designed.

If attaching SBOM/provenance as Maven classifiers, clearly define coordinates and how consumers download them, while ensuring files are packaged, signed, and checksummed per policy. If stored as a release asset or in a separate attestation service, the manifest must link accurately to the GAV and digest of the Maven Central artifact.

## 19. Self-Check Exercises

**Question 1.** Is GAV sufficient to prove a downloaded JAR file is the exact file that was built?

*Answer:* No. GAV identifies component/version; a digest such as SHA-256 is required to identify exact file contents.

**Question 2.** Which fields does a Maven PURL map from GAV?

*Answer:* Namespace is groupId, name is artifactId, and version is the Maven version; qualifiers can describe classifier/type.

**Question 3.** How do SBOM and build provenance differ?

*Answer:* SBOM describes components and dependencies; provenance describes source, builder, build inputs, and output artifacts.

**Question 4.** Why does provenance need a subject digest?

*Answer:* To bind the attestation to the exact artifact file, rather than relying only on filenames or GAV.

**Question 5.** Is an unsigned JSON file recording the right Git commit sufficiently trustworthy?

*Answer:* No. Contents can be altered or self-declared; envelope/signature and builder identity must be verified.

**Question 6.** Which goal in CycloneDX Maven Plugin produces an aggregate BOM for multi-module projects?

*Answer:* `makeAggregateBom`; `makeBom` generates a BOM per module.

**Question 7.** What should be done if a published JAR has a digest differing from the subject in provenance?

*Answer:* Halt release acceptance, check GAV/file/classifier/deployment, and investigate the source of the discrepancy; never ignore a mismatch.

**Question 8.** Does a JAR's PGP signature replace a provenance signature?

*Answer:* No. The PGP signature verifies the JAR; the attestation signature verifies the provenance/SBOM statement.

**Question 9.** Does an SBOM with zero CVE findings prove a release is completely safe?

*Answer:* No. Results depend on SBOM completeness, scanner, vulnerability database, and scan timestamp.

## 20. Official References

- SLSA — Build Provenance v1: https://slsa.dev/spec/v1.2/build-provenance
- SLSA — Provenance Overview: https://slsa.dev/spec/v1.2/provenance
- in-toto — Attestation Framework Specification: https://github.com/in-toto/attestation
- in-toto — Statement v1: https://github.com/in-toto/attestation/blob/main/spec/v1/statement.md
- CycloneDX — Maven Plugin Documentation: https://cyclonedx.github.io/cyclonedx-maven-plugin/
- CycloneDX — Aggregate BOM Goal: https://cyclonedx.github.io/cyclonedx-maven-plugin/makeAggregateBom-mojo.html
- SPDX — Specification 3.0.1: https://spdx.dev/specifications/
- Package URL — Maven Type Definition: https://github.com/package-url/purl-spec/blob/main/docs/types/definitions/maven-definition.md
- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype Central — Working with PGP Signatures: https://central.sonatype.org/publish/requirements/gpg/

**Key takeaway:** GAV/PURL identify the component; SHA-256 identifies the exact file; SBOM describes components; SLSA/in-toto provenance links output digests to source, builder, and build inputs. To trust the chain of evidence, verify signatures/attestations, builder identity, and the digest of the actual artifact downloaded from Maven Central. SBOMs and provenance must be intentionally generated, stored, and linked in the pipeline; never assume they appear automatically simply because a deployment is published.

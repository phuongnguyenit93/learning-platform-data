# Importing Third-Party Libraries into Hosted with Proper Coordinates and POM

## Lesson Objectives

A Java project occasionally has to use a library delivered by a third-party vendor as a JAR file, unavailable on Maven Central or any external repository permitted by the enterprise. If every developer copies the file into a `lib/` folder or manually installs it into their Maven local repository, builds on fresh CI runners will fail and version governance breaks down.

In **Sonatype Nexus Repository**, we can import vetted libraries into a **Maven hosted repository**. Maven clients and CI/CD use **GAV (groupId, artifactId, version)** coordinates to download both the JAR and POM through a consistent workflow. This lesson in the **Maven client** chapter focuses on **accurate coordinates, appropriate POMs, provenance, and build reproducibility**.

After this lesson, learners will be able to:

1. Distinguish when to use a Maven proxy versus when to import a third-party library into a hosted repository.
2. Choose the right GAV, packaging, and classifiers; map JAR/POM files into the Maven repository layout.
3. Handle three cases: official POM provided, JAR-only without transitive dependencies, and JAR requiring a POM with dependencies.
4. Use Maven Deploy Plugin to publish into a hosted repository with least-privilege credentials.
5. Verify results using a clean Maven client via a group repository and checksum comparisons.
6. Troubleshoot authentication errors, missing POMs, duplicate GAVs, snapshot/release policies, and differences between local cache and Nexus.
7. Establish licensing, provenance, security, retention, backup, and CI/CD testing requirements for an auditable artifact import pipeline.

> **Scope:** Examples use Nexus Repository 3 with Maven 2 format repositories and Maven 3.x compatible with the specified Maven Deploy Plugin. Menu names, policies, capabilities, and privileges depend on version/edition. Domains, vendors, and packages in this lesson are illustrative.

## 1. When Should a Third-Party Library Be Imported into Hosted?

Suppose a vendor delivers:

~~~text
vendor-release/
├── vendor-parser-2.5.0.jar
├── vendor-parser-2.5.0.pom       (may be absent)
├── vendor-parser-2.5.0.jar.sha256
└── vendor-license.txt
~~~

The application requires `vendor-parser` at build and runtime. To use it consistently across machines, the enterprise needs a distribution source with controlled access and clear version history.

| Scenario | Recommended Approach to Evaluate | Reason |
| --- | --- | --- |
| Official package already on Maven Central, approved for use | Maven **proxy** pointing to upstream | Preserves public provenance, caching, and access governance |
| Package hosted on vendor's own Maven repository, approved by organization | Maven **proxy** to vendor repository if compatible and supported | Avoids manual import for every release |
| Vendor delivers JAR/POM only via customer portal, no permitted Maven upstream | Maven **hosted** to import vetted builds | Provides internal storage and distribution per policy |
| Internal CI builds the JAR | Maven **hosted** for internal artifacts | Separates internal build/publish workflows from vendor libraries |
| Builds read from both internal hosted repos and public proxies | Maven **group** with appropriate members | Reads dependencies through a single shared URL |
| Quick temporary test on one laptop | `mvn install:install-file` may be used for exploration | Installs only on that machine; not shared with other runners |

The standard pattern is **publish to hosted, read through group**. A Maven group is not by default an upload destination for vendor artifacts.

~~~mermaid
flowchart LR
    V["Vendor: JAR / POM / checksum"]
    Q["Vet source, license, integrity"]
    I["CI / import account"]
    H["Maven hosted: maven-thirdparty"]
    G["Maven group: maven-public"]
    P["Maven Central proxy"]
    C["Maven client / CI/CD"]

    V --> Q --> I
    I -->|"deploy-file"| H
    H --> G
    P --> G
    C -->|"resolve dependency"| G
~~~

**Why not use `systemPath` or commit JARs to Git?** Those approaches tie file paths and classpaths to individual project layouts, obscure transitive dependencies, and prevent fresh runners from reproducing builds cleanly in standard Maven fashion. Nexus hosted turns the file into a dependency managed by coordinates and a POM.

## 2. Choosing Maven GAV Coordinates

A dependency has basic coordinates:

~~~text
groupId : artifactId : version
~~~

In addition, Maven distinguishes artifact type (`packaging` or type) and variants (`classifier`) when needed.

| Attribute | Example | Meaning |
| --- | --- | --- |
| `groupId` | `vn.example.thirdparty` | Managed namespace, or verified official vendor GAV |
| `artifactId` | `vendor-parser` | Module name |
| `version` | `2.5.0` | Specific artifact version |
| `packaging` | `jar` | Primary packaging type |
| `classifier` | `sources`, `javadoc` | Variant under the same GAV if provided by vendor |

Example:

~~~text
vn.example.thirdparty:vendor-parser:2.5.0
~~~

Maven repository layout constructs the **logical** path:

~~~text
vn/example/thirdparty/vendor-parser/2.5.0/
├── vendor-parser-2.5.0.jar
└── vendor-parser-2.5.0.pom
~~~

This path is the address requested by the Maven client via Nexus, not a claim that the underlying physical blob store mirrors that exact directory tree.

### 2.1. How to Choose `groupId`?

- **If the vendor published an official GAV**, cross-check the POM, release notes, and trusted source, and prefer keeping the original coordinates when permitted to distribute them.
- **If only a JAR is delivered with no verified GAV**, use a namespace controlled by the enterprise (e.g., `vn.example.thirdparty`); do not claim ownership of a vendor's namespace.
- **If the package already used a legacy GAV internally**, assess the impact before renaming; notify consumers and maintain a migration map.

For distinct libraries, do not reuse the same `artifactId` merely because they come from the same vendor.

### 2.2. One Release Version Should Map to One Deterministic Set of Bytes

If two files both named `vendor-parser-2.5.0.jar` have different SHA-256 hashes, stop the import and investigate. Never overwrite `2.5.0`, because Maven local caches or other distribution paths may still hold the earlier copy.

When a vendor ships a hotfix without bumping the version, request a new official version from the vendor or apply an approved internal revision convention (e.g., `2.5.0-internal.1`), recording the mapping to the original vendor package, checksum, and change notes. Never alter versions in a way that breaks provenance traceability.

### 2.3. Classifiers Are Not Separate Modules

The following files can belong to a single GAV:

~~~text
vendor-parser-2.5.0.jar
vendor-parser-2.5.0-sources.jar
vendor-parser-2.5.0-javadoc.jar
vendor-parser-2.5.0.pom
~~~

`sources` and `javadoc` are classifiers. Conversely, if the vendor delivers `parser-api.jar`, `parser-core.jar`, and `parser-utils.jar` as three distinct modules, give them separate GAVs/POMs and declare proper dependency relationships. Never stuff multiple modules into one artificial GAV or attach classifiers merely to reduce coordinate count.

## 3. Role of the POM for Third-Party Libraries

The **JAR** holds bytecode and resources. The **POM** describes Maven coordinates and metadata helping clients understand how to consume the package, especially **transitive dependencies**.

Example consumer declaration:

~~~xml
<dependency>
  <groupId>vn.example.thirdparty</groupId>
  <artifactId>vendor-parser</artifactId>
  <version>2.5.0</version>
</dependency>
~~~

Maven needs the POM to know what other libraries, versions, and scopes the artifact requires, and whether a parent POM or dependency management applies. Having a JAR in Nexus alone does not guarantee an application will run on a clean classpath.

### 3.1. Three Ways to Prepare a POM

| Input | Option | What Must Be Verified |
| --- | --- | --- |
| Vendor provides JAR and valid POM | Use **vendor POM** with `-DpomFile` | GAV, parent, dependencies, BOM, version, and license |
| Only JAR; verified no transitive dependencies needed | Use **generated POM** via `-DgeneratePom=true` | Minimal POM knows nothing about external dependencies |
| Only JAR; documentation indicates dependencies exist | **Author a verified POM** | Group/artifact/version, scope, optional, exclusions, and parent |

Do not auto-generate a POM and conclude "upload succeeded, therefore dependencies are complete."

### 3.2. Illustrative Minimal POM

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>vn.example.thirdparty</groupId>
  <artifactId>vendor-parser</artifactId>
  <version>2.5.0</version>
  <packaging>jar</packaging>
  <name>Vendor Parser - Internal Distribution</name>
  <description>Third-party library distributed internally after vetting.</description>
</project>
~~~

Save this file as `vendor-parser-2.5.0.pom` when authoring manually. **The POM above declares no dependencies.** It is suitable only if verified to require no transitive dependencies or if another explicit dependency strategy exists.

Do not populate `<licenses>` with a license guessed from the vendor's name. Actual license terms must be verified.

### 3.3. POM with Dependencies

*Hypothetical example:* vendor documentation states `vendor-parser` version `2.5.0` requires SLF4J API `2.0.13`. Add inside `<project>`:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <version>2.0.13</version>
  </dependency>
</dependencies>
~~~

**This is an instructional syntax example, not factual information about a real vendor package.** Declare only dependencies verified against the original POM, vendor documentation, and testing. Declaring an incorrect dependency version can cause compatibility errors or pull unwanted libraries onto the classpath.

Attributes to verify: `compile`, `runtime`, `provided`, `test`, `optional`, `exclusions`, parent POM, BOM, and `dependencyManagement`. A POM referencing an unreachable `<parent>` can still cause Maven to fail even after the JAR is uploaded.

### 3.4. When to Use the Original POM?

If the vendor ships a valid POM, use it to preserve the dependency graph and version metadata published by the supplier. If the original POM contains non-compliant repository URLs or an unavailable parent/BOM, do not silently delete the hard parts; evaluate one of these options:

- Configure a Maven proxy to a compatible trusted source per policy.
- Import the official dependent POMs/modules if permitted and provenance is verified.
- Construct an approved internal replacement POM, archiving both the original and a record of changes.

## 4. Verifying Provenance, Licenses, and Checksums Before Publishing

Importing a JAR into a hosted repository makes it trusted by dozens of pipelines. Therefore, the workflow must begin with **artifact verification**, not merely checking if the file is readable.

### 4.1. Artifact Import Evidence

1. **Delivery source:** vendor, release version, delivery channel, ticket or work request ID.
2. **Usage/distribution rights:** does the license allow internal storage and distribution across target consumers?
3. **Trusted hash:** SHA-256 from an independent trusted source to match against JAR bytes.
4. **Signature if available:** verify using publisher keys and approval workflow; a hash alone does not prove sender identity.
5. **Security vetting:** review dependencies, vulnerabilities, licenses, and SCA/SBOM requirements per policy.
6. **GAV + POM:** map which files correspond to which coordinates; verify complete dependencies.
7. **Approver/owner:** who owns this vendor package, patching, and future upgrades?
8. **Retention:** which versions must be kept for rebuilds, rollbacks, or audits?

A copy of a JAR inside Nexus Repository **does not automatically prove** it is safe or licensed for distribution. Signature verification, vulnerability scanning, SBOMs, licensing, and provenance require proper processes and tools.

### 4.2. Computing SHA-256

On Linux or environments with `sha256sum`:

~~~bash
sha256sum ./incoming/vendor-parser-2.5.0.jar
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash -LiteralPath .\incoming\vendor-parser-2.5.0.jar -Algorithm SHA256
~~~

Record both the computed hash and the vendor's reference hash in the import record. If the two hashes differ, **do not publish**, even if the filename matches.

### 4.3. Checking Availability of Related Dependencies

If the original POM requires packages already available on Maven Central and approved for use, let clients download them through the Maven proxy. Avoid downloading batches of public dependencies from the Internet and importing them into hosted without clear justification, licensing, and maintenance plans, as doing so obscures provenance and adds administrative overhead.

## 5. Preparing Nexus Maven Hosted and Read Group Repositories

Create a **Maven 2 (hosted)** repository dedicated to approved third-party packages, such as `maven-thirdparty`.

| Setting | Example | Meaning |
| --- | --- | --- |
| Repository type | Maven 2 (hosted) | Destination to publish JAR and POM |
| Name | `maven-thirdparty` | Separated from internal CI-built outputs |
| Version policy | Release | For official vendor releases |
| Layout policy | Strict if appropriate | Enforces standard Maven layout |
| Deployment policy | Disable redeploy if available and appropriate | Prevents arbitrary byte replacement of releases |
| Blob store | Version-supported backend | Stores JAR/POM content safely |
| Publish permission | Dedicated import account | Prevents regular users from altering artifacts |

Illustrative upload endpoint:

~~~text
https://nexus.example.internal/repository/maven-thirdparty/
~~~

For consumers to read from a single shared URL, add `maven-thirdparty` to an appropriate Maven group, such as `maven-public`:

~~~text
maven-public (group)
├── maven-releases      (hosted internal artifacts)
├── maven-thirdparty    (hosted imported artifacts)
└── maven-central-proxy (proxy to approved Maven source)
~~~

Example read group URL:

~~~text
https://nexus.example.internal/repository/maven-public/
~~~

**Do not publish to the group by default.** The clear model is uploading to `maven-thirdparty`, while Maven clients `resolve` via `maven-public`. Member rules, resolution order, and caching must be verified, especially if a hosted repo and proxy share the same GAV.

### 5.1. Releases vs. Snapshots

If the vendor provides a fixed release `2.5.0`, import it into a hosted repository with **Release** policy. If using a build like `2.6.0-SNAPSHOT`, you need a snapshot-policy repository and a different retention plan. Never rename a version to `-SNAPSHOT` just to bypass release overwrite restrictions.

## 6. Preparing Maven Settings and Login Credentials

The `deploy:deploy-file` command uses `repositoryId` to look up the `<server>` entry in `settings.xml`. **IDs must match exactly**; the Nexus repository name can differ from the ID used in the Maven client.

Example `ci-import-settings.xml`:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-thirdparty</id>
      <username>ENV_NEXUS_IMPORT_USER</username>
      <password>ENV_NEXUS_IMPORT_TOKEN</password>
    </server>
  </servers>
</settings>
~~~

In this example, **`ENV_NEXUS_IMPORT_USER` and `ENV_NEXUS_IMPORT_TOKEN` are placeholders**, not Maven syntax that reads variables automatically. In real runs, CI must generate a secure temporary settings file or use variable interpolation syntax supported by the Maven version, with secrets supplied at runtime; avoid printing token-bearing files to logs and never commit files with real credentials.

| Field | Role |
| --- | --- |
| `<server><id>nexus-thirdparty</id>` | Maven credentials for publishing |
| `-DrepositoryId=nexus-thirdparty` | Selects credentials with matching ID in settings |
| `-Durl=https://.../maven-thirdparty/` | Selects target Nexus hosted repo |
| `maven-public` | Group URL for clients to read, not a publish target |

Apply least privilege to the importer account: publish access on the target hosted repo only; no permission to edit users/roles, delete repositories, or administer Nexus.

**Prerequisite before calling `deploy-file`:** Maven must be able to resolve the pinned Maven Deploy Plugin and its dependencies. In air-gapped networks or fresh runners, ensure a valid proxy/cache/plugin repository is ready; failures to download the plugin happen before Nexus receives any upload.

## 7. Case A — Vendor Provides JAR and Original POM

This is the ideal case when the vendor ships a valid POM.

~~~text
incoming/
├── vendor-parser-2.5.0.jar
└── vendor-parser-2.5.0.pom
~~~

Before publishing, read the POM and check GAV, packaging, dependencies, parent/BOM, and vendor info. With Maven Deploy Plugin, illustrative command:

~~~bash
mvn --batch-mode --settings ./ci-import-settings.xml \
  org.apache.maven.plugins:maven-deploy-plugin:3.1.3:deploy-file \
  -Dfile=./incoming/vendor-parser-2.5.0.jar \
  -DpomFile=./incoming/vendor-parser-2.5.0.pom \
  -DrepositoryId=nexus-thirdparty \
  -Durl=https://nexus.example.internal/repository/maven-thirdparty/
~~~

Explanation:

- `-Dfile` specifies the JAR bytes to upload.
- `-DpomFile` uses the original POM to preserve coordinates and dependency metadata.
- `-DrepositoryId` maps to `server.id` in Maven settings.
- `-Durl` is the hosted repository, not the read group.
- The plugin version is pinned in the command for reproducibility; confirm plugin `3.1.3` fits your Maven/JDK and policy before production runs.

**PowerShell:** the commands above use trailing backslashes in Bash syntax. In Windows PowerShell, merge into a single line or use PowerShell's own line continuation syntax.

### 7.1. What to Check in the Vendor POM

- Do `groupId`, `artifactId`, and `version` match the vendor's published information?
- Does `packaging=jar` match the delivered file?
- Can `parent`, `dependencyManagement`, and imported BOMs resolve from permitted repositories?
- Are `dependencies` and scopes appropriate for this version?
- Does the POM declare non-compliant repository URLs or sensitive details?
- Are additional modules, native files, or classifiers required that the vendor omitted?

Uploading the JAR successfully **does not prove the POM or dependency graph is valid**. You must still run a client smoke test and runtime tests after upload.

## 8. Case B — JAR Only, No POM

Once verified that the library has no transitive dependencies, Maven Deploy Plugin can generate a minimal POM:

~~~bash
mvn --batch-mode --settings ./ci-import-settings.xml \
  org.apache.maven.plugins:maven-deploy-plugin:3.1.3:deploy-file \
  -Dfile=./incoming/vendor-parser-2.5.0.jar \
  -DgroupId=vn.example.thirdparty \
  -DartifactId=vendor-parser \
  -Dversion=2.5.0 \
  -Dpackaging=jar \
  -DgeneratePom=true \
  -DrepositoryId=nexus-thirdparty \
  -Durl=https://nexus.example.internal/repository/maven-thirdparty/
~~~

Points to remember:

- `-DgeneratePom=true` creates minimal Maven metadata from the supplied GAV.
- The plugin **does not inspect the JAR to infer dependencies** and does not verify licenses.
- If the library has runtime dependencies, an auto-generated POM can cause `NoClassDefFoundError` or `ClassNotFoundException` in consumers.
- If the name/version is wrong, an invalid Maven GAV gets published and may persist because release policy blocks redeploys.

Do not fall back to this option just because the vendor POM errored; diagnose the error and validate replacement metadata.

## 9. Case C — Authoring a POM with Verified Dependencies

When a vendor provides no POM yet documentation explicitly states which dependencies the library requires, the import team must craft a **verified POM**. This involves accurately describing dependency relationships, not simply renaming files.

Hypothetical example where the vendor confirms `vendor-parser:2.5.0` uses `org.slf4j:slf4j-api:2.0.13`, with a complete POM:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>vn.example.thirdparty</groupId>
  <artifactId>vendor-parser</artifactId>
  <version>2.5.0</version>
  <packaging>jar</packaging>
  <name>Vendor Parser - Approved Internal Distribution</name>

  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.13</version>
    </dependency>
  </dependencies>
</project>
~~~

**Academic warning:** this is solely an XML syntax example; it does not assert any real vendor product needs SLF4J. Replace all dependencies with the exact vendor-verified list and versions.

Save the POM as `incoming/vendor-parser-2.5.0.pom` and use the command from **section 7** with `-DpomFile`. Never use a generated POM instead of an authored POM when real dependencies exist.

### 9.1. Metadata Easily Missed

- **Parent POM/BOM:** if the POM inherits dependency versions from a parent or imports a BOM, ensure those POMs are resolvable from approved repositories.
- **Scope:** `compile`, `runtime`, `provided`, and `test` are not interchangeable; wrong scopes can cause missing classes at runtime or leak unnecessary dependencies to consumers.
- **Optional/exclusions:** affect how transitive dependencies propagate to downstream projects.
- **Classifiers/native binaries:** a library may require `sources`, `tests`, or native artifacts handled appropriately; never assume one JAR is always sufficient.
- **Dependency conflicts:** the same transitive package may appear at multiple versions; evaluate `dependencyManagement`, Maven dependency mediation, and compatibility.

### 9.2. When a Vendor Delivers Multiple Modules

Suppose a vendor ships three distinct module JARs:

~~~text
vendor-api-2.5.0.jar
vendor-core-2.5.0.jar
vendor-adapters-2.5.0.jar
~~~

Each module should normally have its own GAV/POM; if `vendor-adapters` depends on `vendor-core`, declare that dependency properly. Do not bundle all three under one coordinate expecting Maven to assemble the classpath. Nor should you attach classifiers merely because all three came from the same ZIP archive: classifiers belong to variants of **the same module**.

### 9.3. Import Order and Immutability

If module A's POM depends on module B, verify B is already available or import in dependency order so consumers can resolve completely. Importing a flawed POM into a release hosted repo that forbids redeploy may require a corrective revision version or an approved release-fix procedure. Always verify the POM **before** the initial publish.

## 10. Reading Back Through the Maven Group with a Clean Local Cache

A successful upload is only **half** the workflow. You must prove a separate Maven client can download the right GAV, JAR, POM, and dependencies through the approved endpoint.

### 10.1. Use Group Instead of Hosted URL in Projects

Example `ci-read-settings.xml` for CI builds:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

If the group requires login, configure `<server>` with ID **`nexus-maven-public`** and read credentials from a secret manager. Do not distribute importer credentials with publish privileges to all developers or CI runners.

A mirror redirects **known, matching** repositories to the group URL. It does not automatically enable snapshot repositories or declare sources unknown to Maven; adjust profile/repository policies if SNAPSHOTs are actually used.

### 10.2. Testing with Maven Dependency Plugin

Run from a working directory with Maven and a valid settings file:

~~~bash
mvn --batch-mode --settings ./ci-read-settings.xml \
  -Dmaven.repo.local=./.m2-thirdparty-verify \
  org.apache.maven.plugins:maven-dependency-plugin:3.6.1:get \
  -Dartifact=vn.example.thirdparty:vendor-parser:2.5.0 \
  -Dtransitive=true
~~~

This command uses a temporary Maven local repository `./.m2-thirdparty-verify` to avoid false passes from an already cached JAR. The Maven Dependency Plugin version is pinned as an example; before production adoption, confirm plugin policies and compatibility with your Maven/JDK.

With `-Dtransitive=true`, Maven also attempts to resolve dependencies declared in the POM. That catches missing parents/BOMs or dependencies, yet **does not guarantee the program runs properly**. A real consumer project must compile and test against the library.

### 10.3. Consumer Project Using the Dependency Normally

In the consuming application's `pom.xml`:

~~~xml
<dependencies>
  <dependency>
    <groupId>vn.example.thirdparty</groupId>
    <artifactId>vendor-parser</artifactId>
    <version>2.5.0</version>
  </dependency>
</dependencies>
~~~

This snippet sits inside `<project>`, not as a full POM. If the application already has `<dependencies>`, simply add the `<dependency>` element inside it.

Inspect the dependency graph using a configured Maven project:

~~~bash
mvn --batch-mode --settings ./ci-read-settings.xml \
  -Dmaven.repo.local=./.m2-consumer-test \
  dependency:tree

mvn --batch-mode --settings ./ci-read-settings.xml \
  -Dmaven.repo.local=./.m2-consumer-test \
  clean verify
~~~

During testing, inspect the dependency tree, plugin resolution logs, and runtime smoke tests. Even with a valid dependency graph, a Maven build can still lack native libraries, environment variables, license keys, or dynamically loaded classes via reflection; vendor requirements must be validated against real use cases.

### 10.4. Checking JAR and POM via Logical URL

After uploading with the right GAV, both paths in the group take the form:

~~~text
https://nexus.example.internal/repository/maven-public/vn/example/thirdparty/vendor-parser/2.5.0/vendor-parser-2.5.0.jar

https://nexus.example.internal/repository/maven-public/vn/example/thirdparty/vendor-parser/2.5.0/vendor-parser-2.5.0.pom
~~~

Download the JAR to verify SHA-256 (in an environment where directory `retrieved` exists):

~~~bash
curl --fail --location \
  --output ./retrieved/vendor-parser-2.5.0.jar \
  "https://nexus.example.internal/repository/maven-public/vn/example/thirdparty/vendor-parser/2.5.0/vendor-parser-2.5.0.jar"

sha256sum ./retrieved/vendor-parser-2.5.0.jar
~~~

If authentication is required, supply read credentials securely; avoid placing tokens directly on the command line or in logs. Also inspect the downloaded POM contents; checking that the JAR returns `200 OK` alone is not enough to prove the Maven dependency works.

## 11. Difference Between Maven Local Install and Deploying to Nexus

Three commands are frequently confused:

| Maven Command | Artifact Location | Use Case |
| --- | --- | --- |
| `install:install-file` | `~/.m2/repository` or specified local repository on current machine | Local exploration; not shared with other CI runners |
| `deploy:deploy-file` | Remote Maven repository such as Nexus **hosted** | Importing vendor JAR/POM or standalone files |
| `deploy` | Remote repository per Maven project's `distributionManagement` | Publishing artifacts built by standard Maven projects |

A developer using `install:install-file` can build successfully on a laptop while a fresh CI runner fails with a missing dependency. To verify Nexus, always run from a fresh local cache or clean runner and inspect the URL Maven accesses.

### 11.1. Why Is `systemPath` Usually Unsuitable?

Example Maven configuration pointing to a file inside the source tree:

~~~xml
<dependency>
  <groupId>vn.example.thirdparty</groupId>
  <artifactId>vendor-parser</artifactId>
  <version>2.5.0</version>
  <scope>system</scope>
  <systemPath>PATH_TO_LOCAL_LIB/vendor-parser-2.5.0.jar</systemPath>
</dependency>
~~~

This only illustrates the mechanism; Maven requires a valid system path, and this approach prevents Maven from distributing the JAR/POM as a normal dependency. For CI/CD using Nexus, use standard GAVs and repositories rather than relying on local files per machine.

## 12. Access Control and Release Immutability

### 12.1. Clear Role Separation

| Principal | Required Permissions | Should Not Be Allowed |
| --- | --- | --- |
| Importer CI / platform team | Upload approved vendor packages to `maven-thirdparty` | Full Nexus administration, modifying other repos |
| Developer / CI reader | Read approved Maven groups | Upload, delete, alter repository config |
| Internal CI publisher | Publish company-built artifacts to hosted repo | Alter approved vendor libraries |
| Administrator | Controlled repo/role/cleanup administration | Using admin credentials as secrets in all pipelines |

Verify **negative permissions**: `ci-reader` can download the JAR yet must be denied if attempting to upload to the hosted repo; the importer cannot modify roles or delete other repositories. Actual privileges must be verified against the privilege model and Nexus version.

### 12.2. Once Used, a Release Must Not Be Overwritten

A release GAV should refer deterministically to approved content. If hosted policy disables redeploy, a second upload attempt is rejected. **This is likely an intended control**, not a reason to disable the policy across all repositories.

If an imported JAR or POM is discovered to be flawed:

1. Identify all consumers using that GAV, deployed environments, and recorded checksums.
2. Compare the imported files against the vendor package and approval record.
3. Choose an approved corrective revision/new version or a controlled remediation procedure per organizational policy.
4. Notify consumers and test the change on a clean runner.
5. Retain data needed for rollback/investigation; avoid manually deleting physical artifacts from the blob store.

### 12.3. Network Errors During Upload

If Maven reports a timeout at the end of `deploy-file`, do not assume the JAR failed to write to the hosted repo. Before retrying:

- Inspect Nexus logs and artifact upload state.
- Use a supported API or GET URL to check whether both JAR and POM exist with matching checksums.
- If complete, do not re-upload just because the client missed the response.
- If data is inconsistent, investigate and execute a supported recovery process.
- Never disable immutability policies or edit the database/blob store directly to "allow re-running."

## 13. Standard CI/CD Workflow for Importing Third-Party Libraries

An import pipeline can be structured into control gates:

~~~mermaid
flowchart TD
    A["Request to import vendor package"]
    B["Verify license, source, SHA-256, and signature if available"]
    C["Finalize GAV, POM, and dependencies"]
    D["Import approval"]
    E["CI deploy-file to hosted"]
    F["Clean Maven client downloads via group"]
    G["Compare checksums, test dependency graph, and runtime"]
    H["Record manifest, retention, and backup"]

    A --> B --> C --> D --> E --> F --> G --> H
~~~

**Managed pipeline inputs:** original JAR/POM files, hashes, GAV, approval record, and Maven plugin version. Secrets are injected at runtime. The job must fail if verification is missing or if the GAV already exists with a different checksum.

**Acceptance outputs:** recorded hosted/group URLs, coordinates, hash of re-downloaded bytes, consumer test job, approver, vendor version, and security/license scan results. Artifacts must be retained long enough for rebuilds and rollbacks as needed.

### 13.1. State-Control Pseudocode Example

~~~text
Receive approved JAR/POM
  |
  +-- SHA-256 does not match trusted source --> STOP
  |
  +-- POM/GAV/dependencies unverified --> STOP
  |
  +-- GAV already exists:
  |     |
  |     +-- Bytes/POM match record --> verify, do not re-upload
  |     |
  |     +-- Bytes/POM differ from record --> STOP, require new version
  |
  +-- New GAV --> deploy-file to hosted using importer account
  |
  +-- Pull from group using clean runner
  |
  +-- Compare checksums, dependency:tree, consumer smoke test
  |
  +-- Record result, distribute to consuming projects
~~~

The goal is to **prevent unvetted imports, prevent byte mutations on an existing version, and catch flawed POMs before multiple projects depend on them**.

## 14. Troubleshooting

| Symptom | Causes to Distinguish | What to Check |
| --- | --- | --- |
| `401 Unauthorized` during deploy | Wrong/expired credentials, `server.id` differs from `repositoryId` | Check IDs, auth realm/token, settings read by Maven |
| `403 Forbidden` | Account lacks publish privilege | Check hosted permissions; do not switch to admin just to bypass |
| `400` or `409` | Policy mismatch, wrong GAV/path, asset exists, or redeploy blocked | Check Nexus message, repository version/deployment policy |
| Cannot download Maven Deploy Plugin | Plugin missing from proxy/local cache or TLS/egress failure | Check plugin repositories, mirror, and network |
| Upload succeeded yet group returns `404` | Group excludes hosted repo, wrong GAV, policy, or missing POM/JAR | Check hosted URL, group membership, and assets |
| `ClassNotFoundException` at runtime | Missing dependencies in POM, wrong scope, or separate runtime needs | Check `dependency:tree`, vendor docs, and smoke tests |
| `Non-resolvable parent POM` | Vendor POM's parent/BOM unreachable | Check original POM, upstream/hosted, parent version |
| Artifact checksum differs from input | Wrong file imported, source changed, or duplicate GAV | Compare SHA-256, vendor record, hosted asset |
| Laptop builds, fresh CI fails | Maven local install/cache masks missing file in Nexus | Run with isolated `maven.repo.local`, check actual URL |
| Maven goes to Central instead of Nexus | Mirror/settings not applied | Check `--settings`, `mirrorOf`, resolution logs |
| TLS error `PKIX path building failed` | JDK truststore does not trust CA/certificate chain | Fix CA and hostname; do not disable TLS verification |
| Group returns unexpected JAR | GAV collision between hosted and proxy, cache, or member order change | Compare SHA-256, members, metadata, source |
| Release needed for rollback is gone | Retention/cleanup deleted asset, missing backup | Check backup, restore, and retention policies |

### 14.1. Runbook When Upload Succeeds Yet Maven Cannot Find It

1. Identify the exact **GAV coordinates and hosted URL** used by `deploy-file`.
2. Verify both **JAR and POM** exist in the hosted repo at the expected path.
3. Confirm `maven-public` includes `maven-thirdparty` with matching format and policy.
4. Check `settings.xml`/mirror in the exact runner and read account.
5. Test Maven with an isolated local repository to avoid false passes/failures from caches.
6. Distinguish `401/403`, `404`, `5xx`, TLS errors, and metadata errors.
7. Download JAR/POM bytes via a supported GET URL, compare checksums, and run consumer tests.
8. Document root cause, remediation, and impact on released versions.

### 14.2. Runbook When a POM Lacks Dependencies

1. Read the POM in Nexus and the original vendor POM/documentation.
2. Check parent, BOM, `dependencies`, scopes, optionals, and exclusions.
3. Run `dependency:tree` from a consuming project on a clean runner/cache.
4. Verify all required dependencies exist in permitted hosted/proxy repositories.
5. Test code paths actually invoking the library at compile and runtime.
6. If a release POM is already flawed, remediate via an approved release/revision workflow rather than silently replacing bytes at the same GAV.

## 15. Retention, Backup, and Recovery

A JAR/POM imported into hosted can be a hard prerequisite for CI to rebuild applications or deploy patches. **Hosted does not replace backups.**

- **Retention:** retain GAVs actively used in production and versions within rollback windows; distinguish releases from snapshots.
- **Backup:** protect both blobs and metadata/datastore plus configuration using methods supported by that Nexus version.
- **Restore test:** restore into an isolated environment, verify repositories, read permissions, GET POM/JAR, and SHA-256, then run consumer Maven tests.
- **RPO/RTO:** define acceptable data loss and recovery time objectives matched to pipeline impact.
- **Vendor originals:** store original inputs and verification records in a governed system for investigation or re-import if needed, avoiding sole reliance on personal emails.

Remember that a Maven group only provides a read path: **a group does not keep an independent copy** of JARs uploaded to a hosted repo. Cleanup deleting a hosted release can break builds even while the group exists and the Nexus UI remains up.

## 16. Practice Exercises

### Exercise 1 — Choosing Proxy vs. Hosted

The library `org.apache.commons:commons-lang3` is already on Maven Central and approved by the company. A team wants to download the JAR and upload it to hosted "to avoid depending on the Internet."

**Question:** which solution should be evaluated first? When does hosted still make sense?

*Hint:* A Maven proxy is usually appropriate when a permitted official upstream exists; caching serves already-fetched content, though it does not guarantee offline availability for every version. Hosted is for private artifacts, artifacts without an approved upstream, or controlled internal distributions with source and license vetting.

### Exercise 2 — Choosing GAV

A vendor delivers `ledger-connector-4.2.1.jar` with SHA-256 but no Maven GAV. The company manages namespace `vn.example.thirdparty`.

**Task:** propose a GAV and Maven path; list at least four steps before publishing.

*Reference answer:* `vn.example.thirdparty:ledger-connector:4.2.1`; asset path `vn/example/thirdparty/ledger-connector/4.2.1/ledger-connector-4.2.1.jar`. Verify source, license, checksum, dependencies/POM, permissions, and hosted policy before uploading.

### Exercise 3 — Generated POM Missing Dependencies

A team uses `-DgeneratePom=true` to import a JAR. `dependency:get` succeeds, yet the application fails at runtime with `NoClassDefFoundError`.

**Question:** what is the likely cause and how do you fix it?

*Reference answer:* The minimal POM lacks dependencies; an older local classpath may have masked the missing files. Check vendor documentation, POM, dependency tree, and runtime. Author a proper POM and publish a controlled revision version if the old GAV is already in use.

### Exercise 4 — Mismatched `repositoryId`

Maven settings has `server.id=maven-thirdparty`, while `deploy-file` passes `-DrepositoryId=nexus-thirdparty`; Nexus returns an auth error.

**Task:** identify what is wrong.

*Reference answer:* Maven selects credentials where `repositoryId` matches `server.id`; align the IDs and ensure secrets load securely. The Nexus repository name does not automatically make Maven pick server credentials.

### Exercise 5 — Same Version, Different Checksum

A vendor sends a new `2.5.0` build whose SHA-256 differs from the `2.5.0` artifact already used by 20 projects. The importer proposes turning off Disable redeploy.

**Question:** what must be done first?

*Reference answer:* Stop the import, verify the source and why bytes changed; inventory consumers, choose an approved version/revision, run regression tests, and keep records. Overwriting the same GAV can cause different runners to download different bytes.

### Exercise 6 — Recovery After Data Loss

A team backed up a single JAR file without its POM, metadata/datastore, or repository configuration. Nexus is reinstalled with the old read group.

**Question:** why might builds still fail? What must be improved?

*Reference answer:* A lone JAR does not recreate GAV mappings, POM/dependencies, or permissions. Perform consistent Nexus backups using supported procedures, practice restores, download artifacts via the group, compare hashes, and run consumer tests.

## 17. Acceptance Checklist

| Item to Verify | Recommended Evidence |
| --- | --- |
| Source | Vendor, delivery channel, release version, SHA-256/signature where available |
| License | Internal usage and distribution rights confirmed |
| GAV | Accurate group/artifact/version/packaging/classifier without conflicting duplicates |
| POM | Original or authored POM reviewed; complete dependencies |
| Hosted | `maven-thirdparty` has matching version/layout/deployment policies |
| Credentials | `repositoryId` matches `server.id`; secrets kept out of Git |
| Read path | Maven group includes hosted repo and CI uses the mirror URL |
| Integrity | Hash of re-downloaded JAR bytes matches approved package |
| Dependency graph | Consuming project resolves POM and transitive dependencies from a clean local cache |
| Runtime | Smoke test invoking the library passes |
| Permissions | Reader cannot upload; importer lacks admin privileges |
| Immutability | A release GAV does not have its bytes arbitrarily altered |
| CI/CD | Approved import workflow, test jobs, and traceability records |
| Retention | Versions in use or within rollback windows are protected |
| Backup/restore | Restore drill verified for JAR/POM via Maven client |
| Ownership | Assigned owner for vendor updates, vulnerabilities, and upgrades |

## 18. Summary

**Importing a third-party JAR into a Nexus Maven hosted repository is a controlled release activity comprising source verification, accurate GAV selection, and providing a POM that reflects real dependencies.** When the vendor ships a valid POM, import it alongside the JAR using `deploy:deploy-file` with `-DpomFile`. If only a JAR exists with no transitive dependencies, a generated POM may suffice; if dependencies are needed, author a verified POM.

The standard flow is **publish to Maven hosted** via a dedicated importer account, **read via Maven group** on developer/CI machines, and verify from a clean local cache. Cross-check JAR/POM checksums, run dependency resolution and consumer tests, and protect releases with immutability policies, retention, and tested backups. Following these steps turns third-party libraries into governed, reproducible, and auditable CI/CD dependencies.

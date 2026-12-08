# Signing Artifacts with the Gradle Signing Plugin and Managing Keys Outside Source

## 1. Goal and real-world problem

A Java team can produce a **JAR**, **sources JAR**, **Javadoc JAR**, and **Maven publication** with Gradle. However, when an artifact is downloaded from a repository, users also need to know: **were these contents modified after being signed by the publisher, and who owns the signing key?** That is why publishing workflows commonly include **digital signatures**.

Gradle provides the **Signing plugin** to sign artifacts and metadata with **OpenPGP**. Signatures are typically published as **`.asc`** files alongside the JAR/POM/module metadata. A recipient can use a **trusted public key** to verify that the contents have not changed since the holder of the private key signed them.

However, having a signature **does not automatically make an artifact safe**. If the private key is leaked, CI is compromised, the public key is not verified through a trusted channel, or the code already contains vulnerabilities, the signature can still be cryptographically valid. Signing is one layer of **software supply-chain security**; it does not replace testing, dependency verification, SBOMs, provenance, code review, and release authorization.

This lesson belongs to the **Artifact Publishing** group of **Build Tool Gradle**, directly addressing **"Signing artifacts with the Signing plugin and managing keys outside source"**.

After studying this lesson, you will be able to:

1. Explain OpenPGP digital signatures, private/public keys, fingerprints, passphrases, and detached signatures.
2. Know which tasks the Signing plugin provides and how it integrates with **`maven-publish`**.
3. Sign a **`MavenPublication`**, task output, or configuration artifacts using Gradle Groovy DSL syntax.
4. Use **`useInMemoryPgpKeys(...)`** to receive a private key from environment variables/CI secret stores without writing private keys into the repository.
5. Know the **`useGpgCmd()`** option when keeping keys in GnuPG and `gpg-agent` outside the Gradle build script.
6. Design mandatory signing for releases and optional signing for snapshots/local development per policy.
7. Run a **Java 17 + Gradle** example producing a JAR, sources/Javadoc JARs, POM, Gradle Module Metadata, and signatures.
8. Use **`gpg --verify`** to verify detached signatures with an authenticated public key.
9. Distinguish **`sign`**, **`publish`**, **`publishToMavenLocal`**, **`assemble`**, and **`build`**, and avoid signing first and modifying bytes afterward.
10. Configure secure release CI without exposing keys to untrusted pull requests, without printing secrets, and while thoroughly verifying outputs.
11. Diagnose missing credentials, wrong passphrases, missing signatures, fingerprint mismatches, revoked/expired keys, and publication task wiring errors.
12. Establish key rotation, revocation, backup, least privilege, secret retention, and audit procedures.

## 2. Mental model: build, sign, publish, verify

~~~text
Source code + dependency graph
               |
               v
        Gradle Java build
        compile / test / jar
               |
               +-- JAR
               +-- Sources JAR
               +-- Javadoc JAR
               +-- POM
               +-- Gradle Module Metadata
               |
               v
       Signing plugin Sign task
          Private OpenPGP key
     (CI secret / gpg-agent / vault)
               |
               v
        Detached *.asc signatures
               |
               v
        Maven publication/repository
               |
               v
       Consumer downloads artifacts
               |
               v
      Verify with trusted public key
               |
               +-- Valid signature for these bytes?
               +-- Expected full fingerprint?
               +-- Key current/revoked?
               +-- Artifact coordinate/version?
~~~

Distinguish:

- **Build artifact:** creates JAR/POM/module metadata.
- **Sign artifact:** uses a private key to generate signatures authenticating each file's bytes.
- **Publish artifact:** uploads artifacts, metadata, and signatures to a repository.
- **Verify artifact:** checks the signature against a public key and expected identity/fingerprint.
- **Trust artifact:** decides to use the artifact based on signature, distribution source, review, SBOM, tests, and policy combined.

A **`.asc`** file is not an encrypted JAR: the JAR remains publicly readable. A detached signature serves to **verify integrity and association with a signing key**, not to keep contents confidential.

## 3. OpenPGP, keys, and detached signatures

### 3.1. Public key and private key

An OpenPGP key pair consists of:

- **Private/secret key**: used to create signatures; must be protected, never committed, and never printed to logs.
- **Public key**: allows consumers to verify signatures; can be distributed widely, though identity/fingerprint must be authenticated.
- **Fingerprint**: stronger key identifier than a short key ID; used for verification over trusted channels.
- **Passphrase**: protects the private key at rest; not the public key, and not a substitute for access controls on key material.
- **Key ID**: part of a fingerprint; helpful for searching keys, though short IDs can collide and must not be treated as sole proof of trust.
- **Signing subkey**: a subkey dedicated to signing, which can be rotated/revoked without handing the master private key to CI.

A private key can leak via source repositories, build logs, command history, CI environment dumps, untrusted PR builds, artifact uploads, or runners retaining secrets after a job. Therefore **not committing the key** is only the bare minimum requirement.

### 3.2. Detached ASCII-armored signature

A Maven repository may contain:

~~~text
signed-artifact-lab-1.0.0.jar
signed-artifact-lab-1.0.0.jar.asc
signed-artifact-lab-1.0.0.pom
signed-artifact-lab-1.0.0.pom.asc
signed-artifact-lab-1.0.0-sources.jar
signed-artifact-lab-1.0.0-sources.jar.asc
signed-artifact-lab-1.0.0-javadoc.jar
signed-artifact-lab-1.0.0-javadoc.jar.asc
signed-artifact-lab-1.0.0.module
signed-artifact-lab-1.0.0.module.asc
~~~

The list above shows **files that can appear** when a publication includes JAR, sources, Javadoc, and Gradle metadata; not every Maven repository stores or displays identical files. The **`.asc`** entries are detached signatures: **each artifact/metadata file has its own matching signature**.

**A signature on the JAR does not sign the POM or Gradle Module Metadata.** Those files are also part of the dependency distribution contract and can be altered independently; signing the publication covers a broader scope than signing only a single JAR.

### 3.3. Verification answers two different questions

**`gpg --verify`** may report a cryptographically valid signature. Yet you must still ask: **does that public key actually belong to the publisher your organization trusts?**

An unknown key can sign a forged JAR and publish its own matching public key. If a verifier sees "Good signature" and immediately trusts the publisher, they have skipped verifying the key's origin. Compare the **full fingerprint** from an independent trusted channel, check key status, and tie it to an approved release process.

### 3.4. Signatures differ from checksums, encryption, and provenance

| Mechanism | Solves | Does not automatically solve |
| --- | --- | --- |
| **SHA-256 checksum** | Detects byte changes against a trusted digest | Does not authenticate the publisher if the digest was also replaced |
| **OpenPGP signature** | Verifies bytes and the signing key | Does not prove code is safe or the builder wasn't compromised |
| **Encryption** | Keeps contents confidential from unauthorized readers | Does not authenticate artifact quality |
| **SBOM** | Lists software components/dependencies | Does not verify who signed the artifact |
| **Provenance/attestation** | Evidence of build process/inputs under a trusted system | Does not replace logic testing |
| **Repository TLS/authentication** | Protects transport channel and upload permissions | Not an independent detached signature over the bytes |

## 4. What does the Gradle Signing plugin provide?

Core plugin:

~~~groovy
plugins {
    id 'signing'
}
~~~

The Signing plugin is built into Gradle, requiring no external plugin version from the Plugin Portal like many community plugins. It provides:

- The **`signing` extension** to configure signatories, the **`required`** policy, and targets.
- Tasks of type **`Sign`** when calling **`sign(...)`** on a publication, configuration, or output task.
- OpenPGP signature outputs for the selected files.
- Integration with **`maven-publish`** or **`ivy-publish`** so publication tasks upload signatures to repositories.
- Support for **in-memory PGP**, legacy keyrings, and **GnuPG command/`gpg-agent`**.

The Signing plugin **does not create a Maven publication on its own**. If you write only **`id 'signing'`** without declaring what to sign, you cannot assume every JAR in the build is signed.

### 4.1. Generating signatures for a Maven publication

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
    id 'signing'
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }
}

signing {
    sign publishing.publications.mavenJava
}
~~~

**This is a structural illustrative snippet**, lacking signing credentials/repository and not the full runnable lab. Key point: **`signing.sign(publication)`** creates the corresponding task, typically **`signMavenJavaPublication`**.

When a publication contains JAR, POM, Gradle Module Metadata, and supplementary archives, Gradle signing computes signatures for the publication's artifacts and metadata as appropriate. The publishing task depends on the sign task via plugin wiring, so running `publish` includes the required signatures.

### 4.2. Do not confuse the tasks

| Task | Responsibility |
| --- | --- |
| **`jar`** | Packages Java main classes/resources |
| **`sourcesJar`** | Packages Java sources when enabled |
| **`javadocJar`** | Packages Javadoc when enabled |
| **`generatePomFileForMavenJavaPublication`** | Generates POM metadata for the publication |
| **`generateMetadataFileForMavenJavaPublication`** | Generates Gradle Module Metadata for the publication |
| **`signMavenJavaPublication`** | Generates signatures for the defined publication |
| **`publishMavenJavaPublicationTo...Repository`** | Uploads the publication and signatures to the repository |
| **`publish`** | Lifecycle task publishing publications to configured repositories |
| **`publishToMavenLocal`** | Publishes to the Maven local repository |
| **`assemble`** | Builds local artifacts, not a publish command |
| **`build`** | Packages and runs lifecycle checks, does not publish by default |

When running **`./gradlew build`**, do not assume signatures or a public release were published. When running **`./gradlew publish`**, verify the repository, credentials, publication/signing policy, and actual artifact paths.

## 5. Signing a publication vs. signing a single task output

The Signing plugin supports multiple targets.

### 5.1. Publication: recommended approach for Maven

~~~groovy
signing {
    sign publishing.publications.mavenJava
}
~~~

This covers the publication's artifacts and metadata. The name **`mavenJava`** must match the name declared inside **`publishing.publications`**.

### 5.2. Configuration artifacts

When wanting to sign artifacts published by a consumable configuration:

~~~groovy
signing {
    sign configurations.runtimeElements
}
~~~

Gradle creates a `Sign` task named like **`signRuntimeElements`**. This snippet is illustrative only and requires the Java plugin to have created **`runtimeElements`**. Signing a configuration **does not automatically** ensure every Maven publication includes signatures for the POM and other metadata.

### 5.3. Task output

If a **`distZip`** task produces an independent ZIP:

~~~groovy
signing {
    sign tasks.named('distZip')
}
~~~

This snippet assumes the project applied a plugin providing **`distZip`** and uses a Gradle version supporting signing task outputs; do not paste it verbatim into the Java library lab if the project has no `distZip`.

**Signing a task output** suits signing a standalone ZIP/JAR. **Signing a Maven publication** suits releasing both the JAR and signed metadata. Do not accidentally configure both on the same artifact and create duplicate `Sign` tasks/outputs that are hard to manage.

## 6. Key management: the rule against putting private keys in source

**Invariable rule:** Never commit private keys, passwords, publishing tokens, secret keyrings, or exported secret key files into Git—not even in private repositories.

Places to avoid:

~~~text
project/gradle.properties                 # when committed
project/secring.gpg                       # private keyring in repo
project/signing-private.asc               # ASCII-armored secret key in repo
project/build.gradle                      # hardcoded private key/password
project/.github/workflows/release.yml     # literal secrets written inline
src/main/resources/private-key.asc        # easily packaged into the JAR accidentally
~~~

**Public keys** may be published through authenticated channels so consumers can verify signatures. Even then, record the full fingerprint and control public key rotation to prevent counterfeit key substitution.

### 6.1. Choosing a secret source

| Mechanism | Suitable for | Watch out for |
| --- | --- | --- |
| **CI secret store -> environment variables** | CI release jobs | Inject only for trusted releases; restrict log viewing/printing |
| **Vault / secret manager** | Organizations with secret governance | Access via workload identity, auditing, and rotation |
| **GnuPG secret keyring + `gpg-agent`** | Developer/release host | Keys stored outside repo, passphrase via agent, filesystem controls |
| **`GRADLE_USER_HOME/gradle.properties`** | Local dev without a secret manager | File permissions, keep out of VCS, consider plaintext key/passphrase risk |
| **Managed signing service/HSM** | High security requirements | May require dedicated integration/plugin; do not assume Gradle OpenPGP supports every KMS directly |

**An environment variable is not an impenetrable vault.** Child processes, debug tools, environment dumps, shell tracing, or malicious Gradle/plugin code can read it. Avoid running untrusted build code alongside secrets and minimize the lifetime of key material.

### 6.2. Never put secrets in command-line arguments

Avoid:

~~~bash
./gradlew publish -PsigningPassword=actual-secret
~~~

This is an **intentional anti-pattern** because values can persist in shell history, process arguments, logs, or telemetry. Use a CI secret manager or protect local user Gradle home where appropriate.

Never print:

~~~groovy
println providers.gradleProperty('signingKey').get()
~~~

This is also an **intentional anti-pattern**, leaking the private key verbatim into build logs. Never run **`--debug`** on release jobs if logging or plugins might expose secrets.

## 7. Signing with an ASCII-armored private key in environment variables

The Gradle Signing plugin provides the API:

~~~groovy
signing {
    def key = findProperty('signingKey')
    def password = findProperty('signingPassword')

    useInMemoryPgpKeys(key, password)
    sign publishing.publications.mavenJava
}
~~~

This is the basic syntax per Gradle documentation. In the lab, we will use **`providers.gradleProperty(...)`** to read project properties and invoke `useInMemoryPgpKeys` only when a key is supplied.

### 7.1. What is `ORG_GRADLE_PROJECT_`?

Gradle automatically maps environment variables:

~~~text
ORG_GRADLE_PROJECT_signingKey       -> project property signingKey
ORG_GRADLE_PROJECT_signingPassword  -> project property signingPassword
ORG_GRADLE_PROJECT_signingKeyId     -> project property signingKeyId
~~~

Using **`providers.gradleProperty('signingKey')`** reads the project property via Gradle's Provider API, including sources from environment variables with the prefix above.

The CI secret must contain the **complete, multiline ASCII-armored OpenPGP secret key**:

~~~text
-----BEGIN PGP PRIVATE KEY BLOCK-----
...
-----END PGP PRIVATE KEY BLOCK-----
~~~

The block above **only illustrates the format**; it is not a valid secret key and cannot be used for signing. Never store a real private key block anywhere in the repository—including README files, Git history, or example configurations.

The CI secret store must preserve newlines intact. Do not collapse a multiline string into a single line unless the build script decodes it properly. Per documentation, **`useInMemoryPgpKeys`** expects an ASCII-armored string and does not require base64 by default; if an organization chooses base64 storage, it must perform safe decoding and control logging separately.

### 7.2. Using the Provider API

~~~groovy
def signingKeyProvider =
        providers.gradleProperty('signingKey')

def signingPasswordProvider =
        providers.gradleProperty('signingPassword')

signing {
    def key = signingKeyProvider.orNull
    def password = signingPasswordProvider.orNull

    if (key != null && !key.isBlank()) {
        useInMemoryPgpKeys(key, password)
    }

    sign publishing.publications.mavenJava
}
~~~

This is a **snippet you can place in a `build.gradle` that already applies `signing` and `maven-publish`**. **`providers.gradleProperty`** models the source of the value cleanly, yet **`useInMemoryPgpKeys`** still needs the real key string when configuring the signatory. Do not mistake using `Provider` for the private key never being loaded into Gradle's memory.

### 7.3. Using a signing subkey

When the key material is an exported OpenPGP subkey, Gradle docs describe the three-argument overload:

~~~groovy
signing {
    def keyId = providers.gradleProperty('signingKeyId').orNull
    def key = providers.gradleProperty('signingKey').orNull
    def password = providers.gradleProperty('signingPassword').orNull

    if (key != null && !key.isBlank()) {
        useInMemoryPgpKeys(keyId, key, password)
    }

    sign publishing.publications.mavenJava
}
~~~

This is an **alternative** to the in-memory block in the lab if your organization uses signing subkeys; do not use both overloads together. **`signingKeyId`** must identify the right subkey; avoid picking the wrong key. When verifying, always compare the **full fingerprint** and trust chain, not merely a short ID.

### 7.4. Benefits and limitations of in-memory keys

Benefits:

- No need to place a secret keyring file in the repository/workspace.
- Integrates smoothly with CI secret stores.
- Does not depend on a GnuPG executable on the runner when the plugin uses its Java-based PGP implementation.
- Easy to construct a consistent release pipeline for Java libraries.

Limitations:

- The private key exists in the environment and Gradle process memory during signing.
- Malicious build scripts or third-party plugins can read the key.
- Secrets could accidentally appear in Gradle diagnostics if printed by code.
- Temp/runner cleanup is required per runner policy once the CI job finishes.
- Not hardware HSM security and does not guarantee non-exportable keys.

## 8. GnuPG and `gpg-agent`: an alternative approach

If a developer or release host keeps a GnuPG keyring outside the project, Gradle can switch signatories:

~~~groovy
signing {
    useGpgCmd()
    sign publishing.publications.mavenJava
}
~~~

**This is an alternative to in-memory keys**, not a second block to run alongside them automatically. Per Gradle docs, **`useGpgCmd()`** invokes the GnuPG executable and can rely on **`gpg-agent`** to obtain passphrases. GnuPG must be properly installed with the secret key in the keyring and the right key selected.

Advanced project properties may include:

~~~properties
signing.gnupg.executable=gpg
signing.gnupg.keyName=FINGERPRINT_OR_KEY_ID
~~~

These are **optional sample properties** for GnuPG configuration; **`FINGERPRINT_OR_KEY_ID`** is an explanatory placeholder, not a literal value to copy. Store real configuration in Gradle user home or an external secret manager, and only when needed.

### 8.1. Inspecting keys on the release machine

~~~bash
gpg --list-secret-keys --keyid-format LONG
gpg --fingerprint
~~~

**`gpg --list-secret-keys`** shows whether GnuPG manages a secret key; **`gpg --fingerprint`** displays fingerprints. GnuPG normally keeps secret keys inside **`GNUPGHOME`**, never in the application's **`src/`** or **`build/`**.

Never copy the entire **`~/.gnupg/`** directory into CI artifacts. It can contain private keys, trust databases, or sensitive data.

### 8.2. Generating a test key in a controlled way

On a personal testing machine, you can run:

~~~bash
gpg --full-generate-key
gpg --list-secret-keys --keyid-format LONG
~~~

GnuPG will prompt for key type, length, email/UID, and passphrase according to configuration. Pick algorithms and policies meeting your repository/publisher requirements. For real releases, use verified identities and organization-approved workflows; never sign with an anonymous test key and claim it is official.

**Never use a production private key as a shared exercise in a classroom, chat, or unprotected CI.**

### 8.3. Exporting the public key for verification

Command to export the public key:

~~~bash
gpg --armor --export KEY_FINGERPRINT > release-public.asc
~~~

**`KEY_FINGERPRINT`** is a placeholder to replace with the actual full fingerprint, not a secret key. Public keys can be shared for verification, though users must still confirm the fingerprint via a trusted channel (such as controlled official release documentation).

Exporting a public key is **different** from exporting a secret key. Never run **`--export-secret-keys`** when the goal is only to share a public key with consumers.

## 9. Conditional signing: SNAPSHOT vs. release

In a Java workflow:

- **SNAPSHOT/local builds** need fast compile/test loops and do not necessarily have private keys on every machine.
- **Official releases/publishes** typically require signed artifacts and metadata.
- **`./gradlew help`** or **`./gradlew test`** on a developer machine should not fail just because release secrets are absent.
- **Release publishes must not go unsigned** just because secrets were not provided.

The Gradle Signing plugin provides the **`required`** property to decide when signing is mandatory.

### 9.1. Simple case by version

~~~groovy
def isRelease =
        !version.toString().endsWith('-SNAPSHOT')

signing {
    required = isRelease
    sign publishing.publications.mavenJava
}
~~~

If the version is **`1.0.0-SNAPSHOT`**, the Signing plugin can skip signing when credentials are missing. If the version is **`1.0.0`**, signing is required when the sign task must run; missing signatory credentials will fail the publish instead of silently publishing an unsigned artifact.

**Distinguish `required` from "every task must sign".** This property affects `Sign` tasks when they are executed. A **`test`** run does not invoke publication signing; however, **`publish`** via publication wiring will require release signing.

### 9.2. The release flag must come from a trusted source

Checking only the **`-SNAPSHOT`** suffix is suitable for learning. Real pipelines also need:

- Tag/release policy verification.
- Branch and approval checks.
- Injecting secrets only into trusted release jobs.
- Rejecting empty, mutable, or unapproved versions.
- Preventing untrusted PRs from setting **`isRelease=false`** to bypass publishing policy.

In enterprise systems, enforce rules in both CI/repository permissions and build logic; never rely on a single `if` line in `build.gradle` to govern all release authorization.

### 9.3. Avoid the `taskGraph` API when unnecessary

Gradle docs show **`required = { isReleaseVersion && gradle.taskGraph.hasTask('publish') }`**. However, for builds aiming to support the configuration cache, avoid closures accessing `taskGraph`/Gradle model state when clear version/property checks and CI release gates suffice.

The lab pattern uses **`required = isRelease`** and signs only when the publication's `Sign` task is pulled into the publish task graph. It is simple, easy to explain, and avoids inspecting the runtime task graph inside signing configuration.

## 10. Complete lab: Java 17 library, Maven publication, and OpenPGP signing

The hands-on exercise builds a small library **`signed-artifact-lab`** with:

- Java 17 production code.
- Two JUnit 5 tests.
- **`jar`**, **`sourcesJar`**, **`javadocJar`**.
- Maven publication named **`mavenJava`**.
- Repository **`localStaging`** under **`build/staging-repo`**, uploading nothing to the Internet.
- Gradle Signing plugin signing the publication with an ASCII-armored key read from environment-backed project properties.
- Default version **`1.0.0-SNAPSHOT`** so developers can build/test without a private key.
- Parameter **`-PreleaseVersion=1.0.0`** to simulate a release and require signing.
- **`gpg --verify`** commands for consumers to verify each detached signature.

**In this lab, "publish" writes artifacts only to a local staging directory to learn safe signing/publishing.** It does not publish to Maven Central. Real public releases require namespace/`groupId` registration, repository credentials, valid POM metadata, release governance, and target repository policies.

### 10.1. Directory tree

~~~text
signed-artifact-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/
    ├── main/
    │   └── java/demo/signing/
    │       ├── Receipt.java
    │       └── Main.java
    └── test/
        └── java/demo/signing/
            └── ReceiptTest.java
~~~

You need JDK 17, a compatible Gradle Wrapper, and Internet/mirror access to resolve JUnit Jupiter/Platform dependencies. If starting from a new repo without a Wrapper, generate the Wrapper once using a compatible Gradle CLI, then commit **`gradlew`**, **`gradlew.bat`**, and **`gradle/wrapper/`**. **Never** commit private keys or secret properties.

### 10.2. `settings.gradle`

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        mavenCentral()
    }
}

rootProject.name = 'signed-artifact-lab'
~~~

The project uses only Gradle core plugins, requiring no external plugin ID/version. **`mavenCentral()`** supplies JUnit dependencies for the lab. **`FAIL_ON_PROJECT_REPOS`** requires dependency repositories to be declared centrally rather than inside `build.gradle`.

### 10.3. `build.gradle` — full file

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
    id 'signing'
}

group = 'dev.training'
version = providers.gradleProperty('releaseVersion')
        .getOrElse('1.0.0-SNAPSHOT')

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }

    withSourcesJar()
    withJavadocJar()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java

            pom {
                name = 'Signed Artifact Lab'
                description = 'Java 17 signing demonstration'
            }
        }
    }

    repositories {
        maven {
            name = 'localStaging'
            url = uri(
                layout.buildDirectory.dir('staging-repo')
                        .get().asFile)
        }
    }
}

def isRelease =
        !version.toString().endsWith('-SNAPSHOT')

signing {
    required = isRelease

    def armoredKey =
            providers.gradleProperty('signingKey').orNull

    def passphrase =
            providers.gradleProperty('signingPassword').orNull

    if (armoredKey != null && !armoredKey.isBlank()) {
        useInMemoryPgpKeys(armoredKey, passphrase)
    }

    sign publishing.publications.mavenJava
}
~~~

This is the **complete `build.gradle` file**, needing no `buildSrc` plugins or other custom build logic.

### 10.4. Explaining each configuration block

1. **`java-library`** creates Java source sets, compile/test/jar tasks, and the Java component.
2. **`maven-publish`** creates the `publishing` extension, `MavenPublication` model, and publication tasks.
3. **`signing`** creates the `signing` extension and `Sign` tasks when **`sign`** is called.
4. **`version`** reads from the **`releaseVersion`** project property, defaulting to SNAPSHOT.
5. **`java.toolchain.languageVersion = 17`** requires a Java 17 toolchain to compile/test.
6. **`withSourcesJar()`/`withJavadocJar()`** add two archive tasks and supplementary variants to the Java component.
7. **JUnit dependencies** belong only to test scopes, excluded from the main library JAR publication.
8. **`publishing.publications.mavenJava`** publishes the Java component; JAR, POM, metadata, sources, and javadoc can all be part of the publication.
9. **`localStaging`** is a Maven repository in the project's **`build/staging-repo`**, needing no credentials.
10. **`isRelease`** distinguishes **`1.0.0-SNAPSHOT`** from **`1.0.0`**.
11. **`required = isRelease`** makes release signing mandatory whenever the `Sign` task executes.
12. **`providers.gradleProperty('signingKey')`** reads the project property, which can be supplied via **`ORG_GRADLE_PROJECT_signingKey`**.
13. **`useInMemoryPgpKeys`** loads the ASCII-armored secret key into the signatory without writing a private key to the source tree.
14. **`sign publishing.publications.mavenJava`** requests signing of the publication's artifacts and metadata.

**Important note:** The Provider API describes the config source, yet **when `useInMemoryPgpKeys` is called, the key string resides in Gradle memory**. Inject the key only in trusted release jobs, never print it to logs, and never expose it to untrusted external plugins.

### 10.5. `src/main/java/demo/signing/Receipt.java`

~~~java
package demo.signing;

/**
 * Represents a simple receipt for the practice lab.
 */
public record Receipt(String code, long cents) {

    /**
     * Validates data when creating a receipt.
     */
    public Receipt {
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException(
                    "code must not be blank");
        }
        if (cents < 0) {
            throw new IllegalArgumentException(
                    "cents must not be negative");
        }
    }

    /**
     * Returns a deterministic line of text for testing.
     *
     * @return receipt summary string
     */
    public String summary() {
        return "RECEIPT=" + code + ";CENTS=" + cents;
    }
}
~~~

**`record`** and compact constructors are supported in Java 17. Production source has no external dependencies. **`summary()`** provides stable single-line output useful for smoke tests.

### 10.6. `src/main/java/demo/signing/Main.java`

~~~java
package demo.signing;

/**
 * Demo program reading the library class after build.
 */
public final class Main {
    private Main() {
    }

    /**
     * Entry point for the java -cp command.
     *
     * @param args unused
     */
    public static void main(String[] args) {
        Receipt receipt = new Receipt("A17", 2500);
        System.out.println(receipt.summary());
    }
}
~~~

Exact stdout of Java `Main`:

~~~text
RECEIPT=A17;CENTS=2500
~~~

### 10.7. `src/test/java/demo/signing/ReceiptTest.java`

~~~java
package demo.signing;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ReceiptTest {
    @Test
    void formatsReceipt() {
        Receipt receipt = new Receipt("A17", 2500);
        assertEquals(
                "RECEIPT=A17;CENTS=2500",
                receipt.summary());
    }

    @Test
    void rejectsNegativeCents() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Receipt("A17", -1));
    }
}
~~~

Two JUnit Jupiter test methods designed to pass. Gradle's **`test`** task executes JUnit and produces test reports; running `Main` directly via **`javac`/`java`** later only proves the Java source runs, not signing or publishing.

## 11. Running builds without needing a private key

In default SNAPSHOT mode:

~~~bash
./gradlew --version
./gradlew clean test
./gradlew jar sourcesJar javadocJar
./gradlew tasks --all
./gradlew -q help
~~~

These commands require no release private key. **`signMavenJavaPublication`** may appear in the task list yet is not selected when running **`test`/`jar`/`help`**.

You can create a local SNAPSHOT publication:

~~~bash
./gradlew publish
~~~

With **`version=1.0.0-SNAPSHOT`** and no signatory credentials, signing is not required under the lab config. Artifacts/POM can be published unsigned, appropriate for a staging SNAPSHOT demo, though **never treat that output as an official release**.

Recipients requiring every artifact to be signed must check their own policy; never equate "Gradle publish succeeded" with "the artifact was signed".

### 11.1. Inspecting task names

~~~bash
./gradlew tasks --all
./gradlew help --task signMavenJavaPublication
./gradlew help --task publish
~~~

Key names:

~~~text
jar
sourcesJar
javadocJar
signMavenJavaPublication
publishMavenJavaPublicationToLocalStagingRepository
publishAllPublicationsToLocalStagingRepository
publish
publishToMavenLocal
~~~

Some task names depend on the publication/repository names. In the lab, **`mavenJava`** and **`localStaging`** are explicitly declared. If you rename them later, update commands from Gradle's report instead of blindly copying old task paths.

## 12. Signing a release with secrets outside the repository

To simulate a release, set **`releaseVersion=1.0.0`**. Gradle needs a valid private key and passphrase to generate signatures.

### 12.1. Supplying secrets via CI environment

The CI secret manager stores two values:

~~~text
PGP_SIGNING_PRIVATE_KEY_ASC
PGP_SIGNING_PASSPHRASE
~~~

These are **secret names**, not secret values. Before invoking Gradle, CI maps them to environment variables recognized by Gradle:

~~~text
ORG_GRADLE_PROJECT_signingKey
ORG_GRADLE_PROJECT_signingPassword
~~~

Specifically, **the key must be a properly formatted, multiline ASCII-armored private key** with its matching passphrase. Never place real secrets in a README, workflow YAML, or a committed **`gradle.properties`** file.

### 12.2. Gradle release command

Linux/macOS (after a trusted environment supplies the two variables):

~~~bash
./gradlew -PreleaseVersion=1.0.0 clean test publish
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -PreleaseVersion=1.0.0 clean test publish
~~~

If the key/password are valid and the publication is valid, Gradle runs **`signMavenJavaPublication`** in the task graph during `publish`, creates the **`.asc`** files, and copies them alongside the artifacts into **`build/staging-repo`**.

If the key/password are missing or wrong, **release signing must fail**. This is an intended safeguard, not a bug to work around by setting **`required = false`** for releases.

### 12.3. Artifact paths in `localStaging`

With:

~~~text
group   = dev.training
artifactId = signed-artifact-lab
version = 1.0.0
~~~

the Maven repository layout will look like:

~~~text
build/staging-repo/
└── dev/training/signed-artifact-lab/1.0.0/
    ├── signed-artifact-lab-1.0.0.jar
    ├── signed-artifact-lab-1.0.0.jar.asc
    ├── signed-artifact-lab-1.0.0-sources.jar
    ├── signed-artifact-lab-1.0.0-sources.jar.asc
    ├── signed-artifact-lab-1.0.0-javadoc.jar
    ├── signed-artifact-lab-1.0.0-javadoc.jar.asc
    ├── signed-artifact-lab-1.0.0.pom
    ├── signed-artifact-lab-1.0.0.pom.asc
    └── ... Gradle metadata/checksum files if published
~~~

**This is the expected layout**, not a fixed list of every checksum/metadata file generated across every Gradle/repository version. What must be verified is that **every required artifact of the publication has its matching signature file** and no private key exists in the staging directory.

### 12.4. Checking reports after publishing

~~~bash
./gradlew -PreleaseVersion=1.0.0 \
    help --task signMavenJavaPublication

./gradlew -PreleaseVersion=1.0.0 \
    tasks --all
~~~

You can use **`--info`** on a dev machine when no secrets enter logs, whereas in production CI you should limit log verbosity while verifying plugin behavior. Never run commands that print `signingKey` or the full environment.

## 13. Verifying a detached signature with a public key

A consumer must obtain the **public key from a trusted channel**, inspect the fingerprint, and then verify the signature against the exact artifact.

### 13.1. Importing the public key

~~~bash
gpg --import release-public.asc
gpg --fingerprint
~~~

**`release-public.asc`** is the authenticated public key file from the publisher; it is not a private key and holds no password. Compare the displayed full fingerprint against the fingerprint published over a trusted organizational channel rather than just reading the name/email in the UID.

### 13.2. Verifying the JAR

~~~bash
gpg --verify \
  build/staging-repo/dev/training/signed-artifact-lab/1.0.0/signed-artifact-lab-1.0.0.jar.asc \
  build/staging-repo/dev/training/signed-artifact-lab/1.0.0/signed-artifact-lab-1.0.0.jar
~~~

When the signature matches and the public key is imported, GnuPG reports signature status according to locale and version. **Do not assume a single fixed stdout line**, since GPG may include key ID, fingerprint, UID, trust status, and signing date depending on the environment.

If you see **Good signature** accompanied by a warning that trust is not established, it means GPG verified the signature against the imported public key without yet trusting the owner's identity. Verify the fingerprint and apply your trust policy separately.

### 13.3. Verifying POM and sources JAR

~~~bash
gpg --verify \
  build/staging-repo/dev/training/signed-artifact-lab/1.0.0/signed-artifact-lab-1.0.0.pom.asc \
  build/staging-repo/dev/training/signed-artifact-lab/1.0.0/signed-artifact-lab-1.0.0.pom

gpg --verify \
  build/staging-repo/dev/training/signed-artifact-lab/1.0.0/signed-artifact-lab-1.0.0-sources.jar.asc \
  build/staging-repo/dev/training/signed-artifact-lab/1.0.0/signed-artifact-lab-1.0.0-sources.jar
~~~

A valid JAR signature **is not enough** to conclude the POM/sources were signed. Proper Maven library releases must cover all relevant files and metadata.

### 13.4. Testing modifying an artifact after signing

Key lesson: a signature is bound to **the exact signed bytes**. If you modify a copy of the JAR after signing, the old signature will no longer verify.

Do not alter a real published release artifact directly to test this. Copy a JAR file **into a temporary folder**, modify the copy, and verify the copy against the old signature. Expect GPG to report **BAD signature** or a verification failure.

Do not rely on file extensions, filenames, or versions inside filenames to prove integrity; signatures authenticate only the exact bytes.

## 14. Running the Java 17 publication standalone

The lab's production code uses no external libraries. It can be compiled and run with Java 17 without Gradle or JUnit:

Linux/macOS:

~~~bash
mkdir -p out

javac --release 17 -d out \
  src/main/java/demo/signing/Receipt.java \
  src/main/java/demo/signing/Main.java

java -cp out demo.signing.Main
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null

javac --release 17 -d out src\main\java\demo\signing\Receipt.java src\main\java\demo\signing\Main.java

java -cp out demo.signing.Main
~~~

**Exact stdout:**

~~~text
RECEIPT=A17;CENTS=2500
~~~

After Gradle builds the JAR, you can run:

~~~bash
java -cp build/libs/signed-artifact-lab-1.0.0.jar \
  demo.signing.Main
~~~

when on the release version (or adjust for SNAPSHOT version). With **`-PreleaseVersion=1.0.0`**, the JAR is **`signed-artifact-lab-1.0.0.jar`**:

~~~bash
java -cp build/libs/signed-artifact-lab-1.0.0.jar \
  demo.signing.Main
~~~

Stdout remains the same. Do not use **`java -jar`** if the JAR lacks a manifest `Main-Class`; the Java Library Plugin does not declare an entry point on the JAR by default.

**Verification scope:**

- **`javac`/`java`** verifies Java 17 source compilation and execution.
- **Gradle `test`** verifies JUnit dependencies/framework and test code.
- **`signMavenJavaPublication`** verifies signing tasks are selected and executed.
- **`publish`** verifies artifacts/signatures are published to the staging repo.
- **`gpg --verify`** verifies detached signatures against the public key.
- **Reviewing fingerprints and release policy** verifies key identity and organizational trustworthiness.

## 15. Local developer workflow with `gpg-agent`

If the signer keeps a GnuPG secret key on a dedicated local machine, a good option is avoiding exporting an ASCII-armored private key into env. Replace the `signing` block **in `build.gradle`** with:

~~~groovy
signing {
    required = !version.toString().endsWith('-SNAPSHOT')
    useGpgCmd()
    sign publishing.publications.mavenJava
}
~~~

**This is an alternative configuration**—do not leave two conflicting signing configurations side by side hoping Gradle picks the right one. GnuPG can use **`gpg-agent`** to prompt for and cache the passphrase per the agent's cache policy.

Before signing:

~~~bash
gpg --list-secret-keys --keyid-format LONG
gpg --fingerprint
~~~

If multiple keys exist, choose the appropriate key via **`signing.gnupg.keyName`** or GnuPG config. Do not rely on a release server's "default key" when artifact policy mandates a specific key.

### 15.1. Do not confuse legacy keyring files with GPG 2.x

The Gradle Signing plugin still has legacy configuration properties:

~~~properties
signing.keyId=KEYID
signing.secretKeyRingFile=/absolute/path/to/secring.gpg
signing.password=passphrase
~~~

These are **explanatory property examples**, containing no real values. GnuPG 2.1+ changed how private keys and keyrings are stored; modern GPG's **`~/.gnupg/`** layout is not necessarily equivalent to a **`secring.gpg`** file usable by Gradle's legacy API.

If choosing the legacy route, you must export the keyring format supported by the plugin, store it outside the repo, and protect file permissions. **Do not point arbitrarily at `private-keys-v1.d` or `~/.gnupg`** pretending it is `secring.gpg`. For modern CI, **`useInMemoryPgpKeys`** is usually easier to control.

### 15.2. GPG agent and CI

`gpg-agent` can fit workstations or dedicated release hosts. On ephemeral CI runners, ensure:

- Both the GnuPG executable and agent are actually installed.
- The secret key is imported without leaking into logs.
- Pinentry/loopback handling works in a noninteractive environment.
- Key selection matches the exact fingerprint.
- Keyrings and temp files are securely deleted after the job.
- Runners never share secret state with untrusted jobs.

If these guarantees cannot be met, CI secret store + in-memory PGP may be simpler, while still restricting who can execute build code.

## 16. GitHub Actions: signing when creating a release from a protected tag

Example workflow at **`.github/workflows/release.yml`**. It uses the lab's local staging repo and does not publish to Maven Central. Secret injection is limited to the protected release job.

~~~yaml
name: Signed Java release

on:
  push:
    tags:
      - 'v*'

permissions:
  contents: read

jobs:
  release:
    runs-on: ubuntu-latest
    environment: release

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Java 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Configure Gradle
        uses: gradle/actions/setup-gradle@v6

      - name: Test, sign, and stage Maven publication
        env:
          ORG_GRADLE_PROJECT_signingKey: ${{ secrets.PGP_SIGNING_PRIVATE_KEY_ASC }}
          ORG_GRADLE_PROJECT_signingPassword: ${{ secrets.PGP_SIGNING_PASSPHRASE }}
        shell: bash
        run: |
          VERSION="$(printf '%s' "$GITHUB_REF_NAME" | sed 's/^v//')"
          ./gradlew "-PreleaseVersion=$VERSION" clean test publish

      - name: Upload public release outputs
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: signed-staging-public-files
          path: |
            build/staging-repo/**
            build/reports/tests/**
            build/test-results/test/TEST-*.xml
          if-no-files-found: warn
          retention-days: 14
~~~

### 16.1. Security explanation

- The workflow triggers only on **`v*`** tag pushes per YAML; protect tag creation and the GitHub **`environment: release`** with appropriate approvals/permissions in repository settings.
- **`permissions: contents: read`** avoids granting a write token unnecessarily.
- Both secrets are injected into the **`environment`** exclusively for the signing step. Key/password are never printed to the console.
- **`VERSION`** is derived from the tag name (stripping prefix `v`) and passed via **`-PreleaseVersion`**; real systems should validate version format and confirm the tag was approved.
- **`./gradlew clean test publish`** can still fail; there is no **`|| true`** or **`continue-on-error`**.
- The upload step uses **`if: always()`** to preserve generated artifacts/reports on failure for diagnosis.
- Artifact upload collects only public outputs **`build/staging-repo`** and test reports; never upload Gradle user home, workspace secret files, or environment dumps.
- **Real releases must publish/promote artifacts only when all tests, signing, and verification pass.** Uploading artifacts on failure for debugging does not authorize promoting a failed release.

### 16.2. Why never run signing secrets on `pull_request`?

Pull requests from untrusted sources can alter `build.gradle`, init scripts, plugins, or task actions to read environment variables and exfiltrate secrets. Therefore:

- Never inject signing private keys into PR builds, especially forks/untrusted branches.
- Never expose keys in workflows executing unreviewed code directly.
- Consider an artifact promotion workflow: build/test from an approved commit, then sign on a trusted release runner.
- Enforce environment protection rules and least-privilege identities.
- Restrict who can modify release workflows/build logic and create tags.
- Pin Gradle Wrapper/actions/plugins/dependencies per security policy.

A signing key protects release artifacts only when **the pipeline using the key is also trustworthy**.

### 16.3. Using separate branches/repositories for trusted releases

In larger organizations, PR builds and release signing may be split across separate workflows/environments. Never **sign an unverified artifact** just because it was copied from another job. Link jobs via commit SHA, checksums, artifact provenance, and approvals; use artifact promotion with integrity verification.

### 16.4. Versions and mutable artifacts

The lab uses a staging file repository. Maven Central/public releases generally require unique/immutable versions: never overwrite **`1.0.0`** with different bytes while keeping old signatures. To fix a release bug, publish a new version and new signatures; never silently delete/rewrite artifacts consumers may have cached.

## 17. When publishing to a real Maven repository

The `localStaging` config is strictly for practice. External repositories typically require:

- Registered namespace/`groupId` and publish permissions.
- Repository endpoint and credentials/token mechanism.
- Complete POM metadata: `name`, `description`, `url`, `license`, `developers`/`scm` per repository policy.
- JAR, sources/Javadoc artifacts if required.
- OpenPGP signatures for artifacts/metadata per current policy.
- Repository staging/promote/release workflow.
- Access controls, audit logs, and secret rotation.
- Unmodified dependency coordinates/release versions after signing.
- SHA-256/attestation checks and consumer verification.

Example **`maven-publish`** repository auth (never run live without configuring real URLs/secret manager):

~~~groovy
publishing {
    repositories {
        maven {
            name = 'releaseRepository'
            url = uri(
                providers.gradleProperty('releaseRepoUrl').get())

            credentials {
                username = providers.gradleProperty(
                    'releaseRepoUser').orNull

                password = providers.gradleProperty(
                    'releaseRepoPassword').orNull
            }
        }
    }
}
~~~

**This snippet is an add-on illustration** and cannot be copied standalone without **`maven-publish`**, a publication, and property values. Never hardcode usernames/passwords; never use placeholder URLs for production. Keep repository credentials **separate** from the signing private key: upload rights and signing rights are distinct privileges.

### 17.1. Signing does not publish by itself

The command:

~~~bash
./gradlew signMavenJavaPublication
~~~

only prepares signature outputs; it does not upload artifacts to a repository without a publish task. Similarly:

~~~bash
./gradlew publish
~~~

without registered signing targets can publish unsigned artifacts. Configure **`sign` on the publication** properly and verify repository contents after release.

### 17.2. Publishing does not automatically verify trust

The publisher uses the private key to sign. The consumer verifies the signature with the public key. A repository accepting **`.asc`** files does not prove the key has the right identity, has not been revoked, or that consumers enforce strict verification. Perform end-to-end testing with a trusted public key.

### 17.3. Gradle dependency verification differs from publication signing

Gradle has **dependency verification** to validate downloaded dependencies against controlled checksums/signatures/metadata. It protects **build inputs**. The Signing plugin protects **published outputs**.

Both are valuable yet serve different goals:

~~~text
Verify third-party dependencies
             |
             v
       Build Java artifact
             |
             v
       Sign our publication
             |
             v
       Consumer verifies it
~~~

Do not confuse Gradle dependency verification's **`verification-metadata.xml`** file with the OpenPGP signature artifacts of a Maven publication.

## 18. Key rotation and revocation

### 18.1. Why have a key lifecycle?

Private keys can expire, be compromised, belong to a departing team member, or require algorithm upgrades. Never leave a single individual holding the sole key with no backup or transfer policy.

Recommended lifecycle:

1. Inventory full fingerprint, key owner/role, expiry, and purpose.
2. Use a signing subkey/dedicated release key rather than a daily master key where appropriate.
3. Store key material in a secret manager/protected GPG store with access logs.
4. Define who may create/rotate/revoke keys and who approves releases.
5. Establish a recovery/revocation plan before an incident happens.
6. Publish and cross-check public key fingerprints via official channels.
7. Update CI secret references and verify the pipeline with the new key.
8. Record cutover timestamps and which versions were signed by which fingerprint.
9. If a compromise is detected, revoke immediately, notify consumers, and audit affected signed artifacts.
10. Keep old public keys/historical metadata if verifying earlier releases is still required, unless retention/policy dictates otherwise.

### 18.2. What happens to old artifacts when a key expires?

Do not treat an "expired" notice alone as rendering all signatures on historical releases invalid. OpenPGP verification/trust policies can evaluate signing time, validity period, revocation status, and timestamp evidence. **Never alter old artifacts** to "renew signatures" outside a proper release policy.

In your release process, plan rotations ahead of signing key expiration, test consumer verification, and announce the new key's full fingerprint.

### 18.3. Compromised keys

If a private key is compromised:

- Stop signing releases with that key.
- Revoke it per OpenPGP/organizational procedure.
- Investigate CI, secret stores, logs, and exposure scope.
- Audit releases signed during the suspected window.
- Rotate to a new key via trusted approval.
- Publish verification details for the new key over an independent trusted channel.
- Do not merely delete the key from Git in a new commit: **Git history may still contain the secret**, requiring revocation even if history is rewritten.

## 19. Common errors in Gradle Signing

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| **`Task signMavenJavaPublication not found`** | Publication not signed, wrong publication name, plugin not applied | Check `signing` DSL, `mavenJava`, and `tasks --all` |
| **`Cannot perform signing task because it has no configured signatory`** | Release `required` yet no valid key provided | Supply `ORG_GRADLE_PROJECT_signingKey`/`signingPassword` via trusted secret store |
| **`Wrong PGP secret key` / invalid armored block** | CI secret lost newlines, missing header/footer, or public key used | Inspect format in secret manager; never print key to logs |
| **`Incorrect passphrase`** | Password doesn't match key, secret store holds stale version | Rotate/fix secret reference; do not strip key protection |
| **No `.asc` signatures after publish** | Signing not required for SNAPSHOT, wrong sign target, or task skipped | Check version/policy/task graph/signing credentials |
| **`JAR.asc` exists yet `POM.asc` missing** | Signed only the `jar` task instead of `MavenPublication` | Sign `publishing.publications.mavenJava` |
| **GPG `good signature` yet untrusted warning** | Public key imported without established identity trust | Compare full fingerprint via trusted channel |
| **`BAD signature`** | Artifact bytes modified or signature paired with wrong file | Verify matching version/checksum pair; investigate tampering |
| **`No public key`** | GPG has not imported the right release public key | Fetch key from trusted source, verify fingerprint, import |
| **`Different key fingerprint`** | Unannounced key rotation or spoofing | Halt release acceptance; verify owner/signing policy |
| **`Key expired/revoked`** | Key lifecycle unmanaged | Check history/revocation policy; rotate per procedure |
| **`gpg executable not found`** | `useGpgCmd` used yet GnuPG missing on CI/host | Install proper executable or use in-memory PGP |
| **`gpg-agent/pinentry error`** | Agent cannot prompt interactively on CI, key locked | Configure noninteractive GPG/agent or use in-memory |
| **`sign` works locally yet fails in CI** | Local keyring present; CI lacks key/permissions/newlines | Pass secrets via protected env and inspect runtime |
| **`test` passes yet `publish` fails signing** | Signing runs only when publication is published | Expected boundary; check credentials/release gate |
| **`SNAPSHOT unsigned`** | `required=false`, no signatory provided | Valid if policy permits; never promote as a release |
| **`release unsigned` despite passing publish** | `required` set false or faulty release logic | Enforce signing policy and inspect published `.asc` files |
| **Private key leaked in CI logs** | Debug prints/env dumps/`set -x` | Revoke key, scrub logs, fix pipeline, rotate |
| **Private key found in Git history** | Committed key file or `gradle.properties` | Revoke/rotate immediately; handle history per policy |
| **Signatures differ across runs** | OpenPGP signatures embed timestamps/metadata/randomness | Do not expect identical `.asc` bytes every run; verify each signature |
| **Artifact altered after signing** | Publisher/transformer modified bytes | Sign the final artifact; never mutate after signing |
| **Maven repository missing files** | Wrong publish config/task/staging repository | Inspect generated publication files and repo layout |
| **POM contains credentials** | Confused repository auth with POM metadata | Never place secrets in POM/build artifacts |
| **Module metadata signature missing** | Gradle Module Metadata not published or different Gradle behavior | Check publication contents and signing targets |
| **CI secrets available to PRs** | Insecure pipeline permissions | Separate PR tests from protected release signing |
| **`Cannot find Java 17 toolchain`** | JDK/Gradle version/provisioning mismatch | Install JDK 17, use compatible Gradle Wrapper |
| **Signature passes yet malware present** | Publisher key signed a compromised build | Add SLSA/provenance, reviews, tests, supply-chain controls |

### 19.1. Debugging in order

~~~text
Signing/publishing release misbehaving?
             |
             v
1. Right project/module and publication name?
             |
             v
2. Are maven-publish + signing plugins applied?
             |
             v
3. Is signMavenJavaPublication in the task graph?
             |
             v
4. What policy do isRelease/required enforce?
             |
             v
5. Does CI supply the right signingKey/signingPassword?
             |
             v
6. Is the key a valid ASCII-armored OpenPGP secret key?
             |
             v
7. Did the Sign task generate *.asc for artifacts/metadata?
             |
             v
8. Did publish place the right files into staging repo?
             |
             v
9. Does GPG verify pass with the trusted public key/fingerprint?
             |
             v
10. Are release approvals, SBOM, artifact digests, and logs complete?
~~~

Inspection commands that do not print secrets:

~~~bash
./gradlew --version
./gradlew tasks --all
./gradlew help --task signMavenJavaPublication
./gradlew -PreleaseVersion=1.0.0 \
    publish --dry-run

gpg --list-keys --keyid-format LONG
gpg --fingerprint
~~~

**`--dry-run` does not execute signing actions or publish**; it only shows the task graph. Never treat it as proof that signatures exist.

## 20. Concrete CI security checklist

Before allowing any job to receive a secret signing key:

- [ ] Job runs only on protected tags/branches and after approval.
- [ ] Untrusted PR/fork code never receives the signing private key.
- [ ] Who can edit build scripts/CI workflows is strictly controlled.
- [ ] CI secrets live in a secret store, never in YAML/source.
- [ ] No **`set -x`**, environment dumps, `println` of keys, or debug logs exposing secrets.
- [ ] Secrets are injected only into the signing step and cleared after the job per runner policy.
- [ ] Keys have passphrases and owner/rotation/revocation policies.
- [ ] Full public fingerprint is published via an independent trusted channel.
- [ ] Release `signing.required=true` per version/pipeline policy.
- [ ] Build/tests pass prior to promoting artifacts.
- [ ] `MavenPublication` includes accurate JAR, sources/Javadoc, and metadata.
- [ ] Unsigned SNAPSHOTs are never published under official release versions.
- [ ] Detached `.asc` files are generated and uploaded for every critical artifact.
- [ ] Consumers verify signatures and fingerprints, not hashes alone.
- [ ] Repository publish tokens are separate from signing secrets with least privilege.
- [ ] Wrapper, plugins, and dependencies are controlled/verified/pinned appropriately.
- [ ] Artifacts from unverified external jobs are never signed without checking digests/provenance.
- [ ] Audit records capture: commit SHA, artifact coordinates/version, checksums, signing fingerprint, CI run ID.
- [ ] Revocation/rotation/incident-response procedures exist in case of key compromise.

## 21. Practice exercises

### Exercise 1 — Signing task graph

Run **`./gradlew tasks --all`** and **`./gradlew help --task signMavenJavaPublication`**. Explain why the sign task appears after **`sign publishing.publications.mavenJava`**, while **`test`** does not require signing.

### Exercise 2 — Snapshot without secrets

With the default **`1.0.0-SNAPSHOT`** version, run **`./gradlew clean test publish`**. Inspect the staging repository and explain why policy permits unsigned snapshots while forbidding unsigned releases.

### Exercise 3 — Release without secrets

In an environment lacking `signingKey`/`signingPassword`, run:

~~~bash
./gradlew -PreleaseVersion=1.0.0 publish
~~~

Observe the `Sign` task error and explain why failing the build is the right behavior. Do not "fix" it with `required=false`. No real private key is required to complete this exercise.

### Exercise 4 — Signing a release in an isolated environment

In an authorized test environment, generate a temporary signing key stored **outside the repository**. Supply the private key/password via a secret manager, run a release publish to `localStaging`, and inspect JAR/POM/sources **`.asc`** files.

Never copy a private key into chat, README, or test artifacts. Use a **dedicated test key**, never a company production key.

### Exercise 5 — Verifying the public fingerprint

Import the lab's public key into GPG, check the full fingerprint, and run **`gpg --verify`**. Explain why GPG can report a valid signature while still warning that trust is unestablished.

### Exercise 6 — Modifying bytes after signing

Copy the JAR into a temporary directory and alter the copy's contents without touching the release repository. Try verifying the old signature against the modified copy. Explain why signatures must bind to the exact published bytes.

### Exercise 7 — Signing only the JAR

Temporarily change the signing target to the **`jar`** task instead of `MavenPublication`, then compare the signed artifacts. Why must a proper Maven release also sign POM/metadata? Restore publication signing afterward.

### Exercise 8 — Removing sources/Javadoc

Temporarily omit **`withSourcesJar()`/`withJavadocJar()`**, inspect publication artifacts and `Sign` task outputs, then re-enable them. Why shouldn't you assume every publication has exactly five files?

### Exercise 9 — Switching to GnuPG

On an experimental branch on a machine with `gpg-agent`, replace the in-memory block with **`useGpgCmd()`**, select a controlled key, and publish to local staging. Compare security tradeoffs with passing an ASCII-armored key via CI env.

### Exercise 10 — Lost newlines in a secret

In an isolated test environment, intentionally supply a malformed armor secret string (never using a production private key) and read the error. Explain why secret managers must preserve multiline formatting; never print keys to debug.

### Exercise 11 — Rotation incident

Simulate a signing subkey compromise. Write a checklist: revoke, rotate, update public fingerprint, notify consumers, audit releases and CI. Do not merely delete the secret from Git in a new commit.

### Exercise 12 — Separation of duties

Design CI for a team: developers push code, release approvers approve, protected runners read the private key, and deploy jobs hold the publish token. Why shouldn't a single person or step hold every privilege?

## 22. Self-check questions

1. What type of signature does the Gradle Signing plugin generate?
2. Is a **`.asc`** file an encrypted version of the JAR?
3. How do the responsibilities of public and private keys differ?
4. Why is seeing "Good signature" alone not enough to trust an artifact?
5. Why is a full fingerprint more trustworthy than a short key ID?
6. Does the **`signing`** plugin automatically create the **`mavenJava`** publication?
7. Which configuration creates the **`signMavenJavaPublication`** task?
8. Why does signing only the JAR fail to guarantee the POM was signed?
9. How does **`publish`** differ from **`sign`** and **`build`**?
10. Which project property does Gradle derive from **`ORG_GRADLE_PROJECT_signingKey`**?
11. Does **`useInMemoryPgpKeys(...)`** encrypt or hide the secret from build plugins?
12. Why shouldn't **`~/.gradle/gradle.properties`** containing secrets be committed to a repo?
13. Can **`useGpgCmd()`** work on a machine without GnuPG installed?
14. Does **`required=false`** for snapshots mean releases are allowed unsigned?
15. Why should a release without a signing key fail during `publish`?
16. When should CI inject the private key?
17. Why never inject keys into builds from untrusted PRs?
18. Which files does **`gpg --verify`** require?
19. Why does signing first and editing the JAR afterward break verification?
20. How should expired or revoked signing keys be handled?
21. Can a public key be shared broadly, and what must still be controlled?
22. Do OpenPGP signatures replace SBOMs, provenance, or testing?
23. Which components might Maven Central/public repositories require to be signed?
24. Why isn't **`publishToMavenLocal`** confirmation that a release reached the server?
25. Does Java 17 compilation success prove an artifact was signed properly?
26. When using a signing subkey, what is Gradle's three-parameter API used for?
27. Why should repository credentials and signing credentials be kept separate?
28. Should an unsigned snapshot be treated as an official release artifact?
29. Why must CI environments avoid debug environment dumps?
30. Must you always sign the entire **`build/`** directory?

**Suggested answers:** (1) OpenPGP; (2) no; (3) private signs, public verifies; (4) identity/fingerprint must also be verified; (5) avoids short-ID collisions/spoofing; (6) no; (7) signing the publication; (8) metadata files are independent; (9) `build` produces, `sign` generates signatures, `publish` uploads; (10) `signingKey`; (11) no; (12) leaks secrets; (13) no; (14) no; (15) `signing.required` per release policy; (16) only trusted release jobs; (17) build code can read/exfiltrate secrets; (18) detached `.asc`, exact artifact bytes, and trusted public key; (19) signatures bind to bytes; (20) rotate/revoke/notify; (21) yes, verify full fingerprint; (22) no; (23) JAR, POM, sources/Javadoc, metadata per policy; (24) local only; (25) no; (26) specifying subkey ID, secret key, and password; (27) least privilege; (28) no; (29) prevents leaking private keys; (30) no, sign targets serving the publication/verification contract.

## 23. Official Gradle and OpenPGP documentation

- [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html)
- [Gradle — Signing Artifacts](https://docs.gradle.org/current/userguide/publishing_signing.html)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Gradle — Build Environment: Project Properties](https://docs.gradle.org/current/userguide/build_environment.html)
- [Gradle — Publishing Overview](https://docs.gradle.org/current/userguide/publishing_overview.html)
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html)
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html)
- [Gradle — Configuring Publication Repositories](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [GnuPG — Manual](https://gnupg.org/documentation/manuals/gnupg/)
- [OpenPGP — IETF Standards](https://www.rfc-editor.org/rfc/rfc9580)
- [GitHub Actions — Using Secrets](https://docs.github.com/en/actions/security-guides/using-secrets-in-github-actions)

**Conclusion:** The Gradle Signing plugin signs Maven publications or selected artifact outputs with OpenPGP, creating detached **`.asc`** files for consumers to verify using a public key. Yet **signing the right files**, **keeping private keys outside source**, **granting keys only to trusted release CI**, **mandating signing on releases**, **verifying fingerprints over trusted channels**, and **managing rotation/revocation** are what make a responsible release workflow. A valid signature proves the bytes and the signing key, not an automatic certificate that the software has no vulnerabilities.

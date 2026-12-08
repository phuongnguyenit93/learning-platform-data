# Verifying Ant Download Sources, Extension JARs, and Dependencies to Protect the Build Chain

A project using **Apache Ant** may have a very simple `build.xml` yet still depend on many components running with the privileges of the build account: the Ant distribution, JDK, extension tasks, Java libraries, and tools invoked from tasks. If you inspect only the project's source code while ignoring the provenance of these components, the build can run unwanted code during compilation, testing, or packaging.

In the **Build Security** topic of the **Build Tool Ant** module, this lesson teaches **how to verify Ant download sources, extension JARs, and dependencies**. The focus is the chain of trust from the publisher to the file actually executed, how to verify checksums and digital signatures, how to pin versions, and how to prevent an unverified dependency from entering the classpath.

## 1. Why Verify Both Ant and Libraries?

Apache Ant executes tasks described in `build.xml`. Some tasks are built into Ant, but Ant can also load classes from external JARs via `<taskdef>`, `<typedef>`, Antlib, or the classpath. These classes are executable Java code with execution privileges, not merely data to be read.

Examples of places where code can enter the pipeline:

| Component | Examples | Risk If Unverified |
|---|---|---|
| **Ant distribution** | `apache-ant-...-bin.zip` or `.tar.gz` archive | Core Ant/JAR files altered; running version differs from expected |
| **Ant extension / Antlib** | Custom task JARs, Apache Ivy, vendor-released tasks | Task code runs during the build, able to read files and invoke commands with runner privileges |
| **Compile and runtime dependencies** | Libraries in `lib/`, libraries downloaded from Maven repositories, transitive dependencies | JAR swapped, wrong version, fetched from wrong repository, containing malware or vulnerabilities |
| **External tools** | JDK, compiler, CLIs downloaded over the network, installer scripts | Programs run outside the JVM and affect the build environment |

Three questions to answer for every artifact:

1. **Provenance:** Which project/publisher does it come from, which URL or repository, and who controls that source?
2. **Integrity and authenticity:** Do the downloaded bytes match the expected version? Is there a signature from a verified publisher?
3. **Repeatability:** Will the next build use the exact same version and exact same bytes, even if caches or repositories change?

These three questions are related but not synonymous. HTTPS protects transit to an authenticated server; a checksum verifies bytes; a digital signature confirms the data was signed by the corresponding key; while vulnerability and license checks evaluate **fitness for use**. A JAR with a matching checksum can still contain vulnerabilities or come from an untrusted vendor.

## 2. Chain of Trust from Download to Class Loading

Picture every use of a tool or dependency as a chain:

~~~text
Official site / repository
             |
             v
Identify SPECIFIC artifact name and version
             |
             v
Download artifact via HTTPS + download checksum / signature
             |
             v
Verify hash and signature against trusted source
             |
             v
Store verified artifact in managed repository
             |
             v
Load into ANT_HOME/lib, -lib, classpath, or taskdef
             |
             v
Build, test, package
~~~

The key point is **verifying before executing or loading classes**. If a malicious JAR is already in `ANT_HOME/lib` and loaded by the JVM when Ant starts, creating a `verify` target that runs *inside Ant* is no longer a complete barrier. For components required to start Ant itself, verify them in a separate shell step, CI bootstrap, or installation environment before invoking `ant`.

For dependencies used only in a later target, you can verify the hash in a preceding target before executing `<taskdef>` or `<javac>` using that JAR.

## 3. Choosing the Right Download Source for Apache Ant

### 3.1. Prefer Official Pages and Distribution Repositories

Start from the Apache Ant project website:

- Project home and documentation: https://ant.apache.org/
- Binary distribution download page: https://ant.apache.org/bindownload.cgi
- Apache release distribution infrastructure: `https://downloads.apache.org/ant/`
- Archive of older releases: `https://archive.apache.org/dist/ant/`

These URLs serve **different roles**. The homepage helps locate releases and verification instructions. The `downloads.apache.org` area provides current releases as organized by Apache. The `archive.apache.org` repository is for older releases and does not imply recommending older versions for new systems.

Check the project name, version, platform, and file format. For example, Ant binary package names look like:

~~~text
apache-ant-X.Y.Z-bin.zip
apache-ant-X.Y.Z-bin.tar.gz
~~~

In practice, `X.Y.Z` must be replaced with a **specific version approved by the project**. Do not use tags like `latest` as input to a release pipeline when build reproducibility is required. Nor should you trust an ad-heavy site, shortened URL, or unfamiliar mirror merely because the filename contains `apache-ant`.

**A valid download source is the starting point, not the final verification.** The remainder consists of checking bytes, signing keys, and which Ant binary is actually launched.

### 3.2. Using SHA-512 to Detect Data Discrepancies

Apache release pages usually provide checksum files (for example with a `.sha512` extension) alongside the release package. A checksum is computed from **all bytes of the file**. If a single byte changes, the hash value will almost certainly change.

Example using a Linux shell with filenames downloaded from the release page:

~~~bash
archive="apache-ant-X.Y.Z-bin.zip"

# .sha512 file downloaded from the release page.
cat "$archive.sha512"

# Compute SHA-512 on the actual zip file.
sha512sum "$archive"
~~~

On macOS, depending on installed tools:

~~~bash
shasum -a 512 "apache-ant-X.Y.Z-bin.zip"
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash -LiteralPath '.\apache-ant-X.Y.Z-bin.zip' -Algorithm SHA512 |
    Format-List Algorithm,Hash,Path
~~~

Compare the hex string in your computed output against the expected hex string provided by the release source. Some `.sha512` files contain only the hash; others include the filename or custom formatting. Do not assume every `.sha512` file can be passed directly to `sha512sum -c` without checking its format first.

- **Match:** the downloaded file has the same content as the file the checksum describes.
- **Mismatch:** stop; discard the downloaded file, inspect the source, cache, and proxy, and re-download from a trusted source.
- **No trusted checksum:** there is insufficient evidence of integrity; do not compute a hash from the newly downloaded file and treat it as the authoritative value.

Security note: if an attacker can replace **both the download package and the checksum file at the same source**, a checksum alone does not prove the publisher's identity. When a release signature exists, verify the signature as well.

### 3.3. Verifying Release PGP/GPG Signatures

Apache software releases typically include an ASCII-armored signature file with a `.asc` extension. A signature checks whether the content was signed by the corresponding private key.

Assuming you have downloaded:

~~~text
apache-ant-X.Y.Z-bin.zip
apache-ant-X.Y.Z-bin.zip.sha512
apache-ant-X.Y.Z-bin.zip.asc
KEYS
~~~

The `KEYS` file lists public keys referenced through the project's channels; look up the current link on the Ant/Apache site. Example workflow:

~~~bash
# Inspect fingerprints before deciding to trust keys.
gpg --show-keys --with-fingerprint KEYS

# Import public keys after verifying source and fingerprint.
gpg --import KEYS

# Verify signature against the EXACT downloaded archive file.
gpg --verify \
    apache-ant-X.Y.Z-bin.zip.asc \
    apache-ant-X.Y.Z-bin.zip
~~~

After running `gpg --verify`, read the signer information and the **fingerprint** of the key used, then compare it against publisher details verified through an independent trusted channel. A `Good signature` line only asserts that the signature matches the data **for the public key on hand**. If the public key was also supplied by an attacker, the mathematical check can succeed while the publisher remains spoofed.

GPG may print a warning that the key's trust level has not been set even when the signature is valid. Do not ignore it; clearly distinguish a **technically valid signature** from **having authenticated the publisher's genuine key**.

If no signature is found or the fingerprint cannot be verified, handle it according to project policy: do not allow the package into the release pipeline until a trusted source or an approved equivalent verification is available.

### 3.4. Verifying Which Ant Binary Actually Runs

Sometimes a machine has multiple Ant versions installed and the system runs a different one than the file just verified. After installing the trusted version, check:

~~~bash
command -v ant
ant -version
printf 'ANT_HOME=%s\n' "$ANT_HOME"
~~~

On Windows PowerShell:

~~~powershell
Get-Command ant | Format-List Source
ant -version
Write-Output "ANT_HOME=$env:ANT_HOME"
~~~

These commands identify the launcher and version visible from `PATH`; they **do not replace** checksum/signature verification of the installation package. In CI environments, point explicitly to the Ant path installed from the verified artifact rather than relying on an arbitrary installation on the runner machine.

## 4. Verifying Extension JARs: Where Ant Can Load Code

Ant supports several ways to add tasks and types:

- Placing JARs into the Ant installation's `lib` directory, usually `ANT_HOME/lib`.
- Placing JARs into the user library directory, usually `~/.ant/lib`.
- Adding libraries via the `-lib` command-line option.
- Specifying `classpath` or `classpathref` when declaring `<taskdef>` or `<typedef>`.

These locations belong to the **execution surface** of the build. Therefore, each JAR in these locations must be verified even when `build.xml` has no explicit dependency-download declaration.

### 4.1. Using Identified Sources and Pinned Versions

Suppose a custom Ant task is released as:

~~~text
vendor-task-2.4.1.jar
~~~

A useful provenance record should include:

| Field | Illustrative Value |
|---|---|
| Name | `vendor-task` |
| Version | `2.4.1` |
| Download source | HTTPS URL of an approved publisher/artifact repository |
| Byte fingerprint | SHA-256 or SHA-512 of the specific JAR |
| Signature (if available) | Signature file and publisher key fingerprint |
| Purpose | Code-generation task in the build |
| Usage location | `tools/antlib/vendor-task-2.4.1.jar` |
| Approver/method | Project review process |

The name, version, and hash here illustrate a **management pattern**, not details of a real JAR. Do not infer provenance from the filename or the `Implementation-Vendor` field inside the manifest, since whoever built the JAR can write those fields.

### 4.2. Manual Inspection Table with the JDK

For a downloaded JAR:

~~~bash
sha256sum tools/antlib/vendor-task-2.4.1.jar

# List classes and resources inside the JAR.
jar tf tools/antlib/vendor-task-2.4.1.jar

# Only verify JAR signature if the publisher signed it via Java JAR signing.
jarsigner -verify -verbose -certs tools/antlib/vendor-task-2.4.1.jar
~~~

On macOS, `sha256sum` can be replaced with `shasum -a 256`; on Windows use:

~~~powershell
Get-FileHash -LiteralPath '.\tools\antlib\vendor-task-2.4.1.jar' -Algorithm SHA256
~~~

`jar tf` only lists entries in the JAR, which helps spot unusual contents or missing expected files; it **does not prove** the publisher is trustworthy.

`jarsigner -verify` is meaningful for a JAR signature only if the artifact was actually signed with Java JAR signing. A JAR without a JAR signature is not automatically malicious; the publisher may use an external PGP `.asc` signature or another verification process. Conversely, a valid JAR signature still requires inspecting the certificate, signer identity, and appropriate trust status. Do not confuse a `.jar.asc` verified by GPG with signatures embedded in `META-INF/` inside the JAR.

### 4.3. Load Tasks Only After Verification

A helpful project layout:

~~~text
project/
├── build.xml
├── scripts/
│   └── verify-sources.sh       # Bootstrap step outside Ant if needed
├── tools/
│   └── antlib/
│       └── vendor-task-2.4.1.jar
├── verification/
│   └── approved-artifacts.txt
└── src/
~~~

A conceptual example in `build.xml`:

~~~xml
<project name="secure-ant-example" default="use-extension">
    <property name="extension.jar"
              location="tools/antlib/vendor-task-2.4.1.jar"/>

    <target name="verify-extension">
        <!-- Value passed from a reviewed manifest or trusted CLI. -->
        <fail unless="extension.expected.sha256"
              message="Missing approved SHA-256 for extension"/>

        <available file="${extension.jar}"
                   type="file"
                   property="extension.jar.present"/>
        <fail unless="extension.jar.present"
              message="Extension JAR file is missing"/>

        <checksum file="${extension.jar}"
                  algorithm="SHA-256"
                  property="extension.actual.sha256"/>

        <condition property="extension.hash.ok">
            <equals arg1="${extension.actual.sha256}"
                    arg2="${extension.expected.sha256}"
                    casesensitive="false"
                    trim="true"/>
        </condition>

        <fail unless="extension.hash.ok"
              message="Extension JAR hash mismatch; stopping build"/>
    </target>

    <target name="use-extension" depends="verify-extension">
        <!-- Replace class and task name with the actual extension. -->
        <taskdef name="vendorTask"
                 classname="example.vendor.ant.VendorTask"
                 classpath="${extension.jar}"/>
        <vendorTask/>
    </target>
</project>
~~~

This is an **illustrative pattern for a real project JAR/task**; the class name `example.vendor.ant.VendorTask` and JAR version are hypothetical. The value `extension.expected.sha256` must be provided from an approved record, such as a managed property file or `-Dextension.expected.sha256=...`. Do not derive the “expected” value by computing it from the unverified JAR in that very step.

Ant runs `verify-extension` before `use-extension` because of the `depends` relationship. After the hashes match, the JAR is used in `taskdef`. However, this protects only when the JAR **has not already been loaded from elsewhere**; if the extension has been placed in `ANT_HOME/lib` or `~/.ant/lib`, it must be verified **before starting Ant**.

### 4.4. Narrowing Libraries Loaded at Startup

Command-line options useful in controlled environments:

~~~bash
ant -nouserlib -noclasspath -lib tools/antlib build
~~~

Meaning:

- `-nouserlib`: do not load additional JARs from the user library directory `~/.ant/lib`.
- `-noclasspath`: do not pull in additional entries from the `CLASSPATH` environment variable under Ant's mechanism.
- `-lib tools/antlib`: add specified JARs/classes from a trusted path.

**Important:** `-lib` adds libraries rather than completely isolating Ant from libraries already present in `ANT_HOME/lib`. To reduce accidental loading risks, use a verified Ant distribution and manage `ANT_HOME/lib` as well; avoid arbitrary JARs from a user home directory on shared runners. The directory given to `-lib` must also contain **only** verified JARs.

To inspect installation diagnostics, you can run `ant -diagnostics` in an internal environment. The output may contain paths and machine configuration details; do not automatically publish full diagnostics to public logs.

## 5. Verifying Compile and Runtime Dependencies

In an Ant project, dependencies can arrive via several models:

1. JARs stored directly in the repository under `lib/`.
2. JARs pre-downloaded by CI and placed into `lib/` or a cache.
3. JARs resolved through Apache Ivy, a Maven repository, or another management tool.
4. Transitive dependencies: library A depends on B and C; these JARs are not necessarily listed directly in `build.xml`.

Verifying only direct dependencies is insufficient. If the build loads a transitive JAR, that JAR must also have its provenance, version, and contents managed.

### 5.1. Pinning Versions Using Full Coordinates

In the Maven ecosystem, an artifact is usually identified by:

~~~text
groupId : artifactId : version
~~~

Illustrative example:

~~~text
org.apache.commons : commons-lang3 : 3.14.0
~~~

The corresponding Maven path may look like:

~~~text
org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar
~~~

Coordinates specify the **requested release**. A hash specifies the **bytes of the file actually received**. These two control layers complement each other, because a properly named file can still be swapped if the repository, proxy, cache, or copy process is compromised.

Do not use:

~~~text
latest.release
latest.integration
1.+
[1.0,)
SNAPSHOT (for release artifacts requiring repeatability)
~~~

in a build chain that requires version pinning. These patterns illustrate dynamic or time-varying version selection; exact mechanisms depend on the dependency management tool.

### 5.2. Downloading Only from Approved Repositories

Maven Central has an official HTTPS endpoint:

~~~text
https://repo.maven.apache.org/maven2/
~~~

For internal dependencies, use an organization-controlled artifact repository and configure appropriate access permissions. Do not add an unfamiliar repository just to “get the JAR” after the primary repository fails. If the same coordinates exist across multiple repositories, resolver order or tool policy can decide which version gets selected; that is a source of **dependency confusion**.

A dependency record should track at least:

~~~text
groupId / org
artifactId / name
version
packaging / classifier (if any)
approved repository / source
SHA-256 or SHA-512
reason for use
review status
~~~

`.sha1` and `.md5` files in legacy repositories can help detect transmission errors, but should not be used as the sole security check when defending against intentional substitution. Prefer SHA-256/SHA-512, trusted signatures where available, and artifact repository policies.

### 5.3. Example of Verifying Dependencies Before Compiling

Suppose you have JAR `verified-libs/commons-lang3-3.14.0.jar` and a managed configuration file `verification/checksums.properties`:

~~~properties
# The value below is a PLACEHOLDER; replace with an actual verified SHA-256.
commons.lang3.expected.sha256=REPLACE_WITH_APPROVED_64_HEX_SHA256
~~~

`build.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="dependency-check" default="compile" basedir=".">

    <property name="deps.dir" location="verified-libs"/>
    <property name="classes.dir" location="build/classes"/>
    <property file="verification/checksums.properties"/>

    <target name="verify-dependencies">
        <fail unless="commons.lang3.expected.sha256"
              message="Approved SHA-256 not declared"/>

        <available
            file="${deps.dir}/commons-lang3-3.14.0.jar"
            type="file"
            property="commons.lang3.present"/>
        <fail unless="commons.lang3.present"
              message="Missing commons-lang3-3.14.0.jar"/>

        <checksum
            file="${deps.dir}/commons-lang3-3.14.0.jar"
            algorithm="SHA-256"
            property="commons.lang3.actual.sha256"/>

        <condition property="commons.lang3.verified">
            <equals arg1="${commons.lang3.actual.sha256}"
                    arg2="${commons.lang3.expected.sha256}"
                    casesensitive="false"
                    trim="true"/>
        </condition>

        <fail unless="commons.lang3.verified"
              message="Dependency hash mismatch: commons-lang3"/>
    </target>

    <target name="compile" depends="verify-dependencies">
        <mkdir dir="${classes.dir}"/>

        <javac srcdir="src"
               destdir="${classes.dir}"
               includeantruntime="false">
            <classpath>
                <pathelement
                    location="${deps.dir}/commons-lang3-3.14.0.jar"/>
            </classpath>
        </javac>
    </target>
</project>
~~~

After the maintainer has verified and recorded the real hash in the property file, run:

~~~bash
ant compile
~~~

Ant computes the SHA-256 from the JAR on disk. If it differs from the approved hash, the `<fail>` task halts the build **before** the JAR is placed onto `javac`'s classpath. For multiple dependencies, you can repeat this mechanism or create a digest manifest and an independent bootstrap script to verify all artifacts.

The example above illustrates build-level integrity verification; to meet supply-chain requirements, you also need to control **who has permission to modify** the file containing hashes. If an unreviewed change can edit both the JAR and `checksums.properties` simultaneously, hash comparison can be bypassed.

### 5.4. Transitive Dependencies with Apache Ivy

Ant is a build tool; it does not natively provide a complete Maven-style transitive dependency resolution mechanism. **Apache Ivy** is a tool that can integrate with Ant to resolve and manage dependencies.

Simple `ivy.xml` configuration example:

~~~xml
<ivy-module version="2.0">
    <info organisation="example.org" module="sample-app"/>

    <dependencies>
        <dependency org="org.apache.commons"
                    name="commons-lang3"
                    rev="3.14.0"/>
    </dependencies>
</ivy-module>
~~~

Example `ivysettings.xml` using an explicitly specified Maven Central endpoint:

~~~xml
<ivysettings>
    <settings defaultResolver="central"/>
    <resolvers>
        <ibiblio name="central"
                 m2compatible="true"
                 root="https://repo.maven.apache.org/maven2/"/>
    </resolvers>
</ivysettings>
~~~

This is an **illustrative configuration** requiring Ivy to be installed and declared to Ant; it is not a feature built into plain Ant. `rev="3.14.0"` pins the requested revision, but it is not yet a complete lock of all transitive dependencies and every downloaded file.

For a pipeline requiring high repeatability:

- Manage specific versions for both direct dependencies and transitively resolved versions.
- Record an inventory of JARs actually participating in the build, including coordinates and hashes.
- Use approved repositories/mirrors and restrict resolvers from unknown sources.
- Verify cached data: an earlier valid download does not prove the current cached file has not been replaced.
- Protect and log changes to dependency declaration files, repository settings, and digest manifests.

Depending on version and tool, resolver checksum capabilities vary. Checksums served by the same untrusted server solve only part of the problem; do not assume “download succeeded” means the dependency has been comprehensively verified.

## 6. Inventorying and Content-Locking Artifacts

A review-friendly management approach is keeping a dependency inventory alongside the project or in an approved artifact system:

| Type | Name/Coordinates | Version | Path/Repository | Approved Hash | Where Used |
|---|---|---|---|---|---|
| Tool | Apache Ant | `X.Y.Z` | Apache official release | SHA-512 + signature verification | CI bootstrap |
| Antlib | `vendor-task` | `2.4.1` | Vendor repository | SHA-256; signature if available | `taskdef` |
| Dependency | `org.apache.commons:commons-lang3` | `3.14.0` | Maven Central/approved mirror | SHA-256 | `javac`/runtime |
| External tool | JDK | Approved release | JDK distributor | Vendor digest/signature | JVM running Ant |

Each record should point to verification evidence, such as an official URL, signer fingerprint, and version-update review ticket. For internal artifacts, enforce a rule **never to overwrite the bytes of an already-released version**. If content changes, release a new version/tag, update the hash, and re-review.

Rather than re-downloading arbitrarily on every build, CI can use an internal artifact repository that allows ingestion only after verification. However, residing in an internal mirror does not automatically make a JAR trustworthy: the mirror's ingestion process, write permissions, and storage are also part of the chain of trust.

## 7. Controlling `lib` Directories, Classpath, and Caches

Several “hidden” dependency sources are easily overlooked:

~~~text
ANT_HOME/lib/             # Ant distribution JARs and extra libraries
~/.ant/lib/               # JARs in user home
ANT_OPTS                  # JVM arguments for Ant
CLASSPATH                 # Environment variable that can affect classpath
ant -lib ...              # Libraries specified via command line
build.xml <taskdef ...>   # Classpath defining custom tasks
project/lib/              # Libraries in the repository
Ivy / repository cache    # Files that may have been pre-downloaded
~~~

In CI:

1. Use managed images/runners with verified JDK and Ant, and restrict write access to tool directories.
2. Explicitly declare which additional libraries are permitted to load.
3. Do not rely on a single user's cache or an uncontrolled runner cache.
4. Record the Ant/JDK versions and the set of JARs used for a release build.
5. Watch out for environment parameters or init scripts that can inject behavior outside `build.xml`.

You can pass `ant -nouserlib -noclasspath` to eliminate two unexpected loading paths; however, you still need to check `ANT_HOME/lib` and any `-lib` entries explicitly passed. Do not treat a command-line option as a substitute for managing build environment permissions.

In particular, if a target before verification already invokes `taskdef` from an unverified JAR, the hash check runs **too late**. Establish dependencies or split out bootstrap to enforce verification order.

## 8. When Checksums, Signatures, or Download Sources Have Problems

### 8.1. Checksum Mismatch

**Symptom:** The computed SHA-256/SHA-512 differs from the approved value.

Possible causes: incomplete download, wrong version downloaded, corrupted cache, mirror returning wrong data, or unauthorized substitution.

**Remediation:** stop the build; do not edit the “expected” hash to match the newly downloaded file. Delete the suspect file in quarantine, re-fetch from a verified source, compare evidence, and update versions only through review. If the failure occurs in an internal repository, audit repository logs and write permissions.

### 8.2. Valid Signature but Untrusted Key

**Symptom:** GPG reports a mathematically valid signature but trust has not been established, or the fingerprint differs from the expected signer.

**Remediation:** look up the fingerprint through authoritative sources and independent trusted channels; verify the exact publisher. Do not import a new key from the same unfamiliar link and treat signature validity as sufficient proof.

### 8.3. Task Automatically Downloads Dependencies from HTTP or an Unfamiliar Mirror

**Symptom:** logs show URLs outside the approved list, plain HTTP, or endpoints with names resembling official repositories.

**Remediation:** reconfigure the resolver to HTTPS and the approved repository list, and stop fetching artifacts via uncontrolled fallbacks. Re-evaluate JARs already cached from that source.

### 8.4. Same Version, Two Machines Have Different JAR Contents

**Symptom:** identical filename `lib/example-1.0.jar`, yet checksums differ between a developer machine and CI.

**Remediation:** verify the source of each file, check whether the artifact was overwritten or rebuilt under the same version, and use the approved digest to determine the right bytes. Do not rely solely on filename or timestamp.

### 8.5. Signature and Hash Match, Yet the Dependency Still Poses Risk

Verifying provenance and integrity is not the same as checking for security vulnerabilities or source code behavior. A dependency can be an authentic release yet contain known vulnerabilities. Additional evaluation of advisories/CVEs, supported versions, SBOMs, licenses, and build runner permissions is needed according to project requirements.

## 9. Safe Process for Updating Ant and Dependencies

For example, when upgrading a JAR or Ant:

1. **Propose a specific change:** artifact name, old/new versions, rationale, and publishing project.
2. **Verify the source:** navigate from the official website to the release endpoint; avoid unverified third-party links.
3. **Download and verify:** fetch the artifact, strong checksum, and signature if available; verify the signer's fingerprint.
4. **Record:** store coordinates, source URL, digest of actual bytes, verification date, reviewer, and change notes.
5. **Test in an isolated environment:** build and test with the exact verified artifact; consider vulnerability scanning and license checks.
6. **Update manifest/version pins:** modify configuration files and digests with review, avoiding accidentally overwriting an older version.
7. **Run the release pipeline:** load Ant/JARs from the managed store and reject any artifact whose digest deviates.
8. **Retain evidence:** store verification logs at the necessary level without exposing credentials or secret keys.

A version change can affect transitive dependencies as well, so the update process must inspect the **actual** resolved artifact list, not just the single modified `rev="..."` line.

## 10. Example Pipeline with a Verification Step Before Invoking Ant

A general CI diagram:

~~~text
Checkout reviewed source
        |
        v
Bootstrap JDK + Ant from approved artifacts
        |
        v
Verify Ant release checksum + signature / provenance
        |
        v
Verify JARs in ANT_HOME/lib, antlib, project/lib
        |
        v
Resolve dependencies from allowlisted repositories
        |
        v
Verify digests of all resolved dependencies
        |
        v
ant -nouserlib -noclasspath -f build.xml build
        |
        v
Test + verify output artifacts + store build results
~~~

To illustrate a simple bootstrap, assume an environment has prepared a manifest file with **pre-approved** SHA-256 checksums:

~~~text
# verification/approved.sha256
# Each line follows the format "hash  path".
# Replace with actual reviewed hashes; do not use hashes computed from suspect files.
<64-hex-sha256>  tools/antlib/vendor-task-2.4.1.jar
<64-hex-sha256>  verified-libs/commons-lang3-3.14.0.jar
~~~

After replacing placeholders with real hashes, a Linux environment with `sha256sum` can verify:

~~~bash
sha256sum --check verification/approved.sha256
ant -nouserlib -noclasspath -f build.xml build
~~~

This is a **mechanism illustration**: lines containing `<64-hex-sha256>` are not yet valid digests; replace them with 64 real hex characters before use. The manifest file must be reviewed and protected against unauthorized edits. On macOS, use an appropriate tool to verify SHA-256; on Windows, write an equivalent step with `Get-FileHash`. This step should run before Ant loads the listed JARs.

If CI downloads Ant on every run, add verification of the Ant package—such as SHA-512 and PGP as shown at the beginning of this lesson—**before** pointing `PATH`/`ANT_HOME` to the downloaded distribution.

## 11. Misconceptions That Lead to Insecurity

**“Downloaded over HTTPS, so it is definitely the genuine JAR.”** HTTPS authenticates the connection to the server under the certificate system, but does not prove the JAR inside was produced by the right publisher, does not prevent a valid mirror from being compromised, and does not verify the release itself.

**“Having a `.sha1` file is enough.”** SHA-1 and MD5 are no longer suitable as defenses against intentional substitution in modern security designs. Use SHA-256/SHA-512 and trusted signatures where available.

**“A matching hash means absolute safety.”** A hash only compares bytes against a known value. If the reference value itself is unprotected, or the release itself has a vulnerability, a hash does not solve the problem.

**“The JAR is already in `~/.ant/lib`, so no need to inspect it anymore.”** That is precisely a location that can hold extensions loaded by Ant outside repository control. On developer machines or shared runners, inventory and enforce policy on it.

**“A pinned version means pinned contents.”** In practice, a version in an unprotected repository can be overwritten, or a cache altered. Pin both version and hash.

**“Checking hashes in the first target protects Ant startup.”** False if the suspect JAR has already been loaded by Ant before the target runs. Bootstrap components must be verified in a separate step prior to startup.

**“A digitally signed JAR cannot contain malware.”** A signature binds bytes to a signing key; evaluating trust, publisher identity, and behavioral risk remains necessary.

## 12. Exercises

### Exercise 1 — Verify the Ant Package

Choose a specific version from the official Apache Ant site. Download the archive, `.sha512` file, and `.asc` if available. Perform:

1. Compute SHA-512 with your operating system's tool and compare against the file published by Apache.
2. Retrieve signing key details from official channels, verify the fingerprint via a trusted source, and run `gpg --verify`.
3. Record the download source, filename, version, hash, and fingerprint. Explain why running only `ant -version` is insufficient.

### Exercise 2 — Detect a Modified JAR

Create a copy **inside a test directory** of a verified JAR, then intentionally change one byte in the copy. Recompute the copy's SHA-256 and compare it against the stored digest.

Conclusion: renaming a file does not change its digest, whereas modifying byte content causes a digest mismatch. Do not attempt to modify files residing in an active project/CI repository.

### Exercise 3 — Block a Dependency Before Compiling

Apply the `verify-dependencies` target from section 5 to a small project. Fill in the real verified SHA-256 of a dependency. Swap the JAR for another file with the same name or intentionally enter an incorrect digest and observe Ant stopping **before** `<javac>`. Then restore the correct JAR/digest and run again.

### Exercise 4 — Inspect Implicitly Loaded Libraries

In a test environment, record:

~~~bash
ant -version
ant -diagnostics
ant -nouserlib -noclasspath -version
~~~

Compare the Ant paths and library locations. Be careful not to publish diagnostic output publicly if it contains system details or internal configuration. Answer: “A JAR file in which directory could be loaded before the first verification target runs?”

### Exercise 5 — Audit a Transitive Dependency List

If the project uses Ivy or another resolver, export the list of resolved artifacts (including transitive ones). For each artifact, record the repository, version, and SHA-256. Flag artifacts lacking provenance evidence or selected via dynamic versions. Try an offline build mode using an approved cache to see whether any dependencies are still fetched implicitly.

## 13. Key Takeaways When Applying to Release Builds

A trustworthy build chain starts with a **verified Ant distribution** and continues across **extension JARs, classpath, direct dependencies, and transitive dependencies**. Pin download sources, versions, digests, and signatures where available; control who can modify manifests; and place checks **before the moment a JAR is executed**. Even after proving the right source and exact bytes, continue evaluating dependency suitability regarding security, licensing, and maintainability.

### References

- [Apache Ant — Official Site](https://ant.apache.org/)
- [Apache Ant — Binary distributions](https://ant.apache.org/bindownload.cgi)
- [Apache Ant Manual — Checksum task](https://ant.apache.org/manual/Tasks/checksum.html)
- [Apache Ant Manual — Taskdef task](https://ant.apache.org/manual/Tasks/taskdef.html)
- [Apache Ant Manual — Command-line options](https://ant.apache.org/manual/running.html)
- [Apache Ivy — Documentation](https://ant.apache.org/ivy/)
- [Apache Software Foundation — Release distribution and verification](https://www.apache.org/dev/release.html)
- [Maven Central — Repository](https://repo.maven.apache.org/maven2/)

# Signing JARs and Verifying Signatures with `signjar` and `verifyjar`

A JAR file can contain bytecode, resources, and Java libraries. When distributing a JAR to others, recipients need a way to check whether contents were modified after the publisher signed it and to know which certificate signed the artifact. Java provides the `jarsigner` tool; Apache Ant integrates it via two tasks: `<signjar>` and `<verifyjar>`.

Signing a JAR generates a digital signature based on the archive contents and the signer's private key. The signature enables checking the integrity of signed entries and identifying the signing certificate. Verifying a signature does not automatically prove the publisher is trustworthy: the recipient must also trust that certificate or certificate chain.

Typical release flow:

```text
Compile and package JAR
          |
          v
     Unsigned JAR
          |
          v
      <signjar>
          |
          v
      Signed JAR
          |
          v
     <verifyjar>
          |
          v
  Include verified JAR in release bundle
```

The key point is that all modifications to the JAR must be finished before signing. Adding, removing, or modifying entries after signing can invalidate the signature.

## 1. How Does a JAR Digital Signature Work?

A JAR is a ZIP-formatted archive. When signing, `jarsigner` creates signature files inside the `META-INF` directory, typically including:

| File | Role |
|---|---|
| `META-INF/MANIFEST.MF` | Manifest containing metadata and digests of entries |
| `META-INF/<SIG>.SF` | Signature file containing digests of the manifest or manifest sections |
| `META-INF/<SIG>.RSA`, `.DSA`, or `.EC` | Signature block containing the digital signature and corresponding certificate info |

The `<SIG>` name is derived from the configured alias or signature filename, usually normalized to uppercase and constrained by signing tool rules. A digest algorithm hashes the data; a signature algorithm uses the private key to sign the digest data. During verification, the tool uses the public key from the certificate to validate the signature and recompute entry digests.

Because signatures are bound to contents, do not edit a JAR after signing. If you need to change resources, manifest, classes, or embedded dependencies, rebuild the JAR from scratch and re-sign it. Renaming the JAR file externally does not alter internal entries, whereas repackaging or altering archive contents can invalidate the signature.

## 2. Preparing the Keystore and Key Alias

`<signjar>` requires a private key for signing. The private key is stored in a keystore under an alias. The keystore also holds the corresponding certificate so recipients can verify the public key and identity declared in the certificate.

For development or internal testing environments, you can generate a self-signed key pair using the JDK's `keytool`:

```shell
keytool -genkeypair \
  -alias release-key \
  -keyalg RSA \
  -keysize 3072 \
  -sigalg SHA256withRSA \
  -validity 825 \
  -storetype PKCS12 \
  -keystore release-signing.p12 \
  -dname "CN=Example Engineering, OU=Release, O=Example, C=VN"
```

`keytool` will prompt for the keystore password and private key password if needed. Never hardcode real passwords into commands, source code, `build.xml`, committed properties files, or CI logs. The `release-signing.p12` file holds the private key and must be protected as a secret. Do not place it in `src`, `lib`, or any staging directory packaged into the distribution.

Concepts to distinguish:

- **Keystore:** file or repository holding the signer's private keys and certificates.
- **Alias:** entry name identifying the key pair the task will use, e.g., `release-key`.
- **Store password (`storepass`):** password protecting the keystore.
- **Key password (`keypass`):** password protecting the private key entry; may differ from the store password.
- **Certificate:** component holding the public key and subject identity information.
- **Truststore:** store holding certificates or CAs trusted by the verifier. It governs trust decisions, unlike a keystore holding private keys.

A self-signed certificate can be used to test the signing workflow and detect tampered contents. For external user releases, use a certificate issued by a CA or a signing mechanism accepted by your organization and customers. Recipients must have a basis to trust the certificate; otherwise, cryptographic verification may pass while still warning that the signer is untrusted.

## 3. Signing a JAR with `<signjar>`

The `<signjar>` task invokes the JDK's `jarsigner` to sign a JAR. `jar` specifies the source file; `alias` picks the key entry; `keystore` and `storetype` specify where keys live; `storepass` supplies the keystore password. You can specify `signedjar` to write output to a separate file and leave the unsigned JAR intact.

```xml
<project name="signed-application" default="sign">
    <property file="version.properties"/>
    <property name="build.dir" location="build"/>
    <property name="unsigned.jar"
              location="${build.dir}/libs/${app.name}-${app.version}.jar"/>
    <property name="signed.jar"
              location="${build.dir}/signed/${app.name}-${app.version}.jar"/>
    <property name="signing.keystore" location="release-signing.p12"/>
    <property name="signing.alias" value="release-key"/>

    <target name="sign" depends="jar">
        <!-- Load host environment variables as env.* properties. -->
        <property environment="env"/>
        <mkdir dir="${build.dir}/signed"/>

        <signjar jar="${unsigned.jar}"
                 signedjar="${signed.jar}"
                 keystore="${signing.keystore}"
                 storetype="PKCS12"
                 alias="${signing.alias}"
                 storepass="${env.RELEASE_STOREPASS}"
                 keypass="${env.RELEASE_KEYPASS}"
                 digestalg="SHA-256"
                 sigalg="SHA256withRSA"
                 verbose="true"/>
    </target>
</project>
```

In this example, `RELEASE_STOREPASS` and `RELEASE_KEYPASS` must be provided by the build runtime environment or CI secret store. `property environment="env"` imports environment variables into Ant as `${env.VAR_NAME}`. If the key password matches the store password, you can omit `keypass` so `jarsigner` applies default keystore handling.

Common attributes:

| Attribute | Meaning |
|---|---|
| `jar` | Source JAR to sign |
| `signedjar` | Output path for signed JAR; valid only when `jar` is set |
| `alias` | Alias of private key used for signing |
| `keystore` | Path to keystore |
| `storetype` | Keystore type, e.g., `PKCS12` or `JKS` |
| `storepass` | Keystore password |
| `keypass` | Private key password if different from store password |
| `sigfile` | Base name for `.SF` and signature block files |
| `digestalg` | Digest algorithm, e.g., `SHA-256` |
| `sigalg` | Signature algorithm, e.g., `SHA256withRSA` |
| `tsaurl` | URL of the timestamp authority service |
| `verbose` | Displays detailed signing output |
| `strict` | Enables strict checking; available since Ant 1.9.1 |

If `signedjar` or `destDir` is omitted, Ant signs the source file in place. For release builds, writing to a separate output file is easier to manage: you retain the unsigned JAR for comparison or re-signing and put only the signed JAR into the distribution.

### Signing Multiple JARs

A fileset can be used to sign a group of JARs. `destDir` writes signed JARs to a target directory:

```xml
<signjar destDir="build/signed-libs"
         alias="${signing.alias}"
         keystore="${signing.keystore}"
         storetype="PKCS12"
         storepass="${env.RELEASE_STOREPASS}"
         verbose="true">
    <path>
        <fileset dir="build/lib">
            <include name="**/*.jar"/>
            <exclude name="*-sources.jar"/>
            <exclude name="*-javadoc.jar"/>
        </fileset>
    </path>
</signjar>
```

When using `destDir` with nested path/fileset elements, a mapper can determine target filenames. Ensure two distinct source JARs do not map to the same target filename. Exclude incomplete JARs or artifacts outside the release scope from the signing fileset.

### Re-signing and the `lazy` Attribute

By default `lazy="false"`, so if source and destination are the same file, the task performs signing. When `lazy="true"` and source and destination are the same file, Ant signs only if it does not already detect a signature matching the alias/sigfile. This avoids redundant signing in repeated builds, though it does not prove current contents match the intended release.

When using a separate `signedjar`, Ant applies modification-date checks between source and destination files to decide whether re-signing is needed. If the build must always re-sign regardless of destination state, use `force="true"`. Choose `lazy` or `force` according to your build workflow; do not use them as a substitute for verification.

## 4. Signature Timestamping

Certificates have validity periods. A timestamp from a trusted timestamp authority (TSA) records when the signature was created. With a valid timestamp, verifiers can confirm the signature was created while the certificate was still valid, even after the certificate later expires.

Specify a TSA using `tsaurl`:

```xml
<signjar jar="build/libs/application.jar"
         signedjar="build/signed/application.jar"
         alias="${signing.alias}"
         keystore="${signing.keystore}"
         storetype="PKCS12"
         storepass="${env.RELEASE_STOREPASS}"
         tsaurl="https://tsa.example.com/"
         digestalg="SHA-256"
         sigalg="SHA256withRSA"/>
```

The URL here is illustrative; use a TSA endpoint provided by your CA or publishing organization. The build machine must be able to reach the TSA, and the TSA certificate must be verified according to trust policy. Without a timestamp, recipients primarily evaluate the certificate against the current verification time; once the certificate expires, trust verification can be affected.

## 5. Verifying Signatures with `<verifyjar>`

After signing, use `<verifyjar>` to have `jarsigner` verify the JAR. The task validates signatures over archive contents and the certificate chain; it does not merely check whether `.SF` or `.RSA` files exist in `META-INF`.

```xml
<target name="verify-signed-jar" depends="sign">
    <verifyjar jar="${signed.jar}"
               alias="${signing.alias}"
               keystore="${signing.keystore}"
               certificates="true"
               verbose="true"/>
</target>
```

`alias` is a required attribute of the task. `certificates="true"` displays certificate details; `verbose="true"` prints per-entry verification details. You can enable `strict="true"` to enforce strict verification mode (available since Ant 1.9.1):

```xml
<verifyjar jar="${signed.jar}"
           alias="${signing.alias}"
           keystore="${signing.keystore}"
           certificates="true"
           verbose="true"
           strict="true"/>
```

If verification fails, Ant throws a `BuildException` and the target halts unless handled otherwise. Place `verifyjar` before ZIP packaging or artifact upload targets: a JAR failing verification will not advance into the release bundle.

### Checking from the Command Line

You can run JDK `jarsigner` directly to inspect output independently of Ant:

```shell
jarsigner -verify -verbose -certs build/signed/application.jar
```

This checks every entry and prints the certificate chain. In an Ant workflow, `<verifyjar>` integrates the same verification step into the build dependency graph so signature errors fail the release target.

`verifyjar` accepts an optional `storepass` attribute, but Ant documentation notes that `jarsigner` does not read passwords from stdin in verify mode; the password must be passed on the command line and can be visible to other users on the same host. Supply it only when genuinely necessary and assess secret exposure risks. In many cases, signature verification only requires the public certificate embedded in the JAR and proper truststore configuration, without needing private key passwords.

## 6. Valid Signatures vs. Trusted Certificates

Verification results must be interpreted across two separate questions:

1. **Integrity:** do the signed contents still match the digests and digital signature?
2. **Identity and trust:** who does the certificate belong to, does the certificate chain lead to a CA trusted by the recipient, and is the certificate valid under time/policy constraints?

A self-signed JAR can pass cryptographic integrity checks while still emitting warnings that the certificate is self-signed or untrusted. That does not mean contents were altered; it means the recipient lacks an independent trust anchor linking the public key to the publisher's identity.

For internal applications, an organization can distribute an internal certificate or CA over a trusted channel and configure truststores on verifying machines. For public products, use certificates and release practices accepted by customers or target platforms. Do not treat an error-free `verifyjar` run as a replacement for organizational certificate and trust management policies.

Common warnings include:

- Self-signed certificate or certificate chain not anchored to a trusted CA.
- Expired certificate or certificate not yet valid.
- Missing trusted timestamp proving the signature was created during the certificate's validity window.
- Weak signature or digest algorithms disabled by the JDK.
- Some entries unsigned or altered after signing.

`strict="true"` enforces stricter checks and can turn certain warnings into build failures. Configure a proper certificate chain and timestamp before enabling strict mode in a release pipeline. With self-signed certificates in exercises, observe the warnings and configure trust separately rather than assuming it represents a publicly trusted release.

## 7. Integrating Signing and Verification into the Release Target

A release target should build the JAR, sign it, verify it, and only then package the distribution. Example:

```xml
<project name="release-build" default="release">
    <property file="version.properties"/>
    <property environment="env"/>

    <property name="build.dir" location="build"/>
    <property name="dist.dir" location="build/distribution"/>
    <property name="unsigned.jar"
              location="${build.dir}/libs/${app.name}-${app.version}.jar"/>
    <property name="signed.dir" location="${build.dir}/signed"/>
    <property name="signed.jar"
              location="${signed.dir}/${app.name}-${app.version}.jar"/>
    <property name="signing.keystore" location="release-signing.p12"/>
    <property name="signing.alias" value="release-key"/>

    <target name="sign" depends="jar">
        <mkdir dir="${signed.dir}"/>
        <signjar jar="${unsigned.jar}"
                 signedjar="${signed.jar}"
                 keystore="${signing.keystore}"
                 storetype="PKCS12"
                 alias="${signing.alias}"
                 storepass="${env.RELEASE_STOREPASS}"
                 keypass="${env.RELEASE_KEYPASS}"
                 digestalg="SHA-256"
                 sigalg="SHA256withRSA"
                 verbose="true"/>
    </target>

    <target name="verify" depends="sign">
        <verifyjar jar="${signed.jar}"
                   alias="${signing.alias}"
                   keystore="${signing.keystore}"
                   certificates="true"
                   verbose="true"
                   strict="true"/>
    </target>

    <target name="release" depends="verify">
        <mkdir dir="${dist.dir}"/>
        <zip destfile="${dist.dir}/${app.name}-${app.version}.zip">
            <fileset dir="${build.dir}/distribution-stage">
                <include name="README.md"/>
                <include name="LICENSE"/>
                <include name="RELEASE-NOTES.md"/>
                <include name="config/**"/>
            </fileset>
            <zipfileset file="${signed.jar}"
                        fullpath="${app.name}-${app.version}.jar"/>
        </zip>
    </target>
</project>
```

In this example, `release` depends on `verify`, so Ant builds the ZIP only after signing and verification both succeed. `zipfileset` places the exact signed JAR into the archive. Do not reuse `unsigned.jar` in the distribution and do not run tasks that modify JAR contents after the `verify` step.

If releasing multiple JARs, use a fileset with `<signjar>` and `<verifyjar>`, or iterate over a shared path. Keep the list of signed JARs, verified JARs, and packaged JARs consistent so no unsigned JAR slips into the ZIP.

## 8. Protecting Private Keys and Passwords in CI

A private key is the basis on which recipients verify that an artifact was signed by the key holder. If the private key leaks, others can forge signed artifacts bearing the same identity. Therefore:

- Never commit keystores or passwords to Git.
- Store keystores in restricted secret storage or a signing service.
- Allow only protected release jobs to access the private key.
- Use environment variables or CI secret injection to supply passwords to Ant; never echo them to logs.
- Restrict read permissions on keystore files and clean temporary copies after signing if required by CI.
- Separate public certificates used for verification from private keys used for signing.
- Maintain a plan to rotate, revoke, and replace certificates if a key is compromised or a certificate expires.

Ant's `<signjar>` does not pass `storepass` as a `-storepass` command-line argument; instead it supplies the password when `jarsigner` prompts. Even so, passwords pass through the build process and property expansion; never treat `build.xml` or verbose logs as places to store secrets. For `verifyjar`, if `storepass` is passed, documentation warns it may appear on the command line and be observable by other users on the same host. Avoid passing passwords during verification and avoid running release signing on shared, unprotected hosts.

## 9. Common Errors

1. **Alias not found.** Check that the alias exists in the keystore and holds a private key entry, not merely a trusted certificate entry.
2. **Wrong keystore or key password.** Distinguish `storepass` and `keypass`; if they differ, pass each value accurately.
3. **Keystore not found.** Use the exact path, check Ant's working directory, and check file read permissions.
4. **`jarsigner` not found.** Ant uses the executable from the JDK running Ant by default. Check `JAVA_HOME`, `PATH`, and JDK version; specify `executable` if a specific binary is needed.
5. **Signed JAR reports digest mismatch on verify.** The archive may have been modified after signing, corrupted in transit, or altered by a packaging tool. Rebuild the JAR from sources and re-sign.
6. **Self-signed certificate warning.** Check the certificate and truststore. The signature may be cryptographically valid while the signer is not yet trusted by the verifier.
7. **Strict verification fails on warnings.** Read the full `jarsigner` output and address the certificate chain, timestamp, or algorithm per policy. Do not disable strict mode just to turn the build green without understanding the warning.
8. **JAR becomes invalid after signing.** Move manifest edits, recompression, or content updates before the `signjar` task; then run `verifyjar` on the exact file to be released.
9. **Wrong JARs signed in a directory.** Narrow the fileset with includes/excludes and use `signedjar` or `destDir` to separate inputs from outputs.
10. **Timestamp authority unreachable.** Check the TSA URL, network, proxy, and TSA certificate. If release policy mandates timestamping, treat TSA failures as release failures.

## 10. Practical Workflow

1. Create or obtain a keystore holding the signer's certificate and private key.
2. Verify the alias, keystore type, and access permissions before running the release build.
3. Compile and package the complete JAR, including the manifest and all resources.
4. Use `<signjar>` to sign the JAR; write output to a separate path if retaining the unsigned copy.
5. Use `<verifyjar>` to verify the exact output file to be released.
6. Check certificates, timestamps, and warnings against recipient trust policy.
7. Only after verification succeeds, place the signed JAR into the ZIP, repository, or distribution system.
8. Protect the private key and retain release metadata sufficient to trace the certificate, alias, version, and build.

## References

- [Apache Ant Manual — SignJar Task](https://ant.apache.org/manual/Tasks/signjar.html): parameters for JAR signing, keystore, alias, timestamping, and signing multiple files.
- [Apache Ant Manual — VerifyJar Task](https://ant.apache.org/manual/Tasks/verifyjar.html): parameters for JAR verification, certificates, strict mode, and password considerations.
- [Oracle JDK — jarsigner Tool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jarsigner.html): how to sign and verify JARs from the command line.
- [Oracle JDK — keytool Tool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html): creating and managing key pairs, certificates, and keystores.
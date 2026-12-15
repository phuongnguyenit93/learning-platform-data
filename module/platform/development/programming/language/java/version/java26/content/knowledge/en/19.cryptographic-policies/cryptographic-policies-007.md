# Handling Passwords Safely with keytool and jarsigner

`keytool` and `jarsigner` need to read keystores or private keys to create, manage, and verify digital signatures. Passwords passed improperly can be recorded in shell history, process lists, CI logs, or configuration files. Therefore, you must choose an appropriate password source: interactive prompt entry for manual operations, environment variables or secret files with restricted permissions in automation, or a protected authentication path when working with hardware tokens.

JDK 26 supports the password option forms **-storepass:env**, **-storepass:file**, **-keypass:env**, and **-keypass:file**. The part after the colon is the environment variable name or file path, not the password value itself. This syntax avoids placing passwords directly in command-line arguments. However, environment variables and files still hold secrets; they must be provisioned, read-restricted, and revoked properly.

This lesson focuses on the two current tools in JDK 26, how to distinguish keystore passwords from private key passwords, signing and verifying JARs, and avoiding secret exposure on personal machines and in CI/CD pipelines.

`keytool` and `jarsigner` are standard command-line tools bundled with the JDK, not preview or incubator APIs. Password source options are documented in the JDK 26 tool reference; `--enable-preview` is not needed.

## 1. Distinguishing Store Password and Key Password

A keystore can contain multiple entry types. The two most common types are trusted certificate entries and key entries. A key entry may contain a private key with a certificate chain or a secret key.

| Password | Option Name | Role |
|---|---|---|
| Keystore password | **-storepass** | Opens the keystore and verifies integrity of keystore contents per format/provider |
| Private key password | **-keypass** | Unlocks the private key or secret key in the entry specified by alias |
| Source keystore password | **-srcstorepass** | Opens the source keystore when importing |
| Destination keystore password | **-deststorepass** | Protects the destination keystore when importing |
| Source key password | **-srckeypass** | Unlocks the private/secret key in the source entry |
| Destination key password | **-destkeypass** | Protects the key entry created in the destination keystore |

These two passwords can differ depending on keystore format and provider. Do not assume **-storepass** always unlocks the private key or **-keypass** can always substitute for **-storepass**.

JDK 26 defaults to the `PKCS12` keystore type. `PKCS12` is widely supported and suitable for cross-tool exchange. However, some third-party tools require the store password and key password in PKCS12 to be identical. When cross-tool compatibility is needed, check the target system's requirements and use the same value if required.

If the keystore resides on an HSM or PKCS#11 token, **-storepass** may be the token PIN. For devices with a protected authentication path such as a PIN pad or biometric authentication, use the **-protected** mechanism per provider guidance rather than passing a PIN as a regular password.

## 2. Why Not Pass Passwords Directly on the Command Line?

The following pattern is unsafe for shared environments:

~~~sh
keytool -list -keystore release.p12 -storepass MySecretPassword
~~~

The password value may appear in:

- Shell history or script files.
- Process argument lists observable by other users.
- CI/CD logs, wrapper scripts, or monitoring tools.
- Error reports and saved terminal transcripts.
- Build configurations, Dockerfiles, YAML files, or source repositories.

JDK 26 documentation recommends not putting passwords directly on the command line or in scripts, except for testing or suitably protected systems.

Do not use these patterns in release pipelines:

~~~sh
# Do not do this: literal password appears in command.
jarsigner -storepass Secret123 -keypass Secret123 app.jar release

# Do not do this: writing password into a committed script.
SIGNING_PASSWORD=Secret123
~~~

Masking logs with asterisks does not resolve the fact that the secret passed through process arguments or script files. Choose a mechanism that supplies the secret before the process runs.

## 3. Three Ways to Supply Passwords

### 3.1. Interactive Prompt — Suitable for Manual Operations

If password options are omitted, the tools can prompt interactively. Example creating a keystore:

~~~sh
keytool -genkeypair \
  -alias release \
  -keyalg RSA \
  -keysize 3072 \
  -storetype PKCS12 \
  -keystore release.p12
~~~

`keytool` prompts for the store password. For the key password, `keytool` first attempts to use the store password to access the key entry; if that fails, it prompts for the private key password.

Signing a JAR interactively:

~~~sh
jarsigner \
  -keystore release.p12 \
  -storetype PKCS12 \
  -signedjar app-signed.jar \
  app.jar \
  release
~~~

`jarsigner` prompts for the store password. If the private key password differs from the store password, the tool also prompts for the key password.

Advantages:

- The password is not on the command line.
- No need to store secrets inside scripts.
- Fits manual administrative tasks or operator-approved release steps.

Limitations:

- Unsuitable for fully unattended CI/CD jobs.
- Prompts can hang if a job runs in a non-terminal environment.
- Passwords should not be transferred via copy/paste from documents or tickets.

### 3.2. Reading Passwords from Environment Variables

Syntax in JDK 26:

~~~sh
-storepass:env ENV_VAR_NAME
-keypass:env ENV_VAR_NAME
~~~

Example signing a JAR when a CI runner has retrieved secrets from a secret store and injected them into the process environment:

~~~sh
jarsigner \
  -keystore release.p12 \
  -storetype PKCS12 \
  -storepass:env SIGNING_STOREPASS \
  -keypass:env SIGNING_KEYPASS \
  -signedjar app-signed.jar \
  app.jar \
  release
~~~

The **SIGNING_STOREPASS** argument is the environment variable name. The actual password is read from that variable when the tool runs; the password value does not appear on the command line.

The same approach works with `keytool`:

~~~sh
keytool -list \
  -keystore release.p12 \
  -storetype PKCS12 \
  -storepass:env SIGNING_STOREPASS
~~~

Notes when using environment variables:

- Have the CI secret manager or secret-provisioning system inject values into the job environment; never hard-code real values in YAML, scripts, or repositories.
- Supply secrets only to the signing job, not to the entire pipeline.
- Avoid enabling full environment dumps in diagnostic logs.
- Do not use environment variables as long-term secret storage. Child processes can inherit variables; users with sufficient privileges on the runner host can read process environments.
- Clear or end the secret scope once the job finishes; do not persist variables at machine or shared-account level unnecessarily.

### 3.3. Reading Passwords from Files

Syntax:

~~~sh
-storepass:file /path/to/secret/storepass.txt
-keypass:file /path/to/secret/keypass.txt
~~~

Example on Linux or in container environments with secret mounts:

~~~sh
jarsigner \
  -keystore release.p12 \
  -storetype PKCS12 \
  -storepass:file /run/secrets/signing-storepass \
  -keypass:file /run/secrets/signing-keypass \
  -signedjar app-signed.jar \
  app.jar \
  release
~~~

On Windows PowerShell, you can run a single-line command:

~~~powershell
jarsigner -keystore release.p12 -storetype PKCS12 -storepass:file C:\secure\signing-storepass.txt -keypass:file C:\secure\signing-keypass.txt -signedjar app-signed.jar app.jar release
~~~

The file path appears on the command line, but the password content does not. Protect the file using OS access controls:

- Linux: restrict ownership and read permissions, e.g., readable only by owner.
- Windows: use ACLs granting access only to the service account or required operator.
- CI/CD: prefer secret mounts or temporary files created from a secret store rather than static files in the workspace.
- Never put secret files in Git, build artifacts, Docker images, unencrypted backups, or log directories.
- Delete temporary files after the job finishes per platform policy; deleting files does not replace restricted permissions and encrypted storage.

### 3.4. Comparing Supply Mechanisms

| Method | Where Does the Secret Appear? | Best Suited For |
|---|---|---|
| Interactive prompt | Process memory/input stream | Manual administration |
| **:env** | Process environment, inheritable by child processes | CI runners with secret injection |
| **:file** | Read-restricted file | Secret mounts or protected temporary files |
| Literal on command line | Process arguments, history, potentially saved in logs | Isolated testing only; avoid in operations |
| Protected authentication path | Hardware device or protected authentication mechanism | HSM/tokens with PIN pads or hardware authentication |

No method is automatically secure simply because the option name contains `env` or `file`. Protection depends on how the OS, runner, and secret store manage that secret source.

## 4. Creating a Keystore with keytool Without Exposing Passwords

Example creating an initial key pair and self-signed certificate:

~~~sh
keytool -genkeypair \
  -alias release \
  -keyalg RSA \
  -keysize 3072 \
  -storetype PKCS12 \
  -keystore release.p12
~~~

`keytool` prompts for passwords. When **-keypass** is omitted, the tool attempts to use the store password to protect the key entry; if a different password is needed, it prompts further.

If an automated environment requires pre-provisioned secrets:

~~~sh
keytool -genkeypair \
  -alias release \
  -keyalg RSA \
  -keysize 3072 \
  -storetype PKCS12 \
  -keystore release.p12 \
  -storepass:env SIGNING_STOREPASS \
  -keypass:env SIGNING_KEYPASS
~~~

If the PKCS12 provider or target tool requires the store password and key password to match, supply the same secret to both variables. Do not assume all keystore types share the same rule.

In JDK 26, the default RSA key size when generating a key pair is 3072 bits. You can specify **-keysize 3072** explicitly so the command states its intent; for long-lived workflows, still verify organizational algorithm policies and compatibility requirements.

The minimum password length accepted by `keytool` for literal password options is not a strength recommendation. Use a random secret with sufficient entropy generated by a secret manager—do not use project names, aliases, usernames, or passwords reused from other systems.

## 5. Inspecting Keystores and Aliases

To list entries and verify keystore integrity, supply the store password via prompt or secret source:

~~~sh
keytool -list -v \
  -keystore release.p12 \
  -storetype PKCS12 \
  -storepass:env SIGNING_STOREPASS
~~~

This command checks aliases, entry types, certificate chains, and certificate details. Do not print private keys to the screen or export private keys just to verify an alias.

If you view keystore information without supplying a password, `keytool` can display entries but cannot verify integrity of the keystore contents and will emit a warning. Therefore, in release checks, provide the password properly to verify integrity.

Common `keytool` commands:

| Need | Command | Passwords Needed |
|---|---|---|
| Generate key pair | **-genkeypair** | Store password; key password if different |
| Create CSR | **-certreq** | Store password, and key password if different |
| Import certificate reply | **-importcert** | Store password; key password if updating a key entry |
| List keystore | **-list** | Store password to verify integrity |
| Import another keystore | **-importkeystore** | Source/destination store and key passwords per entry |
| Change store password | **-storepasswd** | Current store password and new password |
| Change key entry password | **-keypasswd** | Current key password and new password, subject to keystore type/provider support |

With `importkeystore`, the **-srcstorepass**, **-deststorepass**, **-srckeypass**, and **-destkeypass** options also support **:env** and **:file** modifiers. Check the destination keystore's rules: some tools require PKCS12 `storepass` and `keypass` to be identical.

## 6. Changing Keystore and Key Entry Passwords

Changing passwords is a dedicated administrative operation. Do not put the new password in **-new** as a literal inside scripts. For manual operations, let the tool prompt for values:

~~~sh
keytool -storepasswd \
  -keystore release.p12 \
  -storetype PKCS12
~~~

The tool asks for the current store password and the new password. If you want an automated secret source for the current password, **-storepass:env** or **-storepass:file** can be used following general syntax. However, do not assume every new-password option like **-new** supports **:env** or **:file** modifiers; check the exact command reference for the running JDK.

Changing a key entry's password with **-keypasswd** depends on keystore type and provider. Some formats restrict per-key-entry passwords. Before modifying a release keystore, take a secure backup, test on a copy, and re-verify with both `keytool` and `jarsigner`.

Safe password-change workflow:

1. Verify the keystore, alias, and actual format.
2. Confirm a protected, restorable backup exists.
3. Use interactive prompts or an approved secret management workflow to enter the new password.
4. Re-check with **keytool -list** using the new store password.
5. Check the private key entry and run a test signature on a test JAR.
6. Update the secret in the secret manager and revoke the old one per process.
7. Remove temporary files or old secrets from runners per retention policy.

Do not change a keystore password shared across multiple pipelines without updating secrets in sync. Doing so can cause release jobs to fail or prevent new builds from accessing the private key.

## 7. Signing JARs with jarsigner

`jarsigner` uses a private key in the keystore to sign JAR entries. Signatures detect content tampering and verify authenticity via the certificate's public key. Digital signatures do not encrypt JAR contents and do not conceal source code or internal resources.

Interactive signing:

~~~sh
jarsigner \
  -keystore release.p12 \
  -storetype PKCS12 \
  -signedjar app-signed.jar \
  app.jar \
  release
~~~

`jarsigner` prompts for the store password. If the private key password differs from the store password, the tool prompts additionally for the key password.

Signing in CI with secrets injected via environment variables:

~~~sh
jarsigner \
  -keystore release.p12 \
  -storetype PKCS12 \
  -storepass:env SIGNING_STOREPASS \
  -keypass:env SIGNING_KEYPASS \
  -signedjar app-signed.jar \
  app.jar \
  release
~~~

Using secret files:

~~~sh
jarsigner \
  -keystore release.p12 \
  -storetype PKCS12 \
  -storepass:file /run/secrets/signing-storepass \
  -keypass:file /run/secrets/signing-keypass \
  -signedjar app-signed.jar \
  app.jar \
  release
~~~

Specify **-signedjar** to produce a separate output file and keep the input artifact intact. If **-signedjar** is omitted, `jarsigner` overwrites the original JAR with the signed version.

### 7.1. Passwords Do Not Replace Signing Key Management

Anyone with the store password and key password can use the private key to sign. Therefore, only the release job should have access to signing secrets.

Core principles:

- Never store keystores containing private keys in repositories.
- Never bundle keystores into application JARs or runtime Docker images.
- Separate production signing keys from test and staging keys.
- Use clear aliases and maintain complete certificate chains.
- Restrict read permissions on keystore files and secrets.
- Prefer HSMs or centralized signing services when the organization requires strict key control.
- Maintain procedures to rotate, revoke, and replace certificates if a key is compromised.

When using a code-signing certificate, confirm it has the appropriate usage purpose and is trusted by recipients. Do not use self-signed certificates for public releases merely because `jarsigner` succeeds in generating a signature.

### 7.2. Using Timestamps When Signing

You can request a TSA to timestamp the signature:

~~~sh
jarsigner \
  -keystore release.p12 \
  -storetype PKCS12 \
  -storepass:env SIGNING_STOREPASS \
  -keypass:env SIGNING_KEYPASS \
  -tsa https://tsa.example.org \
  -signedjar app-signed.jar \
  app.jar \
  release
~~~

Replace the illustrative URL with a TSA service trusted and authorized by your organization. A timestamp lets verifiers confirm the signature was created while the signing certificate was still valid, provided the timestamp token and TSA certificate chain are valid.

A timestamp does not make a weak signature secure, does not cure a certificate revoked before signing time, and does not replace protecting the private key.

## 8. Verifying Signed JARs

Signature verification does not require the private key password or the passwords used to sign:

~~~sh
jarsigner -verify -strict -verbose -certs app-signed.jar
~~~

- **-verify** requests signature and integrity checking.
- **-strict** treats severe warnings as errors.
- **-verbose** displays progress and entries.
- **-certs** displays signer certificate details.

Do not pass **-storepass** or **-keypass** when only verifying signatures. Those passwords relate to signing operations; verification uses the public key/certificate in the signature block.

Read all warnings carefully. A successful cryptographic signature verification result does not automatically prove the signer certificate belongs to the expected organization. Check:

- Signer identity and certificate fingerprint.
- Certificate chain and trust anchor.
- Certificate validity period and timestamp.
- `KeyUsage`/`ExtendedKeyUsage` suitability for code signing.
- Whether algorithms are disabled or marked legacy.
- Whether the JAR has unsigned entries or entries added after signing.

JDK 26 uses security properties such as **jdk.jar.disabledAlgorithms** and **jdk.security.legacyAlgorithms** to evaluate signing algorithms. Disabled algorithms can cause a JAR to be treated as unsigned; legacy algorithms emit warnings. Do not weaken security policies just to accept an old signature.

## 9. Using keytool and jarsigner with PKCS#11/HSM

If private keys reside in an HSM or smart card, the signing application can use key handles exposed by the provider instead of exporting private keys to files. With `SunPKCS11` configured, `keytool` and `jarsigner` can access the token via:

~~~sh
keytool -keystore NONE -storetype PKCS11 -list
~~~

To sign a JAR with the token:

~~~sh
jarsigner \
  -keystore NONE \
  -storetype PKCS11 \
  -signedjar app-signed.jar \
  app.jar \
  release
~~~

If the token requires a protected authentication path, use the **-protected** option per tool syntax and device configuration. In this case, do not provide password options; the PIN is entered via the protected authentication device.

Do not confuse **-keystore NONE** with an empty keystore. It signals the `KeyStore` API that data resides in a token/provider that does not use a file stream. The PKCS#11 provider, native library, token slot, and alias must be configured properly before invoking the tools.

An HSM reduces the risk of private key export, but does not by itself protect the PIN or authorization to invoke signing operations. Restrict service accounts, key object permissions, audit logs, and signing approval workflows.

## 10. Passwords in CI/CD and Build Environments

A JAR signing pipeline should cleanly separate three categories of data:

- The input artifact to be signed.
- The keystore or HSM connection holding the private key.
- Secrets used to unlock the keystore/private key or authenticate to the token.

Never package the last two into the published artifact.

Recommended workflow:

~~~text
Build JAR
   |
   v
Resolve release signing identity
   |
   v
Inject short-lived secret into signing job
   |
   v
keytool/jarsigner reads secret from env or file
   |
   v
Sign JAR and create timestamp
   |
   v
Verify signature with strict mode
   |
   v
Publish signed artifact
   |
   v
Expire secret and clean temporary files
~~~

Checklist for CI:

- Grant secrets only to the signing job, never to compile/test jobs that do not need signing privileges.
- Use protected branches, environment approvals, or platform release policies.
- Never print commands containing secret values to logs.
- Never enable shell tracing or environment debugging in jobs holding secrets.
- Never save secrets into caches, artifacts, long-lived workspaces, or report files.
- Use read-restricted secret files or job-scoped environment variables.
- Verify the signature immediately after signing.
- Publish only verified artifacts.
- Revoke or rotate secrets if a runner is compromised or logs may have exposed secrets.

Do not use **ARG** or **ENV** directives in a Dockerfile to bake signing passwords into images. Do not place production keystores into build images or runtime images. If signing inside a container, mount temporary secrets from a secret management system and restrict container user privileges.

## 11. Common Errors When Passing Passwords

| Symptom | Common Cause | Resolution |
|---|---|---|
| Password appears in CI logs | Secret passed as a literal or command echoed | Use **:env**/**:file**, disable tracing, and never print values |
| **-storepass:env** reports password not found | Variable name does not exist in process environment | Check variable name and secret injection scope without printing the value |
| **-storepass:file** cannot be read | Wrong path or tool user lacks read permission | Check mount and ACL/file permissions |
| Keystore opens but signing fails | Store password is right but key password is wrong or alias lacks private key | Check alias and supply the correct key password |
| `keytool` asks for key password despite entering store password | Key entry uses a different password or provider does not unlock key with store password | Supply separate key password or check provider/keystore type |
| `jarsigner` signs successfully but verify reports warnings | Issue with certificate chain, timestamp, usage, or algorithm | Read warnings, inspect trust chain and policy |
| **-verify** fails because password was passed | Confused signing passwords with verification step | Omit **-storepass**/**-keypass** from verify commands |
| PKCS12 rejects separate key password | Provider or target tool requires `storepass` and `keypass` to match | Check compatibility and align passwords if needed |
| CI job hangs at prompt | Password omitted in a non-terminal job | Supply secret via env/file or use protected authentication path |
| `importkeystore` fails on source alias | Source key password differs from source store password | Provide separate **-srckeypass** properly |
| Password-change command leaks new secret | New password placed directly in **-new** or script | Use interactive prompt; verify exact JDK options before automating |

## 12. Complete Practical Workflow

A secure workflow for internal releases can be implemented in the following steps.

### Step 1: Create the Keystore in a Controlled Environment

Use interactive prompts or a secret manager. Specify format and alias explicitly:

~~~sh
keytool -genkeypair \
  -alias release \
  -keyalg RSA \
  -keysize 3072 \
  -storetype PKCS12 \
  -keystore release.p12
~~~

Do not create production keystores inside source directories or pass passwords in the command.

### Step 2: Inspect Alias and Certificate

~~~sh
keytool -list -v \
  -keystore release.p12 \
  -storetype PKCS12 \
  -storepass:env SIGNING_STOREPASS
~~~

Confirm the alias is a key entry, the certificate chain is correct, and the certificate is valid. Record the certificate fingerprint per release procedures so recipients can verify it via a trusted channel.

### Step 3: Sign Artifact with Job-Scoped Secrets

~~~sh
jarsigner \
  -keystore release.p12 \
  -storetype PKCS12 \
  -storepass:env SIGNING_STOREPASS \
  -keypass:env SIGNING_KEYPASS \
  -tsa https://tsa.example.org \
  -signedjar app-signed.jar \
  app.jar \
  release
~~~

Use a real, approved TSA URL. Prevent unrelated jobs from accessing environment variables or secret files.

### Step 4: Verify in Strict Mode

~~~sh
jarsigner -verify -strict -verbose -certs app-signed.jar
~~~

Read warnings about unsigned entries, certificates, timestamps, and algorithms. Do not stop at checking for the `jar verified` string; verify signer identity according to trust policy.

### Step 5: Publish and Revoke Temporary Secrets

Publish `app-signed.jar` only after checks pass. Revoke temporary secrets, clean up secret files, and retain audit records free of passwords or private keys.

## 13. Password Protection Checklist

- [ ] Distinguished store password from private key password.
- [ ] Used PKCS12 by default unless specific compatibility or provider rules require otherwise.
- [ ] Preferred interactive prompts for manual operations.
- [ ] Used **-storepass:env** or **-storepass:file** when automation requires non-interactive secrets.
- [ ] Used **-keypass:env** or **-keypass:file** when the private key has a distinct password.
- [ ] Never placed literal passwords in command lines, shell history, or scripts.
- [ ] Never placed secrets in Git, Docker images, build artifacts, or logs.
- [ ] Restricted read access to environment/file secrets per job and service account.
- [ ] Verified `storepass`/`keypass` rules for the PKCS12 provider and target tools.
- [ ] When running `importkeystore`, distinguished source, destination, and key entry passwords.
- [ ] When changing passwords, used prompts and tested recovery on a keystore backup first.
- [ ] Used HSM/protected authentication paths when hardware key protection is required by the organization.
- [ ] Never passed passwords when only running **jarsigner -verify**.
- [ ] Verified JARs with **-strict -verbose -certs** and read all warnings.
- [ ] Checked certificate chain, fingerprint, timestamp, and signing algorithms.
- [ ] Published artifacts only after signatures were verified.
- [ ] Maintained procedures to rotate/revoke secrets and certificates upon suspected exposure.

## 14. References

- [Java SE 26 — keytool Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/keytool.html): syntax for **-storepass**, **-keypass**, **:env**/**:file** modifiers, prompts, PKCS12, `importkeystore`, and password warnings.
- [Java SE 26 — jarsigner Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jarsigner.html): JAR signing/verification, **-storepass[:env|:file]**, **-keypass[:env|:file]**, timestamping, and strict verification.
- [Java SE 26 — KeyStore API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/KeyStore.html): keystore model, entries, and load/store operations.
- [Java SE 26 — JAR File Specification](https://docs.oracle.com/en/java/javase/26/docs/specs/jar/jar.html): manifest and signature structure in JARs.
- [Java SE 26 — Security Developer's Guide](https://docs.oracle.com/en/java/javase/26/security/): key management, providers, and JDK security policies.

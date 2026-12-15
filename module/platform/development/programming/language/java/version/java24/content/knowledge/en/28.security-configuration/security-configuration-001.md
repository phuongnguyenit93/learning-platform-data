# Sharing java.security Configuration Using the include Directive

> **Chapter:** JDK 24 Security Configuration · **Module:** `JAVA_VERSION_JAVA24` · **Updated:** 2026-11-29.  
> This lesson covers **the `include` directive in JDK security properties files**, supported starting in **Java 24 (JDK-8319332)** and still present in JDK 25–27. The focus is on how to share configuration across multiple JDK distributions, manage environment-specific profiles, understand override rules, verify effective settings, and prevent centralized configuration from becoming a vector that weakens security. This is the currently active mechanism, **not a guide for the obsolete `java.policy`/Security Manager**.

## 1. What problem does the new mechanism in Java 24 solve?

Each JDK installation typically has a primary security configuration file:

```text
$JAVA_HOME/conf/security/java.security
```

This file defines many **Java security properties**: the order of security providers, restricted TLS/certificate algorithms, default key/trust manager configurations, parts of the `SecureRandom` mechanism, and other cryptographic policies. In many enterprises, updating the **same security requirement** across dozens of JDK installations, multiple images/containers, and multiple environments easily leads to configuration drift.

Starting in JDK 24, **a security properties file can insert the contents of another file right at the `include` line**. This feature is documented in the release notes under **JDK-8319332 — Support for Including Security Properties Files**, not as a standalone Java language feature or JEP.

```properties
# The java.security file or an additional security properties file:
include /opt/org-java-security/profiles/baseline.security
```

This is equivalent to writing **all properties** from `baseline.security` directly at the **exact position where the `include` line appears**. An included file can in turn include additional files, provided no cycle is created.

```mermaid
flowchart LR
    A["JDK A: java.security"] --> C["Include shared configuration"]
    B["JDK B: java.security"] --> C
    C --> D["baseline.security"]
    C --> E["profile-prod.security"]
    C --> F["profile-dev.security"]
    D --> G["Effective security properties map"]
    E --> G
    F --> G
```

The **main value** is reusing **configuration**, not turning `java.security` into a secrets store, creating a sandbox, or automatically synchronizing file contents without restarting.

Sources: [Oracle JDK 24 Release Notes — JDK-8319332](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [Oracle Security Developer's Guide JDK 27 — The Security Properties File](https://docs.oracle.com/en/java/javase/27/security/security-properties-file.html).

## 2. Distinguishing three commonly confused configuration types

| Type | Example | Purpose | Relation to `include` |
| --- | --- | --- | --- |
| **Security property** | `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, `security.provider.1` | Controls parts of JCA, JSSE, PKIX, etc. | **Yes** — loaded via `java.security` and included files |
| **System property** | `java.home`, `java.security.properties`, `securityProfile`, `javax.net.ssl.trustStore` | JVM/application parameters, usually set with `-D` | Some are used for **variable substitution in include paths**; they do not automatically become security properties |
| **Java launcher/VM option** | `--enable-native-access`, `-Xmx`, `--enable-preview` | Controls JVM execution behavior | **No** — cannot be configured arbitrarily inside `java.security` |
| **Legacy Security Manager policy** | `java.policy`, `FilePermission`/`Policy` grants | Former sandbox based on `SecurityManager` | **No** — Security Manager is permanently disabled starting in JDK 24 |

A property set in a security file is not automatically accessible via `System.getProperty`:

```java
import java.security.Security;

String tlsDisabled = Security.getProperty("jdk.tls.disabledAlgorithms");
String home = System.getProperty("java.home");
```

Conversely, `-DsecurityProfile=prod` is a **system property** supplied by the deployer, used to expand placeholders in an `include` line. It is not a JVM permission or a new algorithm.

### 2.1. A directive, not a property named `include`

Starting in JDK 24:

```properties
# CORRECT: standalone directive line
include /opt/org-java-security/baseline.security

# INCORRECT: do not treat include as an application property
include=someValue
```

The name **`include` is reserved** for the file inclusion syntax. Calling `Security.getProperty("include")` or `Security.setProperty("include", "...")` throws **`IllegalArgumentException`** starting in JDK 24.

If software previously stored a security property named `include`, it must be **renamed** before upgrading; this is a real compatibility change, not a stylistic recommendation. Other application properties such as `demo.security.profile` can still be used to test the parser, but **are not automatically interpreted by the JDK as security policy**.

Sources: [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [Inside Java — Security Properties Files Inclusion](https://inside.java/2024/12/10/quality-heads-up/).

## 3. Include syntax and valid locations

Basic syntax:

```text
include <file-path>
```

The path must point to a **readable file on the filesystem**. It can be placed in:

- The **master file** `$JAVA_HOME/conf/security/java.security` of a JDK.
- An **additional** security properties file passed via **`-Djava.security.properties`**.
- A security properties file **that has already been included**, to build multi-level chains.

Examples:

```properties
# Linux/macOS
include /opt/org-java-security/baseline.security

# File located next to the file containing this directive
include local-overrides.security

# File located in a subdirectory relative to the file containing the directive
include profiles/profile-prod.security

# Placeholder is a JVM system property
include ${java.home}${/}conf${/}security${/}extra.security
```

**Note:** In the official documentation examples, `${/}` is a special notation equivalent to `${file.separator}`. It allows writing OS-independent paths. `${java.home}` is a **system property** pointing to the active JDK runtime; it is not the shell environment variable of the same name.

### 3.1. Where are relative paths resolved from?

A line such as:

```properties
include profiles/site.security
```

is resolved relative to the **directory containing the exact file that has that `include` line**, **not the application's current working directory**, and not implicitly relative to `$JAVA_HOME`.

Suppose:

```text
/opt/jdk-security-demo/
    entry.security
    profiles/
        profile-prod.security
        common.security
```

If `entry.security` contains `include profiles/profile-prod.security`, the JVM looks for the file:

```text
/opt/jdk-security-demo/profiles/profile-prod.security
```

If `profile-prod.security` contains `include common.security`, the next file is looked up at:

```text
/opt/jdk-security-demo/profiles/common.security
```

Loading a file at the second level **does not reset relative path resolution back to the root file**. This is important when building shared configuration bundles.

**Important exception:** If the file containing `include` is read from a **URL stream** (for example, an additional security properties file fetched via `https://...`), **relative includes must not be used** in that file. For deterministic and secure behavior, prefer **local files from a trusted source**.

### 3.2. Windows and paths containing backslashes

Windows syntaxes supported by Oracle documentation:

```properties
# Write double backslashes:
include C:\\Java\\jdk-27\\conf\\security\\extra.security

# Or regular forward slashes (easier to read and fewer escaping issues):
include C:/Program Files/Java/jdk-27/conf/security/extra.security

# UNC file path (requires trust and access permission controls):
include \\\\ServerName\\Share\\profile.security
```

For Linux/macOS, use forward slash `/`. **Do not** use `include file:///...` or `include https://...`: **URL paths are not accepted** in the `include` directive itself, even though `java.security.properties` is a system option that has URL syntax in its own documentation.

Avoid relying on files located on unhardened SMB/NFS shares: a network issue or permission change can prevent the application from starting or initializing the security subsystem.

Sources: [Oracle JDK 24 — Including a Security Properties File](https://docs.oracle.com/en/java/javase/24/security/security-properties-file.html), [Oracle JDK 27 — Including a Security Properties File](https://docs.oracle.com/en/java/javase/27/security/security-properties-file.html).

## 4. Declaration order determines the final value

**Includes are processed as soon as the parser encounters that line**, as if the file contents were inserted inline at that spot. If the **same property name appears multiple times**, the definition processed **later** overrides the earlier definition.

### 4.1. Example: “before include — inside include — after include”

`entry.security`:

```properties
demo.security.order=from-entry-before
demo.security.final=from-entry-before

include profiles/team.security

demo.security.final=from-entry-after
```

`profiles/team.security`:

```properties
demo.security.order=from-included-file
demo.security.final=from-included-file
demo.security.team=platform
```

Result after loading:

| Property | Final value | Reason |
| --- | --- | --- |
| `demo.security.order` | `from-included-file` | Property in the included file appears **after** the original definition |
| `demo.security.final` | `from-entry-after` | Original file defines it **after the include** |
| `demo.security.team` | `platform` | Present only in the included file |

The `demo.security.*` properties are only used to **observe the rules**, not as JDK configuration keys that automatically affect TLS/crypto.

### 4.2. Four ordering rules

1. An included file is parsed **right at its declaration position**, rather than loading all includes at the end.
2. A later definition **overrides** an earlier definition if the names match.
3. An `include` directive **cannot be disabled** by setting a property with the same name; directives are always processed.
4. A file can include multiple files in order, including multiple nested levels. **Include cycles are not allowed**.

```mermaid
flowchart TD
    A["Master/entry.security"] --> B["Property A=1"]
    B --> C["include common.security"]
    C --> D["common: A=2; B=3"]
    D --> E["Master/entry: A=4"]
    E --> F["Effective: A=4; B=3"]
```

### 4.3. What is very dangerous with algorithm policies

Properties such as `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, or other algorithm-restricting properties have a **value that is a composite policy string**. `include` **does not automatically merge comma-separated lists**. If a new profile redefines `jdk.tls.disabledAlgorithms` with a short list, it can **replace the entire default protection value** provided by the vendor/JDK and accidentally allow weak algorithms.

**Do not use a minimal snippet like the one below as a production configuration:**

```properties
# ANTI-PATTERN: very dangerous if it replaces the entire vendor value.
jdk.tls.disabledAlgorithms=SSLv3
```

Instead, when adjustments are required, you must **take the full default value from the exact JDK/vendor/update**, append policy entries according to the official syntax, test TLS/PKIX end-to-end, and review after every JDK update. A new JDK release may add algorithm constraints; an old profile overriding after master can **wipe out that security improvement**. For environments that do not need changes, **leaving the vendor defaults intact is preferred**.

The `security.provider.n` properties also require caution: overriding a provider slot is not like “registering an addition with no side effects”; JCA provider order can change `getInstance` results and break compatibility or compliance.

## 5. Reproducible practice without editing the JDK master file

You can try this feature on **JDK 24+** with a separate test configuration directory. To avoid modifying `$JAVA_HOME/conf/security/java.security` on the machine you are using, choose to **append** an additional file with `-Djava.security.properties`.

### 5.1. Sample file structure

```text
/opt/jdk-security-demo/
    entry.security
    profiles/
        profile-.security         # Bridge: fallback when the variable is unset
        profile-prod.security
        profile-dev.security
```

Contents of `entry.security`:

```properties
# The demo.* keys are only used to observe the parser.
demo.security.entry=loaded

# Set via -DsecurityProfile=dev/prod, or empty if undeclared:
include profiles/profile-${securityProfile}.security

demo.security.post=loaded-after-include
```

Contents of `profiles/profile-.security` — **bridge file**:

```properties
include profile-prod.security
```

Contents of `profiles/profile-prod.security`:

```properties
demo.security.profile=prod
demo.security.owner=platform
```

Contents of `profiles/profile-dev.security`:

```properties
demo.security.profile=dev
demo.security.owner=developers
```

Because `securityProfile` is a system property:

- **Without setting** `-DsecurityProfile`: the placeholder becomes an empty string, the JVM reads `profile-.security`, which then includes `profile-prod.security`.
- Setting **`-DsecurityProfile=dev`**: reads `profile-dev.security` directly.
- Setting **`-DsecurityProfile=prod`**: reads `profile-prod.security` directly.
- Setting **`-DsecurityProfile=typo`**: the path `profile-typo.security` does not exist, resulting in an **error** rather than silently picking an arbitrary profile.

All of the files above are **test files that must be prepared by the learner** in a directory where they have permissions. No demo files are automatically created by the JDK.

### 5.2. Java code to read effective properties

Create `SecurityProfileProbe.java`:

```java
import java.security.Security;
import java.security.Provider;

public final class SecurityProfileProbe {
    public static void main(String[] args) {
        printProperty("demo.security.entry");
        printProperty("demo.security.profile");
        printProperty("demo.security.owner");
        printProperty("demo.security.post");

        System.out.println("Number of security providers: "
                + Security.getProviders().length);

        // "include" is no longer a valid security property name since JDK 24.
        try {
            Security.getProperty("include");
            throw new AssertionError("include must be a reserved name");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reserved security key: include");
        }
    }

    private static void printProperty(String name) {
        System.out.println(name + " = " + Security.getProperty(name));
    }
}
```

```bash
javac SecurityProfileProbe.java

# Specify the local absolute path to entry.security.
java -Djava.security.properties=/opt/jdk-security-demo/entry.security \
     SecurityProfileProbe

java -Djava.security.properties=/opt/jdk-security-demo/entry.security \
     -DsecurityProfile=dev \
     SecurityProfileProbe
```

Expected output: the first run prints `demo.security.profile = prod`, and the second prints `demo.security.profile = dev`. In this test, the `demo.security.*` properties **do not alter the security posture of the JDK**; they only demonstrate inclusion and profile selection.

**Before using on Windows**: replace the local path with an appropriate absolute path, for example `C:/jdk-security-demo/entry.security`, use a single-line PowerShell command, and check read permissions. **Do not** use a literal `/opt/...` on Windows.

### 5.3. Why does the example use append instead of overriding the entire master?

Java provides two ways to specify an additional file:

```text
# Using ONE "=" after java.security.properties: loads master and then
# applies properties from the external file.
-Djava.security.properties=/opt/jdk-security-demo/entry.security

# Using TWO consecutive "=": uses that file instead of master.
-Djava.security.properties==/opt/jdk-security-demo/entry.security
```

The **append** approach is suitable for most profile management because it **preserves existing properties** that the additional file does not mention. However, **properties with matching names in the additional file can still override master values**, so append does not mean “additive-only and unable to weaken security”.

The **double-equals override** **replaces the entire master security properties file**. If the new file only has a few demo lines and lacks `security.provider.n`, TLS/PKIX, `SecureRandom`, and security algorithm configurations, the application can break or run with a completely different profile than expected. **Do not use full override as a deployment shortcut**. Use it only when the operations team genuinely manages the complete, tested configuration.

Source: [Oracle JDK 27 — Specifying an Alternative Security Properties File](https://docs.oracle.com/en/java/javase/27/security/security-properties-file.html).

## 6. System property expansion and common misconceptions

Include paths can contain forms such as:

```properties
include ${java.home}${/}conf${/}security${/}org-extra.security
include /opt/org-java-security/profile-${deploymentProfile}.security
```

Placeholders are expanded from **Java system properties** (properties visible to `System.getProperty`), not from `Security.getProperty`, and **not as syntax for reading environment variables directly**.

| Form | Meaning | Risk |
| --- | --- | --- |
| `${java.home}` | Current JVM runtime directory | A different selected JDK has a different path |
| `${file.separator}` or `${/}` | Operating system path separator | Not sufficient to turn a URL include into a file path |
| `${securityProfile}` | Value set by the administrator via `-DsecurityProfile=...` | If taken from untrusted input, it could select a weak profile |
| `${notDefined}` | **Replaced with an empty string** if it does not exist | Can accidentally pick a fallback file or produce an unexpected path |

**An “undefined” state does not automatically produce an error.** The JVM simply replaces an undefined placeholder with an **empty string**, then attempts to load the expanded file path. If a matching fallback file exists, loading may still succeed. If the path name is invalid or the file does not exist, the include will fail.

**Therefore, validate both the property name and its value.** A typo like `securtyProfile` (missing the letter `i`) can cause production to silently use `profile-.security` even though the deployer thought prod was selected. For systems requiring explicit profile selection, **you can omit creating a fallback file**, forcing a missing profile to become a failure during testing.

### 6.1. Expansion timing and changing profiles at runtime

The security properties file is loaded when the **`java.security.Security` class is initialized**. Some security components also **cache values** after reading them. Calling:

```java
System.setProperty("securityProfile", "prod");
```

**after `Security` has initialized** does not cause the JVM to re-read included files or automatically change algorithms/TLS policy. Provide `-DsecurityProfile=...` **at startup**, launch a new JVM when switching profiles, and verify effective properties.

Similarly, `Security.setProperty(...)` changes a value in the runtime security property map, but **does not guarantee that already-initialized services will use the new value**. In systems with cached TLS/PKIX contexts, **restarting with smoke tests** is usually safer and more reproducible than mutating properties mid-run.

## 7. Nested includes, cycles, and error handling

Multi-level inclusion is supported:

```text
entry.security
  -> common/security-base.security
      -> common/security-tls.security
      -> common/security-crypto.security
  -> regions/vn/security-site.security
```

Within each file, declaration order remains in effect; child included files are processed where they appear. **Include cycles are invalid**:

```properties
# A.security
include B.security
```

```properties
# B.security
include A.security
```

Failure cases to test:

| Scenario | Documented behavior | Handling |
| --- | --- | --- |
| Included file does not exist | **Errors out**, does not silently skip | Check path, mount, and profile option |
| Path points to a directory | **Errors out**, not a properties file | Specify an actual file |
| Missing read permission | **Errors out** during include | Fix owner/permissions appropriately |
| Include cycle present | **Errors out** (cyclic inclusion) | Draw dependency graph, eliminate cycle |
| File containing relative include was loaded from a URL stream | Relative include is invalid | Use local files or absolute filesystem paths |
| Include uses `file://...`/`https://...` | URL paths are not supported in include | Use filesystem paths |
| Undefined placeholder | **Empty string**, may select the wrong file | Add validation and negative tests |
| Duplicate property name | Value processed **later** replaces earlier value | Review precedence and security baseline |
| `include` key accessed via `Security.getProperty/setProperty` | `IllegalArgumentException` | Rename application key |
| File modified after JVM has loaded it | Does not automatically update the current process | Restart and observe effective configuration |

**Do not assert that every error occurs before `main`.** When security properties are initialized can depend on the application's call path; configuration errors surface during security subsystem initialization, which may prevent the JVM/app from running. In tests, use a tool that **forces `Security` initialization** and checks the exit code explicitly, rather than merely checking whether the startup script spawned a process.

Do not catch configuration exceptions and fall back to loading an unknown-provenance profile as an “emergency fallback”. For cryptographic policies, **failing closed** and reporting a configuration error is usually the safe choice.

## 8. Applying a shared policy across multiple JDKs and environments

There are two operational models:

### 8.1. Model A — Each JDK master points to a shared bridge

```text
/opt/org-java-security/
    bridge.security
    base.security
    profile-prod.security
    profile-dev.security

JDK 25 / conf/security/java.security
    include /opt/org-java-security/bridge.security

JDK 27 / conf/security/java.security
    include /opt/org-java-security/bridge.security
```

`bridge.security`:

```properties
include base.security
include profile-${deploymentProfile}.security
```

Configuration management deploys the bridge file and profiles together, but **must review ordering against every property already in master**. Directly editing the vendor's `$JAVA_HOME/conf/security/java.security` creates **operational debt when upgrading the JDK**: an update can overwrite changes or alter the baseline policy.

### 8.2. Model B — Separate entry file passed via launcher

```text
java \
  -Djava.security.properties=/opt/org-java-security/entry.security \
  -DdeploymentProfile=prod \
  -jar service.jar
```

`entry.security`:

```properties
include base.security
include profile-${deploymentProfile}.security
```

In many enterprises, **Model B** is easier to govern because it keeps the vendor JDK image **intact** and can apply the same entry file across multiple JDK releases. However, both models still require checking the **actual properties of each JDK release**, rather than assuming all properties, providers, and algorithms are identical between JDK 25 and 27.

**Maintain release-specific policies when needed.** For example, you can add version-specific files:

```text
/opt/org-java-security/
    global.security
    jdk25.security
    jdk27.security
```

Each deployment explicitly selects a reviewed release overlay; do not use a `jdk27.security` containing properties that do not exist in JDK 25 and expect the application to behave properly.

### 8.3. Do not confuse a shared profile with a “stronger” profile

Sharing a file does not guarantee safety. A file updated **once** can take effect across **all JVMs** — even if the update weakens an algorithm, changes a provider, or breaks TLS handshakes. It must be tested, reviewed, and rolled out as a **security configuration change with a large blast radius**.

## 9. Protecting included files from replacement or tampering

Oracle recommends **protecting both the included file and the entire chain of parent directories** from the filesystem root. A `profile-prod.security` file with read-only permissions located inside a parent directory that an untrusted user can rename or replace **still poses a serious risk**.

**Illustrative threat model:**

```text
Trusted java.security
   |
   +-- include /opt/org-java-security/profile-prod.security
                         |
                         +-- profile-prod.security (read-only)
                         +-- but directory /opt/org-java-security
                             is writable by an untrusted user
```

Anyone with write/rename permissions on the directory can swap the file, inject a fake profile, change a symlink, or trigger a race condition before the next JVM startup. Because included properties are loaded as **effective configuration**, that actor can alter provider order, weaken TLS/PKIX, or prevent the application from starting.

### Measures to implement

- **Only administrators or trusted pipelines may write** to security files and their parent directories; the runtime user only needs **read** permission.
- Do not grant write permission to the user running the application process (even if the file is root-owned while the directory is writable).
- Keep files in a **controlled image/container or volume**, pin checksums/signatures/provenance, and avoid pulling profiles over unauthenticated remote networks.
- If using symlinks, control both the target and the path leading to the target, preventing untrusted users from swapping them while the JVM loads.
- **Do not** let HTTP/request/tenant data populate `-DsecurityProfile=...`; this is a **deployer decision**, not an application user input.
- Perform **atomic rollouts** of related files; do not switch the bridge before the target profile exists on all hosts.
- Record **owner, review date, JDK vendor/build, checksum**, and diffs between releases, enabling rollback to a verified version.

### 9.1. Why shouldn't secrets be stored in security properties?

Security properties are meant for **algorithms, providers, and policies**, not for storing private keys, keystore passwords, or API tokens. Debug output from `-Djava.security.debug=properties` can print effective property values and paths. In addition, the file usually has to be readable by the JVM. Secrets belong in a properly managed **KMS/HSM, secret store, or keystore** with separated permissions and lifecycles.

`include` does not encrypt, sign, or authenticate file contents. Security comes from **filesystem permissions, provenance, deployment governance, and output verification**.

## 10. Verify actual configuration, not just by eyeballing files

### 10.1. Three verification methods in the JDK

**Method A — Security debug (exact include order and final properties):**

```bash
java -Djava.security.properties=/opt/jdk-security-demo/entry.security \
     -DsecurityProfile=dev \
     -Djava.security.debug=properties \
     SecurityProfileProbe
```

Messages prefixed with `properties` provide information on how `include` lines are processed and their **final values**. This is a **diagnostic mode**: restrict logging in production because it can expose configuration details and paths.

**Method B — Display effective settings without writing code:**

```bash
java -Djava.security.properties=/opt/jdk-security-demo/entry.security \
     -DsecurityProfile=dev \
     -XshowSettings:security:properties \
     -version

java -XshowSettings:security:providers -version
java -XshowSettings:security:tls -version
```

You can use `-XshowSettings:security` to view a summary of all groups; depending on the version, category syntax in `java -help-extra` of the target JDK may differ, so check the exact toolchain.

**Method C — `Security.getProperty(...)` inside the application:**

```java
String profile = java.security.Security.getProperty(
        "demo.security.profile");
String tlsRules = java.security.Security.getProperty(
        "jdk.tls.disabledAlgorithms");
```

An unset property name returns `null`; a property set as `key=` may return an empty string. Do not conflate `null` with `""` when checking configuration.

### 10.2. JFR and initialization timing

JDK Flight Recorder provides the **`jdk.InitialSecurityProperty`** event to capture the **initial values** of security properties in the JVM. If your infrastructure already uses JFR, this is a useful supplementary observation channel, but you must ensure **recording settings enable the event and actually record it**.

```text
jfr summary recording.jfr
jfr print --events jdk.InitialSecurityProperty recording.jfr
```

A JFR file without this event **does not prove** security properties were not loaded — the recording may have started too late or the event may be disabled. For debugging `include`, `-Djava.security.debug=properties` at startup is usually easier to verify.

### 10.3. Practically test mechanisms that may be affected

After editing security files, test:

| Area | Example tests | Why |
| --- | --- | --- |
| **TLS/JSSE** | Client/server handshake with valid cert chain, allowed TLS versions and cipher suites | Catch regressions from `jdk.tls.disabledAlgorithms` and providers |
| **PKIX** | Certificate path validation, expiry/revocation per policy, internal CA | `jdk.certpath.disabledAlgorithms` can block weak keys/signatures |
| **JCA** | `Cipher.getInstance`, `Signature.getInstance`, `KeyPairGenerator.getInstance` | Provider order, algorithm restrictions, and provider availability |
| **Post-quantum cryptography** | ML-KEM/ML-DSA on supporting runtimes | Avoid accidentally dropping needed providers/algorithms |
| **Keystore/truststore** | Loading certs/keys and `KeyManagerFactory`/`TrustManagerFactory` | Avoid confusing security properties with system properties/keystore files |
| **JAR signing** | Signed JAR under the exact policy | `jdk.jar.disabledAlgorithms` can affect verification |
| **Multi-JDK** | Run the same tests on JDK 25 LTS and target JDK 27 | Default values and supported APIs can change |

**Do not conclude “stronger profile” merely because more `disabledAlgorithms` strings are present.** You must prove it does not strip vendor constraints or introduce regressions for essential legitimate algorithms.

## 11. Common error matrix when deploying include

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `Security.getProperty("include")` throws `IllegalArgumentException` | `include` is a reserved name starting in JDK 24 | Rename application key; use `include path` as intended |
| JVM/app reports security properties error at initialization | Included file missing/unreadable/path is a directory | Check exact file, mount, ACLs, and parent directories |
| Include `A -> B -> A` fails | Cyclic inclusion | Fix dependency graph, remove cycle |
| `include file:///...` is rejected | Include does not accept filesystem URLs | Use an absolute/relative **local path** |
| Relative include in a file from an HTTPS URL fails | URL stream has no filesystem base directory | Use local files; do not rely on remote mutable config |
| Running Java 23 does not understand directive | Include is new in **Java 24** | Upgrade JDK; do not use new syntax on older runtimes |
| `${securityProfile}` becomes empty string | System property unset or misspelled | Check startup args, validate profile ID and fallback |
| File edited but process configuration did not change | Security properties are read at initialization; many values are cached | Restart JVM and check effective map |
| Set `-Ddemo.security.profile=x` but `Security.getProperty` did not change | System property differs from security property | Set in security file/include, or use the appropriate API |
| Dev uses profile-prod despite `-DsecurityProfile=dev` | CLI passed to wrong JVM, started with different config, or include overridden | Check debug properties, include order, and args |
| TLS handshake breaks after include | Overrode algorithm/provider list or mismatched truststore | Diff vendor defaults, run JSSE diagnostics |
| A JDK update changes security defaults while profile stays the same | Old profile shadows new values | Compare effective maps on every JDK update |
| Windows cannot find file | Backslash escaping, UNC, spaces, permissions | Try forward slash or proper double backslashes per docs |
| `-Djava.security.properties==...` leaves app with no providers | Accidentally replaced the **entire master** | Switch back to append with a single equals sign and verify |
| Security debug prints excessive unwanted data | Debug output contains map and paths | Enable only when needed, protect logs |

## 12. Safe deployment workflow in CI/CD

```mermaid
flowchart TD
    A["Select JDK vendor/update and profile version"] --> B["Extract baseline security properties"]
    B --> C["Update entry + included files in config repo"]
    C --> D["Review paths, order, write permissions, algorithms"]
    D --> E["Test fail cases: missing file, cycle, typo"]
    E --> F["Run JDK with -Djava.security.debug=properties"]
    F --> G["Compare expected vs effective security map"]
    G --> H["TLS, PKIX, JCA, keystore integration tests"]
    H --> I["Retest on JDK25/JDK27 and OS/arch"]
    I --> J{"Config accurate and policy not weakened?"}
    J -- "No" --> C
    J -- "Yes" --> K["Deploy immutable bundle, canary, monitor"]
```

**Items to store in artifacts/CI evidence:**

1. **JDK vendor, build, version/update, OS/arch**, because master `java.security` and providers can differ across JDK builds.
2. **Hashes of entry and all included files**, along with resolved actual file paths; protect parent paths.
3. **System profile selector**, source of JVM args configuration, and normalized effective property map for diffing.
4. **Security owner approval** for changes to `disabledAlgorithms`, providers, keystore/PKIX, and TLS impact.
5. **Negative test results**: missing file, denied read permission, include cycle, misspelled profile ID.
6. **Functional tests** for TLS, certificate validation, JCA algorithms, signing, keystores, and application protocols.
7. **Rollback policy** using a signed/verified configuration bundle and controlled JVM restart when switching versions.

A “shared profile” cannot substitute for auditing **each team's JDK distribution**. If the vendor has updated TLS defaults, overlaying a stale file can accidentally drop new protections. Therefore, when upgrading a JDK, **it is mandatory to diff the effective security properties, not only the organization's included files**.

### 12.1. Choosing how to manage changes

| Option | Pros | Risks/conditions |
| --- | --- | --- |
| Edit master `$JAVA_HOME/conf/security/java.security` | Policy tied directly to JDK build | Changes easily lost on update; requires image rebuild/review |
| **Append entry file via `java.security.properties`** | Preserves vendor master, decoupled deployment, convenient for multi-JDK | Overlay can override defaults; must manage launcher args |
| **Shared profile via include/bridge** | Less duplication, single policy reused in many places | Large blast radius if shared file is changed or compromised |
| **Full override `java.security.properties==...`** | Complete control over the map | Highest risk; must manage all providers/policies and test thoroughly |
| Set properties at runtime with `Security.setProperty` | Suitable for a few dynamic API-supported cases | Does not guarantee cached components update; does not reload includes |

**Recommendation:** For most projects running JDK 25/27, start by **appending a managed entry file and including shared files**, without modifying the vendor master unless necessary. Then narrow overrides and deploy via verified bundles.

## 13. Distinguishing include from other security changes in Java 24

The Java 24 module also includes several changes that are **fundamentally different**:

| Capability | Status since Java 24 | Replaced by `include`? |
| --- | --- | --- |
| **JEP 486 — Permanently Disable the Security Manager** | Security Manager disabled; legacy `java.policy` no longer usable | **No**. `java.security` still exists for crypto/providers/TLS |
| **JEP 472 — Prepare to Restrict JNI** | Native access warnings / `--enable-native-access` policy | **No**. Native JNI access cannot be granted via arbitrary security properties |
| **JEP 496/497 — ML-KEM/ML-DSA** | Post-quantum algorithms via JCA | May affect **provider/algorithm settings**, does not replace crypto contents |
| **JEP 483 — AOT Class Loading & Linking** | Startup improvement | Not configuration inclusion or runtime security config reload |
| **JEP 485 — Stream Gatherers** | Standard Java 24 API | Unrelated to the security property loader |
| **JEP 484 — Class-File API** | Standard Java 24 API | Not security configuration via `include` |
| **JEP 491 — Virtual Threads & synchronized** | JVM concurrency improvement | Does not change security properties loading |

In JDK 27, some new security properties or algorithm restriction sets may differ from JDK 24. Treat **`include` as a configuration-structuring mechanism**, not a “security hardening flag” that automatically improves policy quality. **The values inside the new profile are what must be verified**, not merely the fact that the file was included.

## 14. Pre-release checklist

- [ ] Confirm `include` is available from **JDK 24/JDK-8319332** and still present in JDK 25–27.
- [ ] Do not write `include=...` as a security property or call `Security.getProperty("include")`.
- [ ] Use **`include <file-system-path>`** syntax; do not use `file://` or `https://` in the directive.
- [ ] For relative paths, verify the **base is the directory of the file containing the directive**, not the working directory.
- [ ] For Windows, choose forward slash `/` or proper backslash escaping; check UNC/mounts/permissions.
- [ ] Ensure nested includes **have no cycles** and do not point to a directory or missing file.
- [ ] Understand `${system.property}` and `${/}`; undefined properties evaluate to an empty string.
- [ ] System properties selecting a profile are set **before `Security` initializes**, preferably via JVM startup `-D`.
- [ ] Define policy for misspelled profile names; do not silently fall back to an unintended profile.
- [ ] Review exact **override order** of every security property, especially `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, and provider order.
- [ ] Do not overwrite vendor disabled-algorithms lists with a short or under-constrained list.
- [ ] Prefer **appending `-Djava.security.properties=<file>`** rather than replacing master with double-equals unless explicitly required.
- [ ] Protect included files **and all parent directories** from untrusted users.
- [ ] Manage versions/checksums/signatures, atomic deployment, and rollback; do not rely on remote mutable URLs.
- [ ] Verify `-Djava.security.debug=properties` and `-XshowSettings:security:properties` on the **target JVM**.
- [ ] Restart the JVM after profile changes rather than relying on auto-reload.
- [ ] Run TLS/PKIX/JCA/keystore integration tests and negative tests for missing files/cycles.
- [ ] Measure/compare **effective settings** across JDK 24, JDK 25 LTS, and JDK 27; do not assume vendor defaults are identical.
- [ ] Never place passwords/keys/tokens into security properties or debug logs.
- [ ] For new production deployments, choose a **supported JDK**, rather than staying on non-LTS JDK 24 just to use `include`.

## 15. Review questions

**1. When is the line `include /etc/company/base.security` processed?** Right at the position where it appears in the containing file when the JDK initializes security properties; it is not an instruction executed after `main`.

**2. If file A sets `demo.value=one`, includes B which sets `demo.value=two`, and then A sets `demo.value=three`, what is the result?** `three`, because a later definition overrides an earlier one.

**3. Which directory is a relative path in an `include` file resolved against?** Against the **file containing the `include` line**, not the shell's current working directory.

**4. Is `include file:///opt/company/profile.security` valid?** No. `include` accepts a **filesystem path**, not a URL.

**5. When `${securityProfile}` does not exist yet, does the JVM fail immediately?** Not necessarily. It expands to an empty string; only afterward does it check the expanded path. It may hit a fallback bridge file or error out if the file does not exist.

**6. What is the risk of overriding `jdk.tls.disabledAlgorithms` with a short list?** It **replaces the entire value** rather than appending to the list, which can drop restrictions newly added by the JDK vendor.

**7. What is the difference between `-Djava.security.properties=<file>` and `==<file>`?** A single equals sign **appends the file after master**; double equals **completely replaces master**, which is usually riskier.

**8. Can `System.setProperty("securityProfile","prod")` be used to reload includes after the app has already used JCA?** No. Includes are processed when `Security` initializes, and several values are cached; configure at startup and restart.

**9. Why must a security file's parent directories also be protected?** An untrusted user with rename/replace permissions in a parent directory can swap the included content even if the original file itself is read-only.

**10. Does JDK 24 disabling the Security Manager mean `java.security`/`include` no longer has any effect?** False. Security Manager `java.policy` files were removed, whereas `java.security` and crypto/provider/TLS configuration continue to work.

## 16. Still-applicable references

1. [Oracle JDK 24 Release Notes — Support for Including Security Properties Files (JDK-8319332)](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — when it was added, syntax, and reservation of the `include` name.
2. [Inside Java — JDK 24 Security Properties Files Inclusion](https://inside.java/2024/12/10/quality-heads-up/) — behavior examples, file security, and cycles.
3. [Oracle JDK 24 — The Security Properties File](https://docs.oracle.com/en/java/javase/24/security/security-properties-file.html) — capability introduced in Java 24.
4. [Oracle JDK 25 — The Security Properties File](https://docs.oracle.com/en/java/javase/25/security/security-properties-file.html) — confirmation that the mechanism remains in JDK 25 LTS.
5. [Oracle JDK 27 — The Security Properties File](https://docs.oracle.com/en/java/javase/27/security/security-properties-file.html) — path semantics, inclusion order, placeholders, profile bridge, and updated security considerations.
6. [Oracle JDK 27 — Troubleshooting Security](https://docs.oracle.com/en/java/javase/27/security/troubleshooting-security.html) — `-Djava.security.debug=properties` and `-XshowSettings:security`.
7. [Oracle Java 27 command reference](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XshowSettings:security:properties/providers/tls`.
8. [Oracle Java 27 — java.security.Security Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/Security.html) — `getProperty`, `setProperty`, and security providers.
9. [Oracle JDK 27 — Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html) — provider order, algorithm services, and security properties.
10. [Oracle JDK 27 — Disabled and Restricted Cryptographic Algorithms](https://docs.oracle.com/en/java/javase/27/security/disabled-and-restricted-cryptographic-algorithms.html) — why vendor defaults for TLS, PKIX, and JCA must be preserved.
11. [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — distinguishing the still-active `java.security` configuration from `java.policy` removed in JDK 24.
12. [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — example of native access that cannot be enabled via `include`.

> **Key takeaway:** `include` from Java 24 is a way to **insert a security properties file at its declaration position**. Order determines which property wins; relative paths are resolved from the file containing `include`; undefined placeholders become empty strings; missing files, unreadable files, or cycles cause errors. Real security value lies in the **effective security property map** and control over files/paths, **not** in merely having “included successfully”. When deploying newer JDKs, manage profiles centrally while **preserving vendor defaults, verifying outputs, and protecting the file chain** before every rollout.

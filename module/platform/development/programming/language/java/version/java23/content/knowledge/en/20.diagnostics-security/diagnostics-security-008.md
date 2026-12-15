# Thread and Timing Information in `java.security.debug`

## Objectives

After reading this guide, you will be able to:

- Enable `java.security.debug` using options supported by JDK 27.
- Choose the right category to diagnose providers, JCA engines, keystores, certificate paths, JAR verification, and security configurations.
- Read the thread ID, thread name, source code location, and timestamp in each debug line.
- Distinguish diagnostic timestamps from accurate duration measurements.
- Recognize that the `access` and `policy` options were removed alongside the Security Manager.
- Use `-XshowSettings:security` to inspect security properties, providers, and TLS settings.
- Limit output volume and protect sensitive data in diagnostic logs.

## What Is `java.security.debug` Used For?

`java.security.debug` is a system property controlling trace output for JDK security components. It is useful when investigating which implementation is invoked, which provider is selected, which security configuration is loaded, or at what step authentication or certificate verification fails.

The property accepts one or more comma-separated options. Example:

```bash
java -Djava.security.debug=provider,properties -jar app.jar
```

This command enables tracing for security provider selection/configuration and reading the `java.security` configuration file. Place `-Djava.security.debug=...` before `-jar`, the main class name, or the module argument so the property takes effect right at JVM startup.

To view the options supported by your exact runtime:

```bash
java -Djava.security.debug=help -version
```

The JVM prints the option list and exits without running an application. This is the reliable way to verify behavior across vendor builds, updates, or JDK versions. The list below covers options documented for JDK 27.

## Supported Options in JDK 27

| Option | Trace Scope | When to Use |
|---|---|---|
| `all` | Enables all supported debug options. | Brief test-environment investigations when the responsible component is unknown. Output can be very large. |
| `certpath` | PKIX `CertPathValidator` and `CertPathBuilder`. | Diagnosing why a certificate chain fails to build or validate. |
| `configfile` | Loading JAAS configuration files. | Checking which JAAS config the JVM reads and how it loads. |
| `configparser` | Parsing JAAS configuration files. | Finding syntax or structural errors in JAAS configurations. |
| `gssloginconfig` | Java GSS login configuration. | Troubleshooting GSS/Kerberos login settings. |
| `jar` | JAR signature verification. | Investigating signed JARs, signature verification, or artifact validation failures. |
| `jca` | Java Cryptography Architecture engine classes. | Tracing JCA engine initialization and implementation resolution. |
| `KeyStore` | KeyStore operations. | Investigating loading, accessing, or handling keystores. Match the exact capitalization as documented. |
| `logincontext` | `LoginContext` results. | Inspecting JAAS login outcomes and the login flow. |
| `pcsc` | Java Smart Card I/O and SunPCSC provider. | Troubleshooting smart card communication. |
| `pkcs11` | PKCS#11 session manager. | Investigating PKCS#11 sessions and activity. |
| `pkcs11keystore` | PKCS#11 KeyStore. | Investigating keystore access via PKCS#11. |
| `pkcs12` | PKCS12 KeyStore. | Investigating PKCS12 format and operations. |
| `properties` | Reading the `java.security` configuration file. | Verifying loaded security properties and provider/algorithm configurations. |
| `provider` | Security providers. | Tracing provider activity; supports an engine filter for supported JCA engines. |
| `securerandom` | `SecureRandom`. | Investigating initialization and usage of random number sources. |
| `sunpkcs11` | SunPKCS11 provider. | Troubleshooting the JDK's built-in PKCS#11 provider. |
| `ts` | Timestamping. | Troubleshooting timestamping processing. |
| `x509` | X.509 certificates. | Inspecting operations involving X.509 certificates. |

### Sub-Options

Several categories support sub-options:

| Category | Sub-Option | Effect |
|---|---|---|
| `certpath` | `ocsp` | Dumps OCSP protocol exchanges. |
| `certpath` | `verbose` | Displays hexadecimal dumps of OCSP request/response bytes. |
| `provider` | `engine=<engines>` | Displays output only for the listed comma-separated JCA engines. |
| `x509` | `ava` | Represents non-printable or unescaped characters in AVA components as hexadecimal strings. |

Engines documented in JDK 27 for the `provider` filter include `Cipher`, `KDF`, `KeyAgreement`, `KeyGenerator`, `KeyPairGenerator`, `KeyStore`, `Mac`, `MessageDigest`, `SecureRandom`, and `Signature`. Run `java -Djava.security.debug=help -version` to confirm exact syntax accepted by your runtime before applying detailed filters.

## Thread and Timing Information in Each Output Line

In JDK 27, every debug line follows this structure:

```text
componentValue[threadId|threadName|sourceCodeLocation|timestamp]: <debug statement>
```

| Field | Meaning |
|---|---|
| `componentValue` | Name or value of the security component logging the message. |
| `threadId` | Thread ID in hexadecimal format. |
| `threadName` | Name of the thread invoking the log statement. |
| `sourceCodeLocation` | Source file and line number emitting the log, formatted as `filename:lineNumber`. |
| `timestamp` | Date and time formatted as `yyyy-MM-dd kk:mm:ss.SSS`. |
| `<debug statement>` | Trace message from the security component. |

Illustrative format example (bracketed values are placeholders):

```text
provider[7f|main|ProviderConfig.java:123|2026-11-29 10:15:30.125]: <debug statement>
```

You do not need to append `+thread` or `+timestamp` to get these fields on JDK 27. Older JDK guides instructed appending `+thread` and `+timestamp` to property values; that syntax is unnecessary under the current JDK 27 output format.

### Using Thread ID and Thread Name to Follow Execution Flow

A security operation can span multiple threads—for example, a request thread calling a service, the service invoking a provider, or an authentication task running on an executor. When correlating logs:

1. Group lines by `threadId` and `threadName` to identify the thread emitting each trace.
2. Use `sourceCodeLocation` to locate the JDK component producing the message.
3. Align timestamps to order messages chronologically.
4. Combine with application request IDs or correlation IDs when tying security traces to a specific request.

The thread ID in output is a diagnostic identifier at log time; never use it as a durable business identifier. Thread names may also collide or change depending on executors and application naming conventions.

### Timestamps Are Not Duration Measurements

Timestamps order traces chronologically, yet do not by themselves measure how long an operation took. Do not subtract two timestamps and treat the difference as an accurate performance benchmark, especially across logs from multiple hosts with unsynchronized clocks.

When you need to measure duration, latency, or wait time, use application metrics, `System.nanoTime()` in measurement code, or Java Flight Recorder (JFR). `java.security.debug` reveals sequence and trace origin; it does not replace performance profiling or tracing tools.

## Choosing Categories by Diagnostic Problem

### Provider Not Selected as Expected

Enable provider tracing:

```bash
java -Djava.security.debug=provider -jar app.jar
```

To also inspect loaded security configuration:

```bash
java -Djava.security.debug=provider,properties -jar app.jar
```

To view static providers, security properties, and TLS settings, use `-XshowSettings:security` or a specific subcategory:

```bash
java -XshowSettings:security:providers -version
java -XshowSettings:security:properties -version
java -XshowSettings:security:tls -version
```

`-XshowSettings:security:providers` prints static provider configuration, whereas `java.security.debug=provider` traces runtime provider activity. Both complement each other.

If the application uses a specific JCA engine, check the actual provider on the created instance:

```java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
System.out.println("Provider: " + cipher.getProvider().getName());
```

`provider` and `jca` trace implementation lookup; `getProvider()` confirms the provider bound to the instance. If the application passes an explicit provider name to `getInstance`, check both that name and the resolved provider.

### Certificate Validation or OCSP Failures

To diagnose PKIX path validation and OCSP:

```bash
java -Djava.security.debug=certpath,ocsp -jar app.jar
```

When full hex dumps of OCSP requests/responses are required:

```bash
java -Djava.security.debug=certpath,ocsp,verbose -jar app.jar
```

`certpath` focuses on `CertPathValidator` and `CertPathBuilder`. It helps troubleshoot certificate chain building, trust anchors, path validation, or OCSP. For general TLS handshakes, JSSE maintains its own debug channel; `java.security.debug=all` does not enable all JSSE traces.

### KeyStore, PKCS12, or PKCS#11 Issues

Pick categories matching the keystore/provider type:

```bash
java -Djava.security.debug=KeyStore,pkcs12 -jar app.jar
```

For PKCS#11 hardware tokens or HSMs:

```bash
java -Djava.security.debug=pkcs11,pkcs11keystore,sunpkcs11 -jar app.jar
```

For `SecureRandom`:

```bash
java -Djava.security.debug=securerandom -jar app.jar
```

Do not turn on every PKCS category when troubleshooting a simple KeyStore issue; start narrow and expand only as needed.

### JAAS, GSS, and Kerberos

For JAAS:

```bash
java -Djava.security.debug=configfile,configparser,logincontext -jar app.jar
```

For Java GSS/Kerberos, JDK 27 also documents dedicated system properties:

| Property or Environment Variable | Scope |
|---|---|
| `sun.security.jgss.debug=true` | JGSS framework. |
| `sun.security.krb5.debug=true` | Java Kerberos 5 mechanism. |
| `sun.security.spnego.debug=true` | Java SPNEGO mechanism. |
| `sun.security.nativegss.debug=true` | Native JGSS bridge. |
| `SSPI_BRIDGE_TRACE=true` | SSPI bridge on Windows. |

Example:

```bash
java -Dsun.security.jgss.debug=true \
     -Dsun.security.krb5.debug=true \
     -jar app.jar
```

These GSS properties are separate debug channels, not sub-options of `java.security.debug`. GSS/Kerberos debug output can expose sensitive details; enable it only in controlled environments for the required duration.

## Permission Tracing and the Security Manager: What Changed?

Many older Java guides demonstrate options:

```text
access
policy
```

In older JDKs, `access` traced `AccessController.checkPermission` outcomes, while `policy` traced policy loading and permission grants. Both belonged to the Security Manager model.

JEP 411 deprecated the Security Manager for removal in JDK 17. JEP 486 permanently disabled the Security Manager in JDK 24. Because of that change:

- You cannot enable the Security Manager at JVM launch or install a custom Security Manager at runtime.
- `System.setSecurityManager(...)` throws `UnsupportedOperationException`; `System.getSecurityManager()` returns `null`.
- `AccessController.doPrivileged(...)` executes the action directly, just as without a Security Manager.
- `AccessController.checkPermission(...)` always throws `AccessControlException` in JDK 24 and later.
- Security Manager system properties and policy files are no longer supported.
- The `access` and `policy` options of `java.security.debug` have been removed.

Therefore, on JDK 27 do not use legacy examples like:

```bash
java -Djava.security.debug=access,failure MyApp
java -Djava.security.debug=policy MyApp
```

These are no longer supported permission diagnostic mechanisms. Adding `access` or `policy` will not re-enable the Security Manager or produce permission traces from earlier JDKs.

### How Should Permission Failures Be Diagnosed Now?

First, determine which authorization layer is failing:

| Problem Type | Appropriate Investigation Approach |
|---|---|
| User or service business permissions | Add application authorization audit logging: principal, resource, action, allow/deny decision, and correlation ID; never log credentials. |
| OS file, socket, or process permissions | Inspect OS user/group, ACLs, filesystem permissions, container mounts, SELinux/AppArmor, or platform sandboxes. Read specific exceptions like `AccessDeniedException`. |
| Provider/JCA implementation | Use `provider`, `jca`, `properties`, `KeyStore`, or another targeted category. |
| Certificate path / trust | Use `certpath`, optionally with `ocsp` or `verbose`. |
| JAR signature | Use `jar`. |
| JAAS/GSS/Kerberos | Use `configfile`, `configparser`, `logincontext`, or corresponding GSS debug properties. |

`SecurityException` can still be thrown by APIs or application code for specific reasons. Never assume a `SecurityException` on JDK 27 originates from a Security Manager or policy file. Inspect the stack trace, identify the throwing API, and review the system's actual authorization mechanisms.

## Distinguishing `java.security.debug` from Other Debug Channels

| Tool or Property | Purpose |
|---|---|
| `java.security.debug` | Traces JDK 27 security components such as providers, JCA, certpath, KeyStore, JAAS, and JAR verification. |
| `-XshowSettings:security` | Prints security properties, static providers, and TLS settings; supports subcategories `all`, `properties`, `providers`, `tls`. |
| JSSE debug (`javax.net.debug`) | Traces SSL/TLS/DTLS handshakes and protocol details. Separate channel. |
| JGSS/Kerberos debug properties | Traces GSS, Kerberos, SPNEGO, and native bridges. |
| Application audit log | Records business authorization decisions and request metadata per application contract. |
| OS/container audit and permission tools | Investigates filesystem, socket, process, and sandbox permissions enforced by the OS/platform. |

Do not set `java.security.debug=all` assuming it covers TLS, GSS, OS permissions, or application authorization traces. Pick the exact tool for the layer under investigation.

## Protecting Sensitive Data in Debug Output

Security debug output may contain details about providers, certificates, keystores, aliases, file paths, principals, JAAS configurations, OCSP details, or authentication data. JDK 27 documentation also warns that JGSS debug output can contain sensitive information.

Follow these rules:

1. **Enable only needed categories.** Start with `provider`, `certpath`, or `KeyStore`; use `all` only with explicit justification.
2. **Limit duration.** Enable debugging for a single reproduction or controlled test window, then remove the property.
3. **Restrict log viewers.** Apply file permissions and log access controls suited for security data.
4. **Never share raw logs publicly.** Before sending logs to vendors or attaching them to tickets, scrub certificate details, principals, aliases, hostnames, paths, and infrastructure details.
5. **Never log application secrets.** Avoid logging passwords, private keys, tokens, session cookies, or application-managed credentials.
6. **Use correlation IDs instead of credentials.** Link logs via request IDs or approved non-sensitive identifiers.
7. **Control output size.** Broad categories and `verbose` generate large volumes; use log rotation and bounded capture windows.

Example capturing provider traces to a file during a reproduction:

```bash
java -Djava.security.debug=provider,properties \
     -jar app.jar 2> security-debug.log
```

This redirects stderr to a file in POSIX shells. In PowerShell, `2> security-debug.log` works similarly. Protect the log file as sensitive operational data and delete or archive it per policy once done.

## Controlled Diagnostic Workflow

1. Record JDK vendor/build, command line, OS/container, and failing operation.
2. Run `java -Djava.security.debug=help -version` to confirm supported options on the runtime.
3. Choose one or two narrow categories matching the symptom; never start with `all` in production.
4. When static provider or TLS settings are needed, run `-XshowSettings:security:providers` or the matching subcategory.
5. Launch the application with `-Djava.security.debug=...` and collect logs briefly.
6. Read thread ID, thread name, source location, and timestamp to trace sequence.
7. Correlate with exceptions, configurations, resolved providers, and application/OS logs.
8. Remove the debug property and secure or purge logs upon completion.

## Common Mistakes

- **Using `access` or `policy` on JDK 27:** both options were removed in JDK 24 alongside the Security Manager.
- **Assuming `java.security.debug=all` covers all security subsystems:** JSSE, JGSS, OS permissions, and application authorization use separate channels.
- **Appending `+thread` and `+timestamp` from older guides:** JDK 27 automatically embeds thread ID, thread name, caller location, and timestamp in every trace statement.
- **Treating timestamps as durations:** timestamps order events; use JFR or timing instrumentation for latency/duration.
- **Leaving `all` enabled long-term:** generates huge output, hampers analysis, and risks exposing sensitive data.
- **Confusing `provider` with a static provider list:** use `-XshowSettings:security:providers` for static config and `provider` for runtime tracing.
- **Assuming every `SecurityException` comes from a Security Manager:** verify the throwing API and real authorization layer.
- **Substituting debug logs for audit logs:** implementation traces are neither durable nor complete business audit trails.
- **Sharing raw logs:** review certificates, principals, aliases, paths, and infrastructure metadata before sharing.

## Conclusion

In JDK 27, `java.security.debug` offers targeted categories for providers, JCA, certpath, KeyStore, JAAS, JAR verification, and other security implementations. Each trace line automatically includes thread ID, thread name, source location, and timestamp, enabling flow and sequence correlation. This provides diagnostic context rather than duration benchmarks. Because the Security Manager was permanently disabled in JDK 24, the `access` and `policy` options have been removed and no longer trace permissions. Select narrow categories, use `-XshowSettings:security` for static inspection, move permission troubleshooting to appropriate application/OS authorization layers, and safeguard debug output as sensitive data.

## References

- [Java SE 27 API — `java.security.debug`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/doc-files/debug-system-property.html) — current option list and trace format containing thread ID, caller, and timestamp.
- [Oracle Java SE 27 — Troubleshooting Security](https://docs.oracle.com/en/java/javase/27/security/troubleshooting-security.html) — `java.security.debug` options, output format, `-XshowSettings:security`, and JGSS debug properties.
- [Oracle Java SE 27 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html) — Security Manager disabled since JDK 24 and removal of `access`/`policy` options.
- [JEP 411: Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411) — deprecation history since JDK 17.
- [JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — permanent disabling of the Security Manager in JDK 24.
- [Oracle Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — system property syntax and `-XshowSettings:security`.
- [Oracle Java SE 27 — Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html) — JCA engines and provider implementation selection.

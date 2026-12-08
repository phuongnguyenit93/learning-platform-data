# Avoiding Copying Obsolete Connector Parameters

When upgrading Apache Tomcat, copying `server.xml` wholesale from an older version can feed a Connector deprecated settings, removed parameters, or altered default values. As a result, Tomcat may fail to start, settings may be silently ignored, TLS may not serve the expected certificate, or request handling may diverge from pre-upgrade behavior.

The Connector is the boundary accepting connections and passing HTTP/AJP traffic into the servlet container. Consequently, an invalid or obsolete attribute can directly affect TLS, URI encoding, header limits, request handling, and load capacity. In this module covering Apache Tomcat from configuration to production operations, you need to verify each parameter against the exact version rather than relying on an old `server.xml` template.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish supported, deprecated, removed, aliased, and ignored attributes within a given configuration.
- Recognize Connector parameter groups that changed across Tomcat 8.5, 9, 10.0, 10.1, and 11.
- Migrate legacy SSL settings to `SSLHostConfig` and `Certificate`.
- Replace APR/Native Connectors with NIO or NIO2 when upgrading to versions that removed the APR Connector.
- Distinguish removed attributes from attributes that remain valid with changed defaults or conditional effects.
- Establish a workflow to audit, test, and verify Connector configurations after an upgrade.

## 1. Why shouldn't you copy an old `server.xml` wholesale?

`server.xml` holds many settings tied to Tomcat's implementation and version: Connectors, ProtocolHandlers, TLS, connection limits, timeouts, and HTTP processing attributes. Across major releases, Tomcat may:

- Reorganize config structure, moving an attribute into a child element or another component.
- Retain an old name across some releases as a deprecated alias, then remove the alias in a subsequent major release.
- Remove a Connector implementation while retaining part of its underlying native library or TLS capability.
- Hardcode a security behavior to a fixed value and remove the attribute that once allowed relaxing it.
- Keep an attribute name while changing its default value or interpretation.

Apache Tomcat recommends starting from the new version's default configuration when moving between major versions, then re-applying only the settings genuinely needed. When upgrading across minor releases within the same major version, existing configs can usually be kept while still checking new defaults and elements. <https://tomcat.apache.org/migration>

## 2. Understanding the exact status of a parameter

Not every old attribute falls into the same category. Before editing `server.xml`, check each attribute's status in the Connector documentation for your exact version.

| Status | Meaning | How to handle |
|---|---|---|
| Supported | Attribute remains supported | Keep if needed and value remains appropriate |
| Deprecated | Still accepted in the current version, but a newer approach exists | Migrate to the new style before the next upgrade |
| Removed | Attribute is no longer recognized or has no effect | Remove and configure the replacement mechanism if any |
| Alias | Old name maps to a new attribute in certain versions | Use the new name and updated config location |
| Ignored in context | Attribute may be valid, yet has no effect under active conditions | Adjust config to match conditions or remove redundant attribute |
| Default changed | Attribute remains supported, but its default value changed | Re-evaluate application behavior before keeping or omitting explicit values |

A configuration that parses cleanly does not guarantee every attribute takes effect as expected. Conversely, an attribute deprecated in Tomcat 8.5 may still run on 8.5. Always verify against the target version's documentation and startup logs.

## 3. Notable changes across versions

The table below summarizes several changes with direct impact on HTTP Connectors. These are key examples to review during configuration migration, not an exhaustive list of every changed attribute.

| Legacy attribute or implementation | Change milestone noted in Tomcat docs | How to handle |
|---|---|---|
| SSL attributes placed directly on Connector such as `keystoreFile`, `keystorePass`, `clientAuth`, `sslProtocol` | Mostly deprecated since Tomcat 8.5; modern config uses `SSLHostConfig` and `Certificate`; Tomcat 10.1 docs no longer list old Connector SSL aliases | Move TLS settings into the appropriate child elements |
| `Http11AprProtocol` / APR/Native HTTP Connector | Deprecated in Tomcat 10.0 and removed starting in Tomcat 10.1 | Choose NIO or NIO2; if OpenSSL is needed, evaluate OpenSSL config for NIO/NIO2 |
| `noCompressionStrongETag` | Deprecated in Tomcat 8.5, removed in Tomcat 10; fixed behavior does not compress resources with strong ETags | Remove old attribute; verify ETag and caching behavior in the app |
| `rejectIllegalHeaderName` | Deprecated in Tomcat 8.5, removed in Tomcat 10; merged into `rejectIllegalHeader` | Use `rejectIllegalHeader` in versions that still support that attribute |
| `sendReasonPhrase` | Deprecated and scheduled for removal in Tomcat 9; reason phrases are no longer sent | Remove attribute and do not rely on reason phrases in clients or tests |
| `allowHostHeaderMismatch` | Present in Tomcat 10.1, removed in Tomcat 11; Tomcat 11 permanently rejects mismatches | Remove attribute and fix clients/proxies to send consistent `Host` |
| `rejectIllegalHeader` | Present in Tomcat 10.1, removed in Tomcat 11; rejecting malformed headers is fixed behavior | Remove attribute in Tomcat 11; fix invalid headers at client/proxy |

These milestones should be read alongside the exact branch documentation. Do not assume an attribute removed in Tomcat 11 was already removed in Tomcat 10.1, or vice versa. <https://tomcat.apache.org/tomcat-8.5-doc/config/http.html> <https://tomcat.apache.org/tomcat-10.0-doc/config/http.html> <https://tomcat.apache.org/tomcat-10.1-doc/config/http.html> <https://tomcat.apache.org/tomcat-11.0-doc/config/http.html>

## 4. Migrating legacy SSL attributes to SSLHostConfig and Certificate

This is the most common change needed in Connector snippets copied from older Tomcat configs. Starting in Tomcat 8.5, most SSL attributes placed directly on the Connector were deprecated. They used to map onto a default `SSLHostConfig` and `Certificate` element. The modern syntax explicitly expresses TLS settings per virtual host/SNI and certificate.

### 4.1. Legacy style example

An older NIO configuration might look like:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    keystoreFile="conf/server.jks"
    keystorePass="changeit"
    keystoreType="JKS"
    keyAlias="tomcat"
    clientAuth="false"
    sslProtocol="TLS" />
```

In Tomcat 8.5, many Connector-level attributes remained as deprecated aliases mapping onto the new structure. Version 8.5 docs listed aliases such as `keystoreFile`, `keystorePass`, `keyAlias`, `clientAuth`, `sslEnabledProtocols`, and `sslProtocol`. When upgrading to newer releases, do not rely on those aliases continuing to exist.

### 4.2. Modern structure example

Move certificate details into `Certificate` inside `SSLHostConfig`:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">
    <SSLHostConfig>
        <Certificate
            certificateKeystoreFile="conf/server.p12"
            certificateKeystorePassword="load-from-secret-store"
            certificateKeystoreType="PKCS12"
            certificateKeyAlias="tomcat" />
    </SSLHostConfig>
</Connector>
```

The paths, passwords, keystore types, and aliases above are illustrative. Substitute your environment's values; production passwords must be managed through secret mechanisms and appropriate file permissions. When serving multiple hostnames/certificates, declare multiple `SSLHostConfig` or `Certificate` elements per SNI rather than cramming everything into Connector attributes.

### 4.3. Common SSL attribute mapping table

| Legacy attribute on Connector | New element/attribute location |
|---|---|
| `keystoreFile` | `Certificate.certificateKeystoreFile` |
| `keystorePass` | `Certificate.certificateKeystorePassword` |
| `keystoreType` | `Certificate.certificateKeystoreType` |
| `keystoreProvider` | `Certificate.certificateKeystoreProvider` |
| `keyAlias` | `Certificate.certificateKeyAlias` |
| `keyPass` | `Certificate.certificateKeyPassword` |
| `clientAuth` | `SSLHostConfig.certificateVerification` |
| `sslEnabledProtocols` | `SSLHostConfig.protocols` |
| `sslProtocol` | `SSLHostConfig.sslProtocol` |
| `ciphers` | `SSLHostConfig.ciphers` |
| `truststoreFile` | `SSLHostConfig.truststoreFile` |
| `truststorePass` | `SSLHostConfig.truststorePassword` |
| `truststoreType` | `SSLHostConfig.truststoreType` |

Trust and certificate attributes can reside on different elements. Check the `SSLHostConfig` and `Certificate` attribute tables for your target version before migrating; not all SSL attributes belong to the same element.

### 4.4. Notes when migrating APR/Native SSL

Legacy APR/Native configurations may use names like `SSLCertificateFile`, `SSLCertificateKeyFile`, `SSLCACertificateFile`, or `SSLCARevocationFile`. Tomcat 8.5 docs list these under deprecated APR/Native aliases mapping onto `SSLHostConfig`/`Certificate` attributes.

Tomcat 10.1 no longer has an APR/Native HTTP Connector. However, that does not mean Tomcat Native/OpenSSL plays no role. NIO and NIO2 can still use JSSE or OpenSSL depending on runtime and configuration. Distinguish the **APR Connector** from the **OpenSSL TLS implementation used with NIO/NIO2**; they are two different things.

## 5. Replacing the APR/Native Connector with NIO or NIO2

In Tomcat 8.5 and 10.0, configs may use `Http11AprProtocol` if APR/Native is installed and enabled. Tomcat 10.0 docs mark the APR/Native HTTP Connector deprecated and state it will be removed in Tomcat 10.1.

Legacy configuration example:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11AprProtocol"
    maxThreads="200"
    maxConnections="10000"
    acceptCount="100" />
```

For Tomcat 10.1 and later, select a Java Connector:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    maxConnections="8192"
    acceptCount="100" />
```

Or use NIO2 if tested:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11Nio2Protocol"
    maxThreads="200"
    maxConnections="8192"
    acceptCount="100" />
```

Do not copy APR-specific parameters over to NIO/NIO2. For example, `deferAccept` and `ipv6v6only` belong to the APR/Native group in Tomcat 8.5 docs; they are not general settings applicable to Java Connectors. If equivalent behavior is needed, look for the corresponding NIO/NIO2, OS, or proxy mechanism.

Another difference is how `protocol="HTTP/1.1"` maps. In Tomcat 8.5, the default had an auto-switch mechanism that could pick NIO or APR/Native depending on native libraries and APR configuration. In Tomcat 10.1, `HTTP/1.1` defaults to Java NIO. If you want an explicit implementation after upgrading, declare the ProtocolHandler class explicitly and check startup logs.

## 6. Distinguishing removed parameters from still-valid ones

A common mistake is deleting every attribute that looks old or renaming an attribute that is still supported. For example, `maxHttpHeaderSize` is still listed in Tomcat 10.1 documentation. It sets the default for both `maxHttpRequestHeaderSize` and `maxHttpResponseHeaderSize`; if you need separate request and response limits, use the two specific attributes.

| Attribute | Status to understand | How to use |
|---|---|---|
| `maxHttpHeaderSize` | Still supported in Tomcat 10.1; provides default for both request/response limits | Keep if you want a shared limit; use separate attributes if splitting them |
| `maxHttpRequestHeaderSize` | Current attribute | Limits request line and request headers |
| `maxHttpResponseHeaderSize` | Current attribute | Limits status line and response headers |
| `URIEncoding` | Still supported; current default is UTF-8 | Set explicitly only when the app requires a non-default encoding and is tested |
| `scheme`, `secure` | Still meaningful in certain configs; ignored when `SSLEnabled="true"` per current docs | Do not use them to override HTTPS state on SSL Connectors |
| `maxThreads` | Still supported, yet ignored if Connector uses an external Executor | When using a shared Executor, configure the thread pool on the Executor |

### 6.1. Header limit example

There is no need to replace `maxHttpHeaderSize` merely because its name contains `HeaderSize`. To cap requests at 16 KiB and responses at 8 KiB, configure explicitly:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxHttpRequestHeaderSize="16384"
    maxHttpResponseHeaderSize="8192" />
```

Before increasing header limits, consider memory impact. Tomcat can allocate buffers sized to configured limits per request processor; oversized limits combined with high concurrency can consume substantial heap.

### 6.2. `maxThreads` example

If a Connector declares `executor="tomcatExecutor"`, thread pool attributes like `maxThreads` and `minSpareThreads` on the Connector do not govern active workers. The thread pool must be configured inside the `Executor` element. Therefore, seeing `maxThreads="500"` on a Connector does not mean 500 workers are actually available if the connector points to another Executor.

## 7. Removed attributes and hardcoded behaviors

Some attributes are no longer needed because Tomcat fixed the behavior to be more consistent or secure.

### 7.1. `rejectIllegalHeaderName` and `rejectIllegalHeader`

In Tomcat 8.5, `rejectIllegalHeaderName` was marked deprecated as an alias for `rejectIllegalHeader`. When moving to Tomcat 10, use `rejectIllegalHeader` if you need to configure this behavior and the target version still supports it.

In Tomcat 11, `rejectIllegalHeader` was removed and rejecting malformed headers became fixed behavior. If a client or reverse proxy sends invalid headers, fix the sender rather than searching for an old Connector attribute to relax validation.

### 7.2. `allowHostHeaderMismatch`

Tomcat 10.1 had `allowHostHeaderMismatch`, defaulting to `false`, to reject requests where the host in the request line differed from the `Host` header. Tomcat 11 removes the attribute and permanently rejects mismatches. If upgrading causes requests to be rejected, inspect proxies, clients, and how they construct request targets/`Host` headers.

### 7.3. `sendReasonPhrase`

`sendReasonPhrase` previously allowed sending a reason phrase in the HTTP status line. Tomcat 8.5 docs marked it deprecated and noted its removal in Tomcat 9. Clients and tests should rely on numeric status codes rather than custom reason phrase strings.

### 7.4. `noCompressionStrongETag`

This attribute previously controlled whether responses with strong ETags were compressed. Tomcat 8.5 docs marked it deprecated and stated that starting in Tomcat 10 the behavior would be fixed: resources with strong ETags are not compressed. When upgrading, inspect cache validators, ETags, and application response compression rather than keeping the removed parameter.

## 8. Defaults can change even when the attribute name remains

A parameter can remain valid while its default value changes across versions. If an old config omitted the attribute, the application may receive new runtime behavior after upgrading.

Examples:

- `maxConnections` for NIO/NIO2 defaulted to 10,000 in Tomcat 8.5 docs; Tomcat 10.1 docs list a default of 8,192.
- `maxParameterCount` defaulted to 10,000 in Tomcat 10.1 docs; Tomcat 11 docs list a default of 1,000.
- `URIEncoding` defaults to UTF-8 in current docs; legacy configs may have explicitly set `ISO-8859-1` to preserve older app behavior.

These default changes can affect concurrent connections, requests carrying many parameters, or URLs with non-ASCII characters. Do not automatically change explicit values before understanding why the legacy config set them. Measure and test before/after behavior on upgrades.

## 9. Auditing `server.xml` before an upgrade

Follow this sequence for each Connector:

1. **Record source and target versions:** pinpoint exact minor/major Tomcat versions, Java runtime, and active Connector implementation.
2. **Back up source config:** preserve `server.xml`, Context descriptors, and related TLS files for comparison/rollback.
3. **Build config from new defaults:** start from the default config bundled with the exact target version as a base.
4. **Inventory active attributes:** list names, values, business rationale, Connector type, and declaration location.
5. **Consult exact target version docs:** classify each attribute as supported, deprecated, removed, alias, ignored, or changed default.
6. **Convert structures:** move SSL into `SSLHostConfig`/`Certificate`, switch APR to NIO/NIO2, and drop removed attributes.
7. **Compare default differences:** pay special attention to timeouts, `maxConnections`, encoding, header/parameter limits, and compression.
8. **Run config validation:** run `configtest` and read full startup logs for invalid attributes, deprecation warnings, keystore errors, or port bind failures.
9. **Test in staging:** verify TLS handshakes, SNI/certificates, URI encoding, request headers, uploads, keep-alive, compression, and proxy behavior.
10. **Confirm live config:** inspect logs, JMX, and actual request behavior; roll out to production only once verified.

Linux config check example:

```bash
"$CATALINA_HOME/bin/catalina.sh" configtest
```

On Windows:

```powershell
& "$env:CATALINA_HOME\bin\catalina.bat" configtest
```

`configtest` is an initial check. It does not replace a test startup, TLS verification, or real request testing. Read logs for warnings about deprecated or unrecognized attributes; some changes may not halt startup immediately yet still prevent the intended configuration from taking effect.

## 10. Verifying behavior after modifying a Connector

Once Tomcat starts cleanly, verify functionality rather than merely checking the Java process.

| Group | Checks |
|---|---|
| ProtocolHandler | Startup logs confirm expected NIO/NIO2 or intended implementation |
| Port and address | Socket listens on expected IP/port; firewall and proxy can connect |
| TLS | Certificate chain, hostname, SNI, TLS version, and ciphers negotiate cleanly |
| HTTP | Status codes, request line, `Host` header, header limits, and keep-alive behave as expected |
| Encoding | URLs with Vietnamese/non-ASCII characters and query strings decode accurately |
| Uploads | Multipart requests, `maxPostSize`, `maxSwallowSize`, and timeouts align |
| Concurrency | `maxThreads`, Executor, `maxConnections`, and `acceptCount` reflect real capacity |
| Proxy | `scheme`, `secure`, `proxyName`/`proxyPort`, or forwarded headers produce accurate URLs/redirects |
| Compression/cache | `Content-Encoding`, `ETag`, and caching behavior match client expectations |

If TLS terminates at a reverse proxy, verify protocols and headers across both hops. For example, clients use HTTPS to the proxy while the proxy connects over HTTP to Tomcat; configure proxy metadata/forwarded headers properly instead of assuming the backend Connector terminates TLS directly.

## 11. Common errors from copying old configurations

**Tomcat fails to start after upgrade:** look for unrecognized attributes, missing ProtocolHandler classes, removed APR Connectors, keystore errors, or invalid XML structure.

**HTTPS stops serving the expected certificate:** config still uses legacy `keystoreFile`/`keystorePass` on the Connector or mixes `SSLHostConfig` with old aliases, causing conflicts. Move to `Certificate` and verify which `SSLHostConfig` matches hostname/SNI.

**HTTP port works while HTTPS fails:** check `SSLEnabled`, nested `SSLHostConfig`, `Certificate`, keystore read permissions, password, TLS provider, and handshake logs.

**Requests with Host headers rejected:** inspect request line, `Host` header, and reverse proxy. Tomcat 11 permanently rejects mismatches; do not look for an old attribute to re-enable them.

**Invalid headers return 400:** check headers sent by clients/proxies. In newer releases, strict enforcement may be hardcoded with no attribute left to relax it.

**App decodes Vietnamese/non-ASCII URLs incorrectly:** compare `URIEncoding`, proxy configuration, percent-encoding, and application encoding. Do not change `URIEncoding` blindly to fix an issue that actually resides in query strings or request bodies.

**Connection counts or load behavior shifts after upgrade:** compare default `maxConnections`, `maxThreads`, `acceptCount`, Executor, and timeouts. An attribute omitted in the old file may pick up a new default in the target version.

**Compression or ETag behaves differently:** review `noCompressionStrongETag`, `compression`, `compressibleMimeType`, sendfile, and cache headers. Do not retain a removed attribute expecting it to still control behavior.

## 12. Lab exercise: migrating a Connector from Tomcat 8.5 to 10.1

Suppose a legacy system runs Tomcat 8.5 with an APR/Native Connector and TLS attributes set directly on the Connector. The goal is migrating to Tomcat 10.1 using NIO and the new TLS structure.

In a lab environment:

1. Save the old `server.xml` and document ProtocolHandler, ports, TLS certificates, ciphers, truststore, client authentication, timeouts, and load limits.
2. Compare the old Connector against Tomcat 8.5 docs to identify deprecated SSL aliases and APR-only attributes.
3. Build a new config starting from Tomcat 10.1's default `server.xml`.
4. Replace `Http11AprProtocol` with `Http11NioProtocol` or `Http11Nio2Protocol`.
5. Move keystore, key alias, truststore, protocols, and client certificate policy into `SSLHostConfig`/`Certificate`.
6. Remove APR-only and removed parameters; re-evaluate `maxConnections`, `maxThreads`, and `acceptCount`.
7. Run `configtest`, start staging, and inspect Connector/TLS logs.
8. Use a browser or `curl -v` to verify certificate, hostname, TLS handshake, and responses.
9. Test Vietnamese/non-ASCII URLs, uploads, large headers, keep-alive, compression, and requests via reverse proxy.
10. Compare throughput, p95/p99 latency, error rate, CPU, heap, and connections against the pre-upgrade baseline.

The lab output should include an old-attribute → new-location mapping table, a list of removed attributes, changed defaults, and test evidence for the new Connector.

## 13. Connector audit checklist

- [ ] Confirmed exact source and target Tomcat versions.
- [ ] Consulted HTTP Connector docs for the exact target version.
- [ ] Checked every attribute: supported, deprecated, removed, alias, ignored, or changed default.
- [ ] Replaced legacy SSL attributes with `SSLHostConfig` and `Certificate`.
- [ ] Replaced APR/Native Connectors if unsupported in the target version.
- [ ] Removed obsolete parameters such as `sendReasonPhrase`, `noCompressionStrongETag`, or behaviors hardcoded in the target version.
- [ ] Verified `maxHttpHeaderSize` and request/response header limits against real requirements.
- [ ] Checked `URIEncoding`, parameter limits, upload limits, and timeouts.
- [ ] Verified Executor, `maxThreads`, `maxConnections`, and `acceptCount`.
- [ ] Ran `configtest`, read startup logs, and tested requests/TLS in staging.
- [ ] Prepared rollback config and benchmark/functional test results before production deployment.

## 14. Conclusion

An old Connector parameter may have been deprecated, removed, turned into an alias, ignored under specific conditions, or remained valid with a changed default. Consequently, you cannot validate a configuration merely by recognizing attribute names or seeing Tomcat start successfully.

When upgrading Tomcat, start from the target version's default configuration, migrate TLS settings to `SSLHostConfig`/`Certificate`, replace APR Connectors with NIO/NIO2 where needed, and verify each attribute against the exact branch documentation. Then confirm logs, TLS, HTTP behavior, encoding, resource limits, and performance in staging. This discipline ensures Connectors continue serving Java web applications as designed after every upgrade.

## References

- [Tomcat 8.5 HTTP Connector](https://tomcat.apache.org/tomcat-8.5-doc/config/http.html)
- [Tomcat 9 HTTP Connector](https://tomcat.apache.org/tomcat-9.0-doc/config/http.html)
- [Tomcat 10.0 HTTP Connector](https://tomcat.apache.org/tomcat-10.0-doc/config/http.html)
- [Tomcat 10.1 HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html)
- [Tomcat 11 HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat Migration Guide](https://tomcat.apache.org/migration)

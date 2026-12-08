# Configuration Parameters Changed, Removed, or Altered in Semantics

When upgrading Apache Tomcat, a `server.xml` configuration may still parse cleanly yet no longer produce the same behavior as the previous version. The causes usually fall into four categories: renamed attributes, changed default values, expanded or narrowed attribute semantics, and removed features or configuration components. If you only check whether Tomcat starts, these differences easily slip through and surface as login failures, upload errors, HTTP 400/403 responses, caching changes, or reverse proxy connection failures.

This lesson explains how to identify and handle those differences when operating Tomcat. The version milestones below are concrete examples documented in Apache Tomcat release documentation. When performing a real upgrade, always compare your exact source and target versions because changes can be introduced in minor patch releases.

## Why Old Configurations Can Change Behavior

Tomcat stores configuration in several places. `conf/server.xml` controls Server, Service, Engine, Host, and Connectors; `conf/context.xml` provides default Context configuration; individual Context files control specific applications; `conf/web.xml` holds web application defaults; and `conf/catalina.properties` along with JVM arguments supply classloader, property, and runtime settings. An upgrade can affect multiple layers at once.

An attribute omitted from XML usually means Tomcat uses the default value of the running version. Thus, if a new release lowers a default from `10000` to `1000`, a configuration file without that attribute automatically adopts the new behavior. Conversely, if the old file explicitly specifies `10000`, that explicit value usually remains in effect and may mask a safer new default. Both cases require deliberate inspection.

Distinguish these four types of changes:

| Change Type | Symptom | Action Required |
|---|---|---|
| Rename or alias | Old name is marked deprecated, new name replaces it | Switch to the new name, identify the last release supporting the old name |
| Default change | XML is unchanged but behavior changes | Compare default values in both versions and test dependent behavior |
| Semantic change | Attribute still exists but scope is broader or different | Read the target version description, test edge cases |
| Removal | Component or attribute is no longer supported | Remove old configuration and move to a supported mechanism |

## Pre-Upgrade Comparison Process

### 1. Lock Down Source Version, Target Version, and Java

Record the full Tomcat version, Java version, connectors in use, native libraries, and application deployment layout. Do not write only `Tomcat 9` or `Tomcat 10`; record the patch number as well, such as a specific `9.0.x`, because default changes can appear between two patches in the same branch.

Check Java requirements before comparing configuration. Tomcat 10.1 requires Java 11 or later; Tomcat 11 requires Java 17 or later. If `CATALINA_HOME` and `CATALINA_BASE` are separated, record both: a new distribution may change sample files in `CATALINA_HOME`, while active configuration still resides in `CATALINA_BASE`.

### 2. Compare Configuration Across the Exact Versions

For upgrades within the same major branch, you can keep the current configuration as a starting point, but you must cross-reference the sample configuration files and migration guide. When moving to another major branch, start from the default configuration of the new version and selectively reapply each verified customization. Apache Tomcat recommends this approach instead of copying the entire old configuration set into a new major branch.

If you have Tomcat's source repository, you can diff the `conf` directory between two tags:

```bash
git diff <old-tag> <new-tag> -- conf/
```

If not using Git, compare the sample files from both distributions and the corresponding migration guides. Focus on `server.xml`, `context.xml`, `web.xml`, `catalina.properties`, individual Context files, and logging configuration. Do not conclude that a configuration is compatible merely because XML parsing succeeds.

### 3. Build an Attribute Inventory Table

For each critical attribute, record its configuration location, current value, source version default, target version default, support status, and related test case. Clearly distinguish explicitly declared values from values inherited from defaults.

Prioritize settings that affect security and protocol boundaries: AJP, bind addresses, HTTP headers, URIs, parameter counts, request sizes, TLS, cookies, sessions, and proxies. Then review settings affecting performance such as thread pools, connection limits, executors, and caches.

### 4. Check Startup Logs and Actual Behavior

Start the target version in a test environment with the migrated configuration. Read all startup logs for unrecognized attributes, deprecation warnings, connectors that fail to initialize, and certificate read errors. Then verify behavior using HTTP requests and the real application. A running process does not prove that every attribute is still taking effect.

## Configuration Changes You Need to Know

### 1. `URIEncoding`: Default UTF-8 Instead of ISO-8859-1

When moving from Tomcat 7 to Tomcat 8.0, the default `URIEncoding` of HTTP and AJP Connectors changed from `ISO-8859-1` to `UTF-8` when strict servlet compliance is disabled. When `org.apache.catalina.STRICT_SERVLET_COMPLIANCE=true`, the default remains `ISO-8859-1` to preserve compatibility behavior.

This attribute controls how Tomcat decodes `%xx` bytes in the URI path and query. It is not the encoding setting for POST form bodies. Consequently, a URL containing Vietnamese diacritics or non-ASCII characters may be decoded differently after an upgrade, whereas POST form data is governed by request body encoding mechanisms.

If the application requires stable behavior, configure it explicitly on the Connector:

```xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    URIEncoding="UTF-8" />
```

Test URLs with accented characters, `%2F`, or percent-encoded characters in both the query string and path. Also verify that the application sets request body encoding at the right time before reading parameters. Do not use `URIEncoding` as a substitute for configuring form encoding.

### 2. AJP: `requiredSecret` Changed to `secret` with Stricter Security Defaults

Starting in Tomcat 8.5.51 and 9.0.31, the AJP Connector introduced several important security changes:

- `requiredSecret` was deprecated and replaced by `secret`.
- The `secretRequired` attribute was added, defaulting to `true`. The Connector will not start without a valid `secret`.
- The default bind address changed to loopback instead of listening on all interfaces.
- The default AJP configuration in `server.xml` is commented out to prevent unintended AJP exposure.
- `allowedRequestAttributesPattern` was added; requests carrying disallowed attributes may return HTTP 403.

An old configuration might look like this:

```xml
<Connector
    protocol="AJP/1.3"
    port="8009"
    requiredSecret="${ajp.secret}" />
```

Switch to the new attribute and explicitly declare the listening address:

```xml
<Connector
    protocol="AJP/1.3"
    address="127.0.0.1"
    port="8009"
    secret="${ajp.secret}"
    secretRequired="true" />
```

`secretRequired="false"` only allows the Connector to start when `secret` is not declared; it does not disable secret validation if `secret` is already configured. When a secret is present, the web server worker must still send the matching value. Only consider omitting a secret on strictly controlled networks inaccessible from untrusted zones. AJP allows deeper access than the HTTP Connector, so bind addresses, firewalls, and network access must be restricted.

If a reverse proxy sends custom request attributes, inventory the exact attribute names needed and configure `allowedRequestAttributesPattern` to allow only those values. Do not open a broad pattern just to clear 403 errors; first identify which request attributes are being sent and what component generates them.

### 3. `maxParameterCount`: Default Reduced from 10,000 to 1,000

Tomcat reduced the default `maxParameterCount` from `10000` to `1000` at the following milestones:

| Branch | Release Introducing New Default |
|---|---|
| Tomcat 9.0.x | 9.0.74 onward |
| Tomcat 10.1.x | 10.1.8 onward |
| Tomcat 11.0.x | 11.0.0-M5 onward |

This attribute limits the number of parameters the container automatically parses from a request. Applications with large forms, long query strings, or many dynamic fields may no longer receive all parameters after upgrading. Common symptoms are missing values, trailing list data not being processed, or parameter-handling errors depending on the version and API.

If the business logic genuinely requires more than 1,000 parameters, set an explicit limit after measuring legitimate requests:

```xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    maxParameterCount="3000" />
```

The number `3000` is only an example; choose a limit based on real requests and resource capacity. Do not set an unlimited value to bypass errors because parameter limits are part of protecting resources against abnormal requests. Test valid requests right at the threshold as well as requests exceeding it.

When moving to Tomcat 11, also note a Jakarta Servlet 6.1 change: parameter-reading methods may throw a runtime exception if parameter parsing fails. `FailedRequestFilter` was removed because the new API allows reporting errors that way. If the application relies on this filter, update error handling at the parameter-reading call sites and return an appropriate response to the client.

### 4. HTTP Header Size: Separate Limits for Request and Response

Newer Tomcat releases add `maxHttpRequestHeaderSize` and `maxHttpResponseHeaderSize` to set separate limits for request and response headers. `maxHttpHeaderSize` still provides the shared default for both; if an individual attribute is omitted, it inherits the shared value. The shared default is 8 KiB.

For example, if the system needs larger request headers due to cookies or tokens, while keeping response headers tightly bounded:

```xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    maxHttpRequestHeaderSize="16384"
    maxHttpResponseHeaderSize="8192" />
```

The request limit is counted in incoming bytes, including the request line, header names, header values, whitespace, and line endings. Increasing the limit can increase memory allocated per request processor; buffers are reused, so consumption must be evaluated against concurrent requests. Before raising the limit, check whether cookies have bloated, proxies are adding duplicate headers, or the application is generating abnormally large tokens.

Test requests with headers near the threshold, responses with many `Set-Cookie` headers, and requests passing through the exact production load balancer/reverse proxy chain. Both sides can have different limits; raising Tomcat's limit will not help if the proxy rejects the request before forwarding.

### 5. HTTP Header Validation: Renamed, Default Changed, and Options Removed

`rejectIllegalHeaderName` was replaced by `rejectIllegalHeader`. In Tomcat 9, the old name is a deprecated alias; the old name was removed starting in Tomcat 10. The new attribute controls whether requests with invalid header names or values are rejected with HTTP 400 or have that header ignored.

Both `rejectIllegalHeader` and `allowHostHeaderMismatch` also underwent default changes. Starting in Tomcat 8.5.100, defaults were tightened: `rejectIllegalHeader=true` and `allowHostHeaderMismatch=false`. By Tomcat 11, both configuration options were removed; behavior is fixed to those values. Therefore, configurations that previously allowed invalid headers or Host header mismatches can no longer rely on these attributes.

In branches that still support these attributes, compatible configuration can be written explicitly:

```xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    rejectIllegalHeader="true"
    allowHostHeaderMismatch="false" />
```

When upgrading to Tomcat 11, remove both removed attributes. If requests are rejected, inspect headers generated by clients, load balancers, or reverse proxies. Fix the source of malformed headers and ensure the Host header is consistent across the request line, proxy, and Tomcat. Do not rely on relaxing the parser to compensate for misconfigured proxies.

### 6. APR Connector: Legacy Component Removed in Tomcat 10.1

The APR Connector was deprecated in Tomcat 10.0 and removed starting in Tomcat 10.1.0-M5. If `server.xml` still declares an APR protocol handler, that configuration must be converted. Tomcat 10.1 uses Java connectors such as NIO or NIO2; using OpenSSL via Tomcat Native must be configured and verified under the current SSL mechanism.

Example explicit HTTP NIO Connector declaration:

```xml
<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8080"
    connectionTimeout="20000" />
```

This is only an example for an HTTP Connector; when migrating TLS, compare `SSLHostConfig`, certificates, protocols/ciphers, and SSL implementation against the target version documentation. Do not assume that changing the protocol handler name preserves all TLS behavior, performance, or native library loading. Starting in Tomcat 10.1.51, Tomcat Native 1.3.x requires at least 1.3.4 and the 2.0.x branch requires at least 2.0.12.

### 7. Cache Header: `Expires` No Longer Added Automatically in One Case

Starting in Tomcat 9.0.51 and Tomcat 10.1.0-M3, when Tomcat adds `Cache-Control: private` due to a `CONFIDENTIAL` transport guarantee, Tomcat no longer automatically adds the `Expires` header as before. Applications that relied on the old `Expires` header to control caching may see browser or proxy behavior change after an upgrade.

If application policy requires disabling caching, set the headers explicitly in the application or a filter:

```java
response.setHeader("Cache-Control", "private, no-store");
response.setDateHeader("Expires", 0);
```

Choose `no-store`, `no-cache`, or `private` according to the system's security and caching requirements. Verify actual responses over both HTTP and HTTPS, especially when TLS terminates at a reverse proxy and Tomcat receives internal requests over HTTP.

## Changes Across Major Version Boundaries

Some differences are not attribute renames in `server.xml`, yet often appear during the same upgrade and can render old configurations unsuitable:

- **Tomcat 9 to Tomcat 10:** primary APIs move from `javax.*` packages to `jakarta.*`. This is an application and library compatibility change that cannot be fixed merely by editing Connector attributes. The application must be recompiled or converted and all dependencies checked.
- **Tomcat 10.0 to 10.1:** Java requirement increases to 11. `JreMemoryLeakPreventionListener` options related to memory leaks that no longer exist on Java 11+ were removed. The APR Connector is also gone in 10.1.
- **Tomcat 10.1 to Tomcat 11:** Java requirement increases to 17; support for running under Java SecurityManager was removed. APIs and components deprecated in 10.1 may be deleted in 11, so audit listener, filter, and custom component configurations using old APIs.

Do not bundle these differences into a single configuration change. Separate upgrading Java, switching to Jakarta APIs, replacing connectors, and updating parameters into distinct test items so the root cause can be isolated when failures occur.

## Practical Scenario: Upgrading a Tomcat 9 Instance to a New Patch

Suppose an existing instance runs Tomcat 9.0.73 with a separate `CATALINA_BASE`, uses an HTTP Connector, AJP connected to an internal web server, and an application accepting forms with many dynamic fields.

**Step 1: Collect running configuration.** Save copies of `server.xml`, `context.xml`, individual Context files, `web.xml`, and JVM options. Record Connectors, bind addresses, ports, request limits, AJP secrets, TLS certificates, and headers sent by the proxy. Record the effective `maxParameterCount`, even if the attribute is currently omitted.

**Step 2: Cross-reference release notes.** For targets from Tomcat 9.0.74 onward, check the reduction of default `maxParameterCount` to 1,000. For AJP from 9.0.31, check `requiredSecret`, `secret`, `secretRequired`, bind address, and request attributes. Read the `conf` diff between the exact two versions in use.

**Step 3: Adjust configuration with justification.** Change `requiredSecret` to `secret`, explicitly set `address` for AJP, and define the request attribute pattern if needed. Set `maxParameterCount` according to the measured maximum valid fields. Keep header limits at needed levels and separate request/response limits when operationally justified.

**Step 4: Run functional and security tests.** Send AJP requests through the actual web server, confirming the secret matches and request attributes are allowed. Submit forms with parameter counts below, at, and above the threshold. Test URLs with UTF-8 characters, large headers, cookies, aborted uploads, redirects, and response `Cache-Control`. Confirm invalid requests are rejected according to policy.

**Step 5: Deploy canary and monitor.** Bring one instance into service first, monitoring HTTP 400/403, parameter parse errors, rejected requests, heap, thread pool, and Connector logs. Compare against pre-upgrade baselines. Only expand rollout once metrics and critical business flows are stable.

**Step 6: Prepare rollback.** Keep the old Tomcat package, matching Java, old configuration, and application artifact recovery steps. Do not apply a converted configuration backward to the old version if it contains attributes the old version does not understand. Rollback must restore runtime, configuration, and application together to a known-working combination.

## Acceptance Checklist

- [ ] Recorded source and target Tomcat, Java, native library, and protocol handler versions.
- [ ] Compared sample configurations of both releases and read the migration guide for each relevant branch.
- [ ] Identified deprecated attributes, aliases, changed defaults, changed semantics, and removed items.
- [ ] Distinguished explicitly declared values from inherited default values.
- [ ] Verified bind address, secret, request attributes, and firewall for AJP.
- [ ] Tested parameter counts, header sizes, URI encoding, and over-limit requests.
- [ ] Verified TLS, certificates, cookies, sessions, and cache headers through the exact proxy path.
- [ ] Read startup logs and confirmed no unrecognized configuration warnings or uninitialized components remain.
- [ ] Executed canary, compared metrics, and prepared synchronized runtime/configuration rollback.

## References

- [Apache Tomcat Migration Guide](https://tomcat.apache.org/migration) — principles for upgrading across major branches and list of version migration guides.
- [Tomcat 8.0 Migration Guide](https://tomcat.apache.org/migration-8.html) — `URIEncoding` default changes and BIO/NIO connectors.
- [Tomcat 9.0 Migration Guide](https://tomcat.apache.org/migration-9) — AJP and `maxParameterCount` changes in the 9.0.x branch.
- [Tomcat 10.1 Migration Guide](https://tomcat.apache.org/migration-10.1.html) — Java 11 requirement, APR Connector, `maxParameterCount`, and changes in the 10.1.x branch.
- [Tomcat 11.0 Migration Guide](https://tomcat.apache.org/migration-11.0.html) — Java 17 requirement, removal of `FailedRequestFilter`, and Servlet API compatibility changes.
- [HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html) — header limits and HTTP Connector attributes.
- [AJP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/ajp.html) — `secret`, `secretRequired`, and `allowedRequestAttributesPattern`.
- [Tomcat 9 Changelog](https://tomcat.apache.org/tomcat-9.0-doc/changelog.html) and [Tomcat 11 Changelog](https://tomcat.apache.org/tomcat-11.0-doc/changelog.html) — specific changes per release.

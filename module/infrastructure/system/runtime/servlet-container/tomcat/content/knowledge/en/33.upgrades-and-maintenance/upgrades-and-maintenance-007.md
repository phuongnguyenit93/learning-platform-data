# Do Not Copy the Entire Old conf Directory to a New Apache Tomcat Version

## 1. Objectives and Configuration Upgrade Principles

When upgrading **Apache Tomcat**, a seemingly quick shortcut is to install the new version and copy the entire `conf` directory from the running version into the new one. This approach can retain outdated settings that are no longer suitable, discard new default settings, and introduce subtle failures: Connectors fail to start, TLS handshakes fail, applications receive incorrect sessions/cookies, classloaders behave unexpectedly, or logging configurations become incompatible.

The `conf` directory holds configuration tied to the **Tomcat version**, **Java runtime**, deployment layout, and system customizations. A new Tomcat release may add attributes, change default values, alter how a component behaves, or remove old settings. Therefore, upgrading properly means starting from the new version's default configuration, identifying customizations that genuinely need to be kept, migrating each change into the new structure, and testing.

This lesson belongs to the **Upgrades and Maintenance** chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module. After this lesson, learners will be able to:

- Explain why the `conf` directory is not an immutable configuration bundle across versions.
- Identify the roles of `server.xml`, `web.xml`, `context.xml`, `catalina.properties`, `logging.properties`, and related files.
- Distinguish default configurations provided by the distribution from system-specific customizations.
- Diff old and new configurations and migrate necessary changes in a controlled manner.
- Manage paths, TLS certificates, secrets, and differences between `CATALINA_HOME` and `CATALINA_BASE`.
- Build a testing, cutover, and rollback plan for a Tomcat upgrade.

The overarching principle is to **preserve the intent of still-needed customizations while using the structure and defaults of the new version as the baseline**. Do not treat every old file as an asset that must be carried over verbatim.

## 2. Why Does Copying the Entire conf Directory Create Risk?

Each Tomcat distribution ships configuration files tailored to that version. During an upgrade, sample files may have changed:

- Added attributes to enable new features or control new behavior.
- Changed defaults to improve security, performance, or compatibility.
- Changed attribute names, data types, scopes, or semantics.
- Removed obsolete components, replacing them with other APIs or settings.
- Updated XML schemas, sample structures, and component declarations.
- Adjusted settings related to the Java runtime required by the new Tomcat version.

If you copy the old `conf` verbatim into the new release, the new vendor-supplied defaults can be overwritten. The system then continues running under old assumptions or starts with an invalid configuration. In some cases, Tomcat still starts yet uses different default values than expected, causing bugs to appear only under load or in rare scenarios.

### 2.1. Common Types of Risk

| Risk | Symptom | Consequence |
|---|---|---|
| Loss of new defaults | New default files are overwritten | Missed security improvements or features |
| Obsolete attributes | Warning logs, parse errors, or component fails to initialize | Tomcat fails to start or setting has no effect |
| Changed default values | Application runs but behaves differently | Timeout, cookie, session, or connection failures |
| Old paths no longer valid | Cannot find keystore, logs, resources, or directories | Connector or app fails to start |
| Duplicate or conflicting settings | Two Connectors, Realms, Valves, or resources declared improperly | Port conflicts or unpredictable behavior |
| Secrets copied over | Passwords, tokens, or private keys carried with old configs | Broader secret exposure and harder rotation |
| Config incompatible with new Java | Classes, APIs, or options no longer compatible | Startup or runtime errors |
| Unreproducible upgrade | Unknown which customizations were retained | Difficult rollback and auditing |

Not every change in default files directly impacts your system. However, without comparing them, operators cannot tell which changes are critical, which are merely examples, and which must be explicitly accepted.

## 3. Understanding Configuration Structure and Ownership

### 3.1. Main Files in conf

| File/Directory | Role | What to Review on Upgrade |
|---|---|---|
| `server.xml` | Configures Server, Service, Engine, Host, Connector, Realm, Valve, Listener, and Resources depending on layout | Connector, TLS, ports, proxy, Host, access log, thread pool, resources |
| `web.xml` | Container-level default deployment descriptor applied to web applications | MIME mappings, welcome files, session config, default servlets/filters, and security constraints |
| `context.xml` | Default Context configuration for applications | Resources, watched resources, cookies, reload, and context attributes |
| `catalina.properties` | System/container properties, package/classloader settings, and scanning behavior | Common loader, shared loader, package lists, JAR scanning |
| `logging.properties` | Tomcat JULI logging configuration | Handlers, levels, formatters, paths, and rotation |
| `tomcat-users.xml` | Users and roles for components like Manager/Host Manager when configured | Admin accounts, roles, and access policy |
| `catalina.policy` | Policy for Java Security Manager in environments/versions still using it | Migrate only if the system actually uses it and the Java/Tomcat version still supports it |
| `Catalina/localhost/*.xml` | Per-application Context descriptors for the common default Host | Context path, Resource, `docBase`, and overrides |
| `jaspic-providers.xml` | JASPIC provider configuration when used by applications | Providers, classpath, and library compatibility |

This list covers common components; not every installation has all files. Exact structure and roles must be checked against the target version's documentation. Do not create a file merely because you saw it in another distribution.

### 3.2. Default Configuration vs. Custom Configuration

Classify each setting before migrating it:

1. **Unmodified defaults:** matches the old sample file and has no custom requirement. Usually let the new version keep its own default.
2. **Still-needed customizations:** intentional changes such as ports, bind addresses, TLS, proxy, access logs, JNDI, or request limits. Migrate selectively and document the rationale.
3. **Obsolete customizations:** settings serving only legacy systems, removed components, or unused features. Do not carry over without a confirmed compatibility requirement.
4. **Customizations of unknown origin:** nobody knows who added them or why. Investigate change history, operational configs, or application owners before deciding.

Do not use "differs from the default file" as an automatic reason to keep a line. A change may have been a temporary workaround from years ago; carrying it verbatim into the new release can preserve a bug or introduce a new risk.

### 3.3. CATALINA_HOME and CATALINA_BASE

Tomcat supports separating:

- `CATALINA_HOME`: directory holding the Tomcat installation/runtime, including distributed binaries and libraries.
- `CATALINA_BASE`: directory holding instance-specific configuration, logs, web applications, work, and data.

Some installations share one HOME across multiple BASE instances. In that model, instance configuration lives under `CATALINA_BASE/conf`. When upgrading the runtime, do not arbitrarily mix old instance config files into the new HOME.

Example:

```text
/opt/tomcat/
├── tomcat-9.0.x/              # Old CATALINA_HOME
├── tomcat-10.1.x/             # New CATALINA_HOME
└── instances/
    └── inventory/             # Instance CATALINA_BASE
        ├── conf/
        ├── logs/
        ├── temp/
        ├── webapps/
        └── work/
```

During an upgrade, you can switch HOME to the new release while keeping BASE, but **`conf` inside BASE must still be reviewed and merged per version**. Keeping BASE intact does not mean keeping every setting verbatim. For other deployment models, verify the exact runtime and instance paths used by inspecting service definitions, environment variables, and process command lines.

## 4. Controlled Configuration Upgrade Process

A practical process consists of the following phases:

```mermaid
flowchart TD
    A["Identify source and target versions"] --> B["Back up and freeze current configuration"]
    B --> C["Prepare default conf of new release"]
    C --> D["Diff each file and classify changes"]
    D --> E["Migrate needed customizations into new structure"]
    E --> F["Verify paths, secrets, and file permissions"]
    F --> G["Validate XML and start staging"]
    G --> H{"Functional and operational tests pass?"}
    H -- "No" --> I["Investigate, fix, or roll back"]
    I --> E
    H -- "Yes" --> J["Approve cutover and deploy"]
    J --> K["Monitor, save configuration, and record evidence"]
```

### 4.1. Record Actual Versions and Running Configuration

Before editing, gather:

- Source and target Tomcat versions, current Java version, and target Java requirement.
- Actual values of `CATALINA_HOME`, `CATALINA_BASE`, environment variables, and command line.
- List of modified config files, Context descriptors, and referenced external paths.
- Ports, Connectors, TLS, proxy, Realm, JNDI, logging, access log, sessions, and resources.
- Service manager configuration, startup options, JVM options, and environment-injected secrets.
- Active health checks, smoke tests, SLOs, and rollback procedures.

Do not assume the file on disk is the one the process reads. A service may run with a different BASE, use a different environment file, or be managed by a container/orchestrator.

### 4.2. Back Up and Create a Restorable Baseline

Back up the entire current configuration, record owner/permissions, and save checksums or commit to version control. Protect backups as sensitive data because they may contain passwords, private key paths, or internal details.

Example on Linux, replacing sample paths with the directories identified in your inventory:

```bash
cp -a /srv/tomcat-instance/conf /secure-backup/conf-before-upgrade
find /srv/tomcat-instance/conf -type f -print0 \
  | sort -z \
  | xargs -0 sha256sum > /secure-backup/conf-before-upgrade.sha256
```

This example illustrates saving a baseline; in production, verify the actual filesystem, ACLs, ownership, and backup policy. Never push backups containing secrets to public repositories.

### 4.3. Install the New Release and Preserve Its Clean conf

Extract/install the new Tomcat release into a separate directory. Keep the `conf` provided by the new distribution intact as the **target baseline**. Do not overwrite this baseline with the entire old directory.

If using a separate `CATALINA_BASE`, create or update BASE in the manner supported by the new Tomcat release and retain its matching default `conf`. You can use a separate staging BASE for testing so the existing instance remains untouched.

Do not pull a random config file from an older or newer version and mix it in. The target configuration must match the exact runtime that will execute.

### 4.4. Diff Each File and Explain Every Change

Compare files with matching roles between the old and new versions, and cross-check against the running configuration. Use text diff, XML-aware diff, or configuration management tools. Do not compare only filenames; some settings are included or referenced from other files.

Example:

```bash
diff -u old-conf/server.xml new-conf/server.xml
diff -u old-conf/web.xml new-conf/web.xml
diff -u old-conf/context.xml new-conf/context.xml
diff -u old-conf/catalina.properties new-conf/catalina.properties
diff -u old-conf/logging.properties new-conf/logging.properties
```

For each difference, answer three questions:

1. Who or which component needs this change?
2. Is it still required on the new version, and is there a new way to configure it?
3. Which test proves that keeping, changing, or removing the setting is correct?

Do not bring over unmodified old files just to "have a complete set." For files without customizations to keep, leaving the new default untouched is cleaner and easier to maintain.

## 5. Migrating Each Type of Configuration

### 5.1. server.xml: Connector, Engine, Host, and Server Components

`server.xml` is usually the most important file because it defines the Server/Service structure and Connectors. When migrating, focus on genuinely customized values:

- Ports, `address`/bind address, protocol handler, and scheme.
- TLS certificate/keystore, alias, protocol/cipher policy, and client authentication if used.
- Proxy attributes such as `proxyName`, `proxyPort`, `scheme`, `secure`, or version-appropriate configuration.
- Connection limits, threads, request body limits, timeouts, and keep-alive.
- Engine/Host, default host, `appBase`, deploy behavior, and Valves.
- Realms, JNDI Resources, naming factories, and resource links.
- `AccessLogValve`, pattern, directory, and rotation.

Migrate these sections into the new `server.xml` structure; do not replace the new file with the old file. Verify every attribute exists and keeps the same semantics in the target version. If an attribute was removed or renamed, look up the replacement in the official migration guide/changelog for that release.

Simple HTTP Connector example (illustrative only, not a complete production config):

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    redirectPort="8443" />
```

When migrating an old Connector, do not copy only lines that look important. Check omitted attributes as well, because the new version may have changed defaults. Verify the Connector starts, binds to the intended interface, and routes requests properly through the proxy path.

### 5.2. TLS and Keystores

TLS is high-risk because configuration can reference keystores, certificate chains, private keys, and passwords. When upgrading:

- Confirm keystore/truststore format, provider, alias, and certificate chain are supported by the new Java/Tomcat.
- Confirm file paths resolve under the actual runtime/BASE; relative paths can change meaning if the working directory differs.
- Confirm the service account has read permission without granting broader access than necessary.
- Check certificate expiration, SAN match for hostnames, and private key match with the certificate.
- Review protocols/ciphers and client authentication against current security policy.
- Pull secrets from a secret manager or secure injection mechanism; avoid hard-coding passwords in committed files.

Do not copy an old keystore into the new `conf` directory merely because an XML path pointed there. You can keep certificates in a dedicated managed location with explicit paths and permissions. When transferring files, use a secure channel, verify checksums, and restrict read access.

After upgrading, test both valid handshakes and invalid certificate/hostname mismatch cases per test policy. An HTTP page loading does not prove the TLS Connector is configured correctly.

### 5.3. web.xml and Default Web Application Settings

`conf/web.xml` applies container-level default settings to web applications. Depending on the version, it may hold servlet mappings, MIME mappings, welcome files, session configuration, error pages, or security constraints.

If the old file was customized, determine which parts are container-wide requirements and which should move into each application's `WEB-INF/web.xml`. Avoid using the global defaults file to patch a problem specific to one WAR.

When migrating:

- Compare default mappings and how applications declare Servlets/JSPs.
- Verify welcome files and MIME types remain appropriate.
- Check session cookies, timeouts, and tracking modes if customized.
- Verify error pages and security constraints do not unexpectedly alter protection scope.
- Do not carry over old default declarations if the new version already provides that behavior or changed how it is configured.

### 5.4. context.xml and Per-Application Context Descriptors

`conf/context.xml` typically provides the default Context for web applications. Per-Host descriptors such as `conf/Catalina/localhost/inventory.xml` can override settings or declare application-specific resources.

Distinguish:

- Settings shared by all applications: consider `conf/context.xml`.
- Settings for one application only: consider the application's Context descriptor or appropriate deployment configuration.
- Settings belonging to the application itself: prefer packaging in the WAR if they should be versioned with the application.

Review `docBase`, Resources, JNDI, watched resources, session cookies, and reload/override attributes. Old absolute paths may point to directories that do not exist in the new environment. Do not move a global Resource into per-app configuration if doing so changes ownership or connection pool lifecycle.

### 5.5. catalina.properties and Classloader/Scanning

`catalina.properties` can affect common/shared loaders, package lists, JAR scanning, and container properties. Changes here can expose or hide libraries from applications or change startup time.

Before migrating:

- Identify which applications/libraries rely on custom classloader paths.
- Check for duplicate libraries across `CATALINA_HOME/lib`, `CATALINA_BASE/lib`, and `WEB-INF/lib`.
- Confirm package/JAR scan lists are still needed on the new version.
- Assess the impact of common/shared loader changes across all webapps sharing the instance.
- Do not add all application libraries to the common classloader just to solve a single WAR's classloading error.

A classloader change can make one application work while breaking another with dependency conflicts. Test multiple webapps in the same Tomcat if they share a runtime.

### 5.6. logging.properties and Access Logs

`logging.properties` configures Tomcat's JULI loggers/handlers; `AccessLogValve` is typically declared in `server.xml` or Host configuration. The two mechanisms are related but do not replace each other.

During upgrade, review:

- Logger names and levels, and which handlers attach to which loggers.
- Formatters, encoding, timestamps, and timezone.
- Log directory, rotation, retention, and service account write permissions.
- Access log pattern, request ID, response status, duration, and bytes.
- Filesystem capacity and external log collectors.

Do not leave all loggers at DEBUG/TRACE in production just to monitor an upgrade; log volume can spike rapidly and hide critical errors. After cutover, verify startup logs, access logs, and application logs all reach their intended destinations.

### 5.7. tomcat-users.xml, Realms, and Admin Accounts

If using Tomcat Manager/Host Manager, review roles, users, and authentication methods. Do not copy old user lists if accounts are no longer needed or secrets have expired. Restrict Manager to management networks, require strong authentication, and enforce least privilege.

A `tomcat-users.xml` missing required users/roles can break automated deployments; conversely, copying the old file can retain high-privilege accounts nobody manages anymore. Maintain ownership, account lifecycles, and secret rotation.

If a Realm reads from LDAP/JDBC or an external system, check URLs, TLS trust, credentials, timeouts, and role mappings. Test successful logins, failed logins, and authorization denials.

### 5.8. catalina.policy and Legacy Security Configuration

Migrate `catalina.policy` only when the runtime actively uses the corresponding Security Manager mechanism and the target Java/Tomcat version still supports it. Java's security model has evolved across releases; do not assume an old policy file still takes effect or remains supported.

If the environment does not use this mechanism, do not copy the old policy just because the file existed in `conf`. Evaluate replacing it with OS permissions, container isolation, secret management, network policies, and proper file permissions.

### 5.9. Distinguishing Config Migration from Application Migration

Migrating `conf` does not automatically migrate WAR source code or dependencies. A major upgrade can simultaneously change Servlet/Jakarta EE versions and minimum Java requirements. For example, Tomcat 10 changes the API namespace from `javax.servlet` to `jakarta.servlet`; a WAR compiled for Tomcat 9 will not run as-is on Tomcat 10.1 by default. Plan application migration, dependency updates, and testing separately, then verify that runtime, configuration, and artifact work together.

Do not try to fix namespace or API errors by dropping random JARs into `CATALINA_HOME/lib` or editing `server.xml`. Those are application compatibility issues requiring source, library, and build pipeline updates.

## 6. Paths, Environment Variables, and Permissions

Many post-upgrade errors stem from relative paths or working directory assumptions. Explicitly document:

- Which config files are being read from `CATALINA_BASE`.
- Paths for logs, temp, work, `appBase`, `docBase`, and keystores.
- Environment variables passed to the process by the service manager.
- User/group running Tomcat and read/write permissions on each directory.
- Mounts, symlinks, volumes, and path differences between old and new hosts.

Prefer explicit, stable paths managed per environment. Avoid hard-coding developer machine paths or symlinks pointing into the old installation directory after the old version is removed.

Example check on Linux (replace sample paths with your actual BASE):

```bash
id
ls -ld /srv/tomcat-instance /srv/tomcat-instance/conf /srv/tomcat-instance/logs
find /srv/tomcat-instance/conf -type f -print
```

Run checks as the actual Tomcat user/service account. An admin account might read files that the service account cannot access. Cross-check the process environment and command line to confirm which HOME and BASE the service actually uses.

## 7. Managing Secrets and Certificates During Upgrade

Configuration files may contain or reference:

- Passwords for JNDI Resources, JDBC pools, LDAP, or SMTP.
- Manager users/roles.
- Keystore/truststore passwords, private keys, and certificates.
- Tokens or credentials for logging/monitoring systems.

When backing up, diffing, or reviewing configurations, avoid exposing plaintext secrets in CI logs, pull requests, or docs. Use environment variables, secret stores, tightly permissioned mounted files, or platform-supported credential injection. Ensure reference syntax works with how Tomcat/the application reads configuration; do not assume every XML attribute automatically expands environment variables.

If an old secret must be retained for rollback, store it in a secret vault with explicit permissions and expiration. If exposed in a repository/log or copied outside trusted boundaries, rotate it per security policy. Deleting a backup file does not replace rotating a leaked secret.

## 8. Repeatable Configuration Comparison

### 8.1. Create an Inventory Table

Before merging, build a catalog:

| File | Customized? | Owner | Purpose | Decision |
|---|---|---|---|---|
| server.xml | Yes | Platform | HTTP/HTTPS Connectors and proxy | Migrate selectively |
| context.xml | Yes | Platform | Shared JNDI Resource | Assess compatibility |
| Catalina/localhost/inventory.xml | Yes | App team | App-specific Resource | Migrate and test WAR |
| logging.properties | Yes | Operations | JULI handlers | Merge into new format |
| tomcat-users.xml | Yes | Security/Platform | Manager account | Audit users/roles |
| catalina.properties | No | Platform | Unmodified defaults | Keep new version |

This is an example table. Real inventories must come from the running instance configuration and actual owners.

### 8.2. Use Diff and Version Control

A straightforward approach:

```bash
diff -u old-conf/server.xml new-conf/server.xml
diff -u old-conf/web.xml new-conf/web.xml
diff -u old-conf/context.xml new-conf/context.xml
diff -u old-conf/catalina.properties new-conf/catalina.properties
diff -u old-conf/logging.properties new-conf/logging.properties
```

For XML, use structure-aware tools to separate ordering/formatting changes from value changes. Even when a diff tool highlights differences, a person who understands the functionality must confirm keep/drop decisions.

Store merged configs in private version control or an access-controlled configuration management system. Each commit should record:

- Source and target Tomcat versions.
- Changed files/settings.
- Reason and owner.
- Tests executed and results.
- Rollback procedure.

Never commit real passwords, private keys, or secrets. If templates are needed, use explicit placeholders and document the secret injection mechanism.

### 8.3. Merge Decision Example

Suppose the old `server.xml` has a Connector:

```xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    URIEncoding="UTF-8"
    connectionTimeout="20000" />
```

The new version has a different sample structure and adds new attributes. Do not replace the new file with the old snippet. Determine which requirements still apply:

- Is port 8080 still the desired port?
- Is the old protocol handler still appropriate?
- Is URI encoding now default, or must it remain explicit for compatibility?
- Is the timeout appropriate for current proxies and SLAs?
- Are there body, thread, or TLS limits to configure under the new version?

Then add only the confirmed settings onto the new version's Connector. This illustrative example does not imply every attribute must be explicitly declared; consult target version documentation to decide.

## 9. Pre-Startup Validation

No single XML validation command proves an entire Tomcat configuration is valid. Combine multiple verification layers:

1. Check XML well-formedness and encoding.
2. Check structure and attributes against the target Tomcat version.
3. Verify referenced files, keystores, and secrets exist and are readable by the service account.
4. Confirm ports are not occupied by another process.
5. Start staging using the exact planned Java, HOME, BASE, and service definition.
6. Read all startup logs for warnings, unrecognized properties, uninitialized resources, and TLS errors.
7. Test health endpoints, WAR deployment, JNDI, authentication, logging, and downstream connections.

An XML parser only verifies XML syntax. It does not confirm Connector attributes are valid, keystore passwords are right, or JNDI Resources can connect.

Example checking XML well-formedness with Python available on an ops host:

```bash
python -c "import xml.etree.ElementTree as E; E.parse('conf/server.xml'); print('XML OK')"
```

This checks only that the XML parses, not schema validity or Tomcat config correctness. Check other XML files similarly, then start target Tomcat in staging.

### 9.1. Verifying TLS and Networking

After staging starts:

```bash
curl -vk https://127.0.0.1:8443/
```

The `-k` flag is only useful for initial diagnostics because it skips certificate verification; never use it as a final PASS criterion. Verify hostname/SAN and trust chain using the real hostname and proper CA configuration. Use `openssl s_client` or equivalent tools to inspect the certificate chain, protocol, and handshake when needed.

Check ports using OS tools, confirming Connectors bind to the right addresses and firewalls/load balancers route to the new instance. A Connector starting on loopback when production requires a different interface will still make the service unreachable.

## 10. Post-Upgrade Functional and Operational Testing

Testing must not stop at the home page. Tomcat configuration governs many shared behaviors:

| Area | Checks |
|---|---|
| Connector/HTTP | Ports, bind addresses, HTTP methods, keep-alive, redirects, and timeouts |
| TLS | Handshake, certificate chain, hostname, protocols, and client auth if used |
| Virtual host/proxy | Host routing, forwarded headers, context prefix, and remote IP |
| WAR/context | Deploy, undeploy, reload, context path, and startup listeners |
| Servlet/JSP | Mappings, welcome files, error pages, and encoding |
| Session/cookie | Cookie name/path/domain, `Secure`, `HttpOnly`, `SameSite`, and timeout |
| JNDI/resource | Datasource, pool, transactions, credentials, and connection cleanup |
| Authentication | Realm, LDAP/JDBC, role mappings, and access control |
| Logging | Catalina log, application log, access log, rotation, and collector |
| Classloader/scanning | Dependency visibility, startup time, JAR scan, and leak warnings |
| Shutdown | Graceful stop, thread cleanup, and JVM exit time |
| Capacity | Thread pool, connections, memory, file descriptors, and response latency |

Compare against the pre-upgrade baseline using identical tests, data, and load. If default behavior changed, document whether the change is acceptable or requires compatibility configuration.

### 10.1. Smoke Test Examples

```bash
curl -fsS http://127.0.0.1:8080/inventory/health
curl -fsS https://inventory.example.test/inventory/api/health
curl -sS -o /dev/null https://inventory.example.test/inventory/assets/app.css
```

Replace URLs with real endpoints. Do not skip certificate verification in formal TLS tests; configure the proper trust store or CA to validate certificates. Check status codes, bodies, response headers, and logs—not just command exit codes.

## 11. Cutover and Rollback Plan

### 11.1. Before Cutover

- Complete staging validation with the exact planned artifact, configuration, and Java version.
- Save backups of old configuration, old artifact, service definition, and recoverable data.
- Confirm database/schema compatibility and application migration are covered in separate plans.
- Prepare health checks, smoke tests, metrics, log dashboards, and assigned owners.
- Confirm rollback can be executed within the allowed window and does not depend on an irrecoverably changed secret.

### 11.2. Deployment

A low-risk approach runs the new instance in parallel on a separate port/host, runs internal checks, and then shifts traffic. Where infrastructure does not support blue/green, use a maintenance window and drain requests before stopping the old instance.

During cutover, monitor:

- Startup/deployment errors and warnings.
- HTTP 4xx/5xx rates, latency, connection resets, and timeouts.
- TLS handshakes and authentication errors.
- JNDI/database pools and downstream connections.
- Heap, GC, thread count, and open file descriptors.
- Access logs and application logs.

### 11.3. Rollback Triggers

Roll back when predefined conditions occur, such as:

- New Tomcat fails to start stably or fails to deploy the application.
- TLS, authentication, JNDI, or critical routes fail.
- 5xx/timeout rates exceed thresholds or latency breaches SLOs.
- Logs show misconfigurations impacting data or security.
- Smoke tests cannot pass within the cutover window.

Rollback must restore **runtime, configuration, artifact, and service definition** together to a known-working combination. Do not merely repoint the HOME symlink to the old version while leaving a `conf` edited for the new version. Watch for database or data migrations that complicate rollback; handle them via a dedicated data compatibility plan.

## 12. Common Configuration Upgrade Mistakes

**Overwriting the new `server.xml` with the old `server.xml`.** This can drop new attributes, preserve obsolete settings, and obscure differences. Merge customized Connectors/Hosts/Resources into the target file.

**Keeping the entire `context.xml` because of one needed JNDI Resource.** That Resource may need migrating, while other defaults may no longer fit. Isolate each declaration and verify its scope.

**Changing `CATALINA_HOME` while forgetting `CATALINA_BASE`.** The service keeps reading the old instance configuration or an unexpected BASE. Inspect process environment and command line.

**Copying the keystore into the new `conf` and committing the password too.** Secrets get duplicated and exposure widens. Manage certificates and passwords separately, tighten permissions, and rotate as needed.

**Putting all libraries into the common loader to fix `ClassNotFoundException`.** This can cause conflicts across WARs. Identify the dependency owner and appropriate classloader.

**Checking only whether Tomcat starts.** Startup success does not prove TLS, JNDI, sessions, logging, proxy, and shutdown work. Use a smoke test matrix.

**Using configs from an intermediate version rather than the exact target.** Sample files and attributes must match the exact target runtime; cross-reference migration notes for every version hop.

**Unsynchronized rollback.** Running the old runtime with new configs or vice versa can keep failing. Stage a verified runtime/config/artifact bundle to roll back together.

## 13. conf Upgrade Checklist

| Item | Verification Question |
|---|---|
| Versions | Are source and target Tomcat/Java versions explicitly identified? |
| Runtime paths | Are actual HOME, BASE, and service paths known? |
| Backups | Are `conf`, permissions, owners, and baseline stored securely? |
| Defaults | Is the new release's default `conf` preserved as the base? |
| Diffs | Is every difference classified with an owner and rationale? |
| `server.xml` | Are Connectors, TLS, Hosts, Valves, Realms, and Resources reviewed? |
| `web.xml`/`context` | Are global and per-app settings scoped properly? |
| Classloaders | Do common/shared loaders and scanning avoid conflicts? |
| Logging | Do handlers, access logs, paths, rotation, and collectors work? |
| Secrets | Are passwords/private keys kept out of commits and uncontrolled copies? |
| Permissions | Does the service account have proper read/write access to files/directories? |
| Staging | Does staging start with the exact target runtime/config/artifact? |
| Regression | Are APIs, TLS, sessions, JNDI, logging, and shutdown tested? |
| Rollback | Can runtime, config, artifact, and service be restored together? |

## 14. Hands-On Exercise

**Scenario:** A Tomcat instance runs the `inventory.war` application. The system is preparing to upgrade from an older Tomcat release to an organization-approved target release. The instance currently has customized HTTP/HTTPS Connectors, access logs, a JNDI datasource, and a context path.

Perform in a lab environment:

1. Record the Tomcat version, Java, `CATALINA_HOME`, `CATALINA_BASE`, and service definition.
2. Back up the current `conf`, record checksums, and inventory customized files/settings.
3. Install the target Tomcat separately, keeping its default `conf` intact.
4. Diff relevant files; tabulate each change with old value, new value, rationale, owner, and decision.
5. Migrate required Connector, TLS, JNDI, and logging settings into the new structure; check paths and secrets.
6. Start staging with the right Java and BASE; read logs and verify ports, TLS, context, datasource, and access logs.
7. Run smoke/regression tests, and test graceful shutdown and redeployment.
8. Simulate a config error in staging to practice rollback; verify the old bundle works with the old config.

Decision log template:

| File/Setting | Source Value | Target Default | Decision | Rationale/Test |
|---|---|---|---|---|
| `server.xml` / port | 8080 | New sample value | Keep 8080 | Port used by upstream proxy |
| `server.xml` / TLS | Legacy keystore | New sample TLS Connector | Migrate with adjustments | Verify cert and handshake |
| `context.xml` / JNDI | `inventory` datasource | Not declared | Migrate resource | Test borrowing connection and querying |
| `logging.properties` | Custom handler | New handler | Merge selectively | Test logging and rotation |
| `catalina.properties` | Unmodified | New default | Keep new default | No custom dependencies |

Values in this table are illustrative, not universal configurations. Mark items complete only with real results and log/test evidence.

## 15. Completion Criteria

A configuration upgrade is ready when:

- Exact source/target versions, Java runtime, and active instance configuration are identified.
- The new version's default `conf` is preserved as the baseline and only still-needed customizations are migrated.
- Every change has a rationale, owner, scope, and corresponding test.
- `server.xml`, context/web defaults, classloaders, logging, TLS, Realms, and resources are reviewed according to actual usage.
- Paths, permissions, secrets, and certificates fit the new environment.
- Staging Tomcat starts cleanly, deploys the WAR, and passes smoke/regression tests.
- Graceful shutdown and rollback have been rehearsed.
- Merged configurations are versioned, backed up, and reproducible.

Upgrading Tomcat is an opportunity to review running configuration and eliminate unnecessary customizations. Using the new configuration set as your foundation, migrating each change intentionally, and validating in staging lets the system benefit from new release improvements while preserving verified operational requirements.

# Pre-Deployment Configuration Validation

Tomcat configuration determines how the JVM launches, Connectors accept requests, Hosts select applications, Contexts create resources, and applications connect to external services. A syntactically valid XML file can still contain conflicting ports, nonexistent paths, invalid TLS certificates, mismatched JNDI Resources, or parameters incompatible with the running Tomcat version.

Therefore, before each deployment, configuration must be validated across multiple layers: version and runtime environment, syntax and configuration semantics, access permissions, connectivity to dependent services, followed by a trial startup and live request checks. This workflow catches errors before changes impact production.

## 1. Categorizing Configurations to Validate

A Tomcat instance typically receives configuration from many locations. Do not inspect only `server.xml` and conclude the entire system is ready.

| Configuration source | Items to check |
|---|---|
| `$CATALINA_BASE/conf/server.xml` | Server, Service, Connector, Engine, Host, ports, TLS, AJP, shutdown port |
| `$CATALINA_BASE/conf/web.xml` | Default web application settings, MIME types, sessions, and default servlets |
| `$CATALINA_BASE/conf/context.xml` | Default Context, Resources, and globally applied settings |
| `$CATALINA_BASE/conf/Catalina/localhost/*.xml` | Per-application external Context descriptors |
| `WEB-INF/web.xml` | Application Servlets, Filters, listeners, security constraints, and `resource-ref` |
| `META-INF/context.xml` | Packaged Context descriptor, if used by the deployment approach |
| `$CATALINA_BASE/conf/logging.properties` | Handlers, log levels, paths, and logging policies |
| `bin/setenv.sh` or `bin/setenv.bat` | JVM options, `CATALINA_OPTS`, `JAVA_OPTS`, and environment variables |
| systemd or Windows Service | Service account, environment, working directory, Java executable, and service flags |
| External application config files | Databases, message brokers, API endpoints, keystores, and secrets |

Some values are supplied via system properties or property source mechanisms. Identify the final values Tomcat receives at runtime. Values in a file may differ from actual runtime values if the service loads an environment file, systemd drop-in, launch script, or separate JVM arguments.

## 2. Confirming Tomcat and Java Versions

Before modifying configuration, confirm the exact Tomcat version, Java runtime, and application version. Supported attributes or components can change between Tomcat branches.

On Linux:

```bash
export CATALINA_HOME=/opt/apache-tomcat
export CATALINA_BASE=/srv/tomcat/instance1

java -version
"$CATALINA_HOME/bin/catalina.sh" version
```

On Windows PowerShell:

```powershell
$env:CATALINA_HOME = 'C:\Tomcat\home'
$env:CATALINA_BASE = 'D:\Tomcat\instance1'

java -version
& "$env:CATALINA_HOME\bin\catalina.bat" version
```

Cross-check the following:

- Are the Tomcat and Java versions within each other's supported compatibility matrix?
- Is the application compiled and packaged for the matching Servlet/Jakarta version?
- Are the JDBC driver, logging libraries, and integration libraries compatible?
- Does `JAVA_HOME` or the service's Java executable point to the intended JDK/JRE?
- Does the JVM have sufficient memory and required flags such as heap, encoding, and timezone?

Specifically, Tomcat 10 and above migrated the Servlet API from the `javax.servlet` namespace to `jakarta.servlet`. Applications compiled for the old namespace cannot run as-is on newer Tomcat merely by editing configuration; check compatibility or perform application migration.

## 3. Checking XML Structure and File Paths

XML configuration files must be valid before Tomcat can read them. Common mistakes include mismatched closing tags, misplaced attributes, unmatched quotes, unescaped special characters, and paths pointing to nonexistent files.

You can use `xmllint` to check well-formed XML:

```bash
xmllint --noout "$CATALINA_BASE/conf/server.xml"
xmllint --noout "$CATALINA_BASE/conf/web.xml"
xmllint --noout "$CATALINA_BASE/conf/context.xml"
```

This command checks XML syntax parsing. It does not validate whether every attribute is meaningful in Tomcat, check all application deployment constraints, or replace container initialization. To validate against a DTD or XML Schema, use the exact definition matching the version and file type; do not use another version's schema to validate current configuration.

If `xmllint` is unavailable, use an IDE's XML parser or an equivalent XML validation tool. Afterward, still run Tomcat's configuration check.

### Checking Paths and Permissions

Verify that paths referenced in configuration actually exist and the service account has required permissions:

- Configuration files and included files are readable.
- Keystores, truststores, and secret files exist and are readable by the Tomcat account.
- `appBase`, Context directories, and WARs are in the right locations.
- `logs`, `temp`, and `work` directories have write permissions.
- Log paths do not point to full partitions or unmounted locations.
- Relative paths resolve against the expected instance and working directory.

On Linux:

```bash
test -r "$CATALINA_BASE/conf/server.xml"
test -r "$CATALINA_BASE/conf/web.xml"
test -w "$CATALINA_BASE/logs"
test -w "$CATALINA_BASE/temp"
test -w "$CATALINA_BASE/work"

namei -l "$CATALINA_BASE/conf/server.xml"
df -h "$CATALINA_BASE"
```

Run `test` commands under the service identity to reflect real permissions. Running as root may make every file appear accessible while the Tomcat account is actually denied.

## 4. Running Tomcat's configtest

Tomcat provides the `configtest` command in `catalina.sh` and `catalina.bat`. This command verifies loading and initializing container configuration without replacing a full application deployment.

On Linux:

```bash
export CATALINA_HOME=/opt/apache-tomcat
export CATALINA_BASE=/srv/tomcat/instance1

"$CATALINA_HOME/bin/catalina.sh" configtest
```

On Windows:

```powershell
$env:CATALINA_HOME = 'C:\Tomcat\home'
$env:CATALINA_BASE = 'D:\Tomcat\instance1'

& "$env:CATALINA_HOME\bin\catalina.bat" configtest
if ($LASTEXITCODE -ne 0) {
    throw 'Tomcat configtest failed'
}
```

When successful, output typically displays environment information and confirms the check completed. When failing, read the error messages to locate the offending file, configuration line, or component.

Note: running commands from a terminal does not automatically load the full environment of systemd or a Windows Service. If the service uses `EnvironmentFile`, a service wrapper, `setenv.sh`, or custom JVM arguments, inspect those values and replicate an equivalent environment when testing. Avoid passing passwords or tokens directly on the command line where they can appear in process lists or shell history.

`configtest` does not prove the application deployed successfully, the database is reachable, health endpoints return expected responses, or all production requests work. Runtime checks remain mandatory.

## 5. Checking Connector Configuration and Network Ports

Connectors determine how Tomcat receives connections. Prior to deployment, verify every Connector in `server.xml`:

| Item | Question to confirm |
|---|---|
| Protocol | Does the Connector use HTTP/1.1, HTTP/2, or AJP matching the architecture? |
| Port | Is the port part of the network plan and free from other processes? |
| Address | Does the Connector bind to the required interface? |
| Connection limits | Do `maxConnections`, `maxThreads`, and `acceptCount` match available resources? |
| Proxy settings | Do `proxyName`, `proxyPort`, `scheme`, and `secure` accurately reflect the reverse proxy? |
| Timeout | Are connection timeout, keep-alive, and related timeouts set appropriately? |
| AJP | If AJP is enabled, are a secret and proper network restrictions configured? |

Check ports currently in use before restarting.

Linux:

```bash
ss -ltnp
```

Windows PowerShell:

```powershell
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

If a port is already used by another process, Tomcat may fail to initialize the Connector and not serve requests on that port. Do not just change the port to dodge the error without checking firewalls, reverse proxies, health checks, and client configurations.

If the TCP shutdown port is unnecessary, consider disabling the shutdown listener via appropriate `Server` element configuration per your Tomcat version's documentation. If using AJP, keep the connector on an internal network, restrict access sources, and configure a secret; never expose AJP publicly to the Internet.

## 6. Checking TLS and Certificates

If a Connector or reverse proxy terminates TLS, verify:

- Keystore/truststore paths are valid and the process account has read permissions.
- Passwords come from an appropriate secret source, not written into Git or logs.
- Certificates are unexpired and include domain names in Subject Alternative Name (SAN).
- The certificate chain is complete and clients trust the issuing CA.
- SNI selects the right certificate configuration when serving multiple hostnames.
- TLS versions and cipher suites comply with system security policy.
- If TLS terminates at a reverse proxy, scheme/secure state is forwarded to Tomcat via a trusted mechanism.

TLS configuration syntax has evolved across Tomcat versions. Match `SSLHostConfig`, `Certificate`, and Connector settings against documentation for the exact installed version. Do not copy an entire TLS configuration from another version without verifying supported attributes.

You can inspect certificates and SNI with OpenSSL:

```bash
openssl s_client \
  -connect app.example.com:8443 \
  -servername app.example.com \
  -showcerts
```

Test HTTPS with curl:

```bash
curl --fail --show-error https://app.example.com/health
```

Do not use flags that bypass certificate verification in acceptance tests. If a certificate is untrusted, fix the trust chain or truststore instead of hiding the error.

## 7. Checking Engine, Host, and Context

After the Connector, requests pass to the Engine and Host. Check:

- `defaultHost` points to a declared Host.
- `Host` names and `Alias` entries match hostnames sent by the proxy or clients.
- Each Host has the right `appBase` and the directory exists.
- Context paths do not conflict with the intended URL structure.
- Context descriptors do not declare wrong Resources, Valves, or parameters.
- WAR filenames and context paths match the URLs used by clients.
- The default Host does not accidentally serve administrative applications when receiving unrecognized hostnames.

For example, if an application is deployed as `orders.war`, the default context path is usually `/orders`. If the application is required at root, configure or name the artifact per the corresponding deployment rule, such as `ROOT.war`.

You can test `Host` header routing by sending requests to the test address:

```bash
curl -i -H "Host: shop.example.com" http://127.0.0.1:8080/
curl -i -H "Host: admin.example.com" http://127.0.0.1:8080/
curl -i -H "Host: unknown.example.com" http://127.0.0.1:8080/
```

Requests with an unknown hostname confirm `defaultHost` behavior. For sensitive applications, design the proxy or application policy to reject unauthorized hostnames.

## 8. Checking JNDI Resources and Dependent Services

Many Tomcat applications retrieve DataSources or other resources via JNDI. Configuration validation must cover both container and application.

For a DataSource, confirm:

- The Resource name in Context matches what the application looks up, typically `java:comp/env/jdbc/OrdersDB`.
- The JDBC driver is compatible with the database and Java version in use.
- The driver resides in a ClassLoader scope accessible to where the DataSource is created.
- Database URL, username, secret, and TLS settings are accurate.
- Pool size does not exceed the database's connection limit across all Tomcat instances combined.
- Validation, timeouts, idle eviction, and broken-connection policies are appropriate.
- Firewalls, DNS, and routing allow Tomcat to reach the database.

Example Resource declaration in Context:

```xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="orders_app"
        password="REPLACE_WITH_SECRET_SOURCE"
        maxActive="40"
        maxIdle="10"
        maxWait="10000" />
</Context>
```

This is an illustrative example using Tomcat JDBC Pool (`DataSourceFactory`): `maxActive` is maximum active connections, `maxIdle` is maximum idle connections, and `maxWait` is wait time to borrow a connection in milliseconds. If using DBCP or another implementation, factory names and pool attributes may differ. In production, passwords must come from a secret management mechanism or controlled property source, never stored as real values in sample files or repositories.

Inside the application, `resource-ref` in `WEB-INF/web.xml` and the JNDI lookup name must align. If the application uses the `jakarta` namespace, verify descriptors and libraries match the corresponding Servlet/Jakarta version.

Beyond databases, verify DNS resolution and connectivity to message brokers, external HTTP services, SMTP, and storage systems. XML-valid configuration does not prove those services are ready.

## 9. Checking Logging and Observability

A deployment must ensure logs are written to the right place with sufficient detail for investigation:

- `logging.properties` references valid handlers and formatters.
- Log paths exist and the service account has write permissions.
- Log levels are appropriate; production does not leave broad `DEBUG`/`TRACE` enabled.
- Rotation, retention, and log forwarding to a centralized system are configured.
- Passwords, tokens, session IDs, or sensitive personal data are not logged.
- Access logs contain fields needed to investigate requests, status codes, and processing duration.

Check disk space and `logs` directory permissions before deploying. If logs write to a full partition, Tomcat or the application can fail to log, degrading observability or impacting other operations.

If using JMX, verify endpoints, authentication, TLS, and firewall rules. Never expose unauthenticated JMX to public networks.

## 10. Pre-Deployment Security Checks

Use the following checklist to review sensitive configuration points:

| Area | What to verify |
|---|---|
| Service account | Tomcat runs under a dedicated non-administrative account |
| Shutdown | Shutdown port is not exposed to untrusted networks |
| AJP | Disabled if unused; if used, has a secret and interface/firewall restrictions |
| TLS | Valid domain certificates, trust chain, and appropriate TLS/ciphers |
| Manager/Host Manager | Not deployed if unneeded; if needed, restricted access and strong authentication |
| Default Host | Does not serve sensitive applications for unrecognized hostnames |
| HTTP headers | Proxy and application process `Host`/`Forwarded` headers only from trusted sources |
| Secrets | No passwords or private keys in Git, logs, or WARs |
| File permissions | Configuration and artifacts cannot be altered inadvertently by the runtime account |
| Error pages | Do not leak stack traces, internal paths, or unnecessary version details |
| Session | Cookies have `Secure`/`HttpOnly` and `SameSite` policy matching the access model |

Do not blindly apply one configuration value across all versions or architectures. Compare against your organization's security baseline and the exact version's Tomcat documentation.

## 11. Checking Service Configuration and JVM

Configuration in a terminal can differ from what the actual service uses. Inspect the systemd unit:

```bash
systemctl cat tomcat
systemctl show tomcat -p User -p Group -p FragmentPath
```

View recent logs:

```bash
journalctl -u tomcat -n 100 --no-pager
```

Do not print the entire environment to shared logs if it may contain secrets. Inspect critical values in a masked way or strip sensitive values.

On Windows, inspect service identity:

```powershell
Get-CimInstance Win32_Service -Filter "Name='Tomcat10'" |
  Select-Object Name, StartName, State, PathName
```

Substitute the actual service name. Confirm the Java executable, JVM flags, `CATALINA_HOME`, `CATALINA_BASE`, working directory, and service account match the tested environment.

Inspect JVM parameters such as:

- `-Xms` and `-Xmx` sized for host memory and instance count.
- Garbage collector and GC logging per operational standards.
- Encoding and timezone if the application depends on them.
- Truststore, keystore, and system properties.
- JMX or remote debugging settings if present; administrative endpoints must be secured and disabled when unneeded.

## 12. Validating in a Staging Environment

After static checks and `configtest`, deploy the configuration to staging matching production's Tomcat version, Java version, OS, and environment structure as closely as possible.

A staging workflow may include:

1. Provision an instance from the same Tomcat installation or version-pinned image.
2. Load the planned configuration and test secrets.
3. Verify directory permissions under the service account.
4. Run `configtest`.
5. Deploy the WAR and monitor startup logs.
6. Verify Connector, TLS, Host, Context, and JNDI.
7. Call health endpoints and key APIs.
8. Exercise core business flows, including data reads/writes and dependent calls.
9. Inspect logs, metrics, thread pools, database pools, and anomalies.
10. Record the accepted configuration version.

Staging should use environment-appropriate secrets and data. Do not copy sensitive production data into staging without proper protection and anonymization procedures.

## 13. Post-Deployment Smoke Tests

Smoke tests are a brief suite of checks confirming basic service operation after deployment. They do not replace full functional testing, but must exercise critical request paths.

Examples:

```bash
# Check health endpoint
curl --fail --show-error http://127.0.0.1:8080/health

# Check domain via reverse proxy
curl --fail --show-error https://shop.example.com/health

# Check response headers and status
curl -i https://shop.example.com/
```

Post-deploy checklist:

| Check | Expected outcome |
|---|---|
| Service process | JVM runs under the right account |
| Connector | Ports listen on the expected interfaces and ports |
| TLS | Certificate matches hostname and clients validate it |
| Host routing | Domains route to the right Host |
| Context | Primary URLs map to the right applications |
| Health endpoint | Returns success status without reporting dependency failures |
| JNDI/database | Application acquires the Resource and executes a test query |
| Logging | Access logs and application logs are produced |
| Error rate | No abnormal spike in errors |
| Resource usage | Heap, threads, CPU, file descriptors, and connection pools within thresholds |

A good health endpoint should distinguish process liveness from service readiness. If the database is a mandatory dependency, readiness can run a lightweight connection check; avoid heavy queries or calling too many services on every load balancer probe.

## 14. Change Management and Rollback Plan

Production configuration should be managed like source code:

- Store configuration files in version control or a controlled configuration management system.
- Review changes before deployment.
- Use diffs to see the exact attributes that changed.
- Never commit secrets; store only references to secrets.
- Record Tomcat, Java, artifact, and configuration versions deployed together.
- Retain the last known-good configuration to enable restoration.

Example comparing two configuration versions:

```bash
diff -u server.xml.previous server.xml
```

Before deploying, create a backup with appropriate permissions or store an immutable configuration artifact. Never place secret files into unprotected backup locations.

If smoke tests fail:

1. Halt further rollout and record the timestamp and artifact/config versions.
2. Read logs to determine whether the error stems from configuration, application, or dependency.
3. If service is impacted, restore the most recently accepted configuration and artifact per the rollback procedure.
4. Restart or reload via a supported method and check service status.
5. Re-run smoke tests after rollback.
6. Document root cause and add checks so the issue does not recur.

Do not roll back a single file in isolation when that change depends on a new application version, database schema, secret, or proxy configuration. Restore a compatible set of versions.

## 15. Configuration Acceptance Checklist

Use this checklist for each release:

- [ ] Verified Tomcat, Java versions, and application compatibility.
- [ ] Validated well-formed XML and ran Tomcat `configtest`.
- [ ] Confirmed service uses the right `CATALINA_HOME`, `CATALINA_BASE`, Java, and environment.
- [ ] Verified ports, addresses, firewall, and reverse proxy.
- [ ] Confirmed TLS certificate, SNI, trust chain, and keystore read permissions.
- [ ] Checked Engine, Host, Alias, `defaultHost`, and Context paths.
- [ ] Confirmed JNDI Resources, JDBC drivers, and dependent services.
- [ ] Checked read/write permissions, logging, and filesystem space.
- [ ] Reviewed shutdown port, AJP, Manager, secrets, and security settings.
- [ ] Tested deployment on staging and monitored logs.
- [ ] Ran smoke tests and verified metrics within thresholds.
- [ ] Saved configuration snapshot and prepared rollback.

Configuration should only be promoted to production once checks appropriate to the architecture have been executed and an accepted version can be traced back. Combining static checks, `configtest`, staging validation, and smoke tests reduces configuration errors, shortens recovery time, and makes every Tomcat deployment controllably repeatable.

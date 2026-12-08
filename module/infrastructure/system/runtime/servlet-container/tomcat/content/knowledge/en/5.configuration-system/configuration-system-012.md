# Managing Secrets and Avoiding Copying Version-Incompatible Configurations

Apache Tomcat requires configuration to open connectors, deploy applications, connect to databases, authenticate users, and secure TLS connections. Part of the configuration consists of ordinary operational details such as listening ports, timeouts, or context paths. Another part consists of **secrets**, such as database passwords, tokens, private keys, keystore passwords, and credentials for connecting to LDAP or external services.

These two groups of information must be managed differently. Ordinary configuration can live in configuration files or a source control system. Secrets require dedicated storage, access permissions, provisioning, rotation, and revocation. When upgrading Tomcat, the operations team also needs to review configuration against the new version to avoid carrying over legacy attributes, altered security defaults, or unsupported settings.

## 1. Identifying Secrets in a Tomcat System

### 1.1. Common Types of Secrets

A Tomcat system may use multiple types of secrets across different layers:

| Secret type | Examples | Where it may be used |
|---|---|---|
| Database credentials | PostgreSQL, MySQL, or Oracle username/password | JNDI DataSource, JDBC pool, Java application |
| Directory credentials | LDAP Bind DN and password | `JNDIRealm`, application LDAP libraries |
| Service tokens | API keys, OAuth client secrets, object storage access tokens | Application, background jobs, system integrations |
| TLS keys | Private keys, keystore or truststore passwords | HTTPS Connector, reverse proxy, outbound TLS connections |
| Administrative accounts | Tomcat Manager, JMX, or deployment tool accounts | `tomcat-users.xml`, Realm, management systems |
| Signing and encryption keys | JWT signing keys, data encryption keys, or cookie protection keys | Application and auxiliary services |
| CI/CD secrets | Artifact download tokens, deployment credentials, or service accounts | Build, release, and deploy pipelines |

Not every value in configuration is a secret. Database hostnames, pool names, context paths, and port numbers are typically ordinary configuration. Passwords, private keys, and tokens grant access and must be protected as secrets.

### 1.2. Why Configuration Files Easily Expose Secrets

Tomcat uses many XML and properties files. Examples include:

- `conf/server.xml`: Connectors, Engine, Host, Realm, and GlobalNamingResources.
- `conf/context.xml` or per-app Context descriptors: Resources, DataSources, Environments, and application settings.
- `conf/tomcat-users.xml`: accounts and roles for user-database-backed Realms.
- `conf/catalina.properties`: system properties and classloader settings.
- `bin/setenv.sh` or `bin/setenv.bat`: custom JVM options and startup variables.
- Application configuration files inside the WAR, such as `WEB-INF/classes/application.properties`.

If real passwords are written directly into these files, secrets can travel through Git commits, builds, WARs, container images, backups, support logs, or configuration copies between development, staging, and production. Read permissions on configuration files are often broader than the permissions required to use a specific secret.

A configuration can be syntactically valid XML yet operationally unsafe. For instance, `server.xml` might contain a database password while granting read permissions to multiple support groups. Therefore, configuration reviews must inspect both technical correctness and the path of sensitive data.

### 1.3. Distinguishing Configuration from Secrets

Example DataSource configuration:

```xml
<Resource
    name="jdbc/OrdersDB"
    auth="Container"
    type="javax.sql.DataSource"
    driverClassName="org.postgresql.Driver"
    url="jdbc:postgresql://db.internal:5432/orders"
    username="orders_app"
    password="example-only-placeholder"
    maxTotal="30" />
```

In this example:

- `url`, `driverClassName`, and `maxTotal` are connection/pool configuration.
- `username` is account identification info; depending on policy, it may be treated as sensitive data.
- `password` is a secret that must be supplied from a secret management system.

Never put real passwords into example files, documentation, issues, tickets, or shared configuration snippets. When discussing configuration, use variable names or clear dummy values such as `ORDERS_DB_PASSWORD`.

## 2. Principles of Secret Management

### 2.1. Store Secrets in Dedicated Systems

Prefer using a secret manager or the deployment platform's secret mechanism. A suitable system should support:

- Encryption at rest and in transit.
- Granular access control per application, environment, and individual secret.
- Audit logging for creation, reads, updates, rotation, and revocation.
- Periodic or event-driven rotation, ideally automated.
- Rapid revocation upon suspected compromise.
- Short-lived or dynamic credentials if supported by downstream systems.

Examples of this class of solution are Vault or secret managers provided by cloud providers. Tomcat does not mandate a specific vendor; integration should fit the organization's platform and workload identity model.

### 2.2. Principle of Least Privilege

Each application should use accounts and secrets with the minimum privileges needed for its job. For instance, if the `orders` application only needs read/write access to specific business tables, its database account should not have full database administration rights or access to another application's schema.

Apply these rules:

- Create separate credentials for each application and each environment.
- Never share production passwords with staging or development.
- Never use database administrator accounts for ordinary runtime connections.
- Restrict who can read, update, and revoke each secret.
- Use workload identities or service accounts instead of human user credentials where supported by the platform.
- Record purpose, owner, consuming application, and rotation schedule.

Fine-grained authorization shrinks the blast radius if an application or credential is compromised.

### 2.3. Minimize the Number of Times a Secret Appears

The more files, pipelines, and environments a secret is copied across, the harder it is to control. Provision secrets only to components that genuinely need them. Typical build pipelines do not need to read production database passwords if the application only needs credentials at runtime.

Prefer letting the deployed workload authenticate to the secret manager using platform identity and fetch needed secrets at runtime. If that model is unavailable, the orchestrator can deliver secrets via mounted files or controlled injection mechanisms. Avoid humans copying passwords via clipboards, chat, tickets, or environment variables printed into logs.

### 2.4. Rotation, Revocation, and Expiration

Secrets have a lifecycle covering creation, provisioning, usage, rotation, revocation, and expiration. Design credential replacement ahead of time so during an incident you do not have to hunt manually through every file holding an old password.

For static database credentials, a safe rotation workflow typically includes:

1. Create a new credential with equivalent or narrower permissions than the old credential.
2. Supply the new credential to the secret manager or workload secret source.
3. Update runtime configuration and refresh the connection pool via the appropriate procedure.
4. Test new connections, health checks, and critical database operations.
5. Revoke the old credential after confirming no legitimate clients still use it.
6. Record timestamp, operator or workload performing the rotation, result, and affected systems.

If the database supports two active credentials concurrently, use a transition period to minimize disruption. Otherwise, schedule the change window, restart or refresh the pool, and prepare a rollback within safe boundaries. Restarting Tomcat by itself does not revoke a compromised credential; the old credential remains usable until the downstream system disables it.

### 2.5. Never Log Secrets

Never write passwords, tokens, private keys, authentication cookies, or full connection strings containing credentials into logs. This applies to:

- Startup logs and application logs.
- Access logs and framework debug logs.
- Exception messages and database connection failure logs.
- Pipeline output, shell traces, and container runtime logs.
- JMX dumps, heap dumps, thread dumps, or operational support bundles.

When confirming configuration loaded, log only the secret name, present/absent status, version, or a safe fingerprint; never log the secret value. If a fingerprint is needed, use a method that does not allow inferring low-entropy secrets.

## 3. Loading Secrets into Tomcat Configuration

Tomcat supports property replacement in XML configuration files via `${propertyName}` syntax. Understand which property sources are enabled in the running version to avoid mistakenly assuming all environment variables are read automatically.

### 3.1. Replacement via JVM System Properties

In Tomcat configuration, default property replacement supports system properties. Values can be passed with `-D` or come from system properties already set by the JVM/Tomcat.

Example configuring a non-sensitive attribute:

```xml
<Connector
    port="${tomcat.http.port}"
    protocol="org.apache.coyote.http11.Http11NioProtocol" />
```

The JVM can be launched with the corresponding system property:

```bash
CATALINA_OPTS="$CATALINA_OPTS -Dtomcat.http.port=8080"
export CATALINA_OPTS
```

This is an example for a port value, not an instruction to pass passwords on the command line. Values placed after `-D` can appear in process listings, diagnostic tools, or startup logs depending on the environment. Do not pass real secrets via command-line arguments if a safer secret delivery method exists.

### 3.2. Reading Environment Variables with EnvironmentPropertySource

In Tomcat versions supporting `org.apache.tomcat.util.digester.EnvironmentPropertySource`, you can configure the property source to pull placeholders from the process environment. Per Tomcat 11 documentation, this property source must be added via the `org.apache.tomcat.util.digester.PROPERTY_SOURCE` system property; do not assume it is enabled unless configured.

Example in `bin/setenv.sh`:

```bash
CATALINA_OPTS="$CATALINA_OPTS -Dorg.apache.tomcat.util.digester.PROPERTY_SOURCE=org.apache.tomcat.util.digester.EnvironmentPropertySource"
export CATALINA_OPTS
```

On Windows, configure it in `bin/setenv.bat`:

```bat
set "CATALINA_OPTS=%CATALINA_OPTS% -Dorg.apache.tomcat.util.digester.PROPERTY_SOURCE=org.apache.tomcat.util.digester.EnvironmentPropertySource"
```

The two examples above only enable the environment-variable reader. Do not write real secret values into `setenv.sh`, `setenv.bat`, `server.xml`, or files tracked in Git. Secrets must be supplied by the deployment platform into the runtime environment under separate policy.

Once the property source is enabled, Context descriptors can reference variable names:

```xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="${ORDERS_DB_USER}"
        password="${ORDERS_DB_PASSWORD}"
        maxTotal="30"
        maxWaitMillis="10000" />
</Context>
```

The orchestrator or service manager must supply `ORDERS_DB_USER` and `ORDERS_DB_PASSWORD` to the exact Tomcat process. Variable names in the example are placeholders only; never place real values in XML files.

**Version note:** check the Configuration Reference documentation for the exact Tomcat branch to verify supported property sources and syntax. Do not copy a `PROPERTY_SOURCE` setting from a newer release to an older one without verifying that the class exists and works in the target version.

### 3.3. System Properties and Environment Variables Differ

| Source | Delivery mechanism | Characteristics and limitations |
|---|---|---|
| JVM system property | `-Dname=value`, JVM, or `catalina.properties` | Supported by Tomcat property replacement by default; values may be exposed via process inspection or diagnostic tools |
| Environment variable | Process environment | Requires configuring `EnvironmentPropertySource` for Tomcat XML; may be observable by other processes, logs, or system dumps depending on OS |
| Secret file mount | File mounted into runtime by orchestrator | Can restrict read permissions and keeps values off the command line; app or an appropriate property source must read the file |
| Secret manager API | Workload authenticates and reads secrets at runtime | Supports short-lived credentials, auditing, and rotation; requires identity, network, and error-handling integration |
| Custom PropertySource | Organization-implemented Java class | Integrates custom secret backends; requires managing dependencies, classloaders, error handling, caching, and lifecycle |

Environment variables are convenient but are not inherently the safest option. OWASP notes that environment variables can often be read by other processes or appear in logs and system dumps. When supported by the platform, read-only mounted files or fetching secrets directly from a secret manager may be preferable. Do not hardcode secrets in a Dockerfile using `ENV` or `ARG`, because values can persist in image metadata/layers.

### 3.4. Property Replacement Is Not a Universal Feature for Every File

Tomcat reads and substitutes properties in configuration files parsed by Tomcat using its own mechanism. That does not mean every `.properties`, YAML, or XML file inside the WAR automatically resolves `${NAME}` under the same rules.

For example:

- `server.xml` and Context descriptors are parsed by Tomcat using the container's property replacement mechanism.
- `application.properties` may be read by Spring Boot or another library using its own mechanism.
- Configuration files read directly by the application require application or framework support for environment variables/secret files.

Do not assume settings in `WEB-INF/classes` are substituted the same way as `server.xml`. Identify which component reads each file and check that component's own documentation.

### 3.5. Never Use Default Values for Production Secrets

Tomcat supports placeholder syntax with optional default values depending on the property source and version. Default values are suited for non-sensitive settings such as development ports, but should never be used to silently substitute for a missing secret.

Avoid patterns like:

```xml
<!-- Do not use weak fallbacks for production environments -->
<Resource password="${ORDERS_DB_PASSWORD:-changeme}" />
```

If a secret is not supplied, the application must fail to start or fail to enter ready state in an observable way. Verify secret loading via readiness/health status without printing values to logs. Never leave default passwords, empty passwords, or shared accounts as fallbacks.

## 4. Managing DataSources and JNDI Containing Secrets

### 4.1. Placing DataSource Configuration at the Right Scope

Tomcat can provide DataSources via JNDI. Resources can be declared in the application's Context, or in `GlobalNamingResources` if server-wide sharing is needed and linked to the application via `ResourceLink`.

For application-specific DataSources, a Context descriptor usually helps confine configuration to that specific application. Example:

```xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="${ORDERS_DB_USER}"
        password="${ORDERS_DB_PASSWORD}"
        maxTotal="30"
        maxIdle="10"
        maxWaitMillis="10000" />
</Context>
```

The example uses illustrative pool attributes; verify the exact resource factory and pool version in use. Tomcat JDBC Pool and Apache Commons DBCP differ in attribute names and behavior across versions. Do not copy an old Resource definition verbatim without checking the migration guide.

### 4.2. Application DataSource Lookup

The application declares the resource reference in `WEB-INF/web.xml`:

```xml
<resource-ref>
    <description>Orders database</description>
    <res-ref-name>jdbc/OrdersDB</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
```

Application code looks it up via JNDI:

```java
import java.sql.Connection;
import javax.naming.InitialContext;
import javax.sql.DataSource;

InitialContext context = new InitialContext();
DataSource dataSource = (DataSource) context.lookup(
        "java:comp/env/jdbc/OrdersDB");

try (Connection connection = dataSource.getConnection()) {
    // Perform database operations
}
```

`javax.sql.DataSource` and `javax.naming.InitialContext` are Java SE APIs and remain under the `javax` namespace even when an application migrates to Jakarta Servlet API. JNDI keeps the application aware only of the resource name, while connection details and credentials are managed by the container/environment.

### 4.3. Distinguishing DataSource Passwords from Realm Passwords

Tomcat provides `CredentialHandler` for Realms to compare user-supplied credentials against credentials stored in the Realm's authentication data source. This mechanism can store user passwords as appropriate digests/hashes.

`CredentialHandler` is not an encryption tool for database passwords in a DataSource's `password` attribute. The database password must be presented to authenticate against the database, so it cannot be replaced with a one-way digest. Do not use `digest.sh` or `CredentialHandler` to generate a value and place it in a JDBC Resource's password attribute expecting Tomcat to decrypt it automatically.

To protect user passwords for a Realm, configure `CredentialHandler` per Realm documentation. To protect database credentials, use a secret manager, file permissions, property sources, or runtime-appropriate secret integration.

## 5. Protecting TLS Keystores and Private Keys

### 5.1. Distinguishing Certificates from Private Keys

TLS certificates can be distributed publicly, but private keys must be protected. A keystore typically holds the private key and certificate chain; a truststore holds trusted CAs/certificates. Keystore/truststore passwords are also secrets because they protect access to keys.

Operational principles:

- Never commit keystore files containing private keys to repositories.
- Never package private keys or keystore passwords into shared WARs/container images.
- Restrict file read permissions to the Tomcat service account.
- Store key backups under controlled protection and recovery procedures.
- Record owner, purpose, hostname, expiration date, and renewal process for certificates.
- Rotate private keys and certificates according to organizational PKI policy.

### 5.2. Referencing Paths and Passwords from Runtime Configuration

Example HTTPS Connector using a keystore path and password placeholder:

```xml
<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true">
    <SSLHostConfig>
        <Certificate
            certificateKeystoreFile="${TOMCAT_TLS_KEYSTORE}"
            certificateKeystorePassword="${TOMCAT_TLS_KEYSTORE_PASSWORD}"
            certificateKeystoreType="PKCS12" />
    </SSLHostConfig>
</Connector>
```

This is an example for a direct TLS connector on Tomcat. A property source must be configured if placeholders come from environment variables. The keystore file should be mounted or delivered from a key vault with least-privilege permissions; placeholders only substitute configuration values when Tomcat parses XML.

If TLS terminates at a reverse proxy, the public private key may live on the proxy instead of Tomcat. Even then, evaluate key protection on the proxy and protection of the proxy-to-Tomcat hop per internal network requirements.

### 5.3. Planning Renewal and Key Replacement

Do not wait until the certificate expiration date to act. Track expiration dates and alert far enough ahead to issue new certificates, deploy, verify hostname/chain, and roll back if needed.

When replacing a private key or keystore:

1. Identify all connectors/virtual hosts using that keystore.
2. Generate or obtain the new keystore via an approved PKI workflow.
3. Deliver the file and password over a secure secret channel.
4. Update the path/secret reference for the target instance.
5. Reload or restart using a mechanism supported by the running Tomcat version.
6. Verify the actual certificate received by clients, the chain, hostname, and TLS protocols.
7. Revoke or archive the old key according to PKI policy and recovery requirements.

Never log private keys, keystore contents, or passwords during TLS checks. You can inspect fingerprints, subjects, SANs, and validity dates without displaying the private key.

## 6. Avoiding Copying Version-Incompatible Configurations

### 6.1. Why Not Copy `conf` Verbatim from an Older Version?

Tomcat changes default settings, attributes, implementations, and security requirements across branches. An old configuration file may contain:

- Deprecated or removed attributes.
- Legacy defaults that disable security improvements of the newer release.
- Connector or TLS settings incompatible with the Java runtime.
- Pool attributes incompatible with newer DBCP/JDBC pool versions.
- Custom Realms, Valves, or modules using old APIs.
- Descriptor namespaces or versions incompatible with Servlet/Jakarta EE.
- Absolute paths, environment variable names, or secret references from an older environment.

Copying the entire `conf` directory verbatim can wipe out new secure defaults or prevent Tomcat from starting. Similarly, copying the entire old default `webapps` directory can carry over sample applications, accounts, or content no longer needed.

### 6.2. Start from the Target Version's Stock Configuration

When upgrading major versions, Apache guidelines recommend starting from a fresh Tomcat installation (stock installation), then adapting the new configuration to environment needs and deploying applications. `server.xml` is a key file to review.

Comparison workflow:

1. Keep the current configuration and the stock distribution of the running version.
2. Obtain the stock distribution of the target version.
3. Compare customized config files against the stock files of the same source version to isolate organization-specific deltas.
4. Read the migration guide and changelogs for the target version.
5. Compare the old delta against the target version's stock files.
6. Port each still-needed change into the new files while updating syntax/attributes per target documentation.
7. Test on staging, review startup logs, and verify functionality before deploying to production.

Example using `diff` on Linux:

```bash
diff -u /opt/tomcat-old-stock/conf/server.xml \
        /srv/tomcat-old/conf/server.xml
```

Example comparing files on Windows PowerShell:

```powershell
Compare-Object `
  (Get-Content 'C:\tomcat-old-stock\conf\server.xml') `
  (Get-Content 'C:\tomcat-old\conf\server.xml')
```

These commands identify differences between stock and customized files in the old version. Next, the operator must evaluate each difference and apply it selectively to the new version's stock configuration. Never copy diff output blindly into new files without reading the migration guide.

### 6.3. Files Typically Requiring Review

When upgrading, inspect the following files if your organization customized them:

| File | Items to review |
|---|---|
| `conf/server.xml` | Connectors, Engine, Host, Realm, Valve, `GlobalNamingResources`, TLS, and changed attributes |
| `conf/web.xml` | Default servlet, MIME mappings, session cookies, security constraints, and application defaults |
| `conf/context.xml` | Default Context configuration, Resources, and watched resources |
| `conf/tomcat-users.xml` | Users, roles, Realm, and Manager/Host Manager access |
| `conf/logging.properties` | Handlers, loggers, paths, and log levels |
| `conf/catalina.properties` | Classloaders, package access, and system properties |
| `conf/catalina.policy` | Permission policies if the environment uses SecurityManager/related mechanisms |
| `conf/jaspic-providers.xml` | Authentication providers if still used in the target version |
| `bin/setenv.sh` / `bin/setenv.bat` | JVM options, heap, system properties, and property sources |
| Custom Context descriptors | JNDI Resources, `docBase`, Realm, Valve, and secret placeholders |

Not every file exists or requires customization in every installation. Carry over only intentional changes that remain necessary.

### 6.4. Separating `CATALINA_HOME` and `CATALINA_BASE`

Tomcat supports using `CATALINA_HOME` for the installed distribution and `CATALINA_BASE` for an instance with its own configuration, logs, applications, and runtime data. Separating these two directories simplifies managing multiple instances and upgrading distributions.

Example layout:

```text
/opt/tomcat/
└── bin/                  # CATALINA_HOME: scripts and binaries

/srv/tomcat-orders/
├── conf/                 # Instance configuration
├── logs/                 # Instance logs
├── webapps/              # Deployed applications
├── work/                 # Generated work data
├── temp/                 # Temporary files
└── bin/setenv.sh         # Instance JVM options (if used)
```

When upgrading the distribution, you can install a new `CATALINA_HOME` and point the instance to it after reviewing the configuration. However, do not mechanically overwrite with old `CATALINA_BASE/conf`. `CATALINA_BASE` must still be reconciled against the target version's stock configuration and migration guide.

Secrets should be provisioned outside repositories and distribution artifacts. If secret files are mounted into the instance, place them in a location with restricted permissions, outside directories served as web resources, and excluded from ordinary backups unless encrypted and controlled properly.

### 6.5. Distinguishing Customizations from Legacy Defaults

When reviewing a difference, answer:

- Who added this setting and for what purpose?
- Which application or connector depends on it?
- Does the new version still support that attribute or implementation?
- Does the new value already match the stock default?
- Would keeping the old value disable a new security fix or improvement?
- Can the customization be dropped in favor of the new default?

If an owner or rationale for an old attribute cannot be identified, do not carry it blindly into production. Record decisions, approvers, and test results in configuration change documentation.

## 7. Managing Configuration by Environment

### 7.1. Separating Common Configuration from Environment-Specific Configuration

Typically, development, staging, and production share the same application structure while differing in endpoints, resources, and credentials. Keep common configuration templates and inject environment-specific values from the deployment system.

Example:

| Information | Development | Staging | Production |
|---|---|---|---|
| Database host | `db-dev.internal` | `db-stg.internal` | `db-prod.internal` |
| Database name | `orders_dev` | `orders_stg` | `orders` |
| Credential | Dedicated dev secret | Dedicated staging secret | Dedicated production secret |
| TLS certificate | Dev/test certificate | Staging certificate | Production certificate |
| Logging | Controlled debug | Info | Info/Warn per policy |

Never copy production secrets to staging to "match production." If test data is needed, use dedicated accounts and anonymized datasets compliant with data protection policies.

### 7.2. Configuration Templates with Placeholders

Non-secret configuration templates can be managed in Git:

```xml
<Resource
    name="jdbc/OrdersDB"
    auth="Container"
    type="javax.sql.DataSource"
    url="${ORDERS_DB_URL}"
    username="${ORDERS_DB_USER}"
    password="${ORDERS_DB_PASSWORD}"
    maxTotal="30" />
```

The repository stores only variable names and configuration structure. The pipeline or orchestrator supplies real values to the target instance at deploy time. Read access to templates in Git does not equate to read access to production secrets.

Do not place secrets inside committed `.env` files or default values in templates. If a `.env` file is needed for local development, use dummy values or isolated local secrets and exclude real-value files from the repository.

### 7.3. Recording Metadata for Configuration

Every important configuration should document:

- Owner and consuming application.
- Tomcat/Java version on which the configuration was verified.
- Applicable environments.
- Rationale and impact of modification.
- Secret reference or variable name, without recording the secret value.
- Last review date and approver.
- Deployment, testing, and rollback procedures.

Metadata distinguishes still-needed configuration from leftovers of earlier installations.

## 8. Checking and Verifying After Configuration Changes

### 8.1. Pre-Startup Checks

Before deploying new configuration, verify:

1. Tomcat and Java runtime versions match the target.
2. XML files are valid, with attribute and element names matching target-version documentation.
3. Placeholders are supported by configured property sources.
4. Secrets are provisioned to the exact process with proper access permissions.
5. No real secrets appear in Git diffs, WARs, images, scripts, or pipeline logs.
6. Keystore, truststore, certificate, and mounted file paths exist with proper permissions.
7. Resource factories, JDBC drivers, and pool attributes are compatible.
8. A rollback plan exists for both configuration and artifacts.

Never verify a secret by printing its value to a terminal. Verify variable existence, file readability, or connection success without displaying the secret contents.

### 8.2. Checking Startup Logs

After starting, inspect logs for:

- Warnings about unrecognized configuration attributes.
- XML parse errors or unsubstituted placeholders.
- Keystore/truststore read failures or TLS initialization errors.
- JNDI DataSource, JDBC driver, or connection pool creation errors.
- Realm, listener, or application initialization failures.
- Warnings about deprecated APIs or configurations.

Do not leave debug logging enabled for extended periods if it risks printing sensitive data. When increasing log levels to investigate, limit duration and inspect contents before sharing.

### 8.3. Functional Testing After Configuration

Test realistic flows:

- The application starts and the Context reaches ready state.
- The JNDI DataSource acquires a connection and executes a minimal query.
- The Realm or authentication mechanism connects to the identity source.
- HTTPS serves the expected certificate chain, hostname, and allowed TLS versions.
- Sessions, cookies, and proxy scheme work as designed.
- Logging and monitoring capture sufficient operational details without leaking secrets.
- Redeploys or restarts leave no dangling threads, resources, or old pools.

Also test missing or expired secrets. The system must fail visibly and never fall back to weak default credentials.

### 8.4. Checking Whether Secrets Leaked into Artifacts

Before releasing, inspect commonly overlooked places:

- `git diff` and commit history of configuration changes.
- WAR files, `WEB-INF/classes`, and `META-INF` directories.
- Container image layers, build arguments, and image metadata.
- Pipeline logs, shell outputs, and build-generated files.
- Configuration backups, support bundles, and temporary files.
- Tomcat logs, application logs, and proxy logs.

Secret scanning can be enabled in repositories and CI/CD. Scanning tools help catch potential secret patterns but do not replace revoking credentials once exposed.

## 9. Responding When a Secret Is Compromised

If a password, token, or private key appears in Git, logs, images, or tickets, treat that secret as compromised. Deleting the current configuration line does not invalidate the old credential.

Incident response workflow:

1. **Containment:** identify the secret, dependent systems, timeframe, and all places it appeared.
2. **Revocation:** disable the old credential in the database, identity provider, secret manager, or CA depending on secret type.
3. **Regeneration:** create a new least-privilege credential and update the secret store.
4. **Deployment:** deliver the new credential to workloads, refresh pools/restart/reload per procedure, and test functionality.
5. **Verification:** confirm the old credential no longer grants access and the system uses the new credential.
6. **Clean up copies:** handle repositories, artifacts, images, logs, backups, and support bundles per incident response procedures; preserve necessary evidence.
7. **Investigation:** review audit logs to determine who or which workload accessed the secret and whether unauthorized use occurred.
8. **Prevention:** fix pipelines, access permissions, review workflows, and secret scanning.

If a secret resides in Git history, rewriting history alters commit hashes and affects repository users. Execute only under incident response procedures and in coordination with relevant teams. Even after history is scrubbed, the old credential must still be revoked.

## 10. Checklist for Safely Upgrading Tomcat Configuration

When moving from one Tomcat version to another, follow this sequence:

1. Record the exact Tomcat, Java, connector, native library versions, and deployment method.
2. Obtain the stock distribution of the target version.
3. Read migration guides for every intermediate version and relevant changelogs.
4. Diff old stock configuration against old customized configuration to identify deltas.
5. Cross-check each delta against target stock files and target documentation.
6. Remove obsolete configuration; replace deprecated/removed attributes.
7. Move secrets to a verified secret manager, mounted file, or property source.
8. Keep secret-free configuration templates in the repository.
9. Test on staging: startup, connectors, TLS, JNDI, Realm, sessions, logging, and health checks.
10. Roll out instance by instance or in small groups, monitoring metrics and logs.
11. Verify actual runtime version, loaded configuration, and absence of secrets in logs/artifacts.
12. Save baseline configuration, owner, keep/drop decisions, and rollback plan.

## 11. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Putting plaintext passwords in `server.xml` or Context descriptors | Secrets may be committed, backed up, or unintentionally shared | Use a secret manager or runtime source with placeholders |
| Putting secrets in `setenv.sh`/`setenv.bat` | Script readers or source control users can see secrets | Place only non-sensitive JVM options; inject secrets separately at runtime |
| Using `-Ddb.password=...` on command line | Values may leak via process inspection or diagnostic output | Use proper secret injection; use `-D` only to enable non-sensitive property sources |
| Assuming Tomcat reads every environment variable automatically | Placeholders are not substituted as expected | Configure `EnvironmentPropertySource` per version docs or use another suitable mechanism |
| Putting secrets into Dockerfile `ENV`/`ARG` | Secrets can remain in image metadata/layers | Supply secrets at runtime via orchestrator/secret store |
| Using environment variables without risk assessment | Other processes or system dumps may read values | Prefer mounted files/secret managers when supported and restrict permissions |
| Using `CredentialHandler` to hash JDBC passwords | Hashed values cannot authenticate to a database | Distinguish Realm password hashes from service connection secrets |
| Copying all of `conf` from an older Tomcat | May carry over obsolete attributes and override new defaults | Start from new stock config and port deltas selectively |
| Keeping deprecated attributes because "it still runs" | Future upgrades may fail or retain insecure behavior | Find replacements and remove per the migration guide |
| Sharing credentials across apps/environments | Widens blast radius if one secret leaks | Separate credentials by application, environment, and role |
| Only deleting a secret from Git without revoking | Old credentials remain usable | Revoke/rotate first, then clean up copies and history |
| Logging error root causes with connection strings | Logs may contain passwords/tokens | Mask sensitive data and log only error codes/config identifiers |

## 12. Key Takeaways

- Secrets include passwords, tokens, private keys, keystore passwords, and service connection credentials; never store them in source, WARs, images, or logs.
- Use a secret manager or runtime provisioning mechanism with least privilege, auditing, rotation, and revocation.
- Tomcat supports `${propertyName}` in XML configuration; system properties work by default, while environment variables require an appropriate property source such as `EnvironmentPropertySource`.
- `-D` is useful for configuring Tomcat, but real secrets should not be passed via command-line arguments when safer options exist.
- Environment variables are convenient but observable by other processes, logs, or system dumps; consider mounted files or direct secret manager access.
- `CredentialHandler` serves Realm passwords; it does not replace a secret manager and does not encrypt JDBC passwords.
- JNDI DataSources decouple application code from connection details; credentials must still be provisioned and protected at runtime.
- When upgrading, start from the target version's stock configuration, read the migration guide, compare old deltas, and port only still-needed changes.
- Do not copy `conf` verbatim from older versions; review `server.xml`, `context.xml`, `web.xml`, Realms, logging, JNDI, and startup scripts.
- When a secret is compromised, revoke and rotate the credential; deleting it from the current file does not invalidate the old credential.

## References

- [Apache Tomcat 11 — Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/index.html)
- [Apache Tomcat 11 — System Properties](https://tomcat.apache.org/tomcat-11.0-doc/config/systemprops.html)
- [Apache Tomcat 11 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html)
- [Apache Tomcat 11 — JNDI DataSource How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-datasource-examples-howto.html)
- [Apache Tomcat 11 — Realm Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/realm-howto.html)
- [Apache Tomcat — Upgrading Apache Tomcat](https://tomcat.apache.org/upgrading.html)
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)

# Property Replacement and Environment-Specific Configuration

A Tomcat application typically runs across multiple environments such as development, test, staging, and production. Each environment may use different ports, hostnames, databases, credentials, resource limits, and logging levels. Hardcoding these values into the WAR or copying and modifying source code per environment makes releases error-prone and hard to control.

Tomcat supports **property replacement** in configuration files processed by the container's configuration parser. The `${property.name}` syntax allows substituting a value with a Java system property; environment variable sources can also be enabled using `EnvironmentPropertySource`. At the application layer, frameworks like Spring have their own externalized configuration mechanisms. Understanding each layer is essential for placing configuration in the right spot and knowing where final values originate.

## 1. Why Separate Configuration from the Application?

Suppose the same `orders.war` application is deployed to three environments:

| Property | Development | Staging | Production |
|---|---|---|---|
| Base URL | `https://dev.example.internal` | `https://staging.example.com` | `https://api.example.com` |
| Database | Developer DB | Integration test DB | Production DB |
| Log level | DEBUG | INFO | WARN/INFO as needed |
| Email | Mail sandbox | Test mail | Real mail gateway |
| Experimental features | Can be enabled | Enabled per scenario | Per release approval |

The artifact should be built once and promoted across environments. Each environment provides its own configuration at deployment or startup time. This practice helps:

- Keep the exact same binary between staging and production, reducing "different build" risks.
- Change endpoints, ports, and limits without modifying source code.
- Manage access permissions and secrets per environment.
- Roll back to a known application version or configuration when a release fails.
- Clearly inspect and audit the configuration used by each Tomcat instance.

There is no single precedence order applying to all configuration. Tomcat XML, Java system properties, environment variables, JNDI, and frameworks each have their own resolution mechanisms. Identify which component reads a value and which source that component prioritizes.

## 2. Property Replacement in Tomcat Configuration

### 2.1. The `${...}` Syntax

In Tomcat configuration files parsed by the container, placeholders can be placed instead of fixed values. For example, in `conf/server.xml`:

```xml
<Server port="${tomcat.shutdown.port}" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <Connector
            port="${tomcat.http.port}"
            protocol="HTTP/1.1"
            connectionTimeout="20000"
            redirectPort="${tomcat.https.port}" />

        <Engine name="Catalina" defaultHost="localhost">
            <Host name="localhost" appBase="webapps" />
        </Engine>
    </Service>
</Server>
```

These placeholders represent the shutdown, HTTP, and HTTPS ports. Tomcat must receive the corresponding values before reading the configuration. By default, Java system properties serve as the source used to replace placeholders.

For example, starting Tomcat with system properties:

```bash
CATALINA_OPTS="-Dtomcat.shutdown.port=8005 \
  -Dtomcat.http.port=8080 \
  -Dtomcat.https.port=8443"
export CATALINA_OPTS
```

In `setenv.sh`, append options to existing values instead of accidentally wiping out JVM options configured elsewhere:

```bash
export CATALINA_OPTS="${CATALINA_OPTS:-} \
  -Dtomcat.shutdown.port=8005 \
  -Dtomcat.http.port=8080 \
  -Dtomcat.https.port=8443"
```

On Windows, system properties can be set in `setenv.bat`:

```bat
set "CATALINA_OPTS=%CATALINA_OPTS% -Dtomcat.shutdown.port=8005 -Dtomcat.http.port=8080 -Dtomcat.https.port=8443"
```

The values in the examples are illustrative. Actual ports must match the reverse proxy, firewall, and active Connectors. After changing `setenv`, restart Tomcat so the new JVM receives the system properties.

### 2.2. Using System Properties as a Configuration Source

A Java system property has the form `-Dname=value`. With Tomcat, these parameters are usually passed via `CATALINA_OPTS` in the `setenv` script, or through service manager configuration.

Example `Context` configuration:

```xml
<Context>
    <Parameter
        name="orders.publicUrl"
        value="${orders.public.url}"
        override="false" />
</Context>
```

In `setenv.sh`:

```bash
export CATALINA_OPTS="${CATALINA_OPTS:-} \
  -Dorders.public.url=https://orders.example.com"
```

The application can read the context parameter via `ServletContext.getInitParameter("orders.publicUrl")`. The placeholder is substituted while Tomcat reads the Context configuration; `ServletContext` receives the configured value.

System properties can also be read directly in Java code via `System.getProperty("orders.public.url")`. However, do not scatter property names and default values throughout the codebase. Centralize reading and validating configuration in a configuration class or the framework's externalized configuration mechanism.

### 2.3. Enabling Substitution from Environment Variables

Tomcat provides `EnvironmentPropertySource` to use environment variables as a property replacement source. Declare this property source to the Digester before Tomcat parses configuration files:

```bash
export CATALINA_OPTS="${CATALINA_OPTS:-} \
  -Dorg.apache.tomcat.util.digester.PROPERTY_SOURCE=org.apache.tomcat.util.digester.EnvironmentPropertySource"
```

Environment variables can then be referenced in Tomcat configuration, for example:

```xml
<Connector
    port="${TOMCAT_HTTP_PORT}"
    protocol="HTTP/1.1"
    connectionTimeout="20000" />
```

The service runtime environment must have `TOMCAT_HTTP_PORT` set before starting Tomcat. For example, on Linux:

```bash
export TOMCAT_HTTP_PORT=8080
```

With systemd, declare variables in the unit/drop-in or an `EnvironmentFile` dedicated to the service, since services do not necessarily inherit the operator's terminal environment. On Windows, set variables in the service's environment or via the appropriate service management mechanism.

Example `/etc/tomcat/orders.env` file:

```text
TOMCAT_HTTP_PORT=8080
ORDERS_DB_PASSWORD=secret-value-injected-by-the-platform
```

The unit file can load this file:

```ini
[Service]
EnvironmentFile=/etc/tomcat/orders.env
```

In production, files containing secrets must be provisioned by a secret management system, have read permissions restricted to the Tomcat account, and never be committed to a repository. The string `secret-value-injected-by-the-platform` is merely an illustrative placeholder, not a real password.

`EnvironmentPropertySource` is a Tomcat Digester property source. Enabling it does not automatically turn every environment variable into a Spring, Jakarta EE, or Java code configuration property. Applications wanting to read environment variables directly must still use the corresponding API or framework, such as `System.getenv("ORDERS_PUBLIC_URL")`.

### 2.4. Distinguishing Three Reference Styles

| Syntax | Where resolved | Example |
|---|---|---|
| `${tomcat.http.port}` in `server.xml` | Tomcat property replacement; defaults include Java system properties | `-Dtomcat.http.port=8080` |
| `${TOMCAT_HTTP_PORT}` in Tomcat XML when `EnvironmentPropertySource` is enabled | Environment variable supplied by the property source | `TOMCAT_HTTP_PORT=8080` |
| `${orders.public.url}` in Spring configuration | Application's Spring Environment/placeholder resolver | `application.yml`, system property, or environment per Spring rules |

Sharing the `${...}` syntax does not mean they use the same resolver. Placeholders in `server.xml` are processed by Tomcat during container startup; placeholders in `application.yml` are typically processed by Spring when the application initializes. Enabling Tomcat's property source does not replace the framework's externalized configuration.

## 3. Organizing Configuration by Environment

### 3.1. Keep One Artifact, Swap Deployment Configuration

A common organization pattern is keeping the WAR identical and supplying environment-specific configuration via system properties, environment variables, JNDI, or configuration files mounted outside the artifact.

```mermaid
flowchart TD
    A[Build orders.war once] --> B[Artifact repository]
    B --> D[Development Tomcat]
    B --> E[Staging Tomcat]
    B --> F[Production Tomcat]
    G[Dev properties / test DB] --> D
    H[Staging properties / staging DB] --> E
    I[Production properties / production DB / secrets] --> F
```

Do not bake production hostnames, production passwords, or private keys into the WAR. During release, the pipeline deploys the same artifact while injecting the target environment's configuration and secrets.

### 3.2. Separating `CATALINA_BASE` by Instance or Environment

`CATALINA_BASE` holds the configuration and runtime data of a Tomcat instance. Separate bases can be used per environment:

```text
/srv/tomcat/
├── dev/
│   ├── bin/setenv.sh
│   ├── conf/server.xml
│   ├── conf/Catalina/localhost/orders.xml
│   └── logs/
├── staging/
│   ├── bin/setenv.sh
│   ├── conf/server.xml
│   ├── conf/Catalina/localhost/orders.xml
│   └── logs/
└── production/
    ├── bin/setenv.sh
    ├── conf/server.xml
    ├── conf/Catalina/localhost/orders.xml
    └── logs/
```

Each service points to its own `CATALINA_BASE` and can use separate ports, log paths, resources, and JVM limits. This separates lifecycles and configuration access permissions. If multiple instances share a host, you must still separate ports, PID files, logs, temp, work directories, and shared resources by design.

### 3.3. Dedicated Context Descriptor for the Application

Tomcat allows placing Context descriptors outside the WAR, typically under `conf/<Engine>/<Host>/<context>.xml`. For example, `conf/Catalina/localhost/orders.xml` configures the `/orders` Context.

```xml
<Context>
    <Parameter
        name="orders.mode"
        value="${orders.mode}"
        override="false" />

    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="${orders.db.url}"
        username="${orders.db.username}"
        password="${ORDERS_DB_PASSWORD}"
        maxActive="40"
        maxIdle="10" />
</Context>
```

In this example, `orders.mode`, the database URL, and username come from system properties supplied to the JVM. The application looks up the DataSource via JNDI under `java:comp/env/jdbc/OrdersDB` if the resource is configured and bound properly.

Do not put plaintext passwords in Context descriptors committed to Git. Passwords can be supplied via a secret store, restricted-permission file, or the platform's secret injection mechanism, and then passed to Tomcat using an appropriate property source. If using `-Dorders.db.password=...`, understand that arguments may be exposed via process inspection, diagnostics, or service configuration. Do not treat system properties or environment variables as absolute secret vaults.

## 4. Java Application and Framework Configuration

Tomcat manages the container and provides the Servlet/JNDI environment. The application is responsible for reading business configuration such as external service URLs, feature flags, timeouts, log levels, and custom limits. The two configuration layers must work together without being confused.

### 4.1. Reading Configuration via Servlet API

If `context-param` is declared in `web.xml`:

```xml
<context-param>
    <param-name>orders.mode</param-name>
    <param-value>standard</param-value>
</context-param>
```

The application can read it using:

```java
String mode = getServletContext()
        .getInitParameter("orders.mode");
```

Or use `<Parameter>` in the Context descriptor to configure per Tomcat instance. Distinguish a web application's `context-param` from Java system properties and environment variables; they are distinct sources.

### 4.2. Externalized Configuration in Spring

With Spring Framework or Spring Boot, use the framework's externalized configuration mechanism. Example `application.yml`:

```yaml
orders:
  service-url: ${ORDERS_SERVICE_URL}
  request-timeout: ${ORDERS_REQUEST_TIMEOUT:3s}
```

Spring can pull values from environment variables, Java system properties, config files, and other sources according to the precedence order of the running framework version. The default syntax `:3s` in this example is Spring syntax; do not assume Tomcat Digester supports this same default syntax.

Profiles can be activated via `SPRING_PROFILES_ACTIVE=staging` or `-Dspring.profiles.active=staging`, loading matching files such as `application-staging.yml`. Verify profile policies and precedence for your Spring Boot version. Not every Servlet application uses Spring; Jakarta EE or plain Java applications may use JNDI, MicroProfile Config, or custom configuration mechanisms.

### 4.3. JNDI for Container-Managed Resources

DataSources, mail sessions, or shared resources can be declared at the Tomcat level and exposed into the application's JNDI namespace. Example:

```java
Context context = new InitialContext();
DataSource dataSource = (DataSource) context.lookup(
        "java:comp/env/jdbc/OrdersDB");
```

Environment-specific connection details reside in the Context descriptor or resource configuration, while application code only looks up a stable JNDI name. Consequently, the WAR does not need to know specific database hostnames or credentials. Verify the resource is declared at the right scope, `ResourceLink` is present if using `GlobalNamingResources`, the JDBC driver is available in the proper classloader, and the pool size fits total instance count.

## 5. Identifying Sources and Precedence Order of Configuration

Do not force a single global precedence across the entire system. Identify sources per configuration type:

| Configuration consumer | Common sources | How to determine final value |
|---|---|---|
| Tomcat `server.xml` / Context descriptor | Java system properties; environment if property source enabled | Check `CATALINA_OPTS`, service environment, placeholders, and startup logs |
| Servlet context parameter | `web.xml`, Context `<Parameter>` | Check descriptors and `ServletContext.getInitParameter()` |
| JNDI Resource | Context descriptor, `server.xml` `GlobalNamingResources`, `ResourceLink` | Inspect resources bound into the application's namespace |
| Spring configuration | Config files, profiles, environment, system properties, and other Spring sources | Use Actuator/config diagnostics appropriately, safe logging, or inspect Spring `Environment` |
| Direct Java reads | `System.getProperty()`, `System.getenv()`, or files | Check the exact API and fallback order defined by the application |

For example, if a Connector uses `${tomcat.http.port}`, check the Java system property read by Tomcat Digester. If Spring uses `${ORDERS_SERVICE_URL}`, check Spring `Environment` and Spring configuration sources. If the application looks up `java:comp/env/jdbc/OrdersDB`, check the JNDI binding; changing `ORDERS_DB_URL` has no effect if the JNDI resource does not reference that variable.

Maintain a configuration reference document for important keys, noting:

- Key name and business/technical meaning.
- Component reading the key (Tomcat, Servlet API, Spring, JNDI, or Java code).
- Value source and precedence rules.
- Whether it is required, data type, and valid values.
- Whether it contains secrets or sensitive data.
- Owner, applicable environments, and change workflow.

## 6. Managing Secrets and Sensitive Data

Database passwords, API tokens, private keys, and credentials should not live in Git, WARs, images, or logs. Use the platform's secret manager, vault, secret files mounted with restricted permissions, or organization-approved injection mechanisms.

Practical principles:

- Provision secrets only to the service and environment that need them; do not share production credentials with development.
- Restrict read permissions on secret files to the OS account running Tomcat.
- Avoid placing secrets on `-D...` command lines if process lists or diagnostics can read them.
- Do not print all system properties, environment variables, or DataSource URLs containing credentials to logs.
- Establish a credential rotation workflow and test connectivity after changes.
- Separate configuration administration privileges from application deployment privileges where strict controls are required.

Environment variables are convenient for container and service manager configuration, but can often be read by other users or processes with sufficient privileges on the host. Read-only secret files with tight permissions or fetching directly from a secret manager usually provide better control; the final choice depends on the deployment platform.

## 7. Validating Configuration Before Startup

Placeholders missing values or having invalid types can prevent Tomcat from parsing configuration or starting Connectors/Resources as expected. Validate required variables before restarting.

Example `setenv.sh` validating the port before passing it to the JVM:

```bash
: "${TOMCAT_HTTP_PORT:?TOMCAT_HTTP_PORT must be set}"
case "$TOMCAT_HTTP_PORT" in
  *[!0-9]*|'')
    echo "TOMCAT_HTTP_PORT must be numeric" >&2
    exit 1
    ;;
esac

export CATALINA_OPTS="${CATALINA_OPTS:-} \
  -Dtomcat.http.port=${TOMCAT_HTTP_PORT}"
```

This is minimal validation for a numeric port example. In real configurations, also validate valid port ranges, hostnames, URLs, timeouts, pool limits, and the presence of keystore/secret files. Avoid silent defaults for mandatory production settings; missing critical variables should fail deployment early with a clear error message.

After making changes, verify in sequence:

1. Review `setenv` files, systemd unit/drop-in, or Windows Service configuration.
2. Check environment variables and system properties under the exact service account/context.
3. Validate XML syntax and configuration file paths.
4. Restart the exact Tomcat instance.
5. Read startup logs for unresolved placeholders, Connector bind failures, or JNDI resource initialization failures.
6. Hit health endpoints and verify the application connects to the target environment's dependencies.
7. Record the applied configuration (excluding secrets) alongside the artifact version and deployment timestamp.

## 8. Diagnosing Common Errors

| Symptom | Possible cause | Inspection direction |
|---|---|---|
| Tomcat fails to start after adding `${...}` | Property missing, property source not enabled, or invalid value | Check JVM options, service env, and parser/configuration logs |
| Connector reports invalid port | Empty placeholder, non-numeric characters, or port out of range | Validate values before startup; inspect resolved `server.xml` |
| `Address already in use` | Two Connectors/instances use the same port | Check port bindings, `CATALINA_BASE`, and other services |
| Works in terminal but fails under systemd | Service does not inherit variables from shell profile | Use `EnvironmentFile`, unit/drop-in, and inspect service environment |
| Environment variable not replaced in Tomcat XML | `EnvironmentPropertySource` not configured or wrong key name | Check `org.apache.tomcat.util.digester.PROPERTY_SOURCE` and variable name |
| Spring placeholder not resolved | Configuration belongs to Spring while only Tomcat's property source was enabled | Check Spring `Environment`, profiles, and application config files |
| JNDI lookup fails | Wrong resource name, scope, or `ResourceLink`; resource failed to initialize | Check Context descriptor, `GlobalNamingResources`, and naming/resource logs |
| Application connects to wrong database | Wrong environment value or another config source wins precedence | Check URL used by the app, JNDI binding, and framework configuration |
| Secret exposed in logs/process list | Sensitive settings passed on command line or logged | Rotate secret, remove logging, and switch to a safer secret source |
| Config file edited but behavior unchanged | Target component not restarted/reloaded or wrong `CATALINA_BASE` edited | Verify PID, `CATALINA_BASE`, file timestamps, and startup logs |

When inspecting runtime configuration, do not dump all environment variables or system properties into production logs. Log only non-sensitive key names, sources, and present/absent status; for secrets, confirm only that they were supplied without displaying their values.

## 9. Environment-Based Deployment Workflow

A suitable workflow for Tomcat applications can include:

1. **Build:** produce an immutable WAR, tagged with version or checksum to identify the artifact.
2. **Prepare environment:** set up `CATALINA_BASE`, Context descriptors, and service configuration for dev/test/staging/production.
3. **Supply configuration:** pass system properties or environment variables to Tomcat; supply secrets via a secret manager or protected files.
4. **Validate:** verify required keys, data types, endpoints, ports, JNDI resources, and file permissions.
5. **Deploy:** deploy the same artifact to the target environment and restart/reload per operational procedure.
6. **Smoke test:** verify health endpoints, database, message broker, mail sandbox/gateway, and dependent services.
7. **Observe:** monitor startup logs, error rates, latency, pool usage, and application logs.
8. **Rollback:** retain the previous artifact and configuration snapshot; restore both components when needed while handling data migrations under a separate plan.

Production configuration changes are also operational changes. Review diffs, restrict edit permissions, version configurations, and record who/when/why. For changes requiring a restart, plan request draining or rolling restarts to minimize disruption.

## 10. Combined Example: Same WAR Running in Staging and Production

Suppose an application uses a Tomcat Context descriptor to declare its DataSource and Servlet context parameter. Tomcat XML configuration uses system properties:

```xml
<Context>
    <Parameter name="orders.mode" value="${orders.mode}" override="false" />

    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="${orders.db.url}"
        username="${orders.db.username}"
        password="${ORDERS_DB_PASSWORD}"
        maxActive="30"
        maxIdle="10" />
</Context>
```

In staging's `setenv.sh`:

```bash
export CATALINA_OPTS="${CATALINA_OPTS:-} \
  -Dorg.apache.tomcat.util.digester.PROPERTY_SOURCE=org.apache.tomcat.util.digester.EnvironmentPropertySource \
  -Dorders.mode=staging \
  -Dorders.db.url=jdbc:postgresql://staging-db.internal:5432/orders \
  -Dorders.db.username=orders_staging"
```

In production's `setenv.sh`:

```bash
export CATALINA_OPTS="${CATALINA_OPTS:-} \
  -Dorg.apache.tomcat.util.digester.PROPERTY_SOURCE=org.apache.tomcat.util.digester.EnvironmentPropertySource \
  -Dorders.mode=production \
  -Dorders.db.url=jdbc:postgresql://orders-db.internal:5432/orders \
  -Dorders.db.username=orders_runtime"
```

`ORDERS_DB_PASSWORD` is injected into the service environment from a secret store or restricted secret file; `EnvironmentPropertySource` has been enabled as shown earlier so Tomcat can substitute the placeholder while reading the Context descriptor. Do not commit secret files to the repository. This example keeps passwords out of the WAR and version-controlled configuration files.

Both environments deploy the exact same `orders.war`, yet each Tomcat instance reads its own environment's Context descriptor and system properties. The application gets `orders.mode` from `ServletContext` and the DataSource from JNDI. During incident investigation, operators can confirm the selected mode and database host without printing passwords.

## 11. Configuration Design Checklist

- [ ] Artifact is identical across environments and contains no environment-specific endpoints/credentials.
- [ ] Every key has a clear name, data type, description, source, and owner.
- [ ] Tomcat placeholders are distinguished from framework placeholders.
- [ ] `EnvironmentPropertySource` is enabled only when environment variables are needed in Tomcat XML.
- [ ] `CATALINA_BASE` and service environment point to the right environment/instance.
- [ ] No secrets exist in Git, WARs, images, logs, or unprotected command lines.
- [ ] Mandatory configuration is validated prior to startup.
- [ ] JNDI resources and connection pools fit total instance count.
- [ ] Smoke tests, post-deploy observation, and a configuration rollback plan are in place.

## Conclusion

Property replacement allows Tomcat to receive configuration values from Java system properties and, when `EnvironmentPropertySource` is enabled, from environment variables. Environment-specific configuration should be supplied outside the WAR, tied to the right `CATALINA_BASE` and service, while applications use the Servlet API, JNDI, or frameworks to read business configuration. By clearly separating Tomcat's resolver from framework resolvers, managing secrets properly, and validating configuration before startup, the exact same artifact can be deployed consistently across development, test, staging, and production.

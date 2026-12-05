# Separating Environment Configuration and Managing Repository Access Secrets

Spring Session typically needs to connect to a shared data store such as Redis or a relational database via JDBC. When an application is deployed across developer machines, test environments, staging, and production, connection details and operational policies can differ. If server addresses, passwords, or environment-specific settings are mixed into source code, deployments easily break and sensitive credentials risk exposure.

Separating environment configuration allows the same application artifact to run in multiple environments with appropriate values. Managing repository access secrets ensures credentials are granted only to the processes that need them, permissions are scoped, and credential rotation is controlled. Both practices are especially critical when multiple Spring instances share access to a session store.

## 1. Distinguish Regular Configuration from Secrets

Not all configuration carries the same sensitivity. Before choosing where to store values, classify the data:

| Configuration Type | Examples | Appropriate Management Approach |
| --- | --- | --- |
| General configuration | Session timeout, cookie name, save mode | `application.yml` or shared configuration |
| Environment-specific configuration | Redis host, database port, namespace, TLS enabled | Profiles or environment variables |
| Access secrets | Redis password, database password, tokens | Secret store, mounted secret files, or securely injected environment variables |
| Deployment configuration | Replica count, resource limits, service addresses | Deployment platform such as Kubernetes or cloud infrastructure |

Hostnames and database names are typically not passwords, yet they can still reveal infrastructure topology. Expose them only as needed. Values such as passwords, access tokens, private keys, and credentials must be treated as secrets.

Do not place secrets in Git, Docker images, committed YAML files, logs, error messages, or documentation. Removing a password from a newer version of a file does not remove copies already sitting in Git history. If a credential is accidentally committed or leaked, revoke and rotate it before cleaning up repository history.

## 2. Use Shared Configuration and Spring Profiles

Spring Boot supports multiple configuration sources, including `application.yml`, profile-specific config files, environment variables, command-line arguments, and imported configuration sources. These sources are merged according to Spring Boot's precedence order. Values from higher-precedence sources override defaults in config files.

A clear organizational layout is:

- `application.yml` contains shared settings, with no passwords.
- `application-local.yml` contains values for developer machines.
- `application-test.yml` contains testing settings.
- `application-staging.yml` and `application-prod.yml` contain environment-specific deployment values.
- Credentials are injected from a secret store or secret mechanism provided by the deployment platform.

Example `application.yml` for an application using Spring Session Redis:

~~~yaml
spring:
  session:
    timeout: 30m
    redis:
      namespace: ${APP_SESSION_NAMESPACE:spring:session:shop}
      flush-mode: on-save
      save-mode: on-set-attribute
  data:
    redis:
      timeout: 2s
      connect-timeout: 1s
~~~

This file contains shared values. The namespace can be overridden per environment. Replicas within the same environment must use the same namespace to read the same set of sessions. Each environment should have its own namespace so sessions from developer machines, staging, and production do not mix.

Example `application-local.yml`:

~~~yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
~~~

Example `application-prod.yml`:

~~~yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      ssl:
        enabled: true
  session:
    redis:
      namespace: ${APP_SESSION_NAMESPACE:spring:session:shop:prod}
~~~

Placeholders like `${REDIS_HOST}` require a value supplied by the environment or another config source. If a required variable is missing, the application will fail to initialize the configuration. This is helpful behavior for production because missing credentials should be caught immediately at startup. Non-sensitive values can have defaults, such as Redis port `6379`; never put dummy passwords or production passwords as default values.

Activate the profile from outside the application, for example:

~~~bash
SPRING_PROFILES_ACTIVE=prod
~~~

In PowerShell:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = "prod"
java -jar app.jar
~~~

Do not set `spring.profiles.active` inside a profile-specific configuration file like `application-prod.yml`. Profiles should be selected from the runtime environment, command-line arguments, or an external config source. This allows the same artifact to deploy to different environments without repackaging.

Some property names and syntax can change between Spring Boot versions. Cross-check configurations against the Boot version your project uses, especially during major upgrades. The examples above use common Spring Boot properties for Redis and Spring Session; do not copy configurations verbatim from another version without verifying the corresponding configuration metadata.

## 3. Environment-Specific JDBC Configuration

When using Spring Session JDBC, database connection details belong in the `DataSource` configuration. Instances must connect to the same database and schema for that environment to share session data.

Example production configuration snippet:

~~~yaml
spring:
  datasource:
    url: ${SESSION_DB_URL}
    username: ${SESSION_DB_USERNAME}
    password: ${SESSION_DB_PASSWORD}
    hikari:
      maximum-pool-size: 20
      connection-timeout: 3000
  session:
    jdbc:
      initialize-schema: never
      table-name: SPRING_SESSION
    timeout: 30m
~~~

`SESSION_DB_URL`, `SESSION_DB_USERNAME`, and `SESSION_DB_PASSWORD` are supplied by the environment or secret manager. Pool sizes and timeouts must be tuned based on replica count, real load, and database connection limits. For example, `maximum-pool-size: 20` does not fit every system; with 10 replicas, this setting can allow up to roughly 200 connections across application pools.

In production, `initialize-schema: never` is typically appropriate when the schema is managed by a separate migration workflow. The application runtime account only needs permissions to operate on session tables as needed. The migration account can hold privileges to create or alter tables, but that high-privilege account should not be used as the routine credential for every instance. For test environments using fresh databases, schema initialization can be enabled in a way appropriate to your Spring Boot version and testing strategy.

Do not share the production database for automated testing. Each environment needs its own database or schema, access permissions, and retention policy.

## 4. Supplying Secrets to the Application

The application needs to receive credentials at startup or from an integrated secret management mechanism. Common options include:

### Environment Variables

The deployment platform can pass `REDIS_PASSWORD` or `SPRING_DATA_REDIS_PASSWORD` to the application process. Spring Boot supports mapping environment variable names to configuration property names.

For local runs, you can set variables in the terminal before starting:

~~~bash
export SPRING_DATA_REDIS_PASSWORD='password-from-local-secret-store'
export SPRING_PROFILES_ACTIVE=local
java -jar app.jar
~~~

Never put commands containing real passwords in committed scripts, shared terminal histories, or CI logs. On developer machines, use a personal secret store or a local environment variable tool. Any `.env` file used by developer tooling must stay out of Git and contain only credentials with no production access.

Environment variables are convenient, yet can leak via process dumps, diagnostic tools, pipeline configs, or host access. Restrict which users and processes can read environment variables, avoid printing the entire environment while debugging, and prefer mounted secret files or a secret manager when supported by the platform.

### Mounted Secret Files

Spring Boot supports importing configuration via config trees. Each file in a mounted directory represents one property; the filename is the property name and the file contents are the value.

Example production configuration:

~~~yaml
spring:
  config:
    import: "configtree:/run/secrets/"
~~~

If `/run/secrets/` contains a file named `spring.data.redis.password`, Spring Boot reads that file's contents as the `spring.data.redis.password` property. Additional files such as `spring.data.redis.username`, `spring.datasource.password`, or `spring.datasource.username` can also be mounted. The import path in production should be mandatory so the application does not silently start without credentials; only use the `optional:` prefix when a missing directory is genuinely acceptable, such as in a specific development setup.

File read permissions must be restricted to the user running the application. Do not mount the entire secrets directory into containers that do not need those secrets. Do not bake secret contents into images during build time; mount secrets at container runtime so credentials can be rotated without rebuilding images.

### Secret Managers and Orchestration Platforms

In larger systems, credentials can be retrieved from a cloud secret management service or a tool such as Vault. A secret manager can provide authorization, auditing, secret versioning, and credential rotation. The application or deployment platform must be granted a dedicated identity to read only the secrets it needs.

With Kubernetes, teams typically separate:

- `ConfigMap` for non-sensitive settings like host, port, profile, and namespace.
- `Secret` for passwords or tokens.

Kubernetes `Secret` objects represent data as Base64-encoded strings in manifests/APIs; Base64 is not security encryption. Protect RBAC permissions, enable encryption at rest for Secrets in etcd per cluster policy, restrict read access, avoid committing manifests containing real secret values, and avoid granting broad `list` or `watch` permissions to accounts that do not need them. Secrets can be mounted as files or injected into environment variables depending on deployment design.

Do not dump all configuration into a single `Secret` purely for deployment convenience. Clear data classification enables fine-grained permissions and independent changes.

## 5. Keep Configuration Consistent Across Instances

Spring Session allows multiple instances to access the same repository. For that to work reliably, every instance in the same cluster must agree on values that affect finding and interpreting sessions:

- Same Redis/database endpoint or cluster.
- Same Redis namespace or same JDBC database/schema and table names.
- Same cookie configuration, cookie name, and cookie scope.
- Same session timeout and compatible save modes.
- Same serialization format and data versions readable by all running application versions.

Replicas need the same credential or identities with equivalent permissions to access the session store. Never let individual replicas point to different Redis instances due to drifted environment variables. Within an environment, supply configuration from a single canonical source, such as one `ConfigMap` and one `Secret` shared by the entire Deployment.

Across environments, separate endpoints, credentials, and namespaces. For example, `spring:session:shop:staging` and `spring:session:shop:prod` help prevent accidentally reading the wrong data. Namespaces are not an authorization boundary; you still need Redis ACLs or database privileges to prevent staging applications from accessing production data.

A common configuration failure occurs when multiple replicas run, yet only one replica receives a new password, or some replicas use an old namespace. The result can be intermittent authentication failures, sessions appearing and disappearing, or inconsistent user logouts. When changing configuration, roll out via a synchronized deployment process and observe the status of all replicas.

## 6. Restrict Permissions on the Session Store

Application credentials should grant only the permissions required for session operations:

- For Redis, create a dedicated user and use ACLs to restrict keys by namespace and limit commands to those required by Spring Session. Test the actual command set used by your running library version before applying overly strict ACLs.
- For JDBC, create a dedicated database user for the application and restrict permissions to the session tables. Separate the migration account holding DDL privileges from the runtime account if your deployment pipeline supports it.
- Do not use Redis admin accounts, database owners, or root merely because initial setup feels easier.
- Do not share one credential between production and staging, or across independent applications.

Connections from the application to the data store should traverse a private network and use TLS when supported by infrastructure. When enabling TLS, configure the trust store or CA properly and verify server certificates. Do not disable certificate verification as a quick workaround for connection errors.

A session ID is sensitive data because anyone possessing a valid session ID may be able to hijack another user's session. Do not log cookies or session IDs. Restrict access to Redis and databases, encrypt traffic in transit, protect backups, and consider encrypting session payloads if your system's security requirements demand it. `HttpOnly`, `Secure`, and `SameSite` cookies help protect the browser side, but do not replace securing the session store itself.

## 7. Rotate Credentials Safely

Passwords may need periodic rotation or immediate rotation upon suspected exposure. Rotating credentials in a multi-instance system requires coordination between the data store and the application.

A safe workflow typically includes these steps:

1. Create a new credential with equivalent permissions and the minimum required scope.
2. If the data store supports multiple simultaneous credentials, keep the old credential active during the transition window.
3. Update the `Secret` or secret manager to supply the new credential to the application.
4. Redeploy or refresh configuration via a supported mechanism; do not assume every Redis connection bean or connection pool automatically picks up new values just because a secret file changed.
5. Confirm all replicas connect successfully, read and write sessions cleanly, and no instance is still using the old credential.
6. Revoke the old credential once the transition is confirmed complete.

With JDBC, note that connection pools may keep existing connections authenticated with the old credential. Updating a config file does not necessarily refresh open connections. With Redis, clients may also need to re-establish connections after credentials change. How this is handled depends on the client library, deployment platform, and how the application manages connection lifecycles.

If maintaining two credentials simultaneously is not possible, plan a maintenance window or controlled cutover to avoid all replicas losing access at once. Always test rotation procedures in staging and keep a rollback path to a valid credential if a new rollout fails. When a credential is compromised, prioritize revoking it and minimizing exposure window over extending a long transition.

## 8. Test Configuration and Handle Failures

Tests should prove that the application picks up the right configuration per environment and that multiple instances share the same session store. You can structure tests in layers:

| Test | What to Verify |
| --- | --- |
| Local configuration test | Application uses local endpoints and requires no production credentials |
| Profile test | Active profile is selected from the deployment environment and overrides apply accurately |
| Missing secret test | Application fails clearly when a required credential is absent |
| Invalid credential test | Authentication errors are detected and logged safely |
| Two-instance test | Two instances read and update sessions in a shared store |
| Environment isolation test | Staging cannot access production session data |
| Rotation test | Replicas transition to a new credential without unexpected loss of session access |

When running Redis or a database in containers for integration tests, create an isolated store per test run and tear it down afterward. Never use production data for testing. At a minimum, verify creating a session on instance A and reading it back from instance B with the same cookie.

When the session store is unreachable, Spring Session may fail to load or save sessions during request processing. Configure sensible connect timeouts, read timeouts, and connection pools; monitor authentication failures, connection counts, latency, and store health. Do not automatically fall back to local in-memory sessions when Redis/JDBC fails unless a synchronization strategy is explicitly designed, because instances can diverge into conflicting sessions.

Error messages and logs should indicate the error category, environment, instance, and target service to the extent needed for investigation. Never print passwords, tokens, secret contents, cookies, or session IDs. Management endpoints such as Actuator `env` and `configprops` can expose configuration details; if enabled, restrict access and ensure sensitive values are masked appropriately. Never expose configuration diagnostic endpoints to the public Internet.

## 9. Kubernetes Deployment Example

A common separation puts hosts and namespaces in a `ConfigMap` and credentials in a `Secret`, then mounts or injects them into a `Deployment`. The condensed example below illustrates how references work; actual `Secret` values must be provisioned from a secret manager or cluster security workflow.

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-session-config
data:
  SPRING_PROFILES_ACTIVE: "prod"
  REDIS_HOST: "redis-primary.internal"
  REDIS_PORT: "6379"
  APP_SESSION_NAMESPACE: "spring:session:shop:prod"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: shop-api
  template:
    metadata:
      labels:
        app: shop-api
    spec:
      containers:
        - name: app
          image: registry.example/shop-api:1.0.0
          envFrom:
            - configMapRef:
                name: shop-session-config
          env:
            - name: REDIS_USERNAME
              valueFrom:
                secretKeyRef:
                  name: shop-session-credentials
                  key: username
            - name: REDIS_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: shop-session-credentials
                  key: password
~~~

In this example, `application-prod.yml` uses the placeholders `${REDIS_HOST}`, `${REDIS_PORT}`, `${REDIS_USERNAME}`, and `${REDIS_PASSWORD}`. The `ConfigMap` holds non-sensitive settings; the `Secret` holds the username and password. The manifest illustrates how `Secret` references work and contains no real secret values. In real deployment pipelines, restrict `Secret` read permissions and consider mounting them as files if you want to avoid exposing credentials in process environment variables.

When changing a `Secret` injected as environment variables, running containers usually do not pick up the new values automatically; trigger a rollout so new processes receive the updated configuration. If mounting a `Secret` as a file, the platform may update the mounted contents, but the application must still support reloading and recreating connections. Do not treat a file change alone as proof that the new credential is actively in use.

## 10. Pre-Production Checklist

- [ ] Production profile is selected from deployment configuration.
- [ ] No passwords or tokens exist in Git, images, logs, or committed config files.
- [ ] Host, namespace, timeout, and TLS are configured per environment.
- [ ] All replicas use the same repository, namespace, and compatible settings.
- [ ] Staging and production have separate credentials, endpoints, and data partitions.
- [ ] Redis/database accounts hold only the minimum required privileges.
- [ ] Secrets are provisioned through a managed source with access control and auditing.
- [ ] Connections are protected by TLS when required by infrastructure policy.
- [ ] Missing or invalid credentials are detected without leaking secret values.
- [ ] Credential rotation workflow has been tested.
- [ ] Logs and management endpoints do not expose passwords, cookies, or session IDs.
- [ ] Alerts exist for connection errors, authentication failures, latency, and session store capacity.

Separating environment configuration allows a single Spring artifact to run consistently across environments; proper secret management limits risk when connecting to Redis or JDBC. With Spring Session, take special care to keep replicas in the same environment sharing one store and namespace while isolating credentials and data across environments. When configuration, authorization, and secret rotation are deliberately managed, sessions can be shared reliably across the cluster without turning data store credentials into part of the source code.

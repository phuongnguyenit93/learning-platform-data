# Restricting Privileges of Accounts and Configuration Used to Run the Tool

A CLI can read files, modify data, call APIs, or change resources in a deployment environment. If the tool runs under an administrative account, shares credentials with other applications, or receives overly broad configuration, a single command bug can cause far greater damage than intended.

The principle of least privilege requires every identity to hold only the permissions needed to complete its job, within the necessary resource scope and time window. For Spring Shell, you must evaluate the OS account running the JVM, the operator identity, the database account, cloud/service permissions, and runtime configuration simultaneously. These layers are independent: Spring profiles select configuration, while access rights must be enforced through corresponding authorization and ACL mechanisms.

## 1. Distinguishing identities in a CLI

A command-line tool can operate with several distinct identities:

| Identity | Where it is used | Permissions to restrict |
|---|---|---|
| Command runner | The person opening the terminal or launching a script | Operations that person is permitted to request |
| OS process account | User/group running the JVM | Files, directories, devices, sockets, and processes the JVM can access |
| Database principal | Username/role in JDBC connections | Schemas, tables, sequences, functions, and SQL operations |
| Workload/service identity | Cloud, secret manager, APIs, or message brokers | Resources and APIs the workload is allowed to invoke |
| Spring Security `Authentication` | In-application authorization context | Authorities/permissions granted to the current principal |

These identities are not automatically identical. For instance, `System.getProperty("user.name")` may reveal the username reported to the JVM, yet it is not trustworthy authentication proof for granting administrative privileges. Similarly, a process running under an OS account able to read config files does not imply the operator typing commands has permission to modify all database records.

Clearly define each identity and where it is authenticated. Never share a single administrative account across interactive user terminals, batch jobs, database migrations, and runtime applications.

## 2. Applying least privilege to operating system accounts

### Interactive tools

If a user launches the CLI directly from a terminal, the process normally runs under that user's OS account. Preserve the current user's normal permissions and request elevation only for operations that genuinely require it.

Never tell users to run the entire CLI as `root`, `Administrator`, or under `sudo` just because one rarely used command needs elevated access. When the entire JVM runs with administrative privileges, any bug in a parser, library, file importer, or other command can exploit those privileges.

### Automated tools

For cron, systemd, Windows Services, or CI runners, create a dedicated workload identity. That account should only:

- Read the JAR and required configuration files.
- Read only the authorized input directory.
- Write only to designated output, log, or checkpoint directories.
- Open network connections only to required endpoints and ports.
- Read secrets provisioned specifically for that workload.

Automated accounts typically need no interactive login shell, software installation rights, machine administrator privileges, or read access to other users' home directories.

### Example creating a dedicated Linux account

```bash
sudo groupadd --system catalog-cli
sudo useradd --system --gid catalog-cli --no-create-home --shell /usr/sbin/nologin catalog-cli
sudo install -d -o root -g catalog-cli -m 0750 /opt/catalog-cli
sudo install -d -o root -g catalog-cli -m 0750 /etc/catalog-cli
sudo install -d -o catalog-cli -g catalog-cli -m 0750 /var/lib/catalog-cli
sudo install -d -o root -g catalog-cli -m 0750 /var/lib/catalog-cli/in
sudo install -d -o catalog-cli -g catalog-cli -m 0750 /var/lib/catalog-cli/out
sudo install -d -o catalog-cli -g catalog-cli -m 0750 /var/lib/catalog-cli/state
sudo install -d -o catalog-cli -g catalog-cli -m 0750 /var/log/catalog-cli
```

In this example:

- `/opt/catalog-cli` holds the artifact; the runtime user needs only read access.
- `/etc/catalog-cli` holds configuration; the runtime user gets group read access.
- `/var/lib/catalog-cli/in` holds input data; the runtime needs only read access.
- `/var/lib/catalog-cli/out` and `/var/lib/catalog-cli/state` hold output/checkpoints that the tool needs to write.
- `/var/log/catalog-cli` stores logs when the application does not rely on the service manager's stdout/stderr.

Adjust owners and groups to match your deployment setup. Never grant write access to the directory containing the JAR if the process only needs to run that artifact.

### Running systemd with a restricted user and group

Example unit file for a batch command:

```ini
[Service]
Type=oneshot
User=catalog-cli
Group=catalog-cli
WorkingDirectory=/var/lib/catalog-cli
ExecStart=/usr/bin/java -Dspring.shell.interactive.enabled=false -jar /opt/catalog-cli/catalog-cli.jar customer-import --input=/var/lib/catalog-cli/in/customers.csv
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/var/lib/catalog-cli/out /var/lib/catalog-cli/state /var/log/catalog-cli
```

`User` and `Group` establish the process's OS identity. `ProtectSystem=strict` mounts the filesystem mostly read-only inside the service sandbox; `ReadWritePaths` opens write access solely for output, state, and logs. The input directory remains read-only. Test hardening flags against your systemd version and actual application, as the tool may need temporary directories, certificates, or sockets.

For Windows Services, use a dedicated service identity and NTFS ACLs granting only the necessary read access to JAR/config, read access to inputs, and write access to outputs. Avoid running services as LocalSystem or an over-privileged domain account when the job does not need those privileges.

## 3. Assigning filesystem permissions per directory

Read and write permissions should be separated by role:

| Path | Typical runtime permissions needed |
|---|---|
| JARs and libraries | Read/execute |
| Non-sensitive config files | Read |
| Files containing credentials | Read only for the specific user/group or secret provider |
| Input directories | Read; no write needed for import-only tools |
| Output directories | Write restricted to the specific destination directory |
| Log/checkpoint directories | Write per retention policy |
| Installation and migration directories | Writable only by deployment/admin accounts |

Example Linux setup allowing only owner read/write and group read:

```bash
sudo chown root:catalog-cli /etc/catalog-cli/application-prod.yml
sudo chmod 0640 /etc/catalog-cli/application-prod.yml
sudo chown root:catalog-cli /opt/catalog-cli/catalog-cli.jar
sudo chmod 0640 /opt/catalog-cli/catalog-cli.jar
```

If a file contains secrets, lock permissions down even further and prefer a secret manager or mounted secret file. Never put secrets inside configuration files readable by every user.

### Restricting user-supplied paths

Options like `--input` or `--output` are untrusted input. Never let users pick arbitrary system files simply because the JVM has OS permission to read them.

Example verifying that an input file lies inside the permitted directory:

```java
import java.io.IOException;
import java.nio.file.Path;

public Path resolveInput(Path allowedRoot, String requested) throws IOException {
    Path root = allowedRoot.toRealPath();
    Path candidate = root.resolve(requested).normalize();
    Path realCandidate = candidate.toRealPath();

    if (!realCandidate.startsWith(root)) {
        throw new SecurityException("Input path is outside the allowed directory");
    }
    if (!java.nio.file.Files.isRegularFile(realCandidate)
            || !java.nio.file.Files.isReadable(realCandidate)) {
        throw new SecurityException("Input file is not readable");
    }
    return realCandidate;
}
```

`normalize()` removes `..` components syntactically; `toRealPath()` resolves the real path and symbolic links. Calling `normalize()` alone is insufficient if a caller can create symlinks pointing outside the allowed directory. For output files, verify the real parent directory, write permissions, symlinks, and overwrite policy before opening the file.

Validating a path and then opening the file can still suffer from race conditions if untrusted users can alter directories or symlinks between the two steps. Ensure root directories cannot be modified by untrusted users; under strict threat models, use file-opening APIs that control symlinks and retain a handle to the verified file rather than resolving and reopening by name.

## 4. Creating a dedicated database role for runtime

Never use a database owner, superuser, or migration account for routine command execution. Create a runtime role with only the privileges the commands require.

PostgreSQL example for a tool that reads and writes only specific tables in schema `app`:

```sql
CREATE ROLE catalog_cli_runtime LOGIN;

GRANT CONNECT ON DATABASE catalog TO catalog_cli_runtime;
GRANT USAGE ON SCHEMA app TO catalog_cli_runtime;
GRANT SELECT, INSERT, UPDATE
    ON TABLE app.customer, app.import_run, app.import_result
    TO catalog_cli_runtime;
GRANT USAGE
    ON SEQUENCE app.import_run_id_seq, app.import_result_id_seq
    TO catalog_cli_runtime;
```

This example omits `DELETE`, `TRUNCATE`, `CREATE`, role creation, and grant options. If commands only read data, drop `INSERT` and `UPDATE`. If a command must delete data, consider granting access via a separate role or a controlled database function instead of granting `DELETE` to all commands.

The role created above does not include a password in the sample statement. Configure an environment-appropriate authentication mechanism (such as client certificates or passwords provisioned by a secret manager); never place passwords directly into migration scripts or repositories. When only a few columns need updates, consider column-level `GRANT UPDATE (column_a, column_b)` instead of full-table update privileges.

Sequence privileges are independent of table privileges in PostgreSQL. If `INSERT` calls `nextval()` to generate IDs, `USAGE` is typically required; grant `SELECT` or `UPDATE` only if business logic truly needs `currval()` or sequence modification. Never assume table `GRANT`s automatically include sequence privileges.

### Separating migration principals from runtime principals

A common model:

| Principal | Privileges |
|---|---|
| `catalog_schema_owner` | Owns schemas/objects; runs migrations in deployment pipelines |
| `catalog_cli_runtime` | Only `SELECT`/`INSERT`/`UPDATE` on required business tables |
| `catalog_cli_readonly` | Read-only reporting or status inspection |
| `catalog_cli_cleanup` | Bounded delete permissions, used only in dedicated cleanup jobs when needed |

Never place the schema owner's password in the CLI runtime's `application-prod.yml`. Migration credentials should be provisioned separately in deployment pipelines and revoked or unavailable to the runtime process.

## 5. Restricting access to APIs and cloud resources

If the CLI calls cloud providers, secret managers, object storage, or internal REST APIs, grant the workload permissions scoped to exact resources and actions.

Examples:

- An export tool needs read access only within one bucket/prefix.
- An import tool needs write access only to a designated prefix.
- A deployment tool needs update access only for one resource group in one environment.
- A secret-reading tool needs access only to specific named secrets/versions.

Avoid granting `Administrator`, `Owner`, `*:*`, or wildcard secret-read permissions just to get a command working. Never share one cloud role across dev, staging, and production when permissions or data scopes differ.

For CI/CD, prefer workload identity federation or short-lived platform-issued credentials. If static credentials are unavoidable, narrow their scope, store them in a secret manager, rotate them regularly, and maintain a revocation process for exposures.

Never embed access keys, private keys, or tokens inside JARs, Docker images, Git repositories, or script files. Never write secrets to command logs or output.

## 6. Authorizing operations at the command/service layer

OS and database permissions do not replace business authorization. A database account may be allowed to `UPDATE` the `user_account` table, yet an operator may only be allowed to disable users belonging to a specific group.

Check permissions on the service method executing the action. Do not merely hide a command from `help` or omit a menu item; users can still invoke the command directly if it remains registered.

### Using Spring Security method security

Spring Security supports method-level authorization via `@PreAuthorize`, `@PostAuthorize`, and related annotations. Enable method security explicitly:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class CliAuthorizationConfiguration {
}
```

Then protect the service method:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class UserAdministrationService {

    @PreAuthorize("hasAuthority('tool:user:disable')")
    public void disableUser(String userId) {
        // Load target, validate scope and update its status.
    }
}
```

`@PreAuthorize` takes effect only when the method is called through a Spring-managed proxy and `SecurityContext` holds an authenticated `Authentication` with the required authority. Spring Shell does not automatically establish an authenticated user identity simply because someone opened a terminal. The CLI application must integrate a login step, identity provider, or workload identity and set the context before calling services.

For long-lived shells that allow signing in or switching operators within the same process, scope `SecurityContext` to each invocation or authenticated session. Whenever the application sets the context manually, always clear or restore it in `finally` when that scope ends so the previous principal cannot accidentally leak into the next command.

The Spring Boot Security starter does not automatically enable method security. Nor are unannotated methods automatically protected just because `@EnableMethodSecurity` was added; review all service methods with side effects and enforce a default-deny policy.

### Never treat command options as proof of permission

The following is not authorization:

```text
user disable --id=123 --admin=true --force
```

`--admin=true` and `--force` are merely caller-supplied input. Never use them to self-assign roles or bypass permissions. If `--force` exists, it should only alter the confirmation workflow after the service has verified the caller holds permission to perform the action.

### When the CLI does not use Spring Security

You can build a dedicated `AuthorizationService` to check principals and permissions. Whichever approach is used, enforcement must occur in the service/use-case before side effects, obtain identity from an authenticated source, and deny when identity is missing or permissions are insufficient.

## 7. Environment-specific runtime configuration

Spring Boot externalized configuration supports loading values from YAML/properties files, profiles, environment variables, JVM system properties, and other sources. Use configuration to select endpoints, working directories, timeouts, and allowed features per environment.

Example `application.yml` with safe defaults:

```yaml
spring:
  shell:
    interactive:
      enabled: true

tool:
  workspace:
    input-directory: ./input
    output-directory: ./output
  operations:
    allow-delete: false
    allow-production-write: false
```

A `application-production.yml` profile can define production endpoints and directories:

```yaml
spring:
  shell:
    interactive:
      enabled: false

tool:
  workspace:
    input-directory: /var/lib/catalog-cli/input
    output-directory: /var/lib/catalog-cli/output
```

The `spring.shell.interactive.enabled` example applies to Spring Shell 4.x. If the application uses Spring Shell 3.x, verify the exact version because defaults and runner selection properties changed across minor versions.

`allow-delete` and `allow-production-write` in this example are custom application properties, not built-in Spring Shell properties. If the application uses them, explicitly bind and enforce them in code. A configuration flag does not replace principal authorization.

Activating a profile for a single run:

```bash
SPRING_PROFILES_ACTIVE=production \
SPRING_SHELL_INTERACTIVE_ENABLED=false \
java -jar catalog-cli.jar report-export --format=csv
```

In PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "production"
$env:SPRING_SHELL_INTERACTIVE_ENABLED = "false"
java -jar .\catalog-cli.jar report-export --format=csv
```

Profiles select a configuration set; they do not grant permissions to users. Never treat enabling an `admin` or `production` profile as proof that the principal holds administrative rights.

## 8. Managing property source precedence and configuration sources

Spring Boot loads configuration from multiple sources. Higher-precedence sources override values in lower-precedence config files. For a CLI, common sources include:

1. Default properties supplied by `SpringApplication`.
2. `@PropertySource` on configuration classes.
3. Config data, including `application.yml`, profile files, and external config files.
4. `RandomValuePropertySource` for `random.*` properties.
5. Environment variables.
6. JVM system properties (`-D...`).
7. `SPRING_APPLICATION_JSON`.
8. Command-line properties `--key=value`.

This is an abbreviated order of sources common in CLIs; Spring Boot also includes JNDI, servlet, and test-specific sources. Within config data, profile-specific files take precedence over non-profile files, and files external to the JAR override packaged files. Consult Spring Boot Externalized Configuration when multiple sources set the same property.

`spring.config.additional-location` adds external files/locations alongside defaults; `spring.config.location` replaces the default locations. For example:

```bash
java \
  -Dspring.config.additional-location=file:/etc/catalog-cli/ \
  -Dspring.profiles.active=production \
  -Dspring.shell.interactive.enabled=false \
  -jar /opt/catalog-cli/catalog-cli.jar report-export
```

Directory locations end with `/`. Protect config directories with OS permissions; users who are not authorized to alter runtime configuration should not have write permissions to those files.

Bootstrap properties such as `spring.config.location`, `spring.config.additional-location`, and `spring.profiles.active` must be available very early in startup. Set them via environment variables or JVM system properties before the application creates its context; do not rely on a late-loaded `@PropertySource` to select initial configuration files.

Never pass secrets in `-D...` or `--key=value` on the command line because values can appear in process listings, shell history, or wrapper logs. Use a secret manager or a protected secret mount.

## 9. Provisioning runtime secrets without embedding them in artifacts

Prefer the platform's secret manager or workload identity. When the deployment environment mounts secrets as files, Spring Boot can load a config tree:

```yaml
spring:
  config:
    import: "configtree:/run/secrets/"
```

Example mounted files:

```text
/run/secrets/
  spring.datasource.username
  spring.datasource.password
```

The filename becomes the property name and the file contents become the value. The application can consume `spring.datasource.username` and `spring.datasource.password` like standard configuration. For mandatory credentials, omit `optional:` so missing secrets halt startup.

Never commit secrets to `application-production.yml`. Never bake secrets into JARs or Docker images because artifacts can be distributed across environments and are hard to rotate once exposed.

## 10. Validating configuration and failing closed on insufficient privileges

Security-relevant configuration must have safe defaults and be validated at startup:

- Production endpoints must be explicit—never fall back to a test endpoint when configuration is missing.
- Input/output directories must lie inside permitted areas.
- The database username must be the runtime principal, not an owner or migration account.
- Mandatory secrets must exist and be readable by the exact runtime process identity.
- Interactive mode must be disabled in automation environments.
- Destructive operations must be disabled by default unless backed by corresponding policies and authorization.

If identity or required permissions cannot be verified, deny the operation. Never automatically retry under an admin account or enable a bypass mode just to “make the command work.”

A diagnostic command can display non-sensitive metadata:

```text
runtime profile: production
process user: catalog-cli
database principal: catalog_cli_runtime
workspace: /var/lib/catalog-cli
interactive mode: disabled
```

Never print passwords, tokens, secret file contents, or the entire `Environment`. If the application cannot safely determine the database principal, display `unknown` instead of guessing from a URL or environment variable name.

## 11. Auditing and monitoring privilege usage

For commands that modify data or resources, write a minimal audit event containing:

- Authenticated principal.
- Command/use-case name.
- Target resource or identifier.
- Timestamp and correlation/run ID.
- Outcome: allowed, denied, success, or failure.
- Invocation source: interactive, script, or automation.

Never record passwords, tokens, private keys, or sensitive data in audit events. For denied actions, record the missing permission or an appropriate reason code without exposing data the principal is not allowed to see.

Periodically review unused accounts, granted permissions, stale secrets, role memberships, and access logs. When team members depart or workloads retire, revoke their permissions and credentials.

## 12. Testing with least-privilege identities

Running tests with developer or admin accounts often masks permission bugs. Integration tests should use the actual runtime principal or a test role with equivalent privileges.

| Test case | Expected verification |
|---|---|
| OS user without read access to other directories | Command is denied when accessing outside the workspace |
| OS user with read-only input access | Import reads the file but cannot modify source files |
| Runtime DB role | Accesses only granted tables and operations |
| Migration role | Absent from the runtime environment |
| Principal lacking authority | Service method rejects before any side effects |
| Principal holding sufficient authority | Only authorized use-cases succeed |
| Missing `Authentication` | Sensitive commands fail closed by default |
| Profile missing required endpoint or secret | App stops or rejects commands with a clear config error |
| Config file modified by untrusted user | File permissions/ACLs block modification or startup validates config source |
| User passes `--force` or `--admin` | Does not elevate principal authorities |
| Script/CI | Uses configured workload identity or secret provider |
| Audit | Contains principal/action/result with zero secrets |

With Spring Security, you can use `@WithMockUser` in method security tests to check authorities. Also include at least one integration test proving the CLI actually populates `SecurityContext` properly; annotation-only tests do not verify the end-to-end terminal authentication flow.

## 13. Common mistakes

| Symptom | Cause | Fix |
|---|---|---|
| CLI requires root to read files | Misconfigured filesystem permissions or overly restrictive shared directory | Set proper owner/group/ACLs on the exact paths |
| Runtime uses database owner | Reused migration credentials | Create a dedicated runtime role with only required table/schema grants |
| User runs admin command even though menu is hidden | Only hid UI without checking authorization | Enforce permissions in the service/use-case |
| `@PreAuthorize` has no effect | `@EnableMethodSecurity` not enabled, call bypasses proxy, or missing Authentication | Verify security infrastructure and identity context |
| `production` profile treated as admin permission | Confused environment configuration with identity | Check authorities separately; never grant permissions based on profile |
| Users can edit config files | Improper file owner/group/ACLs | Grant write permissions only to deployment/config administrators |
| Secrets appear in process arguments | Passed secrets via `--password` or `-Dpassword` | Use a secret manager or protected config tree |
| Single service account shared across workloads | Poor traceability and large blast radius | Separate identities per application, environment, and task |
| Command with `--force` skips permission checks | Treated input as authority | Authenticate principal and verify permissions independently of options |
| Unclear which account the process is using | Missing diagnostic metadata | Safely display OS/database principals or `unknown` |
| Missing secret causes app to use a default | Overly permissive fallback configuration | Fail closed when mandatory credentials are absent |

## 14. Least-privilege implementation checklist

- [ ] Distinguished operator identity, OS process user, DB principal, and workload identity.
- [ ] Interactive CLI runs under an ordinary user account.
- [ ] Batch/service runs under a dedicated account, never root/Administrator.
- [ ] JARs and install directories need only read/execute for runtime.
- [ ] Input/output/log/config paths have distinct permissions per purpose.
- [ ] Command-supplied paths are constrained and validated.
- [ ] Database runtime role lacks owner, DDL, or role-grant privileges unless required.
- [ ] Migration principal is separated from runtime principal.
- [ ] Cloud/service identities hold permissions only for required resources and actions.
- [ ] Service/use-case checks authorization before side effects.
- [ ] Hidden menus, profiles, and `--force` options are never treated as authorization.
- [ ] Method security is enabled and `Authentication` is explicitly established when using Spring Security.
- [ ] Config files and secret sources have proper ACLs/permissions.
- [ ] Secrets are never passed on the command line or baked into artifacts.
- [ ] Runtime profile is explicitly selected; missing mandatory configuration fails closed.
- [ ] Audits capture principal/action/target/result without recording secrets.
- [ ] Tested with a least-privilege runtime account.
- [ ] A process exists for reviewing, rotating, and revoking permissions and credentials.

## References

1. [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) – configuration file locations, profiles, environment variables, system properties, and precedence order.
2. [Spring Security – Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html) – enabling `@EnableMethodSecurity`, `@PreAuthorize`, and service-layer authorization.
3. [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) – least privilege for CI/CD, workload identity, secret management, and rotation.
4. [PostgreSQL – GRANT](https://www.postgresql.org/docs/current/sql-grant.html) – granting database object and role privileges by operation type.
5. [PostgreSQL – Privileges](https://www.postgresql.org/docs/current/ddl-priv.html) – privileges on databases, schemas, tables, sequences, and object owners.
6. [systemd.exec – User and Group Identity](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html) – choosing `User=`, `Group=`, and restricting service process privileges.

Least privilege must be enforced at every layer: the JVM account, filesystem, database, APIs/cloud, and use-case authorization. Grant the right permissions to the right identity, keep environment-specific configuration in protected sources, and verify permissions in the service before mutating data. A secure CLI rejects operations whenever identity or configuration is ambiguous, while still being able to explain which permissions were evaluated without exposing secrets.

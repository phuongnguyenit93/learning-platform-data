# Protecting Passwords, Connection Strings, and Secrets

## Learning Objectives

After this lesson, learners can:

1. Distinguish end-user passwords, database service-account passwords, API keys, and other types of **secrets**.
2. Explain why user passwords must be hashed using a dedicated algorithm, while service credentials must be stored and distributed via a secrets management mechanism.
3. Identify places prone to leaking passwords and connection strings: source code, configuration files, environment variables, logs, command history, CI/CD, and backups.
4. Design database connections following the principle of least privilege, secure authentication, and transport encryption.
5. Execute procedures for provisioning, rotation, revocation, and incident response when a secret is exposed.
6. Write safer PostgreSQL configurations and examples without putting real secrets into source code.

This lesson belongs to the **Data Security** chapter of the `DATABASE_FUNDAMENTALS` module. A database management system can apply keys, constraints, transactions, and authorization very well, yet data remains at risk of unauthorized access if passwords or connection strings leak. Therefore, protecting credentials is an essential part of designing, developing, and operating data systems.

SQL examples in this lesson use **PostgreSQL** for illustration. Principles for protecting secrets apply broadly, though role-management syntax, authentication, and TLS configuration can differ across DBMSs.

## 1. What Do Passwords and Secrets Protect?

An application typically uses several kinds of credentials:

| Information Type | Used For | Example |
| --- | --- | --- |
| End-user password | Authenticating humans logging into the application. | Customer or employee password. |
| DB account password | Authenticating an application or administrator with the DBMS. | Password of the PostgreSQL role used by the backend. |
| Connection string | Describing server address, database, account, and connection options; sometimes includes the password directly. | PostgreSQL URI or host/port/user/password settings. |
| API key / access token | Allowing an application to call another service. | Token for sending notifications or accessing storage services. |
| Encryption key | Encrypting or decrypting data. | Key used to protect backups or sensitive data. |
| Certificates and private keys | Authenticating servers, clients, or establishing TLS. | Private key of the database server certificate. |

Values capable of granting access or decrypting data must be treated as **secrets**. Anyone who obtains a secret can act under the identity that secret represents.

### 1.1. Why Can Leaking One Connection String Be Serious?

A connection string can contain:

- Database server hostname and port.
- Database and schema names.
- Username.
- Password or authentication credentials.
- TLS options and connection parameters.

If a connection string is pushed to a public code repository, others can use that information to attempt database access. Even if the database is not directly exposed to the Internet, a leaked secret can still be abused from an internal network, developer machine, CI runner, or a compromised application server.

**Principle:** treat any information capable of granting access as confidential, restrict which people and services are permitted to read it, and maintain the ability to revoke and replace it when needed.

## 2. Never Store User Passwords in Plaintext

Suppose a users table stores:

| id | email | password |
| ---: | --- | --- |
| 101 | an@example.com | `An@123456` |
| 102 | binh@example.com | `Binh@123456` |

If an attacker obtains a database copy, they can read the passwords immediately. Users may also have reused the same password across other services, widening the damage.

Passwords should never be stored in plaintext, even if the application assumes only trusted administrators access the database.

### 2.1. Password Hashing Differs from Password Encryption

- **Encryption** is a reversible process when the appropriate decryption key is available.
- **Password hashing** is a one-way process designed to verify a password without needing to recover the original password.

The application does not need to know a user's password again after registration. At login, the application takes the password the user just entered and uses a dedicated library to verify whether it matches the stored password hash.

Therefore, **do not encrypt and store passwords for later decryption**. Use a proper password-hashing algorithm.

### 2.2. Use Argon2id, bcrypt, or scrypt

Commonly used algorithms for password storage:

- **Argon2id:** widely preferred choice for new applications; resists password-cracking attacks by requiring memory and time resources.
- **bcrypt:** long-established, widely supported choice; choose a cost factor suited to system capacity and library support.
- **scrypt:** also designed to increase memory cost against bulk password guessing.

Do not use bare SHA-256, MD5, or SHA-1 for password hashing. These general-purpose hash functions are too fast, allowing an attacker to test huge numbers of passwords per second once a database is obtained.

Conceptual workflow example:

```text
Registration:
  User password
        |
        v
  Password hashing library
  (Argon2id + random salt)
        |
        v
  Password hash string
        |
        v
  Store password hash in database

Login:
  Entered password + stored password hash
        |
        v
  Verify library
        |
        v
  True / False
```

A good library automatically generates a **unique random salt per password**, storing the algorithm and necessary parameters alongside the hash string. Do not roll your own algorithm, do not construct salts by concatenating email with password, and do not use one shared salt for all users.

### 2.3. Pseudocode Example

```python
# Pseudocode: use an approved password-hashing library.

password_hash = password_hasher.hash(password)

# Store password_hash, never store original password.
save_user(email=email, password_hash=password_hash)

# At login:
if password_hasher.verify(stored_hash, submitted_password):
    allow_login()
else:
    reject_login()
```

This is pseudocode illustrating the processing flow, not calls to a specific library. When implementing, choose an actively maintained library, use current secure configurations, and benchmark verification cost on actual infrastructure.

### 2.4. Designing Columns to Store Password Hashes

PostgreSQL example:

```sql
CREATE TABLE nguoi_dung_bao_mat (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    doi_mat_khau_luc TIMESTAMPTZ
);
```

`password_hash` stores the output string produced by the library, typically containing the algorithm, salt, and parameters. There is no need for a `password_plaintext` column, nor is there a need to manage a separate salt column if the library encodes it into the hash string.

### 2.5. Pepper and Its Limitations

Some systems additionally use a **pepper**: a shared secret kept outside the database and combined into the hashing process. If used, the pepper must be stored in a secret manager or key-protection system, never stored alongside the users table.

A pepper is a supplemental defense layer, not a replacement for per-password salts and a dedicated hashing algorithm. If a pepper leaks, you need a plan to rotate the pepper and handle existing hashes; this can be complex because original passwords cannot be recovered for bulk rehashing.

## 3. Password Policies and Account Recovery

A good hashing algorithm does not replace sound authentication policies.

### 3.1. Practical Recommendations

- Encourage long, hard-to-guess passwords that are not reused across services.
- Block common, breached, or banned passwords.
- Do not force users to change passwords periodically without signs of risk; prioritize rotation when compromise is suspected or an incident occurs.
- Support password managers and password pasting; avoid arbitrarily low maximum length limits.
- Use MFA (Multi-Factor Authentication) for sensitive and administrative accounts.
- Rate-limit login attempts, monitor anomalous behavior, and use error messages that do not reveal whether an account exists.

### 3.2. Password Reset Tokens

When a user forgets their password, the application can generate a high-entropy random token, send the token via a registered verification channel, and store **a hash of the token** in the database.

Example structure:

```sql
CREATE TABLE password_reset_token (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL
        REFERENCES nguoi_dung_bao_mat(id),
    token_hash BYTEA NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

General flow:

1. Generate an unpredictable random token using a cryptographic random number generator.
2. Send the original token only to the user via the verification channel.
3. Hash the token and store `token_hash`, expiration time, and usage status.
4. Upon receiving a reset request, hash the submitted token and match against an unexpired, unused record.
5. Update the password hash and mark the token used in a single transaction.
6. Revoke old login sessions or refresh tokens per application policy.

Tokens must be single-use, short-lived, and never written to logs. If the recovery flow sends the token in a URL link (a common implementation), use HTTPS exclusively, avoid loading third-party resources on the reset page, set `Referrer-Policy: no-referrer`, strip the token from access logs/analytics, and clear the token from the displayed URL once the application has received it if the flow allows. For high-entropy random tokens, SHA-256 hashing for storing the verification digest is generally appropriate; this rule differs from storing human-chosen passwords.

## 4. Database Connection Strings Are Also Secrets

A PostgreSQL connection string may look like:

```text
postgresql://app_runtime:<PASSWORD>@db.example.internal:5432/appdb?sslmode=verify-full
```

This is an **illustrative pattern**, not real credentials. The string specifies:

- `app_runtime`: service account.
- `<PASSWORD>`: placeholder for the secret.
- `db.example.internal`: server hostname.
- `5432`: default PostgreSQL port.
- `appdb`: database to connect to.
- `sslmode=verify-full`: requires TLS and verifies the server certificate/hostname.

If a URI contains a password, the entire URI must be protected like a password. Masking the password while leaking tokens, usernames, or internal hosts in logs can still give attackers useful information.

### 4.1. Never Hardcode Connection Strings

Do not put credentials directly in source code:

```python
# DO NOT DO THIS:
DATABASE_URL = "postgresql://admin:RealPassword123@db.example.com/appdb"
```

Risks:

- The secret is preserved in Git history and forks.
- Anyone with read access to the repository can see the credentials.
- The secret can appear in build logs, error traces, or screenshots.
- Password rotation becomes difficult because the value has been copied to many places.

Have the application obtain configuration from a secure secret-provisioning mechanism.

### 4.2. Environment Variables: Useful, Not a Complete Secret Vault

In simple environments, an application can read configuration from environment variables:

```python
import os

database_url = os.environ["DATABASE_URL"]
```

This snippet only reads configuration and does not log the value.

Environment variables decouple configuration from source code and allow deployment environments to supply different values. However, they can still leak via:

- Process or runtime environment inspection permissions.
- Diagnostic logs, crash dumps, or monitoring tools.
- Overly permissive container/orchestrator configurations.
- Debug scripts accidentally printing the entire environment.

Thus, environment variables are **a delivery mechanism for secrets**, not something that automatically turns a server into a secret manager.

### 4.3. .env Files Are Only for Controlled Development Environments

Some projects use a `.env` file on developer machines:

```text
# .env.example — contains variable names and dummy values only.
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_NAME=appdb
DATABASE_USER=app_runtime
DATABASE_PASSWORD=replace_with_local_secret
```

Actual `.env` files containing passwords must be added to `.gitignore`:

```gitignore
.env
.env.*
!.env.example
```

Notes:

- `.env.example` must contain only dummy values, never active passwords.
- Check `.gitignore` before creating any file with secrets.
- Never send `.env` over email, chat, or unauthorized tickets.
- Restrict file read permissions to the minimum necessary.
- If `.env` was ever committed, deleting the file in a new commit **does not invalidate the old secret**; it must be revoked and replaced.

### 4.4. Secret Managers for Operational Environments

In production environments, prefer a secrets management system such as:

- HashiCorp Vault.
- AWS Secrets Manager.
- Azure Key Vault.
- Google Cloud Secret Manager.
- An organization-approved built-in secret store of the deployment platform.

A secret manager can support access control, encryption at rest, audit logging, secret versioning, and rotation. You must configure proper access permissions and workload identities; putting a secret into a secret manager while allowing everyone to read it provides no meaningful protection.

Where supported by the platform, prefer **workload identity / managed identity** or short-lived credentials instead of long-lived passwords copied across many machines.

## 5. Separating Connection Info from Authentication Credentials

Not every component of a connection configuration is as secret as a password, though all must be classified:

| Component | Typical Sensitivity | Handling |
| --- | --- | --- |
| Hostname, port, database name | Internal infrastructure information. | Share on a need-to-know basis; avoid publishing network topology. |
| Username/role | Identity and access-privilege information. | Limit in logs and public docs; avoid default admin account names. |
| Password, token, private key | Access-granting secret. | Secret manager, strict permissions, rotation, and revocation. |
| Public TLS CA certificate | Usually not secret. | Distribute reliably and protect integrity. |
| TLS private key | Cryptographic secret. | Store in a key store or secret manager, restrict read access, and rotate. |

If the library permits, passing separate `host`, `port`, `database`, `username`, `password`, and TLS options avoids passing a full secret-bearing URI across multiple layers. Even so, the password value must still be protected as a secret.

### 5.1. Special Characters in URIs

If a password contains characters like `@`, `:`, `/`, `?`, `#`, or `%`, embedding it in a URI requires properly percent-encoding the user-info component. Otherwise, the parser may misread hostname, port, or query parameter boundaries.

Better yet, use a connection-configuration API that accepts separate fields if supported by the library. Do not concatenate strings manually and never print a URI after assembling the password.

## 6. Protecting the Connection Path to the Database

A password kept secret on the server but sent over an unencrypted network remains at risk of eavesdropping or tampering in transit.

### 6.1. Use TLS and Verify the Server

For PostgreSQL, the application can configure:

```text
sslmode=verify-full
```

`verify-full` requires a TLS connection, verifies a trusted certificate, and checks that the hostname matches the certificate. Turning on encryption while skipping server verification may not adequately protect against spoofed servers.

Illustrative URI example:

```text
postgresql://app_runtime:<PASSWORD>@db.example.internal:5432/appdb?sslmode=verify-full
```

In production, you must:

- Issue valid server certificates from a trusted CA.
- Configure clients with the appropriate CA certificate.
- Use a hostname matching the certificate.
- Never downgrade to `sslmode=disable` or skip verification when encountering certificate errors.
- Verify TLS configuration and network rules after every infrastructure change.

On the PostgreSQL side, TLS can be enforced for TCP connections via `hostssl` rules in `pg_hba.conf`. Conceptual example:

```text
# Illustrative pattern; replace CIDR and database/role for your actual network.
hostssl  appdb  app_runtime  10.20.0.0/16  scram-sha-256
```

`hostssl` rules match only TCP connections using TLS. Order lines in `pg_hba.conf` carefully and audit existing rules; do not copy this template verbatim into a live system without verifying CIDRs, roles, and authentication requirements.

## 7. Database Privileges Under Least Privilege

A strong password cannot save a system if the application account holds `SUPERUSER` or full privileges on every database.

**Least privilege** requires each account to hold only the privileges needed to perform its duties.

### 7.1. Separate Application and Administrative Accounts

A system can separate:

| Identity | Duty | Intended Privileges |
| --- | --- | --- |
| `app_runtime` | Application handling user requests. | Read/write privileges only on required tables and sequences. |
| `app_migrator` | Runs schema migrations during deployment. | Required DDL privileges per workflow; not used for daily requests. |
| `backup_agent` | Creates backups. | Read/backup privileges needed per tool and policy. |
| `db_admin` | Administers the database. | Controlled admin privileges, MFA/separate access path, and auditing. |

Do not use `postgres` or a superuser account as the backend's default connection account.

### 7.2. PostgreSQL Example: Creating a Restricted Runtime Role

The following example must be run by someone with appropriate administrative privileges in a test database or per DBA workflow:

```sql
-- Schema-owning role that does not need direct login.
CREATE ROLE app_owner NOLOGIN;

-- Application role allowed to log in but without administrative privileges.
CREATE ROLE app_runtime
    LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION;

CREATE SCHEMA app AUTHORIZATION app_owner;

GRANT CONNECT ON DATABASE appdb TO app_runtime;
GRANT USAGE ON SCHEMA app TO app_runtime;

GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA app
TO app_runtime;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA app
TO app_runtime;
```

The runtime role in this example was not assigned a password in the SQL statement. When using password authentication, you can set the password interactively in `psql` with the meta-command:

```text
\password app_runtime
```

This command prompts for the password without writing plaintext values in SQL scripts or command lines. In production, if the platform supports it, prefer workload identities or short-lived credentials issued by a secrets management system.

The example above does not grant database-creation, role-creation, or superuser privileges to the application. It grants only common DML privileges in schema `app`; if the application only needs to read, omit write privileges. If sensitive tables exist, grant per table or use appropriate views instead of bulk grants.

### 7.3. Default Privileges for Tables Created in the Future

`GRANT ... ON ALL TABLES` applies only to objects existing at execution time. So that new tables created by `app_owner` in schema `app` receive default privileges:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES
TO app_runtime;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT USAGE, SELECT ON SEQUENCES
TO app_runtime;
```

Default privileges are bound to **the object-creating role**. If migrations run under another role, configure them for the exact role creating tables or design an appropriate `SET ROLE`/ownership workflow.

### 7.4. Avoid Overly Broad Privileges

Avoid patterns such as:

```sql
-- Do not grant to ordinary application accounts:
GRANT ALL PRIVILEGES ON DATABASE appdb TO app_runtime;
ALTER ROLE app_runtime WITH SUPERUSER;
```

`CONNECT` on a database does not automatically grant read/write access to every table, and `USAGE` on a schema does not automatically grant data-manipulation privileges. Distinguish database, schema, table, sequence, and function-execution privileges.

## 8. Keep Secrets Out of Logs and Developer Tooling

Secrets can leak even without being committed to Git:

- Application logs printing the entire connection string at startup.
- Error messages containing the full URI.
- APM/tracing recording environment variables or sensitive parameters.
- Scripts enabling trace mode (`set -x`) and printing commands containing passwords.
- CI/CD pipelines printing secrets while debugging.
- Screenshots, support tickets, or chat messages containing credentials.
- Shell commands containing passwords in arguments, history, or process lists.

### 8.1. Safe Logging

Instead of:

```text
Database connection failed:
postgresql://app_runtime:ActualSecret@db.example.internal:5432/appdb
```

log diagnostic info with secrets stripped:

```text
Database connection failed:
host=db.example.internal
database=appdb
role=app_runtime
error_code=CONNECTION_REFUSED
correlation_id=...
```

Never log passwords, tokens, private keys, session cookies, or the full environment. When a request identifier is needed, use a correlation ID containing no secrets.

### 8.2. Do Not Pass Passwords on the Command Line

Avoid:

```text
psql "postgresql://admin:RealPassword@db.example.com/appdb"
```

Values can appear in shell history, process lists, or command-auditing systems. Prefer interactive authentication, strictly permissioned password files, passwordless service files, or platform secret injection.

With PostgreSQL, `.pgpass` can store credentials for an OS user; on Unix it requires `0600` file permissions. On Windows, protect the file's ACL per PostgreSQL documentation. This is an option for some environments, not a replacement for a secret manager in all production systems.

## 9. Protecting Secrets in Git, CI/CD, and Containers

### 9.1. Git

Before committing:

- Check `.gitignore`.
- Commit only example files with dummy values.
- Use secret scanning in repositories and pipelines.
- Never put `.env` files, private keys, backups containing secrets, or production configs into Git.

If a secret was committed:

1. **Revoke or rotate the secret immediately**; this is the most critical step.
2. Check access logs for signs of unauthorized use.
3. Remove the secret from current source code and active configs.
4. If needed, scrub Git history per repository governance procedures; rewriting history does not replace revoking the secret.
5. Check forks, artifacts, caches, and repository mirrors that may still hold the old value.

### 9.2. CI/CD

Pipelines should receive only the secrets a job requires:

- Use the CI/CD platform's secret store.
- Scope secrets by repository, environment, branch, and job type.
- Prefer short-lived tokens or workload identities when supported.
- Mask sensitive values from logs, though do not rely solely on masking features.
- Do not print the environment or enable tracing when secrets are present.
- Revoke tokens once a job or environment no longer needs them.

### 9.3. Containers and Images

Do not bake production passwords into:

- `Dockerfile` via `ENV` or `ARG`.
- Image layers.
- Configuration files packaged inside the image.
- Committed startup scripts.

Images should be reusable across multiple environments; the runtime platform injects environment-specific secrets when containers start. When a build needs secret access (e.g., fetching private dependencies), use the build tool's secret mount mechanism rather than writing secrets into layers.

## 10. Provisioning and Rotating Secrets

A secure secret does not just need proper storage; it also needs a clear lifecycle.

### 10.1. Provisioning

When creating credentials:

1. Generate with a secure random generator or let the secret manager/DBMS issue them.
2. Grant only to the identity and environment that require them.
3. Record owner, purpose, creation time, and revocation procedure.
4. Never transmit secrets over unapproved channels.
5. Set an expiration or review schedule suited to the credential type.

Do not share one password across development, staging, and production. Do not share one credential across multiple applications if separate ones can be issued.

### 10.2. Rotation

Rotation replaces an old credential with a new one to limit the window during which a secret can be abused.

A workflow can include:

1. Create a new credential.
2. Grant equivalent least-privilege permissions.
3. Update the secret manager or runtime configuration.
4. Reinitialize or refresh connection pools according to plan.
5. Verify the application succeeds using the new credential.
6. Revoke the old credential once old connections have drained.
7. Check logs and audits to confirm the old credential is no longer used.

For databases, rotation must account for connection pools: existing open connections may persist after a password change, whereas new connections using the old password fail. Plan the cutover to avoid service disruption.

### 10.3. Revocation

When an employee leaves the team, an application is decommissioned, or a secret leaks:

- Revoke tokens/keys or lock unneeded roles.
- Change passwords on affected accounts.
- Terminate sessions/connections per DBMS and platform procedures.
- Check privileges granted via role memberships or other tokens.
- Record the event and assess what access occurred.

Do not simply delete a secret from a config file and assume the old credential is invalidated.

## 11. Detecting and Responding to Leaked Secrets

Treat a leaked secret as a security incident, even before signs of abuse appear.

### 11.1. Warning Signs to Watch For

- Database logins from unusual IPs, hosts, or times.
- A role executing queries outside its job scope.
- Repeated authentication failures or probing multiple usernames.
- A secret appearing in public Git, logs, artifacts, or tickets.
- An API key used from an unrecognized environment.
- Unusual changes to role privileges or authentication configs.

### 11.2. Response Procedure

1. **Contain:** identify which secret leaked, which identity uses it, and which systems are affected.
2. **Revoke/rotate:** invalidate the old credential and provision a new secure credential.
3. **Reduce access:** temporarily lock the role or restrict connection sources if needed to halt further access.
4. **Investigate:** review audit logs, connection logs, and database activity during the relevant window.
5. **Assess data impact:** determine whether unauthorized queries, exports, or modifications occurred.
6. **Remediate root cause:** remove the secret from the leak source, fix pipelines, permissions, or workflows.
7. **Verify:** validate the new credential, least privilege, and monitoring alerts.
8. **Document:** record timeline, scope, actions, responders, and post-incident lessons.

If a secret appeared in a public repository, assume it may have been copied; removing it in a newer commit does not make the old credential safe again.

## 12. Secure Design Checklist

Before putting a database-connected application into operation, check:

| Question | Expectation |
| --- | --- |
| Are user passwords stored in plaintext? | No; use dedicated password hashing. |
| Are bare MD5/SHA-1/SHA-256 used for passwords? | No; use Argon2id or a suitable choice like bcrypt/scrypt. |
| Are DB passwords hardcoded in source code? | No. |
| Can connection strings appear in logs? | Credentials masked or stripped. |
| Is the runtime account a superuser? | No; holds only required privileges. |
| Are production connections encrypted and server-verified? | Uses TLS with certificate/hostname verification. |
| Are secrets provisioned from a controlled store? | Yes; read access restricted per workload. |
| Are secrets separated by environment and application? | Yes. |
| Are rotation/revocation workflows in place? | Yes, tested. |
| Does CI/CD scan for secrets and restrict logs? | Yes. |
| Are MFA and auditing enabled for admin accounts? | Yes, per organizational policy. |
| Is there an incident response procedure for leaked secrets? | Yes, with clear owners and action steps. |

## 13. Self-Check Exercises

**Question 1.** Why should end-user passwords never be stored in plaintext?

*Suggested answer:* If the database or a backup leaks, an attacker reads passwords immediately; users may also reuse passwords on other services.

**Question 2.** Why is bare SHA-256 unsuitable for storing passwords?

*Suggested answer:* It is very fast, allowing attackers to test huge numbers of passwords once hashes are obtained. Password hashing requires specialized algorithms with time/memory cost such as Argon2id, bcrypt, or scrypt.

**Question 3.** What role does a salt play in password hashing?

*Suggested answer:* A unique random salt per password ensures identical passwords do not produce identical hashes and effectively defeats precomputed hash tables.

**Question 4.** Is a database password inside a connection string considered a secret?

*Suggested answer:* Yes. Anyone with the password and appropriate network reachability can authenticate to the database with it.

**Question 5.** Are environment variables automatically safer than a secret manager?

*Suggested answer:* No. Environment variables separate config from source code, yet can still leak via processes, dumps, logs, or runtime access permissions.

**Question 6.** Why is `sslmode=verify-full` needed when connecting to PostgreSQL over an untrusted network?

*Suggested answer:* It requires TLS and verifies the CA/certificate as well as server hostname, reducing the risk of connecting to a spoofed server.

**Question 7.** Why should a backend not use a PostgreSQL superuser account?

*Suggested answer:* If the application is compromised, the attacker gains very broad administrative privileges; the runtime role should hold only required read/write privileges.

**Question 8.** If a secret was committed to Git and then deleted in a later commit, is the old secret safe now?

*Suggested answer:* No. Git history, forks, and artifacts can retain the old version. Revoke and rotate first, then address history and copies.

**Question 9.** Why must connection pools be accounted for during DB password rotation?

*Suggested answer:* Old connections may stay open in the pool while new connections using the old password fail. Pools must be refreshed and old credentials revoked in sequence.

**Question 10.** When an API key is suspected of leaking, what is the priority step?

*Suggested answer:* Contain and revoke/replace the leaked key, then inspect logs, usage scope, and fix the leak source.

## Summary

Protecting passwords and connection strings requires multiple layers: **hash user passwords with a dedicated algorithm; manage service credentials through a secret store; encrypt and verify connections; grant least-privilege database rights; keep secrets out of source code, logs, and pipelines; and rotate and revoke properly**.

User passwords do not need to be recovered, so they must be stored as salted password hashes. Database passwords, tokens, and private keys must be kept secret because they grant access or decryption capability. A secure design does not merely hide secrets today—it also restricts who can use them, detects exposure, and replaces them without unnecessary downtime.

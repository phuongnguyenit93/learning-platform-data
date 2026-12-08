# Managing Secrets with the Keystore and Deployment Environment Mechanisms

Elasticsearch needs sensitive information to connect to external services, open TLS keystores, or access snapshot repositories. Examples include object storage access keys, private key passwords, and plugin authentication credentials. Placing these values directly in `elasticsearch.yml`, Docker images, deployment scripts, or Git repositories risks exposing them through source control, logs, process inspection, or configuration copies.

Elasticsearch provides a **keystore** to store secure settings at the node level. Deployment environments such as Docker, Kubernetes, systemd, and secret managers provide mechanisms to deliver secrets to nodes in a controlled manner. These two layers work together: secrets are supplied by the platform and then loaded into the keystore of each node that needs them. The keystore does not replace identity management systems, API keys, or centralized secret managers.

## 1. Distinguishing Regular Settings from Secure Settings

Elasticsearch has two main configuration groups:

- **Regular settings:** non-secret values such as `cluster.name`, `node.name`, `network.host`, `path.data`, `path.logs`, or `discovery.seed_hosts`. These can be declared in `elasticsearch.yml`, passed via `-E` flags, or provided by the deployment environment's configuration mechanism.
- **Secure settings:** sensitive values such as access keys, secret keys, TLS keystore passwords, or plugin credentials. These values are stored in the Elasticsearch keystore and read by the node at startup or upon reload if the setting supports reloading.

For example, the path to a TLS file can be a regular setting, while the password to open that file is a secure setting:

```yaml
xpack.security.http.ssl.enabled: true
xpack.security.http.ssl.keystore.path: certs/http.p12
```

The TLS keystore file password is stored separately:

```text
xpack.security.http.ssl.keystore.secure_password
```

Do not place secure settings as plaintext values in `elasticsearch.yml`. Elasticsearch rejects or does not support certain secure settings if declared in the wrong place. Look up setting names and types for the exact version of Elasticsearch and plugins you are using.

## 2. What Does the Elasticsearch Keystore Store and Where Is It Located?

The Elasticsearch keystore is the `elasticsearch.keystore` file in the node's configuration directory, typically `$ES_PATH_CONF` or the `config` directory of the installation. The keystore holds secure setting values that the Elasticsearch process needs to read. It is a per-node local file, is not automatically synchronized through cluster state, and is not distributed by Elasticsearch to other nodes.

Common secure settings:

| Secure Setting | Purpose |
|---|---|
| `s3.client.default.access_key` | Access key for the S3 plugin to access object storage |
| `s3.client.default.secret_key` | Secret key corresponding to the S3 client |
| `s3.client.default.session_token` | Session token when using temporary credentials |
| `xpack.security.http.ssl.keystore.secure_password` | Password to open the HTTP TLS keystore |
| `xpack.security.transport.ssl.keystore.secure_password` | Password to open the transport TLS keystore |

The examples above illustrate setting names; add only the settings that the node and plugins actually use. Some secure settings are read only at startup, while others support dynamic reloading.

The keystore can be protected with a password. Whether a password is set or not, you must still restrict file and configuration directory permissions to the account running Elasticsearch. Anyone with read access to the keystore or control over the process may be able to extract or use those credentials; therefore, the keystore does not replace OS permissions and host protection.

## 3. Creating and Managing the Keystore via CLI

Keystore management commands reside in the `bin` directory of the Elasticsearch installation. Run them under the same OS account that owns the Elasticsearch process to avoid creating files with wrong ownership or permissions.

If the node does not yet have a keystore, create a new file:

```bash
bin/elasticsearch-keystore create
```

If a keystore already exists, do not run `create` to overwrite it. Use `add` to insert secure settings. For example, adding S3 repository credentials:

```bash
bin/elasticsearch-keystore add s3.client.default.access_key
bin/elasticsearch-keystore add s3.client.default.secret_key
```

The CLI prompts interactively for the value and hides input while typing. Never put secrets directly into commands, command-line arguments, or scripts that get recorded in logs.

You can list the names of existing secure settings:

```bash
bin/elasticsearch-keystore list
```

The `list` command displays only setting names, not their values. To remove an unused setting:

```bash
bin/elasticsearch-keystore remove s3.client.default.session_token
```

If you need to set or change the password protecting the keystore, run:

```bash
bin/elasticsearch-keystore passwd
```

The command prompts interactively for the password. When the keystore is password-protected, the Elasticsearch process must be supplied the password using the appropriate startup mechanism for the installation. Check the deployment guide for your exact version and ensure the password-delivery mechanism does not write the value to logs or process arguments.

### Passing Secrets via stdin in Automation

In automated deployments, secrets can be supplied from a protected file or secret mount and piped through standard input. Example on Linux:

```bash
cat /run/secrets/s3_secret_key | bin/elasticsearch-keystore add -x s3.client.default.secret_key
```

The `-x` option reads the value from stdin and avoids an interactive prompt. The source file must have restricted read permissions, must not live in a public directory, and must not be printed to the terminal. Remove or unmount temporary copies per environment policy after updating the keystore.

Never embed secrets directly in commands like `echo secret | ...`, because the contents can be captured in shell history, CI/CD logs, or terminal recordings. Also never pass secrets as arguments after the command name because arguments can appear in process listings.

## 4. Are Secure Settings Reloadable or Do They Require Restart?

Not all secure settings can be changed while a node is running. Elasticsearch supports reloading certain secure settings marked as reloadable. Remaining settings are read only at node startup and require restarting the node via an appropriate procedure.

For reloadable secure settings, after updating the keystore on the node, you can call the API:

```http
POST _nodes/reload_secure_settings
```

If the keystore is password-protected, include the keystore password in the request body:

```http
POST _nodes/reload_secure_settings
{
  "secure_settings_password": "<keystore-password>"
}
```

The placeholder only indicates the password position; never commit real values into request files or examples. The API requires appropriate cluster privileges, typically `manage`. The response indicates which nodes reloaded successfully and which encountered errors. Check every node in the result rather than relying solely on the HTTP status code of the request.

Safe update procedure:

1. Determine whether the secure setting supports reloading in the documentation for your exact version/plugin.
2. Update the value in the keystore on every node that uses the setting.
3. Call reload secure settings and verify the result for each node.
4. Confirm that the plugin or external connection is using the new credential.
5. If the setting is not reloadable, schedule a rolling restart to apply the new value.

In multi-node clusters, the keystore is a local file, so reloading on one node does not update the file on other nodes. Use automation to update nodes consistently, then verify all nodes requiring the credential reloaded or restarted successfully.

## 5. Delivering Secrets to Nodes via Docker and Docker Compose

In containers, avoid writing secrets into Dockerfiles, image layers, or compose files committed to a repository. Those approaches allow credentials to outlive the container lifecycle and be read by anyone with access to the image or deployment metadata.

Prefer Docker secrets or the platform's secret mount mechanism. Secrets are mounted as read-only files inside the container, such as under `/run/secrets`. An initialization step with appropriate permissions reads this file and loads the value into the Elasticsearch keystore. Elasticsearch then reads the keystore from the mounted configuration directory with proper ownership and permissions.

Example command inside the container once the secret is mounted:

```bash
cat /run/secrets/s3_secret_key | bin/elasticsearch-keystore add -x s3.client.default.secret_key
```

With Docker Compose, declare the secret from a file managed outside the service configuration:

```yaml
services:
  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:8.x
    secrets:
      - s3_secret_key
    volumes:
      - es_config:/usr/share/elasticsearch/config

secrets:
  s3_secret_key:
    file: ./protected-secrets/s3_secret_key

volumes:
  es_config:
```

This is an illustrative structural example; add cluster settings, networking, health checks, and an appropriate keystore initialization flow for the image you are using. Source secret files must not be committed to Git. The configuration volume must be properly shared between the initialization step and the Elasticsearch process, ensuring the container user has permission to read the keystore.

Avoid passing credentials via environment variables if the platform exposes environments in inspect output, process metadata, or management UIs. Use environment variables for non-sensitive settings; use secret mounts to supply secrets for the keystore creation step.

## 6. Managing Secrets in Kubernetes

Kubernetes Secrets can be mounted into Pods as files. A controlled init container or entrypoint reads the secret file, creates/updates the Elasticsearch keystore on a shared configuration volume, and the Elasticsearch container mounts that keystore file.

Typical deployment flow:

1. The Secret is created or synced from an external secret manager outside the cluster.
2. The Pod mounts the Secret at a read-only path, restricting which containers can access it.
3. The init container runs under the appropriate UID/GID and creates or updates `elasticsearch.keystore` in a writable configuration volume.
4. The init container sets proper ownership and permissions on the keystore.
5. The Elasticsearch container mounts the same configuration volume and starts under the Elasticsearch account.
6. When a secret changes, automation updates the keystore and triggers a reload if supported; otherwise, it performs a rolling restart.

Example init container snippet, assuming the secret is mounted at `/run/secrets` and the config directory is a writable volume:

```bash
bin/elasticsearch-keystore create
cat /run/secrets/s3_secret_key | bin/elasticsearch-keystore add -x s3.client.default.secret_key
```

In production deployments, run `create` only when the keystore does not already exist; if the volume persists across restarts, update settings with `add -f` or a tested idempotent workflow rather than recreating the keystore and accidentally wiping other secure settings. Set strict permissions on the keystore file and ensure the init container does not print secrets to logs.

Kubernetes Secrets by default do not guarantee data is encrypted securely everywhere. Enable encryption at rest for the control plane's datastore per platform capabilities, restrict RBAC on Secrets, restrict who can create Pods mounting Secrets, and avoid keeping manifests with sensitive values in Git. Base64 in YAML is encoding, not encryption.

Across multiple clusters or environments, consider External Secrets Operator, CSI Secret Store, or secret manager integration agents. They help synchronize secrets according to policy, but access permissions, rotation, and auditing must still be configured properly.

## 7. systemd and Traditional Linux Hosts

On bare-metal or VM host installations, a secret manager or configuration management tool can provision secret files with restricted ownership and permissions. A bootstrap step running as the Elasticsearch user reads that file via stdin and updates the keystore.

Example:

```bash
sudo -u elasticsearch sh -c \
  'cat /etc/elasticsearch/credentials/s3_secret_key | /usr/share/elasticsearch/bin/elasticsearch-keystore add -x s3.client.default.secret_key'
```

Paths and users are examples; adjust them to your actual installation. The credential directory must only allow the service account or authorized agent to read it. With systemd, you can use systemd credentials or a secret agent to deliver short-lived files to the service. Avoid placing passwords directly in `Environment=` or `EnvironmentFile=` when credential files and the keystore can be used.

After updating the keystore, reload secure settings if supported. Otherwise, perform a rolling restart per maintenance procedures, especially on multi-node clusters. Never restart multiple master-eligible nodes or data nodes simultaneously in a way that breaks quorum or replica redundancy.

## 8. External Secret Managers and Credential Lifecycle

The Elasticsearch keystore stores secrets needed by the node, while an external secret manager governs the source of truth, access permissions, rotation, auditing, and credential revocation. In production environments, use a secret manager as the primary source and deliver credentials to each node through deployment agents or secret mounts.

A controlled rotation workflow:

1. Create the new credential on the target system, keeping the old credential valid during the transition window if supported.
2. Update the secret manager and distribute the new value to required nodes.
3. Update the keystore on each node, reload reloadable secure settings, or perform a rolling restart for settings requiring restart.
4. Verify live connectivity, snapshot repositories, TLS handshakes, or dependent plugins.
5. Confirm every node is using the new credential, then revoke the old credential.
6. Record rotation timestamp, owner, affected nodes/clusters, and verification results.

Do not revoke the old credential before confirming all nodes have transitioned successfully. For temporary credentials with session tokens, ensure lifetimes are long enough for deployment windows and include a refresh mechanism before expiration.

## 9. Distinguishing the Elasticsearch Keystore from API Keys and Application Secrets

The Elasticsearch keystore is meant for secure settings used by the Elasticsearch process itself or node plugins. It is not a storage location for all user passwords, backend API keys, or application tokens.

| Secret Type | Appropriate Management Location | Examples |
|---|---|---|
| Elasticsearch node secure setting | `elasticsearch.keystore` and upstream secret manager | S3 secret key, TLS keystore password |
| Credential for an app calling Elasticsearch | Application's secret manager, Kubernetes Secret, or runtime credential mechanism | Backend service API key |
| API key issued by Elasticsearch | Elasticsearch Security API; store returned value in client's secret manager | API key with read-only access to specific indices |
| User passwords | Elasticsearch user/identity management or identity provider | Native realm, LDAP/Active Directory, SSO |

When generating an API key for an application, grant least privilege by required indices and actions. The full API key value is usually returned only once upon creation; store it immediately in the client's secret manager. Do not place application API keys into the Elasticsearch keystore unless an Elasticsearch process or plugin actually consumes it as a secure setting.

## 10. Protecting the Keystore File and Deployment Pipeline

The keystore is a sensitive file. Apply these controls:

- Restrict owner and read/write permissions to the account running Elasticsearch; typically owner-only read/write such as `0600`.
- Never commit `elasticsearch.keystore`, secret files, or configuration files containing plaintext credentials to Git.
- Never place secrets in Docker images, command-line arguments, shell history, CI logs, or debug output.
- Restrict access to the `config` directory, container volumes, and Kubernetes Secrets.
- Enable auditing and encryption at rest for secret stores according to platform capabilities.
- Grant least privilege to secret manager agents and deployment accounts.
- Never copy keystores between development, staging, and production without verifying contents and access controls.
- Ensure every node needing a secure setting receives the proper value, especially after scaling out or replacing nodes.

When backing up configuration directories, treat the keystore as sensitive data: encrypt backups, restrict who can restore them, and manage backup passwords separately. Never attach a keystore to a ticket or send it over unsecured chat channels.

## 11. Diagnosing Errors When Elasticsearch Cannot Read a Secret

When a node fails to start or a plugin cannot connect after changing credentials, check in order:

1. **Keystore exists in the right place:** confirm `elasticsearch.keystore` is inside the configuration directory the node actually uses (`ES_PATH_CONF`).
2. **Correct file permissions:** check owner, group, and permissions; the Elasticsearch process must be able to read the keystore while unrelated users cannot access it.
3. **Correct setting name:** run `elasticsearch-keystore list` to verify the setting name against documentation for the exact version/plugin.
4. **Valid and active secret:** check the upstream source, credential expiration, account/role, and permissions on the external service.
5. **Reload support:** if calling the reload API, inspect per-node results and `reload_exception`; non-reloadable settings require a restart.
6. **Keystore password:** if the file is password-protected, confirm the process receives the right password securely.
7. **Logs and connectivity:** look for permission, keystore, TLS handshake, or authentication errors. Never enable debugging in a way that prints secret values.

Inspection commands that do not print secret values:

```bash
bin/elasticsearch-keystore list
ls -l config/elasticsearch.keystore
```

After fixing, verify real functionality such as checking the snapshot repository, S3 connection, or TLS handshake. Seeing a setting name in `list` proves only that the name exists in the keystore, not that the value is correct or accepted by the target service.

## 12. Production Secret Management Checklist

- [ ] Clearly separate regular settings from secure settings.
- [ ] Use the Elasticsearch keystore for credentials read by nodes/plugins.
- [ ] Use a secret manager as the source of truth and deliver secrets via file mounts or equivalent mechanisms.
- [ ] Never store secrets in `elasticsearch.yml`, Git, Docker images, command arguments, or logs.
- [ ] Create/update the keystore with the exact service account and maintain strict permissions.
- [ ] Provision secure settings on every node that needs them; never assume the cluster syncs keystores automatically.
- [ ] Determine whether settings are reloadable or require a restart before rotation.
- [ ] Verify reload results on every node or complete a rolling restart.
- [ ] Verify connectivity and revoke old credentials after successful cutover.
- [ ] Protect backups, RBAC, audit logs, and keystore recovery procedures.

Secure secret management requires both secure storage and a controlled delivery workflow. The Elasticsearch keystore holds node-level secure settings; Docker, Kubernetes, systemd, or secret managers deliver credentials to the right process; automation ensures consistent, verifiable rotation. Separating node secrets from application API keys, restricting access permissions, and verifying each node after every change reduces credential exposure and avoids authentication failures during operations.

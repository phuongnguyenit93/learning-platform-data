# JGit, known_hosts, and SSH Host Key Handling

Spring Cloud Config Server often reads configuration from a Git repository. When the repository uses SSH, Config Server must perform two distinct security steps: verifying the identity of the Git server and authenticating Config Server's own identity to the Git server. Spring Cloud Config uses JGit to interact with Git; therefore, the SSH connection must be configured appropriately for the Java runtime environment and the SSH mechanism used by JGit.

Two types of keys that are frequently confused are the **client private key** and the **server host key**. The private key proves Config Server has permission to log into the repository. The host key together with the `known_hosts` file helps Config Server verify that it is connecting to the right Git server, preventing redirection to an imposter server. Both must be managed and rotated in a controlled manner.

## 1. JGit in Spring Cloud Config Server

JGit is a Git library written in Java. Spring Cloud Config Server's Git backend uses JGit to access repositories, fetch branches or tags, and read the required configuration files. As a result, Config Server can work with Git inside the Java process without relying on invoking the OS `git` command directly for each operation.

A typical configuration read flow:

1. The client requests configuration by application, profile, and label.
2. Config Server forwards the request to the Git-backed `EnvironmentRepository`.
3. JGit accesses the remote repository over HTTPS or SSH, or uses an existing local clone.
4. The server reads documents matching the application/profile/label and builds an `Environment`.
5. Config Server returns the list of `PropertySource`s to the client.

When the backend uses SSH, JGit needs to know the server address, port, user identity, private key used for authentication, and how to verify the host key. These settings must be available inside the Config Server runtime environment, such as inside a container or pod.

An `ssh` or `git` command succeeding from a developer's terminal does not prove JGit inside Config Server is configured properly. The Java process may run under a different user, in a different container, with a different home directory, SSH config, `known_hosts`, and credentials.

## 2. Distinguishing private keys and host keys

SSH uses two key pairs with different purposes:

| Component | Belongs to whom? | Purpose | Common storage location |
|---|---|---|---|
| Client private key | Config Server or service account | Proves the client has permission to access the repository. | Secret manager or read-only secret mount. |
| Client public key | Service account on the Git server | Allows the Git server to authenticate the matching client private key. | SSH public keys / deploy keys section of the Git server. |
| Server host key | Git server | Proves the SSH server is a server with a trusted identity. | The `known_hosts` file on the Config Server side. |

When Config Server connects to the Git server:

- The Git server sends its host key for Config Server to verify.
- Config Server compares the received host key with trusted information in `known_hosts` or supported host key configuration.
- After verifying the server, Config Server uses the private key to prove the client's identity.
- The Git server matches it against the registered public key and decides whether to grant repository access.

The client's private key does not replace the server's host key. Likewise, having a valid host key in `known_hosts` does not grant repository read permission; it only verifies that the right server is being connected to.

## 3. The known_hosts file

`known_hosts` is a file on the SSH client side that records the host keys of verified servers. A line typically has the structure:

```text
hostname[,host-alias] key-type base64-encoded-host-public-key [comment]
```

Illustrative example:

```text
git.example.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIExampleHostPublicKeyMaterial git-service
```

When SSH uses a non-default port, the hostname is usually written with the port inside square brackets:

```text
[git.example.com]:2222 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIExampleHostPublicKeyMaterial git-service
```

The public key value in the example is dummy data to illustrate the format, not a real key. The actual file must contain the host key provided by the Git operations team or verified through a trusted channel.

When Config Server connects to `git.example.com:2222`, the entry in `known_hosts` must match the host and port used by the SSH transport. If only `git.example.com` is recorded while connecting to another port, the host key lookup may fail to match.

`known_hosts` can contain multiple hosts and multiple host key algorithms. Store only the host keys needed for the repositories Config Server accesses, and control write permissions on the file to prevent unintended modifications.

## 4. Configuring Git SSH in Config Server

The example below uses an SSH URI with port `2222`, a client private key sourced from an environment variable, and host key verification via a `known_hosts` file:

```yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        git:
          uri: ssh://git@git.example.com:2222/platform/config-repo.git
          default-label: main
          clone-on-start: true
          ignore-local-ssh-settings: true
          private-key: ${CONFIG_GIT_PRIVATE_KEY}
          passphrase: ${CONFIG_GIT_KEY_PASSPHRASE:}
          known-hosts-file: /etc/config-server/ssh/known_hosts
          strict-host-key-checking: true
          timeout: 10
```

Meaning of the main properties:

| Property | Role |
|---|---|
| `uri` | SSH repository address; username and port are expressed in the URI. |
| `default-label` | Default label when the client does not send a specific label. |
| `clone-on-start` | Instructs Config Server to clone the repository at startup to detect connection errors early. |
| `ignore-local-ssh-settings` | Ignores local SSH settings and uses the SSH properties explicitly declared for Config Server. |
| `private-key` | Private key content used by Config Server to authenticate with the Git server. |
| `passphrase` | Passphrase to unlock the private key if the key is encrypted. |
| `known-hosts-file` | Path to the file containing trusted host keys. |
| `strict-host-key-checking` | Enforces host key verification and rejects untrusted hosts or mismatched keys. |
| `timeout` | Wait timeout for Git operations per backend configuration. |

Spring Cloud Config SSH properties may vary across Spring Cloud versions. Check the reference documentation matching the release train your project uses when upgrading or when a property does not bind as expected.

When `ignore-local-ssh-settings` is enabled, explicitly provide the SSH information Config Server needs. If relying on `~/.ssh/config` of the user running the process, understand that the home path and file content must exist in the runtime. Avoid implicit dependencies on a development machine's SSH configuration.

## 5. Registering and provisioning client keys

For Config Server to read a private repository, generate a dedicated SSH key pair for the service. Register the public key as a deploy key or SSH key of a service account on the Git server. Grant repository read permissions at the minimum necessary level.

The private key should be stored in a secret manager or the deployment platform's secret management mechanism. When providing it to Config Server:

- Supply it via a secret mount or protected environment variable.
- If using an environment variable containing a multi-line PEM, preserve newlines and key formatting accurately.
- If the private key has a passphrase, supply the passphrase via a separate secret.
- Do not write the private key into `application.yml`, Docker images, source control, or logs.
- Restrict secret read permissions to the exact service account running Config Server.

Example placeholder configuration:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          private-key: ${CONFIG_GIT_PRIVATE_KEY}
          passphrase: ${CONFIG_GIT_KEY_PASSPHRASE:}
```

The configuration snippet only references secret names; the actual values must be supplied by the platform at runtime. Never put real private key content into the configuration repository.

A dedicated key for Config Server minimizes the impact of revocation and rotation on personal accounts. When personnel change, the organization can rotate the service deploy key without transferring personal private keys.

## 6. Verifying the host key before adding it to known_hosts

The host key is the identity of the SSH server. When creating or updating `known_hosts`, verify the host key's fingerprint via an independent channel, such as the Git provider's official security documentation or confirmation from the Git administration team.

You can use `ssh-keyscan` to gather the host key currently advertised by the server:

```bash
ssh-keyscan -p 2222 -t ed25519 git.example.com > git-host-keys.candidate
ssh-keygen -lf git-host-keys.candidate
```

`ssh-keyscan` only collects the key presented by the server at scan time. The command itself does not prove that the key belongs to the legitimate Git server. Compare the fingerprint displayed by `ssh-keygen -lf` against the fingerprint obtained from a trusted channel before adding the record to the deployed `known_hosts`.

Safe procedure:

1. Obtain the official host key fingerprint from the administrator or Git provider via an independent channel.
2. Gather the host key currently advertised by the SSH endpoint.
3. Compute the fingerprint of the collected key.
4. Compare each algorithm and fingerprint against the verified information.
5. Only after they match, add the record to the `known_hosts` file used by Config Server.
6. Deploy the file and verify connectivity from the exact Config Server runtime.

Do not copy `ssh-keyscan` output straight into production just because the command succeeded. If an attacker controls the network path during the scan, the collected key could belong to an imposter server.

## 7. Strict host key checking

Strict host key checking forces SSH to verify the server's host key against a trusted list or value. When strict checking is enabled:

- A new host not yet in `known_hosts` is rejected.
- A host presenting a key different from the stored key is rejected.
- The connection proceeds only when the server identity matches trusted information.

In production environments, enable:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          strict-host-key-checking: true
          known-hosts-file: /etc/config-server/ssh/known_hosts
```

Do not disable strict checking merely to get past a `Host key verification failed` error. Disabling verification can cause Config Server to accept an imposter server and send SSH authentication material to the wrong destination.

If a test environment uses temporary host keys, create a separate `known_hosts` for that environment and manage the key lifecycle as part of the environment configuration. Do not use an insecure host key check exception as the default configuration across all environments.

## 8. Handling host key changes

A Git server can change its host key when replacing hardware, changing the SSH platform, performing scheduled key rotation, or responding to a security incident. If Config Server still holds the old host key, JGit may reject the connection with a host key mismatch error.

Do not immediately delete the old record and accept the new key. Verify that the key change is legitimate:

1. Receive notification of the host key change from the operations team or Git provider.
2. Obtain the new fingerprint via an authenticated independent channel.
3. Collect the new key from the endpoint and compare fingerprints.
4. Prepare the `known_hosts` update; during a transition period, keep both old and new keys simultaneously only if operations confirms both are valid.
5. Deploy the updated file with proper read permissions and test from Config Server.
6. After confirming all clients have switched to the new host key, remove the old key according to the rotation schedule.

If a host key changes unexpectedly without prior notice, treat it as a signal requiring investigation. The server may have been replaced unexpectedly, DNS may point to the wrong target, traffic may be routed through an unintended proxy, or a man-in-the-middle attack may be underway.

## 9. Distinguishing host key errors from user authentication errors

SSH can fail at multiple stages. Distinguishing the stage helps avoid replacing the wrong type of key:

| Symptom | Error category | What to check |
|---|---|---|
| `UnknownHostKey` or `Host key verification failed` | Server verification | Hostname, port, `known_hosts`, fingerprint, and strict checking. |
| Host key changed or mismatch | Server verification | Verify the change with the Git admin team; update the record after confirmation. |
| `Auth fail` or `Permission denied (publickey)` | Client authentication | Private key, passphrase, registered public key, SSH username, and repository permissions. |
| `Connection refused` | Network connection | SSH port, SSH service, firewall, network policy, and URI. |
| DNS resolution failure or timeout | Network connection | DNS inside container/pod, routing, proxy, and reachability to host/port. |
| Repository not found or access denied after SSH succeeds | Git permissions | Repository path, namespace, deploy key, and read permissions. |
| Branch/tag not found | Label or repository | `default-label`, label sent by client, and branch/tag names existing on remote. |

Host key errors occur when verifying the server's identity. `Permission denied (publickey)` typically occurs after SSH has reached the server, but the server rejects the client's identity. Replacing `known_hosts` will not fix a wrong private key; replacing the private key will not fix an untrusted host key.

## 10. Diagnosing JGit from the Config Server runtime environment

When native OpenSSH works but Config Server still fails, check the following differences:

1. **Runtime identity:** Under which user does Config Server run? Can that user read the private key and `known_hosts`?
2. **Paths:** Do the configured paths exist inside the container or pod? Are they mis-mounted or mounted empty?
3. **SSH settings:** Is `ignore-local-ssh-settings` ignoring configuration that the previous environment relied on?
4. **Key format:** Do the JGit and SSH transport versions in use support the chosen private key format and host key algorithm?
5. **Host/port:** Does the URI have the right hostname, username, and port? Does the `known_hosts` record use the proper syntax for that port?
6. **Network:** Do DNS, intermediate TLS proxies, firewalls, and network policies allow the connection?
7. **Git permissions:** Is the public key registered on the right repository or organization, and does it have read permission?
8. **Label:** Does the branch, tag, or commit requested by the client exist on the remote?

You can verify connectivity with a specific configuration request after Config Server starts:

```bash
curl -i http://localhost:8888/orders-service/prod/main
```

Inspect the HTTP status, response body, and logs at the same timestamp. If you need to enable JGit/SSH logging for diagnostics, enable it only briefly in an appropriate environment, restrict log access permissions, and ensure private keys, passphrases, or tokens are never logged.

## 11. Access permissions and secret deployment

In production environments, mount the private key and `known_hosts` as platform-managed secrets or files. An illustrative layout:

```text
/etc/config-server/ssh/
├── known_hosts
└── git-client-key
```

The files must grant read permissions to Config Server's service account. The private key needs the most restrictive permissions possible; `known_hosts` should be mounted read-only so the application process cannot alter trusted host keys on its own.

Governance principles:

- Use a dedicated deploy key for Config Server and grant read-only permissions.
- Store the private key and passphrase in a secret manager; rotate according to organizational policy.
- Manage `known_hosts` as a reviewed and versioned configuration artifact.
- Verify the new fingerprint before every host key update.
- Never write key material into Git, container images, logs, or broadly exposed environment variables.
- Track expiration dates, permission changes, and key revocations.
- When revoking a key, update the secret and verify Config Server is using the new key.

## 12. Summary

- JGit is the Java library used by Spring Cloud Config Server's Git backend to access repositories.
- The client private key authenticates Config Server to the Git server; the server host key verifies the Git server's identity.
- `known_hosts` stores trusted host keys; the hostname and port must match the SSH URI.
- `strict-host-key-checking: true` protects the connection from imposter servers and mismatched keys.
- Verify fingerprints via an independent channel before adding or replacing a host key; `ssh-keyscan` only collects keys and does not verify their authenticity.
- Manage private keys, passphrases, and `known_hosts` with secret/configuration management, least privilege, and rotation procedures.
- When diagnosing, distinguish host key errors, private key errors, repository permission errors, DNS/port errors, and label errors; test from the exact Config Server runtime.

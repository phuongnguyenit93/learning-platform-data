# TLS and Protecting Connection Passwords

## Objectives and Scope

A strong database password can still leak through configurations, images, or logs. An encrypted connection can still reach an impostor server if the client skips certificate and hostname verification. Therefore, protecting Keycloak's connections requires simultaneously controlling the **transport path**, **server identity**, and **credential lifecycle**.

This lesson belongs to the **Data and Configuration** chapter and uses database connections as the primary scenario. The principles also apply to LDAP, SMTP, and external IdPs, because each has its own configuration path and secret consumption mechanism.

After this lesson, you will be able to:

- Distinguish TLS encryption, server verification, and credential authentication.
- Configure database connections with an appropriate trust source for the Keycloak version.
- Supply passwords without embedding them in images, Git, or easily exposed command arguments.
- Preserve secret values across shell, template, and configuration processing layers.
- Rotate passwords/certificates with verification on new connections and across all nodes.
- Handle errors, leakage incidents, and recovery without reviving revoked credentials.

The content focuses on general security infrastructure, independent of application languages and frameworks. Domains, paths, accounts, and secret version names in this lesson are illustrative only.

## 1. Three Distinct Questions of a Secure Connection

| Question | Control Layer | Example |
|---|---|---|
| Can data in transit be read or altered on the network hop? | Transport protection | TLS established before sensitive data |
| Is the peer the authorized server? | Server identity verification | Valid CA chain and hostname |
| Is Keycloak permitted to use the service? | Connection authentication and authorization | Database account with scoped privileges |

The three layers do not substitute for one another:

- TLS does not stop someone authorized to read logs from reading a password out of the logs.
- A secret manager does not protect queries sent over an insecure connection.
- A valid password does not stop Keycloak from connecting to the wrong endpoint if configuration was altered.
- A valid certificate does not automatically grant read/write schema privileges to every client.

```mermaid
flowchart LR
    V[Secret store] -->|Supplies exact version| K[Keycloak]
    C[Trust store and endpoint config] --> K
    K -->|TLS + server verification + credential| D[Database]
    D -->|Database/schema privileges| R[Identity data]
```

With a database proxy or TLS inspection in between, include it in the diagram. Two TLS sessions on either side of a proxy have two termination points and two trust relationships.

## 2. TLS Must Properly Verify the Server

### 2.1. Encryption Is Not Yet Verification

A mode named something suggesting "SSL enabled" may only turn on encryption without fully validating the peer's identity. Read the exact semantics of the option in the Keycloak/database combination in use; do not infer from generic names.

The connecting side must verify:

1. The certificate chain builds to an accepted trust source.
2. The certificate is within validity dates, has the proper key usage/purpose, and meets policy.
3. The target hostname/IP matches an identity in the certificate according to verification rules.
4. The peer demonstrates possession of the corresponding private key during the TLS handshake.

If you only trust the CA without checking the hostname, another certificate issued by the same CA could be used out of context. If you only match the name while skipping trust-source verification, the client could accept an unauthorized certificate.

### 2.2. Endpoint, DNS, SNI, and SAN

Suppose Keycloak connects to `db.internal.example.org`. The server certificate must match that identity, even when DNS returns a different IP after failover.

Do not change the URL to an IP and disable hostname verification to bypass errors. For IP-based connections, both the certificate and verification mechanism must properly support the IP identity. SNI helps the server select a certificate, but does not replace client name verification.

When there is a writer endpoint and multiple replicas, check the failover path as well. A valid certificate on the current node does not prove the promoted node carries the right chain and identity.

### 2.3. Which CAs to Trust and Where?

Trust sources must be provisioned through an integrity-protected workflow. Public CAs are not confidential like passwords, yet anyone able to inject arbitrary CAs can alter which peers the system accepts.

Do not dump an entire directory of unknown certificates into the truststore just to silence one connection error. Identify the required CAs, owners, usage scope, and replacement plan. [Keycloak: Configuring trusted certificates](https://www.keycloak.org/server/keycloak-truststore) describes the system truststore and hostname policy constraints.

Do not assume an HTTPS/SMTP verification option also controls every TLS mode of the database or LDAP. Each protocol client must be verified separately.

## 3. Illustrative Database Configuration

### 3.1. The Combination Must Be Supported

Select the engine/version and options matching the exact Keycloak release. The example below uses PostgreSQL and unified TLS options **when supported by the running version**:

```ini
# Illustrative environment variables, not a complete production configuration.
KC_DB=postgres
KC_DB_URL_HOST=db.internal.example.org
KC_DB_URL_PORT=5432
KC_DB_URL_DATABASE=keycloak
KC_DB_USERNAME=keycloak_app

KC_DB_TLS_MODE=verify-server
KC_DB_TLS_TRUST_STORE_FILE=/run/keycloak-trust/database-ca.pem
```

The password is supplied separately via a secret mechanism, omitted from configuration blocks committed to Git. `verify-server` is documented to enable transport protection and server verification; trust material format also depends on the database provider. See [Keycloak: Configuring the database](https://www.keycloak.org/server/db).

If an older release lacks the same options, use the official mechanism for that combination. Do not force a new variable into an old image and assume the connection is protected simply because the container starts.

### 3.2. A Full URL Can Misconfigure Your Target

If the deployment still has a `KC_DB_URL` or full connection parameter in a higher-precedence layer, editing `KC_DB_URL_HOST` alone may not change the actual connection destination. TLS parameters inside the URL can also conflict with other settings.

Know the effective configuration source: CLI, environment variables, files, and sources supported by the version. [Configuring Keycloak](https://www.keycloak.org/server/configuration) documents precedence and syntax.

Do not diagnose by printing the entire URL if it contains credentials. Log only necessary metadata such as host, database, username, TLS mode, and configuration source name after masking sensitive data.

### 3.3. Database Server-Side Configuration

Client-side TLS enforcement is only half the problem. The database side needs to:

- Present the appropriate certificate and chain.
- Protect the private key and permissions to alter configuration.
- Allow connections only from required network sources.
- Enforce authentication policies and scoped database/schema privileges.
- Require the designed transport protection method, avoiding weaker fallback paths.

Do not leave a plaintext listener open to external networks just because the primary client currently uses TLS. Manage all other access paths to the same service as well.

## 4. Connection Passwords Are Different from User Passwords

The database password authenticates Keycloak's technical identity to the database. It differs from student passwords managed inside the identity system.

Do not copy user password hashing schemes and use an arbitrary hash value as a connection password. Credentials must follow the protocol and mechanism supported by the target server. A value named `hashed_password` in a configuration file does not create security by itself if that exact value can be presented as a credential.

Use a dedicated account for Keycloak, the environment, and the designed scope. Avoid database-wide admin accounts. If separating migration from runtime, ensure an appropriate workflow and permissions; do not arbitrarily strip permissions in a way that breaks schema upgrades.

Exposure blast radius is bounded by both the credential and ACLs. A strong random password attached to a full-privilege account still carries massive impact when leaked.

## 5. Supplying Secrets Without Bundling Them in Artifacts

### 5.1. Separate Three Categories of Data

| Category | Examples | Management Approach |
|---|---|---|
| Non-secret configuration | Host, database, username, TLS mode, CA path | Versioned in an appropriate internal configuration repository |
| Secret reference | `learning/prod/database/password`, version `v17` | Recorded in inventory/pipeline with per-environment access control |
| Actual value | Password accepted by the owning source | Delivered only via secret channels and only to the consuming target |

The reference path above illustrates an external store, not a standard Keycloak option name. Supported pipelines or providers must map it to the configuration source the server actually reads.

### 5.2. Avoid Command-Line Arguments Containing Values

Passing passwords directly in command-line arguments can expose them in shell history, process listings, startup logs, or CI systems. Writing the argument with a shell variable does not guarantee secrecy: the shell may expand the variable into the literal value before spawning the process.

Prefer managed secret injection or configuration source mechanisms. Never embed values in Dockerfiles, image layers, broadly readable manifests, or long-lived deployment artifacts.

Environment variables are often convenient but are not an encrypted vault. Anyone with sufficient privileges over the workload, runtime configuration, or diagnostic memory can read them. Restrict permissions to view deployments, exec, dump, logs, and control processes.

### 5.3. File-Based Secrets Need a Supported Consumption Path

A platform may supply secrets via volumes/files. Understand the exact mechanism Keycloak uses to read them. Do not assume every variable has a `_FILE` variant, or put a file path into `KC_DB_PASSWORD` expecting the server to read the file contents automatically.

If using an organization-managed wrapper/agent, it must also:

- Not print values or enable shell tracing over secret operations.
- Not write temporary files with broad permissions.
- Handle secret source errors intentionally.
- Preserve exact values.
- Pass values only to the required process.

A secret file must only be accessible to the authorized workload and distributor. Grant minimal read access and restrict write access; do not fix permission errors by letting every account read it.

### 5.4. A Secret Store Does Not Automatically Re-Provision Privileges on Target Servers

Updating a value in the store must match the credential accepted by the database. A new secret version has no effect if the database account still expects a different password.

Conversely, deleting an entry in the store does not revoke the old value at the database. Revocation must happen at the credential-owning system, followed by checking related connections/sessions.

## 6. Preserving Characters Across Configuration Layers

### 6.1. A Value May Be Processed Multiple Times

The delivery path often spans multiple layers:

```text
Secret store
    -> value-delivering API/agent
    -> template/orchestrator
    -> environment variable or file
    -> Keycloak configuration reader
    -> protocol client
```

Characters such as `$`, `${...}`, quotes, backslashes, semicolons, or newlines may be interpreted by one of those layers. When a password fails after deployment, the cause may be value mutation rather than the credential source supplying the wrong secret.

Do not weaken password complexity or restrict to an overly simple character set to dodge delivery bugs. Fix how the value is handled.

### 6.2. Version-Specific Literal Value Preservation

Current Keycloak guides describe the `KCRAW_` prefix to preserve `$` characters in environment variable values, including `KCRAW_DB_PASSWORD`. Use this only when supported by the running release; for other releases, apply the escaping/configuration source rules specified by documentation. See [Configuring Keycloak: preserving literal values](https://www.keycloak.org/server/configuration).

Do not set multiple password sources simultaneously with different values and guess which one wins. Every layer before Keycloak, such as templating tools or shells, must still preserve the value intact; server raw mechanisms cannot fix a secret already altered before reaching the process.

### 6.3. Common File-Based Mistakes

- File-generation tools appending a trailing newline not belonging to the actual password.
- A layer trimming whitespace that is legitimately part of the value.
- Encoding altering bytes of credentials containing non-ASCII characters.
- Non-atomic file updates causing the process to read a partially written file.
- New nodes mounting the wrong path or receiving an old version.

Conventions should clearly define what the secret string is and how it is represented. Do not blindly trim whitespace on all secrets. Test with synthetic data containing representative characters in a test environment, then verify connections using the real provisioned value without printing it.

### 6.4. Do Not Use Plaintext Logs for Comparison

To verify delivery, use secret store version IDs, workload revisions, and safe metadata. Avoid recording real passwords or raw hashes of passwords in reports; hashes of weak credentials can assist offline guessing.

A string masked in a UI does not prove other layers mask it too. Inspect requests/responses, pipeline logs, crash dumps, and artifacts along the real data path.

## 7. Distinguish Server Configuration from Realm Vault

Keycloak has a Vault mechanism for supported fields in realm configuration, such as SMTP password, LDAP Bind Credential, and OIDC IdP Client Secret. The `${vault.<key>}` expression is not a universal mechanism for every server option to fetch secrets automatically. See [Keycloak: Using a vault](https://www.keycloak.org/server/vault).

| Scenario | What to Verify |
|---|---|
| Server database password | Supported server configuration source and value preservation |
| LDAP Bind Credential | Vault-supported field, resolver, and accurate realm mapping |
| SMTP password | Field/authentication mode actually using that credential |
| OIDC IdP Client Secret | Correct external client and client authentication method |
| Password-protected TLS private key | Decryption password source and key read permissions per listener/client config |

Do not put `${vault.dbPassword}` into a database option and consider secrets separated unless a supported mechanism evaluates that expression there. Likewise, do not treat a public CA file as a place to store passwords.

For each type, test new nodes and new connections. A warm pool or cached token can keep a misconfiguration hidden at first.

## 8. Verifiable Connection Password Rotation

### 8.1. Determine Overlap Capability

Three common models exist:

| Credential Source Model | Coordination Approach |
|---|---|
| Two concurrent credentials permitted | Provision new, transition all consumers, verify, then revoke old |
| Single active password per account | Coordinated change window; brief disruption possible on un-updated nodes |
| Secondary technical account available | Grant equivalent scoped privileges, switch both username/password, then revoke old account |

Do not assume every database or service supports two active passwords simultaneously. Nor should a secondary account be granted broader privileges merely for easier cutover.

### 8.2. Recommended Runbook

1. **Inventory:** database endpoints, accounts, all nodes/jobs/CLIs using the credential, secret sources, expiration times, and configuration application method.
2. **Prepare:** generate the new credential at the owning source, stage the version in the secret store, and prepare a suitable rollback plan.
3. **Distribute:** update the right workloads, avoiding mismatched pairs of new username/old password or vice versa.
4. **Apply:** reload/restart per supported capabilities; do not assume a volume update means the running process configuration updated.
5. **Verify:** establish new connections from each node group and test representative business paths.
6. **Revoke:** disable the old value/account at the source once conditions are met.
7. **Re-verify:** test new connections and new nodes after revocation; retain secret-free evidence.

Remember infrequent tasks such as exports, backups, migrations, or recovery drills. A rotation may succeed on the running cluster yet break next month's job still referencing the old version.

### 8.3. Old Connections Can Mask New State

Changing a password does not by default terminate already-authenticated database connections. A node still using an old pool may continue operating and only fail when the pool needs to open a new connection.

Therefore, verify:

- Whether nodes received the exact secret version.
- Whether runtime configuration is actually using that version.
- Whether new connections authenticate with the new credential.
- Whether newly started workloads operate after the old credential is revoked.

If a password was leaked, also evaluate database sessions created prior to revocation and the provider's mechanisms to terminate them. Do not treat a password change as proof all existing access was cut off.

### 8.4. Short-Lived Credentials or Workload Identities

Some systems offer dynamic credentials, short-lived tokens, or workload-identity authentication. Choose these only when explicitly supported by the Keycloak/database combination and connection method.

Address expiration, renewal, new connection establishment, pooling, and restarts. Do not replace a static password with a short-lived token in an environment variable assuming the server refreshes it forever. Shortening credential lifetime without a valid renewal path causes periodic outages.

## 9. Replacing Certificates and CAs Alongside Credentials

### 9.1. Do Not Bundle Every Change Unnecessarily

Changing passwords, CAs, hostnames, and upgrading the database simultaneously makes root-causing errors difficult. For routine changes, separate phases so each step has evidence. If an incident forces simultaneous changes, the runbook must specify verification checkpoints at every layer.

### 9.2. Transition CAs in Trust Order

```text
Distribute trust for new CA to relevant clients
    -> confirm every node received it
    -> switch server certificate to new chain
    -> open new handshakes/connections and test failover
    -> remove old CA once no dependencies remain
```

A new truststore may require a restart or separate reload mechanism depending on the version. Do not assume an inbound HTTPS certificate reload mechanism also reloads all database client trust material.

When a CA or private key is suspected compromised, emergency procedures must verifiably revoke trust; do not keep long windows open merely to avoid coordination. Review all trust sources and copies, not just one file on one node.

## 10. Properly Testing Security Properties

### 10.1. Testing Without Passwords in Commands

With standard PostgreSQL clients in environments with appropriate tools, use a password prompt to avoid writing it in the command:

```bash
psql \
  'host=db.internal.example.org port=5432 dbname=keycloak user=keycloak_app sslmode=verify-full sslrootcert=/path/to/database-ca.pem' \
  --password
```

This is an example for the PostgreSQL CLI tool, not Keycloak configuration syntax. Execute an appropriate read-only test operation without unintentionally altering schemas or data.

Tool output only proves the path and trust source of that tool. Keycloak may live in a different network namespace, read a different CA file, or be overridden by another configuration source. Continue verification from the actual workload.

### 10.2. Test Matrix

Failure cases should be rehearsed in a controlled environment using test credentials/resources, avoiding locking production accounts or disrupting real endpoints.

| Scenario | Expected Outcome |
|---|---|
| Valid CA, hostname, and credential | New connection and permitted operations succeed |
| Untrusted CA | Connection fails before proceeding insecurely |
| Certificate hostname mismatch | Rejected |
| Expired certificate | Rejected per verification policy |
| Server offers only unprotected path | Client does not silently downgrade outside design |
| Wrong password | Authentication fails without trying defaults or logging secrets |
| Password with special characters | Value preserved end-to-end, connects properly |
| Node receives old version | Detected via metadata and new-connection test |
| Revoked old credential | Cannot open new connections with old value |
| New node spawned post-rotation | Proper config and store permissions, works with current version |
| Database failover | Standby server presents valid identity and client connects per policy |
| Secret store unavailable | Designed failure behavior, no fallback to weak passwords or other environments |

Do not check only that the process is "running." Readiness, new connections, business queries, and negative tests answer different questions.

### 10.3. Safe Sources of Evidence

Evidence may include:

- Workload revision, secret version ID, and retrieval timestamp.
- Redacted database account/endpoint details.
- TLS mode, public CA fingerprint, and server identity.
- Correlation ID, error category, and test outcomes.
- Old revocation timestamp and post-revocation verification result.

There is no need to record passwords or export private keys. If debug logging must be raised, restrict readers and duration, and inspect actual emitted data before forwarding to central logging.

## 11. Troubleshooting Without Removing Protections

| Symptom | Possible Cause | How to Check/Fix |
|---|---|---|
| TLS handshake error | CA, chain, protocol, expiration, or server private key | Read error type, verify certificate and trust source |
| Hostname mismatch | URL, SAN, or failover path mismatch | Fix endpoint/certificate; keep name verification enabled |
| Authentication failed post-deploy | Wrong credential, character mutation, overriding source | Compare version and delivery path, test with synthetic data |
| Only new nodes fail | Mount/path/permissions/version differs from old nodes | Check configuration and open new connections per group |
| Errors appear late after rotation | Old pool masked un-updated credential | Refresh connections per plan and verify distribution |
| Connects but permission denied | Insufficient database/schema privileges or wrong target | Check account and effective permissions; do not grant admin arbitrarily |
| Local tool works, Keycloak fails | Different network, truststore, config source, or account | Test actual workload path and effective metadata |
| Connects fail after restore | Backup holds revoked reference or value | Supply current secret and verify owning source |

Never use "disable certificate verification to see if it works" as a final fix configuration. Never paste screenshots containing passwords into tickets. Never rotate back and forth across multiple values without tracking versions, or you risk losing visibility into which node uses which version.

## 12. Handling Leaks and Recovery

### 12.1. Secret Appeared in Git or Logs

Revoke/replace at the target system, redistribute new values, and verify. Deleting the line in the current commit or deleting a log entry does not invalidate the old credential.

Investigate access scope, account privileges, and existing connections. If the account had broad privileges, impact extends beyond user login failures. Coordinate with database administrators and incident response to assess unauthorized data reads/writes.

Secret lifecycle and response principles are covered in the [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).

### 12.2. Rollback Must Align Both Sides

Reverting to an old configuration file only works if the source still accepts that credential and it remains safe. Never roll back to a leaked password for quick recovery.

With single-active credentials, recovery may require issuing another new value and resynchronizing. With overlapping dual credentials, reverting to the old version within the window is possible if policy allows. Specify actions at the owning source, distribution store, and workloads—not merely "restore config."

### 12.3. Backups Also Have Secret Lifecycles

A database/config backup may contain sensitive values or external references. Restores need the right secret source and read permissions. Do not assume secrets from backup time remain valid.

Conversely, restoring an auxiliary system can reintroduce old credentials or privileges. Recovery workflows must reconcile revoked values and current security state, not just get the service booting.

## 13. Practical Exercise

A cluster has three Keycloak nodes. The database password is supplied from a secret manager. The team:

- Enabled encryption but skipped hostname verification.
- Embedded the password in startup arguments within the pipeline.
- Updated the secret on two nodes while the third still had the old version.
- Changed the password in the database and observed all nodes still returning passing health checks.
- Spawned a new node whose connection failed.

**Task:** Explain why concluding "rotation succeeded" is wrong and propose verification steps.

**Analysis approach:**

1. Transport protection lacks server identity verification. Require valid hostname/certificates and test that mismatched names are rejected, not just seeing a TLS session.
2. Password in command arguments may leak via process management/CI systems. Move to an appropriate secret supply mechanism and assess whether the exposed value must be revoked.
3. The new version did not reach all consumers. Node health may not force new connections; old pools masked the error.
4. Check configuration sources, character preservation, mounts/permissions, and the new node's secret version. Test new connections from existing nodes.
5. Once all workloads use the right version, confirm the old credential cannot open new connections. If exposure is suspected, assess database sessions authenticated before revocation.
6. Store evidence using revisions, version IDs, TLS metadata, and test results, without printing passwords.

Completion record template:

```text
Environment and target system:
Account/credential identity:
TLS mode, hostname, and trust source:
Effective configuration source:
Secret store/alias and current version:
Updated consuming nodes/jobs:
New connection and new node test results:
Wrong CA / wrong hostname / wrong credential results:
Old credential revocation and session handling if needed:
Verified rollback/restore procedure:
Owner, next rotation due date, and change reference:
```

Complete connection protection must prove both conditions: Keycloak talks to the **right server over a protected channel**, and credentials are issued, stored, used, and replaced only by the **right principal within the right scope**. One strong layer does not compensate for another left open.
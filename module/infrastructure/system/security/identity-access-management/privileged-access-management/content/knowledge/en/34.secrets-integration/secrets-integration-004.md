# Secret injection

## 1. Objectives and scope

Secret injection is the practice of delivering secrets to a workload at runtime so the application can use credentials without embedding them in source code, images, public manifests, or command-line arguments.

In a Privileged Access Management (PAM) module, secret injection connects authorization policy with privilege usage behavior. A vault can protect administrative passwords very well, yet that benefit drops sharply if pipelines copy passwords into logs, containers persist them permanently, or applications continue using credentials after access has been revoked.

After this lesson, you should be able to:

- Distinguish secret injection from secret storage, masking, and encryption.
- Choose an appropriate secret delivery method for Java applications, containers, and automated tasks.
- Design secret delivery flows based on workload identity and least privilege.
- Handle rotation, expiration, connectivity loss, and revocation without creating privilege-escalation backdoors.
- Verify secret delivery via access evidence rather than logging secret values.

The running example is the Java service `checkout-api`, which needs to connect to a database to process orders. The service only requires application permissions on a specific set of tables—not a `root` account, database admin rights, or permission to read every secret in the vault.

## 2. What problem does secret injection solve?

### 2.1. Secrets must reach the right place at the right time

A workload calling another system typically needs one of the following forms of information:

- A service account password.
- A time-bound API token or access token.
- A private key and certificate for machine authentication.
- A dynamically generated username/password pair.
- A temporary credential to perform an approved privileged action.

If a password is placed in source code, anyone with repository read access can obtain it. If baked into an image, anyone pulling the image or inspecting image layers can recover the credential even if a later layer deletes the file. If passed via command-line arguments, the value can appear in process listings, shell histories, or task logs.

Secret injection shifts credential provisioning to runtime. A trusted component authenticates the workload, checks permissions, fetches or issues the secret, and delivers it over a scoped channel.

The key is minimizing copies and lifetime. Injecting a secret at runtime does not make it vanish: the application may still hold the secret in memory and send the credential to the target system during authentication.

### 2.2. Easily confused concepts

| Concept | Answers the question | Does not automatically guarantee |
|---|---|---|
| Secret storage | Where is the secret stored and protected? | By which channel the application receives the secret |
| Secret injection | How does the secret reach the workload? | Whether the secret carries least privilege |
| Secret rotation | When and how is a credential replaced? | Whether the application is already using the new version |
| Secret masking | Which values are redacted in output? | That the value was never leaked via another channel |
| Encryption | In which state or transit path is data encrypted? | That authorized decryptors use it for the right purpose |
| Workload identity | How does the system identify the requesting workload? | That the workload is permitted to retrieve arbitrary secrets |

A pipeline displaying `****` can still pass the secret to an untrusted plugin. An encrypted volume still lets processes with volume read permissions see plaintext. You must evaluate the entire usage flow, not just the storage mechanism.

## 3. Trust flow from identity to target system

A common design comprises six elements:

1. Workload executing business logic.
2. Identity provider or execution platform supplying workload identity.
3. Secret broker, agent, or SDK authenticating with the vault.
4. Policy defining which paths or credential types the workload may request.
5. Injection channel transferring the credential to the application.
6. Target system verifying the credential and corresponding permissions.

~~~mermaid
sequenceDiagram
    participant A as Java application
    participant I as Injector or agent
    participant V as Vault / secret service
    participant D as Database
    I->>V: Authenticate with workload identity
    V->>V: Check policy and environment scope
    V-->>I: Credential with version / lease / expiry
    I-->>A: Deliver via file or runtime channel
    A->>D: Open connection using delivered credential
    D-->>A: Connection under account permissions
    Note over I,V: Renewal and rotation need separate flows
    Note over A,D: Open connections may outlive the credential
~~~

Each arrow is a trust boundary to examine. TLS protects transit to the vault, yet does not prevent an agent from writing a file readable by every process. Proper file permissions also cannot prevent a compromised application from using credentials it is legitimately allowed to read.

### 3.1. Avoiding the "need a secret to get a secret" loop

A common design flaw is removing the database password from configuration and replacing it with a static, broadly privileged vault token. That merely relocates the highest-risk secret.

Prefer authentication grounded in platform identity:

- Service accounts or identities bound to the workload.
- Managed machine identities with explicit lifecycles.
- Short-lived certificates or tokens issued by an established trust mechanism.
- Federation with strict conditions on issuer, audience, environment, and workload.

No mechanism creates trust out of thin air. You must know who issues the identity, who has rights to assign that identity to workloads, how long tokens last, and which components can forge or read tokens.

### 3.2. Mapping permissions per workload

For `checkout-api` running in production, the policy should express these boundaries:

- Only request credentials for `checkout-api`'s database role.
- Do not read credentials for `reporting-api` or other environments.
- Do not administer vault policies or list arbitrary paths unnecessarily.
- Do not receive credentials with TTLs exceeding approved limits.
- Do not reuse the deployment pipeline's identity for the running application.

The role permitted to issue credentials must correspond to actual permissions in the database. A narrow vault policy paired with an admin-privileged database account still produces excessive privilege.

## 4. Choosing an injection channel

No single secret delivery approach is optimal for every system. Choose based on application reload capabilities, credential lifetime, process boundaries, and operational model.

| Delivery method | Suitable when | Controls required |
|---|---|---|
| Environment variables | Legacy apps only read config at startup | Can be inherited by child processes; usually requires restart to update values |
| Mounted or rendered file | App can read files and reload | Read permissions, atomic updates, avoiding copies and temp files |
| SDK calling secret service | App can manage auth, caching, and refresh | Increases code responsibility; must handle dependencies and access failures |
| Agent or sidecar | Want to decouple vault integration from app | Agent becomes a sensitive-privilege component; lifecycle must be managed |
| File descriptor or IPC channel | Workload and platform provide specialized support | Peer authentication, framing, access limits, and reconnect handling |
| Proxy authenticating on app's behalf | Protocols and products support this model | Proxy holds privilege; must bind identity and prevent bypass |

An agent is a component executing injection, not an entirely independent channel: agents typically write files, serve sockets, or provide proxies. SDKs may also cache and keep secrets in memory.

### 4.1. Environment variables

The advantage is easy integration with legacy applications. However, environment variables can leak via:

- Environment diagnostics, crash reports, or debug endpoints.
- Child processes spawned without filtering the environment.
- Administrative tools or process inspection mechanisms, depending on OS permissions.
- Shell scripts using `set -x`, `env`, `printenv`, or printing configuration.
- Support bundle collectors copying environments into diagnostic packages.

Not every user on a machine can read every process's environment; this depends on OS, permissions, namespaces, and hardening configuration. Even so, environment variables should not be treated as dedicated secret storage.

A running process's environment variables do not automatically update when the secret source changes. In this model, rotation typically requires spawning a new process with the new value and replacing the old process in a controlled manner.

### 4.2. Runtime files

Files are suitable when applications can read credentials from a path like `/run/secrets/db/password`. The design should ensure:

- Only required UIDs/GIDs have read access.
- The application lacks write permission to the secret source unless needed.
- Not placed in directories served over HTTP or synced externally.
- Not copied into pre-generated configs, workspaces, artifacts, or images.
- Excluded from automatic collection by backup tools and log collectors.
- Credentials are not embedded in filenames.

Directly overwriting a file in place can cause the application to read a partially written file. The injector should stage a complete version and publish it atomically via an appropriate platform mechanism, such as replacing the file via rename on the same filesystem.

Verify that the actual filesystem, volume driver, and mount mechanism support the desired properties. Do not assume every file write is atomic.

Files in memory-backed filesystems can reduce disk writes, but do not guarantee data never appears in swap, dumps, or snapshots. Evaluate the underlying platform as well.

### 4.3. In-application SDKs and caching

An application calling the secret service directly can proactively fetch new credentials, manage TTLs, and observe errors. In return, it must manage:

- Workload authentication and identity refresh.
- Timeouts, bounded retries, and backoff.
- Caching by version or lease, with clear usage deadlines.
- Avoiding hundreds of threads calling the vault simultaneously when cache expires.
- Not logging request/response payloads containing secrets.
- Revoking and discarding credentials per supported lifecycle.

An unbounded cache can turn a short-lived credential into an indefinitely used secret inside the application, or cause the application to keep using credentials already rejected by the target system.

### 4.4. Init agents and continuous agents

An initialization component prepares secrets only before the application starts. Once finished, it no longer performs renewals or file updates.

A continuous agent can track leases and update secrets, yet requires a mechanism to notify the application when new data is ready. An agent updating a file does not automatically swap passwords sitting inside the application's connection pool.

In some designs, an application may lose readiness when a credential nears expiration without a replacement. That is an operational decision to design deliberately, not a default behavior of every injector.

## 5. Java example: reading a password from a runtime-injected file

Suppose the application receives the file path via the `DB_PASSWORD_FILE` variable. This variable holds the path, not the password. The file is created or mounted by the platform before the application initializes its database pool.

The following example uses Java 17 or newer. It reads at most 4,097 bytes to reject oversized files, performs strict UTF-8 decoding, and does not arbitrarily strip whitespace.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

final class InjectedPassword {
    private static final int MAX_BYTES = 4096;

    private InjectedPassword() {
    }

    static String read(Path path) throws IOException {
        byte[] bytes;
        try (InputStream input = Files.newInputStream(path)) {
            bytes = input.readNBytes(MAX_BYTES + 1);
        }

        try {
            if (bytes.length == 0 || bytes.length > MAX_BYTES) {
                throw new IOException("Invalid injected password length");
            }

            String value;
            try {
                value = StandardCharsets.UTF_8.newDecoder()
                        .onMalformedInput(CodingErrorAction.REPORT)
                        .onUnmappableCharacter(CodingErrorAction.REPORT)
                        .decode(ByteBuffer.wrap(bytes))
                        .toString();
            } catch (CharacterCodingException ex) {
                throw new IOException("Injected password is not valid UTF-8");
            }

            // Example contract: UTF-8 password, no CR/LF/NUL.
            if (value.indexOf('\r') >= 0
                    || value.indexOf('\n') >= 0
                    || value.indexOf('\0') >= 0) {
                throw new IOException("Invalid injected password format");
            }
            return value;
        } finally {
            Arrays.fill(bytes, (byte) 0);
        }
    }
}
~~~

The application can call this during pool creation:

~~~java
String passwordFile = System.getenv("DB_PASSWORD_FILE");
if (passwordFile == null || passwordFile.isBlank()) {
    throw new IllegalStateException("DB password file is not configured");
}

String dbPassword = InjectedPassword.read(Path.of(passwordFile));

// Pass dbPassword into the specific DataSource/pool configuration API.
// Do not concatenate password into JDBC URL, logs, or error messages.
~~~

### 5.1. Limits to understand from the example

This code is not a complete secret manager. It only illustrates the boundary between delivered data and the consuming application.

- The 4,096-byte limit is the sample application's contract, not a universal standard for every secret type.
- `trim()` or `strip()` can alter valid passwords that contain leading or trailing whitespace.
- If the platform intentionally appends a newline, agree on the contract and handle that exact format; do not arbitrarily modify every secret.
- Clearing the byte array reduces lingering copies; it does not guarantee erasing all traces from memory.
- `String` is immutable; you cannot guarantee clearing plaintext created in the JVM. Drivers, pool libraries, and the JVM may create additional copies.
- The path must come from trusted configuration. Never accept a path from a user request to read arbitrary files.
- Reported errors must not contain the secret value; logging must still control exceptions thrown by drivers and related libraries.

Some APIs accept `char[]`, allowing shorter data retention than `String`. However, memory erasure capability depends on the entire library chain; do not claim "zero secret in memory" simply because one layer uses character arrays.

### 5.2. Read once or re-read?

Reading at startup suits applications using static credentials and rolling restarts during rotation. For short-TTL credentials, design proactive refresh.

Do not read the file on every SQL query. That both increases I/O and fails to update credentials on already-opened connections.

A practical pattern is:

1. Credential controller detects a new version.
2. Read a complete snapshot of the new credential.
3. Build a new pool or connection set.
4. Test connectivity using minimal application permissions.
5. Switch traffic to the new pool.
6. Drain the old pool within a bounded timeout.
7. Close the old pool and complete revocation per policy.

If both username and password change together, treat them as a consistent snapshot. Reading two files at two different times can pair an old username with a new password. Use a single atomically published credential document or a versioning mechanism ensuring matching versions are read.

## 6. Kubernetes example: mounting a secret as a file

The following example uses a pre-provisioned Kubernetes Secret object to illustrate how an application receives a file. It does not illustrate vault integration or automatic dynamic credential issuance.

Assume a Secret named `checkout-db-runtime` has key `password`, and the application has read permission via the configured group.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-api
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  containers:
    - name: app
      image: registry.example/checkout-api:example
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      env:
        - name: DB_PASSWORD_FILE
          value: /run/secrets/db/password
      volumeMounts:
        - name: database-secret
          mountPath: /run/secrets/db
          readOnly: true
        - name: temp
          mountPath: /tmp
  volumes:
    - name: database-secret
      secret:
        secretName: checkout-db-runtime
        defaultMode: 0440
        items:
          - key: password
            path: password
    - name: temp
      emptyDir: {}
~~~

The image in the example is an illustrative placeholder. Real deployments require images with verified provenance, versions, and execution permissions. Verify file permissions inside the actual container, including effects of security platforms and volume types.

### 6.1. What does this mechanism ensure?

The application reads the password via a read-only file. It does not need to call the Kubernetes API itself to fetch the Secret; hence the example disables automatic mounting of the service account token into the Pod. Kubelet and the platform's volume provisioning mechanism still participate in delivering the Secret to the workload.

For integrations using CSI drivers, federation, or agents, identity and token requirements may differ. Do not blindly copy token-disabling options into every architecture while overlooking provider requirements.

`readOnly: true` restricts the application from modifying the volume through that mount. It does not stop the application from reading the file and sending the value outward. Network controls, execution permissions, monitoring, and credential permission limits must still be added.

### 6.2. What not to infer

- Base64 values in a Kubernetes Secret do not equal encryption.
- Encryption at rest, API permissions, and node access must be configured and verified.
- Permission to create Pods in a namespace can allow a principal to launch workloads using Secrets in that namespace, depending on admission policies and related controls. Restricting only `get Secret` is insufficient.
- Secret mounts update via the platform's sync mechanism, not an instant update guarantee.
- Mounting via `subPath` does not receive Secret updates in the same way as ordinary Secret volume mounts.
- When a path is replaced with a new version, an application holding an old file descriptor may keep reading old contents. Re-open the path to get the new version.
- An application that has already loaded a password into memory or a pool does not automatically reload just because the file changed.
- Namespaces help organize and apply policies, but do not replace a thorough evaluation of isolation boundaries and cluster admin permissions.

Do not verify mounts by running `cat` and screenshotting a production secret. You can inspect owner, mode, modification time, non-sensitive version metadata, and a scoped authentication test.

## 7. Injection must go hand-in-hand with rotation and TTL

### 7.1. Distinguishing timestamps

For dynamic credentials, distinguish at least four milestones:

- Time the credential is issued.
- Time the credential or lease expires.
- Time the application stops creating new connections with the old version.
- Time the target system stops accepting or terminates usage of the old version.

These four milestones do not necessarily coincide. An expired token may cause new requests to fail, whereas an already-authenticated database connection may keep running depending on the system and revocation mechanism.

Renewing a lease also does not always mean issuing a new password. Distinguish renewing permission to use the current credential from rotation that replaces the credential value.

### 7.2. Planning proactive refresh before expiration

Suppose a credential has a 30-minute TTL. A design might proactively refresh with 10 minutes remaining, retry with backoff, and switch to the new credential before the old one expires.

These numbers are examples, not a mandatory formula. The buffer must accommodate:

- Clock skew within acceptable bounds.
- Timeouts and retries.
- Time to update the injection channel.
- Time to create a pool and validate connections.
- Rolling deployments or draining old connections.
- Brief outages of the vault or target system.

Adding jitter prevents all replicas from refreshing simultaneously. Retry caps and rate limits against the vault are still necessary.

### 7.3. Rotation does not equal complete revocation

A safe rotation cycle typically includes:

1. Generate or obtain the new credential.
2. Deliver the new version to the exact workload.
3. Verify the workload has consumed the new version.
4. Prevent new usage of the old version.
5. Revoke the old credential and handle remaining sessions/connections per system capabilities.
6. Persist transition evidence and revocation outcomes.

If the target system supports only one active password at a time, changing the password can disrupt new connections before consumers receive the new version. Select an appropriate strategy: two alternating accounts, a controlled overlap mechanism if the product supports it, or a maintenance window.

Do not assume an overlap window is always available. That capability depends on the credential type and target system.

## 8. Handling errors without creating backdoors

### 8.1. Startup when the secret is not yet present

When the file has not appeared or the credential is invalid:

- Wait within a bounded timeout if the injector uses asynchronous preparation.
- Do not allow the workload to receive traffic needing the database while unready.
- Return an error with a reason code without printing the secret.
- Do not fall back to default passwords, administrative accounts, or secrets embedded in images.
- Distinguish transient unready states from unrecoverable configuration errors.

Readiness should reflect business serving capability. Liveness should not solely reflect temporary vault unreachability, because mass restarts can discard still-valid credentials and widen the incident.

### 8.2. Temporary vault connectivity loss

Already-issued credentials may continue to be used if still valid and permitted by policy. That is different from arbitrarily extending deadlines.

The application or agent must know:

- Until when the current credential version is permitted to be used.
- When to stop opening new connections.
- When to lose readiness.
- What notification channel exists for remote revocation, or whether it is only detected on next use.
- Whether a separately controlled break-glass process exists.

Do not store long-lived plaintext copies as a "backup plan" outside vault management. If an emergency recovery mechanism exists, it needs its own identity, approvals, expiration, and auditing.

### 8.3. Invalid new file

An injector may produce broken templates, missing fields, or incomplete outputs. Consumers should reject invalid new versions, raise alerts, and continue using the old version only within permitted bounds.

Do not switch a pool to a snapshot missing a password and wait for business errors to surface it. Validate formatting and test connectivity before replacing the serving consumer.

### 8.4. Emergency revocation

When credential exposure is suspected, merely deleting the injection file is insufficient. Copies may still reside in memory or open connections.

Procedures must consider:

- Revoking or disabling the credential at the source and target system.
- Revoking the identity or policy of the compromised workload.
- Blocking or isolating the workload to prevent continued usage.
- Closing connections or terminating sessions if supported by the platform.
- Re-issuing credentials to a clean workload and verifying recovery.
- Preserving forensic evidence under restricted access.

Severity and action order depend on the incident; do not assume restarting the application is always sufficient to address an externally leaked credential.

## 9. Reducing common leak paths

### 9.1. Logs and observability

Do not log passwords, tokens, private keys, or full payloads from secret services. Also examine indirect data:

- JDBC URLs with password parameters.
- HTTP authentication headers.
- Configuration objects automatically converted to strings.
- Traces containing sensitive bodies or metadata.
- Rendered template contents.
- Environment dumps and technical support bundles.

Masking is a supplementary defense layer. It may fail to recognize encoded, split, or transformed values. The primary goal is never collecting secret data into observability systems in the first place.

### 9.2. Processes, shells, and pipelines

Do not pass secrets by concatenating them into command strings. Avoid enabling shell tracing in sections handling credentials.

Deployment credentials should be separated from runtime credentials. Pipelines do not need to read production database passwords if the runtime platform can provision secrets directly to the proper workload.

If the application spawns child processes, pass only the required subset of environment variables. Do not indiscriminately copy all authentication data to file-conversion tools, helper scripts, or diagnostic commands.

### 9.3. Temp files, write permissions, and multiple containers

Temp files holding secrets need restricted permissions from the moment of creation. Writing a file and running `chmod` afterward creates a window where the file has broader permissions than intended.

In multi-container Pods, mount secrets only into containers that genuinely require them. Do not mount the same secret volume into a log-collecting sidecar just because they share a Pod.

Shared process namespaces, debug permissions, exec permissions, and host node filesystem read access can also affect secret accessibility. Evaluate these permissions in a realistic threat model.

### 9.4. Avoiding turning secrets into executable formats

Rendering passwords into shell scripts, YAML, JSON, or URIs via string concatenation can break structure if values contain special characters.

Prefer:

- APIs with separate parameters.
- Format-proper serializers.
- Raw-value files when only a single secret is needed.
- Clear encoding contracts.
- Never running `eval` or `source` on files generated from secret data.

A secret is data. A privileged injector should not turn it into executable code.

## 10. Audit: proving proper delivery without logging secrets

A useful audit record may include:

| Field | Purpose |
|---|---|
| Workload identity | Who actually requested the credential |
| Environment and instance | Distinguish production, staging, and replicas |
| Permitted role or secret reference | Identify privilege scope |
| Version or lease reference | Track lifecycle without logging values |
| Issue, refresh, expiration timestamps | Correlate usage behavior |
| Outcome and error code | Detect denials or system errors |
| Correlation ID | Link events across vault, injector, app, and target system |
| Consumer cutover evidence | Confirm the new version is in use |

Path names, lease IDs, and metadata can also be sensitive. Collect only what is necessary, restrict read permissions, and do not treat all metadata as public.

Do not log hashes of weak passwords in place of passwords. Such hashes can still enable offline guessing attacks. Prefer non-secret version IDs or reference identifiers provided by the management system.

Operational signals worth monitoring include injection success rate, secret wait time, refresh failures, credentials nearing expiration, update latency, and target-side authentication errors. Avoid using secret values or unbounded cardinality labels as metric labels.

## 11. Design scenario for checkout-api

Suppose there are three `checkout-api` replicas, each using a database credential with a 30-minute TTL.

### 11.1. Proposed design

- Each workload authenticates using a production environment identity.
- Policy permits requesting only the `checkout-runtime` database role.
- The database role has minimal business permissions and no administrative rights.
- The injector publishes credential snapshots alongside version and expiry metadata.
- The application refreshes ahead of expiration, builds a new pool, and validates connectivity.
- Old pools drain within a bounded timeout.
- Audits log identity, credential reference, and cutover state.
- Old credentials are revoked per policy once consumers have switched, or immediately during an incident requiring isolation.

Per-replica credentials may be chosen to sharpen accountability and limit blast radius. In return, evaluate account limits, connection limits, issuance throughput, and operational overhead. If sharing a credential, accept the reduced ability to distinguish replicas at the database layer and the broader revocation impact.

### 11.2. Failure scenario

At minute 20, the vault becomes unreachable. The current credential remains valid, though no new version is available. The injector retries with backoff and emits alerts.

Before the safe deadline expires, the application must transition to a predefined state: keep serving business flows not needing the database, lose readiness for database-dependent paths, or stop accepting new requests depending on the architecture.

Do not mark refresh successful simply because the file still exists. Check the current version or expiration timestamp.

Once the vault recovers, the injector fetches a new credential. The application validates the snapshot, builds a new pool, and switches traffic. Restoring connectivity to the vault does not by itself prove the database accepts the new credential; verify both consumer and target.

## 12. Lab exercise

Execute in a lab environment with dummy credentials or restricted accounts.

### Step 1: Define the injection contract

Specify:

- Which workload needs the secret and for what purpose.
- Format, encoding, path, or secret delivery API.
- How the workload authenticates.
- Least-privilege permissions at the vault and target system.
- Static vs. dynamic secret, TTL, and rotation method.
- When the application is considered ready.
- How revocation works and what evidence must be retained.

### Step 2: Verify the happy path

Deliver a test secret via a runtime file. Verify the application connects, regular config files contain no password, and logs contain no test value.

Use a lab-only canary marker to check for leaks across logs/artifacts. Never paste production passwords into search queries or external inspection tools.

### Step 3: Verify access controls

Test from another workload identity and confirm denial. Verify unrelated containers do not mount the secret, files cannot be read by out-of-scope UIDs, and the application cannot modify the secret source via a read-only mount.

### Step 4: Verify rotation

Issue a new version, observe propagation time to the application, and verify new connections use the new credential. Confirm the old version is rejected per target policy while existing connections follow defined behavior.

### Step 5: Verify failure modes

Test cases:

- File missing at startup.
- Empty, oversized, or invalid-encoding file.
- File containing out-of-contract newlines.
- Injector unable to reach the vault.
- New credential rejected by target system.
- Workload identity revoked.
- Credential expiring while connections remain open.

Each case must have expected behavior and observable evidence. An application continuing to return HTTP 200 while all database operations fail is not a sign of successful injection.

## 13. Design flaws to recognize

| Flaw | Consequence | Fix |
|---|---|---|
| Embedding admin vault token in image | Image becomes a source of broad privilege | Use workload identity and narrow policies |
| Copying secrets into long-lived config files | Increases copies outside lifecycle control | Read from controlled runtime channels |
| Using init container with short-TTL credentials without refresh | Application retains expired versions | Choose continuous refresh or replace process before expiry |
| Updating file only without updating pool | Rotation never reaches actual consumers | Implement reload and connection-switching protocol |
| Printing config to debug | Credentials enter logs and support bundles | Log only necessary metadata |
| Giving all workloads one admin account | Large blast radius, weak accountability | Separate identities and business permissions |
| Falling back to default password on vault error | Creates an out-of-policy bypass | Design explicit error and recovery states |
| Deleting file and treating as revoked | Credential remains usable elsewhere | Revoke at source/target and handle sessions |
| Calling `trim()` on all passwords | Alters valid values | Align on data contract |
| Auditing only Secret read RBAC | Overlooks workload creation or debug rights | Evaluate all paths reaching runtime |

## 14. Self-check questions

1. Why is moving a password from YAML to an environment variable insufficient to conclude it is secure?
2. Which identity does the workload use to fetch its first secret?
3. Who has permission to assign that identity to another workload?
4. When the secret file changes, does the connection pool automatically start using the new password?
5. How are username and password read so versions are never mismatched?
6. How does credential TTL differ from the lifetime of an authenticated connection?
7. When the vault loses connectivity, until what point may an application use a cached version?
8. Does the revocation procedure handle in-memory copies and open sessions?
9. Do audits prove consumers switched to the new version without logging secret values?
10. Do any debug, exec, Pod creation, or node-read permissions bypass the limits set for the secret?

Complete secret injection must connect identity, policy, delivery channel, consumer, rotation, and revocation. The goal is for the workload to receive the exact credential with required permissions and lifetime, while credential usage is verified through non-secret evidence.

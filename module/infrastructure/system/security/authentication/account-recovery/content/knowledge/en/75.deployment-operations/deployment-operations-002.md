# Secret Injection for Recovery — Providing Secrets to Account Recovery Services

## 1. Purpose and scope

**Secret injection** is the practice of supplying secret material to a workload at the time it is needed through an authenticated, access-controlled delivery path. The goal is to enable the service to operate without embedding production secrets in source code, container images, or deployment manifests.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, secrets may grant the ability to send recovery messages, verify webhooks, compute HMACs for tokens, decrypt protected data, or connect to state stores. Exposing an email-sending credential does not have the same impact as exposing a token-signing/MAC key, yet both can undermine the recovery flow when users lose their password, MFA, passkey, or authentication device.

This lesson builds a workflow spanning workload identity, secret loading, startup validation, rotation, and incident response. Resource names, properties, key IDs, and timelines are examples. No production secret values appear in any configuration snippet.

The Spring Boot and Kubernetes examples illustrate one integration approach. They do not assert which framework, cluster, or secret store already exists in a project; when implementing, choose configurations matching that environment's actual versions and operational mechanisms.

## 2. Inventorying what is truly a secret

Before choosing environment variables, mounted volumes, or an SDK, inventory secrets by the **capabilities they grant**.

| Component | Example capability | Consequences to assess upon exposure |
|---|---|---|
| Email/SMS provider API credential | Send messages within granted scope | Spam, message spoofing, cost, and recovery channel impact |
| Webhook verification secret | Verify callback authenticity | Potential callback forgery if verification is bypassed or forged |
| Token HMAC or token-digest key | Compute MACs for token verification | Potential forgery or attack assistance depending on token structure and server state |
| Recovery assertion signing private key | Sign assertions trusted by another party | Issuing forged assertions accepted within verifier scope |
| Decryption key or KMS access | Read encrypted data | Exposure of data covered by that key/permission |
| Database/session store credential | Read or modify authorized state | Leakage or tampering of recovery cases, tokens, sessions |
| Workload identity credential | Prove workload identity | Access to secrets or services granted to that identity |
| Operational tooling credential | Create, grant, or revoke system privileges | Abuse of administrative rights, subverting recovery processes |

Not every piece of secret-related data is itself a secret:

- Key IDs or secret version IDs are typically metadata, though they may still be operationally sensitive.
- A KMS key reference is not key material; permission to call KMS determines what the workload can do.
- Public keys used to verify signatures do not need to be kept secret like private keys.
- Provider endpoints, tenant mappings, and policy flags may not be secret, yet their integrity must be protected.

A misconfigured endpoint can send credentials to an untrusted server. Therefore, “not secret” does not mean “anyone may modify it”.

### 2.1. Infrastructure secrets differ from user tokens

User reset tokens, OTPs, recovery codes, and bearer session tokens are sensitive data generated within business flows. They are not shared configuration items to be placed into deployment secrets.

Do not bundle all user reset tokens into a Kubernetes Secret or a runtime configuration file. They require their own lifecycle: issuance, account/action binding, expiration, attempt limits, single-use consumption, and revocation.

Similarly, passkey private keys normally reside within the authenticator under the passkey model in use; the service does not need to collect users' private keys to “re-inject” them upon device loss.

### 2.2. Metadata to manage

For each infrastructure secret, track:

```text
logical purpose
environment and tenant scope
owner and on-call
consumer workload identities
secret/key version
delivery mechanism
how the application receives updates
actual upstream permissions
expiration/rotation/revocation conditions
legacy data or tokens still depending on it
post-change verification method
```

This information serves design and operations; it is not a request to print raw secret values into a shared inventory.

## 3. Trust chain from secret store to recovery operation

A typical distribution chain:

```mermaid
flowchart LR
    A[Workload identity] --> B[Permission policy]
    B --> C[Secret store or KMS]
    C --> D[Authorized delivery mechanism]
    D --> E[Recovery process]
    E --> F[Purpose-scoped operation]
    C --> G[Audit by version and identity]
    E --> H[Secret-free state metadata]
```

Every link must be verified:

1. **Who is the workload?** Identity must be tied to a specific environment and service.
2. **What may it read or use?** Grant only the required secrets and operations.
3. **Where is it delivered?** Only to the right pod/container/process, not to every workload in a namespace.
4. **Which version is the application using?** Actually loaded version metadata must be observable.
5. **Who revokes it during an incident?** Action must take effect where credentials are accepted, not just by deleting local copies.

Do not solve the bootstrap problem by leaving a long-lived secret-store password sitting right next to the secrets it protects. Where the platform supports it, use workload identity and short-lived credentials with appropriate audiences and scopes.

A Kubernetes ServiceAccount represents workload identity in Kubernetes. Automatic token mounting can be disabled via `automountServiceAccountToken: false` when a pod does not need it; external identity mechanisms may require separate token projection depending on platform design. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)

### 3.1. Reading a secret is not the only permission that matters

Someone without direct permission to read a Secret may still obtain its value if allowed to create a pod referencing that Secret and control the pod's contents. Consequently, permissions to create/modify workloads, choose service accounts, exec into containers, and access debugging tools also fall inside the security boundary.

Kubernetes documentation likewise recommends scoping secrets to only the containers that need them and scrutinizing permissions to create pods that use Secrets. [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/)

A sidecar that does not need an SMS API key should not have that API key mounted. Two containers sharing a pod is no reason to copy every secret into both.

### 3.2. Scoping permissions by recovery function

For instance, a notification-sending worker may only need permission to send under an approved sender/domain. It does not necessarily need token HMAC keys or permissions to alter authenticators.

A token-verification service may not need provider credentials if notifications are handled by another component. A rotation component may be allowed to create new versions without needing access to user data.

Separating permissions reduces blast radius, but must mirror the real architecture. Do not create nominal splits while still granting the same full secret-store admin role to every workload.

## 4. Choosing an injection method and understanding its limits

| Delivery method | Good fit when | Things that must be handled |
|---|---|---|
| Environment variable | Runtime has clear env integration, managed restart process | Leakage via dumps/debugging; running processes do not pick up new env values automatically |
| Mounted file/volume | Distributing material as files with explicit read permissions | Filesystem permissions, file updates, whether the process actually reloads |
| SDK reading secret store | Need versioning, leases, or direct access control | Identity, timeouts, caching, permissions, and bootstrap |
| CSI/agent file delivery | Integrating secret store with runtime via platform components | Agent/driver privileges, synchronization, generated copies, and reloads |
| Calling KMS/HSM for crypto | Wanting to restrict export of key material | Operation permissions, latency, quotas, availability, and audit |

No option automatically eliminates all risk. Once a process has permission to read a secret for use, code execution vulnerabilities in that process can abuse that permission or extract exportable material.

### 4.1. Environment variables

Environment variables are a delivery vehicle, not an isolated vault. You must control environment-dumping tools, crash reports, debug shells, monitoring agents, and process inspection privileges.

Do not pass secrets via command-line arguments merely to avoid environment variables. Command lines can appear in shell history, process listings, or operational logs.

For secrets injected from Kubernetes into env vars, updating the Secret does not automatically update env values in a running container; containers must be recreated per workflow. [Kubernetes — Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/)

### 4.2. File mounts

File mounts allow restricting paths and read permissions while keeping secrets out of images. However, files can still be read by processes or debugging tools with sufficient privileges.

Kubernetes updates mounted Secret volume contents using eventual consistency. Volume mounts using `subPath` do not receive automatic Secret updates. Furthermore, an updated file does not mean the application has reloaded the value into memory. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)

When choosing reload, define which files form a consistent bundle and how the application swaps the entire snapshot. Never read an active key ID from a new version while reading key bytes still belonging to the old version.

### 4.3. Using keys via KMS instead of placing key bytes in the process

Some platforms allow workloads to compute MACs or signatures via a key management service. For example, AWS KMS provides `GenerateMac` and `VerifyMac` for HMAC keys; key material stays inside KMS while the application calls the API. [AWS KMS — HMAC keys](https://docs.aws.amazon.com/kms/latest/developerguide/hmac.html)

This reduces the need to distribute raw keys, though API invocation permissions remain high-value privileges. A compromised process can still abuse permitted operations while its access remains valid.

If a verifier holds a raw HMAC key, cryptographically it also has the ability to generate MACs. A “verify-only” label in code does not alter the symmetric nature of the key. Separating capabilities requires service-level access controls or an appropriate asymmetric signature model.

### 4.4. Base64 is not security encryption

Kubernetes Secrets use base64 in the `data` field; this encoding does not protect contents from anyone who can read the Secret. Configure encryption at rest, API access control, and delivery paths according to your threat model. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)

Do not commit a base64-encoded API key to Git and treat it as masked. Likewise, renaming a field from `password` to `opaque-value` makes it no less sensitive.

## 5. Example: Kubernetes file mount and Spring Boot config tree

This example uses a **pre-provisioned Kubernetes Secret** in the proper namespace and mounts the required keys into a container. The manifest contains no secret values and does not create credentials itself.

Suppose a managed bundle named `recovery-runtime-v18` contains these keys:

```text
provider-api-key
active-token-key-id
token-hmac-key-base64
```

Here `active-token-key-id` is metadata managed alongside the bundle; the remaining two keys hold sensitive material. This bundle is a simple single-active-HMAC-key pattern, not yet a multi-version keyring for rotation.

### 5.1. Pod spec excerpt

```yaml
spec:
  template:
    spec:
      serviceAccountName: account-recovery
      automountServiceAccountToken: false

      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001

      containers:
        - name: recovery
          image: registry.example.invalid/recovery:example-v18

          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL

          volumeMounts:
            - name: recovery-secrets
              mountPath: /run/secrets/recovery
              readOnly: true
            - name: runtime-tmp
              mountPath: /tmp

      volumes:
        - name: recovery-secrets
          secret:
            secretName: recovery-runtime-v18
            optional: false
            defaultMode: 0440
            items:
              - key: provider-api-key
                path: recovery.secrets.provider-api-key
              - key: active-token-key-id
                path: recovery.secrets.active-token-key-id
              - key: token-hmac-key-base64
                path: recovery.secrets.token-hmac-key-base64

        - name: runtime-tmp
          emptyDir: {}
```

This is an illustrative excerpt to integrate into a Deployment; it omits selectors, real images, resources, probes, and full environment policies. UID, GID, and writable directories must match the container image. `0440` is an example YAML mode; verify actual read permissions using the exact user running the application.

The paths above belong to the container's Linux filesystem, not a developer workstation.

This native Secret volume pattern does not require the process to call the Kubernetes API to read Secrets, so default token auto-mounting is disabled. If using an SDK, CSI driver, or identity federation that requires a separate token, configure that identity path per platform requirements; never disable a mandatory credential and replace it with a shared administrative account.

The `items` list limits which keys enter this volume. Secrets are not mounted into other containers merely because they share a pod. Mounting read-only prevents writes through the mount; it does not prevent a process with read access from copying values out.

### 5.2. Importing into the Spring Environment

Application configuration can use:

```yaml
spring:
  config:
    import: "configtree:/run/secrets/recovery/"

management:
  endpoints:
    web:
      exposure:
        include: "health"
  endpoint:
    health:
      show-details: never
    env:
      show-values: never
    configprops:
      show-values: never
```

Spring Boot supports `configtree:`, where filenames form property names and file contents provide values. Filenames containing dots also map to the corresponding properties. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)

In this example:

| Mounted file | Property |
|---|---|
| `recovery.secrets.provider-api-key` | `recovery.secrets.provider-api-key` |
| `recovery.secrets.active-token-key-id` | `recovery.secrets.active-token-key-id` |
| `recovery.secrets.token-hmac-key-base64` | `recovery.secrets.token-hmac-key-base64` |

Do not use `optional:` for mandatory imports in the example production profile. However, a successful directory import does not prove every property is present: validation of required fields is still necessary.

Control every configuration source that could override values, including environment variables, startup arguments, and other configuration files. Never accept a situation where a new version is mounted yet an old env var silently wins via configuration precedence.

### 5.3. Why should default values not be declared?

Avoid configurations like:

```yaml
# Anti-pattern for a mandatory production cryptographic key:
recovery:
  secrets:
    token-hmac-key-base64: "development-default"
```

When injection fails, a fallback can cause multiple instances to share a predictable key or a test-environment key. Booting successfully with the wrong credential can be far more dangerous than failing startup cleanly.

Local profiles may use separately generated test material and mock providers. Never allow the production profile to automatically fall back to local configuration when the secret store is unreachable.

## 6. Binding and validation without leaking values

The following Java sample illustrates binding with `@ConfigurationProperties`, validating three fields, and overriding default `toString()` to avoid printing the full record. It is illustrative code, not an existing module implementation.

```java
import java.util.Arrays;
import java.util.Base64;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "recovery.secrets")
public record RecoverySecretProperties(
        String providerApiKey,
        String activeTokenKeyId,
        String tokenHmacKeyBase64) {

    public RecoverySecretProperties {
        if (providerApiKey == null || providerApiKey.isBlank()) {
            throw new IllegalArgumentException(
                "Required recovery provider credential is missing"
            );
        }

        if (activeTokenKeyId == null
                || !activeTokenKeyId.matches("rk-[a-z0-9-]{1,48}")) {
            throw new IllegalArgumentException(
                "Recovery key metadata is invalid"
            );
        }

        if (tokenHmacKeyBase64 == null
                || tokenHmacKeyBase64.isBlank()) {
            throw new IllegalArgumentException(
                "Required recovery token key is missing"
            );
        }

        byte[] decoded = null;

        try {
            decoded = Base64.getDecoder().decode(
                tokenHmacKeyBase64
            );

            if (decoded.length < 32) {
                throw new IllegalArgumentException(
                    "Recovery token key does not meet local policy"
                );
            }
        } catch (IllegalArgumentException ignored) {
            throw new IllegalArgumentException(
                "Recovery token key material is invalid"
            );
        } finally {
            if (decoded != null) {
                Arrays.fill(decoded, (byte) 0);
            }
        }
    }

    @Override
    public String toString() {
        return "RecoverySecretProperties[REDACTED]";
    }
}
```

Register the configuration type, for example:

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(RecoverySecretProperties.class)
public class RecoverySecretConfiguration {
}
```

Constructor binding and ways to register `@ConfigurationProperties` are documented in Spring Boot configuration guides. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)

### 6.1. What the validation above proves

In this example, local policy requires an HMAC-SHA-256 key to be at least 32 bytes after decoding. This is an application-pattern requirement, not a default imposed by Spring Boot.

Length does not prove entropy. A repeated 32-byte string is still a weak key. Key material must be generated by an appropriate key generator or key management service, never from service names, deployment dates, or operator passwords.

A syntactically valid Key ID also does not prove the key is permitted for use. When loading an actual keyring, you still need to check that the ID belongs to an approved version/bundle, matches the environment, and matches the intended purpose.

### 6.2. What the sample does not fully protect against

Overriding `toString()` only protects that call path. Serializers, reflection, debuggers, or a log statement calling an accessor directly can still expose secrets. Never return this configuration object from a controller and never place it into audit payload fields.

The sample uses `String` for binding compatibility, so values may persist on the heap and in internal copies. `Arrays.fill()` only clears the temporary array held by that code; it does not erase every copy or guarantee the JVM holds no residual material.

Protect heap dumps, core dumps, attach/debug tooling, and host access permissions. Avoid logging full exceptions or rejected property values in binding errors; error messages must identify the failure class without including the rejected value.

### 6.3. Format and newlines must have a contract

Text secrets and raw key bytes do not follow the same handling rules. Do not blindly `trim()` every secret to make errors disappear: some credentials may contain significant whitespace or bytes.

Define explicitly whether files contain UTF-8 text, standard Base64, PEM, or binary. Provisioner and consumer must agree. With the Base64 example above, invalid data, including whitespace rejected by the decoder, will fail validation.

Never print the “currently read value” to debug encoding issues. Report which property was invalid and which version was requested over an access-controlled channel.

## 7. Startup, readiness, and reload

### 7.1. Layered checks

| Check layer | What you learn | What must not be inferred |
|---|---|---|
| Delivery | File or expected reference exists | Does not mean the secret holds the right value |
| Syntax | Format, length, bundle structure are valid | Does not prove upstream accepts it |
| Authorization | Workload can execute required operations | Does not mean permissions are minimal |
| Compatibility | Issuer/verifier read the same version contract | Does not prove all replicas have converged |
| Business | Test recovery completes an allowed flow | Does not prove all incident scenarios are covered |

Upstream checks must use safe, bounded operations. Do not send real SMS messages to users or open production recovery cases just so each pod can check liveness.

If a provider lacks a safe credential-check API, design smoke tests using approved test accounts and channels. Do not interpret “TCP connects” as “credential is authorized to send from the proper sender”.

### 7.2. Readiness differs from liveness

If a mandatory secret is missing or the keyring is invalid, the instance must not accept work depending on that secret. You can fail startup or mark that capability unready according to architecture.

Liveness should not depend on successfully sending an email to a provider. An upstream outage could cause all pods to crash-loop without fixing the root cause.

An application with multiple capabilities may separate readiness or routing for issuers, verifiers, and notification workers. Whichever approach is chosen, never fall back to unprotected tokens or weaker verification methods to appear “healthy”.

### 7.3. File changes do not guarantee object changes

The `@ConfigurationProperties` sample above is bound at bean creation time. Kubernetes updating a file does not automatically establish a protocol to reload a keyring or recreate a provider client.

Choose explicitly between two approaches:

- **Startup loading:** create a new Secret version, roll out new instances, and verify each instance's version.
- **Intentional reload:** a loader watches/re-reads, validates the full snapshot, swaps the snapshot atomically, and handles related clients/connections.

Do not assume an arbitrary annotation or file watcher will update every object in the application simultaneously.

### 7.4. Consistent snapshots

A bundle may contain an active key ID, a set of allowed verification keys, and policy metadata. The loader should:

```text
read a specific bundle/version
    -> validate structure and source
    -> confirm active key is in the allowed set
    -> check algorithm/purpose/environment
    -> construct an immutable snapshot
    -> swap the active snapshot in a single operation
```

An in-flight request should use one consistent snapshot for its operation. Never read an active key ID before a reload and then read the key map after the reload.

When reload fails, do not replace a good snapshot with an empty one. However, continuing with the old snapshot is valid only if policy still permits it: a key revoked due to compromise must not remain in use merely because it is “last known good”.

### 7.5. Observing versions without observing values

You can record bundle version, non-secret key ID, load timestamp, and validation status in appropriately scoped telemetry. There is no need to log raw secrets or leading/trailing characters of a secret.

Avoid using a public checksum of a low-entropy password or secret as a “fingerprint” because it can assist offline guessing. For managed secrets, a provider-issued version ID is usually a cleaner observability choice.

Metadata also requires access control; do not expose full key names and environment layout on public health endpoints.

## 8. Rotation must match the secret type

Rotation is replacing active key material or credentials with a new version through a compatible procedure. Revocation is ensuring the old credential/authority is no longer accepted where it is used. The two are related but not interchangeable.

OWASP describes a secret lifecycle comprising creation, rotation, revocation, and expiration; short-lived mechanisms or automated rotation should be paired with least privilege and revocability. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)

| Type | Changes typically coordinated | Completion evidence |
|---|---|---|
| Provider API credential | Clients/connections use new credential, correct sender permissions | New credential works, old credential revoked at provider |
| Webhook shared secret | Both sender and receiver support transition window | Valid callbacks verified, retired credential no longer accepted |
| HMAC key | Issuer, verifier, unexpired tokens, and key ID metadata | All consumers read new format, retirement boundary of old key proven |
| Private signing key | Signer uses new key, verifier holds matching public key | New assertions valid, revoked key no longer trusted per policy |
| Encryption key | Legacy data still needing decryption or rewrap/re-encryption | Retained data remains readable through authorized paths |
| Database credential | Pools, open connections, permissions, and leases | New connections use proper identity; old permissions handled at backend |
| Workload credential | Token audience, leases, and identity privileges | Refreshes work cleanly, revoked tokens/privileges no longer usable |

Do not apply one “swap file and restart” recipe to every type. A connection pool may retain already-authenticated connections; a verifier may cache a keyring; an in-flight token may still require the old key.

### 8.1. Planned rotation vs. compromise response

During planned rotation, you can design an overlap window to minimize disruption. When there is evidence of key compromise, accepting the old key during that window may continue enabling forgery.

Emergency decisions must specify:

- Which key or credential is suspected and the confidence level.
- Capabilities an attacker could exercise.
- Where permissions must be revoked or acceptance halted.
- Which tokens, cases, or users may be affected.
- Which safe recovery paths remain available.
- Conditions and verification steps to restore functionality.

Do not retain a compromised key just so all old links still open. Conversely, do not wipe unrelated keys before understanding the scope.

## 9. Rotating recovery token keys

### 9.1. Separating infrastructure keys from single-use tokens

Suppose the service generates a random token with sufficient entropy and stores a token record with an HMAC digest. Each record holds server-controlled metadata, for example:

```text
recordId
tenantId
accountId
recoveryCaseId
action
issuedAt
expiresAt
keyId
tokenDigest
consumedAt
revokedAt
```

This schema is an illustrative model. An HMAC can bind the token and context using an unambiguous encoding that distinguishes purpose and environment.

An HMAC key does not replace token randomness. Nor does it inherently enforce single-use: the server must still check record state and consume it via an appropriate atomic operation.

If self-contained signed/MAC tokens are used, requirements for action scoping, expiration, case binding, and replay prevention must still be designed accordingly.

### 9.2. Key ID is a bounded selector

When verifying an old token, select the exact key used at issuance rather than always using the newest active key.

The key ID can come from a server record whose source is authenticated. If it resides inside a client-submitted token, it is untrusted input until validated. Allow mapping only through a managed allowlist/keyring.

Never interpolate client-supplied `kid` directly into:

```text
filesystem paths
environment variable names
secret-store paths
key-lookup URLs
unbounded KMS key references
```

If no valid key ID is found, reject per contract. Never brute-force every secret across the organization and never fall back to a default key.

### 9.3. Rollout order: read first, write second

Pattern with two logical keys `rk-a` and `rk-b`:

| Phase | Key issuing new tokens | Keys allowed to verify unexpired tokens | Transition condition |
|---|---|---|---|
| R0 | A | A | Pre-change state |
| R1 | A | A, B | All required verifiers support B |
| R2 | B | A, B | Issuers switched under control; all instances monitored |
| R3 | B | B | No A tokens remain eligible under policy |

The table describes application policy. With raw HMAC keys, the “allowed to verify” set does not cryptographically strip a process's ability to compute MACs with that key; this is why key material scope and operational privileges must be weighed carefully.

In R1, roll out B to authorized verifiers before issuers begin minting B tokens. If issuers switch first, a request could receive a valid token from a new node only to be rejected by an older node.

In R2, confirm all issuers have stopped creating A tokens, including background workers, delayed jobs, standby regions, and older serving versions. Do not treat rollout start time as the last A issuance time if old issuers may still be running.

### 9.4. When can A be retired from verification?

If there is no compromise and policy allows existing tokens to live until expiration, the retirement cutoff must account for the latest possible issuance under A, maximum accepted token lifetime, and clock rules enforced by verifiers.

Reasoning model:

```text
earliest retirement
    >= last possible issuance with A
       + maximum accepted token lifetime
       + applicable allowed clock skew
```

This is not a fixed formula for every system. You must also check extended tokens, outlier issuers, queues, and data proving the final issuance time.

For example, if tokens live at most 10 minutes and the system allows 30 seconds of clock skew, use those values only if verifiers actually enforce the same limits. A worker minting an A token after rollout shifts the final timestamp.

Slow queues are no reason to automatically extend token expiration. If a notification carries an expired token, handle it through the permitted reissuance workflow rather than altering old timestamps to make the link work.

### 9.5. Single-use state must be preserved

After locating the right key and verifying the digest/MAC, the server must still verify:

1. Matching tenant, account, case, and action.
2. Record is unexpired, unrevoked, and unconsumed.
3. Case is in a state permitting execution.
4. Risk constraints and attempt limits are satisfied.
5. Consumption and security changes are executed consistently.

Two concurrent requests must not both succeed merely because both verified the valid HMAC before writing state.

Key rotation must also never reset `consumedAt`, reopen closed cases, or revive revoked tokens.

### 9.6. Losing an old key cannot always be fixed by rehashing

If only the HMAC digest of a random token is stored, the application typically does not retain the raw token to recompute the digest under a new key. Not retaining raw tokens is part of data-protection design.

Therefore, deleting an old key too early can render pending tokens unverifiable. The proper path is to reject safely and let users restart under policy, not try to infer or reconstruct old tokens.

If an old key is exposed, preserving every old token is not the primary objective. Evaluate revoking affected records and protecting users against forged assertions or tokens.

## 10. Rotating provider credentials and webhook secrets

### 10.1. Provider credentials

A sample procedure:

```text
create credential B with appropriate scope/sender
    -> distribute version B
    -> instances/clients load B
    -> controlled smoke test
    -> confirm all required consumers have switched
    -> revoke A at provider
    -> verify A is no longer accepted
```

If the provider does not support two simultaneous credentials, build a dedicated cutover plan with a planned outage window or another approved mechanism. Never assume overlap capability.

Verifying that token B is valid does not prove it has permission to send from the right domain or tenant. Verify the exact assigned service operation using safe test data.

After reload, a provider SDK or connection pool may still hold the old credential. Confirm that clients are actually replaced or designed to fetch new credentials, rather than checking only the mounted file or version.

### 10.2. Webhook verification

When a provider signs callbacks with a shared secret, rotating the secret at the receiver before the sender rotates can cause legitimate callbacks to be rejected.

An acceptance window with two secrets should be used only if the protocol/provider and policy allow it. Bound the secret set, time window, and purpose. Still verify timestamps, replay protection, message identity, and event context per protocol.

A verified “delivered” callback does not by itself prove the real account owner read the message or completed recovery. Never treat injecting a valid webhook secret as grounds to bypass identity verification conditions.

When a webhook secret is compromised, overlap can prolong forgery exposure. Emergency handling must differ from routine periodic rotation.

## 11. Rollback, revocation, and backup/recovery data

### 11.1. Code rollback must not revive revoked credentials

Rolling back an image can bring old code back, yet secret generation and revocation state are independent security decisions.

For instance, after switching to key B, an older image that only understands A may fail to read B tokens. A controlled rollback option is to use a code version compatible with the current format/keyring rather than automatically reverting the secret back to A.

If A was revoked due to compromise, rollback must not allow it to resume issuing or verifying tokens. Durable state/policy and proper distribution controls are needed to stop an older deployment from restoring A.

Simply changing an alias or removing a reference from config does not remove key bytes already residing in a running process. When raw keys are exposed, act at the point where tokens or privileges are accepted.

### 11.2. Deleting copies does not mean revoking credentials

These actions carry different meanings:

| Action | What it can achieve | What it does not automatically achieve |
|---|---|---|
| Delete mounted file or Secret object | Restricts that delivery path | Does not erase raw values already copied or loaded into memory |
| Create new secret-store version | Provides a new value for distribution | Does not force every consumer to adopt it |
| Delete old secret-store version | Prevents future fetches from that source | Does not invalidate the old API key at the provider |
| Revoke API key upstream | Stops upstream from accepting the key per its rules | Does not remove copies from logs or container images |
| Stop accepting key ID in verifier | Blocks tokens under that key policy | Does not undo actions already executed |

When a secret carries a lease or expiration, distinguish expiration metadata in the secret store from the backend actually rejecting the credential. Verify where the privilege is exercised.

### 11.3. Backups and disaster recovery

Decryption keys, old verification keyrings, and disaster-recovery secrets have distinct retention requirements. Delete material only after assessing which data or tokens still depend on it and whether policy still permits its use.

Backups must protect read access, integrity, traceability, and disposal schedules. Operators authorized to perform restores do not automatically need to view plaintext for every secret.

When restoring an environment, never blindly roll back consumed/revoked states into the past and accept old tokens again. Reconcile against active security decisions and keys revoked prior to the incident.

A recovery plan consisting merely of “backup still has the key file” is insufficient if you do not know which key version corresponds to which data, who may use it, and how to verify it.

## 12. Deployment pipelines without carrying production secrets everywhere

### 12.1. Separating build and runtime

Application images should be built without production recovery credentials. Inject only necessary references/versions via managed deployment configuration; sensitive material is supplied to workloads through the chosen runtime channel.

If a build requires credentials to pull private artifacts, treat those as dedicated build secrets. Docker supports secret mounts/SSH mounts for builds; avoid passing secrets via `ARG` or `ENV` where they can end up in artifacts or metadata. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/)

Do not `COPY` a secret file into an image and delete it in a subsequent command assuming all traces are gone. Control build contexts, layers, caches, and intermediate artifacts.

### 12.2. Pipeline permissions

Separate permissions:

```text
permission to build images
permission to update deployments
permission to create secret versions
permission to distribute secrets to workloads
permission to revoke credentials upstream
permission to read plaintext secrets
```

A deployment pipeline does not necessarily need all of those permissions. If it only needs to update a reference to an already-approved version, it need not download plaintext secrets onto the runner and write them back out.

When using platform identity federation, restrict trust to authorized repositories/jobs/environments and purpose-scoped roles. Never use a single long-lived administrative credential across all pipelines and environments.

Also consider permissions to edit workflows and execute code inside jobs that have access to secrets. Untrusted pull requests must not gain a path to read production secrets through test jobs.

### 12.3. Frequently overlooked copies

- Artifacts containing rendered configuration files.
- Helm values or manifests exported with secret values included.
- Env files, temporary directories, and runner caches.
- Shell recordings, command histories, and transcripts.
- Diff outputs between two secret versions.
- Tickets, clipboards, screenshots, and runbooks.
- Output from debugging tools inside containers.
- Support bundles containing heap dumps or environments.

CI masking reduces certain leaks, but cannot reliably catch encoded, split, or alternatively logged values.

Use fake/sandbox secrets for testing. Having a local file git-ignored does not protect it from filesystem permissions, backups, or folder synchronization.

### 12.4. Separating environments and purposes

Production keys must not be reused in development. Keys that generate recovery tokens must not double as webhook secrets or encryption keys for another purpose.

A copy of the production database in a test environment must be handled under data-governance policy; never grant production keys just so old data and tokens continue working there.

In multi-tenant setups, key retrieval must be bound to the server-determined tenant. Never allow clients to select arbitrary secret-store paths or another tenant's credentials.

## 13. Logging, Actuator, and diagnostic tools

### 13.1. Logging actions and necessary metadata

Example operational event containing only hypothetical metadata:

```json
{
  "eventType": "RECOVERY_SECRET_BUNDLE_LOADED",
  "workloadRef": "recovery-issuer-demo",
  "environment": "staging",
  "bundleVersion": "bundle-demo-18",
  "activeKeyId": "rk-demo-b",
  "outcome": "VALIDATED",
  "reloadMode": "STARTUP"
}
```

Do not include provider API keys, raw HMAC keys, reset links, OTPs, or user tokens. Nor is there any need to log the “last four characters” of a secret to prove a successful read.

Distinguish events such as:

```text
VERSION_PUBLISHED
VERSION_DISTRIBUTED
BUNDLE_VALIDATED
CLIENT_ACTIVATED
OLD_CREDENTIAL_REVOKED
POST_CHANGE_CHECK_PASSED
```

These are illustrative state names. A `VERSION_PUBLISHED` event cannot substitute for proof that clients have switched or that upstream has rejected the old credential.

### 13.2. Protecting diagnostic endpoints

Spring Boot provides sanitization for data from `env`, `configprops`, and certain other endpoints; `show-values` settings affect value visibility. Manage both exposure and authorization rather than relying solely on properties having “secret” in their names. [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)

Exposing only health in the example is part of limiting the attack surface. Admin paths, JMX, heap dumps, attach tools, and centralized logs must be assessed separately.

A custom health indicator should not return secret details or exceptions containing credentials. Public health usually only needs to convey essential status; detailed version info can live on protected internal channels.

### 13.3. Do not log requests/responses indiscriminately

Recovery URLs may contain bearer tokens. Provider credentials often reside in headers or payloads. HTTP client debug logging, reverse proxies, tracing, and support tools may all see data before an application logger masks it.

Redaction designs must cover every real observation point. OWASP recommends excluding or protecting sensitive data in logs, including tokens and credentials. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

If sensitive artifacts must be retained for investigation, use an access-controlled evidence vault with a dedicated retention schedule. Never dump them into general logs assuming all readers share the same clearance.

### 13.4. Observing without exposing secrets

You can measure:

- Successful/failed bundle loads by failure type.
- Instance counts running each permitted version.
- Time from version publication to consumer convergence.
- Provider authentication errors and rejected key ID errors.
- Credential/lease age and remaining lifetime.
- Attempts to use revoked keys or retired policies.
- Rate of legitimate recoveries disrupted during rollout.

Do not use raw tokens, account IDs, or secret values as metric labels. Version metadata needs managed cardinality so rotations do not cause unbounded monitoring-data growth.

## 14. When injection or the secret store fails

| Failure | Behavior aligned with secure design |
|---|---|
| Mandatory secret missing at startup | Refuse work depending on that secret; log error without values |
| Malformed bundle or missing active key | Do not activate that snapshot |
| Secret store temporarily unreachable | Apply defined cache/lease policy; do not extend indefinitely |
| Credential rejected upstream | Mark capability degraded, bounded retry where appropriate |
| Token key ID not permitted | Reject per contract, do not try out-of-scope secrets |
| Reload failed | Keep old snapshot only if still permitted for use |
| Key revoked due to compromise | Cease acceptance/usage per emergency policy |
| Some replicas lack new version | Keep rollout incomplete and remediate those replicas |
| Provider TLS failure or untrusted endpoint | Never disable TLS verification to make requests succeed |

### 14.1. Never create bypasses when secrets are lost

Do not swap MAC-protected tokens for unverified tokens, skip MFA verification, or let support agents remove authenticators simply because the secret store is down.

A valid fallback must be designed in advance with verified evidence and appropriate authorization. It does not appear spontaneously just because a primary dependency is unavailable.

If notification delivery is paused, queues must have capacity limits and expiration policies. Upon recovery, do not flood users with expired links or notifications for superseded cases.

### 14.2. Time-bounded caching and access control

Caching reduces latency and direct dependency on the secret store, but extends how long secret material lives inside a process. Define usage lifetimes, refresh conditions, and how revocations are received.

Do not reuse a credential past its lease simply because a refresh call failed. A secret still sitting on the heap does not mean the backend or policy still allows its use.

Calling the secret store on every request is unnecessary if it does not fit the architecture; what matters is that guarantees around versioning, expiration, and revocation are defined and enforced.

### 14.3. Compromise blast radius depends on token design

Exposing a signing key for self-contained tokens can allow forging assertions accepted by verifiers if no other controls exist. For opaque tokens whose digest is stored in server records, knowing the HMAC key alone may not suffice to forge a token matching an existing record.

Evaluate randomness, database write access, record-creation privileges, token format, and consumption rules together. Do not draw identical conclusions for every system based solely on the label “HMAC key”.

Even so, an exposed key must always be handled according to its actual function. Never ignore an incident simply because no account takeover has been observed yet.

## 15. Pre- and post-deployment verification

### 15.1. Preflight without printing secrets to the screen

Before taking traffic, verify via metadata and test results:

1. Correct workload, namespace, environment, and tenant scope.
2. Correct reference/version and required keys.
3. Correct read permissions or cryptographic operation permissions.
4. Correct containers receiving secrets and filesystem permissions.
5. No unintended configuration overrides.
6. No weak production defaults or profile fallbacks.
7. Defined reload/rollout plan and compatible rollback path.
8. Observability points do not expose secrets.

Never run commands that dump entire Secrets, env blocks, or mounted directory contents as routine verification evidence. You can inspect existence, permissions, versions, and validation outcomes without printing values.

### 15.2. Scenario matrix

| Scenario | Result to prove |
|---|---|
| Mandatory file missing | Startup or capability is properly blocked |
| One key malformed | Bundle is not partially loaded |
| Non-root pod | Reads required files cleanly without switching to root as a quick fix |
| Other container in pod | Does not automatically receive unnecessary secret mounts |
| Old env overrides new file | Detected before or during rollout, never misreports version |
| Rotation A to B | Eligible tokens from each phase verify properly |
| Old issuer still running | Does not finalize retirement of A while A can still be issued |
| Reused event/token | Rejected on second attempt when policy requires single-use |
| Mid-bundle reload failure | Active snapshot is never torn/mixed |
| Key A revoked | Rollbacks or caches do not make it valid again |
| Provider credential A replaced | Real client uses B and A is rejected upstream |
| Secret store outage | Follows cache/lease policy, never bypasses |
| Diagnostic logs and dumps | Values do not leak in permitted collection paths |
| Cross-tenant/cross-environment | Secrets cannot be used outside their scope |
| Restore or restart | Revoked tokens/privileges do not come back to life |

Use dedicated test material for checks. For log-leakage checks, report presence/absence and protected locations without printing the detected secret itself into the report.

### 15.3. Recovery smoke test

A controlled smoke test can cover:

```text
create test recovery case
    -> issue token under expected version
    -> deliver via approved test channel
    -> verify token and context
    -> consume once
    -> confirm replay is rejected
    -> check session impact per policy
```

Do not test only “whether the application boots”. Syntactically valid injection can still point to the wrong environment, use the wrong sender, or break all pending tokens on another verifier.

## 16. Brief runbook when secret exposure is detected

Runbooks must map to your organization's tools and authorized personnel. An operational framework:

1. Identify the credential/key/version, environment, and capabilities granted.
2. Record the detection source, time, and confirmed/suspected scope.
3. Preserve evidence in an appropriate vault; stop further propagation of the value.
4. Halt ongoing leakage sources, such as active logs or published artifacts.
5. Decide cessation scope and revoke at the authority accepting the privilege.
6. Issue/distribute new material over a still-trusted channel.
7. Verify workloads have actually switched and old privileges are neutralized.
8. Assess potentially impacted tokens, cases, sessions, and data.
9. Test legitimate recovery flows and verify unauthorized paths fail.
10. Assign root-cause remediation, monitor for recurrence, and notify per procedure.

If workload identity or the secret-provisioning pipeline itself was compromised, rotating the secret value alone may be insufficient: an attacker could fetch the new version using the same old privilege.

Do not wipe logs or rewrite broad history to erase traces before evaluating evidence and authorization. Sensitive copies must be purged following procedure while preserving necessary investigative records.

Never declare “safe” solely because a deployment rollout finished. Evidence is required at the point where credentials or tokens are accepted, along with the state of relevant consumers.

## 17. Design exercise

A recovery service runs four replicas. The SMS API key is injected via env; the HMAC key is loaded from a file into a bean at startup. Operations updates both in the secret store and sees the dashboard report new versions, yet:

- Two replicas are still sending with the old API key.
- One verifier cannot read tokens issued by the new replicas.
- Someone proposes printing the full env to debug.
- Old tokens still have 10 minutes of lifetime remaining.
- An old API key appears in a CI artifact.

Answer the following:

1. Why is updating the secret store insufficient proof that runtime has changed?
2. Which version states need to be distinguished?
3. How should the keyring rollout order change?
4. When may the old HMAC key be retired if there is no compromise?
5. What action is required at the provider for the exposed API key?
6. Which metadata should be used for debugging to avoid printing secrets?
7. Which security decisions must a code rollback preserve?

Suggested solution:

- Verify the delivery path and loading mechanism for each secret type; old container env vars and startup beans may still retain earlier values.
- Separate version published, version mounted, version validated, and version actively used by clients.
- Distribute verification capability for the new key to all verifiers before switching issuers.
- Base retirement on the latest possible old issuance and accepted time limits, not just rollout start time.
- Revoke the API key at the provider and verify old privileges are rejected; remediate the artifact and leak source.
- Use version/reference, load status, and redacted error codes in protected channels.
- Preserve revocation state and compatible keyrings/formats; never revive retired credentials.

A sound design must explain **who receives secrets**, **what the application is actually using**, and **where old privileges have ceased to be valid**.

## 18. References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): config trees, binding, and configuration sources.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure and sanitization for management endpoints.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secrets, volume updates, and related limitations.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): secret access control and distribution.
- [Kubernetes — Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/): supplying secrets to containers.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identity and token projection.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): credentials during image builds.
- [AWS KMS — HMAC keys](https://docs.aws.amazon.com/kms/latest/developerguide/hmac.html): using HMAC keys via KMS.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle and management.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): protecting sensitive data in logs.

Keyrings, token schemas, event names, and transition flows in this lesson are illustrative designs. When applying them, connect them to your actual recovery policies, workload permissions, upstream providers, and session/token acceptance mechanisms.

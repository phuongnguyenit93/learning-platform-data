# SSH Signing and Endpoint Contract Requests

In the **Extended Engines** chapter, HashiCorp Vault does more than store KV secrets, issue PKI certificates, or perform Transit encryption. The **SSH secrets engine** can act as an *SSH Certificate Authority (SSH CA)*: it receives a user's or host's public key, checks role constraints, and issues **short-lived SSH certificates** for OpenSSH authentication.

When programming in Java with **Spring Vault**, the key is understanding the **endpoint contract**: path, HTTP method, required fields, token permissions, role constraints, response shape, and expected errors. A successful `VaultTemplate.write(...)` call **does not guarantee** that the SSH server will permit login; OpenSSH also verifies the trusted CA, principal, certificate validity window, and local policies.

This lesson uses an automated deployment service running with a workload identity that is authorized to ask Vault to sign a public key for the `deploy` account on an internal server. Creating the SSH CA and roles is an administrative responsibility; the Spring application only issues signing requests according to the published contract.

## 1. What Problem Does SSH Certificate Signing Solve?

In traditional setups, every SSH server keeps a list of authorized public keys in `authorized_keys`. As the number of servers, engineers, and workloads grows, distributing, removing, and rotating individual keys becomes complex.

With the SSH CA model:

1. A user or workload generates an SSH key pair and **keeps the private key on its side**.
2. The Vault SSH engine signs the **public key** according to a role and produces a short-lived SSH *user certificate*.
3. The `sshd` server is configured to trust the **SSH CA public key** managed by Vault.
4. The user presents both the private key (to prove key ownership) and the corresponding SSH certificate; `sshd` verifies the CA signature, principal, validity window, and other restrictions.

~~~mermaid
sequenceDiagram
    participant W as Java workload
    participant V as Vault SSH signer
    participant S as sshd
    W->>W: Keep private key, read public key
    W->>V: POST /ssh-client-signer/sign/deploy-user
    Note over W,V: Authenticate workload and check Vault policy/role
    V-->>W: data.signed_key, data.serial_number
    W->>W: Store short-lived SSH certificate
    W->>S: SSH handshake: public cert + proof of private key
    S->>S: Verify trusted CA, principal, time, options
    S-->>W: Accept or reject login
~~~

An SSH CA is **not** an X.509 CA from the PKI engine. Certificates such as `ssh-ed25519-cert-v01@openssh.com` or `ssh-rsa-cert-v01@openssh.com` are OpenSSH certificate formats; they are **not** PEM certificates for HTTPS/mTLS. Similarly, SSH signing is **different** from the Transit sign operation used for signing application data.

| Mechanism | Data and Endpoint | Purpose |
| --- | --- | --- |
| **SSH signer** | SSH public key → `ssh-client-signer/sign/<role>` | Issues SSH certificates to authenticate users/hosts in OpenSSH |
| **Vault PKI** | CSR or key issuance request → `pki/sign/<role>`, `pki/issue/<role>` | Issues X.509 certificates for TLS/mTLS |
| **Vault Transit** | Byte payload or digest → `transit/sign/<key>` | Signs application data; the result does not become an SSH certificate |
| **SSH OTP** | SSH engine `creds/<role>` and `verify` | SSH one-time password mechanism, distinct from CA signing |

This document focuses on **SSH CA signing**. SSH OTP approaches have different server setups and API contracts.

## 2. Responsibilities Across Vault, Workload, and OpenSSH

| Component | Owns | Must Verify |
| --- | --- | --- |
| Vault Admin | SSH engine mount, SSH CA signing key, roles, and policies | CA key is protected; roles only sign for authorized identities |
| Java Workload | Public key, sign request, Vault token from workload authentication | Exact mount/role, TTL, principal, response payload |
| Private Key Owner | Secret SSH key stored on device, agent, or an appropriate secret store | Private key never appears in `sign` requests, logs, or source code |
| SSH Server | `TrustedUserCAKeys`, accounts, and `sshd` rules | CA signature, validity window, principal, revocation policy, and local authorization |
| Operations System | Certificate renewal schedule, login tests, alerts | Certificates do not expire before jobs finish; auth failures are classified |

The system places the CA public key on SSH servers to verify signatures. Anyone holding the CA public key **cannot** sign certificates themselves; the SSH CA private key must remain protected inside Vault or a Vault-managed key system.

### User Certificates vs. Host Certificates

- **User certificate** (`cert_type=user`): proves the logging-in user/workload was signed by the CA; servers typically use `TrustedUserCAKeys` to trust the CA. `valid_principals` specifies the account names or identities allowed by the cert.
- **Host certificate** (`cert_type=host`): proves the identity of the SSH server; clients use `@cert-authority` in `known_hosts` to trust the host CA. This requires a role permitting host certificates and restricting hostnames.

Use **separate CAs/roles for user signing and host signing** to limit blast radius if one permission set is misconfigured.

## 3. API Contract of the SSH Sign Endpoint

Example: the SSH engine is mounted at `ssh-client-signer/`; role `deploy-user`; target SSH account `deploy`. Even though the mount name includes "client", Vault routes requests by the actual mount name and does not automatically prepend `ssh/`.

| Component | Value | Meaning |
| --- | --- | --- |
| HTTP method | `POST` | Submits a certificate issuance request; produces a new artifact |
| Vault API path | `/v1/ssh-client-signer/sign/deploy-user` | `sign` + role name, not the public key name |
| Spring Vault path | `ssh-client-signer/sign/deploy-user` | Relative path for `VaultOperations.write`; do not prepend `/v1/` |
| Authentication | Valid Vault token | Obtained via workload auth with an appropriate policy |
| Request Content-Type | `application/json` | JSON body where `public_key` is an OpenSSH public key string |
| Response | `data.signed_key`, `data.serial_number` | Signed SSH certificate and serial for tracking/auditing |

### Request Parameters

| Field | Required? | Example | Role / Condition |
| --- | --- | --- | --- |
| `public_key` | **Yes** | `ssh-ed25519 AAAAC3... deploy-lab` | OpenSSH public key to sign; never send the private key |
| `valid_principals` | Yes if role lacks a suitable default principal | `deploy` | SSH identity permitted by the certificate; constrained by the role |
| `ttl` | No | `15m` | Requested lifetime, capped by role/mount limits |
| `cert_type` | No | `user` or `host` | Defaults to `user`; role must allow the requested type |
| `key_id` | No | `deploy-job-20261125` | Used for identification/audit; role may disallow caller-supplied values |
| `extensions` | No | `{"permit-pty": ""}` | Permitted SSH cert capabilities; controlled by the role |
| `critical_options` | No | config-dependent | Mandatory restrictions enforced by SSH client/server |

A minimal request might look like:

~~~json
{
  "public_key": "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAA... deploy-lab",
  "valid_principals": "deploy",
  "cert_type": "user",
  "ttl": "15m"
}
~~~

This only illustrates the public key format; a string containing `...` **is not a valid key for real calls**. The client must pass a full real public key read from the workload's key pair.

Typical success response:

~~~json
{
  "data": {
    "serial_number": "9e00cabc0b4a1a12",
    "signed_key": "ssh-ed25519-cert-v01@openssh.com AAAA... deploy-lab"
  },
  "renewable": false
}
~~~

Additional fields such as `request_id`, `lease_id`, `lease_duration`, and other metadata depend on version/routing; **do not tightly couple application logic to the mock response above**. The essential part is verifying `data.signed_key` is non-empty and confirming the SSH certificate contents are accepted by OpenSSH. Vault signs and returns the certificate, **but does not store issued certs for later retrieval by serial**; save/deploy the response while still needed.

**Constraints to cross-check before sending requests:**

1. **Role** `deploy-user` exists under the right mount, with `key_type=ca` and `allow_user_certificates=true`.
2. Desired **principal** is permitted by the role, e.g., `allowed_users=deploy`; a role default may also supply the principal without a request parameter.
3. **TTL** does not exceed `max_ttl`; do not accept a cert whose lifetime is too short for the deployment job.
4. **Public key** uses a key type and length permitted by Vault; the caller holds the matching private key.
5. **SSH server** trusts the exact SSH CA and has the account/authorized principals configured as designed.
6. **Vault policy** allows the sign endpoint; permission to call `/config/ca` or `/roles` must not follow from signing permission.

Never take `valid_principals`, `cert_type`, `extensions`, or `critical_options` directly from untrusted user parameters and forward them verbatim to the sign API. The workload must bind its authenticated identity to approved roles and limits.

## 4. Setting Up the SSH CA and Role for the Practice Environment

The commands below are run by a Vault administrator; this is **not** a runtime task of the Spring Vault application.

~~~bash
# Enable the engine at the chosen mount (one-time setup).
vault secrets enable -path=ssh-client-signer ssh

# Generate the SSH CA signing key in Vault and expose the CA public key.
vault write ssh-client-signer/config/ca generate_signing_key=true

# Read the CA public key for distribution through a trusted admin channel.
vault read -format=raw ssh-client-signer/public_key
~~~

A role restricting SSH user certificates to the `deploy` account. In this example, only PTY is allowed when interactive access is needed; agent forwarding and port forwarding are not enabled by default:

~~~bash
vault write ssh-client-signer/roles/deploy-user - <<'JSON'
{
  "key_type": "ca",
  "allow_user_certificates": true,
  "allow_host_certificates": false,
  "allowed_users": "deploy",
  "default_user": "deploy",
  "ttl": "15m",
  "max_ttl": "1h",
  "default_extensions": {
    "permit-pty": ""
  },
  "allowed_extensions": "permit-pty",
  "allow_empty_principals": false,
  "allow_user_key_ids": false
}
JSON
~~~

Role restrictions must be reviewed against the real access model; roles with `allowed_users="*"`, `allow_empty_principals=true`, or arbitrary extensions increase risk. The Vault role controls what the CA **is allowed to sign**, while the target server validates certificates and enforces permissions at the OpenSSH/OS layer.

To make a Linux server trust the SSH CA user key, an administrator must distribute the **CA public key** to an appropriate read-only file, for example:

~~~text
# /etc/ssh/sshd_config
TrustedUserCAKeys /etc/ssh/trusted-user-ca-keys.pub
~~~

For user certificates, OpenSSH typically matches the principal against the login account; more complex setups may use `AuthorizedPrincipalsFile` or `AuthorizedPrincipalsCommand` to constrain identities. After configuring, the administrator must run `sshd -t` to validate syntax and reload/restart `sshd` per OS procedures while keeping a backup admin channel to avoid locking themselves out.

**SSH CA trust must be distributed before applications attempt to log in.** Configuring only the Vault signer without configuring `sshd` causes certificates to be issued but rejected by the server.

### Workload Vault Permissions

Example policy scoped to a single signing endpoint:

~~~hcl
path "ssh-client-signer/sign/deploy-user" {
  capabilities = ["create", "update"]
}
~~~

This is a path-scoped policy. For `POST` endpoints, Vault versions generally require the `update` capability; the SSH HTTP API docs also reference `create` and `update` for signing. Therefore, the example includes both capabilities **on the exact assigned path**, without granting mount, CA, or role administration permissions. In production environments, test policies against your running Vault version to confirm the minimal required capability set.

Never place Vault tokens in application YAML configs or Git. Workload auth (such as Kubernetes auth/AppRole) and Spring Vault session management must ensure the caller holds a valid token, handles token expiration per the chosen model, and logs auth failures safely.

## 5. Practicing SSH Signing with the Vault CLI

On the client machine (e.g., an automation runner), generate a dedicated SSH key pair if one does not already exist. Do not overwrite an existing key file with `ssh-keygen`.

~~~bash
# Generate test keys; ssh-keygen may interactively prompt for a passphrase.
ssh-keygen -t ed25519 -f "$HOME/.ssh/id_ed25519_deploy" -C "deploy-lab"

# Send the PUBLIC KEY and receive an SSH CERTIFICATE (not a private key).
vault write -field=signed_key ssh-client-signer/sign/deploy-user \
  public_key=@"$HOME/.ssh/id_ed25519_deploy.pub" \
  valid_principals=deploy \
  cert_type=user \
  ttl=15m \
  > "$HOME/.ssh/id_ed25519_deploy-cert.pub"

# Inspect certificate type, principal, signing CA, validity, and extensions.
ssh-keygen -Lf "$HOME/.ssh/id_ed25519_deploy-cert.pub"

# Test only against a host configured with TrustedUserCAKeys for this signer.
ssh -i "$HOME/.ssh/id_ed25519_deploy" \
  -o CertificateFile="$HOME/.ssh/id_ed25519_deploy-cert.pub" \
  deploy@server.example.internal
~~~

The `-cert.pub` suffix helps OpenSSH automatically recognize the certificate paired with the private key; here `CertificateFile` is explicitly specified to avoid relying on auto-discovery. The SSH certificate is public data, whereas the private key file `id_ed25519_deploy` must be strictly protected; passphrase and SSH agent handling must follow workload policy.

If running purely non-interactive automation tasks, evaluate whether granting `permit-pty` is genuinely necessary. Never enable agent forwarding, X11 forwarding, or port forwarding if deployment tasks do not use them.

### Troubleshooting SSH Failures

A Vault 200 response containing `data.signed_key` **does not guarantee** login success. If `ssh` returns `Permission denied (publickey)`:

- Inspect `ssh-keygen -Lf` output to verify validity, principal `deploy`, CA, and extensions.
- Confirm the private key actually used matches the public key sent to Vault for signing.
- Check `TrustedUserCAKeys` and `sshd` configuration on the **target server**, without confusing it with the SSH host certificate CA.
- Check the `deploy` account, `AuthorizedPrincipalsFile` rules, and `sshd` logs at the time of rejection.
- Use `ssh -vvv` to trace identity/certificate selection; restrict sharing logs that reveal internal configuration details.

If the client reports `REMOTE HOST IDENTIFICATION HAS CHANGED` or a host key verification error, that concerns **SSH server verification**, not a broken user signing role. Check the CA/host key/`known_hosts` on the client side; never disable `StrictHostKeyChecking` just to force the connection through.

## 6. Java + Spring Vault: Calling According to the Endpoint Contract

Spring Vault provides `VaultTemplate`/`VaultOperations` for Vault APIs; in common Spring Vault versions, there is no domain-specific `opsForSsh()` API like `opsForPki()`. Instead, we use `VaultOperations.write(path, request)` to send JSON to the SSH engine endpoint.

The example uses Java 17+ and Spring. Assume the `VaultOperations` bean is configured with the **exact Vault server, TLS, and workload authentication**; `publicKeyOpenSsh` is a real string read from a public key file or obtained from a key management component:

~~~java
import java.util.Map;
import java.util.Objects;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class SshCertificateSigningService {

    // Only the role/mount granted by admins to this workload.
    private static final String SIGN_PATH =
            "ssh-client-signer/sign/deploy-user";

    private final VaultOperations vault;

    public SshCertificateSigningService(VaultOperations vault) {
        this.vault = vault;
    }

    public SignedSshCertificate signDeployUser(String publicKeyOpenSsh) {
        Objects.requireNonNull(publicKeyOpenSsh, "publicKeyOpenSsh");
        if (publicKeyOpenSsh.isBlank()) {
            throw new IllegalArgumentException("SSH public key cannot be blank");
        }

        // Vault server enforces role and policy limits:
        // callers must not be allowed to escalate valid_principals/ttl arbitrarily.
        Map<String, Object> request = Map.of(
                "public_key", publicKeyOpenSsh,
                "valid_principals", "deploy",
                "cert_type", "user",
                "ttl", "15m");

        // VaultTemplate handles the /v1/ API prefix, endpoint, and token automatically.
        VaultResponse response = vault.write(SIGN_PATH, request);
        Map<String, Object> data =
                response == null ? null : response.getData();
        if (data == null) {
            throw new IllegalStateException("Vault SSH sign response missing data");
        }

        Object signed = data.get("signed_key");
        if (!(signed instanceof String cert) || cert.isBlank()) {
            throw new IllegalStateException(
                    "Vault SSH sign response missing data.signed_key");
        }

        Object serial = data.get("serial_number");
        String serialNumber = serial == null ? "" : serial.toString();

        return new SignedSshCertificate(cert, serialNumber);
    }

    public record SignedSshCertificate(
            String signedKey, String serialNumber) {
    }
}
~~~

Notes on the example:

- **Do not** prepend `/v1/` to `SIGN_PATH`: `VaultTemplate` handles the API prefix and configured endpoint.
- **Do not** manually insert `X-Vault-Token` into JSON or log tokens; Spring Vault uses the session/token from its auth mechanism.
- The request includes only the public key, principal, cert type, and TTL **fixed by the domain contract**; the Vault role enforces them again.
- `VaultResponse.getData()` contains `signed_key` (the OpenSSH certificate string) and `serial_number`; do not force it into an X.509 `CertificateBundle`.
- If `vault.write(...)` throws an exception due to Vault/TLS/permission failures, **do not** mask the error as an "invalid cert" or silently fall back to an expired certificate.
- The response should flow only to the component executing SSH; if stored in a secret store, attach TTL/expiration and cleanup. Never include the private key in logs or requests.

After receiving the response, the orchestrating component writes `signedKey` to a properly permissioned certificate file and pairs it with the existing **corresponding private key**. Turning the string into an OpenSSH-usable file, verifying fingerprints/principals, invoking SSH, and handling fallback deployment are operational responsibilities—`VaultTemplate.write` does not perform the SSH login itself.

### Classifying Errors by Layer

| Layer | Error | Interpretation and Handling |
| --- | --- | --- |
| Java client | Blank or malformed public key string | Validate input before calling; do not retry bad input |
| Vault auth/ACL | HTTP 403 | Token/workload auth or policy lacks permission; verify exact `ssh-client-signer/sign/deploy-user` |
| Vault request/role | HTTP 400 | Public key, principal, cert type, TTL, critical options, or extensions violate role constraints |
| Vault path | HTTP 404 | Wrong mount or nonexistent role; check against contract path |
| Vault availability | Timeout, 429, 5xx | Bounded retries with backoff/jitter; alert and do not write empty cert files |
| OpenSSH server | `Permission denied (publickey)` | CA trust, principal, validity period, matching private key, or SSH server policy |
| OpenSSH client | Host key/certificate verification error | Check host CA, `known_hosts`, and hostname; never bypass host verification |

With signing endpoints, every call can generate **a new certificate with a new serial**. Retrying after a timeout is therefore not guaranteed idempotent: the first request may have completed signing while the response was lost. Cap retries, record correlation/request IDs when available, and do not treat two certs for the same public key as two independent identities.

## 7. Why Role Contracts Matter More Than Input JSON

The HTTP API lets callers propose `ttl`, `valid_principals`, `extensions`, or `key_id`, but the Vault role must serve as the final authority. Consider several risky configurations:

| Design | Risk | How to Constrain |
| --- | --- | --- |
| Role sets `allowed_users=*` | A compromised workload could request privileged principals | Create dedicated roles per account/task group and attach matching Vault policies |
| `allow_empty_principals=true` | Cert does not specify the identity being authenticated | Keep `false`; require explicit principals |
| Caller sets arbitrary `key_id` | Audits struggle to tie certificates to real workloads | Let Vault assign the token display name or use a controlled `key_id_format` |
| Caller chooses any `extensions` | Could enable port/agent/X11 forwarding unnecessarily | Use `default_extensions` and restrict `allowed_extensions` |
| Overly long TTL | Lost certificates are hard to revoke effectively | Short TTLs, re-issue per session/run, verify actual `valid_before` |
| User CA trusted across too many hosts | Abuse of one role impacts a wide blast radius | Separate CAs/trust domains; apply least-privilege principals and OS permissions |

An SSH cert embeds its own validity timestamps (e.g., `valid_after`/`valid_before`) and CA signature. Do not treat **Vault token** or **Vault lease** renewal as a way to extend an already-issued SSH certificate; when a fresh validity window is needed, request a new certificate. Revocation outside short lifetimes depends on OpenSSH mechanisms (such as KRLs or rotating the CA/trust); never assume revoking a Vault token immediately causes SSH servers to reject an already-signed cert.

In production, define a clear lifecycle:

1. Determine how long the job actually needs SSH connectivity.
2. Issue the certificate right before use with an adequate safety margin.
3. Verify the cert is signed for the right principal/role and still valid both at start and on reconnect.
4. Do not share private keys/certs broadly across workloads with different identities or privileges.
5. Remove/clean up cert files from the workspace after the job finishes; if private key exposure is suspected, trigger incident response and isolate identities.

## 8. Integration Testing and Monitoring

A test lab needs a Vault test instance with the SSH engine mounted, test roles/policies, an OpenSSH server configured to trust the test CA, and a test key pair. Separate the CA admin account from the signing-only workload.

| Case | Action | Expected Outcome |
| --- | --- | --- |
| Successful sign | Send valid public key, principal `deploy`, TTL 15m | Response includes `data.signed_key` and serial; readable via `ssh-keygen -Lf` |
| Unauthorized | Token only allowed to read KV calls `/sign/deploy-user` | Vault rejects with 403; no certificate issued |
| Principal exceeds role | Send `valid_principals=root` to a role allowing only `deploy` | Vault rejects/refuses to issue cert outside role bounds |
| TTL exceeds cap | Send TTL larger than `max_ttl` | Request is rejected or capped per API/version contract; verify effective validity |
| Malformed key | Send a non-OpenSSH public key string | Vault returns an error; client writes no dummy cert file |
| Missing SSH trust | Vault issues cert, but `sshd` does not trust the CA | Login rejected even though sign API succeeded |
| Principal mismatch | Signed for `deploy` but connecting as another user | Login rejected per principal/server policy |
| Different private key | Present cert signed for key A while proving key B | SSH authentication fails |
| Expired certificate | Attempt login after `valid_before` | OpenSSH rejects cert; re-issue according to policy |
| Vault unreachable | Simulate timeout/5xx during signing | App classifies errors, performs bounded retries, and logs no tokens/private keys |

For observability, track `sign` successes/failures by role, 4xx/5xx error rates, latency, output certificate validity duration, final SSH auth outcomes, and retry counts. You can correlate Vault's `request_id` with the job ID alongside the serial number for traceability without storing raw tokens or private keys.

Metric names such as `ssh_sign_request_total`, `ssh_sign_failure_total`, and `ssh_certificate_remaining_seconds` are **suggestions for Micrometer instrumentation**, not default metrics guaranteed by Spring Vault. Never log full public keys if they contain unnecessary identifying comments; log fingerprints and roles per organizational policy.

## 9. When Signing SSH Host Keys Instead of User Keys

When clients need to authenticate the SSH server itself, use SSH host certificates. Administrators can mount a separate signer at `ssh-host-signer/`, with a role allowing only host certificates and restricting domains:

~~~bash
# Run by administrator; assumes mount/CA already exist.
vault write ssh-host-signer/roles/hosts \
  key_type=ca \
  allow_host_certificates=true \
  allow_user_certificates=false \
  allowed_domains=example.internal \
  allow_subdomains=true \
  ttl=24h

# SSH host submits its PUBLIC KEY for Vault to sign a host certificate.
vault write ssh-host-signer/sign/hosts \
  cert_type=host \
  public_key=@/etc/ssh/ssh_host_ed25519_key.pub \
  valid_principals=server.example.internal
~~~

After receiving `signed_key`, the server configures `HostCertificate` paired with `HostKey`; clients trust the host SSH CA via `@cert-authority` entries in `known_hosts` for approved domains. If the hostname/SNI or principal does not match, clients will not automatically accept the server. The signing endpoint contract remains `POST /<mount>/sign/<role>`, while policy, role, `cert_type`, principals, and certificate storage differ from user signing.

## 10. Key Takeaways and Self-Check

**SSH signing is a three-party contract**: Vault enforces signing permissions by endpoint and role; Spring Vault sends exact JSON requests and handles `data.signed_key`; OpenSSH makes the final decision on whether to accept the certificate based on CA trust, principal, validity window, and server policy. SSH certificates are for OpenSSH and do not replace X.509 certificates for TLS.

Try answering:

1. Why does sending `public_key` to the Vault SSH signer not expose the private key, and why is the private key still needed at login?
2. In `VaultTemplate.write`, why do we use `ssh-client-signer/sign/deploy-user` instead of `/v1/ssh-client-signer/sign/deploy-user`?
3. Why is setting `valid_principals=deploy` in the request **not sufficient** to guarantee the server allows SSH login?
4. Vault returns `data.signed_key`, yet `ssh` reports `Permission denied`: which layers should you inspect?
5. Which permissions should be separated between the SSH CA administrator, the role manager, and the signing-only workload?
6. If a Vault token is revoked after a cert has been signed, can we conclude that the SSH cert is immediately invalidated across all servers? Why or why not?

### References

- [HashiCorp Vault — SSH secrets engine](https://developer.hashicorp.com/vault/docs/secrets/ssh)
- [HashiCorp Vault — Signed SSH certificates](https://developer.hashicorp.com/vault/docs/secrets/ssh/signed-ssh-certificates)
- [HashiCorp Vault — SSH secrets engine HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/ssh)
- [Spring Vault — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — Vault client access and error handling](https://docs.spring.io/spring-vault/reference/vault/vault-client.html)

# Limitations When the Client or Private Key Is Compromised

Sender-constrained tokens bind an access token or refresh token to a key or certificate for which the client must prove possession when using the token. This mechanism mitigates the risk of a bearer token being copied and replayed from another device. However, it does not provide absolute protection when the client itself, its running process, or the private key is compromised.

Three scenarios must be distinguished. If an attacker obtains only the token without the corresponding key, sender constraints can stop them from using the token from another environment. If an attacker extracts the private key, they can forge valid proofs or impersonate the client under the binding mechanism. If an attacker controls the running application without being able to export the key, they can still compel the application or hardware to sign proofs and send requests on their behalf. A non-exportable key does not mean an unabusable key.

Within the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, this lesson focuses on the limitations of sender-constrained tokens when a client or private key is compromised, how bindings are verified at resource servers, and how to respond to limit damage. The content applies to web, mobile, and service environments; it does not depend on Java, Spring, or Spring Security.

## What Do Sender Constraints Protect Against?

With a bearer access token, any party possessing the token can attempt to use it. If the token leaks into logs, memory, proxies, backups, or devices, an attacker can send the token from another machine until it expires or is blocked.

Sender-constrained tokens add proof regarding the sender:

- With DPoP, the client signs a proof JWT with its private key and sends it alongside the token.
- With mTLS, the client presents a certificate in the TLS handshake; the token is bound to that certificate.

The resource server must verify both the access token and the sender-constraint proof. Checking only the JWT signature while skipping binding removes the protection of this mechanism.

Sender constraints primarily reduce the value of an isolated stolen token. They do not prove the user is present, confirm user intent, or stop a compromised client from executing valid requests.

## Distinguishing Levels of Compromise

| Scenario | What the Attacker Has | How Sender Constraints Help | Remaining Risk |
|---|---|---|---|
| Copied access token only | Token without the associated private key/certificate | Can block using the token from another client if the resource server verifies binding properly | The token can still be used if the attacker simultaneously controls the legitimate client |
| Copied refresh token only | Refresh token without the bound key | Can block refreshing elsewhere if the authorization server requires matching proof/certificate | The attacker may try to compromise the client or extract the key |
| Private key extracted | Token and/or private key | Binding can no longer stop an attacker holding both the token and key | The attacker can generate proofs or authenticate TLS as the client |
| Client runtime controlled | Ability to invoke APIs, read runtime data, or request key signing | Non-exportable keys may still prevent extracting raw key material | The attacker can abuse the client as a signing oracle and send valid requests |
| Client backend compromised | Permission to run workloads, read tokens, or call key services | HSM/KMS can restrict extracting raw keys | The attacker can use workload permissions to sign or call APIs |
| Authorization server or resource server compromised | Authority to mint tokens or bypass checks | Sender constraints cannot defend a broken trust boundary | The attacker can issue tokens, skip binding, or access data directly |

The threat model must identify which layer an attacker controls. The phrase "key compromise" also needs precision: was the key copied, was signing access abused, or was the device storing the key taken over?

## When the Private Key Is Exposed

If an attacker obtains the private key used for DPoP, they can generate proofs using that key. If the private key of an mTLS certificate is stolen, the attacker can attempt to establish TLS connections with the corresponding certificate. When they also hold a valid token and the resource server is unaware the key was revoked, sender constraints no longer block token usage.

Potential consequences include:

- Replaying or generating fresh proofs for active access tokens.
- Using a key-bound refresh token to obtain new access tokens, if supported by the authorization server and the token/grant is not yet revoked.
- Impersonating the client within the permissions represented by the key or certificate.
- Maintaining access until the token, key, certificate, or grant is invalidated across all relevant components.

Removing a public key from a JWKS or swapping a certificate in one place does not necessarily block all requests immediately. Resource servers may cache metadata, JWKS, or introspection states. Processes are needed to propagate trust changes and enforce checks across every node.

## When the Client Runtime Is Compromised While the Key Is Non-Exportable

A key generated inside a Secure Enclave, TEE, StrongBox, HSM, or KMS can be configured as non-exportable. This makes extracting the raw private key difficult for an attacker. However, if an attacker controls the application process, they can:

- Hook the DPoP proof generation function or HTTP layer to alter requests before signing.
- Call OS or HSM signing APIs using the application's privileges.
- Read the access token in memory as the application prepares to send a request.
- Alter the method, URL, or payload, then ask the key to sign a proof for that request.
- Leverage active sessions and privileges to perform business actions.
- Intercept or alter displayed data so the user does not notice the request was modified.

In this scenario, hardware may still keep the raw key material secret, yet it cannot know whether a request reflects the user's true intent if the application and process are controlled. Non-exportable keys protect against key extraction; they do not protect the entire context in which the key is used.

For example, a mobile app asks hardware to sign a DPoP proof for a funds transfer request. Malware controlling the process can swap the URL or request data before calling the signing operation. The proof may be cryptographically valid, yet the request violates user intent. The resource server must enforce business permissions, and the system needs transaction confirmation bound to exact details.

## DPoP: Binding and Limitations When the Client Is Compromised

DPoP (Demonstrating Proof of Possession, RFC 9449) uses a JWT proof signed with the client's private key. The authorization server can bind the token to the public key's thumbprint; the resource server verifies that the proof and access token share the same binding.

A DPoP proof for a resource server request typically includes these claims:

| Claim/Header | Role |
|---|---|
| `typ` | Identifies proof type as `dpop+jwt` |
| `alg` | Allowed asymmetric signature algorithm |
| `jwk` | Public key used to verify the proof |
| `jti` | Unique identifier of the proof, aiding replay detection |
| `htm` | HTTP method of the request |
| `htu` | Target URI per DPoP normalization rules |
| `iat` | Proof creation timestamp |
| `ath` | Hash of the access token bound to the request at the resource server |
| `nonce` | Server-issued value if a nonce mechanism is required |

The resource server must verify the proof signature, method, URI, timestamp, token hash, nonce when applicable, and that the public key thumbprint matches the binding in the access token. Stale proofs must be rejected per replay detection policy.

If an attacker holds only the access token without the private key, they cannot create valid proofs. Yet if the attacker controls the runtime, they can call the signing function to mint fresh proofs. If the private key is extracted, the attacker can create proofs outside the app. In both cases, DPoP cannot on its own distinguish requests created by a legitimate user from requests created by an attacker controlling the client.

Nor does DPoP replace verifying issuer, audience, `exp`, scope, or resource permissions. A valid proof only proves the request was signed by the key bound to the token per DPoP rules; it does not grant business authorization on its own.

## mTLS-Bound Tokens: Binding to a Client Certificate

OAuth mTLS (RFC 8705) can bind an access token to a client certificate. The authorization server issues a token containing certificate confirmation data, typically the `cnf` claim with thumbprint `x5t#S256`. When calling the resource server, the client proves possession of the corresponding private key during the TLS handshake.

The resource server must:

1. Validate the TLS client certificate against its trust store and PKI policy.
2. Check validity period, chain, key usage, and certificate status per policy.
3. Extract the actual certificate identity used in the TLS connection.
4. Compare the certificate thumbprint against the binding in the access token.
5. Reject if the certificate mismatches or is no longer trusted.

If TLS terminates at a reverse proxy or API gateway, certificate information must be forwarded to the resource server over a trusted internal channel. The proxy must strip client-supplied headers that could spoof certificate identity and add only its own verified metadata. If the resource server trusts unprotected headers, an attacker can forge the binding.

When a certificate's private key leaks, an attacker can try using the certificate to establish connections. When the client runtime is compromised, an attacker can also instruct the TLS stack to use the valid certificate. mTLS reduces the risk of isolated token copying, but does not prevent abuse of a client permitted to use the certificate.

## Sender Constraints Are Not Synonymous with Client Authentication

Several mechanisms have similar-sounding names yet protect different points:

| Mechanism | Protects | Does Not Automatically Provide |
|---|---|---|
| `private_key_jwt` | Client proves identity to the authorization server via a signed assertion | Does not automatically bind access tokens to a key at the resource server |
| mTLS client authentication | Client authenticates at an endpoint using a certificate | Does not automatically make issued access tokens certificate-bound unless certificate-bound tokens are enabled |
| DPoP | Proof-of-possession for tokens/requests per client key | Does not prove user consent for business content |
| PKCE | Authorization code can only be exchanged with matching `code_verifier` | Does not protect tokens after issuance |
| Hardware-backed key | Reduces private key extraction risk | Does not prevent a compromised runtime from invoking signing operations |

Never treat strong client authentication at the token endpoint as evidence that the resource server checked sender constraints. The resource server must enforce token binding matching the deployed mechanism.

## Mitigations When Clients or Keys Are at Risk

No single control handles every scenario. Combine layered defenses:

### Limiting Privileges and Lifetimes

- Issue least-privilege scopes, specific audiences/resources, and per-action permissions.
- Use access token lifetimes appropriate for data sensitivity.
- Constrain refresh tokens with absolute lifetimes, idle lifetimes, rotation, and replay detection.
- Never share a single key or token across unrelated devices, environments, or workloads.
- Require re-authentication or step-up auth before high-impact operations.
- Separate data read permissions from transaction creation or configuration modification permissions.

### Protecting Keys and Clients

- Generate dedicated keys per client or device; avoid shared private keys across all installations.
- Use HSM/KMS or hardware-backed keys where suitable; restrict permissions to invoke signing operations.
- Separate DPoP keys, client assertion keys, and TLS certificate keys by purpose.
- Maintain an inventory of keys, thumbprints, certificate serials, owners, environments, and expiration dates.
- Rotate keys with controlled overlap windows; maintain emergency revocation procedures.
- Keep applications patched, control dependencies, and shrink instrumentation/hooking surfaces.
- Never write tokens, proofs, or private keys to logs, crash reports, or telemetry.

### Resource Server Controls

- Always verify access token, issuer, audience, expiration, scope, and sender binding.
- For DPoP, check fresh proof, `htm`, `htu`, `iat`, `jti`, `ath`, nonce if required, and thumbprint.
- For mTLS, verify certificate chain and thumbprint bound in the token.
- Maintain replay caches or detection for replayed proofs/tokens per profile.
- Enforce resource permissions and business state checks after validating the token.
- Use introspection, denylists, grant/session versions, or revocation events when rapid invalidation is needed.
- Never trust certificate identity headers from a proxy unless the forwarding channel is secured.

### Confirming Sensitive Transactions

Sender constraints prove key possession, not user intent. For high-value transactions, bind user confirmation to the transaction payload:

- Display recipient, amount, source account, and key details sourced from trusted backend data.
- Generate a transaction identifier or challenge bound to the exact prepared payload.
- Require independent confirmation per policy, such as step-up authentication or transaction signing.
- Backend re-verifies the confirmed payload prior to execution.
- Use idempotency to avoid duplicate transactions during client retries.

A confirmation screen constructed by a compromised client is not independent proof that the user saw the true details. Systems must design clear trust boundaries for confirmation steps.

## Detecting Signs of Client or Key Compromise

Never rely on a single signal such as root detection, certificate errors, or DPoP failures. Correlate multiple indicators:

- Repeated DPoP proof failures, thumbprint mismatches, or replayed proofs.
- A single key appearing from anomalous devices/geographies within short intervals.
- A certificate used from workloads or networks outside the client's profile.
- Refresh token rotation detecting reuse of a replaced token.
- Client generating abnormal traffic, calling endpoints outside registered behavior, or spiking authorization errors.
- Attestation or application integrity state failing configured criteria.
- Abnormal spikes in signing frequency, requests mutating methods/URLs, or high transaction rejection rates.
- Keys/certificates nearing expiry, rotated off-schedule, or anomalous key service access events.

Correlate these signals with client ID, key thumbprint/certificate serial, session/grant, and timestamps. Never write raw private keys, tokens, or DPoP proofs to logs. Store fingerprints, error codes, and metadata needed for investigation.

## Response Workflow When a Private Key Is Compromised

When evidence shows a private key was extracted or signing access was abused, treat it as a credential incident:

1. **Scope:** identify the affected client, key thumbprint or certificate serial, token family, grant, environment, and resource servers.
2. **Block key usage:** disable key registration, revoke the certificate, or place the thumbprint on a deny policy at the authorization server/resource server per system capabilities.
3. **Revoke tokens:** revoke refresh tokens, grants, and related access tokens if supported by the provider; never assume self-contained JWTs become invalid instantly.
4. **Update state:** refresh JWKS/metadata or certificate trust, and update introspection caches, denylists, and session/grant states across all nodes.
5. **Disable affected clients:** pause the client/workload or restrict scopes and endpoints until a clean environment is verified.
6. **Investigate:** review client, key service, token endpoint, resource server, and transaction logs; establish start time, access scope, and impacted data.
7. **Generate new keys:** create new private keys in a restored environment, register the new public key/certificate, and verify binding end-to-end.
8. **Reissue access:** require a new authorization flow or client registration per policy; never continue using tokens tied to the compromised key.
9. **Heightened monitoring:** watch for attempts to use the old key, old token family, or anomalous requests post-recovery.

Merely removing a key from a JWKS while resource servers cache the old key allows tokens to remain verifiable until cache expiration. For severe incidents, maintain an emergency key revocation mechanism or controlled trust cache refresh. Do not rely solely on normal TTLs when immediate blocking is needed.

## Workflow When the Client Runtime Is Compromised

If the key was not extracted yet an attacker controls the client process, assume any action the client is permitted to execute can be abused:

1. Pause or disable high-risk clients/sessions.
2. Revoke associated grants/refresh tokens where possible.
3. Block sensitive actions at the resource server, requiring re-authentication or step-up.
4. Audit requests, transactions, and accessed data during the suspected window.
5. Identify the root cause of the runtime compromise, patch the application or environment, and remove malware.
6. Create new sessions/keys only after the device or workload has been cleaned.
7. Monitor for signs the attacker still controls the client or is trying old tokens.

Runtime compromise cannot be solved merely by rotating the private key if the attacker still controls the process and can force the new key to sign. Restore client integrity or move to a trusted device/workload before issuing new credentials.

## Example: Mobile Client Using DPoP

A mobile application creates a non-exportable DPoP key inside hardware-backed protection. The authorization server issues access tokens bound to the public key's thumbprint. When calling the Payments API, the app creates a fresh proof for every request.

If an attacker merely copies the access token from leaked logs, they lack the key to build a matching proof; the Payments API rejects requests missing a proof or carrying a wrong thumbprint.

If the device is compromised and the attacker controls the process, they can instruct the app to sign proofs for attacker-crafted requests. The proofs can remain cryptographically valid. Therefore, the Payments API must also verify scope, account permissions, limits, transaction state, and transaction confirmation steps. Upon detecting compromise, the backend revokes grants/sessions and blocks the associated key/tokens.

This example shows that DPoP reduces isolated token-copying risk, yet does not replace device protection, runtime controls, or business authorization.

## Common Mistakes

- Assuming sender-constrained tokens cannot be stolen or abused.
- Equating non-exportable keys with keys that cannot be used without authorization.
- Verifying only the access token signature without checking DPoP proofs or mTLS certificate bindings.
- Assuming `private_key_jwt` automatically binds access tokens to client keys.
- Using one shared private key across all devices or environments.
- Lacking an inventory and revocation process for key thumbprints/certificate serials.
- Removing keys only at the authorization server without updating caches/trust at resource servers.
- Assuming revoking a refresh token immediately invalidates already-issued JWT access tokens.
- Trusting root/jailbreak detection or attestation as absolute proof of device safety.
- Treating a valid DPoP proof as proof that the user confirmed a transaction.
- Skipping investigation of requests and transactions executed prior to compromise detection.
- Issuing new keys/tokens while the client runtime remains under attacker control.

## Design and Response Checklist

- [ ] Clearly define the threat model: copied token, extracted key, or compromised client runtime.
- [ ] Apply sender constraints per profile and verify binding at every resource server.
- [ ] For DPoP, verify proof signature, `htm`, `htu`, `iat`, `jti`, `ath`, nonce, and thumbprint.
- [ ] For mTLS, verify certificate chain, certificate status, and token thumbprint.
- [ ] Do not confuse client authentication with sender-constrained access tokens.
- [ ] Generate dedicated keys per client/device/workload; avoid shared keys.
- [ ] Store private keys in HSM/KMS or hardware-backed storage when appropriate.
- [ ] Restrict signing call permissions and monitor key service behavior.
- [ ] Restrict scopes, audiences, access token lifetimes, and refresh token lifetimes.
- [ ] Maintain replay detection and revocation state propagation mechanisms.
- [ ] Secure TLS termination/proxies so client certificate identity cannot be spoofed.
- [ ] Bind sensitive transaction confirmations to transaction details server-side.
- [ ] Maintain emergency procedures to revoke keys, certificates, grants, refresh tokens, and sessions.
- [ ] Refresh caches/trust across all resource servers after an incident.
- [ ] Issue new keys/tokens only after the client or device is restored and verified.

## Self-Check

1. Which scenario does a sender-constrained token prevent when an attacker copies only an access token?
2. Why can a non-exportable private key still be abused?
3. How does a compromised client runtime differ from an extracted private key?
4. Through which claims must a DPoP proof bind to the request and access token?
5. How does an mTLS-bound token link to a client certificate?
6. How does `private_key_jwt` differ from a sender-constrained token in its protection goal?
7. Why does a cryptographically valid proof not prove the user intended to execute a transaction?
8. When a private key leaks, why must state be updated at both the authorization server and resource servers?
9. Why must client integrity be restored before issuing new keys?

Learners master this lesson when they can distinguish token theft, key compromise, and runtime compromise; explain the limits of DPoP/mTLS/hardware-backed keys; and design revocation and recovery workflows that stop attackers from continuing to abuse a compromised client or key.

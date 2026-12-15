# Realm Signing Keys and Token Algorithms

## 1. Signing Keys Establish Proof of Token Origin

An API receiving a JWT needs to know whether the token was genuinely issued by a trusted source and whether its contents have been modified. With asymmetric signatures, Keycloak uses a private key to sign; the API uses the corresponding public key to verify.

```mermaid
flowchart LR
    KC[Keycloak in realm] --> PRIV[Private key used for signing]
    PRIV --> JWT[Signed JWT]
    JWT --> API[API receiving token]
    PUB[Public key from trusted source] --> API
    API --> CHECK[Verify signature and required claims]
```

The public key can be distributed to verifiers. The private key must be protected from entities not authorized to issue tokens.

If the private key is compromised, an attacker can forge tokens with a valid signature. Therefore, protecting a signing key means protecting the capability to issue proof of identity and permissions, not merely protecting a configuration file.

A signature does not encrypt token contents. Anyone holding a JWT can typically read the header and payload of a signed JWT, even though they cannot modify them while keeping the signature valid.

## 2. Do Not Confuse Realm Signing Keys with Other Secrets

| Component | Purpose |
| --- | --- |
| Realm signing key | Signs tokens or messages according to realm and protocol configuration |
| TLS key | Protects HTTPS connections to the server or proxy |
| Client secret | An authentication method for a confidential client |
| Client authentication key | Can be used to prove client identity according to a supported method |
| Encryption key | Protects contents when a corresponding encryption mechanism is used |
| User password data | Serves user authentication according to password storage and verification mechanisms |

Rotating a client secret does not automatically change the realm signing key. Replacing an HTTPS certificate also does not automatically change the key that an API uses to verify JWTs.

Similarly, a client assertion used to authenticate a client at the token endpoint has a different key source and purpose from an access token signed by the realm.

A realm can also serve multiple protocols and multiple message types. Do not assume all tokens, cookies, refresh tokens, ID tokens, or SAML messages use the same key and the same algorithm under the same rules.

## 3. Key Providers, Usage, Algorithms, and Priority

Keycloak manages keys through key providers and related configurations. A provider can supply generated keys or retrieve them from a source suitable for the deployment capability.

Dimensions to distinguish:

| Dimension | Question |
| --- | --- |
| Provider/key state | Is it used in the mechanism under consideration? |
| Active signing state | Is the key selected for issuing new tokens? |
| Usage | Used for signing or another purpose such as encryption? |
| Algorithm | Which algorithm does the key serve? |
| Priority | When multiple suitable candidates exist, which key is preferred? |

In the matching key selection model, a higher priority can make a provider the chosen candidate for signing for the corresponding usage and algorithm. Do not interpret priority as cryptographic strength.

Also do not assume an entire realm has only one active signing key for all algorithms. There can be different selections by algorithm, usage, and token type configuration.

When a key no longer signs new tokens but is still needed to verify old tokens, the appropriate state and key publication capability must be maintained. Labels such as active, passive, enabled, or disabled must be understood according to the provider and version in use.

Do not just look at labels in the UI; check which `kid` new tokens actually carry and which keys JWKS actually publishes.

## 4. Signing Algorithms Are Not Key Names

A JWT header can have the form:

```json
{
  "alg": "RS256",
  "kid": "<realm-key-id>",
  "typ": "JWT"
}
```

- `alg` describes the token's signing algorithm.
- `kid` helps the verifier select the appropriate key from the trusted key set.
- `typ` does not automatically replace token type validation according to the API's profile.

Some algorithm families to understand:

| Example | General meaning | Considerations |
| --- | --- | --- |
| `RS256` | RSA signature with SHA-256 according to the corresponding standard mechanism |
| `PS256` | RSA-PSS signature with SHA-256 | Support from the provider and token-receiving libraries |
| `ES256` | ECDSA signature according to the algorithm's parameter set | Compatible key and integration support across parties |
| HMAC such as `HS256` | Uses a shared secret to generate and verify an authentication code | A party holding the verification secret also has the capability to generate equivalent proof |

The list above explains concepts and does not promise that every provider or every token type in Keycloak supports all those options.

With `RS256`, the number 256 relates to the hash function, not that the RSA key is 256 bits long. Key size and signing algorithm are related but distinct configurations.

Do not choose an algorithm solely because the token is shorter or the number in the name is larger. Consider compatibility, the organization's cryptographic standards, measured performance, and support across all verifiers.

Do not accept unsigned tokens in a contract that requires signatures. Nor should you enable all algorithms on an API just so any token can be validated.

## 5. Default Algorithms and Per-Client Overrides Must Be Checked Together

A realm can have a default algorithm configuration, while some token types or clients have override options according to supported capabilities.

Therefore, changing the default does not automatically prove all new tokens have switched to the new algorithm. Important clients and each token type consumed by recipients must be checked.

Examples to distinguish:

```text
Access token for invoice-api
ID token for portal-web
Signed UserInfo response if configured
Other protocol messages with separate configuration
```

Discovery information also has a scope. A field listing ID token signing algorithms is not automatically a complete contract for the access token algorithm of every client.

After a change, obtain new tokens through actual flows and inspect the header along with verification behavior. Do not look at a single value in the Admin Console and conclude the entire system is uniform.

## 6. JWKS: Publishes Verification Keys, Not Arbitrary Trust

A realm's OIDC metadata provides `jwks_uri`. Common structure example:

```text
Issuer:
https://sso.example.com/realms/company

Discovery:
https://sso.example.com/realms/company/.well-known/openid-configuration

Typical JWKS:
https://sso.example.com/realms/company/protocol/openid-connect/certs
```

External addresses can differ depending on hostname and proxy. Recipients must start from the configured trusted issuer.

A public RSA JWK can have the simplified form:

```json
{
  "kty": "RSA",
  "use": "sig",
  "kid": "<realm-key-id>",
  "alg": "RS256",
  "n": "<public-modulus>",
  "e": "AQAB"
}
```

This is an illustrative structure only. A public JWKS must not contain private key parameters. HMAC secrets must also not be turned into public data for APIs to fetch arbitrarily.

`kid` is a key selection identifier, not a secret, and does not automatically make a key trusted. A key from another server with the same `kid` does not become a key of this realm.

An API should not trust an arbitrary key URL declared by a token in its header. Keys must be resolved from a configured source and verified using an appropriate library.

## 7. The Right Key Is Not Enough: Issuer, Audience, and Time Are Still Needed

After signature verification, the API must still check:

- Accepted issuer.
- Audience matching the API.
- Expiration and time claims per the contract.
- Correct access token profile.
- Roles, scopes, or permissions needed for the operation.

Do not use `kid` or a valid signature to skip issuer checking. In multi-realm systems, key caches must preserve issuer context, not key solely by `kid` system-wide.

Similarly, a token signed by the realm for the profile API is not automatically valid at the payment API.

If the API restricts algorithms, the allowlist is the API's configuration. The `alg` header supplied by the token is accepted only when it matches the allowlist and key type; it does not have authority to choose arbitrary verification methods.

## 8. Protecting Where Private Keys Are Stored

Private keys can be stored or referenced depending on the provider and deployment configuration. It is necessary to determine where the actual key material resides and who has access.

Areas that must be reviewed include:

| Area | Risk |
| --- | --- |
| Database and related configuration | May contain sensitive data or references depending on the provider |
| Files or volumes | Read, copy, backup, and node distribution permissions |
| External key store or service if used | Access permissions, availability, and audit |
| Backups and exports | May restore signing capability or expose sensitive configuration |
| Administration tools | Anyone with permission to change providers can change the token issuance source |

Do not assume private keys in every provider are always encrypted the same way. Check the storage mechanism, protection at rest, protection-key management, and actual process permissions.

An HSM, KMS, or secret store is useful only when the provider and deployment process actually support the required model. Do not assume an external integration is available out of the box or eliminates all operational risk.

Do not write private keys into logs, test files, support tickets, or source code. Backup access permissions must also be commensurate with the sensitivity of the key data.

## 9. The Cluster Must Observe a Consistent Key State

In a multi-node environment, instances must use configurations and key sources consistent with the same realm.

An error can occur when one node signs with a key that other nodes or verifiers cannot retrieve from the expected published source. The result is requests failing only for certain tokens or certain routes.

Items to verify:

```text
Do new tokens across nodes use the expected kid values?
Does JWKS at the public address publish all required keys?
Are external key files or references consistent?
Have caches picked up the change within the expected time window?
```

Do not generate an independent set of keys on each container and treat them as the same realm state if the design does not support that approach.

When recovering or replacing nodes, ensure the key source remains appropriate. Losing access to the private key can prevent issuing new tokens; losing a needed public key can prevent parties from verifying old tokens.

## 10. Routine Rotation: Switching the Signer While Keeping an Overlap Period

A procedure may include:

1. Inventory verifiers, algorithms, and relevant token lifetimes.
2. Prepare the new key using a supported provider and storage source.
3. If the mechanism allows, publish the new verification key before switching signing.
4. Check JWKS and recipients' cache refresh capability.
5. Switch the active signing selection using the appropriate state or priority.
6. Obtain a new token and confirm the expected `kid` and `alg`.
7. Retain the old key to verify old tokens that should still be accepted.
8. Remove the old key only after defined retirement criteria are met.

An old key that does not sign new tokens but is still used for verification is a different state from being disabled or deleted. The right mechanism must be used and actual publication verified.

Do not remove the old public key immediately after the first new token is issued with the new key. Existing tokens may still be valid.

## 11. Calculating When the Overlap Ends

For planning purposes, the time to remove the old key must consider:

```text
Actual last issuance with the old key
+ maximum lifetime of related tokens/messages that must remain accepted
+ clock skew tolerance
+ appropriate operational and propagation margin
```

Purely illustrative example:

```text
10:00:00 -> last signing with K0
15 minutes -> maximum relevant lifetime per contract
30 seconds -> clock skew
2 minutes  -> chosen operational margin

Earliest planned milestone under these assumptions: 10:17:30
```

Do not use the numbers above as Keycloak defaults. Calculate from actual configuration and tokens.

If a client still overrides to use the old algorithm or key and continues issuing, the "last signing" milestone has not been reached. Also consider verifiers outside access-token APIs if they consume messages signed by that key.

JWKS caching does not extend a token's `exp`. However, removing a key from JWKS also does not guarantee every recipient immediately evicts the cached key. These two timeframes must be managed separately.

## 12. Changing Algorithms Is Harder Than Changing Keys Within the Same Algorithm

Moving from one RSA key to another RSA key with the same algorithm mainly changes key material and `kid`. Moving to a different algorithm family also requires preparing recipients.

An algorithm migration plan may require:

- Verifying all libraries and APIs support the target algorithm.
- Configuring allowlists to accept the intentional transition set.
- Preparing appropriate providers and keys.
- Handling the realm default and any client overrides.
- Testing both old and new tokens during the overlap period.
- Narrowing the configuration once retirement criteria are met.

Do not let tokens dictate an algorithm outside the transition plan. The accepted set must be an explicit configuration on the recipient.

If the same key or provider is involved in other protocols such as SAML, check metadata, certificates, and caches of those parties according to their own protocol. Do not assume a JWT/JWKS process automatically updates every SAML service provider.

## 13. Private Key Compromise Differs from Routine Rotation

If K0 is suspected compromised, an attacker can forge new tokens with K0. In that case, you cannot simply wait for legitimately issued tokens to expire and assume the risk is over.

An appropriate response plan is needed:

```text
Stop further signing with the affected key
Establish a secure signing source
Remove or invalidate trust in the compromised key according to scope
Update or invalidate caches at verifiers
Assess tokens, sessions, and permissions that may have been forged
Preserve audit records and investigate the source of the leak
```

Removing K0 from JWKS will not necessarily make an API holding K0's public key in cache stop trusting it immediately. Coordination with verifiers and testing actual blocking behavior are required.

An attacker holding the private key can set time claims in forged tokens themselves. Therefore, an incident plan must not rely solely on the expiration of tokens legitimately issued by Keycloak.

Emergency blocking may cause some legitimate tokens to be rejected as well. Availability impact must be managed as part of the response decision rather than silently keeping trust in a compromised key to avoid errors.

## 14. Key and Algorithm Verification Matrix

| Test case | Expected result |
| --- | --- |
| Token signed with current key | Recipients verify successfully per contract |
| Token with modified payload | Rejected |
| Token with algorithm outside allowlist | Rejected |
| Key from another issuer with same `kid` | Not trusted merely because the ID matches |
| New key added before signing switch | JWKS and recipients handle it as planned |
| Tokens before and after key switch | Both processed properly during overlap phase |
| A client still overriding old algorithm | Detected; overlap is not ended prematurely |
| Unknown `kid` | Bounded refresh then rejected if no matching key exists |
| Temporary JWKS failure | Uses cache only per policy; never skips signature check |
| New or recovered node | Has correct key state and signing/verification capability |
| Old key retired per plan | No unresolved legitimate dependencies remain |
| Simulated key compromise drill in lab | Recipients stop trusting old key within target time |

Use appropriate test environments and test tokens. Do not distribute production private keys to craft negative tokens or paste real tokens into public decoding websites.

## 15. Tracking and Recording Key Lifecycle

An operational registry can record:

| Information | Purpose |
| --- | --- |
| Realm, provider, usage, and algorithm | Identify scope |
| `kid` or appropriate key reference | Correlate tokens and JWKS |
| State and priority | Understand current signing selection |
| Storage source and owner | Manage access and availability |
| Activation, signing-stop, and retirement timestamps | Track rotation |
| Recipients and cache policies | Estimate propagation |
| Test results and incident plan | Demonstrate operational readiness |

Monitor spikes in unknown key, signature validation, or algorithm mismatch errors after changes. Use safely handled `kid` and issuer values for correlation; do not log raw JWTs or private material.

Realm signing keys establish cryptographic trust, while algorithms define how that trust is verified. Proper operation requires keeping key sources, issuance configuration, JWKS, and verifiers synchronized, while clearly distinguishing routine rotation from revoking trust when a key is compromised.

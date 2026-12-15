# Active, Passive, and Disabled Key States

When replacing a realm's signing key, a system typically needs to do two things at the same time: use the new key for new data and continue validating valid data signed with the old key. Deleting or disabling the old key too early can cause errors for users and integrations even though tokens have not expired.

Keycloak provides **Active**, **Passive**, and **Disabled** states to manage this transition. To operate properly, you must distinguish key state from the key currently selected for signing, and distinguish state at Keycloak from the set of keys external applications currently trust.

This article focuses on asymmetric realm keys used for signing and verification. Related concepts regarding key purpose, algorithms, and caching are included to explain behavior; this is not a guide for replacing every type of credential in a system.

## 1. What Does a Realm Signing Key Protect?

With asymmetric signatures, the signing component uses the private key, while the verifying component uses the corresponding public key. The verifier does not need to hold the private key to check the signature.

For OIDC, a familiar example is tokens signed by Keycloak. APIs or applications retrieve the public key from a trusted source to verify them. For other integrations, keys may also relate to other signatures or protocol data; the exact places of use must be identified before changing states.

A realm may have multiple keys or providers serving different algorithms and purposes. When planning, do not simply write "the realm key". Specify **which realm, which provider, which key ID, which algorithm, and for which purpose**.

Do not confuse the following items:

| Item | Meaning |
|---|---|
| Realm signing key | Creates and verifies signatures for data issued by the realm |
| Client secret | Credential authenticating a confidential client according to the client's configuration |
| User password | User credential in the corresponding authentication mechanism |
| TLS certificate or key | Protects connections at HTTPS-serving endpoints |
| Login session | Active state of the user and associated clients |

Changing the signing key state does not automatically change client secrets, passwords, or TLS certificates. Nor is it equivalent to logging out all sessions. Dependencies between them must be evaluated against actual usage flows.

## 2. Reading the Three States by Behavior

Within the scope of the signing keys under consideration, the three states can be understood as follows:

| State | Used to create new signatures | Continues serving verification at Keycloak | Common role |
|---|---|---|---|
| **Active** | Eligible for selection if matching algorithm, purpose, and provider order | Yes | Candidate for signing new data |
| **Passive** | Not selected for new signing | Yes | Retains ability to verify previously signed data |
| **Disabled** | No | Not used through enabled key selection mechanisms | Stops key usage at Keycloak |

`Passive` does not mean old signatures have expired, and `Disabled` does not alter the mathematics of signatures. It changes how Keycloak permits using the key in relevant operations. Keycloak's mechanism selects only `Active` keys when an active key is needed; looking up keys for verification requires the key to still be enabled. [Keycloak 26.8.2 key selection mechanism](https://github.com/keycloak/keycloak/blob/26.8.2/services/src/main/java/org/keycloak/keys/DefaultKeyManager.java).

A Passive key must still be protected as a sensitive asset if the private key remains stored. Stopping new signing does not strip the private key of its ability to create signatures if another party has obtained it.

Therefore, the Passive state is suitable for controlled transitions. It is not a safe place to keep a compromised key and continue trusting signatures associated with it.

## 3. Which States Do the `Active` and `Enabled` Flags Produce?

In provider configuration, the two flags have distinct meanings:

- `Active` indicates whether the key is included in active usage.
- `Enabled` indicates whether the key remains turned on for use.

The following table helps read configuration without confusion:

| `Enabled` | `Active` | Resulting state |
|---|---|---|
| On | On | Active |
| On | Off | Passive |
| Off | On or Off | Disabled |

The `Enabled` flag determines disabling: when it is Off, a stored Active value of On does not keep the key active. [Keycloak key status definition](https://github.com/keycloak/keycloak/blob/26.8.2/core/src/main/java/org/keycloak/crypto/KeyStatus.java).

In the Admin Console, the typical path is **Realm settings → Keys → Providers**, then opening the provider to change. To make it passive, set **Active = Off** while keeping Enabled on. To disable, set **Enabled = Off** and save. Control names and layouts may vary by version. [Making keys passive](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_making_keys_passive), [Disabling keys](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_disabling_keys).

Before acting, verify the right realm and provider. If a provider supplies multiple keys or serves multiple purposes, a provider-level change may have a broader impact than a single key row visible on screen.

After acting, re-read the actual state and observe signing and verification behavior. Do not rely solely on a save-success notification to conclude the entire integration flow works properly.

## 4. `Active` Does Not Guarantee the Key Is Currently Signing New Data

A key in the Active state may still not be chosen if another matching provider has a higher priority. Therefore, distinguish between:

1. **Active state:** the key is allowed to participate in active key selection.
2. **Selected key:** the key actually used for an operation with the requested algorithm and purpose.

Keycloak evaluates providers by priority and chooses a matching Active key. Higher priority takes precedence; changing priority does not automatically generate a new key pair. [Realm keys configuration and priority](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_realm_keys).

The example below contains illustrative data, not a configuration table extracted from a real system:

| Key | Purpose | Algorithm | State | Priority |
|---|---|---|---|---:|
| K-A | Signature | RS256 | Active | 100 |
| K-B | Signature | RS256 | Active | 200 |
| K-C | Signature | ES256 | Active | 300 |

For an RS256 signing request, K-B is preferred over K-A. K-C has a higher priority but does not match that algorithm, so it does not replace K-B for RS256 requests. For an ES256 request, key selection must evaluate keys matching ES256.

This is why you should not interpret "highest-priority key" while ignoring algorithm and purpose. Nor should you conclude that an entire realm has exactly one key operating for every cryptographic need.

If you want to ensure an old key is no longer a candidate for signing new data during transition, you can make it Passive after the replacement key is working properly. Avoid relying on equal priorities to express operational intent; a configuration with explicit ordering is easier to verify.

Do not set all matching keys to Passive or Disabled assuming Keycloak will automatically create the exact replacement key intended. Some mechanisms may have fallback handling, but an operational plan should designate and verify a specific replacement key.

## 5. Transition Model with Two Keys

Suppose a realm is signing with K-A and needs to switch to K-B in a routine key rotation.

```text
Before switch:
  K-A = Active, selected for signing
  K-B = not yet participating

Transition phase:
  K-B = Active, selected for new signing
  K-A = Passive, continues serving old verification

After need for K-A ends:
  K-B = Active
  K-A = Disabled or removed per retention policy
```

The diagram shows a plan with an overlap phase; publishing or preparing the new key before switching signing must align with the system's verifiers.

The point to preserve is that K-B is already active for new data while K-A still serves old data. If you remove K-A as soon as you see the first token carrying K-B, you only prove new issuance, not that all still-valid data has moved off K-A.

Example timeline:

| Time | Observation |
|---|---|
| 09:55 | An application receives a token signed with K-A |
| 10:00 | New signing switches to K-B, K-A becomes Passive |
| 10:01 | A new user receives a token signed with K-B |
| 10:02 | An API still receives a non-expired K-A token from the earlier application |

At 10:02, keeping the public key K-A for verification can be expected behavior in the transition plan. It is not evidence that the key switch failed. What needs to be checked separately is whether new data continues to be unintentionally signed with K-A.

Keycloak documentation describes tokens and cookies gradually transitioning to the new key; offline tokens must also be considered because applications must refresh them before the old key is removed. [Rotating keys and data still using the old key](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_rotating_keys).

## 6. What Do `kid` and JWKS Help Observe?

In a signed JWT, the header typically contains `kid` to help the recipient locate the matching key. Illustrative example of a decoded header:

```json
{
  "alg": "RS256",
  "kid": "EXAMPLE-KEY-B",
  "typ": "JWT"
}
```

This is not a complete token and does not mandate the header of every Keycloak token type. Values are chosen to illustrate the relationship between `alg`, `kid`, and the verification key.

`kid` is a key identifier hint; it does not prove the signature is valid. The verifier must still retrieve the key from a trusted source, check accepted algorithms, and verify according to token type. Do not trust a header merely because it declares a familiar key name. [JSON Web Key, key ID](https://www.rfc-editor.org/rfc/rfc7517.html#section-4.5).

In OIDC, applications usually obtain the JWKS address via issuer metadata. In Keycloak 26.8.2, a realm's JWKS is built from keys that are enabled, have a public key, and are of a supported type. Because Passive is still an enabled state, its public key can continue to be published; Disabled keys are excluded from that set. [How Keycloak publishes realm JWKS](https://github.com/keycloak/keycloak/blob/26.8.2/services/src/main/java/org/keycloak/protocol/oidc/utils/JWKSServerUtils.java).

An observation table can be built during a test case:

| Fact | K-A Passive, K-B selected for new signing |
|---|---|
| `kid` of new tokens | K-B |
| Public key used for old tokens | K-A may still be retrieved from JWKS |
| Unexpired old tokens | Can continue to be accepted if all other checks pass |
| Private key in JWKS | Not published |

Do not use a key's appearance in JWKS to infer it is currently being used for new signing. JWKS provides public data for declared functions; it is not a log of which key just created a signature.

Public keys can be shared with verifiers. Private keys must remain in appropriate key management storage, not sent to APIs merely so APIs can validate tokens.

## 7. Why Is Disabled Not Immediate Revocation Across All APIs?

An application verifying JWTs locally may have fetched public key K-A and kept it in a cache or configuration. When Keycloak changes K-A to Disabled, that application does not automatically become aware of the new state without a corresponding update mechanism.

The following sequence can still occur:

```text
Keycloak: K-A is Disabled
            |
            | Current JWKS no longer publishes K-A
            v
API: still holds public key K-A from an earlier fetch
            |
            v
API continues checking signatures using the retained key copy
```

Cryptographically speaking, signatures created by K-A can still verify against public key K-A. Whether a key remains trusted at the present moment is determined by the verifier and the system's policy distribution mechanism.

Therefore, you cannot claim "all tokens signed with this key are blocked everywhere" based solely on the Disabled state in the Console. You need to know:

- Do applications obtain keys via JWKS, metadata, configuration files, or manually pinned keys?
- Under what conditions does the cache refresh, and does it retain old keys?
- Are multiple layers such as a gateway and an API verifying independently?
- Is there a revocation policy distribution mechanism supported by those applications?
- What evidence shows each party has stopped trusting the key to be retired?

An API returning errors for old tokens does not prove all other APIs do the same. Conversely, an API still accepting tokens does not necessarily mean Keycloak failed to change state; it may be using a different key set.

These points are especially critical when handling a compromised key. Making K-A Passive leaves it inside the verification trust zone; setting Disabled only at the issuer does not guarantee parties with caches have stopped trusting it.

## 8. Key State Is Independent of Token Expiration and Token Conditions

A token with a valid signature is not enough to be accepted. The recipient must check requirements for the token type and application, such as issuer, audience, expiration, and scope of use.

| Question | Example |
|---|---|
| Is the signature valid? | Verifiable using the corresponding trusted public key |
| Who issued the token? | Issuer matches the configured realm |
| Who is the token intended for? | Audience matches the receiving service |
| Is the token usable at this time? | Applicable time claims pass validation |
| Is this the right token type? | Do not use an ID token in place of an API access token |
| Is the caller authorized for the action? | Apply permissions and resource rules |

The JWT RFC defines time claims such as `exp` and `nbf`; JWT security best practices also require verifying algorithms and distinguishing validation across token types. [JWT registered claims](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1), [JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

Accordingly, a Passive key does not make an expired token valid again. An Active key also does not make a token with the wrong audience authorized to call an API. Conversely, an unexpired token may still have to be rejected if its key is no longer in the trusted set under current policy.

Key state also differs from certificate expiration. If a key has an associated certificate, evaluate how each integration handles certificates and their trust. Do not assume certificate expiration always coincides with when every token using that key loses value.

## 9. Choosing When to Stop Keeping a Passive Key

There is no fixed number suitable for every realm. A short-lived access token does not represent all data using the key in the system.

Before moving an old key from Passive to Disabled or removing it, list everything that might still need that key:

| Dependency group | What to determine |
|---|---|
| Access tokens and ID tokens | Actual lifetimes, which clients receive them, and where they are verified |
| Refresh tokens or offline tokens | How they refresh, idle periods, and behavior when the old key disappears |
| Related cookies or SSO state | When they are updated and impact on returning users |
| Signed action links | Lifetimes and user experience when verification fails |
| SAML integrations | Metadata, SP trust, and how certificates/keys are updated |
| Services pinning static keys | Config update process and proof of completion |

This table is an inventory guide; include only the groups that actually apply to your deployment. Do not infer that every item in the table uses the same key, same algorithm, or same distribution mechanism.

A minimum milestone for a specific token group can be calculated:

```text
milestone to consider retiring old key
    >= last issuance with old key
       + maximum remaining lifetime of that group
       + chosen clock skew and operational margin
```

This formula only aids planning for the inventoried group. It does not automatically account for an offline token or a long-lived session with a different lifecycle. If unintended issuances with the old key still occur, the "last issuance" milestone is also unreliable.

Retirement conditions should combine configuration, observation, and product decisions. In some cases, an organization may accept requiring users to re-authenticate rather than retaining the old key longer. Decisions should be documented clearly to help interpret post-change errors correctly.

## 10. Separating Routine Rotation from Compromised Key Handling

The two situations have different goals:

| Situation | Primary goal | View of the Passive phase |
|---|---|---|
| Routine key rotation with no signs of compromise | Transition to the new key while maintaining service continuity | Old key can be kept for verification during a defined window |
| Suspected private key compromise | Stop issuing with the old key and stop trusting dangerous signatures | Passive is not a trust-removal measure |

If the private key is compromised, whoever holds it can create additional signatures. You cannot treat every token carrying the old key as valid merely because the token claims a recent `iat` or a future `exp`. Those claims are also part of the data a private-key holder can sign.

Response requires coordinating key replacement, removing the affected key from relevant parties' trust zones, assessing sessions/tokens, and checking for signs of unauthorized use. Keycloak documentation describes generating a new key and removing the compromised key; completion scope must include how applications update trust. [Compromised realm keys](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_compromised_keys).

Do not assume pushing a revocation policy is supported by every OIDC library or every API. Determine the exact mechanism of each integration. Local JWT-verifying services, gateways, and applications holding separate certificates may require different steps.

During an incident, disruption may be a necessary trade-off. Do not prolong trust in a compromised key solely to preserve behavior similar to routine rotation.

## 11. Disabled Differs from Deleting and Destroying Key Material

Disabling typically retains the provider configuration or related material in storage. Deleting a provider removes a configuration object, but does not by itself prove every copy of the private key has been destroyed everywhere.

Three objectives must be distinguished:

1. **Stop runtime use:** state and configuration prevent using the key.
2. **Stop trust at verifiers:** applications no longer accept signatures from the key.
3. **Handle key material and copies:** manage retention or destruction by store type, backups, and policy.

One action may satisfy the first objective without completing the second or third. For keys stored externally or integrated with key management devices, access permissions and state in that external system must also be considered.

The ability to re-enable a key must also be treated as a sensitive change. Re-enabling an uncompromised key to restore configuration is one case; re-activating a key confirmed insecure is another. A rollback plan must state this boundary clearly.

Do not adopt "delete immediately and recreate if needed" without understanding how the provider stores material. A new key with the same display name does not automatically become the old key pair, and will not verify old signatures if the public/private key differs.

## 12. Verifying and Observing Before Closing the Change

In a test environment, prepare at least one token signed with the old key and a flow issuing a new token. Use appropriate test accounts and applications, keeping tokens in controlled channels; do not paste tokens into public decoding services.

A verification matrix may look like:

| Phase | What to observe |
|---|---|
| Before switch | `kid`, algorithm, and provider currently selected for the test flow |
| After K-B signs new tokens | New tokens actually carry K-B, not just Console status |
| K-A Passive | Unexpired old tokens are processed as planned; expired tokens are still rejected |
| After K-A Disabled in test | Keycloak does not use K-A; current JWKS reflects the new state |
| API with stale cache | Behavior understood and handled per trust-update design |
| API using new trust | Reject/accept results align with new key set and token policy |
| Non-JWKS JWT flows | Metadata, certificates, and dedicated mechanisms verified |

If the system has multiple nodes or multiple gateway tiers, collect evidence across actual serving paths. A successful request through one node does not prove configuration state and key-loading behavior are uniform everywhere involved.

Useful operational records include realm, provider ID, `kid`, algorithm, purpose, before/after state, priority, change timestamp, and verification results from recipients. Do not record private keys or full tokens merely to identify keys.

Track errors by category: `kid` not found, JWKS load failure, unsupported algorithm, invalid signature, expired token, or wrong issuer/audience. Grouping all errors into "invalid token" makes it harder to distinguish rotation issues from normal token errors.

## 13. Scenario Exercise

A realm has K-A and K-B both using RS256 for signatures. K-A has priority 100, K-B has priority 200; both are Enabled and Active. An API holds public key K-A in cache.

Answer and prepare an evidence table for the following requirements:

1. Which key is preferred for new signing within the stated algorithm and purpose scope? Why can K-A still show Active?
2. Which flag must change to make K-A Passive? How should valid tokens signed with K-A be checked during the transition period?
3. If K-A is switched to Disabled, can you conclude the API has stopped accepting K-A tokens? What else must be observed?
4. If private key K-A is compromised, why is switching to Passive insufficient? What limits apply to rollback?
5. Before removing K-A in a routine rotation, which types of data and verifiers in the system must be inventoried?

A satisfactory answer distinguishes **key state**, **currently selected key**, **lifetime of signed data**, and **verifier trust**. Together these four factors determine operational outcome; a status label in the Console answers only part of the problem.

# SAML Certificate Rotation and Transition Windows

Rotating a SAML certificate changes a trust relationship between parties issuing and verifying messages. Swapping a certificate file in Keycloak is not enough: partner applications or IdPs must also receive the new public key, load the right configuration, and continue processing valid messages created before the switchover.

A planned rotation must separate two moments: when issuing with the new key begins, and when accepting the old key stops. The window between those two moments is designed around product capabilities, metadata update schedules, multi-node deployments, and message lifecycles. It is not a fixed number applicable to every system.

This lesson focuses on Keycloak acting as a SAML IdP or broker, while distinguishing signing key rotation from encryption key rotation.

## 1. First, identify which key is rotating

| Key/certificate type | Party using private key | Party using public key | Primary risk of switching too early |
|---|---|---|---|
| Keycloak IdP signing key | Keycloak signs responses/assertions or related messages | SP verifies | SP does not know new key yet and rejects logins |
| SP application signing key | SP signs requests/related messages | Keycloak verifies | Keycloak does not trust new key yet and rejects requests |
| External IdP signing key | External IdP signs results for broker | Keycloak verifies | Broker rejects external logins |
| SP decryption key | SP decrypts assertions | Keycloak encrypts for SP | SP no longer holds matching private key to read contents |
| Keycloak broker decryption key | Keycloak decrypts data from external IdP | External IdP encrypts for Keycloak | Keycloak cannot decrypt external source results |
| HTTPS certificate | TLS endpoint | HTTPS client | TLS connection errors, distinct from SAML signature verification |

SAML certificates can be packaged as X.509 yet are not necessarily TLS certificates. The two types have different purposes, configuration stores, trusting parties, and change schedules.

Never send private keys to partners so they can "update the certificate." Partners verifying signatures or encrypting for your system only need the corresponding public information.

## 2. Renewing a certificate and changing a key pair are not identical

Two situations can occur:

1. The new certificate contains the same old public key.
2. The new certificate contains the public key of a new key pair.

The second case changes key material. The first case primarily changes the certificate wrapper, yet can still break integrations if the receiver pins the entire certificate or certificate fingerprint rather than comparing only the public key via its own mechanism.

Distinguish:

- Certificate fingerprint.
- Public key identifier or fingerprint.
- SAML issuer/entity ID bound to the key.
- Internal key/provider labels used by the product.

Do not treat identical filenames, aliases, or certificate subjects as proof that the key did not change.

In operations, specify the exact type of change and how the receiver anchors trust, rather than using a generic label like "update certificate."

## 3. Four distinct timeframes

| Milestone/limit | Meaning | Do not infer |
|---|---|---|
| X.509 certificate validity | Certificate validity period per structure and applicable verification policy | Not assertion lifetime or application session lifetime |
| Assertion validity | `NotBefore`/`NotOnOrAfter` and related conditions | Does not automatically terminate SP-created sessions |
| Metadata validity/cache | How long metadata remains usable and when receivers refresh | Does not guarantee every product auto-fetches or loads new keys |
| App session/token lifecycle | Ability to continue access after login | Does not automatically equal how long to keep old assertion verification keys |

SAML products can check certificate expiration or chains differently depending on trust model. In a model pinning keys from metadata, behavior does not necessarily match browsers checking HTTPS certificates. Establish clear policies and test ahead of time rather than waiting for expiration day to observe.

Conversely, a product still verifying signatures with an old key is no reason to ignore the organization's certificate management schedule.

## 4. Transition model for signing keys

For planned signing key rotation, the goal is:

```text
Before switchover:
  Issuer signs with OLD.
  Receiver already trusts OLD.

Preparing switchover:
  Issuer still signs with OLD.
  Receiver is configured to trust NEW, and still trusts OLD.

After activation:
  Issuer signs new messages with NEW.
  Receiver verifies both NEW and still-valid OLD messages.

Completion:
  No OLD messages remain eligible under policy.
  Receiver removes OLD from trusted key set.
```

```mermaid
flowchart LR
    A[OLD signs, OLD trusted] --> B[Distribute NEW, keep signing OLD]
    B --> C[Confirm receivers trust NEW and OLD]
    C --> D[Switch issuance to NEW]
    D --> E[Monitor transition window]
    E --> F[Remove OLD from trust per criteria]
```

The decisive point is **distributing and confirming before activation**. Publishing a new certificate in metadata and immediately switching signing keys can break SPs using stale caches.

Do not assume every product permits two keys simultaneously. Multi-key support must be verified on each side for the exact function: signature verification, signing key selection, or decryption.

## 5. Calculating the transition window from real conditions

Separate the preparation window from the old-trust retention window.

### 5.1. Preparation window before signing with NEW

Account for:

- When the new metadata/key is published.
- Receiver metadata polling intervals or manual update schedules.
- Caches in products, proxies, or relevant distribution layers.
- Rollout time across all application nodes/instances.
- Time to verify via a transaction using the new key in an appropriate environment.

Do not treat "sent an email" or "metadata URL shows certificate" as proof that all receivers loaded the new key. Require confirmation from each affected party or appropriate test observations.

### 5.2. Keeping OLD after stopping signing with OLD

One way to express the minimum message condition:

```text
Time when OLD can be removed from verification
  must be after the latest time the last OLD message is still eligible,
  accounting for protocol validity, allowed clock skew,
  transport/processing latency, and an appropriate operational margin.
```

A simple planning model can be used:

```text
T_retire > T_last_old_issue + L_message + D_allowance + M_margin
```

Where:

- `T_last_old_issue` is the actual final timestamp when OLD was still used for issuance across all nodes and relevant flows.
- `L_message` is the maximum applicable validity duration of old messages per configuration/profile.
- `D_allowance` includes additional timing allowances to consider such as clock skew or deployment-appropriate latency.
- `M_margin` is the agreed operational margin.

This is a planning model, not a replacement for per-message validity checks. Avoid double-counting a delay if it is already covered by another time bound in your specific design.

### 5.3. Do not use application session duration mechanically

An SP that accepted an assertion typically creates its own application session. That session does not necessarily re-verify the old assertion on every request. Therefore, an application session lasting many hours does not automatically mean the old public key must be kept for that exact number of hours.

However, logout and other SAML messages can also be signed. Inventory every flow still using OLD, not just login responses.

## 6. Example conditional switchover schedule

Suppose two SPs both support multiple keys and have confirmed update behavior:

| Illustrative milestone | Issuer | Receiver | Condition to advance |
|---|---|---|---|
| Preparation phase | Still signs OLD; publishes NEW for exact purpose | Loads NEW, keeps OLD | Each SP confirms loaded and appropriate tests pass |
| Switchover point T0 | Begins signing NEW | Accepts NEW and still-valid OLD | New transactions succeed on both SPs |
| After T0 | Confirm no nodes still sign OLD | Monitor errors and old messages | Last OLD issuance timestamp is known |
| When criteria met | Uses only NEW | Removes OLD from verification | No remaining need to accept OLD per policy |

No step is required by default to be spaced exactly one day apart. If one SP updates only manually and has not finished, the transition condition is unmet even if the initial calendar date arrived.

In a compromise-driven rotation, the schedule above no longer suffices: continuing to trust OLD also keeps accepting forged signatures made with the compromised key.

## 7. Keycloak as IdP: inspecting realm keys and related impacts

When Keycloak issues SAML to SPs, inspect the key mechanism used in the realm and per-client configuration.

Points to confirm:

1. Which key is currently selected for new signatures for the relevant algorithm.
2. Whether the new key was added to the key store/provider properly.
3. Whether active status, priority, and key provider usability lead to the expected key selection.
4. Whether actual metadata publishes the keys SPs need during the transition window.
5. Whether all Keycloak nodes and public access paths reflect the new configuration.

Concepts such as active signing key, key retained for verification, and disabled key mean different things. Exact field names and behavior depend on version/provider; do not merely see a key "still in the list" and conclude all functions still work.

In particular, do not assume that keeping a key out of new-signing status means SAML metadata exports the exact certificate set every SP expects. Fetch and inspect actual metadata, and test partner key-selection behavior.

### Blast radius may exceed a single SAML client

If multiple clients share the same realm-level key material, changing keys can affect multiple applications. Depending on configuration, other protocols like OIDC may also use related realm keys.

Inventory before changing. Never perform a realm-level key rotation assuming only one SP is impacted just because the initial request came from that SP.

Keep issuers, entity IDs, endpoints, and mappers stable during rotation unless changes are required. Bundling unrelated changes makes root-cause analysis harder when errors occur.

## 8. Keycloak verifying partner keys

### 8.1. SP changes its request-signing key

When an SP application changes its signing key for `AuthnRequest` or other messages, Keycloak must have the new public key in the client's trust configuration per supported mechanism.

Agree on:

- When the SP begins signing with NEW.
- Whether Keycloak supports OLD and NEW simultaneously under current settings.
- Whether keys are entered manually or fetched from metadata via what mechanism.
- How to test NEW-signed requests before broad rollout.

### 8.2. External IdP changes signing key for broker

When Keycloak acts as SP to an external SAML source, the Identity Provider configuration must reflect that source's new verification key.

Do not assume importing metadata via a URL initially means Keycloak automatically loads all future changes on time. Verify metadata mode, caching, and update mechanisms of the deployed version.

If metadata contains multiple keys, know how Keycloak and the partner select keys by usage. An encryption certificate does not automatically become an authorized signing key.

### 8.3. When one side allows configuring only one key

Documentation alone cannot create an overlap window if a product lacks support. Options to evaluate may include:

- A tightly coordinated maintenance/cutover window with known service impact.
- Upgrading or enabling a product-supported configuration to accept multiple keys.
- Another vendor-supported and tested transition method.

Never disable signature verification to create a "grace period." Also never spin up an alternate connection ignoring impacts on account linking, issuers, and authorization.

## 9. Encryption key rotation has a different order

For encrypted assertions, the sender uses the receiver's public key. The receiver holds the private key to decrypt.

Example of Keycloak encrypting assertions for an SP:

```text
SP prepares NEW decryption key.
SP publishes NEW encryption public key.
Keycloak updates and starts encrypting for NEW.
SP retains ability to decrypt OLD as long as needed.
Only when no valid in-flight data remains for OLD does SP retire OLD.
```

If the SP deletes the OLD private key before all senders switch to NEW, responses still encrypted for OLD become unreadable even when signatures are completely valid.

Confirm:

- Whether the receiver can hold multiple decryption private keys simultaneously.
- Which encryption certificate the sender picks when metadata has multiple keys.
- How long update latency keeps senders using OLD.
- What lifetime applies to already generated data in transit or processing.

Keeping a key in the system does not guarantee the product automatically tries that key to decrypt; verify the actual selection mechanism.

With Keycloak acting as broker receiving encrypted assertions, the corresponding role falls on Keycloak. The external IdP must update Keycloak's encryption public key, while Keycloak needs decryption capability during the supported transition window.

## 10. Multiple nodes, caches, and asynchronous updates

A rotation can appear successful in one transaction yet fail intermittently due to:

- One SP node not having received the new key yet.
- Metadata served from differing caches.
- One issuing node still signing with OLD after other nodes switched.
- An older application version still running in parallel.
- An internal path and public path fetching differing metadata.

Test via the exact path real users take, through load balancers and across relevant deployment zones. Evidence should show consistent key sets and verification outcomes, not just a single configuration screenshot.

Do not start counting down OLD's retirement clock from the moment an administrator clicks Save unless you know every node has stopped issuing with OLD.

## 11. Planned key rotation runbook

### Before the change

- Inventory issuers/entity IDs, SPs/IdPs, key types, and all involved messages.
- Confirm multi-key support on each side.
- Record public fingerprints and OLD/NEW identifiers using consistent inventory tracking.
- Record metadata update mechanisms, caches, message lifetimes, and clock skew.
- Define success criteria, abort conditions, and rollback steps.
- Prepare protected configuration and test in an appropriate environment.

### Prepare NEW trust

Distribute verified public keys or metadata. Require evidence that receivers loaded NEW. When metadata is signed, ensure the metadata-signing key and its trust-establishment process are handled properly as well.

Never use an untrusted key itself as the sole proof declaring it a valid replacement key.

### Activate and monitor

Switch issuance per plan, execute canary transactions for critical clients/providers, and monitor signature errors, decryption errors, and key-selection errors. Compare error rates against baseline and pinpoint affected clients/nodes.

### End transition

Retire OLD only once conditions on old issuance, message lifetimes, and stakeholder confirmation are satisfied. Update metadata, static configs, inventories, and key storage per policy.

Configuration copies or backups containing private keys also fall within protection and retention scope. Do not merely delete a UI entry and assume every key copy vanished.

## 12. Rollback must be designed ahead of time

In a routine rotation with no signs of key compromise, a recovery option may be reverting to signing with OLD if:

- OLD remains protected and still authorized for use.
- Receivers still trust OLD.
- Previous configuration can be restored consistently.
- No other changes introduced protocol or account incompatibilities.

This is not a promise that rollback is always possible. If partners already removed OLD from trust, merely switching keys back in Keycloak can cause widespread outages.

For compromised or seriously suspected keys, never use rollback to resume trusting or signing with OLD just to restore login availability. Trigger incident response and update trust according to incident severity.

## 13. Compromise-driven rotation differs from routine rotation

Long transition windows preserve compatibility while the old key remains safe. When a signing private key is compromised, keeping OLD in the trusted set also keeps accepting forged messages crafted with that key.

Emergency procedures must assess:

1. Scope of issuers/clients/providers and protocols using the key.
2. Ability to rapidly revoke trust in OLD across all receivers.
3. Distribution of NEW via an independent trusted, authenticated channel.
4. Sessions or permissions that may have been created from forged messages.
5. Service impact if some partners have not updated yet.
6. Root cause of compromise and key-management remediation.

Changing a certificate does not automatically wipe pre-existing application sessions. Handle sessions and identity incidents per impact scope, not just metadata edits.

A compromised decryption private key has different consequences: encrypted data an attacker could have captured and decrypted must be assessed. Distinguish the two incident types to pick the right actions.

## 14. Verification matrix for rotation

The table below is a test plan, not executed test results:

| Case | Outcome to confirm |
|---|---|
| Before switch, OLD-signed message | All expected receivers still verify successfully |
| After distribution, test NEW-signed message | All receivers loaded NEW and accept per contract |
| During transition, still-valid OLD message | Processed per policy while OLD remains trusted |
| After retiring OLD, OLD-signed message | No longer accepted simply because it was previously trusted |
| NEW message with wrong audience | Rejected; key rotation does not drop other checks |
| Metadata with multiple keys | Each party picks the right key and right usage |
| One node not updated | Testing/monitoring detects inconsistency |
| Assertion encrypted for OLD during allowed phase | Receiver still decrypts if transition model supports |
| Assertion encrypted for NEW | Decrypts successfully and proceeds to signature/context checks |
| Signed logout after switch | Flow works with new key and policy |
| Authorized routine rollback | Restores cleanly across involved parties per plan |
| Old key compromised | Does not extend old trust like a normal grace period |

Reports should record public fingerprints, updated parties, timestamps, results, and related errors. Avoid attaching private keys or assertions containing real user data unnecessarily.

## 15. Diagnosing errors during transition

| Symptom | Priority hypothesis |
|---|---|
| Only some SPs get signature errors | SP lacks NEW, pins old certificate, or cache hasn't expired |
| Intermittent errors on the same SP | Multiple nodes hold different key sets or rollout is inconsistent |
| Metadata shows NEW yet SP still errors | SP doesn't auto-refresh, hasn't reloaded, or picked wrong key usage |
| Signature valid yet decryption fails | Encryption key and decryption private key rotation out of sync |
| Renewed cert with same key yet still errors | Product may pin full certificate/fingerprint or enforce another policy |
| Login works yet logout fails | Logout flow signature/key policy was not inventoried |
| Still fails after rollback | Receivers already removed OLD or settings were not restored in sync |
| HTTPS fails after another change | Inspect TLS certificate separately; do not conclude SAML signature issue |

Never disable signature verification or accept arbitrary message-carried certificates to reduce errors during transition. Fix key distribution, loading, and selection from the right trust anchor.

A rotation is complete when all participating parties issue, verify, or decrypt with the new configuration per contract, old messages are handled properly within their validity window, and the old key is decommissioned per verified criteria. Transition windows must be engineered from real system data, with distinct policies for routine changes versus key compromise incidents.
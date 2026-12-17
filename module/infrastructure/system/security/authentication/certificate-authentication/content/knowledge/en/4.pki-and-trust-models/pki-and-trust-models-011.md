# Certificate or Public-Key Pinning and Risks of Key or CA Rotation

Certificate pinning and public-key pinning are techniques that restrict which certificates or keys are accepted when authenticating a specific identity. They can reduce the risk of a forged certificate being accepted simply because it was signed by an issuer sitting in the trust store. However, pinning introduces an operational constraint: when keys, certificates, or issuers change, all relying parties must be updated on time.

If a key is rotated or a CA is migrated without preparation, systems may reject even valid certificates of genuine services, causing connection outages. Conversely, retaining old pins too long or expanding pin sets without control can weaken the goal of restricting trust. This lesson explains how to choose pin types, manage lifecycles, and rotate safely at a general system security level, independent of programming languages and platforms.

## Objectives

After this lesson, learners will be able to:

- Explain what pinning is and distinguish certificate pinning from public-key pinning.
- Compare leaf pins, public-key pins, and CA pins by trust scope.
- State what pinning can mitigate and what it does not replace.
- Build a backup pin plan and key or CA rotation plan with an overlap phase.
- Identify risks of connection lockouts, key loss, CA compromise, and un-updated clients.

## 1. Pinning in the Certificate Trust Model

In certificate-based authentication, the verifying party typically validates a certification path from the subject's certificate to a configured trust point. Many systems come with a set of trusted CAs. If a certificate has a valid chain, matching subject name, valid lifetime, and meets policy, the system may accept that certificate.

Pinning adds a narrower condition: beyond ordinary certificate checks, the verifying party also requires the certificate or public key to match a previously trusted value (the pin). Pin values are typically defined for a specific service, domain name, device, or group of subjects.

For example, an application connects to a payment service only if the service's certificate carries a public key matching a key pre-approved by the organization. Another certificate may be signed by a valid public CA and carry the right server name, yet still be rejected if its key does not match the configured pin.

### Which Risk Does Pinning Address?

Pinning can reduce the impact of a trusted CA misissuing or being abused to issue a certificate for an impersonated subject. If the forged certificate has a different public key from the stored pin, the verifier can detect the mismatch and reject the connection.

Pinning does not eliminate the need for certificate validation. A certificate matching a pin must still be evaluated against applicable rules, such as:

- Subject identity or name must match the service being accessed.
- Signatures and certification paths must be valid per policy.
- Not Before and Not After validity periods must be met.
- Intended usage and certificate constraints must be appropriate.
- Revocation status must be handled per applicable policy.
- The subject must prove control of the corresponding private key when required by the protocol.

Pinning is an additional control layer, not a replacement for the entire certificate verification workflow.

## 2. Certificate Pinning vs. Public-Key Pinning

Two common pinning methods have different operational characteristics.

### Certificate Pinning

Certificate pinning typically stores the fingerprint or hash of the entire accepted certificate. The verifying party compares the received certificate against the stored value.

The advantage is a very specific binding: only the exact pinned certificate matches. This tightly constrains accepted certificates, yet also complicates renewal. When a CA issues a new certificate, certificate content changes even if the new certificate reuses the same public key. The old certificate's pin will not automatically match the new certificate.

Full-certificate pinning fits when certificates have tightly controlled lifecycles and relying parties have a trustworthy pin update mechanism. If a system renews certificates frequently, this approach easily causes outages when new pins have not yet been distributed.

### Public-Key Pinning

Public-key pinning typically stores the fingerprint or hash of the public key section inside a certificate, commonly the Subject Public Key Info (SPKI). The verifying party extracts the public key from the received certificate and compares it against the pin.

If a certificate is renewed while reusing the same key pair, a public-key pin can keep matching even though serial number, validity period, or certificate signature changed. This makes certificate renewal more flexible than full-certificate pinning.

However, if the public key changes, the pin must also be updated. Keeping the same key solely to avoid updating pins can prolong key lifetime and increase consequences if the private key is compromised. Scheduled key rotation must still be planned.

### Quick Comparison

| Criterion | Certificate Pinning | Public-Key Pinning |
|---|---|---|
| Pinned value | Entire certificate or certificate fingerprint | Public key, typically SPKI fingerprint |
| Certificate renewed while keeping same key | Typically requires pin update because new certificate differs | Pin can continue matching |
| Key rotated | Must update pin | Must update pin |
| Specificity of binding | Very specific to a single certificate | Bound to a key, usable across multiple certificates |
| Operational risk | Fragile during renewal or re-issuance | Fragile during key rotation if backup pins are missing |
| Risk when private key is compromised | Pinned certificate can still be abused if its private key is compromised | Every certificate using the pinned public key can be affected |

Certificate pinning is not automatically safer in every scenario; public-key pinning is not always the best choice either. The choice depends on issuance cycles, update distribution methods, key rotation requirements, and recovery capability when a pin becomes unusable.

## 3. Leaf Pins, CA Pins, and Trust Scope

Pinning can be applied at different levels of the certification path. The chosen level determines how broad the set of potentially accepted certificates becomes.

### Pinning the End-Entity Certificate or Key

A leaf pin binds directly to the certificate or public key of the final server, device, or service. Acceptance scope is typically narrow, helping constrain which keys can represent that service.

In return, every key rotation or issuance of a certificate with a new key requires a pin update process across verifying parties. If a service spans multiple clusters, deployment regions, or endpoints, pins must stay synchronized across all genuinely valid endpoints.

### Pinning a CA or CA Key

A CA pin binds to the certificate or public key of a CA, typically a root CA or intermediate CA. When a subject certificate has a path to the pinned CA, it may be accepted if other checks also pass.

CA pinning is more convenient when an organization issues many certificates or frequently rotates subject certificates. However, trust scope is broader: any compliant certificate issued by that CA within policy scope can become an accepted candidate. If the CA is compromised or misissues certificates, CA pinning will not necessarily block a forged certificate signed by the pinned CA itself.

### Scope and Trade-offs

| Pin Type | Trust Scope | Impact on Change |
|---|---|---|
| Leaf certificate | One specific certificate | Must update when certificate changes |
| Leaf public key | One key of the end entity | Must update when key changes |
| CA certificate | One specific CA certificate | Must update when CA certificate is replaced or reissued |
| CA public key | Key of the CA | Must update when CA rotates key |

Broader pins can make update management more convenient, yet potential impact if a key or CA is compromised can also be larger. Do not pin a CA merely because it reduces how often pins must be updated; clearly define the degree of trust the organization intends to grant that CA.

## 4. Pinning Does Not Replace Identity Verification

A matching pin only tells you the received value matches a configured value. It does not prove the current request is reaching the intended service, that the certificate is still unexpired, or that the certificate has not been revoked.

For example, the same public key can appear in a certificate carrying a different subject name or an unsuitable intended usage. If a system checks only the pin while skipping server hostname validation and other validity checks, it can accept a certificate out of context.

Verification workflows should keep steps independent:

1. Identify the service identity the caller intends to reach.
2. Check certificate, trust chain, validity period, purpose, and status per policy.
3. Verify the peer controls the corresponding private key in the protocol.
4. Compare pins per configured service scope.
5. Establish or continue the session only when all mandatory conditions pass.

Exact execution order depends on protocol, yet pinning results must never be used to bypass remaining security checks.

## 5. Backup Pins and Pin Set Management

A system holding only a single active pin risks connection lockout whenever a certificate or key must change. Therefore, pinning design must account for backup pins.

A pin set may contain:

- **Current pin:** key or certificate actively used by the service.
- **Backup pin:** pre-verified and pre-distributed value slated for the next rotation.
- **Emergency recovery pin:** value reserved for unplanned changes, if operational model requires it and dedicated approval workflows exist.

Backup pins must correspond to keys or certificates genuinely under control. One should not add a large set of unnecessary pins merely to reduce error likelihood; every extra pin widens what the verifier can accept.

### Pin Set Management Principles

- Restrict pins strictly to the service, identifiers, and environment needing protection.
- Distinguish active pins from backup pins, documenting purpose and planned usage window.
- Protect integrity of pin configurations and update workflows.
- Introduce new pins only after verifying provenance and control of the corresponding key.
- Remove obsolete pins on schedule, especially after incidents or key revocations.
- Track client versions and rollout coverage to know which cohorts still hold legacy pins.

### Do Not Let Backup Pins Become a Trust Bypass

Backup pins help only if prepared in advance and controlled like primary pins. If a backup pin points to an overly broad CA or an inadequately protected key, it can become a bypass weakening the pinning policy.

Adding a new pin should require confirmation from a trusted administrative channel. Never automatically trust a new key merely because current connections fail or the server announces its key changed.

## 6. Risks During Key Rotation

Key rotation replaces an active key pair with a new key pair either on schedule or in response to an incident. Pinning turns key rotation into a change requiring coordination between the certificate-issuing service and all verifying parties holding pins.

### Main Risks

**Clients lack the new pin.** The server switches to the new key while clients know only the old key. Clients reject connections even though the new certificate is valid under normal PKI.

**New pin distributed too late.** If a client must connect to the server to download the new pin, yet needs the new pin to be allowed to connect, the system enters an unrecoverable update deadlock.

**Backup pin is no longer accurate.** The backup key may have been replaced, revoked, or no longer used by the service. An old pin assumed to be a recovery path may fail to restore connectivity.

**Keeping old keys too long.** An organization may delay key rotation to avoid updating pins. This prolongs key exposure and can increase damage if the private key is compromised.

**Key loss or suspected compromise.** If a private key is exposed, keys must be rotated and blast radius assessed. Retaining old pins solely for compatibility can keep accepting a key that is no longer trustworthy.

### Rotation with an Overlap Phase

During planned key rotation, an organization can stage the new pin before the service switches to the new key:

~~~text
Preparation phase:
Client trusts: [Old pin] [Backup new pin]
Server uses:   [Old key]

Transition phase:
Client trusts: [Old pin] [New pin]
Server uses:             [New key]

Completion phase:
Client trusts: [New pin]
Server uses:   [New key]
~~~

The goal is ensuring clients receive and verify the new pin before the server stops using the old key. The overlap window must be determined by real deployment capability, client update times, and security policy. Two accepted keys should not remain active indefinitely.

## 7. Risks During CA Migration

CA migration occurs when an organization changes its issuing CA, rotates a CA key, replaces a CA certificate, or changes its trust hierarchy. This is a foundational trust change and can simultaneously impact multiple services.

### Common Types of Changes

- Replacing a CA certificate while keeping the same public key.
- CA keeping its identity while switching to a new key pair.
- Replacing an intermediate CA or trusted root CA.
- Migrating from an old CA to a new CA due to vendor or policy changes.
- Revoking or retiring an old CA following a security incident.

Each type of change has different impacts. Replacing only the CA certificate while keeping the key may leave public-key pins matching while full-certificate pins fail. If the CA changes keys, both certificate pins and public-key pins require review. If migrating CAs, the new certification path may no longer terminate at a trust point configured on clients.

### Risks When Migrating CAs

- **Un-updated trust stores:** clients do not recognize the new CA and reject the certification chain.
- **Old CA pin still enforced in config:** clients may keep accepting only the old CA, even after the service migrated to the new CA.
- **Incompatible certification chain:** server sends incomplete intermediate certificates or clients cannot build the new path.
- **Old CA removed too early:** un-updated systems or devices may lose connectivity.
- **Old CA compromised:** keeping the overlap phase too long can preserve trust in a CA that is no longer secure.
- **Overly broad CA pin:** a new pin may inadvertently expand trust to services or subjects outside the intended scope.

Some infrastructures use cross-signed CA certificates during transition phases to support multiple trust paths. This mechanism can let legacy and modern clients verify concurrently for a window, yet actual paths still depend on supplied certificates, trust stores, and verifier policy. Cross-signing should not be treated as an automatic cure-all for CA migration issues.

## 8. Workflow for Rotating Pins, Keys, or CAs

A transition plan should start by inventorying dependent parties: certificate-issuing services, clients, devices, partners, trust stores, deployed pins, and update deadlines.

### Phase 1: Survey and Preparation

1. Determine precisely whether current pins are certificate pins, SPKI pins, or CA pins.
2. Identify each pin's applicability scope: service, subject names, environment, and client cohorts.
3. Verify the new key or CA was generated, protected, and approved per procedure.
4. Verify the new certificate, trust chain, intended usage, and status.
5. Create the backup pin from the verified new key or certificate.
6. Define how the new configuration will be distributed over an integrity-protected, origin-authenticated channel.

### Phase 2: Distribution and Verification

1. Distribute the new pin to relying parties before the service begins using the new key.
2. Verify which client versions received the new configuration and which still hold the old pin.
3. Confirm the new pin matches the certificate or key the service plans to use.
4. Test recovery procedures if updates fail.
5. Monitor connection success rates and pin mismatch errors.

### Phase 3: Service Cutover

1. Switch the service to the new key or CA within the approved change window.
2. Verify complete certification paths are served and accepted by target clients.
3. Monitor clients still attempting to use old pins or CAs.
4. Maintain legacy compatibility for the defined window, if policy and security posture allow.

### Phase 4: Completion and Revoking Old Trust

1. Confirm dependent parties have migrated to the new configuration or have retirement plans.
2. Decommission the old key and revoke related certificates when appropriate.
3. Remove old pins and old CAs from configurations per change management procedures.
4. Verify no legitimate services still depend on the old pin.
5. Archive change records, timestamps, approvers, and verification outcomes.

Emergency migration due to key or CA compromise may lack a safe overlap window. In that event, prioritize blocking continued trust in the affected key or CA, distribute replacement configs via an independent trusted channel, and accept that un-updated clients may be rejected until recovered.

## 9. Pin Distribution and Recovery When Updates Fail

New pins must reach clients via a channel an attacker cannot arbitrarily modify or spoof. If a client fetches new pin config over the very connection governed by pinning, an independent or pre-designed config authentication and protection mechanism is needed to prevent a trust deadlock.

Governance measures may include:

- Packaging new pins in updates authenticated via a trusted release mechanism.
- Using signed configurations verified prior to application.
- Maintaining an administrative or recovery channel independent of the failing connection.
- Retaining the previous configuration version to support controlled rollback.
- Restricting who can approve, publish, or modify pin sets.
- Recording update rationale and auditing consistency between desired and actual configuration.

Rollback must also be controlled. If an old pin was removed because a private key was compromised or a CA was breached, never roll back the old pin merely to restore connectivity. Before rolling back, determine the incident root cause and confirm the restored value remains trustworthy.

## 10. When Should Pinning Be Used?

Pinning can be helpful in systems with tightly controlled service identities and key lifecycles, especially when an organization wants to restrict which CAs or keys can represent a sensitive service. However, security gains must be weighed against pin update and recovery capabilities.

| Condition | Assessment |
|---|---|
| Control over key and certificate lifecycles | Favorable for managing pins |
| Reliable client update channel | Reduces connection lockout risk during rotation |
| Verified backup pins available | Increases feasibility of planned rotation |
| Many legacy, hard-to-update clients | High operational risk |
| Service rotates CAs or keys frequently | Requires clear pinning and rotation workflows |
| No independent recovery mechanism | Pinning can cause prolonged outages |

Not every system needs pinning. In many cases, standard certificate verification with a well-managed trust store, subject name checks, revocation checking, and secure protocol config already meets requirements. Add pinning only when driven by a concrete threat model and when the organization can sustain its lifecycle management.

## 11. Common Mistakes

- **Pinning a single certificate and forgetting renewal:** a valid new certificate fails to match the old pin, disconnecting clients.
- **Failing to prepare backup pins:** when the primary key needs emergency rotation, clients lack a replacement value to accept.
- **Keeping keys too long to avoid updating pins:** saves short-term operational cost yet extends key exposure time.
- **Pinning an overly broad CA without scope review:** many certificates issued by that CA become eligible for acceptance.
- **Skipping certificate checks when a pin matches:** pinning does not replace checking names, validity periods, purpose, chains, and status.
- **Updating pins over untrusted channels:** an attacker can swap the primary pin for their own, defeating pinning.
- **Removing old CAs before clients update:** un-migrated devices may lose all valid trust paths.
- **Retaining a compromised CA or key during overlap:** compatibility must not take precedence over revoking lost trust.
- **Failing to monitor un-updated clients:** the team may think migration is finished while a cohort of devices still depends on old pins.

## 12. Self-Check Exercises

1. A service renews its certificate while retaining the same public key. Compare results under certificate pinning versus SPKI pinning. Why can the two pin types yield different outcomes?
2. An organization pins an intermediate CA's public key. That CA is compromised and issues a fraudulent certificate for a service. Does pinning guarantee blocking this certificate? Explain in terms of trust scope.
3. A client holds only the old key pin, while the server has switched to a new key. Explain why the connection fails even though the new certificate may be valid under PKI.
4. Design a pin set with a current pin and backup pin for a service. Describe how to verify the backup pin's provenance and when to remove the old pin.
5. A new CA is rolled out while an old CA still issues certificates for some systems. Plan the transition for trust stores, certification chains, and CA pins, accounting for un-updated clients.
6. A service's private key is suspected compromised. Why should the old pin not be kept merely to preserve connectivity? Propose response and recovery steps.
7. Evaluate a system with many hard-to-update clients and no independent recovery channel. Should pinning be enabled? State prerequisites needed before deciding.

## Conclusion

Certificate or public-key pinning restricts which values are accepted for a service identity. Full-certificate pinning binds narrowly yet is brittle on renewal; public-key pinning handles certificate changes more flexibly yet still requires updates during key rotation. CA pinning can be convenient yet broadens trust scope. Rotating keys or CAs requires backup pins, trustworthy update channels, controlled transition phases, and plans to retire old trust. Pinning adds value only when paired with full certificate validation and disciplined key and CA lifecycle management.

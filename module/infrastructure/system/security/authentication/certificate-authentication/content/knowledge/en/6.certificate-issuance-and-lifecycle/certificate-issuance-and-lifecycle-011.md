# Certificate Overlap Periods for Zero-Downtime Key Rotation

When rotating a key for a service, device, or user, the new certificate must be deployed to relevant parties before the old certificate stops being accepted. Stopping acceptance of the old certificate too early can cause un-updated components to lose connectivity. Continuing to accept the old certificate too long allows the old key to remain usable unnecessarily.

A **certificate overlap period** is a policy-governed window during which the old and new certificates coexist and are accepted by relevant parties to facilitate phased transition. This window supports key rotation and new certificate rollout without forcing all components to switch simultaneously. It requires a clear start point, end condition, scope, and monitoring mechanism.

This content applies to certificate and key management in PKI generally, independent of programming language or deployment platform.

## 1. Distinguishing Certificate Replacement, Key Rotation, and Overlap Periods

An X.509 certificate binds an identity to a public key and contains attributes such as validity period, intended usage, and issuer details. When a certificate nears expiration, an organization can issue a new certificate. However, two cases must be distinguished:

- **Renewing a certificate while keeping the key pair:** a new certificate is issued with the old public key. This updates validity dates or certificate attributes, yet does not eliminate risk if the old private key was exposed.
- **Rotating keys and issuing a new certificate:** generating a new key pair, proving control of the new key, and applying for a new certificate containing the new public key. This truly replaces the old key.

In this lesson, key rotation is the focus. Old and new certificates may have overlapping validity windows, yet must bind to two separate key pairs. Old and new private keys must be managed separately; never copy the old private key into the new key's storage location to shortcut transition steps.

Nor is an overlap period simply two certificates having overlapping `Not Before`/`Not After` dates. It also depends on whether verifiers accept both certificates, whether trust chains are valid, whether identities match, whether revocation status complies with policy, and whether consuming components have switched to the new key.

## 2. Why Is an Overlap Period Needed?

In a real-world system, a certificate may be used by many components: servers, clients, load balancers, gateways, devices, partner services, monitoring systems, or independent verification components. These components are not necessarily updated simultaneously.

An overlap period helps:

- **Roll out in batches:** one group of components can switch to the new certificate while another group still uses the old certificate.
- **Avoid outages from slow propagation:** remote components, infrequently connected devices, or external partners get extra time to receive and install the new certificate.
- **Verify real operations:** the organization can validate the new certificate, trust chain, and post-cutover transactions before retiring the old certificate.
- **Provide time to resolve errors:** if the new certificate is not yet accepted by a party, operations can remediate while the old certificate remains accepted, provided the old key has not been compromised.
- **Avoid big-bang cutovers:** reduces risk when multiple components depend on the same identity or certificate chain.

An overlap period is not an end in itself. It is a time-bounded transition mechanism. Without an end condition, the old certificate can remain accepted after all components have switched, expanding the risk surface.

## 3. Types of Overlap to Distinguish

During a key rotation, multiple layers of overlap may exist. They relate to one another yet solve different problems.

| Overlap type | Description | Purpose |
|---|---|---|
| Certificate validity overlap | Validity periods of old and new certificates overlap | Provides transition time before the old certificate expires |
| Deployment overlap | Some components use the new certificate while others temporarily use the old one | Rolls out in batches and avoids simultaneous cutover |
| Acceptance overlap | Verifiers temporarily accept both old and new identities/certificates per policy | Allows parties not updated at the exact same time to keep connecting |
| Trust chain overlap | Trust store can validate both the old CA path and new CA path | Supports intermediate CA or trust anchor migration |
| Active session overlap | Sessions established with the old certificate persist while new connections use the new certificate | Avoids cutting off active sessions and permits controlled termination |

Validity overlap does not automatically create acceptance overlap. For example, the new certificate may be within its validity dates yet a partner does not trust its issuing CA, or the partner's allowlist does not yet contain the new fingerprint. Conversely, a party may have installed the new certificate while the service has not yet switched to presenting it.

## 4. Timeline Milestones in a Key Rotation

A transition wave can be divided into the following phases:

```text
T0                T1                 T2                  T3
|-----------------|------------------|-------------------|
Issue new cert    Phased rollout     Confirm convergence Retire old cert
                  Some use new       All use new         Revoke/remove per policy

Old cert:      [===========================]
New cert:            [===============================]
                    ^ overlap start time
```

- **T0 – Prepare and issue new:** generate the new key, verify request authority, perform proof of possession, check identity, and receive the new certificate.
- **T1 – Begin rollout:** distribute the new certificate and key to a batch of components; confirm verifiers accept the new certificate.
- **T2 – Convergence:** transition remaining components, confirm new sessions and transactions no longer depend on the old certificate, and handle caches and offline devices.
- **T3 – End overlap:** stop using the old certificate, revoke or remove it per policy, update repositories, and complete auditing.

These milestones form a planning framework. In practice, multiple rollout waves or separate verification phases may be needed for different partner groups. Overlap should not be ended merely because the new certificate was issued or installed on one server.

## 5. Determining the Length of the Overlap Period

No single fixed number fits every system. The overlap period must be long enough to complete distribution, updates, verification, and error handling, yet no longer than necessary so the old key does not remain accepted needlessly.

Factors to consider:

1. **Distribution time:** how long does it take for the new certificate to reach all servers, devices, partners, and operating regions?
2. **Connection cadence:** are there devices that connect only periodically or can remain offline for extended periods?
3. **Configuration change time:** how long do verifiers need to update trust stores, allowlists, identity mappings, or certificate fingerprints?
4. **Active sessions:** what are the lifetimes or re-authentication mechanisms of sessions established before the certificate change?
5. **Caching and propagation delay:** are certificates, chains, revocation status, or configs cached across multiple tiers?
6. **Clock skew:** can devices evaluate validity dates differently due to inaccurate clocks?
7. **Observation and remediation time:** how long is needed to confirm stable operation and fix rollout bugs?
8. **Policy limits:** are there maximum lifetime limits, CA requirements, standards, or relying-party constraints?

The overlap period should be calculated from the longest transition time among managed component groups, plus a reasonable buffer for errors and latency. Base it on real distribution and recovery metrics rather than picking an arbitrary duration purely for convenience.

At the same time, start renewal early enough that the new certificate is issued and tested before entering the transition phase. An overlap period cannot compensate for starting the reissuance workflow too late.

## 6. Key Rotation and Controlled Rollout Workflow

A general workflow can include the following steps:

### Step 1: Inventory Dependencies

Identify every place using the old certificate and all parties verifying it. The inventory should record owner, role, location, dependent partners, distribution method, connection schedule, and certificate checking mechanism. Know which components verify CA chains, which check fingerprints, and which map identities from Subject or SAN.

### Step 2: Generate New Key and Request Certificate Issuance

Generate a new key pair at the location suited to the consuming subject. Protect the private key per policy, restrict access permissions, and never transfer private keys over certificate distribution channels. Create a certificate request, prove control of the new key, and verify identity and request authority.

### Step 3: Validate the New Certificate Prior to Deployment

Verify CA signature, trust chain, validity period, Subject/SAN, Key Usage, Extended Key Usage, algorithm, and related constraints. Test whether the new certificate will be accepted by relying parties for the intended role. If the system uses allowlists or pinning, update them via an approved workflow.

### Step 4: Distribute and Install in Batches

Deploy the new certificate to a test group first. Confirm the corresponding private key is present at the exact usage point and not confused with the old key. Then expand batch by batch, recording certificate versions and deployment status of each component.

### Step 5: Shift Traffic and Verify

Direct new connections to use the new certificate. Check both one-way and mutual authentication if the system uses mTLS. Monitor handshake failures, chain validation failures, name errors, authorization errors, certificate loading errors, and signs of components still using the old certificate.

### Step 6: Confirm Zero Remaining Dependence on the Old Certificate

Check component inventories, partners, long-lived sessions, caches, offline devices, and recovery systems. Obtain evidence that every required party has transitioned or has an approved plan for any party unable to update yet.

### Step 7: End the Overlap

Retire the old certificate, revoke it if required by policy, update status and repositories, remove old configurations, and confirm verifiers no longer accept the old key. Record the timestamp, reason, and approver.

## 7. Managing Overlap When Changing CAs or Trust Chains

Rotating an end-entity certificate's key differs from changing an intermediate CA or trust anchor. When changing a CA, verifiers must be able to build the new trust path before new end-entity certificates see widespread use.

A CA migration sequence typically requires:

1. Preparing the new CA and checking policy, signing-key protection, Basic Constraints, Key Usage, path length constraints, and related attributes.
2. Distributing the new CA certificate or new trust anchor to verifiers via a trusted administrative channel.
3. Confirming parties can build and validate the new path.
4. Starting to issue end-entity certificates from the new CA and rolling them out in batches.
5. Maintaining validation capability for the old path while old end-entity certificates remain in use, if policy permits.
6. After transition finishes, removing the old trust anchor or CA per plan and confirming no dependent certificates remain.

Do not delete the old trust anchor the moment the new CA is created. End-entity certificates still in use under the old CA may lose their trust path. Conversely, do not keep the old CA indefinitely after migration, as that maintains an unnecessary root of trust.

If multiple paths exist due to cross-signing, test every path a verifier might select. Simply installing the new CA certificate on the server does not guarantee verifiers already trust the new CA.

## 8. Handling Identity and Acceptance Policy During Overlap

While old and new certificates coexist, two different public keys may represent the same subject. Policy must define how both certificates map to the same identity during transition, if business needs require it.

Points to check:

- **Subject and SAN:** do identity attributes stay unchanged, and are they re-verified per policy?
- **Certificate fingerprint:** if verifiers pin by fingerprint, update for the new certificate and set a clear expiration for the old fingerprint.
- **Identity mapping:** if systems rely on serial number, issuer, subject, or other attributes, confirm identification rules do not mistake old and new certificates for two unrelated subjects.
- **Access permissions:** authenticating a new certificate should not automatically alter the subject's permissions. Authorization must continue relying on separate policy.
- **Allowlists and denylists:** update with accurate scope, control, and auditing; avoid leaving an old certificate in an allowlist after overlap ends.

Concurrent acceptance of two certificates must be restricted to the exact subject, purpose, and time window. Never relax chain, identity, or usage validation merely to make transition easier.

## 9. Monitoring, Controls, and Exit Criteria

During the overlap period, operations need metrics showing how far transition has progressed. Metrics may include:

- Percentage of components that have installed and are actively using the new certificate.
- Number of new connections still authenticating with the old certificate.
- Number of partners or devices that have not yet confirmed update.
- Count of new-certificate validation errors by cause: chain, validity, name, purpose, revocation status, or pinning.
- Number of sessions still using the old certificate and their remaining lifetimes.
- Time elapsed from distributing the new certificate until components confirm operation.
- Number of approved exceptions and each exception's expiration date.

Before starting, define measurable exit criteria. For example: all in-scope components have switched to the new certificate; critical partners have confirmed; zero new transactions use the old certificate over an appropriate observation window; old sessions have ended; and plans for offline devices are completed or approved.

Do not rely solely on seeing no errors in logs. Confirm logs cover sufficient components and verifiers. A system that does not record the fingerprint or serial of the active certificate may lack sufficient evidence to conclude transition is complete.

## 10. Rollback and Incident Handling

During a normal key rotation, rollback may permit reverting to the old certificate if that certificate remains valid, the old private key is uncompromised, and policy permits. However, rollback must be time-bounded and approved; otherwise, it can push the system back into indefinite dependence on the old key.

If the old private key is suspected or confirmed exposed, never maintain overlap merely to preserve rollback capability to that key. Instead, prioritize isolating or stopping acceptance of the old certificate, revoking per policy, issuing and deploying a new key, and using an alternate fallback mechanism to sustain service. Security of a compromised identity outweighs keeping a rollback path via the leaked key itself.

The response plan must define:

- Who holds authority to order emergency rejection of the old certificate?
- How revocation status or rejection config is distributed to verifiers?
- Whether cutover can move to a backup certificate independent of the old key?
- How to confirm all endpoints have stopped using the affected key?
- What evidence must be retained for audit and incident investigation?

## 11. Common Mistakes

| Mistake | Consequence | Control |
|---|---|---|
| Issuing the new certificate then immediately revoking the old one | Un-updated components may lose connectivity | Roll out in batches and end overlap only once criteria are met |
| Leaving both certificates accepted indefinitely | Old key remains usable | Set end dates and owners on exceptions |
| Checking only certificate expiration | Misses chain, identity, purpose, or pinning failures | Validate all verification conditions at every relevant party |
| Issuing a new certificate while keeping a compromised old key | Fails to eliminate key risk | Generate a new key pair and handle the old key per incident workflow |
| Updating servers while forgetting partners or offline devices | Some connections still fail when the old certificate expires | Maintain dependency inventory and confirm updates per group |
| Removing the old CA before all dependent certificates transition | Old path is no longer trusted | Migrate trust stores in phases and test new/old paths |
| Failing to record active serials or fingerprints | Hard to prove transition finished | Monitor certificate identities at endpoints and retain history |
| Rolling back to a compromised key | Restores attacker capability | Use an independent backup option and stop accepting the leaked key |

## 12. Recommended Test Cases

| Case | Outcome to confirm |
|---|---|
| Old and new certificates both valid during transition | Permitted parties accept both per policy and identity |
| One component switched to new certificate while another still uses old | Inter-component connectivity continues working per transition design |
| New certificate has unsuitable chain or EKU | Rejected even though the old certificate remains valid |
| New certificate installed but fingerprint not yet updated at verifier | Error is detected with clear remediation path |
| Session established with old certificate still active when rotation starts | Session handled per lifetime and re-authentication policy |
| Offline device returns after most of the system has transitioned | Device updates or re-enrolls per defined recovery workflow |
| New CA distributed before issuing new end-entity certificates | Verifier builds and validates the new path |
| Old trust anchor removed while dependent certificates remain | Testing must detect the old path is no longer accepted |
| Old certificate expires or is revoked after transition | No new connections accepted with the old certificate per policy |
| Old key confirmed compromised during overlap period | Emergency workflow stops accepting the old key; no rollback to that key |
| A party fails to finish updating by the end deadline | Alert triggers with approved exception decision or remediation plan |

Test both happy paths and failure cases involving distribution failures, validation errors, connection loss, clock skew, and rollback. Testing must confirm not only that the new certificate is accepted, but also that the old certificate stops being accepted on time.

## 13. Pre-Overlap-Closure Checklist

- [ ] Identified all services, devices, partners, and verification components depending on the old certificate.
- [ ] New key is a distinct key pair, generated and protected per policy.
- [ ] New certificate verified for chain, identity, validity period, purpose, and status.
- [ ] Verifiers accept the new certificate, including updated trust stores or pins if applicable.
- [ ] Component groups have transitioned with deployment evidence.
- [ ] Old sessions, caches, and offline devices have been addressed.
- [ ] Zero new transactions rely on the old certificate over the defined observation window.
- [ ] Approvals and specific deadlines exist for any remaining exceptions.
- [ ] Old certificate revoked or stopped from acceptance per policy.
- [ ] Verified verifiers no longer trust or use the old key outside permitted scope.
- [ ] Logs, serials, fingerprints, and transition decisions saved for audit.

## Key Takeaways

- An overlap period allows old and new certificates to coexist during a controlled transition window.
- True key rotation requires a new key pair; issuing a new certificate with the old key does not remove key-compromise risk.
- Overlap duration must reflect distribution time, update timelines, active sessions, offline devices, monitoring, and recovery capability.
- Validity, deployment, acceptance, and trust chain overlap are distinct aspects; verify each one.
- End overlap only once dependent parties have transitioned with evidence; never keep the old certificate accepted indefinitely.
- If the old key is compromised, stop accepting it and use an independent recovery path rather than maintaining rollback to the leaked key.

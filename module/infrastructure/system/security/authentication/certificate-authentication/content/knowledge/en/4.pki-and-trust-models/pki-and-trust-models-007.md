# CA Separation of Duties and Offline Root CA Protection

In Public Key Infrastructure (PKI), the root CA is the starting point of one or more trust paths. If the root CA's private key is compromised, an attacker can create forged intermediate CA certificates and thereby issue certificates for identities outside the organization's control. Therefore, a secure PKI design minimizes use of the root key, keeps the root CA offline, and delegates day-to-day certificate issuance to intermediate CAs.

Protecting a root CA means more than turning off network connectivity. The organization must also enforce separation of duties, multi-person control when using keys, protection of hardware and backups, logging of critical operational sessions, and recovery and key rotation plans. These measures reduce the chance that a single individual, single account, or single system incident can unilaterally wield the authority of the root CA.

## 1. Why Must the Root CA Be Protected with Exceptional Rigor?

The root CA is the PKI's trust anchor. Verifying parties are configured to trust the root CA's public key, directly or through a trust store managed by the organization. The root CA typically signs certificates for several intermediate CAs; those intermediate CAs in turn issue certificates for servers, users, devices, or services.

~~~text
Trust stores of verifying parties
             |
             v
          Root CA
      (private key protected
        offline)
             |
             | signs CA certificates
             v
     Intermediate CA
       (operated under
        control)
             |
             | issues
             v
 User, server, and device
       certificates
~~~

The root CA's private key wields immense authority because its signature can establish a new intermediate CA within the trust path. If this key is exposed, consequences can cascade to all systems, devices, and identities trusting that root CA.

Risks when a root CA is operated routinely on an online system include:

- An exploited network service could create an avenue to access the key or signing function.
- Stolen administrative credentials could be used to request unauthorized certificate issuance.
- Malware or misconfiguration could affect the CA server.
- One person holding excessive privileges could create, approve, and issue a certificate without independent oversight.
- High-frequency issuance operations increase how often the root key must be brought into active use.

Reducing usage frequency of the root key and isolating it from online systems narrows the attack surface. This is why the offline root CA and online intermediate CA model is widely used.

## 2. What Does an Offline Root CA Mean?

An offline root CA is a CA whose private key and signing execution environment are kept isolated from routine operational networks. The hardware holding the root key is brought into use only during planned operational sessions involving authorized personnel and controlled procedures.

"Offline" does not mean the root certificate is undistributed or unreadable. The root certificate contains the public key and may be distributed to verifying parties via a trusted administrative channel. What must be isolated is the **root CA's private key and the ability to invoke that key**.

An offline root CA is typically used to:

- Initialize and sign certificates for intermediate CAs.
- Re-sign or replace intermediate CA certificates when needed.
- Perform high-level PKI governance actions such as key rotation or hierarchy changes.
- Publish revocation information pertaining to certificates managed by the root CA, per policy and operational schedule.

The root CA generally does not directly issue server, user, or device certificates in day-to-day operations. Those requests are handled by intermediate CAs suited to the authorized scope, policy, and purpose.

### Distinguishing Three Components

| Component | Role | Typical Connectivity Level |
|---|---|---|
| Root CA | Trust anchor; signs and manages subordinate CAs | Offline, active only during controlled sessions |
| Intermediate/Issuing CA | Issues, renews, and revokes leaf certificates | Can be online within a protected environment |
| Registration Authority (RA) or verification unit | Receives and verifies identity and certificate request eligibility | Connected to issuance workflow but does not need the root CA private key |

Intermediate CAs remain critical components and require strict protection. Keeping the root CA offline does not render an intermediate CA harmless; if an intermediate CA's private key is compromised, an attacker can issue forged certificates within the scope of authority granted to that CA.

## 3. Separation of Duties in PKI Operations

Separation of duties is the principle of dividing sensitive privileges across multiple independent roles. No single individual should unilaterally control the entire workflow from creating a request, verifying, approving, using the key, to checking results.

Example roles:

| Role | Primary Responsibilities | Privileges That Should Be Restricted |
|---|---|---|
| PKI Owner | Approves policy, scope, and risk tolerance | Does not implicitly hold key operation privileges |
| CA Operator | Executes CA procedures per approval | Cannot self-approve requests they created |
| Key Custodian or Security Officer | Controls access to key protection devices and recovery material | Cannot unilaterally alter certificate issuance policies |
| Verifier / RA | Verifies identity and request basis | Cannot self-sign certificates unless explicitly assigned that role |
| Approver | Authorizes high-impact operations | Cannot both execute and verify the same operation |
| Auditor | Reviews records, logs, and execution evidence | Read-only access to audit data; no signing privileges |

Depending on organization size, one person may hold multiple routine operational roles. However, high-risk actions such as opening the root CA device, activating keys, recovering keys, changing policy, or signing intermediate CA certificates require independent oversight.

### Two-Person Principle and Multi-Person Control

The two-person control principle requires at least two authorized individuals to jointly participate in or supervise a critical operation. A stronger model is M-of-N threshold control:

- N designated individuals hold separate privilege shares or activation materials.
- At least M of those individuals must participate together to perform the operation.
- No single person holds enough information or authority to activate the entire key alone.

For example, an organization may designate five individuals holding separate activation shares and require three of them present to unlock the root CA. The values M and N must be chosen based on risk level, personnel availability, and recovery requirements.

Multi-person control can be enforced via key protection device quorum mechanisms, threshold secret sharing, or physical procedures with independent control components. One should not merely have two people watch a single screen if one account can still execute the entire action independently.

## 4. Separating Approval Authority from Key Usage Authority

An intermediate CA certificate issuance workflow can be separated into steps:

1. The requesting unit defines the need, scope, and lifetime of the intermediate CA.
2. The RA or verification unit checks the identity, purpose, and authority of the requesting unit.
3. An authorized approver approves creating the intermediate CA and its certificate constraints.
4. The root CA operator checks the approved request, verifies the public key data, and performs signing during a planned operational session.
5. An independent reviewer verifies the resulting certificate, extensions, validity period, chain, and handover records.
6. The intermediate CA certificate is distributed via an approved channel; the root CA private key is returned to secure storage.

This workflow creates multiple checkpoints. The requester cannot grant themselves authority; the operator cannot approve their own need; the reviewer can catch errors before the certificate enters production.

Separation must be enforced in system permissions and actual procedures. If the same administrative account can modify approval records, alter policies, and activate keys, role separation on paper delivers no real control.

## 5. Conducting a Root CA Operational Session

Because an offline root CA is used only during planned windows, each operational run should be treated as a controlled business session (key ceremony). The session must have a defined objective, approved participants, inventoried equipment, and recorded evidence.

### Before the Session

- Submit a request detailing purpose, certificates, or operations to perform.
- Approve the request per policy and identify participants.
- Verify each participant's identity, role, and authorization.
- Prepare the offline environment, equipment, authentication materials, and authorized storage media.
- Inspect physical condition, tamper seals, and equipment custody records.
- Confirm system time, algorithm policies, certificate templates, and required parameters.
- Prepare recording forms and contingency steps if the session must be aborted.

### During the Session

- Record participants and verify quorum requirements are met.
- Inspect equipment and environment prior to use.
- Connect only the media required for the approved operation.
- Execute key generation or signing strictly within the approved request scope.
- Never copy private keys onto unauthorized media.
- Log operation audit trails, input data, outputs, and executing personnel.
- Independently verify the newly created certificate or output before closing.

### After the Session

- Return the CA equipment to its offline state and secure storage.
- Collect or inventory temporary media, exports, and documents used during the session.
- Re-seal equipment or materials according to procedure.
- Reconcile outputs against the approved request.
- Complete minutes, archive logs, and document any deviations.
- Distribute public certificates through approved channels; never distribute the root CA private key.

A session must be aborted if required controllers are missing, seals mismatch, equipment shows signs of tampering, request data is incorrect, or actions exceed the approved scope. Control conditions must never be bypassed merely to finish work on schedule.

## 6. Protecting the Root CA Private Key

The root CA private key must be protected both in use and at rest. Controls should match the sensitivity of the PKI and the organization's operational capability.

### Key Protection Devices

Keys can be generated and stored inside specialized key protection hardware such as an HSM. Suitable devices can restrict private key export, require multi-person operational approval, and log usage activities. Using an HSM does not automatically guarantee security: configuration, administration, firmware, physical controls, accounts, and recovery workflows still require protection.

If an HSM is not used, the organization must carefully evaluate where keys are generated and stored, how key material is encrypted, access permissions, copy resistance, and usage workflows. Private keys must not be stored as ordinary files on network-connected devices.

### Physical Controls

- House root CA equipment inside an access-controlled area.
- Restrict access to an approved personnel roster.
- Use tamper-evident seals and record seal serial numbers.
- Maintain custody controls when transporting equipment or key material.
- Log cabinet openings, handovers, inventories, and storage state changes.
- Protect the area against environmental hazards such as fire, flooding, power loss, and unauthorized entry.

### Environment Isolation

Root CA equipment should operate in a dedicated offline environment. Inputs and outputs must be transferred via inspected media with verified provenance and scanned or verified under appropriate procedures. Never connect root equipment directly to the corporate network or Internet solely for data transfer convenience.

Being offline does not eliminate all risk. Removable media, backups, management equipment, and personnel can still introduce malicious data or expose sensitive materials. Controls must therefore encompass the entire data exchange workflow.

## 7. Root CA Key Backup and Recovery

The root CA must be protected against two scenarios: key theft and key loss or unavailability. If the private key is lost completely, the organization may lose the ability to sign new intermediate CA certificates, replace certificates, or execute critical governance actions. If a backup is exposed, an attacker can gain authority equivalent to the root key.

A backup policy must define:

- Whether key backup is needed or whether devices use secure internal recovery mechanisms.
- How backups are encrypted or protected.
- Who is authorized to create, transport, store, and restore copies.
- Whether M-of-N threshold secret sharing is required.
- How copies are stored at independent, controlled locations.
- Frequency of recovery testing and how results are recorded.

Example of a backup control model:

~~~text
Root CA key / recovery material
              |
              v
       Protected by encryption
       and access controls
              |
              v
     Split activation shares
          M-of-N
       /    |    \
      v     v     v
  Person A Person B Person C
       \    |    /
        quorum required
        for recovery
              |
              v
     Secure storage vault
     at controlled location
~~~

One person must never hold all backups, passwords, and unlock materials. Backups should be stored at secure locations independent of the primary equipment so a single site incident cannot destroy both primary and backup copies simultaneously.

Recovery must be tested on schedule. An untested backup may prove unusable when needed. Testing must take place in a controlled environment with witnesses, logging, and safeguards ensuring no unmanaged extra key copy is inadvertently created.

## 8. Certificate Management and Operations While Root CA Is Offline

After the root CA signs intermediate CA certificates, most daily issuance is carried out by intermediate CAs. The root CA can remain offline for extended periods.

The organization must clearly manage:

- Which intermediate CA certificates were signed by the root CA.
- Scope, lifetime, purpose, and issuance constraints of each intermediate CA.
- When intermediate CA certificates expire or require replacement.
- Procedures to revoke an intermediate CA certificate if its key is compromised or it violates policy.
- How the root certificate and trust anchor updates are distributed to verifying parties.
- How revocation status is published for certificates under root CA authority, per policy and operational schedule.

Root certificates usually carry longer lifetimes than leaf and intermediate certificates, yet long lifetimes heighten the importance of key rotation and trust anchor transition planning. Organizations must plan ahead before the root CA or root key expires rather than waiting until trust paths break.

An offline root CA may still need periodic sessions such as signing revocation updates or signing replacement intermediate CA certificates. These activities must follow an operational calendar and controlled workflow rather than establishing permanent network connectivity for convenience.

## 9. Incident Handling and Intermediate CA Revocation

If an intermediate CA private key is discovered compromised, the organization must assess which certificates may have been issued without authorization and execute an incident response plan:

1. Isolate the affected intermediate CA and halt unnecessary signing operations.
2. Determine the scope, timeframe, and indicators of unauthorized key usage.
3. Notify PKI owners and impacted stakeholders per incident procedures.
4. Use a controlled workflow for the authoritative CA to revoke the intermediate CA certificate.
5. Issue a new intermediate CA with a new key and appropriate constraints.
6. Update CRL or corresponding status mechanisms, distribute changes, and verify relying parties receive the update.
7. Review end-entity certificates, identities, access permissions, and related events.
8. Complete reporting, preserve evidence, and update controls.

If the root CA private key is suspected compromised, the incident severity is far higher. The organization must activate its trust anchor response plan, assess trust across all dependent systems, coordinate trust store updates, and potentially deploy a new root CA. Revoking a root certificate is not as simple as revoking an end-entity certificate because the root CA is usually a directly configured trust anchor; replacement plans must be prepared in advance.

One must never merely swap certificate files on the CA server and consider the incident closed. Verifying parties may still trust the old root or old intermediate certificate. Remediation must include updating trust across all relevant systems.

## 10. Trade-offs of the Offline Root CA Model

The offline model strengthens root key protection but introduces operational costs:

| Benefit | Trade-off |
|---|---|
| Reduces exposure of the root key from routine networks | Each signing requires scheduling and running an operational session |
| Reduces usage frequency of the highest-privilege key | Re-issuing or replacing intermediate CA certificates can take longer |
| Separates daily issuance from the root CA | Requires managing multiple CAs, certificates, and trust paths |
| Limits ability of an online account to compromise the root CA | Requires operator training, physical controls, and thorough documentation |
| Enables multi-person control for root operations | Quorums and recovery workflows add complexity |

A sound design balances security with operability. A root CA should not be moved online simply because offline workflows were poorly organized; instead, improve operational scheduling, documentation preparation, role assignment, and recovery mechanisms.

## 11. Illustrative Scenario: Organization Operating an Internal PKI

An organization has many services, devices, and users requiring mutual authentication. It establishes an offline root CA and two intermediate CAs:

- The first intermediate CA issues certificates for servers and services.
- The second intermediate CA issues certificates for managed users and devices.

When a new intermediate CA is needed for a dedicated scope:

1. The responsible unit submits a request explaining scope and rationale.
2. The security team verifies the need, evaluates issuance constraints, and approves.
3. The operations team prepares a root CA session, verifying quorum per control rules.
4. The new intermediate CA's public key is verified, and its CA certificate is signed using the root private key inside the offline environment.
5. An independent reviewer verifies signature, Basic Constraints, Key Usage, validity period, names, and constraints on the certificate.
6. The intermediate CA certificate is distributed; root equipment is shut down and returned to vault storage.
7. The new intermediate CA enters service under approved authority and receives dedicated monitoring.

If an intermediate CA issues out-of-scope certificates, the organization can revoke and replace that CA certificate without necessarily replacing the root CA. This is a key benefit of hierarchy: containing incident blast radius to the compromised CA's scope, provided the root key remains protected.

## 12. Root CA Protection Evaluation Checklist

- [ ] The root CA private key is kept offline and used only with an approved request.
- [ ] The root CA issues certificates only to subordinate CAs and performs required governance operations.
- [ ] Intermediate CAs have clearly defined scope, lifetime, and intended usage.
- [ ] Request, verification, approval, operation, and review privileges are separated.
- [ ] Sensitive operations require two-person control or quorum per policy.
- [ ] Keys are generated and stored in an appropriately controlled device or environment.
- [ ] Facilities, devices, tamper seals, and storage media are inventoried.
- [ ] Data entering/leaving the offline environment has verified provenance and inspection procedures.
- [ ] Backups are protected, split by access shares, and stored at independent locations.
- [ ] Recovery capability is tested and documented.
- [ ] Each operational session has an objective, participant roster, minutes, and verification results.
- [ ] Plans exist for root key rotation, intermediate certificate replacement, and trust anchor updates.
- [ ] Procedures exist for suspected compromise of intermediate or root keys.
- [ ] Dependent parties can receive and apply revocation information or trust changes.

Separating duties and keeping the root CA offline constrain the root key's power, reduce the risk of an online incident impacting the entire PKI, and establish auditable control evidence for critical operations. The model's effectiveness relies on consistent execution of authorization separation, key protection, operations, backups, auditing, and recovery procedures.

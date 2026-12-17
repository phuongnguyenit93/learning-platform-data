# Least Privilege Access, Non-Exportable Keys, and Key Operation Auditing

A private key is a secret component that enables a subject to sign data, decrypt information, or perform other cryptographic operations. If a key is copied or used without authorization, an attacker can impersonate the subject, access data, or undermine the trust provided by digital certificates. Consequently, protecting a private key requires controlling **who can request key usage**, **which operations are permitted**, **whether the key can leave the protection boundary**, and **whether every use is logged and audited**.

Three closely related principles apply:

- **Least privilege access:** each person, service, or device holds only the permissions required for its assigned task.
- **Non-exportable keys:** the private key stays within a protected storage or processing boundary; the usage interface executes authorized operations without returning the private key outside.
- **Key operation auditing:** record who or which component requested what operation, with which key, when, with what outcome, and under which policy.

No single principle protects a key on its own. A non-exportable key can still be abused through a service granted overly broad signing permissions; least privilege can be bypassed if an administrative account is compromised; logs are only useful when protected and monitored. This lesson shows how to combine these three principles into a unified control model, independent of programming language and platform.

## 1. Identifying Assets to Protect and Permitted Operations

Before granting access, you must know which keys are managed, which subjects they belong to, and what purposes they are permitted for. Not all private keys should be treated as assets of equal risk.

Examples of key types:

| Key Type | Common Purpose | Impact if Abused |
|---|---|---|
| CA certificate signing key | Sign certificates for other subjects | Can forge identities within the CA's scope |
| Service signing key | Sign messages or transaction data | Can impersonate the service or generate unauthorized data |
| Device authentication key | Prove device identity | Can impersonate the device to relying systems |
| Data decryption key | Unlock protected data | Can expose sensitive data |
| Session establishment or data protection key | Participate in protocol cryptographic flows | Can compromise session confidentiality or integrity |

For each key, define at a minimum:

- Business owner and technical custodian.
- Identities or service groups permitted to request usage.
- Intended purpose and permitted operations.
- Sensitivity level, blast radius, and operational lifetime.
- Where the key is generated, where it is stored, and its protection mechanism.
- Procedures for granting access, revoking access, rotating, and handling incidents.

A CA certificate signing key carries vastly different authority than a key used to sign a routine record. Policies must reflect this level of impact instead of granting identical permissions to every key.

## 2. Least Privilege Access for Key Operations

The principle of least privilege requires that each identity receive only the permissions needed to perform its work within an approved scope. For private keys, permission assignment must go beyond a binary "can access key or not" question.

A sound policy distinguishes:

1. Who can view the key's identifying metadata and status?
2. Who can request signing, decryption, or specific cryptographic operations?
3. Who can generate new keys or register keys into the protected store?
4. Who can modify policies, assign permissions, or disable the key?
5. Who can back up, recover, replace, or delete the key?
6. Who can view audit logs and approve exceptions?

These permissions should be granted separately. Someone permitted to use a key to sign data does not implicitly need permission to export the key, change policies, or delete the key. An auditor needs to read logs without needing permission to perform signing operations.

### Role- and Identity-Based Authorization

Managed individual, service, device, or role identities can be used to identify requesters. Each request should tie to a verifiable identity and an approved purpose.

| Role or Identity | Permissions That May Be Granted | Permissions to Separate |
|---|---|---|
| Transaction signing service | Request signing for an assigned key and permitted data format | Export key, generate CA keys, modify policies |
| Device authentication service | Perform proof-of-possession operations | Decrypt unrelated data or sign on behalf of other services |
| Key store administrator | Manage lifecycle, configuration, and status per approval | Self-approve and self-execute sensitive operations |
| Approver | Approve privileged or recovery requests | Directly retrieve the private key |
| Auditor | Read logs, reconcile records, and generate reports | Use the key or modify/delete logs |

A service should not share one identity across multiple unrelated applications. If multiple systems share an account or a key, it becomes difficult to attribute which component performed an operation and hard to revoke access for just one component during an incident.

### Operation- and Context-Based Authorization

Key usage permissions should be constrained across multiple dimensions:

- **Operation:** sign only, decrypt only, or execute only a specified function.
- **Target:** process only data belonging to a specific service, device group, or business scope.
- **Purpose:** use only for authentication, transaction signing, or the purpose recorded in the key profile.
- **Time:** temporary time-bound permissions that automatically expire after the task.
- **Context:** requests originating from an approved identity, environment, and workflow.
- **Usage limits:** call count, rate, or operation quotas commensurate with risk.

For example, a payment service should only be permitted to request signing of transaction payloads in a defined format using its own key. It does not need permission to sign certificates, decrypt data archives, or use another service's key.

## 3. What Is a Non-Exportable Key?

A non-exportable key is a private key generated or imported into a protected boundary and configured so its private key value cannot be extracted through standard interfaces. Callers send operation requests to the protected boundary; the boundary executes the operation internally and returns only the result, such as a digital signature.

~~~text
Application or Service
          |
          | operation request + data
          v
    Key Usage Interface
          |
          v
  Key Protection Boundary
  +---------------------+
  | Non-exportable      |
  | private key         |
  |                     |
  | Execute operation   |
  +---------------------+
          |
          | return result only
          v
Application or Service
~~~

The core concept is that callers can utilize cryptographic functionality without reading or copying the private key. For example, an application submits data to be signed and receives the signature; the private key value remains inside the protection boundary.

### Non-Exportable Does Not Mean Unusable

A non-exportable key can still perform operations allowed by policy. This is the intended design: systems need to use the key without allowing it to be copied.

Therefore, distinguish between:

- **Key export:** extracting the private key value out of the protection boundary for storage or use elsewhere.
- **Key usage:** asking the protection boundary to perform an operation with the key and return the result.
- **Key management:** creating, setting attributes, changing status, revoking, or deleting keys according to granted permissions.

A key may be non-exportable yet still be abused if an attacker controls an application or identity allowed to invoke signing. Thus, protecting usage is as important as protecting export.

## 4. Environments Capable of Protecting Keys

Private keys can be protected using several mechanisms depending on sensitivity, performance requirements, and operational capabilities:

| Mechanism | Protection Approach | Aspects to Evaluate |
|---|---|---|
| Dedicated key protection hardware (HSM) | Generate, store, and execute key operations inside purpose-built security hardware | Certifications, configuration, physical controls, governance, and recovery |
| On-device security hardware | Retain keys in hardware bound to the device or platform | Trust model, extraction resistance, and lifecycle support |
| Protected execution environment | Restrict access to data and operations inside an isolated execution enclave | Protection boundaries, patching, configuration, and threat model |
| Encrypted key store | Encrypt keys at rest and control unlocking | Protection key storage, access control, backups, and copy resistance |

Not all mechanisms provide the same level of assurance. A system claiming to support "non-exportable" does not automatically prove resistance against every form of attack. Documentation, certifications, implementation details, and specific threat models must be evaluated.

### Generating Keys Inside the Protection Boundary

Whenever possible, generating keys directly inside the protection boundary avoids transporting private keys across another environment. The protection boundary returns the public key or a key identifier for use in certificate requests. The private key stays inside and is invoked via a controlled interface.

If an existing key must be imported, evaluate:

- Where was the key generated and who could access it during generation?
- How was the key protected during transport?
- Is there a secure import mechanism and integrity check?
- Can the key be marked non-exportable immediately upon import?
- Is there audit evidence of origin and executor?

If a key is marked non-exportable only after having existed in plaintext on an unprotected system, the risk of prior copying remains. The key's entire journey must be controlled, not merely its final state in the store.

## 5. Limiting Abuse of Non-Exportable Keys

Keeping a key inside a protection boundary blocks conventional extraction, but does not stop an authorized caller from submitting usage requests. A compromised application can send technically valid signing requests that violate business intent.

Mitigation measures:

- Allow only authenticated identities to invoke key operations.
- Bind the key to a specific purpose and operation type.
- Validate payload data or context before allowing signing, if policy can define them.
- Limit usage counts or request rates based on risk.
- Require additional approval for high-impact operations.
- Isolate keys by service and business scope to limit blast radius.
- Maintain the ability to disable the key or caller identity when anomalous behavior is detected.

Access decisions should not rely solely on a key name or a "non-exportable" label. Permissions must be enforced where requests can be controlled and independently audited.

## 6. What Is Key Operation Auditing?

Key operation auditing is the recording of events related to key creation, usage, status changes, authorization, backup, recovery, and deletion. The objective is to answer:

- Who or which component requested the operation?
- What operation was requested?
- Which key was used?
- When and from what context was the request sent?
- Was the request allowed or denied?
- Which policy or approval authorized the operation?
- Were there any preceding configuration or permission changes?

Logs provide evidence for incident investigation, anomaly detection, and demonstrating that controls were enforced. Without trustworthy logs, identifying which key was abused and determining the scope of impact becomes far more difficult.

### Events That Should Be Logged

| Event Category | Example Information to Record |
|---|---|
| Key generation | Key identifier, requesting subject, key type, purpose, storage boundary, and outcome |
| Registration or permission assignment | Authorized identity, permitted operations, approver, and expiration |
| Key usage | Caller identity, key identifier, operation type, timestamp, outcome, and request correlation ID |
| Denied operations | Caller identity, denial reason, unmet policy, and context |
| Policy changes | Before/after values, requester, approver, and timestamp |
| Rotation or replacement | Old/new key identifiers, rationale, transition status, and responsible owner |
| Revocation or deletion | Affected key, rationale, executor, approval, and outcome |
| Backup/recovery | Involved copy, controlled location, participants, and verification results |

Logs must never contain private key values, authentication secrets, or unnecessary sensitive data. To correlate an event with a key, use a key identifier, fingerprint, or suitable reference ID rather than logging secret content.

## 7. Protecting Log Integrity and Auditability

Logs can be deleted, altered, or forged if key operators also have administrative permissions over log storage. Therefore, key usage permissions should be separated from log administration and deletion permissions.

A trustworthy audit system must:

- Record events in a location independent of the component executing key operations.
- Restrict log modification or deletion; prefer append-only storage or tamper-evident mechanisms.
- Synchronize clocks from a managed time source to correlate events.
- Attach request identifiers or correlation IDs to link steps across a transaction.
- Record both successful and denied operations.
- Protect log transport and storage against unauthorized reading or tampering.
- Enforce appropriate retention, backup, and destruction policies.
- Alert if log delivery stops, events are missing, or anomalous configuration changes occur.

~~~text
User / Service
        |
        | operation request
        v
  Authorization Check
        |
        v
  Key Protection Boundary
        |
        +------ operation result -------> Calling Service
        |
        +------ audit events -----------> Independent Log Store
                                                |
                                                v
                                         Monitoring & Alerting
                                                |
                                                v
                                             Auditing
~~~

For high-risk operations, organizations must decide how the system behaves when logging fails. A policy may deny operations if audit evidence cannot be recorded (fail closed). For lower-risk operations, temporary operation might be permitted with alerting and alternative tracing. This decision must be explicitly documented in policy rather than left to individual applications.

## 8. Combining Least Privilege, Non-Exportable Keys, and Auditing

These three principles complement one another:

| Principle | What It Prevents or Supports | Limitation |
|---|---|---|
| Least privilege | Reduces the number of people and services able to request sensitive operations | Authorized accounts can still be compromised |
| Non-exportable keys | Restricts copying the private key outside the protection boundary | Does not prevent operation abuse through a legitimate interface |
| Key operation auditing | Generates evidence, supports detection and investigation | Does not prevent unauthorized actions without preventive controls or alerting |

A design should incorporate all three layers:

1. **Before the operation:** authenticate identity, verify permissions, purpose, context, and approval requirements.
2. **During the operation:** the protection boundary holds the private key and executes only permitted functions.
3. **After the operation:** record the outcome to an independent log, monitor behavior, and alert on deviations.

If one layer fails, the remaining two can still mitigate or expose the impact. However, this should never be used as a reason to omit a control layer.

## 9. Example: A Service Permitted to Sign Only with Its Own Key

An organization operates a service that issues electronic documents. Each service is assigned its own signing key stored in a key protection boundary. The service needs to sign documents without reading the private key.

The workflow can be designed as follows:

1. The service authenticates using its own organization-managed identity.
2. The authorization component verifies that the service may only use the key bound to that identity.
3. Policy confirms the signing operation is permitted for document issuance and that the payload conforms to the expected format.
4. The protection boundary performs the signing operation without exporting the private key.
5. The signature is returned to the service; the private key value never leaves the protection boundary.
6. The system logs the service identity, key identifier, timestamp, transaction ID, outcome, and applied policy.
7. Monitoring tracks signing volume and rate; if spikes or out-of-scope requests occur, it alerts or suspends permissions per policy.

If the service is compromised, an attacker may attempt to submit signing requests under the service's identity. Non-exportability still prevents copying the key, while business-scoped permissions, usage quotas, and anomaly monitoring curb abuse. The organization can revoke the service's permissions, disable the key, or transition to a new key under incident response procedures.

## 10. Rotating, Revoking, and Disabling Usage Permissions

Access permissions and keys must be reviewed throughout their lifecycle. An employee leaving the organization, a service being decommissioned, or a component being compromised can render old permissions invalid.

Activities requiring defined procedures:

- **Granting permissions:** document identity, key, operations, purpose, approver, and duration.
- **Permission reviews:** periodically check whether permissions are still required; remove unused permissions.
- **Revoking permissions:** disable identities, credentials, or operation-calling permissions when no longer needed or during an incident.
- **Key rotation:** generate a new key, issue a new certificate if required, transition services, and verify operation before retiring the old key.
- **Certificate revocation:** publish revocation status to verifying parties per policy.
- **Key deletion:** delete only after confirming no valid need remains, retention requirements are met, and proper approval is obtained.

Key deletion can be irreversible. For keys used to decrypt stored data, deleting the key may render data unrecoverable. Therefore, deleting signing keys must be distinguished from deleting keys needed to decrypt archived data, weighing retention and recovery requirements beforehand.

## 11. Handling Anomalous Key Operations

Indicators requiring investigation include:

- An identity using a key off-hours or from an unusual context.
- Sudden spikes in signing or decryption frequency.
- A service requesting a key outside its assigned scope.
- Consecutive denied requests due to policy mismatches.
- Unexpected changes to permissions, key profiles, or protection boundary configuration.
- Interrupted logs, missing event sequences, or signs of log tampering.
- Unscheduled backup, recovery, or key export requests.

Upon detecting indicators:

1. Preserve logs and relevant evidence.
2. Identify potentially affected keys, identities, and systems.
3. Suspend or restrict permissions of the suspected identity per procedure.
4. Assess whether the key may have been used without authorization or exposed.
5. If necessary, disable the key, revoke the certificate, and generate a replacement key.
6. Audit data or transactions signed/decrypted during the affected window.
7. Restore service per approved procedures and document results.
8. Update policies, permissions, and alerts to prevent recurrence.

Do not delete logs or destroy keys immediately upon detecting an incident before preserving evidence and assessing impact. Isolation must be prompt, yet still follow prepared response procedures.

## 12. Common Anti-Patterns

| Anti-Pattern | Risk | Remediation |
|---|---|---|
| Sharing one key across multiple services | Difficult to attribute responsibility and revoke individually | Separate keys by identity and scope |
| Granting full key store admin rights to an application | The application can alter or abuse multiple keys | Grant only permissions to call required operations |
| Assuming non-exportable keys are completely safe | Attackers can still invoke the key usage interface | Enforce caller identity, purpose, quotas, and context checks |
| Logging private keys or secrets | Logs become a key leakage channel | Log only key identifiers and necessary metadata |
| Letting key users edit or delete logs | Unauthorized actions can be covered up | Separate duties and store logs independently |
| Logging only successful operations | Fails to detect permission probing or denied attempts | Log successes, failures, and policy changes |
| Not reviewing permissions after staff/service changes | Stale permissions persist | Perform periodic reviews and event-driven revocation |
| Granting indefinite permissions | Increases risk of forgotten or abused privileges | Enforce expiration dates and renewal workflows |
| Treating HSM key generation as sufficient | Configurations or caller accounts can still be abused | Combine least privilege, multi-party control, and auditing |
| Not testing recovery or key rotation | Incidents can cause loss of data or service usability | Conduct planned recovery and rotation drills |

## 13. Private Key Control Evaluation Checklist

- [ ] Every key has a clearly defined owner, purpose, and sensitivity level.
- [ ] User and service identities are authenticated before requesting key operations.
- [ ] Permissions are constrained by key, operation, purpose, scope, and time.
- [ ] Key usage permissions are separated from export, deletion, recovery, and policy modification permissions.
- [ ] Keys are generated or imported into the protection boundary via controlled procedures.
- [ ] Non-exportable status is verified against the actual capabilities of the protection mechanism.
- [ ] Applications receive only operation results, never private key values.
- [ ] Usage limits and anomaly detection mechanisms are in place.
- [ ] Sensitive operations have appropriate approval or multi-party controls.
- [ ] Logs record successful operations, failures, and permission changes.
- [ ] Logs do not contain private keys or authentication secrets.
- [ ] Log modification/deletion permissions are separated from key users.
- [ ] Logs are protected, retained, and monitored independently.
- [ ] Procedures exist for permission reviews, rotation, revocation, and key deletion.
- [ ] Response plans exist for key abuse, exposure, or logging interruptions.

## 14. Principles to Remember

Least privilege access limits who can request key usage and what they are allowed to do. Non-exportable keys restrict copying private key values outside the protection boundary. Key operation auditing provides evidence to detect, investigate, and improve controls. All three principles must be implemented together, tied to the identity, purpose, and lifecycle of each key.

A strong key protection system does more than keep the key value secret. It governs how the key is used, proves who used it, and enables rapid revocation when an identity, device, or usage purpose is no longer trustworthy.

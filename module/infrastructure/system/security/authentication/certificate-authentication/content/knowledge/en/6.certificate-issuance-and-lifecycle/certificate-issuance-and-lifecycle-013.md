# Maintaining Identity Mapping Across Multiple Renewals and Key Pair Rotations

A digital certificate typically has a shorter lifetime than the user, device, or service it represents. Consequently, a single identity may be issued multiple consecutive certificates: the old certificate expires, a new certificate is issued, keys may stay the same or be rotated, and consuming systems must continue recognizing the exact same subject. If identity mapping depends on the current certificate fingerprint or key, every renewal can be mistaken for a new identity. Conversely, if the system maintains overly broad mappings, a new certificate for a different subject might inadvertently inherit old privileges.

To preserve continuity, separate **stable identity** from **mutable credentials**. The identity represents the subject within an administrative domain; the certificate and key pair are the means to prove that subject over a bounded time period. Renewal and key rotation workflows must verify the link between the new certificate and the registered identity, update permissions with controls, and retire old credentials on time.

This lesson presents general PKI principles independent of programming language and deployment platform. Examples apply to users, devices, servers, services, and workloads.

## 1. Distinguishing Stable Identity from Credentials

An identity is the entity a system intends to recognize and manage, such as a user, an enrolled device, or a service. An identity typically carries a stable internal identifier within an administrative domain. That identifier is used to link profiles, status, ownership, and access permissions.

A digital certificate is a time-bounded credential signed by a CA that binds a public key to one or more identity attributes. The corresponding private key allows the subject to prove key control in an authentication protocol. Key pairs may be rotated upon renewal or incident; the certificate also changes upon reissuance, even when the identity remains one and the same.

| Element | Nature | Can change at renewal? | Role in mapping |
|---|---|---:|---|
| Stable internal identifier | Represents the subject within the administrative domain | Usually no; changes require dedicated workflow | Primary key linking records and permissions |
| Name attributes in certificate | Expresses identity per profile, e.g., SAN or URI | Can change when names, namespaces, or profiles change | Identity evidence requiring verification |
| Certificate serial number | Identifies one certificate within the CA's scope | Yes, each new certificate may have a new serial | Used for lookup, auditing, and revoking a specific cert |
| Certificate fingerprint | Fingerprint of the entire certificate | Yes when the certificate changes | Precisely identifies one certificate version |
| Public key | Public half of the key pair | Yes if key pair rotates | Identifies the key the subject must prove control over |
| Public key fingerprint | Fingerprint of the public key | Yes when key rotates | Identifies a specific key, not a long-term identity |
| Private key | Cryptographic secret of the subject | Can rotate or change on incident | Generates proof of key control |

Serial numbers and certificate fingerprints are suited to identifying a specific certificate, not as the long-term identifier of a subject. Public keys can change as well. Therefore, do not use these values as the sole primary key for accounts, devices, or services if the system must preserve identity across renewals.

### A Manageable Mapping Model

A system can maintain relationships between an internal identity and multiple credentials over time:

```text
Stable identity: service-A
          |
          +-----------------------------+
          |                             |
          v                             v
Current credential                Credential history
          |                             |
          v                             v
Certificate C2 / Key K2           C1/K1, serial number, validity,
Status: ACTIVE                    status, and termination reason
          |
          v
Policies and permissions of service-A
```

Each credential needs a status and effective window. The identity remains central; certificates and keys are verification artifacts linked to that identity by evidence and policy.

## 2. Designing Stable Identifiers

A stable identifier must be unique within its administrative domain, independent of any specific certificate, and never reused arbitrarily. A display name can change; an email address can be reassigned; a hostname can transfer ownership; a device can be replaced. If these attributes are used as identifiers, the system must have rules for handling changes and preventing an old subject's history or permissions from being misassigned to a new subject.

### Characteristics of a Stable Identifier

- **Unique within scope:** no two active subjects share the same identifier inside the same administrative domain.
- **Persistent:** does not change merely because a certificate expires, is reissued, or keys rotate.
- **No arbitrary reuse:** when a subject ends its lifecycle, the identifier should stay retired or archived per policy rather than being immediately assigned to another subject.
- **Trusted provenance:** only an authorized system or role creates and binds identifiers.
- **Clear scoping:** distinguishes organization, tenant, environment, or namespace when domains may share similar names.
- **Auditable:** every change of owner, attribute, and status records timestamp, reason, and performing actor or system.

A stable identifier may be an internal ID, a URI identifier, or another organization-managed value. No single identifier format fits every system. What matters is managing the value as the subject's identity rather than an attribute that shifts with each certificate.

### Certificate Attributes Used to Look Up Identities

Verifiers typically receive a certificate and need to locate the corresponding internal identity. Lookup may use SAN, URI, DNS name, device ID, or another profile-defined attribute. The attribute must be verified and lie within an allowed namespace.

If an attribute can change, the system needs a workflow to update the binding. For example, a service changes its DNS name while remaining the same service. The system can maintain multiple valid aliases bound to one stable identifier with clear validity dates and status. When a name moves to a different service, the old binding must be terminated before assigning the name to the new subject.

Identity lookup should not simply extract a name string from a certificate and automatically grant permissions. The verifier needs to check the CA chain, purpose, validity dates, revocation status, proof of key control, and namespace policy prior to accepting the mapping.

## 3. Mapping Identities and Credentials

Mapping is a managed relationship between a specific certificate or key and an internal identity. Sound mapping allows replacing certificates while keeping the right identity and permissions, while preventing unrelated certificates from being attached to the record.

A mapping record may include:

| Attribute | Meaning |
|---|---|
| Subject identifier | Stable ID of the user, device, or service |
| Subject type and administrative domain | Identifies namespace, tenant, organization, or environment |
| Identity attribute in certificate | SAN, URI, or profile-verified identifier |
| Accepted CA and path | Issuance authority permitted by policy |
| Certificate serial and fingerprint | Precisely identifies the certificate version |
| Public key fingerprint | Identifies the key pair represented by the certificate |
| Start and end timestamps | Effective window of the mapping |
| Status | `PENDING`, `ACTIVE`, `SUPERSEDED`, `REVOKED`, or `EXPIRED` per system convention |
| Profile and purpose | Certificate type and permitted operations |
| Evidence source | Issuance request, identity verification, and related approvals |
| Change history | Which actor or system created, modified, or ended the link and why |

The status names in the table illustrate modeling conventions; organizations may choose another status set. Define meanings and valid state transitions clearly. For instance, a `SUPERSEDED` certificate was replaced by a new certificate yet still retained for history; a `REVOKED` certificate is no longer accepted even if the validity dates inside the certificate have not ended.

### One Identity Can Hold Multiple Certificates

During transitions, an identity can temporarily bind to both old and new certificates. A device may hold multiple certificates for different purposes; a service may hold separate certificates per environment or protocol. Therefore, the mapping model should not assume an identity has exactly one certificate at all times.

Instead, each link must specify purpose, environment, validity window, and status. Verifier policy determines which certificate is accepted for a specific request. This prevents a document-signing certificate or test certificate from authenticating a production service merely because both link to the same subject.

## 4. Renewal with the Same Key Pair

Renewing with the same key pair produces a new certificate while keeping the same public key. This can minimize changes for components using the key, yet does not mean the new certificate is identical to the old one.

Attributes that can change include:

- Certificate serial number.
- Validity period.
- Whole-certificate fingerprint.
- Issuing CA or CA path, if policy and workflow allow.
- SAN, identity attributes, extensions, or profile, if re-verified and re-approved.
- Revocation status and status publication info.

The public key fingerprint may stay unchanged because the key did not change, yet the certificate fingerprint will differ whenever certificate contents or signature change. A system storing only the old certificate fingerprint as the identity will fail to recognize the new certificate even when validly issued for the same key and same subject.

### Same-Key Renewal Workflow

1. Identify the internal identity and currently active certificate.
2. Check that the subject remains eligible, identity attributes remain accurate, and renewal authority remains valid.
3. Verify the current key remains permitted for use and shows no signs of compromise.
4. Create a new certificate request under the current profile.
5. CA verifies the request, identity, and issuance authority per policy; do not rely solely on the fact that the old certificate was once issued.
6. Validate the new certificate, including public key, names, purpose, validity dates, and path.
7. Bind the new certificate to the same stable identifier via an approved workflow.
8. Update the old certificate's status per the transition and revocation plan.
9. Test authentication with the new certificate and record results.

Do not auto-renew based solely on the old certificate. Subject identity or authorization may have changed; the old certificate may have been revoked; names or purposes may no longer be valid. Renewal is a new issuance decision even when the key is kept.

## 5. Renewal Alongside Key Pair Rotation

Key pair rotation creates a new public and private key pair. The new certificate must contain the new public key, while the new private key must remain within the subject's domain of control. The stable identity can remain unchanged if the subject is verified as the same entity and policy allows maintaining the link.

When rotating keys, the system must update two separate links:

1. The link between the stable identity and the new certificate.
2. The link between the new certificate and the active private key.

Merely having the same subject name in a new certificate does not prove it belongs to the same internal identity. Verify the request workflow, authority to represent, the new key, and the reason for rotation. Without trustworthy proof, never inherit old privileges merely because name attributes match.

### Key Pair Rotation Workflow

1. Identify the reason for rotation: periodic rotation, protection-level change, device replacement, suspected key leak, or policy mandate.
2. Confirm the identity and authority of the party requesting key rotation.
3. Generate the new key pair in a protected environment; do not overwrite or lose the active key before a cutover plan is ready.
4. Generate a CSR or request proof corresponding to the new public key.
5. CA verifies identity, issuance rights, profile, and proof of key control.
6. Issue the new certificate and reconcile the public key in the certificate against the new private key.
7. Create a new link to the same stable identifier if identity-continuity conditions are met.
8. Install and test the new certificate within a controlled scope.
9. Switch consuming components to the new key and certificate.
10. Terminate the old link, revoke the old certificate as needed, and handle the old key per policy.

When rotating due to suspected compromise, workflows must prioritize blocking continued use of the old key. Do not maintain a parallel acceptance window longer than necessary. If the key is confirmed compromised, revoke the old certificate and push status updates to verifiers under emergency policy.

## 6. Transitioning with an Overlap Period

For periodic rotation, moving from old to new certificate may require an overlap period. For example, a service with multiple nodes or multiple connecting peers may not update simultaneously. During this phase, both old and new certificates may be accepted if policy allows and both still meet requirements.

An overlap period needs clear bounds:

- Start and end timestamps.
- Applicable identities and purposes.
- Which old and new certificates are accepted.
- Which party is responsible for updating each component.
- How usage rates of the old certificate are monitored.
- Conditions for shortening or ending the transition.
- Actions if the old certificate is revoked or key compromise is suspected.

```text
Before cutover         Overlap phase             After cutover
--------------         -------------             -------------
Cert C1 ACTIVE         C1: bounded acceptance    C1: REVOKED or
Key K1 in use          C2: ACTIVE/rolling out        SUPERSEDED
                       K1 and K2 per plan        C2: ACTIVE
                                                 K2 in use
```

Overlap is a tool for service continuity, not a reason to accept old certificates indefinitely. End this phase once parties have updated or when policy requires earlier revocation. If the old certificate is compromised, security may demand ending acceptance immediately even if some parties have not finished migrating.

## 7. Preserving Permissions Without Over-Retaining Privileges

Identity and access permissions are typically linked in an identity management system or authorization policy. When a certificate is renewed, the goal is to preserve valid permissions for the same subject. However, never copy all permissions from the old certificate to the new certificate without assessing current state.

Permissions should bind to the stable identity and current policy, not directly to a certificate fingerprint. Upon successful authentication, the verifier resolves the internal identity and then evaluates permissions by resource, action, tenant, environment, and subject status.

### Pre-Retention Checks for Permissions

- The internal identity remains active and is not locked or terminated.
- The subject still belongs to the permitted organization, group, or administrative domain.
- The new certificate was issued under the right profile and purpose.
- The new or current key is controlled by the authorized subject.
- Identity attributes still match the current record.
- Access rights have been reviewed and have not expired.
- No security event requires restricting or revoking privileges.

A new certificate must never automatically restore permissions already revoked at the identity level. For example, if a user's account was locked upon leaving the organization, issuing a new certificate does not reactivate the account. Similarly, if a workload was deleted, a new CSR bearing the old workload's name is insufficient to recreate old privileges.

### Distinguishing Credential Changes from Identity Changes

| Event | Mapping handling |
|---|---|
| Same-key renewal, same identity | Issue new certificate and link to the same identifier after re-verifying conditions |
| Periodic key rotation | Keep identifier if subject and authority remain verified; record new key |
| Device replacement keeping user account | Keep user identity; enroll new device and bind credentials per device policy |
| Service rename with same owner and same entity | Update alias or identity attributes after verifying control of the new name |
| Service ownership transfer to another subject | Terminate old link and create new link following an approved handover workflow |
| Key compromise | Revoke old certificate and key; issue new key after verification and incident handling |
| Identity terminated | Halt new issuance, revoke credentials, and strip permissions per policy |

## 8. Preventing Confusion and Mapping Hijacking

If a system automatically attaches a new certificate to an old identity solely because the name in the certificate matches, an adversary may attempt privilege hijacking by obtaining a certificate for a known name or reusing another subject's attributes. This risk increases when names can be transferred, reused, or are non-unique across tenants.

Controls include:

1. Accept replacement requests only from authenticated subjects or administrative roles authorized to represent that identity.
2. Verify rights over names, URIs, devices, or workloads against authoritative data sources.
3. Link the new certificate through an auditable approval workflow rather than relying solely on self-declared name fields.
4. Scope mappings by CA, profile, purpose, namespace, tenant, and environment.
5. Never reuse a terminated internal identifier for another subject without an explicit transfer workflow.
6. Require enhanced verification when rotating keys post-incident, changing owners, or modifying sensitive identity attributes.
7. Protect mapping update channels and administrative permissions over identity data.
8. Log which actor or system changed the link, timestamp, reason, and approval evidence.

A self-asserted certificate attribute must not decide ownership of an internal identity. A certificate is evidence issued by a CA per workflow; the system must still verify the CA, profile, and linkage between that attribute and its identity record.

## 9. History, Status, and Auditing

When an identity accumulates multiple certificates over time, systems must retain enough history to answer: which certificate was used at a specific time, which identity it linked to, who approved it, which key corresponded to it, and why the link ended.

Do not delete old certificate records immediately upon successful renewal. History may be needed for investigations, audits, verifying past transactions, or scoping incidents. History retention must follow data protection, retention duration, and access control requirements.

### Useful Audit Fields

- Stable identifier and administrative domain.
- Serial number, certificate fingerprint, and public key fingerprint.
- Issuing CA, path, or accepted trust anchor.
- Certificate profile and intended usage.
- Request, approval, issuance, activation, and termination timestamps.
- Event type: initial issuance, renewal, key rotation, rename, revocation, or identity termination.
- Requesting person/system and approving person/system.
- Identity and request authority verification evidence, retained per policy.
- Status before and after change with rationale.
- Test results and updated components.

Logs must never contain private keys or authentication secrets. Enforce integrity and access controls so actors authorized to change mappings cannot silently erase the audit trail of those changes.

## 10. Handling Special Cases

### Changing CA or Certificate Path

A new certificate may be issued by a different CA due to vendor change, PKI migration, or CA rotation. The stable identity can remain intact, yet verifiers must confirm the new anchor is approved, the profile is equivalent, and the mapping is allowed to trust the new CA. Do not automatically accept a new CA merely because the name in the certificate matches the old name.

### Changing SAN or Identity Attributes

If a SAN changes, verify the reason and authority over the new name. If it is an additional alias for the same subject, record the alias relationship and validity dates. If an old name transfers to another subject, terminate the old mapping and control reuse to prevent confusion.

### One Subject Holding Multiple Key Pairs

A user or service may hold multiple key pairs for different devices, purposes, or environments. Each key pair requires a clearly scoped certificate and link. Do not assume every key of a subject carries identical permissions. Usage permissions must depend on certificate purpose, device type, status, and policy.

### Recovery After Device or Key Loss

When a device is lost, revoke or disable credentials tied to the lost device, re-verify the user or owner, and enroll the replacement device. Do not copy the old device's mapping to a new device without enrollment evidence. If a key is restored from backup, verify provenance, integrity, and access permissions of the backup before use.

### Shared Identities or Service Identities

An identity representing a service may be used by multiple nodes or replicas. Decide whether they share one key, hold per-node keys, or use dedicated workload identity mechanisms. Key sharing expands blast radius if one node is compromised; per-node keys narrow revocation and audit scope yet require managing multiple links. Policy must clearly define the logical identity and which technical entities may represent it.

## 11. Controlled Transition Workflow

A standard transition workflow can be structured into the following phases:

### Phase A — Preparation

1. Identify the stable internal identifier and active credentials.
2. Verify the subject, owner, and authority to request renewal or key rotation.
3. Define transition reason, blast radius, and needed overlap duration.
4. Check applicable profile, CA, namespace, and validation policies.
5. Plan updates for consuming parties and fallback handling if cutover fails.

### Phase B — Issuance and Validation

1. Generate or select the key pair per the approved decision.
2. Create the certificate request and prove key control.
3. CA verifies identity, request authority, and proposed attributes.
4. Issue the new certificate per profile.
5. Reconcile certificate with key, verify CA chain, validity period, purpose, and status.
6. Create the new mapping record in pending or equivalent status.

### Phase C — Activation and Cutover

1. Install the new certificate and key within a controlled scope.
2. Test with real verifiers or an equivalent test environment.
3. Switch consuming components to the new credentials.
4. Confirm internal identity and permissions remain accurate.
5. Monitor old certificate usage during the defined overlap window.

### Phase D — Closure and Auditing

1. End acceptance of the old certificate once parties have switched or policy demands.
2. Revoke the old certificate if needed and push status updates to verifiers.
3. Disable or dispose of the old key per key-protection policy.
4. Update history records, owners, and mapping states.
5. Save test outcomes, approvals, and completion timestamps.

If transitioning due to suspected compromise, compress phases per incident response plans. Never prolong acceptance of an old key merely for deployment convenience.

## 12. Testing Continuity and Mapping Security

Testing must confirm more than that the new certificate works. Prove that the right identity is preserved, other subjects cannot hijack the mapping, and the old certificate transitions to the proper state.

| Test case | Expected result |
|---|---|
| Same-key renewal, same identity | New certificate links to the same stable identifier after verification |
| Periodic key rotation, same subject | New key recorded; identity and valid permissions preserved per policy |
| New certificate has same name but unauthorized CA | Mapping rejected |
| CSR has valid signature but requester lacks representation rights | Issuance rejected or no link created |
| New certificate has wrong namespace or tenant | Mapping and authentication rejected |
| Old certificate expired | Rejected per validity policy |
| Old certificate revoked | Rejected even if still within certificate validity dates |
| Old and new certificates both active during transition | Accepted only within approved overlap window |
| Overlap window ends | Old certificate no longer accepted |
| Old key suspected compromised | Triggers incident workflow, revocation, and key rotation |
| Terminated identity receives a new CSR | Identity or permissions not restored merely via new certificate |
| Name or alias transferred to another subject | Old link terminates; new subject undergoes separate verification |
| Subject holds multiple certificates for multiple purposes | Each certificate accepted only within its matching profile scope |
| Unauthorized log access or tampering | System detects or prevents modification via controls |

### Testing Failure Paths

Test scenarios such as issuance failing after key generation, distribution failing after issuance, new installation failing, a verifier failing to update its CA, or revocation status failing to reach usage points. Each scenario needs clear state tracking to avoid simultaneously treating the new certificate as active while continuing to accept the old certificate past deadline.

Testing must also verify that rollback never restores a compromised key or a revoked certificate. For identity or ownership changes, verify that history records are never overwritten and the old subject's permissions are never granted to the new subject.

## 13. Common Design Mistakes

| Mistake | Consequence | Control |
|---|---|---|
| Using certificate fingerprint as long-term identifier | Every renewal is treated as a new subject | Use stable internal identifier and link multiple certs over time |
| Using display name as sole mapping key | Duplicate or reused names cause misassigned permissions | Use domain-unique identifiers and verify namespaces |
| Inheriting permissions automatically on name match | Forged or misissued certs can inherit old rights | Verify representation rights and approve new links |
| Not checking identity status at renewal | Terminated identities keep receiving new certificates | Check current status and issuance eligibility |
| Keeping old certificate acceptance indefinitely | Expands old key usage window | Set clear overlap limits and closure |
| Revoking certificate while keeping compromised key | Old key can still generate proofs | Rotate key, disable usage rights, and investigate |
| Migrating CA without updating policy | New certificates may be rejected or wrongly trusted | Approve new trust anchor, profile, and path |
| Overwriting mapping history | Loses ability to investigate past events | Store immutable or change-controlled history |
| Testing only the new certificate | Fails to catch lingering old privileges or wrong links | Test old certs, new certs, and other subjects |
| Treating every key of a subject as having identical permissions | A less-protected key can escalate privileges | Scope by purpose, device, environment, and profile |

## 14. Practical Example: Renewing a Service Identity

An internal service has stable identifier `service-A` and current certificate `C1` containing a URI identifier inside the organization's namespace. Certificate `C1` binds to public key `K1-public`; the corresponding private key sits in the service's protected domain. The identity management system stores the `service-A` record, access permissions, owner, and link to `C1`.

At renewal time, the organization decides to rotate keys. The service generates a new key pair `K2`, creates a CSR, and proves control of the new private key. The CA verifies the service still exists, the requesting owner has representation authority, the URI remains in a valid namespace, and the profile remains permitted. The CA issues `C2` containing the new public key.

The system verifies `C2` is signed by an accepted CA, matches the intended purpose and URI, is valid, and is not revoked. It also confirms the new private key corresponds to the public key in `C2`. Next, a new link between `service-A` and `C2` is created in pending status. Once the service installs and tests successfully, `C2` transitions to active status; `C1` remains accepted only within the approved transition window.

Once all dependent parties use `C2`, the system ends `C1`'s active link, revokes the old certificate if required, and handles `K1` per policy. History records preserve when `C1` represented `service-A`. Access permissions remain bound to `service-A` and are evaluated under current policy rather than being copied from `C1`'s fingerprint to `C2`.

If `service-A` is later decommissioned, the identity transitions to terminated status, remaining valid certificates are revoked or rejected, and related permissions are removed. Another service cannot reclaim `service-A`'s permissions merely by requesting a certificate with the same URI; an approved identity handover workflow is required.

## 15. Checklist for Maintaining Mapping Across Renewals and Key Rotations

Before activating a new certificate, confirm:

1. The subject's stable internal identifier is identified.
2. Identity status, owner, and request authority remain valid.
3. Reason for renewal or key rotation is recorded and approved.
4. New key pair is generated securely; private key stays within the subject's domain of control.
5. CSR proves key control but is not used in place of identity verification.
6. CA issued the exact profile, namespace, purpose, and validity period.
7. New certificate matches the active private key in use.
8. CA chain ends at a permitted anchor and all certificate checks pass.
9. New link is created with exact identifier, purpose, environment, and time window.
10. Permissions are re-evaluated against identity status and current policy.
11. Overlap window, if any, is bounded and monitored.
12. Old certificate and old key are terminated, revoked, or retained per policy.
13. History and audit evidence are stored without logging private keys.
14. Failure cases, rollback, and ownership changes have been tested.

## 16. Key Takeaways

A stable identity represents the subject inside an administrative domain; certificates and key pairs are mutable credentials. Serial numbers, certificate fingerprints, and key fingerprints identify specific credentials, yet should not replace a subject's long-term identifier.

During same-key renewal, the new certificate still must be verified and re-linked even though the public key is unchanged. During key rotation, the system must verify the new key, representation authority, and identity linkage before preserving permissions. An overlap period can support transition, yet requires clear bounds, monitoring, and exit criteria.

Identity mapping requires scope, status, validity dates, and audit history. A new certificate does not automatically restore terminated identities or revoked permissions. Maintaining proper linkage among identity, certificate, key, and policy lets systems keep recognizing the exact subject across renewals while preventing new credentials from inheriting unintended permissions.

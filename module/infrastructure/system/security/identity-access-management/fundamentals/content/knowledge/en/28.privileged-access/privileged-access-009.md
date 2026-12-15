# Privileged Credential Vault

## 1. What Problem Does a Privileged Credential Vault Solve?

An organization may need to manage server admin passwords, database admin accounts, SSH keys, or network system credentials. If these are kept in spreadsheets, shared over chat, or shared without control, the organization struggles to answer who holds usage rights, where credentials reside, and what must be changed during an incident.

A **privileged credential vault** is a controlled repository and management mechanism for privileged credentials. It protects secret values, authenticates requesters, checks usage authorization, and supports lifecycle management alongside access evidence. Depending on the product, a vault also integrates with approvals, rotation, temporary credential issuance, or privileged session connections.

A vault is not merely a database with an encrypted password column. Its value lies in controlling how credentials are onboarded, used, changed, and revoked.

In IAM, distinguish:

- **Identity:** the account or principal recognized by the target system.
- **Credential:** proof enabling a user to authenticate under that identity, such as a password or key.
- **Permissions:** actions the identity is allowed to perform on resources.
- **Vault:** a layer controlling credential management and usage, not a replacement for the target system's authorization policy.

Putting the password of a full-privilege account into a vault does not turn that account into a least-privilege account. Both the target identity and the principals permitted to use it must be restricted together.

## 2. Distinguishing Capabilities Often Grouped as "Vault"

| Capability | Primary function | What is not automatically guaranteed |
|---|---|---|
| Encrypted secret storage | Hold and protect a credential value | That the credential was changed or revoked at the target system |
| Secret retrieval authorization | Restrict principals allowed to read or receive credentials | That someone who read it did not keep a copy |
| Checkout/check-in | Manage credential usage turns via workflow | That all copies and existing sessions vanish upon check-in |
| Rotation | Change credentials and synchronize related states | Zero disruption if dependencies are unmanaged |
| Session brokering | Connect users to targets via an intermediary component | That all actions outside the broker path are blocked |
| Dynamic credentials | Issue on-demand credentials with scope or time limits | That every target system supports the same revocation mechanism |

A general secrets-management system may provide a subset of these capabilities. A PAM platform may combine a vault with session management, approvals, and auditing. Never infer features solely from a product's name or because it exposes a secret-reading API.

When evaluating a design, identify which component enforces each control: vault, identity provider, policy engine, connector, broker, or target system.

## 3. Components and Boundaries to Protect

A typical model includes:

| Component | Role |
|---|---|
| Identity provider or authentication mechanism | Verifies the human or workload requesting access |
| Policy and approval workflow | Decides which principals may use which credentials, and how |
| Encrypted credential repository | Protects secret values and required metadata |
| Encryption key management mechanism | Protects decryption and vault recovery capabilities per chosen architecture |
| Connector or rotation component | Interacts with targets to verify, change, or revoke credentials |
| Session broker if present | Establishes and manages privileged connection paths |
| Target system | Authenticates credentials and enforces permissions on resources |
| Audit source | Records access decisions, administrative operations, and related activity |

Encryption at rest and in transit are necessary protection layers, yet components using credentials may need access to secret values during operation. Therefore, runtime, connectors, internal transport, and permissions capable of affecting decryption still require protection.

Vault infrastructure administration, encryption key management, and permission to receive credentials are distinct capabilities. Separating them can reduce risk, yet do not claim a strong administrator can never access secrets without verifying the product's security model and actual capabilities.

## 4. Onboarding a Credential into Management

Onboarding must identify not only the secret value, but also the target account and intended usage.

Details to clarify include target resource, login identity, owner, privilege level, workloads or user groups needing access, rotation mechanism, and dependencies that could be impacted. Stable identifiers help avoid confusing two same-named accounts across different hosts or environments.

For example, `dbadmin` on a test database is not the same object as `dbadmin` on a production database. A clearly named secret path aids administration yet does not restrict permissions at the target by itself.

When onboarding a credential that was previously shared widely, storing it in a vault does not erase old copies. Assess changing the credential at the target, cleaning up old distribution paths, and verifying dependencies through an appropriate transition process.

The secret lifecycle must cover creation, issuance, usage, rotation, and revocation rather than stopping at centralized storage. This is also the approach presented in OWASP's secrets management guidance. [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)

## 5. Permission to Use Differs from Permission to View or Export

A design can distinguish these capabilities:

| Capability | Potentially appropriate need |
|---|---|
| View metadata | Know which system a credential belongs to and who is responsible |
| Request usage | Propose accessing a resource for a task |
| Connect via broker | Run a session without displaying the password to the user |
| Reveal or read secret value | Receive credentials directly when genuinely necessary and permitted |
| Rotate or reconcile | Change or restore credential synchronization with target |
| Modify policy | Change principals, conditions, and credential usage methods |
| Administer vault or recovery | Operate infrastructure and recovery within granted scope |

An engineer needing to operate a server does not automatically need to export private keys. An auditor needing to inspect access history does not automatically need to read passwords. Likewise, permission to modify access policies must be evaluated separately from permission to use credentials.

For interactive users, step-up authentication and approvals commensurate with risk can apply. For workloads, use appropriate machine authentication mechanisms such as runtime identities or supported federation, rather than requiring an interactive MFA flow that workloads cannot perform.

Approvals must bind to a specific resource, purpose, and timeframe. A field holding a ticket ID does not by itself prove the ticket is valid or the user is authorized to access.

## 6. Checkout and Brokered Connections

### Direct Checkout

In a checkout model, users receive credentials after passing access conditions. The system logs the issuance and expected duration; at completion, users check in or the system acts per policy.

Some designs limit one active checkout at a time to aid accountability. However, this does not stop someone who received the password from copying it or using it concurrently over another path if the target still accepts it.

Check-in is a usage-turn governance event, not an automatic password change at the target. To prevent reuse of disclosed credentials, appropriate rotation or invalidation mechanisms and outcome verification are required.

### Brokered Connections

In a brokered access model, an intermediary component retrieves credentials under its own permissions and establishes a session to the target. Users can use the session without having the secret value displayed, if the product and protocol support that mode of operation.

```mermaid
sequenceDiagram
    participant U as Operator
    participant P as Policy and Approval
    participant V as Vault
    participant B as Session Broker
    participant T as Target System
    U->>P: Request task on specified resource
    P-->>U: Decision and permitted duration
    U->>B: Open session per verified decision
    B->>V: Request credential use for exact target
    V-->>B: Issue credential per policy
    B->>T: Establish privileged connection
    U->>B: Perform task inside session
    B-->>U: Session output and status
    Note over V,T: End session and handle credential per policy
```

This is a conceptual flow; products may merge or organize components differently. The broker must verify the authorization decision rather than trusting a client-sent "approved" flag.

Brokers reduce the need to disclose credentials to users yet do not replace permissions at the target. A full-privilege session can still execute dangerous actions. Check capabilities to restrict commands, file transfers, creating new credentials, recording sessions, and blocking direct connection paths per actual mechanisms.

## 7. Credential Usage Policy Example

Suppose the on-call team needs access to a production server to handle an incident. Design requirements are using a broker, accessing only the approved host, hiding the password, and limiting session duration.

```yaml
# Pseudoconfiguration: not a product schema.
credentialReference: credentials/prod/invoice-host/operator
target: servers/invoice-prod-01
allowedRequesterGroup: operations/oncall

accessPolicy:
  connectionMode: brokered
  allowSecretReveal: false
  requireIndependentApproval: true
  requireIncidentReference: true
  maximumSessionMinutes: 30

lifecyclePolicy:
  afterSession: rotate-if-supported-and-required
  verifyTargetState: true
```

Values only express intent. The 30-minute limit is not a universal standard. Map to the deployed platform's policy, broker, rotation, and target verification capabilities.

This example should be verified against scenarios such as: outsiders cannot open sessions; team members cannot select other hosts; no unintended reveal permission exists; denied attempts receive no credentials; expired sessions are handled per published policy.

If users still possess a valid old copy of the password or another direct login path, policy fields do not eliminate that path by themselves. Vault controls must connect to account and access-path management on the target system.

## 8. Rotation Must Synchronize with the Target System

Rotation is changing the credential currently accepted by the target system and managing the new state consistently. Merely writing a new value into the vault is insufficient if the password or key at the target has not changed.

A conceptual rotation flow requires:

1. Identify target account, current credential, and where it is used.
2. Prepare replacement value or method per target policy.
3. Apply change at target and update vault state per product mechanism.
4. Verify the new credential works and old state is handled as required.
5. Update dependencies, log outcome, and handle out-of-sync cases.

This is not a mandatory transactional sequence for every product. The vault and target system are usually separate components; you cannot assume all steps form an atomic transaction.

For example, a connector may change the password at the target but lose connectivity before confirming state in the vault. Marking it "failed" and continuing to hand out the old password causes user errors. Uncontrolled rapid retries can lock the account or worsen synchronization drift.

Systems need supported detection, alerting, and reconciliation mechanisms. Never mask uncertain states behind a success label. Reconciliation capabilities often hold strong permissions at targets, so they too must be bounded, protected, and audited.

For applications or services using this credential, check caches, connection pools, job schedules, and config reload times. Changing a password can affect new authentications without necessarily severing all already-open connections.

## 9. Static Credentials and Dynamic Credentials

Static credentials are values reused for an account over a period until changed or revoked. A vault can manage them more securely, yet copies, lifecycles, and dependencies still need handling.

Dynamic credentials are issued on demand and typically bound to a lifetime or lease, depending on product and target capabilities. Issuing per turn or workload supports tighter permission scoping and traceability than a shared account, if target and log sources support it.

HashiCorp Vault is an example managing leases for dynamic secrets, with concepts of lifetime, renew, and revoke. These capabilities must be understood per secrets engine and corresponding target system, not assumed automatically for every stored value. [HashiCorp Vault: Lease, renew, and revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)

Distinguish three lifetimes:

- How long a principal is permitted to retrieve or use credentials via the vault.
- How long the credential itself is accepted by the target.
- How long sessions or connections created from that credential live.

A TTL stored in metadata does not guarantee the target rejects the credential right at that mark. Dynamic revocation also requires interacting with the target system; network or connector failures can leave revocation needing follow-up handling. Observe actual outcomes rather than relying solely on the request timer.

If the platform supports workload identities and short-lived credentials without distributing static keys, the need to hold certain credentials in a vault can be reduced. Not every IAM problem should be solved by creating more long-lived passwords and putting them into a vault.

## 10. Protecting Vault Availability and Recovery

A vault concentrates high-value credentials and is therefore a critical component of trust infrastructure. Protect administrative access paths, authentication systems, runtime, backups, and access to encryption keys per the chosen architecture.

Recovery must account simultaneously for vault data, required decryption material or mechanisms, policy configuration, and target account states. A backup holding data that cannot be decrypted does not meet recovery goals. Conversely, restoring a vault to an older snapshot after multiple rotations can leave credentials in the backup out of sync with targets.

Test scenarios where the vault, identity provider, encryption key system, or connector is unavailable. New access flows should fail according to clear policies; whether existing sessions continue must be decided by risk and technical capability.

Do not automatically distribute a shared administrative password when the vault has an outage. If the organization needs emergency access, maintain a separately designed, protected, usability-tested mechanism reviewed after each activation.

Workloads also need an initial way to authenticate to the vault. Mechanisms based on runtime identity or federation reduce embedding a static bootstrap secret in applications. However, they shift trust to the identity-issuing platform and workload-recognition policies rather than making all credential-protection problems vanish.

## 11. Auditing Credential Issuance and Usage

Evidence must answer: who requested which credential, for which target, for what purpose, what the decision was, and what happened upon completion.

Important events may include onboarding, policy changes, access requests and decisions, reveals, session opens or closes, rotations, revocations, reconciliations, and recovery actions. These sources should link with target logs within practical capability.

Do not log passwords, private keys, bearer tokens, or secret values in audit logs. Use credential, session, request, and target object identifiers to correlate without turning logs into a second secret store.

A log entry reading "credential issued to engineer A" does not by itself prove every subsequent action under the target account was performed by A. If credentials were disclosed and copyable, other evidence sources are still needed. Brokered sessions can support better traceability, yet coverage, routing, and provided correlation fields must be verified.

Permissions to read, export, delete, or change log configs must be protected appropriately. Users of privileged credentials should not automatically be able to delete all evidence related to their own usage.

## 12. Misconceptions to Avoid

| Misconception | More accurate understanding |
|---|---|
| Having a vault means target accounts have least privilege | Vault controls credentials; target permissions still need limiting |
| Check-in means the password lost validity | Rotation or target revocation is needed to block reuse |
| No reveal means no privileged risk remains | Sessions can still perform strong actions; broker and policies need protection |
| Changing the secret value in the vault equals rotation | Must verify credential at target and related dependencies |
| TTL expired means all sessions closed | Vault access, credential, and session lifetimes can differ |
| Encrypted credentials mean no administrator can access them | Must inspect decryption rights, runtime, and actual admin capabilities |
| Restorable backup guarantees credentials are still valid | Backup state may mismatch targets after rotations |

A privileged credential vault is effective when rights to retrieve or use credentials are restricted, target credential states are managed, and evidence is verifiable. Evaluate the entire process of issuance, usage, change, and access termination rather than checking only that secrets sit in encrypted storage.

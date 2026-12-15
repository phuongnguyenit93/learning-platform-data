# Onboarding SSH Keys

## 1. Objective of Onboarding SSH Keys into PAM

SSH keys are commonly used for administrative server logins, running automated tasks, deploying software, or accessing infrastructure appliances. One private key can open paths into multiple accounts across multiple systems if the corresponding public key has been authorized there. When keys are copied across personal laptops, job runners, and configuration directories, an organization struggles to determine who can exercise special privileges.

Onboarding an SSH key into a Privileged Access Management (PAM) system means bringing the key and its authorization relationships into a controlled lifecycle. The work includes identifying the owner, protecting the private key or signing mechanism, inventorying where the public key is trusted, controlling consumers, verifying login, and preparing replacement or revocation.

Merely uploading a private key into the vault does not complete onboarding. If old copies remain outside control, the public key remains trusted on uninventoried targets, and users still access directly, effective privilege scope may remain broader than PAM configuration.

In this lesson within the Onboarding chapter, the objective is managing keys used for administrative accounts, service identities, and sensitive infrastructure. The workflow must support least privilege, time-bound access where appropriate, task restrictions, session monitoring, and evidence for auditing and incident response. The steps below represent an architectural and operational model; specific capabilities must be cross-checked against actual connectors, SSH servers, and platforms.

## 2. Distinguishing Key Types and Trust Relationships

### 2.1. User Keys and Host Keys

| Component | What Is It Used For? | Party to Protect or Verify |
|---|---|---|
| User or workload private key | Signs data to prove authority to use the key during authentication | User, workload, vault, or signing component holding the private key |
| Corresponding public key | Allows the target to verify the signature and decide whether to trust that key for the account | Location storing authorization rules on the server or identity service |
| SSH server host key | Proves server identity to the connecting party | Server holds private host key; client verifies public host key or corresponding certificate |
| SSH CA key | Signs SSH certificates per policy | Certificate-issuing system, with signing privileges requiring separate control |

User keys and host keys are two different sides of authentication. The vault having the right private user key does not mean the broker connected to the right server. Disabling host key verification to make login succeed can expose credentials or administrative sessions to an untrusted destination.

Public keys are not secret like private keys, yet permission to modify where public keys are trusted is a sensitive privilege: someone able to add their key to an administrative account can create a new access path. Protect both secrets and authorization configurations.

### 2.2. Keys Do Not Automatically Bind to Account Names

One public key may be authorized for multiple accounts; one account may trust multiple public keys. The relationship to manage has the form:

```text
Owner / consumer
    -> key or signing mechanism
    -> target account
    -> resource / environment
    -> authorization source and restrictions
```

The comment at the end of a public key line or a filename like `prod-admin` is just a label. They do not prove owner identity, permitted environment, or effective privileges. Identify keys by technical information such as fingerprint, then link to ownership records and verified target lists.

### 2.3. A Passphrase Is Not Key Rotation

A passphrase protects a private key stored in encrypted form. Changing a passphrase usually only changes the protection layer of that private key file; the public key and authentication ability of previously copied private keys remain unchanged.

Key pair rotation means generating or onboarding a new key pair, distributing the new public key to the right authorization points, migrating consumers, and removing privileges of the old key. If an old private key is suspected of compromise, merely changing the passphrase of the copy in the vault does not resolve the risk.

## 3. Selecting an Appropriate Management Model

Not every SSH key can or should be imported as a private key file into the vault.

| Model | What Does PAM Manage? | Points to Confirm |
|---|---|---|
| Import existing key into vault | Protected private key, metadata, usage rights, and target bindings | Sufficient ownership basis; copies may exist outside control |
| Generate new key in trusted component | Lifecycle of the new key and public key distribution | Generation, usage, recovery, and replacement capabilities supported |
| Broker uses key to open sessions | Who can open sessions to which account; broker uses the key | Whether private key can be exported to users, evidence tied to sessions |
| Workload fetches key or calls signing mechanism | Workload identity and permitted usage scope | Vault permissions, duration, cache, and how secret export is restricted |
| Key in hardware or non-exportable signer | Key reference and permission to request signing | Do not assume private key export is possible; confirm integration protocol |
| Short-lived SSH certificates | Certificate issuance policy, principals, lifetimes, and target trust | Servers trust CA, identity binding, and suitable revocation mechanisms |

For private keys residing in hardware devices or non-exportable signers, onboarding may mean managing identities, references, and permissions to use the signer. Do not demand extracting the private key to force that model into a regular secret.

For SSH certificates, servers can accept a key via a certificate signed by a trusted CA, rather than solely via a static public key in a list. Distinguish user certificates from host certificates, checking principals, lifetimes, and related constraints. Re-issuing a certificate for the same public key is not synonymous with replacing the private key.

A CA private key has a broader blast radius than a regular login key. Protecting and granting signing permissions requires a dedicated design; do not import a CA key like an ordinary credential for operations teams to check out at will.

## 4. Inventorying Before Importing

An onboarding profile must answer the following questions:

| Information Group | Required Content |
|---|---|
| Subject | Owner, human or workload using the key, accountable contact |
| Key | Public key fingerprint, key type, format, encryption state, and connector usability |
| Target | Server ID or target group, environment, tenant, login account |
| Authorization source | File, public key lookup service, central config, or certificate trust |
| Usage scope | Interactive shell, restricted commands, file transfer, scheduled tasks, or allowed tunnels |
| Dependencies | Pipelines, jobs, agents, scripts, hardware devices, and active copies |
| Lifecycle | Who can replace keys, how targets are updated, transition window, revocation, and recovery |

Do not limit inventorying to a single default path. Servers may use multiple public key sources or dynamic lookup mechanisms; administrative accounts may also have different configurations from regular accounts. Identify the effective source on the actual platform, along with configuration management tools that might restore key lines after deletion.

A key previously used across multiple environments does not become safe merely by importing it into the vault. Separating keys by identity and trust scope may be necessary to reduce compromise impact. While targets with unclear owners remain, record that limitation and do not claim full revocation capability.

## 5. Cross-Checking Public Keys and Private Keys

Before importing, verify data type, format, and usability. Do not infer a file is a public key solely from the `.pub` extension; nor treat two files sharing the same base name as a verified pair.

In an authorized lab environment, OpenSSH tools can display the fingerprint of a public key:

```bash
ssh-keygen -lf ./lab-user-key.pub
```

If authorized to use the private key, the corresponding public key can be derived via a supported mechanism, such as:

```bash
ssh-keygen -y -f ./lab-user-key
```

The second command outputs the public key, not the private key. If the private key is encrypted, the tool may prompt for the passphrase. Do not pass passphrases in command-line arguments or embed them in scripts for automation convenience. This is a lab operation example, not a request to extract keys from production systems.

Cross-check the fingerprint of the derived public key against the declared public key and the key actually trusted on the target. For keys in hardware or non-exportable signers, use the public key reading and signing proof methods supported by that system.

Proving a private key matches a public key only confirms the technical relationship and usability at test time. It does not prove the handing-over party is the valid owner, that no other copies exist, or that the key was never exposed. Those conclusions require ownership workflows, distribution history, and, when necessary, key replacement.

Key type, format, and encryption mechanism must comply with organizational cryptographic policy, target servers, and connectors. Do not silently convert a private key to unencrypted form or use an out-of-policy key type merely so the connector can read it. If the integration lacks support, record the limitation and pick a suitable management model.

## 6. Preflight on Access Paths and Authorization Sources

### 6.1. Right Server and Right Account

Confirm endpoints, resource IDs, account names, environments, and network paths the broker or workload will use. Verify public host keys or host certificate trust chains via an independently verified source per organizational procedure.

A single host key collection over an untrusted network only shows what key the far end presented; it does not prove that server is the right target. When host keys change, reconcile the reason and update trust under control instead of automatically accepting every new key.

Does the account exist and allow the expected login type? Is it locked, shell-restricted, or requiring additional authentication factors? If policy requires combining a public key with another factor, preserve that requirement in the PAM design; do not disable it to make onboarding tests pass more easily.

### 6.2. Effective Public Key Source

For servers using `authorized_keys`-style files, identify the exact effective path, file ownership, file permissions, and content generation source. For systems using key lookup services, inspect data at that source. For certificates, identify trusted CAs, accepted principals, and certificate rules.

Do not overwrite the entire key list with a new file just to add a PAM key. Doing so can wipe out another admin team's access or break valid recovery paths. Changes must identify exact keys, preserve unrelated entries, and be read back for confirmation.

If configurations are generated by a centralized management tool, update the appropriate authoritative source. Deleting a line on the target machine while leaving the config source intact may cause the old key to reappear on the next sync.

### 6.3. Conditions Before Making Changes

An accountable target contact, a change window if required, and a tested independent administrative path are needed. Do not delete the sole access key before having a way to verify the new key and recover.

The identity used to distribute public keys needs narrow privileges scoped to accounts and resources. A login private key does not automatically need permission to modify all authorization locations. If a separate management identity must be used, protect it and limit its scope; this privilege can create new access paths to many systems.

## 7. Importing into the Vault and Configuring Usage Permissions

### 7.1. Metadata and Secret Content

The following example is an illustrative data model, not a configuration for a specific product. The fingerprint value is a placeholder, not a usable key:

```yaml
key_ref: ssh-key-reporting-prod-v2
credential_type: ssh-user-key
public_key_fingerprint: "SHA256:<verified-fingerprint>"
owner_group: reporting-operations
beneficiary_type: workload
private_key_ref: protected-key-object-reference
passphrase_mode: managed-by-supported-connector
target_bindings:
  - resource_ref: report-node-prod-01
    account_name: report-reader
    authorization_source: managed-public-key-source
  - resource_ref: report-node-prod-02
    account_name: report-reader
    authorization_source: managed-public-key-source
usage_policy_ref: reporting-job-ssh-use
onboarding_state: IMPORTED_PENDING_VERIFICATION
```

Private keys and passphrases, if any, reside in protected objects per the vault model; do not put them in metadata or evidence. Object references do not grant usage rights by themselves. Callers must still be authenticated and authorized per policy.

Passphrases and private keys need protection aligned with connector capabilities. If the same identity can read both, do not treat storing them in two fields as two independent privilege-separation layers. If authorized format conversion occurs, control temporary copies, integrity, and removal of unneeded copies.

### 7.2. Management Permissions and Usage Permissions

Separate capabilities where appropriate: creating records, importing private keys, viewing or exporting secrets, opening sessions, using signing mechanisms, rotating, and changing policies. Someone permitted to open a session via the broker should not necessarily be able to download the private key to their machine.

For workloads, issue a dedicated identity permitted to use only required keys or objects. Do not distribute a shared vault admin token to every job. Limit lifetimes, scopes, access sources, and bootstrap identity replacement mechanisms per platform design.

If the broker uses a key without exporting it to users, clearly understand which component actually holds or can decrypt the key, how memory is protected, temporary data, and logs. If a key has been exported externally, PAM cannot guarantee users deleted all copies merely via a check-in operation.

### 7.3. States and Preventing Duplicate Imports

The onboarding lifecycle can be modeled as follows:

```text
INVENTORIED
    -> OWNERSHIP_CONFIRMED
    -> IMPORTED_OR_SIGNER_BOUND
    -> TARGET_BINDINGS_VERIFIED
    -> NEW_KEY_TRANSITION_VALIDATED
    -> MANAGED
```

This is a reference business model. If the key has not yet been replaced or old privileges have not been fully revoked, the state must explicitly note the limitation. Re-importing the same key must not accidentally create multiple competing rotation controllers; reconcile by fingerprint, owner, and target relationships rather than relying solely on filename.

## 8. End-to-End Verification Through the PAM Path

Perform tests using the exact broker, connector, or workload that will run in operations. A manual login from a laptop using a key in an SSH agent does not prove the private key in the vault is used successfully.

Testing must confirm:

1. The caller is permitted to access the right object in the vault or the right signing mechanism.
2. The connecting side verifies the exact host identity per policy.
3. The server accepts the expected public key or certificate for the right account.
4. Minimal test tasks are permitted and out-of-scope privileges are restricted as designed.
5. Results are correlated with key reference, fingerprint, resource, acting identity, and session.

Use a fresh SSH connection to verify. Living multiplexed connections or old sessions may bypass fresh authentication, making the test look like the new key was used. For tests verifying a specific key, also control keys from agents, client configurations, and fallback authentication mechanisms. If the server requires additional factors, testing must include that full policy.

Where possible, cross-check the fingerprint or certificate ID accepted by the server in authentication evidence. A success log showing only the account name may be insufficient to prove which key was used. Do not enable trace levels that expose private keys, passphrases, or sensitive session data.

Task tests must be safe and approved: read status information or run a bounded diagnostic task, rather than trying impactful administrative commands. Being able to log in does not prove the account has least privilege; target-side privileges must be evaluated separately.

## 9. Controlled Key Replacement After Import

### 9.1. Why Replace Existing Keys?

When a private key was previously distributed widely, importing one copy into the vault does not revoke other copies. Transitioning to a new key pair re-establishes the distribution boundary. This only achieves its goal if the old public key is removed from all authorization sources in the inventoried scope and consumers migrate to the new mechanism.

There may be exceptions not replaced immediately due to operational dependencies. Exceptions must record clear justification, owner, remaining risk scope, and resolution deadline. Do not describe an old key still used outside PAM as fully controlled.

### 9.2. Add, Verify, Transition, Revoke Flow

With a static public key model where the platform allows multiple simultaneously authorized keys, a common flow is:

```mermaid
flowchart TD
    A[Generate and protect new key pair] --> B[Add new public key with right restrictions]
    B --> C[Verify with fresh connection via operational path]
    C --> D{All targets and consumers pass?}
    D -->|No| E[Maintain transition state and handle errors]
    E --> C
    D -->|Yes| F[Migrate consumers to new key]
    F --> G[Remove old key privileges at effective sources]
    G --> H[Verify new key and check old key revocation]
    H --> I[Close change and hand over monitoring]
```

Steps must be explicitly interpreted:

1. **Prepare new key:** generate in an approved trusted component or receive via supported mechanism; protect the private key, determine fingerprint, and attach an operation ID. Verify recoverability if required by the retention model.
2. **Grant new authorization:** update the public key or authorization source for the right account, right target, and right constraints. The new key must not accidentally receive broader privileges than the old key or current needs.
3. **Verify each target:** using the new key version from the vault or attached signer, open a fresh connection and perform a minimal test.
4. **Migrate consumers:** update jobs, brokers, or workloads to use the new key reference. Confirm each consumer with a fresh authentication, not merely by editing configs.
5. **Revoke old key:** remove the old public key or related rights at all effective sources; update centralized management sources as well to avoid re-introduction.
6. **Reconcile:** confirm the new key still works and the old key is no longer authorized within committed scope. If testing rejection of the old key, do so only per approved plan with bounded attempts.
7. **Conclude:** handle old private key copies and temporary data per policy; retain evidence, accountable person, and next review schedule.

There is no single atomic transaction spanning the vault and all SSH servers. Track state separately for each tuple `(key, account, resource, authorization source)`. One target succeeding does not substitute for other targets' results.

For example, after adding the new public key to two machines, the first verifies successfully while the second has not synced the key source. The workflow must maintain transition state, diagnose the second target, and avoid deleting the old key across the board. If policy allows independent per-target completion, specify that boundary and corresponding consumers clearly.

### 9.3. Idempotency and Partial Failures

Every key-replacement operation needs an operation ID and reconcilable state. If an update response is lost, a retry must check actual state before appending another public key line. Add operations must not accumulate duplicate lines; delete operations must identify the exact key and authorization relationship, preserving unrelated entries.

Public key lines may contain different options or appear across multiple sources. Searching only by comment or deleting the first line matching a name is insufficient to prove revocation. Reconcile fingerprints and effective authorization scopes; also consider certificate paths if that key could obtain valid certificates.

Management locks scoped by account or appropriate boundary prevent two controllers from modifying configs concurrently. When outcomes are unknown, maintain incomplete state and re-read authoritative sources. Do not repeatedly generate multiple key pairs to try your luck or overwrite entire configurations.

### 9.4. Recovery and Revocation During Incidents

If the new key does not yet work while the old key remains allowed, a bounded transition window can be kept for troubleshooting. If the old key is suspected of compromise, do not treat restoring privileges for the old key as the default rollback. An independent administrative path or another approved new key is required to recover safely.

Deleting a public key usually prevents new authentications along that path, but does not automatically terminate all open sessions. During emergency revocation, identify and handle open sessions, multiplexed connections, tunnels, or additional privileges created during the session per incident response policy.

Blocking private key reads in the vault only prevents fetching new copies through the vault; it does not remove signing capability from already extracted copies. Revocation enforcement must act on target-side trust, certificate issuance policies, or corresponding denial mechanisms.

## 10. Restricting Usage Privileges After Onboarding

### 10.1. Vault Permissions and Target Permissions

A vault policy allowing reading a private key does not limit commands the target account can run. Least privilege must be enforced at the account, OS permissions, privilege-escalation rules, and appropriate session constraints.

A target account with a full shell or unrestricted privilege escalation can nullify narrow diagnostic goals. If the job only needs a status report, design tasks and permissions fitting that exact need rather than granting a generic administrative shell.

### 10.2. Public Key and Session Constraints

Some OpenSSH mechanisms support per-key restrictions; platforms and connectors must support proper configuration. The examples below illustrate control intent, not a configuration line applicable to every account:

| Illustrative Constraint | Meaning | Limitations to Understand |
|---|---|---|
| `from=` | Restricts accepted source addresses | Must use the address the target actually observes, possibly a broker or NAT |
| `command=` | Forces running a specific command or handler | Program must validate input; do not pass arbitrary original commands to shell execution |
| `no-agent-forwarding` | Disallows SSH agent forwarding over that connection | Does not prevent other methods if the user already obtained the private key |
| `no-port-forwarding` | Blocks SSH port forwarding via that mechanism | Does not automatically block all network access created by programs on the target |
| `no-pty` | Does not allocate a pseudo-terminal | Not synonymous with prohibiting all non-interactive commands |
| Forwarding target restriction | Narrows network destinations of permitted channels | Must coordinate with network policy and actual task types |

Forced commands can affect file transfers, automated tools, and subsystems; test exact tasks rather than assuming a working key means all protocols work. If using a wrapper to handle original commands, an allowlist of permitted tasks and safe argument handling are needed, not just prefix string matching.

Agent forwarding is also a delegation relationship: downstream machines can request the agent to authenticate while the forwarding channel remains open. Enable only when needed with a clear trust model; not exporting the private key does not by itself eliminate risks of using signing capability.

### 10.3. JIT/JEA and Short-Lived Certificates

A static public key usually does not expire automatically merely because the vault record has an expiration date. JIT requires enforcement mechanisms, such as authorizing into the key source for a time window or issuing short-lived certificates per appropriate policy. When the window ends, the system must also handle running sessions as required.

JEA requires genuine task restrictions, such as permitted diagnostic programs and narrow account rights. A policy named `readonly` does not prove an SSH session cannot edit configs or elevate privileges.

For certificates, manage recipient identities, principals, validity periods, and permitted options. Short-lived certificates limit when authentication can start; they do not automatically guarantee open sessions close right when the certificate expires.

## 11. Example: Migrating a Workload to a Managed Key

Suppose workload `reporting-runner` logs into account `report-reader` on two production reporting servers to run a status-reading task. The old private key is copied inside the runner's configuration. The system owner confirms only two targets are in change scope and the task requires neither an interactive shell nor tunnels.

A plan may include:

1. Inventory the old fingerprint, authorization sources on both servers, active copies, and effective privileges of `report-reader`.
2. Create a new key in an approved component; protect the private key, assign ownership, and permit only the workload identity to use that exact object.
3. Add the new public key on both targets with task restrictions and source addresses matching the actual access path. Preserve unrelated configs and check centralized management sources.
4. Have the workload test a fresh connection to each target using the new key, verify host identity, and run the status-reading test.
5. Switch operational configuration to the new key reference; test-run the full job with fresh connections.
6. Remove the old key's privileges on both targets and related config sources; verify revocation per plan.
7. Handle old private key copies within control scope, record remaining limitations, and hand over monitoring.

If the runner uses an SSH agent or long-lived cache, the configuration migration step must include verifying the actual key was used. If the legacy program attempts to open a tunnel while the new design prohibits tunnels, fix the workflow or adjust approved requirements; do not silently drop restrictions just to make the test pass.

The completion record must specify each target that received the new public key, which fingerprint each test used, which workload ran it, and where the old key was deauthorized. If one server remains unprocessed, report incomplete scope rather than merging into a generic success outcome.

## 12. Common Mistakes When Onboarding SSH Keys

| Symptom | Causes to Check | Procedural Handling |
|---|---|---|
| Vault accepts file yet broker cannot use it | Wrong format, unsupported key type, missing passphrase, or missing signer integration | Keep unverified state; confirm integration capabilities before altering formats |
| Public key and private key mismatch | Imported wrong version or relied on file labels | Cross-check derived public key, fingerprint, and ownership profile |
| Connection succeeds yet not with expected key | Agent, client config, multiplexed connection, or fallback authentication | Create controlled fresh connection and cross-check auth evidence |
| Server rejects added key | Wrong account, wrong authorization source, file permissions, or unsuitable auth policy | Diagnose exact failure layer; do not blindly relax all controls |
| New key only works on one target | Config source out of sync or missing a binding | Track per-target results, keep transition state, and handle missing part |
| Old key reappears after deletion | Config management tool still pushes old data | Fix authoritative source and reconcile state after sync |
| Old key can still log in | Another authorization source, duplicate record, or valid certificate path remains | Fully inventory trust paths and execute appropriate revocation |
| Hardware key cannot run in job | Requires interaction or incompatible signing protocol | Choose supported integration; do not emulate exporting private key or drop protections |
| New key logs in yet task fails | Forced command, forwarding restriction, or account privileges differ from requirements | Verify approved needs and test exact tasks; do not broaden rights arbitrarily |
| Public key deleted yet old sessions stay active | Revoking auth path does not automatically end sessions | Monitor and terminate related sessions or tunnels per policy |

Do not use a login error as a reason to automatically delete all source constraints, skip host key verification, or grant a full shell. Onboarding results must show the controlled flow works properly, not just that a way into the server was found.

## 13. Evidence and Post-Onboarding Monitoring

A useful evidence chain must connect:

```text
Owner profile
    -> key reference and fingerprint
    -> account / resource / authorization source
    -> usage authorization decision
    -> broker, workload, or signing call
    -> authentication and session outcome
    -> key replacement, revocation, and reconciliation
```

Events should contain server-side timestamps, actor, operation type, result, reason code, key reference, fingerprint or certificate ID, resource, account, and operation ID. When administrative sessions occur, supplement with the actual user identity and session ID; do not retain only the shared target-side account name.

Do not write private keys, passphrases, secret object contents, or vault access tokens to logs. Public keys are not secrets, yet fingerprints are usually enough for reconciliation and reduce stored data. Session contents, command arguments, and resource metadata may also be sensitive, requiring appropriate viewing rights and retention periods.

Monitor the following signals:

- Key used at resources or accounts outside approved bindings.
- Public keys added, deleted, or having options altered outside management workflows.
- Keys marked revoked still appearing at effective authorization sources.
- Repeated consecutive auth failures, possibly from unmigrated consumers or misconfigured sources.
- Private key exports or inappropriate usage policy modifications.
- Owner, workload, or usage purpose no longer valid.

Detection capability depends on actual log sources and control points. A vault secret-read event does not prove the secret is used in only one place; once a private key has left the vault, coordinate target logs, network source controls, and trust management.

For certificates, add issuance info and principal scopes. If using revocation mechanisms like deny lists or KRLs on supported servers, ensure they are distributed and actually enforced at relevant targets. Having a revocation record at the issuing service is insufficient to prove target machines received and enforced it.

## 14. Acceptance Criteria

The following checklist can be used to determine scope completion:

- [ ] Owner, usage purpose, identity type, and environment are confirmed.
- [ ] Public key and private key or signer are cross-checked via appropriate mechanism; fingerprint is tied to the right profile.
- [ ] All accounts and resources in onboarding scope have bindings established, with clear authorization sources.
- [ ] User keys, host trust, and certificate signing rights are distinguished; no CA keys or host keys mistakenly imported as user keys.
- [ ] Private keys and passphrases, if any, are protected per chosen model; secret export rights are restricted.
- [ ] Broker or workload identities hold narrow privileges; session openers are identified by personal identity when required.
- [ ] Access paths verify exact host identity and satisfy full authentication policy.
- [ ] End-to-end tests used a fresh connection and the exact expected key or certificate on each target.
- [ ] Necessary tasks work, while out-of-scope privileges, tunnels, or escalation paths are constrained by appropriate enforcement mechanisms.
- [ ] If transitioning to a new key, consumers switched, old key rights were reconciled, and unrevoked parts are clearly documented.
- [ ] Partial-failure handling and independent administrative paths exist; not solely dependent on the key being replaced.
- [ ] Evidence, alerts, operational contacts, and next review or key-replacement plans exist.

Acceptance must clearly state the control level: storage-only, brokered usage, workload usage, key-replaced, or holding exceptions. A non-exportable hardware key and a previously distributed private key file carry different lifecycle risks, even though both use SSH.

Do not set rotation schedules out of habit while ignoring safe transition capability. Replacement cycles and conditions must follow policy, risk, suspected compromise events, and platform capability; each replacement must still control bindings, consumers, and revocation.

## 15. Design Exercise

In a lab exercise, suppose there are two reporting servers and a workload running a status-reading job. Use dummy data and an authorized environment; do not put real private keys into documentation or shared systems.

1. Diagram relationships among owner, workload, key reference, two target accounts, and each server's authorization source.
2. Specify how to cross-check the key pair and distinguish user key fingerprints from host keys. State what evidence proves the right server was reached.
3. Design vault permissions and target constraints for the status-read-only task. Explain why disabling PTY alone is insufficient to restrict commands.
4. Describe a test with a fresh connection, how to rule out reusing old sessions or other keys, and how to know the fingerprint was accepted by the server.
5. Build a transition table from old key to new key per target: added, verified, consumers migrated, old revoked, and reconciled.
6. Handle the scenario where the first server uses the new key, the second is out of sync, and a job still keeps the old key in an agent.
7. Describe revocation when the old private key is suspected of compromise, including open sessions and trust sources that could re-authorize it.

The result must prove three things: the key is protected and used by the right subject, target-side privileges are properly scoped, and replacement or revocation takes real effect. That is the basis for bringing SSH keys under PAM management rather than merely centralizing another copy of a private key.

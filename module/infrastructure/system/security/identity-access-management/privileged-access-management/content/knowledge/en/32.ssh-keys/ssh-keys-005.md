# Key rotation in privileged SSH access management

## 1. Objectives and scope

An SSH key generated securely can still become a risk after months of use: the owner transfers teams, a private key copy lingers on an old CI machine, the public key remains on a server whose administrator changed, or the target account's privileges grew beyond initial needs. **Key rotation** is the process of replacing the active key pair with a new key pair, migrating consumers to the new key, and revoking authentication capability for the old key.

In PAM — Privileged Access Management — the goal is not merely having a new key file. The process must answer:

- Which person or workload owns the key, which accounts can it access, and for what purpose?
- Does the new key already work across all required access paths?
- Where is the old key still accepted, including bastions, configuration copies, and standby servers?
- Who approved, who deployed, and what evidence proves revocation?

This lesson focuses on **authentication keys for users or workloads connecting to SSH servers**. Do not equate this key type with SSH host keys, SSH certificate authority keys, account passwords, or vault access tokens.

After this lesson, you will be able to plan rotation for administrative and service accounts, implement a bounded overlap period, verify the exact key in use, revoke old keys, and handle exceptions without losing incident response capability.

## 2. What does rotation actually change?

Suppose the `deploy` account on a server accepts public key `K_old`. The corresponding private key is held by an application deployment workload. A successful rotation produces the following state:

```text
Before rotation:
  Workload uses private K_old
  Server accepts public K_old

During transition window:
  New workload uses private K_new
  Server temporarily accepts public K_old and public K_new

After rotation:
  Valid consumers use private K_new
  Server no longer accepts public K_old
  Copies of private K_old are handled per policy
```

The decisive point lies on the **authentication acceptance side**. Deleting a private key from one laptop does not revoke copies someone else holds. Conversely, removing the public key from everywhere it is accepted can block new authentication even if a private key copy still exists.

| Operation | Is it a complete rotation? | Reason |
|---|---|---|
| Renaming `id_ed25519` | No | Key pair and authentication privileges do not change |
| Changing private key passphrase | No | Public key remains identical; old private key copies may still work |
| Generating a new key pair and keeping both indefinitely | No | Old key remains a valid access path |
| Editing the public key comment | No | Comment changes neither key material nor authentication privileges |
| Deploying new key, migrating consumers, revoking old key, and verifying | Yes | Both usage path and authentication acceptance path have transitioned |

A **fingerprint** is the hash digest used to identify a public key. In operational workflows, use fingerprints to match keys; filenames and comments are only supporting metadata because they can be changed or duplicated.

## 3. Distinguishing SSH key lifecycles

A system may contain multiple key types simultaneously. Applying the wrong workflow produces false evidence or unnecessary disruption.

| Key type | Role | Where changes are required during rotation |
|---|---|---|
| Administrator SSH key | Proves human accessor identity | User device or keystore and server-side authorization sources |
| Workload SSH key | Authenticates pipelines, schedulers, or applications | Secret store, consumers, and server-side authorization sources |
| SSH host key | Proves SSH server identity | Server configuration and client trust data such as `known_hosts` |
| CA key signing SSH certificates | Signs user or host certificates | Signing system, trust anchor, and certificate transition plan |
| Hardware-resident key | Holds private key material inside a device | Register new public key, replace device, or update certificates per model |

**Host key** verification remains mandatory during user key rotation. Never disable server identity verification just to get a failing test to pass.

## 4. Choosing rotation timing by risk

Rotation can be triggered by an operational schedule or an event. There is no single cadence suited to every account and every organization.

### 4.1. Scheduled rotation

Cadence is determined by privilege level, resource sensitivity, how the private key is protected, usage observability, and internal requirements. A pipeline key with infrastructure administration rights must be managed differently from a key permitted only to run a read-only command on an isolated host.

A rotation schedule makes sense when the organization can actually execute migration and revocation. A policy mandating a very short cadence that requires manually copying private keys across many places can increase secret sprawl and error rates.

### 4.2. Event-driven rotation

Common triggers include:

- Personnel departure or role change, especially when a key was shared.
- Private key appearing in repositories, artifacts, tickets, logs, or lost devices.
- Signs of compromise on a related workstation, runner, or vault.
- Inability to identify the owner or all places where the key is used.
- Changes in organization-approved algorithms, formats, or storage policies.
- End of an emergency access window where temporary keys were issued.

When key compromise is suspected, prioritize isolation and revocation per incident response procedures. Do not by default keep the old key active through a normal transition window merely to avoid altering deployment schedules.

## 5. Building an inventory: one key can have many consumers and many targets

A common mistake is treating the relationship between a key and a server as a straight line. In practice, one key may be used by three runners to log in via a bastion to multiple server groups. Rotation is complete only when all relationships in scope have been handled.

```mermaid
flowchart LR
    V[Vault or secret store] --> C1[Deployment runner]
    V --> C2[Scheduler]
    V --> C3[Standby runner]
    C1 --> B[Bastion or proxy]
    C2 --> B
    C3 --> B
    B --> T1[Application server group]
    B --> T2[Maintenance host]
    B --> T3[Standby server group]
```

The diagram only represents access relationships; it does not imply private keys must be copied onto the bastion. Proxy or broker designs can use separate identities per hop.

A minimum inventory record should contain:

| Attribute | Illustrative example |
|---|---|
| Identity ID | `svc-deploy-prod` |
| Accountable owner | Platform team; with backup contact |
| Old key fingerprint | `SHA256:<fingerprint-old>` |
| Secret store | Logical path in vault; do not place private keys in inventory |
| Consumers | Primary runner, standby runner, periodic release job |
| Targets and accounts | Bastion, application server group; `deploy` account |
| Authorization source | Centrally managed `authorized_keys` configuration |
| Privilege restrictions | Allowed commands, connection sources, forwarding per policy |
| Observed last use | Timestamp and log source; explicitly note observation limits |
| Rotation deadline | Consumer cutover milestone and old key removal milestone |
| Recovery plan | Tested independent administrative path |

Do not infer “the key is no longer used” simply because no logs appeared for a day. A workload may run only at month-end, or an access path may not forward logs to the central system.

### 5.1. Inventory sources that could restore the old key

Do not search only for public keys on running machines. Identify configuration sources that could reintroduce the old key:

- Configuration management repositories and deployment tool inventory variables.
- VM images, cloud-init, bootstrap scripts, and autoscaling templates.
- Centralized key provisioning data via `AuthorizedKeysCommand` or equivalent mechanisms.
- Snapshots, standby environments, and server recovery workflows.
- Secret versions, runner caches, and infrequently run job configs.

If you only edit a file on one server, the next configuration convergence run may add the old key back. Authoritative declarative sources must be updated first or synchronized with runtime changes.

## 6. Designing a two-phase rotation

For planned rotations, the typical pattern is **expand then contract**: add the new authentication path, verify operation, then remove the old authentication path.

```mermaid
flowchart TD
    A[Inventory and approve scope] --> B[Generate new key in trusted location]
    B --> C[Add new public key with approved privileges]
    C --> D[Test using a fresh connection]
    D --> E[Migrate all consumers]
    E --> F[Observe and verify coverage]
    F --> G[Remove or revoke old key]
    G --> H[Test new key succeeds and old key rejected]
    H --> I[Dispose of old copies and retain evidence]
```

### 6.1. Prerequisites before starting

1. Confirmed identity owner and full list of consumers and target hosts in scope.
2. Defined cutover window, overlap end time, and accountable decision maker.
3. Independent administrative path for recovery if updates go wrong. Never rely solely on a single open SSH session.
4. Ability to update authoritative configuration sources, not just manually patch current runtime state.
5. Test plan covering authentication, business tasks, and old key revocation.
6. Policy for handling old private keys, secret versions, caches, and backups.

### 6.2. Bounding the overlap window

While both public keys are accepted, the authentication surface is not reduced: both old and new keys can open access. Therefore, the overlap window must have a deadline, scope, and overdue alerting mechanism.

For example, a change window may require consumers to switch within an approved maintenance period, followed by enough verification time to cover critical jobs. These milestones are risk-based operational decisions, not automatic SSH properties.

Never use “wait a bit longer to be safe” as an excuse to keep the old public key indefinitely. Consumers unable to cut over on time need an owner, justification, exception expiration, and explicit privilege restrictions.

## 7. Creating and managing the new key

### 7.1. Create a new key identity without overwriting the active key

The example below uses OpenSSH on a Linux or Unix administrative host. This is a practice template; select algorithms and storage per approved environment and policy. Do not run templates verbatim on production systems before confirming accounts, targets, and matching privileges.

```bash
# Run in a trusted terminal of the key owner.
# A new filename avoids overwriting the active private key.
ssh-keygen -t ed25519 \
  -f "$HOME/.ssh/pam_deploy_next" \
  -C 'svc-deploy-prod rotation-next'

# Record the new public key fingerprint.
ssh-keygen -l -E sha256 -f "$HOME/.ssh/pam_deploy_next.pub"
```

For user-held keys, enter a passphrase at the prompt and protect the device per policy. Do not put passphrases into command-line flags, scripts, tickets, or logs. If the environment requires another algorithm or hardware device, follow the approved approach rather than forcing the example above.

For workloads, choose a key provisioning mechanism the workload can use safely: vault, controlled agent, broker, or appropriate short-lived identities. Do not solve non-interactive execution by copying unprotected private keys into shared images.

### 7.2. Distribute the right components

- **Public key** goes to the SSH server's authorization source along with approved restrictions.
- **Private key** goes only to places permitted to perform authentication. Never distribute private keys across all target servers.
- **Fingerprint and metadata** go into change records, inventory, and verification evidence.

A new key does not automatically inherit all historical privileges of the old key. This is an opportunity to re-check least privilege: target account, allowed commands, connection sources, agent usage, port forwarding, and validity duration.

### 7.3. Do not treat the vault as proof that rotation is complete

Creating a new secret version only proves the vault stored new material. Consumers may still cache the old version, read a pinned version, or have not restarted as designed.

Explicitly confirm:

1. The new public key has been deployed to all required targets.
2. Consumers actually read the new version, not merely have permission to read it.
3. Consumers have opened new connections using the exact new key identity.
4. Old versions have been restricted or disabled per plan.

Changing secret read permissions does not revoke a private key a consumer already fetched earlier. The server side must still stop accepting the old public key.

## 8. Deploying the new public key without widening privileges

In the `authorized_keys` model, manage the **entire authorization line**, including options and public key. If the old key was restricted by source address or forced command, adding the new key as an unrestricted line widens privileges when the goal was only rotation.

Conceptual example:

```text
# Transition state, generated by configuration management.
<approved-options> ssh-ed25519 <public-key-old> owner=svc-deploy-prod
<approved-options> ssh-ed25519 <public-key-new> owner=svc-deploy-prod
```

Strings inside `<...>` are placeholders, not configuration to copy verbatim. Verify option compatibility on the target system and ensure corresponding restrictions remain effective.

Key deployment principles:

- Check the actual public key path. `AuthorizedKeysFile` may use a non-default location or declare multiple files.
- Preserve directory and file ownership and permissions required by the SSH server. On Unix, `.ssh` mode `700` and `authorized_keys` mode `600` are common for personal accounts; still check ownership, parent directories, and local management mechanisms.
- Update in a way that avoids half-written files, such as writing a temporary file and atomically replacing via configuration management. Replacement must preserve ownership, mode, and required security contexts.
- Do not delete lines based on comments like `old-key`. Match exact public key material or fingerprints using key-aware tools.
- Do not use an “enforce single key” action on a shared file without knowing all other legitimate identities in that file.

With OpenSSH `authorized_keys` files, file updates typically apply to subsequent authentication attempts without restarting the service. If changing `sshd` configuration or other key provisioning mechanisms, follow the environment's specific validation and reload process.

## 9. Testing the right key, right connection, right privileges

An “SSH succeeded” message does not prove rotation succeeded. The client might have used a different key in the agent, a different authentication method, or a pre-authenticated connection.

### 9.1. Verify fingerprint and target identity

Before testing, record the new key's fingerprint and compare it against the deployed public key. On the client side, verify the host key using pre-prepared trust data. Do not accept results from an unverified server connection as valid evidence.

In this lab, assume:

- Target host is `app01.example.internal`, accessed directly on port `22`.
- Target account is `deploy`.
- Host key is verified and stored in the proper `known_hosts` store.
- New key has been added server-side with approved privileges.

An interactive test command for the new key:

```bash
ssh -F /dev/null \
  -p 22 \
  -i "$HOME/.ssh/pam_deploy_next" \
  -o IdentitiesOnly=yes \
  -o PreferredAuthentications=publickey \
  -o PasswordAuthentication=no \
  -o KbdInteractiveAuthentication=no \
  -o StrictHostKeyChecking=yes \
  -o ControlMaster=no \
  -o ControlPath=none \
  -o ForwardAgent=no \
  deploy@app01.example.internal 'id -un'
```

Meaning of options in the test:

| Option | Issue eliminated |
|---|---|
| `-F /dev/null` | Hidden client config that could add identities or change access routes |
| `-i` with `IdentitiesOnly=yes` | Narrows selection to the specified identity; still verify fingerprint |
| Prefer only `publickey`, disable password and keyboard-interactive | Avoids succeeding via another authentication method |
| `StrictHostKeyChecking=yes` | Requires server to be pre-trusted before testing |
| `ControlMaster=no`, `ControlPath=none` | Prevents reusing a multiplexed connection authenticated with the old key |
| `ForwardAgent=no` | Prevents extending agent usage to the target host during the test |

`-F /dev/null` also drops bastion configs, custom ports, and system-specific options. For access paths via proxies or bastions, use a controlled test config explicitly declaring each hop; do not copy a direct-access command and conclude the system is broken.

If the account is restricted to a forced command, `id -un` may be disallowed or may not reflect the command actually executed. In that case, test the exact permitted task and use server-side logs to confirm the account, key, and authorization decision.

### 9.2. Testing non-interactive workloads

A successful test on a laptop does not prove production runners switched keys. Run a test task from the consumer's actual environment with:

- Confirmed secret version.
- Ability to unlock the private key through the approved mechanism.
- Fresh SSH connection and observed authentication fingerprint.
- Minimal meaningful business task with low impact.

`BatchMode=yes` can be used so the test does not hang waiting for input. However, a passphrase-protected private key without an agent or suitable unlocking mechanism fails immediately on the client. That failure does not prove the server rejected the public key.

### 9.3. Verify privilege boundaries

After authentication, test both an allowed case and a disallowed case in an approved test environment. For example: the job can run the approved deployment command, yet cannot open an arbitrary administrative shell or create tunnels when policy forbids them.

Do not run a test capable of modifying production data outside change scope. Evidence must demonstrate the new key works **with the right privileges**, not just that it works by any means.

## 10. Revoking the old key and verifying outcomes

### 10.1. Close places accepting the old key

Once required consumers have migrated and conditions to end the overlap phase are met:

1. Remove the old public key from authoritative configuration sources.
2. Deploy the change to all targets, accounts, and authorization paths in scope.
3. Update bootstrap and recovery sources so the old key does not reappear.
4. Restrict or disable read access to the old secret version per policy.
5. Clean caches and old private key copies in controlled locations.

If using a revocation list mechanism such as an OpenSSH KRL via `RevokedKeys`, ensure servers actually use that list and data is fully distributed. A new KRL file sitting in a repository does not block authentication yet. When updating, preserve still-valid revocations; do not accidentally overwrite the entire list with a single new entry.

Do not assume removing one line from `authorized_keys` handled other sources such as a second authorization file, centralized lookup source, or certificate authentication path.

### 10.2. Negative testing must have a definite cause

Testing the old key must prove it is rejected at the exact authorization point. The following outcomes are **insufficient**:

- Server is offline or DNS fails to resolve.
- Client cannot find the private key file.
- Private key has a passphrase that the test harness cannot unlock.
- Host key mismatch stops the client before user authentication.
- Account is locked for another reason, causing both old and new keys to fail.

A controlled test method uses a dedicated test client temporarily authorized to use the old key under approval, permitting only public key authentication with that identity and opening a new connection to the target. Reconcile logs to confirm **the exact old fingerprint was offered and rejected**. Simultaneously test the new key to prove the access path still works.

If using an agent for testing, restrict the agent and permitted identities; do not let the client fall back to another valid key. With OpenSSH, specifying the matching public key file via `-i` can select a key whose private key resides in the agent, yet you must ensure the agent actually holds the key under test and verify the fingerprint. Do not retain the old key longer than needed solely for testing convenience.

Client debug logs can contain hostnames, usernames, fingerprints, and internal paths. Store only necessary parts in controlled locations; do not enable secret logging or attach private keys to change records.

### 10.3. Key revocation does not terminate already-open sessions

Removing a public key normally prevents **new authentication attempts**, without automatically closing previously authenticated SSH sessions. Multiplexed connections, bastion sessions, background processes, and privileges obtained during an earlier session may remain active.

If rotation is part of incident response, evaluate and handle active sessions, alternative access channels, spawned tasks, and unauthorized changes. Do not mark an incident contained simply because an old key test returned rejection.

### 10.4. Handling old private keys and backups

Deleting a file on one device does not guarantee removal of all copies, especially across snapshots, SSDs, backups, or cloned artifacts. The workflow must identify controlled locations, revoke read permissions, clear caches, and apply appropriate retention policies.

Backup copies may have to be retained under recovery or investigation policies. In that case, access controls and server-side revocation state must remain enforced; recovery tests must ensure backups do not reintroduce old public keys onto systems permitting login.

## 11. Migrating consumers safely: canary, caches, and update ordering

Across multiple servers or consumers, splitting rollout into small batches helps catch errors early. A canary must represent the access path and workload type under test, not just the easiest host to log into.

Example plan for three consumer groups:

| Phase | Change | Gate to proceed |
|---|---|---|
| Preparation | Create new key, update authorization sources, verify recovery path | Fingerprint, privileges, and scope confirmed |
| Canary | Cut over one test runner against a representative target group | Fresh connection and minimal task succeed with new key |
| Expansion | Cut over primary runner, scheduler, and standby runner | Evidence each consumer fetched and used the new key |
| Revocation | Remove old key across all acceptance sources in scope | Old key rejected; new key still works |
| Completion | Clean secret versions, caches, update inventory and records | No exceptions lacking owner and remediation deadline |

For consumers running only on long intervals, execute an approved test run or verify via an equivalent test mechanism. Do not keep the old key for weeks solely waiting for the next scheduled run without formal exception management.

### 11.1. Secret versions must be explicitly tracked

An alias like `current` is convenient for administration yet can be cached. A pinned version supports reproducibility yet will not switch automatically when an alias moves. Whichever mechanism is chosen, you must know when consumers pick up the new version and what evidence shows it.

Do not assume a restart is always the only way or always sufficient. An application may read secrets on every connection, load once at startup, or receive keys via a sidecar. The rotation plan must match actual consumer behavior.

### 11.2. Avoid sharing one key across environments

Using separate identities and keys for production, staging, and independent workloads limits blast radius during rotation or key compromise. If a legacy key was shared across multiple environments, the inventory and revocation plan must cover all of them, not only the environment where an issue was noticed.

## 12. Rollback and error handling

Rollback must restore service without abandoning privilege control. Before making changes, clearly define rollback for the **consumer**, for **accepted public keys**, and for the **secret store**; these may be three different operations.

| Situation | Priority check | Action within approved scope |
|---|---|---|
| New key fails to authenticate | Fingerprint, account, key path, owner, and mode | Fix config source or revert consumer within valid overlap window |
| Test client succeeds yet job fails | Secret version, agent, cache, config, and runner read permissions | Fix consumer and retest from the job's actual runtime |
| SSH succeeds yet task is denied | Forced command, options, account permissions, and app permissions | Restore exact approved privileges; do not open a broad shell to bypass error |
| Subset of servers has not received new key | Rollout status and target connectivity | Pause revocation on unready subset; manage time-bounded exception |
| Old key reappears after removal | Images, bootstrap, repos, or configuration convergence tools | Fix config generation source, redeploy, and verify |
| Old key suspected compromised | Impact scope, open sessions, and related access paths | Use independent recovery path; never roll back to a suspected compromised key |

Do not use lowering host key verification, enabling broad root login, or adding an ownerless shared public key as a default recovery method.

If a failure occurs mid-rollout, record status per target and per consumer. A single “rollback succeeded” line without coverage details can hide mixed state: some places using the old key, some the new key, and some accepting both.

## 13. Evidence and completion criteria

A rotation may work technically yet remain insufficient to close a change record without proving scope and revocation outcomes.

Records should include:

- Change or incident ID, rotation reason, scope, and approving owner.
- Old and new key fingerprints and related identities.
- Authorization configuration version, secret version, and rollout target list.
- Evidence of consumers using the new key over fresh connections.
- Results of permitted tasks and appropriate privilege-restriction tests.
- Evidence that the old key is rejected across authorization paths in scope.
- Overlap end timestamp and handling of old sessions when required.
- Cleanup outcomes for caches, secret versions, bootstrap sources, and exceptions.

Never record private keys or passphrases in evidence. A log of fingerprints, timestamps, targets, and authentication results is normally more useful than a terminal screenshot containing uncontrolled data.

### 13.1. Sample acceptance criteria

```text
[ ] Owner and consumer/target scope confirmed.
[ ] New key generated and held in approved custody.
[ ] New public key has exact required privileges and restrictions.
[ ] All consumers in scope use the new key over fresh connections.
[ ] Old key no longer accepted across relevant authorization sources.
[ ] Old key test fails due to authentication rejection, not client/network errors.
[ ] New key still authenticates and runs intended tasks after revocation.
[ ] Bootstrap, autoscaling, and recovery sources do not reintroduce old key.
[ ] Caches, secret versions, and old copies handled per policy.
[ ] Remaining exceptions have owner, deadline, and privilege constraints.
[ ] Evidence stored and inventory updated.
```

Useful operational metrics include on-time rotation completion rate and elapsed time from starting consumer cutover to revoking the old key. Also track ownerless keys, overdue keys, and recurrences of previously revoked keys. Never use only “number of new keys created” to evaluate outcomes.

## 14. How do SSH certificates change the workflow?

With SSH certificates, the client holds a private key and a CA-signed certificate. Certificates can bound validity windows and principals, reducing distribution of individual long-lived public keys to every server.

However, distinguish three operations:

1. **Renewing or reissuing a certificate:** may still use the same underlying key pair.
2. **Rotating the client key pair:** generates a new private/public key and issues an appropriate certificate for the new key.
3. **Rotating the CA:** shifts trust anchors and signing authority; carries a larger blast radius.

Short-lived certificates do not automatically protect a compromised private key if the system still lets a compromised identity request new certificates. Certificate issuance permissions, approval conditions, validity windows, principals, and corresponding revocation mechanisms must all be managed.

When migrating from raw public keys to certificates, inspect coexisting authentication paths. If the old public key is still accepted directly in `authorized_keys`, stopping certificate issuance will not block that path.

## 15. Practical scenario: rotating a deployment key through a bastion

### 15.1. Context

The Platform team manages identity `svc-deploy-prod`. One SSH key is used by a primary runner and a standby runner to access an application server group through a bastion. The target account is restricted to running an approved deployment command. Public keys are distributed by configuration management; the private key resides in a vault.

During inventory, the team discovers the standby runner image is outdated and a maintenance job runs only periodically. There are no signs of key compromise; rotation proceeds as planned.

### 15.2. Execution

**Preparation:** identify old fingerprint, owner, both runners, periodic job, target list, and how the bastion authenticates each hop. Test an independent administrative path. Clarify exactly which key is rotating; do not assume both hops share the same identity.

**Generate and authorize:** create a new key in an approved location, store a new secret version in the vault, and distribute the public key with the exact reviewed restrictions. Also update bootstrap sources so newly provisioned hosts receive the right state.

**Canary:** switch one test runner to the new secret version. Open a fresh connection through the exact bastion path, verify the fingerprint on the relevant hop, and run a low-impact test deployment. Verify out-of-scope tasks remain blocked.

**Migrate consumers:** update the primary runner, standby runner, and periodic job. For the infrequently run job, perform an approved test execution rather than waiting for its next scheduled run. Confirm new images and configs do not continue loading the old secret version.

**Revoke:** remove the old public key from all relevant acceptance sources, converge configuration, disable fetching of the old secret version, and clear caches. Retest with the new key; run a negative test with the old key through the valid access path, matching exact fingerprint and rejection cause.

**Close change:** store coverage evidence across consumers and targets, update inventory, record old image cleanup results, and log overlap end time.

### 15.3. Mistakes to catch

If only the primary runner is migrated, daily pipelines run normally yet the standby runner fails during failover. If the team keeps the old key to avoid that failure without setting a deadline, rotation is unfinished. If the team removes the key from running servers while leaving the old public key in images or authoritative configs, the next provisioned server will restore the revoked access path.

## 16. Self-check questions

1. Why does changing a passphrase not replace rotating a key pair?
2. How can a successful SSH attempt still use the old key even though the test command specified the new key?
3. Why must standby runners and infrequent jobs be checked before ending the overlap window?
4. Does deleting a private key from the vault block copies a workload already fetched earlier?
5. An old key test exits with an error because of a host key mismatch: can you conclude revocation succeeded?
6. Does removing a public key terminate already-open SSH sessions?
7. When is rolling back to the old key no longer an appropriate option?
8. If a certificate is reissued while the underlying public key stays the same, is that a key pair rotation?

### Suggested answers

1. A passphrase protects the stored private key copy; the public key accepted by servers stays unchanged. An old copy may still use the old passphrase or have been decrypted beforehand.
2. The client may reuse an authenticated multiplexed connection, or config and agent settings may cause the test to use another identity. You must open a fresh connection, control offered identities, and verify fingerprints.
3. Those consumers may still hold the old private key or old secret version. Not seeing them run daily does not mean they have migrated.
4. No. Revocation must include servers stopping acceptance of the old public key; secret read permissions only govern future fetches.
5. No. The client never reached user authentication, so there is no evidence the old key was rejected by the authorization source.
6. Usually no. Separate workflows for active sessions and established privileges are needed when operations or incident response require them.
7. When key compromise is suspected, the owner is no longer valid, or policy forbids using that key. Use an independent recovery path and issue an appropriate new identity.
8. No. That is certificate replacement or renewal; key pair rotation must replace the underlying private/public key material.

## 17. Principles to remember

SSH key rotation is complete when legitimate consumers have moved to the new key and authorization sources in scope have stopped accepting the old key. Fingerprints serve as the key identity anchor; fresh connections and negative tests with clear root causes provide essential evidence.

In PAM, this process must tie to owners, least privilege, vaults, overlap deadlines, and audit evidence. Generating a new key is one step; controlling the entire transition and revocation is the required outcome.

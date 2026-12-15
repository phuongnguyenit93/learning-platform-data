# Migrate SSH Key

## 1. Goal of Migrating SSH Keys into PAM

Migrating SSH keys in a Privileged Access Management (PAM) program means moving an SSH access relationship into a management model with ownership, authorization policies, key-material controls, and usage evidence. This work may involve importing existing keys into a vault, replacing keys with a new key pair managed by PAM workflows, or transitioning to time-bounded SSH certificates.

The destination is not merely "being able to log in with the new key." After migration, the organization must be able to answer:

- Who or which workload is allowed to use a key to access which account, on which hosts?
- Where are access requests approved, and are there time limits and command-scope restrictions?
- How are private keys generated, held, used, and rotated?
- Where have access paths using the old key been closed?
- Can an instance of usage be traced back to the exact person, workload, request, and session?
- If cutover fails, who is permitted to roll back and what evidence proves safe recovery?

Running example throughout this lesson: a deployment job named `deploy-agent` uses account `release` on three application hosts. The old private key resides on the runner, and the public key was manually installed on the target account. The goal is to transition to a PAM-managed key, preserve approved deployment needs, remove the old private key from the runner, and prevent the old key from opening new SSH connections.

Migration does not automatically grant extra least-privilege controls. A key stored in a vault that still logs into a privileged account unrestricted from anywhere has not met the least-privilege objective.

## 2. Understand Precisely What Is Being Migrated

### 2.1. User Key Pairs and Trust Relationships

In SSH public-key authentication, the client proves it can perform a signing operation with the corresponding private key. The server checks whether that public key is accepted for the target account according to current configuration and policy. The private key does not need to be sent to the target server for standard SSH authentication.

Three object groups must be distinguished:

| Object | Role | Meaning in Migration |
|---|---|---|
| User or workload private key | Used to sign during authentication | Secret material; storage location and signing execution location must be controlled |
| Corresponding public key | Public identifier of the key pair | Reconciled against authorization sources for the target account |
| Public key acceptance rules | Binds key to account, access source, and usage limits | Must be migrated and verified alongside the key, not just copying the public key string |

A public key and access privileges are two different concepts. Knowing a key's fingerprint does not prove the key is only used in one place; the same public key may appear on multiple hosts and multiple accounts.

### 2.2. Do Not Confuse User Keys with Host Keys

**User keys** authenticate a client or workload to an account on a server. **Host keys** help the client authenticate the server it is connecting to.

This lesson focuses on migrating user keys. Do not import a server's private host key into a vault as a user login key. If migration simultaneously changes bastions, proxies, or connection targets, handle host identification as a clearly defined task: verify fingerprints or trust sources, update client configuration under control, and store evidence.

Do not disable host key checking just to make a cutover test pass. Connecting successfully to an unauthenticated host does not prove a safe migration.

### 2.3. Distinguish Static Keys from SSH Certificates

An SSH user certificate binds a public key to an identity, validity period, and constraints signed by an SSH certificate authority. This is not a TLS/X.509 certificate.

When migrating from static keys to SSH certificates, change scope also includes:

- Which CA the server trusts.
- Which principals are accepted for the target account.
- Certificate validity periods and issuance conditions.
- Revocation handling, CA failure, and clock-skew mechanisms.
- Whether legacy trust sources still permit static keys to log in.

Installing a new CA while still allowing all legacy static keys to be accepted leaves access paths outside certificate lifecycles.

## 3. Select the Target Model Before Moving Keys

Three migration approaches may apply. The choice must rely on PAM platform capabilities, SSH systems, cryptographic policies, and actual operational requirements.

| Approach | Execution | Points to Verify |
|---|---|---|
| Import existing private key | Bring key currently in use into PAM-approved managed area | No uncontrolled copies created; identify and handle old copies |
| Replace with new key pair | Generate new key, install new public key, switch client, then revoke old key | Both client and server switched; old key rejected across full scope |
| Transition to SSH certificates | Client uses key and certificate issued by server-trusted CA | Right principals, validity, constraints, and revocation; legacy static paths handled |

Importing an old key can be an intermediate step for inventory and management. It does not erase the risk of private key copies previously made. When distribution history is unclear, plan for key replacement rather than treating vault import as proof that only PAM possesses the key.

In the `deploy-agent` example, the team chooses to generate a new key pair for the workload. The new public key is authorized on three hosts; the private key is held in the selected secret management component. The runner uses an approved mechanism to request SSH operations for the specific job, rather than embedding a shared private key in a repository.

The target model must describe where the private key is actually used:

1. PAM or a broker holds the key and establishes the connection on the user's behalf.
2. The client is authorized to use an agent or signing service.
3. The workload receives the key through a controlled delivery channel and must manage the runtime copy's lifecycle.

These three approaches carry different risks. Do not assume every PAM integration keeps the private key entirely inside the vault. If the runtime receives a private key, the plan must cover file permissions, lifetime, memory or temporary disk usage, cleanup, and preventing leakage into logs.

## 4. Inventory by Access Relationship

### 4.1. List Edges, Not Just Key Files

The unit to migrate is an access relationship:

```text
Owner -> Client/workload -> Key or certificate
      -> Network path/bastion -> Target host -> Target account -> Execution privileges
```

One private key file may be used by multiple jobs. One target account may trust multiple public keys. Checking only one test machine will miss these dependencies.

For each relationship, record at minimum:

| Field | Content to Record |
|---|---|
| Owner | Accountable team, approver, and failure contact |
| Using identity | Specific user or specific workload |
| Client | Runner, jump box, container, device, or job using the key |
| Key identifier | Fingerprint with explicit format, key type, and metadata location |
| Target | Asset/host ID and SSH account |
| Authorization source | File, key lookup service, CA/principal, or corresponding config source |
| Restrictions | Network source, forced commands, forwarding, time windows, and OS privileges |
| Usage history | Last used, job schedule, and observation evidence |
| Target option | Import key, replace key, or SSH certificate |
| Cutover/rollback | Change window, executor, and trigger conditions |

Do not include private keys, passphrases, or vault-unlock credentials in the inventory table.

### 4.2. Fingerprints Aid Reconciliation, Not Privilege Inventory

The following example only reads a validly collected public key:

```bash
ssh-keygen -lf /secure-inventory/deploy-agent-old.pub
```

The output helps match the same key across sources. The comment field in a public key can aid lookup, but is not reliable proof of ownership: comments can be arbitrarily edited, left blank, or copied from another key.

It is also necessary to verify whether a public key in a configuration source is actually effective. An old file or one outside the path used by the SSH server does not prove current privilege.

Do not scan all home directories and copy private keys into one place to "take inventory." When key discovery is needed, use approved methods prioritizing metadata, public keys, and authorization configurations; handle secret material under separate procedures.

### 4.3. Find All Trust Sources

Key acceptance sources may include:

- Files configured via `AuthorizedKeysFile`.
- Programs or services invoked via `AuthorizedKeysCommand`.
- Configuration management systems regenerating authorization files.
- CA configurations and principal sources if using SSH certificates.
- Bastions, gateways, or intermediate devices holding separate key stores.
- Images, machine templates, bootstrap scripts, and recovery procedures that could reinstall old keys.

Do not assume every server uses a single `~/.ssh/authorized_keys` file. Verify actual configurations, including configurations applied specifically per user group or connection.

A key removed from a running machine can return on the next configuration run if configuration management still holds it. Therefore, declarative sources and runtime state both belong to migration scope.

## 5. Preserve Privilege Restrictions When Installing New Keys

A line in an authorization source may carry additional conditions. When replacing a public key, understand and retain necessary restrictions while re-evaluating overly broad privileges.

Illustrative example of an entry in `authorized_keys`:

```text
from="192.0.2.10",command="/usr/local/libexec/release-gateway",no-agent-forwarding,no-port-forwarding,no-X11-forwarding,no-pty ssh-ed25519 <PUBLIC_KEY_BASE64> deploy-agent-migration
```

This is an explanatory sample, not a configuration to copy verbatim. Address `192.0.2.10` is an illustrative documentation IP, the public key string is a placeholder, and the actual algorithm must follow approved policy and environment compatibility.

Points to verify:

- Whether the address observed by the server is the IP of the runner, NAT, or bastion.
- Whether the forced command validates inputs and only permits intended business actions.
- Whether the workflow genuinely requires PTY, port forwarding, or agent forwarding.
- Whether the target account has appropriate `sudo`, file permissions, and groups.
- Whether deployment mechanisms using shell, SFTP, or SCP are compatible with the forced command.
- Whether these conditions are equivalently expressed in the new certificate or broker model.

A forced command does not automatically guarantee JEA. If the invoked program allows arbitrary shell execution or modifying privileged files, privilege scope remains broad. Similarly, issuing a key for a bounded window does not automatically terminate open SSH sessions.

Do not enable agent forwarding just to make migration run easily. Agent forwarding can allow the receiving side to forward signing requests to the agent while the connection remains open, even if it does not directly expose private key bytes.

## 6. Prepare the Change Plan

### 6.1. Create Separate Plans per Dependency Group

Group assets by common owner, client, network path, and key management method. Start with an observable and recoverable group. Do not apply a single bulk change wave to differently configured machines merely because they trust the same fingerprint.

A plan can be described with metadata as follows:

```yaml
migrationId: pam-ssh-deploy-wave-01
identity:
  kind: workload
  name: deploy-agent
targetAccount: release
assets:
  - app-01
  - app-02
  - app-03
keyReferences:
  old: inventory:key-old
  new: pam:key-new
strategy: replace-key
changeOwner: platform-operations
approvalRef: change-approved
overlap:
  required: true
  owner: platform-operations
  deadline: change-window-end
validation:
  positive:
    - fresh-authentication-with-new-key
    - approved-deployment-workflow
  negative:
    - old-key-rejected-after-revocation
    - unauthorized-source-rejected
rollback:
  trigger: deployment-or-authentication-gate-failed
  authority: change-owner-and-security
  channel: approved-recovery-path
```

This is a vendor-neutral plan template, not an import schema for a PAM system. Key references are identifiers only; they contain no secret material. Actual timestamps, measurement conditions, and approvers must be filled out explicitly in the deployment plan.

### 6.2. Define the Recovery Channel Before Changing Anything

A tested recovery path is required, such as a controlled console or an approved break-glass procedure. Do not rely solely on "an already open SSH session," as that session may drop or lack privileges to fix configurations.

Before cutover, confirm:

1. Personnel authorized for recovery are available during the change window.
2. The recovery channel reaches the right hosts.
3. Permissions to edit authorization sources are granted to the right people at the right time.
4. Configuration backups to restore have verified provenance and appropriate access controls.
5. Using the recovery channel generates evidence and is revoked after handling.

If the old key is suspected compromised, do not use reinstalling that key as the default rollback plan. A dedicated recovery credential and incident-response handling are required.

### 6.3. Separate Approvers, Executors, and Verifiers

For sensitive systems, arrange:

- Asset owner confirms access need and change timing.
- PAM team manages keys, authorization policies, and vault evidence.
- Systems team updates trust sources on hosts.
- Workload owner checks application behavior.
- Acceptance verifier reconciles evidence and remaining exceptions.

PAM must not turn a shared technical account into an unattributable identity. If multiple people share a target account, the system must link each access instance to an individual identity and an approved request.

## 7. Execute by Verification Gates

### 7.1. Gate 1 — Standardize and Ingest Keys

If importing an existing key:

- Verify the exact key pair via metadata and public key fingerprint.
- Choose an approved import channel with access control and transport protection.
- Handle passphrases via a separate secret channel if required by the workflow.
- Identify existing copies, owners, and removal plans.
- Verify PAM can execute key operations per the target model.

If generating a new key:

- Generate in an approved environment and key-generation mechanism.
- Select key type, size, exportability, and protection policy per organizational rules.
- Bind the key to identity, purpose, environment, and rotation cycle.
- Distribute only the public key to authorization sources.
- Do not log private keys into tickets, command lines, CI output variables, or diagnostic logs.

A signing mechanism that forbids exporting the private key can reduce distribution scope, but real integrations must be checked to see if they support it. Do not claim a key is "non-exportable" if the pipeline still downloads the private key to a temporary file.

### 7.2. Gate 2 — Install New Public Key or Trust Configuration

Update the exact sources identified in inventory. If an overlap window is needed, allow old and new keys to coexist for an interval with an owner, end deadline, and tracking mechanism.

An overlap window serves transition, not target state. Explicitly record which machines have the new key installed and which are still pending, avoiding a state where one file reports "migrated" while part of the assets still accepts only the old key.

When editing authorization sources:

- Preserve required file/directory ownership and permissions.
- Do not overwrite the entire file with a list missing other valid keys.
- Use update mechanisms suited to the config source to avoid partial writes.
- Verify configuration management agents do not restore the old copy.
- If changing SSH server config, validate config per environment procedure before applying.

Changing a public key in `authorized_keys` and changing SSH daemon configuration are two different types of changes. Do not mechanically restart the service just to add a public key; follow how the system actually reads the authorization source.

### 7.3. Gate 3 — Switch Clients or Workloads

Update client configuration to use the new key reference or broker mechanism. At the same time verify:

- Exact endpoint, account, bastion, and network source.
- Runner or user has permission to request the new credential.
- Workflow receives the right credential for the right environment.
- No automatic fallback remains to the old key or unplanned passwords.
- Secrets are not logged during failure checks.
- Jobs do not continue using cached secrets from a prior run.

If PAM only supplies the private key to a runner, the runner calling the PAM API does not prove SSH succeeded. If a broker connects on the client's behalf, verify both client-to-broker authentication and broker-to-target-host connectivity.

### 7.4. Gate 4 — Test with Fresh Connections and Isolated Authentication Methods

An existing SSH connection can be reused via connection multiplexing. An SSH agent or client config can also offer a different key. Therefore, "the command just succeeded" does not prove the new key was used.

Test example for a private-key-file model on an approved test client:

```bash
ssh -F /dev/null \
  -o BatchMode=yes \
  -o PreferredAuthentications=publickey \
  -o PasswordAuthentication=no \
  -o KbdInteractiveAuthentication=no \
  -o IdentitiesOnly=yes \
  -o IdentityAgent=none \
  -o ControlMaster=no \
  -o ControlPath=none \
  -o StrictHostKeyChecking=yes \
  -o UserKnownHostsFile=/secure-test/known_hosts \
  -i /run/pam-test/deploy-agent-new \
  release@app-01.example.invalid 'id -un'
```

This command only illustrates a test session. The host uses an example domain name, the host trust file must be verified beforehand, and the private key file exists only if allowed by the approved model. Adjust for compatibility with the deployed SSH client. If the environment requires a bastion or specific settings, declare the corresponding route; do not use `-F /dev/null` and accidentally test a route different from production.

In broker, dedicated-agent, or certificate models, design an equivalent test using supported methods. Do not export a private key just to run this sample command.

`id -un` checks the execution account, not full business privileges. After the authentication test, run the approved business workflow within appropriate scope. Reconcile timestamps and key identifiers in target authentication logs or broker evidence to prove no fallback path was taken.

### 7.5. Gate 5 — Revoke Old Key Across All Sources

Revoke only after new tests pass and dependency groups are reconciled. Revocation must include:

1. Removing or disabling the old public key at every in-scope authorization source.
2. Updating configuration management sources, bootstrap scripts, and related images so the key does not return.
3. Closing checkout or usage rights for the old key in PAM and related secret stores.
4. Revoking distributions on runners, jump hosts, and agents holding the key.
5. Handling backups and archives per policy, ensuring restores do not re-grant old privileges.
6. Verifying new connections with the old key are rejected across every migrated relationship.

Removing an old public key on one host does not automatically invalidate the private key on other hosts. Deleting a private key from one runner also does not revoke privileges of copies sitting elsewhere.

If using certificates, check the exact revocation mechanism the server actually enforces, such as supported revocation lists and distribution methods. Do not assume a status change in PAM instantly invalidates still-valid certificates on every host.

### 7.6. Gate 6 — Handle Active Sessions

Revoking authentication privileges typically only blocks new authentication attempts. Open sessions, reused control connections, and already-running tasks must be evaluated separately.

The plan must determine:

- Whether old sessions must be terminated.
- Who has authority to terminate them and what the business impact is.
- Whether background processes or privileged tasks are still running.
- Whether connections are multiplexed over an old session.
- After handling sessions, whether tests genuinely create fresh authentications.

Do not claim the old key is completely disabled based solely on one failed new login attempt.

## 8. Test Migration with Sufficient Breadth

Use a matrix covering both permitted and denied conditions. Negative tests run only within authorized scope, with bounded attempts to avoid account lockouts or monitoring noise.

| Test | Expected Result | Required Evidence |
|---|---|---|
| New key, right workload, right host | Fresh authentication succeeds | Corresponding account, host, timestamp, and key identifier |
| Approved workflow | Required functions run properly | Job result, change ID, and privilege reconciliation |
| Old key post-revocation | New authentication rejected | Updated trust source and denial log |
| Unpermitted network source | Access blocked per policy | Result from authorized test point |
| Different workload requests key | Denied at PAM layer | Requesting identity and policy decision |
| Authorization duration expires | New request or authentication denied as designed | Expiration and enforcement evidence at right layer |
| Out-of-scope command or forwarding | Denied if target model enforces that limit | Events and limit-check results |
| Configuration re-applied | Old key does not reappear | Reconciliation between declarative source and runtime |
| Configuration recovery rehearsed | Does not re-grant old key outside plan | Drill record and post-recovery config source |

Expiration tests must specify whether they are testing credential TTL, certificate validity, checkout entitlement, or session timeout. These limits are not synonymous.

If PAM only logs key retrieval while the SSH connection goes directly from runner to host, checkout events do not substitute for target authentication logs or session recording. Also do not assume session recording exists for connections not passing through a recording-capable component.

## 9. Cutover and Rollback Through an Example

### 9.1. Cutover Path for deploy-agent

Suppose inventory shows the same old public key is granted to `release` on `app-01`, `app-02`, and `app-03`; both primary and standby runners use it.

A path could be:

1. Generate new key, configure workload privileges, and confirm recovery path.
2. Install new public key on all three hosts via configuration management source.
3. Switch a test runner, confirm fresh connection and deployment workflow.
4. Switch primary and standby runners; verify both.
5. Run periodic jobs or controlled checks to cover infrequently run jobs.
6. Revoke old key on all three hosts and config-generation sources.
7. Verify old key cannot open new connections; handle old sessions per decision.
8. Clean up old private key copies and finalize evidence.

If the primary runner has switched but the standby runner has not, the old key cannot yet be revoked while claiming standby still works. Conversely, keeping the old key indefinitely just for standby prevents migration from meeting revocation objectives.

Do not set one fixed observation window for every workload. A daily job and a period-end job require different proof; an owner must confirm sufficient coverage.

### 9.2. Rollback Conditions Must Be Measurable

Example rollback conditions:

- Workload cannot fetch or use new credential within allowed time.
- Any in-scope host cannot authenticate under the new model.
- Business workflow fails due to verified privilege differences.
- Identity or audit evidence is missing at a mandatory gate.
- Access-path changes break approved operational conditions.

When a failure appears, first identify the fault layer: PAM authorization, routing, host trust, user key auth, account privileges, or business behavior. Do not loosen all permissions or disable security checks just to make the job run.

Rollback may revert only one host group or one workload to its prior state rather than reversing the entire migration wave. Rollback scope must be explicitly documented to prevent one group from continuing on the new key while reports claim everything reverted to the old key.

### 9.3. Rollback Is Also a Controlled Change

If restoring old key privileges is necessary, there must be a decision, scope, and end deadline. Re-verify actual privileges after recovery, record timestamps, and keep the migration item's status as incomplete.

Do not restore an entire old `authorized_keys` file across multiple machines if other valid changes occurred after the snapshot. Restore only the specific entry or identified configuration version, preserving out-of-scope changes.

After fixing the root cause, create a new cutover plan. Do not delete logs or alter prior attempt evidence so reports show only successful outcomes.

## 10. Evidence and Acceptance Conditions

A useful evidence package includes:

- Confirmed list of access relationships and owners.
- Old/new fingerprints or appropriate certificate identifiers, without private keys.
- Approval references and PAM policy configurations.
- Before/after in-scope authorization sources, with sensitive data appropriately redacted.
- Test results for fresh authentication, business functions, and old-key rejection.
- Evidence of handling standby runners, infrequent jobs, and configuration management sources.
- Decisions on open sessions and execution results.
- Credential cleanup results, active exceptions, and remediation deadlines.

Time synchronization across log sources must suffice to link events. An evidence chain should connect:

```text
Request/Job -> Authenticated identity -> PAM authorization decision
            -> Key/certificate used -> Target host/account
            -> Session or authentication event -> Business outcome
```

Mark an access relationship complete only when all relevant conditions pass:

1. Owner and usage purpose are confirmed.
2. New model works for all in-scope clients and hosts.
3. Actual privileges are no broader than approved scope.
4. Old key is rejected for new authentication at all in-scope sources.
5. Old private key copies and sessions are handled per plan.
6. Config generation sources and recovery procedures do not recreate old privileges uncontrolled.
7. Testing, rotation evidence, and ongoing operations owner are in place.

If an asset cannot yet revoke the old key, record it as an exception with owner and deadline. Do not lump exceptions into "fully completed."

## 11. Common Mistakes

### 11.1. Importing into Vault Without Handling Copies

**Symptom:** new key appears in PAM, yet old private keys remain on many laptops and runners.

**Consequence:** key usage outside PAM can continue without approval or attribution.

**Resolution:** inventory usage locations, replace key pairs when needed, revoke old public keys, and handle copies per procedure. Do not use the import operation as completion evidence.

### 11.2. Passing Tests via Agent or Existing Connections

**Symptom:** test passes immediately, yet logs do not confirm the new key's identifier.

**Consequence:** real cutover may fail when a clean client runs for the first time.

**Resolution:** use fresh connections, restrict the identity set the client may offer, disable connection multiplexing, and reconcile target-side logs.

### 11.3. Dropping Restriction Options When Replacing Public Keys

**Symptom:** new entry contains only the public key, missing network source conditions or forced commands from the old entry.

**Consequence:** migration expands access privileges.

**Resolution:** check both key and authorization conditions, run negative tests, and check OS privileges.

### 11.4. Deleting Key at Runtime While Config Automation Reinstalls It

**Symptom:** old key is rejected post-cutover, then accepted again after a configuration run.

**Consequence:** revoked privileges return without operations noticing.

**Resolution:** update declarative sources, images, and bootstrap scripts; check after a re-application cycle or appropriate recovery drill.

### 11.5. Enabling Fallbacks to Mask Failures

**Symptom:** job switches to new key, but on failure falls back to a password or shared admin key.

**Consequence:** job success no longer proves the new PAM model works.

**Resolution:** explicitly define permitted fallbacks, test each path independently, and log the actual path used. Temporary fallbacks must have an owner and closing deadline.

### 11.6. Confusing Key Revocation with Session Termination

**Symptom:** public key removed, yet an existing connection continues executing commands.

**Consequence:** revocation reports do not reflect still-existing access privileges.

**Resolution:** evaluate sessions, connection multiplexing, and background processes; terminate under approved authority and business impact.

## 12. Scenario-Based Practice Exercise

An organization has two runners, four application hosts, and one standby host not frequently powered on. All use one public key for the `release` account. The public key is generated into host configurations by a configuration management tool. A daily deployment job runs on the primary runner; a recovery check job runs less frequently.

Create a migration plan with the following deliverables:

1. Client–host–account relationship table, including an owner for the standby host.
2. Choice of private-key management model and how workloads are permitted to use it.
3. List of privilege conditions to preserve, including command and forwarding restrictions.
4. Sequence to install the new key, switch both runners, verify the standby host, and close the overlap window.
5. Test matrix proving the new key works and the old key is rejected on fresh authentication.
6. Recovery plan if the configuration management tool reinstalls the old key.
7. Secret-free evidence package and completion verification criteria.

Questions to explain to yourself:

- Why is testing only the primary runner insufficient?
- Why does deleting the private key file on a runner not revoke privileges on the server?
- Why can restoring an old image cause the old key to be accepted again?
- How do you prove a connection did not use an SSH agent or an already-open session?
- When must old sessions be terminated rather than only rejecting new authentication attempts?
- If the organization transitions to SSH certificates, what trust, principal, and lifecycle conditions must be added?

A satisfactory plan must prove all access relationships moved to the target PAM model, privilege limits are preserved properly, and legacy privileges are handled with evidence. Copying a private key or running one successful SSH command is only part of that process.

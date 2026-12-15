# SSH key vaulting

## Lesson objectives

SSH key vaulting is the practice of placing SSH keys—especially private keys capable of unlocking administrative privileges—into a centralized secrets management mechanism with clear ownership, usage policies, rotation workflows, and audit evidence.

Within Privileged Access Management, the goal is not simply storing keys in an encrypted repository. The system must answer: who may use the key, on which hosts, under which accounts, during which timeframe, whether the private key may leave the vault, and how access is revoked.

After this lesson, you will be able to:

- Distinguish secret management in a vault from login authorization controls on Linux hosts.
- Choose appropriate access patterns for human administrators and automated workloads.
- Design inventory, policy, and evidence for a privileged SSH key.
- Perform tested rotations without locking out administrative paths.
- Explain why an expired checkout or deleted secret is insufficient to invalidate a copied key.

The chapter title Linux PAM here sits inside the privileged access management module. This lesson does not cover configuring the Linux-PAM library (Pluggable Authentication Modules); that is a separate authentication integration layer.

## 1. The problem to solve

An operations team uses a `prod-admin` key to log in to multiple Linux hosts. The private key sits on several administrators' laptops, inside CI secret variables, and in a backup directory. The public key was added to multiple accounts across multiple hosts without a complete inventory.

When a member changes roles, the team removes their rights in the identity management system. However, the copy of the private key they previously downloaded can still authenticate on hosts that continue accepting the corresponding public key.

There are three independent problems:

1. Not knowing where private keys exist.
2. Not knowing accurately which hosts and accounts trust the public key.
3. Having no reliable link between requester, usage instance, and actions on the target host.

Putting the private key into a vault partially solves the first problem. For complete privileged access management, the organization must also control distribution, SSH authentication endpoints, post-login privileges, and session observability.

A vault record does not automatically turn a shared key into personal identity. If five people check out the same private key and log in to the `ops` account, the target host primarily sees the `ops` account and the authenticating key. Accountability requires adding requester identity, grant transactions, and linked sessions; preventing users from touching the raw private key usually helps close this gap.

## 2. Objects to distinguish

| Object | Role | Significance to PAM |
|---|---|---|
| User or workload private key | Proves the connecting party holds rights to the SSH identity | A secret to protect, restrict exporting, and plan to replace |
| Corresponding public key | Accepted by the target host per authentication config | Not a secret, though unauthorized edits can create an entry backdoor |
| Fingerprint | Short key identifier | Used to reconcile inventory and evidence; does not replace key management |
| Server host key | Lets clients authenticate the SSH server | Requires a separate trust management flow; do not confuse with login keys |
| Private key passphrase | Protects the private key file at rest | Does not revoke the key's permissions on target hosts |
| SSH certificate | Binds a public key with attributes signed by a CA | Can support short-lived access, but requires CA governance and target policy |
| Linux account and sudo rights | Determines post-authentication execution privileges | Vaulting does not automatically apply least privilege to the account |

Do not paste private keys, passphrases, or vault tokens into tickets to "save evidence." Proper evidence consists of secret ID, version, fingerprint, request ID, and sanitized check results.

Public keys can be distributed more broadly than private keys, but operations on public keys should never be considered harmless. Changes to a public-key source can grant new access, so change control and live state verification are still required.

## 3. Protection boundaries of a vault

### 3.1 A vault protects secret storage and issuance

A sound vault design can provide:

- Encryption of secrets at rest and protection of access channels.
- Authentication of users or workloads prior to retrieval.
- Policies restricting secret reads, version management, and metadata edits.
- Logs of access operations, approvals, rotations, and policy changes.
- Integration with a broker or connector to use keys without handing files to users.

These capabilities depend on product, configuration, and deployment. Never assume a system named "vault" automatically includes full checkout, dual approval, session recording, or rotation across all platforms.

### 3.2 A vault does not replace the target host

The target host remains the authority deciding whether to accept key authentication. Afterward, accounts, groups, sudo, and other controls decide what the user can do.

If a private key has already been copied externally, the following actions do not automatically alter authentication decisions on the target host:

- Revoking the user's vault read token.
- Deleting the secret entry in the vault.
- Changing the passphrase on the private key stored inside the vault.
- Setting checkout duration to 0.
- Renaming the secret or tagging it "revoked" in inventory.

To invalidate a compromised key, you must update the systems that actually accept that key, or apply a deployed revocation mechanism. Outcomes must be verified on the relevant hosts and accounts.

### 3.3 Login keys and post-login privileges

A key used to access the `deploy` account should not simultaneously open the `root` account across all of production. Separating keys by environment and purpose limits blast radius.

However, separating keys is insufficient if `deploy` is allowed to run every command via unrestricted sudo. The design needs to connect the chain:

```text
Requesting identity
  → permission to use secret
  → allowed connection path
  → account on target host
  → execution privileges of account
  → usage evidence
```

One well-managed link does not compensate for leaving the other links wide open.

## 4. Choosing a key usage model

### 4.1 Private key checkout

The vault releases the private key to an authorized client or runner. This is often easy to integrate with legacy systems, but the person or process receiving the key can retain a copy.

If selecting checkout, document clearly:

- Who may download the private key and why that capability is necessary.
- Where the key is stored temporarily and which processes may read it.
- Upon checkout end, how file cleanup, privilege revocation, or rotation occurs.
- How copies outside the vault are detected and handled.
- Which accounts or hosts still accept the key after checkout expires.

Checkout duration is a policy inside the secret-issuing system. For a static public key still accepted on hosts, that duration does not automatically become an expiration date for the SSH key.

### 4.2 Connection via broker or proxy

The administrator authenticates to the PAM system. The broker retrieves or uses the key to open a connection to the target host, then links activity to the requester.

This model can reduce private key distribution to workstations. However, inspect the real architecture: does the broker terminate the SSH connection or merely forward traffic, which component holds the key, and what events are recorded.

An ordinary SSH jump host does not automatically become a PAM system with session recording. Do not infer command-tracking capability simply because traffic traverses an intermediary host.

The broker also becomes a sensitive component: broker administrators, service accounts, backups, and recovery mechanisms must all sit inside the control boundary.

### 4.3 Agent or signing service

Some designs allow clients to request signing operations without receiving the private key file. The benefit is reducing distribution of key material, though the ability to request signatures remains a sensitive privilege.

Define which processes may use the signing interface, which requests require approval, and how access is terminated. "Cannot read the private key file" does not mean "cannot use the SSH identity."

### 4.4 Short-lived SSH certificates

Another option is using the user's or workload's own key and issuing short-lived certificates per policy. This is a different identity-issuance design from lending copies of a static private key.

Protect the CA key, and control signed principals, target scope, and lifetimes. Certificate expiration primarily governs new authentications; do not treat it as an action that automatically terminates all existing sessions.

| Need | Option to consider | Points to verify |
|---|---|---|
| Legacy systems accepting only static keys | Vault with rotation workflow | Complete inventory of where public keys are accepted |
| Interactive administration needing accountability | Identity-integrated broker | Linking user, target account, and session |
| Automation without humans downloading keys | Workload identity with connector or short-lived issuance | Avoid bootstrapping via one long-lived shared secret |
| Many target hosts needing short-lived access | SSH certificates | CA policy, target trust, and revocation handling |

No single model is optimal for every environment. Decisions must reflect target host capabilities, audit requirements, tolerance for private key copies, and operational maturity.

## 5. Inventory: knowing which key opens which privileges

Before bulk-importing private keys into a vault, build an inventory capturing the many-to-many relationships among keys, accounts, and resources.

A minimal record should include:

| Attribute | Illustrative example |
|---|---|
| Internal Key ID | `ssh-prod-app-deploy-01` |
| Public key fingerprint | SHA-256 value obtained from inspection tooling |
| Business owner | Application operations team |
| Technical owner | Platform team |
| Subject type | Deployment workload |
| Environment | Production |
| Target account | `deploy` |
| Target list or group | Verified application host group |
| Public key provisioning source | Configuration tool and corresponding management location |
| Key usage path | Pipeline connector |
| Secret ID and version | Vault reference, containing no private key |
| Last verified date | Timestamp of live state reconciliation |
| Revocation plan | Remove key and verify across all targets |

Do not use the comment field inside a public key as sole proof of ownership. Comments are descriptive text that can be edited or copied. Inventory must bind fingerprints to verified owners.

Search locations granting access beyond standard `authorized_keys` files if the system uses them: alternate configured paths, key lookup services, configuration management, or certificate mechanisms. Searching one directory does not prove a complete inventory.

A key with multiple unclear owners is usually a signal to split keys. If it cannot be split right away, assign one owner accountable for rotation, add a consumer list, and set a remediation deadline.

## 6. Onboarding keys into a vault

### Step 1: Confirm purpose and scope

Document whether the key serves human administrators or workloads, which target accounts need it, and what execution rights are genuinely required. Never import an overly broad key and assume placing it in a vault reduced privileges.

For keys of unknown origin or uncontrolled copies, prioritize planning replacement. Never treat importing as proof the key was never exposed.

### Step 2: Match the key pair

Confirm the public key corresponds to the private key and match the fingerprint against inventory. Verification must occur in a controlled environment; never send private keys to online checking tools.

Never place private key contents on command lines, in debug logs, or in committed scripts. If the import tool takes secret input, use the channel the system supports for sensitive data and inspect that channel's logging policy.

### Step 3: Store secret and metadata

Store the private key in a compartment matching its environment and sensitivity. Separate permissions to use the key from permissions to modify policies, edit owners, or administer the vault.

If the private key has a passphrase, define which component is allowed to unlock it. When the same subject can fetch both the private key and its passphrase under the same policy, do not count that as two independent control layers against that subject.

### Step 4: Establish the usage path

Choose checkout, broker, connector, or signing mechanism. Configure network paths and target host permissions to reflect that choice.

If using the broker is mandatory yet target hosts still allow the same key directly from user networks, anyone holding a copy can bypass the intended observation path. Policy must be enforced across relevant layers, not merely documented.

### Step 5: Positive and negative testing

Verify that a valid request succeeds, an unauthorized identity is denied, an out-of-scope resource is denied, and policy changes are logged.

After onboarding, know the exact revocation procedure if the key is compromised. Until target-host actions are documented, onboarding has only completed storage.

## 7. Access policies: humans and workloads

The example below is a policy model for design discussion, not syntax for a specific vault product.

```yaml
policy_id: ssh-production-app-maintenance
subjects:
  group: app-operations
targets:
  environment: production
  host_group: app-linux
  account: pamops
access:
  mode: broker
  export_private_key: false
  request_duration_minutes: 30
approval:
  ticket_required: true
  independent_approver: true
authentication:
  mfa_required_for_human: true
evidence:
  request_id: required
  session_id: required
  key_version: required
```

Distinguish policy intent from system capability. For instance, `export_private_key: false` only matters when the UI, API, and administrative permissions are all designed to enforce that constraint.

For interactive users:

- Authenticate using personal identities.
- Bind justification and scope of work to the request.
- Require independent approval when risk demands it.
- Restrict usage windows and connection paths.
- Link sessions to users even when the target Linux account is shared.

For workloads:

- Identify workloads using mechanisms suited to the runtime environment.
- Restrict job, environment, resources, and actions.
- Avoid using human accounts to satisfy service requirements.
- Block placing secrets in pipeline artifacts, caches, and logs.
- Assign an owner and rotation process independent of any single individual.

Do not add interactive MFA to every automated run and then have operations share an account to bypass it. Workload policies must be designed separately while still retaining change control and traceability.

## 8. Practicing in a lab environment

This section uses lab keys and accounts only. Do not run against production keys or add public keys to systems outside your assigned scope.

### 8.1 Create a lab key pair and inspect its fingerprint

Example creating an isolated directory, generating an Ed25519 key, and reading the public key fingerprint:

```bash
umask 077
lab_dir="$(mktemp -d)"

ssh-keygen   -t ed25519   -a 100   -f "$lab_dir/id_pam_lab"   -C "pam-training-ssh-vault"

ssh-keygen -lf "$lab_dir/id_pam_lab.pub" -E sha256
```

The tool prompts for a passphrase; never pass real passphrases directly in command arguments. Option `-a` adjusts the key derivation cost when saving passphrase-protected private keys. Select key types according to compatibility and cryptographic policies of your environment. See [OpenSSH's ssh-keygen documentation](https://man.openbsd.org/ssh-keygen).

Items to record in the lab report are the fingerprint and secret reference location. Never record private key file contents in the report.

### 8.2 Import and grant access

Use the lab vault's approved import flow. Create metadata for owner, target account, and secret version. If the lab uses checkout, grant read access to the test identity; if using a broker, grant connection rights rather than defaulting to secret read rights.

Deploy the public key into the lab account's authorization source using the active configuration management mechanism. This account should hold only the privileges needed for the test exercise.

Also prepare verified host key data. Trusting a user key does not replace server authentication.

### 8.3 Testing with the exact granted key

Assuming the connector provided the lab private key path via `PAM_KEY_FILE`, and `PAM_KNOWN_HOSTS_FILE` points to verified host key data:

```bash
ssh -F /dev/null   -i "$PAM_KEY_FILE"   -o IdentitiesOnly=yes   -o IdentityAgent=none   -o ForwardAgent=no   -o StrictHostKeyChecking=yes   -o UserKnownHostsFile="$PAM_KNOWN_HOSTS_FILE"   -o ControlMaster=no   -o ControlPath=none   pamops@app-01.lab.example
```

This is a test command for the checkout model, not a universal connection instruction for every broker. The options explicitly pick the identity, disable agents, and prevent reusing multiplexed connections during testing. Check client version and appropriate configuration before use. See [OpenSSH's ssh_config documentation](https://man.openbsd.org/ssh_config).

Never resolve host key errors by disabling server verification. Verify target name, trust records, and host key changes through proper administrative channels.

### 8.4 Testing denial and termination

Attempt to use an unauthorized identity to request the same secret or session; the request must be denied with a corresponding event.

When checkout ends, clean up temporary files per environment procedure, revoke the secret lease session, and verify results. Deleting temporary files does not prove no copies remain or that data cannot be recovered from storage media.

If the lab requires proving the key has lost access, remove trust at the authentication endpoint and test a new connection with the old key. Do not merely check that the vault UI displays "expired."

## 9. Controlled rotation

Rotation means replacing the key pair along with key acceptance points and affected consumers. Changing a passphrase or renaming a secret is not replacing the key pair.

A practical workflow consists of these states:

```text
A: Old key active
  → B: Generate new key and store new version
  → C: Add new public key to inventoried targets
  → D: Test new connection with exact new key
  → E: Switch consumers to new version
  → F: Remove old public key from all acceptance points
  → G: Verify old key is rejected, close transaction
```

### 9.1 Pre-change preparation

Confirm the list of target hosts, accounts, workloads, and execution schedules. For a job that runs once a month, a successful deployment today does not prove that job has switched keys.

Prepare an independently managed, tested, and bounded recovery path. Do not create a hidden off-inventory private key for emergencies.

Explicitly define success criteria, dual-key overlap duration, and the decision-maker for handling un-updated hosts.

### 9.2 Testing the new key

Ensure the test connection genuinely uses the new key. A previously open connection, another identity in an agent, or a fallback mechanism can make a test succeed even if the new key does not work yet.

Reconcile identity, account, target host, and relevant fingerprint or version in evidence. Run a low-risk read operation to verify the account has needed permissions; do not assume login success means the business task will succeed.

### 9.3 Removing the old key

Once consumers have switched, remove the old key from authorization sources. Check whether configuration management tools will re-insert the old key on the next sync.

If an offline host cannot be verified, document that host as an open exception. Never report rotation complete simply because most hosts updated.

For scheduled rotation, a controlled transition window may be allowed. For a suspected compromised key, balance rapid access cut-off against service continuity; never apply a long overlap window mechanically.

### 9.4 Rollback must not resurrect compromised secrets

If the new key fails due to wrong target account or permissions, fix the root cause and use the prepared recovery path. Never automatically re-enable an old key suspected of compromise.

Vault versioning helps manage history and policy-based recovery, yet simultaneously retains old key material. Access to historical versions must be restricted; restoring metadata must not unintentionally restore authentication rights.

## 10. Revocation: specify exactly what is being revoked

| Action | What changed | What remains unproven |
|---|---|---|
| Revoke vault read access | Subject cannot request secret via that privilege | Already downloaded copies can no longer be used |
| End checkout | Secret lease transaction closes in the system | Static key lost access on target hosts |
| Change passphrase | Method to unlock vault copy of private key updated | Previously copied old private key is invalidated |
| Remove public key on one account | Acceptance point on that account changed | All other accounts or authorization sources were updated |
| Revoke via certificate or revocation list | New auth rule at places where list is applied | All target hosts received and enforced the change |
| Close running session | That specific session terminates | Ability to open new sessions is blocked |

A complete revocation process must test two separate questions:

1. Can the subject still open new connections?
2. Are existing sessions still continuing to run?

With a static key having multiple copies, you generally cannot invalidate one person's copy while keeping the exact same key pair valid for everyone else. This is why sharing keys should be minimized, identity-based accountability preferred, and replacement plans prepared for exposure incidents.

If the subject still holds broad sudo rights or created auxiliary access mechanisms, removing one public key is insufficient to declare the system clean. Response scope must account for prior privileges and activity indicators.

## 11. Evidence and monitoring

A useful evidence chain links requests to usage:

```text
Human or workload
  ↔ request and approval
  ↔ secret ID + version + fingerprint
  ↔ session or connection attempt
  ↔ target host + target account
  ↔ execution and termination outcome
```

Example sanitized event:

```json
{
  "event_type": "ssh_access_started",
  "request_id": "REQ-LAB-204",
  "actor_id": "user-ops-17",
  "approval_ref": "APPROVAL-LAB-51",
  "secret_id": "ssh-prod-app-deploy-01",
  "secret_version": "v12",
  "key_fingerprint_ref": "inventory-fingerprint-v12",
  "target_host": "app-01.lab.example",
  "target_account": "pamops",
  "session_id": "SESSION-LAB-902",
  "access_mode": "broker",
  "result": "allowed"
}
```

This is an illustrative schema. Not every system provides all fields, and client-reported values are not always trustworthy evidence. Identify which system emits each event, ensure time synchronization, and protect logs from modification by the audited subject.

A secret-read event proves only that the secret was retrieved per vault records. It does not prove the key was used, does not reveal all commands run, and does not rule out use of an earlier copy.

Patterns worth monitoring include:

- Spikes in private key reads or downloads of old versions.
- Keys used outside expected hosts, accounts, or schedules.
- Direct access when policy mandates a broker.
- Old keys still accepted after rotation was declared complete.
- Owner, policy, or public-key source changes without valid change tickets.
- Privileged key use from non-inventoried workloads.

Alert thresholds must fit real operations. A deployment job making many short connections exhibits a different baseline pattern from interactive administration.

Session evidence may contain sensitive data. Viewing, export, and retention rights must align with audit needs; do not turn the log store into a secondary secret distribution hub.

## 12. Responding to suspected private key exposure

Suppose a pipeline writes a private key into an artifact. Coordinated steps:

1. Identify the key's fingerprint, version, environment, and target account scope.
2. Preserve necessary evidence through incident channels, avoiding copying the secret across multiple tickets.
3. Halt further issuance from the vault and restrict the affected actor or workload.
4. Update key acceptance points to block new authentications according to incident urgency.
5. Inspect and handle active sessions per response procedures.
6. Issue a replacement key via trusted channels and migrate consumers.
7. Verify the old key is rejected across the entire scope, including config sources that might re-provision it.
8. Assess executed activities, escalated privileges, and other potentially accessed secrets.
9. Handle artifacts, caches, and retention policies appropriately while preserving approved evidence.

Do not simply delete the artifact and close the incident. The secret may already have been downloaded; no longer seeing the file does not prove nobody copied it.

Nor should you only rotate the vault token. The token protects future retrievals, whereas an exposed private key is an authentication credential with its own lifecycle.

## 13. Operating when components fail

### Vault unavailable

Pre-define behavior when the vault is unreachable: whether new requests are denied, what happens to active broker sessions, which workloads are impacted, and where controlled recovery paths reside.

Never handle outages by sending a shared admin private key over chat. If break-glass is required, it must have an owner, activation criteria, usage evidence, and post-incident credential handling.

### Partial rotation success

Track state per target and consumer. A "success" status in a connector does not replace verification across all resources.

Use clear statuses such as `new-key-installed`, `new-key-tested`, `consumer-switched`, `old-key-removed`, and `old-key-rejected`. These names describe verified evidence, not merely intent.

### Overly broad permissions on key-storing hosts or runners

Tight file permissions reduce unintended local reads, but do not protect keys from processes running under the same identity or privileged users on that machine.

Thus, a shared runner executing untrusted code should not receive production keys merely because the file mode is restricted. Control execution environments, code sources, workload identity, and output dissemination.

### Backups and restoration

Backups of vaults, brokers, and configuration systems may contain secrets or resurrect old authorization states. Restorations must be reconciled against revoked key lists and rotation plans.

Restore tests must confirm that previously removed keys are not reactivated. Data recoverability and authorization correctness are two separate test criteria.

## 14. Design exercise and acceptance criteria

A team has 12 application hosts, two pipelines, and six administrators. Currently everyone uses the same private key to access the `ops` account. New requirements state administrators must have approval, pipelines may only access the application host group, and exposed keys must have a verifiable revocation workflow.

Propose:

- How to separate keys or identity issuance models for humans vs. workloads.
- An inventory fully capturing target hosts, accounts, owners, and consumers.
- How to avoid handing private keys to humans if infrastructure permits.
- A migration workflow that does not disrupt either pipeline.
- Evidence confirming the old shared key has lost access.

A sound solution does not have to use the same technology for every subject. You may use a broker for humans and an appropriate credential issuance path for workloads, provided both enforce least privilege and traceability.

Acceptance criteria should reflect observable outcomes:

| Check | Expected outcome |
|---|---|
| Unauthorized user requests access | Denied; actor and reason appear in logs |
| Approved user accesses valid target | Connects successfully; request links to session |
| Pipeline requests access to out-of-scope environment | Denied |
| Rotation completes | Consumers use new version; old key rejected across targets |
| One host did not receive update | Explicitly documented as exception; rotation transaction remains open |
| Exposed key revoked | New connections blocked; existing sessions handled per response decision |
| Collected logs and artifacts | Contain no private keys, passphrases, or vault tokens |

Never accept completion solely based on a screenshot showing the secret inside the vault. The goal is controlling credential usage and proving revocation.

## 15. Self-check questions

1. Why does an expired checkout duration not mean a static private key has expired?
2. If a shared public key sits on 30 hosts, what evidence is needed to declare rotation complete?
3. Does a broker that merely forwards connections automatically provide command logs?
4. Why does changing a passphrase fail to address an already copied private key?
5. How can you detect that a test connection is using another identity or an old multiplexed session?
6. What permissions must be separated between key users and vault administrators?
7. When a workload needs a secret to fetch another secret, what bootstrap problem must be considered?
8. Why is host key verification still necessary even when user private keys are vault-managed?
9. What must restoration procedures do to avoid re-granting access to revoked keys?
10. What is missing if the system only logs secret reads without linking them to target host accounts and sessions?

The key takeaway is managing key material, target host authorizations, and usage identities simultaneously. A vault delivers value when embedded within a controlled, rotatable, and verifiable access lifecycle.

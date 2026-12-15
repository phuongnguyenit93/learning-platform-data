# Authorized keys review

## 1. Objectives and scope

A public key sitting in `authorized_keys` is not merely configuration data. If the SSH server accepts that line, whoever holds the matching private key can log into an account on the target host, under restrictions determined by the key line and server configuration. That account might run applications, read sensitive data, invoke `sudo`, control agents, or forward connections to other systems.

In Privileged Access Management (PAM), an authorized keys review is the process of determining **which keys currently grant access to whom, on which account, from which source, with what scope, and whether they remain permitted to exist**. Outcomes must lead to decisions with accountable owners and evidence, rather than merely producing a fingerprint list.

After this lesson, you will be able to:

- Identify the sources OpenSSH actually uses to authorize public keys.
- Read an authorized key line, distinguishing cryptographic identity from comments and restrictive options.
- Reconcile keys against owners, purposes, privilege levels, approvals, and credential lifecycles.
- Spot orphaned keys, shared keys, overly broad privileges, and drift between managed configuration and actual state.
- Revoke privileges via tested workflows without locking out management paths or disrupting services.
- Retain evidence sufficient for auditing and incident response.

This lesson focuses on server-side SSH authorization. Protecting private keys, operating an SSH certificate authority, and rotating keys are related activities, each with its own criteria. Completing a review of one file does not mean every SSH access path has been checked.

## 2. Mental model: key, account, and privilege are three distinct objects

Suppose server `app-prod-01` has a `deploy` account. Inside the authorized keys file is a key with fingerprint `SHA256:KEY_A`. That alone does not prove the key belongs to the deployment team, even if the comment says `deployment-team`.

Connect the following relationships:

```text
Accountable owner
        |
        v
Credential: public key / fingerprint
        |
        v
SSH authorization source on a host
        |
        v
Operating system account
        |
        v
Actual privileges: files, services, sudo, containers, network
```

One person may own multiple keys. One key may be installed across multiple hosts or multiple accounts. One service account may accept keys from multiple people. Therefore, the unit of review should not be merely “a key”, but a **grant relationship**:

```text
(host, target account, authorization source, fingerprint, usage conditions)
```

For example, the same fingerprint appears in two places:

| Grant relationship | Resulting privilege | Decision may differ |
| --- | --- | --- |
| `lab-01 / student` | Lab experimentation | May be retained per lab policy |
| `prod-db-01 / root` | Direct administration of production database | Needs strict controls or path replacement |

Use fingerprints to identify public key material. Use provisioning records and credential custody evidence to identify owners. Use system configuration to determine actual privileges. Never substitute file comments for these three forms of evidence.

## 3. Identify actual authorization sources before reading keys

### 3.1. Do not assume only one default file exists

The familiar path is `~/.ssh/authorized_keys`, yet a server can:

- Declare multiple paths in `AuthorizedKeysFile`.
- Use centralized paths such as `/etc/ssh/authorized_keys/%u`.
- Vary configurations via `Include` and `Match`.
- Fetch keys from a program specified by `AuthorizedKeysCommand`.
- Accept user certificates via `TrustedUserCAKeys`.
- Use lines with the `cert-authority` option inside authorized keys to trust a CA for an account.
- Restrict certificate principals via `AuthorizedPrincipalsFile`, `AuthorizedPrincipalsCommand`, or related options on a CA line.

These mechanisms are not necessarily all active simultaneously on every machine. Reviewers must identify the active mechanism and actual OpenSSH version on the system.

For example, if keys come from an identity directory lookup command, deleting a key in a local file does not block that lookup source. If a user also holds a valid certificate from a trusted CA, removing a raw public key still does not close all their access.

### 3.2. Inspect effective configuration

In Linux environments running OpenSSH, configuration inspection commands can be used. The commands below are examples; use the exact binary, configuration file, and running SSH service.

```bash
# Check sshd configuration syntax.
sudo /usr/sbin/sshd -t

# Display effective configuration for illustrative connection conditions.
sudo /usr/sbin/sshd -T -C user=deploy,host=review-client.example,addr=192.0.2.25
```

With `-C`, `user` is the login account, `addr` is the client address from the server's perspective, and `host` is the client hostname used for configuration conditions. Do not put the target host's hostname into `host` simply because you are inspecting that host. If policies use `Match LocalAddress`, `LocalPort`, or other conditions, supply matching context and test realistic scenarios.

If the daemon uses a non-default file, add `-f` with that exact file. If multiple SSH daemons, containers, or dedicated management ports exist, inspect each instance in scope.

A single `sshd -T` run does not prove all accounts, network sources, and connection paths share the same configuration. In particular, examine `Match` conditions that can alter key sources or login policies.

Directives to record include:

| Group | Examples to inspect | Review questions |
| --- | --- | --- |
| Public key sources | `AuthorizedKeysFile`, `AuthorizedKeysCommand`, `AuthorizedKeysCommandUser` | Where are keys supplied from and who controls that source? |
| Certificates | `TrustedUserCAKeys`, `AuthorizedPrincipalsFile`, `AuthorizedPrincipalsCommand` | Which CAs and principals open additional paths? |
| Authentication | `PubkeyAuthentication`, `AuthenticationMethods`, `PermitRootLogin` | Is a key sufficient to log in or are other conditions required? |
| Session restrictions | `ForceCommand`, `PermitTTY`, `AllowTcpForwarding`, `AllowAgentForwarding` | After authentication, what can the session do? |
| Path protection | `StrictModes` and file/directory ownership & permissions | Can anyone besides authorized parties alter login rights? |
| Revocation, algorithms | `RevokedKeys`, `PubkeyAcceptedAlgorithms` | How are revoked credentials and banned algorithms handled? |

Multi-factor authentication settings must also be read carefully. For example, a valid key may satisfy only one factor in `AuthenticationMethods`. Conversely, never assume every public key login implies MFA.

## 4. Reading an authorized key line

### 4.1. Basic structure

A line typically takes the form:

```text
[options] key-type base64-public-key [comment]
```

Illustrative examples:

```text
ssh-ed25519 <BASE64_PUBLIC_KEY> alice@managed-laptop
from="192.0.2.0/24",restrict ssh-ed25519 <BASE64_PUBLIC_KEY> ci-runner-17
```

`<BASE64_PUBLIC_KEY>` strings are placeholders to explain structure, not keys installable on systems.

A line can contain multiple comma-separated options. Option values may be quoted and contain spaces. Therefore, naively splitting lines on whitespace and taking “column 1 is key type, column 2 is key” breaks on many valid lines.

Example:

```text
command="/usr/local/libexec/backup-receiver --target daily",restrict ssh-ed25519 <BASE64_PUBLIC_KEY> backup
```

Here, the portion before the key type includes spaces inside the `command` value. Inventory tools must understand authorized keys syntax or use dedicated tools to extract required fields.

### 4.2. Fingerprints are not comments

A fingerprint is a digest computed from the public key. For identical key material, changing comments does not change the fingerprint; yet the fingerprint does not carry the line's full policy either.

Cases to distinguish:

- Two lines with the same fingerprint but different comments may still be the same credential.
- Two lines with the same fingerprint but different options can grant different access scopes.
- Two keys with the same comment yet different fingerprints are two distinct credentials.
- A comment naming a departed employee is a signal worth investigating, yet insufficient alone to prove ownership.
- A comment stating `vault-managed` does not prove the private key is actually managed by a vault.

Use one consistent fingerprint format, typically SHA-256, across reports and inventories to avoid mismatches across representations.

### 4.3. Important options for PAM

| Option | Meaning during review | Common limits or traps |
| --- | --- | --- |
| `from="..."` | Restricts sources permitted to use the key | Must match source seen by server; bastions, proxies, or NAT can make multiple clients share one source |
| `command="..."` | Forces running one command for the key | Wrappers may have bugs; does not automatically disable all forwarding or escape paths |
| `restrict` | Enables a bundle of restrictions such as no PTY, no forwarding, no agent/X11 forwarding, and no user rc | Does not automatically forbid shells or normal commands; evaluate alongside forced commands and re-enabling options |
| `no-port-forwarding` | Disables TCP forwarding for the key | Not a general firewall; processes permitted on host can still open outbound connections |
| `permitopen="host:port"` | Restricts targets opened via local forwarding | Should not be interpreted as restricting all network connections of the account |
| `permitlisten="host:port"` | Restricts listen addresses/ports for remote forwarding | Must be read alongside server configuration and supported version |
| `no-agent-forwarding` | Disables SSH agent forwarding | Does not substitute for private key protection or command execution controls |
| `no-pty` | Does not allocate a pseudo-terminal | Does not mean commands cannot run or data cannot be accessed |
| `expiry-time="..."` | Sets expiration per OpenSSH-supported syntax | Must verify version, time zone/representation, and clocks; does not terminate already-open sessions |
| `cert-authority` | Trusts this key as a CA for certificate authentication | This trusts many CA-signed credentials, not just one user key |
| `principals="..."` | Restricts principals when using corresponding CA line | Signed principals and account mapping mechanisms still need review |
| `environment="..."` | Requests setting environment variables | Effective only where server policy permits; environment variables can affect executed programs |

Never evaluate an option in isolation. Effective privilege depends on the combination of the key line, server configuration, credential type, and target account permissions.

For instance, `restrict,pty` differs from standalone `restrict` on versions supporting re-enabling PTY. A reviewer searching only for the string `restrict` and labeling it “safe” can miss re-enabled capabilities.

### 4.4. The same key appearing multiple times can weaken restrictions

Suppose an authorization source contains two lines:

```text
from="192.0.2.20",restrict,command="/usr/local/libexec/deploy-wrapper" ssh-ed25519 <SAME_KEY> deploy-approved
ssh-ed25519 <SAME_KEY> old-migration
```

You must not assume the first line always governs every use of the key. The second line can create another way to accept the same credential under broader conditions. Check actual server behavior across all matching sources and lines, then remove redundant grant entries.

Review principle: **never rely on a restrictive entry to overlook another entry granting broad access**.

## 5. Evidence that must be collected

### 5.1. Minimum record for a grant relationship

| Field | Illustrative content |
| --- | --- |
| Host and environment | `app-prod-01 / production` |
| Target account | `deploy`, service account |
| Authorization source | `/etc/ssh/authorized_keys/deploy`, managed by configuration management |
| Credential | SHA-256 fingerprint, key type, length if applicable |
| Scope | Options on the key line, forced command, and relevant server limits |
| Owner | Accountable team, approver, and operational contact |
| Purpose | Deploy application A from managed runner |
| Account privileges | Files/services accessible, sudo or equivalent privileges |
| Lifecycle | Grant date, last review, policy expiration, rotation plan |
| Usage evidence | Relevant authentication events, log scope, and coverage window |
| Decision | Keep, narrow, replace, revoke, or investigate |
| Execution | Change ticket, test results, and post-change readback |

Immutable host identifiers, vault credential identifiers, and policy versions can be added. When hosts are rebuilt frequently, hostname alone can mix data from multiple instances.

### 5.2. Usage status is not the sole reason to keep a key

Logs showing a key was used yesterday only prove an observed usage event under current visibility. They do not prove the privilege is approved, the user remains valid, or the privilege level fits.

Likewise, finding no logs does not automatically prove a key was never used. Reasons may include:

- Log rotation removed the history needing inspection.
- Logging configuration does not record fingerprints at the collected verbosity level.
- Logs reside on a different central system or a different SSH daemon.
- Only target host logs were collected without correlating bastion or issuance systems.
- The key serves an infrequently executed task that still has real operational dependencies.

Reports should state `not observed in 30-day window, logs cover 26/30 days` rather than definitively stating `unused for 30 days` when data is incomplete.

### 5.3. Do not infer key age from mtime

Modification time of an authorized keys file changes whenever configuration management redeploys, edits comments, or syncs files. File mtime is neither when individual keys were created nor when private keys were provisioned.

If provisioning records are missing, mark `provision_date_unknown`, open a task to supplement evidence, and apply policies for undocumented credentials. Never fabricate dates from mtime to make reports look complete.

## 6. End-to-end review workflow

### Step 1 — Finalize scope and criteria

Define host groups, accounts, environments, authorization sources, and snapshot timestamp. Prioritize accounts capable of:

- Logging in as root or escalating to root.
- Modifying production configs, secrets, agents, or critical services.
- Administering hypervisors, container runtimes, CI/CD runners, or IAM/PAM components.
- Using forwarding to reach other network zones.
- Granting or modifying SSH access for others.

Document decision criteria from organizational policy. For example: ownerless keys must be investigated within a set deadline; production rights need valid approvals; exceptions require expiration dates. These thresholds are governance decisions, not defaults supplied by OpenSSH.

### Step 2 — Capture actual state and management sources

Collect effective configurations, key locations, fingerprints, options, and path metadata. Compare against desired state in configuration management or authorized privilege stores.

Distinguish:

```text
Desired state: approved configuration in management source
Actual state: configuration/files actually used by sshd on host
```

Discrepancies between the two can indicate manual edits, out-of-sync deployments, or unmanaged authorization sources. Inspecting only management sources can miss keys injected directly on hosts.

Capture data with timestamps and host identifiers. For continuously changing systems, state clearly which snapshot the review covers; never present snapshot results as a continuous monitoring guarantee.

### Step 3 — Normalize keys and authorization paths

Create one record per grant relationship. Group rows with matching fingerprints for analysis while preserving each line's host, account, source, and options.

Clearly separate:

- Individual public keys.
- Workload/service public keys.
- CA keys in certificate trust sources.
- Duplicate credentials with differing scopes.
- Invalid lines or lines tools fail to parse.

Unparseable lines are findings requiring investigation, never silently ignored. A custom parser failing on a line also does not prove `sshd` rejects that line.

### Step 4 — Reconcile owners, approvals, and dependencies

For each record, answer:

1. Who is accountable for this credential?
2. Which person or workload actually has access to the private key?
3. What is access to the target account granted to do?
4. Is approval still valid and for the right environment?
5. Can the purpose be achieved with narrower rights or shorter lifetime?
6. Do rotation and revocation workflows cover every place the key is installed?
7. If removed today, which tasks could be disrupted?

Never ask for private keys to “prove ownership”. Reconcile against provisioning registries, registered public keys, device management records, or securely designed proof-of-possession checks. Never ask someone to sign arbitrary content without understanding the signature's purpose and usage.

For shared keys, a team owner is only an accountable contact. It does not restore individual attribution for who used the shared private key.

### Step 5 — Evaluate actual privileges and risk

A key into a `backup` account can be far more dangerous than the account name implies if that account has unrestricted sudo or can edit scripts run by root.

Inspect at least:

- OS permissions and access to sensitive data.
- Permissions to modify service units, cron jobs, scripts, plugins, or directories loaded by privileged processes.
- Sudo privileges, admin groups, or container management access.
- Ability to modify its own authorized keys source.
- Command, forwarding, network source, and time restrictions.
- How sessions are logged at bastion/PAM and linked to actors.

Service accounts may need no interactive terminal, yet `no-pty` alone does not achieve that. A key with a forced command still requires evaluating the wrapper, arguments, environment variables, files read by the wrapper, and account write permissions.

### Step 6 — Decide and execute via controlled change

Every record needs a concrete decision:

| Decision | When applied | Closure evidence |
| --- | --- | --- |
| Keep | Valid owner, legitimate need, appropriate scope | Review approval and next review date |
| Narrow | Need remains yet rights are too broad | New options/policy and permitted/denied flow tests |
| Replace | Shared key or provisioning model fails policy | New credential or working cert/JIT mechanism |
| Revoke | Need ended, expired, or risky | Removed from all relevant sources and new auth rejected in tests |
| Investigate | Missing owner, provenance, or anomalous behavior | Assigned ticket, deadline, and interim controls |

Never use “contacted owner” in place of a final decision. A review may leave open findings, yet reports must clearly mark them still open.

### Step 7 — Verify and retain evidence

After changes, read back management sources and effective files/configuration on hosts. Test fresh authentication over the exact reviewed connection path.

Distinguish:

- Whether the public key is still accepted by the server.
- Whether new sessions can still perform disallowed actions.
- Whether old sessions or open multiplexed connections still exist.
- Whether legitimate automation has resumed operation.

Test results and finding closures must link to tickets, timestamps, and operators. Never write merely `done`.

## 7. Collecting evidence on a Linux host

The commands below illustrate inspection steps in an authorized environment. They are not an automated infrastructure-wide scanning script. Choose accounts and paths derived from determined effective configurations.

### 7.1. Identify account and paths

```bash
getent passwd deploy

# Use actual paths obtained from configuration and account records.
sudo stat /home/deploy /home/deploy/.ssh /home/deploy/.ssh/authorized_keys

# On systems with namei, inspect permissions along each path component.
sudo namei -l /home/deploy/.ssh/authorized_keys
```

Never guess home directories by concatenating `/home/` with a username. System accounts can have homes elsewhere; directory service environments can map differently.

With `AuthorizedKeysFile`, relative paths are interpreted relative to the user's home. Supported tokens must be resolved according to configuration and version. Do not miss a second path merely because the first path looks right.

### 7.2. Extract fingerprints

```bash
sudo ssh-keygen -lf /home/deploy/.ssh/authorized_keys -E sha256
```

This command identifies fingerprints of keys readable by the tool. Retain error output as well and compare against configuration lines to spot unparsed entries. Never treat a fingerprint list as a full copy of policy: fingerprint output does not replace inspecting options and authorization sources.

If a file contains CA trust entries or certificates, record entry type and analyze roles accurately. A CA fingerprint is not equivalent to an individual credential.

### 7.3. Check file modification permissions

In typical user-managed layouts, `.ssh` mode `0700` and `authorized_keys` mode `0600` are common values. However, do not apply bulk `chmod`/`chown` commands solely based on this example.

Centralized files managed by root may use a different permission model, provided `sshd` can read them in actual context and unauthorized subjects cannot modify them. Inspect owner, group, ACLs, symlinks, parent directories, and file management mechanisms.

`StrictModes` enforces related ownership and mode checks before accepting login, yet does not prove the key owner remains valid. Mode `0600` protects file read/write access per OS policy; it does not limit privileges granted after authentication.

If an account can edit its own authorized keys, a broadly privileged SSH session can add another key to persist access. For privileged accounts, consider centralized key sources controlled by a separated administrative role.

### 7.4. Correlate with logs

Search authentication events by user, host, timestamp, connection source, and fingerprint where logged. Systemd service names and log paths vary across systems; never assume every machine uses the exact same log file.

An analysis record can be represented as:

```text
host: app-prod-01
user: deploy
fingerprint: SHA256:KEY_A
source_seen_by_sshd: 192.0.2.20
window: 2026-10-01T00:00:00Z / 2026-10-31T23:59:59Z
observed_auth_events: 43
coverage: 31 days, no known collection gaps
correlation: CI job identity available in deployment audit system
```

SSH event counts do not necessarily equal deployment counts, command counts, or user counts. Reused connections can serve multiple tasks. To attribute actions to an actor, correlate with PAM/bastion, CI/CD, or appropriate workload identity mechanisms.

## 8. Forced commands and restrictions requiring testing

A policy might intend for a runner key to deploy only one application:

```text
from="192.0.2.20",restrict,command="/usr/local/libexec/deploy-approved-app" ssh-ed25519 <RUNNER_PUBLIC_KEY> ci/app-a/prod
```

This is a design example, not ready-to-use configuration. Before accepting, verify:

- The runner connects from the exact address seen by the server.
- The wrapper is managed by a trusted role and unwritable by the target account.
- The wrapper does not pass `SSH_ORIGINAL_COMMAND` to `eval` or an uncontrolled shell.
- If the wrapper accepts input, it parses and allows strictly the required action set.
- Binary paths, configs, and dependent files cannot be replaced by the target account.
- No other line or authorization source accepts the same key with broader rights.
- Legitimate operations still run without PTY and forwarding.
- Audits link SSH sessions with job/actor and deployment outcomes.

`SSH_ORIGINAL_COMMAND` is client-supplied input, not a trusted approval decision. A wrapper that logs that string and then executes it verbatim creates no meaningful command restriction.

A test matrix may include:

| Test case | Expectation |
| --- | --- |
| Authorized runner executes defined deployment | Succeeds, with audit trail |
| Key used from out-of-scope source | Authentication rejected for this line; also verify no other source permits it |
| Requests shell or arbitrary command | No arbitrary shell; wrapper executes only designed action |
| Requests local/remote forwarding | Out-of-policy forwarding cannot be established |
| Requests PTY or agent forwarding | Rejected per applied restrictions |
| Target account attempts to edit wrapper or central key source | Cannot modify |
| Valid path after credential rotation | Works with new credential; old credential cannot open new auth |

Do not interpret “client returned non-zero exit code” as full proof of all restrictions. Inspect server behavior, authentication logs, and actual action outcomes.

## 9. Safe key revocation and handling live sessions

### 9.1. Preparation before changes

Before revoking keys used in production:

1. Fully identify where the key is installed and which sources might reinstall it.
2. Confirm replacement credentials or alternative admin paths are tested.
3. Confirm dependent jobs/services have cut over if this is a planned change.
4. Record ticket, scope, assignee, and success criteria.
5. Maintain proper emergency access procedures; never keep an orphaned key around merely as a “backup”.

If a key is suspected compromised, prioritize handling via incident procedures. Routine change calendars must not be used to delay blocking a confirmed dangerous access path. Concrete actions must remain within the organization's response authority.

### 9.2. Modify the authoritative source

If files are managed by configuration management, fix the authoritative source and deploy in a controlled manner. Editing only on the host can cause the key to return on the next sync.

If keys come from `AuthorizedKeysCommand`, update the underlying data source actually providing keys. If the credential is a certificate, handle trust, principals, validity, or corresponding revocation mechanisms; removing a plain public key entry is insufficient.

For suspected credential compromise, scan for the same fingerprint on other accounts and hosts within response scope. Also assess whether an attacker could have added new credentials or altered configurations while having access.

### 9.3. Do not assume an SSH daemon restart is required

With standard authorized keys files, contents are read on new authentication attempts; editing the file does not require restarting all of `sshd`. If modifying daemon configuration, validate syntax and reload per system mechanism while maintaining a verified administrative access path.

Dynamic key sources may have caches in services or intermediate layers. Understand propagation times and test fresh authentication after changes rather than assuming from the update action.

### 9.4. New authentication differs from old sessions

Removing a key stops new authentications via the removed entry, yet does not automatically close an already-open SSH session. Live ControlMaster connections can spawn new channels without repeating public-key authentication.

Test example in an authorized environment using the exact old credential:

```bash
ssh -F /dev/null -S none   -o ControlMaster=no   -o ControlPath=none   -o IdentitiesOnly=yes   -o IdentityAgent=none   -o PreferredAuthentications=publickey   -o PasswordAuthentication=no   -o KbdInteractiveAuthentication=no   -o BatchMode=yes   -i /secure-review-path/old_key   deploy@app-prod-01 true
```

If the environment requires a jump host, custom port, or different routing config, explicitly supply the real connection path; the example above does not include those settings. Always preserve host key verification per policy. Never disable server identity checking to make tests easier.

Control both accompanying certificates and any extra identities the client might offer. Inspect appropriate logs/debug output to confirm the credential was actually tested. If the client failed to reach the right server due to network errors, failure does not prove the key was rejected.

Use only credentials authorized for use in tests. If you do not possess the old private key, never request copying it solely for test evidence; use other verification methods with effective data, server logs, or authorized credential holders.

In incidents, closing sessions, revoking other credentials, checking for persistence, and investigating impact may be needed. Those are separate decisions beyond deleting an authorized key line.

## 10. Common findings and remediation approaches

### 10.1. Key belonging to a departed employee

**Signs:** key record links to an offboarded person; entry remains on admin or service accounts.

**Checks:** reconcile fingerprint and issuance history, not just comments. Determine if others share the private key and whether access remains on other hosts.

**Remediation:** revoke invalid grant relationships; if the key was shared, replace credentials for legitimate flows. Examine gaps in offboarding workflows and usage events occurring after access termination.

### 10.2. One personal key used across multiple privileged accounts

**Signs:** identical fingerprint appears under `root`, `deploy`, and `backup` across multiple environments.

**Risk:** compromising one private key opens numerous access paths; hard to separate users, workloads, and purposes.

**Remediation:** separate credentials by subject and scope, reduce direct privileges, and adopt time limits/JIT or certificates where appropriate. Avoid treating one rotation as fixing an overly broad authorization model.

### 10.3. Ownerless key with recent usage

**Signs:** logs show successful authentication; registry lacks an owner.

**Risk:** active access path with no accountable party.

**Remediation:** investigate via network sources, jobs, and provisioning history; apply interim controls based on risk. Set a clear remediation deadline. Recent activity is not implicit approval.

### 10.4. Key restricted on one line yet open on another

**Signs:** duplicate fingerprints, inconsistent options.

**Risk:** reviewers look at the line with `restrict` and miss the broad path.

**Remediation:** analyze all grant relationships of the credential, test connection contexts, and standardize policy at management sources. Never automatically keep “the first line” and delete the rest without assessing dependencies.

### 10.5. Authorized keys look clean yet account privileges are too broad

**Signs:** key has owner and expiration, yet the account can edit root scripts or manage container runtimes.

**Risk:** effective privilege scope exceeds approved purpose.

**Remediation:** narrow OS permissions and execution paths, separate accounts, or use tested restricted wrappers/commands. Key reviews must tie to least privilege on target accounts.

### 10.6. Key re-added after revocation

**Signs:** subsequent snapshots after sync contain the removed fingerprint again.

**Possible causes:** edited wrong source, multiple management pipelines, unexpired caches, or an actor with file write access re-adding it.

**Remediation:** identify the enforcing source, fix management permissions, and trace changes. An immediate post-deletion readback is insufficient when automated regeneration sources are known to exist.

## 11. Practical scenario

Operations reviews the `deploy` account across 12 production hosts. Policy requires deployments to run via managed runners and each credential to have an owner.

The inventory shows four groups:

| Group | Evidence | Initial analysis |
| --- | --- | --- |
| A | Runner key has owner and forced command; same key also has an optionless line on 2 hosts | Legitimate need yet inconsistent privileges |
| B | Key has comment with departed employee's name; not yet reconciled in registry | Need to verify credential identity and offboarding process |
| C | Backup key has no owner; logs show weekly usage | Operational dependency yet missing governance accountability |
| D | Trusted CA configured for account; principals file includes broad ops group | Certificate path exists beyond direct public keys |

An appropriate handling plan:

1. For A, identify what created the broad lines, narrow them after testing deployment and disallowed actions; check all 12 hosts.
2. For B, reconcile fingerprint and provisioning records, then revoke if access truly expired. Check for usage events after offboarding date.
3. For C, locate the workload and owner via logs, schedulers, and infrastructure records. Set a verification deadline and credential replacement plan if shared; do not ignore just because a job is running.
4. For D, review principals, certificate issuance rights, validity windows, and revocation. Do not mark the account complete simply because direct public key lines are clean.

Outputs are not just four “keep/delete” labels. Reports need counts of affected grant relationships, deployed changes, tests, open findings, and accountable owners.

## 12. Audit evidence and tracking metrics

An evidence package should let someone else reconstruct decisions:

- Scope of hosts/accounts/authorization sources and snapshot timestamp.
- Fingerprints, credential types, options, and relevant effective configuration.
- Owners, purposes, approvals, exceptions, and expirations.
- Log window, coverage level, and observation limitations.
- Review decisions with concrete rationales.
- Change tickets, execution status, and test outcomes.
- Open findings, assignees, and due dates.

Public keys are not private keys, yet comments, hostnames, accounts, and privilege maps can still be sensitive data. Store evidence in access-controlled systems with appropriate retention; never put private keys, passphrases, or unnecessary session contents into reports.

Useful metrics:

| Metric | Meaning | Pitfall to avoid |
| --- | --- | --- |
| Ratio of grants with verified owner | Inventory quality and accountability | Counting comments as owner evidence |
| Ratio of privileged rights reviewed on time | Control coverage | Counting only number of files opened |
| Count of orphaned or shared keys | Lack-of-accountability risk | Merging all matching-fingerprint records and losing scope |
| Time from revocation decision to blocking new auth | Enforcement effectiveness | Measuring from ticket creation and assuming applied |
| Recurring drift rate | Quality of management sources | Fixing hosts without fixing sources |
| Overdue open findings | Unaddressed risk | Marking findings complete upon sending an email to owner |

Denominators must be defined. “100% of keys reviewed” means little if counting only default files while skipping dynamic keys or certificate trust.

## 13. Self-check exercises

### Exercise 1 — Reading scope

A key has `restrict`, no `command`, and logs into an account permitted to run many programs. Can you conclude the key only performs one fixed task?

**Suggested answer:** No. `restrict` limits a set of SSH features yet does not turn an account into a single-task API. Inspect commands, account permissions, and actual execution capabilities.

### Exercise 2 — Reconciling identities

Two lines have different comments yet the same fingerprint; one line has `from`, the other does not. Should the review unit be one record or two?

**Suggested answer:** Keep two grant relationships to analyze scope while linking them to the same credential. Never take the restricted line as representative of every key use.

### Exercise 3 — Incomplete revocation

After deleting a local key, a user can still log in. List hypotheses to check before concluding OpenSSH ignored the change.

**Suggested answer:** Another authorized keys file, dynamic key source, valid certificate, another key offered by agent/client, different daemon configuration, key synced back, or an old multiplexed connection. Also check the exact host and connection path.

### Exercise 4 — Usage evidence

No fingerprint events appeared in 90 days, yet logs retain only 14 days and lack bastion data. Is there enough basis to record “key unused for 90 days”?

**Suggested answer:** No. State actual coverage and unknown gaps. Revocation decisions need additional data or adherence to policies for credentials lacking evidence.

### Exercise 5 — Owner does not equal user

A key belonging to the platform team has its private key held by six people. The registry lists a valid owner. What PAM problem still remains?

**Suggested answer:** Lack of individual actor identity, weak accountability, inability to revoke a single person, and wide key-compromise blast radius. Migrate to dedicated individual/workload credentials or an appropriately identified, time-bounded authorization mechanism.

## 14. Completion criteria for a review cycle

An authorized keys review can be considered complete for its defined scope when:

- Effective authorization sources, including exceptions and related certificate paths, have been identified.
- Every grant relationship has an owner or an explicit remediation finding.
- Account permissions and SSH restrictions have been evaluated against approved need.
- Decisions to keep, narrow, replace, or revoke have rationales and evidence.
- Changes are read back from management sources and target systems.
- Tests distinguish new authentications, old sessions, and post-authentication actions.
- Open findings reflect accurate status with assignees and deadlines.
- Evidence allows auditors to understand scope, methodology, and conclusion limits.

An authorized keys review is valuable when it turns a set of public keys into an accountable, time-bounded, and revocable access map. PAM's goal is controlling the path from credential to privilege—including how access is granted, used, monitored, and terminated.

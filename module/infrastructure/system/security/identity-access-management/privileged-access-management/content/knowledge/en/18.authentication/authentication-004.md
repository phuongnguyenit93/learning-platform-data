# SSH key authentication in privileged access management

## 1. What is SSH key authentication?

**SSH key authentication** is a mechanism where a client proves the ability to use a private key corresponding to a public key accepted by the server for an account. In an SSH session, the client generates a signature over authentication data bound to the connection; the server verifies the signature using the appropriate public key.

The private key does not need to be sent to the server to log in. Public keys can be supplied to the verifier, but permission to add or replace accepted public keys must be controlled: changing the trusted key list can change who is allowed to log in.

In PAM, SSH key authentication commonly appears in:

- Administrators accessing Linux servers or SSH-capable devices.
- Gateways using managed keys to open sessions to targets.
- Workloads performing automated administrative tasks.
- Systems issuing short-lived SSH certificates after authentication and authorization.

The goal is not merely "passwordless login." It is necessary to know who owns the key, where it may be used, into which accounts, with what permissions, for how long, and how it is revoked.

## 2. Three key types to distinguish

| Type | Entity using the private key | Verifier | Purpose |
|---|---|---|---|
| User key | Client, agent, or gateway | SSH server | Authenticates the client for an account on the target |
| Host key | SSH server | SSH client | Verifies the server's identity |
| SSH CA key | Managed signing service | Party trusting the corresponding CA | Signs certificates for user keys or host keys within scope |

The three key types do not substitute for one another.

A valid user key does not prove the client is connecting to the right server. A trusted host key does not mean every user is authorized to log in. Trusting a CA also requires distinguishing a user CA from a host CA and their accepted scopes.

**Public key** and **private key** are the two halves of a key pair. A public key is not a password; the private key is secret material that must be protected. A fingerprint helps identify a key via a hash, but does not by itself prove the owner or authority of that key.

In operating system documentation and configurations, "PAM" sometimes refers to Pluggable Authentication Modules. An option related to that mechanism in an SSH server does not automatically mean integration with a Privileged Access Management system featuring a vault, JIT, or session monitoring.

## 3. Conceptual authentication flow

~~~mermaid
sequenceDiagram
    participant C as SSH client
    participant A as Agent or private key store
    participant S as SSH server
    C->>S: Establish connection and negotiate SSH
    S-->>C: Prove server identity via host key mechanism
    C->>C: Verify host key trust
    C->>S: Request authentication for account using public key
    S->>S: Check key source and accepted conditions
    C->>A: Request signature over authentication data
    A-->>C: Signature
    C->>S: Signature proof bound to connection
    S->>S: Verify signature and account policy
    S-->>C: Authentication result
~~~

Simplified diagram; exchange details depend on SSH and the implementation. Essential points to preserve:

1. The client must verify the server against established trust.
2. The server accepts keys only per valid account and configured source.
3. The client proves ability to use the private key via a signature.
4. The signature is bound to data from the authentication process, not a generic proof reusable arbitrarily across connections.
5. Post-authentication account, session, and effective permission conditions on the target still apply.

Do not describe this mechanism as "the server asks the client to send the private key" or "the server encrypts a password with the public key." That is not how public key authentication works in SSH.

## 4. Successful authentication does not automatically mean appropriate permissions

Whichever account a public key is accepted for, the session inherits the permissions and conditions of that account, along with restrictions enforced by the system.

For example, engineer An's key is accepted for the `diagnostics` account. If that account can escalate to full administration, the name `diagnostics` does not automatically create least privilege.

Evaluate the following layers:

| Layer | Question |
|---|---|
| Requester identity | Who actually initiated the session? |
| Account mapping | For which accounts is the key or certificate accepted? |
| Key conditions | Are there source, command, or capability restrictions? |
| OS permissions | What can the account read, modify, and execute? |
| Privilege escalation | Can it use sudo, administrative tools, or equivalents? |
| Lateral movement | From the target, can it reach other resources? |
| Evidence | Can the human user be linked to the session and actions? |

If multiple people share one private key, the server may only know the shared key was used. A comment at the end of a public key line is insufficient to identify an individual in that situation.

PAM must preserve the link from the individual requester to the target account, even when a gateway uses a shared technical key due to platform constraints.

## 5. Where are accepted public keys stored?

### 5.1. Account-bound key lists

In many OpenSSH deployments, a common source is the target account's `authorized_keys`. The path and processing behavior depend on server configuration.

This file typically holds public keys, restriction options, and comments. It does not contain the private key needed to log in.

All of the following permissions carry security significance:

- Adding or replacing a public key line.
- Modifying restriction options on a line.
- Modifying the authorized keys source configuration.
- Changing the owner or write permissions of the directory and related files.
- Modifying the configuration management system distributing keys.

An account without full administrative rights can still establish persistent access if it can modify a critical key source.

### 5.2. Centralized or dynamic key sources

Some environments retrieve keys through an identity service, configuration management tool, or lookup mechanism supported by the SSH server.

This approach can assist centralized inventory and lifecycle management, but requires evaluating:

- Which data source is authoritative.
- What privileges the lookup component runs under.
- How authentication to the key source works.
- Caching and update latency.
- Behavior when the source is unavailable.
- Potential acceptance of stale or out-of-scope data.

"Centralized management" does not automatically guarantee instant revocation. Replicas, caches, and out-of-sync servers may still retain old keys.

### 5.3. SSH certificates

In a certificate model, the server can trust a user CA and validate client certificates per configuration. Distributing individual user public keys to every target is not strictly required as in a static key model.

An SSH certificate is a structure used in the SSH ecosystem; it is not implicitly an X.509 certificate.

Acceptance must evaluate the CA, certificate type, validity period, principals, and supported restrictions. A certificate with a valid signature is insufficient if the principal is not permitted to access the requested account.

## 6. Protecting private keys

### 6.1. Private keys are secret material

Do not place private keys in:

- Source code repositories.
- Support tickets or emails.
- Shared VM or container images without proper design.
- Logs, recordings, or unnecessary clipboards.
- Broadly shared directories.
- A secret store anyone can read without policy checks.

Copies and backups must also be managed. Deleting a copy on a laptop does not prove the private key no longer exists in backups, agents, build machines, or old images.

### 6.2. Passphrases protect key files at rest

A passphrase can encrypt a private key at rest, reducing risk if only the key file is taken without the means to unlock it.

The passphrase is not sent to the target as an SSH login password. The server typically sees signature proof, not directly how the user entered a passphrase on the client.

Once unlocked in an agent, the user may not need to re-enter the passphrase for each use. Therefore, do not rely solely on "the key has a passphrase" to conclude PAM received fresh MFA evidence for every session.

### 6.3. Agents and hardware holding keys

An agent can hold keys or provide signing capability so the client does not directly handle the private key each time. Hardware devices can hold non-exportable private keys and perform signing operations by design.

Evaluate:

- Who is allowed to invoke signing capability.
- Whether user presence or user verification is required.
- How long signing capability remains usable.
- What a compromised endpoint can ask to sign.
- How locking, revocation, and recovery work if the device is lost.

A touch confirming presence does not automatically equal user verification via PIN or biometrics. Check the actual properties of the authenticator and how the system uses it.

## 7. Host keys: protecting use of user keys against the wrong target

Clients need a basis of trust to identify the server. That basis may be a host key distributed through an appropriate channel, a host certificate from a trusted CA, or another platform-specific administrative process.

If a client disables host key verification to suppress warnings, it may connect to the wrong server. User key authentication does not replace this verification step.

Operational points to clarify:

- Do the hostname and endpoint map to the intended resource?
- When a server rotates its host key, who confirms the change?
- Are host keys unintentionally copied across multiple machines?
- How is the trust set on clients or gateways updated?
- How do clusters or dynamic endpoints use host keys or host certificates?

Collecting a host key over the network, such as with a key-fetching tool, does not by itself prove the key belongs to the legitimate server. Cross-checking against a trusted source is still required.

Do not handle host key change warnings by automatically deleting old trust and trusting any new key. Legitimate changes and signs of connecting to the wrong target must be distinguished before updating.

## 8. Illustrative lab operations

The commands below illustrate workflows on a compatible client. Do not run them in production directly from examples; hostnames and accounts are mock data.

### 8.1. Creating a dedicated key pair for the lab

~~~bash
ssh-keygen -t ed25519 \
  -f ~/.ssh/pam_lab_ed25519 \
  -C "alice:pam-lab"
~~~

The example selects one key type for illustration. Allowed key types and algorithms must match policy and the capabilities of clients, servers, and key-storage devices in the real environment.

If using a private key file, the tool may prompt for a passphrase upon creation. Do not put passphrases on the command line or in scripts visible in logs.

Two files are normally created under the illustrative names:

~~~text
~/.ssh/pam_lab_ed25519       → private key
~/.ssh/pam_lab_ed25519.pub   → public key
~~~

Do not overwrite an existing key pair in use. If the tool reports the file already exists, identify the owner and purpose before deciding.

### 8.2. Recording the fingerprint

~~~bash
ssh-keygen -lf ~/.ssh/pam_lab_ed25519.pub
~~~

Record the fingerprint along with owner, purpose, and allowed targets. Comments set by the creator are helpful for management but are not trustworthy proof of identity on their own.

### 8.3. Registering the public key via an approved process

Insert only the public key into a server-accepted source via administrative procedures. Do not send the private key for an administrator to "install for you."

If using `authorized_keys` on a suitable Unix system, ensure ownership and permissions of the home directory, `.ssh` directory, and related files meet server requirements. Values of 700 for `.ssh` and 600 for `authorized_keys` are commonly used in a basic setup, though ACLs, filesystems, configurations, and platforms can alter how they are evaluated.

Do not mechanically copy `chmod` or `chown` commands onto directories serving other management mechanisms.

### 8.4. Connecting with a designated key

Assuming host trust has been established through an appropriate procedure:

~~~bash
ssh \
  -i ~/.ssh/pam_lab_ed25519 \
  -o IdentitiesOnly=yes \
  -o StrictHostKeyChecking=yes \
  diagnostics@app-a.lab.example
~~~

The example uses corresponding OpenSSH client options:

- Specifying the identity controls which key is intended for the session.
- `IdentitiesOnly` helps avoid unbounded attempts with other identities merely because an agent holds them, depending on how the client processes configured identities.
- `StrictHostKeyChecking=yes` requires host trust verification to be satisfied; if valid trust is not yet established, establish it properly before continuing.

The command illustrates authentication; it does not prove the `diagnostics` account has narrow permissions or that the session passed through PAM.

## 9. Restricting a key via server-side options

Where supported by OpenSSH, an `authorized_keys` line can restrict sources or force execution of a command.

Intent example:

~~~text
restrict,from="192.0.2.10",command="/usr/local/sbin/pam-diagnostics-wrapper" ssh-ed25519 <PUBLIC_KEY_BASE64> alice:pam-lab
~~~

This is an illustrative line with placeholders, not data for direct installation. Address `192.0.2.10` is reserved for documentation.

Its components indicate:

- Accept only sources matching the `from` condition.
- Apply the `restrict` option set on supported versions.
- Force execution of an administrative wrapper instead of allowing arbitrary commands through this mechanism.

Understand the limitations:

1. The source seen by the target may be a gateway or an address behind NAT.
2. `restrict` limits SSH features per supported semantics; it does not automatically sandbox all programs running on the target.
3. Disabling pseudo-terminals may cause an interactive workflow not to function as expected.
4. The wrapper must be managed by an authorized party and not user-editable.
5. Never take raw `SSH_ORIGINAL_COMMAND` content and execute it as an unchecked shell command.
6. Tasks invoked by the wrapper still run under the account's permissions and may have escape paths if poorly designed.

Forced commands can be useful for fixed tasks, but do not automatically equal full JEA. Actions, parameters, input data, and indirect capabilities of allowed tools must be verified.

## 10. Agent forwarding and intermediate hops

### 10.1. Agent forwarding exposes signing capability

With agent forwarding, a remote host can access the agent's signing capability over the forwarded channel. The private key is not necessarily copied to the remote host, but a compromised host can abuse signing requests within what the agent allows.

Therefore, "the private key never left the laptop" is insufficient to conclude there is no remote key-usage risk.

Assess genuine need, signing conditions, time limits, and trust level of intermediate hosts. Do not enable forwarding out of habit for every session.

### 10.2. A jump host is not automatically a PAM gateway

A jump host may merely forward traffic to the target. For example, a `ProxyJump` flow can establish an SSH connection to the target with client-to-target encryption inside the transit path.

In that model, the intermediate host does not implicitly see command contents in the target session for full logging. Connection logs on a jump host differ from recordings of a gateway that genuinely brokers or terminates the protocol by design.

Additionally, using a jump host does not automatically require agent forwarding. Understand client mechanics before exposing extra signing capability on intermediate hosts.

### 10.3. The target becomes a pivot point

Once a user has a shell on A, they can initiate connections to B if programs, credentials, permissions, and networking allow. Blocking one type of SSH forwarding does not necessarily block every connection initiated by programs on A.

Combine:

- Narrow permissions and allowed tasks on A.
- Egress controls on A and ingress controls on B.
- Minimizing credentials or tokens usable from A.
- Restricting additional channels as needed.
- Evidence of onward connections within system capabilities.

## 11. Integrating SSH keys into PAM

### 11.1. Users hold keys

Users may hold private keys and be authorized by PAM or the system to use them within a scope.

Advantages may include compatibility with existing clients and mechanisms. In return, copies, key registration, devices, revocation, and paths outside PAM must be managed.

If the same public key is installed directly on many targets, locking the account only at the PAM portal may fail to prevent direct SSH logins.

### 11.2. Gateway holds keys or invokes signing capability

Users authenticate to PAM with individual identities. The gateway uses a private key from a vault or managed signing mechanism to open sessions.

Protect:

- Gateway permissions to retrieve or use keys.
- Mappings of users, targets, and accounts.
- Temporary copies, caches, or memory holding related material.
- Network reachability from the gateway.
- Evidence of sessions and effective accounts on targets.

Not revealing private keys to users reduces one exposure path, yet the gateway remains a privileged component requiring corresponding permission limits.

### 11.3. Issuing temporary access capability

JIT can be implemented by:

- Adding a temporary public key to a managed source.
- Returning a public key from a dynamic source during a valid window.
- Issuing short-lived SSH certificates.
- Allowing the gateway to use a key only with a valid grant.
- Combining the above mechanisms with permissions on the target.

Each method has different revocation semantics. Do not use a single "JIT" label to infer that all credentials, caches, and sessions expire simultaneously.

## 12. Short-lived SSH certificates and SSH CAs

### 12.1. What is signed and what is allowed

A user certificate binds a public key to attributes such as principals, validity periods, and conditions per system capabilities. The server must trust the appropriate CA and verify mappings to the requested account.

A principal is not itself an OS permission. It is part of determining where a certificate is permitted to be used; effective permissions are still governed by the target account and policy.

The signing service must check the subject, public key, scope, entitlement, and window before issuing a certificate. Allowing users to choose arbitrary principals or lifetimes turns the CA into an out-of-scope privilege grantor.

### 12.2. Reducing static key distribution increases focus on the CA

A CA can reduce the work of installing individual user keys on many targets, but the CA private key can sign many trusted certificates across the corresponding scope.

Control:

- Who may request signing and for which subject types.
- Where the CA key is held and used.
- Which servers trust that CA.
- Maximum lifetimes and allowed conditions.
- Issuance logs and correlation with PAM requests.
- CA rotation, transition windows, and handling a compromised CA.

CAs can be separated by environment or certificate type when appropriate to the design. The number of CAs alone does not reflect security if trust permissions remain overly broad.

### 12.3. Expiration and revocation

Certificate expiration typically affects new authentications per server checks. It does not guarantee a running shell terminates at the exact moment of expiration.

Some deployments provide key or certificate revocation lists, such as KRL in OpenSSH when configured. Effectiveness depends on distribution, configuration, and check timing; it must not be treated as a signal that automatically terminates all existing sessions.

Separate plans are needed for new issuance, already-issued certificates, and active sessions.

## 13. Inventory, rotation, and key revocation

### 13.1. Minimum record

A key or signing capability must link to:

| Category | Information |
|---|---|
| Identifier | Fingerprint, key type, and management ID |
| Owner | Individual, workload, or technical component |
| Purpose | Task and environment |
| Scope | Target, account, and accepted sources |
| Storage | Device, vault, agent, or signing service |
| Lifecycle | Creation date, changes, and designed lifetime |
| Permissions | Roles, forced commands, and related conditions |
| Dependencies | Automation, consumers, and copies requiring handling |
| Evidence | Registration, usage, rotation, and revocation |

Without knowing where a public key resides, confirming complete revocation when a private key is compromised is difficult.

### 13.2. Controlled rotation

An illustrative sequence for a key used by a consumer:

1. Identify affected targets and consumers.
2. Generate a new key pair in the appropriate key-holding environment.
3. Register the new public key within the allowed scope.
4. Update the consumer to use the new key.
5. Verify connectivity and permissions with the new key.
6. Remove acceptance of the old key per plan.
7. Confirm the old key can no longer open new connections.
8. Handle related copies, caches, and records.

Any dual-acceptance overlap period must have a purpose and deadline, not become an indefinite backlog. If the old key is suspected compromised, sequencing and priorities may differ based on incident response.

### 13.3. Revocation is more than deleting the private key at the source

Depending on architecture, it may be necessary to:

- Remove the public key from all accepted sources in scope.
- Disable related mappings or entitlements.
- Block issuance of new certificates or signatures.
- Distribute supported revocation data.
- Address active agents and signing capabilities.
- Restrict direct paths.
- Terminate sessions under appropriate authority.
- Verify results and any unverified portions.

Deleting a private key from one laptop does not make the public key disappear from targets. Removing a public key from a target also does not prove all sessions logged in with that key have stopped.

## 14. End-to-end example: diagnosing a production server

### 14.1. Context

An needs to diagnose `app-prod-a` for 30 minutes. An does not need to modify configurations or access `app-prod-b`.

The organization has PAM, a gateway, a managed credential source, and a verified diagnostic role on the target.

### 14.2. Granted flow

1. An authenticates with an individual identity and satisfies MFA per policy.
2. PAM checks entitlement, target, role, approval, and window.
3. The gateway receives permission to open the exact session.
4. The gateway verifies the host of `app-prod-a`.
5. The gateway uses a key or certificate within the granted scope.
6. The target accepts the diagnostic account with actual restrictions.
7. Logs link An, the request, fingerprint or certificate identifier, account, and session.

MFA at PAM and SSH key authentication to the target serve different roles. The target server may only see the technical account and the gateway's key, so PAM's linkage is critical evidence for individual accountability.

### 14.3. Paths to check

- Can An SSH directly using an old key?
- Does the gateway reuse the same key across overly broad accounts?
- Can the key or certificate be used on `app-prod-b`?
- Can the diagnostic account escalate privileges beyond its goal?
- Do agent forwarding or programs on the target open onward paths?
- How are sessions and tasks on the target handled upon expiration?

A single successful authorized flow does not answer questions about bypass paths.

### 14.4. Termination

When the window ends, the system stops new issuance and handles sessions per policy. Credentials or certificates are handled under their own lifecycle.

If interactive access at the gateway was disconnected without verifying task status on the target, the report must keep that distinction clear. Do not write "fully revoked" simply because a certificate expired.

## 15. Troubleshooting authentication failures

### 15.1. Classify before fixing

| Symptom | Cause categories to inspect |
|---|---|
| Cannot connect | DNS, routing, firewall, port, or service |
| Host key warning | Endpoint changed, trust not configured, or risk of connecting to wrong target |
| Cannot use private key | File permissions, format, passphrase, agent, or device |
| Server rejects public key | Wrong account, key source, options, file permissions, or policy |
| Certificate rejected | CA, principal, validity period, certificate type, or conditions |
| Too many identity attempts | Client tries unexpected keys before reaching the right one |
| Authentication succeeds but task fails to open | Account policy, shell, forced command, or target permissions |
| Works via PAM but direct path also works | Out-of-scope path needing remediation |

In a lab or within authorized scope, verbose client logs and server logs help correlate issues. When sharing logs, inspect hostnames, accounts, paths, identifiers, and related sensitive data.

Do not send private keys to support staff to reproduce errors. Public key fingerprints and required diagnostics can be checked without handing over secrets.

### 15.2. Reflexive changes to avoid

Do not disable host key checking, grant broad write permissions to `.ssh` directories, or allow all sources just to get past an unexplained error.

Also do not re-enable weaker methods or open direct privileged logins without going through proper change procedures. First determine whether the failure lies in connectivity, trust, authentication, or authorization.

## 16. Verification and operational evidence

| Scenario | Result to confirm |
|---|---|
| Right key, right account, right source | Performs only valid scope |
| Valid key but wrong account | Does not log in merely because the same key exists elsewhere |
| Key removed from accepted source | Cannot open new connections in the updated scope |
| Server changes host key unconfirmed | Client does not automatically drop trust checks |
| Key lookup source unavailable | Behavior matches designed policy, cache, and limits |
| Certificate from another CA | Not accepted like the trusted CA |
| Certificate with out-of-scope principal | Does not open accounts outside mapping |
| Expired certificate | No new authentication per server semantics |
| Revoked key or certificate | Revocation data applied at check points |
| Unneeded forwarding or tasks | Restricted at defined layers |
| Gateway terminates session | Outcomes on target tracked separately |
| Rotation for automation | Consumer uses new key; old key no longer accepted in scope |

Evidence should link request ID, requester or workload identity, target, account, fingerprint or certificate identifier, timestamps, and session outcome.

Do not store private keys, passphrases, or full tokens in records. Fingerprints are useful for cross-referencing, but an isolated fingerprint cannot replace trusted log sources and linkage chains.

Trackable metrics include keys without owners, keys accepted outside PAM scope, overly shared credentials, incomplete rotations, and targets missing revocation data. Inventory scope must be clear; percentages across managed machines do not automatically represent the entire infrastructure.

## 17. Applied exercise

A team shares the same private key among all engineers and places the public key in administrative accounts across many machines. The key is stored in a shared folder. Users go through a jump host, while targets still accept direct SSH over VPN. The team believes having a passphrase and jump-host logs provides MFA and full recording. When an engineer leaves, the team deletes the key copy on that person's laptop.

Analyze:

1. At which points is individual identity lost?
2. What has the client-side passphrase proven and not proven to PAM and the server?
3. Does the jump host actually observe target session contents?
4. Which key acceptance sources and key copies must be inventoried?
5. Why is deleting one copy of a private key insufficient for revocation?
6. How would you transition to narrow permissions, managed credentials, or short-lived certificates?
7. What must be verified separately for new connections and open sessions?

A sound plan must clarify owners, key scope, host trust, target permissions, and session lifecycle. It meets requirements when it can prove who accessed, using which signing capability, to which exact resources, and how far revocation actually reaches.

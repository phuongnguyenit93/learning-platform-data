# Known hosts control: controlling SSH server identity in PAM

## 1. Objectives and scope

When opening a privileged SSH session, operators often focus on the question “who is permitted to log in?”. However, another question must be answered first: **is the client actually connecting to the right approved server?**

Known hosts control is how an organization establishes, distributes, verifies, and revokes trust in SSH server identities. In Privileged Access Management (PAM), this control protects administrative sessions from going to the wrong destination or accepting an impersonating server, while generating evidence for granting and exercising special privileges.

After this lesson, you will be able to:

- Distinguish a server's host key from keys used to authenticate users.
- Explain the meaning of `known_hosts`, fingerprints, host certificates, and trust markers.
- Establish a workflow to onboard host keys into a trust store through an independent verification channel.
- Apply host key verification policies for administrative workstations, bastions, PAM proxies, and automated tasks.
- Handle key changes, host replacements, and incidents without losing target identity control.
- Identify evidence to retain for auditing and incident response.

This lesson uses illustrative hostnames in `pam.example`. Configuration snippets assume OpenSSH clients; PAM gateways or SSH libraries may have different interfaces and capabilities. Inspect the actual configuration of the component initiating each connection.

## 2. Two directions of authentication in an SSH connection

An SSH connection involves two distinct identity problems:

| Authentication direction | Question | Related components |
|---|---|---|
| Client authenticates server | Is this actually the server to administer? | Host key, host certificate, client trust store |
| Server authenticates client | Is this user or service allowed to log in? | User key, user certificate, password, MFA, account policy |

The private host key belongs to the SSH server. During connection setup, the server proves possession of that key per the protocol. The client compares the received identity against its trust source.

User private keys belong to the person or service logging in. Public keys in `authorized_keys` or user certificate mechanisms help the server authenticate the client. Putting a user's public key in `known_hosts` does not replace host key verification; putting a host key in `authorized_keys` likewise does not create a valid known hosts policy.

A useful order of reasoning is:

```text
Identify intended target
        |
        v
Establish connection and authenticate server identity
        |
        v
Authenticate user or service account
        |
        v
Apply privileges, execute operations, record session
```

Transport encryption alone does not prove the other end is the server you intended to reach. If the client accepts a spoofed server's key, traffic may still be encrypted—yet sent to the wrong party.

Similarly, a vault may dispense credentials on time, JIT may bound validity windows, and session recording may capture every action. None of those controls compensate for a PAM proxy skipping server identity verification.

## 3. Host keys, fingerprints, and trust stores

### 3.1. A host key is an asset to manage

A server may hold multiple host keys corresponding to different algorithms. Depending on configuration and capabilities on both sides, a connection selects a compatible option.

Do not conflate:

- **Host key**: public/private key pair for server identity.
- **Fingerprint**: short representation computed from the public key for comparison.
- **Hostname**: logical name used by the client to select targets and look up trust.
- **IP address**: network address at connection time.
- **Asset**: managed entity with owner, environment, and lifecycle.

A matching fingerprint is meaningful only after the organization binds that fingerprint to the exact asset via a trusted source.

### 3.2. Common known hosts locations

With OpenSSH, common locations include:

- `~/.ssh/known_hosts`: per-user trust store.
- `/etc/ssh/ssh_known_hosts`: system-wide shared trust store.
- Custom paths configured via `UserKnownHostsFile` or `GlobalKnownHostsFile`.

A filename does not determine trustworthiness. Control who can edit the file, where it is distributed from, and which application actually reads that file.

In a PAM environment, the trust store inside a proxy container may differ completely from the trust store on an administrator's laptop. A file mounted into a new image may also differ from the file used by the currently running proxy version.

### 3.3. Entry format

A typical entry has the structure:

```text
[marker] host-patterns key-type public-key [comment]
```

Illustrative examples, where the bracketed public key placeholder must be replaced with a real key:

```text
db01.pam.example ssh-ed25519 <PUBLIC_KEY_BASE64> asset=db01 environment=prod
[db01.pam.example]:2222 ssh-ed25519 <PUBLIC_KEY_BASE64> asset=db01 endpoint=admin-2222
```

For non-default ports, names used in known hosts normally take the form `[hostname]:port`. An entry for port 22 does not automatically cover an endpoint on port 2222.

An entry may contain a comma-separated list of names or patterns per supported syntax. Add aliases only after verifying they truly point to the same authorized identity. Avoid binding keys with overly broad patterns merely to reduce operational effort.

Comments help human readers identify entries, yet do not replace an inventory store and approval process. Writing `environment=prod` in a comment does not make SSH enforce environment boundaries.

### 3.4. Special markers

| Marker | Meaning | Accompanying controls |
|---|---|---|
| No marker | Pins one public host key for matching names or patterns | Must manage addition, rotation, and removal of keys |
| `@cert-authority` | Trusts a CA to verify host certificates within matching name scope | Protect CA, bound scope, and control certificate issuance |
| `@revoked` | Marks a key as revoked so clients reject it when checking applies | Distribute updates completely and test revocation scenarios |

A trust store can contain multiple trust sources. Adding a CA alone does not remove raw host keys pinned elsewhere. If policy mandates host certificates, review alternative trust paths and confirm which identity types are actually accepted.

### 3.5. Hashing hostnames

`HashKnownHosts yes` prevents newly client-saved entries from exposing hostnames directly in the file. It does not encrypt public keys, does not turn an untrusted key source into a trusted one, and does not replace host key verification.

Setting this option also does not automatically convert pre-existing entries. Hashing an existing file requires a controlled conversion step. Conversion tools may create a backup copy containing unhashed names; that backup also requires protection per data lifecycle policy.

To search for an entry even when names are hashed, use:

```bash
ssh-keygen -F db01.pam.example -f /etc/pam/ssh_known_hosts
ssh-keygen -F '[db01.pam.example]:2222' -f /etc/pam/ssh_known_hosts
```

Hashing hostnames primarily reduces exposure of the target list if the file is read without authorization. Identity trustworthiness still depends on the key onboarding workflow and permissions to modify the trust store.

## 4. Threat model for an administrative session

Scenarios to consider include:

1. DNS or network routing directs the client to a different host.
2. A bastion or PAM proxy connects to the wrong environment due to a shared alias.
3. A server is rebuilt yet the provisioning workflow does not trigger a trust update request.
4. Multiple machines are cloned from an image containing the same private host key.
5. A private host key is stolen and used to impersonate the server.
6. Automated pipelines ignore all warnings to keep tasks from hanging.
7. An operator immediately deletes the old entry upon seeing “host identification has changed”.

Known hosts control detects untrusted keys or keys mismatching existing trust. It does not automatically determine the cause of the discrepancy. A changed key can be an approved operation, a misconfiguration, or an attack; investigate using independent data.

Also understand limitations: if an attacker holds a still-trusted private host key, pinning the old public key cannot distinguish the spoofed server. In that case, revoke trust, rotate keys, and handle the exposure scope. If the real server itself is compromised, a valid SSH identity also does not prove the operating system remains safe.

## 5. Binding identity before putting a key into service

An administrative record should describe at least:

| Attribute | Example | Purpose |
|---|---|---|
| Asset ID | `asset-prod-db-01` | Avoid relying solely on DNS |
| Owner | Data platform team | Provides an accountable verification party |
| Environment | Production | Defines trust boundary |
| Endpoint | `db01.pam.example:22` | Binds name and port |
| Trust method | Pinned host key | Identifies appropriate update workflow |
| Key type and fingerprint | `ssh-ed25519`, `SHA256:…` | Matches each exact key |
| Verification source | Controlled management console | Explains why the key is trusted |
| Change reference | `CHG-2048` | Links to approval |
| Trust store version | `pam-trust-prod-017` | Identifies which session used which trust set |
| Lifecycle | Active, pending removal, revoked | Supports rotation and investigation |

Do not store private host keys in this inventory. While a fingerprint is not a login secret, asset mappings and administrative routes can still be internal data requiring restricted read access.

If the same key appears across multiple unrelated servers, determine whether that is an approved design or a cloning mistake. Sharing private host keys widens impact if one copy leaks and reduces the ability to distinguish individual machines.

## 6. Bootstrap: verifying keys on first use

### 6.1. Bounded trust on first use

On initial connection, a client may ask the user whether to trust the received key. If the user verifies the fingerprint via an independent trusted source before accepting, that action can be part of a bootstrap workflow.

Merely typing `yes` because “this is the first time” places trust in the network path at that moment. That approach does not satisfy strong verification requirements for sensitive administrative targets.

For production PAM, bootstrap trust before allowing the first privileged session. Missing trust errors should become onboarding requests, not excuses to disable verification.

### 6.2. Independent verification sources

Sources usable when already inside a trusted workflow:

- Hypervisor or physical server management console with access controls.
- Provisioning pipeline outputting the public host key paired with asset identity.
- Configuration management system with an authenticated channel and controlled change permissions.
- Owner confirming the fingerprint retrieved from the target host via an independent authenticated admin channel.

“Independent” does not mean opening a second terminal window over the same untrusted path. Fetching a key over the network and taking a fingerprint from that same fetch does not create two independent verification sources.

### 6.3. Collection and comparison example

Collect a candidate key:

```bash
ssh-keyscan -T 5 -p 22 -t ed25519 db01.pam.example > /tmp/db01-hostkey.candidate
ssh-keygen -lf /tmp/db01-hostkey.candidate -E sha256
```

`ssh-keyscan` retrieves the public key offered by an endpoint. It does not verify that the endpoint belongs to the intended asset. Therefore, the candidate file must be treated as untrusted data.

From the trusted console of that exact target host, obtain the fingerprint of the configured active public host key, for example:

```bash
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub -E sha256
```

Compare key type, fingerprint, asset, name, and port. If the server uses non-default host key paths, retrieve the exact corresponding public key rather than assuming default files are always active.

If the candidate is empty, lacks expected algorithms, or shows unexplained multiple results, pause onboarding to verify. Do not switch algorithms or disable checks just to make the test succeed.

After comparison and approval, place the verified public key into the managed trust store. Avoid running a “scan and append straight to production” pipeline, as that skips deciding whether the key should be trusted.

### 6.4. Full onboarding workflow

```text
Request to add endpoint and owner
            |
            v
Collect candidate key + independent verification
            |
            v
Review asset, name, port, and environment mapping
            |
            v
Create approved trust store release
            |
            v
Distribute to the client/PAM proxy actually connecting
            |
            v
Test valid connection and test wrong key rejection
            |
            v
Permit privileged session use
```

Onboarding evidence must answer: who verified it, from where, which key was approved, and which clients received that release.

## 7. Client policies for privileged sessions

### 7.1. Meaning of StrictHostKeyChecking

| Value | General behavior for unknown hosts | When a known host key changes | Usage in PAM |
|---|---|---|---|
| `yes` | Rejects if no matching trust exists | Rejects untrusted change | Appropriate when trust is pre-managed |
| `ask` | Prompts user when approval is needed | Refuses to automatically accept changed key | Use only in guided bootstrap with verification |
| `accept-new` | Automatically accepts unknown host keys | Rejects changes to already-known keys | Retains first-use risk; not equivalent to pre-approval |
| `no` or `off` | Allows many cases without prior trust | May proceed with varying restrictions | Unsuitable as verification policy for privileged targets |

`accept-new` helps in certain operational models yet does not solve first-use verification. Do not present it as strong pre-verified production policy solely because it blocks subsequent changes.

`BatchMode yes` prevents interactive authentication prompts in automation; it is not a host trust policy. Explicitly configure `StrictHostKeyChecking` rather than inferring server verification behavior from `BatchMode`.

### 7.2. Pinning example for a managed client

```sshconfig
Host pam-db01-prod
    HostName db01.pam.example
    Port 22
    User pam-operator
    StrictHostKeyChecking yes
    UserKnownHostsFile /etc/pam/ssh_known_hosts
    GlobalKnownHostsFile /etc/ssh/ssh_known_hosts
    UpdateHostKeys no
    BatchMode yes
```

In this example:

- PAM's dedicated trust store is supplied at `/etc/pam/ssh_known_hosts`.
- The global trust store is still declared, so entries there must also be managed within the same policy scope.
- `UpdateHostKeys no` reflects a decision to update trust strictly via centralized rollout workflows.
- Alias `pam-db01-prod` is a configuration label; confirm the actual name used to look up the host key, especially when `HostKeyAlias`, canonicalization, or other settings apply.

If policy permits only a single trust source, configure and test to exclude out-of-policy extra sources. Naming a file “managed” does not make other files stop taking effect.

You can inspect the client's resolved configuration:

```bash
ssh -G pam-db01-prod
```

Check at least `hostname`, `port`, `stricthostkeychecking`, `userknownhostsfile`, `globalknownhostsfile`, `hostkeyalias`, `proxyjump`, and `updatehostkeys` if present. This output shows effective configuration, not a substitute for connection testing and inspecting the key actually received.

System-file configs may not form an enforceable boundary if users can run custom clients or pass overriding flags. For hard enforcement, a managed PAM proxy or runner must control the executable, configuration, trust store, and egress path for privileged sessions.

### 7.3. Trust store permissions

A centrally managed trust store needs appropriate ownership and write permissions. Accounts opening privileged sessions should not simultaneously have arbitrary write permissions over the key set used by the proxy.

In containers or runners, the trust store can be mounted read-only for the SSH process. Still, manage permissions to modify images, deployment manifests, mount specs, and distribution sources. Read-only at one layer does not stop someone authorized to replace the entire workload.

Public host keys do not need to be treated as secrets like login credentials. The main goal of file permissions is protecting integrity and limiting internal topology exposure where necessary.

## 8. Bastions, ProxyJump, and PAM session proxies

An administrative workflow may involve multiple SSH connections:

```text
Admin workstation -- SSH A --> Bastion
         |
         +----- SSH B through forwarded channel -----> Target host
```

With OpenSSH `ProxyJump`, the client normally authenticates the bastion host and target host separately; routing a target connection through forwarding does not mean target identity was verified by the bastion on the client's behalf.

Illustrative configuration example:

```sshconfig
Host pam-bastion-prod
    HostName bastion01.pam.example
    User pam-entry
    StrictHostKeyChecking yes
    UserKnownHostsFile /etc/pam/ssh_known_hosts
    GlobalKnownHostsFile /etc/ssh/ssh_known_hosts
    UpdateHostKeys no
    BatchMode yes

Host pam-db01-via-bastion
    HostName db01.pam.example
    User pam-operator
    ProxyJump pam-bastion-prod
    StrictHostKeyChecking yes
    UserKnownHostsFile /etc/pam/ssh_known_hosts
    GlobalKnownHostsFile /etc/ssh/ssh_known_hosts
    UpdateHostKeys no
    BatchMode yes
```

Valid trust is needed for both `bastion01.pam.example` and `db01.pam.example`, and each host's configuration must be tested separately.

With a PAM session proxy that terminates and re-establishes sessions, the flow differs:

```text
User -- inbound session --> PAM gateway -- outbound SSH --> Target host
                                 |
                                 +--> Trust store used for outbound SSH
```

Here, the trust store on a laptop does not protect the connection from the gateway to the target. Identify which component initiates outbound SSH, what that component verifies, and where failure logs reside.

A responsibility matrix should clearly state:

| Hop | Party verifying server identity | Trust to manage |
|---|---|---|
| User to SSH bastion | User client | Bastion host key or CA |
| OpenSSH client to target via ProxyJump | Client initiating target connection | Target host key or CA |
| PAM gateway creating outbound SSH session | Gateway SSH stack | Gateway's trust for targets |
| Automated runner to bastion or target | Runner client | Correct trust store version in runner |

Do not conclude the entire flow is secure from a single successful SSH test on a laptop.

## 9. Host certificates and CAs

When there are many servers or rapidly changing assets, pinning each raw host key creates high update overhead. SSH host certificates allow clients to trust an authoritative CA issuing server identities within a defined scope.

Example trust entry, with the actual CA public key replacing the placeholder:

```text
@cert-authority *.pam.example ssh-ed25519 <HOST_CA_PUBLIC_KEY_BASE64> host-ca=prod
```

The client must still verify the certificate is valid for the target name, CA signature, validity period, and related constraints. The CA entry's pattern is a client-side trust scope; it does not substitute for issuing accurate principals in the certificate.

For example, if a server presents a certificate for `db02.pam.example`, trusting the CA for `*.pam.example` does not make that certificate valid for `db01.pam.example`.

You can inspect a provided certificate for review:

```bash
ssh-keygen -L -f ssh_host_ed25519_key-cert.pub
```

The command displays certificate details; reviewers must still reconcile issuer, principals, validity period, and issuance policy with CA management records. Reading a certificate does not prove the network endpoint holds the matching private key.

Critical controls:

- Separate CA scope for production and non-production environments when policy requires.
- Issue principals matching verified asset identities.
- Protect CA private keys proportionally to the number of hosts the CA can attest.
- Restrict request and approval permissions for certificate issuance.
- Manage validity periods, clock synchronization, and renewal workflows.
- Provide revocation mechanisms actually supported and updated on clients.

Host CAs authenticate **servers**. User CAs authenticate **connecting users**. These two roles must be kept distinct across keys, policies, and evidence.

Short-lived certificates shrink the window a certificate remains usable, yet do not replace immediate action when a private key or CA is compromised.

## 10. DNS, IPs, aliases, and dynamic endpoints

### 10.1. DNS changes do not necessarily mean host key changes

An IP may change while the same server keeps its key. Conversely, the same IP may be assigned to a new machine with a new key.

Therefore, never treat IP as sole proof of identity. When analyzing mismatches, correlate DNS, network path, asset ID, and provisioning lifecycle.

Some configurations also check or store IP details alongside hostnames. This behavior is affected by options such as `CheckHostIP` and connection models. Inspect actual configuration rather than assuming every client checks the same set of names/IPs.

### 10.2. Aliases must carry stable meaning

If an alias points to production today and staging tomorrow, trust may continue pointing to the wrong context.

`HostKeyAlias` can be useful when needing a stable trust lookup name or distinguishing endpoints behind port forwarding. Yet aliases also alter the hostname identity the client uses to look up trust and validate host certificates. Use only with a clearly designed mapping and tested matching principals.

Never assign one shared host key alias across independent targets just to “silence known hosts errors”.

### 10.3. Load balancers and ephemeral machines

If one DNS name routes to multiple servers holding distinct keys, receiving a different key per session can be a result of design rather than client error. Choose an appropriate identity model:

- Manage and approve the backend hosts' dedicated key set.
- Use host certificates with proper principals for the service name per policy.
- Provide dedicated stable administrative endpoints per asset.

Do not resolve this by disabling checks or distributing a shared private host key without control. For ephemeral infrastructure, provisioning must bind SSH identity to new assets before opening administrative access.

## 11. Planned rotation

### 11.1. Pinning via centralized workflow

A typical host key rotation workflow may include:

1. Confirm change request, owner, and list of affected clients.
2. Generate or provision the new key on the server per approved process.
3. Verify the new public key via an independent channel.
4. Distribute trust containing both old and new keys during a bounded transition phase.
5. Deploy server configuration using the new key and verify which algorithm is actually negotiated.
6. Confirm affected proxies, runners, and admin workstations connect using the new identity.
7. Remove old trust on schedule; if key compromise is suspected, apply appropriate revocation.
8. Retain rollout outcomes, remaining failure scope, and change closure evidence.

Adding a new key on the server alone does not guarantee clients pick it; servers hold multiple keys and clients have their own algorithm preferences. Verification checks must confirm which key or certificate was actually used, not just the session exit code.

In routine rotations, rollback can be pre-planned. When the old key is confirmed compromised, rolling back to the old key is no longer a safe recovery option.

### 11.2. Role of UpdateHostKeys

OpenSSH offers the `UpdateHostKeys` mechanism to learn additional host keys from a server after that server has already been authenticated, when both sides and configuration conditions support it.

This mechanism can assist rotation, yet:

- It is not an independent verification method for previously untrusted hosts.
- It does not prove the system remains safe if a currently trusted private key was compromised.
- It depends on server support, host authentication method, and client ability to update its trust store.
- It can conflict with read-only trust store models updated through centralized releases.

Thus, enabling or disabling it must be a deliberate design decision. If used, test on exact client/server versions and current trust models, and clarify whether learned keys are logged, reviewed, and distributed to other clients.

## 12. Revocation and handling key change warnings

### 12.1. Warnings are stop signs for verification

Upon seeing a warning like “REMOTE HOST IDENTIFICATION HAS CHANGED”, do not jump to concluding either that the server is under attack or that it is just a normal rebuild.

An appropriate runbook:

1. Stop the failing connection and record timestamp, target, client, proxy, and correlation ID.
2. Identify the trust store actually used and which entry matches the name/port.
3. Check for approved changes, rebuilds, routing changes, or DNS changes.
4. Compare the newly received key against the key on the exact asset via an independent channel.
5. Assess potential host key compromise, wrong endpoint, or proxy misconfiguration.
6. Update trust only after concluding root cause and obtaining approval per process.
7. Re-verify connection, client scope, and event closure evidence.

Lookup commands for investigation:

```bash
ssh-keygen -F db01.pam.example -f /etc/pam/ssh_known_hosts
ssh-keygen -F '[db01.pam.example]:2222' -f /etc/pam/ssh_known_hosts
```

Do not blindly delete “the failing line” across all known hosts files. The same target may appear in user trust stores, system trust stores, or dynamic sources configured by the client.

### 12.2. Why ssh-keygen -R is not a verification control

`ssh-keygen -R` removes entries matching a name from the specified file. It does not check whether the new key belongs to the legitimate server.

In a staging copy of the trust store, once a change has been verified and old entries need removal, you can run:

```bash
ssh-keygen -R db01.pam.example -f ./ssh_known_hosts.staging
```

Then add the verified approved key, review the diff, test, and distribute the new release. Removal can delete other matching entries for that name, so inspect the full change diff.

In particular, deleting an entry and reconnecting with an auto-accept mode removes the barrier without creating new trust evidence.

### 12.3. Untrusting and revoking are two different things

Removing a key from a file may cause subsequent connections to treat the host as unknown. If another source still trusts that key or the client permits auto-adding new hosts, removal does not guarantee rejection.

Revocation is more explicit: the key or certificate is rejected even if previously present in a trust set. Mechanisms such as the `@revoked` marker or a revocation list configured via `RevokedHostKeys` on supporting clients can be used.

For certificates, design revocation for the right object: host key, specific certificate, or CA per incident scope. Do not assume all PAM products support the exact same revocation list format or distribution method.

After updates, test both directions:

- Current legitimate identities still connect.
- Revoked identities are actually blocked on clients in scope.

If a CA is compromised, rotating one server's host key does not resolve the full incident. Address CA trust, the scope of certificates potentially issued without authorization, and distribution of new trust.

## 13. Automation and CI/CD

Automated tasks lack a human watching prompts, so trust must be provisioned before the job runs.

A suitable model:

```text
Inventory source + verified keys
               |
               v
Review and build trust store release
               |
               v
Versioned and integrity-protected artifact
               |
               v
Runner/PAM proxy loads exact version
               |
               v
SSH with strict verification policy
               |
               v
Log outcome + trust version + actual target
```

Key operational requirements:

- Jobs do not fetch network candidates and promote them directly to trust in the same step.
- Anyone editing deployment logic does not automatically hold permission to bypass production trust approvals.
- Trust files are supplied before SSH runs, with appropriate permissions.
- Newly spun-up runners do not depend on leftover known hosts from old machines.
- Image versions and trust store versions are logged sufficiently for reproducibility.
- When trust is missing or keys mismatch, jobs fail with classifiable errors.

Never use `StrictHostKeyChecking=no`, `UserKnownHostsFile=/dev/null`, or “trust all hosts” library flags to fix pipeline errors. If policy requires pre-approval, `accept-new` also fails to satisfy that requirement.

For SSH libraries, locate equivalent host key verification APIs, define the trust source, and test mismatches. Having a known hosts file in an image does not prove the library actually reads that file.

## 14. Evidence and auditability

A host trust control event should correlate with the PAM session and configuration changes. Illustrative internal logging schema:

```json
{
  "event_type": "ssh_host_identity_check",
  "session_id": "pam-session-4821",
  "asset_id": "asset-prod-db-01",
  "requested_host": "db01.pam.example",
  "requested_port": 22,
  "connection_origin": "pam-proxy-prod-02",
  "trust_mode": "pinned_host_key",
  "key_type": "ssh-ed25519",
  "observed_fingerprint": "SHA256:<fingerprint>",
  "trust_store_version": "pam-trust-prod-017",
  "result": "matched",
  "change_reference": "CHG-2048"
}
```

This is an illustrative schema for an organization's collection system, not a claim that OpenSSH emits such JSON natively. Combining client logs, inventory, proxy logs, and deployment metadata may be required.

Lifecycle evidence required:

| Event | Key evidence |
|---|---|
| Onboarding | Independent verification source, fingerprint, owner, approval |
| Trust distribution | Version, client scope, rollout results |
| Connection | Requested target, origin, verification result, PAM session |
| Rotation | Old/new keys, transition plan, test results |
| Revocation | Reason, scope, distribution timestamp, and rejection test |
| Exception | Accountable person, expiration, approved compensating controls |

If enabling verbose SSH logging for diagnostics, limit collection duration, read access, and shared data. Never include private keys, passwords, or sensitive session contents in trust reports.

Operational metrics should separate un-onboarded hosts, mismatches, stale trust stores, and expired certificates. A high connection success rate means nothing if clients are bypassing verification.

## 15. Practical scenario: production database rebuilt

The infrastructure team rebuilds `db01.pam.example` after maintenance. DNS remains unchanged, yet the new machine generates a different host key. The PAM proxy rejects administrative sessions; an engineer proposes clearing known hosts on all proxies.

Analysis:

- The mismatch shows the control is detecting an identity change.
- Unchanged DNS does not prove the new key is approved.
- Reconcile the new asset, rebuild request, and fingerprint from a trusted console.
- Bulk-deleting entries breaks the old key binding without establishing a trusted binding to the new key.

Remediation steps:

1. Correlate the mismatch event with the rebuild request and confirm the right asset.
2. Obtain the new key fingerprint via a controlled management console.
3. Review name/port mappings and update trust in a versioned release.
4. Distribute to all proxies capable of handling sessions for this asset.
5. Test valid connections and test unapproved keys in a test environment.
6. Remove old trust or revoke according to lifecycle policy and risk level.
7. Retain evidence, then add trust onboarding to the rebuild workflow.

If no valid rebuild request is found or the fingerprint fails to match the independent source, handle as an event requiring investigation. Never grant a broad exception to restore login ability before knowing what you are logging into.

## 16. Controlled lab exercise

Execute in a lab with separate client and server. Use test accounts; never use production administrative credentials or change host keys on live user-serving machines.

### Part A — Untrusted host

- Prepare the client with an isolated lab trust store and `StrictHostKeyChecking yes`.
- Connect to a server with no entry.
- Expected outcome: the client refuses to complete connection to the untrusted host.
- Record the error to distinguish it from account permission failures.

### Part B — Proper bootstrap

- Collect a candidate key.
- Obtain the fingerprint from an independent lab console.
- Compare and add the verified key to the lab trust store.
- Reconnect with a valid account.

Expected outcome: server identity verification passes; login succeeds only if user authentication is also valid.

### Part C — Changed host key

- Keep client and trust store unchanged.
- Use a prepared lab endpoint presenting a different host key for the same test name/port.
- Reconnect and observe the mismatch.
- Confirm the workflow does not auto-delete the entry or auto-accept the new key.

### Part D — Hop-by-hop check

- Set up a path via a bastion.
- Break bastion trust in the lab config and confirm it is blocked.
- Restore bastion trust, break target trust, and confirm the target connection is blocked.
- Demonstrate the two tests fail at two distinct points.

### Part E — Rotation or certificate

Depending on the lab model, execute one of two branches:

- Pinning: distribute the new verified key, switch the server to the new key, confirm the old key is no longer accepted per policy.
- Certificate: test that a valid certificate with matching principal is accepted; a certificate with wrong principal or invalid timing is rejected.

If using revocation, add a test showing revoked keys/certificates are rejected. Save trust store version, effective configuration, and outcomes for each case.

Completion criteria are not merely “SSH works”. The exercise meets requirements when you prove both that valid connections are permitted and invalid identities are blocked.

## 17. Common mistakes and self-check questions

| Mistake | Consequence | Remediation direction |
|---|---|---|
| Scan and auto-add to trust | Accepts unverified identity | Reconcile via independent source before approval |
| Trust on first use simply by typing yes | Unknown which asset owns the key | Bootstrap with owner and evidence |
| Configure only laptops | Proxy outbound SSH may still skip checks | Control the exact component initiating each hop |
| Ignore ports or aliases | Matches wrong entry, updates wrong target | Review effective config and trust lookup names |
| Shared private host key via image cloning | Expands spoofing blast radius on key leak | Generate unique identities or design suitable certificates |
| Delete entry upon warning | Loses pinning without establishing new trust | Investigate and update via verified change |
| Add CA while keeping out-of-policy trusts | Path accepting unintended identities remains | Review all trust sources and test |
| Test only happy path | Does not prove wrong keys are rejected | Add unknown, mismatch, expired, wrong principal, and revoked tests |
| Trust file present yet app ignores it | False sense of control | Verify API, configuration, and actual behavior |

Self-check:

1. Why is a public key fetched via `ssh-keyscan` insufficient to authorize a production PAM session?
2. Why does storing user keys in a vault not replace host key verification?
3. When using ProxyJump, which server identities must the client trust?
4. When a PAM gateway initiates outbound SSH connections, which trust store determines target identity?
5. Why is `accept-new` not equivalent to a pre-approved host list?
6. If a host is rebuilt while preserving DNS, what evidence is needed before updating trust?
7. When a Host CA is compromised, why is rotating a single server's host key insufficient?
8. Why does deleting a key from one file not guarantee it is rejected by all clients?
9. How would you test to prove a new trust store still permits valid hosts and blocks spoofed hosts?

In a well-managed PAM system, server identity is an approved input before special privileges are exercised. Known hosts control ties that identity to actual client configurations, asset lifecycles, and evidence for every administrative session.

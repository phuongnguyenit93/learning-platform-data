# SSH certificate authority

## Objectives and use case

In a Privileged Access Management (PAM) system, an SSH certificate authority (SSH CA) is the signing party that binds a public key to an identity, an access scope, and a permitted validity period. Instead of copying each administrator's public key onto hundreds of hosts, operations teams distribute the CA's public key to the places that need to verify certificates.

This lesson belongs to the **SSH and keys** chapter and focuses on integrating an SSH CA into privilege inventory, least privilege, Just-in-Time (JIT) access, monitoring, and evidence retention workflows. After this lesson, learners will be able to:

- Distinguish user certificates, host certificates, and CA keys.
- Design principals to control accessible accounts and host groups.
- Execute a short-lived certificate issuance flow in a lab environment.
- Explain the roles of revocation, CA protection, time synchronization, and auditing.
- Identify limitations that SSH certificates do not automatically solve.

Running scenario: Alice needs to access `app01.prod.example.internal` to investigate an incident under ticket `INC-2041`. Access is granted for roughly 30 minutes, must go through a managed access path, and must not turn into standing root privileges. All domain names, IP addresses, and serial numbers in this lesson are illustrative data.

## 1. From distributed public keys to a managed trust point

In the traditional public key model, each target account typically maintains a list of permitted keys in `authorized_keys`. When someone transfers teams, loses a device, or ends a contract, the organization must find and remove their key from every relevant host. A single missed entry can preserve access for a very long time.

An SSH CA shifts most certificate issuance decisions into a centralized service. Target hosts still perform local checks and policy enforcement; they do not transfer all authorization responsibility to the CA.

| Component | Role | Material to protect or manage |
| --- | --- | --- |
| User's personal key | Proves the connecting party holds the corresponding private key | Private key, passphrase, or key storage device |
| User certificate | Carries signed information for user authentication | Principals, validity period, serial, key ID, restrictions |
| User CA | Signs user certificates according to authorization decisions | CA private key and signing authorization policy |
| Host certificate | Helps clients verify server identity | Hostname, validity period, and host public key |
| Host CA | Signs certificates for verified hosts | CA private key and host enrollment process |
| Target host policy | Decides which account a certificate may access | Trusted CA, principal mapping, OS permissions |

OpenSSH uses its own certificate format, distinct from X.509 used in TLS systems. User certificates and host certificates serve two different authentication directions. [OpenSSH certificates documentation](https://man.openbsd.org/ssh-keygen#CERTIFICATES).

Deploying a CA does not automatically remove legacy access paths. If raw public keys, passwords, or another authentication mechanism are still accepted, users may take those paths without requesting a new certificate. Therefore, a migration plan must inventory both primary access paths and exceptions.

## 2. Public certificates do not replace private keys

An SSH certificate contains a certified public key along with data signed by the CA. The client must still prove possession of the corresponding private key during authentication. Obtaining only the `-cert.pub` file is not enough to log in.

Three types of private keys must be distinguished:

1. **User private key:** resides on the user's device or in a managed key storage medium.
2. **Host private key:** resides on the server, used to prove the server holds the certified key.
3. **CA private key:** used solely for signing operations; never distributed to user workstations or ordinary servers.

The third point is a critical privilege boundary. Compromise of a user key affects the privileges that key can exercise. Compromise of a CA key can allow whoever holds it to mint new certificates across the entire scope trusting that CA.

A certificate is not a secret equivalent to a private key, yet it still contains sensitive organizational metadata: user names, roles, tickets, or hostnames. Record only necessary information and avoid placing tokens, passwords, incident details, or unnecessary personal data into the key ID.

## 3. User CA and Host CA solve two different questions

### 3.1. User CA: who is permitted to access?

The server holds the User CA's public key. When Alice presents a certificate, the server verifies the certificate and checks the target account's policy.

Example access decisions that must be answered:

- Is the signing CA in the set trusted by the server?
- Is the certificate of the correct user type and currently valid?
- Does the public key in the certificate match proof of holding the private key?
- Is the principal accepted for the target account?
- Has the certificate or key been revoked?
- Do connection source conditions and server configuration allow access?

The list above describes conditions that must hold, not a guarantee of OpenSSH's internal evaluation order.

### 3.2. Host CA: which server are we connecting to?

The client holds the Host CA's public key and the trusted hostname scope. The server presents a host certificate corresponding to the private host key it holds.

If the client calls `app01.prod.example.internal`, the trust configuration and the names inside the certificate must match the name verified by the client. Signing a certificate for a host requires a process proving authority to register that name; simply taking a public key and signing whatever hostname the requester asks for is insufficient.

A Host CA is useful when hosts are frequently rebuilt: public host keys may change while clients continue trusting the CA distributed through a managed channel. This is only safe when the host signing workflow tightly controls name issuance.

### 3.3. Separating trust domains

A PAM design should consider separate CAs for:

- Users and hosts.
- Production and non-production environments.
- Humans and automated workloads when control requirements differ.
- Infrastructure domains with different impact levels or owners.

This is a blast-radius decision, not a requirement that every host needs its own CA. Too many CAs also increase the cost of distribution, rotation, and recovery.

Do not assume you can build a root/intermediate chain like TLS and simply push a root to every host. The OpenSSH certificate model typically verifies directly against configured trusted CA keys. The design must specify which signing keys are actually present in the verifier's trust store.

## 4. Principals are access constraints, not decorative labels

A principal is a name placed into the certificate by the CA. For a user certificate, a principal can be an individual identity or a role name mapped by server-side policy to a target account.

Examples:

| Principal | Meaning in illustrative design |
| --- | --- |
| `alice@example.internal` | Alice's individual identity |
| `prod-app-incident` | Incident response role on the production application host group |
| `stage-app-maintenance` | Maintenance role in staging |
| `backup-export` | Role dedicated to a restricted automated task |

A role name does not create OS-level restrictions by itself. If `prod-app-incident` maps to an account with `sudo ALL`, the certificate still leads to vast privileges. Least privilege must be enforced via accounts, groups, sudo policies, allowed commands, and access paths.

In a model using `TrustedUserCAKeys`, `AuthorizedPrincipalsFile` can define which principals are accepted for each account. Without such mapping mechanisms, defaults tie to the login account name; you should not guess mappings from the key ID. [Principal configuration in sshd_config](https://man.openbsd.org/sshd_config#AuthorizedPrincipalsFile).

### 4.1. Separating identity, role, and target account

Suppose:

~~~text
IdP identity: alice@example.internal
Approved role: prod-app-incident
Target Linux account: alice
Ticket: INC-2041
~~~

A certificate carrying the `prod-app-incident` principal may access the `alice` account if policy for that account accepts that principal. This also means anyone holding a certificate with that same principal could pass the principal check for that account unless additional constraints exist.

Therefore, a shared role principal must not be treated as sufficient to ensure only Alice can access the `alice` account. The design must make a clear choice:

- Use individual principals for individual accounts, while roles are governed by certificate issuance scope and target host policies.
- Use composite principals such as `alice:prod-app-incident` with exact mapping.
- Use a dynamic decision mechanism that checks identity, target account, and target resource together.

The lab in this lesson chooses a composite principal to clearly represent this relationship. Production may choose another approach, but must prove via negative testing that Bob holding the same role cannot log into Alice's account.

### 4.2. Key ID is not a default authorization field

The key ID serves traceability and can support revocation workflows. Setting the key ID to `root` does not grant the certificate root privileges; conversely, a key ID carrying Alice's name does not prevent a certificate from holding overly broad principals.

An illustrative convention:

~~~text
subject=alice;role=prod-app-incident;ticket=INC-2041;request=req-7842
~~~

The signing service must construct the key ID and principals from authenticated data. Never pass client-supplied claims verbatim into the signed content.

## 5. Certificate issuance flow in PAM

~~~mermaid
sequenceDiagram
    participant U as Alice and key device
    participant P as PAM portal
    participant D as IdP and policy engine
    participant C as User CA signing service
    participant H as Target host
    participant A as Evidence store
    U->>P: Access request, public key, ticket
    P->>D: Authenticate, MFA, check permissions and resource
    D-->>P: Allow with scope and validity period
    P->>C: Normalized signing request
    C-->>U: Short-lived user certificate
    C->>A: Serial, key ID, fingerprint, decision
    U->>H: Connect with private key and certificate
    H->>H: Verify CA, principal, and policy
    H->>A: Authentication result and session data
~~~

This is an illustrative architecture for the PAM module; specific messages depend on the implemented product.

Constraints required at the signing service boundary:

- Authenticate the requester and verify login session assurance level.
- Check current authorization rather than relying solely on past grants.
- Bind the public key to the request and verify proof of possession during enrollment.
- Map the requested resource to principals on an allowlist.
- Enforce maximum validity bounds on the server side.
- Assign a unique serial within the CA scope and log the CA fingerprint.
- Record the approver or automated policy that made the decision.
- Reject requests missing mandatory control metadata.

MFA at the certificate issuance portal proves an authentication step at issuance time. It does not mean every subsequent SSH connection prompts for MFA again. If fresh authentication per session is required, policies and infrastructure must be designed to satisfy that requirement.

## 6. Lab: issuing a short-lived user certificate

### 6.1. Role separation and prerequisites

Commands in this section are instructions for a Linux lab with OpenSSH, not commands to run on the machine storing this lesson.

Use three separate roles:

| Execution location | Data held there |
| --- | --- |
| Lab signing host | Private User CA and public key to sign |
| Alice's workstation | Alice's private key and issued certificate |
| Target host app01 | Public User CA and principal policy |

The Linux account `alice` on app01 must already be provisioned via account management workflows. Certificates do not create accounts automatically. This lab does not grant sudo; if sudo is needed for a task, a separate appropriately scoped policy must be added.

Check actual versions, supported features, and configuration on the operating system in use. The `sshd` binary path, service name, and log locations may vary across distributions.

### 6.2. Create a dedicated CA for the lab

On the signing host, in a new lab directory with no conflicting key names:

~~~bash
umask 077
ssh-keygen -t ed25519 -f ./user_ca_lab -C "pam-user-ca-lab"
ssh-keygen -lf ./user_ca_lab.pub
~~~

Enter a passphrase when prompted by the tool. The two generated files have different roles:

- `user_ca_lab` is the CA private key, kept only on the signing host.
- `user_ca_lab.pub` is the CA public key, which can be distributed to target hosts.

Create a separate production CA through the organization's key protection workflow. Never take lab keys into a real environment. Using a private key file in this example only illustrates the signing mechanism; operational systems require access controls on the signing service and appropriate key custody.

### 6.3. Alice creates an access key

On Alice's workstation, choose a new filename:

~~~bash
ssh-keygen -t ed25519 -f ~/.ssh/pam_alice_lab -C "alice-pam-lab"
ssh-keygen -lf ~/.ssh/pam_alice_lab.pub
~~~

Alice keeps `~/.ssh/pam_alice_lab` and sends **only the public key** `pam_alice_lab.pub` to an authenticated enrollment channel. In the lab, this public key is placed at `./requests/alice/pam_alice_lab.pub` on the signing host.

The enrollment channel must preserve the binding between Alice, the public key fingerprint, and the access request. If someone swaps the public key during enrollment, a certificate can be issued for a key not belonging to Alice even though all subsequent cryptographic checks succeed.

### 6.4. Sign with explicit principals and validity window

On the signing host:

~~~bash
ssh-keygen \
  -s ./user_ca_lab \
  -I 'subject=alice;role=prod-app-incident;ticket=INC-2041;request=req-7842' \
  -z 10001 \
  -n 'alice:prod-app-incident' \
  -V '-1m:+30m' \
  -O clear \
  -O permit-pty \
  -O source-address=192.0.2.25/32 \
  ./requests/alice/pam_alice_lab.pub

ssh-keygen -L -f ./requests/alice/pam_alice_lab-cert.pub
~~~

In the example, the certificate starts one minute before signing time and expires 30 minutes after signing time. The small backdated start margin is just a minor lab tolerance; real validity windows must be defined by policy and systems must synchronize clocks.

`192.0.2.25` represents the connection source actually observed by app01. If traversing a bastion or NAT, that address may differ from Alice's workstation IP. Do not copy the illustrative address verbatim and expect the connection to work.

The `-O` options in the example clear default extensions and then permit PTY; the source address restriction is applied separately. Because there is no force-command option, this certificate can still lead to a shell on the target account if the server permits it. Signing flags and certificate inspection are documented in [ssh-keygen](https://man.openbsd.org/ssh-keygen).

The output is `pam_alice_lab-cert.pub`. Transfer this certificate back to Alice's workstation via a managed channel. Never transfer the CA private key or Alice's private key across roles.

### 6.5. Configure trust on app01

Distribute `user_ca_lab.pub` to app01 using an authenticated configuration channel. Before installing, compare the fingerprint against the value retrieved from an independent management source.

For example, if the received file is at `/tmp/user_ca_lab.pub`:

~~~bash
ssh-keygen -lf /tmp/user_ca_lab.pub

sudo install -o root -g root -m 0644 \
  /tmp/user_ca_lab.pub /etc/ssh/pam_user_ca.pub

sudo install -d -o root -g root -m 0755 \
  /etc/ssh/auth_principals
~~~

Create `/etc/ssh/auth_principals/alice` using configuration management or an authorized editor. Its content contains the exact single principal:

~~~text
alice:prod-app-incident
~~~

This file and its containing directory must be owned by root and not writable by Alice. Allowing an account to add principals for itself breaks the boundary between the privilege consumer and the privilege granter.

In the lab target host's `sshd` configuration, place in an appropriate global scope:

~~~text
PubkeyAuthentication yes
TrustedUserCAKeys /etc/ssh/pam_user_ca.pub
AuthorizedPrincipalsFile /etc/ssh/auth_principals/%u
PermitRootLogin no
LogLevel VERBOSE
~~~

The lines above illustrate configuration points, not a complete `sshd_config` file. Check `Include` statements, existing values, and `Match` blocks to determine which configuration actually takes effect. For many options, appending a line at the end does not override an earlier value.

After configuring:

~~~bash
sudo /usr/sbin/sshd -t

sudo /usr/sbin/sshd -T \
  -C user=alice,host=alice-client.example.internal,addr=192.0.2.25
~~~

Only reload the service after tests succeed, using the OS service name. Keep a valid administrative session and a tested recovery path open while changing authentication settings.

This configuration does not disable all other authentication paths. When transitioning to a certificate-only model, evaluate `AuthorizedKeysFile`, `AuthorizedKeysCommand`, passwords, keyboard-interactive, other methods, and related exceptions. For example, `AuthorizedKeysFile none` only addresses one raw public key source; it does not prove the entire system has migrated to certificates.

### 6.6. Alice tests the connection

On Alice's machine, place the received certificate at `~/.ssh/pam_alice_lab-cert.pub` and inspect it:

~~~bash
ssh-keygen -L -f ~/.ssh/pam_alice_lab-cert.pub

ssh \
  -i ~/.ssh/pam_alice_lab \
  -o CertificateFile=~/.ssh/pam_alice_lab-cert.pub \
  -o IdentitiesOnly=yes \
  alice@app01.prod.example.internal
~~~

The client must still authenticate the host. In the lab, use a verified host key or deploy a Host CA as shown in the next section. Never disable server identity verification to resolve login errors.

After connecting, reconcile authentication logs on app01 with certificate issuance records. A single successful connection only proves that test passed; it does not prove out-of-policy access paths are blocked.

## 7. Adding a Host CA

### 7.1. Enroll the public host key

Create a separate CA key pair for hosts on the Host CA signing host. On app01, obtain the public key corresponding to the host key in use; never move the private host key off the machine just to request signing.

In the example, the public host key has been transferred to the signing host at `./requests/app01/ssh_host_ed25519_key.pub`. The issuance workflow must authenticate app01 and verify authority to use the hostname before signing.

~~~bash
ssh-keygen \
  -s ./host_ca_lab \
  -I 'host=app01.prod.example.internal;request=host-enroll-51' \
  -h \
  -z 20001 \
  -n app01.prod.example.internal \
  -V '-1m:+24h' \
  ./requests/app01/ssh_host_ed25519_key.pub
~~~

`host_ca_lab` is the separate CA key created and protected earlier. The 24-hour validity is purely illustrative; host renewal cycles must account for resilience during signing service interruptions.

Distribute the certificate back to app01 and configure the matching pair:

~~~text
HostKey /etc/ssh/ssh_host_ed25519_key
HostCertificate /etc/ssh/ssh_host_ed25519_key-cert.pub
~~~

Validate configuration and perform a controlled reload just as when configuring user certificates.

### 7.2. Distribute trust points to clients

On Alice's machine, a managed `known_hosts` file may contain a line such as:

~~~text
@cert-authority app01.prod.example.internal ssh-ed25519 <BASE64_PUBLIC_HOST_CA> host-ca-lab
~~~

Replace `<BASE64_PUBLIC_HOST_CA>` with the actual public key of the **Host CA**, not app01's public host key. The placeholder above is not a usable configuration line as written.

The `@cert-authority` marker denotes a CA trusted to verify host certificates within the declared hostname scope. [OpenSSH known_hosts format](https://man.openbsd.org/sshd#SSH_KNOWN_HOSTS_FILE_FORMAT).

You can manage a dedicated file and client configuration for the lab:

~~~text
Host app01.prod.example.internal
    StrictHostKeyChecking yes
    UserKnownHostsFile ~/.ssh/known_hosts_pam_lab
~~~

Understand both private trust files and system-wide trust files used by the client. If a valid raw host key is still trusted through another path, a successful connection does not necessarily prove the host certificate was used; check client diagnostics to confirm.

When connecting via aliases, IPs, or non-default ports, verify how the client determines the hostname and matches certificates. Do not fix name mismatches by disabling host checks. In large deployments, avoid widening trust patterns to all hostnames when only a small group of hosts is needed.

## 8. JIT does not mean automatic timely session termination

Short-lived certificates bound the window during which authentication can occur. They do not automatically ensure an already-open session is disconnected when the certificate expires.

Example:

~~~text
10:00  Certificate issued, expires at 10:30.
10:25  Alice successfully opens an SSH session.
10:30  Certificate expires.
10:40  The open session may still continue if no other controls exist.
~~~

If the business requirement is “operations permitted only until 10:30”, the system must add session lifecycle controls: gateway duration limits, centralized session management, or termination mechanisms appropriate for the environment.

Similarly, removing permissions in the IdP and stopping new certificate issuance does not necessarily invalidate valid certificates already issued. A JIT design must separately specify three points in time:

1. When new access requests can no longer be made.
2. When issued credentials are no longer accepted for new connections.
3. When existing sessions actually terminate.

The desired policy can be expressed as:

~~~text
valid_before = min(
    issuance_time + max_role_TTL,
    approval_end_time,
    shift_or_contract_end_time
)
~~~

This formula is a signing-service policy design example, not OpenSSH configuration syntax.

With multiplexed connections, an existing SSH connection must also be accounted for in the session model. To test expiration or revocation, open an independent connection rather than accidentally reusing a previously authenticated connection.

## 9. Revocation and incident response

### 9.1. Choose the right revocation target

| Event | Response direction to evaluate |
| --- | --- |
| A single certificate mis-issued | Revoke that certificate and fix the root cause of mis-issuance |
| User private key compromised | Revoke the key, address related certificates, and enroll a new key |
| Host private key compromised | Replace host key, reissue certificate, update client-side revocation |
| CA private key compromised | Remove CA from trust points or revoke CA per design, rotate keys, and investigate |
| User access terminated | Stop new issuance, handle still-valid credentials and active sessions |

Do not treat revoking one serial as equivalent to revoking every certificate issued for the same public key. Choose a scope matching the incident.

### 9.2. KRL illustration for user certificates

OpenSSH supports Key Revocation Lists (KRLs). The example below creates a new lab KRL containing the certificate to revoke on the revocation management host:

~~~bash
ssh-keygen -k \
  -f ./user-revoked-lab.krl \
  ./requests/alice/pam_alice_lab-cert.pub

ssh-keygen -Q \
  -f ./user-revoked-lab.krl \
  ./requests/alice/pam_alice_lab-cert.pub
~~~

Querying can return a non-zero exit code when a certificate is revoked or when an error occurs; inspect the specific output rather than lumping every non-zero code into “revoked successfully”. To append to an existing KRL, use update mode `-u` rather than recreating and losing prior entries. [Managing KRLs with ssh-keygen](https://man.openbsd.org/ssh-keygen#KEY_REVOCATION_LISTS).

Distribute the verified KRL to target hosts before referencing it in configuration:

~~~text
RevokedKeys /etc/ssh/user-revoked.krl
~~~

KRLs do not propagate to hosts automatically. The distribution pipeline must know the desired version, which hosts received it, which failed, and update latency. A host that has not synced for a long time may still accept credentials revoked elsewhere.

If the `RevokedKeys` file is unreadable, OpenSSH may reject public key authentication. Check file permissions and deployment methods before enabling this directive broadly. [RevokedKeys option](https://man.openbsd.org/sshd_config#RevokedKeys).

Revoking user certificates at `sshd` does not replace host certificate revocation mechanisms on clients. Each authentication direction has its own enforcement point.

### 9.3. Handling suspected CA compromise

An incident response workflow should be prepared in advance:

1. Block new signing requests and isolate affected components.
2. Identify the CA fingerprint, trust domain, and potentially affected time window.
3. Deploy trust store updates or revocation data to verifiers.
4. Reissue credentials using a clean CA for re-verified subjects.
5. Handle active sessions according to incident severity.
6. Reconcile signing logs against certificates observed in practice.
7. Retain evidence, restore service, and fix root cause.

If an attacker obtained the CA private key, simply stopping the legitimate signing service is insufficient: the stolen key can still be used to sign elsewhere. Response must alter trust points on the verifier side.

## 10. Protecting the signing service and rotating the CA

### 10.1. Separate operational duties from authorization duties

Accounts operating the signing machine should not automatically be able to grant themselves arbitrary principals. Separate these privileges:

- Modifying certificate issuance policies.
- Approving privileged requests.
- Calling the signing API within an assigned scope.
- Managing CA keys or key custody devices.
- Reading logs and evidence.
- Distributing CA public keys, principal policies, and KRLs.

Key custody mechanisms such as HSMs or hardware signing modules can reduce the chance of extracting the private key. However, if the application is compromised and retains permission to request arbitrary signatures, an attacker can abuse signing authority without extracting the key. Policy enforcement and API protection remain essential.

The organization must also have a controlled backup or key recovery plan. A CA backup capable of signing is a privileged asset, not a harmless copy.

### 10.2. Rotating keys with a bounded transition window

A typical CA rotation plan includes:

1. Create the new CA and verify its fingerprint through a governance workflow.
2. Distribute the new public key to the trust store of the right domain.
3. Confirm rollout coverage and test with new certificates.
4. Switch the signing service to the new CA.
5. Wait for old certificates to expire or revoke as required.
6. Remove the old CA and verify no unintended trust points remain.

An overlap period reduces disruption risk while temporarily maintaining two trust points. There must be an accountable owner and a deadline to remove the old CA. When the old CA is compromised, do not mechanically apply the transition schedule of a routine rotation.

## 11. Logs and audit evidence

Evidence must link authorization decisions to authentication events and session activities.

| Source | Data to record | Question answered |
| --- | --- | --- |
| PAM/IdP portal | Identity, authentication level, request ID | Who made the request? |
| Authorization engine | Role, resource, approver, policy version | Why was the request permitted? |
| Signing service | CA fingerprint, serial, key ID, public key fingerprint, principal, validity | Which credential was issued? |
| Target host/gateway | Host, target account, connection source, auth result, available cert fields | Where was the credential used? |
| Session management system | Session ID, start/end times, action records per policy | What did the session do and how long did it last? |
| Configuration pipeline | Trust store version, KRL, principal policy, rollout results | Which hosts received the block decision? |

Log formats and detail on target hosts vary by version, log level, and distribution. Do not assume setting `LogLevel VERBOSE` alone provides session recording or every field in the table. Run a real test connection and inspect what is actually logged.

In the evidence store, certificate identifiers should tie to **CA fingerprint and serial**, not serial alone. Key IDs may collide due to operational mistakes or conventions; request IDs must be controlled to support reconciliation.

Do not log private keys or passphrases. Terminal recordings and command logs can also contain sensitive data, so read permissions, retention periods, and evidence integrity must be managed.

## 12. Testing before broad rollout

A test plan must include both permitted and denied cases. The tests below are practical lab requirements, not already-executed results.

| Case | Expected outcome |
| --- | --- |
| Alice, valid CA, valid principal, valid time, valid source | New connection accepted |
| Certificate signed by untrusted CA | Rejected |
| Principal differing from accepted principal | Rejected |
| Bob with similar role but different individual principal | Cannot access Alice's account |
| Expired or not-yet-valid certificate | New connection rejected |
| Connection source not matching source-address constraint | Rejected |
| Certificate/key present in distributed KRL | New connection rejected |
| Alice requests certificate for out-of-scope resource | Signing service rejects before signing |
| Client connects to uncertified hostname | Host authentication fails with that certificate |
| Certificate expires while session is already open | Observe and confirm separate session limit mechanism |
| Legacy raw key path still exists | Detected for remediation per migration plan |
| A host has not received the new KRL version | System detects drift and alerts |

For negative tests, ensure the client does not silently fall back to another authentication method and make it look as though the certificate remained valid. For expiration and revocation tests, open a fresh independent SSH connection.

### Ordered troubleshooting

When encountering `Permission denied (publickey)`, check in order:

1. Is the client presenting the right certificate together with its matching private key?
2. Is the wrong identity in the agent or a reused connection being used?
3. Does the CA fingerprint on the target host match the signing CA?
4. Are certificate type, validity period, and host clocks valid?
5. Does the principal match the target account and effective policy?
6. Does source-address match the source observed by the server?
7. Are KRLs or account restrictions blocking login?
8. Does `sshd`'s effective configuration differ from expectations due to Include/Match?

Use `ssh -vvv` for a single diagnostic attempt alongside server logs to gather evidence. Diagnostic output can contain hostnames, accounts, and metadata, so handle it appropriately before sharing.

## 13. Misconceptions that lead to overly broad access

### “With certificates, we no longer need to manage authorized_keys”

Certificates are only one authentication path. Old keys still trusted can bypass the certificate request step. Migration plans must include deadlines and evidence of removal or approved exceptions.

### “The principal says read-only, so the account can only read”

A principal name is an identifier string for matching. Achieving read-only requires actual controls on the account, filesystem, commands, sudo, or application. A shell with sufficient privileges can still do far more than the principal name suggests.

### “Disabling forwarding blocks all data tunneling paths”

SSH forwarding restrictions reduce protocol-provided capabilities, yet someone with a shell and network tools can still build other forwarding channels. Evaluate command execution privileges and network policies, not just certificate extensions.

### “A 15-minute certificate means privileges only exist for 15 minutes”

Open sessions, background processes, or persistent OS-level changes must be handled separately. Distinguish credential lifetime from session lifetime.

### “The CA stopped issuing new certificates, so all access is blocked”

Unexpired certificates can still be verified on target hosts without calling back to the signing service. Revocation mechanisms, policy updates, or session termination are needed depending on requirements.

### “Signing any host is fine because clients trust the CA”

The fact that clients trust the CA is precisely what makes host naming mistakes dangerous. Host enrollment workflows and trust domain segmentation are mandatory parts of the design.

## 14. Applied exercise

Design an authorization flow for Alice to investigate `app01.prod.example.internal` for 30 minutes under ticket `INC-2041`. Do not grant direct root privileges, and ensure traceability back to the requester.

Exercise deliverables include:

1. A diagram showing where user private keys, User CA, Host CA, and distributed public keys reside.
2. Principal rules proving Bob cannot use Bob's certificate to access Alice's account.
3. Policy defining TTL, re-issuance conditions, and behavior when the PAM portal is down.
4. Sample certificate issuance record containing CA fingerprint, serial, request ID, and principal.
5. Revocation playbook if Alice's workstation is lost.
6. Session termination playbook when approval expires.
7. Evidence of at least one passing test and three denied tests.

A good answer must describe both granting access and ending access. Presenting only certificate signing commands without defining who may sign, who trusts the CA, how principals map, and how revocation is verified leaves the PAM design incomplete.

## 15. Key takeaways

An SSH CA helps manage trust and short-lived credential issuance at scale. Its value in PAM emerges when signing decisions bind to authenticated identities, task scope, target resources, and approval evidence.

User certificates authenticate users; host certificates authenticate servers. CA private keys are privileged assets with wide blast radius. Principals and validity windows must be controlled at the signing service and enforced alongside target host policies.

A complete system must also manage legacy access paths, post-login privilege limits, revocation distribution, session lifecycles, and audit trails. A valid certificate is one prerequisite for access, not proof that all subsequent activity stayed within authorized privileges.

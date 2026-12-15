# SSH certificate

## 1. Why are SSH certificates useful for privileged access management?

Suppose an operations team has 40 engineers and 300 Linux hosts. If every host stores each person's public key in `authorized_keys`, adding staff, changing duties, or revoking access becomes a problem of distributing thousands of trust relationships. A single key forgotten on a lightly managed host can still open a path into the system after its owner has left the team.

SSH certificates change how that relationship is expressed: target hosts trust a certificate authority, while users receive time-bound certificates for their own public keys. In a privileged access management (PAM) system, the certificate issuance service can sit behind SSO, MFA, approvals, and Just-in-Time (JIT) access policies.

For example, Linh needs to troubleshoot an issue on the production application host group. After approval, Linh receives a certificate valid for roughly 15 minutes carrying only the `prod-linux-ops` principal. Hosts in other groups do not accept that principal. Linh logs in using a personal account; permission to run administrative commands continues to be controlled by `sudo` or target-host authorization mechanisms.

The goal of this lesson is to design an SSH certificate issuance, usage, and revocation workflow, while recognizing what certificates do not do on their own: create Linux accounts, approve requests, limit session duration, record sessions, or control every post-login command.

In this chapter, PAM refers to the field of **Privileged Access Management**. Linux also has **Pluggable Authentication Modules**, also abbreviated as PAM; that is the operating system's framework for integrating authentication, account checks, and session management. The two concepts are related during implementation, but they are not synonymous.

## 2. Components to distinguish

### 2.1. User key vs. certificate for that key

Linh's key pair consists of a private key and a public key. The private key stays on Linh's device and is used to prove key ownership during connection. The certificate issuance service only needs the public key to sign; there is no normal reason to ask Linh to send the private key.

The certificate contains the public key along with attributes signed by the CA. Having a certificate without the corresponding private key is insufficient to log in. Conversely, having the private key without a valid certificate is also insufficient if the target host only accepts the certificate flow.

A certificate should not be treated as a secret password to be hidden at all costs. However, its contents can reveal principals, request identifiers, and environment structure. Control sharing and logging appropriately; never write private keys into tickets, repositories, or logs.

### 2.2. SSH CA

A CA, or Certification Authority, holds a key pair used to sign and verify certificates. The CA private key has the power to issue identities trusted by an entire fleet of machines; its level of protection must be far higher than a single user's key.

The CA public key is distributed to the verifying party. For user certificates, the verifier is the SSH server. For host certificates, the verifier is the SSH client. Initial installation of the CA public key must go through a trusted configuration management channel with fingerprint verification and explicit change authorization.

OpenSSH uses its own certificate format, not X.509. You cannot take an ordinary HTTPS certificate and place it into SSH configuration as an equivalent certificate. User certificate structure, host certificate structure, and signing parameters are documented in [the official `ssh-keygen` manual](https://man.openbsd.org/ssh-keygen).

### 2.3. User certificates vs. host certificates

| Component | User certificate | Host certificate |
|---|---|---|
| Question answered | Who is requesting to log in? | Is the client connecting to the right server? |
| Signed public key | User or workload key | SSH server host key |
| Party trusting the CA | SSH server | SSH client |
| Typical principal | Mapped username or role | DNS name of the target host |
| Related configuration | `TrustedUserCAKeys`, `AuthorizedPrincipalsFile` | `HostCertificate`, `@cert-authority` lines in known hosts |

Use separate CAs for users and hosts, and consider separating production from non-production environments. This separation clarifies accountability and limits blast radius if a signing service is compromised. This is an architectural choice; actual trust separation must be implemented, rather than merely naming two CAs differently while sharing a private key.

## 3. What information should a certificate carry?

When inspecting a certificate, check both identity contents and usage restrictions.

| Attribute | Operational meaning | Governance decision |
|---|---|---|
| Certified public key | Binds the certificate to the session key | Which device or workload owns the key? |
| Signing CA | Issuing source | Which environments is this CA authorized to sign for? |
| Certificate type | User or host | Does it match the intended purpose? |
| Key ID | Identifier string set by issuer | Can it trace back to the person, request, and issuance? |
| Serial | Certificate identifier within CA scope | Does it avoid collisions and support selective revocation? |
| Principals | Identities or roles asserted by the certificate | Are they accurate and narrow enough? |
| Valid after / valid before | Authentication acceptance window | Does it fit task duration and clock skew? |
| Critical options | Mandatory conditions upon use | Are source addresses or commands restricted? |
| Extensions | Permitted session capabilities | Are PTY, forwarding, or user rc execution needed? |

Key ID and a public key's comment are two different things. Key ID resides inside the data signed by the CA; a key file's comment typically only aids operators. Even so, Key ID alone does not prove someone passed MFA: its trustworthiness depends on the issuance workflow and protected logs.

Example internal convention:

```text
Key ID: employee-1842:req-7f91:prod-ops
Serial: 1042
Principal: prod-linux-ops
Target scope in request: app-prod group
```

Do not stuff SSO tokens, passwords, sensitive incident details, or unnecessary personal data into the Key ID. Use reference IDs to look up details in an access-controlled evidence store.

## 4. JIT flow from request to Linux host

```mermaid
sequenceDiagram
    participant U as Engineer
    participant P as PAM Gateway / Broker
    participant I as IdP / MFA
    participant C as SSH CA Signing Service
    participant H as Linux Host
    participant A as Evidence Store
    U->>P: Request host group, role, duration + public key
    P->>I: Authenticate identity and require MFA
    I-->>P: Authentication result
    P->>P: Check entitlement, device, ticket, approval
    P->>C: Request signature with approved principal and TTL
    C-->>U: User certificate
    P->>A: Record issuance event, serial, Key ID, fingerprint
    U->>H: Certificate + proof of private key possession
    H->>H: Check trust, validity, principal, restrictions, and revocation
    H-->>U: Open session under permitted Linux account
    H->>A: Send authentication and activity logs per policy
```

Target hosts typically verify signatures and conditions using data already present on the host. They do not necessarily query the broker or IdP on every login. Consequently, a still-valid certificate can continue working if the issuance service pauses briefly; conversely, privilege changes in the IdP do not automatically propagate instantaneously to every machine.

For this flow to be trustworthy, the broker itself must determine principals and lifetimes based on policy. An API that accepts arbitrary `principal=root` or TTL from the client and signs it verbatim turns the CA into a privilege escalation tool.

Each issuance request should bind at least the authenticated identity, public key fingerprint, host group, role, duration, approval outcome, and policy version. Upon re-issuance, the system must re-evaluate privileges against operational requirements rather than endlessly extending from an old token.

## 5. Principals are not a target host allowlist

This is the most commonly misdesigned boundary. In a user certificate, a principal is a name matched by the target host when deciding whether to permit login. It is not inherently a constraint binding access to a specific hostname.

Suppose both `app01` and `db01` trust the same user CA and both allow the principal `prod-admin`. A certificate carrying that principal can be used on both machines if remaining conditions pass. The fact that a ticket mentions only `app01` does not make `db01` know and reject it.

To make scope genuinely match requirements:

1. Define meaningful, narrow principals, such as `prod-app-ops` and `prod-db-readonly`.
2. Configure only hosts in the proper group to accept the corresponding principal.
3. Separate CAs or trust domains when stronger boundaries between environments are needed.
4. Combine brokers, bastions, networking, and dynamic authorization checks when per-resource control is required.
5. Test out-of-scope access, not only permitted hosts.

When using `TrustedUserCAKeys` without a separate principal source configured, the login account name must appear in the principals list. When using `AuthorizedPrincipalsFile`, a principal in the certificate must match an entry allowed for the target account. This mechanism does not automatically create Linux accounts. Mapping rules and applicability are documented in [the `sshd_config` manual](https://man.openbsd.org/sshd_config).

One role principal can serve multiple people if each logs in to a personal account and has distinct issuance evidence. If everyone logs in to a shared `ops` account, accountability depends more heavily on correlating serial, Key ID, broker, and session logs. For sensitive hosts, prefer personal accounts or a controlled, explicitly audited identity-mapping mechanism.

## 6. Lab exercise: issuing a user certificate

The following commands illustrate operations on separate host roles. They are not an end-to-end production script. Algorithms, paths, services, and cryptographic policies must match your environment's OpenSSH version. Use test accounts and machines; prepare a backup administrative channel before altering SSH authentication.

### 6.1. On Linh's device: generate a key

```bash
ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519_pam -C 'linh-device-lab'
```

Set a passphrase when prompted. Do not overwrite an existing key path without handling preservation of the old key. Ed25519 is an illustrative choice; environments with different compatibility or cryptographic requirements must select an approved key type.

The two files serve distinct roles:

```text
~/.ssh/id_ed25519_pam       private key, kept on device
~/.ssh/id_ed25519_pam.pub   public key, sent to broker for signing
```

Verify the public key fingerprint before binding it to a request:

```bash
ssh-keygen -lf ~/.ssh/id_ed25519_pam.pub
```

Broker user verification and device private key protection are two separate layers. A compromised endpoint can still use the key during its allowed window; short TTLs do not replace endpoint management, passphrases, or hardware-backed keys.

### 6.2. On the lab signing host: create a dedicated CA for the exercise

```bash
ssh-keygen -t ed25519 -f ./lab_user_ca -C 'lab-user-ca'
```

Set a passphrase on the CA private key. Only the public key `lab_user_ca.pub` is distributed to target Linux hosts. The private key `lab_user_ca` remains in the signing zone.

In production, avoid handing the CA private key to individual approvers or individual target hosts. The signing service needs least privilege, restricted APIs, separation between policy managers and key managers, and independent issuance logging. If using an HSM or hardware token, verify actual support in the signing service, libraries, and algorithms; never treat naming a directory `secure` as a key protection measure.

### 6.3. Sign the approved public key

Suppose Linh's received public key is stored on the lab signing host at `./requests/linh_pam.pub`. The CA issues a certificate for the `prod-linux-ops` principal:

```bash
ssh-keygen -s ./lab_user_ca \
  -I 'employee-1842:req-7f91:prod-ops' \
  -z 1042 \
  -n prod-linux-ops \
  -V -1m:+15m \
  -O clear \
  -O permit-pty \
  -O source-address=10.20.0.0/24 \
  ./requests/linh_pam.pub
```

The certificate is generated at `./requests/linh_pam-cert.pub`. Transfer this file back to Linh's device via a controlled channel and save it as `~/.ssh/id_ed25519_pam-cert.pub`.

In the example, `-I` sets the Key ID, `-z` sets the serial, `-n` sets the principal, and `-V` sets the validity window. The start time is shifted back one minute to illustrate clock skew tolerance; thus the total window is roughly 16 minutes, not exactly 15 minutes. `clear` followed by `permit-pty` re-enables PTY without granting default forwarding capabilities. `source-address` must match the connection source actually seen by the target host, including when traversing NAT or a bastion. Option syntax is covered in [OpenSSH's certificate signing guide](https://man.openbsd.org/ssh-keygen#CERTIFICATES).

The principal, serial, and Key ID values here are for lab illustration only. Production issuance services must generate controlled serials and never blindly trust client-supplied values.

### 6.4. Inspect the certificate before using it

```bash
ssh-keygen -L -f ~/.ssh/id_ed25519_pam-cert.pub
```

Reconcile against the approved request:

- Is it a user certificate signed by the expected CA fingerprint?
- Does the public key correspond to the device's request?
- Do Key ID, serial, principal, and validity window match?
- Are the source address restrictions and extension set as expected?

Reading certificate contents checks only structure and displayed fields. That output does not prove the target host trusts the CA, permits that principal for the target account, or has not revoked the certificate. Those conditions require verification on the verifier side.

## 7. Configuring the target Linux host

### 7.1. Prepare trust and principal mapping

Assume the Linux account `linh` already exists via the organization's account provisioning workflow. Configuration management deploys two root-managed files:

```text
/etc/ssh/pam_user_ca.pub
    Contents of lab_user_ca public key, fingerprint verified

/etc/ssh/auth_principals/linh
    prod-linux-ops
```

Inside `linh`, the actual content is solely the principal line, excluding the descriptive header or indentation shown above. Neither the files nor their parent directories may be writable by regular users. If Linh can add principals to her own mapping, the boundary between approval and privilege usage is broken.

Sample SSH server configuration snippet for the lab:

```text
PubkeyAuthentication yes
TrustedUserCAKeys /etc/ssh/pam_user_ca.pub
AuthorizedPrincipalsFile /etc/ssh/auth_principals/%u
PermitRootLogin no
AllowAgentForwarding no
AllowTcpForwarding no
AllowStreamLocalForwarding no
X11Forwarding no
LogLevel VERBOSE
```

`%u` expands to the login username on the target host. For `linh@app01`, the server checks `linh`'s mapping; files for other accounts do not apply to Linh.

The snippet adds one authentication method; it does not eliminate old ones. If `authorized_keys`, passwords, or another public key lookup command remain accepted, users can take those paths without a certificate. Inventory the main config, `Include` files, `Match` blocks, and dynamic key sources before declaring JIT enforced.

### 7.2. Moving to certificate-only after testing

Within a lab scoped exclusively to certificates, consider adding:

```text
AuthorizedKeysFile none
AuthorizedKeysCommand none
PasswordAuthentication no
KbdInteractiveAuthentication no
AuthenticationMethods publickey
```

This is an example policy, not a universal default for every organization. If MFA is enforced directly on the SSH server via keyboard-interactive, disabling it contradicts that design. In this lesson's flow, MFA is verified during certificate issuance; an SSH server accepting a certificate does not automatically re-prompt for MFA per session.

On Linux, `UsePAM` configuration must match the distribution's account and session policies. Public-key authentication can pair with PAM account/session steps; do not disable all of PAM simply because you moved to certificates. Also check any additional enabled authentication mechanisms to ensure effective configuration matches design.

Never close existing administrative access before confirming a new connection succeeds. Cutover procedures should keep an active control session and backup console channel, then narrow legacy paths according to plan.

### 7.3. Validate configuration before reloading

```bash
sudo /usr/sbin/sshd -t
sudo /usr/sbin/sshd -T -C user=linh,host=client.lab.internal,addr=10.20.0.25
```

The first command validates configuration syntax; the second inspects effective configuration for a sample connection context. Binary paths may vary by distribution. The `host` field in test context is the client side used for condition evaluation, not a way to bind certificates to the server's hostname.

Reload only after validation passes. The service may be named `sshd` or `ssh`; use your system's actual name. Files in `sshd_config.d` take effect only if included by the main config. Never infer effect merely because a file exists.

## 8. Connecting with a certificate

On Linh's device, configure a dedicated client entry for the lab host:

```text
Host app01-pam-lab
    HostName app01.prod.example.internal
    User linh
    IdentityFile ~/.ssh/id_ed25519_pam
    CertificateFile ~/.ssh/id_ed25519_pam-cert.pub
    IdentitiesOnly yes
    ForwardAgent no
    StrictHostKeyChecking yes
    ControlMaster no
    ControlPath none
```

Connect:

```bash
ssh app01-pam-lab
```

`IdentityFile` points to the private key; `CertificateFile` points to the matching certificate. `IdentitiesOnly` restricts the identities the client offers to those configured, especially when an agent holds multiple keys. Client option details are listed in [the `ssh_config` manual](https://man.openbsd.org/ssh_config).

Before connecting with `StrictHostKeyChecking yes`, the client must hold valid host trust via pre-distributed host keys or a host CA. Never fix host verification errors by disabling checks; a user certificate does not prove the target server's identity.

`ControlMaster no` and `ControlPath none` are used here so test cases open fresh authentication connections. With connection multiplexing, a new SSH command may open another channel over a previously authenticated connection. When testing expiration or revocation, accidentally reusing a connection makes results hard to interpret.

The example certificate grants only PTY, not agent or port forwarding. That does not turn a shell into a sandbox. The user can still perform actions allowed by the Linux account, network, and programs on the host. To allow only a single task, design a command wrapper or dedicated execution mechanism and inspect escape paths in that task itself.

## 9. SSH certificates and post-login administrative privileges

A successful SSH authentication places Linh only into the permitted Linux account context. It does not grant root or `sudo` rights, nor does it automatically restrict rights already held by that account.

Suppose the operational requirement is checking status and restarting an application service. The design must separate decisions:

| Decision | Where enforced in the sample model |
|---|---|
| Is Linh still a member of operations? | IdP and broker at issuance time |
| Does the request have an approved ticket and duration? | PAM gateway and policy engine |
| Can this key access the application host group? | CA issues principal, target host checks mapping |
| Which Linux account does Linh log in as? | Linux account and SSH server configuration |
| Which administrative actions can Linh perform? | `sudo`, wrappers, file permissions, and host services |
| Who did what during the session? | Authentication logs, execution logs, and session recording |
| When the request ends, is the session closed? | Broker or session lifecycle control tooling |

In particular, if the `linh` account still belongs to a group with unrestricted `sudo`, a narrowly scoped certificate does not turn that privilege into least privilege. Both host-level entitlements and access to other accounts must be managed.

Never grant a `root` principal as a shortcut around fixing policy. Direct root login undermines separating personal identity from privilege elevation; if break-glass is needed, use a dedicated workflow with controls, alerts, and evidence.

## 10. Expiration and revocation are two distinct mechanisms

### 10.1. Expiration limits new authentications

An expired certificate will no longer be accepted for new authentications if the verifying host has an accurate clock. However, an already authenticated session generally does not terminate simply because the certificate just passed `valid before`.

Example:

```text
10:00  Certificate issued, expires at 10:15
10:14  Linh logs in and opens a shell
10:16  A new authentication attempt with the certificate is denied
10:16  The shell opened at 10:14 may still remain active
```

If policy requires access to end at 10:15, add session and process management mechanisms. Do not treat idle timeout as proof of an absolute duration limit: an active user may never hit an idle timeout. Also account for connection multiplexing, background tasks, and already spawned elevated sessions.

### 10.2. Revocation before expiration

When a device is lost, halting new certificate issuance blocks only future grants. Already issued certificates may still work during their validity window. Remediation should combine actions per incident:

- Revoke the specific certificate or exposed key.
- Update mappings or access permissions on affected host groups.
- Close active sessions using verified orchestration tooling.
- Address the endpoint, IdP tokens, and root cause of mis-issuance.

Choose revocation scope matching the incident. Revoking one certificate's serial differs from revoking a user key; revoking an entire CA has a vastly wider blast radius. Never revoke one certificate and assume all other certificates belonging to the same person are blocked.

### 10.3. Illustrating a KRL for one serial

OpenSSH provides a Key Revocation List (KRL). In a lab example, on the revocation management host, `revoke-spec.txt` contains:

```text
serial: 1042
```

Generate a KRL bound to the CA public key that issued the certificate:

```bash
ssh-keygen -k -f ./revoked_keys.next.krl \
  -s ./lab_user_ca.pub ./revoke-spec.txt

ssh-keygen -Q -f ./revoked_keys.next.krl ./requests/linh_pam-cert.pub
```

This example creates a new KRL in the lab. In systems with an existing revocation list, preserve prior entries when building the next version. Never overwrite a fleet-wide list with a KRL containing only the latest incident.

Distribute the validated list to target hosts and configure:

```text
RevokedKeys /etc/ssh/revoked_keys.krl
```

Replace the file atomically, verify ownership and read permissions, and test with both the revoked certificate and another valid certificate. An unreadable revocation file can cause public-key authentication to fail much more broadly than expected; this behavior is noted in [the `RevokedKeys` documentation](https://man.openbsd.org/sshd_config#RevokedKeys).

KRL is not OCSP and does not synchronize automatically over the network. Time until revocation takes effect across the fleet depends on distribution speed, disconnected hosts, and existing access paths. Tracking the actual KRL version on each host is an operational requirement, not merely recording that the KRL generation command succeeded.

## 11. Host certificates: authenticating servers in the reverse direction

User certificates do not replace server verification. A complete deployment can use host certificates so clients trust servers via a managed host CA.

On the host CA signing service, an illustrative example is:

```bash
ssh-keygen -s ./lab_host_ca \
  -I 'host-app01:req-host-205' \
  -h \
  -z 205 \
  -n app01.prod.example.internal \
  -V -1m:+24h \
  ./hostkeys/app01_ed25519.pub
```

`lab_host_ca` here is a separate CA; the input public key must be bound to the right machine through an enrollment workflow. Never sign an arbitrary public key simply because the sender claims hostname `app01`.

The target host retains its matching private host key and configures the certificate path:

```text
HostKey /etc/ssh/ssh_host_ed25519_key
HostCertificate /etc/ssh/ssh_host_ed25519_key-cert.pub
```

The client receives a trust line in known hosts with illustrative structure:

```text
@cert-authority *.prod.example.internal <VERIFIED_HOST_CA_PUBLIC_KEY>
```

The bracketed placeholder must be replaced with the full real public key, including key type and key data; never copy the placeholder literally into config.

Name patterns in known hosts and principals in the host certificate must both match the name the client uses for verification. Connections via IP, aliases, or `HostKeyAlias` require separate design and testing. A CA trusted for an overly broad domain pattern widens blast radius if it mis-signs or is compromised.

## 12. Protecting the CA and issuance service

Centralized CAs simplify trust management, yet also centralize the power to issue access. Analyze at least three distinct scenarios:

| Incident | Consequences to examine | Primary action |
|---|---|---|
| One engineer's device key is compromised | Still-valid certificates and related sessions | Halt issuance, revoke within scope, close sessions, and remediate device |
| Broker applies wrong policy | Multiple certificates validly signed with wrong privileges | Halt faulty issuance path, identify serial set, fix policy, and handle sessions |
| CA private key compromised | Attacker can self-sign certificates outside official issuance logs | Establish new trust, remove old CA from affected scope, and investigate all usage paths |

When a CA is compromised, checking only the signing service logs is insufficient: forged certificates could be signed elsewhere. Reconcile target-host authentication logs, used identities, and the suspected start time.

Planned CA rotation typically distributes the new CA public key first, switches issuance to the new CA, verifies adoption rates, and removes the old CA after an approved transition window. Never apply a long overlap window by default during key compromise; prioritize cutting compromised trust per incident response plans.

CA backups, recovery access, and break-glass paths must also be audited. If every administrator keeps a copy of the CA on their laptop as a backup, the centralized design has lost its critical protection boundary.

## 13. Logs and evidence that must correlate

A log stating "certificate issued" does not prove the user logged in, and a log stating "login succeeded" does not prove every command in the session was recorded. Evidence must link stages of the same request.

| Stage | Data to collect |
|---|---|
| Request | Request ID, stable identity, justification, host group, role, duration |
| Approval | Approving person or policy, MFA result, device context, policy version |
| Issuance | CA fingerprint, serial, Key ID, public key fingerprint, principals, validity, options |
| Authentication | Target host, Linux account, source IP, timestamp, result, and certificate details logged |
| Execution | `sudo` events, service logs, audit trails, or session recordings per policy |
| Termination / revocation | Session closure timestamp, revocation reason, KRL version, and distribution coverage |

`LogLevel VERBOSE` is an observability setting used in examples; exact fields and log locations depend on version, distribution, and collection stack. Inspect real logs in the lab before designing correlation rules. Never assume sshd logs full interactive commands by default.

The evidence store must control edit/delete rights and synchronize clocks. Use serial together with CA fingerprint to distinguish certificates; never treat serial alone as a global identifier. If changing CAs resets counters, two certificates may share the same serial across two different CA scopes.

## 14. Acceptance testing and denial scenarios

Every authentication test should use a fresh connection without multiplexing, while saving client and server logs appropriately. Passing does not mean merely seeing a shell prompt, but knowing which method was accepted.

| Test case | Expectation | What to rule out |
|---|---|---|
| Valid CA, valid principal, valid time, valid source | Logs into granted account | Silently falling back to static key or password |
| Certificate signed by untrusted CA | Denied | Adding an unknown CA to make tests pass |
| Principal not in account's mapping | Denied | Using an overly broad shared mapping |
| Not-yet-valid or expired certificate | New authentication denied | Clock skew or reusing an old connection |
| Valid certificate without matching private key | Denied | Agent inadvertently supplying another valid key |
| Source outside permitted CIDR | Denied | Confusing device IP with server-observed IP |
| Serial placed into KRL on target host | New authentication denied | Undistributed KRL or wrong CA selected |
| Raw public key only, no certificate | Denied in certificate-only scope | `authorized_keys` or lookup command still open |
| Certificate revoked while old session remains open | Behavior logged accurately, handled via session control | Confusing auth revocation with session closure |
| Attempt agent or port forwarding when ungranted | Request blocked | Confusing shell access with permitted forwarding |

For each denial, verify the exact cause. For example, if a certificate expired yet the firewall also blocked the connection, that does not prove expiration enforcement works.

Post-login administrative privilege tests must also be independent: test both approved and out-of-scope tasks under the same account. A valid certificate does not waive checking `sudo`, file permissions, or internal service access rights.

## 15. Layered troubleshooting

### 15.1. Client does not present the expected certificate

Inspect the certificate file and effective client configuration:

```bash
ssh-keygen -L -f ~/.ssh/id_ed25519_pam-cert.pub
ssh -G app01-pam-lab
ssh -vvv app01-pam-lab
```

Check which `IdentityFile`, `CertificateFile`, user, and hostname the client chooses. If the agent holds many keys, configure the test identity explicitly. Debug output can contain hostnames, usernames, paths, and certificate metadata; share only necessary portions after sanitizing sensitive information.

### 15.2. Server does not accept the certificate

Follow a strict sequence to avoid editing the wrong trust settings:

1. Confirm the client reached the right host, port, and account.
2. Match the signing CA fingerprint against trust deployed on that host.
3. Check certificate type, validity window, and verifier clock.
4. Match principals against actual mappings for the target account.
5. Check source restrictions, critical options, algorithm policy, and KRL.
6. Check the Linux account, shell, file permissions, PAM account policy, and other access limits.
7. Read effective server config and logs instead of editing whichever config file is assumed to be active.

Never "fix" issues by adding `root`, removing source restrictions, or granting all principals to all accounts. Each such change hides root causes and creates unintended privileges.

### 15.3. SSH succeeds but administrative task fails

This may be correct least-privilege behavior. Inspect task execution rights, account, groups, `sudo` policy, resource permissions, and application requirements. Never issue a broader certificate before identifying which authorization decision actually denied the operation.

### 15.4. New certificate works even though user was just locked in IdP

Verify whether it is a fresh authentication connection or a channel over an old connection. Then check whether the certificate was issued before or after the lock timestamp, whether the broker used a still-valid SSO session, and which revocation measures the target host received.

Target hosts verifying offline do not automatically learn new IdP state. Resolve via issuance/renewal policies and revocation mechanisms, not merely clicking lock user again.

## 16. Applied exercise

An enterprise gives an SRE team access to 50 Linux production hosts. Everyone has a personal account. Operational requirements demand ticket-based access, maximum duration of 20 minutes, access restricted to approved host groups, and traceability of privilege elevation actions.

Design and test in a lab:

1. Create two host groups `app-prod` and `db-prod`; define distinct principals per group.
2. Design issuance requests containing public key fingerprint, identity, ticket, and approval.
3. Specify TTL, clock skew tolerance, and rejection of out-of-bounds requests.
4. Configure mappings so `app-prod` certificates cannot log in to `db-prod`.
5. Test certificate-only enforcement by trying raw public keys and legacy methods.
6. Revoke one serial; measure time to take effect on each target host.
7. Open a session before certificate expiration; observe behavior and propose mechanisms enforcing the 20-minute session limit.
8. Link ticket, issuance event, authentication, and an elevation action into one evidence chain.

A compliant design must answer three operational questions: when the broker stops issuing, who can still enter; when someone's privileges are revoked, how long does it take to block new authentications; and when that person already holds a shell, which component is responsible for closing the session.

## 17. Key takeaways

- SSH certificates centralize issuance of time-bound identities, reducing reliance on widely scattered static public keys.
- Effective access is the intersection of CA trust, principal mapping, validity, certificate constraints, host configuration, and account state.
- User certificate principals do not restrict hostnames by themselves; resource scope must be enforced by trust and authorization design.
- Certificate expiration or revocation primarily impacts new authentications. Closing existing sessions and stopping running tasks require separate mechanisms.
- MFA, approvals, least privilege, CA protection, and audit evidence must be integrated into one workflow; they do not appear automatically simply because SSH accepts certificates.

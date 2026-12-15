# Agent forwarding risk

## 1. Lesson objectives

In the **SSH and keys** chapter of the Privileged Access Management (PAM) module, agent forwarding requires dedicated control: the secret key may remain on the administrator's workstation, yet the ability to authenticate using that key is extended to another machine.

After this lesson, you will be able to:

- Explain the path of a signing request when SSH agent forwarding is enabled.
- Identify who can use a forwarded agent and which resources may be affected.
- Choose among ProxyJump, dedicated workload credentials, or a time-bounded exception.
- Distinguish control layers: keys, agents, SSH connections, target host permissions, and audit evidence.
- Inspect configurations, design a controlled test, and respond when unauthorized agent usage is suspected.

Examples use OpenSSH on Unix-like operating systems. Hostnames in the `example.test` domain and account names are hypothetical. Configuration snippets and commands are practice material, not requests to modify live production systems.

## 2. The problem: does traversing a bastion require handing the agent to the bastion?

Suppose Lan administers a payment system:

| Component | Role | Trust level to evaluate |
| --- | --- | --- |
| Admin workstation | Where Lan runs the agent and operates | May be a dedicated admin machine, still requires malware protection |
| Bastion | Entry point to the operations network | Multiple people log in; has its own administrators |
| Production application host | Runs sensitive services | Permits only an approved operations group |
| Source code repository host | Holds deployment repositories | Has a different access policy from production |

Lan wants to go from her workstation through the bastion to the application host. One convenient method is opening a shell on the bastion with agent forwarding, then running SSH from that shell to the application host. From the moment the agent is forwarded, protecting Lan's identity additionally depends on whichever processes can access the agent socket on the bastion.

The PAM design question to ask is: **does the bastion merely need to forward traffic to the target host, or does it actually need to authenticate on the user's behalf?** These two needs lead to two different architectures.

If only network traversal is needed, having the workstation client authenticate directly to the target host is generally preferable. If a process on the remote host genuinely needs another identity, define a dedicated identity and privileges for that process before choosing a solution.

## 3. How does agent forwarding work?

### 3.1. Key, agent, and socket are three distinct components

The secret key generates signatures proving authority to use an identity. The agent holds or provides access to use keys and receives requests over a socket. The SSH client can query the agent for available identities and request signatures on authentication data.

When agent forwarding is enabled, the remote host receives a forwarded access endpoint back to the client-side agent. Under this normal operating mechanism, any subject able to access that socket can ask the agent to perform authentication without receiving a copy of the private key. OpenSSH explicitly highlights this risk in the documentation for the `-A` option. [ssh(1) documentation](https://man.openbsd.org/ssh.1)

```mermaid
sequenceDiagram
    participant A as Agent on workstation
    participant L as SSH client on workstation
    participant B as Process on bastion
    participant T as Target SSH server
    L->>B: Open SSH session with agent forwarding
    B->>T: Initiate public key authentication
    B->>L: Send signing request via forwarded socket
    L->>A: Forward request to agent
    A-->>L: Signature if permitted
    L-->>B: Return signature via forwarded channel
    B->>T: Send authentication proof
    T-->>B: Accept if identity and policy match
```

The diagram shows that the process on the bastion can be Lan's legitimate SSH client. If the bastion is compromised and another process accesses that socket, the exact same path becomes an unintended authentication channel.

### 3.2. Transport encryption does not solve the entire problem

SSH protects data in transit. Yet agent forwarding intentionally exposes a capability to the remote side; the encrypted channel does not determine which processes on the remote side should be allowed to use that capability.

Accordingly, evaluate both ends of the channel when assessing risk:

- Does the workstation hold overly broad keys or keep the agent unlocked too long?
- Does the remote host run multiple processes under the same account, plugins, deployment scripts, or untrusted software?
- Which target hosts accept the identities currently loaded in the agent?
- Could one successful authentication create new privileges or credentials that outlive the agent?

The duration during which socket access is permitted and the duration of resulting impacts are two different timeframes.

## 4. Threat model for privileged accounts

### 4.1. Subjects to consider

Include the following in the threat model:

1. **Processes running under the same OS identity as the remote session.** A downloaded tool, installer script, or injected task can operate inside the administrator's own account.
2. **Subjects able to bypass socket access controls.** For instance, administrative privileges on a compromised bastion can nullify isolation based on standard file permissions.
3. **Users sharing a single administrative account.** Shared accounts blur boundaries between authorized human operators and other people's processes.
4. **Compromised processes on the workstation.** This is a separate threat vector; disabling forwarding does not replace endpoint protection.

Not everyone logged into a bastion can automatically use each other's agents. Determine actual access permissions, account isolation, and OS conditions. Conversely, a multi-user bastion cannot be deemed safe solely based on tight socket permissions.

### 4.2. Illustrative event sequence

This is a hypothetical scenario for control analysis:

| Time | Event | PAM significance |
| --- | --- | --- |
| 09:00 | Lan opens a maintenance session through the bastion; agent holds both ops and Git identities | One task is exposing multiple privilege domains |
| 09:03 | Lan runs a diagnostic tool on the bastion | Tool process sits within reach of the agent |
| 09:05 | Trojanized tool requests authentication to another host | Authentication behavior does not match maintenance intent |
| 09:06 | Target host accepts the trusted identity | Valid cryptographic identity does not mean Lan intended the action |
| 09:10 | Lan closes the maintenance session | Previously opened unauthorized session may remain active |

Here, the incident does not need to begin with copying a key. A cryptographically valid signature can still serve a business-unauthorized purpose.

### 4.3. Blast radius goes beyond the bastion

To assess blast radius, list every resource accepting each usable identity. An identity trusted across production, repositories, and backup systems links three privilege domains even though they reside on different hosts.

A qualitative evaluation framing can be used:

> Risk increases as the number of available identities grows, the number of accepting targets grows, target privileges rise, exposure duration lengthens, and detection capability drops.

This is a reasoning framework, not a standardized scoring formula. The aim is to avoid merely counting keys while ignoring actual privileges and network paths.

## 5. Misconceptions that lead to flawed designs

| Claim | Correction in evaluation |
| --- | --- |
| “The private key never leaves my laptop, so the bastion cannot impersonate me” | Signing capability itself is a power requiring protection |
| “The key has a passphrase, so every connection requires re-entry” | The agent can retain key usage capability after unlocking; behavior also depends on confirmation config |
| “MFA at bastion login protects every subsequent hop” | Check independent authentication policies at each target resource |
| “The bastion is internal, so processes there can be trusted” | Administrative privileges, software, and other users on the bastion belong in the threat model |
| “Closing the terminal window revokes all access” | Distinguish UI sessions, background connections, agents, and sessions already opened on targets |
| “Recording captures all agent usage” | Verify which access paths recording captures and whether out-of-band sessions are covered |
| “Configuring one identity for the bastion is enough” | Client key selection for one connection does not isolate the entire agent |

Two questions must always go together: “who holds the key?” and “who can use the identity that key represents?”.

## 6. Prefer ProxyJump when only traversing network zones

### 6.1. Difference in where authentication happens

With ProxyJump, the workstation SSH client connects to the target host over a TCP tunnel forwarded by the jump host. You do not need to open a shell on the bastion and hand the agent to that shell for the next SSH hop. OpenSSH provides this via `-J`. [ssh(1) documentation](https://man.openbsd.org/ssh.1)

```text
Opening a shell and forwarding the agent:
workstation -> bastion shell + available agent -> SSH from bastion -> target host

Using ProxyJump:
workstation SSH client -> forwarded tunnel via bastion -> target SSH server
```

ProxyJump does not remove the bastion from the threat model. The bastion still affects availability and the connection path. The client must verify the target host's identity, while the target host enforces appropriate permissions. The benefit is reducing the need to expose agent capabilities to a bastion shell environment.

### 6.2. Illustrative configuration

Identities in this example are issued and approved for specific roles. Never copy production private keys onto a bastion just to make an example work.

```sshconfig
Host pam-bastion
    HostName bastion.example.test
    User lan
    IdentityFile ~/.ssh/id_ed25519_bastion
    IdentitiesOnly yes
    ForwardAgent no
    StrictHostKeyChecking yes

Host app-prod
    HostName app-prod.example.test
    User ops-lan
    ProxyJump pam-bastion
    IdentityFile ~/.ssh/id_ed25519_prod
    IdentitiesOnly yes
    ForwardAgent no
    StrictHostKeyChecking yes

Host *
    ForwardAgent no
```

After preparing trusted host keys via organizational governance workflows:

```bash
ssh app-prod
```

`IdentitiesOnly` restricts which identities the client offers when authenticating that connection. It is not an allowlist filtering every request arriving at an already-forwarded agent. OpenSSH typically uses the first matching value per option; place specific configurations before broad defaults and inspect effective values. [ssh_config(5) documentation](https://man.openbsd.org/ssh_config.5)

`StrictHostKeyChecking yes` requires an existing trust baseline for host keys; this directive does not create that baseline. When a host key changes, verify via a managed channel rather than ignoring warnings to continue.

## 7. Multi-layered controls in PAM

### 7.1. Architectural decisions before granting exceptions

| Need | Option to evaluate | Control questions |
| --- | --- | --- |
| Operator traversing bastion to target host | ProxyJump or PAM gateway designed for that flow | Where does the client authenticate, and who approves target access? |
| Developer fetching source code on a build host | Workload credential scoped to the repository | Why use an individual identity instead of a build identity? |
| Periodic task accessing multiple hosts | Dedicated service identity and credential issuance | Who is the owner, what permissions are truly needed, and can it be revoked independently? |
| Legacy tool only works with forwarded agent | Narrow, time-bounded exception with replacement plan | Which intermediate hosts are trusted, and how are limits verified? |
| Emergency incident handling | Pre-designed break-glass workflow | Are recording, JIT, revocation, and post-use review in place? |

Never transfer personal private keys onto a bastion to avoid agent forwarding. That shifts the risk profile and can create harder-to-control credential copies.

### 7.2. Inventory identities and bind target privileges

A PAM inventory requires at least the following data:

- Identity owner and authorized users.
- Fingerprint or certificate identifier, target account, and trusted resource group.
- Functional scope: read-only status, deployment, account management, or full privileges.
- Issuance mechanism, validity period, approval conditions, and revocation method.
- Agent or device holding key usage capability.
- Actual access flows requiring that identity.

Least privilege must be enforced at target resources, not only where keys reside. If an account can modify authentication configurations or grant permissions to other accounts, post-login impact can exceed the initial task.

JIT reduces how long a privilege remains valid. JEA or operation constraints reduce what a valid session can execute. Both must rely on chosen enforcement mechanisms; writing “JIT” in a ticket while standing permissions persist creates no real control.

### 7.3. Server-side policy

On a server that does not need to support agent forwarding, configure:

```sshconfig
AllowAgentForwarding no
```

This is a `sshd_config` directive, distinct from client-side `ForwardAgent no`. It disables the forwarding feature provided by the SSH server. For users with a shell and ability to create custom channels, this option alone does not block every way of forwarding credentials or sockets; OpenSSH explicitly notes this limitation. [sshd_config(5) documentation](https://man.openbsd.org/sshd_config.5)

Before applying, clarify which role the host serves. A bastion forwarding TCP has different requirements from a shell-enabled server; blindly banning all forwarding can break approved ProxyJump flows.

Rollout procedures should include syntax validation, fallback access methods, and post-change verification. You do not need to modify a live SSH service merely to complete this practice lesson.

## 8. If an agent forwarding exception is unavoidable

### 8.1. An exception is a special access privilege

An exception must specify concrete details:

| Field | Hypothetical example |
| --- | --- |
| Purpose | Run compatibility check tool lacking alternative flow support |
| Accountable party | Tool owner and bastion owner |
| Access path | Admin workstation -> maintenance bastion -> lab host |
| Identity | Maintenance identity solely for lab host group |
| Target privilege | Read check results; no access policy modifications |
| Timeframe | One approved maintenance window |
| Evidence | Ticket, check results, target access logs, and revocation time |
| Termination condition | Task completion or detection of out-of-scope behavior |
| Remediation plan | Upgrade tool to use workload identity or controlled direct access |

Never grant broad exceptions matching “all hosts on the internal network”. An internal domain name does not reflect uniform trustworthiness of administrators, software, and processes on every host.

### 8.2. Minimize loaded identities and lifetime

Using a dedicated agent for the task avoids exposing unrelated identities inside the same exception. In that task-specific agent, require confirmation and bound lifetime when loading keys:

```bash
ssh-add -c -t 10m ~/.ssh/id_ed25519_maintenance
```

`-c` requests confirmation when the identity is used; `-t` sets maximum retention time in the agent. Verify that the confirmation prompt mechanism actually works in the active environment. [ssh-add(1) documentation](https://man.openbsd.org/ssh-add.1)

Ten minutes in the example is illustrative. Actual limits must match the task and policy. Short lifetimes shrink the usage window, yet do not undo actions already performed.

If using a shared agent holding multiple keys, loading one additional maintenance key does not make old keys vanish. Inspect the identity list and isolate agents as supported by the environment, rather than assuming one SSH client flag isolates them.

Confirmation prompts must also be designed for humans: operators must know when they are actively authenticating. Constant dialogs lacking context easily condition confirmation into reflexive clicking.

### 8.3. Destination constraints: an extra layer requiring verification

OpenSSH supports destination constraints on keys in the agent via `ssh-add -h`. When used across forwarding, compatibility along the connection path and trusted host keys both matter. This constraint does not prevent the socket from being forwarded further; it limits key usage to permitted destinations. [ssh-add(1) documentation](https://man.openbsd.org/ssh-add.1)

Before relying on this feature in an exception, gather test evidence for both permitted and denied destinations. Permitted destinations can still suffer impact if another subject accesses the agent; privileges on those destinations must remain restricted.

Do not treat a feature of one OpenSSH version as a universal guarantee across every agent, plugin, or credential bridge. Verify the exact software stack involved.

## 9. Testing in practice without creating a false sense of security

### 9.1. Check workstation configuration

Run on the workstation in a test environment:

```bash
ssh -G pam-bastion
ssh -G app-prod
```

`ssh -G` prints configuration after the client evaluates configuration blocks. Check jump host and target host aliases separately, as options for the two connections may differ. [ssh(1) documentation](https://man.openbsd.org/ssh.1)

Values to inspect include `forwardagent`, `proxyjump`, `identityfile`, `identitiesonly`, and host key verification policies. This checks client configuration; it does not prove what the server accepts or the state of existing sessions.

With connection sharing enabled, configuration changes do not update previously established background connections. Tests must use a fresh, isolated connection so results do not mix with old state.

### 9.2. Check for agent presence on remote hosts

In a test account, after entering a host you are authorized to inspect:

```bash
printf '%s\n' "$SSH_AUTH_SOCK"
ssh-add -l
```

`SSH_AUTH_SOCK` indicates the socket path for tools using this variable; `ssh-add -l` lists fingerprints of identities offered by the current agent. [ssh-add(1) documentation](https://man.openbsd.org/ssh-add.1)

Interpretation:

| Observation | Appropriate conclusion | What remains unproven |
| --- | --- | --- |
| Variable unset; tools cannot reach agent | Test process has no agent path via current config | That the host has no agent or other forwarding paths |
| Variable set yet connection fails | Socket reference exists without confirmed live agent | That policy sustainably blocks agents |
| Identities listed | Current process communicates with an agent | That all identities authenticate to all hosts |
| Agent present despite forwarding disabled on new connection | Need to identify agent source | That forwarding was misconfigured; could be a local host agent |
| No keys visible at check time | Agent currently offers no keys to this test | That agent never held keys or will not be loaded later |

There is no need to test against production hosts to verify the risk. A lab account and dedicated target suffice to demonstrate the architectural difference.

## 10. Lab exercise: comparing two access paths

### 10.1. Preparation

Use three isolated hosts or test environments: workstation A, bastion B, and target host C. Use only lab keys and least-privileged accounts. Host keys of B and C must be verified beforehand; never use another person's credentials.

Prepare a harmless operation on C, such as printing the current username. On B, do not load lab keys into a local agent to avoid confusing forwarded agents with pre-existing agents.

The steps below describe authorized testing under your own account; never look for other users' sockets.

### 10.2. Case A: forwarding to serve a shell on B

1. On A, ensure the lab agent holds only the test identity.
2. Open a lab connection from A to B with forwarding intentionally enabled.
3. On B, check the socket variable and identity list.
4. From your own lab shell on B, test authenticating to C and running the prepared harmless operation.
5. Close the test connection and remove the lab identity from the agent per environment workflow.

Record what was proven: a process on B can use the identity supplied from A to access C. The test did not require extracting the private key and does not indicate actual compromise.

### 10.3. Case B: ProxyJump

1. On A, configure the path to C through B with forwarding disabled for both hosts.
2. Open a fresh connection from A to C via ProxyJump.
3. Run the same harmless operation on C.
4. Open a separate session to B with forwarding disabled; verify that session receives no forwarded agent from A.
5. Compare results with Case A.

The expected outcome is that the operation on C still succeeds, while the separate shell session on B receives no ability to use A's agent. If B has a local agent, document that source so seeing a socket is not misinterpreted.

### 10.4. Lab results comparison table

| Criterion | Shell on B with forwarding | ProxyJump, forwarding disabled |
| --- | --- | --- |
| Where the SSH client to C runs | B | A |
| Shell on B needs A's agent for test flow | Yes | No |
| Subject enforcing account permissions on C | C | C |
| Automatically creates JIT approval | No | No |
| Replaces host key verification | No | No |
| Evidence to retain | Test identity, timestamps, path, outcomes, and cleanup | Same evidence group for comparison |

After practice, leave behind no forwarding exceptions, lab privileges, or unneeded background sessions.

## 11. Detection and evidence retention

### 11.1. Correlating intent with authentication events

A monitoring design should be able to answer:

- Who was approved to access which resource, within which window?
- From which device was the initial session opened?
- Which identity or certificate was used on the target host?
- Do network source and login time match the expected access path?
- Was there access to systems outside ticket scope or after expiration?

Do not treat source IP as proof identifying the human operator. Multiple bastion connections can appear from one address. Similarly, the same fingerprint shows which key identity was used, not necessarily who actively initiated the signing request.

Logged fields depend on product and configuration: some systems log fingerprints, some add certificate principals or serials, and some require enabling proper log verbosity. Inspect actual emitted data before writing detection rules referencing non-existent fields.

### 11.2. Recording has scope, not omniscient evidence

A terminal recording can show what a user typed inside the recorded session. It does not automatically capture every process, agent request, or connection opened via another path.

Therefore, clearly document in the PAM architecture:

| Evidence type | What it can support | Known limitations |
| --- | --- | --- |
| Tickets and approvals | Purpose, grantee, timeframe | Does not prove actual executed actions |
| Bastion logs | Entry into system and partial access path | May miss full behavior on target hosts |
| Session recording | Stream content captured by the product | May miss out-of-band activities |
| Target authentication logs | Accepted identity and timestamp | Requires correlation to operator and granted rights |
| Grant and revocation logs | Access privilege lifecycle | Requires checking enforcement effectiveness at targets |

For example, an internal rule might trigger investigation when a maintenance account logs into a host outside the approved list during an active forwarding exception window. This is a detection hypothesis to test, not a conclusion that every such event is an attack.

## 12. Handling suspected agent abuse

### 12.1. Block new requests and address existing sessions

Track two objectives separately:

1. Stop the agent from serving further unintended requests.
2. Terminate or contain sessions and privileges spawned by earlier requests.

Within authorized response scope, terminate relevant forwarding channels, remove identities from the agent, or stop the task agent. Identify the exact agent and impact on other jobs before acting.

Closing a shell is insufficient to claim all background connections are closed. Removing an identity from an agent also does not close already-authenticated SSH sessions on target hosts. Changing privileges for future logins does not mean running processes lost all capabilities.

Therefore, responders must separately inspect target sessions, newly granted rights, new credentials, access config edits, and tasks potentially created during the suspect window.

### 12.2. Evaluate credentials based on evidence

Do not conclude a private key was stolen solely from detecting agent forwarding. Conversely, failing to find a copied private key does not prove there was no impact.

Determine:

- Whether the suspected compromised host is the workstation, bastion, or both.
- Which identities were available during the relevant timeframe.
- Which resources did or could accept those identities.
- Whether unintended auth signatures, new sessions, or privilege changes occurred.
- Which revocation mechanisms are enforced at each trust point.

Based on that evidence, revoke or rotate credentials per incident policy. With SSH certificates, address new certificate issuance capability, validity of issued certificates, and target-side rejection mechanisms; waiting for expiration may not meet required response timelines.

### 12.3. Minimum evidence set

An investigation file should link tickets, source devices, accounts, key or certificate identifiers, hosts along the path, timestamps, relevant logs, and revocation actions. Also record data gaps: missing logs, clock skew, or recordings missing the suspect path.

Never put private keys or passphrases into tickets for “completeness of evidence”. Credential identifiers and event data allow correlation without creating extra secret stores.

## 13. Applied scenario: bastion for a deployment team

A deployment team uses a shared bastion to reach production. Each member normally keeps both Git keys and administrative keys in their agent; deployment tools require running directly on the bastion. The team wants forwarding enabled by default for convenience.

PAM analysis:

- **Human need:** access production hosts to perform an approved task.
- **Tool need:** fetch artifacts or source code to deploy.
- **Blurred boundary:** individual identity, repository read access, and production change rights.
- **Potential consequence:** a buggy or compromised deployment process gains opportunities to exercise identities beyond its task.

An improved design gives operators a controlled access path to target hosts while the deployment tool uses a workload identity scoped to artifacts. Production grants role- and maintenance-window-based privileges; systems record links between approvers, deployments, artifacts, and outcomes.

If tools cannot change immediately, exceptions must specify host, maintenance identity, target rights, expiration, and revocation evidence. Completing one deployment does not renew the exception for future runs.

Change acceptance criteria should be measurable: approved flows still complete, bastion shells receive no personal agents outside exceptions, workload identities lack user-admin privileges, and logs suffice to reconcile any deployment.

## 14. Design self-check

**Why do keys inside hardware security devices still require forwarding risk assessment?**

Non-extractability protects one vital property. Still, check how identity usage requests are authorized, whether presence or confirmation is required, and whether users have enough context to spot anomalous requests.

**If MFA is enabled on the bastion, are target hosts already protected?**

Insufficient to conclude. Check what target hosts require, whether they accept a single key signature alone, and under what conditions target privileges are granted. Gate controls do not automatically impose fresh authentication requirements across every downstream resource.

**If only traversing from workstation through bastion to internal servers, which option should be evaluated first?**

Evaluate ProxyJump or an equivalent PAM path so the workstation client authenticates directly to the target. Also verify host keys, target permissions, network policy, and evidence capture.

**Why is an agent holding only a maintenance key still insufficient?**

Check what privileges that maintenance key holds and where it is accepted. If it grants full rights across many systems, reducing from many keys to one may not shrink the blast radius enough.

**When removing an identity from an agent, what else still needs handling?**

Open sessions, altered permissions, and spawned credentials or tasks. Revoking future signing capability is only one part of response.

## 15. Key takeaways

Agent forwarding extends identity usage capability across a trust boundary. In PAM, permitting it must bind to owner, purpose, path, least privilege, duration, and evidence.

When only traversing an intermediate network, evaluate access paths that avoid exposing agents to intermediate shells. When exceptions are necessary, test constraints and revocation in real environments. During incidents, track both blocking new auth requests and impacts created on target resources.

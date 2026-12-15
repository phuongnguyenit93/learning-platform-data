# Key passphrase

## 1. Objectives and PAM context

In the **SSH and keys** chapter, a passphrase is a layer of protection for an SSH private key stored as a file. For administrative accounts, losing a private key file can lead to losing control over servers, network devices, or sensitive data. A properly chosen and operated passphrase reduces the chance that someone who obtains the key file can immediately use that credential.

This lesson falls within the scope of **Privileged Access Management (PAM)**: managing administrator and service keys, binding privileges to owners, bounding usage time, and retaining operational evidence. A passphrase solves only part of the problem; whether a key is allowed to log in, which commands it may run, and which approval workflow it must pass still require separate controls.

After this lesson, learners will be able to:

- Distinguish a private key passphrase from an account password, device PIN, and additional authentication factors.
- Explain what a passphrase protects when a key file is copied and why that protection has limits.
- Create or update passphrase-protected keys with OpenSSH without placing secrets on the command line.
- Use a time-bounded agent while recognizing risks on workstations and via intermediate hosts.
- Choose the right response when a passphrase is forgotten, a device is lost, or key compromise is suspected.
- Identify evidence that can be collected for PAM without recording passphrases or private keys.

Illustrative commands use OpenSSH on Unix environments with a POSIX-compatible shell. Paths, agents, and secret storage mechanisms on Windows, macOS, or PAM products may differ. During practice, use test accounts and keys; do not replace operational administrative keys just to complete the lab.

## 2. Where does the passphrase sit in SSH?

### 2.1. Public key, private key, and passphrase

An SSH key pair has two components with distinct roles:

| Component | Role | Custody approach |
| --- | --- | --- |
| Public key, typically a `.pub` file | Allows verifiers to identify the key and validate signatures | Distribute in a controlled way to the right accounts, servers, or certificate issuance systems |
| Private key | Generates signatures to prove authorization to use the corresponding key | Keep secret; restrict storage locations, user access, and copying |
| Private key passphrase | Unlocks encrypted private key material stored inside the file | Do not share, do not store alongside the key file, and do not send to servers for login |

In standard public key authentication, the SSH client uses the private key to sign connection authentication data. The server verifies the signature using the trusted public key. The passphrase unlocks the key file on the client side; it does not become the target account's password.

A single public key may be accepted across many servers. Changing the passphrase does not alter the key pair's cryptographic identity and does not shrink the set of servers trusting that key. Therefore, inventorying where public keys are used remains a PAM responsibility.

### 2.2. Distinguishing common prompts

| Prompt or secret | Who handles it? | Meaning |
| --- | --- | --- |
| `Enter passphrase for key '...'` | Client or local unlocking component | Need to unlock encrypted private key |
| Target account login password | Target system authentication mechanism | Using or supplementing authentication with a password |
| OTP code or login approval | Additional authentication system | Verifying a factor or condition outside the key |
| Security key PIN | Device and integrated software | Authorizing an operation per device policy |

Entering a passphrase and logging in successfully does not prove the system enforces MFA on the server. If the client or agent has already unlocked the key, the server typically sees only a single key authentication. To require MFA for administrative privileges, the corresponding authentication flow must be designed and verified at the bastion, PAM gateway, certificate issuance system, or target server.

Do not enter a key passphrase into a form, ticket, or unrecognized prompt simply because the screen mentions “SSH”. When an unexpected prompt appears, determine which program and operation are requesting the secret.

## 3. How a passphrase protects and its limitations

### 3.1. Key file encryption and offline guessing cost

When saving a private key with a passphrase, the software uses the passphrase and key derivation parameters to protect the key material inside the file. Someone who obtains only the encrypted file must find the passphrase or exploit another weakness before using that material.

OpenSSH supports the `ssh-keygen -a` option to adjust the number of KDF rounds when saving a private key; increasing rounds makes unlocking take longer. The `-a 100` example in this lesson is a practice parameter, not a mandatory level for every organization. Measure latency on real devices and apply an agreed policy. Refer to syntax at [ssh-keygen — OpenBSD](https://man.openbsd.org/ssh-keygen).

Key derivation cost and passphrase unpredictability complement each other. A secret based on a company name, project name, or keyboard pattern can still fall within early guesses. Raising processing cost does not turn an easily guessed secret into a strong one.

If an attacker already has a copy of the file, guessing can occur offline. Account lockout mechanisms after repeated failed server logins cannot stop guessing against that copied file. SSH logs also do not show how many times an attacker tried unlocking the file on another machine.

### 3.2. Threat model

| Scenario | Role of the passphrase | Controls to add |
| --- | --- | --- |
| Copy of key file taken from a powered-off device | Impedes direct use of the encrypted key material | Disk encryption, limit copies, investigate and revoke based on risk |
| Another person can read a backup folder | Reduces immediate usability of keys inside backups | Backup permissions, separate unlocking secrets, backup lifecycle management |
| Workstation has malware when user unlocks key | Does not guarantee entered secrets or signing operations remain safe | Endpoint protection, isolate device, replace credentials from a clean environment |
| Agent is ready to sign | File on disk may remain encrypted while key usage capability is open | Agent timeouts, socket protection, and user session controls |
| Key already granted overly broad admin rights | Does not reduce privileges the server granted to the public key | Least privilege, administrative tiering, JIT/JEA |
| Departed person still has a key copy and knows passphrase | Does not stop them from using the old copy | Revoke public key or certificate, rotate key pair, and review sessions |
| Authenticated SSH session already exists | Does not automatically terminate the session | Timeout policies and session termination mechanisms in management systems |

One way to test a design is to ask simultaneously: **what did the attacker obtain, when, and what else do they need to exercise privileges?** Saying “the key has a passphrase” is insufficient if the file, unlocking secret, and agent all sit within the same compromised boundary.

### 3.3. Three clocks that do not replace each other

In PAM operations, three lifetimes are often confused:

1. **Key retention time in the agent:** affects the agent's ability to sign subsequent authentication attempts.
2. **Privilege or certificate validity period:** affects whether the target system still accepts a new authentication attempt.
3. **Open session duration:** affects the active session after authentication has succeeded.

Agent expiration does not mean open SSH sessions are closed. Certificate expiration also does not inherently cut established sessions. To end operational access on time, PAM must manage all three in ways matching the system's architecture.

## 4. Choosing passphrases and usage policies

### 4.1. Prioritize unpredictability, uniqueness, and usability

Passphrases should be generated from a trusted random source or an organization-approved secret management tool. If using multiple words for ease of typing, words must be chosen randomly, not as a familiar sentence thought up by the user.

An illustration of selection space: if each word is chosen independently and uniformly from a 2,048-word list, six words produce `2048^6` possibilities, theoretically equivalent to 66 bits. This figure does not apply to six words taken from song lyrics, a common phrase, or a known pattern. Nor does it alone set policy for every administrative key.

Operational rules that must accompany unpredictability:

- Use a dedicated secret for administrative keys; do not reuse login or personal passwords.
- Do not turn client names, environments, or easily looked-up details into passphrase patterns.
- Do not use documentation examples as real passphrases.
- Do not store the secret in the same directory, archive, or ticket as the private key.
- Consider typing practicality on approved devices, especially across multiple keyboard layouts.
- Verify access recovery procedures before broad deployment.

Unicode and spaces can appear in passphrases, but consistent entry across tools must be tested. Avoid letting a keyboard layout change or character-handling quirk break emergency procedures.

### 4.2. Separate policies by identity type

| Identity type | Design direction | PAM questions to answer |
| --- | --- | --- |
| Interactive administrator | Protected personal key, managed device, time-bounded agent | Who is the owner? When can it be unlocked? Which privileges are granted? |
| Contractor or temporary access | Individual identity, narrow scope, clear expiration, contract-aligned revocation | Can access be disabled without recovering every file copy? |
| Automated workload | Dedicated workload identity, preferring short-lived credentials or proper provisioning | Which component is permitted to request and use the credential? |
| Break-glass account | Controlled emergency workflow with monitoring, testing, and post-use review | How does the system recover if the passphrase holder is unavailable? |

Do not solve a job's inability to enter a passphrase by placing both the key file and the passphrase into the same script. If the job can read both, anyone taking control of job execution can generally achieve the same key usage capability.

For systems forced to use static keys, document an exception and apply enforceable boundaries: dedicated accounts, managed execution environments, minimal privileges, specific connection targets, controlled secret storage, and rotation procedures. A vault can help manage issuance and access evidence, yet you must still define which workloads may fetch or request key usage.

An administrator's key passphrase must not become a team-wide shared secret. Each person needs a traceable identity; sharing a key pair weakens individual accountability even when the file is encrypted.

## 5. Creating and checking passphrase-protected keys

### 5.1. Prepare a dedicated storage target

The following commands illustrate creating a new test key. Verify beforehand that the filename does not exist. If the tool asks whether to overwrite an existing file, stop and choose another path.

~~~bash
umask 077
mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"

ssh-keygen -t ed25519 -a 100 \
  -f "$HOME/.ssh/pam_passphrase_lab" \
  -C "pam-passphrase-lab"
~~~

Enter the passphrase at the interactive prompt, then re-enter to confirm. Do not leave it empty in this exercise. If the environment requires another algorithm, use an approved algorithm rather than forcing Ed25519 onto every platform.

The two generated files serve different purposes:

~~~text
~/.ssh/pam_passphrase_lab       # private key: do not distribute
~/.ssh/pam_passphrase_lab.pub   # public key: used for privilege registration
~~~

Do not place secret values in command-line arguments, shell history, project configuration variables, or operational runbooks. Interactive entry also needs to run on a trusted terminal and workstation.

### 5.2. Local checks before registering access

~~~bash
chmod 600 "$HOME/.ssh/pam_passphrase_lab"

ssh-keygen -y -f "$HOME/.ssh/pam_passphrase_lab" > /dev/null

ssh-keygen -lf "$HOME/.ssh/pam_passphrase_lab.pub"
~~~

The first command protects file read permissions on Unix systems. `-y` instructs the tool to read the private key and output the public key; redirecting output to `/dev/null` avoids printing data to the terminal. For encrypted key files, test entering both valid and invalid passphrases in the test environment. `-lf` records the public key fingerprint. These options are documented in [ssh-keygen](https://man.openbsd.org/ssh-keygen).

Test results must be interpreted accurately: successful local unlocking proves the file can be read with the entered secret; it does not prove the key is properly authorized on the server. Conversely, a successful SSH connection might use a different identity or an already-unlocked agent, so it is also insufficient to conclude the file is properly protected.

Do not test by printing the private key or logging the passphrase. The header line of a private key file is not complete proof that the file was encrypted with an appropriate passphrase.

### 5.3. Registering the public key in the PAM workflow

Before permitting a key to be used with administrative privileges, the minimum record should link:

- Person or workload owning the key.
- Public key fingerprint.
- Device or environment authorized to hold the private key.
- Target account, host scope, and granted privilege level.
- Approver, grant timestamp, and review or expiration timestamp.
- Revocation workflow if the device or credential is suspected compromised.

Transfer only the public key through the enrollment process. Never send an entire `.ssh` folder to “install faster”. For organizations using SSH certificates, signing and issuance must follow identity, scope, and validity policies; the passphrase still protects the corresponding private key on the consumer side.

## 6. Changing passphrase vs. replacing the key pair

### 6.1. Changing protection on an existing file

You can add or change the passphrase of a managed key file interactively:

~~~bash
ssh-keygen -p -a 100 -f "$HOME/.ssh/pam_passphrase_lab"
~~~

The tool prompts for the old passphrase if present, then prompts for the new passphrase. Do not enter an empty passphrase when policy requires file encryption. After the change, retest unlocking and verify the recorded fingerprint.

This operation re-protects the specific file being processed; it does not modify copies already residing in backups, old machines, or someone else's possession. A copy encrypted under the old passphrase still requires handling based on that copy's own exposure state.

### 6.2. When must the entire key pair be replaced?

| Event | Is changing the passphrase enough? | Handling direction |
| --- | --- | --- |
| Need to update unlocking secret, no sign of key compromise | May be suitable per policy | Update file and legitimate copies; check agent and recovery capability |
| Only passphrase suspected exposed, unclear if anyone took the file | Inconclusive | Investigate scope; consider key replacement based on privilege level and device trust |
| Private key copied outside managed boundary | No | Revoke old key privileges and issue a new key pair |
| Administrative workstation compromised | No | Remediate device, sessions, and credentials from a clean environment |
| Person holding a copy of the key leaves the organization | No | Revoke key or certificate, remove related grants, and audit access |
| Only the `.pub` file lost; private key remains safe and unlockable | Not necessarily required to rotate | Regenerate public key and verify fingerprint |

Never use “passphrase was changed” as proof that a stolen private key has lost its value. Servers still accept the same public key until it is revoked.

A controlled key replacement process typically includes: generating a new pair on a clean device, registering new privileges with approval, testing an independent access path, revoking the old key at all relevant points, and verifying the old key cannot open a new authentication attempt. During incident response, revocation and recovery order must follow the urgency of blocking unauthorized access; do not extend privileges of a suspected compromised key merely for transition convenience.

## 7. Using an agent while preserving operational limits

### 7.1. Benefits and trade-offs

An agent lets clients request signatures without entering a passphrase for every connection. For software keys, the encrypted file remains on disk while key usage capability is unlocked inside a running component.

That improves administrator workflow while introducing an extra boundary to protect. Anyone able to use the agent may not need to know the passphrase to request operations the agent permits. Thus, “nobody knows the passphrase” does not mean “nobody can use the loaded key”.

Workstations require screen locking, session management, and malware protection. However, do not assume screen locking automatically clears identities from every type of agent. Check actual agent behavior and integration mechanisms.

### 7.2. Time-bounded loading and removing specific identities

If the environment already provides a managed agent, use it per policy. If not, you can start a separate agent for the lab shell:

~~~bash
eval "$(ssh-agent -s)"
~~~

Then load the test key for 15 minutes:

~~~bash
ssh-add -t 15m "$HOME/.ssh/pam_passphrase_lab"
ssh-add -l
~~~

When finishing the exercise or shift, remove the specific identity:

~~~bash
ssh-add -d "$HOME/.ssh/pam_passphrase_lab.pub"
ssh-add -l
~~~

If you created a dedicated agent solely for the lab, you can terminate it from that same shell:

~~~bash
ssh-agent -k
~~~

In OpenSSH, `ssh-add -t` sets identity retention duration; `-l` lists fingerprints; `-d` removes the specified identity. `-c` can prompt for confirmation upon use but requires a working confirmation environment. See [ssh-add](https://man.openbsd.org/ssh-add). The 15-minute example is illustrative and should be adjusted to the authorized task.

Do not remove all identities from a shared agent just to clean up a lab. If adding confirmation flags, test a legitimate signing operation and verify rejection behavior too; do not treat successful key loading as proof that every use is reviewed by the user.

### 7.3. Protecting paths through intermediate hosts

Agent forwarding makes signing request capability reachable from the intermediate host within the forwarded connection scope. A compromised intermediate host can therefore become a path to use loaded identities, even without copying the private key over the agent interface. OpenSSH documents this risk and jump host mechanisms in [ssh](https://man.openbsd.org/ssh.1).

In PAM designs, prefer controlled connection paths and restrict agent forwarding to concrete needs. Never enable forwarding for all hosts just for convenience. Separating keys by environment and issuing short-lived access limits impact when an administrative zone is compromised.

Agent TTL also does not replace session controls at a bastion or PAM gateway. If an administrative session is already open, identity expiration in the agent does not revoke actions still permitted through that session.

## 8. Testing usage flows without drawing wrong conclusions

### 8.1. Define what needs to be proven

There are three independent checks:

1. **File protection:** the unlocking tool requires the right secret and rejects wrong secrets.
2. **Identity usage:** the test authentication attempt uses the exact expected fingerprint.
3. **Privileges and session:** the system allows only the approved target, account, duration, and actions.

A single successful login does not cover all three. Similarly, a failed login does not automatically indicate a wrong passphrase; the public key might not be authorized or account policy may deny login.

### 8.2. Example check against a lab server

Assume the test public key has been authorized for the `pam-lab` account on a lab server you manage. The address below is an example; substitute an authorized practice system. The host fingerprint must be verified and registered beforehand under the trust workflow.

~~~bash
ssh -F /dev/null \
  -o IdentityAgent=none \
  -o IdentitiesOnly=yes \
  -o PreferredAuthentications=publickey \
  -o PasswordAuthentication=no \
  -o KbdInteractiveAuthentication=no \
  -o StrictHostKeyChecking=yes \
  -o ControlMaster=no \
  -o ControlPath=none \
  -i "$HOME/.ssh/pam_passphrase_lab" \
  pam-lab@ssh-lab.example.net
~~~

The example intentionally uses an isolated test configuration, selects a specific key file, and avoids reusing an existing connection. It fits a lab requiring only public key auth; do not use this command verbatim to evaluate a production environment mandating MFA or requiring custom bastion settings.

`IdentityAgent=none` removes the agent from the attempt; `IdentitiesOnly=yes` restricts offered identities to configuration; password and keyboard-interactive options prevent succeeding via another method. `StrictHostKeyChecking=yes` preserves host key trust checks. See option descriptions at [ssh_config](https://man.openbsd.org/ssh_config.5).

Never disable host key checking to bypass errors in the lab. When a host is not yet trusted, the right action is to stop and verify the fingerprint. If collecting debug logs, review them before sharing because they can contain account names, target addresses, internal paths, and fingerprints.

### 8.3. Interpreting outcomes

| Observation | How can this be explained? | Next check |
| --- | --- | --- |
| File opens with right passphrase | Corresponding secret unlocks the tested file copy | Fingerprint and permissions on the server |
| SSH succeeds without passphrase prompt | May be using agent, different identity, unencrypted file, or existing connection | Identify exact file, agent, and connection reuse settings |
| Right passphrase entered yet still denied | Unlocking file does not mean server authorizes access | Public key grant, account, certificate, and policy |
| Agent TTL expired yet shell stays open | Authenticated session still exists | Session termination mechanism and process permissions |
| Passphrase changed yet old copy still opens with old secret | Each file copy retains protection set at creation | Inventory copies; replace key if copies escaped control |

## 9. Forgotten passphrases and incident handling

### 9.1. Forgotten secret without signs of compromise

There is no standard administrative operation to “reset” a passphrase on the server and decrypt a client's private key file. If no valid way to unlock remains, recovery means using another approved identity or access path to issue a new key pair.

Suggested workflow:

1. Verify the requester and log the event, preventing recovery support from becoming an arbitrary privilege grant path.
2. Check organization-approved recovery options, such as an access-controlled secret vault or independent administrative identity.
3. Generate a new key on a trusted device and grant the exact required scope.
4. Revoke the old public key or certificate per inventory records.
5. Test access with the new key and verify the old key is no longer accepted.
6. Update owner, fingerprint, and change evidence records.

If an agent can still sign, that capability is not a passphrase recovery feature and does not guarantee exporting the private key. Only leverage a still-valid path within approved scope, with evidence, without turning it into a long-term exception.

### 9.2. Key file or device out of control

When private key copying is suspected, evaluate potential passphrase exposure, workstation trustworthiness, when the agent was unlocked, and where the public key is accepted.

Actions to coordinate during response:

- Isolate compromised devices or access flows per procedure.
- Revoke privileges of related keys and certificates at the points actually checking them.
- Evaluate active administrative sessions and terminate sessions as needed.
- Generate replacement credentials from a clean environment.
- Review access and privilege changes during the relevant timeframe.
- Address copies, backups, and secrets previously used on the affected device.

Deleting a local file, removing an identity from an agent, or changing a passphrase is not equivalent to revoking the key on servers. Likewise, creating a revocation list only takes effect when verification points are configured to use it and have received the needed update.

Never ask users to send their private key along with their passphrase so support can “test it for them”. Appropriate evidence normally consists of fingerprints, sanitized error messages, timestamps, and device identifiers.

## 10. Evidence and PAM control criteria

### 10.1. Secret-free evidence

A useful operational record can include these fields:

| Field | Example valid content |
| --- | --- |
| Identity owner | Employee ID or accountable workload identifier |
| Key fingerprint | SHA-256 fingerprint extracted from the public key |
| Device or runtime | Managed workstation ID or execution environment |
| Access scope | Target accounts, host groups, and approved roles |
| Protection mechanism | Encrypted key file; or key storage device per design |
| Unlocking policy | Approval method, agent retention time, confirmation requirement if any |
| Lifecycle | Issuance, review, replacement, or revocation timestamps |
| Verification results | Correct identity, scoped privileges, working recovery path |

Never place passphrases, private key contents, screenshots of secret fields, or action recordings capable of reproducing secrets into records. If sessions are recorded via video or terminal capture, inspect collection mechanisms to prevent unintended storage of sensitive data.

A server cannot fully infer passphrase quality solely from a public key authenticating successfully. Therefore, evidence of key protection must come from issuance workflows, managed tools, or controlled endpoint checks. Never collect passphrases to prove user compliance.

### 10.2. Evaluation questions

An implementation can be considered properly operated when it can answer the following questions with evidence:

- Who owns the key and where is it used?
- How is the key file or key storage device protected?
- Who can unlock the key or ask the agent to sign?
- Does the permitted usage window match approved work?
- Can a key's access be revoked without recovering every file copy?
- Can access be recovered when an owner forgets a passphrase without sharing keys among individuals?
- How are sessions that outlive access expiration handled?

These criteria connect key protection to least privilege, JIT, monitoring, and incident response. A passphrase achieves full operational meaning only when integrated into that identity lifecycle.

## 11. Practice lab and self-assessment scenarios

### 11.1. Lab: full lifecycle check

Execute in an isolated environment; never use production keys:

1. Choose a new file path and create a passphrase-protected key using the command in section 5.
2. Record the public key fingerprint; do not record the passphrase in the report.
3. Test unlocking the file with valid and invalid passphrases. Record pass or fail results.
4. Load into a time-bounded agent, verify fingerprint, and remove that specific identity.
5. Change the passphrase, test the file after the change, and confirm the public key fingerprint still matches.
6. If a lab server is available, register the public key with restricted privileges and test an isolated authentication attempt.
7. Revoke lab access and confirm the key can no longer open a new authentication attempt.

The report must clearly separate reading the file, using the identity, and being granted authorization. A report saying only “SSH OK” is insufficient for evaluating key lifecycle controls.

### 11.2. Scenario: administrator laptop lost

An administrator uses a personal passphrase-protected key. The laptop is lost with unknown screen-lock status; the user notes the key had been loaded into the agent earlier and the public key is accepted on multiple servers.

Appropriate reasoning:

- The passphrase reduces risk for the encrypted file copy, yet endpoint and agent states are unknown.
- Inventory where the fingerprint is used, assess active sessions, and execute revocation per risk.
- Replacement credentials must be generated from a trusted device.
- Do not close handling merely by changing the passphrase on a retained backup copy.

### 11.3. Scenario: pipeline stores two secrets side by side

A pipeline stores a passphrase-protected private key and a variable holding the passphrase for non-interactive execution. The operator concludes the credential has two layers of protection.

Assessment: the file is encrypted, yet you must check who can read variables, download artifacts, or execute jobs. If the same permission grants access to both, the encryption layer creates no independent boundary against anyone holding that permission. Improvement paths include dedicated workload identities, least privilege, controlled issuance mechanisms, and reducing credential usable lifetime.

### 11.4. Knowledge check questions

**Question 1.** Does changing a passphrase stop servers from trusting the old public key?

No. The public key still belongs to the same key pair; stopping acceptance requires revocation at authentication points.

**Question 2.** Why is account lockout after failed logins insufficient to protect a stolen key file?

An attacker can guess secrets against the copy offline without sending each attempt to the server.

**Question 3.** Why can an administrative session keep running after agent TTL expires?

Agent identity retention bounds future signing capability; an already-authenticated session has its own lifecycle.

**Question 4.** Should an operations on-call team share one passphrase for a team key?

No. Individual identities and managed emergency access mechanisms with accountability and evidence are required.

**Question 5.** If SSH does not prompt for a passphrase, can you conclude the key is unencrypted?

Not yet. You must rule out an agent, another identity, secret-storage integrations, and previously authenticated connections.

**Question 6.** When is changing a passphrase no longer sufficient remediation?

When the private key or usage environment has lost control, evaluate revocation and key pair replacement while addressing related sessions and devices.

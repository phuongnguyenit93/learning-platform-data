# Root login restriction

## 1. Objectives and scope

Restricting root login means controlling the entry paths to the highest administrative privilege on a Linux machine. In Privileged Access Management (PAM), the goal is to identify the person or system requesting privilege, grant only the necessary privilege for an appropriate duration, and retain evidence of how that privilege was used.

After this lesson, you will be able to:

- Distinguish blocking root over SSH, locking the root password, restricting console login, and controlling transitions to root.
- Design an administrative workflow using named personal accounts, controlled privilege elevation, and emergency mechanisms.
- Apply SSH policies in stages, verify effective configuration, and test with new connections.
- Identify dependencies such as backups, automation, bastions, and cloud consoles before making changes.
- Collect audit evidence and remediate configuration drift.

The examples target Linux hosts running OpenSSH and, for service management, systemd. Service names, binary paths, identity integrations, and PAM stacks may vary across distributions. Configuration-changing commands in this lesson are lab exercises or steps for an organizationally approved change plan; they are not a script to run blindly in bulk.

Here we must distinguish two meanings of PAM:

- **Privileged Access Management** is the privileged access governance program covering the entire module.
- **Linux-PAM** is the Pluggable Authentication Modules framework that programs such as login, su, or sshd can integrate with.

Linux-PAM can enforce part of a policy, but it does not by itself provide full JIT approval, vaulting, session recording, and organizational auditing.

## 2. Root is both an identity and a privilege level

The root account typically has UID 0 in the operating system's identity namespace. When assessing risk, do not search only for the username string root: an account with a different name carrying UID 0 must also be accounted for. On systems with containers or user namespaces, UID 0 inside an environment does not necessarily equal root privilege on the host; clearly document the inspection scope.

Root login control focuses on a subject initiating a session or requesting execution under the root identity. It does not mean every UID 0 process must disappear. Some system components still require elevated privileges to start or perform their designed functions.

For example, consider three distinct scenarios:

1. Minh uses a shared SSH key to log in directly as root.
2. Minh logs in with a personal account, then is permitted to run an administrative task via sudo.
3. A system service runs under UID 0 at boot time.

Blocking the first scenario does not automatically eliminate the second or third. Service privilege assessment and sudo scope review must still be performed separately.

### Why restrict direct login?

When multiple people use root with a shared credential, the target host cannot easily tell who made a change. A log entry stating "root logged in" only confirms the target account. Accountability requires linking source identity, access session, approval, and action.

Restricting root login creates a checkpoint before elevated privileges are obtained. Personal accounts can be governed by lifecycle policies, strong authentication, and individual revocation; the elevation step can be tied to task, host, duration, and justification. This benefit is only achieved if shared root is not simply replaced by a shared admin account with unlimited privileges.

## 3. Mapping all entry paths to root privilege

An SSH configuration controls only connections passing through that specific SSH daemon. A system may also have a serial console, hypervisor console, rescue mechanism, centralized management agent, or another SSH daemon.

| Access path | Control point to inspect | What must be proven |
|---|---|---|
| Direct SSH as root | Effective configuration of each sshd | New connections to that listener are denied per policy |
| SSH as user then sudo | Source identity and sudo policy | Only authorized users perform permitted tasks |
| Account switching via su | su's PAM stack and organizational policy | Account switching does not become a path for a shared root password |
| Physical or serial console | login program, PAM stack, console access rights | This path has clear authentication and ownership |
| Cloud or hypervisor console | Management-plane IAM, console opening rights, and rescue procedures | Operations outside SSH remain accountable |
| Backup, deploy, orchestration | Machine identity, credentials, command privileges | Alternative exists before blocking root |
| Rescue or booting from external media | Platform, disk, and emergency procedure protections | Risks outside the running OS are controlled |

A desired administrative flow can be illustrated as follows:

~~~mermaid
flowchart LR
    A[Named user] --> B[Authenticate via management access point]
    B --> C[Personal account on Linux]
    C --> D{Authorized for this task and duration?}
    D -->|Yes| E[Execute required privilege]
    D -->|No| F[Deny and record]
    E --> G[Reconcile approval and session evidence]
~~~

A bastion or PAM gateway does not automatically guarantee the target host accepts access only through it. If a direct network path and another credential remain, users can bypass the checkpoint. Both network paths and host-level authentication mechanisms must be verified.

## 4. Establishing policy before changing configuration

A practical policy should answer the following questions:

- Are regular operators permitted to log in directly as root over SSH?
- After logging in with a personal account, what are they allowed to do and for how long?
- Which automation currently requires root, and who owns its migration?
- When the identity system or PAM gateway fails, who can use the emergency path?
- What evidence is stored, where is it kept, and who can view it?
- Do exceptions have expiration dates and closure plans?

Example policy for an application host group:

> Routine administrative sessions start with a personal account. Direct SSH as root is blocked. Elevated privileges are granted per task and duration. Rescue access goes through a console protected by separate IAM, with approval, logging, and post-use review.

This is a sample design, not a requirement that every system use the same tooling. For standalone hosts, workflows may be simpler; for sensitive infrastructure, approvals, JIT, vaulting, and session monitoring must be integrated.

Do not use the phrase "root is locked" as a policy description. State explicitly "direct SSH as root is denied on which listeners," "what state the root password is in," and "which rescue paths remain permitted."

## 5. SSH control: PermitRootLogin

The core configuration directive for blocking root via OpenSSH is:

~~~text
PermitRootLogin no
~~~

Values to remember:

| Value | Behavior regarding root |
|---|---|
| yes | Permits root login if other checks pass |
| prohibit-password | Blocks password and keyboard-interactive for root; may still allow public keys |
| forced-commands-only | Permits only public-key authentication with a configured forced command |
| no | Disallows root login over SSH |

These values and scopes are described in [OpenSSH's PermitRootLogin documentation](https://man.openbsd.org/sshd_config.5#PermitRootLogin).

Therefore, prohibit-password does not satisfy a requirement to "forbid direct SSH as root." An old private key, a key distribution mechanism, or a still-trusted SSH certificate can remain a valid authentication path if host policy allows it.

Do not assume changing PasswordAuthentication to no suffices for root restriction. That is an authentication method setting that may affect all users within the configuration scope. Root login policy should be expressed directly via PermitRootLogin and verified in context.

### On-disk configuration vs. effective configuration

Before editing, determine which file the daemon uses, which Includes exist, and which Match blocks apply. Do not find one line and stop investigating.

OpenSSH generally uses the first value encountered for an option; Match blocks applied conditionally can alter outcomes compared to the global section. Therefore, do not rely on a "append at the end to override" rule. See [configuration rules](https://man.openbsd.org/sshd_config.5#DESCRIPTION) and [Match](https://man.openbsd.org/sshd_config.5#Match).

Common deployment mistakes:

- Editing the default file while the service runs with a different configuration file.
- Adding a drop-in file that is not covered by an Include directive.
- Placing a directive inside an unexpected Match block.
- Checking the global result while missing source-address exceptions.
- Checking only port 22 while another administrative listener exists.
- Editing a file manually only to have it overwritten by configuration management or machine reprovisioning.

Changes must be made in the system's configuration management source and verified in live state after deployment.

## 6. Pre-change checks

### 6.1. Verify the alternative administrative path

Create or provision a named account via the organization's identity management mechanism. Then test from a new connection, not merely from an already open root session:

~~~bash
ssh alice@linux-lab.example
id
sudo -l
~~~

`sudo -l` shows the privileges granted to the account. If lab policy permits running id as root, you can test:

~~~bash
sudo /usr/bin/id -u
~~~

Output 0 confirms the command ran with effective UID 0. It does not prove the account has least privilege or that every elevation action is fully logged. Do not grant ALL just to make a test pass; pick a test action already allowed by policy.

For JIT access, test before granting, during the active window, and after revocation. For MFA or bastion-mediated authentication, test the exact workflow operators actually use.

### 6.2. Inventory identities and password status

The following read-only commands are useful on a Linux lab host:

~~~bash
getent passwd root

getent passwd | awk -F: '$3 == 0 { print $1 ":" $3 ":" $6 ":" $7 }'

sudo passwd -S root
~~~

The awk command prints only the name, UID, home, and shell of UID 0 entries returned by getent. With identity systems that do not support full enumeration, this output is only a partial inventory; reconcile against the identity management source.

Do not export the full `/etc/shadow` into tickets or evidence logs. The goal is to know control status, not leak password hashes.

### 6.3. Inventory operational dependencies

List jobs using `root@host`, configuration management tools, backup tasks, and support channels. Each dependency needs an owner, an alternative plan, and a verification test run.

A currently succeeding backup job is not sufficient reason to keep root SSH indefinitely. Conversely, blocking it abruptly without knowing how it restores data can cause an outage. Migrate to a machine identity and appropriate privilege scope, test both backup and restore, and only then close the old path.

### 6.4. Prepare a recovery plan

Keep a valid administrative session open during changes while also verifying an independent console or rescue path. One open terminal tab does not replace a recovery plan: it can be lost if the network drops, the session expires, or sudo rights expire.

Before blocking root SSH, know who can access the emergency path, whether required credentials can be retrieved, and what evidence will be logged when used.

## 7. Controlled SSH change procedure

### Step 1: Select a test machine and record baseline state

Start with a lab host or a representative canary host. Record host identity, listeners, actual config files, config source, operator, and change ticket ID.

On systemd systems, inspect service properties to help confirm how it launches:

~~~bash
systemctl show -p FragmentPath -p ExecStart sshd.service
~~~

If your distribution uses `ssh.service`, substitute that name. Illustrative unit names or paths do not prove every Linux system is identical.

Back up the actual config files being modified per organizational procedure, including relevant drop-ins. Restrict access to backup copies. Do not bundle server private keys into change evidence unless required by key management procedures.

### Step 2: Edit the proper configuration source

In the appropriate global section of the configuration used by the daemon, set:

~~~text
PermitRootLogin no
~~~

If the system is managed by configuration management or image templates, implement the change at that source. Manual edits can only be tracked temporary measures; without updating the source, subsequent rebuilds or syncs may reopen root access.

Do not bundle MFA, password, SSH port, and PAM stack changes into the same experiment just to "harden everything." Scoped changes help pinpoint root causes if tests fail.

### Step 3: Validate syntax

Example using common paths:

~~~bash
sudo /usr/sbin/sshd -t -f /etc/ssh/sshd_config
~~~

No output and exit code 0 indicate typical success. If errors appear, halt rollout and fix the configuration. Do not reload and look for errors afterward.

### Step 4: Check effective configuration per connection context

~~~bash
sudo /usr/sbin/sshd -T -f /etc/ssh/sshd_config \
  -C user=root,host=bastion.example,addr=192.0.2.10,laddr=192.0.2.20,lport=22
~~~

Here:

- `addr` is the source address seen by the target host.
- `host` is the resolved source name used for the test context, not the target hostname.
- `laddr` and `lport` are the local address and port of the listener.
- `192.0.2.x` addresses and `example` names are illustrative only; replace with deployment context.

Look for `permitrootlogin` in the output; expect `no` for every context that should be blocked. Repeat for relevant sources, listeners, or Match conditions. When connecting through a bastion, the target host may see the bastion's IP rather than the laptop's IP.

Option `-t` checks configuration and host keys; `-T` prints effective configuration, while `-C` provides context for evaluating Match blocks. These check on-disk configuration, not whether the running daemon has already loaded the changes. See [the sshd command manual](https://github.com/openssh/openssh-portable/blob/master/sshd.8).

### Step 5: Reload the service appropriately

Once checks pass, use the reload mechanism supported by the system's unit. For example, pick the right one of the two common service names:

~~~bash
sudo systemctl reload sshd.service
~~~

or:

~~~bash
sudo systemctl reload ssh.service
~~~

Verify the result and service status. If the unit does not support reload, execute the tested method for that distribution as planned in the change, rather than arbitrarily substituting restart with reload on a remotely accessed machine.

Keep the old session until a new administrative connection succeeds. An existing session remaining active is not a sign of policy failure: restricting new logins does not automatically terminate all existing sessions.

## 8. Behavioral testing with new connections

Both positive and negative tests are needed. Seeing root denied is insufficient if valid users are also locked out at the same time.

### 8.1. Testing personal accounts

From the test client, open a fresh connection, avoiding reuse of existing SSH multiplexed connections:

~~~bash
ssh -o ControlMaster=no -o ControlPath=none alice@linux-lab.example
~~~

Verify identity, permitted administrative tasks, and logs. If the system includes an approval step, go through it just as in real operations. Do not use a test account with broader privileges than production accounts and treat it as representative.

### 8.2. Testing root over SSH

In a lab with a test root key known to work prior to the change, you can run:

~~~bash
ssh -o ControlMaster=no -o ControlPath=none \
  -o BatchMode=yes -o ConnectTimeout=5 \
  -o IdentitiesOnly=yes -i ~/.ssh/pam_lab_root \
  root@linux-lab.example true
~~~

The expectation after the change is that `true` cannot be executed as root. Use only the test key provisioned for the lab; never create a new root path in production for testing convenience.

A single failure with the wrong key does not prove root restriction works. Combine effective configuration, reload status, reaching the right listener, and target host logs. Also distinguish network errors, host key issues, authentication mechanisms, and account policy errors. A `Permission denied` message on the client may not suffice to determine the root cause.

When testing password or keyboard-interactive methods, perform a controlled number of attempts per plan to avoid locking accounts or triggering unexpected automated responses. Never record passwords in command lines, tickets, or screenshots.

### 8.3. Acceptance matrix

| Scenario | Expected outcome |
|---|---|
| Valid personal account enters approved admin channel | Login succeeds |
| Authorized user performs granted task | Succeeds with linked evidence |
| User lacks permission for that task | Denied |
| Root opens a new SSH connection to in-scope listener | Denied |
| Job migrated off direct root | Functions properly under new identity |
| Emergency path tested per procedure | Usable when authorized and logged |
| Configuration synced or host rebuilt | Policy remains in effect |

Do not close a change solely with a screenshot of the `PermitRootLogin no` line. The matrix above tests both security effect and operational continuity.

## 9. Locking the root password has a different scope

The following command locks root's password:

~~~bash
sudo passwd -l root
~~~

According to [shadow-utils passwd documentation](https://www.man7.org/linux/man-pages/man1/passwd.1.html), locking a password does not disable the entire account; another token such as an SSH key can still serve as a login path. Actual behavior also depends on the service and system account policies.

Therefore, password status `L` does not replace `PermitRootLogin no` and connection testing. Nor is it a general mechanism to block sudo-granted commands from running as root.

Before locking the root password, assess impacts on console access, rescue procedures, and operational tools relying on that password. A host whose root password is already locked by design may require no further action.

Avoid these practices:

- Using `passwd -d` to "disable root": this deletes the password, which differs from locking it.
- Expiring the root account system-wide without understanding impacts on per-service account checks.
- Changing root's shell to `nologin` and assuming all UID 0 paths are resolved.
- Deleting or changing root's UID merely to pass an audit check.

Root is foundational to many system workflows. Blocking one login vector should be enforced on that specific access vector, with impact testing and a recovery plan.

## 10. Console, su, and Linux-PAM

### Console is a separate surface

SSH policy does not apply directly to console logins. A machine with root SSH blocked can still allow root at the console if the login program and corresponding PAM stack allow it.

Linux-PAM includes `pam_securetty` to restrict root by terminal device. This mechanism only matters if the application calls the module and passes appropriate terminal information; an `/etc/securetty` file does not create a host-wide policy on its own. See [pam_securetty documentation](https://www.man7.org/linux/man-pages/man8/pam_securetty.8.html).

Do not empty `/etc/securetty` and declare all root logins blocked. Evaluate the actual PAM stack, module applicability, and consoles permitted by the system. Cloud consoles may introduce other access vectors at the platform layer; test end-to-end.

### su and sudo do not share the same policy as SSH

After entering the host with a personal account, a user may request identity switching or privilege elevation. `PermitRootLogin no` is not a rule forbidding `su` or `sudo`.

In an accountable design:

- Favor task-based privileges granted to personal identities.
- Restrict distributing a shared root password to operators.
- Manage `su` and `sudo` policies in controlled configuration sources.
- Audit privileges capable of opening shells or modifying authorization mechanisms.

If everyone has unrestricted `sudo` and routinely opens long-lived root shells, the system still requires proper lifecycle controls and monitoring. Blocking root SSH improves the entry point, but does not achieve least privilege by itself.

Do not modify a shared PAM stack to deny all requests targeting root without analyzing every application using that stack. A change intended only for login could break privilege elevation or recovery workflows. Never disable `UsePAM` just to bypass a login error: doing so can alter designed account, session, or MFA checks.

## 11. Automation and bounded exceptions

A common case is a backup tool logging in as root via SSH key. Before blocking it, operations must determine what functions genuinely require privilege: reading restricted files, creating snapshots, or restoring into system directories.

Migration options include a dedicated service account, vault-managed credentials, or short-lived certificates, paired with task-specific privileges. Privileges must cover restore testing too, not just making daily backup jobs report green.

If a legacy system cannot migrate immediately, an exception needs:

| Governance field | Example required content |
|---|---|
| Justification | Which technical dependency cannot yet be replaced |
| Owner | Team accountable for functionality and risk |
| Scope | Which hosts, source addresses, and identities |
| Compensating controls | Network, command, credential, and monitoring limits |
| Expiration | Expiry date and re-review milestone |
| Closure plan | Plan, criteria, and sign-off approver |

`forced-commands-only` is a specific restricted mode, not equivalent to forbidding root SSH. The forced command still runs with the target account's privileges; evaluating the wrapper, inputs, and other connection channels is a design requiring separate testing. Never cite a mode name as proof that the solution minimizes all privileges.

For break-glass, favor a pre-prepared path independent of components that might fail. Never keep an unowned root key as a "backup." Emergency credentials must have retrieval workflows, usage alerts, post-use revocation or rotation, and event reviews.

## 12. Monitoring, evidence, and drift detection

Every change should leave enough information for someone else to re-verify without receiving secret credentials.

A useful evidence record includes:

- List of in-scope hosts, listeners, and configuration versions.
- Syntax check and effective configuration outputs across critical contexts.
- Service reload results, timestamp, and operator.
- Test results for valid accounts, blocked root, and elevation tasks.
- Status of automation dependencies and emergency paths.
- Active exceptions, owners, and end dates.

Depending on the system, authentication events may live in the journal, `/var/log/auth.log`, or `/var/log/secure`. For example, when the service logs to the journal under the `sshd` unit:

~~~bash
sudo journalctl -u sshd.service --since "15 minutes ago" --no-pager
~~~

Use the actual unit name and timeframe; do not treat empty output as proof that no events occurred. Some distributions or configurations route logs elsewhere.

During investigations, correlate timestamp, target host, source address, target account, source identity at the PAM gateway, and session or request IDs. Sudo logs show privilege execution requests; shell history is not a reliable audit trail and does not replace session recording.

Signals to monitor across the environment:

1. Successful root SSH authentication on a host where it should be blocked.
2. Effective configuration drifting away from policy values.
3. Appearance of unapproved UID 0 accounts.
4. Unplanned changes to administrative credential trust sources.
5. Break-glass credential usage without a corresponding management event.

Repeated failed root SSH attempts from an unknown source should be analyzed alongside other indicators. Never conclude a host is compromised solely from seeing "root" in a failed log line; equally, never ignore one success simply because most attempts were blocked.

A host compromised with root privileges can have its local configurations or logs tampered with. Forwarding logs centrally and protecting configuration management privileges helps preserve evidence, though it does not turn root restriction into a defense against all post-compromise actions.

## 13. Diagnostics and recovery

| Symptom | Investigation direction |
|---|---|
| File has `PermitRootLogin no` yet root still gets in | Verify right host, listener, daemon, config file, Match blocks, and reload status |
| Root "still works" in an old terminal | Is it an old session or a new SSH connection; is sudo elevating to it |
| Personal accounts also cannot log in | Check auth logs, identity status, keys, MFA, PAM, and out-of-scope changes |
| Config was right then reverted | Sync tooling, images, cloud initialization, or startup scripts |
| Backups fail after the change | Is the job still using direct root; were replacement identity and privileges tested |
| Locked password yet SSH keys still work | Distinguish password token from login mechanisms and check actual account |
| Console unusable during an incident | Check platform-layer IAM, rescue credentials, and console PAM/login stack |

If rollback is needed, use the prepared session or rescue path to restore the exact config files from the change. Validate syntax before reloading and test connections afterward. If using configuration management, revert at the management source so state is not pushed back.

Never make `PermitRootLogin yes` the reflex rollback for every failure. For example, a personal account missing an SSH key does not mean opening root SSH network-wide. Identify the error and execute the prepared recovery plan. If an emergency exception must be activated, record scope, duration, and verify closure afterward.

Retain evidence of failed changes and rollbacks for root-cause analysis. Scrubbing error trails from tickets makes the next rollout harder to execute safely.

## 14. Operational scenario: replacing root SSH in an application fleet

A team has 20 Linux hosts. Staff use a shared root SSH key. A nightly backup job also uses that key. The team wants to enable `PermitRootLogin no` across all hosts immediately.

The issue is not merely SSH config. The shared credential serves both humans and machines; changing policy everywhere at once may break jobs and leave operators without a fix path.

A sound plan:

1. Separate human identities from the backup job; define clear ownership for each access path.
2. Provision personal accounts, policy-compliant authentication, and privileges for required operational tasks.
3. Build a backup design using a dedicated machine identity, testing both backup and restore on a representative host.
4. Verify protected consoles and confirm on-call staff can use emergency workflows.
5. Block root SSH on a canary host, run the acceptance matrix, and monitor dependent jobs.
6. Roll out by host group, recording results per host.
7. Revoke unnecessary shared credentials per key management procedures.
8. Update baseline configuration, monitor drift, and close all temporary exceptions.

Plan success is measured by actual access paths, operational function, and identity evidence. A metric like "20/20 files edited" does not fully describe the outcome.

## 15. Practical exercise and self-assessment criteria

Use a VM with OpenSSH, a personal administrative account, and console access. Do not use a single environment with no recovery path.

### Tasks

1. Document all paths that can lead to root on the VM, including SSH, sudo, su, and console.
2. Read root password status without collecting hashes; list visible UID 0 entries.
3. Verify the personal account logs in and performs exact permitted tasks.
4. Identify the config file and relevant Match contexts; record baseline state.
5. Configure the root SSH restriction policy, check syntax, and check effective configuration.
6. Reload using the VM's service mechanism, then test using new connections.
7. Record positive results, negative results, corresponding logs, and test limitations.
8. Practice rolling back per plan, then reapply the policy if that is the lab's final target.

### Comprehension check questions

**Root password is locked, but SSH policy is `prohibit-password`. Is that sufficient evidence that root SSH is forbidden?**

No. You must inspect which other methods remain allowed, account configuration, and actual behavior. These two controls do not express the same requirement as `PermitRootLogin no`.

**Root cannot open a new SSH session, yet `sudo id -u` returns 0. Is there a contradiction?**

No. One control blocks direct login, while the other test demonstrates a command authorized to execute as root. Sudo scope must be evaluated separately.

**Why is a single failed root login insufficient for acceptance?**

The wrong key, wrong listener, or an unreachable host may have been used. Verify context, active config state, and logs, while also verifying valid users can still work.

**Why is break-glass still needed when personal accounts and MFA are already in place?**

Identity systems, MFA, or management network paths can fail. A prepared emergency path enables recovery while preserving ownership, usage bounds, and evidence.

### Lab completion criteria

You can explain precisely which paths are blocked, which remain allowed, and why. Effective configuration satisfies policy on in-scope listeners; fresh tests show direct root is denied, valid accounts operate, and privilege elevation complies with requirements. Dependencies have owners, recovery paths are tested, and evidence contains no secret credentials.

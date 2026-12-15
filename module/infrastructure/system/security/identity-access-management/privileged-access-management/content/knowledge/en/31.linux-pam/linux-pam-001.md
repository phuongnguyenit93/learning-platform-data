# sudo policy

## 1. Objectives and scope

`sudo` allows an authenticated identity to execute a command as another identity, typically `root`, according to a configured policy. In privileged access management, the value of `sudo` lies not in "being able to run administrative commands," but in the ability to restrict **who can do what, on which machine, as which identity, under what conditions, and leaving what evidence**.

After this lesson, you will be able to:

- Translate an operational need into a narrowly scoped `sudoers` rule.
- Analyze the command path, arguments, and the files that a privileged command uses.
- Distinguish user authentication, execution authorization, and grant duration.
- Validate syntax, test effective privileges, and prepare for safe privilege revocation.
- Link `sudo` events to tickets, access sessions, and evidence for auditing.

The "Linux PAM" chapter belongs to the Privileged Access Management module. Do not confuse this scope with Linux **Pluggable Authentication Modules**, which is also commonly abbreviated as PAM. `sudo` can integrate with the operating system's PAM authentication mechanism, but command-authorization policies in this lesson are primarily expressed using `sudoers`. Successful authentication does not automatically mean permission to run every command.

The examples assume a Linux environment with `sudo`, `visudo`, and `systemd`. Binary paths, logging configurations, and policy sources may differ across systems. The examples serve as design documentation and lab exercises; they are not commands already executed on target machines.

## 2. From business requirement to privilege boundary

A request such as "give the operations team sudo access for incident response" is insufficient for designing a policy. You must clarify which operations actually require privilege.

Example of a valid requirement:

> Members of the Orders operations team may restart only the orders-api service on approved production hosts, using personal accounts, after authentication and with a change ticket.

Breaking down the requirement:

| Component | Decision to express |
| --- | --- |
| Subject | Personal accounts belonging to the `orders-ops` group |
| Asset scope | Production Orders hosts added to the managed inventory |
| Operation | Restart `orders-api.service` only |
| Target identity | `root`, because a systemd system service requires administrative privilege |
| Authentication | Password required per the system's authentication policy |
| Duration | Membership or entitlement granted and revoked according to workflow |
| Evidence | Actor, host, command, timestamp, result, and related ticket |

Do not turn the requirement above into `sudo ALL` just because an operator might encounter an unexpected situation. Emergency needs require a separate break-glass flow with approval and post-action review.

A good rule must satisfy both conditions:

1. Allow the exact task to be completed.
2. Provide no additional path to modify data, execute programs, or change configurations outside that task.

The second condition is usually harder than writing the syntax.

## 3. Core components of sudoers

General form of a user specification:

```sudoers
user_list host_list = (runas_list) tags: command_list
```

Simple example:

```sudoers
alice orders-prod-01 = (root) PASSWD: /usr/bin/systemctl restart orders-api.service
```

Interpretation:

- `alice`: the identity invoking `sudo`.
- `orders-prod-01`: the host on which the rule is effective, according to how `sudo` determines the hostname on that system.
- `(root)`: the identity running the command, not the caller.
- `PASSWD:`: the command is subject to an authentication requirement; caching mechanisms and exceptions must still be evaluated alongside the effective configuration.
- Final part: program path and allowed argument list.

The `%` prefix is commonly used to specify an operating system group:

```sudoers
%orders-ops orders-prod-01 = (root) PASSWD: /usr/bin/systemctl restart orders-api.service
```

Group-based rules help manage privileges through the identity lifecycle. However, if a group contains departed accounts, unintended nested groups, or membership is not updated promptly, the policy still grants privileges to the wrong people.

### 3.1. Aliases help express intent

```sudoers
User_Alias ORDERS_OPERATORS = %orders-ops
Cmnd_Alias ORDERS_RESTART = /usr/bin/systemctl restart orders-api.service

ORDERS_OPERATORS orders-prod-01 = (root) PASSWD: ORDERS_RESTART
```

An alias is a representative name for a set, not a new security isolation boundary. An alias named `SAFE_COMMANDS` that contains an interpreter or shell can still grant very broad privileges.

When an alias is shared across multiple files or policy sources, modifying the alias can affect multiple user groups. Reviews must inspect both where it is declared and where it is referenced.

### 3.2. Runas must match the actual need

`(root)` restricts the target identity to root in that rule. If a task only needs to run under a service account, evaluate using the service account instead of root.

Example of a controlled internal reporting program:

```sudoers
%orders-report orders-prod-01 = (orders-report) PASSWD: /usr/local/libexec/orders-report
```

This example is only appropriate if the program is truly designed securely: it does not execute arbitrary commands, does not accept arbitrary paths, does not load code from locations writable by the caller, and does not expose data outside the reporting scope.

A service account may be able to read secrets, access databases, or call sensitive APIs. Running as a service account is still a privileged action that requires control and logging.

### 3.3. Host matching does not replace deployment management

In large infrastructure, policies may come from local files, centralized configuration, or an identity service. Having a host name on a line does not prove the file was deployed to the right machine.

Verify how hosts are identified, how policies are distributed, and what effective privileges exist on the actual machine. Do not assume short hostnames, FQDNs, and DNS aliases are always handled identically.

## 4. Distinguishing command paths and arguments

Restricting the binary does not necessarily restrict the task.

The following two rules have very different scopes:

```sudoers
%orders-ops orders-prod-01 = (root) /usr/bin/systemctl
```

```sudoers
%orders-ops orders-prod-01 = (root) /usr/bin/systemctl restart orders-api.service
```

In standard declarations, specifying only the command path without specifying arguments allows the user to pass arbitrary arguments to that command. With `systemctl`, this is far broader than restarting one service.

The second rule describes a specific argument string. It must be tested with the exact version of `sudo` and policy distribution mechanism used in your environment.

Practical principles:

- Confirm the actual binary path on the managed host.
- Use absolute paths in policies and test cases.
- Explicitly list approved command and argument combinations.
- Do not use wildcards merely to reduce the number of configuration lines.
- When a command requires no arguments, `sudoers` supports the empty argument `""`; distinguish this from omitting the arguments section.

Example syntax restricting a program to take no arguments:

```sudoers
%orders-report orders-prod-01 = (orders-report) /usr/local/libexec/orders-health ""
```

This illustrative command must still be inspected for internal behavior and file ownership.

### 4.1. Wildcards easily expand scope unexpectedly

A pattern like `/usr/bin/systemctl restart *` allows choosing multiple services, rather than only the service the team is responsible for. For many other types of commands, wildcards in the argument section can also match whitespace or multiple arguments in ways the policy author did not anticipate.

Do not assume wildcards in a policy behave identically to how a shell splits individual arguments. Design test cases for the full command line.

If your environment uses regular expressions or advanced matching features, confirm the version and semantics before using them. An expression that looks tight can still be flawed in anchoring or argument handling.

### 4.2. Do not build a broad allowlist and patch it with a denylist

The mindset of "allow every command, except a few dangerous ones" is difficult to control. Many programs can invoke other programs, modify configuration files, or perform equivalent tasks via another path.

Start from the set of operations required for the job and add each evaluated operation individually. Do not treat a negation rule as sufficient revocation for broad privileges granted from another source.

## 5. Evaluating the effective privilege of allowed commands

An allowlist is only trustworthy when both the program and the inputs that can influence the program are controlled.

### 5.1. Shells, interpreters, and interactive tools

Granting permission to run a shell as root practically hands over a root execution environment. Interpreters, text editors, and tools capable of running subcommands or loading plugins can provide a similar scope.

A "view-only" tool may invoke a pager. A pager or editor may provide functionality to open other files or run commands. Therefore, the fact that a binary looks read-only is insufficient to conclude the privilege is read-only.

Minimum evaluation:

- Does it have a shell escape or ability to invoke external programs?
- Does it load configurations from a user's directory?
- Does it support plugins or scripts?
- Can it write arbitrary files or change output paths?
- Can it leak secrets through output or error messages?

Do not treat options like `NOEXEC` as a complete sandbox. They have implementation limitations and do not replace command scope design.

### 5.2. A restart command can still lead to privileged code execution

Suppose a user is only allowed to restart `orders-api.service`, but can modify one of the following components:

- The unit file or a systemd drop-in.
- A script invoked by `ExecStart`.
- An environment file containing values used to select an executable or module.
- A binary, library, or plugin loaded by the service.
- A parent directory that can be replaced or modified in a way that affects path resolution.

When the service restarts, the modified content may execute under the service's identity—even root if the service is configured that way.

Therefore, policy reviews must inspect the operation's dependency chain. Checking only the owner of `/usr/bin/systemctl` is not enough.

```text
Operator
    |
    | sudo: restart orders-api only
    v
systemctl -> unit/drop-in -> script/binary -> config and dependencies
                              |
                              v
                   Service execution identity
```

The decisive question is: **can the privileged user control something that the privileged command will trust and use?**

### 5.3. Wrappers do not automatically become safe

When a task requires complex logic, a narrow wrapper can be built instead of permitting a general-purpose administrative tool. A wrapper must:

- Have a managed owner and release process.
- Reject arguments outside the allowed set.
- Use fixed paths for invoked programs.
- Not concatenate inputs into a shell command string.
- Not trust configuration files or directories writable by the caller.
- Handle symlinks, temporary files, and errors securely by design.
- Record results without leaking secrets.

If a wrapper simply passes raw user input strings into a shell as root, it does not narrow privileges.

## 6. Sample policy for a restart operation

Assumptions:

- The machine has verified host matching as `orders-prod-01`.
- Members of `orders-ops` use personal accounts.
- The `systemctl` path on the host is `/usr/bin/systemctl`.
- The service, drop-ins, executable, and dependencies have had ownership reviewed.
- The requirement is to restart strictly `orders-api.service`.
- Membership is time-bound and managed outside the sudoers file.

Illustrative content for `/etc/sudoers.d/orders-ops`:

```sudoers
User_Alias ORDERS_OPERATORS = %orders-ops
Cmnd_Alias ORDERS_RESTART = /usr/bin/systemctl restart orders-api.service

Defaults:ORDERS_OPERATORS timestamp_timeout=0

ORDERS_OPERATORS orders-prod-01 = (root) PASSWD: ORDERS_RESTART
```

Meaning of the choices:

- The group gathers people who share the same operational need.
- The host restricts where the rule applies per the verified matching mechanism.
- The target identity is root, not an arbitrary list of accounts.
- The command and arguments are explicitly listed.
- `PASSWD` sets an authentication requirement for this command specification.
- `timestamp_timeout=0` requires re-authentication for each invocation requiring authentication, rather than relying on the usual cache window.

`Defaults:ORDERS_OPERATORS` applies per user in the alias; it may affect other sudo invocations by the same users, not only the restart command alias. Its impact must be evaluated when merged with the existing configuration.

This sample does not automatically:

- Verify an approved ticket.
- Ensure the identity used MFA.
- Automatically expire operator membership.
- Record all activity inside an interactive session.
- Remove broad privileges already existing from another group or policy source.

Those requirements need corresponding mechanisms and integration testing.

## 7. Execution environment, authentication, and automation

### 7.1. The environment is part of the trust boundary

Environment variables can influence executable selection, library loading, configuration selection, or program behavior. In an appropriate baseline, you generally need to review:

| Setting/mechanism | Purpose | Considerations |
| --- | --- | --- |
| `env_reset` | Reduce the environment passed to privileged commands | Does not automatically protect every application from user-controlled config |
| `secure_path` | Use an administrator-defined PATH | Does not make a script calling arbitrary paths safe |
| `env_keep` | Preserve truly necessary variables | Each kept variable needs justification and impact assessment |
| `SETENV` | Allow environment control within the granted scope | Can broaden privileges; do not enable out of habit |
| `use_pty` | Run commands through a pseudo-terminal in appropriate cases | Does not equate to complete I/O storage or session recording |

Do not copy a global `Defaults` block into production without checking the current baseline and impact on automation. A well-intentioned security change can still break operational workflows if untested.

### 7.2. PASSWD, NOPASSWD, and authentication caching

`PASSWD` and `NOPASSWD` control the authentication requirement in the policy; they do not determine whether the granted command is broad or narrow. An overly broad command with `PASSWD` is still overly broad once the user authenticates.

Under typical defaults, sudo authenticates the caller using the caller's own credentials. System options can change this behavior, so verify the actual configuration rather than assuming a root password prompt.

`NOPASSWD` may be necessary for a clearly designed automated task. When used, it requires at a minimum:

- A dedicated automation identity with a specific owner.
- Narrow command and arguments.
- Credentials or identification mechanisms that are managed, rotated, and revoked.
- No arbitrary login paths beyond automation needs.
- Logging and alerting for behavior deviating from baseline.

Do not fix a failing automated job by adding `NOPASSWD: ALL`.

### 7.3. Non-interactive mode is not an independent privilege test

`sudo -n` requests not to prompt for a password. A command may be permitted by policy yet still fail with `-n` because it requires authentication and has no suitable credential cache.

Therefore, distinguish among:

- The policy does not grant the command line.
- The policy grants it, but requires authentication.
- Authentication failed.
- The command was executed by sudo, but the command itself returned an error.

Each failure type has a different remediation path.

## 8. Deployment and syntax validation

Use `visudo` to edit and validate sudoers configurations. Do not use a regular editor to modify production files and hope sudo can parse them.

The deployment process should include:

1. A ticket describing the task, target group, and in-scope assets.
2. Review of policy contents and command dependencies.
3. Syntax validation before installation.
4. Deployment via a configuration management mechanism with change history.
5. Verification of the combined configuration on the target host.
6. Testing with a representative identity.
7. Evidence retention, monitoring, and tracking of revocation deadlines.

In a lab, an administrator who already has bootstrap privileges can use:

```bash
visudo -f /root/orders-ops.sudoers
visudo -cf /root/orders-ops.sudoers
install -o root -g root -m 0440 /root/orders-ops.sudoers /etc/sudoers.d/orders-ops
visudo -c
```

These are steps for an administrative account with appropriate existing privileges, not commands granted to the `orders-ops` group. The sample file declares the aliases it uses so it can be checked standalone in the example.

Points to note:

- A single file parsing cleanly does not prove the combined configuration is valid.
- Confirm that the main file includes the corresponding directory and that the filename is processed by the include mechanism.
- Avoid fragment names containing dots or backup suffixes in standard `includedir` mechanisms, as such names may be ignored.
- Ownership and permissions must meet distribution and system policy requirements.
- Policies from LDAP/SSSD or other centralized sources are not fully checked merely by reading a local fragment.
- Before changes that might affect administrative access, prepare a controlled and verified recovery channel.

Do not close your existing administrative channel before successfully testing via a new session. The recovery channel must still have an owner, access control, and logging; do not create an unaudited shared root account as a fallback.

## 9. Testing effective privileges

Syntax checking answers "can the file be parsed validly?". Effective privilege testing answers "what can this identity actually do on this machine?".

### 9.1. Checking from a granted account

In a new session of a representative user:

```bash
id
sudo -l
```

`id` verifies the groups seen by the current session. Membership changes in an identity source may not yet appear in old sessions or in system caches.

`sudo -l` displays the privileges published by the effective policy for the user on that machine. If the output still shows a broad rule like permission to run all commands, the newly added narrow fragment has not achieved least privilege.

An administrator authorized to check on behalf of a user can run:

```bash
sudo -l -U alice
```

This command requires appropriate privileges. Do not give users privileges to arbitrarily inspect other accounts.

### 9.2. Test case matrix

| Test case | Expected result | Purpose |
| --- | --- | --- |
| Valid member runs exact granted restart command | Allowed after required authentication | Confirm happy path |
| Valid member requests restart of another service | Denied | Check service scope |
| Valid member adds a second service to the command line | Denied | Check argument restrictions |
| Valid member requests a shell as root | Denied unless another grant exists | Detect leftover broad privileges |
| Non-member requests the same command | Denied | Check subject scope |
| Revoked user, in a new session after cache handling per design | Denied | Confirm revocation |
| User on an out-of-scope host | Does not receive this grant | Check host scope and deployment |
| Command denied by sudo | Corresponding evidence appears in logs | Check event observability |

List mode can be used to test a command line without executing it:

```bash
sudo -l -- /usr/bin/systemctl restart orders-api.service
sudo -l -- /usr/bin/systemctl restart sshd.service
sudo -l -- /usr/bin/systemctl restart orders-api.service sshd.service
```

List mode is useful for policy checks, but does not replace execution in a lab: it does not prove the service restarts successfully or that runtime logs are complete.

Execute restart test cases only in a lab or within an approved change, as restarting may disrupt the service:

```bash
sudo -k
sudo -- /usr/bin/systemctl restart orders-api.service
```

`sudo -k` invalidates the authentication timestamp within the scope affected by that command per configuration. It does not revoke membership, remove policy grants, or terminate an already running privileged process.

After the test case, check service status using provisioned observability mechanisms. Do not add general-purpose administrative privileges just for convenience when viewing results.

### 9.3. Distinguishing command failures from authorization failures

If sudo permits calling `systemctl` but the service does not exist, that may be an operational error of the command. If the user does not belong to the group seen by the session, it may be a membership or caching issue. If the command line does not match policy, inspect the path and arguments.

Do not broaden the policy before identifying which layer caused the failure. Collect sanitized messages, effective privileges, session identity, and corresponding log events.

## 10. Connecting to JIT and approval workflows

A static sudoers file generally describes privileges in the current configuration; it does not operate an entire Just-in-Time workflow by itself.

A JIT flow can be organized as follows:

```text
Request with ticket
    -> Approval of right person and scope
    -> Grant time-bound entitlement/membership
    -> Refresh session or obtain privilege per designed mechanism
    -> Execute restricted sudo command
    -> Expiration and entitlement revocation
    -> Verify effective privileges, reconcile logs
```

Points that must be clearly decided:

- Does the duration start at approval time or when the user activates access?
- Upon expiration, how are membership and caches handled?
- Does an old session still retain group information?
- If the grant workflow succeeds but the audit logging step fails, how is that handled?
- Who is accountable if revocation fails?
- How will an already running privileged process be handled?

Removing a rule or deleting membership primarily affects subsequent authorization decisions. It does not automatically stop a shell, service, job, or process that has already started. Therefore, avoid granting a root shell when the need is only a brief operation.

MFA, ticket approval, and command allowlists are layers with distinct functions. Do not treat the presence of one layer as proof that the remaining layers have been enforced.

## 11. Logging and audit evidence

To reconstruct a privileged activity, you must be able to link at least:

- Source identity and authentication source.
- Target host, timestamp, and relevant session information.
- Target identity used to run the command.
- Requested command line.
- Allow or deny decision.
- Execution outcome when collected by the system.
- Ticket/approval and granted entitlement.
- Policy version effective at that time.

Do not assume local logs always capture exit statuses or every subcommand of a program. Logging configuration, versions, and collection mechanisms determine what evidence is available. If specific information is needed, configure and test for that event.

Depending on the platform, logs may go to the journal, syslog, or a centralized logging service. Determine the log destination from actual configuration; do not assume every Linux distribution uses the same file.

### 11.1. Command logs vs. session logs

An event showing a user was allowed to run a shell does not fully show everything they did inside that shell. Similarly, a command may invoke other programs that the initial command log does not fully describe.

If risk requires I/O logging or session recording, additionally design:

- Types of input/output to record.
- How recordings correlate with sudo events.
- Forwarding and storing logs off the target host.
- Read permissions on recordings, retention periods, and tamper resistance.
- Impact when the log destination is unavailable.
- Protection for passwords, tokens, and sensitive data that might appear in recordings.

Do not pass secrets via command arguments for "automation convenience"; command lines can appear in logs and process observation tools.

### 11.2. Periodic review evidence

A review should reconcile:

| Source | Question |
| --- | --- |
| Effective policy | What privileges are currently granted? |
| Group/entitlement list | Who actually receives the privileges? |
| Usage history | Were privileges used, and used for the intended purpose? |
| Asset inventory | Are hosts, services, and owners still accurate? |
| Tickets and exceptions | Is the justification for the grant still valid? |
| Revocation results | Have expired privileges actually lost effectiveness? |

"Not seen in logs" is only a signal to investigate or narrow privileges. Before concluding, confirm whether the log source is complete and within its retention window.

## 12. Common design mistakes

### 12.1. Granting full privileges via a general operations group

A user belongs to both `orders-ops` and an administrative group with broad sudo access. Even though the Orders policy is very narrow, effective privileges remain broad.

Remediation: inventory all privilege-granting sources and run `sudo -l` on representative identities. Separate application operations roles from platform administration roles.

### 12.2. Granting write access to a script then allowing it to run via sudo

The allowlist has only one path, but the privileged user can edit the script content or its parent directory.

Remediation: control ownership, permissions, and the directory chain; separate developers, approvers, and execution identities according to risk.

### 12.3. Allowing read tools that invoke an editor or pager

Policy authors assume "viewing logs" is definitely read-only. The actual program can launch interactive components with inherited privileges.

Remediation: inspect full program behavior, execution modes, and accessible data. Prefer centralized logging platforms with read-only permissions or narrow, evaluated interfaces.

### 12.4. Fixing automation failures with overly broad NOPASSWD

A job fails because there is no terminal or no way to enter a password. Operators add permission to run all commands without authentication.

Remediation: identify the exact task the machine needs; use a dedicated automation identity, narrow command scope, and appropriate credential mechanisms.

### 12.5. Correct policy that is not included

A fragment has a filename ignored by the include mechanism, the main file lacks the corresponding include, or the configuration is deployed to the wrong host.

Remediation: verify both the combined configuration and effective privileges on the exact target host, not just files in the repository.

### 12.6. Assuming removing membership ends all privileges

A user is removed from a group, but an old session retains the group membership or an already running privileged process continues operating.

Remediation: explicitly design identity refresh, cache handling, sessions, and processes; test revocation as a mandatory test case.

### 12.7. Reviewing syntax only

`visudo` reports valid syntax, but the permitted command can execute user-controlled code.

Remediation: review both command semantics and dependencies. Valid syntax is a necessary condition, not proof of least privilege.

## 13. Practical exercise: time-bound restart privilege

### Scenario

The Orders team has ten engineers. Only two on-call engineers may restart `orders-api.service` on a lab host simulating production. Access is granted for two hours per ticket and does not include modifying unit files, replacing binaries, or administering other services.

### Tasks

1. Write the access request in terms of subject, asset, operation, target identity, authentication, duration, and evidence.
2. Verify the `systemctl` path, how host matching behaves, and policy sources on the lab host.
3. Inspect ownership and write permissions of the unit, drop-ins, executable, scripts, and service dependencies.
4. Draft a narrow sudoers fragment using review-friendly groups and aliases.
5. Check syntax of the standalone file and the combined configuration.
6. Verify effective privileges using one on-call account and one off-call account.
7. Run the test matrix in the lab, including extra arguments and out-of-scope services.
8. Revoke access after the time window, start a new session per design, and verify denial.
9. Reconcile grant, usage, and revocation events against the same ticket.
10. Document the impact on existing sessions and how the system handles already running processes.

### Completion criteria

- On-call engineers can perform the exact required operation.
- Off-call engineers receive no privileges from this grant.
- No other broad privileges nullify the designed restrictions.
- Operators cannot modify dependencies to turn a restart into out-of-scope code execution.
- Evidence exists for allow, deny, and revocation events.
- The policy is valid within the combined configuration and has a controlled recovery plan.
- Reviewers can explain why each command and argument was granted.

## 14. Self-check

**Why does `PASSWD: ALL` fail to satisfy least privilege?**

Because authentication only checks the condition for exercising the privilege. Once that condition is passed, the set of operations remains every command granted by the rule.

**Why is inspecting only a sudoers fragment insufficient?**

Because effective privileges can come from multiple files, multiple groups, or centralized policy sources. A fragment may also fail to be included on the target host.

**When can a service restart command become dangerous?**

When the privileged user can influence the unit, script, binary, configuration, or dependencies that the service trusts and uses upon startup.

**Why does a failed `sudo -n` not prove the policy denied the command?**

Because the command may be permitted yet require authentication, while non-interactive mode cannot prompt for a password.

**Does revoking sudo access automatically stop already running processes?**

No. Separate session and process management mechanisms are needed if revocation requirements cover already initiated activities.

**What indicates that a policy actually works in practice?**

An authorized user completes the task; unauthorized users, hosts, and arguments are denied; dependencies are protected; expired access is genuinely revoked; and the event chain can be reconstructed from evidence.

## 15. Conclusion

Designing sudo policy starts with a specific operational task and ends with verified effective privileges. Identity, host, runas, command, and arguments must all be restricted, while inputs used by privileged commands must also be controlled.

In a PAM program, sudo policy is one layer enforcing least privilege. It must work alongside personal account management, time-bound entitlements, credential management, session monitoring, centralized logging, and periodic reviews so that privileged access is strictly necessary, traceable, and revocable.

# sudoers review

## Lesson objectives

A sudoers review determines **who can perform what operations, on which hosts, as which identity, and under what conditions** via sudo. Seeing a line without `NOPASSWD` or confirming a configuration lacks `ALL` is insufficient to conclude that privileges are safe. You must reconcile the entire effective policy against the actual privileges conferred by commands, arguments, dependent files, and the execution environment.

In privileged access management, sudoers reviews uncover residual administrative privileges, restrict permitted work, tie privileges to accountable individuals, support time-bound access, and preserve audit evidence. The running example in this lesson is an on-call operations team that only needs to restart a single reporting service on two production hosts.

After this lesson, learners will be able to:

- Analyze a grant entry by user/group, host, Runas, command, arguments, tags, and Defaults.
- Identify broad privileges, overlapping grants, and indirect escalation paths.
- Propose a least-privilege policy that still fulfills operational needs.
- Verify syntax, effective privileges, required denials, and usage trails.
- Document approvals, deployment, revocation, and re-verification.

The chapter title "Linux PAM" here refers to Linux privilege management within the Privileged Access Management module. The Linux-PAM mechanism used for authentication, account, and session management is related but operates at a different layer. A strong authentication configuration does not automatically make overly broad sudo privileges safe.

## 1. Review effective privileges, not just the recently edited file

A user can receive privileges directly by user entry, across multiple groups, from multiple included files, or via a centralized policy system. Effective privileges must be evaluated across that entire combination.

~~~text
Actual identity and groups
          |
          v
Configured sudo policy sources
          |
          v
Host + Runas + command + arguments + tags + Defaults
          |
          v
Commands permitted to run
          |
          v
Dependent files, environment, and shell/command escape paths
          |
          v
Actual effective privileges a user can obtain
~~~

A narrow grant line does not compensate for a broad line remaining elsewhere. For example, adding a rule allowing Alice only to restart one service has no privilege-reducing effect if Alice still belongs to a group allowed to run all commands as root.

Before every review, lock down the scope: target hosts, accounts and groups, policy sources, business tasks, duration, and approvers. If policy cannot be collected from an active source, explicitly document the unverified portion; never conclude that all privileges have been reviewed.

## 2. Reading a sudoers line by its exact components

Common simplified form:

~~~sudoers
user_or_group host = (runas_user:runas_group) tags: command arguments
~~~

Example:

~~~sudoers
%report-oncall report-01 = (root) PASSWD: /usr/bin/systemctl restart acme-report.service
~~~

Meaning of each component:

| Component | Meaning in example | Review question |
|---|---|---|
| `%report-oncall` | Members of group report-oncall | Who is actually in the list? Who can add members? |
| `report-01` | Host where rule applies | Does the hostname match how sudo identifies the machine? |
| `(root)` | Target identity is root | Does the task require root? Do other Runas grants overlap? |
| `PASSWD:` | Authentication required per effective sudo policy | What authenticates, how long is cache, do Defaults alter behavior? |
| Command path | Permitted program | Are the file and parent directories protected? |
| Arguments | Specific action and service | Can targets be swapped, options added, or other programs invoked? |

The example uses illustrative paths and hostnames. Before applying to a live system, verify the executable, sudo version, host identification mechanism, and group resolution on the actual target machine.

### 2.1. User and group

Patterns to watch closely:

~~~sudoers
alice ALL = (root) /usr/bin/id
%linux-ops ALL = (ALL:ALL) ALL
~~~

The second line permits the linux-ops group to run every command as any specified target user and group. This is very broad administrative privilege, not merely the ability to run a few operational tasks.

When reviewing groups, check direct members, nested groups if supported by the identity system, membership administrators, and synchronization lag. Output from `getent group` alone does not always show full membership computed from a centralized directory. Combine authoritative identity data with `id` output and actual login sessions of the account.

Do not use shared administrative accounts in place of personal identities. If multiple people share one account, sudo logs only show that the account ran the command; attributing responsibility to an individual requires additional upstream identification mechanisms.

### 2.2. Host

`ALL` in the host position means the rule can apply on every host where that policy is evaluated. It does not automatically mean every command.

Using specific hosts or a Host_Alias expresses scope more clearly, but actual behavior must be checked on each machine. Settings related to hostname, FQDN, DNS, and policy distribution can cause a rule to fail to match or match more broadly than expected.

A file copied to an out-of-scope host can still grant privileges if the host field is `ALL`. Review both the policy conditions and the scope to which the configuration management tool distributes the file.

### 2.3. Runas

`(root)` restricts the target user to root. `(appsvc)` allows running as appsvc. `(ALL)` widens the target user; `(ALL:ALL)` also allows choosing a broader target group.

If Runas is omitted, standard configuration defaults the target user to root; check the effective `runas_default` setting before concluding. Never treat omitting Runas parentheses as a privilege reduction.

Running as appsvc is not necessarily low risk: appsvc may read secrets, write production data, or call other infrastructure services. Evaluate the target identity's privileges based on the assets it can access.

### 2.4. Command and arguments

The following two rules differ significantly:

~~~sudoers
alice ALL = (root) /usr/bin/systemctl
alice ALL = (root) /usr/bin/systemctl restart acme-report.service
~~~

In standard syntax, declaring a command path **without specifying arguments** allows the command to run with any arguments. Thus, the first line does not mean systemctl can only be called with no arguments.

To allow an executable to run **with no arguments**, sudoers provides empty argument syntax:

~~~sudoers
alice ALL = (root) /usr/local/libexec/acme-report-healthcheck ""
~~~

In use, the user invokes the executable with no flags; `""` here is policy syntax. This rule is only useful if the program itself has been reviewed and the user cannot alter it or any inputs that would cause unintended privileged behavior.

Sudoers matches commands and arguments according to sudo policy syntax, not the author's business intent. Wildcards in arguments can match whitespace as well as additional arguments. Do not assume `*` represents strictly a single filename or single shell parameter.

~~~sudoers
alice ALL = (root) /usr/bin/systemctl *
alice ALL = (root) /usr/bin/cat /var/log/acme/*
~~~

The first line opens far more capabilities than restart. The second requires analyzing how arguments are matched, potential path traversal, and potential access to other data. With globs, do not rely on filename intuition in place of explicit testing.

Some sudo versions support regular expressions in policies. Use them only when documentation and testing on the deployed version confirm the syntax; do not copy regexes from a newer environment across the whole fleet assuming identical behavior.

## 3. Collecting a baseline without executing privileged tasks

Commands in this section are examples for a reviewer with appropriate existing access. Some operations reading policies or viewing another user's privileges require administrative rights. Do not add broad sudo privileges just to run a review checklist.

### 3.1. Identifying version, identity, and listed privileges

~~~bash
sudo -V
id
id alice
getent group report-oncall
sudo -l
sudo -ll
~~~

`sudo -V` provides version details; detail level may vary by caller privilege and packaging. `sudo -l` lists the current user's privileges; `-ll` requests long format when supported.

An authorized reviewer can inspect another user's policy:

~~~bash
sudo -ll -U alice
~~~

Do not treat root's or the reviewer's output as evidence of Alice's privileges without checking the exact identity. For centralized identities, check both membership status and active login sessions; group changes may not yet be reflected in older sessions.

When reading the output, collect:

- Active Defaults and listed command rules.
- Target users/groups the user may select.
- Broad privileges arising from secondary groups or centralized policies.
- Discrepancies between approved privileges and what the system actually returns.

### 3.2. Identifying all policy sources

A system typically has `/etc/sudoers` and files in `/etc/sudoers.d/`, though sudo can also use other policy sources depending on deployment configuration. If LDAP, SSSD, or centralized mechanisms are present, pull the corresponding policies from those sources.

For policy files, trace include directives. `#include` and `#includedir` in sudoers have special meaning, not ordinary comments. Some versions also support `@include` and `@includedir`.

For includedir, note file selection and ordering rules:

- Processing order is by filename, not necessarily an administrator's intended numeric sort.
- Filenames containing a dot or ending in `~` are normally skipped by sudo's includedir mechanism.
- A file existing on disk is not guaranteed to be loaded; a loaded file is not guaranteed to be the final source applied to a user.
- Nested includes can add privileges a reviewer misses when looking at only one directory.

A file named `70-acme-report.conf` may be skipped in includedir because of the dot. Choose names compatible with the loading mechanism, then verify with tools on the target host; never rely on a file "looking like a config".

Run syntax checks on policy files using visudo with necessary read permissions:

~~~bash
visudo -c
~~~

When validating a standalone candidate:

~~~bash
visudo -cf /path/to/candidate
~~~

Validating a single file does not replace checking the full policy after combining includes, aliases, and Defaults. Likewise, visudo does not prove centralized policies from external sources have been fully audited.

### 3.3. Checking file protections

With appropriate privileges, inspect metadata and paths:

~~~bash
stat -c '%U:%G %a %n' /etc/sudoers /etc/sudoers.d
ls -ld /etc /etc/sudoers.d
namei -l /usr/bin/systemctl
~~~

Check owner, mode, ACLs, and parent directories. If a privileged user can replace an executable, script, symlink, or containing directory, command restrictions can be bypassed.

Do not apply mass chmod/chown blindly because a checklist cites a "standard" number. Cross-reference requirements from sudo, the distribution, and configuration management; document differences and remediate via controlled changes.

## 4. Configuration patterns requiring close analysis

### 4.1. ALL in multiple positions

~~~sudoers
%operations ALL = (ALL:ALL) NOPASSWD: ALL
~~~

Read in full: every member of operations can use this policy on every matching host, run every command under any target user/group, and bypass authentication for those commands per the NOPASSWD tag.

If the group truly is a full-privilege administration team, a business need may exist. In that case, reviews focus on membership, approval, time-bound activation, personal identification, logging, and revocation. Do not label it "safe" simply because the group is named operations.

If the team only needs to restart one service, this configuration far exceeds the task and must be narrowed.

### 4.2. NOPASSWD and authentication caching

`NOPASSWD` removes the password requirement for commands covered by that tag; it does not mean the command is inherently restricted or better monitored. For interactive accounts, justify why authentication is omitted.

`PASSWD` likewise does not mean a password must be re-entered on every command. Timestamp caches and active Defaults may allow reusing prior authentication. If per-invocation authentication is required, verify cache settings and corresponding operational procedures.

In standard configurations, sudo authenticates the caller rather than prompting for root's password. Options such as `rootpw`, `targetpw`, or `runaspw` alter this behavior; read the actual configuration.

For automation, `NOPASSWD` may be an intentional choice when no interactive session exists. Review criteria include a clear machine identity, tight command scope, protected secrets, clear ownership, and proper logging. Never store human passwords in scripts just to satisfy an authentication requirement.

### 4.3. Tags, ordering, and multiple matching rules

Tags can persist across a command list until an opposing tag appears. Example:

~~~sudoers
alice ALL = (root) NOPASSWD: /usr/bin/id, PASSWD: /usr/bin/systemctl restart acme-report.service
~~~

Do not read PASSWD or NOPASSWD as a blanket property of an entire file. Read the exact scope of each tag and other rules that match simultaneously.

There is no universal rule that "the most specific line always wins." Load order and matching rules can affect the outcome, especially with tags or command grants and negations. Adding a narrow rule before or after a broad rule is not proof that the broad privilege was revoked.

Run `sudo -l` for the actual user and test specific invocations. If broad privileges still appear, locate their source and remove or adjust them at that source.

### 4.4. Denylist does not replace allowlist

~~~sudoers
alice ALL = (root) ALL, !/bin/sh
~~~

This configuration may still permit other shells, interpreters, editors, or programs capable of executing commands. It does not create an "everything except shell" privilege set tight enough to protect root.

Allowing all commands and blocking a few executables easily misses equivalent paths. Reviews should start from required operations and build a specific allowlist. Never treat a `!` negation as an anti-escalation boundary when the underlying grant remains very broad.

### 4.5. Aliases organize, they do not reduce privilege

~~~sudoers
User_Alias REPORT_ONCALL = %report-oncall
Host_Alias REPORT_PROD = report-01, report-02
Cmnd_Alias REPORT_RESTART = /usr/bin/systemctl restart acme-report.service
REPORT_ONCALL REPORT_PROD = (root) PASSWD: REPORT_RESTART
~~~

Aliases make policies easier to read, but every alias must be expanded during review. An alias named READ_ONLY could still contain file-writing commands or programs with shell escapes.

Track alias owners, rules referencing them, and blast radius when modified. Adding one command to a shared alias can grant access to many groups and hosts beyond the goal of the current change request.

## 5. Permitted commands can become escalation paths

The central question is: **once the command runs as the target identity, what else does the caller control?**

| Command group or capability | Risk to inspect | Narrowing direction |
|---|---|---|
| Shells, interpreters, code runners | Arbitrary program execution with target privilege | Avoid granting if only one specific business action is needed |
| Interactive editors and pagers | Shell escapes, opening or writing other files | Use non-interactive viewing; if editing is required, restrict workflow and paths |
| Copy, write, and archive tools | Replacing config files, executables, keys, or startup files | Restrict targets, protect paths, and check auxiliary execution features |
| Service managers | Running code from units, scripts, and dependent configs | Allow only required operations; protect all dependencies |
| Package managers or installers | Install hooks and scripts running with high privilege | Move to controlled deployment pipelines |
| Backup, sync, search tools | Invoking helpers, reading secrets, or writing to privileged locations | Review options and inputs; not just the command name |

A command that appears merely to "view data" can invoke a pager. A text-processing utility can spawn another program. A backup utility can read data that ordinary users are forbidden to view. Never assess privilege level by executable name alone.

### 5.1. Dependency chain of a service

Even an exact rule to restart one service can lead to caller-controlled code execution:

~~~text
sudo permission to restart service
              |
              v
systemd reads unit and configuration
              |
              v
Unit invokes executable / script / interpreter
              |
              v
Code or input writable by user
              |
              v
Code runs under service identity, possibly root
~~~

Inspect:

- Whether the unit file, drop-ins, and related symlinks can be modified by the privileged user.
- Whether executables, scripts, loaded modules, and parent directories are protected.
- Whether EnvironmentFile, configurations, plugins, or hooks affect code execution.
- Which user the service runs as, and what capabilities or data access it holds.
- Whether restarting impacts availability, loses work, or triggers special behavior.

If report-oncall can write to a script that a root service executes upon restart, restricting systemctl arguments will not close that escalation path. File permissions or service design must be fixed before accepting the policy.

### 5.2. Execution environment

Review `SETENV`, `env_reset`, `env_keep`, `env_check`, `env_delete`, and `secure_path` when present in the configuration.

`SETENV` can allow the caller to influence the environment beyond sudo's standard checks. Specific risks depend on the target program: environment variables can alter module paths, config files, helpers, or interpreter behavior.

`secure_path` helps control the PATH passed to commands, but does not prove the program will never load code or configuration from user-writable locations. `env_reset` must also be evaluated alongside the retained variable list and how the command processes them.

For wrapper scripts, do not use `eval`, do not concatenate user strings into shell commands, call executables via explicit paths, and validate all inputs. A wrapper editable by the caller or passing arbitrary commands inward creates no useful boundary.

### 5.3. NOEXEC and digests

`NOEXEC` can restrict certain child-process executions in supported environments and programs. It is not a general-purpose sandbox and does not prevent the target program itself from reading, writing, or modifying privileged resources. Never rely on NOEXEC as the sole justification for granting editors, interpreters, or broad administrative tools.

Command digests can assist in verifying executable contents, though version updates, paths, and execution conditions must be managed. An executable's digest does not automatically cover the scripts, plugins, configs, or helpers it uses. Write permissions and dependencies must still be checked.

## 6. A review workflow with clear deliverables

### Step 1 — Build a requirements table

Example of confirmed requirements:

| Attribute | Requirement |
|---|---|
| Users | Approved members of report-oncall |
| Assets | report-01 and report-02 |
| Task | Restart acme-report.service during incident handling |
| Target identity | Root to manage a system service |
| Out of scope | Root shell, editing units, restarting other services, changing packages |
| Duration | Per on-call schedule and approved activation mechanism |
| Evidence | Personal identity, ticket, timestamp, host, command, test results |

If the business requirement is only checking status, first check whether an unprivileged user can already do so. Do not grant sudo for an action that requires no privilege.

### Step 2 — Inventory current privileges

For each grant, record the policy source, recipient, host, Runas, command/arguments, tags/Defaults, and business owner.

Compare against requirements: which privileges to keep, narrow, or revoke. Also record ownerless grants and departed accounts still residing in groups.

### Step 3 — Analyze indirect paths

Do not stop at the command line. For each retained privilege, verify dependencies, write permissions, secrets, and potential execution of other code. Where evidence is insufficient to conclude a command is safe, explicitly document unchecked assumptions and remaining work.

### Step 4 — Design the proposed policy

The following example illustrates a policy file for the exact restart requirement:

~~~sudoers
User_Alias REPORT_ONCALL = %report-oncall
Host_Alias REPORT_PROD = report-01, report-02
Cmnd_Alias REPORT_RESTART = /usr/bin/systemctl restart acme-report.service

Defaults:%report-oncall env_reset
Defaults:%report-oncall timestamp_timeout=0

REPORT_ONCALL REPORT_PROD = (root) PASSWD: REPORT_RESTART
~~~

Put this example into service only after verifying:

- Hostname and systemctl path are accurate across hosts.
- No colliding aliases or other grants keep privileges broad.
- Active Defaults do not alter authentication requirements.
- Units and dependencies are protected.
- Actual authentication behavior matches the system's login and PAM mechanisms.

`timestamp_timeout=0` avoids typical timestamp reuse across authentications. It does not add MFA, does not automatically link tickets, and does not replace behavioral testing of the active authentication configuration.

This configuration also does not implement Just-in-Time access on its own. If the group exists permanently and always has members, access remains standing. True JIT requires a system that activates and revokes membership or grants per approval, with expiration and post-window effectiveness verification.

### Step 5 — Validate syntax and effective privileges

Validate the candidate and then the full policy with visudo. Afterward, in an equivalent test environment, use an actual member of the assigned group and inspect `sudo -ll`.

Distinguish two checks:

- **Syntax PASS:** sudo understands the configuration.
- **Authorization PASS:** privileges are granted and denied as designed.

Neither replaces checking the actual behavior of the program and its dependencies.

### Step 6 — Deploy, observe, and revoke

Deploy through a configuration management mechanism with ownership and change history. Verify on each host group rather than merely looking at file-distribution pipeline results.

After deployment, test the granted user's privileges, an out-of-scope user, the revocation path, and log trails. Have a rollback plan to the verified baseline if the policy disrupts operations or grants wrong access.

Do not close all verified administrative sessions before confirming the necessary access path works. Backup sessions must stay within approved access workflows and be closed upon completion to avoid becoming residual privileged channels.

## 7. Test matrix: both allows and denials

For the sample policy, minimum expectations are:

| Case | Expectation | Meaning |
|---|---|---|
| Valid user, report-01, root, restart exact service | Granted | Required task works |
| Valid user, report-02, root, same action | Granted | Two-host scope is accurate |
| Valid user, restart another service | Denied | Targets cannot be swapped |
| Valid user, stop or edit exact service | Denied | Verbs cannot be expanded |
| Valid user, call systemctl without arguments | Denied | No overly broad command grant |
| Valid user, append extra flags outside policy | Denied | Arguments cannot be expanded |
| Valid user, request root shell | Denied | No other shell grant exists |
| Valid user, choose another Runas user | Denied | Target identity restricted |
| User outside group, same command | Denied | Membership enforced |
| User on out-of-scope host | Denied under this policy | No grant outside assets |
| User after revocation and fresh identity verification | Denied | Revocation mechanism works |

If the test account holds other administrative privileges, a "must deny" case may still succeed via that other grant. That is a finding about effective privilege, not a reason to skip testing.

### 7.1. Testing authorization without executing commands

In the tested user's session, use list mode with commands:

~~~bash
sudo -l -u root -- /usr/bin/systemctl restart acme-report.service
sudo -l -u root -- /usr/bin/systemctl restart other.service
sudo -l -u root -- /usr/bin/systemctl stop acme-report.service
sudo -l -u root -- /usr/bin/systemctl
sudo -l -u root -- /bin/sh
~~~

These are authorization check queries, not requests to execute a restart or shell. Read both output and exit codes; do not assume every error message proves a policy denial. Authentication errors, identity errors, or unreachable policy sources must be classified separately.

Paths and commands in negative tests must match the test environment. If the executable does not exist, failure is insufficient to prove the authorization rule blocked it properly.

### 7.2. Testing behavior in permitted environments

Only execute state-changing actions in a lab or approved maintenance window. The following example actually restarts the service:

~~~bash
sudo -u root -- /usr/bin/systemctl restart acme-report.service
~~~

Before running, understand the impact and how to verify recovery. Verify the service returns to health using appropriate business signals, not just systemctl's exit code.

Do not run a root shell to "see if it works" in production when privileges can be tested via list mode. Do not turn negative tests into actions that alter configurations or access real data out of scope.

To re-test authentication, `sudo -k` can invalidate the user's timestamp before the next attempt. This affects authentication caching, not grant revocation; after `sudo -k`, the user still holds the privilege if policy permits it.

## 8. Authentication, JIT, and evidence collection are separate layers

A thorough review answers three distinct questions:

1. **Is the caller appropriately authenticated?**
2. **Is the caller permitted to perform this exact task at this time?**
3. **Is there sufficient subsequent evidence to explain who did what?**

MFA at an SSH gateway or bastion does not automatically prove every sudo command requires MFA. `PASSWD` does not automatically prove the user used a fresh authentication factor. Document the actual model, implemented layers, and remaining gaps.

JIT needs a start point, duration, approving owner, and tested revocation mechanism. After removing membership, verify fresh sessions, identity system cache delays, and policy outcomes on the target host.

Revoking the ability to launch new commands does not automatically terminate running privileged processes or erase secrets already read. For suspected abuse, combine handling of processes, open sessions, and related credentials per incident response procedures.

### 8.1. Log contents to verify

Depending on the platform, sudo may log via syslog, journal, dedicated files, or a centralized log destination. Never assume every Linux system writes to the same file.

Evidence should correlate:

- Source user, target user/group, host, and timestamp.
- TTY or session context if available.
- Requested command and arguments.
- Allow events, deny events, and authentication failures.
- Related ticket, access window, and policy changes.
- Task outcome from the service or corresponding monitoring system.

A sudo log stating a command was invoked does not prove the business task succeeded. Combine exit codes (when collected), service logs, and functional checks to confirm results.

I/O logging or session recording can supplement evidence when supported and configured. However, input/output streams may contain secrets or sensitive information. Define authorized viewers, retention windows, and protections before enabling broadly.

Do not treat logs on the host itself as sufficient if privileged users can modify or delete them. Evaluate forwarding logs centrally, time synchronization, and evidence access permissions. Not every logging feature must be enabled for a review to be valid; rather, prove that the chosen configuration meets traceability requirements.

## 9. Common errors and remediations

| Claim or mistake | Why it falls short | Remediation |
|---|---|---|
| "File has no NOPASSWD so it's safe" | Can still run all commands or reuse auth cache | Inspect command, Runas, Defaults, and overlapping grants |
| "Only allows systemctl so it's narrow" | Omitting arguments typically permits all arguments | Lock down specific verb and service |
| "Added a narrow rule" | Broad grants from other groups still remain | Check total effective privileges and fix at source |
| "Restart-only cannot escalate to root" | User may edit code executed by a root service | Audit dependencies and write permissions |
| "Visudo PASS means policy is right" | Visudo primarily checks syntax | Test authorizations and behavior against matrix |
| "Removed from group so revocation is done" | Caches, active sessions, or running processes may persist | Verify policy convergence and clean up residual state |
| "NOEXEC allows granting editors" | NOEXEC does not block all privileged behaviors | Restrict tools, targets, and workflows |
| "Command logs show everything that happened" | Commands can spawn actions; logs can be altered | Correlate destination logs, sessions, and central data |
| "Policy in .conf file is surely loaded" | Includedir rules ignore filenames with dots | Check loading mechanism and actual privileges |

Another common operational mistake is editing files generated by configuration management directly. Edits may be overwritten on the next sync. Fix at the management source and verify the target host received the correct version.

If policy comes from a centralized system while a host retains a broad local grant, editing only the central policy will not fully narrow privileges. Report both sources and re-verify after remediation.

## 10. Sample review record

A finding should link technical evidence to requirements and remediation actions:

~~~text
Finding: SUDO-REPORT-001
Scope: report-01, report-02
Subject: group report-oncall
Requirement: restart acme-report.service during approved on-call shifts

Current state:
- Grant exists allowing all arguments to /usr/bin/systemctl as root.
- Need to verify grants inherited from other groups.
- Need to inspect unit, executable, and EnvironmentFile before acceptance.

Impact:
- Members can perform service management actions beyond business need.
- If a root service's dependency is writable, arbitrary code execution as root is possible.

Recommendation:
- Restrict strictly to restarting acme-report.service on the two hosts.
- Remove broad grants at their source.
- Protect dependencies and verify via test matrix.
- Tie membership to approved on-call schedule and duration.

Closure evidence:
- Baseline and new policy identified by version.
- Visudo and target user's sudo -ll output.
- Positive/negative test results, not just file screenshots.
- Corresponding log events.
- Owner acceptance, deployment timestamp, and revocation test.
~~~

Do not close a finding simply because a pull request merged or the new file appeared on the host. Closure criteria must prove effective privileges changed properly and the required task still functions.

A per-grant review table can include:

| Field | Content to retain |
|---|---|
| Policy source | File/include or centralized policy object |
| Principal | User/group, membership source, and owner |
| Host scope | Actual assets and matching conditions |
| Runas | Target user/group |
| Command scope | Executable, arguments, and dependencies |
| Authentication | Tags, caching, and effective auth mechanism |
| Lifecycle | Approval, duration, activation, and revocation |
| Evidence | Test results, logs, version, and timestamp |
| Disposition | Keep, narrow, revoke, or justify acceptance |

## 11. Practical exercise

### Scenario

An on-call team only needs to restart the reporting service on report-01. Current policy:

~~~sudoers
%report-oncall ALL = (ALL:ALL) NOPASSWD: /usr/bin/systemctl
alice ALL = (root) /bin/bash
~~~

Alice is a member of report-oncall. The reporting service runs as root, and the script invoked by the service resides in a directory writable by the report-oncall group.

### Analysis requirements

1. List privileges exceeding requirements, including host, Runas, arguments, and authentication.
2. Explain why adding an exact restart line is insufficient to narrow Alice's privileges.
3. Identify script and directory conditions that must be fixed before approving a new policy.
4. Propose a least-privilege policy for the exact task, specifying owner and duration.
5. Create at least one positive test and negative tests for host, service, verb, Runas, and shell.
6. Describe evidence required to confirm privilege revocation after an on-call shift.

### Reference hints

The first line is overly broad across host, Runas, target group, and arguments. NOPASSWD removes authentication for that command per the effective tag. Alice's separate shell line still creates an independent path to root.

Both the shell grant and the broad systemctl grant must be addressed at their source before evaluating a narrow policy. At the same time, the script, parent directory, and service execution inputs must be protected. If the dependency path remains writable, even an exact service restart grant opens a path to run code as root.

A solution is only acceptable after the combined policy yields correct results, the service works during permitted test runs, logs are traceable, and revocation genuinely blocks new privileged requests.

## 12. Self-check questions

- Within a rule, do the three `ALL` keywords in user/host, Runas, and command positions share the same meaning?
- How does omitting arguments after an executable differ from specifying empty arguments `""`?
- Why does `PASSWD` not prove by itself that a user must re-enter a password every single time?
- What must a reviewer inspect when sudoers only grants permission to restart one service?
- Why does a specific rule not automatically revoke a broad grant from another group?
- What different things do `visudo PASS`, `sudo -l PASS`, and `business task PASS` verify?
- How do you prove privilege revocation is effective when identity and policy systems use caching?
- What evidence shows logs reflect personal users rather than a shared account?

The expected outcome of a sudoers review is an explainable set of privileges: right person, right asset, right target identity, right task, and right time, with indirect paths inspected and sufficient evidence confirming both usage and revocation.

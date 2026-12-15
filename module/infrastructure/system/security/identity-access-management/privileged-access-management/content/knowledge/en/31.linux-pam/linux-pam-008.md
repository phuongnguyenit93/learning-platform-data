# PAM Linux module

## 1. Problem statement: controlling the right entry doors of a Linux machine

An operations engineer logs in with an SSH key, then uses `sudo` to restart a service. The organization wants to know who that person is, whether the account is still permitted for use, whether the access session was created per policy, and whether the privileged command falls within granted rights.

These questions traverse multiple components. Linux-PAM is one of them: a library and modular framework enabling applications to integrate authentication, account checks, credential updates, and session lifecycle management. Applications decide when to call PAM and how to act on returned results. This foundational concept is described in [the project's Linux-PAM documentation](https://github.com/linux-pam/linux-pam/blob/master/doc/man/pam.8.xml).

In this lesson, distinguish two meanings of PAM:

| Term | Meaning in this context |
|---|---|
| Privileged Access Management | Privileged access governance program: approvals, vaulting, JIT/JEA, monitoring, evidence |
| Linux-PAM — Pluggable Authentication Modules | Framework integrating access controls inside Linux applications |

A host having Linux-PAM does not mean it has administrative approval workflows, a password vault, or full session recording. Conversely, a privileged access management platform still needs to understand target-host entry doors so policies do not exist solely at the gateway.

After this lesson, learners will be able to:

- Identify the application, PAM service, and modules participating in an access path.
- Distinguish the four management groups, avoiding placing policies in the wrong phase.
- Read a simple stack and detect branches bypassing controls.
- Build test cases for SSH, privilege elevation, backend failures, and recovery paths.
- Describe evidence to retain when modifying PAM configurations on sensitive hosts.

## 2. From application to module: who actually enforces policy?

View Linux-PAM as a policy call point within an application's flow, rather than an automatic filter wrapping every OS process.

```mermaid
flowchart TD
    U["User or task"] --> A["Application: SSH, login, sudo..."]
    A --> P["libpam: service + operation type"]
    P --> C["Service configuration stack"]
    C --> M["Matching modules"]
    M --> B["Identity source / policy / local resources"]
    B --> M
    M --> R["Result code"]
    R --> P
    P --> D["Application processes result"]
    D --> E["Proceed or deny"]
```

Three questions must be answered before evaluating a host:

1. **Which access path is being examined?** Interactive SSH, single-command SSH, console, `su`, `sudo`, automated jobs, or a custom service.
2. **Does that path invoke PAM?** Depends on how the application is built, configured, and operation mode.
3. **Which service and management group are invoked?** Having a config line does not prove that line executes on every path.

For instance, a passing SSH login test does not prove a rule intended for `sudo` also works. Two applications may use distinct stacks even when targeting the same Linux account.

Conversely, editing a stack shared by multiple services can have wider impact than expected. Reading only the edited file without following include relationships easily misses blast radius.

### 2.1. Modules are executable code, not mere config names

Names such as `pam_unix.so`, `pam_access.so`, or `pam_limits.so` typically refer to shared objects loaded by the PAM library. Each module can provide one or more functions matching management groups.

For example, the application calls `pam_authenticate()`; the module implements `pam_sm_authenticate()`. Here `sm` stands for service module interface. These are two sides of the same mechanism, not two mandatory authentication passes. See [the pam_sm_authenticate module interface](https://github.com/linux-pam/linux-pam/blob/master/doc/man/pam_sm_authenticate.3.xml).

Because modules are code loaded into application processes, package sources, library write permissions, versions, and update chains all matter. A sensible-looking config cannot protect a system if the underlying module binary was swapped for other code.

## 3. Four management groups and their questions

Linux-PAM separates tasks into `auth`, `account`, `password`, and `session`. The table below maps groups to operational questions; they are not four steps always run sequentially on every access.

| Group | Practical question | Example control objective |
|---|---|---|
| `auth` | Are authentication credentials valid? | Verify password or integrated authentication factors |
| `account` | May this account use this service under current conditions? | Check account expiration or access conditions |
| `password` | Can the authentication token be updated, and how? | Change passwords via supported mechanisms |
| `session` | What must happen when opening or closing a session? | Set up environment, resources, and session lifecycle details |

Group separation is explained by the project at [PAM(8)](https://github.com/linux-pam/linux-pam/blob/master/doc/man/pam.8.xml).

Three commonly overlooked consequences:

- Placing a rule under `password` does not mean it runs whenever a user enters a password to log in.
- Successful authentication does not skip checking whether the account is still permitted access.
- Session-opening hooks do not automatically create continuous monitoring of every subsequent action.

Consider someone already holding an administrative session. Once the organization revokes access, future logins may be denied while the running session persists. Privilege revocation designs must separately specify how existing sessions, child processes, and issued credentials are handled.

### 3.1. Do not equate password locking with disabling all access

In environments supporting multiple login methods, an operation affecting only passwords may not disable the whole account. Offboarding reviews must check authentication methods, per-service account checks, still-valid keys/certificates, and existing sessions.

A test report stating only "password login failed" does not prove the account cannot log in using keys. Results must tie to exact methods and entry doors tested.

## 4. Reading PAM configuration by service and stack

On many systems, per-service configs live in `/etc/pam.d/`. In this layout, the filename is typically the service name; config lines omit the service column:

```text
type    control    module-path    module-arguments
```

Example line for structural reading:

```text
account required pam_access.so accessfile=/etc/security/access-pam-lab.conf
```

Meaning:

- `account`: management group to call.
- `required`: how the module's result aggregates into the stack outcome.
- `pam_access.so`: module invoked.
- `accessfile=...`: argument understood by that module.

This is an **illustrative snippet**, not a complete PAM file to replace host SSH or login configuration.

Some distributions supply vendor-managed configs or profile-generation tools. Never assume every machine shares the same file layout or precedence rules. Directory syntax and vendor config relationships are documented in [Linux-PAM's pam.d documentation](https://github.com/linux-pam/linux-pam/blob/master/doc/man/pam.conf-dir.xml).

When investigating a stack, record:

| Item to identify | Why it matters |
|---|---|
| Actual application and service | Avoids checking valid syntax on the wrong entry door |
| Main file and referenced files | Identifies the entire evaluation path |
| Management group | Tells when the rule executes |
| Module, arguments, package version | Tells what behavior is requested |
| Configuration management tool | Prevents edits from being overwritten by profiles or automation |
| Success and failure paths | Uncovers bypassed controls or accidental lockouts |

No single simple file order fits every distribution. Trace the service's actual reference chain while consulting distribution documentation and package management behavior on that host.

## 5. Control flags determine stack outcome

A module returns a result; the `control` field determines how that result affects the overall stack.

| Simple control | Behavior to remember |
|---|---|
| `required` | Failure causes stack failure, though subsequent lines normally still execute |
| `requisite` | Failure returns immediately from the current stack |
| `sufficient` | Success can terminate early if no prior `required` failed; failure does not itself fail the stack |
| `optional` | Typically non-decisive unless no other decisive module exists |

`include` pulls lines of the same type from another configuration into evaluation. `substack` establishes a separate processing boundary for certain control actions; never swap them blindly simply because both "call another file." Advanced syntax also supports `[value=action ...]`. See [Linux-PAM control specification](https://github.com/linux-pam/linux-pam/blob/master/doc/man/pam.conf-syntax.xml).

### 5.1. Simulating an ordering mistake

Suppose business policy requires passing **both** primary authentication and MFA. The stack below is pseudocode: the `pam_lab_*` module names are invented for illustration, not packaged modules.

```text
# PSEUDOCODE FOR ANALYSIS, DO NOT DEPLOY
auth sufficient pam_lab_identity.so
auth required   pam_lab_mfa.so
```

If the first line succeeds with no prior required failures, evaluation can finish before reaching the MFA line. Having an MFA module installed and referenced in a file does not prove MFA is mandatory.

To express the intended requirement in this minimal model:

```text
# PSEUDOCODE FOR ANALYSIS, DO NOT DEPLOY
auth required pam_lab_identity.so
auth required pam_lab_mfa.so
```

The designer's expected matrix is:

| Primary auth | MFA | Expectation |
|---|---|---|
| Success | Success | Allow proceeding to next checks |
| Success | Failure | Deny |
| Failure | Success | Deny |
| Failure | Failure | Deny |

This matrix expresses the **AND** logic of the business requirement. In real configs, also examine exact return codes, include branches, skip conditions, how the application invokes PAM, and backend behavior. Never replace a distribution-provided stack with two pseudocode lines.

### 5.2. Why examine error codes beyond "pass" and "fail"?

Authentication systems can encounter nonexistent accounts, unreachable backends, timeouts, or missing data. Not every case equals a user mistyping credentials.

During policy design, define which cases deny access, which route to controlled recovery paths, and what evidence is generated. If config converts every backend failure into "ignore," an infrastructure outage can strip away the very protection required.

Numeric jump rules like `success=1` must also be re-checked whenever lines are inserted or deleted. Reviewers should walk through execution paths verbally and test each branch rather than merely seeing a control line in the file.

## 6. Representative modules and usage scope

### 6.1. pam_unix: traditional Unix accounts and passwords

`pam_unix.so` handles traditional Unix authentication, account/password status, password updates, and session open/close notices. The same module name performs different duties across different management groups.

Credential-passing options are not synonymous:

| Option | Key difference |
|---|---|
| `try_first_pass` | Tries password from prior module, otherwise may prompt again |
| `use_first_pass` | Uses password from prior module; never re-prompts if missing or invalid |
| `use_authtok` | During password change, uses new token set by prior module |

Verify supported options for the exact module and management group. Never blindly transfer `pam_unix` flags onto other modules. Details at [pam_unix(8)](https://github.com/linux-pam/linux-pam/blob/master/modules/pam_unix/pam_unix.8.xml).

In privileged access systems, clarify credential sources. Local accounts, directory accounts, and break-glass accounts may require distinct evaluation paths. Any local fallback must be a tested decision with explicit account scope; never turn primary identity outages into an arbitrary chance to try another source.

### 6.2. pam_access: user and source access conditions

`pam_access.so` enforces access controls based on identity and source data supplied by the application. `accessfile` can point to a dedicated policy file. The module manual explains policy file evaluation at [pam_access(8)](https://github.com/linux-pam/linux-pam/blob/master/modules/pam_access/pam_access.8.xml).

Lab policy example:

```text
# /etc/security/access-pam-lab.conf — EXAMPLE ONLY
+ : (ops-linux) : 192.0.2.0/24
- : ALL         : ALL
```

The example intends to allow the operations group from the test source range while denying everything else within this policy's scope. `192.0.2.0/24` is a documentation address range; substitute appropriate lab values.

Actual outcomes depend on data passed by the application to PAM. If all connections traverse a gateway, the target host may see only the gateway address. Never treat that IP as meaning "the engineer's personal device was verified."

Source-based access rules are also not a list of allowed commands. Passing this check leaves operational privileges to be governed by appropriate authorization mechanisms.

### 6.3. pam_faillock: tracking failures and policy lockouts

`pam_faillock.so` tracks authentication failures. Positions `preauth`, `authfail`, and `authsucc` serve distinct roles; misordering breaks lock-status checks, failure recording, or success resets. Follow configurations suited to your stack and version per [pam_faillock(8)](https://github.com/linux-pam/linux-pam/blob/master/modules/pam_faillock/pam_faillock.8.xml).

For administrative hosts, design questions also include:

- Can an attacker intentionally lock out operational accounts?
- How are recovery accounts handled if the primary identity system fails?
- Does local lock state diverge from directory lock state?
- Who is authorized to unlock, via what workflow, and with what evidence?

Suitable testing uses dedicated lab accounts and bounded attempts. Never lock out a production on-call account just to figure out recovery afterward.

### 6.4. pam_limits: session resource limits

`pam_limits.so` belongs to `session`, applying resource limits per module config. Documentation details config sources and scope at [pam_limits(8)](https://github.com/linux-pam/linux-pam/blob/master/modules/pam_limits/pam_limits.8.xml).

Example limit snippet for a lab group:

```text
# EXAMPLE limits policy for lab
@ops-linux soft nofile 4096
@ops-linux hard nofile 8192
```

This is not command-level least privilege. Limiting open file descriptors does not answer whether an engineer may modify payment service configurations.

Also distinguish PAM-opened user sessions from daemons launched by a service manager. Never assume changing login session limits immediately updates limits for running background services.

## 7. SSH: enabling PAM does not prove MFA

In OpenSSH portable builds supporting PAM, `UsePAM yes` enables PAM integration; account and session processing still apply to non-password authentication types. Public keys do not automatically traverse the same `auth` path as passwords or keyboard-interactive. Combining keys with an interactive PAM step requires configuring an appropriate authentication method chain. Details are specified in [OpenSSH portable's sshd_config](https://github.com/openssh/openssh-portable/blob/master/sshd_config.5).

In a lab, an intent-illustrating snippet might look like:

```text
# SNIPPET ILLUSTRATING INTENT, NOT A COMPLETE SSH CONFIG
UsePAM yes
PubkeyAuthentication yes
KbdInteractiveAuthentication yes
PasswordAuthentication no
AuthenticationMethods publickey,keyboard-interactive:pam
```

This snippet enforces an SSH method sequence; it does not guarantee the backing PAM step is an independent, phishing-resistant factor or configured properly. Verify the actual backend and test the login path.

Before deploying, check the installed OpenSSH version, effective config per connection context, and distribution defaults. Never infer defaults on live machines from upstream defaults.

### 7.1. Three tests with distinct value

| Test | What does it prove? |
|---|---|
| Valid key and completing additional step | Intended happy path works |
| Valid key but failing or rejecting additional step | Additional step genuinely blocks access |
| Key only, trying another method or entry door | Uncovers paths violating the combined requirement |

If testing checks only the first row, an MFA bypass branch can still exist.

Beyond interactive shells, review command-execution SSH, file-transfer subsystems, and automation accounts within allowed scope. These paths serve different purposes; human interactive flows should not be copied verbatim onto pipelines and then patched with broad exceptions.

## 8. From login to sudo: keep authentication and authorization questions separate

Suppose the engineer passes SSH and wants to run:

```bash
sudo systemctl restart billing-api.service
```

There are at least two sets of questions:

1. Does the requester pass `sudo`'s required authentication and account checks?
2. Does `sudo` policy permit running this command, with this target identity, arguments, and current conditions?

A successful PAM check must never be interpreted as permission to run every root command. Command lists, target users, environment constraints, and shell escape risks belong to authorization policy.

Similarly, no new prompt appearing does not automatically mean PAM is broken. The tool may be using cached authentication state or policy may not require authentication there. When testing, record cache/timestamp state, session context, and effective policy.

In a JIT design, a 20-minute approved privilege needs clear answers:

- Which component grants and revokes privilege?
- Which component checks privilege on the next invocation?
- How long can caches extend stale decisions?
- How are sessions or processes started before expiration handled?
- What evidence links approval requests to target-host operations?

Linux-PAM can participate in this design, though adding one module does not build a complete JIT lifecycle.

## 9. Designing behavior when dependencies fail

When authentication or policy depends on external services, network failures are a design input, not an edge case to skip during testing.

Example operational requirements for a sensitive environment:

| Scenario | Sample design decision |
|---|---|
| Normal account, valid policy, backend available | Follow standard access path |
| Backend unreachable | Deny standard path and log reason |
| Incident requiring identity infrastructure recovery | Use approved break-glass path |
| Temporary privilege expired | Grant no new privileged access |
| Log collector fails | Follow approved decision for that asset tier; emit alert |

This is a **sample business requirement**, not universal configuration advice for every organization. Systems with different availability needs may choose differently, provided trade-offs are documented.

Break-glass requires identifiable accounts, protected credentials, minimal necessary rights, activation criteria, alerts, and post-use reconciliation. Adding a skip line for all admin group members to "avoid losing access" does not create an auditable break-glass process.

If caching or offline mode exists, test cases where an account was just revoked yet the host lacks updates. Expectations must state acceptable stale-data windows and how that risk is retired.

## 10. Observing the system without altering policy

The following commands are suggestions for authorized Linux lab hosts; do not run them on systems housing unrelated documentation.

```bash
# Read manuals matching the installed version
man 8 pam
man 5 pam.d
man 8 pam_unix
man 8 pam_access
man 8 pam_faillock
man 8 pam_limits

# Inspect primary services; filenames may vary by system
sed -n '1,200p' /etc/pam.d/sshd
sed -n '1,200p' /etc/pam.d/sudo

# Find references in local configurations
grep -R -n -E 'include|substack|@include' /etc/pam.d

# Inspect effective SSH config for a sample lab connection
sudo /usr/sbin/sshd -T \
  -C user=ops-lab,host=client.lab,addr=192.0.2.10

# Validate SSH config; does not replace live PAM testing
sudo /usr/sbin/sshd -t
```

Substitute binary paths, users, and context for your lab host. Reading configs/logs may require administrative privileges per system policy.

Passing `sshd -t` does not certify that every PAM module loads, backends respond properly, or deny branches work. Configuration checks and behavioral tests complement each other.

For logs, use your distribution's active source, such as SSH service journal entries or configured auth log files. Service names may be `ssh`, `sshd`, or others; never treat absence under one hardcoded name as proof no events occurred.

```bash
# Use only a unit present on the lab host
sudo journalctl -u sshd --since "10 minutes ago"

# Check limits inside the active test session
ulimit -Sn
ulimit -Hn
```

Never collect `/etc/shadow` contents, passwords, OTPs, tokens, or private keys as evidence. Analysis data consists of test identity, access path, timestamps, results, reasons, and configuration version used.

## 11. Practical exercise: building a dossier for an administrative entry door

### 11.1. Preparation

Use a VM with snapshots or an environment with tested recovery mechanisms. Create distinct test identities: an authorized user, an out-of-scope user, and an account for lock-state testing.

Before making changes, ensure:

- Usable console or out-of-band management channel.
- Pre-change configuration backup and distribution-appropriate restoration method.
- One open admin session paired with testing via **independent new sessions**.
- List of affected services, including those sharing stacks.
- Expected outcomes for allow, deny, and dependency failures.

Keeping an old session reduces testing risk; it does not prove the new configuration permits logging back in. Never close recovery channels before verifying new access paths.

### 11.2. Recording an access transaction

For each test run, complete these fields:

```text
test_id:
change_id:
host_id:
time_utc:
actor_test_account:
entry_point:
authentication_methods:
pam_service:
management_group_under_test:
configuration_revision:
expected_result:
actual_result:
evidence_reference:
recovery_required:
```

This is a lab-proposed evidence template, not a mandatory Linux-PAM log schema. If a log source lacks a field, document how it correlates from elsewhere; never fabricate values to make records look complete.

### 11.3. Test matrix

| Test case | What to observe |
|---|---|
| Valid user, valid credentials, valid source | Access succeeds per design |
| Valid user, invalid credentials | Denied with appropriate reason |
| Out-of-scope user with valid credentials | Access policy still blocks |
| Valid key without completing secondary step | No unintended key-only bypass |
| Expired or revoked account | New access obeys policy |
| Backend unreachable | Behavior matches approved failure decision |
| Lab account exceeds failure threshold | Lockout and unlock behave per design |
| Another service sharing the stack | No unintended side effects |
| Session opened prior to revocation | Separate finding recorded on existing session |
| Rollback to prior config | Recovery path and fresh logins work |

Do not try to trigger every outage in production just to complete the table. Labs should simulate key conditions; production rollouts use canaries, monitoring, and explicit stop conditions.

### 11.4. Lab completion criteria

Learners should trace a path from application to module, explain at least one passing branch and one failing branch, and point out which mechanism decides privileged command execution rights.

A dossier is satisfactory when someone else can reproduce the test cases from recorded details, clearly distinguishes observed facts from interpretations, and identifies exact configuration revisions. "Login worked" or "PAM logged something" is insufficient to conclude all controls work.

## 12. Symptom-based diagnostics

| Symptom | First things to check |
|---|---|
| Someone gets in despite a new block rule | Right service; is the management group invoked; is there an early exit branch |
| Key logs in without seeing MFA | SSH AuthenticationMethods chain and actual `auth` path |
| Authentication succeeds yet access is denied | `account` results, service policies, and account status |
| Console works while SSH is blocked | Stacks, source data, and distinct conditions of both entry points |
| Login works but privilege elevation fails | `sudo` policy and `sudo`'s own PAM flow |
| Multiple apps fail after a small edit | Shared stacks, profile generators, modules/dependencies |
| Config file reverts after manual edit | Profile management tools or automation owning the file |
| Limits changed yet running processes unchanged | Sessions created before the change or processes bypassing PAM |
| Account shows locked while directory tools show unlocked | Distinguish local lock state from external identity source |

A useful diagnostic sequence is: identify entry door, capture exact timestamps and outcomes, trace effective stack, verify modules/dependencies, then compare against expectations.

Avoid fixing errors by turning every failing line into `optional`. That may restore logins while stripping away the very control intended. Remediate or revert the specific cause cleanly, then re-run both allow and deny cases.

## 13. Protecting PAM changes as privileged changes

Anyone able to edit PAM configurations or swap modules can directly alter authentication gates. Therefore, modify permissions for these components belong inside privileged access inventories.

A reviewable change should state:

1. Business requirement and affected access paths.
2. Authoritative file or managed profile source.
3. Modules/packages, versions, options, and rationale.
4. Allow, deny, dependency-failure, and rollback flows.
5. Fresh-session test results, including shared-stack services.
6. Approver, implementer, timestamps, and rollout evidence.

Roll out first to a small host group representative of OS versions and access patterns. A config working for local users in a lab does not prove it works for directory accounts, automation, or proxied/gateway networks.

Drift alerts should watch both config files and executable packages/modules. Retaining before-and-after versions during incidents helps distinguish policy bugs, module bugs, and dependency failures.

Logging session open/close is not equivalent to recording all commands or screens. If audit needs operation contents, design corresponding capture mechanisms and link them to identity, access requests, and target hosts.

## 14. Comprehensive scenario

An organization requires engineers to administer production hosts only after approval, using keys plus a secondary factor, connecting via a gateway, and restarting only one service within the granted window.

Proper breakdown:

| Requirement | Component requiring verification |
|---|---|
| Pre-access approval | Workflow and entitlement system with decision trail |
| Key combined with secondary factor | SSH method chain and auth stack/backend |
| Access strictly via gateway | Network controls and source policy with accurate data |
| Account remains active | `account` checks on the corresponding access path |
| Run only granted commands | Command authorization policy and elevation context |
| Expiration after JIT window | Revocation, caching, and handling of live sessions |
| Operations traceable | Correlatable logs and appropriate operation capture |

Suppose a test shows users get in with keys alone. That does not necessarily prove the MFA module is broken; the SSH config may not have required invoking that step. Inspect both method chains and stacks.

Suppose a user is blocked from new logins upon expiration yet retains an old root shell. New access control and existing session control show two different outcomes. Reports must preserve both findings to complete revocation design.

Suppose logs show only the gateway address. Never infer that personal workstation IPs were verified at the host. Correlate gateway and host data using timestamps, connection IDs, or appropriate linking mechanisms.

## 15. Self-check

1. Why does an MFA line inside a PAM file not prove MFA is enforced?
2. How does the difference between `auth` and `account` affect SSH key logins?
3. When can placing a `sufficient` module at the top of a stack break business requirements?
4. Why does a passing `sshd -t` check still require testing a fresh login session?
5. What decides which root commands a user may run after authenticating successfully?
6. When privileges expire, how does the system handle existing sessions?
7. What evidence distinguishes a local lockout from a directory account disablement?

A sound answer always ties conclusions to the application, service, management group, path, and test conditions. Mastering those relationships lets you use Linux-PAM as a clear checkpoint in a privileged access management program while accurately assigning remaining responsibilities to other components.

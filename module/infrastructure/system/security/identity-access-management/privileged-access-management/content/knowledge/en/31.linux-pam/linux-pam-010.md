# Temporary root access on Linux

## 1. Problem statement: fixing systems without keeping standing root

An on-call engineer needs to restart a failing service on a Linux host. If that person's account always belongs to a group permitted to run every command via `sudo`, administrative privilege persists before and after the incident. A single compromised account, SSH key, or session can become a permanent root access path.

**Temporary root access** means granting the ability to perform tasks with root privilege within a defined scope and timeframe. Access must bind to identity, target resource, justification, permitted tasks, expiration timestamp, and usage evidence. Once work finishes or grant conditions cease to hold, the system must revoke privileges per policy.

In the Linux PAM chapter, distinguish two meanings:

- **Privileged Access Management** governs the privileged access lifecycle: request, approval, provisioning, monitoring, revocation, and auditing.
- **Pluggable Authentication Modules** is the framework integrating authentication and account checks across many Linux programs. PAM checks occur only where applications invoke them; they do not automatically create a complete JIT lifecycle for every root process.

This lesson focuses on managing privileged rights on Linux. Illustrative commands describe actions in an authorized lab environment; do not run them directly on production machines.

## 2. Objectives and limits of temporary access

A well-formed grant answers six questions:

| Component | Question to answer | Example |
|---|---|---|
| Identity | Who is accountable for the action? | Personal account `opsdemo`, authenticated via IdP |
| Resource | Where is the access effective? | Host `app-lab-01` |
| Action | What may be done as root? | Restart strictly `pam-demo.service` |
| Time | When does it start and end? | A 15-minute window |
| Conditions | Which approvals and contexts must remain valid? | Open incident ticket, valid MFA, and compliant device |
| Revocation | What is blocked at expiry and how are running jobs handled? | Block new commands; apply separate policy to running sessions |

**Just-in-Time (JIT)** reduces how long privilege exists. **Just Enough Administration (JEA)** restricts granted capabilities. A 15-minute full root window provides JIT without necessarily providing JEA.

For a service restart, prefer a controlled action. Grant a root shell only when work genuinely cannot be accomplished with narrower rights and appropriate monitoring and revocation controls exist.

### Temporary root does not create restricted root

Once a user controls full root in a normal Linux environment, they can edit configurations, create new access paths, schedule tasks, modify services, or tamper with local control tools on that same machine. Short duration does not prevent those actions while privileges remain active.

Therefore, full root cannot be treated as a time-limited sandbox. For adversarial threats or high-risk tasks, combine narrow rights, isolated resources, off-host monitoring, and trust recovery processes. A timer running on the exact host where the user holds root cannot reliably enforce limits against a user determined to disable it.

## 3. Distinguishing expiration types

Systems typically track multiple clocks. Calling all of them "TTL" leaves revocation designs incomplete.

| Expiration type | Subject expiring | What does NOT happen automatically |
|---|---|---|
| Approval expiration | Decision authorizing access | Does not necessarily close already granted sessions |
| Grant expiration | Ability to use an issued grant | Does not stop already launched root processes |
| Certificate or token expiration | Ability to use credentials as checked by systems | Does not cut already authenticated SSH connections |
| Session expiration | Access channel or broker-managed session | Does not reliably stop background jobs or system services |
| Sudo auth cache timeout | Whether a password re-prompt is needed | Does not remove rules from sudoers |
| Maximum task duration | A single supervised execution | Does not guarantee rolling back changes or stopping all descendants |

For example, an SSH certificate expiring at 10:15 does not mean every process from a session opened at 10:05 stops at 10:15. Certificates are usually checked during connection setup, whereas connection and process lifecycles are separate matters.

Similarly, setting `timestamp_timeout=0` in sudo forces re-authentication per sudo configuration. It does not define that sudo privileges exist for 15 minutes.

Explicitly define two separate requirements:

1. **Block new usage:** after expiration, no new sessions or privileged actions may start.
2. **Handle active work:** sessions, processes, or jobs started prior to expiration are stopped, allowed to continue under control, or handed off to another operator.

If the system satisfies only the first requirement, never report that all root capability has vanished.

## 4. Lifecycle of a grant

A grant should carry a unique ID, such as `GRANT-2087`, and trackable states:

```text
REQUESTED -> APPROVED -> PROVISIONING -> ACTIVE -> REVOKING -> REVOKED
                 |             |           |
                 |             |           +-> EXPIRED -> REVOKING
                 |             +-> FAILED -> CLEANUP_REQUIRED
                 +-> CANCELLED

Denied request: REQUESTED -> DENIED
```

State names are illustrative, not a mandatory schema for any single product.

### Request and approval

The requester provides purpose, target machine, task scope, needed duration, and related ticket. User identity must be strongly authenticated; merely logging into a PAM portal is not automatically sufficient for sensitive root actions.

Approval may come from human approvers or automated policies for standardized tasks. Either way, record policy version and conditions leading to the decision. Never allow users to turn a "restart service" request into a root shell at execution time.

### Provisioning and activation

The system marks `ACTIVE` only after confirming privileges are applied on the exact target. An approved request whose provisioning fails is not a usable grant.

Before activating, re-verify duration and approval status. If a request sat awaiting provisioning until past expiration, never mint a fresh full window simply because provisioning just completed.

### Revocation and closure

Expiration, early completion, approval cancellation, account lock, or risk signals can all trigger revocation. Revocation outcomes should distinguish:

- New usage blocked.
- Provisioned configuration removed.
- Running sessions and jobs handled per policy.
- Related credentials revoked or rotated.
- Evidence and any remaining exceptions recorded.

`REVOKED` must represent a verified state, not merely "sent a privilege-removal request."

## 5. Choosing mechanisms suited to the task

### 5.1. Broker executing predefined tasks

The user invokes a named task with validated parameters. The broker verifies the grant right before execution, then uses a managed privileged mechanism to run the task on the target host.

This generally fits repetitive operations like restarting approved services or gathering bounded diagnostic bundles.

Designs must control all inputs. If arguments accept script names, arbitrary paths, or shell-concatenated strings, a "fixed task" becomes arbitrary command execution.

### 5.2. Sudo with temporarily provisioned narrow rules

The management system creates a rule for a personal account and specific task, then deletes it according to the grant lifecycle.

Advantages include leveraging familiar Linux mechanisms and retaining caller traces. However, an ordinary sudo rule does not automatically gain a TTL just because its filename holds a timestamp. You need components managing expiration, cleanup, and verification.

Also check other privilege sources such as legacy rules, admin groups, or included sudo configurations from elsewhere. Deleting one JIT rule has no effect if the same user still holds `ALL=(ALL) ALL` from another source.

### 5.3. Temporary privileged groups

Some systems grant privileges by adding users to administrative groups. This integrates easily, yet scope can be broad and identity lifecycles are more complex than they look.

Removing a user from a group in the identity source does not immediately update supplementary groups attached to running processes. NSS/SSSD caches, fresh logins, and how applications check permissions also affect outcomes.

Therefore, checking directory membership alone is insufficient. Identify which program makes the authorization decision, where it reads data, how long it caches, and how existing sessions are affected.

### 5.4. Short-lived SSH certificates or credentials

Short-lived credentials reduce reuse of stale credentials and bind identity to access windows. Yet login privilege and root elevation remain two separate layers.

If a certificate only allows logging into a regular account, granting sudo still needs separate policy. If logging in directly as root, resolve personal user accountability, session revocation, and full-root risks.

Never issue a shared root password and treat grant expiration as erasing knowledge of that password. Exposed credentials must be treated as disclosed to the recipient; revocation may require rotation and inspecting related usage paths.

## 6. Access grant model for a single service restart

Suppose ticket `INC-2087` requests restarting `pam-demo.service` on `app-lab-01`. The operator is `opsdemo`.

A request record can be modeled as:

```yaml
requestId: REQ-2087
subject: opsdemo
target: app-lab-01
action: restart-pam-demo-service
reason: "Restore service in lab per INC-2087"
approvalId: APR-2087
notBefore: "2026-11-27T10:00:00+07:00"
expiresAt: "2026-11-27T10:15:00+07:00"
maxActiveSessions: 1
allowRootShell: false
renewalRequiresApproval: true
```

This is **illustrative data**, not configuration to drop verbatim into a product. The product or control plane must define how each field is enforced; storing fields alone does not enforce policy.

### 6.1. Ensuring the task is genuinely narrow

Before allowing a restart, verify:

- The invoked binary and actual path belong to the target host's trusted configuration.
- Service names are fixed, never arbitrarily supplied by users.
- Unit files, drop-ins, executables, scripts, environment files, and resources influencing privileged execution are protected from the grant recipient.
- The service does not read plugins or configs editable by the user to run higher-privileged code.
- The account holds no alternate admin path rendering grant limits meaningless.

For example, if the user can edit a script called by `ExecStart` as root, service restart privileges can become user-supplied root code execution.

Restricting to "one command" only holds value when the objects that command depends on are also protected.

### 6.2. Sudoers illustration in a lab

After verifying paths and sudo version in the lab, a minimal rule may look like:

```sudoers
Defaults:opsdemo timestamp_timeout=0
opsdemo ALL=(root) PASSWD: /usr/bin/systemctl restart pam-demo.service
```

This rule illustrates letting the right account run the exact command line as root. It **contains no expiration mechanism** and is not a complete production configuration.

Notes to read alongside the example:

1. `ALL` in the host position is not the grant's target machine list. Distributing files strictly to authorized hosts must be controlled by provisioning.
2. `PASSWD` does not automatically configure MFA. How sudo authenticates depends on sudo policy and environment auth integrations.
3. `timestamp_timeout=0` controls authentication caching, not revoking the rule after 15 minutes.
4. Sudo privileges are cumulative across configurations. A narrow rule does not restrict a broader rule the account also holds.
5. Do not add wildcards, do not allow `sh -c` with arbitrary input, and do not grant unit editing rights just to work around operational errors.
6. Do not assume shell-escape restriction flags turn a root shell or general-purpose program into a safe environment.

In real systems, provisioning must validate syntax with appropriate tools like `visudo`, ensure sudoers ownership/mode, apply changes consistently, and inspect effective configuration. Verify `systemctl` paths on target hosts rather than blindly copying examples.

### 6.3. Responsibilities of the grant manager

The grant manager must bind rules to `grantId`, account, target machine, and absolute timestamps. It is responsible for:

- Not applying privileges before `notBefore`.
- Not activating privileges if approval was cancelled or expired.
- Blocking new usage per designed mechanism.
- Removing provisioned rules after the grant ends.
- Detecting and cleaning leftover privileges after failures or reboots.
- Recording actual outcomes rather than merely logging "cleanup ran."

When using local rules plus a timer to delete rules, evaluate cleanup latency and timer-failure scenarios. Never describe `expiresAt` as a hard enforcement boundary if users can still exercise privileges until the rule gets deleted.

For tighter checks on new commands, use a broker or trusted execution checkpoint verifying the grant. Yet checks must tie to actual operations; a check at session start does not suffice for all subsequent commands.

## 7. Checking authorization right at the point of use

Reasoning for an allow decision:

```text
allow =
    authenticated_identity
    AND valid_approval
    AND grant_is_ACTIVE
    AND notBefore <= trusted_time < expiresAt
    AND exact_resource_match
    AND action_and_args_within_scope
    AND risk_conditions_satisfied
    AND session_limits_not_exceeded
```

This is a decision model, not a complete authorization program.

Enforcement points must sit where users cannot bypass them. If a broker checks once and then hands back a root credential usable directly outside the broker, later uses may bypass this decision entirely.

### Race conditions around expiration

Suppose a request arrives at 10:14:59 but waits in a queue until 10:15:03 to execute. Re-check before starting the task; queue entry time must not become an infinite license.

Similarly, approval can be cancelled between session creation and command execution. Systems must define the boundary between "accepted" and "started," while handling in-flight revocations.

Not every race window can be eliminated by a single timestamp expression. Designs must define decision points, acceptable lag, and how post-revocation actions are detected.

### Time and state sources

Use server time or system-controlled time sources to judge expiration, never client-supplied timestamps.

For measuring intervals within a single process, monotonic clocks prevent some effects of wall-clock adjustments. For grants surviving reboots or spanning multiple nodes, durable timestamps and state recovery mechanisms are still required. An in-memory timer alone cannot ensure privileges expired across a host reboot.

Policies must state tolerable clock skew, desynchronization handling, and behavior when grant state is unreadable.

## 8. Revocation: from blocking new commands to handling live remnants

Revocation is not a single action. Work divides into four layers.

### 8.1. Provisioned privilege layer

Delete JIT rules, remove memberships, or disable broker permissions. Then verify no paths belonging to the grant allow new privileged actions.

Actions must be targeted. Never wipe broad sudo configs or all memberships simply because one request expired.

Grants can overlap. If two tickets grant the same privilege to one person, closing the first grant must not break the second. Conversely, a faulty reference counter must not keep privileges alive after all grants end.

### 8.2. Credential and cache layer

Revoke tokens, capabilities, or credentials per supported mechanisms. If credentials were exposed to the user, locking the retrieval UI does not erase them from memory or copies.

`sudo -k` or `sudo -K` affect sudo's timestamp cache for the invoking user; they do not delete sudoers rules, change root passwords, or terminate root processes.

With SSH certificates, verify policies for new connections and handling of prematurely revoked credentials. Never assume every node instantaneously reflects identical state amidst caching or network partitions.

### 8.3. Session layer

The system must identify which sessions belong to the grant. Broker-managed channels or corresponding login sessions may need closure per policy.

Closing an SSH connection does not mean all related processes stop. Session multiplexers, detached processes, scheduled jobs, and system services can have different lifecycles.

Killing all sessions of a user can also disrupt unrelated work outside the grant. Therefore, bind sessions to grants and apply clearly scoped cleanup actions.

### 8.4. Process and persistent-change layer

Removing privileges does not undo completed actions. The following may persist:

- Already spawned root processes.
- Newly started services.
- Tasks scheduled to run later.
- Modified files, keys, or configurations.
- New credentials or access paths created during the grant window.

Tasks can be grouped in scopes/cgroups with timeouts to aid tracking and group termination. However, full root can alter local mechanisms; never treat cgroups as an immutable boundary against unrestricted root subjects.

If out-of-scope behavior is detected, escalate to incident response and verify host trustworthiness. A "grant revoked" event does not prove the target host remained unmodified.

## 9. Selecting policies for work running past expiration

Two common models:

| Model | Behavior upon grant expiration | Best suited when |
|---|---|---|
| Block new starts | Reject new tasks; running tasks monitored until completion | Fixed-scope tasks with high disruption risk |
| Terminate session or task | Block new tasks and force active operations to stop | Interactive sessions or safely stoppable tasks |

No single choice fits every workload. Abruptly killing a write operation can corrupt state; letting a root shell linger indefinitely breaks time-bounding goals.

A practical policy may specify:

- Single restart: authorize at start time; monitor outcome to completion within a defined max runtime.
- Interactive session: warn prior to expiry and terminate via session management if not validly renewed.
- Long migrations or changes: require separate plans with time bounds and safe checkpoints; never request a short grant and secretly extend it via background processes.
- Expiration during hazardous states: documented exception workflow with accountable owner and explicit end time.

Set clear user expectations before granting access. If a grace period exists to wrap up safely, that grace period must itself be a bounded policy, not a cleanup bug given a friendly name.

## 10. Renewals, multiple sessions, and overlapping grants

Renewal is a fresh decision. Users must not automatically refresh TTLs by opening tabs, sending heartbeats, or logging back in.

Upon renewal:

1. Re-evaluate justification and risk conditions.
2. Approve per matching policy.
3. Record old deadline, new deadline, and deciding person or policy.
4. Apply changes consistently at enforcement points.
5. Notify success only after verification, not when the request is merely queued.

Limits to consider include total continuous privilege duration, maximum renewal count, concurrent sessions, and accessible host count.

If a user holds three sessions under one grant, revoking one session does not revoke the grant. With two independent grants, determine which grant each session uses and where effective privileges originate.

Operators can also keep old shells open after group privileges change. Revocation tests must cover both pre-change sessions and fresh sessions, not just logging in once to conclude.

## 11. Behavior during disconnects or control-plane failures

Temporary privileges require explicit disconnect policies.

### Unable to verify new grants

The safe default for JIT tasks is denying new issuances or uses when mandatory conditions cannot be verified. Never auto-grant privileges merely because the approval service is slow.

Operational needs may still require emergency access. That must be pre-designed break-glass with dedicated scope, authentication, monitoring, and post-event review—not silent fallback to shared root.

### Target machine unreachable

If a node misses a revocation command, know whether privileges expire locally at the enforcement point or rely completely on remote cleanup. The central system must display an unconfirmed state rather than marking success simply because a message was sent.

If grants are cached for offline operation, bound cache duration and scope, handle early revocations not yet delivered to nodes, and state the resulting risk window explicitly.

### Reboots and recovery

After reboot, enforcement components must restore or reconcile grant state before allowing continued usage. Persisted local rules on disk must never turn a 15-minute grant into multi-day access.

Periodic reconciliation should detect:

- Rules or memberships lacking valid grants.
- Expired grants whose configurations still exist.
- Sessions lacking grant owners.
- Unresolved cleanup failures.
- Drift between control plane and target hosts.

Reconciliation assists recovery; it does not replace enforcement checkpoints if immediate blocking at time boundaries is required.

## 12. Monitoring and audit evidence

Every event sequence should link via `requestId`, `approvalId`, `grantId`, `sessionId`, and target host. These identifiers separate legitimate actions from out-of-ticket privilege use.

Evidence must be sufficient to answer:

- Who requested, who approved, and which conditions applied?
- Which rights were granted, on which machine, during which window?
- When did privileges actually become usable?
- Which commands or tasks were allowed or denied?
- When was revocation requested, and was each revocation step confirmed?
- Did any sessions, tasks, or errors persist past expiration?

Example timeline:

```text
10:00:00  REQ-2087 approved per policy version 12
10:00:04  GRANT-2087 ACTIVE on app-lab-01
10:03:11  opsdemo starts restart-pam-demo-service
10:03:14  Task completes, exit status recorded
10:15:00  Grant expires; enforcement point rejects new requests
10:15:02  Local configuration cleanup confirmed
10:15:03  Grant session and task reconciliation completed
```

In this example, blocking at 10:15:00 and cleanup at 10:15:02 are two distinct events. If the system only blocks after cleanup completes, timelines must accurately reflect that reality.

Never store logs solely on a host where the recipient holds full root. Forward critical events to independent storage, control read/delete rights, and monitor for log stream interruptions.

Session recording aids investigations yet cannot guarantee visibility of every action, particularly when users hold alternate channels or root rights to tamper locally. Never treat terminal captures as sole evidence.

Minimize placing secrets in commands, arguments, output, and recordings. Masking UI displays after logs are written does not erase secrets in original storage.

## 13. Verification in the lab

Lab goals are confirming privileges appear on time, within scope, and vanish per policy. Use recoverable lab hosts, test accounts, and harmless services.

### 13.1. Before granting

Confirm the account holds no standing administrative privileges and no other interfering grants exist. Record effective configuration from lab management mechanisms.

Useful observation commands:

```bash
# Identity and groups of the current shell process
id

# Group info queried for the account via system mechanisms
id opsdemo

# Sudo privileges displayed by current policy for the user
sudo -l
```

`id` in the current shell and `id opsdemo` can reflect two different views immediately after membership changes. Never use a single output to infer every process sees the same state.

`sudo -l` may require authentication and depend on local configuration. Listing privileges does not replace testing an action through the actual enforcement point.

### 13.2. During the access window

After the grant transitions to `ACTIVE`, run the approved task:

```bash
sudo /usr/bin/systemctl restart pam-demo.service
```

Run this only if lab paths and service names are verified. Verify service outcome and audit events linked to account, grant, and target host.

Test that an ungranted task is denied. Pick a harmless, lab-permitted test, such as asking the broker to execute an action ID outside the allowlist. Never run destructive commands to "check if I have root."

### 13.3. After expiration

Retry the exact same action through the same access path. Distinguish failures caused by grant expiration from authentication errors or service unavailability.

For example, `sudo -n` failing because a password prompt is needed does not prove the rule was revoked. Tests must verify the authorization decision rather than merely recording a non-zero exit code.

Check both sessions opened prior to expiration and fresh sessions. Reconcile local rights, broker state, credentials, sessions, and tasks against chosen policies.

### 13.4. Minimum scenario matrix

| Scenario | Outcome to observe |
|---|---|
| Use privilege before `notBefore` | Denied |
| Right person, right host, right task, within window | Permitted with audit event |
| Valid grant on wrong host or wrong task | Denied |
| Request queued past `expiresAt` | Re-checked prior to execution |
| Grant expired, new request opened | Denied at committed time boundary |
| Approver cancels access early | Revoked per policy with confirmation |
| Grant closed while old session exists | Session handled per policy, not inferred from fresh session |
| Grant expires while task is running | Stop or supervised-continue rule enforced |
| Target host reboots during grant window | Expired grant is never resurrected |
| Cleanup fails | Incomplete status flagged, alerted, and reconciled |
| Two overlapping grants | Right grant revoked without retaining or wiping the other |
| Lost connection to control plane | Offline behavior stays within documented bounds |

Every test needs evidence from the enforcement point. Never rely solely on a PAM portal screenshot showing "Expired."

## 14. Common mistakes and fixes

### "Add to sudo group then remove later and we're done"

This can grant full rights, hit identity caches, leave privileges in old sessions, and miss running root processes. Fix by favoring narrow tasks, tracking grants to enforcement points, and checking existing sessions.

### "Setting sudo timeout to 15 minutes expires privileges after 15 minutes"

Authentication cache duration differs from privilege lifetime. Fix with explicit grant management and revocation mechanisms, then test usage after properly re-authenticating.

### "When the SSH certificate expires, all root sessions stop"

Credentials and connections have distinct lifecycles. Fix with session and active-task policies; verify behavior on managed access paths.

### "Running one editor as root is still just one command"

Editors and multi-purpose utilities can write files, spawn other programs, or offer shell escapes. Fix with specialized actions or designed, controlled configuration-edit workflows—never use binary count as the sole measure of privilege scope.

### "Sending the revoke command means it's revoked"

Target hosts may be offline or cleanup may fail. Fix with pending-confirmation states, controlled retries, reconciliation, and live path checks.

### "Root for only 5 minutes needs no check on persistent changes"

Five minutes suffices to plant persistent access paths. Fix by narrowing capabilities, protecting dependent resources, monitoring off-host, and reviewing changes proportional to task risk.

### "Auto-renewal keeps users from getting interrupted"

If every heartbeat extends access, privileges become standing. Fix with re-evaluation, continuous duration caps, and retaining renewal approval evidence.

## 15. Case study exercise

An operations team deploys the following mechanism:

1. Users request root for emergency tickets.
2. The system adds accounts to an administrative group for 20 minutes.
3. Users open `sudo -i`, then launch a background job.
4. After 20 minutes, the control plane removes membership and marks `REVOKED`.
5. The root session stays alive; the node loses connectivity before receiving extra cleanup commands.

Analyze the following points:

- Did the system revoke the privilege-granting source or all root capability?
- Do the active root session, background job, and new membership share the same lifecycle?
- What evidence is needed before marking revocation complete?
- How should offline policies and task termination be designed?
- If the goal is solely restarting a service, is a root shell necessary?

A sound solution replaces root shells with defined restart tasks, checks grants at execution time, enforces deadlines at the enforcement point, and reconciles local configuration. Where work genuinely requires interactive root, disclose root's enforcement limits, govern live sessions and tasks, retain independent evidence, and flag unconfirmed states when nodes go offline.

You cannot conclude live sessions and processes lost privileges merely by deleting one membership entry in a directory.

## 16. Completion criteria for a temporary root access design

A design meets requirements when all of the following can be explained and verified simultaneously:

- Personal identities, resources, and tasks are explicitly bound.
- Privileges are granted within controlled time windows.
- Privileges are narrow enough to perform the task with dependent resources protected.
- New commands or sessions are denied after expiration at committed time boundaries.
- Existing sessions and tasks follow explicit policies.
- Renewals, disconnects, reboots, overlapping grants, and cleanup failures have deterministic behavior.
- Evidence links requests through usage to revocation.
- Full root privilege is never misrepresented as an isolation boundary it cannot provide.

Effective temporary root access is a privileged access lifecycle with active enforcement points and verifiable evidence. TTL is only one part of that lifecycle.

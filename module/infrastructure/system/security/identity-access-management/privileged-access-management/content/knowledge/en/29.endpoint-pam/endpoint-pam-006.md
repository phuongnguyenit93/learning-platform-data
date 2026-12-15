# Elevation by hash

## 1. Goal and use cases

Elevation by hash is a method of precisely identifying an approved file by its hash value, and using that identification as a condition to permit a process to run with higher privileges. In Endpoint PAM, this mechanism lets users remain standard accounts while still performing a specific administrative task, such as fixing a device configuration or running a maintenance tool.

Suppose a support team needs to use an internal tool, `AcmeDeviceRepair` version 2.4.1, to repair a device service. The task arises only a few times a month. Instead of granting long-term local administrator privileges to the whole team, the organization can approve the exact tool build, exact support group, exact managed machines, and exact tested usage.

Tool names, user groups, rules, and change IDs in this lesson are illustrative data. They do not represent any real product or software package.

After this lesson, learners can:

- Distinguish file identification by hash from an elevation authorization decision.
- Collect SHA-256 digests from software builds of verified origin.
- Design rules with clear user, device, and behavioral scope.
- Analyze limitations of hashes regarding parameters, libraries, plugins, and child processes.
- Update, revoke, and retain evidence for a rule across the software lifecycle.
- Set up tests for both permitted cases and cases that must be blocked.

## 2. Which question does a hash answer?

A cryptographic hash function takes input content and produces a fixed-length value. For SHA-256, the output is 256 bits, typically represented as 64 hexadecimal characters.

~~~text
H = SHA256(bytes of the file)
~~~

In a hash-based rule, administrators store the digest of an approved build. When an elevation request occurs, the enforcement mechanism inspects the target file as supported by the product and compares it against the rule condition.

~~~text
Approved file  ── SHA-256 ──> expected hash in rule
Requested file ── SHA-256 ──> observed hash

Hash matches + remaining conditions met → may permit elevation
Hash differs or conditions not met      → do not grant privilege under this rule
~~~

A hash answers the question: "Does the inspected content match the approved build?" It does not by itself answer: "Is that build trustworthy?", "Who may use it?", or "What will the tool do after running?"

### 2.1. Hashes bind to content

With whole-file SHA-256 hashing:

- Renaming or moving a file without altering content does not change the hash.
- Changing content almost certainly changes the hash result.
- Two files with the same name and same version string can still have different hashes.
- x86 builds, x64 builds, or repackaged installers can be distinct artifacts.

Renaming a file to match an allowed application name is not enough to bypass a hash check. Conversely, if a rule checks only the hash, an intact copy of the approved file can still satisfy the content condition in another location.

Some identification or signing mechanisms have their own digest calculation rules. Do not assume every "hash" field equals whole-byte hashing via `Get-FileHash`. During implementation, verify the algorithm, hashed object, and format required by the agent itself.

### 2.2. Choosing an appropriate algorithm and format

In new designs for this lesson, use SHA-256 and store the algorithm name alongside the digest. Do not truncate hashes when placing them in rules or comparing. Hexadecimal casing may be normalized; do not drop characters or match by prefix.

PowerShell provides `Get-FileHash` to compute digests. Microsoft documentation notes SHA-256 as the default and advises against MD5 and SHA-1 for protecting files against attacks or intentional modification. [Get-FileHash documentation](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/get-filehash?view=powershell-7.5).

A hash value is a content identifier with high practical reliability when using an appropriate algorithm, not a mathematical guarantee that collisions cannot exist. In PAM operations, wrong artifact origin or wrong grant scope are usually more direct issues than generating a SHA-256 collision.

### 2.3. Do not confuse with pass-the-hash

Elevation by hash in this lesson concerns hashes of managed executables or artifacts. Pass-the-hash concerns abusing authentication material to access systems under another identity. The two concepts differ in target, purpose, and controls.

Do not place password hashes, credentials, or authentication secrets into application identification rules. A file digest is not an administrative password.

## 3. Accurate identification does not mean proper authorization

Authorization requirements can be expressed with the model:

~~~text
Permit elevation =
    artifact matches approved build
    AND requester is within permitted scope
    AND device is within permitted scope
    AND rule is active and applied
    AND execution context meets conditions
    AND confirmation/approval method completed
~~~

This is a requirements model, not universal syntax or processing order across all products. Each condition must be mapped to actual capabilities of the Endpoint PAM solution. If an important condition cannot be enforced, change how the task is delivered instead of merely writing it in documentation.

| Question | Illustrative evidence | Common mistake |
|---|---|---|
| Which file is this? | SHA-256 and baseline artifact | Looking only at filename |
| Why is the file trusted for the task? | Release origin, testing, approver | Assuming having a hash makes it safe |
| Who gets elevated, and where? | Support group, device group, expiration | Granting the rule to all users |
| What are the privileges used for? | Features, inputs, dependent components | Checking only which process opens |

A hash does not turn a program into a sandbox. A tool with administrative privileges and features to arbitrarily modify the system can still make changes beyond the original objective. To apply least privilege, assess the program's actual capabilities.

Nor should you assume elevation equals adding the user to the Administrators group. The solution may use a different execution context or account. Audit evidence must link the requester to the privileged process, even when request identity and execution identity differ.

## 4. When should hash-based rules be used?

Hashes fit when authorization must bind to a specific artifact and the organization can manage each update.

| Scenario | Suitability | Point to address |
|---|---|---|
| Internal tool changing rarely, narrow task | Good | Store release build and owner |
| Patch needed for a short window | Good | Set expiration and revoke after task |
| Frequently updated application | Usable | Automate intake and approval of new hashes |
| Installer downloading extra payloads | Needs analysis | Bootstrapper hash does not cover all components |
| Shell, interpreter, general admin tool | High risk | Right file can still run arbitrary content |
| Unknown tool sent by user | Insufficient | Verify origin and business need first |

Publisher- or signature-based rules can reduce update work when software changes versions, but the trust boundary changes as well. Shifting from one specific artifact to a broader set of software is a new authorization decision requiring evaluation.

Microsoft Intune EPM is one example offering hash-based identification rules and separate settings for child processes. Product documentation recommends strong identification attributes and avoiding overly broad rules for apps capable of launching other programs. [Create elevation rules in Intune EPM](https://learn.microsoft.com/en-us/intune/epm/create-elevation-rules).

The following sections present design workflows and illustrative scenarios for Endpoint PAM. Do not assume every product shares the same configuration fields, restriction capabilities, or conflict resolution behavior.

## 5. Building a trust chain for the baseline hash

### 5.1. A hash sent by a requester is not an approved hash

Users may submit filename, hash, and usage justification when opening a request. That information helps locate the case, but does not prove the artifact is trustworthy.

If anyone can submit a program's hash and be granted privileges, the system merely replaces "let file run" with "let file's hash run." Computing a digest adds no independent trust source.

In the example, the software management team retrieves `AcmeDeviceRepair` 2.4.1 from a verified internal release repository rather than directly using an attachment supplied by the requester. Only then do they compute the hash and test.

### 5.2. Artifact approval record

The record should link:

1. Task to perform and reason high privileges are required.
2. Business owner and technically accountable person.
3. Release source, version, architecture, and intake timestamp.
4. Artifact stored in a change-controlled repository.
5. Algorithm and hash computed from that exact artifact.
6. Signature verification, malware scan, and testing results, if applicable.
7. Approver, change ticket, and grant scope.
8. Update, revocation, and incident handling plan.

A valid signature does not mean every feature of the software is fit for elevation. An unsigned file also cannot be allowed solely because its hash is very specific. The organization must establish why that specific artifact is trusted and accept its risks.

Storing the artifact and the hash record in a location the requester can modify does not establish two independent verification sources. Protect both the baseline software build and the approval record.

### 5.3. Separating proposal and release authority

The person requesting to use the tool should not self-approve their own elevation. For sensitive tasks, separate the person verifying the artifact from the person publishing the policy.

The software team confirms the release, the system owner confirms the need, and the PAM administrator deploys the exact scope. When small organizations cannot separate every role, still retain a record of who acted and an appropriate independent review step.

## 6. Collecting SHA-256 with PowerShell

The commands below illustrate reading attributes and computing a hash on a lab or artifact-staging machine. They do not create rules, grant privileges, or run the target tool.

Assuming the artifact has been ingested into a protected folder:

~~~powershell
$artifactPath = 'C:\PAM-Lab\Approved\AcmeDeviceRepair-2.4.1.exe'

$artifact = Get-Item -LiteralPath $artifactPath -ErrorAction Stop
$digest = Get-FileHash -LiteralPath $artifactPath -Algorithm SHA256 -ErrorAction Stop

[pscustomobject]@{
    FileName  = $artifact.Name
    FullPath  = $artifact.FullName
    SizeBytes = $artifact.Length
    Algorithm = $digest.Algorithm
    SHA256    = $digest.Hash
}
~~~

`LiteralPath` treats the path as a verbatim value. Specifying `SHA256` explicitly prevents the record from relying on readers remembering the default algorithm.

Digests may be abbreviated when presented on diagrams. Official rules must use all 64 hex characters. Labels like H1 and H2 in this lesson serve only for explanation.

### 6.1. Comparing against an approved digest

The next example requires entering the baseline digest from an independent approval record. The value just computed from the artifact does not automatically become the baseline value.

~~~powershell
$artifactPath = 'C:\PAM-Lab\Approved\AcmeDeviceRepair-2.4.1.exe'
$expectedHash = (Read-Host 'Enter SHA-256 from approved record').Trim()

if ($expectedHash -notmatch '\A[0-9A-Fa-f]{64}\z') {
    throw 'Baseline digest must consist of exactly 64 hex characters.'
}

$actualHash = (Get-FileHash -LiteralPath $artifactPath -Algorithm SHA256 -ErrorAction Stop).Hash

if (-not [string]::Equals(
    $expectedHash,
    $actualHash,
    [System.StringComparison]::OrdinalIgnoreCase
)) {
    throw 'Hash mismatch. Stop workflow, do not overwrite baseline digest.'
}

[pscustomobject]@{
    Artifact = $artifactPath
    SHA256   = $actualHash
    Match    = $true
}
~~~

`Match` equaling `true` only confirms the comparison during this read. It does not prove artifact origin, replace approval, or protect the interval between check and execution.

Do not use a "compute hash then `Start-Process -Verb RunAs`" pattern as a homegrown Endpoint PAM mechanism. Decisions must bind to the actual file executed via the solution's trusted component. Scripts in user context cannot substitute for that protection boundary.

### 6.2. Handling mismatches

A hash differing from baseline may result from choosing the wrong build, auto-updating, repackaging, file corruption, or unauthorized tampering.

A hash mismatch is grounds to deny privilege under the old rule, not by itself proof of malware. Preserve evidence and verify the cause. Never automatically adopt the new hash in place of the approved one.

## 7. Designing rules for a specific task

First test the task with a standard account to identify which part actually needs high privileges. If the application merely writes to a data folder with misconfigured permissions, fixing storage design may be better than elevating the entire application.

Suppose `AcmeDeviceRepair` genuinely needs to repair a machine service. The admin team builds a design sheet:

| Component | Illustrative value | Purpose |
|---|---|---|
| Artifact | AcmeDeviceRepair 2.4.1 x64 | Lock exact tested build |
| Identification | SHA-256 H1, as required by agent | Bind rule to baseline artifact |
| Permitted users | Endpoint-Support-L2 | Narrow audience |
| Devices | Workstation-Repair-Pilot | Limited initial rollout |
| Location | Folder with protected ACL | Reduce ability to modify components |
| Elevation mode | User-initiated, with justification | Record demand |
| Child processes | Only approved components if needed | Control privilege propagation |
| Duration | Tied to release lifecycle and review schedule | Avoid leftover privileges |
| Revocation | Has owner and verification method | Stop usage when needed |

This table describes organizational requirements. Before release, verify which component enforces each row: the agent, device management, or support workflow. Do not treat a condition as protected merely because it appears in a ticket.

### 7.1. Combining identification conditions

Hashes can be combined with protected location, signature, or other attributes if the solution supports the desired logical relationship.

If both hash and path are required simultaneously, verify the product actually uses an AND relationship. Two independent rules can permit a broader set than combined conditions inside one rule.

Do not assume "deny always wins" or "most specific rule always wins." Test how the solution handles duplicate rules, inheritance, precedence, and policy caching. A narrow hash rule is insufficient if the device still has a broader elevation path.

### 7.2. Rule expiration differs from process expiration

Distinguish three milestones:

- The period during which users may request elevation.
- The point at which policy stops permitting new runs.
- How long an already-elevated process continues existing.

Revoking a rule does not automatically guarantee running processes lose privileges or stop. For long-running tools, track processes, handle remaining work, and terminate sessions per platform capabilities.

If the product lacks per-rule expiration, use change management to remove the rule at the designated time and verify endpoints receive the policy. If the requirement is automatic expiration even while offline, server-side removal schedules do not satisfy that requirement.

## 8. Limitation: hash does not cover all behavior

### 8.1. Command-line parameters

One file can offer both narrow operations and powerful operations. Its hash does not change when the user changes parameters.

~~~text
AcmeDeviceRepair.exe --repair-managed-service
AcmeDeviceRepair.exe --load-plugin <user-chosen-path>
~~~

If the program has the second feature and loads arbitrary code, approving the launcher file's hash does not restrict privilege to the service-repair task.

Test parameters, configurations, and input paths. When the product has parameter controls, verify matching logic, quote handling, equivalent paths, and extra options. "Allowed parameters" in documentation does not automatically become enforcement.

If it cannot be narrowed sufficiently, deliver the operation via a dedicated tool or administrative service with an input-validating interface. That component must also be assessed; adding a wrapper does not inherently make the underlying program safe.

### 8.2. DLLs, plugins, and configurations

The EXE's hash does not measure every loaded library and plugin. If dependencies reside in user-modifiable folders, the EXE still has the right hash yet behavior can be affected.

Microsoft describes the risk of applications loading DLLs from attacker-controlled locations, especially when running with administrative privileges. [Dynamic-Link Library Security on Windows](https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-security).

Inspect:

- Folder containing the EXE and dependent DLLs.
- Current working directory.
- Configurations and plugins in the user profile.
- Paths determined by environment variables or parameters.
- Temporary files and installer extraction stages.

A path name resembling a system folder does not prove the location is protected. Check actual write permissions and ways objects at that location could be replaced.

### 8.3. Scripts and interpreters

If only the interpreter's hash is approved, the content it executes may still be user-controlled. A rule for a legitimate program can then become permission to run arbitrary code.

If the product supports script identification, determine which scripts it checks and whether it controls subsequently loaded or invoked content. An approved script that reads commands from a modifiable configuration file still has a trust boundary broader than the script itself.

Do not interpret "one script file has a valid hash" as "all commands of the interpreter are allowed to run with high privileges."

### 8.4. Installers and subsequently downloaded payloads

A bootstrapper's hash identifies that launcher file; it does not approve every package it downloads in the future.

Installation tasks can involve multiple files and multiple processes. Control payload sources, package manifests or signatures, extraction locations, and child component behavior. Deploying via a central software management channel may be more suitable than elevating a downloader.

If the record logs the outer package's hash while the agent evaluates an extracted file, the two objects can have different hashes. Clarify exactly which object the rule applies to.

## 9. Controlling child processes and related privileges

An elevated process can create child processes. How privileges are inherited depends on the operating system and the product's management mechanism.

Do not assume every child process is checked by hash simply because the parent used a hash rule. Modes letting all child processes inherit privileges can significantly broaden scope. In Intune EPM, documentation notes that options allowing child processes to run elevated may bypass child-process rule evaluation. [Child process behavior in elevation rules](https://learn.microsoft.com/en-us/intune/epm/create-elevation-rules).

For the illustrative tool, determine:

1. Does the task need to spawn child processes?
2. If yes, which processes, from which artifacts, and with which inputs?
3. Can the user cause the tool to open a shell, browser, or editor?
4. Do features for opening logs, help, or links invoke external programs?
5. After the task, do any privileged processes or components keep running?

Choose a mode only after knowing the answers. Blocking inheritance can affect functionality, yet giving the entire process tree high privileges just to "make it work" expands authorization.

Beyond the process tree, an application can also send requests to an already-privileged service or task. Privilege relationships then do not appear fully in parent-child processes. Assess service interfaces, calling permissions, and input validation.

Hashes also do not separate local privileges from remote access privileges. If the tool uses tokens, certificates, or credentials to reach other systems, evaluate that path separately. Never embed shared administrative passwords inside a tool to avoid prompting users.

## 10. The gap between check time and use time

An unprotected design might do:

~~~text
1. Script computes hash at path X.
2. Object at X is replaced after check.
3. Another component runs path X with high privileges.
~~~

The checked file and the file actually run might not be the same object. This is the time-of-check to time-of-use problem, commonly called TOCTOU.

Authorization decisions must bind to the exact artifact executed via the solution's trusted component. Computing a hash in a script or displaying a filename on screen does not prove this requirement.

Verify:

- When does the agent evaluate the file?
- When the file cannot be read or integrity cannot be checked, what is the behavior?
- Does the deployment location allow swapping files, folders, or links?
- Are the agent and local policy store protected from modification?
- Do events record the evaluated target or only the requested path?

Test this boundary in an authorized environment with benign artifacts. Do not infer from one `Get-FileHash` command that the execution mechanism has no gaps.

## 11. Version updates and managing multiple hashes

Suppose build 2.4.1 has hash H1 and build 2.4.2 has hash H2. A hash changing when content changes is normal. Rule H1 should not automatically accept H2 merely because the filename or publisher matches.

~~~mermaid
flowchart TD
    A[Receive new artifact] --> B[Verify origin and compute hash]
    B --> C[Assess changes and test]
    C --> D{Approved?}
    D -- No --> E[Keep current permitted build or stop usage]
    D -- Yes --> F[Release new rule to test group]
    F --> G[Measure results and verify scope]
    G --> H[Deploy new artifact and matching rule]
    H --> I[Retire old rule per plan]
    I --> J[Verify devices received policy]
~~~

During transition, both H1 and H2 can be permitted, but require justification, scope, and expiration. Each added hash corresponds to an authorized artifact.

If H1 has a severe vulnerability, do not keep H1 solely for convenient rollback. It may be necessary to stop the feature, use another fixed build, or shift the task to a controllable support workflow.

For frequently updated software, artifact intake, hash calculation, and change proposals can be automated. Do not let an update sequence on an endpoint submit a new hash and immediately be trusted. Preserve the boundary between gathering information and approving privileges.

### 11.1. Managing artifact variants

A single version may have multiple builds by architecture, language, release channel, or repackaging. Do not infer "same version" means "same hash."

~~~text
Product + version + architecture + variant
    → baseline artifact
    → algorithm/hash
    → active authorizing rule
    → device group receiving that build
~~~

This mapping helps explain post-update denials without having to permit every file of the same name.

## 12. Revocation and offline devices

Revocation involves at least three layers: removing central authorization, the endpoint receiving and applying the new policy, and verifying the status of already-running processes.

A "closed" ticket does not prove all three layers are complete.

When H1 is no longer appropriate for elevation:

1. Identify rules and all groups receiving rule H1.
2. Issue revocation per product mechanism.
3. Track unsynced or offline devices.
4. Verify with a standard account that new runs are no longer granted privileges by that rule.
5. Handle running processes or already-applied changes if needed.
6. Retain evidence of active policy revisions across device groups.

Do not assume an offline endpoint automatically loses privileges the moment an administrator removes the rule on the server. Behavior depends on caching, expiration, synchronization, and enforcement design.

Organizations must decide upfront whether offline elevation is accepted, local expiration conditions, and resynchronization evidence. If the product cannot meet mandatory deadlines, choose another way to deliver the task.

A hash rule governs only one privilege path. Users who still have local admin, admin credentials, or broad support tools can still elevate via another path. Removing H1 does not automatically eliminate those paths.

## 13. Audit evidence and monitoring

The goal is answering: who requested, on which machine, which artifact was evaluated, which rule permitted it, who approved, and which process received privileges.

| Data group | Illustrative fields | Analytical value |
|---|---|---|
| Identity | Requester, evaluated group, approver | Accountability |
| Device | Device ID, managed group, agent status | Scope determination |
| Artifact | Algorithm, full hash, name, version, location | Reconciliation with baseline |
| Policy | Rule ID, revision, applied version | Explaining decisions |
| Request | Timestamp, reason, ticket, outcome | Reconstructing event chain |
| Execution | Process ID, start time, privilege context, process tree | Linking request to behavior |
| Lifecycle | Approval date, expiration, revocation, review | Detecting leftover privileges |

Not every agent emits every field. If an important field is missing, document the limitation and correlation methods, such as linking request IDs with policy logs or EDR data. Do not claim a signal is collected if the system does not provide it.

Command lines can contain sensitive data. Strip secrets before logging, restrict readers, and set retention periods. A file hash is not an authentication secret, though it can reveal the internal software catalog.

Useful monitoring signals include:

- Spikes in elevation counts on a device or account.
- Tools running outside expected scope or timing.
- Hash mismatches across many machines right after an update.
- Old rules still being used past revocation deadlines.
- Child processes or behaviors differing from test baselines.
- Endpoints holding stale revisions past allowed synchronization windows.

Every signal needs context. A legitimate update can cause many mismatches; a rare request still merits attention if the requester lacks the appropriate role.

## 14. Pre-release test matrix

Use a standard account and an endpoint that has received the exact revision. Testing with an independently privileged admin account does not prove the PAM rule works.

| Case | Condition | Expected outcome |
|---|---|---|
| T1 | H1, right user, right machine, conditions met | Task receives privileges under rule |
| T2 | H1, out-of-group user | Not granted privileges under rule |
| T3 | H1, out-of-scope machine | Not granted privileges under rule |
| T4 | Benign file with same name, different hash | Does not match H1 |
| T5 | Unapproved H2 | Not granted privileges under rule H1 |
| T6 | H1 copied to another location | Reflects designed location conditions |
| T7 | H1 with out-of-task inputs | Restricted; fails if privileges remain broad |
| T8 | H1 invokes unapproved child component | Does not receive out-of-design privileges |
| T9 | H1 revoked, machine received new revision | New requests no longer elevated by old rule |
| T10 | Offline machine or unresponsive agent | Follows approved policy, verifiable |

For T6, if the rule relies solely on hash, an intact copy still matches content. To run only from a protected location, an enforceable condition must exist and be re-tested.

For T7, a UI message saying "invalid parameter" is insufficient if users can invoke the EXE directly another way. Test actual execution paths.

For T8, distinguish: no child process spawned; spawned with standard privileges; or elevated under its own rule. Do not lump all three under a `"blocked"` label.

Record runner, timestamp, policy revision, benign inputs, agent decision, and privilege context evidence. A window failing to appear is insufficient proof that the task was blocked by policy.

## 15. Diagnosing unexpected behavior

### 15.1. Hash matches yet still denied

Check in order:

1. Did the user request elevation through the solution's proper mechanism?
2. Did the endpoint receive the exact revision and is the agent healthy?
3. Does the actual artifact match the hash, algorithm, and evaluated object type?
4. Do name, location, signature, or other attribute conditions pass?
5. Are user and device in scope?
6. Is there a conflicting rule or incomplete approval step?
7. Did the main file run while a child operation was blocked?

An application failing to finish work does not mean initial elevation was denied. For example, the tool ran but an unapproved helper did not receive privileges. Read events stage by stage.

### 15.2. File with different hash still runs elevated

Do not jump to concluding the hash check was bypassed. The run may have used a broader rule, an already-privileged account, another privilege path, or privileges from a parent process.

~~~text
Which run?
    → requester and execution account
    → parent process and actual file
    → policy on the endpoint
    → rule or privilege path that permitted it
~~~

A "worked" outcome is meaningful only after identifying the actual privilege context and grant source.

### 15.3. Breakage after an update

When content changes, the old hash rule may stop matching. Do not immediately switch to a name rule or broad wildcard just to reduce support calls.

Intake the new build, identify changes, test, approve, and release the corresponding rule. If urgent handling is needed, use an exception with clear expiration, scope, and risk record.

## 16. Scenario exercises

### Scenario A: same hash, different folder

H1 is approved for a tool in a protected folder. A user copies the exact file to Downloads. The rule checks only hash and user scope.

Question: does the copy in Downloads automatically lose hash validity?

Hint: no. Content did not change, so the hash still matches. If the requirement is to run only in the protected location, the current rule does not enforce enough. Control location and dependencies according to the solution's actual capabilities.

### Scenario B: patch from same publisher

Version 2.4.2 keeps filename and publisher but has hash H2. A user asks to add H2 because it is "just a minor bug fix."

Question: can approval be skipped because H1 was already allowed?

Hint: no. H2 is a different artifact. Context can be reused and technical steps automated, but origin verification, behavioral changes, and an authorization decision are still required for the new build.

### Scenario C: plugin from personal folder

The EXE matches H1 yet lets users choose a user-supplied plugin. The plugin runs inside the elevated process.

Question: is checking the EXE's hash enough?

Hint: no. The scope of executed code is larger than the EXE. Control plugins, modification rights, and locations, or change how the task is delivered if a sufficiently narrow boundary cannot be built.

### Scenario D: rule removed but process still persists

An administrator revokes H1 at 10:00. A process running since 09:55 is still active at 10:05.

Question: does that automatically prove revocation failed?

Hint: not yet. Distinguish blocking new requests from terminating existing processes. Check policy revision, test a new request, and examine handling for existing sessions.

### Scenario E: hash of a tool of unknown origin

A user sends a full SHA-256, malware scans detect nothing, and asks to run it "just once."

Question: what is missing?

Hint: verifiable artifact origin, business need, owner, behavioral scope, testing, and authorized approval. Even a single run with high privileges can create lasting changes; short duration does not replace privilege assessment.

## 17. Readiness criteria for operations

A rule is ready for operations when it proves traceability from need to artifact, authorization decision, and execution outcome.

- Baseline artifact has verified origin, owner, and hash computed from the exact approved build.
- Users remain standard accounts; user and device scopes are verified.
- Inputs, dependencies, and child processes do not expand privileges beyond the accepted task.
- Both allow and deny cases were tested in the right context.
- Updates and revocation have accountable owners and evidence of applied policy.
- Logs correlate request, artifact, revision, and process; observation limits are explicitly noted.

Elevation by hash provides precision when identifying a software build. Its PAM control value emerges when combining that identification with trusted origin, narrow privilege scope, decision-protecting enforcement components, and an auditable lifecycle.

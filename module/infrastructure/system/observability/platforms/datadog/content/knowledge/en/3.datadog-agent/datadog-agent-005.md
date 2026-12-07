# Managing the Agent Service and Resource Access Permissions

The Datadog Agent needs two independent conditions to collect data: the service must be running, and the account running the service must be able to access the data sources. The Agent can be running yet fail to read logs; conversely, proper read permissions will not collect data if the service is stopped or configuration has not been applied.

This lesson guides you through managing the Agent lifecycle on hosts, identifying the service execution identity, and handling access permissions per actual resource. The goal is to maintain reliable metrics, logs, and traces paths without granting broader permissions than necessary.

## 1. Distinguishing Administrators from the Agent Service Account

When you use `sudo` or open PowerShell as Administrator to start the Agent, those are permissions to perform service administration actions. That does not mean all Agent components run under your identity.

Distinguish between:

| Identity or Component | Responsibility |
|---|---|
| Administrator | Install, edit configuration, and manage the service per assigned permissions |
| Service manager | Start, stop, and supervise the process per OS configuration |
| Agent service account | Read configuration, access sources, and execute collection tasks |
| Supplementary components | May have separate permission requirements per feature |
| Data source | Files, sockets, endpoints, services, or resources to observe |

For example, an administrator can read a log file in a terminal while the Agent reports a permission error. There is no contradiction: the two processes can run under two different identities and access policies.

Do not switch the entire Agent to run under an administrator account just to make one log file readable.

## 2. Three Status Layers to Check

### 2.1. Service Status

Indicates whether the service manager considers the process running, stopped, or failed to start. This is the starting point when the Agent is not running.

### 2.2. Internal Agent Status

Shows how the Agent and collection functions are operating. Individual checks can fail while the main process continues running.

### 2.3. Data in Datadog

Indicates whether new data actually arrives at the right site and organization with the right context.

```mermaid
flowchart LR
    S[Service active] --> A[Agent and checks active]
    A --> P[Source read or received]
    P --> O[Data exported successfully]
    O --> D[New data in Datadog]
```

This diagram is an investigative chain of conditions. Each stage requires separate evidence; healthy status at an earlier stage does not guarantee a later stage succeeded.

## 3. Managing the Service on Linux

For Linux using systemd:

```bash
sudo systemctl status datadog-agent
sudo systemctl start datadog-agent
sudo systemctl stop datadog-agent
sudo systemctl restart datadog-agent
```

To view Agent status:

```bash
sudo datadog-agent status
```

Choose the appropriate action rather than running every command sequentially as a maintenance script. Systems not using systemd require their corresponding service management commands. [Datadog Agent on Linux](https://docs.datadoghq.com/agent/supported_platforms/linux/)

### 3.1. Use Each Action for Its Purpose

- **Start:** requests starting the service.
- **Stop:** requests stopping the service; telemetry from that path may be interrupted.
- **Restart:** stops and starts again to apply changes or recover depending on the situation.
- **Status:** observes state without actively changing the lifecycle.

Current running state and automatic startup configuration on reboot are two different questions. At handover, confirm both according to the machine's management mechanism.

### 3.2. Checking the Actual Identity

In a systemd environment, you can inspect service details:

```bash
systemctl show datadog-agent   --property=User,Group,MainPID,ActiveState,SubState
```

This information provides clues to identify the associated account and process. An empty property does not suffice to infer that all child processes use the same identity; inspect actual configuration and processes when needed.

Do not rely entirely on an account name remembered from another environment. Installers, custom configs, and supplementary components can affect how it runs.

## 4. Managing the Service on Windows

Open PowerShell as Administrator when performing management operations:

```powershell
$agentBinary = Join-Path $env:ProgramFiles 'Datadog\Datadog Agent\bin\agent.exe'

& $agentBinary status
& $agentBinary start-service
& $agentBinary restart-service
& $agentBinary stopservice
```

Run the command matching your need; adjust the path if installed elsewhere. The Agent is managed through the Windows Service Control Manager. [Datadog Agent on Windows](https://docs.datadoghq.com/agent/supported_platforms/windows/)

### 4.1. Viewing the Service and Running Identity

You can use the Services tool or query service details with PowerShell:

```powershell
Get-CimInstance Win32_Service -Filter "Name='datadogagent'" |
    Select-Object Name, State, StartMode, StartName
```

`State` describes current status; `StartMode` describes startup type; `StartName` gives a clue about the account running the service.

Having permission to run this command does not mean the service account has the same resource access permissions.

### 4.2. Windows Service Account

By default, the installer creates `ddagentuser` and applies the groups and policies needed to run the Agent. If using a custom account, dedicate one to the Agent rather than using a personal account. Domain policies can affect service logon rights. [Datadog Windows Agent User](https://docs.datadoghq.com/agent/guide/windows-agent-ddagent-user/)

When encountering service logon errors, inspect the identity, credential status, and applied policies. Do not simply change passwords or broaden group memberships without understanding the root cause.

## 5. Managing the Service on macOS

The Agent uses `launchctl` for service lifecycle:

```bash
sudo launchctl print system/com.datadoghq.agent
sudo launchctl kickstart system/com.datadoghq.agent
sudo launchctl kickstart -k system/com.datadoghq.agent
sudo launchctl kill SIGTERM system/com.datadoghq.agent
```

View Agent status:

```bash
sudo datadog-agent status
```

The `_dd-agent` account needs access to any additional monitored sources. [Datadog Agent on macOS](https://docs.datadoghq.com/agent/supported_platforms/osx/)

Choose commands by intent. Sending a process termination signal and disabling startup configuration are different actions; the service manager may have a restart policy. If long-term collection needs to stop, handle it through the environment's managed configuration.

## 6. Required Permissions Depend on the Resource

There is no single permission called “read all telemetry.” Each source has its own access controls.

| Resource | Typical Access Needed | What to Check |
|---|---|---|
| Log files | Read content and traverse parent directories | File permissions, directory permissions, ACLs, and system policies |
| Config files | Read config; write access belongs to admins or management tools | Prevent unrelated processes from modifying config |
| Local sockets | Connect or use socket per source mechanism | Owner, group, ACLs, and socket functional scope |
| Metrics endpoints | Network connectivity and authentication when required | Address, network policy, and credentials |
| Databases | Execute authorized monitoring queries | Database-side account and privileges |
| Windows services or events | Access corresponding system interfaces | Groups, service permissions, and applied policies |
| Container resources | Visibility path to source plus appropriate permissions | Mounts, namespaces, and effective identity |

OS permissions and source service permissions are two separate layers. Running the Agent with high host privileges does not automatically grant database read privileges.

Similarly, seeing a path inside a container does not mean the account inside can read the contents on the host.

## 7. Linux Example: Agent Cannot Read Logs

Suppose a log source is configured at:

```text
/var/log/learning-platform/application.log
```

The Agent reports “permission denied” or cannot find the source matching the config pattern.

### 7.1. Verify Source and Permissions Stage by Stage

First, confirm:

1. The file actually exists at the exact path.
2. The Agent runs on the right machine or has the right mount.
3. The account running the collector is identified.
4. That account has traversal permission on parent directories.
5. That account has read permission on the file.
6. Other system policies do not block access.

You can inspect permissions along each path component:

```bash
namei -l /var/log/learning-platform/application.log
```

With the account verified as `dd-agent`, an illustrative read test:

```bash
sudo -u dd-agent -- test -r /var/log/learning-platform/application.log
printf 'readable_exit_code=%s\n' "$?"
```

Exit code `0` indicates the read permission check succeeded in that context. Substitute the account name per your actual installation. This test does not fully simulate every restriction the service might face, so always check the collector result afterward.

### 7.2. Choose Minimal Permission Grants

Options to evaluate include a dedicated group for the log source or an ACL for the Agent account. The choice depends on how the application creates files and machine policies.

There is no need to make an entire directory tree world-readable or grant everyone write access just for the Agent to read one file.

For directories, traversal permission and listing contents have different meanings. For ordinary log files, the primary need is reading; do not arbitrarily grant execute permission to log files.

### 7.3. Check After Log Rotation

A newly created file may have different permissions than the old file. Inspect both file creation and log rotation configuration, then verify with new data. Datadog's log troubleshooting guide also emphasizes path permissions and preserving permissions after rotation. [Log Collection Troubleshooting Guide](https://docs.datadoghq.com/logs/guide/log-collection-troubleshooting-guide/)

Do not just fix permissions on the current file and consider the issue permanently resolved.

## 8. Windows Example: Read Permissions on a Log Directory

Suppose logs reside in `C:\Apps\Learning\Logs`. Before changing permissions, inspect the ACL:

```powershell
Get-Acl -LiteralPath 'C:\Apps\Learning\Logs' |
    Format-List Owner, AccessToString
```

Or use the ACL utility:

```powershell
icacls 'C:\Apps\Learning\Logs'
```

Recommended workflow:

1. Identify the exact account running the Agent.
2. Inspect the ACLs of the actual directory and files.
3. Distinguish inherited permissions from explicit permissions.
4. Grant only the necessary read and access permissions on the assigned source.
5. Verify new files also receive expected permissions.
6. Verify the collector with controlled new logs.

Do not grant Full Control to Everyone as a diagnostic step. If modifying ACLs, document the granted principal, path, and inheritance behavior; apply changes only within the assigned scope.

Permissions on a parent directory do not guarantee all child files share the same permissions if inheritance is disabled or overridden by other rules.

## 9. Configuration Is Right Yet Still Denied

File mode or ACLs are not the only control layer.

Situations to consider:

- Mandatory policies such as SELinux or AppArmor where used.
- Service restrictions or sandboxing.
- The source sits outside the filesystem visible to the process.
- Mounts expose only part of a path.
- Domain policies affecting Windows accounts.
- New group memberships not yet reflected in the running process.
- Network address is correct yet source credentials have expired.

Identify the blocking layer using the corresponding messages and evidence. Do not disable entire system security policies just to test an unclear read permission.

If adding a group or changing configuration requires a restart to take effect, manage that restart as an operational change, then verify effective permissions afterward.

## 10. Managing Restarts with Evidence

Restarting may be required to apply changes, but it should not become a substitute for diagnosis.

A recommended change workflow:

### Before the Action

- Record the error or reason for restarting.
- Confirm the target host and service.
- Identify the configuration source to apply.
- Record the start time.
- Assess the telemetry gap within operational scope.

### After the Action

1. Confirm the service returns to active state.
2. Inspect internal status.
3. Confirm the source is read or received.
4. Generate new test data within authorized bounds.
5. Locate new data in the right organization and environment.
6. Record outcomes and any remaining errors.

If a restart only makes the error disappear temporarily, continue investigating root causes such as new file permissions, overwritten configuration, or source disconnects.

Do not assume all data during Agent downtime will be backfilled. Behavior depends on signal type, source, and the active pipeline's buffering mechanism.

## 11. Resources and Privileges of Supplementary Components

Some features may require deeper access into the OS, processes, networking, or container resources. When enabling them, review requirements for the exact feature and version.

The design record should note:

| Item | Question to Answer |
|---|---|
| Objective | Which signal must be collected and what question does it answer? |
| Component | Which component actually uses the additional privilege? |
| Scope | Which exact sources are accessed? |
| Impact | Are any sensitive resources or privileges added? |
| Verification | How do we know privileges are sufficient and the feature works? |
| Revocation | When stopping the feature, which privileges must be removed? |

A read-only mount does not automatically make every source low-sensitivity. For instance, read access to an administrative interface or socket may enable broader capabilities than reading an ordinary log file. Inspect the source's functionality rather than just the mount option name.

Grant privileges per deployed feature, not on the assumption that “the Agent needs everything to work.”

## 12. Quick Diagnostic Table

| Symptom | Layer to Check First | Next Question |
|---|---|---|
| Service fails to start | Configuration and service manager | Are there formatting, identity, or execution permission errors? |
| Service runs yet a check fails | Source and check configuration | Are address, read permissions, and credentials correct? |
| Personal account reads file yet Agent cannot | Collector identity | How do the service account and policies differ? |
| Collected before rotation then stopped | New file permissions and path | Does file creation config preserve expected permissions? |
| Old logs present yet no new logs | Source and collector activity | Are there new events and is the collector still tracking the right source? |
| Agent healthy yet Datadog lacks new data | Sending path and viewing scope | Are site, organization, network, auth, and time range right? |
| Added group yet behavior unchanged | Running process identity | Has the change been applied to the active process? |
| File permissions look right yet still blocked | Supplementary policies | Are sandboxes, mounts, or mandatory controls involved? |

## 13. Exercise: Fixing an Unreadable Log Source

### Context

A practice host has a running Agent. An application creates logs in a dedicated directory. You are authorized to inspect and fix that scope.

### Step 1: Record Current State

Record OS, service management method, collector execution account, source path, and error message. Do not modify permissions before capturing current state.

### Step 2: Verify New Source Data

Generate a test event through the application or assigned mechanism. Confirm new log lines are actually written. Do not include secrets in the test message.

### Step 3: Check Permissions

Compare the Agent identity against file, directory, and relevant policy-layer permissions. Document the exact stage where denial occurs.

### Step 4: Minimal Fix

Select an appropriate group or ACL matching the machine model. Grant only required capabilities on the assigned source, while checking permissions of new files after rotation.

### Step 5: Apply and Verify

If a restart is required, record the timestamp and use the platform command. Then confirm the service, collector, and new data in Datadog.

### Step 6: Handover

The report must include:

- Root cause and evidence.
- Identity used for collection.
- Scope of permissions changed.
- Results for both current and new files.
- Verification timestamp in Datadog.
- Configuration source to maintain so the error does not recur.

A report saying “ran chmod and it worked” is insufficient to show it was fixed properly and sustainably.

## 14. Knowledge Self-Check

1. How do permissions to run service management commands differ from the Agent process's permissions?
2. Why does a running service not prove data has reached Datadog?
3. How do start, stop, restart, and boot-startup configuration differ?
4. Why inspect the actual service account rather than guessing from another installation?
5. When reading a log file on Linux, what role do parent directory permissions play?
6. Why might changing permissions on the current file fail to fix errors after rotation?
7. Does a valid ACL rule out blocking by another policy layer?
8. Why might socket read permissions need different evaluation than log file read permissions?
9. What must be confirmed after an Agent restart?
10. How do you prove permissions are sufficient without broadening beyond the collection target?

Effective Agent management connects service status, process identity, source permissions, and fresh data evidence. When each layer is verified, maintenance and troubleshooting stay clearly scoped.
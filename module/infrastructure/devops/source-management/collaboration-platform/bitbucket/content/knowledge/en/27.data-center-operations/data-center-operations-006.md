# Configuring Auditing and Retaining Administrative Events

In Bitbucket Data Center, the **audit log** records critical activities such as system configuration changes, user/group management, permission grants, repository/project modifications, branch and merge check settings, security actions, and certain Git/pull request events. The log helps administrators determine who made a change, on which node the change occurred, and when; it also supports incident investigation, unauthorized access detection, and audit compliance.

For the audit log to be operationally effective, teams must simultaneously configure **event coverage**, **database retention period**, **the number of retained audit files per node**, and **log forwarding to a centralized platform**. Simply enabling auditing in the UI is insufficient: old records can be purged when hitting the database cap or log rotation limits; in a cluster, each node maintains its own local audit files; and high-frequency Git events may be logged only when the appropriate coverage level is selected.

This lesson belongs to the **Data Center Operations** chapter of the **COLLABORATION_BITBUCKET** module. In a Bitbucket collaborative development environment, the audit log tracks workspace/repository management, permissions, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and configuration changes that could impact team development, testing, and release workflows.

> **Scope:** Focused on **self-managed Bitbucket Data Center**, referenced against Atlassian Data Center 10.5 documentation verified in December 2026. Menu names, event types, and properties may vary by version; consult documentation for your exact version prior to deployment. Example nodes, users, projects, retention durations, and alert rules are hypothetical. Never modify the database directly or delete audit files for testing.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the purpose of the audit log and distinguish it from the application log, access log, and Git history.
2. Identify administrative, user, permission, security, project/repository, and Git/PR event categories.
3. Distinguish **Off, Base, Advanced, and Full** coverage levels.
4. Configure coverage per area according to monitoring requirements and storage capacity.
5. Configure database retention duration for audit events.
6. Understand the 10-million-event database cap and why a long retention period does not guarantee infinite storage.
7. Configure audit file count and rotation size on each application node.
8. Collect JSON audit logs from all nodes and forward them to Splunk, ELK/Filebeat, or CloudWatch.
9. Export CSVs, search, and filter events for investigations.
10. Design alerts, test the audit pipeline, and establish evidence preservation procedures.

## 2. What Does the Audit Log Protect?

The audit log focuses on **events significant to administration, access control, configuration, and system activity**. For example:

- Who changed the Base URL, mail server, license, or SSH configuration?
- Who added/removed users from a group?
- Who granted or revoked Global, Project, or Repository permissions?
- Who deleted a repository or changed the default branch?
- Who altered branch restrictions, default reviewers, or required build merge checks?
- Who modified webhooks, SSH access keys, tokens, or secret scanning rules?
- Did anyone fail login, access an unauthorized resource, or disable logging settings?
- Which PRs were opened, approved, declined, or merged if coverage is set to the corresponding level?

### 2.1. The Audit Log Does Not Replace Other Data Sources

| Source | Primary Purpose | Examples |
| --- | --- | --- |
| **Audit log** | Tracing administrative, security, and selected user actions | Permission changes, branch restrictions, SSH config, PR merges |
| **Application log** | Troubleshooting errors and internal application behavior | Exceptions, plugin errors, database timeouts |
| **Access log** | Tracking HTTP requests to the application | URLs, status codes, client/request details |
| **Git history** | Tracing source code content and commits | Commit SHAs, authors, branches, tags |
| **Pipelines/build logs** | Tracking CI/CD execution | Build steps, test results, deployment output |
| **SIEM/security platform** | Aggregating, correlating, and retaining logs across systems | Bitbucket + IdP + firewall + endpoint logs |

**The audit log is not a record of every single action taken by a user.** The coverage level governs which events are recorded. For example, repository push/clone/pull events and PR comments may appear only at the Full level. Git commit history remains necessary for analyzing code content changes.

### 2.2. Fields That May Appear

When expanding an event in the UI, details may include:

- **IP address:** IP of the actor; not every system event carries a user IP, and sometimes a node IP appears.
- **Node ID:** the Bitbucket node that processed the action.
- **Method:** `Browser` for UI actions or `System` for system processes.
- **Target:** legacy attribute representing the target entity.
- **Details:** legacy attribute holding additional information.
- **Load balancer/proxy:** proxy/LB details when deployed behind an intermediary tier.

Certain fields are absent from events recorded by Bitbucket 6.x. Therefore, when investigating pre-upgrade history, do not assume older events contain full Source, Node ID, or Method fields.

## 3. Audit Log Storage Architecture in Bitbucket Data Center

Bitbucket Data Center writes audit events to both the **database** and **log files on the filesystem**.

~~~mermaid
flowchart TD
    A["Bitbucket application nodes"]
    B["Audit event generation"]
    C["Shared audit configuration"]
    D["Database audit records"]
    E1["Node 1 local home /log/audit"]
    E2["Node 2 local home /log/audit"]
    E3["Node N local home /log/audit"]
    F["Admin Audit log UI / CSV export"]
    G["Log agent on each node"]
    H["Central SIEM / log platform"]
    A --> B
    C --> B
    B --> D
    B --> E1
    B --> E2
    B --> E3
    D --> F
    E1 --> G
    E2 --> G
    E3 --> G
    G --> H
~~~

### 3.1. Database Audit Events

The database supports:
- Viewing and searching events in the Audit log UI.
- Filtering events with built-in filters.
- Exporting to CSV.
- Enforcing the database retention period.

Critical limit: the database enforces a hard cap of **10,000,000 audit events**. Once reached, the oldest records are deleted as needed regardless of how long the retention period is configured.

### 3.2. Audit Log Files on Each Node

Default relative path:

~~~text
<local Bitbucket home>/log/audit/
~~~

In a cluster:
- Each application node writes its own audit log files inside that node's **local home**.
- Relative directory paths must remain consistent across nodes to simplify collector configuration.
- Files are not automatically merged into one shared file across all nodes.
- You must install/configure a log agent on **every application node** to avoid missing events from unmonitored nodes.

Log files are written in JSON format, **one event per line**. This line-oriented format integrates cleanly with log collectors such as Splunk, Filebeat/ELK, CloudWatch, and Sumo Logic.

### 3.3. Why Use Both Database and Files?

| Storage Location | Strengths | Limitations |
| --- | --- | --- |
| Database | Viewing, searching, filtering, and exporting via UI | 10-million-record hard cap; time-based retention |
| Node-local files | Line-delimited JSON convenient for log agents and SIEMs | Rotation deletes old files; each node has separate files |
| SIEM/central log platform | Cross-source correlation, long-term retention, alerting, centralized access control | Requires deploying ingestion, retention, parsers, storage, and access controls |

**Do not treat the database as the sole compliance archive.** If logs must be retained longer than database retention permits or centralized across nodes, configure forwarding and retention on an external platform.

## 4. Coverage Areas and Event Categories

Bitbucket Data Center organizes events into **coverage areas** and **categories**. Each coverage area can be assigned its own logging level.

### 4.1. Coverage Levels

| Level | Contents | Impact |
| --- | --- | --- |
| **Off** | Records no events in that coverage area | Reduces volume, but eliminates audit visibility for the area |
| **Base** | Records core low-frequency events and select core high-frequency events | Baseline for essential monitoring |
| **Advanced** | Includes Base plus additional available low/medium-frequency events | Increases detail and volume |
| **Full** | Includes Base, Advanced, and extra events for comprehensive auditing | Volume can grow substantially |

Base, Advanced, and Full levels exist in Bitbucket Data Center. **Do not set Full across every coverage area out of habit** without assessing storage, database load, log volume, and investigative needs. Certain Git and PR activities occur at high frequency, so raising coverage can rapidly inflate log volume.

### 4.2. Global Configuration and Administration

Representative events:

| Level | Example Event | Audit Value |
| --- | --- | --- |
| Base | Base URL changed | Detects public endpoint changes |
| Base | Database migration started/failed/succeeded | Tracks migrations and platform changes |
| Base | Product license changed | Traces license updates |
| Base | SSH key global expiry/minimum length changed | Tracks SSH policy changes |
| Advanced | Application link created/edited/deleted | Detects integration changes |
| Advanced | SSH settings changed | Tracks Git-over-SSH setting updates |
| Advanced | Logging settings enabled/disabled | Detects changes to logging state |
| Advanced | Secret scanning rule created/updated/deleted | Traces secret-detection policies |
| Advanced | Rate limiting settings changed | Tracks access throttling changes |

### 4.3. User Management and Permissions

| Area | Example Event | Risk Monitored |
| --- | --- | --- |
| User management | User created/deleted/renamed | Identity modifications |
| User management | User added to/deleted from group | Group membership changes |
| User management | User group created/updated/deleted | Group structural changes |
| User management | Personal access token created/changed/deleted | Credential lifecycle |
| User management | SSH key created/deleted | Access key modifications |
| Permissions | Global permission granted/revoked | Instance-wide privilege changes |
| Permissions | Project permission granted/revoked | Project privilege changes |
| Permissions | Repository permission granted/revoked | Repository privilege changes |

Permission grant/revoke events generally belong to Base because they are critical actions to trace. Use them to catch admin grants outside change windows or owner privilege revocations lacking a ticket.

### 4.4. Local Configuration and Administration

Events important to development teams:

| Target | Example Events |
| --- | --- |
| Project | Project created/deleted/settings changed |
| Project | Project branch model changed |
| Project | Project branch permission added/updated/deleted |
| Project | Project default reviewers changed |
| Project | Project webhook created/changed/deleted |
| Repository | Repository created/deleted/imported/forked |
| Repository | Default branch changed |
| Repository | Repository settings changed |
| Repository | Repository branch permission added/updated/deleted |
| Repository | Required build merge check created/updated/deleted |
| Repository | Default reviewers changed |
| Repository | Repository webhook created/changed/deleted |
| Repository | SSH access key added/edited/deleted |
| Repository | Secret scanning rule changed |

Many project/repository configuration events log at Base; advanced settings like merge configuration or reviewer groups may fall under Advanced. Check the **Audit log events** table for your exact version to confirm exact levels.

### 4.5. Security and Authentication

| Level | Example Event | Usage |
| --- | --- | --- |
| Base | Audit log configuration updated | Alert when auditing configuration changes |
| Base | Audit log exported/search performed | Trace log viewing/exporting actions |
| Base | Websudo authentication failed | Detect failed admin privilege escalations |
| Base | Secret detected / scanning incomplete | Track secret scanning |
| Base | Two-step verification configuration changed | Track 2SV configuration changes |
| Advanced | User login failed | Investigate failed logins |
| Advanced | SSH login failed | Investigate Git-over-SSH authentication failures |
| Advanced | Unauthorized access to a resource | Detect unauthorized access attempts |
| Full | User logged in | Record successful logins |
| Full | User logged in (SSH) | Record successful SSH logins |

### 4.6. End User Activity: Git and Pull Requests

This area requires close attention if the organization needs to investigate **who read, cloned, pushed, or acted on PRs**.

| Level | Example Event | Meaning |
| --- | --- | --- |
| Base | Repository accessed by user | Repository access occurred |
| Base | Pull request opened/merged/declined | Trace PR lifecycle |
| Base | Pull request approved/reviewed | Trace reviews |
| Advanced | Branch created/deleted | Track branch modifications |
| Advanced | Diff succeeded | Track diff viewing |
| Advanced | Pull request rebased | Track PR rebase actions |
| Full | Changes pushed to repository | Track pushes |
| Full | Repository cloned/pulled | Track clones/pulls |
| Full | Changes read/written to repository | Track read/write activity |
| Full | Pull request comments/tasks created/changed/deleted | Trace review discussions and tasks |

If audit requirements mandate recording pushes/clones/pulls and PR comments, verify corresponding coverage is set to Full or configured via the appropriate legacy-event option. **Never assume Base records all Git activity.**

### 4.7. Legacy Events and Forced Coverage Configuration

Bitbucket Data Center provides the property:

~~~properties
audit.legacy.events.logging.forced=true
~~~

Atlassian documentation notes this property moves certain legacy events from Full down to Base, such as:
- Plugin container/module availability events.
- User login success/failure, including SSH.
- Repository read/write/pull/push, Git hook activity, and repository clones.

While this surfaces specific events at Base, **it can substantially enlarge the audit log**. Consider it only after reviewing your version, required events, storage capacity, and performance impact; do not enable it as a shortcut around proper coverage design.

## 5. Opening the Audit Log and Viewing Events

### 5.1. Instance-Wide Audit Log

1. Log in to Bitbucket Data Center with an appropriately privileged admin account.
2. Open the Administration area.
3. Select **Audit log** under the **Accounts** section.
4. Search/filter events using the filters provided in the UI.
5. Expand an event to inspect details such as actor, timestamp, IP, node, and method if available.

The instance-wide audit log is useful when investigating changes spanning multiple projects/repositories or system-level admin actions.

### 5.2. Project and Repository Audit Logs

Users holding administrator, system administrator, or delegated administrator roles can inspect project/repository audit logs:
1. Open the project or repository to inspect.
2. Navigate to **Settings**.
3. Select **Audit log** under the **Security** section.
4. Search for events concerning that object.

Project/repository audit logs display only **a subset** of events written to the audit log files. When conducting instance-wide investigations, consult both the global audit log and node log files.

### 5.3. Reading Events Systematically

When reviewing an event, record:
- Event name/type and coverage area.
- Actor or system process.
- Timestamp and timezone.
- Node ID and IP.
- Method (`Browser`/`System`).
- Target and details.
- Associated project/repository.
- Before/after values if provided by the event.
- Related change ticket or incident.

Do not screenshot a single event and declare an investigation finished. Correlate preceding/subsequent event chains and independent sources such as IdP, reverse proxy, firewall, Git history, PR activity, and CI logs.

## 6. Configuring Coverage and Database Retention

### 6.1. Opening Audit Log Settings

In the Bitbucket Data Center 10.5 UI:
1. Navigate to Administration → **Audit log**.
2. On the Audit log page, open the three-dot menu in the top-right corner.
3. Select **Settings**.
4. Review coverage areas and current logging levels.
5. Select the appropriate level for each coverage area.
6. Set the **Database retention period**.
7. Click **Save**.
8. Record the change ticket, modifier, and timestamp.

Menu labels or placement may vary slightly across versions.

### 6.2. Selecting Coverage by Objective

Example policy for an internal engineering platform:

| Coverage Area | Sample Level | Rationale |
| --- | --- | --- |
| Global configuration and administration | Advanced | Track system, SSH, integration, and logging changes |
| User management | Base | Track users, groups, tokens, and SSH keys |
| Permissions | Base | Record every critical privilege grant/revocation |
| Local configuration and administration | Advanced | Track project/repo settings, branch rules, reviewers, webhooks |
| Security | Advanced | Track auth failures and unauthorized access |
| End user activity | Full | Organization requires tracking clones/pulls/pushes and PR comments/tasks |

This is an **illustrative example**, not Atlassian's default configuration. For high-volume Git instances, setting Full on End user activity can generate high log volume; benchmark in staging and budget storage first.

### 6.3. Configuring Database Retention Period

Under **Audit log → ... → Settings**:
1. Locate **Database retention period**.
2. Choose the duration matching your approved retention policy.
3. Click Save.
4. Confirm the saved value persists.
5. Monitor database size and event-count trends.

Bitbucket Data Center permits setting database retention up to **99 years**. However:
- Long retention periods increase database size and can affect performance.
- The database enforces a hard cap of **10 million audit events**.
- Once reached, oldest events may be purged to make room for new ones.
- Hence, 99 years is a configurable upper bound, **not a guarantee of 99-year retention under all conditions**.

If you shorten the database retention period, events older than the new window are purged from the database and vanish from the UI. Those events may remain in audit log files until files rotate/expire.

### 6.4. Selecting Retention Based on Real Requirements

Before choosing retention:
- Identify compliance mandates, incident investigation windows, and internal policies.
- Estimate daily event counts per coverage level.
- Estimate database growth.
- Measure per-node file volume.
- Decide what belongs in the database for fast search versus long-term storage in SIEM.
- Define legal hold or incident preservation workflows if required by the organization.
- Assign an owner and retention review schedule.

Illustrative example:

| Storage Layer | Sample Policy | Purpose |
| --- | --- | --- |
| Database | 180 days | Fast search and UI viewing |
| Local audit files | Per configured rotation limits | Node-local log buffer |
| SIEM | 2 years or per approved policy | Long-term investigation and correlation |
| Incident evidence archive | Per incident record | Immutable preservation per internal procedure |

Do not copy this example verbatim as a legal mandate. Actual retention periods must be approved by data owners, security, and compliance.

## 7. Configuring File Retention and Log Rotation

### 7.1. Default Rotation Mechanism

Audit log files are archived when:
- The node clock reaches **00:00 (midnight)**, or
- The active audit file reaches **100 MB**.

By default, **100 files** are retained, comprising the active file and 99 archives. When the limit is reached, the oldest file is deleted.

With the defaults of 100 MB per file and 100 files, budget roughly **10 GB of disk space for audit logs on each application node**. This is a minimum reference based on config limits, excluding other logs, filesystem overhead, or growth headroom.

### 7.2. Configuration Properties

In `bitbucket.properties`, Atlassian documents:

~~~properties
com.atlassian.audit.file.max.file.size=100
com.atlassian.audit.file.max.file.count=100
~~~

| Property | Meaning | Default |
| --- | --- | ---: |
| `com.atlassian.audit.file.max.file.size` | Maximum size of active audit file before archiving, in MB | 100 |
| `com.atlassian.audit.file.max.file.count` | Total audit files retained, including active and archived | 100 |

Example increasing file count:

~~~properties
com.atlassian.audit.file.max.file.size=100
com.atlassian.audit.file.max.file.count=150
~~~

At 150 files with a 100 MB cap per file, reserve at least roughly 15 GB for audit logs on **each application node**. In practice, add headroom and monitor volume by coverage.

Apply changes through approved configuration management:
1. Record current settings.
2. Calculate projected per-node storage.
3. Verify filesystems have adequate free space.
4. Update properties in the proper version-specific configuration location.
5. Apply/restart per configuration guidance for your running version.
6. Verify rotation and file count once new events arrive.
7. Document results and rollback steps.

### 7.3. Do Not Use Logback to Configure Audit Retention

The audit log is managed by a separate audit component. Editing appenders in `logback-spring.xml` or `logback.xml` to adjust application/access logs **does not change filenames, retention, or rolling policies of the Bitbucket Audit log**.

Distinguish:
- `atlassian-bitbucket.log`: application log.
- `atlassian-bitbucket-access.log`: access log.
- `<local-home>/log/audit/`: audit log.

Atlassian documentation notes defaults of 31-day retention for application logs and 10 days for access logs, which belong to different logging systems. Never mistake their retention settings for audit log retention.

### 7.4. System Time and Event Ordering

In a cluster:
- Synchronize NTP/time services across all nodes.
- Standardize timezones per operational policy; SIEMs should normalize timestamps to UTC.
- Preserve Node ID and host source during ingestion.
- Never sort events solely by line order across files from different nodes.
- In multi-node investigations, cross-check timestamps, node IDs, proxy/load balancers, and request contexts.

Clock skew across nodes can scramble investigation timelines or create false gaps.

## 8. Forwarding Audit Logs to a SIEM or Central Log Platform

Atlassian recommends using log files to integrate with third-party logging platforms. Common platforms include:
- Splunk Enterprise/Cloud.
- Elastic Stack (ELK) via Filebeat.
- Amazon CloudWatch Logs.
- Sumo Logic.

### 8.1. Cluster Collection Principles

1. Locate local home on **every node**.
2. Install an agent on every node.
3. Monitor `<local-home>/log/audit/`.
4. Ship logs to the central platform over an encrypted, authenticated channel.
5. Attach metadata such as hostname, node ID, environment, application, and cluster.
6. Parse each JSON line as one event.
7. Verify rotation does not drop events or cause ingestion gaps.
8. Reconcile UI events against events arriving in the SIEM.

Do not install the agent on node 1 only. If the load balancer routes a request to node 2, the resulting audit event may exist solely in node 2's local files.

### 8.2. Filebeat/ELK

Atlassian provides an example Filebeat configuration targeting the audit directory:

~~~yaml
filebeat.inputs:
  - type: log
    enabled: true
    paths:
      - /var/atlassian/application-data/bitbucket/log/audit/*
~~~

The path is an example; substitute each node's actual **local home**. Filebeat syntax may require adjustment for your deployed Filebeat version.

Because each audit line is one JSON event:
- Use a compatible JSON/NDJSON parser.
- Preserve original timestamps and host/node metadata.
- Avoid multiline merging because one line equals one event.
- Monitor registry/offsets so agents neither re-read nor skip rotated files.
- Route parse errors into a dead-letter/error index for investigation.

### 8.3. Splunk Universal Forwarder

Atlassian instructs installing Splunk Universal Forwarder on each application node and monitoring the audit directory.

Linux example:

~~~bash
./splunk add monitor <local-home>/log/audit/
~~~

In Splunk:
- Configure receivers/indexers per deployed infrastructure.
- Assign the appropriate source type for Atlassian Audit logs.
- Separate host/node and environment metadata.
- Verify timestamp extraction and line breaking.
- Verify event counts per host.

Atlassian documentation describes the `atlassian-audit` source type and parsing timestamps inside JSON audit records. Use configurations tailored to your Splunk version and current docs; never copy old parser configs blindly without testing.

### 8.4. Amazon CloudWatch

For Bitbucket Data Center deployed on AWS:
- Install CloudWatch Agent on every node.
- Configure file input pointing to `<local-home>/log/audit/*`.
- Specify clear log groups and log streams.
- Attach stack/cluster/node metadata.
- Set CloudWatch log group retention per storage policy.

Atlassian Quick Starts may configure CloudWatch Agent to collect audit logs into a dedicated log group named like `bitbucket-<aws-stack-name>-audit`. For manual deployments, verify log groups, streams, and agent health on each node.

### 8.5. Verifying Ingestion

| Check | Expected Outcome |
| --- | --- |
| Agent on node 1 | Running and tailing audit files |
| Agent on node 2 | Running and tailing audit files |
| Newly rotated file | Agent continues tracking both active and archived files |
| JSON parsing | Each line parses into a valid event |
| Timestamp | Original timestamp preserved, timezone normalized |
| Node metadata | Originating node is identifiable |
| SIEM search | Events searchable by actor/time/event type |
| Alert test | Detection rules trigger on test events |
| Ingestion gap | Alert fires when any node stops shipping logs |

## 9. Exporting and Searching Audit Events

### 9.1. Exporting CSV from the UI

On the Audit log page:
1. Click **Export**.
2. Choose one of the scopes:
   - **Latest 100k events**.
   - **Filtered results** (option available for Bitbucket Data Center).
3. Click Export.
4. Save the CSV to an authorized location with proper ACLs and retention.

Bitbucket Data Center limits each export to at most **100,000 events**. If more exist, Latest 100k includes only the newest 100,000 events. Filtered results are likewise capped at 100,000 events matching the active search.

**Do not treat a 100k CSV as a full historical export.** When investigating long timeframes or retaining logs long-term, query the SIEM/log files and partition searches by time/scope.

### 9.2. Investigation Search Workflow

Example when suspecting unauthorized permission changes on a repository:
1. Identify the repository/project and timeframe.
2. Search for `repository permission changed/granted/revoked` events.
3. Record actor, IP, node, method, and timestamp.
4. Search for user/group events immediately preceding it.
5. Inspect branch restrictions, required build merge checks, and default reviewers.
6. Cross-check Git history and PR activity.
7. Cross-check IdP/SSO, VPN, proxy, and SIEM logs.
8. Export filtered results or preserve evidence per incident procedures.

### 9.3. Post-Upgrade Historical Limitations

Events recorded prior to Bitbucket 7.x may:
- Remain invisible until background migration finishes.
- Appear as two separate entries.
- Lack Source, Node ID, and Method fields.

When investigating pre-upgrade history, note these differences to avoid falsely concluding events were duplicated or actors are missing based purely on the modern UI.

## 10. Designing Alerts for Administrative Activity

Audit logs become far more actionable when the SIEM triggers risk-based alerts. Examples below are suggested rules that must be tuned to real event frequencies.

| Scenario | Events/Conditions to Watch | Sample Priority |
| --- | --- | --- |
| Audit logging disabled or altered | Audit log configuration updated; Logging settings disabled | Critical |
| Admin privileges granted outside change window | Global/project/repository permission granted/changed | High |
| User deletion or anomalous membership change | User deleted; group membership changed | High |
| Personal access token created or modified | Access token created/modified/deleted | High |
| SSH key/access key changed | SSH key/access key created/deleted/edited | Medium/High |
| Repository or project deleted | Repository/Project deleted | Critical |
| Branch restriction or required build check removed | Branch permission deleted; required build merge check deleted | Critical |
| Secret scanning disabled | Secret scanning rule/feature disabled | Critical |
| Repeated authentication failures | User login failed; SSH login failed; 2SV failures | Medium/High |
| Unauthorized resource access | Unauthorized access to a resource | High |
| Webhook or Application Link modified | Webhook/Application link changed | Medium/High |
| Missing logs from a node | No new events/heartbeats from a node for an abnormal window | High |

### 10.1. Watch Out for False Positives

- User directory synchronization can generate bursts of automated user/group events.
- CI bots and service accounts can generate scheduled events.
- A large permission cleanup may represent an approved change.
- High clone/pull/push volumes may be normal mirror or build-agent traffic.
- Full coverage generates significantly denser event streams.

Rules should factor in actor, node, repository/project, IP, time, change tickets, and resource sensitivity. Do not alert on every event as an incident; establish priority tiers and triage runbooks.

### 10.2. Alerting on Log Pipeline Disruptions

Beyond security events, monitor audit ingestion health:
- Node agent stopped.
- Audit files stop growing while the instance is active.
- SIEM stops receiving events from a specific node.
- Rising JSON parse errors.
- Local home disk usage nearing threshold.
- Archive file count hitting retention limits unusually quickly.
- Clock skew across nodes.

If you alert only on event contents without alerting on **lost log sources**, attackers or operational failures can create blind spots unknown to security teams.

## 11. Distinguishing the Audit Log from Application/Access Logs

Atlassian maintains distinct log streams:

| File | Purpose | Example Default Retention per KB |
| --- | --- | --- |
| `atlassian-bitbucket.log` | Application diagnostics | 31 days |
| `atlassian-bitbucket-access.log` | HTTP access requests | 10 days; can rotate by size |
| `<local-home>/log/audit/` | Audit events | Separate database retention and audit file rotation |

Editing `logback-spring.xml` for application/access logs **does not affect the audit component**. Never edit Logback expecting to solve audit event retention requirements.

Changing the application log location via log-directory properties can exclude logs from support zips automatically. That behavior belongs to application logs, not a method for relocating audit files. For audit logs, point log agents directly at the audit path on each node.

Source: [Configure Bitbucket Data Center Logging](https://support.atlassian.com/bitbucket-data-center/kb/configure-bitbucket-data-center-logging/).

## 12. Protecting Audit Logs and Evidence

Audit logs can contain:
- Usernames, IP addresses, node IDs.
- Project/repository names.
- Details of permission changes.
- Event details sensitive to internal architecture and operations.

Protective controls:
1. Restrict who can view global audit logs, audit files, and SIEM indexes.
2. Use TLS and dedicated credentials for agent-to-SIEM transport.
3. Lock down local home filesystem permissions with least privilege.
4. Restrict log deletion/modification rights; log collectors need read-only access.
5. Store centrally under organizational retention, encryption, and access policies.
6. Use immutable/WORM archives if required by compliance and supported by the platform.
7. Synchronize clocks across all nodes and log collectors.
8. Monitor modifications to audit logging configuration.
9. Never attach unfiltered logs to broadly readable tickets.
10. When exporting evidence for an incident, record exporter, timestamp, filters, scope, and checksums if required by procedure.

**Never edit or delete events in the database/files to sanitize history.** If erroneous or test events were logged, document them in the ticket and leave logs intact per policy.

## 13. Verifying Configuration and Version Limits

### 13.1. Confirming Configuration via the UI

Audit log settings are where administrators configure coverage, database retention, and file retention. After saving:
- Re-open settings.
- Verify coverage per area.
- Verify database retention period.
- Verify maximum audit files.
- Compare against the change ticket and pre-change baseline.

### 13.2. Database Diagnostics

Atlassian publishes a Knowledge Base article showing how to query the `plugin_setting` table to inspect audit configuration on select Bitbucket 7.x/8.x versions. This is intended strictly for version-scoped diagnostics.

- Never use that query as your primary configuration interface.
- Never update/delete records directly in the database.
- On newer versions, prefer the UI and version-matched documentation.
- If a DB query is needed for diagnostics, use read-only access, backups/approvals, and DBA/Atlassian Support guidance.

### 13.3. Do Not Confuse File Count with Retention Days

File retention is configured by **file count**, not fixed calendar days:
- Quiet days may produce one file per day.
- Busy days may produce multiple archives upon hitting the 100 MB threshold.
- Hence, 100 files do not equal exactly 100 days.
- As event volume rises, the calendar window kept on local disks shrinks.

If retention by exact days or years is required, a SIEM/archive with time-based retention policies is better suited.

## 14. Production Audit Configuration Rollout Workflow

### 14.1. Preparation

- Identify the Bitbucket Data Center version and check documentation.
- Inventory nodes, local homes, filesystem capacities, and timezones.
- Capture current coverage, database retention, and file count/size.
- Estimate event volume under target coverage.
- Select database and SIEM storage targets.
- Verify Splunk/ELK/CloudWatch receivers, credentials, and TLS.
- Prepare a change ticket, approvers, and rollback plan.

### 14.2. Configuration

1. Open Audit log → Settings.
2. Select coverage per area.
3. Set database retention period.
4. Set file retention count.
5. If needed, adjust file size/count properties per version documentation.
6. Install/configure agents on every node.
7. Add audit files to SIEM inputs.
8. Configure JSON parsing, node metadata, and timestamps.
9. Set retention in the SIEM.
10. Configure detection rules and ingestion-gap alerts.
11. Archive configurations and change evidence.

### 14.3. Post-Change Testing

- Generate benign test events in staging or a test project/repository.
- Verify events appear in the global Audit log.
- Verify events appear in project/repository audit logs where applicable.
- Verify JSON records in the local audit file on the handling node.
- Verify events arrive in the SIEM with accurate timestamps and node metadata.
- Test CSV export within the 100k limit.
- Verify rotation upon threshold in a test environment.
- Verify test alerts and log agent status.
- Record database and filesystem growth after increasing coverage.

### 14.4. Rollback

If ingestion, database, or filesystem issues emerge:
1. Halt new coverage/retention changes per change procedure.
2. Restore previous coverage and retention values.
3. Preserve already generated logs; do not delete them for disk space without approval.
4. Check SIEM agents and backlogs.
5. Ensure nodes continue writing audit files.
6. Return the system to its approved logging level.
7. Log an incident and plan capacity optimization.

Never disable auditing entirely just to relieve disk pressure without formal risk approval.

## 15. Acceptance Testing Matrix

Create test changes only in staging or designated test projects/repositories.

| ID | Test | Expected Outcome | Evidence |
| --- | --- | --- | --- |
| **T01** | Open global Audit log | Admin sees events within permission scope | Screenshot/CSV |
| **T02** | View project audit log | Shows appropriate event subset | Event ID and project |
| **T03** | Modify benign test setting | Corresponding config event logged | Event record |
| **T04** | Modify test group membership | User/group event logged | Actor, timestamp |
| **T05** | Grant/revoke test repo permission | Permission event logged | Repository/project |
| **T06** | Modify test branch restriction | Policy change event logged | Rule and actor |
| **T07** | Modify test default reviewer/merge check | Corresponding event logged per coverage | Event type |
| **T08** | Test failed login | Event appears if Security coverage suffices | Actor/IP/method |
| **T09** | Test SSH authentication | SSH event logged per selected coverage | Node, actor |
| **T10** | Test Git push | Push event appears if coverage includes it | Repo, actor, timestamp |
| **T11** | Test PR comment | Comment event appears at Full coverage | PR ID, event |
| **T12** | Check node 1 file | JSON line written | Local audit file |
| **T13** | Check node 2 file | JSON line written | Local audit file |
| **T14** | SIEM ingestion | Events received from all nodes | Search results |
| **T15** | JSON parser | Every line parses cleanly as one event | Parse error dashboard |
| **T16** | CSV export | Exports filtered results accurately within 100k limit | CSV metadata |
| **T17** | Database retention | Setting saved and enforced per policy | Settings snapshot |
| **T18** | File rotation | Archive files and file count match config | Node directory listing |
| **T19** | Disk capacity | Adequate headroom on every node | Filesystem metrics |
| **T20** | Ingestion-gap alert | Fires when a node stops shipping logs | Alert test |
| **T21** | Audit logging disabled event | SIEM detects test configuration change | Alert/evidence |
| **T22** | Clock consistency | Timestamps align reasonably between nodes and SIEM | NTP/clock check |
| **T23** | Access control | Unauthorized users cannot view logs | Negative test |
| **T24** | Retention review | Database/file/SIEM have policies and owners | Approved retention record |

Do not intentionally disable audit logging, delete repositories, or alter production permissions just to generate test events. Use benign test actions and synthetic data.

## 16. Hands-on Scenario: Auditing Acme's Bitbucket Data Center

### 16.1. Context

Acme Corporation operates Bitbucket Data Center with three application nodes:
- `bb-node-01`.
- `bb-node-02`.
- `bb-node-03`.

Teams use:
- Project `PAY` with repository `payments-api`.
- Project `OPS` with repository `deployment-scripts`.
- Branch `main` with branch restrictions and required build merge checks.
- Pull requests requiring reviewers.
- Pipelines and runners for testing/releases.
- A Splunk SIEM ingesting logs from application servers.

The Security team requires:
1. Logging all Global/Project/Repository permission changes.
2. Tracking branch restriction and merge check changes.
3. Detecting creation/deletion of tokens, SSH keys, and user groups.
4. Tracking failed logins and unauthorized access.
5. Retaining audit data in the database for fast search.
6. Shipping audit files from all three nodes to Splunk.
7. Centralized retention per compliance policy and alerting when a node drops logs.

### 16.2. Learner Tasks

1. List coverage areas and choose levels meeting requirements.
2. Explain why Full on End user activity can inflate log volume.
3. Set the database retention period and factor in the 10-million-event cap.
4. Select file retention count/size and calculate required disk space per node.
5. Identify local home audit paths across all three nodes.
6. Configure Splunk Universal Forwarder on each node.
7. Verify JSON line parsing and timestamp extraction.
8. Generate test events for permission changes and branch restrictions in a test project.
9. Verify events in global audit UI, project/repository audit, and SIEM.
10. Create alerts for disabled logging, repo deletion, Admin grants, and personal access token creation.
11. Create per-node ingestion-gap alerts.
12. Export filtered results to CSV and note the 100k limit.
13. Compare application/access logs against the audit log.
14. Write a runbook for investigating a permission change lacking a change ticket.
15. Submit a report covering capacity, retention, coverage, test results, and owners.

### 16.3. Assessment Criteria

| Criterion | Passing Standard |
| --- | --- |
| Event coverage | Selects exact areas/levels matching requirements |
| Data retention | Distinguishes DB retention, 10M hard cap, and file rotation |
| Cluster logging | Collects logs from every node |
| SIEM | Parses JSON, preserves timestamps and node metadata |
| Alerting | Detects sensitive changes and ingestion gaps |
| Export | Understands the 100k CSV limit |
| Investigation | Correlates actor, IP, node, event, and external sources |
| Security | Protects file/CSV/SIEM access |
| Evidence | Provides test events and reconciliation results |
| Operations | Assigns owners, change records, and rollback |

## 17. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Push events missing at Base | Push events sit in a higher coverage level | Check event matrix and choose Advanced/Full or suitable option |
| Event in Global UI, absent in project audit | Project/repo log displays a subset | Use global log or log files for investigation |
| SIEM receives events only from node 1 | Agent installed on one node only | Install/configure agents on every application node |
| Audit files missing from shared home | Files reside in each node's local home | Inspect `<local-home>/log/audit` |
| Audit files deleted prematurely | Hit file count cap or volume surged | Increase file count/size reasonably and ship logs to SIEM |
| Older events gone from Database UI | Retention period or 10M record cap | Check database retention and central archive |
| Set to 99 years yet old events vanish | 10-million-record database hard cap | Rely on SIEM/archive, not database retention alone |
| CSV lacks full history | Export capped at 100,000 events | Narrow filters/time ranges or query SIEM |
| Filebeat reports JSON parse error | Parser or input misaligned with JSON lines | Check encoding, multiline settings, and NDJSON parser |
| Duplicate logs after agent restart | Registry/offset or input state reset | Check agent state and restart procedures |
| Event timestamps skewed across nodes | Clock skew/unsynchronized NTP | Check time services, timezones, and SIEM normalization |
| Enabling Full spikes disk usage | High-frequency Git/PR events | Re-evaluate coverage, file retention, and SIEM capacity |
| Edited Logback, audit retention unchanged | Audit component is independent of app logging | Use Audit log settings and audit file properties |
| Raised file count, ran out of disk | Did not multiply storage across each node | Calculate `max file size × max file count × node count` |
| Actor/IP missing in older events | Pre-Bitbucket 7.x events lacked certain fields | Check migration notes and other log sources |
| No alerts despite active audit files | Misconfigured rule/index/ingestion mapping | Check parser, index, field mappings, and alert logic |
| SIEM has events but cannot identify node | Missing host/node metadata | Tag host identity in log agent and preserve Node ID |

## 18. Audit Log Operations Checklist

**Event configuration**
- [ ] Identified coverage areas requiring auditing.
- [ ] Selected Base/Advanced/Full per requirements and volume.
- [ ] Enabled push/clone/pull/PR comment events if required.
- [ ] Audit configuration changes backed by change tickets.
- [ ] Alerts configured if logging is disabled or altered unexpectedly.

**Database and file retention**
- [ ] Database retention period approved by owner.
- [ ] Accounted for the 10-million-event hard limit.
- [ ] Documented file max size/count.
- [ ] Disk capacity budgeted separately per node.
- [ ] Alerts configured for disk usage and file rotation.
- [ ] Not using Logback to alter audit retention.
- [ ] Scheduled/automated forwarding to SIEM/archive in place.

**Cluster and SIEM**
- [ ] Every node generates local audit files.
- [ ] Every node runs a log agent.
- [ ] SIEM receives events from every node.
- [ ] JSON line parsing verified.
- [ ] Timestamps/timezones normalized.
- [ ] Ingestion-gap alerts active.
- [ ] SIEM retention matches policy.
- [ ] Log access and exports controlled.

**Investigation and evidence**
- [ ] Runbook exists to search events by actor, IP, node, and project/repo.
- [ ] Team knows the 100k CSV export cap.
- [ ] Team understands project/repo audit UI limitations.
- [ ] Cross-checks include IdP, proxy, Git history, PRs, and CI logs.
- [ ] CSVs/evidence have owners, timestamps, and access controls.
- [ ] Periodic testing and sign-off conducted.

## 19. Atlassian Reference Documentation

1. [View and configure the audit log — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/view-and-configure-the-audit-log-1904481403.html) — global/project/repository audit UIs, database retention, coverage, 10-million-event limit, and CSV export.
2. [Audit log events — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/audit-log-events-1904481420.html) — event list by coverage areas, categories, and Base/Advanced/Full levels.
3. [Audit log integrations — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/audit-log-integrations-996643661.html) — audit JSON files, rotation, properties, Splunk, Filebeat, CloudWatch, and Sumo Logic.
4. [Configure Bitbucket Data Center Logging](https://support.atlassian.com/bitbucket-data-center/kb/configure-bitbucket-data-center-logging/) — distinguishing application/access logs from the audit component and Logback limits.
5. [How to query audit log settings in Bitbucket Datacenter?](https://support.atlassian.com/bitbucket-data-center/kb/how-to-query-audit-log-settings-in-bitbucket-datacenter/) — diagnostic queries for settings in 7.x/8.x versions, not a substitute for UI configuration.

## 20. Key Takeaways

**The audit log must be configured as an end-to-end pipeline from event generation through retention and investigation.** Choose coverage carefully to capture administrative, permission, security, branch, merge check, Git, and PR events; set database retention accounting for the 10-million-event cap; configure file rotation aligned with per-node disk budgets; and ship JSON audit files from every node to a SIEM. Database retention, file retention, and SIEM retention are three distinct layers. Never use application or access logs in place of audit logs, never edit Logback to alter audit retention, and never treat a 100k CSV as a complete historical export. During acceptance testing, generate test events, verify them in the UI, JSON files, and SIEM, and test alerts, disk capacity, timestamps, and ingestion gaps. **An audit configuration is trustworthy only when sensitive events are recorded, retained long enough, retrievable, and resilient to losing an application node.**

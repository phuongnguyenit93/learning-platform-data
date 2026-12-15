# Cloud IAM logging: Collection, reconciliation, and risk detection in the identity lifecycle

> **Chapter:** Cloud IAM  
> **Topic:** Cloud IAM logging  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` — identity lifecycle management under Joiner–Mover–Leaver, from verification, account creation, and permission granting to reviews and revocation upon role changes; connecting HR, IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing to reduce residual access.  
> **Level:** Intermediate to advanced. **Prerequisites:** Understanding of identity, roles/policies, SSO, MFA, and least privilege.

## 1. Why does Cloud IAM need logging?

In the cloud, a single permission change can affect many resources in seconds: adding a member to an admin group, attaching a policy to a role, creating an access key, granting service account access, or disabling log exports. When an employee transfers departments or leaves, the question is not only "did the IAM registry update status?" but also **were old permissions revoked across every system and was there subsequent access activity?**

**Cloud IAM logging** is the process of recording, protecting, transporting, and analyzing events related to identities, authentication, authorization, credentials, and permission configuration changes across cloud infrastructure. It serves four objectives:

1. **Investigation:** Which human or workload did what, when, on which resource, from which origin, and with what outcome?
2. **Detection:** Are there anomalous logins, self-granted privileges, unapproved credential creations, or disabled logging?
3. **Lifecycle proof:** Did HR Joiner–Mover–Leaver events actually result in provisioning, role changes, and revocation of sessions/permissions?
4. **Auditing:** Is there defensible evidence, defined retention, accountable owners, and a process for handling residual access?

**Logging does not block access on its own.** Enforcing ALLOW/DENY still belongs to the IdP, IAM policies, RBAC/ABAC, and applications/APIs. Absence of logs **does not prove** absence of access if log sources are unenabled, restricted, or experiencing pipeline lag.

### 1.1. Investigation scenario

Employee An leaves at 09:00 UTC. HR emits `LEAVER_APPROVED`, IAM records a disable request via SCIM, yet a downstream app fails to acknowledge. At 10:20 UTC a successful sign-in by An appears at the IdP, or a service identity owned by An keeps using an access key.

Checking only `IAM_STATUS=DISABLED` is insufficient. You must correlate HR timestamps, durable identifiers, IdP/SSO sessions, SCIM ACK states, role bindings, and API activity.

```mermaid
flowchart LR
    HR["HR: Joiner–Mover–Leaver"] --> L["Lifecycle ledger"]
    IDP["IdP / SSO / MFA"] --> COL["Collector"]
    CLOUD["Cloud IAM / API audit"] --> COL
    SCIM["SCIM / provisioning"] --> COL
    APP["App / session logs"] --> COL
    L --> N["Normalizer + correlation"]
    COL --> N
    N --> SIEM["SIEM / secure archive"]
    SIEM --> RULE["Detection + alerts"]
    RULE --> RESP["Investigate / revoke"]
    RESP --> VER["Reconcile + evidence"]
```

### 1.2. Three distinct questions

| Question | Sources typically required | Do not infer solely from |
| --- | --- | --- |
| Who authenticated and with what MFA? | IdP sign-in, MFA, SSO session events | IAM policy changes |
| Who was granted or revoked permissions? | IAM roles/policies, directory groups, SCIM, approvals | Successful sign-in |
| Who actually called APIs and accessed resources? | API audit, data-plane, application access logs | HR or SCIM provisioning ACKs |

A successful authentication does not mean the application permits every action. Conversely, an API call made with temporary role credentials may lack a corresponding sign-in event in the same system. Preserve the chain **human/workload → session → role/service account → resource/action**, or explicitly mark missing data.

## 2. IAM event groups to observe

| Group | Examples | Investigation questions |
| --- | --- | --- |
| **Authentication** | SSO success/failure, MFA denial, session creation | Signs of account takeover or MFA bypass? |
| **Authorization/API** | API allowed/denied, assume role, object access | Which permissions were actually used, at which scope? |
| **IAM config** | Attach policy, edit trust, role assignment, group membership | Was privilege escalated without approval? |
| **Credential** | Create/delete/rotate keys, secrets, service principal credentials | Does the credential have an owner, expiry, and ticket? |
| **Lifecycle** | Joiner, Mover, Leaver, SCIM enable/disable ACK | Do grants/revocations match effective dates? |
| **Logging control** | Disable audit sink, edit retention, log bucket permissions | Signs of deleting or hiding evidence? |
| **Sensitive data** | Read secrets, alter data policies, query data | Do data-plane logs cover protected objects? |

Not every cloud service emits an event for every action. Every unit must maintain a **logging coverage matrix** by tenant, account/subscription/project, region, resource, API category, and retention period.

### 2.1. Minimal normalized schema

| Field | Meaning | Interpretation caveat |
| --- | --- | --- |
| `event_id` | Source event ID | Deduplicate by `(source, event_id)`; never assume global uniqueness |
| `occurred_at` | UTC timestamp from source | Separate from when the collector received the data |
| `ingested_at` | UTC timestamp received by collector | Measures lag and detects late arrivals |
| `source/provider` | Emitting system | Retain raw event, parser version, and provenance |
| `tenant_scope` | Cloud account/project/subscription or tenant | Never cross-correlate across organizations by mistake |
| `actor_id` / `actor_type` | Human, role session, workload, service identity | Emails and session names are not always durable IDs |
| `target_id` / `resource` | Identity, role, key, app, or resource | Scope and owning unit must be explicit |
| `action` | Normalized action and original action | Preserve vendor-specific API names |
| `result` / `error` | Success, failure, deny, and reason | Failed grant differs from successful grant |
| `source_ip` / `user_agent` | Client trace if present | May be masked, proxied, or absent |
| `request_id` / `session_id` | Correlation when available | Not every source provides these |
| `auth_context` | MFA, assurance, auth_time if present | Missing field means `unknown`, not `false` |
| `approval_ref` | Associated HR/ITSM ticket | May need joining from separate workflows |

Distinguish **missing data** from **confirmed false**. If a log lacks an MFA claim, never conclude whether MFA occurred or did not occur.

### 2.2. Common mistakes

- Using email instead of identity ID without accounting for email changes/reuse.
- Collecting only sign-in logs while ignoring permission changes and cloud API audits.
- Enabling governance in only one region/account across a multi-scope organization.
- Leaving data-plane auditing disabled for critical services.
- Using ingestion time instead of source event time; failing to handle duplicates, late arrivals, and out-of-order events.
- Allowing monitored admins themselves to delete or disable evidence stores.
- Treating indexed logs as immutable while sinks, retention, or deletion permissions remain unprotected.
- Failing to store HR approvals, SCIM job statuses, and revocation trails to reconcile JML.

## 3. Comparing logging sources across AWS, Azure, and Google Cloud

This is a conceptual map for building a collection plan, **not a claim that all logs are enabled by default**. Services, limits, fields, and configurations vary; verify actual capabilities and configuration per organization.

### 3.1. AWS Cloud IAM logging

| Source | What is observed | Controls to review |
| --- | --- | --- |
| **AWS CloudTrail** | API actions, IAM/STS, and management events; data events when supported and configured | Do trails/event data stores cover the right accounts, regions, and event categories? |
| **STS/role context** | AssumedRole, role session, caller, API event, errors | Are role sessions traceable back to trusted source subjects? |
| **AWS IAM Identity Center and related IdP** | Federated login/provisioning activity per source scope | Do not treat CloudTrail management events as capturing every sign-in |
| **Service/data access logs** | Data, object, or per-service activity | Is the data plane enabled and exported to the right destination? |

CloudTrail records typically contain `eventTime`, `eventSource`, `eventName`, `userIdentity`, `sourceIPAddress`, `requestParameters`, `responseElements`, `errorCode`, `recipientAccountId`, and `requestID` when generated. Role ARNs, session names, and user identities cannot always substitute for HR employee IDs.

**Abbreviated, simulated example** (not a real log):

```json
{
  "eventTime": "2026-11-20T10:00:00Z",
  "eventSource": "iam.amazonaws.com",
  "eventName": "AttachRolePolicy",
  "userIdentity": {
    "type": "AssumedRole",
    "arn": "arn:aws:sts::111122223333:assumed-role/iam-operator/example-session"
  },
  "recipientAccountId": "111122223333",
  "requestParameters": {"roleName": "application-admin"},
  "sourceIPAddress": "198.51.100.10"
}
```

An `AttachRolePolicy` event proves the policy-attachment call succeeded per log outcome, **not that the policy was used to read data**. Evaluating permission usage requires appropriate API/data events. Management events do not automatically cover all data access.

### 3.2. Azure: distinguishing Entra and Azure RBAC

| Source | Content |
| --- | --- |
| **Microsoft Entra ID sign-in logs** | Authentication, MFA outcomes, apps, risk by sign-in type and source data |
| **Microsoft Entra audit logs** | Changes to directory users, groups, service principals, directory roles, provisioning |
| **Azure Activity Log** | Azure Resource Manager control-plane operations, including Azure RBAC changes |
| **Resource diagnostic logs** | Data-plane operations per service capability and diagnostic settings |
| **PIM / identity governance evidence** | Privilege activations, approvals, access reviews when using those features |

**Entra directory roles differ from Azure resource RBAC roles.** For example, `Microsoft.Authorization/roleAssignments/write` belongs to the Azure RBAC control plane; Entra sign-in logs alone cannot confirm who assigned permissions. Conversely, Entra group edits may require Entra audit logs rather than Azure Activity Log alone.

### 3.3. Google Cloud Audit Logs

Common log categories:

- **Admin Activity:** Configuration/administrative operations per supported service scope.
- **Data Access:** Data access by category and configuration; never assume all Data Access logs are enabled.
- **System Event:** Service-generated events within recorded scope.
- **Policy Denied:** Policy-driven denials within supported scope.

Useful fields typically reside in `protoPayload.authenticationInfo`, `authorizationInfo`, `methodName`, `resourceName`, `requestMetadata`, and `status`. `principalEmail` may be absent or redacted; inspect appropriate subjects/principals and context rather than assuming email always identifies the human.

For `SetIamPolicy` or service account key creation, cross-check actor, project, before/after policy bindings, target principal, approval ticket, and whether the credential was actually used.

### 3.4. Lookup by investigation question

| Question | AWS | Azure | Google Cloud |
| --- | --- | --- | --- |
| Who edited a role/policy? | CloudTrail management | Azure Activity or Entra audit depending on role type | Cloud Audit Logs Admin Activity |
| Who signed in via SSO/MFA? | IdP/Identity Center and matching logs | Entra sign-in | IdP/Cloud Identity and matching logs |
| Who called an API? | CloudTrail API events and session context | Activity/resource logs | Cloud Audit Logs and principal context |
| Who read data? | Data events / service logs if enabled | Resource diagnostic/data-plane logs | Data Access logs per configuration |
| Who modified logging? | Audit/control-plane APIs | Activity / diagnostic settings audit | Logging sink/policy audit |

Multi-account/project organizations need automated mechanisms onboarding **new sources** into log collection; enabling logging in one central environment alone is insufficient.

## 4. Designing the logging pipeline and preserving evidence

```mermaid
flowchart TD
    SRC["Cloud Audit + IdP + HR + SCIM"] --> EXP["Export / Collector"]
    EXP --> Q["Queue / stream retry"]
    Q --> N["Schema validate + normalization"]
    N --> RAW["Protected raw archive"]
    N --> IDX["Search / SIEM index"]
    IDX --> RULE["Detection / correlation"]
    RULE --> CASE["Alert / incident"]
    CASE --> FIX["Disable / revoke / review"]
    FIX --> VERIFY["Reconciliation + evidence"]
    RAW --> VERIFY
```

### 4.1. Control layers

1. **Collection:** Define mandatory logs; export from all relevant tenants/accounts/subscriptions/projects/regions.
2. **Transport:** TLS, least-privilege, and bounded retries; monitor lag, disconnects, and queue backlogs.
3. **Normalization:** Retain raw events, parser source/version, and normalized events; separate source timestamps from ingest timestamps.
4. **Storage:** Encryption, segregated permissions, retention, and anti-tamper/anti-delete controls for evidence; test restores.
5. **Detection:** Rules carry owner, version, threshold, confidence level, false-positive reviews, and tuning schedule.
6. **Response:** Triage, containment, and permission revocation when warranted; record change tickets and rollback paths.
7. **Verification:** Confirm IdP/cloud/apps applied revocations; never equate closing a ticket with eliminating all access.

### 4.2. Raw vs normalized

Preserve **raw** or source-format logs with checksums, scope metadata, and delete protection; use **normalized** records for search/correlation. If a parser misinterprets a principal or API, results can be rebuilt from raw without losing evidence. Never discard important source fields simply because the normalized schema lacks a column for them.

### 4.3. Privacy and cost

IAM logs contain emails, IPs, devices, permission groups, sign-in behavior, and user histories. Collect only necessary fields; never log passwords, bearer tokens, TOTP seeds, or private keys. Manage masking, access controls, retention, encryption, and legal requirements per environment.

Data-plane logs can be voluminous and expensive to store/index. Use tiering: store raw in cost-appropriate storage and index only needed fields; **never arbitrarily sample mandatory security/compliance events**. On the logging control plane, subjects under investigation must not unilaterally disable or delete evidence sources.

### 4.4. Separation of roles

| Party | Primary responsibility | SoD |
| --- | --- | --- |
| Cloud platform | Configure sinks, exports, storage, ensure coverage | Not exempt from having its own admin actions logged |
| IAM owner | Define roles/policies, lifecycle states, and sensitive privileges | Cannot self-approve its own elevated permission changes |
| Security operations | Detection, triage, incident response | Controlled, logged policy-edit permissions |
| HR/workflow | Joiner–Mover–Leaver events and approvals | Cannot directly grant cloud permissions outside workflow |
| Auditor | Review evidence, coverage, exceptions | Independent read access; cannot alter logs by default |

## 5. Correlating Cloud IAM logs with Joiner–Mover–Leaver

To evaluate logs across the lifecycle, you first need **desired-state** data validated by HR/IAM. Otherwise, a role grant cannot be judged legitimate or unauthorized.

### 5.1. Joiner: right person at the right time

1. HR creates a stable `employee_id`, verifies, approves, and records `effective_at` and ticket.
2. IAM maps title/department to minimal roles and logs provisioning events/jobs.
3. IdP/SCIM provisions accounts, groups, and status; cloud IAM creates scoped bindings.
4. Collectors log **requests**, **ACKs**, **role/policy changes**, and check actual accounts.
5. Prior to start date or missing approval, any granted permissions must be flagged as exceptions.

Never treat an outbound SCIM request as proof a User/Group was truly provisioned. When ACKs are lost or providers retry, reconcile using source-identifier mappings and provider-issued IDs rather than trusting a single log line.

### 5.2. Mover: did old permissions truly disappear?

- HR updates roles with versioning; IAM computes diffs between old and new permissions.
- Remove old groups/roles, grant new RBAC permissions, check SoD and ABAC conditions.
- Audits must connect HR event → policy decision → provisioning adapter action → actual role binding.
- Within the permitted revocation window, detect lingering old roles and usage of old permissions.
- SSO sessions, temporary credentials, and app caches may lag policy updates; verify actual state instead of comparing IAM DBs alone.

### 5.3. Leaver: detecting residual consequences

- HR records departure time; IdP disables account and revokes sessions/refresh tokens; SCIM disables groups/accounts.
- Cloud IAM revokes role bindings, API keys, trust relations, and credentials owned by that person.
- Successful sign-ins/API calls after `leaver_effective_at` require immediate investigation, separating **human identities** from **workloads using service accounts**.
- Track per-provider ACKs, latency until actual revocation, and lingering orphan accounts.
- Reassigning service identities to new owners requires approval; never delete business-critical workloads merely because an owner left.

```mermaid
sequenceDiagram
    participant HR as HR
    participant IAM as IAM lifecycle
    participant IDP as IdP / SCIM
    participant CL as Cloud IAM
    participant SIEM as SIEM
    HR->>IAM: LEAVER + effective_at + ticket
    IAM->>SIEM: Lifecycle event
    IAM->>IDP: Disable + revoke sessions
    IAM->>CL: Revoke roles/keys
    IDP-->>SIEM: SCIM ACK + sign-in logs
    CL-->>SIEM: Policy changes + API events
    SIEM->>SIEM: Correlate by stable subject + tenant
    SIEM-->>IAM: Alert if access persists or ACK missing
    IAM->>SIEM: Remediation evidence + reconcile
```

### 5.4. Note on assumed roles and workloads

A user in a federated session may assume a shared team role; a workload may use a team service principal. Never attribute accountability to an individual employee merely because a role session display name resembles their name. Preserve the chain **HR identity / workload owner → IdP session → principal/role session → API call**, recording `unknown` when reliable correlation is absent.

## 6. Alert prioritization and investigation rules

| Detection | Signal | Suggested severity | Additional checks |
| --- | --- | --- | --- |
| Privileged self-grant | Actor grants a privileged role to itself | High/Critical | Break-glass, ticket, approval, and SoD |
| Post-Leaver login | Successful sign-in after departure time | Critical | Subject, tenant, timestamp, and log source |
| Unapproved service key | Credential created without approval/owner | High | Automated rotation, existing owner, ticket |
| Audit logging disabled | Sink/trail/logging disabled, sharp retention drop | Critical | Change window and fallback sinks |
| Mover entitlement drift | Old role persists past deadline | High | ACKs, IAM-unmanaged groups, exceptions |
| Unexpected assume-role | Principal uses a newly touched sensitive role | High | Identity federation, session source, scope |
| Failures then success | Repeated login/MFA failures followed by success | Medium/High | VPN, source IP, password spraying |
| Policy scope expansion | Permission wildcards or organization-wide bindings | High/Critical | Policy diff, resources, approvals |
| Missing JML ACK | SLA elapsed without provisioning/revoke confirmation | Medium/High | Queue lag, provider outage, log ingestion |

Tune severity by risk, data confidence, and blast radius. If an event **lacks MFA data**, never raise an "MFA bypass" alert by inference alone. Use actual IdP authentication sources or mark insufficient evidence.

### 6.1. Detection quality rules

- Conclude an action occurred only when `result=success` from an appropriate source.
- Compare event **occurrence** time against effective time; track `ingested_at` separately for lag.
- Deduplicate using scoped keys; handle duplicate sources and out-of-order events.
- Separate human and workload events; verify target, tenant, and scope.
- Join against tickets/change windows and time-bound exceptions to cut false positives.
- Alerts must include rule ID, source, confidence, subject/target, raw evidence link, and owner.
- Rules carry versions, test cases, and review schedules; updating rules must never erase historical logs.

## 7. Lab: detecting risks from normalized Cloud IAM events

This lab uses Python 3.10+ standard library only to ingest a JSON Lines file, validate schemas, deduplicate records, correlate HR Leaver events with IdP sign-ins and SCIM disable ACKs, and detect three risky change types. This is **not a production SIEM**, makes no cloud API calls, and creates/deletes no real permissions.

### 7.1. Preparation

Create any dedicated directory:

```text
cloud-iam-logging-lab/
├── events.jsonl
└── detect_iam.py
```

The exercise uses a **normalized** schema; raw CloudTrail/Entra/Cloud Audit Logs cannot be fed directly without writing an adapter first. Each standalone JSON line contains:

| Field | Type | Example |
| --- | --- | --- |
| `event_id` | string | `CLOUD-003` |
| `source` | string | `hr`, `idp`, `cloud`, `scim` |
| `occurred_at` | UTC ISO 8601 string | `2026-11-20T11:00:00Z` |
| `tenant` | string | `tenant-a` |
| `actor` | stable subject/workload ID | `emp-002` |
| `target` | stable identity/resource ID | `svc-billing` |
| `action` | normalized action | `iam.role.granted` |
| `result` | `success` or `failure` | `success` |
| `details` | object with extra metadata | `{"role":"organization-admin"}` |

No passwords, API keys, TOTP seeds, or access tokens appear in the JSONL. IDs are simulated and tied to no real users.

### 7.2. Create simulated data

Save **exactly these nine lines** into `events.jsonl`; do not insert commas between lines, because this is JSONL rather than a JSON array.

```jsonl
{"event_id":"HR-001","source":"hr","occurred_at":"2026-11-20T09:00:00Z","tenant":"tenant-a","actor":"hr-system","target":"emp-001","action":"hr.leaver","result":"success","details":{"ticket":"OFF-110"}}
{"event_id":"IDP-002","source":"idp","occurred_at":"2026-11-20T10:20:00Z","tenant":"tenant-a","actor":"emp-001","target":"work-portal","action":"idp.signin","result":"success","details":{"method":"password"}}
{"event_id":"CLOUD-003","source":"cloud","occurred_at":"2026-11-20T11:00:00Z","tenant":"tenant-a","actor":"emp-002","target":"emp-002","action":"iam.role.granted","result":"success","details":{"role":"organization-admin","approval_ticket":""}}
{"event_id":"CLOUD-004","source":"cloud","occurred_at":"2026-11-20T11:05:00Z","tenant":"tenant-a","actor":"emp-099","target":"svc-billing","action":"workload.key.created","result":"success","details":{"owner":"team-billing","approval_ticket":""}}
{"event_id":"CLOUD-005","source":"cloud","occurred_at":"2026-11-20T11:10:00Z","tenant":"tenant-a","actor":"svc-admin","target":"org-audit-sink","action":"audit.sink.disabled","result":"success","details":{"ticket":""}}
{"event_id":"HR-006","source":"hr","occurred_at":"2026-11-20T08:00:00Z","tenant":"tenant-a","actor":"hr-system","target":"emp-003","action":"hr.leaver","result":"success","details":{"ticket":"OFF-111"}}
{"event_id":"SCIM-007","source":"scim","occurred_at":"2026-11-20T08:15:00Z","tenant":"tenant-a","actor":"iam-provisioner","target":"emp-003","action":"scim.disable.completed","result":"success","details":{"app":"idp-main"}}
{"event_id":"IDP-008","source":"idp","occurred_at":"2026-11-20T12:00:00Z","tenant":"tenant-a","actor":"emp-004","target":"work-portal","action":"idp.signin","result":"success","details":{"method":"webauthn"}}
{"event_id":"IDP-008","source":"idp","occurred_at":"2026-11-20T12:00:00Z","tenant":"tenant-a","actor":"emp-004","target":"work-portal","action":"idp.signin","result":"success","details":{"method":"webauthn"}}
```

**Scenario meaning:**

- `emp-001` departed yet still signed in successfully and lacks a disable ACK.
- `emp-002` self-assigned a privileged role.
- `svc-billing` had a new key created without a ticket.
- `org-audit-sink` was disabled.
- `emp-003` also departed yet received a SCIM disable ACK 15 minutes later.
- `emp-004` has a normal sign-in; their event was duplicated as in an at-least-once pipeline.

With analysis time `2026-11-23T00:00:00Z` and a 60-minute Leaver SLA, **exactly 5 alerts are expected**: post-Leaver sign-in, self privilege grant, service key lacking approval, audit sink disabled, and overdue deprovisioning for `emp-001`. No SLA alert for `emp-003`.

### 7.3. Write the analyzer and alerter

Create `detect_iam.py`. The program writes no new files; JSON output prints to stdout. `--as-of` is a **simulated evaluation timestamp** to verify SLAs deterministically regardless of run date.

```python
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

REQUIRED = {
    "event_id", "source", "occurred_at", "tenant", "actor",
    "target", "action", "result", "details",
}
SOURCES = {"hr", "idp", "cloud", "scim"}
PRIVILEGED = {"organization-admin", "tenant-admin", "security-admin"}


def strict_object(items):
    """Reject duplicate JSON keys, including nested keys inside details."""
    output = {}
    for key, value in items:
        if key in output:
            raise ValueError(f"DUPLICATE_JSON_KEY: {key}")
        output[key] = value
    return output


def utc_time(value):
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("TIMESTAMP_MUST_END_WITH_Z")
    moment = dt.datetime.fromisoformat(value[:-1] + "+00:00")
    if moment.utcoffset() != dt.timedelta(0):
        raise ValueError("TIMESTAMP_NOT_UTC")
    return moment


def validate(event, lineno):
    if not isinstance(event, dict) or set(event) != REQUIRED:
        raise ValueError(f"INVALID_SCHEMA at line {lineno}")
    for field in REQUIRED - {"details"}:
        if not isinstance(event[field], str) or not event[field].strip():
            raise ValueError(f"INVALID_{field} at line {lineno}")
    if event["source"] not in SOURCES:
        raise ValueError(f"INVALID_SOURCE at line {lineno}")
    if event["result"] not in {"success", "failure"}:
        raise ValueError(f"INVALID_RESULT at line {lineno}")
    if not isinstance(event["details"], dict):
        raise ValueError(f"INVALID_DETAILS at line {lineno}")
    return utc_time(event["occurred_at"])


def load_events(path):
    unique = []
    seen = {}
    ignored = 0
    for lineno, line in enumerate(
        Path(path).read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            continue
        event = json.loads(line, object_pairs_hook=strict_object)
        moment = validate(event, lineno)
        key = (event["source"], event["event_id"])
        canonical = json.dumps(
            event, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        )
        if key in seen:
            if seen[key] != canonical:
                raise ValueError(f"EVENT_ID_COLLISION at line {lineno}")
            ignored += 1
            continue
        seen[key] = canonical
        enriched = dict(event)
        enriched["_time"] = moment
        unique.append(enriched)
    unique.sort(key=lambda e: (e["_time"], e["source"], e["event_id"]))
    return unique, ignored


def make_alert(rule, severity, event, note):
    return {
        "rule": rule,
        "severity": severity,
        "event_id": event["event_id"],
        "tenant": event["tenant"],
        "actor": event["actor"],
        "target": event["target"],
        "occurred_at": event["occurred_at"],
        "note": note,
    }


def analyze(events, as_of, sla_minutes):
    if sla_minutes <= 0:
        raise ValueError("SLA_MUST_BE_POSITIVE")
    if any(e["_time"] > as_of for e in events):
        raise ValueError("AS_OF_BEFORE_SOME_EVENTS")

    leavers = {}
    for event in events:
        if event["action"] == "hr.leaver" and event["result"] == "success":
            key = (event["tenant"], event["target"])
            if key not in leavers or event["_time"] < leavers[key]["_time"]:
                leavers[key] = event

    acked = set()
    for event in events:
        if (event["action"] == "scim.disable.completed"
                and event["result"] == "success"):
            key = (event["tenant"], event["target"])
            leave = leavers.get(key)
            if leave and event["_time"] >= leave["_time"]:
                acked.add(key)

    alerts = []
    for event in events:
        if event["result"] != "success":
            continue
        key = (event["tenant"], event["actor"])
        details = event["details"]

        if (event["action"] == "idp.signin" and key in leavers
                and event["_time"] >= leavers[key]["_time"]):
            alerts.append(make_alert(
                "POST_LEAVER_SIGNIN", "critical", event,
                "Successful sign-in after HR recorded Leaver"
            ))

        if (event["action"] == "iam.role.granted"
                and event["actor"] == event["target"]
                and details.get("role") in PRIVILEGED):
            alerts.append(make_alert(
                "SELF_PRIVILEGE_GRANT", "critical", event,
                "Self-granted privileged role; check approval and SoD"
            ))

        if (event["action"] == "workload.key.created"
                and not details.get("approval_ticket")):
            alerts.append(make_alert(
                "UNAPPROVED_SERVICE_KEY", "high", event,
                "Created new key without approval ticket"
            ))

        if event["action"] == "audit.sink.disabled":
            alerts.append(make_alert(
                "LOGGING_DISABLED", "critical", event,
                "Logging configuration disabled"
            ))

    deadline = dt.timedelta(minutes=sla_minutes)
    for key, leave in sorted(leavers.items()):
        if key in acked:
            continue
        if as_of - leave["_time"] >= deadline:
            overdue = dict(leave)
            overdue["occurred_at"] = as_of.isoformat().replace("+00:00", "Z")
            alerts.append(make_alert(
                "DEPROVISION_OVERDUE", "high", overdue,
                f"No disable ACK after {sla_minutes} minutes since Leaver"
            ))

    alerts.sort(key=lambda a: (a["occurred_at"], a["rule"], a["event_id"]))
    return alerts


def main():
    parser = argparse.ArgumentParser(
        description="Cloud IAM logging detection - offline lab"
    )
    parser.add_argument("file", help="Path to normalized JSON Lines")
    parser.add_argument("--as-of", required=True, help="UTC timestamp ...Z")
    parser.add_argument("--sla-minutes", type=int, default=60)
    args = parser.parse_args()

    events, duplicates = load_events(args.file)
    as_of = utc_time(args.as_of)
    alerts = analyze(events, as_of, args.sla_minutes)

    print(json.dumps({
        "unique_events": len(events),
        "duplicates_ignored": duplicates,
        "alert_count": len(alerts),
        "as_of": args.as_of,
        "sla_minutes": args.sla_minutes,
    }, ensure_ascii=False))
    for alert in alerts:
        print(json.dumps(alert, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"INPUT_ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
```

### 7.4. Run and inspect results

Run from the directory containing both files:

```bash
python detect_iam.py events.jsonl --as-of 2026-11-23T00:00:00Z --sla-minutes 60
```

The first line should match:

```json
{
  "unique_events": 8,
  "duplicates_ignored": 1,
  "alert_count": 5,
  "as_of": "2026-11-23T00:00:00Z",
  "sla_minutes": 60
}
```

The actual program prints JSON on **one line** for the summary and each alert; the block above wraps lines purely for readability. Five expected rule codes:

| Rule | Reference event | Why it triggers |
| --- | --- | --- |
| `POST_LEAVER_SIGNIN` | `IDP-002` | `emp-001` signed in successfully after 09:00 UTC |
| `SELF_PRIVILEGE_GRANT` | `CLOUD-003` | `emp-002` self-assigned `organization-admin` |
| `UNAPPROVED_SERVICE_KEY` | `CLOUD-004` | Created key for `svc-billing` without approval ticket |
| `LOGGING_DISABLED` | `CLOUD-005` | Disabled IAM observation sink |
| `DEPROVISION_OVERDUE` | `HR-001` | No disable ACK for `emp-001` after 60-minute SLA |

Why `emp-003` did not alert: `SCIM-007` confirmed disable at 08:15 UTC, within SLA relative to HR at 08:00 UTC. `emp-004`'s normal sign-in triggers no alert; the duplicate appearance of `IDP-008` is ignored.

**Result limitations:** The lab's `DEPROVISION_OVERDUE` rule treats a single SCIM ACK as sufficient to mark complete. In practice you need **an inventory of every IdP, app, cloud connector, and credential** with separate ACKs; one ACK in one app does not prove every permission of a departing employee was revoked. Also distinguish a successfully logged ACK from actually invalidating every session.

### 7.5. Negative testing and data mutations

Copy `events.jsonl` into separate test files within the lab directory. Never modify the source file serving as canonical evidence without preserving an original copy.

| Test | Mutation | Expected outcome |
| --- | --- | --- |
| Unsuccessful login | Change `IDP-002.result` to `failure` | `POST_LEAVER_SIGNIN` disappears; 4 alerts remain |
| Timely disable ACK | Add `scim.disable.completed` for `emp-001` at 09:30 UTC with a new ID | `DEPROVISION_OVERDUE` disappears; `POST_LEAVER_SIGNIN` remains |
| Approved key creation | Set `CLOUD-004.details.approval_ticket` to `SEC-2026-41` | `UNAPPROVED_SERVICE_KEY` disappears |
| Not self-granted | Change `CLOUD-003.target` to `emp-004` | `SELF_PRIVILEGE_GRANT` disappears |
| Logging not actually disabled | Change `CLOUD-005.result` to `failure` | `LOGGING_DISABLED` disappears |
| Exact duplicate record | Repeat the `IDP-008` line one more time | `duplicates_ignored` increments by 1; alerts unchanged |
| Duplicate ID with different payload | Keep `source,event_id` of `IDP-008` but change `target` | Raises `EVENT_ID_COLLISION`; no false report |
| Missing tenant | Remove `tenant` field on one line | `INVALID_SCHEMA` |
| Non-UTC timestamp | Change timestamp to format missing `Z` | `TIMESTAMP_MUST_END_WITH_Z` |
| Analysis time too early | `--as-of` earlier than an event's timestamp | `AS_OF_BEFORE_SOME_EVENTS` |
| Failed grant | Change `iam.role.granted` to `failure` | Not alerted as a successful self-grant |

Do not inspect only alert counts: for each test, verify **rule ID**, `event_id`, actor, target, tenant, and timestamp. Note false positives that can stem from break-glass, scheduled admin changes, or incomplete data.

### 7.6. What the lab does not implement

- Does not directly read CloudTrail, Entra, or Cloud Audit Logs. Requires adapters mapping schemas, source identities, errors/statuses, and timezones.
- Does not verify signatures/source authenticity of log records; input data is a trusted educational file.
- Does not implement event buses, retries, indexing, lag monitoring, sharding, or tamper-resistant storage.
- Lacks rehires and multiple Leaver cycles on the same subject; production requires HR identity versioning, effective dates, and non-reusable employee IDs.
- Does not handle full scope-based permissions, exception policies, dynamic SoD, signed approval sources, or per-workload owners.
- Does not treat an IdP sign-in as cloud API activity; API/data-plane events must be added during investigations.
- Does not conclude all 5 alerts are confirmed incidents; they are **signals requiring triage**.

## 8. From detection to incident response

Each alert should run through a playbook with post-remediation verification and evidence.

### 8.1. Playbook: post-Leaver sign-in

1. **Confirm identity:** Stable subject, tenant, HR event version, departure time, sign-in source; avoid confusing rehires.
2. **Verify logs:** Sign-in success or failure, which IdP, which client/app, IP/device/MFA if present.
3. **Contain:** Inspect IdP account, RP sessions, refresh tokens, cloud role sessions, service accounts, and downstream apps.
4. **Mitigate risk:** Disable/revoke per approved operational authority; never rely solely on editing HR records.
5. **Reconcile:** Confirm every connector acknowledged and actual permissions—including role bindings and credentials—are gone.
6. **Close incident:** Save incident ID, responder, timestamp, raw logs, and post-check outcomes; update root cause.

### 8.2. Playbook: self-granting administrative permissions

1. Inspect policy diff or actual binding: scope, role, actor, target, login method, temporary credentials.
2. Verify authorized approvals, SoD, change windows, and break-glass scenarios.
3. If unauthorized, revoke bindings and related sessions/credentials per security procedure; limit blast radius.
4. Search for API calls occurring after the role was granted to see whether permissions were used.
5. Reconcile IAM policies and notify resource owners; add guardrails preventing self-approval.

### 8.3. Playbook: disabled logging or lost ingestion

1. Identify affected sink/trail/project, change timestamp, and actor.
2. Check change requests, logging-edit permissions, and backup sources still operating.
3. Restore configuration and verify with a newly exported test event reaching the destination.
4. Label the missing-log window as a **coverage gap**; never claim no access occurred during that interval.
5. Restrict logging-edit permissions, configure out-of-band alerts outside the affected channel, and verify retention.

### 8.4. Playbook: service identity keys

Check creator, owner, purpose, key permissions, secret store, rotation schedule, expiry, and approval evidence. A service account can survive after its creator leaves the company, yet must carry a **current owner**, dedicated policy, and retirement plan. Distinguish **key created**, **key used**, and **key revoked** using appropriate logs; never let one event stand in for all.

## 9. Investigation queries, baselines, and noise reduction

### 9.1. SQL pseudocode for post-Leaver events

In an analytics system with normalized tables, the correlation logic is:

```sql
-- Logical example; adapt syntax and schema to actual SIEM
SELECT
    s.event_id,
    s.tenant_scope,
    s.actor_id,
    s.occurred_at AS signin_time,
    l.effective_at AS leaver_time
FROM normalized_events AS s
JOIN lifecycle_events AS l
  ON s.tenant_scope = l.tenant_scope
 AND s.actor_id = l.identity_id
WHERE s.action = 'idp.signin'
  AND s.result = 'success'
  AND l.event_type = 'LEAVER'
  AND s.occurred_at >= l.effective_at;
```

Use this query only when both systems already **map to the same stable identity ID**. If cloud audits record a role ARN while HR uses an employee ID, join via a mapping table from source session to target principal with effective timestamps and tenant. Never join on display name to conclude an actor is a specific person.

### 9.2. Distinguishing detections by objective

| Rule | Baseline data needed | Prone to false positives when... |
| --- | --- | --- |
| Post-Leaver sign-in | Departures list, effective time, HR version | Rehire under same ID, clock skew, or bad subject mapping |
| Unusual role grant | Sensitive roles, approval schedule, actor/target | Approved break-glass or bulk migrations |
| New credential | Owner inventory, key lifecycle, change tickets | Valid key rotation ticketed in another system |
| New assume role | Session history, access origin, workload schedules | Deploys/new clusters or proxy IP changes |
| Logging disabled | Sink inventory, change windows, backup sources | Controlled collector cutovers |
| Mover drift | Before/after permissions, app owners, SLAs | A group is governed by another system |

Use **allowlists with owners and expiration dates**; never permanently exempt an actor merely because they are an admin. Test detection edits with both positive and negative cases, and version rules to explain why an alert fired or did not fire historically.

### 9.3. When to auto-respond?

Not every alert warrants automated revocation:

- **High confidence, urgent impact:** A confirmed leaked credential or a Leaver subject session exercising privileged rights may require immediate containment per approved playbook.
- **Insufficient confidence:** Shared role actors, missing provenance, or potential break-glass activity should require investigation and confirmation before major changes.
- **Outage-inducing actions:** Deleting a service account or revoking a role used by production workloads requires knowing owners and dependencies, with a rollback/recovery plan.

When automating response, record **who/what condition triggered it**, what changed, API result, scope, timestamp, and verification step. Revocations must be idempotent with a recovery workflow for false positives.

## 10. Metrics and control criteria

Do not measure only collected log volume. Evaluate **coverage, timeliness, traceability, and revocation outcomes** together.

| Metric | Conceptual calculation | Purpose |
| --- | --- | --- |
| **Coverage by scope** | Accounts/subscriptions/projects with all mandatory log sources ÷ total required scopes | Detects newly created cloud accounts not yet onboarded |
| **Ingestion lag** | `ingested_at - occurred_at` | Tracks alert delay and identifies pipeline bottlenecks |
| **Event parse success** | Valid events ÷ received events | Monitors schema/adapter breakages |
| **Identity correlation coverage** | Key IAM events linked to stable IDs ÷ total events needing correlation | Measures genuine traceability |
| **Time to detect (TTD)** | Alert creation time − event occurrence time | Improves detection pipeline |
| **Time to revoke** | Time permissions/sessions **actually** revoked − Leaver/Mover effective time | Measures lifecycle effectiveness |
| **JML ACK completeness** | Apps with valid ACKs ÷ mandatory apps | Prevents overlooking downstream apps |
| **Privileged access drift** | Elevated rights mismatching desired state | Prioritizes access reviews |
| **False-positive rate** | Alerts confirmed non-incidents ÷ total triaged alerts | Tunes rules and SOC workload |
| **Audit integrity incidents** | Count of disabled sinks, misconfigured retention, lost events | Tracks evidence preservation |

Example: an organization has 20 cloud projects, of which only 18 send all mandatory logs—coverage is 90%; meanwhile, a dashboard showing "collector healthy" can mask the two un-onboarded projects. Define denominators from **up-to-date inventories**, not solely from projects the collector already sees.

### 10.1. Essential operational alerts

- **No new logs** from a source with a steady baseline: check exporter health signals rather than assuming zero activity.
- **Ingestion lag spikes** past threshold: prioritize checking queue backlogs, rate limits, connectors, and disconnects.
- **Coverage drops:** New accounts/subscriptions/projects missing logging policies.
- **Schema drift:** Parser drops new principal or action fields, degrading detections.
- **Sink disabled:** Alert via an independent protected channel rather than relying solely on the disabled sink.
- **Leaver overdue:** Missing ACKs and sessions/credentials remaining active past approved SLA.

Set thresholds via organizational risk policy rather than one SLA across all apps. Admin privileges, automated credentials, and sensitive data generally demand tighter controls than ordinary read access.

## 11. Cloud IAM logging implementation checklist

### 11.1. Before enabling rules

- [ ] Complete inventory of all cloud accounts/subscriptions/projects, tenants, regions, IdPs, and critical apps.
- [ ] Log source matrix covering identity, management plane, data plane, logging config, and service identities.
- [ ] Least-privilege export permissions, TLS, queue/retry, raw storage, checksums, and appropriate retention.
- [ ] Authoritative identifiers and mapping `HR employee_id ↔ IAM identity_id ↔ IdP subject ↔ cloud principal/session`.
- [ ] HR event versions, effective timestamps, approvals, and SCIM/IdP ACKs.
- [ ] Handling for UTC timestamps, duplicate events, late arrivals, and new schemas.
- [ ] Rules with owners, severities, time-bound exceptions, and positive/negative tests.
- [ ] Log access independent of cloud IAM admins, plus alerts when logging is disabled.
- [ ] Playbooks for containment, revocation verification, root-cause analysis, and evidence closure.
- [ ] Dashboards for coverage, lag, false positives, role drift, and JML revocation delay.

### 11.2. Limitations that must be disclosed to auditors

An implementation may lack Data Access logs, lack session correlation, miss some downstream apps, or face retention limits. Reports must **explicitly state coverage gaps**, timeframes, impact levels, and remediation plans; never report "no findings" as if 100% of the environment were observed.

Never promise "exactly once" in distributed log pipelines when sources and collectors retry. Design **at-least-once delivery + deduplication + raw evidence** with deterministic rule outputs, while monitoring ingestion loss and late arrivals.

## 12. Synthesis exercises and self-assessment criteria

### 12.1. Tasks

1. Draw an end-to-end diagram HR → IAM → IdP/SSO → SCIM → Cloud IAM → SIEM, noting where each `event_id` and stable identity key originates.
2. Complete a **coverage matrix** for AWS, Azure, or Google Cloud: sign-in/MFA, role policy changes, service credentials, resource data access, and logging config; mark unenabled sources.
3. Rewrite a normalized event diagram; separate `occurred_at` vs `ingested_at`, account scope, actor role session, and target resource.
4. Run the Section 7 lab, verify 8 unique events, 1 duplicate, and 5 alerts; explain why two events do not trigger alerts.
5. Run at least four negative test variants and document how rules change and why.
6. Pick one Leaver alert and one role-grant alert to write an investigation, containment, and revocation-verification playbook.
7. Write a brief analysis of a service account: who is the owner, how keys and permissions are handled when the owner leaves, and which logs prove a key stopped being used?
8. Propose coverage, ingestion lag, and time-to-revoke metrics, specifying denominators, measurement sources, and confidence boundaries.

### 12.2. Suggested grading rubric

| Criterion | Points |
| --- | ---: |
| Accurately distinguish sign-in, IAM change, API/data-plane, and lifecycle logs | 20 |
| Accurate coverage matrix by cloud provider and data boundaries | 15 |
| Schema normalization, correlation, security, and evidence preservation | 20 |
| Lab detection, deduplication, SLA, positive/negative tests | 20 |
| Playbooks for JML, self-grant, logging disabled, service identities | 15 |
| Metrics, reporting, and observation limitations clearly stated | 10 |
| **Total** | **100** |

**Passing criteria:** Can trace an alert back to its source event, tenant, actor/target, and timestamp; never confuses sign-in with authorization or SCIM ACKs; avoids false conclusions from missing logs; detects post-Leaver access, privilege self-grants, and disabled logging while verifying actual permissions were revoked.

### 12.3. Discussion questions

1. If an AWS assumed-role API event records only the role session, what data do you need to attribute it to an individual employee?
2. Why can Azure Activity Log and Microsoft Entra sign-in logs not substitute for one another?
3. If Google Cloud Data Access logging is not enabled for a service, what conclusions can you draw about whether data was read?
4. A service key was created with a valid ticket yet never rotated and kept working after its owner left: what signals should detect this?
5. A Leaver account already has a SCIM disable ACK, yet an RP session or refresh token survives: why are additional logs from apps and the IdP needed?
6. If the SIEM receives no events for 40 minutes, how do you distinguish "zero activity" from "broken logging pipeline"?
7. When an audit sink is disabled by an administrative account, how do you ensure alerts still fire via an independent channel?
8. Why must a privilege self-grant alert inspect scope, tickets, SoD, and traces of permission usage after granting?

**Conclusion:** Cloud IAM logging is truly useful only when data is collected from **the right sources, at the right scope, reconcilable, and protected**, enabling organizations to prove permission grants, changes, and revocations across the Joiner–Mover–Leaver lifecycle, detect anomalous privileges, and reduce residual access.

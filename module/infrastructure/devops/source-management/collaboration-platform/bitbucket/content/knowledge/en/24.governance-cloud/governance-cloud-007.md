# Collecting Audit Events by Organization Features and Plan in Bitbucket Cloud

> **Chapter:** Cloud Governance  
> **Module:** `COLLABORATION_BITBUCKET` — organizing development collaboration on Bitbucket via workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security to govern code changes and team releases.  
> **Scope:** Audit logs of a **Bitbucket Cloud workspace** and linked **Atlassian organization**; access permissions, Bitbucket/Atlassian Guard plans, event coverage, search, CSV export, Events REST API, audit-log webhooks, retention, SIEM, and investigations. Content reflects official documentation reviewed as of **15/12/2026**. Organization names, events, and details in examples are fictional. Never modify production permissions solely to generate study data.

A DevOps team manages workspace `commerce-team` and repositories `payment-api`, `storefront-web`, and `shared-utils`. During an on-call shift, automated monitoring detects a newly added repository access key, a modified branch restriction, and a repository webhook changed to an unapproved endpoint. The team asks: **Who made the change? In which workspace/repository? At what timestamp and IP? How long are logs retained? Can they be exported to our SIEM?**

Bitbucket Cloud and Atlassian Administration provide **multiple layers of evidence**, yet there is no single “Audit button” recording every Git, PR, Pipelines, and account action. Crucially, **event coverage and retention/export capabilities depend on the log source, workspace-to-organization linking, viewer permissions, and subscriptions**.

**Principle:** Before collecting, trace **log source → entitlement → event coverage → retention → export path → correlation**. When an event does not appear, never automatically conclude the action never happened.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **Bitbucket workspace General Audit Log**, **Atlassian organization Audit log**, and **Git/PR/Pipelines/deployment histories**.
2. Explain why a workspace must be linked to the right organization for Bitbucket events to appear in the organization audit view.
3. Verify **workspace admin**, **organization admin/unit admin** permissions, and **Atlassian Guard Standard/Premium** or relevant Enterprise plans.
4. Build an **availability matrix by plan and data type**, without confusing Bitbucket Premium with Guard Premium.
5. Use **Workspace settings → Security → Audit Log** to inspect changes to permissions, repositories, projects, access keys, or webhooks within supported scope.
6. Use **admin.atlassian.com → Insights → Audit log** to filter by time, actor, action, app, and IP based on live entitled data.
7. Recognize that event types may roll out incrementally; never treat a planned event catalog as a guarantee every tenant already receives it.
8. Distinguish the **7-day default view**, **~30-day workspace log**, **up to 365-day Guard audit retention**, and **CSV export limits of up to 10,000 events/180 days** across separate docs.
9. Identify inconsistencies in documentation regarding organization log retention **without Guard** and verify directly in the tenant.
10. Export CSVs, split time windows to avoid row caps, and store evidence with integrity and restricted access.
11. Read the organization API pattern `GET /admin/v1/orgs/{orgId}/events-stream`, using cursors/time windows and properly scoped tokens.
12. Distinguish the Organizations Events API from the newer **Audit Log Workspace Events API** whose product coverage is not uniform.
13. Design audit-log webhooks to a SIEM per entitlement, handling retries, duplicate events, and out-of-order delivery.
14. Correlate audit events with Git commits, pull requests, Pipelines, Deployments, and external Jenkins/Bamboo when needed.
15. Create a runbook for suspicious changes to permissions, keys, branch restrictions, webhooks, or API tokens.
16. Apply data minimization, retention, access controls, and coverage criteria to a centralized audit collection system.

**Prerequisites:** Learners may only observe if granted log-viewing permissions. Workspace admins/organization admins must operate under policy. API snippets are **read-only** examples requiring valid organization IDs and approved credentials; never embed API keys/tokens in documentation, repositories, or logs.

## 2. What Is Auditing in the Bitbucket Cloud Ecosystem?

An **audit event** is a system-generated record emitted when an action within a supported category occurs. It typically identifies:

- **When:** event time, usually with a timestamp.
- **Who:** actor — an account, app, or Atlassian system.
- **What:** specific action, such as a permission change.
- **Where:** target/scope such as workspace, project, repository, or organization.
- **Context:** IP address, app, related source, and extra fields if logged by the system.
- **Identifier:** event ID or identifier used for export/correlation if present.

Not every event carries all six fields. Automated system events have a system actor and may lack a user IP; never fabricate an IP just to “complete the schema”.

### 2.1. Audit Logs Differ from Activity Feeds

| Data Source | Primary Question | Example |
| --- | --- | --- |
| **Workspace audit log** | Who changed workspace/repository configs or permissions? | User removed from workspace |
| **Organization audit log** | Who changed organization settings or recorded app actions? | Authentication policy changed |
| **Git commit history** | How did files/source change? | Commit `abc123` edited `bitbucket-pipelines.yml` |
| **PR activity** | Who reviewed/approved/merged and when? | PR #42 merged |
| **Pipelines logs** | Which CI steps ran, status, and output? | Build #271 failed |
| **Deployment history** | Which artifact/commit deployed to which environment? | Staging run #271 |
| **External IdP logs** | How did sign-ins/SSO/MFA occur? | IdP authenticated account |
| **Cloud provider / IAM logs** | Who used live credentials to alter infrastructure? | Role deployed service |
| **SIEM** | Are cross-source events correlated? | Unfamiliar IP + permission change + key addition |

Never force Git or Jenkins records to be labeled “Bitbucket Audit Log” simply because your SIEM stores them in the same index.

### 2.2. Why Are Multiple Sources Necessary?

The Workspace Audit Log does not capture **every commit/diff or every Git clone**. A commit leaking a secret must be traced in Git history/PR scans; a user adding an SSH/access key may appear in supported audit events; API calls made using a token may require checking the IdP, CI, or target service logs.

**Audit completeness** must be evaluated per investigative question, not by assuming “auditing is turned on”.

## 3. Two Primary Audit Layers in Bitbucket Cloud

Atlassian describes two Bitbucket Cloud audit log layers:

1. **General audit log** in Bitbucket under **Workspace settings → Security → Audit Log**.
2. **Organization/enterprise-level audit log** in Atlassian Administration, tracking Bitbucket events according to plan entitlements when the workspace is linked to an organization.

```text
Bitbucket Cloud workspace: commerce-team
          │
          ├── General Audit Log
          │     - Workspace admin
          │     - Changes to workspace/project/repo settings
          │     - No Guard required for this log
          │     - Default history ≈ last 30 days
          │
          └── Linked to Atlassian organization: commerce-org
                        │
                        ▼
                 Atlassian Administration
                 Insights → Audit log
                        │
                        ├── Organization/admin activities
                        ├── App admin/user activities (per entitlement)
                        ├── Filters, ALQL, CSV export
                        ├── Organizations Events API (when authorized)
                        └── Audit-log webhook (eligible Premium/Enterprise)
```

**Design warning:** Never equate having **Bitbucket Cloud Premium** with having **Atlassian Guard Premium**, nor assume the workspace audit log shares the same retention period as the organization audit log.

### 3.1. First Source — Workspace Log

Per Bitbucket Cloud KB, the workspace audit log:

- Is restricted to **workspace admins**.
- Does not require **Atlassian Access/Guard** solely to access the General Audit Log.
- Tracks a set of events across workspace, project, repository, and certain account/security changes.
- Retains events by default for **roughly the last 30 days**.
- Is **not** a complete history of commits or file changes.

### 3.2. Second Source — Organization Log

The organization audit log:

- Serves **organization/unit/site admins** per management model and active permissions.
- Records supported activities across the organization and Atlassian apps.
- Event depth and retention depend on plan, workspace link, and rollout status.
- Provides UI filtering/search, CSV export, and APIs.
- Certain features pushing events straight to a SIEM require **Guard Premium** or eligible Enterprise plans.

### 3.3. Can the Same Action Appear in Both Sources?

Yes, if the action is supported by both layers and the workspace is linked to the organization. Do not assume both records share identical event IDs, fields, ingestion timestamps, or detail levels. When aggregating, preserve **source** and **source event ID** separately, then correlate by actor/time/object.

## 4. Bitbucket Workspace Log: Where to View It

In a workspace where you hold admin permissions:

1. Sign in to **bitbucket.org** with the right Atlassian account.
2. Select the target workspace, e.g., `commerce-team`.
3. Open **Workspace settings**.
4. Under **Security**, select **Audit Log**.
5. Browse or filter the events available in the UI.
6. Set date/time ranges within retained history; check account/actor and target.
7. Open record details if supported by the UI.
8. Note time, action, actor, and resource to cross-reference with other sources.
9. Never share screenshots exposing emails, IPs, or private repositories with unauthorized people.
10. If retention beyond the default window is required, move to supported export/collection processes; **do not assume a public Workspace Audit REST endpoint exists**.

**Note:** UI visibility may vary or menus may be absent due to role/entitlement. Confirm you are truly a workspace admin on the exact target workspace before assuming a feature is missing.

### 4.1. Event Reading Example

Suppose the log shows:

```text
Time:       2026-12-14T09:15:00Z    (illustrative)
Action:     Branch restrictions updated
Actor:      release-admin@example.test
Workspace:  commerce-team
Repository: payment-api
```

This is a **fictional record** illustrating analysis, not a live Bitbucket extract. Follow-up checks needed:

- Old and new rules if metadata exists.
- Who held admin rights at the time of change?
- Was there an approved change request?
- Did any policy-violating push/merge occur afterward?
- Were access keys or webhooks added around that timestamp?

## 5. Bitbucket Event Categories Published by Atlassian

KB **Bitbucket Cloud audit log events** lists event categories rolling out incrementally. Below are categories **that may be recorded**, without guaranteeing all events appear in every tenant.

| Category | Example Activities Listed by Atlassian | Governance Significance |
| --- | --- | --- |
| Workspace lifecycle | Workspace created/deleted, ID/name/privacy changed | Impacts organization boundaries, URLs |
| Workspace membership | User invited/accepted/added/removed | Reconciles onboarding/offboarding |
| Group permissions | User added/removed from group; group access changed | Detects privilege escalation |
| Workspace security | 2SV requirement, IP allowlist changes | Detects weakened guardrails |
| Repository transfer | Repository moved into/out of workspace | Data ownership transitions |
| Project | Created/deleted/updated, privacy/key/name changed | Project-level governance |
| Project access | Project access keys and member permissions | Checks new keys/roles |
| Repository | Created/deleted/updated, name/privacy changed | Resource management |
| Repository access | Repository user permission, access key | Spots unexpected users/keys |
| Branch policy | Branch restrictions added/removed/updated | Protects release branches |
| Branch rights | Branch write/merge access changed | Checks PR bypass paths |
| PR defaults | Default reviewers/merge strategy changed | Assesses review impact |
| Integrations | Webhook added/removed, repository link | Spots unapproved destinations |
| Account (partial) | SSH key/security key, 2SV, profile changes | Identity/account investigations |

**Important:** Atlassian explicitly notes the event list is undergoing **incremental rollout**. An event appearing in the KB **is not proof** that a specific tenant recorded that event at a given point in time.

### 5.1. Do Not Confuse Event Catalogs with Actual Logging Coverage

Verification requires three checks:

1. Is the event listed in official documentation?
2. Does the tenant/plan/rollout support it?
3. Does an **intentional, authorized sandbox change** actually appear in the log?

If step 3 fails, investigate lag, filters/roles, coverage, or open a support case. Never fabricate records to mark a control “PASS”.

### 5.2. Events May Lack Full Before/After Details

A “branch restriction updated” record might not store every old and new property. Capturing actual diffs may require config snapshots, change tickets, policy-as-code in Git, or REST API reads of current state.

An audit event proves **a recorded action occurred**, not necessarily all data needed to reconstruct every prior state.

## 6. What Not to Expect from the Workspace Audit Log

**Never assume** the workspace audit log captures:

- Every `git clone`, `git fetch`, or read file.
- Full commit contents, diffs, or detailed force-push payloads.
- Every code review comment or PR build-status update.
- Individual Pipelines step logs and container processes.
- Full webhook request/response payloads.
- Individual commands run on self-hosted runners.
- Token usage logs inside external cloud providers.
- Every change executed inside external Jenkins/Bamboo servers.
- All third-party API calls.

To answer those questions, use **specialized evidence sources**:

| Investigation Question | Supplementary Source |
| --- | --- |
| Which code files changed? | Git commits, `git diff`, repository history |
| When was the PR approved/merged? | PR activity/REST API |
| Current branch restrictions? | Repository settings/REST API |
| Which script did Jenkins/Bamboo run? | External CI logs |
| Did the pipeline use a secret? | Pipelines logs, configs, IAM/network audits |
| Who deployed to prod? | Deployments history + cloud IAM logs |
| Was there an unauthorized login? | Atlassian account/IdP security logs |
| Was a cloud token used? | Credential/service audits outside Bitbucket |

**Absence of an event** does not mean **absence of an action**. This boundary is mandatory in compliance reporting.

## 7. Organization and Workspace: Must Be Properly Linked

Atlassian has moved Bitbucket workspaces toward a more unified governance model. Per official guidance, workspaces must be **linked to an Atlassian organization**, with a **15/03/2026** policy milestone for unlinked workspaces.

### 7.1. Why Does Linking Matter for Auditing?

- Organization admins see the workspace under Atlassian apps.
- Supported workspace activities can appear in the organization Audit log.
- Centralized user/app/billing governance becomes consistent.
- Organization-level audit data is not a retrospective aggregate of all pre-link workspace history.

**Never promise event backfill:** Bitbucket's Atlassian Guard KB notes organization logs begin populating **from the time the workspace is linked to an organization with Guard**. Upgrading or linking late does not retroactively generate prior events.

### 7.2. Permission Requirements for Linking

Atlassian requires the operator to simultaneously hold:

- **Bitbucket workspace admin** of the workspace being linked.
- **Atlassian organization admin** of the target organization.

This is not a routine action for every repository maintainer.

### 7.3. Verification / Linking Workflow

1. Open **admin.atlassian.com** and select the right organization.
2. Select **Apps → Atlassian apps**.
3. Check whether the Bitbucket workspace already appears.
4. If not, an authorized organization/workspace admin selects **More actions → Link Bitbucket** per current UI.
5. Choose the workspace to link and follow the prompts.
6. Confirm the workspace appears in the apps list.
7. Verify matching organization audit events appear within a fresh timeframe.
8. Check Guard/Enterprise plans and event coverage before claiming organization logs are complete.
9. Record the link date, organization ID, workspace slug/UUID, and owner in the inventory.
10. Never create/delete real workspaces just to “generate events” in a lab.

### 7.4. Linking Does Not Automatically Alter All Permissions

Atlassian states linking **does not automatically alter** legacy Bitbucket users/groups/permissions, immediate billing, CI integrations, service accounts, or API tokens. Never confuse “linked” with “MFA enabled for all users” or “repo permissions cleaned up”.

## 8. How Do Product Plans Affect Capabilities?

Three separate entitlements must be verified independently:

1. **Bitbucket Cloud plan**: Free/Standard/Premium and Bitbucket governance features.
2. **Atlassian Guard subscription**: Standard or Premium and organization security insights/auditing.
3. **Other Atlassian app/Cloud Enterprise plans**: may add logging features for covered apps.

**Never infer one plan from another.**

### 8.1. Practical Capability Matrix

| Feature | Conditions per Current Docs | What to Verify |
| --- | --- | --- |
| Bitbucket General Audit Log | Workspace admin, **no separate Guard needed** | UI, event types, ~30-day retention |
| Bitbucket events in organization Audit | Linked workspace; eligible Guard/plan | Workspace visible in app list, live events present |
| Organization Audit app/admin/user logs | Org/unit permissions and per-app subscription | Feature coverage under Guard Standard/Premium/Enterprise |
| Bitbucket app admin/user logs in org | Coverage table lists **Guard Standard or Premium** | Event rollout and org link |
| Search/filter/ALQL | Entitled organization audit view | Query syntax, role, available data |
| Organization CSV export | Role and available audit events | UI export, 10,000 events/180 days |
| Organizations Events REST API | Organization admin/API key or appropriate OAuth scope | Endpoints, rate limits, plan availability |
| Organization audit-log webhook | **Guard Premium** or eligible Enterprise (Jira/Confluence/JSM) | Org admin role, Settings → Webhook |
| Audit event exclusions | **Guard Premium** or eligible Enterprise | Who holds permission to modify coverage |
| Git commit/PR history | Separate Bitbucket repo permissions and APIs | Distinct from audit events |

### 8.2. One Area Where Atlassian Documentation Differs

As of 15/12/2026, two Atlassian Support pages describe this differently:

- **View audit log activities:** without Guard/Enterprise, organization-level logs **are not stored/displayed**.
- **What activities does the audit log include?:** the availability section mentions **180 days** without Guard.

These two statements are **not consistent enough** to promise an organization without Guard that 180 days of org history exist. Handle this by:

1. Identifying the exact subscription and org model.
2. Signing in to `admin.atlassian.com` with appropriate privileges.
3. Checking directly whether the Audit log tab and events appear.
4. Checking actual coverage/retention displayed by Atlassian.
5. For compliance commitments, confirming with Atlassian Support or your contract beforehand.
6. Never extrapolating the 30-day workspace General Audit Log into 180/365-day organization logs.

### 8.3. Guard Standard vs. Guard Premium

Atlassian's app coverage table lists **Bitbucket app admin logs and app user logs** under **Guard Standard and Guard Premium**, whereas **audit-log webhooks** streaming near-real-time HTTP events require **Guard Premium or certain Cloud Enterprise plans**.

An organization may be able to **view logs without being allowed to configure streaming webhooks**. This is a pivotal difference when selecting a SIEM integration architecture.

## 9. Retention: Three Easily Confused Numbers

| Scope | Documented Number | Practical Meaning |
| --- | --- | --- |
| Bitbucket workspace General Audit | **~30 days by default** | Do not expect multi-month self-service lookbacks |
| Organization audit with Guard Standard/Premium | **up to 365 days**, effective **01/10/2026** | Organization search/view across recorded data |
| Initial Organization Audit view | **7 days by default** | Default date filter only, not retention |
| Organization CSV export | **up to 10,000 activities from last 180 days** | Export channel cap, distinct from view limit |
| Older Bitbucket KB on Guard | **180 days** | 2025 reference; reconcile against newer 365-day milestone |
| Without Guard | **Inconsistent across documentation** | Must verify entitlement and live tenant |

**Key distinction:** The system may **retain 365 days**, while UI **CSV export only reaches 180 days** per the Export audit log article. Choose a suitable API/collection path for longer preservation; check eligibility and APIs before designing.

### 9.1. No Retroactive History

If a workspace only links to an organization on 10/12/2026, organization audit logs will not contain Bitbucket data from 01/10/2026, even though Guard retains up to 365 days. **A retention window never recreates events that were never collected.**

### 9.2. “7 Days” Is Just a Filter

When opening Audit log, the UI defaults to the last 7 days. To investigate 60 days back, you must **change the date range**. Never report “no events found” while looking only at the default 7-day filter.

### 9.3. Events May Not Sync Instantly

Atlassian notes new events can take **a few minutes** to appear in the organization audit view. If you change a setting and do not immediately see a record, check ingestion lag and filters first.

## 10. Who Can View and Export Audit Data?

| Role | Typical Visibility | Notes |
| --- | --- | --- |
| Bitbucket workspace admin | Workspace General Audit Log | Not automatically an organization admin |
| Repository admin | Administers repository and data per permissions | Does not automatically hold workspace audit rights |
| Organization admin | Organization audit per entitlement | Can configure exports/APIs/webhooks |
| Unit admin | Logs within assigned unit | May not see other parts of organization |
| Site admin (legacy management model) | Site audit per legacy capabilities | UI and scope differ from organization |
| Security analyst | Per granted role / via SIEM | Should not use shared admin logins |
| Ordinary developer | Git/PR/Pipelines per repo permissions | Does not automatically see org admin audits |

**Log access is sensitive** because events can expose usernames, emails, IPs, repository names, project settings, and internal structures.

### 10.1. Separating Setting Editors from Auditors

A sound governance model:

- Workspace admins manage Bitbucket permissions.
- Organization admins manage security policies/Guard.
- Security/audit teams view evidence through controlled channels.
- SIEM ingestion identities hold only event **read** scopes needed.
- Export operators never share credentials with CI release pipelines.

Never ask someone to share org admin passwords or API keys in chat for a “quick look”.

## 11. Viewing the Organization Audit Log

For an authorized organization admin:

1. Open **admin.atlassian.com**.
2. Select the target organization if managing multiple organizations.
3. Open **Insights → Audit log**.
4. Check which organization/unit/site is currently filtered.
5. Choose **Activity → All events** or the relevant category.
6. Search by actor email/name, action, or object available in UI.
7. Set the exact **date range**; default shows only the past 7 days.
8. Click **Apply**.
9. Open a record to inspect the details panel.
10. Note source, event identifier, timestamp, actor, action, object, and IP if provided.
11. Cross-check workspace logs and Git/PR/Pipelines where needed.
12. If logs are missing, check plan/organization link/rollout/retention before assuming an event never occurred.

### 11.1. Organization Audit Fields

Per Atlassian's **View audit log activities** page, columns can include:

- Activity type.
- Date/time.
- Actor.
- App.
- Location.
- IP address.

The actor can be a user **or Atlassian system**, and some fields are omitted depending on the event type.

### 11.2. Protecting Managed Accounts for Coverage

Atlassian notes that events tied to **managed accounts**, such as certain API-token activities, may depend on verified/claimed domains and organization-managed accounts. To improve coverage:

- Verify the organization has verified/claimed domains per workflow.
- Distinguish managed vs. unmanaged/external accounts.
- Check separate SSO/IdP event sources.
- Never promise the organization log captures all token activity for external accounts.
- Document coverage gaps in audit reports rather than claiming actions didn't occur.

## 12. Filtering Events: Prioritize Investigative Questions

Suppose the on-call team asks **who disabled protection on the main repository**:

1. Set the date range around the detection timestamp.
2. Search for **branch restrictions** actions.
3. Inspect repository `payment-api`.
4. Correlate group/repo permission change events.
5. Check events for access keys or SSH keys.
6. Check webhook creation/removal events.
7. Inspect commit/PR/merge activity on `main`.
8. If deployed, correlate runs/digests with Deployments and cloud logs.
9. Verify actor/role, IP, and change tickets.
10. Document which events have evidence and which lack coverage.

### 12.1. Sample Filters

| Question | Suggested Filters | Supporting Data |
| --- | --- | --- |
| Who added a new user? | User added to workspace, group, time | Directory/group membership |
| Who changed a branch restriction? | Branch restrictions updated, repo | Repository settings snapshot |
| Who added a repository key? | Repository Access key added | Current keys list |
| Who deleted a repo? | Repository deleted | Change request, backups |
| Who altered a webhook? | Webhook added/removed | Current webhook URL, delivery logs |
| Who toggled 2SV requirements? | Workspace 2SV requirement events | Authentication policy/IdP |
| Who transferred a repo across workspaces? | Repository transferred | Owner mapping, access review |
| Why did an unexpected prod deploy run? | Permission events + CI/deploy timestamps | Pipelines, cloud provider audit |

Do not assume a “Webhook added” event reveals the webhook secret. Keep secrets out of audit records.

## 13. Advanced Search Using ALQL

**Audit Log Query Language (ALQL)** is supported in the organization audit view for structured filtering — similar in feel to JQL, yet **not SQL**.

### 13.1. When to Use It?

- Basic search returns too many results.
- You need to distinguish actor from object.
- You want to combine time ranges, apps/actions, and other predicates.
- You want saved queries for recurring audits.

### 13.2. Workflow

1. Open Organization Audit log.
2. Toggle **ALQL** mode beside the search bar if displayed.
3. Consult **ALQL fields, operators, keywords** docs for supported fields.
4. **Include the `created` condition** in valid date/time syntax; docs note it is a required field.
5. Combine actor/action/app per actual schema.
6. Check preview/query validation errors before running.
7. Record the exact query and timezone in audit documentation.

**Illustrative goal description — not copy-paste ALQL:**

```text
created within 2026-12-01 .. 2026-12-15
AND actor = admin@example.test
AND app = Bitbucket
AND action category = repository permissions
```

ALQL documentation notes `created` accepts full timestamps or `YYYY-MM-DD`; dates formatted `YYYY-MM-DD` resolve from **00:00:00 UTC**. Normalize timezones when comparing against local Vietnam time.

### 13.3. Never Invent Field Names

In real logs, action strings and field names may differ from English UI summaries. Do not write `repository=...` assuming the field exists: verify against **ALQL fields** or live UI autocomplete.

## 14. Exporting the Organization Audit Log to CSV

Atlassian instructs:

1. Go to **Atlassian Administration → Insights → Audit log**.
2. Apply desired filters and date range.
3. Click **Export log** in the top corner.
4. Click **Export**.
5. Wait for the notification email **Your audit log is ready to download**.
6. Open the email and download the CSV into an approved repository.
7. **The email download link expires after one day**; if expired, re-run the export.
8. Verify CSV headers, row counts, min/max timestamps, and active filters.
9. Store evidence under encryption, access control, retention, and legal hold procedures.

### 14.1. Specific Export Limitations

Atlassian's Export Audit Log page specifies:

- Maximum **10,000 activities** per CSV export file.
- Covers only events within the **last 180 days**.
- If search/filters are active, only **matching events** are exported.

Thus, an organization generating 70,000 events/week will receive only 10,000 rows from an unfiltered export. Without checking row counts and date spans, you risk **silent data loss in compliance reports**.

### 14.2. Splitting Windows to Avoid Hitting Caps

To export 30 days of events, split into windows:

```text
Window A: 2026-11-15T00:00:00Z .. 2026-11-20T00:00:00Z
Window B: 2026-11-20T00:00:00Z .. 2026-11-25T00:00:00Z
Window C: 2026-11-25T00:00:00Z .. 2026-11-30T00:00:00Z
Window D: 2026-11-30T00:00:00Z .. 2026-12-05T00:00:00Z
Window E: 2026-12-05T00:00:00Z .. 2026-12-10T00:00:00Z
Window F: 2026-12-10T00:00:00Z .. 2026-12-15T00:00:00Z
```

These illustrate a **[from, to)** convention; live UI filters may use inclusive boundaries. When splitting by day, check boundary overlaps and **deduplicate by event ID/stable key** without dropping 00:00 records.

If a single window still hits 10,000 events, split further or switch to the API for high-volume workloads.

### 14.3. Generating CSVs Alone Does Not Replace Retention

CSVs are useful only if:

- Stored securely in an organization-approved system.
- Backed by an owner, backups, retention rules, access logs, and searchability.
- Accompanied by integrity hashes and export timestamps.
- Verified not to have truncated at the row cap.
- Never overwritten or mislabeled across organizations or workspaces.

An export sitting on a personal laptop is not a controlled long-term audit archive.

## 15. Structuring Exported Evidence

**Illustrative** folder layout (do not create real folders for this lesson):

```text
audit-evidence/
└── commerce-org/
    └── 2026-12/
        ├── manifest.json
        ├── events-2026-12-01_2026-12-05.csv
        ├── events-2026-12-05_2026-12-10.csv
        └── events-2026-12-10_2026-12-15.csv
```

**Illustrative manifest:**

```json
{
  "organization": "commerce-org",
  "source": "Atlassian Administration Audit log",
  "collected_at_utc": "2026-12-15T08:00:00Z",
  "time_range_start_utc": "2026-12-01T00:00:00Z",
  "time_range_end_utc": "2026-12-15T00:00:00Z",
  "files": [
    {
      "name": "events-2026-12-01_2026-12-05.csv",
      "row_count": 0,
      "sha256": "REPLACE_WITH_REAL_HASH"
    }
  ],
  "notes": "Fictional example; real counts/hashes must be computed."
}
```

Never treat `row_count: 0` in the example as real data. In production, compute SHA-256 on each file **post-export** and store the manifest separately to detect tampering.

### 15.1. Minimum Metadata per Collection Batch

- Organization/workspace source.
- Exporting operator/identity.
- UTC time range and applied filters.
- Export timestamp in UTC.
- Row count and distinct event IDs.
- File SHA-256 hash.
- Transformation/normalization version.
- Storage location, access controls, retention.
- Exceptions: insufficient permissions, missing coverage, API failures, or 10k limits.

## 16. Organizations Events REST API: Automating Organization Log Collection

Atlassian provides the **Organizations REST API** Events group. This is an **Atlassian Administration API**, not an assumed endpoint on the Bitbucket repository REST API.

Base URL:

```text
https://api.atlassian.com/admin
```

Key endpoints:

```text
GET /v1/orgs/{orgId}/events
GET /v1/orgs/{orgId}/events-stream
GET /v1/orgs/{orgId}/event-actions
```

- `/events` provides advanced API filtering.
- `/events-stream` supports **polling** and pagination via time/cursors, suitable for continuous ingestion.
- `/event-actions` discovers available action types in the API per permissions.

### 16.1. Read-Only Request Pattern Without Altering Repositories

The following illustrates a request format only — do not run directly:

```bash
# Token and org ID injected via secure runtime/secret store.
# Never paste real values into logged terminals or issues.
curl --fail-with-body --silent --show-error \
  --request GET \
  --header "Authorization: Bearer $ATLASSIAN_ORG_API_KEY" \
  --header "Accept: application/json" \
  "https://api.atlassian.com/admin/v1/orgs/$ATLASSIAN_ORG_ID/events-stream"
```

**Requirements:** Valid organization ID, valid credentials, and event-viewing permissions; many setups use an **organization API key** or OAuth with the `read:events:admin` scope per Organizations REST API docs. Never confuse an org API key with a **Bitbucket scoped user API token**: they are distinct mechanisms, and a Bitbucket token cannot automatically call the Cloud Admin events API.

### 16.2. Cursor Pagination

Responses may provide:

```json
{
  "data": [
    {
      "id": "fictional-event-001",
      "type": "events",
      "attributes": {
        "time": "2026-12-14T09:15:00Z",
        "action": "fictional.audit.action"
      }
    }
  ],
  "meta": {
    "next": "CURSOR_PLACEHOLDER"
  },
  "links": {
    "next": "NEXT_PAGE_LINK_PLACEHOLDER"
  }
}
```

This JSON is **simplified/fictional** to show structure, not the official payload of any specific action. Always consult the exact API schema and follow **server-supplied next cursors/links**, never fabricating cursors.

### 16.3. Polling by Time Window

To poll:

1. Choose `from`/`to` within API bounds.
2. Send requests using the authorized token.
3. Process `data` and store **event ID, source, timestamps**.
4. If a next cursor exists, continue until exhausted.
5. Advance the window checkpoint only after durable storage confirms all pages.
6. Record the ingestion timestamp.
7. Use a small overlap window to account for lag, deduplicating by ID.
8. Account for clock skew and timezones.
9. Track counts and handle API errors.
10. Reconcile against UI during pilot runs to confirm coverage.

### 16.4. Rate Limits

Organizations Events API documentation notes the filtered `/events` query endpoint is rate-limited around **10 requests/minute per user and per API path** per 2025 updates, recommending polling workloads migrate to `/events-stream` to avoid query throttling.

Never build a collector calling `GET /events` every second. Honor `429`, `Retry-After` if returned, backoff, jitter, and current quotas per updated docs.

## 17. Do Not Confuse the Two “Audit Log REST API” Families

Atlassian publishes documentation with very similar names:

| API Family | Example URL | Documented Scope |
| --- | --- | --- |
| **Organizations REST API — Events** | `/admin/v1/orgs/{orgId}/events-stream` | Organization audit events |
| **Audit Log REST API — Workspace Events** | `/audit-log/v1/...` | Workspace audit events documented for **Jira/Confluence workspaces** |
| **Bitbucket Cloud REST API** | `/2.0/repositories/{workspace}/{repo_slug}/...` | Repositories/commits/PRs, not default org audit stream |

At the time of review, **Audit Log REST API v1** documents Workspace Events for **Jira and Confluence**, without guaranteeing identical Bitbucket support.

**Common mistake:** Reading “Workspace Events API” and pointing that URL at a Bitbucket workspace slug. Verify schemas, product applicability, auth, and release notes first.

### 17.1. When to Use the Bitbucket REST API?

When you need Git commits, PRs, or configuration state rather than audit actions:

```text
GET /2.0/repositories/{workspace}/{repo_slug}/commits
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests
```

These are **history/resource APIs**. They assist investigations but do not automatically supply actor/IP data for every operation or replace audit events.

## 18. Minimal Collector: Data Flow and Error Handling

```text
Atlassian Administration (Events API)
                │
                ▼
    Scheduled read-only collector
    - per-organization cursor
    - pagination
    - rate limiting
    - overlap windows
    - retries
                │
                ▼
       Durable raw event storage
    - source and schema retained
    - event IDs for dedup
    - encrypted / restricted
                │
                ▼
       Normalize / enrich context
    - actor, action, org, workspace
    - UTC timestamps, IP if present
                │
                ▼
         SIEM search and alerts
                │
                ▼
       Incident response + evidence
```

### 18.1. SDK-Independent Pseudocode

```text
checkpoint = read_last_successful_checkpoint()
window = choose_window_with_overlap(checkpoint, now)
cursor = null

repeat:
    response = GET organization events-stream(window, cursor)
    if response == 429:
        backoff_and_retry()
    if response is failure:
        stop_and_alert_without_advancing_checkpoint()

    for event in response.data:
        validate_minimum_schema(event)
        durable_write_if_new(source, orgId, event.id, event)

    cursor = response.next_cursor
until cursor is null

verify_saved_counts()
save_checkpoint(window.end)
```

**Critical requirement:** Never advance the checkpoint before durable storage confirms writes; if the API or collector crashes mid-page, re-running must be **idempotent**.

### 18.2. Why Keep Both Raw and Normalized Forms?

- Raw payloads preserve original context and schemas.
- Normalized views unify `actor`, `action`, and `time` across sources.
- Schemas evolve; keeping raw data enables reprocessing.
- Sensitive fields must be restricted in both layers.
- SIEM filters/alert rules rely on normalized fields, while incident analysts may need raw evidence.

### 18.3. Never “Fill In” Missing Fields

If an event lacks an IP or target repository, leave it null/unknown; never guess from the actor or nearest URL. Any enrichment from other sources must carry an `enrichment_source` field or distinct marker so it is never confused with original Atlassian data.

## 19. Audit-Log Webhooks: Near-Real-Time Streams

Atlassian Administration supports **audit-log webhooks** to push events to external systems such as a SIEM collector, subject to documented prerequisites:

- **Organization admin**.
- **Atlassian Guard Premium** or **eligible Enterprise plan** (for Jira/Confluence/JSM).
- Managed, authenticated HTTP receiver endpoint.

These are **not** repository webhooks (`repo:push`, `pullrequest:updated`) and not Bitbucket Pipelines triggers. They emit **audit activities** recorded by the organization log.

### 19.1. Configuring in the UI

1. Open **Atlassian Administration → Insights → Audit log**.
2. Click **Settings**.
3. Open the **Webhook** tab.
4. Click **Add webhook**.
5. Provide an identifiable name, e.g., `audit-siem-primary`.
6. Enter the security-approved collector endpoint URL.
7. If needed, configure an **Authorization header** per supported method.
8. Save.
9. Run **Test** from UI if available.
10. Confirm the receiver logged the event and returned an HTTP response.
11. Monitor delivery errors, retries, backlogs, and latency.
12. Document owner, secret rotation, data classification, and runbook.

Atlassian currently documents a maximum of **3 audit-log webhooks per organization**.

### 19.2. Differences from Bitbucket Repository Webhooks

| Attribute | Bitbucket Repository Webhook | Organization Audit-Log Webhook |
| --- | --- | --- |
| Source | Git/repo/PR events | Organization audit activities |
| UI | Repository settings → Webhooks | Admin → Insights → Audit log → Settings |
| Purpose | CI/CD/integrations | Security monitoring, audit collection |
| Permissions | Repository admin/webhook rights | Organization admin + entitlement |
| Payload | Bitbucket event schema | Audit activity schema |
| Retention | Not a persistent event store by default | Combined with org audit retention |
| Controls | Per-event subscriptions | Audit event availability/exclusions |

Do not point a `repo:push` webhook at your SIEM and assume you now receive full organization audit events.

## 20. Delivery Characteristics of Audit-Log Webhooks

Atlassian Support highlights specific delivery behaviors:

- **Retries:** may retry up to **3 times** on failed delivery.
- **Ordering:** events are **not guaranteed to arrive in chronological order**.
- **Duplicates:** an event may be delivered **multiple times with identical details and ID**.
- **No public SLO:** no public uptime/delivery-time SLO is guaranteed.
- **Asynchronous:** delivery is asynchronous and subject to latency.

### 20.1. Designing an Idempotent Receiver

```text
Receive audit webhook
      │
      ▼
Authenticate / authorize sender and endpoint
      │
      ▼
Validate JSON schema and size
      │
      ▼
Compute key: (organization_id, event_id, source)
      │
      ▼
Already seen?
  ├─ Yes → acknowledge, do not duplicate
  └─ No  → durable storage → acknowledge
                      │
                      ▼
                Normalize / SIEM
```

Receivers should **return success only after durable persistence**, never acknowledging an event only to lose it in an unbacked memory queue.

### 20.2. Never Infer Event Order from Arrival Time

To build timelines:

- Prefer source-recorded event timestamps.
- Also store `ingested_at` to track when your system received it.
- Account for source clocks and timezones.
- Maintain relative order per actor/resource without assuming causality merely from proximity.
- Deduplicate using event IDs.

### 20.3. When Webhooks Fail Repeatedly

Because retries are bounded and there is no public SLO, pair webhooks with **API polling or periodic reconciliation exports** per entitlement. Never treat webhooks as the sole evidence source for long-term retention.

## 21. Event Exclusions: Cutting Noise Can Cause Evidence Loss

Organization Audit logs offer **event exclusions** on supported plans (Guard Premium or eligible Enterprise).

- Excluded events are **not stored** from the moment configured.
- Records captured **before exclusion** remain until retention expires.
- If re-enabled, events during the excluded period **are not backfilled**.
- Excluded events do not appear in the UI, Audit API, or webhooks.

Per documentation, certain third-party Jira/Confluence API request events may be excluded by default to trim volume. Do not generalize that all Bitbucket API calls emit equivalent events.

### 21.1. Safe Exclusion Change Process

1. Define the objective (volume reduction, data minimization, legal).
2. Identify target event types and investigative consequences.
3. Obtain approval from the security/compliance owner.
4. Document before/after policy and UTC timestamp.
5. Never exclude critical key/permission/security events without a risk assessment.
6. Measure volume and coverage post-change.
7. Maintain rule-rollback readiness, knowing **excluded-window data is unrecoverable**.
8. Audit who holds permissions to edit event exclusions.

Never “solve alert fatigue” by disabling collection of the very events that prove account compromise.

## 22. Normalized Schema for SIEM

A normalized record should contain:

| Field | Meaning | Notes |
| --- | --- | --- |
| `source_system` | `bitbucket-workspace-audit`, `atlassian-org-audit` | Mandatory to identify source |
| `organization_id` | Org holding event | May not apply to workspace-only log |
| `workspace_slug` | Workspace if identifiable | Never guess |
| `event_id` | Original ID | May be missing in CSV exports; use documented surrogate key |
| `event_time_utc` | Source event time | Do not confuse with ingest time |
| `ingested_at_utc` | Collector receipt/storage time | Per local system clock |
| `actor_id` | Atlassian account/app ID | Avoid relying solely on display names |
| `actor_email` | Email if present | PII, requires RBAC |
| `action` | Event type/action | Preserve raw string |
| `object_type` | Workspace/project/repo/key/... | May need enrichment |
| `object_id` | Resource ID/slug | Preserve exact identifier |
| `ip_address` | IP if present | Never infer actor location blindly |
| `result` | Success/failure if present | Many events record only completed actions |
| `raw_reference` | Path/hash of raw payload | Supports forensics |

**This schema is an organizational recommendation**, not a guaranteed list of fields emitted by Bitbucket.

### 22.1. Fictional Normalized Event Example

```json
{
  "source_system": "bitbucket-workspace-audit",
  "organization_id": "commerce-org",
  "workspace_slug": "commerce-team",
  "event_id": "example-001",
  "event_time_utc": "2026-12-14T09:15:00Z",
  "ingested_at_utc": "2026-12-14T09:18:00Z",
  "actor_id": "example-user-42",
  "action": "Branch restrictions updated",
  "object_type": "repository",
  "object_id": "payment-api",
  "ip_address": null,
  "raw_reference": "sample-only"
}
```

**All data is simulated.** `organization_id` on a workspace log is collector-supplied metadata, not proof the raw workspace record carried that field.

### 22.2. Time Sources and UTC

In Vietnam (UTC+07:00), an event at **16:15 on 14/12/2026** corresponds to **09:15 UTC** the same day. Store all correlations, export windows, and alert rules with explicit UTC/offset timestamps to avoid mismatches across distributed teams.

## 23. Building Detection Rules from Audit Events

Audit logs are valuable when they drive **investigative action**, not just passive storage.

| Suggested Rule | Input Data | Suggested Priority | Action |
| --- | --- | --- | --- |
| Access key added to sensitive repo | Repository Access key added | High | Verify owner and change request |
| Branch restriction removed | Branch restrictions removed | High | Check Git/PR/merges after timestamp |
| Repository transferred workspace | Repository transferred | High | Verify ownership and access |
| Workspace privacy changed | Workspace privacy changed | High | Assess source exposure risk |
| User added to admin group | User added to group | High if sensitive group | Verify approval |
| New webhook destination | Webhook added | Medium/High | Check destination and secret |
| Workspace 2SV requirement disabled | 2SV requirement disabled | High | Incident/change review |
| Repository deleted | Repository deleted | High | Backup/migration confirmation |
| Anomalous SSH/security key | Key added events if supported | Object-dependent | Owner verification |
| Rapid succession of role changes | Audit action sequence | High if anomalous | Correlate actor/IP |
| Event stream halted | Collector health | High | Investigate ingestion/entitlement |
| Data capped at 10k rows | Export integrity check | Medium/High | Split windows, re-collect |

These detection rules **work only when events are logged, collected, and enriched with context**. Never mark “control fully covered” until the data pipeline is verified.

### 23.1. Context-Aware Alerting

“User added to group” is normal during onboarding. Raise priority only when:

- The group holds admin or prod deploy rights.
- The action occurs outside change windows.
- The actor rarely performs admin work.
- Multiple sensitive changes cluster closely.
- IP/device deviates from baseline patterns (where valid data exists).
- No ticket/approval matches.

Do not declare every permission change an incident.

## 24. Sample Investigation: Branch Restriction Removed Before Merge

### 24.1. Fictional Scenario

```text
2026-12-14 09:15Z  Branch restrictions removed
2026-12-14 09:21Z  Repository Access key added
2026-12-14 09:25Z  PR #42 merged
2026-12-14 09:34Z  Pipelines release job started
```

These timestamps are **fictional** for correlation practice. In reality, PR and Pipelines records may come from separate systems.

### 24.2. Investigation Steps

1. Identify workspace/repository and owner.
2. Inspect workspace audit log for **restriction removed**.
3. If org-linked/entitled, search the same window in organization audit.
4. Record actor ID, UTC timestamp, and IP if available.
5. Check **current branch restriction state** to see if policies remain disabled.
6. Check the actor's role at change time and look for change requests.
7. Inspect `Repository Access key added`, fingerprint/owner, and read/write scope per available data.
8. Inspect PR #42: reviewers, approvals, merge commit SHA.
9. Inspect Git commits on critical branches during the unprotected window.
10. Inspect Pipelines/job runs and deployment history.
11. If compromise is suspected, coordinate key/permission revocation per runbook.
12. Archive audit evidence noting sources, coverage, and exclusions.

### 24.3. Framing Conclusions Accurately

**Supported conclusion:** “Audit logs record a branch restriction change at time X by actor Y on repository Z; Git/PR history records merge M afterward.”

**Unsupported jump:** “Y intentionally stole source code” without evidence of intent, permissions, access, or corroborating logs.

### 24.4. When the 30-Day Log Has Expired

If discovered two months later, the workspace General Audit Log may no longer hold the record. Check archives/SIEM/organization audit (if active beforehand); absence from the UI **does not** mean the event never happened.

## 25. Sample Investigation: Webhook Changed to an Unfamiliar Domain

### 25.1. Signal

Workspace audit lists `Webhook added`; the repository currently shows an unapproved webhook URL.

### 25.2. Verification

- Which workspace/repo holds the webhook?
- Who created it, and did they have valid admin permissions?
- Does the URL/domain belong to an approved CI/DLP system?
- Do event subscriptions cover pushes/PRs or sensitive events?
- What internal metadata could payloads expose?
- Were older webhooks deleted in the same timeframe?
- Were there related group/role/key changes?
- Were there suspicious pipeline runs or secret accesses around the same time?

**Never send sensitive payloads to unfamiliar URLs just to test.** Use existing logs or test in a sandbox with synthetic payloads.

### 25.3. Remediation

Once confirmed unauthorized:

1. Pause or disable the webhook per permissions/policy.
2. Preserve evidence before modifying settings.
3. Assess data exfiltration risk and inspect delivery history if available.
4. Check for exposed tokens/credentials and rotate as needed.
5. Restrict who can create webhooks.
6. Audit approvals/branch restrictions and account security.
7. Document post-incident findings and add detection rules.

## 26. Sample Investigation: Suspicious API Token or Access Key

Not all token usage appears in Bitbucket audit logs. Distinguish:

- Atlassian account user API tokens.
- Bitbucket repository/project/workspace access tokens.
- SSH access keys.
- OAuth/Marketplace app access.
- CI service account credentials.
- Cloud provider IAM credentials.

### 26.1. A Sound Evidence Chain

```text
Atlassian account / org audit:
    account/security/token-related event (if logged)
             │
             ▼
Bitbucket workspace audit:
    repository access key / permission event
             │
             ▼
Bitbucket repository / PR history:
    commit, merge, settings state
             │
             ▼
External CI / deployment / cloud IAM:
    token use or resource change
```

Never lump every “token created” event together when privileges and sources differ.

### 26.2. When Compromise Is Suspected

- Identify credential type and current permissions.
- Revoke or rotate per runbook and permissions.
- Check downstream CI dependencies.
- Correlate Git/PR/deployment/registry logs.
- Preserve event evidence; never paste secrets into investigation records.
- Check account 2SV/passkey/SSO status if needed.
- Determine how the credential leaked rather than merely deleting and recreating it.

## 27. SIEM Architecture: Pull API or Push Webhook?

| Criterion | Scheduled Events API Polling | Organization Audit Webhook |
| --- | --- | --- |
| Plan | Per org permissions/API/entitlement | Guard Premium or eligible Enterprise |
| Mechanism | Collector actively GETs via cursor | Atlassian pushes HTTP events |
| Latency | Depends on polling schedule and API | Near real-time, no public SLO |
| Network outage recovery | Retry/backfill within retention | Finite retries; requires reconciliation |
| Event ordering | Must rely on timestamps/cursors | Ordering not guaranteed |
| Duplicates | Possible via overlap/retries | Same event ID may repeat |
| Security | Read-only Org API key/OAuth token | HTTPS receiver and auth header |
| Throughput | Rate limits and pagination | Receiver throughput + retries |
| Long-term storage | Organization-managed store | Organization-managed store |
| Weaknesses | Latency, token expiry, request failures | Webhook delivery not 100% guaranteed |

### 27.1. When to Combine Both?

When both low latency and completeness are required:

```text
Audit webhook → SIEM near-real-time alerts
       +
Events API polling → scheduled reconciliation/backfill
       +
Periodic CSV export → independent evidence sampling
```

Verify live subscriptions before promising all three are available.

### 27.2. Avoiding Importing the Same Event Three Times

Standardize IDs/sources and deduplicate on `(organization_id, source, event_id)` via a clear procedure. If CSVs lack stable IDs, use a documented composite key combining action/actor/time/target plus raw hash **only when documented**, noting collision caveats.

## 28. Securing the Log Collection Pipeline

A collector running in CI or on a server holds sensitive privileges because it stores an **organization API key** reading governance data.

### 28.1. Mandatory Safeguards

- Store tokens/API keys in a secret manager, never committed to Git.
- Grant credentials only the event-read permissions required.
- Set expiry/rotation and accountable owners.
- Never run collectors holding org API keys on unreviewed PRs.
- Restrict CI job network egress and avoid bundling broad cloud roles.
- Never log Authorization headers or token values.
- Send output events to encrypted, access-controlled storage.
- Bound API retries/backoff within quotas.
- Alert if the collector stops fetching events.
- Enforce PR review on scripts/config changes.
- Store checksums/manifests for outputs.

### 28.2. Never Substitute a Repository-Scoped Token for Org Admin Credentials

A `read:repository:bitbucket` token for reading code **does not automatically** hold `read:events:admin`. Separate Bitbucket REST credentials from Atlassian Organizations REST credentials; never distribute organization admin credentials to every repo pipeline.

### 28.3. Avoid Exposing PII in Alerts

An alert only needs minimal context:

```text
High risk: Repository branch restriction changed
Workspace: commerce-team
Repository: payment-api
Time: 2026-12-14T09:15:00Z
Incident ID: SEC-1234
Details: secure SIEM link
```

Never dump full email lists, IPs, or tokens into wide chat channels simply because the webhook payload carried them. Link to the access-controlled SIEM instead.

## 29. Compliance: Retention, Viewing Rights, and Data Protection

Audit data may contain personal data:

- Actor email/ID.
- IP addresses and inferred locations.
- Repository/project names.
- Account/security actions.
- User access and permission group details.
- Other event-specific context.

You must:

1. Define the **purpose** of collection: security, audit/compliance, troubleshooting.
2. Collect only fields required by policy.
3. Define who can view raw vs. normalized logs.
4. Encrypt in transit and at rest.
5. Set retention per legal/company policy.
6. Enforce RBAC and audit access to the SIEM itself.
7. Maintain legal hold/incident freeze procedures when needed.
8. Never transfer logs containing internal metadata to unapproved third parties.
9. Document data regions/processors if exporting outside Atlassian.
10. Verify deletion/anonymization at end of retention per regulations.

**Atlassian's ability to retain logs for 365 days does not mean an organization is permitted to retain personal data indefinitely.** Follow legal bases and privacy policies.

## 30. Testing Coverage: Live Events vs. Catalog Promises

A control is **tested** only with live tenant evidence.

### 30.1. Non-Destructive Test

In a sandbox workspace with proper permissions:

1. Record the test workspace/repo names and UTC timestamp.
2. Obtain approval to alter a **non-sensitive**, reversible setting, e.g., repo description.
3. Make the change via UI using a sandbox admin account.
4. Wait briefly for ingestion lag.
5. Check the workspace Audit Log for the event **if supported by the tenant**.
6. If org-linked/entitled, search the organization Audit log.
7. Note presence/absence, fields, lag, source, and retention length.
8. Revert if needed and check the corresponding revert event.
9. Do not mark absence as a bug if the action falls outside committed coverage.
10. Never alter production permissions, remove branch rules, or create real tokens just to test.

### 30.2. Test Results Table

| Control | Expected | Observed | Pass / Fail / Reason |
| --- | --- | --- | --- |
| Workspace audit menu | Workspace admin can view | Record per UI | TBD |
| Event for sandbox edit | Present if action type rolled out | Record event ID | TBD |
| Organization link | Workspace listed under Apps | Record link state | TBD |
| Organization audit log | Events per entitlement | Record filter/date | TBD |
| CSV export | Email and valid file | Row count/hash | TBD |
| API polling | 200 and cursor/pages | Log metadata | TBD |
| Webhook feature | Tab visible per plan | Record entitlement | TBD |
| SIEM ingestion | Event ID stored once | Record SIEM query | TBD |

`TBD` means **unverified**, not PASS.

## 31. Runbook When the Organization Log Shows No Data

**Symptom:** Workspace audit log has events, yet `admin.atlassian.com` shows no records.

1. Verify the exact organization ID and workspace.
2. Check whether the workspace is linked and since when.
3. Check whether the viewing account holds properly scoped organization/unit admin rights.
4. Check Guard/Enterprise subscriptions and app coverage.
5. Change the default 7-day date filter to the required range.
6. Search using exact action names and user/actor aliases.
7. Check managed account/domain claims when events involve accounts.
8. Wait for reasonable ingestion lag, then recheck.
9. Check if the event type has rolled out to your tenant.
10. Check event exclusions if the feature exists.
11. Check whether the retention window has elapsed.
12. If needed, open a support ticket with UTC time, source/actor/action, and workspace event ID (no secrets).
13. Explicitly document the **coverage gap** for compliance reports.

**Never assume “Guard is broken”** simply because an event is missing when the tenant isn't linked or lacks entitlement.

## 32. Symptom-Based Troubleshooting

| Symptom | Possible Cause | What to Check | Resolution |
| --- | --- | --- | --- |
| Workspace lacks Audit Log | Not a workspace admin or different UI | Workspace role, Security menu | Ask admin to verify permissions |
| Workspace log missing older events | Past ~30-day default retention | Event timestamp, archived exports | Check org/SIEM/backups |
| Organization Audit tab missing | Subscription/role/org model ineligible | Guard/Enterprise, admin roles | Check entitlement/support |
| Org log missing Bitbucket events | Workspace unlinked or linked late | Apps → Atlassian apps | Link with dual roles; no backfill |
| Org view shows only 7 days | Default date filter | Filter dates | Expand date range |
| Recent event not visible yet | Few-minute ingestion lag | Timestamp/refresh | Wait and re-check |
| Event listed in KB yet missing in tenant | Incremental rollout | Feature availability, support | Log coverage gap |
| Actor email unsearchable | Managed account scope or alias | Domain claim, account ID | Filter by valid fields |
| CSV capped at 10,000 events | Export cap | Row count/date span | Split windows or use API |
| CSV missing data older than 180 days | Export UI limit | Export documentation | Use alternate supported collection |
| CSV download link fails to open | Email link expired after 1 day | Email timestamp | Re-run export |
| Audit retains 365 days yet CSV falls short | View retention vs. export window differ | Guard docs, export docs | Plan API/archival collection |
| API `/events` returns 429 | Filtered endpoint rate limit | Request rate | Back off, switch to polling API |
| API returns 401 | Org credential/token invalid | Auth method/expiry | Rotate right token type |
| API returns 403 | Missing role/scope/entitlement | `read:events:admin`, org access | Grant appropriate permissions |
| API returns 404 | Wrong Org ID/path or unauthorized | Org mapping/docs | Fix ID/URL |
| Collector missed a page of events | Cursor/checkpoint saved too early | Logs/manifest | Retry before checkpointing, dedup |
| Duplicate events in SIEM | Retries or window overlap | Event IDs | Deduplicate |
| SIEM timeline out of order | Out-of-order webhook delivery | Event time vs. ingest time | Sort by source event time |
| Audit webhook missing | Lacks Guard Premium/eligible Enterprise | Plan, Settings | Use API/CSV per entitlement |
| Audit webhook deliveries failing | Receiver/TLS/auth/timeout | Delivery info, endpoint logs | Fix receiver, reconcile |
| Webhook dropped events | Finite retries, no SLO | Counts/API polling | Backfill/reconcile |
| Events missing due to exclusions | Event type excluded from storage | Exclusion settings | Restore rule going forward |
| Git clones/commit diffs absent | Audit does not cover these actions | Git/PR/other logs | Collect from specialized sources |
| User role changed without before/after | Event may omit full detail | Permission snapshots/tickets | Supplement with config snapshots |
| Other “Audit Log” API returns Bitbucket 404 | Confused Jira/Confluence Workspace Events | Product applicability | Use Org Events API |
| Alerts expose excessive personal data | Broad SIEM forwarding/permissions | Raw vs. summarized payload | Minimize/redact/RBAC |

### 32.1. Seven-Layer Investigation Model

```text
(1) Source: workspace audit, org audit, or Git/Pipelines?
    ▼
(2) Identity: does the role have rights to view that source?
    ▼
(3) Entitlement/link: org/Guard/workspace connected?
    ▼
(4) Coverage: event type rolled out and not excluded?
    ▼
(5) Time: UTC, 7-day filter, retention, ingest lag?
    ▼
(6) Export/transport: 10k CSV cap, API cursor, webhook retries?
    ▼
(7) Evidence: raw, hash, actor, resource, correlation?
```

If any layer fails to PASS, never claim “we have a complete audit trail”.

## 33. Hands-on Exercises

### Exercise A — Classifying Log Sources

For each question, pick the primary source and supplementary source:

1. Who added a member to the workspace?
2. Who deleted a branch restriction?
3. In which commit was `bitbucket-pipelines.yml` modified?
4. Which PR merged into `main`?
5. Which Jenkins job published the image?
6. Who added a repository access key?
7. From which IP did the user sign in via SSO?
8. Which image digest is running in production?
9. When was the Atlassian authentication policy changed?
10. Who created a new webhook pointing to an external domain?

**Requirement:** do not answer “Audit Log” for all items. Explain the distinction between action events and Git/CI history.

### Exercise B — Drawing an Entitlement Matrix

An organization has three groups:

```text
Team A: Bitbucket workspace admin, no Guard
Team B: Organization admin + Guard Standard
Team C: Organization admin + Guard Premium
```

Fill in the table:

| Need | A | B | C |
| --- | --- | --- | --- |
| View workspace General Audit | Per workspace admin | Per workspace admin | Per workspace admin |
| Bitbucket organization log | Needs verification/entitlement | If workspace linked & supported | If workspace linked & supported |
| Organization CSV | Needs org access/data | Per org role | Per org role |
| Organization audit webhook | Not by default | Insufficient with Guard Standard alone | Yes if org admin, plan, and settings support |
| Query Organizations Events API | Needs separate credential/role | Needs separate credential/role | Needs separate credential/role |

Explain why **Bitbucket Premium** cannot substitute for **Guard Premium** in the audit webhook column.

### Exercise C — Checking Retention

Assume today is 15/12/2026:

1. Workspace log had an event 45 days ago: is it guaranteed to remain?
2. An organization with Guard Standard has collected since 01/10/2026: can it query beyond 60 days?
3. Can the org's CSV export retrieve events from 300 days ago simply by changing the filter?
4. If a workspace linked to the org on 10/12, will events from 01/12 be backfilled?
5. If an older Bitbucket KB says Guard retains 180 days while the 2026 Guard page says 365, how should you verify?

### Exercise D — Designing Lossless CSV Exports

An organization generates 65,000 audit events/week. With a 10,000-row Export cap:

- Into how many initial windows must you split?
- How do you handle a window that still contains 12,000 events?
- Where do you record row counts, timestamps, and hashes?
- How do you catch boundary duplicates?
- Within what timeframe must the email download link be used?
- Why doesn't a 10,000-row file prove complete collection?

### Exercise E — Events API Collector

Outline the pseudo-flow:

```text
GET /admin/v1/orgs/{orgId}/events-stream
  → save events
  → follow server cursor
  → retry 429 with backoff
  → checkpoint only after durable write
```

Explain how to protect the org API key, follow next pages, deduplicate, and alert when ingestion stalls.

### Exercise F — Webhook Delivery and Duplicates

A SIEM receives the same event ID three times, and a newer event arrives before an older one.

- Does this violate audit webhook documentation?
- Which key should you deduplicate on?
- Which timestamp orders the timeline?
- Should webhooks alone be trusted for completeness?
- When webhook retries fail, what is the reconciliation source?
- Which plans are required to enable audit webhooks?

### Exercise G — Investigating a Removed Branch Restriction

Given fictional evidence:

```text
09:15Z Branch restrictions removed
09:21Z Repository Access key added
09:25Z PR #42 merged
09:34Z Production deployment started
```

Draft a timeline, cite the source for each piece of evidence, distinguish **what is recorded** from **what remains unproven**, and propose permission revocation and evidence preservation steps.

### Exercise H — Assessing Coverage During Incremental Event Rollout

A `Webhook added` event appears in the KB but is absent in a sandbox tenant.

- Which workspace/role should you check?
- Could the event type not be rolled out yet?
- Could the 7-day filter hide it?
- How do organization linking/entitlements affect visibility?
- Could event exclusions be active?
- Should the auditor report state “PASS”, “FAIL”, or “UNVERIFIED/COVERAGE GAP”?

### Exercise I — Protecting Personal Data

A SIEM ingests events containing actor emails, IPs, and resource metadata. Design:

- Who can view raw logs?
- Who receives only summary alerts?
- Where is data encrypted?
- Retention duration per policy?
- Legal hold handling?
- Service identity governance for reading organization logs?
- Why must full CSVs never sit on personal laptops?

## 34. Self-Assessment Questions

1. What are the two Bitbucket Cloud audit log layers?
2. Which menu hosts the Workspace General Audit Log?
3. Who can view the workspace audit log per documentation?
4. Does the Workspace General Audit Log require Atlassian Guard?
5. Roughly how long is the default workspace audit retention?
6. Does workspace audit contain full Git commits/diffs?
7. Where does the organization audit log live?
8. How does an organization admin differ from a workspace admin?
9. Why must a workspace link to the correct Atlassian organization?
10. What permissions are required to link a workspace?
11. Does linking a workspace today retroactively populate all past events?
12. How do Guard Standard/Premium differ from Bitbucket Standard/Premium?
13. Which Guard plans list Bitbucket app admin/user logs?
14. Which entitlements do audit-log webhooks require?
15. Why must organizations without Guard verify their tenant instead of assuming 180 days?
16. Why does the View audit log page default to 7 days?
17. What is the new Guard Standard/Premium retention effective 01/10/2026?
18. What Guard retention period did older Bitbucket KB docs state?
19. What are the event count and time limits for CSV export?
20. When does the CSV download email link expire?
21. Why must export time windows be split?
22. Why compute SHA-256 hashes for evidence files?
23. Is ALQL SQL or an audit query language?
24. Which field is mandatory in ALQL queries per docs?
25. What is `/admin/v1/orgs/{orgId}/events-stream` used for?
26. Why is `/events-stream` better than `/events` for continuous polling?
27. Which credential/permission types does the API require?
28. Why can't a Bitbucket repo API token access the organization audit API?
29. Which apps are currently documented for Audit Log Workspace Events API v1?
30. Do audit webhooks guarantee ordering?
31. Can audit webhooks send duplicate deliveries with the same ID?
32. Up to how many times do audit webhooks retry per documentation?
33. Is there a public SLO for audit webhooks?
34. How do event exclusions affect future vs. historical data?
35. Why doesn't an event catalog guarantee every event exists in a tenant?
36. Which event coverage relates to managed accounts/domain claims?
37. If organization audit omits an IP, should you infer it from timezone?
38. Which source tells you which files changed in a commit?
39. Which sources show who deployed to production?
40. Why doesn't a “Branch restriction removed” event prove malicious intent alone?
41. Should a SIEM store `event_time` and `ingest_time` separately?
42. Why do logs need internal organizational retention even if Atlassian retains 365 days?
43. Why must org API keys never be exposed to unreviewed PR CI jobs?
44. What must compliance staff document if an event is excluded or not rolled out?
45. What signs suggest a collector lost events?

**Passing criteria:** Learners accurately distinguish workspace/organization audits from Git/CI sources; design entitlement/role matrices; confirm retention/export limits; describe CSV/API/webhook collection handling duplicates/ordering; complete the investigation case; and report coverage gaps honestly.

## 35. Operational Checklist for Audit Event Collection

### Governance and Entitlements

- [ ] Verified exact organization ID and workspace slugs/UUIDs.
- [ ] Recorded whether and when the workspace was linked.
- [ ] Assigned owners/roles for workspace logs and organization logs.
- [ ] Verified live Guard Standard/Premium or Enterprise subscriptions.
- [ ] Did not conflate Bitbucket plan with Guard plan.
- [ ] Confirmed event catalog rollout inside the live tenant.
- [ ] Documented uncertainty around availability/retention if Guard is absent.
- [ ] Scheduled periodic checks for plan and feature changes.

### Collection

- [ ] Separated workspace audit and organization audit sources.
- [ ] Used accurate UTC date ranges, never relying on the default 7 days for long investigations.
- [ ] Scheduled exports ahead of retention expiration.
- [ ] Split CSV exports whenever approaching 10,000 events.
- [ ] Recorded row counts, min/max timestamps, distinct IDs, and file hashes.
- [ ] API collector uses proper scopes/credentials.
- [ ] Cursors and checkpoints persisted durably.
- [ ] Retry/backoff implemented for 429 and network errors.
- [ ] Never assumed webhooks guarantee exactly-once delivery.
- [ ] Deduplication and out-of-order handling active.
- [ ] Reconciliation path ready if webhook/API ingestion fails.
- [ ] Alert configured for abnormal drops in event volume.

### Security

- [ ] Org credentials stored in a secret manager with owner-managed rotation and expiry.
- [ ] PR jobs never receive org API keys.
- [ ] Receivers use HTTPS and supported authentication.
- [ ] Raw logs/encrypted storage protected by RBAC.
- [ ] PII/IPs/emails governed by privacy policy and retention.
- [ ] SIEM alerts carry only minimal metadata.
- [ ] Audit evidence preserved during incidents/legal holds.
- [ ] Event exclusion edits governed and audited.

### Coverage and Investigation

- [ ] Mapped required events against threat model.
- [ ] Did not confuse KB catalog entries with live tenant coverage.
- [ ] Did not substitute workspace audit for Git/PR/Pipelines histories.
- [ ] Correlated across actor, object, source SHA, and time.
- [ ] Maintained runbooks for key/role/branch/webhook changes.
- [ ] Documented coverage gaps clearly without equating missing events to non-occurrence.
- [ ] Evidence records source, event ID, UTC time, collector identity, and integrity hash.
- [ ] Reports never claim SLAs or completeness guarantees not committed by the vendor.

## 36. Official References

The sources below belong to **Atlassian Bitbucket Cloud** and **Atlassian Administration/Guard**. Features, retention, and entitlements may change after the review date; verify against live documentation and tenants before production deployment.

- [Bitbucket Cloud audit log events — Atlassian Support KB](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/)
- [Bitbucket Cloud audit log in Atlassian Guard — Atlassian Support KB](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-in-atlassian-guard)
- [Add a new Atlassian app or collection to your organization — Link Bitbucket](https://support.atlassian.com/organization-administration/docs/add-a-new-product-to-your-organization/)
- [What activities does the audit log include? — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/accessing-audit-log-activities)
- [View audit log activities — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/view-audit-log-activities/)
- [Export audit log — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/export-audit-logs/)
- [Audit log activities database — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/audit-log-activities-database/)
- [Monitor and audit activity in your organization — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/monitor-and-audit-activity-in-your-organization/)
- [What is advanced search in audit log? (ALQL) — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/what-is-advanced-search-in-audit-log/)
- [ALQL fields — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/alql-fields/)
- [Send audit log activities to another tool using webhooks — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/learn-more-about-audit-log-webhooks)
- [Manage event exclusions from your audit log — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/manage-event-exclusions-from-your-audit-log/)
- [Atlassian Guard app and plan availability — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/atlassian-guard-product-and-plan-availability/)
- [Organizations REST API — Events](https://developer.atlassian.com/cloud/admin/organization/rest/api-group-events/)
- [Organizations REST API — Authentication and rate limits](https://developer.atlassian.com/cloud/admin/organization/rest/)
- [Cloud Admin authorization scopes](https://developer.atlassian.com/cloud/admin/scopes/)
- [Audit Log REST API — Workspace Events (Jira/Confluence scope)](https://developer.atlassian.com/cloud/admin/audit-log/rest/intro/)
- [Bitbucket Cloud REST API — Workspaces](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/)
- [Bitbucket Cloud REST API — Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/)
- [Bitbucket Cloud REST API — Commits](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commits/)
- [Bitbucket Cloud REST API — Pull requests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/)
- [Bitbucket Cloud — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [Bitbucket Cloud — Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)

**Key takeaway:** Collecting audit events in Bitbucket Cloud **depends on log source, organization/workspace scope, permissions, and plan**. The Workspace General Audit Log records a subset of admin changes over a short default window; organization auditing via Atlassian Administration provides broader context when workspaces are linked and entitled. Distinguish **365-day Guard retention** from the **7-day default filter** and **10,000-event/180-day CSV limits**; never assume non-Guard tenants retain organization history given documentation discrepancies. For SIEMs, combine exports, APIs, and webhooks per entitlement, **deduplicate, reconcile, protect PII, and preserve evidence integrity**. Audit logs never replace Git, PR, Pipelines, Deployments, or cloud IAM logs for full-scope investigations.

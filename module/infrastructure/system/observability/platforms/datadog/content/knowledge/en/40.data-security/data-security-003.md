# Controlling Log Access with Mechanisms Fit for the Organization

Logs help operations teams find errors, correlate requests with traces, and reconstruct incident timelines. Precisely because they carry rich context, a log record may contain data that not everyone in the organization needs to read.

Log access control must answer clearly: who may read which set of records, which actions they may perform, and through which access paths. A dashboard filtered by team or an account lacking configuration edit permissions is not enough to answer those questions.

This lesson explains how to choose among Datadog mechanisms, build data scopes from trusted tags, and verify effective permissions. Sample teams, roles, labels, and records are learning data, not pre-built Datadog configurations.

## 1. Start from Job Needs

Before creating roles or policies, describe the work that needs to be done.

| Group | Reasonable Read Need in Example | What Is Not Automatically Implied |
| --- | --- | --- |
| Developer Commerce | Development logs for services they own | All production logs |
| Commerce on-call | Production logs needed for on-call services | Logs of every domain |
| Payments on-call | Payment-related logs within selected scope | Audit logs of all systems |
| Security investigators | Security data serving assigned duties | Everyone on the team having unlimited access |
| Platform configuration | Manage log processing paths per responsibility | Automatically needing to read all log contents |
| Automation | Dataset needed for a specific task | Using a general administrator's permissions |

This table shows illustrative policies. Real organizations may require different scopes.

A clear requirement:

> Commerce developers can read Commerce development logs. On-call responders can be granted the corresponding production scope. Someone who only manages pipelines does not receive broader content read access because of a configuration role.

A vague requirement:

> Everyone only sees their own logs.

"Their own" could mean team, service, environment, or tenant. You must choose an enforceable data boundary that has an owner.

## 2. Distinguish Authentication, Action Permissions, and Data Scope

| Layer | Question |
| --- | --- |
| Authentication | Which identity is logging in or calling the API? |
| Feature permissions | Can the identity read logs, edit pipelines, or create archives? |
| Data scope | Within logs, which records are permitted to be read? |
| Asset permissions | Who can edit a specific dashboard, notebook, or configuration? |
| Sensitive content | Which data must be removed or processed before use? |
| Lifecycle | When are permissions granted, reviewed, and revoked? |

Datadog uses roles to grant permissions; users with multiple roles receive the permissions granted by those roles. Custom roles and mappings from identity systems are available according to organization configuration. [Access Control](https://docs.datadoghq.com/account_management/rbac/).

Consequently, "read-only" must be interpreted literally. Not being able to edit does not mean only being able to view a small dataset. Read capability and read scope are two things that must be defined separately.

Similarly, logging in via SSO only authenticates and grants permissions according to configured mappings. It does not automatically create a "team logs only" policy.

## 3. Separate Reading Logs from Managing the Log System

A functional model:

```mermaid
flowchart LR
    U[User or service identity] --> R[Roles and permissions]
    R --> D[Log data read permission]
    R --> C[Configuration permission]
    D --> B[Effective data boundary]
    B --> L[Returned records]
    C --> P[Pipelines, indexes, archives, and related assets]
```

Permissions for pipelines, indexes, archives, or generated metrics serve different purposes than data read permissions. Datadog maintains a distinct list of permissions for log operations; some permissions can be granted per supported asset/scope. [Logs RBAC Permissions](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/).

Design roles by task:

| Suggested Role | Permissions to Consider | Do Not Grant by Default for Convenience |
| --- | --- | --- |
| Log reader | Read appropriate dataset | Edit ingestion paths |
| Log configuration maintainer | Perform assigned config actions | Read all content |
| Archive operator | Access archives per duty | All archives and other data |
| Access administrator | Manage boundaries and membership | Unrelated application tasks |
| Temporary incident reader | Scope serving the incident | Permanent org-wide permissions |

This table illustrates separation of duties, not built-in role names. Cross-check actual permissions before creating roles.

If a product does not allow separating a capability at the desired granularity, record that as a design limitation. Do not describe a boundary as finer-grained than what the system actually enforces.

## 4. Two Log Data Restriction Mechanisms to Distinguish

Datadog has log restriction queries and Data Access Control with Restricted Datasets. They are different mechanisms. Documentation recommends choosing one primary solution for logs; if both are applied, both take effect. [Data Access Control](https://docs.datadoghq.com/account_management/rbac/data_access/).

A goal-based selection guide:

| Organizational Situation | Mechanism to Evaluate |
| --- | --- |
| Already operating logs RBAC via roles and queries | Restriction queries with related logs permissions |
| Want to govern data boundaries by designated groups | Restricted Datasets per current capabilities |
| Have legacy index-based configuration | Inspect legacy permissions before replacing |
| Transitioning mechanisms | Migration plan and effective-permission testing |
| Need to hide part of content inside a record | Appropriate data processing mechanism, not just record filtering |

Do not switch mechanisms just because a name sounds newer. Choose based on policy, coverage, operability, and features available in the organization.

Do not configure multiple layers simultaneously without knowing their effects. When a user lacks data, you must know which layer is blocking and which layer is permitting.

## 5. How Do Restriction Queries Limit the Record Set?

Restriction queries narrow the logs that `logs_read_data` allows reading. API documentation states that a user's log queries return only events matching one of their restriction queries, applying across surfaces such as Explorer, Live Tail, rehydration, and dashboard widgets. The mechanism supports reserved attributes, messages, and tags. [Logs Restriction Queries](https://docs.datadoghq.com/api/latest/logs-restriction-queries/).

Example policy in this lesson:

```text
team:commerce env:dev
```

The intent is the log set belonging to both Commerce and development according to trusted tags. Use syntax and filters supported by the mechanism, and verify on sample data before attaching to a role.

A suggested configuration workflow:

1. Identify the role needing read access.
2. Create a query describing the permitted dataset.
3. Attach the query to the role.
4. Review all roles of the target account.
5. Test permitted and unpermitted access.
6. Record the owner and review procedure.

In Datadog, a role can have at most one restriction query attached; attaching a new query replaces the previous association. [Logs RBAC Permissions](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/).

Do not split individual conditions across multiple roles expecting them to automatically intersect.

## 6. Understand Additive Permissions with Multiple Roles

Suppose the restriction queries mechanism is used:

```text
Role A: allowed to read team:commerce
Role B: allowed to read env:prod
```

Under the additive model, an account with both roles can read the set granted by A or B. It is not automatically restricted to "Commerce production."

Datadog describes data from multiple roles as the union of permissions; for example, one role by service and one role by environment create a union scope. [Logs RBAC Permissions](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/).

Set model for the example:

```text
A = Commerce logs in all environments
B = production logs of all teams

A ∪ B:
- Commerce development
- Commerce production
- Payments production
- other production logs belonging to B

A ∩ B:
- Commerce production only
```

If the policy intends A intersected with B, that exact boundary must be expressed in the chosen mechanism—do not rely on a second role to "narrow" the first role.

A role without read permissions also does not revoke read permissions received from another role.

In particular, if an account still holds an unrestricted read role, adding a narrow role may not yield the intended restricted outcome. Inspect the effective permissions of the entire identity.

## 7. Restricted Datasets Have a Different Scoping Model

With Data Access Control, you can restrict Logs inside a Restricted Dataset and designate Teams/Roles for access. Outside datasets, the Unrestricted default allows users with appropriate permissions to view; a Restricted mode hides data outside granted scopes. Unrestricted groups are granted per telemetry type. Each telemetry type uses one consistent tag/attribute key for its dataset strategy. [Data Access Control](https://docs.datadoghq.com/account_management/rbac/data_access/).

To avoid confusion with multi-condition queries, this example proposes a dedicated tag:

```text
access_scope:commerce-dev
access_scope:commerce-prod
access_scope:payments-prod
access_scope:security-prod
```

These values are conventions of this lesson, not auto-generated tags.

The idea is to encode the chosen organizational boundary into a stable dimension. Other operational tags such as `service` and `env` can still exist for investigation.

If the organization already uses another key for the same telemetry, review the existing strategy before adding new datasets. Do not mix conflicting partitioning schemes.

## 8. Choose Behavior for Logs Outside Classified Scopes

The policy must state clearly what happens when:

- A new log lacks the boundary tag.
- A new service appears.
- A new tag value has not yet been configured.
- A tag is misspelled.
- Data carries multiple boundary values.
- A pipeline fails to process logs as expected.

There are two common organizational intents:

| Intent | What Must Be Guaranteed |
| --- | --- |
| Protect only specific known sensitive sets | Protected sets are complete and accurately labeled |
| Show only explicitly granted sets | Unclassified data does not accidentally expand permissions |

The two intents require appropriate configurations, not merely identical dataset names.

Before changing visibility mode for data outside datasets, inventory which user groups and automations depend on those logs. A change making data disappear can impact investigations if unprepared.

The team's plan should identify an authorized administrative access path to recover from misconfiguration. That is part of permission change design, not a reason to keep broad read access for everyone.

## 9. Tag Quality Is Part of the Access Boundary

If a policy relies on tags, you must know who and which component determines those tags.

A suggested classification path:

```text
Log source
→ managed collection environment metadata
→ normalize and attach boundary label
→ validate allowed values
→ send/store per design
→ read policy based on defined labels
```

Do not take a field sent by an external client and treat it as ground truth about team or sensitivity level.

For example, a request body containing `team=commerce` does not mean the record may be classified as Commerce. Labels used for access must be attached from trusted system sources.

Design questions:

| Question | Decision Example |
| --- | --- |
| Who owns the label schema? | Observability team coordinating with data owners |
| Who may change mappings? | Designated configuration role |
| How are missing values handled? | Per unclassified data policy |
| Are unknown values accepted? | Validation and handling point of contact |
| Can one log have multiple labels? | Define meaning clearly and test permissions |
| Are labels preserved in archives? | Inspect storage and historical read paths |

Do not use broad wildcards to mask a poorly understood classification issue. A shorter query does not necessarily reflect a more accurate boundary.

## 10. Build a Desired Access Matrix Before Configuring

Example matrix:

| Identity | Commerce dev | Commerce prod | Payments prod | Security prod | Edit Policy |
| --- | --- | --- | --- | --- | --- |
| Commerce developer | Yes | No | No | No | No |
| Commerce on-call | Per duty | Yes | No | No | No |
| Payments on-call | No | No | Yes | No | No |
| Assigned security investigator | Per granted scope | Per granted scope | Per granted scope | Yes | No by default |
| Configuration maintainer | No by default | No by default | No by default | No by default | Per responsibility |
| Access administrator | Per admin policy | Per admin policy | Per admin policy | Per admin policy | Yes per permissions |
| Automation reading Commerce prod | No | Yes | No | No | No |

"Yes" represents policy intent, not a verified result. After configuration, fill in actual outcomes in a test matrix.

If someone needs both developer and on-call roles, determine the combined scope intentionally. Do not attempt to use an on-call role as a "deny role" against developer permissions.

If Security needs a portion of application logs, grant that exact scope per duty rather than assuming permissions on security logs equate to permissions on all logs.

## 11. Choose One Primary Mechanism for a Pilot

For an organization already using restriction queries, a pilot could be:

```text
One CommerceDevReader role.
One query team:commerce env:dev.
Test account without other broad log read roles.
Marker set including Commerce dev, Commerce prod, and other teams.
```

For an organization choosing Restricted Datasets, a pilot could be:

```text
One access_scope key per current logs strategy.
One test dataset with value commerce-dev.
Groups granted strictly per the matrix.
Behavior outside scope explicitly decided.
Test account and markers for ungranted values.
```

These are two learning options. You do not need to deploy both to complete a pilot.

Record the baseline state: which mechanisms exist, which legacy index permissions remain in effect, and who owns them. If you do not know which mechanism the system uses, inventory before applying additional configuration.

Datadog provides a guide on team-based logs RBAC, including tags, roles, and log asset permissions. Use it as a starting point for the corresponding flow. [How to Set Up RBAC for Logs](https://docs.datadoghq.com/logs/guide/logs-rbac/).

## 12. Indexes, Retention, and Read Permissions Have Different Goals

Indexes can serve routing, retention, and data volume management. Splitting indexes alone does not prove there is a policy restricting users to read only the corresponding index.

If an organization still uses legacy Logs Read Index Data permissions, inspect those alongside other read restrictions. [Logs RBAC Permissions](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/).

Distinguish:

| Change | Question Addressed |
| --- | --- |
| Split index | Where data is organized/stored |
| Change retention | How long data is kept |
| Exclusion filter | Which data is indexed per configuration |
| Read policy | Which identity can read which records |
| Pipeline processing | How content/metadata is transformed |

Do not change routing or drop data solely to stop someone from finding it when the real need is access control.

Nor should you extend retention to "preserve access" for investigators. Data lifecycle and permission lifecycle must be decided separately, then coordinated for specific use cases.

## 13. Dashboard Permissions Do Not Replace Data Permissions

Datadog provides granular access control for supported assets such as dashboards, notebooks, and monitors. Supported principals and controls depend on asset type. [Granular Access Control](https://docs.datadoghq.com/account_management/rbac/granular_access/).

When designing, examine two questions:

```text
Who can open or edit this asset under its mechanism?
When the asset reads/displays data, which data is actually returned?
```

A saved view with a `team:commerce` filter only describes a saved perspective. Users with broad data permissions can search another way; users with narrow permissions should not gain expanded data merely by receiving a URL.

A dashboard for Commerce should use queries suited to the need, but display queries are not the sole access boundary.

When testing, open a direct link to out-of-scope data using the assigned test account. The goal is to verify policy, not attempt privilege escalation. The expected result is not returning ungranted content under the active mechanism.

Do not use an admin account to test the experience of a narrow reader. An admin's results do not reflect the target account's effective permissions.

## 14. APIs and Automation Must Have Separately Verified Identities

A script can read logs using credentials of an identity different from the person running the script. Therefore, check:

- The endpoint and authentication mechanism in use.
- The identity or service account behind the credentials.
- Effective roles/scopes.
- Data boundaries of that identity.
- Where output is written.
- Who can run or edit the script.

Datadog service accounts are non-interactive accounts that can own resources and shared credentials for automation. [Service Accounts](https://docs.datadoghq.com/account_management/org_settings/service_accounts/).

Example model:

```text
Commerce Automation:
Goal: aggregate Commerce production errors.
Identity: service account with an owner.
Data scope: only the set serving the task.
Output: defined location with appropriate recipients.
Access policy edit permissions: not part of task needs.
```

Do not use administrative credentials in a script and then judge security solely by a narrow query in code. Anyone editing the query can change the requested scope; system-side permissions still must be appropriate.

If a workflow runs under an Owner or service account, output must be evaluated under that exact execution identity. Do not assume the button-clicker's permissions are the only ones taking effect.

The practice exercise does not require creating or printing credentials. You can verify using a test integration approved by the organization.

## 15. Historical Logs Require Checking Archive and Rehydration Paths

Rehydration brings logs from customer archives back into Datadog for analysis; this operation requires appropriate archives and storage authentication/authorization. Archive Search also has mechanisms to access historical data per configuration. [Rehydrating from Archives](https://docs.datadoghq.com/logs/archives/rehydrating/).

A complete check model:

```text
Read live logs in Datadog.
Read/search archives via Datadog if supported and granted.
Create historical views or rehydration if permitted.
Read storage directly via cloud permissions.
Read exported data in other systems.
```

Do not infer from "not visible in Explorer" that a user lacks a direct storage read path. Datadog policies and cloud store permissions must be managed on their respective enforcing systems.

For old data, check whether boundary labels are still present. If current policy requires `access_scope` but earlier archives lack that label, you need a historical classification plan or corresponding access limits.

Do not label all rehydrated logs as one team just so a requester can read them. If the archive contains multiple domains, doing so can break data boundaries.

Rehydration needs can also incur costs and additional retained data. Grant permissions per necessary task and record the owner of historical views.

## 16. Links, CSVs, and Records Saved in Notebooks Have Different Lifecycles

Log Explorer supports sharing views, exporting CSVs, and saving individual logs into notebooks. Log displays saved inside notebooks can persist after the original logs expire past retention. [Export Logs](https://docs.datadoghq.com/logs/explorer/export/).

Therefore, distinguish:

| Form | What Must Be Managed |
| --- | --- |
| Link to Log Explorer | Opener's identity and policy at source |
| Downloaded CSV | Copy on device or receiving system |
| Log in notebook | Saved content and permissions on that asset |
| Screenshot | What was displayed at capture time |
| Excerpt in incident/chat | Recipients and copy lifecycle |
| Automation report | Creating identity, dataset, and output destination |

Do not assume changing permissions on original logs will revoke every copy already created. Choose sharing location and necessary data volume at the moment copies are created.

If an incident needs evidence from sensitive logs, you can record technical conclusions and link to the source rather than pasting the entire payload. If an excerpt is required, retain only the meaningful portion and verify permissions at the storage location.

Do not use chat or notebooks as a workaround for people not granted the data. The goal is sharing necessary information per policy, not making the same content readable to everyone in another form.

## 17. Record Read Permissions Do Not Equal Field-Level Processing

Restricting returned log sets and handling sensitive data inside a log are two distinct problems.

For example:

```text
An error record contains:
- service and timestamp
- timeout type
- technical identifier needed for investigation
- an unnecessary sensitive value
```

You should not solve an unnecessary value solely by letting fewer people read the log. Check whether the source should emit that value at all.

Datadog Sensitive Data Scanner provides detection/tagging and data processing capabilities per configuration. With the mask action, users with `Data Scanner Unmask` permission can view masked data on supported surfaces. Masking is not equivalent to deletion or irreversible redaction. [Manage Sensitive Logs Data Access](https://docs.datadoghq.com/logs/guide/manage-sensitive-logs-data-access/).

A team policy should separate:

| Question | Decision Type |
| --- | --- |
| Which group does this record belong to? | Access boundary |
| Does this field need to be collected? | Logging design |
| How should it be masked or removed? | Data processing |
| Who needs to view it back if mechanism allows? | Special permission |
| Where is old data already located? | Lifecycle and copy handling |

Do not describe a record filter as field-level masking. Verify exact capabilities before making commitments to data owners.

## 18. Monitors and Aggregate Outputs Need Separate Review

Under Data Access Control, Datadog documentation states monitors execute as a system user with full data access; therefore, permissions to create monitors reading sensitive data and monitoring of those monitors must be reviewed. [Data Access Control](https://docs.datadoghq.com/account_management/rbac/data_access/#monitors).

For organizational design, ask additional questions:

- Who can create or edit queries?
- Does the query read a dataset needing restriction?
- Does the notification contain counts, log samples, attributes, or links?
- Are recipients and receiving channels appropriate?
- Which assets retain content after notification?
- Does any automation read broad data and output to narrow-permission places?

Do not infer the permissions of every background evaluator from the creator's interactive query permissions. Read the execution model of the feature in use.

An aggregate count may be less detailed than a raw log, yet still requires assessment against content and policy. Very small counts or overly specific groups can reveal information recipients do not need to know.

Not every metric or monitor is sensitive. Classify by specific data and job function, avoiding blocking all operational observability merely because one set of logs requires protection.

## 19. Create Marker Data to Test Permissions

Use synthetic records without real sensitive data. Example marker set:

| Marker | `team` | `env` | `access_scope` | Purpose |
| --- | --- | --- | --- | --- |
| M1 | commerce | dev | commerce-dev | Developer's permitted scope |
| M2 | commerce | prod | commerce-prod | Same team, different environment |
| M3 | payments | prod | payments-prod | Different team |
| M4 | security | prod | security-prod | Security team |
| M5 | missing | missing | missing | Unclassified data |
| M6 | commerce | dev | unknown value | Wrong or new boundary label |

Each marker should carry a test identifier easy to locate within a fixed window. Do not use real tokens, customer names, or personal information.

Before testing a narrow account, an authorized person must confirm markers actually arrived and fall within available data scope. If M3 was never ingested, the narrow account not seeing M3 does not prove the policy blocks correctly.

When testing missing or mislabeled data, record results under the chosen mechanism. Do not fill in "blocked" merely because that was desired.

## 20. Test Both Permitted and Denied Access

Test matrix for Commerce developer:

| Case | Illustrative Expectation |
| --- | --- |
| Search M1 | Readable |
| Search M2 | Returns no content |
| Search M3 | Returns no content |
| Search M4 | Returns no content |
| Remove `team` filter from query | Does not expand beyond policy |
| Open direct URL to M3 | Does not receive out-of-permission content |
| Search M5/M6 | Per decided unclassified data policy |
| Live Tail if feature granted | Scope matches active mechanism |
| API with test identity | Does not accidentally use broad credentials |
| Historical logs if in scope | Policy operates per historical design |

Expectations reflect example intent. Results must be verified in practice.

A log sheet:

```text
Test identity:
Total current roles/teams:
Active mechanism and policy:
Markers confirmed present:
Access surface:
Timestamp:
Expectation:
Result:
Evidence containing no sensitive content:
```

Do not take only a screenshot of role configuration. Configuration and effective results must be cross-checked.

If a surface does not exist in the learning environment, record "not tested" and scope the conclusion accordingly. Do not enable unnecessary extra features just to fill out a table.

## 21. Separately Test Accounts with Multiple Roles

Create or select test accounts via approved procedures, then test combinations real people will hold.

| Combination in Example | What Must Be Proven |
| --- | --- |
| CommerceDevReader only | Does not exceed Commerce dev |
| CommerceDevReader + role without read | Do not mistake the second role for a deny |
| CommerceDevReader + CommerceProdReader | Combined scope matches intent |
| Narrow role + broad read role | Identify remaining broad permissions |
| User belonging to two differently granted teams | Effective permissions match mechanism |
| Revoked temporary role | No unexpected remaining grant paths |

This is an administrative check for test accounts, not a request to probe other people's permissions.

In particular, when a narrow role tests correctly yet real users still see broadly, compare all memberships and credentials. There may be uninspected mappings or baseline roles.

If dev and prod access for the same team are needed, define the combined set properly. If the goal is reducing access upon role change, revoke old grant paths; adding a new narrow role does not achieve that.

## 22. Diagnose "Logs Not Visible" Without Arbitrarily Expanding Permissions

Datadog cites restriction queries and legacy permissions as reasons logs may not appear in Explorer or Live Tail. [Logs Troubleshooting](https://docs.datadoghq.com/logs/troubleshooting/).

A troubleshooting procedure:

1. Confirm correct organization/site.
2. Confirm time range and log source.
3. Confirm records were ingested using an authorized identity.
4. Inspect actual tags.
5. Check required feature/data read permissions.
6. Check all roles/teams and policies.
7. If multiple mechanisms exist, review the effect of each layer.
8. Fix the exact root cause and re-test.

Do not grant Admin just to check whether logs appear. That can hide the root cause and render the test permissions unrepresentative.

A valid conclusion might be:

> Log exists, but `access_scope` label does not match policy. Test account read permissions work correctly with current labels. Fix the classification path rather than opening all logs.

Or:

> Policy is correct, but the source has not sent data within the window. No evidence of permission error.

## 23. Incident Access Requires a Lifecycle

During a cross-team incident, someone may need extra logs to investigate a dependency. Temporary access must include:

- Incident or work justification.
- Dataset needing to be read.
- Granted identity.
- Accountable policy decision-maker.
- Required duration.
- Revocation method and post-revocation verification.
- Handling of created excerpts.

Example:

```text
Request:
Commerce on-call needs to view a set of Payments logs to investigate cross-service error.

Scope:
Logs related to identified service and environment.

Duration:
For the duration of the task; reviewed by an owner.

Closure:
Revoke temporary grant path, inspect remaining memberships,
and retain investigation records per policy.
```

This lesson does not assume Datadog automatically provides TTLs for every membership or restriction. If the organization uses grant/revocation automation, verify it actually enforces time conditions.

Do not grant permanent org-wide permissions merely because one cross-team investigation was needed. Nor should on-call responders be left without needed data lacking a policy-compliant grant path.

## 24. SSO and Mappings Must Reflect User Lifecycle

Datadog provides SAML group mapping to map IdP attributes to roles or Teams. Mappings depend on actual values sent by the IdP and affect permissions when users log in. [SAML Group Mapping](https://docs.datadoghq.com/account_management/saml/mapping/).

For organizations using this mechanism, document:

| Scenario | What Must Be Checked |
| --- | --- |
| New employee | Which IdP groups grant which roles/teams |
| Team transfer | Are old permissions properly revoked |
| On-call start/end | How temporary grant paths work |
| Leaving organization | How accounts and related credentials are handled |
| Contractor | Work scope and duration |
| Automation owner change | Are service accounts and maintainers still accurate |

Do not assume memberships update instantaneously across all sessions or credentials without checking actual environment behavior.

Before altering shared mappings, verify both administrative accounts and typical users have proper login/permission paths. A bad mapping change can remove needed access.

This lesson focuses on logs; you do not need to overhaul the entire identity configuration to complete a narrow log-reading pilot.

## 25. Migration Between Two Mechanisms Must Be Treated as a Permission Change

If an organization wants to migrate from restriction queries to Restricted Datasets or adjust legacy configurations:

1. Capture the current permission matrix within authorized scope.
2. Draft the target matrix.
3. Inventory roles/teams, data, and read paths.
4. Standardize required labels.
5. Run a pilot with synthetic data.
6. Test effective permissions while layers coexist.
7. Choose a verifiable transition plan.
8. Test affected accounts and automations.
9. Revoke legacy configuration per team decision.
10. Re-verify final state.

Do not delete the old policy first and hope the new policy is right. Nor leave two mechanisms coexisting indefinitely without an owner able to explain effective permissions.

If users lose access mid-migration, pinpoint the layer causing it and restore per plan. Do not remove all restrictions as a blanket fix.

Completion records should state the current primary mechanism and any remaining legacy permissions, rather than merely writing "RBAC updated."

## 26. Monitor Permission and Related Configuration Changes

Datadog Audit Trail provides data on user/API activity and resource changes, including cases like roles, pipelines, or index settings. Access requires corresponding permissions. [Datadog Audit Trail](https://docs.datadoghq.com/account_management/audit_trail/).

A team monitoring program may focus on:

- Granting or revoking log-related roles/teams.
- Changing restriction queries or datasets.
- Adding groups with broad permissions.
- Editing pipelines that attach boundary labels.
- Rotating credentials of data-reading automation.
- Changing archive/historical access.
- Creating new data export or sharing mechanisms.

This is a suggested monitoring requirements list. Confirm each event type is available and collected before committing to audit coverage.

An audit record should indicate who, did what, to which object, and when. There is no need to copy sensitive log contents into audit notes to prove a policy changed.

Periodically compare policies against the current needs matrix. A team that migrated a service or a retired script can leave residual permissions if only initial setup is reviewed.

## 27. Ensure Configuration Permissions Do Not Corrupt Data Boundaries

If someone can edit the pipeline attaching `access_scope`, they can change how logs are classified. Therefore, metadata management paths must be evaluated alongside read permissions.

An assignment model:

```text
Data owner:
Decides datasets and needs.

Observability maintainer:
Implements and operates labeling.

Access administrator:
Manages permission grant paths.

Users:
Read data per duty and report mislabeling.

Automation owner:
Maintains credentials, outputs, and task lifecycle.
```

Not every organization needs five distinct teams. One person may hold multiple responsibilities, but it must be clear which responsibility is being exercised.

If application teams emit labels themselves, deployment workflows must include appropriate checks to avoid label changes routing data into unintended scopes. Metadata quality here directly determines policy correctness.

When data carries multiple tags for the same key, test results under the actual mechanism. Do not assume there is always a "primary" value that the system will pick correctly.

## 28. Balance Investigation Capability and Data Scope

Reasonable restrictions must still give on-call responders enough context to work:

- Read logs of responsible services.
- Correlate to related traces or errors within permitted scope.
- Have a path to request dependency data when needed.
- Have appropriate aggregated views to see broad impact.
- Have a way to distinguish missing data due to permissions from missing data at source.

Do not solve this with either extreme: everyone reads everything, or everyone sees only a few fields insufficient for investigation.

Outputs can be separated by need. For example, a cross-service error summary dashboard does not need raw payloads; detailed investigators open sources per appropriate permissions.

Reducing unnecessary data before sending lowers the need for complex restrictions later. Datadog describes tools supporting stripping/obfuscating unnecessary data within its strategy for reducing data-related risks. [Reducing Data Related Risks](https://docs.datadoghq.com/data_security/).

Preserve valuable technical information such as service, error type, and appropriate tracing identifiers. The goal is data fit for the task.

## 29. Design and Verification Record Template

```text
Goal:
Who needs logs for what work?

Dataset:
Service/domain, environment, and classification level.

Primary mechanism:
Restriction queries or Restricted Datasets as decided.

Boundary metadata:
Key, values, assignment source, and behavior when missing/wrong.

Identities:
Roles/teams, representative users, and service accounts.

Action permissions:
Read, Live Tail, configuration, archives, or other actions in scope.

Effective permissions:
Broader roles/mappings and remaining legacy permissions.

Data paths:
Explorer, API, historical, assets holding copies, and automated outputs.

Verification:
Markers present; permitted and denied cases; multi-role accounts.

Lifecycle:
Owner, temporary permissions, revocation, and review cadence.

Limitations:
Untested surfaces, historical metadata, or unsupported capabilities.
```

This record helps future administrators understand why a policy exists and what evidence shows it works.

Do not record secret values, tokens, or full real test data in the record. Marker identifiers and results are sufficient for verification.

## 30. Practice Exercise in an Authorized Environment

### Step 1: Choose a Small Need

For example, Commerce developer reads development only. Write a matrix containing both the granted set and the set that must be denied.

### Step 2: Identify Existing Mechanisms

Check which restriction queries, Restricted Datasets, and legacy permissions the organization uses. Do not unilaterally add a second mechanism.

### Step 3: Prepare Markers

Use synthetic records for same team different env, different team, missing label, and unknown label. Confirm they exist via an authorized source.

### Step 4: Prepare Test Identities

Identities carrying exact roles/teams to test, without using an admin account as proxy. Record all relevant baseline permissions.

### Step 5: Apply Policy in Pilot Scope

Execute per assigned governance permissions and process. Record configuration and timestamp; do not expand to all users before pilot results are ready.

### Step 6: Test Reading

Test granted markers, denied markers, broad queries, and direct links. If APIs or historical data are in scope, test with corresponding identities.

### Step 7: Test Multiple Roles

Verify additive permission cases and broader grant paths. If results diverge from intent, fix the permission model rather than just editing saved queries.

### Step 8: Write Result Record

Record desired vs. actual matrix, untested portions, and owners. If temporary permissions were used, revoke them and verify final state.

The deliverable is one small policy with evidence of operation and a path for ongoing operation. There is no need to change the entire organization to demonstrate one use case.

## 31. Misconceptions to Correct

| Misconception | What to Distinguish |
| --- | --- |
| "Read-only means unable to see sensitive data" | Not editing differs from read scope |
| "Dashboard already filtered by team so logs are isolated" | View differs from data policy |
| "A narrow role reduces a broad role" | Check additive permissions and all memberships |
| "One role by team and one by env create an intersection" | With restriction-query roles, combined scope is a union |
| "New Restricted Dataset automatically protects all unlabeled logs" | Behavior outside dataset depends on mode |
| "One query works in every mechanism" | Capabilities and tag strategies differ by mechanism |
| "Separate index is itself a read boundary" | Effective permissions are needed, including legacy if present |
| "Seeing no logs means policy is right" | Must confirm logs exist and fall in the window |
| "API using a narrow query is enough" | Identity and credentials must be restricted |
| "Archives automatically inherit all storage permissions" | Check each path and enforcing system |
| "Changing source permissions revokes exported CSVs" | Copies have their own lifecycle |
| "Mask means no one can read it back" | Check processing type and unmask permissions |
| "Monitor creator account is restricted so evaluator is the same" | Check execution model of the feature |
| "Temporary permissions auto-expire" | Need real revocation mechanism and verification |
| "Adding more layers is always better" | Must understand effective permissions and have an operational owner |

Log access control achieves its purpose when people needing data can do their job, people without duty do not receive out-of-scope records, and the organization can explain that outcome through specific configuration and verification checks. Boundary tags, identities, action permissions, and sharing paths must be governed together to maintain this state.

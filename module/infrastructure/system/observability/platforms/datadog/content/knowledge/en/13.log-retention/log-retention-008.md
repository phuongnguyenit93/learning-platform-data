# Access permissions for archives, historical views, and restored data

Someone allowed to view current logs is not necessarily allowed to read the entire cloud archive. A system identity may read objects to restore data, yet it is not the account investigators log in with. A created historical view also requires its own access scope per product mechanisms.

Permission design must separate those layers. Simply sharing a link or granting read access to an entire bucket as a quick workaround can expose a broader data scope than the initial investigation needed.

This lesson explains permissions on archives, permissions to run restorations, and permissions to use restored data. The roles in this lesson are responsibility models, not a fixed list of permission names across every Datadog or cloud provider version.

## 1. Learning objectives

After this lesson, you can:

- Distinguish cloud archives, historical views, and saved views.
- Separate system identities from human users reading data.
- Describe permission layers for writing, reading, decrypting, restoring, and querying.
- Scope a restoration request by purpose and dataset.
- Verify permissions using appropriate lab roles and data.
- Understand why revoking access at one layer does not automatically delete all other copies.
- Record activity and retention duration of restored data.

You should know that an archive is a separate storage path from indexes and that reading it back depends on configuration and product capabilities. You do not need to create cloud accounts or alter real permissions to complete the exercises.

## 2. Three easily confused asset types

| Asset | Content or function | Permission question to answer |
| --- | --- | --- |
| Cloud archive | Objects holding data saved via the archive stream | Which identity can write, list, read, decrypt, or delete? |
| Historical view or restored set | Older data brought into searchability via supported mechanisms | Who can create, manage, and read that set? |
| Saved view | Saved search or presentation configuration | Who can open or edit the config, and do they have corresponding data permissions? |

A saved view does not create a data copy. A historical view does not make all archive objects public. An archive holding data does not guarantee any Datadog user can restore it.

When using the phrase “has view permission,” specify which asset and which action.

## 3. Map of identity layers

```mermaid
flowchart LR
    U[Investigation requester] --> D[Datadog permissions and scope]
    D --> J[Authorized restoration job]
    J --> S[System identity reading archive]
    S --> C[Cloud object storage and keys]
    C --> H[Restored dataset]
    R[Reader granted appropriate scope] --> H
```

This diagram is a responsibility model. Exact mechanisms depend on the cloud integration and products used by the organization.

### Readers do not necessarily need cloud credentials

If the system is designed for Datadog to read the archive using an integrated identity, investigators may only need permission to use the appropriate feature in Datadog.

Do not hand out cloud keys to everyone reading a historical view simply because the data originally lives in object storage.

### Cloud permissions can form a separate access path

Someone with direct read permission on archive objects can read data through cloud tools within that scope, even if their Datadog search permissions are narrower.

Therefore, checking only Datadog RBAC does not describe all permissions on stored data. Both layers must be managed.

## 4. Separate permissions by action

Capabilities to separate in design:

```text
View archive configuration metadata.
Create or modify archive configurations.
Write data to the destination.
Read and decrypt stored data.
Execute a restoration job.
Manage historical views or restored sets.
Query data in the restored set.
Share search configurations or authorized evidence.
Change lifecycle or delete objects.
```

Not everyone needs all of these capabilities. An incident responder may need to read restored data without modifying archive destinations or deleting objects.

Exact permission names and how archives, roles, or queries are bound must be checked against the actual product. Do not guess permission names simply by translating a phrase into an API key.

## 5. Illustrative responsibility matrix

| Logical role | Primary need | Scope to control |
| --- | --- | --- |
| Archive config manager | Manage destination, filter, and related config | Specific archive, not automatically all cloud data |
| Archive write identity | Write objects via integration path | Granted destination and prefix, plus strictly required supporting rights |
| Restoration read identity | Read, list, or decrypt per required mechanism | Appropriate archive and keys |
| Restoration operator | Initiate jobs for assigned purposes | Permitted sources, timeframes, filters, and usage |
| Historical view reader | Search data to investigate | Restored set plus applied data restrictions |
| Activity reviewer | Review evidence of changes or usage | Event types actually recorded by audit systems |
| Cloud lifecycle manager | Control retention duration or deletion | Cloud resources under responsibility |

These are design roles, not mandatory roles that must exist verbatim by name. An organization may combine some responsibilities, yet must still understand which permissions are granted.

## 6. Cloud permissions must cover the right resources and actions

Depending on provider, check layers such as identity, resource policies, path scopes, and key usage rights.

Key questions:

- Which identity is actually used by the restoration stream?
- Does it have list permission on the exact scope needed to find objects?
- Can it read the corresponding objects?
- Can it use keys for decryption?
- Do cross-account, region, or storage-state conditions interfere?
- Does it have overly broad permissions on other prefixes?

Do not use signing in with a broad personal account to prove the system identity can read.

### List and read do not have the same meaning

One permission may reveal resource names without allowing content reads, or allow reading an object scope via separate rules. Confirm the exact operations the integration requires.

Object names, prefixes, or metadata can also leak information about sources. Do not assume all archive metadata is safe to share widely.

### Encryption keys are another boundary

Object existence and correct object read permissions are insufficient if the identity lacks corresponding key permissions. Conversely, key permission does not automatically grant read access to every object.

Test with lab data through the exact usage path to be assured.

## 7. Datadog permissions must be checked per feature

A user may view logs in a current scope yet lack permission to use archives or create restored sets. An archive administrator should also not automatically be assumed to be a reader of every payload.

When designing, confirm:

```text
Who can select which archive?
Who can initiate jobs?
How can datasets or queries be restricted?
Who can view the created historical view?
Who can edit, close, or delete the corresponding asset?
How do existing data permissions apply to restored sets?
```

If using a restriction query or equivalent policy, verify it actually applies to historical datasets in your product. Do not test only on a regular index and assume all datasets share the same boundary.

### Voluntary filters are not access control

A view opened with `service:checkout-api` does not prevent someone with broad data permissions from editing the query to inspect other services.

If mandatory boundaries are required, use proper enforcement mechanisms. Do not call a saved query or a guideline in documentation an access barrier.

## 8. Scope a restoration request

A clear request might contain:

```text
Purpose: investigate checkout timeouts that occurred.
Archive source: confirmed scope.
Event time: absolute timestamps and timezone.
Service / env / event types to find.
People who need to read results.
Duration the restored set is needed.
Data conditions and usage limits.
```

Do not select a whole month or whole bucket if the question needs only a narrow range that the tool supports filtering.

However, a narrow query in a request does not narrow the executor's underlying permissions. Role design and job mechanics must enforce the level of control the organization requires.

### Archive data can be broader than the goal

A shared archive may store both checkout and identity systems. Someone tasked with investigating checkout does not automatically have a need to read all identity data.

If the current architecture cannot enforce a sufficiently narrow scope, review splitting archives, destinations, permissions, or usage workflows per supported capabilities. Do not solve it by granting the whole bucket and telling people to use only one filter.

## 9. Historical views need a data contract

When a restored set is created, document:

- Which archive did it come from?
- What are the time range and filter?
- Which sources might be inside the set?
- Which people or groups may read it?
- How long is it retained or available for search per configuration?
- When and by what mechanism is usage terminated?

Do not assume permissions or retention from the original index automatically copy verbatim onto every restored set. Verify actual behavior and applied constraints.

### Historical content differs from current schema

Data may carry older services, fields, or formats. Do not assume current pipelines automatically recover fields previously scrubbed before archiving.

Confirm which steps, if any, the restoration mechanism reprocesses and what final records look like. Use queries matching the actual data contract of that period.

## 10. Result read permissions and result management permissions

Someone needing to query records does not necessarily need to edit or delete the historical view. Someone managing jobs also does not automatically need to export all data externally.

Select permissions by action:

| Action | Control question |
| --- | --- |
| Open restored set | Is it the assigned set? |
| Edit query | Can they see beyond the mandatory scope? |
| View full record | Which sensitive fields appear in the payload? |
| Export or copy | Is there an authorized purpose and storage location? |
| Share link | Does the recipient have permissions for the exact scope? |
| Manage dataset | Can changes disrupt others' work? |

A Datadog link does not automatically grant permissions. Conversely, a cloud path with temporary access tokens, if generated via that mechanism, can carry access capability and must be managed as credential-bearing information.

Do not place unnecessary tokens or signed links in shared notes.

## 11. Restored data retention is a separate decision

An archive may retain data longer than a historical view is kept searchable. Closing a view also does not delete archive objects by default.

Specify how long results are needed by purpose. Do not extend automatically simply because an investigator left a tab open.

Retention options or availability periods depend on the product and configuration. Do not treat a default number remembered from old documentation as current policy.

### Revoking at one layer does not delete everywhere

| Change | What must not be assumed |
| --- | --- |
| Revoke cloud archive read permission | All restored data also loses permissions or is deleted |
| Revoke Datadog read permission | Cloud objects are automatically deleted |
| Close or delete a view | All archives and exports have vanished |
| Disable archive key | Already restored copies automatically become unqueryable |
| Delete objects at one destination | Every index, historical dataset, or other copy sync-deletes |

Verify the applied scope and lifecycle of each copy. Do not treat a permission change as a claim that all data was deleted.

## 12. Illustrative scenario: investigating old checkout logs

An on-call engineer needs to inspect checkout timeouts during 09:00–09:15 UTC on a specific date. The production archive also holds identity-system logs.

A design must clarify:

1. Who is authorized to run restoration from that archive?
2. Which query and time range bound the created data?
3. Which mechanism restricts readers to the permitted checkout set?
4. Can the system identity read and decrypt the right objects?
5. Do result recipients need direct cloud permissions?
6. What are the usage duration and close-out method for the restored set?
7. Are activity and usage recorded?

If the responder only needs to read results, do not grant full archive management permissions just to make opening a link convenient.

If the current product or data structure cannot guarantee the required checkout boundary, resolve that design gap before treating sharing a saved query as sufficient control.

## 13. Verify with lab data and roles

Use test accounts or roles provisioned for this purpose alongside synthetic data. Do not test bypassing permissions on real payloads belonging to other teams.

A test set might use two lab sources:

```text
checkout-lab: permitted for the checkout reader role.
identity-lab: used to test boundaries per the lab plan.
```

### Cases to include

| Test | Expected by design |
| --- | --- |
| Write identity archives to granted prefix | Writes successfully within scope |
| Restore identity reads and decrypts sample object | Succeeds with required permissions |
| Operator creates appropriately scoped set | Satisfies functional policy |
| Checkout reader opens assigned data | Reads target records properly |
| Lab role without identity scope tests checked path | Restricted by designed mechanism |
| Read-only user tries modifying management config | Lacks capabilities outside role as expected |
| Link opened by appropriate recipient | Does not alter established permission boundaries |

Each expectation must be checked against actual permissions. Do not use an admin account for every test and conclude boundaries are right.

### Test editable queries

If a saved view has a checkout filter, test authorized lab behavior when the query changes. The goal is confirming the mandatory boundary sits in data permissions, not only in a default filter.

Document items that cannot be enforced by current mechanisms rather than treating them as passed.

## 14. Audit and activity evidence

Activities that may need logging depending on the system:

- Creating, modifying, or deleting archive configurations.
- Changing cloud policies, keys, or lifecycles.
- Initiating restoration jobs and their scope.
- Granting or revoking result read permissions.
- Exporting data or actions supported by audit mechanisms.
- Closing restored sets per workflow.

Do not assume every read or every query is fully audited out of the box. Confirm which events the system actually logs, where they are stored, and how long they remain searchable.

Evidence should help answer who did what, when, on which scope, and with what outcome. Do not record secrets or unnecessary payload copies in audit notes.

## 15. Cost is part of job execution permissions

Someone who only reads a historical view may not need the ability to launch large-scope scans or restorations. Those actions can generate separate cloud and Datadog usage.

Design permissions alongside assigned work scope:

```text
Which archive source is used?
Maximum time range and data volume per policy?
Who is accountable for usage?
What limits or monitoring mechanisms are supported?
```

Do not treat permission to trigger archive-wide jobs as a default prerequisite for reading a small result.

Pricing and billing depend on product, provider, and configuration. Use actual usage data and current terms when planning; this lesson does not supply a billing formula.

## 16. Access troubleshooting table

| Symptom | Layer to inspect |
| --- | --- |
| Feature or archive not visible | Organization, site, product capabilities, and feature permissions |
| Archive selectable but job fails to read | System identity, object scope, storage state, and keys |
| Cloud read works with personal account, job fails | Two paths use different identities or mechanisms |
| Restored set created but recipient cannot see it | Data permissions, view scope, organization, and state |
| Recipient sees more data than expected | Mandatory boundaries, broad permissions, or mistaking filters for access control |
| Link opens but query is empty | Time range, historical fields, data scope, and permissions |
| Cloud key revoked but restored data remains | Copies have independent lifecycles and permissions |
| Expected audit evidence missing | Event logging capability, config, and audit retention |

Identify the layer before granting additional permissions. A decryption error is not fixed by view-editing rights; a query using a new service name is not fixed by full-bucket read access.

## 17. Change management and closing investigations

When changing roles, integrations, or keys, re-test critical paths on a small scope. A configuration that once worked is not guaranteed to remain valid after identity changes.

Upon closing:

- Confirm users no longer retain temporary workflow permissions.
- Close or manage availability duration of the restored set per plan.
- Record results along with evidence to retain.
- Handle exports per data policy.
- Retain or delete archives per confirmed lifecycle, not simply upon closing an incident.

Do not delete a shared bucket or archive to clean up a lab historical view. Touch only assigned resources with a clear understanding of impact.

## 18. Permission and scope record template

```text
Investigation purpose:
Archive source and cloud destination:
Event time / timezone:
Service / env / query needed:

Archive manager:
Write identity:
Read and decrypt identity:
Authorized restoration operator:
Authorized result readers:
Scope enforcement mechanism:
Permissions unnecessary to grant:

Historical view or restored set:
Usage duration and close-out:
Downstream or exports if any:
Supported audit evidence:

Authorized test results:
Lab boundary test results:
Unenforced limits:
Re-verification schedule:
```

The template must not contain credentials or tokens. Use role names and references so authorized personnel can locate configurations.

## 19. Thinking exercise

A team shares a saved view with a checkout filter on data restored from a shared archive. Recipients have broad read permissions and can edit queries. For convenience, they are also sent cloud keys reading the entire bucket. When the incident closes, the creator deletes the saved view and believes all permissions and data have been revoked.

Point out:

1. Which asset types and permissions are being conflated?
2. Why does a saved-view filter not enforce mandatory data limits?
3. Do readers need cloud keys in an integrated-identity model?
4. Deleting the saved view fails to prove which data or permissions ended?
5. How should restoration execution scope and read scope be separated?
6. Which lab role tests confirm boundaries?
7. How must activity and result lifecycles be documented?
8. If architecture cannot enforce narrowly enough, what must be stated clearly instead of assuming sharing was safe as intended?

An answer is satisfactory when it distinguishes cloud identity, Datadog permissions, view configurations, and already restored data.

## 20. Self-check

1. How do archives, historical views, and saved views differ in data and function?
2. Why do result readers not necessarily need cloud credentials?
3. What separate access path can direct cloud read permissions create?
4. How does a query filter differ from a mandatory authorization boundary?
5. Why does archive write permission not prove read, decryption, and restoration capabilities?
6. Why must retention and permissions of restored sets be verified separately?
7. How does revoking one permission layer fail to delete or revoke all other copies?
8. What must audit capabilities be checked for rather than assumed?
9. What evidence confirms the right people read the right historical data scope?

Answer in terms of identities, actions, resources, and usage duration. Archive permissions carry operational value when they support necessary investigations while keeping data boundaries clear across both storage and restoration.
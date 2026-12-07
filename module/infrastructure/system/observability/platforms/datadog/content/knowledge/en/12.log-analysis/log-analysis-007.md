# Creating Saved Views and Sharing Query Context

A teammate sends a logs link and says "check the errors here." When opened, the recipient might be in a different organization, using a different timezone, or looking at a relative window that has already drifted to a new time. The query stays the same, yet the investigative question is no longer faithfully reproduced.

Saved views let you reuse a log view configuration, while sharing context helps others understand what the data represents. You must identify which components are actually persisted, which still rely on UI state, and what access limits apply to recipients.

This lesson walks through preparing, creating, verifying, and maintaining a saved view in Datadog Logs. Action names and saved states can differ across locations or UI versions; verify by reopening rather than assuming every option was persisted.

## 1. Learning objectives

After this lesson, you can:

- Distinguish a dynamic saved view from point-in-time evidence.
- Prepare a query and data scope before saving.
- Choose a name, purpose, and layout so others understand quickly.
- Verify which components are actually restored when reopening a view.
- Share full organization, time range, timezone, query, and limitations.
- Handle permission differences or missing data on the recipient's side.
- Maintain views when services, fields, or data policies change.

You should know how to filter logs by `service`, `env`, `status`, and time range. This lesson does not require sending notifications to others or changing real access permissions.

## 2. Saved views save how to view data, not a frozen data snapshot

A saved view typically stores a set of search or display settings per the tool's capabilities. When reopened, it queries the dataset accessible to the viewer at that moment.

Components that may be involved include:

- Query and filters.
- Layout, columns, or grouping.
- Feature-specific data scope selections.
- Time range if that state is supported for saving in the given workflow.

Do not assume all items above are preserved everywhere. After creating, reopen to confirm.

### A view can return different results the next day

- A relative range shifted with current time.
- New logs arrived.
- Old data expired past retention.
- Pipelines or tags changed.
- The viewer's permissions or accessible indexes differ.
- The view itself was updated.

A saved view is a reusable starting point. To preserve incident evidence, also record absolute time, query, reference records, and data-policy limitations.

## 3. Choose the purpose before saving

| Purpose | Typically useful time scope | What to emphasize |
| --- | --- | --- |
| Monitoring recent errors | Suitable relative range | Data always shifts upon opening |
| Investigating an incident | Absolute range | Date, timezone, and data scope |
| Handing off an investigation | Range plus query used | Observed facts and next steps |
| Checking pipeline quality | Range covering probe or rollout | Source, fields, and data limits |

A "recent errors" saved view does not replace notes for last week's incident. An incident view with fixed time should also not be mistaken by others for current status.

State the purpose clearly in the name or description to avoid mixing the two uses.

## 4. Prepare the right query before creating the view

Example question:

```text
View error or critical logs of checkout-api in production.
```

Illustrative query:

```text
service:checkout-api env:production (status:error OR status:critical)
```

Before saving, verify:

- Do `service` and `env` match post-processed record values?
- Is `env` a tag or does it require accessing another custom attribute?
- Is `status` normalized properly?
- Are `OR` branches parenthesized as intended?
- Do index scope and permissions fit the need?
- Is there a representative record confirming the query?

Do not treat saving a view as a way to fix an unverified query. A configuration reused many times multiplies initial mistakes.

### Keep queries explainable

If a query contains many exclusions, write a one-sentence summary of what set it keeps. If that sentence is hard to write, review the scope or split purposes before saving.

## 5. Prepare time range and timezone

For the illustrative incident:

```text
Date:         2026-11-29.
Vietnam time: 16:00–16:15, UTC+07:00.
UTC window:   09:00–09:15.
```

When the tool saves an absolute range in that workflow, verify the reopened view restores exact bounds. If time is not persisted in the view, record it in the description or shared context and instruct the recipient to apply that exact range.

### Relative ranges should be labeled clearly

An operational view might use "last 15 minutes". Someone opening it later will see different data. State that explicitly so they do not treat current results as evidence from a prior investigation.

### Event timestamps and late data

Late-arriving logs or remapped timestamps can change historical results on re-query. Do not treat two different view openings as a contradiction before checking data freshness and timestamps.

When sharing, note both when you observed it and the data window. A screenshot without a timezone is hard to reconcile.

## 6. Choose display settings that support action

For a view reading checkout errors, columns might include:

| Column or field | Purpose |
| --- | --- |
| Timestamp | Track event sequence |
| `service` and `status` | Confirm scope and severity |
| `message` | Read primary content |
| `version` | Correlate rollouts if field exists |
| Request ID or trace context | Investigate a single execution |
| Error type | Group related symptoms |
| Numeric duration in confirmed unit | Cross-check slowness and timeouts |

Add only fields valuable for the goal. A table full of columns does not automatically provide rich context if key fields are unnormalized.

### Columns do not make data exist

Selecting a column does not populate a field on records lacking it. Hiding a column does not delete the field from data. When confirming content, open the full record.

If the view uses aggregations, state clearly whether it displays record count, unique value count, or numeric statistics. Do not call log count "request count" without an appropriate data contract.

## 7. Give identifiable names and descriptions

Example operational view:

```text
Production | checkout-api | recent errors
```

Example investigation-window view:

```text
2026-11-29 | checkout-api | payment timeout investigation
```

Names should indicate at least service, environment, or distinguishing purpose. Avoid names like "test", "new view", or "errors" for long-lived shared views.

A short description might contain:

```text
Purpose: isolate production checkout error/critical logs.
Default time or incident range: state clearly.
Data source: verified scope.
Limitations: not service-wide failed request rate.
Owner: team or role maintaining the view.
```

Do not include API keys, tokens, or user data in names and descriptions. Queries can also contain sensitive details if you paste unnecessary IDs or payload snippets.

## 8. Workflow for creating a saved view

Execute inside the right organization and site:

1. Select the log scope to search.
2. Apply the verified query.
3. Select time range and timezone suited to the purpose.
4. Choose layout and necessary columns.
5. Use the save-view feature in your current workspace.
6. Set name and description per convention.
7. Set view visibility or management permissions per supported capabilities and org policy.
8. Reopen the view to confirm state restoration.

Button labels and private vs. shared save options vary by product, permissions, and configuration. Confirm actual scope before introducing a view as a shared team asset.

Creating a saved view does not start log collection, create monitors, or grant extra data permissions. Those require separate configuration if part of the task.

## 9. Reopen to verify instead of trusting the save banner

Use a fresh open to check:

| Component | What to confirm |
| --- | --- |
| Organization and site | Matches account context |
| Query | No lost conditions or broken parentheses |
| Time range | Preserved accurately or documented as relying on other state |
| Data scope | Indexes or selections match needs |
| Display layout | Columns, grouping, and sorting match what saving supports |
| Representative record | Re-findable with same window and permissions |
| Description | Clearly explains purpose and limitations |

If one item is not saved by the view, do not consider creation a total failure. Identify a supplementary sharing mechanism and note clearly what recipients must select.

Do not assume an already-open tab reflects saved state just because you clicked save. It may still hold local selections outside the persisted config.

## 10. Sharing links requires sharing context

Obtain links from the UI's share feature or provided mechanism. Do not hand-craft URLs by concatenating arbitrary query strings and assuming characters, timezones, and states are properly encoded.

A brief incident handoff context might look like:

```text
Purpose: investigate production checkout timeouts.
Organization / site: record verified values.

UTC range: 2026-11-29 09:00–09:15.
Corresponding Vietnam time: 16:00–16:15, UTC+07:00.

Query:
service:checkout-api env:production (status:error OR status:critical)

Observed:
Timeout records exist in this scope; check payment dependency.

Limitations:
This is the queryable log set under current permissions and data policies,
not total failed requests or a root-cause conclusion.

Next step:
Open representative records and inspect trace or request context if available.
```

Attach the link alongside this context using an authorized tool or channel. This lesson does not require sending real notifications.

### A calibrated conclusion

State what the data supports. "Checkout timeout logs appear in window X" is more concrete than an unverified claim that "payment is the root cause."

Recipients need to know what was already checked and which questions remain open so they do not repeat every step or treat a hypothesis as confirmed fact.

## 11. Links do not grant data permissions

Recipients may need:

- Access to the right organization.
- Permission to use relevant log features.
- Permission to read target indexes or data.
- Permission to open or manage views under the supported model.

View edit rights and data read rights are separate questions. Do not broaden data permissions just to stop a link from showing an error before assessing actual need.

### When a recipient sees different results

Check in order:

1. Organization and site.
2. Time range and timezone.
3. Query and restored states.
4. Selected data scope.
5. Permissions and retention policies.
6. Late-arriving data or view edits.

Do not conclude the pipeline dropped logs solely because two accounts see different result counts.

If troubleshooting from the recipient's side, have the recipient verify directly or use an appropriately provisioned test account. Do not use someone else's session outside authorized boundaries.

## 12. Saved views vs. point-in-time evidence

| Asset | What does it preserve? | Known limitations |
| --- | --- | --- |
| Saved view | Search or display method per save capabilities | Data and config can change |
| Query link | Encoded or referenced way to open a state | Must verify state and permissions on open |
| Absolute query notes | Question, time, query, and conclusions | Does not retain full logs itself |
| Procedurally archived evidence | Authorized reference records, images, or exports | Has its own data and scope requirements |

If saving evidence, follow authorized policies and extract only necessary data. Do not export entire payloads or secrets just to "not lose anything."

A screenshot shows visual shape but may omit the query and fields needed to reproduce. A dynamic link opens live data but does not guarantee records stay retained forever.

Combine assets suited to the purpose and document limits instead of calling every artifact a complete snapshot.

## 13. Retention and indexing affect saved views

A view may still open even after incident records have aged out of index retention. A valid query does not bring expired data back.

If an archive or historical retrieval mechanism exists, verify it is configured, covers the right scope, and the user has permission to follow the workflow. Do not assume a saved view automatically copies data to an archive.

Index exclusions or permission scopes can also restrict a view to a subset. Describe that limitation in shared context whenever it affects conclusions.

Saving a query does not change ingest policies, index configs, or collection costs. Data policy decisions must be evaluated separately.

## 14. Maintaining views when schemas or services change

Changes to watch for:

| Change | How the view can be affected |
| --- | --- |
| Service renamed | Old query no longer catches new data |
| `env` label changed | Result set splits or turns empty |
| Field renamed or retyped | Columns, ranges, or aggregations break |
| Status remapping changed | Severity set shifts |
| Index or retention changed | Search scope shifts |
| Log format changed | Fields may go missing or parser fallback increases |

For operational views, update to match the new contract and verify current data. For historical incident contexts, preserve the query and timestamps actually used instead of silently rewriting them into a new view.

If a view has multiple users, designate an owner and document changes clearly. Avoid near-duplicate copies with similar names and differing queries without clear purpose.

### Shared views are configurations with dependents

Someone editing a filter for private debugging can alter the shared purpose if edits update the view directly. Distinguish temporary exploration, saving a new view, and updating the shared view per tool capabilities.

Do not assume old links point to an immutable version of a view. For exact reproducibility, record the query and time range in accompanying context.

## 15. Two views with identical queries but different purposes

| Property | Operational view | Incident investigation view |
| --- | --- | --- |
| Base query | Production checkout error/critical | May share the exact same base query |
| Time | Near-present rolling range | Recorded absolute bounds |
| Purpose | Observe latest status | Reproduce an investigation |
| Description | Data cadence and check steps | Observations, hypotheses, and limits |
| Maintenance check | Follow current schema | Keep historical context clear |

Sharing the same query does not make two assets equivalent. Accompanying name, time, and conclusions dictate how openers should use the results.

## 16. Workflow for handing off an investigation

A handoff can follow this structure:

1. State the impact or question under investigation.
2. Provide the view or link verified by reopening.
3. Record absolute time and timezone if incident-related.
4. State the query, data scope, and required permissions at an appropriate level.
5. Pick a few representative records or authorized reference IDs.
6. Separate observations from hypotheses.
7. State next verification steps and remaining coverage gaps.

You do not need to list every click made. Focus on what the recipient needs to reproduce and continue the work.

Example of a key limitation: "have not confirmed all replicas emit logs." The recipient can prioritize verifying coverage rather than treating an empty query as zero errors.

## 17. Checklist before sharing a view

- Purpose and name are clear.
- Query was tested against representative records.
- Organization, site, and dataset are correct.
- Time range and timezone are confirmed or manual re-selection is noted.
- Reopening the view restores expected states.
- Severities, numeric fields, and columns do not mislead.
- Link contains no secrets or unnecessary data.
- Recipients have a way to confirm their permissions and scope.
- Conclusions do not outrun the evidence.
- An owner and review trigger exist for configuration changes.

These items serve shared asset quality; they do not invent a new approval workflow for reading or saving configs within assigned scope.

## 18. Thought exercise

A view named "Errors" uses the last 15 minutes and searches only for the word `ERROR`. It is sent two hours after an incident. A recipient in another organization opens the link, sees few results, and concludes the system recovered. The next week, someone edits the view to `staging` for testing while keeping the old name.

Propose:

1. Clearer names and purposes for the operational vs. incident views.
2. How the base query should filter `service`, `env`, and `status`.
3. Which timestamps must be recorded to reproduce the incident.
4. Which persisted states to verify upon reopening the view.
5. Which context and permissions the recipient must verify.
6. Why few results do not prove recovery.
7. How to update or save a personal copy without silently changing shared intent.
8. What information must accompany the link to hand off continued investigation.

Your response meets expectations when it distinguishes dynamic views from historical evidence, keeps query and time clear, and never treats a URL as access permission.

## 19. Self-check

1. What does a saved view persist, and what does it not freeze?
2. Why should you reopen a view after saving?
3. How do operational views and incident views differ in context?
4. When sharing, why are query and link alone insufficient without extra context?
5. How does view edit permission differ from log read permission?
6. How can retention or late-arriving data make two openings of the same view differ?
7. Does a hidden column mean the field was deleted?
8. When a service or field changes, which dependencies should you check?
9. How do you hand off a hypothesis without presenting it as a confirmed root cause?

Answer with purpose, query, time, and the scope visible to the recipient. A saved view is useful when others can not only open it, but also know precisely which question it answers and what limits apply.
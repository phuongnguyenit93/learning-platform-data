# Controlling Sharing of Dashboards, Notebooks, and Screenshots

A graph can reveal service names, tenants, hostnames, or business metrics. A notebook can hold queries, investigative notes, and excerpted logs. A screenshot can carry that information outside where initial access permissions were controlled.

Therefore, sharing observability data must be treated as creating an access path or a copy with its own recipients and lifecycle. Choosing the right mechanism gives recipients enough information to make decisions without expanding content beyond the need.

This lesson uses Datadog dashboards, notebooks, and image/PDF exports. The running scenario is the checkout team coordinating with a partner on API latency. All names, figures, and sample content are learning data.

## 1. Start from the Question the Recipient Needs to Answer

Before clicking Share, write clearly:

```text
Recipient:
Partner engineering team investigating the relevant API.

Question:
During the specified window, did the API show increased errors or latency?
Which request group aligns with the investigation?

Information needed:
Time range, normalized endpoint, request count, error rate,
latency, and a short scope description.

Information not needed:
Raw payloads, customer identifiers, credentials,
internal system names not serving the question.
```

This reflects the example's need, not a universal policy for all partners.

An internal recipient might need live graphs to keep investigating. An external recipient might need only aggregated results for one window. The two tasks do not necessarily require the same kind of link.

Do not share an entire operational dashboard just because the needed graph sits inside it. You can prepare separate content sufficient to answer the question.

## 2. Distinguish Four Things Often Called a "Link"

| Form | What Recipients Can Receive | What Must Be Checked |
| --- | --- | --- |
| Internal Datadog URL | Asset or query within login context | Opener's asset and data permissions |
| Shared Dashboard | A view path outside normal internal experience | Share type, audience, and permission semantics |
| Widget Share URL/embed | Image or embedded content per mechanism | Public/private mode and scope |
| Sent file or image | Copy of content at creation time | Recipients, storage location, and revocation capability |

Datadog provides feature groups for Shared Dashboards, graph embeds, Widget Share URLs, and scheduled reports. They operate under different mechanisms. [Dashboard Sharing](https://docs.datadoghq.com/dashboards/sharing/).

Do not infer one form's permissions from another. A URL carrying a dashboard's name could be an internal URL or a share URL; the two cases must be clearly identified.

A thumbnail image in chat is also displayed content. Do not inspect only the source page while overlooking previews.

## 3. Asset Edit Permissions Differ from Data Read Permissions

A dashboard can have many viewers yet only one group allowed to edit. Restricting editors does not automatically restrict the dataset viewers can read.

Datadog supports configuring permissions on dashboards and using template variables to select views by tags/facets. [Dashboard Configuration](https://docs.datadoghq.com/dashboards/configure/).

Distinguish:

```text
Asset control:
Who can open/edit this asset under product capabilities?

Data control:
Which data is returned for the identity or execution mechanism?

Content control:
Which text, images, and excerpts already reside inside the asset?
```

With Data Access Control, internal users with different data permissions can view the same dashboard/notebook yet receive different query results. [Data Access Control — Dashboards and Notebooks](https://docs.datadoghq.com/account_management/rbac/data_access/#dashboards-and-notebooks).

That does not make static content automatically filtered per viewer. When pasting a log snippet or writing a note containing sensitive data into text, that content must be governed at the asset itself.

Do not treat a template variable with a narrow default value as a read-permission guarantee. It is a display choice; policies and sharing mechanisms must be evaluated separately.

## 4. Shared Dashboards Have Distinct Permission Semantics

Datadog Shared Dashboards support public and invite-only modes; invite-only can restrict by email/domain and configure access expiration. [Shared Dashboards](https://docs.datadoghq.com/dashboards/sharing/shared_dashboards/).

Viewers see telemetry displayed under the creator's permissions who shared the dashboard. [Data Access Control — Shared Dashboards](https://docs.datadoghq.com/account_management/rbac/data_access/#dashboards-and-notebooks).

Key point to retain:

> Recipients of a Shared Dashboard should not be assumed to receive the exact restricted dataset they would see when opening an internal URL with their own account.

If the creator holds broad permissions, a shared dashboard can display more data than the recipient normally sees in the organization.

Therefore, before creating a share:

1. Identify the exact dashboard and purpose.
2. Read every widget and static text block.
3. Check queries, groups, variables, and time range.
4. Remove out-of-need content by designing the shared version.
5. Choose a share type matching policy.
6. Verify results in an authorized recipient test context.
7. Record the owner and how sharing ends.

You do not need to grant recipients permission to read all logs just so they can see an aggregated result. Choose a sharing path aligned with approved content.

## 5. Public Links and Invite-Only Serve Different Scopes

| Sharing Method | Decision Needed |
| --- | --- |
| Public | Is content appropriate for anyone with the link? |
| Invite-only by email | Is the specific recipient list accurate? |
| By domain | Does everyone in that domain share the same need? |
| Internal with login | Who are the users and what are their real data permissions? |
| Static copy | Do recipients need live-updating data? |

A domain can include employees, contractors, shared accounts, and many teams. Do not treat selecting a domain as equivalent to selecting a few people in an investigation.

A hard-to-guess link is not a recipient list. If the mechanism is public, assess it against true public reach.

If only a few readers need access during an incident, choose that scope under existing mechanisms and permissions. Do not switch to public merely because someone hit a login issue without diagnosing the root cause.

This lesson guides technical decisions. Sending real invitations or exporting real data must fall within organizationally authorized work.

## 6. Prepare a Dedicated Dashboard for Content Needing Sharing

Example existing internal dashboard:

```text
1. Request rate by endpoint.
2. Error rate by region.
3. p95 latency.
4. Log stream with customer IDs.
5. Top tenants by revenue.
6. Hostnames and cluster names.
7. Notes containing links to internal configs.
```

The partner in the example needs only the first three signal groups with an appropriate scope.

Design a coordination-specific version:

| Content | Illustrative Decision |
| --- | --- |
| Request count | Keep to understand the denominator |
| Error rate | Keep error definition and window |
| p95 | Keep units and scope |
| Endpoint | Use normalized routes |
| Region | Use granularity needed for investigation |
| Raw log stream | Omit from this version |
| Tenant/customer list | Outside the need |
| Notes | Rewrite into necessary technical details |

This is deliberately prepared content, not merely hiding a widget on screen before taking a screenshot.

When cloning from a dashboard, re-check queries and text because clones can carry unnecessary content along. Do not assume cloning strips information.

## 7. Check Variables and View-Expansion Capabilities

A dashboard that looks right initially might allow viewers to change:

- Service.
- Environment.
- Region.
- Endpoint.
- Time range.
- Data groups or filter values.

Therefore, evaluate the entire set of views the sharing mechanism permits, not only default values.

A check sheet:

```text
Variable:
Currently displayed value:
Values recipients can select:
Which widgets use the variable:
Which widgets have independent queries:
Broadest scope displayable:
Test result:
```

If a widget does not use the shared variable, it can still show a broader scope than neighboring widgets. Read every widget's query.

Do not assume a header filter on the dashboard applies to every component. Nor treat a UI input as an independent data policy.

When current mechanisms cannot restrict views to match needs, use another asset with an appropriate fixed scope. Do not expand permissions just to keep the original dashboard unchanged.

## 8. Check Information Outside Chart Values

Data can appear in:

| Location | Example |
| --- | --- |
| Title | Customer name or internal service |
| Legend | Tenant, hostname, endpoint with identifiers |
| Tooltip | Granular values or low-sample groups |
| Table | Data rows with IDs or log content |
| Query label | System name or business pattern |
| Markdown/text | Hypotheses, accidentally pasted credentials, internal links |
| Custom link | URLs with tokens or sensitive parameters |
| Variable values | Lists of resource names |
| Images | Console, browser tabs, old screenshots |

Hiding a column does not always remove that data from what can be opened through other interactions. Inspect rendered state and supported interactive paths.

Do not search only for words like "password" or "token." A customer list, group revenue, or infrastructure topology can be out-of-need content even without secrets.

Ask the pragmatic question: what does the recipient need this value for to solve the problem?

## 9. Identify Widget Share URLs and Previews

Widget Share URLs generate widget images for external use outside Datadog. Available modes include:

| Mode | Key Behavior |
| --- | --- |
| Public | Anyone with the URL can view the image; apps may render public previews |
| Private | Requires authentication in the same organization; private unfurling supported under Slack conditions |
| Disabled | Cannot create/read share URLs via this mechanism while disabled |

This feature differs from internal Clipboards and the Snapshots API. [Widget Share URLs](https://docs.datadoghq.com/dashboards/sharing/widget_public_urls/).

Therefore, before pasting a widget into chat, know which mode your organization uses and whether the target app generates previews.

A source link may require login while the preview image follows image-sharing mode. Do not infer "the source page is locked" means "the thumbnail cannot be viewed."

When working with real data, do not paste into a broad channel just to test previews. Choose aggregated content and an authorized test destination.

## 10. Graph Embeds Are a Separate Sharing Path

Datadog lets you generate embed codes from graphs and manage shared graphs in Public Sharing settings, with a Revoke action per graph. [Share Graphs](https://docs.datadoghq.com/dashboards/sharing/graphs/).

An embed placed inside an internal wiki is not automatically protected by the wiki's access model if the content is served through a separate share URL. Inspect actual mechanisms of both the host page and embedded content.

An embed record should contain:

```text
Graph:
Content and scope:
Page or system hosting embed:
Who can view the page:
Embed access mechanism:
Owner:
Review timestamp:
How to revoke:
```

Do not write share URLs or embed keys in public places for convenience if doing so opens unintended read access.

Turning off a wiki page does not necessarily revoke an embed URL that was already copied. Ending sharing must act on the exact path created.

## 11. Notebooks Must Be Read as Documents, Not Just Graphs

A notebook can contain:

- Live graphs.
- Explanatory text.
- Saved or excerpted logs.
- Queries and code blocks.
- Screenshots.
- Hypotheses on root causes.
- Links to tickets, repositories, or configurations.

Each element behaves differently. Query results may follow reader restrictions; pasted text blocks do not automatically adapt to source policies.

In Datadog, notebooks have Share options such as Private to me and Custom to adjust permissions within supported capabilities. Setting Organization access to Viewer only removes edit access from everyone else; it should not be read as "only this team can view." [Notebooks — Permissions](https://docs.datadoghq.com/notebooks/#permissions).

When picking a mechanism, read the exact operation being changed: view, edit, or privacy mode. If the UI only restricts editors, do not promise data owners that viewers were restricted accordingly.

Placing a notebook inside a team-named folder also does not substitute for checking the notebook's actual permissions.

## 12. Prepare Notebooks for Properly Scoped Handover

One way to structure content:

| Section | Content |
| --- | --- |
| Summary | What happened, scope, and confirmation level |
| Aggregate evidence | Graphs with clear time range and definitions |
| Findings | Observations separated from hypotheses |
| Restricted details | Only in appropriate places if truly needed |
| Source links | Right permissions and free of credentials |
| Limitations | Missing or unverified data |
| Owner | Who maintains and decides updates |

If an internal version has raw logs for debugging, a partner-facing version may need only error-category descriptions and matching charts. Split content by task rather than merely renaming the title "external."

When writing conclusions, calibrate certainty. An unverified "suspected partner caused error" can be misread as a final verdict if sent outside the investigation context.

Adding scope, time windows, and unknowns helps recipients understand data without accessing entire sensitive sources.

## 13. PDFs, Screenshots, and Snapshots Are Copies with Independent Lifecycles

Datadog lets you download notebooks as PDFs via the UI. Notebooks also support fixed-time-range graph snapshots to preserve visuals after data passes retention per product mechanisms. [Notebook Download and Snapshots](https://docs.datadoghq.com/notebooks/).

Distinguish:

| Form | Characteristic to Manage |
| --- | --- |
| Live graph | Data can change with time and queries |
| Snapshot | Image of a specific view |
| PDF | Content exported into a file |
| Screenshot | Pixels captured by the creator |
| Link | Path to reopen content under its own mechanism |

Changing permissions on the source asset does not automatically revoke a downloaded file or sent image. Recipients may retain copies on devices, in chat, or in document stores.

Therefore, decide content and recipients before exporting. Do not rely on "we'll delete the dashboard later" as the sole plan for a screenshot containing out-of-scope data.

## 14. Take Screenshots with Enough Context to Be Useful

Screenshots lock in an observation, yet can simultaneously leak unneeded content and lack context to interpret accurately.

Before capturing:

1. Select the exact graph or region needed.
2. Set a clear time range, preferring fixed ranges when describing a past event.
3. Keep units, needed legends, and group definitions.
4. Check query scope and displayed values.
5. Remove content outside the question.
6. Inspect surrounding screen areas before exporting.

Details commonly caught by accident in screenshots:

| Area | Information That Might Appear |
| --- | --- |
| Address bar | URL, query string, or asset name |
| Browser tabs | Customer names, tickets, or other systems |
| Sidebar | Organization name, team, or resources |
| Notifications | Chat messages, emails, or other alerts |
| Open tooltip | IDs, hostnames, or specific data groups |
| Below graph | Raw logs or detailed tables outside purpose |

You do not need full-screen captures to prove a graph came from Datadog. You can add source and scope via an appropriate caption.

At the same time, do not crop off the Y-axis or denominators just to look less informative. For example, a 50% error rate across two requests differs substantially from 50% across hundreds of thousands of requests.

A useful caption:

```text
Source: aggregate graph of sample checkout service.
Scope: /v1/payments route, learning environment.
Window: 10:00–10:15 UTC.
Metric: ratio of HTTP 5xx requests / total requests.
Limitation: root cause not yet determined from this graph.
```

Image provenance and interpretation are two distinct things. A genuine graph can still be misunderstood if its caption lacks scope.

## 15. Redaction Must Be Checked on the Exact File Being Sent

The best approach in many situations is preparing suitable data before creating an export. If redacting on images or documents is needed, the redaction method must produce output where removed content no longer exists visually or structurally.

Do not rely on a movable rectangle in an editing document as proof that underlying data disappeared across all export formats.

Pragmatic workflow:

```text
Prepare suitable content
→ create export
→ open the exact output file
→ inspect all visible pages/regions
→ confirm filename and destination
→ send per authorized task
```

For PDFs or text-bearing documents, glancing at one page is insufficient. Check whether removed content remains in selectable/searchable text, other pages, annotations, or other export components depending on format and tools.

For images, inspect at a zoom level large enough to read fine text. If using layered editors or retaining originals, choose the right export format and inspect the final received file. Do not accidentally send working files still holding previous versions.

A redaction method is unacceptable if it requires telling recipients "please do not remove this overlay."

Do not assume all crop or export operations behave identically. Inspect real output; avoid promising a tool stripped metadata or hidden content without verifying.

If too much needs redacting, creating a fresh aggregate graph is usually clearer and less error-prone than patching image regions.

## 16. Scheduled Reports Are a Recurring Distribution Path

Scheduled Reports can send dashboards as recurring PDFs to email, Slack, or Microsoft Teams. A report's time frame can differ from the dashboard; values in Edit Variables are also configured independently. One dashboard can have multiple reports. [Scheduled Reports](https://docs.datadoghq.com/dashboards/sharing/scheduled_reports/).

Consequently, narrowing the open dashboard does not prove the next report was narrowed accordingly.

Inspect a report schedule as an independent configuration:

| Component | Question |
| --- | --- |
| Source | Is this the right dashboard for this audience? |
| Scope | What are the report's actual variables and time frame? |
| Destination | Exact email, workspace, team, and channel? |
| Members | Who can currently read at that destination? |
| Cadence | Does the schedule still serve an active need? |
| Owner | Who updates when source or recipients change? |
| Termination | When should the schedule be paused, edited, or deleted? |

A private channel during an investigation can gain new members later. A group email can be forwarded or expanded. Track real destinations, not merely familiar display names.

The Send Test Email or Send Test Message buttons actually send tests; do not treat them as no-impact previews. Datadog manages reports via Configure Reports, including pause, edit, and delete. [Managing Reports](https://docs.datadoghq.com/dashboards/sharing/scheduled_reports/#managing-reports).

Only run test sends to authorized recipients and destinations. You can use learning data to verify formatting before setting up real data distribution.

Ending an incident does not automatically stop a report schedule. Include schedules in handover records if created for temporary tasks.

## 17. Pausing and Revoking Have Different Effects

For Shared Dashboards, Paused blocks access while preserving the URL and allowing prior access to resume when switched back to Active. Unshare deletes the URL and share configuration; re-sharing creates a new URL and configuration. [Shared Dashboard States](https://docs.datadoghq.com/dashboards/sharing/shared_dashboards/#share-states).

Therefore:

| Goal | What to Confirm |
| --- | --- |
| Pause temporarily during review | Status blocks viewers; conditions to re-enable |
| End an old share path | Appropriate revoke action executed and old link tested |
| Change recipient list | New scope matches need; check if other paths still exist |
| Stop new distribution | Schedules and export mechanisms handled |
| Handle already-sent copies | List of destinations tracked; do not promise auto-revocation |

Widget Share URLs also deserve attention: re-enabling Public or Private after Disabled can cause old URLs to work again under the chosen mode. [Disable Widget Share URLs](https://docs.datadoghq.com/dashboards/sharing/widget_public_urls/#disable-widget-share-urls).

Do not write "permanently revoked" just because a setting is Disabled. Record the exact action taken and verified result.

A closure slip can record:

```text
Share path:
Action taken:
Timestamp:
Result opening old link:
Conditions that could reactivate link:
Other distribution paths checked:
Known off-platform copies:
Tracking owner:
```

This slip keeps future responders from accidentally re-enabling an old config without knowing whom it once served.

## 18. Source Edits Can Alter Currently Shared Content

Shared Dashboards reflect content and layout edits on the source dashboard. Thus, adding an internal widget after sharing can expose that content in the active shared version. [Edit Shared Dashboards](https://docs.datadoghq.com/dashboards/sharing/shared_dashboards/#edit-shared-dashboards).

A dedicated dashboard for sharing reduces mixing two sets of needs:

```text
Internal ops dashboard:
May need granular debugging, multiple views, and internal links.

Coordination dashboard:
Contains only content selected for the exact audience and task.
```

These remain two assets to maintain. Do not let the coordination version fall stale, lose alignment on definitions, or lose an owner.

When editing a shared source, treat the edit as an output change:

- Does the new widget add extra fields or data groups?
- Does the new query widen environment, service, or tenant?
- Does new text contain unverified hypotheses?
- Are new images prepared specifically for this audience?
- Do scheduled reports from this source remain appropriate?

Do not check only whether the edit renders the graph successfully. A widget that renders cleanly yet breaks sharing scope still needs fixing.

If out-of-scope content appears during editing, use appropriate pause mechanisms to control access while fixing. Then re-test the path recipients open.

## 19. Maintain an Inventory of Share Paths, Not Just Dashboards

Datadog provides management lists for Shared Dashboards and Shared Graphs in their respective sharing sections. [Dashboard Sharing](https://docs.datadoghq.com/dashboards/sharing/).

One internal dashboard in the inventory can tie to multiple outputs:

```text
Source dashboard
├── Internal URL
├── Shared Dashboard for Team A
├── Shared Dashboard for Team B
├── Graph embed in wiki
├── Pasted Widget Share URL
├── Scheduled report
└── Exported PDF/images
```

This is an inventory model; not every organization uses every branch.

Record enough to locate and govern share paths without creating another unauthorized place spreading share URLs:

| Field | Learning Example |
| --- | --- |
| Source asset | Checkout — Partner Investigation |
| Output type | Invite-only Shared Dashboard |
| Purpose | Investigate API errors during sample wave |
| Audience | Identified engineering team |
| Scope | One service and normalized route |
| Content owner | Checkout team |
| Share manager | Assigned person |
| Review milestone | When investigation ends |
| Termination method | Revoke the exact created share |
| Related outputs | Delivered summary PDF |

If multiple shares exist for the same source, name and document purposes to distinguish them. Do not accidentally revoke a share serving another task, nor miss secondary shares by remembering only the first link.

The inventory must be stored appropriately for the sensitivity of what it holds. If a record contains read-granting URLs, manage it as part of the access path.

## 20. Verify Using an Appropriate Recipient Context

A highly privileged creator opening a link does not prove recipients get the right experience.

A verification check should test both sides:

```text
Authorized person:
Can they see the necessary parts?

Out-of-scope person:
Are they blocked under the chosen mechanism?

Content:
Are there out-of-purpose fields or views?

Lifecycle:
After ending sharing, does the old path behave properly?
```

Test only with accounts, data, and contexts permitted by the organization. Do not use real out-of-scope recipients as ad-hoc guinea pigs.

For the practice exercise, create mock data with two easy-to-spot markers:

```text
APPROVED_DEMO:
Content permitted to appear in output.

INTERNAL_DEMO:
Content used strictly to detect wrong scope.
Contains no secrets or real customer data.
```

Then inspect the exact created path: internal URL, shared URL, preview image, embed, or output file.

If `INTERNAL_DEMO` does not appear, you still must know whether that marker existed in the source and within the tested window. You cannot conclude "blocked successfully" from a query with no data.

Similarly, if every graph is blank, that does not prove right scoping. It could be a query, time range, widget, or config bug. First confirm `APPROVED_DEMO` appears as expected.

Record test limitations. A test result under one variable value does not verify every other selectable value.

## 21. Respond When Something Was Shared by Mistake

Suppose an image containing tenant names was sent to a broader destination than intended. Deleting the source graph does not resolve the entire situation.

Sequence depends on path type and organizational procedures:

1. Identify exposed content and time range.
2. Halt paths continuing to permit reads or generate new copies.
3. Locate the exact shares, embeds, report schedules, and related files.
4. Record known locations that received content and previews.
5. Coordinate with owners to handle distributed copies.
6. Verify post-remediation state.
7. Fix content preparation to prevent recurrence.

Do not copy sensitive content into a broader channel to report that it was shared. Describe the event and point to an appropriately scoped remediation location.

A short situation report:

```text
Related asset/output:
Share path type:
Out-of-scope content:
Potential recipients:
Start and detection times:
Measures blocking new access:
Copies/previews still needing handling:
Verification results:
Owner and next steps:
```

Do not promise every copy was deleted if you only verified the source link is blocked. State accurately what is known.

If an image held credentials or secrets, handle secrets via relevant procedures; removing the image does not invalidate exposed values.

## 22. Assign Permissions According to Real Job Duties

Someone may need to read dashboards for on-call duty without needing to create every type of external share.

Separate responsibilities as appropriate for team size:

| Job Role | Responsibility |
| --- | --- |
| Data owner | Determines which content serves which purpose |
| Asset owner | Maintains queries, text, and scope |
| Share manager | Configures exact recipients and lifecycle |
| Recipient | Uses output per defined purpose |
| Administrator | Manages sharing capabilities and granted permissions |

Every row does not require a distinct person or technical role. A small team may wear multiple hats while keeping accountability clear.

Use permission capabilities that the product and organization actually provide. Do not turn a convention like "only this team sends" into a claim that the UI enforces that convention.

If sharing tasks recur frequently, prepare standard content structures and destinations upfront. This helps teams coordinate fast while maintaining scope control.

For example, a partner-facing dashboard holding only request count, error rate, latency, and standard notes avoids re-reading a massive internal dashboard every time communication is needed.

Standard templates must still be reviewed when data types, recipients, or needs change.

## 23. End-to-End Scenario: Coordinating an API Latency Investigation

The checkout team sees p95 rising on a sample route. A partner needs timestamps and related error groups to correlate with their data.

### Define Output

Requirements described:

```text
Audience:
Individuals identified for the investigation.

Question:
How did latency and error rate change during the sample window?

Detail level:
Aggregated by route and appropriate region.

Duration:
During coordination; review upon closure.

Not needed:
Customer IDs, payloads, revenue, or internal architecture.
```

The team picks one coordination dashboard and one fixed summary to record final findings. That is this scenario's choice, not a requirement to use two mechanisms simultaneously for every share.

### Prepare Data and Content

Three graphs—request count, error rate, and p95—share the exact same scope. Text clarifies how errors are calculated and notes latency units are milliseconds.

Normalized routes replace paths containing identifiers. Widget names avoid tenant names. Do not copy raw logs from internal dashboards just to give recipients extra detail.

The team checks all usable variable values. If only one region may be shared, settings and queries must reflect that scope rather than relying merely on whichever region happens to be selected on screen.

### Choose and Test the Mechanism

If using a Shared Dashboard, the manager checks creator and data scope under that mechanism, selects the right share type, configures recipients, and sets an end milestone.

Results are tested in an authorized recipient context. Any preview image, if present, is also inspected. Do not rely on the creator's broad permissions as the sole check.

If recipients need only fixed info, the team can prepare an appropriate summary file instead of maintaining a live link. The file is opened and checked after export, including graphs, captions, and all pages.

### Maintain During Investigation

Responders adding evidence use the internal version for raw logs and unverified notes. The coordination version adds only needed, scoped content.

Do not add a "top tenants" widget to the shared source just for convenient internal debugging. If edits are made to the source, the editor re-checks the corresponding shared output.

Every recorded finding distinguishes:

```text
Observation:
p95 rose in the identified window.

Hypothesis:
One dependency may be involved.

Unconcluded:
Root cause and which party is responsible.
```

### Closure

Once coordination completes, the assigned person handles live paths and related report schedules. If the goal is terminating old links, choose the action with the right effect and re-test.

The final summary is saved in an agreed location. Handover records note which copies still exist, who manages them, and revocation limits on sent copies.

The desired outcome is recipients understanding and verifying the coordinated issue while out-of-task data stays excluded.

## 24. Common Misconceptions

| Misconception | Correct Verification |
| --- | --- |
| "Read-only means data is restricted" | Separate edit permissions from read permissions and static text |
| "Same dashboard means every link has the same permissions" | Identify each URL type and enforcing mechanism |
| "Default variable already locks to one tenant" | Check selectable values and every widget's scope |
| "Source link requires login so thumbnail does too" | Check preview mechanism mode |
| "Folder named after a team makes a notebook private" | Check the notebook's actual permissions |
| "Paused means old link can never reopen" | Check recovery conditions and corresponding revoke action |
| "Edited dashboard so reports updated too" | Check separate report configuration |
| "Deleting link deletes already-sent PDFs" | Manage copies as separate outputs |
| "Hiding a table removes that data" | Check interactive views and real outputs |
| "Image looks clean in editor so it's fine" | Open the final file being sent |
| "No restricted content visible means permissions work" | Confirm test data exists and permitted portions still appear |
| "Need fast coordination so send everything" | Prepare narrow content sufficient to answer the question |

These checks serve one concrete goal: delivering the right information for the right task and knowing how to end sharing cleanly.

## 25. Practice Exercise with Mock Data

Execute in a learning environment or authorized scope. There is no need to publish real data to complete this lesson.

### Part A — Prepare Two Content Levels

Create or describe a sample dashboard containing:

- Request count.
- Error rate.
- p95 latency.
- A table containing `INTERNAL_DEMO`.
- Internal notes with mock data.

Define recipients needing only the three aggregate signals. Prepare content serving that audience, specifying scope, units, and time range.

### Part B — Choose Mechanism

Compare three options for the same task:

| Option | What Must Be Explained |
| --- | --- |
| Internal URL | Opener's identity and viewable dataset |
| Shared Dashboard | Mechanism permissions, recipients, and lifecycle |
| PDF/image | Fixed content, destination, and revocation limits |

You do not need to create every share type. Pick one matching environment capabilities; if unauthorized to create, document proposed config and verification steps.

### Part C — Check Output

Record outcomes:

```text
Does APPROVED_DEMO appear properly?
Does INTERNAL_DEMO remain anywhere?
Do titles/legends/text/links exceed scope?
Are time range and variables right?
Does actual output carry enough context to read?
Are there previews or other copies to account for?
```

Conclude only on tested aspects. If the environment does not support testing recipient context, mark that as unverified.

### Part D — Close and Hand Over

Describe actions to block new access, reactivation conditions, schedule handling if any, and where the summary is stored.

A compliant record can be brief:

```text
Asset:
Share type:
Purpose/recipients:
Scope and content:
Creator/owner:
Test results:
End milestone:
Termination action:
Copied outputs:
Limitations and unverified portions:
```

The exercise is complete when outputs match scope, test results are clear, and lifecycle management matches the chosen sharing type.

# Connecting Slack Notifications and Reducing Notification Noise

## 1. Objectives and Context

When a team develops a product in **Bitbucket Cloud** and tracks work in **Jira Cloud**, activity happens across multiple places: a pull request (PR) is opened, reviewers approve, a Bitbucket Pipelines build fails, a Jira ticket changes status, and a release deploys. **Slack** can help the team spot critical updates promptly, yet sending **every event to every member** overwhelms channels and causes genuinely urgent alerts to be missed.

This lesson belongs to the **Jira and Collaboration** chapter of the Bitbucket collaboration module. The goal is not merely "installing a Slack app" but designing **information flows that reach the right people, in the right channel, at the right time, with clear actions**; while still protecting repository/ticket viewing permissions, review requirements, merge checks, and sensitive data.

After this lesson, you will be able to:

1. Distinguish **Bitbucket Cloud for Slack**, **Jira Cloud for Slack**, and the **Jira ↔ Bitbucket connection**; understand the three serve different roles.
2. Install and connect the Slack app to a Bitbucket repository, create channel/DM **subscriptions**, and pick appropriate event sets, branches, or patterns.
3. Connect a Jira space/project to a Slack channel, using `/jira connect`, `/jira notify`, and `/jira manage` to tune work item notifications.
4. Design an **event → priority → channel → recipient → action** matrix; eliminate duplicate notifications from email, legacy apps, webhooks, channels, and personal DMs.
5. Verify PR/Pipelines/Jira notifications arrive at the right place with accurate content without inadvertently leaking private data.
6. Maintain operations when workspaces/repositories, member permissions, app authorizations, or channel configurations change.
7. Measure effectiveness by useful signals, actionability, and noise level, rather than merely counting messages.

> **Scope:** Steps cover **Bitbucket Cloud, Jira Cloud, and Slack**; do not apply verbatim to Bitbucket Data Center/Jira Data Center. Atlassian may rename `project` to `space` in some Jira Cloud UIs; in this lesson, "Jira space/project" refers to the unit containing work items/tickets. Repository names, Jira keys, and Slack channels below are **examples**; configure only environments you are authorized to administer.

## 2. Three Connections to Distinguish

~~~mermaid
flowchart LR
    B["Bitbucket Cloud: repo / PR / Pipelines"] -->|"Bitbucket for Slack: subscription"| S1["Slack: #dev-pr-review / #build-alerts"]
    J["Jira Cloud: work item / workflow"] -->|"Jira for Slack: space subscription"| S2["Slack: #jira-priority"]
    B <-->|"Development integration, work item key"| J
    S1 --> U["Handler / reviewer"]
    S2 --> U
~~~

| Connection | Tool / Config Area | Primary Target and Signals |
| --- | --- | --- |
| **Bitbucket Cloud for Slack** | `Repository settings → Slack → Settings` or `/bitbucket` commands in Slack. | Repository, branch, pull request, build/Pipelines, deployment, and tag events. |
| **Jira Cloud for Slack** | **Jira Cloud** app in Slack, `/jira connect`, `/jira notify`, `/jira manage`, or **Jira space settings**. | Assigned work items, mentions, comments, status changes, priorities, work types, or supported JQL filters. |
| **Jira Cloud ↔ Bitbucket Cloud** | Development tools integration managed by Jira/Bitbucket admins. | Links **Jira work item keys** in branches, commits, PRs; shows dev info inside Jira. This is **not** a Slack subscription. |

**Principle:** Jira may know about a PR through the development connection while Slack still receives **two separate messages**: "Bitbucket PR merged" and "Jira work item moved to Done". The apps **do not automatically merge or deduplicate** across the two streams. Teams must actively separate notification roles.

Illustrative example:

~~~text
Jira work item: APP-317 — Add search filter
Git branch:    feature/APP-317-search
Bitbucket PR:  #42 → develop
Slack channel A: PR needs review / build failure notices
Slack channel B: High-priority ticket status change notices
~~~

If Jira is not yet connected to Bitbucket, putting `APP-317` in the branch name **does not create a connection**. If the Slack apps are not installed and authorized, Bitbucket/Jira will not send notifications to channels either.

Sources: [Atlassian — Integrate Bitbucket Cloud with Slack](https://support.atlassian.com/bitbucket-cloud/docs/integrate-bitbucket-cloud-with-slack/), [Use Jira Cloud with Bitbucket](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/).

## 3. Designing Notification Policy Before Installing Apps

A good subscription answers **who must do what upon receiving the message**. Before checking every available box, build a team policy table.

### 3.1. Example Team Signal Matrix

Suppose the team has workspace `engineering-demo`, repository `checkout-api`, Jira space/project `APP`, and hypothetical Slack channels:

| Situation | Notification Source | Suggested Channel/Target | Expected Action | Priority |
| --- | --- | --- | --- | --- |
| New PR needs review | Bitbucket PR created | `#dev-pr-review` | Reviewers open PR, take ownership. | Medium/high by branch. |
| PR approved and ready to handle | Bitbucket PR approved | `#dev-pr-review` or release channel | Check checks and merge rights, do not auto-merge. | Medium. |
| PR merges into `main` | Bitbucket PR merged | `#release-status` | Release owner verifies build/tag/deploy. | High when release-related. |
| Pipeline fails on `main` or `release/*` | Bitbucket pipeline failed | `#build-alerts` | CI owner investigates root cause. | High. |
| Pipeline recovers after failure | Bitbucket pipeline fixed | `#build-alerts` | Confirm incident resolved. | Medium. |
| Every push to any `feature/*` | Bitbucket branch updated | **Do not send to shared channel**, unless specifically needed. | Use CI/PR view instead of pinging channel. | Low. |
| Urgent ticket changes status or priority | Jira channel subscription | `#jira-priority` or incident channel | Jira assignee checks ticket. | High. |
| Ticket assigned directly to me | Jira personal notification | `@Jira` DM | Individual opens and updates work item. | Per recipient. |
| Regular ticket minor comment | Jira personal/channel | Possibly DM involved users only or suppress in channel. | Avoid pinging whole team needlessly. | Low. |

These are **operational recommendations**, not Bitbucket/Jira defaults. A small team may combine some channels, yet should clearly assign where messages go and avoid broadcasting the same event across redundant channels.

### 3.2. Categorizing by Actionability

Distinguish:

- **Actionable alert:** recipient is responsible for acting, e.g., release branch build failure.
- **Coordination update:** coordination required, e.g., new PR awaiting review or hotfix merged.
- **Background activity:** useful only when looking up history, e.g., dozens of pushes on a feature branch.

Teams should generally place **actionable alerts** in low-noise channels with clear owners; check **background activity** inside Bitbucket/Jira or in a dedicated log channel without crowding incident streams.

### 3.3. Channel Naming Rules

Name channels to reflect purpose and scope: `#dev-pr-review`, `#ci-failures`, `#release-status`, `#jira-priority`. Avoid overly generic names like `#everything-events`, where nobody knows when to respond.

Every subscription should have:

1. **Owner** — who is allowed to edit settings.
2. **Purpose** — which events matter to the team.
3. **Source** — which Jira space or Bitbucket repository.
4. **Filters** — branch/pattern, event types, priority/work type.
5. **On-call or responder** — who is accountable when alerts fire.
6. **Review date** — when changing release process, adding repos, or after a noise measurement period.

## 4. Prerequisites and Permissions

| Component | Required Condition |
| --- | --- |
| **Bitbucket Cloud** | Valid repository and **repository administrator permission** to add/edit Slack subscriptions in the repo. |
| **Slack** | Valid Slack workspace and channel; Slack admin/owner may need to approve app installation. |
| **Jira Cloud** | Jira site, space/project, and an account authorized to view work items or configure notifications in scope. |
| **Jira Cloud for Slack** | App installed, Slack account linked to Atlassian ID; Jira site admin may need to enable Slack integration. |
| **Privacy** | Channel audience must match sensitivity of branch names, commits, PRs, tickets, authors, and build states. |
| **Test environment** | **Lab** repo/PR/Pipeline and Jira tickets; never trigger production deployments just to test notifications. |

**Separate two permission types:** Bitbucket repository admin rights are needed to edit repo subscriptions, which does not make someone a Slack workspace admin or Jira site admin. If Install/Connect is unavailable due to org policy, ask the proper administrator for approval; never work around it with unauthorized personal apps or secret webhooks.

Jira Cloud has a **site-level** toggle for Slack integration. If you see "Connecting with this Jira Cloud instance was disabled by administrator", ask a Jira site admin to check policy. For private channels, the Jira app must be invited into the channel before configuring the connection.

## 5. Connecting Bitbucket Cloud to Slack

### 5.1. Step 1 — Connect Repository to Slack Workspace

Example connecting private repo `engineering-demo/checkout-api` to a team-approved Slack workspace:

1. Log in to Bitbucket Cloud with **Repository admin** permission.
2. Open the right repository.
3. Next to the repository name in the sidebar, select **More actions (⋯) → Settings**.
4. In the integrations area, select **Slack → Settings**.
5. Click **Connect** and sign in to Slack if prompted.
6. Confirm **the right Slack workspace**; review requested app permissions and complete authorization per organizational policy.
7. Watch for the welcome/initialization message from the Bitbucket bot in Slack to confirm the initial link.

After this step, the repository is linked to a Slack workspace; to receive useful streams you still need **channel subscriptions and event selections**.

Source: [Atlassian — Integrate Bitbucket Cloud with Slack](https://support.atlassian.com/bitbucket-cloud/docs/integrate-bitbucket-cloud-with-slack/).

### 5.2. Step 2 — Create a Channel Subscription

Under **Repository settings → Slack → Settings**:

1. Click **Add subscription** (if the repo is already connected).
2. If unconnected, click **Connect** first; to add another workspace, use the add-workspace option in the subscription flow.
3. Select the right **Slack workspace** and target **Slack channel**.
4. Select **specific branch**, **branch pattern**, or **repository-wide** as needed.
5. Check desired **event types**, e.g., PR created/approved/merged or pipeline failed/fixed.
6. Save and reopen settings to confirm the subscription shows the right channel, branch/pattern, and events.

**Selective examples:**

| Subscription | Branch/Scope | Suggested Events On | Initially Off |
| --- | --- | --- | --- |
| `checkout-api → #dev-pr-review` | Repo scope or PR-appropriate scope | PR created, PR approved, PR comment if truly needed | Commit comments, branch created/deleted, all branch updates |
| `checkout-api → #ci-failures` | `main`, `release/*`, or critical branches | Pipeline failed, pipeline fixed | Pipeline succeeded on every feature push |
| `checkout-api → #release-status` | `main`/release branches per actual workflow | PR merged, deployment succeeded/stopped, tag created if needed | All PR comment activity |

Exact checkbox labels must be verified against the **actual event list in the app** and workspace subscription state; do not assume every event supports custom filtering by author or Jira key.

**Limitation:** The Bitbucket app lets you select events per subscription and by **branch/branch pattern/repository-wide**. It is not an arbitrary query language over reviewers, comment body, or Jira priority. When complex filtering logic is needed, consider approved integration tooling along with its own permission boundaries.

### 5.3. Branch Patterns Help Reduce Noise

In the subscription screen, select a suitable pattern such as `release/*` or `feature/*` if offered by the app. Test with sample branches to confirm actual behavior:

- `main` — events for the critical branch only, suitable for release streams.
- `release/*` — release branch group matching your naming convention.
- `feature/*` — typically high volume; enabling "branch updated" generates heavy noise.
- **Repository wide** — use only for events genuinely needed across all branches.

Note that `*` in glob/patterns does not necessarily match across `/` characters; exact rules vary by feature and version. **Do not treat entering a pattern as proof of filtering** until testing multi-level branch names.

### 5.4. Connecting from Slack and Private Channels

Once Bitbucket Cloud for Slack is authorized, you can use:

~~~text
/bitbucket help
/bitbucket whoami
/bitbucket list
/bitbucket connect https://bitbucket.org/engineering-demo/checkout-api
~~~

Per Atlassian, **private channels** might not appear in Bitbucket's channel picker. In that case, an authorized user enters **the private channel itself** and runs `/bitbucket connect <repository URL>` to create the subscription. You can also create a **DM-only** subscription by opening the Bitbucket bot and running the same command.

**Not everyone in a Slack channel has repository access.** When a subscription posts private repo info to a broad channel, PR titles, commit messages, and alert details become visible to all channel members. Before connecting a private repo to a broad channel, audit channel membership and approve the shared data scope.

### 5.5. Interacting with Notifications

The Bitbucket app can offer contextual actions inside Slack, such as:

- Opening a PR or commit for details.
- Replying to a PR comment.
- Nudging reviewers who haven't responded.
- Re-running a failed Pipelines build.
- Merging directly from a notification card **if authorized and conditions are met**.

These actions **do not bypass** Bitbucket permissions and controls. A Slack card might show a Merge button even while checks remain unmet; Bitbucket will reject the action. For PRs targeting protected branches, it is best to open the PR in Bitbucket to verify **source/destination, approvals, tasks, and merge checks** before merging.

Users can also use Slack's **Attach to pull request** action to post a Slack message as a PR comment. Do this only if the sender and content are permitted in the repository; never copy private discussions or customer data without consent.

## 6. Connecting Jira Cloud to Slack

Jira Cloud for Slack is a **separate app** from Bitbucket Cloud for Slack. Jira personal notifications, Jira space subscriptions, and Jira admin toggles are all managed via the Jira flow.

### 6.1. Step 1 — Install App and Link Atlassian ID

1. From the Slack App Directory, select **Jira Cloud** and request installation per Slack workspace policy.
2. Once approved, link the app with your **Atlassian account** on the right Jira Cloud site.
3. Watch for messages from the `@Jira` bot in Slack to confirm connection status.
4. If the organization has multiple Jira Cloud sites, select the exact target site.
5. If blocked by site policy, ask a **Jira site admin** to inspect the Slack integration setting.

Jira Cloud may call a work area a **space** in newer UIs; older screens or docs call it **project**. What matters is picking **the exact Jira workspace/project**, not just a similar-looking name.

Source: [Atlassian — Integrate Jira Cloud and Slack](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-for-slack/).

### 6.2. Step 2 — Subscribe a Channel to a Jira Space

Inside the target Slack channel, e.g., `#jira-priority`:

~~~text
/jira connect
~~~

Then:

1. Select the right **Jira Cloud site**.
2. Select the appropriate **space/project**, e.g., `APP`.
3. Configure filters by **work item type, priority, and event type** offered by the UI.
4. Preview scope and click **Confirm**.
5. Create or transition a **lab** ticket matching those conditions to verify channel delivery.

In a **private channel**, invite `@Jira` to the channel before connecting. Atlassian also supports configuration via **Jira space settings → Notifications → Connect to Slack**, where space admins can choose filters, notification formats, and—where supported—advanced filtering with **JQL**.

**Reference JQL example** for a channel needing only high-priority items:

~~~jql
project = APP AND priority in (High, Highest) AND statusCategory != Done
~~~

The JQL above is a logical example; **project codes, priority names, and query permissions** must match your real Jira site. JQL filters select **matching work items** and do not replace choosing **event triggers**; verify both before saving. Do not assume every Slack menu supports JQL entry; that capability belongs to specific configuration areas.

### 6.3. Step 3 — Managing a Channel's Jira Subscriptions

Inside a **channel receiving Jira notifications**:

~~~text
/jira manage
~~~

Here you can view active connections and, subject to permissions/options:

- Edit the linked **Jira space/project**.
- Adjust **priority, work item type, and event types**.
- **Pause** notifications when appropriate or disconnect unused subscriptions.
- Check whether the channel has overlapping subscriptions for the same Jira space.

To silence a noisy notification type, **tuning the subscription** beats telling everyone to mute an essential channel. To create Jira tickets from Slack, `/jira create` is available per Jira permissions, though that is separate from notification configuration.

Source: [Atlassian — Get Jira notifications in Slack](https://support.atlassian.com/jira-software-cloud/docs/get-jira-notifications-in-slack/).

## 7. Jira Personal Notifications: Reducing DM and Email Overlap

Jira Cloud for Slack supports **personal notifications** via DM from `@Jira`. Once your account is linked, personal notifications may default to enabled; review them before adding channel subscriptions to avoid hearing about the same task everywhere.

### 7.1. Configuring via `/jira notify`

In a DM with `@Jira` or wherever permitted by the app:

~~~text
/jira notify
~~~

Select:

- **Essentials (recommended):** focuses on work items assigned to you, mentions, comments on your work items, and status changes on watched items.
- **All:** receives broader notifications; use only when genuinely needed.
- Additional filters if available: **space, work item type, priority**.

Click **Submit** and test a matching event on a lab ticket.

### 7.2. Avoiding Duplicate Jira Email and Slack Alerts

Once Slack DMs work reliably and org policy agrees, users can adjust email preferences in **Jira personal/notification settings**, e.g., disabling emails for routine work item activity they already receive once.

Never disable **all system emails** or security, login, and urgent policy emails if those are mandatory channels. The goal is removing **duplicate task updates**, not blinding incident detection.

### 7.3. When to Use DM vs. Channel?

| Message | Where Should It Go? | Why? |
| --- | --- | --- |
| You are assigned a new ticket | Personal `@Jira` DM | Clear individual owner; whole team doesn't need a ping. |
| You are mentioned on a ticket | Personal DM | Avoids turning a targeted thread into a channel-wide broadcast. |
| High-priority incident ticket moves to In Progress | Incident/priority channel | Multiple roles need coordination. |
| Normal ticket changes label or low priority | Need not go to channel | Can be viewed in Jira; lowers noise. |
| Ticket becomes Done after PR merge | Consider picking **one** primary notice spot | Avoids Bitbucket merge and Jira Done hitting two identical channels. |

## 8. Linking Jira Issues with Bitbucket Branches, Commits, and PRs

If the team uses both Jira and Bitbucket, establish the **development tools integration** so readers of notifications can jump from work items to code/PRs. This is **distinct** from the two Slack apps above.

### 8.1. Admin-Managed Connection Step

A Jira admin must link the **Bitbucket workspace** to the Jira Cloud site through the appropriate development/tools area. Once properly configured, authorized users see branches, commits, PRs, and builds inside Jira.

### 8.2. Using Real Jira Keys in Changes

Example hypothetical work item `APP-317`:

~~~bash
git switch main
git pull --ff-only origin main
git switch -c feature/APP-317-search
# After editing and testing:
git add src/search.js
git commit -m "APP-317 Add search filter"
git push -u origin feature/APP-317-search
~~~

When creating the PR, set Title like:

~~~text
APP-317: Add search filter
Source: feature/APP-317-search
Destination: main or develop per workflow
~~~

Atlassian documentation indicates using a **Jira work item key** in branch names, commit messages, or PR titles can link development info **when Jira and Bitbucket are connected**. Pipelines/builds/deployments may have specific key placement rules across branches/commits; test on your live site rather than assuming a branch name guarantees every link appears.

### 8.3. Avoiding Double Notifications When Jira Links Bitbucket

An activity sequence:

~~~text
1. PR #42 merged (Bitbucket)
2. Jira APP-317 transitioned to Done (manually or via Jira automation)
3. Pipeline build/deploy runs (Bitbucket)
~~~

This can produce **three signals**, whereas the team only needs:

- Reviewers notified of **PR merged** in the PR channel.
- Release owner notified of **pipeline/deploy failure or completion** in the release channel.
- Jira assignee notified of **ticket moving to Done** via DM or dashboard, without broadcasting to the entire group.

Never configure Jira automation to move to Done on PR merge **solely to generate another Slack notification**. Jira status transitions must reflect genuine workflow and business completion; PR merged does not always mean a feature is deployed.

Source: [Atlassian — Reference work items in development](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/).

## 9. Strategies to Reduce Unnecessary Notifications

### 9.1. Filter at the Source Before Muting Recipients

Priority order:

1. **Disable events with no action owner**: e.g., notices for every push to feature branches.
2. **Filter by critical branches**: alert pipeline failed/fixed only on `main`, release branches, or on-call-owned branches.
3. **Filter by Jira work item**: priority, work item type, event type, and JQL where supported in config.
4. **Separate channels by decision**: PR review, CI failures, incident/release, Jira priority.
5. **Prefer DMs for personal items**: assignments and mentions.
6. **Remove duplicate subscriptions**: same repo/event arriving via legacy app, webhook, and current app.
7. **Use Slack mute/notification preferences last** for personal tuning, not as a substitute for fixing noisy sources.

If hourly/daily digests are desired, that requires an approved **custom reporting process or helper app**; **do not assume** the Bitbucket Slack app includes built-in digest/batching across every subscription.

### 9.2. Tuning at the Event Level

| Event Type | Benefit | Noise Risk | Recommendation |
| --- | --- | --- | --- |
| PR created | Signals work needing review. | Many Draft/WIP PRs. | Route to reviewer channel; guide authors to use Draft appropriately. |
| PR updated | Shows source received new commits. | One PR pushed many times. | Enable only if reviewers need it; otherwise track inside PR/DM. |
| PR approved/unapproved | Tracks review decisions. | Can flip multiple times. | Focus on review group or release owner. |
| PR merged | Signals changes entered target branch. | Noisy if alerting every feature merge. | Filter/route by scope and release target. |
| PR comment | Convenient discussion. | Long multi-reply threads. | Usually better inside PR or participant DMs. |
| Pipeline succeeded | Confirms green build. | Very noisy if CI runs per commit. | Enable on release branches or dedicated log channel if needed. |
| Pipeline failed | Demands action. | Failing WIP feature branches. | Focus on key branches and CI on-call. |
| Pipeline fixed | Signals recovery. | Less than fail/succeed, can still repeat. | Send to same channel as failures to close the loop. |
| Branch created/updated | Tracks Git activity. | Frequent pushes. | Keep off shared channels except special cases. |
| Deployment succeeded/stopped | Useful for release/ops. | Many dev/staging environments. | Route by environment responsibility where config supports. |
| Jira work item updated/commented | Tracks task updates. | High volume of minor edits. | Focus on high-priority tickets or personal notifications. |

No filter fits every event type perfectly: **read the options actually present in the UI** and test needed events. Branch filtering on a subscription may behave differently across PR, build, and tag events; test on a few concrete PRs/branches before claiming off-scope alerts are blocked.

### 9.3. Choosing Priority and Audience Size

A **failed pipeline on `main`** is a signal someone must fix. A **failed pipeline on `feature/APP-317-search`** may simply be the author iterating on WIP code. If `#ci-failures` floods with experimental branches, adjust the branch filter rather than telling the whole team to mute Slack notifications.

**PR approved** does not mean **merged**. **PR merged** does not mean **deployed**. **Jira ticket Done** does not mean code is live in production. Route alerts around **the concrete decision the recipient can take**.

### 9.4. Send Just Enough Context

A quality notification lets recipients identify:

- **Source**: which Bitbucket repository or Jira space.
- **Subject**: PR ID, Jira key, build number, relevant branch/version.
- **Status**: failed, fixed, needs review, merged, high priority.
- **Action link**: opens the real PR, pipeline, or work item.
- **Handler**: owner or on-call group per policy.

Never dump full diffs, error logs containing tokens, sensitive issue descriptions, or customer data into Slack just to give readers full context.

## 10. Eliminating Duplicate Alerts from Legacy Apps and Webhooks

Atlassian explicitly warns that if a repository previously used the **legacy Slack integration**, installing the current app without removing old webhooks/apps causes **duplicate notifications**.

### 10.1. Checklist to Find Duplicate Sources

Check in order:

1. **Bitbucket repository → Settings → Slack → Settings:** how many subscriptions target the same channel?
2. **Repository settings → Webhooks:** are there old webhooks feeding Slack or an internal bridge?
3. **Slack App Directory → Manage:** is a legacy Bitbucket app (old logo) running alongside the current app?
4. **Jira channel → `/jira manage`:** are there multiple Jira space subscriptions or overlapping filters?
5. **Jira personal `/jira notify` / email:** are users getting the same item in DM, channel, and email simultaneously?
6. **Jira Automation or external CI:** is a custom Slack webhook/job emitting the exact event already sent by the official app?

Do not delete every webhook named "Slack": a webhook might serve legitimate auditing, incident tracking, or automation. Identify **endpoint, owner, event types, and impact** before disabling.

### 10.2. Removing Legacy Config Under Change Control

Once confirmed that a webhook **belongs to the legacy Slack integration and has been replaced**:

- Under **Repository settings → Webhooks**, disable or remove the approved legacy webhook.
- In Slack, under **App Directory → Manage**, remove the **legacy** Bitbucket app if unused and permitted by org policy.
- Retain the official current subscription with **minimal events/filters**.
- Trigger a test event in a lab repo; verify only **one alert per intended source/subscription** arrives.

If an event intentionally routes to multiple channels for independent teams, that is **policy-driven routing**, not necessarily a duplicate bug. Document the rationale and owner for each subscription.

Source: [Atlassian — Integrate Bitbucket Cloud with Slack: prior Slack integration](https://support.atlassian.com/bitbucket-cloud/docs/integrate-bitbucket-cloud-with-slack/).

## 11. Security and Privacy When Connecting Slack

Slack is an **information distribution channel**. Anyone inside a Slack channel can read content posted there by a bot, even if they **lack permission to open the private repository** or specific ticket in Bitbucket/Jira. Therefore, vet **recipients** and **published data level** before creating subscriptions.

### 11.1. Security Principles

| Risk | Mitigation |
| --- | --- |
| Private repo updates posted in public channel | Audit channel membership and use properly governed private channels. |
| Branch names/commit messages contain secrets or customer data | Enforce safe naming conventions, review PRs/titles, never propagate sensitive data via Slack. |
| Sensitive/restricted Jira work items | Check Jira permissions and **work item security**; never build custom automations bypassing controls. |
| Unauthorized role clicks Merge/Re-run from Slack | Enforce individual Bitbucket identity and rights; verify merge checks/branch restrictions in PRs. |
| Slack incoming webhook URL exposed | Treat webhook URLs/tokens as **secrets**; store in secret manager, rotate if leaked, keep out of Git/logs. |
| Unapproved bots/apps installed | Follow Slack App approval/Jira site admin governance and existing authorization flows. |
| External bridge forwards all comments/diffs automatically | Limit payloads, authenticate events, handle replay/retries, minimize logs, enforce retention policy. |
| Departed team member retains channel access | Audit memberships and revoke Slack/Atlassian access during offboarding. |

Jira Cloud for Slack respects Jira permissions when users query or perform actions; per Atlassian docs, notifications are withheld for certain items with **work-item-level security restrictions**. However, never rely on that assumption to route sensitive items through a **custom webhook/automation outside the official app**, which enforces its own permission model.

### 11.2. Slack Actions Are Not Security Approvals

Clicking Merge inside a notification **does not** substitute for reading the PR diff, confirming source/destination, approvals, Pipelines latest commit, and merge checks. Clicking transition/assign in Jira also does not mean everyone is authorized: Jira still checks permissions.

For sensitive tasks, use the **link back to the source app** to finish verification. Never paste private keys, API tokens, or unfiltered production logs directly into Slack threads.

## 12. Testing the Notification Flow Before Production Use

### 12.1. Environment

Use a **private lab repository** `training-team/notifications-lab`, Jira space `LAB`, and test Slack channel `#integration-lab`. You need someone authorized to manage subscriptions and at least one recipient to verify delivery.

Never use production environments to test deployment succeeded/stopped or subscribe to protected branches solely to generate test alerts. High-risk events can be **simulated and marked NOT RUN** if unsupported by the lab.

### 12.2. Test Matrix

| ID | Setup | Test Action | Expected |
| --- | --- | --- | --- |
| **B1** | Bitbucket subscription enables PR created | Create a lab PR from a feature branch. | One new PR message in the subscribed channel. |
| **B2** | PR comment enabled if team genuinely uses it | Post a harmless comment on the lab PR. | Message shows PR ID/link, no secrets. |
| **B3** | Pipeline failed enabled on allowed lab branch | Run an intentionally failing test pipeline in lab repo. | Failed notice arrives in right CI channel. |
| **B4** | Pipeline fixed enabled | Fix test pipeline and re-run cleanly. | Fixed/recovered notice if actually supported by app/event. |
| **B5** | Filter limited to key branches | Push to a branch outside subscription scope. | No notification for that event in test channel. |
| **J1** | Jira channel subscription only high-priority items | Create/transition a high-priority lab ticket. | Jira message in right channel, accurate work item link. |
| **J2** | Jira filter excludes low priority | Update a low-priority lab ticket. | No channel alert if rule excludes it. |
| **J3** | Personal `/jira notify` Essentials | Assign ticket to tester / valid mention. | `@Jira` DM per selection; no unneeded channel ping. |
| **D1** | Removed duplicate legacy webhook/app | Repeat PR event on lab repo. | No duplicates outside intentional subscription list. |

**Important:** Expected is provisional; mark **PASS** only after observing actual delivery. Webhook latency or a still-pending pipeline job is insufficient to mark Failed/Passed. Record send/receive timestamps, event ID if provided, subscription source, and exact channel.

### 12.3. Testing via "One Change, One Hypothesis"

When a subscription sends too many messages:

1. Record a baseline over a period and note noisy event types.
2. Change **one filter group**: e.g., disable branch updated in the reviewer channel.
3. Repeat an equivalent test event.
4. Compare **useful** notifications against unexpected ones.
5. Document conclusion, owner, and next review date.

Do not simultaneously delete webhooks, disable Jira, alter branch patterns, and mute Slack, then claim to know which exact change fixed the issue.

## 13. Reducing Noise Without Missing Incidents

Reducing **message count** is not the end goal; the goal is helping recipients respond better.

### 13.1. Metrics to Track

| Metric | What Question Does It Answer? | Notes |
| --- | --- | --- |
| **Notifications/24h per channel** | Which channel is overloaded? | Count by event type and work hours, not just raw totals. |
| **Actionable message ratio** | How many messages lead to reviews/investigations/decisions? | Define "actionable" clearly; don't just count emoji reactions. |
| **Duplicate count for same event** | Are apps/webhooks/subscriptions duplicated? | Separate accidental duplicates from approved multi-team routing. |
| **Time to notice critical build failures** | Do CI alerts reach on-call fast enough? | Measure on critical branches during on-call hours. |
| **Response time on PRs needing review** | Do reviewers see and act on helpful alerts? | Separate Draft and Ready PRs, measure in working hours. |
| **Missed incident count** | Did noise reduction silence vital signals? | Never suppress incident signals just to improve metrics. |

### 13.2. Sample Review Cadence

- **First week:** test settings in lab channel, check permissions and negative/positive events.
- **After one sprint:** count useful vs. unhelpful messages, ask reviewers and CI owners about missed alerts.
- **On workflow changes:** e.g., switching `develop` to `main`, renaming `release/*` prefixes, splitting repositories, changing Jira priorities, or adding runners, update matching subscriptions.
- **When someone leaves the team:** check subscription owners and Slack/Jira/Bitbucket permissions; transfer management ownership to an active maintainer if needed.

This is a **suggested operational cadence**, not an automatic schedule built into Bitbucket/Jira.

## 14. Common Issues and Troubleshooting

| Symptom | Possible Cause | Diagnosis |
| --- | --- | --- |
| Missing `Slack → Settings` in Bitbucket | Wrong repository or lacking Repository admin permission. | Verify repo, permissions, and current integrations area. |
| Clicking Connect fails to install app | Slack workspace enforces app approval policy or lacks authorization rights. | Ask Slack admin/owner to review app approval; do not create unapproved custom webhooks. |
| Private channel missing in picker | By default Bitbucket may not list private channels. | Inside the authorized private channel, run `/bitbucket connect <repository URL>`. |
| Repo connected yet channel receives no messages | Subscription not created, wrong workspace/channel, events unchecked, or branch filter mismatch. | Check `Settings → Slack → Settings` and trigger matching lab event. |
| Two Bitbucket messages received for one PR | Legacy app/webhook and new subscription both fire, or two overlapping subscriptions. | Audit Webhooks, Slack App Directory, and active subscriptions. |
| PR created arrives yet pipeline failed does not | Pipeline failed unchecked or branch pattern/scope mismatch. | Check event settings and run a failing lab pipeline. |
| Editing subscription throws "Something went wrong" | Authorization token issue between Bitbucket and Slack. | Per Atlassian KB: run `/bitbucket logout` in channel, re-authorize via Add subscription, re-verify permissions. |
| Jira bot cannot connect site | Jira site admin disabled integration, app unapproved, or account unlinked. | Check Jira site settings, Slack app, Atlassian account. |
| `/jira connect` does not list project/space | Wrong Jira site, lacking space view access, or bot not invited to private channel. | Check site, space permissions, channel membership, and account. |
| Channel receives too many Jira updates | Event/priority/work type filters too broad or multiple subscriptions. | Use `/jira manage` to tune or pause a subscription. |
| Both Jira personal DM and email alert on same change | Personal notifications enabled for both Slack DM and email. | Check `/jira notify` and Jira email notification settings, keeping mandatory channels. |
| Specific Jira work item sends no alert | Work-item-level security, filters, or missing permissions. | Check Jira permissions/schemes; never strip security just to emit alerts. |
| PR has Jira key yet ticket shows no development | Jira not connected to Bitbucket, key malformed, or lacking view development permission. | Check Jira development integration, issue key, branch/PR, and permissions. |
| Disabled branch updated yet activity still appears | Message originates from PR updated, another push webhook, or Jira automation. | Identify the **exact event type** and sending subscription rather than guessing from similar wording. |
| Nobody responds to build alerts | Channel lacks on-call/owner or was muted due to noise. | Assign response ownership and priorities, cut noise at the source. |
| PR status "approved" yet Merge from Slack fails | Merge checks/branch permissions/PR state unmet. | Open PR in Bitbucket, verify and fix root cause within permissions. |

Authorization error source: [Atlassian — Troubleshooting Slack notification settings update error](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-slack-notification-settings-update-error-in-bitbucket/).

## 15. Hands-on Exercise: From Noisy Channel to Actionable Channel

**Context:** The team has hypothetical Bitbucket Cloud repo `training-team/checkout-lab`, Jira space `LAB`, and test Slack workspace. Initially `#integration-lab` receives nearly every Git, PR, Pipelines, and Jira work item event; members keep missing failed build alerts because the channel is flooded with updates.

**Requirements:** Perform inside an instructor-managed lab environment. Do not grant admin rights beyond scope, never share secrets, and never trigger production deployment events.

### Part A — Survey and Policy Drafting

1. List all Bitbucket, Jira, and webhook subscriptions currently posting to the lab channel.
2. Identify 3 high-action-value alert types and 3 low-value alert types.
3. Designate one primary channel for **PR review**, one channel for **CI failures**, and one channel/DM for **Jira priority/assignment**.
4. Draft the event → channel → owner → expected action matrix before touching settings.
5. Audit Slack membership on those channels to ensure no private repo/ticket metadata leaks.

### Part B — Connect Bitbucket and Select Events

1. With repo admin rights, connect Bitbucket Cloud for Slack in **Repository settings → Slack → Settings**.
2. Create a PR events subscription to the reviewer channel, suppressing branch updated unless it drives action.
3. Create a pipeline failed/fixed subscription to the CI channel with appropriate branches/patterns.
4. Test one created lab PR, one lab failed build, and one fixed build; record alert counts and links.
5. If a legacy Slack webhook exists in the lab, remove it only after confirming the current app replaced it.

### Part C — Connect Jira

1. Install/connect Jira Cloud for Slack with an authorized Atlassian account.
2. Run `/jira connect` in the Jira channel; pick `LAB` and filter for high-priority tickets or needed event types.
3. Run `/jira notify` to select Essentials for the tester account; verify DM delivery when assigned a lab ticket.
4. Run `/jira manage` to inspect and modify at least one filter.
5. Create a low-priority ticket, update it, and verify no alert posts to the high-priority-only channel.

### Part D — Cross-Reference Jira, PR, and Noise Assessment

1. Create a branch or PR carrying the right hypothetical Jira key of the lab ticket **while Jira is connected to Bitbucket**.
2. Check that Jira's Development panel links the branch/PR properly and Slack alerts land in the right places.
3. Compare **before/after** configurations across the same set of test events.
4. Confirm no unintended duplicates exist, channels reject excluded events, and critical build failure alerts still arrive.
5. Record operational decisions: each subscription's owner, review process, and response plan if the app loses authorization.

### Report Template

~~~text
Bitbucket workspace / repository: ...
Jira site / space: ...
Slack workspace and permitted channels: ...
Subscription administrator: ...
Bitbucket Slack connection: PASS / FAIL / BLOCKED
Jira Slack connection: PASS / FAIL / BLOCKED
Bitbucket subscription 1: channel / branch / event: ...
Bitbucket subscription 2: channel / branch / event: ...
Jira channel subscription: space / priority / event / JQL if any: ...
Jira personal notify: Essentials / All / Off
Reviewed legacy webhooks/apps: ...
PR created event: Expected / Actual: ...
Pipeline failed/fixed event: Expected / Actual: ...
High-priority Jira event: Expected / Actual: ...
Filtered-out event suppressed: PASS / FAIL / NOT RUN
Unintended duplicate notifications: ... cases
Critical signals lost: Yes / No / Not tested
Privacy / Slack membership: ...
Secure evidence storage location: ...
Response owner and review date: ...
~~~

### Evaluation Criteria

| Criterion | Passes When |
| --- | --- |
| **App distinction** | Clearly understands the two Slack apps and Jira–Bitbucket link are three separate layers. |
| **Accurate configuration** | Bitbucket subscriptions match repo/channel/branch/events; Jira subscriptions match space/priority/events. |
| **Actionable signals** | Clear owner and action exist for PR reviews, failed builds, and key tickets. |
| **Noise reduction** | Removed a low-value or duplicate source and proved it via tests. |
| **Negative test** | Out-of-filter events do not appear in target channel, if tested cleanly. |
| **Security** | Channels and apps are approved; no repo/ticket/secret leaks beyond scope. |
| **Operations** | Has procedures for when apps lose tokens, legacy webhooks duplicate alerts, or owners change. |

## 16. Key Takeaways

- **Bitbucket Cloud for Slack** delivers repository, PR, Pipeline, build, tag, and deployment signals; **Jira Cloud for Slack** delivers work item signals and supports filtered DMs/channels.
- Configuring **Bitbucket ↔ Jira** links issue keys across branches/commits/PRs, yet **does not automatically deduplicate** Slack alerts from the two apps.
- For Bitbucket, choose **channel subscription + event type + branch/pattern/repository scope**; for Jira, use **`/jira connect`**, **`/jira manage`**, **`/jira notify`** alongside priority, event, and JQL filters where supported.
- The most effective noise reduction is **filtering at the source**, disabling unactionable events, and safely removing verified duplicate legacy/webhook configs.
- Slack channels **distribute metadata/content** without automatically preserving repository or ticket view permissions; always vet recipients and sensitive data.
- **PR approved ≠ PR merged ≠ deploy succeeded**; green builds do not replace code review or merge checks.
- Measure effectiveness by **actionable alerts, caught incidents, duplicate counts, and missed signals** — not merely fewer messages.

## Official Reference Documentation

- [Atlassian — Integrate Bitbucket Cloud with Slack](https://support.atlassian.com/bitbucket-cloud/docs/integrate-bitbucket-cloud-with-slack/)
- [Atlassian — Integrate Slack with Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/integrate-slack-with-pipelines/)
- [Atlassian — Integrate Jira Cloud and Slack](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-for-slack/)
- [Atlassian — Get Jira notifications in Slack](https://support.atlassian.com/jira-software-cloud/docs/get-jira-notifications-in-slack/)
- [Atlassian — Use Jira Cloud with Bitbucket](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/)
- [Atlassian — Reference work items in your development spaces](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/)
- [Atlassian — Connect Jira Cloud to Bitbucket](https://support.atlassian.com/jira-cloud-administration/docs/connect-jira-cloud-to-bitbucket/)
- [Atlassian — Troubleshooting Slack notification settings update error in Bitbucket](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-slack-notification-settings-update-error-in-bitbucket/)
- [Atlassian — Slack integration problems in Jira Cloud](https://support.atlassian.com/jira/kb/unable-to-integrate-slack-with-jira-project/)

# Configuring Notifications, Watching Objects, and Interface Preferences

## 1. Lesson Objectives

In Bitbucket Cloud, development teams often handle multiple repositories, pull requests (PRs), Bitbucket Pipelines runs, and code review comments simultaneously. Without sensible notification settings, you may miss review requests or build results; conversely, watching every activity across every repository quickly overwhelms your inbox.

After this lesson, you will be able to:

- Distinguish between Bitbucket's notification center, email notifications, and watch status.
- Enable or disable in-app and email notifications as needed.
- Watch repositories, PRs, and related activities; unwatch them when no longer needed.
- Choose an appropriate notification scope for commits, PRs, Pipelines, and other objects.
- Customize light/dark theme, language, keyboard shortcuts, and console messages.
- Troubleshoot missing or excessive notifications without missing critical team events.

> **Scope:** This lesson covers Bitbucket Cloud at `https://bitbucket.org`. Item names or button locations may change across UI updates. Bitbucket Data Center has its own notification configuration mechanism; consult version-appropriate documentation if your organization self-hosts Data Center.

## 2. Understanding Three Concepts: Notifications, Email, and Watching

Notifications in Bitbucket come from multiple sources. Understanding each source helps you know where to check and how to adjust them.

| Concept | Content | Where to View or Configure |
| --- | --- | --- |
| **Notification center** | Activities directly involving you, especially PR activities such as comments, change requests, approvals, merges, added reviewers, and mentions. | Bell icon on the Bitbucket navigation bar. |
| **Email notifications** | Emails about account activity and objects you are watching, depending on enabled event types. | Primary email of your Atlassian account and Personal Bitbucket settings → Notifications. |
| **Watch / Unwatch** | Subscribing to or unsubscribing from updates on an object such as a repository or PR. | Repository page, PR page, and Notifications section in Personal Bitbucket settings. |
| **Interface preferences** | How Bitbucket displays and responds in your browser. | Profile menu and Personal Bitbucket settings. |

### 2.1. Notification Center

Select the **Notifications** icon (bell) in the top navigation bar to open the notification center. Bitbucket can display notifications when someone:

- Comments on a pull request.
- Requests changes on or approves a pull request.
- Merges or declines a pull request.
- Adds a reviewer to a pull request.
- Mentions you in a PR description or comment.
- Nudges reviewers on a PR if the nudge feature is enabled.

This center focuses on activities directly relevant to you. Emails triggered because you are watching a PR do not necessarily appear in the notification center. Therefore, if you are monitoring a repository or pipeline, check your email and corresponding watch status rather than relying solely on the bell icon.

You can toggle **Only show unread** to view only unread notifications. Click the dot beside an item to mark it as read; select **Mark all as read** to mark all current notifications as read. Marking as read does not delete notifications. Items in the notification center are automatically removed from the list after 30 days; older emails may still remain in your inbox.

### 2.2. Email Notifications

Email notifications are sent to the **primary email address** of your Atlassian account. If your account has multiple email aliases, Bitbucket notifications still go to the primary email, not automatically to every alias.

Emails can notify you about repositories, PRs, commits, issues/work items, snippets, or Pipelines depending on watched objects and enabled event types. Some watches are set automatically by Bitbucket, such as:

- Repositories you create.
- Pull requests you create.
- Work items or pull requests you comment on.

You can unwatch an object to reduce emails, though you should not assume unwatching blocks every notification. For example, notifications when someone mentions you in a comment or when your repository/workspace access changes may still be sent.

## 3. Enabling and Configuring Personal Notifications

### Step 1 — Open Personal Bitbucket Settings

1. Log in to the right Atlassian account.
2. In the navigation bar, select the **Settings** (gear) icon.
3. Select **Personal Bitbucket settings**.
4. Under **General**, open **Notifications**.

These are personal settings for your account. Your changes do not alter notification settings for other members or workspace policies.

### Step 2 — Enable In-App Notifications

On the **Notifications** page, check the status of in-app notifications. Select **Enable in-app notifications** to turn them on, or **Disable in-app notifications** to turn them off as needed.

When enabled, you can open the bell in the navigation bar to read activities involving you. Use **Only show unread** when focusing on new items. Disable that filter when you want to review already-read notifications.

### Step 3 — Enable Email Notifications

On the same **Notifications** page, select **Enable email notifications** to receive emails or **Disable email notifications** if you do not want Bitbucket emails under this setting.

When email is disabled, detailed **Email me about** options become unavailable. When email is enabled, verify the primary email on your Atlassian account and select the activity types you genuinely need to track.

**Recommendation:** Use the notification center for items requiring direct response such as reviews and mentions; use email for repositories or pipelines you are responsible for monitoring. If your team has email-based incident response rules, keep mandatory notification types enabled per operational procedures.

## 4. Watching Repositories and Pull Requests

### 4.1. Watching a Repository

Watching a repository is appropriate when you need to know about notable changes in a codebase—for instance, the repository of a service you actively support or are on call for.

1. Open the target repository in the workspace.
2. Open the repository action menu (usually the **…** button near the header).
3. Select **Watch repository** if displayed.
4. If the UI provides **Manage Notifications**, open it to pick specific activity types to receive, such as commits, pull requests, Pipelines, or issues.
5. Verify watch status under Notifications in Personal Bitbucket settings or directly on the repository.

Menu labels and notification types may vary by UI, enabled features, and repository type. Select the exact repository before watching; do not bulk-watch repositories if you are only responsible for one service.

### 4.2. Watching a Specific Pull Request

You can watch a PR when assigned as a reviewer, monitoring an important change, or waiting for the author to address feedback.

1. Open the pull request you want to watch.
2. Open the PR's **…** menu.
3. Select **Watch** to subscribe or **Unwatch** to stop watching if already enabled.
4. When you need to review watched PRs, open the **Pull requests** list and use the **I'm watching** filter if available in your workspace UI.

To stop receiving updates on a completed PR, open that PR and select **Unwatch**. This is useful once a PR is merged or outside your scope of work.

### 4.3. Managing Your Watched Objects List

In **Personal Bitbucket settings → Notifications**, inspect watched object groups and use **Manage** when that option appears. Unwatch repositories or objects that are no longer relevant.

For pull requests, the reliable way to manage watches is to open the specific PR and use **… → Watch/Unwatch**. Do not rely on a consolidated watched-PRs management page in Personal settings, as that centralized UI has changed; the **I'm watching** filter in the PR list can help find those PRs again.

### 4.4. Choosing the Right Watch Scope

| Need | Suggested Configuration |
| --- | --- |
| Developer on a service | Watch the service's repository; enable needed update types such as PRs or commits. |
| Assigned to review a change | Watch the specific PR during review and unwatch once updates are no longer needed. |
| Responsible for CI monitoring | Enable Pipelines notifications on the repository or watch a specific build if the UI provides a bell icon. |
| Only need updates on a few tasks | Watch specific work items/PRs rather than watching every repository in the workspace. |
| Moved to another team or service | Review your watched list and remove old objects. |

Watching is a subscription to updates, not an access permission grant. You still need appropriate repository permissions to view source code, PRs, or pipelines.

## 5. Monitoring Bitbucket Pipelines Notifications

In development or operations roles, build status can be as critical as PR updates. Bitbucket Cloud lets you manage Pipelines notifications at the repository or specific build level, depending on UI and configuration.

**Monitoring repository Pipelines activity:**

1. Open the repository.
2. Open the **…** action menu and select **Manage Notifications** if available.
3. Enable the **Pipelines** notification type.
4. Save or confirm changes if prompted by the UI.

**Watching a specific build:** Open the corresponding build/run page and select the bell icon if present to enable notifications for that run.

Choose the scope based on actual responsibility. Someone owning CI for a service may need repository-wide build notifications; someone reviewing a single PR usually only needs to monitor the build status tied to that PR. Pipelines notifications alert you to build outcomes, but do not replace reading logs, diagnosing root causes, and satisfying merge checks.

## 6. Customizing the Bitbucket Interface

The options below primarily affect the experience of the currently logged-in account.

### 6.1. Choosing Light or Dark Theme

1. Select **Your profile** in the top-right corner of the navigation bar.
2. Select **Theme**.
3. Choose one of the modes:

| Mode | Appearance |
| --- | --- |
| **Light** | Light background, dark text; usually the default. |
| **Dark** | Dark background, light text. |
| **Match browser** | Follows the theme set in your browser; if the browser has no theme set, Bitbucket uses the default. |

Theme only changes how the UI looks for your account. It does not alter source code, repository permissions, branch configurations, pipelines, or your teammates' UI.

### 6.2. Choosing Profile Language

1. Open **Settings → Personal Bitbucket settings**.
2. Locate **Bitbucket profile settings**.
3. Choose your desired **Language**.
4. Select **Update** to save.

Parts of Bitbucket may not be fully translated, so you may still see English labels or content after selecting another language. Display language does not affect branch names, commits, PR contents, or pipeline configurations.

### 6.3. Enabling or Disabling Keyboard Shortcuts

In **Personal Bitbucket settings**, under **Preferences**, there is an **Enable keyboard shortcuts** option. Keep it checked if you regularly use shortcuts for quick navigation; uncheck it if shortcuts conflict with your browser or assistive tools. Select **Update** to save.

When using shortcuts, make sure your cursor is not inside a text input field if the intended action is page-level. If actions trigger unexpectedly while typing comments or PR descriptions, check this setting.

### 6.4. Console Messages Option

In the same **Preferences** section, **Enable console messages** controls whether non-urgent Bitbucket messages appear in your browser console. Uncheck it if you do not want those messages printed in the console; select **Update** to save.

Console messages are not email notifications or notification center alerts. When troubleshooting UI or integration issues, an administrator or support engineer may ask you to open Developer Tools to inspect errors; never share cookies, tokens, auth headers, or confidential data from the console.

## 7. Sample Setup Workflow for a Development Team Member

**Scenario:** An works on the backend team and is responsible for the `api-service` repository. An frequently reviews team PRs, monitors service Pipelines results, and prefers a dark interface.

1. An opens Personal Bitbucket settings and confirms email notifications are enabled, with the primary email set to their work address.
2. An keeps the notification center active for direct PR activities such as mentions, comments, and review requests.
3. An opens the `api-service` repository, enables watch, and picks the update types needed for their role.
4. When assigned to review the `feature/cache` PR, An opens that PR and selects **… → Watch** to follow PR updates.
5. An enables Pipelines notifications for the repository or specific builds being tracked.
6. After the PR is merged and no longer needs tracking, An selects **… → Unwatch** on the PR.
7. An selects **Dark** in the profile menu and keeps keyboard shortcuts enabled if used regularly.
8. An periodically reviews watched repositories to drop projects that have been handed over.

**Expected outcome:** An receives signals on work-relevant activities, knows where to check both direct and email notifications, reduces noise, and has an interface tailored to their workflow.

## 8. Troubleshooting Notification and UI Issues

| Symptom | Possible Cause | How to Check and Fix |
| --- | --- | --- |
| Not receiving emails on new repository commits | Email notifications disabled; repository not watched; commit event type not selected. | Open Personal settings → Notifications, enable email, verify repository watch status and notification scope. |
| Received email, but no matching item under the bell | Email was generated by watching; notification center primarily shows direct PR activities. | Check email and watched objects; do not rely solely on the notification center. |
| Watched PR missing from list | PR not watched or viewing another workspace. | Open the right workspace, use **I'm watching** filter if available; open the PR and check **… → Watch/Unwatch**. |
| Receiving too many emails | Watching an entire repository or irrelevant objects; notification scope too broad. | Use Manage Notifications to narrow event types; unwatch completed repositories/PRs. |
| Still receiving notifications after unwatching | Someone mentioned you, or workspace/repository access changed. | Inspect notification content and event source; account-direct notifications may still be sent. |
| Not receiving emails despite enabling them | Wrong primary email, spam/quarantine filter, Atlassian email settings, or mail system blocking messages. | Check primary email, spam folder, filter rules, and ask mail admins to check mail delivery from Atlassian/Bitbucket. |
| A specific notification email was not delivered | Notification content too large or filtered/blocked by email system. | Check PR/comment size and mail filters; Atlassian documentation notes notification emails over 6 MB may be dropped. |
| Theme not changing as expected | Match browser is selected or browser has no theme configured. | Explicitly select Light/Dark or update your browser theme and reload Bitbucket. |
| Keyboard shortcuts triggering unintentionally | Keyboard shortcuts enabled and colliding with typing actions. | Open Personal settings → Preferences, uncheck Enable keyboard shortcuts, and select Update. |

When reporting issues to an administrator, specify the relevant workspace, repository or PR, expected notification type, timestamp, and current settings state. Never send passwords, cookies, API tokens, or credentials in screenshots and logs.

## 9. Hands-On Exercise

Perform on a test repository or a repository your team has allowed you to watch.

1. Open Personal Bitbucket settings → Notifications. Note the status of in-app notifications and email notifications.
2. Confirm your Atlassian account's primary email is an address you can access.
3. Open an assigned repository and enable watch. If Manage Notifications is available, pick the event types needed for your role.
4. Open an active PR, select **… → Watch**, then check whether the PR appears under the **I'm watching** filter.
5. Open your profile menu and select **Dark** or **Match browser**.
6. Open Personal Bitbucket settings → Preferences, check keyboard shortcuts and console messages; save if modified.
7. Return to Notifications and unwatch the test PR if you no longer need updates.

**Self-Check Questions**

1. How do the notification center and email notifications differ?
2. Why might you receive an email about a repository without seeing that event in the notification center?
3. When should you watch an entire repository versus only a single PR?
4. If you are not receiving pipeline emails, which settings should you inspect?
5. Does Dark theme change your teammates' UI or repository configurations?
6. Why does unwatching not guarantee you will stop receiving all account-related notifications?

## 10. Completion Checklist

- [ ] I can distinguish between the notification center, email notifications, and watch status.
- [ ] I know how to enable/disable in-app and email notifications in Personal Bitbucket settings.
- [ ] I have verified the primary email of my Atlassian account.
- [ ] I know how to watch/unwatch specific repositories and PRs.
- [ ] I understand how to choose notification scopes for commits, PRs, Pipelines, and other objects.
- [ ] I know how to filter unread notifications and mark items as read.
- [ ] I have chosen an appropriate theme and know where to change language, keyboard shortcuts, and console messages.
- [ ] I know how to check spam/quarantine and provide the required details when reporting notification issues.

Once complete, you can monitor repository and PR activity aligned with your responsibilities. Proper notification settings help the team respond promptly to code reviews, builds, and code changes while keeping collaboration clear as merge checks, Bitbucket Pipelines, webhooks, and runners are adopted.

## Official References

- [View your notifications — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/view-your-notifications/)
- [Manage email notifications for watched objects — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-email-notifications-for-watched-objects/)
- [Unwanted email notifications from an unwatched repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/unwanted-email-notifications-from-an-unwatched-repository/)
- [Email notifications not working in Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/email-notifications-not-working/)
- [Change your theme — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/change-your-theme/)
- [Access your personal settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/access-your-personal-settings/)
- [Manage Bitbucket and account settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-bitbucket-and-account-settings/)

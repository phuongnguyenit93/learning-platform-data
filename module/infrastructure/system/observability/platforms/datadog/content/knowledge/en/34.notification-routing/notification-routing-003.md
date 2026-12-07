# Routing by Team, Service, Environment, and Priority

An accurate alert creates value only when it reaches someone able to act on it. If every notification lands in a shared channel, the on-call team has to triage manually. If each monitor holds its own recipient list, ownership or on-call channel changes easily leave stale delivery paths behind.

Routing in Datadog should tie four decisions together: who owns it, which service is involved, which environment is impacted, and what response level is needed. Team, service, environment, and priority are the input data for those decisions; they need consistent meaning before writing rules.

This lesson guides designing tag contracts, routing matrices, Notification Rules, Team channels, and appropriate On-Call paths. Examples use hypothetical teams and services. The content is a design blueprint to be adapted in an authorized environment; it does not create rules or send notifications to a real destination.

After this lesson, you will be able to:

- Distinguish monitor conditions from notification delivery paths.
- Design `team`, `service`, `env` tags and priority conventions.
- Read notification tagsets and rule scopes accurately.
- Understand how multiple Notification Rules match together.
- Distinguish Team notification channels from On-Call paging.
- Choose meaningful fallbacks when ownership or tags are missing.
- Verify ALERT, WARN, NO DATA, and recovery across the entire routing path.
- Transfer ownership without leaving duplicate or missed delivery paths.

## 1. Separate Four Layers in the Routing Path

```mermaid
flowchart LR
    A["Monitor and group detect condition"] --> B["Notification tagset and state"]
    B --> C["Notification Rules or direct recipients"]
    C --> D["Team channel, integration, or On-Call Team"]
    D --> E["On-call responder and response workflow"]
```

The layers have distinct responsibilities:

| Layer | Question |
| --- | --- |
| Query and evaluation | Which condition triggers on which data? |
| Metadata and grouping | Which service, env, and team does the alert belong to? |
| Notification routing | Which destinations receive this state transition? |
| On-Call or receiving tool | Who gets paged, under which schedule and escalation? |

A `service` line in the body does not set data scope. A `team` tag does not create an on-call schedule. A Slack channel receiving messages does not automatically have someone taking ownership.

The design must connect the layers while knowing which layer to inspect when a notification goes astray.

## 2. Which Decisions Do Team, Service, and Environment Serve?

### 2.1. Team is operational ownership

Team should indicate the team responsible for initial response or owning the monitored resource. Values must be stable and have identifiable maintainers.

Example:

```text
team:billing-platform
team:database-platform
team:network-operations
```

A monitor for `invoice-api` generally needs to go to the team owning the API first. If investigation shows the database is involved, that team coordinates with Database Platform per the runbook. There is no need to send every API alert to every dependency team from the start.

### 2.2. Service is the technical unit to observe

Service should match the service name used by the system and Catalog. Example:

```text
service:invoice-api
service:ledger-worker
service:billing-web
```

A Team may own multiple services. A service may use multiple dependencies, yet a monitor does not need to attach every dependent service to the same key.

The definition of "monitor service" must be clear: the impacted service or the component emitting the metric? For a shared database monitor, the service might be the infrastructure service, while the notification separately explains the relevant workload scope.

### 2.3. Environment determines the response context

A prod failure and a dev failure do not necessarily warrant the same paging behavior. However, staging supporting a major release may require its own agreed response.

Sample convention:

| Tag | Design meaning |
| --- | --- |
| `env:prod` | Serves live production operations |
| `env:staging` | Pre-production environment per organizational policy |
| `env:dev` | Development or internal testing |

Do not use `prod`, `production`, and `prd` simultaneously as if rules automatically treat them as identical. If legacy values exist, you need a mapping and verification plan.

### 2.4. Four axes must lead to action

A policy stating only "prod pages on-call, staging posts to Slack" can be too coarse. You also need ownership, state, priority, and the function the monitor protects.

Do not classify solely by environment name while overlooking a critical internal job or a prod monitor that should not page after hours.

## 3. Priority Differs from Monitor Status

### 3.1. Status indicates condition; priority indicates importance

| Attribute | Example | Meaning |
| --- | --- | --- |
| Monitor status | OK, WARN, ALERT, NO DATA | Outcome and state per monitor rules |
| Monitor priority | P1 through P5 | Importance assigned to the monitor |
| Page urgency | HIGH, LOW, or DYNAMIC | How On-Call notifies the responder |
| Routing tag convention | `routing_priority:p1` | Tag data used by the organization for rule matching |

Datadog supports Monitor Priority P1–P5, with P1 highest. [Notifications — Priority](https://docs.datadoghq.com/monitors/notify/#priority)

A P3 monitor can still ALERT. A P1 monitor can still WARN or go NO DATA. Priority does not change thresholds and does not by itself state current impact severity.

### 3.2. Define priority by response

An illustrative matrix:

| Priority | Team-agreed meaning | Potential response design |
| --- | --- | --- |
| P1 | Critical signal requiring fast response on severe condition | Appropriate On-Call path and escalation |
| P2 | Major risk or significant impact | On-call path per team policy |
| P3 | Needs planned handling | Owning channel and work tracking |
| P4–P5 | Informational, trend, or less urgent level | Low-interruption channel, periodic review |

This is an illustrative convention, not a mandatory definition for every organization. Teams need to write concrete time targets and actions if using these levels.

### 3.3. Distinguish the Priority field from a tag of the same name

Notification Rules match tagsets. If a rule uses a tag representing priority, you must know where that tag comes from and whether it stays in sync with the Priority field.

This lesson uses a distinct tag:

```text
Monitor Priority: P1
Monitor tag: routing_priority:p1
```

`routing_priority` is an example convention, not a field automatically created by Datadog. Both values must be kept consistent if an organization chooses this approach.

If routing directly on Monitor Priority in On-Call or conditional variables, use that layer's syntax. Do not assume changing the Priority field automatically updates custom tags.

### 3.4. Avoid two conflicting priority sources

For example, a monitor with Priority P1 yet `routing_priority:p4` might look critical without taking the expected on-call path.

Ways to control this:

- Choose a primary priority source.
- If a secondary tag is needed, define how it is synchronized.
- Check both when creating and when changing priority.
- Document which field each rule reads.
- Test missing or invalid values.

Do not add a new priority label just for rule convenience without an owner for that data.

## 4. Monitor Tags, Data Tags, and Notification Tagsets

### 4.1. Metadata does not filter data automatically

Monitor tags are managed separately from tags sent by the Agent or integrations. Queries still need accurate data scoping. [Configure Monitors — Add Metadata](https://docs.datadoghq.com/monitors/configuration/#add-metadata)

Example:

```text
Monitor tag: env:prod
Query: still pulls both prod and staging
```

The `env:prod` tag on the monitor does not exclude staging from the query. If used for routing, it can send staging group alerts into the prod path.

### 4.2. Notification tagset combines monitor and group

In a multi alert, Datadog matches rules against the union of monitor tags and the firing group's tags. If the same key has multiple values, all of them are evaluated. [Notification Rules — How Matching Works](https://docs.datadoghq.com/monitors/notify/notification_rules/#how-matching-works)

Example:

```text
Monitor tags:
  team:billing-platform
  managed_by:observability

Firing group:
  service:invoice-api
  env:prod
  region:ap-southeast-1
```

The tagset used by rules holds both fixed ownership and group context. A shared monitor can route differently across groups if data and design support it.

### 4.3. Do not attach a conflicting fixed value to a multi-group monitor

Risky logic example:

```text
Monitor tag: env:prod
Firing group: env:staging
```

The tagset can contain both values. A rule selecting `env:prod` may still match even though the firing group belongs to staging.

If a monitor spans multiple environments, let the group's environment be expressed cleanly and avoid conflicting fixed metadata. Similarly, a monitor covering services of multiple teams should not attach a wrong fixed `team` tag across all groups.

### 4.4. Management tags should follow a separate convention

You can use a management tag such as:

```text
managed_by:observability
```

It helps scope metadata-quality check rules or policies maintained by the observability team.

This tag is only a design example. Do not assign it across all monitors in an organization unless a matching management convention exists.

## 5. Design the Metadata Contract Before Creating Rules

An illustrative contract:

| Field | Required under sample policy | Source and maintainer |
| --- | --- | --- |
| `team` | Identified ownership required | Owning team or appropriate Catalog |
| `service` | Present or in the right group | Service owner |
| `env` | Present or in the right group | Environment convention |
| Priority field | Required for operational monitors | Owning team with review process |
| `routing_priority` | If rules use this tag | Synchronized with Priority field per policy |
| `managed_by` | For monitor set under policy | Observability management team |
| Runbook | Required for critical on-call paths | Primary responder team |

The contract must also specify valid values. A `team` tag that exists yet points to an inactive team does not guarantee ownership.

### 5.1. Services shared across multiple environments

If `invoice-api` has both prod and staging, you can use:

- Separate monitors per environment, with fixed metadata matching the query.
- One monitor grouped by `env/service`, with routing driven by the group.

Both can work. Choose based on query clarity, policy, and configuration maintenance. Do not use a single shared monitor if all the message and routing branches become hard to verify.

### 5.2. Service ownership can change

The Catalog or ownership record must reflect the team currently holding operational responsibility. The repository name or monitor creator is not always the current responder team.

A good service-based rule needs a maintained `service → team` mapping. If that mapping goes stale, a syntactically valid rule still routes to the wrong people.

### 5.3. Check missing data intentionally

Design upfront for these cases:

```text
Missing team.
Service not yet in Catalog.
Team has a name but no notification channel.
Missing env.
routing_priority invalid or mismatched with Priority field.
New group never seen before.
```

Fallbacks must state who is responsible for triaging and fixing metadata, rather than becoming an unmonitored mailbox.

## 6. Notification Rules Match and Merge Recipients

### 6.1. A rule has a scope and recipients

Notification Rules centralize recipient selection by tags and conditions. Datadog recommends using them when managing routing across many monitors. [Notifications — Notification Recipients](https://docs.datadoghq.com/monitors/notify/#notification-recipients)

A rule needs:

- A name clearly stating its purpose.
- Accurate scope.
- Rule owner.
- Recipients or dynamic routing mechanism.
- State conditions if used.
- A way to verify coverage and delivery outcomes.

### 6.2. Scope syntax must match the right layer

Examples:

```text
team:billing-platform AND env:prod
```

```text
team:billing-platform AND service:(invoice-api OR ledger-worker)
```

```text
team:billing-platform AND env:prod AND routing_priority:(p1 OR p2)
```

Notification Rule scopes support `AND`, `OR`, `NOT`, and `key:*` wildcards. Partial wildcards like `service:invoice-*` are not supported at this layer. [Notification Rules — Scope Syntax](https://docs.datadoghq.com/monitors/notify/notification_rules/#configure-the-scope)

Do not copy a valid query from Metrics Explorer, monitor search, or On-Call routing and assume it is valid in Notification Rules.

### 6.3. Multiple matching rules accumulate recipients

Notification Rules are not a "first matching rule wins and skips the rest" chain. If multiple rules match, recipients are combined and deduplicated.

Example:

| Rule | Scope | Illustrative recipients |
| --- | --- | --- |
| R1 | `team:billing-platform` | Billing chat channel |
| R2 | `team:billing-platform AND env:prod AND routing_priority:(p1 OR p2)` | Billing On-Call Team |
| R3 | `team:billing-platform AND service:invoice-api` | Invoice discussion channel |

A notification for `invoice-api/prod/p1` can go to all three destinations. That may be intentional by design, but it should never be a surprise.

### 6.4. Narrow rules do not override broad rules

Adding a rule "staging sends only to chat" does not automatically disable a broad rule sending all Billing notifications to On-Call.

You must adjust the broad rule's scope or redesign the layering. Do not expect display order to create an override mechanism that does not exist.

### 6.5. Different destinations can still notify the same person multiple times

Recipient deduplication avoids duplicating the exact same destination via system logic. However, two distinct destinations can still notify the same person or team.

For example, one rule sends to Datadog On-Call and another sends to an external paging integration that notifies the same on-call responder. Those are two response paths that need to be designed, not a problem solved by recipient-string deduplication alone.

## 7. Sample Routing Matrix

### 7.1. Policy goals

Suppose Billing Platform owns `invoice-api` and `ledger-worker`. The team wants:

- All relevant states for the team's services to have a monitoring channel.
- Prod P1/P2 alerts to have an On-Call path.
- WARN to have a different response level than ALERT per downstream policy.
- Staging/dev not to use the default prod on-call path.
- Missing metadata to be detected and fixed by someone.
- Recovery to reach the destination needed to close the response loop.

### 7.2. Decision matrix

| Ownership | Environment | Policy priority | Designed destination |
| --- | --- | --- | --- |
| Billing Platform | Prod | P1/P2 | Team channel and On-Call Team |
| Billing Platform | Prod | P3–P5 | Team channel, monitored by level |
| Billing Platform | Staging/dev | Normal policy levels | Team channel |
| Not fully identified | Within managed set | Any | Designated metadata triage destination |
| Shared infrastructure service | By scope | Per ownership contract | Primary platform team, coordinating when evidence warrants |

This matrix determines where notifications go. The On-Call Team still needs its own policy for urgency, schedules, and escalations.

NO DATA must be treated as a separate scenario when deciding response levels. Losing a critical signal may require an on-call path; it does not automatically become less urgent just because it is not ALERT.

### 7.3. Sample rule specification

```text
R1 — Billing visibility
Scope:
  managed_by:observability AND team:billing-platform
Recipients:
  Billing Platform Team channel for state transitions to monitor.

R2 — Billing production high-priority lifecycle
Scope:
  managed_by:observability AND team:billing-platform
  AND env:prod AND routing_priority:(p1 OR p2)
Recipients:
  Billing On-Call Team per tested policy,
  including the path receiving states needed to preserve the alert lifecycle.

R3 — Managed monitor metadata gaps
Scope:
  managed_by:observability AND
  (NOT team:* OR NOT service:* OR NOT env:* OR NOT routing_priority:*)
Recipients:
  Owned metadata triage channel.
```

This is a specification to enter into the appropriate UI, not Datadog YAML or JSON API payloads. Destination names do not represent real recipients.

R3 only detects certain missing fields in the tagset. It does not prove the team exists, the service has an owner, or the Priority field stays synced with the tag.

### 7.4. Expected match results

| Notification | Expected matching rules | Destination |
| --- | --- | --- |
| `Billing/prod/invoice-api/p1` | R1, R2 | Team channel and On-Call |
| `Billing/staging/invoice-api/p1` | R1 | Team channel |
| `Billing/prod/ledger-worker/p3` | R1 | Team channel |
| Missing `team` in managed set | R3 if condition met | Metadata triage |
| `Billing/prod/p1` yet missing `service` | R1, R2, R3 | Still gets visibility, while signaling metadata needs fixing |

The last row shows that a missing-data check rule is not an override rule. The team needs to decide whether urgent routing should proceed when a field is missing or whether scopes must be tightened.

### 7.5. Verify conditions with real data

For each row, record monitor tags, group tags, state, and Priority field. Do not look solely at the monitor name or a service tag on a dashboard.

If using a multi-environment monitor, create a test case with a staging group while monitor metadata has no fixed `env:prod`. This is a point to verify before expanding the policy.

## 8. Team Channel, Integration Handle, and On-Call

### 8.1. Same team name, different destination types

| Representation | Role |
| --- | --- |
| `team:billing-platform` | Ownership tag used in data or metadata per design |
| `@team-billing-platform` | Notification destination to the channel configured for the Team |
| `@oncall-billing-platform` | Path creating a Page to the onboarded On-Call Team |
| `@slack-billing-platform` | Specific integration handle if configured |

Do not infer from names alone that all these destinations behave identically.

Datadog Teams can attach a notification channel; mentioning `@team-handle` routes to that channel. [Teams — Notification Channel](https://docs.datadoghq.com/account_management/teams/#send-notifications-to-a-specific-communication-channel)

A `team` tag without a corresponding real Team may only function as a tag. Real Teams, handles, and notification channels must be verified.

### 8.2. A chat channel does not replace an on-call schedule

A channel with many members does not guarantee someone is actively taking ownership. If requirements call for paging, schedules, or escalation, configure the appropriate path.

Teams may use Datadog On-Call or an already integrated tool per organizational process. This lesson does not require migrating all paging systems to a single product.

### 8.3. On-Call mentions need full lifecycle coverage

To create a Page from a monitor, Datadog uses a handle with the `oncall-` prefix. When the monitor recovers, the Page auto-resolves if the recovery notification mentions the corresponding On-Call Team. If the mention is only inside `is_alert`, recovery may not close the Page automatically. [On-Call Pages — Monitors](https://docs.datadoghq.com/incident_response/on-call/pages/#trigger-pages-from-monitors)

This is why routing must check both ALERT and recovery. An alert reaching the right person while recovery takes a different path is still an incomplete design.

### 8.4. Do not use direct individual recipients to simulate long-term ownership

Sending directly to an individual may work in testing or an agreed special case. For long-lived operational monitors, personnel changes easily make recipient settings stale.

Prefer destinations tied to team responsibility and maintained by the team. Then verify who actually receives alerts per downstream schedules and settings.

## 9. Dynamic Routing by Team or Catalog

### 9.1. Dynamic routing differs from manually concatenating handle strings

Notification Rules dynamic routing uses Teams/Catalog configuration to determine channels. Documentation currently notes this feature is in Preview, so availability depends on the account. [Notification Rules — Dynamic Routing](https://docs.datadoghq.com/monitors/notify/notification_rules/#dynamic-routing)

Main options:

| Resolution method | Required data |
| --- | --- |
| Service-based | Service identified and has an owning Team in Catalog |
| Team-based | Team identified and has an appropriate channel |
| Fallback recipients | Destination when mapping or channel cannot be resolved |

Destinations listed in documentation for this mechanism include Slack, email, PagerDuty, and Microsoft Teams. Do not assume all other destinations are derived automatically from the same configuration.

### 9.2. Service-based fits when ownership is maintained in Catalog

Example:

```text
service:invoice-api
→ Catalog identifies owner Billing Platform
→ Team's notification channel
```

When ownership moves to another team, the mapping and channel configuration must be updated. This can reduce the number of static rules to edit, but only works if Catalog holds accurate data.

Do not treat a service existing in telemetry as proof it already has an owner and channel in Catalog.

### 9.3. Team-based fits when the team tag is a clear responsibility source

Example:

```text
team:database-platform
→ Corresponding Team
→ Configured channel
```

If a monitor spans services of multiple teams, a fixed `team` tag may not represent every group. Choose the right ownership source instead of merely picking the easiest configuration option.

### 9.4. Fallback only runs when entering the right mechanism

Suppose a dynamic rule has scope:

```text
managed_by:observability AND env:prod AND service:*
```

A notification with a `service` whose lookup finds no owner can hit the dynamic mechanism's fallback. A notification missing `service` altogether will not match the scope, so it never enters the rule to use its fallback.

Check two layers:

1. Does the notification match the rule?
2. After matching, is a recipient resolved?

These are two different causes of having no recipient.

### 9.5. Configuration audits remain necessary

A routing rule for notifications missing tags does not automatically detect every monitor missing metadata. It only gets a chance to act when a corresponding notification passes through.

Thus, rule R3 in the example does not replace auditing monitor metadata. Teams must still check configurations that have never alerted, new services, and mappings without owners.

## 10. Priority Routing Across Layers

### 10.1. Tag-based Notification Rules

If the organization uses `routing_priority`, the scope can be:

```text
team:billing-platform AND env:prod AND routing_priority:(p1 OR p2)
```

This is a tag match. It requires the tag to hold valid values and be maintained per policy.

Datadog documentation illustrates centralized routing by team, service, env, and priority tags. [Monitor Notification Rules — Tag-driven Routing](https://www.datadoghq.com/blog/monitor-notification-rules/)

Do not use a blog example as proof that every field and tag has the same representation across all layers.

### 10.2. Conditional variables by Priority field

Datadog supports `is_priority` with `P1` through `P5`. It can be used when a monitor or group of monitors needs localized, easily verifiable logic. [Notification Variables](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables)

Illustrative example for a monitor grouped by `env` with one owning team:

```text
Monitor details and evidence go here.

@team-billing-platform

{{#is_exact_match "env.name" "prod"}}
  {{#is_priority 'P1'}}
    @oncall-billing-platform
  {{/is_priority}}
  {{#is_priority 'P2'}}
    @oncall-billing-platform
  {{/is_priority}}
{{/is_exact_match}}
```

The handles are examples to replace with configured destinations. `env` must exist in the monitor's variable context. This snippet reads the Priority field and does not read the `routing_priority` tag.

The On-Call mention is not gated inside `is_alert`, so it can still appear in the recovery branch if conditions remain true. Even so, every relevant state transition must be tested.

### 10.3. Do not mix two mechanisms without reason

If Notification Rules already add the On-Call recipient and the message still contains similar conditional handles, multiple paths to the same team may exist.

Choose where primary policy is managed. Keep local logic only when there is a clear exception, owner, and test coverage. When migrating to centralized rules, audit old handles instead of leaving both active indefinitely.

### 10.4. Priority overrides must be tested end-to-end

Datadog allows overriding priority in notification messages. If used, understand which value it changes and which field or tag downstream routing reads.

Do not assume a message override automatically syncs the custom `routing_priority` tag. The simpler approach is to minimize the number of priority sources requiring synchronization and verify actual notification outcomes.

## 11. On-Call Routing Within a Team

### 11.1. This is a downstream layer

Once a notification is directed to an On-Call Team, that Team can route by priority, tags, monitor status, or support hours.

Unlike Notification Rules which accumulate recipients, On-Call routing is configured per Team and evaluated top-down with a fallback at the end. Syntax uses fields such as `tags.env`, `groups`, `priority`, and `alert_status`. [On-Call Routing Rules](https://docs.datadoghq.com/incident_response/on-call/routing_rules/)

Do not copy a `tags.env:prod` query from this layer into a Notification Rule scope assuming the two syntaxes are equivalent.

### 11.2. Example based on Monitor Priority

An illustrative On-Call condition:

```text
tags.env:prod AND priority:(1 OR 2)
```

At this layer, `priority` uses numbers `1–5` in the documented syntax. That differs from `P1/P2` in conditional variables and from custom tag values `p1/p2`.

Illustrative Team design:

```text
Specific condition:
  Prod, priority 1 or 2
Destination:
  Team's escalation policy
Urgency:
  DYNAMIC or agreed level

Other conditions:
  Per Team policy

Final:
  Fallback to designated escalation policy
```

This specification is not yet an API payload.

### 11.3. Urgency is not Monitor Priority

With dynamic urgency from monitors, WARN can map to low urgency and ALERT to high urgency under On-Call mechanics. [On-Call Pages — Dynamic Urgencies](https://docs.datadoghq.com/incident_response/on-call/pages/#monitors-and-dynamic-urgencies)

Therefore, a P1 monitor does not automatically mean every state notifies responders the same way. The Team needs to verify ALERT, WARN, NO DATA, and recovery behavior under real policy.

Specifically, do not infer how every state maps from display names alone. Use actual notifications/Pages in a test environment to confirm.

### 11.4. Support hours must align with response goals

Support hours can hold notification escalation until the next support window or skip the rule to evaluate the next branch, depending on the option chosen. When a Page is created and when someone is notified immediately are not always the same time.

For signals requiring continuous response, do not apply restrictive support hours out of habit without checking after-hours paths. For signals handled during business hours, policy must state clearly what happens evenings or weekends.

Do not use monitor downtimes to replace all support-hours logic when the goal is to keep observability while using different response paths.

## 12. True Fallbacks vs. Overly Broad Rules

### 12.1. A broad rule is not automatically "only when nobody else receives it"

Example:

```text
Scope: managed_by:observability
Recipient: central-triage
```

In Notification Rules, this rule can match every notification in the managed set and add `central-triage` even when an ownership rule already matched.

If that is intentional visibility, name it clearly. If you want a fallback only when an owner cannot be resolved, you need a mechanism or condition that actually expresses that.

### 12.2. Three distinct types of fallback

| Type | When used | What to verify |
| --- | --- | --- |
| Dynamic routing fallback | Rule matched but could not resolve Team/channel | Destination has an owner and does not mask mapping errors |
| Rule for missing specific tag | Notification lacks a required field | Acts only when a notification fires; does not audit all monitors automatically |
| On-Call fallback | Alert reached Team but matched no specific branch | Final escalation policy can handle it |

Do not call all three "default receiver" and ignore their trigger conditions.

### 12.3. A fallback is not where alerts should stay forever

The triage team needs to:

- Know what was missing that prevented proper assignment.
- Have someone take initial handling responsibility.
- Transfer to the right owner.
- Fix metadata or mappings.
- Confirm the next alert takes the right path.

If alerts for the same service continually land in the fallback, that is a configuration bug to fix, not a stable policy.

## 13. Verifying Coverage and Match Outcomes

### 13.1. Use coverage as a starting point

The Notification Rules page displays scope, coverage, and recipients. Individual monitors have a Recipient Summary showing destinations added by rules; the edit screen can also indicate rules that could match when new groups appear.

Coverage helps identify scope, but it does not replace testing each state and group. A rule currently matching some monitors does not prove every expected service already has complete tags.

### 13.2. Build a test case suite per policy

| Case | Condition | Expected outcome under sample policy |
| --- | --- | --- |
| T1 | `Billing/prod/invoice-api/p1` ALERT | Team channel and On-Call path |
| T2 | `Billing/staging/invoice-api/p1` ALERT | Team channel, no prod path |
| T3 | `Billing/prod/ledger-worker/p3` ALERT | Team channel |
| T4 | `Billing/prod/p1` WARN | Right lifecycle path, urgency per downstream policy |
| T5 | `Billing/prod/p1` NO DATA | Owner of lost signal receives per design |
| T6 | T1 recovers | Page/receiving tool closes the loop properly |
| T7 | Missing `team` | Metadata triage destination or appropriate fallback |
| T8 | Service lacking Catalog owner | Dynamic fallback if rule matched |
| T9 | New group `env:staging` | Not pulled into wrong path by fixed `env:prod` metadata |
| T10 | Priority field P1, tag `p4` | Inconsistency detected prior to use |

Record actual recipients, Page status if applicable, and body rendering. Do not merely mark "message arrived in Slack" for the entire response path.

### 13.3. Verify recovery reaches the right destination

A complete cycle:

```text
OK → ALERT
On-call responder receives the right Page.
On-call responder begins handling.
Monitor transitions to recovery.
Recovery reaches the required path.
Page closes per configuration.
```

If the Page stays open, check the mention in recovery, routing rules, and downstream events. Do not manually resolve and ignore an unfixed routing bug.

### 13.4. Test delivery has real effects

Test notifications can deliver to currently configured recipients. Use test monitors/channels or authorized destinations, and check settings before clicking run test.

Checking delivery paths does not replace checking query/evaluation. Conversely, an accurately evaluating monitor does not guarantee on-call responders were notified.

## 14. Scenario: Staging Accidentally Pages Prod On-Call

### 14.1. Initial configuration

A shared monitor grouped by `env/service`:

```text
Query includes both prod and staging.
Monitor tags include env:prod, team:billing-platform.
Prod high-priority rule sends to On-Call.
```

A staging group ALERTs. The prod on-call responder receives a Page.

### 14.2. Analyze at the right layer

Record:

- What scope does the monitor query have?
- Which `env` does the alerting group have?
- What fixed `env` do monitor tags have?
- Which values are in the final notification tagset?
- Which Notification Rules matched?
- Are there direct handles in the body?

If the tagset contains both `env:prod` and `env:staging`, the prod rule can match because of fixed metadata. This is a scope/metadata contract issue, not a staging threshold that is too low.

### 14.3. Fix the design

Options:

- Split monitors by environment and keep metadata matching the query.
- Or remove conflicting fixed `env`, use proper `env` grouping, and verify multi-environment policy.

Then retest prod, staging, NO DATA, and recovery. Do not just add a staging rule because a narrow rule does not cancel a matching prod rule.

### 14.4. Confirm no old paths remain

Check both Notification Rules and handles in the message. If an On-Call handle still exists directly in the body, staging can continue paging even after rules are fixed.

The effective routing path is the sum of all participating configurations. Fixing one rule is not enough if another recipient source remains.

## 15. Scenario: Transferring a Service to a New Team

### 15.1. Identify where ownership is used

Moving `invoice-api` from Billing Platform to Finance Runtime can involve:

- Catalog owner.
- Team association.
- Monitor `team` tag.
- Static rules by service or team.
- Direct recipients in the body.
- Dynamic routing mapping.
- On-Call Team and escalation.
- Runbooks, dashboards, and notification text.
- External receiving tools.

Do not assume changing one tag updates every place.

### 15.2. Make a verifiable change

Prepare a before/after matrix:

| Item | Before | After |
| --- | --- | --- |
| Owner | Billing Platform | Finance Runtime |
| Monitoring channel | Billing channel | Finance Runtime channel |
| On-call path | Billing On-Call | Finance Runtime On-Call |
| Runbook | Old owner | Confirmed by new owner |
| Fallback | Old destination per policy | Appropriate destination after transfer |

If using a co-receiving overlap period, state its purpose and end date clearly. Two teams receiving indefinitely can foster an assumption that "the other team will handle it."

### 15.3. Test both old and new paths

Confirm:

1. Notifications for the service reach the new team.
2. Recovery closes the loop on the path that created the alert.
3. The old team no longer receives Pages outside the agreed overlap period.
4. Fallbacks are not triggered due to incomplete mappings.
5. Content and runbooks name the right owner.
6. Monitors for other services of the old team remain unaffected.

Changing ownership changes operational behavior, so outcomes must be observed on concrete cases.

## 16. Diagnosing Routing Failures

| Symptom | First check |
| --- | --- |
| No recipients | Does any rule match the tagset; do recipients resolve? |
| Wrong team | `team/service` mapping, group tags, and monitor tags |
| Staging pages prod on-call | Fixed `env`, broad rule, direct handle |
| Multiple teams paged together | Multiple matching rules, multiple integrations, or broad fallback |
| Priority changed but routing did not | Does the rule read Priority field or custom tag? |
| Chat arrives but no Page | Team channel destination differs from On-Call handle |
| Page does not close on recovery | Does recovery mention the right On-Call Team? |
| New group goes to wrong path | Rules that could match, new group tags, missing values |
| Only some services miss delivery | Missing Catalog owner or notification channel |
| Triage receives every alert | Broad rule adding recipients instead of true fallback |
| After-hours not paging as expected | Support hours, hold/skip, and downstream fallback |
| Still paging old team after transfer | Old handles, overlapping rules, Catalog, or receiving tool |

When investigating, anchor on one specific notification. Record monitor, group, time, tagset, matching rules, and final recipients.

Do not edit multiple layers at once before knowing which delivery path produced the result.

## 17. Rolling Out Policy Scope by Scope

### Step 1: Pick a monitor set with clear ownership

Start with one team and a few services that have complete metadata. There is no need to roll out a broad org-wide policy before validating conventions.

### Step 2: Standardize and document the contract

Define `team`, `service`, `env`, Priority source, and how secondary tags are represented if used. Document exceptions for multi-group monitors or shared infrastructure.

### Step 3: Write the matrix before rules

Each row must state recipients and expected lifecycle. If it does not yet answer where NO DATA or recovery goes, the policy is not ready to build complete rules.

### Step 4: Configure and verify scope

Compare scope, coverage, Recipient Summary, and existing handles. Determine whether multiple matching rules are intentional or redundant.

### Step 5: Test against the test suite

Use the defined environments, priorities, and states. Confirm delivery, urgency, and downstream cycle closure.

### Step 6: Phase out old configuration gradually

Document where primary routing is managed. Remove or adjust old paths after the new paths are verified per team process.

### Step 7: Monitor exceptions

Watch alerts hitting fallback, new services, ownership changes, and inconsistent priorities. Each exception needs someone to fix the data or policy.

Do not treat reducing message count as the only goal. You need to know critical alerts still reach the right person at the right time.

## 18. Practice Exercises

### Part A: Design a tag contract

Choose two hypothetical teams and three hypothetical services. Record:

- Which service belongs to which team.
- Valid environments.
- Priority field.
- Whether `routing_priority` is used.
- Whether monitors track one env or group across multiple envs.
- Who maintains mappings and fallbacks.

Identify one monitor where attaching a fixed `team` would be wrong for some groups.

### Part B: Compute rule match results

Given rules:

```text
A: team:billing-platform → Billing Channel
B: team:billing-platform AND env:prod → Billing On-Call
C: service:invoice-api → Invoice Channel
```

Notification has `team:billing-platform`, `env:prod`, `service:invoice-api`.

1. Which rules match?
2. Which destinations receive it?
3. If a staging rule is added, does it cancel B's result?
4. If prod P3 should not go to On-Call, where must policy be edited?

A, B, and C all match. The new rule does not override already-matching rules. Scope and downstream layers must align with the desired matrix.

### Part C: Distinguish Priority

A monitor has Priority field `P1` and tag `routing_priority:p4`.

1. What does conditional `is_priority 'P1'` read?
2. Does rule scope `routing_priority:(p1 OR p2)` read the same field?
3. Which representation does On-Call `priority:(1 OR 2)` use?
4. What check design helps detect discrepancies?

Clearly record each layer's priority source instead of just saying "priority is P1."

### Part D: Fallback

Design for three cases:

- Notification completely lacks a `service` tag.
- Has `service`, but Catalog has no owner yet.
- Reached On-Call Team, yet matched no specific branch.

Explain why one single fallback does not automatically cover all three layers.

### Part E: Lifecycle check

In an authorized test environment, build a table for ALERT, WARN, NO DATA, and recovery:

```text
Monitor/group:
Tagset:
Priority field:
Matching rules:
Recipients:
Chat destination:
Page destination:
Urgency if applicable:
Recovery outcome:
Exceptions:
```

Do not use alerts to production on-call responders as a surprise test.

### Part F: Ownership transfer

A service changes teams. List every place to check and write expected before/after outcomes. Add a test case ensuring remaining services of the old team are not mistakenly transferred.

## 19. Self-Check Questions

1. How do `team`, `service`, and `env` differ in routing meaning?
2. Why does an `env:prod` monitor tag not automatically filter prod data?
3. What does a notification tagset contain in a multi alert?
4. If a monitor tag and a group tag share the same key with different values, what risk arises?
5. Do Notification Rules stop after the first matching rule?
6. Why does a staging rule not override an overly broad prod rule?
7. How do Priority field, priority tag, and Page urgency differ?
8. How does a Team notification channel differ from an On-Call Team?
9. Why must recovery follow the same path that created the Page?
10. Does dynamic routing fallback help when a notification fails to match rule scope?
11. Does a broad catch-all rule really only catch unrouted notifications?
12. When transferring ownership, which concrete outcomes must be verified?

Verifiable routing requires clear metadata, accurate scope, and a complete notification lifecycle. When team, service, environment, and priority are maintained consistently, every alert has a reliable path to the responsible party without relying on someone happening to read a shared channel.

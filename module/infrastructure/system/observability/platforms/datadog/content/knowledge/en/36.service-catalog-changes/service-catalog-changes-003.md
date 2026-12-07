# Attaching owning teams, repositories, documentation, and on-call information

When a service experiences errors or rising latency, investigators need to know quickly who is responsible, where the code lives, which troubleshooting guide is still valid, and how to reach the on-call responder. Catalog is useful when it connects that information to the exact service being observed.

This lesson belongs to the **Catalog and changes** chapter, guiding how to add ownership, repositories, documentation, and on-call information for entities in Datadog Catalog. The services, teams, addresses, and URLs below are self-constructed for a lab; `example.com` URLs are placeholders, not verified resources. This article does not itself modify Catalog, connect repositories, create on-call schedules, or send real Pages.

## 1. Designing Catalog around operator questions

An entry should help answer four groups of questions:

| Information | Question to answer | Value during incident handling |
|---|---|---|
| Owner | Which team is responsible for the service? | Find intake point and change decision-makers |
| Repository | Where do related code/configs live? | Find components, history, and maintainers |
| Documentation | How does the service work, and where to start investigating? | Understand architecture, runbooks, and verification steps |
| On-call info | Who/which team responds right now and via what mechanism? | Connect investigation with operational handoff |

Catalog centralizes ownership and operational references alongside observability context; see [Datadog Catalog](https://docs.datadoghq.com/internal_developer_portal/software_catalog/).

The links can be visualized as follows:

```mermaid
flowchart TD
    S[Service entity] --> T[Owning team]
    S --> R[Repository and code location]
    S --> D[Documentation and runbooks]
    S --> O[On-call info and intake path]
    S --> M[Metrics, logs, traces context]
```

The diagram describes informational relationships; it does not assert every arrow is configured or accessible. A URL being present only proves metadata holds a reference; content, permissions, and actual usability must be checked.

The goal is not adding as many links as possible. Choose clear entry points maintained by owners that help newcomers reach the right place when action is needed.

## 2. Identifying the right entity before attaching information

The right owner on the wrong entity still misdirects an investigation. Before editing metadata, confirm the organization/site, kind, entity name, and actual service emitting telemetry.

To automatically link an entity with telemetry, Datadog requires the name in the definition to match the data's primary identifier exactly; for most services, that is the `service` tag. See [Set Up Catalog — Create entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/#create-entities).

Lab example:

```text
Kind: service
Entity name: checkout-lab
Confirmed telemetry service tag: checkout-lab
Expected owning team: checkout-operations-lab
```

If telemetry uses `checkout-api` while the definition creates `checkout-lab`, do not assume two entries will automatically merge just because their descriptions are similar. Reconcile data sources and decide service identity first.

The human-readable display name can differ from the identifier name. Use `displayName` to clarify purpose when the schema supports it; avoid changing the identifier just to make a title look nicer without knowing how other references are affected.

A service may also serve multiple environments. Verify the existing entity model before adding environment suffixes to the name. The example in this lesson intentionally uses a separate lab service; it is not a rule that every organization must create separate entities per `env`.

## 3. Linking owner to a real Datadog Team

Ownership should lead to an actual Team with appropriate membership and responsibility. Per [Define ownership for Catalog entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/ownership/), you can open the entity, choose **Edit in UI**, set **Owner**, add **Additional owners** if needed, then **Save Entry**. In configuration files, the owner handle must match an existing Team.

Before attaching `checkout-operations-lab`, verify:

- It is genuinely the Team responsible for the service, not just one with a similar name.
- The Team has managers/membership that are still accurate.
- The team knows the goal and has an intake mechanism for related work.
- There is a coordination point when issues lie in the platform or a dependency.

Prefer one primary owner with clear accountability; use additional owners when real supporting roles exist. For example, checkout owns business behavior while platform supports collection infrastructure. Do not add every team just to avoid determining who makes the final decision.

The person who created the entry or committed the file is not automatically the long-term operational owner. When that person leaves the group, the service still needs a maintaining team and working contact path.

Free-form `team:...` tags and owner links to a Team should not be treated as equivalent just because the text looks alike. Check that the UI resolves the right Team and displays the intended relationship, rather than only looking at strings in YAML.

## 4. Distinguishing owner, contact, and on-call responder

Three concepts may be related yet answer different questions:

| Concept | Meaning |
|---|---|
| Primary owner | Team responsible for the service and metadata |
| Contact | Communication channel or reference address |
| Additional owner | Involved team with a described role |
| On-call person/team | Response target per schedule and policy at a specific time |

A crowded Slack channel is not automatically an on-call schedule. A group email read during business hours does not automatically meet urgent after-hours needs. Nor does an additional owner labeled `operator` automatically create an escalation policy.

In the v3 model, `metadata.contacts` describes contacts and `metadata.additionalOwners` describes additional owners per schema. See [Datadog v3 metadata schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json).

Responsibility descriptions can follow a lab example:

```text
Primary owner: checkout-operations-lab.
Infrastructure partner team: platform-lab.
Routine contact: lab group email.
Urgent path: lab paging team/schedule configured under a separate process.
Out of scope: production paging does not belong to this practice exercise.
```

Do not hardcode one individual's name as permanent on-call information if the team uses a rotating schedule. Dynamic information should point to the live schedule source, while Catalog holds the service → team/on-call source relationship to look up.

## 5. Attaching repositories to the right component

Repository links should lead to the code or configuration actually related to the service. A generic GitHub organization page or an archived repository will not help an on-call engineer find the right component.

For each link, choose a meaningful name:

| Expected link | Clear name in lab |
|---|---|
| Source code | `Source — checkout component` |
| Deployment configuration | `Deployment config — checkout lab` |
| Infrastructure resources | `Infrastructure config — checkout lab` |

If a single repository holds multiple services, link to the relevant directory instead of only the root directory. If the service's code spans multiple repositories, list the needed sources and their roles rather than attaching one random repository and assuming everything is mapped.

A repository link in metadata is a reference entry point. Datadog Source Code Integration has its own setup to connect telemetry with source and code context features; see [Source Code Integration](https://docs.datadoghq.com/source_code/). Pasting a URL into Catalog does not automatically grant repo read permissions or complete source code mapping.

A link to the current branch helps find maintained code, yet does not prove the running version was built from that branch. When investigating a specific release, you also need the version/commit or appropriate artifact and deployment provenance.

For private repositories, verify responders have access to the needed parts. Do not switch a repository to public merely so a link from Catalog opens.

## 6. Attaching documentation by task to perform

There are at least three useful types of documentation that do not replace one another:

| Document | Helps the reader |
|---|---|
| Overview/architecture | Understand the service, dependencies, and data flow |
| Runbook | Verify symptoms, gather evidence, and execute appropriate remediation steps |
| Change/operations guide | Understand releases, configuration, checks, and handoffs |

A lab entry can pick a few key links: architecture, a latency/error investigation runbook, and an intake procedure page. Name them to reflect their content instead of creating multiple links all named “Docs”.

A runbook should specify data-reading steps and conditions to check before intervening. Do not turn a document labeled runbook into a default instruction to restart the service or delete data before knowing the cause.

When attaching links, check:

- Does the document match the current service/environment and architecture?
- Who maintains the content, and do service changes trigger documentation updates?
- Can an on-call engineer with appropriate permissions open it?
- Do sample dashboards/queries in the doc have understandable scopes and time ranges?
- Is there any content or credential that should not appear in shared documentation?

A syntactically valid URL does not prove the content is still accurate. A reachable page describing a replaced service can still waste time during an incident.

## 7. Attaching on-call info to an active, effective source

On-call information must answer “which team/person takes over right now?” and “via what path?”. Do not store only a schedule snapshot or the name of someone who was once on call.

If using Datadog On-Call, Teams are the unit receiving Pages, and schedules/escalations determine the right member. An existing Team does not automatically mean it is onboarded to On-Call; see [Onboard a Team](https://docs.datadoghq.com/incident_response/on-call/teams/).

Reconcile these layers:

| Layer | What to verify |
|---|---|
| Service owner | Entity points to the right responsible team |
| Schedule source | Schedule belongs to the right team/service and is actively maintained |
| Time | Timezone, shift window, and assigned responder match the moment |
| Escalation | Forwarding path when no one acknowledges responsibility |
| Contact methods | Responder has appropriate contact methods configured |
| Alert routing | Monitor/incident actually sends to the required team or paging service |

A link `On-call — checkout lab` can be a good entry point to the chosen schedule source, yet a link does not create schedules, contact methods, or escalations. Nor should you infer that every member of the owner Team is currently on call.

To send a Page from a monitor to Datadog On-Call, use the configured team handle mechanism, such as `@oncall-<team-handle>`; see [Pages — Trigger Pages from monitors](https://docs.datadoghq.com/incident_response/on-call/pages/#trigger-pages-from-monitors). That is a routing action separate from declaring the Catalog owner.

Ownership may be referenced by configured policies/routing. Therefore, changing owner requires checking actual effects on work intake, rather than treating it as always just changing a display name. Conversely, do not assume pasting a schedule link makes every monitor automatically page the right people.

## 8. Distinguishing reference links from on-call integrations

A URL in `metadata.links` lets readers open a resource. An appropriate integration can help Catalog pull dynamic context from an external system per established connections.

Datadog provides a PagerDuty integration to enrich Catalog services with information such as who is on call and related incidents; display requires setting up the integration and mapping the right external service. See [Internal Developer Portal — Integrations](https://docs.datadoghq.com/internal_developer_portal/integrations/).

In schema v3, a PagerDuty configuration snippet looks like:

```yaml
integrations:
  pagerduty:
    serviceURL: https://example.com/pagerduty/service-directory/PLAB
```

The URL above is a placeholder illustrating the field location, not an existing PagerDuty service. In real use, replace it with the Service Directory URL of the right service with proper connection configuration. `serviceURL` is the v3 field name per the [PagerDuty v3 schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/integration_pagerduty.schema.json).

Never put API keys, integration keys, or webhook secrets into `serviceURL`, `contacts`, or description. Catalog definitions hold metadata references; credentials for connecting systems must follow the environment's integration/secret management mechanism.

Also separate retrieving on-call status from triggering an incident. Simply seeing a PagerDuty service on Catalog does not prove a monitor's notification handle was chosen properly. Verify routing according to the workflow of the tool in use.

If the organization uses another tool, choose a supported method and corresponding schema. Do not invent field names or add a guessed integration block simply because the product name sounds plausible.

## 9. Lab v3 entity template

The example below brings together the four information types of this lesson. Teams must be replaced with confirmed real handles; all `example.com` URLs and emails are hypothetical values, neither registered nor verified.

```yaml
apiVersion: v3
kind: service
metadata:
  name: checkout-lab
  displayName: Checkout Lab
  description: Checkout service for observability practice labs.
  owner: checkout-operations-lab
  additionalOwners:
    - name: platform-lab
      type: operator
  contacts:
    - name: Checkout lab team email
      type: email
      contact: checkout-lab@example.com
  links:
    - name: Source — checkout component
      type: repo
      url: https://example.com/repos/commerce-platform/tree/main/services/checkout
    - name: Checkout lab architecture
      type: doc
      url: https://example.com/docs/checkout-lab/architecture
    - name: Checkout lab investigation runbook
      type: runbook
      url: https://example.com/docs/checkout-lab/runbook
    - name: Checkout lab on-call schedule
      type: other
      url: https://example.com/oncall/checkout-lab
  tags:
    - service:checkout-lab
    - env:lab
```

The `owner`, `additionalOwners`, `contacts`, and `links` fields in the example sit in v3 metadata. Reference [Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/) and [v3 metadata schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json).

`type: operator` describes the additional owner's role in the example; it does not grant permissions or create an on-call schedule. The schedule link uses `type: other` to represent a reference, not to mimic native paging configuration.

Not every service must have an additional owner. Omit unnecessary parts if only one team is responsible and no real supporting role exists. Conversely, when multiple teams are involved, keep the primary owner clear so investigators do not have to guess who takes intake first.

This example file has not been imported. The name `checkout-lab` is only right once lab telemetry identity and entity model have been confirmed as described earlier.

## 10. Do not mix fields across schema versions

Datadog also supports different definition versions. Before editing an existing file, read its schema version and check the active import mechanism/site. Upgrading schema is not mandatory just to add one link if the environment manages another suitable version.

Some illustrative differences between v2.2 and v3:

| Information | v2.2 | v3 |
|---|---|---|
| Version | `schema-version: v2.2` | `apiVersion: v3` |
| Entity kind | Schema's service model | `kind: service` |
| Service name | `dd-service` | `metadata.name` |
| Owner | `team` | `metadata.owner` |
| Contacts/links | At root per schema | Inside `metadata` |
| PagerDuty service URL | `integrations.pagerduty.service-url` | `integrations.pagerduty.serviceURL` |

Compare versions and official examples in [Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/) and [Migrate Your Service Definitions to v3](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/v3_migration/).

The table lists only fields relevant to this lesson, not a full entity migration guide. Other legacy schemas have their own specifics; do not assume every v2.x PagerDuty structure matches v2.2.

A YAML-parseable file does not prove schema validity or correct service mapping. Both validation and post-import readback are needed when practice is permitted.

In the UI, you can search for Teams by name/handle and view UI-supported reference formats. When writing YAML, follow the fields/values required by the schema and active team model; do not copy a display prefix arbitrarily into a field just because you saw that string on another screen.

## 11. Monorepos require distinguishing repo links from code mapping

If `commerce-platform` contains multiple services, a repo link helps readers open the folder. When you need to map code paths to a service for supported features, v3 provides `datadog.codeLocations` with a repository URL and glob paths.

Illustrative snippet to add to the lab entity:

```yaml
datadog:
  codeLocations:
    - repositoryURL: https://example.com/repos/commerce-platform.git
      paths:
        - services/checkout/**
        - libraries/checkout-contract/**
```

This is a placeholder and fragment that must be placed properly inside a valid definition; it has not been imported. Compare with [codeLocations in Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/) and [code locations v3 schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/datadog_code_locations.schema.json).

Choose paths based on the component's actual code. Overly broad globs may attribute another service's changes to checkout; overly narrow globs may miss relevant shared libraries. Which features a mapping serves also depends on each feature's capabilities and settings.

Do not treat `CODEOWNERS`, repository owner, and Catalog owner as one automatically synced source in every organization. A code ownership file may state who reviews a path, while the service-operating team has different responsibilities. If using an integration to infer ownership, verify the mapping and final owner.

A repo link also does not grant Datadog permission to scan the entire repository. Source code integration and user permissions must be managed separately according to required scope.

## 12. Choosing an authoritative source to prevent metadata overwrites

Catalog definitions can be managed via UI, source code integration, or automation. When stored in a repository, Datadog supports names like `service.datadog.yaml` and `entity.datadog.yaml` per the configured import flow. See [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/).

Documentation also warns that updating the same service via both source code integration and the API can cause unintended overwrites. Therefore, the team must know which place manages each field and which update path is recognized.

Lab model example:

| Information | Hypothetical authoritative source |
|---|---|
| Team membership | Identity/Teams source per organizational process |
| Service owner and links | Definition managed by the team |
| Documentation | Documentation store with content owners |
| On-call schedule | Selected operational on-call tool |
| Alert routing | Monitors/rules and separate paging configuration |

This is an example division of responsibilities, not a requirement that every field live in Git. The key point is avoiding multiple parties editing one attribute without knowing which source will reapply later.

If an urgent UI edit is needed in a synced environment, record how to bring valid changes back to the authoritative source. Seeing the screen display correctly upon saving does not prove the next sync will preserve it.

When a Team is managed via an identity system, editing membership may have to happen in that source rather than the Datadog UI. Check the team's management status in [Team Management](https://docs.datadoghq.com/account_management/teams/manage/).

## 13. Workflow for adding metadata in a permitted environment

Use this workflow after identifying the authoritative source and practice scope:

1. Find the right entity by kind/name and telemetry context.
2. Confirm the real owner Team, repo, documentation, and on-call source with responsible parties.
3. Choose the right editing path: UI or the managing definition/automation.
4. Fill in fields per the active schema, preserving other meaningful metadata.
5. Inspect validation/warnings and check before saving/importing.
6. After saving, reopen the entity and compare the displayed result with intended data.
7. Record evidence, maintaining owner, and unverified parts.

In the UI, Datadog provides workflows to create/edit metadata, switch between YAML/JSON views, and flag invalid data; saving requires appropriate Catalog Write permissions. See [Create Entities — Through the Datadog UI](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/#through-the-datadog-ui).

If only adding information to an existing service, do not create a similar-looking entry just to avoid finding the right resource. First check the identity and source of the current entry.

With repository sources, committing the file and Catalog receiving the new version are two separate milestones. Verify the sync result rather than only looking at the file diff. Without permission to view the source or entity, record that limitation instead of claiming import succeeded.

When inherited metadata or multiple enrichment sources exist, understand where the displayed value comes from. Do not edit one file and conclude the platform ignored the change if another source still manages that value.

## 14. Four-level check: schema, reference, content, and usability

An entry can pass at the first level yet fail to be useful at the last:

| Check level | Example questions |
|---|---|
| Schema | Are fields in the right place, type, and version? |
| Reference | Does owner resolve to a real Team; do repo/links point to the right resources? |
| Content | Does documentation still describe the current service and procedures? |
| Usability | Can responders open resources and find the right intake path? |

Schema validation does not prove a URL has accurate content or that an owner has accepted responsibility. A properly typed Team string also does not prove it matches the intended target.

For GitHub ingestion, Datadog instructs checking error events using this filter in Event Management:

```text
source:software_catalog status:error
```

See [Create Entities — Integration validation](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/#integration-validation). This is a reference query, not executed in this lesson. Select the matching timeframe and entry; seeing no errors in an inappropriate window is not by itself proof that everything updated.

After metadata is ingested, read back each group:

- Owner: right Team and clear roles for additional teams.
- Repository: right repo/component, clear maintaining source, and relationship to code mapping if needed.
- Documentation: links open with appropriate permissions, content has a maintainer.
- On-call info: leads to the right schedule/team/paging service, distinguishing what is only a reference.

Checking on-call info does not require triggering a Page or sending a test email. If the lab includes delivery testing, perform it according to the assigned target and scope; record that result separately from metadata being saved.

## 15. Managing permissions and shared content

Related permissions do not automatically transfer to one another:

| Permission/capability | Does not automatically guarantee |
|---|---|
| Edit Catalog entry | Permission to change Team membership, repos, or on-call schedules |
| Read Catalog | Ability to open private repos or restricted documentation |
| Being service owner | Full edit rights across all related systems |
| Being a Team member | Currently being on shift or paged by all notifications |
| Integration having valid credentials | Readers having permission to view all data the integration can supply |

If the organization uses Teams to manage access/routing, ownership may participate in those policies. Check effective policies rather than inferring from an owner name or link.

When an on-call engineer cannot open documentation, seek appropriate read scope through existing processes or use documentation scoped down to the target purpose. Do not make internal resources public just to make a Catalog link openable.

In metadata, use links to secret-management locations instead of copying secrets. Avoid personal emails, phone numbers, or unnecessary sensitive details when team/on-call sources already provide managed contact methods.

Descriptions and contacts may appear across multiple screens or workflows. Choose content that valid Catalog viewers are permitted to see; source document permissions do not automatically protect text copied into a description.

Do not create extra Teams or sync every identity group just so an entry has an owner. Start from actual operational teams, confirmed responsibilities, and owned membership sources.

## 16. Handoff when a service, repository, or team changes

Metadata often drifts after normal changes: service renames, repo splits/merges, team transfers, or on-call tool changes. Attaching update steps to those change processes helps reduce stale links and owners.

Example lab service transferring from `checkout-operations-lab` to `commerce-operations-lab`:

| Element | What needs handoff |
|---|---|
| Primary owner | New team confirms responsibility and correct handle |
| Additional owners | Keep/remove collaborating teams per current roles |
| Contacts | Active channels/emails; remove unintended old contacts |
| Repository | Links and code paths after moving/splitting components |
| Documentation | Content, maintainer, and read permissions |
| On-call | Schedule source, paging service, and related routing |
| Definition source | Update canonical source so the next sync does not revert to old values |
| Other references | Monitors, SLOs, dashboards, or tools relying on owner/service mapping |

Changing the Team owner does not automatically transfer history, permissions, or open Pages across teams/tools. If work is currently in progress, hand over the assignee and context through the separate incident process.

Repo renames may be redirected by the provider, yet redirects should not be relied upon as a long-term plan for all links and code mappings. Verify URLs/paths, branches, and integrations are updated to the proper target.

Service renames also impact telemetry identity. Changing only `metadata.name` while sources still emit the old service tag can break intended relationships. Plan name and reference updates together rather than changing text in one place.

With metadata inheritance systems, check values after handoff on related child entities. A system-level or team-level change can affect more entries than the single service open on screen.

## 17. Illustrative scenario: from latency to someone who can act

Suppose a lab on-call engineer sees checkout latency rising and opens the corresponding service in Datadog. This is a self-constructed scenario, not an active incident.

A useful Catalog entry supports this sequence:

1. Confirm the entity matches the right service/environment under investigation.
2. Find owner `checkout-operations-lab` and see the platform partner team if needed.
3. Open the latency investigation runbook and review the right metric/log/trace checks.
4. From the repo link or code mapping, locate the component and relevant changes.
5. Open the live on-call source to identify the intake path per lab procedures.
6. Hand off context and evidence to the right team if it falls outside the investigator's scope.

Catalog defects can break the sequence at different points:

| Symptom | What to check |
|---|---|
| Owner is a disbanded team | Who took over the service after reorganization and which metadata source is stale? |
| Repo opens but points to wrong component | Identity/mapping and actual code location |
| Runbook describes an old architecture | Document owner and un-updated changes |
| On-call link is only an image from last month | Dynamic schedule source and responsible maintainer |
| On-call box exists but alert routing is still wrong | Separate display mapping from monitor/rule and paging configuration |
| Edited UI yet reverted the next day | Authoritative definition/sync source overwriting it |
| One person can open the doc, another on-call responder cannot | Permissions of each identity and linked resource |

A wrong link or owner is a defect to fix, not by itself the cause of latency. Continue distinguishing system-investigation data from data that helps find people/documentation; both are necessary for effective handling.

If no definite owner can be found, record the gap and follow the organization's existing general escalation path. Do not randomly assign a team whose name resembles the service just to make the entry look complete.

## 18. Practice exercise with a lab service

The goal is to complete a verifiable metadata record. You can do the design portion using v3 examples if you do not yet have account update permissions; there is no need to send a Page or install an integration to demonstrate understanding of the structure.

### Step 1: identify identity and authoritative source

Record kind/name, telemetry identifier, organization/site, and active schema. Confirm whether the existing entry is managed via UI, repository, or automation.

If unknown, leave that part as unverified. Do not create another entry just to bypass an old source.

### Step 2: map the four information groups

```text
Primary owner Team:
Additional owners and roles if any:
Routine contact:
Repository/component:
Architecture documentation:
Investigation runbook:
On-call schedule/team/service source:
Where paging path is configured, if any:
```

Use permitted lab Teams and resources. For hypothetical design parts, keep placeholders clear; do not report sample URLs as live working links.

### Step 3: draft the definition per the right schema

Use the v3 template if the environment supports and has adopted v3. If using v2.2, follow the corresponding v2.2 schema or plan migration separately; do not mix fields from two versions.

Only add `codeLocations` or integration blocks when there is a concrete target and mapping. Do not add unused sections just to make the YAML look like a complete internet example.

### Step 4: verify within exercise scope

If permitted to import/update, perform it at the right authoritative source and read back Catalog. Compare owner, contacts, links, and schema warnings. If read-only, inspect existing configuration and draft proposed changes; state clearly they are not applied.

Attempt to open resources using the intended identity with appropriate permissions. Inspect schedules and mappings; keep Page/delivery testing as a separate step only when part of the assigned exercise.

### Step 5: hand off results accurately

Separate conclusions:

- Whether the definition was drafted or accepted by Catalog.
- Whether the Team is truly linked or only a hypothetical handle.
- To what degree URLs are syntactically valid, openable, and content-verified.
- Whether on-call info is a link, integration context, or verified routing.
- Whether authoritative source and maintaining owner are clear or still missing.

The exercise deliverable is an entry/record that helps others find the right team, code, guides, and on-call source. Error-free YAML alone is not enough to declare the entire operational process ready.

## 19. Catalog entry maintenance record template

The following template can be used for handoff:

```text
Entity kind/name / telemetry identifier / site:
Schema and managing definition source:
Primary owner Team and verification evidence:
Additional owners, roles, and coordination scope:
Routine contact and channel maintainer:
Repository/component and purpose of each link:
Code mapping/glob if any; active features using it:
Architecture/runbook documentation and content owner:
On-call schedule source, paging team/service, and relevant timezone:
Where on-call mapping and routing are configured:
Read/write permissions required for users:
Schema check, readback, and link/content milestones:
Delivery/intake parts verified or unverified:
Recent changes and references potentially impacted:
Conditions requiring review when service, team, repo, or schedule changes:
Responsible person and remaining gaps:
```

Keep reference info sufficient for use without putting tokens or sensitive data into the record. When a detail is unverified, state the exact limitation and whom to coordinate with.

Owner, repository, documentation, and on-call info form the bridge between observational signals and the ability to act. Attaching them to the right entity, checking real relationships, and maintaining them alongside the change lifecycle turns Datadog Catalog into a useful entry point for investigating and operating services.

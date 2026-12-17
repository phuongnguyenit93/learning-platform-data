# Tracking Product Changes, APIs, and Deprecation Notices in Bitbucket Cloud

Bitbucket Cloud is a SaaS service: Atlassian can update the UI, permissions, Git endpoints, REST APIs, webhook/Forge events, Bitbucket Pipelines, and authentication mechanisms without teams **choosing when to upgrade servers**. If you only discover a change when Git commands, review bots, or pipelines start failing, a deprecation notice turns into a release incident.

This lesson belongs to the **Cloud Governance** chapter of the **COLLABORATION_BITBUCKET** module. Across collaboration workflows involving workspaces, repositories, branches, pull requests (PRs), code reviews, merge checks, Pipelines, webhooks, runners, and security, change management enables teams to proactively identify **which information is authoritative, which components are affected, who owns remediation, and when migration must happen**.

> **Scope and timing:** Bitbucket **Cloud**; does not use Bitbucket Data Center's self-managed upgrade schedule. Historical examples below reflect Atlassian notices reviewed through **15/12/2026**. Newer announcements may revise deadlines or replacements: when acting in practice, always open the **canonical source and latest update** rather than treating tables in documentation as permanent schedules. Team, ticket, and repository names in this lesson are illustrative examples, not real data.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **product release/update**, **API changelog**, **deprecation notice**, **breaking change**, **removal/EOL**, **brownout**, and **operational incident**.
2. Locate Atlassian's official channels for Bitbucket Cloud: product changelog, developer changelog, REST API reference, Community announcements, Support, and Statuspage.
3. Establish intake habits using **RSS, email, or status subscriptions** without confusing incident channels with deprecation channels.
4. Read a notice extracting publication date, effective start date, deadline, scope, integration type, endpoint/credential, and replacement path.
5. Build an inventory of Bitbucket dependencies: Git remotes, OAuth/tokens, REST scripts, webhooks, Forge/Connect apps, Pipelines, runners, and integrations.
6. Prioritize work based on **deadline, environment, disruption potential, user scope, and verification confidence**.
7. Maintain a change register with owners, reference links, target deadlines, test plans, rollouts, rollbacks, and closure evidence.
8. Write contract/compatibility tests for REST APIs and event payloads following the rule: **tolerate additive changes while catching contract breaks**.
9. Analyze 2026 examples: app passwords → API tokens; legacy Code Search API → new API; new SSH hostname; Forge payload and OAuth token claims.
10. Communicate risks to reviewers, admins, and operations teams without treating a green pipeline as proof every integration remains safe.

## 2. Why Cloud Governance Differs from Upgrading a Git Server

With Bitbucket Data Center, organizations decide when to install releases, configure clusters, and upgrade. With **Bitbucket Cloud**, Atlassian rolls out service updates on its own schedule; customers are responsible for **tracking changes and adapting dependent systems**.

| Component | Potential Changes | Who Must Care |
| --- | --- | --- |
| **UI / workspace / repository settings** | Setting menus, permissions, member invite flows, or plan changes. | Workspace admins, repo admins, DevEx. |
| **Git SSH/HTTPS** | Hostnames, protocols, certificates, authentication methods. | Developers, build agents, mirror/backup services. |
| **REST API 2.0** | Replaced endpoints, changed methods/schemas/scopes, pagination. | API integration owners, bots, internal dashboards. |
| **Forge / Connect apps** | Event payloads, scopes, modules, or platform runtimes. | App developers, vendor/Marketplace owners. |
| **Webhooks** | Event names, payload fields, retries/delivery, or signing. | Integration owners, security teams. |
| **Pipelines / runners** | Runtime images, build features, limits, auth, deployment checks. | CI/CD owners, release engineers, security. |
| **Packages / deploy** | Registry features, permissions, artifact policies, release mechanics. | Package owners, SREs, release managers. |
| **Billing / plans** | Feature entitlements, limits, terms. | Workspace owners, procurement, finance. |

Not every update is breaking. Adding an optional JSON property can be backwards-compatible; yet a custom validator configured to “reject any unknown field” will still fail. Thus, impact depends on both **your team's integration design** and the changelog label.

## 3. Which Information Source Answers Which Question?

**Pick the source matching the question**, and cite the canonical link in change records.

| Channel | Official URL | Used to Find |
| --- | --- | --- |
| **Bitbucket Cloud developer changelog** | https://developer.atlassian.com/cloud/bitbucket/changelog/ | **Bitbucket API and Connect API** changes, notices, endpoint migrations, events for app developers. |
| **Atlassian developer changelog** | https://developer.atlassian.com/changelog/ | Cross-product Atlassian platform changes, **Forge**, filters, and RSS. |
| **Bitbucket Cloud REST API reference** | https://developer.atlassian.com/cloud/bitbucket/rest/ | Current contracts: methods/paths, auth, scopes, request/response, pagination. |
| **Bitbucket Cloud Support** | https://support.atlassian.com/bitbucket-cloud/ | Product guides, knowledge bases, Community, **What's new** links. |
| **Atlassian Cloud updates/blog** | https://confluence.atlassian.com/cloud/blog | Cloud experience/feature updates and release note posts. |
| **Bitbucket Community** | https://community.atlassian.com/ | Specific announcements and **updated timelines/FAQs/brownouts** from the Atlassian Team. |
| **Bitbucket Statuspage** | https://bitbucket.status.atlassian.com/ | Incidents, planned maintenance, health of Web/API/Git/Pipelines/Webhooks/Packages. |
| **Developer Statuspage** | https://developer.status.atlassian.com/ | Developer platform components, Forge, APIs, app installations/webhooks. |
| **Atlassian Support ticket** | https://support.atlassian.com/ | Clarifying account/plan-specific cases or conflicting documentation. |

The Bitbucket changelog describes itself as the **canonical source for Bitbucket API and Connect API changes**. However, **Forge platform** items may appear in the broader developer changelog. **Statuspage is not a breaking-changes list**; use it to check outages or maintenance windows at a given point in time.

### Reliability and Recency Hierarchy

1. **Dated official announcements with migration guides**, especially newer updates, take precedence.
2. **Current API reference** defines the supported contract; the changelog explains *why/when* it changed.
3. **Support KBs / Community posts by Atlassian staff** add conditions, workarounds, and revised deadlines.
4. Third-party summaries are hints only; never rely on them alone for deadlines, hostnames, or auth schemes.
5. When docs conflict, record **published date – updated date – link** and ask Atlassian Support if the decision carries major risk.

**Never invent a “standard 3- or 6-month support window”** for all APIs. Follow only schedules stated in notices or linked policies; preview/beta features may follow different rules.

## 4. Understanding Change Labels and Lifecycles

| Term | Practical Meaning | What the Team Must Do |
| --- | --- | --- |
| **Added / Improved** | New feature/field/endpoint. | Evaluate opportunities; run contract tests if strict schemas could break. |
| **Announcement** | Planned or operational notice, possibly before impact begins. | Read “What you need to do” and key dates. |
| **Deprecation notice** | Legacy mechanism announced for retirement/disuse. | Inventory consumers, identify replacements and deadlines. |
| **Breaking change** | Change that can break existing clients. | Test compatibility and build a migration plan. |
| **Brownout** | **Intentional temporary disabling** of a legacy feature to flush out lingering consumers. | Test integrations, check error signatures/codes; do not dismiss as a random outage. |
| **Removed / End of life (EOL)** | Feature/endpoint no longer provided or supported. | Do not expect Atlassian rollbacks; must use replacement. |
| **Preview / Beta** | Experimental capability under separate terms. | Check maturity, scope, and support terms; do not assume GA SLAs. |
| **Incident / maintenance** | Service degradation or maintenance window. | Track Statuspage, handle as point-in-time incident, not a deprecation schedule. |

An announcement can pass through multiple phases:

```mermaid
flowchart LR
    A["Announcement"] --> B["Deprecation notice"]
    B --> C["Migration window"]
    C --> D["Brownout / pilot / warning"]
    D --> E["EOL / removed"]
    B --> F["Updated deadline"]
    F --> C
    A --> G["Added / compatible"]
```

Not every notice passes through all steps. Security issues can force rapid changes, preview APIs can shift quickly, or vendors may extend deadlines following customer feedback.

## 5. Proactive Tracking via RSS, Email, and Review Cadences

### Organizing Notification Feeds

1. Open the **Atlassian developer changelog**.
2. Filter by **Bitbucket REST APIs**, **Forge – Bitbucket**, **Forge Core Platform**, or whichever components your team actually uses.
3. Grab the **RSS feed** attached to the page filter; Atlassian confirms the feed preserves those exact filters.
4. Pipe the feed into an internal tracker/Slack RSS channel or approved ticketing queue rather than relying on one personal inbox.
5. Separately follow the **Bitbucket developer changelog** and Community notices for features in use.
6. Subscribe to **Bitbucket Statuspage** for incidents/maintenance via supported channels (email, Slack/webhook per page options).
7. Assign reviewers for both feeds and admin/billing inbox notices, with backups when owners are away.

**Slack example:** The developer changelog page notes you can use an RSS app with `/feed <FEED URL>`. Never guess a static RSS URL; **copy the feed link generated by the UI after filtering**, subject to organizational app policies.

### Suggested Cadence for a Small Team

| Suggested Cadence | Activity | Deliverable |
| --- | --- | --- |
| Every workday | Triage Breaking/Deprecation notices and immediate-impact alerts. | Urgent ticket with owner/deadline. |
| Weekly | Triage Added/Changed items against integration inventory. | Updated change register. |
| Every sprint | Plan migrations, tests, PRs, and merge checks. | Sprint/epic items with acceptance criteria. |
| Monthly | Audit apps/tokens/API endpoints; check 30–90 day EOL horizon. | Readiness report and unverified dependencies. |
| Before major releases | Review recently effective and upcoming changes. | Release checklist with integration checks. |

This is a **recommended operational workflow**, not an Atlassian mandate. Short-deadline notices require stepping up review frequency.

## 6. Inventory: Knowing What You Depend On

Without an inventory, it is nearly impossible to tell how many systems an API/hostname/auth change affects.

| Dependency Group | Examples | Evidence / Where Managed |
| --- | --- | --- |
| **Git SSH remotes** | `git@bitbucket.org:acme-dev/orders-api.git` | Remotes, mirror configs, Jenkins jobs, build templates. |
| **Git HTTPS auth** | Bots cloning via issued credentials. | Secret managers and service account registries; **never record secret values**. |
| **REST clients** | Scripts fetching PRs, commits, code search, branch restrictions. | Codebases, API inventories, dependency manifests, network logs. |
| **Webhook consumers** | Jira integrations, CI triggers, ticket bots. | Webhook subscriptions, event schemas, receiver logs. |
| **Forge/Connect apps** | Apps reading events, scope claims, merge checks. | App manifests, vendor docs, app owners, deployed versions. |
| **Pipelines YAML** | `bitbucket-pipelines.yml`, pipes, images, caches, deployments. | Repo CI configs and build logs. |
| **Runners / infra** | Self-hosted runners, Git/Java/Docker versions, allowed domains. | Runner registries, host inventories, proxy/firewall configs. |
| **Packages / releases** | Package registry publish/consume and rollback images. | Package refs, release manifests, deployment histories. |
| **User / admin workflows** | Workspace members, groups, 2SV, IP allowlists, billing. | Admin settings, policy docs, access reviews. |

### Sample Inventory for a REST Integration

```yaml
# Illustrative recording model; NOT a Bitbucket configuration file.
integration_id: bb-code-search-report
owner_team: dev-platform
environment: production
bitbucket_surface: REST API 2.0
method: GET
endpoint_template: /2.0/workspaces/{workspace}/search/code
auth_kind: scoped-api-token
secret_location: vault-reference-only
dependent_jobs:
  - nightly-code-index
  - audit-dashboard
fallback: disable-search-widget-not-core-git
contract_test: tests/contract/bitbucket-code-search
last_verified: 2026-10-20
```

`endpoint_template` above is a **legacy endpoint in a historical example**, not an API for new implementations. The inventory keys and values **are team-designed**, not a Bitbucket schema. `secret_location` is purely a **secret manager reference**, holding no tokens.

### Safe Inventory Techniques

- Search for URLs/endpoints/hostnames **within team-owned repositories and configs**, including build scripts and CI templates.
- Consult vendor integration owners; third-party code may live outside your repos.
- Inspect **redacted** proxy/HTTP access logs to spot lingering traffic to legacy endpoints.
- Check all environments (test, staging, production) and infrequent scheduled jobs.
- Never paste token values, private keys, or full `env` dumps into tickets for a “quick check”.
- Explicitly document gaps where evidence is incomplete instead of declaring “zero consumers”.

## 7. Workflow for Handling a Notice from Discovery to Closure

```mermaid
flowchart TD
    A["New notice (link, date, type)"] --> B["Read canonical source & updates"]
    B --> C["Inventory affected systems"]
    C --> D{"Any active consumers?"}
    D -->|"No, with evidence"| E["Mark Not Applicable + review date"]
    D -->|"Yes / unclear"| F["Assign priority + deadline"]
    F --> G["Owner, migration plan, acceptance criteria"]
    G --> H["Implement on branch + PR review"]
    H --> I["Contract/integration tests in sandbox"]
    I --> J{"Pass & rollout plan ready?"}
    J -->|"Not yet"| G
    J -->|"Yes"| K["Deploy under change control"]
    K --> L["Monitor, retire legacy path, audit"]
    L --> M["Close ticket with evidence"]
```

### Eight Mandatory Fields in a Change Ticket

1. **Notice title + canonical URL + published/updated dates**.
2. **Deadline with clear timezone**, distinguishing brownout start from EOL.
3. **Affected surface:** Bitbucket API, Forge event, SSH Git, auth, Pipelines, UI, etc.
4. **Inventory/consumer list:** repositories, apps, pipelines, vendors, environments.
5. **Risk/severity/owner:** business impact and accountable person.
6. **Replacement/changes:** method, endpoint, auth, permissions, payload, or hostname.
7. **Validation/rollout/rollback:** positive/negative tests, PRs, rollout, failure handling.
8. **Closure evidence:** test records on the new version and verification of zero legacy calls.

### Separation of Responsibilities

| Role | Responsibility |
| --- | --- |
| **Cloud / Workspace admin** | Track notices affecting permissions, plans, auth; verify workspace configs. |
| **Platform / DevEx owner** | Maintain API inventories, Pipelines templates, shared tooling, runners. |
| **Integration owner** | Build migrations, test contracts, fix webhooks/REST clients or vendor connectors. |
| **Security owner** | Assess token scopes, secrets, auth/host/TLS risks, audits. |
| **Release / SRE** | Verify staging/production, monitoring, rollouts, service recovery. |
| **Reviewer / approver** | Verify PRs, merge checks, evidence, and permissions before merge/deploy. |

One person may wear multiple hats on small teams, yet **every notice affecting live systems must have a single clear owner**.

## 8. Prioritization and Deadlines

| Suggested Tier | Indicators | Action |
| --- | --- | --- |
| **P0 — Active Outage** | Endpoint removed; Git auth failing; production integration stopped. | Incident response, restore operations, contact Support if needed. |
| **P1 — Imminent Deadline / High Impact** | EOL within current release cycle; critical webhook/CI affected. | Prioritize migration, assign on-call, verify frequently. |
| **P2 — Transition Window Available** | Legacy API still works yet scheduled for retirement; replacement ready. | File ticket, schedule in sprint, test in staging, roll out before brownouts. |
| **P3 — Additive / Optimization** | Added field, optional feature, UI enhancement. | Check strict schemas and record Not Applicable if unaffected. |

These are **illustrative internal conventions**. Never blindly classify every Added item as P3 if a strict existing schema could break a webhook receiver. Conversely, a Removed API can be Not Applicable if inventory proves zero usage.

### A Change Schedule Is Not a Single Date

```text
Announced:          vendor publishes notice
Deprecation starts: new creation restricted, warnings or support adjusted
Brownout begins:    planned temporary outages
End of life:        version/endpoint/credential stops functioning
Internal deadline:  team-set target BEFORE disruption begins
```

**Set internal deadlines ahead of vendor deadlines** to leave room for testing, reviews, rollouts, and unexpected failures. Never wait until EOL day to rotate credentials.

## 9. 2026 Case Study: Retiring Bitbucket App Passwords

This illustrates a **notice with revised deadlines** — showing why change registers must track *last checked*.

### Official Timeline from Dated Announcements

| Milestone | Content | Interpretation |
| --- | --- | --- |
| **09/06/2025** | Atlassian announces plan to transition app passwords to API tokens. | Start migration planning. |
| **09/09/2025** | Creation of **new** app passwords disabled. | New integrations must use replacements. |
| **09/06/2026** | Originally planned disablement date; **19/05/2026 notice (updated 03/06/2026)** details brownout start. | Never repeat old dates as final EOL if an updated notice exists. |
| **09/06–27/07/2026** | App password brownouts: API auth returns **401**, Git HTTPS with app passwords returns **410** during test windows. | Use telemetry to uncover unmigrated consumers. |
| **28/07/2026** | Updated Atlassian Team post confirms **end-of-life/removal of app passwords**. | App-password integrations must move to API tokens. |

**Sources:** [Initial Atlassian announcement (09/06/2025)](https://www.atlassian.com/blog/bitbucket/bitbucket-cloud-transitions-to-api-tokens-enhancing-security-with-app-password-deprecation), [Atlassian Team — brownouts and final schedule (posted 19/05/2026, updated 03/06/2026)](https://community.atlassian.com/forums/discussion/3237429/deprecation-notice-bitbucket-cloud-app-password-brownout-schedule-and-next-steps), [App password support doc](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/).

### Migration Workflow

1. Inventory Git-over-HTTPS clients, scripts, IDEs, automations, and vendor connectors using **legacy app passwords**.
2. Create **scoped Bitbucket API tokens** with expirations per integration guidelines; never share tokens.
3. Verify the new **authentication format**: Git HTTPS and REST may require different username/token or header conventions.
4. Roll out credentials via secret managers/CI secured variables under least privilege.
5. Run Git clone/fetch/push or API contract tests in a sandbox with the new token.
6. Migrate consumers progressively, watching `401`/`403`/`410` responses and redacted logs.
7. Revoke legacy credentials per policy and record owner confirmation dates.

**Never rely on an outdated date simply because one KB hasn't been edited yet.** When a notice and support page conflict, prioritize the **newer official announcement** with explicit schedules; link both in the ticket and verify with Support if needed.

## 10. 2026 Case Study: Bitbucket Cloud Code Search API Replaced

The Bitbucket developer changelog on **26/10/2026** announced legacy Code Search endpoints would enter **brownouts from 03/11/2026** and **shut down permanently on 15/11/2026 at 00:00 UTC**.

### Affected Legacy Endpoints

```http
GET /2.0/users/{user}/search/code
GET /2.0/teams/{team}/search/code
GET /2.0/workspaces/{workspace}/search/code
```

Replacement API cited by Atlassian:

```http
POST /2.0/workspaces/{workspace}/codesearch
```

**More than a URL swap.** The new endpoint uses **HTTP POST** and a **different request format**; clients must follow [Workspaces API — Search code in a workspace](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/#api-workspaces-workspace-codesearch-post) and verify actual responses, schemas, and pagination.

### Status Codes per Notice

During brownouts, legacy endpoints may return **HTTP 410 Gone** alongside a message pointing to the replacement API docs. After removal, they are unsupported. If a system receives 410, do not write infinite retry loops “waiting for the server to recover”: **410 signals intentional removal**, not a transient outage.

### Illustrative Impact Matrix

| Consumer | Uses Legacy Endpoint? | Impact | Action |
| --- | --- | --- | --- |
| Nightly code-indexing bot | Yes | Search results lost; scheduled job fails. | Migrate to POST workspace codesearch. |
| PR dashboard calling only `/pullrequests` | No | Unaffected directly by Code Search notice. | Record **Not applicable** with evidence. |
| Internal extension calling `/teams/{team}/search/code` | Yes | 410/API gone; easily hidden inside a client SDK. | Update SDK/endpoint and request contract. |
| Script scraping Bitbucket Search UI | Unclear | Need to check whether it hits UI or REST endpoint. | Inventory before concluding. |

**Source:** [Bitbucket Cloud developer changelog](https://developer.atlassian.com/cloud/bitbucket/changelog/) — entry 26/10/2026. This example shows an API migration can change **path, method, body, auth scope, and results**; testing solely for HTTP 200 is insufficient.

## 11. 2026 Case Study: Git SSH Hostname Migration

Atlassian announced **Git SSH via `bitbucket.org`** is replaced by **`ssh.bitbucket.org`** to separate HTTPS and SSH traffic. An Atlassian Team post on **12/05/2026**, updated **21/10/2026**, extended the cutover from the earlier **12/11/2026** milestone to **10/12/2026**, alongside brownouts during the extension window.

### Old vs. New Remotes

```text
# Old: SSH traffic targeting bitbucket.org
git@bitbucket.org:acme-dev/orders-api.git

# New: SSH traffic targeting ssh.bitbucket.org
git@ssh.bitbucket.org:acme-dev/orders-api.git

# HTTPS is a separate protocol; not automatically switched to SSH
https://bitbucket.org/acme-dev/orders-api.git
```

### Checking in a Sandbox Repository

```bash
# Read-only.
git remote -v
git config --get remote.origin.url

# If authorized to update the exact remote:
git remote set-url origin git@ssh.bitbucket.org:acme-dev/orders-api.git

# Verify connectivity without modifying source.
git ls-remote origin HEAD
```

`acme-dev/orders-api` is an example, not a live repository. Before bulk-editing remotes, verify **Atlassian's official host keys/fingerprints**, SSH configs, network firewalls, mirror jobs, Jenkins/runners, Git submodules, and CI templates. Never disable `StrictHostKeyChecking` to silence SSH verification errors.

**Sources:** [Atlassian Team — SSH hostname and 21/10/2026 update](https://community.atlassian.com/forums/discussion/3234032/upcoming-change-to-bitbucket-cloud-ssh-access-move-from-bitbucket-org-to-ssh-bitbucket-org), [Bitbucket developer changelog — 28/10/2026](https://developer.atlassian.com/cloud/bitbucket/changelog/).

## 12. 2026 Case Study: Additive Changes to Forge Event Payloads

Bitbucket's **15/12/2026** changelog recorded **added fields** on certain Forge events:

- `actor.displayName` — actor's display name in supported events.
- `workspace.slug` — workspace slug in certain repo push/PR events.

This is an **additive change**, retaining prior fields and described by Atlassian as backwards-compatible. Nevertheless, receivers enforcing **strict schemas** or JSON decoders rejecting unknown attributes can break.

### Common Pitfall

```text
Live payload:    { ..., "actor": { ..., "displayName": "..." } }
Strict validator: allows only old keys → rejects event
Impact:          webhook/Forge handler fails despite Added label
```

### Correct Handling

1. Check if the app subscribes to any of the updated events.
2. If parsers only read required keys, **no code change** may be needed.
3. If using JSON Schema `additionalProperties: false` or strict decoders, update schemas where new fields appear.
4. Continue validating **event origin/signatures** per mechanism, event type, and required fields.
5. Test with pre/post payloads in a sandbox; never strip all validation just to bypass strict-schema errors.

**Source:** [Bitbucket Cloud developer changelog — 15/12/2026](https://developer.atlassian.com/cloud/bitbucket/changelog/). Lesson: an **Added** label alone does not prove “zero impact” across all consumers.

## 13. 2026 Case Study: OAuth Token Claim Changes

On **10/12/2026**, the Bitbucket developer changelog announced changes to the `scope` claim on **OAuth access tokens** used with Atlassian APIs: tokens may no longer list every permission scope in plaintext claims, shifting part of the permissions into encrypted/opaque claims.

### Anti-Pattern

```text
Wrong: base64-decode the JWT, read the scope claim directly,
       and treat it as the sole source of truth for app permissions.
```

Providers **do not guarantee access token internal formats as a stable contract**. To inspect scopes, use the **public introspection endpoint** or vendor-documented method for that token type rather than parsing JWT layouts directly.

### Impact Checks

- Does your app/SDK parse claims directly for authorization, or merely forward the token to APIs?
- Does the app persist token internals in a DB/cache?
- Does parsing assume specific delimiters, ordering, scope counts, or non-opaque claims?
- Do manifest/API scopes still follow least privilege?
- Can you test in a suitable environment when rollout lacks an exact timestamp?

**Source:** [Bitbucket developer changelog — 10/12/2026](https://developer.atlassian.com/cloud/bitbucket/changelog/). When a vendor says “upcoming” without a fixed deadline, **never invent an EOL date**; record the status and watch subsequent notices.

## 14. Contract Testing Before an API Retires

Safe migration is more than swapping paths. Compare all aspects of an endpoint:

| Check Area | Examples |
| --- | --- |
| **HTTP method/path** | GET → POST, route, and query/body. |
| **Auth** | OAuth, API tokens, service/resource access tokens; required header/username rules. |
| **Scopes / permissions** | API token `read:...:bitbucket` differs from legacy OAuth 2.0 scopes; check API reference. |
| **Input contract** | Request body, encoding, filters, sorting, workspace UUID/slug. |
| **Output contract** | Required fields, optional fields, arrays, errors. |
| **Pagination** | Bitbucket API 2.0 typically returns `values` and `next`; **follow the `next` URL** rather than hand-crafting page URLs. |
| **HTTP statuses** | 401 (auth), 403 (permission), 404 (path/rights), 410 (gone), 429 (rate limit), 5xx. |
| **Data semantics** | Result sets, visibility rules, and paginated data — not merely HTTP 200. |
| **Compatibility** | Do new fields break strict parsers? Do missing fields degrade gracefully? |
| **Performance** | Rate limits, retry/backoff, timeouts, caching, Pipelines runtime. |

### Python Response Validation Example (Illustrative, No Network Calls)

```python
# Response retrieved from an authorized test environment.
def validate_search_response(body: object) -> None:
    assert isinstance(body, dict)
    values = body.get("values")
    assert isinstance(values, list), "missing values array"
    for item in values:
        assert isinstance(item, dict), "result must be object"
        # Require only fields actually consumed by the application;
        # DO NOT reject additional fields in the payload.
    next_url = body.get("next")
    assert next_url is None or isinstance(next_url, str)
```

This checks the **general structure of paginated responses**; it is **not the full schema of the workspace code search API**. Reconcile every endpoint against live sample responses and its pagination behavior.

### Minimum Test Suite

1. **Happy path:** valid response with results.
2. **Empty result:** zero matches, app does not crash.
3. **Pagination:** `next` present, multiple pages, no infinite loops.
4. **Invalid auth / insufficient scope:** 401/403 handled with clear errors and sane retry behavior.
5. **Unknown fields:** parser tolerates additive changes.
6. **Timeouts / rate limits:** bounded retry/backoff avoiding vendor overload.
7. **Old endpoint removed:** test cleanly detects 410/404 without infinite fallback retries.
8. **Security:** never print tokens, sensitive request bodies, or private responses into CI logs.

## 15. Managing Changes Across Pipelines, Webhooks, and Runners

### Pipelines

- Check **images/runtimes**, `bitbucket-pipelines.yml`, pinned pipe versions, services, and resource limits.
- Consult vendors when third-party pipes/actions call legacy APIs whose URLs don't appear verbatim in your repo.
- When changing tokens or hostnames, check **branch, PR, tag, custom scheduled pipelines**, and self-hosted runner steps.
- On PRs, build statuses must reflect the **latest HEAD commit**, not stale green runs.
- Never embed secrets in scripts; use secured variables/secret managers and review edits via PR.

### Webhooks, Forge, and Connect

- Inventory **event types**, receiver URLs, signatures, strict JSON schemas, and retry semantics.
- Bitbucket API/Connect changelogs and the Atlassian developer changelog can report changes at different layers; watch **both** when running Forge/Connect apps.
- Test compatibility on additive payload changes; test installation/authorization on scope changes.
- Delivery errors may stem from localized network incidents rather than API EOLs.
- For Marketplace apps, track both **vendor changelogs and security advisories**.

### Self-Hosted Runners

- Inspect runner **versions/OS/toolchains**, outbound proxies/DNS, Git remotes, and certificate trusts.
- If the SSH hostname changes, update runner hosts and CI templates — not just developer laptops.
- Distinguish **Offline / label-mismatched** runners from API deprecation errors.
- If cloud API authentication changes, inspect the bot's scopes on the host; never grant broad admin rights just to silence 403s.

### Releases and Deployments

- Verify artifact/provenance integrity, image/package registries, and rollback paths before migrating integrations.
- Merging a PR does not mean it is deployed; check Deployments history and live production runtime.
- Once a vendor API hits EOL, **rolling back your own app** to a version calling the legacy API **will not restore the vendor endpoint**. Roll back to a new-API-compatible build/feature flag or disable the affected feature.

## 16. Distinguishing Deprecations from Outages and Brownouts

A pipeline failing at 00:00 UTC on an Atlassian-announced brownout date might be an **EOL test**, or an unrelated incident. Never conclude from timing alone; check **endpoint, HTTP status, response body, logs, and notices**.

| Symptom | Likelihood | Evidence to Distinguish |
| --- | --- | --- |
| `410 Gone` on legacy Code Search during Nov 2026 brownout | Announced deprecation. | URI matches notice list, UTC window, response links to replacement. |
| `401 Unauthorized` after credential change | Expired/wrong token type/scopes; or 2026 app password brownout. | Credential type, timestamp, error text, official notice. |
| `403 Forbidden` on PR API | Missing repo rights, scopes, allowlist, or policy. | Access controls, API docs, detailed response. |
| `429 Too Many Requests` | Rate limit / quota. | Rate-limit headers, retry-after, traffic patterns. |
| `502/503/504` across both old and new APIs | Outage/degradation or proxy/network issue. | Bitbucket Statuspage, vendor incidents, internal logs. |
| Git SSH fails on `bitbucket.org` post-cutover | Legacy hostname config. | Remote URL/SSH config, Atlassian SSH notice, network logs. |
| Forge event parser rejects new `workspace.slug` | Strict JSON schema. | 15/12/2026 changelog and payload type. |
| Pipelines runner Offline | Runner infrastructure. | Runner status, labels, host logs — not API deprecation. |

**Statuspage** offers **email, Slack, or webhook** alerts depending on page options. Never close a migration task just because a vendor “resolved an incident”.

## 17. Rollout Workflow for Risky Changes

### Phase 1 — Design

- Confirm the **current contract** and latest notice; map all consumers.
- Select the migration pattern (dual support, feature flag, adapter layer, SDK upgrade).
- Preserve least-privilege scopes; avoid inflating token permissions.
- Set internal deadlines, owners, and review/security approvals.

### Phase 2 — Build + Test

- Update client code on a feature branch.
- Write contract tests covering the new API, event schemas, and HTTP errors.
- Test in a sandbox/test account with **narrowly scoped test tokens**.
- Run Pipelines, inspect logs/test artifacts, and ensure zero credential leaks.
- Confirm third-party SDKs/dependencies actually invoke the new API.

### Phase 3 — Rollout

- Deploy in waves, canaries, or traffic splits where supported.
- Monitor per-endpoint success/error rates, not merely overall build green status.
- Verify Git/REST/webhooks/runners/deploys in critical environments.
- Keep a rollback plan pointing to a **new-API-capable client** or feature kill-switch if the old API is EOL.
- Update operational docs and inform consuming teams.

### Phase 4 — Closure

- Audit post-deploy logs to confirm zero calls to legacy endpoints.
- Retire deprecated credentials/feature flags once confident.
- Attach build/PR/deployment links, API evidence, and owner sign-off date.
- Close the ticket only after **verifying in the target live environment**, never simply upon “PR merged”.

## 18. Communicating Changes to Bitbucket Teams

Internal advisories should be concise, actionable, sourced, and clearly owned.

### Sample Change Advisory Template

> **Subject:** [Bitbucket Cloud] Action Required: Migrate API/Credential Before [UTC Date].
>
> **Canonical Notice:** [Atlassian URL], published [date], last updated [date].
>
> **What Is Changing:** [endpoint/hostname/credential/event field] will [change/retire].
>
> **Affected Systems:** [repository/CI bot/app/deploy env].
>
> **Owner and Internal Deadline:** [team/person] — [date].
>
> **Required Action:** [update method/path/token, test in staging, submit PR for review].
>
> **Risk If Unmigrated:** [Git failures, HTTP 410s, rejected webhooks, blocked pipeline publishes].
>
> **Completion Evidence:** [tests, PR, pipeline, production metrics].
>
> **Urgent Contact:** [approved operational channel].

Always include **explicit timezones** and mark status as **verified/unverified**. Never distribute URLs embedding secrets or auth headers.

## 19. Common Change Governance Failure Modes

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Nobody sees notice until service breaks. | No subscriptions / no changelog reviewer. | Set up feed/status subscriptions and backup reviewers. |
| Using old deadline despite vendor extension. | Ignored Community/updated notices. | Record source date, last checked, and update register. |
| Assumed “Added” changelog item has zero impact. | Strict-schema client. | Test additive JSON fields; update schemas safely. |
| Looked for EOL on Statuspage and found nothing. | Statuspage tracks operational status only. | Check developer changelog and deprecation notices. |
| Legacy API returns 410, client retries forever. | Client treats Gone like a timeout. | Switch to replacement; stop retrying permanent errors. |
| Fixed developer laptops yet Jenkins SSH fails. | Missed CI/mirrors/runners in inventory. | Inventory by consumer; update templates and host configs. |
| New API token returns 403. | Wrong auth type/scopes/permissions. | Check API reference and policies instead of granting Admin broadly. |
| PR build is green yet production still calls old API. | PR undeployed or separate background job. | Check runtime/Deployments and live logs. |
| Forge app rejects new events. | Validator rejects optional fields. | Relax additive handling while preserving required-field checks. |
| Every 5xx assumed to be a breaking change. | Could be vendor incident or proxy error. | Cross-check Statuspage, traces, API errors, and timestamps. |
| No rollback plan post-EOL. | Confused code rollback with vendor API rollback. | Build disable toggles or fallback to new-API client. |
| Ticket closed right after merge. | Lacks staging/production verification. | Enforce acceptance criteria and post-deploy checks. |

## 20. Hands-on Exercise Based on Three Atlassian Notices

**Fictional scenario:** Team `acme-dev` runs a Code Search bot, a Jenkins Git SSH mirror, a Forge app receiving PR events, and API script accounts. No live systems are modified during this exercise.

### Part A — Analyzing an API Notice

On **26/10/2026**, Atlassian announced legacy Code Search APIs retire on **15/11/2026**.

1. Identify legacy endpoints and the replacement method/path.
2. Draft a minimal inventory record for a bot calling `GET /2.0/workspaces/{workspace}/search/code`.
3. Distinguish a brownout from an outage and interpret HTTP 410.
4. Propose contract tests, PR review, and an internal deadline ahead of brownouts.
5. Write ticket closure criteria requiring production evidence.

### Part B — Tracking Notice Updates

You find an app-password post from 09/06/2025, a Support KB still citing 09/06/2026, and an Atlassian Team update on 03/06/2026 stating EOL **28/07/2026**.

1. Which date fields must the change record store?
2. Which source governs the final deadline and why?
3. When an API call using an app password returns 401 during a brownout, is that an Atlassian outage?
4. How should credential cutover steps be sequenced to minimize risk?
5. Who signs off on revoking app passwords and verifying zero lingering scripts?

### Part C — Compatible Change Breaks an App

A new Forge event adds `actor.displayName` and `workspace.slug`. An app rejects any field outside its old schema.

1. Which changelog label describes this change?
2. How should the parser be updated while retaining security validation?
3. Why wouldn't tests using only historical payloads catch this issue?
4. Does a Successful pipeline prove the event receiver handles the new event?

### Part D — Sample Change Register

| ID | Notice Source | Published / Updated | Effective / EOL | Consumers | Priority | Owner | Status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BB-2026-001 | App passwords | 2025 / 2026 | 28/07/2026 | API scripts, Git bots | P0/P1 depending on date | ... | ... | ... |
| BB-2026-002 | Code Search API | 26/10/2026 | 15/11/2026 | Search bot | P0/P1 depending on date | ... | ... | ... |
| BB-2026-003 | Forge event fields | 15/12/2026 | Additive rollout | Strict parser | P2 if failing | ... | ... | ... |
| BB-2026-004 | Git SSH hostname | 12/05, 21/10 update | 10/12/2026 | Jenkins/mirrors | P0/P1 depending on date | ... | ... | ... |

**Guidance answers:** (A) must switch GET to POST and update request format; 410 is Gone per notice; (B) follow the latest official notice, retain historical versions, and audit bot credentials; (C) accept additive fields while keeping required-key/signature checks; (D) populate owner, link, deadline, and live-environment evidence rather than prematurely marking Done.

## 21. Cloud Governance and Migration Checklist

- [ ] At least one primary and one backup owner follow the Bitbucket developer changelog.
- [ ] Filtered Atlassian developer changelog RSS feeds configured for components in use.
- [ ] Separate **Statuspage** subscription active for outages/maintenance.
- [ ] Every notice records canonical URL, published/updated dates, and effective/EOL dates.
- [ ] Inventories exist for Git SSH/HTTPS, APIs, webhooks, Forge/Connect apps, Pipelines, and runners.
- [ ] Audited code/configs, vendor apps, and scheduled jobs beyond default branches.
- [ ] Distinguished product feature updates from deprecations/removals/brownouts.
- [ ] Never assumed a generic deprecation timeline when a notice omits one.
- [ ] Never relied on outdated deadlines after Atlassian published updates.
- [ ] Every impactful change has an owner, risk priority, and internal deadline.
- [ ] Verified new token auth/scopes without leaking credentials.
- [ ] Migrations include contract tests for method/path/body/schema/errors/pagination.
- [ ] Parsers tolerate optional/additive fields without dropping mandatory checks.
- [ ] Git/CI/PR checks and production rollout/monitoring in place.
- [ ] For EOL APIs, rollback avoids reverting to clients bound to retired endpoints.
- [ ] Playbook distinguishes vendor outages from planned brownouts.
- [ ] PR and merge checks passed on the exact commit, backed by deployment evidence.
- [ ] Change register logs Not Applicable determinations with evidence.
- [ ] Post-deploy telemetry shows zero traffic to retired APIs/hostnames/credentials.
- [ ] Stakeholders notified and runbooks/evidence stored under appropriate access controls.

## 22. Official Atlassian References

1. [Bitbucket Cloud developer changelog](https://developer.atlassian.com/cloud/bitbucket/changelog/) — source for Bitbucket API/Connect changes, notices, timelines, and migrations; reviewed through 15/12/2026.
2. [Atlassian developer changelog + filtered RSS](https://developer.atlassian.com/changelog/) — Forge/platform notices and filterable RSS feeds.
3. [Bitbucket Cloud REST API reference](https://developer.atlassian.com/cloud/bitbucket/rest/) — endpoints, HTTP methods, auth, scopes, pagination, and schemas.
4. [Bitbucket Cloud support](https://support.atlassian.com/bitbucket-cloud/) — documentation, KBs, What's new, Community, and status links.
5. [Atlassian Cloud updates](https://confluence.atlassian.com/cloud/blog) — feature/product updates blog.
6. [Bitbucket status](https://bitbucket.status.atlassian.com/) — status of Git HTTPS/SSH, API, Pipelines, Webhooks, Packages, maintenance/incidents.
7. [Atlassian developer status](https://developer.status.atlassian.com/) — developer/Forge platform health.
8. [Ways to receive maintenance/incident reports](https://support.atlassian.com/bitbucket-cloud/kb/what-are-the-different-ways-to-get-bitbucket-cloud-maintenance-incident-reports/) — email, Slack, webhooks, and other options.
9. [Initial announcement on Bitbucket app passwords](https://www.atlassian.com/blog/bitbucket/bitbucket-cloud-transitions-to-api-tokens-enhancing-security-with-app-password-deprecation) — 09/06/2025 plan.
10. [App password brownouts and 28/07/2026 EOL update](https://community.atlassian.com/forums/discussion/3237429/deprecation-notice-bitbucket-cloud-app-password-brownout-schedule-and-next-steps) — Atlassian Team.
11. [SSH hostname migration notice and 21/10/2026 update](https://community.atlassian.com/forums/discussion/3234032/upcoming-change-to-bitbucket-cloud-ssh-access-move-from-bitbucket-org-to-ssh-bitbucket-org) — brownouts and 10/12/2026 milestone.
12. [Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/) — comparing OAuth and integration scopes; verify per-endpoint docs.
13. [Bitbucket Community](https://community.atlassian.com/) — Atlassian Team posts and updated FAQs.

## Summary

Bitbucket Cloud governance goes beyond configuring repository permissions. Operations teams must **monitor official channels**, distinguish **feature updates, API contracts, deprecations, brownouts, EOLs, and incidents**, maintain an **integration inventory**, and turn every notice into a **tracked ticket with an owner, deadline, test plan, and closure evidence**. The 2026 events demonstrate that deadlines get revised, APIs change methods and bodies, Git hostnames move, and additive JSON fields can trip strict-schema clients. Therefore, always **reconcile the latest announcement against live systems**, ship changes through PR/merge checks, monitor production, and close tasks only once zero dependencies remain on retired mechanisms.

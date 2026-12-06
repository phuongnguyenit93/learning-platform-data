# Defining Ownership, Data Freshness, and Failure Behavior for Integrations

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** DevOps Integrations  
> **Goal:** Design SCM, HR/Identity, CI/CD, cloud, and observability integrations so that every piece of data has an authoritative source, an accountable owner, measurable freshness, and predictable failure behavior. This lesson focuses on Backstage integrations, Catalog entity providers, data synchronization, and keeping the Catalog trustworthy during external system outages.

## 1. DevOps Integrations Must Answer Three Questions

A developer portal is only useful when its information is reliable enough to drive decisions. When integrating GitHub, GitLab, Azure DevOps, LDAP/Entra ID, Kubernetes, cloud platforms, or CI/CD systems, clearly define:

1. **Who owns the data?** Which system is the authoritative source for each field, and which team is responsible when data is wrong?
2. **How fresh is the data?** When did the last successful sync finish, and what is the maximum acceptable lag?
3. **What happens when an integration fails?** Does the portal retain the last known data, flag it as stale, skip failing records, retry, or delete entities?

Without clear answers to these three questions, the Catalog tends to fall into one of two failure modes: showing stale data as if it were still current, or bulk-deleting entities whenever an upstream API becomes temporarily unreachable.

In DEVOPS_BACKSTAGE, the goal is an integration pipeline with clear ownership, observability, and safe recovery. Backstage supplies integrations, entity providers, processors, and the Catalog API; your organization must establish data and operational policies around them.

## 2. Distinguishing SCM Integrations, Authentication, and Catalog Providers

Three concepts are frequently confused:

| Component | Role | Example |
| --- | --- | --- |
| SCM integration | Enables the backend to read or publish data on an SCM host | GitHub, GitLab, Bitbucket |
| Authentication provider | Signs users into Backstage | GitHub OAuth, Microsoft, Okta |
| Catalog entity provider | Syncs entities from external systems into the Software Catalog | GitHub discovery, LDAP provider, custom provider |

Declaring `integrations.github` tells shared utilities like the URL reader or SCM plugins how to access GitHub. Adding an integration alone does not make Backstage scan every repository and import everything into the Catalog. To discover repositories, you must register locations, enable a discovery processor, or install an appropriate entity provider.

Authentication providers handle user login sessions. Integration credentials are used by the backend to read or publish resources. These two flows have different scopes, lifecycles, and principals; never use a user's login token as a shared credential for backend tasks.

Example GitHub integration in root `app-config.yaml`:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
    - host: ghe.example.net
      apiBaseUrl: https://ghe.example.net/api/v3
      rawBaseUrl: https://ghe.example.net/raw
      token: ${GHE_TOKEN}
~~~

Tokens come from environment variables or a secret manager. For GitHub Enterprise, the host in URLs must match the integration config, and both `apiBaseUrl` and `rawBaseUrl` must point to the right instance. Integrations sit at the root because multiple plugins share them.

## 3. Selecting the Authoritative Source for Each Data Type

No single system should own every field in the Catalog. Build a data-source matrix before writing providers.

| Data | Common authoritative source | Representation in Backstage | Operational owner |
| --- | --- | --- | --- |
| Service purpose, lifecycle, and team owner | `catalog-info.yaml` in Git | Component metadata and `spec` | Service engineering team |
| Repository, branch, and SCM host | GitHub/GitLab/Azure DevOps | Source location, annotations, and links | SCM/platform team |
| Users, Groups, and memberships | HR/IdP such as Entra ID, LDAP, or Okta | User, Group, and `memberOf` relations | Identity team |
| Cloud infrastructure and resource inventory | Cloud provider/infrastructure API | Resource entities and links | Cloud/platform team |
| Build, deployment, and runtime status | CI/CD, Kubernetes, observability | Plugin cards, annotations, or dedicated integration data | Workload owner team |
| Technical documentation | Markdown and `mkdocs.yml` in Git | TechDocs entity and annotation | Service engineering team |

Each field should have a single authoritative source. For example, if `spec.owner` is managed in `catalog-info.yaml`, an SCM discovery provider should not overwrite it by guessing from repository names. If Users/Groups originate from HR, repositories should not create duplicate User entities with the same entity reference.

Multiple sources can contribute to the same entity, provided you define which source manages which fields. When an external source merely enriches an entity, use organization-namespaced annotations, `metadata.links`, or a dedicated plugin rather than claiming ownership over the entire entity.

## 4. Distinguishing Catalog Owners from Integration Credentials

In an entity descriptor, `spec.owner` denotes the entity ultimately accountable for the software—usually the development team's Group:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API for payment transaction processing
  annotations:
    github.com/project-slug: acme/payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
~~~

`spec.owner` answers "who is accountable for this service?" It is not a GitHub token, not the account running the provider, and does not grant runtime access permissions. Backstage does not recommend using the owner field as an authorization mechanism for runtime systems.

Provider credentials answer a different question: "what data is the backend permitted to read from GitHub/HR/cloud?" Create a dedicated identity for the backend integration, and scope permissions to actual requirements. Never assign an organization-wide admin token just to read `catalog-info.yaml`.

Owners must reference a User or Group existing in the Catalog. Design the sync order of Users/Groups and Components so owner relations resolve cleanly. When a team renames or merges, update mappings and entity references through a controlled process.

## 5. Managing Credentials and Permission Scopes

For GitHub, tokens reading software components and org data need scopes matching enabled features. GitHub integration docs specify `repo` for reading components in repositories; org data may require additional org/user read permissions. If publishing templates is needed, workflow write scopes may be required. Never grant publish scopes to a credential meant strictly for reading the Catalog.

For large organizations or many repositories, a GitHub App typically offers a clearer authorization model and higher rate limits than a shared Personal Access Token. Installations can be scoped per organization or repository. Check GitHub App permissions, installations, and token rotation against your version's documentation.

Operational principles:

- Use read-only credentials for read-only collators.
- Separate Catalog read credentials from Software Template publish credentials.
- Never commit tokens, private keys, or client secrets to Git.
- Store secrets in a secret manager or managed environment.
- Track expiration, rotation, and responsible owners.
- Never log tokens, authorization headers, or sensitive payloads.
- Restrict allowed target hosts and TLS certificates per organizational policy.
- Before revoking a token, identify all providers and plugins sharing that credential.

When integration configs change, the backend may require a restart or reload depending on app configuration. After rotating a secret, verify an actual read operation rather than just checking that the backend started.

## 6. Understanding the Data Lifecycle from Source to Catalog

The Catalog ingests data through three stages:

~~~mermaid
flowchart LR
  Source["Authoritative source<br/>Git / HR / Cloud"]
  Provider["Entity provider<br/>ingestion"]
  Raw["Unprocessed entity"]
  Process["Policy + processors<br/>validate / enrich"]
  Stitch["Stitching<br/>relations + metadata"]
  Catalog["Catalog API<br/>final entity"]
  UI["Backstage UI / plugins"]

  Source --> Provider --> Raw --> Process --> Stitch --> Catalog --> UI
~~~

- **Ingestion:** an entity provider reads the external source and submits unprocessed entities into the Catalog.
- **Processing:** policies and processors validate, enrich, generate relations, or flag errors.
- **Stitching:** the Catalog merges processing results, errors, and relations into the final entity returned by the API.

An entity does not appear in the Catalog API the instant a provider finishes reading it; it must pass through processing and stitching. Display latency therefore includes source fetch time, provider schedule, processing backlog, and stitching.

If a processor detects an error, the Catalog may retain the last successfully processed version instead of replacing it with a broken one. The entity can still surface error states for operators to investigate. This differs from a provider explicitly removing an entity via a mutation.

## 7. Choosing the Right Mechanism: Provider or Processor?

| Mechanism | When to use | Example |
| --- | --- | --- |
| Entity provider | External system originates entities; needs scheduled or event-driven sync | HR API creating Users/Groups; cloud inventory creating Resources |
| Processor | Entity is already in the Catalog and needs validation, enrichment, or relations | Reading custom locations, validating metadata, adding relations |
| Incremental entity provider | Very large source needing pagination and batched syncing | Hundreds of thousands of resources from cloud inventory |
| Static location | Small descriptor list configured by operators | Core platform locations in `app-config.yaml` |

An entity provider is best when an external system is the authoritative source of entities. Providers can run on a schedule or react to webhooks and control the exact set of entities they own.

Processors run inside the Catalog processing loop. Never place slow per-entity API calls to HR/SCM inside every processing cycle if the data can be synced through a provider. Doing so slows down the entire processing loop and generates bursts of small external requests.

For large sources, incremental providers support paged/burst reads and back-off without loading the entire dataset into memory. Choose the mechanism based on source size, change frequency, and event availability.

## 8. Measuring Data Freshness with Distinct Timestamps

Do not use a single timestamp to interpret all aspects of freshness. Distinguish:

| Timestamp | Meaning |
| --- | --- |
| `sourceUpdatedAt` | When the record changed in the source system |
| `lastFetchStartedAt` | When the provider began its read cycle |
| `lastSuccessfulSyncAt` | When the provider completed a successful sync |
| `lastProcessedAt` | When the entity passed through processing; trackable via separate telemetry |
| `publishedAt` | When an artifact like TechDocs was built/published |

For example, a Git repository may go days without commits. That does not mean the integration is stale if the latest sync just succeeded. Conversely, a provider might run every 10 minutes and fail every time; a regular schedule alone does not prove fresh data.

Backstage does not define a universal freshness field automatically applied to all external providers. Organizations should measure `lastSuccessfulSyncAt`, source data age, processing duration, and error counts via metrics, logs, and dashboards. You can attach custom annotations if source metadata needs to appear on entities, but avoid rewriting every entity on every run purely to bump a timestamp, as that creates unnecessary churn.

## 9. Designing Freshness SLOs and Sync Schedules

Freshness targets should match data criticality. The examples below are illustrative targets, not Backstage defaults:

| Data type | Sample freshness SLO | Mechanism |
| --- | --- | --- |
| Repository/component metadata | Succeeded within 60 minutes | Scheduled SCM provider/discovery |
| Users and Groups from IdP | Succeeded within 2 hours | Scheduled provider or events + reconciliation |
| Cloud inventory | Succeeded within 30 minutes | Paginated provider |
| Deployment status | 5 minutes or faster | Runtime plugin, webhooks, or short polling |
| TechDocs | After each successful docs merge | CI build and publish |

Example schedule config for a custom entity provider:

~~~yaml
catalog:
  providers:
    githubInventory:
      production:
        organization: acme
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 5 }
~~~

Exact configuration depends on the provider's schema. Current Backstage provider scaffolds default to a 30-minute frequency and 3-minute timeout if no schedule is provided; individual providers may define their own schedules. Provider schedules are independent of `catalog.processingInterval`.

Example processing loop configuration:

~~~yaml
catalog:
  processingInterval: { minutes: 10 }
~~~

`processingInterval` is a suggested minimum interval before the Catalog reprocesses an entity; actual intervals can be longer under Catalog load. Setting it too low can exhaust SCM or upstream rate limits. Measure actual load and tune provider frequency, processing interval, and timeouts independently.

## 10. Maintaining Stable Entity Provider Identities

Every provider needs a stable, unique name across restarts. The Catalog uses this name to determine which set of entities the provider owns.

For instance, two providers reading two different GitHub organizations should have distinct identities:

~~~text
github-provider:acme
github-provider:platform
hr-provider:production
cloud-provider:aws-production
~~~

Never generate random provider IDs on startup. If the ID changes, the Catalog treats it as a different provider and fails to manage the previously ingested entity set properly.

In an `EntityProvider` implementation, `getProviderName()` must return a stable, unique ID such as `github-provider:acme`. If a provider runs multiple instances, each instance needs its own ID scoped by host/organization or environment.

For custom entity providers, every entity must include the two source-management annotations:

- `backstage.io/managed-by-location`
- `backstage.io/managed-by-origin-location`

Use the `ANNOTATION_LOCATION` and `ANNOTATION_ORIGIN_LOCATION` constants from `@backstage/catalog-model` to avoid typos. Annotation values should point to a traceable source without containing tokens or secrets.

## 11. Choosing Full Mutation vs. Delta Mutation

Entity providers support two mutation modes:

| Mode | Behavior | Best suited for |
| --- | --- | --- |
| `full` | Replaces the provider's entire bucket of entities with a new snapshot | Sources supporting reliable full-list reads |
| `delta` | Adds/updates and removes specific individual entities | Webhooks/events or sources emitting granular changes |

Example full mutation after successfully reading a complete snapshot:

~~~typescript
await connection.applyMutation({
  type: 'full',
  entities: entities.map(entity => ({
    entity,
    locationKey: 'github-provider:acme',
  })),
});
~~~

Example delta mutation:

~~~typescript
await connection.applyMutation({
  type: 'delta',
  added: newEntities.map(entity => ({
    entity,
    locationKey: 'github-provider:acme',
  })),
  removed: removedEntities.map(entity => ({
    entity,
    locationKey: 'github-provider:acme',
  })),
});
~~~

A `full` mutation replaces the provider's entire bucket. If a source read fails and the code still submits `entities: []`, the Catalog interprets that as a valid empty snapshot and deletes all entities managed by the provider. This is a severe operational failure.

Submit a `full` mutation only after all pages have been fetched, parsed, and validated cleanly. With `delta` mutations, emit only verified events resolved to exact entities. Both modes require a stable `locationKey` so one provider does not hijack entities owned by another.

## 12. Never Confuse Source Errors with Deletions

A provider can detect when entities are removed from a source system. However, distinguish three situations:

1. **Authoritative deletion confirmed:** the record is absent after a complete, successful, authoritative read. You may emit a delta removal or let the full snapshot drop the entity.
2. **Source temporarily unreachable:** timeouts, DNS, TLS, 5xx, or rate limits. Never delete entities.
3. **Credential lost access:** 401/403 or repositories no longer visible. Never assume all repositories/entities were deleted.

Some SCMs return `404` for private resources the token lacks permission to read. Thus, a `404` does not always prove a record was deleted. Check permissions, hosts, and audit logs before issuing remove mutations.

If a source returns an abnormally empty snapshot, compare against expected entity counts and change thresholds. Reject the snapshot if record counts drop precipitously, alert operators, and retain the last successful sync.

## 13. Handling Errors by Type and Recoverability

| Error | Common cause | Recommended behavior |
| --- | --- | --- |
| 400 / invalid input | Bad URL, query, or payload | Stop processing faulty record; log sanitized context; do not retry infinitely |
| 401 Unauthorized | Expired token, wrong secret, or broken credential chain | Check secrets/rotation; re-verify with a single read request |
| 403 Forbidden | Missing scope, repo access, or unapproved installation | Fix permissions; do not continuously retry while rights are unchanged |
| 404 Not Found | Wrong host/path, moved repo, or hidden private resource | Verify source and permissions before treating as deleted |
| 409 Conflict | Duplicate entity reference or ownership collision | Inspect provider ID, entity ref, and `locationKey` |
| 429 Too Many Requests | Rate limit or excessive concurrency | Honor `Retry-After`/reset headers, reduce concurrency, and back off |
| 5xx | Temporary upstream failure | Bounded retries with exponential back-off and jitter |
| Timeout / DNS / TLS | Network, certificate, or slow upstream | Inspect connectivity, timeouts, and circuit breakers |
| Schema/parse error | Source format changed or invalid metadata | Quarantine bad record, alert; never publish a partial snapshot |
| Catalog processing error | Invalid entity, unresolved owner/ref, or processor failure | Inspect entity status and Catalog error events |

Never retry the exact same error indefinitely. Authentication/permission errors require operator configuration fixes; transient errors need bounded retries; schema errors require fixing mappings or source data.

## 14. Retries, Back-off, and Protecting Upstreams

A resilient provider bounds retry counts, wait times, and concurrency. Recommended rules:

- For 429, honor the upstream's `Retry-After` or rate-limit reset header.
- For 5xx and transient network errors, use exponential back-off with jitter.
- Set per-request timeouts and an overall sync-run timeout.
- Cap concurrent requests and page sizes.
- Cache slowly changing metadata when allowed by upstream.
- Trip a circuit breaker during sustained upstream failures to avoid amplifying load.
- While the circuit breaker is open, keep the last snapshot and raise a stale-data alert.
- Mark a sync successful only after the full snapshot is validated and the mutation completes.

Example paged fetch with bounded retries:

~~~typescript
async function fetchPageWithRetry(url: string): Promise<Response> {
  const maxAttempts = 4;

  for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
    const response = await fetch(url);

    if (response.ok) {
      return response;
    }

    const retryable =
      response.status === 429 || response.status >= 500;

    if (!retryable || attempt === maxAttempts) {
      throw new Error('Upstream request failed: ' + response.status);
    }

    const retryAfter = Number(response.headers.get('retry-after'));
    const exponentialDelay = Math.min(1000 * 2 ** (attempt - 1), 30000);
    const delayMs =
      Number.isFinite(retryAfter) && retryAfter > 0
        ? retryAfter * 1000
        : exponentialDelay;

    await new Promise(resolve => setTimeout(resolve, delayMs));
  }

  throw new Error('Unreachable retry state');
}
~~~

This is an abbreviated example. Production code needs jitter, abort signals, logging, total-elapsed bounds, and provider-specific reset header handling. Never retry 401/403 as transient network failures.

## 15. Retaining the Last-Known-Good Snapshot on Provider Failure

A failed sync run should never wipe out prior good data. The safe pattern is to fetch and validate the entire snapshot first, then apply the mutation.

~~~typescript
async function refreshProvider(
  connection: EntityProviderConnection,
  logger: LoggerService,
) {
  try {
    const rawRecords = await fetchAllPages();
    const entities = rawRecords.map(mapAndValidateRecord);

    if (rawRecords.length === 0 && !await confirmSourceIsReallyEmpty()) {
      throw new Error('Unexpected empty snapshot; refusing replacement');
    }

    await connection.applyMutation({
      type: 'full',
      entities: entities.map(entity => ({
        entity,
        locationKey: 'github-provider:acme',
      })),
    });

    logger.info('Provider sync completed', {
      entityCount: entities.length,
    });
  } catch (error) {
    logger.error('Provider sync failed; keeping previous snapshot', error);
    throw error;
  }
}
~~~

This snippet illustrates the pattern. `fetchAllPages`, `mapAndValidateRecord`, and `confirmSourceIsReallyEmpty` represent provider logic; `LoggerService` is injected from backend services. If fetching or validation throws, `applyMutation` is never called, leaving the provider's bucket intact with the previous snapshot.

For large sources, validate each page incrementally while committing the snapshot only once all pages and checkpoints are verified. If incremental per-event updates are needed, use delta mutations and ensure events are authenticated, deduplicated, and ordered properly.

Do not silently drop failing records and submit a partial `full` snapshot. Doing so can cause the Catalog to delete valid entities that the provider temporarily failed to read. If partial success is desired, adopt an explicit policy that preserves errored entities and deletes only upon positive deletion proof from the source.

## 16. Handling Owner, Provider, and Orphan Entity Changes

When an owner leaves, a team renames, or a provider is retired, follow a transition procedure:

- Update Groups/Users from the authoritative Identity source.
- Migrate `spec.owner` on affected entities to the new Group.
- Validate entity references and membership relations.
- Confirm Components no longer reference deleted Groups.
- Record the new accountable team and transition date.

A provider can delete entities it manages via remove mutations. When a provider is removed from configuration, the Catalog by default can automatically remove entities managed by that provider (`orphanProviderStrategy`). To retain entities during a transition, you can set `catalog.orphanProviderStrategy: keep`, paired with a cleanup plan and a new owning source.

An entity orphaned because its parent source no longer discovers or references it behaves differently. The Catalog can attach `backstage.io/orphan: 'true'` and apply `orphanStrategy`. Do not manually delete an entity while an authoritative source still manages it; it will simply reappear on the next sync cycle.

## 17. Observing Freshness and Integration Failures

Do not rely solely on inspecting logs per run. Build dashboards per provider and per source:

| Suggested metric | Meaning |
| --- | --- |
| `provider_sync_last_success_timestamp` | Timestamp of the last successful sync |
| `provider_sync_duration_seconds` | Processing duration per sync run |
| `provider_sync_failures_total` | Total failed sync attempts |
| `provider_records_seen` | Number of records read from source |
| `provider_records_upserted` | Number of entities added or updated |
| `provider_records_removed` | Number of entities deleted |
| `provider_source_age_seconds` | Age of the source data |
| `provider_rate_limit_remaining` | Remaining rate-limit quota if reported by upstream |

These are illustrative custom metric names instrumented by your organization, not all built into Backstage by default.

Alert when:

- No sync has succeeded over several consecutive cycles.
- Data age breaches the freshness SLO.
- Rates of 401/403/429 errors spike.
- Entity deletions spike suddenly.
- Snapshots arrive empty or drop abnormally.
- Provider timeouts or processing backlogs stay elevated.
- Owner Groups fail to resolve or orphan counts rise.

Logs should include provider ID, task/run ID, source host, entity ref, HTTP status, retry count, and duration. Mask tokens, auth headers, private keys, PII payloads, and URLs with secret query parameters.

Catalog errors can be emitted via the Events backend. Operators can subscribe to log, alert, or open tickets. The `@backstage/plugin-catalog-backend-module-logs` module can also log Catalog errors at warn level. Choose observability mechanisms matching your Backstage version and monitoring stack.

## 18. Guided Lab: Syncing a GitHub Organization Without Accidental Catalog Deletion

### Scenario

The Platform team needs to sync repositories from the `acme` organization into the Catalog. Each repository contains a `catalog-info.yaml`. If the GitHub API hits rate limits or a token expires, the Catalog must preserve previously synced data.

### Step 1 — Declare the GitHub Integration

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

Place the token in a secret manager or environment variable. Grant only the repository and organization read permissions needed. If managing many repositories or needing higher rate limits, evaluate a GitHub App.

### Step 2 — Choose the Discovery Mechanism

- Use the GitHub discovery processor/provider when the goal is locating `catalog-info.yaml` files across an organization.
- Use a custom entity provider when syncing from custom APIs, mapping metadata, or controlling schedules and deletions.
- Never write a processor that calls the GitHub API per entity if a provider can fetch in bulk.

### Step 3 — Define Ownership

- Repository descriptors are the authoritative source for Component metadata and `spec.owner`.
- HR/IdP is the authoritative source for Users and Groups.
- GitHub integration provides SCM read access only.
- Provider ID is stable, e.g., `github-provider:acme`.
- Prevent other providers from creating Components with conflicting entity references without explicit ownership rules.

### Step 4 — Configure Schedule and Freshness SLO

~~~yaml
catalog:
  providers:
    githubInventory:
      production:
        organization: acme
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 5 }
~~~

This example targets a custom provider with the matching schema. If using a packaged provider, follow that package's config schema.

### Step 5 — Handle Snapshots

- Fetch all pages.
- Validate HTTP statuses and rate limits.
- Validate repository metadata and descriptors.
- Never apply a `full` mutation if any request fails or the snapshot is incomplete.
- If the snapshot is empty, confirm the organization truly has zero repositories before replacing the bucket.
- Log counts of added, updated, and removed entities.

### Step 6 — Test Failure Cases

| Scenario | Expected result |
| --- | --- |
| GitHub API returns 200 and all pages | Catalog updates normally |
| GitHub API returns 401 | Sync fails; prior data preserved |
| Token lacks organization permission | Reports 403; no entities deleted |
| GitHub returns 429 | Backs off per header with bounded retries |
| GitHub returns 503 | Bounded retries; keeps old snapshot if retries exhaust |
| One descriptor has invalid schema | Logs error; refuses to publish incomplete snapshot |
| Repository confirmed deleted | Entity removed according to defined policy |
| API returns unexpectedly empty list | Refuses `full` mutation until verified |
| Owner Group does not exist | Entity flags processing error; fix mapping/Group |
| Provider removed from backend | Check `orphanProviderStrategy` before deploying |

### Completion Criteria

- Authoritative source for every field is documented.
- Component owners reference existing Groups.
- Credentials hold only required read permissions.
- Provider IDs and `locationKey` values are stable.
- Freshness SLOs and sync schedules are defined.
- Snapshots commit only after successful fetch and validation.
- 401/403/429/5xx errors do not wipe existing data.
- Entity deletions require evidence and are logged.
- Dashboards surface last successful sync and data age.
- Owner teams receive alerts when data goes stale or providers repeatedly fail.

## 19. DevOps Integration Operations Checklist

- [ ] Every data category has a single authoritative source.
- [ ] Every entity has an accountable owner and existing Catalog Group.
- [ ] `spec.owner` is clearly separated from credentials and runtime authorization.
- [ ] SCM integrations, authentication providers, and Catalog entity providers are distinguished.
- [ ] Credentials reside in a secret manager or environment, never committed to Git.
- [ ] Scopes and repository/organization access are minimized.
- [ ] Provider IDs and `locationKey` values are stable and unique.
- [ ] Entity providers have appropriate schedules, timeouts, and concurrency limits.
- [ ] `catalog.processingInterval` is tuned independently of provider schedules.
- [ ] `lastSuccessfulSyncAt`, source age, and processing lag are measured.
- [ ] Freshness SLOs align with data criticality.
- [ ] `full` mutations run only after a complete and valid snapshot is assembled.
- [ ] Empty `full` mutations are never sent when upstream requests fail.
- [ ] Delta events are authenticated, deduplicated, and ordered properly.
- [ ] 401/403 responses are treated as credential/permission errors without infinite retries.
- [ ] 429 responses honor rate-limit headers and back off.
- [ ] 5xx/network timeouts use bounded retries with jitter.
- [ ] Sudden snapshot drops or empty snapshots undergo verification before deleting entities.
- [ ] Processing errors and provider errors are monitored separately.
- [ ] Alerts exist for stale data, provider failures, and orphaned entities.
- [ ] Owner/provider changes follow a documented handoff and cleanup procedure.
- [ ] Logs exclude tokens, private keys, and unnecessary personal data.

## References

- [Backstage — Integrations](https://backstage.io/docs/integrations/): configuring external providers at the root of `app-config.yaml`.
- [Backstage — GitHub Locations](https://backstage.io/docs/integrations/github/locations/): GitHub host, token, GitHub Enterprise, and scopes.
- [Backstage — GitLab Locations](https://backstage.io/docs/integrations/gitlab/locations/): GitLab SaaS and self-hosted configuration.
- [Backstage — External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/): choosing entity providers, processors, and incremental providers.
- [Backstage — Custom Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/entity-providers/): provider identity, schedules, full/delta mutations, and `locationKey`.
- [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/): ingestion, processing, stitching, errors, and orphaning.
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/): processing intervals, provider options, orphan strategies, and Catalog error events.
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): metadata, owner, lifecycle, annotations, and entity references.
- [Backstage — Error Handling](https://backstage.io/docs/common-libraries/errors/): shared error classification in Backstage.

> **Version note:** Provider configs and integration packages depend on your Backstage version and installed providers. The `catalog.providers` examples illustrate a custom entity provider following current scaffolds; check your actual module's `config.d.ts` schema. The freshness metrics in this lesson are organization-implemented observability conventions.

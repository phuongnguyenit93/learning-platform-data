# Investigating Missing Entities, Processing Errors, or Duplicate Sources

The Software Catalog is only useful when entities are registered from trusted sources, processed cleanly, and maintain accurate relationships with other components. In practice, developers may fail to find a newly registered service, the Catalog page may display processing errors, owners or dependencies may fail to resolve, or the same entity may originate from multiple repositories/locations. These symptoms typically stem from different stages of the ingestion pipeline and must be investigated layer by layer.

This lesson belongs to the **Troubleshooting** chapter of the DEVOPS_BACKSTAGE module. The module guides building a developer portal with Backstage, combining the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience; while practicing plugin development, DevOps tool integration, identity management, and secure portal deployment. This lesson focuses on investigating missing entities, processing errors, or duplicate sources; pinpointing failures from locations/providers through parsers, processors, and relations; restoring the authoritative metadata source; and verifying the Catalog after fixes.

## 1. Investigation Objectives

After this lesson, learners will be able to:

1. Describe the data flow from Catalog location/provider to the displayed entity.
2. Distinguish an un-ingested entity, an entity with processing errors, and an entity with unresolved relations.
3. Investigate YAML, schema, entity reference, repository access permission, and discovery filter errors.
4. Identify multiple sources declaring the same entity reference.
5. Determine the source of truth and resolve duplicates without creating fake entities.
6. Investigate stale/orphan entities and refresh cycles.
7. Use the Backstage UI, Catalog API, and backend logs to collect evidence.
8. Fix metadata through the officially managed source and verify results.
9. Protect Catalog ingestion from untrusted sources and secret-bearing metadata.

## 2. Context: Newly Registered Service Does Not Appear

The Commerce team recently created a Java Spring Boot repository containing a `catalog-info.yaml` file for `order-service`. A developer registered the repository via Catalog Import and saw a completion message. However, searching the Catalog returns no entity. Meanwhile, another colleague sees an entity whose owner is `Unknown`, while an old entity page still points to an archived repository.

Multiple independent issues may exist:

- The repository URL is unreachable by the Catalog backend.
- The descriptor file is on the wrong branch or wrong path.
- The Catalog location was registered, yet the parser cannot read the YAML.
- The entity descriptor lacks required fields or uses an invalid kind.
- The entity was created, but its owner reference points to a non-existent Group.
- Two repositories both declare a Component with the same namespace/name.
- A discovery provider continues discovering an old repository.
- An entity became orphaned after its source location was deleted.

An Import success message often confirms only one step in the workflow. Verify whether the entity was actually ingested, processed, and stored.

## 3. Understanding the Software Catalog Ingestion Flow

A general model:

~~~mermaid
flowchart TD
    A["Source: repository / URL / directory"] --> B["Location registration or Entity Provider"]
    B --> C["Read and parse descriptor"]
    C --> D["Validate entity schema"]
    D --> E["Processors and entity references"]
    E --> F["Catalog storage and stitching"]
    F --> G["Catalog API"]
    G --> H["Backstage UI"]
    C --> X["Read / parse error"]
    D --> Y["Schema / validation error"]
    E --> Z["Reference / processing issue"]
    F --> W["Conflict / stale / orphan"]
~~~

Key components:

- **Source:** repository, URL, file, or identity system holding metadata.
- **Location:** pointer telling the Catalog where to read a descriptor.
- **Entity Provider:** component syncing entities from external sources like repository discovery or directories.
- **Parser/Reader:** fetches content and parses the descriptor.
- **Validator:** checks entity structure and schema.
- **Processor:** normalizes entities, processes annotations, and emits relations from references.
- **Catalog storage/stitching:** stores entities and aggregates relations/statuses.
- **Catalog API/UI:** serves entities to the portal.

Not all setups use the exact same ingestion path. Static locations, Catalog Import, and Entity Providers manage sources differently. During investigation, identify which path the entity originates from before making edits.

## 4. Distinguishing Five Symptom Categories

| Symptom | Indicator | Layer to Investigate |
| --- | --- | --- |
| Entity missing | Cannot find by kind/name | Registration, provider discovery, source access, parse |
| Processing error | Entity or location shows processing errors | YAML, schema, reader, processor, reference |
| Missing relations | Entity exists, yet owner/API/dependency fails to link | Entity references and target entities |
| Duplicate/conflict | Multiple sources emit the same identifier | Source ownership, location/provider overlap |
| Stale/orphan | Entity stops updating or persists after source disappears | Refresh, provider reconciliation, orphan lifecycle |

Do not apply the same fix to all five categories. For instance, re-adding a location will not fix a duplicate if two locations continue emitting the same entity reference.

## 5. Identify Entity Identity Before Searching for Duplicates

The Catalog identifies entities via the combination:

~~~text
kind + namespace + metadata.name
~~~

Examples:

| Entity Reference | Identity |
| --- | --- |
| `component:default/order-service` | Component, namespace `default`, name `order-service` |
| `component:commerce/order-service` | Component, namespace `commerce`, name `order-service` |
| `resource:default/order-service` | Resource, namespace `default`, name `order-service` |

The three entities above do not share an identity because their kind or namespace differs. Conversely, two descriptors both declaring a Component in namespace `default` named `order-service` refer to the exact same entity identity regardless of differing repositories or URLs.

### Verify Identity

1. Confirm `kind`.
2. Confirm `namespace`; if omitted, verify the default namespace.
3. Confirm `metadata.name`.
4. Normalize the entity reference per Catalog format.
5. Find all locations/providers capable of emitting that identity.

Do not change `namespace` or `name` merely to silence duplicate warnings. Changing identity can break links, relations, template outputs, TechDocs associations, or references from other services.

## 6. Entity Missing: Check in Order

### Step 1 — Confirm Registration Source

Ask:

- Was the entity registered via Catalog Import, static location, or discovery provider?
- Which repository or URL is the source?
- Which branch/ref is being read?
- At which path does the descriptor live?
- Does the location still exist in config/provider?
- Was it deleted or rejected by policy?

Record the source URL, registration time, and actor identity.

### Step 2 — Check Source Accessibility

The Catalog backend reads the repository—not the user's browser. A developer may view a private repository in their browser while the backend still lacks credentials.

Check:

- DNS and TLS from the Backstage backend's network.
- Repository visibility (private/public) and read permissions.
- Credentials/integrations configured for the backend.
- URL formatting and whether it points to raw content supported by the reader.
- Case sensitivity of branch/ref and path.
- Git provider rate limits or API quotas.
- Proxy/firewall/egress policies.

Never send personal tokens over chat or embed tokens in URLs. Use backend integration credentials or secret stores per policy.

### Step 3 — Verify Descriptor File

Check:

- Filename matches discovery conventions if required by the provider.
- File resides on the registered branch/path.
- Content is valid YAML.
- Contains a well-formed entity descriptor.
- File is not empty and free of merge conflicts.
- Encoding is UTF-8 without stray characters at the start of the file.

### Step 4 — Check Catalog Processing

Open the Catalog UI and inspect processing/location status. Check backend logs by timestamp, location URL, entity reference, or request/correlation ID. Distinguish source read, YAML parse, schema validation, and processor errors.

### Step 5 — Refresh and Verify

After fixing the source, trigger a refresh using a portal-permitted mechanism or wait for provider polling/reconciliation. Then verify via the Catalog API and UI. Never conclude based solely on the file changing in Git.

## 7. Repository URL and Private Source Errors

A URL may open in a browser yet remain unreadable by the backend because:

- The browser uses a personal login session.
- The repository requires a token while the backend lacks an integration.
- The URL is an HTML page rather than a raw descriptor.
- The Git provider redirects to a login page or new URL.
- Backend egress is blocked.
- The TLS certificate chain is untrusted.
- The URL points to a deleted branch/tag.
- The discovery provider scans only selected organizations/projects.

### Distinguishing 401, 403, and 404

| Status | Common Meaning | Where to Check |
| --- | --- | --- |
| 401 Unauthorized | Missing or invalid credential | Backend integration, token expiry, auth flow |
| 403 Forbidden | Authenticated, but insufficient permission or policy-blocked | Repository permission, org policy, API scope |
| 404 Not Found | Wrong path/ref, or provider hides unreadable private repo | Repo slug, branch, file path, access |
| 429 Too Many Requests | Rate-limited | Poll frequency, provider quota, backoff |
| 5xx | Git provider/proxy/backend failure | Provider status, network, retries, and logs |

Status codes are signals, not final conclusions. Some Git providers return 404 for private resources the caller is unauthorized to view.

### Private Source Checklist

- [ ] Backstage backend has an integration for the right host.
- [ ] Credential belongs to a managed service identity.
- [ ] Credential holds read access only to needed repositories.
- [ ] Target URL contains no tokens or passwords.
- [ ] Backend has network connectivity to the Git provider.
- [ ] Branch and path are supported by the provider.
- [ ] Rate limits and retry policies are respected.
- [ ] Audit logs record source read activity.

## 8. YAML and Entity Schema Errors

A syntactically valid YAML file is not necessarily a valid entity per the Catalog schema.

Example minimal Component descriptor:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-service
  description: Spring Boot service handling orders
spec:
  type: service
  lifecycle: production
  owner: group:default/team-commerce
~~~

Common mistakes:

- Missing `apiVersion` or using an unsupported API version.
- Misspelled `kind` or invalid entity kind.
- `metadata.name` violates naming rules.
- Missing `spec` or wrong field data types.
- `owner` is a free-form string instead of an entity reference.
- `providesApis`/`dependsOn` given a scalar when schema requires an array.
- Wrong YAML indentation.
- Using tabs instead of spaces.
- Values containing colons or special characters left unquoted.
- Pasting multiple descriptors into one file improperly.

### Indentation Error Example

Incorrect:

~~~yaml
spec:
type: service
  lifecycle: production
~~~

Correct:

~~~yaml
spec:
  type: service
  lifecycle: production
~~~

### Pre-Registration Checks

- Run YAML parsers/validators in CI or your editor.
- Check the schema for the entity kind.
- Check required fields and data types.
- Cross-check entity references against the existing Catalog.
- Review metadata changes in pull requests.

Do not invent unfamiliar fields to bypass schema errors. Match the entity model and Backstage version your portal runs.

## 9. Unresolved Entity References and Relations

An entity may appear normally, yet owner, system, or dependency relations fail to materialize because references are wrong or target entities do not exist yet.

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-service
spec:
  type: service
  lifecycle: production
  owner: group:default/team-commerce
  system: system:default/order-platform
  providesApis:
    - api:default/order-api
  dependsOn:
    - resource:default/orders-db
~~~

These references create the intended relations only if the corresponding target entities exist and are processed by the Catalog.

### Verify Owner

1. Inspect the Group reference.
2. Confirm `kind` is `Group`, and namespace/name are accurate.
3. Check whether the directory provider syncs that Group.
4. Check that the Group was not disabled/removed at the source.
5. Confirm the `owner` relation on the Component.

### Verify System/API/Resource

- `system` reference must point to a `System` entity.
- `providesApis` must point to `API` entities.
- `dependsOn` must specify the exact kind of the target entity.
- `consumesApis` is used only when the Component actually consumes the API.
- Namespaces must match; never assume all entities live in `default`.

A missing relation does not necessarily mean the entire entity is invalid. Inspect entity processing status separately from the relation graph.

## 10. Entity Appears with Processing Errors

Processing errors can arise at multiple stages:

| Stage | Example Error | Evidence to Inspect |
| --- | --- | --- |
| Read source | URL timeout, 401, TLS error | Backend logs, source URL, integration |
| Parse | YAML syntax error, unsupported document | Parser error and line number |
| Validate | Missing schema field or wrong type | Validation message and entity kind |
| Process | Annotation/processor cannot handle input | Processor name, error stack, plugin config |
| Resolve reference | Target entity missing or wrong kind | Entity reference and Catalog search |
| Stitch/store | Conflict, ownership, or storage error | Entity status, provider logs, backend DB health |

### Investigation Rules

1. Record the verbatim processing error and timestamp.
2. Identify the related entity reference/location.
3. Find the first error in the log chain; subsequent errors may be cascading consequences.
4. Identify which processor/plugin emitted the error.
5. Inspect the corresponding plugin configuration and version.
6. Apply a minimal fix in the metadata source.
7. Refresh/reconcile and re-verify.

Do not delete an entity and re-register it immediately upon seeing a processing error. Doing so can destroy evidence and create extra locations or duplicates.

## 11. Duplicate Entities: Causes and Indicators

Duplicates typically arise when multiple locations/providers emit the same entity identity. Examples:

- A developer registers a repository directly via Catalog Import.
- The platform team simultaneously lists that URL in static locations.
- A GitHub discovery provider also scans the repository and discovers `catalog-info.yaml`.
- A centralized catalog repository copies an application repository's descriptor.
- A fork or archived repository still holds a descriptor with the same name/namespace.

### Example

Application repository:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-service
  namespace: default
spec:
  type: service
  lifecycle: production
  owner: group:default/team-commerce
~~~

Another catalog repository declares a Component with the same identity but a different owner and metadata. The two sources can produce conflicts or indeterminate results depending on Catalog configuration/providers/version.

### Indicators to Check

- Entity status reports conflict or processing issues.
- Entity metadata carries differing `managed-by` location/origin annotations.
- The same entity reference appears across multiple registration sources.
- Entity metadata keeps flipping after refreshes.
- Owner/description/repository links are inconsistent.
- Deleting one location still leaves the entity re-emitted by another source.

`managed-by` annotations may be managed automatically by the Catalog. Use them as clues to trace the source; do not edit or copy them into descriptors manually to force the Catalog to pick a source.

## 12. Safe Duplicate Resolution Procedure

1. Determine exact entity identity: kind, namespace, name.
2. List every location/provider capable of emitting that identity.
3. Compare descriptor contents, owner, source repository, and lifecycle.
4. Identify the organizationally recognized source of truth.
5. Choose a single consistent management path for the entity.
6. Remove duplicate registrations or narrow provider scope via a reviewed change.
7. If they are truly two distinct components, assign meaningful separate identities and update references.
8. Refresh/reconcile.
9. Verify entity, owner, relations, and source annotations.
10. Monitor an additional refresh cycle to confirm the duplicate does not return.

### Choosing the Source of Truth

The authoritative source can be:

- The service repository containing `catalog-info.yaml`.
- A centralized catalog repository managed by the platform team.
- A directory/provider syncing Groups and Users.
- A discovery provider with clear ownership rules.

No universal rule forces every organization to pick one source type. What matters is that each entity has a clear source owner and is not concurrently managed by overlapping mechanisms.

### When to Rename an Entity or Namespace

Rename only when the organizational model or software boundary genuinely changes—never to dodge a duplicate. Before renaming:

- List entity references pointing to the old identity.
- Update related Components, APIs, Resources, and Systems.
- Check links from TechDocs, templates, and plugins.
- Plan redirects/migrations or an overlap window if needed.
- Notify owners and portal users.

## 13. Static Locations, Catalog Import, and Discovery Providers

The three ways of feeding metadata into the Catalog have distinct lifecycles.

### Static Catalog Location

Locations are declared in backend config. Pros: the platform team controls the source; cons: config changes may require backend redeploys and easily collide if discovery is enabled concurrently.

Check:

- Location target.
- URL type/reader support.
- Backend credentials.
- Actual config environment.
- Whether the same target appears across multiple config files/overlays.
- When the backend loads configuration.

### Catalog Import

Developers register descriptors through the UI. Check:

- Whether the user is authorized to register locations.
- Whether the target URL is in allowed hosts/policies.
- Whether the URL points to the exact descriptor file.
- Which location was saved and attached to which entity.
- Whether stale locations or duplicate registrations exist.

Catalog Import should never become a bypass around ownership review or security policy.

### Discovery Provider

Providers scan repositories based on configured organizations/projects, branches, and paths. Check:

- Organization/project scope.
- Repository allowlist/denylist.
- Default branch.
- File patterns and paths.
- Repository visibility and permissions.
- Polling/webhook status.
- Pagination/rate limits.
- Provider reconciliation and how archived repositories are handled.

If a repository is picked up by both discovery and manual import, consolidate onto a single management path.

## 14. Entity Providers and External Data Sources

Some Catalog entities are emitted by providers rather than manual locations, such as:

- GitHub/GitLab repository discovery.
- LDAP or identity directories.
- Kubernetes inventories.
- Cloud resource inventories.
- Service registry systems.

When an entity is missing:

1. Confirm the provider is registered in the backend.
2. Check whether the provider is running/scheduled.
3. Check credentials and scopes.
4. Check filters, pagination, and API quotas.
5. Inspect provider logs and emitted entity counts.
6. Verify the provider emits entities with the right kind/namespace/name.
7. Check whether reconciliation deletes entities absent from the source per policy.

Never edit a static descriptor if the entity is actually provider-managed. Fix the source data or provider config instead.

## 15. Stale and Orphan Entities

A stale entity has metadata no longer reflecting its current source. An orphan entity is typically one no longer managed by any location/provider or no longer referenced according to the active Catalog version's mechanics.

Symptoms:

- Repository was archived, yet the Component remains.
- Owner changed, yet Catalog displays the old owner.
- API definition did not update after release.
- Retired resource still appears in the dependency graph.
- Location was removed, yet the entity has not disappeared.

### Inspect Lifecycle

- Did the entity come from a static location or a provider?
- Does the source still exist and remain readable?
- What reconciliation/removal semantics does the provider implement?
- Do other entities still reference it?
- Is there a policy retaining retired entities for lookup?
- Is there caching or refresh delay?

Do not delete an entity solely because a repository was archived. You may need to mark an appropriate lifecycle, transfer ownership, or retain historical metadata per policy.

### Handling Stale Entities

1. Compare Catalog metadata with the authoritative source.
2. Determine whether the entity is still in use.
3. Update the descriptor or provider source.
4. If retiring, update lifecycle/ownership and dependent relations.
5. Execute removal via authorized procedures.
6. Check whether any entity references still point to the deleted identity.

## 16. Using the Catalog API for Investigation

The Catalog REST API helps confirm entities by exact identity instead of relying solely on UI search results.

Example fetching a Component:

~~~bash
curl -sS \
  http://localhost:7007/api/catalog/entities/by-name/component/default/order-service
~~~

Filter entities by kind:

~~~bash
curl -sS \
  'http://localhost:7007/api/catalog/entities?filter=kind=component'
~~~

Look up an owner Group:

~~~bash
curl -sS \
  http://localhost:7007/api/catalog/entities/by-name/group/default/team-commerce
~~~

These endpoints illustrate a local instance. API queries/filters and authentication may vary by Backstage version/config. Refer to documentation for your exact running version when automating.

### Inspecting Entity Responses

Observe:

- `kind`.
- `metadata.name` and `namespace`.
- `metadata.annotations`.
- `spec.owner`/`system`/`providesApis`/`dependsOn`.
- Relations inferred by the Catalog.
- Status/processing information if returned by the API.
- Source/`managed-by` metadata.

If the API returns 404, re-verify identity and ingestion source. If the API returns the entity while the UI hides it, check filters, permissions, entity kind, or frontend queries.

### Use Scoped Queries

Do not dump the entire Catalog just to inspect a single entity. Filter appropriately by kind, namespace, or metadata; limit sensitive exposure and respect access permissions.

## 17. Backend Logs and Correlation

When investigating processing failures, backend logs often reveal details omitted from the UI.

Search by:

- Import/refresh timestamp.
- Location URL.
- Entity reference.
- Provider name.
- Processor name.
- Error class/message.
- Request/correlation ID.

### Hypothetical Log Example

~~~text
catalog processing failed
location=https://git.example.com/commerce/order-service/blob/main/catalog-info.yaml
entity=component:default/order-service
stage=parse
error=YAML mapping values are not allowed in this context
~~~

This log points to a YAML parser error. If `stage` is `read`, check URL/credentials/network. If `stage` is `processor`, identify the processor plugin and input metadata. Do not search solely for the string `order-service`, as multiple entities may share that name across different namespaces.

### Securing Logs

- Never log access tokens, private keys, or credentials.
- Redact `Authorization` headers and query secrets.
- Restrict access to backend logs.
- Preserve timestamps/timezones and correlation IDs.
- Comply with organizational retention policies.

## 18. Security During Metadata Ingestion

Catalog ingestion is a trust boundary: the backend reads content from repositories or URLs and may display metadata to many portal users.

Risks:

- Malicious or unauthorized URLs causing the backend to probe internal networks.
- Untrusted repositories declaring misleading owners or annotations.
- Metadata inadvertently containing secrets or PII.
- Discovery providers scanning too broadly.
- Import permissions letting users register arbitrary sources.
- Backend credentials holding broader access than necessary.

### Recommended Controls

- Restrict allowed locations/hosts by policy.
- Use least-privilege backend integration credentials.
- Scope repository discovery tightly.
- Require reviews for descriptor and owner changes.
- Keep secrets out of `catalog-info.yaml`.
- Audit location registration/refresh actions and provider config changes.
- Separate location registration privileges from backend administration privileges.
- Monitor URL readers/egress to mitigate SSRF risks.
- Patch Backstage and plugins on a regular schedule.

Do not trust an owner reference solely because metadata asserts it. For access-granting workflows, verify ownership/identity through authoritative sources and dedicated permission policies.

## 19. Fixing at the Source of Truth

Before making fixes, confirm where data is managed.

| Source | Where to Fix | What to Avoid |
| --- | --- | --- |
| Repository descriptor | Pull request in owning repo | Editing entity directly in Catalog database |
| Static locations | Config repository/deployment config | Adding a second location to force refresh |
| Discovery provider | Provider scope, credentials, filters | Creating duplicate descriptors |
| Identity directory | Directory/source of truth | Creating fake Groups/Users in app repos |
| API contract repository | Source contract with review | Editing only the rendered Catalog copy |
| Kubernetes/cloud provider | Runtime source/provider config | Hand-editing auto-generated entities |

If an entity is provider-managed, manual edits will be overwritten on the next sync. Record the source, owner, and remediation PR.

## 20. Missing Entity Remediation Procedure

1. Confirm the expected entity reference.
2. Identify the ingestion path: location, import, or provider.
3. Check source URL, branch/path, and backend read access.
4. Verify the descriptor exists and parses as YAML.
5. Validate the kind's schema.
6. Inspect backend logs and processing stages.
7. Fix the source or provider config.
8. Refresh/reconcile per system mechanism.
9. Query the entity via the Catalog API.
10. Verify UI, owner, and relations.
11. Document root cause and preventive actions.

## 21. Duplicate Entity Remediation Procedure

1. Normalize `kind`, `namespace`, and `name` to establish identity.
2. Locate all locations/providers emitting that identity.
3. Compare descriptors and `managed-by` metadata.
4. Identify the authoritative owner/source.
5. Consolidate onto one management path.
6. Update source/config via pull request or reviewed change.
7. Refresh/reconcile.
8. Inspect conflict status and the relation graph.
9. Wait an extra provider refresh cycle.
10. Verify the duplicate does not reappear.

If two components are genuinely independent, create distinct meaningful identities and update all references. Never rename merely to mask a duplicate.

## 22. Practice Scenario A — Entity Missing After Catalog Import

**Context:** A developer registers the `order-service` repository. UI reports the location was created, yet no Component is found.

### Investigation

1. Record location URL and import timestamp.
2. Verify the branch is `main` and the file sits at the repository root.
3. Check whether the backend integration has read access to the private repository.
4. Check Catalog location/processing status.
5. Read backend logs to distinguish 401/403, 404, parse, or validation errors.
6. Verify entity kind/name/namespace.
7. Fix source descriptor or read permissions per root cause.
8. Refresh and query the entity via the Catalog API.

### Expected Outcome

- Location is read cleanly.
- Component appears with the right identity.
- Owner reference resolves.
- Processing errors are cleared.
- Repository link points to the right source.

## 23. Practice Scenario B — Owner Unknown and Missing Dependencies

**Context:** `order-service` appears, yet Owner shows `Unknown`, and its API and database are missing from the relation graph.

### Investigation

1. Inspect `spec.owner`, `spec.system`, `providesApis`, and `dependsOn`.
2. Check whether entity references use valid kind/namespace/name.
3. Look up corresponding Group, System, API, and Resource via the Catalog API.
4. Check whether the Group is synced by the identity provider.
5. Check whether API/Resource descriptors are registered.
6. Cross-check processing status and relation graph.
7. Fix references or register target entities from authoritative sources.
8. Refresh and verify relations.

### Expected Outcome

- Owner is a valid Group.
- Component belongs to the right System.
- `providesApis` points to real API entities.
- `dependsOn` points to existing Resources.
- No fake references added merely to tidy up the Catalog page.

## 24. Practice Scenario C — Two Repositories Declare `order-service`

**Context:** `order-service` was registered via Catalog Import. Later, a GitHub discovery provider scans the same repository; `platform-catalog` also holds a copy of the descriptor with the same identity but a different owner.

### Investigation

1. Normalize identity `component:default/order-service`.
2. List the import location, static location, and discovery provider.
3. Inspect `managed-by` source annotations and backend logs.
4. Compare owners, repository URLs, lifecycles, and dependencies.
5. Consult platform/service owners to confirm the authoritative source.
6. Pick either the application repository or catalog repo as the sole source.
7. Remove duplicate registrations or narrow provider scope via a reviewed change.
8. Refresh/reconcile.
9. Verify the entity displays correct metadata and conflicts are gone.
10. Wait one discovery cycle to ensure duplicates do not return.

### Expected Outcome

- A single entity identity with a clear management source.
- Consistent owner and repository links.
- No remaining conflicts from multiple emitters.
- Existing relations still resolve.

## 25. Practice Scenario D — Old Entity Remains After Repository Archival

**Context:** A legacy repository was archived, yet the Component remains and developers assume the Catalog is stale.

### Investigation

1. Determine whether the entity is managed by static location, manual import, or provider.
2. Check if the source is still configured or the provider still emits the entity.
3. Determine whether the entity must be kept for reference or retired.
4. Inspect replacement services and dependency references.
5. Align with the owner on lifecycle/retirement.
6. Update source metadata or provider reconciliation per policy.
7. Verify the entity is not deleted unintentionally and relations are updated.

Do not delete entities simply because repositories are archived. The portal may need retired service metadata for incidents, audits, or migrations.

## 26. Catalog Health Dashboards and Metrics

To catch ingestion issues early, platform teams should monitor:

- Active locations/providers count.
- Entities emitted/ingested per provider.
- Processing error count and error categories.
- Time from source change to Catalog refresh.
- Repository fetch failures and API rate limits.
- Entity conflict/duplicate count.
- Orphan/stale entity count per policy.
- Provider reconciliation duration.
- Catalog API latency/errors.
- Location imports rejected by permission/policy.

### Actionable Alerts

| Alert | Meaning | Action |
|---|---|---|
| Provider emits no new entities | Discovery/sync may be stuck | Check provider schedule, credentials, quota |
| Processing errors rise | Source/schema/plugin regression | Inspect top errors and entity/location |
| Repository fetch 401/403 spikes | Credential or permission changed | Check integration and least privilege |
| Duplicates/conflicts rise | Multiple sources emitting same entity | Check location/provider overlap |
| Refresh delay rises | Catalog metadata may be stale | Check backend load and provider queue |
| Catalog API errors rise | UI/automation cannot read catalog | Check backend/storage and dependencies |

Do not alert solely on total error count without entity/provider context. Dashboards need drill-down so owners know where to act.

## 27. Catalog Investigation Runbook

### Triage

1. Record entity reference or location URL.
2. Classify symptom: missing, processing error, missing relation, duplicate, or stale.
3. Record timestamp, actor, and last refresh time.
4. Collect Catalog UI state, API response, and backend logs.
5. Do not delete locations/entities before preserving evidence.

### Categorize

1. Identify ingestion path.
2. Check source access.
3. Check YAML/parser/schema.
4. Check entity references/processors.
5. Check duplicate sources and provider scope.
6. Check refresh/orphan lifecycle.

### Remediate

1. Select the source of truth.
2. Make a minimal change in the right source/config.
3. Review owner, permission, and security impact.
4. Refresh/reconcile.
5. Query Catalog API and verify UI.
6. Inspect relations and source annotations.
7. Wait for the next refresh cycle to confirm the error does not recur.

### Close Incident

1. Document root cause and contributing factors.
2. Record source PR/config change.
3. Save before/after processing status.
4. Record entity reference and owner confirmation.
5. Add missing CI validation, provider filters, or alerts.
6. Update the runbook if new steps emerged.

## 28. Post-Remediation Acceptance Table

| Item | Pass Criteria |
| --- | --- |
| Identity | Kind, namespace, and name are right |
| Source | One authoritative source identified |
| Access | Backend reads repository/URL with proper identity |
| Descriptor | YAML parses and schema validation passes |
| Processing | No relevant processing errors remain |
| Owner | Reference to Group/User exists |
| Relations | System/API/Resource references resolve |
| Duplicate | No unintended duplicate sources emit the same identity |
| Refresh | Metadata updates after refresh/reconcile |
| UI/API | Entity is found and responds accurately |
| Security | No unnecessary secrets/PII in metadata/logs |
| Lifecycle | Orphan/stale entities handled per policy |

## 29. Common Mistakes

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Re-registering location immediately when entity is missing | Creates extra sources and potential duplicates | Investigate current location/processing first |
| Checking repository only in browser | Misses backend credential/network failures | Verify from the Backstage backend |
| Treating valid YAML syntax as valid entity | Schema validation can still fail | Validate schema per kind |
| Editing entity directly in Catalog storage | Overwritten on next refresh, breaks source of truth | Fix source repository/provider |
| Creating fake Group to clear `Unknown` owner | Wrong ownership and breaks auditing | Sync Group from authoritative directory |
| Renaming entity to avoid conflict | Breaks references and links | Find and remove duplicate source |
| Immediately deleting stale entities | Loses history and breaks dependencies | Clarify retirement policy and owner |
| Ignoring `managed-by` metadata | Fails to trace entity origin | Use source annotations/logs to trace |
| Allowing arbitrary URL imports | Increases SSRF and metadata injection risk | Enforce allowed locations and permission policy |
| Logging tokens to debug 401 | Exposes credentials | Redact and inspect integrations safely |

## 30. Lab Completion Criteria

Learners complete the lab when they can:

1. Diagram and explain the Catalog ingestion flow.
2. Classify missing entity, processing error, missing relation, duplicate, and stale/orphan cases.
3. Identify entity identity by kind/namespace/name.
4. Investigate repository access, branch/path, YAML, and schema.
5. Use Catalog UI/API and backend logs to locate root causes.
6. Distinguish location errors from Entity Provider errors.
7. Identify multiple sources emitting the same entity reference.
8. Select the source of truth and remove duplicates safely.
9. Restore owner, API, System, and Resource relations.
10. Handle stale/orphan entities per lifecycle policy.
11. Enforce access control, allowed locations, and secret redaction.
12. Write a runbook and verify the Catalog after refresh/reconcile.

When an entity does not appear or has errors, pinpoint the exact failing ingestion stage before making edits. A metadata source may be readable yet fail schema validation; an entity may exist while relations stay unresolved; and a valid entity may still be emitted by multiple overlapping providers. Tracing via entity identity, source location, provider logs, and processing status ensures you fix the true source, keep the Catalog consistent, and prevent extra duplicates in the developer portal.

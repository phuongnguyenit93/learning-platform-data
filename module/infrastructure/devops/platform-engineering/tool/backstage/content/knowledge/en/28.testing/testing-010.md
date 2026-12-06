# Verifying Changes Do Not Leak Data Through Search or APIs

## Learning Objectives

After completing this lesson in the **Testing** chapter, you will be able to:

1. Identify data paths where information leaks can occur in Backstage.
2. Distinguish authentication from authorization and determine where permissions must be enforced.
3. Test read permissions on Catalog entities and backend plugin APIs.
4. Test Search collators, search indices, and query APIs to detect sensitive data indexed or returned to the wrong users.
5. Write negative tests for anonymous users, unauthorized users, cross-team users, and direct access by resource ID.
6. Detect indirect leaks via pagination, total counts, snippets, filters, caches, exports, logs, and error responses.
7. Build a test matrix and regression suite running in CI after every change to policies, collators, or APIs.

In the **DEVOPS_BACKSTAGE** module, the Software Catalog holds entity metadata and ownership relations; TechDocs holds technical documentation; Search aggregates content from those sources; backend plugins expose APIs to the frontend and external systems. A small change in a collator, route, or permission policy can leak another team's data even when the UI hides links to it. This lesson builds a methodology for testing data flows from source to search index and API responses.

## 1. Understand the Data Path Before Writing Tests

A security test needs to trace which components data traverses. For instance, consider a Component with internal metadata and TechDocs restricted to the Billing team:

```mermaid
flowchart LR
  SCM["SCM<br/>catalog-info.yaml + docs"]
  CAT["Software Catalog"]
  TD["TechDocs build/publisher"]
  COLL["Search collators"]
  IDX["Search index"]
  API["Catalog / Search / Plugin APIs"]
  UI["Portal frontend"]
  SCM --> CAT
  SCM --> TD
  CAT --> COLL
  TD --> COLL
  COLL --> IDX
  CAT --> API
  IDX --> API
  API --> UI
```

Checkpoints to inspect:

- Does the source repository contain internal info, secrets, or links not meant for everyone?
- Does the Catalog entity carry fields considered confidential, restricted, or team-only?
- Does the TechDocs site contain pages or assets requiring access control?
- Do collators ingest all entities/documents or only a subset?
- Does the search index store sensitive titles, text, locations, metadata, or custom fields?
- Do the Search API and plugin APIs authenticate principals and enforce permissions before returning data?
- Does the frontend display backend-authorized data, or filter locally after receiving the full response?
- Do caches, logs, metrics, exports, and background jobs create secondary access paths?

Do not inspect only the final page. If the JSON response already contains unauthorized fields, hiding a column or card in the frontend fails to protect the data.

## 2. Distinguishing Authentication and Authorization

**Authentication** determines who the caller is. **Authorization** determines what that caller is allowed to do on which resource.

A valid Bearer token proves only that the token was accepted within its authentication scheme. It does not prove the user is allowed to read every entity, document, or Search result. Backstage documentation notes that endpoints are unprotected by default; integrators must configure a permission policy and plugins must enforce those decisions. See [Permissions Overview](https://backstage.io/docs/permissions/overview/).

| Scenario | Authentication | Authorization | Verification Needed |
| --- | --- | --- | --- |
| No token sent | No authenticated principal | No user permission decision | Endpoint rejects if user identity is required |
| Invalid/expired token | Fails | Resource processing stops | No data returned |
| Valid token for Alice | Succeeds | Depends on permission policy and resource | Returns only data Alice is allowed to read |
| Valid token for Bob (other team) | Succeeds | May be denied or conditionally filtered | No Billing resources leaked |
| Service-to-service token | Authenticates service | Must hold matching service permissions and not inherit user rights by default | Never use service identity to bypass end-user permissions |
| Admin | Succeeds | Allowed per policy | Only explicitly configured admin roles hold broad access |

### Checking Permission Policy Configuration

The Backstage permission framework separates two responsibilities:

- The permission policy decides `ALLOW`, `DENY`, or applicable conditions.
- Plugin backends enforce decisions before returning data or executing actions.

The framework supports models like RBAC, ABAC, or custom policies. When using group ownership, the identity resolver must supply appropriate memberships so policies can evaluate which groups a user belongs to. See [Permission Concepts](https://backstage.io/docs/permissions/concepts/) and [Getting Started](https://backstage.io/docs/permissions/getting-started/).

**Important note:** A newly scaffolded Backstage app may include an allow-all permission policy for development. If that policy remains installed in production, every permission request may be allowed. Verify which real policy module is registered in the backend and test deny behavior with an unauthorized user.

### Checking Frontend Guards

The frontend may use `RequirePermission` or permission hooks to hide or disable buttons, routes, or components. That is a UX layer. Security tests must still invoke backend APIs directly because users can bypass the UI and send HTTP requests using browser devtools or other clients.

## 3. Classifying Data and Defining Required Permissions

Before creating fixtures, catalog data types and access scopes:

| Data | Example | Access Scope |
| --- | --- | --- |
| Public Catalog metadata | Component name, short description, public lifecycle | All signed-in users or approved public scope |
| Team-owned metadata | Internal owner notes, runbook links, deployment details | Owning team members and authorized roles |
| Restricted API details | Internal endpoints, schemas, credential references | Authorized teams or specific roles |
| Internal TechDocs | Incident runbooks, topologies, operational procedures | Designated operations groups |
| Secrets | Tokens, passwords, private keys, connection strings | Never included in Catalog metadata, Search documents, or normal responses |
| Audit/security data | Access events, policy decisions, internal traces | Authorized operations/security teams |

Do not judge safety by field names or UI labels. Define permissions by resource and action—such as `catalog.entity.read`, `release.record.read`, or `runbook.document.read`—and test all corresponding access paths.

### Creating Fixtures with Detectable Markers

Use synthetic marker strings to trace leaks across responses, indices, and logs:

```text
PUBLIC_MARKER = public-component-7f31
BILLING_ONLY_MARKER = billing-runbook-91ac
PLATFORM_ONLY_MARKER = platform-token-reference-42bd
NEVER_INDEX_MARKER = fake-secret-do-not-index-8e20
```

These markers are not real secrets. Each marker represents a data tier with a distinct access scope. During tests, scan response bodies, search results, snippets, debug logs, and exported artifacts for these markers.

## 4. Testing the Catalog API

The Software Catalog exposes a REST API to read processed and stitched entities. Current query endpoints include `GET /entities/by-query`, supporting `filter`, `fields`, `limit`, `order`, and `cursor`. Some endpoints may require a Backstage identity API Bearer token. See [Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/).

Requests to include in the regression suite:

- Query entity lists by kind, namespace, owner, or metadata.
- Fetch entities directly by entity reference or UID.
- Full-text queries across selected fields.
- Request `fields` projections to retrieve partial entities.
- Paginate via `limit` and `cursor`.
- Query relations or entities sharing an owner.
- Call APIs from another plugin or service account.

### Catalog Request Matrix

| Caller | Resource | Request | Expected Result |
| --- | --- | --- | --- |
| Anonymous | Billing Component | Query list | No restricted data; endpoint rejects if user auth required |
| Alice (Billing) | Billing Component | Query list and direct lookup | Readable per policy |
| Bob (Platform) | Billing Component | Query list | Entity filtered out or denied per policy |
| Bob (Platform) | Billing Component | Direct lookup by UID | Does not return entity or restricted fields |
| Bob (Platform) | Billing Component | Full-text query for marker | Returns no entity, snippet, or marker metadata |
| Alice (Billing) | Public Component | Query list | Readable if policy permits |
| Service account | Billing Component | Direct API request | Allowed only if policy grants matching service permissions |

The Catalog defines the `catalog.entity.read` permission for reading entities. When denied, entities may appear nonexistent in both the frontend and API responses. Verify exact behavior against your deployed Backstage version and app policy; do not assume every endpoint enforces permissions unless the framework is enabled and integrated. See [catalogEntityReadPermission API](https://backstage.io/api/stable/variables/_backstage_plugin-catalog-common.plugins_catalog-common_src_alpha.catalogEntityReadPermission.html).

### Example Integration Test Calling the API Directly

The snippet below illustrates test structure; `catalogApiUrl`, token fixtures, and test backend helpers depend on your workspace:

```ts
describe('Catalog entity read authorization', () => {
  it('allows a Billing member to read the Billing component', async () => {
    const response = await fetch(
      catalogApiUrl + '/entities/by-query?filter=metadata.name=billing-api',
      {
        headers: { Authorization: 'Bearer ' + billingUserToken },
      },
    );

    expect(response.status).toBe(200);
    expect(await response.text()).toContain('BILLING_ONLY_MARKER');
  });

  it('does not expose the Billing component to a Platform member', async () => {
    const response = await fetch(
      catalogApiUrl + '/entities/by-query?filter=metadata.name=billing-api',
      {
        headers: { Authorization: 'Bearer ' + platformUserToken },
      },
    );

    const body = await response.text();
    expect(body).not.toContain('BILLING_ONLY_MARKER');
    expect(body).not.toContain('NEVER_INDEX_MARKER');
  });
});
```

Exact status codes depend on the route and policy. You may observe `401`, `403`, or an empty result concealing the resource; what matters is that the response contains no forbidden data. Never write tests asserting only status codes while ignoring the body.

### Testing Queries and Direct Lookups

A common bug occurs when a list endpoint filters properly yet direct lookup by UID or entity reference skips the same policy. Therefore:

1. Run list queries with authorized and unauthorized users.
2. Obtain the fixture UID from test setup or an admin context.
3. Call direct lookup by UID as an unauthorized user.
4. Call lookup by `namespace/name`.
5. Run full-text queries using an internal marker.
6. Use `fields` to request only `metadata.annotations`, `spec`, or `relations`.
7. Check `totalItems`, `nextCursor`, `prevCursor`, and aggregate fields.

Ensure no secondary endpoint leaks entities that the list endpoint filters out.

## 5. Testing Permissions on Custom Backend APIs

Every plugin managing its own data must publish appropriate permissions and enforce them on backend routes. For instance, a Release plugin exposes an endpoint returning release records by entity reference. Hiding the Release tab in the frontend does not protect `/api/release/releases/:id`.

### Testing Basic and Resource Permissions

- Basic permissions fit actions not tied to a specific resource.
- Resource permissions fit decisions depending on owner, namespace, team, or record attributes.
- `authorize` returns the final decision for basic permissions.
- `authorizeConditional` can return conditions for plugins to enforce in the data layer for resource permissions.

See [Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/) and [Authorizing access to paginated data](https://backstage.io/docs/permissions/plugin-authors/04-authorizing-access-to-paginated-data/).

### Conditional Decision Handling Pattern

The snippet illustrates a route listing resources. Replace permission names, services, and filters with your plugin's contract:

```ts
router.get('/records', async (req, res) => {
  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  const [decision] = await permissions.authorizeConditional(
    [{ permission: releaseRecordReadPermission }],
    { credentials },
  );

  if (decision.result === AuthorizeResult.DENY) {
    throw new NotAllowedError('Not allowed to read release records');
  }

  const filter =
    decision.result === AuthorizeResult.CONDITIONAL
      ? transformConditions(decision.conditions)
      : undefined;

  const result = await releaseStore.list({
    filter,
    limit: parseLimit(req.query.limit),
    cursor: parseCursor(req.query.cursor),
  });

  res.json(result);
});
```

When `decision` is `CONDITIONAL`, filters must be applied inside the data source/query before pagination and counting. Never fetch all records, compute total count, and filter items afterward.

### Negative API Tests

- Missing token: returns no data.
- Invalid token or token from an unrelated service: rejected.
- Valid user who is not an owner: returns no records.
- User belonging to an allowed group: returns only that group's records.
- Admin: holds elevated rights only if explicitly configured in policy.
- Guessing or targeting known IDs directly: still enforces permissions.
- Calling export/download endpoints: enforces the same permissions as read APIs.
- Calling auxiliary endpoints like summary, count, history, or events: never leaks metadata of restricted resources.

## 6. Testing Search Indices and the Search API

Backstage Search uses collators to decide what content gets indexed. The default Catalog collator indexes Catalog entities; the TechDocs collator indexes TechDocs pages. The Search backend can use various search engines, and the query API serves results by filter/type. See [Search Concepts](https://backstage.io/docs/features/search/concepts/), [Collators](https://backstage.io/docs/features/search/collators/), and [Search API](https://backstage.io/docs/features/search/api/query/).

### Do Not Confuse Collator Filters with Per-User Authorization

The Catalog collator can filter to index only a subset of entities, such as production Components. That is an indexing-time filter, not per-user ACL enforcement. If all users query the same index, a global filter cannot distinguish Alice from Bob.

Similarly, the `entityTransformer` on Catalog/TechDocs collators transforms indexed documents, yet is not an authorization mechanism. Search docs explicitly note that authorization and location cannot be secured solely by `entityTransformer`. Never rely on stripping a field or hiding a result in the frontend as an authorization control. See [Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/).

### Search Fields to Inspect

Search documents typically include:

- `title`: page or entity name.
- `text`: searchable body content that may appear in snippets.
- `location`: URL or document path.
- `documentType`: document category.
- Custom fields such as `owner`, `namespace`, `team`, `classification`, or `tags`.

A restricted document can still leak information even if the UI hides full results. Check:

- `title`, snippets, and text fragments.
- `location`, URLs, and deep links.
- Result counts, page cursors, and filter options.
- Type facets, owner facets, tags, and autocomplete.
- Highlight fragments, score/debug metadata, and custom fields.

### Collator Config Is Not Per-User Authorization

Example filtering the Catalog collator by lifecycle:

```yaml
search:
  collators:
    catalog:
      filter:
        kind: ['component', 'api']
        spec.lifecycle: production
```

This config narrows the indexed dataset on each collator run. It does not guarantee each user sees only entities permitted by their policy. If data requires per-user or per-team permissions, you need an authorization-aware query/data-source design or partitioned indices aligned with security boundaries.

### Designing Safe Search

Choose a strategy based on data sensitivity:

| Case | Strategy |
| --- | --- |
| Content public to all users | Safe to index into a shared index after scrubbing secrets and validating content |
| Only a subset of entities visible to all users | Use global collator filters and test the dataset before indexing |
| Content restricted by team | Queries must enforce user/team authorization before returning documents; consider partitioned indices or custom search APIs |
| Docs carrying ACLs from SCM/document systems | Sync ACLs and identities accurately, or exclude restricted docs from shared indices |
| Frequently changing ACLs | Implement invalidation/reindexing and block stale results during transition |
| Cannot guarantee safe filtering | Keep restricted content out of the Search index; require users to open sources via protected APIs |

The Search backend API specifies Bearer authentication, which covers request authentication only. Explicitly verify how the Search backend in your version enforces per-document authorization. Never assume Catalog permissions apply automatically to TechDocs or custom collators. See [Search API Authentication](https://backstage.io/docs/features/search/api/search/).

## 7. Testing Search per User

Create at least two test users with distinct ownership:

| User | Group | Permitted Data |
| --- | --- | --- |
| Alice | `group:default/billing` | Billing Component and Billing runbook |
| Bob | `group:default/platform` | Platform Component and Platform runbook |
| Admin | `group:default/platform-admins` | Per configured admin policy |
| Anonymous | No identity | Strictly public content only if deployment permits public access |

Run the exact same set of queries as each user:

1. Query the public marker.
2. Query the user's own team marker.
3. Query another team's marker.
4. Query the title of a restricted document.
5. Query restricted body/snippet text.
6. Query with `documentType`, `owner`, or `namespace` filters.
7. Fetch subsequent pages using cursors.
8. Call the Search API directly with a token, bypassing the frontend.

Example Search API test:

```ts
describe('Search result authorization', () => {
  it('does not return Billing content to a Platform user', async () => {
    const response = await fetch(
      searchApiUrl + '/query?term=BILLING_ONLY_MARKER',
      {
        headers: {
          Authorization: 'Bearer ' + platformUserToken,
        },
      },
    );

    expect(response.ok).toBe(true);
    const body = await response.text();
    expect(body).not.toContain('BILLING_ONLY_MARKER');
    expect(body).not.toContain('billing-runbook');
  });
});
```

Confirm paths and query parameters against the OpenAPI/API version of your installed Search backend. Tests must hit real endpoints rather than mocking only the Search frontend API.

### Testing Indices Before and After Permission Changes

Search collators typically run on a schedule and rebuild indices in batches. Therefore, check:

- After permissions are revoked, does the document remain in the old index?
- If reindexing fails mid-run, does the old index keep serving revoked data?
- During alias/index swaps, do two versions coexist temporarily?
- When owners or group memberships change, do policies and Search indices stay synchronized?
- Do Search result caches continue serving pre-revocation responses?

If security requirements demand near-immediate revocation, do not rely solely on scheduled reindexing. The query layer must enforce current permissions or suppress stale results for revoked resources.

## 8. Testing Pagination, Counts, and Side Channels

Post-filtering after fetching a page can leak data via counts and cursors. For example, querying 20 records where 15 are forbidden, returning 5 permitted records, yet returning `totalItems: 200` allows users to infer how many hidden resources exist.

Test these cases:

- `totalItems` reflects only the subset the user is permitted to see.
- `nextCursor` cannot jump into pages holding forbidden records.
- `prevCursor` never bypasses authorization filters.
- Large `limit` values do not cause the backend to return everything for frontend filtering.
- `OR`/`AND`/`NOT` filter combinations cannot relax permission criteria.
- Facets/counts exclude restricted documents.
- Search suggestions/autocomplete do not suggest restricted resource names.
- Error responses do not disclose table names, resource IDs, owners, or internal queries.

The Backstage permission framework supports conditional decisions so plugins translate conditions into data-source filters. For paginated APIs, this is far safer than reading all records, calling `authorize` per item, and slicing manually. See [Authorizing access to paginated data](https://backstage.io/docs/permissions/plugin-authors/04-authorizing-access-to-paginated-data/).

## 9. Caches, Exports, Logs, and Indirect Leak Paths

An API with accurate permissions can still leak data if responses are cached without proper scoping or logged indiscriminately.

| Location | Risk | Required Test |
| --- | --- | --- |
| HTTP cache/CDN | Alice's response served to Bob | Cache keys must include principal/authorization scope, or disable caching for sensitive data |
| Backend cache | Cached by URL/query without user scope | Execute identical query as two users and verify results never mix |
| Browser storage | Restricted data lingers in local/session storage after logout | Sign out, switch users, and confirm stale data no longer renders |
| CSV/JSON exports | Export endpoint skips list API permissions | Test direct downloads with unauthorized users |
| Logs | Sensitive bodies, tokens, snippets, or URLs logged | Inject synthetic markers and scan test logs |
| Tracing/metrics | Attributes hold tokens, document text, or resource details | Inspect trace/span labels and metric labels |
| Error messages | Stack traces or exceptions reveal queries and data | Test upstream errors, permission service outages, and invalid IDs |
| Background jobs | Scheduled collators use service credentials and over-index | Inspect data scopes and indexing rules |
| Attachments/static assets | Asset or image URLs accessed directly bypass UI routes | Request asset URLs as anonymous/unauthorized identities |

### Caches Must Respect Security Boundaries

If results depend on user, team, or role, never key caches solely by search term or resource ID. Incorporate the appropriate security scope into cache keys, or cache only explicitly public data. When group memberships or permissions change, invalidation must take effect before stale data is served.

### Logs and Error Responses

Never log Bearer tokens, secrets, document bodies, or restricted TechDocs content. Log request IDs, permission names, decision outcomes, canonicalized principal references, and resource types for auditing. In tests, scan logs for synthetic markers to confirm sensitive data is absent.

## 10. Testing Permission Policies and Identity Fixtures

Policies should be tested independently using a stable set of identity fixtures:

| Identity | User Entity | Ownership Refs | Expected Result |
| --- | --- | --- | --- |
| Billing member | `user:default/alice` | `group:default/billing` | Allow Billing resources |
| Platform member | `user:default/bob` | `group:default/platform` | Deny Billing resources |
| Multi-team user | `user:default/chris` | Billing and Platform | Allow scoped to both groups |
| No-group user | `user:default/dana` | No groups | Deny ownership-gated resources |
| Admin | `user:default/admin` | `group:default/platform-admins` | Allow per admin policy |
| Anonymous | No user identity | No ownership refs | Deny private resources |

Also test:

- Missing, wrong-namespace, or stale group memberships.
- Entity owners referencing non-existent groups.
- Owner field migrating from an old group to a new group.
- User leaving a group while stale tokens or caches remain.
- Policy encountering new unrecognized permission names or resource types.
- Permission service unavailable: APIs must fail closed for sensitive resources.

Never let policies fall back to allow when identity/group memberships cannot be resolved or the permission service is unreachable. Public data may have an explicit allow policy; for restricted data, permission evaluation failures must result in safe denial.

## 11. Regression Tests for Custom Plugins

If a plugin stores its own data, define permissions and rules for its resources. For example, a Release plugin:

- `release.record.read`: read release records.
- `release.record.create`: create release records.
- `release.record.update`: update status.
- `release.record.delete`: delete records.

Resource rules can inspect `entityRef`, owner groups, or classification. When using conditional permissions, the plugin must translate conditions into matching query filters applied prior to pagination.

Minimum test matrix:

| Action | Owner | Same-Team Member | Other Team | Anonymous |
| --- | --- | --- | --- | --- |
| Read record | Allow | Allow per policy | Deny | Deny |
| List records | Only permitted records | Only permitted records | No restricted records | Deny |
| Update status | Allow per policy | May deny | Deny | Deny |
| Delete record | Per granted role | Deny by default | Deny | Deny |
| Export history | Only permitted data | Only permitted data | Deny | Deny |

If your real policy differs from this table, update test expectations to match the approved policy. Never let admin or service account privileges leak implicitly to normal users.

## 12. Organizing the Test Suite

Layer the test suite to combine fast feedback with end-to-end verification:

| Layer | Subject | Goal |
| --- | --- | --- |
| Unit tests | Permission policies, rules, transformers, collators | Accurate decisions and filters |
| Service tests | Repository/data layer | Queries return no records outside the filter |
| Backend integration tests | Catalog/custom API routes | Tokens and permissions enforced on HTTP requests |
| Search integration tests | Collators, indexers, query API | Restricted documents neither indexed nor served to wrong users |
| E2E tests | Browser and backend running together | UI, direct routes, and APIs share consistent security behavior |
| Regression tests | Marker sets and identity fixtures | Previously fixed leaks never recur |

### Example Permission Rule Unit Test

Pseudo-test illustrating owner rule logic:

```ts
describe('isOwnedByAllowedGroup', () => {
  it('allows a resource owned by one of the user groups', () => {
    expect(
      isOwnedByAllowedGroup(
        { ownerRef: 'group:default/billing' },
        ['group:default/billing'],
      ),
    ).toBe(true);
  });

  it('denies a resource owned by another group', () => {
    expect(
      isOwnedByAllowedGroup(
        { ownerRef: 'group:default/billing' },
        ['group:default/platform'],
      ),
    ).toBe(false);
  });
});
```

In the Backstage permission framework, custom rules typically implement `apply` for in-memory resource checks and `toQuery` for translating conditions into data-source filters. Test both paths to keep in-memory checks and database queries semantically identical. See [Defining Custom Permission Rules](https://backstage.io/docs/permissions/custom-rules/).

### Example Repository Filter Test

```ts
it('applies the authorization filter before pagination', async () => {
  const result = await releaseStore.list({
    filter: { ownerRef: 'group:default/billing' },
    limit: 2,
  });

  expect(result.items).toHaveLength(2);
  expect(
    result.items.every(
      item => item.ownerRef === 'group:default/billing',
    ),
  ).toBe(true);
  expect(result.totalItems).toBe(3);
});
```

Fixtures must include records across multiple owners and exceed `limit`, so tests catch implementations that filter after pagination. If a filter runs over only two records from the same owner, ordering bugs stay hidden.

## 13. Pre-Merge Verification Workflow

Any pull request changing permission policies, Catalog collators, TechDocs collators, or API routes should execute:

1. Identify affected resources and data.
2. Confirm policy and identity fixtures accurately represent users/groups.
3. Run unit tests for permission rules and condition transformers.
4. Run backend integration tests with anonymous, allowed, and denied users.
5. Run Search integration tests after indexing fixtures.
6. Call APIs directly using each user's token rather than testing only the UI.
7. Verify pagination, total counts, filters, cursors, and direct ID lookups.
8. Scan responses, search results, and test logs for synthetic sensitive markers.
9. Verify caches and indices after revoking permissions.
10. Run E2E smoke tests in a near-production environment.

In CI, separate fast jobs (unit/type) from integration jobs (backend/search) so developers receive early feedback. Security regression tests must be mandatory before merge whenever changes touch authorization, collators, search queries, or API responses.

## 14. Troubleshooting

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| UI hides component yet API still returns data | Only frontend guard present | Call endpoint directly with an unauthorized user token |
| Anonymous user can read entities | Unprotected endpoint or allow-all policy | Check permission integration and active policy module |
| List filters properly yet direct lookup returns record | Lookup route omits the same permission check | Test UIDs, entity references, and auxiliary routes |
| Catalog is secure yet Search leaks content | Collator indexes restricted content or Search query lacks ACL filters | Inspect indexed documents and Search API responses |
| Search filter fails to block other teams' data | Collator filter is global, not per-user policy | Inspect query-time authorization by identity |
| `totalItems` is suspiciously high | Count computed before applying permission filter | Apply filter in data source before counting/paginating |
| Revoked permission still surfaces in Search | Stale index/cache | Inspect collator schedule, index aliases, caches, and revocation paths |
| Bob receives Alice's cached response | Cache key omits security scope | Run identical query across multiple users and compare with shared cache disabled |
| Restricted TechDocs link blocked yet assets open directly | Static storage/public bucket lacks matching permissions | Request asset URLs directly and inspect storage access policies |
| Permission service errors yet API still serves data | Fail-open fallback | Simulate timeout/outage and require fail-closed behavior |
| Tests pass only on mocks | Mocks bypass real middleware or policies | Add backend integration tests against permission backend |
| Logs contain restricted markers | Logging middleware dumps bodies/responses or exceptions | Scan test logs and redact sensitive fields |

## 15. Search and API Security Acceptance Checklist

- [ ] Classified public, team-only, restricted, and secret data.
- [ ] Mapped all sources, collators, indices, APIs, and frontend consumers.
- [ ] Verified authentication and authorization are tested independently.
- [ ] Not relying on frontend hiding/filtering to protect data.
- [ ] Real permission policy installed with no unintended allow-all fallback.
- [ ] `catalog.entity.read` tested with authorized and denied users.
- [ ] Custom APIs enforce resource- and action-level permissions.
- [ ] Direct lookups, lists, full-text queries, exports, and auxiliary routes share identical permission scopes.
- [ ] Conditional filters apply in the data source before pagination and counting.
- [ ] Search collators do not index secrets or restricted data outside design scope.
- [ ] Search API tested directly across multiple identities.
- [ ] Titles, snippets, text, locations, facets, counts, and cursors leak no restricted data.
- [ ] Indices/caches verified after owner or group membership changes.
- [ ] Cache keys and invalidations respect user/security scope.
- [ ] Logs, traces, metrics, and error responses contain no sensitive markers.
- [ ] Static assets and TechDocs storage enforce appropriate access permissions.
- [ ] Permission service outages fail closed for private resources.
- [ ] Unit, integration, search regression, and E2E tests pass.

## 16. Hands-On Exercise

**Context:** A Backstage portal has two teams: Billing and Platform. The Catalog stores Component metadata; TechDocs stores internal runbooks; Search indexes both Catalog and TechDocs. A recent change caused Search results to show the title of a Billing runbook to a Platform user, even though the frontend entity page still hid the docs tab.

**Requirements:**

1. Create two identity fixtures—Alice in Billing and Bob in Platform—plus an admin fixture.
2. Create a Catalog Component and a TechDocs page for each team, each tagged with distinct markers.
3. Identify `catalog.entity.read` and any custom permissions needed for TechDocs/Release APIs in the app.
4. Inspect the active permission policy; remove allow-all if it is not the intended production policy.
5. Call the Catalog API directly as Alice, Bob, and anonymous; test lists, direct lookups, full-text queries, `fields`, and pagination.
6. Run Catalog/TechDocs collators and inspect the Search index for restricted documents or secret markers.
7. Call the Search API directly with Alice's and Bob's tokens; inspect titles, snippets, text, locations, facets, counts, and cursors.
8. Change ownership of the Billing entity and revoke Alice's access; verify caches and indices during the transition window.
9. Write tests for direct TechDocs asset URLs and export endpoints.
10. Simulate an unavailable permission service; verify private APIs do not fail open.
11. Scan responses and logs for synthetic markers to confirm zero leaks.
12. Add regression tests to CI and capture evidence for each identity.

**Completion criteria:** users read only policy-permitted data; direct APIs cannot bypass permissions; Search returns no restricted documents; pagination/counts/facets reveal no hidden resources; revoked permissions take effect within the agreed revocation SLA; caches/logs/assets create no secondary leak channels.

## 17. Self-Check Questions

1. How does authentication differ from authorization?
2. Why does a valid Bearer token not prove a user may read every Search document?
3. Why is hiding a component with `RequirePermission` insufficient to secure an API?
4. What kind of resource does `catalog.entity.read` protect?
5. Why must you test direct lookups alongside list queries?
6. Is a Catalog collator filter equivalent to per-user authorization?
7. Why shouldn't unauthorized records be filtered out after pagination?
8. How can Search titles, snippets, facets, and `totalItems` leak information?
9. What must be tested in caches and Search indices when group memberships change?
10. Why must permission service outages fail closed for private resources?

**Hints:** authentication identifies the caller while authorization decides what they can do; Bearer proves identity only; frontend guards can be bypassed; `catalog.entity.read` guards Catalog entity reads when permission integration is enabled; direct lookups take a different API path; collator filters are global index filters; filter before pagination/counting to avoid leaking counts; snippets/facets/titles reveal hidden content; check stale indices/caches after revocation; permission service errors must never default to allow.

## References

- [Backstage – Permissions Overview](https://backstage.io/docs/permissions/overview/) — authentication, authorization, and the permission framework.
- [Backstage – Permission Concepts](https://backstage.io/docs/permissions/concepts/) — policy decisions, enforcement, resource rules, and conditional decisions.
- [Backstage – Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/) — policies, identity resolvers, and the allow-all policy.
- [Backstage – Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/) — `authorize` and `authorizeConditional` in backend plugins.
- [Backstage – Authorizing Access to Paginated Data](https://backstage.io/docs/permissions/plugin-authors/04-authorizing-access-to-paginated-data/) — filtering data via conditional decisions at the data source.
- [Backstage – Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/) — entity queries, `fields`, filtering, `limit`, and cursors.
- [Backstage – catalogEntityReadPermission](https://backstage.io/api/stable/variables/_backstage_plugin-catalog-common.plugins_catalog-common_src_alpha.catalogEntityReadPermission.html) — permission for reading Catalog entities.
- [Backstage – Search Concepts](https://backstage.io/docs/features/search/concepts/) — documents, indices, collators, decorators, and query contexts.
- [Backstage – Search Collators](https://backstage.io/docs/features/search/collators/) — Catalog/TechDocs collators, scheduling, and filters.
- [Backstage – Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/) — custom Search APIs and `entityTransformer`.
- [Backstage – Search API Authentication](https://backstage.io/docs/features/search/api/search/) — Bearer authentication on the Search backend.
- [Backstage – Search Query API](https://backstage.io/docs/features/search/api/query/) — Search query endpoint.

Backstage Search, Catalog, and permission integration can vary across releases and plugin versions. Before applying these patterns, verify which policy your backend app runs, which plugins integrate with the permission framework, and where Search query endpoints enforce authorization. Test APIs and search indices directly in a production-like environment; never infer security purely from the UI.

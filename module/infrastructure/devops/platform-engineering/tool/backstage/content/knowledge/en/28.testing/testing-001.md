# Designing Tests by Portal Functionality and Integration Boundaries

## 1. Objectives of Testing DEVOPS_BACKSTAGE

DEVOPS_BACKSTAGE builds a developer portal combining the Software Catalog, ownership metadata, Software Templates, TechDocs, plugins, and DevOps tools. Because the portal aggregates data from multiple systems, quality cannot be verified merely by confirming that a React page renders successfully. You must test the business workflows developers execute, the data flowing across integration boundaries, and the permissions each role is allowed to use.

This lesson focuses on designing tests by portal functionality and integration boundaries. The goal is to turn product requirements into executable scenarios, select the right testing layer, create representative data, verify both success and failure behaviors, and integrate critical checks into CI.

A good test plan must answer:

1. Can developers find the right service, API, owner, and documentation?
2. Does the Catalog ingest, normalize, and update entities accurately?
3. Does a template create a repository and register the entity with accurate metadata?
4. Does TechDocs build, publish, navigate, and display the correct documentation version?
5. Do authentication and authorization properly protect functionality and data?
6. Do plugins exchange data according to contracts with the backend and DevOps systems?
7. Does the portal handle timeouts, rate limits, missing data, and external system outages?
8. Does behavior remain accurate as data grows, multiple users operate concurrently, or the backend runs multiple instances?

The scope includes unit, component, API contract, integration, end-to-end, security, reliability, performance, and accessibility testing. Examples use **payment-service** as the sample service in DEVOPS_BACKSTAGE.

## 2. Turning Portal Requirements into Test Criteria

Do not start with a disconnected list of test cases. Start from functionality, user roles, input data, observable outcomes, and the relevant system boundaries.

### 2.1. Testable Requirement Template

A requirement should include the following parts:

| Component | Question |
| --- | --- |
| Actor | Who performs it: developer, service owner, platform engineer, or admin? |
| Preconditions | Which entity, identity, permission, template, or integration must exist? |
| Action | What operation does the user or system perform? |
| Expected result | What result is displayed or persisted? |
| Negative result | What happens when permissions are missing, data is missing, or a provider fails? |
| Boundary | Which Catalog, Scaffolder, TechDocs, or external system does the feature call? |
| Evidence | Which UI, API, database, log, or audit event confirms the result? |

Example requirement:

> A service owner can open the `payment-service` Component, view the `team-payments` owner, read TechDocs, and check deployment status if they have view permission.

Test criteria:

- The entity has the correct Component kind, namespace, and owner.
- The entity page displays the correct owner relation.
- The TechDocs link opens the documentation for the correct entity.
- The deployment plugin queries the right external resource ID.
- A user allowed to view the data sees the status.
- An unauthorized user receives no data via the API even if they try calling the endpoint directly.
- If the deployment provider times out, the UI shows an understandable error state and does not display stale data as if it were just updated.

### 2.2. Core Functionality Matrix

| Portal Function | Behavior to Verify | Integration Boundary |
| --- | --- | --- |
| Software Catalog | Search, filter, open entity, view relations | Catalog API, entity providers, processors |
| Ownership | Display owner, team, and members | Catalog relations, identity provider |
| Software Templates | Validate input, run task, publish repository, register entity | Scaffolder, actions, Git provider, Catalog |
| TechDocs | Build, publish, open docs, navigate pages | TechDocs builder, publisher, storage, Catalog |
| Authentication | Sign in, sign out, identity mapping | OIDC/OAuth provider, sign-in resolver |
| Authorization | Hide/allow actions per policy | Permission framework, backend plugin |
| DevOps integrations | Display pipelines, quality, deployments, clusters | Git, CI, SonarQube, Kubernetes, Argo CD |
| Plugin navigation | Open page/tab/card on the right route | Frontend extension, route ref, backend API |
| Portal operations | Sync, refresh, scheduled tasks | Scheduler, database, cache, logging |

### 2.3. Measurable Acceptance Conditions

Avoid vague criteria like "Catalog works well." Replace them with concrete conditions:

- When searching for `payment-service`, the results include the entity ref `component:default/payment-service`.
- Results contain only entities matching the selected kind/owner filters.
- Every production Component has a valid owner per the data convention.
- A template creates a repository with the approved name and visibility from the input.
- The Catalog entity is registered after publishing succeeds.
- The TechDocs link returns the documentation for that exact entity, not pointing to another service.
- The API returns 403 when the user lacks the corresponding permission.
- When the Git provider returns 429, the plugin does not send a continuous request loop.
- When the backend cannot reach a provider, the portal displays an error and preserves data state with a clear timestamp.

## 3. Layered Testing Strategy

Each layer verifies a different kind of risk. Use lower layers for fast logic checks and higher layers for high-value integration flows.

| Layer | Scope | Common Tools | Frequency |
| --- | --- | --- | --- |
| Unit | Mappers, validators, policy helpers, business logic | Jest or workspace test runner | Every change |
| Component | UI, interactions, loading/error states | React Testing Library, Backstage test utilities | Every change |
| API contract | Request/response, schemas, and error mapping | Jest, MSW, schema validator | Every change or every contract change |
| Integration | Catalog, Scaffolder, TechDocs, database, and provider adapters | Backend test utilities, test database, MSW | Every PR |
| End-to-end | Developer journeys across the portal | Playwright or equivalent browser tool | Main PRs, nightly, or pre-release |
| Non-functional | Security, performance, reliability, accessibility | DAST/SAST, load tests, axe, and runtime observation | Scheduled and pre-release |

### 3.1. Test Pyramid

~~~mermaid
flowchart TD
    E2E["End-to-end: developer flows across portal"]
    INT["Integration: Catalog, Scaffolder, TechDocs, providers"]
    CONTRACT["Contract: API, entity schema, provider response"]
    COMPONENT["Component: UI, permission state, interaction"]
    UNIT["Unit: validation, mapping, business rules"]
    E2E --> INT
    INT --> CONTRACT
    CONTRACT --> COMPONENT
    COMPONENT --> UNIT
~~~

Unit tests should make up the majority because they are fast and make root causes easy to pinpoint. E2E tests should be fewer in number but represent critical journeys such as scaffolding a new service or viewing a Component's deployment. Do not use E2E tests to repeat every edge case already covered by unit/API tests.

### 3.2. Choosing the Right Layer

- Rule mapping entity annotations to external resource IDs: unit test.
- Card displaying loading and error states: component test.
- Frontend sending requests to the right endpoint and handling 429: API interaction test with MSW.
- Catalog processor reading a descriptor and generating relations: integration test.
- Template creating a repository and then registering a Catalog entity: integration or E2E test.
- Developer signing in, finding a service, opening TechDocs, and viewing pipelines: E2E test.
- API not leaking data when a user is denied: backend authorization integration test.

## 4. Designing the Test Environment

Backstage is an application integrating many services, so the test environment must keep dependencies and data under control.

### 4.1. Environments

| Environment | Purpose | Data and Dependencies |
| --- | --- | --- |
| Unit/component | Fast logic and UI verification | Fixtures/fakes/mocks, no real provider connections |
| Local integration | Verify plugins and database | Test database, MSW, or fake provider containers |
| CI | Verify every change | Pinned dependency versions, deterministic seed data |
| Staging | Verify near-production configuration | Sandbox Git/CI/Argo CD/Kubernetes, dedicated credentials |
| Production smoke | Post-deployment verification | Read-only synthetic checks, no creating/deleting real resources |

Never use production tokens or real repositories for tests that create or delete resources. For providers without a sandbox, use a mock server or test double at the adapter boundary.

### 4.2. Configuration Control

- Separate `app-config.test.yaml`, local, and staging configurations by purpose.
- Inject secrets from a CI secret store or secret manager.
- Never commit tokens, private keys, passwords, or kubeconfigs.
- Pin plugin and provider SDK versions in the test pipeline.
- Use explicit mock endpoints; block unintended outbound network calls in unit/component tests.
- Record schema and fixture versions so failing tests can be reproduced.

### 4.3. Avoiding Environment-Dependent Tests

Tests should not depend on wall-clock time, public DNS, production GitHub data, or suite execution order. Use a fixed clock, fake IDs, versioned fixtures, and mock responses. For tests requiring a database, create an isolated schema and clean up data after each test or use transaction rollbacks.

## 5. Data Model and Shared Fixtures

Fixtures should reflect common entities and relationships in a developer portal.

### 5.1. Component Fixture

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
  namespace: default
  description: Handles payment authorization and settlement
  tags:
    - java
    - spring-boot
  annotations:
    github.com/project-slug: acme/payment-service
    backstage.io/techdocs-ref: dir:.
    jenkins.io/job-full-name: production:payments/main
    sonarqube.org/project-key: payment-service
    backstage.io/kubernetes-id: payment-service
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
  system: system:default/commerce
  providesApis:
    - payment-api
~~~

This fixture illustrates an entity with metadata serving multiple plugins. When using it in tests, keep only the annotations that the feature under test actually needs; avoid giant fixtures that make tests hard to understand.

### 5.2. Group and User Fixtures

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-payments
  namespace: default
spec:
  type: team
  children: []
~~~

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: developer
  namespace: default
spec:
  profile:
    displayName: Platform Developer
    email: developer@example.test
  memberOf:
    - team-payments
~~~

Entity fixtures must have consistent relations. If a Component points to `group:default/team-payments`, the Group must exist, or the test must deliberately verify how the Catalog handles relations to entities that have not been ingested yet.

### 5.3. Fixture Conventions

- Entity refs must clearly specify namespace, kind, and name.
- Annotations must reflect mocked external resource IDs.
- Fixtures should have separate valid and invalid datasets.
- Do not share the same entity name across tests running in parallel against a shared database.
- Set fixed dates/times when testing lifecycle or expiry.
- Create fixtures for entities missing an owner, having a non-existent owner, having invalid annotations, and having duplicate locations.

## 6. Testing the Software Catalog

The Catalog is the central metadata source of the portal. Both the ingestion process and the developer experience using normalized data must be tested.

### 6.1. Ingestion and Parsing

Scenarios:

| Input | Expected Result |
| --- | --- |
| Valid descriptor | Entity is ingested |
| Missing `apiVersion` or `kind` | Rejected or validation error recorded |
| Missing `metadata.name` | Valid entity is not created |
| Owner does not follow valid entity ref format | Validation/processor handles per policy |
| Invalid annotation | Entity or processor reports error per schema |
| Unreachable location | Ingestion reports error, does not pretend to be updated |
| Updated entity | New metadata is reflected after refresh |
| Entity removed from source | Lifecycle/cleanup follows Catalog policy |

Test parsers, entity providers, processors, and the Catalog backend separately. If everything is tested in a single E2E test, it is difficult to tell whether a failure lies in the YAML descriptor, source location, or processor.

### 6.2. Entity Identity and Uniqueness

Catalog entities are identified by a canonical entity ref. Test:

- The same entity ref is updated instead of creating a duplicate record.
- Two entities in different namespaces can share a name without ambiguity.
- Different kinds are not treated as the same entity.
- Casing is normalized according to entity ref rules.
- Entity aliases or relations do not overwrite the original identity.

Example unit test for an entity ref builder helper:

~~~ts
describe('entity reference mapping', () => {
  it('builds a canonical component reference', () => {
    expect(
      toEntityRef({
        kind: 'Component',
        namespace: 'Default',
        name: 'Payment-Service',
      }),
    ).toBe('component:default/payment-service');
  });
});
~~~

`toEntityRef` is an illustrative helper belonging to the plugin code; in real implementations, you can use the entity reference utilities exported from the Backstage catalog model package.

### 6.3. Relations and Ownership

Verify relations such as:

- Component `ownedBy` Group.
- Group `hasMember` User.
- Component `partOf` System.
- Component `providesApi` API.
- Component `dependsOn` Resource or another Component.

Test both the relation direction and target entity ref. The owner displayed in the UI should point to an existing, navigable entity, unless business rules explicitly allow un-synced owners.

### 6.4. Search, Filter, and Pagination

Test scenarios:

- Search by entity name, title, description, and tag.
- Filter by kind, type, lifecycle, owner, and namespace.
- Combine multiple filters.
- No results found.
- Multi-page results and page navigation.
- Entity drops out of results when it no longer matches the filter.
- Search does not expose entities the user is not authorized to access if the application enforces permissions at this layer.

Test both API pagination and UI pagination with a sufficiently large dataset. Do not verify only the first page; bugs frequently appear when page tokens, sort order, or filters are preserved inconsistently.

### 6.5. Refresh and Lifecycle

Catalog entities can change when their source is updated. Test:

- Refreshing an entity location succeeds.
- Refreshing when the source times out or returns 404.
- New metadata replaces old metadata according to policy.
- Entities no longer managed by the source are handled according to lifecycle rules.
- Entities are not accidentally deleted due to a transient provider error.
- Repeated refresh tasks do not create duplicates.

## 7. Testing Ownership and Organization

Ownership tells developers who is responsible for a service. Wrong owners break incident routing, approvals, and action permissions.

### 7.1. Mapping Identity to Catalog User

The identity provider returns a subject/user ID, email, or claims. The Backstage sign-in resolver maps that identity to a User entity. Test:

- Valid user maps to the right entity ref.
- Non-unique emails are not used as unchecked identifiers.
- Users without a Catalog entity are handled per policy.
- Identity provider returns missing or malformed claims.
- Disabled users or users no longer in the organization.
- Group membership updates and corresponding relation changes.

### 7.2. Owner Resolution

| Case | Expected Result |
| --- | --- |
| Component has a valid Group owner | Owner link opens the correct Group |
| Component has a valid User owner | Owner link opens the correct User |
| Non-existent owner | Clear warning/validation shown |
| Deleted owner | Relation handled per policy, no stale link shown |
| User leaves Group | Membership updated after sync |
| Group renamed | Entity ref and relations updated per migration policy |

### 7.3. Testing Ownership-Based Permissions

Ownership metadata is not automatically an authorization policy. If the portal requires that only owners may deploy or edit a resource, test the permission policy on the backend:

- Owners have the proper scoped permissions.
- Non-owners are denied.
- Platform admins are allowed per policy.
- An owner of service A cannot operate on service B.
- New group membership takes effect after identity sync as designed.

Do not only test hiding buttons in the frontend. Call the API/action directly as an unauthorized user and confirm the backend rejects it.

## 8. Testing Software Templates and Scaffolder

Software Templates are self-service workflows with multiple side effects: validating inputs, running actions, creating repositories, writing files, publishing source, and registering entities in the Catalog. Both individual steps and the full workflow must be tested.

### 8.1. Form and Parameter Schema Verification

Test:

- Required fields cannot be left blank.
- Pattern/enum/minimum/maximum constraints are enforced.
- Default values are populated properly.
- Conditional fields appear based on selections.
- Secret fields are not rendered back in outputs/logs.
- Invalid inputs report errors on the right field.
- Users cannot submit values outside an allowlist if the backend must enforce restrictions.

### 8.2. Testing Actions

Each Scaffolder action should have dedicated tests for:

- Input schema and output schema.
- Happy path.
- Missing/invalid input.
- Provider returning errors.
- Insufficient permissions/credentials.
- Network timeout or rate limit.
- Whether retries create duplicate resources.
- Whether secrets are logged or included in action output.

Example testing an action function via dependency injection:

~~~ts
describe('publish repository action', () => {
  it('publishes the repository requested by the template', async () => {
    const provider = {
      createRepository: jest.fn().mockResolvedValue({
        remoteUrl: 'https://git.example/acme/payment-service',
      }),
    };

    const result = await publishRepository({
      provider,
      owner: 'acme',
      name: 'payment-service',
      visibility: 'private',
    });

    expect(provider.createRepository).toHaveBeenCalledWith({
      owner: 'acme',
      name: 'payment-service',
      visibility: 'private',
    });
    expect(result.remoteUrl).toContain('/payment-service');
  });
});
~~~

`publishRepository` is an illustrative business action. In a real plugin, mock the provider or API client used by the action; avoid calling a production Git provider in unit tests.

### 8.3. Testing Template Workflows

A template workflow should be verified in sequence:

1. Parameter form accepts the right input.
2. Fetch/render skeleton generates the expected files.
3. Action validates and creates the repository.
4. Publish action returns the right remote URL.
5. Catalog registration writes the entity descriptor with the right owner and annotations.
6. Task result displays links to the repository and entity.
7. When an intermediate step fails, the error is shown and task status reflects failure.

Do not only check that the task has status `completed`. Verify that the final repository and entity exist with the exact content, owner, lifecycle, and annotations.

### 8.4. Side Effects and Rollback

If publishing the repository succeeds but Catalog registration fails, the system may leave behind an unregistered repository. Tests need to verify:

- Task failure identifies the failed step.
- Retry or cleanup guidance is available.
- Retrying does not create a duplicate repository.
- Cleanup does not delete a repository that a user has already started using.
- Partial completion is clearly recorded.

Scaffolder does not automatically turn multiple external actions into an ACID transaction. Workflow design must account for partial failure and provide a reconciliation path.

### 8.5. Template Permissions

Test which groups can view a template, who can run it, who can create public/private repositories, and who is allowed to use sensitive actions. Verify authorization both at template visibility and at backend actions/providers.

## 9. Testing TechDocs

TechDocs brings technical documentation into the entity context. Testing must cover source discovery, building, publishing, storage, and reading experience.

### 9.1. Source Metadata and Discovery

Test:

- Component has a valid `backstage.io/techdocs-ref`.
- Descriptor points to the correct repository/path.
- Entities without a TechDocs source display an empty state.
- Non-existent or unreachable source.
- Updating the Catalog annotation causes the new TechDocs source to be used.
- Two different entities do not point to each other's docs due to an incorrect cache key.

### 9.2. Build and Publish

Scenarios:

- Valid MkDocs config.
- Missing or invalid `mkdocs.yml`.
- Navigation pointing to a non-existent file.
- Valid and invalid Markdown links/images.
- Uninstalled plugin/documentation dependency.
- Build succeeds but publisher/storage fails.
- Large documentation exceeding configured limits.

Build tests should use small, deterministic repository fixtures. Do not depend on the Internet or public package registries in every unit test.

### 9.3. Rendering and Navigation

Verify:

- Entity page has a TechDocs tab when the entity has docs.
- Navigation displays the correct items and hierarchy.
- Internal links open the right page.
- Heading anchors work.
- Code blocks and images render.
- Search index finds the content.
- Mobile layout and basic accessibility.
- Non-existent documentation displays an understandable state.

### 9.4. Versions and Caching

If the system uses versioned docs, test that each version displays the right source and links. When docs are updated, cache invalidation must surface the new version without deleting older versions still referenced per policy.

Do not cache sensitive content beyond its access permission scope. If TechDocs is hosted within an internal portal, verify authentication/authorization at the storage or proxy layer in alignment with the security model.

## 10. Testing Authentication and Authorization

Authentication establishes who the user is; authorization decides what the user is allowed to do. Both concepts require separate tests.

### 10.1. Authentication Tests

- Successful login with the configured identity provider.
- Callback includes valid state/nonce.
- Expired tokens or invalid signatures are rejected.
- Logout clears the session as designed.
- Resolver maps identity accurately to a Backstage User.
- Users missing an entity or required claims are handled safely.
- Temporarily unavailable provider returns an observable error without forging an identity.

### 10.2. Authorization Matrix

| Role | Catalog read | Run template | Deploy | Manage integrations |
| --- | --- | --- | --- | --- |
| Developer | Per policy | Assigned templates | Not by default | No |
| Service owner | Per policy | Assigned templates | Owned services | No |
| Platform engineer | Per policy | Can manage templates | Per policy | Per policy |
| Portal admin | Per policy | Per policy | Per policy | Admin access |
| Guest/anonymous | Allowed public data only | No | No | No |

The actual matrix must be defined according to the organization's permission policy. This table is a starting point for turning roles into test cases.

### 10.3. Testing the Deny Path

- Allowed user can perform the action.
- Denied user receives the appropriate error.
- User cannot call the backend endpoint directly to bypass the frontend.
- Entities in other namespaces/owners cannot be accessed accidentally.
- Permission API timeout or error does not default to allow.
- No data leaks in error bodies or logs.

Fail closed is the rule for sensitive operations: if the system cannot determine permissions, do not grant access by default.

## 11. Testing DevOps Integration Boundaries

Each integration plugin needs an adapter responsible for translating between the Backstage model and the provider's API. Testing adapters independently keeps external response structures from leaking into components.

### 11.1. Provider Matrix

| Provider | Portal Data | Scenarios to Test |
| --- | --- | --- |
| GitHub/GitLab | Repositories, pull requests, source locations | Private repo, 404, expired token, rate limit |
| Jenkins/GitHub Actions | Pipelines and build status | Non-existent job, running build, provider timeout |
| Kubernetes | Deployments, Pods, Services, and metrics | RBAC deny, cluster unavailable, unlabeled resources |
| SonarQube | Quality gates, issues, and metrics | Invalid project key, insufficient token scope, missing response fields |
| Argo CD | Applications and sync/health status | Non-existent app, invalid token, unmatched app selector |

### 11.2. Contract Tests

Contract tests verify the adapter sends the right request and interprets responses according to the provider's contract:

- Correct HTTP method, path, and query parameters.
- Authentication headers built from runtime credentials.
- Pagination handled completely.
- Provider responses validated before mapping.
- Error codes translated into appropriate domain errors.
- Optional fields do not crash the plugin.
- Provider API version changes are detected via contract fixtures.

Store sample responses scrubbed of secrets and personal data in fixtures. When a provider updates its API, update both contract tests and mappings together.

### 11.3. Do Not Pass Provider Responses Directly to the UI

Example adapter normalizing deployment status:

~~~ts
type DeploymentStatus = 'healthy' | 'degraded' | 'unknown';

function mapProviderHealth(value: string | undefined): DeploymentStatus {
  switch (value?.toLowerCase()) {
    case 'healthy':
    case 'ok':
      return 'healthy';
    case 'degraded':
    case 'unhealthy':
      return 'degraded';
    default:
      return 'unknown';
  }
}

describe('mapProviderHealth', () => {
  it.each([
    ['Healthy', 'healthy'],
    ['ok', 'healthy'],
    ['Degraded', 'degraded'],
    ['unhealthy', 'degraded'],
    [undefined, 'unknown'],
    ['new-provider-state', 'unknown'],
  ])('maps %s to %s', (input, expected) => {
    expect(mapProviderHealth(input)).toBe(expected);
  });
});
~~~

Explicit mapping ensures that even if the provider adds a new state, the UI still has a safe fallback.

### 11.4. Network Failures and Rate Limits

Test:

- DNS/connect timeout.
- Invalid TLS certificate.
- HTTP 401/403.
- HTTP 404.
- HTTP 429 and `Retry-After`.
- HTTP 5xx.
- Empty response body or invalid JSON.
- Oversized responses or responses exceeding pagination limits.

Retries should apply only to transient errors and must be bounded. Never retry authentication/authorization errors indefinitely. Caching can reduce load on providers, but it must have a clear TTL, invalidation strategy, and timestamp.

## 12. Testing Frontend and Backend Plugins

Frontend plugins handle presentation; backend plugins typically handle authenticating with providers, mapping data, and enforcing policies. Both sides must be tested against the API contract.

### 12.1. Frontend Components

Test:

- Loading, success, empty, error, and retry states.
- Correct entity context.
- Annotations or entity refs converted into the right queries.
- Links open the right external resource.
- Denied permissions hide or disable prohibited actions.
- UI remains usable when optional response fields are missing.
- Accessible names, keyboard navigation, and responsive layout.

### 12.2. Backend Routes

Test:

- Valid requests return the right schema.
- Missing/invalid parameters return appropriate status codes.
- Unauthorized users are rejected.
- Provider errors map to stable responses.
- Tokens, stack traces, or credentials are never returned in responses.
- Pagination, caching, and timeouts behave as configured.

### 12.3. Two-Sided Integration Testing

Use MSW or a mock server so the frontend sends real requests through its API client and receives controlled responses. Backend integration tests use fake providers to verify requests flow through adapters. A staging E2E test verifies real configuration and routing after lower layers pass.

Do not mock backend routes in every test and assume integration is complete. At least one suite must run through real backend routes and service implementations with mocked external dependencies.

## 13. API Contracts and Schema Validation

An API contract is the agreement between frontend, backend, and other consumers. Contracts must cover both success and error responses.

### 13.1. Request/Response Checks

For each endpoint, define:

- HTTP method and path.
- Authentication requirement.
- Permission requirement.
- Query/path/body schema.
- Success response schema.
- Error response schema.
- Pagination and sorting.
- Timeout and rate limit.
- Backward compatibility.

Example contract:

~~~json
{
  "entityRef": "component:default/payment-service",
  "status": "healthy",
  "revision": "abc123",
  "updatedAt": "2026-11-30T10:00:00.000Z"
}
~~~

Schema test:

~~~ts
it('accepts a valid deployment status response', () => {
  const result = deploymentStatusSchema.safeParse({
    entityRef: 'component:default/payment-service',
    status: 'healthy',
    revision: 'abc123',
    updatedAt: '2026-11-30T10:00:00.000Z',
  });

  expect(result.success).toBe(true);
});
~~~

`deploymentStatusSchema` is a plugin-defined schema. Use JSON Schema, Zod, or the validator standardized in the project; do not introduce another validation library if existing Backstage packages already provide the needed schema utilities.

### 13.2. Backward Compatibility

When extending an API:

- New fields should be optional if older consumers cannot be updated simultaneously.
- Do not change the meaning of existing fields without updating the version/contract.
- Test consumers with responses missing new fields.
- Test producers not returning fields outside the schema if strict policy requires it.
- Maintain fixtures for supported provider versions.

## 14. End-to-End Tests Along Developer Journeys

E2E tests should reflect how developers use the portal from start to finish. You do not need to cover every variant; pick representative journeys and high-risk integration points.

### 14.1. Journey: Finding and Understanding a Service

1. Developer signs in.
2. Opens Software Catalog.
3. Searches for `payment-service`.
4. Filters by `Component` and `production`.
5. Opens the entity page.
6. Verifies owner `team-payments`, lifecycle, and system.
7. Opens TechDocs.
8. Opens repository and API links.

Expected result: entity ref and relations are accurate, links do not point to the wrong resource, and docs match the entity.

### 14.2. Journey: Creating a New Service

1. Developer opens Create.
2. Selects the service template.
3. Fills in name, owner, lifecycle, system, and repository visibility.
4. Submits the form.
5. Monitors task progress.
6. Verifies the repository is created.
7. Verifies `catalog-info.yaml` has the right metadata.
8. Verifies the Catalog entity is registered.
9. Opens the entity and reads TechDocs.

Expected result: repository and Catalog entity point to the same service, owner is accurate, and task results link to the resources.

### 14.3. Journey: Tracking Deployments

1. Service owner opens the Component.
2. Selects the CI/CD or Deployment tab.
3. Portal calls the backend plugin.
4. Backend authenticates with the provider.
5. Adapter maps status.
6. UI displays status and timestamp.
7. User opens the pipeline or Argo CD application link.

Expected result: status is accurate, timestamp is meaningful, external link points to the right host, and unauthorized users cannot view restricted data.

### 14.4. Journey: Permission Denied

1. Developer signs in with a user who is not an owner.
2. Opens the service entity.
3. Attempts a deploy or resource modification action.
4. Frontend hides/disables the action per policy.
5. Sends a direct request to the backend endpoint.

Expected result: backend still returns deny, performs no side effects, and leaks no data in the response.

### 14.5. E2E Sequence Diagram

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant UI as Backstage Portal
    participant Cat as Catalog
    participant Scaf as Scaffolder
    participant Git as Git Provider
    participant Docs as TechDocs
    participant CI as CI/CD Provider

    Dev->>UI: Sign in and open Create
    UI->>Scaf: Submit template parameters
    Scaf->>Git: Create repository and publish files
    Git-->>Scaf: Repository URL
    Scaf->>Cat: Register catalog-info.yaml
    Cat-->>UI: Component entity ingested
    Dev->>UI: Open Component
    UI->>Docs: Load TechDocs
    Docs-->>UI: Component documentation
    UI->>CI: Fetch pipeline/deployment status
    CI-->>UI: Status and links
    UI-->>Dev: Render complete service page
~~~

## 15. Security Testing

A developer portal centralizes metadata and access across many systems. Security tests must cover displayed data, actions, and backend endpoints.

### 15.1. Secret Handling

- No tokens in the frontend bundle.
- No tokens in Catalog annotations or entity specs.
- No secrets written to Scaffolder task logs.
- No secrets present in task outputs.
- Error responses do not echo request headers or credentials.
- Fixtures use fake secrets and never real credentials.

### 15.2. SSRF and Endpoint Validation

If a plugin accepts URLs from entity annotations or user input, test:

- Only allowlisted hosts can be accessed.
- Loopback, private networks, and cloud metadata endpoints are rejected per policy.
- Unsupported schemes are rejected.
- Redirects cannot bypass the allowlist.
- URLs are parsed/normalized before validation.
- DNS rebinding and redirect behavior are addressed at the adapter/network layer.

### 15.3. Authorization Bypass

- Attempt direct API calls when the UI hides an action.
- Swap the entity ref in requests to access another service.
- Modify namespace, owner, or resource ID.
- Send permission requests with altered scopes.
- Verify the backend never trusts client-supplied roles or owners.

### 15.4. Input and Output

- Test for XSS in entity descriptions, docs titles, and provider responses.
- Test for path traversal in file paths or docs sources.
- Validate template inputs when used as repository names, branches, or paths.
- Limit input and response sizes.
- Never render arbitrary HTML from providers without sanitization.

## 16. Testing Reliability and External System Failures

The portal must display trustworthy status even when a provider is unavailable.

### 16.1. Fault Injection Matrix

| Simulated Fault | Expected Behavior |
| --- | --- |
| Provider timeout | Request finishes within configured timeout; UI shows error |
| Provider returns 429 | Bounded backoff; no request storm created |
| Provider returns 500 | Error logged and stably mapped |
| Database unavailable | Backend returns appropriate error; never reports success |
| Catalog refresh fails | Old entity is not accidentally deleted on transient error |
| TechDocs storage error | UI reports docs are temporarily unavailable |
| Scheduler task timeout | Next run is safe thanks to idempotency/checkpoints |
| Backend restarts mid-workflow | Task can be reconciled or retried per design |

### 16.2. Retries, Caching, and Stale Data

Test bounded retries with jitter for transient errors. For caching:

- Verify cache hits and misses.
- Verify TTL.
- Verify invalidation after updates.
- Do not return stale data without displaying a timestamp.
- Never use a cache key lacking entity ref or tenant scope.

If a provider fails and the UI shows cached data, clearly display the last updated timestamp and distinguish stale state from freshly confirmed healthy state.

### 16.3. Idempotency

Operations creating repositories, registering entities, and updating inventory need repeatability tests:

- Do not create two repositories with the same name.
- Do not create two Catalog entities with the same entity ref.
- Do not overwrite a newer revision with an older revision.
- Retrying after partial failure resumes from a checkpoint or reconciles properly.
- Triggering a scheduled task twice produces no unintended side effects.

## 17. Testing Performance and Scalability

Do not only measure home page speed. Identify the portal's hotspots:

- Catalog search with a large number of entities.
- Entity pages calling multiple plugins concurrently.
- Scaffolder tasks running in parallel.
- TechDocs building and storage.
- Rate-limited provider APIs.
- Scheduled tasks syncing full inventory.

### 17.1. Metrics to Track

| Metric | Meaning |
| --- | --- |
| p50/p95/p99 latency | Response times by percentile |
| Request rate | Requests per second |
| Error rate | Percentage of failing requests |
| Catalog query duration | Search/filter execution time |
| Scaffolder queue/task duration | Wait and execution time for templates |
| TechDocs build duration | Documentation build time |
| Provider latency/rate-limit | External system performance and limits |
| Memory/CPU | Backend/frontend resource consumption |
| Cache hit ratio | Caching effectiveness |

### 17.2. Load Scenarios

- Scale entity count from small to projected capacity.
- Concurrent search/filtering across many users.
- Opening entity pages containing multiple plugin cards.
- Running multiple templates in parallel within bounds.
- Triggering multiple TechDocs builds simultaneously.
- Simulating slow and rate-limited providers.
- Running scheduled tasks during active user traffic.

Do not set arbitrary performance thresholds. Establish a baseline from a production-like staging environment, define SLOs based on portal needs, and monitor trends across runs.

## 18. Testing Accessibility and User Experience

The portal must be usable via keyboard, screen readers, and various screen sizes.

Test:

- Each page has a logical heading hierarchy.
- Links and buttons have accessible names.
- Tabs have focus indicators.
- Template forms have labels and error messages bound to the right fields.
- Dialogs manage focus and can be closed via keyboard.
- Loading/error states are announced through appropriate live regions.
- Status colors are not the sole signal.
- Tables/lists have appropriate semantics.
- Responsive layouts do not drop critical actions.

Use automated accessibility checks to catch common errors, then manually test key keyboard and screen reader flows. Automated scans do not guarantee full accessibility.

## 19. Test Data, Isolation, and Cleanup

Integration tests often create entities, repositories, or tasks. Without data isolation, suites become flaky and pollute environments.

### 19.1. Isolation Rules

- Each test creates its own entity ref or namespace.
- Use dedicated sandbox repositories keyed by run ID.
- Do not share mutable task state across tests.
- Reset MSW handlers and mock call histories.
- Use isolated database schemas/transactions.
- Clean up external test resources in `afterEach`/`finally`.
- Cleanup must use an allowlist and delete only test-created resources.

### 19.2. Synthetic Test Data

Synthetic data should represent scenarios such as:

- A new service without an owner.
- A production service with complete owner/team/system metadata.
- APIs and Resources linked to a Component.
- Entities with valid provider annotations.
- Entities with invalid or missing annotations.
- Users belonging to multiple Groups.
- Templates creating private repositories.
- TechDocs sources with multiple pages and internal links.

Never copy customer data or production secrets into fixtures. If realistic data is needed, anonymize it and strip tokens, real emails, and sensitive internal hostnames.

### 19.3. Safe Cleanup

Cleanup must know exactly which resources were created by the test. Use labels/prefixes like `e2e-run-id` or metadata markers in the sandbox. Avoid broad wildcards that could delete other users' repositories or entities.

## 20. Organizing CI and Release Gates

Pipelines should give fast feedback on simple errors and allocate slower tests to appropriate stages.

~~~mermaid
flowchart TD
    PR["Pull request"] --> LINT["Lint, typecheck, format"]
    LINT --> UNIT["Unit + component tests"]
    UNIT --> CONTRACT["API/entity/provider contract tests"]
    CONTRACT --> INTEGRATION["Backend integration tests"]
    INTEGRATION --> BUILD["Build frontend/backend"]
    BUILD --> E2E["Critical E2E journeys"]
    E2E --> SECURITY["Security and accessibility checks"]
    SECURITY --> GATE{"Release gates pass?"}
    GATE -->|No| FIX["Report failure and fix"]
    GATE -->|Yes| STAGE["Deploy staging and smoke test"]
    STAGE --> PROD["Production release"]
~~~

### 20.1. Suggested Stages

| Stage | Checks | Gate |
| --- | --- | --- |
| Fast feedback | Lint, typecheck, unit, component | Required on every PR |
| Contract | API schemas, entity descriptors, provider fixtures | Required on PRs changing contracts |
| Integration | Catalog, Scaffolder, TechDocs, database, backend routes | Required before merge |
| Build | Frontend/backend production build | Required before merge |
| E2E | Journeys for finding services, creating services, viewing deployments | Required for release candidates |
| Security | Dependency scans, secret scans, authorization tests, relevant DAST | Required per policy |
| Accessibility | Automated scan and keyboard smoke tests | Required for modified pages/flows |
| Performance | Load tests and baseline comparisons | Nightly or before major releases |
| Staging smoke | Provider sandbox and deployment configuration | Required before production |

### 20.2. Flaky Test Policy

- Never retry failing tests indefinitely just to make a pipeline green.
- Record test name, environment, seed, and artifacts on failure.
- Triage test failures vs. product defects vs. environment errors.
- Assign an owner and deadline for fixing flaky tests.
- Never skip security or permission tests just because they are occasionally slow.
- Only quarantine a test after filing a ticket, assigning an owner, and putting an alternative check in place.

## 21. Coverage and Traceability Management

Coverage is a supporting signal, not the sole objective. 100% line coverage can still miss an authorization bypass or a broken workflow.

Track:

- Requirements linked to test cases.
- Test cases assigned to layers and owners.
- Critical journeys covered by E2E.
- API contracts covered by consumer/producer tests.
- Permission matrix covering allow and deny cases.
- External providers having fixtures for both success and failure.
- Regression bugs having tests preventing recurrence.

### 21.1. Sample Traceability Matrix

| Requirement | Unit/Component | Contract/Integration | E2E |
| --- | --- | --- | --- |
| Catalog finds right Component | Search mapping/filter | Catalog query | Find and open `payment-service` |
| Owner displayed accurately | Entity ref mapper | Catalog relations | Open owner from entity page |
| Template creates service | Parameter/action validation | Git publish + Catalog registration | Create a new service |
| TechDocs matches entity | Source resolver | Builder/publisher/storage | Open docs from entity |
| Only owners can deploy | Permission UI state | Backend permission | Owner vs. non-owner users |
| Provider errors handled | Error mapper | Adapter contract | Open tab when sandbox provider errors |

When requirements change, update both acceptance criteria and related tests. Outdated tests must be intentionally updated or removed rather than keeping misleading assertions.

## 22. Portal Testing Troubleshooting

| Symptom | Possible Cause | Investigation Steps |
| --- | --- | --- |
| Component test missing Backstage context | Rendering component with plain React Testing Library | Use test app wrapper or appropriate providers |
| Catalog test creates no relations | Fixture missing target entity or invalid owner ref | Check entity ref, namespace, and related fixtures |
| Entity missing from search | Location not ingested yet or wrong filter | Check ingestion state, kind/type, and query |
| Scaffolder task fails after publish | Catalog registration or subsequent action errored | Check task log, output, and external side effects |
| Retries create duplicate repositories | Action is not idempotent | Use unique names, lookup/reconcile before creating |
| TechDocs link returns 404 | Invalid annotation/path or publish location | Check source ref, build output, and storage URL |
| Permission test always allows | Mock policy not injected or default fake allows | Check API mocks and backend policy |
| E2E test is flaky | Shared data, fixed sleeps, or live provider | Use isolated fixtures, state-based waits, and sandboxes |
| Provider adapter test passes but UI breaks | Contract mismatch between backend and frontend | Inspect response schema and component state |
| Test passes locally but fails in CI | Environment variables, timezone, dependencies, or race | Pin env/clock/versions and save artifacts |
| Search slow under heavy load | Missing query index or inefficient pagination | Measure queries, inspect plans, and profile backend |
| Stale TechDocs after publish | Wrong cache key/TTL/invalidation | Check storage path and cache invalidation |

## 23. Comprehensive Exercise

Design and implement a test suite for the journey of creating and operating `payment-service` in DEVOPS_BACKSTAGE.

1. Create Component, API, Resource, Group, and User fixtures.
2. Test Catalog descriptor ingestion, relations, and ownership.
3. Test search/filtering by kind, owner, and lifecycle.
4. Test template forms with valid and invalid inputs.
5. Mock the Git provider and test the repository publish action.
6. Test Catalog registration after publishing.
7. Build TechDocs from a fixture repository and verify navigation/links.
8. Mock the CI/CD provider returning healthy, running, failed, 429, and timeout.
9. Test backend adapter mapping and frontend status components.
10. Build an authorization matrix for developer, owner, platform engineer, and guest.
11. Test direct API denial when a user lacks permission.
12. Write an E2E test to create a service, open the entity, read TechDocs, and view deployments.
13. Run security checks for secret leakage, SSRF, and input validation.
14. Run performance tests on Catalog search and multi-plugin entity pages.
15. Place unit, component, contract, integration, and E2E tests in the right CI stages.
16. Document traceability from requirements to tests and regression bugs.

**Expected outcome:** learners can design a test strategy traceable from portal requirements to execution evidence; test Catalog, ownership, Scaffolder, TechDocs, authentication/authorization, and DevOps integrations at the right boundaries; and evaluate security, reliability, performance, and developer experience prior to release.

## References

- [Backstage – Testing](https://backstage.io/docs/)
- [Backstage – Software Catalog](https://backstage.io/docs/features/software-catalog/)
- [Backstage – Software Templates](https://backstage.io/docs/features/software-templates/)
- [Backstage – TechDocs](https://backstage.io/docs/features/techdocs/)
- [Backstage – Permission Framework](https://backstage.io/docs/permissions/overview/)
- [Backstage – Backend System](https://backstage.io/docs/backend-system/)
- [Backstage – Frontend System](https://backstage.io/docs/frontend-system/)
- [React Testing Library](https://testing-library.com/docs/react-testing-library/intro/)
- [Mock Service Worker](https://mswjs.io/docs/)
- [Playwright – Best Practices](https://playwright.dev/docs/best-practices)
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/)
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/)

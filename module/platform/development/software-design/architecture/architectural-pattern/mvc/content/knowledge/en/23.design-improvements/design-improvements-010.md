# Verifying Behavior and Removing Replaced Legacy Structures

## Goal

When improving an MVC application, the development team often replaces a Controller, service, route, View template, or storage mechanism with a new structure. Creating the new path does not mean the replacement is complete. The application may still invoke legacy code via another endpoint, a background job, a test fixture, or an un-updated template. Deleting legacy structures too early can lose behavior depended upon by users or other systems.

A complete refactor requires two things working together: proving that behaviors to keep remain correct after changes, and removing old implementation paths when no valid consumers remain. Testing catches unintended changes; reference searches, runtime observation, and contract checks confirm that legacy structures are truly no longer used.

This lesson explains how to record current behavior, build regression tests, replace slice by slice, and safely clean up legacy code in MVC applications. Examples use Java, Spring MVC, and Spring Security.

After completing this lesson, learners will be able to:

- Identify behaviors that must be preserved when replacing an MVC structure.
- Write characterization tests before refactoring.
- Distinguish behavior tests from implementation-detail tests.
- Replace Controllers, services, routes, Views, and persistence step by step.
- Detect leftover legacy callers, routes, templates, configuration, and dependencies.
- Handle API, legacy form, session, and data compatibility during transitions.
- Remove legacy code without breaking contracts that must be maintained.
- Verify changes through tests, reference searches, runtime observation, and review.

## 1. Refactoring Is Incomplete While Legacy Structures Still Have Execution Paths

Suppose an application has a legacy Controller handling order cancellation. The development team builds a new use case and a new Controller to better separate responsibilities.

After adding the new code, the system may simultaneously have:

- An old route still mapped to `LegacyOrderController`.
- A new route invoking the `CancelOrder` use case.
- An old page still submitting forms to the old URL.
- A background job calling `LegacyOrderService`.
- A test still instantiating the old class directly.
- Spring configuration still registering the old bean.
- A feature flag still selecting between two implementations.

Testing only the new route does not tell the team whether the old route is still used. Deleting the old class immediately can cause runtime errors for an undiscovered caller.

### Three States of a Replacement

| State | Description | Action Needed |
|---|---|---|
| Not replaced | Legacy path is the active implementation | Record behavior and design the new path |
| Transitioning | New path exists; some callers still use the legacy path | Migrate consumers, monitor, and check compatibility |
| Complete | Required consumers have migrated; legacy path is no longer called | Remove obsolete code, routes, configuration, and tests |

A legacy structure should only be removed after clearly mapping its dependency scope and having evidence that the new path satisfies all behaviors to keep.

## 2. Identifying Exactly What Must Be Preserved

Before replacing anything, describe behavior from the client and business perspectives. Do not start by listing classes to edit; start with what the system must continue to do.

For an MVC endpoint, behaviors may include:

- HTTP method and URL.
- Authentication and authorization.
- Request parameters, headers, form fields, and body.
- Validation and error messages.
- HTTP status, redirects, and response headers.
- JSON schema or View name.
- Model attributes used by templates.
- Data changes and transaction boundaries.
- Events, emails, audit records, or side effects.
- Idempotency, concurrency, and processing order.
- Required logging, metrics, and traces.

### Example Contract of an Order Cancellation Operation

| Scenario | Behavior to Preserve |
|---|---|
| Order owner cancels pending order | Succeeds; status transitions to `CANCELLED` |
| Another user cancels order | Rejected; data unchanged |
| Delivered order | Returns conflict error per contract |
| Order does not exist | Returns 404 or non-disclosing notice per policy |
| Request missing CSRF token with session cookie | Rejected by security filter |
| Resending the same request | Does not create duplicate side effects outside policy |
| Successful cancellation | Audit/event recorded exactly once per use case semantics |

Contracts can change if the product requires it, but such changes must be intentionally documented. Pure refactoring should not accidentally change status codes, access permissions, error formats, or side effects.

### Distinguishing Public Behavior from Internal Details

Public behavior is what clients or consumers are entitled to rely on: URLs, methods, statuses, response schemas, business semantics, and committed side effects.

Internal details are implementation choices: private method names, unobservable helper call ordering, variable names, or temporary classes. There is no need to preserve these details solely because they used to exist.

## 3. Characterization Tests: Recording Behavior Before Editing

A characterization test records the current behavior of a system, which is especially helpful when legacy code lacks documentation or rules are hard to trace completely.

The goal is not to claim the legacy implementation is ideal. The test provides a baseline that can be compared before and after refactoring.

### An Example with MockMvc

    @WebMvcTest(LegacyOrderController.class)
    class LegacyOrderControllerCharacterizationTest {

        @Autowired
        MockMvc mockMvc;

        @Test
        @WithMockUser(username = "alice", roles = "USER")
        void cancelPendingOrderRedirectsToOrderDetails() throws Exception {
            mockMvc.perform(post("/orders/42/cancel")
                            .with(csrf()))
                    .andExpect(status().is3xxRedirection())
                    .andExpect(redirectedUrl("/orders/42"));
        }
    }

This example only illustrates the structure. Real tests must configure services and data to reflect the application's behavior. Do not guess an expected value and treat it as a contract.

### Recording Complete Responses

For critical endpoints, verify:

- Status code.
- `Location` header if redirecting.
- `Content-Type` and response body.
- Error codes and error structure.
- Model attributes or View name for server-rendered MVC.
- Relevant cookies or security headers.
- Invocation counts of use cases or dependencies if that is an important guarantee.

You do not need to assert every default framework header. Record only what belongs to the contract or is operationally significant.

### Recording Side Effects

A request can return the expected response while still writing wrong data. Characterization tests should check the database or key dependencies:

- Order status after cancellation.
- Number of audit records.
- Events emitted.
- Emails or messages scheduled.
- No updates when a request is rejected.

If a test uses mocks, it can verify that `save` or `publish` methods were not called. For real transactions and persistence, integration tests provide stronger evidence.

## 4. Testing Across Multiple Layers Before Refactoring

Do not rely on only a single end-to-end test for an entire flow. Splitting tests by responsibility helps pinpoint which behaviors are preserved and where failures occur.

| Test Layer | What to Verify |
|---|---|
| Domain unit test | State rules and business invariants |
| Application service test | Use case sequence, permissions, and side effects |
| MVC slice test | Mapping, binding, validation, status, and View/body |
| Persistence integration test | Queries, transactions, and persisted data |
| Security integration test | Authentication, authorization, and CSRF |
| End-to-end test | User completes a real flow |

For example, the rule that a delivered order cannot be cancelled should be tested at the domain/application layer. Returning `409` from `POST /orders/42/cancel` is the HTTP adapter's responsibility. These two tests complement each other.

### Avoiding Tests Coupled to Legacy Implementation

If a test only asserts that a Controller calls one specific helper, the test hinders refactoring even when behavior is unchanged. Prefer asserting observable outcomes and meaningful boundaries.

Some interaction tests can be kept to ensure security or transaction dependencies are not called under invalid conditions. However, do not turn every internal call into a contract.

## 5. Separating Regression Tests from Legacy Implementation Tests

When replacing structure, some old tests may test replaced classes directly. Do not delete all old tests mechanically.

Classify them:

- **Behavior tests:** describe behavior to preserve; move to tests for the new implementation or tests at the appropriate layer.
- **Characterization tests:** record old behavior; keep temporarily as documentation or move assertions to the new path.
- **Implementation tests:** verify details of the old class; delete when the class is gone.
- **Compatibility tests:** confirm the old contract still works during deprecation.
- **Obsolete tests:** only verify behavior intentionally retired by product decisions; update or delete alongside that change decision.

Do not let old tests keep passing by instantiating a retired implementation just because those tests already existed. That can leave the test suite green while production runs a different path.

## 6. Replacing in Small Vertical Slices

A big change can touch multiple Controllers, services, templates, and repositories at once. Replacing everything together makes root-causing test failures difficult.

Replacing by vertical slice makes every step testable and reviewable.

Example workflow:

1. Create the new use case with a clear input/output contract.
2. Switch one Controller to call the new use case.
3. Run unit and MVC tests for that endpoint.
4. Migrate related templates or clients.
5. Migrate the next consumer.
6. Monitor errors and confirm the new path works.
7. Delete the legacy implementation only after all consumers have migrated.

A slice should be complete from request to persistence/response within a specific feature scope. Avoid creating a new service while leaving the legacy Controller still executing all business logic.

### Do Not Create Two Authoritative Data Sources

During transition, avoid letting legacy and new implementations write the same data using different rules. If running in parallel for comparison, use only shadow/read-only execution or a dual-write strategy with explicit idempotency, reconciliation, and error handling.

Do not invoke two implementations with side effects on the same request just to "compare results." That can charge payments, send emails, or emit events twice.

## 7. Migrating Legacy Routes and Endpoints

Routes are contracts with browsers, mobile clients, bookmarks, email links, or integrating systems. Deleting an old route can break untracked consumers.

### Options

**Keep the route and swap the implementation:** If the URL remains a supported contract, keep the old mapping but make it call the new use case. This is usually simplest when only internal structure changes.

**Redirect the route:** For HTML pages, redirect from the old URL to the new URL when semantics and HTTP methods allow. Redirects must account for method, body, and request replayability. Never casually use a GET redirect to replace a POST with side effects.

**Deprecate the API:** For public APIs, announce the old version's upcoming end-of-support, track consumers, and set an end date. Maintain compatibility for the announced window.

**Delete the route:** Only when confirmed that no consumer needs that route or when product decisions permit a breaking change.

### Avoid Overlapping Mappings

When old and new routes coexist, clearly define paths, methods, and mapping conditions. Two handlers matching the same request can cause ambiguous mappings or configuration-dependent behavior.

If an old route is merely an alias, have the alias invoke the same use case instead of duplicating business logic.

## 8. Migrating Templates, Forms, and Static Assets

View templates are also consumers of Models and endpoints. An old template may keep submitting deprecated fields or calling replaced URLs.

Before deleting an old template, check:

- Does any Controller still return that View name?
- Does any fragment or layout include that template?
- Does any redirect or error handler lead to that template?
- Does any email or PDF renderer share that template?
- Does any static JavaScript still call the old endpoint?
- Do open browser forms submit fields under the old contract?

### Forms Opened Before Deployment

Users can open a form and leave it idle before an application deployment. After deploy, the old form is submitted. If the new server no longer accepts old fields or old CSRF/session tokens per policy, requests can fail.

Consider form, session, and browser tab lifetimes. You can support old field names during a transition window or return a friendly stale-form message. Avoid keeping an old contract forever once a clear end date is planned.

### Static Assets

Old JavaScript may linger in browser caches or CDNs. If new HTML deploys while cached assets call old APIs, users can hit mismatched errors.

Use fingerprinted assets, version manifests, and appropriate retention windows for old assets. Delete old files only when no valid HTML or clients reference them.

## 9. Migrating Beans, Dependencies, and Spring Configuration

An old class may no longer be called directly yet still be instantiated by component scanning or configuration.

Check:

- Whether `@Component`, `@Service`, `@Repository`, or `@Controller` annotations remain.
- Whether the bean is declared in `@Configuration`.
- Whether special `@Import` or `@ComponentScan` directives exist.
- Whether qualifiers or injection points still reference the old bean.
- Whether profiles or conditional beans create the legacy implementation.
- Whether scheduled jobs, event listeners, or message consumers invoke the old service.
- Whether reflection, serialization, or class names appear in configuration.

### Two Beans Implementing the Same Interface

If new and legacy implementations implement the same interface, Spring may fail due to multiple beans or pick the wrong bean via qualifiers/primary annotations. Do not leave two active implementations indefinitely without an explicit selection mechanism.

During transition, use a temporary adapter or bounded feature flag. After migration completes, remove the old bean and any migration-only qualifiers/flags.

### Obsolete Configuration

Remove related configuration once no consumers remain:

- Properties used only by the legacy implementation.
- Retired feature flags.
- Migration bean overrides or profiles.
- Old route mappings.
- Old cache namespaces.
- Old scheduled tasks.
- Permissions or roles serving only removed endpoints.

Do not delete a property solely because its name includes `legacy`. Confirm no code or deployment environment reads it anymore.

## 10. Deleting Legacy Code in Dependency Order

Once the new structure works, remove old parts following the dependency graph. Deleting from consumers inward to implementations is usually easier to control.

Reference order:

1. Migrate Controllers or adapters still calling the old service.
2. Migrate jobs, listeners, schedulers, and integration consumers.
3. Migrate templates, fragments, and clients calling old endpoints.
4. Remove route aliases or compatibility adapters once expired.
5. Delete old services, mappers, validators, and repository adapters.
6. Delete beans/configuration/feature flags serving only the old path.
7. Delete tests checking only the old implementation; move behavior tests to the new structure.
8. Remove migration helpers or temporary data once confirmed unneeded.
9. Update operational docs and runbooks carrying old references.

Actual order depends on dependencies. You may need to keep a compatibility adapter so an old route calls the new use case; that adapter is not the legacy implementation once it no longer contains legacy business logic.

### Do Not Delete Files Based Only on Names

Names like `Legacy` or `Old` are clues to investigate, not sufficient proof for deletion. Conversely, a normally named class can still be a legacy implementation. Inspect callers, bean registrations, runtime paths, and actual roles.

## 11. Static Reference Searches and Runtime Confirmation

After migrating consumers, search for remaining references in source code and configuration. Use source-search tools such as `ripgrep` or IDE Find Usages.

Example search commands:

    rg -n "LegacyOrderService|LegacyOrderController" src

Find old URLs:

    rg -n "/orders/.*/cancel|legacy-order" src

Find template names:

    rg -n "orders/legacy-detail|legacy-order" src

Classify search results into:

- Production source references.
- Test references.
- Documentation or migration notes.
- Generated code or build outputs.
- String literals used in configuration/runtime.
- Reflection or dynamic lookups hard to catch by symbol reference.

Do not delete every match mechanically. Documentation recording the migration may need to be kept; a characterization test may need migration; a production caller needs fixing.

### Static Search Is Not Enough

An endpoint may be called by:

- Mobile apps or a separate frontend repository.
- Webhooks or partner integrations.
- Scheduled jobs in other systems.
- Bookmarks, emails, or old links.
- Operational scripts.
- Consumers outside the same repository.

Combine source searches with access logs, API gateway metrics, distributed traces, consumer registries, or input from integration owners. Observe runtime data long enough to cover actual usage cycles; zero calls over a few minutes does not prove no consumers remain.

### Observing by Route and Version

Record route templates, release versions, and safe client metadata. You can track:

- Request count on the old route.
- 4xx/5xx error rates.
- Consumer/client versions.
- Last invocation timestamp.
- Active session or form counts if measurable.
- Usage counts of compatibility adapters.

Do not log tokens, passwords, or personal data just to identify consumers.

## 12. Database Migrations and Data Still Depending on Legacy Structures

Replacing a service or repository may accompany schema changes. Deleting old code does not mean columns or tables can be dropped immediately.

Use the expand-and-contract strategy:

### Expand

- Add new columns/tables so old code continues running.
- Deploy code able to read both old and new data.
- Start writing to the new structure or controlled dual-writing.
- Backfill data in batches with resumability across deployments.

### Migrate

- Switch consumers to the new structure.
- Compare counts, checksums, or business invariants.
- Monitor old and new queries.
- Confirm data has been migrated completely.

### Contract

- Confirm no code or jobs read/write the old structure.
- Stop writing to old columns/tables.
- Wait through the required compatibility window.
- Remove old structures in a separate migration.

Do not combine adding new schema, switching code, and dropping old schema in one step when multiple application versions can run concurrently.

### Verifying Data After Migration

Depending on data type, check:

- Row counts per group.
- Total monetary amounts or quantities.
- Foreign keys and orphan records.
- Valid business states.
- Unique constraints.
- Null/default distributions.
- Sample records reconciled between old and new paths.

If data carries legal or financial significance, establish a reconciliation plan and appropriate change audit trails.

## 13. Feature Flags and When to Remove Legacy Paths

Feature flags can assist gradual rollout:

    if (featureFlags.isEnabled("new-order-cancellation", actor)) {
        return newCancellation.execute(command);
    }

    return legacyCancellation.execute(command);

During transition, a flag needs:

- An accountable owner.
- Default values per environment.
- Enabled user/tenant groups.
- Metrics confirming which path executes.
- A fast way to disable if issues arise.
- Conditions and timing for flag removal.

### Once the Flag Is Enabled for All Consumers

Do not keep two implementations forever just because the flag still exists. Once verified:

- All consumer groups are on the new path.
- No valid requests hit the legacy path.
- Outcomes and side effects meet requirements.
- The rollback window has closed or compatibility alternatives exist.

Remove the legacy branch and flag in a dedicated change. Then search again for all references to the flag name to ensure no leftover code or config remains.

### Avoid Running Two Paths with Side Effects in Parallel

If results must be compared, run the legacy path in read-only/shadow mode only and ensure it sends no emails, writes no database rows, and emits no events. If that cannot be guaranteed, use test fixtures or copied datasets rather than running both in production.

## 14. Compatibility and Deprecation for Public APIs

For APIs used by external consumers, replacing internal structures does not necessarily require changing endpoints. When the contract must change, follow a deprecation process.

A plan may include:

1. Publish the new contract and rationale for change.
2. Put the new API into operation.
3. Keep the old API as an adapter invoking the new use case if possible.
4. Add deprecation notices or metadata per organization conventions.
5. Track traffic per consumer.
6. Announce end-of-support deadlines.
7. Confirm consumers have migrated.
8. Return appropriate responses or remove the endpoint after the announced deadline.

Do not assume renaming a Controller means the API changed. The contract is the URL, method, schema, semantics, status, and behavior observed by clients.

For internal APIs, still identify affected consumers. "Internal" does not mean removable without notice.

## 15. Sessions, Caches, and In-Flight Requests

Legacy structures may persist in runtime state:

- Sessions holding old classes or attributes.
- Caches holding serialized DTOs/objects under old schemas.
- Running jobs instantiated from old implementations.
- Requests that entered old instances before rollout.
- Messages enqueued with old payload versions.

Before deleting:

- Determine whether sessions serialize the old class.
- Determine whether cache keys or values use the old structure.
- Determine whether jobs can span deployment boundaries.
- Determine whether message consumers support old payloads.
- Drain old instances and wait for in-flight requests to finish per policy.
- Maintain compatibility for messages or sessions for the required duration.

Do not inspect only source code. A class may no longer be invoked in new code yet still be needed to deserialize existing live data. Once the legacy data lifecycle expires, remove the class and corresponding serializer mappings.

## 16. Risk Assessment and Rollback Planning

Before deleting the legacy path, determine how to recover if an unmigrated consumer is discovered.

Check:

- Is the previous artifact still available?
- Is the current database schema compatible with old code?
- Can the feature flag be turned off immediately?
- Can the old route be restored without conflicting mappings?
- Are old assets and templates still retained?
- Can emitted messages or events be processed by old consumers?
- Are data changes reversible or do they require a forward-fix?

### Rollback and Restoring Legacy Code Are Not Identical

If legacy code was removed from the new artifact yet exists in the prior release, rolling back the artifact can restore the legacy path. However, if schema or data changed incompatibly, old code may fail to run.

If data changes are irreversible, a forward-fix or compatibility adapter may be needed instead of a full rollback.

Do not keep dead legacy code inside the same codebase just for a sense of safety. Manage prior release artifacts and clear rollback plans instead.

## 17. Testing After Removing Legacy Structures

After deletion, re-run checks at appropriate levels:

### Build and Compile

Confirm no references remain to deleted classes, methods, beans, or resources. Compiling is the baseline step to catch missing symbol references.

### Unit and Integration Tests

Run tests for use cases, Controllers, persistence, security, and migrated consumers. Verify both success and rejection paths.

### Route and Template Tests

Confirm new routes work and old routes behave per decision (alias, redirect, deprecated response, or removed). Render related templates and check referenced assets.

### Dependency Injection Context

Start the Spring application context to catch missing beans, duplicate beans, or qualifiers still referencing legacy implementations.

### Architecture and Static Checks

ArchUnit or build rules can prevent old packages from being referenced again. Add rules only when boundaries are stable and meaningful. Do not write tests merely asserting a class name does not appear in a file if that does not protect a real architectural boundary.

### Smoke and Production Verification

After deploy, verify routes, business flows, status/error rates, metrics, and logs. Monitor long enough to catch low-frequency consumers.

## 18. Comprehensive Example: Replacing LegacyOrderService with a New Use Case

Suppose the application has:

- `LegacyOrderController`.
- `LegacyOrderService`.
- Legacy `OrderRepository`.
- Template `orders/detail-legacy`.
- Route `POST /orders/{id}/cancel`.

The team wants to replace them with a `CancelOrder` use case, `OrderAccessPolicy`, and `OrderPageController`.

### Step 1: Record the Contract

Write tests for:

- Order owner cancels a pending order.
- Another user is rejected.
- Delivered order produces conflict.
- Nonexistent order returns expected error.
- CSRF is enforced.
- Success creates an audit record and updates status.

### Step 2: Create the New Use Case

    @Service
    public class CancelOrder {
        private final OrderRepository orders;
        private final OrderAccessPolicy accessPolicy;

        public CancelOrder(
                OrderRepository orders,
                OrderAccessPolicy accessPolicy) {
            this.orders = orders;
            this.accessPolicy = accessPolicy;
        }

        @Transactional
        public OrderResult execute(CancelOrderCommand command) {
            Order order = orders.findById(command.orderId())
                    .orElseThrow(OrderNotFoundException::new);

            accessPolicy.checkCanCancel(command.actorId(), order);
            order.cancel();

            return OrderResult.from(orders.save(order));
        }
    }

### Step 3: Migrate the New Controller

    @Controller
    @RequestMapping("/orders")
    public class OrderPageController {
        private final CancelOrder cancelOrder;

        @PostMapping("/{id}/cancel")
        public String cancel(
                @PathVariable UUID id,
                @AuthenticationPrincipal AppPrincipal principal) {

            cancelOrder.execute(
                    new CancelOrderCommand(principal.userId(), id));

            return "redirect:/orders/" + id;
        }
    }

During transition, the route can stay unchanged so clients do not have to change URLs. Only the implementation behind it changes.

### Step 4: Migrate Remaining Consumers

Locate and migrate:

- API Controllers.
- Jobs auto-cancelling expired orders.
- Message listeners handling cancellation requests.
- Templates and JavaScript submitting requests.
- Tests and fixtures instantiating the old service.

Adapters can share the same use case while passing appropriate actors and contexts. System jobs need a service principal identity or dedicated policy, never an arbitrary fake user.

### Step 5: Confirm No Legacy Paths Remain

- Search references to `LegacyOrderService` and `LegacyOrderController`.
- Check Spring bean registrations.
- Check scheduled jobs and listeners.
- Observe traffic on old routes and adapters.
- Confirm old templates are no longer rendered.
- Confirm sessions/caches/messages do not require old classes.

### Step 6: Remove Obsolete Code and Tests

Once no callers remain, delete the legacy service, beans/configuration, templates, and tests verifying only the old implementation. Keep behavior tests covering the new use case and new MVC adapter.

### Step 7: Verify After Removal

Run builds, appropriate tests, Spring context startup, smoke tests, and monitor metrics after release. Mark the migration complete only when evidence shows the new path serves all required consumers.

## 19. Common Mistakes

### Deleting Classes Immediately After Creating the New Implementation

Consumers may still call old classes via jobs, listeners, or templates. List callers and migrate group by group.

### Testing Only the New Path

New tests may miss status codes, error mappings, authorization, or side effects from the old path. Use characterization tests and behavior contracts as comparison baselines.

### Letting Two Implementations Write Data Simultaneously

This can cause double-writes, duplicate events, or inconsistent state. Use a single authoritative writer; if shadowing, keep it read-only.

### Treating Implementation Tests as Long-Term Contracts

Tests calling private helpers or asserting internal call order hinder refactoring. Prefer observable outcomes and meaningful boundaries.

### Searching Source Code and Concluding No Consumers Remain

External clients, bookmarks, and external jobs do not appear in source code. Combine access logs, metrics, traces, and consumer-owner confirmation.

### Deleting Old Routes Without Deprecation

Clients may still use old URLs. Keep aliases or announce end-of-support dates per contract.

### Deleting Templates While Forgetting Fragments or Assets

Templates may be included by other layouts; old JavaScript may still be cached. Search across all managed scopes and retain assets for appropriate windows.

### Dropping Old Schema in the Same Release as Code Changes

Old instances or unmigrated jobs may still read old columns/tables. Use expand-and-contract across releases.

### Keeping Feature Flags and Legacy Branches Indefinitely

Dead code inflates test branches and comprehension costs. Assign owners and flag-removal conditions from the start.

### Rolling Back Code Without Considering Data

Old artifacts may fail to read new schemas or migrated data. Assess compatibility before deciding to roll back.

## 20. Process for Verifying and Cleaning Up Legacy Structures

Use the following sequence for each replacement:

1. List public behaviors and side effects to preserve.
2. Record characterization tests for the current path.
3. Classify tests into behavior, compatibility, and implementation details.
4. Create the new implementation with a clear contract.
5. Migrate one adapter/consumer at a time.
6. Run tests and compare responses, data, permissions, and side effects.
7. Maintain route/template compatibility while consumers remain.
8. Observe runtime usage of the old path long enough.
9. Check source references, beans, config, jobs, listeners, templates, and assets.
10. Handle dependent sessions, caches, messages, and schemas.
11. Delete obsolete implementations and tests in dependency order.
12. Run builds, tests, context startup, and smoke tests.
13. Monitor the new release and confirm no legacy traffic or related errors remain.
14. Update documentation, runbooks, and rollback plans.

## 21. Checklist Before Marking a Refactor Complete

- Behaviors to preserve are documented.
- Characterization/behavior tests cover critical scenarios.
- Response status, schema, redirects, and error contracts have no unintended changes.
- Authentication, authorization, and CSRF rules remain enforced.
- Side effects and transactions are neither lost nor executed twice.
- All Controllers, jobs, listeners, and integration consumers are migrated.
- Old routes have an explicit decision: keep, alias, deprecate, or delete.
- Old templates, fragments, JavaScript, and static assets are checked.
- Old beans, configuration, profiles, properties, and feature flags are handled.
- Sessions, caches, messages, and serialized data no longer depend on old classes.
- Database migrations are compatible with still-running versions.
- Source searches show no unexpected production references.
- Runtime metrics/logs confirm no consumers still need the old path.
- Tests checking only the old implementation are migrated or deleted.
- Build, tests, Spring context startup, and smoke tests all pass.
- An appropriate rollback or forward-fix plan exists for data.

## Conclusion

Verifying behavior and removing legacy structures are two parts of the same design improvement. Characterization tests record what clients and business workflows must continue receiving; behavior tests confirm the new implementation honors those contracts. Replacement should proceed slice by slice, migrating all consumers and observing the legacy path before deleting it.

A refactor is truly complete only when no valid callers depend on the legacy implementation, obsolete routes/templates/configuration are resolved, data and sessions remain compatible, and tests prove the new behavior is correct. Maintaining a clear boundary between public contracts and internal details lets teams retire legacy code without turning a refactor into an unintended behavioral change.

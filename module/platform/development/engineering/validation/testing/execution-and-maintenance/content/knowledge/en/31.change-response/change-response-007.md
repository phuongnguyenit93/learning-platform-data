# Removing Outdated Fixtures, Test Data, and Mocks

Test suites often accumulate fixtures, datasets, mocks, stubs, and virtualized services over years of development. Initially they help tests run fast and independently, yet as the product evolves, these assets can stop reflecting the current contract. Old fixtures may set up invalid states; test data may contain removed fields or relationships; mocks may simulate outdated API versions; stubs may return responses that no longer occur in reality. If kept in use, they strip tests of value, cause false positives, or mask regressions.

Removing obsolete assets is part of test suite maintenance. This work requires identifying precisely what is unused or unrepresentative, checking dependencies, preparing replacements, updating tests and evidence, and only then deleting. Deleting too early can drop coverage or break another team's tests; keeping them too long inflates maintenance cost and erodes result trustworthiness.

## 1. Distinguishing Fixtures, Test Data, Mocks, and Stubs

These components can be used together, yet solve different needs.

| Component | Role | Example |
|---|---|---|
| Fixture | Sets up and tears down state required by a test | Creating a user, database transaction, or browser session |
| Test data | Input data and states used to verify behavior | Orders, accounts, records, sample files |
| Mock | Simulated object that can verify how the system interacts | Checking which parameters a service passes to a payment client |
| Stub | Component returning canned responses to drive a test scenario | Fake API always returning HTTP 503 or a sample payload |
| Fake | Simplified implementation with working executable behavior | In-memory repository replacing a real database |
| Simulator | Models behavior of a complex system or device | Simulating an IoT device or network controller |
| Factory/builder | Generates test data with controlled structure and defaults | Creating a valid order with customizable fields |

A fixture might call a factory to create test data and then configure a mock for a dependency. When assessing obsolescence, pinpoint which component is actually outdated. Do not delete an entire fixture just because an inner mock is stale if the data-setup portion remains useful.

## 2. Why Do Test Assets Become Outdated?

Common causes:

- **Product contracts change:** APIs add required fields, change statuses, or alter validation rules while fixtures still build data under old schemas.
- **Data models change:** relationships, constraints, enums, migrations, or default values no longer match sample data.
- **Dependencies are replaced:** new services, new SDKs, or new providers leave old mocks/stubs simulating the wrong protocol.
- **Behaviors are removed:** tests still prepare state for a feature flag, endpoint, or business flow that no longer exists.
- **Long-copied data:** sample files or snapshots were never updated alongside schema and business changes.
- **Overly detailed mocks:** tests depend on internal call order or implementation details rather than external contracts.
- **Overly broad shared fixtures:** session or global fixtures carry stale state across many tests, creating ordering dependencies.
- **Tests replaced without cleaning up old parts:** new tests exist alongside uncalled helpers, factories, and datasets.

An old asset is not automatically an asset to delete. Historical datasets may still be needed for compatibility testing; a mock of an old error may still be valuable for verifying recovery. Determine current purpose before deciding.

## 3. Identifying Removal Candidates

Do not rely solely on names containing `legacy`, `old`, or `deprecated`. Combine source code searches, usage data, change history, and runtime behavior.

Candidate signals:

- No references from active tests, or called only by other unused helpers.
- Used only in deleted tests, long-skipped tests, or tests no longer in pipelines.
- Data contains fields, enums, or statuses that no longer exist in the current schema.
- Mocks return responses that mismatch the deployed API contract or version.
- Stubs no longer represent errors/responses the real system can produce.
- Fixtures construct impossible states or violate new constraints.
- Datasets duplicate an existing factory/builder without any distinct test objective.
- Tests require multiple post-fixture patches just to reach a valid state.
- Recent changes left a setup or teardown branch unreachable.

Useful tools and evidence sources:

1. Search references across the repository and test packages.
2. Check the list of tests collected in CI, not only a single directory.
3. Inspect coverage or runtime instrumentation to see which helpers run.
4. Check commit history, pull requests, and related tickets.
5. Compare fixtures against current schemas, API specifications, and seed data.
6. Locate skipped, xfailed, quarantined, or un-triggered tests.
7. Check dynamic imports, plugin registrations, reflection, and configs that may reference assets indirectly.

Absence of static references alone does not prove a fixture is unused. Some tests load by name, marker, entry point, or config; inspect dynamic execution paths before deleting.

## 4. Assessing Obsolescence and Impact Scope

Before changing anything, profile each candidate:

| Question | Significance |
|---|---|
| Where is the asset used? | Identifies affected tests, packages, workflows, and owners |
| Does any test goal rely solely on this asset? | Prevents deleting data for an edge case that is still needed |
| Does it still match current schemas/contracts? | Detects wrong data or mocks |
| Is it called directly or indirectly? | Avoids missing dependencies via factories, plugins, or other fixtures |
| Can it be replaced by a current asset? | Guides migration strategy |
| Will deleting it alter test outcomes or coverage? | Evaluates impact |
| Who owns the asset and related tests? | Identifies reviewers and verifiers |

Classify candidates into groups:

- **Unused:** no verified usage paths remain; can be removed after checking indirect references.
- **Outdated but needed:** test goal is still required, but contents must be updated.
- **Duplicated:** duplicates functionality of another fixture/factory/dataset; consolidate under control.
- **Misleading:** simulates behavior that is no longer true; replace before continuing use.
- **Historical/compatibility:** intentionally kept to test upgrades or compatibility; document scope clearly.

## 5. Checking Fixtures Against Schemas and Data Lifecycles

Fixtures must build valid state under the current data model and clean up safely after tests. When schemas change, audit:

- Required fields, data types, enums, and default values.
- Foreign key relationships, unique constraints, and cascade behaviors.
- Business status rules and valid state transitions.
- Time, timezone, locale, and default values.
- Permissions, tenants, ownership, and per-user data isolation.
- Transactions, rollbacks, and cleanup when tests fail or are cancelled.
- Supported migrations and data versions.

Do not patch fixtures by filling arbitrary values just to make tests pass. Data must represent a valid business state. If a test requires an abnormal state, document why that state can occur and how it is intentionally constructed.

Example of an old pytest fixture creating an order without setting currency:

~~~python
import pytest

@pytest.fixture
def legacy_order(db):
    order = Order(status="confirmed", total=1200)
    db.add(order)
    db.commit()
    return order
~~~

If the new schema requires currency and tenant, update the fixture to match the current model and ensure data isolation:

~~~python
import pytest

@pytest.fixture
def order_factory(db):
    created_ids = []

    def create_order(**overrides):
        values = {
            "status": "confirmed",
            "currency": "VND",
            "tenant_id": "test-tenant",
            "total": 1200,
        }
        values.update(overrides)
        order = Order(**values)
        db.add(order)
        db.flush()
        created_ids.append(order.id)
        return order

    yield create_order

    if created_ids:
        db.query(Order).filter(Order.id.in_(created_ids)).delete(
            synchronize_session=False
        )
        db.commit()
~~~

This is a conceptual example; cleanup must align with the project's transaction fixtures and ORM. If tests rely on transaction rollback, do not manually delete data that will already roll back. Avoid cleanup that deletes another test's records or shared data.

## 6. Standardizing Test Data with Factories and Builders

Factories or builders produce valid data with centralized defaults. When schemas change, the team can update one place instead of editing dozens of scattered fixture files.

A good factory should:

- Build valid state per the current schema and business rules.
- Allow explicit overrides for boundary cases.
- Generate distinct identifiers so parallel tests do not overwrite each other.
- Avoid calling external services or triggering unintended side effects.
- Clean up or integrate with lifecycle-managing transactions/fixtures.
- Indicate which schema or factory version produced the data when reproduction is needed.

Do not turn factories into overly complex abstraction layers. If a test needs to understand hidden flags or override nearly every default, the factory may no longer fit. In that case, create domain-specific builders or specialized fixtures.

Simple builder example:

~~~python
def an_order(**overrides):
    data = {
        "status": "draft",
        "currency": "VND",
        "items": [{"sku": "SKU-TEST", "quantity": 1, "price": 1000}],
    }
    data.update(overrides)
    return data

def test_confirmed_order_cannot_be_confirmed_again(api_client):
    order = an_order(status="confirmed")
    response = api_client.post("/orders/confirm", json=order)
    assert response.status_code == 409
~~~

Builders only construct input data; they do not necessarily persist to a database. Keeping clear boundaries between pure data, infrastructure-provisioning fixtures, and API calls makes tests readable and loosely coupled.

## 7. Auditing and Replacing Mocks, Stubs, and Fakes

Outdated mocks/stubs typically appear when an API or dependency changes while tests still use old responses. Audit:

- Do HTTP method, endpoint, status, and headers match the current contract?
- Does the payload have the right required fields, types, and error schema?
- Are timeouts, retries, pagination, and authentication modeled accurately?
- Does the mock return responses impossible in reality?
- Do tests verify internal implementation details instead of observable behavior?
- Do contract tests or integration tests confirm mocks still match the real service?

Prefer mocking at external system boundaries or hard-to-control dependencies. Avoid deep mocking of internal classes within the same module; if the implementation changes while behavior stays right, tests should not fail just because private method call order changed.

Example of an old API stub:

~~~python
def fake_payment_response():
    return {
        "approved": True,
        "transaction": "T-123",
    }
~~~

If the new API returns a versioned structure with status and transaction ID, the stub must reflect the new contract:

~~~python
def fake_payment_response(status="approved"):
    return {
        "status": status,
        "transaction_id": "test-txn-123",
        "currency": "VND",
    }
~~~

Do not merely swap payloads so the test passes. Inspect the API specification or contract tests, then update assertions to match business semantics. If the real service can return multiple statuses, create distinct stubs for approved, declined, timeout, and malformed responses.

## 8. When to Use Mocks, Fakes, or Real Dependencies?

Choose the simulation level based on the testing goal:

| Goal | Usually Appropriate Choice | Notes |
|---|---|---|
| Testing pure logic | No mock or mock only external boundaries | Keep tests simple and fast |
| Verifying dependency calls | Mock with interaction assertions | Verify only contract-meaningful interactions |
| Testing external API responses | Structured response stubs with clear cases | Keep aligned with contract/version |
| Testing persistence logic | Fake repository or real test database | Fakes must accurately model key semantics |
| Testing migrations/queries/transactions | Real database in an isolated environment | Mocking a database does not prove SQL or constraints work |
| Testing service integration | Real service or contract tests | Weigh cost, stability, and access permissions |

Fakes can be helpful, yet easily become a second implementation to maintain. If a fake oversimplifies transaction, isolation, or query semantics, tests can pass while production fails. Keep fakes small and verify contracts against real dependencies at an appropriate test layer.

## 9. Detecting Duplicate and Unused Sample Data

Datasets may exist as JSON, YAML, CSV, SQL seeds, images, snapshots, or fixture code. Audit by:

- Names, checksums, and similar content to spot duplicate files.
- Which tests read each dataset and in which workflows.
- Last updated date, provenance, and schema version.
- Fields or values that are no longer valid.
- Data containing real details, secrets, or personal information.
- Whether datasets can be generated from factories instead of keeping static copies.

Do not delete a dataset solely because a text search finds no references. Paths may be constructed dynamically, read from environment variables, or loaded by plugins. Check how the test runner collects tests and which files are packaged in CI.

For large datasets, repeated copies can be replaced with a versioned seed source and a factory generating variants. However, large snapshots remain valuable when testing migrations, compatibility, or performance with realistic data distributions. Deciding whether to keep or generate must rest on test intent and reproducibility.

## 10. Data Protection and Lifecycle Management

Test data must never become an uncontrolled copy of production data. When refreshing or removing data:

- Prefer synthetic or de-identified data.
- Strip tokens, passwords, cookies, API keys, and credentials.
- Inspect free-form text in logs, attachments, and snapshots.
- Restrict access permissions to test data repositories.
- Record provenance, creation date, schema version, and retention period.
- Maintain a process to delete expired or obsolete data.
- Preserve seeds and generation logic so test suites remain reproducible.

If production-like data is required, generate synthetic data with equivalent distributions and relationships, and evaluate re-identification risk. Never commit real data to the repository just to make fixtures convenient.

## 11. Phased Deprecation and Removal Plan

Do not delete fixtures and mocks en masse in one large change before knowing the impact scope. A phased workflow makes it easy to pinpoint root causes when tests break.

1. **Inventory:** list fixtures, datasets, mocks/stubs, and consuming tests.
2. **Classify:** mark unused, outdated, duplicated, misleading, or historical.
3. **Confirm ownership:** identify owners of tests, components, and data.
4. **Define replacement:** choose a factory, new dataset, contract stub, or real dependency.
5. **Migrate consumers:** update a small batch of tests and run related checks.
6. **Compare behavior:** verify expected results, coverage, and side effects did not change unintentionally.
7. **Remove obsolete assets:** delete the old asset once no consumers remain.
8. **Verify CI:** run related suites, full suites, and data-packaging workflows.
9. **Document:** update fixture/dataset authoring guides and record impactful changes.

If multiple packages share a fixture, mark it deprecated first, announce a migration deadline, and track remaining consumers. Delete only after verifying dependent teams have migrated.

## 12. Changing Fixtures Without Breaking Test Isolation

Shared fixtures can couple tests together if state persists too long. When replacing them, select the right scope:

- Function scope for data each test needs isolated.
- Class/module scope when tests truly share read-only resources with clean teardown.
- Session scope for expensive-to-start dependencies that carry no mutable state across tests.
- Dedicated transactions or database schemas when tests write data.

Do not widen scope just to speed up tests if doing so causes state leakage. For parallel tests, resource names, schemas, tenants, files, and queues need isolated namespaces per run/worker/test.

Example fixture providing a shared client without sharing mutable data:

~~~python
import pytest

@pytest.fixture(scope="session")
def api_client_factory():
    def create_client(base_url):
        return ApiClient(base_url=base_url)
    return create_client

@pytest.fixture
def isolated_order(api_client_factory, test_base_url):
    client = api_client_factory(test_base_url)
    order_id = client.create_order(test_data=an_order())
    yield client, order_id
    client.delete_order(order_id)
~~~

This is illustrative; if cleanup fails, log it and provide a mechanism to reclaim leftover data. If the API does not support deletion, use dedicated tenants/schemas or snapshot resets per the project's strategy.

## 13. Verifying Impact After Replacement

After each batch of changes, run relevant checks:

- Tests directly using the replaced fixture or dataset.
- Tests in the same module and tests with indirect dependencies.
- Sequential and parallel test runs.
- Contract tests for mocked APIs/services.
- Integration tests verifying real databases, transactions, and constraints.
- Migration or compatibility tests if data/schemas changed.
- CI workflows verifying data files are packaged and paths resolve properly.
- Coverage and test discovery checks to detect accidentally vanished tests.

Compare before/after counts of collected tests, pass/fail/skip outcomes, durations, retries, coverage, and key assertions. If test count drops, identify which tests disappeared and why. Do not treat a green suite as sufficient if a group of tests stopped being collected.

## 14. Example: Migrating from a Stale Mock to Contract Tests

Suppose tests calling `PaymentClient` use a hand-written mock. The mock always returns approved, whereas the real API added a declined state and now requires currency. Old tests could keep passing even if code omits currency or mishandles declines.

Migration plan:

1. Check the current API contract and identify required request/response fields.
2. Update mocks per contract, adding approved, declined, and timeout cases.
3. Add contract tests verifying the adapter sends the right fields and parses responses accurately.
4. Add a bounded integration test against a sandbox or real test service.
5. Run the test suite and compare before/after behavior branches.
6. Remove the old mock once no consumers remain and record the change.

Example adapter-level contract check:

~~~python
def test_payment_client_sends_currency(http_mock):
    http_mock.expect(
        method="POST",
        path="/payments",
        json={"amount": 1200, "currency": "VND"},
    ).respond(
        status=201,
        json={"status": "approved", "transaction_id": "txn-test-1"},
    )

    result = payment_client.create_payment(
        amount=1200,
        currency="VND",
    )

    assert result.status == "approved"
    assert result.transaction_id == "txn-test-1"
    http_mock.assert_all_called()
~~~

The mock library API in this example is illustrative. In a real repository, use the existing library and verify assertions check meaningful contracts rather than coupling tightly to unnecessary internal details.

## 15. Recording Changes and Maintenance Ownership

An asset-removal change should document:

- Removed or replaced component and rationale.
- Affected tests/modules/workflows.
- Replacement source and contract/schema version.
- Changes in coverage or test scope.
- Sequential, parallel, and CI verification results.
- Data deleted, migrated, or intentionally retained.
- Owner of the new factory, dataset, or mock.

Assign owners to shared fixtures and datasets. Owners are responsible for updating them when schemas/APIs change, reviewing impactful pull requests, and addressing stale data. For widely shared assets, require reviewers from the test infrastructure owning team.

## 16. Checklist for Removing Outdated Fixtures, Data, and Mocks

- [ ] Candidate list compiled and direct/indirect consumers identified.
- [ ] Classified as unused, outdated, duplicated, misleading, or historical.
- [ ] Current schemas, API contracts, and business rules verified.
- [ ] Owners and affected test scope identified.
- [ ] Replacement strategy via suitable fixture, factory, dataset, mock, or dependency exists.
- [ ] Test data is valid, isolated, and reproducible.
- [ ] Mocks/stubs accurately reflect the contract and key states.
- [ ] No unintended loss of coverage or skipped test discovery.
- [ ] Cleanup is safe when tests pass, fail, time out, or are cancelled.
- [ ] Sensitive data is removed or protected.
- [ ] Related tests, sequential/parallel suites, and CI ran appropriately.
- [ ] Verified no consumers remain before deleting old assets.
- [ ] Owners and documentation for replacement assets are updated.

## Conclusion

Removing outdated fixtures, test data, and mocks keeps the test suite aligned with current product schemas, contracts, and behaviors. Teams must locate both direct and indirect consumers, separate unused assets from purposeful historical data, pick proper replacements, and migrate incrementally. After removal, verify test discovery, coverage, isolation, cleanup, and CI results. When shared fixtures, datasets, and mocks have clear owners and update workflows, the test suite has fewer artificial dependencies, is easier to maintain, and produces more trustworthy results.

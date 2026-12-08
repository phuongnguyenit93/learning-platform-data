# Identifying Test Objects: Code, Services, Data, Configuration, and Deployment Artifacts

In the validation testing strategy (**VALIDATION_TESTING_STRATEGY**), accurately identifying test objects is the first step in turning quality requirements into executable and evaluable activities. If the scope is only stated vaguely, such as "test the payment feature" or "test the new release," the team will struggle to know exactly which components must be verified, which version is being evaluated, and which dependencies could alter the outcome.

A test object is a specific element for which the team wants to verify one or more properties. It can be a piece of code, a service, a data structure, a configuration, a software package, or an entire deployed product. A good scope needs to describe these objects, the relationships between them, the inclusion boundaries, and the types of evidence to collect.

## 1. What Is a Test Object?

A *test object* is a product, component, system, or element selected for testing. An object can be examined at multiple levels of granularity:

- A function, class, or module in source code.
- An API, background service, worker, scheduled job, or event-processing flow.
- A data table, schema, migration, dataset, or business state.
- A configuration file, feature flag, authorization policy, or deployment parameter.
- A library, package, container image, or installation bundle.
- A complete application, a release version, or a user flow spanning multiple services.

A test object must be identified clearly enough for others to determine the exact item that was tested. For example, "payment service" is not specific enough if the system has multiple services or multiple versions. It can be written as "payment-api version 2.8.1, image digest sha256:…, deployed to the staging environment with the new payment flag configuration."

### 1.1. Distinguishing Test Objects from Related Concepts

The following concepts often appear together but are not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| Test object | The element being tested. | Order creation API, database migration, web application. |
| Test basis | Documentation or information source used to determine what is correct. | Requirements, acceptance criteria, API contracts, business rules. |
| Test condition | An aspect or behavior that needs to be verified. | An unauthorized user cannot view another user's order. |
| Test case | Specific inputs, execution conditions, and expected results. | Send GET /orders/123 with an account that does not own the order and confirm a rejection response is received. |
| Test environment | Infrastructure and configuration where testing is performed. | Staging, database version, mock services, network, and test accounts. |

Distinguishing these concepts helps avoid writing a requirement or a scenario as if it were the actual object. For example, "ensure no unauthorized access" is a condition to verify; the API and authorization policy are the objects that can be tested to collect evidence for that condition.

## 2. Groups of Objects to Consider

Not every project needs to test every group. Choose based on changes, architecture, risk, and release goals. However, the team should review all of the groups below to avoid missing a component that affects product behavior.

### 2.1. Source Code and Software Components

Source code can be tested at the function, class, module, library, or package level. Properties commonly verified include:

- Business logic and calculations.
- Input data handling, boundary values, and error cases.
- Conditions, branches, loops, and state transitions.
- Exception handling, timeouts, retries, and resources.
- Access control and handling of sensitive data.
- Compatibility with interfaces or other library versions.

When scoping, specify the module path or name, code version or commit, and affected components. A code branch tested in an older commit does not automatically represent code that changed afterward.

Example:

| Object | Part to verify | Appropriate evidence |
|---|---|---|
| PriceCalculator | Taxes, discounts, rounding, and boundary values. | Unit tests with input partitions and boundary values. |
| AccessPolicy | Role-based permissions and resource ownership. | Unit tests and API-level security tests. |
| OrderRepository | Queries, transactions, and handling of missing data. | Component/integration tests with a test database. |

Do not use the list of changed files as the entire scope. A small change can affect many shared modules; conversely, a changed file may not require testing every behavior of the system. Trace from the change to the related behaviors and dependencies.

### 2.2. Services, APIs, and Processing Flows

A service can include multiple interfaces and processing mechanisms: HTTP APIs, RPC, message consumers, schedulers, background workers, or event streams. The test object needs to specify which interfaces and behaviors are included.

For APIs, identify endpoints, methods, request/response schemas, error codes, authentication, authorization, rate limiting, and version compatibility. For event-processing services, consider message format, ordering, duplicate handling, retries, dead-letter queues, and idempotency where applicable.

For example, the "order service" scope can be broken down into:

- Order creation and status query APIs.
- Consumer receiving payment events.
- Worker updating the status of expired orders.
- Notification mechanism after an order is confirmed.
- Communication with inventory and payment services.

A successful API test does not prove that related workers or event flows work properly. If these components belong to the business flow under evaluation, include them in scope or state clearly why they are not yet tested.

### 2.3. Data, Schemas, and State

Data is both an input and potentially an object to verify. Data scope should cover aspects that affect product correctness and safety:

- Schemas, data types, constraints, indexes, and relationships.
- Migrations, transformations, backfills, and compatibility with legacy data.
- Validation rules, completeness, uniqueness, and consistency.
- State before and after operations; historical data and new data.
- Boundary data, large data, missing data, or invalid data.
- Access permissions, masking, retention, and deletion of data.
- Recovery and integrity after errors or interruptions.

Specify the data type and source used to generate test data. Synthetic data, anonymized data, and copies of production data have different levels of representativeness and constraints. If anonymized data is used, verify that the transformation process does not strip out characteristics needed for test scenarios.

Do not include secrets or unnecessary personal data in scope documents. Record only safe identifiers, data types, sources, and preparation methods; credentials should be managed through an appropriate secrets mechanism.

### 2.4. Configuration and Feature Flags

The same source code can produce different behaviors depending on configuration. Therefore, configuration is also part of the testing scope, especially when changes involve:

- Environment variables and startup parameters.
- Feature flags, toggles, or feature enable/disable settings.
- Authorization policies, limits, and business rules.
- Connection, timeout, retry, and resource pool settings.
- Network, routing, TLS, and certificate configurations.
- Deployment parameters, autoscaling, health checks, and resource limits.
- Logging, metrics, tracing, and alerting configurations.

There is no need to list secret values. Identify configuration names, configuration sources, non-sensitive values or states to test, and target environments. For example: feature flag **new-checkout** enabled for the pilot user group and disabled for the rest.

If there are multiple configuration combinations, do not assume one combination represents all of them. Select combinations based on risk: default configuration, recommended configuration, boundary configurations, and combinations that can alter critical behavior.

### 2.5. Artifacts and Deployment Packages

Source code is not always identical to what is delivered to users. Building, packaging, signing, distributing, and deploying can introduce their own defects. Therefore, when verifying a release, the object should be identified in its actual artifact form:

- Packages, binaries, installers, or packaged libraries.
- Container images and their corresponding digests.
- Deployment manifests, charts, or bundles.
- Built frontend components and static assets.
- Distributed mobile or desktop application versions.
- The release running in the target environment.

Record the version, build number, commit, or artifact digest to ensure test results are tied to the exact product. If one artifact is tested and another is subsequently deployed, prior results are insufficient to prove the new artifact has been verified.

Verifying deployment artifacts also includes confirming that the component actually runs the right version, loads the right configuration, has working health checks, and connects to dependent services as expected.

### 2.6. The Product Seen from User Flows

At the system level, a test object can be an end-to-end flow experienced by users, even if that flow traverses multiple services and data types.

For example, an "account registration and activation" flow may involve the registration UI, account creation API, database, email delivery service, activation link, and status update mechanism. When choosing a flow as a test object, record its constituent components and start/end points so the team understands coverage boundaries.

A user flow can be tested end to end while individual components still require separate testing to pinpoint defects quickly and control boundaries. The two perspectives complement each other.

## 3. Defining Boundaries: Inclusions, Exclusions, and Dependencies

After listing the objects, define the scope boundaries clearly. Good boundaries help the team avoid two pitfalls: missing a critical dependency or expanding testing into unrelated areas without justification.

### 3.1. Explicitly State What Is Included

For each object, record at least:

- Object name and type.
- Version, commit, build, or artifact identifier.
- Behavior or property to be verified.
- Planned test level and evidence to collect.
- Relevant environment, data, and configuration.
- Directly affecting dependencies.

Example: "POST /orders API of order-service build 2026.11.16-rc2; verify order creation, permission checks, total calculation, and duplicate request handling; run integration tests on staging with database version X and feature flag Y."

### 3.2. Explicitly State What Is Excluded

A testing scope may have exclusions due to time, access, environment, or risk constraints. Exclusions must be stated clearly along with their rationale and expected impact.

Example:

| Excluded item | Rationale | Impact and handling |
|---|---|---|
| Testing against the production payment gateway | Real transactions are not permitted during the verification phase. | Use sandbox and explicitly state there is no evidence from production transactions. |
| Peak-scale load testing | The staging environment lacks sufficient resources. | Evaluate separately in a dedicated load environment before the release milestone. |
| An unsupported legacy browser | Outside the committed platform matrix. | Document in support criteria and notify if any users are affected. |

Do not write "out of scope" without stating the impact. An excluded item may still carry significant risk; decision-makers need to know whether that risk is accepted, mitigated, or needs verification in another step.

### 3.3. Map Dependencies

An object rarely operates in isolation. Map direct and indirect dependencies that could affect outcomes, such as:

- Internal services called via APIs or message brokers.
- Databases, caches, object storage, and search systems.
- Identity, payment, email, or mapping providers.
- Network infrastructure, DNS, certificates, and load balancers.
- Libraries, runtimes, operating systems, and deployment platforms.

For each dependency, determine how it will be verified: real system, sandbox environment, contract test, mock, or stub. State simulation boundaries clearly and what has not been proven by that simulation approach.

## 4. Process for Identifying Test Objects

You can follow this process for each change or release.

### Step 1: Identify Objectives and Test Basis

Read the relevant requirements, acceptance criteria, designs, interface contracts, and business rules. Determine what must be true, who is affected, and the consequences if it is wrong.

### Step 2: Trace the Change to Affected Components

Start from the commit, requirement, or user flow. Identify related source code, services, APIs, data, configuration, and artifacts. Consider both shared components and dependent flows.

### Step 3: Choose an Appropriate Level of Granularity

Break items down into objects specific enough to assign owners and collect evidence. There is no need to split every file into a separate object; group by meaningful technical or behavioral boundaries.

### Step 4: Assess Risk and Choose Verification Methods

Prioritize objects with high impact, high defect likelihood, complex changes, or low defect detectability. Choose unit, component, integration, contract, end-to-end, or non-functional testing depending on the property to verify.

### Step 5: Define Environment, Data, and Configuration

Record dependency versions, data sources, initial state, feature flags, and configurations needed to reproduce results. Specify which services are replaced by simulations.

### Step 6: Record Boundaries and Gaps

List inclusions, exclusions, assumptions, unavailable dependencies, and remaining risks. If a gap can affect a release decision, specify follow-up actions and an owner.

### Step 7: Link Objects to Evidence

Each key object should be linked to its corresponding test conditions, test cases, results, and defects. This helps show which objects have not been tested and which changes may invalidate previous evidence.

## 5. Example: Scoping a Payment Feature

Suppose a new version changes how order totals are calculated and integrates with a payment provider. The phrase "test the payment feature" does not tell the team what needs to be verified. A concrete scope can be described as follows:

| Group | Test object | Verification scope |
|---|---|---|
| Source code | PriceCalculator | Item prices, taxes, discounts, rounding, and boundary values. |
| Source code | PaymentStateMachine | Valid state transitions, rejecting invalid transitions, and duplicate handling. |
| Service | payment-api | Authentication, authorization, schemas, error codes, and idempotency keys. |
| Service | Payment callback handler | Signatures, duplicate messages, delayed callbacks, and retries. |
| Data | payment and order tables | Constraints, relationships, states, and post-transaction consistency. |
| Data | New migration | Upgrading existing data and compatibility with the previous version. |
| Configuration | payment.provider, timeout, and retry | Correct configuration loading, timeout handling, and behavior when the service is slow. |
| Configuration | Feature flag new-payment-flow | Enabling/disabling for the right user group without affecting the legacy flow. |
| Deployment artifact | Payment service image of the release candidate | Correct digest, runtime configuration, health checks, and startup behavior. |
| User flow | Order payment from UI to final result | Creating the transaction, receiving the callback, and displaying a consistent status. |

The scope can also note:

- **Included:** unit tests for pricing and state transitions; integration tests with the database; contract tests with the provider; end-to-end tests in sandbox; feature flag toggle configuration checks.
- **Excluded:** real-money transactions in production and peak load on production infrastructure.
- **Limitations:** the sandbox does not fully reproduce real provider latency and network errors.
- **Required evidence:** test results per object, logs/traces for error flows, artifact digest verification, and migration check results.
- **Residual risks:** behavior under production load and provider-specific incidents must be monitored during a controlled rollout.

This example shows that a feature can simultaneously involve code, services, data, configuration, and deployment artifacts. Testing only the pricing code does not give the team enough evidence for the entire payment flow.

## 6. Test Scope Template

You can use the following template to standardize how scope is described across developers, testers, and approvers:

~~~text
Change / release name:
Testing objective:
Test basis (requirements, acceptance criteria, contracts):

Test objects:
- Source code / module:
- Service / API / worker:
- Data / schema / migration:
- Configuration / feature flag:
- Artifact / deployment package:
- User flow:

Version identifier:
Environment and configuration:
Test data and initial state:
Dependencies and simulation approach:

In scope:
Out of scope:
Assumptions and limitations:
Residual risks:

Conditions to verify:
Test layers and expected evidence:
Owner:
Completion criteria:
~~~

For small projects, unrelated items can be merged or marked "not applicable," but an important item should not be left blank without explanation.

## 7. Maintaining Scope as the System Changes

Testing scope is not a static document. It needs to be reviewed whenever changes occur to code, schemas, APIs, configuration, dependencies, platforms, or deployment artifacts.

When a change occurs, identify:

1. Which objects changed directly?
2. Which objects depend on what changed?
3. Which test conditions or test cases are affected?
4. Does previous evidence still apply to the current version?
5. Is additional regression testing or testing in another environment needed?

For example, a schema change can affect read services, reports, workers, and rollback capability. Changing a feature flag can create additional behavioral branches to verify. Updating a platform library can affect multiple services even if business code does not change.

Record the object's version alongside test results. When the version changes, the team can identify which evidence needs to be re-run instead of assuming old results remain valid.

## 8. Common Mistakes

- **Listing only feature names:** a feature name does not identify the components, versions, and boundaries to test. Decompose it into related code, services, data, configuration, and artifacts.
- **Testing only source code:** product behavior also depends on builds, configuration, data, integrations, and deployment environments.
- **Forgetting data and migrations:** new code may work with clean data but fail when processing legacy or inconsistent data.
- **Treating mocks as real systems:** mocks help isolate components but do not prove that real integrations work properly.
- **Not identifying versions:** without knowing which commit or artifact was tested, results are hard to reproduce and hard to apply to release decisions.
- **Not documenting exclusions:** readers may mistakenly assume all risks have been covered.
- **Not updating scope after changes:** old evidence may no longer match new code or configuration.

## 9. Checklist Before Finalizing Scope

- [ ] Objectives and test basis are defined.
- [ ] Objects are decomposed clearly enough across code, services, data, configuration, and deployment artifacts where relevant.
- [ ] Each key object has a version or artifact identifier.
- [ ] Behaviors and properties to verify are described.
- [ ] Reproducible environment, data, and configuration are specified.
- [ ] Internal and external dependencies are mapped.
- [ ] Inclusion and exclusion boundaries have rationale.
- [ ] Mocks, stubs, sandboxes, and simulation limitations are stated clearly.
- [ ] Objects are linked to test cases and expected evidence.
- [ ] There is a way to re-evaluate scope when code, data, configuration, or artifacts change.

## Conclusion

Identifying test objects helps the team know exactly which parts of the system are being evaluated and what evidence needs to be collected. A reliable scope looks end to end from source code to services, data, configuration, and actual deployed artifacts; at the same time, it clearly states versions, dependencies, boundaries, and unverified areas. When scope is described concretely, testing becomes easier to assign, reproduce, and connect directly to release decisions.

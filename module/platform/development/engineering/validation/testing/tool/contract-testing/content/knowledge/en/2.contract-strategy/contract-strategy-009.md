# Criteria for Selecting a Suitable Integration Point for a Pilot

## 1. Why pick an integration point before rolling out contract testing?

When starting to adopt contract testing, a development team should not immediately write contracts for every API in the system. A pilot needs one sufficiently clear integration boundary to prove that contracts can be created, shared, verified, and used as CI/CD signals. Only from lessons learned should the team expand the workflow to other integrations.

An **integration point** is a specific relationship between an interface-using component (**consumer**) and an interface-providing component (**provider**), along with one or more identifiable interactions. For instance, the integration point between `order-service` and `inventory-service` could be the `GET /v1/inventory/{sku}` call used to check stock. It does not mean the entire `inventory-service` API, much less the whole ordering system.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, the problem is approached through Java/Spring practice: using Pact to express consumer needs and verify providers, Pact Broker to manage contracts and versions, or Spring Cloud Contract to generate provider tests and stubs. Pick a pilot point where the team can complete a closed loop and observe real value in catching breaking integration changes.

### What must a good pilot prove?

A pilot does not merely prove that tools run. Its results should answer:

1. **Is there real integration risk worth addressing?** If the provider changes requests/responses, could the consumer break without existing tests catching it in time?
2. **Can both sides verify independently?** The consumer runs tests against mocks/stubs per contract; the provider runs verification against the real implementation in a test environment.
3. **Are results repeatable?** Provider states, input data, and run conditions are clearly prepared, avoiding flaky failures.
4. **Is there workflow integration evidence?** CI publishes or exchanges the right contract, verifies relevant versions, and surfaces errors when both sides become incompatible.
5. **Is it scalable?** Teams identify who owns contracts, how new interactions are added, how changes are handled, and how the next integration point is chosen.

The "easiest" endpoint that rarely changes and has no dependent consumers may verify tool installation, yet fails to prove real value. Conversely, a multi-party payment flow requiring real data and hard-to-control external environments may be too big a target for the first pilot round. The sweet spot usually lies between **business significance** and **ability to complete an independent two-sided verification loop**.

## 2. Distinguishing pilot scope from service scope

Before scoring candidates, write down the exact boundary and interactions to protect.

| Level | Example | Suitable as initial pilot scope? |
|---|---|---|
| Whole system | "Test the entire purchase workflow" | Too broad; depends on many services and environments |
| Entire service | "Write contracts for all `inventory-service` APIs" | Usually too many interactions for one pilot |
| One service boundary | "`order-service` calls `inventory-service`" | Good for identifying two teams and collaboration mechanics |
| Small set of interactions | "Look up in-stock SKU and non-existent SKU" | **Preferred starting scope:** clear preconditions, responses, and data |

An integration point may use synchronous HTTP request/response, message broker events, or another protocol. For Java/Spring applications starting out, a synchronous HTTP API with explicit requests and responses is usually easier to pilot because paths, methods, headers, bodies, and provider states can be isolated precisely. This is a choice to reduce initial complexity, not a limitation of contract testing.

For example, the statement **"pilot the order–inventory integration"** is still vague. A testable statement looks like:

> Consumer: `order-service`; provider: `inventory-service`; interaction: `GET /v1/inventory/SKU-42`; scenario: SKU exists, is in stock, and provider returns the structure used by ordering logic; both teams verify in separate pipelines.

Clear scope enables estimating effort, assigning accountability, and recognizing when the pilot is complete.

## 3. Mandatory prerequisites before scoring

Use an eligibility gate before applying a scorecard. If a candidate lacks essential prerequisites, an attractive total score still will not make the pilot achievable.

| Prerequisite | Screening question | If not met |
|---|---|---|
| Defined boundary | Have you identified one real consumer using one specific provider's interface? | Narrow scope; clarify interactions before starting |
| Owners on both sides | Are there people accountable for consumer code, provider code, and resolving verification failures? | Proceed only once owners and coordination exist |
| Ability to verify provider | Can the target provider version run in a test environment and receive requests? | Find a way to run provider tests; otherwise pick another candidate |
| Controllable state | Can required data states for interactions be seeded and repeated reliably? | Design fixtures, test databases, or provider-state handlers |
| Observable interface | Are request/response or event structures and expected conditions describable? | Clarify interfaces, examples, and rules before writing contracts |
| Pipeline integration rights | Can teams add tests to build/CI and share contract or stub artifacts? | Establish access, sharing channels, and pipeline owners |

Not every prerequisite must be finished on day one: for instance, a new Broker might be stood up during the pilot. However, **there must be feasibility and an owner accountable for resolving** those prerequisites. If provider verification cannot be executed, the pilot only proves the consumer runs against mocks, not two-sided compatibility.

For example, an external vendor's payment API may be critical, yet your team does not control the provider, lacks a partner channel to run verification, and has no visibility into when the interface changes. That is a poor candidate for an initial two-sided Pact pilot. Teams can choose an internally owned integration first, then evaluate suitable testing strategies for external vendors later.

## 4. Weighted scoring criteria

Once candidates pass screening, score each criterion from **1 to 5**: 1 is very low or hard to achieve, 3 is moderate/needs partial setup, and 5 is clear and favorable. Scores should be discussed jointly by both teams with concrete evidence, rather than estimated by a single individual.

Suggested weights for a first pilot:

| Code | Criterion | Weight | What a score of 5 represents |
|---|---|---:|---|
| C1 | Business impact if integration fails | 15% | Integration bug impacts an important business flow with clear consequences |
| C2 | Likelihood of breaking compatibility changes | 15% | API/message changes actively, parallel work exists, or interface bugs occurred before |
| C3 | Need for independent releases | 10% | Consumer and provider deploy on separate cadences and need version compatibility verification |
| C4 | Readiness of both owning teams | 15% | Clear contacts, agreed workflow, and ability to edit code/tests on both sides |
| C5 | Clarity and boundedness of interactions | 10% | Requests, responses, scenarios, and matching rules are clearly specified; small scope |
| C6 | Repeatability of data and state | 15% | Isolated provider states can be seeded, rerun, and run in parallel stably |
| C7 | Tooling and CI readiness | 10% | Easy to add Java/Spring tests, run provider, exchange contracts, and view CI results |
| C8 | Pilot cost/complexity | 10% | Work fits agreed timeline and staffing with few external dependencies |
| | **Total weight** | **100%** | |

**Composite score calculation** (scale of 100):

\[
\text{Pilot score}=\sum_{i=1}^{8}\frac{\text{Score }C_i}{5}\times\text{Weight }C_i
\]

A high score indicates a candidate balances value and achievability well in the team's context. It does **not** mean the candidate carries the single highest risk across the entire system. For later expansion once teams are proficient, weights on C1, C2, or C3 can rise while C7 and C8 drop. Weights are a discussion aid, not a mandatory standard of Pact or Spring Cloud Contract.

### Candidate comparison example

Suppose all three boundaries below pass screening. Illustrative scores are listed from C1 to C8:

| Candidate | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C8 | Score /100 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A. Order → Inventory: check stock | 4 | 4 | 5 | 5 | 5 | 5 | 4 | 5 | **92** |
| B. Order → Shipping: fetch shipping fee | 3 | 4 | 4 | 4 | 4 | 3 | 4 | 4 | **74** |
| C. Order → Notification: send alerts | 3 | 3 | 4 | 4 | 3 | 4 | 3 | 3 | **68** |

Candidate A's score is `(4×15 + 4×15 + 5×10 + 5×15 + 5×10 + 5×15 + 4×10 + 5×10) / 5 = 92`. Candidate A fits a pilot well because the team controls both sides, stock lookup is business-meaningful, and SKU data is reproducible. Candidates B and C are not necessarily less important; they are simply harder for the initial trial under current assumptions.

If a candidate fails a mandatory prerequisite in section 3, mark it **ineligible** rather than inflating scores to justify picking it. For example, payments with an external provider that cannot be verified in a test environment require addressing ownership/verification feasibility before scoring.

## 5. Deep assessment across four dimensions before deciding

Total scores help prioritize. Before making the final decision, examine evidence across four dimensions: value, contractability, data, and operations.

### 5.1. Value: is the integration risk concrete?

Ask "what breaks if the interface changes?" rather than merely "which API is important?". In order–inventory integration, renaming `available`, changing `quantity` from number to string, or changing the status code when an SKU is missing can cause the consumer to misprocess orders. Such changes are exact targets for contract tests to catch.

A history of integration bugs, PRs modifying DTOs, multiple consumers calling an endpoint, or two separate deployment pipelines provide stronger evidence than a vague claim that "this service is complex". For an API barely anyone calls, a green contract test yields little learning even if initial setup is trivial.

### 5.2. Contractability: can consumer needs be specified?

Ideal pilot interactions have:

- Clear method/path or message type; known consumer requests.
- Known headers, query parameters, and body fields the consumer depends on.
- One success response and, if important to the consumer, one concrete error case.
- Clear distinction between example values and matching rules to enforce.
- Observable breaking changes without running the whole system.

Avoid choosing interactions where teams have not agreed on field semantics, designs churn constantly, or the true consumer is unclear. A contract test built on a shared misunderstanding between both sides can still pass; passing tests do not by themselves prove the agreement reflects real business needs.

### 5.3. Data: are provider states independent?

An interaction requiring "SKU-42 has stock equal to 5" needs a way to set up that data. If tests rely on a shared mutable database, results easily flake. In Spring applications, you can use:

- Repositories/fixtures seeding data before each interaction and cleaning up afterward.
- Dedicated test databases or Testcontainers for reproducible state.
- Pact provider-state handlers mapping state names to setup steps.
- Spring Cloud Contract test configs/base classes creating state for generated tests.

A pilot should not require executing full customer registration, payment, and shipping workflows just to create one record. The easier data is to isolate, the more reliably contract errors are separated from environment errors.

### 5.4. Operations: can both pipelines connect?

The consumer must be able to run tests without the real provider always running. The provider must be able to fetch relevant contracts and run verification against its own application. If using Pact Broker, teams must define consumer/provider names, version identifiers, branches, and result publishing. If using Spring Cloud Contract, teams must agree on contract DSL storage, test generation, and stub publishing for consumers.

Once contracts verify successfully, the pilot's value also lies in visibility within pull requests and CI builds. If a test only runs manually on a developer's laptop, the team has not yet proven a repeatable multi-contributor workflow.

## 6. Concrete pilot example with Java/Spring

Pick the boundary where `order-service` (consumer) calls `inventory-service` (provider) over HTTP. The consumer checks an SKU before creating an order. Start with two interactions: product in stock and product not found.

**Interaction A — SKU exists, in stock:**

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

**Interaction B — SKU does not exist:**

~~~http
GET /v1/inventory/UNKNOWN-SKU HTTP/1.1
Accept: application/json

HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "PRODUCT_NOT_FOUND"
}
~~~

These values and status codes are an **example contract agreed by both teams**, not a universal standard for every inventory API. If the consumer does not read `quantity`, decide whether that field needs constraining; if the consumer reads and uses it, the contract must specify its data type and relevant rules. If error code `PRODUCT_NOT_FOUND` drives user-facing responses in the consumer, protect the error structure as well.

For testing, define two corresponding provider states:

| Business state name | Setup in `inventory-service` | Expectation |
|---|---|---|
| `SKU-42 is available` | Create `SKU-42` record with `quantity=5` in test database | API returns 200 and matching structure |
| `UNKNOWN-SKU does not exist` | Ensure no `UNKNOWN-SKU` record exists | API returns 404 and agreed error code |

With **Pact**, the consumer team writes interactions in Pact JVM and uses the mock provider to test the real HTTP client, then publishes the pact to Pact Broker. The provider team uses JUnit/Pact verification to run both interactions against real `inventory-service` in a test environment, preparing each provider state before its interaction.

With **Spring Cloud Contract**, the team can define both cases in provider-managed contract DSL, generate tests to check the provider, and package stubs for the consumer to test its client. The pilot should pick one primary contract management approach for this boundary to avoid two unsynchronized sources describing the same behavior.

### Proving detection of breaking compatibility changes

A pilot that only runs green is not convincing enough. Once tests are green, make an intentional test change on a development branch: for instance, rename `available` to `inStock` while keeping the old contract. Proper provider verification must fail and CI must highlight the affected interaction. Then revert the change or update following an agreed compatible path.

This is a **negative-signal verification experiment in a dev environment**, not a change shipped to production. If overly broad matchers allow the change to slip past verification, the team has clear evidence to tighten matching rules to match consumer needs.

## 7. Choosing tools for the selected integration point

Do not let existing familiarity with one library dictate the entire pilot scope. After selecting the boundary and contract owner, pick the tool fitting the collaboration model.

| Context | Potentially suitable approach | What to verify when choosing |
|---|---|---|
| Consumer proactively publishes interactions used; provider serves multiple consumers | Pact + Pact Broker | Consumer tests generate pacts; provider verification pulls right contracts; versions and results are traceable |
| Spring provider manages contract DSL and wants tests/stubs generated from one source | Spring Cloud Contract | Provider build generates accurate tests; consumers fetch exact stub versions |
| Same team owns consumer/provider, deploys together, rare interface changes | May start with component/integration tests | Add contract tests only if boundary carries compatibility risk worth protecting |
| Provider is an external service without verification rights | Needs dedicated external-API testing strategy | Cannot claim two-sided contract verification based solely on local mocks/stubs |

Pact Broker supports storing contracts, verification results, and version metadata. Deployability checks like `can-i-deploy` are meaningful only when versions, verification results, and deployment states are recorded accurately. One passing interaction does not prove all running versions are compatible.

## 8. Minimal pilot execution plan

A sequenced rollout reduces situations where contracts are written without provider verification or result tracking.

~~~mermaid
flowchart TD
    A[Select one consumer-provider boundary] --> B[Agree on interactions and completion criteria]
    B --> C[Consumer test with mock or stub]
    C --> D[Share versioned contract]
    D --> E[Provider prepares state and verification]
    E --> F{Verification passes?}
    F -->|No| G[Adjust interaction or provider]
    G --> E
    F -->|Yes| H[Test breaking change on test branch]
    H --> I[Observe CI catch failure at right point]
    I --> J[Evaluate results and decide expansion]
~~~

Work can be broken into concrete milestones:

1. **Confirm boundary and owners.** Record consumer name, provider name, endpoint, contract source, and who has permission to edit CI.
2. **Define interactions and states.** Pick one success case and one error case the consumer actually uses; agree on test data.
3. **Create consumer tests.** Run the real client against mock/stub per contract; confirm requests are sent and responses handled properly.
4. **Verify provider.** Run the real provider in a test environment, set up isolated states, and execute all published interactions.
5. **Integrate with CI and versioning.** Share exact contracts or stubs, record build versions, and clarify pre-deploy checks.
6. **Run negative experiment.** Intentionally mutate the interface on a test branch to prove the pipeline detects divergence, then revert.
7. **Retrospective and decision.** Compare outcomes against success criteria; record maintenance effort, standardization needs, and next expansion target.

This is a logical sequence, not a fixed calendar schedule. Pilots may take longer or shorter depending on repository readiness, CI permissions, and infrastructure. Avoid hard time commitments before verifying those dependencies.

## 9. Defining acceptance criteria before writing tests

Because a pilot aims to validate applicability, define completion criteria upfront. The table below can serve as a template:

| Outcome to prove | Acceptance evidence |
|---|---|
| Consumer actually uses the contract | Consumer test calls real HTTP or message client and passes against mock/stub |
| Provider satisfies the contract | Provider verification runs on provider app in test environment; all selected interactions pass |
| Provider states are repeatable | Tests can rerun with isolated fixtures without manual edits to shared data |
| Breaking interface changes are caught | Intentional field/status mutation fails verification on the exact interaction |
| Contracts tie to builds | Explicit version/commit and contract/stub source identify which versions both sides tested |
| CI provides actionable feedback | Tests run automatically; results and failure details surface to code authors |
| Expansion decision made | Team documents effort, limitations, maintenance owners, and next integration point |

Items such as "contract test runtime under a set budget", "zero flaky runs across consecutive executions", or "no manual data adjustments needed" can be quantified per organizational environment. Avoid picking arbitrary thresholds and treating them as universal standards.

**Distinguish technical success from operational success:** getting consumer tests and provider verification running is initial technical success; without clear ownership, shared versions, and pipeline integration, the workflow is not ready to scale.

## 10. Signals to choose a different integration point

During screening, consider switching candidates if any of these appear:

- Nobody can modify or boot the provider to run verification.
- The interaction depends on an external service lacking a test environment or coordination channel.
- Standing up minimal provider state requires running an entire multi-service user journey.
- The API is still in early design with unagreed requests/responses, causing contracts to churn before a real consumer exists.
- No consumer actually uses the interaction; expectations are fabricated just to make a mock server pass.
- Tests depend on production data or shared accounts that cannot be safely seeded/reset.
- Pilot scope requires too many endpoints, teams, and protocols to demonstrate small initial value.
- There is no path to bring verification results into change reviews, or nobody owns fixing failing tests.

If only Broker config, pipeline permissions, or a simple fixture is missing and the team can add it within pilot scope, the candidate need not be disqualified. The difference lies between **resolvable dependencies** and **unverifiable conditions**. Record action items and owners instead of penalizing scores repeatedly for the same issue.

## 11. Pilot selection decision template

Before writing code, a concise decision record helps teams align scope and prevent uncontrolled expansion. The template below is illustrative only:

~~~yaml
pilot:
  name: order-inventory-availability
  consumer: order-service
  provider: inventory-service
  protocol: HTTP
  interactions:
    - "GET /v1/inventory/SKU-42 -> 200"
    - "GET /v1/inventory/UNKNOWN-SKU -> 404"
  business_risk: "Consumer misreads stock availability when response changes"
  contract_owner: "Agreed by consumer and provider teams"
  consumer_test: "Real HTTP client against Pact mock server"
  provider_verification: "Inventory Spring Boot in test environment"
  state_setup: "Isolated fixtures for existing and missing SKUs"
  contract_distribution: "Pact Broker, with commit version/branch"
  ci_evidence: "Consumer test, provider verification, and failure reports"
  negative_experiment: "Rename available to inStock on test branch"
  exit_decision: "Keep/expand/adjust based on acceptance criteria"
~~~

If your organization uses Spring Cloud Contract, `consumer_test`, `contract_distribution`, and `provider_verification` can be adjusted to stub-based testing, provider-colocated contracts, and DSL-generated tests. Most importantly, the decision record captures **one agreed contract source**, accountable owners, data state, and required evidence.

## 12. Self-application scenario

Suppose a Java/Spring team has four integration points: ordering–inventory, ordering–partner payments, ordering–shipping, and ordering–email delivery. The team is new to Pact and has capacity for only one pilot.

Perform the following:

1. List consumer, provider, protocol, and owners for each point.
2. Eliminate or defer candidates lacking a way to verify the provider or prepare data.
3. Score the eight criteria C1–C8 using evidence from the current system; do not mechanically copy illustrative numbers.
4. Select one point with at least one breaking interface change that can be safely tested on a development branch.
5. Write a short brief covering interactions, provider states, how consumer tests run, provider verification, version source, and acceptance criteria.

When presenting your choice, explain why the candidate both generates learning value around interface compatibility and is feasible to complete end-to-end across both sides. If the most business-critical candidate cannot verify the provider, log it as a future improvement priority and choose a better-suited internal point for the initial pilot round.

## 13. Conclusion

A suitable integration point for piloting contract testing must satisfy three conditions simultaneously: **real integration risk**, **a small and testable set of interactions**, and **operational feasibility to verify both consumer and provider**. Screening prerequisites prevent picking an unachievable scope; weighted scorecards facilitate transparent cross-team discussion; acceptance criteria ground decisions in evidence rather than the feeling that tools are "installed".

In the Java/Spring ecosystem, Pact, Pact Broker, and Spring Cloud Contract turn contracts into executable tests and connect them to CI/CD. A pilot's value shines brightest when a breaking interface change is caught early, failures trace back to exact interactions and versions, test data runs repeatably, and both owning teams can sustain the workflow after the pilot ends.

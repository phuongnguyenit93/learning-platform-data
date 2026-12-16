# Work In Progress pacts and includeWipPactsSince scope

## 1. Why consider Work In Progress pacts?

Suppose `order-service` (consumer) calls `inventory-service` (provider) over HTTP. On the `main` branch, the consumer needs only basic stock data:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"SKU-42","quantity":5}
~~~

Meanwhile, a consumer developer is building on branch `feature/reservation` and needs an additional `reservable` field. The consumer test generates a new pact and publishes it to the Pact Broker under this branch name. The provider still runs CI on `main` and selects only the latest pact from **each consumer's main branch**.

Result: provider CI can report **PASS** against the old pact, yet **never sees** the new feature pact omitted from selectors. The provider team loses the chance to catch the `reservable` expectation early before both sides coordinate release.

**Work In Progress pacts** (**WIP pacts**) solve this piece: in Pact Broker workflows supporting WIP, the Broker can **automatically append pacts still in progress that are not in the explicit selection set and meet WIP criteria**, giving the provider early feedback on new consumer contracts.

`includeWipPactsSince` is the **cutoff date limiting the scope for considering WIP pacts**. It keeps the provider from automatically pulling in all ancient historical contracts simply because WIP was enabled.

Within the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, this topic connects Pact JVM consumer tests, Java/Spring provider verification, Pact Broker, branch/version management, and CI/CD. This lesson is in the **Contract Selection** chapter; the goal is understanding **how WIP expands the verified pact set and how to bound that scope appropriately**, without treating WIP as a mechanism that self-certifies compatibility.

> **Version note:** Selector representation, properties enabling WIP/pending, exact WIP eligibility criteria, and result behavior can depend on Pact Broker/Pact JVM tool versions. Illustrative configuration snippets must be checked against your active version before placing them into real CI. Do not assume all older Pact Broker versions support the exact same configuration.

## 2. Four concepts that must be kept separate

| Concept | Which question does it answer? | Impact |
|---|---|---|
| **Consumer version selector** | Which consumer versions do we **actively** want to check? | Forms the explicitly selected pact set |
| **WIP pacts** | Are there any in-development pacts worth extra feedback even though **not explicitly selected**? | Broker can append pacts to the verification set |
| **`includeWipPactsSince`** | From which **cutoff date** should WIP be considered so we don't drag in all old history? | Bounds WIP candidate set |
| **Pending pact** | How should results of a new, unsupported pact affect **build status**? | Separates recorded mismatches from blocking the provider build |

These concepts are related but **not synonymous**:

- A pact can be **explicitly selected** without being WIP.
- A WIP pact can be **automatically added** alongside pacts chosen by selectors.
- `includeWipPactsSince` limits only **WIP candidates**, and does not replace selectors.
- Pending is a state/semantics for **evaluating verification results**; WIP is about **selecting additional contracts**.

If WIP is misunderstood as “ignoring failing pacts,” pipelines easily become collectors of FAIL results while developers mistakenly believe the provider is compatible.

## 3. What does the Pact Broker know about a pact?

A pact is not just a JSON body. The Broker stores and links information such as:

~~~text
Consumer pacticipant: order-service
Consumer version:     C201 (immutable commit/build)
Consumer branch:      feature/reservation
Provider pacticipant: inventory-service
Pact content:         GET /v1/inventory/{sku}
Published:            timestamp when pact was published

Provider version:     P501 (immutable commit/build)
Provider branch:      main
Verification result:  PASS / FAIL for the verified pact
~~~

WIP conditions use **history and version/branch/verification relationships in the Broker**, rather than guessing directly from interaction names or response status codes.

For instance, `feature/reservation` is not automatically WIP just because it contains the word `feature`. The Broker must check rules regarding new pacts, whether already selected, timestamps, and verification history. A `main` branch can also introduce new changes; conversely, a pact from a feature branch already verified successfully in the relevant context may no longer be a WIP candidate for that same scope.

**Never fabricate branch names to “force” WIP to appear.** Publish accurate consumer versions/branches and configure WIP transparently on the provider side.

## 4. Consumer-driven workflow before enabling WIP

Normal flow:

~~~mermaid
flowchart TD
    A["order-service consumer Pact tests"] --> B["Publish Pact C-main, branch main"]
    C["order-service feature Pact tests"] --> D["Publish Pact C-feature, branch feature/reservation"]
    B --> E["Pact Broker"]
    D --> E
    E --> F["Provider CI with explicit selector: mainBranch"]
    F --> G["Select specified main pact"]
    G --> H["inventory-service provider verification"]
    H --> I["Publish result for provider version"]
~~~

This is the **explicit-selection-only** case. Pact `C-feature` is already in the Broker, yet because it is outside selectors, it may **not be checked** during the provider CI run.

The consequence is not necessarily an unsafe release—the feature branch may not be deployed yet—but the chance for early provider feedback is lost. When two teams want continuous deployment with minimal manual coordination, this gap becomes significant.

## 5. What changes when WIP is enabled?

Continue selecting critical pacts via selectors, while asking the Broker to find eligible WIP candidates as well:

~~~mermaid
flowchart TD
    A["Provider version + branch"] --> B["Pact Broker"]
    C["Explicit consumer version selectors"] --> B
    D["Enable WIP + includeWipPactsSince"] --> B
    B --> E["Explicitly selected pact set"]
    B --> F["Eligible WIP candidates per Broker"]
    E --> G["Final pact set for provider verification"]
    F --> G
    G --> H["Pact JVM runs each interaction on Spring provider"]
    H --> I["Record PASS/FAIL by pact and provider version"]
~~~

You can picture it as:

~~~text
Pacts selected to verify
    = pacts from active selectors
      + additional WIP pacts determined by Broker
      - duplicates handled by Broker selection rules
~~~

This is a **conceptual formula**, not an exhaustive mathematical definition of the WIP set in every version. The Broker also applies conditions on pact content version, provider branch, and verification history. Do not write custom scripts filtering pacts that “have never PASSED anywhere” and claim they match Broker WIP selection identically.

### WIP does not replace explicit selectors

If a mandatory goal is protecting consumers **currently deployed to production**, use appropriate selectors/deployment metadata. Do not wait for those pacts to be picked up as WIP: WIP is designed to add **in-progress changes**, not represent the complete list of integrations requiring pre-deployment safety.

## 6. What does “Work In Progress” mean for selection?

Operationally, think of WIP as new pacts worth surfacing to the provider that are **not selected by the current selector set** and still need feedback for the **provider context under verification**. When the Pact Broker calculates WIP, it relies on verification metadata/history rather than a `wip=true` flag manually inserted into JSON by the consumer.

A scenario:

| Pact | Consumer branch | Illustrative situation | Observation |
|---|---|---|---|
| A | `main` | Selected by `mainBranch` selector | Need not be added again via WIP |
| B | `feature/reservation` | New pact, unselected and not yet supported by provider branch per relevant history | May be a WIP candidate |
| C | `feature/legacy-ui` | Old pact, unselected, outside configured WIP cutoff date | May not be added automatically |
| D | `feature/reporting` | Pact already verified in relevant scope | Must inspect Broker history/rules, not infer from branch name |

The word **“may”** is intentional: eligibility is determined by the Pact Broker from real data, not from a hypothetical table. When you need certainty about which candidates were chosen, inspect the **actual pact list returned by the Broker for provider verification**.

### A consumer with multiple versions on the same branch

Suppose branch `feature/reservation` publishes C201, C202, then C203. WIP selection is not a loop meant to verify **every commit ever published on the branch**. Typical workflow selectors emphasize the latest/relevant pact versions per branch and Broker rules. To check a specific historical consumer version, use an explicit selector/version instead of expecting WIP to pull entire history.

### Not “every unverified pact”

Beginners often define it as:

> “Any pact without a PASS automatically stays WIP forever.”

That definition is too broad. Verification history can depend on provider branch, pact content, and version; the `includeWipPactsSince` cutoff also filters out older candidates. A pact superseded by newer content on the branch does not necessarily need to be chosen as an independent candidate either. The Broker itself decides the queried WIP set.

## 7. What does `includeWipPactsSince` do?

`includeWipPactsSince` is a configuration parameter bounding the **start time for considering WIP pacts**. In many integrations, the value is an ISO calendar date:

~~~text
YYYY-MM-DD
~~~

Example:

~~~text
includeWipPactsSince = 2026-10-01
~~~

Practical meaning: when adding WIP candidates, the Broker uses this date cutoff to **avoid dragging in ancient pact history outside the relevant WIP window**, according to pact publish/change date rules supported by the Broker version.

Key points:

- It does **not** mean “only run verification from 2026-10-01.”
- It does **not** replace consumer/provider versions.
- It does **not** mean “only consider Git commits since 2026-10-01” by reading Git.
- It does **not** filter individual HTTP interactions by date inside a pact.
- It does **not** exclude explicitly selected pacts just because they existed prior to the cutoff date.
- It does **not** generate PASS evidence for new WIP pacts.

### “Since” does not bound all contracts

Suppose an active selector selects consumer pact C-main published in August, while the WIP cutoff is 10/01:

~~~text
Explicit selector:
  mainBranch -> C-main (published 2026-08)

WIP selection:
  includeWipPactsSince -> 2026-10-01
~~~

Pact C-main is still selected **because of the explicit selector**. The cutoff applies only to **additional WIP entries**, never removing pacts in the explicit set. If a provider build suddenly “misses C-main,” the cause cannot simply be blamed on being older than `includeWipPactsSince`; inspect the selectors.

### The date is a selection cutoff, not an expiration date

A pact from October does not automatically “expire” in November. Once it has verifications and deployment data, it continues to hold valid historical value. `includeWipPactsSince` only helps determine **whether to evaluate it as a WIP candidate in a selection query**.

## 8. Which data does the cutoff date rely on?

A common misconception is thinking the Broker reads `git log` or branch names to compare dates. The Broker primarily holds pact/version/publication records and verification history published by pipelines.

If identical pact content was published long ago, and then a new consumer version re-publishes the **exact same content** after the cutoff, WIP eligibility can depend on Broker rules regarding **when pact content was first recorded/changed**. Therefore:

1. Never treat code commit dates as guaranteed to match Broker pact dates.
2. Never assume re-publishing an old pact with a new version always turns it into a “new” WIP.
3. Never assume a pact whose content changed after the cutoff stays an “old pact” merely because the branch was created long ago.
4. When investigating, check timelines/history and the actual pact content selected by the Broker.

A safe mental model: **the WIP cutoff is applied by the Broker against the contract history known to the Broker**, per your active version's rules; it is not applied directly to Git history.

### Example with content changes

~~~text
2026-08-15: Consumer branch publishes Pact X1 (without reservable).
2026-10-10: Consumer branch publishes Pact X2 (adds reservable).
2026-10-01: Provider sets includeWipPactsSince.
~~~

Pact X2 represents a new contract change after the cutoff. It is a candidate for the Broker to evaluate under WIP rules if other conditions hold, even though the branch existed since August. That is why “branch creation date” should not substitute for `includeWipPactsSince`.

Conversely, if X1 is merely **re-published with identical content** under a different version, WIP selection eligibility must be understood under the Broker's version/content model, rather than assuming every re-publish is a distinct new contract.

## 9. Enabling WIP in Pact JVM: illustrative configuration

In Pact JVM provider verification using Pact Broker as the source, configure these parts:

1. Provider pacticipant name.
2. Broker URL and authentication.
3. Explicit consumer version selectors.
4. Current provider version and provider branch.
5. Pending/WIP support and `includeWipPactsSince` cutoff.
6. Publishing verification results so the Broker holds evidence.

**Configuration intent** example:

~~~text
Provider: inventory-service
Provider version: P501
Provider branch: main

Consumer version selectors:
  - mainBranch
  - deployedOrReleased

Enable pending pacts: true
Include WIP pacts since: 2026-10-01
Publish verification results: true
~~~

This is **not** a directly loadable configuration file. It clarifies each option's responsibility before translating into the corresponding Pact JVM annotations or JVM properties.

### Common JVM options

In Pact JVM versions supporting WIP configuration via JVM properties, you may encounter keys such as:

~~~properties
pactbroker.enablePending=true
pactbroker.includeWipPactsSince=2026-10-01
pact.provider.version=P501
pact.provider.branch=main
pact.verifier.publishResults=true
~~~

**Illustrative syntax, dependent on Pact JVM version**: confirm exact library keys, pending/WIP configuration, and how JVM system properties are passed into the JVM executing tests. Some versions also expose attributes on `@PactBroker`; annotation usage and selector capabilities must be checked against your specific dependency version. Avoid mixing old/new examples and assuming an unread property means WIP is broken.

With Gradle, note that `-D` passed to the **Gradle daemon** does not automatically reach the test worker JVM unless the test task forwards system properties. With Maven Surefire/Failsafe, verify JUnit provider tests run in the configured phase and fork. This lesson only describes configuration and does not require running Gradle/Maven or inspecting a project.

### Structural annotation pattern

~~~java
@Provider("inventory-service")
@PactBroker(
    // URL, authentication, selectors, and WIP/pending options
    // per the Pact JVM JUnit5 version chosen by the project.
)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {
    // @BeforeEach setTarget(...)
    // @State(...) for each data precondition
    // @TestTemplate + PactVerificationInvocationContextProvider
    // context.verifyInteraction()
}
~~~

This is an **architectural skeleton**, not a Java class with complete imports or build-ready annotation syntax. Without identifying the Pact JVM version and exact selectors, do not paste an unverified detailed signature into production code.

## 10. Provider verification still must send real requests

Enabling WIP changes only **the set of Pacts fetched to verify**, not the nature of verification:

~~~java
@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyPactInteraction(PactVerificationContext context) {
    context.verifyInteraction();
}
~~~

A Java/Spring provider test may include:

~~~java
@LocalServerPort
int port;

@BeforeEach
void configureTarget(PactVerificationContext context) {
    context.setTarget(new HttpTestTarget("localhost", port));
}

@State("SKU-42 exists with five units")
void setupInventory() {
    inventoryFixture.replaceSku("SKU-42", 5);
}
~~~

The snippet shows only the JUnit5/Pact JVM/Spring parts of interest; `inventoryFixture` is project-written, and the test class needs `@Provider`, Pact Broker, Spring test context, imports, and dependencies configured. When the Broker adds a WIP pact, `PactVerificationInvocationContextProvider` creates invocations for interactions from the selected pacts accordingly.

If a new WIP pact asks for state `"SKU-42 can be reserved"` while the provider lacks a handler, verification may fail due to an **unprepared provider state** even before comparing JSON. This is a helpful signal for both teams to coordinate, not a bug in `includeWipPactsSince`.

## 11. Distinguishing three statuses: selected, failed execution, and blocking the build

A concrete case:

~~~text
Provider branch: main, version P501
Explicit pact:  order-service C-main
WIP pact:       order-service C-feature, adds field reservable

Result:
  C-main:     verification PASS
  C-feature:  verification FAIL (provider does not return reservable yet)
~~~

Ask **three separate questions**:

1. **Was it selected to run?** WIP brought C-feature into scope.
2. **Is it actually compatible?** FAIL means provider P501 **does not satisfy** interaction C-feature yet.
3. **Should the CI build fail immediately?** Depends on pending/WIP mechanics and pipeline policy; a mismatch on a new pact can be recorded without necessarily blocking a stable provider branch.

Never merge question 2 and question 3 into one conclusion. **A green build does not always mean all verified pacts PASSED.**

### What are pending pacts?

A new pact can be treated as **pending** within a provider branch's scope when it has not yet been successfully supported by the provider per relevant history. When pending behavior is enabled, a verification failure for a pending pact can be **recorded as an interaction failure** while **not forcing the provider build to fail in the same way as a supported pact**.

This lets consumers publish new expectations, lets providers get early feedback, and allows both teams to work independently rather than blocking a stable provider branch merely because a new demand is not implemented yet.

However:

- Pending **does not turn FAIL into PASS** in the Broker.
- Pending **does not permit deploying** a new consumer depending on behavior the provider has not implemented yet.
- Pending **does not mean long-standing mismatches never need fixing**.
- A pact that was once supported and then became incompatible has a different meaning than a new, unsupported pact; inspect history and provider branch policy.

### How do WIP and pending work together?

In supported Pact Broker/Pact JVM workflows, WIP selection is designed alongside pending handling to **add pacts not directly requested without disrupting provider CI cadence just because a consumer introduced new expectations**.

What to inspect in reports:

~~~text
Selected from explicit selectors:
  order-service C-main -> PASS

Selected as WIP:
  order-service C-feature -> FAIL, pending according to Broker context

Provider CI outcome:
  evaluate with pending semantics of configured tool/version
~~~

This is a **conceptual report**, not verbatim Pact JVM output. Always distinguish **verification outcome** from **test process exit/CI job status**; one speaks to compatibility, the other to whether the pipeline blocks the current build.

## 12. What happens once a WIP pact is supported by the provider?

Continuing the example:

~~~text
Day A:
  C-feature requires reservable
  Provider P501 lacks reservable
  Verification(C-feature, P501) = FAIL

Day B:
  Provider P502 adds reservable
  Verification(C-feature, P502) = PASS
~~~

Now the Broker has additional compatibility evidence for the verified provider version/branch. Depending on Broker WIP rules, that pact may no longer be considered WIP for the same context, or selection changes based on the updated history.

**Do not delete pacts from the Broker** just because they PASSED. Pact/version/verification records remain the basis for querying compatibility across released versions. Cleanup/retention serves a different purpose, not as the core mechanism to “mark WIP done.”

### WIP does not automatically deploy either side

Provider P502 passing C-feature does not mean P502 is deployed. Consumer C-feature may not be merged/released yet either. Both services need separate deployment pipelines with `can-i-deploy` and accurate deployment metadata before claiming the version pair operates safely.

## 13. WIP cutoff scope: example with multiple dates and branches

Suppose provider tests run on **2026-12-12**, configured with:

~~~text
includeWipPactsSince = 2026-10-01
~~~

The Broker has these illustrative contracts:

| ID | Consumer branch | Contract change date | Selected by explicit selector? | Meaning |
|---|---|---|---|---|
| A | `main` | 2026-08-10 | Yes | **Still runs** due to explicit selector |
| B | `feature/reservation` | 2026-11-03 | No | **Recent enough to evaluate as WIP** if other criteria hold |
| C | `feature/reporting` | 2026-07-20 | No | Likely **outside WIP cutoff**, if no newer contract change |
| D | `feature/returns` | 2026-10-15 | No | Potential WIP candidate if still needing provider branch support |
| E | `feature/legacy` | 2026-09-01, then pact content changed 2026-12-05 | No | Must evaluate the new content and Broker rules, not branch creation date |

What can be stated with certainty from the example:

1. The cutoff setting **does not exclude A from explicit selectors**.
2. B and D fall inside the time window for WIP evaluation, yet are **not automatically** WIP if other Broker conditions are unmet.
3. C illustrates why a cutoff is necessary.
4. E illustrates why **branch creation date** must be distinguished from **pact content change date**.

**Never use this table to substitute for the Broker's WIP algorithm.** Final selection results must come from real queries and verification history in your running Broker.

## 14. Which cutoff date should you pick for `includeWipPactsSince`?

Several strategies:

| Date cutoff strategy | Advantage | Risk |
|---|---|---|
| From the date the organization began using Pact Broker reliably | Easy to explain, aligns with adoption data | May pull in many old pacts later on |
| From the date WIP feature rollout began | Clear scope for a pilot | May miss new contracts published right before rollout |
| A sufficiently recent past date agreed by both teams | Reduces initial noise | Needs checking on long-lived feature branches |
| A date too far in the past | Discovers many old candidates | High verification cost and noise |
| Today's date on every run | Cuts down automatically added pacts | Risks **missing yesterday's new requirement**; not a recommended default |

A sound selection process:

1. Identify **in-development consumer branches** needing early feedback.
2. Identify when Broker pact/branch/version data became reliable.
3. Pick an **intentional fixed cutoff date** for the pilot phase, e.g., `2026-10-01`.
4. Observe the list of pacts **added by WIP** and resulting verification counts.
5. Adjust the cutoff if too broad/narrow, with rationale and impact review.
6. Keep selectors for deployed/main/key versions **independent of the cutoff**.

Not every provider needs the exact same date if onboarding history and needs differ. However, if each team picks arbitrary undocumented dates, it becomes hard to compare why one provider sees a WIP contract while another does not.

## 15. Do not blindly use a rolling “today” date to “optimize test counts”

Intent anti-pattern:

~~~text
Every CI run:
  includeWipPactsSince = today
~~~

If a consumer published a change yesterday, today it may fall outside WIP evaluation under the rolling cutoff. A pipeline staying green because **it skipped checking a contract needing feedback** sends the wrong signal.

If you want to reduce verification overhead:

- Identify the exact volume of pacts being added automatically.
- Optimize test fixtures and HTTP provider test execution speed.
- Separate quick-feedback jobs from release-safety jobs by policy.
- Maintain explicit selectors protecting production consumers.
- Review retention/history and cutoffs based on goals, never using “today” as a shortcut.

`includeWipPactsSince` is a scope-management tool, not a “hide mismatches I don't want to see yet” button.

## 16. How does WIP work alongside consumer version selectors?

A practical provider CI strategy typically combines:

~~~text
Required baseline:
  - consumer main branches
  - deployed/released consumer versions

Early feedback:
  - optional matching consumer branch
  - WIP pacts since a selected date
~~~

### `mainBranch` — protecting stable contracts

This selector targets each consumer's main branch metadata without forcing every repository to use the exact string `main`. If a consumer uses `trunk` or `master`, ensure the Broker knows its proper main branch.

### `deployedOrReleased` — protecting consumers in use

This is critical before a provider rollout: consumers running in production may be older versions, not the latest commit on main. Accurate deployment/release metadata is required.

### `matchingBranch` — coordinating across shared branch names

If both consumer and provider have `feature/reservation`, the matching-branch selector lets the provider actively pick up the pact on that branch. Once a consumer branch is selected this way, its pact need not be added again by WIP.

When two repositories use different branch names, `matchingBranch` cannot automatically tell the two efforts are related. WIP can help surface new pacts; if you specifically must check **a particular consumer branch**, use an appropriate explicit selector rather than hoping WIP happens to pick it.

## 17. Why does the provider branch matter when evaluating WIP?

Provider branch is not just for logs. It helps the Broker understand **the provider development context and pact support history**.

Example:

~~~text
Provider inventory-service:
  P501, branch main
  P502, branch feature/reservation

Consumer order-service:
  C201, branch feature/reservation
~~~

Provider P502 may have passed C201 on `feature/reservation`, while P501 on `main` does not support it yet. Never infer that a PASS from P502 proves P501 on main supports it. WIP/pending semantics and selection can consider history per corresponding provider branch.

Hence, provider CI must publish the **actual provider version and provider branch of the code under test**:

~~~properties
pact.provider.version=P501
pact.provider.branch=main
~~~

When running P502, do not keep P501's version/branch. Conversely, when the verifier picks a pact from a consumer feature branch, it must still publish the **provider's branch**, never copying the consumer's branch into provider metadata.

### Branch does not replace version

~~~text
Wrong:
  provider version = main

Correct in principle:
  provider version = immutable commit SHA / build artifact ID
  provider branch  = main
~~~

Using `main` as the version causes verification results from different commits to collide under one identifier, making compatibility calculations unreliable.

## 18. When a WIP pact fails: what to do first?

Suppose `C-feature` expects the response:

~~~json
{
  "sku": "SKU-42",
  "quantity": 5,
  "reservable": true
}
~~~

Provider P501 returns:

~~~json
{
  "sku": "SKU-42",
  "quantity": 5
}
~~~

The mismatch is the missing `reservable` field. Steps to take:

1. Check whether this pact was **explicitly selected or added by WIP**.
2. Identify consumer version/branch and provider version/branch.
3. Check if the prepared state is accurate; do not mistake a bad fixture for a breaking change.
4. Check matchers: does the pact genuinely require `reservable` or just use an example body without binding that field as expected?
5. Discuss with the consumer team what the field means, support feasibility, and rollout timing.
6. If the provider has not implemented it yet, treat FAIL as early feedback; never edit pact JSON manually to hide discrepancies.
7. If the consumer is about to deploy, a passing provider version and appropriate release gate are needed; pending build status is insufficient.

Never delete a feature pact just because it is red. WIP's primary value lies in **early failure feedback** before new expectations reach production.

## 19. Multi-consumer and multi-branch scenarios

Provider `inventory-service` serves three consumers:

- `order-service`: needs stock quantity and `reservable`.
- `mobile-api`: needs display label and display status.
- `shipping-service`: needs warehouse shipping info.

Broker holds these pacts:

| Consumer | Branch | Pact content | Illustrative selection status |
|---|---|---|---|
| order-service | main | quantity | Explicit main |
| order-service | feature/reservation | quantity + reservable | WIP candidate |
| mobile-api | main | displayLabel | Explicit main |
| mobile-api | feature/new-badge | displayLabel + badge | WIP candidate |
| shipping-service | main | warehouseCode | Explicit main |
| shipping-service | legacy-experiment | old schema | Likely outside cutoff |

With WIP enabled, provider CI may pull in more than one new pact across consumers. While valuable for early collaboration, this also affects:

- Executed interaction count and CI duration.
- Number of provider states to prepare.
- Potential test database contention if interactions run in parallel.
- Log analysis: which errors belong to critical baseline vs. WIP feedback?

Reports should display selection source (explicit/WIP), consumer branch/version, provider branch/version, and verification outcome. Never merely report “provider tests passed” without knowing which pacts ran.

## 20. Workflow to identify which pacts were actually selected

Before trusting WIP results, operators should be able to answer:

1. Which **commit and branch** is the provider build running from?
2. Which **consumer selectors** are configured?
3. What date is `includeWipPactsSince` set to?
4. Are pending/WIP supported by the tool/version and actually enabled?
5. How many pacts were selected **explicitly**?
6. How many pacts were **added by the Broker as WIP**?
7. Are the latest pacts from key branches included in that set?
8. Were any pacts **missed** due to too recent a cutoff, missing branch metadata, or publish history?
9. Did any pact fail and count as pending so the CI job stayed green?
10. Were results **published to the Broker** under the exact provider version?

From logs/tooling, you can present a conceptual report:

~~~text
Provider build:
  inventory-service P501, branch main

Selection:
  explicit: order-service C-main
  explicit: mobile-api M-main
  WIP: order-service C-feature
  WIP: mobile-api M-feature

Verification:
  C-main      PASS
  M-main      PASS
  C-feature   FAIL (pending)
  M-feature   PASS
~~~

This is an **illustrative report**, not a guaranteed Pact JVM output format. Even when logs omit selection sources, you can inspect Broker metadata and CI configuration to verify scope.

## 21. When WIP is not selected as expected

| Symptom | Possible cause | What to check |
|---|---|---|
| No WIP pacts at all | WIP not enabled, missing pending config, unsupported version, or genuinely no candidates | Check config, Broker, and actual pact set |
| New feature pact does not appear | Cutoff date too recent or WIP criteria unmet | Publish/content timeline and Broker criteria |
| Explicitly selected pact lacks WIP label | It is already an explicit selection | Check selection source; this can be right behavior |
| Pact on another branch not selected | Not eligible per WIP rules; selectors omit that branch | Do not assume WIP means “all branches” |
| WIP pulls in too many pacts | Cutoff too old, many active branches, or workflow lacks cleanup | Measure list and review scope |
| Provider CI turns red on feature pact | Pending semantics disabled/wrong version or pact non-pending | Inspect nature of each verification failure |
| CI green yet can-i-deploy still blocks | WIP/pending mismatch still incompatible; other verifications missing | Inspect actual compatibility matrix |
| New pact fails on state | Provider lacks `@State` handler or wrong fixture | Compare state names, params, and data setup |
| Deployed consumer not selected | Missing deployed/released selector or wrong deployment metadata | Fix baseline selection independently of WIP |
| Results attached to wrong provider branch | CI published branch mismatches checked-out code | Check provider version/branch |
| Pact appears despite being older than cutoff | Pact belongs to explicit selector, or newer content has relevant timestamp | Distinguish both selection sources |
| WIP does not reproduce locally | Local uses different config/credentials/branch than CI | Compare metadata and pact sources |

## 22. Misuses of WIP

### Mistake A — enabling WIP instead of testing production consumers

~~~text
Provider release CI:
  only WIP pacts
  no deployed/released selector
~~~

The pipeline can miss consumers running older versions. **WIP expands feedback; it must not narrow the safety baseline.**

### Mistake B — treating pending FAIL as PASS

~~~text
WIP feature pact: verification FAIL
CI job: green due to pending policy
Wrong conclusion: provider already supports feature
~~~

True conclusion: the provider **is not yet compatible with that pact** per verification results, even though CI may not block the stable provider branch. The consumer feature must wait for proper compatibility evidence before deploying.

### Mistake C — setting cutoff to today on every run

Contract changes published over the last few days may be missed. Use an intentional cutoff and evaluate its scope.

### Mistake D — altering version/branch metadata so WIP “finds itself”

Tagging a pact on `feature/reservation` with `consumer branch=main` may make the main selector pick it up and create an illusion that the workflow works. This destroys code provenance. Fix selectors or publish accurate metadata instead.

### Mistake E — using WIP instead of provider state isolation

Once a new pact is selected, the verifier still must prepare data with `@State` and an appropriate test database. Enabling WIP does not seed databases or fix transactions.

## 23. Using WIP in multi-branch CI/CD

One organizational pattern uses three pipeline groups:

| Pipeline | Primary purpose | Contract strategy |
|---|---|---|
| **Consumer PR CI** | Catch client request/response errors | Run consumer Pact tests, publish pact with source version/branch per policy |
| **Provider main CI** | Protect stable service and receive early feedback | Select baseline main/deployed; add WIP with cutoff; handle pending properly |
| **Release CI** | Decide if candidate version is compatible with target environment | `can-i-deploy` on real versions/environments, never inferred from green WIP job |

Diagram:

~~~mermaid
flowchart TD
    C["Consumer PR / branch CI"] --> P["Publish Pact with version + branch"]
    P --> B["Pact Broker"]
    M["Provider main CI"] --> Q["Explicit selectors + WIP since cutoff"]
    Q --> B
    B --> V["Provider verification: Spring Boot + Pact JVM"]
    V --> O{"Verification result"}
    O -->|PASS| R["Publish PASS with provider version/branch"]
    O -->|FAIL, pending| S["Publish FAIL; early feedback per policy"]
    O -->|FAIL, non-pending| T["Block provider build"]
    R --> B
    S --> B
    T --> B
    D["Release CI"] --> G["can-i-deploy for target environment"]
    G --> B
    G --> H{"Sufficient evidence?"}
    H -->|Yes| I["Deploy, then record deployment"]
    H -->|No| J["Halt rollout and resolve gaps"]
~~~

This is a **logical** flow. Exact published results and how tooling surfaces pending failures depend on version/config. In principle, preserve **mismatch results** in the Broker so the release gate is never misled.

### Never publish verifications from an uncommitted working tree

If a developer runs provider verification on uncommitted local code and publishes results under CI's provider version, the Broker holds evidence attached to the wrong artifact. WIP cannot fix this mistake. In local development, publish only with a clear build identity mechanism, or keep results local.

## 24. Relationship to open-source Pact Broker and PactFlow

WIP/pending are concepts tied to the **consumer-driven Pact Broker** workflow to help coordinate multiple teams. PactFlow offers workflows within the Pact ecosystem yet is a commercial platform with additional capabilities; do not assume every plan or mode uses the exact same CLI/JVM options as OSS Broker.

When using WIP:

- Verify the platform/version supports selection and pending as expected.
- Confirm CI users/tokens have permission to read pacts and publish results.
- Keep consumer/provider names and versions/branches accurate.
- Observe actual selection metadata.
- Distinguish Pact consumer-driven verification from **bi-directional contract testing**, where workflows combine consumer expectations with provider contracts/evidence differently.

`includeWipPactsSince` in this lesson scopes **WIP selection** for Pact provider verification; do not confuse it with OpenAPI history cutoffs or another stubbing system.

## 25. Relationship to Spring Cloud Contract

Spring Cloud Contract (SCC) has its own approach to defining contracts, generating provider tests, and building consumer stubs. WIP pacts described here are a **Pact Broker selection capability** for Pact contracts, and do not automatically apply to SCC contract DSLs.

If an organization uses both SCC and Pact:

1. Identify which workflow is the authoritative contract source at each boundary.
2. Do not lump an SCC DSL file into a WIP Pact set just because it is also a “contract.”
3. If integrating through PactFlow or other tools, confirm which formats and evidence are actually supported.
4. Continue testing real consumer clients, real provider implementations, and appropriate business error branches.
5. Never treat “WIP enabled” as proof that Spring Cloud Contract stubs are up to date.

The goal is preventing two contract systems from coexisting while release gates answer different questions without teams realizing it.

## 26. Practice: designing WIP scope for a provider

**Context:** On 2026-12-12, `inventory-service` runs provider version P501 on `main`. The Broker holds these contract versions:

| Pact | Consumer branch | Pact change date | Description |
|---|---|---|---|
| C100 | `main` | 2026-08-15 | `GET inventory` has `quantity` |
| C110 | `feature/reservation` | 2026-11-20 | Adds `reservable` |
| M200 | `main` | 2026-09-03 | `GET inventory` has `displayLabel` |
| M210 | `feature/badges` | 2026-12-01 | Adds `badge` |
| S300 | `legacy-pilot` | 2026-05-10 | Old experimental contract |

### Part A — selection analysis

1. Choose explicit selectors to protect `main` and deployed/released consumer versions.
2. Set `includeWipPactsSince=2026-10-01`. Which pacts **may** be WIP candidates? Which other conditions must the Broker verify?
3. Explain why C100 and M200 **do not disappear** merely because they predate the cutoff.
4. If `legacy-pilot` changes Pact content on 2026-12-05, what must be investigated before assuming it is excluded?
5. Why not pin the cutoff to the CI run date?

### Part B — provider verification

1. Write a provider-state handler preparing SKU-42 with quantity 5.
2. Use JUnit 5 `@TestTemplate`, Pact JVM `PactVerificationInvocationContextProvider`, and `context.verifyInteraction()`.
3. Suppose C110 expects `reservable=true` yet provider P501 does not return it. Which mismatch should be observed?
4. If C110 is pending and CI is green, may consumer C110 deploy? Explain using **verification result**, not merely build status.
5. Once P502 fixes `reservable`, which version/branch metadata must be published so the Broker sees the result?

### Part C — CI/CD

1. Design logs distinguishing explicit and WIP pact selection.
2. Propose how to verify provider CI does not silently run **0 interactions**.
3. Describe `can-i-deploy` before deployment and `record-deployment` after successful deployment.
4. When WIP pulls in many pacts from abandoned branches, propose how to reduce noise without sacrificing baseline production safety.
5. If a consumer branch was not published with accurate metadata, what is the fix at the **publishing source**?

### Classification solution hints

~~~text
Explicit:
  C100, M200 (if mainBranch selectors pick those versions)

Potential WIP additions:
  C110, M210 (newer than cutoff, if Broker determines them WIP)

Potentially excluded by cutoff:
  S300, if no qualifying pact content change since cutoff

Provider:
  P501, branch main

Note:
  Final decision is computed by Broker from selection/history,
  not solely from the illustrative date table.
~~~

## 27. Checklist before enabling `includeWipPactsSince` in CI

- [ ] Pact Broker/Pact JVM versions support the desired WIP/pending workflow.
- [ ] Consumers publish pacts with **immutable consumer version** and **accurate consumer branch**.
- [ ] Provider CI knows the exact **provider version/branch** of the running build.
- [ ] Explicit selectors protect primary consumers and deployed/released versions.
- [ ] WIP/pending enabled per the actual configuration of your tool/version.
- [ ] `includeWipPactsSince` is a valid ISO date and an **intentional cutoff**.
- [ ] Understood that the cutoff bounds WIP additions only and never removes explicit selections.
- [ ] Do not treat commit/branch dates as Broker pact dates without verification.
- [ ] Have visibility into which pacts were added as WIP and why they were selected.
- [ ] Do not assume every pact without PASS will remain selected as WIP forever.
- [ ] Provider tests actually run the Spring implementation and prepare required `@State` fixtures.
- [ ] WIP pact mismatches are distinguished from CI build status affected by pending.
- [ ] Never equate pending FAIL or green jobs with compatibility.
- [ ] Provider verification results are published under the exact provider version.
- [ ] `can-i-deploy` is used with actual environment/version before rollout.
- [ ] Deployments are recorded after successful rollout so the Broker understands running systems.
- [ ] Never use WIP to replace protecting production consumers or business/security testing.

## 28. Summary

**Work In Progress pacts** let the Pact Broker surface developing consumer contracts to the provider **beyond the explicit selection set**, helping teams get early feedback on API changes before coupling their release schedules.

**`includeWipPactsSince`** is the date cutoff bounding the **additional WIP candidate set**, avoiding pulling all old pact history into provider CI. It **does not** replace explicit selectors, does not identify deployed versions, and does not produce a verification PASS.

To use it safely in Java/Spring, combine **accurate consumer versions/branches, selectors protecting main/deployed consumers, WIP with a sensible cutoff, properly understood pending semantics, real provider verification, and results published by provider version**. Clearly separate **pact selected**, **whether the pact is compatible**, and **whether CI was blocked**. Only by keeping those three boundaries intact does WIP make contract testing collaboration effective without blurring the evidence required for deployment decisions.

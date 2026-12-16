# Reading the Pact Matrix and Integration Dependency Graph

When only one consumer calls one provider, reading Pact results is straightforward: the consumer publishes a contract, the provider verifies it, and both coordinate releases. Things get harder when **one provider serves multiple consumers**, each team deploys its own versions, and applications continuously evolve across different branches. A green provider verification on a new build **does not automatically answer** whether that build is safe for *all consumers running in production*. Conversely, a failed verification against an old Pact does not necessarily mean the current change cannot deploy, if that consumer version is no longer in use.

The **Pact Matrix** and **integration dependency graph** are two ways to read data managed by **Pact Broker** to answer these questions:

- **Matrix:** Which combination of **consumer version + provider version + contract content + verification result** has compatibility evidence?
- **Dependency graph:** Which service consumes contracts from which service, and who could be affected by changing a component?
- **Deployment decision:** For the **target environment and versions that currently or will coexist**, is verification evidence sufficient or missing?

This lesson belongs to the **Pact Broker** chapter of the **Java/Spring contract testing** practical module using Pact, Pact Broker, and Spring Cloud Contract. It focuses on reading data and making engineering decisions without reducing Pact Broker to a context-free "green/red" dashboard.

> **Key takeaway upfront:** A **PASS** mark is meaningful only for the **verified version/contract pair**. An **UNKNOWN/MISSING** state is not PASS, and a **FAIL** result on a Pact no longer relevant to the target environment may not block the deployment decision under consideration.

## 1. Why Do We Need the Pact Matrix?

Suppose there are three applications:

- `checkout-web` calls `order-service` to read and create orders.
- `mobile-app` also calls `order-service`, using different endpoints/fields.
- `order-service` has builds `3.2.0`, `3.3.0`, and `3.4.0`.

The provider team checks `order-service 3.3.0` against `mobile-app`'s contract and gets **PASS**. Can we conclude we can upgrade all of production to `3.3.0`?

**Not yet.** If `checkout-web` runs a version depending on a `totalAmount` field that `3.3.0` removed, mobile's verification alone will not catch that issue.

Similarly, if `3.4.0` has not yet been verified against checkout's Pact, the API "looking similar" to `3.2.0` is not enough to consider it compatible.

The Pact Matrix collects **verified pairs** and highlights **pairs lacking results**. Combined with deployment/environment data, teams answer accurately: *which version is slated for deployment, where, and with whom must it be compatible?*

## 2. Foundational Concepts Before Reading the Matrix

| Concept | Example | Meaning |
|---|---|---|
| **Pacticipant** | `checkout-web`, `order-service` | Application/system unit identified in the Broker |
| **Consumer** | `checkout-web` | Party defining the interactions it needs from a provider |
| **Provider** | `order-service` | Party implementing interactions per contract |
| **Consumer version** | `checkout-web 1.7.0` | Traceable version of consumer code/build |
| **Provider version** | `order-service 3.3.0` | Version of provider code/build under test |
| **Pact** | Contract checkout → order | Set of interactions published by a consumer |
| **Pact content** | JSON interactions and matching rules | Contract content; can be identical across multiple consumer versions |
| **Verification** | `order-service 3.3.0` checks a specific Pact | Evidence the provider tested that contract |
| **Branch** | `main`, `feature/new-order` | Development branch attached to code versions |
| **Environment** | `staging`, `production` | Where versions are deployed/operated |
| **Matrix** | Version pairs and outcomes | Compatibility data grounded in contract verification |
| **`can-i-deploy`** | Queries a version pre-deploy | Decision based on evidence for target environment/versions |

A `pacticipant` name is usually a **stable identifier** for an application; it need not match a hostname, Kubernetes Service name, or Maven artifact ID. One pacticipant can act as a provider for one system while acting as a consumer of downstream services.

**Do not confuse "Pact version" with "consumer application version."** A consumer publishes Pact content attached to its application version. The Broker can also identify contract content by content identity, since multiple consumer versions can publish the exact same unchanged contract.

## 3. Data Model: The Matrix Is Not Just a Two-Column Table

Imagine each compatibility record attached to:

```text
consumer:        checkout-web
consumerVersion: 1.7.0
provider:        order-service
providerVersion: 3.2.0
pactContent:     contract content C-A
verification:    SUCCESS
verifiedAt:      timestamp of provider verification run
```

Actual Pact Broker data has specific relationships and metadata per Broker/API version; the structure above is a **conceptual model**, not the exact JSON response of the Matrix API.

Distinguish **three moments in time**:

1. **Consumer publishes Pact:** contract is sent to the Broker with consumer version; **does not yet mean provider tested it**.
2. **Provider publishes verification:** a specific provider version attempted to verify Pact content, returning pass/fail.
3. **Application is deployed or released:** deployment tooling records the active version in the corresponding environment.

A published Pact is merely a *contract expectation*. A published verification is *evidence about a provider build*. A deployment record is *context for selecting which versions must be compatible*.

## 4. Direction of the Dependency Graph: consumer → provider

When `checkout-web` uses `order-service`'s API, we denote:

```text
checkout-web --> order-service
```

The arrow reads **"checkout-web depends on order-service,"** not "checkout-web deploys order-service" or "order-service depends on checkout-web."

Example graph:

```mermaid
flowchart LR
    C["checkout-web<br/>consumer"]
    M["mobile-app<br/>consumer"]
    O["order-service<br/>provider and consumer"]
    P["payment-service<br/>provider"]
    N["notification-service<br/>message consumer"]
    C -->|HTTP Pact| O
    M -->|HTTP Pact| O
    O -->|HTTP Pact| P
    N -->|Message Pact| P
```

These edges answer:

- `order-service` changes API → check direct consumers `checkout-web` and `mobile-app`.
- `payment-service` changes HTTP API serving order → check `order-service` in its consumer role.
- `payment-service` changes event format → check `notification-service` in its message consumer role.
- `checkout-web` has no direct Pact edge to `payment-service` in this example; you cannot automatically infer compatibility on the checkout → order edge from a verification on the order → payment edge.

**The graph tells "who depends on whom"; the Matrix tells "which versions on each edge are proven compatible."** Both layers of information must be read together.

## 5. An Illustrative Matrix: Six Version Pairs

Consider **two active consumer versions** and **three provider versions**:

- `checkout-web 1.7.0` publishes Pact content `C-A`.
- `mobile-app 2.5.0` publishes Pact content `C-B`.
- `order-service` has three builds `3.2.0`, `3.3.0`, `3.4.0`.

Hypothetical results matrix:

| Consumer version / Pact | order 3.2.0 | order 3.3.0 | order 3.4.0 |
|---|---|---|---|
| checkout-web 1.7.0 / C-A | **PASS** | **FAIL** | **MISSING** |
| mobile-app 2.5.0 / C-B | **PASS** | **PASS** | **PASS** |

All data above is a **simulated scenario for learning how to read**, not results from a real Broker.

Legend:

- **PASS:** Appropriate successful verification exists for the Pact content and provider version under evaluation.
- **FAIL:** Failed verification exists related to that combination.
- **MISSING/UNKNOWN:** Not enough verification evidence yet to conclude compatibility for that combination.
- A real Matrix UI/API may use different status names and presentations; read query details and filters instead of relying on colors alone.

### Reading by Row: Which Providers Does One Consumer Need?

Row `checkout-web 1.7.0`:

- `order-service 3.2.0` has been proven compatible.
- `order-service 3.3.0` has an incompatible result.
- `order-service 3.4.0` lacks evidence.

This is the compatibility history **of this consumer version** against evaluated provider versions.

### Reading by Column: Which Consumers Can One Provider Serve?

Column `order-service 3.3.0`:

- PASS with `mobile-app 2.5.0`.
- FAIL with `checkout-web 1.7.0`.

Therefore, **if both consumers are active and need support**, do not conclude `order-service 3.3.0` is ready to deploy based solely on mobile's green result.

### Reading Blank Cells

`order-service 3.4.0` passes with mobile yet remains **MISSING** with checkout. Missing data is **not** negative data; however, when deciding deployment based on contracts, it also **cannot be treated as PASS**.

Run the corresponding provider verification, ensure the right Pact/consumer version is selected, and publish the result under provider version `3.4.0`.

## 6. From Matrix to Deployment Decision: Environment Context Is Required

Suppose production currently holds:

| Pacticipant | Deployed version | Role |
|---|---|---|
| checkout-web | `1.7.0` | Consumer of order |
| mobile-app | `2.5.0` | Consumer of order |
| order-service | `3.2.0` | Provider |

Now the order team considers replacing `order-service 3.2.0` with `3.3.0`.

The Matrix already shows `3.3.0` **FAILS** against checkout `1.7.0`. If that checkout version still runs in production and continues calling the changed API, there is an incompatible direct dependency. **Do not deploy that provider build under a policy requiring all relevant contracts to verify cleanly**, unless another fully verified versioning/rollout plan exists.

To deploy `3.4.0`, the situation differs: mobile has PASS while checkout **lacks results**. The right action is **adding the verification**, not guessing that `3.4.0` fixed `3.3.0`'s bug.

You can only conclude about a version **when knowing the exact set of consumer/provider versions that must coexist in the target environment**. That is why `can-i-deploy` queries usually need environment information.

## 7. The Matrix Is Contract Evidence, Not a Complete Runtime Diagram

The Pact Matrix focuses on relationships **published and verified through Pact**. It does not automatically discover every runtime dependency in the system.

For example:

- One service calling another service's database directly without a Pact.
- A consumer reading Kafka events without a message Pact yet.
- A system accessing Redis, SMTP, or external storage.
- A gateway adding path prefixes, JWT validation, or rate limiting.
- An older client version running outside the Broker's deployment tracking.

Such relationships may **be absent from the Pact graph** while still existing in reality.

Therefore, interpret the Pact graph as the **graph of managed contract relationships**, not an exhaustive inventory of all network calls, IAM relationships, and infrastructure dependencies.

If an application depends on an external system without a Pact, "no edge shown" does not mean "no risk."

## 8. Code Versions and Pact Content Can Change Independently

Suppose `checkout-web` has:

```text
checkout 1.7.0 -> Pact content C-A
checkout 1.7.1 -> Pact content C-A (unchanged)
checkout 1.8.0 -> Pact content C-C (adds new field)
```

Version `1.7.1` differs from `1.7.0` in application code yet **does not change the contract**. The Broker can use Pact content identity relationships to interpret/correlate verifications of identical contracts according to the capabilities and model of your Broker version.

However:

- Do not assume **every new build** implicitly uses the old contract without publishing its corresponding Pact.
- Do not use verification results of **content C-A** to prove **C-C** is compatible when actual content changed.
- Do not infer from version name `1.8.0` that the contract is definitely breaking. What matters is **how actual interactions/matching rules changed**.
- Do not treat bumping a patch/minor/major SemVer number as evidence replacing provider verification.

**Pact content** and **app version** must be viewed together: content tells which expectations were checked, while version tells which builds will live together.

## 9. One Provider Version May Have Verified Multiple Contracts

`order-service 3.4.0` does not have a single "global Pact result." It can be checked against multiple Pacts from consumers:

```text
order-service 3.4.0
  ├─ Pact checkout-web C-A    -> MISSING
  ├─ Pact mobile-app C-B      -> PASS
  ├─ Pact admin-dashboard C-D -> PASS
  └─ Pact partner-api C-E     -> FAIL
```

Therefore:

- **"Provider verification pass"** in a job log may refer only to **the Pacts that job selected**.
- If the provider pipeline's selector fetches only `mobile-app`'s Pact, a green result does not verify checkout.
- If a consumer has been retired, its Pact may not need to block a release in a certain environment, yet retirement/version/deployment records must be updated accurately rather than simply ignoring red results.
- A provider has multiple interactions in each Pact; reports should show **which interactions actually ran**, not just one aggregated cell in a table.

**Summary results are trustworthy only when understanding query scope, Pact source, and selected version sets.**

## 10. "Latest" Does Not Mean "Running in Production"

This is one of the most dangerous mistakes when reading the Broker.

Suppose:

```text
checkout-web:
  v1.7.0  deployed production
  v1.8.0  latest on main
  v1.9.0-dev in development on feature branch
```

`v1.8.0` is the latest version on `main` yet **not necessarily deployed**. `v1.9.0-dev` may be newer chronologically yet is only an experimental branch. `v1.7.0` is the version that must be considered when deciding which provider build is compatible with checkout running in production.

Likewise, the following are **not identical**:

- Latest published Pact.
- Latest consumer version on a branch.
- Latest verified provider build.
- Latest provider version deployed in production.
- Latest verification run.
- Version currently considered for release.

Always **choose the right version selector and environment** for the question. Looking at "latest Pact" and drawing conclusions about production is a data-selection mistake, not a bug in Pact matching rules.

## 11. Branch, Environment, and Deployment Data Serve Different Roles

| Metadata | Example | Answers the question |
|---|---|---|
| **Branch** | `main` | Which development stream did the code/Pact come from? |
| **Consumer version** | `checkout 1.7.0` | Which build generated/published the Pact? |
| **Provider version** | `order 3.3.0` | Which build verified the Pact? |
| **Environment** | `production` | Which set of versions is active or needs compatibility here? |
| **Deployment record** | `checkout 1.7.0` deployed to production | Who is running in that environment? |
| **Verification result** | PASS/FAIL | What was the verification outcome for Pact content with the provider build? |

Branch **cannot replace environment**. A service deploys to production from `main`, yet multiple different versions from `main` may still be operating.

Tags or release names can be used per workflow and Broker version, yet modern workflows should distinguish **record-deployment**, **record-release**, and branch/version metadata as supported by tooling. Do not infer that attaching a `production` tag always equals declaring a version deployed in the production environment.

## 12. Asking the Right Question With `can-i-deploy`

`can-i-deploy` is Pact Broker's evidence-query tool to support deployment decisions for an application version. It does not just ask "is there any PASS verification?" — it evaluates **relevant applications/versions in the target environment** as configured and updated in the Broker.

**Illustrative** command-line example (actual syntax must match your project's Pact Broker CLI version):

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version 3.3.0 \
  --to-environment production
```

Meaning:

- `--pacticipant order-service`: the version of the application you want to deploy.
- `--version 3.3.0`: the exact provider build under consideration.
- `--to-environment production`: checks against the context of versions managed in production.

Before running, CI must configure the **Broker base URL and credentials** via appropriate secrets/configs, never hardcoding tokens in code or committed commands.

### Three Types of Outcomes to Distinguish

**Can deploy:** The Broker has required compatibility evidence for the evaluated version set/relationships. This **does not guarantee** all security/performance/operational tests pass.

**Cannot deploy due to verification failure:** At least one critical relationship failed compatibility requirements based on recorded data. Check which edge/consumer/version failed.

**Inconclusive due to missing verification:** The Broker lacks sufficient evidence for required pairs. Run or publish provider verification for the right pairs instead of guessing PASS.

Different tools/versions may display different messages/exit codes. When reading results, analyze the **cause of each relationship** instead of lumping failures and missing results together.

## 13. The Matrix Does Not Run Tests When You Open the Page or Call can-i-deploy

A common misconception:

> "If I call can-i-deploy, the Broker will rerun consumer tests and provider tests."

No. The Broker primarily **stores and queries published evidence**. `can-i-deploy` returns results based on Pact, version, verification, and environment data the Broker already holds.

If a new Pact is published yet the provider has not run verification, the Matrix will not invent a PASS. Provider CI must:

1. Fetch relevant Pacts.
2. Boot the right provider build and test target.
3. Prepare `@State` for each interaction.
4. Send HTTP requests to the real provider or verify the message producer via the appropriate mechanism.
5. Publish verification results with the **exact provider version**.
6. Let the Broker update the data `can-i-deploy` reads.

Webhooks can **trigger pipelines** when new Pacts or provider builds arrive, but webhooks do not replace actually running tests and publishing evidence.

## 14. Pending Status: Do Not Read "Green Build" as "Contract Compatible"

Some Pact Broker workflows support **pending pacts**. This lets provider teams ingest new consumer Pacts without necessarily turning provider builds red right away when **a consumer adds new expectations the provider does not yet support**.

However, read it accurately:

- A **failed** verification is still a compatibility failure for the checked Pact/provider version.
- When marked **pending** under supported mechanisms, that failure may **not fail the provider build**.
- **Pending does not convert a failed result into PASS.**
- `can-i-deploy` still requires valid compatibility evidence before allowing a version combination to deploy together.

Example:

```text
checkout-web 1.8.0 publishes a new Pact C-C
order-service 3.3.0 verifies C-C -> FAIL
verification is pending for provider workflow -> provider CI may remain green
matrix compatibility for this pair -> not proven compatible
```

Reading only a "CI green" badge while ignoring pending status and detailed verification results can mislead deployment teams.

### WIP Pacts Are Not Pending Pacts

**WIP pacts (work in progress)** is a mechanism to additionally select new eligible Pacts so providers detect consumer expectations early, depending on version selector/branch settings. **Pending** is a mechanism governing how a verification failure impacts build status. They support collaboration, yet they are not the same condition.

Do not use WIP/Pending to **evade** contract verification. The goal is seeing new requirements early while still protecting versions needing compatibility.

## 15. Reading a Multi-Tier Dependency Graph

Consider:

```mermaid
flowchart LR
    WEB["checkout-web"]
    ORD["order-service"]
    PAY["payment-service"]
    LED["ledger-service"]
    NOT["notification-service"]
    WEB -->|HTTP| ORD
    ORD -->|HTTP| PAY
    PAY -->|HTTP| LED
    NOT -->|Message| PAY
```

Edges `WEB → ORD` and `ORD → PAY` show an indirect dependency path from checkout to payment.

When `payment-service` releases a new version:

1. Directly check Pacts on edge `order-service → payment-service`.
2. If payment changes events notification uses, directly check Pact `notification-service → payment-service`.
3. If order-service must change code to adapt to payment, re-check contract `checkout-web → order-service` **with the new order-service version**.
4. Check deployment of involved components by specific sequence and environment.

**Do not infer:** If `ORD → PAY` PASSES and `WEB → ORD` PASSES on **inconsistent version pairs**, then the entire chain is safe. Ensure the **exact versions deployed together** and every required edge have matching evidence.

### The Dependency Graph Is an Impact-Analysis Tool

A change in a provider can ripple to direct consumers and, as those consumers adapt their code, to upstream consumers. Yet the Pact Matrix proves only **verified contract edges**, not multi-service business transactions automatically.

## 16. Why Can't PASS Results Be Multiplied Across Edges?

Suppose:

```text
checkout v1.7.0 -> order v3.2.0       PASS
order v3.3.0    -> payment v5.1.0    PASS
```

Those two results do **not** prove:

```text
checkout v1.7.0 -> order v3.3.0       PASS
```

Because `order v3.3.0` could change its HTTP response to checkout while still calling payment properly per contract.

This is the "PASS is transitive" fallacy. **Contract verification has no automatic transitivity** across different edges or provider versions.

When evaluating the whole chain, construct a table:

| Edge | Version pair needing to run together | Evidence |
|---|---|---|
| checkout → order | checkout 1.7.0 + order 3.3.0 | FAIL |
| order → payment | order 3.3.0 + payment 5.1.0 | PASS |
| notification → payment | notification 2.0.0 + payment 5.1.0 | PASS |

The system still carries risk on edge checkout → order. Two other PASS results cannot compensate for it.

## 17. How to Read an Integration-Breaking Change

Suppose provider `order-service 3.3.0` changes:

```json
{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 125000
}
```

to:

```json
{
  "id": "ORD-42",
  "status": "PAID",
  "amount": 125000
}
```

`mobile-app` may not use `totalAmount` and still PASS. `checkout-web 1.7.0` needs that field to render invoices and FAILS.

Read in order:

1. **Identify edge:** checkout-web → order-service.
2. **Identify versions:** consumer 1.7.0 and provider 3.3.0.
3. **Inspect Pact content:** does `totalAmount` appear in expectations/matchers?
4. **Inspect verification outcome:** mismatch due to missing field or wrong type/status?
5. **Check deployment state:** is checkout 1.7.0 running in the target environment?
6. **Decide remediation:** provider keeps backward compatibility, or consumer migrates to a version handling the new format and verifies required pairs before removing the old field.

Never edit checkout 1.7.0's Pact to drop `totalAmount` if **the consumer 1.7.0 binary actually uses that field**. A published version's Pact reflects that version's needs.

## 18. Backward-Compatible Development Workflow Based on the Matrix

One way to evolve a provider when changing an API:

**Phase A — Expand:** Provider supports both old and new fields/behavior concurrently; verifies against running consumer versions.

**Phase B — Consumer migration:** New consumer version switches to the new interface, publishes new Pact, and provider verifies the new Pact content.

**Phase C — Deploy consumer:** Record newly deployed versions once actually rolled out. Do not just mark "merged to main."

**Phase D — Contract:** Only when consumers needing the old field have left relevant environments should dropping old support and re-verifying active pairs be considered.

Matrix data and deployment tracking help answer **"who still depends on the old contract?"**. It does not invent deprecation policy itself; teams must decide rollout schedules and rollback capabilities.

### Scenario Table

| Milestone | checkout 1.7.0 needs totalAmount | checkout 1.8.0 uses amount | order provider | Conclusion |
|---|---|---|---|---|
| Initial | Production | Not deployed | 3.2.0 supports old | Can be compatible |
| Expand | Production | Not deployed | 3.3.1 supports both | Opportunity to verify both |
| Migrate | Gradually replacing | Partial production | 3.3.1 supports both | Cannot drop old field while old consumers remain |
| Contract | Gone from target env | Production | 3.4.0 drops old field | Decide only once right-version evidence is complete |

For mobile apps or desktop apps distributed outside enterprise control, "new version released" does not mean all users upgraded. Pact deployment tracking is only accurate if it represents the **set of client versions actually requiring support**.

## 19. How a Matrix Gets Populated With Evidence From CI

### Consumer Pipeline

```text
checkout-web commit/build 1.8.0
        |
        v
JUnit 5 Pact consumer tests
        |
        v
Pact file(s) generated
        |
        v
Publish Pact with consumer version 1.8.0 and appropriate branch
        |
        v
Pact Broker records Pact content of checkout 1.8.0
```

Consumer Pact tests must invoke the real HTTP client against Pact MockServer (or real message handler for message Pacts), rather than mocking out the entire client/handler.

This is only **publishing consumer dependencies**. The Matrix cannot conclude a new provider version is compatible without matching verification.

### Provider Pipeline

```text
order-service commit/build 3.4.0
        |
        v
Provider verifier fetches Pacts via selectors/Broker
        |
        v
@State prepares data
        |
        v
Pact provider verification calls real application
        |
        v
PASS/FAIL per matching rules
        |
        v
Publish verification with provider version 3.4.0
        |
        v
Matrix updates evidence for verified Pacts
```

For HTTP, the verifier can use `HttpTestTarget`/`HttpsTestTarget` or `MockMvcTestTarget` depending on test boundary. For messaging, it can invoke production message-producing functions via message provider verification. **The target scope must match the evidence the pipeline claims.**

## 20. Example Verification Result Config in Pact JVM

Java/Spring projects using Pact JVM typically configure details such as:

```text
Pact Broker URL                 -> Broker address
Broker token                    -> pipeline secret
Provider pacticipant            -> order-service
Provider application version    -> 3.4.0
Publish verification results    -> enabled in provider CI
Pact selectors                  -> which consumer Pacts to verify
Provider branch                 -> main or actual branch
```

Common Pact JVM properties (check against your plugin version):

```properties
pact.provider.version=3.4.0
pact.verifier.publishResults=true
```

These two lines illustrate how version/result-publishing info can be passed to Pact JVM. In real environments, use traceable build/commit versions and CI secrets. Never equate a manual `3.4.0` typed by a test author with the actual build just run.

**Dangerous bug:** Provider tests run against new code yet publish verification under old version `3.2.0`. The Broker stores results on a version pair **not matching the build**. Reading the Matrix then yields wrong decisions even though test logic ran normally.

## 21. Selecting Pacts in Provider Pipeline: Selectors Matter

A provider build may need to verify:

- Pacts of consumers currently **deployed/released** in environments needing protection.
- Pacts from consumer branch `main` to catch upcoming changes.
- Eligible WIP/new Pacts selected per supported mechanism for early collaboration.
- Pacts of a specific consumer version during coordinated releases.

If selectors are too narrow, provider pipelines can report PASS merely because they **did not receive** critical Pacts. If selectors are too broad without understanding pending/branches, pipelines can get blocked by experiments unrelated to the target environment.

Therefore verify:

1. Which consumer Pact versions are selectors choosing?
2. Which Pacts were actually downloaded?
3. How many interactions did the verifier execute?
4. Which Pact contents do pass/fail results belong to?
5. Are there pending/WIP statuses?
6. Were results published with the exact provider version and branch?

**A runnable pipeline does not mean the Matrix is complete for the environment you plan to deploy to.**

## 22. Recording Deployment After Successful Release

Suppose `order-service 3.4.0` was verified and deployed to `production`. The pipeline can record deployment via Pact Broker CLI:

```bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version 3.4.0 \
  --environment production
```

This is a flow sample command, not a running command. Broker URL/token configuration and argument syntax may vary by CLI version.

**Order matters:**

1. Build and test a specific version.
2. Call `can-i-deploy` for the version into the target environment.
3. Perform deployment using real release tooling.
4. **Only after deployment succeeds**, record the deployed version.

Calling `record-deployment` before release truly succeeds can mislead the Broker about operating versions and cause incorrect answers on subsequent `can-i-deploy` queries.

For systems distributed as libraries, desktop/mobile apps, or **release** artifacts not equivalent to server deployments, consider appropriate release/supported-version recording mechanisms rather than marking a mobile binary deployed like a single production server.

## 23. Viewing the Matrix From Two Decision Directions

**Provider wants to deploy:** Ask whether the provider candidate is compatible with **consumer versions active in the target environment**?

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version 3.4.0 \
  --to-environment production
```

**Consumer wants to deploy:** Ask whether the consumer candidate is compatible with **provider versions in the target environment**?

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-web \
  --version 1.8.0 \
  --to-environment production
```

In both directions, tooling relies on matching verifications of relevant contracts, yet **the selected version sets differ**.

If `checkout-web 1.8.0` requires a new endpoint while `order-service 3.2.0` in production lacks it, the consumer candidate must wait for provider support first, or release following a verified backward-compatible sequence.

Thus "provider build passes" and "consumer build passes" still **do not replace** querying deployability for a specific environment.

## 24. Interpreting Mismatches Caused by Overly Strict or Overly Loose Matchers

A FAIL Matrix cell is a verification outcome, yet the **cause** could be:

- Provider genuinely broke the contract.
- Consumer accidentally locked a sample value where a type/regex matcher should have been used.
- Provider state failed to create matching `given` data.
- Provider target pointed to the wrong service/port/path.
- Tests used a different Pact/serializer version than assumed.
- An environment error failed verification before comparing the actual response.

For example, consumer Pact expects sample response:

```json
{
  "orderId": "ORD-42",
  "totalAmount": 125000
}
```

If `orderId` validly varies, default exact matching may be too strict. Using regex `^ORD-[0-9]+$` can fit **if the consumer does not depend on one exact ID**. Yet if response `orderId` must match the request ID, loosening to a broad regex can mask bugs.

**The Matrix tells the status of evidence; verification logs and Pact content explain the cause.** Never alter matchers just to turn a red cell green without checking actual consumer dependencies.

## 25. Impact Analysis Before Changing a Provider

A graph risk-analysis checklist:

1. **Identify the changing node:** `order-service`.
2. **List incoming edges:** consumers using order-service.
3. **Identify contract type per edge:** HTTP request/response, asynchronous message, etc.
4. **Read consumer versions needing support** in `production`, `staging`, or corresponding release sets.
5. **Find Matrix entries** of the provider candidate against each active Pact.
6. **Classify PASS/FAIL/MISSING** per edge.
7. **Investigate failures** without conflating missing with fail or pass.
8. **Check outgoing dependencies** from the provider if new code calls other services.
9. **Plan rollout and rollback order** if coordinating multiple versions.
10. **Confirm Broker data updates** after verification and after deployment.

Do not look only at edge counts. One single consumer with a mandatory requirement can block a release; multiple consumers with identical Pacts may also need different versions/environments.

### Risk Graphs Can Carry Status Annotations

```mermaid
flowchart LR
    W["checkout 1.7.0"]
    M["mobile 2.5.0"]
    A["admin 1.1.0"]
    O["order 3.3.0 (candidate)"]
    W -->|"FAIL"| O
    M -->|"PASS"| O
    A -->|"MISSING"| O
```

The graph above depicts hypothetical data scoped to candidate `3.3.0`. Do not label "order-service is red" permanently, as another provider version or consumer version set may yield different results.

## 26. How Missing Environment Data Causes Misinterpretation

Suppose checkout upgraded to `1.8.0` yet the pipeline forgot to call `record-deployment`. The Broker still sees `checkout 1.7.0` as the production version.

When order `3.4.0` plans to deploy:

- `can-i-deploy` may check against the **old consumer** because deployment info is stale.
- Results can **block an actually valid release** or check the wrong combination.
- Conversely, recording deployment **early** before the application actually switches can **miss old consumers still running**.

Therefore, **Matrix accuracy depends on the process feeding data into the Broker**, not solely on test code.

With rolling deployments, blue/green, or canary, **multiple versions may serve concurrently** during transition windows. Environment recording and compatibility policies must reflect that reality instead of assuming every service has only one version in production at all times.

## 27. Pact Matrix Does Not Replace Monitoring and Operational Testing

A deploy permitted by `can-i-deploy` means matching contract evidence exists per Broker data and query scope. It **does not automatically prove**:

- Every production request succeeds.
- APIs meet latency, throughput, and availability SLOs.
- Database migrations are compatible with concurrently running versions.
- JWT scopes, mTLS, CORS, gateway routing, or infrastructure permissions are right.
- Kafka events publish to the right topic, key, headers, and get consumed.
- Retries/idempotency, transactions, and outbox work properly.
- Zero third-party or environmental failures occur.
- All unmanaged external clients upgraded.

Pact must sit inside a **multi-layered testing strategy**. The Matrix reduces *breaking contract change* risk; it does not produce an all-encompassing "production safety certificate."

In Java/Spring, provider verification using `MockMvcTestTarget` may test only the MVC layer. If a team mocks repositories/services, a green Matrix entry only protects what the test actually executed; add supplemental tests at appropriate layers.

## 28. Distinguishing the Pact Graph From APM or Service Mesh Dependency Graphs

| Graph | Data source | Answers | Limitations |
|---|---|---|---|
| **Pact dependency graph** | Pacticipants and published contracts | Who are consumer/provider with contracts? | Does not necessarily include all runtime links |
| **Pact Matrix** | Pact versions + verification results | Which version/contract pairs were verified? | Does not run tests or make business policy decisions |
| **APM tracing graph** | Runtime request traces/telemetry | Which services actually call each other in observations? | Does not necessarily know contracts/matching rules |
| **Service mesh graph** | Traffic flowing through mesh | Network dependencies/traffic across workloads | Does not know JSON schemas / consumer expectations |
| **Dependency inventory/CMDB** | System configuration and governance | Components, owners, operational links | May lack per-version compatibility results |

To build a full integration map, you can **cross-check** the Pact graph against APM, OpenTelemetry, or internal inventories to spot runtime edges lacking Pact coverage. Never assume an APM trace means the Pact Matrix already holds a contract for that edge.

## 29. Investigation Process When can-i-deploy Returns Unexpected Results

### Case A: Missing Verification

```text
Candidate: order-service 3.4.0 -> production
Required pair: checkout-web 1.7.0 / Pact C-A
Matrix: no matching successful verification found
```

Check:

1. Did the provider pipeline download Pact `C-A`?
2. Did selectors cover the checkout version needing protection?
3. Does `@Provider` name match the Pact?
4. How many interactions did verification actually run?
5. Was the provider result published to the Broker?
6. Is `pact.provider.version` actually `3.4.0`?
7. Were there credential, Broker connectivity, or publish errors glossed over in logs?

**Do not rerun consumer tests assuming missing verification is solved** if the provider still has not verified the Pact.

### Case B: Verification Failed

Check:

- Which field/path/status/header/matcher caused the Pact mismatch?
- Was the `given` provider state set up via `@State`?
- Did the test target hit the exact provider build?
- Is the failure genuine incompatibility or fixture/test setup?
- Is the failing consumer version active in the target environment?
- Is there a backward-compatible change the provider can make?

Do not alter a running consumer version's Pact content to suit the provider just to "clean up" the Matrix.

### Case C: CI Green Yet can-i-deploy Blocks

Possible reasons:

- A verification failure was marked pending.
- The pipeline verified only a subset of Pacts.
- Results were never published.
- Published under wrong provider version.
- Missing deployment/environment metadata.
- New consumer published a contract the provider has not yet proven it satisfies.

Read the Matrix **by exact pair and environment**, not by comparing an aggregate CI badge against a Broker response line.

## 30. Reading an Integration Graph With Both HTTP and Messaging

A fuller graph:

```mermaid
flowchart TD
    WEB["checkout-web 1.7.0"]
    MOB["mobile-app 2.5.0"]
    ORD["order-service 3.2.0"]
    PAY["payment-service 5.1.0"]
    NOT["notification-service 2.0.0"]
    WEB -->|"HTTP: GET /orders"| ORD
    MOB -->|"HTTP: GET /orders"| ORD
    ORD -->|"HTTP: POST /payments"| PAY
    NOT -->|"Message: PaymentCaptured"| PAY
```

Message direction must be understood clearly: `payment-service` is the **producer** emitting `PaymentCaptured`, yet **notification-service is the event consumer**. In contract relationship notation, the arrow remains **notification-service → payment-service** because notification depends on the payload the producer emits.

When upgrading `payment-service 5.1.0` to `5.2.0`:

- Check HTTP Pacts from `order-service`.
- Check message Pacts from `notification-service`.
- If payment changes event names, metadata, or serializers, do not look only at order's HTTP Pact.
- If order must change to call a new payment API, re-check edges checkout/mobile → **new order version** before deployment.
- If a notification version is no longer supported yet the Broker still records it deployed, update operational records properly.

A **producer** in messaging is usually treated as the **provider** of a message contract, even though it actively "sends" the message. This is an easy point to misread in graphs.

## 31. Exercise 1: Evaluating a Provider Release

Given a hypothetical Matrix:

| Consumer in production | order 3.2.0 | order 3.3.0 | order 3.4.0 |
|---|---|---|---|
| checkout 1.7.0 | PASS | FAIL | MISSING |
| mobile 2.5.0 | PASS | PASS | PASS |
| admin 1.1.0 | PASS | PASS | PASS |

**Question 1.** Can we conclude `order 3.3.0` is compatible with all production consumers?

**Answer:** No, because pair checkout 1.7.0 ↔ order 3.3.0 FAILED.

**Question 2.** Can `order 3.4.0` be considered compatible because mobile and admin PASSED?

**Answer:** Not yet. Compatibility evidence with checkout 1.7.0 is required, which is currently MISSING.

**Question 3.** If checkout 1.7.0 has been decommissioned and only checkout 1.8.0 is deployed, will the old FAIL permanently block all provider deploys?

**Answer:** Do not assume so. Examine the **current active consumer version set**, update deployment tracking, and obtain appropriate verification results for checkout 1.8.0. Failure on an obsolete pair does not automatically testify against new combinations.

**Question 4.** What if provider 3.4.0 passed verification with checkout 1.7.0 yet the Matrix still shows MISSING?

**Answer:** Check where results were published, the recorded provider version, which Pact content the pipeline verified, and selectors. A test passing locally without publishing or publishing under another version does not populate Broker data.

## 32. Exercise 2: Reading a Multi-Tier Dependency Graph

Consider the edges:

```text
checkout 1.7.0 -> order 3.3.0        FAIL
order 3.3.0    -> payment 5.2.0      PASS
notification 2.0.0 -> payment 5.2.0 PASS
```

**Question A.** Can Payment 5.2.0 be compatible with order 3.3.0 and notification 2.0.0?

**Answer:** PASS evidence exists for those two edges in the example.

**Question B.** Is the checkout → order → payment system guaranteed compatible end-to-end?

**Answer:** No. Edge checkout → order FAILED. PASS on two other edges is not transitive to fix that failure.

**Question C.** If notification 2.0.0 processes PaymentCaptured via Kafka yet the message Pact only verifies the payload factory, can we conclude topic/key/consumer delivery are completely accurate?

**Answer:** No. Test adapters/brokers if those properties are system requirements.

**Question D.** Should the FAIL be fixed by editing the published consumer `@Pact` to a body with fewer fields?

**Answer:** Only if the change reflects **real consumer needs** and is published under an appropriate new application version. Never edit a contract already published for a running old consumer merely to legitimize a new provider build.

## 33. Frequently Asked Questions

**1. Is the Pact Matrix a file inside the repository?**

No, under the standard model. The Matrix is compatibility data/relationships maintained by Pact Broker from Pacts, versions, and provider verification results. Browsing, filtering, and display in UI/API may vary by version.

**2. Does one PASS Pact prove every consumer is compatible?**

No. Only the selected consumer Pacts/versions that actually have matching results.

**3. Provider PASSED against an old Pact, yet consumer published a new Pact. Do we need to re-verify?**

If the new Pact content differs, appropriate compatibility evidence is needed for the new content/version. Never treat an old PASS as an automatic guarantee.

**4. Why does `can-i-deploy` need an environment?**

Because the same candidate version can be safe against versions in staging yet unsafe against versions still running in production.

**5. Why is the provider build green yet `can-i-deploy` reports unsafe?**

Possible causes: missing results, wrong version, incomplete selectors, or pending verification failure. Read details per edge and environment.

**6. Does the Pact graph contain every service in the system?**

Not guaranteed. It depicts relationships with managed Pacts; runtime may have many additional dependencies.

**7. What if mobile clients cannot be forced to upgrade?**

Establish a support policy for active client versions, represent them appropriately in Broker/release tracking, and maintain backward-compatible contracts.

**8. How is a service that is both provider and consumer represented?**

It has incoming edges (consumers using it) and outgoing edges (providers it consumes), like `order-service` in the examples.

**9. Should "missing result" be treated the same as "failed"?**

For deployment gating under evidence-required policies, both can block release acceptance; technically, **MISSING** means no evidence yet, while **FAIL** means an unsuccessful verification occurred. Remediations differ.

**10. If the Matrix shows PASS, do we still need production observability after release?**

Yes. The Matrix protects one class of interface compatibility; operational health and quality involve many other dimensions.

## 34. Checklist for Reading the Pact Matrix Before Making a Decision

- [ ] Identified the **candidate pacticipant and version** to deploy.
- [ ] Identified the **target environment** and the set of versions currently/soon coexisting.
- [ ] Understood the consumer → provider direction of every edge, including message Pacts.
- [ ] Checked that consumer versions were published under exact builds/branches.
- [ ] Checked that provider verification used the **exact Pact content** and **exact provider version**.
- [ ] Inspected **PASS, FAIL, and MISSING**, not just green cells.
- [ ] Distinguished "latest on branch" from "deployed in production."
- [ ] Checked selector scope, pending/WIP status, and actual verified interaction count.
- [ ] Verified provider states/test targets represent the claimed system under verification.
- [ ] Investigated each critical failure at request/response/matcher or message payload/metadata level.
- [ ] Checked multi-directional relationships: candidate provider compatible with all relevant consumers, and its own provider dependencies have separate evidence.
- [ ] Never inferred PASS across edges or across provider versions.
- [ ] Ran `can-i-deploy` for the exact version and exact environment.
- [ ] Recorded deployment **after** rollout succeeded so environment data stays accurate.
- [ ] Accounted for rolling deployments, old mobile clients, supported versions, and rollbacks.
- [ ] Supplemented with tests for security, database, TLS, messaging adapters, brokers, and runtime behavior outside Pact scope.
- [ ] Protected Pact Broker credentials via secrets/configs without committing tokens into repositories.
- [ ] Archived or referenced Matrix evidence and deployment decisions for auditability.

**Remember:** **the Pact Matrix is not a table of "which services are green," but a version-scoped set of compatibility evidence**. Each edge in the graph represents a consumer → provider relationship; each Matrix outcome answers what was verified **between specific versions and contract contents**. Reading the Matrix properly means placing it in the context of branches, deployments, environments, pending/WIP, and active consumers. Combining Pact Broker, real provider verification, `can-i-deploy`, and `record-deployment` helps Java/Spring teams catch integration-breaking changes before release — without mistaking "unknown" for "safe."

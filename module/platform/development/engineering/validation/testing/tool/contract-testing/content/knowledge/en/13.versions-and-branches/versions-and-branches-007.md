# Risks of Using `latest` or Non-Unique Version Identifiers

In consumer-driven contract testing, a **PASS** result only has value when we know precisely **which consumer version published the contract** and **which provider version verified it**. If a pipeline always picks `latest` without specifying a branch or environment, or if different builds are recorded under the same **version ID**, Pact Broker may store misleading evidence: tests stay green, yet not for the exact applications about to be deployed.

This lesson belongs to the **Versions and Branches** chapter in the Java/Spring module using **Pact, Pact Broker, and Spring Cloud Contract**. It focuses on two seemingly minor mistakes that can undermine the trustworthiness of an entire CI/CD pipeline:

1. **Using `latest` out of context:** selecting the "newest" contract instead of the contract of the consumer version **actually running or expected to coexist** with the provider.
2. **Using non-unique version identifiers:** attaching two builds with different contents/behaviors to the same Pacticipant version, breaking reliable mapping from verification evidence and deployment history back to the artifact.

> **Principle:** Every build must be traceable via a version identifier that is **stable, unambiguous, and never reused for another artifact** within the same Pacticipant. Every compatibility query must explicitly name the **candidate version** and **the counterpart version set relevant to the target environment**; `latest` is a conditional data-selection rule, not the name of an immutable deployment build.

## 1. A scenario where the pipeline is "green" yet releasing is risky

Suppose `checkout-service` calls `order-service`:

```http
GET /orders/ORD-42 HTTP/1.1
Accept: application/json
```

`checkout-service 1.4.0` running in production expects the response:

```json
{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 125000
}
```

The checkout team prepares `1.5.0` on `main`, switching to field `amount`. During transition, the new provider supports `amount` while removing `totalAmount`. The provider pipeline downloads the **latest Pact from main**, verifies PASS, and proposes deploying `order-service 3.8.0`.

Problem: **`checkout 1.4.0` is still running in production**, and this consumer still requires `totalAmount`. Passing against `checkout 1.5.0` **does not prove** compatibility with `checkout 1.4.0`.

At the same time, if provider build `3.8.0` and another experimental build both publish verification under version `"latest"`, Pact Broker loses any simple, trustworthy way to distinguish their evidence.

These two mistakes compound each other:

- The `latest` selector can pick the **wrong consumer Pact**.
- A `latest` version ID can attach the **wrong provider build** to a verification result.
- Pre-deployment checks can read a combination of records that fails to reflect reality.

To avoid this, understand that **version**, **branch**, **environment**, **Pact content**, and **verification** are related yet distinct entities.

## 2. Identities in Pact Broker must be kept distinct

| Object | Example | Question it answers |
|---|---|---|
| **Pacticipant** | `checkout-service` | Which application is being identified in the Pact ecosystem? |
| **Consumer version** | `git-sha-a1b2c3...` | Which consumer build/code published the Pact? |
| **Provider version** | `git-sha-d4e5f6...` | Which provider build/code ran verification? |
| **Pact content** | JSON request/response + matchers | Which exact expectations were published? |
| **Branch** | `main`, `release/1.4` | Which development stream does this version belong to? |
| **Environment** | `test`, `staging`, `production` | Which set of applications/versions operates here? |
| **Deployment record** | `checkout a1b2c3` deployed to production | Which build was actually deployed? |
| **Verification result** | Provider `d4e5f6` PASS against Pact C-A | To which combination does compatibility evidence apply? |
| **Release record** | Published library/client version | Which build was distributed, though possibly not installed everywhere? |

**Branch `main` is not a version.** **Environment `production` is not a branch.** **`latest` is not an artifact identity.** And a `Pact content hash` does not implicitly replace the identity of the consumer application that published it.

For example, two checkout versions may publish identical Pact content if only UI changed. Conversely, a single branch can produce many different Pact contents commit by commit.

## 3. `latest` is a relative selection, not a fixed value

The word "latest" always requires another question: **latest by what criterion?**

- Latest **published** to the Broker?
- Latest on **branch `main`**?
- Latest published with a specific **tag/selector**?
- Latest **successfully verified**?
- Latest **deployed to production**?
- Latest that a mobile/desktop ecosystem **released or still supports**?

These definitions can point to **completely different builds**.

### Example timeline

| Hypothetical time | `checkout` version | Branch | Status |
|---|---|---|---|
| T1 | `c101` | `main` | Deployed to production |
| T2 | `c102` | `main` | Published Pact, not yet deployed |
| T3 | `f777` | `feature/new-checkout` | Published experimental Pact |
| T4 | `c103` | `main` | Candidate build, insufficiently verified |

Querying "latest overall" by publish timestamp might return `f777` or `c103` depending on order and filters. Querying "latest main" picks `c103`. Querying "deployed production" currently answers `c101`.

**Only `c101` reflects the checkout running in production** in this example. You cannot substitute `c103` simply because `c103` is newer.

## 4. First risk: fetching the latest Pact from the wrong branch

Suppose the consumer team experiments with a new JSON response on `feature/change-price-field`. The new Pact is published to the Broker so the provider team can test early.

```text
main:
  checkout c101 -> field totalAmount

feature/change-price-field:
  checkout f777 -> field amount
```

If provider verification is configured to select **latest regardless of branch**, it may verify Pact `f777` instead of `c101`.

Consequences:

1. Provider build may **PASS the feature Pact** while **FAILING production consumers**.
2. An error on an unfinished feature can turn provider CI red even though it is unrelated to builds requiring maintenance.
3. Test outcomes change simply because someone published a new Pact, even when the provider commit **did not change**.
4. Readers struggle to reproduce runs: rerunning the same job picks a different set of Pacts.

**Remediation:** select Pacts by **purpose**. For provider CI on `main`, include Pacts from deployed/released consumer versions plus latest on `main` to catch upcoming needs. For production deploy decisions, use evidence matching the **actual consumer versions** in the target environment.

## 5. Second risk: latest `main` does not equal latest `production`

A common improvement is: "stop using global `latest`, only fetch latest on `main`."

This helps reduce noise from feature branches, yet **is still insufficient to confirm production compatibility**:

```text
checkout c101  [main, deployed production]
checkout c102  [main, Pact published, not deployed]
checkout c103  [main, newest Pact, not deployed]
```

Provider `order p204` verifies PASS against `checkout c103`.

What can be concluded?

- **Yes:** `p204` satisfied the Pact content published by `c103`, within verification scope.
- **Not yet:** whether `p204` satisfies the Pact of `checkout c101` running in production.
- **Not yet:** whether `checkout c103` can deploy immediately against the current production provider.
- **Not yet:** whether all older clients are gone.

Before deploying, compatibility checks must inspect the **deployment target** and **actual counterpart versions**, not just latest on `main`.

## 6. Third risk: `latest` creates a "moving target" input

A provider pipeline starts at 09:00 and selects the latest Pact. While tests run, the consumer publishes a new Pact at 09:02.

Depending on how the pipeline fetches contracts and step timing, the exact same command configuration can use **different Pact inputs across two runs**:

```text
Run 1:
  provider commit P-204
  selected Pact: checkout C-101
  result: PASS

Run 2:
  provider commit P-204 (unchanged)
  selected Pact: checkout C-102
  result: FAIL
```

If logs only say "provider P-204 failed on retry," teams struggle to distinguish:

- Did provider code change?
- Did the selected Pact set change?
- Did the new consumer contract add requirements?
- Is the error a regression or a newly introduced expectation?

A reproducible pipeline should record the **list of selected Pacts**, consumer versions, Pact content identities when provided by tooling, provider version, and individual verification outcomes. Using `latest` in a selector for fresh data is an intentional choice, provided you **trace the selection outcome** of each run.

## 7. When is `latest` still useful?

`latest` selectors need not be banned outright. They serve valid purposes:

- **Early feedback:** provider CI additionally runs each consumer's latest `main` Pact to spot upcoming requirements.
- **Development support:** a feature branch verifies the latest Pact of its corresponding counterpart branch.
- **Discovery:** inspecting recently published Pact content to prepare provider changes.
- **WIP Pacts:** mechanism to pull in in-progress contracts per Pact Broker support so providers spot differences early.

Yet those are **forward-looking checks**, not substitutes for evidence covering deployed versions.

A practical configuration typically combines two datasets:

1. **Pacts from deployed/released consumer versions** in environments requiring protection.
2. **Latest Pacts on relevant branches** to detect upcoming changes.

These Pact sets can overlap. Ensure tooling and pipelines interpret verifications, pending/WIP, and deployment results properly—never treating a failure on an undeployed new Pact the same as breaking a live consumer.

## 8. Fourth risk: reusing version ID `latest` across multiple builds

An especially severe error is publishing multiple builds **under the same version ID**:

```text
checkout-service build from commit c101 -> version = "latest"
checkout-service build from commit c102 -> version = "latest"
checkout-service build from commit c103 -> version = "latest"
```

In Pact Broker, a version identifies **one build of a pacticipant**. Reusing the same name for builds with different behaviors or Pacts breaks the assumption that a version is consistently identifiable.

Consequences can include:

- Difficulty knowing which Pact content currently belongs to that ID and how it changed over time.
- Inability to tell which build a verification was published for from the version ID alone.
- Ambiguous production incident tracing.
- Misread branch/environment associations and verification results caused by name reuse.
- Pipelines mistaking results published for one build as evidence for another if provenance is unchecked.

**Never treat `latest`, `main`, `develop`, `staging`, or `production` as application version identifiers.** They are **selection/branch/environment labels**, not unique build names.

## 9. Distinguishing duplicate version IDs from duplicate Pact content

Two very different phenomena exist:

**Scenario A — Two consumer versions, same Pact content:**

```text
checkout version c101 -> Pact content HASH-X
checkout version c102 -> Pact content HASH-X
```

This is normally **not an error**. Consumer code might tweak UI without changing HTTP interactions. Two distinct versions can legitimately share the same contract.

**Scenario B — Two different builds, same version ID:**

```text
checkout build from c101 -> version "1.4.0"
checkout build from c102 -> version "1.4.0"
```

This is an **identity issue** if the two builds differ in code/behavior and `"1.4.0"` serves as the sole identifier managing Pacts/deployments. Even if Pact content happens to look alike, audit provenance becomes unclear.

**Conclusion:** having **multiple versions point to the same Pact content** is allowed; letting **one version point to genuinely different builds** is not.

## 10. What scope must a version be unique within?

Normally, each **Pacticipant** has its own version namespace:

```text
checkout-service version abc123
order-service    version abc123
```

Having two different pacticipants share the same version string is not necessarily wrong, because the pacticipant name separates them. Within the **same pacticipant**, however, the ID must identify a single release/build with clear provenance.

Monorepo design considerations:

- One repository may contain many services all sharing one Git commit SHA.
- If `checkout-service` and `order-service` are separate pacticipants, sharing the SHA can validly signify "same monorepo revision."
- If **one service is rebuilt from the same commit with different dependencies or configuration**, source SHA alone may not uniquely identify the deployed **artifact**.
- In that case, append a build identifier/artifact digest or guarantee reproducible builds so the revision corresponds accurately to the artifact.
- If one service releases multiple differently compatible variants under the same pacticipant version, determine whether to split deployment identities or add build identifiers.

**Practical standard:** a version string must let teams trace back the **exact artifact, commit, build configuration, and pipeline run** that published the Pact or verification.

## 11. Common versioning schemes

| Versioning scheme | Example | Remarks |
|---|---|---|
| `latest` | `latest` | **Unsafe** as an immutable identity |
| Branch name | `main` | Not unique per commit; belongs in branch metadata |
| SemVer only, immutable release | `1.4.2` | Suitable if tag reuse is forbidden and one release → one artifact |
| Full Git commit SHA | `8a27f4...` | Good when builds match commits with clear provenance |
| Short SHA | `8a27f4b` | Readable but risks collisions and copy mistakes; assess scope |
| SemVer + build/commit | `1.4.2+build.681.sha.8a27f4b` | More readable and traceable if tooling preserves full string |
| Global CI run/build number | `build-10482` | Suitable if genuinely unique and traceable to source/artifact |
| Docker image digest | `sha256:...` | Pinpoints container artifact by digest; needs convention across multi-image/platforms |
| Timestamp | `20261212-104500` | Can collide across parallel jobs or clock skew; insufficient alone |
| Reusable `SNAPSHOT` | `1.5.0-SNAPSHOT` | Usually a mutable label, unsuitable as unique identity across builds |
| Maven version + commit | `1.5.0-SNAPSHOT-c101...` | Usable if each distinct build receives a distinct ID |

**There is no single mandatory formula for all organizations.** What matters is being **unambiguous**, **never reused** for different code/artifacts, and **propagated consistently** across consumer publish, provider verification, and deployment/release tracking.

## 12. Does a full Git SHA solve everything?

A **full commit SHA** is often a good choice in CI because it stays fixed per revision and virtually never collides in practice. Still, you must consider your build model.

Suppose commit `c101` produces two artifacts:

- Build A uses pinned JDK and dependency locks.
- Build B rebuilds after an external dependency changes or with different build flags.

If two artifacts can behave differently while carrying the same source commit SHA, **SHA alone no longer distinguishes artifacts**. Solutions include:

- Reproducible builds with dependency pinning.
- Appending build run ID when needed.
- Recording artifact digest in provenance.
- Ensuring tests, verification publishing, and deployment use the **exact same artifact**, never rebuilding after testing.
- Blocking publishing the same version for non-matching builds.

In pipelines with stable commit SHAs where artifacts are not rebuilt inconsistently, using SHA is a pragmatic choice.

## 13. SemVer is only safe when release tags are immutable

`1.4.0` or `3.8.0` is easy for operators to read, yet trustworthy only if:

1. Each release version is created **once** for one artifact identity.
2. Git tags/versions are never force-moved and rebuilt under the old name.
3. The registry forbids overwriting artifacts treated by the pipeline as immutable.
4. Provider verification publishes with the exact artifact of that release.
5. Deployment tracking records the version of the artifact actually deployed.

Dangerous example:

```text
T1: release 3.8.0 from commit p301 -> PASS
T2: hotfix from commit p302, keeping name 3.8.0 -> unverified
T3: deploy artifact p302 while Broker still sees version 3.8.0
```

T1's PASS evidence does not automatically cover T2's artifact. **Never patch a release in-place**; issue a new version/release or new build identity.

## 14. Mistake of publishing the same version from two different branches

Suppose CI sets:

```text
PACT_VERSION = 1.5.0-SNAPSHOT
```

for both `main` and `feature/payment-redesign`. Both jobs publish Pacts under the same version ID.

```mermaid
flowchart LR
    M["main commit c101"] --> V["version 1.5.0-SNAPSHOT"]
    F["feature commit f777"] --> V
    V --> B["Pact Broker"]
    B --> Q["Cannot trace back to a single build"]
```

Even if the Broker stores branch metadata, **the same version ID should never represent two different code revisions**. Branch is an attribute indicating development origin, not a way to split one shared version into two distinct identities.

### Safer approach

```text
main commit c101    -> version c101-full-sha, branch main
feature commit f777 -> version f777-full-sha, branch feature/payment-redesign
```

If the exact same commit sits on multiple branches, you can keep **one version ID** linking the same code identity to multiple branch records per Broker capabilities. There is no need to invent two fake identities just because one commit is seen from two branches; the key is that the version must **not conflict with artifact identity**.

## 15. Another mistake: consumer publishes right version, provider verifies wrong version

Suppose the consumer publishes accurately:

```text
checkout-service version c101 -> Pact C-A
```

Yet provider CI runs artifact `p302` configured with:

```properties
pact.provider.version=p301
pact.verifier.publishResults=true
```

In Pact JVM versions using these properties, the verification result may be published under **provider version `p301`** even though the running build is **`p302`**.

Consequences:

- Broker receives misattributed evidence.
- Matrix may show PASS for `p301` when `p302` was actually tested.
- `can-i-deploy` for `p302` reports missing evidence even though `p302`'s job ran.
- `can-i-deploy` for `p301` reads data `p301` never produced.

**Solution:** automatically pull the version from the **job's actual artifact/build provenance**, never copy-paste hardcoded strings into test files. Confirm provider tests, published results, and deployments all carry the right identity.

## 16. Warning signs that version IDs are misused

| Symptom | Likely cause | Risk |
|---|---|---|
| Different commits share the same `consumerVersion` | `latest`, branch, or `SNAPSHOT` used as version | Pact cannot trace to source build |
| Provider PASSES locally yet Broker shows missing | Published under wrong provider version or publish failed | Missing evidence for exact candidate |
| Same version ID appears in multiple CI runs with different artifact digests | Version reused | Untrustworthy verification provenance |
| Rerunning job on same commit changes Pact result with unchanged provider | `latest` selector fetched a new Pact | Moving test input |
| Tests green while production consumer breaks | Only verified latest `main`, skipped deployed consumers | Missing critical compatibility edge |
| Feature Pact unexpectedly turns provider `main` pipeline red | Overly broad selector without branch policy | Noise and hard-to-triage risks |
| `can-i-deploy` returns puzzling results after release | Wrong deployment record version or version reuse | Querying wrong version set |
| "Latest" in UI differs from "latest deployed" | Different `latest` criteria | Decisions made from wrong data |

Before altering matchers or provider code over a FAIL, verify **which exact versions and Pact contents** were tested. Sometimes the cause is input selection rather than a true breaking change.

## 17. Publishing Pacts with clear versions and branches

Pact Broker CLI example in CI:

```bash
# Variables supplied by CI from actual commit/build.
PACTICIPANT_VERSION="$CI_COMMIT_SHA"
BRANCH_NAME="$CI_COMMIT_REF_NAME"

pact-broker publish ./pacts \
  --consumer-app-version "$PACTICIPANT_VERSION" \
  --branch "$BRANCH_NAME" \
  --broker-base-url "$PACT_BROKER_BASE_URL"
```

This is an **illustrative example**, not an executed command. CI variable names and CLI flags vary across CI platforms and Pact Broker CLI versions. If the Broker requires authentication, pass tokens via **CI secrets**/environment variables or secure config, never committing real tokens to the repository.

Guarantees the pipeline must provide:

1. `CI_COMMIT_SHA` matches the exact revision on which consumer tests ran.
2. Consumer Pact files come from **test output of that exact revision**.
3. Never use `PACTICIPANT_VERSION="latest"`.
4. Record the context-accurate branch name (merge request, detached HEAD, release tag).
5. Ensure publish runs only after Pact tests and artifact generation succeed.
6. If the same version is republished, control whether contents match the exact same artifact/provenance.

### Why not use the publish timestamp?

Suppose the same commit publishes first at 09:00 and the job retries at 09:05. Generating a fresh "application version" from the timestamp each time shows **two consumer versions** in the Broker despite unchanged code. While this doesn't necessarily break matching logic, it clutters history, complicates linking deployed artifacts, and makes commit-based version lookup harder.

If using timestamps within build identity, ensure the actual artifact carries that same identity. Never invent a new version merely because a publish step retried.

## 18. Keeping versions consistent in the producer/provider pipeline

With Pact JVM provider verification in Java/Spring, a pipeline typically:

- Checks out/restores the **exact source revision**.
- Builds the artifact with a **deterministic version**.
- Runs provider verification against properly selected Pacts.
- Publishes verification under the **tested artifact's version**.
- Uses that same version to run `can-i-deploy` and record deployment after release.

Illustrative configuration example:

```properties
pact.provider.version=REPLACE_WITH_ACTUAL_BUILD_VERSION
pact.verifier.publishResults=true
```

In CI, pass properties via runtime config or build commands rather than committing fixed strings into source. Conceptual example:

```bash
./gradlew test \
  -Dpact.provider.version="$BUILD_IDENTITY" \
  -Dpact.verifier.publishResults=true
```

This command only illustrates passing values; Gradle/JVM system property forwarding and Pact JVM version details must be configured for your actual task. If the Gradle test process ignores invocation properties, results may publish wrongly or fail to publish.

**Identity control:** `BUILD_IDENTITY` must match the version name passed to `can-i-deploy` and deployment recording. Do not use one value in tests, another in a Docker tag, and lack a clear mapping between them.

## 19. Matrix example showing how `latest` causes wrong decisions

Suppose we have two checkout versions and two order versions:

| Consumer version / Pact | order p301 | order p302 |
|---|---|---|
| checkout c101 / Pact C-A | PASS | **FAIL** |
| checkout c102 / Pact C-B | PASS | **PASS** |

Suppose:

- `checkout c101` is still running in production.
- `checkout c102` was newly published from `main`, not yet deployed.
- `order p302` is a candidate for production deployment.

If the provider job selects **latest main** = `c102`, it sees **PASS** and assumes `p302` is fine. Yet while `c101` remains active, **`p302` FAILS against C-A**—a real outage risk.

If both `c101` and `c102` run concurrently during a rolling migration, compatibility is required with **both**. A single "latest" build cannot represent all active consumers.

**The consumer set to support is operational state**, not merely a lookup by newest publish date.

## 20. Matrix corruption when two provider builds share a version

Suppose a pipeline violates convention:

```text
provider p301, code A -> publishes verification as "3.8.0"
provider p302, code B -> publishes verification as "3.8.0"
```

Code A supports field `totalAmount`; code B removes it. Someone inspecting the Matrix only sees:

```text
checkout c101  ↔ order "3.8.0"  -> had PASS/FAIL
```

Critical questions cannot be answered from that version string:

- Does **PASS** belong to build A or B?
- Which build is production actually using?
- After rollback, which result corresponds to the rolled-back build?
- When CI publishes more verifications, is provenance accurate?

Broker behavior for duplicate-version results varies by version/configuration; you don't need to guess whether it overwrites, rejects, or retains records to see that **the identity setup was broken from the start**.

Standard measure: never reuse the same version for two different artifacts; use a new release version or unique build identity and record provenance.

## 21. Evaluating deployments via `can-i-deploy` with immutable versions

Example provider candidate `p302` targeting production:

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$PROVIDER_VERSION" \
  --to-environment production
```

Here `PROVIDER_VERSION` is the **identity of the just-verified artifact**, never `latest` or a branch name. Configure Broker URL/token matching your CLI.

Possible situations:

| Input | State | Interpretation |
|---|---|---|
| `p302` with production consumer `c101`: PASS | Sufficient evidence for that edge | Proceed to check remaining edges/gates |
| `p302` with `c101`: FAIL | Incompatible per verification | Must resolve before deployment per policy |
| `p302` with `c101`: MISSING | No evidence yet | Verification and publishing required |
| `p302` PASSES only with `c102` latest `main` | Does not prove compatibility with `c101` | Must verify `c101` if still active |
| `p302` tested yet published as `p301` | Matrix for `p302` lacks evidence | Fix identity and publish under right version |

**`can-i-deploy` does not run Pact provider tests itself.** It queries existing Broker evidence for relevant combinations. Consequently, a version identity mistake can yield wrong or incomplete answers even when unit and contract tests actually ran.

## 22. Branch and environment have different jobs

`branch = main` states which code stream a version belongs to. `environment = production` states where a version is deployed/released operationally.

Example:

```text
checkout c101:
    branch: main
    deployed: production

checkout c102:
    branch: main
    deployed: staging

checkout f777:
    branch: feature/price-format
    deployed: none
```

When preparing to deploy the provider to production, `c101` is the counterpart to evaluate; when deploying to staging, `c102` may be the counterpart. When running `can-i-deploy`, the tool needs accurate **recorded deployment/release** data.

Do not label something `"branch production"` and treat it as equivalent to `"deployed in production"` when tooling manages environments via deployment records. Branch/tag names are **version metadata**, not deployment events.

## 23. Recording deployment after the real build is running

Pact Broker CLI sample command:

```bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$PROVIDER_VERSION" \
  --environment production
```

**Recommended order:**

1. Build an artifact with an immutable identity.
2. Run provider verification on that exact artifact/version.
3. Publish verification results under the exact provider version.
4. Call `can-i-deploy` for the candidate into production.
5. Deploy the actual artifact.
6. **After deployment succeeds**, record deployment with that **exact same version**.

Calling `record-deployment` before deployment succeeds causes the Broker to treat an unrunning version as active. Forgetting `record-deployment` afterward leaves the Broker evaluating subsequent releases against an outdated version.

With multi-replica, blue–green, or canary deployments, environment recording must reflect **coexisting versions** per Broker workflow and operational policy, never assuming atomic cutovers.

## 24. Drift during rolling deployments and rollbacks

When releasing provider `p302`, traffic may temporarily split:

```text
order p301 -> 70% traffic
order p302 -> 30% traffic
```

If `checkout c101` needs the old field, incompatible `p302` can break **30% of requests**. You cannot claim "production only has p301" while rollout is underway.

Similarly, when rolling back from `p302` to `p301`, ensure:

- Artifact `p301` is genuinely the verified old build.
- Version identity `p301` was never reused by a later rebuild.
- Contracts and schemas of currently running consumers remain compatible with `p301`.
- Deployment tracking is updated to reflect the actual rollback.

**Immutable versions** make rollbacks traceable; `latest` labels or mutable Docker tags obscure the question "what are we rolling back to?"

## 25. Docker `latest` and Pact `latest`: two distinct traps

`docker.io/example/order-service:latest` is a **mutable image tag**. `latest` in a Pact selector is a **rule selecting a Pact version** by criteria. Both share the trait of **not being immutable identities**, yet are different mechanisms.

Comparison table:

| Where is `latest`? | When can it change? | Risk |
|---|---|---|
| Docker image tag | When the registry tag is reassigned to a new digest | Deploying a different artifact under the same tag |
| Pact `latest` selector | When a consumer publishes a version/Pact matching selector | Verification inputs shift over time |
| CI env var `VERSION=latest` | Every build reuses the string | Verification cannot distinguish builds |
| UI "latest verification" | Whenever a new run occurs | Readers mistake newest run for candidate's result |
| Git branch `main` | On every commit/push | Checking out branch does not fix a single revision |

A solid pipeline typically uses **both Git SHA and image digest** to trace code and artifacts. If deploying via convenient tags, at least record the real digest and map it accurately to the verified version.

## 26. Do not substitute "latest successful verification" for the current candidate

Suppose:

```text
order p301 -> verified PASS at 09:00
order p302 -> built at 10:00, not yet verified
```

The UI may still show a latest passing verification for `order`, yet that result belongs to **`p301`**, not `p302`.

A CI bug:

```text
if (broker_has_any_recent_success_for_order_service) {
    deploy(order_p302);
}
```

This logic fails because it skips checking the **specific candidate provider version** and **counterpart versions**. Ask instead:

```text
Can order-service p302 deploy to production
with the versions currently deployed or otherwise required there?
```

Likewise, "latest successful consumer Pact" can skip a newer Pact requesting provider changes. Never select a contract merely because it yields a green result.

## 27. Do Pending/WIP make `latest` safer?

**Pending pacts** and **WIP pacts** help teams coordinate around new Pacts. They do not fix broken identities or mis-targeted `latest` selections.

- **WIP** can pull new Pacts into provider verification for early visibility per Broker support.
- **Pending** can let a verification failure on a newly introduced contract avoid turning the provider build red in certain workflows.
- **A pending failure remains a compatibility verification failure**, never turning into PASS.
- `can-i-deploy` still requires sufficient compatibility evidence across deployed/candidate versions.
- If all provider builds publish under `"latest"`, pending/WIP cannot identify which exact artifact was verified.

Use WIP/`latest` to **broaden visibility**; use version identities and deployment data to **make release decisions**.

## 28. Handling a new Pact from a feature branch

Suppose `checkout-service` on `feature/add-discount` publishes a contract adding `discountAmount`. The provider lacks that field yet.

Sensible coordination:

1. Consumer publishes the new Pact with the **feature commit's version** and accurate branch metadata.
2. Provider CI can select the feature/WIP Pact to notice the new requirement early.
3. Verification failure is classified as **in-development change**, not equated with breaking production.
4. Provider implements the new field while retaining fields still required by deployed consumers.
5. Consumer/provider run verification against relevant Pact versions.
6. Only promote the candidate to production once `can-i-deploy` shows evidence matching the environment.
7. Track actual deployments, not just merging the feature into `main`.

An **inappropriate** approach is flipping `latest` or forcing a shared version name while ignoring Pacts of production consumers.

## 29. Version conventions for Java/Spring monorepos

A monorepo may contain:

```text
repo/
  checkout-service/
  order-service/
  payment-service/
```

If all three modules build from commit `abcdef...`:

| Pacticipant | Suggested version | Notes |
|---|---|---|
| `checkout-service` | `abcdef...` | Commit identity works if artifact builds are consistent |
| `order-service` | `abcdef...` | Identical version string is fine across distinct pacticipants |
| `payment-service` | `abcdef...` | Same principle |

When each service runs an independent pipeline, builds from the same commit may differ in dependencies/runtime config. When needed, use:

```text
checkout-service version = abcdef-build1042
order-service version    = abcdef-build1043
payment-service version  = abcdef-build1044
```

Base your convention on **independently deployable units** and artifact traceability.

Some organizations use Git SHA for Pact versions while releasing artifacts with SemVer. That works **provided there is a reliable mapping** `Pact version ↔ commit ↔ artifact version/digest` and `can-i-deploy` queries the **exact Pact version** verified.

## 30. What to do if version reuse is discovered?

Suppose two different builds were already published under `order-service 3.8.0`. Do not assume simply re-running `can-i-deploy` repairs history.

Safe remediation:

1. **Stop reusing IDs** in the pipeline; enforce build/version conventions.
2. Identify the exact artifacts, commits, and CI runs that used ID `3.8.0`.
3. Issue a **new, unambiguous version identity** for the candidate awaiting release.
4. Rerun provider verification using the **artifact matching the new version** against relevant Pacts.
5. Publish verification results under the exact new version identity.
6. Run `can-i-deploy` against the new version and real environment.
7. If an artifact already deployed, reconcile deployment/release tracking to **actual reality** safely.
8. Document the limits of prior evidence; never manually "transfer" an old build's PASS onto an untested new build.
9. Consider cleaning up corrupted records via Broker administration if truly necessary, without uncontrolled history destruction.

**Recovery principle:** when provenance is ambiguous, **regenerate verification evidence for the exact artifact** rather than guessing from mislabeled records.

## 31. Automated checks to prevent empty or non-unique versions

Bugs often come from "fail-open" pipelines: if CI lacks a SHA, it defaults to `latest`.

Conceptual Bash check:

```bash
# Illustrates check policy, not an executed script in this lesson.
if [ -z "$BUILD_IDENTITY" ]; then
  echo "Missing build identity" >&2
  exit 1
fi

if [ "$BUILD_IDENTITY" = "latest" ] ||
   [ "$BUILD_IDENTITY" = "main" ] ||
   [ "$BUILD_IDENTITY" = "SNAPSHOT" ]; then
  echo "Mutable build identity is forbidden" >&2
  exit 1
fi
```

These checks catch common bad values without guaranteeing global uniqueness by themselves. A complete pipeline should also:

- Derive IDs from the **actual commit/build**, never free-form input.
- Forbid overwriting artifacts/versions post-publish.
- Log source SHA, build ID, image digest, and Pact version in release manifests/logs.
- If republishing the same ID, verify it is genuinely a **retry of the exact same artifact**.
- Link provider verification results and `can-i-deploy` to that same identity.
- Alert if deployment identity differs from verification provenance identity.
- Track which Pact versions were selected whenever `latest` selectors are used.

Never generate "uniqueness" with a random UUID at **every CI step** if build, verify, and deploy need one shared identity. Generate/capture the ID **once** and propagate it consistently across the entire pipeline.

## 32. End-to-end provenance-controlled pipeline example

Suppose a provider build has:

```text
service:       order-service
sourceCommit:  p302-full-git-sha
buildRunId:    10482
imageDigest:   sha256:65fe...
pactVersion:   p302-full-git-sha-build10482
branch:        main
environment:   production (target)
```

Sound pipeline:

```mermaid
flowchart TD
    A["Check out exact commit"] --> B["Build one immutable artifact"]
    B --> C["Determine BUILD_IDENTITY"]
    C --> D["Run Pact provider verification"]
    D --> E["Publish verification with BUILD_IDENTITY"]
    E --> F["can-i-deploy: version + production"]
    F --> G{"Sufficient compatibility evidence?"}
    G -->|Yes| H["Deploy exact tested artifact"]
    G -->|No/Missing| I["Fix or verify more"]
    H --> J["record-deployment: same BUILD_IDENTITY"]
```

Key points:

- The **consumer pipeline** also publishes Pacts with the consumer build's unique identity.
- Provider tests must run on the provider build matching the artifact to be deployed, avoiding "test source A, deploy artifact B."
- If rebuilt during deployment, prove artifact equivalence or re-verify under the new identity.
- `can-i-deploy` requires current environment data to pick the right counterpart versions.
- Record deployment only after successful deployment so the next check has accurate context.

No step relies on `"latest"` as an application identifier.

## 33. Situations requiring special attention

### 33.1. Hotfix originating from an old release branch

`order-service` creates a hotfix from `release/3.7` while `main` is already on `3.8`.

If provider CI only pulls latest consumer `main`, it may miss the Pact of clients running against the release/hotfix branch. Select Pacts **by environment/version needing support**, adding latest `main` Pacts when checking upcoming changes.

The hotfix version must carry a distinct identity from the older `3.7.0`, even though both originate from the same branch.

### 33.2. Consumer is a mobile app beyond deployment control

Mobile users may stay on multiple versions for weeks. "Latest version" on the store or `main` **does not represent** all active clients.

Organizations need a way to enumerate **versions still under support** (using release tracking, operational data, and product policy) and select corresponding Pacts. Reading only latest on `main` leaves customers on older binaries unprotected.

### 33.3. Two environments sharing the same version name

`order-service 3.8.0` in staging and production is trustworthy only if it has the **same artifact identity**. If staging and production build separately under the same name with different bytes, the version ID no longer accurately represents one artifact. Promote the same image digest or assign separate identities with corresponding evidence.

### 33.4. Publish retry after a network error

A job publishing the Pact for commit `c101` times out. Retrying to send the **same Pact content** with the **same version `c101`** can be appropriate under workflow idempotency (verify against your API/Broker version). Never mint version `c102` solely for a retry if the real code/artifact did not change.

### 33.5. Force-push or moving a Git tag

If a branch is force-pushed, `main` can point to a different commit. That is precisely why a branch must not be a version ID. If a release tag moves to another commit, immutable SemVer convention has been broken; re-establish artifact/provenance before relying on published verifications.

## 34. Exercise 1: selecting the right Pacts for production

Suppose three consumer versions exist:

| Consumer | Branch | Status |
|---|---|---|
| `checkout c101` | `main` | Deployed to production |
| `checkout c102` | `main` | Deployed to staging |
| `checkout f777` | `feature/new-price` | Pact published, not deployed |

Provider `order p302`:

- PASS with `c102`.
- PASS with `f777`.
- MISSING with `c101`.

**Question 1.** Can `p302` deploy to production based on those two PASS results?

**Answer:** Insufficient evidence. `c101` runs in production and lacks matching verification.

**Question 2.** Does a "latest main" selector picking `c102` lock down production safety?

**Answer:** No. It checks `main` development direction, yet `c101` remains the production version.

**Question 3.** What if `c101` is end-of-support and genuinely no longer running anywhere?

**Answer:** Update deployment/release tracking records to reflect reality, identify active counterparts, and re-evaluate the candidate in the right environment. Never erase `c101`'s requirement merely by dropping a selector.

**Question 4.** When evaluating staging, can `c102` be used?

**Answer:** Yes, provided `c102` is genuinely the version in staging and other edges have sufficient evidence. Avoid generalizing a single PASS to the whole integration graph.

## 35. Exercise 2: spotting a version collision

Two provider jobs:

```text
Job A:
  commit = p301
  image digest = sha256:aaa...
  pact.provider.version = 3.8.0

Job B:
  commit = p302
  image digest = sha256:bbb...
  pact.provider.version = 3.8.0
```

**Question 1.** Are these two identical builds?

**Answer:** There is no basis to treat them as identical; both commit and image digest differ.

**Question 2.** What is the core error?

**Answer:** Two different artifacts share version ID `3.8.0` under the same pacticipant, destroying identifier uniqueness.

**Question 3.** If Job A PASSES, can that PASS apply to Job B?

**Answer:** No. Artifact B needs its own verification under a distinct identity.

**Question 4.** Is changing Job B's branch metadata enough to fix it?

**Answer:** No. Branch does not turn one reused version ID into two immutable identities.

**Question 5.** How to fix it?

**Answer:** Assign a distinct version to artifact B (e.g., new release or commit/build identity), re-verify, publish results under that exact version, and use it for `can-i-deploy`/deployment records.

## 36. Exercise 3: reading a matrix with missing data

Hypothetical Matrix:

| Supported consumer | order p301 | order p302 |
|---|---|---|
| `checkout c101` (production) | PASS | MISSING |
| `mobile m201` (production) | PASS | PASS |
| `mobile m202` (latest main) | FAIL | PASS |

**Question 1.** Can provider `p302` deploy simply because it PASSES with both `mobile m201` and `m202`?

**Answer:** Not yet. The `checkout c101 ↔ order p302` pair is still MISSING.

**Question 2.** Does the FAIL between `mobile m202` and `order p301` automatically prohibit rolling back production to `p301`?

**Answer:** Not automatically. Check whether `mobile m202` is active in the target environment and inspect other supported versions. If `m202` is undeployed, that FAIL does not carry the same meaning as breaking production mobile.

**Question 3.** Does `p301`'s older verification PASS prove `p302` is safe?

**Answer:** No. Those are two distinct provider versions.

**Question 4.** What if `p302` verified `checkout c101` locally yet the Matrix still shows MISSING?

**Answer:** Check provider version during result publishing, selected Pact content/version, Broker connectivity, and whether verification actually published successfully.

## 37. Self-check questions

1. **Is `latest` in a Pact selector a commit SHA?** No. It is a conditional version-selection rule whose output can change over time.
2. **Is latest `main` guaranteed to be the current production consumer?** No. Production may run an older version.
3. **Can two different consumer versions share the same Pact content?** Yes, if both app versions genuinely share the same contract.
4. **Should two different provider artifacts share one version ID?** No, because it breaks verification and deployment provenance.
5. **Can two different pacticipants share the same Git SHA version string?** Yes; pacticipant names separate namespaces, as long as each version corresponds to a specific artifact/build.
6. **Does `can-i-deploy` run Pact tests itself?** No. It evaluates evidence already recorded in the Broker.
7. **Should `record-deployment` run before or after a successful deployment?** After deployment succeeds.
8. **Does a provider job staying green due to a pending failure prove deployability?** No. A pending failure must still be understood as incompatible for that pair.
9. **Why do image digests matter when using Git SHAs?** Because digests pinpoint the exact built/deployed artifact; the same commit can rebuild differently if the process is non-immutable.
10. **Why not generate a fresh UUID at every pipeline step?** Because build, verification, and deployment would lose a shared identity to correlate.

## 38. Checklist to prevent `latest` and duplicate-version risks

- [ ] Every pacticipant follows a **stable, unambiguous version convention never reused for different builds**.
- [ ] Never use `latest`, `main`, `SNAPSHOT`, or `production` as an **application version identity** across multiple builds.
- [ ] Versions map back to commit, CI run, and artifact/digest.
- [ ] If using SemVer, release tags/artifacts are enforced immutable.
- [ ] If using commit SHAs, build processes preserve traceability or append build ID/digest when needed.
- [ ] Consumer Pacts publish with version and branch belonging to the **exact build that ran tests**.
- [ ] Provider verification uses the **exact provider version** of the tested artifact.
- [ ] Provider pipelines log Pact selectors and selected Pact versions/contents whenever `latest` is used.
- [ ] Branch-based `latest` is used only where appropriate for development; never replaces deployed consumers.
- [ ] Branches and environments are not used interchangeably; deployment/release records reflect reality.
- [ ] `can-i-deploy` uses the specific candidate version and exact target environment.
- [ ] PASS, FAIL, and MISSING in the Matrix are distinguished; missing results are never treated as pass.
- [ ] Pending/WIP are understood properly and never used to bypass compatibility for a build about to deploy.
- [ ] One provider's PASS result is never applied to another provider version.
- [ ] Evidence for old Pact content is never automatically applied to new Pact content.
- [ ] Coexisting consumer versions in rolling deployments or supported mobile releases are accounted for.
- [ ] Deploy the **exact tested artifact** or verify provenance/equivalence explicitly.
- [ ] `record-deployment` runs after successful deployment under the exact version.
- [ ] A remediation process exists for version collisions: new identity, re-verify, reconcile deployments to reality.
- [ ] Every build/publish/deploy step shares the **same identity**, rather than inventing a new one per step.
- [ ] CI alerts on empty versions, mutable labels, or artifacts mismatching verification provenance.
- [ ] All relevant consumer → provider edges are verified, including message Pacts, not just "one consumer's latest."

**Remember:** **`latest` is a mutable data selection; a version must be the identity of a traceable build/artifact.** Contract testing produces trustworthy evidence only when consumer Pacts, provider verifications, and deployments are all tied to the **exact real versions**. Using `latest` without branch/environment context risks missing live consumers; reusing version IDs renders the Matrix uninterpretable. Combining immutable versions, branch metadata, Pact Broker, provider verification, `can-i-deploy`, and accurate deployment tracking forms the foundation for CI/CD to catch breaking changes without deciding from mislabeled evidence.

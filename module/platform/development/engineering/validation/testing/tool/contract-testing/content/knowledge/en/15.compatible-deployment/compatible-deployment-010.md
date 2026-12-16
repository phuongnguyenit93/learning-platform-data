# Managing Multiple Application Instances or Shared Environments

A Spring Boot application may run dozens of replicas in Kubernetes while multiple versions coexist during rolling updates or canaries. Simultaneously, a system may have `staging`, `production`, `production-eu`, and `production-us` environments where many independent services share an environment. If teams only publish Pacts and run `can-i-deploy` without accurately managing **which application version is deployed where**, Pact Broker may evaluate compatibility relationships incompletely or erroneously.

The core point is separating **instance**, **application version**, **participant**, and **deployment environment**. Ten replicas running the exact same build are typically one application participant with one version in one environment; they are not ten different consumers/providers. Conversely, two different versions of the same application may operate concurrently during rollout and must both be accounted for when evaluating compatibility. A version deployed to staging is also not automatically the version running in production.

This lesson belongs to the **Compatible Deployment** chapter in the practical Java/Spring contract testing module with Pact, Pact Broker, and Spring Cloud Contract. It covers modeling multiple instances, multiple versions, and shared environments; recording deployments/undeployments; evaluating candidate versions before rollout; managing blue-green, canary, multi-region, and shared staging; syncing Broker state with Kubernetes/CI/CD; and avoiding false conclusions from stale deployment data.

## 1. Four Concepts That Must Be Separated

| Concept | Example | Meaning |
|---|---|---|
| **Participant / application** | `orders-api` | A logical application participating in consumer/provider contracts |
| **Application version** | `orders-api@p204` | An immutable build identified by Git SHA/build ID/artifact identity |
| **Application instance** | Pod `orders-api-7c9d-x1` | A runtime execution instance of the application/version |
| **Deployment environment** | `production`, `staging` | Where an application version is deployed and compatibility is controlled |

Suppose Kubernetes runs:

```text
Environment: production
Participant: orders-api
Application version: p204

Pods:
  orders-api-7c9d-a1
  orders-api-7c9d-b2
  orders-api-7c9d-c3
  orders-api-7c9d-d4
```

All four pods run `orders-api@p204`. In contract testing terms, this is typically **one participant/version deployed into one environment**. Pact Broker does not need a separate Pact participant per pod. Pod names, IPs, replica indices, or node names are not application versions.

If a rolling update begins and some old pods still serve requests:

```text
Environment: production
Participant: orders-api

Old version p204:
  pod-a
  pod-b

New version p205:
  pod-c
  pod-d
```

Now **two application versions** may coexist in one environment. They carry different compatibility semantics and should not be collapsed into a single label like `orders-api@production`. Workflows must know both versions may still receive traffic during transition.

## 2. Deployment Model in Pact Broker

Pact Broker manages Pacts/verifications by participant and application version. Deployment data indicates **which version has been deployed to which environment**. This data supports selecting consumer versions to protect and evaluating whether a candidate can deploy to the target environment.

A conceptual model:

```text
Participant: orders-api
  Version p204
    Verification results:
      checkout-service@c101 -> PASS
      shipping-service@s75 -> PASS
    Deployments:
      staging
      production

  Version p205
    Verification results:
      checkout-service@c102 -> PASS
      shipping-service@s75 -> PASS
    Deployments:
      staging
```

This illustrates relationships, not a fixed API dump. Points to note:

- **Verification result** states that a provider version satisfied a specific Pact/consumer version during a verification run.
- **Deployment record** states that an application version was deployed into an environment.
- **Release record** (if used by the workflow) represents a version distributed per organizational policy; it does not automatically imply deployment in a specific environment.
- **Environment name** distinguishes staging from production or production regions with independent lifecycles.
- **Instance count** does not replace participant/version/environment.

Pact Broker does not probe Kubernetes clusters to infer which pods are running. CI/CD or deployment automation must **record actual state** via supported CLIs/APIs. Recording the wrong version or forgetting undeployment causes compatibility decisions to rely on stale state.

## 3. One Service with Multiple Replicas of the Same Version

Suppose `catalog-api@p300` runs across 12 pods in `production`, all created from the exact same artifact digest:

```text
catalog-api@p300
  production
    replica 1
    replica 2
    ...
    replica 12
```

In this case:

1. Use **one participant name**: `catalog-api`.
2. Use **one application version**: `p300`.
3. Record deployment for `catalog-api@p300` in `production` per organizational workflow.
4. Do not create 12 participant names like `catalog-api-pod-1`, `catalog-api-pod-2`...
5. Do not publish the same Pact under a separate version per replica.
6. If a pod restarts while still running the same version, do not treat it as a new application release.

Pact Broker evaluates compatibility at the **application/version** boundary, not per process instance. Running 12 pods affects load balancing, availability, and rollout capability, yet does not create 12 independent contract sets if they represent a single application version.

### 3.1. When Are Two Instances Truly Two Application Versions?

Do not look solely at image tags or pod names. Determine whether they run **different artifacts/API behaviors**:

| Runtime | Appropriate contract model |
|---|---|
| 12 pods with identical image digest and API config | One participant/version in the environment |
| 6 pods p300 and 6 pods p301 concurrently taking traffic | Two active versions in the same environment |
| Two pods with same code version yet different routing config and different contract behavior | Review version/configuration identity and separate deployment boundaries if needed |
| Two logically distinct applications sharing one codebase | Two participants if lifecycles/contract interfaces are independent |
| Pod runs a different sidecar proxy version while app API contract is unchanged | Sidecars are usually not Pact participants; test proxy/transport separately if impacted |

If runtime configuration alters API behavior by tenant/region/feature flag, identical code version alone may not fully describe compatibility. Decide **which features/configurations are part of the contract** and test important profiles rather than cloning participants per pod.

## 4. One Environment with Multiple Application Instances and Services

An environment like `production` typically contains many participants:

```mermaid
flowchart TD
    E["Environment: production"]
    E --> C["checkout-service@c101"]
    E --> O["orders-api@p204"]
    E --> P["payments-api@p88"]
    E --> S["shipping-service@s75"]
    C --> O
    C --> P
    O --> S
```

Each application has **its own version** and deployment record, even when sharing a cluster, namespace, or cloud account. Pact Broker uses Pact/verification relationships across participants to support compatibility evaluation.

Example status table:

| Participant | Version in production | Illustrative replicas | Relationships to protect |
|---|---:|---:|---|
| `checkout-service` | `c101` | 8 | Calls orders-api and payments-api |
| `orders-api` | `p204` | 6 | Called by checkout; emits messages to shipping |
| `payments-api` | `p88` | 4 | Called by checkout |
| `shipping-service` | `s75` | 5 | Consumes messages from orders-api |

When deploying `orders-api@p205`, the question is not just “did checkout's feature Pact PASS?”. You must protect **consumer versions deployed in production** and other consumers per policy. If p205 drops a field `checkout-service@c101` uses, provider deployment can break production even if another consumer candidate's Pact passed.

## 5. Multiple Shared Environments: Staging Is Not Production

The same participant version may be deployed across multiple environments:

```text
checkout-service@c101
  -> dev
  -> integration
  -> staging
  -> production
```

A deployment record in `staging` only states that `c101` was deployed to staging. It **does not prove** that version is running in production. Likewise, a passing Pact verification never creates a deployment record for any environment automatically.

| Environment | Question to answer | Example |
|---|---|---|
| `dev` | Can teams integrate quickly on candidate versions? | Checkout feature c102 with catalog feature p205 |
| `integration` | Are service versions in the integration stack compatible? | Orders p205 + shipping s76 |
| `staging` | Is the release candidate deployed to staging compatible with staging participants? | Catalog p205 + checkout c102 |
| `production` | Which versions actually run and interact with the candidate? | Catalog p204 + checkout c101 |
| `production-eu` | Does the EU region have a separate deployment lifecycle? | Catalog p205 + checkout c102 |
| `production-us` | Might the US region be running a different version? | Catalog p204 + checkout c101 |

If staging and production share a Pact Broker, maintain **distinct, stable environment names**. Never name everything `live` or `default` just to shorten CLI commands: data will lose where versions are actually deployed.

### 5.1. An Environment Is an Operational Boundary, Not Necessarily a Cluster

One environment may span multiple Kubernetes clusters or regions if the organization deploys and releases them as **one logical unit**. Conversely, a single cluster may host both staging and production with completely independent deploy policies.

Selection rules:

- Use **one environment** when instances/regions release, roll back, and evaluate compatibility as a single unit.
- Use **separate environments** when they have independent deployment lifecycles, different serving versions, or need separate `can-i-deploy` decisions.
- Do not create an environment per pod, node, or pipeline run.
- Do not merge two environments merely because they share a cluster.
- Use stable names such as `staging`, `production`, `production-eu`, `production-us`, and reuse them consistently across all pipelines.

### 5.2. Shared Staging Holds Versions from Multiple Branches

An integration/staging environment might hold:

```text
checkout-service@c102 (feature branch)
catalog-api@p205 (main candidate)
orders-api@p204 (release)
payments-api@p89 (hotfix)
```

This is not necessarily a uniform release set. To keep it controlled:

1. Record the actual version of **each participant** deployed.
2. Before replacing a service, evaluate the candidate version against related active participants in that environment.
3. Post-deploy, record the new version.
4. When the old version stops serving, update undeployment status.
5. If the environment is reset or torn down, do not leave stale deployment records as if still running.

A shared staging environment should never share one generic version label like `staging-latest` across all services. Each participant has its own application version.

## 6. Multiple Versions of the Same Participant Active Simultaneously

This occurs during rolling updates, blue-green, or canaries. For instance, `orders-api@p204` and `orders-api@p205` may both receive traffic for a period.

```mermaid
flowchart TD
    U["Traffic router / load balancer"]
    U --> A["orders-api@p204 (old)"]
    U --> B["orders-api@p205 (new)"]
    A --> C["Database / dependencies"]
    B --> C
    D["Pact Broker environment: production"]
    D -.-> A
    D -.-> B
```

During overlap, a consumer may be routed randomly to either p204 or p205. If p205 changed responses in a way p204 does not support, a Pact verification PASS for p205 **does not guarantee all requests during rollout are compatible**.

### 6.1. Rolling Update

A rollout may progress as:

| Phase | Versions receiving traffic | Deployment management action |
|---|---|---|
| Pre-rollout | p204 | p204 is the active version |
| Rollout starts | p204 + p205 | Policy must reflect both versions may serve requests |
| Transitioning | p204 + p205 | Maintain consumer compatibility evidence with both |
| Complete | p205 | After p204 drains/stops serving, clear active status of p204 |
| Rollback | p204 re-enabled | Re-record actual state matching rollback version |

If your organization's Pact Broker/workflow supports recording multiple application versions concurrently deployed in one environment, record all serving versions during overlap. If your tool version or operational model cannot directly express concurrency, **do not pretend only p205 exists**: use additional release gates or appropriate environment/rollout modeling to verify compatibility with both p204 and p205 until the old version stops receiving traffic.

### 6.2. Blue-Green Deployment

In blue-green, two deployment slots might hold:

```text
Blue:  orders-api@p204 (currently serving)
Green: orders-api@p205 (candidate)
```

If green is spun up solely for smoke testing and takes no production traffic yet, teams must decide by convention whether it belongs to `staging`/candidate environment or counts as a production deployment. When switching traffic, update deployment records at **the moment the app genuinely becomes active**. If both can receive traffic during cutover, protect consumers against both.

Never record p205 in production the instant an image is pulled or pod created if it has not entered production scope per organizational environment definition. Conversely, never wait until all traffic switches before checking compatibility; the gate must run before starting the switch.

### 6.3. Canary Deployment

Canary might direct 5% traffic to p205 and 95% to p204. A small percentage does not eliminate compatibility risk: a consumer request routed to p205 still needs a valid response.

In canary:

- Verify p205 against Pacts of active consumer versions.
- While p204 still takes traffic, continue protecting consumers compatible with p204.
- When recording the environment, reflect **both serving versions** if supported by your Broker/workflow model.
- Monitor metrics/rollbacks independently of Pact; Pact does not measure latency/error rate.
- If canary rolls back, update deployment records so p205 is no longer treated as serving production once stopped.

## 7. Multiple Production Environments or Multiple Regions

An organization may deploy the same service to multiple regions:

```text
orders-api@p204
  production-eu: p204
  production-us: p203
  production-apac: p204
```

Share participant `orders-api` because it remains one logical application; however, **deployment environments** differ if each region has independent releases/rollbacks. When preparing to deploy p205 to `production-us`, `can-i-deploy` must evaluate that environment, not infer from staging or production-eu results.

| Scenario | Suggested environment modeling |
|---|---|
| Three regions always roll out one version and roll back together | Can treat as one logical `production` |
| EU and US have separate release schedules/consumer versions | Separate `production-eu` and `production-us` |
| A service has independent tenant-specific releases | Consider environment/rollout boundaries per real independence |
| Multiple active-active clusters on a unified release train | Can be one logical environment if release policy is unified |
| Blue/green clusters are merely internal slots | Not necessarily separate Pact environments; define by traffic and release policy |

**Never clone participant names by region** if the logical interface and application lifecycle remain unified. Separate environments to express deployment location—do not invent fake participants like `orders-api-eu`/`orders-api-us` unless they are truly distinct logical applications with independent contract lifecycles.

## 8. Selecting the Right Versions to Evaluate Pre-Deploy

When a provider candidate deploys, consumer versions to protect are typically those **deployed/released** in the target environment. When a consumer candidate deploys, evaluate provider versions deployed in that environment.

Production example:

| Consumer | Version | Provider | Version |
|---|---|---|---|
| `checkout-service` | c101 | `orders-api` | p204 |
| `shipping-service` | s75 | `orders-api` | p204 |
| `billing-service` | b38 | `payments-api` | q88 |

Provider candidate `orders-api@p205` must stay compatible with active checkout c101 and shipping s75. Verifying only checkout c102 on a feature branch could still allow p205 to break shipping s75.

Consumer candidate `checkout-service@c102` wanting to deploy to production must be compatible with `orders-api@p204` and other provider dependencies deployed there. If p205 exists only in staging, never use a verification PASS against p205 to conclude c102 is compatible with production p204.

### 8.1. Provider Candidates and Consumer Candidates Have Two Perspectives

| Candidate | Release gate question |
|---|---|
| New provider version | Which consumer versions run in the target environment, and are they still satisfied by the new provider? |
| New consumer version | Which provider versions run in the target environment, and can the new consumer call/read them? |
| Service acting as both consumer and provider | Must evaluate both upstream and downstream relationships of that participant |
| Multi-service release train | Evaluate candidate versions per participant and the exact version set rolling out together |

A service like `orders-api` can simultaneously be a provider to `checkout-service` and a consumer of `inventory-api`. Deploying p205 requires examining both Pacts orders provides and Pacts orders consumes. Never look at only one side of a participant.

## 9. Recording Deployment and Undeployment

After deployment genuinely succeeds, the pipeline can record:

```bash
pact-broker record-deployment \
  --pacticipant orders-api \
  --version "$ORDERS_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

This example requires Pact Broker CLI and flags matching your installed version. `ORDERS_VERSION` must be the application version actually deployed, not a branch name, pod name, or consumer version. Token must come from a CI secret store.

When an old version is no longer deployed, a workflow may use the corresponding undeployment command, e.g.:

```bash
pact-broker record-undeployment \
  --pacticipant orders-api \
  --version "$OLD_ORDERS_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Syntax/availability of `record-undeployment` depends on CLI/Broker version; check your pinned toolchain. Operational intent is **removing a version from the environment once no longer deployed**. Never run undeployment for p204 if some p204 pods can still receive traffic.

### 9.1. Recording Timing

| Moment | What should be done? | Why |
|---|---|---|
| Pre-deploy | Run `can-i-deploy` for candidate/environment | Assess compatibility before altering the environment |
| Deployment started yet unconfirmed | Do not record deployment as finished solely from launch command | Actual state not yet confirmed |
| Candidate begins taking traffic | Record per active-deployment policy while retaining old version if still active | Broker must reflect rollout overlap |
| Rollout complete and old version drained | Record candidate; remove old deployment once inactive | Avoid stale data skewing selection |
| Rollback succeeded | Re-record actual serving version and remove stopped candidate | Broker must match runtime state |
| Scaling replicas of same version | No new application version needed | Replica count does not change contract identity |

### 9.2. Idempotency and Retries in Deployment Pipelines

Deployment controllers may retry a step after timeout even though the Broker already received the earlier request. Pipelines must handle this safely:

- Use exact participant/version/environment on every record call.
- If CLI reports an error, check Broker state before inventing a fake version to “dodge” a conflict.
- Never attach the same version to differing Pact contents.
- Record deployment after confirming rollout success.
- Record rollbacks/undeployments consistently.

If a deployment step runs twice, final state must reflect **one deployed version**, not a cluster of artificial participants/versions.

## 10. Using `can-i-deploy` with Multiple Environments

Example query before deploying `orders-api@p205` to production:

```bash
pact-broker can-i-deploy \
  --pacticipant orders-api \
  --version "$ORDERS_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

For staging:

```bash
pact-broker can-i-deploy \
  --pacticipant orders-api \
  --version "$ORDERS_VERSION" \
  --to-environment staging \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

These are two distinct questions. A candidate may be allowed into staging yet blocked in production because production has older incompatible consumer versions. Conversely, production might already run a new provider while staging lags on an older provider due to environment version drift.

Never hardcode `ENV=production` across all pipelines if the same build promotes through multiple environments. Every gate must know **the exact target environment**.

### 10.1. Multiple Regions and `can-i-deploy` Commands

If EU/US are independent environments, query separately:

```bash
pact-broker can-i-deploy --pacticipant orders-api --version "$ORDERS_VERSION" --to-environment production-eu
pact-broker can-i-deploy --pacticipant orders-api --version "$ORDERS_VERSION" --to-environment production-us
```

The two lines above omit authentication/URL for readability; real pipelines must supply full configuration. If a candidate deploys only to EU, do not draw conclusions for US. However, if the same release train deploys to both regions, both gates must pass before declaring release completion.

## 11. Shared Environments and Multiple Services Changing Simultaneously

A staging environment might hold candidates from multiple teams:

```text
staging:
  checkout-service@c102
  catalog-api@p205
  orders-api@p205
  payments-api@q89
  shipping-service@s76
```

These versions may originate from different branches/builds. One service change can affect multiple participant compatibilities. For example, `orders-api@p205` both adds a new message field and alters an HTTP response; it must check HTTP API consumers and relevant message consumers.

### 11.1. Release Matrix for Shared Staging

A release coordination table may look like:

| Participant candidate | Version | Environment | Relationships to gate |
|---|---|---|---|
| `checkout-service` | c102 | staging | Providers catalog, orders, payments |
| `catalog-api` | p205 | staging | Consumers checkout, search |
| `orders-api` | p205 | staging | Consumer checkout; message consumer shipping |
| `payments-api` | q89 | staging | Consumers checkout, billing |
| `shipping-service` | s76 | staging | Message provider orders-api |

This table is an **internal coordination tool**, not a replacement for Broker records. Each application must publish/verify Pacts with its exact participant/version and record its own deployment.

### 11.2. Do Not Concurrently Deploy Candidates Without Safe Ordering

If checkout c102 requires a new field from catalog p205, staging must ensure catalog p205 is present first or both candidates deploy under a rollback-capable strategy. Pact compatibility detects interface mismatches, yet does not schedule deploys, run database migrations, or resolve race conditions between pipelines.

Define dependency order:

1. Provider expands backward-compatibly.
2. Provider candidate is verified and deployed.
3. Consumer candidate is gated against actual provider version in staging/production.
4. Consumer deploys.
5. Once no old consumers remain, consider dropping old behavior.

If a breaking change is unavoidable, use versioned endpoints/message schemas or a controlled coordinated release plan.

## 12. Ephemeral Environments, Preview Deployments, and Branch Environments

A PR may spin up a temporary environment:

```text
pr-482:
  checkout-service@c102
  catalog-api@p205
  orders-api@p205
```

Not every ephemeral environment needs permanent registration in Pact Broker. Choose by goal:

- If the temporary environment runs integration/preview tests with an independent lifecycle and needs `can-i-deploy` on exact versions there, register a dedicated environment name or use environment mechanisms supported by your Broker version.
- If it is merely an ephemeral test namespace torn down after minutes, retain verification results and CI artifacts without creating a persistent deployment environment, provided release policy does not need to query it.
- If creating per-PR environments, clean up records when previews tear down; otherwise the Broker may think versions remain deployed.
- Never reuse a single fixed ephemeral name across concurrent PRs with different versions and independent lifecycles.

### 12.1. Environment Names Should Be Stable and Meaningful

A convention could be:

```text
development
integration
staging
production
production-eu
production-us
preview-pr-482
```

These are examples; organizations choose names per release policy. Avoid:

- Mixing `prod-current` and `production` for the same environment.
- Creating a new environment on every build that is never cleaned up.
- Using a Git branch as an environment even though it is a source control concept.
- Merging staging and production because they share one Kubernetes cluster.
- Embedding environments in participant names, e.g., `orders-api-staging`.

## 13. Blue-Green, Canary, and Mixed-Version Compatibility

A crucial point when multiple application instances serve concurrently is that **consumers cannot choose which version they hit**. Load balancers, service meshes, or gateways may route requests to any instance.

### 13.1. Compatibility During Rolling Update

When p204 and p205 serve concurrently, every consumer version routed to both must be compatible with **both p204 and p205** during overlap. Expressed as:

```text
Consumer c101
  -> can receive response from orders-api p204
  -> can receive response from orders-api p205

Compatibility required during overlap:
  c101 <-> p204 = PASS
  c101 <-> p205 = PASS
```

If p205 removes a field c101 needs, verifying c101 against p205 FAILs; meanwhile, if p204 does not know a new field consumer c102 requires, c102 should not roll out before all traffic reaches providers supporting it or the consumer implements compatible fallback.

### 13.2. Expand–Contract Avoids Compatibility Gaps

To roll out a response change:

1. **Expand provider:** add the new field, keep the old field.
2. Verify provider against old and new consumer versions.
3. Deploy new provider, preserving compatibility with old consumers.
4. Deploy new consumer reading the new field.
5. Monitor and wait for all old consumers to stop using the old field.
6. **Contract:** remove the old field in a separate provider release once gates prove no consumer requires it.

Pact Broker deployment records identify active consumer versions; they do not automatically discover unmanaged external consumers or unregistered clients. Ensure all production consumers are tracked in the Broker.

## 14. Rollback and Environment State

Rollback is not merely rerunning an old image; it changes **active versions** and thus alters compatibility data the Broker relies on.

Suppose:

```text
Before deploy:
  orders-api@p204 active in production

After canary:
  orders-api@p204 + orders-api@p205 active

After rollback:
  orders-api@p204 active
  orders-api@p205 stopped
```

Post-rollback steps:

1. Verify p205 genuinely stopped receiving traffic.
2. Retain/restore p204's deployment record.
3. Remove p205's record from production once no longer deployed per policy.
4. Confirm the Broker accurately reflects active versions.
5. Re-evaluate upcoming consumer/provider deployment candidates.

Never remove p205 if another region/cluster still runs it. If rollback occurred only in EU while US remains on p205, update only the corresponding environment rather than removing records for that participant/version everywhere.

## 15. Shared Databases, Schema Migrations, and Limits of Contract Deployment

Pact contract testing checks **application-to-application interfaces**, not database schemas or rollout strategies. When multiple application versions run concurrently, database migrations introduce a parallel risk:

- p204 expects column `old_status`.
- p205 switches to `order_state`.
- Rolling update makes both access one database simultaneously.
- Pact HTTP contracts might still PASS if API mapping hides differences, yet migration can crash one version.

Apply expand–contract to databases:

1. Add new schema readable by the old version.
2. Deploy code supporting both old/new schemas.
3. Migrate data.
4. Shift all traffic.
5. Once the old version stops running, drop the old schema.

Pact can complement API behavior testing across those phases, yet **does not replace migration tests, database compatibility tests, or operational rollout checks**.

## 16. CI/CD Template for Multiple Instances and Environments

A deployment pipeline can be structured into:

```text
A. Build & verify
   1. Build artifact, assign immutable application version.
   2. Run consumer Pact tests (if this app consumes providers).
   3. Publish consumer Pact.
   4. Run provider Pact verification (if this app provides contracts).
   5. Publish verification results for this provider version.

B. Pre-deployment gate
   6. Identify target environment.
   7. Query can-i-deploy for candidate participant/version/environment.
   8. Confirm rollout plan and old versions that will remain active.

C. Deploy
   9. Roll out artifact to instances.
  10. Observe health and routing.
  11. When version is actually deployed/serving, record-deployment.

D. Transition / cleanup
  12. During overlap, keep records for versions still active where supported.
  13. After old version is drained, record-undeployment.
  14. On rollback, restore records to match actual state.
```

This is an architectural sequence, not a directly executable deploy script. In Kubernetes, deployment controllers/Helm/Argo CD/Spinnaker or custom pipelines can implement these steps. What matters is that **Broker state updates from actual deployment outcomes**, not pipeline intent.

### 16.1. Command Template for One Environment

```bash
pact-broker can-i-deploy \
  --pacticipant orders-api \
  --version "$ORDERS_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"

# Run only after rollout genuinely succeeds:
pact-broker record-deployment \
  --pacticipant orders-api \
  --version "$ORDERS_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Check syntax and options against your Pact Broker CLI version. Never call `record-deployment` before the gate or before rollout succeeds.

### 16.2. Command Template for Staging Then Production

```bash
pact-broker can-i-deploy --pacticipant orders-api --version "$ORDERS_VERSION" --to-environment staging
# Deploy staging, verify rollout, then record staging.

pact-broker can-i-deploy --pacticipant orders-api --version "$ORDERS_VERSION" --to-environment production
# Deploy production, verify rollout, then record production.
```

Commands are abbreviated to illustrate that **each environment is a separate decision**; real pipelines need URLs/tokens and error handling. Never use a staging PASS to justify skipping the production gate.

## 17. Common Mistakes When Modeling Multiple Instances/Environments

| Symptom | Common cause | Resolution |
|---|---|---|
| Broker shows dozens of versions for one service | Pod name/replica ID used as application version | Use one immutable build version shared across replicas of the same artifact |
| Production `can-i-deploy` blocks despite staging PASS | Production has different consumer/provider versions than staging | Check exact target environment and deployed versions |
| `can-i-deploy` PASSes yet an old pod returns API errors | Recorded only new candidate, dropped old still-serving version | Reflect mixed-version overlap and check both |
| Provider candidate verifies only one consumer | Selectors omit other deployed consumers | Select deployed/released consumer versions per policy |
| Broker still thinks old version runs after rollout | Missing undeployment/cleanup record | Remove record once version genuinely stops serving |
| Broker unaware of rolled-back version | Deployment state un-updated post-rollback | Re-record actual version and remove stopped candidate |
| Staging and production mixed | Shared environment name | Standardize stable environment names |
| Two regions run different versions yet `can-i-deploy` treats them as one | Merged environments despite independent releases | Separate environments along release boundaries |
| Every PR leaves behind permanent environments | Preview records not cleaned up | Attach lifecycle cleanup to teardown |
| Multiple pods with different config share one version and mismatch | Application version omits contract-affecting configuration | Include config/feature profile in build/deployment identity or test separately |
| `record-deployment` called before rollout finishes | Pipeline updates Broker too early | Record only after confirming rollout success |
| Broker token appears in logs | Printed command/env directly | Mask secrets, never log credentials |
| Blue-green candidate treated as active production pre-switch | Unclear deployed vs serving definition | Lock down deployed vs serving policy and record consistently |
| Rolling back one region wipes records system-wide | Overly broad merged environment | Separate regions when rollback/release are independent |
| Shared staging yields non-reproducible results | Teams swap versions simultaneously | Pin versions, record every deploy, gate on candidate sets |

## 18. Exercise: Reading Broker State Before Rollout

### Scenario A — Multiple replicas of the same version

```text
Environment: production
orders-api:
  8 pods running p204
Broker records:
  orders-api@p204 -> production
```

**Conclusion:** valid state if all eight pods run the exact same artifact/version with no other version serving. No need for eight pod-specific deployment records.

### Scenario B — Rolling update still has two versions

```text
Environment: production
orders-api:
  4 pods p204
  4 pods p205
Traffic can route to both
Broker records:
  orders-api@p205 -> production
```

**Conclusion:** Broker records currently miss p204 if p204 can still receive traffic. Consumers must be protected against both versions during overlap. Update workflow/model to reflect the mixed state; do not drop p204 early.

### Scenario C — Staging PASS, production UNKNOWN

```text
orders-api@p205:
  staging: deployed
  production: not deployed

can-i-deploy p205 -> staging: PASS
can-i-deploy p205 -> production: UNKNOWN
```

**Conclusion:** never substitute staging PASS for production. UNKNOWN means missing or insufficient evidence per Broker data/policy; verify and gate the exact target environment.

### Scenario D — Same service across two regions

```text
orders-api@p204 -> production-eu
orders-api@p203 -> production-us
Candidate p205 is intended for production-us only
```

**Conclusion:** evaluate `p205` against `production-us`. Never remove or overwrite `production-eu` records while EU still runs p204.

### Scenario E — Rollback after canary

```text
Before canary:
  p204 active

Canary:
  p204 + p205 receive traffic

Rollback complete:
  only p204 receives traffic
Broker still records:
  p204 + p205
```

**Conclusion:** once confirmed p205 is no longer deployed/serving, update undeployment for the environment. Otherwise, future decisions may be skewed by an inactive version.

### Scenario F — Provider changes schema while old consumer runs

```text
checkout-service@c101 -> requires order.total.currency
orders-api@p205 -> removed order.total.currency
production:
  checkout c101 active
  orders p204 active
Candidate: deploy p205
```

**Conclusion:** provider candidate must not deploy if it breaks running consumer c101. Preserve the field, migrate the consumer first, or introduce a new API version per plan. p205 being compatible with a different consumer feature is insufficient.

## 19. Checklist for Operating Pact Broker Across Multiple Instances and Environments

- [ ] Participant names represent logical applications, free of pod, replica, or environment suffixes.
- [ ] Application versions are immutable build/artifact identities; replicas of the same build share one version.
- [ ] If multiple versions serve traffic simultaneously, release policy tracks and represents all active versions.
- [ ] Old version deployment records are never removed before traffic drains.
- [ ] Environment names are stable, separating staging/production and regions with independent lifecycles.
- [ ] Multiple services in the same environment have separate deployment records by participant/version.
- [ ] A version in staging is never treated as deployed in production.
- [ ] Provider candidates are verified against consumer versions deployed/released in the target environment.
- [ ] Consumer candidates are verified against provider versions deployed in the target environment.
- [ ] Services acting as both consumer and provider are evaluated on both sides of their relationships.
- [ ] Pacts/verification results are published under the exact application version.
- [ ] `can-i-deploy` is called with exact participant, candidate version, and target environment.
- [ ] `record-deployment` executes only after deployment genuinely succeeds.
- [ ] `record-undeployment` executes only when the version genuinely stops being deployed/served per policy.
- [ ] Rollbacks update Broker state for the reverted version and stopped candidate.
- [ ] Blue-green/canary/rolling updates include a mixed-version compatibility policy.
- [ ] Shared staging records each participant/version individually rather than using one shared label.
- [ ] Preview environments clean up on teardown to prevent stale deployment records.
- [ ] Multi-region setups use separate environments when releases/rollbacks are independent.
- [ ] Broker is not treated as an auto-discovery pod scanner; deployment automation owns updating records.
- [ ] Credentials live in secret stores and never appear in logs.
- [ ] Database migrations, routing, health, latency, and rollout mechanics have dedicated tests outside Pact.

## Conclusion

Managing multiple application instances or shared environments requires keeping three axes straight: **logical application (participant), concrete build (application version), and deployment target (environment)**. Multiple pods running one version are usually one deployment identity; multiple versions serving traffic during rolling/blue-green/canary rollouts must be accounted for in compatibility policy; a version in staging does not represent production; and multiple services in one environment still keep distinct version/deployment records.

Pact Broker supports sound decisions only when CI/CD records **actual deployment state**. Gate candidates with `can-i-deploy` pre-rollout, call `record-deployment` after deployment succeeds, keep old versions recorded while they serve, and update undeployment/rollback when state changes. When environment names reflect release boundaries, application versions stay immutable, and all active versions are accounted for, Java/Spring teams can deploy across many instances/regions concurrently while controlling breaking changes at service boundaries.

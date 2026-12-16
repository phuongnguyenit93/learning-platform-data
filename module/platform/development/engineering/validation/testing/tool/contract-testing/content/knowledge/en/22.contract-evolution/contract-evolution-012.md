# Retiring a Contract After Verifying Old Consumers Stopped Using It

## 1. Why Verify Before Retiring?

Suppose `inventory-service` provides endpoint `GET /v1/inventory/{sku}` returning:

~~~json
{
  "sku": "SKU-42",
  "quantity": 5,
  "available": true
}
~~~

The provider wants to remove `available` and move to `reservable`. Consumer `order-service` has already been updated to use the new field. Yet `mobile-api`, a weekly batch job, or a partner integration may still read `available`.

If the provider removes the field as soon as one new consumer succeeds, older clients can suffer runtime failures. **One migrated consumer does not prove all consumers have stopped using the old contract.**

Pact Broker helps trace consumer/provider versions, verifications, and deployment records. Before retiring behavior, teams must combine this data with system inventories and runtime evidence to confirm no active consumers still depend on the legacy behavior.

A safe workflow consists of:

1. Identify the exact endpoint, field, or behavior to retire.
2. List every consumer, owner, and environment that might use it.
3. Migrate consumers, deploy new versions, and confirm old versions have stopped.
4. Check real traffic, batch schedules, retry queues, and external clients.
5. Verify the provider candidate is compatible with all consumer versions that must remain supported.
6. Only then remove the old behavior, monitor, and retain a rollback plan.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, these steps tie together Pact JVM, Pact Broker, Spring Cloud Contract, and CI/CD to catch integration-breaking changes across independently released Java/Spring services.

## 2. Distinguishing Consumer Migration, Retiring Behavior, and Deleting History

Three activities are often confused:

| Activity | What actually changes | Example |
|---|---|---|
| **Migrate consumer** | Client is updated to use new API/behavior | `order-service` stops reading `available` |
| **Retire behavior** | Provider stops committing to provide old behavior | Remove `available` from response |
| **Delete/archive history** | Pact/version/verification data handled per retention policy | Archive audit records then prune expired data |

A consumer migrated in source code may not be deployed yet. A newly deployed consumer version does not mean all old instances have drained. Even when a provider removes behavior, old Pacts do not need to be deleted from the Broker.

Keeping contract and verification history helps:

- Investigate incidents from previously running versions.
- Explain why a release gate previously passed or failed.
- Trace consumer/provider version relationships.
- Support rollbacks or restoring legacy environments.
- Satisfy audit and retention policies.

**Retiring behavior is an API change; pruning historical data is a separate data-governance decision.**

## 3. What Evidence Shows Old Consumers Stopped Using It?

No single signal is always sufficient. Combine source/version control, Pact Broker, deployment systems, and runtime telemetry.

| Evidence source | What can it confirm? | Limitations |
|---|---|---|
| New consumer Pact | Current code no longer describes old interaction in new pact | Does not prove the new version is deployed |
| Git merge/release | Migration change reached main/release branch | Does not prove old instances stopped |
| Broker deployment records | Which consumer versions are recorded as deployed in an environment | Reliable only if pipelines record consistently |
| Broker release records/selectors | Which versions are marked released per workflow | Does not prove runtime traffic stopped |
| API gateway/access logs | Whether requests still hit the old endpoint and who sent them | Needs caller identification; low traffic does not prove retirement |
| Consumer/service inventory | Which apps, batches, partners, or clients depend on the API | May miss external clients |
| Owner confirmation | Owning team confirms migration/decommission | Must cross-check deployments and telemetry |
| Support window | End of allowed lifetime for old clients | Must align with real product lifecycle |

**Pact Broker does not observe live production traffic on its own.** If a client does not publish Pacts, fails to record deployments, or sits outside the organization like a mobile app or partner, the Broker may not know that client exists.

Therefore, concluding "no consumers remain" must rest on a verified inventory and corresponding operational data—never infer it merely because a selector returned zero pacts.

## 4. Example: Retiring a Response Field

Provider currently returns:

~~~json
{
  "sku": "SKU-42",
  "quantity": 5,
  "available": true
}
~~~

New behavior:

~~~json
{
  "sku": "SKU-42",
  "quantity": 5,
  "reservable": true
}
~~~

Consumer inventory:

| Consumer | Behavior in use | Migration status |
|---|---|---|
| `order-service` | Reads `available` | Code updated, deployment needs verification |
| `mobile-api` | Reads `available` | Rolling out new release |
| `warehouse-batch` | Reads `available` | Owner and run schedule unknown |
| `partner-portal` | Calls old API | External client with separate support schedule |

Completing `order-service` deployment is not enough for the provider to drop `available`. Mobile, batch, and partner portal must be addressed, and every relevant environment verified.

A seemingly small change can still break consumers: removing an optional field can fail strict deserializers; changing number types, enums, nullability, status codes, or headers can also break clients. **Every behavior consumers depended on must be evaluated.**

## 5. Step 1 — Define the Exact Retirement Scope

Explicitly document:

- Which endpoint/path and HTTP method?
- Which request parameters and headers?
- Which response status, headers, and fields?
- Any authentication scopes or error behaviors?
- Which provider versions supply the behavior?
- Will the change remove one field, one response variant, or the entire endpoint?

Example:

~~~text
Provider: inventory-service
Old behavior:
  GET /v1/inventory/{sku}
  response field: available (boolean)

New behavior:
  GET /v2/inventory/{sku}
  response field: reservable (boolean)

Retirement target:
  Stop supporting field available on v1,
  then retire endpoint v1 on a separate schedule.
~~~

A concrete scope prevents vague conclusions like "the old API is unused." An endpoint may still be needed by consumer A while only one field is being replaced for consumer B.

### Separate Retiring a Field from Retiring an Endpoint

Where possible, stage milestones:

1. Stop writing new consumer code depending on old behavior.
2. Publish new behavior and preserve compatibility during transition.
3. Migrate existing consumers.
4. Confirm zero consumers still need the old field/endpoint.
5. Remove the old behavior in the provider.
6. Retire the old endpoint after all consumers have moved.

You do not need to tear down an entire API version just because one field became obsolete.

## 6. Step 2 — Build a Consumer and Environment Inventory

The consumer list must include:

- Internal microservices.
- Web, mobile, and desktop applications.
- Batch jobs, scheduled jobs, workers, and data pipelines.
- Tenant/region-specific consumers.
- External partners, vendors, and clients.
- Admin tools, operational scripts, and integrations outside application repositories.

For each consumer, record:

| Field | Question |
|---|---|
| Consumer name | Who calls the provider? |
| Owner | Which team is responsible? |
| Version in use | Which build/version is running? |
| Environment/region | Where is it running? |
| Contract dependency | Which endpoint/field/behavior does it rely on? |
| Migration target | Which version removed the old dependency? |
| Deployment state | Has the new build rolled out and old build drained? |
| Runtime evidence | When was the last old request observed? |
| Rollback window | How long might it revert to the old version? |
| External deadline | Is there a partner support deadline or sign-off? |

Never use Git branch names as proof of running consumers. Merged or deleted branches do not prove the corresponding version left production.

## 7. Step 3 — Identify Deployed Consumer Versions in the Broker

Pact Broker stores version and deployment records when pipelines publish properly. Before retiring behavior, identify consumer versions still recorded as deployed in every relevant environment.

For example:

~~~text
Environment: production
  order-service: C119
  mobile-api: M44
  warehouse-batch: B18

Environment: staging
  order-service: C120
  mobile-api: M45
  warehouse-batch: B19
~~~

If the provider wants to drop `available`, check whether the pacts for `C119`, `M44`, and `B18` still depend on it. `C120`/`M45`/`B19` may have migrated, yet they do not replace older versions still deployed in production.

Selectors like `deployedOrReleased` are helpful in provider verification to pick consumer versions meaningful to the release workflow. However, selectors only select recorded data; they do not guarantee deployment records are complete or accurate.

### Do Not Look Only at the Latest Pact on Main

~~~text
order-service:
  C119, branch main, deployed production
  C120, branch main, newly published, not deployed
~~~

Looking only at the latest pact on `main`, the team sees `C120` dropped `available` and concludes old behavior is unused. Production still runs `C119` and continues needing the old field.

**Deployed consumers matter more than the newest published consumer** when evaluating retiring provider behavior.

## 8. Step 4 — Ensure Deployment Records Reflect Reality

Deployment records work when updated at the right moments:

- After rolling out a new consumer version successfully, the pipeline records the new version as deployed.
- Once the old version has fully drained/undeployed, the pipeline records undeployment via the Broker workflow.
- If rolling back to an old version, environment state must update back to match reality.

Example recording a new consumer version:

~~~bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$CONSUMER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Once the old version is genuinely no longer deployed, use the undeployment command supported by Pact Broker CLI:

~~~bash
pact-broker record-undeployment \
  --pacticipant order-service \
  --version "$OLD_CONSUMER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

These are structural examples, not executed; verify exact syntax, permissions, and support in your actual CLI/Broker version.

**Never run `record-undeployment` just because the new version built or passed tests.** Record it only after old instances have actually stopped running or serving in the environment per organizational deployment definitions.

### Handle Overlapping Rollouts Carefully

During blue/green, canary, or rolling deployments, old and new versions coexist. While old instances still receive requests, old consumers remain active. Wait for rollout completion, connection draining, and old jobs to stop before marking old versions undeployed.

## 9. Step 5 — Inspect Old Pacts and Identify Dependencies

For each still-active consumer version:

1. Retrieve its exact pact artifact/version.
2. Identify which interactions depend on the behavior scheduled for retirement.
3. Verify whether the new consumer version removed the old dependency.
4. Verify the new provider version still satisfies all consumer versions that must be retained.
5. If a consumer still requires old behavior, keep supporting it or coordinate migration.

For example:

| Consumer pact | Requires `available`? | Deployed version? | Safe to retire field? |
|---|---|---|---|
| `order-service C119` | Yes | Production | No |
| `order-service C120` | No | Staging | Insufficient; must verify production |
| `mobile-api M44` | Yes | Production | No |
| `mobile-api M45` | No | Not deployed | Insufficient |
| `warehouse-batch B18` | Yes | Production | No |

In this example, at least three production versions still depend on the old field. Removing it now breaks compatibility.

### Pacts Are Not a Complete Inventory of Every Client

If `partner-portal` does not publish Pacts or `warehouse-batch` lacks deployment records, the Broker will not list them. Cross-check API gateway/access logs, service catalogs, owner confirmations, and integration docs. **Seeing no pact does not mean zero callers.**

## 10. Step 6 — Verify Provider Against Retained Consumer Contracts

After migration, the provider must run verification against consumer contracts that still require support.

Example Pact JVM/JUnit 5 with Spring Boot:

~~~java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 exists with five units")
    void availableSku() {
        fixture.replaceSku("SKU-42", 5);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

This is an illustrative skeleton requiring project-provided imports, dependencies, Broker URL/auth, selectors, and fixtures. The provider must run against the real Spring implementation and an isolated test database.

Publish verification results tied to the exact provider version. A PASS on `P50` does not prove `P49` is compatible; a PASS against consumer `C120` does not prove consumer `C119` is supported.

Provider CI typically combines:

- Main branch contracts to track steady development.
- Deployed/released consumer versions to protect active clients.
- Matching branch or WIP contracts for early feedback on in-progress changes.

When retiring behavior, the priority is **deployed/released consumer versions and clients that must genuinely stay supported**, not just the latest pact.

## 11. Step 7 — Run can-i-deploy on the Provider Candidate Before Removal

Suppose the provider creates version `P50` removing `available`. Before promoting `P50` to production, ask the Broker whether `P50` is compatible with consumer versions recorded active in production:

~~~bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version "$PROVIDER_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

This is the **provider deployment gate**:

- Pacticipant is provider `inventory-service`.
- Version is `P50`, the exact build to be deployed.
- Environment is `production`.
- The Broker evaluates relevant consumer versions recorded in the environment and corresponding verification evidence.

If `C119` or `M44` remains deployed in production and requires `available`, `P50` should not be considered compatible. The gate should block rollout per policy.

When the gate FAILS or lacks data:

1. Identify which consumer version still depends on old behavior.
2. Inspect deployment records and corresponding pacts.
3. Migrate the consumer or keep supporting the old behavior.
4. Re-run provider verification on `P50` after fixes.
5. Re-query the gate once fresh evidence exists.

**Never bypass a FAIL by deleting pacts or falsely marking consumers undeployed.** That hides risk without stopping clients from calling the API.

## 12. Step 8 — Deploy Provider and Record Deployment

Once `P50` passes the gate:

1. Deploy the exact `P50` artifact.
2. Complete rollout, health checks, and draining.
3. Confirm the old endpoint/field has stopped being served as planned.
4. After rollout succeeds, record the provider deployment:

~~~bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version "$PROVIDER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Command is illustrative; configuration must match your CLI/Broker version. A gate PASS is permission to deploy, not a deployment record. Record `P50` only after it has actually rolled out successfully.

If the new provider partially deploys and rolls back, do not leave the Broker believing `P50` is running if traffic reverted to `P49`. Deployment metadata must reflect reality.

## 13. Runtime Evidence Outside Pact Broker

The Broker shows published and recorded versions, while runtime systems confirm real requests stopped.

### API Gateway and Access Logs

Monitor:

- Requests to the old path.
- Caller identity/service account/client ID.
- User-agent or client version when identifiable.
- Region, tenant, environment, and timestamp.
- Response statuses and request counts over time.

Do not merely count total requests. If a batch job runs weekly, two days of zero requests do not prove the job retired. Observe across **at least one full run cycle** plus an appropriate safety margin.

### Per-Consumer Metrics

Conceptual metric example:

~~~text
http.server.requests{
  service="inventory-service",
  route="/v1/inventory/{sku}",
  caller="warehouse-batch",
  client_version="B18"
}
~~~

Avoid high-cardinality or sensitive data in labels. The aim is identifying which callers and versions still use old behavior.

### Mobile and External Clients

Mobile apps can remain installed on user devices for a long time without immediate updates. Partner APIs may carry separate SLAs/support terms. You must:

- Define the minimum supported client version.
- Inspect telemetry by client version and active devices.
- Publish deprecation/removal deadlines.
- Notify partners and obtain sign-offs per agreements.
- Provide upgrade/migration paths when old clients expire.

Never apply a "service undeployed" rule to mobile clients if apps remain installed and able to call the API.

## 14. Setting Observation Windows and Exit Criteria

No fixed number of days fits every consumer. Base duration on real lifecycles:

| Consumer type | Factors determining observation window |
|---|---|
| Continuous microservice | Rollout, connection draining, autoscaling, and rollback window |
| Daily/weekly/monthly batch | Must cover the corresponding run cycle |
| Infrequent scheduled job | Run calendar, retries, and catch-up runs |
| Mobile client | Active device window, update policy, and support lifetime |
| Partner/external API | Service contracts, notice schedules, and partner confirmation |
| Data pipeline/replay | Backfills, replay queues, and archived data eligible for reprocessing |

Exit criteria may include:

1. Every known consumer has an identified owner and migration status.
2. All consumer versions relying on old behavior have migrated or confirmed decommission.
3. Old versions are no longer deployed in protected environments.
4. Runtime telemetry shows zero requests in retirement scope over the defined observation window.
5. Batch/scheduled jobs completed full cycles; queues/retries hold no pending old requests.
6. Partner/mobile clients met support conditions or reached end-of-support procedures.
7. The provider candidate removing old behavior passes verification/gates against retained consumer versions.
8. Provider, consumer, and operations owners approve the removal milestone.

Never set a criterion like "zero requests in 24 hours" if the system has weekly jobs or intermittent clients.

## 15. Decommissioning Old Consumers and Updating Broker Records

When an old consumer genuinely stops:

1. Confirm migration/decommission is complete.
2. Verify no old instances, jobs, workers, or clients remain active.
3. Record undeployment for the old version in every relevant environment via supported Broker/CLI workflows.
4. Keep deployment records of the new version.
5. Re-check the consumer version set that provider release gates evaluate against.

For example:

~~~text
Before migration:
  production:
    order-service C119
    mobile-api M44

After migration and rollout:
  production:
    order-service C120
    mobile-api M45

After C119 and M44 drained:
  record undeployment C119
  record undeployment M44
~~~

Update records only after systems actually switched. If `C119` still runs in one region or worker queue, you cannot conclude it stopped using the API.

### Do Not Delete Old Pacts to Clean Up Selectors

Old Pacts may be needed for audits, reproduction, and compatibility history. Recording that an old version is no longer deployed is completely different from deleting versions/pacts from the Broker. Use deployment metadata to reflect current state; apply separate retention/archival policies where established.

## 16. What If Old Traffic Appears After Retirement?

Suppose `P50` deploys and the team spots requests using old behavior from `warehouse-batch`:

1. Identify caller, version, region, and frequency.
2. Determine whether it is live traffic, old retries, replay, or health probes.
3. Assess impact and decide between rollback, temporary compatibility restoration, or fixing the consumer.
4. Never falsify deployment records to pass subsequent gates.
5. Update the migration inventory and notify owners.
6. Once the consumer genuinely migrates/decommissions, re-run the retirement process.

If old behavior can be preserved briefly without risk, the provider can deploy a compatibility shim or route old paths to new implementations. If behavior was deleted and traffic fails, rollback may reduce impact; base the decision on compatibility across existing versions.

### Rollback Is Not Always Safe

If new consumers already sent V2 API requests or wrote data under a new schema, reverting the provider to an old version can cause reverse failures. Maintain bidirectional compatibility or a tested rollback plan prior to removal. Never assume code rollback alone suffices if databases/schemas changed incompatibly.

## 17. Deprecation Before Removal

For APIs with multiple consumers, use two milestones:

- **Deprecation:** announce old behavior will stop being supported, providing migration guides and deadlines.
- **Removal/retirement:** provider actually removes behavior once exit criteria are satisfied.

Example plan:

| Phase | Provider | Consumer | Evidence |
|---|---|---|---|
| Announce | Publish new behavior and old deadline | Receives notice | API docs, owner acknowledgment |
| Migrate | Maintain old and new behavior | Update Pact/client | Consumer tests and new Pact versions |
| Rollout | Support both during transition | Deploy new version | Broker deployment records |
| Observe | Measure old behavior traffic | Drain old versions | Gateway logs, traces, batch schedules |
| Gate | Verify provider candidate | Confirm retained consumers migrated | Pact verification, `can-i-deploy` |
| Remove | Drop old behavior | Zero dependent clients remain | Release/deployment evidence and telemetry |

`Deprecation`/`Sunset` headers or API docs can communicate deadlines per standards/organizational policy. Announcement headers do not replace verifying consumers actually migrated.

## 18. Impact of Branches, WIP, and Pending

A new consumer branch can publish a Pact dropping old behavior, yet it may not be merged or deployed yet. WIP pacts give providers early feedback from in-development contracts; they do not prove old consumers stopped running.

When retiring:

- **Main branch Pact:** shows stable consumer development direction.
- **Deployed/released versions:** show versions requiring protection in the release workflow.
- **Matching branch/WIP:** helps surface in-flight consumer changes.
- **Pending results:** may change how provider CI treats new mismatches, yet never turns a mismatch into PASS.
- **Deployment records:** authoritative data identifying recorded versions in an environment.

Never substitute a passing new WIP pact for undeployment evidence of old consumers. Never use pending FAIL as an excuse to bypass provider release gates.

## 19. Relation to Spring Cloud Contract and Stub Artifacts

If the provider uses Spring Cloud Contract (SCC), retiring a contract also involves:

- Contract DSL in the provider repository.
- Generated provider tests.
- Consumer stubs published for consumer builds.
- Stub artifact versions in Maven/Gradle repositories.

When dropping old contract support, check which consumers still resolve the old stub version or run against old contracts. However, **an existing stub artifact in a Maven repository does not mean consumers run it in production**; deleting a stub from the repository does not stop running consumers from calling the provider either.

Workflow:

1. Find consumer builds/dependencies using old stub/contract versions.
2. Publish new stubs/contracts and migrate consumers.
3. Confirm new consumer artifacts rolled out.
4. Observe traffic/provider runtime and confirm old versions stopped.
5. Only then remove old contracts from provider sources as planned.
6. Apply retention policies to old stub artifacts in package registries, avoiding premature deletion that breaks rebuilds of old branches.

Pact Broker and Maven artifact repositories manage different data. Broker deployment records do not reflect Maven dependency resolution automatically; maintain separate pipelines or inventories for SCC.

## 20. Common False Conclusions

| Claim | Why insufficient | Additional evidence needed |
|---|---|---|
| New consumer merged to `main` | Old version may still be running | Deployment records and runtime inventory |
| New consumer Pact dropped old field | Old Pact may still be deployed | Deployed consumer versions per environment |
| Broker returned no pacts for feature branch | Consumer may be outside selectors or unpublished | Inventory, proper selectors, and telemetry |
| Zero requests seen in one day | Batch/mobile/partner may run infrequently | Observe full cycle and support window |
| Old version already marked undeployed | Record may be wrong if updated pre-rollout | Verify runtime and deployment orchestration |
| Provider `P50` passes against consumer `C120` | Consumers `C119`/`M44` may still be running | Check all deployed consumer versions |
| Old stub deleted from Maven | Already-built consumers still call old API | Runtime traffic and consumer rollouts |
| Old API removed from new OpenAPI | Provider code may still serve it or clients still call it | Runtime checks, access logs, owner sign-off |
| Pending WIP failure did not block provider CI | New behavior may still be incompatible | Verification results and `can-i-deploy` |
| Old Pact no longer needed for gate | History still needed for audits/reproduction | Retention policy, never delete arbitrarily |

## 21. End-to-End Retirement Workflow

~~~mermaid
flowchart TD
    A["Identify behavior/API to retire"] --> B["Inventory consumers and environments"]
    B --> C["Migrate consumers to new contract"]
    C --> D["Deploy new consumer versions"]
    D --> E["Record deployment of new versions"]
    E --> F["Drain and undeploy old versions"]
    F --> G["Cross-check Broker + telemetry + owner confirmation"]
    G --> H{"Any caller still depends on old behavior?"}
    H -->|Yes or unknown| I["Continue support, migrate, or investigate"]
    I --> C
    H -->|No, sufficient observation window| J["Verify provider candidate against retained consumers"]
    J --> K["can-i-deploy provider candidate per environment"]
    K --> L{"Gate passes with sufficient evidence?"}
    L -->|No| I
    L -->|Yes| M["Deploy provider candidate removing old behavior"]
    M --> N["Monitor traffic, health, and error rates"]
    N --> O{"Old callers or regressions detected?"}
    O -->|Yes| P["Restore compatibility/rollback per plan"]
    O -->|No| Q["Complete retirement; retain history per policy"]
~~~

The diagram illustrates control sequence. Teams can migrate multiple consumers in parallel, yet advance to removal only once relevant consumer and environment conditions are verified.

## 22. Hands-On Exercise: Retiring the `available` Field

**Context:** `inventory-service` wants to remove `available` from `GET /v1/inventory/{sku}`. The new provider supplies `reservable`. Consumers:

| Consumer | Production version | Status |
|---|---|---|
| `order-service` | `C119` | Pact still requires `available` |
| `mobile-api` | `M44` | Pact still requires `available` |
| `warehouse-batch` | `B18` | Pact still requires `available` |
| `partner-portal` | No Pact in Broker | Partner confirms using v1 API |

New versions `C120`, `M45`, and `B19` published Pacts no longer requiring `available`, yet are only in staging.

### Tasks

1. Explain why `available` cannot be removed yet even though all three new Pacts are published.
2. Identify evidence needed before marking `C119`/`M44`/`B18` undeployed.
3. Propose how to verify `partner-portal` migrated if it does not publish Pacts.
4. State an appropriate observation window for `warehouse-batch` and explain why.
5. Design provider verification for version `P50` removing `available`, listing retained consumer versions.
6. Write the `can-i-deploy` command for provider `P50` into `production`.
7. State the valid moment to run `record-deployment` for `P50`.
8. Explain why old Pacts are not deleted immediately after retiring behavior.
9. If access logs detect an old partner still calling the API after removal, outline mitigation steps.
10. If the provider uses SCC, identify which stub/dependency records must be checked.

### Suggested Sequence

~~~text
1. Keep available behavior in provider.
2. Deploy C120/M45/B19 into each environment.
3. Verify old instances C119/M44/B18 drained and stopped running.
4. Observe legacy traffic across full batch cycles and partner/mobile support windows.
5. Record undeployment of old versions after they actually stopped.
6. Verify provider P50 against remaining supported consumer versions.
7. can-i-deploy inventory-service P50 to production.
8. If gate passes, roll out P50.
9. After rollout succeeds, record-deployment P50.
10. Monitor traffic/errors and preserve history per retention policy.
~~~

## 23. Checklist Before Retiring a Contract

- [ ] Identified the endpoint, field, status, header, or behavior to retire.
- [ ] Built a consumer inventory covering internal, external, mobile, batch, and integration scripts.
- [ ] Identified owner and running version for every consumer.
- [ ] New consumers built, tested, and published contracts with proper versions.
- [ ] New consumers deployed to every relevant environment.
- [ ] Old versions genuinely drained/undeployed, not just merged or branch-deleted.
- [ ] Broker deployment records accurately reflect running consumer versions.
- [ ] External/mobile clients handled per their separate support timelines.
- [ ] Runtime telemetry shows zero old callers over an appropriate observation window.
- [ ] Batch jobs, retries, replays, and scheduled jobs completed sufficient cycles.
- [ ] Provider candidate verified against all retained consumer versions.
- [ ] Provider `can-i-deploy` gate passed for each environment prior to removal.
- [ ] Deployed artifact is the exact verified provider version.
- [ ] Provider deployment recorded only after rollout succeeded.
- [ ] Monitoring, rollback/compatibility plan, and incident owner are in place.
- [ ] Pact/stub/verification history retained per retention policy.
- [ ] If using SCC, checked consumer dependencies on old stub artifacts.

## 24. Summary

**Retiring a contract after verifying old consumers stopped using it** is an evidence-driven workflow, not merely deleting an endpoint or deleting a Pact file. First define the behavior to retire, inventory consumers, migrate and deploy new versions, confirm old versions actually undeployed, and cross-check runtime telemetry and clients outside the Broker.

Pact Broker traces published, verified, and deployed consumer/provider versions. Provider verification alongside `can-i-deploy` checks whether a candidate provider version is compatible with retained consumer versions in the target environment. Yet the Broker reflects only published data; mobile clients, partner integrations, batch jobs, and live traffic must be verified through operational systems and owners.

Only after all retained consumers have migrated or decommissioned, an appropriate observation window has passed, and the provider candidate clears release gates should teams remove old behavior. **Recording deployments/undeployments accurately, retaining history per policy, and preparing rollbacks** keeps contract evolution safe, traceable, and non-disruptive to still-active consumers.

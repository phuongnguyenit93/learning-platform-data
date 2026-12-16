# Aligning Contract Ownership Across Teams

In a system with multiple services, a small HTTP change can affect several teams: the provider modifies a response, the consumer uses that field for business decisions, the platform team manages CI, and the release team is responsible for deployment. Without defining who owns the contract, teams easily argue over who is allowed to edit it, who must verify it, who approves changes, and who is accountable when production encounters integration errors.

Contract ownership must be delineated by **contract source, service boundaries, and the responsibilities of each participant**. One team must be accountable for maintaining the contract content it controls; the other team confirms usage needs and checks compatibility. Both sides collaborate, but responsibilities should not be split so vaguely that no one holds ultimate accountability.

This lesson belongs to the **Operations and Governance** chapter in the Java/Spring contract testing practice module using Pact, Pact Broker, and Spring Cloud Contract. It presents a cross-team ownership model, consumer/provider role assignment, source-of-truth management, access control, reviews, versioning, handling breaking changes, and operating contract testing evidence in CI/CD.

## 1. Why Is It Necessary to Align Contract Ownership?

Suppose `order-service` calls `inventory-service` to check inventory. The provider wants to change the response from:

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

to:

```json
{
  "sku": "SKU-42",
  "quantityAvailable": 5
}
```

The inventory team might consider this an internal field rename. However, `order-service` deserializes the `availableQuantity` field and uses it to decide whether to accept an order. If renamed without coordination, the consumer might receive null, fall back to a default value, or fail during deserialization.

Questions that need answers before making changes:

- Which team owns the schema or contract source?
- Who has permission to modify request/response expectations?
- Which consumers depend on the field being changed?
- Who runs provider verification?
- Who confirms the consumer is ready?
- Who publishes the artifact or Pact version?
- Who decides when to stop supporting the old contract?
- Who handles it when CI reports a compatibility failure and the two teams disagree on the cause?

Contract testing provides technical evidence, while ownership provides the decision-making mechanism. Missing either one causes test results to be easily ignored or leaves no one accountable for taking action.

## 2. A Contract Is an Agreement at a Service Boundary

A contract describes what two services agree upon when communicating across a boundary. For HTTP, it can include method, path, query, headers, request body, response status, response headers, schema, and matching rules.

A contract is not a copy of the provider's entire internal model. Nor is it the consumer's private document. It describes the communication surface that participants need to rely on.

For example, `inventory-service` has an internal model containing warehouse metadata, audit fields, and replenishment policy. `order-service` only needs the SKU and available quantity. The contract should focus on the fields `order-service` uses, unless there are other business or governance requirements.

Three responsibilities to distinguish:

1. **Contract source ownership:** who manages the source files, structure, review, and versioning.
2. **Implementation ownership:** who ensures the service fulfills the contract.
3. **Usage ownership:** who ensures the client uses the contract correctly and handles the response appropriately.

These three responsibilities may belong to different teams. They must be explicitly recorded instead of broadly calling someone the "API owner."

## 3. The Consumer/Provider Ownership Model

For a Pact interaction:

- The consumer team owns the consumer code and the interaction needs recorded by the consumer test.
- The provider team owns the implementation, provider states, and the ability to satisfy published interactions.
- Both teams jointly review changes that affect the boundary.
- The Platform/DevEx team provides the Broker, artifact repository, CI templates, and policy enforcement.
- The API governance team (if any) defines shared conventions without replacing the service teams' accountability.

With Spring Cloud Contract following a provider-driven approach, the provider team typically owns the contract DSL and generated provider tests. The consumer team owns using the stubs and verifying client compatibility.

With design-first OpenAPI, the API/product owner or provider team may own the OpenAPI document; consumer teams review and provide feedback on usage needs. Regardless of the tool, the implementation owner must still prove the provider meets the published description.

## 4. One Accountable Owner per Contract Source

Every contract source needs an owner with a clear team name. There can be multiple reviewers and contributors, but it must be known who is accountable when:

- The contract no longer matches the implementation.
- A pull request changes a field or status.
- A new consumer needs an interaction.
- The provider discontinues support for a version.
- Pact verification fails.
- An artifact is published with the wrong version.
- A contract needs to be rolled back or restored.

A service may have multiple consumers; full ownership should not be assigned across all teams together. Instead:

- The provider team is accountable for maintaining provider-owned contracts or verifying the provider against consumer contracts.
- Each consumer team is accountable for the Pact generated by its own consumer.
- The contract registry/Broker stores participant identities and version evidence.
- A designated service owner or API owner coordinates changes with broad impact.

The owner must be a team or an organizationally recognized role, not dependent on a single individual. When personnel switch teams, ownership must persist.

## 5. Sample RACI for Contract Testing Activities

RACI helps distinguish who executes (Responsible), who holds final accountability (Accountable), who is consulted (Consulted), and who is informed (Informed).

| Activity | Consumer team | Provider team | Platform/DevEx | API governance |
|---|---|---|---|---|
| Write Pact consumer interaction | R/A | C | I | I |
| Maintain SCC provider contract DSL | C | R/A | I | C |
| Maintain OpenAPI provider spec | C | R/A or API owner A | I | C |
| Write provider state handler | I/C | R/A | I | I |
| Run consumer Pact test | R/A | I | C | I |
| Run provider verification | C | R/A | C | I |
| Publish Pact to Broker | R/A for consumer Pact | R/A for provider result | C | I |
| Publish SCC stubs JAR | I | R/A | C | I |
| Maintain Broker/repository | I | I | R/A | C |
| Evaluate breaking change | R for consumer impact | R for provider proposal | C | A when policy requires |
| Approve deprecation | C | A for provider API | I | C/A per governance |
| Handle integration incident | R for consumer symptom | R for provider behavior | C | I/C |

This RACI is only a template. Organizations need to adapt it to their actual structure, but every row should have one clear Accountable party. If all three teams are A, conflicts typically leave no one with decision-making authority.

## 6. Who Owns a Pact Contract?

In consumer-driven contract testing, consumer tests generate the Pact document. Therefore, the consumer team owns:

- The consumer participant name.
- The interactions the consumer requires.
- Request method/path/query/header/body.
- Response expectations and matching rules.
- Provider state descriptions that the provider needs to implement.
- Consumer version and branch metadata.
- Publishing the Pact from consumer CI.
- Deciding when the consumer no longer uses an old interaction.

The provider team should not directly edit the Pact document to make provider verification green. If a Pact does not accurately reflect consumer needs, the consumer team must update the consumer test and publish a new Pact.

The provider team is responsible for responding when a Pact describes something the provider cannot or should not support. Both teams negotiate the contract change before the implementation is modified. The Broker stores versions so results remain traceable.

## 7. Who Owns Provider Verification in Pact?

The provider team owns the process of proving the implementation satisfies published Pact interactions:

- Configuring the provider verifier.
- Selecting consumer versions/branches to verify.
- Preparing provider state handlers.
- Starting the provider in the test environment.
- Running verification against the real implementation.
- Publishing verification results tied to the provider version.
- Investigating mismatches and fixing the implementation or negotiating a contract change.

The consumer team needs to help clarify interactions and confirm expectations when disputes arise. However, the consumer team should not have to modify provider code or take responsibility for the provider's verification results.

A PASS provider verification is only meaningful for the specific provider version and Pact version tested. Do not use results from an older build to claim a new provider build is verified.

## 8. Who Owns Spring Cloud Contract Source and Stubs?

In the common provider-driven Spring Cloud Contract workflow:

- The provider team owns the contract DSL.
- The provider team reviews changes to method/path/status/schema/matchers.
- The SCC plugin generates provider tests and stub mappings.
- The provider team ensures generated tests run against the real implementation.
- The provider pipeline publishes the stubs JAR after passing gates.
- The consumer team selects and pins the stubs version in its own tests.

Stub Runner only downloads and launches stubs. It does not determine whether an artifact has been verified by the provider. Therefore, the provider team and platform team must agree on a repository/promotion policy so consumers do not accidentally download candidates that have not passed gates.

If an organization uses SCC in a consumer-driven manner or has multiple contract sources, owners must be explicitly recorded per source rather than assuming every file is provider-owned.

## 9. Who Owns OpenAPI?

OpenAPI can be managed design-first or code-first.

**Design-first:** the API owner/provider team manages the spec as the contract source; consumer teams review operations and schemas before the implementation changes.

**Code-first:** the provider team maintains annotations/DTOs/controllers as the source for generating the spec, while still remaining accountable for the content of the published OpenAPI artifact.

Either way, a person or team must be accountable for the OpenAPI version and schema dialect, operation IDs and path naming, error response conventions, security requirements, reusable components and external references, breaking-change reviews, artifact generation/publication, and runtime conformance evidence.

Do not treat an automatically generated OpenAPI file as having no owner. If the generated spec is wrong, the code annotations or generation configuration still belong to a responsible team.

## 10. Defining the Source of Truth per Boundary

A service may simultaneously have OpenAPI, Pact, and SCC contracts. Without assigning roles, files might describe the same endpoint differently.

A registry or service catalog entry should be created for each boundary, recording:

| Field | Example |
|---|---|
| Provider | `inventory-service` |
| API boundary | Inventory HTTP API |
| Contract source | OpenAPI design spec |
| Consumer-driven evidence | Pact interactions from `order-service`, `shipping-service` |
| Provider verification | Pact verifier and/or SCC generated tests |
| Stub distribution | SCC stubs JAR or Pact mock server |
| Contract owner | Inventory team |
| Consumer contacts | Order team, Shipping team |
| Compatibility policy | Backward-compatible additions; breaking changes require migration |
| Deprecation policy | Notice, overlap period, removal approval |

Source of truth does not mean only one tool may be used. It means each type of information has one authoritative place and synchronization rules are defined. For instance, OpenAPI describes the overall public API; Pact serves as consumer-specific evidence; SCC contract DSL may serve as the source for generating provider tests/stubs for certain interactions. If two specs both describe an operation, a way to detect drift must be defined.

## 11. Avoiding Conflicting Contract Sources

A common governance mistake is:

- OpenAPI states the `availableQuantity` field is an integer.
- A Pact consumer test allows a string or number.
- The SCC DSL generates a stub returning the `quantityAvailable` field.
- The actual implementation returns a different type.

Each document may be valid on its own, yet the combination is inconsistent.

A drift check process is needed:

1. Identify the boundary and corresponding operation.
2. Link the OpenAPI operation with the Pact/SCC interaction.
3. Compare method, path, headers, request/response fields, and types.
4. Flag intentional differences with owner approval.
5. Block release if drift breaks committed compatibility.
6. Record revisions and evidence for each source.

There is no need to force every consumer Pact to contain the entire OpenAPI schema. A Pact may intentionally test only the subset the consumer uses. The drift check must understand the difference between a consumer-driven subset and a contradiction against the API contract.

## 12. Edit Permissions and Approval Authority

Write access to a repository does not imply authority to approve every change. Branch protection and CODEOWNERS can require reviewers from the contract-owning team.

A practical policy:

- The consumer team reviews changes to its own consumer Pact.
- The provider team reviews the implementation and provider-owned contracts.
- Public OpenAPI changes require API owner/provider approval.
- Breaking changes require review or a migration plan from affected consumer representatives.
- The platform team manages Broker/repository publish permissions and CI policies.
- Release pipelines must not overwrite immutable artifact versions.

CODEOWNERS can be used for contract, schema, and provider verifier config directories. If a repository holds multiple services, ownership can be scoped per folder/module rather than the entire repo.

## 13. Access Control on the Pact Broker

The Pact Broker stores multiple participant versions and verification results. Permissions should reflect responsibilities:

| Role | Typically required permissions |
|---|---|
| Consumer CI | Publish Pacts for the consumer participant; read related results |
| Provider CI | Read selected Pacts; publish provider verification results |
| Release pipeline | Read compatibility/deployment data |
| Platform administrators | Broker administration, backups, retention, access |
| Developer | Read contracts/results within organizational scope |
| External partner | Access only shared participants/projects |

Do not use a single shared admin token across all pipelines. A leaked token from a consumer build should not be able to delete participants or write fake verification results for a provider.

Separate credentials by participant/automation identity, store them in a secret store, and rotate them per policy. Audit logs must indicate which actor published a Pact, verification result, or deployment record.

## 14. Access Control on the Maven Artifact Repository

With Spring Cloud Contract, stubs JARs are typically published to a Maven-compatible repository. Access permissions should be separated:

- Provider publish job: write stubs artifacts belonging to the provider.
- Consumer CI: read-only access to required artifacts.
- Developer: read artifacts per project permissions.
- Release pipeline: read promoted versions.
- Repository admin: manage retention, immutability, and access.

Consumers do not need permission to publish provider stubs. If a consumer can overwrite an artifact at the same coordinates/version, provenance is broken and other consumers may download content that no longer corresponds to the original provider build.

Release repositories require immutability or a policy rejecting redeployment of the same release coordinates. Candidates/snapshots can use a separate repository to avoid confusion with verified artifacts.

## 15. Contract Change Process with Clear Ownership

A contract change should go through these steps:

1. The proposer describes the rationale and affected boundary.
2. The owner identifies the source of truth and relevant participants.
3. Consumer teams assess the code paths/fields/statuses they use.
4. The provider team assesses the implementation and ability to support it.
5. The contract source is updated in a pull request.
6. Contract validation, consumer tests, and provider verification run per the workflow.
7. Compatibility evidence is published.
8. The release owner decides on promotion/deployment.
9. The service catalog and deprecation notices are updated if needed.

Not every minor change requires an architecture board. However, changes that could break consumers must have an accountable decision-maker and evidence before release.

## 16. Distinguishing Additive and Breaking Changes

Additive changes are often compatible, but consumer behavior and schema policies must still be evaluated.

| Change | Risk | Owners required |
|---|---|---|
| Add optional response field | Usually low if consumer ignores unknown fields | Provider; consumer when field is relevant |
| Add required request field | High for older consumers | Provider + all affected consumers |
| Remove response field | High if consumer uses it | Provider + consumer owners |
| Change field type | High | Provider + consumer owners |
| Add enum value | May affect exhaustive handling | Provider + consumer owners |
| Change status code | High if consumer relies on old status | Provider + consumer owners |
| Add optional query parameter | Usually low | Provider; relevant consumers |
| Change auth requirement | High, may affect all callers | Provider + security + consumer owners |
| Change path/method | High | Provider + all consumers |

A breaking-change checker is only one signal. Owners must inspect consumer code, matching rules, and deployment reality. For example, adding an enum value might not break a JSON schema yet still cause a consumer's switch expression to fail.

## 17. New Consumers Must Register Before Depending on an API

When a new team wants to call a provider, it should register the dependency in the service catalog or contract registry:

- Consumer participant name.
- Provider participant name.
- Business purpose.
- Operations used.
- Data classification.
- Owner and contact.
- Deployment environments.
- Version/branch strategy.
- Contract test location.
- On-call ownership.

Registration helps the provider know who might be affected by API changes. It also supports deprecation: relevant consumers cannot be properly notified without an up-to-date list of participants and owners.

Pact Broker can supply participant/version evidence, but it is not always a complete service catalog. Link the Broker to the organization's registry or service dependency management system if one exists.

## 18. The Consumer Team Is Accountable for Actual Needs

The consumer team must keep Pact interactions reflective of current code:

- Do not retain interactions that are no longer called.
- Do not add unused fields merely to mirror the provider DTO.
- Do not use overly broad matchers that allow invalid requests to pass.
- Do not publish Pacts from failing tests.
- Do not reuse a consumer version across different commits.
- Record branch metadata consistently.
- Maintain an accountable owner when the provider has questions about an interaction.

If the consumer changes code and stops calling an old endpoint, the team needs to update its Pact and deployment metadata so the provider can evaluate deprecation safely.

An old Pact remaining in the Broker does not necessarily mean that consumer version is still deployed. Deployment records or a policy are needed to determine which versions remain active.

## 19. The Provider Team Is Accountable for Published Behavior

The provider team needs to:

- Maintain contracts/specs aligned with intended supported behavior.
- Run generated tests or the verifier against the real implementation.
- Prepare stable, isolated provider states.
- Never bypass verification mismatches by disabling tests.
- Attach results to the provider version/commit.
- Publish stubs/specs after gates pass.
- Track consumer dependencies before deprecating.
- Have a rollback/compatibility plan.

The provider can reject an interaction that does not fit architecture or policy, but must communicate with the consumer and propose alternatives. Never modify a consumer Pact unilaterally.

## 20. Role of the Platform/DevEx Team

The platform team enables service teams to exercise ownership without building all the tooling themselves:

- Operate the Pact Broker.
- Operate the Maven repository for stubs JARs.
- Provide CI templates and credential patterns.
- Configure branch protection and publish permissions.
- Manage retention, backups, and audits.
- Provide dashboards for verification/publish failures.
- Support upgrades of Pact JVM, SCC plugins, and build integrations.
- Maintain documentation and incident runbooks.

The platform team should not become the business owner of every contract. They own infrastructure and guardrails; service teams remain accountable for contract content and service behavior.

## 21. Role of the API Governance or Architecture Group

In large organizations, API governance may define:

- Naming conventions and operation IDs.
- Error response formats.
- Pagination/filtering patterns.
- Security scheme standards.
- Versioning/deprecation policies.
- Schema evolution rules.
- Data classification.
- Compatibility review thresholds.
- Required evidence before production release.

Governance groups should express policies that can be automated in CI, such as lint rules or breaking-change checks. Requiring manual approval from a central group for every pull request easily turns the process into a bottleneck.

Governance sets boundaries and handles high-impact exceptions; service owners decide implementation details within those boundaries.

## 22. Response-Time Agreements for Contract Mismatches

A mismatch can block a provider or consumer release. Both teams should have clear response expectations:

- The consumer team responds to questions about Pact intent within an agreed timeframe.
- The provider team triages mismatches and proposes a resolution path.
- The platform team handles Broker/repository/CI infrastructure failures.
- The release owner knows who has authority to proceed or halt promotion.
- Incident severity dictates escalation channels and response deadlines.

Never turn a time threshold into a reason to automatically bypass verification. If an emergency exception is needed, it must have an approver, a clear version/environment scope, and an expiration date.

## 23. Handling Disagreements Between Consumer and Provider

A mismatch may stem from:

1. A consumer Pact describing incorrect or overly strict needs.
2. A provider implementation failing to meet the published contract.
3. Differences between the provider spec/DSL and the Pact.
4. Incorrect test fixtures or state handlers.
5. Misconfigured validators or matchers.
6. Consumer code changing without updating an older Pact.

Resolution workflow:

- Share the exact request/response and participant versions.
- Identify the authoritative contract source.
- Confirm whether the test actually ran against the right provider build.
- Distinguish test infrastructure failures from behavior mismatches.
- Have the source owner propose the fix.
- Have consumer/provider review the impact.
- Re-run verification and record new evidence.

Never resolve disputes by disabling tests or editing published artifacts. If the contract must change, create a new version and preserve history.

## 24. Managing Provider States as Part of Ownership

A provider state in Pact is an interface between the contract and the provider's test setup. If a consumer declares a state named “SKU-42 exists with available stock”, the provider team must supply a handler that prepares the corresponding state.

The provider team owns:

- State names and semantics.
- Test data setup.
- Post-interaction cleanup/reset.
- Isolation between states.
- Parallel execution safety.
- Mapping state parameters to fixtures.
- Documentation for consumers when states need changes.

The consumer team should not assume a provider state is a production API endpoint. State handlers serve provider verification only and are not behavior that consumers invoke in production.

If renaming states or changing required parameters, provider and consumer must coordinate so Pact verification does not fail due to misaligned setup contracts.

## 25. Managing Generated Tests and Base Classes in SCC

With Spring Cloud Contract, the provider team typically owns:

- The contract DSL.
- Plugin configuration.
- Generated test base classes.
- Test profiles/fixtures.
- HTTP test mode (MockMvc or real HTTP).
- Provider test execution.
- Stub mappings and stubs JAR publication.

Generated tests are build outputs and should not be edited manually. If a base class or fixture is wrong, the provider team fixes test infrastructure; if the expected interaction is wrong, the owner fixes the contract source.

The platform team may supply base class templates, but the provider team is responsible for ensuring they boot the right provider module and test the proper implementation boundary.

## 26. Branch and Version Ownership

Each participant needs a consistent version strategy:

- Consumer versions are typically tied to a commit SHA or immutable build ID.
- Provider versions must accurately identify the build being verified/deployed.
- Branch metadata is used to select appropriate Pact versions.
- Release tags aid release traceability.
- Deployment records indicate which version is running in which environment.

Do not reuse the same version string for different content. Do not re-publish a Pact or provider verification result for a version while changing the underlying source.

Branch naming is also part of ownership: teams must agree on how branch names are normalized and rules for renamed/deleted branches. If selectors miss active branches, the provider may fail to verify relevant consumer versions.

## 27. Deprecation Requires an Owner and Consumer Inventory

Providers should not remove an endpoint/field merely because no request appeared in a recent test. Deprecation requires:

1. The provider owner proposes a deprecation/sunset milestone.
2. Registry/Broker/deployment records identify affected consumers.
3. The provider notifies consumer owners.
4. Consumer teams confirm migration or cessation of use.
5. Compatibility checks confirm which versions remain active.
6. The release owner determines the removal timing.
7. The provider retains a rollback path if policy requires.
8. The service catalog updates the API status.

A Pact no longer being published might still correspond to a consumer version running in production. Broker history and deployment records must be examined together.

## 28. Ownership with Multiple Consumers

A single provider may be called by dozens of consumers. The provider team should not be expected to understand every consumer's business internals, yet the provider must know which interactions are in use.

Each consumer team maintains its own Pact, owns its consumer version/branch, reviews changes affecting that consumer, and notifies when stopping usage of an interaction.

The provider team tracks all registered consumers, verifies Pact versions selected by policy, classifies breaking changes, plans migration/deprecation timelines, and does not remove behavior actively used by consumers without a formal decision.

Broker selectors can reduce the number of Pacts verified per build, but selection policies must reflect the branches and versions actually requiring support. Do not arbitrarily select `latest` when multiple consumer branches exist.

## 29. Ownership in Multi-Repository and Multi-Team CI/CD

When consumers and providers reside in separate repositories, a single pull request cannot synchronize all changes. A clear artifact and event flow is needed:

1. Consumer pipeline publishes a Pact version.
2. Provider pipeline detects or selects the new Pact version.
3. Provider runs verification.
4. Provider publishes the result.
5. Provider release pipeline evaluates the compatibility/deployment gate.
6. Consumer pipeline downloads stubs or uses the Pact mock server for its tests.
7. Dashboards link consumer/provider builds.

Webhooks can notify on new Pacts, but processing must be idempotent. A re-sent event should not trigger duplicate publishes or deploys. If webhooks fail, the provider pipeline still needs reconciliation or polling so new Pacts are not missed.

## 30. Evidence to Retain for Each Release

A release may need to link:

| Evidence | Creating owner | Purpose |
|---|---|---|
| Consumer Pact | Consumer CI | Record interaction needs |
| Consumer test report | Consumer CI | Prove client tests ran |
| Provider verification result | Provider CI | Prove provider satisfies Pact |
| SCC generated test report | Provider CI | Prove provider satisfies SCC contracts |
| Stubs JAR + digest | Provider CI | Artifact for consumer tests |
| OpenAPI spec + digest | Provider/API owner | Describe public API |
| Compatibility Matrix | Pact Broker | Aggregate consumer/provider verifications |
| Deployment record | Release pipeline | Identify running versions |
| Source commit/build URL | Each pipeline | Trace code and artifacts |

Not every project needs to store every type of evidence. Choose based on tools and policies in use, but never equate a stub artifact with a verification result, or document validation with runtime conformance.

## 31. Operational Metrics for Contract Ownership

Useful metrics can include:

- Percentage of provider builds successfully running verification.
- Time from consumer Pact publish to provider verification.
- Number of mismatches not yet claimed by an owner.
- Number of releases blocked by the compatibility gate.
- Percentage of stub artifacts with complete provenance.
- Number of active consumers without registered owners.
- Number of contracts without updates/reviews over a long period.
- Time to resolve breaking changes.
- Number of CI runs using untraceable dynamic versions.
- Percentage of deprecations confirmed by consumer owners.

Do not optimize by lowering verification failure counts through disabling gates or loosening matchers. The goal is early detection, fast triage, and reducing resolution time for genuine mismatches.

## 32. Anti-Patterns in Ownership Governance

**One contract team owning all contracts:** the central team becomes a bottleneck and cannot fully grasp consumer needs. Service teams must still own their boundaries.

**Provider editing a consumer's Pact:** undermines consumer-driven principles and can mask flawed expectations. The consumer owner must update the Pact source.

**Consumer publishing provider stubs:** obscures provenance and can distribute behavior not verified by the provider.

**No service catalog:** providers do not know active consumers to notify about breaking changes.

**Using a shared admin token:** hinders auditing and increases blast radius if credentials leak.

**Using the `latest` version:** obscures which exact artifact was tested.

**Every team marked Accountable:** leaves no decision-maker during conflicts.

**Disabling verification to meet a release deadline:** reduces the contract gate to decoration.

**Specs only, no runtime tests:** provides no evidence that the implementation conforms.

**Pacts only, no deployment records:** leaves uncertainty over which consumer versions still run in production.

## 33. Example Cross-Team Field Change Workflow

Suppose the inventory team wants to rename `availableQuantity` to `quantityAvailable`.

### Before the change

- Inventory team owns the provider implementation.
- Order team owns the Pact consumer interactions.
- Order client reads `availableQuantity`.
- Provider verification PASSES for the active Pact version.

### Proposal

The inventory team creates a change request stating the rationale, affected consumers, and compatibility plan. The order team confirms the field is in use and estimates effort.

### Choosing a compatible implementation

The provider can emit both fields during a transition phase:

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5,
  "quantityAvailable": 5
}
```

The provider updates OpenAPI/SCC sources if applicable, runs provider tests, and publishes a new version. The order team updates its client to read the new field, updates its Pact consumer test, and publishes a new consumer version. Provider verification runs against the new Pact.

### Removing the old field

Only after consumer inventory/deployment records show active consumers have migrated does the provider propose removing the old field. Breaking-change review and release gates confirm before removal.

Here, the provider team owns the API migration, the consumer team owns updating code and the Pact, the platform provides Broker/CI evidence, and API governance handles policies/exceptions.

## 34. Runbook When the Contract Gate Fails

When CI reports a verification failure, owners handle it in order:

1. Record the provider version, consumer version, Pact version, or SCC contract revision.
2. Identify the specific request/response mismatch.
3. Check the provider test target and test fixtures/state handlers.
4. Confirm the right artifact/branch was selected.
5. Classify the failure: contract expectation, provider behavior, test infrastructure, or stale artifact.
6. Assign the issue to the corresponding owner.
7. If changing the contract, create a new version; do not edit published artifacts.
8. Re-run consumer/provider tests.
9. Publish new evidence.
10. Open the gate only after policy is satisfied or an approved, time-bounded exception is in place.

If the failure is a Broker/repository outage, the platform team handles infrastructure. Do not automatically treat an outage as PASS; the pipeline can perform bounded retries or hold the release in a pending state per policy.

## 35. Sample Ownership Record for an API

An entry in the service catalog might contain:

```yaml
provider:
  name: inventory-service
  ownerTeam: inventory-platform
  contact: inventory-oncall
api:
  name: Inventory HTTP API
  contractSources:
    openapi:
      path: api/openapi.yaml
      owner: inventory-platform
    springCloudContract:
      path: src/test/resources/contracts
      owner: inventory-platform
  pactParticipants:
    - consumer: order-service
      ownerTeam: order-experience
      contact: order-oncall
    - consumer: shipping-service
      ownerTeam: logistics
      contact: logistics-oncall
distribution:
  stubsRepository: verified-maven-releases
  immutableVersions: true
verification:
  providerCi: inventory-provider-pipeline
  requiredBeforePublish: true
deprecation:
  noticePeriod: governed-by-api-policy
```

This is an illustrative structure, not a mandatory standard schema. Organizations can store equivalent information in a Backstage catalog, repository metadata, or existing service registry. There is no need to create a new registry if an authoritative source already exists.

## 36. Ownership Alignment Checklist Before Moving an API to Production

| Question | Acceptance condition |
|---|---|
| Does the provider have a clear owner team? | Team and contact/on-call exist |
| Does each consumer have an owner? | Participant is registered |
| Does the contract source have an owner? | Clear who edits and reviews |
| Is the source of truth clear? | OpenAPI/Pact/SCC have defined roles |
| Who manages consumer Pacts? | Consumer team |
| Who runs provider verification? | Provider team |
| Who maintains provider states? | Provider team |
| Who publishes stubs JAR? | Provider pipeline after gate |
| Who operates Broker/repository? | Platform/DevEx |
| Are write permissions scoped? | Credentials per participant/artifact |
| Are versions immutable? | Commit/build identity |
| Is there a breaking-change process? | Consumer review and migration plan |
| Does deprecation have an inventory? | Active consumers and deployment records |
| Does the gate have evidence? | Test reports and verification results |
| Do incidents have a runbook? | Clear owner and escalation path |
| Are exceptions controlled? | Approver, scope, and expiry |

## 37. Key Takeaways

Effective contract governance does not mean every team edits every file. It requires **every contract source and every service boundary to have an accountable owner**, while consumer, provider, and platform fulfill distinct responsibilities:

- The consumer team owns interaction needs, Pact consumer tests, version/branch metadata, and Pact publication.
- The provider team owns implementation, provider states, provider verification, and provider-owned SCC/OpenAPI artifacts.
- Platform/DevEx owns the Broker, artifact repositories, credentials, CI templates, and audit/retention.
- API governance sets shared conventions, breaking-change/deprecation policies, and exception handling.
- Consumer and provider jointly review changes impacting a boundary, while one clear owner makes decisions for each contract source.

Pact Broker stores Pact versions and verification results; Spring Cloud Contract generates provider tests and stubs JARs; OpenAPI describes the overall HTTP API. These tools produce different types of evidence. Governance processes must link them to participants, source commits, artifact versions, deployment records, and team owners.

When ownership, publishing permissions, versioning, reviews, and deprecation are aligned, contract testing becomes part of how teams coordinate service changes. Mismatches route to the right owner, breaking changes are negotiated prior to release, and every compatibility decision is backed by traceable evidence.

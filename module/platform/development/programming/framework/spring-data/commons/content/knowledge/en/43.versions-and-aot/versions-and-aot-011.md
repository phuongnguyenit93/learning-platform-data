# Documenting Feature Matrices by Version and Store

## 1. Why Do We Need a Feature Matrix?

The `SPRING_DATA_COMMONS` module helps learners understand Spring Data's shared abstractions: Repository, CRUD, derived queries, pagination, sorting, projections, and auditing. These abstractions establish a familiar vocabulary across many modules, yet they do not guarantee every store shares the same behavior, limits, or AOT support maturity.

In the **Versions and AOT** chapter, an essential task is turning a broad statement like "Spring Data supports projections" into actionable information for designing and upgrading applications:

> Which kind of projection, on which store module, with which version combination, in which execution mode, is documented to what extent, and has been verified by the project through which flows?

A **feature matrix** is a document that answers those questions in a unified structure. It supports solution selection, version-change evaluation, and identifying unknowns before deployment.

This lesson explains how to design and maintain the matrix. Tables containing hypothetical data only illustrate how to record entries; they do not declare actual support capabilities for any release or store.

## 2. Shared Contracts Are Not Uniform Guarantees

Consider a repository with this signature:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

public interface ProductRepository extends Repository<Product, Long> {

    Page<Product> findByStatus(ProductStatus status, Pageable pageable);
}
```

This signature uses types from Spring Data Commons. To know whether the method works in an application, you still need to examine:

- Whether the store module supports the repository type and corresponding keywords.
- How `Product` is mapped.
- How the store executes pagination and retrieves total element counts.
- Whether repository, provider, or driver configuration is appropriate.
- Whether this execution path is supported in the AOT or native environment in use.

An interface compiling proves only that referenced types exist and signatures satisfy Java rules. It does not prove the query will be generated correctly, the database can execute it, or the native artifact contains all required metadata.

Therefore, the unit of the matrix must be **a specific capability within a specific scope**, not merely an API name.

| Overly Broad Statement | Appropriate Phrasing for the Matrix |
| --- | --- |
| Supports CRUD | Persist a new entity with store-generated ID and read it back by ID |
| Supports derived queries | `findByStatus` with enum property and specified return type |
| Supports pagination | `Page` with content, total element count, and deterministic ordering |
| Supports projections | Closed interface projection for a selected set of properties |
| Supports auditing | Record modifier and modification timestamp on the active update path |
| Supports AOT | Specific repository feature runs on an artifact built with the defined AOT workflow |

## 3. Distinguishing Three Types of Matrices

### 3.1. Dependency Compatibility Matrix

This matrix answers: are the versions designed and managed to work together?

Information to track includes Spring Boot if the project uses Boot, Spring Framework, the Spring Data release train, Commons, store modules, providers, drivers, and the JDK. Dependency management or a BOM helps pick a managed combination; actual resolved versions still need to be recorded.

Do not assume Commons shares the exact same version numbering sequence as Spring Boot. The release train and artifact versions are also concepts that must be distinguished.

### 3.2. Feature Capability Matrix

This matrix answers: for a given dependency combination, what does the store module declare it supports, and under what conditions?

Examples: projection kinds, derived query keywords, pagination styles, auditing mechanisms, or a specific repository AOT optimization. Primary sources are the documentation of the exact relevant release and module.

### 3.3. Application Verification Matrix

This matrix answers: which capabilities has the application executed in which environment, and what were the outcomes?

A combination declared as supported can still fail in an application due to misconfiguration, missing mapping, or incompatible custom code. Conversely, a successful test using a workaround does not automatically become a framework support guarantee.

You can present all three types in one document, yet keep their meanings separate. In particular, never use a single checkmark to stand for both "declared supported" and "verified passing."

## 4. Choosing Matrix Dimensions

A complete matrix can span many dimensions. You do not need to turn every dimension into a wide horizontal column; you can extract an environment table and reference it by ID.

| Dimension | What to Record | Reason |
| --- | --- | --- |
| Feature | Observable behavior and input scope | Avoid overly broad labels |
| Store module | JPA, JDBC, MongoDB, R2DBC, or another specific module | Support does not automatically transfer across stores |
| Spring Data version | Release train and actual resolved artifacts | Distinguish feature generations |
| Spring Boot/Framework | Actual versions in use | Affects configuration, dependencies, and AOT |
| Execution model | Imperative or reactive | Different APIs, return types, and contexts |
| Artifact mode | Standard JVM, JVM with AOT artifacts, or native | Requires separate evidence for the target environment |
| Store infrastructure | Database/server, provider, driver, dialect if relevant | Behavior depends on more than Commons |
| Data model | ID, mutable/immutable, converters, and key mappings | Can alter execution paths |
| Configuration | Repository scanning, auditing, profiles, or related extensions | Identical dependencies do not ensure identical apps |
| Sources and evidence | Documentation, conditions, verification runs | Enables auditing conclusions |

### Do Not Collapse "Store" into a Vague Label

For JPA, separate the Spring Data JPA module from the JPA provider and database. For JDBC or R2DBC, specify the driver and database. For MongoDB, track both driver and server when they affect the capability under evaluation.

Not every row needs every detail. If a factor does not affect the conclusion, place it in a shared environment table. Once that factor becomes a condition for support, include it in the row's scope or note it explicitly.

## 5. Choosing the Right Granularity for a Row

A row that is too broad hides limits; a row that is too fine-grained makes the document hard to maintain. A practical choice is an independently verifiable behavior that matters to the application.

### Example: Breaking Down Projections

Do not have just one row saying "Projection: Yes." Split it into:

| Capability | Scope to Clarify |
| --- | --- |
| Closed interface projection | Getters mapping directly to properties |
| Projection with expressions | Expression mechanism and referenced data |
| DTO projection | Constructor or DTO instantiation mechanism of the store |
| Dynamic projection | Set of classes selectable via runtime parameter |
| Projection in native | Result types and instantiation paths satisfied by the target artifact |

Include only rows the application actually uses or plans to use. You do not need to list every variant across all of Spring Data just to look thorough.

### Example: Breaking Down Pagination

`Page`, `Slice`, and scrolling mechanisms should not be lumped into one "pagination" cell. They differ in return types, metadata requirements, and navigation styles. The store and release determine concrete support.

Even within a `Page` row, specify default sorting, empty-data cases, and how total element counts are checked if those factors matter to the API.

## 6. Using Two Independent Status Groups

### 6.1. Declared Support Status

| Value | Meaning | When to Use |
| --- | --- | --- |
| `SUPPORTED` | Official sources for the exact release confirm capability within scope | Clear evidence for store, version, and conditions |
| `LIMITED` | Supported with limitations directly affecting the row | Must document both what is supported and what is limited |
| `UNSUPPORTED` | Evidence confirms this scope is not supported | Do not infer from a single application bug alone |
| `UNKNOWN` | Insufficient evidence to conclude | Relevant source not found yet or sources conflict |
| `NOT_APPLICABLE` | Capability makes no sense in this scope | Accompanied by explanation of why the row does not apply |

Not finding a feature in a summary table is not enough to mark `UNSUPPORTED`. Likewise, seeing `Pageable` in Commons is not enough to mark `SUPPORTED` for every repository of every store.

### 6.2. Project Verification Status

| Value | Meaning |
| --- | --- |
| `PASS` | An execution succeeded and satisfied the row's criteria |
| `FAIL` | Executed and yielded results violating criteria or errors needing analysis |
| `NOT_RUN` | Not yet executed on the matching environment and artifact |
| `BLOCKED` | Cannot execute yet because a specific prerequisite is unmet |
| `NOT_APPLICABLE` | Execution not required for an inapplicable row, with rationale |

Several combinations make complete sense:

| Declared Support | Verification | How to Read |
| --- | --- | --- |
| `SUPPORTED` | `NOT_RUN` | Documented basis exists, yet no application evidence yet |
| `SUPPORTED` | `FAIL` | Must investigate configuration, implementation, or environment error |
| `LIMITED` | `PASS` | Confirms only scenarios inside the documented limitation boundary |
| `UNKNOWN` | `PASS` | Trial succeeded; insufficient basis to call it official support |
| `UNSUPPORTED` | `NOT_RUN` | No need to experiment around a confirmed limit unless researching separately |

If an extension or workaround is used, record it as a condition or separate variant. Do not change the official support cell merely because a custom implementation worked.

## 7. Separating the Environment Table from the Feature Table

### 7.1. Environment Table

You can identify each combination with a code such as `ENV-CURRENT-JVM` or `ENV-TARGET-NATIVE`. Codes are merely references; entries must hold concrete versions before making real conclusions.

| Field | How to Record |
| --- | --- |
| Environment ID | A stable identifier within the document |
| Environment state | Locked down or still a proposed target |
| JDK | Version and distribution if relevant |
| Spring Boot | Actual version, or explicitly note not used |
| Spring Framework | Resolved artifact version |
| Spring Data release train | Identifier of the combination in use |
| Commons and store modules | Artifact names alongside resolved versions |
| Provider/driver/server | Versions of relevant components |
| Execution mode | JVM, JVM with AOT, or native |
| AOT/native tooling | Tool names, versions, and key configuration |
| Application build | Traceable revision or artifact identifier |
| Data configuration | Mappings, converters, profiles, and necessary dataset traits |

During design phases, a version cell may say "not finalized." Until finalized, that environment is not valid evidence for a specific version combination. Do not replace missing details with words like "latest" or a single major version and treat the environment as locked down.

### 7.2. Feature Table

A minimal table can include:

| Column | Content |
| --- | --- |
| Capability ID | Stable identifier for the behavior |
| Description and conditions | Claim being evaluated, inputs, and scope |
| Environment | Reference to the environment table |
| Declared support | A status from the support group |
| Limitations | Mandatory conditions or exclusions from the conclusion |
| Source | Documentation for the exact release and relevant section |
| Verification | A status from the execution group |
| Evidence | Run, artifact, and results meeting criteria |
| Review date/owner | Metadata for keeping the record current |

You do not need to cram everything into one massive table. You can keep a concise summary table and place detailed descriptions under each capability ID in the same document.

## 8. Example of a Well-Structured Matrix

**All statuses in this example are hypothetical**, used to illustrate how to read the table. `ENV-A-JVM` and `ENV-A-NATIVE` represent two locked-down environments in a hypothetical project; they do not certify any Spring Data version.

| ID | Capability | Environment | Hypothetical Declared Support | Hypothetical Verification | Limits / Evidence to Review |
| --- | --- | --- | --- | --- | --- |
| `CRUD-ID` | Save new entity, receive ID, then re-read | `ENV-A-JVM` | `SUPPORTED` | `PASS` | Only the described ID type and mapping |
| `QUERY-STATUS` | Derived query by `status` | `ENV-A-JVM` | `SUPPORTED` | `PASS` | Tested matching and non-matching data |
| `PAGE-SORT` | `Page` sorted by timestamp and ID | `ENV-A-JVM` | `SUPPORTED` | `PASS` | Includes total count; deterministic order on test dataset |
| `DTO-NATIVE` | DTO projection in native | `ENV-A-NATIVE` | `UNKNOWN` | `NOT_RUN` | No matched source found yet and not executed |
| `AUDIT-UPDATE` | Record modifier on update | `ENV-A-JVM` | `SUPPORTED` | `FAIL` | Actual flow misses auditor; needs investigation |
| `DYNAMIC-TYPE` | Dynamic projection with a fixed type set | `ENV-A-NATIVE` | `LIMITED` | `BLOCKED` | No native artifact available yet for testing |

Valid conclusions from the hypothetical table:

- `AUDIT-UPDATE` failing is not enough to write "the store does not support auditing." Investigate the root cause in the actual flow.
- `DTO-NATIVE` has not been verified; do not borrow JVM projection results to flip it to `PASS`.
- `DYNAMIC-TYPE` has no run yet, so it cannot prove the application meets published limitations.
- `CRUD-ID` represents only the described ID generation and mapping, not every entity.

Invalid conclusions include "native is fully supported" or "if CRUD runs, all repositories are fine."

## 9. Organizing Sources and Evidence

### 9.1. Sources for Support Level

When applying this to a project, prioritize official sources matching the exact release:

1. Reference documentation of Commons and the store module.
2. Release notes, migration guides, and AOT/native docs for that version.
3. Provider, driver, or database documentation when they govern the capability.
4. API documentation for specific contracts.
5. Official issues or change logs if needed to explain limits not yet fully summarized.

Do not use Commons API documentation as sole proof of how a store translates queries. A closed issue also does not prove the fix is present in the artifact your project uses; check which release contains that change.

For each source, record:

- Title and direct URL to the relevant page or section.
- Version described by the source.
- Conditions or limitations derived from the source.
- Access or review date.

If a source is a continuously changing page, note that and prefer versioned documentation when available. A URL pointing only to a project homepage is usually insufficient for others to verify a specific conclusion.

### 9.2. Evidence for Verification Status

Execution evidence should answer:

- Which scenario was run, with what inputs and expectations?
- Which source revision or artifact was executed?
- Which environment, dependencies, and configuration were used?
- What results were observed?
- Were there any dataset or scenario limitations?

An "application started" log proves only that the app booted along a particular path. It does not prove a custom fragment, converter, or projection was executed.

With reactive repositories, creating a publisher does not guarantee the query executed. Evidence must include subscribing and observing the results or errors of the flow under test.

### 9.3. When Sources and Experiments Conflict

Preserve both pieces of information and document the discrepancy. For example:

> Release documentation confirms support for this scenario, yet the application run fails when instantiating the DTO. Cause not yet identified; inspect constructors, mapping, and metadata in the target artifact.

Do not delete the source to make the table look "clean," and do not ignore an actual failure merely because docs claim support.

## 10. Writing a Detailed Record for a Capability

Below is an illustrative structure for an entry inside the document. Values inside `<...>` are placeholders to fill in during actual use, not existing versions or evidence.

```yaml
capabilityId: PAGE-STATUS
behavior: "Fetch product page by status with deterministic ordering"
environmentId: "<locked-down environment ID>"
scope:
  storeModule: "<Spring Data module in use>"
  repositoryModel: "imperative"
  resultType: "Page<Product>"
  criteria: "status equals input parameter"
  ordering: "createdAt descending, id descending"
  assumptions: "dataset is not mutated during verification"
  exclusions: "no performance claims for large offsets"
declaredSupport:
  state: UNKNOWN
  source: null
  sourceVersion: null
  conditions: []
verification:
  state: NOT_RUN
  applicationRevision: null
  artifactId: null
  evidence: null
  checkedAt: null
maintenance:
  owner: "<responsible team>"
  reviewTrigger: "changes to dependencies, store, or queries"
```

This structure has several deliberate choices:

- `UNKNOWN` expresses missing evidence rather than defaulting to "unsupported."
- `NOT_RUN` preserves the fact that no verification has run yet.
- `null` represents missing data instead of fabricating an evidence link.
- `scope` keeps a single `PASS` from being interpreted beyond the tested scenario.
- `exclusions` isolates unproven aspects, such as large-offset performance.

Markdown, YAML, or another documentation format is merely presentation. The matrix's value lies in whether scopes, sources, and evidence are clear.

## 11. Applying to Commons Abstraction Groups

### 11.1. Repositories and CRUD

Specify domain type, ID type, and verified behaviors: insert, update, read, delete, or optimistic locking if used by the application. Do not collapse all operations into a single passing `save` cell.

For immutable models, the instance returned by the repository can matter to subsequent flows. The matrix should describe how the application consumes the result rather than checking only the input object.

### 11.2. Derived Queries

Record keywords, property paths, parameter types, and return types. A query on a single simple property does not prove support for all keywords or nested relationships.

If method names are processed by AOT, record the exact query forms evaluated. Handling one derived query does not represent every declared query or custom fragment.

### 11.3. Pagination, Sorting, and Scrolling

Distinguish `Page`, `Slice`, and scrolling mechanisms in use. For `Page`, criteria may include both content and total element count. For sorting, list allowed properties and tiebreaking rules if business logic requires deterministic ordering.

A single correct run on a small dataset does not prove large-offset queries meet performance targets. If performance is a criterion, keep a separate row or evidence with appropriate datasets and metrics.

### 11.4. Projections

Specify interface projections, DTO projections, projections with expressions, or dynamic projections. For dynamic projections, list the type set the application permits selecting.

Do not use a successful entity instantiation as evidence for DTO instantiation paths. In native images, different instantiation or proxy paths can have different metadata needs.

### 11.5. Auditing

State whether the operation is creation or update, timestamp fields, auditor type, and context source. Verifying that a timestamp was written does not prove the right modifier was recorded.

For reactive models, context conditions resolving the auditor must match the reactive execution path. Results from an imperative configuration cannot be transferred directly as evidence for a reactive configuration.

### 11.6. Mapping, Generated Accessors, and AOT

Separate the following capabilities if the project needs to evaluate them:

- Preparing configuration and metadata with Spring AOT.
- Initializing repository infrastructure in the target artifact.
- Optimizing or generating artifacts for queries supported by the store module.
- Instantiating entities and accessing properties through the corresponding mapping mechanism.
- Custom converters, resources, or reflection in application code.

Having a generated accessor does not by itself prove the entire repository was processed at build time. For JPA, separate the provider's materialization responsibilities from Commons' shared infrastructure.

## 12. Using the Matrix to Evaluate Upgrades

A version change is not just updating a number at the top of a document. It creates a new environment that must be compared against the current environment.

A sound workflow:

1. **Preserve the current baseline.** Keep complete records of the existing environment and evidence.
2. **Identify the target environment.** Lock down planned dependencies, providers, drivers, and artifact modes.
3. **Review relevant changes.** Look for new limits, API changes, newly supported features, or configuration requirements affecting active rows.
4. **Mark scope needing re-verification.** Keep old results as historical evidence rather than assigning them to the new combination.
5. **Execute relevant flows.** Prioritize changed features, custom code, and the target deployment path.
6. **Update conclusions.** Record new outcomes, remaining limitations, and rollout decisions.

You do not have to re-verify every unrelated capability after every minor change. However, when the environment combination changes, state clearly whether old evidence remains purely historical or has been re-confirmed on the new combination.

### Example Impacts of Different Change Types

| Change | Areas to Review |
| --- | --- |
| Upgrading Commons and store module together to a new set | Actual contracts used, repository initialization, and related queries |
| Changing provider or driver | Mapping, transactions, data types, and database behavior |
| Moving from JVM to native | Hints, proxies, reflection, resources, and custom code |
| Adding dynamic projections | Result type set and object instantiation paths |
| Replacing mutable entity with immutable entity | Constructors, mapping, IDs, and post-save return values |
| Adding user-based auditing | Auditor source, context, and create/update paths |
| Changing store | All assumptions about queries, mapping, and store-dependent features |

This impact table helps focus effort. It does not replace release migration guides or application-specific constraints.

## 13. Common Documentation Mistakes

| Mistake | Why It Misleads | How to Fix |
| --- | --- | --- |
| A single "Spring Data" column for all versions | Hides when features appeared and behavior changed | Tie conclusions to version combinations |
| Writing only `Yes/No` | Conflates official support, trials, and limitations | Separate support status from verification |
| Assuming stores with the same API share identical capabilities | Commons does not determine every query or mapping detail | Check the specific store module |
| Applying current docs to an older version | Conclusions may describe features absent from the running version | Use release-matched documentation |
| Marking `PASS` after a successful build alone | Behavior under evaluation was never executed | Tie evidence to data flows |
| Copying JVM results onto native | The two artifacts have different runtime conditions | Create separate scopes and evidence |
| Marking `UNSUPPORTED` when a source was not found | Turns missing information into a negative conclusion | Use `UNKNOWN` and note what needs verification |
| Marking `SUPPORTED` after using a custom fragment | Success may come from custom application code | Document conditions or extension variant separately |
| Using `NOT_APPLICABLE` for hard-to-fix failures | Masks unresolved issues | Use `FAIL`, `BLOCKED`, or `UNKNOWN` accurately |
| Omitting revision and environment | Evidence cannot be reproduced | Add artifact identifiers and execution conditions |
| Writing a whole major version as the verified scope | Overgeneralizes conclusions beyond the tested run | Record exact versions or evidence for any support range |

## 14. Maintaining the Matrix Without Making It a Burden

Maintain a single primary source document and link to evidence where appropriate. Avoid copying the same matrix into multiple docs that drift out of sync.

Practical guidelines:

- Track only capabilities actively used or planned for use.
- Use an environment table to avoid repeating long version strings in every row.
- Keep capability IDs stable so change history stays meaningful.
- Update when dependencies, configuration, mapping, or deployment paths change.
- Record review dates and owning teams per project conventions.
- Keep old evidence attached to old environments instead of overwriting history with new results.
- If dependency metadata or test outcomes are aggregated automatically, humans still need to evaluate scope and limits.

An aggregator can read an artifact version; it cannot automatically realize that a DTO projection with expressions lies outside the verified scope. Accordingly, automation is well suited for gathering data and spotting changes, while support conclusions must rest on feature semantics.

## 15. Practical Scenario

A team runs a product API on the JVM and wants to upgrade versions while moving to native. The API uses a derived query on `status`, sorted `Page`, a DTO projection, and modifier auditing.

The team proposes an initial table:

| Feature | JVM | Native |
| --- | --- | --- |
| Repository | Yes | Yes |
| Projection | Yes | Yes |
| Auditing | Yes | Yes |

This table lacks versions, store details, projection kinds, the meaning of "Yes", and evidence sources. It is insufficient for a deployment decision.

How to improve it:

1. Add descriptions of the current and target environments in the document, recording resolved dependencies and relevant providers/drivers.
2. Break repository down into the capabilities actually used: query by `status`, page with total count, permitted sorts, and CRUD with ID.
3. Track DTO projection and modifier auditing separately in both environments.
4. Populate support from exact release sources; keep unclear entries as `UNKNOWN`.
5. Set verification in the target environment to `NOT_RUN` until corresponding runs exist.
6. Once results arrive, record the artifact and criteria for each conclusion.

If native boots yet DTO projection fails, record `FAIL` for the DTO capability on native. Other capabilities keep statuses according to their own evidence. If the auditing flow has not run due to a missing authentication environment, record `BLOCKED` with the specific prerequisite; do not flip it to `PASS` simply because timestamps were populated in another flow.

As a result, the team knows precisely what has documented backing, what actually ran, and what still blocks the rollout decision.

## 16. Self-Check Questions

1. Why is a compiling repository interface insufficient to mark all features as supported?
2. When should `UNKNOWN` be used instead of `UNSUPPORTED`?
3. Is a feature having `SUPPORTED` declared support and `FAIL` verification contradictory?
4. Why keep JVM and native environments separate in the matrix?
5. What does a single passing projection run prove, and what does it fail to prove?
6. During a version upgrade, may you keep `PASS` without recording the environment of the old evidence?
7. How does a dependency compatibility matrix differ from a feature matrix?

### Suggested Answers

1. Compilation checks only type contracts; queries, mapping, drivers, and target environments still require verification.
2. When there is insufficient basis to conclude either supported or unsupported for the exact scope.
3. No. One is the documented claim from sources, the other is the application's actual outcome; investigate the root cause of failure.
4. The two modes have different execution conditions and metadata requirements; results do not transfer automatically between them.
5. It proves a specific scenario on the executed environment and artifact; it does not represent every projection kind, store, or version.
6. Do not assign old evidence to a new environment. Keep it as history and explicitly track re-verification status.
7. Dependency compatibility addresses component combinations; a feature matrix addresses specific behaviors and support conditions.

## 17. Criteria for a Usable Matrix

Another reader should be able to read every conclusion according to this template:

> Capability **X**, within scope **Y**, on environment **Z**, has support level **S** based on source **D**; the project has verification result **V** with evidence **E** and limitations **L**.

If any element is missing, the document should state what remains unknown. Separating support sources, environments, and evidence turns the matrix into a decision-making tool rather than a mere checklist of feature names.

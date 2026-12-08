# Interoperability

## 1. What Is Interoperability in DSL Design?

A DSL (*Domain-Specific Language*) is typically created to model a specific business domain or class of tasks. However, a DSL rarely operates in isolation. It must exchange data with other services, integrate into IDEs, generate client/server code, export workflow models to execution engines, read schemas from registries, or publish documentation for governance systems.

**Interoperability** is the ability of a DSL and its surrounding components to exchange data, models, or behavior with other systems in a manner that can be understood, verified, and maintained.

Interoperability is more than two systems both reading JSON or XML. Both sides must also agree on:
- Data structures.
- Value types and units.
- Identity of entities and operations.
- Semantics of fields, events, transitions, and errors.
- Versioning and compatibility.
- Security contexts and access permissions.
- Ordering, consistency, and delivery guarantees.
- Rules for handling constructs that cannot be represented in the target system.

For example, an order-processing DSL might export workflow models to BPMN, publish API contracts via OpenAPI, and emit events conforming to AsyncAPI. These three artifacts describe different facets of the same process with distinct purposes and semantics.

~~~text
                 DSL Source
                     |
                     v
              Canonical Model
                /    |    \
               /     |     \
              v      v      v
           BPMN    OpenAPI  Event Schema
              |       |        |
              v       v        v
          Workflow  API Tools  Message Broker
           Engine    /Clients  /Consumers
~~~

A well-designed DSL clearly establishes what serves as the source of truth, what is a derived representation, which details are preserved intact, and which require extensions or adapters.

## 2. Why Does a DSL Need Interoperability?

Interoperability lets a DSL fit into an existing engineering ecosystem instead of forcing every team onto a single tool.

Common goals include:
- Exchanging schemas across multiple services.
- Connecting the DSL to API gateways and service runtimes.
- Exporting workflows to external engines.
- Importing/exporting models via standard formats.
- Generating SDKs across multiple programming languages.
- Integrating with IDEs, debuggers, and language servers.
- Syncing event schemas with message brokers.
- Connecting metadata to catalogs or registries.
- Supporting migration to or from another platform.
- Sharing models between business analysts and developers.

### 2.1. Avoiding vendor lock-in

A stable interchange format makes switching tools or runtimes easier. However, exporting to an open format does not eliminate lock-in if vital semantics live solely in proprietary extensions or runtime quirks.

### 2.2. Reusing the ecosystem

When a DSL maps cleanly to established standards, projects can leverage existing:
- API documentation generators.
- Schema validators.
- Workflow engines.
- Message brokers.
- IDE plugins.
- Diagram editors.
- Code generators.
- Observability platforms.

### 2.3. Sharing responsibility across teams

Domain teams can author the DSL; API teams work with OpenAPI; event teams manage schema registries; operations teams run workflow engines. Interoperability lets each team use its preferred tools while sharing one contract.

### 2.4. Eliminating duplicate sources of truth

When each system redefines schemas and mappings independently, they drift apart. A versioned canonical model or contract source keeps derived representations synchronized.

## 3. Layers of Interoperability

Interoperability can be divided into distinct layers. Systems may succeed at one layer while failing at another.

| Layer | What must align | Example |
|---|---|---|
| Syntax | Representation and parsing | DSL source, JSON, YAML |
| Data | Fields, types, encoding, units | JSON Schema, Avro |
| Model | Relationships and domain structure | BPMN, UML, graph models |
| Semantic | Meaning of constructs | Retries, transactions, state transitions |
| Protocol | Message exchange rules | HTTP, gRPC, AMQP |
| Runtime | Execution behavior | Workflow engines, function runtimes |
| Tooling | Editors, diagnostics, navigation | LSP, debuggers |
| Operational | Identity, tracing, security, lifecycle | OAuth, trace context, auditing |

### 3.1. Syntactic interoperability

Two systems can read the same format or parse the same grammar. This confirms structural understanding, not shared meaning.

### 3.2. Data interoperability

Both sides agree on fields, types, encoding, nullability, precision, and units. For example, `Integer` and `Decimal` cannot be swapped casually if one side truncates values.

### 3.3. Model interoperability

Both systems understand entities and relationships at the modeling level—for instance, mapping a BPMN task to a DSL activity while specifying task type and participants.

### 3.4. Semantic interoperability

This is the hardest layer. Both systems must agree on actual behavior. For example, `retry count 3` could mean three total attempts or three retries after the initial attempt; left unspecified, two runtimes behave differently.

### 3.5. Protocol interoperability

Systems must agree on framing, authentication, request/response patterns, ordering, timeouts, errors, and delivery guarantees.

### 3.6. Operational interoperability

Systems must propagate correlation IDs, trace contexts, principals, tenants, policy versions, and audit metadata across service boundaries.

## 4. Choosing a Canonical Model and Source of Truth

One of the most consequential decisions is selecting which representation acts as the authoritative source.

### 4.1. DSL source as source of truth

In a text-first approach, DSL source files are primary. The compiler parses source into a canonical model and emits OpenAPI, BPMN, or code.

Pros:
- Easy to review in version control.
- Supports clean text diffs.
- Grammar and semantics are managed together.
- Generated artifacts are reproducible.

Limitations:
- Some users prefer editing visual diagrams or schemas directly.
- Visual layout metadata may need separate storage.

### 4.2. Canonical model as source of truth

Some platforms persist a strongly typed intermediate model as primary; DSL source and other formats act as projections or serializations of that model.

Pros:
- Multiple frontends can edit the same model.
- Multi-target mappings are straightforward to organize.
- Identities and metadata are shared directly.

Limitations:
- Model schemas and migrations must be managed.
- Text representations may not round-trip losslessly.
- Tooling must handle concurrent edits and merges.

### 4.3. External standard as source of truth

Projects may treat OpenAPI, BPMN XML, or Protobuf as primary, importing them into the DSL to attach extensions or business logic.

In this model, the DSL must track references to the original artifact and avoid silently overwriting fields owned by the external standard.

### 4.4. Multiple authoritative sources

Large systems often split ownership by domain:
- API contracts owned by the API team.
- Event schemas owned by the event platform.
- Workflow models owned by the process team.
- Identity policies owned by the security platform.

Define explicit ownership per field or artifact so two systems never claim authority over the same attribute.

### 4.5. Canonical model boundaries

The canonical model should not mirror every quirk of every target format. Include only genuinely shared concepts; store target-specific details in extension metadata.

## 5. Import, Export, and Transformation

Interoperability commonly relies on transformations between the DSL and external formats.

### 5.1. Import

Importing converts an external artifact into a model the DSL understands.

A typical pipeline:
1. Read the artifact.
2. Check encoding and format version.
3. Parse into the source format's syntax tree.
4. Resolve references.
5. Map to the canonical model.
6. Attach source provenance.
7. Validate semantics.
8. Emit the DSL representation or model artifact.

### 5.2. Export

Exporting converts the canonical model to a target format:
1. Select the target version.
2. Check feature compatibility.
3. Map constructs.
4. Serialize output.
5. Validate against the target schema/parser.
6. Generate a loss report.
7. Record provenance and source version.

### 5.3. Transformation pipeline

~~~text
External Artifact
       |
       v
Format Parser
       |
       v
Source Model
       |
       v
Mapping / Normalization
       |
       v
Canonical DSL Model
       |
       +----> Validation
       |
       v
Target Projection
       |
       v
Target Serializer
       |
       v
External Artifact
~~~

### 5.4. One-way vs. two-way transformation

One-way export works when the DSL is the source of truth and targets are derived artifacts.

Two-way transformation requires round-trip rules: when users edit target artifacts directly, changes must reconcile back into the DSL without corrupting semantics.

### 5.5. Lossless vs. lossy conversion

- Lossless: all required information is preserved intact.
- Lossy: certain constructs lack equivalents in the target.
- Partially lossless: core semantics survive while metadata or formatting is lost.

Export tools should state fidelity guarantees explicitly and report unmapped constructs.

## 6. Semantic Mapping Across Systems

Do not map merely by field names or node types—map underlying meaning.

### 6.1. Structural mapping

Structural mapping translates:
- Objects to records.
- Arrays to collections.
- Fields to properties.
- References to links.
- Nodes to activities.
- Edges to transitions.

### 6.2. Semantic mapping

Semantic mapping must account for:
- Required vs. optional.
- Null vs. absent.
- Default behavior.
- Evaluation order.
- Transaction boundaries.
- Retries and timeouts.
- Error propagation.
- Concurrency.
- Authorization.
- Idempotency.

### 6.3. Mapping table

Example construct mappings:

| DSL concept | Target concept | What to verify |
|---|---|---|
| Entity | Schema/record | Identity, keys, nullability |
| Operation | API operation | Method, route, security |
| Event | Message schema | Delivery, ordering, versioning |
| Workflow | Process model | Transition and gateway semantics |
| Rule | Decision/policy | Evaluation and priority |
| Type | Target type | Precision, format, constraints |
| Reference | Foreign reference | Identity and lifecycle |

### 6.4. Unsupported constructs

When a target cannot represent a construct:
- Reject the export.
- Emit an extension.
- Preserve opaque metadata.
- Skip with a warning if non-essential.
- Prompt the user for an explicit mapping.

Never silently drop constructs that affect execution or security.

### 6.5. Semantic equivalence

Two representations are equivalent when all contractually significant behaviors match within defined bounds. Comparing JSON shape or graph structure alone is insufficient.

## 7. Interoperability with Data Formats

DSLs frequently import and export standard data formats.

### 7.1. JSON

JSON is ubiquitous for APIs and configs. Clarify:
- Number precision.
- Null semantics.
- Unknown fields.
- Object key ordering if significant.
- Unicode escaping.
- Duplicate keys.
- Date/time formats.

JSON numbers carry neither decimal precision nor integer bit width; mapping into a typed DSL requires a schema.

### 7.2. YAML

YAML is convenient for configs yet introduces implicit scalar typing, anchors/aliases, and tags. Importers should restrict or standardize these features so different parsers agree.

### 7.3. XML

XML features namespaces, attributes, mixed content, and schema definitions. Mapping XML onto naive object models can lose element ordering, namespace identity, or attribute/element distinctions.

### 7.4. CSV

CSV lacks type metadata and nesting. Specify:
- Delimiters.
- Quoting/escaping rules.
- Header mapping.
- Character encoding.
- Null markers.
- Decimal/date formats.
- Duplicate column handling.

### 7.5. Protocol Buffers

Protobuf relies on field numbers and typed messages. When mapping DSL schemas:
- Keep field numbers stable.
- Never reuse reserved fields.
- Preserve optional/presence semantics.
- Maintain compatible enum evolution.
- Handle unknown fields properly.

### 7.6. Avro and schema registries

Avro supports writer/reader schema resolution. Define schema compatibility policies, default values, and logical types during import/export.

### 7.7. Database schemas

Mapping DSL entities to relational schemas requires handling:
- Primary/foreign keys.
- Nullability.
- Precision/scale.
- Indexes.
- Unique constraints.
- Transactions.
- Migrations.
- Referential actions.

A single DSL type does not necessarily map one-to-one to the same SQL type across all databases.

## 8. Interoperability with APIs and Service Protocols

A DSL may describe or generate service contracts.

### 8.1. OpenAPI

OpenAPI describes HTTP APIs: paths, methods, parameters, request bodies, responses, schemas, and security schemes.

The DSL must map clearly:
- Operation IDs.
- HTTP methods/paths.
- Parameter locations.
- Request/response schemas.
- Status codes.
- Security requirements.
- Examples.
- Deprecations.

If the DSL carries runtime policies or business semantics beyond OpenAPI, attach extensions or companion documentation.

### 8.2. gRPC and Protocol Buffers

gRPC defines service methods and typed messages. Mapping must consider:
- Unary RPCs.
- Client/server streaming.
- Bidirectional streaming.
- Deadlines.
- Metadata.
- Status codes.
- Cancellation.
- Authentication.

HTTP request/response semantics are not directly equivalent to gRPC streaming semantics.

### 8.3. GraphQL

GraphQL models schemas, object types, queries, mutations, and subscriptions. DSL mappings must define:
- Field resolvers.
- Null propagation.
- Input types.
- Enum behavior.
- Per-field authorization.
- Pagination conventions.
- Subscription delivery.

Do not mechanically map every REST endpoint into a GraphQL field without considering resource models and query semantics.

### 8.4. AsyncAPI and messaging

AsyncAPI describes message-driven interfaces. Map:
- Channels/topics.
- Publishers/subscribers.
- Message schemas.
- Protocol bindings.
- Correlation IDs.
- Delivery guarantees.
- Retry/dead-letter behavior.

### 8.5. HTTP, AMQP, and message brokers

Protocol adapters must handle framing, acknowledgements, redelivery, ordering, backpressure, and connection lifecycles. Successfully publishing an event to a broker does not mean a consumer processed it successfully.

## 9. Interoperability with Workflow and Modeling Standards

A DSL may model processes and export them to other notations or engines.

### 9.1. BPMN

BPMN defines events, activities, gateways, pools, lanes, sequence flows, and message flows. Mapping must distinguish:
- Exclusive/inclusive/parallel gateways.
- Boundary events.
- Timers.
- Compensation.
- Subprocesses.
- Message flows.
- Transaction behavior.

A generic flowchart node does not automatically equal a BPMN activity if semantics differ.

### 9.2. UML

UML spans class, activity, state machine, sequence, and component diagrams, each expressing a distinct viewpoint. Exporting a model as a class diagram does not preserve process execution semantics.

### 9.3. State machine formats

State machine mappings must preserve:
- State identity.
- Transition triggers.
- Guards.
- Entry/exit actions.
- Initial/final states.
- Composite states.
- History semantics, if present.

### 9.4. Petri nets

If the DSL models parallelism or resource synchronization, Petri nets can represent token flows while preserving concurrency and synchronization rules.

### 9.5. Target engine differences

Two workflow engines may both support the same BPMN version while differing in runtime extensions, transactions, retries, or compensation. Exporting to a standard format does not guarantee identical execution across engines.

## 10. Interoperability with Programming Languages and Runtimes

A DSL may invoke code written in other languages or emit target-language code.

### 10.1. Foreign function interfaces

An FFI or host binding must specify:
- Function identity.
- Parameter types.
- Return type.
- Calling convention.
- Ownership/lifetime.
- Error mapping.
- Threading behavior.
- Cancellation.
- Security capabilities.

### 10.2. Type mapping

Some types do not map directly:
- `BigInteger`.
- `Decimal`.
- `DateTime` with timezone.
- `Duration`.
- `Binary`.
- `Optional`.
- `Union`.
- Generic collections.
- Domain-specific value objects.

Provide adapters or wrapper types with documented semantics.

### 10.3. Nullability and optionality

One language uses null references, another uses `Option`/`Maybe`, and another uses field presence. Mapping must preserve distinctions among `missing`, `null`, and present values.

### 10.4. Error mapping

Exceptions, error results, status codes, and DSL diagnostics vary. Adapters should translate:
- Error categories.
- Stable codes.
- Safe messages.
- Retryability.
- Cause chains.
- Correlation IDs.

Never leak stack traces or secrets across public boundaries.

### 10.5. Memory ownership

When data crosses an FFI boundary, specify who owns buffers, who frees them, and whether objects may outlive callbacks. Ownership mistakes cause leaks or use-after-free bugs.

### 10.6. Threading and async

One runtime may be synchronous while another is asynchronous. Adapters must coordinate schedulers, callbacks, cancellation, and context propagation.

## 11. Identity, References, and Entity Resolution

Interoperability requires both systems to know which object on one side corresponds to which object on the other.

### 11.1. Stable IDs

Use stable IDs for:
- Entities.
- Schemas.
- Operations.
- Events.
- Workflows.
- Modules.
- Rules.
- Fields, when tracking compatibility.

Display names may change; identities should stay stable while semantics represent the same element.

### 11.2. Natural keys vs. surrogate keys

Natural keys come from the domain, such as country codes. Surrogate keys are generated identifiers such as UUIDs. Mappings must state which key joins or resolves references.

### 11.3. External references

A DSL model may reference external resources via URIs or registry IDs. Specify:
- Namespaces.
- Authorities.
- Versions.
- Resolution endpoints.
- Caching.
- Expiry.
- Access policies.

### 11.4. Duplicate identities

When importing two artifacts with matching IDs and differing contents, apply an explicit conflict policy. Never silently merge simply because IDs collide.

### 11.5. Identity migration

When changing ID schemes, provide aliases or migration mappings so legacy consumers keep resolving during transition periods.

## 12. Versioning and Compatibility

Interfaces often evolve independently from DSL source code. Version across multiple layers.

### 12.1. Format version

Defines serialization structure—for example, JSON document schema version 2.

### 12.2. Contract version

Defines public API/event interfaces and compatibility commitments.

### 12.3. DSL language version

Defines grammar and language semantics.

### 12.4. Runtime version

Can alter operational behavior, scheduling, or error mapping even when source files remain unchanged.

### 12.5. Backward compatibility

A change is backward-compatible when legacy consumers continue operating under guaranteed contracts. Adding an optional response field is generally safer than removing a field, though strict decoders may still reject unknown fields.

### 12.6. Forward compatibility

Older consumers handle newer artifacts within designed bounds—for example, ignoring unknown fields or preserving unknown enum values. Document policies explicitly.

### 12.7. Compatibility matrix

A matrix can capture compatibility:

| Producer | Consumer | Compatibility |
|---|---|---|
| Schema v1 | Reader v1 | Native |
| Schema v2 | Reader v1 | Only if changes are additive |
| Schema v1 | Reader v2 | Requires defaults/migration rules |
| Schema v2 | Reader v2 | Native |

Actual matrices depend on schema formats and project policies.

### 12.8. Deprecation and sunsetting

Fields, operations, or formats should be deprecated before removal, announcing:
- Replacements.
- Deprecation start date/version.
- Sunset date.
- Migration guides.
- Usage telemetry, if collected.
- Support owners.

## 13. Schema Evolution and Contract Governance

Schemas are often shared across multiple services, requiring structured governance.

### 13.1. Compatibility rules

Classify changes as:
- Additive.
- Breaking.
- Behavior-changing.
- Security-impacting.
- Documentation-only.

### 13.2. Schema registries

Registries store schema versions, compatibility policies, owners, and references. DSL tooling can resolve schemas by immutable ID or version.

### 13.3. Contract reviews

Reviews should check consumer impact, field semantics, privacy, retention, and migration paths. Compiling cleanly alone does not prove a contract is safe to ship.

### 13.4. Consumer-driven contracts

Consumers can publish assumptions they rely on from providers. Contract tests verify providers keep honoring those expectations.

### 13.5. Dependent artifact graphs

One schema may feed multiple endpoints, events, and workflows. Tooling should visualize the dependency graph to assess blast radius before changes land.

## 14. Security and Trust Boundaries in Interoperability

Every integration introduces a boundary where data and identities cross between systems.

### 14.1. Authentication across systems

Specify how identities are verified:
- OAuth/OIDC.
- Mutual TLS.
- Signed messages.
- Workload identities.
- API keys, where permitted by policy.

Never forward user tokens to unintended audiences.

### 14.2. Authorization propagation

When service A calls service B on a user's behalf, preserve actor/subject/delegation context per policy. Service B must enforce authorization against its own trust model.

### 14.3. Tenant context

Derive tenant IDs from verified identity or trusted routing context. Never trust a tenant field merely because it appears in a payload.

### 14.4. Data classification

Schemas can tag fields as:
- Public.
- Internal.
- Confidential.
- Restricted.
- Personal data.
- Secret.

Adapters and exporters must preserve classifications or apply policy-driven redaction.

### 14.5. Secret handling

Never serialize credentials into shared artifacts or logs. Pass secret references via secret manager identifiers rather than raw secret values.

### 14.6. Untrusted schemas and documents

Parsers must bound payload sizes, nesting depth, and external references. For XML, JSON, or YAML imports, defend against entity expansion, path traversal, unsafe tags, and parser resource exhaustion.

### 14.7. Supply chain

External schemas, plugins, and generators require version pinning, integrity verification, and trusted-source policies.

## 15. Reliability, Transactions, and Delivery Semantics

Networked interoperability rarely has one global transaction spanning all services.

### 15.1. At-most-once, at-least-once, and effectively-once

Message delivery guarantees may be:
- At-most-once: messages may be lost, never delivered twice per contract.
- At-least-once: duplicate delivery is possible.
- Exactly-once claims: typically hold only within narrow technical boundaries.
- Effectively-once: non-duplicate outcomes achieved via idempotency/deduplication.

The DSL must state real delivery guarantees instead of using vague "exactly-once" promises.

### 15.2. Idempotency

Side-effecting operations need idempotency keys or deduplication strategies under retries. Specify key scope, retention, and behavior when payloads differ.

### 15.3. Ordering

Events may be ordered per partition, per entity, or globally. Consumers should not assume global ordering unless the protocol guarantees it.

### 15.4. Transaction boundaries

A local database transaction does not span HTTP calls or broker publishes. Use patterns such as outbox, sagas, or compensation.

### 15.5. Sagas and compensation

In multi-service workflows, later failures may require compensating actions. Compensation is an explicit business operation, not automatic distributed rollback.

### 15.6. Timeouts and retries

Propagate timeouts; configure retries with backoff, jitter, retryable-error classification, and total deadlines. Unbounded retries amplify outages.

## 16. Adapters, Connectors, and Anti-Corruption Layers

Adapters translate between the DSL's model and external systems.

### 16.1. Adapter responsibilities

An adapter may handle:
- Protocol conversion.
- Data mapping.
- Type conversion.
- Identity resolution.
- Error translation.
- Authentication.
- Retries/timeouts.
- Observability propagation.

### 16.2. Anti-corruption layer

An anti-corruption layer shields the DSL domain model from external concepts and quirks.

For example, an external CRM returns status codes `1`, `2`, `9`. The DSL domain maps them to `Active`, `Suspended`, and `Archived` rather than leaking raw numeric codes throughout the DSL.

### 16.3. Adapter contracts

Adapters should declare:
- Input/output schemas.
- Supported versions.
- Mapping rules.
- Loss behavior.
- Timeouts/retries.
- Error models.
- Security requirements.
- Resource limits.

### 16.4. Connector lifecycles

Connectors require:
- Configuration.
- Credential acquisition.
- Health checks.
- Connection pooling.
- Reconnection.
- Graceful shutdown.
- Version upgrades.
- Credential revocation.

### 16.5. Avoid leaking vendor-specific types

Keep proprietary SDK types out of the domain model when portability matters. Adapters should translate into neutral or domain types.

## 17. Interoperability with IDEs and Developer Tools

A DSL can integrate with editors, language servers, debuggers, and build systems.

### 17.1. Language Server Protocol

LSP provides a shared protocol for:
- Diagnostics.
- Completion.
- Hover.
- Definitions.
- References.
- Rename.
- Formatting.
- Code actions.
- Semantic tokens.

The DSL language server maps source locations and semantic models onto LSP structures.

### 17.2. Debug Adapter Protocol

DAP lets IDEs talk to debuggers. Adapters map:
- Breakpoints.
- Stack frames.
- Variables.
- Step operations.
- Exception events.
- Runtime source locations.

### 17.3. Source maps

When a DSL generates Java, Kotlin, JavaScript, or bytecode, source maps tie runtime errors and debuggers back to DSL source lines.

### 17.4. Build integration

Build tools need to know:
- DSL source files.
- Dependencies.
- Generated outputs.
- Incremental invalidation rules.
- Compiler version.
- Diagnostic format.
- Cache keys.

### 17.5. Formatters and linters

Formatters and linters can operate on ASTs or canonical models. Ensure formatting preserves semantics and linter diagnostics map accurately to source spans.

## 18. Integration Performance and Scalability

Interoperability adds serialization, network, and transformation overhead.

### 18.1. Serialization cost

Large object graphs consume CPU and memory when serialized to JSON/XML/Protobuf. Use streaming or zero-copy techniques where appropriate.

### 18.2. Batching

Batch requests cut round trips at the cost of larger payloads and latency. Bound batch sizes and support partial failures.

### 18.3. Caching

Schemas and metadata can cache by immutable version. Include format version, tenant/namespace, and authorization context in cache keys whenever data is access-controlled.

### 18.4. Backpressure

Producers must respect consumer capacity. Streaming adapters should propagate backpressure and bound buffers.

### 18.5. Connection pools

Bound connection pool sizes, timeouts, and isolate pools per dependency so one slow integration cannot starve the entire runtime.

### 18.6. Bulkheads

Bulkheads isolate resource pools per integration or workload so one failing dependency does not take down every connector.

## 19. Cross-System Observability and Traceability

A single request can traverse the DSL runtime, API gateways, services, and message brokers. Steps must remain traceable end to end.

### 19.1. Correlation IDs

Correlation IDs tie together logs belonging to one business operation. Propagate them across HTTP headers, message metadata, and workflow contexts.

### 19.2. Distributed tracing

Trace contexts connect spans across services. Adapters must propagate standard trace headers rather than starting disconnected root traces.

### 19.3. Semantic attributes

Traces can record:
- DSL operation ID.
- Workflow ID.
- Schema version.
- Adapter name/version.
- External service.
- Retry attempt.
- Tenant classification, if permitted by policy.

### 19.4. Error mapping

When downstream calls fail, adapters should record the error category and source system rather than collapsing everything into a generic integration error.

### 19.5. Data privacy

Keep sensitive payloads and secrets out of traces and logs. Record payload sizes, schema IDs, and redacted fields instead of raw bodies.

## 20. Testing Interoperability

An adapter can pass unit tests yet fail against real external systems.

### 20.1. Mapping tests

Verify field, type, enum, nullability, identity, and semantic mappings.

### 20.2. Round-trip tests

Export and re-import artifacts, comparing canonical models within guaranteed bounds. For lossy conversions, verify the loss report.

### 20.3. Contract tests

Consumer/provider contract tests verify both sides agree on schemas and behaviors.

### 20.4. Protocol integration tests

Test against real or compatible brokers, gateways, and services to verify framing, authentication, retries, ordering, and timeouts.

### 20.5. Compatibility matrix tests

Test supported producer/consumer version combinations, including old reader/new writer and new reader/old writer pairs where required.

### 20.6. Negative tests

Test:
- Unknown fields.
- Unknown enums.
- Missing required fields.
- Invalid schema versions.
- Unsupported features.
- Duplicate identities.
- Unauthorized references.
- Timeouts.
- Partial failures.
- Malformed payloads.

### 20.7. Fault injection

Simulate network partitions, slow responses, duplicate deliveries, out-of-order events, broker outages, and connector restarts.

### 20.8. Golden artifacts

Maintain sample artifacts and expected canonical models to detect mapping drift across compiler or adapter updates.

## 21. Governance and Integration Contract Management

Interoperability requires clear ownership and change processes.

### 21.1. Contract ownership

Every API, event schema, or external mapping needs a clear owner responsible for compatibility, documentation, and deprecation.

### 21.2. Registries and catalogs

Registries can track:
- Schema IDs.
- Versions.
- Owners.
- Compatibility policies.
- References.
- Deprecation status.
- Security classifications.

### 21.3. Change reviews

Evaluate changes for:
- Consumer impact.
- Semantic drift.
- Security impact.
- Migration cost.
- Runtime support.
- Rollback plans.

### 21.4. Deprecation processes

Announce deprecations early, track usage, provide replacements, and allow sufficient migration windows. Do not delete an interface simply because the producer moved on.

### 21.5. Documentation

Integration docs should document supported versions, mapping limitations, examples, error behavior, auth requirements, and operational ownership.

## 22. Common Mistakes

1. **Translating syntax only:** data parses cleanly while semantics diverge.
2. **Lacking a source of truth:** DSL and external schemas drift apart.
3. **Mapping by name alone:** identically named fields are assumed to share meaning.
4. **Ignoring nullability:** absent and null collapse together.
5. **Dropping stable identities:** references break across renames or re-imports.
6. **Silent data loss:** target format lacks a construct and the exporter drops it quietly.
7. **Unversioned mappings:** the same artifact yields different outputs after an upgrade.
8. **Assuming exactly-once:** duplicate deliveries trigger duplicate side effects.
9. **Not propagating deadlines:** downstream work continues after the caller times out.
10. **Not propagating security context:** downstream services lose track of the real actor.
11. **Using vendor-specific types in the domain model:** destroys portability.
12. **Omitting an anti-corruption layer:** external quirks leak into the DSL.
13. **Skipping compatibility matrix tests:** old and new clients fail together.
14. **Caching without tenant/version keys:** stale or cross-tenant schemas get served.
15. **Missing ownership:** nobody takes responsibility when contracts shift.
16. **Omitting loss reports:** users mistakenly assume exports preserve all semantics.

## 23. Process for Designing DSL Interoperability

A practical workflow:

1. **Identify connected systems:** APIs, databases, workflow engines, brokers, IDEs, or code generators.
2. **Identify use cases:** import, export, runtime invocation, event exchange, or two-way editing.
3. **Select the source of truth:** DSL source, canonical model, or external contract.
4. **Define canonical concepts:** identity, types, operations, events, resources, and relations.
5. **Select target standards:** OpenAPI, AsyncAPI, JSON Schema, Protobuf, BPMN, UML, or suitable formats.
6. **Write semantic mappings:** types, nullability, errors, transactions, retries, ordering, and security.
7. **Define fidelity:** lossless, partially lossless, or lossy; emit reports for unsupported constructs.
8. **Design adapter boundaries:** protocols, credentials, timeouts, retries, cancellation, and resource limits.
9. **Manage identities and references:** stable IDs, namespaces, versions, and resolution.
10. **Establish compatibility policies:** backward/forward compatibility, deprecation, and migration.
11. **Secure trust boundaries:** authentication, authorization, tenants, classification, and secret handling.
12. **Integrate tooling:** LSP, DAP, source maps, builds, and documentation.
13. **Add observability:** correlation, tracing, metrics, and safe logging.
14. **Test thoroughly:** mapping, round-trip, contract, protocol, compatibility, and fault injection.
15. **Establish governance:** owners, registries, reviews, and deprecation lifecycles.
16. **Roll out per integration:** measure performance, monitor errors, and expand once contracts stabilize.

## 24. Conclusion

Interoperability enables a DSL to exchange data, models, and behavior with external systems. True integration requires more than a shared file format: both sides must align on types, identities, semantics, protocols, versions, security, and operational behavior.

Design should establish the source of truth, canonical model, mapping rules, and import/export fidelity. Adapters must guard trust boundaries, handle timeouts/retries/cancellation, propagate identity and trace contexts, and explicitly report anything that cannot be represented. Schema governance, compatibility testing, round-trip checks, and clear ownership keep integrations durable as systems evolve. When syntax, data, model, semantic, protocol, and runtime layers are designed deliberately, a DSL connects seamlessly with the broader toolchain without compromising the meaning of its domain model.

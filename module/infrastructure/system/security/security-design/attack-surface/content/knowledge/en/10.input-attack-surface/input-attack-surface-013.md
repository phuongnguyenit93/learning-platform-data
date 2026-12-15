# Untrusted deserialization

## Learning objectives

After this lesson, you will be able to:

- Explain serialization and deserialization, and identify why externally received data must be treated as untrusted.
- Recognize deserialization points across APIs, queues, caches, uploads, sessions, import/export, and service-to-service communication.
- Distinguish risks of plain data formats from formats capable of instantiating objects, dynamic types, or invoking constructors.
- Recognize risks of remote code execution (RCE), gadget chains, type confusion, control bypasses, and denial of service.
- Select safe parsers and libraries, restrict data types, validate schemas, and enforce size/depth limits.
- Design trust boundaries, integrity verification, versioning, and error handling for deserialized data.
- Test and monitor deserialization points within an approved scope.

## 1. What are serialization and deserialization?

**Serialization** is the process of converting in-memory data or state into a representation that can be stored or transmitted, such as JSON, XML, YAML, Protocol Buffers, or a custom binary format.

**Deserialization** is the process of reading that representation and converting it back into data, structures, or objects that an application can use.

For example, a service may serialize order details into JSON before publishing to a message queue. The consuming worker deserializes the JSON into data structures to continue processing. Another application might serialize session state into a cache and read it back on the next request.

Deserialization is common and necessary. Risk emerges when an application processes untrusted-party data using parsers capable of constructing complex objects, instantiating arbitrary types, invoking constructors, or triggering side effects during reading.

Some formats primarily express simple data. Other formats or libraries can reconstruct objects by class name, dynamic types, references, and internal state. This distinction heavily influences risk severity.

### 1.1. Why can untrusted data be dangerous?

During deserialization, an application does more than read bytes. It may:

- Allocate objects and nested structures.
- Choose data types or classes based on payload metadata.
- Invoke constructors, setters, hooks, or callbacks per library behavior.
- Reconstruct references among objects.
- Parse complex structures, archives, or expressions.
- Trigger logic in subsequent steps when objects are used.

If the sender controls structure or instantiated types, data can cause the application to execute unintended behavior. In some ecosystems, existing classes in the application or dependencies form a gadget chain: a sequence of behaviors triggered when objects are reconstructed or used, potentially leading to code execution, file access, or unauthorized actions.

Even when a parser executes no code, oversized, overly deep, or resource-intensive structures can exhaust CPU, memory, stack, or disk.

### 1.2. Deserialization is part of the attack surface

Common locations include:

- APIs receiving JSON, XML, YAML, or binary payloads.
- Message queues, event buses, streams, and webhooks.
- Caches, session stores, and data persisted across requests.
- Uploads/imports of configuration files, documents, backups, or business data.
- RPC and service-to-service communication.
- Cookies or tokens carrying serialized state.
- Job schedulers, workers, and batch jobs.
- Admin tools, plugins, extensions, and integration systems.
- Mechanisms reading objects from databases or storage repositories.

Do not inspect only Internet-facing endpoints. An internal message can originate from public input; caches can be written by another service; queues can hold old messages from previous application versions.

## 2. Trust boundaries and data sources

Identify who can create, modify, forward, or replay data before the application deserializes it.

### 2.1. Data sources

| Source | Example | What to verify |
|---|---|---|
| Public client | Browser, mobile app, API consumer | Sender may control entire body and metadata |
| Partner | Webhooks, file imports, API integrations | Identity, signature, schema, and send permissions |
| Message broker | Queues, topics, event streams | Producers, consumers, ACLs, retention, and message replay |
| Cache/session | Redis or distributed cache | Which components hold write access, key namespaces, and integrity |
| Storage/files | JSON, XML, YAML, backups, archives | Origin, format, parser, and modification permissions |
| Internal service | RPC or payload from another workload | Workload identity, permissions, and compromise potential |
| Configuration pipeline | Deployment manifests, plugin configs | Approvers, provenance, and integrity |

A source residing inside a private network is not automatically trusted. Trace data provenance and every component permitted to write to it.

### 2.2. Trust boundaries in a flow

For example, an API receives JSON and pushes a message into a queue. A worker reads the message and builds a business object. Boundaries include:

1. Client to API gateway.
2. Gateway to request-receiving service.
3. Service to message broker.
4. Broker to worker.
5. Worker to database or downstream services.

Each boundary needs defined authentication, authorization, schema, versioning, integrity, and resource limits. Never assume that because data was checked at the API, downstream consumers can skip verification. Messages may arrive from other producers or be replayed from older sources.

### 2.3. Data classification

Distinguish:

- **Trusted internal data:** data created and protected inside a controlled domain with clear write permissions.
- **Untrusted external data:** data from users, partners, or uncontrolled sources.
- **Derived data:** data transformed from another source that may still carry untrusted content.
- **Authenticated data:** data with verified sender provenance.
- **Integrity-protected data:** data protected by tampering-detection mechanisms.

Data with a signature or MAC still requires schema validation and bounds checks. Integrity does not prove content is safe or business-appropriate.

## 3. Risk categories of untrusted deserialization

| Risk category | Description | Impact |
|---|---|---|
| Arbitrary object instantiation | Payload dictates instantiated types or classes | Unexpected object creation, triggering dangerous behavior |
| Gadget chains | Existing behaviors in classes/dependencies chained during deserialization or object use | Can lead to RCE or unauthorized operations |
| Type confusion | Data interpreted as an out-of-contract type | Bypassed checks, logic flaws, or security bugs |
| Unsafe callbacks/hooks | Parser invokes constructors, setters, hooks, or side-effecting callbacks | File writes, network calls, or unintended state changes |
| Validation bypass | Checks applied to only one type or processing path | Dangerous objects traverse alternate paths |
| Denial of service | Large payloads, deep nesting, cyclic references, or complex structures | Exhausts CPU, memory, stack, or disk |
| Prototype pollution | Object data alters inherited properties in prototype-based runtimes | Alters behavior or conditional checks |
| Data tampering | Objects restored with sender-controlled internal fields | Alters role, owner, price, state, or permissions |
| Parser differential | Two layers parse the same payload differently | Validation at one layer mismatches usage in another |
| Information disclosure | Parser errors or object hooks reveal paths, config, or data | Internal info leakage |

RCE is a severe consequence, yet not the sole risk. A payload that merely alters a role or business state without executing code still causes major impact.

## 4. Object deserialization and gadget chains

### 4.1. Object graphs

An object can hold other objects, references, collections, and type metadata. When reconstructing an object graph, libraries may instantiate many objects matching the payload's described structure.

If an application allows payloads to specify arbitrary types, senders can pick classes present anywhere in the runtime or dependencies. Some classes trigger automatic behavior upon creation, restoration, or access.

### 4.2. Gadget chains

A gadget is an existing behavioral fragment inside a class or library. A gadget chain is a sequence of behaviors chained together to produce unintended side effects when an object is deserialized or used.

Risk depends on:

- Which classes exist on the classpath or runtime.
- How the serialization library restores types and state.
- Constructors, callbacks, setters, or methods with side effects.
- Privileges of the deserializing process.
- Reachability to filesystems, networks, secrets, and internal services.
- Framework and dependency versions.

You cannot conclude a system is safe merely because the application wrote no dangerous classes itself. Dependencies can introduce classes with sensitive behaviors.

### 4.3. Reducing risk

- Never deserialize arbitrary object graphs from untrusted sources.
- Use plain data structures or explicitly defined DTOs.
- Restrict allowed types via allowlists where object serialization cannot be removed.
- Avoid constructors, setters, or callbacks with side effects during data restoration.
- Keep frameworks and dependencies patched; remove unnecessary classes.
- Run parsers inside least-privilege processes or sandboxes when complex formats are unavoidable.
- Never run deserialization workers with system admin privileges or broad secret access.

## 5. JSON: data format does not mean automatically safe

JSON is well-suited for APIs because it represents objects, arrays, strings, numbers, booleans, and null. Standard JSON parsers typically create basic data structures without instantiating arbitrary classes like native object serialization mechanisms.

However, JSON can still pose risks:

- Oversized or overly deep payloads exhausting resources.
- Duplicate keys handled differently across parsers.
- Loose schemas admitting unexpected properties.
- Mistyped values silently coerced or interpreted inconsistently.
- Objects merged into runtime structures causing prototype pollution.
- Valid JSON data still causing SQL injection, XSS, or mass assignment when consumed.

### 5.1. Schema validation

Define a schema for each endpoint or message type:

- Required and optional fields.
- Data types, min/max, precision, and lengths.
- Supported enums and patterns.
- Limits on element count, depth, and size.
- Policy for unrecognized fields.
- Versioning and compatibility rules.

For sensitive data, reject out-of-contract fields or ignore them under a clearly defined policy. Never auto-bind JSON onto domain models holding internal properties.

### 5.2. Duplicate keys and parser consistency

A JSON object can repeat the same key multiple times. Different parsers may pick the first value, pick the last value, or error. If the gateway inspects one value while the backend consumes another, validation can be bypassed.

For critical fields, use parsers with deterministic behavior and reject duplicate keys when possible. Ensure all layers apply identical rules.

### 5.3. Prototype pollution

In JavaScript, exercise caution when merging untrusted objects into configuration objects or prototype-bearing objects. Accept only allowed properties, use safe data structures, and avoid uncontrolled recursive merges. Never let request data drive runtime configuration or access permissions.

## 6. YAML and configuration loaders

YAML supports rich data types, anchors, aliases, and tags. Certain loaders can instantiate special objects or restore types from tags. Behavior depends on library and loader mode.

### 6.1. Safe loading

When reading YAML from untrusted sources, use the library's safe loader in a maintained version. Safe loaders typically restrict created objects to basic data types instead of instantiating arbitrary classes.

Python example with PyYAML:

~~~python
import yaml

with open("settings.yml", "r", encoding="utf-8") as stream:
    data = yaml.safe_load(stream)
~~~

This example illustrates only picking a safe loader. After loading, still validate schema, types, size, depth, and allowed values. Never use unsafe loaders on user data or externally imported files.

### 6.2. Anchors, aliases, and nested structures

Aliases or repeated structures can amplify data size upon expansion. Cap input size, node count, depth, and parse duration. Inspect library settings to understand alias handling and resource limits.

### 6.3. Privileged configurations

If YAML governs permissions, endpoints, plugins, or deployment commands, verify origin, require change approvals, and enforce strict schema validation. A syntactically valid config file can still open permissions or alter trust boundaries unexpectedly.

## 7. XML and safe parsers

XML has tree structures, namespaces, entities, and external resource references. Unsafe parser configurations can lead to XML External Entity (XXE), local file access, SSRF, or heavy resource consumption.

### 7.1. External entities and DTDs

If the application does not require DTDs or external entities, disable them in the parser. Never let parsers automatically fetch resources from files or URLs specified by the payload. If special XML features are required, restrict sources and use libraries with explicit security configuration.

### 7.2. Parser limits

- Limit document size.
- Limit depth and node count.
- Limit or disable unneeded entity expansion.
- Enforce time and memory caps.
- Prevent parsers from accessing networks or filesystems unnecessarily.
- Verify namespaces and schemas per contract.
- Avoid dynamically fetching schemas or DTDs from untrusted sources.

### 7.3. XML is not trusted simply because it has a schema

Schema validation confirms structure and types against the schema. It does not prove the sender is authorized to submit data, content is harmless, or values fit business logic. Perform origin authentication, authorization, and business validation separately.

## 8. Binary formats and native serialization

### 8.1. Java native serialization

Java native serialization can reconstruct object graphs from class metadata. Deserializing untrusted data with this mechanism carries gadget chain and unintended execution risks.

Prefer simple data formats and explicit DTOs over native object serialization across trust boundaries. If legacy systems require it, restrict permitted classes via appropriate filtering mechanisms, cap stream size/depth/references, remove unnecessary classes, and run with least privilege. Class filters are a mitigation layer, not a replacement for avoiding untrusted object deserialization.

### 8.2. Python pickle

Pickle can invoke arbitrary behaviors during object reconstruction. Never call `pickle.loads` or `pickle.load` on data from users, partners, or unauthenticated sources. Use JSON, plain data formats, or schema-based formats when exchanging data.

If pickle is restricted strictly to an internal boundary, protect write access to the source, verify provenance, isolate the process, and assess risks if cache/storage is compromised. Never assume cached data is trusted merely because it sits on a private network.

### 8.3. PHP serialization

PHP `unserialize` can restore objects and trigger magic methods such as `__wakeup` or `__unserialize` depending on classes present. Avoid using it on untrusted data. Prefer JSON or plain data formats; if legacy compatibility forces its use, restrict allowed classes, authenticate sources, and audit magic methods and dependencies.

### 8.4. .NET BinaryFormatter

`BinaryFormatter` is unsafe for untrusted data and is marked obsolete in modern .NET platforms. Never use it for data from clients, file imports, queues, or external sources. Migrate to schema-backed formats like JSON or Protocol Buffers with explicit DTOs and validation.

### 8.5. Node.js and object reconstruction

JSON parsing normally creates basic data objects, yet risks emerge when apps merge input into prototype-bearing objects, invoke constructors by payload-supplied names, or use libraries reconstructing arbitrary classes. Never use `eval` or equivalents to turn data into code. Map only allowed fields onto server-controlled application objects.

## 9. Protocol Buffers and schema-based formats

Protocol Buffers, Avro, and similar formats use schemas to define field types and data encoding. They reduce ambiguity compared to arbitrary object serialization, yet still require validation and limits.

Points to evaluate:

- Schema version and producer/consumer compatibility.
- Unknown fields and how older versions handle newer data.
- Limits on message size, repeated field counts, and depth.
- Numeric types, enums, and default values.
- Authorization per message and producer source.
- Parser versions, resource limits, and error handling.

Schemas do not replace authorization. A schema-valid message can still request changing an account, role, or state that the producer lacks permission to alter.

### 9.1. Versioning

Attach explicit schema versions or message types. Consumers must specify supported versions and explicit behavior for unrecognized versions. Never guess versions from ad-hoc structure or fall back to another parser.

### 9.2. Unknown fields

Decide whether unknown fields are ignored or rejected. For messages controlling permissions or sensitive transactions, rejecting out-of-contract fields helps avoid misinterpretation. In systems needing forward compatibility, unknown fields may be preserved without ever executing or interpreting them as permissions.

## 10. Integrity, authenticity, and provenance

Integrity and provenance help determine whether data was altered or came from an authorized producer. However, they do not replace safe parsers.

### 10.1. Message authentication

TLS, message authentication codes (MACs), digital signatures, or broker authentication mechanisms can protect messages between producers and consumers.

Verify:

- Producer identity is authenticated.
- Signatures/MACs cover all protected content and metadata.
- Keys are managed, rotated, and revocable.
- Timestamps, nonces, or message IDs support replay prevention.
- Audiences or consumers are bound when required.
- Keys are never taken from the unverified payload itself.

### 10.2. Do not equate signatures with safe content

A validly signed message can still contain:

- Schema-invalid data.
- Values exceeding business limits.
- Disallowed types or fields.
- Parser-DoS-inducing content.
- Disallowed commands or URLs.
- Requests exceeding producer permissions.

Therefore, even after verifying origin and integrity, still parse with safe parsers, validate schemas, and enforce authorization.

### 10.3. Provenance and processing chain

Record origin, service producer, schema version, timestamps, message ID, and traversal path through queues or storage. When forwarding a payload, preserve provenance metadata without trusting self-declared provenance fields from clients.

## 11. Deserialization in queues, caches, and sessions

### 11.1. Message queues

Queues can carry messages from multiple producers and consumers. Enforce:

- ACLs per producer/consumer and topic.
- Managed schema registries or message contracts.
- Identity and provenance verification for messages.
- Limits on message size, batch size, retries, and retention.
- Replay or duplicate-processing protection via message IDs/idempotency.
- Isolation of failing messages into controlled dead-letter queues.
- No deserialization of native objects from untrusted producers.

A previously valid message can become invalid when schemas or business states change. Consumers must verify current version and state.

### 11.2. Caches

Caches are often treated as internal data, yet multiple services may share write access or caches may be reachable over the network. If a cache stores serialized objects, cache write access equals the ability to inject data into deserialization flows.

Separate namespaces, credentials, and permissions per service; restrict arbitrary writes; validate data across trust boundaries; set TTLs; and never use caches as authoritative sources for sensitive roles or privileges without verification.

### 11.3. Sessions

Sessions are stored in cookies, databases, or distributed stores. If session payloads are serialized, protect integrity and issuing origin. Never deserialize arbitrary objects from client-controlled cookies. For stateless cookies, use library-supported signing or encryption and verify version, expiration, and audience/context.

Never place special privileges inside sessions without revocation mechanisms or state checks when needed.

## 12. Resource limits and parser hardening

Even parsers that do not instantiate arbitrary objects can be abused to cause denial of service.

### 12.1. Limits to enforce

- Maximum raw input size.
- Nesting depth and node/object count.
- Array/repeated field element count.
- String and key lengths.
- Reference count and object graph size if supported by format.
- Decompressed size.
- Parse duration and CPU budget.
- Memory, stack, and disk quotas.
- Concurrent messages and worker concurrency.

Enforce limits before and during parsing when supported by the library. Checking only after allocating the entire object graph may already be too late.

### 12.2. Compression and archives

If data is compressed, cap both compressed and decompressed sizes. Archives can hold many entries, abnormal paths, or nested structures. Never extract to payload-chosen paths; use dedicated work directories and enforce path containment.

### 12.3. Timeouts and cancellation

Set deadlines on parsers and workers. When exceeded, abort processing and release resources. Cap retries; never let malicious messages spin up infinite retry loops.

### 12.4. Isolation

For complex formats or parsers with bug histories, process inside isolated processes/containers with least privilege, restricted filesystems, and blocked network egress when unneeded. Isolation limits blast radius if a parser is exploited, though it does not replace library updates and validation.

## 13. Parser errors and safe failure handling

Parsers can fail due to malformed syntax, incompatible versions, missing fields, or exceeded bounds.

Rules:

- Fail closed: data failing parsing or validation never enters business processing.
- Never automatically fall back to weaker parsers or unsafe modes.
- Never ignore signature or integrity errors to keep running.
- Never return stack traces, classpaths, file paths, or secrets to clients.
- Distinguish malformed input, unsupported formats, integrity failures, and resource limits.
- Preserve correlation IDs for traceability.
- Route failing messages to quarantine/dead-letter queues per policy.
- Cap retries and prevent poison messages from looping.

Never log full payloads when they may hold tokens, PII, or sensitive data. If evidence retention is required, use access-controlled, encrypted storage with explicit retention.

## 14. Logging, monitoring, and incident response

### 14.1. Events to log

- Parser, format, and library version.
- Source identity, producer/client, and consumer/service.
- Message ID, request ID, or correlation ID.
- Schema version and message type.
- Parsing, validation, and integrity check outcomes.
- Safe error-code rejection reasons.
- Size, depth, or element counts as needed.
- Parse duration and resource usage.
- Dead-lettering, retries, quarantines, and policy changes.

Never log secrets, raw credentials, or full sensitive payloads.

### 14.2. Signals warranting alerts

- Spikes in parse errors or dead-lettered messages.
- Parse durations or memory usage exceeding baseline.
- Messages with abnormal sizes, depths, or reference counts.
- Unauthorized producers publishing to topics.
- Out-of-list schema versions or message types.
- Disallowed classes/types appearing in legacy serialization.
- Parsers or dependencies with unresolved security advisories.
- Anomalous cache/session changes or unknown writers.
- Frequent worker restarts or sudden queue backlog spikes.

### 14.3. Incident response

1. Identify affected parsers, services, queues/topics, caches, or endpoints.
2. Preserve logs, message IDs, schema versions, checksums, and producer sources.
3. Quarantine suspicious messages or writers.
4. Determine where payloads were deserialized and whether side effects occurred.
5. Audit process permissions, filesystems, networks, secrets, and service accounts.
6. Revoke compromised credentials or producer identities.
7. Patch parsers/dependencies, disable unsafe deserialization, or enforce allowlists.
8. Inspect replayed messages, caches, and persisted data.
9. Verify other consumers no longer accept dangerous formats or classes.
10. Update inventory, threat models, and testing procedures.

If signs of RCE exist, treat as a host/workload compromise: assess execution scope, reachable credentials, and lateral movement paths.

## 15. Scoped untrusted deserialization testing

Testing must define target apps, endpoints, queues/topics, caches, formats, parsers, versions, environments, and resource caps. Use only benign test data in approved environments. Never send exploit payloads to third-party systems or out-of-scope dependencies.

| Category | Cases to verify | Expected outcome |
|---|---|---|
| Format allowlist | Out-of-contract format | Rejected |
| Schema | Missing fields, wrong types, extra fields | Handled per policy; sensitive fields never bound |
| Type handling | Disallowed type/class | Rejected or never instantiated |
| Parser safety | YAML/XML parsers run in safe mode | No arbitrary object instantiation or external resource access |
| XML entities | Unneeded external entities/DTDs | Disabled or bounded |
| Object graph | References, nesting, or nodes exceed bounds | Rejected cleanly |
| Size | Payload or decompressed size exceeds cap | Rejected prior to resource exhaustion |
| Duplicate fields | JSON/XML has duplicate or ambiguous fields | Deterministic parser behavior; rejected if required |
| Integrity | Bad signature/MAC or untrusted producer | Rejected |
| Replay | Replayed message ID or session payload | Detected or handled idempotently |
| Legacy serialization | Untrusted Java/PHP/.NET/Python native formats | Not deserialized or strictly bounded per legacy policy |
| Error handling | Parser failure or timeout | Fails closed without exposing internal details |
| Queue | Out-of-allowlist producer or poison message loop | Blocked/quarantined, retries bounded |
| Logging | Payload holds secrets or PII | Raw payloads/credentials omitted from logs |
| Dependency | Parser version has known vulnerability | Assigned owner and upgrade plan |

### 15.1. Re-testing after changes

Re-evaluate when:

- Changing parsers, serializers, or frameworks.
- Adding formats, plugins, or schema versions.
- Changing queues, caches, session stores, or import pipelines.
- Enabling type metadata or polymorphic deserialization.
- Changing size, depth, or timeout limits.
- Changing write permissions on storage or message brokers.
- Changing signature, MAC, or provenance verification.
- Upgrading dependencies affecting deserialization behavior.

Every finding must link data source, parser, version, consumer, evidence, owner, and re-verification outcome.

## 16. Example: worker processing order messages

Suppose an API receives JSON orders and publishes messages to a queue. A worker deserializes each message, validates it, and writes the order to the database.

### 16.1. Message contract

Messages carry only supported business fields:

- `message_id`: unique identifier.
- `schema_version`: schema version.
- `customer_reference`: customer reference.
- `items`: list of product IDs and quantities.
- `requested_at`: request timestamp.

Fields such as `is_admin`, `approved`, `unit_price`, `tenant_id`, or processing rights are never taken directly from the message when the server must determine them.

### 16.2. Processing flow

1. API authenticates caller and authorizes customer/order context.
2. API validates schema, types, size limits, and values.
3. Producer publishes the message with broker-verified identity.
4. Worker verifies message origin and schema version.
5. Worker parses JSON with a standard parser, capping depth and size.
6. Worker verifies `message_id`, duplicates, and idempotency.
7. Worker retrieves prices and customer status from authoritative sources.
8. Worker enforces business rules inside a transaction.
9. Worker records outcomes and audit events.
10. Invalid messages move to a dead-letter queue per policy without infinite retries.

### 16.3. Layered controls

| Layer | Control |
|---|---|
| Producer | Authentication, authorization, and schema |
| Broker | ACLs, topic isolation, retention, and message size |
| Integrity | TLS, producer identity, or signatures/MACs when needed |
| Parser | Standard JSON parser, depth/size limits, and duplicate-key policy |
| Domain | DTO allowlist, business validation, and object authorization |
| Processing | Idempotency, transactions, and retry caps |
| Operations | Dead-letter queues, logging, alerts, and incident response |

This example demonstrates that while standard JSON parsers do not instantiate arbitrary classes, messages can still hold forged data, extra fields, out-of-range values, or replays. Controls must span from producer to consumer.

## 17. Common mistakes

- **Deserializing arbitrary objects from external sources:** opens gadget chains and unintended behavior.
- **Treating internal networks as trusted sources:** ignores compromised producers or shared-writer caches/queues.
- **Verifying signatures only:** signed messages can still fail schemas or carry unauthorized requests.
- **Using safe loaders while skipping schemas:** data can still alter privileges or business state.
- **Assuming JSON is always safe:** overlooks DoS, duplicate keys, prototype pollution, and mass assignment.
- **Allowing broad type metadata:** payloads can pick classes outside the contract.
- **Failing to limit parsers:** deep, huge, or complex payloads exhaust resources.
- **Falling back to unsafe modes:** parser errors push systems into weaker processing paths.
- **Validating only at producers:** consumers may receive messages from other producers or stale versions.
- **Skipping replay defenses:** messages or serialized sessions can be reused repeatedly.
- **Neglecting dependency updates:** parsers with known vulnerabilities remain deployed.
- **Running parsers with high privileges:** parser bugs impact broad filesystems, networks, or secrets.
- **Logging full payloads:** creates extra storage of sensitive data and credentials.
- **Retrying failing messages infinitely:** a single poison payload builds queue backlogs and inflates costs.

## 18. Untrusted deserialization review checklist

- [ ] All deserialization points are inventoried with owners, data sources, and consumers.
- [ ] Data from clients, partners, queues, caches, and storage is classified by trust boundary.
- [ ] Arbitrary native objects or object graphs are never deserialized from untrusted sources.
- [ ] Formats and parsers are allowlisted per endpoint/message type.
- [ ] Schemas, versions, types, fields, and business rules are verified.
- [ ] Type metadata and polymorphic deserialization are disabled or strictly allowlisted.
- [ ] JSON duplicate keys, unknown fields, and prototype-sensitive merges have explicit policies.
- [ ] YAML uses safe loaders; XML disables unneeded external entities/DTDs.
- [ ] Java/Python/PHP/.NET native serialization is eliminated or tightly restricted under legacy policy.
- [ ] Parsers and dependencies are maintained with security advisory patching workflows.
- [ ] Size, depth, node count, references, time, and memory are bounded.
- [ ] Compressed/decompressed sizes and archive paths are controlled.
- [ ] Producer identity, integrity, provenance, and replay are verified where required.
- [ ] Consumers independently validate data prior to business processing.
- [ ] Restored objects cannot self-grant roles, owners, or special privileges.
- [ ] Parsers run with least privilege and proper isolation.
- [ ] Parse errors fail closed; retries and dead-letter queues are bounded.
- [ ] Logs exclude raw payloads, tokens, secrets, and unnecessary PII.
- [ ] Alerts exist for parse errors, resource spikes, anomalous producers, and dependency risks.
- [ ] Testing is executed within approved scope and after changes.

## Conclusion

Untrusted deserialization occurs when an application converts untrusted data into structures or objects capable of influencing system behavior. Risk escalates when parsers instantiate arbitrary types, invoke hooks, or process complex object graphs; yet JSON and schema-based formats still demand limits, validation, and authorization. Secure design favors plain data, safe parsers, explicit schemas, type allowlists, resource caps, origin verification, and consumer-side validation. When every deserialization point is inventoried, monitored, and tested within scope, organizations reduce risks of RCE, type confusion, data tampering, and denial of service.

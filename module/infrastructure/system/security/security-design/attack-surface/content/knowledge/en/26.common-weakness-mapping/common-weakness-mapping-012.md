# Unsafe deserialization

## Lesson objectives

After this lesson, you can identify data flows deserialized from untrusted sources; explain why reconstructing object graphs can trigger unintended behavior; analyze gadget chains, type confusion, and runtime/framework-specific risks; distinguish deserialization from ordinary data parsing; and design safe formats/schemas, type allowlists, resource limits, and trust boundary controls. You will also learn how to inventory entry points, assess impact, test in approved environments, monitor dependencies, and handle suspected serialized payloads.

## 1. What are serialization and deserialization?

**Serialization** converts an in-memory data structure or object into a form suitable for storage or transmission, such as JSON, XML, YAML, binary protocols, or a language's native object format.

**Deserialization** reads serialized data and reconstructs the data structure or object in memory. Depending on the format and library, this process may merely construct maps/lists/primitives or instantiate classes, restore references, and invoke object constructors, setters, callbacks, or hooks.

Typical flow example:

```text
Application object
  -> serialize
  -> bytes/text
  -> network, file, queue or cache
  -> deserialize
  -> application data/object
```

Serialization is useful for APIs, sessions, caches, message queues, file imports/exports, RPC, persistence, and inter-service communication. Risk arises when a system treats serialized data as trustworthy simply because its format is valid or it arrives from an internal component.

Crucially, deserialization can be a logic execution point. With certain native object formats, data can instruct the runtime to instantiate classes and restore an object graph. If classes or dependencies contain dangerous hooks, this process can lead to file access, network access, command execution, state modification, or resource exhaustion.

## 2. What is unsafe deserialization?

**Unsafe deserialization** occurs when an application reconstructs objects or data structures from untrusted input without restricting allowed types, schemas, size, depth, references, or behavior.

Risk conditions typically include:

- Client-, partner-, or user-controlled data passed to a native object deserializer.
- A runtime allowing arbitrary class instantiation or complex object graph restoration.
- Classes on the classpath having constructors, callbacks, setters, or magic methods with side effects.
- Trusting serialized data merely because it arrives from a cache, queue, or internal network.
- Failing to verify producer, integrity, version, or schema.
- Parsers failing to bound size, depth, object count, aliases, or processing time.
- Automatically binding deserialized objects into high-privilege domain models.

Consequences can include remote code execution, file read/write, SSRF, privilege escalation, authentication bypass, data tampering, denial of service, or logic flaws. Not every unsafe deserialization yields RCE; impact depends on format, runtime, available gadgets, process privileges, and paths to assets.

## 3. Why is deserialization a trust boundary?

A byte stream carries no proof that the object was produced by trusted code, remains at the right version, or matches the receiver's expected schema. Data can be altered, replayed, substituted, spliced, or crafted from scratch.

Sources that must not be automatically trusted:

- HTTP bodies, cookies, query parameters, and file uploads.
- Mobile/browser clients and local storage.
- Partner webhooks or APIs.
- Queues/topics, event buses, and dead-letter queues.
- Caches, session stores, and distributed state.
- Backup/import/export files.
- Database fields or blobs written by another service.
- CI artifacts, plugin packages, and serialized build metadata.
- Internal RPC or service-to-service messages.

"Internal" describes network placement or ownership, not proof that data cannot be attacker-controlled. An attacker can write into a queue via a compromised producer, tamper with a cache via leaked credentials, or pass payloads through an API before data reaches internal workers.

## 4. Distinguishing data parsing from object reconstruction

Not every JSON/XML/YAML parsing operation carries identical risk. Understand what kind of data the deserializer produces and what behavior it can trigger.

| Processing method | Typical result | Risks to evaluate |
|---|---|---|
| Parse JSON into primitives/maps/lists | Simple structured data | Schema, types, size, depth, duplicate keys |
| Parse XML/YAML | Trees or mappings | Entity expansion, alias/resource exhaustion, tag/type handling |
| Deserialize native object formats | Object graphs/class instances | Type instantiation, gadget chains, callbacks, magic methods |
| Bind requests directly into domain objects | Business objects possibly carrying privileges/behavior | Mass assignment, setter side effects, invariant bypass |
| Decode signed/encrypted blobs | Data after verification or decryption | Key trust, replay, versions, authorization, and parser safety |

Picking a safer parser does not eliminate all risk. JSON can still cause mass assignment, parser DoS, or validation bypasses under loose schemas. XML remains susceptible to XXE if entity processing is not disabled. Evaluate format, parser, binding, and post-parse handling together.

## 5. Object graphs and gadget chains

An object graph is the set of objects and references restored from serialized data. Some runtimes support polymorphic types, shared references, cyclic references, or class metadata.

A **gadget** is a class or behavior already present in the application or dependencies that, when triggered in a particular way, produces side effects. A **gadget chain** links multiple behaviors into an impactful execution path.

A chain may involve:

- Constructors, deserialization callbacks, or lifecycle hooks.
- Getters/setters or property accessors with side effects.
- Magic methods such as `__wakeup`, `__destruct`, or `__toString` in some runtimes.
- Java serialization callbacks such as `readObject` or `readResolve`.
- .NET serialization callbacks or type converters.
- Framework components performing lookups, file access, expression evaluation, or network calls.
- Indirectly loaded dependencies not called directly by application code.

A class does not need a dangerous-sounding name. A legitimate library class can become a gadget when combined with other objects and crafted input. Therefore, dependency inventory and eliminating native deserialization of untrusted data matter more than hunting for one specific class.

## 6. Possible impacts

Impact depends on runtime, process privileges, network access, and assets reachable by the application.

- **Remote code execution:** executing logic or commands inside the deserializing process if gadget chains and runtime conditions permit.
- **File access:** reading, writing, or deleting files within the process's permissions.
- **SSRF/network pivot:** initiating requests to internal services, metadata endpoints, or third-party endpoints.
- **Privilege escalation:** abusing the process's service identity or privileges to reach higher-value assets.
- **Authentication/session bypass:** forging or altering session, principal, or state objects when trust models are weak.
- **Data integrity:** tampering with objects, roles, owners, payment states, or business records.
- **Denial of service:** oversized payloads, deep nesting, recursion, alias expansion, memory/CPU exhaustion.
- **Information disclosure:** parser errors, exceptions, or debug output exposing paths, classes, configs, and secret metadata.

Do not infer RCE solely from seeing `deserialize` used. Determine format, type behavior, classpath, hooks, process privileges, and reachability. Still, lacking a proven RCE does not make risk low if the parser permits arbitrary object types or resource exhaustion.

## 7. Serialized input sources to inventory

Build an inventory by entry point and data flow:

| Source | Examples | Questions to verify |
|---|---|---|
| HTTP/API | Request bodies, cookies, token blobs | Which bytes or types can clients control? |
| Sessions | Serialized server-side sessions | Who writes the session store; are integrity and versions checked? |
| Cache | Object caches, distributed caches | Which services can write keys/values? |
| Queue/events | Binary messages, event payloads | How are producer identity and schemas verified? |
| Files | Imports, backups, project files | Can files originate from users/partners? |
| RPC | Native objects or binary protocols | Are auth, type registries, and schema versions enforced? |
| Database | Blobs, serialized columns | Which services write them and are migrations controlled? |
| Plugins/configs | Plugin states, framework configs | Can classes or modules load from inputs? |
| CI/CD | Build metadata, artifact manifests | Are artifact provenance and producer trust verified? |

Record routes, consumers, parsers, formats, libraries/versions, source identities, trust boundaries, output object types, side effects, and owners. Also trace indirect paths through frameworks, middleware, ORMs, cache clients, and message consumers.

## 8. Common languages and formats

Each runtime has distinct serialization mechanisms and risk levels. Do not assume identical behavior across implementations; inspect actual library documentation and versions.

### 8.1. Java native serialization

Java native serialization can restore object graphs and invoke callbacks like `readObject` or `readResolve`. If data comes from untrusted sources and the classpath holds suitable gadget chains, deserialization can cause severe side effects.

Recommendations:

- Avoid Java native serialization for client- or partner-controlled data.
- Prefer explicit DTOs/schemas with JSON or protocols enforcing constrained type registries.
- If legacy object streams must be read, use `ObjectInputFilter` or equivalent filters to allowlist required classes and cap depth, references, array lengths, and stream size.
- Do not rely on blocklisting a few classes; new dependencies can introduce new gadgets.
- Never deserialize first and check the object type afterward.
- Monitor libraries containing sensitive callbacks or behaviors.

### 8.2. .NET and BinaryFormatter

`BinaryFormatter` is a high-risk legacy mechanism for untrusted data and has been marked unsafe/obsolete by Microsoft on modern platforms. Never use it for external data. Migrate to serializers with explicit schemas/DTOs like `System.Text.Json` or suitable protocols with restricted type polymorphism.

If legacy data remains, plan migrations and isolate legacy decoders. Do not re-enable unsafe formatters merely for compatibility without risk assessment, an owner, and a retirement deadline.

### 8.3. PHP serialization

PHP `unserialize()` can restore objects and trigger magic methods like `__wakeup` or `__destruct`. Untrusted data can cause object injection when suitable classes are present.

Prefer JSON or plain data formats. If legacy data must be handled, disallow arbitrary classes, apply runtime class restrictions, check versions, and never treat `allowed_classes` as a substitute for schemas, validation, and integrity. Never deserialize client/cookie inputs merely because they are Base64-encoded.

### 8.4. Python pickle

`pickle` can reconstruct objects and invoke callables during unpickling. Never use `pickle.loads()` on data from clients, file uploads, partners, or tamperable sources. HMAC/signatures can protect integrity if keys and producer trust are managed properly, yet they do not turn `pickle` into a safe format for untrusted sources and do not prevent replay without nonces/versions.

For data exchange, prefer JSON/MessagePack/protobuf or suitable schemas, then validate into DTOs/primitives. Never use `pickle` for shared caches/queues if multiple principals can write into them.

### 8.5. Ruby Marshal

Ruby `Marshal.load` can restore objects and trigger class behaviors. Never load Marshal data from untrusted sources. Use JSON or explicitly defined schemas; for legacy migrations, isolate decoders and convert data to newer formats.

### 8.6. YAML

Some YAML loaders support custom tags and object construction. Safe loaders restrict instantiable types, though behavior varies by library and version. Use safe mode, minimal tag allowlists, limits on aliases/depth/size, and schema validation. Never enable arbitrary object construction merely for configuration convenience.

### 8.7. XML

XML parsers carry risks involving entities and external resources. XXE is distinct from native object deserialization, though it often appears in the same complex-data processing group. Disable external entities/DTDs when unneeded; cap entity expansion and size; deny parser access to out-of-scope files or networks.

## 9. Gadget chains and dependency inventory

Evaluating gadget chains requires knowing the runtime classpath or package set, not just direct source code.

Check:

- Frameworks and serialization/parser libraries.
- Transitively loaded dependencies.
- Classes with callbacks, magic methods, converters, or reflection behavior.
- Plugins, extensions, and custom type registrations.
- Library versions with deserialization advisories.
- Runtime classpaths differing across build, test, and production.
- Dependencies loaded dynamically per request or configuration.

SBOMs and dependency graphs aid inventorying but do not prove gadgets are exploitable. Combine versions, reachable code paths, parser behavior, and runtime permissions. Removing unneeded dependencies and upgrading libraries reduces gadget availability.

## 10. Type confusion and polymorphic deserialization

Polymorphic deserialization lets payloads specify concrete subtypes or classes. If the allowlist is too broad, attackers can pick types with unintended behaviors.

Risks:

- Client-controlled type discriminators.
- Auto-type/default typing enabled for all classes.
- Base types with subtypes spanning different trust levels.
- Directly deserializing domain models containing side-effect methods.
- Resolving type names via reflection or class loaders.
- Version mismatches causing new fields to be misinterpreted.

Measures:

- Use concrete DTOs/schemas per endpoint or message type.
- Disable auto-type or polymorphic features unless required.
- When polymorphism is needed, maintain strict per-use-case subtype allowlists.
- Never resolve classes from free-form input names.
- Validate discriminators and versions prior to binding domain objects.
- Separate transport models from domain models.

## 11. Post-deserialization validation is insufficient

A common mistake is deserializing arbitrary objects and checking fields afterward. If object construction already triggered callbacks or side effects, validation happens too late.

Safe order:

1. Limit raw input size and encoding.
2. Verify producer/integrity when required by the protocol.
3. Parse using a safe parser with restricted types/schemas.
4. Check structure, fields, versions, depth, and cardinality.
5. Map to DTOs/commands containing only needed data.
6. Validate business invariants and authorization.
7. Execute side effects after all required checks pass.

For native object deserializers that cannot guarantee step 3 is safe for untrusted data, switch formats or isolate decoders. Never treat downstream domain validation as a defense against gadget chains.

## 12. Safe formats and schema-first design

For data interchange, prefer formats representing only primitives, collections, and defined fields rather than object graphs capable of instantiating arbitrary classes.

Example choices:

- JSON with JSON Schema or concrete DTOs.
- Protocol Buffers with managed schemas and type registries.
- Avro with schema registries and compatibility policies.
- MessagePack mapping to restricted data types.
- CBOR with appropriate profiles/tag allowlists.

Safe formats still require:

- Schema validation and versioning.
- Limits on input size, depth, field count, and string length.
- Duplicate-key controls and canonicalization.
- Explicit unknown-field policies.
- Numeric range and enum validation.
- Post-parse object/resource authorization.
- Replay, authenticity, and producer identity controls.

Never put full domain objects on the wire. Use dedicated DTOs/commands containing only fields callers are allowed to provide.

## 13. Example: using JSON DTOs instead of pickle

Unsafe pattern:

```python
import pickle

def load_job(raw: bytes):
    # Do not use this with untrusted input.
    return pickle.loads(raw)
```

Safer pattern for plain data:

```python
import json

ALLOWED_FIELDS = {"job_id", "operation", "resource_id"}
ALLOWED_OPERATIONS = {"preview", "reindex"}

def parse_job(raw: bytes):
    if len(raw) > 64 * 1024:
        raise ValueError("payload too large")

    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("object expected")
    if set(value) - ALLOWED_FIELDS:
        raise ValueError("unknown field")
    if value.get("operation") not in ALLOWED_OPERATIONS:
        raise ValueError("unsupported operation")
    if not isinstance(value.get("job_id"), str):
        raise ValueError("invalid job_id")
    if not isinstance(value.get("resource_id"), str):
        raise ValueError("invalid resource_id")

    return JobCommand(
        job_id=value["job_id"],
        operation=value["operation"],
        resource_id=value["resource_id"],
    )
```

This is an illustrative example and does not replace authorization, canonicalization, duplicate-key policies, JSON parser limits, or full domain validation. `JobCommand` should be a plain-data DTO; the server must still verify the principal holds permissions on the resource before processing the job.

## 14. Integrity, signatures, and authenticity

Some systems sign or MAC serialized data to detect tampering. This is a useful protective layer, though it does not make every payload safe.

Check:

- Who signs and why is that identity trusted?
- Are keys protected, rotated, and revocable?
- Do signatures/MACs cover all bytes or what canonical representation?
- Are algorithms and key IDs verified against an allowlist?
- Are audience, purpose, tenant, and version bound?
- Are nonces, timestamps, or sequences present to prevent replay?
- Is the payload deserialized with a safe parser after verification?

A valid signature proves the data was generated by the key holder and unmodified within the signed scope. It does not prove the producer is uncompromised, the payload is benign, permissions remain valid, or the data has not been replayed. Signed `pickle` remains dangerous if a signer is compromised or signs attacker-controlled input by mistake.

## 15. Replay and freshness

A valid serialized payload can be resubmitted multiple times. This is especially dangerous for commands, payments, provisioning, permission changes, and jobs with side effects.

Controls:

- Unique nonces or idempotency keys scoped per principal/operation.
- Timestamps and clock skew limits.
- Sequences/versions for event streams.
- Short expirations for sensitive commands.
- Deduplication stores scoped by tenant/producer.
- Re-authorizing at the time the consumer executes side effects.
- Never treating signatures as replay protection.

For queue retries, distinguish legitimate retries of the same message from attacker replays. Idempotency must be designed around the business operation and resource, not merely raw message IDs.

## 16. Parser resource exhaustion

Even parsers that never instantiate arbitrary classes can be abused to consume CPU, memory, or stack space.

Payloads can contain:

- Massive sizes or repeated fields.
- Deeply nested structures.
- Object graphs with numerous references or cycles.
- YAML alias/anchor expansions.
- XML entity expansions or external lookups.
- Extreme collection cardinalities.
- Out-of-bounds strings/numbers.
- Abnormal compression ratios or archive bombs in outer file layers.

Measures:

- Cap raw bytes before parsing.
- Limit depth, token counts, field counts, and collection sizes.
- Enforce timeouts, CPU/memory limits, and cancellation.
- Disable unneeded external entity/network/file resolution.
- Cap decompression ratios and archive entry counts.
- Use maintained parsers with clear security advisories.
- Isolate complex file parsers inside low-privilege sandboxes/workloads.

## 17. Deserialization in caches and sessions

Caches/session stores are often considered internal, yet multiple components may write into them.

Risks:

- Endpoints permitting writes to session blobs or cache entries.
- Cache credentials shared across services.
- Cache namespaces lacking tenant or environment isolation.
- Session stores accessed by overly privileged workloads.
- Legacy native-format data persisting after code changes.
- Restoring cache snapshots reloading old objects or unsupported classes.

Measures:

- Never deserialize native objects from caches with partially trusted writers.
- Use JSON/schemas/primitives and versioned DTOs.
- Protect caches with ACLs, TLS, network isolation, and dedicated credentials.
- Isolate namespaces by service/environment/tenant as appropriate.
- Never allow clients to control cache keys or raw serialized values.
- Maintain migration and expiration for legacy formats.
- Independently verify session integrity, expiration, rotation, and revocation.

## 18. Deserialization in queues and event buses

Message queues introduce time gaps between producers and consumers. Producers may be compromised, or messages may be replayed, redriven, or pulled from DLQs.

Check:

- Producer identities and topic publish permissions.
- Whether consumers allowlist schemas/types.
- Whether messages carry tenant, audience, version, and correlation IDs.
- Whether unrelated services can publish directly to topics.
- Whether DLQ and replay tools carry overly broad privileges.
- Whether consumers run under a stronger service identity than producers.
- Whether retries repeat side effects or skip updated authorization checks.

Consumers must verify schemas, producer context, and authorization prior to side effects. Do not trust messages merely because the broker authenticated the producer's connection; permission to publish to a topic does not prove a producer is authorized to request every business operation.

## 19. Deserialization in file imports and backups

Serialized files can persist long-term and be processed after dependencies or runtimes change.

Controls:

- Verify file origin and upload permissions.
- Use export/import formats with stable schemas.
- Never load native object graphs from user or partner files.
- Scan files and cap size/decompression before parsing.
- Run parsers inside sandboxes without secrets or broad production rights.
- Validate schemas/versions and owner/tenant mappings.
- Never auto-execute embedded plugins, scripts, or callbacks in files.
- Audit file hashes, sources, parser versions, and import outcomes.
- Separate backup restore privileges from application runtime identities.

Backups are sensitive data and may hold older objects. Restore pipelines must be audited as distinct entry points; never assume internally stored backups are safe to deserialize on current runtimes.

## 20. Deserialization in RPC and service-to-service communication

RPC frameworks may use binary protocols, generated stubs, reflection, or polymorphic payloads. Generated schemas restrict data types yet still require version, field size, and producer trust controls.

Principles:

- Use managed schema contracts and code generation.
- Restrict dynamic type registration and reflection-based class loading.
- Authenticate workload identities and audiences at service boundaries.
- Cap payload sizes, depths, and timeouts.
- Validate enums, field ranges, and unknown-field behavior.
- Re-authorize by resource/action at the receiving service.
- Track schema compatibility and deprecation.
- Avoid forwarding native serialized objects across multiple trust boundaries unnecessarily.

## 21. Defense in depth

Solid designs combine multiple layers:

1. **Format:** choose plain data/schema-first formats over native object graphs.
2. **Parser:** use maintained libraries, safe modes, and resource limits.
3. **Type control:** allowlist types/subtypes; disable auto-type and input-driven reflection lookups.
4. **Schema validation:** verify versions, fields, types, lengths, ranges, and invariants.
5. **Authenticity:** verify producers/signatures/MACs where protocols require.
6. **Freshness:** block replays via nonces, expirations, sequences, or idempotency.
7. **Authorization:** check principals, tenants, resources, and actions before side effects.
8. **Isolation:** run parsers/file decoders in least-privilege sandboxes.
9. **Resource limits:** size, depth, CPU, memory, timeouts, and concurrency.
10. **Monitoring:** log parser failures, type rejections, resource limits, and producer identities.
11. **Lifecycle:** update dependencies, retire legacy formats, and migrate old data.

No single layer replaces the others. Schema validation does not stop gadget chains once native objects are instantiated; signatures do not prevent replay; sandboxes do not replace authorization.

## 22. Inventory and code review

Locate serialization/deserialization APIs and call sites across source code, framework configs, and dependencies.

Useful keywords by language:

- Java: `ObjectInputStream`, `readObject`, `readResolve`, `XMLDecoder`, and JSON libraries with polymorphic typing.
- .NET: `BinaryFormatter`, legacy formatters, `TypeNameHandling`, and custom converters.
- PHP: `unserialize`, `__wakeup`, `__destruct`.
- Python: `pickle.loads`, `pickle.load`, `shelve`, and pickle-backed serializers.
- Ruby: `Marshal.load`.
- YAML: loaders permitting custom object/tag construction.
- XML: DTDs, external entities, and parser feature flags.
- Frameworks/RPC: polymorphic type metadata, reflection binders, and dynamic class registries.

Also review:

- Which entry points invoke the parser and can callers control the bytes?
- Do inputs pass through signature/integrity checks, and who manages the keys?
- Does the parser instantiate arbitrary types or invoke object callbacks?
- Are potential gadget dependencies on the runtime classpath?
- What file/network/cloud permissions does the parser run with?
- Are size/depth/time/memory limits enforced?
- After parsing, is data bound to domain models or triggering side effects?
- Is there a fallback to a legacy parser on errors?

Static searches are only discovery steps. Trace data flows and inspect actual call sites; a function name alone cannot establish exploitability.

## 23. Controlled testing for unsafe deserialization

Testing must specify services, parsers, formats, versions, sources, and permitted side effects. Use benign fixtures in isolated environments; never run weaponized gadget payloads or malicious serialized objects in production.

Reference workflow:

1. **Confirm scope:** list endpoints, queues, caches, file importers, RPCs, and parsers.
2. **Identify format:** record libraries/versions, native object behaviors, type metadata, and schemas.
3. **Identify producer:** anonymous client, authenticated user, partner, service, or internal job.
4. **Review call paths:** verify whether bytes reach native deserializers and inspect process privileges.
5. **Test safe modes:** send valid fixtures and benign out-of-allowlist types to confirm parser rejection.
6. **Test schemas:** extra fields, wrong types, unsupported versions, duplicate keys, and invalid enums.
7. **Test resource limits:** large payloads, deep nesting, and high collection counts within approved test limits.
8. **Test integrity:** altered bytes, invalid signers, and disallowed key IDs must be rejected.
9. **Test replay:** resend test messages/commands and verify idempotency/nonces.
10. **Test authorization:** valid principals lacking resource/tenant rights must still be denied.
11. **Test isolation:** confirm parsers lack access to secrets or unnecessary internal endpoints.
12. **Test error handling:** parse failures must not leak stack traces, classpaths, or secrets.
13. **Test logging:** verify parser/version/source/reason codes are logged without raw secrets/sensitive payloads.
14. **Retest:** verify updated parsers, schemas, and policies across all consumers.

Do not use command-executing, file-accessing, or SSRF payloads on live environments to prove gadgets. Class/type rejection, sandbox boundaries, and dependencies can be verified via benign test harnesses or configuration reviews.

## 24. Incident response when unsafe deserialization is suspected

When signs indicate parser abuse:

1. Identify affected entry points, formats, parser/library versions, and consumers.
2. Preserve redacted request metadata, message IDs, file hashes, traces, and logs.
3. Identify producer identities and payload arrival timestamps.
4. Isolate workers/parsers if execution or anomalous access is indicated.
5. Revoke credentials/service tokens that may have been exposed.
6. Inspect files, network egress, process activity, and downstream API access.
7. Determine data/assets readable, modifiable, or deletable under process privileges.
8. Halt replay/redrive of suspected messages; quarantine related files and DLQs.
9. Switch to safe parsers/schemas or disable the feature if needed.
10. Rebuild/redeploy workloads from trusted artifacts.
11. Rotate keys/secrets and check for persistence if evidence exists.
12. Check data, audits, and business transactions for tampering.
13. Update inventories, detection, and regression tests.

Never delete payloads or logs before preserving evidence per incident procedures. Do not conclude RCE solely from a parse exception; verify process, file/network behavior, and identity activity.

## 25. Documenting findings and prioritizing remediation

An unsafe deserialization finding should record:

- Entry point/source and trust boundary.
- Format, parser/library/version, and call site.
- Degree of attacker control over input.
- Native object/type behavior and involved callbacks.
- Dependencies/classpath and runtime privileges.
- Parser resource limits and isolation.
- Potentially affected assets, identities, and side effects.
- Evidence, confidence, and unverified conditions.
- Remediation, owner, due date, and retest.

| Finding | Possible impact | Remediation direction |
|---|---|---|
| Native object deserializer accepts client input | Gadget chains or object injection | Replace with schemas/DTOs and safe parsers |
| Broad polymorphic auto-type | Unintended subtype instantiation | Disable auto-type, allowlist subtypes |
| YAML loader allows arbitrary object tags | Unintended object construction | Safe loader and tag allowlists |
| Python `pickle` from shared cache/queue | Code execution in consumer context | Migrate to JSON/schemas and protect producers |
| Parser lacks depth/size limits | CPU/memory exhaustion | Parser limits and isolation |
| Signed payloads lack freshness | Replay of valid commands | Nonces, expirations, sequences/idempotency |
| Parser runs with broad cloud permissions | Pivot to secrets/data/control planes | Least privilege and sandboxing |
| Unowned legacy format | Long-lived, hard-to-patch risk | Inventory, migration, and retirement date |

Prioritize by attacker input control, object-instantiation behavior, process privileges, asset reachability, and blast radius. If a parser processes public data yet holds system-wide secret-reading permissions, prioritize reducing privileges even before proving a specific gadget chain.

## 26. Example: message queue processing serialized jobs

A platform has an API accepting report-generation requests. The API writes messages to a queue; a worker reads messages, deserializes them into `ReportJob` objects, and uses a service identity to query tenant data.

The initial design carries risks if queue producers can write native object blobs, the worker uses polymorphic deserialization, and the service identity reads across multiple tenants. A compromised producer could craft payloads triggering unintended behavior or requesting jobs for unauthorized tenants/resources.

Improved design:

- Messages use versioned JSON/protobuf schemas with field allowlists.
- Producer identities are verified and authorized solely to publish allowed operations.
- Tenant context is derived from verified membership, not taken blindly from messages.
- Workers parse into plain-data DTOs and cap payload size/depth.
- Workers re-authorize resources/tenants before querying or exporting.
- Job IDs enforce idempotency and expirations to prevent replay.
- Workers run non-root without unneeded secrets or network permissions.
- DLQ/replay tools have segregated permissions and auditing.
- Parser errors, schema mismatches, and producer identities are logged in a controlled manner.

In tests, the team sent messages with unknown fields, unsupported operations, forged tenants, and duplicate messages. Workers rejected invalid inputs before side effects; valid messages processed only resources within verified tenants.

## 27. Tracking changes and lifecycle

Deserialization risk can grow as dependencies, runtimes, schemas, or producers change.

Monitor:

- Parser/deserializer libraries and versions.
- New native serialization APIs appearing in source code.
- Changes in transitive dependencies and gadget-relevant classes.
- Polymorphic type registries, auto-type, and custom tag configs.
- Message schemas/versions and producer permissions.
- File import/export formats and legacy migrations.
- Cache/session store writers and ACLs.
- Parser size/depth/time limits and sandbox permissions.
- Runtime identities, network egress, and secret access.
- Security advisories, deprecations, and end-of-support dates.
- Exceptions for legacy data and retirement dates.

Place schemas, type allowlists, and parser configs under version control. Any change widening allowed types or adding producers requires security review. Use dependency scanning and static searches to catch newly introduced native deserializers.

## 28. Common misconceptions

- **"Base64 data is safe."** Base64 is merely encoding; it neither authenticates source nor validates content.
- **"Data from an internal queue is trustworthy."** Producers or broker credentials can be compromised.
- **"Just validate fields after deserializing."** Object hooks may execute before validation runs.
- **"JSON has no deserialization risks."** JSON still carries schema, type confusion, mass assignment, and resource exhaustion risks.
- **"A valid signature means the payload is safe."** Producers can be compromised, payloads replayed, or parsers remain unsafe.
- **"Blocklisting a few classes is enough."** Gadgets can reside in new dependencies or alternative chains.
- **"No known gadgets means no risk."** Native object loading and resource exhaustion still require controls.
- **"Safe YAML loaders solve everything."** Verify tags, aliases, depth, size, and specific library versions.
- **"Parser failures only cause 400 errors."** Exceptions can leak details or exhaust resources.
- **"Sandboxes replace choosing safe formats."** Sandboxes limit blast radius but do not eliminate parser bugs or data corruption.
- **"Internal caches have no untrusted writers."** Multiple services and endpoints may write caches indirectly.
- **"Upgrading parser versions is enough."** Check call sites, type policies, schemas, and runtime privileges.

## 29. Unsafe deserialization review checklist

- [ ] Are all serialized input sources inventoried across APIs, cookies, files, caches, queues, RPC, and databases?
- [ ] Are formats, parsers, libraries/versions, and consumers identified?
- [ ] Is there any native object deserialization or arbitrary type construction?
- [ ] Can inputs be controlled by untrusted clients/partners/producers?
- [ ] Are gadget-relevant dependencies, callbacks, magic methods, or custom converters present?
- [ ] Is polymorphic auto-type/reflection/class loading disabled or narrowly allowlisted?
- [ ] Are schema-first DTOs used with transport models separated from domain objects?
- [ ] Does validation run before all side effects and sensitive object bindings?
- [ ] Do integrity/signatures/MACs have clear trust roots, key rotation, and scope?
- [ ] Is replay mitigated via nonces, expirations, sequences, or idempotency?
- [ ] Do parsers enforce limits on bytes, depth, field counts, CPU, memory, and timeouts?
- [ ] Are XML external entities/YAML aliases/custom tags controlled?
- [ ] Do parsers/file workers run sandboxed, non-root, and with least privilege?
- [ ] Do queue consumers verify producers, tenants, schemas, and authorization before side effects?
- [ ] Do caches/session stores have clear ACLs, namespaces, and writer identities?
- [ ] Do errors/logs avoid exposing payloads, secrets, classpaths, and stack traces?
- [ ] Do dependencies/advisories and legacy formats have owners/lifecycles?
- [ ] Do tests cover invalid types, schema mismatches, size/depth limits, replay, and authorization?
- [ ] Does incident response cover quarantining, revoking, isolating, and preserving evidence?
- [ ] Do legacy exceptions have owners, compensating controls, and retirement deadlines?

## Conclusion

Unsafe deserialization arises when systems reconstruct objects or complex structures from untrusted data without bounding types, schemas, resources, and behaviors. Risk lies not only in parsers, but also in dependencies, callbacks, identities, and process privileges after data is restored. Prefer schema-first formats and plain-data DTOs; restrict types, sizes, and depths; verify producers, freshness, and authorization; isolate parsers; and maintain inventories and regression tests. This approach lowers the risk of object injection, gadget chains, replay, resource exhaustion, and pivoting toward valuable assets.

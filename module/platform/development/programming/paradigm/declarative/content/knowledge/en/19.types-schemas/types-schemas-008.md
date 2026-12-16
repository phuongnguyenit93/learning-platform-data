# Cross-Specification References and Integrity Checking

A system with many schemas rarely describes its entire contract in a single document. An order schema may reference a customer schema; API operations reuse defined requests, responses, and parameters; a Protobuf message imports types from another file; an XML Schema imports an external namespace; a deployment config references a separately managed policy or secret.

References enable reusing definitions, modularizing specifications, and expressing relationships across parts. Yet a reference is only useful when its target exists, has an unambiguous identifier, has the right kind and version, and satisfies relevant constraints. If a document is moved, renamed, re-versioned, or deleted without updating callers, the system may fail to validate its contract.

Therefore, schema design requires two layers of thinking:

- **Reference model:** which part defines a concept, which part uses it, and how the right target is resolved.
- **Integrity checking:** how to detect missing, wrongly typed, ambiguous, incompatible, or cross-specification rule violations.

This is an application of declarative programming. Designers describe definitions, links, and constraints; validators, compilers, schema registries, or runtime engines traverse those relationships and determine whether the specification is valid.

## 1. Two kinds of references to distinguish

### Structural references inside schemas

A structural reference connects one definition to another. For example, an `Order` schema reuses an `Address` schema, or an OpenAPI operation references a shared response.

~~~json
{
  "type": "object",
  "properties": {
    "shippingAddress": {
      "$ref": "common.json#/$defs/Address"
    }
  }
}
~~~

Here, `$ref` states that the structure of `shippingAddress` is defined elsewhere. The validator must locate `common.json`, find the fragment `/$defs/Address`, and apply the schema defined there.

### Data references between entities

A data object can store the ID of another object:

~~~json
{
  "orderId": "ORD-1042",
  "customerId": "CUS-17"
}
~~~

`customerId` is an application-level data reference. It does not mean the schema automatically verified that customer `CUS-17` exists. To guarantee that, the system needs a database check, service lookup, or validation step with access to the corresponding data.

These two concepts are related but distinct:

| Kind | Reference target | Typical checking tool |
|---|---|---|
| Schema reference | Definition, type, component, or resource in a specification | Schema resolver, compiler, OpenAPI validator |
| Data reference | Concrete record/entity in stored data | Foreign key, repository, domain service |

A schema can verify that `customerId` is a non-empty string. It cannot conclude the customer record exists without a data lookup step.

## 2. Identity is the foundation of references

### Display names are not always identities

Names such as `Address`, `Customer`, or `PaymentPolicy` usually have meaning only within a namespace or scope. Two modules can both define `Address` while representing different concepts.

A sound identifier should clarify:

- Ownership namespace or scope.
- Definition name.
- Version or revision when needed.
- Resolvable location or URI.
- Stability rules when documents move.

Examples:

~~~text
com.example.sales.Customer
com.example.shipping.Address
https://schemas.example.com/common/address/2.1
~~~

Fully qualified names or URIs prevent resolvers from picking the wrong definition due to short-name collisions.

### File paths and identities are distinct concepts

A file path such as `schemas/common.json` merely describes a location inside a workspace. If the file moves to another repository, that path may break.

An identifying URI such as `https://schemas.example.com/common/v2` can serve as logical identity while a resolver maps that URI to a local file, registry artifact, or cached document. Define clearly which URI is the canonical identifier and which is merely a retrieval location.

### Versions must belong to the reference contract

If consumers depend on a specific structure, references should pin or identify the revision. A reference to `latest` can change meaning without changing consumer source code.

Common strategies:

- Reference immutable versions, e.g., `2.1.0`.
- Reference revisions or content digests.
- Reference development branches internally, yet pin before release.
- Use a registry managing subjects/versions and checking compatibility.

Not every system needs versions in URIs. Yet every system needs to know which version is actually used during validation or code generation.

## 3. Local references and cross-document references

### Local references

A local reference points to a section within the same document. In JSON Schema, fragments typically start with `#`.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$defs": {
    "Identifier": {
      "type": "string",
      "minLength": 1
    }
  },
  "properties": {
    "id": {
      "$ref": "#/$defs/Identifier"
    }
  }
}
~~~

Local references require loading no external files and package easily into one artifact. The downside is documents can grow large and multiple teams struggle to manage shared definitions.

### External references

External references point to another document:

~~~json
{
  "$ref": "../common/address.schema.json#/$defs/Address"
}
~~~

Relative paths resolve against the current document's base URI. Thus, the same `$ref` string can resolve to a different document if the base URI changes.

In JSON Schema, `$id` identifies the schema URI and establishes the base URI for resolving relative URI references. Never replace `$id` with arbitrary file paths; schema identity and file location can differ.

### Fragments and JSON Pointer

The part after `#` can be a fragment locating a subschema. In JSON Pointer, `/` separates path segments; `~` and `/` inside key names must be escaped as `~0` and `~1`.

For example:

~~~json
{
  "$defs": {
    "User/Name": {
      "type": "string"
    }
  },
  "properties": {
    "name": {
      "$ref": "#/$defs/User~1Name"
    }
  }
}
~~~

If the fragment syntax is malformed or the key does not exist, the resolver cannot find the target. A syntactically valid JSON `$ref` string can still be a broken reference.

## 4. JSON Schema: defining and reusing with $ref

JSON Schema uses `$defs` to hold reusable subschemas. `$ref` applies the referenced schema at its point of use.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.com/orders/order.schema.json",
  "$defs": {
    "Money": {
      "type": "object",
      "required": ["amount", "currency"],
      "properties": {
        "amount": {
          "type": "number",
          "minimum": 0
        },
        "currency": {
          "type": "string",
          "pattern": "^[A-Z]{3}$"
        }
      },
      "additionalProperties": false
    }
  },
  "type": "object",
  "required": ["orderId", "total"],
  "properties": {
    "orderId": {
      "type": "string",
      "minLength": 1
    },
    "total": {
      "$ref": "#/$defs/Money"
    }
  },
  "additionalProperties": false
}
~~~

`Money` is defined once and used on `total`. If a currency rule changes, editing a shared definition affects all its consumers. Reuse reduces duplication yet increases blast radius.

### $ref is not a text copy-paste command

A resolver should not blindly copy-paste JSON in place of `$ref` while ignoring dialect semantics. JSON Schema defines evaluation rules, base URIs, anchors, and vocabularies. Tools must understand the dialect declared by `$schema`.

From JSON Schema Draft 2019-09 and 2020-12 onward, sibling keywords alongside `$ref` in the same schema object are evaluated per dialect rules. In Draft 7 and earlier, objects with `$ref` had different semantics where sibling keywords were not applied the modern way. Identify the draft and validator version rather than assuming all tools behave identically.

### Anchors for readable references

JSON Schema supports `$anchor` for naming fragments:

~~~json
{
  "$id": "https://schemas.example.com/common.json",
  "$defs": {
    "Address": {
      "$anchor": "postal-address",
      "type": "object",
      "required": ["street", "city"],
      "properties": {
        "street": { "type": "string" },
        "city": { "type": "string" }
      }
    }
  }
}
~~~

Consumers can reference `https://schemas.example.com/common.json#postal-address`. Anchors avoid coupling to specific JSON Pointer paths, though anchor names must remain unique within the schema resource and be maintained as part of the contract.

### Dynamic references and recursion

Keywords such as `$dynamicAnchor` and `$dynamicRef` support certain recursive schema extensions or dynamic-scope overriding. These are advanced features; use them only when dialect and validator semantics are clearly understood. For typical cases, static `$ref` is easier to read and test.

## 5. OpenAPI: referencing shared components

OpenAPI describes API contracts including paths, operations, parameters, request bodies, responses, schemas, security schemes, and other components. These parts can reference one another via `$ref`.

OpenAPI example:

~~~yaml
openapi: 3.1.0
info:
  title: Customer API
  version: 1.0.0
paths:
  /customers:
    post:
      operationId: createCustomer
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateCustomer'
      responses:
        '201':
          description: Created
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Customer'
components:
  schemas:
    CreateCustomer:
      type: object
      required: [name]
      properties:
        name:
          type: string
    Customer:
      allOf:
        - $ref: '#/components/schemas/CreateCustomer'
        - type: object
          required: [id]
          properties:
            id:
              type: string
~~~

`createCustomer` uses `CreateCustomer` for the request and `Customer` for the response. Components are reused across operations when contracts match.

### $ref must point to the right target kind

A Reference Object in a response slot must point to an appropriate response; a schema reference must point to a schema. Merely existing at a URI does not prove a reference is valid. Validators must verify the target object kind at the point of use.

OpenAPI 3.1 Schema Objects build on the selected JSON Schema dialect, whereas an OpenAPI Reference Object is a distinct structure. OpenAPI 3.0 also uses an older Schema Object model. Therefore, rules for sibling fields alongside `$ref` depend on position and OpenAPI version; do not mechanically apply JSON Schema rules to every `$ref` slot in OpenAPI.

### Reusable components should be named semantically

Names like `CommonResponse1` or `Schema2` do not convey the contract. Names like `ProblemDetails`, `PageMetadata`, `CreateCustomerRequest`, or `CustomerView` tell consumers the role.

Do not merge semantically unrelated schemas into one component just because they share a few fields. Reuse should reflect a shared concept, not just coincidental current shape.

## 6. Imports and includes across other schema ecosystems

Specification formats have their own referencing mechanisms. Never assume every keyword has the same semantics as `$ref`.

### Protocol Buffers

A `.proto` file can import another file to use messages, enums, or services defined there:

~~~proto
syntax = "proto3";

package sales.v1;

import "common/money.proto";

message Order {
  string id = 1;
  common.v1.Money total = 2;
}
~~~

The compiler must find `common/money.proto` in include paths and verify the referenced package/type exists. Renaming packages or messages can break consumers even when the imported file is still found.

### XML Schema

XSD distinguishes `xs:include` and `xs:import`:

- `include` combines schemas sharing the same target namespace under XSD rules.
- `import` references definitions belonging to a different namespace.

For example:

~~~xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:common="https://schemas.example.com/common"
    targetNamespace="https://schemas.example.com/orders">

  <xs:import
      namespace="https://schemas.example.com/common"
      schemaLocation="common.xsd"/>

  <xs:element name="order" type="common:OrderMetadata"/>
</xs:schema>
~~~

`namespace` identifies the type's identity; `schemaLocation` helps locate the document. These two concepts must not be conflated.

### Avro and named types

Avro allows records, enums, and fixed types to be named within a namespace. A schema can use named types already defined within the parser or schema set scope. When managed in a registry, subjects/versions and compatibility rules determine which consumers can read data.

Each ecosystem has distinct namespace, resolution, and compatibility rules. Use the official compiler/validator of that format rather than building a custom parser based purely on string matching.

## 7. Reference graph model

A collection of schemas can be modeled as a directed graph:

~~~mermaid
flowchart TD
    A[Order schema] --> B[Money schema]
    A --> C[Address schema]
    D[Invoice schema] --> A
    D --> B
    E[Customer API] --> F[Customer request]
    E --> G[Customer response]
    G --> C
~~~

Each node is a schema/resource/definition. Each edge is a reference with a source and target. A validator can traverse the graph to check:

- Does the target exist?
- Does the target have the right kind?
- Are there duplicate or ambiguous identifiers?
- Are reference cycles permitted?
- Are there dependencies on incompatible versions?
- Are any documents missing or unloadable?

### Referential integrity of schemas

A specification set has referential integrity when every edge has a valid target according to system rules:

~~~text
For every reference r, Resolve(r) must return a target.
~~~

That condition only checks target existence. Additional conditions are needed: right kind, right namespace, right version, and compatibility at the point of use.

Generally expressed:

~~~text
ValidReference(r) =
  Resolved(r) AND KindMatches(r) AND VersionCompatible(r)
~~~

This is a conceptual model. Each schema language defines its own concrete checks.

### Distinguishing dependency graphs from reference graphs

A schema can reference another schema without requiring linear compilation order. Some compilers process the whole graph or support recursive types. Some pipelines require topological sorting.

Therefore, a reference graph describes relationships; a build graph describes work to execute. The two are related yet not always identical.

## 8. Cyclic references and recursion

Not every cycle in a reference graph is an error.

### Valid recursion

A tree schema can reference itself:

~~~json
{
  "$id": "https://schemas.example.com/tree.json",
  "type": "object",
  "properties": {
    "value": { "type": "string" },
    "children": {
      "type": "array",
      "items": {
        "$ref": "tree.json"
      }
    }
  }
}
~~~

This is natural recursion: a node contains a list of child nodes. Validators must handle it according to JSON Schema semantics and finite data; never treat every cycle as an error.

### Invalid dependency cycles

Some systems forbid cycles in:

- Type inheritance relationships if they form an inheritance cycle.
- Module imports if the compiler requires an acyclic graph.
- Chains of type aliases with no underlying base type.
- Build artifact dependencies lacking a bootstrap mechanism.

For example:

~~~text
Module A imports Module B
Module B imports Module C
Module C imports Module A
~~~

If the language or build system forbids import cycles, the validator must report the full cycle or at least a path so developers can locate the cause.

### Detecting strongly connected components

For large graphs, strongly connected component (SCC) algorithms can be used. Any SCC with multiple nodes or a self-loop represents a cyclic region. Then apply policy by edge type:

- Recursive schema references may be permitted.
- Inheritance edges may need to be acyclic.
- Build task dependencies must be acyclic in a typical DAG.
- Module import cycles depend on language and compiler.

Avoid applying one blanket rule banning cycles across all reference types.

## 9. Checking target kind and placement

A reference can resolve to an existing document yet still be invalid:

- A field expecting `Address` references `AddressService`.
- A response slot requiring a response component points to a schema component.
- A Protobuf field declares the wrong package.
- An XSD type prefix points to an unbound namespace.
- An operation references a parameter incompatible with `path`/`query`/`header` placement.

Validators must check both syntax and semantics:

1. File syntax and dialect/version.
2. Identifiers and namespaces.
3. URI/path/fragment resolution.
4. Target kind.
5. Usage-site constraints.
6. Compatibility with consumers.

A tool that only checks whether JSON/YAML parses is insufficient to prove a schema is valid.

## 10. Cross-part specification constraints

Integrity does not end with target existence. Parts may need to agree on names, types, cardinality, formats, security, and versions.

### Single-schema constraints

JSON Schema can describe:

- `required`: required properties.
- `type`: data types.
- `minimum`, `maximum`: numeric bounds.
- `minLength`, `maxLength`: string length bounds.
- `enum` or `const`: value sets.
- `pattern`: regular expressions.
- `allOf`: data must satisfy all subschemas.
- `anyOf`: data must satisfy at least one subschema.
- `oneOf`: data must satisfy exactly one subschema.
- `not`: data must not satisfy the subschema.

For example:

~~~json
{
  "type": "object",
  "required": ["quantity", "unitPrice"],
  "properties": {
    "quantity": {
      "type": "integer",
      "minimum": 1
    },
    "unitPrice": {
      "type": "number",
      "minimum": 0
    }
  },
  "additionalProperties": false
}
~~~

This schema checks individual objects against declared constraints. It does not check sums across multiple database rows or whether inventory is sufficient.

### Cross-part constraints

An API may require:

- Request field `customerId` has the same type as the identifier in the `Customer` schema.
- Response `CustomerView.id` uses the same format as request references.
- `OrderCreated` events carry a schema version compatible with consumers.
- Status enums in the API match statuses handled by message consumers.
- Routes require declared security schemes.

These conditions often require contract linters or custom rules across the entire API model. A standalone JSON Schema validator does not necessarily understand business relationships across files.

### Referential integrity in SQL

In relational databases, foreign keys are data constraints:

~~~sql
CREATE TABLE customer (
    id VARCHAR(40) PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL
);

CREATE TABLE orders (
    id VARCHAR(40) PRIMARY KEY,
    customer_id VARCHAR(40) NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customer(id)
);
~~~

The database rejects order records referencing a nonexistent customer, subject to constraint and transaction semantics. This is integrity at the stored data layer.

API schemas can describe `customerId` as a string, yet cannot replace foreign keys. Both layers complement one another: schemas validate payload shape; databases enforce relationships among real records.

## 11. Type compatibility between producer and consumer

A schema typically has a producer creating data and a consumer reading data. When schemas evolve, determine the compatibility direction.

- **Backward compatibility:** new consumers can read data created by old producers.
- **Forward compatibility:** old consumers can read data created by new producers.
- **Full compatibility:** satisfies both directions per registry/format rules.

Specific rules depend on format. For example, adding an optional field with a default is usually easier to keep compatible than adding a required field without a default. Changing field types, modifying enums, or removing fields can break consumers depending on unknown-field handling and evolution policies.

### Producers and consumers do not always upgrade together

In event-driven systems, producers may deploy before consumers or vice versa. Therefore, schema evolution must account for stored historical data, queued messages, and un-upgraded consumers.

A safe workflow typically:

1. Adds new fields compatibly.
2. Has consumers accept both old and new payloads.
3. Has producers start sending the new field.
4. Monitors the rate of consumers handling it properly.
5. Removes old fields only once all consumers and backlogs are processed.

Never delete or change the meaning of a field simply because current producer code has been updated.

### Semantic compatibility matters more than syntax

Two schemas can be type-compatible while differing in meaning. For example, switching `amount` from VND to cents keeps it a `number`, yet consumers will compute wrong totals. Changing timezone semantics, currency semantics, or enum meanings can break contracts without triggering schema validator errors.

Therefore, schemas should document units, formats, timezones, nullability, and meanings in descriptions/docs; contract tests must verify actual behavior.

## 12. Routing references and trusted sources

Cross-document references may require reading files or fetching URIs over a network. Resolvers need explicit policies:

- Allowed repositories/hosts.
- Relative URI handling rules.
- Timeouts and size limits.
- Caching and cache TTLs.
- Digest/signature verification if required.
- Redirect handling.
- Behavior when sources are unavailable.
- Prohibiting arbitrary schemas from reading local filesystems or sensitive metadata endpoints.

### SSRF risks and unintended file access

If a validator accepts user-supplied schemas and fetches arbitrary `$ref` URLs, attackers can try to make the validator access internal services, localhost, or local files. This poses SSRF and local file disclosure risks.

Mitigations:

- Disable network resolution by default for untrusted schemas.
- Allowlist hosts and schemes.
- Block private/link-local IPs and inspect redirects.
- Validate IP addresses after DNS resolution and after each redirect to mitigate DNS rebinding or redirects into internal networks.
- Bound reference depth, count, and document size.
- Disallow `file:` or absolute paths unless strictly controlled.
- Use verified registries/mirrors instead of fetching arbitrary URLs.

Schema integrity encompasses document provenance, not merely syntactic content.

## 13. Caching and resolver consistency

Resolvers can cache fetched documents or resolution results for performance. Yet caching must key on appropriate identity/version/content.

Common bugs:

- The same URL returns different content while the cache fails to revalidate.
- A version alias like `latest` changes without changing the cache key.
- A document is edited at an old URL while consumers still use cached copies.
- A registry returns an artifact differing from the recorded digest.
- A resolved target is cached without invalidation when namespace mappings change.

A safe practice is referencing immutable versions or content digests, checking `ETag`/`Last-Modified` per policy, and recording the exact resolved dependency set in build artifacts.

If builds must be reproducible, maintain a lockfile/manifest recording every schema reference used, not just the root schema.

## 14. Integrity verification pipeline for a schema set

A verification pipeline can be divided into stages:

~~~mermaid
flowchart TD
    A[Load documents] --> B[Parse and identify dialect]
    B --> C[Collect IDs and namespaces]
    C --> D[Resolve references]
    D --> E[Check target kind and version]
    E --> F[Build reference graph]
    F --> G[Check cycles and constraints]
    G --> H[Validate sample data]
    H --> I[Compatibility and contract tests]
    I --> J[Publish validated schema set]
~~~

### Stage 1: parse and identify dialect

Check JSON/YAML/XML/proto syntax, version/dialect, and minimal structure. If parsing fails, resolution cannot safely continue.

### Stage 2: collect identities

Collect `$id`, anchors, namespaces, packages, component names, subjects/versions, or equivalent IDs. Detect duplicate identifiers and ambiguous mappings.

### Stage 3: resolve references

Resolve relative URIs, paths, fragments, imports, and registry references according to ecosystem semantics. Record sources, targets, and detailed errors.

### Stage 4: semantic checks

Verify target kinds, version compatibility, valid namespaces, constraint composition, and cycle policies.

### Stage 5: sample data validation

Run validators on valid and invalid payloads. Confirm schemas work properly in code generators, API gateways, or message consumers.

### Stage 6: compatibility checks

Compare new schemas against released versions and supported consumers. Publish only when compatibility policies pass or an exception is approved.

## 15. Distinguishing validation layers

| Layer | Checks | Example |
|---|---|---|
| Syntax | Can the document be parsed? | Valid JSON/YAML/XML |
| Schema meta-validation | Does the schema match dialect and structure? | JSON Schema meta-schema validation |
| Reference resolution | Do reference targets exist? | No unresolved `$ref` |
| Semantic validation | Are target kinds and constraints valid? | OpenAPI response ref points to a Response |
| Data validation | Does payload satisfy the schema? | `quantity` is integer `>= 1` |
| Cross-schema validation | Are parts consistent with one another? | Request/response/events use the same identifier contract |
| Compatibility validation | Do changes break consumers? | Schema Registry compatibility check |
| Persistence integrity | Does real data maintain relationships? | SQL foreign keys |

Passing one layer does not guarantee subsequent layers pass. Successful JSON parsing does not mean references are valid; a valid schema does not mean payloads are valid; a valid payload does not mean foreign keys or domain rules are satisfied.

## 16. Testing references and constraints

A good test suite includes both positive and negative cases.

### Valid reference tests

- Local `$ref` points to existing `$defs`.
- External `$ref` resolves via base URI.
- Anchors exist and are unique.
- Imports locate files and match packages/namespaces.
- Component references point to the right kind.
- Recursive schemas are supported by the validator.

### Invalid reference tests

- Target file does not exist.
- Malformed fragment or JSON Pointer.
- Duplicate `$id`.
- Undeclared namespace prefix.
- Target exists yet has the wrong kind.
- Incompatible version.
- Policy-disallowed import cycle.
- URI outside allowlist or exceeding resolver limits.

### Constraint tests

- Boundary `min`/`max` values.
- Missing `required` fields.
- Disallowed enum values.
- `oneOf` matching 0 or more than 1 branch.
- `allOf` with contradictory constraints.
- Extra properties forbidden or permitted per schema.
- Deeply nested recursive data bounded appropriately.

### Compatibility tests

Save old schema versions as fixtures, create new schema versions, and run compatibility checkers. Include old consumer fixtures to confirm existing consumers still read new payloads when required.

Do not snapshot only schema text; test semantics after the resolver and validator have processed the entire reference graph.

## 17. Common reference errors and how to investigate

### Unresolved reference

Check base URI, relative paths, filenames, fragments, case sensitivity, and registry mappings. A common mistake is moving a file to a new directory without updating relative references.

### Duplicate identity

Two documents share the same `$id` or canonical identifier, leaving the resolver unable to tell which is authoritative. Every identity needs a clear owner and lifecycle.

### Wrong target kind

The target exists yet is not the schema/response/parameter expected at the usage site. Check component categories and validator APIs.

### Stale reference

A consumer still references an old version or shifted alias. Inspect lockfiles/manifests, caches, and registry metadata.

### Cyclic dependency

Print the cycle path and classify edge kinds. Schema recursion may be valid, whereas inheritance or build dependency cycles may be invalid.

### Validator and runtime interpret differently

Code generators may use a different dialect or version than runtime validators. Pin tool versions, schema dialects, and resolver configs in the build. Use the same contract test suite across both environments when possible.

## 18. Organizing schemas to reduce risk

A repository structure can split by domain:

~~~text
schemas/
  common/
    money.schema.json
    address.schema.json
  customer/
    customer.schema.json
    customer-api.yaml
  order/
    order.schema.json
    order-api.yaml
  events/
    order-created.avsc
~~~

Guidelines:

- Shared definitions have clear domain owners.
- Avoid creating one giant `common` directory containing everything.
- Shared schemas need versioning and compatibility policies.
- Each document needs a canonical identity and dialect/version.
- Relative references must remain stable when packaged.
- Builds must bundle all schema dependencies or record how to resolve them.
- Breaking changes require migration plans and consumer reviews.

Domain-based organization helps avoid cyclic dependencies caused by multiple teams editing one shared set of definitions.

## 19. Pre-release checklist for a schema set

- Every document parses and declares the correct dialect/version.
- Each schema resource has a stable identity.
- No duplicate identifiers or ambiguous mappings exist.
- Every reference resolves to the right target kind.
- Relative URIs resolve against intended base URIs.
- Imports/includes and namespaces are valid.
- Cycles are classified per language policy.
- Constraints within and across schemas do not conflict.
- Valid and invalid sample payloads are tested.
- Producer/consumer compatibility has been verified.
- Versions/digests of dependency schemas are recorded.
- Resolvers restrict fetch sources and resources.
- Caches invalidate properly when content or identities change.
- SQL foreign keys/domain integrity are checked at the data layer when needed.
- Runtime validators and code generators use compatible semantics.

## 20. Common misconceptions

**"The referenced file exists, so the schema is valid."** Not enough. You must check fragments, target kind, dialect, version, and constraints.

**"`$ref` is just schema copy/paste."** Incorrect. Resolvers must honor base URIs, dialects, fragments, and evaluation semantics.

**"Schemas check that `customerId` exists in the database."** Incorrect. Schemas usually check data shape; databases/services verify concrete records.

**"Every cycle is an error."** Incorrect. Recursive schemas can be valid; cycles in inheritance or build graphs may be forbidden.

**"Two schemas with identical fields should share one component."** Not necessarily. Reuse is good only when they share the same concept and lifecycle.

**"Adding a field is always backward-compatible."** Not true across every format and consumer. Required/default/unknown-field semantics determine compatibility.

**"If the validator parses it, it understands the schema correctly."** Incorrect. Verify dialect, feature support, resolver, and version.

**"Fetching any URL in `$ref` is safe."** Unsafe. Allowlists, network/file access limits, and source checks are required.

**"Resolver caches only need to key by URL."** Insufficient if content at the URL can change. Use immutable versions or digests and explicit invalidation.

## 21. Self-check questions

1. Distinguish schema references from data references with examples.
2. Why does canonical identity differ from file path?
3. How do `$id`, base URI, and fragment interact when resolving `$ref`?
4. Why can a reference resolve successfully yet still be wrong?
5. Distinguish local references from external references.
6. Why shouldn't all cycles in a reference graph be forbidden?
7. How does schema referential integrity differ from SQL foreign keys?
8. How do backward compatibility and forward compatibility differ?
9. Which layers should a validator check before publishing a schema set?
10. Why can a resolver fetching arbitrary URLs pose security risks?

References allow specifications to be modularized and reused, while creating a dependency graph that must be managed. Define identity, namespaces, versions, and semantics for each reference type; verify targets exist, match kind, and remain compatible; distinguish valid recursion from forbidden cycles; and verify schemas, payloads, and data relationships at the proper layers. That way, validators and engines enforce a consistent contract instead of assuming all parts of a specification are in sync.

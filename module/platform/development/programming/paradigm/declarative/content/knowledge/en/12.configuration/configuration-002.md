# JSON, YAML, and XML Are Representation Formats, Not Programming Models

JSON, YAML, and XML are commonly used to store configuration, exchange data, and describe resources. They help represent structures such as objects, lists, attributes, and values. However, a file with JSON, YAML, or XML syntax does not by itself specify how that data should be interpreted, which rules must be validated, or what actions the system must perform.

The exact same YAML structure can be configuration for an application, input data for a program, a manifest for a controller, or merely a stored document. Meaning comes from the **data model, schema, domain-specific language (DSL), and interpreting component** that consume the content.

To understand declarative programming, four layers must be separated: representation format, data model, contract/schema, and execution semantics. When these layers are clearly designed, a specification can be written in multiple formats while still expressing the same intent; it is the engine that decides how to validate, plan, and execute that intent.

## 1. Four Layers to Distinguish

When a system reads a configuration file, the processing flow can be visualized as follows:

~~~text
JSON / YAML / XML
        |
        v
   Parser
        |
        v
In-memory data structure
        |
        v
Schema and validation
        |
        v
Domain model / DSL
        |
        v
Interpreter / Controller / Engine
        |
        v
Result, state, or side effects
~~~

Each layer addresses a distinct question:

| Layer | Question | Example |
|---|---|---|
| Representation format | How is the content written and parsed? | JSON object, YAML mapping, XML element |
| Data model | Which concepts and relationships are represented? | A service has a name, replica count, image, and ports |
| Schema/contract | Does the data match the allowed structure and value domain? | `replicas` is a positive integer; `name` is required |
| Execution semantics | What does the data mean and what must the engine do? | Controller maintains the exact replica count and checks readiness |

A parser only converts text into a data structure. The parser does not inherently know whether `replicas: 3` means creating three processes, three virtual machines, or three records. That meaning is defined by the model and the engine consuming the configuration.

A schema can check required fields, data types, value ranges, and some structural relationships. However, a schema does not itself execute operations to create resources, start services, or synchronize state. That is the responsibility of the interpreting component.

## 2. JSON, YAML, and XML Represent Data in Different Ways

These three formats can represent nested structures, but their data models and syntax rules differ.

### 2.1. JSON: object, array, and scalar

JSON has basic value types:

- Object: a collection of name/value pairs.
- Array: an ordered list of values.
- String: a sequence of characters.
- Number: a numeric value.
- Boolean: `true` or `false`.
- Null: the `null` value.

Example:

~~~json
{
  "service": {
    "name": "catalog-api",
    "replicas": 3,
    "enabled": true,
    "ports": [8080, 8443]
  }
}
~~~

JSON fits data interchange between systems because its syntax is relatively compact and widely supported. However, JSON has no standard comment syntax, no dedicated date/time type, and does not define how to execute its content. A string `"2026-12-09"` remains a string until the application interprets it as a date.

An object in the JSON model is a set of name/value pairs; the order of object members should not carry business meaning. Arrays are ordered, so element order can matter.

Duplicate key names within the same object are a source of ambiguity. Parsers may keep the first value, keep the last value, or handle them differently. Data contracts should forbid duplicate keys, and parsers should detect them rather than relying on inconsistent behavior.

### 2.2. YAML: mapping, sequence, and scalar

YAML uses indentation to represent structure:

~~~yaml
service:
  name: catalog-api
  replicas: 3
  enabled: true
  ports:
    - 8080
    - 8443
~~~

YAML provides mappings, sequences, and scalars, and supports comments, anchors, aliases, and several human-friendly shorthands. Consequently, YAML is often chosen for multi-layered configuration.

This convenience also introduces points that require attention:

- Indentation determines structure; mixing tabs and spaces can cause errors.
- Scalars may be type-inferred automatically by the parser.
- Scalar type inference rules differ across YAML versions and libraries.
- Anchors and aliases can reuse structures, but make content harder to read if overused.
- Parsers may differ in how they handle duplicate keys or custom tags.

For example, `true` is usually interpreted as a boolean, whereas `"true"` is a string. A date-like value may be converted into a date type by one parser and kept as a string by another, depending on version and settings. When data types matter, use explicit syntax and validate after parsing.

YAML does not itself define the meaning of keys like `replicas`, `image`, or `enabled`. Those names only have meaning when a schema or application defines them.

### 2.3. XML: element, attribute, text, and namespace

XML represents data as a tree of nodes. Elements can contain attributes, text, or child elements:

~~~xml
<service>
  <name>catalog-api</name>
  <replicas>3</replicas>
  <enabled>true</enabled>
  <ports>
    <port>8080</port>
    <port>8443</port>
  </ports>
</service>
~~~

XML has a clear tree structure and supports namespaces, attributes, mixed content, and schema mechanisms such as XML Schema Definition (XSD). It commonly appears in enterprise integration, structured documents, and legacy protocols.

Several distinctions to understand:

- Attributes and child elements are two different representation styles; the application or schema decides how each is used.
- Child element order may be significant, depending on the model and schema.
- Namespaces scope element names to avoid collisions between vocabularies.
- Text content must be parsed with the proper encoding and escaping rules.
- DTDs and external entities can pose security risks if the parser permits unnecessary external resource loading.

XML also does not itself define how a `service` element is deployed. It merely represents a data tree; the receiving application defines its meaning.

### 2.4. Comparison table

| Feature | JSON | YAML | XML |
|---|---|---|---|
| Primary structures | Object, array, scalar | Mapping, sequence, scalar | Element tree, attribute, text |
| Comments | Not in standard syntax | Supported | Comments supported |
| Indentation | Does not determine structure | Determines structure | Does not determine element relationships |
| Namespaces | No standard namespace mechanism | No domain namespace mechanism like XML | Has namespaces |
| Common schemas | JSON Schema | JSON Schema or custom post-parse schema | XSD, Relax NG |
| Typical uses | APIs, messages, documents | Configuration, manifests | Integrations, structured documents |
| Execution semantics | Defined by the application | Defined by the application | Defined by the application |

No format automatically makes a program declarative. A YAML file containing a list of shell commands can still be executed sequentially by a runner; a JSON object describing desired state only has declarative meaning when an engine understands and maintains that target state.

## 3. The Same Model Can Be Represented in All Three Formats

Suppose a domain model needs to describe a service with:

- Name `catalog-api`.
- Three desired replicas.
- Image version `2.4.1`.
- One HTTP port `8080`.
- Enabled state.

YAML:

~~~yaml
service:
  name: catalog-api
  replicas: 3
  image: registry.example/catalog-api:2.4.1
  enabled: true
  ports:
    - name: http
      number: 8080
~~~

JSON:

~~~json
{
  "service": {
    "name": "catalog-api",
    "replicas": 3,
    "image": "registry.example/catalog-api:2.4.1",
    "enabled": true,
    "ports": [
      {
        "name": "http",
        "number": 8080
      }
    ]
  }
}
~~~

XML:

~~~xml
<service>
  <name>catalog-api</name>
  <replicas>3</replicas>
  <image>registry.example/catalog-api:2.4.1</image>
  <enabled>true</enabled>
  <ports>
    <port>
      <name>http</name>
      <number>8080</number>
    </port>
  </ports>
</service>
~~~

All three examples can be converted into the same in-memory model:

~~~text
ServiceSpec {
    name: "catalog-api"
    replicas: 3
    image: "registry.example/catalog-api:2.4.1"
    enabled: true
    ports: [
        { name: "http", number: 8080 }
    ]
}
~~~

After parsing, the engine can validate the schema, verify the image, check permissions, and compare the configuration against current state. If the engine is designed around desired state, it can adjust the replica count, update the image, or keep the service enabled.

The deciding factor is not whether the file is written in YAML or JSON. The deciding factor is which domain model `ServiceSpec` has, what contract governs it, and what semantics the engine assigns to each field.

## 4. Data Formats Are Not Programming Models

A programming model specifies how computation, state, or behavior is described. A data format specifies how structures are serialized and parsed.

The same YAML file can be used in multiple ways:

~~~yaml
steps:
  - run: compile
  - run: test
  - run: package
~~~

If a runner interprets `steps` as a command list and executes each item in order, this file is input to a sequential workflow. YAML is merely how the data is written; the imperative behavior comes from the runner.

Another file:

~~~yaml
desired:
  service:
    replicas: 3
    status: ACTIVE
~~~

If a controller compares `desired` against the current state and continuously drives the resource toward 3 replicas, this configuration participates in a desired-state model. Declarativeness comes from the model's contract and the controller's behavior.

This can be summarized as:

- **Syntax** tells how it is written.
- **Parser** tells how text is converted into a structure.
- **Schema** tells which structures are valid.
- **DSL or domain model** tells which concepts the fields express.
- **Interpreter/engine** tells how the model is evaluated and executed.

Looking only at a `.json`, `.yaml`, or `.xml` file extension is not enough to conclude whether a program is declarative or imperative.

## 5. Schemas Validate Structure, Not Full Semantics

A schema describes the data contract. It typically defines required fields, types, value ranges, nested structures, and some cross-field relationships.

Simplified JSON Schema example:

~~~json
{
  "type": "object",
  "required": ["service"],
  "properties": {
    "service": {
      "type": "object",
      "required": ["name", "replicas", "image"],
      "properties": {
        "name": { "type": "string", "minLength": 1 },
        "replicas": { "type": "integer", "minimum": 1 },
        "image": { "type": "string", "minLength": 1 },
        "enabled": { "type": "boolean" }
      },
      "additionalProperties": false
    }
  },
  "additionalProperties": false
}
~~~

This schema can catch:

- Missing `service`.
- Missing `name`, `replicas`, or `image`.
- `replicas` being a string instead of an integer.
- `replicas` being less than 1.
- Disallowed fields when `additionalProperties` is `false`.

However, this schema cannot prove that the image exists in the registry, that the user has permission to deploy the service, that the cluster has sufficient resources, or that the service is actually ready.

### 5.1. Validation layers

A configuration system can validate across multiple layers:

| Layer | Check | Example |
|---|---|---|
| Parse | Is the syntax valid? | JSON commas, YAML indentation, XML tags |
| Structural schema | Are types and structure correct? | `replicas` is an integer |
| Domain validation | Are values valid under business rules? | Service name follows convention, port within range |
| Cross-field validation | Are fields mutually consistent? | If TLS is enabled, a certificate reference must be present |
| Authorization/policy | Is the sender authorized to request this? | Tenant may only use assigned namespaces |
| Runtime validation | Can the environment fulfill it? | Image can be pulled, sufficient resources exist |
| Reconciliation/health | Has actual state reached the target? | Sufficient replicas and passing readiness probes |

A good schema catches errors early, but it does not replace runtime checks or security policies.

### 5.2. JSON Schema and XSD have their own scopes

JSON Schema describes the structure and constraints of JSON data. XSD describes XML structure, data types, element order, and cardinality according to schema rules.

They are schema languages, not service deployment engines. A document can be valid against a schema and still fail to execute in a real environment.

In addition, a system may use YAML as its input format while converting YAML to JSON before applying JSON Schema. In that case, the schema validates the post-parse data model; YAML syntax details such as comments or scalar quoting styles are no longer part of the parsed object.

## 6. DSLs Create Domain Semantics from Data

A Domain-Specific Language (DSL) is a language designed for a specific domain. A DSL can have its own custom syntax or be embedded within a general-purpose data format.

For example, a deployment manifest might declare:

~~~yaml
apiVersion: platform.example/v1
kind: ServiceDeployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  image: registry.example/catalog-api:2.4.1
  strategy:
    type: RollingUpdate
~~~

The fields `apiVersion`, `kind`, `metadata`, and `spec` form the vocabulary of a DSL or API resource. YAML only represents the structure. The API version's schema dictates which fields are valid; the controller dictates the operational meaning of `replicas: 3` and `RollingUpdate`.

### 6.1. Same structure, two interpreters can yield different results

Suppose two applications both read:

~~~yaml
cache:
  enabled: true
  ttl: 300
~~~

Application A interprets `ttl` as seconds; Application B interprets it as milliseconds. Both parse the YAML and may accept the numeric type, yet their semantics differ.

A DSL contract must specify units, ranges, and value handling. Otherwise, syntactically valid configuration can still cause incorrect behavior.

### 6.2. DSL/API version is part of semantics

An `apiVersion` or `version` field helps the engine select the right schema and interpretation. When field meanings change, a compatibility strategy is needed:

- Preserve the meaning of legacy fields within the same version.
- Introduce a new version for incompatible changes.
- Provide clear conversion or migration steps.
- Define how unsupported fields are handled.
- Never silently change units or defaults.

If the same document is read by two engine versions with different semantics, results can differ even though the file content has not changed.

## 7. Omitted, Null, Empty, and Default Values

A common source of bugs is treating distinct data states as identical. In configuration, the following cases can carry different meanings:

- Field omitted.
- Field present with `null`.
- Field is an empty string.
- Field is an empty list.
- Field is an empty object.
- Field has value `false` or `0`.

Example:

~~~yaml
service:
  enabled: false
  replicas: 0
  labels: {}
  ports: []
  description: null
~~~

One should not assume these values are equivalent to omitting the field. The engine may define:

- Omitted `replicas`: use default 1.
- `replicas: 0`: request running zero replicas, if the API permits.
- `enabled: false`: explicitly disable the service.
- Omitted `enabled`: keep default or inherit from policy.
- `ports: []`: request declaring no ports.
- Omitted `ports`: leave the field unchanged or use default ports.
- `description: null`: clear description or indicate unknown, depending on the contract.

In update APIs, the distinction between omitted and `null` is especially important. A request omitting a field may mean "do not update this field," whereas `null` may mean "clear the current value."

### 7.1. Defaults can come from multiple layers

Default values may be applied by:

- The parser or conversion library.
- Constructors or model binding.
- The schema or API server.
- Admission/defaulting policies.
- The controller.
- The final application.

It is necessary to define which layer owns defaults. If multiple layers apply different defaults, behavior becomes unpredictable.

A good practice is documenting defaults in the schema or API documentation, testing after the defaulting step, and surfacing effective values when operators need to inspect them.

### 7.2. Do not use truthiness to check presence

In some languages, checks like `if value` treat `false`, `0`, empty strings, or empty lists as falsy. That does not mean the field is missing.

When processing configuration, check separately:

- Does the field exist?
- Is the value `null`?
- Is the data type correct?
- Is the value within the allowed range?

Otherwise, a configuration like `replicas: 0` might be overwritten with a default of 1 even though the sender explicitly declared 0.

## 8. Ordering, Duplicate Keys, and References

### 8.1. Do not assume mappings/objects carry business ordering

JSON objects and YAML mappings are used as sets of key/value pairs. Do not rely on key order to represent execution order.

If order is meaningful, use an array or sequence:

~~~yaml
pipeline:
  steps:
    - name: build
    - name: test
    - name: package
~~~

Here, the order of elements in `steps` can be part of the workflow semantics. The engine must publish whether it runs sequentially, in parallel, or by dependency graph.

In XML, child element order may be considered significant by the schema or application. Therefore, follow the vocabulary's contract rather than applying general assumptions from JSON/YAML.

### 8.2. Duplicate keys must be detected

A YAML mapping can be written mistakenly as:

~~~yaml
service:
  replicas: 2
  replicas: 5
~~~

One parser may accept this and pick one value, while another parser may reject it or handle it differently. JSON has the same issue with duplicate member names. Configuration systems should reject duplicate keys to avoid parser-dependent outcomes.

### 8.3. Anchors, aliases, and merges do not replace an inheritance model

YAML can use anchors and aliases to reuse structures:

~~~yaml
defaults: &service_defaults
  enabled: true
  replicas: 2

service_a:
  <<: *service_defaults
  name: service-a
~~~

This is a feature of a YAML parser or supported extension, not a general domain inheritance policy. Verify whether the parser supports merge keys and inspect what the data looks like after alias resolution.

If environment-based configuration inheritance is needed, define explicit merge rules: which fields override, whether lists are replaced or appended, whether `null` deletes inherited values, and how conflicts are reported.

### 8.4. References and environment variables are application conventions

Example:

~~~yaml
database:
  host: DB_HOST_PLACEHOLDER
  password: DB_PASSWORD_REFERENCE
~~~

The placeholders in the example are not automatic YAML interpolation. The application or template engine must specify when variables are substituted, which variables are allowed, and what happens when a variable is missing.

Similarly, a string `secretRef: db-password` only becomes a secret reference when the engine understands that field. The parser does not automatically access a secret store.

## 9. Configuration Can Describe Data, Rules, or a Workflow

Not every configuration is just a set of values. Some configurations describe rules or dependency graphs.

### 9.1. Data configuration

~~~yaml
database:
  host: db.internal
  port: 5432
  poolSize: 20
~~~

The application reads the values and initializes a connection pool. The file does not open connections on its own; the program reading it makes the decisions.

### 9.2. Rule configuration

~~~yaml
accessPolicy:
  default: deny
  rules:
    - subject: analyst
      resource: reports
      actions: [read]
~~~

A policy engine interprets `default: deny` and the `rules` list as authorization rules. If you only parse the YAML without a policy engine, this remains plain data.

### 9.3. Workflow configuration

~~~yaml
tasks:
  build:
    command: compile
  test:
    command: run-tests
    dependsOn: [build]
  package:
    command: package
    dependsOn: [test]
~~~

A workflow engine can turn `dependsOn` into a dependency graph and decide execution order. Another engine might ignore that field if its schema does not define it. Semantics depend on the interpreter.

### 9.4. Desired state

~~~yaml
service:
  name: catalog-api
  desiredReplicas: 3
  desiredVersion: 2.4.1
~~~

A controller can compare against current state and reconcile. The difference between describing target state and describing execution steps comes from the controller's semantics, not from the fact that the file uses YAML.

## 10. Safety When Reading Untrusted Configuration

Configuration often comes from repositories, users, pipelines, or external systems. Parsing configuration should be treated as processing untrusted input.

Key principles:

- Limit file size, nesting depth, and element counts.
- Use safe, up-to-date parsers with explicit configuration.
- Disable execution of custom tags or arbitrary object construction when not needed.
- For XML, disable external entities and external DTDs when unnecessary to prevent XXE and external resource access.
- Control YAML aliases/anchors to avoid excessive expansion or resource exhaustion.
- Do not execute shell commands merely because a text field is named `command`; only a workflow engine with explicit permissions and policies should execute them.
- Never put secrets directly into committed configuration files or logs.
- Authenticate and authorize the sender before allowing the engine to apply a specification.
- Restrict which resource kinds, providers, plugins, or functions configuration is allowed to invoke.

### 10.1. Successful parsing does not mean authorized execution

A file can be syntactically valid and schema-valid yet contain an unauthorized request. For example, an unprivileged user might submit a manifest requesting a privileged workload or access to another namespace.

After structural validation, the system still requires authorization and policy validation. A structurally valid specification is not automatically a permitted request.

### 10.2. Do not let configuration become an arbitrary execution path

If a DSL has `command`, `script`, `template`, or `plugin` fields, treat them as high-risk execution surfaces. The engine must control the allowed command list, permissions, environment, secrets, and accessible resources.

Distinguish configuration that declares desired properties from configuration that specifies code to run. A single file may contain both; clearly identify which fields are data and which are executed by an interpreter.

## 11. Versioning, Compatibility, and Configuration Migration

Configuration often outlives a single application version. When schemas or semantics change, a compatibility policy is needed.

Examples:

- Version 1 interprets `timeout` as seconds.
- Version 2 switches to milliseconds.
- An old field is renamed.
- Default values change.
- A previously optional field becomes required.
- A field is no longer supported.

Without versioning, the same file may be interpreted differently after an engine upgrade.

### 11.1. Format version and model version are different

JSON, YAML, and XML have their own specification versions. However, applications also have schema or DSL versions. A YAML file valid under YAML syntax may still be invalid against an API's `apiVersion`.

Document clearly:

- Supported syntax or parser versions, if relevant.
- Schema/API version.
- Engine semantics version.
- Policy for handling unknown fields.
- How legacy documents are migrated.

### 11.2. Unknown fields need a policy

If an engine ignores unknown fields, typos can be hidden:

~~~yaml
service:
  replcias: 3
~~~

The author meant to declare `replicas`, but misspelled it as `replcias`. If the schema allows arbitrary fields and the engine ignores them, the service may silently fall back to an unexpected default.

In critical configuration areas, reject unknown fields or emit clear warnings. If extensibility is needed, constrain extension zones with namespaces or `extensions` objects that have their own contracts.

### 11.3. Migrations must preserve meaning

When migrating schemas, do more than rename fields. Check units, defaults, null semantics, ordering, and merge behavior. Provide testable conversion steps, show diffs before applying, and support rollback if migration produces invalid configuration.

## 12. From Configuration File to Executing Engine

A reliable configuration pipeline may include:

1. **Load:** read the file or receive the payload.
2. **Parse:** convert syntax into an object or tree.
3. **Normalize:** standardize types, names, units, and default values.
4. **Validate schema:** check structure and types.
5. **Validate domain:** check business rules and policies.
6. **Build model:** convert data into a domain model or DSL representation.
7. **Plan:** compute required changes or the dependency graph.
8. **Review/dry-run:** show operators the expected impact.
9. **Apply/evaluate:** execute or evaluate according to engine semantics.
10. **Observe:** verify actual state, report errors, and retain audit trails.

Diagram:

~~~text
File / API payload
       |
       v
Parse + Normalize
       |
       v
Schema validation
       |
       v
Domain + Policy validation
       |
       v
Build semantic model
       |
       v
Plan / Dry run
       |
       v
Review / Approval
       |
       v
Engine / Controller
       |
       v
Observed state + Diagnostics
~~~

Not every system includes every step, but separating them helps pinpoint whether an error belongs to syntax, schema, business logic, permissions, or runtime.

## 13. Connections to SQL, Java Stream, Logic, and Desired State

Declarative programming models can use JSON, YAML, or XML as input formats, yet declarative semantics come from the processing model.

| Model | Declarative part | Interpreting component |
|---|---|---|
| SQL | `SELECT`, `JOIN`, `WHERE`, `GROUP BY` | Query planner and database engine |
| Java Stream | `filter`, `map`, `collect` | Stream pipeline and runtime |
| Logic rules | Facts and rules | Logic engine or rule engine |
| Constraint solving | Variables, domains, constraints | Constraint solver |
| Desired state | Target state and policies | Controller / reconciler |
| Workflow DSL | Tasks and dependencies | Workflow engine |

For example, a YAML file can describe a list of rules. A logic engine interprets them into relations and conclusions. If the same file is read by a program that merely prints its contents, no inference occurs.

Similarly, a JSON file can describe a query or pipeline. It only becomes a true DSL when a grammar, schema, semantics, and engine are defined.

## 14. Testing Configuration and Semantics

Testing should verify both parsing and post-interpretation meaning.

### 14.1. Syntax and schema testing

- JSON/YAML/XML files parse cleanly.
- Data types are recognized accurately.
- Required fields are present.
- Unknown fields are handled according to policy.
- Duplicate keys are detected.
- Namespaces and encodings are correct.
- Boundary values and `null` are handled as contracted.

### 14.2. Cross-format equivalence testing

If JSON, YAML, and XML are all supported for the same model, parse each document into a canonical object and compare:

~~~text
normalize(parseJson(jsonDocument))
    == normalize(parseYaml(yamlDocument))
    == normalize(parseXml(xmlDocument))
~~~

Post-normalization comparison must account for valid differences such as mapping order, numeric formatting, and defaults. Do not compare raw text strings directly, because the three formats have different syntax.

### 14.3. Semantics testing

Given the same semantic model:

- The engine produces the same change plan.
- Business constraints are validated identically.
- Default values take effect identically.
- Workflow ordering is preserved where meaningful.
- Side effects are controlled.
- Engine versions process documents according to their version.

### 14.4. Dry-run and runtime testing

Dry-run should report which resources will be created, modified, or deleted; which policies are applied; and which dependencies are unmet. Runtime tests verify that actual state converges and errors are clearly reported.

A configuration can pass parsing and schema validation yet fail at runtime due to missing permissions, insufficient resources, or unready dependencies. These states must be distinguished in reporting.

## 15. Common Mistakes

- **Treating YAML as a declarative language:** YAML is only a representation format; the controller or engine defines meaning.
- **Treating JSON as a complete data model:** JSON provides primitive types but knows nothing of field business rules.
- **Treating XML Schema as execution semantics:** XSD validates structure and types; it does not create resources or run workflows itself.
- **Relying on mapping key order:** JSON objects and YAML mappings should not be used as sequential step lists.
- **Confusing omitted, null, empty, and default:** These states can carry distinct meanings.
- **Trusting parsers to infer types identically:** Libraries and versions may handle scalars differently.
- **Ignoring duplicate keys:** Outcomes may depend on parser quirks.
- **Assuming environment variables are interpolated automatically:** Placeholders only have meaning if the application defines them.
- **Ignoring schema versioning:** The same document can be interpreted differently after an upgrade.
- **Allowing arbitrary unknown fields unchecked:** Typos may be ignored and lead to unexpected defaults.
- **Parsing XML or YAML unsafely:** External entities, aliases, or custom tags can introduce risks.
- **Executing commands based solely on file content:** Configuration must pass authorization, policy, and privilege limits.
- **Checking syntax only:** A file that parses successfully is not guaranteed to be business-valid or executable.

## 16. Process for Designing a Configuration Format

1. **Define the domain model.** List objects, attributes, relationships, and lifecycles.
2. **Choose the representation format.** Consider JSON, YAML, or XML based on exchange needs, readability, tooling, and compatibility.
3. **Define the schema.** Specify types, required fields, value ranges, keys, and nested structures.
4. **Define semantics.** Explain which state or decision each field affects.
5. **Specify null, omitted, empty, and defaults.** Never leave the parser or application to guess.
6. **Manage versions and migrations.** Ensure legacy documents have deterministic interpretation.
7. **Enforce security controls.** Restrict parsers, plugins, commands, secrets, and apply permissions.
8. **Build a validation pipeline.** Separate parse, schema, domain, policy, and runtime checks.
9. **Support plan or dry-run.** Display impact before applying.
10. **Test semantics and operations.** Verify cross-format equivalence, errors, retries, and actual state.

## 17. Key Principle to Remember

JSON, YAML, and XML are data representation formats. They define syntax and structures recognized by parsers, but they do not themselves define a programming model, business rules, or system actions.

For a document to serve as meaningful declarative configuration, it requires a domain model, schema, semantics, versioning, and an interpreting engine. The parser turns text into data; the schema validates structure; domain validation checks rules; and the controller or engine plans and executes.

**Format tells how data is written; model and engine tell what data means and what the system must do with it.** Separating these two layers makes configuration easier to validate, more compatible, and safer.

# Distinguishing Configuration Data, Behavior Specifications, and Executable Programs

A software system typically receives multiple kinds of inputs: configuration values, business rules, desired-state specifications, and control programs. These inputs may all reside in YAML, JSON, properties files, or source code, but sharing the same storage format does not mean they play the same role.

**Configuration data** provides values to adjust an existing program. **Behavior specifications** describe conditions, rules, or states that the system must satisfy. **Executable programs** describe the computations and operations that the runtime executes to produce results. The boundaries between them can overlap: a behavior specification also requires an engine to execute it, while configuration may contain expressions or a DSL. What matters is clearly identifying who reads the data, who interprets the rules, and which component is responsible for producing side effects.

In declarative programming, this distinction helps prevent turning a configuration file into a dumping ground for hard-to-control logic, while avoiding confusion between stating the target state to achieve and specifying every step to reach it.

## 1. Three Types of Inputs with Different Purposes

### Configuration data

Configuration data is the set of values that a program or service reads to adjust how it operates. It typically answers questions such as:

- Which endpoint should be used?
- What is the timeout limit?
- Is this feature enabled?
- Which service should it connect to?
- What is the maximum number of retries?
- Which log level is enabled?

Example:

~~~yaml
service:
  name: order-api
  port: 8080
  requestTimeout: 3s
  maxRetries: 2
  logging:
    level: INFO
~~~

This file provides values. By itself, it does not define the retry algorithm, how requests are handled, or how logs are written. The program already implements those behaviors; the configuration only adjusts parameters.

### Behavior specification

A behavior specification describes what the system must satisfy or the outcome an engine needs to produce. It typically answers:

- What state is considered valid?
- Which conditions must always hold?
- When multiple choices exist, which criteria take priority?
- Which attributes must a resource have?
- Is a request valid according to policy?

Example:

~~~yaml
workload:
  replicas: 3
  selector:
    app: order-api
  availability:
    minimumReady: 2
  policy:
    imageMustBePinned: true
~~~

The specification states that the workload needs three replicas, at least two ready, and the image must be pinned to a specific version. A controller or policy engine must interpret these requirements, observe the actual state, and then act or report errors to satisfy them.

Some fields such as `replicas` may also be called configuration in practice. Classification depends on role: if it is merely an input value for an application, it is config data; if it is part of a desired-state contract that a controller continuously maintains, it participates in a behavior/desired-state specification.

### Executable program

An executable program describes computations or operations under a specific control model. It typically answers:

- Which step executes first?
- Which condition leads to which branch?
- How is data iterated over?
- At what point is an API called or data written?
- How are errors handled and recovered from?

Example:

~~~java
for (int attempt = 1; attempt <= maxRetries + 1; attempt++) {
    try {
        return client.send(request);
    } catch (TransientException ex) {
        if (attempt == maxRetries + 1) {
            throw ex;
        }
        backoff(attempt);
    }
}
throw new IllegalStateException("unreachable");
~~~

This snippet describes the sequence of attempting to send a request, catching errors, checking the attempt count, and waiting before the next try. `maxRetries` may come from configuration data; the retry algorithm resides in the program.

## 2. Comparison Table of the Three Concepts

| Aspect | Configuration data | Behavior specification | Executable program |
|---|---|---|---|
| Purpose | Provide tuning values | State conditions or target states to satisfy | Describe computations and operations |
| Core question | Which value to use? | What must the system satisfy? | Through which steps is it executed? |
| Common contents | Parameters, flags, endpoints, thresholds | Invariants, policies, constraints, desired state | Functions, control expressions, loops, calls |
| Interpreting component | Config loader and application | Rule engine, solver, controller, or policy engine | Runtime / interpreter / compiler |
| Direct impact | Usually indirect through the application | Depends on the engine; may lead to state changes | Can directly produce side effects |
| Typical change | Change a timeout or endpoint | Change validity conditions or target state | Change an algorithm or processing sequence |
| Testing | Schema, values, environment, precedence | Correctness of rules and derived outcomes | Logic, branches, errors, side effects |

Classification should not rely solely on file extensions. YAML can hold config data, desired state, or a DSL. JSON can be plain data, a policy document, or a program for an interpreter. Role is determined by schema, semantics, and the consuming component.

## 3. One Requirement Represented in Three Ways

Suppose a service needs to send requests to an external API, retrying only on transient errors and without exceeding the allowed processing time.

### As configuration data

~~~yaml
client:
  endpoint: https://api.example.test
  timeout: 2s
  maxAttempts: 3
  retryOn:
    - CONNECTION_RESET
    - TEMPORARY_UNAVAILABLE
~~~

The values indicate the endpoint, timeout, maximum total send attempts, and the group of errors eligible for retry. The program must define how to apply them. For example, the config loader may verify that `maxAttempts` is greater than 0 and `timeout` is greater than 0.

### As a behavior specification

~~~text
RequestPolicy:
    endpoint must be an allowed endpoint
    each request must complete within the time limit
    only transient errors may be retried
    total send attempts must not exceed 3
    the request has a final outcome of success or failure
~~~

The specification describes the conditions that behavior must obey. A policy engine or execution component can verify whether the configuration is valid or generate a plan that satisfies the conditions.

### As an executable program

~~~java
Response sendWithPolicy(Request request, ClientPolicy policy) {
    for (int attempt = 1; attempt <= policy.maxAttempts(); attempt++) {
        try {
            return httpClient.send(
                request,
                policy.endpoint(),
                policy.timeout()
            );
        } catch (Exception ex) {
            if (!policy.isRetryable(ex)
                    || attempt == policy.maxAttempts()) {
                throw ex;
            }
            sleep(policy.backoffFor(attempt));
        }
    }
    throw new IllegalStateException("unreachable");
}
~~~

The program decides the sending order, error classification, waiting, and stopping. It reads configuration data to obtain parameters while needing to be implemented so that it complies with the behavior specification.

The three forms can coexist:

~~~text
Configuration data ------> Runtime parameters
                                  |
Behavior specification -> Validation / policy
                                  |
Executable program -----> Execution and side effects
                                  |
                                  v
                            Observable result
~~~

The specification can validate the program or configuration; the program uses the config; the runtime combines the pieces to produce the final behavior.

## 4. Configuration Data Needs a Clear Schema and Types

Config is often read from files, environment variables, command-line arguments, secret stores, or service discovery. If every value is simply read as a string and converted ad hoc, errors may only surface when a rarely used branch executes.

A configuration schema should describe:

- Field names and data types.
- Whether each field is required or optional.
- Default values.
- Valid value ranges or patterns.
- Relationships between fields.
- Schema version.
- How unrecognized fields are handled.
- Sensitive fields and secret sources.

Simplified schema example:

~~~yaml
type: object
required:
  - endpoint
  - timeout
properties:
  endpoint:
    type: string
    format: uri
  timeout:
    type: string
    pattern: "^[1-9][0-9]*(ms|s)$"
  maxRetries:
    type: integer
    minimum: 0
    maximum: 5
additionalProperties: false
~~~

A schema helps catch invalid configuration before the application uses it. However, a schema usually only checks structure and partial constraints; it does not replace business validation such as "the endpoint must belong to the environment's allowlist."

### Validation layers

| Layer | Example |
|---|---|
| Parsing | YAML/JSON has valid syntax |
| Schema/type | `maxRetries` is an integer |
| Range/format | Timeout is greater than 0, endpoint has valid format |
| Cross-field | `minReplicas` is not greater than `maxReplicas` |
| Environment/policy | Production endpoint must use an allowed domain |
| Runtime capability | The driver or service version supports the enabled feature |

Error messages should clearly indicate the field path, invalid value, and expected condition. For example, `client.maxRetries: expected integer in range 0..5` is more helpful than a generic "invalid config" message.

## 5. Behavior Specifications Need to Express Relationships and Invariants

Configuration data often contains discrete values. Behavior specifications often need to describe relationships among multiple values.

Examples:

~~~text
minReplicas <= replicas
replicas <= maxReplicas
readyReplicas >= minimumReady
imageDigest must be specified
every endpoint must belong to the allowlist
~~~

These conditions can be checked by a validator, policy engine, or constraint solver. If a condition is not satisfied, the system can reject the configuration, report a non-compliant state, or search for another value if the model allows.

### Invariants and policies

An invariant is a condition that must always hold in the managed state. For example, the number of open connections must not exceed the limit; an account cannot simultaneously be locked and marked active under the same business state.

A policy is a rule that decides what is permitted or forbidden. For example, only images from trusted registries may be deployed. Policies can be evaluated upon request creation, upon resource updates, or continuously during operation.

A behavior specification typically needs to define:

- Scope of target objects.
- Preconditions.
- Conditions that must be satisfied.
- Handling when unsatisfied.
- Evaluation timing and data sources.
- Handling when data is unknown.

Without defining how unknown data is handled, a policy may inadvertently over-allow or over-deny when data is missing.

## 6. Configuration and Desired State: Different Lifecycles

A configuration parameter is typically read when the application starts or when configuration is reloaded. Afterward, the application uses that value in its operations.

Desired state is typically maintained continuously by a controller:

1. Read the target state specification.
2. Read the current state.
3. Compute the difference.
4. Apply changes.
5. Re-observe and repeat.

For example, `logLevel: INFO` may be config data read by a logger at startup. By contrast, `replicas: 3` in a controller-managed resource is desired state: if the actual pod count drops to 2, the controller may create an additional pod.

Not every field in a desired-state document requires the controller to mutate it directly. A field may be a policy for validation, a limit, or merely an input to computation. It is necessary to identify which component is responsible for fulfilling each requirement.

### Static and dynamic configuration

| Type | Characteristics | Considerations |
|---|---|---|
| Static at startup | Read once when the process starts | Changes usually require a restart |
| Dynamic reload | Re-read when the file or config source changes | Needs synchronization and reload error handling |
| Per-request lookup | Retrieved at processing time | Latency, consistency, and source failures |
| Desired state reconciliation | Watches changes and continuously converges | Needs idempotency, retries, and ownership |

Choose the lifecycle according to need. A rarely changing timeout may only need to be read at startup; a policy may need dynamic updates; a workload needs a controller to maintain state over time.

## 7. Multiple Configuration Sources and Precedence Rules

Applications often receive configuration from multiple layers:

~~~text
Default values
      |
      v
Configuration file
      |
      v
Environment-specific file
      |
      v
Environment variables
      |
      v
Command-line arguments
      |
      v
Effective configuration
~~~

The order above is only an example; frameworks and applications may define different precedence. What matters is having clear, observable, and testable rules.

Example:

~~~yaml
# defaults
http:
  timeout: 2s
  maxConnections: 100
~~~

~~~yaml
# production override
http:
  timeout: 1s
~~~

If the merge mechanism is key-based, the effective configuration may be `timeout = 1s` and `maxConnections = 100`. However, if a tool replaces the entire `http` object, `maxConnections` may be lost. One should not assume every loader merges by the same rules.

### Precedence rules must be published

- Which source has higher priority?
- Does merging happen per field, per object, or via full replacement?
- Are lists appended, replaced, or merged by key?
- Does `null` mean delete, set to null, or do not override?
- Are unrecognized fields ignored or treated as errors?
- Is the effective configuration recorded for diagnostics?

If two sources specify different values, the system should have a clear resolution rule rather than relying on undocumented file loading order.

### Avoiding hard-to-reproduce effective configurations

A common mistake is saving only the original configuration file without recording information about overrides. When an incident occurs, operations teams do not know which values the process actually used.

You can record:

- The version or hash of each configuration source.
- Active environment and profile.
- Which source won precedence for each critical field.
- Reload timestamp and validation result.
- Schema/configuration version.

Do not write plaintext secrets into logs or effective configuration snapshots.

## 8. Configuration Can Become a Programming Language

A configuration file may initially contain only values:

~~~yaml
timeout: 3s
retries: 2
~~~

Later, the system adds expressions:

~~~yaml
retry:
  when: "status == 503 || error == CONNECTION_RESET"
  delay: "min(1000ms * attempt, 5000ms)"
~~~

Once it has expressions, variables, functions, conditionals, and nesting, the file approaches a DSL. It requires a parser, type checking, function restrictions, and expression evaluation rules.

If configuration allows arbitrary function calls, unbounded loops, file access, or network access, it can become a full-fledged executable program. At that point, calling it "just config" does not reduce the risk.

### Levels of expressiveness

| Level | Contents | Controls |
|---|---|---|
| Plain values | Numbers, strings, booleans, lists | Schema and range validation |
| Typed structures | Nested objects, maps, enums | Schema, defaults, and versioning |
| Declarative rules | Conditions, constraints, policies | Parser, semantic validation, and policy engine |
| Expression DSL | Functions, operators, variable references | Type checking, language restrictions, and sandboxing |
| Executable script | Control flow, function calls, I/O | Code management workflow, execution permissions, and program-level testing |

There is no absolute boundary between a DSL and a program. A DSL can be Turing-complete; a simple configuration can also trigger powerful actions. It must be evaluated based on actual capabilities and the permissions granted by the runtime.

### Why shouldn't arbitrary scripts be embedded in config?

Arbitrary scripts can:

- Read environment variables or sensitive files.
- Make network calls to unauthorized endpoints.
- Spawn processes or mutate external state.
- Run too long or consume unbounded resources.
- Depend on uncontrolled libraries or runtime versions.

If a script is truly needed, manage it like source code: review, versioning, testing, authorization, and execution limits. If only business conditions are needed, a small DSL with an explicit allowlist of operators and functions is usually easier to control.

## 9. How Should Configuration and Programs Be Versioned Differently?

Configuration typically changes by environment or operational needs; programs typically change by software release. However, both require history and reproducibility.

Several principles:

- Store non-sensitive config in an appropriate version control system.
- Separate secrets from regular configuration; reference secrets via a secret manager or secure provisioning mechanism.
- Attach a schema version to identify which contract the config belongs to.
- Provide migration or compatibility rules when renaming fields or changing types or meanings.
- Record the version of the program that consumed the configuration.
- Never allow an old configuration to silently take on a different meaning after an upgrade.

### Schema evolution

Suppose the initial version uses:

~~~yaml
retries: 3
~~~

A later version changes it to:

~~~yaml
retry:
  maxAttempts: 3
~~~

The application must decide:

- Are both forms supported during a transition period?
- If both coexist, which field takes precedence?
- When will the old field be removed?
- Is the configuration migrated automatically or must operators update it?
- How are incompatible configuration files detected before deployment?

A controlled migration prevents the same field from being interpreted differently across application versions.

## 10. Configuration Security and Trust Boundaries

Configuration can affect access permissions, endpoints, features, and execution behavior. Therefore, it is part of the attack surface.

### Secrets are not ordinary configuration

Values such as passwords, API tokens, private keys, and credentials should not be stored in public configuration files or logs. Instead, configuration can reference secret names:

~~~yaml
database:
  host: db.internal
  username: service_user
  passwordRef:
    secretName: order-api-db
    key: password
~~~

The runtime retrieves secrets through an authorized mechanism. Read permissions, rotation, and auditing must be controlled, and secrets must be kept out of exception messages or effective config dumps.

### Untrusted configuration

If users, tenants, or plugins can submit configuration, treat that content as untrusted input:

- Validate schema and enforce size/depth limits.
- Limit element counts, string lengths, and parse time.
- Allow only published fields.
- Avoid dynamic class loading or arbitrary reflection from class names supplied by config.
- Restrict functions and resources if expressions/DSL are supported.
- Check permissions for every operation that configuration can trigger.

Syntax validation is not enough to ensure safety. A configuration that is completely schema-valid may still request a forbidden internal endpoint or grant permissions beyond policy.

## 11. Testing Configuration, Specifications, and Programs

The three types of inputs require different testing layers, even though they may share an integration test suite.

### Testing configuration data

- Valid configurations are parsed into the correct types.
- Missing required fields are reported clearly.
- Out-of-range values are rejected.
- Defaults are applied properly.
- Precedence among files, environment, and command line matches documentation.
- Unknown or deprecated fields are handled according to policy.
- Secrets do not appear in logs.

### Testing behavior specifications

- Every invariant is checked.
- Edge cases and unknown data are handled explicitly.
- Two conflicting rules produce a conflict/invalid result with an explanation.
- Desired state changes lead to appropriate actions.
- The controller converges and does not produce unintended repeated side effects.
- Policies are tested for both allow and deny cases.

### Testing executable programs

- Unit tests for branches and computations.
- Integration tests for APIs, databases, and external systems.
- Error, timeout, retry, and cancellation testing.
- Idempotency checks when operations can be re-run.
- Concurrency and event ordering tests where applicable.
- Permission and resource limit checks.

### Combined testing

A valid configuration can trigger a buggy program; a correct program can receive a flawed specification. Therefore, integration tests should include:

1. A specific config version.
2. A specific schema and behavior specification version.
3. A specific program version.
4. A defined dataset or initial state.
5. Expected outcomes and side effects.

This combination forms a reproducible unit. When an issue arises, the development team can pinpoint whether the fault lies in configuration data, the specification, the program, or the execution environment.

## 12. A Clear Input Processing Pipeline

A system can organize its pipeline as follows:

~~~text
Config / desired spec source
          |
          v
      Load / Parse
          |
          v
      Schema validation
          |
          v
   Merge and precedence
          |
          v
 Semantic / policy validation
          |
          v
   Effective configuration
          |
          v
 Runtime / controller / solver
          |
          v
    Results and side effects
~~~

Not every system needs every step. A small application may only parse and validate; a desired-state platform may need merging, policy evaluation, and reconciliation. However, each step should have a clear responsibility and errors should be reported at the right layer.

In particular, loading config should never silently perform unpredictable side effects. Separating data reading/validation from applying changes makes testing, reviewing, and rolling back easier.

## 13. How to Decide Between Config, Behavior Spec, or Code

Start from the nature of the requirement:

| Question | Usually appropriate choice |
|---|---|
| Only need to vary a parameter per environment? | Configuration data |
| Need to describe invariants, policies, or state to maintain? | Behavior / desired-state specification |
| Need specific algorithms, loops, error handling, and I/O? | Executable program |
| Multiple sources contribute values according to rules? | Specification + merge or arbitration engine |
| Users need to express constrained conditions? | DSL or policy language with schema and sandbox |
| Logic needs versioning, review, and testing like software? | Source code or DSL managed as code |

Some practical principles:

1. Keep config data simple, typed, and schema-backed.
2. Place policies/invariants where they can be verified and explained.
3. Let executable programs handle algorithms and side effects.
4. Do not let multiple sources write the same value without ownership/precedence rules.
5. Manage expression-bearing DSLs with the same discipline as source code.
6. Retain sufficient versions and provenance to reproduce behavior.

## Conclusion

Configuration data provides values to tune a program; behavior specifications describe conditions, policies, or states the system must satisfy; executable programs describe how to compute and produce side effects. A YAML or JSON file can play a role at any layer, depending on its schema and the engine interpreting it. Good design clarifies boundaries between layers, validates configuration with schemas, evaluates specifications with policy/constraint engines, and manages execution logic as software. When a DSL is needed, explicitly define its expressive power and the permissions the runtime grants it. As a result, configuration is easy to change, specifications are easy to verify, and programs are easy to test and operate.

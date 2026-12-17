# Restricting type, length, and value range of input parameters

## Objectives and scope

CI/CD pipelines receive data from many sources: manual run parameters, pull requests, webhooks, API dispatches, environment variables, configuration files, commit metadata, and outputs from other jobs. These values can dictate which command executes, which runner is chosen, which dependencies are fetched, which secrets are requested, where artifacts are placed, or which environment is deployed to. If a pipeline merely checks that a parameter "has a value", malformed data or user-controlled data can lead to logic flaws, injection, out-of-scope resource access, and excessive resource consumption.

This lesson belongs to the **DEVSECOPS_PIPELINE_SECURITY** module and focuses on **restricting the type, length, and value range of input parameters**. Topics include defining input boundaries, schema design, data type checks, length and count limits, allowlists, data normalization, path and command argument handling, passing data across workflows, and testing valid and invalid cases.

The objective is to ensure every value is used strictly within its intended scope and purpose. Input validation must occur at the ingestion boundary and be repeated at components authorized to perform sensitive actions. The fact that one job validated data does not mean downstream services or workflows may implicitly trust it.

After studying this lesson, learners can:

- Identify data sources entering the pipeline and assess their trust levels.
- Design schemas specifying types, required fields, defaults, and allowed value sets.
- Enforce length, size, element count, and range bounds per parameter.
- Distinguish syntactic validation, semantic validation, and authorization checks.
- Prevent input data from causing shell injection, path traversal, or out-of-scope resource selection.
- Pass data safely across workflows, jobs, actions, and services.
- Construct error messages that do not leak secrets or sensitive data.
- Test boundaries, malformed inputs, and out-of-range cases before letting the pipeline proceed.

## 1. Defining input boundaries

### 1.1. Where pipelines receive data

Inputs are not limited to fields declared in a workflow run UI. A pipeline can ingest data from:

| Source | Examples | Risks to evaluate |
|---|---|---|
| Manual run parameters | Environment, version, build profile | Users selecting out-of-scope targets or entering oversized values |
| Pull requests | Branch, title, body, changed files | Data controlled by forks or external contributors |
| Pushes and tags | Ref, commit, tag name | Values containing special characters or outside release branches |
| Webhooks | Event type, repository, artifact metadata | Spoofed requests, replays, or oversized payloads |
| API dispatch | JSON body, query parameters | Wrong data types, unexpected fields, or oversized requests |
| Environment variables | Values forwarded from prior jobs | Mutable contents or untrusted data propagated forward |
| Configuration files | YAML, JSON, manifests | Deep nesting, huge element counts, or out-of-schema fields |
| Job outputs | Artifact path, digest, version | Data generated upstream without verification |
| External systems | Registries, package metadata, scan results | Mutable, incomplete, or untrusted contents |

Inventory every source and the first location where data is read. For each source, determine who can create or modify the data, what the platform already verified, where the data can propagate, and which components use it to take action.

### 1.2. Do not confuse event authentication with data validation

A valid webhook signature or API token can prove the request sender, but does not prove every field in the payload is valid. An authenticated user can still submit a nonexistent version, an out-of-policy environment name, or an oversized package list.

Distinguish:

- **Source authentication:** which principal or system sent the request.
- **Structural validation:** does the payload match the expected format and schema?
- **Semantic validation:** is the value valid in business logic and current system state?
- **Authorization:** is the principal permitted to perform the action on the chosen resource?

For instance, an authenticated registry webhook may carry a syntactically valid package name that belongs to a namespace outside the pipeline's permitted scope. The pipeline must still check resource scope before fetching or publishing.

### 1.3. Tracing data across boundaries

A value can traverse multiple components:

```mermaid
flowchart LR
    A["User / Event / API"] --> B["Ingestion and source authentication"]
    B --> C["Schema and boundary validation"]
    C --> D["Orchestration workflow"]
    D --> E["Job / Action / Script"]
    E --> F["Privileged service"]
    F --> G["Registry / Cloud / Environment"]
    C --> H["Audit and validation results"]
    F --> H
```

At every transition, clarify:

- Where the original value came from.
- Whether it was transformed or normalized.
- Which types and limits were checked.
- Whether any fields were added from trusted metadata.
- Whether the next receiving component re-validates.
- Whether the data can influence commands, paths, resources, or permissions.

Do not rely on variable names like `validated_input` or `trusted_ref` to conclude data is safe. Require evidence of actual checks and data provenance.

## 2. Designing input schemas

### 2.1. Declaring every field explicitly

Each parameter needs an explicit definition:

- Name and purpose.
- Data type.
- Required vs. optional.
- Default value.
- Allowed value set or numeric range.
- Minimum and maximum length.
- Minimum and maximum element counts if a list.
- Formatting rules.
- Permitted supplying sources.
- Sensitivity classification.
- Actions it can affect.
- Behavior when invalid.

For example, `deploy_environment` should not be an arbitrary string. If the system only supports `staging` and `production`, declare an enum or allowlist with exactly those two values. If users can choose an application version, define supported version formats and verify the version exists in a trusted release source.

### 2.2. Choosing concrete data types

Do not use strings for everything. Explicit types eliminate many invalid cases right at the ingestion layer.

| Type | Example | Required checks |
|---|---|---|
| Boolean | `run_scan` | Accept only true or false per schema |
| Integer | `retry_count` | Numeric range and maximum limit |
| Number | `coverage_threshold` | Range, precision, and NaN/Infinity rejection |
| Enum | `environment` | Strictly defined allowed values |
| String | `release_note` | Length, encoding, and content rules |
| Version | `2.4.1` | Version parser and versioning policy |
| Identifier | `service_api` | Strict pattern and allowlist |
| Array | Package list | Element count, per-element type, duplicates |
| Object | Release info | Field schema, nesting depth, disallowed properties |
| Secret reference | Secret reference name | Permitted scope and access permissions |

If the platform only exposes string inputs for a field, parse strictly into the target type. Avoid implicit coercion that silently turns malformed values into defaults without raising errors.

### 2.3. Required, optional, and default values

For each field, decide:

- Is it required?
- If missing, is a safe default available?
- Is an empty value equivalent to missing?
- Is `null` permitted?
- Can default values alter permissions or target environments?

Never use implicit defaults to select `production`, grant write permissions, enable publishing, or bypass security gates. Sensitive operations should require explicit selection and independent authorization checks.

Avoid treating three distinct states identically: omitted field, empty value, and `null`. They can carry different semantics. Schemas must define them clearly to prevent fallback logic bypasses.

### 2.4. Rejecting undeclared properties

For APIs and configuration files, consider strict schema mode: reject undeclared fields instead of silently ignoring them. Extra fields may indicate an outdated client version, typos, or an attempt to inject data into unintended processing branches.

If extensibility is needed, use explicit schema namespaces or versioning rules. Do not accept arbitrary properties and let downstream components decide piecemeal whether to consume them.

### 2.5. JSON Schema example

The following example describes a tightly bounded build request. It is a reference schema per JSON Schema Draft 2020-12; pipelines must use a compatible validator and add business checks at processing time.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["environment", "release_version"],
  "properties": {
    "environment": {
      "type": "string",
      "enum": ["staging", "production"]
    },
    "release_version": {
      "type": "string",
      "minLength": 5,
      "maxLength": 64,
      "pattern": "^[0-9]+\\.[0-9]+\\.[0-9]+(?:-[A-Za-z0-9.-]+)?$"
    },
    "run_security_scan": {
      "type": "boolean",
      "default": true
    },
    "retry_count": {
      "type": "integer",
      "minimum": 0,
      "maximum": 2,
      "default": 0
    }
  }
}
```

The schema constrains structure and certain value properties. `default` in JSON Schema is typically an annotation; not every validator populates default values automatically. When applying defaults, do so in an explicit processing step and record the effective values. Confirming `environment` belongs to the enum also does not replace checking whether the caller has permission to deploy to that environment.

The version pattern in the example only illustrates `major.minor.patch` numerals with a simple suffix; it does not implement full Semantic Versioning rules. When contracts require full SemVer, use a dedicated parser and validate against versioning policy rather than writing hard-to-maintain complex regexes.

## 3. Enforcing type, length, and size limits

### 3.1. String length

Every string must have minimum and maximum bounds suited to its purpose. Examples:

- Environment name: short length, enum or allowlist.
- Release note: longer, yet still bounded.
- Identifier: tight pattern and fixed or narrow length range.
- URL: bounded length and restricted scheme/host.
- Commit reference: bounded length and format matching source control.
- Package name: package ecosystem rules and internal namespace constraints.

Consider length in both characters and bytes. Unicode characters can occupy multiple bytes; some representations use combining marks. When limits apply across multiple tiers, align units of measurement so gateways do not accept values rejected downstream or vice versa.

Do not arbitrarily truncate strings to fit limits. Truncation can turn two distinct values into the same identifier or alter resource names. Reject out-of-bounds values and return a clear error.

### 3.2. Payload size limits

Beyond individual fields, bound the entire request or file:

- Total payload byte count.
- Number of object properties.
- Number of array elements.
- Nesting depth of objects.
- Individual element sizes.
- Number of attachments or artifacts.
- Decompressed size when accepting archives.
- Total number of jobs spawned from a payload.

A small request can still contain deeply nested structures or huge element counts that exhaust CPU and memory. Size limits at reverse proxies or API gateways protect before parsers run; application validators must still check structure and cardinality.

### 3.3. Count and cardinality limits

For lists, define:

- Minimum and maximum element counts.
- Type of each element.
- Whether duplicates are allowed.
- Whether order must be preserved.
- Total normalized size.
- Maximum resources the list may provision.

For example, a package selection parameter might allow up to 20 packages from an allowlist. If each package spawns a job, the list bound also bounds fan-out. Do not cap only element counts; verify expected total cost and access rights for every item.

### 3.4. Integers and floating-point numbers

For integers:

- Parse using an explicit radix, usually base 10.
- Reject strings with trailing characters or unexpected formatting.
- Set minimum and maximum bounds.
- Check for overflow against runtime numeric types.
- Do not silently round or truncate fractional parts.

For floating-point numbers:

- Define units and precision.
- Reject `NaN`, positive infinity, and negative infinity.
- Bound the numeric range.
- Specify rounding rules if needed.
- Avoid direct equality comparisons on floats when exact precision is required.

For example, `retry_count` should be an integer in 0–2; reject `2.7`, `-1`, `999999999999999999999`, or empty strings rather than silently coercing to 0.

### 3.5. Booleans and enums

Booleans must accept strictly two states per schema. Avoid language truthy/falsy checks where strings like `"false"` may evaluate to true in certain contexts.

Enums should use closed sets and enforce published case-sensitivity rules. Do not automatically fold `Production`, `prod`, and `PROD` into `production` unless alias rules are explicitly defined and pre-checked.

If values affect permissions, never treat a client-sent enum as proof of authorization. Enums only constrain choices; access control still depends on identity and policy.

## 4. Allowlists and semantic validation

### 4.1. Prefer allowlists for finite choices

If the system supports a fixed set of options, declare the allowed values explicitly. Examples:

- Environments: `staging`, `production`.
- Build profiles: `debug`, `release`.
- Regions: deployed region list.
- Registries: approved internal endpoints.
- Runtimes: still-supported versions.
- Action modes: defined operations.

Allowlists shrink the attack surface and avoid reliance on overly broad regexes. Manage allowlist changes as policy updates with owners and reviews.

### 4.2. Regex does not replace business checks

Regex fits syntactic checks, such as ensuring identifiers contain only lowercase letters, digits, and hyphens. However, a pattern-matching string may still not exist or not be authorized.

Examples:

- `prod-eu-1` matches the pattern yet that region may not be approved by the organization.
- `v9.9.9` matches SemVer format yet no corresponding release exists.
- `service-admin` matches service naming yet the caller lacks access to that service.

After syntax checks, verify values against authoritative sources or trusted policies. Avoid complex regexes susceptible to excessive CPU consumption on long strings; enforce length limits prior to regex evaluation.

### 4.3. Validating branch, tag, and commit names

Do not assemble commit or branch identities from arbitrary strings. Prefer metadata supplied by the source control platform and verify:

- Source repository.
- Event type.
- Ref and ref type.
- Commit SHA.
- Review or branch protection status.
- Initiating principal.
- Relationship between pull request and head/base repositories.

If a workflow accepts a user-entered ref, accept only allowlisted refs and resolve to a concrete commit prior to building. Never use branch strings as proof that code was reviewed or belongs to a production branch.

### 4.4. Validating resources and environments

Parameters such as `target_project`, `cluster`, `namespace`, or `registry` determine where pipelines write data. Never let callers freely select resources merely because values are syntactically valid.

Use server-side mappings or allowlists:

- Which resources the principal may select.
- Which environment each resource belongs to.
- Which actions are allowed on the resource.
- Whether extra approvals are required.
- Whether the resource is in an operable state.

Do not trust a caller-supplied `environment=production` field at face value. Verify the caller holds production permissions and the release request has complete approvals.

### 4.5. Intentional data normalization

Normalization may be necessary for whitespace, Unicode, casing, separators, or paths. However, normalization must never alter meaning or expand permissions.

Rules should specify:

- Whether leading/trailing whitespace is trimmed.
- Whether matching is case-sensitive.
- Whether Unicode normalization is applied.
- Whether multiple representations of the same value are accepted.
- Whether control characters or non-printable characters are rejected.
- Whether separators or encodings are normalized.

Normalize once at a defined boundary, then validate the result. Do not validate one representation and consume a different post-conversion representation. For identifiers and resource names, the safest approach is usually narrow formats, consistent normalization, and comparisons matching target system canonical rules.

## 5. Preventing injection when using parameters

### 5.1. Shell injection

An input string can turn into code if interpolated directly into a shell command. Unsafe example:

```yaml
- name: Build selected target
  run: ./build.sh ${{ inputs.target }}
```

If `target` contains shell control characters, the expression can alter the executed command.

A safer pattern passes values via environment variables, checks allowlists, and quotes variable expansions:

```yaml
- name: Build selected target
  env:
    TARGET: ${{ inputs.target }}
  run: |
    case "$TARGET" in
      api|worker|web)
        ./build.sh "$TARGET"
        ;;
      *)
        echo "Invalid target" >&2
        exit 1
        ;;
    esac
```

The example illustrates a POSIX-style shell pattern. Adapt to your actual shell and platform. Quoting variables preserves the value as a single argument; allowlists ensure only defined targets run. Avoid `eval`, dynamically constructed shell commands, or direct interpolation of untrusted data into scripts.

### 5.2. Command option injection

Even when shell-quoted, a value starting with a hyphen may be interpreted by the target program as a flag. For example, a filename `--config` could be parsed as an option instead of a filename.

Measures:

- Validate format and allowed values before invoking programs.
- Use APIs or libraries instead of shells wherever possible.
- Use the `--` delimiter if supported by the program to mark end of options.
- Pass arguments as an array rather than concatenating command strings.
- Never allow inputs to freely select executables or high-privilege flags.

Shell quoting does not replace validating how the target program parses arguments.

### 5.3. Path traversal and path validation

If a pipeline accepts filenames, directories, or artifact paths, inputs like `../` or absolute paths can escape the intended directory.

Measures:

- Prefer accepting identifiers over full paths.
- Join paths against a fixed root directory.
- Normalize paths and verify the resolved result remains inside the root directory.
- Handle symlinks per policy; do not inspect strings solely before resolution.
- Reject absolute paths, unexpected separators, and empty paths.
- Never use input filenames directly as high-privilege write destinations.
- Limit size and count of processed files.

Checking merely for `../` strings is insufficient because separators, encodings, symlinks, and normalization differ across operating systems. Use platform path libraries and check containment after resolution.

### 5.4. URLs, registries, and endpoints

Caller-supplied URLs can cause jobs to access unintended services or internal networks. If a pipeline must accept endpoints:

- Allow only required schemes, typically HTTPS.
- Enforce hostname or registry allowlists.
- Restrict ports and redirects per policy.
- Reject credentials embedded in URLs.
- Validate DNS and target addresses per network policy.
- Restrict access to loopback, link-local, or internal networks unless required.
- Bound response size and timeout.
- Log hostnames and request IDs appropriately; avoid logging tokens or secret-bearing query strings.

Never use URLs from pull requests or webhooks to fetch scripts, actions, or dependencies and immediately execute them. Fetch sources must be verified and contents pinned by digest or immutable identifier.

### 5.5. Injection into YAML, JSON, and templates

When generating configs from input data, avoid manual string concatenation. Use proper serializers to escape syntax correctly and preserve data types.

- Never concatenate inputs directly into YAML or JSON text.
- Prevent input data from injecting arbitrary keys or structures.
- Limit nesting depth, property count, and document size.
- Disable YAML aliases or unnecessary parser features posing resource-exhaustion risks.
- Never run untrusted data through template engines capable of evaluating expressions.
- Validate schema after deserialization.
- Never let PR-controlled configurations decide high privileges without review.

Serializers prevent syntax errors and structural injection; they do not decide whether a value is business-authorized.

## 6. Handling parameters within workflows and across jobs

### 6.1. Using platform-supported input types

Some CI platforms let workflows declare `boolean`, `number`, `choice`, `environment`, or `string`. Use concrete types whenever available and check each trigger's semantics.

In GitHub Actions, `workflow_dispatch` supports input types such as `boolean`, `choice`, `number`, `environment`, and `string`; reusable workflows using `workflow_call` declare `boolean`, `number`, or `string`. Note that the `inputs` context preserves boolean types, whereas `github.event.inputs` represents values as strings. Avoid truthiness comparisons on `"false"` strings or ambiguous conversions.

Example manual input declaration:

```yaml
on:
  workflow_dispatch:
    inputs:
      deploy_environment:
        description: Deployment environment
        required: true
        type: choice
        options:
          - staging
          - production
      run_scan:
        description: Run security scan
        required: true
        type: boolean
        default: true
```

UI choice lists constrain interactive runs, yet do not replace runtime validation. API calls, workflow callers, or other configs must still be verified against contracts and policies.

### 6.2. Re-validating in jobs authorized to act

Ingestion jobs may have low privileges, while publish or deploy jobs have higher privileges. Before performing sensitive actions, target jobs or services must re-verify:

- Value belongs to the permitted set.
- Data was not unexpectedly altered between jobs.
- Caller and source workflow are permitted.
- Artifact digest or commit is verified.
- Environment and resources are within scope.
- Required approvals and security gates passed.

An output from an upstream job does not automatically become trustworthy data. When passed via artifacts, environments, or output variables, verify source, digest, and schema before consumption.

### 6.3. Passing structured data

Avoid packing multiple values into comma- or semicolon-delimited strings if values can contain those delimiters. Use JSON or schema-backed formats for objects and arrays.

When passing outputs:

- Name outputs clearly.
- Bound sizes.
- Never pass secrets via normal outputs.
- Avoid putting untrusted data into environment variables of high-privilege jobs unless necessary.
- Validate schemas at the consumer.
- Use digest-verified artifacts for large payloads.
- Do not treat workflow outputs as provenance evidence without attestations.

### 6.4. Do not mix control parameters with secrets

Secrets are sensitive authentication material, not ordinary config parameters. Never ask users to paste tokens or passwords into free-form fields that could land in logs or artifacts.

Use secrets managers or platform credential mechanisms. Input parameters should only specify policy-permitted secret references, and services must verify callers are authorized to read those secrets. Never let users pick arbitrary secret names read via a broad service account.

## 7. Multi-layered validation

### 7.1. UI and trigger layer

This layer helps users enter valid inputs and reduces malformed submissions:

- Explicit field types.
- Choice lists for finite options.
- Length limits and format descriptions.
- Safe default values.
- Clear error messages.
- Never display or log secrets.

UI is strictly a convenience layer; never treat it as the sole security boundary.

### 7.2. API or event receiver layer

The ingestion layer must:

- Authenticate the source.
- Bound request bodies.
- Validate content type and encoding.
- Parse safely.
- Enforce strict schemas.
- Limit nesting depth, field counts, and array sizes.
- Reject undeclared fields where appropriate.
- Deduplicate events if operations may be resent.
- Record validation decisions and event IDs.

Never enqueue oversized or unvalidated payloads into high-privilege work queues.

### 7.3. Workflow orchestration layer

Workflows must verify values that determine:

- Which jobs are created.
- Matrix or fan-out element counts.
- Which runner is chosen.
- Which secrets or permissions are granted.
- Which artifacts are downloaded.
- Which environment is selected.

Bound fan-out before spawning jobs so syntactically valid payloads cannot cause excessive resource consumption. Untrusted data must never select privileged runners or expand permissions.

### 7.4. Script and action layer

Scripts/actions must validate data prior to passing it to shells, filesystems, parsers, or APIs:

- Parse strictly into expected types.
- Check lengths and allowlists.
- Quote or pass arguments via APIs.
- Normalize paths per platform.
- Bound timeouts, sizes, and call counts.
- Fail safely with clean errors.
- Never print secrets or full sensitive payloads.

Do not rely solely on workflow-level validation if scripts can be invoked by other callers.

### 7.5. Target service layer

Services authorized to write registries, sign artifacts, or deploy must independently verify:

- Caller identity.
- Action and target resource.
- Scope and environment.
- Digest and provenance.
- Approvals.
- Active policy.

This is the final enforcement point. Never let a broad service account execute arbitrary requests just because they arrive from an internal pipeline.

## 8. Safe error messages and logging

### 8.1. Errors must be clear without leaking data

Good validation errors identify the invalid field and expected constraints. Examples:

- `retry_count` must be an integer between 0 and 2.
- `environment` must be one of the published choices.
- `release_version` does not match a supported format.
- `targets` exceeds the maximum element count.
- `registry` is not on the approved endpoint list.

Never include full payloads, tokens, secrets, credential-bearing URLs, or sensitive file contents in errors. For investigation, record a request ID and error code correlatable with protected logs.

### 8.2. Logging validation decisions

Safe fields to log:

- Event ID or request ID.
- Authenticated principal.
- Rejected field name.
- Error category and policy limit.
- Schema version.
- Workflow run ID.
- Timestamp and outcome.

Never log secret values. For personal data or sensitive contents, consider logging fingerprints or minimal metadata per retention policy.

### 8.3. Distinguishing input errors from system errors

Do not collapse every error into "invalid input". Classify clearly:

- Schema invalid.
- Value out of range.
- Value not allowed.
- Unauthorized resource.
- Unsupported version.
- Dependency unavailable.
- Policy service error.
- Internal processing error.

Accurate classification helps users correct data when appropriate and alerts operators to system faults. Never retry validation or authorization errors like transient network failures.

## 9. Testing boundaries and edge cases

### 9.1. Per-field testing

For each parameter, test:

- Missing required field.
- `null` field.
- Empty string.
- Whitespace-only string.
- Wrong type.
- Minimum value.
- Maximum value.
- Below minimum or above maximum.
- Exact length threshold and exceeding threshold.
- Unicode and control characters.
- Delimiters and escape sequences.
- Undeclared properties.
- Duplicate values.
- Syntactically valid but nonexistent values.
- Existing values for which caller lacks permission.

Include both byte and character boundaries when limits apply at multiple layers.

### 9.2. Risk – control – evidence matrix

| Risk | Control | How to test | Passing evidence |
|---|---|---|---|
| Oversized strings causing overload | Max length and request size limits | Send strings above threshold | Rejected before expensive processing |
| Wrong data type | Strict schema | Send string instead of boolean or integer | Validator rejects without implicit coercion |
| Out-of-allowlist value | Enum and resource policy | Select unknown environment or registry | Rejected and policy decision logged |
| Excessive fan-out | Array cardinality and job limits | Submit list exceeding max count | No jobs spawned beyond limit |
| Shell injection | Env/argument passing and allowlists | Submit shell metacharacters in sandbox | No extra commands run; request rejected |
| Path traversal | Path resolution and root containment | Submit paths escaping directory | No reads or writes outside root |
| Unauthorized URL | Host/scheme allowlist and egress policy | Submit unlisted endpoint | Request blocked |
| Extra properties | Strict schema | Add undeclared field | Rejected or handled per explicit version |
| Tampered inter-job data | Schema and digest verification | Alter test artifact/output | Consuming job rejects bad data |
| Unauthorized caller | Authorization at target service | Use valid value with unauthorized principal | Action denied |

### 9.3. Fuzzing and property-based testing

Fuzzing generates diverse input mutations to uncover bugs in parsers, validators, and conversion logic. Property-based testing verifies invariants that must always hold, such as:

- Accepted values always reside within allowed domains.
- Out-of-bounds values never spawn jobs.
- Normalization never accidentally collapses two distinct resources into one.
- Parse followed by serialize never alters meaning.
- Inputs can never alter executables or flags outside allowlists.
- Validation never leaks secrets in logs.

Bound test duration and payload sizes. Run fuzzing strictly in test environments, never generating load against production runners or APIs.

### 9.4. End-to-end integration testing

Unit testing validators alone is insufficient. Trace a test request end-to-end:

1. Submit test event or parameters.
2. Authenticate source.
3. Validate schema and limits.
4. Verify workflow receives expected types.
5. Verify child jobs receive no out-of-contract data.
6. Check scripts or actions consume values safely.
7. Verify target service checks authorization and resource scope.
8. Inspect logs and audit trails.
9. Confirm invalid data creates zero artifacts or deployments.

Run in a sandbox with least-privilege tokens and dummy data. Cap job counts, requests, and runtime.

## 10. Implementation process for input controls

Apply the following steps:

| Step | Activity | Output |
|---|---|---|
| 1. Inventory | List input sources and consumers | Input inventory and data flow |
| 2. Classify | Assess trust levels and impact | Threat notes per field |
| 3. Design | Choose types, lengths, cardinality, and allowlists | Versioned schema |
| 4. Enforce | Place validators at receiver, workflow, and service | Validation logic and policies |
| 5. Integrate | Pass structured data, avoid injection | Hardened workflows and scripts |
| 6. Test | Boundary, negative, and integration tests | Verification evidence |
| 7. Observe | Log decisions, track errors and drift | Audit evidence and metrics |
| 8. Maintain | Review schemas, aliases, and consumers | Versioning and migration policy |

### 10.1. Schema versioning

When schemas change:

- Version contracts if consumers release independently.
- Distinguish backward-compatible from breaking changes.
- Never silently change types or value domains.
- Publish supported defaults and aliases.
- Test representative consumers.
- Set deprecation timelines for old fields.
- Record schema version in logs or run metadata.

Tightening limits can also break consumers. For example, lowering max length can cause previously valid release notes to fail. Changing allowlists can block a team's pipeline. Assess impact and notify consumers before enforcing.

### 10.2. Handling exceptions

If a consumer requires values outside standard bounds, do not loosen org-wide schemas without review. Exceptions need:

- Specific field and consumer.
- Justification.
- Alternate bound.
- Risks and compensating controls.
- Approver.
- Expiration date.
- Audit evidence.

Exceptions must never expand permissions or resource scope beyond necessity. Automate expiration checks so exceptions do not become permanent defaults.

## 11. Common mistakes

**Checking only parameter presence.** A present field can still have the wrong type, excessive length, or out-of-range value. Use schemas and concrete bounds.

**Using strings for everything.** Strings erase type information and invite ambiguous conversions. Use booleans, integers, enums, arrays, and objects where appropriate.

**Trusting UI choice lists.** API requests or other callers can send arbitrary values. Re-validate at receivers and target services.

**Relying solely on regex.** Pattern-matching strings may not exist or be authorized. Combine syntax, semantic, and authorization checks.

**Truncating oversized inputs.** Truncation can cause collisions or change meaning. Reject and require valid resubmission.

**Quoting shells without checking options.** Target tools may still parse strings starting with hyphens as flags. Use allowlists and safe argument APIs.

**Checking paths by looking for `../`.** Fails to catch varied encodings, separators, and symlinks. Resolve paths with platform libraries and verify root containment.

**Trusting upstream job outputs.** Outputs can be tainted by untrusted code or tampered artifacts. Verify schema, source, and digest at consumers.

**Using sensitive defaults.** Defaulting to production or write access turns missing inputs into dangerous actions. Require explicit selection and authorization.

**Logging entire payloads for debugging.** Payloads may carry secrets or sensitive data. Log request IDs, field names, and error types rather than secret values.

**Validating once at pipeline entry.** Data can mutate or be transformed across jobs. Validate at consumption boundaries and privileged services.

## 12. Self-check list

Before allowing a pipeline to use an input parameter, confirm:

- [ ] Data origin and principals able to control it are identified.
- [ ] Source authentication, schema validation, semantic validation, and authorization are separated.
- [ ] Every field has an explicit type, required/optional status, default, and purpose.
- [ ] Strings have appropriate character and/or byte length limits.
- [ ] Payloads have total size, nesting depth, and property count limits.
- [ ] Arrays have cardinality, element type, and duplicate rules.
- [ ] Numbers have ranges, overflow checks, and `NaN`/Infinity rejection where applicable.
- [ ] Finite choices use enums or allowlists.
- [ ] Syntactically valid values undergo authoritative source and policy checks.
- [ ] Undeclared fields are handled per explicit schema versioning.
- [ ] Data normalization is defined and applied consistently.
- [ ] Inputs are never concatenated directly into shells, YAML, JSON, or templates.
- [ ] Paths are resolved and verified inside allowed root directories.
- [ ] URLs and endpoints are restricted by scheme, host, and network policy.
- [ ] Secrets are retrieved via secrets managers with separate authorization.
- [ ] High-privilege jobs and target services re-verify caller, resource, and scope.
- [ ] Inter-job outputs are verified for schema and digest where needed.
- [ ] Boundary, negative, and integration tests exist.
- [ ] Logs capture validation decisions without leaking secrets.
- [ ] Schemas have versions, owners, and change or exception processes.

## Conclusion

Restricting types, lengths, and value ranges turns input data into a verifiable contract. Explicit types prevent ambiguous conversions; size and cardinality limits protect resources; enums and allowlists narrow choices; semantic and authorization checks ensure values fit the resource and caller. Data must pass safely across workflows, jobs, and services, and be re-verified wherever sensitive actions occur. When schemas, boundary tests, and audits are maintained by version, pipelines handle inputs predictably and reduce risks of injection, privilege escalation, or outages from invalid data.

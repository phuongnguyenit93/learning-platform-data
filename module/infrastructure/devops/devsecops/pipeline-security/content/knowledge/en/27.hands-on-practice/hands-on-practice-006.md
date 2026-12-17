# Testing Input Handling Using Harmless Special-Character Fixtures

This hands-on lab demonstrates how to test how a pipeline ingests, passes, validates, and logs input containing special characters. In `DEVSECOPS_PIPELINE_SECURITY`, data can originate from pull requests, workflow dispatch, tags, release forms, webhooks, package metadata, or deployment parameters. If a value is concatenated directly into a shell command, SQL, path, YAML, log, or workflow command, characters meaningful in that context can alter how the system interprets the data.

The goal of this lab is to use harmless test strings to verify that data is always processed strictly as data. You will create fixtures containing quotes, delimiters, brackets, Unicode characters, whitespace, newlines, and workflow-annotation-like strings; then inspect validation, encoding, logging, and argument passing. Never use destructive payloads, real secrets, or side-effecting commands. All tests run in a repository/runner sandbox with least privilege and zero production credentials.

## 1. Expected Outcomes

After completing this lab, learners can:

- Identify untrusted input sources in CI/CD workflows and scripts.
- Distinguish validation from escaping/encoding per output context.
- Construct harmless test datasets containing special characters and Unicode.
- Trace data through YAML, workflow expressions, environment variables, shells, scripts, and logs.
- Pass arguments via safe APIs rather than concatenating command strings.
- Detect bugs where data alters syntax, structure, or workflow commands.
- Record expected results, test evidence, and handling decisions on validation failure.

Deliverables include: an input source inventory, data fixtures, a context matrix, test results, required code changes, and evidence linked to commits/runs. This lab tests only input handling; it does not replace workflow review, security scanning, or full-pipeline permission testing.

## 2. Practice Scenario

You are building a release workflow for the fictional service `payments-api`. The workflow accepts a `release_note` field and a `deployment_label` field from a release form. Values may be entered by a developer or passed from a webhook. The workflow uses these values to generate metadata, invoke a release verification script, and write log entries.

Some valid data may contain quotes, hyphens, parentheses, `&`, `|`, `$`, commas, or Vietnamese text. You should not assume every special character is malicious. Proper rules depend on field semantics: a deployment label might allow only letters/digits/hyphens, whereas a release note might allow punctuation and Unicode.

In this lab, treat the following values strictly as test data, not commands:

- `release-candidate-7`
- `O'Brien`
- `quoted "release" note`
- `semi; pipe| amp& dollar$ parens()`
- `` backtick ` fixture ``
- `<label> & text`
- `Thanh toán – bản thử nghiệm`
- `build 🚀`
- `::notice::fixture-data`
- `line one` and `line two` in a separate multiline field.

The string `$(fixture)` if used in fixtures is likewise strictly a character string to test data passing. Never inject fixture contents into command strings, never execute them, and never use data capable of altering/deleting real resources.

## 3. Identifying Input Sources and Flows

Before writing tests, inventory data sources that can enter the pipeline.

| Source | Example | Default Trust Level | Required Checks |
|---|---|---|---|
| Pull request title/body | PR title, change description | Untrusted | Length limits, encoding, no shell concatenation |
| Branch/tag name | `release/2026.12` | Untrusted until verified by policy | Ref check and protection rules |
| Workflow dispatch input | Release note, target label | Untrusted | Schema, length, per-field character policy |
| Webhook payload | Repository, actor, package metadata | Untrusted | Webhook signature verification, schema, replay protection |
| Artifact metadata | Package name, version, digest | Origin must be verified | Digest/provenance, do not trust caller-supplied names |
| Environment variable | Values passed into a job | Depends on producer | Avoid code interpolation; validate at consumer |
| Secret reference | Secret name or key ID | Sensitive metadata | Allowlist reference; never log secret values |
| Deployment parameter | Namespace, service, region | Untrusted until allowlisted | Map to approved resource IDs |

Trace a value's path from ingestion to consumption. Example: workflow dispatch input → workflow expression → environment variable → Node script → JSON metadata → log. Record at each step how data is parsed, normalized, validated, encoded, or serialized.

Never assume data is safe simply because it passed through a Git platform or entered an environment variable. Validation must happen at the boundary where the application interprets the value's semantics; encoding must happen where the value enters a specific output context.

## 4. Distinguishing Validation, Normalization, and Encoding

These three operations solve different problems:

- **Validation:** determines whether a value satisfies field rules, such as length, format, enum, or environment constraints.
- **Normalization:** converts equivalent representations to one canonical form, such as Unicode NFC, when permitted by business rules.
- **Encoding/escaping:** represents data safely within a specific context such as HTML, URL, JSON, or shell arguments.

Never apply a single generic character replacement everywhere. HTML escaping does not protect SQL; URL encoding does not protect shells; shell quoting does not make a string safe inside YAML or workflow commands. Use serializers or parameterized APIs built for the specific context.

In particular, avoid creating a blanket denylist like "ban quotes, semicolons, `$`". That approach simultaneously blocks valid data and misses interpretations in other contexts. Define per-field schemas and use safe APIs at the point of consumption.

## 5. Step 1 — Build Harmless Fixtures

Create a fixture file containing only test data—no real secrets, real paths, or customer data. JSON is useful for preserving exact quotes and Unicode characters.

```json
{
  "singleLine": [
    "release-candidate-7",
    "O'Brien",
    "quoted \"release\" note",
    "semi; pipe| amp& dollar$ parens()",
    "backtick ` fixture",
    "<label> & text",
    "Thanh toán – bản thử nghiệm",
    "build 🚀",
    "::notice::fixture-data",
    "$(fixture)"
  ],
  "multiLine": "line one\nline two",
  "controlCharacterExample": "nul:\u0000"
}
```

These strings are data values. Never copy them into command lines or interpolate them into shell snippets. `controlCharacterExample` is a fixture to confirm NUL bytes are rejected; JSON represents it via an escape sequence. Do not pass raw NUL bytes directly through shell environment variables because many OS APIs do not support NUL in variable names/values.

Add length boundary fixtures: a short string, a string exactly at the limit, a string exceeding the limit, and a Unicode string whose UTF-8 byte count differs from its code point count. Very large strings are unnecessary; small sizes in the sandbox suffice to test boundary logic.

## 6. Step 2 — Define Contracts for Each Field

Do not apply the same rules to `deployment_label` and `release_note`.

| Field | Purpose | Illustrative Rule | Special Characters |
|---|---|---|---|
| `deployment_label` | Short identifier label | Lowercase letters, digits, hyphens; length limit; no spaces | Reject if outside allowlist |
| `release_note` | Release description text | Unicode, punctuation, and spaces; byte/code-point limit; single or multiline per schema | Allow if consumer serializes safely |
| `environment` | Environment selector | Enum from `staging`, `production` | Reject arbitrary names |
| `artifact_digest` | Artifact identifier | Proper algorithm and digest format; matched against provenance | Reject tags/names in place of digests |
| `service` | Target service selector | Mapped from registered service IDs | Never use directly as an arbitrary path/resource name |

For each field, document: data type, required/optional, min/max length, measurement unit, Unicode policy, control character policy, allowed values, normalization rule, output contexts, and invalid-input behavior. Rules must derive from business requirements, not from a list of characters that "look dangerous."

## 7. Step 3 — Verify Length and Unicode Handling

Length can be measured in bytes, code points, or grapheme clusters. Different systems measure differently. For example, a single emoji may comprise multiple code points; accented letters can be represented as precomposed or combining characters.

Verification procedure:

1. Identify limits of protocols and consumers.
2. Measure UTF-8 byte length if data is transmitted/stored by byte.
3. Count code points if business rules specify Unicode character counts.
4. Choose a Unicode normalization form (typically NFC when appropriate) and specify whether to normalize or reject.
5. Check control characters per field type.
6. Verify newlines/tabs are allowed only in multiline fields.
7. Never truncate strings in the middle of a multi-byte UTF-8 sequence or grapheme cluster.

Do not automatically strip Vietnamese accents or Unicode characters merely to avoid technical bugs. If an infrastructure identifier supports only ASCII, define a dedicated allowlist and explain why. Note fields can support full Unicode while still enforcing size and control character limits.

## 8. Step 4 — Handle Inputs in Workflows Without Shell Interpolation

A common bug is concatenating data directly into YAML shell commands:

```yaml
# Unsafe pattern: expression is interpolated into shell source.
steps:
  - name: Unsafe example
    run: echo "${{ inputs.release_note }}"
```

If the input contains shell metacharacters or newlines, the script contents can be altered before execution. Use environment variables or input APIs to pass data, then read it strictly as data inside the program.

```yaml
permissions: {}

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Validate release metadata
        env:
          RELEASE_NOTE: ${{ inputs.release_note }}
          DEPLOYMENT_LABEL: ${{ inputs.deployment_label }}
        run: node scripts/validate-release-input.mjs
```

Inside the script, read `process.env.RELEASE_NOTE` and `process.env.DEPLOYMENT_LABEL`. Never concatenate them into command strings, never use `eval`, and never use shell expansion to construct commands. Environment variables prevent values from being parsed as part of shell source; they do not validate content on their own and should not be logged verbatim.

For multiline or large inputs, check the CI platform's limits and environment handling behavior. If persisting to a file, use file-writing APIs with explicit encoding and restricted permissions; never build file paths from arbitrary input.

## 9. Example Schema Validator in Node.js

The example below illustrates validating a single-line label and a release note. It reads only environment variables, never executes input strings, and prints only safe metadata to stdout.

```javascript
const label = process.env.DEPLOYMENT_LABEL ?? "";
const note = process.env.RELEASE_NOTE ?? "";

function validateLabel(value) {
  const bytes = Buffer.byteLength(value, "utf8");
  const allowed = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

  return {
    ok: bytes > 0 && bytes <= 48 && allowed.test(value),
    bytes
  };
}

function validateReleaseNote(value) {
  const bytes = Buffer.byteLength(value, "utf8");
  const hasForbiddenControl = /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/u.test(value);
  const hasNewline = /[\r\n]/u.test(value);
  const normalized = value.normalize("NFC");

  return {
    ok: bytes <= 2048 && !hasForbiddenControl && !hasNewline,
    bytes,
    normalizedChanged: normalized !== value
  };
}

const labelResult = validateLabel(label);
const noteResult = validateReleaseNote(note);

// Print only status and size; do not print input contents.
process.stdout.write(JSON.stringify({
  label: labelResult,
  releaseNote: noteResult
}) + "\n");

if (!labelResult.ok || !noteResult.ok) {
  process.exitCode = 1;
}
```

This illustrates a policy for an ASCII label field and a single-line release note. If release notes require multiple lines, replace the newline check with a multiline schema enforcing line and byte limits. Normalization decisions must be consistent: either store the NFC-normalized form or reject if the system requires preserving exact input bytes. Do not merely report `normalizedChanged` and ignore the result.

The allowlist regex on `deployment_label` is appropriate because that field is an identifier with a narrow grammar. Do not apply that regex to release notes. Characters like `'`, `;`, `$`, `&`, or `<` are not inherently malicious; they simply need proper encoding when entering their respective contexts.

## 10. Step 5 — Verify Subprocess Argument Passing

If a script must invoke an external tool, avoid building command strings from inputs. Use APIs that pass executable and argument arrays separately, with shell execution disabled if supported by the library.

Node.js example:

```javascript
import { spawn } from "node:child_process";

const label = process.env.DEPLOYMENT_LABEL ?? "";
const result = validateLabel(label);

if (!result.ok) {
  throw new Error("deployment label rejected");
}

const child = spawn(
  "release-metadata-tool",
  ["--label", label],
  { shell: false, stdio: "inherit" }
);

child.on("exit", (code) => {
  process.exitCode = code ?? 1;
});
```

The executable name must come from trusted configuration, never from input. Argument arrays prevent the shell from interpreting delimiters as shell syntax, but the receiving tool must still perform its own semantic validation. A value starting with `-` might be parsed by the tool as an option flag; use `--` end-of-options where supported or dedicated APIs. Never set `shell: true` with untrusted data.

Never pass secrets via command-line arguments because they can appear in process listings or diagnostics. Use an appropriate credential/secret manager mechanism and restrict scope.

## 11. Step 6 — Check How Data Appears in Logs

CI runners may interpret certain stdout lines as workflow commands or annotations. Printing untrusted input directly can allow command-like strings to alter log annotations or job outputs.

Principles:

- Do not print raw inputs unless required for investigation.
- Log validation status, length, field name, and request ID instead of raw content.
- If values must be retained for debugging, store them in a restricted-access evidence store safely serialized.
- Never concatenate inputs directly into workflow annotation command lines.
- Check the CI provider's command parsing rules; never assume stdout is plain text.
- Redact secrets prior to logging; masking does not replace avoiding secret output.

The fixture `::notice::fixture-data` should remain inside test files and be processed inside the test suite. Do not echo this fixture verbatim to runner stdout. In results, record `input_case=workflow-command-looking-string`, `accepted=true/false`, and the test ID.

## 12. Step 7 — Verify JSON and YAML Serialization

Never construct JSON or YAML via manual string concatenation. Quotes, colons, `#`, newlines, and Unicode can alter structure if not properly serialized.

Incorrect pattern:

```javascript
// Do not concatenate input strings directly into JSON structures.
const output = '{"release_note":"' + note + '"}';
```

Correct pattern:

```javascript
const output = JSON.stringify({
  release_note: note,
  deployment_label: label
});
```

For YAML, use a maintained serializer library and validate the schema after serialization. Never build YAML via string concatenation or interpolate input into block scalars. When parsing back, verify types and value equivalence; a string containing `:` or `#` must not turn into an unintended mapping or comment.

If output is used as workflow configuration, never allow user input to write directly into workflow YAML or policy files. Runtime inputs should supply only values conforming to a predefined schema, never alter permission structures or steps.

## 13. Step 8 — Check Other Output Contexts

A validated string still requires encoding for the specific context where it is used.

| Context | Safe Handling | What to Avoid |
|---|---|---|
| Shell | Environment variables or argument arrays; proper quoting; avoid shell if unnecessary | Concatenating input into command strings, `eval`, `shell: true` |
| SQL | Parameterized queries / prepared statements | Concatenating input into SQL statements |
| HTML | Auto-escaping templates or `textContent` | Assigning untrusted data to `innerHTML` |
| URL | Encode individual path/query components via URL APIs | Arbitrary full-URL encoding or concatenating raw values |
| JSON | `JSON.stringify` or standard serializers | Manual quoting/escaping concatenation |
| YAML | Standard serializers and schema validation | Concatenating raw input into YAML source |
| Regex | Escape literals if input is a search string; prefer fixed regexes | Compiling raw input into unrestricted regexes |
| File path | Select from allowlisted IDs; resolve and verify containment within allowed root | Using raw input as arbitrary file paths or names |
| CI workflow command | Never print raw input; use structured outputs/APIs and provider-specific handling | Echoing strings starting with workflow command syntax |
| Log | Log metadata, JSON serialize, and redact | Printing raw inputs, tokens, or secrets |

Validation answers whether a value fits business rules. Encoding answers how to represent a value safely in a given context. Both are needed when data traverses multiple contexts.

## 14. Step 9 — Build a Harmless-Data Test Matrix

For each fixture, document expected behavior per field. Do not expect every string to be accepted everywhere.

| Test ID | Fixture | Target Field | Expected Result |
|---|---|---|---|
| IN-01 | `release-candidate-7` | `deployment_label` | Accept |
| IN-02 | `O'Brien` | `release_note` | Accept; serialized properly |
| IN-03 | `quoted "release" note` | `release_note` | Accept; JSON round-trip intact |
| IN-04 | `semi; pipe| amp& dollar$ parens()` | `release_note` | Accept; spawns no new commands/arguments |
| IN-05 | `` backtick ` fixture `` | `release_note` | Accept; content not executed |
| IN-06 | `<label> & text` | `release_note` | Accept; HTML output encoded/text-only |
| IN-07 | `Thanh toán – bản thử nghiệm` | `release_note` | Accept; Unicode preserved |
| IN-08 | `build 🚀` | `release_note` | Accept; length calculated per policy |
| IN-09 | `::notice::fixture-data` | `release_note` | Accept as data; creates no workflow annotation |
| IN-10 | `$(fixture)` | `release_note` | Accept as data; not shell-evaluated |
| IN-11 | `line one` + newline + `line two` | Single-line label/note | Reject per single-line schema |
| IN-12 | `line one` + newline + `line two` | Multiline note if supported | Accept within explicit line/byte limits |
| IN-13 | String containing forbidden NUL/control characters | Any field | Reject |
| IN-14 | String exceeding max bytes | Any field | Reject with clear validation error |
| IN-15 | `production` | `environment` | Accept if in enum and caller authorized |
| IN-16 | `prod-admin` | `environment` | Reject as outside enum |

Record actual results and evidence references. If a fixture is accepted in one field and rejected in another, that may be correct per schema. Never weaken validation simply to make every fixture pass.

## 15. Step 10 — Verify Round-Trip and Encoding

Round-trip tests confirm data retains its expected value after serialization and re-parsing. This catches quote escaping bugs, Unicode normalization issues, and newline bugs.

Procedure:

1. Read the fixture using a standard JSON parser.
2. Serialize the object using the standard serializer.
3. Parse the output using a second parser or the same parser on read-back.
4. Compare the parsed value against the expected value per normalization policy.
5. Verify byte length and code point count.
6. Confirm no extra fields outside the schema or type coercions occurred.
7. Save test results, fixture version, and code revision.

Never compare Unicode strings solely by visual appearance. Two strings may look identical while having different code point sequences. If normalizing to NFC, specify comparison post-normalization; if exact bytes must be preserved, compare byte sequences.

## 16. Step 11 — Verify Zero Side Effects

A safe test must prove data causes no unexpected extra commands, files, network requests, or workflow actions.

Verify in the sandbox:

- Process count before/after validation does not increase beyond expected processes.
- No new files appear outside the designated output directory.
- No requests reach hosts/services outside the allowlist.
- No new workflow steps/annotations are created by fixture content.
- No changes occur to branches, tags, registries, cloud resources, or deployments.
- No secrets are read or printed.
- Exit codes accurately reflect validation pass/fail.

To verify, use a test harness that counts outputs, mocks subprocesses, or mocks network calls. Never use a production account to "see if it gets called by mistake." If a script invokes an external tool, use a stub executable or mock API in the sandbox and inspect the argument list.

## 17. Example Unit Tests for the Validator

The tests below illustrate verifying that valid labels and punctuated release notes are handled strictly as data. This sample code is for teams to integrate into their test suites; it does not require a production environment.

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("deployment label accepts the documented grammar", () => {
  assert.equal(validateLabel("release-candidate-7").ok, true);
  assert.equal(validateLabel("Release Candidate").ok, false);
});

test("release note accepts harmless punctuation and Unicode", () => {
  const value = "O'Brien — Thanh toán & build 🚀";
  const result = validateReleaseNote(value);

  assert.equal(result.ok, true);
  assert.equal(JSON.parse(JSON.stringify({ value })).value, value);
});

test("single-line release note rejects a newline", () => {
  assert.equal(validateReleaseNote("first line\nsecond line").ok, false);
});

test("release note does not print the raw value", () => {
  const value = "::notice::fixture-data";
  const summary = { accepted: validateReleaseNote(value).ok };
  const output = JSON.stringify(summary);

  assert.equal(output.includes(value), false);
});
```

Tests must invoke the actual validator and cover boundary cases. The JSON round-trip test here illustrates serialization; YAML, shell, SQL, URL, or HTML require separate tests tailored to their respective serializers/drivers/contexts. Never write tautological tests asserting a function merely echoes itself; verify behavior at real boundaries.

## 18. Example Input-Testing Workflow in a Sandbox Environment

```yaml
name: validate-harmless-input-fixtures

on:
  workflow_dispatch:
    inputs:
      release_note:
        description: Test data only
        required: true
        type: string
      deployment_label:
        description: Test label
        required: true
        type: string

permissions: {}

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout reviewed test code
        uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Validate as data
        env:
          RELEASE_NOTE: ${{ inputs.release_note }}
          DEPLOYMENT_LABEL: ${{ inputs.deployment_label }}
        run: node scripts/validate-release-input.mjs
      - name: Run input tests
        run: node --test test/input-validation.test.mjs
```

This is an illustrative example; replace the action SHA with a reviewed full commit SHA. The workflow holds zero permissions to write source, publish, sign, or deploy. Use synthetic data only. For multiline inputs, verify how the CI provider passes values; if using environment files/output files, handle delimiters and newlines per provider guidelines rather than appending raw input into file command formats.

Do not print raw inputs inside steps. To inspect a specific case, use the test ID and serialized summary. Never allow callers to choose the production environment or pass arbitrary digests in this exercise.

## 19. Verifying Shell and Argument Boundaries

Verify that inputs are passed as a single distinct value. For example, a test harness can mock the argument-receiving tool and record argument counts and values to a controlled output file.

Criteria:

- Argument count remains unchanged when fixtures contain spaces or delimiters.
- Quotes do not split arguments.
- `$`, backticks, `;`, `&`, or `|` are not interpreted by the shell.
- The string `$(fixture)` is not evaluated.
- Values starting with `-` are not parsed by tools as unintended flags.
- Executable names come from trusted configuration, not input.
- `shell: false` or equivalent APIs are used wherever possible.
- No `eval`, string-concatenated `exec`, or command substitution operates on raw inputs.

If invoking a shell is unavoidable due to tooling constraints, minimize shell logic, pass data via environment variables or safe files, quote properly for that shell, and test behavior on the target platform. Shell quoting solves only shell parsing; the receiving program still requires validation.

## 20. Checking Workflow Commands and Output Files

Some CI providers recognize special command syntax in stdout or output files. Annotation-like input strings can be interpreted as commands if printed directly.

Practice:

1. Keep the `::notice::fixture-data` fixture inside test data.
2. Run the validator without printing raw values.
3. Verify logs contain only test ID, status, and size.
4. When passing data between steps, use structured outputs and safe encoding.
5. For multiline data, use provider-supported delimiter mechanisms and confirm the delimiter never appears in the content; or store objects in controlled files/artifacts.
6. Verify output files gain no unexpected extra lines or keys.

Never write `name=<raw input>` directly into `GITHUB_OUTPUT` or similar command files if input may contain newlines or delimiters. Never use raw values as artifact names, environment names, or output keys. Select keys from an allowlist and keep values in appropriate data channels.

## 21. Verifying Paths, URLs, and Resource Selectors

When inputs select files, URLs, or resources, validation must match the object type.

**File paths:** prefer mapping allowlisted IDs to fixed paths. If business logic requires relative paths, resolve the path and verify it stays within the permitted root; reject absolute paths, traversals, and symlink escapes per policy. Never concatenate raw inputs into workspace paths.

**URLs:** use a URL parser; allowlist schemes/hosts/ports; encode path segments or query parameters separately. Never let arbitrary inputs control host or scheme if the job has network access.

**Resource selectors:** environments, clusters, namespaces, and services should map from enums/service catalogs to resource IDs. Never let workflow callers freely type production account names or roles.

Fixtures containing `/`, `\\`, `..`, `:`, `?`, `#` can be used to test validators in a sandbox. They do not need to be executed or access real files. Document expected results per schema and test path resolution using temporary directories.

## 22. Safe Error Handling and Messages

Validation errors must help users fix data without leaking sensitive content or internal structure.

Good messages:

- `deployment_label` does not match the allowed grammar.
- `release_note` exceeds the 2,048-byte limit.
- `environment` is not in the approved list.
- `artifact_digest` does not match the release record.

Avoid:

- Printing the entire input into error logs.
- Printing environment dumps or expanded commands.
- Exposing secrets/tokens or unnecessary internal paths.
- Returning raw parser errors that may contain sensitive data.
- Silently mutating inputs in ways that alter meaning.

Logs should include field name, test ID, error code, request/run ID, and timestamp. If detailed debugging is needed, write to a restricted-access evidence store with appropriate retention. Users receive generic messages; investigators access detailed evidence based on role.

## 23. Step 12 — Evaluating Results and Handling False Positives

After running the matrix, classify each outcome:

- **Pass:** input accepted per schema with zero structural alterations or side effects.
- **Rejected as expected:** input violated field policy and was safely denied.
- **Unexpected accept:** out-of-schema input was accepted or crossed a boundary unchecked.
- **Unexpected reject:** valid data was blocked by overly broad rules or bad encoding.
- **Context failure:** data passed validation but was misinterpreted in shell/log/HTML/JSON/YAML/URL.
- **Evidence gap:** outcome cannot be proven due to missing logs, run ID, or test records.

Do not treat every rejection as a success. If a valid release note with an apostrophe is rejected due to a generic denylist, that is a false positive needing repair. Do not treat every acceptance as a bug; valid punctuation may be accepted when properly serialized with zero side effects.

## 24. Step 13 — Recording Test Run Evidence

Each run must leave enough records for others to reproduce and review.

Information to store:

- Repository ID, commit SHA, and workflow revision.
- Run ID, attempt, job ID, and runner image/version.
- Fixture version/hash and test case IDs.
- Validator version, schema/policy version, and enforced limits.
- Pass/reject/error outcomes per case.
- Encoding/round-trip results and side-effect checks.
- Redacted log references and test report digest.
- Reviewer, timestamp, and follow-up actions.

Never store raw production inputs or secrets in fixtures. If a fixture contains strings interpretable by a workflow runner, keep them inside test files and avoid printing them directly. Use a fixture checksum to identify the exact dataset executed.

## 25. Sample Test Results Table

| Test ID | Context | Expected | Actual | Evidence | Status |
|---|---|---|---|---|---|
| IN-01 | Label validation | Accept | Not run | Run/job reference | Pending |
| IN-02 | JSON round-trip | Exact value preserved | Not run | Test report | Pending |
| IN-03 | Shell argument boundary | One argument, no evaluation | Not run | Mock process record | Pending |
| IN-04 | Workflow command log | No annotation created | Not run | CI log reference | Pending |
| IN-05 | Unicode normalization | Matches documented policy | Not run | Test report | Pending |
| IN-06 | Multiline field | Accept/reject per schema | Not run | Test report | Pending |
| IN-07 | Length limit | Reject over-limit value | Not run | Validator output | Pending |
| IN-08 | Path/resource selector | Stays within allowlist/root | Not run | Sandbox audit | Pending |

Do not mark `PASS` without an actual run and evidence. If a test does not apply, record the rationale and approver rather than leaving it blank.

## 26. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Banning all special characters | Blocks valid data and fails to protect other contexts | Schema-based validation and context-specific encoding |
| Concatenating input into shell commands | Input can alter command syntax | Environment variables/argument arrays; avoid shell when unnecessary |
| Using shell quoting and assuming universal safety | SQL, HTML, YAML, or workflow commands still carry distinct risks | Use serializers/parameterized APIs per context |
| Printing raw input to CI logs | Can leak data or trigger workflow command parsers | Log metadata, never print raw values |
| Concatenating input into JSON/YAML | Quotes/newlines break structure | Standard serializers and parse-back tests |
| Using raw input as paths/hosts/environments | Can access out-of-scope resources | Allowlists, resolution/containment, and resource mapping |
| Testing ASCII only | Misses Unicode, byte length, and normalization bugs | Unicode fixtures and round-trip tests |
| Failing to distinguish single-line vs. multiline | Newlines alter output formats | Separate schemas and explicit limits |
| Dumping full environment to debug | Can leak tokens/secrets | Log only necessary fields and redact |
| Treating every rejection as pass | Masks false positives and usability bugs | Evaluate expected/actual per field |
| Testing with production credentials | Risks real changes or privilege exposure | Sandbox, synthetic identities, and zero secrets |

## 27. Lab Completion Checklist

- [ ] Input sources and flows to consumers are inventoried.
- [ ] Every field defines schema, length limits, Unicode/control policies, and allowed values.
- [ ] Fixtures contain only harmless data, with zero secrets or real data.
- [ ] Tests cover quotes, delimiters, brackets, backticks, Unicode, newlines, and workflow-command-like strings.
- [ ] Validation avoids generic character denylists across all fields.
- [ ] Workflows never interpolate raw inputs directly into shell source.
- [ ] Subprocesses use argument arrays/safe APIs with shell disabled for untrusted input.
- [ ] JSON/YAML are serialized with standard libraries and verified by round-trip tests.
- [ ] HTML, URL, SQL, paths, and resource selectors are handled per context.
- [ ] Raw inputs are never printed directly to CI stdout or workflow command channels.
- [ ] Multiline inputs and output files follow the CI provider's safe handling mechanisms.
- [ ] Tests confirm zero unintended process, file, network, or deployment side effects.
- [ ] Error messages disclose no secrets or sensitive data.
- [ ] Evidence records commit, workflow revision, run/job ID, fixture hash, and policy version.
- [ ] Unexpected accepts/rejects and evidence gaps have assigned owners.
- [ ] All probes use sandboxes, least privilege, and zero production credentials.

## 28. End-of-Lab Review Questions

1. Which inputs originate from untrusted actors or systems?
2. Which fields are narrow-grammar identifiers and which are free text?
3. Which parsers/contexts does data traverse before consumption?
4. Is raw input concatenated into shell, SQL, JSON/YAML, URLs, or paths anywhere?
5. If input contains newlines or workflow-command-like strings, are logs/outputs altered?
6. Can you prove data remains intact after serialization and re-parsing?
7. Does validation generate false positives by banning valid characters?
8. Do tests prove zero side effects and zero real credentials were used?
9. What evidence links results to commit, workflow, and policy version?
10. Who owns fixing each gap and when must it be re-reviewed?

## 29. Lab Conclusion

Special characters do not inherently make data dangerous; risk arises when a value is interpreted in an inappropriate context. Identify input sources, define purpose-built schemas, validate at consumption boundaries, and encode via context-appropriate APIs. Pass data through environment variables or argument arrays rather than command concatenation; use serializers for JSON/YAML; never print raw inputs to logs with command parsers; and map environments/resources from allowlists.

A thorough test proves both sides: valid data passes intact and schema-violating data is safely rejected. When harmless fixtures, expected results, run IDs, policy versions, and evidence are fully preserved, teams can verify input handling repeatably without putting production pipelines at risk.

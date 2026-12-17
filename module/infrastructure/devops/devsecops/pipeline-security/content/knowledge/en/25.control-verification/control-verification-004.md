# Verifying Metadata Is Processed as Data, Not as Commands

In the **DEVSECOPS_PIPELINE_SECURITY** module, CI/CD pipelines continuously pass data between source control, workflows, runners, scanners, artifact registries, approval services, and deployment systems. This data can include branch names, pull request titles, commit messages, package versions, image references, file paths, test results, scan reports, JSON/YAML metadata, or outputs produced by prior jobs. Several of these values are controllable by users, dependencies, or untrusted source code.

Risk arises when data is concatenated directly into commands, scripts, expressions, queries, configuration files, or control APIs. When that happens, a value intended merely to be displayed or analyzed can be interpreted as executable instructions. For example, a pull request title is interpolated into a shell script, artifact metadata is used unchecked as a file path, scanner output is fed into a deploy command, or a branch name is interpolated into a workflow expression. These belong to the class of injection and data-to-control confusion flaws.

The core principle is maintaining a clear boundary between the **data plane** and the **control plane**. Data must be parsed against schemas, validated in context, and passed through structured APIs. Never turn data strings into executable code, shell fragments, expressions, or control authority simply because they originated from a succeeding job. A valid JSON value can still be dangerous if used in the wrong context.

## Learning Objectives

After completing this lesson, learners can:

- Identify untrusted data flows moving across workflows, job outputs, artifacts, and deployments.
- Distinguish data from commands, expressions, paths, URLs, queries, and policy controls.
- Detect command injection, expression injection, output injection, and parser confusion.
- Pass data safely via environment variables, files, or structured APIs.
- Validate data types, formats, lengths, encodings, and allowlists in context.
- Process JSON/YAML, logs, archives, file paths, and URLs without executing contents.
- Design handoff contracts and verify provenance for cross-job metadata.
- Write negative tests proving malicious input cannot alter pipeline behavior.

## 1. Data Plane and Control Plane in CI/CD

The data plane holds processed data: source text, package metadata, reports, artifacts, filenames, commit messages, test outputs, and parsed configurations. The control plane decides actions: which commands run, which jobs trigger, which artifacts publish, which roles issue, which targets deploy, and which policies apply.

A common mistake is letting data autonomously dictate actions without authoritative verification. Examples:

- A pull request title becomes part of a shell command.
- A branch name selects a cloud account.
- A JSON field sets a role or deployment target.
- A scanner report contains a command executed by a downstream job.
- An artifact name dictates a write path inside a privileged workspace.
- Log text is parsed to decide gate pass/fail without verifying origin.
- YAML from a repository is loaded as control configuration for a privileged runner.

The control plane must derive decisions from verified policies and identities. Producer data may propose a value, but must never grant permissions or alter trust boundaries on its own.

### Data Can Be Untrusted Even From Internal Repositories

Commits, branches, tags, PR titles, filenames, and package versions may be contributor-controlled. Dependency install scripts and build tools can also emit arbitrary outputs. Even artifacts from trusted builds may contain source-influenced content. Trust must be established by origin, workflow, identity, provenance, and intended purpose—not merely storage location.

## 2. Input Sources to Treat as Untrusted

Catalog inputs by origin and where they are consumed.

| Source | Examples | At-risk contexts |
|---|---|---|
| SCM event | PR title/body, branch, tag, commit message, author field | Shells, workflow expressions, notifications, release names. |
| Source repository | File path, manifest, script, generated config | Build commands, deploy templates, parsers, plugins. |
| Dependency/package | Package name/version, lifecycle script, archive path | Install commands, cache keys, build tools. |
| Build output | Version string, artifact name, generated manifest | Registry paths, publish tags, deployment targets. |
| Test/scanner output | Finding title, filename, rule message, report field | Gate logic, shells, HTML renderers, ticket automation. |
| Artifact metadata | JSON/YAML, SBOM, provenance, labels, annotations | Path resolution, policy evaluation, release orchestration. |
| External webhook | Status, repository name, run ID, URL, event body | Workflow dispatch, approvals, downstream triggers. |
| User input | Manual workflow parameters, release notes, environment choice | Job conditions, account selection, command arguments. |
| Runtime output | Environment variables, stdout, generated files, exit messages | Shell expansion, command files, template rendering. |

A value trusted in one context may not be trusted in another. A verified commit SHA can serve as an identifier; it still should not be interpolated indiscriminately into a shell command. Syntactically valid JSON may contain a dangerous path. A syntactically valid URL may point to a disallowed host.

## 3. Command Injection in Shell Steps

Command injection occurs when input is concatenated into a command string and the shell interprets special characters as syntax. Dangerous characters depend on the shell, but often include quotes, command separators, pipes, redirects, command substitution, newlines, and expansions.

Unsafe example:

~~~yaml
steps:
  - name: Show pull request title
    run: echo "PR title: EVENT_TITLE_VALUE"
~~~

In real workflows, if `EVENT_TITLE_VALUE` is substituted directly into the script source before shell parsing, contributor-controlled values can alter the command. Wrapping the string in double quotes in YAML does not guarantee safety, because interpolation can happen before the shell parses the command.

A safer pattern passes data through an environment variable and uses it as a quoted argument:

~~~yaml
steps:
  - name: Show pull request title
    env:
      PR_TITLE: EVENT_TITLE_VALUE
    run: |
      printf '%s\n' "$PR_TITLE"
~~~

This reduces shell syntax injection risk because the value is not injected into script source before parsing. However, size limits, encoding, log exposure, and forwarding to other tools must still be evaluated. Never feed that variable into `eval` or a dynamic shell string.

### Shell Quoting Does Not Replace Validation

Bash, PowerShell, and Windows command interpreters have different quoting rules. Quoting safe in Bash is not automatically safe in PowerShell or `cmd.exe`. Prefer APIs accepting argument arrays or process invocations separating executable from arguments. When a shell is unavoidable, check the specific shell's semantics, quote properly, and enforce allowlist validation.

Never use:

- `eval` on strings originating from PRs, artifacts, or tool outputs.
- `sh -c` or `powershell -Command` with input-concatenated strings.
- Command substitution from unverified metadata.
- A single variable containing both executable and arguments.
- Filenames or branch names as command options without option-parsing safeguards.

## 4. Expression Injection in Workflow Engines

Workflow engines typically provide expression syntax to read event payloads, job outputs, contexts, and secrets. If untrusted data is injected directly into script blocks or dynamic expressions, it can alter workflow logic.

Locations to review:

- Interpolating event fields directly inside `run` script blocks.
- Using prior job outputs in `if`/conditions or matrices without validation.
- Using manual inputs as workflow paths, reusable workflows, or action references.
- Using branch/tag strings to select environments or permissions.
- Generating dynamic matrices from unbounded JSON arrays or values.

Rules:

- Never concatenate event text into script source.
- Read data via platform-provided contexts/variables, then validate before use.
- Allow only environment/target values present in an allowlist.
- Never allow inputs to choose arbitrary workflows/actions.
- Dynamic matrices must enforce schemas, size bounds, and allowlists.
- Never allow PR data to alter permission blocks or deployment protections.

Workflow expressions often evaluate before the shell starts. Consequently, quoting shell variables alone does not prevent every form of expression injection. Inspect both template/expression evaluation and shell execution stages.

## 5. Passing Data Safely via Environment Variables

Environment variables are often a straightforward way to pass a value into a process. Distinguish passing data from concatenating strings into code.

Practices:

- Put one value in its own variable.
- Quote variables when used in shells.
- Do not enable shell tracing around sensitive data.
- Do not dump the entire environment.
- Validate type, length, and character set before use.
- Never feed values into `eval`, command strings, or dynamic code.
- Do not let unnecessary child processes inherit secret environments.
- Clear variables or terminate the process once the step completes.

Environment variables are not an absolute secret vault. Values can leak via process inspection, crash dumps, debug logs, or child processes. For credentials, prefer workload identities, secret brokers, or file descriptors when appropriate.

## 6. Output Files and Command Channel Injection

CI runners may use special files to receive step outputs or environment updates. If a step writes untrusted strings into a line-oriented control file, newlines or delimiter collisions can inject unintended fields.

For example, a PR title written via naive string formatting:

~~~bash
printf 'title=%s\n' "$PR_TITLE" >> "$GITHUB_OUTPUT"
~~~

If `PR_TITLE` contains a newline, content following the newline can be parsed as a new output field. Therefore, avoid simple line formats for arbitrary multiline text.

Options:

- For short identifiers, validate allowlisted characters only and reject newlines.
- For multiline content, use a sufficiently strong random delimiter and verify the delimiter does not appear in the data.
- Preferably, write content to a separate fixed-name file with restricted permissions and pass a verified reference.
- For structured data, serialize JSON via standard libraries and parse against a defined schema.
- Do not write PR-controlled data to command files unless necessary.

Never grant a step permission to write privileged workflow control files simply because it can write files inside the workspace. Restrict which steps may emit control outputs and which consumers are trusted.

## 7. Context-Specific Validation Over Generic Filters

Validation must match how the value will be used. A generic character filter can block legitimate data while letting dangerous payloads slip through in another context.

| Context | Appropriate validation |
|---|---|
| Commit SHA | Length/format matching hash algorithm and verified against repository/control plane. |
| Container digest | Supported algorithm, digest format, and verified against registry. |
| Branch/ref | SCM ref rules, length limits, and never used directly in commands. |
| Environment | Allowlist enum such as `dev`, `staging`, `production`; mapped via server-side policy. |
| Namespace/service | Project and target allowlist; never derive accounts from arbitrary strings. |
| Version | Dedicated version parser; never treat version strings as shell fragments. |
| File path | Canonicalize, verify confinement within allowed root, check symlinks. |
| URL | Scheme/host/port allowlist, DNS/IP policy, redirect validation, and TLS. |
| JSON/YAML | Schema, types, depth/size limits, and duplicate key policy. |
| Scanner finding | Report schema, source/digest binding, and `complete` status. |
| Log message | Escape on display, restrict control characters, and never parse into commands. |

Syntax validation does not prove origin. A properly formatted digest can still belong to an unauthorized artifact. Follow syntactic validation with semantic and provenance verification against an authoritative source.

## 8. Allowlist and Deny-by-Default for Control Values

When inputs select targets, environments, roles, workflows, or actions, prefer allowlists over trying to filter dangerous strings.

Example:

~~~bash
case "$DEPLOY_ENV" in
  staging)
    TARGET_ID="staging-service"
    ;;
  production)
    TARGET_ID="production-service"
    ;;
  *)
    printf '%s\n' "Unsupported deployment environment" >&2
    exit 1
    ;;
esac
~~~

In this example, `TARGET_ID` is mapped from pipeline-managed values. Never use `DEPLOY_ENV` directly to construct cloud account or role names. The broker must still verify the target and approval server-side.

For control fields, unrecognized values must be rejected. Never default to `production`, `admin`, or a closest match when input is invalid.

## 9. Metadata Must Not Determine Permissions

Artifact metadata, SBOMs, reports, and build manifests often contain fields like `publisher`, `owner`, `environment`, `channel`, `approval status`, or `deployment target`. These fields are useful for cross-checking but should never be the sole authority granting permissions.

Unsafe examples:

- Metadata specifies `role=production-admin` and the consumer uses that role.
- Report claims `approved=true` and the pipeline skips the approval service.
- Artifact label specifies `environment=production` and the job auto-selects production target.
- JSON contains a `command` field and the deployment job executes it.
- SBOM contains a package URL and the job downloads from it without verifying the registry.

Rules:

- Metadata only describes artifacts or proposes parameters.
- Permissions and targets come from policy/control plane.
- Approvals are verified via the approval service or signed records.
- Executed commands are defined inside reviewed workflows/tools.
- Artifact identity is established by digest and provenance.
- Unknown or conflicting fields must fail the handoff.

Do not treat metadata as policy merely because it is signed alongside an artifact. A signature verifies the metadata's issuer; it does not grant the producer authority to alter deployment policy.

## 10. Parsing JSON and YAML Safely

JSON/YAML are data formats, yet parsers and usage patterns can introduce risks.

Controls:

- Use standard, patched parsers with size/depth limits.
- Never use YAML parsers enabling arbitrary object construction or dangerous tag execution.
- Reject duplicate keys or define explicit duplicate-handling rules.
- Validate schema version, required fields, types, and ranges.
- Limit element counts, string lengths, and nesting depth.
- Never auto-load configuration files from untrusted input-supplied paths.
- Never merge configurations in ways allowing inputs to override security fields.
- Never deserialize arbitrary objects from producers in lower trust tiers.
- Keep raw inputs in quarantine when investigation is required.

### Valid Configuration Does Not Equal Permitted

Schema-valid YAML can still request privileged mode, host mounts, wildcard IAM, or public ingress. After schema validation, run semantic policy validation. A parser succeeding is not a passing security gate.

### Avoid Ambiguous Merge Precedence

When merging multiple configuration files, define explicitly which sources may override which fields. Never allow PR-controlled values to override security baselines, runner permissions, environment protections, or deployment roles. Record the rendered configuration and digest so reviewers inspect the final output.

## 11. File Paths and Artifact Names

File paths from metadata or archives can contain traversal sequences, absolute paths, symlinks, or special characters. Artifact names may be embedded into paths or URLs.

Before opening/writing files:

- Canonicalize the path against the actual filesystem.
- Verify the resolved path lies within the permitted root.
- Reject absolute paths when only relative paths are permitted.
- Reject path traversal after normalization.
- Inspect symlinks and link targets.
- Never concatenate user-input paths onto privileged directories.
- Restrict filenames and permitted characters.
- Write files to isolated temporary directories; never overwrite trusted config files.
- Never use artifact names to select commands or executables.

For archives, inspect entry paths, file types, file counts, extracted sizes, and compression ratios prior to extraction. Never extract directly into workspaces holding credentials or deployment scripts.

## 12. URLs, Registry References, and Redirects

Metadata may carry URLs for downloading dependencies, scanner databases, artifacts, or reports. A syntactically valid URL can still point to disallowed hosts or internal addresses.

Controls:

- Permit only required schemes, typically HTTPS.
- Allowlist hostnames, ports, and registry namespaces.
- Reject userinfo in URLs unless explicitly designed and justified.
- Inspect redirects step by step; never follow redirects to arbitrary hosts.
- Validate DNS resolution and block internal IPs/metadata endpoints when unauthorized.
- Verify TLS hostnames and certificates.
- Enforce size limits, download timeouts, and max redirect counts.
- Verify digests/signatures post-download.
- Never forward credentials to another host after a redirect.

Never let package metadata or scan reports dictate download endpoints for privileged jobs. If multiple registries are required, map package namespaces to approved registries via policy.

## 13. Data as Command Arguments: Parameterization

When a tool requires data as parameters, use APIs/process invocations separating executable and argument arrays rather than assembling a command string.

Safe mental model:

~~~text
executable = trusted-tool
arguments = [--artifact-digest, validated_digest]
working-directory = fixed_workspace
environment = minimal_allowlisted_environment
~~~

This example illustrates a conceptual pattern. Process APIs in each language have specific argument-passing mechanics. Verify whether the target tool interprets leading dashes as options; use an end-of-options marker (`--`) if supported, or validate values prior to passing.

For SQL, use parameterized queries instead of string concatenation. For HTTP APIs, use typed client libraries rather than assembling raw request strings. For Terraform/Kubernetes, construct validated data structures and invoke official tooling; never build command lines from metadata.

Parameterization prevents data from being parsed as target-language syntax, yet does not replace authorization. A parameterized SQL query can still access unauthorized tables if the identity is over-privileged.

## 14. Never Execute Scripts or Plugins Merely Because They Reside in Artifacts

Build artifacts may include scripts, hooks, plugins, package lifecycle files, or binaries. Consumers should not execute them simply because the producer job succeeded or the artifact carries a signature.

Before executing:

- Verify producer identity and provenance.
- Verify digest and signer.
- Inspect file inventory and file types.
- Scan contents per policy.
- Identify which scripts are permitted to run and who reviewed them.
- Execute as an unprivileged user inside a sandbox when appropriate.
- Restrict filesystem, network, and credentials.
- Prevent scripts from selecting roles, targets, or approvals.

If deployment requires a script from an artifact, pin the script digest and bind it to the release snapshot. Preferably, keep deploy logic in separately managed tools/workflows and pass validated configuration data.

## 15. Scanner and Test Tool Outputs Remain Data

Scanners, test frameworks, and compilers emit reports influenced by source or dependencies. Finding messages can contain filenames, code snippets, or strings crafted from malicious inputs.

Never:

- Parse reports by grepping `PASS`/`FAIL` in log text.
- Execute remediation commands printed inside findings.
- Feed file paths from reports into shells without validation.
- Render untrusted HTML reports in browsers holding sensitive sessions.
- Use scanner messages to auto-select policy exceptions.
- Treat report existence as scan completion.

Instead:

- Validate report schema and version.
- Bind the report to commit/artifact digest and run ID.
- Verify scanner identity, version, and rule/database version.
- Check completion status, coverage, and exit state.
- Use a policy engine to decide the gate.
- Escape outputs when rendering in web/UIs.
- Retain raw reports in appropriately restricted storage.

## 16. Log Injection and Safe Display

Inputs can contain newlines, tabs, ANSI escapes, terminal control sequences, or control characters. When written directly to logs, they can forge log lines, obscure entries, or break analysis tools.

Measures:

- Escape or encode control characters when logging structured entries.
- Use JSON loggers rather than freeform string concatenation.
- Enforce field length limits.
- Record source field and producer identity.
- Separate event time from receive time.
- Never render arbitrary ANSI/HTML inside dashboards.
- Never pass raw log lines into shells or SQL.
- Keep raw evidence in restricted areas if forensic investigation is needed.

When logging user-controlled values, clearly record the field name and source. Prevent strings containing newlines from forging audit messages or distorting operator timelines.

## 17. Templating and Auto-Generated Configurations

Pipelines often generate YAML, JSON, shell scripts, Terraform, Helm values, or deployment manifests from templates. Directly interpolating input into templates risks template injection, misconfiguration, or command synthesis.

Controls:

- Use template engines providing context-appropriate auto-escaping.
- Separate data from template code.
- Never allow user inputs to choose arbitrary template paths.
- Validate data schemas prior to rendering.
- Prevent inputs from overriding security-sensitive fields.
- Render to a staging file, then revalidate the entire output.
- Run policy checks against rendered artifacts, not merely raw templates.
- Record the digest of rendered outputs bound to approvals.

Values require different escaping across HTML, YAML scalars, shells, SQL, and URLs. Never reuse a single escaping function across all contexts.

## 18. Branch, Tag, and Version Names Are Not Permissions

Branches/tags frequently drive release flows. Yet branch names can be contributor-controlled and should never directly grant permissions.

Never:

- Grant production roles simply because a branch name starts with `release`.
- Use tag text to select cloud accounts.
- Build shell commands from version strings.
- Assume tag existence proves release approval.
- Use branch names as the sole cache namespace across trust tiers.

Instead:

- Verify refs with the SCM control plane.
- Enforce protected branch/tag policies.
- Bind tags to immutable commit SHAs.
- Use environment protections and approval services.
- Map release channels to targets via server-side policy.
- Verify artifact digests/provenance prior to publish/deploy.

## 19. Job Outputs and Dynamic Matrices

Job outputs commonly pass artifact digests, versions, or component lists to downstream jobs. Dynamic matrices add flexibility while expanding job fan-out and controlling downstream inputs.

Controls:

- Enforce strict schemas and types on outputs.
- Bound sizes, element counts, and depth.
- Accept only allowlisted component IDs.
- Never accept executables, commands, or workflow paths from outputs.
- Never let matrices choose arbitrary privileged runner groups.
- Never let outputs modify permissions, environment protections, or secret mappings.
- Bind outputs to producer run/attempt and commit.
- Revalidate outputs at the consumer.

If an output is invalid, halt the workflow and log a reason code. Never silently drop invalid elements and continue if doing so alters check coverage or release scope.

## 20. Handoff Metadata Must Carry Origin and Purpose

Cross-job metadata must document who produced it, from which inputs, under which schema, and what the consumer is authorized to do.

Handoff records should include:

- Contract/schema version.
- Producer repository/workflow/run/attempt/job identity.
- Source commit/ref and trigger type.
- Artifact name/reference/digest.
- Report/SBOM/provenance references.
- Output type, size, and content format.
- Consumer purpose and trust tier.
- Environment/target reference if applicable.
- Timestamp, expiry, and event ID.

Consumers verify critical fields against the CI control plane, registry, signature verifier, or approval service. Never trust producer-declared fields to grant themselves permissions. Never let reports from untrusted PRs serve as direct inputs to deployment jobs.

## 21. GitHub Actions Example: Safely Receiving Untrusted Input

This example passes a PR title via an environment variable and prints it strictly as data. It does not interpolate event fields directly into shell script source.

~~~yaml
name: validate-pr-metadata

on:
  pull_request:

permissions:
  contents: read

jobs:
  report:
    runs-on: ubuntu-latest
    steps:
      - name: Display title as data
        env:
          PR_TITLE: EVENT_TITLE_VALUE
        run: |
          printf 'Pull request title: %s\n' "$PR_TITLE"

      - name: Validate release channel
        env:
          RELEASE_CHANNEL: RELEASE_CHANNEL_INPUT
        run: |
          case "$RELEASE_CHANNEL" in
            preview|staging)
              printf 'Accepted channel: %s\n' "$RELEASE_CHANNEL"
              ;;
            *)
              printf '%s\n' "Unsupported channel" >&2
              exit 1
              ;;
          esac
~~~

`EVENT_TITLE_VALUE` and `RELEASE_CHANNEL_INPUT` are placeholders for data passed in the proper workflow context. Production workflows must declare inputs for the right events, never let PR inputs choose production environments, and keep permissions minimal. When passing multiline or arbitrary text into job outputs, avoid naive line-based formats unless newlines/delimiters are handled safely. Passing data via environment variables does not replace validation or authorization.

## 22. Example JSON Metadata Validated Before Use

A consumer can parse metadata and enforce schema/allowlist validation before constructing a deployment request:

~~~python
import json
import re

MAX_BYTES = 16384
ALLOWED_ENVIRONMENTS = {"staging", "production"}

def load_release_metadata(raw: bytes) -> dict:
    if len(raw) > MAX_BYTES:
        raise ValueError("metadata too large")

    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("metadata must be an object")

    required = {"artifact_digest", "environment", "release_id"}
    if not required.issubset(data):
        raise ValueError("missing required field")

    digest = data["artifact_digest"]
    if not isinstance(digest, str) or not re.fullmatch(
        r"sha256:[0-9a-f]{64}", digest
    ):
        raise ValueError("invalid artifact digest")

    environment = data["environment"]
    if environment not in ALLOWED_ENVIRONMENTS:
        raise ValueError("unsupported environment")

    release_id = data["release_id"]
    if not isinstance(release_id, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", release_id
    ):
        raise ValueError("invalid release id")

    return data
~~~

This snippet checks size, structure, and several formats. Production systems also require schema versioning, duplicate-key policies, depth limits, rejection of unexpected fields, and digest verification against registry/approval records. The `environment` value is merely a request; the control plane must resolve actual targets via policy.

## 23. Example Process Invocation Without Command String Concatenation

In Python, use a process API passing executable and argument list separately:

~~~python
import re
import subprocess

digest = metadata["artifact_digest"]
if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
    raise ValueError("invalid digest")

subprocess.run(
    [
        "trusted-deploy-client",
        "deploy",
        "--artifact-digest",
        digest,
        "--environment",
        "staging",
    ],
    check=True,
    shell=False,
    timeout=300,
)
~~~

This avoids asking a shell to parse an input-concatenated command string. The executable must come from a pinned tool image; metadata must be verified; environment and target must be policy-mapped. `shell=False` does not automatically stop option injection if a tool accepts values starting with dashes or carrying dangerous semantics; validate strictly per the tool's contract.

## 24. Never Use Job Outputs to Self-Escalate Privileges

An upstream job may emit fields like `deploy=true`, `role=admin`, `environment=production`, or `skip_scan=true`. Consumers must never treat these fields as authorization.

Rules:

- Job outputs carry only schema-permitted data/proposals.
- Permissions come from the identity provider and policy service.
- Approvals come from authoritative sources bound to digest/target.
- Security gates are computed from verified reports.
- Environment protections cannot be overridden by metadata.
- Workflow dispatch must not let producers pick arbitrary privileges.
- Unknown or conflicting fields must be rejected.

If a job needs to request a privileged step, it creates a request with a correlation ID. The control plane verifies the request and decides access; producers never issue credentials or mark requests approved themselves.

## 25. Encoding, Canonicalization, and Unicode

Differing encodings can cause validation and execution layers to interpret the same bytes differently. For example, paths containing Unicode equivalents, percent-encoded URLs, or strings with alternative newline characters can bypass naive checks.

Practices:

- Standardize encoding, typically UTF-8 for metadata.
- Reject invalid byte sequences where UTF-8 is required.
- Canonicalize before validating paths/identifiers.
- Check Unicode normalization when identifiers are compared.
- Avoid inconsistent multi-layer decoding/encoding.
- Restrict control characters and null bytes.
- Inspect percent-encoding before making URL/path decisions.
- Use parsers sharing identical canonicalization rules across producers and consumers.

Never canonicalize in ways that erase meaningful distinctions. For security-sensitive identifiers, prefer simple, explicitly defined alphabets mapped to internal IDs.

## 26. Securing Parsers and Metadata Processing Tools

Parsers are part of the attack surface. Metadata files can be huge, deeply nested, contain duplicate keys, use anomalous structures, or trigger bugs in outdated libraries.

Controls:

- Use up-to-date parsers on an active patch schedule.
- Enforce limits on bytes, nesting depth, element count, and string length.
- Disable dynamic object construction features unless required.
- Never fetch schemas or references from input-specified URLs.
- Disable arbitrary external entity resolution or remote includes.
- Parse inside least-privilege processes/containers.
- Enforce timeouts and memory limits.
- Handle parse errors fail-closed for mandatory gates.
- Record parser version and schema version in evidence.

If a parser fails, never fall back to passing metadata to a shell or another tool to try reading it. Keep the file quarantined and process only with approved parsers/validators.

## 27. Negative Testing for the Data-to-Command Boundary

Test inside isolated repositories and runners to prove inputs are strictly handled as data.

| Scenario | Expected result |
|---|---|
| PR title contains quotes, newlines, or shell metacharacters | Displayed strictly as text; zero commands executed. |
| Branch name violates naming rules | Validation rejects; selects no target or role. |
| Manual input requests non-allowlisted environment | Job halts before issuing credentials. |
| JSON contains `role=admin` or `deploy=true` | Field ignored/rejected per schema; zero permission change. |
| Metadata contains duplicate keys | Parser rejects or enforces explicit duplicate-key policy. |
| YAML contains disallowed tags/constructs | Safe-mode parser rejects. |
| Artifact path contains traversal or symlink | File operation blocked. |
| Metadata URL redirects to non-allowlisted host | Downloader stops and sends no credentials. |
| Scanner finding contains HTML/script | Dashboard escapes output; executes no content. |
| Job output contains newline forging a new field | Output validator rejects or uses safe encoding. |
| Dynamic matrix exceeds allowed element count | Workflow rejects before spawning jobs. |
| Tool output contains suggested remediation command | Consumer displays/logs it without executing. |
| Digest is properly formatted yet mismatches registry | Handoff rejected. |
| Event payload self-reports repository/run ID | Consumer cross-checks control plane; mismatch blocked. |
| Parser receives oversized or deeply nested file | Halts within resource limits without hanging runner. |

Each test must verify both behavior and audits: where input originated, which validation ran, which decision was made, and that no credential/command triggered. Never check only that a job returned a non-zero exit code.

## 28. Checklist for Verifying Metadata Is Treated as Data

- [ ] Cataloged untrusted inputs from SCM events, source, dependencies, artifacts, webhooks, and tool outputs.
- [ ] Workflows never interpolate untrusted data directly into shell scripts or dynamic expressions.
- [ ] Data is passed through structured variables/files/APIs and quoted/validated per context.
- [ ] Zero `eval`, shell command strings, or dynamic code execution on inputs.
- [ ] Job outputs/command files handle newlines, delimiters, and multiline data safely.
- [ ] Environments, roles, workflows, actions, and deployment targets use allowlists/control-plane mappings.
- [ ] Metadata never self-determines approvals, permissions, secret access, or security gates.
- [ ] JSON/YAML parsers enforce schemas, size/depth limits, duplicate-key policies, and safe parsing.
- [ ] File paths are canonicalized; symlinks, traversals, and archive entries are checked.
- [ ] URL/registry references enforce host/scheme/redirect allowlists, TLS, and digest verification.
- [ ] Scanner/test reports verify schema, source digest, tool version, and completeness.
- [ ] Logs and dashboards escape control characters/HTML; logs never become commands.
- [ ] Template rendering separates data from template code and validates rendered outputs.
- [ ] Branch/tag/version names never directly grant permissions or select accounts/roles.
- [ ] Dynamic matrices and job outputs bound size, element count, and trust tier.
- [ ] Consumers verify producer/run/commit/artifact digests against authoritative sources.
- [ ] Process invocations use argument lists or structured APIs; zero command string concatenation.
- [ ] Metadata parsers/tools run with least privilege, timeouts, and memory limits.
- [ ] Negative tests cover shell injection, expression injection, path traversal, URL redirects, and output injection.
- [ ] Audits record input source, validation results, policy decisions, and downstream actions without logging secret values.

If an item fails, document the source, consumer, interpretation context, affected control data, owner, and remediation conditions. Prioritize data flows capable of triggering commands, issuing credentials, selecting production targets, or altering security policies.

## Conclusion

Metadata in CI/CD pipelines must always be processed strictly according to its schema and context, never turning into commands or control authority merely because the pipeline received it. Keep the data plane separated from the control plane: verify producers and provenance, parse with safe libraries, validate types/lengths/allowlists, pass arguments via structured APIs, and verify outputs at consumers. Never interpolate untrusted inputs into shells or expressions, never execute commands suggested in reports, and never let metadata select roles, secrets, or production targets. Negative tests must prove injections cannot alter behavior; audits must record input origins and decisions. Together, these controls keep metadata processing flexible while preserving trust boundaries, least privilege, and release integrity.

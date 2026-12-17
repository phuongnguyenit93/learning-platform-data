# Treating branch names, paths, and metadata as untrusted input

In the `DEVSECOPS_PIPELINE_SECURITY` module, pipelines receive data from many sources: branch names, tag names, file paths, pull request titles and bodies, commit messages, labels, sender info, manual run inputs, API payloads, and metadata produced by upstream jobs. These values are commonly used to select workflows, construct commands, name artifacts, build cache keys, pick runners, or decide deployment environments.

A value that looks like metadata can still be controlled by contributors or external systems. If placed directly into shell commands, workflow expressions, file paths, artifact names, or authorization conditions, that data can become an input for command injection, path traversal, cache poisoning, log injection, or security gate bypass.

The core principle is to **treat metadata and external inputs as untrusted data until validated for the exact intended use**. A valid branch name does not prove the branch creator is trusted; a path inside a pull request does not prove the file is safe; an input with value `production` does not prove the sender has permission to deploy to production.

This lesson focuses on identifying data sources, validating values, using them safely in shells and filesystems, controlling trigger conditions, protecting artifacts/caches, and auditing metadata-driven decisions.

## 1. Identifying untrusted data in pipelines

Metadata can come from the CI platform, users, repositories, dependencies, or other jobs. Distinguish the issuer of the metadata from the trustworthiness of the value itself. A platform may supply a metadata field in a stable structure, yet field content such as a pull request title or branch name can still be chosen by the submitter.

| Source | Example data | Risk when used directly |
|---|---|---|
| Pull request | Title, body, head branch, labels, contributor name | Shell injection, log injection, manipulated conditional expressions |
| Source control | Branch/tag names, commit messages, changed file paths | Option injection, path traversal, ref confusion, or bypassed checks |
| Workflow dispatch | Manual inputs, target selections, version strings | Wrong environment selection, command injection, unintended privilege expansion |
| Repository dispatch / API | Client payloads, JSON fields, URLs, package names | Spoofed data, oversized payloads, wrong data types |
| Reusable workflow | Inputs and secrets from callers | Lower-trust callers passing out-of-scope data or credentials |
| Prior job | Outputs, artifact manifests, file lists, matrix JSON | Data poisoned or altered across job boundaries |
| Dependency/tool | Package names, versions, scan results, build metadata | Third-party-controlled content, malformed outputs |

In GitHub Actions, fields like `github.event.pull_request.title`, `github.event.pull_request.body`, `github.event.pull_request.head.ref`, `github.event.pull_request.head.label`, commit messages, and changed filenames must be treated as untrusted data. Inputs to `workflow_dispatch`, `workflow_call`, and `repository_dispatch` also require validation. Platform-provided `github.actor`, repository, and ref can be key decision attributes, yet must still be compared against explicit policies; never use display strings as proof of authorization.

### Distinguishing data, identity, and permissions

- **Data:** strings, paths, branch names, titles, labels, or JSON payloads. Data requires type, length, character, and domain checks.
- **Identity:** platform-authenticated accounts, applications, workflow identities, or workload identities. Identities must be verified against issuer, repository, ref, audience, and relevant claims.
- **Permissions:** actions an identity is permitted to perform on specific resources. Permissions must be enforced at the target repository, registry, cloud, cluster, or environment.

Do not promote data into identity or permission. For example, input `requested_by=release-manager` does not prove the sender is a release manager; a branch named `trusted-release` does not prove the branch is protected; a label `approved` does not replace platform-recorded approvals.

## 2. Building a safe processing flow

Every input value should pass through an auditable flow before use:

1. **Identify source:** did the value come from an event, user, repository, dependency, or job?
2. **Identify purpose:** is it for display, comparison, file selection, command construction, runner selection, cache keys, or permission checks?
3. **Validate type and size:** require string, boolean, number, enum, or list; bound lengths and element counts.
4. **Validate by context:** apply allowlists, schemas, formats, or canonical path checks suited to the purpose.
5. **Pass as data:** use environment variables, `argv` arguments, parameterized APIs, or safe files; avoid concatenating into commands.
6. **Execute with least privilege:** jobs receive only needed permissions and secrets, running on trust-appropriate runners.
7. **Record decisions:** log source, validation outcome, and chosen action without logging secrets or sensitive content.

```mermaid
flowchart TD
    A[Event / branch / path / metadata] --> B[Classify source and purpose]
    B --> C[Validate schema, type, and bounds]
    C --> D{Value valid?}
    D -->|No| E[Reject and log safely]
    D -->|Yes| F[Normalize and pass as data]
    F --> G[Check permissions and conditions]
    G --> H{Permitted?}
    H -->|No| E
    H -->|Yes| I[Execute job within minimal scope]
    I --> J[Audit decision and outcome]
```

Syntactic validation and authorization checks are two separate steps. A branch name may follow valid Git formatting yet still not be allowed to trigger release jobs. A path may sit inside the workspace yet the file inside may still be untrusted code. An input may belong to a valid enum yet the sender may lack rights to choose production.

## 3. Handling branch and tag names

Branch and tag names are frequently used in trigger conditions, Git commands, artifact names, cache keys, and deployment paths. They are controlled by the ref creator within Git's rules; valid Git characters can still cause issues when passed into shells or other tools.

### Avoid direct interpolation into shells

Avoid embedding metadata values into `run` bodies via `${{ ... }}` expressions. If a branch name or title contains shell syntax, interpolation can alter the executed command.

Unsafe pattern:

```yaml
steps:
  - name: Unsafe use of branch name
    run: ./ci/check-branch.sh "${{ github.head_ref }}"
```

The `github.head_ref` value is inserted into the script before the shell runs. Quotes around the string do not make interpolation safe because data can contain characters that close the string or introduce new syntax.

Pass data via an environment variable and consume it as a quoted value:

```yaml
steps:
  - name: Validate branch metadata
    env:
      PR_HEAD_REF: ${{ github.event.pull_request.head.ref }}
    shell: bash
    run: |
      set -euo pipefail
      if ! git check-ref-format "refs/heads/${PR_HEAD_REF}" >/dev/null 2>&1; then
        echo "Invalid branch ref" >&2
        exit 1
      fi
      printf 'branch_ref_valid=true\n' >> "$GITHUB_OUTPUT"
```

In this example, the expression is used solely to assign data to the environment. The shell reads `PR_HEAD_REF` and passes it as a quoted argument. The `refs/heads/` prefix validates a full ref; passing format validation still does not prove the branch is authorized to release. Privileged jobs must verify event, repository, ref, and branch protection under separate policies.

### Use exact comparisons, not look-alike names

Do not use arbitrary substring or prefix checks like "branch starts with `release`" to grant production privileges. Names like `release-test`, `release-malicious`, or `release/feature` can satisfy overly broad conditions. When policy allows only one ref, compare the exact full ref while also verifying repository and event.

For release branches, ensure you:

- Protect branches/tags in source control using rules requiring reviews, restricting force-pushes, and limiting who can create tags.
- Check exact event and ref in workflows; never inspect display names alone.
- Verify commit SHA and provenance of released artifacts.
- Never allow manual inputs to override controlled refs without approval.
- Never use branch names as credentials, identities, or proof of approval.

### Never turn branch names into commands or paths

If passing a branch name to Git or a CLI tool, use parameterized APIs/`argv`, quote variables, and separate options from operands with `--` when supported. Validate refs using tools that understand Git rules. Never use `eval`, `sh -c` with metadata-concatenated strings, or command substitution.

When checking out a pull request ref to run tests, assess the trust level of the checked-out code. A valid branch can still contain malicious scripts. Never run that code on runners holding secrets, publish rights, or administrative network access without proper isolation boundaries.

## 4. Handling file paths and path metadata

Paths can originate from changed file lists, manual inputs, manifests, artifacts, or action outputs. Used directly as filesystem arguments, values can escape the workspace, overwrite critical files, or exploit symlinks.

### Risk patterns

- **Path traversal:** `../`, multiple parent directory hops, or separator variants to escape root directories.
- **Absolute paths:** `/etc/...`, `C:\...`, UNC paths, or paths targeting other volumes.
- **Symlinks:** a path appearing inside the workspace that points to a file outside the workspace.
- **Option injection:** filenames starting with `-` interpreted by tools as flags.
- **Unusual filenames:** spaces, tabs, newlines, Unicode characters, or control characters breaking string splitting.
- **OS differences:** slashes/backslashes, drive letters, case sensitivity, and normalization differences between Linux and Windows.
- **Archive traversal:** ZIP/TAR entry names escaping target directories during extraction.

### Validating paths against a root directory

Do not merely check whether a string contains `..`. Normalize and resolve paths per operating system semantics, then confirm the final path still resides inside the permitted root directory. Inspect symlinks and file types before reading, writing, or executing.

Illustrative Python example for an existing file:

```python
from pathlib import Path
import os

workspace = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
raw_path = os.environ["INPUT_PATH"]

if not raw_path or "\x00" in raw_path:
    raise SystemExit("Invalid path input")

candidate = (workspace / raw_path).resolve(strict=True)
try:
    relative = candidate.relative_to(workspace)
except ValueError:
    raise SystemExit("Path escapes the workspace")

if not relative.parts or not candidate.is_file():
    raise SystemExit("Expected a file inside the workspace")
```

`resolve()` handles `..` and existing symlinks prior to comparison. This example only illustrates checking an existing file; writing files or handling directories may require dedicated checks, symlink controls, and race condition defenses. If an attacker can swap a symlink concurrently between check and open, use safer filesystem APIs such as opening relative to a directory handle with no-follow flags.

Do not use simple string prefix checks like `candidate.startswith(workspace)`: `/workspace/repo-evil` starts with `/workspace/repo` yet is not a subdirectory of it. Use path-aware checks like `relative_to()` or `path.relative()` and verify the result.

### Passing paths safely to tools

- Quote variables and pass paths as individual arguments.
- Use `--` before path lists when supported by the tool so hyphen-prefixed filenames are not treated as options.
- Never concatenate paths into shell commands, never use `eval`, and never execute files simply because metadata points to them.
- Restrict to necessary directories such as `src/`, `docs/`, or `policy/` if business logic allows an allowlist.
- When extracting archives, validate every entry post-normalization; reject absolute entries or entries escaping the target directory.
- Never let pull request paths dictate where credentials, runner configs, or deployment files are written.

### Processing changed file lists

Git filenames can contain spaces, tabs, and newlines. Do not parse `git diff --name-only` output by splitting lines when filenames come from untrusted repositories. Use NUL-separated output such as `git diff --name-only -z`, then read with NUL delimiters. When forwarding each path to tools, quote it and use `--`.

Bash example:

```bash
while IFS= read -r -d '' changed_path; do
  printf 'Changed path length: %s\n' "${#changed_path}"
  ./ci/check-one-file.sh -- "$changed_path"
done < <(git diff --name-only -z "$BASE_SHA" "$HEAD_SHA")
```

`BASE_SHA` and `HEAD_SHA` in this example must be commit IDs obtained from trusted sources and format-validated before use. The script receiving the path must handle `--` properly and verify the path stays within permitted scope. Avoid printing full unfiltered filenames if logs could be abused to spoof lines or misleading entries.

## 5. Handling titles, bodies, commit messages, and labels

Free-text fields often contain quotes, newlines, Markdown, HTML, control characters, or shell-like syntax. They are suitable for display after context-appropriate encoding/escaping, not for direct interpolation into commands or policies.

### Shell injection via expressions

Avoid:

```yaml
steps:
  - name: Unsafe pull request title
    run: echo "PR title: ${{ github.event.pull_request.title }}"
```

Replace with:

```yaml
steps:
  - name: Handle pull request title as data
    env:
      PR_TITLE: ${{ github.event.pull_request.title }}
    shell: bash
    run: |
      set -euo pipefail
      if (( ${#PR_TITLE} > 256 )); then
        echo "Pull request title is too long" >&2
        exit 1
      fi
      printf 'title_length=%s\n' "${#PR_TITLE}"
```

This example avoids printing title content, measuring only length. If displaying the title is needed, handle it as text data and escape for the output context. In Bash, always quote variables (`"$PR_TITLE"`), use `printf` with fixed format strings, and avoid `eval` or `sh -c` to run variable content.

In PowerShell, read values via `$env:PR_TITLE` and pass as data; never interpolate expressions directly into script strings. In Node.js, prefer `spawn()` or `execFile()` with an argument list and `shell: false`. In Python, use `subprocess.run([...], shell=False)` instead of building command strings. Regardless of language, validate data for its intended purpose.

### Log injection and workflow commands

Never log raw arbitrary metadata if it can contain newlines, control characters, or strings with special meaning to the runner. Content can forge log lines, create misleading annotations, or be interpreted by workflow command processors. Bound lengths, strip unneeded control characters, and encode per log format.

When writing multi-line text to `$GITHUB_OUTPUT` or `$GITHUB_ENV`, never write raw unvalidated values in `NAME=value` form: newlines can inject additional variables or outputs. Prefer validated enum/ID outputs; if multi-line output is genuinely needed, use a randomized delimiter verified not to appear as a standalone line in the data, or transfer content via controlled files/artifacts. Never use free-form data as variable names.

Do not treat runner log secret masking as an input filter. Masking does not block log injection, does not block network exfiltration, and may miss transformed secret values.

### Escape per display context

- HTML requires HTML escaping; never embed raw titles/bodies into HTML.
- Markdown requires handling control characters, links, and syntax that could forge content.
- JSON requires standard serializers; never concatenate strings into JSON manually.
- SQL requires prepared statements or parameterized APIs; never concatenate metadata into queries.
- Shell requires `argv` or quoted environment variables; never concatenate into commands.

A string escaped safely for HTML is not necessarily safe in a shell. There is no universal "sanitize" function for all contexts.

## 6. Validating workflow and API inputs

Manual inputs and API payloads can control targets, versions, packages, paths, or job counts. Define an input contract before using them.

### Schemas and allowlists

For each input, define:

- Data type: string, boolean, integer, enum, object, or array.
- Minimum/maximum length, numeric range, and element count.
- Valid pattern or allowlist.
- Default value and missing/null handling.
- Whether Unicode, whitespace, or newlines are allowed.
- Who may submit the input and which permissions or environments it can affect.

For instance, `target` may only be `staging` or `production`; `version` must follow project versioning rules; `package` must be selected from an approved package list; `path` must lie inside the permitted root directory. Reject invalid values instead of silently coercing them to something else, as silent coercion can make pipelines act on unintended resources.

### Do not use inputs to pick arbitrary environments

Never pass free-form inputs directly into environment names, runner labels, cloud roles, or namespaces. If a user can submit `production`, that is solely a request; the system must still authenticate the sender and require approvals.

In GitHub Actions, `choice` inputs assist UI selection, yet values must still be checked in jobs. Use separate jobs with fixed environments, exact comparisons, and dedicated protection rules:

```yaml
on:
  workflow_dispatch:
    inputs:
      target:
        description: Deployment target
        type: choice
        required: true
        options:
          - staging
          - production

permissions:
  contents: read

jobs:
  deploy-staging:
    if: inputs.target == 'staging'
    environment: staging
    permissions:
      contents: read
      id-token: write
    steps:
      - run: ./ci/deploy-staging.sh

  deploy-production:
    if: inputs.target == 'production'
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - run: ./ci/deploy-production.sh
```

This example is an illustrative structure; pin actions if used and configure protection rules for the `production` environment. Input values do not grant permissions by themselves. Production jobs must still be restricted by actor/ref, approvals, and OIDC trust policies on the target system. Never construct environment or runner names dynamically from arbitrary sender strings.

### Payload and matrix limits

JSON payloads can hold huge lists or deeply nested structures. Before generating a matrix:

- Parse JSON using a standard parser; never use `eval` or turn JSON into code.
- Validate schema, types, required fields, and unsupported properties.
- Limit payload size, depth, element counts, and spawned job counts.
- Map values strictly to allowlisted runner labels, packages, or targets.
- Never let input data control `runs-on` to select privileged runners.
- Never let payloads set `continue-on-error`, skip gates, or alter permissions.

If a workflow receives inputs via `workflow_call`, verify the caller and pass only necessary secrets. `secrets: inherit` can broaden permissions for reusable workflows; use it only when caller/callee, effective permissions, and executed code are thoroughly understood.

## 7. Trigger conditions are not authorization mechanisms

Branch filters, path filters, and `if` expressions determine when jobs run. They narrow execution surface but do not replace permissions at repositories, identity providers, or target systems.

Principles:

- Use exact comparisons on event, repository, ref, and actor/identity where policy requires.
- Treat branch names and pull request metadata as contributor-controlled data; never treat labels or titles as proof of approval.
- Path filters merely choose workflows to run. Never allow mandatory security gates to vanish when a policy file or script is edited outside listed paths.
- Avoid broad negations such as "deploy if not pull request"; explicitly list allowed events/refs.
- Check dependency and gate status when using `needs`, `always()`, `failure()`, or `continue-on-error`.
- Keep permissions minimal even when current trigger conditions appear restrictive.
- Protect branches/tags and require workflow reviews in the source control platform.

For example, `if: github.ref == 'refs/heads/main'` does not prove the workflow came from the right repository, the commit was approved, or artifacts hold valid provenance. Target systems must verify OIDC tokens by issuer, audience, repository, ref, workflow identity, and environment; deploy jobs must verify digests/provenance prior to deployment.

## 8. Protecting caches, artifacts, and resource names

Branch names, paths, package versions, and metadata often feed into artifact names, cache keys, container tags, concurrency groups, or deployment identifiers. When generated by untrusted jobs, they can cause collisions, confusion, cache poisoning, or data leakage.

### Caches

- Never use caches written by untrusted pull requests as trusted inputs for release jobs without independent verification.
- Partition caches by repository and trust level; separate dependency caches, build caches, and caches with sensitive data.
- Include lockfile hashes, toolchain versions, and appropriate commit/trust domains in keys; avoid relying solely on user-chosen branch names.
- Never store secrets, tokens, credentials, or sensitive configs in caches.
- Verify cache origin and integrity before use; discard caches when origin cannot be confirmed.

### Artifacts and packages

- Use run IDs, commit SHAs, and digests as machine identifiers; display names may include bounded metadata but must not serve as proof of origin.
- Never let input filenames or paths dictate arbitrary write locations.
- Use registries with access controls and overwrite-protection policies for release versions.
- Bind artifacts to provenance, SBOMs, and source revisions; verify digests before promoting/deploying.
- Never deploy an artifact merely because its name or tag matches a sender-supplied string.

### Concurrency and runner labels

Concurrency groups built from metadata can collide or cancel unrelated runs. Use fixed namespaces by repository/trust domain combined with verified IDs. Runner labels must map from an allowlist enum; never accept free-form labels from branches, payloads, or titles. A value like `self-hosted` or an internal label can route an untrusted job onto a machine with sensitive network access.

## 9. Handling metadata from pull requests and forks

Pull requests are vital contribution channels yet can carry externally controlled code and metadata. Distinguish two trust categories:

- **Metadata:** title, body, branch name, labels, filenames, and commit messages. Use only after validation and context-appropriate encoding.
- **Source code:** scripts, workflows, dependencies, Dockerfiles, and build contents. When from forks or untrusted contributors, treat as code capable of arbitrary execution.

A job reading only metadata can still be unsafe if it prints raw data to logs or passes it into commands. A job free of shell injection can still be dangerous if it checks out and runs pull request scripts on a runner holding secrets.

For pull requests from forks:

- Grant read-only tokens or the lowest permissions allowed by the platform; never inject production secrets or publish credentials.
- Run on ephemeral, isolated runners without unneeded internal network routes.
- Never execute PR code in privileged events such as `pull_request_target`.
- If content inspection is required, run parsers/linters in secretless environments; separate reading files from executing files.
- Never let pull request labels or comments automatically bypass gates. If comment-driven commands are needed, verify actor, repository, command allowlist, and approvals via trusted APIs.
- Check source repository, base repository, head repository, commit SHA, and event before creating artifacts or updating statuses.

Do not assume internal pull requests are always trustworthy. Internal accounts can be compromised, contributors can make mistakes, or workflows can be altered. Permissions and runners still need per-job restrictions.

## 10. Passing data between steps and jobs

Outputs, environment files, and artifacts are cross-boundary data channels. Data validated in one step is not automatically safe when consumed in another context.

### Outputs and environment files

- Export only needed fields, preferring verified IDs, enums, or digests.
- Never use free-form data as output names or environment variable names.
- Avoid writing raw multi-line values to `$GITHUB_OUTPUT` or `$GITHUB_ENV`; newlines can inject extra records.
- If multi-line transfer is required, use a unique randomly generated delimiter verified absent from content lines, or pass via controlled files.
- In receiving jobs, re-validate types, lengths, and value domains; never trust outputs solely because they came from a prior job.

### Artifact manifests

Manifests should have versioned schemas, size limits, and explicit fields. For critical artifacts, bind manifests to artifact digests and signed provenance. Receiving jobs must verify signatures, builder identities, source revisions, and policies before consumption. Never let manifests from untrusted jobs decide runners, permissions, or deployment environments.

### JSON and structured data

Parse JSON with standard parsers; check schemas and limits. Avoid using `jq`/scripts in ways that interpolate untrusted strings into filter expressions when safe parameter passing is available. When re-serializing, use standard serializers to escape characters. Never treat JSON payloads as unvalidated shell, YAML, or template snippets.

## 11. Unsafe patterns and alternatives

| Risky pattern | Why it is dangerous | Mitigation |
|---|---|---|
| Interpolating `${{ github.head_ref }}` directly in `run` | Values can alter shell syntax | Pass via `env`, quote variables, and validate ref |
| `eval "$INPUT"` | Executes data as commands | Parse per schema and invoke programs via `argv` |
| `sh -c "$COMMAND_FROM_INPUT"` | Concatenates data into arbitrary commands | Use fixed scripts and separate arguments |
| Unquoted `tool $PATH_FROM_PR` | Word splitting and glob expansion | Quote variables, use `--`, validate canonical paths |
| Checking `path.startswith(root)` | Accepts sibling directories sharing root prefix | Use path-aware relative checks and resolve symlinks |
| Splitting file paths by newline | Filenames can contain newlines | Use NUL-separated output and matching parsers |
| Using branch names for deploy authorization | Branch names do not prove approvals or identities | Verify protected refs, identities, environments, and provenance |
| Writing raw titles to `$GITHUB_OUTPUT` | Newlines can forge additional outputs | Bound/encode or use safe delimiters |
| Selecting runners from free-form inputs | Could select internal/privileged runners | Map allowlist enums to fixed labels |
| Sharing caches between PRs and releases | Caches can be poisoned by untrusted jobs | Separate trust domains and verify cache sources |
| Using user-submitted artifact tags | Tags can be overwritten or repointed | Verify digests and provenance |
| Using titles/labels as approvals | Metadata can be altered by submitters | Use platform approval records and identities |

## 12. Review process for input-related changes

Every change to triggers, path filters, expressions, inputs, or metadata usage should undergo security review in the pull request. Reviewers can follow this sequence:

1. **List sources:** identify all new or modified metadata/input fields, who controls them, and which events deliver them.
2. **Identify sinks:** trace where values are consumed: shells, Git, file paths, environment files, logs, JSON/YAML, cache keys, artifact names, runners, matrices, or deploy conditions.
3. **Check passing mechanics:** verify data is not concatenated into code, options, or out-of-scope paths.
4. **Check validation:** inspect types, lengths, allowlists, regexes, canonicalization, and missing/invalid handling.
5. **Check permissions:** determine which secrets, tokens, runners, or networks the job holds while handling that data.
6. **Check edge cases:** quotes, newlines, Unicode, leading hyphens, path traversal, symlinks, large payloads, empty lists, and unexpected values.
7. **Verify denial tests:** demonstrate invalid inputs, wrong refs, out-of-root paths, invalid runner labels, and unauthorized actors are blocked.
8. **Check audits:** logs must reflect source, decision, and rejection rationale without logging sensitive content.

Files requiring owner review typically include workflows, CI scripts, deploy scripts, metadata parsers, policies, Dockerfiles, internal actions, and runner configs. CODEOWNERS designates reviewers; branch protection or rulesets must be configured to enforce approvals.

## 13. Security testing for metadata and paths

Maintain a representative test suite across input classes. Test data should live in sandbox repositories and run on secretless runners.

| Input category | Test examples | Expected outcome |
|---|---|---|
| Branch name | Quotes, shell metacharacters, leading hyphens, names resembling `main` | No shell execution; only allowlisted refs pass gates |
| PR title/body | Newlines, command-like strings, Markdown/HTML, very long strings | No injected commands, forged logs, or forged outputs; length bounded |
| Path | `../`, absolute paths, drive paths, UNC paths, backslashes | Rejected if escaping root or invalid format |
| Symlink | Files inside workspace pointing outside workspace | Detected or operations constrained within root |
| Filename | Spaces, tabs, newlines, names starting with `-` | Passed intact as single argument; never split or parsed as options |
| Workflow input | Invalid enum, empty string, stringified boolean, out-of-range integer | Rejected per schema |
| JSON payload | Missing fields, extra fields, deeply nested objects, oversized arrays | Parser handles safely; schema and limits enforced |
| Runner selection | Internal label or nonexistent label | Never selects runners outside allowlist |
| Cache/artifact | Key collisions, overwritten tags, digest mismatches | Never feeds unverified data into releases |
| Output file | Values with newlines or fake delimiters | Never injects extra variables/outputs |

Beyond input tests, verify actual runner behavior: fork jobs receive no secrets; metadata-reading jobs hold no deploy rights; OIDC tokens with wrong repository/ref/audience are rejected by target systems; paths outside workspace cannot be read/written; untrusted caches never feed release builds.

## 14. Logging, auditing, and incident response

Logs must provide enough information to explain pipeline decisions without becoming an execution channel or data leak. Record:

- Event type, repository ID, workflow run ID, commit SHA, and platform-authenticated identity.
- Metadata field names used and validation outcomes, e.g., `branch_ref_valid=false` or `input_target=staging` post-allowlist.
- Rejection reason, rule/policy version, and the job enforcing the decision.
- Artifact digest, provenance identity, runner identity, and target environment on releases.
- Approval records and deployment outcomes.

Avoid logging raw titles/bodies, full payloads, secrets, tokens, credential-bearing URLs, or sensitive file contents. When investigation requires originals, store raw data in access-controlled audit storage with appropriate retention instead of broadcasting it in public build logs.

When metadata abuse is detected:

1. Halt or isolate workflows/runners potentially executing unsafe data.
2. Revoke potentially exposed tokens or secrets; review OIDC and service identity permissions.
3. Identify involved events, actors, repositories, commits, refs, inputs, and job runs.
4. Inspect logs, artifacts, caches, outputs, and filesystems for injected or substituted data.
5. Quarantine affected digests/artifacts and verify deployments within the impacted timeframe.
6. Fix input handling code, add regression tests, and update policies to detect similar patterns.

Never merely rename a branch or close a pull request and consider the incident resolved. If data altered commands, wrote files, produced artifacts, or acquired credentials, trace every downstream action originating from that run.

## 15. Checklists and control metrics

### Per-workflow checklist

- [ ] Sources of branch names, paths, titles, labels, inputs, and payloads are identified.
- [ ] Metadata is never interpolated directly into scripts or commands.
- [ ] Shell variables are quoted; commands use `argv` and avoid `eval`/`sh -c` with input data.
- [ ] Paths are normalized, symlinks resolved, and confined within permitted roots.
- [ ] File paths potentially containing newlines are processed with safe delimiters like NUL.
- [ ] Inputs undergo schema, type, length, allowlist, and element count checks.
- [ ] Branches/refs are never used as proof of identity or approval.
- [ ] Runner labels, environments, roles, and resources are selected from fixed policies.
- [ ] Secrets and tokens are granted only to jobs that need them.
- [ ] Caches and artifacts are partitioned by trust domain and verified by digest/provenance.
- [ ] Output/environment files cannot be injected with extra records via newlines.
- [ ] Logs contain no dangerous raw metadata or secrets.
- [ ] Tests cover valid inputs, invalid inputs, and edge cases.

### Metrics to track

- Percentage of workflows using safe environment variables/`argv` instead of interpolating metadata into shells.
- Percentage of inputs and payloads validated via schemas or allowlists.
- Number of detected path traversal, option injection, or log injection attempts.
- Percentage of untrusted pull request jobs running on isolated runners without secrets.
- Percentage of release caches/artifacts with verified provenance and digests.
- Number of workflows letting free-form inputs pick runners, environments, or access rights.
- Time to remediate and revoke credentials when input abuse is detected.

Metrics must be verified against actual configurations, negative tests, and runner logs. A workflow recording zero incidents merely because it has not yet been tested does not prove inputs are safely handled.

## 16. Self-assessment questions

1. Which metadata fields are controlled by contributors or external systems, and which sinks do they reach?
2. Are any `${{ ... }}` expressions interpolated directly into `run`, commands, or scripts?
3. If a branch name or title contains quotes, newlines, or shell metacharacters, does the job still treat it purely as data?
4. Can paths point outside the workspace via `..`, absolute paths, symlinks, or Windows/Linux differences?
5. Are changed file lists read with safe delimiters when filenames contain newlines?
6. Are inputs selecting environments or runners bounded by allowlists and independent approvals?
7. Can fork jobs read secrets, trusted caches, or access internal networks?
8. Are upstream job outputs re-validated before constructing commands, paths, or deployment decisions?
9. Are artifacts and caches bound to digests, source revisions, and trust domains?
10. Do logs provide sufficient traceability without recording sensitive raw metadata or runner-interpretable strings?

A secure pipeline preserves boundaries between data and commands, between metadata and identity, and between trigger conditions and execution rights. When branch names, paths, and metadata are validated for their intended purpose, passed strictly as data, and handled in least-privilege jobs, pull requests or external inputs rarely become paths to command execution, secrets, or production.

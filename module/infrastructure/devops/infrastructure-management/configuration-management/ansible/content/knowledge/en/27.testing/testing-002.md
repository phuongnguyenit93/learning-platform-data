# Applying `yamllint` and `ansible-lint` According to Project Conventions

## 1. Goal: Turning Ansible Quality Checks into a Consistent Workflow

Ansible uses YAML extensively to describe inventories, playbooks, roles, variables, handlers, and collection configurations. A YAML file can be **syntactically valid yet still deploy incorrectly**: for instance, a task using `shell` where an idempotent module exists, sensitive file permissions left undeclared, or a role referencing a nonexistent module. Conversely, an Ansible task may be semantically valid yet hard to review because of inconsistent indentation, whitespace, and naming.

In multi-host configuration management systems, these small discrepancies compound into real risks: CI produces different results from a developer's machine, playbooks fail only upon reaching staging or production, and reviewers struggle to distinguish functional changes from formatting changes.

Two tools address complementary layers of issues:

| Tool | Primary check | Example issues | What it does **not** guarantee |
|---|---|---|---|
| **`yamllint`** | YAML syntax and formatting conventions | Indentation, overly long lines, duplicate keys, trailing spaces, `yes`/`no` booleans | Does not understand Ansible modules, SSH connectivity, idempotency, or host execution outcomes |
| **`ansible-lint`** | Ansible structure, authoring patterns, and quality rules | Tasks missing `name`, deprecated modules, file permission risks, `shell` overuse, ambiguous module names (profile-dependent) | Does not prove a playbook is safe in real runs or that all host state is correct |
| **`ansible-playbook --syntax-check`** | Ansible's ability to load and parse a playbook | Invalid play/task structure, unrecognized actions, invalid parameters during load | Does not test connectivity, runtime behavior, or all dynamic branches |
| **`--check` / integration testing** | Predicting and observing state changes in an appropriate environment | Config differs from reality, tasks need runtime data, handlers behave unexpectedly | Check mode is not fully supported by all modules |

`ansible-lint` **integrates YAML checking via the `yaml` rule backed by the yamllint library**, but it falls back to its own default configuration if the project does not provide `.yamllint`. Therefore, when running both tools independently, teams should maintain **a shared `.yamllint` config** to minimize conflicts between the two commands' results.

After this lesson, you will be able to establish version-controlled YAML/Ansible conventions, run checks locally and in CI, interpret error codes, handle exceptions in a controlled manner, and recognize linting limits before multi-host rollout.

## 2. Organizing the Project So Everyone Checks Against the Same Standard

Example infrastructure management repository:

```text
ansible-infra/
├── .yamllint                   # YAML formatting rules
├── .ansible-lint               # Ansible rules and profile
├── ansible.cfg
├── requirements.yml            # Required collections (if any)
├── requirements-dev.txt        # Testing tools, version-pinned in real projects
├── inventories/
│   ├── development/
│   │   └── hosts.yml
│   ├── staging/
│   │   └── hosts.yml
│   └── production/
│       └── hosts.yml
├── playbooks/
│   └── site.yml
└── roles/
    └── baseline/
        └── tasks/
            └── main.yml
```

With this layout, `yamllint` can inspect YAML files across inventories, variables, playbooks, and roles. `ansible-lint` focuses on evaluating **Ansible content** according to how it classifies each file type; do not treat zero errors on `inventories/.../hosts.yml` from `ansible-lint` as proof that every inventory variable is valid at runtime.

Commit `.yamllint`, `.ansible-lint`, and tool version definitions alongside Ansible code. When rules change, review those changes as part of the project. Execute commands from the **repository root** so the tools locate the right configurations, roles, collections, and dependencies.

## 3. Installing Tools in the Testing Control Environment

`yamllint` and `ansible-lint` run on the **control node or CI runner** and do not need to be installed on managed hosts. You can experiment inside a Python virtual environment:

```bash
# On Linux/macOS, from the project root
python3 -m venv .venv
. .venv/bin/activate

# Initial exploration; in CI, pin compatible versions
python -m pip install --upgrade pip
python -m pip install ansible-core yamllint ansible-lint

ansible --version
yamllint --version
ansible-lint --version
```

On Windows, the virtual environment activation script differs and **an Ansible controller normally needs to run on an Ansible-supported OS** (such as Linux/WSL/container); do not assume the Linux commands above run verbatim in PowerShell.

In real projects, select and **pin a tested set of versions** in `requirements-dev.txt`, then run:

```bash
python -m pip install -r requirements-dev.txt
```

If playbooks require Galaxy collections, install pinned collections before linting:

```bash
ansible-galaxy collection install -r requirements.yml
```

The name `requirements.yml` here follows the Ansible Galaxy format; it does not replace pip's `requirements-dev.txt`. Examples using only `ansible.builtin.*` may need no extra collections; if a project uses `ansible.posix`, `community.general`, `cisco.ios`, etc., the controller/CI needs those exact collections so `ansible-lint` can resolve modules and run syntax checks. Review `ansible --version`, `ansible-galaxy collection list`, and compatibility docs when upgrading.

## 4. Defining YAML Conventions with `.yamllint`

At the repository root, create `.yamllint` with shared team rules:

```yaml
# .yamllint
---
extends: default

rules:
  document-start:
    present: true
    level: warning

  indentation:
    spaces: 2
    indent-sequences: consistent

  line-length:
    max: 120
    level: warning

  truthy:
    allowed-values: ['true', 'false']
    check-keys: false

  trailing-spaces: enable
  key-duplicates: enable
  new-line-at-end-of-file: enable
```

This is an **example team policy**, not a mandatory Ansible default. Teams can choose a different line width and promote `level: warning` to `error` once code is standardized. `extends: default` retains other yamllint rules, such as colons and commas, except where overridden.

Key rule rationale:

| Rule | Recommended convention | Why it helps |
|---|---|---|
| `document-start` | Recommend `---` at start of document | Clarifies document boundaries; can stay `warning` while migrating legacy repos |
| `indentation` | Two spaces, no tabs | Simplifies reviewing nested plays/tasks/vars |
| `line-length` | Warning limit of 120 characters | Reduces diff review friction; avoids forcing breaks in unbreakable expressions |
| `truthy` | Prefer `true`/`false` | Reduces ambiguity from YAML `yes`/`no`, `on`/`off` representations |
| `key-duplicates` | Disallow duplicate mapping keys | Prevents values from being silently shadowed by duplicate keys |
| `trailing-spaces` | No trailing whitespace | Keeps diffs clean and avoids subtle formatting issues |
| `new-line-at-end-of-file` | Always end files with a newline | Simplifies file concatenation, diffs, and tooling |

The keys `true` and `false` in `.yamllint` are **YAML booleans**, whereas `'true'` and `'false'` in `allowed-values` are **strings** specifying accepted literal text. Quoting those strings keeps the example unambiguous across YAML parsers.

### Considerations When a Project Uses Multiple YAML Formats

YAML used for `group_vars`, inventories, and playbooks is parsed by Ansible under specific rules. Jinja2 templates outputting YAML, Helm/Kubernetes manifests, and encrypted Vault files may require different checks. Do not relax `.yamllint` globally just because one auto-generated file type needs an exception; restrict lint scope or configure path-based `ignore` with clear justification.

Example policy ignoring generated output while still linting source files:

```yaml
# Illustration of what can be added to .yamllint if a generated/ directory exists
ignore: |
  generated/
```

Do not blindly ignore `inventories/` or `group_vars/` just because they differ from playbooks: they remain critical configuration data that require syntax and style checking. If storing whole Vault files encrypted, distinguish ciphertext from plaintext YAML when selecting lint scope.

## 5. Configuring `.ansible-lint`: Profiles, Rules, and Exceptions

`ansible-lint` reads `.ansible-lint` or supported alternatives such as `.ansible-lint.yml` and `.ansible-lint.yaml`. For solid baseline checks in an infrastructure project, you can choose the `safety` profile:

```yaml
# .ansible-lint
---
profile: safety
strict: true
offline: true

# Exclude tool-generated files, never real playbooks/roles/inventories.
exclude_paths:
  - .cache/
  - .venv/

# Ensure the yaml rule is included during linting.
enable_list:
  - yaml
```

With `offline: true`, the linter **does not automatically download collections from `requirements.yml` or fetch schema updates over the network**. This gives CI more stable inputs, but requires the team to **pre-install** needed collections/roles and compatible versions. If CI lacks a module, `syntax-check`/`load-failure` errors cannot be solved by disabling lint.

`strict: true` treats warnings more strictly when determining the exit code; if a project is in early adoption, you can temporarily relax strictness and re-enable it once warnings are resolved. With `enable_list: [yaml]`, verify that the `yamllint` library is installed so YAML errors are reported consistently.

### 5.1. Progressive Linting Profiles

Ansible-lint provides progressive adoption profiles, where each level includes requirements from previous levels:

| Profile | Focus | When to use |
|---|---|---|
| `min` | Ability to load and parse Ansible structures, mandatory rules | Starting an audit on a legacy repo with many issues |
| `basic` | Task names, schemas, YAML formatting, common Ansible authoring errors | Initial standardization of internal repositories |
| `moderate` | Readability and additional naming conventions | Improving reviewability and maintainability |
| `safety` | Avoiding unpredictable operations, file permission risks, `latest` values | Multi-host or production management playbooks |
| `shared` | Conventions for reusing and distributing Ansible content | Packaging roles/collections for sharing |
| `production` | Stricter requirements for distributed/certified content | Repositories meeting the strictest project-selected standards |

A common point of confusion: **the `fqcn` rule belongs to the `production` profile in current profile definitions**, so selecting `safety` does not mean the linter automatically rejects all short module names. Teams can still enforce an **FQCN authoring convention** (`ansible.builtin.copy`, `ansible.builtin.template`, `community.general.*`) in code reviews before enabling the `production` profile. Inspect profiles and rules for your installed version with:

```bash
ansible-lint -P    # Currently supported profiles
ansible-lint -L    # Available rules
ansible-lint -T    # Rules and associated tags
```

Do not assume every version of ansible-lint shares identical rule lists or groupings. When upgrading, review changes in lint output just as you would a change to project conventions.

### 5.2. Which Rules Should You Address First?

| Rule or rule group | Issue | Typical fix |
|---|---|---|
| `yaml[...]` | Invalid YAML formatting, indentation, duplicate keys, value quoting | Fix per the agreed `.yamllint` |
| `name` | Missing or non-conforming play/task names | Add meaningful `name` describing the action |
| `syntax-check` | Ansible cannot load structure or action | Fix YAML/Ansible, install dependencies, check vars and paths |
| `deprecated-module` | Using an outdated module | Switch to a currently supported module |
| `command-instead-of-shell` | Using `shell` when only command execution is needed | Evaluate `command` or a dedicated module instead |
| `risky-file-permissions` | Creating files/directories without explicit permissions | Declare appropriate `mode`, owner/group, and policy |
| `risky-octal` | Ambiguous octal notation | Quote `mode`, e.g., `'0640'` |
| `package-latest` | Uncontrolled package version | Pin version or establish update policy |
| `fqcn` | Short module names can be ambiguous | Write `ansible.builtin.*` or full collection FQCN |

Each rule is enabled according to the active profile and config; the table above lists **issues to recognize**, not a claim that all are enabled in the sample profile.

## 6. Example: From Hard-to-Maintain Playbook to Compliant Playbook

The following YAML snippet may be accepted by a YAML parser yet fail good Ansible conventions:

```yaml
# playbooks/site.yml - example needing fixes
- hosts: web
  tasks:
    - shell: mkdir -p /etc/example-app
```

Issues:

- Neither the play nor the task has a clear `name`.
- `shell` is used for work where `ansible.builtin.file` provides a suitable idempotent module.
- Directory permissions are omitted, making behavior dependent on `umask` and execution context.
- Module name lacks an FQCN, making source resolution harder when a project uses multiple collections.

A better version:

```yaml
# playbooks/site.yml - fixed example
---
- name: Prepare application directory on web hosts
  hosts: web
  gather_facts: false
  become: true

  tasks:
    - name: Ensure configuration directory exists with proper permissions
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: root
        mode: '0755'
```

`ansible.builtin.file` inspects directory state and modifies it only when necessary, making the playbook repeatable. Mode `0755` here is only an example for a **directory without secrets**; if it holds sensitive config, choose stricter permissions such as `0750` and an appropriate application group. Do not reuse one mode across every file type.

When reading output, you will see codes such as `name[missing]`, `yaml[indentation]`, `risky-file-permissions`, or `fqcn[action-core]` **depending on version, profile, and file path**. Do not rely on exact fixed error wording; read the **rule ID, file, line, and rule intent** to determine the right fix.

## 7. Typical YAML Errors and How to Fix Them

### 7.1. Indentation and Whitespace

```yaml
# Does not follow 2-space convention
---
- name: Run example
  hosts: all
  tasks:
   - name: Message
     ansible.builtin.debug:
       msg: hello
```

```yaml
# Consistent indentation
---
- name: Run example
  hosts: all
  tasks:
    - name: Message
      ansible.builtin.debug:
        msg: hello
```

In this lesson, the first snippet intentionally contains a `yamllint` error so learners can recognize and fix it; do not put it in production playbooks.

### 7.2. Duplicate Keys

```yaml
# Invalid: two identical keys in one mapping
---
http_port: 8080
http_port: 9090
```

Depending on the YAML parser, the first key's value may be silently overwritten or an error raised. `yamllint` with `key-duplicates` catches this early. Fix by keeping one key with the intended value; if the two ports serve different roles, use distinct variable names.

### 7.3. Boolean Values and File Permissions

```yaml
# Avoid: yes/no and unquoted numeric modes can be misinterpreted
---
feature_enabled: yes
file_mode: 0640
```

```yaml
# Explicit convention
---
feature_enabled: true
file_mode: '0640'
```

Write booleans as `true`/`false`, and write file permissions as **quoted strings** to avoid differences between YAML 1.1/1.2 and octal interpretation. In Ansible, this is especially important for `ansible.builtin.file`, `copy`, and `template`.

### 7.4. Long Lines and Jinja2

```yaml
---
- name: Report service endpoint
  ansible.builtin.debug:
    msg: >-
      Service {{ service_name }} at {{ service_host }}
      is using environment {{ environment_name }}
```

Use `>-` to wrap multi-line strings in YAML without exceeding line-length limits. However, **folding** replaces newlines with spaces in many cases; if the consumer requires preserved newlines, use `|`/`|-` deliberately and verify the output.

## 8. Running Lints in a Diagnostic Sequence

Run the following commands at the **repository root**, where `.yamllint` and `.ansible-lint` reside:

```bash
# 1. Check all YAML files within yamllint scope
yamllint -c .yamllint .

# 2. Check Ansible content using project config
ansible-lint -c .ansible-lint

# 3. Check a specific playbook directly against the development inventory
ansible-playbook -i inventories/development/hosts.yml \
  playbooks/site.yml --syntax-check

# 4. Confirm target hosts before running real changes
ansible-playbook -i inventories/development/hosts.yml \
  playbooks/site.yml --list-hosts
```

**Key distinction:** `yamllint` inspects YAML files; `ansible-lint` detects Ansible content and runs Ansible syntax checking internally. The third command explicitly specifies a **concrete inventory** to catch issues that only surface when environment-specific variables or hosts are present. Syntax checks still do not fully evaluate `include_tasks`, `include_role`, or runtime-only variables.

In a CI job with multiple inventories, you can run syntax checks for playbooks across each critical environment (development, staging, production). Because syntax checking does not alter hosts, it can run prior to deployment provided the secrets and dependencies required to load playbooks are supplied per CI policy.

### How Do `yamllint` and `ansible-lint` Return Exit Codes?

In default mode, `yamllint` returns a failure exit code on **errors**; warnings alone may not fail the command. Enable `yamllint --strict` (`-s`) so warnings also fail CI; when only warnings occur, the exit code can differ from errors. `ansible-lint` provides `--strict` and the `strict: true` config option to elevate warning handling.

```bash
# Once the team has approved strict policy
yamllint --strict -c .yamllint .
ansible-lint --strict -c .ansible-lint
```

With the sample ruleset, `document-start` and `line-length` are set to `warning`. Running `yamllint --strict` turns those warnings into gate failures. Therefore, teams should agree on when to switch CI to strict mode to avoid blocking on hundreds of legacy warnings on day one.

## 9. Combining `yamllint` and `ansible-lint` Without Conflicts

Ansible-lint includes a `yaml` rule with its **own default configuration** tuned to its formatter. For example, ansible-lint defaults might not require `---` at file start, whereas yamllint defaults may warn on it. Without alignment, developers may see `yamllint` fail while `ansible-lint` passes, or vice versa.

A clean workflow:

1. Place `.yamllint` at the root and choose a team-reviewed policy.
2. Run `yamllint -c .yamllint .` to apply it across selected YAML files.
3. Point `ansible-lint` to the same `.yamllint`, keep the `yaml` rule enabled, and ensure the yamllint library is installed.
4. When the two tools disagree, verify both are reading the **right config file** via `-c` or `--yamllint-file`, and check tool versions.

```bash
# Explicitly pass yamllint config to ansible-lint when diagnosing
ansible-lint --yamllint-file .yamllint -c .ansible-lint
```

`ansible-lint` may report tags like `yaml[line-length]` instead of `yamllint`'s native `line-length` message. Those are two representations of the same rule, not two independent bug classes. Avoid disabling `yaml` in `.ansible-lint` just to silence known warnings; fix the shared policy or the code in the right place.

## 10. Working with `--fix` and Controlled Exceptions

`ansible-lint --fix` can automatically **rewrite YAML on disk** by applying transforms for supported rules. It is not a read-only command.

```bash
# Use only on a working branch with a reviewed scope of changes
ansible-lint --fix playbooks/site.yml

# Inspect the diff, then re-run both tools in read-only mode
yamllint -c .yamllint .
ansible-lint -c .ansible-lint
```

When running on a repository with uncommitted changes, check the working tree before and after, as auto-fix can alter formatting or structure even when targeting only a few warnings. Do not run `--fix` by default in a CI quality-check job: CI should **detect issues and fail**, while code modifications belong in a reviewed development branch.

Some violations cannot be auto-fixed—for instance, inferring a meaningful task name, appropriate file permissions, or which module should replace a shell command. Those remain design decisions for the playbook author.

### When You Need to Suppress a Rule for a Specific Reason

For a legacy file that cannot be refactored immediately, `ansible-lint` allows declaring file + rule ignores in `.ansible-lint-ignore`:

```text
# .ansible-lint-ignore — example time-boxed exception
playbooks/legacy.yml name[missing] # TODO: standardize task names after migration
```

Under current behavior, these ignores typically still surface as non-failing warnings. That helps teams track technical debt and remove exceptions after cleanup. Do not add important rules to global `skip_list` just because one legacy file has issues; doing so hides errors across all new playbooks.

Where permitted by a specific rule, `# noqa: <rule-id>` can be placed inline per ansible-lint documentation. Exceptions should have review rationale, an owner, and a remediation plan. Mandatory rules like `syntax-check` cannot be bypassed as easily as style rules: you must fix the Ansible code or supply the proper dependencies so the playbook loads.

## 11. Running Automatically Before Commit with `pre-commit`

If your repository uses `pre-commit`, you can configure two **local** hooks backed by your prepared virtual environment. The sample below runs from the project directory without pinning external hook versions:

```yaml
# .pre-commit-config.yaml — template to add to a real repository
---
repos:
  - repo: local
    hooks:
      - id: yaml-style
        name: Check YAML conventions
        entry: yamllint -c .yamllint
        language: system
        types: [yaml]

      - id: ansible-quality
        name: Check Ansible content
        entry: ansible-lint -c .ansible-lint
        language: system
        pass_filenames: false
        always_run: true
```

```bash
python -m pip install pre-commit
pre-commit install
pre-commit run --all-files
```

`language: system` uses the executables present in `PATH`; team members and runners must maintain the **same tool and collection versions** for consistent results. `pass_filenames: false` makes the ansible-lint hook scan the project instead of only staged files; the trade-off is slightly longer execution, while avoiding missed cross-role/playbook effects. `pre-commit` provides fast local feedback; CI must still run lint independently so enforcement never depends on whether a developer installed hooks.

## 12. Turning Linting into a CI/CD Quality Gate

A minimal pipeline should follow this flow:

```mermaid
flowchart TD
    A[Push or pull request] --> B[Prepare controller and pinned dependencies]
    B --> C[Run yamllint per .yamllint]
    C --> D{YAML valid?}
    D -->|No| E[Fail CI and request fixes]
    D -->|Yes| F[Run ansible-lint per .ansible-lint]
    F --> G{Ansible lint passes?}
    G -->|No| E
    G -->|Yes| H[Syntax check and appropriate tests]
    H --> I{Tests pass?}
    I -->|No| E
    I -->|Yes| J[Allow deployment review]
```

Example job script running in a **Linux CI environment** after checking out the repository and installing project dependencies:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Run from repository root in an environment with Python and Ansible.
python -m pip install -r requirements-dev.txt

# Required only if the project actually uses requirements.yml for collections.
ansible-galaxy collection install -r requirements.yml

yamllint --strict -c .yamllint .
ansible-lint --strict -c .ansible-lint

ansible-playbook -i inventories/development/hosts.yml \
  playbooks/site.yml --syntax-check
```

The script above is a **pipeline template**: to run it verbatim, you must have real `requirements-dev.txt`, `requirements.yml` (if needed), and a valid `site.yml`. If no collections beyond `ansible.builtin` are used, omit the Galaxy step. Never pass production secrets into a lint-only job. If syntax checking requires environment variables/secrets, provision appropriately scoped test values per CI policy rather than reusing production secrets for convenience.

With multiple playbooks, add a managed list or discovery workflow to syntax-check each playbook. Checking only `site.yml` **does not prove every playbook in the repo is valid**. CI jobs should test the `ansible-core` and collection versions the project actually supports, followed by integration testing after lint.

### Keeping Output Useful for Reviewers

```bash
# Format suited for review tool integration when needed
ansible-lint -f pep8 -c .ansible-lint
```

Ansible-lint also supports formats such as SARIF or JSON depending on version; choose one supported by your CI platform and check `ansible-lint --help`. Surfacing warnings with exact filenames, line numbers, and rule IDs in review output makes fixes much easier. Never leak Vault passwords, `hostvars`, or sensitive configuration contents in code-quality output.

## 13. Combining Linting with Pre-Deployment Change Checks

Linting is a **static check**, not a license to mutate production infrastructure. A sensible sequence is:

1. **Authoring check:** run `yamllint` and `ansible-lint` on standardized code.
2. **Loadability check:** run `ansible-playbook --syntax-check` with proper config and collections.
3. **Target scope check:** run `ansible-inventory --graph` and `ansible-playbook --list-hosts` against the intended development, staging, or production inventory.
4. **Change prediction:** run `ansible-playbook --check --diff` against a test group, keeping in mind modules with incomplete check-mode support.
5. **Controlled testing:** execute in lab/staging; for application systems, verify services, ports, logs, and business behavior.
6. **Phased rollout:** configure `serial`, host limits, protected production credentials, and rollback/health checks.

```bash
# Example pre-run checks on an authorized staging lab after linting
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --check --diff --limit web
```

`--check` and `--diff` can access or print sensitive data from templates, modules, or callbacks. For tasks handling secrets, use Vault/a secret manager and appropriate `no_log: true`; continue protecting CI permissions and controller logs. Good lint results do not reduce the need to select the right inventory and enforce access controls.

## 14. Common Troubleshooting

| Symptom | Possible cause | Fix |
|---|---|---|
| `yamllint` fails while `ansible-lint` passes | The two tools use different YAML configs or scan different scopes | Point explicitly to `.yamllint`, check `.ansible-lint` and scanned files |
| `document-start` warnings in many legacy files | Rule requires `---` missing from older files | Schedule a cleanup pass, add `---` with review, or keep as warning temporarily |
| `yaml[truthy]` caused by `yes`/`no` | Non-standard boolean representation | Change to `true`/`false` if boolean; quote as string if literal text is intended |
| `yaml[key-duplicates]` | Duplicate YAML key at the same mapping level | Remove duplicate key and determine the right value; do not rely on parser last-key-wins |
| `fqcn[action-core]` / FQCN rules | Short module name used under a profile enabling this rule | Switch to `ansible.builtin.*` or full collection name |
| `risky-file-permissions` | Creating a file or directory without explicit mode | Declare owner/group/mode appropriate to sensitivity |
| `syntax-check` / `load-failure` | Missing role/collection, YAML/Ansible error, misconfiguration | Install dependencies, check `ANSIBLE_CONFIG`, `roles_path`, `collections_path`, and root error |
| Lint passes on laptop but fails in CI | Different tool versions, collections, working directory, or env vars | Pin dependencies, run from root, align configs and tool versions |
| `ansible-lint --fix` edits many files | Auto-formatting and transforms applied to source files | Run only on branches open for edits, review diff, and re-run lint |
| CI fails on warnings when strict mode is enabled | `.yamllint` has warning-level rules, `--strict` treats warnings as failures | Agree on a consistent warning/error policy and resolve violations before enabling strict |
| Lint reports missing modules in offline mode | Collections not pre-installed or wrong paths | Install pinned Galaxy requirements before running ansible-lint |

## 15. Hands-On Exercises

### Exercise 1 — Detecting and Fixing YAML Errors

Create `inventories/development/group_vars/all.yml` **in your lab directory** with the following keys:

```yaml
---
app_port: 8080
app_enabled: yes
app_port: 9090
```

Run `yamllint -c .yamllint inventories/development/group_vars/all.yml`. Explain why `app_enabled` should be `true` (or quoted `'yes'` if intended as a string) and fix the duplicate `app_port` key. The final result should contain a single valid `app_port` and zero errors for enabled rules.

### Exercise 2 — Rewriting a Task to Ansible Standards

Given the task:

```yaml
- shell: mkdir -p /etc/example-app
```

Rewrite it as a named task using `ansible.builtin.file` with `state: directory`, explicit file permissions, and `become` where needed. Run `ansible-lint` with the agreed profile. Explain why dedicated modules are typically more idempotent than hand-written shell commands.

### Exercise 3 — Comparing Two Profiles

On the same test code directory, run:

```bash
ansible-lint --profile basic playbooks/site.yml
ansible-lint --profile safety playbooks/site.yml
```

Compare the triggered rules and identify checks added in the `safety` profile (such as file permission rules and unpredictable operations). Explain why a team might raise strictness incrementally instead of blocking all changes in a legacy repository on day one.

### Exercise 4 — Designing a Quality Gate

Write a CI plan for a repository with two playbooks (`setup.yml`, `deploy.yml`) and three inventories (`development`, `staging`, `production`). Specify:

- Where `yamllint`, `ansible-lint`, and syntax checks should run from.
- How tool and collection versions are kept consistent.
- How warnings in strict mode affect the pass/fail decision.
- Why passing all three lint/syntax checks is still insufficient to authorize production deployment.

**Suggested solution:** run lint from the repository root, pin dependencies, enforce quality gates per reviewed policy; loop syntax checks over all relevant playbooks, verify hosts/inventories, and proceed to rollout only after change checks, CI permissions, and required approvals.

## 16. Checklist for Adopting `yamllint` and `ansible-lint` in a Project

- [ ] `.yamllint` and `.ansible-lint` are committed in the repository and shared by everyone.
- [ ] Python, `ansible-core`, `yamllint`, `ansible-lint`, and collection versions are selected, tested for compatibility, and pinned per project policy.
- [ ] Conventions for indentation, booleans, line length, task/role/variable naming, and FQCNs are documented.
- [ ] `yamllint` scans key YAML files; `ansible-lint` checks actual playbooks and roles.
- [ ] CI runs linting in non-modifying mode and fails on violations per strict policy.
- [ ] Exceptions are scoped by file/rule with rationale, reviewed, and tracked for removal.
- [ ] Supported playbooks are syntax-checked with matching dependencies installed.
- [ ] Inventory, target hosts, check mode, or integration tests are verified before real runs.
- [ ] Secrets are protected in Vault/secret manager; logs and diffs do not expose sensitive data.

## Official References

- [yamllint — Configuration](https://yamllint.readthedocs.io/en/stable/configuration.html): configuring `.yamllint`, `extends`, `rules`, `ignore`, and `--strict`.
- [yamllint — Rules](https://yamllint.readthedocs.io/en/stable/rules.html): detailed rule list and parameters.
- [Ansible Lint — Configuration](https://docs.ansible.com/projects/lint/configuring/): `.ansible-lint`, `enable_list`, `exclude_paths`, `offline`, exceptions, and pre-commit.
- [Ansible Lint — Profiles](https://docs.ansible.com/projects/lint/profiles/): `min`, `basic`, `moderate`, `safety`, `shared`, and `production` levels.
- [Ansible Lint — Using](https://docs.ansible.com/projects/lint/usage/): CLI, `--strict`, `--fix`, output formats, and syntax checking.
- [Ansible Lint — YAML rule](https://docs.ansible.com/projects/lint/rules/yaml/): yamllint integration and customizing rules via `.yamllint`.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): limits of `--check`/`--diff` in infrastructure operations.

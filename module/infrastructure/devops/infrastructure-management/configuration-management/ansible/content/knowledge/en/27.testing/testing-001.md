# Distinguishing Syntax Checking, Style Linting, and Behavior Verification

In infrastructure management with Ansible, a playbook can be **syntactically valid** yet fail to follow team conventions; a playbook that passes both syntax checking and style linting can still misconfigure a host, write to the wrong file, or fail to reach the desired state. Therefore, Ansible testing must be divided into layers with **different purposes, tools, and evidence**.

This lesson belongs to the **Testing** chapter of the Ansible infrastructure configuration automation track. The focus is on distinguishing:

1. **Syntax checking:** Can Ansible load and parse the playbook structure?
2. **Style linting and static analysis:** Does the code follow conventions and avoid error-prone configuration patterns?
3. **Behavior verification:** After execution, does the target host actually reach the required state, remain stable on re-runs, and avoid out-of-scope side effects?

The three layers support each other. **Passing an earlier layer does not automatically guarantee passing a later one**; at the same time, a failure must be interpreted at the right layer in order to resolve it effectively.

## 1. Comparing the Three Testing Layers

| Criterion | Syntax checking | Style linting | Behavior verification |
| --- | --- | --- | --- |
| Primary question | Can Ansible parse the document structure and module calls? | Does the playbook follow quality rules and safe module usage? | Does the device/host reach the desired state after execution? |
| Typical tools | `ansible-playbook --syntax-check` | `ansible-lint`; optionally combined with `yamllint` | Actual `ansible-playbook` runs, `stat`, `assert`, `uri`, role/collection tests, Molecule where appropriate |
| Host connection required? | Usually no, though it needs an environment that can load the playbook, collections, roles, and basic variables. | Usually no; may require matching collections, roles, and analysis environment. | Usually yes: lab host, container, VM, or a test system simulating production. |
| Modifies host? | No. | No when running read-only lint; `ansible-lint --fix` modifies code and requires separate control. | Possibly during the deployment step; verification steps using `stat`/`assert`/`uri` can be designed as read-only. |
| Typical output | Syntax errors, content loading errors, or success message. | List of rule violations, severity levels, and file locations. | Actual state results, test pass/fail, changes, drift, or operational incidents. |
| Key limitation | Does not prove logic is correct or target resources exist. | Lacks full visibility into runtime state and business requirements. | Only proves the conditions actually tested on a specific environment and point in time. |

For example: a playbook writing a banner to `/etc/motdd` instead of `/etc/motd` can be **valid YAML**, call the right module, and pass linting, yet still exhibit **incorrect behavior** because it wrote to the wrong path. That is why an independent check is needed to read back the exact target specified by the requirement.

```mermaid
flowchart TD
    A["Git: playbook / role / inventory"] --> B["1. Syntax check"]
    B -->|Pass| C["2. Lint / static rules"]
    B -->|Fail| X["Fix syntax, module names, structure"]
    C -->|Pass| D["3. Check mode + review changes"]
    C -->|Fail| Y["Fix conventions and static issues"]
    D --> E["4. Deploy to lab environment"]
    E --> F["5. Verify behavior and idempotency"]
    F -->|Pass| G["Review, deploy within scope"]
    F -->|Fail| Z["Investigate logic / runtime / data"]
```

The diagram shows the **recommended order** to reduce cost and risk. `--check` is a limited change-assessment step and **does not replace behavior verification** in steps 4–5.

## 2. Syntax Checking with `ansible-playbook --syntax-check`

An Ansible playbook is YAML, but **valid YAML is not necessarily a valid Ansible playbook**. A YAML file can have incorrect key structures, missing list dashes before tasks, unresolvable module names, or Ansible attributes placed in invalid locations.

Common command syntax:

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
```

This step asks Ansible to parse the playbook and any content it needs to load. A successful result usually displays only the name of the playbook checked. **No SSH connections are made, no packages are installed, and no tasks are executed on target hosts**.

### Common Errors Detected

An example with intentional YAML indentation errors:

```yaml
---
- name: Configure lab host
  hosts: lab
  tasks:
    - name: Write message
      ansible.builtin.copy:
        dest: /var/tmp/ansible-training-banner.txt
       content: "Hello from Ansible"
```

The `content` line does not align with `dest`, so the YAML parser will report an error. Another common error is writing `task:` instead of `tasks:`, or calling a collection/module not properly installed in the environment.

However, `--syntax-check` **does not verify**:

- Whether hosts are reachable via SSH/WinRM/network_cli or have privilege escalation permissions.
- Whether target directories, source files, or physical devices actually exist.
- Whether variables rendered at runtime evaluate to valid values for every host.
- Whether modules actually bring the system to the required state.
- Whether handlers trigger at the right time or cause service disruption.
- Whether secrets from Vault, API tokens, or runtime libraries are valid.

Some dynamic references or variables are only computed when a task runs, so errors may not surface at parse time. Conversely, syntax checking can fail due to missing **roles, collections, or plugins** on the control node even when YAML is written correctly. Therefore, in CI you should **install version-pinned dependencies** before checking so results are reproducible.

### YAML Parser vs. Ansible Syntax Checking

`yamllint` checks YAML syntax and formatting according to its YAML rule set. `ansible-playbook --syntax-check` checks whether a playbook can be loaded according to Ansible semantics. They overlap, but their goals are not identical:

```bash
yamllint site.yml
ansible-playbook -i inventory.ini site.yml --syntax-check
```

You can configure `yamllint` rules to match your repository conventions, but you should not treat a "valid YAML" message as proof that the playbook invokes modules properly.

## 3. Style Linting with `ansible-lint`

**Ansible Lint** is a static analysis tool for playbooks, roles, tasks, and supported Ansible content. It uses a rule set to detect error-prone or hard-to-maintain code patterns: unclear task names, missing FQCNs on module calls, overusing `shell` instead of dedicated modules, missing explicit file permissions, inconsistent YAML structures, and other issues depending on the profile and rule version.

Basic command:

```bash
ansible-lint site.yml
```

With multiple files:

```bash
ansible-lint site.yml verify.yml
```

Install `ansible-lint` separately on the control node or CI environment using a method approved by your operations team; it is **not guaranteed to be present** simply because `ansible-playbook` can run. Check its version with `ansible-lint --version`. Rules and profiles can change across versions, so pin the toolset in your pipeline for stable results.

### Example: Valid Syntax That Is Hard to Maintain

The snippet below **intentionally violates conventions**:

```yaml
- name: Write banner file
  copy:
    dest: /var/tmp/ansible-training-banner.txt
    content: "hello"
```

Ansible can resolve the short name `copy`, but lint may warn that the FQCN `ansible.builtin.copy` is required. Without `mode` declared, file-permission rules may also warn because output permissions can depend on existing file state and `umask`. An explicit fix:

```yaml
- name: Write lab host banner with explicit permissions
  ansible.builtin.copy:
    dest: /var/tmp/ansible-training-banner.txt
    content: "hello\n"
    mode: "0644"
```

The revised version makes intent explicit and helps code review. However, **passing lint still does not prove the file was created on the right host or with the required content**.

### Style, Static Safety, and Application Logic

Distinguish three groups of findings:

| Finding group | Examples | Meaning |
| --- | --- | --- |
| **Style / readability** | Task name does not describe the action, missing FQCN. | Keeps the project understandable and consistent. |
| **Task authoring risks** | Missing `mode`, using `shell` instead of `package`, non-idempotent commands. | Flags patterns likely to cause bugs or repeated changes. |
| **Logic / runtime** | Correct module but wrong `dest`, missing OS dependency, failing app health. | Must be verified against independent requirements and results on a test system. |

Not every warning is a runtime bug. Valid exceptions exist, though reasons should be documented and broad rule disabling avoided. Do not run `ansible-lint --fix` automatically inside a read-only check step because that option **modifies source code**; if used, review the diff and re-run checks.

## 4. What Is Behavior Verification?

**Behavior verification** means setting up a test scenario, executing Ansible in an appropriate environment, and then **directly observing the resulting state** to compare against requirements. For example, a web server role must create the config file, start the service, open the allowed port, and return the expected HTTP response; a network management playbook must enforce the desired configuration and confirm operational state.

Four important groups of questions:

1. **Convergence:** After the first run, does the actual state converge to the declared state?
2. **Idempotency:** Does re-running with the same inputs avoid unnecessary changes?
3. **Regression:** Do playbook/role changes break previously verified behavior?
4. **Failure/rollback:** When a dependency or deployment fails, is it properly detected and recovered according to contract?

For reliable verification, test conditions must state explicitly **what is acceptable**, such as file content, mode, port, response, data schema, or deployment behavior. Simply checking the recap for `failed=0` is not enough, because a playbook can succeed while configuring **the wrong target correctly**.

### Distinguishing Dry Runs from Actual Verification

```bash
ansible-playbook -i inventory.ini site.yml --check --diff
```

`--check` asks modules that support it to **predict** changes; `--diff` shows differences where supported. This is a pre-deployment risk assessment layer, but:

- Not every module supports check mode or diff mode.
- If an earlier task is expected to create a package/file but hasn't actually done so, later tasks may lack the preconditions needed to simulate accurately.
- `changed=0` does not prove the entire host is compliant if tasks were skipped or coverage is incomplete.
- `--diff` can expose decrypted secrets; protect logs and apply `no_log` on appropriate tasks.
- `--check` provides no evidence that a service actually starts or an application returns valid responses after deployment.

**Behavior testing** must include an actual execution on a suitable test host, followed by reading back state and checking defined conditions.

## 5. Practicing All Three Layers on a Small Playbook

The example below runs on a **Linux lab** host with SSH, Python, and write access to `/var/tmp`. The managed file contains only a public message; no packages are installed and no services are restarted. This choice keeps the focus on the differences among the three check layers.

### 5.1. Project Structure

```text
ansible-testing-lab/
├── inventory.ini
├── group_vars/
│   └── all.yml
├── deploy.yml
└── verify.yml
```

**`inventory.ini`**:

```ini
[lab]
lab01.example.internal ansible_user=automation
```

Replace `lab01.example.internal` and the `automation` account with a test host you are authorized to operate.

**`group_vars/all.yml`**:

```yaml
---
lab_banner_text: "Managed by Ansible - lab"
lab_banner_path: /var/tmp/ansible-training-banner.txt
```

These two variables represent the **desired configuration**. In a multi-host system, they may live in `group_vars` or `host_vars` per inventory; keep the environment and variables consistent between deploy and verify runs.

### 5.2. Playbook That Converges the Host to Desired State

**`deploy.yml`**:

```yaml
---
- name: Deploy banner on Linux lab host
  hosts: lab
  gather_facts: false

  tasks:
    - name: Create banner with defined content and permissions
      ansible.builtin.copy:
        dest: "{{ lab_banner_path }}"
        content: "{{ lab_banner_text }}\n"
        mode: "0644"
      register: banner_deploy

    - name: Report file write task status
      ansible.builtin.debug:
        msg: "Banner changed={{ banner_deploy.changed | bool }}"
```

`ansible.builtin.copy` defines the required file content and permissions. With identical inputs and an untouched target file, subsequent runs typically return `changed=false`. If content or permissions differ, the task updates the file to converge.

**Do not automatically add `become: true`** in this example, because `/var/tmp` normally allows regular users to create files. If a file with the same name already exists on the lab host under a different owner, permissions may prevent writing; that is a test-environment constraint, not a reason to escalate privileges without review.

### 5.3. Verification Playbook Reading Back State

**`verify.yml`**:

```yaml
---
- name: Verify actual banner on Linux lab host
  hosts: lab
  gather_facts: false

  tasks:
    - name: Read banner metadata
      ansible.builtin.stat:
        path: "{{ lab_banner_path }}"
      register: banner_stat

    - name: Assert banner exists, is a regular file, and has mode 0644
      ansible.builtin.assert:
        that:
          - banner_stat.stat.exists | default(false)
          - banner_stat.stat.isreg | default(false)
          - banner_stat.stat.mode | default('') == '0644'
        fail_msg: "Banner does not exist, has wrong file type, or has wrong permissions"
        success_msg: "Banner exists with mode 0644"

    - name: Read banner content from target host
      ansible.builtin.slurp:
        src: "{{ lab_banner_path }}"
      register: banner_readback

    - name: Compare actual content against declared configuration
      ansible.builtin.assert:
        that:
          - (banner_readback.content | b64decode) == (lab_banner_text ~ '\n')
        fail_msg: "Banner content on host does not match desired configuration"
        success_msg: "Banner content matches desired configuration"
```

Unlike the `copy` task, `verify.yml` **does not write files**. The `stat` module confirms file existence and actual mode; `slurp` reads bytes from the target host as base64; `b64decode` converts them to a string for content comparison. `assert` fails if actual state does not match declared inputs.

Because this is a public banner, the example can read and compare strings directly. For passwords, tokens, or certificates, **do not expose secrets in output or debug**; use appropriate verification methods along with `no_log: true`, and restrict access to logs and artifacts.

**Limitation of this check:** the comparison uses the same `lab_banner_text` used by deploy, so it proves **host state matches the declared configuration**. It does not prove the declaration matches an independent business requirement. To test independent requirements, add a specification test or fixture approved by QA/testers.

### 5.4. Running the Three Check Layers in Order

From the `ansible-testing-lab/` directory on the control node:

**Layer 1 — Syntax**

```bash
ansible-playbook -i inventory.ini deploy.yml --syntax-check
ansible-playbook -i inventory.ini verify.yml --syntax-check
```

**Layer 2 — Style**

```bash
ansible-lint deploy.yml verify.yml
```

If the pipeline requires a separate YAML check:

```bash
yamllint deploy.yml verify.yml group_vars/all.yml
```

Note that `yamllint` has its own default rule set and may require an appropriate config file. Do not conclude a playbook has a behavioral bug just because a formatting rule differs from project standards.

**Layer 3 — Behavior**

```bash
# Confirm target hosts and connectivity
ansible-playbook -i inventory.ini deploy.yml --list-hosts
ansible -i inventory.ini lab -m ansible.builtin.ping

# Preview changes with supporting modules
ansible-playbook -i inventory.ini deploy.yml --check --diff \
  --limit lab01.example.internal

# Real deployment on the lab host
ansible-playbook -i inventory.ini deploy.yml \
  --limit lab01.example.internal

# Read back actual file and verify result
ansible-playbook -i inventory.ini verify.yml \
  --limit lab01.example.internal

# Run deploy a second time; copy task should report no changes when inputs stay constant
ansible-playbook -i inventory.ini deploy.yml \
  --limit lab01.example.internal
```

When checks succeed:

- `--syntax-check` reports no structural errors.
- `ansible-lint` reports no violations under the active rule configuration.
- The real deployment creates or updates the file on the lab host.
- `verify.yml` passes for both metadata and content.
- The second deploy run typically shows `changed=0` on the `copy` task; `debug` also makes no host changes.

**None of the commands above are claimed to have been executed in this document.** This is a hands-on exercise for learners to run in an appropriate environment; outcomes depend on permissions, connectivity, installed Ansible/collections, and initial state.

### 5.5. Introducing an Intentional Behavioral Error in the Lab

To observe why syntax/lint checks alone are insufficient, after deploying, edit **only the file in the lab**:

```bash
# Run on the LAB machine, never on production
printf 'Manual change on lab\n' > /var/tmp/ansible-training-banner.txt
```

Run `verify.yml`: it must fail because actual content differs from `lab_banner_text`. The syntax of `deploy.yml` and `verify.yml` has not changed, so syntax-check and lint results remain unchanged.

Next, re-run `deploy.yml`, then run `verify.yml`:

```bash
ansible-playbook -i inventory.ini deploy.yml \
  --limit lab01.example.internal
ansible-playbook -i inventory.ini verify.yml \
  --limit lab01.example.internal
```

Given suitable environment conditions, the deployment restores the file to its declared state and the content check passes. This is a small example of **drift detection and configuration convergence**.

## 6. Idempotency Is a Behavioral Property, Not a Syntax Rule

A role or playbook is considered **idempotent** within its management scope when re-running it with identical inputs on a system already at the desired state **causes no unnecessary changes**.

Compare two approaches:

**Likely to cause changes on every run:**

```yaml
- name: Write timestamp on every run
  ansible.builtin.shell: date > /var/tmp/lab-generated-at.txt
```

The command produces different data on every invocation, and `shell` cannot know whether the desired state has already been reached. It may also trigger lint warnings for using `shell` or lacking change reporting. The same command succeeding multiple times **does not prove idempotency**.

**Declaring desired state:**

```yaml
- name: Ensure banner has standard content and permissions
  ansible.builtin.copy:
    dest: /var/tmp/ansible-training-banner.txt
    content: "Managed by Ansible - lab\n"
    mode: "0644"
```

With a module capable of comparing content, Ansible can report `ok` when the file is already correct. However, **`changed=0` across all tasks is not enough** to declare a playbook behaviorally correct: a task might fail to manage an essential requirement, get skipped by `when`, or use `changed_when: false` to hide a real modification.

For meaningful idempotency testing, ensure that:

1. The first run **actually brings the host to the required state** and is independently verified.
2. No external actor alters state between the two runs.
3. The second run uses the **same inputs**, inventory, role/collection versions, and environment conditions.
4. No unexpected changes appear in the recap and observed outcomes remain accurate.

Some tasks are intentionally designed to change on every run (e.g., scheduled token rotation); document those exceptions and expected conditions explicitly rather than forcing every task to report `changed=0`.

## 7. Testing Roles and Collections at Larger Scale

For a small playbook, a single lab environment and `verify.yml` may suffice as an illustration. For **roles**, **collections**, or multi-platform support, separate test layers clearly and use reproducible test data.

### Structural and Input-Contract Testing

- Check YAML and role/collection loadability with syntax checking.
- Run `ansible-lint` across relevant content.
- Ensure public variables have sensible defaults without exposing secrets; for critical input variables, use `ansible.builtin.assert` to validate types/values at runtime.
- Verify versions in `requirements.yml` are compatible with the runtime; CI must use the same dependencies as staging.

### Convergence and Postcondition Testing

A role scenario is executed against a suitable test environment:

1. **Prepare:** initialize the test host, create input fixtures, establish baseline state.
2. **Converge:** invoke the role/playbook and bring resources to the desired state.
3. **Verify:** inspect files, packages, services, ports, APIs, permissions, and required actual conditions.
4. **Idempotence:** re-run and evaluate whether any unexpected changes occur.
5. **Cleanup:** remove or revert test resources per environment policy.

**Molecule** is a popular tool for orchestrating the role/collection test lifecycle. It can run against containers, VMs, or other environments depending on configured drivers/plugins; do not assume every role can be fully tested in a container. Roles managing systemd, kernel settings, networking, physical devices, or distributed services may require VMs, lab hardware, or an integration environment closer to production.

`ansible-test` fits Ansible/collection content development workflows, including sanity, unit, and integration tests within the standard collection layout. Do not choose a tool just by name; choose based on **what needs to be proven** and an environment capable of observing that behavior.

### Environment Matrix Testing

A Linux configuration role may support both Ubuntu and Rocky Linux while handling different package managers, service names, or filesystem layouts. Tests should cover high-risk combinations:

| Test axis | Examples | Risk if omitted |
| --- | --- | --- |
| Operating system | Ubuntu/Debian, Rocky/RHEL | Differences in packages, services, SELinux, paths. |
| Ansible/collection version | Versions supported in CI | Module argspec or behavior changes. |
| Inventory scope | Single host, group, staging | Group variable errors, wrong hosts, or conflicts. |
| Initial state | Resource absent, already compliant, manually modified | Testing only the happy path misses drift/convergence issues. |
| Access privileges | Regular user, `become` required | Syntax passes while runtime lacks permissions. |
| Configuration data | Defaults, overrides, secrets | Jinja2 errors, Vault failures, or log leakage. |

You do not need an infinite number of combinations. Prioritize based on stated support scope, change risk, and environment reproducibility.

## 8. Applying the Layers to Ansible Vault, Network Devices, and Deployments

All three testing layers remain essential when moving from simple files to other infrastructure domains.

### With Secrets and Ansible Vault

- **Syntax:** playbooks load cleanly when required Vault IDs/passwords are supplied in the test environment.
- **Lint:** catches certain unsafe task patterns, but cannot guarantee secrets never leak on every code path.
- **Behavior:** test in a secure environment using authorized test credentials; verify secrets land in the intended destination with strict file permissions, logs contain no plaintext, and rotation/revocation paths work.

`--diff` and `debug` output can expose secrets after decryption; use `no_log: true` and archive only sanitized test artifacts. Do not assume Vault automatically masks all runtime output.

### With Network Devices

- **Syntax:** valid FQCNs, parameters, and playbook structure.
- **Lint:** task naming, structure, general rules, and supported warnings.
- **Behavior:** use resource modules with `state: rendered` to preview commands offline; use `gathered` to read configuration, then inspect operational CLI/telemetry after changes.

Do not treat check mode or `rendered` as proof that management interfaces will not lose connectivity. For `overridden`/`deleted`, test in a lab with console/OOB recovery available before touching production devices.

### With Application Deployments

- **Syntax:** valid role calls, artifact download modules, handlers, and `block`/`rescue` structures.
- **Lint:** checks task clarity, file permissions, shell usage patterns, and dependency stability.
- **Behavior:** verify artifact checksums, confirm the service actually runs, check health endpoints and API payloads, confirm a second deployment produces no unexpected changes, rehearse rollbacks, and assess data compatibility.

A deployment can pass syntax/lint and even return HTTP health `200` yet still break business logic if an older version cannot read a post-migration schema. Behavior testing must track **data contracts and real risks**, not just Ansible's exit status.

## 9. Designing CI/CD Gates for Ansible Testing

In a pipeline, separate steps by purpose and pass/fail criteria:

```mermaid
flowchart LR
    A["Pull request"] --> B["Install pinned dependencies"]
    B --> C["YAML + ansible-playbook --syntax-check"]
    C --> D["ansible-lint"]
    D --> E["Lab / Molecule converge"]
    E --> F["Verify postconditions"]
    F --> G["Idempotency test"]
    G --> H["Review results & canary deploy"]
```

Example commands for the lab project:

```bash
# Gate 1: syntax
ansible-playbook -i inventory.ini deploy.yml --syntax-check
ansible-playbook -i inventory.ini verify.yml --syntax-check

# Gate 2: static rules
ansible-lint deploy.yml verify.yml

# Gate 3: real run and verification on authorized lab resources
ansible-playbook -i inventory.ini deploy.yml --limit lab01.example.internal
ansible-playbook -i inventory.ini verify.yml --limit lab01.example.internal

# Gate 4: re-run check with identical inputs
ansible-playbook -i inventory.ini deploy.yml --limit lab01.example.internal
```

Evaluate **changed results at the idempotency gate** using structured data or controlled output. `ansible-playbook` can exit with code `0` even when `changed > 0`, so **checking only for exit code 0 is not enough to confirm idempotency**. In real CI, use an appropriate callback/report or dedicated test tool to verify the changed task count and exclude documented exceptions.

An effective pipeline preserves evidence:

| Gate | Pass criterion | Evidence |
| --- | --- | --- |
| Syntax | No parsing/content-loading errors. | Syntax-check logs, revision tested. |
| Style | No violations of error-level rules. | Lint report, tool version/rule profile. |
| Convergence | Real lab deployment finishes with no failed or unreachable hosts. | Recap, host list, secret-filtered logs. |
| Verify | All critical postconditions pass. | `assert`/API/metadata results and environment name. |
| Idempotency | Subsequent run makes no changes beyond exceptions. | `changed` report and exception policy. |
| Canary rollout | Health and business metrics hold during observation window. | Telemetry, proceed/rollback decision. |

**Do not run behavior-modifying gates against production merely as a substitute for staging.** Tests that mutate resources must use authorized environments with recovery plans. When evaluating production, consider read-only observation tasks, `--limit` scoping, maintenance windows, and operational approvals.

## 10. Common Misconceptions

| Misconception | Why it is wrong | How to handle |
| --- | --- | --- |
| "Passing `--syntax-check` means the playbook is right." | Only proves syntax/loading layer, not execution. | Run linting and verify postconditions in an appropriate environment. |
| "No lint errors means no bugs." | Static analysis cannot observe runtime state or business logic. | Test behavior, edge cases, and regressions. |
| "`--check --diff` equals a real run." | Modules have check/diff limits; does not prove services/APIs work. | Execute for real in a lab and observe outcomes. |
| "Exit code 0 proves idempotency." | Run can succeed while still reporting `changed>0`. | Inspect change counts and actual state on the second run. |
| "`changed=0` means there is no drift." | Tasks may be skipped, miss attributes, or hit unreachable hosts. | Track scope and add required attribute checks. |
| "Just add `changed_when: false` to stop change reports." | Masks the report instead of fixing the root cause. | Use state-declarative modules or proper `creates`/`removes` guards. |
| "Tests passing on one distro work everywhere." | Packages, services, permissions, and dependencies differ. | Run matrix tests across committed supported platforms. |
| "Vault encryption keeps test logs secret-free." | Plaintext values can appear after decryption. | Use `no_log`, control logs, and restrict credentials. |
| "Molecule requires Docker." | Driver, platform, and test backend depend on configuration. | Pick an environment that accurately simulates the features under test. |

## 11. Lesson Acceptance Checklist

- [ ] Can distinguish **syntax checking**, **style/static linting**, and **actual behavior verification**.
- [ ] Can use `ansible-playbook --syntax-check` and understands it **does not execute tasks**.
- [ ] Can run `ansible-lint` and explain a rule violation that syntax checking lets pass.
- [ ] Knows that `yamllint` validates YAML rather than replacing Ansible semantics.
- [ ] Has a deploy playbook using state-declarative modules, inventory variables, and explicit file permissions.
- [ ] Has `stat`/`slurp`/`assert` tests checking postconditions independently of the deploy recap.
- [ ] Knows how to use `--check --diff` to preview changes and state check-mode limitations.
- [ ] Can test post-deploy state and whether re-runs are idempotent.
- [ ] Can introduce and detect intentional drift on a lab host.
- [ ] Understands why testing must expand across OS, dependency versions, permissions, inventory, and variables.
- [ ] Has a plan to protect secrets and prevent sensitive values from entering test logs.
- [ ] Has CI/CD gates distinguishing lint pass, verify pass, and post-rollout operational health.

In practice, **syntax checking** catches structural errors early; **style linting** maintains quality and flags error-prone patterns; and **behavior verification** provides evidence that infrastructure meets required state in the tested environment. Only by combining these layers with proper inventory, variables, roles, collections, Vault, and deployment workflows does a DevOps team gain the basis to operate Ansible consistently across multiple machines.

### References

- [Ansible — ansible-playbook CLI: syntax-check, check, diff, and limit](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible Lint — Documentation, rules, and profiles](https://ansible.readthedocs.io/projects/lint/)
- [Molecule — Documentation](https://ansible.readthedocs.io/projects/molecule/)
- [Ansible — ansible.builtin.assert](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html)
- [Ansible — ansible.builtin.stat](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
- [Ansible — ansible.builtin.slurp](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/slurp_module.html)

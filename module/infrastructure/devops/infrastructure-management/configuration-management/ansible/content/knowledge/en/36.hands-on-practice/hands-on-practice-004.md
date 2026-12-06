# Converting a Playbook into a Role with Validated Inputs

When starting with Ansible, many people put all tasks, variables, and templates in a single playbook. That works for quick experiments, but becomes hard to reuse across multiple machines, environments, or similar applications. An important step forward is to **extract reusable configuration logic into a role**, explicitly define which variables role callers may supply, and **reject invalid input before making any changes**.

In this hands-on exercise, we convert a notice-file playbook into the `practice_notice` role, then validate inputs in **two layers**: declaring types, required fields, and valid choices in `meta/argument_specs.yml`; and using `ansible.builtin.assert` for constraints on paths, contents, and role-specific policies. All examples run on **localhost inside a lab directory under `/tmp`**, requiring no SSH, privileged accounts, or production machines.

This lesson belongs to the **Hands-on Practice** chapter of the Ansible infrastructure configuration management track. Although the example is small, it uses the exact building blocks a real project needs: inventory, playbooks, modules, Jinja2 variables, roles, role defaults, change previewing, repeatable runs, and Git/PR workflows. The extension sections explain how to apply the same techniques to collections and protecting secrets with Ansible Vault.

> **Practice goal:** The role succeeds with valid inputs; missing required fields, disallowed modes, out-of-scope paths, or empty messages must **fail clearly before creating/modifying any file**.

## 1. What Will You Be Able to Do After This Lesson?

- Identify which parts of a playbook should become a role and which belong in the orchestrating playbook.
- Create standard `tasks/main.yml`, `defaults/main.yml`, `templates/notice.j2`, and `meta/argument_specs.yml` files.
- Explain the differences between **role defaults**, **role vars**, variables passed on role invocation, and **extra vars**.
- Declare `required`, `type`, and `choices` in a role argument specification.
- Validate complex constraints with `ansible.builtin.assert` at the beginning of a role.
- Invoke a role via `ansible.builtin.include_role` and pass clearly prefixed variables.
- Use `--syntax-check`, `--check --diff`, `stat`, `slurp`, and `assert` to verify results.
- Test invalid input cases and understand the order in which errors are caught.
- Verify **idempotence** by re-running with unchanged inputs.
- Design roles and tests ready for staging/production adoption.

## 2. Context: A Playbook Doing Too Much

Suppose an operations team wants to generate a text file whose content varies by environment. Initially they write a single playbook:

```yaml
---
- name: Create notice for lab environment
  hosts: lab
  gather_facts: false

  vars:
    notice_directory: /tmp/ansible-role-lab/demo
    notice_filename: notice.txt
    notice_message: "Hello from playbook"
    notice_mode: "0644"

  tasks:
    - name: Create directory for notice
      ansible.builtin.file:
        path: "{{ notice_directory }}"
        state: directory
        mode: "0755"

    - name: Render notice file
      ansible.builtin.template:
        src: templates/notice.j2
        dest: "{{ notice_directory }}/{{ notice_filename }}"
        mode: "{{ notice_mode }}"
```

Template file `templates/notice.j2`:

```jinja2
{{ notice_message }}
```

At small scale, this playbook works. Once multiple teams want to reuse the logic, problems appear:

1. Directory-creation and template-rendering tasks get copy-pasted across playbooks.
2. Variable name `notice_directory` can collide with other roles or play variables.
3. There is no input contract: can someone pass `/etc` or a path containing `../`?
4. A user could pass file mode `0777`, which the author never intended to permit.
5. If `notice_message` is missing, failure may surface only when reaching the template task.
6. Testing and reviewing changes becomes hard to separate from multi-host orchestration logic.

Converting to a role solves **structure and reusability**; adding input validation solves the **role usage contract**. Both must be done together. Simply moving tasks into `roles/` without designing an interface still yields a role that is difficult to use and maintain.

## 3. Playbooks and Roles Have Different Responsibilities

| Component | Appropriate Responsibility | Example in Lesson |
| --- | --- | --- |
| **Playbook** | Select hosts, inventory, task ordering, environment | Target `lab` group, invoke `practice_notice` role |
| **Role** | Encapsulate one reusable behavior | Create directory and render notice |
| **Role defaults** | Default values users may customize | Filename `notice.txt`, mode `0644` |
| **Role argument specs** | Describe and validate types/required fields/choices | `practice_notice_message` required |
| **Role tasks** | Execution logic and business constraints | Validate path, then create file |
| **Role templates** | Jinja2 content rendered at runtime | `notice.j2` |
| **Inventory/vars** | Environment/host-specific configuration | Staging/production messages |
| **Tests** | Prove output and catch bad inputs | `assert`, `slurp`, negative tests |

A good role does not need hundreds of files. It needs only the directories relevant to the behavior it provides. This example omits handlers and static files because creating a text notice **requires no service restart**.

### Flow Diagram After Extraction

```mermaid
flowchart LR
    P["site.yml<br/>Select lab group"] --> I["include_role<br/>practice_notice"]
    D["defaults/main.yml"] --> V["Argument validation"]
    M["meta/argument_specs.yml"] --> V
    I --> V
    V --> A["assert<br/>Additional constraints"]
    A --> T["file + template<br/>Create output"]
    T --> Q["stat + slurp + assert<br/>Verify result"]
```

## 4. Prepare a Safe Practice Environment

**Suitable environment:** Linux or a POSIX system with `/tmp`, Python, and `ansible-core` installed; the user has write access to `/tmp`. This lab does not require `become: true`, connects to no real remote hosts, and needs no collections beyond `ansible.builtin`.

Check tools first:

```bash
ansible --version
ansible-playbook --version
python3 --version
```

The example uses **role argument validation**, supported by Ansible starting in `ansible-core 2.11`. If your runtime is older, upgrade inside a **new lab/venv/EE environment** following its own process rather than upgrading a production environment just to run the example.

`/tmp/ansible-role-lab/demo` is chosen to minimize risk to system files. On macOS/Linux, `/tmp` may differ in physical symlinks, yet lab logic still holds provided the account has permissions and no special system restrictions apply. This exercise **is not intended to run verbatim on a Windows control node**.

**Important security note:** `/tmp` is a system-wide shared area. In a shared lab, never place secrets in test files; use dedicated subdirectory names and appropriate permissions. For production, never use a `/tmp` regex as an organization-wide policy — define dedicated paths, ownership, SELinux contexts, and permissions.

## 5. Build the Original Playbook for a Baseline

Before refactoring, create the minimal baseline files:

```text
ansible-role-lab/
├── ansible.cfg
├── inventory.ini
├── original.yml
└── templates/
    └── notice.j2
```

File `inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

File `ansible.cfg`:

```ini
[defaults]
inventory = ./inventory.ini
roles_path = ./roles
interpreter_python = auto_silent
```

Save the playbook from section 2 as `original.yml` and the template as `templates/notice.j2`. Run from `ansible-role-lab/`:

```bash
ansible-playbook -i inventory.ini original.yml --syntax-check
ansible-playbook -i inventory.ini original.yml --list-hosts
ansible-playbook -i inventory.ini original.yml
```

After a normal run, inspect on the lab machine:

```bash
cat /tmp/ansible-role-lab/demo/notice.txt
```

Expected content:

```text
Hello from playbook
```

Re-run `original.yml` **without changing inputs**. Normally both directory creation and template rendering report `ok`, making no further edits. Record the baseline behavior before refactoring: path, content, mode, and `changed` status.

### Why Establish a Baseline?

When refactoring, we want to change **code organization** without unintentionally altering behavior. If the new role produces a different filename, changes permissions, or adds an extra newline, that is a discrepancy to explain. Comparing outputs is stronger verification than merely seeing the new playbook pass syntax checks.

## 6. Design the Role's Public Interface

Name the role `practice_notice` and use this prefix for **every public input**. Avoid generic names like `message`, `file`, or `path`, which collide easily with other roles or play variables.

| Public Variable | Expected Type | Required? | Meaning |
| --- | --- | --- | --- |
| `practice_notice_directory` | String | Yes | Target directory within lab scope |
| `practice_notice_message` | String | Yes | Notice text content |
| `practice_notice_filename` | String | No | File name; defaults to `notice.txt` |
| `practice_notice_mode` | String | No | File mode; defaults to `0644`, only `0644` or `0640` allowed |

We intentionally leave `practice_notice_directory` and `practice_notice_message` **without defaults**, forcing callers to **explicitly state** the intent and write target. Filename and mode carry reasonably safe lab defaults.

### Input Acceptance Contract

Beyond types and required fields, this lab enforces:

- Directory must match `/tmp/ansible-role-lab/<name-without-slashes>`.
- Subdirectory name contains only lowercase letters, digits, `_`, or `-`.
- Filename starts with a lowercase letter, followed by lowercase letters/digits/`_`/`-`, ending in `.txt`.
- Message after trimming leading/trailing whitespace must have at least one character.
- Message length must not exceed 200 characters.
- Mode may only be the string `"0644"` or `"0640"`.

This is a **sample policy for the lab role**, not a universal standard for all Ansible roles. What matters is having a **contract that can be checked automatically** and documented in the role.

## 7. Structure After Converting to a Role

Add the following files to the same project:

```text
ansible-role-lab/
├── ansible.cfg
├── inventory.ini
├── original.yml
├── site.yml
├── tests/
│   └── missing-message.yml
├── templates/
│   └── notice.j2                 # Old template, kept for baseline comparison
└── roles/
    └── practice_notice/
        ├── defaults/
        │   └── main.yml
        ├── meta/
        │   └── argument_specs.yml
        ├── tasks/
        │   └── main.yml
        └── templates/
            └── notice.j2
```

**Purpose of each location:**

- `tasks/main.yml`: default entry point of the role.
- `defaults/main.yml`: low-precedence default variables.
- `meta/argument_specs.yml`: declares the role's input schema.
- `templates/notice.j2`: resolved by `ansible.builtin.template` via **relative path inside the role**.
- `site.yml`: orchestrates hosts and passes inputs to the role.
- `tests/missing-message.yml`: tests the missing required input case.

`original.yml` and the old template stay in the lab only for comparison. After migration and review, a production project may remove obsolete playbooks/templates; this exercise does not require deleting them.

## 8. Extract Default Values into `defaults/main.yml`

File `roles/practice_notice/defaults/main.yml`:

```yaml
---
practice_notice_filename: "notice.txt"
practice_notice_mode: "0644"
```

Do not define `practice_notice_directory` or `practice_notice_message` here, because those two variables **must be supplied when invoking the role**.

### Why Use Defaults Instead of `vars/main.yml`?

Under Ansible precedence rules, **role defaults have low precedence** so inventories, plays, or role callers can customize them. A role's `vars/main.yml` has much higher precedence and is meant for internal constants rarely needing overrides.

For instance, if `practice_notice_mode` were placed in `roles/practice_notice/vars/main.yml`, users would have trouble overriding it to `0640` via `group_vars`. Putting it in defaults clearly signals: "this is a public option intended to be overridable."

### Data Type Note

In YAML, file permission modes should be quoted strings like `"0644"` rather than unquoted numbers. Unquoted modes can be parsed inconsistently as decimal or octal integers across parsers and modules. Validating the input as a string with explicit choices prevents subtle bugs.

## 9. Declare the Schema in `meta/argument_specs.yml`

File `roles/practice_notice/meta/argument_specs.yml`:

```yaml
---
argument_specs:
  main:
    short_description: Render a notice file inside the lab directory
    description:
      - Role creates a directory and notice file on the managed host.
      - Intended strictly within the scope enforced by tasks/main.yml.
    options:
      practice_notice_directory:
        type: str
        required: true
        description:
          - Target directory supplied by the caller.

      practice_notice_message:
        type: str
        required: true
        description:
          - Text content to write.

      practice_notice_filename:
        type: str
        default: notice.txt
        description:
          - Output filename, defaults to notice.txt.

      practice_notice_mode:
        type: str
        default: "0644"
        choices:
          - "0644"
          - "0640"
        description:
          - File permissions accepted for the lab.
```

**This implements role input validation** via **Role Argument Specification**. When a role is invoked through standard mechanisms like `roles:`, `ansible.builtin.import_role`, or `ansible.builtin.include_role`, Ansible validates the spec for entry point `main` before running the role's regular tasks.

Key fields:

| Key | Meaning |
| --- | --- |
| `argument_specs` | Map of entry points with schemas |
| `main` | Entry point corresponding to `tasks/main.yml` |
| `options` | Public inputs exposed by the role |
| `required: true` | Variable must be present per schema |
| `type: str` | Accepts/validates string type per validator rules |
| `default` | Documents default value in the interface; keep in sync with `defaults/main.yml` |
| `choices` | Restricts value to an allowed set |
| `description` | Explains usage in generated documentation |

**This mechanism requires sufficiently modern Ansible**, at least `ansible-core 2.11`. For roles with multiple entry points like `tasks/configure.yml` or `tasks/remove.yml`, you can add corresponding keys under `argument_specs` and pass `tasks_from` when invoking the role. This lab uses only `main`.

### Role Argument Specs Are Not an Absolute Security Validator

`type: str` checks can perform **type coercion** depending on the validator/Ansible runtime. Do not assume passing an integer will always be rejected. Nor can a spec determine on its own whether a filesystem path lies within an allowed area.

For business constraints such as path formatting, string length, or cross-variable relationships, add `ansible.builtin.assert`. Moreover, validating only a path string **does not replace filesystem ownership, symlink checks, permissions, and host security policies** when a role runs with privileges.

## 10. Enforce Business Constraints with `assert`

File `roles/practice_notice/tasks/main.yml` starts with a task **solely for input validation**:

```yaml
---
- name: Verify inputs are within allowed lab scope
  ansible.builtin.assert:
    that:
      - practice_notice_directory is match('^/tmp/ansible-role-lab/[a-z0-9_-]+$')
      - practice_notice_filename is match('^[a-z][a-z0-9_-]*[.]txt$')
      - (practice_notice_message | trim | length) > 0
      - (practice_notice_message | length) <= 200
    fail_msg: >-
      Invalid input: directory must be under
      /tmp/ansible-role-lab/<lab-name>, filename must be <name>.txt,
      and message must not be empty or exceed 200 characters.

- name: Create directory for notice
  ansible.builtin.file:
    path: "{{ practice_notice_directory }}"
    state: directory
    mode: "0755"

- name: Render notice file
  ansible.builtin.template:
    src: notice.j2
    dest: "{{ practice_notice_directory }}/{{ practice_notice_filename }}"
    mode: "{{ practice_notice_mode }}"
```

This is the **complete content of `tasks/main.yml`** for the sample role; it is not three disconnected snippets.

Why order matters:

1. When Ansible invokes the role, the **argument spec** validates required fields, types, and choices.
2. The `assert` task checks lab-specific constraints.
3. **Only after both validation checks pass** does the role create the directory and render the template.

If a user passes `practice_notice_directory: /etc`, the value is a string and passes the argument spec, yet **fails at `assert`** before `file` makes any change.

If a user passes `practice_notice_mode: "0777"`, it is outside `choices` and is rejected by role argument validation before reaching `assert`.

### Why Not Just Use `failed_when` on the File-Writing Task?

`failed_when` customizes how task failure is evaluated, but it can run **after the module has already executed**. For inputs that could cause out-of-scope side effects, it is far better to place **validation tasks ahead of** state-modifying operations. A production role may also combine play `pre_tasks`, least privilege, and runbook controls to reduce risk.

### Limitations of Regex in This Example

Regex validates that the **string** matches an allowed pattern; it does not prevent a pre-existing symlink under `/tmp/ansible-role-lab` from pointing elsewhere. On untrusted systems, use paths owned by an appropriate account, ownership controls, symlink checks, and unprivileged accounts unable to write outside their scope. The lab is safe because it does not use root and handles no sensitive data; do not copy this regex alone as a production security boundary.

## 11. Move the Template into the Role Directory

File `roles/practice_notice/templates/notice.j2`:

```jinja2
{{ practice_notice_message }}
```

Compared to the old template, we renamed `notice_message` to `practice_notice_message` to align with the designed interface.

Inside the role:

```yaml
- name: Render notice file
  ansible.builtin.template:
    src: notice.j2
    dest: "{{ practice_notice_directory }}/{{ practice_notice_filename }}"
    mode: "{{ practice_notice_mode }}"
```

When a task resides inside a role, Ansible automatically looks for `notice.j2` in the role's `templates/` directory; no playbook-relative path like `../templates/notice.j2` is needed. This keeps the role self-contained when called from different playbooks.

**Jinja2 note:** `{{ ... }}` interpolates input values. Never invoke `lookup('file', ...)` on an input-controlled path unless the role enforces strict source policies; lookups run on the controller and could read unintended files.

## 12. Refactored Playbook Handles Orchestration Only

File `site.yml` at the project root:

```yaml
---
- name: Use role to create input-validated notice
  hosts: lab
  gather_facts: false
  connection: local

  tasks:
    - name: Invoke role with explicit inputs
      ansible.builtin.include_role:
        name: practice_notice
      vars:
        practice_notice_directory: /tmp/ansible-role-lab/demo
        practice_notice_message: "Hello from playbook"

    - name: Read output file metadata
      ansible.builtin.stat:
        path: /tmp/ansible-role-lab/demo/notice.txt
      register: rendered_notice_stat
      when: not ansible_check_mode

    - name: Assert file exists with expected mode
      ansible.builtin.assert:
        that:
          - rendered_notice_stat.stat.exists
          - rendered_notice_stat.stat.isreg
          - rendered_notice_stat.stat.mode == "0644"
        fail_msg: "Notice file or permissions are incorrect"
      when: not ansible_check_mode

    - name: Read output file content
      ansible.builtin.slurp:
        src: /tmp/ansible-role-lab/demo/notice.txt
      register: rendered_notice_content
      when: not ansible_check_mode

    - name: Assert content matches baseline
      ansible.builtin.assert:
        that:
          - (rendered_notice_content.content | b64decode | trim) == "Hello from playbook"
      when: not ansible_check_mode
```

### Two Notable Points

- The `stat`/`slurp`/`assert` tasks after the role are **practice verification checks**, not mandatory inside a production playbook. In larger projects, move them into separate tests, Molecule scenarios, or integration test pipelines.
- File-reading tasks are **skipped when `ansible_check_mode` is true**, because `--check` on a non-existent directory only predicts creation without writing a file for `slurp` to read. Do not let a post-check fail during check mode on a fresh run and mislead learners into thinking the role itself is broken.

The role centralizes validation, while the playbook selects **hosts** and **inputs**. This establishes a deliberate boundary between orchestration and reusable content.

## 13. Check Syntax and Host Scope Before Running

From the `ansible-role-lab/` root:

```bash
ansible --version
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
```

Expectations:

- `--syntax-check` reports no playbook syntax errors.
- `--list-hosts` lists only `localhost` from group `lab`.
- The runtime resolves `practice_notice` via `roles_path` or project path.

**However, syntax-check is not full validation testing.** It does not verify `practice_notice_directory` is valid across all launch inputs, does not simulate file creation, and does not assert the rendered template matches expectations at runtime.

### If the Role Is Not Found

Check:

1. You are in the project root containing `ansible.cfg`.
2. Which config file `ansible --version` reports using.
3. `roles_path = ./roles` points to the directory holding `practice_notice`.
4. The name in `include_role: name: practice_notice` matches the folder name.
5. If running in EE/AWX, whether the project and role are mounted/packaged into the execution runtime.

You do not need to install a role into the global Ansible path just because it is a role; during development, `roles/` inside the repository is simple and tracked in Git.

## 14. Run in Check Mode, Then Run for Real

First run check mode:

```bash
ansible-playbook -i inventory.ini site.yml --check --diff
```

Expected result: argument validation and `assert` process the inputs, modules supporting check mode report changes *that would occur*, and no new file is created. Because post-check tasks have `not ansible_check_mode`, they are skipped during simulation.

Then run for real on localhost:

```bash
ansible-playbook -i inventory.ini site.yml
```

Expected output:

- Role argument validation succeeds.
- Role `assert` accepts directory, filename, message, and mode.
- Directory `/tmp/ansible-role-lab/demo` exists and `notice.txt` is created.
- `stat`/`slurp`/`assert` verification tasks pass.

Verify content with a shell command:

```bash
cat /tmp/ansible-role-lab/demo/notice.txt
```

Output:

```text
Hello from playbook
```

**Limitation of `--diff`:** template diff can display the entire changed file content. In this lab the content is non-sensitive; in production protect data with `diff: false`, `no_log: true`, or avoid saving diffs into CI artifacts if files contain secrets.

## 15. Verify Idempotence: Second Run

Leave input variables unchanged and re-run:

```bash
ansible-playbook -i inventory.ini site.yml
```

If nothing external modified the host or filesystem, `ansible.builtin.file` and `ansible.builtin.template` typically do not write anything again, so `PLAY RECAP` normally shows `changed=0`. The `stat`, `slurp`, and `assert` tasks only read/evaluate and make no state changes.

**This is a basic idempotence check, not absolute proof**:

- If another process altered file content or mode between runs, the role will rewrite the file and report `changed`; that is expected remediation toward desired state.
- If a new input changes the message, the file must update and report `changed`.
- Tasks using `changed_when` or non-idempotent commands in real roles can behave differently.
- Role idempotence does not automatically guarantee correct content; postcondition assertions are still needed.

Idempotence checks in CI can compare changed counts automatically or use Molecule `idempotence`. Even so, **a Molecule test is meaningful only when `verify` also checks correct state**, not just expecting `changed=0`.

## 16. Negative Test 1: Missing Required Input

Create `tests/missing-message.yml`:

```yaml
---
- name: Verify role rejects missing input
  hosts: lab
  gather_facts: false
  connection: local

  tasks:
    - name: Invoke role intentionally omitting message
      ansible.builtin.include_role:
        name: practice_notice
      vars:
        practice_notice_directory: /tmp/ansible-role-lab/negative
```

Run in the **lab**:

```bash
ansible-playbook -i inventory.ini tests/missing-message.yml
```

**Expected result is FAIL**, because `practice_notice_message` is declared `required: true` with no value in role defaults or the invocation. On Ansible versions supporting role argument validation, the failure occurs during argument validation, **before directory-creation and file-rendering tasks**.

Important testing notes:

- A negative test **passes its test objective** when Ansible returns the expected error.
- In the shell/CI, the command still returns a **non-zero exit code**. When automating negative tests, capture and assert the expected failure message rather than "ignoring all errors."
- `--syntax-check` can pass despite missing runtime values; never substitute syntax-check for negative tests.

### If the Required Error Does Not Appear

First check whether another source unintentionally defined `practice_notice_message`: `group_vars`, `host_vars`, play vars, extra vars, or defaults added elsewhere. Role argument validation inspects the **effective value**, not just `site.yml`. A value supplied via `-e` satisfies `required`.

## 17. Negative Test 2: Mode Outside `choices`

`site.yml` already supplies a valid message. Now pass an extra var with a disallowed mode:

```bash
ansible-playbook -i inventory.ini site.yml \
  -e '{"practice_notice_mode":"0777"}'
```

**Expected result:** argument validation fails because `"0777"` is not in `choices: ["0644", "0640"]`. The role does not reach file-updating tasks.

Why does the extra var take effect? Under variable precedence, `--extra-vars` has high priority and overrides `practice_notice_mode: "0644"` from role defaults. That is also why validation must check the **role's effective values**, not merely inspect the defaults file.

Never treat overriding production config via `-e` as harmless. It can change SSH users, inventory vars, file paths, and values affecting many hosts; always scope environments and control extra var sources.

## 18. Negative Test 3: Out-of-Scope Path

Test an input with a valid type that is **disallowed by lab policy**:

```bash
ansible-playbook -i inventory.ini site.yml \
  -e '{"practice_notice_directory":"/etc"}'
```

**Expected result:** the argument spec accepts the string; `ansible.builtin.assert` in `tasks/main.yml` evaluates the regex and returns **FAILED** before creating or modifying any files.

This illustrates the two distinct validation layers:

| Input Error | Caught By |
| --- | --- |
| Missing `practice_notice_message` | `meta/argument_specs.yml` → `required` |
| `practice_notice_mode: "0777"` | `meta/argument_specs.yml` → `choices` |
| `practice_notice_directory: /etc` | `ansible.builtin.assert` → path scope regex |
| `practice_notice_filename: ../../bad.txt` | `ansible.builtin.assert` → filename regex |
| `practice_notice_message: ""` | `ansible.builtin.assert` → length after trim |

For an invalid filename:

```bash
ansible-playbook -i inventory.ini site.yml \
  -e '{"practice_notice_filename":"../../bad.txt"}'
```

For an empty message:

```bash
ansible-playbook -i inventory.ini site.yml \
  -e '{"practice_notice_message":""}'
```

These tests must also fail before any file-writing task runs. Check `PLAY RECAP` and task order: neither `Create directory` nor `Render notice` should have changed state when rejected by a validator.

## 19. Distinguishing "Required," "Right Type," and "Semantically Valid"

A variable may be:

- **Defined** yet an empty string.
- **Typed as a string** yet pointing outside allowed paths.
- **Assigned a valid mode** yet violating another application policy.
- **A properly typed list** yet empty when business logic needs at least one item.
- **Valid at check time** yet the target environment changes before the write task runs.

Therefore:

1. **`required`** verifies presence per specification.
2. **`type`** checks/coerces types per the argument validator.
3. **`choices`** constrains values to an allowed set.
4. **`assert`** enforces business rules, relationships, and specific value constraints.
5. **Post-execution checks** confirm the resulting resource is actually correct.

Do not use `debug` to print a password value just to "check whether the role received the input." For secrets, use `assert` to check existence, minimum length, or expected format without revealing the value; set `no_log: true` whenever a task might handle sensitive data.

## 20. Ways to Invoke a Role: `roles`, `import_role`, and `include_role`

Ansible supports multiple ways to invoke roles. For study:

### Option 1 — `roles:` in the Play

```yaml
---
- name: Configure notice via static role in play
  hosts: lab
  gather_facts: false
  roles:
    - role: practice_notice
      vars:
        practice_notice_directory: /tmp/ansible-role-lab/from_roles
        practice_notice_message: "Called via roles"
```

Concise when the role is the main component of the play, running before normal `tasks` (after `pre_tasks`).

### Option 2 — `ansible.builtin.import_role`

```yaml
- name: Import role explicitly by name
  ansible.builtin.import_role:
    name: practice_notice
  vars:
    practice_notice_directory: /tmp/ansible-role-lab/from_import
    practice_notice_message: "Called via import_role"
```

Import is **static**: role tasks are processed at parse time, useful for static ordering and tag behavior. However, exposing role variables/handlers can depend on Ansible version and public/private options. Do not assume import and include share identical scoping.

### Option 3 — `ansible.builtin.include_role`

```yaml
- name: Dynamically include role
  ansible.builtin.include_role:
    name: practice_notice
  vars:
    practice_notice_directory: /tmp/ansible-role-lab/from_include
    practice_notice_message: "Called via include_role"
```

Include is **dynamic**: suitable when runtime logic decides whether to run the role, or when looping over a role with different inputs. Details of tags, conditionals, variable exposure, and handler scope differ from import; consult official docs for complex usage.

**All three mechanisms** trigger role argument validation when `meta/argument_specs.yml` is present and supported by Ansible. In this lesson we use `include_role` so validation sits cleanly alongside an invocation with explicit inputs.

## 21. Variables Passed to Roles and Precedence

In the lab, `practice_notice_filename` and `practice_notice_mode` live in role defaults; the caller can override them:

```yaml
- name: Call role with another allowed mode
  ansible.builtin.include_role:
    name: practice_notice
  vars:
    practice_notice_directory: /tmp/ansible-role-lab/restricted
    practice_notice_message: "Restricted read access content"
    practice_notice_filename: restricted.txt
    practice_notice_mode: "0640"
```

In production playbooks, a common design puts defaults in the role, environment differences in `group_vars`/`host_vars`, and invocation-specific overrides when calling the role. Still, **extra vars `-e` have very high precedence** and can override inputs you thought were fixed inside the playbook.

Do not define the same public input in `vars/main.yml` and then try to "override" it in group vars. Role vars have higher precedence and surprise consumers. Use:

- **`defaults/main.yml`**: configurable inputs with defaults.
- **`meta/argument_specs.yml`**: schema and contract documentation.
- **`tasks/main.yml`**: assertions on values and relationships.
- **`vars/main.yml`** (when needed): internal constants callers are not meant to override.

Prefixing names like `practice_notice_*` lowers collision risk, yet **prefixes do not prevent overrides**. Overriding is a core part of Ansible variable mechanics that must be designed for and tested.

## 22. Roles with Lists or Complex Input Structures

As roles grow, they may accept lists of users, ports, mount points, or config dictionaries. Role argument specs also support `list`, `dict`, and `elements`. **Schema-only example for a different role**:

```yaml
---
argument_specs:
  main:
    short_description: Example role with structured inputs
    options:
      app_listen_ports:
        type: list
        elements: int
        required: true
      app_settings:
        type: dict
        options:
          environment:
            type: str
            choices:
              - staging
              - production
            required: true
```

**Do not copy this over** `practice_notice/meta/argument_specs.yml`, because `practice_notice` has neither `app_listen_ports` nor `app_settings`. It illustrates how the contract scales when a role manages structured inputs.

For requirements such as "ports must be unique," "ports must be in 1–65535," "debug must be off in production," or "two fields must appear together," add `assert`/custom validation. Checking `type: list` with `elements: int` **does not enforce port range constraints**.

### Choosing When to Add Extra Entry Points

Complex roles may provide `tasks/install.yml`, `tasks/configure.yml`, or `tasks/remove.yml` with separate argument specs per entry point. Do not split into many entry points merely because a role has many tasks; doing so increases the surface area of interfaces to maintain. When using `tasks_from`, the key in `argument_specs` must match, and each entry point must be tested.

## 23. Migrating Handlers, Files, and Dependencies for Larger Roles

The lab example needs no handlers. When the original playbook has service-restart handlers, a full conversion typically maps:

| From Old Playbook | Location in New Role |
| --- | --- |
| Application config tasks | `roles/<role>/tasks/main.yml` or included files |
| Configurable variables | `roles/<role>/defaults/main.yml` |
| Internal variables | `roles/<role>/vars/main.yml` |
| Templates | `roles/<role>/templates/` |
| Static files | `roles/<role>/files/` |
| Handlers | `roles/<role>/handlers/main.yml` |
| Role dependencies | `roles/<role>/meta/main.yml` when appropriate |
| Input schema | `roles/<role>/meta/argument_specs.yml` |

Illustrative handler for a Linux role managing a systemd service:

```yaml
# roles/example_service/handlers/main.yml
---
- name: Restart example service
  ansible.builtin.service:
    name: example-service
    state: restarted
```

A template task can use `notify: Restart example service` to restart only when config actually changed. **Do not add this handler to `practice_notice`**: this lab only creates text files and installs no `example-service`.

When a role truly manages services, input validation must be stricter: package/service names, config paths, ports, credentials, restart policy, and OS compatibility must all be tested. Moving code into a role **does not automatically make modules idempotent or safe**.

## 24. Using Git and Pull Requests to Review the Refactor

A pull request migrating a playbook to a role should show reviewers **two categories of change**:

1. **Code organization**: tasks/templates moved into a role; expected output behavior remains identical.
2. **Input contract**: new variable names, required/defaults/choices, and any previously accepted values that are now rejected.

PR checklist:

- Are the role name and variable prefix clear?
- Were any inputs formerly in play vars accidentally omitted when calling the role?
- Does the template preserve exact content, trailing newlines, ownership, and mode?
- Does validation genuinely run **before** state-changing tasks?
- Do negative tests verify missing required fields, invalid choices, and invalid paths?
- Does check mode run cleanly, and do post-check tasks handle check mode properly?
- Does the role rely on variables/secrets from inventory, AWX, or CI outside declared inputs?
- Is there an upgrade path for playbooks still passing old variable names?
- Can we revert to the prior commit if a regression appears on staging?

Do not treat `git diff --check` or `--syntax-check` as sufficient proof of functional equivalence. Compare **outputs of the old playbook and the new role**, test invalid inputs, and verify idempotent behavior.

## 25. Testing the Role in CI and Molecule

For a small role, a layered pipeline can look like:

```mermaid
flowchart LR
    A["PR: playbook → role"] --> B["YAML lint / syntax"]
    B --> C["Valid input<br/>localhost smoke"]
    C --> D["Invalid input<br/>negative tests"]
    D --> E["Idempotence<br/>re-run"]
    E --> F["Review + staging"]
```

### Verification Layers

| Check | Goal | Not Yet Guaranteed |
| --- | --- | --- |
| YAML lint | Valid syntax and style rules | Role produces right output |
| `--syntax-check` | Basic playbook/role parsing | Schema/regex valid across all runtime values |
| Valid input test | Role creates right file/mode, assertions pass | Compatibility across all OSes/platforms |
| Negative test | Bad input rejected before side effects | No unintended attack paths remain |
| Idempotence | Re-run with same input causes no extra changes | Final values meet business semantics |
| Staging/integration | Behavior in representative environment | Zero production differences remaining |

For complex roles, create a **Molecule scenario** with `converge.yml` invoking the role with valid inputs, `verify.yml` checking files/services, and dedicated scenarios testing bad inputs. Use test variables/credentials, never production secrets as test data.

### Note on Negative Tests in CI

Because a negative test command **intentionally exits non-zero**, the pipeline must verify the expected failure. For instance, a test runner can assert the error mentions `practice_notice_message` and no file was modified beforehand. **Do not treat every non-zero exit code as PASS**: connection failures, missing roles, or syntax errors also exit non-zero without proving the validator works.

## 26. Adding Safety Controls Before Using the Role Across Many Machines

In the lab, `localhost` is relatively safe because you control the paths and do not use `become`. On real infrastructure, a role capable of writing files may require:

- **Proper scope:** accurate inventory group, environment, and `--limit`.
- **Least privilege:** do not enable `become: true` if the role does not need it.
- **Managed paths:** write only to application/OS-owned directories with explicit owner/group and mode.
- **Secrets:** if templates hold passwords/tokens, use Ansible Vault or a secret manager; set `no_log: true` and `diff: false` on sensitive tasks.
- **Version control:** pin/review role and collection versions in the repo or EE.
- **Change verification:** `--syntax-check`, `--list-hosts`, `--check --diff` where appropriate, canary testing, health checks, and rollback.
- **Audit:** Git commit, PR, approver, AWX Job ID, inventory/host coverage, and post-deploy results.

### Role of Ansible Vault

Vault **encrypts sensitive data at rest** and can supply inputs to a role. However:

- The role must never print secrets via `debug` or failure messages.
- `meta/argument_specs.yml` describes input names/types and **never holds real passwords**.
- `no_log: true` reduces secret leaks in output, yet does not replace filesystem permissions, CI artifact hygiene, or secret managers.
- If a Vault password is compromised, `ansible-vault rekey` only changes the file encryption key; actual database/API secrets still need separate rotation if exposed.

The lab does not use Vault because its inputs are non-sensitive text. Never pass real secrets into `practice_notice_message`, because the template writes the message with mode `0644` by default.

## 27. Common Errors When Converting a Playbook into a Role

| Error or Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `role 'practice_notice' was not found` | Wrong `roles_path`, folder name, or runtime | Check config path, project mount, and `roles/` layout |
| `practice_notice_message is undefined` | Missing variable or old name `notice_message` used | Pass right input under `include_role.vars` |
| Validation does not catch missing input | Missing/misplaced `meta/argument_specs.yml`, older Ansible, or variable defined elsewhere | Check Ansible version, file placement, and effective value |
| Mode `0777` still accepted | Wrong `choices` or specs not loaded | Inspect `main` spec and test on target runtime |
| Role fails path check with unexpected value | Extra vars, inventory, or play vars overrode it | Check precedence and launch inputs without printing secrets |
| `notice.j2` not found | Template not moved to `roles/practice_notice/templates/` | Verify `src` path relative to role |
| `--check` fails when `slurp` reads new file | Check mode does not create the file | Skip post-checks in check mode; test real run in lab |
| File exists with wrong mode | Unquoted mode, umask, or host permissions | Use quoted `mode: "0644"` and verify `stat.mode` |
| Second run still reports `changed` | Non-deterministic input, changing template, or external modification | Inspect diff and changed task; do not blindly suppress `changed_when` |
| Role works on laptop but fails in AWX | EE missing role, different config/path, or different variables | Verify Project revision, EE image, and Job ID |
| `include_role` skips tasks with tags | Tag behavior differs from import; validation may carry `always` tag | Check `--list-tags`/docs and test in real execution context |
| Role cannot write to `/tmp` | Permissions, symlink, sandbox policy, or different OS | Inspect permissions and pick an authorized lab path; do not turn on sudo blindly |

### Ordered Debugging Steps

1. **Role not found:** verify directory layout, `roles_path`, and Ansible version first.
2. **Variable undefined:** check variable source and prefix, then `meta/argument_specs.yml`.
3. **Validator rejects input:** distinguish `required/type/choices` from `assert`.
4. **Template fails:** inspect Jinja2 variables, source file, target permissions, and path.
5. **Post-check fails:** compare actual file on disk against baseline content and mode.
6. **CI differs from laptop:** check runtime/EE, inventory, extra vars, commit, and plugin versions.

## 28. Advanced Exercises

### Exercise A — Add `practice_notice_enabled` Input

Add a boolean variable `practice_notice_enabled` defaulting to `true`. When `false`, the role still validates required inputs per policy without creating or updating files.

**Hint:** add `type: bool` in argument specs, `practice_notice_enabled: true` in defaults, and `when: practice_notice_enabled | bool` on state-changing tasks. Re-examine `required`: if callers expect "when disabled, no message is needed," that is a **conditional** contract, so do not leave `required: true` assuming validation will magically skip it.

### Exercise B — Test Another Valid Mode

Invoke the role with:

```yaml
practice_notice_directory: /tmp/ansible-role-lab/restricted
practice_notice_message: "Access-restricted notice"
practice_notice_filename: restricted.txt
practice_notice_mode: "0640"
```

**Requirement:** the role passes, file content matches, and `stat.mode == '0640'`. Re-running with unchanged inputs produces no unexpected changes. Discuss why a schema-valid file mode can still be too permissive for secret material.

### Exercise C — Add Filename Length Constraint

The current regex allows very long filenames. Cap total filename length and test two cases: a valid name and an over-limit name.

**Hint:** add `practice_notice_filename | length <= 64` to `assert` or a dedicated check. Note that actual filename length limits depend on the filesystem; do not treat `64` as a universal standard.

### Exercise D — Supply Variables from `group_vars`

Instead of passing all inputs in `site.yml`, place the message and directory into `group_vars/lab.yml` and call the role.

**Question:** when an operator passes `-e '{"practice_notice_message":"override"}'`, which content gets rendered into the file?

**Answer hint:** extra vars have very high precedence, so the effective message is `override`. Avoid repeatedly editing `group_vars` if a launcher/AWX job is still injecting overriding extra vars.

### Exercise E — Package the Role into a Collection

A team wants to distribute this role across multiple repositories. Sketch the collection `acme.infrastructure` containing the `practice_notice` role.

**Hint:** once packaged as a collection, callers can reference FQCN `acme.infrastructure.practice_notice`. Ensure the collection artifact includes the role's tasks/defaults/meta/templates and appropriate Ansible version requirements. Collection distribution is a next step, not required to complete the standalone lab.

## 29. Self-Check Questions

**1.** Why is moving tasks into `roles/practice_notice/tasks/main.yml` insufficient to consider a role's interface well designed?

**Answer:** Because it still lacks an input contract, defaults, required/type/choices validation, and business constraints. The role could still pick up implicit playbook variables or misbehave when callers pass invalid values.

**2.** How do `defaults/main.yml` and `meta/argument_specs.yml` differ?

**Answer:** Defaults provide low-precedence default values; argument specs document and validate role inputs. They complement each other without replacing postcondition verification.

**3.** Why isn't `practice_notice_directory: /etc` rejected immediately by the argument spec?

**Answer:** It is a string, matching the declared type. Path-restriction policy belongs to the `assert` layer, which checks value semantics rather than only data type.

**4.** Why can testing `practice_notice_mode: "0777"` fail earlier than attempting template rendering?

**Answer:** It violates `choices` in the schema; when the validator is active, failure occurs before resource-creating tasks run.

**5.** What are the respective roles of `--syntax-check`, `--check`, and a real run?

**Answer:** Syntax-check verifies structure; check mode predicts changes for supported modules; a real run in lab/staging paired with postconditions proves the file was created properly.

**6.** Why isn't `changed=0` on the second run sufficient proof that a role is correct?

**Answer:** An incorrect yet stable configuration can also report no changes; you must still verify content, mode, path, and business requirements.

**7.** Why shouldn't `vars/main.yml` hold inputs that users are allowed to change?

**Answer:** Role vars have high precedence and can unexpectedly override inventory configuration; defaults fit public customizable inputs better.

**8.** If invoking a role in AWX fails with role not found, what should you check?

**Answer:** The actual job's repository/Project revision, EE/runtime, and role path/collection dependencies, not only Python/Ansible on your laptop.

## 30. Practice Completion Checklist

- [ ] Original playbook saved with baseline for file, content, mode, and `changed` status.
- [ ] `practice_notice` role has clear naming and variable prefixes.
- [ ] `tasks/main.yml` contains only reusable behavior and related input validation.
- [ ] `defaults/main.yml` provides defaults only for optional inputs.
- [ ] `meta/argument_specs.yml` defines entry point `main` and accurate options.
- [ ] Both required inputs are marked `required: true` and not shadowed by defaults.
- [ ] `practice_notice_mode` defines `choices`, verified by a negative test.
- [ ] Regex and message length checks run **before** directory-creation and template-rendering tasks.
- [ ] Template resides at `roles/practice_notice/templates/notice.j2`.
- [ ] `site.yml` targets the right `lab` group and invokes the role with explicit inputs.
- [ ] `--syntax-check` and `--list-hosts` pass.
- [ ] `--check --diff` is used with awareness of its limitations and without leaking secrets.
- [ ] Real run creates the file with expected content, permissions, and path.
- [ ] Second run makes no changes when inputs and state are steady.
- [ ] Missing required field, invalid mode, invalid directory, invalid filename, and empty message are all rejected.
- [ ] No invalid-input test writes files before validation completes.
- [ ] Variable precedence, tags, EE/AWX runtime, and compatibility have been considered.
- [ ] No production secrets, no root account, and no targeting production machines.
- [ ] PR or notes created documenting interface changes relative to the old playbook.

## Key Takeaways

- **Playbooks choose where and in what order things run; roles encapsulate reusable behavior.**
- **Role defaults define optional values; argument specs define the contract; `assert` enforces business rules.**
- **Validation must happen before writing changes**, especially when inputs affect paths, permissions, and resources.
- **Input validation is only the first step**: postcondition tests and repeatable runs with zero unexpected changes are also required.
- **Clear variable prefixes, FQCNs for modules, and standard role paths** reduce collisions and improve maintainability.
- **Execution runtime matters**: a role in Git may differ from the roles/collections loaded by an EE or AWX; always verify the target runtime when deploying.
- **A successful refactor preserves correct behavior and makes the interface safer**, rather than merely moving files around.

### References

- [Ansible — Roles](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html): role layout, defaults, tasks, handlers, arguments, and reuse.
- [Ansible — Role argument specification](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html#role-argument-validation): `meta/argument_specs.yml`, validation, and entry points.
- [Ansible — ansible.builtin.validate_argument_spec](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/validate_argument_spec_module.html): types, parameter checks, and validation mechanics.
- [Ansible — ansible.builtin.assert](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): verifying business conditions.
- [Ansible — ansible.builtin.include_role](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_role_module.html): dynamic role inclusion.
- [Ansible — ansible.builtin.import_role](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/import_role_module.html): static role import.
- [Ansible — ansible.builtin.template](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): Jinja2 templates, check/diff mode, file permissions.
- [Ansible — ansible.builtin.stat](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html): verifying file/mode.
- [Ansible — ansible.builtin.slurp](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/slurp_module.html): reading file contents for comparison.
- [Ansible — Variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): defaults, role vars, task vars, and extra vars.
- [Ansible — Check and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): change simulation and limits.
- [Ansible — Molecule test a role](https://docs.ansible.com/projects/molecule/getting-started-roles/): testing roles with scenarios, converge, verify, and idempotence.

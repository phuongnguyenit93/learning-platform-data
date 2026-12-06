# Composing Playbooks with `import_playbook` in Ansible

## 1. Why Compose Multiple Playbooks?

When managing infrastructure with Ansible, a workflow often consists of multiple stages: checking initial conditions, preparing the operating system, configuring services, deploying applications, and verifying results. Stuffing everything into a single `site.yml` file makes the playbook long, difficult to review, and hard to reuse across environments. Conversely, running individual files manually makes it easy to get the order wrong or miss a step.

`ansible.builtin.import_playbook` allows you to create an **orchestration playbook** (entry point) by combining smaller playbooks in their declared order. Each sub-playbook still declares its own *plays*, including `hosts`, `become`, `vars`, `tasks`, and `roles` as needed. This is reuse at the **playbook level**, suited for organizing an operational workflow across multiple machine groups.

After this lesson, you will be able to:

- Write a main playbook to sequentially call multiple sub-playbooks.
- Distinguish static import at the playbook level from imports/includes at the task level.
- Pass variables, attach tags, and control inventory scope when running composed playbooks.
- Inspect structure, preview change scope, and resolve common import errors.

> **Core Principle:** `import_playbook` is processed by Ansible **when parsing the playbook, before running any tasks**. It must sit at the **top level** of the play list, never inside `tasks`, `handlers`, or a `block` of a play.

## 2. Syntax and Valid Placement

The recommended syntax is the fully qualified collection name (FQCN) `ansible.builtin.import_playbook`:

```yaml
# site.yml
---
- name: Prepare servers
  ansible.builtin.import_playbook: prepare.yml

- name: Configure services
  ansible.builtin.import_playbook: configure.yml

- name: Verify configuration
  ansible.builtin.import_playbook: verify.yml
```

Ansible reads `site.yml`, loads the contents of `prepare.yml`, `configure.yml`, and `verify.yml` into the execution plan, and runs their plays in that order. A sub-playbook can contain one or more plays. If `prepare.yml` has two plays, both execute before moving on to the plays in `configure.yml`.

The imported file is a **complete playbook**, meaning it has a list of plays at the root level:

```yaml
# prepare.yml
---
- name: Check connectivity to application group
  hosts: app
  gather_facts: false

  tasks:
    - name: Verify Ansible can execute tasks
      ansible.builtin.ping:
```

Do not place `import_playbook` inside a play:

```yaml
# WRONG: import_playbook is not a task
---
- name: Configure app group
  hosts: app
  tasks:
    - name: Import a playbook at the task level
      ansible.builtin.import_playbook: configure.yml
```

If you need to reuse **tasks** inside `tasks:`, use `ansible.builtin.import_tasks` (static) or `ansible.builtin.include_tasks` (dynamic). If you need to reuse a **role**, use `ansible.builtin.import_role` or `ansible.builtin.include_role`. There is no dynamic `include_playbook` equivalent to `import_playbook`.

## 3. Complete Example: Prepare → Deploy → Verify

This example simulates an application release deployment. It uses `localhost` so you can practice without real servers; `set_fact` only stores a value for the current run and **does not install or modify any service**. In a real system, replace the simulated steps with installation roles, configuration templates, and health checks.

### 3.1. Directory Structure

```text
ansible-demo/
├── inventory.ini
├── site.yml
├── 10_prepare.yml
├── 20_deploy.yml
└── 30_verify.yml
```

`inventory.ini`:

```ini
[app]
localhost ansible_connection=local
```

`site.yml` is the entry point invoked by operators or CI/CD pipelines:

```yaml
---
- name: Phase 1 - Prepare
  ansible.builtin.import_playbook: 10_prepare.yml

- name: Phase 2 - Deploy release
  ansible.builtin.import_playbook: 20_deploy.yml
  vars:
    demo_release: "v1.2.3"

- name: Phase 3 - Verify release
  ansible.builtin.import_playbook: 30_verify.yml
  vars:
    expected_release: "v1.2.3"
```

Files are referenced by relative paths from the playbook containing the import statement. With this layout, all files sit alongside `site.yml`.

### 3.2. Preparation Playbook

`10_prepare.yml`:

```yaml
---
- name: Pre-deployment environment checks
  hosts: app
  gather_facts: false

  tasks:
    - name: Confirm target host belongs to app group
      ansible.builtin.assert:
        that:
          - inventory_hostname in groups['app']
        fail_msg: "Target host is not declared in the app group"

    - name: Announce workflow start
      ansible.builtin.debug:
        msg: "Starting deployment on {{ inventory_hostname }}"
```

In a real project, preparation steps can check the operating system, disk space, package repository connectivity, or required variables. Use concrete checks appropriate to your environment rather than printing messages alone.

### 3.3. Deployment Playbook

`20_deploy.yml`:

```yaml
---
- name: Record simulated deployment release
  hosts: app
  gather_facts: false

  tasks:
    - name: Validate passed release variable
      ansible.builtin.assert:
        that:
          - demo_release is defined
          - demo_release | default('') | length > 0
        fail_msg: "demo_release variable must be provided"

    - name: Simulate deployment result per host
      ansible.builtin.set_fact:
        deployed_release: "{{ demo_release }}"

    - name: Display recorded release
      ansible.builtin.debug:
        msg: "Recorded {{ deployed_release }} on {{ inventory_hostname }}"
```

The `demo_release` variable gets its value from `vars` on the import statement in `site.yml`. `set_fact` creates a host-scoped variable. Within the same `site.yml` run, a subsequent play targeting that host can read this variable back. Do not rely on `set_fact` to persist state across independent runs unless you have explicitly configured fact caching.

### 3.4. Verification Playbook

`30_verify.yml`:

```yaml
---
- name: Verify release after simulated deployment
  hosts: app
  gather_facts: false

  tasks:
    - name: Compare deployed release against expectation
      ansible.builtin.assert:
        that:
          - deployed_release | default('') == expected_release
        success_msg: "Release matches: {{ expected_release }}"
        fail_msg: "Expected release {{ expected_release }} was not deployed"
```

Run the full workflow from the `ansible-demo` directory:

```bash
ansible-playbook -i inventory.ini site.yml
```

When all steps succeed, Ansible sequentially displays the *Pre-deployment environment checks*, *Record simulated deployment release*, and *Verify release* plays. The final `assert` passes because `deployed_release` equals `v1.2.3`. If you omit the deployment phase or change `expected_release` to another value, verification fails; that is the intended behavior of the example.

### 3.5. Visualizing Execution Order

```mermaid
flowchart TD
    A["site.yml: entry point"] --> B["Import 10_prepare.yml"]
    B --> C["Play: check app"]
    C --> D["Import 20_deploy.yml"]
    D --> E["Play: record deployed_release"]
    E --> F["Import 30_verify.yml"]
    F --> G["Play: compare with expected_release"]
```

The **Import** boxes represent structures assembled by Ansible prior to execution; they are not tasks running on remote hosts. The order of *plays* is preserved, though within a single play Ansible can still execute tasks across multiple hosts according to its configured strategy and fork count.

## 4. Understanding Configuration Scope When Composing Playbooks

| Component | Where Is It Placed? | Meaning |
| --- | --- | --- |
| `ansible.builtin.import_playbook` | Top-level list in `site.yml` or another playbook | Specifies the playbook file to statically merge and the merge order. |
| `hosts` | Inside each play of the sub-playbook | Determines which machine group receives that play's tasks. |
| `gather_facts`, `become`, `serial`, `strategy` | Inside each play | Controls execution behavior for that respective play. |
| `tasks`, `roles`, `handlers` | Inside each play | Describes the work performed on hosts. |
| `vars` on the import statement | At the same level as `ansible.builtin.import_playbook` | Passes variables to the imported plays. |
| `tags` on the import statement | At the same level as `ansible.builtin.import_playbook` | Attaches inherited tags to the imported tasks. |

**Multi-host-group example:**

```yaml
# site.yml
---
- ansible.builtin.import_playbook: database.yml
- ansible.builtin.import_playbook: application.yml
- ansible.builtin.import_playbook: smoke_test.yml
```

`database.yml` can define `hosts: db`, `application.yml` can define `hosts: app`, and `smoke_test.yml` can run from a test host or the controller. `site.yml` does not need (and should not try to force) a single `hosts` across all three playbooks; target host scope belongs to each play.

A host that fails or becomes unreachable may be dropped from subsequent tasks/plays per Ansible's error-handling mechanics. `import_playbook` only composes order; **it does not automatically create atomic transactions, rollbacks, application readiness waits, or continue-on-error policies**. Those requirements must be designed using appropriate tasks/roles (`assert`, `wait_for`, `block`/`rescue`, health checks, etc.).

## 5. Passing Variables and Selecting Imported Files

### 5.1. Passing Variables via `vars`

```yaml
---
- name: Install staging application
  ansible.builtin.import_playbook: deploy.yml
  vars:
    target_environment: staging
    release_version: "2026.12.1"

- name: Install production application
  ansible.builtin.import_playbook: deploy.yml
  vars:
    target_environment: production
    release_version: "2026.12.1"
```

In `deploy.yml`, play tasks can access `{{ target_environment }}` and `{{ release_version }}`. Verify `hosts`, conditionals, and idempotency before applying this pattern to two real environments: importing twice means Ansible has two play runs to execute, not an automatic environment switch. Variables can also live in inventory, `group_vars`, `host_vars`, or be passed with `-e`; when combining multiple variable sources, account for Ansible's **variable precedence**.

### 5.2. Using Jinja2 in the Import Path

An import path can contain variables **already known when Ansible parses the playbook**:

```yaml
---
- name: Select verification playbook from input parameter
  ansible.builtin.import_playbook: "{{ verification_playbook }}"
```

```bash
ansible-playbook -i inventory.ini entry.yml \
  -e verification_playbook=verify_linux.yml
```

Variables used in the path can also be set in `vars` on the import statement itself. The decisive point is that the variable must be available **before any task starts running**. You cannot construct the import filename via `register`, `set_fact`, or newly gathered host facts in an earlier task and expect `import_playbook` to switch files at runtime. Per-host inventory variables are likewise unsuitable for choosing a file in a static import.

In pipelines, restrict allowed filenames (or map a choice like `linux`/`windows` to fixed paths) to avoid accidentally importing unapproved playbooks outside the workflow.

### 5.3. `when` Conditions Do Not Make Imports Dynamic

Ansible supports `when` on an import statement. That condition is **inherited by the tasks inside the imported content**; the import operation itself is still parsed statically. Consequently, `when: false` does not let you skip over a missing file or a syntax error inside the sub-playbook.

If you need to select work branches based on per-host runtime results, organize branching at the **task level** using `include_tasks`/`include_role`, or express conditions on the actual tasks/plays. Do not expect an `import_playbook` statement to run inside a `loop` to select multiple files at execution time.

## 6. Tags, Host Limits, and Inspecting the Execution Plan

Attach tags on import lines to categorize stages:

```yaml
---
- name: Prepare
  ansible.builtin.import_playbook: 10_prepare.yml
  tags:
    - prepare

- name: Deploy
  ansible.builtin.import_playbook: 20_deploy.yml
  vars:
    demo_release: "v1.2.3"
  tags:
    - deploy

- name: Verify
  ansible.builtin.import_playbook: 30_verify.yml
  vars:
    expected_release: "v1.2.3"
  tags:
    - verify
```

Tag filtering commands:

```bash
ansible-playbook -i inventory.ini site.yml --tags prepare
ansible-playbook -i inventory.ini site.yml --skip-tags verify
```

Tags set on the import statement propagate into the tasks of the sub-playbook; tasks can also carry their own tags. **Watch out for cross-phase dependencies:** with the `set_fact` example in section 3, running `--tags verify` alone will lack `deployed_release` and the check will fail. In real applications, the verify phase should inspect actual machine state so it can run standalone when needed.

Useful inspection commands before applying changes to infrastructure:

```bash
# Check syntax of the main playbook and imported files.
ansible-playbook -i inventory.ini site.yml --syntax-check

# List the hosts each play will target.
ansible-playbook -i inventory.ini site.yml --list-hosts

# View tasks and tags after static import expansion.
ansible-playbook -i inventory.ini site.yml --list-tasks
ansible-playbook -i inventory.ini site.yml --list-tags

# Preview expected changes; diff is useful for supported modules.
ansible-playbook -i inventory.ini site.yml --check --diff

# Execute only on the selected host group (still constrained by each play's hosts).
ansible-playbook -i inventory.ini site.yml --limit app
```

`--syntax-check` verifies syntax and resolvable imports; it **does not confirm** that tasks will succeed on every host. `--check` also only simulates according to each module's support level; not every module predicts changes completely. For critical changes, combine these commands with checks on inventory, secrets, access permissions, and a staging environment.

## 7. Comparing Reuse Mechanisms in Ansible

| Mechanism | Usage Level | When Processed | Suitable Use Cases |
| --- | --- | --- | --- |
| `import_playbook` | Top-level of playbook | Static, during parsing | Compose multiple plays that can target different host groups. |
| `import_tasks` | Inside `tasks`/equivalent task blocks | Static, during parsing | Extract task groups with a deterministic structure. |
| `include_tasks` | Inside `tasks` | Dynamic, at runtime | Select task files by runtime variables, or loop over task groups. |
| `import_role` | Inside `tasks` | Static, during parsing | Use a role with fixed structure, convenient for previewing tasks. |
| `include_role` | Inside `tasks` | Dynamic, at runtime | Load a role conditionally or in a loop. |
| `roles:` | Belongs to a play | Static | Declare primary roles in play order. |

For example, if `site.yml` needs to configure the database and then the application, `import_playbook` is the natural choice. If `configure.yml` needs to choose installation steps based on the OS detected at runtime, `include_tasks` may fit better **inside** `configure.yml`:

```yaml
# A play inside configure.yml
---
- name: Select task group by operating system family
  hosts: app
  gather_facts: true

  tasks:
    - name: Load configuration tasks for detected OS family
      ansible.builtin.include_tasks: "tasks/{{ ansible_facts['os_family'] | lower }}.yml"
```

With this model, `site.yml` can still statically import `configure.yml`, while tasks inside the sub-playbook are dynamically loaded according to host facts. The `tasks/*.yml` files in this example must exist, contain a **list of tasks**, and be named to match expected `os_family` values.

## 8. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Ansible reports `import_playbook` cannot be used as a task | Import placed under `tasks:` or `block:`. | Move the import to the top-level list; or switch to `import_tasks`/`include_tasks` if the file contains tasks. |
| Imported file not found | Wrong name, wrong extension, wrong relative path. | Verify file location relative to the importing playbook and run `--syntax-check`. |
| Sub-file fails with playbook structure error | File only contains tasks without `hosts` and a play. | Wrap it into a valid play or import it via an appropriate task mechanism. |
| Variable in imported filename is undefined | Variable is only created in a later task, or comes from runtime facts. | Supply the variable at parse time via `vars` or `--extra-vars`, or move dynamic selection down to the task level. |
| Running `--tags verify` causes checks to lack data | Verification depends on facts/variables produced by a filtered-out phase. | Design verify to inspect actual system state or keep dependent tasks in the same run. |
| Some hosts do not reach the next play | Different `hosts`, hosts restricted by `--limit`, or failed/unreachable hosts. | Inspect `--list-hosts`, recap, and play logs; fix inventory or failure conditions. |
| Expecting `when` to skip a missing file | Confusing task execution conditions with static import parsing. | Ensure the imported file exists; use `when` only to control executed work. |
| Workflow hard to maintain due to deep nested imports | Scattered import chains, hard-to-trace filenames, circular reference risk. | Keep the entry point clear, avoid circular imports, and convert repeated work into roles. |

## 9. Suggestions for Multi-Host Playbook Organization

When the practice project grows into a real system, it can be arranged as:

```text
infra-ansible/
├── inventories/
│   ├── staging/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── all.yml
│   └── production/
│       ├── hosts.yml
│       └── group_vars/
│           └── all.yml
├── playbooks/
│   ├── site.yml
│   ├── prepare.yml
│   ├── configure_database.yml
│   ├── configure_app.yml
│   └── verify.yml
└── roles/
    ├── common/
    ├── database/
    └── app/
```

`playbooks/site.yml`:

```yaml
---
- ansible.builtin.import_playbook: prepare.yml
- ansible.builtin.import_playbook: configure_database.yml
- ansible.builtin.import_playbook: configure_app.yml
- ansible.builtin.import_playbook: verify.yml
```

Commands to run for staging might be:

```bash
ansible-playbook -i inventories/staging/hosts.yml playbooks/site.yml \
  --syntax-check
ansible-playbook -i inventories/staging/hosts.yml playbooks/site.yml \
  --check --diff
```

Once verified and authorized to apply changes, re-run the playbook without `--check`. For production, swap the inventory and corresponding input configuration. `import_playbook` does not determine staging vs. production on its own; **the inventory and input variables** decide which machines and configurations are targeted.

Best practices:

1. Keep `site.yml` short as a workflow map; place detailed work in sub-playbooks and roles.
2. Name files by function, or add numeric prefixes when stages truly require a fixed sequence.
3. Declare `hosts` explicitly in each play; avoid relying on the operator remembering which host group to pick.
4. Make configuration tasks **idempotent** so re-runs do not introduce unnecessary changes.
5. Store passwords/tokens in Ansible Vault or an appropriate secret management system; never write them directly into committable playbooks.
6. Run `--syntax-check`, `--list-hosts`, and `--list-tasks` and test in staging before broad rollouts; use `--limit`, `serial`, or appropriate rollout policies to reduce blast radius.

## 10. Hands-On Exercises

**Exercise A — Add a preflight playbook.** Create `05_preflight.yml` with `hosts: app`, `gather_facts: false`, and an `ansible.builtin.assert` task confirming `required_release` is defined. Import this file before `10_prepare.yml`; pass `required_release` via `vars` on the import. Use `--list-tasks` to confirm the task appears first.

**Exercise B — Inspect the impact of tags.** Add `tags: [deploy]` to the `20_deploy.yml` import, run `--list-tags`, and then try `--tags deploy`. Observe which steps run and which are skipped. Explain why `30_verify.yml` cannot rely on a variable created by a filtered-out task.

**Exercise C — Select a file via a pre-run variable.** Create two playbooks, `verify_fast.yml` and `verify_full.yml`, each with one play and a distinct `debug` task. Write `site.yml` to import `"{{ verification_playbook }}"`, then run twice with different `-e verification_playbook=...` values. Try using `set_fact` to create this variable in a play before the import and explain why that approach cannot be used for static file selection.

**Self-check questions:**

1. Why cannot `import_playbook` be placed inside `tasks:`?
2. If a sub-file has `hosts: db` while the previously imported playbook had `hosts: app`, which group do the sub-file's tasks run on?
3. What is the difference between `import_playbook` and `include_tasks` regarding when files are loaded?
4. Why are `--syntax-check` and `--check --diff` useful yet unable to replace testing on real machines?

## References

- [Ansible Community Documentation — `ansible.builtin.import_playbook`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/import_playbook_module.html): syntax, valid placement, and examples.
- [Ansible Community Documentation — Reusing Ansible artifacts](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse.html): distinguishing static imports and dynamic includes.
- [Ansible Community Documentation — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): conditionals when reusing content.
- [Ansible Community Documentation — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): variable sources and how to pass variables.

**Key takeaway:** `import_playbook` is the tool for composing **complete playbooks** at the root level into an ordered, previewable workflow. Keep each play self-describing with its hosts, conditions, and work; use roles or task-level reuse mechanisms for logic inside a play.

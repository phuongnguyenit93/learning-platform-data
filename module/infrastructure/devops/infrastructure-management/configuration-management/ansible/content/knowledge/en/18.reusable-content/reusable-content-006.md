# Tagging Plays, Tasks, Roles, and Included Content in Ansible

In infrastructure configuration automation with Ansible, a single playbook often handles many jobs: installing packages, creating users, deploying configuration files, managing services, and checking status. When operating multiple machines, sometimes you only want to run configuration or verification without re-running the entire playbook. **Tags** let you attach labels to parts of a playbook and then select or skip them at runtime.

This lesson belongs to the **Reusable Content** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. Knowledge of tags connects directly to inventories, playbooks, roles, collections, and change-verification workflows in Ansible: you can reuse the same codebase across multiple deployment runs while selecting the exact task scope suited to each operation.

After this lesson, you will be able to:

- Attach tags to **tasks**, **blocks**, **plays**, **roles**, and `import_*` or `include_*` statements.
- Predict which tags are **inherited** down to tasks and which attach only to the include statement.
- Combine `--tags`, `--skip-tags`, `--list-tags`, and `--list-tasks` to control what executes.
- Design reusable playbooks and recognize common pitfalls with dynamic includes.

## 1. What Are Tags Used For?

A tag is a label defined by the playbook author, such as `packages`, `configure`, `deploy`, `security`, or `smoke`. A single task can have multiple tags:

```yaml
- name: Install Nginx package
  ansible.builtin.package:
    name: nginx
    state: present
  tags:
    - packages
    - web
```

During a normal run, tagged tasks still execute like any other task. Tags **do not disable tasks by default**; they only filter tasks when CLI options are supplied:

```bash
ansible-playbook -i inventory.ini site.yml
ansible-playbook -i inventory.ini site.yml --tags packages
ansible-playbook -i inventory.ini site.yml --tags "packages,configure"
ansible-playbook -i inventory.ini site.yml --skip-tags deploy
ansible-playbook -i inventory.ini site.yml --tags configure --skip-tags risky
```

Meaning:

| Command | Selection Scope |
| --- | --- |
| Without `--tags` or `--skip-tags` | Runs normal eligible tasks, including tagged ones; a notable exception is `never`. |
| `--tags packages` | Selects tasks tagged `packages` (plus special handling such as `always`). |
| `--tags "packages,configure"` | Selects tasks carrying **at least one** of the two tags. |
| `--skip-tags deploy` | Skips tasks carrying the `deploy` tag. |
| Combining `--tags` and `--skip-tags` | A task must be selected by `--tags` and not excluded by `--skip-tags`. |

Tags are a **task-selection mechanism**, not a way to declare dependency order. If task B relies on data created by task A, running only B's tag can cause an error. Tags also do not replace access control, Ansible Vault, `become`, or pre-change safety checks.

## 2. Tagging Tasks, Plays, and Blocks

### 2.1. Tagging Individual Tasks

```yaml
---
- name: Configure application servers
  hosts: app_servers
  become: true
  tasks:
    - name: Install required packages
      ansible.builtin.package:
        name:
          - nginx
          - curl
        state: present
      tags: [packages]

    - name: Create Nginx configuration
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        mode: "0644"
      tags: [configure, web]

    - name: Ensure Nginx is running
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
      tags: [service, web]
```

`--tags configure` selects the configuration task; `--tags web` selects both the configuration task and the service management task. In real deployments, you also need a handler to restart Nginx when the configuration file changes; tags do not replace the `notify`/handler mechanism.

### 2.2. Tagging an Entire Play

```yaml
- name: Configure application tier
  hosts: app_servers
  tags: [application]
  tasks:
    - name: Ping servers in play
      ansible.builtin.ping:

    - name: Print inventory hostname
      ansible.builtin.debug:
        var: inventory_hostname
```

The `application` tag **is inherited down to all tasks in the play**. Therefore, `--tags application` selects both tasks even though neither declares a tag on its own. A task with `diagnostics` in this play effectively has both `application` and `diagnostics` for selection purposes.

Avoid placing an overly broad tag on a play if your intent is to use that tag to run only one small step, because play-level tags can cause more tasks to be selected than anticipated.

### 2.3. Tagging a Block

```yaml
- name: Basic verification steps
  tags: [verify]
  block:
    - name: Check Ansible connectivity
      ansible.builtin.ping:

    - name: Check operating system info
      ansible.builtin.debug:
        var: ansible_facts.os_family
```

Tags on a block are applied to the tasks inside it. This example assumes the play has gathered facts (`gather_facts: true` or an appropriate fact-gathering step). You can combine shared tags on the block with specific tags on individual tasks.

## 3. Tagging Roles and Statically Imported Content

Roles package tasks, handlers, templates, variables, and related components for reuse across multiple playbooks. With the two **static** ways of invoking roles, tags are normally inherited down to the role's tasks.

### 3.1. Roles in the `roles:` Keyword

```yaml
---
- name: Standardize servers
  hosts: linux_servers
  become: true
  roles:
    - role: common
      tags: [baseline]
    - role: monitoring
      tags: [monitoring]
```

With `--tags baseline`, tasks belonging to the `common` role are selected because they inherit the `baseline` tag. With `--tags monitoring`, tasks belonging to the `monitoring` role are selected. Tasks inside a role can still declare additional tags of their own, such as `packages` or `verify`.

### 3.2. `import_role` and `import_tasks`

```yaml
tasks:
  - name: Import SSH configuration role
    ansible.builtin.import_role:
      name: ssh_hardening
    tags: [security]

  - name: Import system preparation steps
    ansible.builtin.import_tasks: tasks/prepare.yml
    tags: [prepare]
```

`import_role` and `import_tasks` are **static imports**: Ansible expands imported content when processing the playbook. Tags attached to the import statement apply to the tasks within the imported content. For example, tasks in `tasks/prepare.yml` that declare no tags themselves can still be selected with `--tags prepare`.

This is the core difference from dynamic `include_*`.

## 4. Why `include_tasks` and `include_role` Need Different Handling

`include_tasks` and `include_role` load content **dynamically at runtime**. When you only place `tags` on the include task, Ansible attaches the tag to **the include statement itself**; inner tasks do not automatically inherit that tag.

Consider this example:

```yaml
# site.yml
- name: Load deployment tasks
  ansible.builtin.include_tasks: tasks/deploy.yml
  tags: [deploy]
```

```yaml
# tasks/deploy.yml
- name: Announce deployment
  ansible.builtin.debug:
    msg: "Starting deployment"
```

When running `ansible-playbook ... --tags deploy`, the include statement is selected, but the `debug` task **does not have the `deploy` tag**, so it is not selected. This is a common pitfall when migrating from `import_tasks` to `include_tasks`.

There are two common ways to handle this.

### Approach A: Tag Inner Tasks and Keep the Include Reachable

```yaml
# site.yml
- name: Load application task group
  ansible.builtin.include_tasks: tasks/application.yml
  tags: [always]
```

```yaml
# tasks/application.yml
- name: Update application configuration
  ansible.builtin.debug:
    msg: "Configure application"
  tags: [configure]

- name: Verify application
  ansible.builtin.debug:
    msg: "Verify application"
  tags: [verify]
```

`--tags configure` still passes through the include statement thanks to `always`, then selects only the `configure` task inside. `--tags verify` passes through the same include and selects the `verify` task. This approach suits cases where each child task needs a different label.

Note: `always` is a special tag; the include statement will normally execute even when filtering by another tag, unless explicitly skipped (e.g., `--skip-tags always`) or blocked by another execution condition.

### Approach B: Use `apply` to Attach a Shared Tag to Included Tasks

```yaml
- name: Load configuration task group
  ansible.builtin.include_tasks:
    file: tasks/configure.yml
    apply:
      tags:
        - configure
  tags:
    - configure
```

Here, **two places require attention**:

1. Outer `tags` ensures the `include_tasks` task itself is selected when running `--tags configure`.
2. `apply.tags` passes the `configure` tag down to the tasks loaded from `tasks/configure.yml`.

If either one is missing, the result may not match expectations: either the include is skipped, or it runs without selecting its child tasks. This pattern fits when the entire included content belongs to a single operation group.

### Applying to `include_role`

```yaml
- name: Load reverse proxy configuration role
  ansible.builtin.include_role:
    name: reverse_proxy
    apply:
      tags:
        - proxy
  tags:
    - proxy
```

`--tags proxy` selects both the dynamic include and the tasks in the role via `apply`. If you want to select **individual tags inside the role** (such as `packages` or `verify`), you can put `tags: [always]` on `include_role` and declare corresponding tags on each role task, similar to Approach A. Use `always` only when you genuinely need filtering to traverse into dynamic content.

### Tag Inheritance Comparison Table

| Where Tag Is Placed | Do Child Tasks Inherit Tag? | Usage |
| --- | --- | --- |
| On a regular task | No child tasks | Selects a specific step. |
| On a play | Yes | Selects tasks belonging to the play. |
| On a block | Yes | Selects a group of tasks sharing a purpose. |
| On a role in `roles:` | Yes | Selects role content under a common label. |
| On `import_tasks` / `import_role` | Yes | Selects statically imported content. |
| On `include_tasks` / `include_role` | **No, by default** | Selects the include statement; use inner tags or `apply` for child tasks. |

## 5. Special Tags: `always` and `never`

Ansible reserves two tags for special task-selection scenarios:

**`always`** causes a task to be selected even when `--tags` is used to run another group. It can still be skipped with `--skip-tags always`. Example:

```yaml
- name: Validate input conditions
  ansible.builtin.assert:
    that:
      - inventory_hostname is defined
  tags: [always]
```

**`never`** causes a task to be skipped during normal runs. A task with `never` is only selected when explicitly requesting `never` **or another tag also attached to that task**:

```yaml
- name: Run intentional maintenance step
  ansible.builtin.debug:
    msg: "Maintenance step runs only when selected"
  tags: [never, maintenance]
```

The task above runs when passing `--tags maintenance` or `--tags never`, and does not run during a normal playbook invocation. Therefore, do not treat `never` as an absolute safety lock: another tag on the same task can still trigger it. For risky operations, add proper conditional guards, access controls, and confirmation steps matching operational procedures.

There are also special CLI selectors such as `--tags all`, `--tags tagged`, and `--tags untagged`. When building automated workflows, test actual output and remember that `always`/`never` follow their own rules.

## 6. Hands-On Example Executable on `localhost`

The following example illustrates **direct tasks**, **a role via `roles:`**, **static import**, and **dynamic include** without changing system configuration. All tasks use `ansible.builtin.debug`, making it safe to observe tag filtering mechanics before substituting real deployment modules.

Create the structure:

```text
tag-lab/
├── inventory.ini
├── site.yml
├── tasks/
│   ├── static.yml
│   └── dynamic.yml
└── roles/
    └── audit/
        └── tasks/
            └── main.yml
```

**`inventory.ini`**

```ini
[demo]
localhost ansible_connection=local
```

**`site.yml`**

```yaml
---
- name: Practice selecting content with tags
  hosts: demo
  gather_facts: false

  roles:
    - role: audit
      tags: [audit]

  tasks:
    - name: Direct task - packages
      ansible.builtin.debug:
        msg: "packages: direct task"
      tags: [packages]

    - name: Static import - security
      ansible.builtin.import_tasks: tasks/static.yml
      tags: [security]

    - name: Dynamic include - configure
      ansible.builtin.include_tasks:
        file: tasks/dynamic.yml
        apply:
          tags: [configure]
      tags: [configure]
```

**`roles/audit/tasks/main.yml`**

```yaml
---
- name: Audit from role
  ansible.builtin.debug:
    msg: "audit: task inside role"
```

**`tasks/static.yml`**

```yaml
---
- name: Check from static import
  ansible.builtin.debug:
    msg: "security: task inherited tag"
```

**`tasks/dynamic.yml`**

```yaml
---
- name: Update configuration from dynamic include
  ansible.builtin.debug:
    msg: "configure: first task"

- name: Verify configuration from dynamic include
  ansible.builtin.debug:
    msg: "configure: second task"
```

From the `tag-lab` directory, run:

```bash
# Check syntax before execution
ansible-playbook -i inventory.ini site.yml --syntax-check

# Inspect tags Ansible knows at parse time
ansible-playbook -i inventory.ini site.yml --list-tags

# Run only the direct task
ansible-playbook -i inventory.ini site.yml --tags packages

# Run task in static import, even though static.yml declares no tags
ansible-playbook -i inventory.ini site.yml --tags security

# Run dynamic include and both tasks tagged via apply
ansible-playbook -i inventory.ini site.yml --tags configure

# Run the audit role
ansible-playbook -i inventory.ini site.yml --tags audit
```

Expected results:

| Selection Flag | `debug` Messages Printed |
| --- | --- |
| `--tags packages` | `packages: direct task` |
| `--tags security` | `security: task inherited tag` |
| `--tags configure` | `configure: first task`, `configure: second task` |
| `--tags audit` | `audit: task inside role` |
| No tag filter passed | All five messages above |

To verify the difference between static import and dynamic include yourself, **remove `apply.tags`** from the `include_tasks` statement in your test copy and re-run `--tags configure`. Ansible still selects the include statement, but the two untagged tasks inside `tasks/dynamic.yml` will not execute. Restore `apply.tags` after observing.

## 7. Inspecting and Validating Before Operating Across Multiple Hosts

For real infrastructure, inspect task scope before changing configurations:

```bash
# View listable tasks without executing
ansible-playbook -i inventory.ini site.yml --list-tasks --tags configure

# View tags detected when parsing the playbook
ansible-playbook -i inventory.ini site.yml --list-tags

# Dry-run in check mode and show diff if supported by modules
ansible-playbook -i inventory.ini site.yml --check --diff --tags configure

# Limit first to a single canary host in the inventory
ansible-playbook -i inventory.ini site.yml --limit app-canary --tags configure --check
```

In the last command, `app-canary` is an example host/group name that **must exist in your actual inventory**; it does not appear in the lab's `localhost` inventory.

Three important notes:

1. **`--list-tags` and `--list-tasks` do not reveal all dynamic include content** if that content is only resolved at runtime. Specifically, tags and tasks nested inside `include_tasks` or `include_role` may not be listed upfront. Verify them in a test environment.
2. `--check` predicts changes based on each module's support; it does not guarantee complete simulation of every effect. `--diff` likewise shows differences only when supported by the module.
3. `--diff` output can expose sensitive configuration values. Even when using Ansible Vault to manage secrets, control log access, output visibility, and use `no_log` on appropriate tasks.

Tags and `--limit` address **two independent dimensions** of run scope: `--tags configure` selects **what work** runs, while `--limit app-canary` selects **which hosts** receive that work. In multi-host infrastructure management, control both.

## 8. Common Errors and Fixes

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Running `--tags deploy` shows the include line, but child tasks do not run | Tag was only placed on `include_tasks` or `include_role`. | Add the tag to child tasks and ensure the include is selected, or use `apply.tags` plus the tag on the include. |
| Running one tag triggers unintended extra tasks | Tag attached to a play, block, role, or static import was inherited. | Inspect parent-level tags, split blocks/roles, or use narrower labels. |
| A `never` task still executes | The task also carries another tag passed via `--tags`. | Inspect all tags on the task as well as inherited tags. |
| Input validation task runs on every tag-filtered run | The task has `always`. | This is intentional behavior; only use `--skip-tags always` when you understand the impact. |
| `--list-tasks` does not show tasks in an included file | Dynamic include is not expanded during listing. | Test on `localhost`/canary and inspect actual execution flow. |
| Running only `--tags service` fails because packages or config are missing | Tags do not automatically resolve dependencies between tasks. | Design preconditions or include required prerequisite tags; ensure tasks are safely repeatable. |
| `--skip-tags risky` skips tasks selected by another tag | Exclusion tags still apply if the task carries `risky`. | Review overlapping tags and labeling conventions. |

**Helpful naming conventions:** keep tags short and purpose-oriented (`packages`, `configure`, `deploy`, `verify`), maintain consistent spelling across roles/collections, and document supported tags in operational docs. Avoid using tags for complex business branching; when logic requires conditions, use `when`, variables, roles, or well-structured playbooks.

## 9. Self-Check Knowledge Quiz

**Scenario 1.** A play has `tags: [web]`; inside it, task A has `tags: [configure]` and task B declares no tags. When running `--tags web`, which tasks are selected?

> **Answer:** Both A and B, because every task in the play inherits `web`.

**Scenario 2.** An `import_tasks: tasks/db.yml` statement carries `tags: [database]`, while tasks inside `db.yml` declare no tags. Does `--tags database` run those tasks?

> **Answer:** Yes. `import_tasks` is a static import, so the tag is inherited by the imported tasks.

**Scenario 3.** Replace `import_tasks` with `include_tasks` and keep the tag on the include. Is `--tags database` guaranteed to run the untagged tasks inside?

> **Answer:** No. With a dynamic include, the tag applies only to the include statement. You need `apply.tags` or tags on the child tasks along with a way for the include statement itself to be selected.

**Scenario 4.** A task has `tags: [never, backup]`. What happens during a normal run without `--tags`? What happens with `--tags backup`?

> **Answer:** During a normal run the task is skipped; `--tags backup` explicitly selects this task.

**Scenario 5.** You have 100 servers, and you want to test only the `configure` section on a canary host first. Which scope dimensions must you specify?

> **Answer:** Combine `--tags configure` to select tasks with `--limit <canary-name>` to select hosts; add `--check --diff` if the modules support it and the output does not expose secrets.

## 10. Takeaways for Designing Reusable Playbooks

- **Tasks, plays, blocks, `roles:`, and static imports:** tags at the enclosing level can be inherited down to tasks.
- **Dynamic includes:** tags on the include only select the loading statement; to select child tasks, use inner tags or `apply`.
- **`always` and `never`:** two special cases that must be verified when combining with `--tags`/`--skip-tags`.
- **Safe runs:** check syntax, tag scope, host limits, and test on a canary environment before rolling out broadly.

Further reading: [Ansible — Tags](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_tags.html), [Reusing Ansible artifacts](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse.html).

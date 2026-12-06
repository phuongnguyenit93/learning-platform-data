# Declaring Role Dependencies and Controlling Application Order

In Ansible, a **role** packages configuration tasks sharing a single responsibility—such as setting up the OS baseline, installing a runtime, configuring an application, and enabling monitoring. When one role only works correctly after another role finishes its preparation steps, we must explicitly express **role dependencies** and orchestrate **execution order**.

This lesson belongs to the **Roles** chapter of the Ansible infrastructure configuration management track. You will learn how to declare `dependencies` in `meta/main.yml`, pass parameters to dependent roles, determine execution order across `pre_tasks`, `roles`, `tasks`, and `post_tasks`, choose `import_role` or `include_role` when dynamic orchestration is needed, and avoid pitfalls caused by duplicate role runs or delayed handlers.

## 1. What Problem Do Role Dependencies Solve?

Suppose a web server must complete three tasks:

1. Apply baseline OS configuration, such as creating directories and operational users.
2. Prepare the runtime so the service can run.
3. Deploy and configure the application.

Putting everything into one giant role means any change can affect the entire workflow. Splitting into multiple roles without recording relationships forces playbook authors to memorize the mandatory order.

Ansible allows the `application` role to declare that it **depends** on `system_baseline` and `app_runtime`. When `application` is invoked, its dependent roles are processed before `application`'s main tasks.

```mermaid
flowchart TD
    P["Playbook calls application"] --> A["Role application"]
    A --> B["Dependency: system_baseline"]
    A --> C["Dependency: app_runtime"]
    B --> D["application tasks"]
    C --> D
```

The diagram shows prerequisite relationships: `system_baseline` and `app_runtime` must be processed before `application`'s tasks start. Order among multiple dependencies is determined by declaration order and how Ansible resolves nested dependencies.

**Important distinction:** role dependencies represent a **task execution** relationship. To be used, the dependent role must still be locatable in the active role path or collections. In real projects, manage installation sources and versions via `requirements.yml`, collections, and the corresponding deployment workflow.

## 2. Declaring `dependencies` in `meta/main.yml`

Each role can define metadata at:

```text
roles/
└── application/
    ├── defaults/
    │   └── main.yml
    ├── meta/
    │   └── main.yml
    ├── tasks/
    │   └── main.yml
    ├── handlers/
    │   └── main.yml
    └── templates/
```

In `roles/application/meta/main.yml`, the `dependencies` field lists roles that must be processed before `application`:

```yaml
---
dependencies:
  - role: system_baseline
  - role: app_runtime
```

When a playbook calls `application`, Ansible resolves and runs the dependent roles prior to executing `roles/application/tasks/main.yml`. For multiple entries without nested relationships, Ansible processes dependencies in list order.

You can pass variables on each dependency:

```yaml
---
dependencies:
  - role: system_baseline
    vars:
      baseline_profile: web
  - role: app_runtime
    vars:
      runtime_family: python
      runtime_major: "3"
```

Thus, the same `app_runtime` role can serve multiple applications with different parameters. Values passed via `vars` must conform to the receiving role's variable contract.

**Note on input data:** place customizable values in the role's `defaults/main.yml` and validate required values with `ansible.builtin.assert`. Avoid making a dependent role guess variables from an undocumented inventory. Ansible variable precedence still applies; `vars` on a dependency is not the only place where the same variable name could be defined.

## 3. Runnable Example: Three Roles and Application Order

The following example uses `ansible.builtin.debug` and `ansible.builtin.assert` to verify order without modifying the system. It can be run on `localhost` without remote servers.

Create the structure:

```text
role-order-demo/
├── site.yml
└── roles/
    ├── system_baseline/
    │   └── tasks/
    │       └── main.yml
    ├── app_runtime/
    │   └── tasks/
    │       └── main.yml
    └── application/
        ├── defaults/
        │   └── main.yml
        ├── meta/
        │   └── main.yml
        └── tasks/
            └── main.yml
```

**`site.yml`**

```yaml
---
- name: Quan sát thứ tự chạy role phụ thuộc
  hosts: localhost
  gather_facts: false

  roles:
    - role: application
      vars:
        app_name: inventory-api
```

**`roles/application/defaults/main.yml`**

```yaml
---
app_port: 8080
```

**`roles/application/meta/main.yml`**

```yaml
---
dependencies:
  - role: system_baseline
  - role: app_runtime
    vars:
      runtime_family: python
```

**`roles/system_baseline/tasks/main.yml`**

```yaml
---
- name: Giai đoạn 1 - chuẩn bị hệ thống
  ansible.builtin.debug:
    msg: "01 - system_baseline: chuẩn bị các điều kiện chung"
```

**`roles/app_runtime/tasks/main.yml`**

```yaml
---
- name: Kiểm tra tham số runtime
  ansible.builtin.assert:
    that:
      - runtime_family is defined
      - runtime_family | length > 0

- name: Giai đoạn 2 - chuẩn bị runtime
  ansible.builtin.debug:
    msg: "02 - app_runtime: {{ runtime_family }}"
```

**`roles/application/tasks/main.yml`**

```yaml
---
- name: Kiểm tra tên ứng dụng
  ansible.builtin.assert:
    that:
      - app_name is defined
      - app_name | length > 0

- name: Giai đoạn 3 - cấu hình ứng dụng
  ansible.builtin.debug:
    msg: "03 - application: {{ app_name }} tại cổng {{ app_port }}"
```

From inside `role-order-demo/`, run:

```bash
ansible-playbook -i localhost, -c local site.yml
```

The `debug` messages appear in order:

```text
01 - system_baseline: chuẩn bị các điều kiện chung
02 - app_runtime: python
03 - application: inventory-api tại cổng 8080
```

Why does this happen?

- The playbook only asks to run `application`.
- Ansible reads `application`'s metadata and identifies two dependencies.
- `system_baseline` runs first, followed by `app_runtime`; the `runtime_family` value was supplied in metadata.
- Only after processing dependencies does Ansible execute `application`'s main tasks.
- `app_port` gets its default `8080` from `defaults/main.yml`, while `app_name` comes from the role invocation.

If you remove the `dependencies` list, Ansible no longer knows `application` needs those two roles. That is why dependencies should model genuine prerequisites rather than mere organizational preference.

## 4. Nested Dependencies and Resolution Order

Dependencies can span multiple layers: `application` needs `app_runtime`, and `app_runtime` needs `system_baseline`.

Example:

**`roles/app_runtime/meta/main.yml`**

```yaml
---
dependencies:
  - role: system_baseline
```

**`roles/application/meta/main.yml`**

```yaml
---
dependencies:
  - role: app_runtime
    vars:
      runtime_family: python
```

In this case, the logical order is:

```text
system_baseline  ->  app_runtime  ->  application
```

Ansible resolves a role's dependencies before executing that role. Therefore, nested relationships are processed recursively. Avoid circular structures like `role_a -> role_b -> role_a`, as they represent invalid dependency design and make workflows hard to operate.

Place a dependency on **the role that actually has the prerequisite**. For instance, if `app_runtime` always needs `system_baseline` to function, declare it on `app_runtime`; do not force every playbook using `app_runtime` to remember to add another role manually.

However, do not turn a shared role into an orchestrator for the entire system. A `system_baseline` role should perform clear foundational work, while an application deployment role can depend on those components as needed.

## 5. Distinguishing Playbook Order from Dependency Order

At the play level, Ansible executes task groups in this primary order:

| Play Component | Relative Order | Typical Purpose |
| --- | --- | --- |
| `pre_tasks` | Before roles declared in `roles` | Pre-checks, preparing variables or prerequisites |
| `roles` | After `pre_tasks`, before `tasks` | Run listed roles along with required dependencies |
| `tasks` | After the `roles` block | Additional orchestration steps; can call roles via include/import |
| `post_tasks` | After `tasks` | Post-checks, summarizing results |

Example:

```yaml
---
- name: Kết hợp các giai đoạn trong play
  hosts: localhost
  gather_facts: false

  pre_tasks:
    - name: Tiền kiểm
      ansible.builtin.debug:
        msg: "A - pre_tasks"

  roles:
    - role: application

  tasks:
    - name: Công việc sau các role tĩnh
      ansible.builtin.debug:
        msg: "B - tasks"

  post_tasks:
    - name: Hậu kiểm
      ansible.builtin.debug:
        msg: "C - post_tasks"
```

Dependencies of `application` execute during the `roles` processing phase, before the role's main tasks. `pre_tasks` runs before that phase, while `tasks` and `post_tasks` run afterward.

**Handlers have their own schedule:** a task triggering `notify` does not run the handler immediately. Ansible normally processes handlers at synchronization points after `pre_tasks`, `roles/tasks`, and `post_tasks`; you can force notified handlers to run sooner using `ansible.builtin.meta: flush_handlers`. See section 8 to avoid assuming that finishing a role's tasks means all of its handlers have completed.

## 6. How Do `roles`, `import_role`, and `include_role` Differ?

A role can be invoked in several ways depending on orchestration needs.

| Invocation | Processing | Position in Execution Flow | Looping on Call |
| --- | --- | --- | --- |
| `roles:` in play | Static role declaration | Play's `roles` phase | Cannot use `loop` on role entry |
| `ansible.builtin.import_role` | Static import, expanded during playbook parsing | Declared position in `tasks` | No |
| `ansible.builtin.include_role` | Dynamic include when execution reaches the task | Declared position in `tasks` | Yes |

Example importing a role at a specific position:

```yaml
- name: Thực thi runtime trước công việc tiếp theo
  ansible.builtin.import_role:
    name: app_runtime
  vars:
    runtime_family: python

- name: Kiểm tra mốc sau runtime
  ansible.builtin.debug:
    msg: "Đã xử lý các tác vụ runtime"
```

Example calling dynamically under a condition:

```yaml
- name: Gọi role giám sát nếu được bật
  ansible.builtin.include_role:
    name: observability
  when: observability_enabled | default(false) | bool
```

With `include_role`, the condition on the call decides whether to load the role at that moment. With `import_role` and `roles:`, a condition on the static call is applied to the role's tasks as they execute; watch out if a task modifies the very variable being tested.

**A role's dependencies do not vanish just because you invoke the role with `include_role`.** If a role's `meta/main.yml` contains `dependencies`, those dependencies remain part of executing that role. However, reusability and repetition are also affected by deduplication behavior, covered next.

## 7. Controlling Repeated Role Executions

A foundational role may be referenced by multiple other roles:

```mermaid
flowchart TD
    A["application"] --> B["api_runtime"]
    A --> C["metrics_agent"]
    B --> D["system_baseline"]
    C --> D
```

If Ansible always re-ran `system_baseline` every time it encountered a dependency, the same set of tasks could execute redundantly. Ansible provides **role deduplication** in static invocations and dependency resolution: once a role has run with the same parameter set, Ansible can skip duplicate invocations.

### 7.1. Key Points to Understand Correctly

- The same role name with **different parameter sets** may be treated as distinct invocations; do not assume every subsequent appearance is skipped.
- Distinguish **role parameters** from variables declared elsewhere in inventory, play `vars`, or `extra vars`. When you need strict control over invocations, pass parameters explicitly and verify with a small playbook.
- Do not rely on changing `when` or `tags` as a guaranteed way to force Ansible to treat a role as a separate execution.
- If you genuinely need to run the same role repeatedly in controlled contexts, you can use `ansible.builtin.include_role` at the appropriate points or set `allow_duplicates: true` in the relevant role's metadata. Use this only when the role's tasks are safe for repeated execution.

Metadata allowing duplicates:

```yaml
---
allow_duplicates: true
dependencies: []
```

`allow_duplicates` controls whether the role is permitted to run multiple times with the same parameters under role execution rules. It is not a substitute for idempotency: the role must still be designed so repeated runs do not corrupt configuration or cause unintended side effects.

### 7.2. When Should You Use `include_role` with `loop`?

If a role template needs to configure three separate instances, dynamic invocation expresses intent clearly:

```yaml
- name: Cấu hình từng instance
  ansible.builtin.include_role:
    name: application_instance
  loop: "{{ instances }}"
  loop_control:
    loop_var: instance
    label: "{{ instance.name }}"
  vars:
    instance_name: "{{ instance.name }}"
    instance_port: "{{ instance.port }}"
```

Example input data:

```yaml
instances:
  - name: portal
    port: 8080
  - name: admin
    port: 8081
```

`include_role` can loop at the call site, whereas `import_role` does not support `loop` on the call. For nested loops inside the role, use a `loop_control.loop_var` other than `instance` to avoid overwriting the outer loop variable.

## 8. Role Dependencies Do Not Replace Handler Synchronization

This is a common orchestration bug in production. Suppose `app_runtime` modifies a service config file and sends `notify` to restart, while `application` needs the restarted service before running a connectivity test.

In `app_runtime`'s task:

```yaml
- name: Cập nhật cấu hình runtime
  ansible.builtin.template:
    src: runtime.conf.j2
    dest: /etc/example/runtime.conf
    owner: root
    group: root
    mode: "0644"
  notify: Restart example runtime
```

And the corresponding handler:

```yaml
- name: Restart example runtime
  ansible.builtin.service:
    name: example-runtime
    state: restarted
```

If `application` merely declares a dependency on `app_runtime`, Ansible guarantees the runtime's **configuration tasks** are processed first, but does not guarantee the restart handler has finished before application tasks run. Handlers wait until a flush point.

When explicit synchronization between phases is required, orchestrate the roles under `tasks`:

```yaml
---
- name: Điều phối triển khai theo giai đoạn
  hosts: web
  become: true

  tasks:
    - name: Cấu hình runtime
      ansible.builtin.include_role:
        name: app_runtime

    - name: Thực thi các handler đang chờ
      ansible.builtin.meta: flush_handlers

    - name: Triển khai ứng dụng
      ansible.builtin.include_role:
        name: application
```

**Condition for this example:** this pattern assumes `application` **does not also declare** `app_runtime` as a dependency; if both mechanisms are present, duplicate execution and dependency handling must be evaluated separately. `flush_handlers` runs **every notified handler currently queued** at that point, not only handlers from `app_runtime`. Place it only at deliberate milestones in the playbook.

Another solution is designing the runtime role so it guarantees readiness directly via its own tasks before other roles use it. Choose the approach matching the role's operational contract.

## 9. Organizing Dependencies in Large Projects

With many hosts and environments, separate three categories of decisions:

| Question | Preferred Management Location | Example |
| --- | --- | --- |
| Which roles does this role require to work? | `roles/<role>/meta/main.yml` | `application` requires `app_runtime` |
| Which hosts or environments use the role? | Inventory, `group_vars`, and playbook | Group `web` uses `application` |
| Which sync points does the deployment workflow need? | `pre_tasks`, `tasks`, `post_tasks`, `include_role`, and handlers | Flush handlers before health check |

Example conditionally enabling monitoring by environment:

```yaml
---
- name: Triển khai các role theo inventory
  hosts: web
  become: true

  roles:
    - role: application

  tasks:
    - name: Bật giám sát trên các máy đã chọn
      ansible.builtin.include_role:
        name: observability
      when: enable_observability | default(false) | bool
```

`enable_observability` can be declared in `group_vars` or `host_vars` per inventory structure. The `application` role manages its mandatory technical dependencies itself, while `observability` is an optional step driven by environment policy.

When using roles from collections, reference fully qualified names where appropriate—such as `company.platform.system_baseline`—and manage collection versions in installation documentation. Avoid conflating "where are roles/collections installed from?" with "which role runs first?"

### Contract of a Dependent Role

At minimum, document:

- **Required inputs:** variable names, data types, valid values, and declaration sources.
- **Optional inputs:** defaults in `defaults/main.yml` and the meaning of each value.
- **System impact:** packages, files, services, and handlers created or altered by the role.
- **Prerequisites:** role dependencies and system state required before running.
- **Idempotence:** whether the role can be re-run safely or has steps guarded by `when` / state checks.
- **Platform limits:** OS, Ansible version, modules, collections, and elevated privileges required.

For multi-host configuration management, a clear contract reduces bugs that appear only on a specific host group.

## 10. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Main role runs before system prerequisites are ready | Missing dependency in `meta/main.yml` or declared at wrong level | Check `roles/<role>/meta/main.yml` and invocation order |
| Ansible reports dependent role not found | Role not in `roles_path` or collection not installed | Verify role/collection installation, FQCN, and lookup paths |
| A role runs fewer times than expected | Role deduplication with identical parameters | Review repeated-call intent; consider `include_role` or `allow_duplicates` when appropriate |
| Baseline role runs multiple times with different variables | Role invoked with differing parameter sets or via dynamic include | Audit passed parameters and verify safe repeatability |
| Application tasks run before service restarts | Handler still queued after config change | Orchestrate `flush_handlers` at the right moment or revise the role contract |
| `when` behaves differently after switching from import to include | Static import applies condition to each task; dynamic include evaluates at call time | Choose mechanism based on when you want the condition evaluated |
| Mutually dependent roles are hard to maintain | Circular dependency or unclear role boundaries | Extract shared logic into an independent role and eliminate cycles |
| Works in staging but fails in production | Differences in inventory, variable values, platform, or privileges | Diff inventory/vars, test on a small host group, and verify permissions |

Useful commands:

```bash
# Verify playbook structure and static content
ansible-playbook -i inventory.ini site.yml --syntax-check

# Preview task order Ansible can list prior to running
ansible-playbook -i inventory.ini site.yml --list-tasks

# Preview expected changes, subject to each module's check-mode support
ansible-playbook -i inventory.ini site.yml --check --diff

# Once scope is confirmed and intentionally running on staging
ansible-playbook -i inventory.ini site.yml --limit staging
```

`--list-tasks` helps inspect statically determined tasks; tasks loaded dynamically via `include_role` at runtime may not be fully listed. `--check` is not a complete simulation for all modules, so check module documentation and test against a suitable inventory before fleet-wide rollout.

## 11. Practice Exercises

**Exercise 1 — Basic dependencies.** Using the section 3 example, swap the order of `system_baseline` and `app_runtime` in `roles/application/meta/main.yml`. Re-run and record the order of messages. Explain what depends on list order and what depends on prerequisite relationships.

**Exercise 2 — Nested dependencies.** Move `system_baseline` into `roles/app_runtime/meta/main.yml`, so `application` depends only on `app_runtime`. Verify the chain `system_baseline → app_runtime → application`.

**Exercise 3 — Passing variables.** Have `app_runtime` validate `runtime_family` with `assert` and print the value. Pass `python` and then `nodejs` from the calling role's `meta/main.yml`; predict the output.

**Exercise 4 — Conditional orchestration.** Use `include_role` and `enable_observability` to run the monitoring role when enabled. Test both `true` and `false`.

**Exercise 5 — Handlers and phases.** Create a test role with a task that modifies a file and notifies a handler. Observe handler timing when using `include_role`, then add `meta: flush_handlers` before the next check step. Test only in an environment where you control permissions and resources.

### Self-Assessment Questions

1. In which file are role dependencies declared, and how do they relate to `roles:` in a playbook?
2. When `application` requires `app_runtime`, and `app_runtime` requires `system_baseline`, what must the logical execution order be?
3. Why can you not rely solely on a dependency to guarantee a restart handler has already completed?
4. When is `include_role` more suitable than `import_role`?
5. Why might a role referenced in multiple places not execute the exact number of times it appears in YAML?

## Key Takeaways

- Declare **role dependencies** in `roles/<role>/meta/main.yml` using `dependencies`. Dependent roles are processed before the tasks of the role that requires them.
- Distinguish **play phase order** (`pre_tasks`, `roles`, `tasks`, `post_tasks`) from **dependency order** inside roles.
- Use `import_role` for static calls and `include_role` when dynamic conditions, loops, or specific orchestration points are needed.
- Understand **deduplication** and `allow_duplicates` before expecting a role to execute multiple times.
- Finishing a role's tasks does not mean its pending **handlers** have executed; synchronize with `flush_handlers` when genuinely required.
- Verify ordering with small examples, `--syntax-check`, `--list-tasks`, and `--check --diff` before deploying across many hosts.

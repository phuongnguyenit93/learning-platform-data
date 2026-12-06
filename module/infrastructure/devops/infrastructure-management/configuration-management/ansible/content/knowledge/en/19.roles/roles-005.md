# Using Roles with `roles:`, `import_role`, and `include_role`

## Lesson Objectives

When managing multiple servers with Ansible, we commonly package recurring tasks into a **role**: installing packages, creating configuration files, rendering Jinja2 templates, registering handlers, setting default values, and declaring dependencies. After creating a role, the next important step is **calling the role properly**. The three common forms are declaring it under a play's `roles:` section, using `ansible.builtin.import_role`, or using `ansible.builtin.include_role`.

After this lesson, you will be able to:

- Distinguish **static** role loading (during playbook parsing) from **dynamic** role loading (at task runtime).
- Choose the right way to call a role based on execution position, `when`, `tags`, loops, and variable scope.
- Call one role from inside another role and recognize how that differs from role dependencies.
- Validate before applying configurations across many hosts and avoid common mistakes.

> **Scope:** Examples use `ansible.builtin.*` plugins from Ansible Core. The `public` option on `import_role` requires `ansible-core` **2.17** or later; other features may vary by version, so verify your actual version with `ansible --version`.

## 1. Context: A Role Reused Across Multiple Playbooks

Suppose the operations team wants to set a consistent login banner (`/etc/motd`) across the web server group. To avoid duplicating the same `copy` task across playbooks, we create a `banner` role:

```text
ansible-project/
├── inventory.ini
├── site.yml
└── roles/
    └── banner/
        ├── defaults/
        │   └── main.yml
        └── tasks/
            └── main.yml
```

```ini
# inventory.ini — illustrative addresses, replace with real inventory when practicing
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12
```

```yaml
# roles/banner/defaults/main.yml
---
banner_message: "Máy chủ này được quản lý bằng Ansible"
```

```yaml
# roles/banner/tasks/main.yml
---
- name: Đặt thông báo đăng nhập thống nhất
  ansible.builtin.copy:
    dest: /etc/motd
    content: "{{ banner_message }}\n"
    owner: root
    group: root
    mode: '0644'
```

`banner_message` is an input variable with a default value. A playbook can pass a different value without modifying the role. The `copy` module is **idempotent**: if file content and attributes already match, Ansible does not rewrite the file. The examples use `become: true` because `/etc/motd` typically requires administrative privileges; SSH accounts and privilege escalation are configured via inventory or the lab environment.

## 2. Approach 1: Declaring a Role in `roles:`

This is the most direct approach when a role is a **fixed configuration step of the play**.

```yaml
# site.yml
---
- name: Cấu hình nền tảng máy web
  hosts: web
  gather_facts: false
  become: true

  pre_tasks:
    - name: Thông báo bắt đầu
      ansible.builtin.debug:
        msg: "Chuẩn bị cấu hình nhóm web"

  roles:
    - role: banner
      vars:
        banner_message: "Máy web thuộc hệ thống được quản lý tập trung"
      tags:
        - banner

  tasks:
    - name: Thông báo hoàn tất các role
      ansible.builtin.debug:
        msg: "Đã chạy xong phần roles của play"
```

**Execution order** within a play is normally: `pre_tasks` → roles in `roles:` in declared order → `tasks` → `post_tasks`. Notified handlers are processed at corresponding flush points; for example, handlers triggered by `pre_tasks` run before the `roles` section. If a role declares `dependencies` in `meta/main.yml`, Ansible processes the dependent roles before that role.

`roles:` is **static**: Ansible knows the roles ahead of time when parsing the playbook. `tags` declared on a role entry apply to **the tasks inside the role**. A `when` condition on a role entry likewise applies down to the role's tasks, rather than acting as a single gate wrapping the entire role.

```yaml
roles:
  - role: banner
    when: inventory_hostname in groups['web']
    tags: [banner]
```

In this example, the condition is evaluated when `banner`'s tasks execute. When the play already uses `hosts: web`, this condition only illustrates how `when` is placed; normally you simply select the right host group via `hosts`.

**Choose `roles:` when** the list of roles is relatively fixed—such as `baseline`, `users`, `monitoring`, `webserver`—to be applied sequentially to the same host group. Because `roles:` sits at the play level, you cannot place it as an action inside a task.

## 3. Approach 2: `ansible.builtin.import_role` — Static Loading at a Desired Position

`import_role` is also **static**, but it is written inside a task list. You can place a role between two tasks to express a clear operational workflow.

```yaml
---
- name: Cấu hình banner ở giữa các bước kiểm tra
  hosts: web
  gather_facts: false
  become: true

  tasks:
    - name: Thông báo trước khi áp dụng role
      ansible.builtin.debug:
        msg: "Bắt đầu cấu hình"

    - name: Nạp tĩnh role banner
      ansible.builtin.import_role:
        name: banner
      vars:
        banner_message: "Được triển khai qua import_role"
      tags: [banner]

    - name: Kiểm tra tệp thông báo đã tồn tại
      ansible.builtin.stat:
        path: /etc/motd
      register: motd_info

    - name: Hiển thị kết quả
      ansible.builtin.debug:
        msg: "motd exists = {{ motd_info.stat.exists }}"
```

Even though it looks like a task, `import_role` is **expanded into the role's tasks during playbook parsing**. Consequently:

- Tasks inside the role can appear in `--list-tasks`.
- `tags` placed on `import_role` are inherited by the imported tasks.
- `when` placed on `import_role` is attached to **each task** of the role and can be re-evaluated before each task. If one task alters a variable referenced in the condition, subsequent tasks may evaluate the condition differently.
- Do not use `loop` on `import_role` to iterate over the entire role; if you need to run a role multiple times over a list of items, use `include_role`.

Example applying a condition to imported tasks:

```yaml
- name: Chỉ cấu hình khi được phép
  ansible.builtin.import_role:
    name: banner
  when: enable_banner | default(false) | bool
```

If `enable_banner` is modified **inside the role**, consider the effect of the condition being re-evaluated. When the requirement is to decide once whether to run the whole role, `include_role` usually expresses that intent more cleanly.

**Choose `import_role` when** you know at playbook authoring time that the role must run, need to interleave the role between other tasks, want clear tag inheritance, and want Ansible to see the tasks at parse time.

## 4. Approach 3: `ansible.builtin.include_role` — Dynamic Loading at Runtime

`include_role` is processed **when playbook execution reaches the include task**. This is useful when calling the role depends on runtime results or data.

```yaml
---
- name: Quyết định có chạy role ở thời điểm thực thi
  hosts: web
  gather_facts: false
  become: true
  vars:
    enable_banner: true

  tasks:
    - name: Chỉ nạp banner nếu cấu hình cho phép
      ansible.builtin.include_role:
        name: banner
      vars:
        banner_message: "Được triển khai qua include_role"
      when: enable_banner | bool
```

Here `when` checks the **include task**. If the expression evaluates to false, the role is not loaded for that invocation. When the condition is true, the tasks inside the role execute according to their own logic; the `when` on the include is not automatically attached to each child task.

### 4.1. Looping a Role Over Multiple Items

`include_role` supports `loop`, which fits well when a role configures **multiple independent targets**. Suppose a `site_config` role takes `site_name` and `site_port` and creates a separate configuration file per site:

```yaml
- name: Cấu hình từng site bằng cùng một role
  ansible.builtin.include_role:
    name: site_config
  vars:
    site_name: "{{ current_site.name }}"
    site_port: "{{ current_site.port }}"
  loop:
    - { name: alpha, port: 8081 }
    - { name: beta, port: 8082 }
  loop_control:
    loop_var: current_site
```

This illustrates the **invocation pattern**; before running it, you must implement a `site_config` role that handles `site_name` and `site_port`. The role must write resources keyed by `site_name`, otherwise each iteration can overwrite the previous iteration's output. Setting a custom `loop_var` also reduces conflicts with the `item` variable that tasks inside the role may be using.

### 4.2. Special Considerations with `tags` and `apply`

With a dynamic include, `tags` attached to the `include_role` task **do not automatically propagate to all child tasks**. To run a dynamic role with `--tags banner`, you can write:

```yaml
- name: Nạp role banner cho lượt chạy có tag banner
  ansible.builtin.include_role:
    name: banner
    apply:
      tags:
        - banner
  tags:
    - always
```

When running `ansible-playbook -i inventory.ini site.yml --tags banner`, the `always` tag allows the include task to be selected, while `apply.tags` attaches the `banner` tag to the tasks **inside** the role. If you only put `tags: banner` on the include task and omit `apply`, the include itself may run, but its child tasks will not automatically receive that tag. You can replace `apply` by declaring tags directly inside the role when appropriate.

### 4.3. Selecting a Task File Other Than `main.yml`

A role may contain `tasks/install.yml`, `tasks/configure.yml`, and `tasks/main.yml`. Both syntaxes allow selecting a specific task file:

```yaml
- name: Import các tác vụ cài đặt
  ansible.builtin.import_role:
    name: webserver
    tasks_from: install

- name: Include các tác vụ cấu hình
  ansible.builtin.include_role:
    name: webserver
    tasks_from: configure
```

Only run this example when the `webserver` role actually contains both corresponding files. Beyond `tasks_from`, both modules support selecting other entry points such as `defaults_from`, `vars_from`, and `handlers_from`. This feature improves role reuse, though entry points should be kept clear so operators know which steps will run.

## 5. Comparison Table and Selection Guidelines

| Criterion | `roles:` | `import_role` | `include_role` |
|---|---|---|---|
| Where declared? | Play level, `roles` section | A task in `pre_tasks`, `tasks`, `post_tasks`, or a role's tasks | A task in `pre_tasks`, `tasks`, `post_tasks`, or a role's tasks |
| Load timing | Static, at playbook parse time | Static, at playbook parse time | Dynamic, when execution reaches the include |
| Execution position | After `pre_tasks`, before play `tasks` | At the import position in the task flow | At the include position in the task flow |
| `when` on call | Applies to the role's tasks | Applies to each imported task | Evaluates the include call |
| `tags` on call | Inherited by the role's tasks | Inherited by each imported task | Applies only to the include; use `apply`/in-role tags to control child tasks |
| Looping entire role with `loop` | Not a task syntax supporting `loop` | Does not support looping the import call | Supports `loop` on the include call |
| `--list-tasks` | Shows static tasks in role | Shows static imported tasks | Typically only shows the include task; dynamic tasks are not expanded yet |
| Typical use case | Fixed set of roles for a host group | Interleaving a fixed role into a multi-step workflow | Runtime decisions, iterating over items |

**Practical guidelines:**

1. Should every host in a group run baseline roles in a fixed order? Use `roles:`.
2. Need to run a fixed role between a preparation step and a verification step? Use `import_role`.
3. Need to decide after obtaining runtime data or loop a role over a list of sites/tenants? Use `include_role`.
4. Need one role to require another role as a fixed prerequisite? Consider **role dependencies** in `meta/main.yml`.

## 6. Calling One Role from Inside Another Role

Suppose an `application` role needs to ensure the `banner` role is applied before or during the application configuration workflow. Two approaches carry different semantics.

**Approach A — Call at a specific position in `tasks/main.yml`:**

```yaml
# roles/application/tasks/main.yml
---
- name: Nạp role banner trong luồng cấu hình ứng dụng
  ansible.builtin.include_role:
    name: banner
  vars:
    banner_message: "Máy chạy application"

- name: Tiếp tục công việc của application
  ansible.builtin.debug:
    msg: "Đang cấu hình ứng dụng"
```

You can also replace `include_role` with `import_role` when dynamic loading is unnecessary. Note that you cannot write a `roles:` block inside `roles/application/tasks/main.yml`, because `tasks/main.yml` must contain a valid task list.

**Approach B — Declare a prerequisite role in metadata:**

```yaml
# roles/application/meta/main.yml
---
dependencies:
  - role: banner
    vars:
      banner_message: "Máy chạy application"
```

When `application` is invoked using role dependencies, Ansible runs the dependent roles before `application`'s tasks. This expresses a **mandatory dependency**, whereas `include_role` / `import_role` expresses **a step in the task flow**. Not every relationship between two roles should become a dependency: if the invocation varies with runtime conditions, placing the call inside `tasks` is easier to control.

## 7. Variable Scope, Handlers, and Subtle Differences

### Role Variables May Appear at Different Times

Prefer passing variables explicitly at the role call and declaring defaults in `defaults/main.yml`, rather than relying on variables from another role accidentally leaking into play scope.

- With `include_role`, `public: false` is the default: variables in the role's `defaults/` and `vars/` are not automatically exposed to subsequent tasks. Set `public: true` if there is a clear need for tasks **after the include** to use those variables; the variables only appear once the include has executed.
- With `import_role`, since `ansible-core` **2.17**, there is a `public` option controlling whether variables are exposed; exposure occurs **at playbook parse time**. The default also depends on `DEFAULT_PRIVATE_ROLE_VARS` / `private_role_vars`.
- With `roles:`, variable scoping rules differ across versions and configurations. In particular, `vars:` attached to an entry under `roles:` no longer leaks to the whole play by default in newer versions as it did prior to `ansible-core` 2.15.

Example of intentionally exposing variables after a dynamic include:

```yaml
- name: Nạp role và công bố defaults/vars sau khi nạp
  ansible.builtin.include_role:
    name: banner
    public: true

- name: Đọc biến mặc định do banner cung cấp
  ansible.builtin.debug:
    var: banner_message
```

`public: true` here is not a mechanism for passing inputs into a role. To pass inputs, use `vars` on the call as in the previous examples. For secret data, use Ansible Vault or a proper secrets source and avoid exposing it via `debug` or `--diff`.

### Handlers Can Be Defined Inside Roles, But You Cannot Call a Role as a Handler

A role can declare handlers in `handlers/main.yml`, and its tasks can `notify` them. Handlers from `roles:` and `import_role` are registered via static loading; handlers from `include_role` become available only after the corresponding dynamic call has executed. This matters if other tasks want to notify a role's handler.

Do not place `import_role` or `include_role` directly as a **handler**. If you need a handler with reusable logic, organize the handler inside a role (or use a supported task mechanism) and notify the appropriate handler name. Avoid colliding handler names across roles, as handler names are managed at play scope and can cause confusion.

## 8. Safety Checks Before Multi-Host Rollout

With `site.yml` and `inventory.ini` from the first example, the minimum verification workflow is:

```bash
# Verify static playbook syntax
ansible-playbook -i inventory.ini site.yml --syntax-check

# List tasks Ansible knows at parse time
ansible-playbook -i inventory.ini site.yml --list-tasks

# Preview changes and view diff on the web group
ansible-playbook -i inventory.ini site.yml --check --diff --limit web

# After reviewing results, run on the selected host group
ansible-playbook -i inventory.ini site.yml --limit web
```

In `--list-tasks`, Ansible can list statically imported tasks but **does not display the contents of dynamically included roles**. `--syntax-check` also does not prove that every dynamic include branch and runtime value is valid. `--check` only simulates according to each module's support level, so it does not replace integration testing. `--diff` can output sensitive configuration content; do not use it indiscriminately with secret data.

When rolling out across many machines, verify `hosts`, `--limit`, and consider `serial: 1` at the play level to process hosts one at a time; ensure SSH, `become` privileges, inventory, and Jinja2 variables are correct. Packaging into roles ensures hosts receive consistent configuration, while **role invocation order and conditions** still determine execution outcomes.

## 9. Common Errors and How to Fix Them

| Symptom | Common Cause | Fix |
|---|---|---|
| Putting `roles:` inside `tasks:` causes a structure error | `roles` is a play-level keyword, not a task action | Move `roles:` to play level or use `import_role`/`include_role` inside tasks |
| Using `loop` on `import_role` does not iterate as expected | Import calls are static | Use `include_role` with `loop` and set an explicit loop variable name |
| Running `--tags banner` skips tasks in a dynamic role | Tags on an include do not automatically propagate to child tasks | Use `apply.tags` along with a tag so the include is selected, or declare tags on tasks inside the role |
| `--list-tasks` does not show tasks of a dynamic role | `include_role` is not expanded at parse time | Distinguish static vs. dynamic and verify with a limited test run |
| A `when` on `import_role` behaves unexpectedly | Condition applies to each task and may be re-evaluated | Use `include_role` to decide once at the call site, or redesign the condition |
| Role variables are unavailable after `include_role` | Defaults to `public: false` | Pass data via `vars`, or explicitly expose with `public: true` if appropriate |
| `role '...' was not found` | Role is not installed or search path is wrong | Check `roles/` next to the playbook, `roles_path`, role name, or FQCN (`namespace.collection.role`) |
| Role looped multiple times overwrites the same file | Every iteration writes to the same destination | Parameterize destination paths/resource names per invocation |

## 10. Self-Practice Exercises

1. Create the `banner` role with `defaults/main.yml` and `tasks/main.yml` as shown in the example. Call it via `roles:` on the `web` group and record where the role's tasks appear relative to `pre_tasks` and `tasks`.
2. Switch the call to `import_role`, place it between two `debug` tasks, and compare `--list-tasks`. Add `when: enable_banner | default(false) | bool` to observe how the role is selected.
3. Switch to `include_role`; use `when` to skip the call; then test `--tags banner` with and without `apply.tags` to see how tag inheritance works.
4. If you have a `site_config` role accepting `site_name` and `site_port`, use `include_role` with `loop` to generate configurations for two different sites without overwriting each other.

**Self-check:** If a role must run after a connectivity check and before a verification step, do you choose `roles:`, `import_role`, or `include_role`? If the role runs unconditionally and all tasks should appear in `--list-tasks`, `import_role` fits. If deciding whether to run the role happens at that step and runtime data may change, `include_role` is a better fit.

## Official References

- [Ansible — Roles: structure, execution order, dependencies](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html)
- [ansible.builtin.import_role — Static role reuse](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/import_role_module.html)
- [ansible.builtin.include_role — Dynamic role reuse](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_role_module.html)
- [Ansible — Handlers and registration order](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)

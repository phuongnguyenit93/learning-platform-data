# Managing Variable Scope and the `public` Option by Version

## 1. Why Control Role Variable Scope?

In the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` track, Ansible is used to automate infrastructure configuration through inventory, target host connections, playbooks, modules, variables, and Jinja2 expressions. As systems grow, tasks are packaged into **roles** to apply the same workflow across many hosts. Problems arise when a role defines a variable name that collides with a play or another role: configuration may be silently overridden, change depending on role load order, or behave differently after upgrading `ansible-core`.

For example, two roles `web_server` and `reverse_proxy` both define a `listen_port` variable. If the value in one role's `vars/main.yml` is exposed to play scope, tasks elsewhere may read an unexpected value. Separating variables by scope, choosing the right role-loading mechanism, and understanding the `public` option make playbooks predictable, reusable, and testable before rolling out across multiple hosts.

After this lesson, you will be able to:

- Distinguish role default variables, internal role variables, variables passed into a role, and play/host variables.
- Explain how `roles:`, `ansible.builtin.import_role`, and `ansible.builtin.include_role` expose variables, including differences in **when** variables become available.
- Choose `public: true` or `public: false` appropriately for your `ansible-core` version, and verify the impact of `private_role_vars`.
- Design clear variable interfaces between roles, detect variable conflicts, and verify changes using `--syntax-check`, `--check`, and `--diff`.

## 2. Where Do Variables Live Inside a Role?

Consider an illustrative role with the following structure:

```text
roles/
└── demo_scope/
    ├── defaults/
    │   └── main.yml
    ├── vars/
    │   └── main.yml
    └── tasks/
        └── main.yml
```

`roles/demo_scope/defaults/main.yml`:

```yaml
---
demo_http_port: 8080
demo_server_name: demo.internal
```

`roles/demo_scope/vars/main.yml`:

```yaml
---
demo_config_path: /etc/demo-web/app.conf
```

`roles/demo_scope/tasks/main.yml`:

```yaml
---
- name: Hiển thị cấu hình mà role đang dùng
  ansible.builtin.debug:
    msg: >-
      Server={{ demo_server_name }},
      port={{ demo_http_port }},
      config={{ demo_config_path }}
```

In this role:

| Variable Source | Meaning | Recommended Usage |
| --- | --- | --- |
| `defaults/main.yml` | Role default values, with low precedence | Place parameters meant to be easily overridden by inventory, play, or role calls, such as service ports |
| `vars/main.yml` | Role variables with higher precedence than most inventory/play variables | Place internal implementation values that rarely change; avoid putting regularly customized parameters here |
| `vars:` on a play or role invocation | Values supplied by the role consumer | Pass explicit inputs, such as `demo_http_port: 9090` |
| `group_vars/`, `host_vars/`, inventory | Variables bound to host groups or specific hosts | Hold configurations that vary by environment, cluster, or host |
| `register`, `set_fact` | Values produced during task execution, bound to the host | Use for execution results; do **not** assume these are isolated by `public: false` |

**Two separate questions must be kept distinct:**

1. *Can the role read the variables?* Tasks inside `demo_scope` can read `demo_http_port` and `demo_config_path` from the role itself, even when the role is loaded with `public: false`.
2. *Can tasks outside the role read those variables?* That depends on how the role is called, `public`, Ansible configuration, version, and other variable sources in the play.

`public` controls **whether variables from the role's `defaults/` and `vars/` are exposed to play scope**. It does not create a sandbox, nor does it alter Ansible's variable precedence order.

## 3. Three Ways to Call a Role and When Variables Are Exposed

| Invocation Method | How the Role Is Loaded | When `defaults/` and `vars/` Can Be Exposed to the Play | Default Behavior to Remember |
| --- | --- | --- | --- |
| `roles:` at play level | Static, processed during playbook parsing | Immediately during playbook parsing if configuration permits exposure | Governed by `DEFAULT_PRIVATE_ROLE_VARS`; role tasks run before the play's `tasks:` section |
| `ansible.builtin.import_role` | Static, expanded during playbook parsing | During playbook parsing; may be visible **even before the import statement's position** | Since `ansible-core 2.17`, `public` can be set; default depends on `DEFAULT_PRIVATE_ROLE_VARS` |
| `ansible.builtin.include_role` | Dynamic, loaded when execution reaches the task | **After** the include task actually executes, if `public: true` | `public: false` by default; only subsequent tasks see the newly exposed variables |

A common point of confusion: **execution order is not the same as when variables are loaded**. With `import_role`, the role's tasks still run at the import position, yet exposed role variables can be visible to tasks appearing before the import in the same play. With `include_role`, exposed variables appear for subsequent tasks only after the include task executes.

### Version Milestones to Remember

| Version | Key Change | Maintenance Impact |
| --- | --- | --- |
| Ansible 2.7 | `include_role` added the `public` option, defaulting to `false` | Allows exposing `defaults/` and `vars/` to tasks following a dynamic call |
| Prior to `ansible-core 2.15` | `vars:` passed directly to an item in `roles:` could be promoted to play scope, both before and after the role depending on configuration | Older playbooks may have inadvertently relied on role-level parameters as shared play variables |
| From `ansible-core 2.15` | `vars:` on individual `roles:` items no longer leaks into the play in the legacy manner | When upgrading, tasks outside a role should not rely on parameters passed solely to that role |
| From `ansible-core 2.17` | `import_role` added the `public` option; defaults to `DEFAULT_PRIVATE_ROLE_VARS` | Allows setting `public: true/false` per import, independent of the global default |

**Note:** The 2.15 milestone refers to **`vars:` attached to an entry under `roles:`**; it does not mean all values in `defaults/main.yml` and `vars/main.yml` became private. Those are two separate mechanisms. On versions older than 2.17, do not add `public` to `import_role` as that parameter is unsupported; use `private_role_vars` configuration or reorganize variables after checking your version.

## 4. Experiment 1: `include_role` with `public: false` and `public: true`

Keep the `demo_scope` role from section 2. Create a test playbook `probe_include.yml`:

```yaml
---
- name: Quan sát phạm vi biến khi include động
  hosts: localhost
  gather_facts: false

  tasks:
    - name: Trước khi include
      ansible.builtin.debug:
        msg: "{{ demo_config_path | default('CHUA_CO') }}"

    - name: Nạp role nhưng không công bố biến role
      ansible.builtin.include_role:
        name: demo_scope
        public: false

    - name: Sau include riêng tư
      ansible.builtin.debug:
        msg: "{{ demo_config_path | default('CHUA_CO') }}"

    - name: Nạp role và công bố biến
      ansible.builtin.include_role:
        name: demo_scope
        public: true

    - name: Sau include công khai
      ansible.builtin.debug:
        msg: "{{ demo_config_path | default('CHUA_CO') }}"
```

Run on a control node with Ansible installed (no SSH to another host required):

```bash
ansible-playbook -i 'localhost,' -c local probe_include.yml
```

**Expected output** when no other source defines `demo_config_path`:

| `debug` Task | Output Received | Explanation |
| --- | --- | --- |
| Before include | `CHUA_CO` | Role has not been dynamically loaded yet |
| After private include (`public: false`) | `CHUA_CO` | Role can still use its own variables internally without exposing them to the play |
| After public include (`public: true`) | `/etc/demo-web/app.conf` | Variables from `vars/main.yml` are exposed starting when the include runs |

If `public` is omitted from `include_role`, its default value is `false`. If `when: false` skips the include task, even `public: true` will not make the variables appear because the role was never actually included.

This experiment intentionally uses the Jinja2 `default('CHUA_CO')` filter to observe undefined variables without failing the playbook with an "undefined variable" error.

## 5. Experiment 2: `import_role` Exposes Variables at Playbook Parse Time

On **`ansible-core 2.17` or later**, create `probe_import.yml`:

```yaml
---
- name: Quan sát phạm vi biến của import tĩnh
  hosts: localhost
  gather_facts: false

  tasks:
    - name: Đọc biến trước vị trí import
      ansible.builtin.debug:
        msg: "{{ demo_config_path | default('CHUA_CO') }}"

    - name: Import role, công bố biến ra play
      ansible.builtin.import_role:
        name: demo_scope
        public: true

    - name: Đọc biến sau vị trí import
      ansible.builtin.debug:
        msg: "{{ demo_config_path | default('CHUA_CO') }}"
```

Run:

```bash
ansible-playbook -i 'localhost,' -c local probe_import.yml
```

When the role is exposed and no colliding variable exists elsewhere, **both tasks before and after the import** read `/etc/demo-web/app.conf`. The role is loaded statically during playbook parsing, even though its tasks still run at the import position. This is a critical scoping difference compared to `include_role`.

Change `public: true` to `public: false` and re-run in a standalone play: both `debug` tasks receive `CHUA_CO`, while the task inside the role still reads `demo_config_path`. Do not put two imports with different `public` values in the same play to test scope: a public import can place the variable in play scope and mask the result of the private import.

### What About `roles:` at Play Level?

```yaml
---
- name: Gọi role ở cấp play
  hosts: localhost
  gather_facts: false
  pre_tasks:
    - name: Có thể quan sát biến của role tĩnh
      ansible.builtin.debug:
        msg: "{{ demo_config_path | default('CHUA_CO') }}"
  roles:
    - demo_scope
  tasks:
    - name: Tác vụ sau role
      ansible.builtin.debug:
        msg: "{{ demo_http_port }}"
```

With `private_role_vars = false` (the default in modern Ansible configurations), variables from `defaults/` and `vars/` of static roles are typically exposed during playbook parsing, so `pre_tasks` can see them. If `private_role_vars = true` is enabled, do not rely on role variables automatically appearing outside the role.

## 6. `DEFAULT_PRIVATE_ROLE_VARS` Configuration and Its Relationship to `public`

Ansible provides the `DEFAULT_PRIVATE_ROLE_VARS` setting, declared in `ansible.cfg` as `private_role_vars`:

```ini
[defaults]
private_role_vars = True
```

You can also use the `ANSIBLE_PRIVATE_ROLE_VARS` environment variable. Its default is `False`. Setting it to `True` instructs Ansible to restrict static roles from exposing their variables to the play. Starting in `ansible-core 2.17`, the `public` parameter on `import_role` allows overriding this default per import. For `include_role`, specify `public` explicitly whenever you want to change the `false` default.

Commands to inspect the active configuration:

```bash
ansible --version
ansible-config dump | grep DEFAULT_PRIVATE_ROLE_VARS
ansible-config dump --only-changed
```

`ansible --version` confirms the `ansible-core` version and active config file path. `ansible-config dump` verifies effective values rather than assuming an `ansible.cfg` file was loaded. In multi-host environments, align Ansible versions and configurations across control nodes or inside pipeline execution environments.

| Scenario | Correct Interpretation |
| --- | --- |
| `include_role` without `public` | Role's `defaults/vars` are not exposed to the play by default |
| `include_role: {name: demo_scope, public: true}` | Variables are available to subsequent tasks **after the include runs** |
| `import_role` on `ansible-core >= 2.17` with `public: false` | Keeps `defaults/vars` scoped to the role; does not expose them from this import |
| `import_role` on `ansible-core >= 2.17` with `public: true` | Exposes variables during playbook parsing, even to preceding tasks |
| `import_role` without `public` | Follows `DEFAULT_PRIVATE_ROLE_VARS`; do not assume it behaves like `include_role` |
| `roles:` at play level | Static mechanism; governed by `DEFAULT_PRIVATE_ROLE_VARS` and version-specific `vars:` rules |

**Scope and precedence are two independent axes.** `public: true` determines whether a role variable is visible outside the role; when multiple sources define the same name, variable precedence still decides which value wins. Values in `defaults/` have low precedence, whereas values in role `vars/` have higher precedence than many inventory and play variables. For instance, if `demo_http_port` is only in `defaults/main.yml`, you can override it via `host_vars`. If the same name is placed in `vars/main.yml`, customization from `host_vars` normally cannot override it.

## 7. Avoiding Implicit Dependencies Between Roles

Suppose a playbook configures an application and a health check on the same set of hosts. An error-prone pattern is letting `configure_healthcheck` implicitly read `app_http_port` accidentally exposed by `deploy_app`. Switching from `import_role` to `include_role` (which defaults to `public: false`) or enabling `private_role_vars` can suddenly break the health check.

Put shared values in an intentional source and pass them explicitly to each role:

```yaml
---
- name: Cấu hình ứng dụng và health check nhất quán
  hosts: app_servers
  become: true
  vars:
    service_listen_port: 8443
  tasks:
    - name: Triển khai ứng dụng
      ansible.builtin.include_role:
        name: deploy_app
        public: false
      vars:
        app_http_port: "{{ service_listen_port }}"

    - name: Cấu hình kiểm tra sức khỏe
      ansible.builtin.include_role:
        name: configure_healthcheck
        public: false
      vars:
        healthcheck_port: "{{ service_listen_port }}"
```

Here `service_listen_port` is the **play-level configuration contract**, while `app_http_port` and `healthcheck_port` are inputs to the two roles. Changing how one role is loaded will not break the other role's input. In real projects, `service_listen_port` can be placed in `group_vars/app_servers.yml` to configure per inventory group.

Recommended conventions:

- Prefix variable names by role or application, e.g., `nginx_listen_port`, `postgres_data_dir`, instead of generic names like `port` or `path`.
- Place user-customizable parameters in `defaults/main.yml`; reserve `vars/main.yml` for internal values that rarely need overriding.
- Pass required parameters directly at `roles:`/`include_role`/`import_role` or via play and inventory variables, rather than relying on accidentally exposed variables.
- Only use `public: true` when there is a deliberate need to share `defaults/vars` into the play and that interface is documented.

### `public: false` Does Not Isolate All Data

`public` only controls exposing variables in the role's `defaults/` and `vars/`. For example, if inside a role you have:

```yaml
- name: Lưu địa chỉ dịch vụ cho host
  ansible.builtin.set_fact:
    demo_service_endpoint: "{{ inventory_hostname }}:{{ demo_http_port }}"
```

then `demo_service_endpoint` is a host-bound result variable and can still be read by tasks outside the role after `set_fact` executes, even when the role was called with `public: false`. Likewise, `register` results and facts do not automatically become private via `public`. Treat them as data affecting host scope; choose sufficiently distinctive names to prevent collisions.

**Security:** `public: false` is not a secret-protection mechanism. Passwords or tokens still require Ansible Vault or an appropriate secrets manager; use `no_log: true` for tasks at risk of logging secrets, and manage access controls on inventory and CI/CD. Never treat a variable hidden from play scope as encrypted.

## 8. Common Issues When Upgrading Ansible

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Task after `include_role` reports undefined variable | `include_role` defaults to `public: false`, or include was skipped by `when` | Declare inputs at play/inventory level; only use `public: true` if role variables truly must be exposed after the include |
| Task **before** `import_role` sees role variables | Static import exposes `defaults/vars` at playbook parse time | Switch to `public: false` (if >= 2.17), or adjust `private_role_vars`; avoid relying on implicit variable ordering |
| `ERROR! Invalid options for import_role: public` | Control node runs `ansible-core` older than 2.17 | Check version; remove unsupported parameter or plan an upgrade |
| After upgrading to 2.15, playbook no longer reads a variable passed to a `roles:` item | Non-leaking `vars:` behavior for role items enforced since 2.15 | Promote shared values to play/inventory variables and pass them explicitly where needed |
| Inventory values fail to override role configuration | Role defines the value in `vars/main.yml`, outranking inventory variables | Move configurable parameters down to `defaults/main.yml` and check colliding variable sources |
| Role works standalone but breaks when combined with other roles | Un-namespaced variable names; static role exposes generic variables | Prefix variable names, declare inputs explicitly, consider `public: false` |

When diagnosing, ask in order: **Where is the variable declared? Is the role loaded statically or dynamically? What are `public` and `private_role_vars`? Is the variable read before or after the role runs? Is there another variable source with the same name or higher precedence?**

## 9. Self-Check Exercises

Work inside the directory containing the `demo_scope` role and the example playbooks:

1. Run `ansible --version` and note the `ansible-core` version. Run `ansible-config dump | grep DEFAULT_PRIVATE_ROLE_VARS` and identify the active setting.
2. Run `probe_include.yml`. Explain why the `public: false` call can still read variables **inside the role** while the `debug` task outside does not see `demo_config_path`.
3. If using `ansible-core >= 2.17`, run `probe_import.yml` with `public: true`, then switch to `public: false`. Inspect the `debug` task **before the import position**. Explain why the output can change even though task execution order did not change.
4. Set `demo_http_port: 9090` in play vars, re-run the role, and compare with the default 8080. Then move `demo_http_port` from `defaults/main.yml` to `vars/main.yml` to observe the impact of variable precedence; revert it to `defaults/` afterward.
5. Extend the `deploy_app` and `configure_healthcheck` example to read the same `service_listen_port` from inventory. Ensure results do not depend on whether the other role uses `public`.

Playbook verification commands before applying to real infrastructure:

```bash
ansible-playbook -i 'localhost,' -c local probe_include.yml --syntax-check
ansible-playbook -i 'localhost,' -c local probe_include.yml --check --diff
ansible-playbook -i 'localhost,' -c local probe_import.yml --syntax-check
```

`--syntax-check` validates syntax and playbook parseability; it does **not** prove all variable values will be valid at runtime. `--check` simulates changes on modules supporting check mode; `--diff` shows diffs on modules supporting diff mode. For examples using only `debug`, you can run directly against `localhost` to observe outputs without altering target configuration. When applying to real hosts, combine host targeting via `--limit` and verify rerun results to ensure consistency.

**Self-assessment questions:**

- Why does `include_role.public: true` only let subsequent tasks read variables, whereas `import_role.public: true` can let preceding tasks read them as well?
- How can upgrading from `ansible-core 2.14` to `2.15` affect variables passed via `vars:` under `roles:`?
- Why can `public: false` not replace Vault, and why can `set_fact` still expose data outside a role?

## 10. Operational Takeaways

Use role variables to configure work **inside the role**, use play/inventory variables and explicit parameters for contracts between roles, and set `public` deliberately when exposing `defaults/vars`. Always check your `ansible-core` version: `include_role.public` arrived in 2.7, `import_role.public` arrived in 2.17, and `vars:` scoping under `roles:` changed in 2.15. These are key checkpoints when upgrading Ansible, reusing collections/roles, or running the same playbook across multiple environments.

### Official References

- [Ansible: Roles and role reuse](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html)
- [`ansible.builtin.include_role`: `public` option](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_role_module.html)
- [`ansible.builtin.import_role`: `public` option from ansible-core 2.17](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/import_role_module.html)
- [Ansible configuration: `DEFAULT_PRIVATE_ROLE_VARS`](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible: Variable precedence and variable scoping](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)

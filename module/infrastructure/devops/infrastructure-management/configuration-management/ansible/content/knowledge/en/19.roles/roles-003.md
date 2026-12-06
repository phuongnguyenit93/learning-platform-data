# Declaring Input Variables and Default Values in Ansible Roles

In Ansible, a **role** packages tasks, handlers, templates, and variables into a reusable configuration unit. To use the same role across multiple hosts or environments, we must clearly distinguish **default values provided by the role** from **input values passed by the caller**. For instance, a role configuring Nginx can default to port `8080`, while production hosts require port `80` without editing the role's code.

This lesson belongs to the **Roles** section of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. It is a foundational skill for automating consistent infrastructure configuration with Ansible: combining inventory, playbooks, modules, Jinja2 variables, and roles before expanding into collections, Vault, and change verification workflows.

## 1. What Will You Be Able to Do After This Lesson?

- Declare customizable parameters in `roles/<role_name>/defaults/main.yml`.
- Know when to use `defaults/main.yml`, `vars/main.yml`, or variables from inventory/playbook.
- Pass variables into a role via `roles:`, `include_role`, `group_vars`, and `host_vars`.
- Understand which source wins when the same variable name appears in multiple places.
- Document and validate a role's input contract using `meta/argument_specs.yml`.
- Avoid common pitfalls with data types, empty values, secret variables, and dictionary structures.

## 2. How Does a Role Receive Inputs?

Think of a role as a configuration component with an **input interface**. The role declares clearly named variables; tasks and templates read those variables. When using the role, the playbook or inventory supplies appropriate values for each host group.

```mermaid
flowchart LR
    A[defaults/main.yml<br/>Default values] --> D[Effective variables in role]
    B[group_vars, host_vars<br/>Per-host configuration] --> D
    C[Playbook / role parameters<br/>Values at invocation] --> D
    D --> E[tasks/main.yml]
    D --> F[templates/*.j2]
    E --> G[Target host state]
    F --> G
```

The diagram shows the **sources providing values**; it does not imply all sources have equal priority. Ansible determines the final value based on *variable precedence* rules, covered in section 5.

Typical structure of a role:

```text
roles/
└── nginx_site/
    ├── defaults/
    │   └── main.yml          # Public overridable values
    ├── vars/
    │   └── main.yml          # High-priority internal variables, if needed
    ├── tasks/
    │   └── main.yml          # Configuration steps
    ├── templates/
    │   └── site.conf.j2      # Config template using variables
    ├── handlers/
    │   └── main.yml          # Actions when config changes
    └── meta/
        └── argument_specs.yml # Input specification and validation (optional)
```

A role does not have to contain every directory. Ansible automatically loads `main.yml` from standard role directories when the role is used.

### How Do `defaults/main.yml` and `vars/main.yml` Differ?

| Criterion | `defaults/main.yml` | `vars/main.yml` |
|---|---|---|
| Primary purpose | Declare default configuration for role users to customize | Declare role variables with high precedence |
| Precedence | Very low; inventory, play, and most other variable sources can override it | Higher than inventory and play vars; overriding is usually harder |
| Values to place here | Ports, deployment paths, service names, feature toggles | Constants or internal details that truly require high precedence |
| Recommendation | Default location for public input parameters | Use intentionally; do not place customizable configuration here |

For example, if you set `nginx_site_port: 8080` in `vars/main.yml`, declaring `nginx_site_port: 80` in `group_vars` **will not override** that value. This is a common reason a role appears to "ignore variables."

> **Design principle:** Variables representing caller configuration choices should be declared in `defaults/main.yml`. Prefix them with the role name, such as `nginx_site_port` instead of `port`, to reduce naming conflicts between roles.

## 3. End-to-End Example: A Role Deploying an Nginx Website

Suppose we manage a group of Linux hosts reachable from Ansible. We build the `nginx_site` role to install Nginx, create a static page, and render an HTTP server configuration. The example assumes the distribution provides a `nginx` service and loads configurations from `/etc/nginx/conf.d/*.conf`; adjust if your environment uses a different layout.

### Step 1 — Declare Default Values

File `roles/nginx_site/defaults/main.yml`:

```yaml
---
nginx_site_server_name: "example.internal"
nginx_site_port: 8080
nginx_site_document_root: "/srv/nginx-site"
nginx_site_index_message: "Trang được quản lý bằng Ansible"
```

Here `nginx_site_port` is an integer; `nginx_site_server_name`, `nginx_site_document_root`, and `nginx_site_index_message` are strings. Callers can change just the port or the entire set of parameters without modifying the role.

### Step 2 — Read Variables in Tasks

File `roles/nginx_site/tasks/main.yml`:

```yaml
---
- name: Kiểm tra cổng HTTP hợp lệ
  ansible.builtin.assert:
    that:
      - "nginx_site_port | int >= 1"
      - "nginx_site_port | int <= 65535"
    fail_msg: "nginx_site_port phải nằm trong khoảng 1..65535"

- name: Cài đặt Nginx
  ansible.builtin.package:
    name: nginx
    state: present

- name: Tạo thư mục chứa website
  ansible.builtin.file:
    path: "{{ nginx_site_document_root }}"
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Tạo trang index
  ansible.builtin.copy:
    content: "{{ nginx_site_index_message }}\n"
    dest: "{{ nginx_site_document_root }}/index.html"
    owner: root
    group: root
    mode: "0644"

- name: Triển khai cấu hình virtual host
  ansible.builtin.template:
    src: site.conf.j2
    dest: "/etc/nginx/conf.d/{{ nginx_site_server_name }}.conf"
    owner: root
    group: root
    mode: "0644"
  notify: Reload nginx

- name: Bật và khởi động Nginx
  ansible.builtin.service:
    name: nginx
    enabled: true
    state: started
```

`{{ ... }}` expressions retrieve variable values using Jinja2 syntax. The `assert` task catches out-of-range ports right inside the role. `package`, `file`, `copy`, `template`, and `service` are Ansible modules that enforce the desired state; when inputs remain unchanged, the tasks are designed to avoid reporting unnecessary changes.

### Step 3 — Reference Variables in Templates and Handlers

File `roles/nginx_site/templates/site.conf.j2`:

```nginx
server {
    listen {{ nginx_site_port }};
    server_name {{ nginx_site_server_name }};
    root {{ nginx_site_document_root }};
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

File `roles/nginx_site/handlers/main.yml`:

```yaml
---
- name: Reload nginx
  ansible.builtin.service:
    name: nginx
    state: reloaded
```

When `nginx_site_port` or `nginx_site_server_name` causes the template to change, the `template` task notifies the handler. The handler typically runs at the end of the corresponding execution section and is triggered only when the task reports `changed`.

### Step 4 — Call the Role with Different Variable Sources

To use all default values, `site.yml` only needs:

```yaml
---
- name: Triển khai website
  hosts: webservers
  become: true
  roles:
    - nginx_site
```

If the entire `webservers` group uses a different port, declare it in `group_vars/webservers.yml` alongside the playbook or in the appropriate inventory location:

```yaml
---
nginx_site_port: 8081
nginx_site_server_name: "staging.example.internal"
```

The role will now pick port `8081` instead of the default `8080`. Unoverridden variables such as `nginx_site_document_root` continue to use the values in `defaults/main.yml`. You can use `host_vars/<hostname>.yml` to customize individual machines.

If you only want to pass values right where the role is invoked, there are two common ways:

```yaml
# site.yml: declared directly as role parameters
---
- name: Website production
  hosts: webservers
  become: true
  roles:
    - role: nginx_site
      nginx_site_port: 80
      nginx_site_server_name: "www.example.internal"
```

```yaml
# site.yml: dynamically invoke role in the tasks list
---
- name: Website staging
  hosts: webservers
  become: true
  tasks:
    - name: Dùng role với tham số cho lần gọi này
      ansible.builtin.include_role:
        name: nginx_site
      vars:
        nginx_site_port: 9090
        nginx_site_server_name: "preview.example.internal"
```

Besides `include_role` (dynamic loading at runtime), Ansible also provides `import_role` (static loading during playbook parsing). Both can accept variables attached to the role invocation task; choose the one matching your execution order and playbook conditional requirements.

## 4. Distinguishing "Required Inputs" from "Inputs with Defaults"

Not every parameter has a safe value that can be guessed automatically. For example, a backup role must know the destination directory from the caller. Without a target path, the role should stop with a clear error.

| Input Type | How to Declare | Example |
|---|---|---|
| Has default | Place variable in `defaults/main.yml` | `nginx_site_port: 8080` |
| Caller-required | Omit default for the variable; mark `required: true` in argument spec, or check with `assert` | `backup_destination` |
| Optional / skippable | Use an appropriate default or `default(omit)` on module parameters when needed | `owner: "{{ file_owner | default(omit) }}"` |

For roles written to be shared across a team, document the input contract with `meta/argument_specs.yml` (supported since **ansible-core 2.11**):

```yaml
# roles/nginx_site/meta/argument_specs.yml
---
argument_specs:
  main:
    short_description: Triển khai website tĩnh với Nginx
    options:
      nginx_site_server_name:
        type: str
        required: false
        default: "example.internal"
        description: Tên host trong virtual host Nginx.
      nginx_site_port:
        type: int
        required: false
        default: 8080
        description: Cổng TCP mà virtual host lắng nghe.
      nginx_site_document_root:
        type: str
        required: false
        default: "/srv/nginx-site"
        description: Đường dẫn thư mục nội dung website.
      nginx_site_index_message:
        type: str
        required: false
        default: "Trang được quản lý bằng Ansible"
        description: Nội dung hiển thị trên trang index.
```

Ansible automatically inserts an argument validation step against the specification when the role runs. For a required parameter, you can write:

```yaml
# Example inside argument_specs for another backup role
backup_destination:
  type: str
  required: true
  description: Target path that must be provided by the caller.
```

**Two things to remember:**

1. `default:` in an argument spec is informational/validation metadata; **the actual runtime default value of the role variable must still be declared in `defaults/main.yml`**. Keep both synchronized so documentation does not say one thing while the role does another.
2. Checking `type` may accept convertible values, but **does not guarantee casting the underlying variable when tasks use it**. Therefore, you still need to validate business rules such as valid port ranges and intentionally apply filters like `| int` or `| bool`.

If a variable already has a value in `defaults/main.yml`, `required: true` cannot force callers to pass a separate value: the variable is already defined. To force callers to provide it, omit the default and specify the input requirement clearly.

## 5. When Multiple Places Declare the Same Variable: Which Source Wins?

Ansible follows variable precedence rules (*variable precedence*). You can remember a **simplified order, from lowest to highest**, as follows:

```text
role defaults
    ↓
inventory group_vars / host_vars
    ↓
play vars / vars_files
    ↓
role vars
    ↓
block vars, task vars, include_vars, set_fact ...
    ↓
role parameters / include parameters
    ↓
extra vars (-e)
```

This diagram illustrates common sources; the full precedence order further distinguishes inventory from playbook variables, `group_vars` from `host_vars`, facts, and include types. Do not assume variables are automatically "merged": if two sources declare the same **variable name**, the higher-precedence source normally replaces the value of the lower-precedence one.

Consider `nginx_site_port` in the example:

| Source | Value | Result if This Is the Highest Declared Source |
|---|---:|---:|
| `roles/nginx_site/defaults/main.yml` | `8080` | `8080` |
| `group_vars/webservers.yml` | `8081` | `8081` |
| Role parameter under `roles:` | `80` | `80` |
| Extra vars when running playbook | `7070` | `7070` |

Example command for the final override:

```bash
ansible-playbook -i inventory.ini site.yml -e 'nginx_site_port=7070'
```

Note that `key=value` syntax for extra vars can pass values in as strings; if you need to preserve exact numbers, booleans, or YAML structures, use a YAML (`-e @override.yml`) or JSON variable file. Wherever placed, avoid using `-e` as the routine configuration mechanism for a team, since its very high precedence easily masks inventory values.

### Why Does Overriding a Dictionary Sometimes Lose Keys?

Suppose a role declares:

```yaml
# defaults/main.yml
app_options:
  timeout: 30
  retries: 3
```

But inventory only sets:

```yaml
# group_vars/webservers.yml
app_options:
  timeout: 60
```

With default variable override behavior, `app_options` from inventory replaces the entire role dictionary; the `retries` key is lost. When controlled merging is needed, separate two variable names and use the `combine` filter:

```yaml
# defaults/main.yml
app_default_options:
  timeout: 30
  retries: 3
app_options_override: {}
```

```yaml
# group_vars/webservers.yml
app_options_override:
  timeout: 60
```

```yaml
# Used where merged configuration is needed
app_effective_options: >-
  {{ app_default_options | combine(app_options_override, recursive=True) }}
```

The result is `timeout: 60`, `retries: 3`. Using two variable names keeps the input contract clear and avoids relying on global dictionary-merging settings.

## 6. Are Jinja2 Defaults Different from Role Defaults?

**Yes.** `defaults/main.yml` declares default input variables for the entire role; the Jinja2 filter `default(...)` only picks a fallback value at the specific spot where an expression is evaluated.

```jinja2
{{ nginx_site_port | default(8080) }}
```

This expression uses `8080` if `nginx_site_port` **is undefined**. It does not replace port `0` or an empty string that was explicitly passed in.

```jinja2
{{ nginx_site_port | default(8080, true) }}
```

The second argument `true` tells Jinja2 to fall back even when the current value is *falsy* (`0`, `false`, `''`, ...). This can mask invalid inputs: for example, `0` is an invalid port and should trigger an error, not silently turn into `8080`.

For a module with a genuinely optional parameter, you can use `omit` so Ansible **does not pass** that parameter:

```yaml
- name: Tạo thư mục với owner tùy chọn
  ansible.builtin.file:
    path: /srv/app
    state: directory
    owner: "{{ app_file_owner | default(omit) }}"
```

For public parameters used across multiple tasks and templates, prefer declaring them centrally in `defaults/main.yml`; reserve the `default` filter for specific local situations with a clear reason.

## 7. Guidelines for Designing Reusable and Safe Roles

1. **Namespace variable names by role.** `nginx_site_port` expresses origin much better than `port`; this reduces bugs when multiple roles define similarly named variables.
2. **Defaults must be sensible and harmless.** Values that genuinely depend on production should be supplied by inventory. Do not invent defaults for data the role cannot safely guess.
3. **Preserve proper YAML types.** Use `true`/`false` for booleans, `[]` for lists, `{}` for dictionaries; quote strings that YAML could misinterpret or that contain special characters. Quote file permissions as strings like `"0644"`.
4. **Validate early.** Use `meta/argument_specs.yml` for data types and required fields; use `assert` for specific constraints such as port numbers, lengths, parameter combinations, or valid paths.
5. **Do not put plaintext secrets in defaults.** Passwords, tokens, and private keys belong in a secure source—typically variables encrypted with Ansible Vault and supplied via inventory or managed variables. When a task might print secrets to logs, apply `no_log: true` selectively.
6. **Do not abuse `vars/main.yml` or `set_fact` to "lock" inputs.** Both have higher precedence than many inventory configurations. If users need to customize a value, keep it in `defaults/main.yml`.
7. **Document every input.** State its purpose, type, default, allowed range, and example values. If `argument_specs.yml` is present, update it alongside defaults and tasks.

## 8. Checking Before Applying and Verifying Results

Using the example above, suppose you create an inventory `inventory.ini`:

```ini
[webservers]
web01 ansible_host=192.0.2.10
```

The address `192.0.2.10` is illustrative; replace it with a real machine and verify SSH access, `become` privileges, and required packages before practicing.

Run in order:

```bash
# Detect playbook/role structural errors before execution
ansible-playbook -i inventory.ini site.yml --syntax-check

# Preview impact and view config differences (if supported by modules)
ansible-playbook -i inventory.ini site.yml --check --diff

# Deploy to hosts in inventory
ansible-playbook -i inventory.ini site.yml
```

In check mode, some tasks or modules cannot fully simulate changes, especially when one step depends on a file or package created by a prior step. Hence, `--check` output is an impact-assessment signal, not an absolute guarantee that a real run will succeed.

When testing a role that takes variables, verify at minimum these cases: passing no parameters uses `defaults`; passing values via `group_vars` overrides defaults; passing role parameters directly at invocation overrides inventory values; invalid inputs are rejected; re-running with the same data produces no unexpected changes. For roles handling secrets, do not enable `--diff` on tasks that could leak sensitive data.

### Self-Check Exercises

1. From the `nginx_site` role, create two inventory groups `staging` and `production`, setting `nginx_site_port` to `8081` and `80` respectively. Keep the role unchanged; predict the port for each group before running.
2. Move `nginx_site_port` from `defaults/main.yml` to `vars/main.yml`, keeping the inventory value `8081`. Observe why inventory can no longer override it; then move the variable back to `defaults`.
3. Pass `nginx_site_port: 70000` into the role. Inspect the `assert` failure, fix it to a valid port, and re-run `--check --diff`.

**Conclusion:** Good role design starts with a small, clear input contract: public variables have defaults in `defaults/main.yml`, required inputs are documented and validated, inventory determines differences between hosts, and the playbook can override values for a specific invocation. That way, the same role can operate across multiple environments without copying or editing tasks directly.

## References

- [Ansible Community Documentation — Roles](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html): role structure, passing variables, and `meta/argument_specs.yml`.
- [Ansible Community Documentation — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): variable precedence rules, declaring and using variables in playbooks.
- [Ansible Community Documentation — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): managing sensitive data when automating configuration.

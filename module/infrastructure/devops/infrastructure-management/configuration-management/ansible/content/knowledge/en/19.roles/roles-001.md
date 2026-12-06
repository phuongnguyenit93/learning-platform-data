# Structure of `tasks`, `handlers`, `templates`, `files`, `defaults`, `vars`, and `meta` in Ansible Roles

## 1. Why Organize Configuration into Roles?

When a playbook must install packages, create directories, deploy configuration files, start services, and maintain configuration across multiple machines, writing every operation in a single YAML file quickly becomes hard to read and hard to reuse. An **Ansible role** groups the components of a single infrastructure responsibility into a conventional directory structure. For example, a `webapp` role is responsible for preparing a web server; the playbook only needs to declare the target hosts and call that role.

In infrastructure configuration management with Ansible, the role structure helps:

- **Separate responsibilities:** execution tasks, change-reactive actions, templates, static files, and configuration variables each have their own place.
- **Enable reuse:** the same role can be applied to staging and production environments through different configuration values.
- **Maintain consistency:** every machine in the same group is brought to the desired state using idempotent Ansible modules.
- **Control changes:** you can run syntax checks, dry-run predictions (`--check`), and view diffs (`--diff`) before applying changes across multiple machines.

After this lesson, you will be able to read an existing role, choose the right directory to add a change, and build a small role from scratch with `tasks`, `handlers`, `templates`, `files`, `defaults`, `vars`, and `meta`.

## 2. Standard Directory Tree and the Role of Each Component

Consider a project with a `site.yml` playbook and a `webapp` role:

```text
ansible-project/
├── inventory.ini
├── site.yml
└── roles/
    └── webapp/
        ├── tasks/
        │   └── main.yml
        ├── handlers/
        │   └── main.yml
        ├── templates/
        │   └── site.conf.j2
        ├── files/
        │   └── index.html
        ├── defaults/
        │   └── main.yml
        ├── vars/
        │   └── main.yml
        └── meta/
            └── main.yml
```

| Component | What Does It Contain? | Key Rules to Remember |
|---|---|---|
| `tasks/main.yml` | List of tasks to install and configure resources | Default entry point for tasks in the role, executed in order |
| `handlers/main.yml` | Tasks that handle change events, usually service reload/restart | Regular tasks use `notify` to request a handler run when a change occurs |
| `templates/` | Jinja2 template files, typically ending in `.j2` | The `ansible.builtin.template` module renders content from variables before writing to the target host |
| `files/` | Static files to copy verbatim | The `ansible.builtin.copy` module can source files relative to this directory |
| `defaults/main.yml` | Default configuration values for the role | Low variable precedence, suitable as a customization interface for role consumers |
| `vars/main.yml` | Role variables with higher precedence than `defaults` | Suitable for internal values; avoid placing parameters here that need flexible overrides |
| `meta/main.yml` | Metadata and list of role dependencies | Use `dependencies` when a role must run after dependent roles; metadata also supports role distribution |

This is a **directory convention** that Ansible automatically recognizes when loading a role; you do not need to declare paths to each `main.yml` file. Unused directories can be omitted. A role can also include additional files such as `tasks/install.yml`, `tasks/configure.yml`, or multiple templates and invoke them from `tasks/main.yml`.

A role can reside in the project's `roles/` directory, in a path configured via `roles_path`, or inside an Ansible collection. The internal structure of a role follows the same principles.

## 3. Execution Flow: From Playbook to Handler

Example of a playbook calling a role:

```yaml
# site.yml
---
- name: Cau hinh cac may chu web
  hosts: webservers
  become: true
  roles:
    - role: webapp
      webapp_listen_port: 8080
```

When this play runs, Ansible loads the role and related variables, executes the tasks in `tasks/main.yml` sequentially, and records handlers notified by tasks with a `changed` status. Handlers usually run at the play's handler synchronization points, including at the end of the play's task section. You can force them to run earlier with `meta: flush_handlers` when genuinely needed.

```mermaid
flowchart TD
    A[Playbook declares role webapp] --> B[Load defaults, vars, and metadata]
    B --> C[Run tasks/main.yml]
    C --> D{Task changed and notify?}
    D -- Yes --> E[Queue handler]
    D -- No --> F[Run next task]
    E --> F
    F --> G[Reach handler execution point]
    G --> H[Execute each notified handler]
```

**Important distinction:** `tasks` are steps that check and maintain state on every run; `handlers` are steps that react to actual changes. For example, modifying an Nginx configuration file can trigger an Nginx reload, but Nginx should not be reloaded if the file remains unchanged.

## 4. Complete Example: An Nginx Configuration Role on Ubuntu/Debian

We will build a `webapp` role that installs Nginx, creates the web directory, uploads a static HTML page, generates a virtual host configuration from Jinja2, and reloads Nginx when the configuration changes. The example uses `apt` and the `sites-available`/`sites-enabled` layout, so it **targets Ubuntu/Debian with Nginx**, `become` privileges, and a compatible service manager. Other operating systems require adjusting the package manager and configuration paths.

### 4.1. `defaults/main.yml`: Customizable Variables

```yaml
# roles/webapp/defaults/main.yml
---
webapp_listen_port: 8080
webapp_site_name: ansible-demo
webapp_document_root: /var/www/ansible-demo
```

These are the **public default values** of the role. The playbook in the previous section sets `webapp_listen_port` to `8080` (matching the default for clarity); another environment can use `9090` without modifying the role code.

### 4.2. `vars/main.yml`: Internal Role Values

```yaml
# roles/webapp/vars/main.yml
---
webapp_package_name: nginx
webapp_service_name: nginx
webapp_site_config: "/etc/nginx/sites-available/{{ webapp_site_name }}.conf"
```

These values describe how the role interacts with Nginx on the chosen operating system. Variables in `vars/main.yml` generally have higher precedence than inventory variables; if you want operators to easily override the package or service name, move those variables to `defaults/main.yml`.

### 4.3. `files/index.html`: Static Content

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Ansible Role Demo</title></head>
  <body><h1>Trang duoc trien khai bang Ansible role</h1></body>
</html>
```

Files placed in `files/` are copied verbatim. If the HTML needs to vary by inventory—for example, displaying an environment name—place it in `templates/` and use the `template` module.

### 4.4. `templates/site.conf.j2`: Configuration from Jinja2 Variables

```nginx
# roles/webapp/templates/site.conf.j2
server {
    listen {{ webapp_listen_port }};
    server_name _;

    root {{ webapp_document_root }};
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Ansible renders `{{ ... }}` expressions on the **control node**, and then the `template` module transfers the rendered content to the target host. With `webapp_listen_port: 8080`, the `listen` directive receives the value `8080`. Do not use `copy` if Jinja2 processing is needed; `copy` does not interpret expressions inside source files.

### 4.5. `tasks/main.yml`: Sequence of Actions to Reach Desired State

```yaml
# roles/webapp/tasks/main.yml
---
- name: Cai dat Nginx
  ansible.builtin.apt:
    name: "{{ webapp_package_name }}"
    state: present
    update_cache: true
    cache_valid_time: 3600

- name: Tao thu muc chua website
  ansible.builtin.file:
    path: "{{ webapp_document_root }}"
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Trien khai trang HTML tinh
  ansible.builtin.copy:
    src: index.html
    dest: "{{ webapp_document_root }}/index.html"
    owner: root
    group: root
    mode: "0644"

- name: Tao cau hinh virtual host
  ansible.builtin.template:
    src: site.conf.j2
    dest: "{{ webapp_site_config }}"
    owner: root
    group: root
    mode: "0644"
  notify: Reload webapp nginx

- name: Kich hoat virtual host
  ansible.builtin.file:
    src: "{{ webapp_site_config }}"
    dest: "/etc/nginx/sites-enabled/{{ webapp_site_name }}.conf"
    state: link
  notify: Reload webapp nginx

- name: Dam bao Nginx duoc bat va chay
  ansible.builtin.service:
    name: "{{ webapp_service_name }}"
    enabled: true
    state: started
```

Ansible automatically looks for `index.html` in `roles/webapp/files/` and `site.conf.j2` in `roles/webapp/templates/` when the role uses relative `src` paths as shown above. `cache_valid_time: 3600` allows reusing a fresh APT cache for one hour; after that window, updating the cache may be reported as a valid change. The `apt`, `file`, `copy`, `template`, and `service` modules inspect resource state before making changes; as a result, repeated runs generally produce no changes on resources already in the desired state.

Both virtual host configuration tasks `notify` the same handler name. If both change during a single run, that handler is still queued to run **once** at the handler execution point; if neither task reports `changed`, it does not run.

### 4.6. `handlers/main.yml`: Reload Only When Changes Occur

```yaml
# roles/webapp/handlers/main.yml
---
- name: Reload webapp nginx
  ansible.builtin.service:
    name: "{{ webapp_service_name }}"
    state: reloaded
```

`notify: Reload webapp nginx` must match the handler name. `state: reloaded` reloads the service configuration; `state: restarted` restarts the service. Choose the action appropriate for the software and type of change. A handler is not a configuration testing mechanism: in production environments, add an Nginx configuration validation step (`nginx -t`) and a safe deployment strategy before allowing a reload.

### 4.7. `meta/main.yml`: Metadata and Dependencies

```yaml
# roles/webapp/meta/main.yml
---
dependencies: []
```

`dependencies: []` means this example does not require another role to run beforehand. When a role genuinely depends on another role, you can declare:

```yaml
# Minh hoa cho role co dependency, khong phai cau hinh bat buoc cua vi du.
dependencies:
  - role: common
```

When a dependency is declared, the `common` role must exist in a role/collection path searchable by Ansible and must match the runtime environment. `meta/main.yml` can also declare `galaxy_info` such as description, author, license, and supported platforms when packaging and sharing roles via Ansible Galaxy. Do not add a dependency merely to organize tasks within a single responsibility; you can split tasks into sub-files directly within one role.

### 4.8. Playbook Calling the Role and Passing Parameters

```yaml
# site.yml
---
- name: Trien khai may chu web
  hosts: webservers
  become: true
  roles:
    - role: webapp
      webapp_listen_port: 9090
      webapp_site_name: training
      webapp_document_root: /var/www/training
```

With this declaration, the role builds the site under `/var/www/training` and configures Nginx to listen on port `9090`. Ensure the port is allowed in the firewall and does not conflict with an existing service. If a host runs multiple virtual hosts, `server_name _` in the example is purely illustrative; design appropriate domains, ports, and default servers before real-world use.

## 5. Detailed Rules for Each Directory

### `tasks/`: Execution and Splitting Work

`tasks/main.yml` is the default entry point. As the number of tasks grows, split them into files by phase and call them from `main.yml`:

```yaml
# roles/webapp/tasks/main.yml
---
- name: Cai dat cac thanh phan
  ansible.builtin.import_tasks: install.yml

- name: Cau hinh dich vu
  ansible.builtin.import_tasks: configure.yml
```

`import_tasks` loads tasks statically during playbook parsing; `include_tasks` loads them dynamically at runtime and is useful if the path or condition must be determined at runtime. The files `install.yml` and `configure.yml` are **task lists**, not playbooks containing top-level `hosts`. These files are only an extension example and do not need to be created to run the single-file example in section 4.

### `handlers/`: Linking `changed` and `notify`

Handlers are especially suited for reloading services after modifying configurations. Some key behaviors:

- A task only sends a notification when its result is `changed`, unless intentionally adjusted with `changed_when` or another mechanism.
- Multiple notifications to the same handler within one cycle cause the handler to run once; handler execution order follows the order in which handlers are defined, not the order of notifications.
- Handlers are typically processed after each corresponding task section of a play; you can use `ansible.builtin.meta: flush_handlers` if it is mandatory to apply them early before the next task.
- If a play fails before reaching the handler execution point, notified handlers may not execute; design error handling and `force_handlers` when the workflow requires it.

Do not place a reload command after *every* task using `command` if you only need to reload when configuration changes, because doing so causes unnecessary side effects and defeats idempotency.

### `templates/` and `files/`: Dynamically Generated vs. Verbatim Files

| Need | Where to Place? | Common Module | Result |
|---|---|---|---|
| Configuration per port, host, or environment | `templates/nginx.conf.j2` | `ansible.builtin.template` | Renders Jinja2 and deploys |
| Fixed HTML pages, scripts, or public certificates | `files/` | `ansible.builtin.copy` | Copies content verbatim |
| Creating directories, symlinks, or permissions | No source file required | `ansible.builtin.file` | Maintains filesystem state |

In Jinja2, `{{ variable }}` inserts values, while `{% if ... %}` and `{% for ... %}` support conditionals and loops. Pay close attention to escaping, quotes, and the target format (Nginx, YAML, JSON); the rendered output must remain valid for the consuming application. Do not place passwords or secret keys directly into committed template or static files; use Ansible Vault or an appropriate secret management system and limit exposing sensitive data in logs.

### `defaults/` and `vars/`: Differences in Overridability

```yaml
# roles/webapp/defaults/main.yml
webapp_listen_port: 8080
```

```yaml
# group_vars/webservers.yml (vi du tai du an goi role)
webapp_listen_port: 9090
```

Under normal circumstances, the value `9090` from inventory/group variables overrides the default `8080`. Conversely, if the role places `webapp_listen_port` in `vars/main.yml`, the role variable has higher precedence than many inventory variable types, and external configuration values may no longer take effect as expected. Ansible's full precedence order also depends on variable type, declaration location, and Ansible version; **do not assume all variables can override one another**.

Practical guidelines:

- Put ports, target directory names, feature toggles, and environment parameters in `defaults/main.yml`.
- Put internal constants that rarely need changing in `vars/main.yml`, or use `defaults` if operators still need customization.
- Prefix variables with the role name (`webapp_...`) to reduce name collisions across multiple roles.
- Keep secrets out of unencrypted source code; a role can receive secret values through protected variables instead of storing them directly in `defaults` or `vars`.

### `meta/`: Role Dependencies and Distribution

Metadata allows a role to declare a list of roles that must run beforehand as well as information for management and distribution. Dependencies represent **relationships between roles**; they do not replace splitting tasks or installing packages via modules. When a role depends on `common`, ensure `common` is available and avoid creating circular dependencies. For roles used inside a collection, packaging and role referencing follow the corresponding collection conventions.

## 6. Validating a Role Before Fleet Rollout

From the `ansible-project/` directory, with an inventory containing the `webservers` group and target hosts having appropriate permissions, run in sequence:

```bash
# Kiem tra cu phap va kha nang phan tich playbook.
ansible-playbook -i inventory.ini site.yml --syntax-check

# Du bao thay doi, dong thoi hien diff voi module ho tro.
ansible-playbook -i inventory.ini site.yml --check --diff

# Ap dung len may dich sau khi xem xet ket qua.
ansible-playbook -i inventory.ini site.yml

# Chay lai de kiem chung tinh idempotent.
ansible-playbook -i inventory.ini site.yml --check --diff
```

`--check` predicts outcomes for modules that support check mode; it **does not guarantee** full simulation of every action and does not confirm whether Nginx will accept the new configuration. `--diff` can display changed content, so avoid exposing sensitive information in output. For critical service configurations, include a service configuration syntax check step, test on a representative host, and follow a phased rollout strategy on small groups before scaling out.

To further review deployment conventions, you can run `ansible-lint` if it is installed on the control node. After the first successful deployment, running the playbook again in the same state should typically yield `changed=0` on state-maintaining tasks and avoid triggering the reload handler. If any task continues to report changes, investigate that task before expanding the rollout.

## 7. Common Errors and How to Identify Them

| Symptom | Common Cause | Resolution |
|---|---|---|
| Role not found | Role not placed in `roles/`, `roles_path`, or appropriate collection | Check where the role is stored and its name in the playbook |
| Task reports `src` not found | File is not in `files/`/`templates/`, or relative path is incorrect | Check filename, case sensitivity, and module being used |
| Variable changed in inventory but role does not pick it up | A variable with the same name sits in `vars/main.yml` with higher precedence | Move customizable parameters into `defaults/main.yml` |
| Handler does not run | Task did not report `changed`, wrong `notify` name, or play failed before handler flush | Inspect task output, handler name, and error flow |
| Nginx reload fails | Template produced invalid configuration or port/server block conflict | Inspect the rendered file and run the service's config test |
| Changes reported on every run | Task runs a command without state tracking or generates non-deterministic files | Prefer dedicated modules, check `changed_when` and template sources |
| Role runs in wrong order | Misunderstanding dependencies and task ordering | Check `meta/main.yml`, role order, and handler execution points |

## 8. Checklist for Designing an Operable Role

1. **Define a single clear responsibility** for the role: for example, installing and configuring Nginx rather than bundling unrelated services.
2. **Place work in `tasks/main.yml`**, split into sub-files when needed, and use state-aware modules.
3. **Only use `notify` for necessary reactions**, such as reloading after a configuration or virtual host symlink changes.
4. **Choose `templates/` or `files/` accurately** depending on whether content needs Jinja2 rendering or verbatim copying.
5. **Place customizable variables in `defaults`**, reserving `vars` for internal decisions that genuinely require high precedence.
6. **Declare `meta/dependencies` intentionally**, avoiding circular dependencies and documenting environmental prerequisites.
7. **Test before wide rollout**, including syntax checks, check/diff, service config validation, and idempotency reruns.

## 9. Knowledge Self-Check

**Scenario A:** A `nginx.conf.j2` file using `{{ webapp_listen_port }}` needs to be deployed per environment. Where do you place it, which module do you use, and where do you put the port variable so it is easy to override?  
**Suggested answer:** `templates/`, the `ansible.builtin.template` module, and the port variable in `defaults/main.yml`.

**Scenario B:** A single run modifies both the template and the symlink, and both tasks `notify` the reload handler. How many times does the handler run?  
**Suggested answer:** Once at the corresponding handler execution point, unless there is another notification cycle after handlers have already been flushed.

**Scenario C:** The operations team changes `webapp_listen_port` in `group_vars`, but the result does not change because the role also defines that variable in `vars/main.yml`. How should the design be adjusted?  
**Suggested answer:** Move variables intended for customization into `defaults/main.yml`; keep only internal variables in `vars/main.yml`.

**Scenario D:** After the first run, the playbook keeps restarting the service even though there is no new configuration. Where do you look first?  
**Suggested answer:** Check which task reports `changed`, how tasks emit `notify`, and whether any command or template produces unstable diffs. Only reload/restart when the relevant resource actually changes.

A well-designed role combines **idempotent tasks**, **conditional handlers**, **properly typed file sources**, **variables with a clear customization interface**, and **transparent dependency metadata**. Understanding the role of each directory helps you write shorter playbooks, control changes more easily, and deploy consistent configurations across many machines.

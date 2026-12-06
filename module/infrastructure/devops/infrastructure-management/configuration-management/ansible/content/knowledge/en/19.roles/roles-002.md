# Initializing Roles and Naming by Configuration Responsibility

In Ansible, a **role** groups tasks, variables, configuration templates, and handlers serving **a single clear administrative responsibility** into a unified directory structure. For example, instead of copying a set of tasks to install Nginx, create a website, and manage the service across multiple playbooks, we package them into a `nginx_static_site` role and reuse it across the appropriate host groups.

This lesson focuses on two decisions with long-term impact: **defining the responsibility boundary of a role** and **initializing a role with a clear name and structure**. The hands-on examples use managed hosts running Ubuntu/Debian with `sudo` privileges and a control node with Ansible installed.

## 1. Naming from the Desired Configuration Outcome

Before running the role initialization command, answer three questions:

1. **What state will the host reach after the role runs?** Example: "The host runs Nginx to serve a static site on a configurable port."
2. **Which inputs can vary across environments?** Example: listening port, page title, and content directory.
3. **When should a role be split?** When two groups of tasks serve two purposes that can be deployed, tested, or reused independently.

A role name should describe its **configuration responsibility**, use lowercase letters and underscores (`snake_case`), and be specific enough that a playbook reader can infer its scope. Do not name roles solely after a server, an operator, or a procedural step.

| Hard-to-Maintain Name | Suggested Name | Reason |
| --- | --- | --- |
| `setup`, `config`, `misc` | `linux_baseline` | States the baseline OS configuration goal. |
| `web01` | `nginx_reverse_proxy` | A role can apply to many machines; the name should not depend on a hostname. |
| `install_stuff` | `postgresql_server` | Identifies the system the role is responsible for managing. |
| `nginx_and_database` | `nginx_reverse_proxy` and `postgresql_server` | Two independent responsibilities should be separated for reuse. |
| `nginx-role-final` | `nginx_static_site` | Stable name adhering to the `snake_case` convention. |

**Scoping principle:** a role may include multiple tasks such as installing packages, generating configuration, enabling a service, and declaring handlers, as long as they all produce a **coherent operational capability**. You do not need a separate role for every task; nor should you lump web server, database, and monitoring into one "do-everything" role.

In this example, the name `nginx_static_site` makes it clear that the role manages a static website with Nginx. Public variables also use the `nginx_static_site_` prefix to reduce the risk of colliding with variables from other roles.

## 2. Initializing a Skeleton with ansible-galaxy

From the Ansible project directory, create the roles directory and generate the skeleton:

```bash
mkdir -p roles
ansible-galaxy role init nginx_static_site --init-path roles
```

The `ansible-galaxy role init` command creates a new role structure; `--init-path roles` specifies the parent directory. Thus, the role path is `roles/nginx_static_site/`. If a role already exists, **do not run the overwrite option** just to regenerate the skeleton.

Key components inside a role:

```text
ansible-project/
├── inventory.ini
├── site.yml
└── roles/
    └── nginx_static_site/
        ├── README.md
        ├── defaults/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        ├── handlers/
        │   └── main.yml
        ├── templates/
        │   ├── index.html.j2
        │   └── site.conf.j2
        ├── files/
        ├── vars/
        │   └── main.yml
        ├── meta/
        │   └── main.yml
        └── tests/
```

This is the directory tree after adding the two templates for this exercise; the auto-generated skeleton may vary slightly depending on your Ansible version.

| Component | Purpose |
| --- | --- |
| `tasks/main.yml` | Default entry point declaring the tasks to execute. |
| `defaults/main.yml` | Default values that role consumers can easily override per environment. |
| `handlers/main.yml` | Actions that run only when notified via `notify` by a changed task. |
| `templates/` | Holds Jinja2 template files, typically ending in `.j2`. |
| `files/` | Holds static files to be copied without Jinja2 rendering. |
| `vars/main.yml` | Role variables with higher precedence than `defaults`; use only when values truly need to be constrained. |
| `meta/main.yml` | Metadata and role dependency declarations when needed. |
| `README.md` | Documents purpose, supported operating systems, inputs, usage examples, and limitations. |

Not every role needs all of these directories. Ansible relies on standard directory names to automatically locate `tasks/main.yml`, `defaults/main.yml`, `handlers/main.yml`, and related resources. With the project layout above, `site.yml` can invoke a role in the adjacent `roles/` directory without specifying an absolute path.

## 3. Building a Minimal `nginx_static_site` Role

Goal: install Nginx, start the service, and serve an HTML page on port **8081**. This port is used to avoid conflicting with a default website that usually uses port 80. This example targets **Ubuntu/Debian** because the installation task uses the `ansible.builtin.apt` module.

### Step 1: Define Default Parameters

**`roles/nginx_static_site/defaults/main.yml`**

```yaml
---
nginx_static_site_port: 8081
nginx_static_site_root: /var/www/ansible_site
nginx_static_site_title: "Website do Ansible quản lý"
```

These values form the configuration interface of the role: callers can adjust them without editing the internal tasks. For sensitive data such as passwords, tokens, or private keys, store them in an appropriate secret management mechanism (such as Ansible Vault), rather than placing them directly in `defaults/main.yml` and committing them to Git.

### Step 2: Write the Tasks

**`roles/nginx_static_site/tasks/main.yml`**

```yaml
---
- name: Cài Nginx
  ansible.builtin.apt:
    name: nginx
    state: present
    update_cache: true
    cache_valid_time: 3600
  become: true

- name: Bật và khởi động Nginx
  ansible.builtin.service:
    name: nginx
    enabled: true
    state: started
  become: true

- name: Tạo thư mục website
  ansible.builtin.file:
    path: "{{ nginx_static_site_root }}"
    state: directory
    owner: root
    group: root
    mode: "0755"
  become: true

- name: Xuất bản trang HTML
  ansible.builtin.template:
    src: index.html.j2
    dest: "{{ nginx_static_site_root }}/index.html"
    owner: root
    group: root
    mode: "0644"
  become: true

- name: Triển khai cấu hình website Nginx
  ansible.builtin.template:
    src: site.conf.j2
    dest: /etc/nginx/conf.d/ansible_static_site.conf
    owner: root
    group: root
    mode: "0644"
  notify: Kiem tra va nap lai Nginx
  become: true
```

`state: present` ensures Nginx is installed; `state: started` and `enabled: true` ensure the service is running and starts on boot. The `template` module compares the destination content with the rendered output to report a change only when necessary. Only the task updating Nginx configuration sends `notify`; changing the HTML content alone does not require reloading the service.

### Step 3: Create Jinja2 Templates

**`roles/nginx_static_site/templates/index.html.j2`**

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>{{ nginx_static_site_title }}</title>
</head>
<body>
  <h1>{{ nginx_static_site_title }}</h1>
  <p>Trang này được triển khai bằng Ansible role.</p>
</body>
</html>
```

**`roles/nginx_static_site/templates/site.conf.j2`**

```nginx
server {
    listen {{ nginx_static_site_port }};
    server_name _;
    root {{ nginx_static_site_root }};
    index index.html;
}
```

Ansible replaces `{{ ... }}` expressions with variable values when running `ansible.builtin.template`. Because both `.j2` files sit inside the role's `templates/` directory, the tasks only need `src: index.html.j2` and `src: site.conf.j2`.

### Step 4: Validate Configuration Before Reloading

**`roles/nginx_static_site/handlers/main.yml`**

```yaml
---
- name: Kiểm tra cú pháp cấu hình Nginx
  ansible.builtin.command: nginx -t
  changed_when: false
  become: true
  listen: Kiem tra va nap lai Nginx

- name: Nạp lại Nginx sau khi cấu hình hợp lệ
  ansible.builtin.service:
    name: nginx
    state: reloaded
  become: true
  listen: Kiem tra va nap lai Nginx
```

When the configuration file changes, both handlers listen on the topic `Kiem tra va nap lai Nginx`. They execute in **declaration order**: checking syntax with `nginx -t` first, then reloading. If the check fails, the play errors out so the operator can fix the configuration before reloading. `changed_when: false` prevents a pure validation task from being counted as a change.

The `notify`/`listen` topic name must match exactly. Accented Vietnamese can be used, though the example uses an ASCII string for easier copying across environments.

## 4. Calling the Role from a Playbook

**`inventory.ini`** (replace the hostname and account with an actual test machine):

```ini
[web]
web01.example.net ansible_user=deploy
```

**`site.yml`**:

```yaml
---
- name: Cấu hình các máy phục vụ website tĩnh
  hosts: web
  become: true
  roles:
    - role: nginx_static_site
      vars:
        nginx_static_site_port: 8081
        nginx_static_site_title: "Cổng thông tin nội bộ"
```

Ansible resolves the role by name `nginx_static_site` in `roles/` next to the playbook. The `vars:` block at the role invocation overrides the default values declared in `defaults/main.yml`. In larger systems, different values for host groups can be stored in `group_vars` or `host_vars`.

Verification and execution workflow from the `ansible-project/` directory:

```bash
# Kiểm tra cú pháp playbook và khả năng nạp role
ansible-playbook -i inventory.ini site.yml --syntax-check

# Xem nhóm máy sẽ được tác động
ansible-playbook -i inventory.ini site.yml --list-hosts

# Dự đoán thay đổi, xem khác biệt ở những module hỗ trợ
ansible-playbook -i inventory.ini site.yml --check --diff

# Chạy thật sau khi rà soát và xác nhận phạm vi
ansible-playbook -i inventory.ini site.yml

# Kiểm tra từ máy có thể kết nối đến web01.example.net
curl http://web01.example.net:8081/
```

**Limitations of check mode:** on a brand-new host where Nginx is not yet installed, tasks following the "install package" step may not simulate completely because the package or service does not exist yet. Therefore, `--check --diff` is a useful preview step, not a replacement for a test run on a staging host. `--syntax-check` also cannot verify `sudo` permissions, SSH connectivity, or whether port 8081 is blocked by a firewall.

Run the playbook again after reaching the target state to observe **idempotency**: file, package, and service management tasks should not keep reporting changes when inputs stay the same; handlers should not reload Nginx on every run. Exact results still depend on machine state and package cache refreshes.

## 5. Decisions to Keep Consistent When Developing Roles

**Name roles and variables after their responsibility.** A role that only manages reverse proxy configuration should be named `nginx_reverse_proxy`; a role managing a static site like the example is named `nginx_static_site`. The `nginx_static_site_` variable prefix helps consumers identify variable ownership and avoid name collisions across multiple roles.

**Keep defaults easy to override.** Place configuration parameters in `defaults/main.yml`. Avoid stuffing values that vary by environment into `vars/main.yml`, because role variables there have higher precedence, making overrides from inventory harder.

**Minimize implicit dependencies.** A role should clearly state its required OS, additional collections, necessary privileges, and ports in `README.md`. This example requires Ubuntu/Debian, elevated privileges, and the Nginx package. If a role requires another role, document that dependency clearly; only declare dependencies in `meta/main.yml` when automatic execution is truly required.

**Do not tie a role name to a single host or environment.** `nginx_static_site_prod` binds the role to production. Keep the name `nginx_static_site`, and supply environment-specific parameters through inventory. Only split a role when behavior and responsibilities genuinely differ.

**Place roles where Ansible can find them.** If you move the playbook into `playbooks/site.yml` while keeping roles in `roles/` at the same level as `playbooks/`, configure an appropriate role search path—such as `roles_path = ./roles` in `ansible.cfg` at the project root (loaded according to Ansible's config lookup rules). When distributing roles inside a collection, the reference name typically uses the fully qualified form `namespace.collection.role_name`.

**Avoid unnecessary changes.** Prefer declarative state modules (`apt`, `file`, `template`, `service`) over shell commands that always run; only `notify` when a configuration change genuinely requires a reload or restart. A role's job is not just to "work once," but to bring multiple machines into a consistent state across subsequent runs.

## 6. Acceptance Checklist for a New Role

- [ ] The role name clearly describes its configuration responsibility and follows `snake_case`.
- [ ] The tasks in the role serve a single operational outcome that can be described in one sentence.
- [ ] `tasks/main.yml` uses appropriate modules; configurable variables are declared in `defaults/main.yml` with a recognizable prefix.
- [ ] Templates, handlers, file permissions, and operating system requirements are clearly defined.
- [ ] The playbook can call the role by name; `--syntax-check` and `--list-hosts` return expected results.
- [ ] `--check --diff` has been reviewed and tested on a safe host before expanding to multiple hosts.
- [ ] `README.md` documents purpose, inputs, usage examples, and prerequisites.

When a role has a clear responsibility and standard structure, the same playbook can apply controlled configurations across many machines without duplicating task blocks. This lays the foundation for organizing multiple roles, integrating collections, managing variables, and protecting secrets with Ansible Vault.

### References

- [Ansible — Roles: structure, discovery, and role usage](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html)
- [Ansible — ansible-galaxy role init and --init-path](https://docs.ansible.com/projects/ansible/latest/cli/ansible-galaxy.html)
- [Ansible — Using variables: precedence of defaults and vars](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)

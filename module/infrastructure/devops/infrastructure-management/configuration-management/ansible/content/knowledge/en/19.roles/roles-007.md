# Organizing Handlers and Resource Paths Inside an Ansible Role

## 1. The Big Picture

When automating infrastructure configuration with Ansible, a **role** packages related tasks into a uniformly structured unit. Roles allow reusing the same configuration logic across multiple hosts and environments without duplicating entire playbooks. Two seemingly minor details that determine a role's stability are **handlers** and **resource path references**:

- A *handler* receives notifications from tasks that made a change and performs the necessary follow-up action, such as reloading Nginx after a config file changes.
- *Resource paths* tell Ansible where to fetch templates, static files, task files, or variable files on the control node (controller), while clearly distinguishing them from destination paths on the managed host.

Organizing both well makes a role clear, avoids unnecessary changes on reruns, reduces service restarts, and makes it easy to share via repositories or collections. Within the Ansible configuration management module, you will combine role structure, inventory, Jinja2 variables, configuration modules, and pre-rollout checks across multiple hosts.

**Learning objectives:** After this lesson, you will be able to explain the `notify` → `handler` lifecycle, use `listen` to group notifications, organize `handlers/main.yml`, specify `src` accurately for `copy`/`template`, use `role_path` when an explicit path is needed, spot handler name collisions, and validate a role prior to deployment.

## 2. Standard Role Directory Structure

Consider an example role named `demo_web`:

```text
ansible-project/
├── inventory.ini
├── site.yml
└── roles/
    └── demo_web/
        ├── defaults/
        │   └── main.yml
        ├── vars/
        │   └── main.yml                 # Optional
        ├── tasks/
        │   ├── main.yml
        │   ├── prepare.yml
        │   └── deploy.yml
        ├── handlers/
        │   ├── main.yml
        │   └── service.yml              # Optional
        ├── templates/
        │   └── demo.conf.j2
        ├── files/
        │   └── static/
        │       └── index.html
        └── meta/
            └── main.yml                 # Optional
```

| Directory | Contents | How Ansible Typically Uses It |
| --- | --- | --- |
| `tasks/` | List of role tasks | Auto-loads `tasks/main.yml`; use `import_tasks`/`include_tasks` for sub-files. |
| `handlers/` | Tasks executed only when notified of changes | Auto-loads `handlers/main.yml`; additional handler files can be split out. |
| `templates/` | Templates processed with Jinja2 | The `ansible.builtin.template` module normally searches `src` here. |
| `files/` | Static files, scripts, bundled data | Modules like `ansible.builtin.copy` or `ansible.builtin.script` can locate resources here. |
| `defaults/` | Easily overridable default variables | Auto-loads `defaults/main.yml`, low variable precedence. |
| `vars/` | Internal variables with higher precedence than defaults | Auto-loads `vars/main.yml`; other files must be loaded explicitly as needed. |
| `meta/` | Role metadata and dependencies | `meta/main.yml` can declare dependencies. |

Not every directory is mandatory. A minimal role often only needs `tasks/main.yml`; as a role grows, separate templates, static files, and handlers into their proper places. **Merely placing a file inside `handlers/` does not mean Ansible executes it automatically.** Ansible reads the `handlers/main.yml` entry point automatically; other handler files must be linked from the entry point using the appropriate mechanism.

In a playbook, invoke the role using the standard structure:

```yaml
# site.yml
---
- name: Cấu hình các máy web
  hosts: webservers
  become: true
  roles:
    - demo_web
```

`hosts` is defined on the play so the role runs on hosts in the `webservers` inventory group. `become: true` grants elevated privileges for tasks that edit system files or manage services. If using a non-standard role path, configure `roles_path` in `ansible.cfg` or distribute the role inside a collection.

## 3. What Is a Handler and When Does It Run?

A configuration task typically needs to detect changes via `changed` and restart or reload a service only when genuinely needed. Handlers solve this requirement:

```yaml
# roles/demo_web/tasks/deploy.yml
---
- name: Cập nhật file cấu hình Nginx
  ansible.builtin.template:
    src: demo.conf.j2
    dest: /etc/nginx/conf.d/ansible_demo.conf
    owner: root
    group: root
    mode: "0644"
  notify: Reload Nginx
```

```yaml
# roles/demo_web/handlers/main.yml
---
- name: Reload Nginx
  ansible.builtin.service:
    name: nginx
    state: reloaded
```

If the rendered template already matches the destination file, the task returns `ok` and the handler is **not notified**. If content or file attributes differ, the task returns `changed`, and `Reload Nginx` is queued in the handler queue for that host. Ansible does not necessarily run the handler immediately at the `notify` task.

Key rules:

1. `notify` references a handler's `name` or a topic registered via `listen`. Names must match exactly, including case and whitespace.
2. A handler is triggered only when the notifying task reports `changed`. Multiple tasks can notify the same handler.
3. If the same handler is notified multiple times before a flush point, Ansible **deduplicates** notifications and runs it at most once per host in that flush cycle. If notified again after a flush, it can run another time.
4. Handlers execute **in the order they are defined/loaded**, not in the order listed in `notify`.
5. Ansible normally flushes handlers after the `pre_tasks`, `roles`/`tasks`, and `post_tasks` sections. Thus, handlers notified inside a role typically run after the play's roles and tasks finish, before `post_tasks` begins.
6. A host that fails before the flush point may skip pending handlers. The `--force-handlers` flag can force notified handlers to run on hosts that experienced task failures, though it cannot help unreachable hosts.

Writing `state: restarted` as an ordinary task can restart a service on every run. Placing that action in a handler triggered by configuration changes satisfies **idempotency**: rerunning the playbook with unchanged inputs performs no redundant actions.

### `listen`: Defining One Event Name for Multiple Handlers

When you need to validate syntax and then reload a service, instead of notifying two individual handler names, emit a single topic:

```yaml
# tasks/deploy.yml — a task in the role
- name: Cập nhật cấu hình
  ansible.builtin.template:
    src: demo.conf.j2
    dest: /etc/nginx/conf.d/ansible_demo.conf
  notify: apply demo_web configuration
```

```yaml
# handlers/main.yml — two handlers listening to the same event
---
- name: demo_web | Validate Nginx configuration
  ansible.builtin.command: /usr/sbin/nginx -t
  changed_when: false
  listen: apply demo_web configuration

- name: demo_web | Reload Nginx
  ansible.builtin.service:
    name: nginx
    state: reloaded
  listen: apply demo_web configuration
```

`notify: apply demo_web configuration` notifies **both** handlers with a matching `listen` topic. Ansible executes them sequentially in declaration order: validate configuration first, reload second. The validation task sets `changed_when: false` because `nginx -t` is a read-only check and should not count as a change. If the validation command exits non-zero, the handler fails; fix the configuration before allowing a safe reload.

Give handlers distinct, stable names such as `demo_web | Reload Nginx`, and use `listen` for the business event such as `apply demo_web configuration`. **Do not put Jinja2 variables in the `listen` string:** it is a static topic name. Variables can still be used in handler module parameters.

### Event Flow Illustration

```mermaid
flowchart TD
    A["Template task in role"] --> B{"Destination content changed?"}
    B -->|No| C["ok: do not notify"]
    B -->|Yes| D["changed: notify topic"]
    D --> E["Host handler queue"]
    E --> F["Validate Nginx"]
    F -->|Valid| G["Reload Nginx"]
    F -->|Error| H["Report failure for investigation"]
```

## 4. End-to-End Example: An Nginx Role on Ubuntu

The following example uses an Ubuntu test machine with Nginx and `become` privileges. `demo.conf.j2` configures a site on port `8080`; `index.html` illustrates a static asset. **Only run on a lab host or an authorized environment**, as the tasks install packages, write files under `/etc/nginx/`, and manage service state. Replace the illustrative IP address with your real test machine's address.

### 4.1. Inventory and Playbook Calling the Role

`inventory.ini`:

```ini
[webservers]
ubuntu-lab ansible_host=192.0.2.10 ansible_user=ubuntu
```

`site.yml`:

```yaml
---
- name: Cấu hình website minh họa
  hosts: webservers
  become: true
  roles:
    - role: demo_web
```

### 4.2. Role Default Variables

`roles/demo_web/defaults/main.yml`:

```yaml
---
demo_web_port: 8080
demo_web_root: /srv/ansible-demo-web
demo_web_service: nginx
```

These variables have low precedence, making them easy to customize via `group_vars`, `host_vars`, or playbook parameters for staging/production. For settings that role users should be able to override, placing them in `defaults` is easier to maintain than `vars/main.yml` (which has higher precedence).

### 4.3. Splitting `tasks/main.yml`

`roles/demo_web/tasks/main.yml`:

```yaml
---
- name: Chuẩn bị Nginx và thư mục website
  ansible.builtin.import_tasks: prepare.yml

- name: Đưa nội dung website lên máy đích
  ansible.builtin.import_tasks: deploy.yml
```

Because this executes inside the role, `prepare.yml` and `deploy.yml` are resolved within the role's `tasks/` context. `import_tasks` loads statically, which works well with `--list-tasks`; if you need to select a file conditionally per host at runtime, `include_tasks` may be more appropriate.

`roles/demo_web/tasks/prepare.yml`:

```yaml
---
- name: Cài Nginx từ kho gói Ubuntu
  ansible.builtin.apt:
    name: nginx
    state: present
    update_cache: true

- name: Tạo thư mục chứa website
  ansible.builtin.file:
    path: "{{ demo_web_root }}"
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Bảo đảm Nginx đang chạy và được bật khi khởi động
  ansible.builtin.service:
    name: "{{ demo_web_service }}"
    state: started
    enabled: true
```

`roles/demo_web/tasks/deploy.yml`:

```yaml
---
- name: Chép trang HTML tĩnh
  ansible.builtin.copy:
    src: static/index.html
    dest: "{{ demo_web_root }}/index.html"
    owner: root
    group: root
    mode: "0644"

- name: Render cấu hình site từ Jinja2
  ansible.builtin.template:
    src: demo.conf.j2
    dest: /etc/nginx/conf.d/ansible_demo.conf
    owner: root
    group: root
    mode: "0644"
  notify: apply demo_web configuration
```

Observe carefully: `copy.src` is `static/index.html`, corresponding to `roles/demo_web/files/static/index.html`. `template.src` is `demo.conf.j2`, corresponding to `roles/demo_web/templates/demo.conf.j2`. You do not need to write `roles/demo_web/files/` or `roles/demo_web/templates/` in `src`, because Ansible resolves them using the current role's context.

### 4.4. Template File and Static Content

`roles/demo_web/templates/demo.conf.j2`:

```nginx
server {
    listen {{ demo_web_port }};
    server_name _;
    root {{ demo_web_root }};
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

`roles/demo_web/files/static/index.html`:

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Ansible role demo</title></head>
  <body><h1>Role demo_web hoạt động</h1></body>
</html>
```

In the `template` task, Jinja2 substitutes `{{ demo_web_port }}` and `{{ demo_web_root }}` according to each host's effective variables. The `copy` task transfers the HTML file verbatim without Jinja2 processing. If the HTML needs dynamic variables, place it in `templates/` and use `template`.

### 4.5. Defining Handlers in the Role

`roles/demo_web/handlers/main.yml`:

```yaml
---
- name: demo_web | Validate Nginx configuration
  ansible.builtin.command: /usr/sbin/nginx -t
  changed_when: false
  listen: apply demo_web configuration

- name: demo_web | Reload Nginx
  ansible.builtin.service:
    name: "{{ demo_web_service }}"
    state: reloaded
  listen: apply demo_web configuration
```

When the site configuration file changes, both handlers are scheduled for each changed host. If only `index.html` changes, this example **does not reload Nginx**, because updating static content does not require reloading configuration. A subsequent run with unchanged inputs will not emit `notify` from the template task.

### 4.6. Checking and Running in the Lab

From the `ansible-project` directory, after replacing the IP and SSH details:

```bash
# Kiểm tra cú pháp và khả năng tìm role, task, handler.
ansible-playbook -i inventory.ini site.yml --syntax-check

# Xem host đích và task được nạp tĩnh.
ansible-playbook -i inventory.ini site.yml --list-hosts
ansible-playbook -i inventory.ini site.yml --list-tasks

# Mô phỏng các thay đổi; --diff hiển thị khác biệt khi module hỗ trợ.
ansible-playbook -i inventory.ini site.yml --check --diff

# Sau khi xác minh môi trường thử nghiệm, thực hiện thay đổi.
ansible-playbook -i inventory.ini site.yml

# Trên máy đích, kiểm tra Nginx và site thử nghiệm.
sudo nginx -t
curl -I http://127.0.0.1:8080/
```

`--check` does not guarantee full simulation of installing a package and then enabling its service: modules vary in check-mode support. A fresh host without Nginx may require a real run on a disposable VM to verify. The final `curl` command runs **on the managed host**, or via SSH to it; if accessing from the control node, use a network address reachable on port `8080`.

## 5. Resource Paths: Control Node vs. Managed Host

In Ansible tasks there are two kinds of paths, easily confused when starting with roles:

| Module / Parameter | Where Does That Path Live? | Example in `demo_web` |
| --- | --- | --- |
| `ansible.builtin.copy: src` (default) | File on **controller**, searched under `files/` context | `static/index.html` → `roles/demo_web/files/static/index.html` |
| `ansible.builtin.template: src` | Template on **controller**, searched under `templates/` context | `demo.conf.j2` → `roles/demo_web/templates/demo.conf.j2` |
| `ansible.builtin.import_tasks: file` | Task file on **controller**, usually under `tasks/` | `prepare.yml` → `roles/demo_web/tasks/prepare.yml` |
| `ansible.builtin.include_vars: file` | Variable file on **controller**, can be in role `vars/` | `tuning.yml` → `roles/demo_web/vars/tuning.yml` |
| `copy.dest`, `template.dest`, `file.path` | Path on **managed host** | `/etc/nginx/conf.d/ansible_demo.conf` |
| `ansible.builtin.copy: remote_src: true` | `src` now resides on **managed host** | Copy an existing file from one location to another on that host |

**How Ansible resolves relative files:** For local resources referenced from a task, Ansible searches in the matching subdirectory of the current role (`files/`, `templates/`, `tasks/`, `vars/` depending on type), considers parent role contexts if any, and then searches task and playbook directories. It can try multiple locations along a *search stack*. Your terminal's current working directory when invoking `ansible-playbook` is **not** the default relative lookup base for these parameters.

Example using the role just built:

```yaml
# ĐÚNG: các src được phân giải theo role
- name: Chép một file từ files/
  ansible.builtin.copy:
    src: static/index.html
    dest: /tmp/ansible-index.html

- name: Tạo file cấu hình từ templates/
  ansible.builtin.template:
    src: demo.conf.j2
    dest: /tmp/ansible-demo.conf
```

Avoid writing `src: files/static/index.html` when the file is already at `roles/demo_web/files/static/index.html`: repeating `files/` is unnecessary and can cause Ansible to search an unexpected location. Also avoid strings like `../../../../../shared/config`, as they easily break when packaging roles or refactoring repository layout.

### 5.1. When Is `role_path` Needed?

`role_path` is a magic variable containing the absolute path to the directory of the task's current role. In most `copy`, `template`, and task-import calls, you **do not need** `role_path` because Ansible already handles file lookup. It becomes useful when using a lookup plugin or a tool requiring an explicit path:

```yaml
# Task nằm trong role demo_web.
- name: Đọc file banner của role trên controller
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.file', role_path ~ '/files/banner.txt') }}"
```

This task is only valid if the role contains `files/banner.txt`. `lookup('file', ...)` reads content on the **controller**, not from the remote host. Do not use this example to print or log secrets; for sensitive data, use Ansible Vault or a secret manager and apply `no_log` where appropriate.

Path variables to distinguish:

- `role_path`: directory of the current role in the execution context of that role's task.
- `playbook_dir`: directory of the corresponding playbook, useful for assets tied closely to the entry point.
- `inventory_dir`: directory of the inventory source, when applicable to the inventory type in use.
- `ansible_search_path`: list of paths Ansible searches when resolving relative local assets; useful for debugging.

Example inspecting the search path from a task running inside a role:

```yaml
- name: Xem các thư mục Ansible tra cứu tài nguyên local
  ansible.builtin.debug:
    var: ansible_search_path
```

You can increase verbosity with `-vvvvv` when troubleshooting file resolution errors. Never conflate `src` with `dest`, and never assume paths resolve relative to your shell's current working directory.

## 6. Splitting Handlers, Tasks, and Variables Without Losing Context

As a role grows, you can split `handlers/main.yml` into multiple files. A static, easy-to-follow approach is importing handler task lists:

```yaml
# roles/demo_web/handlers/main.yml
---
- name: Nạp các handler cho service web
  ansible.builtin.import_tasks: service.yml
```

```yaml
# roles/demo_web/handlers/service.yml
---
- name: demo_web | Reload Nginx
  ansible.builtin.service:
    name: "{{ demo_web_service }}"
    state: reloaded
  listen: apply demo_web configuration
```

In this case, Ansible loads the handler named `demo_web | Reload Nginx` from the secondary file, and you can notify either that name or the `apply demo_web configuration` topic. **Do not `notify` the `import_tasks` task's name**, because the static import line itself is not an independent handler target; the imported handlers are the actual notification targets.

Similarly, `tasks/main.yml` can use `import_tasks` to always load fixed steps or `include_tasks` to select steps at runtime:

```yaml
# roles/demo_web/tasks/main.yml
---
- name: Nạp phần chuẩn bị cố định
  ansible.builtin.import_tasks: prepare.yml

- name: Nạp tác vụ theo họ hệ điều hành
  ansible.builtin.include_tasks: "{{ ansible_facts['os_family'] | lower }}.yml"
```

With OS-based loading, the role must contain the corresponding files under `tasks/`, and the play must gather facts (`gather_facts: true`) or provide valid facts before the include. Branching by distribution may need explicit rules since `os_family` does not match distribution names.

`vars/main.yml` is loaded automatically by role convention. If you have an auxiliary variable file `vars/tuning.yml`, load it in a task when needed:

```yaml
- name: Nạp cấu hình tinh chỉnh của role
  ansible.builtin.include_vars:
    file: tuning.yml
```

Variables from `include_vars` can override other values per Ansible's variable precedence order, so use it only when you genuinely want an additional variable source. Settings meant for role consumers to adjust should generally live in `defaults/main.yml`, while `vars` files suit constants that should rarely be overridden.

## 7. Handler Scope Across Roles and Name Collisions

A common misconception: handlers declared inside a role are **not strictly isolated to that role**. Ansible places them into the shared *play*-level handler scope. Consequently, tasks in another role or in the play can notify a loaded handler, and two roles that both define a `Restart service` handler can collide.

When multiple handlers share the **same `name`**, a handler loaded later can shadow an earlier one; notifying by the plain name will fail to target the shadowed handler. To avoid subtle bugs:

- Use specific names such as `demo_web | Reload Nginx` rather than `Restart service`.
- Use `listen` with a clear event name like `apply demo_web configuration` when multiple handlers respond to one change.
- If you must disambiguate a specific role's handler when names collide, Ansible supports `role_name : handler_name`, e.g., `notify: "demo_web : Reload Nginx"` when `demo_web` defines a handler named `Reload Nginx`.

When handlers become available also depends on how the role is invoked:

| Role Invocation | When Role Handlers Enter Play Scope | Implication |
| --- | --- | --- |
| `roles:` | When Ansible prepares the play | Tasks can notify the loaded handlers. |
| `ansible.builtin.import_role` | During playbook parsing (static) | Handlers are available from the imported structure. |
| `ansible.builtin.include_role` | When the include task actually executes (dynamic) | Tasks running before the include cannot assume the role's handlers exist yet. |

Within the same play, handlers are generally loaded in order from `roles:`, then play-level `handlers:`, then `import_role`, and finally `include_role` upon execution. Therefore, if a handler name appears in multiple places, inspect loading order before reasoning about which handler gets called.

## 8. Controlling When Handlers Execute

Sometimes you need configuration reloaded **before** a health-check task rather than waiting until the end of the `roles`/`tasks` block. Use `ansible.builtin.meta: flush_handlers` to run pending handlers immediately:

```yaml
---
- name: Triển khai website và xác minh HTTP
  hosts: webservers
  become: true
  tasks:
    - name: Nạp role demo_web
      ansible.builtin.import_role:
        name: demo_web

    - name: Áp dụng các handler đã được thông báo
      ansible.builtin.meta: flush_handlers

    - name: Kiểm tra HTTP trên chính máy đích
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ demo_web_port }}/"
        status_code: 200
```

`flush_handlers` runs **all pending handlers in the play**, not solely those from the role just invoked. Place it only at boundaries where you accept applying every previously notified change. If a subsequent task after the flush reports `changed` and calls `notify`, handlers can run again at the next flush point.

Another note: by default, handlers do not necessarily run on a host marked failed prior to flush. `--force-handlers` is an operational option whose risks must be evaluated; it will not make an `unreachable` host reachable. Do not treat handlers as a rollback or transactional mechanism guaranteeing fleet-wide consistency upon error.

Across multiple hosts, each host receives notifications based on its own change state; one host changing configuration does not mean every host reloads. When rolling out in batches, combine `serial`, inventory/`--limit` scoping, and service-appropriate health checks.

## 9. Common Errors

| Symptom | Possible Cause | Inspection and Fix |
| --- | --- | --- |
| `The requested handler ... was not found` | Misspelled `notify` name/topic; handler resides in a sub-file not imported; `include_role` hasn't run yet. | Match `notify` exactly against `name` or `listen`; inspect role loading and `handlers/main.yml`. |
| Rerunning playbook still reloads/restarts | Notifying task always returns `changed`; `shell`/`command` lacks `changed_when`; template generates unstable output. | Check task output, inspect diffs, fix idempotency logic, and notify only where needed. |
| Handler name is right but acts on wrong service | Handler name collision across roles where a later handler shadows an earlier one. | Prefix handler names with the role name, inspect load order, or use role-qualified syntax. |
| Task reports `Could not find or access ...` | `src` points to wrong directory; redundant `files/`/`templates/` prefix; file missing from role. | Check `src` relative to standard directory, print `ansible_search_path`, run with high verbosity. |
| Template contains variables, but `copy` writes literal `{{ variable }}` | Using `copy` for content needing Jinja2. | Move file to `templates/` and switch to `template`. |
| File is on managed host, yet `copy.src` says not found | `src` defaults to reading from the controller. | Set `remote_src: true` when the source already lives on the remote host and needs no templating. |
| Health check runs before reload | Handler is queued until the end of the tasks section. | Insert `meta: flush_handlers` at the proper boundary and note it flushes the entire play queue. |
| Role works on author's machine but fails after moving repository | Machine-specific absolute paths, excessive `../`, or CWD reliance. | Store assets under standard role directories; use `role_path` explicitly if a plugin genuinely needs it. |
| `--check` results differ from real run | Modules/packages/services differ in check-mode support; target assets don't exist yet. | Validate syntax, `--check --diff`, then test on a VM/sandbox before production. |
| Handler skipped when a later task fails | Host failed before reaching handler flush. | Debug the failing task, evaluate `--force-handlers`, and test in a controlled environment. |

## 10. Best Practices for Developing Shared Roles

1. **Keep entry points clear:** `tasks/main.yml` and `handlers/main.yml` wire sub-files together so readers can trace the full flow from these two files.
2. **Use intent-describing events:** `notify: apply demo_web configuration` decouples tasks from knowing how many handlers are listening.
3. **Minimize service disruption:** Notify only when configuration changes and prefer reload when the service supports safe reloading; reserve restart for changes that truly require it.
4. **Distinguish local from remote:** `src` for `template`/`copy` defaults to the controller, whereas `dest` is on the managed host. Never guess based on CWD.
5. **Externalize customizable values:** Put ports, destination paths, and service names in `defaults/main.yml`, referencing them via Jinja2 in tasks, handlers, and templates.
6. **Keep secrets out of public assets:** Do not put plaintext tokens or passwords in `files/`, `templates/`, or debug output; use Ansible Vault or a secrets manager and apply `no_log` selectively.
7. **Validate before wide changes:** Run `--syntax-check`, `--list-hosts`, `--list-tasks`, and `--check --diff`; test on a canary host before scaling out via inventory and `serial`.

## 11. Practice Exercises

**Exercise 1 — Explore resource resolution.** In `demo_web`, create `files/static/robots.txt` and add a `copy` task deploying it to `{{ demo_web_root }}/robots.txt`. Explain why `src: static/robots.txt` suffices for Ansible to locate the file. Change `src` to a nonexistent filename to observe the error message and inspect `ansible_search_path`.

**Exercise 2 — Trace handlers.** Change `demo_web_port` from `8080` to `8081` on a test host. Predict which task reports `changed` and which handlers execute. Re-run with unchanged inputs and compare reload counts. Explain why copying the HTML file does not need to notify a reload.

**Exercise 3 — Control flush timing.** Add an HTTP health check after the role. Observe what happens without `meta: flush_handlers` versus with it when the template changes. Explain why the configuration must be applied before probing the new port.

**Exercise 4 — Split handlers into a sub-file.** Move `demo_web | Reload Nginx` into `handlers/service.yml` and add `import_tasks` in `handlers/main.yml`. Notify the same `apply demo_web configuration` topic and verify the handler loads properly. If keeping the validation handler too, ensure both handlers load in the desired order.

**Self-assessment questions:**

1. When a `copy` task returns `ok`, does its `notify` cause the handler to run? Why or why not?
2. Can a handler inside a role be notified by a task outside the role? What risk do colliding handler names pose?
3. Why does `src: demo.conf.j2` in the `template` module find the file under `templates/` even when the task resides in `tasks/deploy.yml`?
4. What is the difference between `role_path`, `playbook_dir`, and `dest` on a managed host?
5. Why can calling `meta: flush_handlers` affect multiple roles within the same play?

## References

- [Ansible Community Documentation — Roles](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html): directory structure, role loading, and entry point files.
- [Ansible Community Documentation — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html): `notify`, `listen`, scope, ordering, and handler timing.
- [Ansible Community Documentation — Search paths in Ansible](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbook_pathing.html): relative local file resolution and `ansible_search_path`.
- [Ansible Lint — no-relative-paths](https://docs.ansible.com/projects/lint/rules/no-relative-paths/): recommendations for placing files in `files/` and templates in `templates/`.

**Takeaway:** Role conventions let Ansible load the right tasks, handlers, and resources; `notify`/`listen` ensures service actions are scheduled only when real changes occur. By always knowing whether a path resides on the controller or managed host and deliberately managing handler flush timing, your roles become far easier to reuse in multi-host configuration workflows.

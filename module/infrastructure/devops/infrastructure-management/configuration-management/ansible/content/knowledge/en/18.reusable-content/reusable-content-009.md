# Designing a Clear Input Interface Before Converting Tasks into a Role

> **Chapter:** Reusable Content  
> **Module scope:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — mastering infrastructure configuration automation with Ansible: inventories, target host connections, playbooks, modules, variables and Jinja2, organizing roles/collections, Vault, change verification, and consistent multi-host operations.

## 1. Why Design the Input Interface Before Creating a Role?

A playbook often begins with a few concrete tasks: installing packages, creating directories, generating configuration files from templates, and starting a service. When the same workflow needs to run across test, staging, and production environments, you may want to turn those tasks into a **role** for reuse.

However, **moving tasks into `roles/<role_name>/tasks/main.yml` is not enough to make a good role**. If the role still reads ambiguously named variables, implicitly relies on the first project's inventory, or forces users to edit templates directly, it merely relocates code without creating a reusable component.

A role's input interface (or *contract*) answers five questions:

1. What information must the caller supply?
2. What information has a sensible default that can be overridden?
3. What is the data type, value domain, and business meaning of each variable?
4. Which variables are internal details that the caller does not need to know?
5. How does the role detect and report misconfigurations before modifying the system?

With a clear interface, operators can pass the same input contract from multiple inventories, playbooks, or collections and still obtain predictable results.

### Lesson Objectives

After this lesson, you will be able to:

- Identify hard-coded values and implicit dependencies in a group of tasks.
- Select required variables, optional variables, and default values for a role.
- Design clearly scoped variable names, define types, and establish validation rules.
- Document the contract using `defaults/main.yml`, `meta/argument_specs.yml`, and supplementary business assertions.
- Invoke a role from a playbook/inventory, and test valid and invalid inputs before applying across multiple machines.
- Evaluate when to expand a role's interface versus keeping implementation details internal.

## 2. Viewing Existing Tasks as a Component with Inputs

Suppose a DevOps team configures Nginx as a reverse proxy in front of an application running on port 3000. The initial playbook might look like this:

~~~yaml
# playbooks/proxy-before.yml
- name: Configure reverse proxy for application
  hosts: edge
  become: true

  tasks:
    - name: Install Nginx
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure Nginx is running
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

    - name: Create proxy configuration
      ansible.builtin.copy:
        dest: /etc/nginx/conf.d/managed-proxy.conf
        owner: root
        group: root
        mode: "0644"
        content: |
          server {
              listen 8080;
              server_name _;
              location / {
                  proxy_pass http://127.0.0.1:3000;
              }
          }
      notify: Reload Nginx

  handlers:
    - name: Reload Nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
~~~

This example assumes machines in the `edge` inventory group run Linux, have the `nginx` package/service available, and have a primary Nginx configuration that includes `/etc/nginx/conf.d/*.conf`. Those are **the role's applicability conditions**, which must be documented; never pretend that renaming variables alone makes a role work on every operating system.

Values that vary between environments are the listen port, virtual host name, and backend application address/port. Conversely, how Nginx is installed, the file path managed by the role, and the reload action can remain internal details of this role version.

An initial analysis:

| Item in Tasks | Role | Design Decision |
|---|---|---|
| `127.0.0.1` (application host) | Varies per deployment | **Required** input |
| `3000` (application port) | Varies per deployment | **Required** input |
| `8080` (proxy port) | Has a common example default | **Optional** input, default `8080` |
| `_` (virtual host name) | Can use Nginx's default | **Optional** input, default `_` |
| `/etc/nginx/conf.d/managed-proxy.conf` | Role-owned file | **Internal detail**, no need to expose as a variable yet |
| Package/service name `nginx` | Declared platform dependency | **Internal detail** within the supported Linux scope |
| `hosts: edge`, `become: true` | Play deployment/privilege policy | **Playbook** responsibility, not embedded in the role interface |

Key point: **do not turn every parameter of every module into a public variable**. A role with dozens of unprincipled knobs is harder to use than a role with four well-documented inputs.

## 3. Defining the Contract Before Writing Role Code

### 3.1. Creating an Input Table

Choose a consistent prefix, such as `reverse_proxy_`, to minimize name collisions with variables from plays, inventories, or other roles. Proposed contract:

| Public Variable | Type | Required | Default | Meaning and Constraints |
|---|---|---|---|---|
| `reverse_proxy_upstream_host` | String | Yes | None | Target application hostname or IP, without `http://` or port, non-empty |
| `reverse_proxy_upstream_port` | Integer | Yes | None | Application TCP port; from 1 to 65535 |
| `reverse_proxy_listen_port` | Integer | No | `8080` | Nginx listen port; from 1 to 65535 |
| `reverse_proxy_server_name` | String | No | `"_"` | Nginx virtual host name; `_` used as the example default |

The two upstream variables are required because **guessing a backend can route traffic to the wrong service**. For the listen port and server name, the team already has safe defaults within the problem scope. Never supply a dummy default like `CHANGEME` for a required variable and treat it as valid configuration.

The table also clarifies **units and structure**. If `reverse_proxy_upstream_host` were allowed to contain a full URL while also accepting `reverse_proxy_upstream_port`, a caller could pass `http://api:3000` alongside port `3001`, creating a contradictory contract. Pick one representation and keep it consistent.

### 3.2. Separating Public, Internal, and Execution Context

- **Public input:** variables committed in the contract table; callers can override them and expect the role to handle them.
- **Internal implementation:** task names, templates, handlers, and paths managed internally by the role; these can change internally without breaking the contract.
- **Execution context:** host groups, inventory, SSH connections, `become`, run limits, and privilege escalation; orchestrated by the playbook and inventory.
- **Sensitive input:** if the role later adds tokens, passwords, or private keys, design a dedicated provisioning flow using Ansible Vault, access controls, and `no_log` on appropriate tasks. The current reverse proxy example **requires no secrets**, so do not invent password variables just to fill out a list.

Do not place a public variable in `vars/main.yml` merely because it is easy to find. Variables declared in `defaults/main.yml` have low precedence and are designed to be overridden by callers; variables in `vars/main.yml` have higher precedence, making them suited for internal values that should rarely change. Still account for Ansible's full *variable precedence* rules whenever variable sources overlap.

### 3.3. Setting Clear Acceptance Criteria

Before converting tasks, write down the expected behavior of the role:

- Missing `reverse_proxy_upstream_host` or `reverse_proxy_upstream_port` → input validation error; do not run configuration tasks.
- Port equal to 0 or greater than 65535 → error clearly explaining the invalid value.
- Switching from backend A to backend B → configuration file updates and notifies the handler only when content changes.
- Re-running with identical inputs → no unnecessary configuration changes (idempotence).
- Using `--check --diff` → previews changes that supporting modules can simulate; this is not definitive proof that a real run will succeed in full.

A visual representation of the responsibility flow:

~~~mermaid
flowchart LR
    A["Inventory / playbook"] -->|"Pass public inputs"| B["Role interface"]
    B --> C["Check types, required fields, value ranges"]
    C -->|"Valid"| D["Tasks and Jinja2 templates"]
    D --> E["Handlers when configuration changes"]
    C -->|"Invalid"| F["Fail early with clear error"]
~~~

## 4. Implementing the Role from the Agreed Contract

A minimal layout for the example:

~~~text
project/
├── inventory/
│   ├── hosts.yml
│   └── group_vars/
│       └── edge.yml
├── playbooks/
│   └── reverse-proxy.yml
└── roles/
    └── reverse_proxy/
        ├── defaults/
        │   └── main.yml
        ├── meta/
        │   └── argument_specs.yml
        ├── tasks/
        │   └── main.yml
        ├── templates/
        │   └── managed-proxy.conf.j2
        └── handlers/
            └── main.yml
~~~

These are **illustrative snippets within the lesson**; exact paths in production must match your repository layout and Ansible version.

### 4.1. Declaring Defaults in `defaults/main.yml`

~~~yaml
# roles/reverse_proxy/defaults/main.yml
---
reverse_proxy_listen_port: 8080
reverse_proxy_server_name: "_"
~~~

Do not declare defaults for the two required variables. That way, a missing backend is never masked by a value that happens to work in a development environment.

### 4.2. Documenting and Validating the Interface with Argument Specs

With Ansible Core versions supporting role argument specifications (since 2.11), a role can declare options for the `main` entry point in `meta/argument_specs.yml`:

~~~yaml
# roles/reverse_proxy/meta/argument_specs.yml
---
argument_specs:
  main:
    short_description: "Install and configure Nginx reverse proxy"
    description:
      - "Creates a virtual host proxying to the specified backend."
    options:
      reverse_proxy_upstream_host:
        type: str
        required: true
        description:
          - "Hostname or IP address of the backend, without scheme or port."
      reverse_proxy_upstream_port:
        type: int
        required: true
        description:
          - "TCP port of the backend."
      reverse_proxy_listen_port:
        type: int
        required: false
        default: 8080
        description:
          - "Listening port of Nginx."
      reverse_proxy_server_name:
        type: str
        required: false
        default: "_"
        description:
          - "The virtual host server_name value."
~~~

When the role is invoked, Ansible automatically injects an argument validation step against the specification before the main tasks: checking required variables, types, and constraints supported by the spec. This ensures interface errors are reported at the point of use. The `default` field in the specification documents the contract; the actual runtime default of the role is defined in `defaults/main.yml`, so both places must remain synchronized during maintenance.

**Limitation:** integer type validation alone does not ensure a number lies within a valid TCP port range. Rules like "1 to 65535" require additional checks.

### 4.3. Validating Business Constraints Before Modifying the System

~~~yaml
# roles/reverse_proxy/tasks/main.yml
---
- name: Validate reverse proxy inputs
  ansible.builtin.assert:
    that:
      - "reverse_proxy_upstream_host | trim | length > 0"
      - "reverse_proxy_upstream_port | int >= 1"
      - "reverse_proxy_upstream_port | int <= 65535"
      - "reverse_proxy_listen_port | int >= 1"
      - "reverse_proxy_listen_port | int <= 65535"
    fail_msg: >-
      reverse_proxy_upstream_host must be non-empty;
      reverse_proxy_upstream_port and reverse_proxy_listen_port
      must be in the range 1..65535.

- name: Install Nginx
  ansible.builtin.package:
    name: nginx
    state: present

- name: Ensure Nginx service is ready
  ansible.builtin.service:
    name: nginx
    state: started
    enabled: true

- name: Update role-managed virtual host
  ansible.builtin.template:
    src: managed-proxy.conf.j2
    dest: /etc/nginx/conf.d/managed-proxy.conf
    owner: root
    group: root
    mode: "0644"
  notify: "Validate and reload Nginx"
~~~

Validation is placed ahead of every task that mutates the target host. The `assert` module expresses role invariants with meaningful messages for operators. For more complex rules (e.g., if TLS is enabled then both certificate and key must be supplied), add cross-variable assertions rather than silently fixing bad input.

### 4.4. Templating Only the Interface Parts

~~~jinja2
# roles/reverse_proxy/templates/managed-proxy.conf.j2
server {
    listen {{ reverse_proxy_listen_port }};
    server_name {{ reverse_proxy_server_name }};

    location / {
        proxy_pass http://{{ reverse_proxy_upstream_host }}:{{ reverse_proxy_upstream_port }};
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
~~~

Jinja2 expressions consume data from the validated contract. Fixed Nginx directives remain inside the template. Do not use ambiguous variable names such as `host` or `port` because they collide easily with other variables and are hard to trace when debugging across multiple hosts.

In real systems, inputs used to generate service configs should originate from trusted configuration sources. If hostnames or server names come from untrusted users, add appropriate syntax validation rules to avoid generating malformed configuration files.

### 4.5. Separating Handlers and Running Only When Needed

~~~yaml
# roles/reverse_proxy/handlers/main.yml
---
- name: Validate Nginx configuration syntax
  ansible.builtin.command: nginx -t
  changed_when: false
  listen: "Validate and reload Nginx"

- name: Reload Nginx configuration
  ansible.builtin.service:
    name: nginx
    state: reloaded
  listen: "Validate and reload Nginx"
~~~

Both handlers listen to the same notification topic. Ansible runs handlers in definition order, so `nginx -t` syntax checking happens before reloading. If syntax validation fails, the check task fails and the subsequent reload step does not execute in normal flow.

Handlers run when the `template` task reports a change, avoiding unnecessary reloads on every playbook run. This example still has a caveat: the new file has already been written before `nginx -t` runs, so production operations need proper staging validation and rollback procedures. In check mode, validation commands do not replace testing rendered configurations during a real run.

## 5. Letting Callers Use the Role Without Knowing Internals

### 5.1. Separating Per-Environment Data from the Role

The inventory defines target host groups:

~~~yaml
# inventory/hosts.yml
---
all:
  children:
    edge:
      hosts:
        edge01.example.net:
        edge02.example.net:
~~~

Environment variables can live in `inventory/group_vars/edge.yml`:

~~~yaml
# inventory/group_vars/edge.yml
---
app_backend_host: "10.20.0.15"
app_backend_port: 3000
~~~

In the playbook, map environment variables to **the published interface**:

~~~yaml
# playbooks/reverse-proxy.yml
---
- name: Deploy reverse proxy to edge servers
  hosts: edge
  become: true

  roles:
    - role: reverse_proxy
      vars:
        reverse_proxy_upstream_host: "{{ app_backend_host }}"
        reverse_proxy_upstream_port: "{{ app_backend_port }}"
        reverse_proxy_listen_port: 8080
        reverse_proxy_server_name: "app.example.net"
~~~

This mapping separates two naming layers: `app_backend_*` belongs to the project/environment; `reverse_proxy_*` is the role's contract. Tomorrow the role can be reused in another playbook with a different inventory without touching any tasks or templates.

You can also invoke the role dynamically when runtime conditions are needed:

~~~yaml
- name: Configure proxy only on enabled hosts
  ansible.builtin.include_role:
    name: reverse_proxy
  vars:
    reverse_proxy_upstream_host: "{{ app_backend_host }}"
    reverse_proxy_upstream_port: "{{ app_backend_port }}"
  when: enable_reverse_proxy | default(false) | bool
~~~

`roles:` and `import_role` typically fit bringing a role into the play structure statically; `include_role` is the dynamic invocation method. Whichever invocation method you pick, the input contract should retain the same meaning. When using `include_role`, the condition on the enclosing task determines whether the role enters execution.

### 5.2. Defaults, Required Variables, and Precedence

Consider three invocations:

~~~yaml
# Valid: pass only the two required variables; listen port uses default 8080
vars:
  reverse_proxy_upstream_host: "10.20.0.15"
  reverse_proxy_upstream_port: 3000
~~~

~~~yaml
# Valid: override defaults for production
vars:
  reverse_proxy_upstream_host: "backend.prod.example.net"
  reverse_proxy_upstream_port: 8443
  reverse_proxy_listen_port: 9000
  reverse_proxy_server_name: "api.example.net"
~~~

~~~yaml
# Invalid: missing required variable and port out of allowed range
vars:
  reverse_proxy_listen_port: 70000
~~~

In the last example, the `required` check reports the missing backend; if you supply the backend while leaving port `70000`, `assert` blocks the invalid value. That is why both **interface validation** and **business constraint validation** are needed.

Ansible has many variable sources—role defaults, inventory `group_vars/host_vars`, play vars, role vars, and extra vars (`-e`)—each with its own precedence order. When encountering an unexpected value, trace the variable source and precedence rules before editing tasks. Never design a role to rely on a global variable that "happened to exist" outside the published contract.

## 6. Verification Workflow Before Rolling Out to Multiple Hosts

Contract design only proves its value when tested with both valid and invalid inputs. A practical testing sequence for this example:

| Order | Check | Purpose |
|---|---|---|
| 1 | Inspect inventory with `ansible-inventory --graph` | Confirm the `edge` group contains the right hosts |
| 2 | `ansible-playbook --syntax-check` | Catch parseable playbook/role syntax issues |
| 3 | Intentionally omit a required variable in test | Verify the `required` error fires before configuring |
| 4 | Test ports `0` and `70000` | Verify the `1..65535` range check |
| 5 | `--check --diff --limit` on a single host | Preview changes supported by modules |
| 6 | Apply to a test machine; check Nginx and traffic flow | Prove the configuration works end-to-end |
| 7 | Re-run with identical inputs | Catch unnecessary repeated changes |
| 8 | Expand `--limit` across machine groups | Reduce blast radius during rollout |

Reference commands run from `project/`:

~~~bash
ansible-inventory -i inventory/hosts.yml --graph

ansible-playbook -i inventory/hosts.yml \
  playbooks/reverse-proxy.yml --syntax-check

ansible-playbook -i inventory/hosts.yml \
  playbooks/reverse-proxy.yml --check --diff --limit edge01.example.net

ansible-playbook -i inventory/hosts.yml \
  playbooks/reverse-proxy.yml --limit edge01.example.net
~~~

Some modules cannot be fully simulated in check mode. For example, on a host where Nginx is not yet installed, simulating package installation does not guarantee subsequent dependent steps have everything required to run. Therefore, treat `--check` output as **a limited preview**, followed by validation in a real test environment. Do not run `--diff` indiscriminately on tasks handling secrets because diff output can expose data in logs.

For roles rolling out updates across fleets, combine run limits, batched rollouts (such as `serial` in the playbook), handlers, and post-deploy monitoring. These are operational controls outside the role's input interface.

## 7. Common Mistakes When Extracting Tasks into a Role

| Sign | Consequence | Fix |
|---|---|---|
| Role reads `app_port`, `host`, `env` without documentation | Callers must read internal code; high risk of name collisions | Add prefixes, publish a variable table, and declare argument specs |
| Every variable has a default, including backend hostname | Can misconfigure traffic to the wrong destination and only notice in production | Keep critical destination identifiers required |
| Copy tasks verbatim with hard-coded paths, ports, environment names | Role is not reusable | Extract genuinely varying values; keep internal details stable |
| Expose every module option as a role variable | Bloated API, hard to maintain and keep compatible | Expose only variables serving an actual use case |
| Put public inputs in `vars/main.yml` | Callers struggle to override values as expected | Use `defaults/main.yml` for public defaults |
| Validate values after installing packages or modifying files | System is already altered before input error fires | Validate at the top of `tasks/main.yml` |
| Store real tokens/passwords in defaults or debug tasks | Leaks into repository or logs | Use Vault/secure secret stores, restrict permissions, mask logs appropriately |
| Reuse one variable name with inconsistent meanings/types | Templates or tasks misinterpret inputs | Pick one clear structure/unit, validate types, and provide examples |
| Rename or change variable semantics in an active role | Breaks existing playbooks and inventories | Preserve backwards compatibility or establish a versioning/migration process |

### When Should You Add a Public Variable?

Expand the interface only after answering:

- Is there at least one real deployment requirement that needs to vary this value?
- Does the value carry stable meaning for **role consumers**, rather than being a task implementation detail?
- What will the default be, and when should it be required?
- Are there interaction rules with existing variables?
- If the variable is later removed, which playbooks could break?

For example, adding TLS should not stop at adding `reverse_proxy_tls_enabled`. The expanded interface must also define certificate/key sources, requirements when TLS is on, secret access permissions, HTTPS port configuration rendering, and pre-reload checks. If the team does not yet support those scenarios completely, keep the role's current scope focused.

If the role is packaged into an **Ansible collection**, distribution paths and invocation can switch to fully qualified names like `namespace.collection.role_name`. Packaging does not replace a variable contract; on the contrary, the API must be even more stable once external consumers outside the repository call it.

## 8. Practice Exercises

**Scenario:** A team operates two environments sharing the reverse proxy role:

| Environment | Backend | Backend Port | Nginx Port | Server Name |
|---|---|---|---|---|
| staging | `10.10.2.12` | `3000` | `8080` | `staging.example.net` |
| production | `10.20.8.40` | `4000` | `80` | `app.example.net` |

Complete step by step:

1. Write two inventory variable sets (e.g., `group_vars/staging.yml` and `group_vars/production.yml`) holding the different values while keeping the role untouched.
2. Pass inputs to the role matching the contract table without editing `tasks/main.yml` or templates directly.
3. Try omitting `reverse_proxy_upstream_host` in staging; explain why this constitutes a contract failure.
4. Try setting `reverse_proxy_listen_port: 65536`; identify which validation layer must catch it.
5. Run a preview on a test host; after applying for real, re-run to verify idempotence.
6. Suppose an optional access log path needs to be added: decide whether to expose a new variable, and specify its name, type, default, and impact on existing playbooks.

**Self-verification criteria:** there is a well-documented set of public inputs; required variables have no dummy defaults; invalid values are rejected early; environments differ only in data passed to the role; repeated runs cause no spurious configuration changes.

## 9. Key Takeaways

A solid design workflow follows **analyze tasks → identify points of variation → publish input contract → validate contract → write role → test across environments**. Putting interface design ahead of moving code turns a role into a comprehensible and controllable reusable unit.

In Ansible, that clarity shows up simultaneously in prefixed variable names, `defaults/main.yml` for public defaults, `meta/argument_specs.yml` for input shape validation, `assert` checks for business rules, and playbooks/inventories taking responsibility for host selection and environment data. This forms the foundation for scaling to roles, collections, Vault, and consistent multi-host change management.

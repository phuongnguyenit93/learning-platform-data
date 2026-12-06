# Writing Role READMEs, Usage Examples, and Compatibility Commitments

An **Ansible role** can automatically install packages, place configuration files in the right locations, manage services, and apply the same configuration across many hosts. Yet if role consumers do not know which variables to pass, which operating systems are supported, which privileges are required, or which versions are compatible, that role is very hard to reuse safely. Every role therefore needs a **README** explaining its usage interface and a **compatibility commitment** backed by testing evidence.

This lesson belongs to the **Roles** chapter of the Ansible infrastructure configuration automation module. It connects role documentation with inventory, playbooks, modules, Jinja2 variables, collections, Ansible Vault, change verification, and consistent multi-host operations.

## 1. The README Is the Role's Usage Contract

A README must answer the questions someone needs to know **before calling the role**:

| What Users Need to Know | What the README Should Answer |
| --- | --- |
| What does the role do? | Resources created/modified; expected end state; what is out of scope. |
| Where does it run? | Supported operating systems, Ansible versions, Python, architectures, or platforms. |
| What must be prepared? | Inventory, appropriate SSH/WinRM connectivity, **become** privileges, package manager, network, secrets. |
| How is it installed and called? | How to install the role/collection, directory layout, minimal runnable playbook. |
| How is it configured? | Public variables, data types, defaults, valid values, effects, and examples. |
| What does the role depend on? | Other roles/collections, modules, packages, or services that must exist. |
| What happens when it runs? | Handlers, restarts/reloads, file impacts, tags, idempotency, check mode, diff. |
| Is the interface stable? | Variable renaming policy, upgrades, backward compatibility, tested versions. |
| How are errors handled? | Verification steps, safe logging, known limitations, and rollback guidance. |

Place the README at the root directory of the role so users can read it whether the role is distributed via Git, Ansible Galaxy, or inside a collection. A README does not replace code, but it serves as the reference for the **public interface**: users should not have to read all of **tasks/main.yml**, **handlers/main.yml**, and **defaults/main.yml** just to guess how to use it.

### Recommended Document Structure

A maintainable README typically follows this order:

1. **Name, purpose, scope**, and role behavior.
2. **Requirements and compatibility**: OS, versions, privileges, connectivity, and dependencies.
3. **Input variables**: table of variables with defaults, types, and constraints.
4. **Minimal example**: inventory, playbook, and execution commands.
5. **Practical examples**: overriding variables from inventory, using Vault, or combining multiple roles.
6. **Operational behavior**: file changes, services, handlers, check mode, idempotency, tags.
7. **Verification, version changes, and troubleshooting**.
8. **License, author/maintainers, and issue reporting** where appropriate.

You can add a **CHANGELOG.md**, design notes, and contributing guides, while keeping the README complete enough for a user to run a basic deployment without hunting across many files.

## 2. End-to-End Example: Web Server Configuration Role

Suppose the operations team builds a **web_server** role to install **nginx** on Ubuntu, manage the default virtual host configuration, and ensure the service is running. This is an **illustrative role**, not a pre-installed role or one already tested in the current environment.

Typical directory tree:

~~~text
roles/
└── web_server/
    ├── README.md
    ├── defaults/
    │   └── main.yml
    ├── handlers/
    │   └── main.yml
    ├── meta/
    │   ├── main.yml
    │   └── argument_specs.yml
    ├── tasks/
    │   └── main.yml
    ├── templates/
    │   └── site.conf.j2
    └── tests/
        └── ...
~~~

In this role:

- **tasks/main.yml** installs nginx, deploys the config file from a Jinja2 template, enables and starts the service.
- **defaults/main.yml** holds default values users can override.
- **handlers/main.yml** defines the reload action when configuration changes.
- **meta/main.yml** declares metadata and role dependencies.
- **meta/argument_specs.yml** describes the interface and can trigger type and required-parameter validation when the role runs on supported Ansible versions.
- **README.md** states the inputs, side effects, and supported versions.

In the example, the public interface has two variables: **web_server_port** (TCP port, default 8080) and **web_server_server_name** (Nginx server name, default underscore). Because the template task deploys to **/etc/nginx/sites-available/default**, the README must warn that this file can be overwritten—a critical impact to know before introducing the role into live infrastructure.

## 3. Writing a Reusable Sample README

Below is a **sample README for the hypothetical web_server role**. Teams must adjust paths, values, privileges, and versions to match actual code. Fields relating to **CI results** should only be turned into "tested" claims after corresponding test runs pass.

~~~~markdown
# web_server

Installs and configures Nginx for a static website on Ubuntu.
The role manages the nginx package, the default virtual host configuration, and
the nginx service state. It does not deploy application code or provision TLS certificates.

## Requirements

- Managed nodes: Ubuntu 22.04 or 24.04 (target platforms).
- Control node: ansible-core and Python versions matching the role's verified
  compatibility matrix.
- SSH connectivity to hosts from inventory.
- become (sudo) privileges to install packages, write /etc/nginx, and manage services.
- Configured APT repositories so hosts can download the nginx package.

## Public Variables

| Variable | Type | Default | Description |
| --- | --- | --- | --- |
| web_server_port | int | 8080 | Port Nginx listens on, from 1 to 65535. |
| web_server_server_name | str | "_" | server_name directive in Nginx configuration. |

Place actual defaults in defaults/main.yml. Override via
group_vars/host_vars, play vars, or at role invocation as needed.
Do not place sensitive information in the README or defaults.

## Minimal Example

Inventory (inventory.ini):

~~~ini
[web]
web01 ansible_host=192.0.2.10 ansible_user=deploy
~~~

Playbook (site.yml):

~~~yaml
---
- name: Configure web servers
  hosts: web
  become: true
  gather_facts: true

  roles:
    - role: web_server
      vars:
        web_server_port: 8080
        web_server_server_name: app.example.internal
~~~

Check and apply:

~~~bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff
ansible-playbook -i inventory.ini site.yml --limit web01
~~~

The address 192.0.2.10 is illustrative only; replace with a real host.
Run the playbook from the parent directory containing roles/web_server/ or configure
roles_path accordingly.

## Side Effects and Limitations

- Installs the nginx package via APT if not present.
- Manages /etc/nginx/sites-available/default.
- Enables and starts the nginx service.
- Notifies the nginx reload handler when the template changes.
- Actions run only when hosts match inventory and applicability conditions.
- Manual edits on managed files are not guaranteed to be preserved.

## Verified Compatibility

Populate the table with combinations of ansible-core, OS, and Python that passed
CI/integration tests; include role version, run date, and links to evidence.
Do not claim support for untested combinations.

## Upgrades, Security, and Support

- Review CHANGELOG before changing role versions.
- Pin role/collection versions in production environments.
- Use Ansible Vault or an appropriate secret manager for secrets.
- Report bugs with role version, ansible-core version, OS, sanitized command
  without secrets, and reproduction steps.
~~~~

A good public README never states "supports all Ubuntu/Ansible versions" if the team only tested a few combinations. Aim for **clear scope, transparent evidence, and repeatability**.

## 4. Input Variables: Documentation Must Match Defaults and Argument Specs

Variables the role exposes for user customization are part of its API. Prefixing by role name avoids collisions when a playbook loads multiple roles:

~~~yaml
# roles/web_server/defaults/main.yml
---
web_server_port: 8080
web_server_server_name: "_"
~~~

In the README, document each variable with:

| Attribute | Example | Why Needed |
| --- | --- | --- |
| Name | **web_server_port** | Users know the exact variable name to pass. |
| Type | **int** | Prevents accidentally passing strings/lists to templates or modules. |
| Default | **8080** | Clarifies behavior when unoverridden. |
| Valid values | **1–65535** | Defines bounds for input validation. |
| Impact | Creates or updates Nginx **listen** directive | Shows changes may affect service accessibility. |
| Secret? | No | Prevents confusion with variables requiring Vault encryption. |
| Dependencies | Port must be permitted in firewall | Separates role responsibilities from environment responsibilities. |

**defaults/main.yml** has low precedence, making it convenient for users to override via inventory or playbook. Conversely, values in **vars/main.yml** are harder to override; avoid placing public inputs there. Always check Ansible's actual variable precedence rules when multiple sources exist, especially **extra vars**.

You can create **meta/argument_specs.yml** to describe and validate role inputs:

~~~yaml
---
argument_specs:
  main:
    short_description: Cài và cấu hình Nginx
    description:
      - Quản lý Nginx trên các Ubuntu đã được kiểm thử.
    options:
      web_server_port:
        type: int
        required: false
        default: 8080
        description:
          - Cổng Nginx lắng nghe.
      web_server_server_name:
        type: str
        required: false
        default: "_"
        description:
          - Giá trị server_name của Nginx.
~~~

Ansible supports **role argument specifications** that automatically run a validation step when the role is called. However, **default** in argument specs describes the interface; **runtime default values** must still be declared in **defaults/main.yml**. Argument specs catch missing variables or type mismatches, but **do not validate all business constraints**: to enforce valid port bounds, a role can use an **ansible.builtin.assert** task:

~~~yaml
- name: Kiểm tra cổng web_server_port
  ansible.builtin.assert:
    that:
      - web_server_port | int >= 1
      - web_server_port | int <= 65535
    fail_msg: web_server_port phải từ 1 đến 65535.
~~~

In strict deployments, combine type validation with value validation; casting with **| int** can mask invalid inputs if left unchecked. Constraints like valid port ranges, domain formats, required variables, or OS types should be documented both in the README and in the role's validation logic.

## 5. Usage Examples Must Be Runnable and State Scope

### 5.1. Minimal Example with a Local Role

If the role resides at **roles/web_server/** in the project, you can use:

~~~yaml
# site.yml
---
- name: Thiết lập dịch vụ web
  hosts: web
  become: true
  roles:
    - role: web_server
~~~

Override defaults using inventory group vars:

~~~yaml
# group_vars/web.yml
---
web_server_port: 8080
web_server_server_name: "site.internal"
~~~

Illustrative inventory:

~~~ini
# inventory.ini
[web]
web01 ansible_host=192.0.2.10 ansible_user=deploy
web02 ansible_host=192.0.2.11 ansible_user=deploy
~~~

Both IP addresses in **192.0.2.0/24** are for documentation only. Replace them with real addresses and connection credentials.

~~~bash
ansible-playbook -i inventory.ini site.yml --list-hosts
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff
ansible-playbook -i inventory.ini site.yml --limit web01
ansible-playbook -i inventory.ini site.yml --limit web
~~~

This sequence reflects the purpose of each step: check target hosts, validate syntax, dry-run on one host, and only then expand. **--check** and **--diff** depend on individual module support; they do not replace testing in a staging environment. Actual apply commands should accompany a rollback or recovery plan when the role modifies service configuration.

### 5.2. Example with a Role in a Collection

A role inside a collection can be invoked using its full name, e.g., **example.platform.web_server**:

~~~yaml
---
- name: Chuẩn hóa cấu hình web
  hosts: web
  become: true
  roles:
    - role: example.platform.web_server
      vars:
        web_server_port: 8080
~~~

When using an external collection, documentation must specify the exact collection to install, tested versions, and distribution source. **example.platform.web_server** is purely illustrative; it does not imply such a collection exists. Prefer **FQCN** for modules and roles in collections whenever possible to avoid ambiguity and make dependencies obvious.

### 5.3. Example with Secret Variables

If a real role accepts credentials, tokens, or passwords, the README should show only **variable names and how to pass them**. Never copy real values into examples, logs, or Git:

~~~yaml
# site.yml
---
- name: Cấu hình ứng dụng
  hosts: app
  become: true
  vars_files:
    - vault.yml
  roles:
    - role: app_server
~~~

~~~bash
ansible-vault encrypt vault.yml
ansible-playbook -i inventory.ini site.yml --ask-vault-pass
~~~

This example uses a hypothetical **app_server** role that requires its own secret variable; it does not imply **web_server** above needs a password. README authors must identify which variables are secrets and set **no_log: true** on tasks handling sensitive values when needed, while also assessing exposure risks via **--diff**, error messages, and console output.

## 6. Declaring Role Dependencies and Metadata

The README must distinguish at least three dependency layers:

1. **System dependencies:** package manager, systemd, nginx package, sudo privileges, and connectivity to target hosts.
2. **Ansible dependencies:** **ansible-core** version, collections providing modules/plugins, and other roles if applicable.
3. **Data dependencies:** host vars, facts, template files, certificates, or secrets from Vault.

**meta/main.yml** can supply metadata for the Ansible Galaxy ecosystem:

~~~yaml
---
galaxy_info:
  author: Infrastructure Team
  description: Configure Nginx for supported Ubuntu servers
  license: MIT
  min_ansible_version: "2.19"
  platforms:
    - name: Ubuntu
      versions:
        - jammy
        - noble

dependencies: []
~~~

This is **illustrative metadata**. You must actually test the role before claiming compatibility with **ansible-core 2.19** or those two Ubuntu releases. **min_ansible_version** and **platforms** are declarative metadata; they **do not replace testing** or guarantee Ansible will automatically reject out-of-scope environments. If a real role has role dependencies, declare them under **dependencies** and document their expectations in the README.

For roles distributed from Git or Galaxy, projects can pin versions via **requirements.yml**. Example of a role installed from a Git repository:

~~~yaml
# requirements.yml
---
roles:
  - name: web_server
    src: git+https://git.example.net/infra/ansible-role-web-server.git
    version: v1.4.2
~~~

~~~bash
ansible-galaxy role install -r requirements.yml -p roles
~~~

The Git URL and **v1.4.2** tag are illustrative. Only use a tag, commit, or version that actually exists. For **collections**, use collection installation mechanisms and pin their versions accordingly; do not assume installing a role automatically resolves all collection dependencies. A role's README should point users to project requirements files when reproducing environments.

## 7. Turning "Compatibility" into a Verifiable Commitment

Saying "this role is compatible with Ansible" is too vague. A useful commitment must specify at least:

- **Role version:** which release or commit.
- **Control node:** supported range of **ansible-core**, Python, and required plugins/collections.
- **Managed node:** operating system and version, architecture if relevant, Python/interpreter, or connection method.
- **Committed behavior:** fresh install, idempotent rerun, upgrades, handling pre-existing state, check/diff, handlers.
- **Evidence:** CI job, integration test logs, or staging run results.
- **Limitations:** untested platforms, unsupported modes, known risks.

Example **test plan matrix** for the hypothetical web_server role:

| ansible-core | Managed Node | Planned Test Scope | Documentation Status |
| --- | --- | --- | --- |
| 2.19 | Ubuntu 22.04 | Syntax, lint, apply, idempotency, verify service | Claim support only when all PASS |
| 2.19 | Ubuntu 24.04 | Syntax, lint, apply, idempotency, verify service | Claim support only when all PASS |
| 2.20 | Ubuntu 24.04 | Syntax, lint, apply, idempotency, verify service | Claim support only when all PASS |
| Other versions | Unspecified | No evidence | Not committed |

**The rows above are an illustrative test plan, not executed test results.** When converting to a real README, replace each status with actual results including date, pipeline ID, and role version. If an Ansible or OS release has reached vendor end-of-life, state that clearly and consider dropping it from the matrix; "the role still runs" does not mean the vendor still ships security patches.

### 7.1. What Should the Test Suite Cover?

| Test Type | What to Verify |
| --- | --- |
| Static checks | Valid YAML, **ansible-playbook --syntax-check**, **ansible-lint** per project rules. |
| Initial install | Role creates expected configuration and service reaches desired state. |
| Idempotency | Repeat run on unchanged environment; second run reports no unnecessary changes. |
| Check mode | Reports expected changes for supported modules; does not fail erroneously on unapplied state. |
| Diff mode | Useful config diffs without leaking secrets. |
| Handlers | Reload/restart occurs only when needed; no unexpected service interruption. |
| Upgrade | Can upgrade from previous role version using active variables/configs. |
| Multi-host | Role works across every host in inventory without unpredictable divergence. |
| Failure cases | Missing privileges, unavailable package, wrong variable type, invalid Nginx config. |

**Molecule**, containers, VMs, or CI pipelines can help exercise multiple combinations, provided the chosen runner matches the operations being tested. A role managing systemd/nginx, for instance, typically requires a VM or properly configured container; a minimal container without a service manager cannot verify real runtime behavior.

When promising check-mode support, distinguish **providing useful preview information** from **guaranteeing simulation of every side effect**. Some modules, commands, or tasks depending on newly created state behave differently under **--check**. The commitment should clarify what is verified.

### 7.2. Backward Compatibility of Variables and Behavior

For a role called by many playbooks, interface changes can cause failures even when tasks still execute:

| Change | Impact on Users | Handling Strategy |
| --- | --- | --- |
| Rename **web_server_port** | Existing playbooks passing old name stop working | Provide transition period, deprecation warnings, and migration guide. |
| Change default port from 8080 to 80 | Existing deployments change behavior without playbook edits | Treat as breaking change; bump version and document clearly. |
| Change managed config file path | Can affect manual files or other roles | Document impact, test upgrades, provide rollback steps. |
| Drop Ubuntu 22.04 support | A host group falls out of scope | Announce in advance, update matrix and replacement plan. |
| Switch handler from reload to restart | May drop active connections | Highlight in CHANGELOG and assess production impact. |

If a project adopts **Semantic Versioning**, it can bump **MAJOR** for breaking changes, **MINOR** for backward-compatible features, and **PATCH** for compatible fixes. Above all, define a clear policy and follow it; not every public role automatically guarantees SemVer. Tag releases and publish changelogs matching approved changes.

## 8. Writing Examples as Documentation Tests

A good example lets the reader reproduce it on the target environment:

1. **Specify prerequisites clearly:** inventory with matching groups, role paths, variables, and **become** privileges.
2. **Use actual role variable names:** if the README mentions **web_server_port**, then **defaults/main.yml**, argument specs, and templates must read that exact variable.
3. **Depend only on stated requirements:** if tasks need Python on targets, package repos, collections, or Vault, state them explicitly.
4. **Show pre-execution checks:** **--list-hosts**, **--syntax-check**, **--check**, **--diff** where appropriate.
5. **Show post-run verification:** confirm Nginx is running, config is valid, and the expected port serves traffic.
6. **Do not confuse "succeeded" with "correct behavior":** a playbook returning exit code 0 does not by itself prove the service meets requirements or accepts traffic.

Example post-check steps on Ubuntu:

~~~bash
# Run on the managed host over an appropriate connection
sudo nginx -t
sudo systemctl is-active nginx
sudo ss -ltn
~~~

**nginx -t** verifies config syntax; **systemctl is-active nginx** checks the service is active; **ss -ltn** shows listening TCP sockets. Cross-check against the configured port and firewall policy. To verify reachability from a client, run an appropriate HTTP check rather than inferring external access from service status alone.

If the README suggests running **--tags config** or **--skip-tags deploy**, make sure the role actually defines those tags. Tags do not automatically pull in prerequisite steps; dynamic **include_tasks/include_role** also requires handling tag inheritance properly. Document only stable tags users are allowed to rely on.

## 9. Keeping README and Role Synchronized Through the Lifecycle

A role change workflow can be structured as follows:

~~~mermaid
flowchart TD
  A[Modify task, variable, or dependency] --> B[Update defaults, argument_specs, and README]
  B --> C[Check examples and syntax]
  C --> D[Run integration tests on target matrix]
  D --> E{All commitment criteria pass?}
  E -- No --> F[Fix code or narrow commitment]
  F --> C
  E -- Yes --> G[Update CHANGELOG and version]
  G --> H[Release with test evidence]
~~~

This workflow does not mandate a specific CI system; the key is that **code, examples, compatibility table, and version** are reviewed together in the same change.

Prevent documentation drift with a review checklist:

- Do variable names in the README match **defaults/main.yml** and **meta/argument_specs.yml**?
- Were the playbook examples tested against the same role version in the PR?
- Do **meta/main.yml**, requirements, and the support matrix reflect the actual modules and collections used?
- Are effects on hosts, files, handlers, firewalls, and permissions accurately described?
- Are breaking changes or deprecations recorded in CHANGELOG?
- Do "tested" claims link to the corresponding test runs?
- Are passwords, tokens, private keys, or sensitive diffs excluded from examples and CI logs?

A README that clearly states **what is guaranteed** and **what has not been tested** helps consumers evaluate risk when reusing a role across dozens or hundreds of machines.

## 10. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| README lists only role name, no playbook | Users have to guess how to invoke it | Add minimal inventory/playbook and concrete run commands. |
| Examples use variables not in defaults | Examples fail or behave unpredictably | Sync variable names; document required variables. |
| Claims "supports all versions" | Users misunderstand supported scope | Publish only verified combinations and untested limits. |
| Uses local role syntax to explain collection roles without noting differences | Path or naming errors | Show **role: web_server** and **role: namespace.collection.role** separately. |
| Omits dependencies and **become** privileges | Fails mid-run | Document versions/collections, package managers, connections, and privileges. |
| Includes real secrets in README | Data exposure | Use placeholders, Vault, and proper log-masking controls. |
| Claims **--check/--diff** support when role runs side-effecting commands | Inaccurate simulation or unintended changes | Test per module and document limitations. |
| Fails to list managed/overwritten files | Users unexpectedly lose manual edits | Disclose managed paths, write scope, and backup/migration guidance. |
| Forgets to update README after renaming variables | Existing playbooks break after upgrade | Treat documentation as a mandatory part of every PR and release. |

## 11. Practice Exercises

**Exercise 1 – Reading a role interface.** For the example **web_server** role, list what information must be supplied before a real deployment: real host addresses, SSH/sudo privileges, network policy, ansible-core version, and CI results. Explain why each affects repeatability.

**Exercise 2 – Documenting a variable.** Add **web_server_document_root** defaulting to **/var/www/html**. Update the variable table, **defaults/main.yml**, argument specs description, Jinja2 template, and playbook example. Identify valid bounds and risks if users provide arbitrary paths.

**Exercise 3 – Compatibility matrix.** Build a matrix for two Ubuntu releases and two ansible-core versions your organization actually uses. Propose minimal tests and how to record CI runs. Distinguish **"tested and passing"**, **"untested"**, and **"unsupported"**.

**Exercise 4 – Breaking change.** A new role release renames **web_server_port** to **nginx_listen_port**. Write a migration guide that keeps older playbooks working during a transition period. State how to update README, CHANGELOG, defaults, and argument specs.

**Exercise 5 – Pre-publish review.** A README claims "does not restart services," yet **handlers/main.yml** uses **state: restarted** when the template changes. Point out the contradiction, how to inspect impact, and steps required before releasing.

## 12. Operational Conclusion

When reusing Ansible roles, treat the **README as a technical contract**: how to call the role, which variables may be customized, which resources are managed, which dependencies must be prepared, and which environments are verified. Examples must contain enough information to be reproduced, while compatibility commitments must rest on a tested matrix, explicit versions, and concrete evidence.

A role can have valid YAML and still be painful to operate if its interface is undocumented; conversely, a polished README gives no assurance if code, CI, and metadata are out of sync. Keeping all three aligned lets teams organize reusable roles and collections across many playbooks, inventories, and host groups while supporting controlled configuration changes.

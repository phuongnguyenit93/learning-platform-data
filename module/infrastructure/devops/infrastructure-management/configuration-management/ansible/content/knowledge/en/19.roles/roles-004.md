# Input Validation Using `argument_specs` in Ansible Roles

In Ansible, a **role** packages tasks, variables, templates, and handlers so they can be reused when configuring multiple machines. However, reusability is only reliable when callers know which variables the role expects and Ansible catches invalid values **before** tasks modify infrastructure. `argument_specs` defines an input contract for a role: variable names, data types, required variables, allowed values, and nested data structures.

This lesson belongs to the **Roles** chapter and focuses on designing, using, and testing a role's input contract in infrastructure configuration automation workflows with Ansible. The examples use syntax compatible with **ansible-core 2.11 and later** (the version that introduced role argument validation).

## 1. Learning Outcomes

After this lesson, you will be able to:

- Explain why a role should declare its inputs rather than merely reading variables directly inside tasks.
- Create `meta/argument_specs.yml` with the `main` entry point, `options`, `required`, `type`, `elements`, `choices`, and nested options.
- Invoke a role via `roles` or `ansible.builtin.include_role` and identify when input validation takes place.
- Distinguish the responsibilities of `argument_specs`, `defaults/main.yml`, and `ansible.builtin.assert`.
- Test both valid and invalid cases while avoiding variable-scoping pitfalls and secret exposure across multiple hosts.

## 2. The Problem: A Role Without an Input Contract

Suppose a web service configuration role reads the variable `web_config_port`:

~~~yaml
# roles/web_config/tasks/main.yml
- name: Hiển thị cổng sẽ cấu hình
  ansible.builtin.debug:
    msg: "Dịch vụ sẽ nghe trên cổng {{ web_config_port }}"
~~~

If the caller forgets to declare `web_config_port`, the task may fail with a "variable is undefined" error. If `web_config_port: "abc"` is passed, early tasks might still execute while only the configuration generation or service startup task fails. When running a playbook across many machines, late failures can leave infrastructure in an inconsistent state.

A role with an input contract makes clear:

| User's Question | How It Is Expressed in the Contract |
| --- | --- |
| Which variables must be provided? | `options` and `required: true` |
| What type must the variable be? | `type: int`, `str`, `bool`, `list`, `dict`… |
| What type are elements in a list? | `elements: str` when `type: list` |
| Which values are accepted? | `choices` |
| Which sub-keys does a dictionary require? | `type: dict` combined with nested `options` |
| What does the input mean? | `description` and `short_description` |

**Core point:** `argument_specs` validates structure and data types; business constraints such as "TCP port between 1 and 65535", "path must exist", or "two variables must be consistent" may still need additional checks inside tasks.

## 3. How Does Ansible Locate and Execute `argument_specs`?

A role typically has the following structure:

~~~text
playbook.yml
roles/
└── web_config/
    ├── defaults/
    │   └── main.yml
    ├── meta/
    │   └── argument_specs.yml
    └── tasks/
        └── main.yml
~~~

Ansible reads the contract definition at `roles/<role_name>/meta/argument_specs.yml`. In this file, the top-level key is `argument_specs`; beneath it are **entry points**. The `main` entry point corresponds to `tasks/main.yml`. A role can define additional entry points for other task files invoked via `tasks_from`.

When a role with a contract for an entry point is called, Ansible automatically inserts a parameter validation step before the tasks of that entry point. If validation fails, the role stops before executing its own configuration tasks. The automatic validation step carries the `always` tag; standard tag filtering should not be relied upon as a way to skip validation.

~~~text
Playbook calls role
        |
        v
Ansible resolves entry point and effective variables
        |
        v
Validate against meta/argument_specs.yml
        |
        +---- Invalid ---> Stop role, report input error
        |
        v
Execute tasks/main.yml (or selected tasks_from)
        |
        v
Tasks apply desired configuration state
~~~

Note: the values a role sees are governed by **Ansible's variable precedence and scoping rules**. The contract does not create an isolated parameter namespace like a function in a programming language; variables can come from inventory, `group_vars`, `host_vars`, playbooks, role defaults, or parameters passed at invocation. Therefore, assign a distinct prefix to public role variables, such as `web_config_`.

## 4. Complete Example: Declaring Inputs for a Web Configuration Role

We build a `web_config` role that accepts a service port, a package list, a service-enabled toggle, a log level, and a listen address. To keep focus on **validation**, the sample tasks only check constraints and print the received configuration; in a real system, replace the debug output with appropriate `template`, `package`, and `service` tasks.

### 4.1. Define the Contract

Create `roles/web_config/meta/argument_specs.yml`:

~~~yaml
argument_specs:
  main:
    short_description: Kiểm tra đầu vào cấu hình dịch vụ web
    description:
      - Xác thực các biến trước khi role áp dụng cấu hình.
      - Cổng dịch vụ phải được người gọi cung cấp.
    options:
      web_config_port:
        type: int
        required: true
        description:
          - Cổng TCP mà dịch vụ web sẽ sử dụng.

      web_config_packages:
        type: list
        elements: str
        required: false
        default:
          - nginx
        description:
          - Danh sách các gói cần cài đặt.

      web_config_enabled:
        type: bool
        required: false
        default: true
        description:
          - Có bật dịch vụ khi khởi động hệ thống hay không.

      web_config_log_level:
        type: str
        required: false
        default: info
        choices:
          - info
          - warning
          - error
        description:
          - Mức ghi log được hỗ trợ.

      web_config_bind:
        type: dict
        required: false
        description:
          - Địa chỉ lắng nghe và cấu hình TLS của dịch vụ.
        options:
          address:
            type: str
            required: false
            default: "0.0.0.0"
          tls:
            type: bool
            required: false
            default: false
~~~

How to read the structure:

- `main` is the entry point name; `short_description` and `description` describe the entry point's purpose.
- `options` contains the parameters the role expects to consume. Each parameter has its own set of attributes.
- `required: true` requires the variable to have a value in scope when the role is validated.
- `type: list` + `elements: str` describes a list of strings; `choices` restricts the allowed values for the log level.
- `web_config_bind` is a dictionary. The nested `options` key describes and further validates `address` and `tls`.

Declaring `default` in the contract expresses the expected value and assists with documentation/inspection, but **you should not rely on it to initialize variables used in tasks**. Declare actual runtime defaults in `defaults/main.yml` so role behavior stays explicit and consistent.

### 4.2. Declare Runtime Defaults

Create `roles/web_config/defaults/main.yml`:

~~~yaml
web_config_packages:
  - nginx
web_config_enabled: true
web_config_log_level: info
web_config_bind:
  address: "0.0.0.0"
  tls: false
~~~

We **intentionally omit** `web_config_port` from defaults because we want callers to explicitly decide the port. If this variable were placed in `defaults/main.yml`, the default value would make it defined, and `required: true` would no longer catch a caller forgetting to pass the port.

When updating default values, update the corresponding `default` metadata in the contract as well so documentation and behavior do not drift apart.

### 4.3. Use Inputs in Tasks

Create `roles/web_config/tasks/main.yml`:

~~~yaml
- name: Kiểm tra cổng TCP thuộc khoảng hợp lệ
  ansible.builtin.assert:
    that:
      - (web_config_port | int) >= 1
      - (web_config_port | int) <= 65535
    fail_msg: "web_config_port phải từ 1 đến 65535"

- name: Hiển thị cấu hình web đã được kiểm tra
  ansible.builtin.debug:
    msg:
      port: "{{ web_config_port | int }}"
      packages: "{{ web_config_packages }}"
      enabled: "{{ web_config_enabled }}"
      log_level: "{{ web_config_log_level }}"
      bind: "{{ web_config_bind }}"
~~~

Here, `argument_specs` catches missing parameters, type mismatches, or `log_level` values outside `choices`. Then `assert` checks the semantics of a type-valid number: the integer `70000` is still an integer, but it is not a valid TCP port.

Using `| int` in tasks also reminds us that type checking **may perform type conversion during validation**; do not assume the original variable has been permanently coerced into the target Python type everywhere it is referenced.

### 4.4. Call the Role from a Playbook

Create `playbook.yml` at the same level as the `roles/` directory:

~~~yaml
- name: Kiểm thử đầu vào role web_config
  hosts: localhost
  connection: local
  gather_facts: false
  roles:
    - role: web_config
      vars:
        web_config_port: 8080
        web_config_log_level: warning
        web_config_bind:
          address: "127.0.0.1"
          tls: false
~~~

Run a test:

~~~bash
ansible-playbook -i localhost, playbook.yml --check
~~~

Expected result: the role's argument validation step passes, the `assert` step passes, and the `debug` task displays port `8080`, log level `warning`, and address `127.0.0.1`. This is a local validation example and does not yet deploy an actual web service.

## 5. Failure Scenarios and Identifying Root Causes

Change one value in `playbook.yml` and re-run. Exact error messages may vary across `ansible-core` versions.

| Input Data | Expected Outcome | Detection Layer |
| --- | --- | --- |
| Omit `web_config_port` and have it nowhere else | Reports missing required parameter | `argument_specs` (`required`) |
| `web_config_port: "khong_phai_so"` | Reports value cannot be converted to an integer | `argument_specs` (`type`) |
| `web_config_port: 70000` | Passes type check, fails at port range check | `ansible.builtin.assert` |
| `web_config_log_level: debug` | Not in `info`, `warning`, `error` | `argument_specs` (`choices`) |
| `web_config_packages: {name: nginx}` | Dictionary is incompatible with list parameter | `argument_specs` (`type: list`) |
| `web_config_packages: [nginx, 123]` | Inspect type-coercion behavior; do not treat this as a strict string-only test | Type checker and value conversion behavior |
| `web_config_bind: "127.0.0.1"` | Not a dictionary | `argument_specs` (`type: dict`) |

Example testing a missing variable:

~~~yaml
roles:
  - role: web_config
    vars:
      web_config_log_level: info
      # web_config_port omitted
~~~

Ansible will stop at the role's validation step if `web_config_port` cannot be found from any valid variable source. Consequently, the role's configuration tasks never run.

**Do not infer from `required` that a variable must be passed directly by the caller.** If inventory, play vars, or role defaults already define it, the presence check can still pass. To force every environment to choose a specific port, leave that variable without a default and manage its variable sources explicitly.

## 6. Validating Entry Points Other Than `main`

A role may expose separate workflows, such as `tasks/main.yml` to configure a service and `tasks/healthcheck.yml` solely to test connectivity. Each entry point can have a different set of parameters:

~~~yaml
# Illustrative excerpt: roles/web_config/meta/argument_specs.yml
argument_specs:
  main:
    short_description: Cấu hình web
    options:
      web_config_port:
        type: int
        required: true

  healthcheck:
    short_description: Kiểm tra địa chỉ dịch vụ web
    options:
      web_config_healthcheck_url:
        type: str
        required: true
~~~

Calling the `healthcheck` entry point:

~~~yaml
- name: Kiểm tra sức khỏe dịch vụ web
  ansible.builtin.include_role:
    name: web_config
    tasks_from: healthcheck
  vars:
    web_config_healthcheck_url: "http://127.0.0.1:8080/health"
~~~

In this example, `roles/web_config/tasks/healthcheck.yml` must exist with the corresponding tasks. The metadata snippet above is **an independent extension option**, not content meant to overwrite the full sample in section 4; in real usage, keep the required `options` of `main` and add the `healthcheck` entry point.

Both `ansible.builtin.include_role` (dynamic load) and `ansible.builtin.import_role` (static load) provide the `rolespec_validate` option to control contract validation. It defaults to enabled; only disable it intentionally in special, evaluated situations. To keep roles reliable, maintain validation in normal pipelines.

## 7. Distinguishing `argument_specs`, Defaults, and Other Validation Layers

| Mechanism | Primary Purpose | Example | Limitations |
| --- | --- | --- | --- |
| `meta/argument_specs.yml` | Define and validate role input contract | Port is `int`, log level in `choices` | Does not replace business rules or live host state checks |
| `defaults/main.yml` | Provide low-precedence default values | Log level `info`, service enabled | Does not detect invalid inputs without additional checks |
| `ansible.builtin.assert` | Validate logical conditions at task runtime | `1 <= port <= 65535` | Conditions are authored and maintained manually |
| `ansible-playbook --syntax-check` | Check syntax and statically parseable structure | Bad YAML indentation, task/module names… | Does not replace an actual input validation run |
| `ansible-playbook --check` | Simulate many changes to test a playbook | Preview expected changes in a test environment | Not all modules/tasks fully support check mode |
| `ansible-lint` | Enforce quality rules and best practices | Naming, syntax, consistency | Does not guarantee valid runtime data or business conditions |

A safe workflow performs static checks early, validates inputs at the start of the role, checks domain-specific constraints with `assert`, and runs `--check --diff` against a test inventory before real execution. These layers complement each other.

## 8. Considerations When Using Roles in Multi-Host Environments

### 8.1. Prefix Variable Names Distinctly

Ansible uses a variable namespace influenced by plays, inventory, and variable precedence. Generic names like `port`, `user`, or `enabled` can collide with variables from other roles. Use `web_config_port`, `web_config_enabled`, and document them in `argument_specs`.

### 8.2. Data Types Cannot Replace Semantic Checks

`type: int` catches inputs that cannot be converted to an integer, but it does not guarantee a port is within valid bounds. Likewise, `type: str` does not verify that a URL is reachable, a file exists, or a certificate is still valid. Use `assert`, lookup/query modules, or dedicated verification tasks for those requirements.

### 8.3. Pay Attention to Value Types from Inventory and Templates

A value that looks like a number or boolean can pass through YAML, Jinja2, environment variables, or `--extra-vars` with an unexpected type. Some argument validators perform type coercion during validation. Test the actual data path; wherever a task strictly requires a number, list, or boolean, handle and verify types appropriately.

### 8.4. Do Not Put Secrets in Examples or Error Messages

If a role accepts passwords, tokens, or private keys, store inputs via Ansible Vault or an appropriate secret management system; avoid printing them in `debug`, logs, and `assert` messages. For tasks handling secrets, consider `no_log: true` and review the relevant data paths. `argument_specs` is not a substitute for secret management.

### 8.5. Keep the Contract Compatible When Upgrading Roles

Adding a `required: true` variable can break existing playbooks. When modifying a contract, audit callers, communicate the new behavior, update defaults if appropriate, and test critical environments. Avoid abruptly renaming public variables; if a rename is necessary, provide a transition period with clear documentation.

### 8.6. Place Checks Before Infrastructure Changes

Additional `assert` tasks should appear early, right after automatic validation and before `package`, `template`, `service`, or firewall tasks. When a playbook affects many hosts, failing fast reduces the risk of leaving only a subset of hosts configured.

## 9. Testing Roles and Troubleshooting

To confirm the contract works, use a test inventory and playbook in a staging/test environment:

1. **Valid case:** supply `web_config_port: 8080` and valid values; confirm the role's tasks execute.
2. **Missing case:** remove `web_config_port` from all applicable variable sources; confirm the role reports it missing right at the validation step.
3. **Wrong-type case:** pass `web_config_port: "abc"`; confirm the error appears before the role's first task.
4. **Invalid-semantics case:** pass `web_config_port: 70000`; confirm type validation passes while `assert` rejects it.
5. **Secondary entry point case:** call `tasks_from: healthcheck` with and without `web_config_healthcheck_url` to test its corresponding contract.

Useful commands:

~~~bash
# Check installed version
ansible --version

# Check playbook syntax
ansible-playbook -i localhost, playbook.yml --syntax-check

# Dry-run (tasks depending on check mode may have limitations)
ansible-playbook -i localhost, playbook.yml --check

# Inspect role description/inputs if the role is in Ansible's search path
ansible-doc -t role web_config
~~~

If results do not match expectations, inspect in order:

- **Validation step does not appear:** is the file at `meta/argument_specs.yml`, do the `argument_specs` key and entry point match the invoked task file, and does your `ansible-core` version support it?
- **`required: true` does not report missing:** the variable may already be defined via defaults, inventory, play vars, or `--extra-vars`; review all effective variable sources.
- **Validation passes but tasks fail on data:** check possible type coercion during validation, inspect variables before use, and add appropriate `assert` checks.
- **Validation fails after editing metadata:** verify indentation under `options` and actual YAML types (`list`, `dict`, `bool`); test with a minimal input to isolate the issue.
- **Expected only a secondary entry point, yet `main` validation ran:** review how the role is included/imported, `tasks_from`, and any dependent or extra roles invoked in the execution flow.

## 10. Practical Scenario

A DevOps team maintains a shared `company_nginx` role for development, staging, and production environments. The team requires `company_nginx_listen_port` to be an integer, `company_nginx_sites` to be a list of dictionaries with `server_name` and `root` keys, and `company_nginx_service_enabled` to be a boolean.

Before introducing a contract, a production inventory accidentally passed `company_nginx_sites` as a string, and the role only failed at the template rendering task on a subset of hosts. After defining `argument_specs`, data-shape errors were caught as soon as the role started. The team added `assert` checks to reject out-of-range ports, verified access permissions for config paths in dedicated tasks, and used `--check --diff` in their pipeline. As a result, deployments gained clear checkpoints, clearer error messages, and easier role reuse across environments.

When applying this approach, do not write metadata merely as boilerplate: treat `argument_specs` as the **role's public API**. Every public variable needs a clear name, accurate description, appropriate type, sensible requiredness, and tests when changed.

## 11. Self-Practice Exercises

1. Extend the `web_config` role with a `web_config_allowed_hosts` variable as a list of strings, defaulting to empty. Declare it properly in both `argument_specs.yml` and `defaults/main.yml`.
2. Add an integer variable `web_config_timeout` and write an `assert` checking that the value is greater than 0. Test with `5`, `0`, and `"abc"` in turn to identify which layer catches each error.
3. Create `tasks/healthcheck.yml` and a separate `healthcheck` entry point; use `include_role` with `tasks_from` to test the contract.
4. Create a colliding variable name in `group_vars` or inventory and observe the effect of variable precedence/scope on `required: true`; then switch to a role-prefixed variable name.
5. Write a test playbook and run it through `--syntax-check` and `--check`; record what each step checks and what still requires `assert`.

**Takeaway:** `argument_specs` lets a role clearly state "what inputs I accept" and fail fast when inputs violate the contract. `defaults` supplies runtime default values; `assert` enforces business conditions; testing workflows keep roles safe and consistent across multiple machines.

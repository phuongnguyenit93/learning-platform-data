# Verifying the Effective Values Matrix Before Execution

In infrastructure configuration management with Ansible, the same playbook or role can deploy to **dev**, **staging**, and **production**, yet the actual variable values used by a task do not necessarily match the file an operator just edited. A variable may be declared in the inventory, inherited from a host group, overridden in `host_vars`, or set again at the play, role, or extra vars level. Without pre-run verification, a production application could accidentally receive a dev database address, an unintended service port, or overly verbose debug logging.

An **effective values matrix** is a table comparing the final values of critical variables on **each host across each environment** against an approved baseline. This lesson belongs to the **Environment Management** chapter of the Ansible module, connecting this skill with inventories, playbooks, Jinja2 variables, roles, collections, Vault, and pre-change checks prior to multi-host operations.

Lesson objectives: learn how to determine effective values and override sources, organize per-environment baselines, use **ansible-inventory** to inspect merged variables, use **ansible.builtin.assert** to block misconfigurations right before deployment, and avoid leaking secrets during verification.

## 1. Effective Values Differ from Values Declared in a Single File

The **effective value** of a variable is the value Ansible actually sees when a task evaluates that variable on a host, after accounting for all variable sources and precedence order.

For example, if the same variable appears in three sources:

~~~yaml
# roles/web_app/defaults/main.yml
app_port: 8080
~~~

~~~yaml
# inventories/prod/group_vars/all.yml
app_port: 8443
~~~

~~~yaml
# inventories/prod/host_vars/app-prod-02.yml
app_port: 9443
~~~

In a normal scenario, production hosts without an override use 8443, while host app-prod-02 uses 9443. However, if the playbook declares another play-level variable or the pipeline passes extra vars, the task can still see a different value. Therefore, reading a single file in isolation is not enough to confirm the final state.

Before running, answer three questions: **which hosts** are impacted, **which variables** the task actually uses, and **whether those values** match the environment policy.

### Selecting Variables for the Matrix

| Variable | Purpose | Condition to Verify |
| --- | --- | --- |
| **app_environment** | Dev/staging/prod identifier | Must match the target deployment environment |
| **app_port** | Application port | Integer 1–65535 matching the baseline |
| **app_db_endpoint** | Database address | Prod does not point to dev resources |
| **app_tls_enabled** | Enable TLS | Correct boolean type and policy |
| **app_log_level** | Log level | Belongs to the accepted list |
| **app_deploy_batch** | Hosts per batch | Positive integer appropriate for risk level |
| **vault_app_db_password** | Sensitive credential | Check existence/usability only, never display plaintext |

For secrets, never build a comparison table containing real passwords or tokens. You can verify presence and usability with log-masked tasks or service post-condition checks.

## 2. Expected Matrix for Two Environments

Suppose the infrastructure has two dev hosts and two prod hosts. The team approves the following baseline:

| Environment | Host | Port | Log level | TLS | Batch |
| --- | --- | ---: | --- | --- | ---: |
| dev | app-dev-01 | 8081 | debug | false | 2 |
| dev | app-dev-02 | 8082 | debug | false | 2 |
| prod | app-prod-01 | 8443 | warn | true | 1 |
| prod | app-prod-02 | 8443 | info | true | 1 |

These are **hypothetical values for learning purposes**, not a mandatory policy for every system. Two hosts in the same environment may intentionally differ, such as app-dev-02 testing port 8082. Differences should be explicitly documented rather than ignored just because both hosts belong to the dev group.

A real operational verification table should also record **data type, override source, approver, PASS/FAIL status, inventory/role version, and check timestamp**. The baseline must be independently reviewed; if expected values are generated from the very configuration being checked, a configuration bug could make both columns wrong in the exact same way.

## 3. Creating Environment-Separated Inventories

Use the illustrative project:

~~~text
ansible-project/
├── inventories/
│   ├── dev/
│   │   ├── hosts.yml
│   │   ├── group_vars/
│   │   │   ├── all.yml
│   │   │   └── app.yml
│   │   └── host_vars/
│   │       └── app-dev-02.yml
│   └── prod/
│       ├── hosts.yml
│       ├── group_vars/
│       │   ├── all.yml
│       │   └── app.yml
│       └── host_vars/
│           └── app-prod-02.yml
└── verify-effective-vars.yml
~~~

### 3.1. Dev Configuration

~~~yaml
# inventories/dev/hosts.yml
---
all:
  children:
    app:
      hosts:
        app-dev-01:
          ansible_host: 192.0.2.11
        app-dev-02:
          ansible_host: 192.0.2.12
~~~

~~~yaml
# inventories/dev/group_vars/all.yml
---
app_environment: dev
app_port: 8080
app_log_level: debug
app_tls_enabled: false
app_db_endpoint: "dev-db.example.invalid"
~~~

~~~yaml
# inventories/dev/group_vars/app.yml
---
app_port: 8081
app_deploy_batch: 2
~~~

~~~yaml
# inventories/dev/host_vars/app-dev-02.yml
---
app_port: 8082
~~~

**Expected result:** app-dev-01 gets port 8081 from group_vars/app.yml, whereas app-dev-02 gets port 8082 due to the host_vars override. Both inherit environment, log level, TLS, and endpoint from group_vars/all.yml.

### 3.2. Prod Configuration

~~~yaml
# inventories/prod/hosts.yml
---
all:
  children:
    app:
      hosts:
        app-prod-01:
          ansible_host: 192.0.2.21
        app-prod-02:
          ansible_host: 192.0.2.22
~~~

~~~yaml
# inventories/prod/group_vars/all.yml
---
app_environment: prod
app_port: 8443
app_log_level: warn
app_tls_enabled: true
app_db_endpoint: "prod-db.example.invalid"
~~~

~~~yaml
# inventories/prod/group_vars/app.yml
---
app_deploy_batch: 1
~~~

~~~yaml
# inventories/prod/host_vars/app-prod-02.yml
---
app_log_level: info
~~~

Both prod hosts use port 8443, enable TLS, and point to the prod database, while app-prod-02 overrides log level to info. The 192.0.2.0/24 block and example.invalid domain are documentation data and do not represent real hosts or databases.

Placing group_vars/host_vars directories next to the inventory enables Ansible to load group/host variables using standard plugin and default vars plugin behavior. For custom Ansible configurations, verify the exact variable sources being loaded.

## 4. Understand Precedence Before Trusting Results

For the sources used in this example, you can keep a simple precedence diagram in mind:

~~~text
Role defaults (easily overridden)
       ↓
Inventory: group_vars/all
       ↓
Inventory: group_vars/app
       ↓
Inventory: host_vars/host
       ↓
Play vars, vars_files, and higher-precedence sources
       ↓
Task vars / dynamically loaded context-dependent variables
       ↓
Extra vars (-e: very high)
~~~

This diagram illustrates only **part** of Ansible's rules; it is not the complete precedence list. Role vars, block vars, include_vars, set_fact, registered vars, and plugins can alter the actual outcome.

Key points to watch:

- **Role defaults** are typically low precedence; place overridable inputs here.
- **Host vars** can override corresponding group vars, as in the app-dev-02 example.
- **Hosts in multiple groups:** when multiple sibling groups set a variable, account for merge rules, parent/child relationships, and where appropriate **ansible_group_priority** defined in the inventory.
- **Play vars and vars_files** normally override inventory values; inspecting the inventory alone will not reveal them.
- **Extra vars** have very high precedence and easily cause expectation mismatches if pipelines inject parameters at deploy time.
- **Connection variables** such as ansible_user, ansible_connection, and ansible_become are subject to specific variable/configuration rules; do not assume CLI flags always beat every inventory variable.

For variables affecting production, maintain a table specifying where overrides **are permitted** and who approves them. Avoid letting the same variable appear unintentionally across multiple sources with confusing precedence.

## 5. Inspecting the Merged Inventory Snapshot

From the ansible-project directory, run:

~~~bash
# Verify group names and structure
ansible-inventory -i inventories/dev/hosts.yml --graph
ansible-inventory -i inventories/prod/hosts.yml --graph

# Inspect inventory variable output for each host
ansible-inventory -i inventories/dev/hosts.yml --host app-dev-01 --yaml
ansible-inventory -i inventories/dev/hosts.yml --host app-dev-02 --yaml
ansible-inventory -i inventories/prod/hosts.yml --host app-prod-02 --yaml
~~~

With the sample data, the key fields on app-dev-02 are equivalent to:

~~~yaml
ansible_host: 192.0.2.12
app_environment: dev
app_port: 8082
app_log_level: debug
app_tls_enabled: false
app_db_endpoint: dev-db.example.invalid
app_deploy_batch: 2
~~~

The output above is **expected output**, not output from running against live machines.

**ansible-inventory --host** is suitable for verifying how inventory and group_vars/host_vars are loaded, but it has an important limitation: it does not execute playbooks, so it generally **does not reflect play vars, role vars, include_vars, or set_fact values that only appear during playbook execution**. Nor does it automatically verify whether values match the business baseline.

If the inventory contains secrets, **--host** and **--list** output may expose sensitive data. Inspect them only in trusted environments; never copy full dumps into tickets, artifacts, or public CI logs.

## 6. Verifying with an Assert Playbook and an Independent Baseline

To validate, create **verify-effective-vars.yml**. The playbook contains an independently reviewed **expected_by_host** table and uses **ansible.builtin.assert** to compare effective values on each host.

This example runs only **assert** and **debug**, disables fact gathering, and does not deploy files or manage services. Thus, it can be tested with illustrative IP addresses without SSHing into those hosts.

~~~yaml
# verify-effective-vars.yml
---
- name: Verify effective values of the app group
  hosts: app
  gather_facts: false

  vars:
    expected_by_host:
      app-dev-01:
        app_environment: dev
        app_port: 8081
        app_log_level: debug
        app_tls_enabled: false
        app_db_endpoint: "dev-db.example.invalid"
        app_deploy_batch: 2

      app-dev-02:
        app_environment: dev
        app_port: 8082
        app_log_level: debug
        app_tls_enabled: false
        app_db_endpoint: "dev-db.example.invalid"
        app_deploy_batch: 2

      app-prod-01:
        app_environment: prod
        app_port: 8443
        app_log_level: warn
        app_tls_enabled: true
        app_db_endpoint: "prod-db.example.invalid"
        app_deploy_batch: 1

      app-prod-02:
        app_environment: prod
        app_port: 8443
        app_log_level: info
        app_tls_enabled: true
        app_db_endpoint: "prod-db.example.invalid"
        app_deploy_batch: 1

  tasks:
    - name: Host is present in approved baseline
      ansible.builtin.assert:
        that:
          - inventory_hostname in expected_by_host
        fail_msg: >-
          Host {{ inventory_hostname }} is not in the expected matrix.

    - name: Validate types and value ranges
      ansible.builtin.assert:
        that:
          - app_environment in ['dev', 'prod']
          - app_port is integer
          - app_port >= 1
          - app_port <= 65535
          - app_tls_enabled is boolean
          - app_log_level in ['debug', 'info', 'warn', 'error']
          - app_deploy_batch is integer
          - app_deploy_batch >= 1
          - app_db_endpoint is string
          - app_db_endpoint | length > 0
        fail_msg: >-
          A variable on {{ inventory_hostname }} has an invalid type or out-of-range value.

    - name: Compare effective values against per-host baseline
      ansible.builtin.assert:
        that:
          - app_environment == expected_by_host[inventory_hostname].app_environment
          - app_port == expected_by_host[inventory_hostname].app_port
          - app_log_level == expected_by_host[inventory_hostname].app_log_level
          - app_tls_enabled == expected_by_host[inventory_hostname].app_tls_enabled
          - app_db_endpoint == expected_by_host[inventory_hostname].app_db_endpoint
          - app_deploy_batch == expected_by_host[inventory_hostname].app_deploy_batch
        fail_msg: >-
          Values on {{ inventory_hostname }} do not match the approved matrix.

    - name: Display summary of public values
      ansible.builtin.debug:
        msg:
          host: "{{ inventory_hostname }}"
          environment: "{{ app_environment }}"
          port: "{{ app_port }}"
          log_level: "{{ app_log_level }}"
          tls_enabled: "{{ app_tls_enabled }}"
          db_endpoint: "{{ app_db_endpoint }}"
          deploy_batch: "{{ app_deploy_batch }}"
~~~

Checks are split into **scope**, **type/range**, and **baseline comparison** steps so failure messages are easy to interpret. The debug output prints only non-sensitive example data; in production use, audit which fields are safe to log.

### Executing on Dev and Prod

~~~bash
# Check syntax and target hosts for dev
ansible-playbook -i inventories/dev/hosts.yml verify-effective-vars.yml --syntax-check
ansible-playbook -i inventories/dev/hosts.yml verify-effective-vars.yml --list-hosts

# Run dev preflight
ansible-playbook -i inventories/dev/hosts.yml verify-effective-vars.yml

# Run prod preflight (different inventory)
ansible-playbook -i inventories/prod/hosts.yml verify-effective-vars.yml
~~~

If the files are created exactly as in the examples, every host will pass all assertions. If an unapproved host appears, a value has the wrong type or is out of bounds, or a value differs from expectations, the playbook returns a failure status so the pipeline can halt deployment.

**Why not rely solely on a standalone preflight?** The illustrative file checks the inventory and variables within that play alone. If the real deployment playbook later loads vars_files, role vars, include_vars, or set_fact, they can alter variables after the standalone preflight finishes. On real systems, place the same assertions **right before state-changing tasks**, or ensure the preflight loads the exact same variable sources and role/collection versions that deployment will use.

## 7. Deliberately Introducing Mismatches to Test Preflight Detection

### 7.1. Overriding via Extra Vars

~~~bash
ansible-playbook -i inventories/dev/hosts.yml \
  verify-effective-vars.yml \
  --limit app-dev-01 \
  --extra-vars '{"app_port": 9999}'
~~~

The command injects integer 9999 using JSON syntax, so the type check may still PASS while the comparison against expected 8081 must **FAIL**. Passing **-e app_port=9999** in key=value format typically creates a string value; the integer type check may fail as well. This is why checking both **type** and **value** matters.

All tasks in the example are assert/debug only, so testing mismatches does not modify host configurations.

### 7.2. Overriding via host_vars

Edit the sample value in **inventories/prod/host_vars/app-prod-02.yml** to:

~~~yaml
---
app_log_level: debug
~~~

When running the prod preflight, app-prod-02 will have a log level differing from the info baseline, causing the comparison assertion to fail. If changing the log level was intentional, the owner must review and update the baseline; if accidental, revert the inventory. Never auto-update the baseline from actual values just to turn FAIL into PASS.

### 7.3. Overriding Inside a Play or Role

Suppose a deployment playbook has:

~~~yaml
- name: Deploy application
  hosts: app
  vars:
    app_port: 9000
  roles:
    - web_app
~~~

Even when **ansible-inventory --host app-prod-01** shows 8443, tasks in the play may see 9000. When a role also computes derived variables via Jinja2 or set_fact, the actual value used can shift further.

The solution is to place validation close to **where the variable is consumed** (before template, service, or deployment tasks), using the same variable set and context. If the role exposes a dedicated final variable, such as **app_effective_port**, validate that normalized value alongside the input variable.

### 7.4. Jinja2 Rendered Output Must Also Be Valid

Suppose a template contains:

~~~jinja2
listen_port={{ app_port | int }}
tls_enabled={{ app_tls_enabled | ternary('yes', 'no') }}
~~~

A string **"8443"** can still be converted to 8443 by the **int** filter during rendering. However, if policy requires the input to be an integer, that is still a type violation. Validate variables **before rendering**, and also validate template output if the application enforces additional syntax or logic constraints.

## 8. Validating Environment Secrets Without Exposing Them

Some of the most critical effective values are data protected by **Ansible Vault** or a secret manager. Never use **debug** to print passwords, never store secret values in the matrix, and never dump full hostvars into pipeline logs.

For password variables, you can verify presence and type without printing values:

~~~yaml
- name: Verify secret is provided
  ansible.builtin.assert:
    that:
      - vault_app_db_password is defined
      - vault_app_db_password is string
      - vault_app_db_password | length > 0
    quiet: true
    fail_msg: Missing credential for the active environment.
  no_log: true
~~~

This task snippet is meant to be placed in a play **that has already loaded the secret variables**. If the password is encrypted with Vault, supply the matching key source when running the playbook, such as **--vault-id prod@prompt**. Vault ID labels help organize key sources, but do not replace real access control.

Checking **that a variable exists** does not prove the credential is still valid against the database or API; when needed, add a dedicated connectivity check task while keeping **no_log** enabled and ensuring error messages contain no secrets. Also protect rendered configuration files on managed nodes, CI access rights, logs, and backups.

## 9. Integrating the Matrix into Infrastructure Change Workflows

A suitable workflow for production environments can follow this flow:

~~~mermaid
flowchart TD
    A[Select environment and inventory] --> B[Inspect target hosts]
    B --> C[Inspect inventory variables]
    C --> D[Compare against matrix with assert]
    D --> E{All hosts PASS?}
    E -- No --> F[Stop and fix or re-approve baseline]
    E -- Yes --> G[Validate playbook and preview changes]
    G --> H{Changes appropriate?}
    H -- No --> F
    H -- Yes --> I[Deploy canary]
    I --> J[Post-deployment verification]
    J --> K[Expand rollout in batches]
~~~

Example commands for a separately constructed deployment playbook **site.yml**:

~~~bash
# 1. Verify correct inventory and host list
ansible-playbook -i inventories/prod/hosts.yml \
  verify-effective-vars.yml --list-hosts

# 2. Compare all prod hosts against the baseline
ansible-playbook -i inventories/prod/hosts.yml \
  verify-effective-vars.yml

# 3. Syntax-check the actual deployment playbook
ansible-playbook -i inventories/prod/hosts.yml \
  site.yml --syntax-check

# 4. Simulate changes on a canary, if modules support it
ansible-playbook -i inventories/prod/hosts.yml \
  site.yml --limit app-prod-01 --check --diff

# 5. Apply for real after reviewing the results
ansible-playbook -i inventories/prod/hosts.yml \
  site.yml --limit app-prod-01
~~~

Commands from step 3 onward require an actual **site.yml**, connection setup, become privileges, and real collections/roles; that file is not part of the minimal example project. When Vault is used, supply the key source and handle diff output safely. **--check** does not guarantee full simulation of every module or side effect, so appropriate test environments and batched rollouts remain necessary.

For preflight results to remain valid at deployment time, the pipeline must pin **inventory revision, extra vars, role/collection versions, Ansible config, and key sources** across steps. If someone edits variables or the pipeline injects new extra vars after verification, re-run verification.

## 10. Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Inventory shows the right port, deployment uses a different port | Play vars, role vars, or extra vars override it | Assert inside the exact task context where the variable is used |
| Two hosts in the same group have different values | Host vars or other group vars interfere | Inspect each host and document intentional overrides |
| Port is a string instead of an integer | INI format or `-e key=value` drops expected type | Use typed YAML/JSON and schema assertions |
| Prod host points to dev database | Wrong inventory/variables loaded or wrong source | Compare both environment and endpoint values |
| Preflight PASSes yet later tasks use different variables | `set_fact`/`include_vars` runs afterward | Assert right before the actual state-changing action |
| All hosts PASS despite policy violation | Baseline auto-generated from actual values | Use an independently reviewed baseline |
| Secret variable leaks in logs | `debug`, hostvars dump, or sensitive diff used | Mask output, use `no_log`, and restrict artifact permissions |
| Host missing from preflight | Wrong inventory, hosts pattern, or `--limit` | Check `--list-hosts` and the expected host list |
| Check mode PASSes but live deploy fails | Module does not simulate all side effects | Test in staging and run canary deployments |
| Value from a secondary group unexpectedly applies | Overlapping sibling groups, unexpected `group_priority` | Design a clear hierarchy and inspect inventory results |

## 11. Self-Check Exercises

**Exercise 1 – Read the matrix.** Using the inventory in Section 3, determine app_port, app_log_level, app_tls_enabled, and app_deploy_batch for every host. Identify the variable source governing each differing value.

**Exercise 2 – Test a host override.** Change app_port in host_vars/app-dev-02.yml to 9090. Predict the ansible-inventory output and which assertion will FAIL. If this change were approved, how should the baseline be updated?

**Exercise 3 – Extra vars.** Run the dev preflight with extra vars app_port=9999 in JSON format and in key=value format. Compare how the type assertion and baseline comparison assertion react.

**Exercise 4 – Add staging.** Create a separate staging inventory with two hosts and sensible pre-production values. Add the hosts to expected_by_host and add staging to the allowed environment set. Explain why you should not copy all prod configuration without review.

**Exercise 5 – Roles and Jinja2.** A role defaults app_port=8080, while the template task receives a variable overridden in play vars. Explain why ansible-inventory is insufficient for checking this and propose where to place assertions inside the role.

**Exercise 6 – Secrets.** A colleague proposes printing all hostvars to compare passwords between dev and prod. Design a way to confirm credentials are present, come from the right key source, and work without writing plaintext into the matrix.

## 12. Key Takeaways

An effective values matrix should combine **environment, inventory, host, variable name, type, final value, independent baseline, and PASS/FAIL evidence**. Use **ansible-inventory** to inspect merged inventory results; use **ansible.builtin.assert** inside the right playbook or role context to verify the values tasks will actually consume.

Especially, never overlook **host_vars, play vars, extra vars, dynamically loaded variables, and Jinja2**, as they can create differences between what is visible in a file and what happens at deployment. Keep secrets out of logs, verify host scope, apply check mode where appropriate, and deploy via canaries. This keeps dev, staging, and production infrastructure managed consistently and reduces multi-host misconfiguration risk.

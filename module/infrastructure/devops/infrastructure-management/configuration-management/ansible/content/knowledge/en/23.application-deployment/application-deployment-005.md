# Generating Environment-Specific Application Configs Without Embedding Secrets in Code

## 1. The Multi-Environment Deployment Problem

In infrastructure configuration management with Ansible, an application is typically deployed across **development**, **staging**, and **production**. All three may share the same application code and configuration schema, yet database addresses, listening ports, log levels, connection counts, and credentials differ.

Suppose `example-app` reads its configuration from `/etc/example-app/config.yml`. A configuration might look like:

```yaml
environment: production
server:
  bind: 127.0.0.1
  port: 8080
logging:
  level: warning
database:
  host: db.prod.internal
  port: 5432
  name: orders
  username: orders_app
  password: "<secret value supplied by the system>"
```

This is an **illustrative structure**; `example-app` is a hypothetical application and does not exist on the host. In real projects, paths, schemas, and config validation commands must follow the application's documentation. The `password` line represents the kind of data that must be protected, **not a value to commit into a source repository**.

Copying entire YAML files per environment or hardcoding passwords directly in playbooks leads to several problems:

- Configurations easily drift: staging updates a new parameter while production is left behind.
- Passwords and tokens risk appearing in Git history, code reviews, CI/CD logs, or `--diff` output.
- Rotating secrets requires editing configuration files that contain secrets, widening access exposure.
- Picking the wrong inventory in a command can render the wrong environment's config onto live servers.

The solution is to **use a single Jinja2 template for the configuration structure**, store non-sensitive values in environment-scoped `group_vars`/`host_vars`, pull secrets via **Ansible Vault or a secret manager**, and render them with `ansible.builtin.template` on target machines with appropriate file permissions.

After this lesson, you will know how to structure a project, write Jinja2 templates, separate regular variables from secret variables, verify the target environment, protect rendered configs, and roll out changes in batches.

## 2. Configuration Flow Architecture

```mermaid
flowchart TD
    A[Shared playbook and Jinja2 template] --> E[Ansible controller]
    B[Environment inventories: development, staging, production] --> E
    C[Non-secret group_vars and host_vars] --> E
    D[Vault or secret manager] --> E
    E --> F[Render per-host configuration]
    F --> G[Write file with restricted permissions]
    G --> H[Validate and notify handler on change]
    H --> I[Verify application health]
```

There are **two distinct outputs** to keep clear:

1. **Code in Git**: playbooks, roles, templates, and non-sensitive variables. Templates may reference *variable names* such as `app_db_password`, never password values.
2. **Rendered config on target hosts**: may hold real passwords so the application can connect to its database. This remains sensitive data and must be protected via file permissions, logging policies, system user isolation, backups, and secret rotation/deletion procedures.

Ansible Vault protects data **at rest in encrypted form**, not by keeping the rendered configuration file encrypted to the application. If the application supports fetching secrets directly from a secure source or a separate mounted secret file, consider that design to reduce the number of secret copies.

## 3. Project Directory Structure

A small project layout sufficient to observe the entire flow:

```text
ansible-app/
├── ansible.cfg
├── deploy.yml
├── templates/
│   └── config.yml.j2
└── inventories/
    ├── development/
    │   ├── hosts.yml
    │   └── group_vars/
    │       └── all/
    │           ├── main.yml
    │           └── vault.yml         # encrypted with Ansible Vault
    ├── staging/
    │   ├── hosts.yml
    │   └── group_vars/
    │       └── all/
    │           ├── main.yml
    │           └── vault.yml         # encrypted with Ansible Vault
    └── production/
        ├── hosts.yml
        └── group_vars/
            └── all/
                ├── main.yml
                └── vault.yml         # encrypted with Ansible Vault
```

In each environment, `hosts.yml` selects hosts, `main.yml` holds non-secret variables, and `vault.yml` is encrypted to store secrets. Using a `group_vars/all/` directory lets Ansible load multiple variable files for the `all` group in that inventory. `vault.yml` files must be created with Ansible Vault; they **are not plaintext YAML files committed directly to Git**.

In larger systems, `deploy.yml` and `templates/` can be moved into an `application_config` role and reused via `roles:`, `import_role`, or `include_role`. The rule of separating **shared code — environment data — secrets** remains unchanged.

## 4. Building Separate Inventories per Environment

The examples use the same `app` group name with distinct hostnames. This lets the playbook declare `hosts: app` without per-environment edits.

```yaml
# inventories/development/hosts.yml
---
all:
  children:
    app:
      hosts:
        dev-app-01:
          ansible_host: 192.0.2.11
```

```yaml
# inventories/staging/hosts.yml
---
all:
  children:
    app:
      hosts:
        stg-app-01:
          ansible_host: 198.51.100.11
```

```yaml
# inventories/production/hosts.yml
---
all:
  children:
    app:
      hosts:
        prod-app-01:
          ansible_host: 203.0.113.11
        prod-app-02:
          ansible_host: 203.0.113.12
```

The `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` ranges are reserved for documentation, not live hosts to SSH into. In practice, replace them with authorized host addresses and configure SSH, `become`, and host key verification properly.

Do not pass multiple inventories from different environments in the same run unless your workflow explicitly intends it: the `app` group would merge hosts from both development and production. In deployment commands, **`-i` must point to exactly one environment inventory**; `--limit` only narrows down the already-selected host set.

## 5. Declaring Non-Sensitive Variables per Environment

Example `main.yml` files for each environment:

```yaml
# inventories/development/group_vars/all/main.yml
---
app_environment: development
app_bind_host: 127.0.0.1
app_port: 8080
app_log_level: debug
app_db_host: db.dev.internal
app_db_port: 5432
app_db_name: orders_dev
app_db_user: orders_app
app_db_pool_size: 5
rollout_batch: "100%"
```

```yaml
# inventories/staging/group_vars/all/main.yml
---
app_environment: staging
app_bind_host: 127.0.0.1
app_port: 8080
app_log_level: info
app_db_host: db.stg.internal
app_db_port: 5432
app_db_name: orders_stg
app_db_user: orders_app
app_db_pool_size: 10
rollout_batch: 1
```

```yaml
# inventories/production/group_vars/all/main.yml
---
app_environment: production
app_bind_host: 127.0.0.1
app_port: 8080
app_log_level: warning
app_db_host: db.prod.internal
app_db_port: 5432
app_db_name: orders
app_db_user: orders_app
app_db_pool_size: 20
rollout_batch: 1
```

These values are illustrative: `*.internal` hostnames should not be assumed to exist in real DNS. Set addresses, database names, ports, and log levels to match your environment. `rollout_batch` is passed to the play's `serial` attribute so production processes one host per batch.

Keys like `app_db_host`, `app_db_name`, and `app_db_user` are typically not treated as secrets like passwords, though organizations may still classify them as sensitive; your project's data policy dictates which fields require encryption. **Never add `app_db_password` to plaintext `main.yml` files.**

For host-specific variables, Ansible also supports `inventories/<env>/host_vars/<host>.yml`, for instance when one host connects to a dedicated endpoint. Create exceptions only when necessary; if every host has custom configuration, consistency and testability suffer.

## 6. Creating Per-Environment Secrets with Ansible Vault

Ansible Vault can encrypt **an entire YAML variable file** or **a single value**. With the directory layout above, we encrypt the entire `vault.yml` using a separate secret store per environment.

```bash
# Run from the ansible-app/ root directory
ansible-vault create \
  --vault-id development@prompt \
  inventories/development/group_vars/all/vault.yml

ansible-vault create \
  --vault-id staging@prompt \
  inventories/staging/group_vars/all/vault.yml

ansible-vault create \
  --vault-id production@prompt \
  inventories/production/group_vars/all/vault.yml
```

In the editor opened by the Vault command, enter YAML containing the **variable key** `app_db_password` and the real password issued for that environment; save and close so Vault encrypts before writing to disk. Never share the same database password between development and production. Never record Vault passwords in shell history, command lines, logs, or plaintext files inside the repository.

Once created, the Vault file on disk is stored as ciphertext, for instance starting with `$ANSIBLE_VAULT;1.2;AES256;production` (followed by encrypted payload), rather than readable password YAML. This example string illustrates the header format, not valid Vault content to copy into a file manually.

**Distinguishing the two types of passwords:**

| Type | Role | Who Should Know It? |
|---|---|---|
| `app_db_password` | Used by the application to authenticate to the database | The application on target hosts and the secret-issuing system |
| Vault password/key | Used by the Ansible controller to decrypt `vault.yml` | Authorized deployers or jobs for the corresponding environment |

A vault ID label such as `production` helps manage multiple decryption key sources; **the label name alone does not create an access boundary**. Vault keys must be stored and permissioned separately. When using multiple vault IDs, understand Ansible's key-matching rules and consider configuring `vault_id_match` when strict label matching is needed.

To view or edit encrypted data, invoke Vault commands with an authorized key source:

```bash
ansible-vault view \
  --vault-id development@prompt \
  inventories/development/group_vars/all/vault.yml

ansible-vault edit \
  --vault-id development@prompt \
  inventories/development/group_vars/all/vault.yml
```

The `view` command displays decrypted data on screen. Run it only in authorized sessions and machines, and avoid screenshots, logging, or sharing output. When rotating a database password, synchronize updating the database grant with deploying the new configuration, then test connectivity.

> **When to use a secret manager?** In organizations using HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, or an equivalent platform, playbooks can fetch secrets via lookup plugins/credentials authorized on the controller. Lookup syntax depends on the collection and provider, so follow the plugin's official documentation. Never embed secret manager access tokens in playbooks. Runtime secret retrieval helps manage lifecycle, though values must still be protected during rendering, transfer, and storage on target hosts.

## 7. Writing a Single Jinja2 Template for All Environments

The file below belongs to **shared source code** and can be version-controlled in Git:

```jinja2
# templates/config.yml.j2
environment: {{ app_environment | to_json }}
server:
  bind: {{ app_bind_host | to_json }}
  port: {{ app_port | int }}
logging:
  level: {{ app_log_level | to_json }}
database:
  host: {{ app_db_host | to_json }}
  port: {{ app_db_port | int }}
  name: {{ app_db_name | to_json }}
  username: {{ app_db_user | to_json }}
  password: {{ app_db_password | to_json }}
  pool_size: {{ app_db_pool_size | int }}
```

The `to_json` filter outputs properly quoted and escaped JSON strings; **JSON strings are valid string syntax in YAML**. This prevents errors when values contain colons, quotes, newlines, or special characters. For integer variables, `| int` renders them as numbers; input validation is still required before rendering.

For development, the rendered YAML resembles:

```yaml
environment: "development"
server:
  bind: "127.0.0.1"
  port: 8080
logging:
  level: "debug"
database:
  host: "db.dev.internal"
  port: 5432
  name: "orders_dev"
  username: "orders_app"
  password: "<replaced with decrypted value at runtime>"
  pool_size: 5
```

This snippet illustrates the rendered shape: the real password is retrieved by the **Ansible controller** from Vault or a secret manager at execution time and written to the rendered file on the target host. Never commit rendered configuration files containing secrets.

**Why not create three templates `dev.j2`, `stg.j2`, and `prod.j2`?** When the configuration schema is identical, doing so duplicates logic and invites drift. One shared template paired with per-environment variables is easier to govern. Split templates only when products genuinely have different configuration schemas with clear technical justification.

## 8. Playbook to Render Config, Set Permissions, and Restart on Change

The following example uses `ansible.builtin.template`, `ansible.builtin.file`, and a handler. Target hosts **must be pre-provisioned**: the hypothetical `example-app` is installed, system group `example-app` exists, service `example-app` is registered, the config path read by the app exists, and the SSH account has `become` privileges.

```yaml
# deploy.yml — placed in the ansible-app/ root directory
---
- name: Deploy environment-specific application configuration
  hosts: app
  become: true
  gather_facts: false
  serial: "{{ rollout_batch | default(1) }}"

  pre_tasks:
    - name: Validate configuration inputs before rendering
      ansible.builtin.assert:
        that:
          - app_environment is defined
          - app_environment in ['development', 'staging', 'production']
          - app_environment == (inventory_dir | basename)
          - app_port is defined
          - app_port | int >= 1
          - app_port | int <= 65535
          - app_db_host is defined
          - app_db_name is defined
          - app_db_user is defined
          - app_db_password is defined
          - app_db_password | length > 0
          - app_db_pool_size is defined
          - app_db_pool_size | int > 0
        fail_msg: Invalid environment configuration or missing required inputs
      no_log: true

  tasks:
    - name: Create config directory accessible only to application group
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: example-app
        mode: '0750'

    - name: Render config from Jinja2 and authorized secrets
      ansible.builtin.template:
        src: templates/config.yml.j2
        dest: /etc/example-app/config.yml
        owner: root
        group: example-app
        mode: '0640'
        backup: false
      no_log: true
      notify: Restart example-app when configuration changes

  handlers:
    - name: Restart example-app when configuration changes
      ansible.builtin.service:
        name: example-app
        state: restarted
```

**How it works:**

1. `hosts: app` selects only the `app` group from the inventory passed via `-i`.
2. `serial` limits how many hosts are processed per batch; production illustrates `rollout_batch: 1`.
3. `assert` validates variables and checks that `app_environment` matches the directory name of the static inventory source (`development`, `staging`, or `production`). `inventory_dir` is a magic variable tied to a host's inventory source; this check suits **this lesson's static inventory layout**, does not replace access control, and must be adapted for dynamic inventory plugins.
4. The `file` task creates the directory with `0750`. The config file gets `mode: '0640'`, owner `root`, and group `example-app` so the app in that group can read it while regular users cannot. Before running, ensure the application process actually belongs to this group.
5. The `template` task notifies the handler only when file contents or attributes **actually change**. This idempotency avoids pointless application restarts on every run.
6. `no_log: true` on secret validation and template rendering prevents secrets from appearing in Ansible output, even when run with `--diff`. It does not replace file permissions, host hardening, callback/plugin controls, or secret protection in other tasks.

**Production note:** `service: restarted` can cause a brief connection drop. Use health checks, load balancers, maintenance windows, phased rollouts, and appropriate rollback plans. If the application supports safe configuration reloads, switch the handler to reload after verifying service behavior.

### 8.1. Validating Config Syntax Before Replacing the File

`ansible.builtin.template` supports a `validate` parameter to run a program **on the target host** against the rendered temporary file before moving it to `dest`. Optional example:

```yaml
- name: Render and validate config if supported by application
  ansible.builtin.template:
    src: templates/config.yml.j2
    dest: /etc/example-app/config.yml
    owner: root
    group: example-app
    mode: '0640'
    validate: /usr/local/bin/example-app --check-config %s
  no_log: true
```

**Do not run this example verbatim without an actual validation binary.** `/usr/local/bin/example-app --check-config` is hypothetical; a real application must provide a CLI accepting a config file path as an argument. `%s` is replaced by Ansible with the temporary file path to validate, and the command is not executed through a shell as a complex script. This adds an extra safeguard, though it cannot verify all runtime conditions such as database availability or permissions to read other resources.

For applications requiring old file backups for rollback, `backup: true` can be useful, **but backups may also contain decrypted secrets**. Design permissions and retention/deletion policies before enabling it. That is why the sample playbook sets `backup: false`.

## 9. Running the Playbook Safely per Environment

Example verification and execution commands for development, from the project root:

```bash
# Inspect host list — pass exactly one inventory
ansible-inventory -i inventories/development/hosts.yml --graph

# List hosts targeted by the playbook
ansible-playbook \
  -i inventories/development/hosts.yml \
  deploy.yml --list-hosts

# Syntax check; pass Vault ID when loading encrypted variables
ansible-playbook \
  -i inventories/development/hosts.yml \
  deploy.yml --vault-id development@prompt --syntax-check

# Dry-run changes: render task uses no_log, so secret diffs will not print
ansible-playbook \
  -i inventories/development/hosts.yml \
  deploy.yml --vault-id development@prompt --check --diff

# Execute for real only after verifying preview results and permissions
ansible-playbook \
  -i inventories/development/hosts.yml \
  deploy.yml --vault-id development@prompt
```

Similarly, for production:

```bash
# Confirm the right production host group
ansible-playbook \
  -i inventories/production/hosts.yml \
  deploy.yml --list-hosts

# Preview limited to a single host before real deployment
ansible-playbook \
  -i inventories/production/hosts.yml \
  deploy.yml --vault-id production@prompt \
  --check --diff --limit prod-app-01
```

**Never infer the target environment solely from `app_environment`:** target hosts are determined by the `-i` inventory. Running `-i inventories/production/hosts.yml -e app_environment=development` does not switch target hosts; it only overrides the variable, and the playbook's `assert` guard may reject it. Because `--extra-vars` (`-e`) lets a caller override many variables, **playbook guards are not access control**. Production must be protected with separate credentials, CI/CD permissions, approvals, and independent access policies.

`--check` only simulates what each module supports. It may still access and decrypt secrets, and does not guarantee handlers or full service logic are tested under production conditions. Therefore, pair dry runs with integration testing, health checks, and post-rollout monitoring.

## 10. Using CI/CD Without Leaking Secrets

In CI/CD, operators should select the environment via an explicit input such as `TARGET_ENV`, and the job should select the exact matching inventory and credentials:

```bash
#!/usr/bin/env bash
set -euo pipefail

TARGET_ENV="${TARGET_ENV:?TARGET_ENV must be set}"

case "$TARGET_ENV" in
  development|staging|production) ;;
  *)
    echo "Unsupported environment: $TARGET_ENV" >&2
    exit 2
    ;;
esac

INVENTORY="inventories/$TARGET_ENV/hosts.yml"

# Read-only checks, safe to run before deployment approval
ansible-inventory -i "$INVENTORY" --graph
ansible-playbook -i "$INVENTORY" deploy.yml --list-hosts

# Deployment runs in a job with appropriate credentials.
# For production, CI must require approval and isolate production secrets.
```

Never pass secrets via `-e app_db_password=...` because shell history, process listings, or job logs may capture the arguments. Better approaches include:

- Supply the **Vault password** to the job via a configured secure secret source and point `--vault-id` to it; never commit decryption key sources.
- Have the controller retrieve secrets **at runtime** using a secret manager lookup plugin with IAM/roles scoped by environment and secret path.
- Grant production credentials only to production jobs/runners, protected by approvals, branch/tag policies, and audit logs.
- Avoid excessive verbosity debug flags, never dump `hostvars`, never upload rendered configs as public artifacts, and never expose logs containing secrets.

**Secret manager credentials and database passwords are two different things.** Credentials accessing the secret manager need least-privilege read access strictly to the required secrets. If all jobs share one token able to read production, splitting inventories into separate directories provides no security boundary.

### 10.1. Choosing the Right Secret Flow

| Option | Secret Source | Strengths | Limitations to Remember |
|---|---|---|---|
| Ansible Vault | Encrypted `vault.yml` files | Easy Git integration, tracks ciphertext history | Requires separate decryption key and rotation flow; decrypted at runtime |
| Secret manager + lookup | Central secret store | IAM, rotation, audit, per-environment access control | Requires collections/SDKs, connectivity, and controller auth |
| App-fetched secrets | Secret manager/agent at runtime | Eliminates Ansible copying secrets into config files | App/agent needs secure auth and availability at startup |

No single option fits every system. For labs and learning repositories, Vault is straightforward. For production with strict rotation and audit requirements, a carefully designed secret manager and IAM setup is often better suited.

## 11. Common Configuration Rendering Errors

| Symptom | Possible Cause | How to Check and Fix |
|---|---|---|
| `app_db_password is undefined` | Vault not loaded, wrong inventory, wrong variable name, or job lacks decryption access | Check `group_vars/all/vault.yml` path, Vault ID, and key delivery; do not debug-print secret values |
| `Decryption failed` error | Wrong Vault key, mismatched environment secret, or incompatible vault metadata | Verify key source and Vault ID, enforce per-environment permissions; never pass keys in plaintext commands |
| Template renders but YAML fails to parse | Values contain quotes, colons `:`, or unescaped special chars | Use `to_json` for string values in YAML output; use `validate` with a suitable checker |
| `Permission denied` when app reads file | File/dir permissions or service user/group mismatch | Check `owner`, `group`, `mode`, and service account; avoid changing to `0644` just to bypass errors |
| Every run restarts despite no code changes | Unstable input variables, template has timestamps/random values, or file attributes flip | Remove non-deterministic data from templates, inspect task changes and handlers; keep configs idempotent |
| `--diff` prints tokens/passwords | Template/copy task handles secrets without output protection | Set `no_log: true`, restrict logging, and avoid creating artifacts with decrypted configs |
| Staging change applies to production | Wrong `-i` chosen or inventories merged; trusting `-e app_environment` | Pass exactly one inventory, check `--list-hosts`, protect production access in CI and SSH |
| `template` fails to find `src` path | Template placed in wrong path relative to playbook/role | Verify `deploy.yml` and `templates/config.yml.j2` paths, or place in `roles/<role>/templates/` |
| Restart succeeds but app stays unhealthy | Valid syntax but database/endpoint unreachable or service not installed | Check health, service logs, and dependencies; keep rollback and phased rollout ready |

## 12. Multi-Host Operations: Consistency, Verification, and Rollback

Ansible ensures the same template and inputs are applied consistently, but it cannot automatically guarantee **configuration semantics match business requirements**. A safe workflow includes:

1. **Data review:** inspect changes to `main.yml` and `config.yml.j2` logic; never place decrypted Vault values in pull requests.
2. **Host set verification:** run `ansible-inventory --graph` and `ansible-playbook --list-hosts` with a single `-i`.
3. **Pre-flight checks:** syntax check, linting if available, test rendering with dummy data, and `--check` in authorized environments while suppressing secret output.
4. **Trial deployment:** apply the configuration to development and staging, confirming the application parses and operates correctly.
5. **Phased production:** use `serial: 1` or small batches; monitor health and proceed only when stable.
6. **Recovery:** retain **tested template/variable versions** to revert to; if decrypted backups exist, protect them strictly. Exposed secrets must be rotated, not merely reverted in Git.

`serial` limits hosts per batch, not an automatic health gate. To halt rollouts on health check failure, add real verification tasks after restart and handle failures via `block`/`rescue` or your deployment platform's orchestration. For applications serving live traffic, coordinate with load balancers to drain hosts during updates and rejoin them only after health checks pass.

## 13. Self-Practice Exercises

### Exercise 1 — One Template, Three Environments

Create the directory tree from Section 3 with three YAML inventories and three `main.yml` files. Create `templates/config.yml.j2` as shown in Section 7. Use test database values and a separate Vault per environment; never use real production secrets in labs. For each environment, run `ansible-inventory --graph` and `ansible-playbook --list-hosts`, and explain the differences in host sets and variable values.

### Exercise 2 — Controlled Configuration Rendering

On a lab machine that has the `example-app` system group and a corresponding mock service (or adapt the playbook to render a test file without restarting), run the playbook from Section 8. Verify `/etc/example-app/config.yml` has the right port, log level, and database host for the chosen environment, while **never displaying the password** in reports or logs. Inspect permissions with `stat` or `ls -l` using an authorized account, without pasting secrets into your answers.

### Exercise 3 — Verify Idempotency

Run the playbook twice with identical inputs in the lab. On the second run, the template task should not report `changed` and the handler should not restart the service. Change a non-secret value such as `app_log_level`, re-run, and note whether the handler is notified when configuration changes.

### Exercise 4 — Distinguish Environment Control from Variables

Given the command:

```bash
ansible-playbook -i inventories/production/hosts.yml deploy.yml \
  --vault-id production@prompt \
  --limit prod-app-01 -e app_environment=development --check
```

**Questions:** Which host does this command target? Why does changing `app_environment` not switch the deployment to development? When is checking `app_environment == (inventory_dir | basename)` useful, and why is it insufficient to protect production from someone authorized to edit the playbook or run arbitrary commands?

**Suggested answer:** The inventory is still production and `--limit` retains `prod-app-01`. `-e` overrides a variable but does not change the inventory source. The example guard catches an environment variable mismatching the inventory directory, yet production execution must be enforced by credentials, policies, and approvals outside the playbook.

## 14. Checklist Before Promoting Configuration to Production

- [ ] A single Jinja2 template is reviewed and matches the application version's schema.
- [ ] Each environment has its own inventory; `--list-hosts` shows the exact intended hosts.
- [ ] Non-sensitive variables and secrets are clearly classified and stored in proper sources.
- [ ] No real passwords, tokens, or keys exist in Git, templates, CLI arguments, or CI logs.
- [ ] Config files on hosts have proper `owner`/`group`/`mode` and are readable with least privilege.
- [ ] Tasks handling secret output are guarded with `no_log` and appropriate callback/logging policies.
- [ ] Syntax checks, suitable check mode runs, and staging tests have passed.
- [ ] Handlers, restarts/reloads, health checks, and rollback procedures are verified.
- [ ] Production has isolated credentials, approvals, and small-batch rollouts.
- [ ] A secret rotation plan exists for credential updates or suspected exposure.

## Official References

- [Ansible — Template module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): rendering Jinja2, file permissions, `validate`, `backup`, checksums, and check mode.
- [Ansible — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): encrypting variables/files, Vault IDs, and providing decryption sources.
- [Ansible — Protecting sensitive data with `no_log`](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_logging.html): restricting logs when tasks process secrets.
- [Ansible — Inventory and host/group variables](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): inventory sources, host groups, and `group_vars`/`host_vars`.
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): variable scope and precedence.
- [Ansible — Handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html): conditional restarts/reloads on state change.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): error control and task-flow rollback.

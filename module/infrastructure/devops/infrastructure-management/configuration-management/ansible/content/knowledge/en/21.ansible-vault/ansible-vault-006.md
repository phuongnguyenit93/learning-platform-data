# Using Multiple Vault IDs for Secret Groups in Ansible

In infrastructure managed by Ansible, a playbook may need database passwords, application tokens, monitoring service keys, and credentials across multiple environments. If all secrets are encrypted with **the same Vault password**, anyone permitted to modify one secret group can decrypt the others as well. **Vault ID** lets you name each encryption identity, supply multiple password sources when running Ansible, and organize secrets by purpose.

This lesson belongs to the **Ansible Vault** chapter, within the infrastructure management with Ansible module: from inventories, playbooks, modules, and Jinja2 variables to roles, collections, pre-change checks, and consistent multi-machine operations. The content focuses on **multiple Vault IDs for secret groups**: how to design them, create encrypted data, run playbooks, validate, rotate passwords, and avoid confusion around security boundaries.

## 1. What Will You Be Able to Do After This Lesson?

- Explain the difference between a **Vault ID (label)**, a **Vault password**, and **encrypted files/values**.
- Choose how to group secrets by environment, system, or operational responsibility.
- Use multiple `--vault-id` options when creating files, editing, running playbooks, and validating configurations.
- Combine Vault IDs with `group_vars`, inventories, roles, and Execution Environments without confusing variable scope.
- Know how to use interactive password sources, password files, and password-providing programs for CI/CD.
- Rotate passwords, troubleshoot decryption errors, and recognize the limits of Ansible Vault.

## 2. Why Are Multiple Vault IDs Needed?

Suppose a DevOps team operates three groups:

| Secret Group | Examples | People/Workflows Needing Access |
| --- | --- | --- |
| `app` | API tokens, application service credentials | Application deployment team |
| `database` | Database account passwords, sensitive connection details | Database team and authorized services |
| `monitoring` | Metrics-shipping tokens or monitoring integrations | Monitoring operations team |

A single shared password makes authorization and password rotation difficult. With three Vault IDs, each group can use **its own password**:

~~~text
                Ansible controller / Execution Environment
                                  |
                 +----------------+----------------+
                 |                |                |
          ID: app           ID: database    ID: monitoring
          password A        password B      password C
                 |                |                |
       app/vault.yml    database/vault.yml  monitoring/vault.yml
                 |                |                |
                 +----------------+----------------+
                                  |
                     Playbook / role needing secrets
                                  |
                  Managed nodes, APIs, or services
~~~

This supports operating under the principle of **granting only the necessary passwords**. For example, a pipeline that only deploys applications does not need to hold the monitoring group's Vault password if it does not read that group's data.

**Boundary to remember:** a Vault ID is only an **identifying label** used during encryption/decryption; the label itself is not an authorization mechanism, user identity, or ACL policy. Real access boundaries depend on **distinct passwords**, where passwords are stored, playbook execution permissions, and read permissions on data after decryption.

## 3. How Does the Vault ID Mechanism Work?

Ansible Vault encrypts data contents for protected storage (*encryption at rest*). Typical syntax:

~~~bash
ansible-vault create --vault-id app@prompt inventory/group_vars/app/vault.yml
~~~

In `app@prompt`:

- `app` is the **Vault ID label** (which can be named by functional group such as `dev`, `prod`, `database`).
- `@` separates the label from the password source.
- `prompt` asks the operator to enter the password via an interactive prompt.

General option syntax:

~~~text
--vault-id <label>@<password-source>
~~~

Common password sources:

| Example | Meaning | Best Suited For |
| --- | --- | --- |
| `--vault-id app@prompt` | Prompt for the `app` label password in the terminal | Developer machines, manual operations |
| `--vault-id database@/run/secrets/vault-database` | Read password from a file at the specified path | CI runners/EEs provisioned with protected secret files |
| `--vault-id monitoring@./get-monitoring-password` | Call an executable program to fetch the password | Integrating external secret sources |

Label names can differ from directory names or inventory group names, though **keeping them consistent** helps operators easily know which password is needed.

### 3.1. Labels Appear in the Encrypted Data

A file encrypted with a Vault ID may have a first line like:

~~~text
$ANSIBLE_VAULT;1.2;AES256;app
~~~

This is an **illustrative header**, not a complete encrypted file. The `app` component in the header tells Ansible which label was used during encryption; the subsequent lines are ciphertext data. Do not treat the label as a secret: anyone reading the repository can see it without knowing the password.

### 3.2. How Ansible Selects Passwords During Decryption

When given multiple `--vault-id` options, Ansible can use multiple password sources. By default, Ansible prioritizes trying the secret whose **label matches** the encrypted data, and may then try other supplied secrets. Therefore:

- **Matching labels help select the right password quickly and clearly.**
- **Labels do not automatically block using another label's password** if fallback attempts are allowed and passwords happen to match.
- You can set `vault_id_match = True` to try only password sources with matching labels when using labeled Vault data. Audit and standardize legacy data before turning on this strict rule.

Example `ansible.cfg` configuration:

~~~ini
[defaults]
vault_id_match = True
~~~

This setting helps catch label mismatches earlier, but **does not replace** separating passwords, restricting read permissions on password sources, and controlling access to the execution environment.

## 4. Designing Secret Structure for Multiple Groups

Suppose a project has two machine groups, `app` and `database`, each using an independent Vault password:

~~~text
ansible-project/
├── ansible.cfg
├── inventory/
│   ├── hosts.yml
│   └── group_vars/
│       ├── app/
│       │   ├── vars.yml
│       │   └── vault.yml         # Encrypted with Vault ID app
│       └── database/
│           ├── vars.yml
│           └── vault.yml         # Encrypted with Vault ID database
└── site.yml
~~~

In `inventory/hosts.yml`:

~~~yaml
all:
  children:
    app:
      hosts:
        app01.example.invalid:
    database:
      hosts:
        db01.example.invalid:
~~~

These two hostnames are illustrative only; in real use, replace them with hosts reachable via the appropriate connection plugin.

The `vars.yml` files contain **non-sensitive** configuration, for example:

~~~yaml
# inventory/group_vars/app/vars.yml
app_http_port: 8080
app_db_host: db01.example.internal
~~~

~~~yaml
# inventory/group_vars/database/vars.yml
database_port: 5432
~~~

The `vault.yml` files will hold sensitive data and are encrypted **in full**, with logical content such as:

~~~yaml
# Content entered in editor before Vault encryption:
# inventory/group_vars/app/vault.yml
vault_app_api_token: "<app-secret-value>"
~~~

~~~yaml
# Content entered in editor before Vault encryption:
# inventory/group_vars/database/vault.yml
vault_database_admin_password: "<database-secret-value>"
~~~

Strings in angle brackets are instructional **placeholders**, not real secrets. Once saved via `ansible-vault create`, the files contain ciphertext rather than readable YAML like the snippets above.

**Distinguish the two mechanisms:** `group_vars/app` determines **which hosts receive variables** based on inventory; Vault ID `app` determines **which password source is used for encryption and decryption**. Using matching names is an intentional management convention; **there is no automatic mapping from Vault ID to inventory group**.

## 5. Creating Each File with Its Respective Vault ID

From the prepared project directory, run:

~~~bash
# Create encrypted file for the app group
ansible-vault create --vault-id app@prompt inventory/group_vars/app/vault.yml

# Create encrypted file for the database group, using a different password
ansible-vault create --vault-id database@prompt inventory/group_vars/database/vault.yml
~~~

Each command prompts for a Vault password and opens an editor. Enter the variables from section 4 into the right file, then save and exit the editor. Use **independent, sufficiently strong passwords** for each label. Do not enter the Vault password inside the YAML contents: the Vault password is supplied only at the prompt or via a dedicated password source.

When editing secrets in an already encrypted file:

~~~bash
ansible-vault edit --vault-id app@prompt inventory/group_vars/app/vault.yml
ansible-vault edit --vault-id database@prompt inventory/group_vars/database/vault.yml
~~~

Ansible decrypts the content temporarily for editing, then re-encrypts upon saving. Therefore, the operator machine and editor must remain trustworthy: avoid leaving unprotected plaintext copies, backups, or swap files.

If you only need visual inspection in an authorized environment:

~~~bash
ansible-vault view --vault-id app@prompt inventory/group_vars/app/vault.yml
~~~

The `view` command writes decrypted content to the terminal; **do not** run it in pipelines with public logs, and do not redirect output to unprotected logs or files.

## 6. Using Multiple Vault IDs When Running a Playbook

Suppose `site.yml` has two plays, each configuring one host group and requiring its own variables:

~~~yaml
---
- name: Verify secret inputs for the app group
  hosts: app
  gather_facts: false
  tasks:
    - name: Confirm application token is provided
      ansible.builtin.assert:
        that:
          - vault_app_api_token is defined
          - (vault_app_api_token | default('') | length) > 0
        fail_msg: "Missing application token"
      no_log: true

- name: Verify secret inputs for the database group
  hosts: database
  gather_facts: false
  tasks:
    - name: Confirm database password is provided
      ansible.builtin.assert:
        that:
          - vault_database_admin_password is defined
          - (vault_database_admin_password | default('') | length) > 0
        fail_msg: "Missing database password"
      no_log: true
~~~

These two `assert` tasks **only check that secret inputs exist**; they do not configure systems yet. When writing real roles, pass Vault variables to dedicated modules, set `no_log: true` on tasks that could accidentally print secrets, and avoid emitting variables through `debug` or error messages.

Run both groups using two Vault IDs:

~~~bash
ansible-playbook -i inventory/hosts.yml site.yml --vault-id app@prompt --vault-id database@prompt
~~~

Ansible may prompt for two passwords and decrypt the necessary data when loading variables/tasks. If deploying only the `app` group, you can limit hosts and supply only the relevant identity:

~~~bash
ansible-playbook -i inventory/hosts.yml site.yml --limit app --vault-id app@prompt
~~~

This limited command works **when the playbook and its roles/plugins actually need only encrypted data from the `app` group**. If a task on `app` reads secrets from `database` via `hostvars`, `include_vars`, lookups, or other flows, the capability to decrypt that data is still required.

**Important note:** supplying both passwords enables the playbook to decrypt both groups, but it does not mean Ansible always has to read every Vault file in the project. Variable loading depends on the inventory, hosts, plays, roles, and usage of `vars_files`, `include_vars`, or lookups.

## 7. Encrypting Individual Values with `encrypt_string`

In addition to whole-file encryption, Ansible Vault supports encrypting **a single value** to embed inside YAML containing both regular variables and secret variables:

~~~bash
ansible-vault encrypt_string --vault-id app@prompt --stdin-name vault_app_api_token
~~~

After running, enter the secret value via **stdin** as instructed by the command and terminate input. The command outputs a YAML structure like:

~~~yaml
vault_app_api_token: !vault |
  $ANSIBLE_VAULT;1.2;AES256;app
  ...encrypted-data...
~~~

This is only a **structural sample**: the shortened data line above is not valid ciphertext. In actual use, copy the complete valid output into the YAML file you manage.

Pros and cons:

| Encryption Approach | When Suitable | Things to Note |
| --- | --- | --- |
| **Whole `vault.yml` file** | Multiple secrets sharing the same group/owner | Harder to view per-key diffs; `ansible-vault edit/view` applies directly to the file |
| **Single `!vault` variable** | Want to keep regular YAML structure and encrypt only sensitive values | Variable names, structure, and other data remain visible; `edit/view` on mixed YAML files does not work like whole-file Vault files |

In particular, **a `!vault` value's Vault ID does not determine variable scope**. A single YAML file can hold values encrypted with multiple labels, though operations and rotation are usually easier to manage when secret groups are cleanly separated.

Do not pass secrets directly as command-line arguments whenever avoidable, because shell history, process lists, or logging systems may record that value. Prefer secure stdin input, prompts, or appropriate secret retrieval mechanisms.

## 8. Supplying Multiple Passwords in CI/CD and Execution Environments

Operators can use `@prompt`; non-interactive pipelines typically need password sources that do not rely on manual typing. For instance, a runner provisioned with two password files **outside the repository**:

~~~bash
ansible-playbook -i inventory/hosts.yml site.yml \
  --vault-id app@/run/secrets/ansible-vault-app \
  --vault-id database@/run/secrets/ansible-vault-database
~~~

This is multi-line shell syntax for Linux environments. The `/run/secrets/...` paths are illustrative; secret sources must be created by a trusted runner or container mechanism with proper access permissions. If running on Windows/PowerShell, use a single-line command or the line continuation character appropriate for that shell.

### 8.1. Passwords Can Come from a Password-Providing Program

Ansible supports using an executable program as a Vault ID source to fetch passwords at runtime. This suits cases where CI is authorized to read secrets from a secret manager:

~~~bash
ansible-playbook -i inventory/hosts.yml site.yml \
  --vault-id app@./get-app-vault-password \
  --vault-id database@./get-database-vault-password
~~~

The paths above illustrate the **interface** only: the programs must exist, be executable, and output the password following Ansible's supported protocol. Design scripts to return the password over stdout without extra logs or status text; never print passwords into CI logs, and never hardcode secrets in committed scripts. Secret managers and runner permissions must be managed independently from Vault contents.

### 8.2. Controls Needed in CI

- **Supply only the passwords a pipeline truly needs.** A job that only deploys the app should not receive the database Vault password if it does not use it.
- **Separate access permissions by environment.** Development runners must not automatically have permission to read production passwords.
- **Keep passwords out of Git.** Do not commit password files, caches, scripts containing secrets, or decrypted output.
- **Restrict logs and artifacts.** Tasks using secret variables need `no_log: true`; check template renders, callback plugins, stdout/stderr, and external tool logs.
- **Pin tool versions.** Test decryption and variable loading with the exact `ansible-core`, collection versions, and EE image the pipeline uses.
- **Ensure secret sources exist inside the EE.** File paths on the runner host do not automatically appear inside containers unless mounted/injected into the runtime environment.

Ansible Vault **protects data at rest**. When a playbook runs, Ansible must decrypt secrets to use them; Vault does not automatically protect secrets from a task printing to stdout, a compromised control node, or someone holding the decryption password.

## 9. Managing Multiple Vault IDs in Ansible Configuration

When a project consistently uses the same set of Vault IDs, you can configure an identity list to reduce repetitive CLI flags:

~~~ini
# ansible.cfg - example for a runner with valid password sources
[defaults]
vault_identity_list = app@/run/secrets/ansible-vault-app, database@/run/secrets/ansible-vault-database
vault_id_match = True
~~~

Do not place real passwords in `ansible.cfg`. Configure only **labels and password-source paths**; password-providing files/scripts must be provisioned via a separate security mechanism. Development and CI environments can use different configurations as long as labels are used consistently.

In practice, passing `--vault-id` directly from the pipeline often makes it easier to observe exactly which runner receives which secret type. Centralized configuration is convenient when many playbooks share the same identity set, provided read permissions on the corresponding password sources are managed properly.

If enabling `vault_id_match = True`, audit legacy Vault files that lack labels or have inconsistent labels. Strict label matching can cause files that previously decrypted via fallback attempts to be rejected.

## 10. Rotating Passwords and Changing Vault IDs

Rotation is a practical requirement when team members leave, password exposure is suspected, or security schedules dictate. Renaming a label is **not** equivalent to changing a password; you must **rekey**, meaning decrypt with the old password and re-encrypt with the new password.

### 10.1. Changing the Password While Keeping the Label

For a file encrypted as a whole with `app`:

~~~bash
ansible-vault rekey \
  --vault-id app@prompt \
  --new-vault-id app@prompt \
  inventory/group_vars/app/vault.yml
~~~

The command uses the old password to read and the new password to re-encrypt. Because both use the `app` label, the header stays in the `app` group while the unlocking secret changes. This is an interactive example; in real runs, verify prompts and rekeyed files before deactivating the old password source.

### 10.2. Moving a File from an Old Label to a New Label

If you have a file encrypted under the `legacy` label and want to move it into the `database` group:

~~~bash
ansible-vault rekey \
  --vault-id legacy@prompt \
  --new-vault-id database@prompt \
  inventory/group_vars/database/vault.yml
~~~

The command above applies to **a file currently having the `legacy` header**, not the newly created `database` file from section 5. When migrating groups, update password sources in CI, runbooks, and related deployment workflows.

### 10.3. Safe Rotation Workflow

1. Inventory all encrypted files and strings belonging to the label being replaced; check dependent pipelines/roles.
2. Provision the new password via a secret manager or secure source; ensure operators can access both old and new passwords during the transition window.
3. Rekey each **whole-file encrypted Vault file** and verify decryption with the new password.
4. For `!vault` variables embedded in regular files, handle each encrypted value using the appropriate workflow; do not assume running `ansible-vault rekey` directly on a regular YAML file rotates all `!vault` variables.
5. Update CI/EE and runners, test the playbook on a controlled inventory, and then revoke the old password source.
6. Monitor copies of encrypted files, backups, and deployment schedules so older pipelines do not continue depending on a revoked password.

**Important:** rotating a Vault password only changes the decryption key for **data stored in Vault**. It does not rotate API tokens, database passwords, or real credentials stored inside. If inner secrets were exposed, revoke and replace those secrets on the respective services, then encrypt the new values.

## 11. Checking Changes Without Exposing Secrets

Even when only checking syntax or simulating changes, Ansible may still need to decrypt variables before running tasks. Supply the right Vault IDs and follow an appropriate validation workflow:

~~~bash
# Parse syntax with the expected password set
ansible-playbook -i inventory/hosts.yml site.yml \
  --vault-id app@prompt \
  --vault-id database@prompt \
  --syntax-check

# Preview expected changes in an authorized environment
ansible-playbook -i inventory/hosts.yml site.yml \
  --vault-id app@prompt \
  --vault-id database@prompt \
  --check --diff
~~~

`--syntax-check` does not substitute for runtime decryption checks across all branches; `--check` simulates impact within each module's support limits. Neither option removes the need to protect secret data: a template containing credentials can appear in diff output from a tool/module if not masked appropriately.

When tasks manipulate sensitive data, intentionally use `no_log: true`, avoid debugging/logging variables, and test in access-restricted environments. Do not turn `--diff` into a way of publishing secrets in CI.

## 12. Common Issues and Troubleshooting

| Symptom | Possible Cause | Checks to Run |
| --- | --- | --- |
| Error «no vault secrets found» | Matching password source not supplied | Check `--vault-id`, `vault_identity_list`, and CI environment |
| «Decryption failed» | Wrong password, corrupted data, or label mismatch when match is enabled | Verify header, label, correct password source, and ciphertext file |
| Supplied `app@prompt`, yet `database` file still decrypts | Passwords are identical or fallback source trying is enabled | Separate passwords and consider `vault_id_match = True` |
| Running `--limit app` still demands the database password | Playbook/`vars_files`/role/lookup still loads database variables or ciphertext | Trace variable loading, `hostvars`, `include_vars`, and executed tasks |
| Works on laptop, fails to decrypt in CI | Runner/EE missing password file or path absent inside container | Check mounts, file permissions, Ansible version, and actual command |
| Rekeyed, yet pipeline still fails | CI uses old password or different ciphertext revision | Check synchronization of secret source, deployed version, and artifact history |
| Cannot run `ansible-vault edit` on YAML containing `!vault` | It is a regular YAML file with individually encrypted variables | Edit YAML and re-encrypt each `!vault` value |

A systematic investigation approach:

1. Identify **which file or value** failed and which Vault label it belongs to; inspect the encrypted header without printing plaintext.
2. Verify which playbook/inventory/role is loading that data, including variables from unexpected host groups.
3. Check whether the runner/controller/EE is receiving the right password source. Avoid running commands that print passwords to the terminal for a «quick test».
4. Cross-check `vault_id_match`, supplied identities, and whether passwords were accidentally shared across labels.
5. Fix the password source or variable-loading layout; re-run in an authorized environment, then document the fix so subsequent deployments stay consistent.

## 13. Design Principles to Follow

### 13.1. Group by Real Access Boundaries

Grouping by environment (`dev`, `staging`, `prod`) fits when ops teams and CI are authorized per environment. Grouping by system (`database`, `app`, `monitoring`) fits when separate teams hold separate passwords. You can combine names like `prod_database` and `prod_app` when both environment and owning team matter, while avoiding creating too many IDs that become hard to provision.

### 13.2. Name Secret Variables Clearly

Use prefixed names such as `vault_app_api_token` and `vault_database_admin_password` to avoid collisions between inventory and roles. Inside a role, map them to clear public variable names:

~~~yaml
- name: Configure application using variables decrypted by Ansible
  hosts: app
  roles:
    - role: company.application.configure
      vars:
        application_api_token: "{{ vault_app_api_token }}"
~~~

This is an **illustrative example**: `company.application.configure` must exist in the corresponding collection or role path and handle credential logging safely. The `vault_` prefix is only a naming convention and does not cause values to be encrypted automatically.

### 13.3. Separate Password Management from Source Code

Commit only **ciphertext** to the repository if policy permits. Do not store vault passwords, service passwords, decryption logs, or plaintext copies alongside the repository. Protect temp directories, caches, backups, and control node access; review workflows must avoid pasting sensitive data.

### 13.4. Understand Security Boundaries Accurately

Anyone with sufficient permissions to run Ansible alongside the Vault password can obtain plaintext at runtime. Vault ID helps operate **multiple decryption keys**, but does not grant per-user permissions, automatically audit actions, or automatically revoke API tokens after decryption. When auditing or dynamic secret retrieval is needed, consider integrating an external secret manager via an appropriate lookup/plugin.

## 14. Real-World Application Scenario

An operations team has two pipelines: **Deploy App** and **Migrate Database**. Initially, both jobs shared the same Vault password, so the application team accidentally gained permission to decrypt the database admin password despite never needing it. The team transitioned to a new design:

- App secret files are encrypted under the `app` label, with the password supplied only to the Deploy App job.
- Database secret files are encrypted under the `database` label, with the password supplied only to the Migrate Database job.
- Only approved combined jobs receive both Vault IDs; standard jobs receive strictly one ID.
- Password files reside in CI's secret store or a path securely mounted into the EE, never in the repository.
- When team membership changes or exposure is suspected, the team rekeys only the affected files, revokes read access to the old password source, and audits inner credentials if exposure risk exists.

As a result, the playbook and inventory structure can still be shared, while decryption capability is divided by operational duty. Multi-host deployments become more consistent because each environment has clear password sources and validation workflows.

## 15. Practice Exercises

1. **Create two Vault IDs:** Build an inventory with `app` and `database`; create two `group_vars/<group>/vault.yml` files using `ansible-vault create` with separate passwords. Inspect the encrypted headers without exposing contents.
2. **Test complete vs. missing passwords:** Run a sample playbook with both `--vault-id` flags, then intentionally omit one ID when running a play requiring both groups. Record the error and explain the cause.
3. **Test host limiting:** Run `--limit app` and provide only the `app` password. Add a `vars_files` or `include_vars` requiring a database secret, then explain why the command may now require the extra ID.
4. **Compare two encryption approaches:** Create one whole-file encrypted Vault file and one regular YAML file with a `!vault` value from `encrypt_string`. Compare what is visible in the repository and how secrets are updated.
5. **Test label-matching policy:** Using test data only, explore the difference when `vault_id_match` is enabled/disabled, especially if two labels accidentally use the same password. Use test data only, never production secrets.
6. **Plan a rekey:** Describe the sequence for rotating the `database` password, updating CI, and verifying no pipelines still depend on the old password.

## 16. Knowledge Self-Check

**Q:** Does placing a file in `group_vars/database` automatically make Ansible encrypt it with the `database` Vault ID?

**A:** No. Inventory determines variable scope; encryption operations must explicitly specify the Vault ID with `ansible-vault`. Matching directory and label names is solely an organizational convention.

**Q:** Why might a playbook require passing two `--vault-id` options?

**A:** Because during execution, Ansible needs to decrypt data belonging to two groups using different passwords. Each `--vault-id` supplies a labeled password source.

**Q:** Does enabling `vault_id_match = True` turn labels into an absolute authorization mechanism?

**A:** No. This setting restricts password attempts by label, whereas real security still relies on independent passwords, how permissions are granted to password sources, and execution environment safety.

**Q:** Does running `ansible-vault rekey` change the database account password stored inside the file?

**A:** No. Rekey changes the password used to **decrypt the Vault file**; the database account password inside stays unchanged until you change it on the database and update the encrypted content.

**Remember:** Organizing multiple Vault IDs means managing **multiple clearly labeled decryption password sources**. Combining them with inventories, `group_vars`, roles, CI/CD, and rekey workflows helps Ansible operate separated secret groups, while still requiring protection of plaintext, logs, and secret read permissions throughout the entire deployment lifecycle.

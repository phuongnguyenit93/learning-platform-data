# Data-at-Rest Protection Scope of Ansible Vault

When using Ansible to manage multiple machines, playbooks often require sensitive data: database passwords, API tokens, application keys, certificates, or connection variables. If these values are written directly in unencrypted YAML, anyone with read access to the repository, backups, or project directory can see them. **Ansible Vault** provides a way to encrypt file contents or variable values so they can be stored alongside automation source code without exposing plaintext directly inside the encrypted files.

However, Vault's scope has a very specific boundary: **Vault primarily protects data while stored in encrypted form (*data at rest*)**. When Ansible executes a playbook, it must decrypt the data to use it. From that point onward, keeping secrets safe also depends on tasks, modules, connections, the operating system, logs, and access permissions in the runtime environment.

This lesson belongs to the **Ansible Vault** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module, aligned with the goal of automating infrastructure configuration through inventories, playbooks, Jinja2 variables, roles, collections, and consistent multi-machine operations. The goal is to understand accurately what Vault protects, what Vault does **not** protect, and how to design secret-handling workflows in practice.

After this lesson, you can:

- Explain why secrets in files stored on disk or committed to Git must be encrypted.
- Distinguish between a **fully encrypted Vault file** and a **variable encrypted with `encrypt_string`**.
- Identify the stages where secrets are decrypted, may enter logs, or get written to target machines.
- Understand the role and limits of the Vault password, **vault ID**, and system access permissions.
- Design workflows for storage, runtime decryption, output control, and handling secret exposure incidents.

## 1. What Is “Data at Rest” in an Ansible Workflow?

For an application deployment playbook, sensitive data can pass through the following stages:

```mermaid
flowchart TD
    A["Encrypted Vault file/variable<br/>in repository or on disk"] --> B["Ansible controller reads data"]
    K["Vault password source<br/>(prompt, secret manager, protected file)"] --> B
    B --> C["Ansible decrypts for use<br/>during execution"]
    C --> D["Task, template, module, plugin"]
    D --> E["Connection to managed node"]
    E --> F["Process or file on target machine"]
    D --> G["Task results, callback, logs, CI artifacts"]
```

At step **A**, the file or variable value is stored as ciphertext; anyone without the appropriate decryption key generally cannot read the secret content from this file. This is the part Vault is designed to handle.

From step **C** onward, the secret may exist in plaintext in the controller's memory, in data processed by modules, on the managed node, or in execution results. Ansible Vault **does not automatically re-encrypt** all copies generated during usage.

Therefore, three questions must be distinguished:

1. **Where does the secret reside when the playbook is not running?** For example: YAML files in Git, backups, working directories on the controller.
2. **Who or what process can decrypt the secret?** For example: an operator who has the Vault password, a CI runner granted the secret.
3. **Where does the secret appear after decryption?** For example: configuration templates, task variables, stdout, logs, files on the managed node.

Vault primarily answers the first question. The latter two questions require additional measures.

## 2. Protection Scope: Yes and No

| Scenario | How far does Vault protect? | Other conditions/measures |
| --- | --- | --- |
| Someone reads the **contents of an encrypted Vault file** in Git or a backup | **Yes**, the secret remains ciphertext if the decryption password is not leaked and is chosen strongly enough. | Manage the Vault password separately; control repository access permissions. |
| A variable has its value encrypted in a YAML file | **Yes, for the encrypted value portion**. | Variable names, YAML structure, and unencrypted values remain visible. |
| File names, directory names, commit history, file size, and Vault labels | **No**. | Avoid putting sensitive information in names and metadata; manage Git appropriately. |
| Vault decryption password stored in the same repository | **No longer provides practical secrecy** if a reader has both ciphertext and password. | Provide the password from a separate channel, restrict permissions, and audit access. |
| Secret value passed to `debug`, `register`, stdout, or logs | **No**. | Avoid printing secrets, use `no_log: true` on appropriate tasks, and manage logs and callbacks. |
| Secret inserted into a configuration file on a managed node | **No**. The target file may be plaintext. | File permissions, user/service management, host security, and lifecycle of copies. |
| Secret transmitted over SSH or another connection protocol | **Vault is not a transport protection layer**. | Use encrypted connections, host authentication, and secure transport configuration. |
| Secret data present in memory while the playbook is running | **No**. | Protect the controller/runner, process permissions, and systems holding secrets. |
| Application password leaked before being placed in Vault | **Cannot revoke prior exposure**. | Revoke/rotate the application password itself; handle copies and Git history. |
| Automatic granting/revoking of secret read permissions or credential rotation | **No**. | Separate IAM, secret manager, rotation policies, and auditing. |

**Key takeaway:** *A file encrypted with Vault* does not mean *every use of the information in that file is secure*. The entire data lifecycle must be considered.

## 3. What Does Ansible Vault Encrypt?

Vault is commonly used in two ways.

### 3.1. Encrypting an **Entire File**

Suppose we have a variable file `vault.yml` containing key/value pairs used in a playbook:

```yaml
# Example content before encryption, using dummy values
app_db_user: demo_user
app_db_password: "not-a-real-password"
app_api_token: "not-a-real-token"
```

When the entire file is encrypted, the YAML content inside the file is no longer directly readable. Instead, Ansible stores the file in Vault format with an identifying header, for example:

```text
$ANSIBLE_VAULT;1.2;AES256;dev
<lines of encrypted data, omitted>
```

The header can reveal that this is Vault content, the format version, the algorithm, and the **vault ID label** (if present). It does not turn the filename or other metadata into secrets.

A playbook can still load this file with `vars_files` if the execution is provided with the appropriate Vault password. There is no need to decrypt the file into permanent plaintext on disk for Ansible to use the variables.

**Strengths:** hides both variable names and internal structure of the file. **Trade-offs:** harder to review individual changes in Git, harder to inspect variable diffs, and editors must decrypt using the appropriate tool.

### 3.2. Encrypting a **Single Variable Value** with `encrypt_string`

Instead of encrypting the entire file, individual values can carry the YAML `!vault` tag:

```yaml
app_db_host: db.internal.example.org
app_db_user: app_user
app_db_password: !vault |
  $ANSIBLE_VAULT;1.2;AES256;dev
  <encrypted data, illustrative only>
```

Here, `app_db_host`, `app_db_user`, `app_db_password`, and unencrypted values remain visible in the repository; **only the content of the `app_db_password` value** is protected by Vault.

**Strengths:** easy to review structure and non-sensitive YAML parts. **Trade-offs:** may expose variable names, business meaning, and metadata; the author must accurately identify every value that needs encryption.

| Criterion | Whole-File Encryption | Variable-Value Encryption |
| --- | --- | --- |
| What is hidden | Entire file contents | Only values tagged with `!vault` |
| Internal YAML key names | Hidden | Usually still visible |
| Git diff review | Harder | Non-sensitive values remain reviewable |
| Best suited for | Files containing mostly secrets | Files mixing public config and a few secrets |
| Risk of leaving plaintext behind | Lower within the same file, if all content is encrypted | Higher if one forgets to encrypt a sensitive value |

Do not assume every variable in `group_vars`, `host_vars`, or `roles/.../vars` is protected; **only data actually encrypted with Vault** receives this layer of protection.

## 4. Safe Lab: Reading an Encrypted Secret During Playbook Execution

The example below uses `localhost`, dummy values, and a task that only checks variable presence. You can run this in a separate test directory. Do not put real passwords/tokens into plaintext files for exercises.

**Step 1 — Create a Vault file from scratch using an editor**

```bash
ansible-vault create --vault-id dev@prompt vault.yml
```

Ansible prompts you to create a Vault password and opens an editor to enter content, such as:

```yaml
app_db_user: demo_user
app_db_password: "example-for-learning-only"
```

When the `create` operation finishes, the content is saved in encrypted form in `vault.yml`. In real operations, note that editors, swap files, backups, or editor plugins may create **temporary plaintext copies**; only use a controlled editing environment.

**Step 2 — View the contents and verify decryption**

```bash
ansible-vault view --vault-id dev@prompt vault.yml
```

`view` displays plaintext in the terminal after entering the correct password. This demonstrates that Vault protects data on disk but **does not hide contents from someone authorized to decrypt it**. Do not run `view` in a terminal session that is being recorded, shared, or having its output collected inappropriately.

**Step 3 — Create `site.yml` using the encrypted file**

```yaml
---
- name: Read secret stored with Ansible Vault
  hosts: localhost
  connection: local
  gather_facts: false
  vars_files:
    - vault.yml

  tasks:
    - name: Verify sensitive variable is present without printing its value
      ansible.builtin.assert:
        that:
          - app_db_password is defined
          - app_db_password | length > 0
        fail_msg: "app_db_password was not provided"
      no_log: true

    - name: Report that verification passed
      ansible.builtin.debug:
        msg: "Loaded valid variable; value is not displayed."
```

Run:

```bash
ansible-playbook -i localhost, site.yml --vault-id dev@prompt
```

When the password is correct, Ansible loads `vault.yml` and decrypts the values during execution. The check task does not attempt to print the secret. If a suitable password is not provided, the playbook cannot read the required encrypted content. This lab uses localhost to observe the variable-loading flow without changing other machines' configurations.

**Key takeaway from the lab:** a playbook can use secrets even though the file stored on disk is ciphertext. However, right at the condition-check step, the variable has already been decrypted so the expression can read it. Encryption at rest does not mean the secret stays in ciphertext throughout the entire playbook.

### Common Management Commands

```bash
# Create a new Vault file; edit contents in editor
ansible-vault create --vault-id dev@prompt vault.yml

# View an encrypted file, printing plaintext to terminal
ansible-vault view --vault-id dev@prompt vault.yml

# Edit a Vault file using an Ansible-managed editor
ansible-vault edit --vault-id dev@prompt vault.yml

# Encrypt an existing plaintext file (old plaintext copies must be handled)
ansible-vault encrypt --vault-id dev@prompt existing-secrets.yml

# Decrypt back to a plaintext file on disk: only use when truly needed and risks are understood
ansible-vault decrypt --vault-id dev@prompt existing-secrets.yml
```

The `encrypt` command only converts the **current version of the file** into ciphertext; it **does not erase** plaintext that appeared in earlier commits, backups, caches, snapshots, or logs. The `decrypt` command can leave plaintext on disk, so it is usually unnecessary just to run a playbook.

To create an individual encrypted value, `encrypt_string` can read data from interactive input:

```bash
ansible-vault encrypt_string --vault-id dev@prompt --name 'app_api_token'
```

This command generates a YAML snippet with the `!vault` tag for the specified variable name. When working with real secrets, check how the terminal takes input and ensure secrets **do not appear in command-line arguments or shell history**.

## 5. Do Vault Passwords and Vault IDs Protect Access Permissions?

### 5.1. The Decryption Password Is a Separate Secret

Encrypted files and decryption passwords **must be managed independently**. You should not commit Vault password files, put passwords in CLI parameters, copy them into README examples, or place them next to ciphertext in the repository.

Several ways to provide a password:

| Method | Example | Notes |
| --- | --- | --- |
| Interactive prompt | `--ask-vault-pass` or `--vault-id dev@prompt` | Suitable for manual operations; the person entering still has decryption capability. |
| Separate password file | `--vault-password-file /secure/path/vault-pass` | File must be protected by system permissions and kept outside source code. |
| Programmatically retrieved password source | `--vault-id dev@/secure/path/password-client` | Script/secret manager must have controlled permissions, logging, and lifecycle. |
| CI/CD runner | Runner receives secret from a separate secret storage mechanism | Restrict who can modify pipelines, run jobs, and read logs/artifacts. |

A weak Vault password, casually shared, or stored alongside encrypted data drastically reduces the benefit of at-rest protection. Git access permissions and password access permissions are two distinct aspects that must be managed simultaneously.

### 5.2. Vault ID Is a Secret-Selection Label, Not IAM

Example:

```bash
ansible-vault create --vault-id dev@prompt dev-vault.yml
ansible-vault create --vault-id prod@prompt prod-vault.yml
```

Labels `dev` and `prod` help organize password sources when a project has multiple environments or secret groups. The Vault label may appear in the header of the encrypted data. However, **the label does not grant or revoke permissions by itself** and does not replace access control, operator authentication, or a secret manager. Attaching a label also does not guarantee that only a corresponding group of people can decrypt: what matters is who obtains the valid password and how Ansible is configured to try password sources.

If true dev/prod separation is needed, you must use separate passwords, separate authorization mechanisms, and restrict which runners/hosts can receive production secrets. Do not reuse a shared password and merely change the label.

### 5.3. Changing the Vault Password Differs from Rotating the Application Secret Itself

`ansible-vault rekey` can re-encrypt data with a new Vault password, for example:

```bash
ansible-vault rekey --vault-id old@prompt --new-vault-id new@prompt vault.yml
```

This changes **how the Vault file is opened**, but **does not automatically change the database password, API token, or private key stored inside**. If an application token has been exposed, you must revoke/rotate the token on the issuing system first, then update the stored copy and related services. Simply changing the Vault password does not invalidate an exposed token.

## 6. Where Can Secrets Leak Once a Playbook Starts Running?

### 6.1. Printing Variables to Stdout, Debug, Logs, or CI

Consider the following task:

```yaml
- name: Unsafe example - printing secret
  ansible.builtin.debug:
    var: app_db_password
```

If `app_db_password` has been decrypted, `debug` can print the **plaintext value**. The fact that the value was encrypted in a Vault file does not prevent it from appearing in the terminal, CI job logs, or output copies.

For tasks handling secrets, use `no_log: true` to restrict displaying parameters and results in normal logging mechanisms:

```yaml
- name: Call module with sensitive parameter
  ansible.builtin.uri:
    url: https://api.example.org/v1/health
    method: GET
    headers:
      Authorization: "Bearer {{ app_api_token }}"
  no_log: true
```

The URL and token are illustrative only; the example requires a real endpoint and appropriate permissions to execute successfully. `no_log` **reduces the risk of exposure through task results** but does not turn the controller, custom callback plugins, external processes, or target devices into absolute security zones. In particular, avoid actively printing secrets via `debug`, `print`, `shell` programs, or custom logging commands.

### 6.2. Creating Configuration Files on Managed Nodes

Suppose a role has a template `templates/app.env.j2`:

```jinja2
APP_DB_USER={{ app_db_user }}
APP_DB_PASSWORD={{ app_db_password }}
```

And a task:

```yaml
- name: Install application environment file
  ansible.builtin.template:
    src: app.env.j2
    dest: /etc/example-app/app.env
    owner: root
    group: root
    mode: "0600"
  become: true
  no_log: true
```

Ansible needs the decrypted value to render the template. After the task runs, `/etc/example-app/app.env` on the target machine contains **the password in plaintext**, unless the application has its own protection layer. `mode: "0600"` helps restrict which users can read the file; `become` and `no_log` also need appropriate design. Nevertheless, **Vault does not automatically encrypt the destination file**.

In a real application, consider the user/group the process needs to run as, the application's secret-provisioning mechanism, destination file backup policies, and deleting/revoking secrets upon decommissioning.

### 6.3. Transmitting Secrets Over Connections

Ansible can use SSH or other connection types to communicate with target machines. If a module needs to receive a secret, the decrypted data may be transmitted as a parameter or file content over the connection channel. **Ansible Vault is not a network encryption protocol**. Transmission security depends on the protocol, host authentication, transport configuration, and security at both ends of the connection.

Do not use Vault as an excuse to skip SSH host key verification, access permission configuration, or CI runner security policies.

### 6.4. Memory, Temporary Files, and Accidental Copies

Secrets can appear in controller memory, task data, subprocesses, temporary files, editor swap files, application logs, snapshots, and backups. Those locations lie outside the at-rest encryption scope of the original Vault file.

Habits that increase risk:

- Writing secret values directly into shell commands or command-line arguments.
- Placing a decrypted copy in the repository directory and forgetting to delete it.
- Sending decrypted `vars` to debug output, emails, tickets, or CI logs.
- Enabling `--diff` for tasks generating sensitive files without controlling output; diffs may contain secret configuration snippets.
- Storing the Vault password file in a widely backed-up/shared directory.
- Editing Vault files via an editor with plugins that auto-save/sync to inappropriate services.

**Source file encryption is one layer, not the entire secret security architecture.**

## 7. Case Study: Secrets Still Leak Despite Using Vault

An operations team uses an encrypted `group_vars/prod/vault.yml` and keeps the decryption password in CI's secret management system. During deployment, a template task renders `db_password` into `/etc/example-app/app.env`. Later, someone adds:

```yaml
- name: Verify DB connection
  ansible.builtin.debug:
    msg: "Connecting with password {{ db_password }}"
```

The CI job succeeds, but the output contains the plaintext password; anyone with permission to view job logs can see it. The team mistakenly believed “variables using Vault are automatically masked in logs.”

Analysis:

1. **Storage protection:** `vault.yml` remains ciphertext in Git.
2. **Runtime decryption:** CI is supplied with a valid Vault password, so Ansible can read `db_password`.
3. **Flaw:** the `debug` task intentionally outputs the decrypted value to stdout; Vault does not block it.
4. **Impact:** the password can reside in logs and log copies, even though the repo contains no plaintext.
5. **Remediation:** stop printing the secret, revoke/rotate the exposed DB password, inspect/handle logs and copies according to policy, then update Vault and verify access permissions.

If a **Vault password** is leaked, review which data that password can decrypt, rotate the Vault password, **and** assess the need to revoke the credentials inside. If an **application credential** is leaked, changing the Vault password alone is insufficient to resolve the incident.

## 8. Designing a Secret Protection Workflow for an Ansible Project

For a repo containing shared inventory, roles, and playbooks for multiple hosts, the following layout can be applied:

```text
project/
├── ansible.cfg
├── inventory/
│   ├── dev.ini
│   └── prod.ini
├── group_vars/
│   ├── dev/
│   │   └── vault.yml       # Encrypted with Vault
│   └── prod/
│       └── vault.yml       # Encrypted with Vault, using a separate password
├── roles/
│   └── app/
│       ├── tasks/main.yml
│       └── templates/app.env.j2
└── site.yml
```

This is a suggested organizational layout. Do not treat the filename `vault.yml` as a security mechanism: the file is only safe within Vault's scope if its content is **actually encrypted**; passwords to open the files should not reside in the same repository. Non-sensitive configurations can be placed in `defaults`, `group_vars`, or inventory in plaintext, while secrets are consolidated into controlled sources.

Recommended workflow:

1. **Classify data.** Identify which fields are truly sensitive: passwords, tokens, private keys, signing secrets. Do not indiscriminately encrypt ordinary variables if they need to be reviewed.
2. **Encrypt before committing to version control.** Create/edit files with `ansible-vault create`/`edit`, or use `encrypt_string` for values needing protection. Do not commit plaintext and encrypt it in a later commit.
3. **Manage passwords separately per environment.** CI receives secrets from an appropriate store; dev accounts should not be able to decrypt production by default.
4. **Minimize plaintext paths.** Only supply secrets to tasks that need them; avoid `debug`, logging, registering variables and re-printing them, or passing to uncontrolled scripts.
5. **Protect deployment outputs.** Set destination file permissions, secure managed hosts, applications, backups, and logs; consider a secret manager when dynamic access or frequent rotation is required.
6. **Test scope before broad rollout.** Check syntax, inventory/host scope, and canary hosts; for sensitive tasks, properly manage `--check`/`--diff` output.
7. **Prepare for incident response.** Know how to determine impact scope, revoke credentials, sanitize valid artifacts, and update vault/runners without spreading more plaintext.

### Guidelines When Working with Ansible Roles

Roles should accept variable names such as `app_db_password` instead of looking up a password at a hardcoded path. The play/inventory determines variable sources; the role focuses on functionality and uses `no_log: true` on tasks that could expose secrets. Do not put real passwords in a role's `defaults/main.yml`, because this file is usually stored in Git in readable form.

For roles applied across multiple OSes, remember that **destination file paths and host user permissions** may differ. Vault only solves file/value encryption at storage time; compatibility checks, file permissions, and module behavior remain the role's responsibility.

## 9. Common Misconceptions

| Statement | True or False? | Reason |
| --- | --- | --- |
| “Putting `db_password` in Vault means it will never appear in plaintext.” | **False** | Ansible must decrypt it for use in tasks; templates, modules, logs, or target machines may contain plaintext. |
| “Vault encrypts both the filename and its containing path.” | **False** | Vault encrypts selected content; it does not automatically hide storage metadata. |
| “Using `encrypt_string` protects the entire YAML file.” | **False** | Only the `!vault` value is encrypted. |
| “Without the right Vault password, content requiring decryption cannot be read.” | **True** under normal operation | Secrecy of the Vault password is the core condition; hosts/runners still need protection. |
| “`dev@prompt` and `prod@prompt` already enforce user authorization.” | **False** | Vault ID labels help select password sources, not an authorization system. |
| “Running `ansible-vault rekey` alone is enough when an application token leaks.” | **False** | You must replace/revoke the application token itself; rekey only changes the Vault encryption password. |
| “If the encrypted file is safe, `no_log` can be skipped.” | **False** | Task results and stdout lie outside source encryption scope. |
| “Encrypting a file after accidentally committing plaintext erases Git history.” | **False** | Old commits or backups may still contain plaintext. |
| “Vault equates to SSH/WinRM protection.” | **False** | Connections require separate encryption and authentication mechanisms. |

## 10. Self-Check Questions

**Question 1.** A `group_vars/prod/vault.yml` file is encrypted. Are the filename and `group_vars/prod` directory structure hidden?

> **Answer:** No. The encrypted content is protected; the filename and path are external metadata and remain visible.

**Question 2.** An `app_api_token` value is encrypted with `encrypt_string` and then a `debug` task prints that variable. What might someone viewing the output see?

> **Answer:** The decrypted value can appear in the output. Vault does not automatically mask variables used in tasks; remove that `debug` task and control logging.

**Question 3.** Why is `mode: "0600"` needed for a configuration file generated from a template containing secrets?

> **Answer:** The destination file typically contains plaintext, so the number of users able to read it on the managed host must be minimized. This is an additional protection layer outside Vault.

**Question 4.** An API token was committed in plaintext last week; today the file containing the token was encrypted with Vault. Is the incident resolved?

> **Answer:** No. Repository history and old copies may still hold the token. You must assess exposure scope, revoke/rotate the token, handle copies, and ensure subsequent saves are encrypted.

**Question 5.** When separating Vault passwords for `dev` and `prod`, is changing only the `vault ID` label enough or what else is needed?

> **Answer:** You must use different passwords and independently control which users/runners are granted each password. A label alone is not authorization.

**Question 6.** If a secret is protected by Vault in Git but appears as an environment variable in an application process, does the Git protection still help?

> **Answer:** Yes, it still reduces the risk of exposure from stored source code. However, secrets in processes, runtime environments, logs, and hosts require separate protection mechanisms.

## 11. Key Takeaways

- Ansible Vault **encrypts selected file contents or variable values at storage time**; this mechanism is useful when playbooks and secrets must follow the same deployment workflow.
- The **Vault decryption password** must be protected, provisioned, and managed independently; the `vault ID` label does not replace access permissions.
- After Ansible decrypts data, **stdout, logs, templates, memory, temporary files, connections, and managed nodes** all need separate consideration.
- **`no_log`, file permissions, secure connections, secret management, and rotation** complement Vault but do not eliminate the need to control the entire secret lifecycle.
- Assess risk by asking **“where can the secret appear in plaintext?”** before scaling a playbook across multiple machines.

References: [Ansible — Protecting sensitive data with Ansible Vault](https://docs.ansible.com/ansible/latest/vault_guide/index.html), [Encrypting content with Ansible Vault](https://docs.ansible.com/ansible/latest/vault_guide/vault_encrypting_content.html), [Using encrypted variables and files](https://docs.ansible.com/ansible/latest/vault_guide/vault_using_encrypted_content.html), [Managing vault passwords](https://docs.ansible.com/ansible/latest/vault_guide/vault_managing_passwords.html).

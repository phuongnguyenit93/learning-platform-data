# Creating, Viewing, and Editing Files Encrypted with Ansible Vault

## 1. Context: Why Does a Playbook Need Encrypted Data?

Ansible lets you manage multiple machines consistently using inventories, playbooks, modules, roles, and Jinja2 variables. In practice, playbooks often need secret information such as database passwords, API tokens, private keys, or service credentials. If these values are written directly into `group_vars`, `host_vars`, or roles and pushed to Git, anyone with read access to the repository can obtain the secrets even without access to target servers.

**Ansible Vault** is an encryption mechanism for storing secrets more securely **when at rest on disk and in source repositories** (*encryption at rest*). With an appropriate Vault password/key, Ansible can automatically decrypt the data during playbook execution. You do not need to decrypt the file to plaintext before running.

This lesson focuses on three direct operations on **fully encrypted files**:

- `ansible-vault create`: creates a new file and saves its contents encrypted from the start.
- `ansible-vault view`: displays the decrypted contents in the terminal without overwriting the source file.
- `ansible-vault edit`: opens the decrypted contents in an editor and re-encrypts them upon saving.

You will also learn how to distinguish these three commands from `encrypt`, `decrypt`, `encrypt_string`, and `rekey`, how to supply passwords with `--vault-id`, and how to use encrypted variables in playbooks/roles. This material suits readers who already know YAML syntax and basic `ansible-playbook` usage.

> **Protection scope:** Vault protects encrypted contents in the file. When a playbook uses a secret, the content may appear in memory, rendered templates, command parameters, logs, or files on managed machines if tasks are poorly designed. Vault does not automatically replace authorization, `no_log`, file permissions, or secret management systems.

## 2. Two Encryption Forms and Data Lifecycle

Ansible supports **whole-file** encryption and **single YAML value** encryption. They use the same Vault mechanism but fit different scenarios.

| Form | Content in Git | Common Operations | When to Choose |
| --- | --- | --- | --- |
| Whole-file encryption | The entire file body is ciphertext; variable names inside cannot be read without decryption. | `create`, `view`, `edit`, `encrypt`, `rekey`. | One file holds multiple passwords/tokens, or the entire secret structure must be hidden. |
| Single-value encryption | YAML remains readable for variable names and non-sensitive values; the secret value has a `!vault` tag. | `encrypt_string`, then insert the value into YAML. | Configuration where most public content should be reviewable while a few variables are hidden. |

Example of a **fully encrypted file** on disk:

```text
$ANSIBLE_VAULT;1.2;AES256;dev
376161353166... (ciphertext truncated for illustration)
```

This is a format illustration only, not a valid Vault file to execute. The first line is a header containing format/algorithm details and optionally a *vault ID label* like `dev`; variable names and secret values reside inside the encrypted portion. The `dev` label is visible, **is not a password**, and **does not automatically force Ansible to use only that label's key** in every configuration.

Typical workflow:

```mermaid
flowchart TD
    A["Author secret YAML in Vault editor"] --> B["Ansible Vault encrypts and saves file"]
    B --> C["Commit ciphertext file to repository"]
    C --> D["Supply Vault password to ansible-playbook"]
    D --> E["Ansible decrypts variables when used"]
    E --> F["Task configures hosts using variables"]
    F --> G["Control logs and output file permissions"]
```

Vault passwords must be kept **outside the repository**. Encrypting files allows secret data to be stored as ciphertext in Git, but it does not mean every repository user should be given the decryption password.

## 3. Preparing the Environment and Lab Structure

You need Ansible on the control node (controller), a terminal, a text editor, and write permissions in the lab directory. Vault `create`/`view`/`edit` operations happen on the **controller**; you do not need SSH access to another machine just to encrypt a file.

Verify command availability:

```bash
ansible --version
ansible-vault --help
```

Use an example layout:

```text
vault-lab/
├── inventory.ini
├── site.yml
└── group_vars/
    └── all/
        ├── main.yml        # Non-sensitive variables
        └── vault.yml       # File to be fully encrypted
```

Create directories on a Linux/macOS shell:

```bash
mkdir -p vault-lab/group_vars/all
cd vault-lab
```

In this lesson, variable names and example values are **simulated**. Do not use real passwords in screenshots, shell history, shared exercises, or examples sent to others. If using a shared environment, verify directory permissions on the controller.

## 4. `ansible-vault create`: Creating an Encrypted File from the Start

From the `vault-lab` directory, run:

```bash
ansible-vault create --vault-id dev@prompt group_vars/all/vault.yml
```

Meaning:

- `create` requests creating a new file, opens an editor for input, and saves it encrypted.
- `--vault-id dev@prompt` sets the Vault label to `dev` and asks the operator to enter a password interactively. For a new Vault, Ansible typically asks to enter and confirm the password.
- `group_vars/all/vault.yml` is the target file to create; parent directories must already exist.

In the opened editor, enter **plain YAML while authoring**:

```yaml
---
vault_demo_api_token: "LAB_TOKEN_REPLACE_ME"
vault_demo_db_password: "LAB_PASSWORD_REPLACE_ME"
```

Save and exit the editor. Ansible Vault writes `vault.yml` as ciphertext. There is no separate `ansible-vault encrypt` step after `create`.

You can inspect the **header** on disk without exposing secrets:

```bash
head -n 1 group_vars/all/vault.yml
```

With formats supporting vault ID labels, the header looks similar to `$ANSIBLE_VAULT;1.2;AES256;dev`. Do not directly edit the header or ciphertext with a normal editor: any manual modification can render the file undecryptable.

**Note:** If the target file already has data, do not use `create` to overwrite it. Check the file status first and use `edit` if it is already encrypted. For a YAML file **currently in plaintext**, use `encrypt` (section 8) after ensuring no plaintext copies remain in Git or unprotected backups.

## 5. `ansible-vault view`: Viewing Contents Without Writing a Plaintext File

To inspect variable names or encrypted contents:

```bash
ansible-vault view --vault-id dev@prompt group_vars/all/vault.yml
```

After entering the right password, Ansible prints the decrypted YAML content to **standard output**. The original file stays encrypted on disk. This is a read-only operation, useful for verifying values without modifying data.

`view` is safer than decrypting a file directly into the project directory, but secret content **has appeared in the terminal**. Users with terminal read access, session recorders, log collectors, or terminal scrollback history may see it. In CI/CD or shared machines, avoid using `view` if output is automatically captured.

To distinguish the cases:

| Command | Where does plaintext appear? | Original Vault file after command |
| --- | --- | --- |
| `ansible-vault view` | Terminal output | Remains encrypted. |
| `ansible-vault edit` | Inside temporary editor session | Re-encrypted after saving and exiting cleanly. |
| `ansible-vault decrypt` | On disk as a plaintext file | No longer encrypted at the decryption target. |

Do not redirect `view` output into log files, do not paste contents into issues/PRs, and do not use `debug: var=...` to prove a secret variable was loaded.

## 6. `ansible-vault edit`: Editing and Re-Encrypting

When you need to update a key, add a token, or modify YAML content, run:

```bash
ansible-vault edit --vault-id dev@prompt group_vars/all/vault.yml
```

Ansible asks for the password, decrypts the content to open in the editor, and handles saving the encrypted file again once the editing session completes successfully. You edit YAML **inside the editor** like a normal file, for example adding:

```yaml
---
vault_demo_api_token: "LAB_TOKEN_ROTATED"
vault_demo_db_password: "LAB_PASSWORD_REPLACE_ME"
vault_demo_service_key: "LAB_SERVICE_KEY_REPLACE_ME"
```

Exit the editor cleanly after saving. You can then run `ansible-vault view` again to verify, or run a playbook with the Vault password to verify syntax and variable loading.

Key points to understand:

1. **Edit modifies content, not Vault key rotation.** Changing an API/database password inside YAML differs from changing the password used to encrypt the Vault file. To change the encryption password, use `rekey`.
2. **YAML must remain valid after decryption.** Vault protects the content bytes; it does not automatically detect YAML syntax errors or variable naming mistakes.
3. **Editors can create temp, swap, or backup files.** Editor configuration and temp directories must be secured, especially on shared machines. Do not intentionally save plaintext copies next to the repository.
4. **Do not manually edit ciphertext.** To change data, use `edit`; to change the encryption password, use `rekey`.

You can choose the editor via the `EDITOR` environment variable in an appropriate shell. For example on Linux:

```bash
EDITOR=vim ansible-vault edit --vault-id dev@prompt group_vars/all/vault.yml
```

This example assumes `vim` is installed. In an organization, choose an editor configured to handle temp files according to secret-protection policies.

## 7. Using Vault Files in Inventories and Playbooks

After creating `group_vars/all/vault.yml`, you can use encrypted variables like normal Ansible variables. Ansible automatically loads valid variable files inside `group_vars/all/` and decrypts the data when you provide the appropriate password.

`inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

`group_vars/all/main.yml` holds shareable variables and secret references:

```yaml
---
demo_environment: lab
demo_api_endpoint: "https://example.invalid/api"
demo_api_token: "{{ vault_demo_api_token }}"
```

`group_vars/all/vault.yml` created with `create` contains:

```yaml
# CONTENT VISIBLE ONLY WHEN DECRYPTED; the actual file on disk is ciphertext.
---
vault_demo_api_token: "LAB_TOKEN_REPLACE_ME"
vault_demo_db_password: "LAB_PASSWORD_REPLACE_ME"
```

`site.yml` only confirms Ansible loaded the variable, **without printing the secret value**:

```yaml
---
- name: Verify an encrypted variable file is usable
  hosts: lab
  gather_facts: false

  tasks:
    - name: Check secret variable exists and is non-empty
      ansible.builtin.assert:
        that:
          - demo_api_token is defined
          - demo_api_token | length > 0
        quiet: true
      no_log: true

    - name: Report variable check completed
      ansible.builtin.debug:
        msg: "Checked secret variable for {{ inventory_hostname }}; value is not displayed."
```

Validate and run:

```bash
ansible-playbook -i inventory.ini site.yml --vault-id dev@prompt --syntax-check
ansible-playbook -i inventory.ini site.yml --vault-id dev@prompt
```

On the second run, Ansible prompts for the Vault password if needed, decrypts the variables when loading data, and uses them for tasks. You do not need to call `ansible-vault decrypt` beforehand. `no_log: true` on tasks using secrets helps limit leaks in normal logs; remember to avoid printing values in other tasks as well.

This sample uses `localhost`, so it does not modify infrastructure. When moving to a multi-machine inventory, `group_vars/all` applies to hosts within the corresponding inventory/play scope; Ansible continues to follow variable precedence if the same variable name appears across multiple sources.

## 8. Distinguishing `create`, `view`, and `edit` from Other Commands

| Command | Purpose | Effect on Source File |
| --- | --- | --- |
| `create` | Create a new encrypted file after entering content via editor. | Creates a new ciphertext file. |
| `view` | Read a Vault file and display plaintext in terminal. | Does not modify the file. |
| `edit` | Modify encrypted content using an editor. | Saves ciphertext back after successful edit. |
| `encrypt` | Encrypt an existing plaintext file. | Replaces file content with ciphertext by default. |
| `decrypt` | Decrypt a Vault file into plaintext. | Replaces file content with plaintext by default; storage must be controlled. |
| `rekey` | Change the password/key used for encryption. | Rewrites ciphertext with the new key. |
| `encrypt_string` | Encrypt a single value to insert into YAML as `!vault`. | Produces output for use in YAML; does not create a whole Vault file like `create`. |

Example converting a **currently plaintext file** into a Vault file:

```bash
ansible-vault encrypt --vault-id dev@prompt group_vars/all/legacy_secrets.yml
```

Example decrypting in place (only when there is a clear reason and the path is controlled):

```bash
ansible-vault decrypt --vault-id dev@prompt group_vars/all/legacy_secrets.yml
```

The `decrypt` command turns the source file into **plaintext** and risks accidental commit. For viewing or editing, prefer `view` and `edit`. If the file ever existed as plaintext in earlier commits, encrypting the current version **does not remove the secret from Git history**; treat that secret as exposed and rotate the corresponding credentials.

If you only want to encrypt a single value, you can use an interactive command to avoid placing the secret in shell arguments:

```bash
ansible-vault encrypt_string --vault-id dev@prompt --stdin-name vault_demo_api_token
```

After entering the Vault password if prompted, enter the sample value via stdin and end with EOF (`Ctrl+D` on Linux/macOS terminals). The output is a YAML snippet containing `!vault` and ciphertext, which can be placed in a file that is not whole-file encrypted. Do not pass real tokens directly as command-line arguments because some shells, process monitors, or command histories can record that string.

## 9. Managing Passwords with `--vault-id`

`--vault-id` specifies a password source and can include a label to organize multiple secret sets. For this lab:

```bash
ansible-vault view --vault-id dev@prompt group_vars/all/vault.yml
ansible-playbook -i inventory.ini site.yml --vault-id dev@prompt
```

`dev` is the label, and `@prompt` asks for interactive password entry. For simple setups without labels, commands also support `--ask-vault-pass`:

```bash
ansible-vault view --ask-vault-pass group_vars/all/vault.yml
ansible-playbook -i inventory.ini site.yml --ask-vault-pass
```

In automation environments, you can point to a password file or a program providing the password:

```bash
ansible-playbook -i inventory.ini site.yml --vault-password-file /secure/path/vault-pass.txt
```

The path above is illustrative only; do not create this file in the lab. If an organization chooses this approach, the password file/script must have restricted permissions and live **outside the repository**; CI should fetch passwords from a managed secret store. Do not put Vault passwords in a committed `ansible.cfg`, environment variables that may be logged, or public command arguments.

When managing multiple environments, different labels can be used:

```bash
# Example two Vault files created with two separate passwords.
ansible-vault create --vault-id staging@prompt group_vars/all/staging_vault.yml
ansible-vault create --vault-id production@prompt group_vars/all/production_vault.yml
```

Only place both files in the same inventory if that is an intentional design: `group_vars/all` can load both files for the same play. A more common organization is separating environment inventories (`inventories/staging`, `inventories/production`) and placing secrets per environment or host group. When both file types must be opened in a single run, multiple `--vault-id` options can be passed:

```bash
ansible-playbook -i inventory.ini site.yml --vault-id staging@prompt --vault-id production@prompt
```

Ansible usually tries secrets whose label matches the header first, though it may try other secrets depending on configuration. Thus **labels do not replace access separation**; use separate keys, key-source permissions, and appropriate settings if strict label matching is needed.

## 10. Changing a Secret Value Differs from Changing the Vault Password

These two activities are often confused:

**Case A — Changing an API token inside the file:** the service provider issues a new token; you use `ansible-vault edit`, replace `vault_demo_api_token`, save, and run the playbook to apply the new token. The password opening the Vault does not change.

**Case B — Changing the Vault encryption password:** you need to revoke access for someone who knew the old password or enforce a key-rotation policy; use `ansible-vault rekey`:

```bash
ansible-vault rekey --vault-id dev@prompt --new-vault-id dev@prompt group_vars/all/vault.yml
```

The command prompts for the old and new key details via their respective prompts, then re-encrypts the file with the new key. The example keeps the `dev` label; to change the label, specify a new label in `--new-vault-id` and update playbook execution configs accordingly. After rekeying, someone who only knows the old password cannot decrypt the new version **without an old ciphertext copy**. However, the old password can still decrypt previous file versions in Git history, so assess whether the secrets inside the file also need revocation/rotation.

After rekeying, test the new file with the new password and verify the playbook still works. Do not send old/new passwords via chat, PR comments, or pipeline logs.

## 11. Using Secrets Safely When Rendering Templates and Running Roles

In multi-machine environments, Vault is commonly combined with roles and Jinja2. A role can put public defaults in `defaults/main.yml`, while actual secrets live in the inventory's Vault file. For example, a role receives `demo_api_token` supplied by the inventory and uses it in a service configuration template.

Role task:

```yaml
- name: Create configuration file containing token on target machine
  ansible.builtin.template:
    src: client.conf.j2
    dest: /etc/example-client/client.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
```

Template `templates/client.conf.j2`:

```jinja2
api_endpoint = {{ demo_api_endpoint }}
api_token = {{ demo_api_token }}
```

This example assumes `/etc/example-client/` already exists and the task account has sufficient permissions; only run on a lab machine with the corresponding application. When `template` renders, the token appears in the destination file on the managed machine. `mode: "0600"` restricts file read permissions; `no_log: true` avoids showing secret data in standard task/diff logs. If the config needs character escaping or specific formatting, handle application syntax properly before deployment.

Operational rules:

1. Do not use `debug: var=demo_api_token`, `echo`, or `command` containing secrets in command-line arguments.
2. Only place `no_log: true` on tasks that risk exposing secrets; do not turn it into a way to hide every configuration error across the entire play.
3. Set appropriate output file permissions (`0600` for owner-only readable files) and consider permissions of the parent directory.
4. Run `--syntax-check`, `--check`, and `--diff` in a test environment; if configuration data contains secrets, `no_log` must be applied from task design onward.
5. Never assume a secret is protected once it leaves Vault: applications, containers, generated files, server-side logs, and monitoring systems each have their own protection policies.

## 12. Common Errors When Creating, Viewing, and Editing Vault Files

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `view`/`edit` cannot decrypt | Wrong password, wrong vault ID selected, or key source unavailable. | Check the label in the header and select the right password source; do not try overwriting or deleting the file. |
| Ansible reports no suitable vault secret found | Ran playbook/syntax check without providing a password. | Add `--vault-id ...@prompt`, `--ask-vault-pass`, or an authorized key-provisioning mechanism. |
| `create` cannot write file | Parent directory does not exist or lacks write permission. | Create the directory, verify permissions, and retry; avoid overwriting existing files. |
| Playbook reports YAML error after `edit` | Indentation error, missing quotes, duplicate variable names, or malformed structure. | Re-open with `edit` and fix YAML; run `ansible-playbook --syntax-check` with the Vault password. |
| Normal editor only shows `$ANSIBLE_VAULT...` | Encrypted file opened as plaintext. | Use `ansible-vault view` or `ansible-vault edit`; do not edit ciphertext manually. |
| `group_vars` fails to load variable | File placed in wrong directory, wrong inventory/playbook path, or mismatched variable name. | Check `group_vars/all/` location, `.yml` extension, inventory, and variable precedence. |
| Secret appears in logs despite Vault encryption | `debug` task, template diff, or error message prints decrypted value. | Remove sensitive debugging, apply `no_log` on appropriate tasks, and audit logs/artifacts. |
| Plaintext file appears after trying `decrypt` | `decrypt` decrypts the file on disk rather than just displaying it. | Move/delete the plaintext copy securely per organization policy; re-encrypt when needed and inspect Git history. |
| Vault password changed, yet CI playbook still fails | Pipeline still uses the old password/key. | Update the key source in the secret store and run controlled verification. |
| Vault file secured, yet old accounts can still use the secret | Only `rekey` was run on the file without rotating the real API token/password, or old ciphertext copies remain. | Revoke/rotate the underlying credentials and check access to source repositories and backups. |

## 13. Safe Workflow for Operations Teams

To integrate Vault files into a controlled review and deployment workflow:

1. **Define secret scope:** separate public configuration from passwords/tokens; split files by inventory/environment or access group when appropriate.
2. **Create files with `create`:** pick clear variable names like `vault_database_password`, supply passwords via a separate channel, and save ciphertext.
3. **Verify no plaintext exposure:** inspect repository contents staged for commit; confirm Vault files have valid headers and no `.bak`, `.swp`, `.orig`, decrypted output, or secrets exist in other commits.
4. **Use via variable names in playbooks:** map Vault variables to configurations/roles with Jinja2; never print secret values directly.
5. **Validate before running:** use `--syntax-check`, accurately scoped inventory, and `--check --diff` where suitable; every step requires the Vault password if encrypted files must be loaded.
6. **When changing secrets:** `edit` to update content, `rekey` to change the encryption key; sync CI key sources and review older versions.
7. **Respond to leaks:** revoke the original token/password at the secret-issuing system rather than merely re-encrypting the file or cleaning the working tree.

Ansible Vault is well suited for keeping file-based secrets alongside infrastructure code in a controlled manner, though organizations needing auditing, temporary access grants, or automatic key rotation may need to pair it with a secret manager. `Vault` is one data-protection layer, not a complete secret management system.

## 14. Hands-On Practice Exercises

### Exercise 1 — Create and View an Encrypted File

Create the lab directory from section 3 and run `ansible-vault create --vault-id dev@prompt group_vars/all/vault.yml`. Enter two simulated variables and close the editor. Verify the file on disk has a Vault header, then run `ansible-vault view --vault-id dev@prompt ...` to confirm values appear upon decryption. Answer: is the original file changed to plaintext after `view`?

### Exercise 2 — Edit Contents Without Changing the Key

Use `ansible-vault edit` to change `vault_demo_api_token` from test value A to B; add `vault_demo_service_key`. Re-run `view` and compare. Explain why this operation does not change the Vault password.

### Exercise 3 — Load Vault into a Playbook

Complete `inventory.ini`, `group_vars/all/main.yml`, and `site.yml` as in section 7. Run `--syntax-check`, then `ansible-playbook` with `--vault-id dev@prompt`. Try running without supplying a password to observe the error message, then restore the working command. Do not add `debug` printing the token to verify.

### Exercise 4 — Distinguish encrypt and rekey

Create a YAML file containing **dummy data only**, then use `ansible-vault encrypt` to turn it into ciphertext. On another test file, use `rekey` to change the Vault password. Compare: which change affects the inner variable values, and which affects only the password used to open the file?

### Knowledge Check Questions

1. Why should you use `ansible-vault edit` instead of `ansible-vault decrypt` to update a Vault file?
2. What does `--vault-id dev@prompt` specify? Does the `dev` label guarantee that access belongs solely to the development environment?
3. If `group_vars/all/vault.yml` is already encrypted, does `ansible-playbook` need to decrypt the file to disk before running?
4. When a task uses a secret to render a template, does Vault still protect the resulting file on the managed host? What additional measures do you need to design?
5. What is the difference between changing an API token in the file (`edit`) and changing the password used to encrypt the file (`rekey`)?

## 15. References

- [Ansible Community Documentation — Ansible Vault](https://docs.ansible.com/ansible/latest/vault_guide/vault.html): introduction to encryptable content types and protection scope.
- [Ansible Community Documentation — Encrypting content with Ansible Vault](https://docs.ansible.com/ansible/latest/vault_guide/vault_encrypting_content.html): `create`, `view`, `edit`, `encrypt`, `decrypt`, `encrypt_string`, and `rekey`.
- [Ansible Community Documentation — Using encrypted variables and files](https://docs.ansible.com/ansible/latest/vault_guide/vault_using_encrypted_content.html): how to use encrypted secrets in playbooks.
- [Ansible Community Documentation — Managing Vault passwords](https://docs.ansible.com/ansible/latest/vault_guide/vault_managing_passwords.html): `--vault-id`, password files, multiple vault IDs, and key management.
- [Ansible Community Documentation — `ansible-vault` CLI](https://docs.ansible.com/ansible/latest/cli/ansible-vault.html): command parameter syntax.

**Remember:** `create` creates an encrypted file, `view` inspects content without altering the source file, and `edit` updates content and re-encrypts it. Supply passwords through secure channels, use Vault directly in playbooks, control where decrypted values can appear, and clearly distinguish editing secrets from rotating Vault keys.

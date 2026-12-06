# Encrypting Entire Files or Individual Values with encrypt_string

When managing multiple machines with Ansible, playbooks often require database passwords, API tokens, service access keys, or parameters containing sensitive information. If these values are written directly into **inventory**, **group_vars**, **host_vars**, or **roles**, anyone with read access to the source repository can obtain the secrets even without server access. **Ansible Vault** allows encrypting data stored alongside configurations and decrypting it when Ansible executes with a valid password or key source.

There are two common ways to organize encrypted data:

- **Encrypting an entire file** with **ansible-vault encrypt**: suitable when most of a file's contents are sensitive or when you want to hide the entire structure of the file.
- **Encrypting a single value** with **ansible-vault encrypt_string**: suitable when only a few secret fields need encryption, while variable names and regular configuration still need to be easy to read, review, and edit.

This lesson belongs to the **Ansible Vault** chapter of the infrastructure configuration management with Ansible module. The examples combine Vault with inventories, YAML/Jinja2 variables, playbooks, roles, pre-run checks, and consistent multi-machine operations.

> **Protection scope:** Vault encrypts contents *at rest* in files or repositories. When a playbook runs, Ansible must decrypt values to use them. Vault does not automatically mask secrets in logs, module results, destination files, environment variables, or output from other commands.

## 1. Which Encryption Approach Should You Choose?

| Criterion | Whole-File Encryption | Single-Value Encryption with encrypt_string |
| --- | --- | --- |
| Main command | **ansible-vault encrypt path/to/file.yml** | **ansible-vault encrypt_string --name var_name** or **--stdin-name var_name** |
| Result | A file containing encrypted data, starting with a Vault header | A YAML key-value pair with a **!vault** tag and a ciphertext block |
| Visibility during review | Variable names and internal YAML structure are hidden | Variable names, unencrypted fields, and secret locations remain visible |
| Best suited for | Dedicated secrets files, credential bundles, mostly sensitive data | `group_vars`/`host_vars` files containing both public config and a few secrets |
| Usage in playbooks | Ansible reads and decrypts the file when loaded via Vault-aware mechanisms | Ansible decrypts the **!vault** scalar when the value is used |
| Maintenance | Typically managed with **ansible-vault edit/view/rekey** | Edit regular fields as YAML; when changing a secret, regenerate the **!vault** block |
| Risks to control | Easy to obscure all content changes in Git diffs | Secrets may be exposed in unencrypted YAML parts or comments |

Neither option is inherently “more secure” in every situation. The decision depends on sensitive data boundaries, how the team reviews changes, the number of variables, key management workflows, and operational needs.

## 2. Preparing the Example Model

Suppose you need to deploy configuration for the **app** host group. The application has a database password named **vault_app_db_password**. The project directory tree might look like this:

~~~text
ansible-project/
├── inventory.ini
├── site.yml
├── templates/
│   └── app.conf.j2
└── group_vars/
    └── prod/
        └── vault.yml
~~~

Illustrative inventory:

~~~ini
[prod:children]
app

[app]
app01 ansible_host=192.0.2.21 ansible_user=deploy
app02 ansible_host=192.0.2.22 ansible_user=deploy
~~~

The **192.0.2.x** addresses are for documentation only; replace them with real connection details. In this example, **app** is a child group of **prod**, so hosts in **app** also belong to **prod**. Ansible can automatically locate valid files in **group_vars/prod/** when the inventory and playbook follow the right directory layout.

The example uses the **vault_** variable prefix to distinguish secret data from regular configuration; this is a naming convention, **not a security mechanism**. Keep variable names consistent across Vault files, playbooks, and roles that consume those values.

### Two Distinct Password Components

- **Vault password**: allows Ansible to decrypt ciphertext; it is not the application login password.
- **Application/database password**: the actual secret content that is encrypted and passed to tasks/modules when needed.

If the Vault password is exposed alongside the ciphertext file, the data inside is at risk of decryption. Both encrypted files, repository access permissions, and key provisioning sources must be protected.

## 3. Approach 1: Encrypting an Entire YAML File with ansible-vault encrypt

Suppose you initially create **group_vars/prod/vault.yml**:

~~~yaml
# group_vars/prod/vault.yml — temporary use only before encryption
---
vault_app_db_password: "DEMO_ONLY_REPLACE_ME"
vault_app_api_token: "DEMO_TOKEN_ONLY"
~~~

These are dummy values for learning. In real work, do not commit files containing unencrypted passwords and avoid leaving plaintext in backups, terminal history, or sync tools.

From the project directory, run:

~~~bash
ansible-vault encrypt group_vars/prod/vault.yml --vault-id prod@prompt
~~~

The command prompts for a Vault password from the terminal and **overwrites the file contents with the encrypted version**. After encryption, the file is no longer directly readable YAML; the top of the file will look similar to:

~~~text
$ANSIBLE_VAULT;1.2;AES256;prod
<lines of ciphertext generated by Ansible Vault>
~~~

The line in angle brackets is an illustrative placeholder, **not valid ciphertext**. Do not copy this example in place of actual command output.

**--vault-id prod@prompt** requests an interactive password source and attaches the Vault identifier **prod** to the encrypted data. When using this identifier, the Vault format version written in the header can include the **prod** label. The identifier is a label to assist with key selection, **not an independent authorization boundary**: possessing the decryption password is what determines read access to the data.

### Checking, Viewing, and Editing Encrypted Files

~~~bash
# View plaintext in the terminal without writing a decrypted file to disk
ansible-vault view group_vars/prod/vault.yml --vault-id prod@prompt

# Open an editor via Ansible Vault and save back in encrypted form
ansible-vault edit group_vars/prod/vault.yml --vault-id prod@prompt
~~~

**view** prints decrypted content to the screen: screen sharing, session recording, and terminal logs can all expose the values. **edit** creates a temporary plaintext editing environment during modification; pay attention to the editor, temporary directories, swap files, backups, and permissions on the control node.

When you want to stop encrypting a file, **ansible-vault decrypt** writes plaintext back to the file. That is a sensitive change, so only use it in a controlled workflow; for routine reading, prefer **view** or **edit**.

### Using the Encrypted File in a Playbook

~~~yaml
# site.yml
---
- name: Configure application on the app group
  hosts: app
  become: true
  gather_facts: false

  vars_files:
    - group_vars/prod/vault.yml

  tasks:
    - name: Create configuration directory
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: root
        mode: '0700'

    - name: Deploy application configuration
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/example-app/app.conf
        owner: root
        group: root
        mode: '0600'
      no_log: true
~~~

Illustrative template:

~~~jinja2
# templates/app.conf.j2
db_password={{ vault_app_db_password }}
~~~

Run the playbook and supply the Vault key:

~~~bash
ansible-playbook -i inventory.ini site.yml \
  --vault-id prod@prompt \
  --limit app01
~~~

**vars_files** ensures the secret file is loaded from the illustrated path. If relying on automatic loading of **group_vars/prod/**, adding **vars_files** is not strictly necessary, though you should choose one clear organizational pattern and avoid defining the same variable name across multiple sources.

**no_log: true** restricts Ansible from displaying data for the configuration deployment task. **mode: '0600'** protects the configuration file on the managed node at the file-permission level. However, the destination file contains the password **in plaintext** because the application needs to read it; control OS permissions, backups, access policies, and the secret's lifecycle.

## 4. Approach 2: Encrypting a Scalar with ansible-vault encrypt_string

In practice, a `group_vars` file can contain plenty of non-sensitive configuration:

~~~yaml
---
app_port: 8080
app_environment: production
app_log_level: info
# Only the password needs encryption.
~~~

Instead of encrypting the entire file, you can create a YAML value using the **!vault** tag. The **ansible-vault encrypt_string** command accepts string input and can print a YAML key-value pair ready to paste into the configuration file.

### 4.1. Dummy Value Example Entered Directly

~~~bash
ansible-vault encrypt_string \
  --vault-id prod@prompt \
  --name vault_app_db_password \
  'DEMO_ONLY_NOT_A_SECRET'
~~~

The value **DEMO_ONLY_NOT_A_SECRET** is dummy data. **Do not pass real passwords directly in command-line arguments**, as they can appear in shell history, process listings, command-capture logs, or monitoring tools.

The output will have a **structure** similar to:

~~~yaml
vault_app_db_password: !vault |
          $ANSIBLE_VAULT;1.2;AES256;prod
          <tool-generated-ciphertext>
~~~

This is only a structural diagram and **cannot be executed** because the placeholder is not real ciphertext. When practicing, use the **exact real output** generated by the command, including YAML indentation and ciphertext lines.

### 4.2. Avoiding Secrets in Command History

In a Bash shell, you can read a secret with masked input and pipe it directly via stdin:

~~~bash
read -r -s -p "Enter application secret: " APP_SECRET
printf '\n'
printf '%s' "$APP_SECRET" | ansible-vault encrypt_string \
  --vault-id prod@prompt \
  --stdin-name vault_app_db_password
unset APP_SECRET
~~~

Explanation:

- **read -r -s** reads the secret from the terminal without echoing characters.
- **printf '%s'** sends the exact string without automatically appending a trailing newline. Using **echo** can add a newline, affecting passwords/tokens.
- **--stdin-name vault_app_db_password** reads the string from stdin and names the YAML key in the output.
- **unset APP_SECRET** removes the shell variable after use; it does not guarantee erasing all copies from OS memory.

This input method reduces the risk of exposing secrets via command arguments, though it does not turn a regular shell into an absolute secret vault. On CI, use a managed secret source and pass it to the encryption step via the platform's secure mechanism.

An interactive variant is:

~~~bash
ansible-vault encrypt_string --vault-id prod@prompt \
  --stdin-name vault_app_db_password
~~~

Here the command reads from stdin until EOF. How EOF is sent depends on the shell/terminal (on Unix, usually **Ctrl+D**). Note that typing directly may echo characters to the terminal if the terminal is not set to hidden mode.

### 4.3. Pasting Ciphertext into YAML While Keeping Public Configuration Readable

After running **encrypt_string**, paste the real output into **group_vars/prod/main.yml**:

~~~yaml
---
app_port: 8080
app_environment: production

# Paste the full key-value pair generated by encrypt_string here:
# vault_app_db_password: !vault |
#           $ANSIBLE_VAULT;1.2;AES256;prod
#           ...actual ciphertext...
~~~

In the example above, lines starting with **#** are only comments illustrating placement. Replace them with the **actual value generated by the command**; a file containing only comments will not define the **vault_app_db_password** variable.

After pasting, the file remains readable YAML:

- **app_port** and **app_environment** are in plaintext.
- **vault_app_db_password** is a scalar tagged with **!vault**.
- The ciphertext is placed inside a YAML block scalar starting with **|**.

Preserve the **!vault** tag, the **|** symbol, the indentation, and the ciphertext lines. Incorrect indentation can cause YAML parse errors or prevent Ansible from recognizing the ciphertext properly.

**Essential difference:** with **encrypt_string**, only the value portion is encrypted; the variable name **vault_app_db_password** remains visible in Git diffs. Do not place especially sensitive account names, real tokens, or other secrets in keys, comments, or unencrypted variables.

### 4.4. Using a !vault Variable in Tasks or Roles

When Ansible loads YAML containing **!vault** through a Vault-aware mechanism and receives the correct password, tasks can use the variable like any normal variable:

~~~yaml
---
- name: Use password from encrypted variable
  hosts: app
  become: true
  tasks:
    - name: Ensure configuration directory exists
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        mode: '0700'

    - name: Write credential for application
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/example-app/app.conf
        mode: '0600'
      no_log: true
~~~

If the file containing the **!vault** scalar is at **group_vars/prod/main.yml**, Ansible can automatically load that variable for hosts belonging to the **prod** group. The deployment task does not need to know whether the value was encrypted at the file level or scalar level; it simply references **vault_app_db_password**.

Run with the same Vault identifier:

~~~bash
ansible-playbook -i inventory.ini site.yml \
  --vault-id prod@prompt --limit app01
~~~

**Note:** using **group_vars/prod/main.yml** here is an *alternative* to encrypting the whole file in section 3. Do not define **vault_app_db_password** simultaneously in both files of the same group, because load order and precedence can cause one value to override the other. Choose a single definition location for each secret.

## 5. Vault ID, Key Sources, and Environment Scope

In a system with **dev**, **staging**, and **prod** environments, avoid sharing one Vault key across all sensitive data if access policy requires separation. You can assign labels and supply different password sources:

~~~bash
# Example encrypting a file belonging to the dev environment
ansible-vault encrypt group_vars/dev/vault.yml \
  --vault-id dev@prompt

# Example encrypting a file belonging to the prod environment
ansible-vault encrypt group_vars/prod/vault.yml \
  --vault-id prod@prompt
~~~

These paths are illustrative; they must exist and contain valid YAML before running the **encrypt** command.

When running a playbook that needs to read multiple secret groups, multiple Vault IDs can be supplied:

~~~bash
ansible-playbook -i inventory.ini site.yml \
  --vault-id dev@prompt \
  --vault-id prod@prompt
~~~

The **dev** and **prod** labels help Ansible prioritize matching key sources according to the Vault header and help operators understand which key source is being used. **Do not treat labels as a security isolation measure**: depending on configuration, Ansible may try available passwords to decrypt data. Real access control lies in **managing passwords separately and controlling which people/systems are permitted to receive them**.

Ansible also supports file or script key sources instead of always prompting interactively, for example **--vault-id prod@/path/to/vault-password-source**. The file/script containing or providing the key must have strict access permissions, never be committed to Git, and never leak into logs or CI artifacts. For automation, integrating an appropriate secret manager generally provides better provisioning, revocation, and access auditing.

### If a Key Is Forgotten or Access Is Unavailable

Vault **has no legitimate decryption mechanism without the appropriate key**. Do not work around this by putting the Vault password into a playbook. Lost keys must be handled according to the organization's backup and secret management policies; if key compromise is suspected, rotate the key and consider **rotating the underlying application credentials** that were protected.

## 6. When You Need to Edit, Rotate, or Change Organization

### Whole-File Encrypted Files

Use **view** for controlled inspection, and **edit** to modify and re-save encrypted. When changing the encryption key, use **ansible-vault rekey** with appropriate old and new key sources. Changing the Vault password (re-encrypting ciphertext) **does not automatically change database passwords or tokens inside**.

Do not edit ciphertext lines directly in a normal text editor because changing a single character can render the data undecryptable.

### Single Values Encrypted with encrypt_string

To rotate an application password:

1. Update the credential in the source service/secret manager following your procedure.
2. Re-run **ansible-vault encrypt_string** with the new value and appropriate Vault ID.
3. Replace the entire **!vault** block of the corresponding variable in YAML with the new output.
4. Validate YAML, deploy on a small scope, and verify the application picks up the new credential.
5. Revoke the old credential after confirming migration completion.

If you only edit fields like **app_port** or **app_environment**, there is no need to regenerate the ciphertext for **vault_app_db_password**. This is a major advantage of per-value encryption when non-sensitive configuration is reviewed frequently.

### Reviewing Changes via Git

With whole-file Vault files, Git usually only shows changed ciphertext; secret values cannot be reviewed like a normal YAML diff. With **!vault**, changes to public variables can still be reviewed independently, while ciphertext changes do not reveal inner contents. A dedicated secret review process is required (who changed it, why, version, confirmation that the application rotated the key), without asking for plaintext in pull requests.

If a secret **was ever committed in plaintext**, encrypting the current file **does not remove the plaintext from Git history** or synced copies. That secret must be treated as potentially exposed; rotate the credential and handle history/copies per appropriate incident response procedures.

## 7. Pre-Run Checks Before Applying Across Multiple Machines

Vault only handles decryption; it does not replace standard Ansible checks. For playbooks using Vault files, follow a scope-control workflow:

~~~bash
# Validate playbook together with the required key source
ansible-playbook -i inventory.ini site.yml \
  --vault-id prod@prompt --syntax-check

# Identify target hosts without deploying changes
ansible-playbook -i inventory.ini site.yml \
  --vault-id prod@prompt --limit app01 --list-hosts

# Dry-run on one host before actual execution
ansible-playbook -i inventory.ini site.yml \
  --vault-id prod@prompt --limit app01 --check

# After verifying scope, run against one host
ansible-playbook -i inventory.ini site.yml \
  --vault-id prod@prompt --limit app01
~~~

**--syntax-check** catches certain syntax/structural errors; it does not verify that the application can connect to the database. **--check** predicts changes when modules support it, but does not always fully simulate file creation or command steps. If combined with **--diff**, review whether configuration data contains secrets; **no_log: true** on sensitive tasks reduces information exposure, though secure logging configuration is still required.

Notes regarding roles and collections:

- Roles should only require **variable names** and document how to pass secrets in README; avoid hardcoding passwords/tokens in **defaults/main.yml**, templates, or code.
- When multiple hosts share group variables, **group_vars** ensures consistent application. If each host uses its own credential, consider **host_vars** or a secret manager capable of fetching per-host secrets.
- If a playbook uses **--tags** or **--skip-tags**, tasks handling secrets are still affected by tag filtering; encryption does not make a task run automatically.
- Vault's role ends at protecting stored data and supplying valid plaintext to Ansible. Permissions on destination files, backup history, secrets in processes, and network policies must still be managed separately.

## 8. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Ansible reports missing password to decrypt Vault data | Did not pass **--vault-id** or **--ask-vault-pass** appropriately | Pass the right key source for the loaded file. |
| Password source provided, but decryption fails | Wrong password, corrupted file, or mismatch with encrypted data | Verify Vault ID, password, key source, and file integrity. |
| YAML error immediately after pasting **encrypt_string** output | Missing **!vault**, wrong indentation, or truncated ciphertext lines | Paste the full command output and check YAML structure. |
| Variable undefined when task runs | File placed in wrong **group_vars/host_vars**, wrong group name, or omitted from **vars_files** | Check inventory, variable path, and reference name in playbook. |
| Secret changed, yet application still uses old value | Multiple variable sources share the same name or service has not reloaded config | Check variable precedence, handlers, and reload/restart mechanisms. |
| Ciphertext labeled **prod** still decrypts using a key from another source | Vault ID is mainly a hint for key selection | Separate actual keys and control distribution permissions rather than relying on labels. |
| Logs/diffs display password after deployment | Vault does not automatically hide plaintext after decryption | Use **no_log**, restrict logged information, and protect destination files. |
| Password still found in Git history | Secret was committed before encryption | Rotate the credential and handle traces per security procedures. |
| Password has unintended trailing newline | Used **echo** or stdin input included a newline | Pay attention to input bytes; **printf '%s'** avoids adding a trailing newline. |

### Why You Should Not Verify Using Debug

The following task can expose decrypted values in playbook output:

~~~yaml
# DO NOT use with real credentials:
- name: Print secret to log
  ansible.builtin.debug:
    var: vault_app_db_password
~~~

To verify a secret was loaded, check the **outcome of an operation using the secret** (for instance, successful service authentication) via a task with **no_log** or a postcondition check that does not print the secret. Logging a secret for “quick debugging” negates the at-rest protection benefit of Vault.

## 9. Hands-On Exercises

### Exercise 1 — Choosing Encryption Scope

A team has a YAML file containing **http_port**, **log_level**, **database_password**, and **api_token**. Choose between whole-file encryption and **encrypt_string** for two scenarios: the team frequently reviews ports/log levels; or the entire file is a credential bundle where field names need no review. Explain the Git diff readability trade-offs.

### Exercise 2 — Creating and Using a Vault File

Create a test project with a localhost inventory and a **vars/secrets.yml** file containing a **dummy value**. Encrypt the file using **ansible-vault encrypt**, load it via **vars_files**, and run a check task that does not print the value to logs. Verify what happens if the Vault ID parameter is omitted.

### Exercise 3 — Encrypting a Scalar

Use **encrypt_string --stdin-name** to create the variable **vault_service_token** from a dummy value. Paste the result into YAML alongside a regular variable **service_port**. Verify that the YAML remains readable and **service_port** is still visible in plaintext, while the token does not show plaintext.

### Exercise 4 — Spotting Secret Exposure Risks

Examine the following command:

~~~bash
ansible-vault encrypt_string --name api_token 'REAL_SECRET_SHOULD_NOT_BE_HERE'
~~~

Identify the channels that could expose the value and rewrite the workflow using stdin, prompt, or a CI secret-passing mechanism. Explain why output/logs must still be controlled after decryption.

### Exercise 5 — Operating Two Environments

Create **dev** and **prod** with separate Vault IDs. Design file locations, variable names, key sources, and run commands for one host per environment. State how to prevent unauthorized users from using the production key even if they can read the ciphertext in the repository.

## 10. Key Takeaways

- Use **ansible-vault encrypt** when you want to encrypt an entire file; use **ansible-vault encrypt_string** when you need to keep YAML readable and only encrypt specific scalars.
- With **encrypt_string**, preserve the **!vault |** output along with all ciphertext; with whole-file encryption, use **view/edit** to read or modify through Vault.
- Run playbooks with **--vault-id** or a corresponding password source so Ansible decrypts data before modules use it.
- Distinguish between the **Vault password** and **application credentials**; rotating the encryption key does not rotate credentials inside.
- Vault protects data at rest. You must still control **no_log**, destination file permissions, key management, Git history, CI, and secret distribution across multi-machine operations.

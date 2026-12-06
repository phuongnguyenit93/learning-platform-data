# Distinguishing Vault ID from Data Access Authorization

In infrastructure managed with Ansible, playbooks, inventories, roles, and collections often need sensitive information: database passwords, API tokens, connection keys, or certificates. **Ansible Vault** lets you encrypt variables or files to avoid storing those values in plaintext inside the repository. When there are multiple environments or multiple categories of secrets, the **Vault ID** option specifies a *label* associated with a decryption password source.

Essential point to grasp: **Vault ID is not an authorization mechanism (authorization/RBAC/ACL)**. A label like `dev`, `prod`, or `finance` does not authenticate user identity, does not decide who may read a file, and does not restrict which hosts can receive data. Real security depends on the encryption password, how password access is managed, and permissions across the repository, CI/CD system, control node, and target machines.

This lesson clarifies the security boundaries of Vault IDs, illustrates two environments (dev/prod), and guides consistent multi-machine operations without confusing password labels with access control policies.

## 1. Three Easily Confused Concepts: Vault ID, Vault Password, and Access Permissions

| Component | What Is It? | What Does It Do? | What Does It Not Do? |
| --- | --- | --- | --- |
| **Vault ID** (e.g., `prod`) | A public label attached to encrypted data and a password source. | Helps Ansible prioritize selecting the matching password when decrypting; helps operators identify the data's purpose. | Does not authenticate users, create roles or permissions, or decide who can know the password. |
| **Vault password** (*vault secret/password*) | The secret value used to encrypt and decrypt data. | Anyone who has the right password and the encrypted data can decrypt it using the appropriate tool. | Does not manage user identities or plaintext usage scope after decryption. |
| **Access authorization** | Policies and tools such as IAM, ACLs, Git permissions, CI/CD permissions, service accounts, and secret managers. | Controls who can fetch passwords, view files, trigger jobs, or deploy to specific environments. | Does not automatically encrypt content unless the system is configured to do so. |

These three layers typically work together, but **cannot replace one another**.

For example: a file encrypted with the `prod` label does not mean only members of the production team can decrypt it. If someone has both the file and the actual decryption password, the `prod` label does not stop them. Conversely, someone who only knows the string `prod` cannot decrypt anything without the password.

### The Label Sits Right in the Header

A file encrypted with Vault ID `dev` may start with:

```text
$ANSIBLE_VAULT;1.2;AES256;dev
```

This is only an **illustrative header line**, not complete Vault file content. It indicates the format, algorithm, and label. The string `dev` **is not a secret**; the label sits in readable text even without a password. The ciphertext following the header holds the encrypted contents.

If using `ansible-vault encrypt_string`, the encrypted data can reside in a YAML variable with a `!vault` tag; the label and password mechanisms carry the same meaning. When encrypting an entire file, the file's contents are protected; when encrypting individual variables, variable names and unencrypted fields remain visible.

## 2. How Does Vault ID Actually Work?

General syntax:

```text
--vault-id <label>@<source>
```

Where:

- `label` is an identifying label chosen by the operator, such as `dev` or `prod`.
- `source` is **where the Vault password comes from**: `prompt` for interactive entry, a password file path, or a program fetching the password from a secure source.
- `--vault-id` can be specified multiple times to supply multiple passwords.

Example:

```bash
# Prompt for the dev password interactively
ansible-vault view --vault-id dev@prompt inventories/dev/group_vars/all/vault.yml

# When a playbook requires both password sources
ansible-playbook -i inventory.yml site.yml \
  --vault-id dev@prompt \
  --vault-id prod@prompt
```

The second command only illustrates the syntax for supplying multiple password sources; `inventory.yml` and `site.yml` must exist in your project. Each `@prompt` can ask for its respective password. Supply only the secret sources that the run actually needs.

### Default Rule: Labels Are Hints, Not Mandatory Checks

When encountering encrypted data, by default Ansible:

1. Prioritizes trying the password whose Vault ID **matches the label** in the data.
2. If decryption fails, may try other supplied Vault passwords in source order.
3. Succeeds in decryption only when it encounters the **actually correct password**.

Therefore, **if the same password is used for `dev` and `prod`**, different labels still create no security boundary. Even with a mismatched label, a correct password can still decrypt under default behavior.

Conversely, Ansible **does not force files with the same label to be encrypted with the same password**. Two files with the `...;prod` header can still use two different passwords; operators must then track each file's separate password source. This is a common administrative mistake that causes confusion when one file decrypts successfully while another with the same label fails.

### Enabling Label Matching with vault_id_match

You can configure this in `ansible.cfg`:

```ini
[defaults]
vault_id_match = True
```

Equivalently, Ansible has the `ANSIBLE_VAULT_ID_MATCH` environment variable for this setting.

When enabled, Ansible only tries passwords whose **Vault ID matches the label attached to the data**. This improves consistency, prevents accidentally using the wrong password source, and can reduce unnecessary decryption attempts. The default value of `vault_id_match` is `False`.

However:

- `vault_id_match = True` **is still not an ACL or RBAC**: anyone with a valid password and permission to run the tool can decrypt the data through the appropriate mechanism, regardless of what label name you pick.
- This setting **does not force data with the same label to share a single password**.
- For legacy unlabeled data, test behavior and plan a migration strategy before enabling this project-wide.
- Anyone with permissions to modify configuration or invoke decryption tools directly is not access-restricted merely by an Ansible setting.

**Technical conclusion:** `vault_id_match` is a rule for **selecting password sources during decryption**, not a policy defining **who is allowed to decrypt**.

## 3. Comparing Behavior Through Concrete Scenarios

Suppose there are two genuinely **different** passwords, `K_dev` and `K_prod`, stored securely outside the repository. We use `dev` and `prod` as their respective labels.

| File / Header Label | Supplied Password | Default Behavior (`vault_id_match=False`) | With `vault_id_match=True` |
| --- | --- | --- | --- |
| dev file, `dev` label, encrypted with `K_dev` | `dev@` source returning `K_dev` | Decryption succeeds. | Decryption succeeds. |
| dev file, `dev` label, encrypted with `K_dev` | Only `prod@` source returning `K_prod` | Fails due to wrong password. | Fails due to label mismatch. |
| dev file, `dev` label, encrypted with `K_dev` | Only `prod@` source returning `K_dev` itself | **Can decrypt**, despite different label. | Does not try `prod`-labeled password for `dev`-labeled data. |
| dev file, `dev` label, encrypted with `K_dev` | `dev@` source returning a password other than `K_dev` | Fails unless another correct password exists. | Fails because the password for the matching label is wrong. |
| Two files both labeled `prod` but encrypted with two different passwords | Only one password for the `prod` label | Only the file encrypted with the supplied password decrypts. | Same; the label does not force two files to share a key. |

The table describes **how Ansible selects and tries password sources**, not an authorization system. Whether someone can obtain a password, read ciphertext files, or run code on the control node are security questions outside this table.

## 4. Practical Example: dev and prod Must Separate Both Passwords and Access Permissions

Suppose a system has two environments. The development team operates dev, while production is reserved for operations or production CI/CD. The goal is to manage an `app_api_token` variable without committing plaintext values to Git.

### Step 1. Organize Two Separate Inventories

Create directories in the Ansible project:

```bash
mkdir -p inventories/dev/group_vars/all
mkdir -p inventories/prod/group_vars/all
```

Target structure:

```text
ansible-project/
├── ansible.cfg
├── site.yml
└── inventories/
    ├── dev/
    │   ├── hosts.yml
    │   └── group_vars/
    │       └── all/
    │           └── vault.yml
    └── prod/
        ├── hosts.yml
        └── group_vars/
            └── all/
                └── vault.yml
```

**`inventories/dev/hosts.yml`**:

```yaml
---
all:
  children:
    app:
      hosts:
        dev01.example.internal:
          ansible_user: deploy
```

**`inventories/prod/hosts.yml`**:

```yaml
---
all:
  children:
    app:
      hosts:
        prod01.example.internal:
          ansible_user: deploy
```

The hostnames and accounts here are examples only; replace them with real machines you administer. `group_vars/all/vault.yml` is resolved relative to each inventory; two inventories allow different variable sets per environment. **Separating inventories helps manage host scope, but does not automatically grant or revoke decryption permissions.**

### Step 2. Create Two Vault Files Using Two Separate Passwords

```bash
ansible-vault create \
  --vault-id dev@prompt \
  inventories/dev/group_vars/all/vault.yml

ansible-vault create \
  --vault-id prod@prompt \
  inventories/prod/group_vars/all/vault.yml
```

The command opens an editor. **For illustration only**, the pre-save content of each file could be:

**In the dev file (content entered in editor before encryption):**

```yaml
---
app_api_token: "demo-token-dev-not-a-real-secret"
```

**In the prod file (content entered in editor before encryption):**

```yaml
---
app_api_token: "demo-token-prod-not-a-real-secret"
```

Set **two different Vault passwords** when prompted. After saving and exiting the editor, the files on disk will be encrypted. The tokens above are test strings only; **do not use them as real service secrets**.

Do not copy Vault passwords into `ansible.cfg` or `requirements.yml`. If automated setup is needed, use a dedicated password source with restricted permissions or an identity-authorized secret management system.

### Step 3. Reference the Variable Without Printing Values to Logs

**`site.yml`**:

```yaml
---
- name: Verify application secret configuration
  hosts: app
  gather_facts: false
  tasks:
    - name: Confirm token has been provided
      ansible.builtin.assert:
        that:
          - app_api_token is defined
          - (app_api_token | length) > 0
        quiet: true
      no_log: true
```

The task only verifies that the variable exists and is non-empty. `no_log: true` helps prevent sensitive values from appearing in standard Ansible task output. In practice, when using the variable to render config files or pass it to an application, you must still manage file permissions on target machines, application logs, and module side effects.

### Step 4. Run Each Environment Separately

```bash
# Dev scope, providing only the dev password
ansible-playbook \
  -i inventories/dev/hosts.yml \
  site.yml \
  --vault-id dev@prompt \
  --syntax-check

ansible-playbook \
  -i inventories/dev/hosts.yml \
  site.yml \
  --vault-id dev@prompt \
  --check --limit dev01.example.internal

# Prod scope, providing only the prod password
ansible-playbook \
  -i inventories/prod/hosts.yml \
  site.yml \
  --vault-id prod@prompt \
  --check --limit prod01.example.internal
```

`--syntax-check` validates syntax without replacing connection/permission checks. `--check` is dry-run mode, and some modules have simulation limits; with the sample playbook containing only `assert`, no infrastructure changes occur. These commands require the operator to have a valid inventory and the corresponding Vault password.

In real deployment environments, production runs should execute from an **authorized CI/CD job** or an appropriate operator account. If a user has access to the production password from their personal machine, separating `--vault-id prod` from `--vault-id dev` will not prevent that user from decrypting production information.

## 5. Designing Real Access Permissions: Protecting Password Sources and Execution Workflows

Ansible Vault protects secrets **at rest**; access permissions must be designed across distinct layers.

```mermaid
flowchart TD
    A["Encrypted file + Vault ID label<br/>in repository"] --> B["Ansible needs to decrypt"]
    C["IAM / CI permissions / secret manager policy"] --> D{"Identity permitted to fetch<br/>Vault password?"}
    D -->|Yes| E["Appropriate password source"]
    D -->|No| F["Password not issued"]
    E --> B
    B --> G{"Does password decrypt<br/>ciphertext?"}
    G -->|Yes| H["Ansible uses plaintext during run"]
    G -->|No| I["Decryption fails"]
    J["Inventory / SSH / sudo / job permissions"] --> K["Controls deployment scope"]
    H --> K
```

### Layer 1: Who Can Read the Repository and Encrypted Files?

Restrict access to the repository and related contents on a need-to-know basis. Ciphertext itself contains no plaintext secrets, yet filenames, variable names (when encrypting individual variables), Vault ID labels, host addresses, or other operational metadata can still disclose information. Vault files may be stored in Git per organizational policy; **decryption passwords and password files must be stored separately**, never committed alongside ciphertext.

### Layer 2: Who Can Obtain the Real Password?

This is the most critical boundary when using Vault:

- Grant access to the `dev` password only to identities or jobs that genuinely need dev; grant `prod` access only to production operators/jobs.
- Use **different passwords** for each sensitive scope, especially between dev and prod. Different labels with the same password still share the same decryption capability.
- Passwords can be stored in a secret manager or keyring system; a password-fetching program can be used with `--vault-id prod@<password-client>`. The **secret manager and its authentication mechanism** enforce permissions; the Vault ID only tells the program which secret name to look up.
- If using password files, restrict read permissions on the control node, never commit the files, never place them in public artifacts, and protect backups.
- CI/CD should have dedicated service accounts, platform-managed environment variables/credentials, production approval policies, and appropriate access audit logs.

**Illustrative syntax** example when CI has a securely authenticated password client configured:

```bash
ansible-playbook \
  -i inventories/prod/hosts.yml \
  site.yml \
  --vault-id prod@/opt/automation/vault-password-client
```

The `/opt/automation/vault-password-client` path is an example; the program must exist, be executable, and return the right password. Including the string `prod` in this path **does not grant permissions to the caller**. The machine account, secret manager, and IAM policies determine whether the password can be retrieved.

### Layer 3: Who Can Run Playbooks and Modify Hosts?

Even when able to decrypt Vault, a user might not have SSH access, `sudo` privileges, or permission to trigger deployment jobs. Inventory access, target host credentials, deployment approvals, environment isolation, `--limit`, and CI/CD system roles all govern change scope.

Conversely, **`--limit` is not a secret read-protection control**: it limits which hosts are targeted during a run, without guaranteeing protection against accessing ciphertext or passwords the executor already possesses. Roles, collections, and inventory group names also do not create ACLs for Vault.

### Layer 4: How Is Data Protected After Decryption?

Vault does not automatically mask every output once Ansible decrypts the data:

- Avoid printing secret variables via `debug`, displaying them in errors, `register`, logs, or pipelines.
- Set `no_log: true` on tasks that could emit secrets to stdout/callback logs; still audit logs of tools outside Ansible.
- Restrict `--diff` during secret-deployment steps because changes may be exposed if tasks are not masked appropriately.
- When using `copy`, `template`, or related modules to transfer a Vault file to a target machine, the file can be **decrypted on the destination**; configure appropriate `owner`, `group`, `mode`, and process access permissions.
- Do not pass plaintext secrets in command-line arguments if the OS can record shell history or expose process arguments.

A successful playbook run should never be taken as proof that the operator has properly configured data access permissions across the entire system.

## 6. Common Misconceptions

| Misconception | Reality | Correct Practice |
| --- | --- | --- |
| “Vault ID `prod` means only production admins can open it.” | Vault ID is a label; it does not check identity. | Restrict access to the prod password at the secret manager and job execution permissions. |
| “Different Vault IDs definitely prevent cross-decryption.” | By default Ansible can try other passwords; reusing passwords breaks separation. | Use separate passwords and enable `vault_id_match` when consistent label matching is desired. |
| “Enabling `vault_id_match` gives you RBAC.” | It only changes Ansible's password-trying strategy. | Use IAM/ACLs, Git permissions, CI/CD, secret stores, and auditing. |
| “Encrypting a file and putting the password next to it in Git is still safe.” | Anyone who can read both can decrypt it. | Separate where ciphertext and passwords are stored, and restrict access permissions. |
| “Using `--limit dev` stops the runner from reading prod secrets.” | `--limit` only restricts which hosts the playbook runs against. | Supply prod password sources only to authorized users/jobs. |
| “After running, secrets remain encrypted on the host.” | Some modules deliver decrypted data to the target machine. | Control file permissions, logs, backups, and runtime secret flows. |
| “Same label always means same password.” | Ansible does not enforce that, even when label matching is enabled. | Manage label → password-source mappings centrally, test, and rotate clearly. |

## 7. Operating and Troubleshooting at the Right Layer

If you encounter `Decryption failed (no vault secrets were found that could decrypt)` or a similar error, check whether the password is missing, wrong, mismatched by label when `vault_id_match` is enabled, or the source/client failed to retrieve the secret. Do not rush to disable label checking or share the production password broadly just to make a run pass.

Steps to investigate without exposing plaintext:

1. Check effective configuration: `ansible-config dump --only-changed`, especially `vault_id_match` and default Vault ID sources.
2. Confirm the expected label from the filename and Vault header (the header contains no plaintext secrets).
3. Check which `--vault-id` values the job passes, whether the password source has valid access, and whether it is retrieving the right value.
4. Verify Ansible version, how `group_vars`/`host_vars` are loaded, and which inventory is actually used.
5. Only authorized personnel should test `ansible-vault view --vault-id ... <file>` in a secure environment; **this command displays decrypted content**, so avoid screen recording or public logs.

### Changing the Vault Password Does Not Revoke Service Access

For whole-file encrypted Vault files, `ansible-vault rekey` can re-encrypt with a new Vault password. For example, when both old and new passwords share the `prod` label but come from two different sources:

```bash
ansible-vault rekey \
  --vault-id prod@/secure/old-prod-vault-password \
  --new-vault-id prod@/secure/new-prod-vault-password \
  inventories/prod/group_vars/all/vault.yml
```

Both paths in the example are placeholders for **two actually existing, protected password files**, not files to create in the repository. Manage read permissions and switch password sources in coordination with updating the ciphertext. The `rekey` operation for Vault files **does not apply directly to variables encrypted individually with `encrypt_string`**; those variables must be re-encrypted through the appropriate workflow.

If you suspect someone saw the **underlying secret values** such as an API token or database password, changing only the **Vault password** is insufficient: you must revoke/rotate **the service token or password itself**, then encrypt and deploy the new value.

## 8. Checklist for Designing Environment Data Separation

- [ ] Clearly understand that **Vault ID is a label**, while content protection depends on the encryption password.
- [ ] Use distinct Vault passwords across dev, staging, production, and any groups needing permission separation.
- [ ] Enforce password access permissions in IAM/secret manager/credential store; never push password files to Git.
- [ ] Separate inventories and deployment execution permissions by environment, restricting accounts with production privileges.
- [ ] Consider `vault_id_match = True` to avoid trying unintended password sources; verify impact on unlabeled data.
- [ ] Avoid passing multiple `--vault-id` flags to a job if the job only needs a single secret scope.
- [ ] Protect runtime plaintext via file permissions, `no_log`, and control of logs, artifacts, and backups.
- [ ] Check syntax, limit hosts, and test in a safe environment before multi-machine rollout.
- [ ] Have procedures for rotating Vault passwords **and** rotating service secrets during incidents.
- [ ] Document who owns each secret category, who is granted access, provisioning/revocation procedures, and access audit logs.

When these layers are applied properly, Ansible Vault keeps sensitive data out of plaintext in source code, Vault ID helps organize multiple password sources manageably, and true access control is enforced by identity governance, secret stores, and deployment controls. Clearly distinguishing these three concepts is essential for using Ansible safely across multiple host groups and environments.

### Official Documentation

- [Ansible — Managing vault passwords and Vault ID boundaries](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_managing_passwords.html)
- [Ansible — Using encrypted variables and files: multiple Vault IDs, password try order, data on hosts](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_using_encrypted_content.html)
- [Ansible — Encrypting content: per-variable and whole-file encryption](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_encrypting_content.html)
- [Ansible — Configuration setting DEFAULT_VAULT_ID_MATCH](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible — ansible-vault CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-vault.html)

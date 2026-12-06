# Protecting SSH Keys, Become Credentials, and Vault Decryption Keys

In infrastructure configuration automation with Ansible, a playbook not only determines **what changes**, but must also establish **who is permitted to connect, who has the right to perform privileged changes, and who can decrypt secrets**. Three common secret types are **SSH private keys**, **become credentials** (passwords or escalation mechanisms), and **Ansible Vault passwords/keys**. They serve different purposes, have different authorization scopes, and must be protected at multiple stages: at rest, in transit to the controller, during job execution, in logs, in artifacts, and during rotation or revocation.

This lesson belongs to the **Security** chapter of the Ansible module. Its content ties together inventory, SSH, playbooks, roles, Jinja2 variables, Vault, pre-run change checks, CI/CD, and consistent multi-host operations. The goal is to establish a workflow where **playbooks are reproducible without exposing private keys, sudo passwords, or Vault passwords in Git, the command line, or logs**.

After this lesson, you will be able to:

- Distinguish the three credential types and establish a least-privilege model for each.
- Protect SSH private keys, verify host identity, and control SSH agents in controllers/CI.
- Define clearly when to use `become`, how to supply escalation passwords safely, and how to avoid overusing root.
- Encrypt data with Vault, protect decryption keys, use `--vault-id`, and separate keys by environment.
- Design inventories/roles/playbooks and dry-run workflows that do not accidentally leak secrets into logs, `--diff`, or artifacts.
- Plan key rotation, permission revocation, and incident response when credentials are exposed.

## 1. Three Non-Interchangeable Credential Types

| Type | Where Is It Used? | What Does It Do? | If Compromised |
| --- | --- | --- | --- |
| **SSH private key** | Controller or job runtime when opening an SSH connection | Proves the SSH account's identity to the target host | An attacker can log into hosts trusting that key, subject to other controls |
| **Become credential** | When Ansible performs privilege escalation on a connected host | Authorizes `sudo`, `su`, or an appropriate escalation method | Someone with connection access can escalate privileges beyond intended scope |
| **Vault password/key** | Controller or job used to decrypt Ansible Vault content | Unlocks secret files/variables encrypted at rest | Vault files protected by that key can be decrypted |

For example: the `automation` user uses an SSH key to access a Linux machine with standard rights; a task needing to write `/etc/example-app` uses `become: true`; a Vault file holds application tokens and, if policy requires, a sudo password variable. **An SSH key does not automatically grant root access; a Vault password is neither an SSH password nor a sudo password.**

```mermaid
flowchart TD
    G["Git: playbook + encrypted Vault file"] --> C["Ansible controller / CI / AWX"]
    K["SSH key from credential store"] --> C
    V["Vault key from secret store"] --> C
    C --> D["Decrypt needed variables at runtime"]
    C --> S["SSH as automation user"]
    S --> B{"Does task need privilege?"}
    B -- "No" --> T["Run task as unprivileged user"]
    B -- "Yes" --> P["become / sudo per policy"]
    D --> T
    D --> P
    P --> R["Modify files, packages, services"]
    T --> R
```

The diagram models permission flow; it does not mean every decrypted secret must be sent to the host. Some secrets are used only on the controller (such as the Vault password), while application secrets may need to be placed in files on the host with restricted access permissions.

### Core rules

1. **Separate credentials by purpose**: Git/SCM, host SSH, sudo/become, Vault, and application tokens are distinct permissions.
2. **Separate by environment**: development, staging, and production must not share credentials merely for operational convenience.
3. **Separate owners and scopes**: CI credentials do not inherently carry the same privileges as human administrator credentials.
4. **Never store in plaintext in source code**: especially in `inventory`, `group_vars`, `host_vars`, `ansible.cfg`, or old commits.
5. **Minimize secret observability**: never place secrets on the command line, in logs, diffs, screenshots, debug output, or CI artifacts.
6. **Ensure revocability**: every credential must have an owner, scope, rotation procedure, and revocation point.

## 2. Protecting SSH Private Keys: From Generation to Revocation

An SSH key pair has two components:

- **Public key**: placed in `authorized_keys` or a host identity management system to permit login.
- **Private key**: must remain on the authorized user/controller/runner side. Never copy the private key onto managed hosts just so the host "knows who you are."

For a Linux/Unix controller, an example generating a key dedicated to a lab environment:

```bash
ssh-keygen -t ed25519 -a 100 \
  -f "$HOME/.ssh/ansible_lab_ed25519" \
  -C "ansible-lab-automation"
```

Set an **appropriate passphrase** when prompted and protect the passphrase separately. Depending on FIPS requirements or organizational cryptography policies, permitted key types may differ; do not force Ed25519 in unsupported environments.

After generation:

```bash
chmod 700 "$HOME/.ssh"
chmod 600 "$HOME/.ssh/ansible_lab_ed25519"
ssh-keygen -y -f "$HOME/.ssh/ansible_lab_ed25519" \
  > "$HOME/.ssh/ansible_lab_ed25519.pub"
```

`ssh-keygen -y` extracts the public key from the private key (it may prompt for the passphrase). It is **not a mandatory step** because `ssh-keygen` normally creates the `.pub` file when generating the pair. Use it only when you intentionally need to regenerate the public key.

`0600` permissions prevent other users from reading the private key through standard POSIX permissions, but **do not protect against root, malware, unprotected backups, or contents copied into logs**. For Windows runners, access is controlled using appropriate NTFS ACLs rather than mechanically copying Linux `chmod` commands.

### Where to store and not store private keys

| Location | Assessment | Notes |
| --- | --- | --- |
| Secret manager/KMS + short-lived issuance | Preferred for automation | Restricts runner identity and logs access |
| AWX/Controller credential store | Suitable for centralized job management | Enforce RBAC on Machine Credentials and Organizations |
| Private key file on a controlled admin machine | Acceptable for labs/operations | Passphrase, file permissions, and device management |
| Time-limited SSH agent | Useful to use keys without repeated passphrase prompts | Protect socket and avoid indiscriminate forwarding |
| Git repository, even private repos | Discouraged | Commit history, forks, and clones widen leak scope |
| Docker images/CI artifacts/logs | Discouraged | Can persist long-term, get replicated, and are hard to revoke |
| Unpermissioned shared filesystem | No | Multiple processes/users can read the key |

**Encrypting an SSH private key with Vault and committing it to Git** is not inherently better than a secret manager. Even when encrypted at rest, the job still has to decrypt the key for use and manage temporary file lifecycles, permissions, logs, and access. If an organization explicitly allows this pattern, it must have a dedicated review and authorization process.

### Do not share one SSH key across all hosts and environments

It is better to use separate key pairs or scoped equivalent identities per host group. If the same key can log into both development and production, an incident in dev can escalate blast radius into production.

For the `automation` user on hosts, restrict login rights, permit only required networks/controllers, establish revocation procedures, and enable logging per policy. When short-lived SSH certificates or centralized identity platforms are available, use them instead of long-lived static keys.

## 3. Host Key Verification: Avoiding Connecting to the Wrong Machine

Protecting the private key is not enough. Ansible must also **verify the identity of the target SSH machine**, to avoid sending credentials or running tasks against an impostor host.

OpenSSH typically stores trusted host identities in `~/.ssh/known_hosts`. In `ansible.cfg`, verification can be enabled:

```ini
[defaults]
host_key_checking = True
```

On a Linux controller, you can inspect a stored entry:

```bash
ssh-keygen -F 192.0.2.71 -f "$HOME/.ssh/known_hosts"
```

The address `192.0.2.71` here is only an illustrative IP. For real systems, confirm the correct hostname/IP and **verify the host key fingerprint through a trusted channel**, such as a controlled administrative inventory, authenticated console/metadata, or machine provisioning workflow. `ssh-keyscan` merely fetches whatever key a network endpoint presents; by itself, it **does not prove the endpoint is the right machine**.

Do not use the following as a long-term solution:

```ini
# Insecure configuration: do not apply to production
[defaults]
host_key_checking = False
```

When a host is rebuilt and its host key changes, confirm the reason before updating `known_hosts`. Blindly deleting old keys and accepting new ones without verification can mask connecting to an unintended host.

### SSH agent and agent forwarding

In an authorized interactive shell session, keys can be loaded into an agent:

```bash
eval "$(ssh-agent -s)"
ssh-add "$HOME/.ssh/ansible_lab_ed25519"
ssh-add -l
```

`ssh-add -l` displays identities managed by the agent without printing private keys. The SSH agent retains the ability to sign with the key in its process context; **any untrusted process that can access the agent's socket can abuse authentication**, even without directly reading the private key bytes.

Therefore, use short-lived agents/sessions, avoid sharing `SSH_AUTH_SOCK` with untrusted containers or jobs, stop the agent when finished, and **do not enable SSH agent forwarding unless truly required**. Agent forwarding expands the set of processes that can ask the agent to sign; prefer organization-approved bastion/connection paths instead.

## 4. Inventories Should Reference Identities, Not Embed Secrets

A basic staging inventory:

**`inventories/staging/hosts.yml`**

```yaml
---
all:
  children:
    app:
      hosts:
        stg-app-01:
          ansible_host: 192.0.2.71
      vars:
        ansible_connection: ssh
        ansible_user: automation
        ansible_become_method: sudo
```

This example declares neither a password nor a private key. The controller can use an identity provided by an SSH agent, an AWX Machine Credential, or an approved connection setup.

If you need to specify a key file on the controller, Ansible provides an option:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --private-key "$HOME/.ssh/ansible_lab_ed25519"
```

The `--private-key` option only references a **file path on the controller**; it does not place the key contents on the command line. However, this command and path may still be recorded in shell history; assess whether the path reveals sensitive information.

You may set `ansible_ssh_private_key_file` in the inventory if every controller shares the exact same properly managed path, but **do not turn a personal laptop path into a hardcoded repository contract**. For pipelines, it is better to supply the SSH identity from a credential store, runner, or prepared agent.

What not to do:

```yaml
# Incorrect example: do not embed secrets in inventory
ansible_password: "REAL_PASSWORD_HERE"
ansible_become_password: "REAL_SUDO_PASSWORD_HERE"
```

In practice, **not even "sample" values should ever be replaced with real passwords in unencrypted files**. When passwords are required, use Vault/a secret manager or interactive prompts as covered in sections 6–8.

## 5. Become Is Not a New Connection Type

Ansible must first **connect** to the host using the configured SSH/WinRM account or connection method. Afterward, individual tasks can **escalate privileges** via `become`.

Example of a role creating a read-only file under `/etc/example-app`:

```yaml
- name: Ensure application directory exists
  become: true
  become_user: root
  ansible.builtin.file:
    path: /etc/example-app
    state: directory
    owner: root
    group: root
    mode: "0755"
```

The `automation` account is the SSH identity. `become_user: root` is the identity executing the privileged task. A successful SSH key connection **does not mean** that account has sudo rights, and a sudo password **is not used to log into SSH**.

### Three ways to control become

| Method | Example | When Is It Appropriate? |
| --- | --- | --- |
| Play-level declaration | `become: true` on the play | Most tasks in the play require elevated privileges |
| Task/block-level declaration | `become: true` only on the task creating `/etc` files | You want to scope privileges strictly where needed |
| Command-line flag | `--become` or `-b` | Running a playbook designed for this flag from the CLI |

Example avoiding unnecessary privilege escalation:

```yaml
---
- name: Check and configure host with appropriate privileges
  hosts: app
  gather_facts: false
  become: false

  tasks:
    - name: Verify standard connectivity
      ansible.builtin.ping:

    - name: Create directory managed only by root
      become: true
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: root
        mode: "0755"
```

Some modules and operations require escalation to access sensitive data or modify configuration. Do not set `become: true` on an entire play out of habit if many tasks can run under a low-privilege user.

**Note on sudoers:** Ansible modules may execute via Python, temporary files, or plugin mechanisms; writing a sudo allowlist for only a few shell commands and assuming all modules will still work can cause failures or grant unintended rights. Design deployment accounts and privilege escalation policies together with the systems team, test the exact permitted operations, and restrict inventories/hosts appropriately.

## 6. Become Password: Prompt, Vault, or Secret Store?

There are three common approaches:

### 6.1. Interactive prompt with `--ask-become-pass`

On an authorized admin machine, run:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --ask-become-pass
```

`--ask-become-pass` (short form `-K`) prompts the operator to type the escalation password without placing it in the command. This works well for labs and interactive tasks, but is unsuitable for unattended CI jobs.

**Distinction:** `--ask-pass`/`-k` prompts for the **SSH connection** password, whereas `--ask-become-pass`/`-K` prompts for the **privilege escalation** password after connection. Meanwhile, `--ask-vault-pass` or `--vault-id ...@prompt` prompts for the **Vault decryption key**. Never confuse one prompt type for another.

### 6.2. `ansible_become_password` variable decrypted from Vault

Ansible provides the `ansible_become_password` connection variable, which can reference a differently named Vault secret.

**`inventories/staging/group_vars/all/vars.yml`** — non-sensitive file:

```yaml
---
ansible_become_password: "{{ vault_staging_become_password }}"
```

**`inventories/staging/group_vars/all/vault.yml`** — file that **must be created with Vault and encrypted on disk** before committing:

```yaml
---
vault_staging_become_password: "<sudo password issued by secret owner>"
vault_staging_api_token: "<test token issued by secret owner>"
```

The second YAML snippet **only illustrates the logical content before encryption**; never create a plaintext file containing real secrets and commit it. Section 8 shows the command to create the encrypted file directly.

When the inventory is loaded and Vault is unlocked, the Jinja2 expression supplies the value for `ansible_become_password` without requiring a separate sudo password prompt. This requires the Vault key on the controller, and the decryption credential must also be protected.

Do not combine `--ask-become-pass` and the `ansible_become_password` variable without understanding precedence: **Ansible variables can override the CLI flag**, resulting in an effective password different from what you just typed.

### 6.3. Credential store/AWX or passwordless identity

In pipelines and AWX/Automation Controller, prefer supplying credentials per job via an approved secret system. Many environments use a Machine Credential holding become details; some platforms support dynamic credential issuance/secret managers.

Even with passwordless sudo, **least privilege** still applies: if the `automation` account can run any command as root across all hosts, a compromised SSH key brings severe privilege risk. An overly broad `NOPASSWD` policy is not a safe way to "avoid managing secrets." Apply passwordless mechanisms only after evaluating privileges, host scope, auditing capabilities, and compensating controls.

## 7. What Does Ansible Vault Protect, and What Does It Not?

**Ansible Vault** encrypts variable files or single secret values so contents can be stored in a repository/deployment source without appearing in plaintext.

For example, a `vault.yml` file in `group_vars` might contain:

- `vault_staging_become_password`
- `vault_staging_api_token`
- Database passwords or other sensitive parameters needed by a role

**Vault encrypts data at rest.** It does not automatically protect:

- The Vault password used to unlock the file.
- Data once decrypted in the memory of the controller/job.
- Configuration files containing secrets rendered onto target hosts.
- Secret values leaked via `debug` tasks, `--diff`, exception logs, or shell commands.
- Plaintext copies previously committed to Git prior to encryption.

```mermaid
flowchart LR
    A["Git: encrypted Vault file"] --> B["Controller with Vault key"]
    B --> C["Decrypt variables at runtime"]
    C --> D["Modules / Jinja2 consume secret"]
    D --> E["Host receives config with file permissions"]
    F["Secret store: Vault key"] --> B
    G["Job logs / artifacts"] -. "Must not contain plaintext secrets" .-> E
```

The Vault password should be a **separate secret** with strong entropy and an independent management lifecycle. Reusing the sudo account's password as the Vault password unnecessarily couples two defense layers.

### Vault files and `!vault` variables

Ansible supports several encryption forms:

| Approach | Characteristics | Best Fit |
| --- | --- | --- |
| **Whole-file encryption** | `vault.yml` on disk is unreadable until unlocked | A group of secrets for one environment |
| **Encrypted value** (inline encrypted variable) | YAML file keeps normal variables clear; sensitive values use a `!vault` block | Only a few sensitive fields among many variables |
| **External secret manager** | Secrets retrieved/issued via platform integration | Dynamic access, auditing, and centralized rotation needs |

For example, to encrypt a single variable, use an interactive command rather than passing the secret as an argument:

```bash
ansible-vault encrypt_string \
  --vault-id staging@prompt \
  --stdin-name vault_staging_api_token
```

The command reads the secret from **stdin** and the Vault password via a prompt; feeding stdin must be done over a controlled terminal/channel so secrets do not enter shell history or CI logs. Output is a YAML structure with `!vault` ready to place in an appropriate variables file. Never run `ansible-vault encrypt_string 'REAL_SECRET'`, as the argument can appear in shell history or process listings.

## 8. Creating, Inspecting, and Editing a Vault File Properly

In the example structure, create the staging secret file **directly in encrypted form**:

```bash
ansible-vault create \
  --vault-id staging@prompt \
  inventories/staging/group_vars/all/vault.yml
```

When the editor opens, enter the secret variables issued by their owner:

```yaml
---
vault_staging_become_password: "<staging secret value>"
vault_staging_api_token: "<staging token value>"
```

**Values inside the code block are placeholders.** Do not use them as credentials. Once saved properly via Vault, the file on disk must be encrypted (typically starting with a `$ANSIBLE_VAULT;...` header), containing no plaintext YAML.

To view or edit, use:

```bash
# View only when authorized and without saving output to logs
ansible-vault view \
  --vault-id staging@prompt \
  inventories/staging/group_vars/all/vault.yml

# Edit contents through Vault's decrypt/re-encrypt workflow
ansible-vault edit \
  --vault-id staging@prompt \
  inventories/staging/group_vars/all/vault.yml
```

`ansible-vault view` **prints plaintext to the terminal**, so never run it in CI jobs that retain logs or during uncontrolled screen sharing. `edit` may create temporary data depending on the editor or OS environment; choose a trusted editor, ensure temporary directory permissions, and clean up plaintext swap/backup files per policy.

Inspect minimal file header info (without decrypting):

```bash
head -n 1 inventories/staging/group_vars/all/vault.yml
```

The header identifies the Vault format, but **does not prove the secret is protected with the right key** or that unauthorized parties cannot decrypt it. You must still manage passwords, file permissions, Git history, and repository access.

### Do not convert plaintext to Vault after pushing to Git

If a password ever existed in a commit, encrypting it in a later commit **does not remove the secret from history, clones, or old artifacts**. Upon discovery, revoke/rotate the password, assess exposure scope, and clean repository history according to incident response procedures. Never declare a repository safe simply because `HEAD` now holds an encrypted file.

## 9. `--vault-id` and Separating Keys by Environment

`--vault-id` has the form `label@source`, for example:

```bash
# Prompt for the staging Vault password
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --vault-id staging@prompt

# When a job must open files from two separate secret domains
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --vault-id staging@prompt \
  --vault-id shared@prompt
```

Here:

- `staging` and `shared` are **vault ID labels** identifying the key source.
- `@prompt` requests the password from the terminal.
- Other Ansible-supported key sources—such as file paths or client scripts—can be used where permitted by the organization.
- **Vault ID labels do not replace an authorization policy.** What matters is using **different passwords**, controlling who receives each key source, and checking Ansible/controller Vault ID matching policies when strict isolation is required.

Example using a script to fetch the password from a secret system on a runner:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --vault-id staging@/usr/local/bin/get-staging-vault-password
```

This path **only illustrates the password client script interface**, not a prebuilt program. The script must run with least privilege, fetch the key from the secret store according to the job's identity, print only the required password to stdout without extra logs or echoes, and fail clearly if unauthorized. Never create a script with hardcoded passwords and commit it to Git.

### Why not use one Vault key for all environments?

A shared key can decrypt both development and production secrets. If a dev runner or dev user leaks the Vault key, the risk spreads to production.

A better design:

```text
inventories/
├── development/
│   └── group_vars/
│       └── all/
│           └── vault.yml    # encrypted with dev key
├── staging/
│   └── group_vars/
│       └── all/
│           └── vault.yml    # encrypted with staging key
└── production/
    └── group_vars/
        └── all/
            └── vault.yml    # encrypted with production key
```

Encrypted files may reside in an authorized repository, but **each environment's decryption password must live in a separate secret system** and be granted only to the corresponding runner/Job Template.

## 10. Illustrative Playbook: Using All Three Security Layers

Lab structure:

```text
ansible-security-lab/
├── ansible.cfg
├── playbooks/
│   ├── security-lab.yml
│   └── templates/
│       └── app-secret.json.j2
└── inventories/
    └── staging/
        ├── hosts.yml
        └── group_vars/
            └── all/
                ├── vars.yml
                └── vault.yml      # file encrypted with Ansible Vault
```

**`ansible.cfg`**

```ini
[defaults]
host_key_checking = True
```

**`inventories/staging/hosts.yml`**

```yaml
---
all:
  children:
    app:
      hosts:
        stg-app-01:
          ansible_host: 192.0.2.71
      vars:
        ansible_connection: ssh
        ansible_user: automation
        ansible_become_method: sudo
```

**`inventories/staging/group_vars/all/vars.yml`**

```yaml
---
ansible_become_password: "{{ vault_staging_become_password }}"
```

**`inventories/staging/group_vars/all/vault.yml`** is the file created via `ansible-vault create` in section 8, containing the two illustrative secret variables.

**`playbooks/templates/app-secret.json.j2`**

```jinja2
{
  "environment": "staging",
  "api_token": {{ vault_staging_api_token | to_json }}
}
```

**`playbooks/security-lab.yml`**

```yaml
---
- name: Provision configuration on lab host securely
  hosts: app
  gather_facts: false
  become: false

  tasks:
    - name: Verify SSH connectivity as unprivileged user
      ansible.builtin.ping:

    - name: Create configuration directory with root privileges
      become: true
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Write configuration file with secret, omitting from job log
      become: true
      ansible.builtin.template:
        src: app-secret.json.j2
        dest: /etc/example-app/secret.json
        owner: root
        group: root
        mode: "0600"
      no_log: true
```

Here:

1. **The SSH private key** authenticates the `automation` account upon connection.
2. **The become credential** is used only when tasks need to write under `/etc`.
3. **The Vault password** on the controller decrypts `vault_staging_become_password` and `vault_staging_api_token`.
4. **`no_log: true`** limits exposure of the secret-handling task's details in Ansible output.
5. **`mode: "0600"` and root ownership** reduce the processes/users able to read the secret once created on the host.

**The target file is plaintext on the host.** Vault does not keep `/etc/example-app/secret.json` encrypted after rendering; if the host suffers privileged compromise or unprotected backups, the secret can still be read. For real applications, define appropriate secret loading mechanisms, runtime permissions, secret manager integration, and file lifecycles.

IPs and accounts are illustrative only; never run against production or addresses you are not authorized to manage.

## 11. Testing Layer by Layer

From the `ansible-security-lab/` root directory, after replacing addresses and setting up the user/SSH key/host key on a real lab machine:

```bash
# Inspect groups and host scope
ansible-inventory -i inventories/staging/hosts.yml \
  --vault-id staging@prompt --graph

# Preview targeted hosts without deploying
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --vault-id staging@prompt --limit stg-app-01 --list-hosts

# Validate playbook syntax
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --vault-id staging@prompt --syntax-check

# Simulate on the specific test host
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --vault-id staging@prompt --limit stg-app-01 --check
```

Because the lab includes a secret template, **do not add `--diff` to the whole job by default**. If you need diffs for non-sensitive tasks, separate or restrict diff output in the playbook design; never emit tokens into CI artifacts hoping to scrub them later.

Actual deployment command on an authorized VM:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --vault-id staging@prompt \
  --limit stg-app-01 \
  --private-key "$HOME/.ssh/ansible_lab_ed25519"
```

This final command **creates/modifies files under `/etc/example-app` on the target host**, so run it only after verifying the address, SSH fingerprint, sudo policy, and staging secrets. When an agent/Controller supplies the key, omit `--private-key` accordingly.

### Why might two prompts appear?

When the SSH key file has a passphrase, OpenSSH may ask for the **private key passphrase**. Simultaneously, Ansible asks for the **Vault password** because of `--vault-id staging@prompt`. Since the become password comes from the Vault file in this lab, `--ask-become-pass` is unnecessary. Those are two different secrets used by two different components.

If you remove `ansible_become_password` from the inventory and want to enter the sudo password manually, you can add `--ask-become-pass`. That introduces a third prompt, and you must ensure no other source of the become password variable takes precedence.

### Limitations of check mode

`--check` does not prove a playbook has "no effect": simulation accuracy depends on modules, plugins, and custom scripts; hosts still receive connections, and some tasks may be configured to run unconditionally. If the target directory does not exist yet, a template task may skip or fail in check mode. Therefore, always test on an authorized lab machine and re-run to verify idempotence and file permissions.

## 12. Keeping Secrets Out of Logs, Debug Output, and Artifacts

### 12.1. `no_log: true` has a limited scope

Example of a secret-handling task:

```yaml
- name: Render sensitive configuration
  ansible.builtin.template:
    src: secret.conf.j2
    dest: /etc/example-app/secret.conf
    owner: root
    group: root
    mode: "0600"
  become: true
  no_log: true
```

`no_log: true` stops Ansible from printing the task's sensitive data in normal output. However, it **does not hide** secrets appearing in other tasks, third-party plugin output, application logs, temporary files created by scripts, command lines, or overly permissive artifacts.

Do not write:

```yaml
# Incorrect: can expose secrets in logs
- name: Print all variables for inspection
  ansible.builtin.debug:
    var: hostvars[inventory_hostname]
```

Do not pass passwords directly on the CLI:

```bash
# Incorrect: do not use this pattern with real secrets
ansible-playbook site.yml -e 'ansible_become_password=REAL_PASSWORD'
```

Extra vars have high precedence and can inadvertently override Vault values. Command lines can be saved in shell history or observed via OS process inspection. Use prompts, secret stores, or Vault instead of plaintext secret variables in `-e`.

### 12.2. Ansible Vault does not scrub secrets from CI output

If CI stores `--diff`, `-vvv`, callback outputs, event artifacts, or debug files, sensitive data can spread. Steps to take before enabling log retention:

- Audit tasks using `register`, `debug`, `failed_when`, and module outputs.
- Set `no_log` on tasks that actually handle plaintext secrets.
- Never save full dumps of inventory or `hostvars`.
- Retain only necessary metadata (commit, role/collection version, host scope, status) rather than variable contents.
- Restrict artifact read permissions by environment, set retention limits, and check copies left on self-hosted runners.
- Delete temporary secret files promptly; runners must be cleaned between jobs.

Any secret that has landed in shared logs or artifacts must be treated as **potentially compromised**, not merely a display glitch.

## 13. Protecting Credentials in CI/CD and AWX/Controller

### 13.1. CI runners

A deployment pipeline typically requires at least three secret sources:

1. **SSH identity** to connect to hosts.
2. **Sudo/become rights** matching the automation account on hosts.
3. **Vault password or secret manager identity** to decrypt variables.

Do not copy all three into the repository or a Docker image. A better model is granting the runner/job a short-lived identity that reads authorized secrets, uses them at runtime, and expires when the job ends.

Example command when the runner has a secure password-client script prepared:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --vault-id staging@/usr/local/bin/get-staging-vault-password \
  --limit stg-app-01
```

This example assumes the **SSH identity is supplied separately by the runner**. The password-client script is only an illustrative interface that must be deployed on a trusted runner. Never commit scripts with hardcoded passwords, print secrets to logs, or place key files inside directories uploaded as artifacts.

**Self-hosted runners** risk accumulating credentials, SSH agent sockets, or temporary files from earlier jobs. Clean workspaces, isolate untrusted jobs, enforce OS permissions, and use ephemeral runners whenever possible. Never let pull requests from untrusted sources execute arbitrary code on runners that have production access.

### 13.2. AWX/Automation Controller

In AWX/Automation Controller, credentials are managed through the UI and RBAC:

| Controller Credential | Purpose | Safeguards |
| --- | --- | --- |
| **Machine** | SSH/WinRM to hosts | Bind only to appropriate inventories/jobs; grant minimum rights |
| **Vault** | Unlocks environment Vault files | Separate keys for staging/production; restrict launch rights |
| **Source Control** | Fetches Git repositories | Read-only SCM rights; do not reuse host deploy keys |
| **Cloud/Custom Credential** | Fetches secrets or calls APIs | Narrowest API scope; audit usage |

**Do not conflate permissions**: a user who can edit Git code should not automatically have permission to launch a production Job Template using a sudo-capable Machine Credential. Job output viewing permissions must also be scoped by team because host metadata and module errors can contain sensitive details.

Job templates should specify the exact inventory, Execution Environment, and required credentials; production runs must enforce scope checks, approvals, and appropriate auditing.

## 14. Managing File Permissions, Lifetimes, and Transit

Secrets have multiple exposure points throughout their lifecycle:

| Stage | Risk | Mitigation |
| --- | --- | --- |
| Key generation | Weak key or uncontrolled backups | Approved algorithms/policies, passphrase, proper storage |
| Long-term storage | File copied into Git or backups | Secret manager, Vault, ACLs, and encrypted backups |
| Runner provisioning | Job identity overly broad | Workload identity, short lifetime, environment-scoped rights |
| Connection | Spoofed SSH host or MITM | Host key verification, TLS, trusted routing |
| Decryption | Secret in temp files/memory | Restricted temp files, post-job cleanup, no logging |
| Task execution | Secret in commands, env, diff, or stdout | Proper module/credential interfaces, `no_log` where needed |
| Writing to host | Plaintext file read by other users | Owner/mode/ACLs, runtime identity, encrypted storage if appropriate |
| Evidence storage | Artifacts contain secrets or hostvars | Review, RBAC, retention, do not store raw secrets |
| Revocation | Old keys still trusted | Remove from `authorized_keys`/permissions, rotate passwords, verify termination |

**Sending secrets over an encrypted connection** does not solve every risk. SSH/TLS protects data in transit when configured properly, but does not protect a secret from a compromised controller or a plaintext file written with the wrong permissions on the target host.

## 15. Rotating and Revoking Each Credential Type

### 15.1. SSH keys

A key rotation workflow minimizing disruption:

1. Generate a new identity per policy and store the private key in a secure vault.
2. Deploy the new public key to target accounts via an approved process, keeping the old key active briefly.
3. Test Ansible login with the new identity on a test host.
4. Update CI/AWX Machine Credentials and run a verification job.
5. Revoke the old public key from `authorized_keys` or the SSH certificate/identity system.
6. Verify the old key is rejected; delete copies and update audit records per policy.

Never delete the old key before verifying the new key, to avoid locking yourself out of hosts. Across many machines, roll out in batches while keeping a break-glass recovery channel.

### 15.2. Become password / sudo permissions

When changing sudo passwords or sudoers policies:

- Synchronize the new credential source and effective time beforehand.
- Test SSH login separately from privilege escalation.
- Confirm the automation user can still run the exact approved tasks.
- Do not confuse changing an account password with changing `sudoers` or `NOPASSWD` rules.
- Review audits and host scope limits whenever sudo privileges change.

When an SSH key is exposed, if that account has broad passwordless sudo, the breach may already have bypassed the SSH layer. Re-evaluate both privilege escalation paths and any other credentials reachable after login.

### 15.3. Vault password

When changing the key protecting a Vault file, Ansible supports **rekey**. Example interactive command:

```bash
ansible-vault rekey \
  --vault-id staging@prompt \
  --new-vault-id staging@prompt \
  inventories/staging/group_vars/all/vault.yml
```

The command prompts for **the old and new keys** according to the invocation flags. After rekeying, verify decryption with the new key, update the secret store/CI/AWX, coordinate cutover timing, and retire the old key once all files are migrated.

**Rekeying Vault does not change service passwords stored inside.** If a Vault file holds an exposed API token, you must **rotate the token in the issuing system**, update the value in Vault, and confirm the old token is revoked. Changing the Vault password alone does not invalidate old tokens.

Maintain an inventory of files per Vault ID and owner so no old files remain encrypted with a retired key. If past repository revisions still hold files encrypted with the old key, evaluate archival and key management policies separately.

## 16. Common Attack Patterns and Defenses

| Scenario | Consequence | Mitigation |
| --- | --- | --- |
| Committing SSH private key to Git | Key can be cloned and used to log in | Revoke key, issue new key, clean history/backups |
| SSH host key checking disabled | Risk of connecting to wrong host, MITM | Verify fingerprint, enable checking |
| One Machine Credential shared across all environments | Wide blast radius upon leak | Separate credentials per environment/role |
| `NOPASSWD: ALL` for deploy account across many hosts | SSH key leak can lead to root access | Least-privilege policy and monitoring |
| Plaintext become password stored in inventory | Leaked via Git, file shares, CI | Vault, prompt, or credential store |
| Vault password committed beside Vault file in repo | Encryption offers no protection | Move key to an RBAC-protected secret store |
| Running `--diff` on templates containing tokens | Token appears in logs/artifacts | `no_log`, suppress diffs on sensitive content |
| `debug: var=hostvars` | Unintended variable/secret output | Print only required non-sensitive metadata |
| Passing secrets via `-e password=...` | Exposed via CLI and history | Prompt/secret manager/Vault |
| Same Vault key used for dev and production | Dev compromise can decrypt prod | Separate keys and access by environment |
| Runner keeps files/agent sockets after jobs | Later jobs can reuse credentials | Ephemeral runners, cleanup, workload isolation |
| Changing only Vault password after API token leak | Old token remains valid | Revoke token at source system, update Vault |

### When a credential compromise is suspected

1. **Scope** the affected credential types, systems, and environments.
2. **Halt further use** per incident response procedures, such as pausing jobs or revoking access.
3. **Rotate/revoke at the actual source**: SSH keys, sudo credentials, Vault passwords, and application tokens as appropriate.
4. **Audit logs and exposure**: CI artifacts, repository history, SSH/sudo audits, AWX job events, and backups.
5. **Inspect target systems** to determine whether unauthorized access or unexpected changes occurred.
6. **Restore operations** with new credentials, test on a small scope, and roll out gradually.
7. **Preserve incident evidence and tighten controls** to prevent recurrence, without re-exposing plaintext secrets in reports.

If a key entered Git history, do not merely delete that line in the current commit and assume the secret is safe. **Revoking and replacing the key** is the priority; rewriting history, purging caches, and cleaning copies require coordination with system owners.

## 17. Pre-Run Checklist for Multi-Host Ansible Jobs

Before a staging or production job, confirm:

1. **Inventory/scope:** `--list-hosts` and `--limit` select the intended hosts; dev and prod are not mixed.
2. **SSH identity:** environment-specific key/account with an assigned owner and secure storage permissions.
3. **Host trust:** SSH fingerprints verified, host key checking enabled, no blind acceptance of new hosts.
4. **Become permissions:** enabled only on required tasks; account has scoped sudo privileges, not blanket root if unneeded.
5. **Vault:** file encrypted for the right environment, key stored outside the repo/artifacts, correct Vault ID configured.
6. **Dependencies:** Ansible Core, roles, collections, and inventory vars checked for version and provenance.
7. **Sensitive tasks:** no `debug` on secrets, no passwords passed via `-e`, proper `no_log` configuration.
8. **Diff/logs:** use `--check` within its limits; enable `--diff` only when guaranteed not to expose secrets.
9. **Target file permissions:** secret files have proper owner/group/mode/ACLs; avoid exposure in uncontrolled backups.
10. **Runner/controller:** short-lived job identity; never share SSH agent sockets or temp files with untrusted tasks.
11. **Post-checks:** verify access permissions, service health, and actual state; do not rely solely on `ok` status.
12. **Recovery:** break-glass access path, key rotation schedule, and revocation plan ready if the job fails or leaks.

This checklist reduces risk; it is **not a guarantee** that running check mode eliminates all impact or that credentials are completely invulnerable.

## 18. Practice Exercises

**Exercise 1 — Distinguishing secrets.** List the three credentials: SSH private key, sudo/become password, and Vault password. For each, identify where it is used, who receives it, what secrets it unlocks, and how it is revoked.

**Exercise 2 — Secure SSH identity.** On an authorized Linux lab VM, generate a dedicated key pair with a passphrase, set file permissions, and configure the automation account. Verify the host fingerprint over a trusted channel, then run `ansible.builtin.ping`. Do not commit the private key.

**Exercise 3 — Task-level become.** Write a playbook with an unprivileged `ping` task and a `file` task creating a directory in `/etc` with `become: true`. Observe the result if the account lacks sudo and explain why SSH login success alone is insufficient.

**Exercise 4 — Three prompt flags.** Explain the purpose of `--ask-pass`, `--ask-become-pass`, and `--vault-id staging@prompt`. With a lab VM, supply two or three credential layers as designed without passing secrets on the command line.

**Exercise 5 — Environment-separated Vault files.** Create two separate Vault files for staging and development with synthetic values; test decryption with right and wrong passwords. Explain why a Vault ID label cannot replace authorization policies and separate keys.

**Exercise 6 — Secrets and templates.** Use the section 10 layout to render a test JSON file as root. Confirm the file has mode `0600`, ensure the synthetic token does not appear in job output, and re-run to observe idempotence.

**Exercise 7 — Finding log leaks.** Inspect a playbook containing `debug: var=hostvars[inventory_hostname]` and a token-bearing template task. Identify risks with `--diff`, verbosity, and artifacts; refactor the playbook to log only non-sensitive evidence.

**Exercise 8 — Rotation scenario.** Plan the rotation of an SSH key, Vault password, and API token for a staging host group. For each, specify the order of issuing new values, testing, revoking old ones, cleaning logs, and avoiding loss of connectivity.

### Self-assessment questions

1. Can an SSH private key, become password, and Vault password be used interchangeably? Why or why not?
2. Why is `chmod 600` necessary yet insufficient to protect a private key?
3. Does `ssh-keyscan` by itself verify an SSH host's identity?
4. Which types of secrets do `--ask-pass`, `--ask-become-pass`, and `--vault-id ...@prompt` prompt for?
5. If an SSH user logs in successfully but a `become: true` task fails, what should you check?
6. Why should plaintext `ansible_become_password` not be placed in `group_vars`?
7. Vault protects secrets stored in Git, but does it automatically protect secret files rendered onto managed hosts?
8. Why can enabling `--diff` be dangerous with sensitive templates, even when the source file is Vault-encrypted?
9. When rekeying a Vault file that contains a leaked API token, is the old token automatically invalidated?
10. If jobs share the same key for staging and production, how can an incident's impact grow?
11. Why is `no_log: true` not a cure-all for every secret leakage channel?
12. What non-sensitive evidence should be stored for auditing without printing passwords or private keys?

## Key Takeaways

- **SSH keys authenticate connections**, **become credentials escalate privileges**, and **Vault passwords decrypt protected data**. All three layers require separate owners, scopes, and lifecycles.
- **SSH private keys must remain secret**, protected by passphrases, file permissions/secret managers, and host-key verification; never place keys in Git or artifacts.
- **Become should be used only when required**, with controlled sudo/escalation privileges—never run entire playbooks as root by default.
- **Vault only protects encrypted data at rest**; plaintext at runtime, in logs, diffs, and host files still requires protection.
- **Separate credentials and Vault keys by environment**, enforce runner/AWX RBAC, review outputs before retention, and maintain rotate/revoke procedures for incidents.
- **Combine inventory scoping, connection verification, syntax/check mode, file permissions, and health checks** to operate infrastructure consistently with Ansible without sacrificing security.

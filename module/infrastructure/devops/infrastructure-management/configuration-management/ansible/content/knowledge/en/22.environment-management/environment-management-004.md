# Segregating Secrets and Access Permissions by Environment in Ansible

An organization typically runs the same application across multiple environments: **development (`dev`)**, **staging**, and **production (`prod`)**. They can share Ansible playbooks and roles, but they must not share database passwords, service tokens, SSH accounts, or permission to execute changes. If someone whose job is only to deploy to `dev` can still decrypt `prod` secrets and log into `prod` hosts, a mistake in a playbook or pipeline can exceed its intended boundary.

In the **Environment Management** chapter of module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, this lesson guides you through segregating secrets and access permissions when using inventories, playbooks, roles, Jinja2 variables, and Ansible Vault to configure multiple machines consistently. The focus is not only on directory layout, but on defining **who can read which secrets, who can connect to which machines, and who is allowed to deploy to which environment**.

After this lesson, you will be able to:

- Separate inventories and environment-specific variable files while still reusing roles.
- Use Ansible Vault with distinct password sources for `dev`, `staging`, and `prod`.
- Design SSH/`become` privileges, CI/CD permissions, approval mechanisms, and secret access following least privilege.
- Recognize the limits of `--limit`, tags, environment variable names, vault IDs, and `no_log`.
- Execute a testing, deployment, and access-revocation workflow without leaking secrets to other environments.

## 1. Which Layers Need to Be Separated?

**Environment separation** is not just creating three `inventory.ini` files. A deployment also involves caller identity, secrets, connectivity, host scope, privilege escalation, and logging systems.

| Control Layer | Dev | Staging | Production |
| --- | --- | --- | --- |
| Inventory | Dev hosts and groups | Staging hosts and groups | Prod hosts and groups |
| Config variables | Dev URLs, endpoints, feature flags | Test data close to production | Production endpoints and policies |
| Application secrets | Dev tokens/accounts | Staging tokens/accounts | Dedicated prod tokens/accounts |
| Ansible Vault password | Dev decryption key | Staging decryption key | Dedicated prod decryption key |
| Connection identity | Dev SSH account/keys | Staging identity | Prod identity, stricter permissions |
| CI/CD permissions | Runs under dev project permissions | QA/release team | Authorized individuals/teams, with approvals |
| Logs and artifacts | Managed under dev data rules | Managed under staging rules | Restricted access and retention per prod policy |

The practical goal is: **permissions granted for dev do not automatically allow a person to read or modify prod**. This must be enforced across multiple independent layers, including the secret store, target host accounts, network, CI system, and organizational access governance.

### Three Distinct Permissions to Distinguish

1. **Repository read access:** ability to view playbooks, roles, and encrypted Vault files.
2. **Secret decryption access:** holding the Vault password or permission to fetch secrets from the appropriate secret store.
3. **Target modification access:** having valid connectivity, host/`become` privileges, and permission to run the pipeline.

A person may read the repository while **not** having permission to decrypt prod. Likewise, possessing a Vault password **does not inherently** allow SSHing to prod hosts; these are separate permissions. However, if a person holds both the secret and a strong connection identity, the risk increases significantly.

Ansible Vault encrypts data at rest, **it is not an identity and access management (IAM) system**. The `dev`/`prod` labels in vault IDs do not replace Git, CI, SSH, or secret manager permissions.

## 2. Directory Pattern for Shared Code, Separate Data

For a relatively small project, you can keep shared roles and playbooks while splitting inventories into dedicated directories:

```text
ansible-project/
├── inventories/
│   ├── dev/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── all/
│   │           ├── common.yml     # No secrets
│   │           └── vault.yml      # Encrypted with dev password
│   ├── staging/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── all/
│   │           ├── common.yml
│   │           └── vault.yml      # Encrypted with staging password
│   └── prod/
│       ├── hosts.yml
│       └── group_vars/
│           └── all/
│               ├── common.yml
│               └── vault.yml      # Encrypted with prod password
├── roles/
│   └── example_app/
│       ├── tasks/main.yml
│       └── templates/app.env.j2
└── site.yml
```

When run against a single inventory source, Ansible loads variables from `group_vars/` alongside that inventory. As a result, the same `app_db_password` variable holds different values between dev and prod without **the role needing hardcoded statements to read a specific secret file**.

Note: the `group_vars/all/` path here belongs to **each environment's inventory directory**. Do not put `prod` secrets into a project-wide `group_vars/all` if the goal is to load them only when prod is selected. Never supply multiple environment inventories at once in a single run unless intentionally designed with clear justification; identically named variables and groups can merge unexpectedly.

### 2.1. Per-Environment Inventory

**`inventories/dev/hosts.yml`**

```yaml
---
all:
  children:
    app:
      hosts:
        app-dev-01:
          ansible_host: 192.0.2.11
```

**`inventories/prod/hosts.yml`**

```yaml
---
all:
  children:
    app:
      hosts:
        app-prod-01:
          ansible_host: 198.51.100.21
        app-prod-02:
          ansible_host: 198.51.100.22
```

These addresses come from IP blocks reserved for documentation, not real servers. The staging inventory is organized similarly with dedicated staging hosts.

Sharing the `app` group allows the playbook to use `hosts: app` across all environments. The operator selects **exactly one inventory** corresponding to the target environment. Separating inventories reduces mistakes, but **does not by itself prevent** someone with sufficient permissions from picking the wrong inventory or deliberately selecting another one.

### 2.2. Separating Regular Configuration from Secrets

**`inventories/dev/group_vars/all/common.yml`**

```yaml
---
deployment_env: dev
app_service_url: https://app.dev.example.org
app_db_host: db.dev.example.org
app_db_user: example_app_dev
```

**`inventories/prod/group_vars/all/common.yml`**

```yaml
---
deployment_env: prod
app_service_url: https://app.example.org
app_db_host: db.prod.example.org
app_db_user: example_app_prod
```

These values are illustrative only; if usernames, hostnames, or URLs in your organization are also classified as sensitive, protect them according to policy. The `deployment_env` value helps verify and display operational context; **it is not a security credential** because callers can override variables using Ansible's variable precedence mechanism.

**`inventories/dev/group_vars/all/vault.yml`**, in plaintext *only while editing prior to encryption*, might contain:

```yaml
---
app_db_password: "example-dev-value-only"
app_api_token: "example-dev-token-only"
```

For production, the corresponding content must be **dedicated production secrets**, never reusing dev values. The strings above are dummy data for learning purposes.

Configuration separation principles:

- Put low-sensitivity variables needing frequent review into `common.yml`.
- Put secrets into an encrypted `vault.yml` or fetch them at runtime from a secret manager.
- Keep the same **input variable names** for the role, changing only the **values** per environment.
- Never place real secrets in `roles/example_app/defaults/main.yml` or commit them in plaintext.

## 3. Encrypting Data at Rest with Separate Vault Passwords

Ansible Vault supports encrypting entire files or individual values. In this example, each environment has a `vault.yml` file encrypted as a whole with an independent password.

### 3.1. Creating Vault Files per Environment

From the project directory with parent folders already created:

```bash
# Enter only dummy secrets or secrets legitimately provisioned for dev
ansible-vault create \
  --vault-id dev@prompt \
  inventories/dev/group_vars/all/vault.yml

# Create a separate file with an independent staging password
ansible-vault create \
  --vault-id staging@prompt \
  inventories/staging/group_vars/all/vault.yml

# Create a separate file with an independent production password
ansible-vault create \
  --vault-id prod@prompt \
  inventories/prod/group_vars/all/vault.yml
```

`create` opens an editor to enter content and saves an encrypted version. The shell examples above use `\` for line continuation in Unix shells; in PowerShell, write each command on **a single line** without using `\` to continue lines.

Afterward, read or edit the file via Vault only when authorized:

```bash
ansible-vault view --vault-id dev@prompt inventories/dev/group_vars/all/vault.yml
ansible-vault edit --vault-id dev@prompt inventories/dev/group_vars/all/vault.yml
```

`view` displays plaintext in the terminal; avoid running it when the terminal is being recorded or shared. Editors may also create temporary/swap files or copies, so the editing environment must be controlled.

### 3.2. Vault ID Is a Label, the Password Is the Secret

A Vault file may have a header similar to:

```text
$ANSIBLE_VAULT;1.2;AES256;prod
<encrypted content omitted>
```

`prod` is a **vault ID label** that helps Ansible identify the right password source at runtime, not proof that the user is authorized for production. By default, password matching behavior may try passwords from other labels as well. You can configure `vault_id_match = True` under `[defaults]` in `ansible.cfg` to require label matching when selecting a password source:

```ini
[defaults]
vault_id_match = True
```

This setting is an operational check to reduce choosing the wrong password source, **not a security boundary**: someone holding the actual password can still decrypt the data if they control a decryption environment. To segregate permissions, you must use **different passwords**, protect how they are provisioned, and manage access rights.

| Practice | Benefit | Limitation |
| --- | --- | --- |
| One Vault password per environment | Reduces scope of exposed data if one password leaks | Does not protect decrypted data in flight/at runtime |
| Vault IDs `dev`, `staging`, `prod` | Easy identification of password sources | Does not authenticate users or replace IAM |
| Provision prod password only to prod jobs | Limits people and processes able to decrypt prod | Must control who can edit jobs/pipelines |
| Keep passwords outside Git | Repo readers do not simultaneously hold keys | Secret store/runner must still be protected |
| Restrict read access and secret lifetimes | Reduces exposure surface | Requires revocation, monitoring, and auditing processes |

Never store Vault passwords alongside ciphertext, in `group_vars`, Git history, environment variables printed to logs, or CLI arguments visible in process lists. In CI, a secret manager or CI-protected secret mechanism can provide short-lived passwords to authorized runners.

## 4. Shared Code, Separate Secrets: Role Example

Suppose the `example_app` role configures an environment file for a service. The same code runs across all environments, receiving data from `group_vars` of the selected inventory.

**`site.yml`**

```yaml
---
- name: Manage application configuration
  hosts: app
  gather_facts: true
  become: true

  roles:
    - example_app
```

**`roles/example_app/tasks/main.yml`**

```yaml
---
- name: Verify required variables are provided
  ansible.builtin.assert:
    that:
      - deployment_env is defined
      - deployment_env in ['dev', 'staging', 'prod']
      - app_db_password is defined
      - app_db_password | length > 0
      - app_db_host is defined
    fail_msg: "Missing environment configuration or application secrets"
  no_log: true

- name: Create example configuration directory
  ansible.builtin.file:
    path: /etc/example-app
    state: directory
    owner: root
    group: root
    mode: "0700"

- name: Write application configuration file containing secrets
  ansible.builtin.template:
    src: app.env.j2
    dest: /etc/example-app/app.env
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
```

**`roles/example_app/templates/app.env.j2`**

```jinja2
# Managed by Ansible
APP_ENV={{ deployment_env }}
APP_DB_HOST={{ app_db_host }}
APP_DB_USER={{ app_db_user }}
APP_DB_PASSWORD={{ app_db_password }}
```

This snippet illustrates variable flow, not a complete production application template. `/etc/example-app/app.env` holds **plaintext** on the target machine after rendering. Adjust file and directory ownership/permissions for the actual account running the application; for instance, `root:root` and `0600` work when only root reads the file, but **will not work** if the application runs under an unprivileged account lacking read access. Furthermore, if values contain special characters or newlines, implement proper encoding/escaping for the configuration file format used by the application.

`no_log: true` and `diff: false` help reduce the risk of leaking secrets via task results and diffs. They do not encrypt plaintext on the managed node, do not block every custom callback plugin, do not protect backup files, and do not replace filesystem permissions.

**Design point:** the role uses the same `app_db_host`, `app_db_user`, and `app_db_password` variables across all three environments. The role contains no `if env == prod` branch to fetch prod keys on its own, and does not grant itself production access.

## 5. How Should Permissions Be Separated by Environment?

### 5.1. Decryption and Secret Store Permissions

Git read access does not equate to prod password access. Consider this reference model:

| Role | Dev Vault | Staging Vault | Prod Vault | Production Deploy Permission |
| --- | --- | --- | --- | --- |
| Application developer | When needed | Per assigned team | Not by default | No |
| QA engineer | As needed | When needed | Not by default | No |
| Production operations | As needed | As needed | Per job duties | Per approval/policy |
| Dev CI runner | Yes | No | No | No |
| Staging CI runner | No | Yes | No | No |
| Prod CI runner | No | No | Within job scope | Per approved pipeline |

This is a **reference model** and must be tailored to your organization. In particular, anyone able to edit pipelines and run them under a prod identity can cause major impact even without directly viewing prod passwords; protect pipeline editing, approval, and triggering workflows alike.

### 5.2. SSH/WinRM Identities and Managed Node Permissions

To deploy, Ansible needs to connect to target hosts. Segregate connection accounts or identities:

- Use a dev deploy identity that can only log into dev hosts; likewise for staging and prod.
- Control SSH keys, host-key verification, bastion hosts, and network policies per environment.
- Restrict `sudo`/`become` privileges to tasks that genuinely require elevation; avoid granting unrestricted admin rights by default when policy allows narrowing them.
- Revoke account permissions, keys, and secrets when operators change roles or leave the project.

`ansible_user` can be declared per inventory, but who is allowed to SSH and `become` is enforced by the host, directory/IAM, and sudo configuration; **changing an inventory variable name does not create real authorization**.

On Windows, the same principles apply to WinRM/PSRP or the corresponding connection mechanism. Windows permissions and connection mechanisms must be tested separately.

### 5.3. CI/CD Execution Permissions and Production Approvals

In CI/CD environments, do not use a single runner holding all secrets for every job. A safer pattern is:

```mermaid
flowchart TD
    SRC["Shared Ansible code: playbook + role"] --> D["Job deploy-dev"]
    SRC --> S["Job deploy-staging"]
    SRC --> P["Job deploy-prod: requires authorization/approval"]
    D --> DV["Dev inventory + Dev Vault + dev identity"]
    S --> SV["Staging inventory + Staging Vault + staging identity"]
    P --> PV["Prod inventory + Prod Vault + prod identity"]
    DV --> DH["Dev hosts only"]
    SV --> SH["Staging hosts only"]
    PV --> PH["Prod hosts only"]
```

Key requirements:

1. **Jobs are bound to fixed environments.** The production pipeline selects the prod inventory and prod identity from reviewed configuration, rather than relying purely on an arbitrary `ENV` string from the caller.
2. **Secrets are issued only to valid jobs.** Only authenticated, authorized jobs receive Vault passwords or prod secret access; the secret store must enforce this policy.
3. **Approvals exist where needed.** Branch protection, protected environments, required approvals, change windows, or equivalents depending on the CI platform.
4. **Runners and artifacts are controlled.** Avoid letting untrusted jobs share runners that hold production secrets; restrict who can view logs/artifacts, especially when playbooks handle secrets.
5. **Accountability tracking.** Record who triggered the run, which source/commit was deployed, which inventory was used, who approved, and the outcome.

UI approvals in CI are ineffective if unauthorized users can still use prod SSH keys directly or trigger pipelines with prod permissions from unprotected branches.

## 6. Running Ansible Against the Right Environment

Manual execution examples on a machine with Ansible and appropriate permissions:

```bash
# Check dev host list within play scope
ansible-playbook \
  -i inventories/dev/hosts.yml \
  site.yml --vault-id dev@prompt --list-hosts

# Dry-run expected changes in dev
ansible-playbook \
  -i inventories/dev/hosts.yml \
  site.yml --vault-id dev@prompt --check

# Execute in dev after checking
ansible-playbook \
  -i inventories/dev/hosts.yml \
  site.yml --vault-id dev@prompt
```

For staging, swap in the staging inventory and staging password source:

```bash
ansible-playbook \
  -i inventories/staging/hosts.yml \
  site.yml --vault-id staging@prompt --check
```

For prod, execution should happen from an authorized runner or deployment workflow. When manual operation is permitted, the command must select the right environment:

```bash
# Illustrative only; requires valid production deployment authorization
ansible-playbook \
  -i inventories/prod/hosts.yml \
  site.yml --vault-id prod@prompt --list-hosts

# Run on a canary host in the prod inventory
ansible-playbook \
  -i inventories/prod/hosts.yml \
  site.yml --vault-id prod@prompt --limit app-prod-01 --check
```

If using Windows PowerShell, write each example as a single-line command instead of Unix shell `\` line continuations.

**Important warning about flag purposes:**

| Mechanism | What Does It Help With? | What Does It NOT Guarantee? |
| --- | --- | --- |
| `-i inventories/prod/hosts.yml` | Selects the inventory source for the run | Does not prove the caller has production authorization |
| `--limit app-prod-01` | Narrows selected hosts within the inventory | Not an ACL; an authorized caller can pass a different limit |
| `--tags configure` | Selects tasks carrying a tag | Does not restrict access to secrets or hosts |
| `--vault-id prod@prompt` | Specifies a decryption source labeled prod | Label does not authenticate the caller's identity |
| `--check` | Simulates changes where modules support it | Does not reliably simulate every side effect or prove safety |
| `no_log: true` | Reduces sensitive output in task results | Does not encrypt secrets on target hosts or prevent all leaks |

A `--list-hosts` check helps operators catch an accidental wrong inventory; in a good pipeline, the system must also **enforce** that dev jobs cannot reach prod even if someone modifies the command.

Do not add `--diff` by default to tasks generating files containing secrets: diffs can include sensitive contents. For those tasks, use `diff: false`, `no_log: true`, and control artifacts/logs.

## 7. Real-World Risk Scenarios

### Scenario A — One Vault Password Used for Every Environment

The operations team uses the same password to encrypt `dev-vault.yml` and `prod-vault.yml`, changing only the `dev`/`prod` labels. When a newcomer receives the dev password to test an app, cryptographically they also hold the key to decrypt prod data encrypted with the same password, provided they can read the ciphertext.

**Remediation:** create independent Vault passwords per environment, segregate provisioning permissions, and consider rotating prod keys if a shared password was exposed outside its scope. Changing only the vault ID label does not fix key reuse.

### Scenario B — Dev Pipeline Holds Production SSH Credentials

Dev and prod secrets are separated, yet the dev runner holds an SSH key able to log into prod hosts. A commit modifying the inventory or `-i` flag could cause a dev job to target production if no extra controls exist.

**Remediation:** issue distinct deploy identities per environment, apply appropriate host/network and sudo policies; dev jobs must never receive prod connection permissions. Pin allowed inventories inside protected pipelines.

### Scenario C — Production Secrets Leaked in Logs

A prod job legitimately decrypts Vault and then runs a task:

```yaml
- name: Never print sensitive values
  ansible.builtin.debug:
    var: app_db_password
```

The password can appear in plaintext in stdout and CI logs. The data in Git remains encrypted, yet **runtime output exposed the secret**.

**Remediation:** remove debug tasks containing secrets; set `no_log: true` on sensitive tasks; restrict who can view logs/artifacts; and revoke/rotate exposed credentials. Changing only the Vault password does not revoke the application password.

### Scenario D — Passing Two Inventories with Overlapping Group Names Simultaneously

An operator runs:

```bash
# Out-of-scope example: intentionally merging dev and prod inventories
ansible-playbook \
  -i inventories/dev/hosts.yml \
  -i inventories/prod/hosts.yml \
  site.yml
```

Both inventories contain the `app` group, which can cause the play to target both dev and prod hosts. If both sides define overlapping variable names, combining inventory sources and variable loading becomes even harder to predict. Separating directories **does not guarantee** isolation if a caller actively mixes inventories.

**Remediation:** design one job per environment, use controlled inventory sources, verify `--list-hosts`, provision environment-specific network/SSH permissions, and enforce constraints at the CI layer.

### Scenario E — Revoking Git Access While Forgetting Secret Access

A team member leaves the production group. Repository permissions are revoked, but access to the secret manager, SSH bastion, or CI runners remains intact.

**Remediation:** revoke **every access path**: organization accounts, secrets, vault passwords, SSH keys/certificates, approval rights, and job trigger permissions; audit issued tokens and perform rotation based on risk assessment.

## 8. Operational Workflow When Adding or Rotating a Secret

When adding a new secret variable, such as `app_api_token`, follow this workflow:

1. **Define scope.** Does the token serve dev, staging, or prod? Which service uses it, who can issue/revoke it, and what is its expected lifetime?
2. **Issue dedicated tokens.** Create per-environment tokens with least privilege; avoid sharing one token across three environments.
3. **Store in the proper source.** Encrypt into the corresponding `vault.yml` or use a secret manager; verify no plaintext remains in Git, logs, or temporary files.
4. **Wire the variable to the role.** Use one stable variable name in tasks/templates; apply `no_log` and appropriate file permission policies where the secret is consumed.
5. **Test in lower environments.** Verify inventory, syntax, canary, connectivity permissions, and application behavior; remember `--check` does not prove every operation succeeds.
6. **Deploy with authorization.** Approve staging/prod per process; CI supplies the right secret and right identity to the job.
7. **Monitor and revoke.** Ensure you know how to revoke the token at the issuing system, update encrypted data, and check for copies after an incident.

### Rotation: Rotating Encryption Keys vs. Rotating Application Secrets

There are at least two distinct cases:

- **Rotating the Ansible Vault password:** re-encrypt the file with the new Vault password, e.g., using `ansible-vault rekey`; update the secret store/runner and revoke old password distribution paths.
- **Rotating a database password or API token:** rotate or revoke the credential at the issuing system, update the encrypted value, and redeploy the service. `rekey` **does not** automatically change the database password stored inside Vault.

If a secret was committed in plaintext and only encrypted later, encrypting in a new commit does not remove earlier copies from Git history or backups. Assess and respond under your incident response process, and rotate the actual credential.

## 9. Environment Separation Audit Checklist

Before considering environments separated, verify each question:

| Question | Expectation |
| --- | --- |
| Do dev and prod share the same Vault password? | **No**; separate decryption keys and provisioning permissions. |
| Can someone with dev-only access read prod secrets via CI or a secret manager? | **No**, unless explicitly authorized. |
| Does the dev runner have SSH/WinRM and `become` access to prod? | **No**, per environment separation policy. |
| Can prod jobs run from untrusted branches or pull requests? | **No**; enforce configuration protection and proper approvals. |
| Could a command accidentally merge inventories across environments? | Must enforce selecting **one** environment and verify scope. |
| Can encrypted secrets be printed into output after decryption? | Must review tasks, callbacks, templates, logs, `no_log`, and `--diff`. |
| Is it recorded who ran a job, which inventory, and which code revision? | Maintain an audit trail with appropriate viewing rights and retention. |
| Can you revoke Vault passwords, application credentials, and target host accounts? | Have an assigned owner process and post-revocation verification. |

**Note:** a checked-off checklist does not replace live testing on your organization's infrastructure. Access controls must be **enforced** by identity infrastructure, networks, hosts, and the CI platform, not merely by conventions in YAML.

## 10. Scenario Exercises

**Scenario 1.** Dev and prod use two `vault.yml` files but the same Vault password. Are secrets separated?

> **Suggested answer:** Not separated in terms of decryption access; anyone holding the password who can read the ciphertext can decrypt data for both environments. Independent passwords and separate provisioning permissions are needed.

**Scenario 2.** Someone can run `ansible-playbook -i inventories/prod/hosts.yml`, but lacks prod SSH keys and the prod Vault password. Can they deploy to production?

> **Suggested answer:** Simply selecting the inventory path does not grant privileges; they still lack the ability to decrypt data and/or connect to hosts. Effective permissions depend on enforcement layers across the controller, Vault/secret manager, SSH, target hosts, and CI.

**Scenario 3.** The dev pipeline gets its own dev Vault, yet uses a shared service account with rights to modify every host. Where is the weakness?

> **Suggested answer:** Connection identity and service account privilege scope. You must separate credentials and restrict permissions on the machines, not just separate Vault files.

**Scenario 4.** Why are `deployment_env: prod` and `--limit app-prod-01` insufficient to protect production?

> **Suggested answer:** Variables and CLI flags are scope-control parameters, not authentication/authorization mechanisms. Anyone allowed to run the command can change them; systems must enforce access policies outside the playbook.

**Scenario 5.** A production token leaked in CI logs. You only run `ansible-vault rekey`. Is the incident resolved?

> **Suggested answer:** No. The leaked token remains valid until revoked/rotated at the issuing system. You must handle logs, copies, viewing permissions, update the new token in Vault, and redeploy.

**Scenario 6.** QA needs to test staging but must not read prod. Propose reasonable boundaries.

> **Suggested answer:** Separate staging inventory, separate staging Vault password; QA only receives identities to access staging hosts or run staging jobs, never prod secrets/credentials; prod workflows remain restricted to authorized users or runners.

## 11. Key Takeaways

- **Same roles/playbooks, different inventories and data:** enables configuration reuse without reusing credentials across environments.
- **Each environment has its own secrets and decryption source:** Vault protects encrypted data at rest; vault IDs are labels, not access control.
- **Permission separation must be genuinely enforced:** secret stores, SSH/WinRM, `become`, networks, CI/CD, and approvals must all constrain access.
- **Scope-selection flags are not ACLs:** `-i`, `--limit`, `--tags`, and `deployment_env` coordinate execution; they do not replace identity controls.
- **Plaintext exists during deployment:** guard logs, templates, files on managed nodes, backups, and read permissions; `no_log`/`diff: false` are supporting layers only.
- **Have a revocation plan:** rotating Vault passwords and rotating application secrets are two distinct tasks.

References: [Ansible — Inventory](https://docs.ansible.com/ansible/latest/inventory_guide/intro_inventory.html), [Ansible — Variables and facts](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_vars_facts.html), [Ansible — Vault guide](https://docs.ansible.com/ansible/latest/vault_guide/index.html), [Ansible — Managing vault passwords](https://docs.ansible.com/ansible/latest/vault_guide/vault_managing_passwords.html), [Ansible — Controlling playbook execution](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_startnstep.html).

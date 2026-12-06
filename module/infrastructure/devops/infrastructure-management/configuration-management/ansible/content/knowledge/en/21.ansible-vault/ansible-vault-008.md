# Integrating Ansible Vault into Local Runs, CI, and Control Platforms

## 1. The Problem to Solve

Ansible playbooks often need database passwords, API keys, credentials, or other sensitive variables to configure infrastructure. If stored directly in `group_vars`, `host_vars`, or roles and pushed to Git, anyone with repository read access can see the secrets. **Ansible Vault** enables encrypting files or variable values while allowing Ansible to decrypt them during playbook execution using the right Vault password.

In the infrastructure configuration management path with Ansible, after learning inventories, playbooks, roles, and Jinja2 variables, the next step is ensuring **the same encrypted content can be used properly on a local workstation, CI systems, and Automation Controller/AWX**. The primary difference across the three environments is *who supplies the decryption key, where the key is held, and who is permitted to trigger its use*.

By the end of this lesson, you can:

- Design where to store Vault data and distinguish encrypted content from decryption passwords.
- Create and use Vault files in a playbook run from a local control node.
- Supply Vault passwords to CI without placing them in the repository or commands printed to logs.
- Attach a Vault credential to a job template in Automation Controller/AWX.
- Audit access permissions, operate multiple environments, troubleshoot errors, and plan password rotation.

**Boundary to understand:** Vault protects data **at rest** inside encrypted files. When a playbook decrypts it for use, the value becomes plaintext in process memory and can be written to target machines or leaked via logs if tasks are configured carelessly. Vault does not automatically replace authorization, SSH transport security, centralized secret management, or access auditing.

## 2. Three Components in the Integration Flow

| Component | Function | Suitable Storage Location |
|---|---|---|
| Encrypted file/value | Holds sensitive variables as ciphertext, usually starting with `$ANSIBLE_VAULT;...` | Access-controlled Git repository, project artifacts |
| Vault decryption password/key | Lets Ansible open ciphertext to use variables | Secret manager, CI secret store, Vault credential on Controller, or operator entry |
| Playbooks, inventories, roles | Reference decrypted variables during execution | Automation code repository |

A Vault password is not an SSH password to a managed node. In a single run, the system may require **both credentials to connect to target hosts and credentials to decrypt Vault files**. Each type has its own purpose and lifecycle.

```mermaid
flowchart TD
    R[Repository: playbooks + encrypted Vault files] --> E[Ansible runtime]
    K[Vault password from secure source] --> E
    E --> D[Decrypt variables in memory]
    D --> T[Tasks and Jinja2 consume variables]
    T --> H[Managed hosts over authenticated connections]
```

**Vault IDs** such as `dev` or `prod` are labels that help Ansible select the corresponding decryption secret. The label name itself **is not a security layer**; protection depends on the actual password, storage, and usage permissions. For environments with distinct sensitive data, use separate passwords and separate authorization workflows.

## 3. Illustrative Project Structure

Suppose you need to deploy application configuration to the `appservers` group in production. One layout could be:

```text
ansible-project/
├── inventory/
│   └── production/
│       ├── hosts.yml
│       └── group_vars/
│           └── appservers/
│               └── vault.yml        # Content encrypted with Ansible Vault
├── templates/
│   └── app-config.json.j2
└── site.yml
```

Inventory declaring target machines (example addresses use the documentation IP range):

```yaml
# inventory/production/hosts.yml
all:
  children:
    appservers:
      hosts:
        app01.example.test:
          ansible_host: 192.0.2.10
```

`inventory/production/group_vars/appservers/vault.yml` sits under `group_vars` for the `appservers` group. When a playbook uses this inventory, Ansible can load the group's variables by convention. The Vault file should contain secret variables for the group; ordinary values like ports, service names, and config paths can live in unencrypted variable files for easy change review.

Example of a variable **entered inside the Ansible Vault editor**:

```yaml
# Logical content before Vault encryption; never commit in this form.
vault_app_db_password: "<enter real password inside Vault editor>"
```

In the repository, the encrypted file is no longer directly readable YAML; instead, it contains the `$ANSIBLE_VAULT;...` header and encrypted data. Do not create a separate plaintext file in the repository just to prepare for encryption when the workflow allows entering directly via `ansible-vault create`.

JSON template using the decrypted variable:

```jinja2
{# templates/app-config.json.j2 #}
{
  "database": {
    "username": "app",
    "password": {{ vault_app_db_password | to_json }}
  }
}
```

The `to_json` filter produces a valid JSON string even when the password contains quotes or special characters. The configuration file generated on the managed node **contains the plaintext value**, so assign appropriate filesystem permissions and review backup protection on target machines.

Playbook using the template:

```yaml
# site.yml
---
- name: Deploy application configuration
  hosts: appservers
  become: true
  tasks:
    - name: Write configuration containing sensitive info
      ansible.builtin.template:
        src: templates/app-config.json.j2
        dest: /etc/myapp/app-config.json
        owner: root
        group: root
        mode: "0600"
      no_log: true
```

This example assumes `/etc/myapp` already exists and the runtime has write permissions. In real systems, a role creates the directory first, identifies the service user needing to read the configuration, and applies least-privilege permissions. `no_log: true` avoids exposing sensitive task details in Ansible output, though it does not protect the resulting file on the target machine or data logged by the application itself.

## 4. Local Execution: Operator Enters the Password

### 4.1. Creating the Encrypted File

From the project root directory, prepare the directory structure first and then run:

```bash
ansible-vault create \
  --vault-id prod@prompt \
  inventory/production/group_vars/appservers/vault.yml
```

Ansible asks for a Vault password and opens an editor to enter YAML like the example in section 3. Upon saving and closing, the file is written in encrypted form. The Vault password must be stored in the operations team's secure secret store; if the password is lost and no valid copy exists, **the content cannot be decrypted by asking Ansible**.

Common operations:

```bash
# Edit encrypted contents through the Vault editor.
ansible-vault edit \
  --vault-id prod@prompt \
  inventory/production/group_vars/appservers/vault.yml

# View only in a private terminal when authorized to read secrets.
ansible-vault view \
  --vault-id prod@prompt \
  inventory/production/group_vars/appservers/vault.yml
```

`view` prints decrypted data to the terminal; do not run it in logged pipelines or screen-sharing sessions. While `edit` runs, the editor may create temp files containing plaintext; use a trusted machine and verify permissions, temp directories, and swap/backup policies per organizational requirements.

### 4.2. Running the Playbook with a Vault Password

```bash
# Check syntax with the matching Vault ID.
ansible-playbook \
  -i inventory/production/hosts.yml \
  site.yml \
  --vault-id prod@prompt \
  --syntax-check

# Preview changes on an authorized environment.
ansible-playbook \
  -i inventory/production/hosts.yml \
  site.yml \
  --vault-id prod@prompt \
  --check

# Deploy after evaluating and approving changes.
ansible-playbook \
  -i inventory/production/hosts.yml \
  site.yml \
  --vault-id prod@prompt
```

The commands above use `prod@prompt`, meaning the operator is asked for the password when Ansible needs to decrypt. The playbook runner still needs valid SSH or connection plugin access and `become` privileges. `--syntax-check` does not replace functional testing, and `--check` only simulates up to what modules support; it does not prove deployment will succeed. Carefully evaluate `--diff` because diffs of sensitive content can be written to output; do not enable it indiscriminately for secret-handling tasks.

### 4.3. Using a Password File or Password-Providing Script

In controlled environments, the CLI can use a file holding the Vault password or an executable script returning the password over standard output:

```bash
# Illustrative path to a protected password file.
ansible-playbook -i inventory/production/hosts.yml site.yml \
  --vault-id prod@/secure/path/prod-vault-password.txt

# Or a script reading the secret from an authorized store.
ansible-playbook -i inventory/production/hosts.yml site.yml \
  --vault-id prod@/secure/path/get-vault-password.sh
```

Do not store `prod-vault-password.txt` in the repository, do not grant world-readable permissions, and do not log the password. If using a script, **stdout must contain only the password**; error messages should go to stderr without revealing contents. The script must have controlled execute permissions and authenticate properly with the secret store. Paths in the examples are placeholders only, not existing paths.

Beyond `--vault-id`, Ansible also supports `--ask-vault-pass` for simple single-password cases, or `--vault-password-file` when configurations do not use multiple Vault IDs. For `dev`/`prod` environments, set explicit Vault IDs to reduce the chance of using the wrong secret.

## 5. Integrating Vault in CI: No Interactive Password Entry

CI runners typically lack an interactive terminal for typing passwords. Therefore, **CI must receive the decryption password from its secret management feature or an approved secret manager at runtime**. The repository contains only encrypted files and playbooks. Avoid three common mistakes: hardcoding passwords in pipeline YAML, putting passwords in CLI arguments, and printing all environment variables to logs.

### 5.1. CI Deployment Flow

```mermaid
flowchart LR
    G[Git: playbooks + Vault ciphertext] --> C[CI runner]
    S[CI secret store] --> J[Authorized job environment variable]
    J --> F[Private temporary file on runner]
    F --> C
    C --> A[ansible-playbook --vault-id]
    A --> P[Approved check or deployment]
    C --> X[Clean up temp file on job exit]
```

Before running, operations should define: which jobs may read the `prod` secret, who can trigger jobs, which branches or environments deploy, whether runners are trusted, and how long logs/artifacts are retained. A test job from an untrusted pull request **should never automatically receive the production password**.

### 5.2. Example Step in GitHub Actions

The example below illustrates passing a secret named `PROD_ANSIBLE_VAULT_PASSWORD` into an execution step. The project assumes a `requirements-control.txt` pinning Ansible tool versions, a corresponding inventory, and target host connectivity authorized for the runner. The secret must be preconfigured in the GitHub Actions `production` environment or an appropriate secret scope.

```yaml
# .github/workflows/ansible-check.yml — illustrative example, not a file created in this lesson.
name: Ansible check with Vault

on:
  workflow_dispatch:

jobs:
  check-production:
    runs-on: ubuntu-latest
    environment: production
    steps:
      - name: Check out repository
        uses: actions/checkout@v4

      - name: Install Ansible at project-pinned version
        run: python -m pip install -r requirements-control.txt

      - name: Run check mode with Vault
        shell: bash
        env:
          VAULT_PASSWORD_FROM_CI: ${{ secrets.PROD_ANSIBLE_VAULT_PASSWORD }}
        run: |
          set -euo pipefail
          umask 077
          vault_password_file="$(mktemp)"
          trap 'rm -f "$vault_password_file"' EXIT
          printf '%s' "$VAULT_PASSWORD_FROM_CI" > "$vault_password_file"

          ansible-playbook \
            -i inventory/production/hosts.yml \
            site.yml \
            --vault-id "prod@$vault_password_file" \
            --check
```

In this example, the runner creates a temp file with default permissions restricted by `umask 077`. `printf` writes the secret from the environment variable to a file Ansible can read. `trap` deletes the temp file when the shell exits, even if `ansible-playbook` returns a normal error. This is a **runtime risk-reduction measure**, not a guarantee of physical disk erasure; prefer isolated, ephemeral runners and platform CI security policies.

Controls to enforce:

- `workflow_dispatch` enables manual triggering in the example. When adding commit/PR triggers, enforce secret-access conditions and approval policies; never issue the production Vault password to code from untrusted sources.
- `environment: production` only provides control if the repository has configured appropriate environment protection rules.
- `requirements-control.txt` is an assumed project filename; it should hold tested Ansible versions. When using collections outside `ansible.builtin`, also install pinned collections from `requirements.yml`.
- `--check` may require connecting to real hosts and still has limits; test on an appropriate inventory/lab before production use.
- Never enable shell debug (`set -x`), never `echo` the password, and never put the password file in caches, artifacts, or committed files.
- `no_log: true` must be placed on tasks risking secret exposure; also avoid storing ciphertext and decrypted logs side by side in artifacts.

### 5.3. Equivalents in GitLab CI, Jenkins, or Other Runners

Vendor-neutral principle: the CI system provides **a protected secret** to an authorized job, the job transfers the secret to a source Ansible reads (`--vault-id` or a secret script), and destroys the temporary source after execution. In GitLab, protected/masked CI variables or external Vault secrets are common; in Jenkins, credential binding and job authorization mechanisms; in container runners, check the lifetime of volumes and temporary filesystems. API names and configuration syntax vary by platform, yet secrets should never be placed into command arguments visible in process lists or pipeline logs.

Never rely solely on a CI platform's log-masking feature for complete safety: external tools, `debug` tasks, exception tracebacks, artifacts, or application logs can still disclose data if misconfigured.

## 6. Integrating Vault on Automation Controller and AWX

**Automation Controller** (in Red Hat Ansible Automation Platform) and **AWX** let you configure credentials so jobs use Vault passwords without requiring the job launcher to type them in a shell. Field names or menu positions may vary by version, while the core operational objects remain similar.

| Object | Function in This Example |
|---|---|
| Project | Syncs playbooks and encrypted Vault files from a repository or managed project source |
| Inventory | Defines the `appservers` group and permitted target hosts |
| Execution Environment | Provides `ansible-core`, collections, and runtime libraries |
| Machine credential | Provides authentication details to connect to managed hosts via SSH/WinRM |
| Vault credential | Supplies the Vault decryption password for the job and the corresponding Vault Identifier |
| Job Template | Binds project, inventory, playbook, execution environment, and credentials into one standardized run |

### 6.1. Configuring a Vault Credential

1. In the Controller/AWX UI, create a **Credential** of type **Vault**.
2. Give it a contextual name, such as `vault-production-app`, and enter the **Vault Password** from an approved secret store.
3. If the file was encrypted with `--vault-id prod@...`, set the **Vault Identifier** field to `prod` to match the label used in the encrypted content.
4. Restrict who can view, edit, or use the credential according to operations team roles; never share production credentials with untrusted test jobs.
5. Never copy passwords into **Extra Variables**, survey fields, logs, or project configuration files.

When separating `dev` and `prod`, maintain separate credentials and usage policies. The Vault ID label helps route credentials; a properly labeled credential must still carry **the actual matching password** to decrypt successfully.

### 6.2. Attaching Credentials to a Job Template

1. Create or open the Job Template containing `site.yml` from the synced project.
2. Select the right inventory and execution environment with matching collections, plugins, and Ansible version.
3. Attach the **Machine credential** to connect to managed hosts and the **Vault credential** to decrypt data.
4. Configure `Privilege Escalation` as needed by the playbook; supply a separate `become` password if required by the environment.
5. Enable **Check** mode for the initial verification pass if your workflow and Controller version support it, inspect task logs and `changed` status, and only run Apply/Run once approved.

When the job runs, Controller prepares credentials for the runtime and Ansible uses the attached credential to open ciphertext. **There is no need to add Vault passwords to the repository or put `--vault-id prod@prompt` inside playbooks.** If the job fails at decryption, inspect the attached credential, Vault Identifier, and ciphertext format; if SSH fails, inspect the Machine credential separately.

### 6.3. Reproducibility and Operational Authorization

- Use pinned project revisions and execution environments to minimize drift between jobs.
- Restrict who can launch jobs, edit credentials, edit inventories, and modify job templates. Someone permitted to launch a job using a Vault credential can indirectly cause the playbook to act on secrets; treat that permission like sensitive data access.
- Configure job history, auditing, and change approvals; prevent secrets from appearing in job stdout, event payloads, or external callbacks.
- Maintain a single Vault variable naming convention across local, CI, and Controller. When multiple Vault IDs are genuinely needed, configure the corresponding credentials and verify each decryption source.

## 7. Comparing the Three Execution Modes

| Criterion | Local Machine | CI Runner | Controller / AWX |
|---|---|---|---|
| Vault password source | Operator enters via `prompt` or local secret store | CI secret store / external secret manager | Platform-managed Vault credential |
| How supplied to Ansible | `--vault-id prod@prompt` or secure file/script | Temp file/script from job-provisioned secret | Attach Vault credential to Job Template |
| Access control over runs | Personal account permissions, repo/inventory access | Branch rules, environments, approvals, and job permissions | RBAC, Project, Inventory, Job Template, Credential |
| Prominent risks | Shell history, shared terminals, editor temp files | Runner or artifact leaks, untrusted PRs | Wrong credential attached, overly broad job permissions, sensitive logs |
| Verification | `ansible-playbook --syntax-check`, `--check` | Check job with scoped secret | Job Template Check mode, run events, and audit |

**Pattern to maintain:** One encrypted file can work across all execution environments if each uses the right Vault password. Distinct `dev`/`prod` environments should have separate ciphertext, Vault IDs, and access permissions; never reuse production passwords for pipeline convenience.

## 8. Managing Multiple Vault IDs and Password Rotation Workflows

When multiple secret groups exist, distinct Vault IDs can be declared. For example, a single run needing to open encrypted files belonging to both `dev` and `prod`:

```bash
ansible-playbook -i inventory/production/hosts.yml site.yml \
  --vault-id dev@/secure/path/dev-vault-password.txt \
  --vault-id prod@/secure/path/prod-vault-password.txt
```

This illustrates multi-Vault-ID syntax; in practice, do not supply both credentials if a job does not need them. Ansible can try supplied password sources to decrypt content; Vault ID labels assist priority selection, yet **labels do not replace authorization policies**. Limit secrets supplied to each job strictly to the minimum needed.

### Password Rotation Workflow

1. Identify all files and encrypted strings using the old password, including data in `group_vars`, `host_vars`, roles, and environment inventories.
2. Prepare the new password in the secret store and coordinate the rollout plan with CI/Controller. Control who is permitted to perform the operation.
3. Run `ansible-vault rekey` with the old and new keys per the syntax of your Ansible version; this operation **re-encrypts ciphertext** without changing the DB/API passwords inside.
4. Verify decryption with the new credential and run playbook checks. Update CI secrets and Controller Vault credentials at a synchronized cutover moment.
5. Revoke access to the old key once all jobs have migrated, and check scheduled jobs and recovery docs.

Do not change CI/Controller credentials before the encrypted data is converted—or vice versa—without coordination, because running jobs may fail to decrypt. For Vault password leak incidents, **rekeying files alone is insufficient**: evaluate the secrets stored inside ciphertext and rotate the underlying API/DB passwords if decryption exposure is possible.

## 9. Layered Troubleshooting

| Symptom | Likely Cause | Safe Verification Steps |
|---|---|---|
| Ansible reports missing Vault secret | Forgot `--vault-id` or job lacks attached Vault credential | Verify credential provisioning and job scope |
| `Decryption failed` | Wrong password, mismatched Vault ID, or corrupted encrypted data | Check ID, secret source, and file integrity; never print test passwords to logs |
| Works locally, fails in CI | Secret not granted to job, wrong variable name, or runner lacks file/script | Check environment policy, variable name, and exit code of file-creation step |
| Works in CI, fails in Controller | Job Template missing Vault credential or wrong credential attached | Compare Vault Identifier and attached credential against ciphertext |
| Decrypts, yet task reports variable undefined | Inventory/`group_vars` not loaded, wrong group, or wrong variable name | Check inventory layout and variable names without `debug`-printing secrets |
| SSH/WinRM connection error | Wrong connection credential or target host unavailable | Check Machine credential and connectivity; do not change Vault passwords randomly |
| Job exposes secret value | Task/lookup/template/debug or `--diff` emitted plaintext | Halt log propagation, handle incident, add `no_log`, and control artifacts |
| Same repo gives different results across environments | Different inventory, Vault credential, collection version, or EE | Compare runtime configuration, not only Git contents |

**Error analysis method:** First determine whether Ansible could read the encrypted file. If a key is missing or decryption fails, focus on Vault credentials/IDs. If decryption succeeds yet a variable is missing, inspect inventory loading rules and variable precedence. If a task ran but produced the wrong state, inspect the module, idempotency, target host permissions, and template content—that problem is not necessarily in Vault.

## 10. Operational Security Rules

1. **Commit only ciphertext.** Never commit password files, temp files, decrypted copies, secret-containing logs, or editor backups; inspect Git status before committing.
2. **Restrict decryption permissions.** Protect CI secrets, Vault credentials, and execution permissions on jobs carrying production secrets; apply least privilege.
3. **Do not pass secrets via CLI arguments.** Avoid patterns like `--extra-vars 'password=...'` or `echo ...` that put values into history/processes/logs; use protected secret sources.
4. **Minimize output disclosure.** Use `no_log: true` on sensitive tasks and avoid `debug` on password variables; evaluate the impact of `--diff`.
5. **Protect target machines.** Vault decrypts on the control node, yet secrets may be written to disk or passed into applications in plaintext; apply proper `owner`, `mode`, ACLs, backups, and logging.
6. **Separate environments and manage lifecycles.** Use separate Vault IDs, passwords, and permissions when needed; schedule key rotation and protect recovery plans.
7. **Run controlled runtime versions.** Use the same tested `ansible-core`, collections, and execution environments to reduce drift across local, CI, and Controller.

## 11. Practice Scenarios

### Scenario A: Local Development

**Prompt:** You have `vault.yml` encrypted with ID `dev`. A new team member needs to preview configuration changes without receiving the production password. What should be granted and how should they run it?

**Hint:** Grant repo access and the `dev` credential per policy, use `--vault-id dev@prompt` with the dev inventory, and run `--syntax-check` and `--check`. Do not supply the `prod` Vault credential without an authorized need.

### Scenario B: Non-Interactive CI

**Prompt:** A pipeline fails because `--vault-id prod@prompt` asks for password input. How do you fix the secret-provisioning path?

**Hint:** Configure a protected CI secret, supply it to the authorized job, create a restricted-permission temp file or secret-reading script, and invoke `--vault-id prod@<safe_path>`. Never place passwords in the repository, pipeline YAML, or output.

### Scenario C: Controller Decryption Failure

**Prompt:** Local execution succeeds with `prod@prompt`, but the Job Template fails to decrypt the Vault file. The job already connected to the managed node. What is the first check?

**Hint:** Check whether the Job Template has a Vault-type credential attached, whether the Vault Identifier matches `prod`, and whether the supplied password is correct. A working Machine credential only proves target host connectivity.

### Scenario D: Handling a Log Leak

**Prompt:** A task used a decrypted secret and wrote password details into CI logs. Does re-encrypting the Vault file completely resolve the incident?

**Hint:** No. You must handle the exposed logs/artifacts, assess and rotate the actual secrets (e.g., DB/API passwords) if compromised, then add `no_log`, control diffs, restrict log viewing permissions, and update change review workflows.

## 12. Production-Readiness Checklist

- [ ] Files with sensitive variables are genuinely encrypted; the repository holds no plaintext or password files.
- [ ] Vault IDs, file paths, and variable names align with the environment's inventory/playbooks.
- [ ] Local workflows have safe password entry or retrieval; no plaintext secrets passed on command lines.
- [ ] CI provisions secrets strictly to authorized jobs; runners, temp files, caches, logs, and artifacts are protected.
- [ ] Controller/AWX Job Templates attach the right Vault credential, Machine credential, inventory, and execution environment.
- [ ] Tasks handling sensitive data include output-exposure controls; destination files on hosts have appropriate permissions.
- [ ] Pre-deployment checks exist along with a way to verify actual runtime versions.
- [ ] Clear ownership is assigned for managing, rotating, revoking, and recovering Vault passwords.

**Conclusion:** Effective Ansible Vault integration requires coordinating **ciphertext in the project**, **separate decryption key sources per execution environment**, and **controlled usage permissions**. Locally, operators can use `prod@prompt`; in CI, jobs receive secrets from authorized stores; in Controller/AWX, jobs attach Vault credentials. Maintaining consistent variable naming, testing, and protection of both logs and target machines enables consistent multi-machine configuration automation without putting secrets into source code.

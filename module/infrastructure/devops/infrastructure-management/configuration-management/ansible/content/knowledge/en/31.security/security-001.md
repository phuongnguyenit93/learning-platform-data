# Applying Least Privilege on Control Nodes and Managed Nodes When Using Ansible

## 1. Why is least privilege especially important with Ansible?

Ansible can create users, edit system files, install packages, modify firewalls, control services, and access cloud APIs. The same playbook can run across dozens or hundreds of machines. If an automation account, SSH key, or credential is compromised, an attacker can leverage this very automation capability to amplify impact rapidly.

**The principle of least privilege** requires that every identity, program, and task be granted only **the permissions required**, with an appropriate **resource scope, duration, and purpose**. Applying this principle is not merely adding `become: false` to a playbook. You must examine the entire path: the job runner, control node, source code repository, execution environment, connection path, accounts on managed nodes, privilege escalation mechanisms, secrets, logs, and the APIs called by modules.

This lesson belongs to the **Security** chapter in the learning path for mastering infrastructure configuration automation with Ansible. Concepts covering inventory, connections, playbooks, modules, Jinja2, roles, collections, Vault, and pre-run change verification are placed within a consistent authorization model.

After completing this lesson, you will be able to:

1. Identify **identities and trust boundaries** from the operator down to the managed node.
2. Separate SSH/WinRM accounts, `become` privileges, Vault passwords, and cloud API permissions.
3. Design inventories and playbooks that escalate privileges only on the tasks that truly require it.
4. Understand the limitations of sudoers and why `become: true` is not a security boundary.
5. Reduce permissions on the control node, CI runners, and Automation Controller/AWX.
6. Verify access permissions, prevent secret leakage, and troubleshoot common authorization errors.

> **Illustrative environment:** Linux examples use a Debian/Ubuntu test host with SSH and `sudo`; addresses, hostnames, accounts, and private key paths are fictitious. Do not run examples that modify systems on production without prior authorization and testing.

## 2. Permission Model and Points to Protect

```mermaid
flowchart TD
    U[User / CI / Controller] -->|Job execution permission| C[Control node / Execution Environment]
    R[Repository + collections + playbook] -->|Executable code allowed| C
    S[Secret store / Ansible Vault] -->|Scoped credentials| C
    C -->|SSH / WinRM with dedicated user| H[Managed node]
    H -->|sudo / runas when needed| P[Privileged operations]
    C -->|Local or delegated task| A[Cloud / Kubernetes / registry API]
    C --> L[Job output / cache / artifacts]
```

In the diagram, there are multiple types of permissions that **must not be conflated**:

| Permission / Identity | Target | If Granted Too Broadly |
|---|---|---|
| User allowed to run jobs | Selecting playbooks, inventories, branches, and credentials | Can trigger dangerous operations across many machines |
| Control node OS account | Reading code, running Ansible, storing keys and logs | Can read secrets, modify playbooks, or hijack the SSH agent |
| SSH/WinRM account on managed node | Connecting and executing modules | Can read/modify data outside the application scope |
| Escalated privilege `become` / sudo / runas | Operations permitted at the administrative level | Can effectively become broad root/Administrator access |
| Vault password | Decrypting Ansible Vault data | Can read all secrets encrypted with the corresponding key |
| Registry/cloud/API credential | Accessing images, object storage, cloud, or clusters | Can operate on unrelated resources |
| Permission to view job logs and artifacts | Observing and diagnosing jobs | Can read sensitive data that was accidentally printed |

**Ansible Vault encrypts data at rest; it does not restrict how a secret is used after decryption.** Likewise, using an SSH key does not reduce the OS privileges of the account that the key allows logging into; both the connection identity and host-level permissions must be controlled.

### Three questions to answer before every change

1. **Who** is permitted to execute it? For example: an approved operations team, not every contributor with permission to open a pull request.
2. **What are they allowed to do on which resources?** For example: configuring `demo-app` on staging, not modifying the root account across all hosts.
3. **For how long and how is it verified?** For example: short-lived credentials used in an approved job, with an audit trail, revoked upon completion.

These are the three dimensions of least privilege: identity, scope, and permission lifecycle.

## 3. Permissions on the Control Node

The control node is where Ansible reads the inventory, resolves Jinja2 variables, loads roles/collections, invokes lookup plugins, maintains SSH connections, and often uses credentials to access cloud APIs. Anyone who can alter code executed on the control node can affect the secret sources granted to the job. Therefore, you must **secure the control machine itself before securing individual managed nodes**.

### 3.1. Use a dedicated operational account; do not run as root by default

- Create a dedicated identity for automation on the control node or run jobs in an isolated environment. Do not use the root account for all daily operations.
- Grant read access only to the project, SSH keys, configuration files, and required caches; do not allow other users to arbitrarily modify the code directory used by jobs.
- Restrict who can edit playbooks, inventories, roles, collection requirements, and pipeline definitions: these files determine what tasks execute on target hosts.
- Run shared environments with users/runners isolated by application group or trust level; do not use a single workspace writable by all projects.

Example of setting protective permissions for **an already-provisioned SSH key** on a Linux control node:

```bash
# Example path; do not put private keys into the repository.
chmod 700 "$HOME/.ssh"
chmod 600 "$HOME/.ssh/ansible_deploy_ed25519"
```

The commands above only set file permissions on the control node; you must also protect backups, the SSH agent, disks, and administrative access on the machine. Do not write private keys into `group_vars`, `host_vars`, or secrets inside workflow YAML. If using an SSH agent, restrict its socket, key lifetime, and who can access the agent.

### 3.2. Verify the target machine's identity

SSH encrypts the transport channel, but you must verify that you are connecting to **the right machine**. In a managed environment, prepare `known_hosts` or an SSH host CA verified through a trusted channel:

```ini
# ~/.ssh/config -- illustration on the control node
Host *.managed.example.test
    User ansible_deploy
    IdentityFile ~/.ssh/ansible_deploy_ed25519
    IdentitiesOnly yes
    StrictHostKeyChecking yes
    UserKnownHostsFile ~/.ssh/known_hosts
```

Do not resolve host key errors using `StrictHostKeyChecking=no`, `ANSIBLE_HOST_KEY_CHECKING=False`, or automatically accepting all keys. `ssh-keyscan` only collects public host keys over the network; **the result itself is unauthenticated**. You must compare the fingerprint against your inventory or a trusted administrative source before adding it to `known_hosts`.

### 3.3. Lock down dependency paths and executed content

A playbook can run code from collections, lookup plugins, custom modules, or `delegate_to: localhost`. On the control node:

- Only load dependencies from approved registries or mirrors; pin versions and verify the contents of Execution Environment images.
- Restrict write permissions to `ansible.cfg`, plugin/collection paths, invoked scripts, and CI workflows.
- Do not run playbooks from untrusted pull requests inside jobs granted production credentials.
- Restrict runner network egress and do not mount the Docker socket, SSH directory, or cloud credentials into jobs that do not need them.
- Monitor read access to `ANSIBLE_CONFIG`, temporary directories, and callback/log outputs.

An EE container stabilizes dependencies, but **it does not create a security boundary on its own** if the container runs privileged, mounts sensitive credentials, or allows users to alter the image/entrypoint.

## 4. Managed Node: Login Identity Separate from Administrative Privileges

On Linux, a common pattern is a technical account such as `ansible_deploy` with a dedicated SSH key, while system operations requiring privileges use `sudo` granted according to policy.

| Task | Typical Privileges Needed | Should `become` Be Used? |
|---|---|---|
| Checking connectivity, reading public info | Regular SSH user | No |
| Writing files in a user-owned directory | Regular SSH user | No |
| Creating/editing root-owned `/etc/demo-app` | Root or appropriately granted admin rights | Usually yes |
| Installing packages via apt/dnf | Package management privileges | Usually yes |
| Controlling a systemd system service | Policy-defined service management rights | Usually yes, or narrow delegation |
| Reading private keys or secrets unrelated to the app | Outside normal deployment scope | **Do not grant** |
| Modifying users, sudoers, system-wide firewall | Sensitive administrative privileges | Only via a separately approved workflow |

Do not enable `PermitRootLogin yes` just because Ansible needs to modify root-owned files. Use a dedicated connection user and an evaluated privilege escalation mechanism. Do not share the same SSH key across all of production and staging if security boundaries require separation.

### Creating the deployment user and granting permissions properly

Creating the initial technical account is an **administrative bootstrap step** or a provisioning role executed using a separate credential. The following example illustrates the target attributes, **not a recommendation to run under a user that does not yet exist**:

```yaml
# Bootstrap task snippet on a Linux lab, executed by an authorized admin.
- name: Create automation account without local password
  ansible.builtin.user:
    name: ansible_deploy
    shell: /bin/bash
    create_home: true
    password_lock: true
    state: present

- name: Install approved deployment public key
  ansible.posix.authorized_key:
    user: ansible_deploy
    key: "{{ approved_deploy_public_key }}"
    state: present
    manage_dir: true
```

The `ansible.posix.authorized_key` module belongs to the **`ansible.posix`** collection, which must be installed at the proper version on the control node/EE. The `approved_deploy_public_key` variable contains only a verified **public key**; the private key must not be transferred to this host. `password_lock: true` locks Unix password authentication for the account, but does not replace SSHD configuration/policies governing key-based login, nor PAM/identity provider checks.

Administrators must still separately configure host group restrictions, user access, logging, account lifecycle, and sudo permissions. Never automatically create a user with an empty password and grant full sudo access.

## 5. Secure Inventory: Declare Connections, Not Secrets

An example YAML inventory containing group names and connection parameters, **without passwords or private key material**:

```yaml
# inventory/staging.yml
---
all:
  children:
    appservers:
      hosts:
        app01.managed.example.test:
          ansible_host: 192.0.2.10
        app02.managed.example.test:
          ansible_host: 192.0.2.11
      vars:
        ansible_connection: ssh
        ansible_user: ansible_deploy
        ansible_ssh_private_key_file: /secure/keys/staging-ansible-deploy
        ansible_become_method: sudo
```

The two IPs above are documentation addresses; the key path is only a **placeholder** that must be replaced with an authorized path in the Ansible runtime environment. When using Controller/AWX or a CI runner, keys can be supplied via a **Machine Credential** or secret injection; do not assume the key path exists inside an EE container.

Do not set `ansible_become: true` by default on a broad group if unnecessary. An `ansible_become` inventory variable can also affect precedence relative to play keywords; check Ansible's precedence rules and avoid conflicting configurations. For roles with privileged tasks, configure `become` transparently at the task/block/play scope as needed and verify actual execution results.

**Partitioning the inventory:** Separate staging/production, Linux/Windows, network zones, and specially privileged groups. Do not use an `all` group to assign admin credentials to every host unless strictly necessary. Dynamic cloud inventories must still control metadata sources, grouping, resource tags, and the cloud identity used to list hosts.

## 6. The `become` Privilege: Escalate Only on Tasks That Need Admin Rights

`become` is Ansible's **privilege escalation** mechanism. On Linux it typically uses `sudo`; on Windows it can use `runas` if supported and properly configured in the environment. Application levels include:

- `become: true` at the **play** level: applies by default to all tasks in the play, including those that do not need root.
- `become: true` at the **block** level: applies to tasks inside the block, unless overridden according to precedence.
- `become: true` at the **task** level: makes escalation explicit for a specific operation; usually easiest to review when few tasks require privileges.
- `become: false`: explicitly indicates a task requires no privilege escalation, especially for `delegate_to: localhost` or metadata-reading tasks.

Example of a play that runs as a regular SSH user and only uses sudo to write system files:

```yaml
# security-baseline.yml
---
- name: Manage a small application configuration with scoped escalation
  hosts: appservers
  gather_facts: false
  become: false
  serial: 1

  tasks:
    - name: Verify connection as unprivileged account
      ansible.builtin.ping:

    - name: Read current login account without escalation
      ansible.builtin.command: id -un
      register: login_user
      changed_when: false

    - name: Verify expected connection identity
      ansible.builtin.assert:
        that:
          - login_user.stdout == 'ansible_deploy'

    - name: Create root-owned application configuration directory
      ansible.builtin.file:
        path: /etc/demo-app
        state: directory
        owner: root
        group: root
        mode: '0755'
      become: true

    - name: Write public non-secret application configuration
      ansible.builtin.copy:
        dest: /etc/demo-app/app.conf
        content: |
          managed_by=ansible
          environment=staging
        owner: root
        group: root
        mode: '0644'
      become: true

    - name: Inspect configuration without root privileges
      ansible.builtin.stat:
        path: /etc/demo-app/app.conf
      register: deployed_config

    - name: Confirm expected owner and permissions
      ansible.builtin.assert:
        that:
          - deployed_config.stat.exists
          - deployed_config.stat.isreg
          - deployed_config.stat.pw_name == 'root'
          - deployed_config.stat.mode == '0644'
```

Prerequisites for the example to work: the managed node runs Linux with Python and appropriate sudo; the `ansible_deploy` user exists, authenticates via SSH successfully, and has been **granted the necessary escalation rights by an administrator**. Resource values contain no secrets, so `0644` is used only to illustrate a public configuration file; do not apply it to password, token, or private key files.

Every task with `become: true` is executed by Ansible under the elevated identity as granted by configuration. Setting `become: false` at the play level and enabling it on those two tasks helps prevent **accidentally** running check tasks or plugins as root, but it does not on its own restrict an account's privileges if sudoers already permits full root access.

### 6.1. Avoid granting root to an entire play just for one small task

```yaml
# Pattern prone to mistakes when every task inherits privileges:
- name: Run unrelated tasks with global privilege
  hosts: appservers
  become: true
  tasks:
    - name: Query a public service endpoint
      ansible.builtin.uri:
        url: https://status.example.test/health
        method: GET
        status_code: 200
      delegate_to: localhost
      become: false
      changed_when: false
```

The `uri` task is delegated to run on the control node; `become: false` is needed so it does not accidentally attempt privilege escalation there. Even so, it is better **not to enable `become: true` for the whole play** if only a few tasks need admin rights. A dedicated play on `localhost` is clearer if the API only needs to be called once, because a delegated task in a multi-host play can be invoked repeatedly.

### 6.2. `become_user` does not create a security sandbox

`become_user: root` or `become_user: appsvc` specifies the identity after escalating/switching privileges, but **does not grant permissions by itself**. The sudo/runas policy and OS permissions still determine whether the operation is permitted. Do not use `become_user: root` as a catch-all fix for permission errors: every privilege escalation must be justified by a specific task.

When Ansible switches from one **unprivileged** user to another unprivileged user, distributing temporary modules and ensuring read access for the second user can be complex. Do not open up temporary directories to `0777` just to fix errors; read the documentation on `become`, ACLs, and remote temporary directories for the version in use.

## 7. Understanding the Limits of sudoers and Module Execution

On Linux, `sudo` privileges are configured by administrators via `sudoers` or centralized groups/policies. The general principle is to **grant only the commands or rights that the task actually needs**. However, Ansible has a characteristic that easily causes misunderstandings: many modules are transferred as **remotely executed Python/PowerShell code**, rather than always invoking a fixed command directly.

An example policy for a very narrow operational task might be:

```sudoers
# Example FOR ADMINISTRATORS to review: only reload one service.
# The /usr/bin/systemctl path and unit name must match the target machine.
ansible_deploy ALL=(root) NOPASSWD: /usr/bin/systemctl reload demo-app.service
```

This policy assumes the `ansible_deploy` user **cannot modify** systemd unit files, binaries, scripts, or other configurations that the service might execute as root. If the user can edit the unit/script and then reload it, a seemingly narrow permission can escalate into broader privileges.

**Important limitation:** The sudoers line above **does not mean** `ansible.builtin.systemd_service` with `become: true` will necessarily work. Ansible typically requires sudo for the module process or wrapper, so a sudoers rule permitting only `/usr/bin/systemctl ...` may deny it. Conversely, granting NOPASSWD to `/usr/bin/python3`, a shell, a wrapper accepting arbitrary arguments, or `ALL` is usually equivalent to the ability to run arbitrary code as root.

Therefore, practical choices should be based on risk-control design:

1. **Read-only tasks:** do not grant sudo; use a technical user that can read only the necessary data.
2. **A single fixed privileged command:** consider a narrow, audited OS delegation mechanism; test the command path, arguments, protections against command modification, and actual invocation method.
3. **Managing packages/configs/services via Ansible modules that need root:** recognize this is a powerful privilege; grant it only to a **protected deployment identity**, restricting hosts, timing, triggers, permitted code, and auditing.
4. **Highly sensitive changes:** separate into dedicated administrative workflows/credentials, require approvals, and test on a canary group first.

Never copy `ansible_deploy ALL=(ALL) NOPASSWD: ALL` into production as a "least privilege" recipe. If an organization must use broad sudo for system configuration work, explicitly document the **residual privileges**, restrict access to that credential, and limit the blast radius through other layers.

### 7.1. Why `NOPASSWD` is not inherently good or bad

Not entering a password for every task may be a technical requirement for non-interactive automation. Yet a stolen SSH key combined with `NOPASSWD: ALL` can immediately lead to root access. There are two distinct questions:

- **What actions** is this identity allowed to perform?
- When performing them, must it provide an additional **confirmation factor/condition**?

A stronger design can combine short-lived credentials, controlled execution environments, mandatory approvals, properly scoped sudo policies, and access logging. The choice depends on the threat model and platform capabilities, not just a single `NOPASSWD` line.

### 7.2. Checking sudo policy without attempting self-escalation

Administrators with appropriate privileges can validate policy syntax with `visudo` and list an account's permissions using the system's administrative tools:

```bash
# Reference commands for administrators in an authorized environment.
sudo visudo -cf /etc/sudoers.d/ansible-deploy
sudo -l -U ansible_deploy
```

Do not arbitrarily create `/etc/sudoers.d/ansible-deploy` during the lesson or overwrite an existing machine's policy file. Depending on the Linux distribution and sudo configuration, syntax, command paths, or PAM policies may vary. Keep a recovery login session open when modifying sudoers on a live system to avoid locking out administrative access.

## 8. Permissions for Config Files, Templates, and Secrets on Managed Nodes

A playbook running with root privileges can accidentally create files with overly permissive read access, especially when using templates containing tokens or passwords. Principle: **files containing only public configuration** may be readable by multiple users if the application requires it; **files containing secrets** must have the owner, group, and read permissions matching the service account.

| File Type | Illustrative Permissions | Notes |
|---|---|---|
| Configuration directory without secrets | `root:root 0755` | Other users can read/list; do not use if filenames are sensitive |
| Public configuration file | `root:root 0644` | Only when contents have no passwords/tokens |
| Private key only root needs to read | `root:root 0600` | Do not allow other service users to read |
| Dedicated service secret | `root:demoapp 0640` | Group `demoapp` must exist; service actually runs with the matching group |
| SSH private key on control node | `0600` inside a `0700` directory | Do not put into repositories or images |

Example of creating a secret file from a Vault-encrypted variable, under the condition that **only root can read it**:

```yaml
- name: Store application secret with restricted permissions
  ansible.builtin.copy:
    dest: /etc/demo-app/secret.env
    content: "APP_API_TOKEN={{ vault_demo_app_token }}\n"
    owner: root
    group: root
    mode: '0600'
  become: true
  no_log: true
```

This task assumes `/etc/demo-app` already exists and `vault_demo_app_token` is securely decrypted. If the application runs as a non-root user and needs to read the file, you **cannot** keep `root:root 0600` and expect it to read the file on its own. In that case, design an authorized group and appropriate mode, or use another secret delivery mechanism; do not fix it with `chmod 777`.

Once the secret file is created on the host, Vault **no longer encrypts the target file contents**: the module has decrypted it and written plaintext for the application. You must consider filesystem permissions, backups, logs, and temporary copies, and control who can read application data.

### 8.1. Be careful with `copy`, `template`, and default permissions

Explicitly declare `owner`, `group`, and `mode` for sensitive files and directories. Do not rely on the OS default `umask` or how a module preserves modes from the source file. If the file already existed, check existing permissions and whether SELinux/ACL policies affect access.

```yaml
- name: Check secret-file permissions without printing its contents
  ansible.builtin.stat:
    path: /etc/demo-app/secret.env
    get_checksum: false
  become: true
  register: secret_file

- name: Verify secret file is private
  ansible.builtin.assert:
    that:
      - secret_file.stat.exists
      - secret_file.stat.isreg
      - secret_file.stat.pw_name == 'root'
      - secret_file.stat.mode == '0600'
```

Here `stat` checks metadata, **without reading the secret's contents**. Even so, the registered result may include path, owner, and sensitive metadata; logs and access rights to results must still be considered. If a subsequent task processes secret contents, use `no_log` and review how the pipeline stores results.

## 9. Secret Management: Ansible Vault and Credential Sources

**Ansible Vault** encrypts variable files or single values so they can be stored alongside version-controlled source code. The Vault password must be kept separate from the ciphertext. On a personal machine, the password can be entered interactively; in CI/Controller, it should be pulled from a secret store or Vault Credential according to policy.

An illustrative layout:

```text
ansible-project/
├── inventory/
│   ├── staging.yml
│   └── group_vars/
│       └── appservers/
│           └── vault.yml        # Encrypted with Ansible Vault
├── security-baseline.yml
└── roles/
```

Create `inventory/group_vars/appservers/vault.yml` using the Vault editor:

```bash
ansible-vault create \
  --vault-id staging@prompt \
  inventory/group_vars/appservers/vault.yml
```

Inside the Vault editor, enter variables in YAML format:

```yaml
# Logical content to enter INTO the Vault editor, DO NOT commit plaintext.
vault_demo_app_token: '<valid-issued-secret-value>'
```

Run a playbook that uses Vault variables:

```bash
ansible-playbook -i inventory/staging.yml security-baseline.yml \
  --vault-id staging@prompt
```

The `security-baseline.yml` file in section 6 does not reference `vault_demo_app_token`; to practice this secret section, add the file-creation task from section 8 into the playbook **after** the directory has been created and ensure a valid test secret is available. Do not confuse the Vault password (used for decryption) with application tokens stored inside Vault or SSH/sudo passwords.

### Limitations of `no_log: true`

- Prevents Ansible from printing task details/values in normal logs; does not control all logs emitted by custom callback plugins, buggy modules, or external services logging on their own.
- Does not encrypt files created by modules on managed nodes.
- Does not protect secrets printed by another `debug` task, `set_fact` written to fact cache, or passed to another job.
- Can hide details needed when diagnosing errors; output **sanitized error codes and statuses** via a separate task.

For sensitive tasks, avoid enabling `--diff` indiscriminately. When verifying changes to secret files, prefer checking metadata/state or policy-compliant checksums; do not print template/secret contents for comparison.

### 9.1. Key scoping and rotation

- Separate **staging** and **production** Vault IDs/passwords; do not grant the production password to staging jobs unless needed.
- Record who has decryption rights, expiration periods, and protected backup/recovery locations.
- When changing a Vault password, use `ansible-vault rekey` with old and new credentials following a coordinated procedure; update CI/Controller in sync.
- **Rekeying Vault does not change the tokens inside.** If an application token or DB password is exposed, you must rotate that secret itself.
- Time-limited secrets or dynamically issued credentials from an identity provider generally reduce risk compared to indefinite static passwords; however, proper automated issuance/revocation and auditing mechanisms are required.

## 10. CI Runners and Automation Controller: Controlling Job Execution Rights

In CI/CD, someone may not possess an SSH key directly yet still **indirectly use that SSH key** by triggering a job granted that credential. Similarly, in Automation Controller/AWX, a user with permission to run a Job Template can use attached credentials without seeing their plaintext values. The permission to **use** a credential is just as critical as the permission to **view** it.

| Object | Scope to Manage |
|---|---|
| Source repository/branch | Who can edit playbooks, roles, collection requirements, and pipelines |
| Job Template / workflow | Who can run, edit, choose inventories, change credentials, or increase verbosity |
| Inventory | Which hosts/cloud resources a job can affect |
| Machine Credential | Specific SSH/WinRM identity; avoid system-wide sharing if possible |
| Vault Credential | Decrypts only secrets for the authorized environment/job |
| Cloud Credential | IAM/RBAC permissions scoped to needed resources and actions |
| Execution Environment | Approved image/collections/plugins; avoid untrusted code |
| Job output/artifacts | Who can read logs, results, caches, and reports that might contain sensitive data |

### 10.1. Tiering permissions by job type

1. **Lint, syntax, and static checks:** do not grant production credentials; use fixture inventories without secrets.
2. **Molecule/lab:** use test containers/VMs and dedicated credentials if the driver requires them; do not mount a privileged Docker socket for untrusted code.
3. **Integration staging:** grant scoped access to the staging inventory and staging secrets, gated by review/approval and a runner with appropriate network access.
4. **Production deployment:** run only on approved commits/refs, controlled workflows, dedicated identities, restricted resource/host lists, logging, and a rollback plan.

**Do not expose production credentials to every pull request.** Untrusted code can add `delegate_to: localhost`, `lookup`, `command`, or malicious collections to exfiltrate data. Any job able to read secrets and execute arbitrary code must be treated as a high-privilege boundary.

### 10.2. Secrets must not be written to shell history or process arguments

When CI requires a Vault password, one way to reduce risk is to pass the variable from a secret store to an authorized job, create a private temporary file, and destroy it after execution:

```bash
# VAULT_PASSWORD_FROM_CI must be supplied to the job by the CI secret store.
set -euo pipefail
test -n "$VAULT_PASSWORD_FROM_CI"
umask 077
secret_dir="$(mktemp -d)"
trap 'rm -rf "$secret_dir"' EXIT
printf '%s' "$VAULT_PASSWORD_FROM_CI" > "$secret_dir/vault-password"

ansible-playbook -i inventory/staging.yml security-baseline.yml \
  --vault-id "staging@$secret_dir/vault-password"
```

The temporary file has restricted permissions; `trap` cleans it up on normal shell exit. This is not a guarantee of secure physical storage erasure: isolated runners, short lifecycles, and disk/artifact protection mechanisms are still needed. Avoid `set -x`, `echo`-ing passwords, `--extra-vars password=...`, or `curl -H 'Authorization: ...'` which write raw secrets into logged commands or history.

### 10.3. The control node inside an Execution Environment

When using Automation Controller/AWX, `localhost` in a delegated task is typically **the job execution container**, not the Controller UI host or the trigger user's laptop. Do not bake private keys or tokens into the image. Configure registry credentials solely to **pull images**, while SSH, Vault, and cloud credentials are injected per job scope.

Allow only authorized personnel to update EE images/tags, SCM projects, or Job Templates. Image tags can be overwritten; when you need to guarantee approved content, record the digest, build source, collection versions, and image scan results.

## 11. `delegate_to`, Cloud APIs, and Privileges Outside Managed Nodes

A task inside a `hosts: appservers` play with `delegate_to: localhost` executes its module on the control node. If the module uses `boto3`, kubeconfig, or an API token, those must be available **where the task executes**. The privileges of that token may exceed the SSH privileges on individual appservers.

```yaml
- name: Read a cloud API without changing managed nodes
  ansible.builtin.uri:
    url: https://api.example.test/v1/status
    method: GET
    headers:
      Authorization: "Bearer {{ scoped_api_token }}"
    status_code: 200
    validate_certs: true
  delegate_to: localhost
  become: false
  no_log: true
  changed_when: false
```

This snippet illustrates an API-read task on the control node; `scoped_api_token` must come from an authorized secret store, and the URL is an example that cannot be used directly. If the play targets multiple hosts, the task can call the API **once per host** even when delegated. When only a single call is actually needed, split it into a separate `hosts: localhost` play or use `run_once` after considering `serial` and concurrency.

Least-privilege principles for cloud/containers:

- **AWS/Azure/GCP IAM:** grant permissions only for the required resources, regions, subscriptions/projects, and actions; prefer short-lived credentials/workload identities.
- **Kubernetes RBAC:** use a ServiceAccount/role with only the needed verbs and resources in the appropriate namespace; do not attach `cluster-admin` to a job that only needs to read Pods.
- **Docker/container registry:** restrict image pull/push rights, do not use tokens with repository deletion rights if only pull is needed; do not expose the Docker daemon socket to untrusted jobs.
- **Delegated gateway:** if tasks run on `api_runner`, the SDK, network access, and secrets must be provisioned on the gateway rather than pulled from a laptop by default; avoid storing long-lived tokens on the gateway's disk.

Ansible `become` on Linux **does not narrow the IAM policy** of a cloud credential. Both dimensions of permission must be controlled separately: OS privileges where the module runs and API permissions against external resources.

## 12. Windows Case: WinRM, Administrator Rights, and `runas`

For Windows managed nodes, the least privilege principle remains the same, though execution mechanisms differ:

- Use a **dedicated** service account for WinRM/PSRP per domain or local identity policy; restrict which machines it can log into and remote session limits.
- Connect over HTTPS/TLS with trusted certificates; do not disable certificate validation just to make a job succeed.
- Do not assume every `ansible.windows` module requires Administrator. Check each module's requirements (managing services, registry, packages, or features typically requires elevated privileges).
- For modules needing privilege escalation, consult `become_method: runas`, `become_user`, and Windows logon token/UAC conditions in the documentation for your version.
- Use **NTFS ACLs** to grant file/directory permissions instead of copying Linux `mode: 0644` onto Windows.
- If using Active Directory, separate domain administration rights from local file modification rights; one Domain Admin credential for all automation is usually far broader than necessary.

Windows can support **Just Enough Administration (JEA)** or constrained PowerShell endpoints in some cases, but you must evaluate actual compatibility with Ansible WinRM/PSRP/modules and remote session creation. Do not assume JEA works with every module without testing. When modifying a domain controller or critical security policy, separate the workflow and approvals as a high-risk operation.

## 13. Verifying Least Privilege Before Deployment

A policy is only meaningful when tested for **both what is permitted and what must be denied**. Never conclude a playbook is secure merely because it succeeded using a full root or Administrator account.

### 13.1. Pre-change observation steps

Execute in an authorized environment:

```bash
# View host groups and inventory scope (does not print secrets).
ansible-inventory -i inventory/staging.yml --graph

# View the hosts the playbook intends to target.
ansible-playbook -i inventory/staging.yml security-baseline.yml --list-hosts

# List the tasks in the playbook.
ansible-playbook -i inventory/staging.yml security-baseline.yml --list-tasks

# Check playbook syntax.
ansible-playbook -i inventory/staging.yml security-baseline.yml --syntax-check
```

If you need to observe potential impact, run `--check` on staging first:

```bash
ansible-playbook -i inventory/staging.yml security-baseline.yml \
  --check --limit app01.managed.example.test
```

`--check` is only a **module-supported prediction**, not a sandbox. Some modules or external API tasks have check-mode limitations, or tasks may be configured to force execution in check mode. Review each module's documentation and actual behavior. Avoid using `--diff` when a playbook handles secrets or sensitive templates because diff output can reveal contents.

For environment scoping, use `--limit` to reduce the number of targeted hosts and `serial` to batch execution; these are blast-radius controls, **not** an OS-level access denial if the user still holds credentials capable of accessing all hosts. Credential/inventory permissions and firewall/network rules must also be enforced separately.

### 13.2. Positive and negative test matrix

| Lab Test | Expected Result | Evidence to Retain |
|---|---|---|
| SSH user `ansible_deploy` into authorized host | Succeeds with valid host key | SSH/auth audit, connection identity |
| SSH into host outside credential scope | Denied by policy | Auth result, key/certificate scope |
| Task reading public info with `become: false` | Runs as connection user | `id -un`, sanitized task log |
| Task creating `/etc/demo-app` with proper permissions | Succeeds only with granted admin privilege | Task result, final owner/mode |
| Unprivileged user reading root `0600` `secret.env` | Denied | Test result from unauthorized identity, without printing secret |
| Staging Vault credential decrypting staging ciphertext | Succeeds | Decryption status and job ID, no plaintext leaked |
| Staging credential attempting to decrypt production ciphertext | Fails when secrets/keys are separated | Sanitized negative test result |
| CI lint on untrusted PR | Not granted production credentials | Workflow/environment policy |
| Production job from unapproved branch | Blocked before credentials are supplied | Approval and branch protection rules |

Negative tests must also be **pre-authorized**; never probe out-of-scope hosts or attempt to read unauthorized data. To prove a user cannot read a secret, use a dummy file with fake data in the lab and a test account—never attempt to access real secrets from another system.

### 13.3. Post-deployment idempotency and permission checks

After an approved run, re-run the playbook to observe `changed`, verify owner/mode, service state, and authentication logs. Use `ansible.builtin.stat` for permissions and `ansible.builtin.assert` for expectations. However, a task returning `ok` twice does not prove least privilege; you must still test access denials for unauthorized users.

## 14. Network, Log, and Artifact Permissions

Least privilege does not stop at sudo or ACLs. Ansible data traverses networks, caches, and storage systems:

### 14.1. Network segmentation

- Allow only approved control nodes or gateways to reach SSH/WinRM ports on the managed host groups.
- Restrict managed nodes from making direct outbound Internet calls if unnecessary; for artifact registries, use an approved proxy/mirror.
- Separate the management network from the application network; consider a bastion host or dedicated management endpoint.
- If Ansible uses `delegate_to: api_runner`, allow network egress on the gateway only to **the specific API**, rather than opening the entire production network.
- Record where tasks execute and which credentials are sent to which endpoints to prevent unintended data exfiltration paths.

### 14.2. Useful audit information

You should be able to answer: **who** ran the job, from which **code revision**, with which **inventory**, using which **credential identity**, on **which hosts**, **what** changed, and what the outcome was. You do not need—and must not store—passwords, private keys, or full contents of sensitive variables to meet audit goals.

Evidence sources can include:

- Approved Git commit/tag and review history.
- Job ID, status, trigger actor, and approvals in CI/Controller.
- List of affected hosts, task results, changed/failed status, and post-deployment health checks.
- SSH/WinRM authentication logs and sudo audit logs on managed nodes, with an appropriate retention policy.
- Inventory revision, Execution Environment image digest, and collection versions used.

In Ansible, facts, registered variables, callback plugins, `debug`, or `--diff` can introduce sensitive data into logs. Restrict log verbosity, control fact caching, artifacts, and retention periods. Someone who only needs to check job status should not automatically have access to all stdout details if outputs could contain secrets.

### 14.3. Rotating and revoking permissions

When personnel change teams, a job is retired, or an SSH key/API token is suspected of compromise, revoke all of the following:

1. Permissions to run or edit Job Templates/workflows.
2. SSH certificates/keys or access to managed hosts.
3. Vault credentials if decryption access was granted.
4. Issued cloud/IAM tokens, Kubernetes tokens, or registry credentials.
5. Read access to job logs, caches/artifacts, and backups that may contain sensitive data.

Changing a password on a single system may be insufficient if copies or other identities remain active.

## 15. Authorization Errors and Diagnostics

| Symptom | Possible Cause | Safe Verification Steps |
|---|---|---|
| `UNREACHABLE` due to SSH refusal | Wrong key/user, locked account, no host access, wrong network | Check inventory, key identity, auth log, and host scope |
| SSH host key mismatch | Host rebuilt, wrong DNS, or MITM risk | Halt connection and verify fingerprint via trusted channel; do not disable host-key checking |
| `Missing sudo password` | Task requires `become` but no credential delivery method is configured | Check sudo policy and `become` credential method; do not hardcode passwords in YAML |
| `sudo: a password is required` | Policy does not allow NOPASSWD or credential is missing | Check allowed commands, target account, and sudo config |
| `not in sudoers` | Account lacks privilege escalation rights | Verify whether the task truly needs root; request permissions via change process |
| `permission denied` writing a file | Missing `become`, wrong owner/group, ACL/SELinux denial | Check `stat`, ACLs, SELinux context, and actual user running the module |
| Root task succeeds but file leaks secret | Mode too broad or template prints plaintext | Tighten file permissions, rotate exposed data, check backups/logs |
| `Decryption failed` error | Wrong Vault ID/password or encrypted file modified | Check Vault credential source and ID; do not print the password |
| Cloud API `403` error | IAM/RBAC denies the action or resource | Check policy/identity executing the API call; do not grant full admin just to test |
| `delegate_to: localhost` permission error | Inherited `become`, missing SDK/credential in EE, different path | Identify actual localhost runtime and disable escalation if unneeded |
| Playbook works locally but fails in CI | Runner uses different user, SSH agent, image, CA, or credential | Compare identity, EE, and secret source; do not disable security checks |
| Windows module UAC/runas failure | Logon token, WinRM permissions, or unsuitable method | Check module docs, connection/runas settings, and Windows security policy |
| `become: false` yet still has root rights | SSH user itself is root or inventory precedence differs | Inspect `id` output, inventory vars, and privilege escalation config |

**Diagnostic principle:** distinguish **authentication** (who you are), **authorization** (what you are allowed to do), and **execution context** (where the module runs and under which process). Do not default to `become: true` or disabling TLS for every error.

## 16. Responding to Compromised Automation Credentials

Because one Ansible credential can access many hosts, risk must be handled across **the credential's entire scope**, not just the first machine where the incident was detected.

1. **Containment:** identify the compromised credential type (SSH, Vault, cloud API, CI secret), affected jobs, hosts, and exposure window.
2. **Stop ongoing abuse:** revoke keys/tokens or disable credentials per incident response procedures, while ensuring valid recovery access remains intact.
3. **Preserve evidence:** retain login logs, sudo/WinRM logs, Job Templates, Git revisions, and registry image digests in access-restricted storage; do not spread secrets in reports.
4. **Assess reachable data:** a leaked Vault password can decrypt all ciphertext using that same key; a cloud token can affect resources beyond managed nodes.
5. **Rotate:** replace SSH credentials, Vault passwords, and **secrets inside Vault** if needed; inspect and revoke any unauthorized users/roles/tokens created.
6. **Recovery and prevention:** compare desired state against reality, consider rebuilding affected hosts, tighten permissions, add monitoring, and verify new policies.

Do not merely re-encrypt a Vault file and consider the incident closed if API/DB passwords inside could have been viewed. Conversely, when replacing keys/credentials in an emergency, coordinate carefully so you do not accidentally lock out all legitimate management channels.

## 17. Practice Scenarios and Solution Hints

### Exercise A — One shared user across all environments

**Prompt:** CI uses a single `ansible_deploy` SSH key with full sudo across both staging and production. Lint and Molecule pipelines also receive this key "for convenience." What are the risks?

**Hint:** A key leaked in a low-privilege job can compromise all of production. Separate credentials by environment and task tier; remove secrets from lint/Molecule jobs that do not need real network access; enforce approvals and restrict who can trigger production jobs. Address both the SSH user's broad sudo privileges and key storage encryption.

### Exercise B — Only one task needs to write to `/etc`

**Prompt:** A play has 12 tasks: 11 read public metadata, and only one updates a file in `/etc/demo-app`. Should `become: true` be declared for the whole play?

**Hint:** No. Default to unprivileged execution and enable `become: true` only on the privileged task or block. Even then, check sudoers and credentials: task-level `become` limits the **intended execution scope**, but does not replace narrowing actual OS privileges.

### Exercise C — A seemingly very narrow sudoers rule

**Prompt:** An administrator allows `ansible_deploy` to run `sudo /usr/bin/systemctl reload demo-app.service` without a password. The deployment team assumes every Ansible module with `become: true` will work and that the account cannot gain root. Is this assumption correct?

**Hint:** No. Ansible modules typically escalate via a wrapper/Python process rather than necessarily invoking the exact whitelisted sudoers command. Moreover, if the user controls the script/unit content executed as root, a reload command can lead to broader privileges. Audit the entire execution path and test in a controlled environment.

### Exercise D — Vault is encrypted, yet the config file leaks a secret

**Prompt:** `vault.yml` is encrypted. The playbook decrypts it and renders an API key into `/etc/demo-app/secret.env` with mode `0644`. Is this secure enough?

**Hint:** Not yet. Vault protects ciphertext at rest; it does not automatically protect plaintext files on managed nodes. Design owner/group/mode according to the service account—such as `0600` or `0640` with the exact group—and set `no_log: true`. Also audit backups, logs, and root-privileged users.

### Exercise E — Job runs without letting the user view the secret

**Prompt:** A user cannot view the Vault Credential in Controller, but can launch a Job Template that uses that credential. Can you claim the user cannot exploit the secret?

**Hint:** No. Permission to trigger a playbook with a credential can suffice to act or exfiltrate decrypted data if source code or extra vars are poorly controlled. You must restrict job launch, project edits, inventory changes, and credential attachments; review the entire secret usage path.

### Exercise F — Host key error

**Prompt:** When CI connects to a new machine, SSH reports `Host key verification failed`. A colleague suggests adding `StrictHostKeyChecking=no` in the inventory so the pipeline passes. What should you do?

**Hint:** Verify the fingerprint through a trusted administrative channel, update `known_hosts` or a managed host CA, and re-run. Disabling host key verification weakens protection against connecting to the wrong machine or a spoofed intermediary.

### Exercise G — Task calling AWS API through a gateway

**Prompt:** A playbook targets the webservers group, while an `amazon.aws.ec2_instance_info` task has `delegate_to: api_runner`. The AWS role is only configured on the control node, so the module reports missing credentials. What needs to change?

**Hint:** The module executes on the gateway; credentials, SDK, and network routes must exist there. Alternatively, move the task to `localhost` if the EE runtime has API permissions and complies with policy. Do not embed long-lived access keys into the playbook as a shortcut.

### Exercise H — Running a negative test on staging

**Prompt:** The `ansible_deploy` account runs the playbook successfully. Your team lead asks for proof that the user **cannot** read a secret file outside the application scope. How should you proceed?

**Hint:** Use a dummy file containing no real data in the lab, apply the expected owner/mode, run a negative test using an authorized test scope, and capture sanitized `Permission denied` evidence without printing secrets. Never probe real sensitive system files or attempt unauthorized privilege escalation.

### Exercise I — Vault password exposure incident

**Prompt:** A staff member accidentally outputs the production Ansible Vault password in a CI log. After deleting the log, the administrator only runs `ansible-vault rekey`. Is that sufficient?

**Hint:** No. Restrict access to logs/artifacts, revoke the old key, investigate which ciphertexts were exposed, and **rotate the secrets inside** (such as API keys and DB passwords) if decryption may have occurred. Also eliminate the leak source, audit job RBAC, and inspect access records.

## 18. Least Privilege Implementation Checklist

- [ ] Inventoried all users, service accounts, and credentials from CI/Controller to managed hosts and cloud APIs.
- [ ] Control node/CI runner accounts have appropriate filesystem and network permissions and do not run as root/privileged by default.
- [ ] Private keys, Vault passwords, and API tokens are absent from Git, Docker images, task arguments, logs, and artifacts.
- [ ] SSH/WinRM authenticates the right target host, verifies TLS/host keys, and never disables checks as a "quick fix."
- [ ] Inventory separates environments and host groups and does not grant one administrative credential system-wide unless required.
- [ ] Non-privileged tasks do not use `become`; privileged tasks have clear justification and scope.
- [ ] `sudo`/`runas` permissions have been evaluated by administrators; neither `NOPASSWD: ALL` nor task-level `become` is mistaken for least privilege.
- [ ] Resulting files on managed nodes have proper owner/group/mode or ACLs; secrets are never accidentally saved with `0644`.
- [ ] Vault IDs/decryption keys and the secrets inside are separated per environment with rotation/revocation procedures.
- [ ] Permissions to **run jobs** and **modify code/inventory/credentials** are controlled separately in CI/Controller.
- [ ] Execution Environments and collections come from approved sources; runtimes do not mount credentials or the Docker socket beyond necessity.
- [ ] `delegate_to`, lookups, and cloud modules have permissions, SDKs, and network routes matching **where they execute**.
- [ ] `--list-hosts`, syntax checks, controlled check mode, canary testing, and health verification occur before multi-host rollout.
- [ ] Both permitted actions and expected denials have been tested in the lab without unauthorized testing on live hosts.
- [ ] Logs/audits record the trigger actor, code revision, host scope, and results without leaking secrets.
- [ ] Assigned owners are accountable for provisioning access, periodic reviews, credential revocation, and incident response.

## 19. Official Documentation for Further Study

- [Ansible — Understanding privilege escalation: become](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html): scope of `become`, `become_user`, escalation methods, and connection caveats.
- [Ansible — Connection details](https://docs.ansible.com/projects/ansible/latest/inventory_guide/connection_details.html): remote accounts, SSH, and choosing connection methods.
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): relationships among play keywords, inventory variables, and CLI settings.
- [Ansible — Protecting sensitive data with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): encrypting variables, managing Vault IDs, and supplying credentials at runtime.
- [Ansible — Delegation and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html): tasks running on the control/delegated host and variable context.
- [Ansible — Playbook keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): `become`, `no_log`, `delegate_to`, `serial`, and other keywords.
- [Ansible — Windows: privilege escalation](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_become.html): characteristics of `runas` and Windows tokens.
- [Ansible — Risks of becoming an unprivileged user](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html#risks-of-becoming-an-unprivileged-user): how Ansible handles temporary modules and read access when switching between two non-root accounts.

These documents may change across Ansible versions. Once a project pins `ansible-core`, collections, or an Execution Environment, consult **the documentation for the exact version in use** before adopting new parameters or authentication methods.

**Conclusion:** Least privilege in Ansible results from multiple coordinated layers: **authorized job runners, trusted source code and EEs, environment-specific credentials, verified host connections, task-scoped privilege escalation, restricted OS/IAM permissions, and secret-free logs**. `become: false`, file modes, Vault, and RBAC are all valuable, yet no single control replaces evaluating **an identity's actual privileges and the full scope of machines and resources it can affect**.

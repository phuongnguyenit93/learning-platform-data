# Controlling Permissions on Configuration Files, Inventories, and Project Directories

An Ansible playbook can run cleanly, use Ansible Vault to encrypt passwords, and deploy identical configuration across many machines, yet the system remains insecure if **the directory holding the inventory lets unrelated users modify target hosts**, **private keys can be read by other users**, or **a credential-bearing config file is deployed with mode 0644**. Conversely, overly restrictive permissions can stop Ansible from reading the inventory, prevent service accounts from opening config files, or block CI/CD pipelines from accessing the project.

Within the **Security** chapter of module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**, this lesson focuses on controlling permissions across three resource groups:

1. **Files and directories on the control node:** repositories, inventories, `group_vars`, `host_vars`, Vault ciphertexts, SSH keys, temporary files, and artifacts.
2. **Files and directories on managed nodes:** configuration files created by **copy**, **template**, or **file**, parent directories, and backup files.
3. **Automation execution environments:** Ansible accounts, **become**, CI runner or Execution Environment permissions, and post-deployment verification mechanisms.

The goal is not to set every file to 0600, but to apply the **principle of least privilege**: only the right users, groups, services, or processes may read, write, or execute what is needed.

## 1. Understanding POSIX Permissions

Examples in this lesson use Linux/POSIX. When managing Windows, use Windows ACL mechanisms and appropriate modules; never blindly translate POSIX modes onto NTFS.

A file or directory typically has an **owner**, a **group**, and three permission classes:

| Class | Symbol | Meaning |
| --- | --- | --- |
| Owner | u | The owning user |
| Group | g | Members of the assigned group |
| Others | o | All remaining users |

The three basic permissions are **r** (read), **w** (write), and **x** (execute/traverse). For files, **r** permits reading contents, **w** permits modifying contents, and **x** permits execution (when the format and execution mechanism allow). For **directories**, the meanings differ:

- **r**: list entry names inside the directory.
- **w**: create, delete, or rename entries when combined with directory traversal rights and other controls.
- **x**: pass through (*traverse/search*) the directory to access a known entry name.

Someone who has read access to a file but lacks **x** on a parent directory still cannot open the file. Conversely, write access on the **containing directory** can permit replacing or deleting an entry even when the file itself is not writable, depending on sticky bits and other controls.

### Common octal modes

| Mode | Symbolic Form | Typical Use |
| --- | --- | --- |
| **0700** | rwx------ | Private directory holding keys or sensitive artifacts |
| **0750** | rwxr-x--- | Root-managed service directory that the service group needs to traverse |
| **0755** | rwxr-xr-x | Directory with public data accessible by multiple accounts |
| **0600** | rw------- | Private key or secret file readable/writable only by owner |
| **0640** | rw-r----- | Root-owned config file that the service group needs to read |
| **0644** | rw-r--r-- | Non-sensitive file permitted for all users to read |
| **0770** | rwxrwx--- | Shared collaboration directory when group write access is truly required |

**Rule:** Choose permissions based on function and data sensitivity. A config file containing a password must never accidentally be set to 0644; meanwhile, non-secret files may need to be read by service accounts or other automation, so root-owned 0600 is not always right either.

### Distinguishing file and directory modes

Example layout:

~~~text
/etc/example-app/             root:example-app  0750
/etc/example-app/app.conf     root:example-app  0640
~~~

Provided the service process runs under an account belonging to the **example-app** group, it can traverse the directory and read **app.conf**, yet cannot modify the file. Root retains permission to update the file via Ansible during deployment. If the service belongs to a different group, mode 0640 can trigger **Permission denied** immediately after deploy.

**Do not grant x (execute) on ordinary config files just so a service can read them.** Reading a file requires r; x carries a separate execution meaning.

## 2. Classifying Data Before Choosing Permissions

The table below is an **illustrative baseline** that must be adjusted for your users, filesystems, organization, and application requirements:

| Resource | Where Stored | Suggested Starting Mode | Notes |
| --- | --- | --- | --- |
| Private project directory | Control node | 0750 or 0700 | Depends on collaboration group and runner |
| Prod inventory | Control node | 0640 or 0600 | Only operations group may view/edit |
| group_vars/host_vars | Control node | 0640 or 0600 | Distinguish non-secret from secret vars |
| Vault ciphertext | Control node/repository | Mode per data classification | Vault does not replace access control |
| SSH private key | Control node/runner | 0600; `.ssh` dir 0700 | Never commit keys to Git |
| Non-secret ansible.cfg | Control node | Mode suited to environment | Protect both directory and config origin |
| Credential-bearing app.conf | Managed node | 0640 or 0600 | Pick owner/group to match service account |
| `/etc/example-app` directory | Managed node | 0750 | Must permit service group traversal |
| Secret-bearing logs/artifacts | Control node or managed node | Restricted mode, encryption, retention | `no_log` does not set artifact permissions |

**Do not equate read rights with write rights.** An operations team member may need to read inventory for review without being allowed to edit production hosts directly; write permissions should follow Git review rules and corresponding runner filesystem rights.

### Threat model to keep in mind

- **Confidentiality breach:** unauthorized parties reading keys, Vault passwords, rendered configs, or inventory topology.
- **Unauthorized modification (integrity):** someone with project write access altering playbooks, inventories, roles, or **ansible.cfg** and waiting for a privileged CI account to execute them.
- **Availability disruption:** overly tight modes preventing applications from reading configs, Ansible from loading files, or backups from running.
- **Privilege escalation via runner:** anyone able to edit source executed by a production pipeline can exert greater impact than their personal permissions allow if reviews/approvals are missing.

Therefore, protecting infrastructure configuration combines **filesystem permissions + Git controls + Ansible privilege model + secret management + live verification**.

## 3. Distinguishing Control Node, Runner, and Managed Node

Ansible operates across critical execution boundaries:

~~~mermaid
flowchart LR
    A[Git repository and inventory] --> B[Control node / CI runner / EE]
    B -->|SSH/WinRM/API| C[Managed node]
    B -->|Template/copy| D[Files on managed node]
    B -->|Logs/artifacts| E[CI evidence store]
    F[Vault/secret manager] -->|Supply secrets at runtime| B
~~~

Consider a task like:

~~~yaml
- name: Create config file on managed host
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/example-app/app.conf
    owner: root
    group: example-app
    mode: '0640'
  become: true
~~~

The **template** module reads Jinja2 from the project on the control node, renders it using supplied variables, and sends the result to the **managed node**. Here **owner/group/mode** apply to the **destination file on the managed node**; they **do not change permissions of the `.j2` file in the repository**.

To inspect or create a directory **on the control node**, you need a play targeting **hosts: localhost** or **delegate_to: localhost** on the relevant task. Do not assume a path like **/etc/example-app** always refers to the same filesystem when running inside an Execution Environment: it refers to the filesystem of whichever target the module operates on.

### Why design two separate permission sets?

A secret-free template in Git might be readable by developers, whereas the rendered file containing a password on the managed node must be locked down much tighter. Conversely, an inventory might hold no passwords yet still reveal production systems, internal IPs, and critical host groups, requiring read/write restrictions of its own.

When running inside an **Ansible Execution Environment**, the host account, container UID, volume mounts, and mount ownership all affect accessibility; container permissions **do not override** missing permissions on the host or shared filesystems.

## 4. Protecting Project Directories and Inventories on the Control Node

Suppose we have a sample repository:

~~~text
ansible-project/
├── ansible.cfg
├── inventories/
│   └── prod/
│       ├── hosts.yml
│       ├── group_vars/
│       │   └── app/
│       │       ├── vars.yml
│       │       └── vault.yml
│       └── host_vars/
│           └── app-prod-01.yml
├── roles/
│   └── app_config/
│       └── templates/
│           └── app.conf.j2
└── playbooks/
    ├── harden-app-config.yml
    └── audit-config-perms.yml
~~~

**Example host inventory**:

~~~yaml
# inventories/prod/hosts.yml
---
all:
  children:
    app:
      hosts:
        app-prod-01:
          ansible_host: 192.0.2.21
          ansible_user: deploy
~~~

**Example non-sensitive variables**:

~~~yaml
# inventories/prod/group_vars/app/vars.yml
---
app_bind_port: 8443
app_log_level: warn
~~~

**vault.yml** holds Ansible Vault-encrypted variables such as **vault_app_db_password**. This lesson provides no real plaintext values; in production, create and encrypt with **ansible-vault** or supply from a secret manager before adding to the repository.

The IP **192.0.2.21** belongs to a documentation range and does not represent a real host.

### Inspecting permissions before making changes

On a Linux control node:

~~~bash
# Inspect project and inventory directory permissions
ls -ld ansible-project
ls -ld ansible-project/inventories
ls -ld ansible-project/inventories/prod

# Inspect owner/group/mode of a single file
stat -c '%U:%G %a %n' \
  ansible-project/inventories/prod/hosts.yml

# Inspect permissions along the entire path (including parent directories)
namei -l ansible-project/inventories/prod/hosts.yml
~~~

**namei -l** diagnoses cases where a file has read permissions yet a parent directory lacks **x**. If your OS lacks **namei**, use an equivalent tool; never install packages casually onto production just to debug.

### Applying permissions to an authorized project

Suppose your organization has a system group **ansible-ops**, the CI account is a member of that group, and the repository resides in a private path rather than a shared/public directory:

~~~bash
# Illustrative commands, executed by owner or authorized admin
chgrp ansible-ops ansible-project
chmod 0750 ansible-project

chgrp ansible-ops ansible-project/inventories/prod
chmod 0750 ansible-project/inventories/prod

chgrp ansible-ops ansible-project/inventories/prod/hosts.yml
chmod 0640 ansible-project/inventories/prod/hosts.yml
~~~

These commands **assume the group exists and the caller has chgrp/chmod privileges**. They do not grant traversal across **parent directories**, so inspect the whole path. For projects with varied subdirectories, apply policies per category and **never run chmod -R 777** to fix Permission denied errors.

### File permissions in Git differ from checkout permissions

Git primarily tracks **file content and the executable bit**, rather than preserving full POSIX modes like 0640 or 0600 on every file. An inventory file with mode 0640 in your working tree today can still be checked out with broader permissions on a CI runner depending on **umask** and filesystem settings.

Therefore, project permissions on runners must be enforced through provisioning, checkout, `umask`, and post-checkout verification. **Pull request approvals** govern content changes, while **filesystem permissions** govern local access; both are necessary.

## 5. Managing Directory Permissions: Traversal, setgid, umask, and ACLs

### Choosing directory modes separately from file modes

Common layout for an operations group:

~~~text
/home/automation/ansible-project/     automation:ansible-ops  0750
/home/automation/ansible-project/inventories/  automation:ansible-ops  0750
/home/automation/ansible-project/inventories/prod/  automation:ansible-ops  0750
/home/automation/ansible-project/inventories/prod/hosts.yml  automation:ansible-ops  0640
~~~

If an account needs to read the inventory, it must have traversal permission on all ancestor directories. If a team only needs to review changes through the Git server, it **does not necessarily** need direct read permissions on the production runner's filesystem.

### Umask sets defaults when creating new files

**umask** defines bits masked out from default permissions when a process creates files or directories. For example:

~~~bash
umask 027

# For standard file creation commands, initial permissions typically withhold
# rights from others; exact results still depend on the program and ACLs.
umask
~~~

Umask **027** typically yields initial maximum modes of **0640** for regular files and **0750** for directories in standard cases; however, **applications can request explicit modes** and default ACLs can alter outcomes. Never rely solely on umask to protect private keys or secret files.

When stricter privacy is needed for local artifacts:

~~~bash
umask 077
~~~

However, umask 077 can stop team members or other runners from reading files meant to be shared. Tailor policies per workflow rather than applying them blindly system-wide.

### Shared directories and setgid

In a directory dedicated to a group authorized for shared writes, **setgid on the directory** makes newly created files and subdirectories inherit the parent directory's group:

~~~bash
# Apply only to shared directories with approved authorization
chmod 2770 /srv/ansible-shared
~~~

Mode **2770** combines the setgid bit with **rwx** for owner/group and no rights for others. Since any member with write access here can replace entries in the directory, **never use this for repositories executed by production CI if any unvetted member can write to it**.

For finer-grained requirements, **POSIX ACLs** can grant access to specific users/groups or set default ACLs for new files. Inspect with **getfacl** and **setfacl** where authorized, keeping in mind ACL masks and filesystem behavior. ACLs do not replace controlling who may modify playbooks.

### Avoid uncontrolled recursive permission changes

A command like:

~~~bash
chmod -R 777 ansible-project
~~~

is an **anti-pattern**: it lets everyone read/write and alters unrelated files. Even **chmod -R 750** can accidentally set execute bits on data files that should not be executable. Apply distinct policies for **directories** and **regular files**, scope changes clearly, and verify before applying.

## 6. Declaring Destination File Permissions in Ansible

Ansible provides primary modules for managing permissions:

| Module | Purpose | Relevant Parameters |
| --- | --- | --- |
| **ansible.builtin.file** | Create directories; update owner/group/mode of files and links | **path, state, owner, group, mode, recurse** |
| **ansible.builtin.copy** | Copy content or files from source to destination | **src/content, dest, owner, group, mode** |
| **ansible.builtin.template** | Render Jinja2 into destination file | **src, dest, owner, group, mode, validate** |
| **ansible.builtin.stat** | Read destination file metadata | **path, follow, get_checksum** |
| **ansible.builtin.assert** | Enforce policy and FAIL job on mismatch | **that, fail_msg** |
| **ansible.posix.acl** | Manage POSIX ACLs on supported systems | **path, entity, etype, permissions** |

To ensure modules **deterministically enforce permissions**, explicitly declare **owner/group/mode** rather than relying on existing file permissions or default umasks.

### Why quote modes in YAML?

Use:

~~~yaml
mode: '0640'
~~~

Do not rely on:

~~~yaml
mode: 0640
~~~

YAML parses unquoted numbers differently across parser versions and contexts. Providing mode as a **quoted string** ensures Ansible interprets it as octal as intended rather than converting it unexpectedly into a decimal integer. Octal syntax like **0o640** works in certain contexts, yet quoted **'0640'** is clear, review-friendly, and consistent across playbooks.

### Distinguishing copied target permissions from control node sources

~~~yaml
- name: Copy non-secret file to host
  ansible.builtin.copy:
    src: files/app-banner.txt
    dest: /etc/example-app/banner.txt
    owner: root
    group: example-app
    mode: '0644'
  become: true
~~~

Here mode applies to **/etc/example-app/banner.txt** on the managed node. The **files/app-banner.txt** file in the repository retains its control node filesystem permissions. If the file were a private key or secret-bearing config, 0644 would be inappropriate.

## 7. Hands-On Example: Deploying Secret-Bearing Config with Proper Permissions

Suppose the Linux service **example-app** runs under an account with primary/supplementary group **example-app**, reading config from **/etc/example-app/app.conf**. The operations team wants:

- Only root able to edit the file.
- The service group able to read the file and traverse the directory.
- Users outside the group denied access.
- The database password sourced from Vault without appearing in logs or diffs.
- Playbook re-runs to remain idempotent without altering permissions unexpectedly.

### 7.1. Template file

**roles/app_config/templates/app.conf.j2**:

~~~jinja2
# Managed by Ansible. Do not edit directly.
listen_port={{ app_bind_port }}
log_level={{ app_log_level }}
db_password={{ vault_app_db_password }}
~~~

The template references the secret, while the `.j2` source itself holds no real values. After rendering, the destination file **holds the plaintext password** as required by the application; file permissions, directory permissions, and backups must all be controlled.

**Inputs can be encrypted with Vault** inside `group_vars/app/vault.yml`. Example command creating the encrypted file:

~~~bash
ansible-vault create \
  inventories/prod/group_vars/app/vault.yml \
  --vault-id prod@prompt
~~~

When the editor opens, declare **vault_app_db_password** with an appropriate test value in lab environments; use a managed secret source in production. Never pass real passwords via CLI arguments or unencrypted source files. If using Git, confirm the new file is encrypted before committing.

### 7.2. Playbook managing file and directory

Create **playbooks/harden-app-config.yml**:

~~~yaml
---
- name: Deploy example-app configuration with controlled permissions
  hosts: app
  become: true
  gather_facts: false

  tasks:
    - name: Verify non-sensitive variables are loaded
      ansible.builtin.assert:
        that:
          - app_bind_port is integer
          - app_bind_port >= 1
          - app_bind_port <= 65535
          - app_log_level in ['info', 'warn', 'error']
        fail_msg: Invalid configuration variables.

    - name: Verify secret variable is present
      ansible.builtin.assert:
        that:
          - vault_app_db_password is defined
          - vault_app_db_password is string
          - vault_app_db_password | length > 0
        quiet: true
        fail_msg: Valid credential not provided.
      no_log: true

    - name: Create configuration directory with traversal for service group
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: example-app
        mode: '0750'

    - name: Render configuration file and restrict read access
      ansible.builtin.template:
        src: ../roles/app_config/templates/app.conf.j2
        dest: /etc/example-app/app.conf
        owner: root
        group: example-app
        mode: '0640'
      no_log: true
      diff: false

    - name: Read destination file metadata after deployment
      ansible.builtin.stat:
        path: /etc/example-app/app.conf
        follow: false
        get_checksum: false
      register: deployed_config

    - name: Verify file permissions comply with policy
      ansible.builtin.assert:
        that:
          - deployed_config.stat.exists
          - deployed_config.stat.isreg
          - deployed_config.stat.pw_name == 'root'
          - deployed_config.stat.gr_name == 'example-app'
          - deployed_config.stat.mode == '0640'
        fail_msg: app.conf lacks required owner/group/mode.

    - name: Read parent directory metadata
      ansible.builtin.stat:
        path: /etc/example-app
        follow: false
      register: config_dir

    - name: Verify directory permissions comply with policy
      ansible.builtin.assert:
        that:
          - config_dir.stat.isdir
          - config_dir.stat.pw_name == 'root'
          - config_dir.stat.gr_name == 'example-app'
          - config_dir.stat.mode == '0750'
        fail_msg: /etc/example-app lacks required access permissions.
~~~

**Prerequisites:** the **example-app** group and corresponding service account must already exist. If the group is missing, the **file** task will fail; never substitute an inappropriate group just to make the playbook PASS.

In real projects, place tasks and templates inside the **app_config** role instead of using relative template paths as in this example. Keeping the path under **playbooks/** here makes clear where the file is read from; inside a role, **src: app.conf.j2** resolves from the role's **templates/** directory.

**Secret caveat:** **no_log: true** on the render task hides most task output from Ansible logs, and **diff: false** prevents printing that task's diff. They **do not replace** securing the final file, temporary files, backups, application logs, or limiting root users on managed nodes.

### 7.3. Why do file and directory need two separate tasks?

**ansible.builtin.file state: directory** creates the directory or corrects its metadata. **ansible.builtin.template** creates or updates the target file and sets its policy mode. If you only set **mode: '0640'** on the file while an earlier mistake left the parent directory at 0777, other users might still replace or manipulate entries via directory permissions.

Conversely, if the directory was left at **0700 root:root**, the example-app process lacks traversal rights even if the file is **0640 root:example-app**. Both conditions must therefore be checked.

### 7.4. Small-scope verification

On a control node/runner with Ansible and access configured:

~~~bash
# 1. Confirm target hosts
ansible-playbook -i inventories/prod/hosts.yml \
  playbooks/harden-app-config.yml \
  --list-hosts --vault-id prod@prompt

# 2. Validate syntax
ansible-playbook -i inventories/prod/hosts.yml \
  playbooks/harden-app-config.yml \
  --syntax-check --vault-id prod@prompt

# 3. Limited check mode; do not treat as proof file was written
ansible-playbook -i inventories/prod/hosts.yml \
  playbooks/harden-app-config.yml \
  --limit app-prod-01 \
  --check --vault-id prod@prompt

# 4. Apply for real once approved
ansible-playbook -i inventories/prod/hosts.yml \
  playbooks/harden-app-config.yml \
  --limit app-prod-01 \
  --vault-id prod@prompt
~~~

These commands assume real hosts, SSH/become credentials, groups, and project layout exist. Inventory IPs are illustrative only; **never run against production without authorization and a change plan**. The **stat/assert** tasks following file creation may need adjustment under **check mode**: when the file does not yet exist, check mode skips creating it, causing the assertion to FAIL. That is a simulation artifact, not proof that the file module fails during real execution.

For files containing passwords, **never enable --diff globally** unless every sensitive task is protected. When comparing states, log only permission metadata and PASS/FAIL status—never file contents.

## 8. Auditing Permissions with `stat` and `assert` Without Modifying State

Post-deployment or in scheduled pipelines, maintain a **read-only audit playbook**. When checking for drift, never fix permissions right before reporting PASS; if the audit task auto-remediates, operations never learns that a host drifted out of compliance.

Example **playbooks/audit-config-perms.yml**:

~~~yaml
---
- name: Audit example-app configuration permissions
  hosts: app
  become: true
  gather_facts: false

  tasks:
    - name: Read directory metadata
      ansible.builtin.stat:
        path: /etc/example-app
        follow: false
      register: directory_state

    - name: Read config file metadata
      ansible.builtin.stat:
        path: /etc/example-app/app.conf
        follow: false
        get_checksum: false
      register: file_state

    - name: Compare metadata against baseline independently
      ansible.builtin.assert:
        that:
          - directory_state.stat.exists
          - directory_state.stat.isdir
          - directory_state.stat.mode == '0750'
          - directory_state.stat.pw_name == 'root'
          - directory_state.stat.gr_name == 'example-app'
          - file_state.stat.exists
          - file_state.stat.isreg
          - file_state.stat.mode == '0640'
          - file_state.stat.pw_name == 'root'
          - file_state.stat.gr_name == 'example-app'
        fail_msg: Detected owner/group/mode drift on host.
        success_msg: Config permissions match baseline.
~~~

Run command:

~~~bash
ansible-playbook -i inventories/prod/hosts.yml \
  playbooks/audit-config-perms.yml \
  --limit app-prod-01
~~~

This audit only reads metadata, yet still needs privileges to **stat** target files. It works well as a CI/CD **gating check**; any host with wrong permissions causes the job to FAIL. **It does not prove every access mechanism is secure**: POSIX ACLs, symlinks, bind mounts, SELinux/AppArmor, parent directory modes, and service accounts can all influence access.

### Verifying the application user can actually read the file

Matching owner/group/mode does not completely prove the service account can read the file, because group membership, ACLs, and MAC policies (SELinux/AppArmor) also apply. In a lab, you can add a check that **reveals no contents** by running a status-only test:

~~~yaml
- name: Confirm service account can read config
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -r
      - /etc/example-app/app.conf
  become: true
  become_user: example-app
  changed_when: false
~~~

This task assumes the **example-app** user exists and **/usr/bin/test** is present on the host. **test -r** checks effective access of the executing process, adding useful evidence, yet **does not replace** real service testing (since the service may run under a sandbox, SELinux domain, or distinct filesystem view).

If the service account is denied shell/login access, run checks compatible with the host's security model—never relax login policies just to run a test.

## 9. Permissions on Inventories, `ansible.cfg`, and Ansible Code

### Inventories without passwords are still sensitive

Inventories can reveal:

- Internal IPs, hostnames, and production groupings.
- Connection details and automation usernames.
- Relationships between apps, databases, bastions, or services.
- Configuration variables exposing endpoints and policies.

Moreover, **write access to an inventory** can be even more dangerous than read access: changing **ansible_host** can redirect playbooks to the wrong host; altering group membership or host vars can apply unwanted configurations to many machines. Therefore:

1. Allow only approved groups to modify production inventories.
2. Review inventory changes like code changes.
3. Enforce branch protection/CODEOWNERS and verify host scope before deploy.
4. Check **--list-hosts**, effective variable values, and allowlists during preflight.
5. On runners, checkouts must be owned by a trusted identity and never world-writable.

### `ansible.cfg` integrity must also be protected

An **ansible.cfg** file controls inventory paths, collection paths, callback plugins, privilege escalation, remote temporary directories, and many runtime behaviors. Someone able to edit this file can change how Ansible connects and executes code even when the main playbook is untouched.

Therefore, **ansible.cfg must be code-reviewed and never writable by untrusted accounts**. Never treat a world-writable project directory as a safe place to run jobs holding production credentials.

Ansible skips auto-loading **ansible.cfg** from **the current working directory if that directory is world-writable** as a built-in safety check, yet **never rely on that check in place of proper permissions**, especially if a user specifies a config path explicitly.

### Integrity of playbooks, roles, and templates

Protecting repositories is not only about guarding secrets. If an unauthorized party modifies:

- **roles/.../tasks/main.yml**: they can add tasks running with **become**.
- **templates/app.conf.j2**: they can swap endpoints, open ports, or write secrets elsewhere.
- **group_vars/host_vars**: they can override critical variables.
- **ansible.cfg**: they can alter plugin/connection behavior.
- **requirements.yml**: they can change collections/dependencies installed in CI.

These files require **code review**, pinned dependency origins, and hardened runners. A file mode of 0644 is not inherently bad if only trusted owners can write and others can only read; what matters more is **who can modify the executed content**.

## 10. Managing Secrets, Vault, Private Keys, and Temporary Files

### Vault encrypts contents; it does not enforce filesystem rights

With Ansible Vault:

~~~bash
# Edit encrypted secrets without manually leaving plaintext files around
ansible-vault edit \
  inventories/prod/group_vars/app/vault.yml \
  --vault-id prod@prompt
~~~

Vault protects secret contents at rest. However:

- Anyone holding the Vault key and read access to the ciphertext can decrypt the data.
- Anyone able to modify the ciphertext/playbook can influence how secrets are used.
- Secrets are decrypted in memory at runtime and can be rendered to files or returned by modules.
- Editor temp files, artifact backups, logs, and stdout must be managed separately.

**Never save a Vault password inside the project directory with mode 0644**, never commit password files to Git, and never pass passwords as CLI arguments. In CI, supply keys from a secret store/credential manager at runtime and restrict process read rights.

### SSH private keys

Private keys should reside in controlled locations with standard modes such as:

~~~bash
chmod 0700 "$HOME/.ssh"
chmod 0600 "$HOME/.ssh/ansible_deploy"
~~~

This illustrates permission control on a Linux control node. Ensure proper **ownership** and verify all parent directories grant intended traversal. On ephemeral CI runners, issue short-lived private keys scoped to authorized jobs, minimize persistence, and remove them post-job as supported by the platform. An SSH key with mode 0600 can still leak if the job account is compromised or the key is logged.

### Temporary files, `become`, and file backups

Certain tasks create temp files or transfer modules over connections. When both **remote_user** and **become_user** are unprivileged accounts, Ansible may require special handling so the module-executing user can read temporary files. Check your Ansible version, **pipelining**, ACLs, and how Ansible manages remote temp paths.

**Never enable options allowing world-readable temporary files merely to bypass Permission denied.** If unavoidable, evaluate the risk and limit sensitive data; it is far better to fix privilege escalation, ACLs, or runner setup per policy.

**template/copy** modules support creating backups when requested. If a backup contains earlier credentials, that backup also requires proper owner/group/mode, retention, and deletion/encryption policies. Setting **backup: true** does not automatically protect copies under the new file's policy.

### `no_log` and `diff`

Example:

~~~yaml
- name: Apply a secret-bearing file
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/example-app/app.conf
    owner: root
    group: example-app
    mode: '0640'
  no_log: true
  diff: false
  become: true
~~~

**no_log** restricts Ansible from showing sensitive task output; **diff: false** stops file contents from leaking in diff mode. They do not purge data logged by applications, replace file permissions, or protect against flawed custom plugins/callbacks mishandling data.

## 11. Symlinks, ACLs, Mounts, and SELinux: Beyond Basic Modes

Having **mode: '0640'** on a destination file is not enough to declare safety in every case.

### Symlinks and target paths

If **/etc/example-app/app.conf** is a symlink pointing elsewhere, whether `stat` reads link metadata or target contents depends on **follow** and the module. Therefore, when a config file must be a regular file, audits should use:

~~~yaml
- name: Verify file is not a symlink
  ansible.builtin.stat:
    path: /etc/example-app/app.conf
    follow: false
  register: config_link_check

- name: File must be a regular file
  ansible.builtin.assert:
    that:
      - config_link_check.stat.exists
      - config_link_check.stat.isreg
      - not (config_link_check.stat.islnk | default(false))
~~~

Checking **stat.isreg** with **follow: false** both confirms existence and catches symlinks or wrong file types. However, symlinks could still exist on **parent directories**; critical paths require controlling ownership and write permissions along the entire chain.

### POSIX ACLs

ACLs can grant rights beyond owner/group/others. A file showing mode 0640 may still carry complex ACLs allowing or denying specific users according to the ACL mask. To inspect locally:

~~~bash
getfacl /etc/example-app/app.conf
getfacl /etc/example-app
~~~

Ansible includes the **ansible.posix** collection with ACL modules for supported systems. When using them, ensure the collection and required OS tools exist in the execution environment; never apply ACLs broadly without understanding side effects.

### SELinux and AppArmor

On hosts running **SELinux** or **AppArmor**, POSIX modes may permit access while MAC policies still deny it. A file created with the wrong **SELinux context** can also break a service after deployment. Ansible **file/template/copy** modules support SELinux context parameters on compatible systems, but follow your OS and application policy rather than guessing contexts.

Likewise, **NFS, CIFS, bind mounts, container volumes**, and specialized filesystems can map owner/UID/GID, ACLs, or modes differently from standard Linux filesystems. On container hosts, also inspect UID/GID mapping between host and container.

## 12. Controlling Permissions in CI/CD and Automation Controller

A playbook run from a laptop relies on the developer's local file modes, whereas CI/CD jobs may use:

- **Ephemeral runners:** check out the project into a temporary workspace and receive short-lived credentials.
- **Self-hosted runners:** accumulate data across jobs, requiring permission isolation and workspace cleanup.
- **Execution Environments:** containers whose UID/GID and mount paths differ from the host.
- **AWX/Automation Controller:** separate RBAC on Projects, Inventories, Credentials, Execution Environments, and Job Templates.

### Trust boundary principles

1. **PR jobs on untrusted code:** run lint, syntax checks, and synthetic tests; grant zero access to production Vault passwords or SSH private keys.
2. **Post-review/approval deploy jobs:** use approved revisions, trusted runners, and environment-specific credentials.
3. **Inventory/host limits:** fix or allowlist targets before applying, preventing workflows from letting arbitrary extra vars override scoping.
4. **Workspaces:** never share a workspace modifiable by low-privilege jobs with subsequent high-privilege production jobs.
5. **Artifacts/logs:** restrict read access and retention; never capture full `hostvars` or rendered password-bearing files.
6. **Runtime secrets:** inject per job via secret stores, AWX credentials, or Vault password sources—never bake them into EE images.

In AWX/Controller, permission to **launch a Job Template** must not imply permission to edit inventories, projects, credentials, or approve production releases. If someone can run a production JT directly to bypass workflow approvals, project filesystem permissions alone cannot protect the pipeline.

### Preflight before using production credentials

A production pipeline should verify:

| Check | Required Condition |
| --- | --- |
| Repository revision | Reviewed Git SHA, clean working tree matching policy |
| Project filesystem | Not world-writable; files/dirs match owner/group |
| Inventory | Correct environment, approved host list and vars |
| SSH/Vault credentials | Readable only by authorized jobs |
| Execution Environment | Tested and pinned image/collection versions |
| Remote config policy | Owner/group/mode on every critical path |
| Post-deploy health | Service can read config and operates normally |
| Audit | No leaked secrets; PASS/FAIL evidence retained |

**Never equate chmod success with deployment success.** A service unable to read a file or returning HTTP errors must still be caught by post-checks.

## 13. Common Mistakes and Fixes

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Ansible reports Permission denied reading inventory | Job user lacks rights on file or parent dir | Inspect **namei -l**, owner/group, ACLs, and runner user |
| Config file gets mode 0644 despite holding passwords | Module lacks explicit mode or inherits defaults | Specify **mode: '0640'** or 0600 explicitly |
| Service cannot read app.conf even at mode 0640 | Service account not in group, missing dir traversal, or MAC denial | Check group membership, parent dir mode, SELinux/AppArmor |
| Running chmod -R 777 to fix errors | Opens wide access, risking tampering/code injection | Manage per path type, owner/group, and ACLs |
| Unquoted mode in YAML | Parser misinterprets octal; Ansible sets wrong bits | Always quote: **mode: '0640'** |
| Git checkout loses mode 0640 | Git does not store full POSIX permissions | Set runner umask/provisioning permissions and re-audit |
| Vault file encrypted, yet plaintext backups leak | Secret decrypted/rendered into other files | Secure target files, backups, logs, and artifacts |
| CI fails unable to open SSH key | Key owner/mode mismatches runner user | Provision keys per job; verify user and mode 0600 |
| File mode looks right yet access still denied | ACL mask, SELinux/AppArmor, or mount policy | Check `getfacl`, security contexts, and mount flags |
| Destination turns out to be a symlink | Path replaced or template followed link unexpectedly | Audit with **follow: false**; protect parent directories |
| Audit PASSes because earlier task auto-fixed drift | Audit and remediation mixed together | Run read-only audit playbook before applying changes |
| Accounts outside team can edit inventory | Project/parent dir writable too broadly | Tighten write rights, enforce branch protection and reviews |
| Vault used yet private keys still leak | Vault did not protect separately provisioned keys | Use secret manager, 0600, isolated runners |
| Ansible uses no_log yet secret appears in app logs | `no_log` only limits Ansible task logging | Classify output at every tier and secure log sinks |
| **--check** PASSes yet real apply fails | Check mode cannot simulate everything or path absent yet | Real staging/canary test, post-checks, and rollback |

## 14. Rollout and Verification Workflow Before Fleet Deployment

A practical workflow can follow gated stages:

~~~mermaid
flowchart TD
    A[Review permission and inventory changes] --> B[Verify project/runner ACLs and Vault]
    B --> C[Check target hosts, syntax, and effective vars]
    C --> D[Audit existing permissions - read only]
    D --> E{Drift understood and approved?}
    E -- No --> F[Halt and investigate]
    E -- Yes --> G[Check mode on canary]
    G --> H[Apply scoped owner/group/mode]
    H --> I[Re-audit and test service reading config]
    I --> J{PASS?}
    J -- No --> K[Contain and controlled rollback]
    J -- Yes --> L[Expand in batches]
    L --> M[Post-check and save secret-free evidence]
~~~

Operational steps to remember:

- **Scope:** select inventory, **--list-hosts**, **--limit**, confirm canary group.
- **Preflight:** validate variables and paths before escalating with **become**.
- **Read-only audit:** detect pre-existing drift from baseline before making edits.
- **Preview:** run **--check** (and **--diff** only for non-sensitive tasks); do not assume check mode handles all cases.
- **Apply:** declare owner/group/mode explicitly; never run uncontrolled recursive chmod.
- **Post-check:** run **stat/assert**, test read access as the service user, verify service/health.
- **Evidence:** retain host, mode, owner, group, config revision, PASS/FAIL result, and timestamp; **never log plaintext secrets**.
- **Rollback:** know prior config and owner/group/mode, keep secure backups, and know how to restore the service if permission changes cause disruption.

When changing permissions on critical files like SSH configs, sudoers, firewalls, private keys, or database configs, prepare emergency access and a canary first. Wrong permissions can lock out Ansible's own control path.

## 15. Practice Exercises

**Exercise 1 — Explaining modes.** Contrast 0640, 0600, 0750, and 0700. Why does `app.conf` usually not need the execute bit while `/etc/example-app` needs the traverse bit?

**Exercise 2 — Permission denied on parent directory.** File **/srv/project/inventories/prod/hosts.yml** has mode 0640 and group `ansible-ops`, and the runner belongs to that group, yet Ansible cannot read it. Outline steps using **namei -l**, **stat**, and **getfacl** to find the cause.

**Exercise 3 — Protecting rendered secrets.** A template consumes **vault_app_db_password**. Write a **template** task creating a file owned by `root:example-app` with mode 0640, `no_log`, and `diff: false`; explain why the parent directory must also be checked.

**Exercise 4 — Read-only audit.** Write a playbook using only **stat** and **assert** that FAILS if `app.conf` has owner/group/mode differing from policy, even if Ansible itself can still read the file. Why must you not put a `file` task fixing the mode right before `assert` in an audit job?

**Exercise 5 — Git and CI.** A developer sets inventory mode 0600 on a laptop, yet CI checkouts still yield broader permissions. Explain why and recommend project/umask/runner permissions plus branch protection rules.

**Exercise 6 — Project write access.** Account A cannot sudo on production, yet can edit **ansible.cfg** and playbooks that production CI runs with high privileges. Analyze this indirect privilege escalation vector and how to mitigate it via code review, RBAC, and write restrictions.

**Exercise 7 — Symlinks and MAC.** **stat.mode** reports the expected mode on a file, yet the service cannot read it—or the config path turns out to be a symlink. Describe how to check `follow=false`, group membership, ACLs, SELinux/AppArmor, and parent directories.

**Exercise 8 — Vault and backups.** `vault.yml` is encrypted, yet **template backup: true** leaves behind an old `app.conf` containing plaintext passwords. Propose policies for backups, permissions, retention, and proving no secret data enters logs or CI artifacts.

**Exercise 9 — Multi-host rollout.** Draft a rollout plan to remediate permissions across 50 hosts: audit, drift analysis, canary, check mode, batched apply, post-checks via `stat` and health checks, and storing a secret-free manifest. Define rollout stop conditions.

**Exercise 10 — Matching service access.** If a service runs as user **example-app** but does not belong to the group assigned to the file, compare options: changing the file's group, updating group membership under change control, applying a targeted ACL, or running the service under a different user. Explain trade-offs and post-checks.

## 16. Key Takeaways

- **File permissions and directory permissions are distinct layers:** you need read permission on the file and traversal permission across every parent directory; directory write rights affect entry integrity.
- **Explicitly set owner, group, and mode in Ansible** via **file**, **copy**, or **template**; quote octal modes like **'0640'**.
- **Protect both the control node and managed nodes:** target file modes do not protect inventories, project files, private keys, or logs on runners.
- **Inventories and code are integrity-critical assets**, even without passwords. Write permissions can be as dangerous as reading secrets.
- **Vault protects encrypted data at rest**, not rendered files, temporary files, backups, stdout, or in-memory runtime secrets.
- **Separate read-only audits from remediation:** measure drift with **stat/assert** before fixing, then re-verify permissions and service readability.
- **Never fix Permission denied with 777 or world-readable temp directories.** Identify the actual owner, group, ACLs, umask, interpreter, runner account, and MAC policy.
- **Control CI/CD, AWX, and Execution Environments:** branch reviews, runner identities, credential scopes, inventory limits, RBAC models, and artifact retention.
- **Canaries and post-checks are mandatory for critical permission changes:** the right mode on paper does not prove the service works properly.

Controlling permissions on configuration files, inventories, and project directories keeps infrastructure **confidential, tamper-resistant, and operable** across all environments. A sound permission policy is **explicitly declared, verifiable per host, compatible with service accounts, and free of bypasses for unauthorized users or jobs**.

# Installing the JDK and Preparing a Service Account for a Java Application

> **Chapter:** Application Deployment  
> **Module scope:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — automating infrastructure configuration with Ansible from inventories, connections, playbooks, modules, and Jinja2 variables to roles, collections, Vault, change validation, and consistent multi-host operations.

## 1. The Problem: What Must a Server Have Ready Before Deploying Java?

Suppose a team operates a JAR-based Java application on two Linux hosts. Copying `app.jar` and running `java -jar app.jar` is only successful and safe when the target machine already meets fundamental prerequisites:

1. A Java version compatible with the application is installed from a trusted package source.
2. The `java` and (when local development/compilation is needed) `javac` commands work at the expected version.
3. A **dedicated service account**, such as `javaapp`, exists so the application process runs with least privilege.
4. A group and deployment, configuration, and data directories exist with clear ownership.
5. The playbook can run repeatedly across multiple hosts without needlessly recreating users or altering permissions.
6. Operators can preview changes, verify results, and know which prerequisite has not been met.

The goal of this lesson is **preparing the Java runtime baseline with Ansible**, not completing a build pipeline, distributing JARs, or starting the application. Subsequent steps will rely on a clear "handoff contract" so JAR deployment and systemd service creation tasks can build on it cleanly.

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish a JDK from a JRE, choose Java packages by OS, and verify the actual active version.
- Organize an Ansible inventory and variables to apply one playbook across multiple hosts.
- Use the `package`, `group`, `user`, `file`, and `command` modules in a repeatable way.
- Separate the privileges of the SSH automation account from the privileges of the Java process.
- Design the locations and permissions for artifacts, configuration files, and writable data.
- Spot risks such as multiple JDKs, missing repositories, pre-existing users, or misconfigured permissions.
- Verify results using `--check`, `--diff`, runtime verification commands, and phased rollouts.

## 2. Choosing a JDK and the Right Version

### 2.1. How Does a JDK Differ from a JRE?

- **JRE (Java Runtime Environment):** the component used to execute Java applications. In modern Java releases, the runtime may be shipped directly with the JDK or via a separate runtime package.
- **JDK (Java Development Kit):** includes the runtime plus tools such as `javac`, `jar`, `jcmd`, and `jstack` depending on the vendor. A JDK is useful for inspection/diagnostics and required if the host actually needs to compile code.
- **JDK distributions:** OpenJDK from OS repositories, vendor builds from other providers, or internal artifacts. Each option has its own installation, update, and support model.

In this lesson, we use **OpenJDK 17** as a learning example. Do not assume every application must run on 17: teams must choose the version based on build requirements, dependencies, compatibility testing, and the application's support policy.

| Example Operating System | JDK 17 Package | Package Manager | Notes |
|---|---|---|---|
| Ubuntu 22.04/24.04 | `openjdk-17-jdk` | APT | Repo must be reachable; cache refresh may be required |
| Red Hat Enterprise Linux 9 | `java-17-openjdk-devel` | DNF | Corresponding package repo must be enabled and accessible |
| Other distros | **Unspecified** | Distro-dependent | Must be tested and mapped explicitly |

Different package names do not mean the way the playbook invokes the Java executable must differ. On the two illustrated platforms, package manager installation typically sets up managed executable paths such as `/usr/bin/java` and `/usr/bin/javac`. However, **when multiple Java versions are installed side by side**, those paths may point to another version via the alternatives mechanism.

### 2.2. Decisions to Make Before Installing

| Question | Decision in This Example |
|---|---|
| Runtime only or full JDK? | Install JDK 17 to have both `java` and `javac` |
| Install from where? | Managed OS package repositories |
| Pin exact minor patch update? | **Unpinned**: `state: present` installs the version available in the repo |
| Support every Linux distro? | Covers only the declared Ubuntu and RHEL releases |
| Actively alter `alternatives` on the host? | No; check the active version and handle separately if it differs |
| Set system-wide `JAVA_HOME`? | Not yet; configure only for applications/tools that genuinely require it |

This separates two goals: **installing the Java 17 package** and **verifying that `java` actually runs Java 17**. On a host with multiple JDKs, those two are not synonymous.

## 3. The Application Account Must Be Separate from the Deployment Account

Ansible connects to the host over SSH using the account specified by the inventory/connection, such as `ansible_user=automation`. That account may have `sudo` privileges; the playbook uses `become: true` when installing packages, creating users, and configuring system directories.

However, the Java process should run as an **unprivileged service account** such as `javaapp`:

~~~mermaid
flowchart TD
    A["Ansible controller"] -->|"SSH: automation"| B["Managed Linux host"]
    B -->|"become: true for admin tasks"| C["root: install JDK, create user, set permissions"]
    C --> D["root owns JAR and config"]
    C --> E["javaapp owns data directory"]
    F["systemd at app deployment"] -->|"User=javaapp"| G["Java process"]
    G -->|"Reads"| D
    G -->|"Reads/writes"| E
~~~

This separation limits the blast radius if the application has a security vulnerability: the Java process does not need permissions to install packages, alter systemd units, or modify its own JAR file.

### 3.1. Designing the `javaapp` Account

| Attribute | Setting in This Lesson | Rationale |
|---|---|---|
| User | `javaapp` | Dedicated to the application process |
| Primary group | `javaapp` | Groups file/directory access permissions |
| System account | `system: true` | Assigned system identity per distro policy |
| Home | `/var/lib/javaapp` | Aligns with where application state lives |
| Auto-create home | `create_home: false` | Directory permissions are managed explicitly |
| Login shell | Distro-specific `nologin` | Not meant for interactive login sessions |
| Password | `password_lock: true` | Locks local password authentication on Linux |

**Limitations to understand:** using a `nologin` shell and locking the password **is not an absolute sandbox**. Key-based access paths, SSH/PAM/sudo configuration, kernel permissions, namespaces, and service policies must still be managed. Ansible also will not convert an existing user into a new "system UID" merely by setting `system: true`; if `javaapp` already exists on the host, inspect its state and origin before modifying it.

Do not use `become_user: javaapp` for all setup tasks. Installing packages, creating users, and writing to `/etc` require administrative privileges; switch context to `javaapp` only when verifying the application's runtime permissions.

### 3.2. Directory Conventions

| Path | Owner:group | Mode | What Should the Application Do? |
|---|---|---|---|
| `/opt/javaapp` | `root:javaapp` | `0750` | Read/execute artifacts, never modify them |
| `/etc/javaapp` | `root:javaapp` | `0750` | Read granted config files, never modify them |
| `/var/lib/javaapp` | `javaapp:javaapp` | `0750` | Write data, cache, and state in a controlled location |
| `/var/log/javaapp` (if using log files) | `javaapp:javaapp` | `0750` | Write logs when file-based logging is designed |

`root:javaapp` with `0750` means root has read/write/execute permissions on the directory; members of the `javaapp` group can read and traverse into the directory but cannot write. The JAR file itself should grant read access to the group, e.g., `root:javaapp`, `0640`. Ensure every parent directory allows appropriate traversal; fixing permissions on the final file alone will not overcome a blocked parent directory.

In the hands-on example, we create the first three directories. A log directory is only needed when file-based logging is chosen; an application writing to stdout/stderr collected by systemd/journald may not need `/var/log/javaapp`.

## 4. Project Structure and Inventory Used in This Lesson

Create a sample project:

~~~text
java-infra/
├── inventory/
│   ├── hosts.yml
│   └── group_vars/
│       └── java_nodes.yml
└── playbooks/
    └── prepare-java.yml
~~~

The inventory defines the group of hosts permitted to be managed:

~~~yaml
# inventory/hosts.yml
---
all:
  children:
    java_nodes:
      hosts:
        java-canary.example.net:
        java-prod-01.example.net:
        java-prod-02.example.net:
~~~

**These hostnames are for illustration only.** In a real environment, the inventory must use real hostnames/IPs, SSH sources, and authentication policies established by your organization.

Place project variables in `inventory/group_vars/java_nodes.yml`:

~~~yaml
# inventory/group_vars/java_nodes.yml
---
java_app_user: "javaapp"
java_app_group: "javaapp"
java_app_home: "/var/lib/javaapp"
java_app_install_dir: "/opt/javaapp"
java_app_config_dir: "/etc/javaapp"
java_app_state_dir: "/var/lib/javaapp"
~~~

The `java_app_*` variables form the deployment interface for the playbook. Clear prefixes prevent collisions with generic variables such as `user`, `home`, or `group`. There are no DB passwords, tokens, or API keys in this variable group; if secret variables are introduced later, they should be supplied via Ansible Vault or an equivalent secret management system.

**Why not store JDK package names directly in `group_vars`?** In this example, they depend on the OS platform, so the package mapping lives in the playbook. Larger projects can move that part into role `defaults`/`vars` and publish an appropriate contract to avoid updating many inventories when changing JDK versions.

## 5. Complete Playbook: Installing the JDK, Creating the User, and Creating Directories

This is a self-contained playbook targeting **Ubuntu 22.04/24.04 and RHEL 9**. We explicitly check the distro instead of silently picking an approximate package on unsupported platforms.

~~~yaml
# playbooks/prepare-java.yml
---
- name: Prepare baseline platform for Java application
  hosts: java_nodes
  gather_facts: true
  become: true

  vars:
    jdk_package_by_distribution:
      Ubuntu: openjdk-17-jdk
      RedHat: java-17-openjdk-devel

    nologin_shell_by_distribution:
      Ubuntu: /usr/sbin/nologin
      RedHat: /sbin/nologin

  pre_tasks:
    - name: Accept only distros tested in this example
      ansible.builtin.assert:
        that:
          - >-
            (ansible_facts['distribution'] == 'Ubuntu'
             and ansible_facts['distribution_version'] in ['22.04', '24.04'])
            or
            (ansible_facts['distribution'] == 'RedHat'
             and ansible_facts['distribution_major_version'] == '9')
        fail_msg: >-
          This example only defines JDK packages and nologin shells for Ubuntu
          22.04/24.04 and RHEL 9; add mappings and test before supporting
          other operating systems.

    - name: Check that the service account nologin shell exists
      ansible.builtin.stat:
        path: "{{ nologin_shell_by_distribution[ansible_facts['distribution']] }}"
      register: java_nologin_shell

    - name: Fail if the nologin shell path is invalid
      ansible.builtin.assert:
        that:
          - java_nologin_shell.stat.exists
          - java_nologin_shell.stat.isreg
        fail_msg: "No valid nologin shell found on target host."

  tasks:
    - name: Install OpenJDK 17 by distro
      ansible.builtin.package:
        name: "{{ jdk_package_by_distribution[ansible_facts['distribution']] }}"
        state: present

    - name: Create dedicated application group
      ansible.builtin.group:
        name: "{{ java_app_group }}"
        system: true
        state: present

    - name: Create non-login Java service account
      ansible.builtin.user:
        name: "{{ java_app_user }}"
        group: "{{ java_app_group }}"
        system: true
        create_home: false
        home: "{{ java_app_home }}"
        shell: "{{ nologin_shell_by_distribution[ansible_facts['distribution']] }}"
        password_lock: true
        state: present

    - name: Prepare install, config, and state directories
      ansible.builtin.file:
        path: "{{ item.path }}"
        state: directory
        owner: "{{ item.owner }}"
        group: "{{ item.group }}"
        mode: "{{ item.mode }}"
      loop:
        - path: "{{ java_app_install_dir }}"
          owner: root
          group: "{{ java_app_group }}"
          mode: "0750"
        - path: "{{ java_app_config_dir }}"
          owner: root
          group: "{{ java_app_group }}"
          mode: "0750"
        - path: "{{ java_app_state_dir }}"
          owner: "{{ java_app_user }}"
          group: "{{ java_app_group }}"
          mode: "0750"

    - name: Verify the active java executable path
      ansible.builtin.command: /usr/bin/java -version
      register: java_version_result
      changed_when: false
      when: not ansible_check_mode

    - name: Verify the javac compiler is present
      ansible.builtin.command: /usr/bin/javac -version
      register: javac_version_result
      changed_when: false
      when: not ansible_check_mode

    - name: Ensure both java and javac are Java 17
      ansible.builtin.assert:
        that:
          - >-
            (java_version_result.stdout ~ java_version_result.stderr)
            is search('version "17[.]')
          - >-
            (javac_version_result.stdout ~ javac_version_result.stderr)
            is search('javac 17[.]')
        fail_msg: >-
          JDK 17 was requested, but active java/javac do not report version 17.
          Check alternatives configuration.
      when: not ansible_check_mode

    - name: Verify javaapp can write to the state directory
      ansible.builtin.command:
        argv:
          - /usr/bin/test
          - -w
          - "{{ java_app_state_dir }}"
      become_user: "{{ java_app_user }}"
      changed_when: false
      when: not ansible_check_mode
~~~

### 5.1. Explaining the Execution Flow

~~~mermaid
flowchart TD
    A["SSH to java_nodes group"] --> B["Gather host facts"]
    B --> C{"Supported distro/version?"}
    C -->|No| X["Fail before modifying host"]
    C -->|Yes| D["Check nologin shell"]
    D --> E["Install JDK 17"]
    E --> F["Create javaapp group and user"]
    F --> G["Create directories with ownership/mode"]
    G --> H{"Running in check mode?"}
    H -->|Yes| I["Skip verification commands that cannot be simulated"]
    H -->|No| J["Verify java, javac, and write permission"]
    J --> K["Host ready for JAR deployment step"]
~~~

Key mechanics to understand:

- `gather_facts: true` populates `ansible_facts['distribution']` and the distro version used to choose the package and shell. If fact gathering is disabled from an outer play, this mapping will not work.
- `become: true` enables managing system packages and users. It requires valid privilege escalation on the host, typically sudo.
- `ansible.builtin.assert` runs before any modifications, so unsupported hosts will not have the wrong packages installed.
- `ansible.builtin.package` uses the package manager backend Ansible detects; it is declarative, and `state: present` avoids reinstalling an existing package.
- `group` is created **before** `user` so the user receives the right primary group.
- `user` with `system: true` creates a service account; `password_lock: true` applies to Linux. Handle separately if `javaapp` already exists with different attributes.
- `file` ensures directories exist and manages owner/group/mode as declared.
- The `command` tasks are used for **verification**, so they set `changed_when: false`. They are skipped in check mode because the environment may not yet have the packages after a simulated install.
- The permission check under `become_user: javaapp` only needs this account to access the state directory; it does not alter the play's initial SSH user.

### 5.2. Why Not Call `shell: "apt install …"` or `useradd` Directly?

Raw shell commands make it hard for Ansible to know the current state. For instance, running `useradd javaapp` again when the user already exists fails with an error, whereas the `user` module with `state: present` inspects and maintains the desired state. Using `package`, `group`, `user`, and `file` makes tasks more **idempotent** and reports accurate `changed` statuses for operational visibility.

Idempotency does not mean a task can never alter the system again. If an owner or mode is altered outside Ansible, the next run restores the declared state; that is an intentional change and should be reviewed.

## 6. Verifying the JDK After Installation

### 6.1. `java -version` Differs from `javac -version`

On the prepared host:

~~~bash
java -version
javac -version
readlink -f /usr/bin/java
readlink -f /usr/bin/javac
~~~

Illustrative output:

~~~text
openjdk version "17.0.x" ...
OpenJDK Runtime Environment ...
OpenJDK 64-Bit Server VM ...

javac 17.0.x
~~~

The `17.0.x` string is illustrative notation, not an actual Java release. On many JDKs, `java -version` writes to **stderr**, while `javac -version` writes to stdout; the Ansible example concatenates both streams to check them.

**Note on multiple Java versions:** installing `openjdk-17-jdk` does not necessarily switch `/usr/bin/java` from Java 11 or 21 to 17. `update-alternatives` on Ubuntu or `alternatives` on RHEL may be pointing to another version. Decide explicitly whether to change the **system-wide** default or configure the service to use the absolute path of a specific JDK; never change the global default automatically if the host runs other Java applications.

### 6.2. Is `JAVA_HOME` Needed?

Many build tools like Maven/Gradle, scripts, or applications require `JAVA_HOME`. Meanwhile, a systemd command such as:

~~~ini
ExecStart=/usr/bin/java -jar /opt/javaapp/app.jar
~~~

does not require `JAVA_HOME` if `/usr/bin/java` points to the right version. When a tool does need this variable, determine the JDK path **for the operating system and architecture in use**. On Linux, you can inspect:

~~~bash
readlink -f /usr/bin/javac

# For standard JDKs structured as <JDK_HOME>/bin/javac:
dirname "$(dirname "$(readlink -f /usr/bin/javac)")"
~~~

The second command illustrates extracting the parent directory of `bin`. Verify the actual path rather than hardcoding `/usr/lib/jvm/java-17-openjdk-amd64` on all hosts, as directory names vary across distros and CPU architectures.

If the application needs `JAVA_HOME`, set it in the **application service configuration** or its runtime environment. Avoid editing `/etc/environment` or system-wide profiles just to support one process, especially when a host runs multiple applications using different JDKs.

## 7. Verifying Permissions and Finalizing the Handoff Contract for JAR Deployment

After running the playbook, the expected layout is:

~~~text
/opt/javaapp/        root:javaapp    0750
/etc/javaapp/        root:javaapp    0750
/var/lib/javaapp/    javaapp:javaapp 0750
~~~

Run these checks on a test host:

~~~bash
id javaapp
getent passwd javaapp
getent group javaapp

ls -ld /opt/javaapp /etc/javaapp /var/lib/javaapp

# Test permissions under the runtime identity itself
sudo -u javaapp test -r /opt/javaapp
sudo -u javaapp test -w /var/lib/javaapp

# The following is expected to fail: runtime must not write to the artifact dir
sudo -u javaapp test -w /opt/javaapp
~~~

The last command returning a non-zero exit code is the **expected result** under the chosen owner/mode model, unless extra ACLs or permissions were granted. Do not put it in the playbook as a default "must succeed" task.

When deploying the JAR in the next step, you can use `copy` or `get_url` from a verified artifact source, for example:

~~~yaml
# Illustrative snippet for the next stage, not part of the JDK preparation playbook
- name: Place application artifact so javaapp has read-only access
  ansible.builtin.copy:
    src: files/app.jar
    dest: /opt/javaapp/app.jar
    owner: root
    group: javaapp
    mode: "0640"
  notify: Restart Java app
~~~

The `files/app.jar` source in this snippet must be placed on the controller where Ansible's loader searches, such as the playbook or role `files/` directory. The artifact must come from a build pipeline with version management, checksums, and a trusted release source. This snippet only illustrates file permissions; it does not provide the `Restart Java app` handler or a full deployment.

The `javaapp` account cannot replace `app.jar`, but can read it through the `javaapp` group. In a systemd service unit, you can specify:

~~~ini
# /etc/systemd/system/javaapp.service
# Example for the application deployment stage, not created/started at this step
[Unit]
Description=Demo Java application
After=network.target

[Service]
Type=simple
User=javaapp
Group=javaapp
WorkingDirectory=/var/lib/javaapp
ExecStart=/usr/bin/java -jar /opt/javaapp/app.jar
Restart=on-failure

[Install]
WantedBy=multi-user.target
~~~

That unit is meaningful only after the JAR file exists and application configuration is in place. Do not start the unit just because JDK installation finished. In real deployments, add resource limits, secret delivery, logging, readiness checks, restart policies, and hardening per operational requirements.

### Why Not Set Ownership of `/opt/javaapp` to `javaapp:javaapp`?

If the Java process can directly modify its own executable file, an application vulnerability could lead to unapproved modifications to the artifact outside pipeline control. Keeping write ownership of the artifact with root/the pipeline while giving the runtime user read-only access preserves clear boundaries. Conversely, runtime state that must be written frequently should belong to the runtime user.

## 8. Multi-Host Operations with Inventory, Limits, and Check Mode

### 8.1. Practical Verification Sequence

From the `java-infra/` directory, on an Ansible controller with connectivity and required privileges:

~~~bash
# 1. Inspect which hosts actually belong to which groups
ansible-inventory -i inventory/hosts.yml --graph

# 2. Preview the host scope selected by the playbook
ansible-playbook -i inventory/hosts.yml \
  playbooks/prepare-java.yml --list-hosts

# 3. Validate playbook structure and syntax
ansible-playbook -i inventory/hosts.yml \
  playbooks/prepare-java.yml --syntax-check

# 4. Dry-run on a single canary host
ansible-playbook -i inventory/hosts.yml \
  playbooks/prepare-java.yml \
  --check --diff --limit java-canary.example.net

# 5. Execute for real on canary after review
ansible-playbook -i inventory/hosts.yml \
  playbooks/prepare-java.yml \
  --limit java-canary.example.net

# 6. Re-run on canary to verify idempotency
ansible-playbook -i inventory/hosts.yml \
  playbooks/prepare-java.yml \
  --limit java-canary.example.net
~~~

`--syntax-check` does not prove SSH, sudo, or repositories work. `--check` also does not actually install packages or create users, so the sample playbook **skips command checks that require the prepared runtime** in check mode. To verify `java`/`javac` and write permissions, you still need an actual run on a test host or dedicated lab environment.

If another tool modifies packages on the same host group concurrently with the playbook, package manager lock errors or race conditions can occur. Coordinate rollouts and pipelines so multiple tools do not mutate the same baseline unexpectedly.

### 8.2. Expanding Deployment After Canary

Once verified on the first host, you can expand across the group in a controlled manner. Ansible supports the `serial` keyword at the play level, for example:

~~~yaml
- name: Prepare one host at a time
  hosts: java_nodes
  serial: 1
  become: true
  gather_facts: true
  tasks:
    # JDK and service account preparation tasks are reused here.
~~~

This **illustrates limiting concurrent hosts**, not a complete replacement for the playbook in section 5. In multi-task projects, extract the logic into a role to avoid duplicating tasks and keep the same variable contract across staging and production.

### 8.3. Interpreting `changed` and `ok` Results

The first run may report `changed` for package installation, group/user creation, or directory creation. Subsequent runs under unchanged conditions typically report `ok` for those tasks. If later runs keep reporting `changed`, check:

- Is another automation tool modifying ownership/mode or account attributes?
- Are variables in `group_vars` or `host_vars` being overridden by Ansible's variable precedence?
- Did the OS/package manager update a package or alter metadata?
- Is a `command`/`shell` task missing state conditions so it reports changed on every run?

Do not judge idempotency solely by `changed=0`: ensure **the actual state matches requirements**, especially regarding the active Java version and runtime permissions.

## 9. Scaling into a Reusable Role

When the same JDK and Java account setup is shared across multiple applications, package it into a `java_runtime` role with this structure:

~~~text
roles/
└── java_runtime/
    ├── defaults/
    │   └── main.yml
    ├── meta/
    │   └── argument_specs.yml
    ├── tasks/
    │   └── main.yml
    └── README.md
~~~

The role can expose variables such as `java_runtime_jdk_major`, `java_runtime_user`, `java_runtime_install_dir`, and supported operating systems. **Do not expose every path or module option arbitrarily** without a real need. A clean contract should distinguish:

| Input Group | Should It Be Public? | Recommendation |
|---|---|---|
| Supported JDK versions | Yes | Restrict to tested versions and package mappings |
| Service user/group | Yes | Stable defaults with name and conflict checks |
| Install, config, state dirs | Yes if projects differ | Validate absolute paths and consistent owner/mode |
| Internal distro package names | Usually internal | Resolved from tested mappings |
| Task list, handler names | Internal | Do not force callers to know internal implementation |
| Hostname, SSH port, sudo password | Outside role | Managed by inventory, connection, and secret management |

The role should declare types and constraints via `meta/argument_specs.yml` and validate business preconditions with `assert` before altering hosts. In multi-team environments, publish the role in an Ansible collection and invoke it via FQCN, such as `acme.platform.java_runtime` (provided that collection is actually created and installed).

### Connection to Ansible Vault

**Linux service accounts do not need a login password by default.** Do not generate a `javaapp_password` or store a random password in inventory just because a role creates a user. For an account running only a systemd service, `password_lock: true` paired with OS policies is simpler and lower-risk than distributing an unnecessary password.

If the application later needs to connect to a database or call APIs, manage application credentials using Vault or an organization-approved secret store. Distinguish between:

- Secrets supplied to the **Java application** (DB passwords, tokens).
- Passwords used to **decrypt Ansible Vault files** on the controller.
- **SSH/sudo** credentials used by Ansible to manage hosts.

These three have separate lifecycles, owners, and access controls. Avoid plaintext secrets in `group_vars`, debug output, public environment variables, or command lines; apply `no_log` on tasks handling sensitive data and control pipeline logs and artifacts.

## 10. Common Errors and How to Handle Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `No package matching ...` | Repo disabled, distro lacks declared package | Verify distro/version, repositories, and package name before editing mapping |
| `Failed to lock apt/dnf database` | Another package update is running | Check concurrent jobs, coordinate update schedules; do not blindly delete lock files |
| `/usr/bin/java` runs Java 21 after installing JDK 17 | Alternatives selects another version | Inspect `readlink -f` and multi-JDK policy; configure the service explicitly for 17 |
| `javac: command not found` | Only JRE or non-compiler package installed | Check JDK package (not runtime-only), PATH, and symlinks |
| `nologin shell` does not exist | Path differs across distros or OS variants | Use `stat` and accurate per-platform mapping |
| `useradd: user already exists` with raw shell | Non-idempotent script | Use `ansible.builtin.user` and inspect pre-existing accounts |
| Creating user fails because group does not exist | Wrong task ordering | Create `group` before `user` |
| `Permission denied` when app writes state | Incorrect owner/group/mode on `/var/lib/javaapp` | Check directory permissions and parent directories; test with `become_user` |
| `Permission denied` when reading JAR | Artifact group differs from runtime group or mode too strict | Grant `root:javaapp` and appropriate read/traverse permissions |
| Runtime user can modify `app.jar` | Artifact owned by `javaapp` or group-writable mode | Keep artifact owned by root/pipeline, grant read-only access to runtime |
| `become: true` fails | SSH user lacks sudo or escalation method missing | Fix permissions and privilege escalation config per policy |
| Check mode reports many skipped tasks | `command` tasks cannot be simulated or postconditions do not exist yet | Test on a real staging host; do not treat check mode as operational proof |
| Adding a new host makes playbook fail | New distro/version lacks mapping | Add tested support; do not bypass assertions unconditionally |
| Two playbooks flip owner/mode back and forth | Multiple sources managing the same directory | Unify ownership and permission contracts for each path |

### Anti-Patterns to Avoid

**Installing a JDK via an arbitrary downloaded script:**

~~~yaml
# Do not use instead of a package manager without source controls
- name: Install Java via uncontrolled shell script
  ansible.builtin.shell: "curl https://example.invalid/install-jdk.sh | sh"
~~~

This approach makes it hard to verify integrity, `changed` status, version, and permissions of executed content. If you must install a JDK distribution from an artifact outside OS repositories, manage signatures/checksums, internal mirrors, and explicit versions.

**Running the application as root:**

~~~ini
# Practice to avoid for a normal application
[Service]
User=root
ExecStart=/usr/bin/java -jar /opt/javaapp/app.jar
~~~

Applications do not need root privileges to serve typical web traffic. Isolate a runtime user and grant special capabilities/privileges only with reviewed technical justification.

**Opening entire directories with mode 0777:**

~~~yaml
# Avoid in shared environments
mode: "0777"
~~~

`0777` lets any local user write files, breaking permission boundaries. The right fix is setting explicit owner, group, mode, and ACLs.

## 11. Hands-On Exercise

**Scenario:** A company has three Linux machines in group `java_nodes`: one Ubuntu 22.04 canary, one Ubuntu 24.04 production machine, and one RHEL 9 machine. The application will run as `payment-api`, store artifacts under `/opt/payment-api`, and write data to `/var/lib/payment-api`. The build has been verified compatible with OpenJDK 17.

### Requirements

1. Create an inventory and group variables using the runtime account `payment-api` instead of `javaapp`, keeping the specified paths.
2. Adjust the per-distro package mapping to match the exercise scope. Explain why `openjdk-17-jdk` cannot be hardcoded for RHEL.
3. Create the group, a non-login system user, and the install/config/state directories with appropriate ownership and modes. Do not set an unnecessary Linux password on the account.
4. Add checks for `java -version` and `javac -version`, and use `readlink -f` if the active version is not 17.
5. Run `--syntax-check` and `--check --diff --limit` on canary, then run for real on canary when the environment allows.
6. Re-run the playbook and explain any task that still reports `changed`. In a lab environment, intentionally break the state directory's permissions, re-run, and observe Ansible restore `0750`.
7. Describe the permissions needed on a root-owned JAR so the `payment-api` account can read it without overwriting it.
8. Assuming the application requires a service token, propose an appropriate secret source and distinguish that token from the Ansible Vault password and SSH credentials.
9. Plan a phased rollout for the two production hosts using `--limit` or `serial`, verifying the application at each phase before expanding.

### Comprehension Check Questions

- Why does `system: true` not replace checking for an existing user?
- Does `state: present` guarantee an exact Java patch version?
- When Java 11, 17, and 21 are all installed, how do you tell which Java runs via `/usr/bin/java`?
- Why should root own the JAR while the service account owns the data directory?
- Why can't a single `--check` run confirm that the new package is installed and `java -version` is right?
- If the application does not need `javac`, which parts of the contract and verification should change when choosing a runtime-only package instead of a JDK?

**Completion criteria:** You install the right JDK package on each supported distro, verify the active version, create an unprivileged service account, configure file and directory permissions, re-run the playbook consistently, and know how to hand off the environment to the JAR/systemd deployment step.

## 12. Knowledge Summary

Preparing a server for Java with Ansible is a controlled sequence of prerequisites: **select JDK version → determine per-distro package → install declaratively → create service group/user → set directory permissions → verify Java and runtime account → roll out across multiple hosts in a controlled way**.

The `ansible.builtin.package`, `group`, `user`, `file`, `assert`, and `command` modules express desired state and clear verification conditions. Separating the automation account from `javaapp`, keeping artifacts/configs owned by root, and keeping runtime data owned by the service user eliminates unnecessary privileges. Combining inventory, Jinja2 variables, roles, collections, Vault, and properly scoped `--check --diff` enables DevOps teams to prepare Java hosts consistently before putting applications into production.

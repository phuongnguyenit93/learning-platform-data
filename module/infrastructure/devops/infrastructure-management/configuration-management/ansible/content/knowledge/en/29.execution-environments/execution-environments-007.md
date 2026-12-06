# Supplying Inventory, Configuration, and Secrets into Containers with Least-Scope Access

## 1. The problem: one execution environment, each job receives only the data it needs

An Ansible **Execution Environment (EE)** is a container image acting as the Ansible control node. The image typically includes `ansible-core`, `ansible-runner`, Python, collections, and required libraries. Packaging this way lets laptops, CI runners, and orchestration platforms use the exact same toolchain to manage multiple hosts consistently.

However, there is a critical distinction: **the image is the toolkit; inventory, configuration, and credentials are per-run inputs**. For example, the same image can deploy an application to staging or production, yet it should never pre-bundle both inventories, Vault passwords, SSH private keys, or a production kubeconfig.

A staging deployment job only needs staging hosts, approved staging configuration, and staging credentials. If you mount all of `/home/automation/.ssh`, an entire secrets directory, or a production workspace into the container, a buggy role/plugin or untrusted code could read far more data than intended.

In the **Execution Environments** chapter of module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, we organize runtime inputs to preserve the benefits of a reproducible image while enforcing **the right data, at the right time, with the smallest necessary scope**.

After this lesson, you will be able to:

1. Distinguish data packaged when building an EE from data supplied at runtime.
2. Place inventories, `group_vars`, `host_vars`, and `ansible.cfg` so Ansible resolves them at the right container paths.
3. Supply Vault passwords, SSH agents/keys, kubeconfigs, or cloud tokens without baking secrets into the image.
4. Use `ansible-navigator` with `--eei`, `--eev`, and `--senv` to control mounts and environment variables.
5. Verify permissions, effective configuration, and host scope before running changes.
6. Identify leak vectors across logs, artifacts, volume mounts, runners, and environment variables.

> **Key point:** A "read-only mount" protects host files from writes inside the container, yet **does not stop code inside the container from reading or exfiltrating their contents**. Security still requires trusted images, reviewed code, least-privilege credentials, and isolated runners.

## 2. What belongs in the EE vs. supplied at runtime?

| Component | Proper home | Reason |
|---|---|---|
| `ansible-core` and `ansible-runner` | EE image | Reproducible runtime versions |
| Collections, Python/system dependencies | EE image | Locks compatibility across playbooks, modules, and controller |
| Playbooks, roles, templates from an approved repo | Checked out project mounted into EE | Binds deployment to a commit while sharing the image |
| `inventories/staging/hosts.yml` and non-sensitive vars | Project or scoped inventory volume | Controls target hosts, groups, and per-environment config |
| Secret-free `ansible.cfg` | Project or dedicated read-only config volume | Easy to verify active configuration |
| Vault-encrypted files | Repository/project if policy permits | Reviewable alongside config without exposing plaintext secrets |
| Vault password or decryption token | Secret store injected per job; runtime volume/agent | Never store the decryption key alongside encrypted ciphertext |
| SSH private keys, SSH certificates, agent sockets | Runtime credential or job-scoped SSH agent | Restricts lifetime, principal, and host scope |
| Kubeconfig, cloud API tokens, client certs | Per-environment runtime credential | Avoids distributing production privileges to everyone holding the image |
| Job events, logs, and artifacts | Separate result store with retention and access control | Supports auditing while protecting potentially sensitive output |

**Controller-side plugins** such as lookups, inventory plugins, filters, connection plugins, and many `localhost` modules use dependencies inside the EE. Modules transferred to managed nodes may require Python or libraries on the **target host**. Therefore, an image containing a cloud SDK for controller API calls does not put that SDK on managed hosts.

### Why not bake secrets into the image?

Patterns like this create severe exposure:

```dockerfile
# DO NOT DO THIS: insecure anti-pattern
COPY secrets/vault-password /opt/secrets/vault-password
ENV CLOUD_TOKEN=some-long-lived-token
```

Image builds can record data in **layers, build cache, history, or registries**. Deleting a file in a later Dockerfile layer does not purge it from earlier layers. Pushing the image to a registry or sharing it across teams expands who can extract those secrets.

Build images exclusively from **secret-free** dependencies and configurations, control base images and collection versions, and record approved image digests. Inject sensitive values strictly at runtime via a trusted credential issuer.

## 3. Three questions before passing data into an EE

For every file or variable you plan to pass into the container, ask:

1. **Who needs to read it?** One staging check task, the whole playbook, or a single plugin? Can jobs be split so only authorized jobs receive credentials?
2. **Where is it read from, and for how long?** Is it in the repo, a read-only volume, a secret store, or an agent socket? Does it linger on the runner, in logs, or in artifacts afterward?
3. **What is the blast radius if exposed?** Even hostnames in an inventory reveal topology; a Vault password unlocks associated secrets; SSH keys, cloud tokens, or kubeconfigs can grant write access to systems.

A minimal matrix:

| Job type | Inventory | `ansible.cfg` | Secrets | Target scope |
|---|---|---|---|---|
| Lint / syntax check without runtime secrets | Sample project or staging if parser needs it | Validation config | No production credentials | No host connections |
| Verify staging variables | Staging only | Approved config | Staging Vault password only if checked vars require decryption | Can run locally, no SSH |
| Inspect staging hosts | Staging only | Staging SSH/timeout policy | Staging SSH credentials | Staging host group |
| Deploy staging | Staging only | Staging deploy config | Least-privilege staging credentials | Selected hosts, batched |
| Deploy production | Production only | Approved production config | Short-lived production credentials / separate vault-id | Protected job, approved host group |

`--limit` narrows which hosts Ansible targets for **that run**, yet it does not prevent code inside the EE from reading the full mounted inventory file or misusing broad credentials to reach other hosts. Restrict both mounted data and effective credential permissions.

## 4. Sample project layout for staging

Suppose a team maintains this project:

```text
ansible-platform/
├── ansible.cfg
├── ansible-navigator.yml
├── playbooks/
│   ├── verify-runtime.yml
│   └── site.yml
└── inventories/
    └── staging/
        ├── hosts.yml
        └── group_vars/
            └── webservers/
                ├── 10-app.yml
                └── 90-vault.yml       # Already encrypted with Ansible Vault

# Outside the repository, provisioned by CI secret manager:
/srv/ci/job-102/private/
└── staging-vault-password
```

The repository holds only playbooks, staging inventory, non-sensitive Ansible config, and **Vault ciphertext**. The decryption password lives in a job-private path with restricted permissions—never committed to Git or saved in artifacts. `/srv/ci/job-102/private` is an **illustrative Linux runner path**; replace it with the actual path provided by your CI system.

### 4.1. Inventory and group_vars

`inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    webservers:
      hosts:
        stage-web-01:
          ansible_host: 192.0.2.11
        stage-web-02:
          ansible_host: 192.0.2.12
```

These IPs belong to the `192.0.2.0/24` documentation range, not production servers.

`inventories/staging/group_vars/webservers/10-app.yml`:

```yaml
---
app_name: catalog
app_listen_port: 8080
deployment_environment: staging
```

`inventories/staging/group_vars/webservers/90-vault.yml` is a **fully encrypted** file that can hold variables such as `vault_app_api_token` or role-specific credentials. Prepare it outside CI:

```bash
# Performed outside CI on an authorized secret-management workstation.
ansible-vault create inventories/staging/group_vars/webservers/90-vault.yml
```

Never record plaintext Vault passwords or tokens in examples. In real workflows, use distinct `vault-id`s per environment when managing multiple keys rather than sharing one decryption key across staging and production.

**Warning:** Ansible Vault encrypts secrets at rest. Once decrypted inside the EE, authorized tasks and plugins can read plaintext values. `no_log: true` suppresses output logging for sensitive tasks, but does not isolate decrypted secrets from executing code.

### 4.2. Secret-free Ansible configuration

`ansible.cfg` at project root:

```ini
[defaults]
host_key_checking = True
interpreter_python = auto_silent
timeout = 20

[ssh_connection]
pipelining = True
```

Do not hardcode `inventory = ...` in `ansible.cfg` if the project serves multiple environments; operators should explicitly select `-i inventories/staging/hosts.yml` or the target production inventory. Never embed passwords, private keys, or tokens in `ansible.cfg`.

Ansible searches configuration in precedence order: `ANSIBLE_CONFIG` env var, `ansible.cfg` in the current working directory, `~/.ansible.cfg`, then `/etc/ansible/ansible.cfg`, using the first match. Therefore, inside an EE, verify **paths and working directory inside the container**, not only files on the host.

Note also: `ansible-navigator.yml` configures **the EE runner tool**, whereas `ansible.cfg` configures **Ansible itself**. They have separate schemas and purposes.

## 5. Controlling the EE with `ansible-navigator`

Ansible Navigator manages running playbooks in an EE via Podman or Docker. Project/playbook directories are generally mounted automatically per Navigator rules. Paths **outside the project**, especially secret files, must be passed explicitly.

Example `ansible-navigator.yml` at project root:

```yaml
---
ansible-navigator:
  mode: stdout
  execution-environment:
    enabled: true
    container-engine: podman
    image: registry.example.invalid/team/ansible-ee:approved-tag
    pull:
      policy: missing
  logging:
    level: warning
```

This configuration is **illustrative**; replace the registry and tag with a reviewed image. For higher reproducibility, pipelines should reference an approved **image digest** like `registry.example.invalid/team/ansible-ee@sha256:<digest>`. Never run `latest` or unverified third-party images alongside production credentials.

Common control flags:

| Option | Meaning | Usage guidance |
|---|---|---|
| `--ee` | Enable/disable running inside EE | Usually enabled by default in Navigator |
| `--eei` | Select EE image | Point to an approved image/tag/digest |
| `--eev` | Bind-mount host path into container | Supply only required files/dirs, with `:ro` whenever possible |
| `--senv` | Set environment variable inside EE | Pass **container paths**, never secret values on the CLI |
| `--penv` | Pass through an existing host environment variable | Allowlist specific variables only; avoid leaking the whole environment |
| `--mode stdout` | Print directly to terminal/CI output | Ideal for non-interactive pipelines |
| `--pull-policy` | Control image pulling behavior | Match your managed image policy |

General `--eev` syntax:

```text
--eev "<host_path>:<container_path>:ro"
```

With Podman under SELinux, some setups require `:Z` or `:z` relabeling flags. Never add `:Z` blindly to shared host folders or secret stores without understanding how relabeling affects other host processes using that path.

## 6. Example: supplying a Vault password via read-only bind mount

`90-vault.yml` comes from the project; the **decryption password** is supplied externally. Suppose CI creates a job-scoped password file at `CI_VAULT_PASS_FILE` with minimal permissions via its secret manager; this example **does not create or print the secret itself**.

From `ansible-platform/` on a Linux runner:

```bash
# Provided by CI without hardcoding secrets:
# EE_IMAGE = approved image
# CI_VAULT_PASS_FILE = absolute path to job-private password file

test -r "$CI_VAULT_PASS_FILE"

ansible-navigator run playbooks/verify-runtime.yml \
  -i inventories/staging/hosts.yml \
  --mode stdout \
  --eei "$EE_IMAGE" \
  --eev "$CI_VAULT_PASS_FILE:/run/ci-secrets/vault-password:ro" \
  --senv ANSIBLE_VAULT_PASSWORD_FILE=/run/ci-secrets/vault-password
```

Notice the two paths are different:

```text
Host / runner:
  /srv/ci/job-102/private/staging-vault-password
              |
              |  read-only bind mount
              v
Inside the EE:
  /run/ci-secrets/vault-password
              |
              |  ANSIBLE_VAULT_PASSWORD_FILE
              v
  Ansible decrypts Vault files in staging inventory
```

Never set `ANSIBLE_VAULT_PASSWORD_FILE` to the host path if that path does not exist inside the container. Here `--senv` passes only the **path** where Ansible finds the password file, not the password value itself on the command line.

**Pre-flight checks:** `CI_VAULT_PASS_FILE` must point to a real file readable by the runner and accessible inside the container after mounting; UID/GID mapping, user namespaces, SELinux, or AppArmor can block access even when the file exists. If using multiple `vault-id`s across environments, supply the matching password file/secret for each `vault-id` rather than sharing one master key everywhere.

### When only syntax checking is needed without secrets

For lint/syntax-check jobs that do not need real Vault values, separate checks so no credentials are supplied. However, **certain inventory/var parsing operations may require Vault decryption**. If a command demands a password, never pass production passwords into jobs running untrusted pull requests; validate non-sensitive subsets or use a dedicated dummy test inventory instead.

## 7. Playbook verifying "runtime wiring" without SSHing to hosts

`playbooks/verify-runtime.yml`:

```yaml
---
- name: Verify inventory and variables inside the execution environment
  hosts: webservers
  connection: local
  gather_facts: false
  tasks:
    - name: Confirm variables and Vault loaded without printing token
      ansible.builtin.assert:
        that:
          - app_name == 'catalog'
          - deployment_environment == 'staging'
          - app_listen_port | int >= 1
          - app_listen_port | int <= 65535
          - vault_app_api_token | default('') | length > 0
        quiet: true
        fail_msg: "Missing variables or unable to use staging Vault value"
      no_log: true

    - name: Display non-sensitive metadata only
      ansible.builtin.debug:
        msg: >-
          inventory_hostname={{ inventory_hostname }}
          env={{ deployment_environment }}
          app={{ app_name }}
          port={{ app_listen_port }}
```

With `connection: local`, these tasks run on the controller (inside the EE), iterating over each host in `webservers`. This verifies **inventory loading and variable decryption**, not SSH reachability or target service state. The snippet assumes inventory does not override `ansible_connection` with a higher-precedence method.

Never print `vault_app_api_token` in output; only assert that it decrypts and is non-empty, applying `no_log: true` to the sensitive assertion. If practicing without a real Vault secret, create a **non-sensitive test variable** in a lab inventory to learn the mounting mechanics safely.

### Pre-run and post-run checks

```bash
# Confirm image and tooling are ready.
ansible-navigator --version
ansible-navigator images --eei "$EE_IMAGE" --mode stdout

# Syntax: check against the ansible-core and collections inside the EE.
ansible-navigator run playbooks/verify-runtime.yml \
  -i inventories/staging/hosts.yml \
  --eei "$EE_IMAGE" \
  --mode stdout --syntax-check

# Execute local check using the read-only mounted Vault password file.
ansible-navigator run playbooks/verify-runtime.yml \
  -i inventories/staging/hosts.yml \
  --eei "$EE_IMAGE" --mode stdout \
  --eev "$CI_VAULT_PASS_FILE:/run/ci-secrets/vault-password:ro" \
  --senv ANSIBLE_VAULT_PASSWORD_FILE=/run/ci-secrets/vault-password
```

`--syntax-check` validates playbook parsing; it does not prove Vault decrypts, SSH works, or modules have target permissions. For Vault-dependent playbooks, syntax-check may prompt or fail without a password if Ansible evaluates vars needing decryption.

## 8. Passing external `ansible.cfg` and inventories into the container

Some organizations keep inventories and `ansible.cfg` in separate managed workspaces outside the playbook repo. You must explicitly mount those host paths to **container paths inside the EE** and point Ansible to the internal paths.

Illustrative example:

```bash
# Variables supplied by CI without secret values:
# CI_CONFIG_DIR=/srv/ci/job-102/config
# CI_INVENTORY_DIR=/srv/ci/job-102/inventory

ansible-navigator run playbooks/site.yml \
  --eei "$EE_IMAGE" --mode stdout \
  --eev "$CI_CONFIG_DIR:/run/ci-config:ro" \
  --eev "$CI_INVENTORY_DIR:/run/ci-inventory:ro" \
  --senv ANSIBLE_CONFIG=/run/ci-config/ansible.cfg \
  -i /run/ci-inventory/staging/hosts.yml \
  --list-hosts
```

This fits workflows where inventory is an independently published and reviewed artifact. If playbooks rely on `group_vars`/`host_vars`, mount **the full directory hierarchy**, not just a lone `hosts.yml` file missing its group variables.

Because Navigator mounts the project automatically, avoid binding another mount directly on top of the project container path without verifying the layout—an overlapping mount can mask existing files. Confirm paths with read-only checks and standardize CI conventions.

### Why path changes alter outcomes

Ansible resolves paths relative to **the running process's filesystem**. For example:

```yaml
vars:
  config_template: /home/ci/job-102/templates/web.conf.j2
```

That host path will fail `template`/`lookup('file')` inside an EE if absent from the container. Prefer:

```yaml
vars:
  config_template: "{{ playbook_dir }}/../templates/web.conf.j2"
```

or an approved absolute container mount path. Likewise, `ANSIBLE_CONFIG`, `ansible_ssh_private_key_file`, and `KUBECONFIG` must resolve inside the **container's view of the filesystem**.

### Verifying active configuration directly

Do not assume a file works just because it exists on the host. Inspect from inside the EE:

```bash
ansible-navigator config --eei "$EE_IMAGE" --mode stdout
ansible-navigator exec --eei "$EE_IMAGE" -- \
  ansible-config dump --only-changed
```

Config dump commands can display environment/INI overrides, so run them only in authorized jobs and keep sensitive output out of public artifacts. If your job passes `--eev` or `--senv`, pass those **identical runtime flags** when running diagnostic commands; otherwise you inspect a clean container lacking those mounts.

## 9. Supplying least-scope SSH credentials

Managing Linux hosts from an EE usually requires SSH. Two common mechanisms exist:

### 9.1. Job-scoped SSH agent

`ansible-navigator` supports forwarding an `ssh-agent` socket so the SSH client inside the EE requests signatures without placing a **private key file on the EE filesystem**. However, untrusted plugins or tasks **can request agent signatures while the socket remains accessible**.

Recommended workflow:

1. Issue a host-scoped, short-lived key or certificate for the job, or start an isolated agent loaded with only that key.
2. Expose the agent socket strictly to the EE running that playbook.
3. Restrict SSH accounts, `sudo/become`, firewalls/networks, and inventory to that environment.
4. Tear down the agent or revoke the session/certificate when the job finishes.

**Never automatically forward a personal developer SSH agent holding many keys into CI jobs.** Some Navigator versions also support mounting `~/.ssh` into the container; check your actual settings and runner user. For least privilege, run under a dedicated job/runner identity rather than a multi-key personal account.

### 9.2. Read-only mounted key file

When a secret manager issues a short-lived private key file, mount **only that single file**, never an entire directory of keys:

```bash
# CI_SSH_KEY_FILE is a job-private key path.
ansible-navigator run playbooks/site.yml \
  -i inventories/staging/hosts.yml \
  --eei "$EE_IMAGE" --mode stdout \
  --eev "$CI_SSH_KEY_FILE:/run/ci-ssh/id_ed25519:ro" \
  --senv ANSIBLE_PRIVATE_KEY_FILE=/run/ci-ssh/id_ed25519 \
  --list-hosts
```

`--list-hosts` **checks host targeting only**, without attempting SSH login. Before running state-changing playbooks, test with a **read-only check** such as `ansible.builtin.wait_for_connection` on scoped staging hosts.

Regarding SSH permissions, OpenSSH refuses private keys readable by other users. If a read-only mount has mismatched owner/mode or user-namespace mapping, SSH rejects the key. Fix runner file permissions and container user mapping properly; never resort to `chmod 777` or changing ownership on shared secret directories.

### 9.3. Host key verification

Valid credentials without host key checking still expose jobs to misrouted connections or spoofing. On runners, supply an independently verified `known_hosts` file or managed SSH host CA certificates. If passing `known_hosts` into an EE, mount it **read-only** as a dedicated file. Never make `StrictHostKeyChecking=no` or `ANSIBLE_HOST_KEY_CHECKING=False` a production default.

## 10. Kubeconfigs, cloud credentials, and CA certificates

Not every playbook connects via SSH. Cloud, network API, or Kubernetes collections often run on `localhost` inside the EE and authenticate directly to APIs.

| Requirement | How to supply to container | Notes |
|---|---|---|
| Kubernetes API | Cluster/job-scoped kubeconfig or workload identity | Mount read-only; `KUBECONFIG` must point inside EE; verify context and RBAC |
| AWS | Short-lived STS credentials / OIDC federation | Narrow IAM permissions, short TTL; never bake access keys into image |
| mTLS APIs | Per-job client cert/key and CA bundle | Mount only needed files; check hostname/certificate chain |
| Ansible Vault | Password file or authorized decryption helper | Use right vault-id and supply only to jobs needing decryption |
| Dynamic inventory plugins | Scoped API token / cloud identity per plugin | Can enumerate many hosts; constrain account/region scope |

Kubernetes example:

```bash
ansible-navigator run playbooks/k8s-read-only.yml \
  -i 'localhost,' \
  --eei "$EE_IMAGE" --mode stdout \
  --eev "$CI_KUBECONFIG_FILE:/run/ci-kube/config:ro" \
  --senv KUBECONFIG=/run/ci-kube/config
```

`k8s-read-only.yml` here is an **illustrative playbook** using `kubernetes.core.k8s_info` for read-only inspection without mutating cluster state. It requires `kubernetes.core` and a compatible Python Kubernetes client inside the EE image. Supplying a valid kubeconfig does not grant privileges: the API server still enforces authentication, certificates, namespaces, and RBAC.

**Complex kubeconfig caveat:** if a kubeconfig references external client certificates, keys, or auth exec plugins by host paths, mounting only the kubeconfig file is insufficient. Mount or package the referenced paths/auth plugins inside the EE, or use a self-contained job kubeconfig/workload identity per security policy.

Never mount `$HOME/.aws`, `$HOME/.kube`, or all of `/etc/ssl` into every job when a playbook needs one credential. Isolate per-environment secret volumes and controlled CA bundles.

## 11. Comparing bind mounts, environment variables, and secret injection

| Method | Pros | Risks / limitations | Best suited for |
|---|---|---|---|
| **Read-only file bind mount** | Explicit path, avoids passing secrets via CLI args | Container code can still read file; sensitive to permissions/SELinux | Vault password files, kubeconfigs, certs/keys |
| **SSH agent socket** | Private key never touches EE filesystem as a file | Code accessing the socket can request signatures while open | SSH to managed hosts |
| **Environment variables** | Native fit for SDKs and CI | Can leak in logs, process inspection, or job code | Short-lived tokens, endpoint/region params |
| **Controller credential injection** | Centralized access control, auditing, scoped per Job Template | Requires configuring credential types, roles, and Job Templates | AWX / Red Hat Ansible Automation Platform |
| **Image layer** | Looks simple during build | Persists in image layers, cache, and registries | **Never use for secrets** |

With Ansible Runner/AWX/AAP, the platform creates a **private data directory** to stage project files, inventory, environment, and credentials per job. Paths like `env/envvars`, `env/passwords`, or `artifacts` are Ansible Runner runtime structures, **not places to commit secrets into Git**. On an automation controller, prefer native credential types and Job Templates instead of building custom ad-hoc secret mounts that bypass auditing.

Ansible Runner also provides `container_volume_mounts` and container isolation settings. Parameter names differ from Navigator CLI flags; never assume Navigator `--eev` syntax transfers directly to Runner.

## 12. Constraining containers appropriately

An EE runs **authorized Ansible code**—it is not automatically a sandbox protecting against malicious code. Roles, modules, lookup plugins, filters, and inventory plugins can execute code or read controller data depending on privileges.

To reduce exposure:

- Run approved, version/digest-pinned images and review collections/roles before execution.
- Run containers with least OS privilege; prefer rootless container runtimes where supported.
- Mount only required files/directories using `:ro` whenever write access is unneeded. Never mount the Docker/Podman socket or sensitive host directories for routine jobs.
- Avoid `--privileged`, broad host filesystem mounts, or unrestricted host networking.
- Restrict network egress so EE code cannot freely exfiltrate data to arbitrary endpoints.
- Isolate staging and production into separate jobs, credentials, vault-ids, and networks; gate production behind code review and approvals.
- Use short credential TTLs, clean up temporary secret files/sockets after jobs, and enforce approved log retention.

Specifically, **a read-only bind mount does not prevent reading and sending contents over the network**. Mounting production inventory, production Vault password, and production SSH key together inside an untrusted EE gives an attacker everything needed to pivot. Strict job and data isolation is the primary control.

### SELinux labeling and filesystem permissions

With Podman on SELinux-enforcing hosts, bind mounts can fail due to incompatible host file labels. Some guides use `:z` (shared) or `:Z` (private) to relabel mounts alongside `ro`. Beware that relabeling **modifies the real security context on the host**, potentially breaking other host services reading that same path. For centrally managed secret stores, prefer platform-native injection and coordinate with administrators before altering labels.

When hitting `Permission denied`, check the container user, UID/GID mapping, file permissions, security context, and parent directories. Never disable SELinux/AppArmor or run `chmod 777` as a shortcut.

## 13. Pre-flight and post-run checks before production changes

Build a gated, "need-to-know" workflow:

```mermaid
flowchart TD
    A["CI receives approved commit"] --> B["Verify EE image digest"]
    B --> C["Select environment-scoped inventory + config"]
    C --> D["Run lint / syntax without secrets if possible"]
    D --> E{"Right cluster/host group and permissions?"}
    E -- No --> STOP["Stop job"]
    E -- Yes --> F["Secret broker issues scoped, short-TTL credential"]
    F --> G["Mount minimal files or forward agent/socket"]
    G --> H["Run read-only preflight inside EE"]
    H --> I{"Readback and connectivity pass?"}
    I -- No --> STOP
    I -- Yes --> J["--check/--diff if supported by modules"]
    J --> K["Execute approved batch"]
    K --> L["Health check, audit, purge ephemeral secrets"]
```

### Distinguishing what each check actually proves

| Check | What it verifies | What it does NOT verify |
|---|---|---|
| `ansible-navigator images` | Image is available locally and metadata is readable | Image trustworthiness or dependency correctness |
| `--syntax-check` | Playbook parses under active runtime | Target hosts, credentials, or target state |
| `--list-hosts` | Which hosts match inventory and `--limit` | That credentials cannot reach unlisted hosts |
| In-EE var check | Paths and Vault are readable within granted scope | Whether secret values hold appropriate target permissions |
| `ansible-config dump --only-changed` | Active Ansible config overrides and sources | Absence of other runtime overrides elsewhere |
| Read-only playbook | Connectivity and select API/SSH read permissions | Safety of state-changing actions |
| `--check --diff` | Preview changes for supporting modules | Guarantee of zero side effects or exact real rollout parity |

Never upload full `ansible-inventory --host` or `--list` output to public CI logs: when a Vault password is present, those commands can output decrypted variables. Use `--graph` for group trees; if inspecting hostvars, extract only non-sensitive fields and secure logs.

### What CI reports should record

Instead of raw credentials, record:

- Commit SHA and EE image digest used.
- Environment name, inventory source, and approved `--limit`.
- Aggregated syntax/readiness/check-mode results.
- Succeeded/failed host counts, timestamp, and job ID.
- Verified Ansible/collection versions.
- Approval record and location of access-controlled logs.

Never log tokens, SSH private keys, Vault passwords, or full sensitive inventories in reports.

## 14. Common errors when supplying data into an EE

| Symptom | Common cause | Remediation |
|---|---|---|
| `Unable to parse inventory` or missing `group_vars` | Wrong inventory path in EE, or `group_vars` omitted from mount | Verify paths inside container, mount full inventory tree, check `--graph` |
| Works on host, EE reports `file not found` | Task uses absolute host path missing inside EE | Use `playbook_dir` or mount the directory and use container paths |
| `ansible.cfg` ignored | File not in EE working directory or `ANSIBLE_CONFIG` points elsewhere | Run `ansible-config dump --only-changed` with identical runtime flags |
| `Attempting to decrypt but no vault secrets found` | Password unmounted, wrong `ANSIBLE_VAULT_PASSWORD_FILE`, or wrong vault-id | Mount job-scoped file, point to container path, match vault-id |
| `Permission denied` reading secret file | UID/GID mapping, file mode, or SELinux label | Inspect permissions, parent dirs, and container policy; never open permissions globally |
| SSH reports `UNPROTECTED PRIVATE KEY FILE` | Key permissions too permissive inside EE | Fix file mode on runner and container mount/user-namespace mapping |
| SSH reports `Permission denied (publickey)` | Agent socket missing in EE, key/cert mismatch, or host rejects CA | Check agent, principals, `known_hosts`, and job account |
| AWS/Kubernetes module lacks credentials | Missing env vars or kubeconfig inside EE | Pass right env/volume, check token expiration and permissions |
| Mounted `:ro` yet task still reads secret | Expected behavior: read-only blocks **writes**, not reads | Scope mounts to authorized jobs/code, enforce RBAC, shorten TTLs |
| CI log accidentally prints secret | `debug`, verbosity, callbacks, event artifacts, or shell commands | Halt job, revoke credential, lock logs, fix task/retention |
| Inspection command and job behave differently | Different image, mounts, workdir, or env flags | Standardize commands/settings and compare effective runtime |
| EE uses personal SSH keys unexpectedly | Navigator may forward agent or mount `~/.ssh` by default | Use dedicated runner with job-scoped agent/key; audit settings and logs |

### When a secret leak is detected

1. Halt the job and isolate the runner; block further credential issuance to that workflow.
2. Revoke tokens/sessions where supported; rotate exposed passwords and keys.
3. Audit access logs, touched hosts/APIs, and modified resources.
4. Purge or quarantine logs/artifacts containing sensitive data per incident policy.
5. Fix mounts, scoping, TTLs, image trust, and code controls before re-running.

Stopping the container or deleting the temporary secret file on the runner **does not undo** infrastructure changes made with that credential, nor does it recall exfiltrated copies.

## 15. Hands-on exercises

### Exercise 1 — Selecting data per job

Given three jobs: `lint-on-pr`, `verify-staging`, and `deploy-production`. Decide which jobs should receive inventory, `ansible.cfg`, encrypted Vault files, Vault password, SSH agent, or kubeconfig. Explain why a PR lint job from untrusted code must never receive production credentials.

### Exercise 2 — Distinguishing host paths and container paths

Suppose CI places a file at `/srv/ci/job-102/private/staging-vault-password` and mounts it to `/run/ci-secrets/vault-password`. Write the proper `--eev` and `--senv` flags. State what happens if `ANSIBLE_VAULT_PASSWORD_FILE` is set to the host path unseen by the container.

### Exercise 3 — Verifying inventory and Vault

Using the sample project (or equivalent lab layout), create a Vault-encrypted file containing a **test** variable `vault_app_api_token`. Run `--syntax-check`, `verify-runtime.yml`, and `ansible-inventory --graph` inside the EE. Verify the playbook asserts the variable without printing the test secret.

### Exercise 4 — Controlling config paths

Move `ansible.cfg` outside the project into a separate lab config directory. Determine the read-only mount and `ANSIBLE_CONFIG` inside the EE so Ansible uses it. Compare `ansible-config dump --only-changed` with and without the mount.

### Exercise 5 — Designing SSH and Kubernetes credential paths

Diagram two paths: `CI → SSH agent → EE → staging hosts` and `CI → staging-only kubeconfig → EE → Kubernetes API`. Identify where private keys, sockets, or tokens are needed, and explain why mounting all of `~/.ssh` or `~/.kube` into every job is overly broad.

### Exercise 6 — Fixing an insecure design

A team builds an EE containing `secrets/`, runs Podman with `--privileged`, mounts `$HOME` read-write, sets `ANSIBLE_HOST_KEY_CHECKING=False`, and publishes stdout to public artifacts. Propose a replacement architecture: dependency-only image, job-scoped read-only mounts, ephemeral credentials, host key verification, and access-controlled logs with retention.

### Self-assessment questions

1. Why should an EE image package collections, yet never package Vault passwords?
2. Does a `:ro` bind mount stop a malicious plugin from copying secrets elsewhere? Why or why not?
3. What is the difference between `ansible-navigator.yml` and `ansible.cfg`?
4. When `ansible.cfg` lives outside the project, which flags are needed for Ansible inside the EE to read it?
5. Does `--limit webservers` restrict the real permissions of a cloud token or SSH key?
6. An SSH agent avoids mounting private key files, yet what risk remains if an untrusted job can reach the socket?
7. Why is a passing `--syntax-check` insufficient to prove a playbook can connect to staging?
8. What failure occurs when a kubeconfig references external client certificates and only the kubeconfig file is mounted?
9. Why must paths and UID/GID permissions be checked **inside the container**, not only on the host?

## 16. Operational takeaways

A trustworthy execution environment separates an **immutable runtime** from **per-job inputs**. The image holds approved Ansible, collections, and dependencies. Repositories/projects supply playbooks, roles, and non-sensitive configuration. Inventories, `ansible.cfg`, and secrets are supplied through scoped container mounts or credential injection only when needed. Verify paths inside the EE, use read-only mounts where appropriate, isolate credentials per environment, and run read-only preflight checks before making changes. In Navigator, keep `--eei` (image), `--eev` (mount), `--senv`/`--penv` (environment), `ANSIBLE_CONFIG`, and `ANSIBLE_VAULT_PASSWORD_FILE` distinct. Afterward, revoke ephemeral credentials where supported, clean temporary files, and control logs/artifacts to keep multi-host configuration automation consistent and auditable.

### Official references

- [Ansible: Getting Started with Execution Environments](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/)
- [Ansible: Running Your Execution Environment](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/run_execution_environment.html)
- [Ansible Navigator: Configuration — `--eei`, `--eev`, `--senv`, `--penv`](https://docs.ansible.com/projects/navigator/settings/)
- [Ansible Navigator: FAQ — `ansible.cfg`, SSH agent, and Vault password](https://docs.ansible.com/projects/navigator/faq/)
- [Ansible Navigator: Subcommands](https://docs.ansible.com/projects/navigator/subcommands/)
- [Ansible: Configuration File Precedence](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible: General Precedence Rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible: Using Variables and Inventory](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible: Vault Guide](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
- [Ansible: Controlling Sensitive Logging](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html)
- [Ansible Runner: Usage and Container Isolation](https://ansible.readthedocs.io/projects/runner/en/latest/)

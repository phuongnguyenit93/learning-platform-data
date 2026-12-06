# Distinguishing Server Baseline Configuration and Application Release Deployment

A server that has OS packages installed, a service account created, and a firewall configured **does not automatically mean** the application on it is running the right version. Conversely, pushing a new application release onto a host **does not replace** ensuring the host has the appropriate runtime, permissions, directories, and security policies. In Ansible, it is essential to clearly understand two workflows: **server baseline configuration** (*server baseline*) and **application release deployment** (*application release deployment*).

This lesson belongs to the **Application Deployment** chapter in the Ansible infrastructure configuration automation track: inventory, host connections, playbooks, modules, Jinja2 variables, roles, collections, Vault, pre-run checks, and consistent multi-host operations. The topic focuses on separating responsibilities and coordinating both workflows when deploying real services.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Classify a change as belonging to the **server baseline**, **application release**, or requiring coordination between both.
- Organize Ansible playbooks/roles and variables according to change lifecycle.
- Distinguish environment-specific configuration, versioned artifacts, and secrets that must be protected.
- Deploy a release with an explicit version and checksum, run health checks, and limit multi-host rollouts.
- Understand the strengths and limitations of idempotency, `--check`, and rollback.

## 2. Two Purposes, Two Cadences of Change

**Server baseline configuration** answers: "What conditions must a server meet to run and manage applications safely?"

Examples: OS packages, base runtime, system accounts, directories and file permissions, networking/firewall, logging system, monitoring agents, and service units.

**Application release deployment** answers: "Which exact version of the application does this host/host group need to run, and how do we bring that version into service?"

Examples: receiving a version and digest from CI, downloading an immutable artifact, verifying checksums, preparing a release directory, activating the version, conditionally restarting/reloading, verifying health, and halting the rollout on failure.

| Criterion | Server Baseline | Application Release |
| --- | --- | --- |
| Goal | Establish conditions to run the application | Bring a specific release into service |
| Scope | Host, OS, runtime, user, service unit, network | Artifact, version, checksum, process, traffic |
| Change cadence | Relatively infrequent, tied to infrastructure lifecycle | Frequent, tied to software releases |
| Primary inputs | OS, host group, baseline policy, runtime version | Release version, digest, environment |
| Success check | Host meets baseline and has correct permissions | Process runs the right version, health check passes |
| Rollback approach | Revert configuration or rebuild host | Switch back to a known-good release, handle traffic |
| Risk | Runtime changes break older applications | Broken release, downtime, incompatible schema |

A team may deploy multiple releases per week while upgrading the baseline only a few times per quarter. Mixing both workflows turns every release into a broad change to the OS, making risk hard to assess and rollback difficult.

## 3. Classifying Common Tasks

| Task | Suitable Workflow | Explanation |
| --- | --- | --- |
| Create `widget` user and `/var/lib/widget` directory | Baseline | Condition that stays stable across many releases |
| Install `ca-certificates`, `tar`, and monitoring agent | Baseline | Depends on the OS and host policy |
| Install shared Java/Node.js/Python runtime on host | Baseline | If the runtime is standardized and upgraded separately |
| Package runtime into a container image with digest | Release | Runtime is part of the released artifact |
| Install `systemd` unit with restart policy | Baseline | Contract for running the application on the host |
| Change `ExecStart` due to binary format change | Coordinated | Requires baseline and release compatibility |
| Download `widget-1.8.3.tar.gz` by SHA-256 | Release | Tied to a specific version |
| Switch `current` symlink and restart application | Release | Activates the new application code |
| Change firewall, proxy, or base load balancer route | Baseline | Infrastructure connectivity policy |
| Change API port or config format in a new version | Coordinated | Must ensure providers and consumers stay in sync |
| Rotate database access token | Secret management, coordinated | Requires updating both issuer and consumer services |
| Database schema migration | Separately planned release | Impacts persistent data, hard to roll back |
| Check `/health` after activation | Release | Verifies the new application is ready |

Practical rule: **classify by lifecycle, ownership, and coupling to a version**, not by the Ansible module name. An `ansible.builtin.template` task can render a system unit (baseline) or a config compatible with a new release (release).

## 4. Reference Playbook and Role Architecture

An Ansible project can cleanly separate the two workflows:

~~~text
ansible-project/
├── ansible.cfg
├── inventories/
│   ├── staging/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   └── production/
│       ├── hosts.yml
│       └── group_vars/
├── playbooks/
│   ├── platform.yml              # Host baseline
│   └── deploy-widget.yml         # Application release
├── roles/
│   ├── host_baseline/            # OS, user, SSH, logging
│   ├── widget_platform/          # Runtime, layout, service unit
│   └── widget_release/           # Artifact, activation, health check
└── requirements.yml              # Required collections/roles
~~~

Deployment flow:

~~~text
   Inventory + group_vars
             |
             v
       Platform playbook
             |
             v
   Host ready to run application
             |
             +-------------------------+
                                       |
  CI build + test                      |
         |                             |
         v                             v
  Artifact + digest  ---------->  Release playbook
                                       |
                                       v
                                Activate per host
                                       |
                                Health check passed?
                                 /           \
                               Yes            No
                               |               |
                               v               v
                          Next host       Stop rollout /
                                         handle rollback
~~~

Build the artifact once in CI, test it, and publish **the exact same digest** for use in staging and production. Avoid rebuilding from source individually on each host, because doing so can produce different binaries under the same version name.

## 5. Example: `widget` Application Running on Linux with `systemd`

Suppose the application is released as an archive:

~~~text
widget-linux-amd64.tar.gz
└── bin/
    └── widget-server    # Binary serving HTTP on port 8080
~~~

The build pipeline pushes the artifact to a repository under a versioned path and publishes its SHA-256. The system requires:

- A `widget` account without an interactive shell.
- Releases under `/opt/widget/releases/<version>`.
- `/opt/widget/current` pointing to the active release.
- A `systemd` unit using `/opt/widget/current/bin/widget-server`.
- Multiple hosts updated in batches, continuing only when health checks pass.

This is an example for Linux with `systemd`; on containers/Kubernetes, activating and verifying versions uses different tools. It assumes SSH connectivity, a Python interpreter for Ansible, and `become` privileges are already set up.

### 5.1. Inventory and Environment Configuration

Example `inventories/staging/hosts.yml`:

~~~yaml
---
all:
  children:
    widget_servers:
      hosts:
        app01.example.invalid:
          ansible_host: 192.0.2.11
        app02.example.invalid:
          ansible_host: 192.0.2.12
~~~

The `192.0.2.0/24` addresses and `.invalid` domain are for illustration only, not real servers. File `inventories/staging/group_vars/widget_servers.yml`:

~~~yaml
---
widget_listen_port: 8080
widget_health_path: /health
widget_artifact_base_url: https://artifacts.example.invalid/widget
~~~

Variables shared across hosts can live in `group_vars`. Secrets such as database passwords or API tokens must use Ansible Vault or a secret manager with appropriate permissions, rather than being placed in artifact URLs or CLI arguments easily captured in logs.

### 5.2. Baseline Configuration Playbook

Example `playbooks/platform.yml`:

~~~yaml
---
- name: Prepare platform to run widget
  hosts: widget_servers
  become: true
  gather_facts: true

  tasks:
    - name: Install required OS tools
      ansible.builtin.package:
        name:
          - ca-certificates
          - tar
        state: present

    - name: Create service account
      ansible.builtin.user:
        name: widget
        system: true
        create_home: false
        shell: /usr/sbin/nologin
        state: present

    - name: Create release directories
      ansible.builtin.file:
        path: "{{ item }}"
        state: directory
        owner: root
        group: root
        mode: "0755"
      loop:
        - /opt/widget
        - /opt/widget/releases

    - name: Create application data directory
      ansible.builtin.file:
        path: /var/lib/widget
        state: directory
        owner: widget
        group: widget
        mode: "0750"

    - name: Install systemd unit stable across releases
      ansible.builtin.copy:
        dest: /etc/systemd/system/widget.service
        owner: root
        group: root
        mode: "0644"
        content: |
          [Unit]
          Description=Widget application
          After=network-online.target

          [Service]
          Type=simple
          User=widget
          Group=widget
          WorkingDirectory=/var/lib/widget
          ExecStart=/opt/widget/current/bin/widget-server --port 8080
          Restart=on-failure
          RestartSec=3

          [Install]
          WantedBy=multi-user.target
      notify: Reload systemd

  handlers:
    - name: Reload systemd
      ansible.builtin.systemd_service:
        daemon_reload: true
~~~

The playbook prepares **runtime prerequisites** without starting the application yet: the `current` path may not exist before the first deploy. In real usage, `--port` should be rendered from validated input variables, and you should manage firewall/reverse proxy rules, file permissions, and exact package dependencies for the distro.

During initial provisioning, run the platform playbook before the release playbook; later OS/runtime upgrades can be tested and applied on their own cadence after verifying compatibility with the running version.

### 5.3. Version Deployment Playbook

Example `playbooks/deploy-widget.yml`:

~~~yaml
---
- name: Deploy widget release per host
  hosts: widget_servers
  become: true
  gather_facts: false
  serial: 1
  any_errors_fatal: true

  vars:
    widget_release_dir: "/opt/widget/releases/{{ widget_version }}"
    widget_archive: "/var/tmp/widget-{{ widget_version }}.tar.gz"
    widget_artifact_url: >-
      {{ widget_artifact_base_url }}/{{ widget_version }}/widget-linux-amd64.tar.gz

  tasks:
    - name: Validate data received from release manifest
      ansible.builtin.assert:
        that:
          - (widget_version | default('')) is match('^[0-9]+[.][0-9]+[.][0-9]+$')
          - (widget_sha256 | default('')) is match('^[0-9a-fA-F]{64}$')
        fail_msg: "Requires widget_version in x.y.z format and a valid SHA-256"

    - name: Download artifact and verify SHA-256
      ansible.builtin.get_url:
        url: "{{ widget_artifact_url }}"
        dest: "{{ widget_archive }}"
        checksum: "sha256:{{ widget_sha256 }}"
        mode: "0644"

    - name: Create versioned release directory
      ansible.builtin.file:
        path: "{{ widget_release_dir }}"
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Extract release
      ansible.builtin.unarchive:
        src: "{{ widget_archive }}"
        dest: "{{ widget_release_dir }}"
        remote_src: true
        creates: "{{ widget_release_dir }}/bin/widget-server"

    - name: Activate new version
      ansible.builtin.file:
        src: "{{ widget_release_dir }}"
        dest: /opt/widget/current
        state: link
        force: true
        follow: false
      notify: Restart widget

    - name: Run restart handler before health check
      ansible.builtin.meta: flush_handlers

    - name: Ensure service is started
      ansible.builtin.systemd_service:
        name: widget
        enabled: true
        state: started

    - name: Wait for listening socket
      ansible.builtin.wait_for:
        host: 127.0.0.1
        port: 8080
        timeout: 60

    - name: Check application health
      ansible.builtin.uri:
        url: "http://127.0.0.1:8080{{ widget_health_path }}"
        status_code: 200
        return_content: false
      register: widget_health
      retries: 10
      delay: 3
      until: (widget_health.status | default(0)) == 200

  handlers:
    - name: Restart widget
      ansible.builtin.systemd_service:
        name: widget
        state: restarted
~~~

Notable steps:

1. `widget_version` and `widget_sha256` are supplied by the release pipeline; the digest must be verified from a trusted artifact source.
2. `get_url` downloads the exact artifact and rejects content with a mismatched checksum.
3. Each version uses a separate directory, preserving older releases for potential rollback.
4. The `current` symlink selects the active version; changing the symlink notifies the restart handler.
5. `meta: flush_handlers` executes the restart **before** `wait_for`/`uri`. If the handler were left until the end of the play, the health check could test the old process.
6. `serial: 1` deploys sequentially; `any_errors_fatal: true` halts the rollout on error, though it does not automatically revert already-updated hosts.

Example run:

~~~bash
ansible-playbook -i inventories/staging/hosts.yml playbooks/deploy-widget.yml \
  -e widget_version=1.8.3 \
  -e widget_sha256=<verified-64-char-sha256>
~~~

The string `<verified-64-char-sha256>` is a placeholder and must be replaced with the 64-character hex checksum of the actual artifact. In PowerShell, use a single-line command or the appropriate line continuation character instead of Bash's `\`.

**Limitations of this sample:** the artifact must contain an executable at `bin/widget-server`; execute permissions and CPU architecture must match. Using `creates` with `unarchive` is only a simple way to skip re-extraction, as the file might exist from an interrupted extraction. Production environments should extract into a separate staging directory, verify everything thoroughly, and mark completion only after validating the entire release. Checking `127.0.0.1` does not prove the application is reachable from a load balancer or end users.

## 6. What Does Idempotency Mean Across Both Workflows?

For the baseline, `ansible.builtin.user` and `ansible.builtin.package` describe the **desired state**. Re-running when the host is already in that state usually causes no changes.

For a release, if `/opt/widget/current` already points to `/opt/widget/releases/1.8.3`, the `file` task does not need to change the symlink; the restart handler is not triggered by that task. Conversely, changing `widget_version` switches the symlink and activates a different version.

However, **idempotency does not equal safe releasing**:

- Overwriting an artifact while keeping the same version name makes contents unpredictable. Publish immutable artifacts and validate them by digest.
- An unconditional `shell: systemctl restart widget` task will restart every time, even when the version did not change.
- A playbook reporting `ok` or `changed` does not prove the API works properly at the business logic level.
- Database migrations, queue consumers, or external side effects can continue altering state even after Ansible finishes.

Ansible controls configuration actions; **release success** criteria still require health checks, logs, metrics, and functional verification.

## 7. Distinguishing Artifacts, Config, and Secrets

| Data Category | Examples | Appropriate Management Place |
| --- | --- | --- |
| Host baseline | OS user, runtime, directories, resource limits | Inventory, group/host vars, baseline roles |
| Release metadata | Version `1.8.3`, artifact URL, checksum/digest | CI/CD, release manifest, release role |
| Environment configuration | DB hostname, port, feature flags | Inventory or controlled configuration system |
| Secrets | DB password, API token, private key | Ansible Vault or secret manager with separated access |

An artifact **built once** can move through multiple environments; parameters for staging/production are supplied separately. Rebuilding different binaries for each environment while sharing the same version makes auditing and rollback difficult.

Never put passwords in artifacts, repositories, logged shell commands, `debug` output, or configuration diffs. Tasks that read/render secrets must evaluate `no_log: true` and deployed file permissions. Vault protects data at rest, but does not automatically hide plaintext printed by a playbook during execution.

## 8. Multi-Host Deployment: Rolling, Canary, and Blue/Green

**Rolling deployment** updates one host or a small group at a time. Typical sequence:

~~~text
Host 1: Drain from LB -> Deploy -> Health check -> Rejoin traffic
Host 2: Drain from LB -> Deploy -> Health check -> Rejoin traffic
Host 3: Drain from LB -> Deploy -> Health check -> Rejoin traffic
~~~

`serial: 1` limits how many hosts execute in a batch, but **does not automatically remove a host from the load balancer**. You must use the LB's module/API to drain/rejoin and ensure sufficient capacity remains to serve users during upgrades.

**Canary** sends a small portion of traffic to the new version and compares error rate/latency before expanding; **blue/green** prepares both old and new clusters and switches traffic once criteria are met. Ansible can prepare machines and orchestrate APIs, while traffic routing mechanics depend on the serving infrastructure.

Rolling/canary is safe only if old/new versions and the database/APIs can coexist compatibly during the transition window. If the application stores sessions locally, you need a way to preserve state when shifting hosts.

## 9. Version Rollback and Its Limits

If release `1.8.2` is still present, you can re-run the playbook with the version and digest of `1.8.2` to update `current`, restart, and verify health:

~~~bash
ansible-playbook -i inventories/staging/hosts.yml playbooks/deploy-widget.yml \
  -e widget_version=1.8.2 \
  -e widget_sha256=<actual-sha256-of-1.8.2>
~~~

You must retain the previous release manifest/digest and have read access to the older artifact. Rolling back a symlink or container digest only reverts **the running code**; it does not automatically undo:

- Database schema/data migrations already executed.
- Transactions sent to external systems, background jobs, or queue messages already processed.
- Secrets, API contracts, configurations, or OS/runtime upgrades incompatible with the old version.
- Traffic/sessions and data already written by the new version.

For databases, design migrations using **expand–migrate–contract**, supporting parallel versions when needed; have a backup/restore or forward-fix plan and verify thoroughly before contracting the schema.

## 10. Checks Before Each Type of Change

### 10.1. Baseline Checks

Before applying a baseline, verify inventory, OS/distro, packages, runtime, user permissions, firewall, connectivity, and running services. Reference commands:

~~~bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/platform.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/platform.yml --check --diff
~~~

`--syntax-check` checks playbook syntax/parsing issues; `--check --diff` simulates changes for modules that support it, without proving every change will succeed. Test on staging or a representative host set first.

### 10.2. Release Checks

Before deploying, verify version/digest, build/test/scan results, runtime and schema compatibility, health endpoints, batch size, and error/rollback plans. Syntax check:

~~~bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/deploy-widget.yml \
  -e widget_version=1.8.3 \
  -e widget_sha256=<verified-64-char-sha256> \
  --syntax-check
~~~

For release playbooks, `--check` has limitations: simulated tasks that create directories or download artifacts may not establish the preconditions needed for subsequent tasks, especially on initial install. Controlled trial deployments in an equivalent environment are necessary. `--diff` risks exposing template contents containing secrets; protect output appropriately.

## 11. When Both Workflows Must Coordinate

Some changes cannot be separated completely. For example, `widget 2.0` requires a new runtime and a new port:

1. Check compatibility between old/new runtimes and whether they can coexist side by side.
2. Prepare a new baseline or host group meeting the new runtime; add the new port/network route first.
3. Verify the current version still runs on the baseline during the transition period.
4. Deploy `widget 2.0` via canary/batches, check endpoints, and observe metrics.
5. Shift traffic, keep a rollback path, and only remove the old port/runtime once safe.

If the new runtime is incompatible with the old version, upgrading OS packages in place before deploying can cause downtime. In that case, provisioning a new host group or packaging the runtime inside a container image may be a better fit.

Similarly, database schema changes must be ordered to remain compatible with both old and new versions. Do not treat "Ansible turned green" as sufficient proof that the transition is safe.

## 12. Diagnosing Failures at the Right Layer

| Symptom | Suspected Layer | How to Handle |
| --- | --- | --- |
| Cannot SSH or `become` | Connectivity, baseline | Inventory, user, key, permissions, network |
| Module not found | Ansible collection/EE | FQCN, collection paths, versions |
| Missing `tar`, user, or directory | Baseline | OS package role, user, file permissions |
| Bad artifact URL or wrong SHA-256 | Release | Artifact repository, manifest, digest |
| Missing `current/bin/widget-server` | Release/artifact contract | Archive layout, extraction, symlink, executable bit |
| `systemd` unit still has old `ExecStart` | Baseline/coordination | Unit template, `daemon_reload`, restart |
| Service active but `/health` fails | Release or dependency | Logs, DB/API, config, startup time |
| One host group works, another fails | Baseline drift | OS/runtime/package versions, host vars |
| Binary rolled back but DB incompatible | Coordination/schema | Migration contract, recovery procedure |
| Deploy reports success but users see errors | Operational observability | End-to-end checks, traffic, metrics, logs |

To fix issues sustainably, record **host, expected version, observed version, exact error, and baseline state**. Fix from the source variables/playbooks/manifests so subsequent runs converge; avoid manually SSHing into individual hosts to patch things, which increases drift.

## 13. Good Practices for Organizing Ansible

- **Separate roles by responsibility:** `host_baseline` manages OS, `widget_platform` manages runtime/unit/layout; `widget_release` manages version/artifact/activation/health. Declare variable contracts using `meta/argument_specs.yml`.
- **Immutable versions and digests:** verify checksums, record deployed artifacts, and never overwrite contents under the same version.
- **Least-privilege permissions:** `become` for privileged changes; run the application under a restricted service account; protect secret files.
- **Track the actual running version:** check version endpoints, logs, metrics, or process status. A correct symlink does not guarantee the process restarted properly.
- **Reduce blast radius:** test in staging, set `serial`/stop thresholds, and coordinate traffic drain/rejoin before rolling out widely.
- **Choose the right orchestrator:** with Kubernetes, deployment controllers, readiness probes, and rollout APIs manage much of the app lifecycle; Ansible can still provision clusters, manage configuration, or call the corresponding APIs.

## 14. Real-World Scenario: Consequences of Mixing Both Workflows

An operations team used a single playbook that upgraded runtime/OS packages, modified the firewall, downloaded `widget 1.9.0`, and restarted all 12 hosts simultaneously. After several hosts updated, compatibility errors with the new runtime appeared. Rolling back to artifact `1.8.3` did not restore the service because the baseline on those machines had already changed.

Improved approach: separate the runtime upgrade into a **baseline** change with its own compatibility checks; test both `1.8.3` and `1.9.0` on the new baseline or provision new hosts if side-by-side operation is impossible. Then deploy artifact `1.9.0` in batches with health checks, keeping the old version's digest and a rollback plan covering DB, config, and traffic.

When the two change cadences are controlled independently, the team knows clearly **whether to roll back the application version, the baseline configuration, or both** during an incident.

## 15. Hands-On Exercises

1. **Classification:** Classify creating a user, installing `nginx`, changing a proxy port, downloading artifact `v2.3.1`, switching a symlink, running a migration, and checking `/health` into baseline/release/coordinated, and explain why.
2. **Role design:** Define the inputs, tasks, outputs, and preconditions for `host_baseline`, `widget_platform`, and `widget_release`. Propose parameters for `widget_version` and `widget_sha256`.
3. **Trial deployment:** Using test hosts/VMs and a secret-free test artifact, run the baseline playbook then the release playbook, and verify the service, symlink, and endpoint.
4. **Idempotency check:** Re-run with the same version, noting `ok`/`changed` tasks and handlers; then change the version and explain the difference.
5. **Failure test:** Provide an invalid SHA-256 or an artifact missing the binary; verify the rollout stops. Propose how to add a staging directory, content validation, and a completion marker to prevent partial extraction.
6. **Compatibility planning:** If a new version changes the runtime, port, and database schema, outline the order of baseline preparation, deployment, traffic shifting, verification, and recovery.

## 16. Self-Check Questions

**Q:** Once OS packages and the systemd unit are installed successfully, has the application been deployed?

**A:** Not necessarily. The host only meets runtime prerequisites; the artifact/version, activation step, and application verification are still required.

**Q:** Why shouldn't a fixed application version be hardcoded inside a baseline role?

**A:** Because releases change much faster than the baseline; separating them enables independent deployment and rollback.

**Q:** Is `serial: 1` enough to achieve zero-downtime?

**A:** No. You also need sufficient capacity, traffic drain/rejoin mechanisms, readiness checks, session handling, and old/new version compatibility.

**Q:** Does rolling back a symlink restore the entire system?

**A:** No. It only swaps the running code; data, database migrations, secrets, traffic, and OS changes may remain in the new state.

**Takeaway:** **Server baseline configuration** establishes conditions for the application to run reliably; **application release deployment** selects, activates, and verifies a specific release. Separating responsibilities, change cadences, health checks, and rollback plans in Ansible enables consistent multi-host operations and reduces release risk.

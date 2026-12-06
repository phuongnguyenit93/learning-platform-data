# Configuring Kernel Parameters, Firewall, and SELinux Within Management Scope

## 1. Why Define Scope Before Configuring the Operating System?

Automating operating systems with Ansible often touches components with wide blast radius: kernel parameters, firewall rulesets, SELinux policies, and file security labels. One small change can affect every process on a host, drop administrative connectivity, or prevent a service from reading files even when Unix permissions look right.

Before writing tasks, therefore, define **which parts of the system a playbook is authorized to manage**. For instance, a platform team may own the `sysctl` files it creates, while the host firewall is orchestrated by a central networking role. Disabling SELinux to work around a permission error can also violate security policies managed by the information security team.

This lesson focuses on Linux servers and three layers:

- **Kernel parameters:** tuning runtime kernel behavior and persistent configuration across reboots.
- **Firewall:** managing ports, services, zones, and access rules using the active firewall daemon.
- **SELinux:** maintaining enforcing mode and appropriate policies, managing booleans and file labels within security context.

After this lesson, learners will be able to:

1. Distinguish runtime configuration from persistent configuration.
2. Manage kernel parameters with `ansible.posix.sysctl`, alongside verifying effective values.
3. Choose an appropriate firewall backend such as firewalld or UFW, restrict rules by source, and avoid locking out SSH sessions.
4. Keep SELinux enforcing and manage booleans and file contexts with proper modules rather than disabling protections.
5. Sequence changes properly, verify post-apply state, roll out in batches, and prepare rollback plans.

**Core rule:** only automate resources with clear ownership and configuration contracts. Kernel, firewall, and SELinux must be verified as three distinct layers, because one layer permitting traffic does not mean another layer allows a process to access a resource.

## 2. Map of Configuration Layers and Source of Truth

```mermaid
flowchart TD
    A["Inventory + host/group variables"]
    B["Ansible playbook: host scope, become, serial"]
    C["Kernel parameters"]
    D["Firewall rules / zone / service"]
    E["SELinux mode / boolean / file context"]
    F["Services and applications"]
    G["Verification: runtime state + persistent state + health"]
    A --> B
    B --> C
    B --> D
    B --> E
    C --> F
    D --> F
    E --> F
    F --> G
```

The three layers interact but do not substitute for one another:

| Layer | Question to answer | Common configuration |
| --- | --- | --- |
| Kernel | What value is the kernel using now, and will it persist after reboot? | `sysctl` runtime, files in `/etc/sysctl.d/` |
| Firewall | What traffic is allowed in/out, on which interface and zone? | firewalld permanent/runtime, UFW rules |
| SELinux | Which process is allowed to access resources with which label/type? | enforcing/permissive, policy booleans, file contexts |

A **source of truth** must be agreed upon. A parameter like `net.ipv4.ip_forward` should not be written by Ansible into `/etc/sysctl.d/90-platform.conf` while cloud-init or another agent writes it elsewhere without clear precedence rules. Similarly, manually added firewall rules and Ansible-managed rules can collide. If another team owns a layer, integrate via their API or contract instead of overwriting configuration directly.

## 3. Identifying OS, Privileges, and Tools Before Making Changes

### 3.1. Checking Facts and Target Platforms

Modules and package names vary by distribution. Verify the operating system before calling modules:

```yaml
---
- name: Check platform before configuring operating system
  hosts: linux
  gather_facts: true
  become: true
  tasks:
    - name: Accept only Debian or RedHat families in this example
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in ['Debian', 'RedHat']
        fail_msg: "Host does not belong to a platform supported by this playbook."

    - name: Record distribution and version
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          {{ ansible_facts['distribution'] }}
          {{ ansible_facts['distribution_version'] }}
```

This is only a broad OS-family check; it does not prove a specific version supports the desired module/collection or package. Before running for real, verify `ansible-core` version, `ansible.posix` or `community.general` collections, package managers, systemd services, and admin utilities present on managed nodes.

### 3.2. Accounts and Privilege Escalation

Changing kernel parameters, firewall rules, or SELinux usually requires administrative privileges. You can use:

```yaml
- name: Configure operating system
  hosts: linux
  become: true
  become_method: sudo
  become_user: root
  tasks:
    # Administrative tasks
```

`become: true` only requests privilege escalation from Ansible. The connecting account must be permitted to use sudo on the target host, and credentials (if required) must be supplied through a secure mechanism. Never hardcode sudo passwords in inventories or playbooks.

### 3.3. Branching by Distribution with Conditionals

Do not run every module on every Linux host:

```yaml
- name: Manage firewall on RedHat with firewalld
  ansible.posix.firewalld:
    service: https
    permanent: true
    immediate: true
    state: enabled
  when: ansible_facts['os_family'] == 'RedHat'

- name: Manage UFW firewall on Debian/Ubuntu
  community.general.ufw:
    rule: allow
    port: "443"
    proto: tcp
  when: ansible_facts['os_family'] == 'Debian'
```

These two blocks represent **two ecosystem options**, not two firewalls to enable simultaneously. A Debian host might use `nftables` or another firewall instead of UFW; a RedHat host might follow a firewall policy other than firewalld. Inventory and facts only assist in selecting branches; operators must confirm the actual backend in use.

## 4. Kernel Parameters: Runtime and Persistence with `sysctl`

### 4.1. Two States to Distinguish

`sysctl` reads and modifies active kernel parameters. Example:

```bash
# Read current value
sysctl net.ipv4.ip_forward

# Runtime change (example only; do not apply arbitrarily)
sysctl -w net.ipv4.ip_forward=1
```

Changes made with `sysctl -w` take effect immediately but normally **do not persist across reboots**. To persist them, manage a file under `/etc/sysctl.d/` or a distribution-appropriate config location and reload sysctl. A clean approach uses `ansible.posix.sysctl` with `sysctl_file`:

```yaml
- name: Ensure IPv4 forwarding per internal router policy
  ansible.posix.sysctl:
    name: net.ipv4.ip_forward
    value: "1"
    state: present
    sysctl_file: /etc/sysctl.d/90-platform-network.conf
    sysctl_set: true
    reload: true
```

The module manages the entry in the specified file and can update the active kernel value. In this example:

- `state: present` ensures the parameter exists in the configuration file.
- `sysctl_file` specifies the persistent file owned by the platform team.
- `sysctl_set: true` updates the runtime value.
- `reload: true` reloads sysctl settings after changes per module behavior.

`net.ipv4.ip_forward=1` changes IPv4 packet forwarding behavior; only enable it when the machine genuinely acts as a router, gateway, or specialized network node. Enabling it on standard application servers can open unexpected traffic paths.

### 4.2. Managing Multiple Parameters and Validating Inputs

Manage multiple parameters in separate tasks so it is obvious which task produced a change:

```yaml
- name: Apply approved socket backlog limit
  ansible.posix.sysctl:
    name: net.core.somaxconn
    value: "4096"
    state: present
    sysctl_file: /etc/sysctl.d/90-platform-performance.conf
    sysctl_set: true
    reload: true
```

`net.core.somaxconn` caps the kernel listen socket backlog; useful values depend on applications, load balancers, and system limits. Do not copy a single benchmark number as a universal standard for every host.

For variables sourced from inventory, validate value ranges before writing:

```yaml
- name: Validate backlog parameter before applying
  ansible.builtin.assert:
    that:
      - kernel_somaxconn is integer
      - kernel_somaxconn >= 128
      - kernel_somaxconn <= 65535
    fail_msg: "kernel_somaxconn is outside the approved range."

- name: Write backlog parameter
  ansible.posix.sysctl:
    name: net.core.somaxconn
    value: "{{ kernel_somaxconn }}"
    state: present
    sysctl_file: /etc/sysctl.d/90-platform-performance.conf
    sysctl_set: true
    reload: true
```

The bounds in `assert` are an illustrative team policy, not mandatory universal kernel limits. For each real parameter, consult kernel/distribution documentation and verify units, ranges, and impact.

### 4.3. Verifying Runtime State and Persistence After Reboot

After Ansible succeeds, check both layers separately:

```yaml
- name: Read effective kernel parameter
  ansible.builtin.command: sysctl -n net.ipv4.ip_forward
  register: ip_forward_runtime
  changed_when: false

- name: Runtime value must match desired state
  ansible.builtin.assert:
    that:
      - ip_forward_runtime.stdout | trim == '1'

- name: Check persistent configuration line
  ansible.builtin.command: grep -E '^[[:space:]]*net\.ipv4\.ip_forward[[:space:]]*=' /etc/sysctl.d/90-platform-network.conf
  register: ip_forward_file
  changed_when: false
  failed_when: ip_forward_file.rc != 0
```

Checking the file confirms the expected setting is in the right place; it does not guarantee another file won't override it at boot. To verify persistence, test a reboot in a lab or maintenance window, then confirm runtime state and the distribution's sysctl load order. Services or startup scripts can still alter parameters afterward.

## 5. Firewall: Choosing the Right Backend and Restricting Rules

### 5.1. Runtime and Permanent Firewall Configuration

Firewalls manage current runtime rules and rules persisted across reloads/reboots. With firewalld:

- **Runtime configuration:** active rules inside the running daemon.
- **Permanent configuration:** rules saved in firewalld config for reload/restart.

Editing only runtime loses rules upon reload. Editing only permanent leaves rules inactive until reload. `ansible.posix.firewalld` manages both via `immediate` and `permanent`.

### 5.2. Example Allowing HTTPS with firewalld

This example assumes a RedHat-like host already using firewalld, the active zone is `public`, and the platform team permits HTTPS from appropriate sources:

```yaml
- name: Ensure firewalld is active
  ansible.builtin.service:
    name: firewalld
    state: started
    enabled: true

- name: Allow HTTPS in public zone
  ansible.posix.firewalld:
    service: https
    zone: public
    state: enabled
    permanent: true
    immediate: true
```

The first task ensures the daemon is running. The second updates both runtime and permanent states for the chosen zone. The zone name must match the zone actually bound to the host's interface/source; `public` in the example is not automatically safe for every server.

If access should be restricted to an admin subnet, use source-restricted rules (such as rich rules suited to your firewalld version) instead of opening to the whole network. Confirm rule syntax and precedence with network policy before deploying.

### 5.3. UFW on Debian/Ubuntu

If an environment uses UFW and `community.general.ufw`, rules can be declared as:

```yaml
- name: Allow SSH from admin subnet
  community.general.ufw:
    rule: allow
    from_ip: 10.20.0.0/16
    to_port: "22"
    proto: tcp

- name: Allow HTTPS
  community.general.ufw:
    rule: allow
    port: "443"
    proto: tcp
```

The example restricts SSH to the management subnet rather than allowing it from everywhere. If enabling UFW on a remote machine, **ensure required SSH rules are added first**, verify your current session's source is permitted, and have console/out-of-band access or recovery available. Misconfiguring a firewall can sever the active Ansible/SSH session itself.

### 5.4. Do Not Manage Two Overlapping Firewalls

Before making changes, determine whether the machine uses firewalld, UFW, nftables, iptables, or another network policy agent. Never let multiple tools modify the same ruleset without an ownership contract. Some distributions use nftables as the underlying backend for firewalld/UFW; that does not mean you should invoke multiple tools simultaneously to alter rules.

### 5.5. Verifying Firewall Rules

With firewalld:

```yaml
- name: Inspect configured zone and services
  ansible.builtin.command: firewall-cmd --zone=public --list-all
  register: firewalld_public
  changed_when: false

- name: Check that HTTPS is present in zone
  ansible.builtin.assert:
    that:
      - "'https' in firewalld_public.stdout"
```

With UFW:

```yaml
- name: View status and numbered rules
  ansible.builtin.command: ufw status numbered
  register: ufw_status
  changed_when: false
```

Inspecting command output is one verification step, but real testing must also come from the **expected network source**. A host firewall may allow a port while an external cloud security group or network ACL still blocks it; conversely, the host firewall might allow traffic while the service is not yet listening.

## 6. SELinux: Keeping Enforcement and Adjusting Policy Properly

### 6.1. SELinux Modes

SELinux is a Mandatory Access Control (MAC) system complementing Unix permissions. On SELinux-enabled systems, three states are common:

| Mode | Meaning |
| --- | --- |
| `enforcing` | Policy is enforced; violations are blocked and may generate audit events |
| `permissive` | Policy is evaluated and violations are logged, but not blocked as in enforcing mode |
| `disabled` | SELinux is inactive; changing state may require boot configuration and reboot |

In production, the standard target is **`enforcing`**. If an application fails due to SELinux, identify the cause via audit logs, check labels and policy, and grant the proper permissions. Never reflexively switch the whole host to `permissive` or `disabled` just to "make it work."

### 6.2. Maintaining Enforcing with `ansible.posix.selinux`

`ansible.posix.selinux` manages SELinux mode and policy:

```yaml
- name: Maintain SELinux enforcing with targeted policy
  ansible.posix.selinux:
    policy: targeted
    state: enforcing
```

This example assumes the distribution uses the `targeted` policy and has SELinux components installed. Switching from `disabled` to enabled may require a reboot and filesystem relabeling; the module may report that a reboot is needed or fail to complete immediately at runtime depending on system state. Do not run enable/relabel operations widely without maintenance windows and prior testing.

`state: enforcing` is no substitute for proper policy design. If a service is blocked, inspect AVC logs:

```bash
getenforce
sestatus
ausearch -m AVC -ts recent
```

`ausearch` requires `auditd`/audit logs to be active and readable. Log entries may contain paths, usernames, and internal details; share only in authorized places.

### 6.3. Booleans: Enabling Policy-Supported Access Properly

SELinux booleans toggle predefined policy behaviors. For example, if a web server needs to initiate outbound network connections to a backend and the policy provides a matching boolean:

```yaml
- name: Allow httpd to initiate network connections per policy
  ansible.posix.seboolean:
    name: httpd_can_network_connect
    state: true
    persistent: true
```

`persistent: true` saves the value across reboots via the persistent SELinux boolean store. Boolean names and implications depend on policy/module versions; verify via distribution tools/docs. Enable only necessary booleans—avoid enabling broad network or write permissions merely because an app reports permission denied.

### 6.4. File Context: Fixing Labels Instead of Overly Permissive `chmod`

A web application may need to read content from `/srv/www`. Even when Unix owner/mode allows access, SELinux can block it if the file type does not match. Instead of disabling SELinux, manage file context mappings and apply labels:

```yaml
- name: Set SELinux file context for custom web content
  ansible.posix.sefcontext:
    target: '/srv/www(/.*)?'
    setype: httpd_sys_content_t
    state: present

- name: Apply declared file context to existing filesystem
  ansible.builtin.command: restorecon -irv /srv/www
  register: restorecon_result
  changed_when: restorecon_result.stdout | length > 0
```

`ansible.posix.sefcontext` manages persistent rules (equivalent to `semanage fcontext` mappings); `restorecon` applies policy labels to existing files. The path and `httpd_sys_content_t` type fit read-only web content served by `httpd`. Writable directories may need a different policy-supported type; do not use a read-only type where write access is needed.

The `restorecon -irv` command captures stdout to report `changed` when paths are relabeled. Confirm tool output behavior on your target distribution; if a wrapper emits extraneous lines, adapt the change condition accordingly. On large trees, inspect labels before restoring or use mechanisms appropriate to your collection version and operational workflow. Crucially, **persistent mapping and current file labels are two separate states**: adding a mapping does not automatically relabel existing files immediately.

### 6.5. Verifying SELinux

```yaml
- name: Read SELinux mode
  ansible.builtin.command: getenforce
  register: selinux_mode
  changed_when: false

- name: Confirm enforcing
  ansible.builtin.assert:
    that:
      - selinux_mode.stdout | trim == 'Enforcing'

- name: Inspect labels on web directory
  ansible.builtin.command: ls -Zd /srv/www
  register: web_context
  changed_when: false
```

`getenforce` verifies the runtime mode. To verify persistent file context rules, use `semanage fcontext -l` or check the module/config source; to verify current labels on disk, use `ls -Z`. Neither replaces the other. If the mapping is correct but labels on disk are stale, run `restorecon` within authorized scope.

## 7. Sample Playbook Coordinating All Three Layers

The following example targets a RedHat-like web tier using firewalld and SELinux. Apply it only after the platform team confirms requirements for IPv4 forwarding, firewall zone, SELinux policy, and data paths. On ordinary web servers that do not route packets, omit the `ip_forward` task.

```yaml
---
- name: Configure OS baseline for RedHat-like web nodes
  hosts: web_redhat
  gather_facts: true
  become: true
  serial: 1

  pre_tasks:
    - name: Confirm supported distribution
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] == 'RedHat'

  tasks:
    - name: Set kernel parameter if node has approved routing role
      ansible.posix.sysctl:
        name: net.ipv4.ip_forward
        value: "1"
        state: present
        sysctl_file: /etc/sysctl.d/90-platform-network.conf
        sysctl_set: true
        reload: true
      when: enable_ipv4_forwarding | default(false) | bool

    - name: Ensure firewalld is running
      ansible.builtin.service:
        name: firewalld
        state: started
        enabled: true

    - name: Allow HTTPS in agreed zone
      ansible.posix.firewalld:
        service: https
        zone: "{{ firewalld_zone | default('public') }}"
        state: enabled
        permanent: true
        immediate: true

    - name: Maintain SELinux enforcing
      ansible.posix.selinux:
        policy: targeted
        state: enforcing

    - name: Check runtime SELinux status
      ansible.builtin.command: getenforce
      register: current_selinux
      changed_when: false

    - name: Ensure SELinux mode meets requirement
      ansible.builtin.assert:
        that:
          - current_selinux.stdout | trim == 'Enforcing'

    - name: Verify firewall HTTPS service is present
      ansible.builtin.command: "firewall-cmd --zone={{ firewalld_zone | default('public') }} --query-service=https"
      register: https_rule
      changed_when: false
      failed_when: https_rule.rc != 0
```

The sample uses `serial: 1` to process one host per batch, limiting concurrent blast radius. However, this playbook is **not yet a universal baseline for every environment**:

- Do not enable forwarding on web nodes unless routing is explicitly approved.
- `public` is not automatically the right zone; the zone must match the actual interface/source.
- The SELinux module may require a reboot if the system is currently disabled; plan ahead.
- Install `ansible.posix` and satisfy control-node dependencies.
- There is no task opening SSH in the example because it assumes SSH rules already exist and are managed elsewhere. Before modifying a production firewall, verify administrative access rules.

## 8. Safe Deployment: Checks, Batching, and Rollback

### 8.1. Recommended Sequence

1. **Confirm ownership:** platform, networking, security, and application teams agree who owns each file, service, and ruleset.
2. **Capture baseline state:** OS facts, SELinux mode, current sysctl values, firewall daemon/zones/rules, and listening services.
3. **Validate inputs:** check kernel parameter ranges, zones/services/ports, booleans, and file context types.
4. **Preview:** check inventory/host list, playbook syntax, and `--check --diff` for modules that support them. Some operations have runtime dependencies or partial check-mode support; interpret simulation results carefully.
5. **Test on one representative host:** verify console/out-of-band (OOB) access, config backups, and rollback plans before modifying firewall, kernel, or SELinux settings.
6. **Roll out in waves:** use `serial` or `--limit` to shrink blast radius, verifying each host before proceeding.
7. **Verify both states:** runtime and persistent. Test connectivity and health checks from real sources, inspect SELinux audit logs, and validate across a reboot in an appropriate lab/maintenance window.

### 8.2. Changes That Can Cut Administrative Access

| Change | Risk | Mitigation |
| --- | --- | --- |
| Enabling default-deny firewall or removing SSH rule | Loss of control session / locked out | Allow exact admin sources first, keep console/OOB access, roll out in batches |
| Changing network sysctls | Alters routing/forwarding, connectivity, or performance | Enable parameters strictly by host role; measure before/after |
| Switching SELinux from disabled to enabled | Requires reboot/relabel; services may hit context errors | Lab test, backup, verify policy and recovery plan |
| Wrong file context or boolean | App blocked or granted excessive privileges | Analyze AVC logs, assign exact type/boolean, test by application |
| Two agents modifying sysctl/firewall | Oscillating state, hard to trace | Single source of truth, eliminate overlapping ownership |

Rollbacks should rely on managed configuration files, time-bounded backups, pre-change runtime values, and backend-specific restore procedures. `backup: true` or a file copy alone cannot revert firewall rules, runtime sysctl settings, or SELinux booleans if those live states were changed elsewhere.

## 9. Layered Diagnostics

| Symptom | Suspected layer | What to check |
| --- | --- | --- |
| Kernel value right before reboot, wrong after reboot | Persistent sysctl | Check files in `/etc/sysctl.d`, load order, cloud-init, and overriding agents |
| `sysctl` file right but runtime wrong | Runtime kernel | `sysctl -n <key>`, permissions, reload, and module output |
| Port unreachable externally | Firewall/network/service | Host firewall, zone/interface, cloud security group, routing, and service listening |
| firewalld rule visible yet traffic blocked | Zone/source or another firewall layer | Interface-zone mapping, rich rules, upstream firewalls, and packet path |
| SSH drops right after enabling UFW | Wrong admin/source rule | Console/OOB, `status numbered`, remote access policy |
| File readable per Unix mode yet app gets SELinux AVC | SELinux context/policy | `ausearch -m AVC`, `ls -Z`, `matchpathcon`, file context mappings |
| SELinux boolean enabled yet error persists | Wrong boolean or separate error | Specific AVC audit entry, policy/module, Unix permissions, and service logs |
| `semanage fcontext` mapping right yet file retains old label | Missing `restorecon` or path mismatch | `semanage fcontext -l` and `restorecon -n -v` before applying |
| Ansible changes values on every run | Another writer or inconsistent regex/ownership | Trace cloud-init, packages, agents, other roles, or startup scripts |

Never use `setenforce 0` or disable the firewall as a default troubleshooting step. If a temporary test is ever needed in a lab, define its scope, duration, approval, and rollback. In production, rely on logs, audits, state queries, and controlled reproduction.

## 10. Self-Check Exercises

**Q1.** A standard web server performs no packet routing. Why should you not enable `net.ipv4.ip_forward=1` simply because many tutorials include it?

**Q2.** An `ansible.posix.sysctl` task writes a setting to `/etc/sysctl.d/90-platform-network.conf`, yet the runtime value remains unchanged. List the states and checks you need to distinguish.

**Q3.** A team plans to enable UFW via Ansible on remote servers. What must be ensured before enabling the firewall to avoid locking out administrative access?

**Q4.** An application has Unix read permissions on `/srv/www/index.html`, but SELinux logs record an AVC denial. Why does changing permissions to `0777` fail to fix the root cause?

**Q5.** `ansible.posix.sefcontext` added a mapping, yet `ls -Z` still shows the old label. What step is needed next, and why does a persistent mapping differ from labels on existing files?

**Q6.** Why should Ansible, cloud-init, and another agent not simultaneously write kernel or firewall settings without an ownership contract?

**Q7.** In a play using `serial: 1`, how does that reduce risk, and what limitation remains if a bad firewall rule disconnects a host?

**Answer hints:** (1) Forwarding alters the host's network role and can open unintended forwarding paths; enable only when architecture requires it. (2) Separate runtime value, persistent file, load order, and competing writers; inspect `sysctl -n`, config files, and reload/logs. (3) Allow SSH from authorized sources first, verify active session/console/OOB, and test on a single host. (4) SELinux MAC is independent of Unix DAC; fix the file context or policy properly. (5) Run `restorecon` within approved scope, because persistent mappings define expected labels without automatically relabeling existing inodes. (6) Competing writers overwrite each other, causing drift and unpredictable state. (7) Only one host is processed per batch so rollout can halt before subsequent batches; however, the disconnected host still requires OOB console or recovery procedures.

## References

- [Ansible — ansible.posix.sysctl module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/sysctl_module.html)
- [Ansible — ansible.posix.firewalld module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/firewalld_module.html)
- [Ansible — community.general.ufw module](https://docs.ansible.com/projects/ansible/latest/collections/community/general/ufw_module.html)
- [Ansible — ansible.posix.selinux module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/selinux_module.html)
- [Ansible — ansible.posix.seboolean module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/seboolean_module.html)
- [Ansible — ansible.posix.sefcontext module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/sefcontext_module.html)
- [Ansible — Validating tasks with check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)

# Rebooting with `reboot` and Waiting for Hosts to Be Ready in Ansible

## 1. Why Does a Reboot Require Waiting and Verification?

In infrastructure operations, some changes only take effect after a machine reboots: kernel updates, system library upgrades, network configuration changes, or security patches. If a playbook issues a reboot command and immediately runs the next task, the SSH/WinRM connection may still be down, services may not have finished starting, or applications may not be ready to serve traffic.

Ansible provides dedicated modules to orchestrate this lifecycle:

- **`ansible.builtin.reboot`:** reboots the managed node, waits for it to go down and come back up, and runs a test command to confirm the machine is ready according to the module's criteria.
- **`ansible.builtin.wait_for_connection`:** waits for Ansible's connection to the managed node to come back online and performs an end-to-end check via the configured transport/plugin.
- **`ansible.windows.win_reboot`:** corresponding module for Windows, requiring the `ansible.windows` collection.

This lesson belongs to the **Operating Systems** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. This skill ties together inventory management, SSH/WinRM connectivity, playbooks, variables, roles/collections, and change validation before impacting multiple machines. The goal is controlled reboots, explicit readiness conditions, and reduced service-disruption risk.

After this lesson, you will be able to:

1. Use `ansible.builtin.reboot` to reboot Linux/Unix hosts and confirm they return.
2. Understand `reboot_timeout`, `connect_timeout`, `pre_reboot_delay`, `post_reboot_delay`, and `test_command`.
3. Distinguish reboot verification from connection checks with `wait_for_connection`.
4. Organize rolling reboots using `serial` and proper host scoping.
5. Use the corresponding Windows module and design post-reboot service checks.
6. Handle timeouts, lost connections, access permissions, and cases where a host is online yet unable to serve the application.

## 2. Reboot Flow and Host Return Verification

A well-orchestrated reboot typically proceeds through these phases:

1. Run the task on the current host and ask the OS to reboot.
2. Wait for the connection to drop or the host to leave its previous boot state.
3. Retry connecting after the host boots back up.
4. Verify a test command runs successfully on the host.
5. Continue subsequent tasks once the reboot module's conditions are satisfied.

```mermaid
flowchart TD
    A["Playbook calls ansible.builtin.reboot"] --> B["Send reboot request to managed node"]
    B --> C["Host shuts down / connection drops"]
    C --> D["Wait for host to boot back up"]
    D --> E{"Ansible connection succeeded?"}
    E -->|"Not yet"| F["Retry within timeout limit"]
    F --> E
    E -->|"Yes"| G["Run test_command"]
    G --> H{"Verification command succeeded?"}
    H -->|"Not yet"| I["Keep retrying within limit"]
    I --> G
    H -->|"Yes"| J["Reboot task complete"]
    J --> K["Run service / application verification tasks"]
```

`ansible.builtin.reboot` includes built-in waiting and reboot verification, so you normally do not need to combine a shell `reboot` command with a fixed `pause`. Waiting a fixed number of seconds does not prove a machine finished booting: fast machines waste time waiting, while slow machines may still not be ready.

**Connection readiness** also differs from **application serving readiness**. The `reboot` module confirms the host booted and the test command succeeded; it does not prove the database recovered, the API is healthy, or the node has been re-added to the load balancer.

## 3. Using `ansible.builtin.reboot` on Linux/Unix

### 3.1. Minimal Example

```yaml
---
- name: Reboot Linux hosts in web group
  hosts: web
  become: true
  gather_facts: false
  tasks:
    - name: Reboot machine and wait for connection to return
      ansible.builtin.reboot:
```

`ansible.builtin.reboot` is part of `ansible-core`. Using the full FQCN is recommended to avoid collisions with similarly named modules from other collections. The task must run only on hosts authorized to reboot and typically requires OS administrative privileges. `become: true` uses the configured privilege escalation for the connecting account; it cannot grant permissions if `sudo`/policy denies them.

On Linux, the module chooses an OS-appropriate reboot command. There is no need to run `ansible.builtin.command: cmd: reboot` and guess when the machine returns. The dedicated module tracks pre- and post-reboot boot identifiers, waits for connectivity, and verifies status.

### 3.2. Tuning Wait Timeouts

```yaml
- name: Reboot Linux host after kernel update
  ansible.builtin.reboot:
    msg: "Machine will reboot to complete kernel update"
    pre_reboot_delay: 0
    post_reboot_delay: 15
    connect_timeout: 10
    reboot_timeout: 900
    test_command: whoami
```

Key parameters:

| Parameter | Meaning |
| --- | --- |
| `msg` | Message sent to logged-in users on the target host before rebooting, if supported by the platform |
| `pre_reboot_delay` | Wait duration before issuing the reboot command |
| `post_reboot_delay` | Wait duration after the reboot command succeeds before starting return verification |
| `connect_timeout` | Maximum time for a single connection attempt before closing and retrying |
| `reboot_timeout` | Time limit for verifying the reboot and running the test command |
| `test_command` | Command executed on the rebooted host; module waits until it exits successfully |
| `boot_time_command` | Command returning an identifier string for the boot instance to compare pre- and post-reboot |
| `reboot_command` | Custom reboot command, when default behavior truly needs overriding |
| `search_paths` | Directories searched to locate the reboot/shutdown binary on the target host |

By default, `reboot_timeout` is 600 seconds. An easily overlooked detail is that this timeout is evaluated **separately for two phases**: confirming the machine rebooted and confirming `test_command` succeeds. Consequently, total elapsed time can reach roughly **twice the configured value**, excluding other overhead. Do not treat `reboot_timeout: 900` as a guarantee that the entire task finishes in under 15 minutes.

`connect_timeout` governs a single connection attempt, while `reboot_timeout` bounds the verification phase. `post_reboot_delay` is an intentional fixed wait after issuing reboot, not a replacement for connection retries.

### 3.3. Special Note on `pre_reboot_delay` on Linux

Per module documentation, on Linux, macOS, and OpenBSD, `pre_reboot_delay` is converted to minutes and rounded down. Values below 60 seconds become 0. For instance, `pre_reboot_delay: 30` on Linux **does not wait 30 seconds**; it can become 0.

On Solaris and FreeBSD, handling may be in seconds. Never copy a delay value across operating systems without checking module documentation and the actual platform. If a longer warning or prep period is required, orchestrate draining, notifications, or preparation in separate tasks before the reboot task.

### 3.4. Choosing an Appropriate `test_command`

By default, the module uses `whoami` as the test command. Once it succeeds after reboot, Ansible considers the machine capable of running commands over the transport. You can specify another command:

```yaml
- name: Reboot and verify systemd is running
  ansible.builtin.reboot:
    reboot_timeout: 900
    test_command: systemctl is-system-running
```

However, `systemctl is-system-running` returns non-`running` states if the host is `degraded` or still initializing units. Use it only if that criterion matches your environment policy. A good `test_command` should:

- Run quickly, make no changes, and exit 0 when conditions are met.
- Avoid depending on late-starting services.
- Never print secrets or mutate system state on each retry.

To validate the application itself, use separate post-reboot health-check tasks rather than overloading `test_command` with an overly broad verification suite.

## 4. Using `wait_for_connection` When Independent Connection Waiting Is Needed

`ansible.builtin.wait_for_connection` waits for Ansible's transport to return and checks end-to-end usability with the matching ping mechanism. It fits scenarios where a previous step temporarily dropped connectivity, such as:

- Provisioning a new VM and waiting for SSH/WinRM to become ready.
- Changing network interfaces or restarting the networking service.
- Wake-on-LAN followed by waiting for the host to boot.
- A cloud management module triggering a reboot outside Ansible's reboot flow.

Example:

```yaml
- name: Wait for machine to become controllable by Ansible again
  ansible.builtin.wait_for_connection:
    delay: 20
    connect_timeout: 10
    sleep: 5
    timeout: 600
```

| Parameter | Meaning |
| --- | --- |
| `delay` | Wait before starting polling |
| `connect_timeout` | Timeout per connection attempt |
| `sleep` | Pause between polling attempts |
| `timeout` | Maximum total wait time for connectivity |

`wait_for_connection` uses Ansible's active connection/transport and matching ping module. Over SSH, it confirms not only that port 22 is open, but that Ansible can authenticate and run commands. On Windows, it supports the Windows transport and ping mechanism.

### Do Not Chain Both Modules Mechanically

`ansible.builtin.reboot` already waits for shutdown, return, and `test_command`. A sequence like:

```yaml
- name: Reboot machine
  ansible.builtin.reboot:

- name: Wait for connection a second time
  ansible.builtin.wait_for_connection:
    timeout: 600
```

is usually redundant when the sole goal is waiting for a reboot. A separate `wait_for_connection` remains useful if **another step** after reboot—or external orchestration—alters connectivity.

### Distinguishing `wait_for_connection` from `wait_for`

| Module | What does it wait for? | Example |
| --- | --- | --- |
| `ansible.builtin.wait_for_connection` | Ansible connects and executes a ping check on the managed node | Host after reboot has working SSH/WinRM |
| `ansible.builtin.wait_for` | A specific condition like open TCP port, file appearing/disappearing, regex match, or drained connections | Port 8080 open after app starts |

An open TCP port does not guarantee Ansible can log in; conversely, Ansible connectivity does not guarantee an application API is healthy. Choose the exact wait condition needed.

## 5. Practice Playbook: Rebooting a Host and Checking Services

The example below targets **systemd Linux** on an authorized test host. Create inventory:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
```

`192.0.2.11` is a documentation IP; replace it with a real authorized IP. Playbook `reboot-web.yml`:

```yaml
---
- name: Reboot web server and verify Nginx is running
  hosts: web
  become: true
  gather_facts: false

  tasks:
    - name: Issue reboot and wait for successful restart
      ansible.builtin.reboot:
        msg: "Ansible is rebooting host after maintenance"
        reboot_timeout: 900
        connect_timeout: 10
        post_reboot_delay: 10
        test_command: whoami
      register: reboot_result

    - name: Confirm module performed a reboot
      ansible.builtin.assert:
        that:
          - reboot_result.rebooted | bool
        fail_msg: "Could not confirm host rebooted"

    - name: Check Nginx service is active
      ansible.builtin.service_facts:

    - name: Confirm Nginx started
      ansible.builtin.assert:
        that:
          - "'nginx.service' in ansible_facts.services"
          - ansible_facts.services['nginx.service'].state == 'running'
        fail_msg: "Host reconnected but Nginx is not running"

    - name: Log reboot wait time
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }} rebooted;
          wait duration {{ reboot_result.elapsed }} seconds
```

Key takeaways:

1. The `reboot` task handles waiting and connectivity verification automatically; `register` captures fields such as `rebooted` and `elapsed`.
2. `reboot_result.rebooted` indicates whether the module actually rebooted the host; do not infer that solely from `changed`.
3. `service_facts` gathers service state on systemd Linux. Unit names and data structure must fit the real platform.
4. The final assertion separates **host returned** from **service running**. Those are two distinct conditions.

This example genuinely reboots the host. Run it only in an approved maintenance window, with console or out-of-band recovery available if SSH/OS fails to return. Never run it against live user-facing production machines just to practice syntax.

## 6. Multi-Host Reboots: Using `serial` and Scoping

If an inventory lists multiple web servers, rebooting all at once can eliminate all serving capacity. `serial` splits hosts into batches; Ansible finishes the play on the current batch before moving to the next.

```yaml
---
- name: Reboot web servers one at a time
  hosts: web
  become: true
  serial: 1
  max_fail_percentage: 0
  tasks:
    - name: Reboot host in current batch
      ansible.builtin.reboot:
        reboot_timeout: 900
        post_reboot_delay: 10

    - name: Verify Nginx is running after reboot
      ansible.builtin.service_facts:

    - name: Stop if Nginx is not running
      ansible.builtin.assert:
        that:
          - ansible_facts.services['nginx.service'].state == 'running'
        fail_msg: "Nginx not running after reboot; halting rollout"
```

`serial: 1` limits each batch to one host. Verification tasks must pass on the current batch before proceeding to the next. `max_fail_percentage: 0` expresses zero tolerance for host failures within a batch per play threshold rules, though you must understand how Ansible evaluates failure percentages and execution strategies; do not mistake it for a rollback mechanism.

In real production environments, the workflow should also include:

1. **Drain from load balancer:** remove the host from the pool or stop sending traffic before reboot using the load balancer's API/module.
2. **Reboot and verify:** run the reboot module, then check services and endpoints.
3. **Return to pool:** re-enable the host only after business health checks pass.
4. **Proceed to next host:** once the current node is serving steadily.

Load balancer drain/enable tasks are omitted above because each system uses a different module/API. `serial` only bounds batch size; it does not drain traffic or verify application health automatically.

### Limiting Scope Before Rebooting

Before executing the playbook, run:

```bash
# Syntax check
ansible-playbook -i inventory.ini reboot-web.yml --syntax-check

# Confirm which hosts the playbook will affect
ansible-playbook -i inventory.ini reboot-web.yml --list-hosts

# Target a single authorized test host
ansible-playbook -i inventory.ini reboot-web.yml --limit web01
```

`--list-hosts` does not reboot hosts. `--syntax-check` does not reboot either, nor does it prove sudo permissions or live connectivity work. Running the final command **issues a real reboot**; it is not a dry run.

`--check` is not a reliable safety verification for real reboots. Reboot module documentation does not equate check-mode simulation with an actual reboot occurring. Never use a check-mode recap to conclude a host can reboot cleanly.

## 7. Windows: Using `ansible.windows.win_reboot`

For Windows, use `ansible.windows.win_reboot` from the `ansible.windows` collection instead of `ansible.builtin.reboot`. Example:

```yaml
---
- name: Reboot Windows and wait for WinRM readiness
  hosts: windows
  gather_facts: false
  tasks:
    - name: Reboot Windows machine and confirm WinRM returns
      ansible.windows.win_reboot:
        reboot_timeout: 1200
        pre_reboot_delay: 5
        post_reboot_delay: 20
        test_command: whoami
```

Before running, install the collection on the control node:

```bash
ansible-galaxy collection install ansible.windows
```

Windows managed nodes must have WinRM configured, valid accounts and authentication methods, open network ports, and reboot privileges. `win_reboot` shares similar parameter names, though types/units and delay behavior match Windows; do not blindly copy all Linux values.

`ansible.builtin.wait_for_connection` also supports Windows via the matching transport and ping module. When waiting for WinRM to recover after an operation outside `win_reboot`, you can use:

```yaml
- name: Wait for Ansible to reconnect to Windows over WinRM
  ansible.builtin.wait_for_connection:
    delay: 20
    connect_timeout: 10
    sleep: 5
    timeout: 900
```

You do not need `ansible-core` or Python installed on Windows managed nodes just to run standard WinRM modules; actual prerequisites depend on the modules/collections and remoting setup used. On Linux, most modules require a compatible Python runtime on managed nodes.

## 8. Advanced Reboot Parameters and Limitations

### `boot_time_command`

The reboot module needs a way to detect that a host actually restarted. By default on compatible Linux/Unix hosts, `boot_time_command` reads a boot identifier such as:

```yaml
boot_time_command: cat /proc/sys/kernel/random/boot_id
```

Values before and after reboot are compared to confirm a restart happened. A custom command must return a constant string within a single boot while changing between boots. If running the command during the **same boot** produces varying output (such as the current timestamp), the module may misinterpret it and fail to complete. Customize this only when virtualization or platform specifics require a different boot-detection method.

### `reboot_command`

`reboot_command` specifies a custom reboot command. When set, module documentation notes that `pre_reboot_delay`, `post_reboot_delay`, and `msg` are ignored because the module executes your supplied command directly. Use it only with a clear technical reason and full understanding of the command's behavior.

### `search_paths`

If the reboot binary lives in an unusual directory, `search_paths` tells the module where to look. The module does not necessarily honor an interactive SSH user's `PATH`; use FQCN and verify the right binary on the target OS.

### `rebooted` and `elapsed`

Upon success, the module returns:

| Field | Meaning |
| --- | --- |
| `rebooted` | Boolean indicating whether the machine was rebooted |
| `elapsed` | Wait duration, in seconds |

You can register the result:

```yaml
- name: Reboot host and capture result
  ansible.builtin.reboot:
    reboot_timeout: 900
  register: reboot_result

- name: Record that host rebooted
  ansible.builtin.debug:
    msg: "{{ inventory_hostname }} rebooted={{ reboot_result.rebooted }}, elapsed={{ reboot_result.elapsed }}s"
```

Avoid printing the entire result object if tasks or variables contain sensitive data. In typical reboot flows, these two fields suffice for basic reporting.

## 9. Failure Scenarios and Troubleshooting

| Symptom | Common cause | What to check |
| --- | --- | --- |
| Cannot send reboot request | Account lacks privileges, sudo broken, or reboot binary not found | Check administrative privileges, `become`, and `search_paths` |
| Host shuts down but never returns | OS boot error, filesystem/kernel issue, hypervisor or network failure | Use out-of-band console, hypervisor console, or platform recovery procedures |
| Host booted yet task still times out | SSH/WinRM, DNS, firewall, or auth not ready | Check transport, `connect_timeout`, remoting service logs, and network path |
| Task takes far longer than expected | `reboot_timeout` applies separately to two phases | Calculate total time budget; tune for environment |
| `test_command` keeps failing | Poorly chosen test command or depends on late-starting service | Pick a fast, stable command; move app health checks after reboot |
| Linux reboot ignores desired seconds delay | `pre_reboot_delay` converts to minutes and rounds down on Linux/macOS/OpenBSD | Check OS rules; do not expect sub-60-second delays to wait |
| Nginx not running after reboot | Service disabled, bad config, or network dependency not up | Check `service_facts`, application logs, and config validators |
| Windows reboots yet fails to reconnect | WinRM not started or wrong firewall/auth config | Use `ansible.windows.win_reboot` and inspect WinRM on Windows |
| Entire cluster loses service | Simultaneous reboots, missing load-balancer drain, or bad batching | Use `serial`, drain/health checks, and controlled rollout |

### Layered Debugging Sequence

1. **Privileges:** Does Ansible have permission to issue a reboot?
2. **Operating system:** Does the module match Linux vs. Windows?
3. **Connectivity:** Did SSH/WinRM work before reboot, and can post-reboot config reconnect?
4. **Time budget:** Do timeouts accommodate boot speed, cloud-init, kernel updates, and startup services?
5. **Verification:** Can `test_command` run reliably as soon as the host returns?
6. **Application:** Are services and endpoints actually healthy?
7. **Scope:** How many hosts are rebooting concurrently, and was traffic drained?

If a node never comes back, Ansible cannot fix boot failures across a lost connection. You must have console, serial console, hypervisor management, or out-of-band recovery access for diagnosis.

## 10. Safety and Operations During Maintenance Windows

Rebooting is a service-disrupting operation. Before running in production, clearly establish:

- **Host scope:** Do inventory and patterns select the exact machines; avoid `hosts: all` unless intended.
- **Timing:** Maintenance window, user notifications, and dependencies are prepared.
- **Availability:** The cluster retains enough healthy nodes while one node reboots.
- **Drain and traffic restoration:** Hosts must leave the load balancer before rebooting and return only after health checks pass.
- **Timeouts and recovery path:** Sufficient wait budgets and console access exist if a host fails to return.
- **Security:** Reboot messages contain no secrets; credentials, logs, and management APIs are protected.

A sample rollout flow:

```text
Verify inventory
        ↓
Drain host from traffic
        ↓
Reboot one host (serial: 1)
        ↓
Wait for Ansible connectivity
        ↓
Check service and health endpoint
        ↓
Return host to load balancer
        ↓
Proceed to next host
```

`serial: 1` limits simultaneous reboots, yet does not guarantee overall cluster health on its own. If a host fails to return, halt the rollout and investigate instead of blindly rebooting the remaining fleet. Use `any_errors_fatal` or an appropriate failure policy combined with load balancer orchestration and monitoring.

## 11. Pre-Run Checklist

| Check | Required evidence |
| --- | --- |
| Right module per OS | Linux uses `ansible.builtin.reboot`; Windows uses `ansible.windows.win_reboot` |
| Valid reboot privileges | Account and `become`/Windows permissions verified |
| Healthy baseline connectivity | SSH/WinRM active, host keys and auth valid |
| Exact host pattern | `--list-hosts` shows the exact target machines |
| Appropriate timeouts | Accounts for OS initialization, updates, and `test_command` runtime |
| Sound test command | Verification command is stable, fast, and read-only |
| Application health checks | Post-reboot tasks verify real services/endpoints |
| Safe rollout | `serial`, traffic draining, monitoring, and stop criteria |
| Recovery path | Out-of-band/hypervisor console or recovery workflow |

## 12. Practice Exercises

Perform these on VMs or authorized test managed nodes; never test reboots on hosts serving live user traffic.

1. **Read module documentation:** run `ansible-doc ansible.builtin.reboot` and record the roles of `reboot_timeout`, `connect_timeout`, `pre_reboot_delay`, and `post_reboot_delay`.
2. **Test connection waiting:** use `ansible.builtin.wait_for_connection` after powering on a VM from an external management tool and observe `elapsed`.
3. **Reboot a Linux host:** run `ansible.builtin.reboot` with an appropriate `reboot_timeout` and `register` the result. Inspect `rebooted` and `elapsed`.
4. **Verify application:** add `service_facts` or `uri` after reboot to confirm the service/API is genuinely healthy, beyond SSH connectivity alone.
5. **Simulate multi-node rollout:** set `serial: 1` on a test inventory with multiple VMs. Predict execution order and batch progression rules.
6. **Windows:** if you have a Windows environment and `ansible.windows`, read `win_reboot` documentation and list WinRM prerequisites before testing.
7. **Timeout handling:** intentionally set a short timeout in a lab and explain the difference between slow boot, unrecovered connectivity, and a failing `test_command`.

**Completion criteria:** You select the right module by OS, explain the two timeout phases, know when `wait_for_connection` is appropriate, and write a scoped reboot playbook with post-reboot service verification.

## 13. Official Documentation

- [Ansible — ansible.builtin.reboot](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/reboot_module.html): reboot parameters, timeouts, test commands, boot detection, and return values.
- [Ansible — ansible.builtin.wait_for_connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_connection_module.html): waiting for usable transport and Ansible ping checks.
- [Ansible — ansible.windows.win_reboot](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/win_reboot_module.html): rebooting Windows over WinRM and related parameters.
- [Ansible — ansible.builtin.wait_for](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_module.html): waiting for ports, files, content, or drained connections.
- [Ansible — Controlling playbook execution: strategies and serial](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): batching hosts and orchestrating execution.

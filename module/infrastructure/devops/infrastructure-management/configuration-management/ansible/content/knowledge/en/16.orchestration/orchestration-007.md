# Managing Delegated Facts and Cross-Host Data in Ansible

## 1. The cross-host data orchestration problem

In infrastructure playbooks, a task sometimes needs to run on a machine different from the one currently being processed. For instance, a web server needs to register with a load balancer; the control node needs to aggregate status across many nodes; or Ansible needs to gather facts from a database host while the current play runs on the `web` group.

Ansible supports **delegation** via the **`delegate_to`** option to shift task execution location. For facts gathered from a delegated host, **`delegate_facts`** decides which host receives the facts. Combined with **`hostvars`**, **`register`**, **`set_fact`**, **`run_once`**, and **`serial`**, a playbook can exchange data across multiple hosts.

Three questions must be kept distinct:

1. **Where does the task run?** On the host selected by **`hosts`** or on the target host in **`delegate_to`**?
2. **Who owns the result?** Which inventory host gets the registered variables and facts?
3. **Is the data ready yet?** Has the data-producing host finished its task yet, especially with **`serial`** or parallel execution?

After this lesson, learners can distinguish the original host from the delegated host, use **`delegate_facts: true`**, access data via **`hostvars`**, coordinate with **`run_once`**, and design safe gather-and-aggregate phases.

## 2. Model: execution location and data ownership

```mermaid
flowchart TD
    P["Play: hosts = web"]
    W1["Original host: web01"]
    W2["Original host: web02"]
    D["delegate_to: db01"]
    DB["Task executes on db01"]
    R["register: task result"]
    F0["Default: gathered facts attach to original host"]
    F1["delegate_facts: true: gathered facts attach to db01"]
    P --> W1
    P --> W2
    W1 --> D --> DB
    W2 --> D
    DB --> R
    R --> F0
    R --> F1
```

Rules to remember:

- **`inventory_hostname`** identifies the original host currently being processed by Ansible, even when the task is delegated.
- **`delegate_to`** changes where the task executes; it does not automatically change the play's original host.
- For gathered facts, Ansible attaches facts to the original host by default. **`delegate_facts: true`** moves storage of gathered facts to the delegated host.
- **`register`** results of a delegated task are still stored under the original host being processed.
- **`delegate_facts`** is not a generic flag to move arbitrary runtime variables, output, or `register` results to the delegated host.

For example, when a play processes **`web01`** and a task delegates to **`db01`**: `inventory_hostname` remains **`web01`**. If `register` **`query_result`** is used, the variable lives in the original host's context; it does not automatically move into `db01`'s `hostvars`.

## 3. delegate_to: shifting where tasks run

### 3.1. Delegating to localhost

An operation can run on the control node while the play iterates over hosts in the `web` group:

```yaml
---
- name: Ghi nhận trạng thái các web node
  hosts: web
  gather_facts: false
  tasks:
    - name: Gọi công cụ ghi nhận trên control node
      ansible.builtin.command:
        argv:
          - /usr/local/bin/record-web-node
          - "{{ inventory_hostname }}"
      delegate_to: localhost
      register: record_result
      changed_when: record_result.rc == 0
```

With three web hosts, the task can run three times on `localhost`, each time receiving a different original hostname. **`register`** stores a separate result per original host. This pattern works when the tool handles each host independently. If a single aggregation pass is needed, design a separate aggregation task and consider `run_once` along with `serial`.

### 3.2. Delegating to an inventory host

Example registering a web node with a load balancer using a tool running on the control node:

```yaml
- name: Đăng ký web node vào load balancer
  ansible.builtin.command:
    argv:
      - /usr/local/bin/lbctl
      - add
      - "{{ hostvars[inventory_hostname].ansible_host }}"
  delegate_to: localhost
  register: lb_result
  changed_when: "'added' in lb_result.stdout"
  failed_when: lb_result.rc != 0
```

This example assumes `lbctl` produces the output shown above. If the `add` command exits successfully even when the node already exists, the `changed` condition must accurately reflect the CLI contract, or an idempotent module/API should be used.

Delegation is helpful when calling management or load balancer APIs from the control node, running commands on a bastion, updating DNS/CMDB, or creating centralized resources while a play iterates over hosts. Do not arbitrarily delegate tasks meant to manage files or services on the original host; with `copy`/`template`, verify where source and destination reside.

### 3.3. Variables in a delegated task

Most task variables remain in the original host's context. To read application variables of the delegated host, access them explicitly via `hostvars`:

```yaml
- name: Đọc thông tin của db01
  ansible.builtin.debug:
    msg: >-
      task host={{ inventory_hostname }},
      db address={{ hostvars['db01']['ansible_host'] | default('chưa khai báo') }}
  delegate_to: db01
```

Connection details of the delegated host are used when connecting to the target host; however, do not assume all Jinja2 variables automatically switch to the delegated host. When fields of the target host are needed, use `hostvars['db01']` and verify that those fields exist.

## 4. delegate_facts: attaching gathered facts to the delegated host

### 4.1. Default behavior

When a fact-gathering task is delegated, facts attach to the original host currently being processed by default. If a play runs on the `web` group while the task actually collects data from `db01`, the default behavior can cause database facts to appear in the web host's context.

```yaml
- name: Thu thập facts của db01 từ web play
  hosts: web
  gather_facts: false
  tasks:
    - name: Thu thập facts từ delegated host
      ansible.builtin.setup:
      delegate_to: db01
```

Without `delegate_facts`, facts can be attached to the original host (e.g., `web01`) instead of `db01`.

### 4.2. Enabling delegate_facts: true

```yaml
- name: Thu thập facts của database đúng host sở hữu
  hosts: web
  gather_facts: false
  tasks:
    - name: Thu thập facts trên db01 và gắn facts cho db01
      ansible.builtin.setup:
      delegate_to: db01
      delegate_facts: true
```

Once this succeeds, facts gathered from `db01` are attached to host `db01` and can be accessed via `hostvars['db01']['ansible_facts']` in subsequent eligible tasks.

`delegate_facts` matters when a delegated task gathers facts. Do not treat it as a general tool to transfer `register`, `set_fact`, or arbitrary output to the target host.

### 4.3. Gathering facts from a group outside the play

```yaml
- name: Thu thập facts từ database nodes
  hosts: web
  gather_facts: false
  tasks:
    - name: Gather facts cho mỗi database host
      ansible.builtin.setup:
      delegate_to: "{{ item }}"
      delegate_facts: true
      loop: "{{ groups['db'] }}"
      run_once: true
```

The task loops over hosts in `groups['db']`; `delegate_facts: true` attaches facts to each delegated host. The example assumes database hosts are in inventory, reachable from the control node, and configured with valid connection variables.

**Warning regarding `serial`:** `run_once: true` applies once per current batch when the play uses `serial`, so the task can run once per batch rather than once for the entire play. If gathering the `db` group strictly once is required, design a dedicated unbatched orchestration play or an orchestration mechanism with explicit idempotency.

## 5. hostvars: accessing another host's data

### 5.1. Inventory vars and facts

`hostvars` is a mapping keyed by inventory hostname:

```yaml
- name: Đọc facts của db01 từ web play
  hosts: web
  gather_facts: false
  tasks:
    - name: Hiển thị địa chỉ và hệ điều hành database
      ansible.builtin.debug:
        msg: >-
          address={{ hostvars['db01']['ansible_host'] | default('không có IP riêng') }},
          OS={{ hostvars['db01']['ansible_facts']['distribution'] | default('chưa gather') }}
```

`hostvars['db01']` can hold inventory variables even before `db01` gathers facts. Fields under `ansible_facts` exist only if facts have been gathered, delegated properly, or loaded from fact cache. `hostvars` does not automatically open a connection to gather facts.

### 5.2. Runtime data created by set_fact

```yaml
- name: Tính endpoint theo host đang được xử lý
  ansible.builtin.set_fact:
    web_endpoint: "http://{{ ansible_host }}:8080"

- name: Đọc endpoint của web01
  ansible.builtin.debug:
    msg: "{{ hostvars['web01']['web_endpoint'] | default('chưa tạo') }}"
```

After the first task runs on `web01`, `web_endpoint` belongs to that host. The reading task only succeeds once `web01` has executed the variable-creating task. In parallel plays, one host does not automatically finish every task before another host; design synchronization points rather than relying on timing.

### 5.3. register after delegation

```yaml
- name: Query database qua delegated host
  ansible.builtin.command:
    argv:
      - /usr/local/bin/db-admin
      - status
  delegate_to: db01
  register: db_status
  changed_when: false
```

The task runs on `db01`, yet `db_status` is the task result per original host being processed. If the play iterates over `web01` and `web02`, each host gets its own `db_status` result even though both commands ran on `db01`. `delegate_facts: true` does not move the `register` variable into `db01`'s `hostvars`.

## 6. Collecting multi-host data in phases

A reliable design typically splits into three phases: collect on each host; synchronize once required hosts complete; aggregate on `localhost` or a management host.

### 6.1. Two-play example: collect then aggregate

Inventory:

```ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12
web03 ansible_host=192.0.2.13

[all:vars]
ansible_user=deployer
```

The `192.0.2.x` IPs are documentation addresses and must be replaced during real testing.

**report.yml:**

```yaml
---
- name: Pha 1 - Thu thập dữ liệu trên từng web host
  hosts: web
  gather_facts: true
  tasks:
    - name: Tạo bản ghi để tổng hợp
      ansible.builtin.set_fact:
        report_entry:
          hostname: "{{ inventory_hostname }}"
          address: "{{ ansible_host | default(inventory_hostname) }}"
          os_family: "{{ ansible_facts['os_family'] }}"

- name: Pha 2 - Tổng hợp sau khi play đầu hoàn tất
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    web_hosts: "{{ groups['web'] }}"
  tasks:
    - name: Bảo đảm mọi host đã có report_entry
      ansible.builtin.assert:
        that:
          - hostvars[item]['report_entry'] is defined
      loop: "{{ web_hosts }}"

    - name: Tạo danh sách báo cáo
      ansible.builtin.set_fact:
        web_report: "{{ web_hosts | map('extract', hostvars, 'report_entry') | list }}"

    - name: Hiển thị báo cáo tổng hợp
      ansible.builtin.debug:
        var: web_report
```

The second play starts after the first play finishes under normal execution flow. It verifies each host has `report_entry`, then extracts data from `hostvars`. If a host failed, was unreachable, was excluded by `--limit`, or skipped the variable-creating task, the assertion reports missing data rather than silently generating an incomplete report.

### 6.2. Why not aggregate directly in the first task?

If a task on `web01` reads `hostvars['web02']['report_entry']` before `web02` finishes the data-creation task, the field may not exist yet. `run_once` within the same play does not automatically guarantee every host completed the collection phase; with `serial`, batch boundaries make that assumption even less safe.

Splitting into an aggregation play after the collection phase establishes a clear play-level synchronization barrier.

## 7. run_once, serial, and concurrency

### 7.1. run_once usually has batch scope

```yaml
- name: Play chia nhiều batch
  hosts: web
  serial: 2
  tasks:
    - name: Chạy thao tác một lần trong batch
      ansible.builtin.debug:
        msg: "Batch hiện tại đã bắt đầu"
      run_once: true
```

With five hosts and `serial: 2`, the play can have three batches; the `run_once` task can run three times, once per batch. If the task creates a global resource, this can cause duplicates or repeated updates.

If once overall is needed, consider a separate play running on `localhost` after the collection phase. Verify `--limit` to ensure `localhost` and data-source hosts remain within the intended scope.

### 7.2. Delegating to localhost and global operations

```yaml
- name: Cập nhật record toàn cục trên control node
  ansible.builtin.command:
    argv:
      - /usr/local/bin/update-global-record
  delegate_to: localhost
  run_once: true
```

In an unbatched play, the task runs once for the play and executes on `localhost`. With `serial`, `run_once` can execute once per batch. For APIs or CLIs mutating global resources, use a separate orchestration play or idempotency keys on the target system.

### 7.3. Race conditions when multiple hosts delegate together

If multiple hosts delegate to `localhost` to append to a file or update the same API, tasks can run concurrently according to `forks`. Consequences can include interleaved data, lost lines, duplicate resource creation, or a task reading results before other hosts finish writing.

Countermeasures:

- Have each host write to its own stably named file, then aggregate in a later play.
- Separate collection and aggregation phases into distinct plays.
- Use APIs supporting transactions, unique keys, or idempotent updates.
- Use `serial`, `throttle`, or lower `forks` where appropriate; reducing concurrency does not replace synchronization design.

## 8. Facts for different platforms

Not every delegated host uses `ansible.builtin.setup`. For Windows or network devices, pick the facts module in the corresponding collection and compatible connection plugin. The concept of assigning facts to the right host remains the same, though specific module documentation must be checked.

Windows example (assuming collection and WinRM are installed/configured):

```yaml
- name: Gather Windows facts từ một play điều phối
  hosts: web
  gather_facts: false
  tasks:
    - name: Thu thập facts của win01
      ansible.windows.setup:
      delegate_to: win01
      delegate_facts: true
      run_once: true
```

Do not apply `ansible.builtin.setup` across all device types out of habit; the facts module and platform must be compatible.

## 9. Missing data, failed hosts, and changing inventory

### 9.1. Checking before reading hostvars

```yaml
- name: Xác minh facts của db01 trước khi dùng
  ansible.builtin.assert:
    that:
      - "'db01' in hostvars"
      - hostvars['db01']['ansible_facts'] is defined
      - hostvars['db01']['ansible_facts']['os_family'] is defined
    fail_msg: "Facts của db01 chưa sẵn sàng hoặc chưa được thu thập."
```

Having a host in inventory does not guarantee it has gathered facts or executed runtime data tasks. If a host was excluded by `--limit`, skipped by `when`, unreachable, or failed, data may be missing. Aggregation plays should detect missing data instead of silently ignoring it.

### 9.2. meta: refresh_inventory does not automatically gather facts

If an inventory source changes mid-run, `meta: refresh_inventory` can reload inventory. However, it does not automatically gather new facts, does not guarantee the current play's host set expands immediately, and does not populate runtime `register`/`set_fact` variables that never executed. For newly provisioned hosts, you typically need a subsequent play selecting those hosts, followed by fact gathering or API queries in an explicit order.

## 10. Practice playbook: delegated facts then aggregation

Two-phase example. The first play runs on `web` while gathering facts for `db01`, storing facts on the proper delegated host. The second play on `localhost` reads those facts. Assumes `db01` is in inventory, reachable, and on a platform supporting `setup`.

```yaml
---
- name: Pha 1 - Thu thập facts của database
  hosts: web
  gather_facts: false
  tasks:
    - name: Thu thập facts trên db01 và gắn cho db01
      ansible.builtin.setup:
      delegate_to: db01
      delegate_facts: true
      run_once: true

- name: Pha 2 - Tổng hợp facts đã lưu đúng host
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Bảo đảm facts của db01 sẵn sàng
      ansible.builtin.assert:
        that:
          - hostvars['db01']['ansible_facts'] is defined
          - hostvars['db01']['ansible_facts']['os_family'] is defined

    - name: Tạo bản tóm tắt database
      ansible.builtin.set_fact:
        database_summary:
          host: db01
          os_family: "{{ hostvars['db01']['ansible_facts']['os_family'] }}"
          distribution: "{{ hostvars['db01']['ansible_facts']['distribution'] | default('unknown') }}"

    - name: Hiển thị báo cáo
      ansible.builtin.debug:
        var: database_summary
```

The first play does not use `serial`, so `run_once` limits delegated gathering to once in the play. If changed to `serial`, re-evaluate because `run_once` could run per batch. The second play begins after the first play and is the proper place to read, validate, and aggregate data.

### Verification commands

```bash
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini delegated-facts.yml --syntax-check
ansible-playbook -i inventory.ini delegated-facts.yml --list-hosts
ansible-playbook -i inventory.ini delegated-facts.yml --limit web01 -v
```

With `--limit web01`, the first play has one original host triggering the delegated task; `db01` must still exist in inventory and be reachable. Verify that limits do not exclude hosts or data needed by subsequent plays.

## 11. Security and reliability

- **Sensitive facts:** facts can contain hostnames, private IPs, interfaces, versions, and custom facts. Do not dump all of `hostvars` via `debug`.
- **Credentials:** do not pass tokens/passwords via `argv` or unprotected output. Use Vault/secret managers and `no_log` when tasks could leak data.
- **Freshness:** delegated facts may come from a fact cache; `delegate_facts: true` does not guarantee fresh data. Re-gather when business logic requires current state.
- **Delegated host permissions:** verify user, `become`, connection plugin, and network path from the controller.
- **Data sources:** delegate only to hosts validated in inventory/allowlists; validate hostnames or addresses coming from external input.
- **Integrity:** use idempotent APIs, unique keys, or an aggregation phase when multiple hosts write to a shared destination.

## 12. Common errors

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| DB facts appear under web hosts | Missing `delegate_facts: true` | Verify which host owns the facts |
| `hostvars['db01']['ansible_facts']` does not exist yet | Not gathered, task skipped, host unreachable, or excluded by limit | Check play order, `run_once`, `--limit`, connectivity |
| `register` still resides on original host | Expected storage behavior for delegated task results | Read via original host; do not confuse with `delegate_facts` |
| `localhost` task runs multiple times | Play iterates multiple hosts without `run_once` | Separate aggregation phase or use `run_once` in the proper scope |
| `run_once` runs multiple times | Play uses `serial`; once per batch | Use a separate unbatched play or idempotency |
| `hostvars` entry is undefined | Host has not created the data or task was skipped | Synchronize across phases; assert before reading |
| Multiple hosts overwrite one file on `localhost` | Delegated tasks run concurrently | Per-host files aggregated later, or concurrency-controlled API |
| Delegated facts are stale | Fact cache or not re-gathered | Gather before critical decisions |
| Delegated host unreachable | Wrong host, user, connection, route, or permissions | Verify inventory and connectivity from control node |
| Aggregation play does not run | `--limit` excluded `localhost` | Adjust patterns and limits deliberately |

## 13. Self-check exercises

**Question 1.** A play runs on `web`; a task has `delegate_to: db01` and uses `setup`. Which host receives facts by default? What must be added to attach them to `db01`?

**Question 2.** A task delegated from `web01` to `db01` has `register: result`. After the task, in which host's `hostvars` should you look for the result?

**Question 3.** A play has `hosts: web`, `serial: 2`, `run_once: true`. With five hosts, how many times can the task run?

**Question 4.** Why is `delegate_facts: true` not a mechanism for moving arbitrary outputs/`register`/`set_fact` variables to the delegated host?

**Question 5.** A task on `web01` reads `hostvars` from `web02`, yet `web02` has not run `set_fact` yet. How should the flow be structured?

**Question 6.** Multiple hosts delegate to `localhost` to append to a single file. What race conditions can happen and how do you prevent them?

**Question 7.** Why should an aggregation play on `localhost` run after the collection play instead of using `run_once` inside the `web` play?

**Suggested answers:** (1) By default attached to the original host; add `delegate_facts: true` to attach to the delegated host. (2) Original host `web01`, because `register` stores results per host currently being processed. (3) Possibly three times corresponding to three batches; `run_once` has batch scope when `serial` is used. (4) The flag is specifically for gathered facts. (5) Split a collection phase across all hosts, then aggregate in a later play and check `defined`. (6) Write separate files or aggregate later; use idempotent APIs/locks when sharing resources. (7) A subsequent play creates a synchronization boundary after the collection phase.

## References

- [Ansible — Delegation, rolling updates, and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)
- [Ansible — Facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
- [Ansible — Using variables and hostvars](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — Playbook strategies](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — ansible.builtin.setup module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html)
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)

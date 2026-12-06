# Delegating Tasks with delegate_to and local_action in Ansible

## Learning Objectives

After this lesson, you will be able to:

- Explain how `delegate_to` shifts a task to another host while the play continues processing the original host.
- Distinguish the original host, delegate host, and control node to choose the right execution target.
- Use `delegate_to: localhost` and `local_action` syntax to call APIs, generate artifacts, or update orchestration systems from the control node.
- Understand variables and facts in a delegated context; know when `delegate_facts` is required.
- Combine `run_once`, `serial`, and `throttle` to limit the count or concurrency of orchestration tasks.
- Build a deployment workflow with drain, deploy, health check, and recovery.
- Verify inventory, connectivity, credentials, and state before running.

## 1. Why delegate tasks?

In a web deployment workflow, some operations must run on the application machine while others must run from the control node or an orchestration machine. For example: removing a machine from the load balancer, updating the application on that machine, checking its health endpoint, and returning it to the pool.

If every operation is written as a normal task in a `hosts: web` play, Ansible runs each task on each web host. However, the load balancer API may only be reachable from the control node; running load balancer management commands on each web server is both the wrong location and could require credentials that should not be granted to application hosts.

`delegate_to` allows a task within the original host's processing flow to execute on another host. `local_action` is shorthand syntax for delegating a task to `localhost`.

```mermaid
flowchart TD
    A["Play selects web01 and web02"] --> B["Process original host web01"]
    B --> C["delegate_to: localhost"]
    C --> D["Control node calls load balancer API"]
    D --> E["Configuration tasks continue on web01"]
    E --> F["Health check"]
    F --> G["Delegate localhost updates pool"]
    A --> H["Process original host web02"]
    H --> I["Similar workflow"]
```

Key point: **delegation changes where a task runs, not automatically which host the play is processing**. When a task for `web01` is delegated to `localhost`, the task still belongs to `web01`'s turn; `register` results are normally stored in that original host's context.

## 2. delegate_to: specifying where execution happens

Basic syntax:

```yaml
- name: Kiểm tra phiên bản công cụ trên control node
  ansible.builtin.command:
    argv:
      - /usr/local/bin/deployctl
      - --version
  delegate_to: localhost
  changed_when: false
```

This task runs on `localhost` according to Ansible's connection setup. In typical environments, `localhost` is configured with a local connection; it can be declared explicitly in inventory or configuration if needed.

Delegating to another tooling host works similarly:

```yaml
- name: Kiểm tra endpoint từ ops runner
  ansible.builtin.command:
    argv:
      - /usr/local/bin/health-probe
      - https://app.example.internal/health
  delegate_to: ops-runner
  changed_when: false
```

Here, the command executes on `ops-runner`. That host must be resolvable by Ansible and have appropriate connectivity and runtime for the module. The delegate host does not have to belong to the play's `hosts` pattern, but it must have a valid connection path.

### 2.1. Distinguishing the hosts

| Term | Meaning | Example |
| --- | --- | --- |
| Original host | Host currently being processed by the play | `web01` |
| Delegate host | Host executing the delegated task | `localhost` or `ops-runner` |
| Control node | Machine running Ansible and driving connections | Engineer workstation or CI runner |
| Managed node | Machine managed by Ansible | `web01`, `web02`, potentially `ops-runner` |

### 2.2. Delegation does not make a task run only once

Suppose a play has three web hosts:

```yaml
- name: Gọi tool trên localhost theo từng web host
  hosts: web
  tasks:
    - name: Gửi tên host cho công cụ local
      ansible.builtin.command:
        argv:
          - /usr/local/bin/deployctl
          - inspect
          - "{{ inventory_hostname }}"
      delegate_to: localhost
      changed_when: false
```

The task typically runs three times on `localhost`, receiving each original host's name in turn. If it must run once within the play/batch scope, use `run_once` and understand its interaction with `serial`; do not expect `delegate_to: localhost` to deduplicate iterations automatically.

## 3. local_action: shorthand syntax

Task using `local_action`:

```yaml
- name: Đọc phiên bản deployctl trên control node
  local_action:
    module: ansible.builtin.command
    argv:
      - /usr/local/bin/deployctl
      - --version
  changed_when: false
```

Equivalent syntax:

```yaml
- name: Đọc phiên bản deployctl trên control node
  ansible.builtin.command:
    argv:
      - /usr/local/bin/deployctl
      - --version
  delegate_to: localhost
  changed_when: false
```

Both express the same intent. In new playbooks, `delegate_to: localhost` is usually easier to read because it keeps module syntax uniform and explicitly shows where execution occurs.

`local_action` does not turn a task into a shell command. If the invoked module is `ansible.builtin.command`, non-shell rules still apply. If pipelines or redirection are needed, consider `ansible.builtin.shell` and validate inputs carefully.

### 3.1. Calling an API from the control node

```yaml
- name: Hỏi API điều phối từ control node
  ansible.builtin.uri:
    url: https://orchestrator.example.internal/api/status
    method: GET
    status_code: 200
    return_content: true
  delegate_to: localhost
  register: orchestrator_status
  changed_when: false
```

The `uri` module runs on `localhost`; the control node needs network reachability, CA/certificates, proxy settings, and valid credentials. If only the ops runner has network access to the API, delegate to `ops-runner`.

## 4. Variables and results in a delegated context

When delegating, distinguish the original host from the delegate host. Many task-context variables still represent the original host, while some connection variables used to establish the connection may come from the delegate host.

For example, calling the health endpoint of the host currently being processed:

```yaml
- name: Kiểm tra endpoint của host gốc từ localhost
  ansible.builtin.uri:
    url: "http://{{ hostvars[inventory_hostname]['ansible_host'] | default(inventory_hostname) }}:8080/health"
    method: GET
    status_code: 200
  delegate_to: localhost
  register: app_health
  changed_when: false
```

`inventory_hostname` identifies the original host, such as `web01`. Accessing `hostvars[inventory_hostname]` retrieves that host's address regardless of connection variables used for delegation. This is a clear pattern when the URL must target the application on the web host rather than `localhost`.

### 4.1. register belongs to the original host context

For a delegated task running per web host, the `app_health` result is stored for the original host being processed. After tasks finish, you can read each web host's result via `hostvars` for that web host, provided the task was not skipped or unreachable.

Do not mistakenly assume that because the module ran on `localhost`, the result belongs to `localhost`. `delegate_to` changes execution location; results stay attached to the original host per task semantics.

### 4.2. delegate_facts

Facts gathered during a delegated task are attached to the original host by default. If your goal is to gather and store facts for the delegate host itself, set `delegate_facts: true`:

```yaml
- name: Thu thập facts của ops runner
  ansible.builtin.setup:
  delegate_to: ops-runner
  delegate_facts: true

- name: Hiển thị distribution của ops runner
  ansible.builtin.debug:
    msg: "{{ hostvars['ops-runner']['ansible_facts']['distribution'] | default('unknown') }}"
  run_once: true
```

In this case, facts are assigned to `ops-runner` and can be referenced via `hostvars['ops-runner']`. The delegate host must be resolvable and reachable by Ansible. Do not enable `delegate_facts` if your actual goal is gathering facts for each web host.

## 5. run_once and serial

`run_once: true` makes a task execute once within the host group currently being processed. However, when a play sets `serial`, the play splits hosts into multiple batches; `run_once` can execute once **per batch**, rather than once for the entire campaign.

```yaml
- name: Triển khai theo từng batch nhỏ
  hosts: web
  serial: 2
  tasks:
    - name: Gửi sự kiện bắt đầu batch
      ansible.builtin.uri:
        url: https://orchestrator.example.internal/api/deployments/batch-start
        method: POST
        status_code: [200, 201, 202]
      delegate_to: localhost
      run_once: true
```

With 7 hosts, batches may be 2, 2, 2, and 1; the task above can run four times—once per batch.

If you need strictly once for the entire campaign, consider separating into a dedicated orchestration play without the host play's `serial`, or using an explicit state condition. When `run_once` runs, host variables can reflect the first host in the batch; if group-wide data is needed, read from `groups`/`hostvars` rather than assuming a representative host.

## 6. throttle and concurrency limits

`throttle` caps the number of concurrent workers executing a task:

```yaml
- name: Làm mới API với tối đa một task đồng thời
  ansible.builtin.uri:
    url: https://orchestrator.example.internal/api/refresh
    method: POST
    status_code: [200, 202]
  delegate_to: localhost
  throttle: 1
```

`throttle: 1` does not convert a task into run-once; it limits concurrency. Nor does it replace API-side rate limiting, prevent multiple controllers from calling the API simultaneously, or guarantee exactly-once delivery upon retries.

| Mechanism | Scope | Meaning |
| --- | --- | --- |
| `delegate_to` | Task execution location | Moves task execution to another host |
| `run_once` | Current play/batch scope | Once within the active host group |
| `serial` | Play batch | Deploys hosts in sequential waves |
| `throttle` | Task concurrency | Limits concurrent executing workers |
| `forks` | Ansible session | Caps parallel workers globally |

For rate-limited APIs, also implement backoff, idempotency keys, and service-side concurrency control.

## 7. Orchestration: drain, deploy, health check, and undrain

A typical web rollout flow:

1. Remove the current host from the load balancer.
2. Update the application on the original host.
3. Call the health endpoint from the control node or ops runner.
4. Return the host to the pool only when the health check succeeds.
5. Record the result and move to the next host.

Illustrative playbook:

```yaml
---
- name: Triển khai web theo từng host
  hosts: web
  serial: 1
  gather_facts: false
  become: true

  vars:
    app_release: "2026.12.01"

  tasks:
    - name: Rút host hiện tại khỏi load balancer
      ansible.builtin.uri:
        url: "https://lb-api.example.internal/v1/pools/web/members/{{ inventory_hostname }}"
        method: DELETE
        status_code: [200, 202, 204, 404]
        headers:
          Authorization: "Bearer {{ lb_api_token }}"
      delegate_to: localhost
      register: drain_result
      no_log: true
      changed_when: drain_result.status in [200, 202, 204]

    - name: Cài release trên máy web
      ansible.builtin.command:
        argv:
          - /usr/local/sbin/deploy-myapp
          - --release
          - "{{ app_release }}"
      register: deploy_result
      changed_when: deploy_result.rc == 0 and 'deployed' in deploy_result.stdout

    - name: Kiểm tra health endpoint từ control node
      ansible.builtin.uri:
        url: "http://{{ hostvars[inventory_hostname]['ansible_host'] | default(inventory_hostname) }}:8080/health"
        method: GET
        status_code: 200
        return_content: false
      delegate_to: localhost
      register: health_result
      retries: 10
      delay: 3
      until: health_result.status == 200
      changed_when: false

    - name: Đưa host trở lại load balancer
      ansible.builtin.uri:
        url: "https://lb-api.example.internal/v1/pools/web/members/{{ inventory_hostname }}"
        method: PUT
        body_format: json
        body:
          enabled: true
        status_code: [200, 202, 204]
        headers:
          Authorization: "Bearer {{ lb_api_token }}"
      delegate_to: localhost
      no_log: true
      changed_when: true
```

This is a structural example, not an immediately runnable production playbook. Endpoints, API semantics, credentials, and CLIs are hypothetical. In particular, `changed_when: true` on undrain is only appropriate if every successful response actually introduces a change; if the API returns success when already enabled without modifying state, inspect the result and classify changes accurately.

`serial: 1` restricts rollout to one host at a time. Drain and undrain are invoked from `localhost` while remaining bound to the original host via `inventory_hostname`. Installing the release runs on the original host because there is no `delegate_to`. Health check runs from the control node and reaches the original host's address.

### 7.1. Recovering when deploy fails

If deployment or health checks fail after draining, the host may remain outside the load balancer. Do not undrain unconditionally in `always`, because doing so could put a broken application back into user traffic.

You can use `block`/`rescue` to log and enforce a recovery policy:

```yaml
- name: Triển khai sau khi host đã drain
  block:
    - name: Cài release
      ansible.builtin.command:
        argv:
          - /usr/local/sbin/deploy-myapp
          - --release
          - "{{ app_release }}"

    - name: Xác minh health
      ansible.builtin.uri:
        url: "http://{{ hostvars[inventory_hostname]['ansible_host'] }}:8080/health"
        status_code: 200
      delegate_to: localhost
      register: health_result
      until: health_result.status == 200
      retries: 10
      delay: 3

  rescue:
    - name: Ghi nhận host chưa vượt qua rollout
      ansible.builtin.debug:
        msg: "Rollout thất bại trên {{ inventory_hostname }}; giữ trạng thái cần xử lý"

    - name: Dừng với thông báo rõ ràng
      ansible.builtin.fail:
        msg: "Không đưa host trở lại pool khi ứng dụng chưa được xác minh"
```

This snippet only illustrates an error branch and deliberate failure; it does not roll back or auto-recover. Real workflows must decide whether to leave the host drained, roll back the release, retry, or reopen the pool after verification. `rescue` does not handle all failure types such as `unreachable` or syntax errors.

## 8. Inventory and connectivity for delegate hosts

If delegating to `localhost`, you can declare it explicitly:

```yaml
all:
  hosts:
    localhost:
      ansible_connection: local
      ansible_python_interpreter: "{{ ansible_playbook_python }}"
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.41
          ansible_user: deploy
```

Ansible normally provides an implicit `localhost`; declare it explicitly only when setting custom connection/interpreter options or host variables. Avoid duplicate definitions that cause surprises.

If delegating to an ops runner:

```yaml
all:
  hosts:
    ops-runner:
      ansible_host: 192.0.2.50
      ansible_user: automation
    web01:
      ansible_host: 192.0.2.41
      ansible_user: deploy
```

These IP addresses are documentation-range examples and must be replaced with actual managed hosts. The delegate host needs proper connectivity, accounts, keys, interpreter, and permissions. API-calling modules may need to run on the control node for network/credential reasons, whereas internal tools might only be installed on an ops runner.

Inspect inventory before running:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-inventory -i inventories/staging/hosts.yml --host ops-runner
```

Host inspection commands can display sensitive variables. Do not store or share full output if inventory contains credentials.

## 9. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Local task runs multiple times | Delegated per original host | Decide if needed per host or once; use `run_once` or a separate play |
| Health URL points to the wrong machine | Address variable comes from delegate context | Use `hostvars[inventory_hostname]` for the original host |
| Delegated facts attach to the original host | `delegate_facts: true` is missing | Enable when needed and check `hostvars` |
| Delegate host is unreachable | Wrong inventory, SSH key, user, Python, or firewall | Verify the delegate host separately |
| Tool missing on `localhost` | Control node lacks executable/dependency | Install it or delegate to an ops runner with the tool |
| `run_once` still runs multiple times | Play uses `serial`, so once per batch | Split orchestration play if needed once per campaign |
| API receives too many concurrent requests | Missing `throttle`/rate limit, multiple jobs running simultaneously | Control concurrency and API-side idempotency |
| Host remains drained after error | Recovery not designed | Add `block/rescue`, alerts, and policy-driven rollback |
| Credentials appear in logs | Headers/responses contain secrets | Vault/secret manager, `no_log`, and safe logging |
| Check mode lacks results | Delegated/API module lacks full simulation support | Distinguish check mode from real runs; test in staging |

## 10. Safety principles

- **Credentials in the right place:** API tokens should exist only where the API task executes; use Vault or a secret manager.
- **Limit output:** `Authorization` headers and responses can contain secrets; use `no_log: true` appropriately while maintaining safe diagnostic channels.
- **Do not treat delegation as access control:** permissions to edit playbooks, inventories, and credentials require separate controls.
- **Clarify `run_once` scope:** understand once per batch vs. once per campaign.
- **Do not confuse `throttle` with exactly-once:** APIs should support idempotency keys and deduplication.
- **Design recovery:** never unconditionally return an unhealthy host to the load balancer.
- **Verify per host:** endpoints must target the right original host and verify the right application version.
- **Separate responsibilities:** application host configuration roles can stay independent of load balancer, monitoring, or CMDB orchestration plays/roles.

## 11. Self-check exercises

**Exercise 1 — Execution host vs. original host.** A play targets two hosts in `web` and includes a task with `delegate_to: localhost`. How many times does the task run by default, where does it run, and what value does `inventory_hostname` hold?

**Exercise 2 — local_action.** Write a task checking `deployctl` version on the control node using `local_action`, then write the equivalent form using `delegate_to`.

**Exercise 3 — Variables when delegating.** A task calls a health endpoint from `localhost` but needs the original web host's IP. Write the expression to read `ansible_host` via `hostvars[inventory_hostname]`.

**Exercise 4 — delegate_facts.** A play runs on 20 web hosts but needs to gather facts from `ops-runner` and assign them to that host. Write the `setup` task and show how to read the data in `hostvars`.

**Exercise 5 — run_once and serial.** A play has 9 hosts, `serial: 3`, and a delegated task with `run_once: true`. How many times can the task run? How do you organize it if it must run only once across the entire campaign?

**Exercise 6 — throttle.** Write a task delegated to `localhost` with `throttle: 1`. Why does it limit concurrency without guaranteeing the API receives strictly one request?

**Exercise 7 — Load balancer.** State the order of drain, deploy, health check, and undrain. If the health check fails, why must you not undrain unconditionally inside `always`?

**Exercise 8 — Preflight.** Given an inventory with `web`, `ops-runner`, and `localhost`, describe how to verify hosts, delegate connectivity, and credential protection in output/logs.

**Reference answers:** (1) Usually twice on `localhost`, with `inventory_hostname` set to each web host in turn. (2) `local_action` calls `command` with `--version`; the delegated form uses `delegate_to: localhost`. (3) `hostvars[inventory_hostname]['ansible_host']`. (4) `setup` delegated to `ops-runner` with `delegate_facts: true`; read from `hostvars['ops-runner']`. (5) Usually three times, once per batch; split into a separate play if needed once per campaign. (6) `throttle` reduces concurrency, not retries or other controllers. (7) Keep the host drained and alert/roll back until health passes. (8) Check graph/host list, runner connectivity, use Vault/`no_log`, and restrict permissions.

## Summary

`delegate_to` and `local_action` enable Ansible to coordinate operations across managed nodes, the control node, and orchestration hosts. Distinguish **where a task runs** from **the original host being processed**: delegation does not automatically change `inventory_hostname`, make a task run once, or attach facts to the delegate host. Use `delegate_facts` when storing facts for the delegate, `run_once` with accurate play/batch scope, and `throttle` to limit concurrency. In deployment workflows, combine drain, update, health check, and conditional recovery; protect API credentials, verify endpoints against the original host, and confirm real outcomes before expanding rollouts. This organization keeps multi-machine orchestration clear in responsibility, controlled in impact, and consistent with Ansible.

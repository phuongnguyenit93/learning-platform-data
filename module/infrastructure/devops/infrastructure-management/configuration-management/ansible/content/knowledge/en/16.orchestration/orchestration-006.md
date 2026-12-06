# Distinguishing the Variable-Owning Host from Where a Task Executes

## Lesson Objectives

In Ansible, a play selects hosts via the `hosts` attribute. By default, tasks run on each selected host. However, with `delegate_to`, a task can execute on another machine—such as the control node, a load balancer, a database, or an orchestration host. In that situation, you must distinguish the **original host of the task** from the **host executing the task**.

After this lesson, you will be able to:

- Distinguish hosts selected in the play, the host owning task context, and the executing host when using `delegate_to`.
- Explain the roles of `inventory_hostname`, `hostvars`, and connection variables in a delegation context.
- Use `delegate_to` and `local_action` for operations that must run on another machine.
- Understand which host receives `register` results, facts, and `delegate_facts`.
- Use `run_once`, `serial`, and `throttle` purposefully, avoiding duplicate runs or data overwrites when multiple hosts delegate to one target.
- Identify actions that cannot be delegated, target hosts absent from inventory, and differences between inventory data and runtime facts.
- Design multi-host orchestration workflows such as removing a machine from a load balancer, deploying node by node, verifying health, and returning the machine to service.

This topic belongs to the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE** module, focusing on infrastructure configuration automation via inventory, connections, playbooks, modules, and Jinja2 variables; coordinating roles, collections, Vault, pre-run validation, and consistent multi-machine operations.

## 1. Two different questions: who owns the task and where does it run?

Suppose a play targets the `web` group containing `web01` and `web02`. Each host needs a configuration update, but before updating, the load balancer must temporarily stop sending traffic to that host. The load balancer is a different machine from the web servers.

If the load-balancer management task uses `delegate_to: lb01`:

- **Original host / inventory host:** the host currently being processed in the play, e.g., `web01`.
- **Delegated host:** the machine the task is sent to for execution, e.g., `lb01`.
- **`inventory_hostname`:** remains the original host `web01` while the task runs in that host's context.
- **Module execution location:** `lb01`, because the task is delegated to that machine.
- **Task address/connection:** retrieves connection details appropriate for the delegated host.

`delegate_to` does not change the play's host list. It only changes where a **specific task** runs.

```text
Play: hosts: web
Inventory:
  web01
  web02
  lb01

Ansible processes original host web01
  inventory_hostname = web01
          |
          | task has delegate_to: lb01
          v
  Module executes on lb01
          |
          | task completes
          v
  Task flow for web01 continues

Then Ansible processes original host web02
  inventory_hostname = web02
          |
          | same task with delegate_to: lb01
          v
  Module also executes on lb01
```

That final point is critical: a task delegated to the same machine can still execute **once per original host**. Delegation does not automatically mean running once.

## 2. inventory_hostname and hostvars in a delegation context

### 2.1. inventory_hostname remains the original host

In a play:

```yaml
- name: Quan sat host goc va host thuc thi
  hosts: web
  gather_facts: false

  tasks:
    - name: In inventory host hien tai
      ansible.builtin.debug:
        msg: "Host goc: {{ inventory_hostname }}"
```

If the play is processing `web01`, the value is `web01`. When a task sets `delegate_to: lb01`, `inventory_hostname` still refers to the original host; it does not automatically become `lb01`.

You can pass the original host's identifier to commands running on the delegated machine:

```yaml
- name: Bao load balancer rut host goc khoi pool
  ansible.builtin.command:
    argv:
      - /usr/local/bin/lbctl
      - disable
      - "{{ inventory_hostname }}"
  delegate_to: lb01
```

This command runs on `lb01`, while the target being disabled is the original host, such as `web01`.

### 2.2. hostvars accesses data by inventory name

`hostvars` lets you read a host's variables by its inventory name:

```jinja2
{{ hostvars['web01']['ansible_host'] }}
{{ hostvars['lb01']['ansible_host'] }}
```

When a task runs for `web01` and is delegated to `lb01`, if you need an inventory value belonging to the original host, write it explicitly:

```jinja2
{{ hostvars[inventory_hostname]['app_port'] }}
```

This notation is clearer than blindly assuming every variable still comes from the original host in a delegated context. Certain special variables and connection options resolve against the delegation target host. Therefore, when a variable with the same name is defined on both the original host and the delegated host, specify the source explicitly via `hostvars`.

### 2.3. ansible_host is not inventory_hostname

Example inventory:

```yaml
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.10
          app_port: 8080
    load_balancers:
      hosts:
        lb01:
          ansible_host: 198.51.100.30
          ansible_user: lbadmin
```

`inventory_hostname` on the original task is `web01`, whereas `ansible_host` is the connection address. When delegating to `lb01`, connection variables such as `ansible_host`, `ansible_user`, connection plugin, `become`, and related options are resolved in the delegated host's context.

If a command on the load balancer needs the web server's backend address, reference it explicitly:

```yaml
- name: Dang ky backend tren load balancer
  ansible.builtin.command:
    argv:
      - /usr/local/bin/lbctl
      - add
      - "{{ hostvars[inventory_hostname]['ansible_host'] }}"
      - "{{ hostvars[inventory_hostname]['app_port'] | string }}"
  delegate_to: lb01
```

Do not use an unqualified `ansible_host` in this situation assuming it is the backend address; the connection variable may reflect the delegated host.

## 3. delegate_to: shifting a task to another host

Basic syntax:

```yaml
- name: Thuc hien thao tac tren load balancer
  ansible.builtin.command:
    argv:
      - /usr/local/bin/lbctl
      - status
  delegate_to: lb01
```

A task remains within the play's host group scope. For each original host, Ansible processes the task; the module runs on the delegated host.

Common use cases:

| Requirement | Original host | Delegated host |
| --- | --- | --- |
| Temporarily remove a web node from pool | Web node being rolled out | Load balancer |
| Register backend after deploy | Newly ready web node | Load balancer |
| Send aggregated notification | Host in play | Control node |
| Call deployment orchestration API | Host being processed | API/automation gateway host |
| Update DNS or service registry | Application host | DNS/registry management host |

### 3.1. Delegating to localhost

```yaml
- name: Ghi nhan host dang duoc rollout tren control node
  ansible.builtin.command:
    argv:
      - /usr/bin/printf
      - "%s\\n"
      - "{{ inventory_hostname }}"
  delegate_to: localhost
  register: delegated_record
  changed_when: false
```

The command executes on the control node (via the corresponding local connection), while the passed string is still constructed from the original host. Use `delegate_to: localhost` for operations that genuinely need to run on the control node, such as updating a local orchestration file or invoking a tool installed on the controller.

### 3.2. local_action is a shorthand form

You can write the equivalent of `delegate_to: localhost` using `local_action`:

```yaml
- name: Chay lenh tren control node
  local_action:
    module: ansible.builtin.command
    argv:
      - /usr/bin/printf
      - "%s\\n"
      - "{{ inventory_hostname }}"
  changed_when: false
```

`local_action` is shorthand syntax for running an action locally. For new playbooks, `delegate_to: localhost` usually expresses execution location more clearly and stays consistent with other delegations. Do not use both on the same task.

### 3.3. Not every action can be delegated

Some actions do not require a connection to a managed node and therefore cannot be delegated in the sense of shifting execution—for example:

- `ansible.builtin.debug`.
- `ansible.builtin.include_tasks` and certain include/import actions.
- `ansible.builtin.add_host`.

These actions are processed on the control node or within Ansible's control layer. Adding `delegate_to` to them does not turn them into commands executing on another host. When you need to run a command on a delegated host, use a connection-aware module such as `command`, `shell`, `uri`, `copy`, `template`, or a module tailored to the target service.

## 4. How are variables resolved when a task is delegated?

This is the most important part to understand thoroughly when writing multi-host playbooks.

In a delegated task:

- `inventory_hostname` remains the original host.
- Connection variables and execution options such as `ansible_host`, `ansible_user`, `ansible_connection`, `become`/connection context, and interpreter are resolved for the delegated host where appropriate.
- Variables from the original host do not automatically become variables of the delegated host.
- If you need data specific to the original host, reference it explicitly via `hostvars[inventory_hostname]`.
- If you need data from the delegated host, you can reference `hostvars['lb01']` or variables resolved in the delegated context.

Example illustrating both data sources:

```yaml
- name: Gui backend cua host goc toi load balancer
  ansible.builtin.command:
    argv:
      - /usr/local/bin/lbctl
      - add
      - "{{ hostvars[inventory_hostname]['ansible_host'] }}"
  delegate_to: lb01
```

In this example, `hostvars[inventory_hostname]` always points to the original host, while the task uses the connection to `lb01`.

To avoid name collisions, give variables clear namespaces:

- `web_backend_address` and `web_backend_port` on web group/hosts.
- `lb_api_endpoint` and `lb_api_user` on load balancer host/group.
- `deployment_environment` where environment config is managed.

When writing delegated tasks, do not rely on unqualified variable names if the same name exists on both hosts.

## 5. Which host owns register results?

`register` saves the task result under the original host being processed in the play, even when the task executes on a delegated host.

Example:

```yaml
- name: Lay trang thai load balancer
  ansible.builtin.command:
    argv:
      - /usr/local/bin/lbctl
      - status
      - "{{ inventory_hostname }}"
  delegate_to: lb01
  register: lb_status
  changed_when: false

- name: Hien thi ket qua cho host goc
  ansible.builtin.debug:
    msg: "{{ inventory_hostname }}: {{ lb_status.stdout }}"
```

For `web01`, the result is stored under host `web01`'s context; when the play processes `web02`, the task runs on `lb01` again and `web02`'s result lands in host `web02`'s context.

You can reference results by host via `hostvars` in later tasks of the same run, provided that host executed the task and created the variable:

```jinja2
{{ hostvars['web01']['lb_status']['stdout'] }}
```

If `web01` has not yet run the `register` task or the task was skipped, do not assume `lb_status.stdout` exists.

### 5.1. Common mistake: overwriting a shared file

Suppose each host in the `web` group delegates to `localhost` to write to the same file:

```yaml
- name: Ghi thong tin backend vao mot file chung
  ansible.builtin.lineinfile:
    path: /tmp/backends.txt
    line: "{{ inventory_hostname }} {{ hostvars[inventory_hostname]['ansible_host'] }}"
    create: true
  delegate_to: localhost
```

Because play tasks normally run concurrently across multiple forks, multiple hosts can edit the same file on `localhost` simultaneously. This creates race conditions or unstable results, especially with `copy`/`template` tasks writing the entire file. Delegation does not automatically serialize tasks.

Ways to handle this:

- Use a single aggregating task with `run_once: true` and loop over the host list.
- Use `throttle: 1` to cap concurrency of the delegated task where appropriate.
- Separate into a dedicated play running on `localhost` and use `hostvars`/`groups` to aggregate data.
- Write separate per-host files if a single shared file is not required.

Example aggregation on `localhost`:

```yaml
- name: Tao danh sach backend mot lan tren control node
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Ghi file backend tu inventory
      ansible.builtin.copy:
        dest: /tmp/backends.txt
        mode: "0644"
        content: |
          {% for host in groups['web'] | sort %}
          {{ host }} {{ hostvars[host]['ansible_host'] }}:{{ hostvars[host]['app_port'] }}
          {% endfor %}
```

This is a separate play on `localhost`, not a delegated task. This pattern is usually easier to control when generating a combined file from the entire inventory.

## 6. delegate_facts: which host gets the facts?

By default, facts gathered by a delegated task are attached to the **original host** (`inventory_hostname`), not the host that actually produced the facts.

To attach facts to the delegated host instead, set `delegate_facts: true`.

Example: a play targets the application group, yet needs to gather facts from the database group:

```yaml
- name: Thu thap facts database tu play web
  hosts: web
  gather_facts: false
  tasks:
    - name: Gather facts from database nodes
      ansible.builtin.setup:
      delegate_to: "{{ item }}"
      delegate_facts: true
      loop: "{{ groups['database'] }}"
      run_once: true
```

Result: facts gathered from `db01` are saved to `db01` rather than mistakenly assigned to `web01` or `web02`. Afterward, you can read:

`run_once: true` avoids repeating the database loop for every web host when the play runs in a single batch. If `serial` is added, `run_once` runs once per batch; a separate play-wide condition is needed if the goal is strictly gathering once for the entire play.

```jinja2
{{ hostvars['db01']['ansible_facts']['distribution'] }}
```

Prerequisites: the database host must exist in inventory, have a valid connection, have compatible Python for `setup` on the managed node, and fact gathering must succeed.

Comparison:

| Configuration | Facts assigned to |
| --- | --- |
| Delegated `setup` task without `delegate_facts` (default `false`) | Original host of the task |
| Delegated `setup` task with `delegate_facts: true` | Host delegated to |
| Task that does not gather facts | No new facts created |

`delegate_facts` adjusts where **facts** are assigned; it does not change `inventory_hostname` or the task-owning host. Do not confuse it with `register`: `register` results and facts follow different storage rules.

## 7. run_once: running only once within batch scope

`delegate_to` alone does not limit execution count. If a play targets 20 web hosts and a task delegates to the same load balancer, by default the task can run 20 times—once per original host.

When an operation only needs to run once per batch, use `run_once: true`:

```yaml
- name: Tao mot release marker tren control node
  ansible.builtin.command:
    argv:
      - /usr/bin/printf
      - "%s\\n"
      - "release-start"
  delegate_to: localhost
  run_once: true
  changed_when: false
```

`run_once` runs the task on the first host of the current batch; when combined with `delegate_to`, the module runs on the delegated host. Task results and facts are applied to hosts in the batch per Ansible semantics.

### 7.1. run_once and serial: caution

If a play uses:

```yaml
- name: Rolling deployment
  hosts: web
  serial: 2
  tasks:
    - name: Notify start of batch
      ansible.builtin.debug:
        msg: "Starting a batch"
      run_once: true
```

With `serial: 2`, `run_once` runs once **per batch**, not necessarily once for the entire play. With 10 hosts, there can be 5 batches and the `run_once` task runs 5 times.

If strictly once across the entire play host set is required, you can select the first host explicitly:

```yaml
- name: Execute a play-wide operation once
  ansible.builtin.command:
    argv:
      - /usr/local/bin/release-prepare
  delegate_to: localhost
  when: inventory_hostname == ansible_play_hosts_all[0]
```

This approach requires checking the actual host list, host limits, and execution strategy conditions. Do not carelessly replace `run_once` with the expression above if the real goal is once per batch.

## 8. throttle and coordinating access to the same delegated host

By default, Ansible executes tasks concurrently per strategy and fork count. If multiple web hosts delegate to the same load balancer, commands on the load balancer may run simultaneously.

`throttle` caps concurrent workers for a task or block when shared resources must be protected:

```yaml
- name: Cap nhat pool tren load balancer tung lan mot
  ansible.builtin.command:
    argv:
      - /usr/local/bin/lbctl
      - disable
      - "{{ inventory_hostname }}"
  delegate_to: lb01
  throttle: 1
```

`throttle: 1` serializes this task within the play's execution scope, helping prevent multiple workers from mutating shared state concurrently. It does not turn the task into `run_once`; the task is still processed for each original host, one after another.

| Mechanism | Purpose | Result |
| --- | --- | --- |
| `delegate_to` | Choose where task executes | Task runs on another host |
| `run_once` | Reduce execution count | Once per batch |
| `serial` | Split hosts into batches | Limits hosts in a wave |
| `throttle` | Cap task concurrency | Reduces concurrent executions |
| `forks` | Cap overall Ansible workers | Adjusts run-wide parallelism |

If a task writes to a shared file on the delegate, `throttle: 1` or a separate aggregating play may be needed. However, serialization does not solve business conflicts if a later command overwrites an earlier command's output.

## 9. Orchestration workflow: deploying web nodes via a load balancer

A typical rolling deployment workflow:

1. For each web node, instruct the load balancer to remove the node from the pool.
2. Update configuration files or the application release on the web node.
3. Start/reload the service on the web node.
4. Check the health endpoint.
5. Only when the health check passes, instruct the load balancer to return the node to the pool.
6. Proceed to the next node according to batching.

Playbook skeleton:

```yaml
---
- name: Rolling update web nodes with load balancer
  hosts: web
  serial: 1
  gather_facts: false
  become: true

  tasks:
    - name: Disable current backend on load balancer
      ansible.builtin.command:
        argv:
          - /usr/local/bin/lbctl
          - disable
          - "{{ hostvars[inventory_hostname]['ansible_host'] }}"
      delegate_to: lb01
      become: false

    - name: Deploy application configuration
      ansible.builtin.copy:
        src: files/app.conf
        dest: /etc/example/app.conf
        owner: root
        group: root
        mode: "0644"
      notify: Reload application

    - name: Apply queued handler before health check
      ansible.builtin.meta: flush_handlers

    - name: Check application health on current web node
      ansible.builtin.uri:
        url: "http://127.0.0.1:8080/health"
        status_code: 200
      register: health_result
      retries: 10
      delay: 3
      until: health_result.status == 200

    - name: Re-enable backend after successful health check
      ansible.builtin.command:
        argv:
          - /usr/local/bin/lbctl
          - enable
          - "{{ hostvars[inventory_hostname]['ansible_host'] }}"
      delegate_to: lb01
      become: false

  handlers:
    - name: Reload application
      ansible.builtin.service:
        name: example
        state: reloaded
```

This is an illustrative skeleton and will not run directly until replaced with valid load balancer tooling, services, files, and endpoints. Assumptions:
- `lb01` is in inventory and has `lbctl`.
- The Ansible user on `lb01` has permission to run the tool without `become` in the example.
- Web nodes already have the corresponding service and config path.
- The health endpoint returns HTTP 200 only when the node is truly ready.
- `serial: 1` ensures each batch processes a single web host, reducing the risk of pulling multiple nodes out of the pool simultaneously.

If the health check fails, the re-enable task does not run in normal flow and the host fails. You need a recovery/maintenance procedure, and must not automatically re-enable the backend before confirming service safety.

## 10. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Task delegated to `lb01` passes `lb01`'s address as the backend | Used connection variable from delegated context instead of original host variable | Use `hostvars[inventory_hostname]['ansible_host']` |
| `inventory_hostname` still prints `web01` even though task ran on `lb01` | This is expected behavior: it preserves the original host | Use inventory/delegate host variables if target identity is needed |
| Original host variable is undefined when delegated | Delegated context does not automatically inherit all original host vars | Reference via `hostvars[inventory_hostname]` |
| Task runs multiple times on `localhost` | Task still runs per original host | Use `run_once` if strictly once is needed |
| Shared file on `localhost` gets overwritten or loses lines | Delegated tasks run concurrently | Use `throttle: 1`, `run_once` with a loop, or a separate aggregating play |
| Database facts appear on web hosts | By default delegated facts attach to the original host | Set `delegate_facts: true` |
| `hostvars['db01']['ansible_facts']` missing | Facts not gathered yet or `setup` task did not succeed | Gather facts, fix play order/limits, and verify |
| `debug` does not run on delegate despite `delegate_to` | `debug` action needs no connection and cannot be delegated | Use a connection-aware module such as `command`/`uri` to run on the delegate |
| `run_once` runs multiple times | Play uses `serial`; `run_once` runs per batch | Pick a play-wide condition if it must run once per play |
| `throttle: 1` still runs multiple times | `throttle` limits parallelism, not total execution count | Use `run_once` or an appropriate condition |
| Delegate host missing from inventory causes confusing variables | Non-inventory delegate host lacks full host/group vars | Add the host to inventory or declare it explicitly |
| Delegated task fails with `sudo` error | `become` inherited/evaluated in delegated context or user lacks privileges | Set `become` appropriately on the task and check permissions on the executing host |
| Delegate host unreachable | Wrong DNS/IP/user/key or connection plugin | Verify the delegate host's connection separately |
| Node put back into pool despite failing health check | Enable task is not properly gated by the health check | Keep enable after retry/validation and let failures block flow |

## 11. Pre-deployment verification workflow

Before running real orchestration:

```bash
# Inspect hosts selected in the play
ansible-playbook -i inventory.yml site.yml --list-hosts

# Check syntax
ansible-playbook -i inventory.yml site.yml --syntax-check

# Inspect inventory variables of original and delegate hosts
ansible-inventory -i inventory.yml --host web01 --yaml
ansible-inventory -i inventory.yml --host lb01 --yaml

# Simulate on a test host if modules support check mode
ansible-playbook -i inventory.yml site.yml --limit web01 --check --diff
```

`--check` does not fully execute all actions; external commands and modules without check-mode support may not reflect an actual run. `--diff` can display sensitive data. Especially with delegation, verify the target host, connection account, and `become` privileges of the **delegate machine**, not just the original host.

## 12. Runnable control-node lab: distinguishing original host and execution target

This lab uses two logical inventory aliases with local connections and delegates to `localhost`. It needs no real web/load-balancer machines; the goal is observing a task processed per original host while the program executes on `localhost`.

Create `inventory-lab.yml`:

```yaml
all:
  children:
    web:
      hosts:
        web01:
          ansible_connection: local
          app_port: 8080
        web02:
          ansible_connection: local
          app_port: 8081
```

Create `delegation-lab.yml`:

```yaml
---
- name: Quan sat delegated execution context
  hosts: web
  gather_facts: false

  tasks:
    - name: Chay printf tren localhost voi ten host goc
      ansible.builtin.command:
        argv:
          - /usr/bin/printf
          - "%s\\n"
          - "{{ inventory_hostname }}:{{ hostvars[inventory_hostname]['app_port'] }}"
      delegate_to: localhost
      register: delegated_output
      changed_when: false

    - name: Xem ket qua duoc register tren host goc
      ansible.builtin.debug:
        msg:
          - "Original host={{ inventory_hostname }}"
          - "Output from delegated command={{ delegated_output.stdout }}"
          - "Original app port={{ hostvars[inventory_hostname]['app_port'] }}"
```

Run in a POSIX environment with `/usr/bin/printf`:

```bash
ansible-playbook -i inventory-lab.yml delegation-lab.yml
```

Expected output shows the `command` task processed twice:
- In `web01`'s context, the command on `localhost` prints `web01:8080`.
- In `web02`'s context, the command on `localhost` prints `web02:8081`.

What to observe:
1. The `command` module is delegated to `localhost`.
2. `inventory_hostname` and `app_port` are read from the original host currently being processed.
3. `register` stores the result under the original host.
4. The subsequent `debug` task is a control-node action, not delegated; it displays the registered result for each host.

Aliases `web01` and `web02` use local connections to make the lab self-contained. This is not a real network connection model; in actual deployments, inventory must have real addresses and credentials.

### 12.1. run_once and serial lab

Try the playbook:

```yaml
---
- name: Quan sat run_once voi serial
  hosts: web
  connection: local
  gather_facts: false
  serial: 1

  tasks:
    - name: Task run_once trong batch
      ansible.builtin.debug:
        msg: "Run once for current batch"
      run_once: true
```

With `serial: 1`, each batch holds one host, so the `run_once` task is evaluated once per batch. This verifies why `run_once` does not always mean "once in the entire playbook."

## 13. Self-check exercises

1. In a `hosts: web` play, when `web01`'s task has `delegate_to: lb01`, what is `inventory_hostname`?
2. A task runs on `lb01` yet needs `web01`'s backend address—which expression retrieves that variable?
3. Why does `delegate_to` not automatically cause a task to run only once?
4. Which host gets the `register` result of a delegated task?
5. When using a delegated `setup` task to gather database facts, why is `delegate_facts: true` required?
6. How many times can `run_once` combined with `serial` execute?
7. How does `throttle: 1` differ from `run_once` in purpose?
8. Why can multiple hosts delegating writes to a single file cause a race condition?
9. Why is `debug` not a valid example to prove a module was delegated to another host?
10. When delegating to a hostname absent from inventory, what must you watch out for regarding variables and connections?
11. In a rolling deployment workflow, why disable the backend first and re-enable it only after the health check passes?
12. When checking with `--check --diff`, why must you verify both the original host and the delegate host?

**Completion criteria:** You accurately identify the task-owning host and the executing host, reference each host's variables properly, distinguish where `register`/facts are stored, control execution counts and parallelism during delegation, and design a rolling deployment flow through a load balancer.

## References

- [Ansible — Controlling where tasks run: delegation and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)
- [Ansible — Controlling playbook execution: strategies and more](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — Special Variables](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html)
- [Ansible — Playbook Keywords: delegate_to and delegate_facts](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — ansible.builtin.meta](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)

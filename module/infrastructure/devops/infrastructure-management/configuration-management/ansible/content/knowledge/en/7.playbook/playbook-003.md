# Declaring `hosts`, `gather_facts`, `become`, and Execution Order in Ansible Playbooks

## 1. Goal: Knowing Exactly What Ansible Affects and When

In Ansible, a **playbook** is a YAML file containing a list of **plays**. Each play selects the machine group to manage, defines execution steps, and sets context such as connection settings, target information gathering, and privilege escalation. A single playbook can configure multiple machine types in sequence—for example, configuring databases first, then web servers, and finally verifying services.

Three fundamental play keys are:

- `hosts`: determines **which target machines** belong to the play.
- `gather_facts`: controls whether to **collect target machine information** before regular tasks.
- `become`: instructs Ansible to **escalate privileges when executing** supported work, such as running tasks as `root` via `sudo`.

To accurately predict operational outcomes, you also need to understand **execution order** across plays, `pre_tasks`, roles, `tasks`, `post_tasks`, handlers, and across hosts. The exact same playbook with different `serial`, `strategy`, or `--limit` settings can produce different execution schedules.

After this lesson, learners will be able to:

1. Write a play that properly specifies host patterns, fact gathering, and privileges.
2. Explain how Ansible processes a play from host selection to callbacks and `PLAY RECAP`.
3. Distinguish **task order** from **parallelism across hosts**.
4. Predict when handlers execute and how `serial` affects them.
5. Inspect scope and impact beforehand using appropriate options.

## 2. Basic Structure: Playbook, Play, Task, and Handler

Example of a short playbook:

```yaml
---
- name: Prepare web servers
  hosts: web
  gather_facts: true
  become: true

  tasks:
    - name: Ensure Nginx is installed
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Ensure Nginx service is running
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
```

Structural components to distinguish:

| Component | Meaning | Scope |
| --- | --- | --- |
| **Playbook** | List of plays in YAML format | Entire `ansible-playbook` invocation |
| **Play** | Selects hosts and sets execution context for tasks | Hosts matching `hosts` in the play |
| **Task** | An action implemented by a module or action plugin | Per host participating in the task, unless specially delegated/orchestrated |
| **Module** | Performs or checks changes, e.g., `apt`, `copy`, `service` | On the machine or environment appropriate for the module |
| **Handler** | Special task usually executed when notified via `notify` | For hosts that emitted a notification, at handler flush checkpoints |

Play/task `name` values are for log presentation and step identification. `name` does not determine target hosts, privileges, or order. A play may have `pre_tasks`, `roles`, `tasks`, `post_tasks`, and `handlers`; these keys do not imply that tasks defined under them run solely in their YAML textual order—Ansible follows its own execution lifecycle rules.

## 3. `hosts`: Selecting Each Play's Host Set

### 3.1. Host Patterns Originate from Inventory

Suppose the inventory is:

```ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12

[db]
db01 ansible_host=192.0.2.21

[staging:children]
web

[all:vars]
ansible_user=deployer
```

The `192.0.2.x` addresses are for illustration only; substitute real IPs/DNS names when testing. Here, `web01`, `web02`, and `db01` are **inventory hostnames**, whereas `ansible_host` is the connection address. If a play specifies `hosts: web`, Ansible selects `web01` and `web02`. A play specifying `hosts: db` selects `db01`.

Examples of host selection patterns:

```yaml
# Independent examples of hosts values:
hosts: web
# hosts: all
# hosts: web01
# hosts: "web:&staging"
# hosts: "web:!maintenance"
```

The notation `web:&staging` is the **intersection** of two groups; `web:!maintenance` selects members of `web` excluding hosts in `maintenance`. Complex patterns should be quoted and verified with `--list-hosts`.

**Important:** `hosts` is a **play-level** keyword, not an arbitrary variable set per task. A task can redirect execution using `delegate_to`, but that does not add hosts to the play's host list. If a host is absent from the inventory or does not match the pattern, it will not be selected merely because the playbook mentions its name.

### 3.2. Combining `hosts` with `--limit`

```bash
ansible-playbook -i inventory.ini site.yml --list-hosts
ansible-playbook -i inventory.ini site.yml --limit web01 --list-hosts
```

`--limit` narrows the host scope of plays: the effective host set must **both match the play's pattern and fall within the CLI limit**. If `site.yml` has one play for `web` and one play for `db`, `--limit web01` can leave the `db` play with no matching hosts. `--limit` never expands a play to run on machines outside its declared pattern.

In production environments, checking the concrete host list before an important run prevents affecting unintended machines. `--list-hosts` only lists the selected scope; it does not open connections and does not prove hosts are reachable.

## 4. `gather_facts`: When Is Target Information Collected?

### 4.1. Effect and Timing

In most plays targeting Linux servers, `gather_facts: true` tells Ansible to collect facts before starting `pre_tasks` or normal `tasks`. By default, Ansible enables fact gathering unless overridden.

```yaml
- name: Gather facts before checking OS
  hosts: web
  gather_facts: true

  tasks:
    - name: Print collected OS distribution name
      ansible.builtin.debug:
        msg: "Distribution={{ ansible_facts['distribution'] }}"
```

Ansible typically invokes the system's fact-gathering mechanism, such as `ansible.builtin.setup` on Linux/Unix, to populate attributes like OS, CPU, network addresses, and interpreter paths. Facts are usually referenced via `ansible_facts[...]`. Available facts vary by OS, plugin, privileges, and fact-gathering configuration; never assume every key exists on every managed node.

**Order with `gather_facts: true`:** select matching hosts for the play → prepare connection/context → gather facts → run `pre_tasks` → remaining sections of the play. If fact gathering fails due to missing Python, connection issues, or privilege escalation errors, normal tasks for that host may not start.

### 4.2. When to Use `gather_facts: false`

If a play only performs operations independent of target system facts, disabling fact gathering reduces startup overhead:

```yaml
- name: Pure Ansible input check
  hosts: web
  gather_facts: false

  tasks:
    - name: Print inventory host name
      ansible.builtin.debug:
        msg: "Host={{ inventory_hostname }}"
```

`inventory_hostname` comes from the inventory, so it does not require `setup`. Conversely, `ansible_facts['os_family']` may not exist if facts were never gathered, loaded from a fact cache, or populated by another task. Disabling `gather_facts` **does not clear existing facts**: if the environment uses a fact cache or holds data from an earlier play, some facts may still be accessible. When correctness depends on current host state, gather facts intentionally.

In a play with gathering disabled, you can invoke it manually:

```yaml
- name: Gather only required facts
  ansible.builtin.setup:
    gather_subset:
      - min
```

This example is a **task** that can be placed before tasks using facts. `gather_subset` requests a narrower set of information according to the module's capabilities and version. Beyond toggling `gather_facts`, keywords like `gather_subset`, `gather_timeout`, or fact configuration settings allow tuning when needed.

### 4.3. Facts Are Scoped Per Host

In a play processing multiple machines, facts are attached to each host individually. The same task may see different `ansible_facts['distribution']` values on `web01` and `web02`. Fact-based conditions ensure platform-specific modules run only where appropriate:

```yaml
- name: Install Nginx on Debian-family machines
  ansible.builtin.apt:
    name: nginx
    state: present
  when: ansible_facts['os_family'] == 'Debian'
```

This condition assumes facts were gathered or come from a reliable source. For heterogeneous host groups, explicitly handle other platforms so skipped tasks do not mislead operators into thinking configuration succeeded.

## 5. `become`: Login User vs. Execution Privilege

### 5.1. Two Identities to Distinguish

The **connection user** (e.g., `ansible_user: deployer`) is the account used to **log in**. The **become user** (e.g., `root`) is the account Ansible switches to in order to **execute tasks under that account's privileges** after connecting.

```yaml
- name: Manage system packages
  hosts: web
  become: true
  become_method: sudo
  become_user: root

  tasks:
    - name: Ensure Nginx package is installed
      ansible.builtin.apt:
        name: nginx
        state: present
```

Here, Ansible connects using the user declared in the inventory or corresponding config source, then requests `sudo` to run tasks requiring administrative privileges. `become: true` does not grant sudo rights by itself: the account must be authorized to escalate privileges on the target host and have credentials available if prompted.

Common places where these settings are configured:

| Location | Example | When to Use |
| --- | --- | --- |
| In play | `become: true` | Most tasks in the play require administrative privileges. |
| In task | `become: false` or `become: true` | Specific task differs from the play's default. |
| In inventory | `ansible_become: true`, `ansible_become_user: root` | Privilege escalation policy differs by host or group. |
| On CLI | `--become` / `-b` and `--ask-become-pass` / `-K` | Enable or supply escalation credentials for an authorized run. |

Variables like `ansible_become` or `ansible_become_user` can take higher precedence than playbook keywords; when behavior seems unexpected, inspect **variable precedence** and active configuration sources. Use CLI prompts for passwords when required rather than passing plaintext passwords with `-e` or hardcoding them in repositories. Use Ansible Vault or a secrets manager for automated credentials.

### 5.2. Task-Level Overrides

```yaml
- name: Tasks with different privileges
  hosts: web
  gather_facts: false
  become: true

  tasks:
    - name: Read identity as login user
      ansible.builtin.command: id -un
      become: false
      changed_when: false

    - name: Read execution user after sudo
      ansible.builtin.command: id -un
      changed_when: false
```

Assuming permissions are granted and no higher-precedence config variables override them, the first task runs as the connection user and the second runs as `root`. `changed_when: false` keeps read-only commands from reporting artificial changes; `command` does not automatically detect idempotency for arbitrary commands.

### 5.3. Cases Requiring Caution

- On Linux, operations such as editing `/etc`, installing packages, or starting services require root; others do not need privilege escalation.
- `gather_facts` can also be affected by the `become` context: avoid enabling `become` globally across hosts whose accounts lack required sudo permissions.
- `become` does not change the **target machine**. To run a task on a different host, look at `delegate_to` or connection plugins.
- Systems like Windows and network devices have their own account/privilege models; `become_method` must match the platform and connection plugin. `sudo` is just a common Linux/Unix example.

## 6. Execution Order: Play → Facts → `pre_tasks` → `roles` → `tasks` → `post_tasks`

### 6.1. Play-by-Play Overview

```mermaid
flowchart TD
    A["ansible-playbook loads playbook and inventory"]
    B["Play 1: select hosts, apply --limit"]
    C["gather_facts if enabled"]
    D["pre_tasks"]
    E["roles declared at play level"]
    F["tasks"]
    G["post_tasks"]
    H["Finish Play 1, proceed to Play 2"]
    I["Play 2: select hosts and set separate context"]
    J["PLAY RECAP after all plays finish"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J
```

The diagram illustrates the **main section ordering**, omitting handler flush points. Under normal execution, Ansible processes plays **in the order they appear in the playbook**: the next play starts only after the previous play completes its stages. If an earlier play fails on a host, Ansible may exclude that host from subsequent tasks; whether other hosts continue depends on the error, strategy, and settings like `any_errors_fatal` or `max_fail_percentage`.

Within a typical play:

1. **Host selection:** resolves `hosts` and `--limit`, splitting into batches if `serial` is set.
2. **Gather facts:** initial step of the play if `gather_facts: true`.
3. **`pre_tasks`:** checks or preparation tasks run before main roles.
4. **Play-level `roles`:** executes statically declared roles in list order, subject to conditions and Ansible's strategy.
5. **`tasks`:** regular tasks in declared order; `import_tasks`, `include_tasks`, `import_role`, and `include_role` follow their respective expansion and execution rules.
6. **`post_tasks`:** verification or wrap-up tasks after the main work.
7. **Proceed to next batch/play:** once due sections, including notified handlers, have been processed.

**Note on handlers:** They do not simply run once at the very end of the entire playbook. Ansible has handler flush points after `pre_tasks`, after `roles`/`tasks`, and after `post_tasks`; `ansible.builtin.meta: flush_handlers` can also trigger early execution. Each handler notified via `notify` by a `changed` task normally runs once per handler cycle on that host, even if notified by multiple tasks.

### 6.2. Task Order vs. Host Order

The default `linear` strategy typically coordinates **the same task** across hosts in the current batch before advancing to the next task. This **does not mean** tasks run sequentially across hosts one by one; hosts can be processed in parallel up to the `forks` limit.

Suppose a play has tasks A and B running on `web01` and `web02`:

```text
linear strategy, without serial:
  Task A: web01 and web02 (can run concurrently)
  Task B: web01 and web02 (after A finishes per scheduler)

serial: 1:
  Batch 1: web01 -> A -> B -> due handlers
  Batch 2: web02 -> A -> B -> due handlers
```

This illustration uses a fixed host order for clarity; in operations, do not rely on an immutable host order unless explicitly designed. `serial` controls hosts per batch (an integer or percentage); `forks` controls concurrent workers; `strategy` alters task distribution (for instance, `free` lets hosts advance through tasks at their own pace). The `order` keyword can adjust the order in which hosts enter a play, though it does not automatically imply strict serial execution.

**Watch out for `run_once` with `serial`:** in many cases, a task with `run_once: true` runs once **per batch**, rather than necessarily once for the entire playbook. If an action must happen only once overall, use explicit conditions or orchestration logic.

## 7. Complete Example: Configuring Web Hosts One at a Time, Then Verifying

The example below demonstrates a playbook with **two plays**. The first play installs and configures Nginx on the `web` group using `gather_facts: true`, `become: true`, and `serial: 1`; the second play checks the endpoint after the first play has processed its handlers.

Assume hosts run Debian/Ubuntu, the `deployer` account has SSH and sudo privileges, required Python is present for modules, and the control node has Ansible installed. The `192.0.2.x` addresses are documentation IPs, not live endpoints.

### 7.1. Inventory

**`inventory.ini`**

```ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12

[all:vars]
ansible_user=deployer
```

### 7.2. Two-Play Playbook

**`site.yml`**

```yaml
---
- name: Play 1 - Configure Nginx one web server at a time
  hosts: web
  gather_facts: true
  become: true
  become_method: sudo
  serial: 1

  pre_tasks:
    - name: Confirm host belongs to Debian family before installing
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] == 'Debian'
        fail_msg: "This example targets Debian or Ubuntu."

  tasks:
    - name: Ensure Nginx is present on target host
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Write health endpoint configuration for Nginx
      ansible.builtin.copy:
        dest: /etc/nginx/conf.d/ansible-health.conf
        content: |
          server {
              listen 8080;
              server_name _;
              location /health {
                  default_type text/plain;
                  return 200 "ready";
              }
          }
        owner: root
        group: root
        mode: "0644"
      notify: Reload Nginx

    - name: Ensure Nginx is running and enabled on boot
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

    - name: Verify Nginx configuration syntax before reload
      ansible.builtin.command: nginx -t
      changed_when: false

  post_tasks:
    - name: Report completion of host configuration
      ansible.builtin.debug:
        msg: "Processed tasks and due handlers on {{ inventory_hostname }}"

  handlers:
    - name: Reload Nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded

- name: Play 2 - Verify endpoint after configuration
  hosts: web
  gather_facts: false
  become: false

  tasks:
    - name: Call health endpoint on each web server
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        method: GET
        status_code: 200
```

The first play uses `ansible.builtin.apt`, so it applies only to systems using the APT package manager. For Red Hat, Windows, or other OSes, substitute appropriate modules and conditions. The second play uses `ansible.builtin.uri`, running on each target machine to call the service on **its own** `127.0.0.1`; therefore port 8080 does not need to be exposed to the control node. By default, the `uri` module requires compatible Python on the managed node.

### 7.3. Tracing the Execution Sequence

| Stage | `web01` in Batch 1 | `web02` in Batch 2 |
| --- | --- | --- |
| Select hosts for Play 1 | Matches `hosts: web` | Matches `hosts: web`, waiting for batch 2 |
| `gather_facts` | Gathers facts from machine | Waiting for batch 2 |
| `pre_tasks` | Verifies OS family | Waiting |
| `tasks` | Installs Nginx, writes config, starts service, runs `nginx -t` | Waiting |
| Handlers after `tasks` | If `copy` reported `changed`, reloads Nginx | Waiting |
| `post_tasks` | Prints host configuration completion message | Waiting |
| Batch 2 | Batch 1 complete | Runs the same steps |
| Play 2 | After Play 1 finishes on both hosts, checks HTTP | Checked in the same subsequent play |

Host ordering in the table is **illustrative**. In practice, the playbook processes hosts according to Ansible's resolved schedule; with `serial: 1`, only one host is in a Play 1 batch at a time. Since Play 2 does not set `serial`, both hosts can be checked concurrently.

On the first run when Nginx is absent, `apt` and `copy` may report `changed`. The `service` task ensures Nginx is started; `copy` notifies the `Reload Nginx` handler if file content or managed metadata changed. The `nginx -t` task sits at the **end of `tasks`, before the handler flush checkpoint**, catching syntax errors before a reload in the normal flow. Only after that checkpoint does `post_tasks` display its message. Note that a failing task can leave earlier changes applied on disk; Ansible does not automatically roll back all configuration.

On subsequent runs, if state already matches, package, copy, and service tasks typically return `ok`; when `copy` makes no change, the handler receives no new reload notification. This is the usual desired idempotent behavior, though it depends on the module and actual conditions. `PLAY RECAP` shows counts of `ok`, `changed`, `failed`, and `unreachable` per host.

### 7.4. Checking Scope Before Making Changes

```bash
# Host list for each play
ansible-playbook -i inventory.ini site.yml --list-hosts

# Statically listable tasks
ansible-playbook -i inventory.ini site.yml --list-tasks

# Check playbook syntax
ansible-playbook -i inventory.ini site.yml --syntax-check

# Preview changes on a single host, showing diff if module supports it
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff

# Execute for real once a suitable test environment is ready
ansible-playbook -i inventory.ini site.yml --limit web01
```

`--syntax-check` does not prove target hosts have permissions, Python, or required packages. `--check` simulates only for modules that support check mode; if task A simulates installing a package and task B relies on files actually created by that package, check mode may not reflect a real run. `--diff` can display configuration contents, so avoid exposing sensitive data in logs or set `diff: false` / `no_log: true` on sensitive tasks.

## 8. Execution Options Commonly Misunderstood

### 8.1. Task `when`, `tags`, and `notify`

- `when` is a condition on an individual task (or enclosing context) evaluated against host variables, skipping tasks that do not apply. It does not guarantee dependent resources exist if earlier tasks did not run.
- `tags` selects subsets of work via `--tags` or `--skip-tags`. Filtering tasks by tag can omit required preparation steps; review condition flows and dependencies when running partial playbooks.
- `notify` marks a handler only when a task **reports a change**; placing a handler in `handlers` does not make it run automatically. You can use `ansible.builtin.meta: flush_handlers` if changes must take effect before later tasks, while weighing the impact of an early reload/restart.

### 8.2. `roles` and `include`/`import` Variants

If a play declares:

```yaml
- name: Web hosts with a role before direct tasks
  hosts: web
  gather_facts: true
  roles:
    - role: company.nginx
  tasks:
    - name: Verify role completed
      ansible.builtin.debug:
        msg: "Passed play roles section"
```

Roles listed under `roles` execute before the regular `tasks` list. Conversely, `ansible.builtin.include_role` inside `tasks` is evaluated at the exact position the include task appears, following dynamic include rules; `import_role` expands statically and differs in parse timing and tag propagation. In practice, understand each import/include type to predict execution order, tags, and variable scope.

### 8.3. Redirecting Hosts or Task Execution Location

`hosts: web` selects the play's target hosts. With `delegate_to: localhost` on a task, Ansible can execute that task on the control node while keeping the task's variable context tied to the play host. `run_once` specifies that a task should not repeat for every host in a batch. Both mechanisms are common for load balancers or centralized API calls, but require careful design to avoid premature updates or unintended repetition under `serial`.

When new machines are provisioned mid-play, Ansible does not automatically add them to the active host set. You can use `ansible.builtin.meta: refresh_inventory` to reload inventory, yet only a **subsequent play** can select hosts from the refreshed source using its pattern; refreshing inventory does not expand the fixed host set of the current play.

## 9. Diagnosing Failures by Execution Stage

| Symptom | Stage to Check | How to Verify |
| --- | --- | --- |
| `skipping: no hosts matched` | `hosts`, groups, and `--limit` | `ansible-inventory --graph`, `--list-hosts`, selected inventory file |
| Host unreachable (`UNREACHABLE`) | Connection plugin, DNS/IP, port, account, key | `ansible_host`, `ansible_user`, SSH/WinRM, firewall, and network route |
| Failure right at `Gathering Facts` | Python/interpreter, privileges, or fact gathering | `ansible_python_interpreter`, `become`, platform, connection |
| `ansible_facts['os_family']` undefined | `gather_facts: false`, facts not collected | Enable gathering appropriately or call `setup` beforehand |
| `Missing sudo password` / `permission denied` | Privilege escalation | `become`, `become_method`, `ansible_become_user`, actual sudo permissions |
| Task on one host runs ahead of another | `serial`, `forks`, `strategy` | Inspect concurrency settings and batch order |
| Handler did not run | Task did not report `changed`, handler not notified, or host failed | Check task result, `notify` name, host state, and flush points |
| `post_tasks` fails even though config tasks ran | Generated configuration invalid or check condition wrong | Check `nginx -t`/app logs; fix errors and re-run with control |
| Play 2 skips a host | Host failed/unreachable earlier or outside pattern | Inspect recap, host pattern, and error-handling strategy |

Adding `-v` or `-vv` reveals more debugging details, though output may contain internal addresses or sensitive data. Do not casually turn on verbose logging for tasks handling secrets; use `no_log` where appropriate and share logs only after scrubbing.

## 10. Self-Check Exercises

**Question 1 — Selecting hosts.** Inventory has groups `web = {web01, web02}` and `db = {db01}`. Play A uses `hosts: web`, Play B uses `hosts: db`. If run with `--limit web01`, which hosts receive tasks in each play?

**Question 2 — Facts.** A play has `gather_facts: false`, and its first task reads `ansible_facts['distribution']`. What can happen? Write how to ensure that task has the required data.

**Question 3 — Privileges.** `ansible_user` is `deployer`, the play declares `become: true`, and one task sets `become: false`. Under which user does each task run if no higher-precedence variable overrides it? When would sudo fail?

**Question 4 — Order.** A play has `pre_tasks` P, role R, `tasks` A and B, and `post_tasks` Q. Task A reports `changed` and `notify`s handler H. At which stage will H be evaluated to run if no explicit `flush_handlers` is used?

**Question 5 — Concurrency.** With 4 hosts, `serial: 2`, and the default `linear` strategy, how are tasks A and B scheduled? Why can you not guarantee a specific host always finishes ahead of another in the same batch?

**Question 6 — Safe operation.** Write three commands to (a) inspect target hosts, (b) check syntax, and (c) preview with diff for `web01` only.

**Suggested Answers:** (1) Play A runs only on `web01`; Play B has no matching hosts. (2) It may fail because facts were not gathered; enable `gather_facts: true` or call `setup` beforehand rather than relying implicitly on cache. (3) The task inheriting `become` runs as `root` per configuration, while the task with `become: false` runs as `deployer`; sudo fails if the account lacks permission or required credentials. (4) H is notified when A changes state and is normally processed at the checkpoint after `roles`/`tasks`, before `post_tasks`; after `post_tasks` there is another checkpoint if new notifications occur. (5) Two batches of two hosts each; under `linear`, task A is coordinated across hosts in the batch before task B, with parallel execution possible. (6) `ansible-playbook -i inventory.ini site.yml --list-hosts`; `ansible-playbook -i inventory.ini site.yml --syntax-check`; `ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff`.

## References

- [Ansible — Playbooks introduction](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html)
- [Ansible — Playbook keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html)
- [Ansible — Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
- [Ansible — Understanding privilege escalation: become](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html)
- [Ansible — Controlling playbook execution: strategies and more](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)

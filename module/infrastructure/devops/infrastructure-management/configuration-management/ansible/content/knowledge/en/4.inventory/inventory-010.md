# Limiting Execution Scope with `--limit` and Verifying Hosts Before Execution

## 1. Why Must Scope Be Verified Before Running Ansible?

Ansible configures many machines using inventories, SSH or appropriate connection plugins, playbooks, and modules. Bulk execution is powerful, yet it also means a single command selecting the wrong hosts can modify dozens or hundreds of machines simultaneously. Therefore, operators must know **which hosts a playbook intends to run on** and **the actual remaining host set after filters are applied** before permitting changes.

In Ansible, three layers of information typically determine scope:

1. **Inventory** holds hosts, host groups, group relationships, and connection variables.
2. **`hosts:` in each play** specifies the hosts that play is allowed to target.
3. **The `--limit` (or `-l`) command-line option** further restricts the inventory hosts on which plays may execute.

For each play, this can be thought of as:

> **Selected hosts = hosts matching the play's `hosts:` ∩ hosts matching `--limit`**, based on the inventory loaded by Ansible at runtime.

If `--limit` is omitted, Ansible uses the scope determined by `hosts:`. `--limit` **never expands** a play to hosts that do not match `hosts:`. It is a host-set filter, not a security authorization mechanism: tasks calling APIs or using `delegate_to` can still affect resources outside the filtered host set.

This lesson belongs to the **Inventory** section of the Ansible module, focusing on operational scope control. The technique applies across configuration playbooks, role deployments, module execution, Jinja2 variables, and multi-machine management workflows; it is especially critical when sharing a playbook repository across dev, staging, and production.

## 2. Sample Inventory Used Throughout This Lesson

Suppose the operations team has three web servers and one database server in production. Machine `web01` is canary; machine `web03` is under maintenance. Create `inventory.ini`:

~~~ini
[web]
web01.example.internal ansible_host=192.0.2.11
web02.example.internal ansible_host=192.0.2.12
web03.example.internal ansible_host=192.0.2.13

[db]
db01.example.internal ansible_host=192.0.2.21

[production:children]
web
db

[canary]
web01.example.internal

[maintenance]
web03.example.internal

[web:vars]
ansible_user=deploy
ansible_ssh_private_key_file=~/.ssh/id_ed25519_ansible
~~~

This is sample data using the `192.0.2.0/24` documentation address range; replace host names, IPs, and key paths with actually provisioned values when practicing. Assume the control node already has appropriate connectivity, host key verification, and user SSH keys configured.

Group meanings:

| Group | Member hosts | Role |
|---|---|---|
| `web` | `web01`, `web02`, `web03` | Web application servers |
| `db` | `db01` | Database server |
| `production` | All members of `web` and `db` | Production set |
| `canary` | `web01` | Machine allowed to test changes first |
| `maintenance` | `web03` | Machine to temporarily exclude from rollouts |

In the actual inventory, machine names are `web01.example.internal`, etc., though the table uses shortened names for readability. The `production:children` group **contains child groups**; it does not create any additional machines. A host can appear in multiple groups simultaneously; for instance, `web01.example.internal` belongs to `web`, `production`, and `canary`.

To inspect before running a playbook:

~~~bash
ansible-inventory -i inventory.ini --graph
ansible-inventory -i inventory.ini --host web02.example.internal
~~~

`--graph` reveals group and host relationships. `--host` displays variables applied to a host, useful for checking `ansible_host`, `ansible_user`, or connection variables. Note that inventory output can contain sensitive data if variables are poorly managed; do not dump full output into public logs.

### Inventory Name and Connection Address Are Two Distinct Pieces of Information

With the line:

~~~ini
web02.example.internal ansible_host=192.0.2.12
~~~

`web02.example.internal` is the **inventory hostname** used in host patterns; `192.0.2.12` is the SSH address specified by `ansible_host`. Therefore, to select only this machine, use `--limit web02.example.internal`. Do not assume `--limit 192.0.2.12` will match the inventory alias just because that is the connection address.

## 3. How Does `--limit` Work Together with `hosts:`?

Consider the playbook `configure-web.yml`:

~~~yaml
---
- name: Inspect web machine scope
  hosts: web
  gather_facts: false
  tasks:
    - name: Display selected machine
      ansible.builtin.debug:
        msg: "Processing {{ inventory_hostname }}"
~~~

The play has `hosts: web`, so at most it selects only the three web machines in the sample inventory. Suppose you run:

~~~bash
ansible-playbook -i inventory.ini configure-web.yml \
  --limit web02.example.internal
~~~

Only `web02.example.internal` can enter this play's host list. If replaced with:

~~~bash
ansible-playbook -i inventory.ini configure-web.yml \
  --limit db
~~~

No hosts match because `db` does not intersect with `web`. **`--limit db` does not turn a play with `hosts: web` into a DB-configuring play**.

For a multi-play playbook, Ansible applies the limit filter to **each play**, because each play can declare a different `hosts:`:

~~~yaml
---
- name: Configure web
  hosts: web
  tasks:
    - name: Notify web
      ansible.builtin.debug:
        msg: "web: {{ inventory_hostname }}"

- name: Configure database
  hosts: db
  tasks:
    - name: Notify db
      ansible.builtin.debug:
        msg: "db: {{ inventory_hostname }}"
~~~

When running this playbook with `--limit web`, the second play has no hosts to process. With `--limit production`, both plays select their respective production hosts. Verify the host list **per play**, especially when a playbook spans multiple roles or groups.

## 4. Syntax for Selecting and Excluding Hosts

Ansible uses **host patterns** to express host sets. The following patterns use the inventory from section 2:

| Pattern in `--limit` | Hosts selected from inventory | Purpose |
|---|---|---|
| `web02.example.internal` | Only `web02` | Run on one specific host |
| `web` | `web01`, `web02`, `web03` | Run on the entire web group |
| `production` | Three web hosts and `db01` | Run across all of production |
| `web:db` | Three web hosts and `db01` | Union of two groups |
| `web:&production` | Three web hosts | Intersection of two groups |
| `web:!canary` | `web02`, `web03` | Exclude canary machine |
| `web:!maintenance` | `web01`, `web02` | Exclude machines under maintenance |
| `web:&production:!canary:!maintenance` | Only `web02` | Group intersection and multiple exclusions |
| `web01.example.internal:web02.example.internal` | `web01`, `web02` | Select two specific target hosts |

These are the **results of matching the pattern against the inventory**; a play's final host set still intersects with `hosts:` as explained above. Actual host execution order should not be inferred from table appearance order.

Key symbols:

- **`:`** between group/host names: set union (OR).
- **`:&`** before a group: set intersection (AND), keeping only hosts also in that group.
- **`:!`** before a group: excludes hosts belonging to that group (NOT).

Always enclose patterns in **single quotes**:

~~~bash
ansible-playbook -i inventory.ini configure-web.yml \
  --limit 'web:&production:!canary:!maintenance' \
  --list-hosts
~~~

This quoting lets the shell pass the literal string containing `!`, `&`, and `:` to Ansible, preventing the shell from interpreting special characters. In interactive Bash, `!` can also trigger history expansion if not quoted properly.

Some environments name groups by location or tier, such as `hanoi`, `production`, and `web`. Then `web:&production:&hanoi` selects machines belonging to all three groups. Group names can carry business meaning, yet the actual inventory data must back them up; patterns do not independently verify which environment a machine belongs to.

### Note on Wildcards and Broadly Matching Patterns

Ansible supports wildcards in host patterns—for example, `web*` can match host/group names starting with `web`. This is handy for exploration, but risks accidentally catching newly added inventory hosts. In production, prefer explicitly managed groups or exact host lists and **always run `--list-hosts`** with the exact pattern you plan to use.

Do not use vague patterns like `all` when intending a narrow change. `all` means every inventory host permitted by the play, not “every host approved for this rollout”.

## 5. Verifying Scope with `--list-hosts`

`--list-hosts` is the most important step to confirm which hosts Ansible **will select for each play**. It lists the host selection result without executing the tasks in the playbook.

~~~bash
ansible-playbook -i inventory.ini configure-web.yml \
  --limit 'web:&production:!canary:!maintenance' \
  --list-hosts
~~~

With the sample inventory, the list for the web play must contain only:

~~~text
web02.example.internal
~~~

Actual Ansible output also includes play names, host counts, and other formatting details. In real operations, do not merely verify that `web02` appears: confirm **no unexpected hosts are present** and **the host count matches the approved list**.

`--list-hosts` helps verify:

1. Was the **right inventory** read?
2. Are hosts truly members of the intended groups?
3. Does the `--limit` pattern exclude canary/maintenance as expected?
4. Does a multi-play playbook accidentally select DB or another group?
5. Do the host list and count match the change plan?

**Limitations of `--list-hosts`:** it only evaluates the host set; it does not prove SSH can connect, the user has `sudo` privileges, modules support check mode, tasks are idempotent, or side effects cannot occur outside the scope. Nor does it run roles/tasks to validate each change.

If the inventory comes from cloud or a CMDB, dynamic inventory may refresh between two runs. To avoid surprises, use the same inventory source and configuration values, and re-verify immediately before execution if the machine list can change.

### Testing Host Patterns with Ad Hoc Commands

For testing a host pattern independently of a playbook, you can run:

~~~bash
ansible -i inventory.ini \
  'web:&production:!canary:!maintenance' \
  --list-hosts
~~~

The ad hoc command shows which hosts match the pattern in the inventory. However, it **does not replace** checking `ansible-playbook ... --list-hosts`, because a playbook may use a different `hosts:` value than the pattern you tested.

## 6. Verifying Hosts After Selecting the Right Set

**Selecting the right hosts** and **connecting to those exact machines** are two separate verification steps. After `--list-hosts` matches the plan, verify connectivity and privileges on a small confirmed subset.

### 6.1. Verifying Connectivity via Ansible

~~~bash
ansible -i inventory.ini web \
  --limit web02.example.internal \
  -m ansible.builtin.ping
~~~

When successful, the module usually returns `pong`. `ansible.builtin.ping` does not send ICMP echo requests like the OS `ping` command; it tests connectivity and runs an Ansible module. This module typically requires a compatible Python environment on the managed node. Therefore, on failure, distinguish DNS/SSH errors, host key issues, user authentication, and Python on the target machine.

When testing simple command execution on a host without Python yet:

~~~bash
ansible -i inventory.ini web \
  --limit web02.example.internal \
  -m ansible.builtin.raw -a 'id -un'
~~~

`raw` can execute a command through the connection plugin without requiring Python on the host to run this module itself. Other modules may still require Python or specific dependencies.

If you suspect SSH is connecting to the wrong machine, verify the **SSH host key** against a fingerprint obtained from a trusted source; `--limit` and inventory names do not replace server identity verification. Do not disable host key checking just to make a playbook run past errors.

### 6.2. Checking Syntax and Previewing Changes

Suppose you have a real Nginx configuration playbook:

~~~yaml
---
- name: Ensure Nginx is present on web machines
  hosts: web
  become: true
  tasks:
    - name: Install Nginx package
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
~~~

The example assumes target machines run Ubuntu/Debian and the SSH account has appropriate `sudo` privileges.

Before applying changes, the operator can check in sequence:

~~~bash
# Check syntax (without running tasks)
ansible-playbook -i inventory.ini nginx.yml \
  --syntax-check

# Preview hosts selected for this run
ansible-playbook -i inventory.ini nginx.yml \
  --limit web02.example.internal \
  --list-hosts

# Dry-run part of the expected changes
ansible-playbook -i inventory.ini nginx.yml \
  --limit web02.example.internal \
  --check --diff
~~~

`--syntax-check` validates structure/syntax that can be evaluated at parse time; it does not guarantee every parameter or runtime condition on hosts is valid. `--check` simulates tasks on modules supporting check mode; `--diff` displays differences where modules support it. Some tasks do not produce accurate check results or have special behavior, so always check module documentation and playbook logic. Diff or verbose output can contain sensitive contents; protect logs, configure `no_log`, and safeguard secrets where applicable.

### 6.3. Expected Scope vs. Blast Radius

Even when `--list-hosts` reports only `web02`, a task in the play can still produce effects elsewhere:

~~~yaml
---
- name: Illustrate a task delegated to another machine
  hosts: web
  gather_facts: false
  tasks:
    - name: Run check command on controller
      ansible.builtin.command: hostname
      delegate_to: localhost
      changed_when: false
~~~

`--limit web02.example.internal` selects source host `web02` for the play, yet the `delegate_to: localhost` task runs on the controller. Similarly, a task driving cloud/Kubernetes via API can affect external resources based on passed parameters even when very few orchestrating hosts are selected. Thus, **`--limit` is a play host-selection guardrail, not an absolute boundary on all external effects**.

Before running sensitive changes, audit tasks for `delegate_to`, `local_action`, `connection: local`, API calls, external-resource modules, roles/handlers, and target names derived from Jinja2 variables. Selecting one source host does not mean tasks can modify only that machine.

## 7. Phased Rollout Workflow: Canary, Exclusion, and Expansion

Suppose the plan is to update Nginx on three web servers, while `web03` is under maintenance. You can proceed through these steps:

1. **Canary phase:** select only `web01`, verify the host, and run the change on that machine.
2. **Post-deployment check:** evaluate application health, logs, tests, and results against acceptance criteria.
3. **Expansion phase:** select the remaining production web machines, excluding the already-updated canary and maintenance machines.
4. **Monitor and wrap up:** reconcile succeeded/failed hosts, check service status, and handle deferred machines on their own schedule.

Verification and execution commands for the canary phase:

~~~bash
ansible-playbook -i inventory.ini nginx.yml \
  --limit canary --list-hosts

ansible-playbook -i inventory.ini nginx.yml \
  --limit canary --check --diff

ansible-playbook -i inventory.ini nginx.yml \
  --limit canary
~~~

Once canary results meet requirements, expand to the remaining set:

~~~bash
ansible-playbook -i inventory.ini nginx.yml \
  --limit 'web:&production:!canary:!maintenance' \
  --list-hosts

ansible-playbook -i inventory.ini nginx.yml \
  --limit 'web:&production:!canary:!maintenance' \
  --check --diff

ansible-playbook -i inventory.ini nginx.yml \
  --limit 'web:&production:!canary:!maintenance'
~~~

In the sample inventory, the second phase selects only `web02.example.internal`; `web03` requires a separate change window after maintenance finishes. Promotion criteria between phases should rely on test results and operational metrics, not merely on the playbook reporting `ok`.

### When Controlling Concurrent Host Count

`--limit` restricts **which hosts belong to the run**, without setting batch size itself. In a playbook with `serial: 1`, Ansible processes one host from the selected set at a time per batch:

~~~yaml
---
- name: Deploy web one machine at a time
  hosts: web
  serial: 1
  tasks:
    - name: Display machine in current batch
      ansible.builtin.debug:
        msg: "Processing {{ inventory_hostname }}"
~~~

`serial` controls **batching** within the selected host set; `--limit` controls **which machines are selected**. They complement each other. The actual number of hosts running concurrently is also influenced by execution strategies and settings like `forks`.

## 8. Common Errors When Using `--limit`

| Symptom | Possible cause | Check / remediation |
|---|---|---|
| `--list-hosts` outputs 0 hosts | Host missing from inventory, wrong group name, or `hosts:` does not intersect `--limit` | Inspect `ansible-inventory --graph`, play `hosts:`, and pattern |
| Specifying IP does not match host | Inventory uses an alias and `ansible_host` holds the IP | Pass the inventory hostname in `--limit` |
| Too many production hosts selected | Confused `web:production` (union) with `web:&production` (intersection) | Review syntax, run `--list-hosts` to confirm |
| Maintenance machine still in list | Host not added to `maintenance` group, or pattern missing `:!maintenance` | Check group membership and inventory freshness |
| CLI errors or ignores pattern | Shell interpreted `!`, `&`, and special characters | Enclose pattern in single quotes and echo the exact command |
| Host list is right yet ping fails | Connectivity, host key, account, privileges, or Python misconfigured | Test SSH directly, `ansible.builtin.ping`/`raw`, and inspect relevant logs |
| Host list is right yet a task affects another system | Task uses `delegate_to`, `local_action`, or API calls | Audit tasks and actual API/module targets |
| Host list changes between preflight and run | Dynamic inventory/CMDB/cloud changed | Re-verify immediately before running, record approved list |

The most common mistake is seeing a host “in the web group” and assuming it must be a production machine. Inventory groups are only reliable when the group-management source is kept accurate. Evaluate actual output by host names and counts, rather than relying solely on the pattern name.

## 9. Pre-Execution Checklist

For any rollout with a well-defined scope, follow this sequence:

- [ ] **Confirm environment:** correct `-i` source, correct playbook, right code/roles/collections versions, and configuration variables.
- [ ] **Confirm host set:** check groups with `ansible-inventory --graph` and hosts by inventory name.
- [ ] **List final scope:** run `ansible-playbook ... --limit 'PATTERN' --list-hosts` with the exact arguments used for execution.
- [ ] **Verify counts and list:** identify every host in canary, maintenance, and excluded groups.
- [ ] **Verify connectivity:** check SSH host keys, accounts, and run `ansible.builtin.ping` or the equivalent check for the managed node type.
- [ ] **Check syntax/impact:** use `--syntax-check`, `--check --diff` where modules support them; audit delegated tasks and API calls.
- [ ] **Roll out in phases:** execute canary first, evaluate application health, then expand.
- [ ] **Monitor results:** track `ok`, `changed`, `failed`, and `unreachable` hosts and handle any incomplete machines.

When this workflow is used in CI/CD, store the command and host-verification output alongside the change ticket (with sensitive info redacted). This gives operators and reviewers visibility into expected impact, especially when inventory is generated dynamically from cloud or an asset-management system.

## 10. Practice Exercise and Self-Check Questions

Still using the inventory from section 2 and a playbook with `hosts: web`:

1. If run with `--limit production`, which hosts fall within the play's execution scope? Why is `db01` not selected?
2. Write a pattern selecting only production web machines, excluding hosts in `canary` and `maintenance`. Which host remains?
3. Compare `--limit 'web:db'` with `--limit 'web:&db'` on the given inventory. Why do the results differ?
4. You need to inspect the host list of an entire multi-play playbook without running tasks. Which command is appropriate? What will this command not verify?
5. `--list-hosts` lists a single host, yet a task with `delegate_to: localhost` calls an API to create multiple VMs. Can you say all effects of the playbook are limited to one host?
6. Why cannot `serial: 1` replace `--limit` for the requirement “run only on the two approved hosts”?

**Suggested answers:**

1. Three hosts `web01`, `web02`, `web03`: even though `production` contains `db01`, the play only has `hosts: web`.
2. `web:&production:!canary:!maintenance`, leaving only `web02.example.internal`.
3. `web:db` is group union; `web:&db` is intersection and empty in this inventory. When used in a play with `hosts: web`, the final result also intersects with `hosts:`.
4. `ansible-playbook -i inventory.ini PLAYBOOK.yml --limit 'PATTERN' --list-hosts`. The command does not check SSH connectivity, permissions, real effects, or tasks with side effects.
5. No. `--limit` only filters the selected source hosts; tasks can execute on the controller or affect external resources via APIs.
6. `serial: 1` divides the selected hosts into single-machine batches; without limiting, every host matching `hosts:` will still be processed across batches.

**Operational habit to build:** After writing `--limit`, run `--list-hosts` to prove the actual host set matches the approved scope; then verify connectivity and inspect task effects before running changes.

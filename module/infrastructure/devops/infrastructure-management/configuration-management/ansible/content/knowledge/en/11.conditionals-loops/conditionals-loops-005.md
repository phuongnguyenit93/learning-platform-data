# Using `loop_control`, `loop_var`, and Display Labels

## Lesson Objectives

In Ansible, `loop` lets you perform the same operation across multiple items: creating accounts, checking services, handling port lists, or generating config files per application. When an item is a large dictionary, default output can become long and hard to read. When loops are nested or tasks are reused, the default variable name `item` easily causes collisions.

`loop_control` lets you **customize how Ansible manages and displays each loop iteration**. This lesson focuses on two core features: `loop_control.loop_var` to give the current element a clear name, and `loop_control.label` to shorten labels in output. You will also learn `index_var`, `extended`, `pause`, and how to combine them with `when`, `register`, and `include_tasks` during multi-host configuration automation.

After this lesson, you can:

- Explain the roles of `loop`, `item`, and `loop_control`, distinguishing their boundaries from parallelism across hosts.
- Set appropriate `label` values to easily spot failing hosts, services, or resources in logs.
- Rename `item` to a meaningful name using `loop_var` and avoid collisions in nested loops.
- Capture iteration indices with `index_var` and loop metadata via `extended: true`.
- Combine loops with `when`, `register`, `assert`, and controlled configuration tasks.

## 1. Default Behavior of `loop` and Why `loop_control` Is Needed

Suppose a web group's inventory contains a list of services. An Ansible task can use `loop`:

```yaml
---
- name: Try basic loop on controller
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars:
    services:
      - name: api
        port: 8080
        enabled: true
      - name: worker
        port: 9090
        enabled: false

  tasks:
    - name: Print each service configuration
      ansible.builtin.debug:
        msg: "Service {{ item.name }} uses port {{ item.port }}"
      loop: "{{ services }}"
```

When the task runs, Ansible sequentially assigns elements to the **default `item`** variable:

```text
Iteration 1: item = {name: api, port: 8080, enabled: true}
Iteration 2: item = {name: worker, port: 9090, enabled: false}
```

If a list item has dozens of attributes, output can print very long `item={...}` labels for each iteration. In reused code, `item` also fails to tell readers whether the element is a service, a host, or a port.

`loop_control` is placed **at the same indentation level as `loop` in the task**, not inside module parameters:

```yaml
- name: Print service name with short label
  ansible.builtin.debug:
    msg: "Port {{ item.port }}"
  loop: "{{ services }}"
  loop_control:
    label: "{{ item.name }}"
```

Now iteration labels appear concisely as `(item=api)` or `(item=worker)`, while the module still receives **the full `item` dictionary**.

Notable options:

| Option | Effect | Example |
| --- | --- | --- |
| `loop_var` | Renames the variable holding the current element | `loop_var: service` |
| `label` | Chooses the label text displayed per iteration | `label: "{{ service.name }}"` |
| `index_var` | Names a 0-based iteration index variable | `index_var: service_idx` |
| `extended` | Enables loop metadata via `ansible_loop` | `extended: true` |
| `extended_allitems` | Controls whether the full list is kept in metadata | `extended_allitems: false` |
| `pause` | Pauses between iterations in the task | `pause: 1` |

`loop_control` **does not change the list of hosts** selected by the playbook, and `label` does not transform the actual data. In multi-machine operations, host scope is still governed by inventory, `hosts:`, and `--limit`.

## 2. Shortening Logs with `loop_control.label`

Suppose real data includes deployment metadata:

```yaml
services:
  - name: api
    port: 8080
    enabled: true
    owner: platform
    tags: [staging, internal]
    health_path: /health
  - name: frontend
    port: 8081
    enabled: true
    owner: web
    tags: [staging, public]
    health_path: /
```

If a task uses `loop: "{{ services }}"` without specifying a label, output usually includes the dictionary representation, making logs verbose and hard to scan when there are hundreds of services.

Use `label` to show only an easily recognizable identifier field:

```yaml
- name: Verify data for each service
  ansible.builtin.assert:
    that:
      - item.name | length > 0
      - item.port | int >= 1
      - item.port | int <= 65535
  loop: "{{ services }}"
  loop_control:
    label: "{{ item.name }}"
```

Now, if a record has an invalid `port`, the label reveals **which service** failed. This is a major benefit when validating data before running `template`, `service`, or `package`.

### What Information Should a Label Contain?

With per-environment data, names may collide. A label can combine two values:

```yaml
loop_control:
  label: "{{ item.name }}:{{ item.port }}"
```

In multi-machine playbooks, Ansible already includes the **inventory hostname** in output; the label should identify the resource **inside that host** (service name, user, or file). There is no need to stuff the entire dictionary into the label.

Labels are evaluated in the iteration's context. If `item.name` does not exist, the label expression itself can make the task fail. Therefore ensure input schemas are valid, or provide a default only when business rules allow:

```yaml
loop_control:
  label: "{{ item.name | default('unnamed-service') }}"
```

**Security:** `loop_control.label` only changes how the loop label is displayed; it **does not hide** sensitive values in parameters, module results, verbose output, or `register` variables. When a task handles secrets, use Ansible Vault/secrets manager and consider `no_log: true` as appropriate, rather than treating a short label as a secret-hiding mechanism.

## 3. Renaming the Loop Variable with `loop_control.loop_var`

By default, the current element is named `item`. In simple tasks that is fine, but longer code is more readable when named explicitly as `service` or `user_account`.

```yaml
- name: Print service info
  ansible.builtin.debug:
    msg: "Service={{ service.name }}, port={{ service.port }}"
  loop: "{{ services }}"
  loop_control:
    loop_var: service
    label: "{{ service.name }}"
```

Two things must be updated together:

1. `loop_var: service` tells Ansible to create the element variable named **`service`** instead of `item` in this task's context.
2. Expressions in the module and `label` must reference `service.name` and `service.port`. Do not keep using `item.name` out of habit.

**Common mistake:**

```yaml
- name: WRONG example - calling item despite setting loop_var
  ansible.builtin.debug:
    msg: "{{ item.name }}"
  loop: "{{ services }}"
  loop_control:
    loop_var: service
```

When no other `item` variable exists in context, the task may fail with `'item' is undefined`. If an outer loop happens to define `item`, the task risks reading **the wrong element**. The proper fix is to use `{{ service.name }}`.

Choose variable names that reflect the data:

| List Being Looped | Suggested `loop_var` | Reference Style |
| --- | --- | --- |
| `services` | `service` | `service.name` |
| `users` | `user_account` | `user_account.username` |
| `paths` | `target_path` | `target_path` |
| `firewall_rules` | `firewall_rule` | `firewall_rule.port` |
| `instances` | `instance` | `instance.id` |

Ansible typically detects and errors when a loop variable collides with a variable already used in a nested loop; giving each level a unique variable name prevents this. `loop_var` does not create a variable that persists outside that loop's context.

## 4. Getting Sequence Numbers with `index_var`

When you need to number items, generate test filenames, or track iterations, use `index_var`. Values start at **0**:

```yaml
- name: Print sequence index of each service
  ansible.builtin.debug:
    msg: "Index={{ service_idx }}, display={{ service_idx + 1 }}, name={{ service.name }}"
  loop: "{{ services }}"
  loop_control:
    loop_var: service
    index_var: service_idx
    label: "{{ service_idx + 1 }}. {{ service.name }}"
```

With two services `api` and `frontend`:

| Iteration | `service_idx` | Displayed Number | `service.name` |
| --- | ---: | ---: | --- |
| First | 0 | 1 | `api` |
| Second | 1 | 2 | `frontend` |

If using the index to access another list, remember indexing starts at 0. If displaying a human-readable sequence number, adding 1 is intuitive.

When combining `loop_var` and `index_var`, the two variable names must be **different**, and must not overwrite existing configuration variables.

### Controlling What the Index Means

If you filter a list before looping:

```yaml
loop: "{{ services | selectattr('enabled', 'equalto', true) | list }}"
loop_control:
  loop_var: service
  index_var: service_idx
  label: "{{ service.name }}"
```

Then `service_idx` reflects the position **in the filtered list**, not the original position in `services`. When correlating with external systems, use stable resource IDs rather than indices that can shift.

## 5. Loop Metadata: `extended` and `ansible_loop`

`loop_control.extended: true` provides extra metadata in the `ansible_loop` variable. This is useful for identifying first/last items or total item count without manual calculation.

```yaml
- name: View extended loop status
  ansible.builtin.debug:
    msg: >-
      {{ service.name }}: iteration {{ ansible_loop.index }}/{{ ansible_loop.length }},
      first={{ ansible_loop.first }},
      last={{ ansible_loop.last }}
  loop: "{{ services }}"
  loop_control:
    loop_var: service
    label: "{{ service.name }}"
    extended: true
    extended_allitems: false
```

Commonly used attributes:

| `ansible_loop` Attribute | Meaning |
| --- | --- |
| `index` | 1-based position |
| `index0` | 0-based position |
| `revindex`, `revindex0` | Reverse index counting down to 1 / 0 |
| `first`, `last` | Booleans indicating first/last iteration |
| `length` | Total number of items in the loop list |
| `previtem`, `nextitem` | Previous/next item, if any |
| `allitems` | Reference to the entire list when enabled |

In the example, `extended_allitems: false` avoids attaching the full list into `ansible_loop`. This helps when looping over many large dictionaries, as callbacks/serialization can consume significant memory when `allitems` is referenced from each result. The `extended_allitems` option is only available in supported `ansible-core` versions; check your version before relying on it in older projects.

**Distinction:** `index_var` provides a single index variable named by you; `extended` creates a metadata dictionary with multiple fields. There is no need to enable `extended` just to get a 0-based index when `index_var` already suffices.

## 6. Pausing Between Iterations with `loop_control.pause`

When a single task calls an API or performs lightweight operations across a resource list, you may want spacing between iterations on **one host**:

```yaml
- name: Read each service name with a pause
  ansible.builtin.debug:
    msg: "Review {{ service.name }}"
  loop: "{{ services }}"
  loop_control:
    loop_var: service
    label: "{{ service.name }}"
    pause: 1
```

`pause: 1` pauses for roughly one second between loop iterations within the task. It is not a global rate-limiting tool across a multi-controller system or across multiple hosts executing concurrently.

| Goal | Appropriate Mechanism |
| --- | --- |
| Short output label | `loop_control.label` |
| Rename current item | `loop_control.loop_var` |
| Pause between items in a task | `loop_control.pause` |
| Limit concurrent Ansible workers | `--forks`/`forks` |
| Limit task concurrency in playbook | `throttle` |
| Run in host batches | `serial` |
| Limit actual target hosts selected | `--limit` |

For APIs with system-wide rate limits, adding `pause` alone is insufficient if multiple hosts/runners still call the API simultaneously. You also need to account for connection limits, quotas, retry mechanisms, and batching.

## 7. Nested Loops and `item` Collisions

Practical problem: each service has multiple endpoints or ports to check. To run a sequence of tasks for each service, you can use `ansible.builtin.include_tasks` with an outer loop and another `loop` inside the included file.

**Why not use `item` for both?** If both outer and inner loops use `item`, one loop's variable can overwrite the other's. Ansible may raise a loop variable collision error. Assign distinct names such as `service` for the outer loop and `endpoint` for the inner loop.

Illustrative layout:

```text
ansible-loop-lab/
├── inventory.ini
├── main.yml
└── check-endpoints.yml
```

Contents of `inventory.ini` for local testing:

```ini
[lab]
localhost ansible_connection=local
```

Contents of `main.yml`:

```yaml
---
- name: Iterate over each service then each endpoint
  hosts: lab
  gather_facts: false

  vars:
    services:
      - name: api
        endpoints:
          - /health
          - /ready
      - name: frontend
        endpoints:
          - /
          - /assets

  tasks:
    - name: Process endpoints of each service
      ansible.builtin.include_tasks: check-endpoints.yml
      loop: "{{ services }}"
      loop_control:
        loop_var: service
        label: "{{ service.name }}"
```

Contents of `check-endpoints.yml`:

```yaml
---
- name: Display endpoint to check
  ansible.builtin.debug:
    msg: "Service {{ service.name }} -> endpoint {{ endpoint }}"
  loop: "{{ service.endpoints }}"
  loop_control:
    loop_var: endpoint
    label: "{{ service.name }}{{ endpoint }}"
```

Run:

```bash
ansible-playbook -i inventory.ini main.yml --syntax-check
ansible-playbook -i inventory.ini main.yml
```

Expected logical output is 4 combinations:

```text
api -> /health
api -> /ready
frontend -> /
frontend -> /assets
```

During each iteration, `service` from the outer loop remains accessible inside the included task file; `endpoint` represents the current item of the inner loop. This keeps code clear even when tasks must use data from both levels simultaneously.

**Note:** `include_tasks` is a dynamic task-loading mechanism, not an HTTP request module. The example above only prints info. To actually probe endpoints, choose a module suited to the execution host and network policy, add conditions/timeouts, and avoid placing credentials in output.

### When Is `include_tasks` Unnecessary?

If you only need all combinations of two lists in **a single task**, you can use the Jinja2 `product` filter:

```yaml
- name: Print environment and component pairs
  ansible.builtin.debug:
    msg: "{{ pair[0] }} / {{ pair[1] }}"
  loop: "{{ ['staging', 'production'] | product(['api', 'frontend']) | list }}"
  loop_control:
    loop_var: pair
    label: "{{ pair[0] }}:{{ pair[1] }}"
```

The `product` filter computes the Cartesian product: 2 environments × 2 components yields 4 pairs. However, when each outer element needs to execute **multiple tasks**, the `include_tasks` pattern is usually easier to manage and maintain.

## 8. Combining `loop_control` with `when` Conditions

A task can process only enabled services. Once `loop_var` is defined, the condition must reference that exact variable:

```yaml
- name: Show only enabled services
  ansible.builtin.debug:
    msg: "Enabled {{ service.name }} on port {{ service.port }}"
  loop: "{{ services }}"
  loop_control:
    loop_var: service
    label: "{{ service.name }}"
  when: service.enabled
```

Ansible checks `when` **for each item** of the loop. Services with `enabled: false` are marked **skipped** rather than removed from the initial loop list. Consequently, logs may display skipped iterations.

To avoid generating loop iterations for disabled services altogether, you can filter **beforehand**:

```yaml
- name: Loop only over enabled services
  ansible.builtin.debug:
    msg: "Enabled {{ service.name }}"
  loop: "{{ services | selectattr('enabled', 'equalto', true) | list }}"
  loop_control:
    loop_var: service
    label: "{{ service.name }}"
```

Comparing the two approaches:

| Approach | Iterates over `enabled: false` items? | Produces skipped results? |
| --- | --- | --- |
| `loop: services` + `when: service.enabled` | Checks condition on each item | Usually yes |
| `loop: services \| selectattr(...) \| list` | Excludes disabled items from loop | No, because items were pre-filtered |

Keep YAML booleans properly typed, e.g., `enabled: false` without quotes. The string `"false"` is not equivalent to boolean `false` when expressions rely on truthiness. For data coming from dynamic inventories or APIs, use an `assert` task to check types before evaluating conditions that govern configuration scope.

## 9. `register`, Loop Results, and Display Labels

When using `register` on a task with `loop`, Ansible stores per-iteration results in the `results` attribute of the registered variable. `loop_control.label` aids output readability but does not replace original data in the results.

```yaml
- name: Record service check results
  ansible.builtin.debug:
    msg: "Name={{ service.name }}, port={{ service.port }}"
  loop: "{{ services }}"
  loop_control:
    loop_var: service
    label: "{{ service.name }}"
  register: service_report

- name: Count processed loop iterations
  ansible.builtin.debug:
    msg: "Total results: {{ service_report.results | length }}"
```

On a 3-element list, `service_report.results | length` is 3. When a task has `when`, `results` can also include **skipped** results; do not treat the item count in `results` as the count of successful changes without checking each item's status.

With `loop_var: service`, each result typically stores the item info under the renamed key along with `ansible_loop_var` metadata. If another component needs to know the loop variable name without hardcoding it, you can consult the `ansible_loop_var` magic variable where supported by Ansible; for straightforward tasks, explicit naming remains easier to follow.

### Why Doesn't `label` Protect Sensitive Data?

Suppose each item has a `password` field. Changing the label to the username **does not prevent** the module or registered result from exposing the remaining fields. To handle secrets:

- Do not store plaintext passwords/tokens in inventory or variable files committed to Git.
- Use Ansible Vault or a secrets manager per policy.
- Use `no_log: true` on tasks handling secrets where appropriate; evaluate all log paths, debug output, and system access controls.
- Print only non-sensitive fields with `debug`.

Securing logs is a separate concern from improving log readability. `label` serves **observability and troubleshooting**, not security.

## 10. Complete Playbook: Testing `loop_var`, `label`, and `index_var` on `localhost`

The exercise below uses only `debug` and `assert` on **localhost**, making no network connections or remote machine changes. Save as `loop-control-lab.yml`:

```yaml
---
- name: Practice loop_control on localhost
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars:
    services:
      - name: api
        port: 8080
        enabled: true
      - name: worker
        port: 9090
        enabled: false
      - name: frontend
        port: 8081
        enabled: true

  tasks:
    - name: Validate each service record
      ansible.builtin.assert:
        that:
          - service.name is defined
          - service.port is defined
          - service.enabled is boolean
          - service.port | int >= 1
          - service.port | int <= 65535
      loop: "{{ services }}"
      loop_control:
        loop_var: service
        label: "{{ service.name }}"

    - name: Process enabled services
      ansible.builtin.debug:
        msg: >-
          #{{ service_index + 1 }} {{ service.name }}
          listens on {{ service.port }}
      loop: "{{ services }}"
      loop_control:
        loop_var: service
        index_var: service_index
        label: "{{ service.name }}"
      when: service.enabled
      register: service_report

    - name: View count of stored results
      ansible.builtin.debug:
        msg: "Registered {{ service_report.results | length }} loop results"

    - name: Confirm skipped iteration is still in results
      ansible.builtin.assert:
        that:
          - service_report.results | length == 3
          - (service_report.results | selectattr('skipped', 'defined') | list | length) == 1
        success_msg: Confirmed loop and skipped results accurately

    - name: Loop only over enabled services using filter
      ansible.builtin.debug:
        msg: "Active {{ service.name }}"
      loop: "{{ services | selectattr('enabled', 'equalto', true) | list }}"
      loop_control:
        loop_var: service
        label: "{{ service.name }}"
        extended: true
        extended_allitems: false
```

Run:

```bash
ansible-playbook loop-control-lab.yml --syntax-check
ansible-playbook loop-control-lab.yml
```

Observe the expected outcomes:

- The schema validation task runs 3 iterations, with labels displaying only `api`, `worker`, `frontend`.
- The `Process enabled services` task runs 2 iterations and skips 1 (`worker`); indexing is based on the **original list**, so `frontend` receives `service_index = 2`.
- `service_report.results` has 3 entries including the skipped one; the `assert` task verifies this.
- The final task loops only over the two enabled services because the list was pre-filtered. `ansible_loop` metadata is generated, though output prints only the service name.

In project code, replace `debug` with appropriate modules and operate only on verified hosts. Passing `--syntax-check` does not mean real data or host inventories are valid.

## 11. Common Mistakes and Troubleshooting

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `'item' is undefined` | Declared `loop_var: service` yet task still uses `item` | Change all references in task and label to `service` |
| Ansible reports collision on nested loop | Two loops both use `item` or the same `loop_var` name | Give distinct names like `service` and `endpoint` |
| Display label fails due to missing attribute | `label: "{{ service.name }}"` when record lacks `name` | Validate schema or use an intentional default |
| Sensitive data still visible in logs | Assuming `label` masks output | Use Vault/secrets manager and `no_log` appropriately, avoid debugging secrets |
| Index unexpectedly starts at 0 | `index_var` is a 0-based index | Add 1 when displaying for human readers |
| `ansible_loop` undefined | Forgot to enable `extended: true` | Enable extended if metadata is needed |
| Set `extended_allitems: false` yet still accessing `ansible_loop.allitems` | Disabled putting full list into metadata | Do not reference `allitems`, or change design if truly needed |
| `loop` reports needing a list | Passed dictionary or non-list lookup result | Use `dict2items` for dictionaries, `query` or `wantlist=True` for lookups |
| Output contains many skipped lines | `when` evaluated per item | Pre-filter the list if you do not want those items in the loop |
| `register.results` longer than actually run iterations | Results include skipped iterations | Check `skipped`/`failed` attributes on each result |
| Added `pause` yet API still hits rate limits | Multiple hosts or controllers running concurrently | Combine system-wide limits, `throttle`/`serial`, and suitable retries |
| Configured wrong machine despite right label | Label does not determine selected hosts | Verify inventory, `--list-hosts`, `--limit`, and connections |

Your troubleshooting chain should flow from **input data type → current item value → `loop_var` name → `when` condition → `label` → `register` results**. Test on `localhost` with read-only modules before moving to state-changing tasks.

## 12. Extended Practice

1. In `loop-control-lab.yml`, change `loop_var: service` to `loop_var: app_service` and update references. Explain why changing only the `loop_var` key without updating the task body fails.
2. Change the label to `{{ service_index + 1 }}. {{ service.name }}` and observe `frontend`'s index when `worker` is skipped. Compare this with pre-filtering the list before looping.
3. Enable `extended: true` and print `ansible_loop.index`, `ansible_loop.length`, `ansible_loop.first`, and `ansible_loop.last` to detect first/last iterations.
4. Create `main.yml` and `check-endpoints.yml` as shown in Section 7; verify output shows 4 service/endpoint pairs with no `item` collision.
5. Add a service missing `name`; observe why direct access in `label` can fail. Propose using `assert` to catch invalid data beforehand.
6. Create an example user list with `username` and a mock sensitive `password` field. Using lab data only, set `label` to the username, then explain why `label` is insufficient for security and when `no_log` is needed.
7. For 20 hosts behind a bastion, explain why `loop_control.pause` cannot replace `--forks`, `serial`, or `throttle` when concurrency control is required.

**Completion criteria:** You can choose helpful log labels, assign explicit loop variable names, avoid collisions in nested loops, explain loop indices/metadata, distinguish skipped items from pre-filtered items, and apply logging, host, and access controls before running configuration-changing tasks.

## References

- [Ansible — Loops](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_loops.html): `loop`, `loop_control.label`, `loop_var`, `index_var`, `pause`, and `extended`.
- [Ansible — Conditionals](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_conditionals.html): `when` in tasks and loops.
- [Ansible — Reusing tasks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse.html): `include_tasks` and organizing reusable tasks.
- [Ansible — Strategies and execution](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html): `forks`, `serial`, `throttle` across multiple hosts.
- [Ansible — Protecting sensitive data with Vault](https://docs.ansible.com/ansible/latest/vault_guide/index.html): protecting secret data, distinct from shortening display labels.

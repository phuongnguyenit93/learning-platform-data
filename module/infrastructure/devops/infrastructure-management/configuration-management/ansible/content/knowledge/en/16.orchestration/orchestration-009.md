# Adding Hosts at Runtime with add_host or Creating Groups with group_by

## Lesson Objectives

In infrastructure operations, the set of machines to manage is sometimes determined only after a playbook starts running. For example, one play might call an API to provision virtual machines, receive the addresses of newly created instances, and then need to configure them within the same run. In another scenario, a playbook gathers facts from existing machines and wants to group them by operating system, version, or role so subsequent plays apply appropriate configurations.

Ansible provides two `ansible.builtin` modules for these two needs:

- **`ansible.builtin.add_host`** adds a host and can attach it to one or more groups in the in-memory inventory of the current `ansible-playbook` run.
- **`ansible.builtin.group_by`** creates groups in the active inventory based on variables of the current host, typically gathered facts.

Both modify the inventory structure **in memory for the current run**; they do not write static inventory files to disk and do not replace dynamic inventory plugins. This lesson focuses on adding hosts or grouping them so subsequent plays can target the right set of machines.

After this lesson, you can:

- Distinguish adding new hosts with `add_host` from grouping existing hosts with `group_by`.
- Specify aliases, connection addresses, ports, users, and host variables when adding machines to the in-memory inventory.
- Target dynamic groups in subsequent plays and understand why the current play's host list cannot be changed mid-play.
- Group machines by facts and create nested groups with `parents`.
- Recognize important limitations involving `--limit`, `hostvars`, `groups`, play ordering, and dynamic input data.
- Design validated examples that avoid adding incorrect hosts or targeting wrong machines during automation.

## 1. In-memory inventory for a single run

Inventory provides Ansible with the list of hosts, groups, and associated variables. Inventory can come from INI/YAML files, multiple combined sources, or plugins querying platforms such as cloud providers/CMDBs.

When a playbook runs, Ansible loads the initial inventory and maintains an in-memory inventory. The two modules in this lesson can augment that active inventory:

```text
Initial inventory
(file / plugin / multiple sources)
          |
          v
ansible-playbook loads hosts, groups, variables
          |
          +-----------------------------+
          |                             |
          v                             v
    add_host                         group_by
    adds new host                    groups existing hosts
    and optional groups              into groups by key
          |                             |
          +-------------+---------------+
                        |
                        v
            Updated in-memory inventory
                        |
                        v
             Subsequent plays target new groups/hosts
```

| Component | Description |
| --- | --- |
| Host | A machine or endpoint managed by Ansible, with an inventory name and connection variables |
| Group | A named set of hosts for selecting targets together |
| Host variables | Variables bound to individual hosts, e.g., `ansible_host`, `ansible_port`, `ansible_user` |
| Dynamic group | A group created at runtime via `group_by` or added alongside a host via `add_host` |
| In-memory inventory | The host/group structure existing inside the current `ansible-playbook` process |

The key point is **play order**. A play's host list is determined when the play starts. If a task inside a play adds a host or group, that play does not automatically expand to re-run prior tasks on the new host. A subsequent play is required to target the newly created group.

Both `add_host` and `group_by` are built into `ansible-core`; no external collections are required.

## 2. Distinguishing add_host and group_by

The two modules serve different purposes:

| Criterion | `ansible.builtin.add_host` | `ansible.builtin.group_by` |
| --- | --- | --- |
| Primary target | Hosts not yet in or needing addition to current inventory | Hosts already belonging to the running play |
| Purpose | Adds a host, optionally assigns groups and variables | Creates groups based on each host's variables |
| Typical inputs | Hostname, IP, port, user, API/cloud data | Facts such as OS family, distribution, architecture, role |
| Creates new hosts? | Yes | No |
| Creates groups? | Can add the host to specified groups | Creates groups from `key` |
| Affects remote machines? | Does not provision machines; only adds host entries to inventory | Does not alter machines; only updates group membership |
| Where does data live? | In-memory inventory of the current run | In-memory inventory of the current run |
| Usable in subsequent plays? | Yes | Yes |

Short examples:

```yaml
# Add a newly provisioned machine
- name: Đưa host mới vào group app_new
  ansible.builtin.add_host:
    name: app-2026-01
    groups: app_new
    ansible_host: 192.0.2.31
    ansible_user: deploy

# Group existing hosts by OS family
- name: Gom host theo OS
  ansible.builtin.group_by:
    key: "os_{{ ansible_facts['os_family'] | lower }}"
```

The address `192.0.2.31` in the example is a documentation-range address, not a real machine. `add_host` does not call cloud APIs to create instances; it only records hosts created by a prior provisioning step. Similarly, `group_by` does not gather facts in place of `gather_facts`; if the key relies on facts, ensure facts already exist.

## 3. Adding hosts with ansible.builtin.add_host

Basic syntax:

```yaml
- name: Thêm host vào inventory trong bộ nhớ
  ansible.builtin.add_host:
    name: app-01
    groups:
      - app_new
      - linux_targets
    ansible_host: 192.0.2.31
    ansible_user: deploy
    ansible_port: 22
    app_environment: staging
```

Common parameters:

| Parameter | Meaning |
| --- | --- |
| `name` | Hostname/alias added to inventory; required |
| `groups` | List of groups to attach the host to |
| `ansible_host` | Actual connection address or endpoint name |
| `ansible_port` | Connection port if different from default |
| `ansible_user` | Connection user |
| Other variables | Can be passed along with the host for use in later plays |

`name` defines the host name inside Ansible, while `ansible_host` specifies the connection address. The two can differ: the alias might be `new-web-01`, while the actual address is an IP or DNS name returned by a provisioning system.

Example adding a machine via bastion/tunnel:

```yaml
- name: Thêm host với alias và endpoint quản trị
  ansible.builtin.add_host:
    name: private-web-01
    groups: web_new
    ansible_host: 10.20.1.15
    ansible_port: 2222
    ansible_user: deploy
```

This example only works once the connection path and credentials are prepared. Do not place plaintext private keys, passwords, or tokens inside logged variable parameters; use proper credential/secret mechanisms such as Ansible Vault or a secret manager.

### Adding multiple hosts with a loop

Suppose an earlier task received a list of instances from a provisioning system:

```yaml
new_instances:
  - name: app-new-01
    address: 192.0.2.41
    port: 22
    environment: staging
  - name: app-new-02
    address: 192.0.2.42
    port: 2222
    environment: staging
```

Each host can be added:

```yaml
- name: Đưa các instance mới vào inventory
  ansible.builtin.add_host:
    name: "{{ instance.name }}"
    groups:
      - app_new
      - "{{ instance.environment }}"
    ansible_host: "{{ instance.address }}"
    ansible_port: "{{ instance.port | int }}"
    ansible_user: deploy
  loop: "{{ new_instances }}"
  loop_control:
    loop_var: instance
    label: "{{ instance.name }}"
```

Here `loop_var: instance` avoids the generic `item` name, and `label` keeps output concise and easy to trace per instance. Before calling `add_host`, validate the schema: `name`, `address`, `port`, and `environment` must exist and have valid types/values.

The module only adds hosts to the in-memory inventory. The playbook does not create VMs, assign IPs, or confirm that SSH endpoints are reachable. Those responsibilities belong to provisioning steps, cloud status checks, and connectivity verification.

## 4. Subsequent plays targeting newly added hosts

A host added in the current play can be selected in a **subsequent play**. Complete example:

```yaml
---
- name: Chuẩn bị danh sách instance lab
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  tasks:
    - name: Thêm hai host lab vào inventory trong bộ nhớ
      ansible.builtin.add_host:
        name: "{{ instance.name }}"
        groups: lab_dynamic
        ansible_connection: ansible.builtin.local
        lab_role: "{{ instance.role }}"
      loop:
        - name: lab-app-01
          role: api
        - name: lab-app-02
          role: worker
      loop_control:
        loop_var: instance
        label: "{{ instance.name }}"

- name: Xử lý các host vừa thêm
  hosts: lab_dynamic
  gather_facts: false

  tasks:
    - name: Xác nhận host và biến gắn kèm
      ansible.builtin.debug:
        msg:
          - "inventory_hostname={{ inventory_hostname }}"
          - "lab_role={{ lab_role }}"
```

The first play runs on `localhost` and only modifies the in-memory inventory. The second play selects the newly created `lab_dynamic` group. In the lab, all aliases use local connections to avoid requiring real SSH machines; they are not two independent machines.

In real environments, replace `ansible_connection: ansible.builtin.local` with valid connection details supplied by inventory/provisioning and verify connectivity before making configuration changes.

### Why not add and process immediately in the same play?

Suppose a play has `hosts: localhost`. After running `add_host`, that play's target host set remains `localhost`. Later tasks in the same play do not automatically switch to running on the new hosts simply because the inventory was updated.

A clearer structure is usually:

1. Play 1: call provisioning APIs or identify hosts and add them with `add_host`.
2. Play 2: target the newly created group in `hosts:`.
3. Play 3 (if needed): verify/register hosts after configuration or place results into another group.

Do not try to mutate `hosts:` via variables while a play is already executing. `hosts:` determines targets when the play begins.

## 5. Important limitation of --limit

`--limit` on the command line filters which hosts are allowed to participate in the run. Hosts added with `add_host` **do not bypass this limit**. Therefore, if you invoke a playbook with a limit containing only an initial group that excludes the new hosts, later plays may not run on those newly added hosts.

Example run:

```bash
ansible-playbook -i inventory.ini provision-and-configure.yml --limit existing_hosts
```

If the playbook adds hosts to group `new_targets`, the `existing_hosts` limit does not automatically expand to include `new_targets`. To process the new hosts, the limit must include those new aliases/groups per operational policy and be tested beforehand.

| Situation | Outcome to understand |
| --- | --- |
| No `--limit` used | Subsequent plays can target new in-memory groups |
| Limit contains only old groups | New hosts do not bypass the limit |
| Limit includes new host names/groups | Eligible hosts can be selected per the limit |
| New hosts still referenced via `hostvars` or delegation | Host data may still be accessible even when not selected as play targets |

Do not fall back on `--limit all` out of habit to dodge the issue. Define deployment scope explicitly. In production pipelines, you can generate an inventory outside the playbook or produce a reviewed inventory artifact, then invoke a separate run with the approved host limit.

## 6. Grouping hosts with ansible.builtin.group_by

`group_by` creates groups from data on the **current host**. A common use case is grouping by operating system after gathering facts, then selecting matching configurations in subsequent plays.

```yaml
---
- name: Thu thập facts và phân nhóm theo OS family
  hosts: linux
  gather_facts: true

  tasks:
    - name: Tạo group từ OS family
      ansible.builtin.group_by:
        key: "os_{{ ansible_facts['os_family'] | lower }}"

- name: Cấu hình host Debian
  hosts: os_debian
  gather_facts: false
  tasks:
    - name: Xác nhận nhóm Debian
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} thuộc Debian family"

- name: Cấu hình host RedHat
  hosts: os_redhat
  gather_facts: false
  tasks:
    - name: Xác nhận nhóm RedHat
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} thuộc RedHat family"
```

This example assumes the `linux` group only contains hosts with the `os_family` fact. `group_by` runs once per host in the play, reads that host's value, and places the host into the corresponding group. The new groups are used in subsequent plays of the same run.

### Creating groups from multiple facts

You can combine multiple facts for finer classification:

```yaml
- name: Phân nhóm theo OS và kiến trúc
  ansible.builtin.group_by:
    key: "platform_{{ ansible_facts['os_family'] | lower }}_{{ ansible_facts['architecture'] }}"
```

This creates groups like `platform_debian_x86_64` or `platform_redhat_aarch64`, depending on each host's actual facts.

Only reference fact fields known to exist; if a play sets `gather_facts: false` without a valid fact cache, expressions can become undefined. You can add an `assert` task before `group_by` or ensure fact gathering runs in the play.

### Nested groups with parents

The `parents` parameter places a dynamic group underneath one or more parent groups:

```yaml
- name: Phân nhóm OS theo version và kiến trúc
  ansible.builtin.group_by:
    key: "el{{ ansible_facts['distribution_major_version'] }}_{{ ansible_facts['architecture'] }}"
    parents:
      - "enterprise_linux"
```

The host joins both the group created from `key` and the `enterprise_linux` parent group in the group hierarchy. Subsequent plays can select the parent group to manage all enterprise Linux hosts, or the child group for more specific configuration.

Note: using the `el` prefix only makes sense when target hosts are already restricted to matching systems; do not apply it across arbitrary OS families. Name groups accurately to reflect reality and avoid misleading group names.

Group names are generated from the `key` string. Per the module documentation, spaces in group names are converted to hyphens; it is best to construct keys containing only letters, digits, underscores, or hyphens so names remain predictable and easy to use in host patterns.

## 7. When to use add_host vs. group_by?

Use `add_host` when you have **a new machine** or new alias that must appear in the current run's inventory—for example, provisioning a VM via cloud APIs, receiving an IP from a provisioning workflow, or creating temporary targets from an orchestration step's output.

Use `group_by` when hosts **are already selected in the current play** and you want to group them by facts/host variables—for example, separating Debian/RedHat, splitting by architecture, declared environment, or discovered capabilities.

| Requirement | Choice |
| --- | --- |
| Newly created VM needs immediate configuration | `add_host` |
| Assign new hosts to groups by role | `add_host` with `groups` |
| Group hosts with gathered facts by OS | `group_by` |
| Split hosts by architecture | `group_by` |
| Create subgroups by distribution major version | `group_by` with a composite key |
| Persist inventory so future runs see hosts | Inventory files/plugins/CMDB/cloud dynamic inventory, not these two modules |
| Provision actual machines or assign IPs | Provisioning tools/cloud APIs; then `add_host` can follow |

The two modules can work together: one play adds newly provisioned hosts to a general group, a second play connects and gathers facts, and a subsequent task/play uses `group_by` to classify those hosts. This multi-stage workflow fits well when provisioning systems return only initial connection metadata.

## 8. Combining add_host with API response data

The following illustrative example assumes an API-calling task returned a list of new machines in `provision_result.json.instances`. Actual endpoints, tokens, and schemas depend on your cloud/CMDB; the `uri` module here simply demonstrates passing results into inventory.

```yaml
---
- name: Lấy danh sách instance đã cấp phát
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  tasks:
    - name: Gọi API của hệ thống cấp phát
      ansible.builtin.uri:
        url: https://provisioner.example.net/api/v1/instances
        method: GET
        return_content: true
        status_code: 200
      register: provision_result
      no_log: true

    - name: Xác nhận dữ liệu trước khi thêm host
      ansible.builtin.assert:
        that:
          - provision_result.json.instances is sequence
          - provision_result.json.instances | length > 0

    - name: Thêm instance vào inventory trong bộ nhớ
      ansible.builtin.add_host:
        name: "{{ instance.inventory_name }}"
        groups:
          - provisioned
          - "env_{{ instance.environment }}"
        ansible_host: "{{ instance.address }}"
        ansible_user: "{{ instance.ssh_user | default('deploy') }}"
        provision_id: "{{ instance.id }}"
      loop: "{{ provision_result.json.instances }}"
      loop_control:
        loop_var: instance
        label: "{{ instance.inventory_name }}"

- name: Kiểm tra host vừa được cấp phát
  hosts: provisioned
  gather_facts: false
  tasks:
    - name: Kiểm tra kết nối Ansible
      ansible.builtin.ping:
```

This is a structural pattern, not a public ready-to-run endpoint. Before running in production, confirm the API returns JSON matching the expected schema, and configure authentication, TLS, read permissions, and data limits. `no_log: true` prevents printing responses that could contain sensitive data; when enabled, logs are harder to diagnose, so emit separate non-sensitive debug information.

An `assert` on general container type alone is insufficient for validating every element. In real workflows, verify each instance has `inventory_name`, `address`, `environment`, and `id`, and validate that IPs/domains fall within allowed ranges, names do not collide, and environments are valid. Never feed untrusted API data straight into host patterns or privileged variables without validation.

### Connectivity and identity of new hosts

After adding a host, Ansible needs to know how to connect:

- `name`: unique, stable alias in the run's inventory.
- `ansible_host`: actual endpoint/address.
- `ansible_port`: connection port when non-default.
- `ansible_user`: provisioned administrative account.
- `ansible_connection`: connection plugin if different from default SSH.
- Application variables: environment, role, region, provision ID.

Do not confuse `inventory_hostname` with `ansible_host`. Later plays normally display the alias in `inventory_hostname`, while the connection plugin connects using `ansible_host`.

## 9. Inspecting groups and hosts after creation

Useful magic variables:

| Variable | Contents |
| --- | --- |
| `groups` | Mapping of group name → list of inventory hosts |
| `hostvars` | Mapping of inventory host → known variables |
| `inventory_hostname` | Inventory alias of the current host |
| `ansible_play_hosts_all` | Initial hosts selected for the current play |
| `ansible_play_batch` | Active hosts in the current batch when `serial` is used |

Example inspecting newly created groups:

```yaml
- name: Kiểm tra group mới
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  tasks:
    - name: Hiển thị thành viên nhóm provisioned
      ansible.builtin.debug:
        var: groups['provisioned']

    - name: Đọc biến của một host mới
      ansible.builtin.debug:
        msg: "{{ hostvars['app-new-01']['ansible_host'] | default('chưa có địa chỉ') }}"
```

`app-new-01` is only an example hostname; replace it with an added alias. Use `default` when an optional field may be absent, and `assert` when a field is mandatory.

A group can be empty or absent if no hosts were added to it. Before looping over `groups['provisioned']`, you can use `groups.get('provisioned', [])` to prevent undefined errors if the group was never created. However, if business logic requires instances to exist, assert that the count is greater than 0 instead of silently skipping.

## 10. Scope, variables, and execution order

In-memory inventory changes affect subsequent plays in the same run, but do not automatically persist as permanent configuration.

| Source | Persists after playbook finishes? | Notes |
| --- | --- | --- |
| Initial hosts/groups from inventory files | Yes, in source files | Reloaded from source on next run |
| Hosts added by `add_host` | Not automatically written to inventory files | Exists only within the playbook process |
| Groups created by `group_by` | Not automatically written to inventory files | Usable by later plays in the same run |
| Variables attached via `add_host` | Not automatically saved to inventory files | Readable via `hostvars` during the run |
| Separately configured fact cache | Can persist per cache plugin/TTL | A separate mechanism, not saving dynamic groups |

To retain hosts for later runs, write them to a controlled inventory source or let plugins/CMDB/cloud inventory re-query them on subsequent runs. Do not treat `add_host` as a long-term inventory database.

### Group and host variables

`add_host` can attach variables directly to a new host; `group_by` primarily creates group membership, while host/group variables still come from inventory and other variable sources. When multiple hosts are added to the same group and need shared configuration, declare group variables in inventory sources or attach variables when adding each host. Avoid assuming dynamic groups automatically generate every application variable needed.

When a host belongs to multiple groups, variable precedence and group-var merging rules still apply. Do not use dynamic group names to arbitrarily override sensitive settings; choose clear names, define data sources, and verify effective values.

## 11. Common risks and errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Later play does not see newly added host | Wrong group name, wrong play order, or excluded by `--limit` | Check group name, play placement, and limit |
| Host added yet unreachable | Incorrect `ansible_host`, port, user, or connection plugin | Verify provisioning data and run `ping` against that host |
| `group_by` creates wrong groups | Facts not gathered, wrong key, or unexpected values | Assert facts first, print non-sensitive keys, and check spelling |
| Group names with spaces turn into hyphens | Module group-name normalization behavior | Construct keys without spaces |
| New host is skipped under `--limit` | Host does not match CLI limit | Limit must include the newly chosen alias/group |
| Adding host with existing alias causes conflicts | Duplicate inventory names or inconsistent variables | Use unique identifiers and check before adding |
| API data corrupts hosts/groups | Missing validation on names, addresses, or environments | Validate schemas, allowlists, IP ranges, and permissions before `add_host` |
| Host variables added yet unusable in play | Wrong variable key or confusing `inventory_hostname`/`ansible_host` | Inspect `hostvars` and distinguish alias from endpoint |
| `group_by` does not add new hosts | Module only groups existing hosts, does not register new hosts | Use `add_host` once new machine data is available |
| Expected group missing on next run | In-memory inventory is not persisted to files | Use an inventory source/plugin or a reviewed inventory-writing workflow |
| `groups['x']` undefined | No task created the group or group name differs | Verify names and use `groups.get` where appropriate |
| `add_host` reports `changed` despite not changing machines | Module updates in-memory inventory and reports `changed` | This reflects inventory state change, not remote host change |

### Limitations with --check and generated data

`add_host` and `group_by` operate on in-memory inventory rather than target machines. Module documentation characterizes their check-mode support as partial; in-memory inventory may still be updated during a check run even though remote systems are untouched. Therefore, do not treat `--check` as proof that an entire playbook with provisioning/API side effects is safe.

If a playbook calls an API to create VMs, that API task may still have real side effects depending on the module and check-mode support. Separate provisioning from configuration or use staging when validating the entire flow.

## 12. Localhost hands-on lab

This lab simulates adding hosts and creating groups in the same run without connecting to remote machines.

Create `dynamic-groups-lab.yml`:

```yaml
---
- name: Tạo host lab trong inventory bộ nhớ
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  tasks:
    - name: Thêm các alias lab vào group vừa tạo
      ansible.builtin.add_host:
        name: "{{ item.name }}"
        groups:
          - lab_dynamic
        ansible_connection: ansible.builtin.local
        lab_role: "{{ item.role }}"
      loop:
        - name: lab-api-01
          role: api
        - name: lab-worker-01
          role: worker

    - name: Xác nhận group đã có thành viên
      ansible.builtin.assert:
        that:
          - groups['lab_dynamic'] | length == 2
          - "'lab-api-01' in groups['lab_dynamic']"
          - "'lab-worker-01' in groups['lab_dynamic']"

- name: Chạy trên group vừa được thêm
  hosts: lab_dynamic
  gather_facts: false

  tasks:
    - name: In alias và role
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} has role {{ lab_role }}"

    - name: Tạo group con theo vai trò của từng host
      ansible.builtin.group_by:
        key: "role_{{ lab_role }}"

- name: Chạy trên group api vừa được group_by tạo
  hosts: role_api
  gather_facts: false

  tasks:
    - name: Xác nhận phân nhóm theo role
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} được chọn trong role_api"
```

Run:

```bash
ansible-playbook dynamic-groups-lab.yml --syntax-check
ansible-playbook dynamic-groups-lab.yml
```

Expected output:

- The first play creates group `lab_dynamic` containing `lab-api-01` and `lab-worker-01`.
- The second play targets both new hosts; each host prints its `lab_role` variable.
- `group_by` creates groups `role_api` and `role_worker` from each host's variable.
- The final play targets only group `role_api`, so only host `lab-api-01` is selected.

All aliases in the lab connect locally to the same control node. The sole purpose is demonstrating how inventory and groups change over a run; it does not test networking, SSH, or multi-machine load capacity.

### Extra practice: group_by by facts

Try editing the lab play to enable `gather_facts: true` on `localhost`, then create groups based on `ansible_facts['os_family']`. Confirm the created group has the expected name and can be targeted in a subsequent play. When run across real managed nodes, each host can land in a different group depending on its OS.

## 13. Self-check exercises

1. Create two aliases with `add_host` in a `localhost` play; place them into two different groups and read their variables in the next play.
2. Change an alias while keeping `ansible_host`; explain why `inventory_hostname` changes while the connection address stays the same.
3. Using a mock JSON list returned by an API, validate each record before calling `add_host`. Identify which fields are mandatory.
4. Try running the playbook with `--limit` containing only an initial group and observe whether new hosts are processed. Adjust the limit to include the new group in a controlled way.
5. Use `group_by` to create groups by OS family and architecture; inspect membership via `groups`.
6. Create nested groups using `parents`; sketch the parent/child group relationship and explain how subsequent plays can target each tier.
7. Explain why `group_by` does not replace `add_host`, and why `add_host` does not replace a dynamic inventory plugin.
8. Write a flow covering provisioning → `add_host` → gather facts → `group_by` → per-group configuration. Add a halting step if no valid instances exist.
9. Explain why added hosts do not automatically persist in the next playbook run, and select an appropriate persistent inventory source.

**Completion criteria:** you choose the right module for new hosts vs. new groups, implement multi-play flows, explain `--limit` effects accurately, inspect membership/`hostvars`, and avoid confusing in-memory inventory with persistent inventory sources.

## References

- [Ansible — ansible.builtin.add_host](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/add_host_module.html): adding hosts and groups to in-memory inventory, `name`/`groups` parameters, and `--limit` behavior.
- [Ansible — ansible.builtin.group_by](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/group_by_module.html): creating groups from host variables, `key`, and `parents`.
- [Ansible — Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html): selecting hosts/groups in plays and on the command line.
- [Ansible — Inventory introduction](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): hosts, groups, host variables, and inventory sources.
- [Ansible — Special variables](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html): `groups`, `hostvars`, `inventory_hostname`, and magic variables.

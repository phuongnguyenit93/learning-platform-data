# Selecting Hosts with Patterns, Union, Intersection, and Exclusion

## 1. Learning Objectives

When operating many machines with Ansible, selecting **the right set of hosts** is just as important as writing a correct playbook: an overly broad pattern can apply staging configuration to production, or a maintenance run can affect machines currently serving traffic. In the **Inventory** chapter, this lesson shows how to turn host groups into an explicit target set and verify that set before execution.

After this lesson, you will be able to:

1. Understand how host patterns are matched by Ansible against **inventory host names and group names**.
2. Use the **union** (`:`, `,`), **intersection** (`:&`), and **exclusion** (`:!`) operators to select an exact host set.
3. Read **operator evaluation order** accurately, even when components appear in a different order in the pattern string.
4. Verify the host set using `ansible --list-hosts` and `ansible-playbook --list-hosts` before a run.
5. Use `hosts:`, `--limit`, and patterns for deployments, testing, running roles, and controlled infrastructure maintenance.

This lesson belongs to the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE** module, where inventory, connections, playbooks, modules, Jinja2 variables, roles, collections, and Ansible Vault work together to automate infrastructure configuration consistently.

## 2. What Is a Host Pattern?

The **inventory** records the managed nodes Ansible knows about and their groups. A **host pattern** is an expression telling Ansible *which hosts in the inventory should be selected*. You can select a single host, a group, a union of multiple groups, an intersection with an environment group, or exclude hosts undergoing maintenance.

Example:

```bash
ansible -i inventory.ini web -m ansible.builtin.ping
```

Here `web` is the **pattern**; Ansible finds hosts belonging to the `web` group in the inventory specified by `-i`, and only then attempts to connect and execute the module. Host selection is evaluated **on the control node**, before tasks run on managed nodes.

A pattern typically appears in two familiar places:

- **Ad hoc commands:** the argument to the `ansible` command, e.g., `ansible web -i inventory.ini --list-hosts`.
- **Playbooks:** the value of the `hosts:` key, e.g., `hosts: "web:&prod"`.

> A pattern is a **host selector** based on the inventory. It is not a DNS query, does not scan the network for machines, and does not check SSH or login privileges. If a host has alias `web01` and `ansible_host=192.0.2.11`, patterns normally use **`web01`** or a group containing that host; the address in `ansible_host` is where Ansible connects, and does not automatically become an inventory name for pattern matching.

### Set Model

Set notation makes the three operators easier to understand:

- `A ∪ B` (union): takes hosts belonging to **A or B**, including hosts present in both.
- `A ∩ B` (intersection): takes only hosts belonging to **both A and B**.
- `A \ B` (difference / exclusion): takes hosts belonging to **A but not B**.

```mermaid
flowchart TD
    A["Host set from inventory"] --> B["Build candidate set via union : or ,"]
    B --> C["Keep hosts matching intersection &"]
    C --> D["Exclude hosts in ! groups"]
    D --> E["Final target host set"]
    E --> F["--list-hosts to verify before running"]
```

In practice, a host can belong to multiple groups at the same time, such as `web`, `prod`, and `zone_east`. A union does not cause Ansible to run twice on the same host simply because the host is in two groups.

## 3. Building a Sample Inventory to Compute Exact Results

Create the following `inventory.ini` file in your lab directory. Addresses in the `192.0.2.0/24` range are for documentation examples; **you cannot connect to these IPs just by copying the file**. The first exercises use `--list-hosts`, so SSH to the machines is not required.

```ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12
web03 ansible_host=192.0.2.13

[db]
db01 ansible_host=192.0.2.21
db02 ansible_host=192.0.2.22

[cache]
cache01 ansible_host=192.0.2.31

[prod]
web01
web02
db01
cache01

[staging]
web03
db02

[zone_east]
web01
web03
db01

[zone_west]
web02
db02
cache01

[maintenance]
web02
db02
```

Inventory group breakdown:

| Group | Members |
| --- | --- |
| `web` | `web01`, `web02`, `web03` |
| `db` | `db01`, `db02` |
| `cache` | `cache01` |
| `prod` | `web01`, `web02`, `db01`, `cache01` |
| `staging` | `web03`, `db02` |
| `zone_east` | `web01`, `web03`, `db01` |
| `zone_west` | `web02`, `db02`, `cache01` |
| `maintenance` | `web02`, `db02` |

This inventory has **6 distinct hosts**. Repeating the same alias across multiple groups still refers to **the same host**; Ansible merges group membership relationships. Every host also belongs to the default `all` group. You do not need to declare `[all]` separately in the inventory.

Inspect the loaded data:

```bash
ansible-inventory -i inventory.ini --graph
ansible-inventory -i inventory.ini --list
```

`--graph` lets you observe groups and hosts; `--list` shows the parsed inventory data. Note that `--list` can display sensitive variables if the inventory contains credentials, so control where output is saved or shared when working with real data.

## 4. Selecting One Host, One Group, or All Hosts

The simplest host pattern is the name of one host or one group:

```bash
# A single host
ansible -i inventory.ini web01 --list-hosts

# The entire web group
ansible -i inventory.ini web --list-hosts

# All hosts loaded by the inventory
ansible -i inventory.ini all --list-hosts
```

Expected results:

| Pattern | Selected hosts | Host count |
| --- | --- | ---: |
| `web01` | `web01` | 1 |
| `web` | `web01`, `web02`, `web03` | 3 |
| `db` | `db01`, `db02` | 2 |
| `all` | `web01`, `web02`, `web03`, `db01`, `db02`, `cache01` | 6 |
| `ungrouped` | No hosts in the example inventory | 0 |

Notes:

- Both `all` and `*` can select every host in the inventory, though `all` is more readable in playbooks requiring careful control.
- `ungrouped` only includes hosts not belonging to any user-defined group other than `all`. The example inventory has no such host.
- Entering `web01` alone will not select `web02` just because the two machines have nearby IPs. Ansible relies on aliases and group membership.
- A nonexistent name/group can produce the warning `Could not match supplied host pattern`, resulting in an empty target set or missing hosts.

## 5. Union: `:` or `,`

Union is used when you want to select all hosts appearing in **any** of the sets. Separate group names or host names with a colon (`:`) or comma (`,`).

```bash
ansible -i inventory.ini 'web:db' --list-hosts
ansible -i inventory.ini 'web,db' --list-hosts
ansible -i inventory.ini 'web01,db02' --list-hosts
```

The first two patterns select the same set:

```text
web:db
= {web01, web02, web03} ∪ {db01, db02}
= {web01, web02, web03, db01, db02}
```

| Pattern | Result |
| --- | --- |
| `web:db` | `web01`, `web02`, `web03`, `db01`, `db02` |
| `web,db` | Equivalent to `web:db` |
| `web01,db02` | `web01`, `db02` |
| `web:prod` | `web01`, `web02`, `web03`, `db01`, `cache01` |
| `prod:staging` | All 6 hosts in the sample inventory |

**Why does `web:prod` have 5 hosts, not 7?** Hosts `web01` and `web02` appear in both sets. Union produces a set of **unique** hosts, so each host is selected once.

The official documentation recommends using a **comma** when a pattern contains ranges or IPv6 addresses because `:` also appears in those syntaxes. For regular group names, both `:` and `,` represent union.

## 6. Intersection: `:&`

Intersection requires a host to belong to **all specified groups/sets**. In Ansible syntax, the intersection operator is a token starting with `&`, typically preceded by `:`:

```bash
# Only web machines in the prod environment
ansible -i inventory.ini 'web:&prod' --list-hosts

# Database machines in staging
ansible -i inventory.ini 'db:&staging' --list-hosts

# Prod machines in zone_east
ansible -i inventory.ini 'prod:&zone_east' --list-hosts
```

Expressed with set operations:

```text
web:&prod
= {web01, web02, web03} ∩ {web01, web02, db01, cache01}
= {web01, web02}

db:&staging
= {db01, db02} ∩ {web03, db02}
= {db02}

prod:&zone_east
= {web01, web02, db01, cache01} ∩ {web01, web03, db01}
= {web01, db01}
```

You can chain intersections across multiple groups:

```bash
ansible -i inventory.ini 'web:&prod:&zone_east' --list-hosts
```

The result is only `web01`: this host belongs simultaneously to `web`, `prod`, and `zone_east`.

**Syntax note:** write `web:&prod` (intersection between two tokens) rather than `web&prod`. If `&` is unquoted in a shell, some shells interpret it as a background or command-control operator. Putting **the entire pattern in single quotes** passes the exact string to Ansible.

## 7. Exclusion: `:!`

Exclusion is useful when a change rollout must skip nodes under maintenance or a specific environment. Common forms:

```bash
# All production machines, except those under maintenance
ansible -i inventory.ini 'prod:!maintenance' --list-hosts

# All machines, except staging
ansible -i inventory.ini 'all:!staging' --list-hosts

# Web servers not belonging to staging
ansible -i inventory.ini 'web:!staging' --list-hosts
```

Results:

| Pattern | Target set |
| --- | --- |
| `prod:!maintenance` | `web01`, `db01`, `cache01` |
| `all:!staging` | `web01`, `web02`, `db01`, `cache01` |
| `web:!staging` | `web01`, `web02` |
| `staging:!maintenance` | `web03` |
| `web:!prod` | `web03` |

Example calculation:

```text
prod:!maintenance
= {web01, web02, db01, cache01} \ {web02, db02}
= {web01, db01, cache01}
```

**You must have a base set to subtract from.** `!maintenance` standing alone is not the standard way to say “all hosts except maintenance”; write `all:!maintenance` explicitly. This also makes the run's scope easier for reviewers to see.

When typing in Bash, an unquoted `!` can be interpreted by the shell as history expansion. Use `'prod:!maintenance'` to preserve the pattern; in a playbook's YAML values, enclose the pattern in quotes.

> Pattern exclusion applies only to the **target set** for that run. It is not an access-control policy. If the production environment requires protection against accidental changes, you still need RBAC, inventory permissions, and appropriate approval/job-restriction workflows.

## 8. Combining All Three Operations: Union, Intersection, Exclusion

Scenario: you want to run configuration checks on **production web and database servers**, **excluding hosts currently under maintenance**.

Set expression:

```text
(web ∪ db) ∩ prod \ maintenance
```

Ansible pattern:

```bash
ansible -i inventory.ini 'web:db:&prod:!maintenance' --list-hosts
```

Step-by-step evaluation against the sample inventory:

1. **Union** `web:db` → `{web01, web02, web03, db01, db02}`.
2. **Intersection** `&prod` → `{web01, web02, db01}`.
3. **Exclusion** `!maintenance` → `{web01, db01}`.

| Step | Operation | Remaining set |
| --- | --- | --- |
| 1 | `web ∪ db` | `web01`, `web02`, `web03`, `db01`, `db02` |
| 2 | Result of step 1 `∩ prod` | `web01`, `web02`, `db01` |
| 3 | Result of step 2 `\ maintenance` | **`web01`, `db01`** |

Therefore `--list-hosts` must list **2 hosts**: `web01` and `db01`.

### Evaluation Order in Ansible

Do not infer left-to-right precedence as in ordinary arithmetic. Ansible processes pattern components in precedence order:

1. **Union** — parts separated by `:` or `,`.
2. **Intersection** — tokens starting with `&`.
3. **Exclusion** — tokens starting with `!`.

Therefore, in this case the following expressions select **the exact same set**:

```text
web:db:&prod:!maintenance
web:!maintenance:db:&prod
&prod:web:db:!maintenance
```

This is a **characteristic behavior of Ansible's host pattern parser**. Operators are not evaluated sequentially from left to right on a "first-come, first-evaluated" basis.

So others do not have to memorize precedence, write patterns clearly and consistently: **union groups first, intersection conditions next, exclusions last**.

### Results Easy to Guess Wrong

| Pattern | Correct evaluation | Selected hosts |
| --- | --- | --- |
| `web:db:&prod` | `(web ∪ db) ∩ prod` | `web01`, `web02`, `db01` |
| `web:db:&prod:!maintenance` | `((web ∪ db) ∩ prod) \ maintenance` | `web01`, `db01` |
| `web:db:!maintenance` | `(web ∪ db) \ maintenance` | `web01`, `web03`, `db01` |
| `prod:&zone_west:!maintenance` | `(prod ∩ zone_west) \ maintenance` | `cache01` |
| `web:&staging:!maintenance` | `(web ∩ staging) \ maintenance` | `web03` |
| `all:&maintenance` | `all ∩ maintenance` | `web02`, `db02` |

An important note: `web:db:&prod` means **(web ∪ db) ∩ prod**; it does **not** mean `web ∪ (db ∩ prod)`. Every intersection applies to the set formed by the union parts.

## 9. Verifying Hosts Before Touching Real Machines

To test a pattern, start with **`--list-hosts`**. This option only prints matching hosts; it **does not execute modules**, does not SSH, and does not modify target machines. Thus you can use the simulated documentation inventory above to study and verify results yourself.

```bash
ansible -i inventory.ini 'web:db:&prod:!maintenance' --list-hosts
```

Illustrative output (host order may vary depending on inventory/plugins):

```text
  hosts (2):
    web01
    db01
```

You can check multiple patterns by invoking each command individually:

```bash
ansible -i inventory.ini 'web:db' --list-hosts
ansible -i inventory.ini 'web:&prod' --list-hosts
ansible -i inventory.ini 'prod:!maintenance' --list-hosts
ansible -i inventory.ini 'web:db:&prod:!maintenance' --list-hosts
```

**Three things to verify before running:**

- Does the **host count** match expectations? Also run `ansible-inventory --graph` if the list does not match.
- Did any **production / maintenance / staging** hosts slip in? Check newly appearing groups from dynamic inventory as well.
- Do the `ansible_host` values and connection variables of each alias point to the right real machines? Patterns select **aliases**, yet Ansible can connect to a different IP via `ansible_host`.

When the host count is 0, investigate group names, the `-i` path, inventory plugins, or tokens in the pattern before continuing. **Never** assume 0 is an intentionally safe run if hosts were supposed to be selected.

### Verifying in a Playbook

A minimal playbook using `hosts:` and an information-only module:

```yaml
---
- name: View selected production host set
  hosts: "web:db:&prod:!maintenance"
  gather_facts: false

  tasks:
    - name: Print alias of selected host
      ansible.builtin.debug:
        msg: "Inventory host: {{ inventory_hostname }}"
```

Save this file as `show-targets.yml`, then run **just to list hosts**:

```bash
ansible-playbook -i inventory.ini show-targets.yml --list-hosts
```

Expect the play `View selected production host set` to report `hosts (2)` consisting of `web01` and `db01`. When `--list-hosts` is used, Ansible does not execute the `debug` task.

Note that `inventory_hostname` is the alias recognized by the inventory (`web01`, `db01`); `ansible_host`, if present, typically defines the address used to connect. These are two distinct variables/concepts.

## 10. Narrowing Scope with `--limit`

When a playbook fixes `hosts: "web:db"`, yet this specific run is only for production while avoiding maintenance, you can use `--limit`:

```bash
ansible-playbook -i inventory.ini show-targets.yml \
  --limit 'prod:!maintenance' \
  --list-hosts
```

With the `show-targets.yml` playbook from the previous section, `hosts:` itself already selected `{web01, db01}`, so applying `--limit 'prod:!maintenance'` still yields **`web01`, `db01`**.

To see the limit operation clearly in practice, imagine another playbook with `hosts: "web:db"`:

```yaml
---
- name: Inspect web and database groups
  hosts: "web:db"
  gather_facts: false

  tasks:
    - name: Display alias for review
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}"
```

Save as `inspect-fleet.yml` and test:

```bash
# Initially: 5 hosts belonging to web or db
ansible-playbook -i inventory.ini inspect-fleet.yml --list-hosts

# Narrowed down: only web/db in prod, excluding maintenance
ansible-playbook -i inventory.ini inspect-fleet.yml \
  --limit 'prod:!maintenance' --list-hosts
```

Explanation:

```text
hosts: "web:db"
  => {web01, web02, web03, db01, db02}

--limit 'prod:!maintenance'
  => {web01, db01, cache01}

Actual execution set = intersection of both sets
  => {web01, db01}
```

**`--limit` only narrows the host set defined by `hosts:`.** If a playbook has `hosts: web`, running `--limit db` does not "add" database machines to the play; the result is typically no matching hosts.

Operational rule: when deploying a real change, record the **inventory source**, **playbook `hosts:`**, **`--limit`**, and **resolved host list** in the change ticket or job log. Only after the operator confirms the target set should you proceed to check tasks with `--check`/`--diff` where modules support them.

## 11. Advanced Patterns and Limitations to Keep in Mind

### 11.1. Wildcards and Regex

Ansible allows wildcards and regular-expression patterns:

```bash
# Match aliases starting with web
ansible -i inventory.ini 'web*' --list-hosts

# Regex starting with ~, matching web followed only by digits
ansible -i inventory.ini '~^web[0-9]+$' --list-hosts
```

Both select `web01`, `web02`, and `web03` in the example inventory. Wildcards can also be used against FQDNs/IPs **declared as host names in the inventory**, though they are not a DNS/IP scanning mechanism.

### 11.2. Group Position Indexing

You can use an index or slice within a group:

```bash
ansible -i inventory.ini 'web[0]' --list-hosts
ansible -i inventory.ini 'web[0:1]' --list-hosts
```

Indexing starts at **0** and Ansible's `[i:j]` range **includes the ending index**. With the static example inventory, `web[0]` is `web01` and `web[0:1]` is `web01`, `web02`. However, host order can fluctuate depending on the inventory source, especially dynamic inventory; do not rely on position indexing as a long-term production server selection mechanism.

### 11.3. Caveats and Limitations

| Situation | What happens | How to handle |
| --- | --- | --- |
| Pattern uses `192.0.2.11`, but inventory declares alias `web01` with `ansible_host=192.0.2.11` | Does not automatically select `web01` by connection IP alone | Use alias `web01` or group `web` |
| Misspelled group name | Unmatched pattern warning or missing hosts in result | Run `ansible-inventory --graph` and cross-check lists |
| New group added to dynamic inventory | Selected host set can change between runs | Check `--list-hosts` against the job's current inventory snapshot |
| Using `!maintenance` with no base set | Does not fully express the target selection | Write `all:!maintenance` or `prod:!maintenance` |
| Intersecting two disjoint groups | Empty result | Verify intent and group membership before running |
| Thinking `hosts: "web:db"` runs a shared host twice | Host appears in multiple groups yet is one alias | Check actual host count with `--list-hosts` |
| Group name identical to a host name | Ambiguous and hard to review | Establish consistent naming conventions, avoid alias/group collisions |
| Pattern containing `!` or `&` left unquoted | Shell may interpret the operators | Quote the entire pattern, e.g., `'web:&prod:!maintenance'` |

**Additional distinction:** groups like `[prod]` and `[staging]` are solely classification metadata. Which group a host is assigned to is the responsibility of the inventory source and governance process. A syntactically valid pattern **cannot compensate for a wrong inventory**.

## 12. Operational Scenario: Regional Deployment Excluding Maintenance

Suppose the DevOps team must check the configuration version of all **production web and database servers in the east region**, while avoiding machines under maintenance. Desired target set:

```text
(web ∪ db) ∩ prod ∩ zone_east \ maintenance
```

Pattern:

```bash
ansible -i inventory.ini 'web:db:&prod:&zone_east:!maintenance' --list-hosts
```

With the example inventory, the result is: **`web01`, `db01`**. If a new machine is added to `prod`, `zone_east`, and `web`, it can automatically be selected on the next run. Therefore, in multi-machine environments or with dynamic inventory, **printing and verifying the host set immediately before the job** is a key step in consistent operations.

A controlled rollout workflow:

1. **Select scope:** use application, environment, and region groups from the inventory.
2. **Exclude machines under maintenance:** add `:!maintenance` or another maintained exception group.
3. **Verify:** run `--list-hosts`; match the count and aliases against the expected list.
4. **Verify connectivity:** when using real addresses with proper access, run `ansible -i inventory.ini '<pattern>' -m ansible.builtin.ping` for Linux hosts with Python, or the appropriate module for the target type.
5. **Dry-run changes:** use `ansible-playbook ... --check --diff` for supported tasks, reviewing output and `become` privileges.
6. **Execute in a controlled rollout:** apply host limits, parallelism, `serial`/rolling update strategies, or appropriate approval workflows. Record the executed host set for auditing.

**Distinction:** `--list-hosts` only determines the **execution targets**; `--check` estimates **expected changes** on supported modules. Both are necessary and do not replace each other.

## 13. Self-Practice Exercises with Answers

Use the exact `inventory.ini` from section 3. Before reading the answers, write each pattern yourself and check it with `--list-hosts`.

### Exercise 1. All Web or Cache Machines

Requirement: select three web hosts and one cache host, without selecting databases.

**Answer:** `web:cache` or `web,cache`. Result: `web01`, `web02`, `web03`, `cache01`.

### Exercise 2. Only Web in Production

Requirement: select web hosts belonging to the production environment.

**Answer:** `web:&prod`. Result: `web01`, `web02`.

### Exercise 3. All Production Hosts Except Maintenance

Requirement: select all production hosts, skipping those under maintenance.

**Answer:** `prod:!maintenance`. Result: `web01`, `db01`, `cache01`.

### Exercise 4. Production Web or Database, Excluding Maintenance

Requirement: select both server types, production environment only, excluding maintenance.

**Answer:** `web:db:&prod:!maintenance`. Result: `web01`, `db01`.

### Exercise 5. West-Region Hosts Not Under Maintenance

Requirement: select hosts in `zone_west` that are not under maintenance.

**Answer:** `zone_west:!maintenance`. Result: `cache01`.

### Exercise 6. Comparing Two Patterns

Do the two patterns `web:db:&prod` and `web:&prod:db` select the same set?

**Answer:** **Yes**. Both take the union of `web` and `db`, then intersect with `prod`. Result: `web01`, `web02`, `db01`. Token position in the string does not change the evaluation order of union → intersection → exclusion.

### Exercise 7. Diagnosing an Empty Run

A playbook has `hosts: "web"`, and the operator adds `--limit db` wanting to run on databases. Why are zero hosts matched?

**Answer:** `--limit` is an additional constraint, so the target set is `web ∩ db`. In the example inventory, the two groups share no common hosts. For the playbook to target both server types, update `hosts: "web:db"` or structure plays appropriately, then run `--list-hosts` to confirm.

### Quick Check Questions

- [ ] I can distinguish **hosts named in the inventory** from `ansible_host` connection addresses.
- [ ] I know how to form unions with `:`/`,`, intersections with `:&`, and exclusions with `:!`.
- [ ] I understand Ansible's evaluation order is **union → intersection → exclusion**.
- [ ] I verify patterns with `--list-hosts` before touching real machines.
- [ ] I understand `--limit` further narrows the host set declared in `hosts:`.
- [ ] I know why dynamic inventory can cause the selected host set to change between runs.

## 14. References

- [Ansible Core 2.22 — Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible-core/2.22/inventory_guide/intro_patterns.html). Host pattern syntax, union/intersection/exclusion operators, evaluation order, wildcards, regex, slices, and `--limit`.
- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html). Hosts, groups, aliases, `ansible_host`, static/dynamic inventory, and multi-group membership.
- [Ansible — ansible CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible.html). `--list-hosts`, `-i`, and `--limit` options for ad hoc commands.
- [Ansible — ansible-playbook CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html). `--list-hosts` and limiting playbook execution.

**Guiding principle:** express target sets using clear inventory groups, combine union/intersection/exclusion intentionally, and verify results with `--list-hosts` before every infrastructure change.

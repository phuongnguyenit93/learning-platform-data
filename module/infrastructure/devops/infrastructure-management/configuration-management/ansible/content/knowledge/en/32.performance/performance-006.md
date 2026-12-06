# Limiting Lookup Data, `hostvars`, and Heavy Jinja Processing

In Ansible, Jinja2 variables and lookups give playbooks flexibility: reading files on the control node, selecting hosts from inventory, combining data across groups, and rendering per-environment configurations. Yet when an inventory scales to hundreds or thousands of machines, a short expression like **`hostvars | to_nice_json`** or **`lookup('file', 'big-data.json') | from_json`** can slow execution, spike memory on the control node, and bloat logs.

The crucial point is not merely raising **`forks`** or buying more RAM. Most issues stem from **reading more data than needed**, **recomputing the same expression on every host**, and **storing large intermediate structures in variables**.

This lesson belongs to the **Performance** chapter of module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**. It connects inventory, connections, playbooks, modules, Jinja2, roles, collections, Vault, and pre-change checks for consistent multi-host operations.

After this lesson, you can:

1. Identify where lookups, **`hostvars`**, facts, loops, and templates are consuming resources.
2. Select only needed data and **limit size at the source**, rather than loading everything before filtering.
3. Avoid iterating over all `hostvars` or repeatedly parsing large JSON/YAML payloads on every host.
4. Structure playbooks to read data once at the right scope, batch safely, and render Jinja2 with compact inputs.
5. Measure duration, memory, host scope, and verification checks before and after optimizing without exposing secrets.

## 1. Cost Model for Ansible Data Processing

When a playbook runs, distinguish three locations:

| Location | Related Work | Performance Risk |
| --- | --- | --- |
| **Control node / Execution Environment** | Parsing inventory, resolving variables, evaluating Jinja2, lookups, callbacks, storing task results | CPU/RAM spikes from rendering data or retaining huge results |
| **Managed node** | Running remote modules, gathering facts, reading files, returning outputs | Host I/O, CPU, memory, and payload sizes sent back |
| **Network/API** | SSH/WinRM transport, external service lookups, cloud APIs | Latency, rate limits, large payloads, or retries |

Example across 500 hosts:

- Each host reads a 10 MB JSON file on the control node and re-parses it: cumulative parsing work can effectively amount to gigabytes processed across evaluations.
- Each host iterates across all 500 `hostvars` entries: potentially **500 × 500 = 250,000 cross-host lookups**.
- Each task registers a large response and retains it in **`register`**: RAM and callback output grow even when the task changes nothing.
- Each host uses **`slurp`** on a large file: content is base64-encoded, inflating the payload held and transmitted.

These numbers illustrate **logical work volume**, not exact RAM measurements: Ansible's variable evaluation, worker processes, and caching depend on version, plugins, strategy, `forks`, and task types. Therefore, **measure before concluding the root cause**.

### Even a Short Jinja Expression Can Be Expensive

~~~jinja2
{{ hostvars | to_nice_json }}
~~~

This expression attempts to serialize variables across many hosts into a massive JSON string. Resolving variables can pull in facts, inventory data, and related variable sources; stringification allocates large strings to hold or print. It can also leak tokens, passwords, and internal metadata if emitted in debug/logs.

**Never dump full `hostvars` as a default troubleshooting technique in production.** Instead, select specific non-sensitive fields and only the hosts under investigation.

## 2. Where Lookups Execute and Why Data Can Be Loaded Repeatedly

Ansible **lookup plugins** normally execute **on the control node** during template/variable evaluation. For example:

~~~yaml
- name: Read a local file using lookup
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.file', 'data/sample.txt') }}"
~~~

**`ansible.builtin.file`** reads a file from the Ansible controller environment, **not a file at that path on the managed node**. When that task runs across hundreds of hosts, the expression may be evaluated within each host/task context.

Exact evaluation behavior depends on how variables are referenced, lazy evaluation, the lookup plugin, and caching. Thus, **never assume declaring a variable under `vars` automatically guarantees a lookup runs only once**.

### Common Lookups

| Lookup/Query | Data Returned | What to Watch Out For |
| --- | --- | --- |
| **`ansible.builtin.file`** | Contents of a local file | Large files become huge strings in templates/vars |
| **`ansible.builtin.fileglob`** | List of local files matching a pattern | Broad globs can produce massive lists |
| **`ansible.builtin.env`** | Controller environment variable value | Never print secrets with `debug` |
| **`ansible.builtin.template`** | String rendered from a local template | Rendering huge text inside expressions allocates large strings |
| External API plugins | Responses from external services | Rate limits, caching, pagination, timeouts |
| **`query(...)`** | List output via the query interface | Lists can still be huge if the source is unbounded |

**`lookup`** normally returns a string per plugin semantics; **`query`** is used when a list is required, equivalent to calling `lookup` with **`wantlist=True`** in many cases. Changing the return type **does not shrink the underlying data volume**.

### Example: Avoiding Overly Broad Globs

~~~yaml
- name: List only YAML files for a small approved group
  ansible.builtin.debug:
    msg: >-
      {{
        query(
          'ansible.builtin.fileglob',
          playbook_dir ~ '/data/approved/*.yml'
        ) | length
      }}
~~~

This prints only the **count of matching files** to avoid logging every filename. However, `fileglob` still scans and collects all matching paths first; **`| length`** only shrinks output, **not the search cost**.

For millions of entries, use a pre-filtered index or a source with **real pagination and limits**, rather than globbing everything and slicing the list at the end.

## 3. Filter Data at the Source Instead of Slicing in Jinja

Compare two very different approaches:

~~~jinja2
{# Approach 1: fetch everything, then slice the first 100 records #}
{{ big_result[:100] }}
~~~

~~~text
Approach 2: ask the data source itself to return at most 100 records
- API: set page_size/limit supported by the API
- Database: filter/limit in a controlled query
- Inventory: target only the required host group
- File: prepare a subset file before passing to the playbook
~~~

**Approach 1** may lighten downstream steps, yet **does nothing to shrink what the lookup already loaded into memory**. **Approach 2** reduces payload size, I/O, parsing, and elements flowing between steps.

| Goal | Weak Approach | Preferred Approach |
| --- | --- | --- |
| Pick 20 canary hosts | Iterate all `hostvars` then take 20 | Access **`groups['canary']`** directly |
| Get 100 rows from a large API | Fetch full JSON then slice **`[:100]`** | Use API filters, `page_size`, or cursors |
| Config subset for region A | Parse enterprise-wide file on every host | Generate per-region datasets at the source |
| Check a large file | **`lookup('file')`** then count characters | Use **`stat`** to check size first |
| Need remote file metadata | **`slurp`** the entire file | **`ansible.builtin.stat`** |
| Archive a remote file as evidence | **`slurp`** and hold base64 in `register` | Consider **`ansible.builtin.fetch`** to protected storage |

### Data Types and Cardinality

When chaining filters such as **`selectattr`**, **`map`**, **`rejectattr`**, **`sort`**, **`unique`**, **`list`**, **`from_json`**, **`from_yaml`**, or **`to_nice_json`**, understand which steps materialize new lists or strings and how many elements pass through them. **`| list`** typically materializes the full filtered iterator; **`| sort`** requires buffering items to sort.

Filters are not inherently bad. For 10–50 items, clear Jinja expressions beat complex preprocessors. Optimize based on **scale and measurement**.

## 4. `hostvars`: Scope Access Carefully—Never Dump the Whole Inventory

**`hostvars`** lets you read another inventory host's variables by name:

~~~yaml
- name: Print management address of one specific host
  ansible.builtin.debug:
    msg: >-
      {{
        hostvars['app-canary-01'].get(
          'ansible_host', 'app-canary-01'
        )
      }}
~~~

Reading **one host and one key** directly is completely different from iterating or serializing all `hostvars`. Other keys may hold full facts, registered outputs, or sensitive data.

### Anti-Pattern: Looping Over All Hosts on Every Host

~~~yaml
- name: NOT recommended on large inventories
  ansible.builtin.debug:
    msg: >-
      {{
        groups['all']
        | map('extract', hostvars, 'ansible_host')
        | list
      }}
~~~

If this task runs across 500 hosts, every host rebuilds a 500-element list. Beyond wasted work and noisy output, it assumes **every host defines `ansible_host`**; if any host connects via `inventory_hostname` alone, the expression can fail with missing-key errors.

### Better: Target the Required Group and Only Used Keys

~~~yaml
# Inventory defines a small app_canary group
- name: Show addresses of canary hosts
  ansible.builtin.debug:
    msg: >-
      {{
        hostvars[item].get('ansible_host', item)
      }}
  loop: "{{ groups.get('app_canary', []) }}"
  loop_control:
    label: "{{ item }}"
~~~

This task still runs for every host in the play unless scoped. If you only want **one summary report**, move it to a dedicated play with **`hosts: localhost`** or an appropriate controller-side step.

~~~yaml
---
- name: Generate canary report once on the control node
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: List canary addresses from inventory
      ansible.builtin.debug:
        msg: >-
          {{
            hostvars[item].get('ansible_host', item)
          }}
      loop: "{{ groups.get('app_canary', []) }}"
      loop_control:
        label: "{{ item }}"
~~~

**`hosts: localhost`** ensures the loop runs inside a single-host play rather than repeating for every managed host. To inspect inventory `hostvars` from this play, pass the target inventory:

~~~bash
ansible-playbook -i inventories/prod/hosts.yml report-canary.yml
~~~

**Never use this pattern to print passwords, full `hostvars`, or facts containing personal data.**

## 5. Rule of Thumb for Jinja Complexity Across Hosts

Think of the workload as:

- **H**: number of hosts executing the play.
- **N**: number of hosts iterated for aggregation.
- **M**: number of items in a file/API response or list.
- **C**: render/parse cost per item.

If every host runs logic over **all N hosts** and **M items**, total work approaches **H × N × M × C**. If the expression also calls an API lookup inside the loop, network/rate-limit impact scales alongside it.

Avoid patterns like this in large templates:

~~~jinja2
{# On every host in app, iterate through all hosts again #}
{% for host in groups['all'] %}
  {% for key, value in hostvars[host].items() %}
    # {{ host }}:{{ key }}={{ value }}
  {% endfor %}
{% endfor %}
~~~

This also risks **leaking secrets**. When rendering one host's config file, serializing the entire inventory repeatedly is unnecessary.

### Keep Data Small and at the Right Level

1. **Single host:** reference the host's own variables directly without going through `hostvars`.
2. **Single group:** use **`groups.get('app_canary', [])`** or region/role groups.
3. **System-wide report:** run on the controller in a dedicated play, not across all hosts.
4. **Shared data:** prepare once per environment/group and pass a bounded list into rendering tasks.
5. **Very large datasets:** process via dedicated tooling or filtered/paginated APIs returning a compact manifest/summary.

Avoid **nested loops across all hosts** when each host only needs a handful of upstreams or config attributes.

## 6. Safe Pattern: Check File Size Before Parsing JSON

Suppose operations supplies a small **`data/approved-backends.json`** file containing approved backends, and at most 50 backends are allowed in the template. Goals:

- Read **file metadata** before reading contents.
- Reject oversized files instead of loading them unconditionally into memory.
- Parse once in a **`localhost`** play rather than repeating per managed host.
- Validate item count and basic schema.
- Only then render configs onto managed hosts.

Example layout:

~~~text
ansible-performance-lab/
├── inventories/
│   └── lab/
│       └── hosts.yml
├── data/
│   └── approved-backends.json
├── templates/
│   └── backends.conf.j2
└── playbooks/
    └── deploy-backends.yml
~~~

**`data/approved-backends.json`**:

~~~json
[
  {"name": "api-a", "address": "192.0.2.41", "port": 8080},
  {"name": "api-b", "address": "192.0.2.42", "port": 8080}
]
~~~

The **`192.0.2.x`** addresses are documentation examples only.

**`inventories/lab/hosts.yml`**:

~~~yaml
---
all:
  children:
    app:
      hosts:
        app-lab-01:
          ansible_host: 192.0.2.51
          ansible_user: deploy
~~~

**`playbooks/deploy-backends.yml`**, structured as two plays:

~~~yaml
---
- name: Preflight data on the control node
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    approved_path: "{{ playbook_dir }}/../data/approved-backends.json"
    max_file_bytes: 262144
    max_backends: 50

  tasks:
    - name: Confirm regular file and inspect size
      ansible.builtin.stat:
        path: "{{ approved_path }}"
        follow: false
        get_checksum: false
      register: approved_file

    - name: Enforce file size limit before lookup
      ansible.builtin.assert:
        that:
          - approved_file.stat.exists
          - approved_file.stat.isreg
          - approved_file.stat.size > 0
          - approved_file.stat.size <= max_file_bytes
        fail_msg: >-
          approved-backends file is missing or exceeds maximum allowed size.

    - name: Read and parse JSON once in localhost play
      ansible.builtin.set_fact:
        approved_backends: >-
          {{
            lookup('ansible.builtin.file', approved_path)
            | from_json
          }}

    - name: Verify data is a bounded list
      ansible.builtin.assert:
        that:
          - approved_backends is sequence
          - approved_backends is not string
          - approved_backends is not mapping
          - approved_backends | length > 0
          - approved_backends | length <= max_backends
        fail_msg: Backend list failed schema/size constraints.

    - name: Validate each backend's schema
      ansible.builtin.assert:
        that:
          - item is mapping
          - item.name is defined
          - item.name is string
          - item.name is match('^[A-Za-z0-9_-]+$')
          - item.address is defined
          - item.address is string
          - item.port is integer
          - item.port >= 1
          - item.port <= 65535
      loop: "{{ approved_backends }}"
      loop_control:
        label: "{{ item.name | default('invalid') }}"

- name: Render config file on application hosts
  hosts: app
  become: true
  gather_facts: false

  tasks:
    - name: Confirm data passed preflight
      ansible.builtin.assert:
        that:
          - hostvars['localhost'].approved_backends is defined
          - hostvars['localhost'].approved_backends | length > 0

    - name: Create configuration directory
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Render file with validated backend list
      ansible.builtin.template:
        src: ../templates/backends.conf.j2
        dest: /etc/example-app/backends.conf
        owner: root
        group: root
        mode: '0644'
        validate: /usr/bin/test -s %s
      vars:
        backends: "{{ hostvars['localhost'].approved_backends }}"
~~~

**`templates/backends.conf.j2`**:

~~~jinja2
# Managed by Ansible; do not edit by hand.
{% for backend in backends %}
backend {{ backend.name }} {{ backend.address }}:{{ backend.port }}
{% endfor %}
~~~

This is a **hypothetical config format for `example-app`**, not valid Nginx, HAProxy, or any real product syntax. Substitute your real format and **`validate`** command when applying. For instance, **`/usr/bin/test -s`** only checks that the temp file is non-empty; **it does not validate application syntax**.

### Limitations of This Pattern

- **`stat`** checks size **before** `lookup`, preventing oversized loads under normal conditions. However, if another actor can modify the file between the two tasks (TOCTOU), the size could change: use immutable checkouts/artifacts with strict permissions.
- The first play runs on **`localhost`** to parse **once per playbook run**, not once per managed host; **`approved_backends`** is stored in `localhost`'s `hostvars`.
- The second play references only **one small list**. It still renders the config on each host, as expected when each host needs its own file.
- The **50**-item and **256 KiB** limits are **example thresholds**, not built-in Ansible defaults.
- Never include secrets in backend data that might be printed in debug output; protect controller files and restrict access.
- The example assumes SSH/`become` permissions, project directories, target software, and the JSON file exist. Never run in production without approval.

### Why Use Two Plays Instead of `run_once` Across All Hosts?

**`run_once`** only executes on one host within the active batch. Under **`serial`**, a task marked **`run_once`** can execute **once per batch**, rather than strictly once across the whole workflow. Sharing variables from **`run_once`/`set_fact`** to other hosts also depends on variable precedence and strategy rules.

A **separate `localhost` play** makes the intent "preprocess once on the control node" explicit and easier to audit. Even then, if shared data is huge, avoid holding the entire raw dataset in **`set_fact`**; filter/trim it at the source first.

## 7. Large Jinja Templates: Optimize Input Data Before Tweaking Syntax

Suppose a Jinja2 template is thousands of lines long and loops over the full inventory to build a backend configuration. Resource hogs often include:

- Deeply nested loops.
- Calling `lookup`/file parsing inside a loop.
- Repeated **`hostvars[hostname]`** lookups for values already available locally.
- Re-running **`sort`/`unique`/`groupby`** on the same dataset repeatedly.
- Building huge strings through intermediate transformations stored in **`set_fact`**.
- Rendering the exact same massive block on hundreds of hosts when a shared input could be prepared once.

### Anti-Pattern: Lookup Inside a Loop

~~~jinja2
{# Not recommended: each iteration may re-lookup/parse the same file #}
{% for hostname in groups['app'] %}
{% set payload = lookup('ansible.builtin.file', 'data/all.json') | from_json %}
server {{ hostname }} {{ payload[hostname].address }};
{% endfor %}
~~~

A cleaner design **reads once in a preprocessing play**, bounds the data, and passes only the small slice into the template:

~~~jinja2
{# backends is a compact list preflighted in an earlier play #}
{% for backend in backends %}
server {{ backend.name }} {{ backend.address }}:{{ backend.port }};
{% endfor %}
~~~

### Avoid `hostvars` When a Local Variable Suffices

If a template runs per host and only needs that host's port:

~~~jinja2
listen {{ app_bind_port }}
~~~

is simpler than:

~~~jinja2
listen {{ hostvars[inventory_hostname].app_bind_port }}
~~~

Both can produce the same value once variables are loaded, but the first avoids cross-host lookup indirection and is easier to test.

### Slice Centralized Data by Region or Scope

Instead of one template containing every host in every region, prepare inputs per **region**, **site**, or **environment** and feed them to the matching host group. Watch both sides:

- **Smaller inputs** cut render time and complexity.
- **Accurate group definitions** ensure critical backends are never omitted and peers stay consistent.

An optimization is acceptable only when the **rendered config remains functionally identical**. Diff outputs (with secrets masked) or verify checksums/baselines whenever altering how template inputs are computed.

## 8. Bounding `gather_facts`, `register`, and `set_fact`

### Facts: Gather Only with Clear Purpose

By default, a play gathers facts before running tasks. Across hundreds of hosts, this adds connections, time, and memory:

~~~yaml
- name: Play that does not need OS facts
  hosts: app
  gather_facts: false
  tasks:
    - name: Validate an inventory variable
      ansible.builtin.assert:
        that:
          - app_environment is defined
~~~

When only specific facts are needed, invoke **`ansible.builtin.setup`** with a targeted subset on supported OSes:

~~~yaml
- name: Gather required network facts
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - network
  when: need_network_facts | default(false) | bool
~~~

Subset names and support depend on platform and Ansible version; do not treat this as a universal pattern for network devices or Windows. Network devices normally use collection-specific fact modules rather than Linux **`setup`**.

**Fact caching** can eliminate repeated discovery across runs when configured, yet stale facts can cause misconfigurations or hide drift. Pair it with TTL/invalidation policies and know which tasks demand live data.

### `register` Retains Full Task Payloads

Example prone to memory bloat:

~~~yaml
- name: NOT recommended for large files
  ansible.builtin.command: cat /var/log/example-app/huge.log
  register: giant_log
  changed_when: false
~~~

During execution, `stdout` is sent back from the managed node to the control node, held in the registered variable, and potentially emitted in callback logs. Never pull huge logs this way. Use proper log shipping or **`ansible.builtin.fetch`** to restricted storage when archiving is truly needed; check file size first with **`stat`**.

**`no_log: true`** masks sensitive output in logs, **it does not shrink the payload held in memory**. Similarly, **`loop_control.label`** shortens displayed item labels, **not the size of the loop list**.

### Use `set_fact` Purposefully

**`ansible.builtin.set_fact`** is helpful for retaining a value needed by later tasks, yet avoid:

~~~yaml
- name: Not recommended if every host stores the full inventory
  ansible.builtin.set_fact:
    entire_inventory_snapshot: "{{ hostvars | to_nice_json }}"
~~~

This multiplies memory with host count and risks leaking secrets in variable dumps. When reporting is needed, build a small summary on `localhost` with selected fields only. If using cacheable facts, evaluate cache storage cost, TTL, and sensitive-data persistence risks.

## 9. Choosing Between `slurp`, `fetch`, and `stat` for Files

These three modules serve distinct goals:

| Module | Output | When to Use |
| --- | --- | --- |
| **`ansible.builtin.stat`** | Metadata: existence, type, mode, size, optional checksum | Fast checks of file attributes |
| **`ansible.builtin.slurp`** | Remote file contents base64-encoded in module result | Small files whose contents must be processed in-play |
| **`ansible.builtin.fetch`** | Downloads remote file to the control node | Collecting files/evidence when raw contents must be saved |

Example when only existence and size matter:

~~~yaml
- name: Read file metadata on managed node
  ansible.builtin.stat:
    path: /etc/example-app/app.conf
    get_checksum: false
  register: app_config_meta

- name: Verify configuration file is valid
  ansible.builtin.assert:
    that:
      - app_config_meta.stat.exists
      - app_config_meta.stat.isreg
      - app_config_meta.stat.size > 0
~~~

For files containing secrets, avoid pulling file contents back to the controller when verifying existence and permissions is sufficient.

### Why Is `slurp` Memory-Heavy?

**`slurp`** returns contents base64-encoded. Base64 expands payload size over raw binary, and runtime structures may keep temporary copies for JSON encoding, decoding, and variable storage. Exact memory overhead depends on module and version, yet you should **never `slurp` a 500 MB file just to count lines**.

When large files must be retrieved, consider **`fetch`** with strict destination policies, disk limits, and permissions. Certain `fetch` options/checksums still incur I/O or transfer cost; measure in your environment. For truly massive files, dedicated file-transfer tools or object storage are far better suited.

## 10. Optimizing Loops and API Payloads Without Losing Correctness

A 10,000-element loop does not become lightweight merely because the playbook contains few tasks. When a looped task uses **`register`**, the result can retain a **`results`** entry for all 10,000 items, and callbacks process thousands of events.

### Filter Loop Inputs Early

Instead of:

~~~yaml
- name: Loop over all apps then filter by when
  ansible.builtin.debug:
    msg: "{{ item.name }}"
  loop: "{{ all_applications }}"
  when: item.environment == 'staging'
~~~

you can pre-filter:

~~~yaml
- name: Loop only over staging apps
  ansible.builtin.debug:
    msg: "{{ item.name }}"
  loop: >-
    {{
      all_applications
      | selectattr('environment', 'equalto', 'staging')
      | list
    }}
~~~

The second form cuts task/module iterations once `all_applications` is already in memory, yet **still scans all of `all_applications` to filter**. For an API with millions of records, push the environment filter into the **API query** and paginate so you never download the whole dataset.

### Batching and What It Actually Changes

The **`batch(n)`** filter splits a list into smaller chunks for downstream steps:

~~~jinja2
{{ selected_items | batch(25) | list }}
~~~

It helps structure chunked processing, yet **does not reduce the memory of an already-loaded full list**. To lower peak memory on massive datasets, limit read size per request, process page by page from the source, or stream/chunk outside one giant Jinja expression.

Across managed hosts, scheduling parameters control concurrency:

- **`serial`** caps hosts per play batch.
- **`forks`** sets parallel worker processes/connections.
- **`throttle`** caps concurrent hosts executing a specific task.
- **`loop_control.pause`** adds pauses between loop iterations to respect API rate limits.

These parameters control **scheduling and concurrency**, not the algorithmic cost of evaluating a 10 MB Jinja expression per host. Raising `forks` too high can also spike controller CPU/RAM or hit connection/API limits.

## 11. Measure Before and After: Do Not Optimize Blindly

Optimization should begin with a **baseline** using the exact same revision, inventory, inputs, and environment:

1. Select a representative host group or lab canary.
2. Record versions of **`ansible-core`**, collections, Python, and Execution Environment.
3. Measure total runtime, controller peak resident memory (with suitable tooling), and task/host counts.
4. Identify slow tasks or templates, callback volume, and API request counts.
5. Change one category of factor per round: limit lookups, trim `hostvars`, shrink facts, batch, or adjust `forks`.
6. Repeat enough times under identical conditions to rule out caching/network jitter.
7. Confirm rendered configs and functional outcomes **did not change unexpectedly**.

### Example Measurement on Linux with GNU `time`

~~~bash
# Run in an authorized lab or canary environment
/usr/bin/time -v \
  ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/deploy-backends.yml
~~~

GNU **`time -v`** typically reports **Elapsed wall clock time** and **Maximum resident set size** for the measured process. Because Ansible can spawn child workers, containers, callbacks, or helpers, additional tooling is often needed to capture **total resource usage**; never assume one parent process's RSS covers all child forks or containers.

If using **`ansible.posix.profile_tasks`** or a similar task-timing plugin, verify the collection and plugin are installed and configured for your version. Example in a Linux shell:

~~~bash
ANSIBLE_CALLBACKS_ENABLED=ansible.posix.profile_tasks \
  ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/deploy-backends.yml
~~~

If the callback is absent, install/enable it per policy rather than assuming the command works on every runner. Verbose **`-vvv`** helps debug, yet inflates output/logs and risks exposing sensitive values; never use it as a default benchmarking setting.

### Sample Measurement Table

| Metric | Before | After | Interpretation |
| --- | ---: | ---: | --- |
| Hosts in play | 200 | 200 | Keep scope identical |
| JSON parsed on controller | Once per host | Single `localhost` play | Eliminates redundant parsing |
| Active backends used | 20 | 20 | Business output unchanged |
| Total duration | Measure | Measure | Never fabricate speedup numbers |
| Peak memory | Measure | Measure | Depends on runner/processes and data |
| Failed hosts | 0 expected | 0 expected | Quality must hold |
| Config checksum/verification | Baseline | Compare | Verify equivalence or approved changes |

**Never chase shorter runtime at all costs.** An optimization that skips schema validation, security checks, idempotency, or post-checks may run faster while breaking production.

## 12. Cutting Callback Output and Data Exposure Risk

Verbose output also carries cost: terminal/CI logs, AWX/Controller job event persistence, and log pipelines consume time and storage.

Dumping everything with `debug`:

~~~yaml
- name: Do NOT print full hostvars
  ansible.builtin.debug:
    var: hostvars
~~~

bloats logs and risks exposing credentials, internal topology, tokens, and sensitive task outputs. Replace with:

~~~yaml
- name: Report only non-sensitive fields
  ansible.builtin.debug:
    msg:
      host: "{{ inventory_hostname }}"
      environment: "{{ app_environment | default('unknown') }}"
      backend_count: "{{ hostvars['localhost'].approved_backends | default([]) | length }}"
~~~

Across many hosts, even this prints one line per host; emit only what is needed for diagnosis. For a single run-level summary, place it in the `localhost` play or a bounded artifact.

### `no_log` Protects Logs, Not Payload Size

~~~yaml
- name: Task handling sensitive data
  ansible.builtin.set_fact:
    secret_value: "{{ vault_secret_value }}"
  no_log: true
~~~

Do not treat this as a performance optimization: **`no_log`** suppresses log output, yet the secret variable remains in execution memory. Avoid duplicating large secrets or embedding them in unnecessary **`set_fact`** structures. When rendering files containing passwords, use **`no_log: true`**, strict file permissions, and diff/artifact controls.

### Protecting Sensitive Data in Benchmark Reports

Performance reports do not need full operational JSON payloads. Keep **sizes, counts, timings, host scope, commits, and status**, not plaintext secrets. Enforce proper access controls and retention on logs and artifacts.

## 13. When Heavy Jinja Processing Is Still Justified

Not every large Jinja workload is a mistake. Examples:

- Generating a single consolidated load-balancer configuration across thousands of backends.
- Auditing consistency across an entire inventory against a baseline.
- Exporting a centralized manifest for compliance auditing.

In these cases, confirm **you genuinely need the full dataset** and establish a **single execution point**:

1. Aggregate data in **one controller-side job/play** rather than repeating across every host.
2. Prepare validated, deterministically ordered lists at the source.
3. Offload to specialized data-processing tools if scale exceeds practical playbook/Jinja limits.
4. Never serialize secrets straight into reports.
5. Test duration, peak memory, idempotency, generated outputs, and rollback before deploying.

A large configuration may legitimately take longer to render and still be acceptable when executed once from a clean source with headroom, timeouts, and verification evidence. The goal is **cutting wasted work**, not blindly banning heavy tasks.

## 14. Integrating Performance Controls into CI/CD and AWX/Controller

For Ansible repositories with CI pipelines:

~~~mermaid
flowchart TD
    A[PR changes lookup, template, or inventory] --> B[Syntax and lint checks]
    B --> C[Schema and data-threshold tests]
    C --> D[Dry-render against large sample inventory]
    D --> E[Measure time, memory, and inspect output]
    E --> F{Results and limits pass?}
    F -- No --> G[Fix logic or data source]
    F -- Yes --> H[Review and merge]
    H --> I[Canary in staging/production]
    I --> J[Post-check configs and services]
    J --> K[Record evidence and roll out in waves]
~~~

Limits can be enforced as **data contracts**:

| Item | Example Policy | Meaning |
| --- | --- | --- |
| Lookup JSON size | Max 256 KiB per approved file | Keeps parsing predictable |
| Backends per config | Max 50 in lab | Prevents unbounded config growth |
| Aggregated host group | Approved group only | Prevents scanning entire inventory |
| Render time | Measured on standard runner with budget | Catches regressions |
| Task results | Do not register/log large payloads needlessly | Limits RAM and log growth |
| Facts | Disable when unused; gather only needed subsets | Cuts overhead |
| Test lifecycle | Canary, post-checks, and cleanup | Ensures optimizations do not break systems |

Thresholds like **256 KiB** and **50** are lab examples, not Ansible limits. Base production budgets on real metrics and business requirements. Overly tight caps block valid work; overly loose caps without alerts let performance quietly degrade.

In **AWX/Controller**, track job queue wait time, Execution Environment startup, host connection setup, and task runtime separately. Do not blame Jinja for total Launch-to-Finish latency when queue backlogs or runner contention caused the wait.

## 15. Common Errors and Fixes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| High controller CPU during render | Nested Jinja loops, repeated file parsing | Limit inputs and precompute shared data once |
| Unusual RAM spikes during debug | Dumping `hostvars`, registering huge outputs | Select only needed fields; never serialize everything |
| Still slow despite **`\| length`** | `lookup`/`fileglob` still fetches everything before counting | Filter at source or server-side |
| Jinja **`\| list`** allocates huge memory | Materializing iterators over massive item sets | Narrow data before converting to list |
| Every host waits on the same API | Per-host API lookup | Run once controller-side or cache with suitable TTL |
| Ansible `slurp` spikes RAM | Remote file returned as base64 | Use `stat`/`fetch` or dedicated log shipping |
| Template output changes after optimizing | Data order, filtering, or group membership shifted | Test output, checksums, and review diffs |
| **`run_once`** runs multiple times under `serial` | `run_once` is scoped per batch | Move shared work into a `localhost` play |
| **`gather_facts`** slow across fleet | Gathering unused facts | Use `gather_facts: false` or targeted subset |
| Raising **`forks`** slows runs down | Too many concurrent processes/connections/API calls | Measure inflection point; tune `serial`/`throttle` |
| Oversized CI logs | Looped debug, verbose callbacks, huge failed results | Log selected fields; protect secrets |
| Fact cache yields wrong results | Stale data beyond TTL | Invalidate cache and query live when needed |
| Check mode passes yet deploy fails | Tests used mismatched data/sources or skipped side effects | Validate with real canary post-checks, not check mode alone |
| Controller job slow while Ansible tasks are fast | Queueing, EE startup, worker capacity | Measure each phase independently |
| **`undefined`** variable mapping `hostvars` | Not every host defines the key | Use `default` or assert per-group schemas |
| Optimization compromises security | Caching/logging sensitive data in plaintext for reuse | Classify data, use Vault, `no_log`, strict storage ACLs |

## 16. Hands-On Exercises

**Exercise 1 — Estimate cost.** A play runs on 800 hosts; on each host, a template iterates over **`groups['all']`** and re-parses a 5 MB JSON file. Estimate the potential number of host iterations and file parses, and explain why logical counts alone do not directly equal peak RAM.

**Exercise 2 — Choose where to filter.** An API returns 300,000 records, only 100 of which belong to the target deployment region. Compare filtering at the API versus filtering after loading the full JSON into Jinja. Sketch an API query or pagination flow matching service capabilities.

**Exercise 3 — Guard file lookups.** Write a preflight using **`stat`**, **`assert`**, and **`lookup('file') | from_json`** to reject files over 1 MiB. Explain the TOCTOU limitation between `stat` and `lookup`.

**Exercise 4 — `hostvars`.** Replace a **`debug: var=hostvars`** task with a report printing only hostname, environment, and management IP for canary hosts. Explain how to avoid repeating the report per host using a `localhost` play.

**Exercise 5 — `run_once` and `serial`.** A play uses **`serial: 20`** across 200 hosts with a **`run_once`** task calling a global data API. Predict how many times the task may run and propose how to structure the job so the API is called once per run.

**Exercise 6 — Large template.** A Jinja loop calls **`lookup('file') | from_json`** inside a 1,000-iteration loop. Rewrite it using the preflight parse-once pattern, bounded inputs, and passing a compact list into the template.

**Exercise 7 — `slurp` or `fetch`?** You need to retrieve a 200 MB log file from a managed node for investigation without parsing it inside the play. Compare **`slurp`**, **`fetch`**, **`stat`**, and log shipping in terms of memory, transfer cost, and security.

**Exercise 8 — Benchmark design.** Design a benchmark with 3 before/after runs holding inventory, EE image, dataset, and `forks` constant. List the metrics to capture and the correctness checks that must not be skipped.

**Exercise 9 — `register` in loops.** A task loops over 50,000 items and registers the entire result. Propose how to trim data at the source, batch safely, and explain why **`no_log: true`** does not shrink the registered variable's size.

**Exercise 10 — Performance and security.** A teammate proposes caching all `hostvars`—including secrets—into a plaintext file to speed up runs. Assess the risks and design an approach caching only needed non-secret metadata with TTL, ACLs, and drift checks.

## 17. Key Takeaways for Optimizing Ansible and Jinja

- **Limit data at the source before parsing.** Slicing a list after `lookup` does not undo the cost of loading it.
- **Read `hostvars` by specific host/group and key**, never serializing the entire inventory on every host.
- **Move shared processing to a `localhost` play** when it truly needs to run once; remember **`run_once`** can repeat per **`serial` batch**.
- **Pass validated, compact lists into templates**; avoid repeated `lookup`/JSON parsing inside Jinja loops or task loops.
- **Disable `gather_facts` when unused, avoid `register`/`slurp` on huge payloads, and trim callback output.** **`no_log`** protects logs but does not shrink payload size.
- **`forks`, `serial`, `throttle`, and `batch` control concurrency**, not poor data-processing algorithms.
- **Measure before and after under identical conditions**, tracking time, memory, request counts, host scope, and post-deployment outputs; never assume an optimization worked without measuring.
- **Preserve security checks, idempotency, and post-checks**: a faster playbook that writes bad configs or leaks secrets is not an improvement.

Managing lookups, `hostvars`, and Jinja data boundaries keeps multi-host Ansible runs consistent, cuts wasted CPU/RAM on the control node, and makes scaling predictable as infrastructure grows. Sustainable performance comes from **right-sized inputs, executing in the right place, bounded data, and verified outcomes**.

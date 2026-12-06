# Tuning forks and throttle by Resource Type in Ansible

When Ansible deploys a playbook across many machines, execution speed depends on more than just the number of hosts in the inventory. Each task consumes different resources: checking a file is lightweight; installing packages puts load on repositories and disks; migrations can cause database contention; tasks calling APIs can hit request limits. Using the same parallelism level for everything makes some steps too slow while others overload the control node or shared services.

Ansible provides two primary mechanisms to coordinate workers:

- **`forks`** limits the number of concurrent host-executing workers at the Ansible run level.
- **`throttle`** limits the number of concurrent workers on a specific task or block.

This lesson belongs to the **Orchestration** chapter of the Ansible infrastructure configuration automation module. You will learn the relationship between `forks`, `throttle`, `serial`, and `strategy`; identify constrained resources; choose appropriate concurrency; and measure to tune based on evidence.

## 1. Why tune parallelism levels?

Suppose a play selects 40 web hosts. Each host must gather facts, install packages, render templates, register the node via API, and run health checks. These tasks have different resource profiles:

| Workload type | Easily constrained resource | Risk when concurrency is too high |
| --- | --- | --- |
| Gathering facts and template processing | Control node and target host CPU/RAM | Worker starvation, memory pressure |
| Downloading/installing packages | Network, repository, disk I/O, package locks | Overloaded mirrors, slow transactions |
| DB queries or migrations | Connection pool, CPU/IO, locks | Connection exhaustion, lock contention |
| Asset management API calls | Rate limits, quotas, connection pools | HTTP 429, timeouts, API degradation |
| Copying large files | Bandwidth, storage, disk I/O | Network and storage bottlenecks |
| Restarting services | Application and load balancer capacity | Too many nodes losing serving capacity at once |

The goal of orchestration is to balance **throughput**, protect resources, and contain failure scope. A parallelism level suitable for I/O-bound tasks may be unsuitable for CPU-bound tasks or tasks calling a backend with strict quotas.

## 2. `forks`: run-wide worker limit

`forks` is the number of worker processes Ansible uses to process hosts concurrently. The common default is **5**, unless overridden by configuration or the command line.

Set in `ansible.cfg`:

```ini
[defaults]
forks = 20
```

Or override for a single run:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --forks 12
```

You can inspect which configuration file Ansible reads and which values have changed:

```bash
ansible --version
ansible-config dump --only-changed
```

`ansible --version` displays the detected configuration file path. In CI environments, do not assume every repository/job shares the same `ansible.cfg`.

### `forks` is not the inventory host count

If an inventory has 200 hosts and `forks = 20`, Ansible can still process all 200 hosts in the run; hosts are processed in waves of workers. `forks` limits concurrent workers, not the selected host set.

```text
Inventory: 40 hosts
forks: 10
serial: unset
        │
        ▼
Up to 10 concurrent host workers
        │
        ▼
Finished worker picks up the next host
```

This model is also affected by `serial`, `strategy`, host status, task actions, and connections. Increasing workers will not help if the bottleneck lies in a database, API, or repository.

### Choosing a starting value

Start at a moderate level, then measure control node CPU/RAM, concurrent SSH connections, completion time, backend latency, timeouts, and error rates. Increase workers incrementally when throughput improves and resources have headroom. There is no fixed formula like "forks equals core count times a factor" that fits every workload.

## 3. `throttle`: limiting a single task or block

`throttle` lowers the number of concurrent workers executing a specific task or block, while other tasks can use the overall parallelism limit.

For example, a play has `forks: 20`, but API registration should receive at most three concurrent invocations:

```yaml
- name: Đăng ký node vào inventory service
  ansible.builtin.uri:
    url: https://inventory-api.example.net/v1/nodes
    method: POST
    body_format: json
    body:
      hostname: "{{ inventory_hostname }}"
    status_code:
      - 200
      - 201
  throttle: 3
```

The task allows at most three host workers to execute concurrently within the play's orchestration scope. If 40 hosts are selected, API registration will proceed across multiple turns instead of firing all 40 invocations at once. In real usage, ensure proper endpoints, authentication, request schemas, idempotency, and HTTP 429 handling before targeting a real API.

**`throttle` can only reduce parallelism.** It cannot raise concurrency above limits set by `forks` or `serial`.

| forks | serial | task throttle | Maximum concurrent hosts from these limits |
| ---: | ---: | ---: | ---: |
| 20 | Unset | Unset | About 20 |
| 20 | Unset | 3 | 3 |
| 20 | 5 | Unset | 5 in the batch |
| 20 | 5 | 2 | 2 on the throttled task |
| 4 | Unset | 10 | 4 |
| 20 | 1 | 10 | 1 in the batch |

This table shows general caps; actual active counts may be lower due to remaining hosts, `strategy`, task delegation, or errors.

### Throttle at the block level

You can constrain a group of heavy operations:

```yaml
- name: Nhóm thao tác kiểm tra database
  throttle: 2
  block:
    - name: Kiểm tra schema
      ansible.builtin.command: /usr/local/bin/catalog-db check-schema
      changed_when: false

    - name: Chạy bước migration
      ansible.builtin.command: /usr/local/bin/catalog-db migrate
      register: migration_result
      changed_when: "'updated' in migration_result.stdout"
```

This is a structural example. Real migrations need backups, idempotency, migration locks, timeouts, and recovery plans. `throttle: 2` does not guarantee two hosts will not act on a shared database schema together. If a migration must run strictly once across the system, use a dedicated orchestration step or database-level locking.

## 4. Distinguishing `forks`, `throttle`, `serial`, and `strategy`

| Mechanism | Scope | Question answered |
| --- | --- | --- |
| `forks` | Ansible run | At most how many workers process hosts at the same time? |
| `throttle` | Task or block | At most how many workers may execute a specific step concurrently? |
| `serial` | Play | Into what batch sizes are hosts divided? |
| `strategy` | Play | At what cadence do hosts within a batch advance through tasks? |

### `serial` limits the host batch

```yaml
- name: Rolling update theo lô ba máy
  hosts: webservers
  serial: 3
  tasks:
    - name: Hiển thị host đang xử lý
      ansible.builtin.debug:
        msg: "Đang xử lý {{ inventory_hostname }}"
```

With 10 hosts, `serial: 3` creates batches of up to 3 hosts: 3, 3, 3, and 1. Once the current batch finishes the play, Ansible moves to the next batch. Even if `forks: 20` is set alongside `serial: 3`, the play still has at most three hosts in the current batch.

### `strategy` controls task cadence

`strategy: linear` (the common default strategy) makes hosts in a batch progress through tasks in synchronized lockstep. `strategy: free` allows fast hosts to move to subsequent tasks while other hosts are still processing earlier tasks.

```yaml
- name: Cập nhật cấu hình theo nhịp đồng bộ
  hosts: appservers
  strategy: linear
  serial: 5
  tasks:
    - name: Render cấu hình
      ansible.builtin.template:
        src: app.conf.j2
        dest: /etc/catalog/app.conf
```

With `free`, do not assume every host has completed a check step before another host advances to the next step. `throttle` still caps task concurrency; `strategy` shapes progression across tasks.

## 5. Tuning by resource type

The `throttle` value should be derived from the actually constrained resource, not an arbitrary constant.

### 5.1. Control node CPU and RAM

Tasks processing large templates, inventory data, or plugins can consume CPU/RAM on the control node. Start with moderate `forks` and monitor CPU, memory, processes, and wait times. For CPU-bound tasks, adding workers can increase context switching and RAM usage without improving throughput. For I/O-bound workloads, more workers can help utilize network wait time.

### 5.2. Package managers and repositories

Concurrent package installations put load on repositories/mirrors, caching proxies, networks, and host disk I/O.

```yaml
- name: Cài công cụ nền tảng
  ansible.builtin.package:
    name:
      - curl
      - jq
    state: present
  become: true
  throttle: 5
```

`throttle: 5` limits how many hosts execute the package installation task concurrently. Installing two packages on a single host is still handled by the package manager; `throttle` does not split transactions per package.

If mirrors return timeouts, 503s, or rate limits, lower `throttle` and consider caching/proxies. A host-internal package lock differs from cross-host concurrency limits: `throttle` reduces pressure on mirrors, but does not resolve transactions locked by another process on the same machine.

### 5.3. Databases and connection pools

Query/migration tasks can be constrained by database connection pools, CPU/IO, or locks.

```yaml
- name: Kiểm tra trạng thái database
  ansible.builtin.command: /usr/local/bin/catalog-db check
  changed_when: false
  throttle: 2
```

For schema-changing migrations, `throttle` only limits how many hosts execute concurrently. If the task is in a play of 20 hosts, it can still run sequentially many times. When a migration must run once system-wide, separate it into a dedicated orchestration play, use `run_once` with a clearly understood scope, or enforce tool/database-level migration locking.

### 5.4. Rate-limited APIs

`throttle` reduces how many hosts call a task concurrently, but **does not directly guarantee requests per second**.

```yaml
- name: Đọc metadata node từ API
  ansible.builtin.uri:
    url: "https://inventory-api.example.net/v1/nodes/{{ inventory_hostname }}"
    method: GET
    status_code: 200
  delegate_to: localhost
  throttle: 2
  register: node_info
```

Because the task is delegated to `localhost`, it can still fire once per original host. `throttle: 2` caps concurrent invocations, not spacing between requests. If the API allows 10 requests/second, also consider request duration, retry/backoff, HTTP 429/503, per-token/client quotas, and other jobs calling the same API.

**Concurrency and rate are not the same.** Two concurrent requests that finish rapidly can produce a high request rate; two slow requests can hold connections open longer with a low request rate. Use API metrics and quotas to choose limits. `loop_control.pause` can insert a pause between sequential items on one host, but it is not a global rate limiter.

### 5.5. Storage, network, and file transfers

When copying large artifacts, bottlenecks may be bandwidth, storage backends, disk I/O, or compression/decompression CPU.

```yaml
- name: Phân phối artifact đến host
  ansible.builtin.copy:
    src: artifacts/catalog.tar.gz
    dest: /var/tmp/catalog.tar.gz
    owner: root
    group: root
    mode: '0640'
  throttle: 3
```

For large artifacts across many machines, consider an internal web server/object storage or a dedicated artifact distribution system. Measure throughput, packet loss, latency, and I/O; raising `throttle` can help up to a point before worsening system-wide congestion.

### Suggested limit-selection table

| Resource | Bottlenecks to watch | Starting direction |
| --- | --- | --- |
| Control node CPU/RAM | CPU, memory, worker processes | Moderate `forks`, increase incrementally |
| Repository/package mirror | Requests, bandwidth, timeouts, 5xx | `throttle` on package installation tasks |
| Database connection pool | Active connections, locks, query latency | Low `throttle`; dedicated lock for migrations |
| API rate limit | HTTP 429, quotas, requests/second | `throttle` plus backoff/rate limiter |
| Storage/network | Throughput, IOPS, queue depth | `throttle` on data transfer tasks |
| Rolling service | Capacity, health, error rate | `serial` batches plus health gates |

These suggestions are starting points, not production defaults.

## 6. Interaction with `delegate_to` and `run_once`

Delegation changes where a task runs, not necessarily its original host scope. A task with `delegate_to: localhost` inside a play with `hosts: appservers` still executes for each appserver host unless another mechanism limits it.

```yaml
- name: Gửi trạng thái từng node tới API từ control node
  ansible.builtin.uri:
    url: https://inventory-api.example.net/v1/nodes
    method: POST
    body_format: json
    body:
      hostname: "{{ inventory_hostname }}"
    status_code:
      - 200
      - 201
  delegate_to: localhost
  throttle: 2
```

This task executes on `localhost` for each original host, with up to two concurrent invocations per the `throttle` limit. This is useful when APIs share a token or quota from the control node.

However, another CI job could still call the same API; `throttle` in this play is not a distributed lock. For global quotas, you need a rate limiter or shared coordination mechanism. `run_once: true` is also not a system-wide API cap; in a play with `serial`, a `run_once` task can execute once per batch. If a global step is needed, consider a dedicated `hosts: localhost` play with appropriate idempotency.

## 7. `loop`, `async`, and concurrency

`loop` iterates items sequentially within a task on each host; it does not automatically spawn separate workers per item.

```yaml
- name: Kiểm tra nhiều endpoint
  ansible.builtin.uri:
    url: "{{ item }}"
    method: GET
    status_code: 200
  loop:
    - https://service-a.example.net/health
    - https://service-b.example.net/health
    - https://service-c.example.net/health
```

Items are processed sequentially on each host. `forks` orchestrates hosts and `throttle` limits task workers; neither makes the three items run in parallel.

Ansible supports asynchronous tasks:

```yaml
- name: Chạy job build kéo dài
  ansible.builtin.command: /usr/local/bin/catalog-build
  async: 1800
  poll: 10
```

`async` sets the maximum runtime limit for the job in seconds; `poll` sets how often Ansible checks for results. With `poll: 0`, Ansible launches the job and continues without waiting immediately; afterward, save the job ID and call `ansible.builtin.async_status` to check and collect results. Async does not grant infinite concurrency; jobs remain bounded by workers and system resources. For tasks with side effects, ensure retries do not spawn duplicate jobs.

## 8. Example playbook: global forks, per-task throttle

Suppose a staging group has multiple Linux hosts:
- Global worker limit of at most 12.
- Install packages on at most 4 hosts at once to protect the mirror.
- Call the node registration API on at most 2 hosts at once.
- Remaining configuration tasks use the general limit.

`ansible.cfg`:

```ini
[defaults]
forks = 12
```

`playbooks/configure-app.yml`:

```yaml
---
- name: Cấu hình ứng dụng trên nhóm staging
  hosts: appservers
  become: true
  gather_facts: true
  strategy: linear
  serial: 8

  tasks:
    - name: Cài công cụ cơ bản
      ansible.builtin.package:
        name:
          - curl
          - jq
        state: present
      throttle: 4

    - name: Đăng ký node vào inventory service
      ansible.builtin.uri:
        url: https://inventory-api.example.net/v1/nodes
        method: POST
        body_format: json
        body:
          hostname: "{{ inventory_hostname }}"
          os: "{{ ansible_facts['distribution'] }}"
        status_code:
          - 200
          - 201
      delegate_to: localhost
      throttle: 2

    - name: Tạo thư mục ứng dụng
      ansible.builtin.file:
        path: /opt/catalog
        state: directory
        owner: catalog
        group: catalog
        mode: '0750'

    - name: Bảo đảm dịch vụ đang chạy
      ansible.builtin.service:
        name: catalog
        state: started
        enabled: true
```

Explanation:
- `forks = 12` sets the global worker cap for the run.
- `serial: 8` creates batches of up to eight hosts.
- The package task's `throttle: 4` limits it to four concurrent hosts.
- The API task's `throttle: 2` limits it to two concurrent invocations; it executes on the control node while remaining tied to each original host.
- The file/service tasks have no separate `throttle`, though they remain bounded by `forks` and `serial`.

Because each batch has only eight hosts, `serial` caps standard tasks at up to eight hosts; the two hotspot tasks are capped lower. This is a structural example, not a production-ready playbook. The API needs secure authentication, idempotency, timeouts/backoff, and 429 handling; packages need valid repositories; the `catalog` service must exist. Do not print tokens to output, and use Vault/secret managers along with `no_log` appropriately.

## 9. Measure and adjust instead of guessing

A sound configuration should be grounded in workload data.

### Step 1: Record a baseline

Monitor:
- Total runtime.
- Control node and managed node CPU/RAM.
- Concurrent SSH connections.
- API latency, timeouts, and HTTP 429/503 responses.
- Repository throughput, transaction times, and lock errors.
- Database active connections, lock waits, and query latency.
- Network throughput, disk I/O, and queue depth.
- Failed or unreachable host/task counts.

### Step 2: Change one limit at a time

1. Run with `forks` at 5 and default `throttle`; record baseline.
2. Increase `forks` to 8 while keeping other factors constant.
3. If the control node is healthy but the API returns 429, set a lower `throttle` on the API task.
4. If the repository handles the load well, test increasing package `throttle`.
5. Check whether throughput improved and shared services remained stable.

Changing multiple parameters simultaneously makes root-cause analysis difficult. Document measured configurations so you can revert to a stable level.

### Step 3: Stop increasing when saturation signals appear

- Throughput stops improving or drops as workers increase.
- CPU nears saturation, or memory pressure/swap climbs.
- Request latency, timeouts, or 429s increase.
- Repositories/mirrors emit 5xx errors or lock contention.
- Databases run out of connections or experience prolonged lock waits.
- Hosts lose connectivity or service health degrades.

When these signs appear, lower concurrency and investigate the bottleneck. Excessive retries can trigger a retry storm.

Measurement template:

| Trial | Forks | API Throttle | Package Throttle | Duration | Errors/latency | Conclusion |
| --- | ---: | ---: | ---: | --- | --- | --- |
| Baseline | 5 | — | — | Fill measurement | Fill measurement | Reference point |
| Test 1 | 8 | — | — | Fill measurement | Fill measurement | Worker impact |
| Test 2 | 8 | 2 | — | Fill measurement | Fill measurement | API more stable? |
| Test 3 | 8 | 2 | 4 | Fill measurement | Fill measurement | Mirror handles load? |

This is a recording template, not measured benchmark results. Do not treat example numbers as capacity guarantees.

## 10. Safety checks before running many workers

Before raising concurrency, verify:

1. **Inventory:** are the hosts, groups, and environment accurate? Dynamic inventories can change host counts between runs.
2. **Permissions and credentials:** multiple workers may share a token; scopes and quotas must be clear.
3. **Idempotence:** can tasks re-run without creating duplicate records or resources?
4. **Shared resources:** are multiple hosts writing to the same database, file, API record, or storage path?
5. **Locking:** does the backend lock properly? `throttle` is not a distributed lock.
6. **Timeouts/retries:** is backoff configured? Avoid simultaneous retries after timeouts.
7. **Failure policy:** should `any_errors_fatal`, `max_fail_percentage`, or `serial` be used to halt waves?
8. **Observability:** are metrics/logs sufficient without exposing secrets?
9. **Rollback:** if the first batch fails or leaves partial changes, how do you recover?
10. **Canary:** was it tested on a small group before scaling out?

`throttle` caps execution within a single playbook, not system-wide locking. If two pipelines run concurrently, each may permit two concurrent API tasks, yielding four or more total invocations. Global quotas require coordination at the API/job queue or service layer.

### Combining `--limit` and `serial`

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-app.yml --limit app01 --check --diff
```

`--limit` narrows the selected host set; `serial` splits that set into batches; `forks` and `throttle` cap executing workers. These four mechanisms do not replace one another. `--check` only simulates within module-supported bounds; `--diff` can expose sensitive data if templates contain secrets.

## 11. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Raising `forks` does not speed up the playbook | Bottleneck is in API, DB, repository, or network | Measure bottlenecks before adding workers |
| API returns HTTP 429 | Too many requests or quota exceeded | Throttle, backoff, and quota management |
| `throttle: 5` but only two workers appear | Low `forks`, small `serial`, few hosts, or waiting tasks | Inspect all active limits |
| `throttle: 20` but only eight hosts run | `serial: 8` or `forks: 8` is constraining | Calculate effective concurrency |
| Package task is slow despite idle control node | Mirror or disk I/O is the bottleneck | Lower/tune `throttle`, use mirror/cache |
| Migration runs multiple times on shared database | Task executes per host | Orchestrate once and enforce migration locks |
| Delegated API call still generates many requests | Delegation does not remove per-original-host fan-out | Throttle the task or use a separate `localhost` play |
| `run_once` repeats in later batches | `serial` is set; `run_once` can execute per batch | Move global steps to a separate play |
| API still exceeds quota despite small `throttle` | Other jobs call the API or one invocation sends multiple requests | Rate-limit at the service layer |
| Raising `throttle` causes SSH errors | Bastion/SSH server faces too many sessions | Lower workers or scale capacity carefully |
| Retries worsen overload | Simultaneous retries without backoff | Cap retries and add backoff |
| Assuming `throttle` parallelizes per loop item | Loops process items per task on each host | Distinguish host concurrency from item loops |

## 12. Practice exercises and self-check questions

### Practice 1: observing forks

Use a lab inventory of 10 test hosts with `debug` or lightweight read tasks. Run sequentially:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect.yml --forks 2

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect.yml --forks 5

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect.yml --forks 10
```

Record duration, CPU/RAM, and connection counts. With very lightweight tasks, differences may be minor; the objective is understanding worker limits.

### Practice 2: throttling a single task

1. Keep `forks = 8`.
2. Create a status-reading task across 10 hosts.
3. Add `throttle: 2`.
4. Compare against an unthrottled task.
5. Set `serial: 4` and predict maximum concurrency.
6. Observe which limit dominates.

Do not generate load against real databases/APIs/repositories for this exercise.

### Practice 3: orchestrating by resource type

Design a playbook simulating three task groups: package installation with `throttle: 4`; read-only API call with `throttle: 2`; local config generation on each host without a dedicated throttle. Explain why each limit was chosen, add timestamps, and record a baseline. When moving to staging, confirm quotas, host scope, and recovery plans.

### Self-check questions

**1. What does `forks` control?**  
It limits how many Ansible workers process hosts concurrently at the run level.

**2. What does `throttle` control?**  
It limits how many concurrent workers execute a specific task or block; it only reduces parallelism allowed by higher-level caps.

**3. Does `throttle: 2` mean the entire play only runs on two hosts?**  
No. It applies only to the task/block where it is declared; other tasks can still use workers up to general limits.

**4. With `forks = 20`, `serial = 5`, and `throttle = 2`, at most how many hosts can the throttled task run on simultaneously?**  
At most two hosts. Tasks without a separate throttle are limited by the five-host batch.

**5. Does raising `forks` solve an API rate limit?**  
No. It can increase concurrent invocations. Throttle the API task, add backoff, and manage quotas.

**6. Does `delegate_to: localhost` mean an API is called only once?**  
No. The task can still run once per original host; you need `throttle` or a separate orchestration play.

**7. Does `loop` run each item in parallel according to `forks`?**  
Not by default. Loops process items per host; `forks` orchestrates hosts.

**8. How do `serial` and `throttle` differ?**  
`serial` divides hosts into play batches; `throttle` limits concurrency for a task or block.

**9. Does throttling a migration down to 1 guarantee it runs only once system-wide?**  
No. The task can still run sequentially on every host; you need a one-time orchestration step or a migration lock.

**10. How do you choose appropriate `forks`/`throttle` values?**  
Start from a safe baseline, measure throughput, latency, errors, and control-node/backend resources; tune incrementally based on metrics.

Concurrency orchestration in Ansible is not a contest to set the highest worker count. **`forks` sets the run's overall pace, `throttle` protects bottlenecked tasks, `serial` limits host batches, and `strategy` defines task progression cadence.** Pick each limit according to the resource actually consumed, test in a controlled environment, and observe the system before scaling out. This approach helps playbooks achieve solid throughput while preserving consistency, error control, and infrastructure stability.

## Official References

- [Ansible — Controlling playbook execution: strategies and more](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — Configuration settings: DEFAULT_FORKS](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html#default-forks)
- [Ansible — ansible-playbook command line: --forks](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html)
- [Ansible — Delegation and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)
- [Ansible — Loops and loop control](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html)
- [Ansible — Asynchronous actions and polling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_async.html)

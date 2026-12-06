# Running Long-Duration Tasks with async, poll, and async_status in Ansible

## 1. Why run tasks asynchronously?

Many Ansible tasks finish quickly: creating directories, copying templates, installing small packages, or starting a service. However, some operations can take several minutes, such as system upgrades, database migrations, downloading large artifacts, building applications, or indexing data.

By default, Ansible executes a task on the target host and waits for the result. For long-running tasks, waiting can cause SSH connections or intermediate network timeouts to expire, or hold the play on a single task longer than desired.

**Asynchronous actions** allow Ansible to start an operation on the managed host and manage waiting explicitly. Three components must be understood:

- `async`: maximum runtime limit for the asynchronous job, in seconds.
- `poll`: how Ansible checks job status and waits for completion.
- `ansible.builtin.async_status`: queries the status or result of a job using its job ID (JID).

Two common usage patterns:

1. **Wait for completion within the task:** set `async` greater than 0 and `poll` greater than 0. Ansible launches the job and polls periodically until completion or timeout.
2. **Launch and continue:** set `async` greater than 0 and `poll: 0`. Ansible returns a JID immediately without waiting for completion; a later task uses `async_status` to track progress.

~~~mermaid
flowchart TD
    A["Potentially long-running task"] --> B{"Choose poll"}
    B -->|"poll > 0"| C["Start async job"]
    C --> D["Ansible waits and polls periodically"]
    D --> E{"Job finished?"}
    E -->|"Not yet"| D
    E -->|"Yes or timed out"| F["Return task result"]
    B -->|"poll = 0"| G["Start job and receive JID"]
    G --> H["Play continues to other tasks"]
    H --> I["async_status with JID"]
    I --> J{"finished?"}
    J -->|"Not yet"| K["Wait then poll again"]
    K --> I
    J -->|"Done"| L["Read result, handle errors"]
~~~

Async does not turn every module into an independent background service on the control node. Ansible still starts a process on the managed host and needs valid connectivity to retrieve status during polling.

## 2. Two core parameters: async and poll

### 2.1. async: job time limit

`async` declares the maximum number of seconds the operation is allowed to run:

~~~yaml
- name: Chạy công việc cập nhật trong tối đa 1800 giây
  ansible.builtin.command: /usr/local/bin/update-index
  async: 1800
  poll: 10
~~~

In this example:
- The job is allowed to run for up to 30 minutes.
- Ansible checks status roughly every 10 seconds.
- If the job finishes early, Ansible receives the result and moves to the next task.
- If the `async` limit expires before the job completes, the job is considered timed out by Ansible's async mechanism.

`async` is a job limit, not a single SSH connection timeout. Setting it too short terminates or times out the job before completion; setting it too long allows a stalled process to linger longer than expected.

### 2.2. poll: how Ansible waits for results

| Value | Behavior |
|---|---|
| `poll` greater than 0 | Ansible waits and checks status periodically; the task ends when the job finishes or times out |
| `poll: 0` | Launches and returns immediately; the play continues without waiting for the job |
| `poll` omitted when `async` is set | Ansible uses a positive default value (typically 10 seconds) to wait |

A small `poll` detects completion sooner but generates more checks and traffic. A large `poll` delays noticing when the job ends. When running multiple jobs in parallel or interleaving independent tasks, `poll: 0` is more useful, though the author must track the JID explicitly.

### 2.3. Distinguishing timeout types

| Setting | What does it control? |
|---|---|
| Task `async` | Maximum time an async job is allowed to run |
| Task `poll` | Interval between checks while Ansible is waiting |
| `retries` and `delay` | Number of attempts and pause between attempts in a polling task |
| Connection/SSH timeout | Limits for connections and network operations per configuration |

Raising `async` does not automatically fix SSH, proxy, or firewall timeouts. Ansible still needs the initial connection and must query status when polling.

## 3. Pattern 1: async with positive poll to wait for completion

This is the simplest pattern when a task needs more time to run while the playbook still must **wait for its result before moving to the next task**.

~~~yaml
---
- name: Làm mới chỉ mục tìm kiếm
  hosts: search
  become: true
  tasks:
    - name: Chạy lệnh cập nhật chỉ mục
      ansible.builtin.command: /usr/local/bin/rebuild-search-index
      async: 1800
      poll: 15
      register: rebuild_result

    - name: Hiển thị kết quả sau khi job kết thúc
      ansible.builtin.debug:
        var: rebuild_result
~~~

The first task is permitted to run up to 1800 seconds. Ansible polls approximately every 15 seconds and proceeds to the `debug` task only once the final result arrives or the task fails/times out.

`register` stores the task result in a per-host variable. With a positive `poll`, this variable typically holds the final result data, including status and module output. Exact structure varies by module, so inspect actual output in a test environment.

Choose positive `poll` when subsequent tasks depend directly on the result, no other work needs to run while the job executes, and a straightforward sequential playbook is preferred.

## 4. Pattern 2: poll: 0 to launch and continue

When a long-running task can execute alongside other work, use `poll: 0`. Ansible returns a JID immediately after starting the job.

~~~yaml
- name: Bắt đầu cập nhật chỉ mục
  ansible.builtin.command: /usr/local/bin/rebuild-search-index
  async: 1800
  poll: 0
  register: rebuild_job
~~~

The registered result typically includes the `ansible_job_id` field. The JID identifies the job on the host that launched it. Keep the JID unchanged and do not synthesize substitute values.

~~~yaml
- name: Bắt đầu cập nhật chỉ mục
  ansible.builtin.command: /usr/local/bin/rebuild-search-index
  async: 1800
  poll: 0
  register: rebuild_job

- name: Ghi nhận job đã bắt đầu
  ansible.builtin.debug:
    msg: "Đã gửi job cập nhật trên {{ inventory_hostname }}"

- name: Làm tác vụ độc lập trong lúc job chạy
  ansible.builtin.command: /usr/local/bin/check-local-disk
  changed_when: false
~~~

Subsequent tasks can run before the async job finishes. Do not read outputs or consume resources being produced by the job until you confirm it has completed.

**Important:** `poll: 0` does not wait for the job to finish and report failures inside the launch task. It only starts the job and returns a JID. Without calling `async_status` or using another tracking mechanism, the playbook can exit while the job is still running.

## 5. Tracking jobs with async_status

The `ansible.builtin.async_status` module queries job status. It requires the JID returned at launch and must run in the context of the host that started the job.

~~~yaml
- name: Khởi chạy công việc dài
  ansible.builtin.command: /usr/local/bin/rebuild-search-index
  async: 1800
  poll: 0
  register: rebuild_job

- name: Chờ job hoàn tất và lấy kết quả
  ansible.builtin.async_status:
    jid: "{{ rebuild_job.ansible_job_id }}"
  register: rebuild_status
  until: rebuild_status.finished | default(false)
  retries: 180
  delay: 10
~~~

Meaning:
- `jid` receives the job ID saved in `rebuild_job`.
- `register` captures the check's result.
- `until` instructs Ansible to retry until the completion condition evaluates true.
- `retries` caps the number of attempts.
- `delay` sets the wait interval between attempts.

180 retries with a 10-second delay yields roughly 30 minutes of waiting, excluding the time each check itself takes. Keep `async: 1800` and total polling duration consistent. If `retries` exhausts before the job finishes, the tracking task fails; that does not mean the remote job is automatically terminated right away.

### Verify success, not merely completion

~~~yaml
- name: Xác nhận lệnh cập nhật kết thúc thành công
  ansible.builtin.assert:
    that:
      - rebuild_status.finished | bool
      - rebuild_status.rc | default(1) == 0
    fail_msg: "Job cập nhật chỉ mục thất bại trên {{ inventory_hostname }}"
~~~

`finished: true` indicates the job ended, which could mean success or failure. For `command` or `shell`, inspect `rc` and error output. For other modules, verify the corresponding result fields rather than assuming every result has `rc`.

## 6. Running across multiple hosts: fan-out then fan-in

A common scenario is refreshing data on multiple machines, then continuing only once each host has completed.

~~~yaml
---
- name: Chuẩn bị dữ liệu trên nhóm worker
  hosts: workers
  gather_facts: false
  tasks:
    - name: Khởi chạy cập nhật dữ liệu nền
      ansible.builtin.command: /usr/local/bin/refresh-worker-data
      async: 2400
      poll: 0
      register: refresh_job

    - name: Thu thập trạng thái job vừa khởi chạy
      ansible.builtin.async_status:
        jid: "{{ refresh_job.ansible_job_id }}"
      register: refresh_status
      until: refresh_status.finished | default(false)
      retries: 240
      delay: 10

    - name: Kiểm tra mã thoát
      ansible.builtin.assert:
        that:
          - refresh_status.finished | bool
          - refresh_status.rc | default(1) == 0
        fail_msg: "Refresh dữ liệu thất bại trên {{ inventory_hostname }}"
~~~

Each host gets its own JID. Each host must track the exact job it launched.

If you want to **launch the job on all hosts first and then wait**, split into two plays. The first play only starts async jobs; the second play polls status. Registered variables attach per host and remain accessible via `hostvars` in the next play of the same run.

~~~yaml
---
- name: Khởi chạy trên tất cả worker
  hosts: workers
  gather_facts: false
  tasks:
    - name: Gửi job làm mới dữ liệu
      ansible.builtin.command: /usr/local/bin/refresh-worker-data
      async: 2400
      poll: 0
      register: refresh_job

- name: Chờ job của từng worker
  hosts: workers
  gather_facts: false
  tasks:
    - name: Theo dõi job đã khởi chạy ở play trước
      ansible.builtin.async_status:
        jid: "{{ hostvars[inventory_hostname]['refresh_job']['ansible_job_id'] }}"
      register: refresh_status
      until: refresh_status.finished | default(false)
      retries: 240
      delay: 10

    - name: Xác nhận job thành công
      ansible.builtin.assert:
        that:
          - refresh_status.finished | bool
          - refresh_status.rc | default(1) == 0
        fail_msg: "Worker {{ inventory_hostname }} refresh không thành công"
~~~

The second play must target the same host scope; if a host was not selected in the first play, the job/JID will be missing. Keep the host scope consistent or handle missing JIDs explicitly.

## 7. Loops, multiple JIDs, and concurrency limits

When combining a loop with an async task using `poll: 0`, each item starts a job and registered results are collected in a `results` list. Each entry typically holds the original item plus its own JID. Do not reuse one JID across all items.

~~~yaml
- name: Khởi chạy các job nén độc lập
  ansible.builtin.command:
    argv:
      - /usr/bin/tar
      - -czf
      - "/var/tmp/{{ item }}.tar.gz"
      - -C
      - /srv/data
      - "{{ item }}"
  loop:
    - customers
    - orders
    - reports
  async: 3600
  poll: 0
  register: archive_jobs
~~~

After the task, monitor each JID by looping over `archive_jobs.results` or splitting tracking per JID with `include_tasks`. When combining loops with `until`, understand how your Ansible version evaluates loop task results; inspect the actual `results` structure and verify every job rather than relying only on overall task status.

With multiple independent JIDs, a dedicated included task file tracking each JID handles per-job results clearly. Never reference an uncreated included task file; create that file in the project and pass the corresponding JID.

**Resource limits:** three concurrent `tar` processes are not always faster than sequential runs. They can contend for CPU, disk, and I/O. Cap concurrent jobs based on host capacity, and limit concurrent hosts using `strategy` or `serial` where appropriate.

## 8. Idempotence and avoiding duplicate job launches

One risk with async is **launching a new job on every playbook run**, even while an earlier job is still running. This can lead to:
- The same migration running multiple times.
- Two processes writing to the same file or database.
- Excessive CPU, RAM, and I/O consumption.
- Later runs overwriting earlier runs' results.

The `command` module does not make arbitrary programs idempotent on its own. Before running async, design safeguards so duplicate jobs are not spawned:
- The program holds an exclusive lock or detects an active run.
- Check target state before launching.
- Use markers, database state, or application APIs where appropriate.
- Set sensible timeouts and provide a way to tell if an old job finished.
- Do not put `retries` on a launch task in a way that accidentally spawns multiple independent processes.

Example checking a marker before launching:

~~~yaml
- name: Kiểm tra marker hoàn thành
  ansible.builtin.stat:
    path: /var/lib/example-app/index-ready
  register: index_marker

- name: Chỉ khởi chạy rebuild khi marker chưa tồn tại
  ansible.builtin.command: /usr/local/bin/rebuild-index
  async: 1800
  poll: 0
  register: rebuild_job
  when: not index_marker.stat.exists
~~~

This is a basic check. For jobs that can fail midway, create the marker only after verifying success. If concurrent runs can happen, a simple marker check has a race condition; enforce locking at the application or orchestration layer.

For read-only check tasks, set `changed_when: false`. Do not set it on tasks launching jobs that actually modify data just to keep output "green"; that suppresses important change signals.

## 9. Timeouts and error handling

Keep these distinct:
- `async` caps how long the job itself is allowed to run.
- `retries` and `delay` cap how long Ansible waits for the `until` condition.
- Connection timeouts affect launching or polling status over the connection.
- A job can keep running after polling exhausts `retries` if the `async` limit has not expired and nothing terminates the job.

When polling runs out of retries, do not assume the job has stopped. Query the JID again or perform an intentional stop according to your system's mechanisms.

A tracking task can detect:
- The job has not finished yet.
- The job exited with a non-zero return code.
- The JID no longer exists or its status file is unreadable.
- The host lost connectivity while checking status.
- The job was terminated by the `async` time limit.

Keep the JID and hostname in operational logs. For critical tasks, record program version, start time, timeout, and error output in a protected location.

In multi-host plays, one host failing does not necessarily stop other hosts immediately. Depending on `serial`, `max_fail_percentage`, and `strategy`, Ansible may continue processing remaining hosts. If all hosts must succeed before the next step, add explicit fan-in assertions and handle hosts with missing JIDs or failures.

Do not attach `ignore_errors: true` to async tasks and proceed with a rollout as if they succeeded. If failures on a subset of hosts are acceptable, define explicit criteria and report those hosts clearly.

## 10. Cleaning up async state after completion

Job state is stored in the async cache directory on the managed host (typically under the executing user's home directory, depending on configuration). The JID and status file let `async_status` query results.

In supported versions, `ansible.builtin.async_status` provides `mode: cleanup` to remove the status file of a known job:

~~~yaml
- name: Dọn file trạng thái sau khi đã lưu kết quả
  ansible.builtin.async_status:
    jid: "{{ refresh_job.ansible_job_id }}"
    mode: cleanup
  register: cleanup_result
~~~

Run cleanup **only after** reading and recording the result. Cleanup deletes state by JID; it is not a way to kill a running process. Check `ansible-doc ansible.builtin.async_status` for your installed version because supported options may vary.

Do not arbitrarily delete the entire async cache directory via filesystem operations while other jobs are active; doing so can prevent Ansible from tracking running jobs.

A sensible workflow:
1. Launch and register the JID.
2. Poll until completion.
3. Verify exit code and application state.
4. Save required logs or metrics.
5. Clean up async state if policy requires it.

If the job failed, preserve enough diagnostic data before cleaning up.

## 11. Limitations and considerations when using async

| Scenario | Consideration |
|---|---|
| Module does not support async | Not every module supports it; check module documentation |
| Check mode (`--check`) | Async tasks are not fully supported in check mode; do not use it to simulate background jobs |
| Playbook finishes with `poll: 0` | Jobs may continue running; a tracking mechanism is required |
| Control node loses connectivity | Launched jobs may keep running on the host; keep JID to re-query if possible |
| Host reboots | Processes and status files depend on OS and launch behavior; do not assume automatic continuation |
| `become` | Jobs run under the configured user context; async cache path and permissions may differ |
| Async across multiple hosts | Each host has its own JID; query the right JID on the right host |
| Using `loop` | Each item can have its own JID; match results to the right item |
| Handlers | Do not notify handlers before job completion if handlers depend on the job's result |
| `serial`/`strategy` | Affects how many hosts launch concurrently and fan-out/fan-in ordering |

Async suits host-level task processes; it does not replace durable workflow systems such as queues, schedulers, or long-lived stateful orchestrators.

## 12. Hands-on lab: running a local job and querying its JID

This lab creates a marker file inside a project directory on `localhost`. No SSH or root privileges are needed.

Create `async-lab.yml`:

~~~yaml
---
- name: Học async và async_status trên localhost
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    lab_dir: "{{ playbook_dir }}/async-lab"
  tasks:
    - name: Tạo thư mục lab
      ansible.builtin.file:
        path: "{{ lab_dir }}"
        state: directory
        mode: '0750'

    - name: Khởi chạy tác vụ có thời gian chạy ngắn
      ansible.builtin.command:
        argv:
          - /bin/sh
          - -c
          - "sleep 5 && printf 'completed\n' > '{{ lab_dir }}/result.txt'"
      async: 60
      poll: 0
      register: lab_job

    - name: Hiển thị JID đã nhận
      ansible.builtin.debug:
        msg: "Job ID: {{ lab_job.ansible_job_id }}"

    - name: Chờ job hoàn tất
      ansible.builtin.async_status:
        jid: "{{ lab_job.ansible_job_id }}"
      register: lab_status
      until: lab_status.finished | default(false)
      retries: 12
      delay: 2

    - name: Xác minh mã thoát
      ansible.builtin.assert:
        that:
          - lab_status.finished | bool
          - lab_status.rc | default(1) == 0
        fail_msg: "Tác vụ thực hành không hoàn tất thành công"

    - name: Đọc tệp kết quả sau khi job hoàn tất
      ansible.builtin.command:
        argv:
          - /bin/cat
          - "{{ lab_dir }}/result.txt"
      register: lab_output
      changed_when: false

    - name: Hiển thị nội dung
      ansible.builtin.debug:
        var: lab_output.stdout
~~~

Run on a Linux/WSL control node with Ansible:

~~~bash
ansible-playbook -i 'localhost,' -c local async-lab.yml --syntax-check
ansible-playbook -i 'localhost,' -c local async-lab.yml
~~~

The task uses `/bin/sh`, `sleep`, and `printf`, so it targets Unix-like environments. On a Windows control node or Windows managed host, use compatible commands and connections/modules instead of these Unix commands as-is.

Expected results:
- The launch task returns a JID immediately.
- The `debug` task displays the JID.
- `async_status` polls until `finished` is true.
- The assertion confirms an exit code of 0.
- The file-reading task observes the content `completed`.

You can change `sleep 5` to `sleep 20` to observe wait times. Setting `async: 5` may cause the job to time out before the command finishes; test only in a learning directory, never arbitrarily in production.

## 13. Production async design checklist

Before using async for migrations, backups, upgrades, or builds, answer:

1. **Is the job safe to re-run?** If not, what locking mechanism prevents duplicate launches?
2. **What is a sensible `async` limit?** Has runtime been measured in a representative environment with headroom?
3. **Do you need synchronous polling or `poll: 0`?** Do subsequent tasks depend on the result, or can independent work run?
4. **Where is the JID stored?** Per-host `register` variable or a controlled orchestration system?
5. **What happens when polling exhausts retries?** Will you keep checking, stop the rollout, or intervene on the job?
6. **How is success determined?** Is `finished` enough, or must `rc`, output files, and health checks be verified?
7. **Is cleanup needed?** When is job state deleted, and have required logs been saved?
8. **What is the concurrency cap?** How many hosts/jobs can run simultaneously without saturating resources?
9. **Is the job affected by reboots, `become`, or lost connections?** What is the recovery and status-query plan?
10. **Does the module support async?** Have you checked module documentation and your installed Ansible version?

Use a positive `poll` when waiting for results inside the same task; use `poll: 0` when launching jobs to proceed with other work. In both cases, set sensible timeouts, preserve the JID, verify outcomes, handle errors, and clean up state under an explicit procedure.

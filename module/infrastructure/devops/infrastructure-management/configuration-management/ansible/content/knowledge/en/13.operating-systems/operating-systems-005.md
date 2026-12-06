# Scheduling Cron Jobs or Timers with Appropriate Modules in Ansible

## 1. The Scheduling Problem

Servers routinely need scheduled jobs: backups, temporary file cleanup, data synchronization, certificate renewal, or report generation. When managing multiple machines with Ansible, schedules must be declared in a way that is repeatable, verifiable, and avoids creating duplicate entries on subsequent runs.

On Linux, two common mechanisms are **cron** and **systemd timers**:

- **Cron** manages schedules in a user's or system's crontab. Ansible provides the dedicated module `ansible.builtin.cron`.
- **systemd timer** is a systemd unit that typically activates a service unit. Ansible deploys `.timer` and `.service` files using `template` or `copy`, then uses `ansible.builtin.systemd_service` to reload, enable, and start the timer.

Cron works well for simple schedules and offers broad compatibility. A systemd timer is ideal when machines run systemd and need jobs managed like services—tracking status via the journal, attaching dependencies, catching up on missed `OnCalendar` schedules, or adding randomized delays to reduce simultaneous load.

## 2. Choosing Cron or a systemd Timer?

| Criterion | Cron | systemd timer |
|---|---|---|
| Schedule definition | Crontab line | `.timer` unit activating a `.service` |
| Ansible module | `ansible.builtin.cron` | `template`/`copy` + `ansible.builtin.systemd_service` |
| Logs | Depends on cron daemon, syslog, and script | Unit status and service journal |
| Catch-up when machine was off | Does not catch up by default | Can use `Persistent=true` with `OnCalendar` |
| Dependencies / service properties | Usually handled inside the script | Can use systemd dependencies and service properties |
| Prerequisites | Functioning cron implementation | Machine running systemd supporting required features |

There is no single choice for every machine. Do not install systemd timers inside containers or on systems not running systemd merely to share one playbook.

~~~mermaid
flowchart TD
    A["Need to run a periodic task"] --> B{"Does the managed node have systemd?"}
    B -->|"No"| C["Cron or platform scheduler"]
    B -->|"Yes"| D{"Need service unit, journal,<br/>dependencies, or Persistent?"}
    D -->|"Yes"| E["systemd timer + service"]
    D -->|"No"| F{"Is Cron the operational standard?"}
    F -->|"Yes"| G["ansible.builtin.cron"]
    F -->|"No"| E
    C --> H["Verify user, timezone,<br/>environment, and logs"]
    E --> H
    G --> H
~~~

## 3. Managing Cron with the Dedicated Module

### 3.1. Crontab Line Structure

A traditional crontab has five time fields:

~~~text
minute hour day month weekday command
~~~

Example:

~~~cron
15 2 * * * /usr/local/sbin/backup-db
~~~

This schedule runs at 02:15 daily according to how cron interprets time on the target machine. Verify the managed node's timezone; do not assume all machines use UTC or the same local time.

| Expression | Common meaning |
|---|---|
| `0 * * * *` | Top of every hour |
| `30 1 * * *` | Every day at 01:30 |
| `*/10 * * * *` | Every 10 minutes |
| `0 3 * * 0` | Sunday at 03:00 on common cron implementations; 0 or 7 typically represents Sunday |
| `@reboot` | When the cron implementation handles startup events |

Cron has specific rules when both day-of-month and day-of-week are set simultaneously. Consult the target platform's cron implementation documentation rather than guessing.

### 3.2. Creating a Named Schedule

Example playbook `cron-backup.yml`:

~~~yaml
---
- name: Schedule daily backup
  hosts: database
  become: true
  tasks:
    - name: Check that backup script exists
      ansible.builtin.stat:
        path: /usr/local/sbin/backup-db
      register: backup_script

    - name: Stop if backup script is missing
      ansible.builtin.assert:
        that:
          - backup_script.stat.exists
          - backup_script.stat.isreg
        fail_msg: "Backup script not found"

    - name: Schedule backup at 02:15 for root
      ansible.builtin.cron:
        name: "backup database"
        user: root
        minute: "15"
        hour: "2"
        job: "/usr/local/sbin/backup-db >> /var/log/backup-db.log 2>&1"
        state: present
~~~

`ansible.builtin.cron` manages an entry identified by `name` in the user's crontab. When re-run, the module updates the managed entry rather than appending a duplicate line. This provides idempotence compared to using `shell` to append manually to a crontab.

The example assumes the `database` group exists in inventory, the script is already deployed and executable, `root` is allowed to own the schedule, and the log directory exists with a rotation policy. In production, also manage the script's content, owner, mode, and dependencies; checking `stat.exists` is only one step.

### 3.3. Weekday or Special-Time Schedules

~~~yaml
- name: Schedule report on Mondays at 06:30
  ansible.builtin.cron:
    name: "weekly report"
    user: report
    minute: "30"
    hour: "6"
    weekday: "1"
    job: "/usr/local/bin/weekly-report"
    state: present

- name: Run initialization at boot via cron
  ansible.builtin.cron:
    name: "boot initialization"
    user: root
    special_time: reboot
    job: "/usr/local/sbin/initialize-host"
    state: present
~~~

`special_time` supports options such as `reboot`, `hourly`, `daily`, `weekly`, `monthly`, and `yearly`. Check module documentation for your Ansible version. For platform initialization, cloud-init or a service unit may be more suitable.

### 3.4. The Cron Environment

Cron does not run in an interactive terminal session. `PATH`, `HOME`, locale, working directory, and environment variables may differ. Use absolute paths and set required environment variables.

~~~yaml
- name: Set PATH for report user's crontab
  ansible.builtin.cron:
    name: "PATH"
    env: true
    user: report
    job: "/usr/local/bin:/usr/bin:/bin"
    state: present

- name: Schedule daily report
  ansible.builtin.cron:
    name: "daily report"
    user: report
    minute: "0"
    hour: "7"
    job: "/usr/local/bin/daily-report"
    state: present
~~~

With `env: true`, the variable name goes in `name` and its value in `job`. Environment lines apply to matching entries that follow in the same crontab. Never put tokens or passwords directly into crontabs where they could leak via configuration, backups, or logs; use Vault/secret managers and proper access permissions.

### 3.5. Removing a Schedule

~~~yaml
- name: Remove old backup schedule
  ansible.builtin.cron:
    name: "backup database"
    user: root
    state: absent
~~~

Remove the specific entry by identifier. Do not run `crontab -r` when you only want to remove one schedule, as that wipes entries managed by other teams as well.

## 4. Managing systemd Timers with Unit Files

### 4.1. Relationship Between Timer and Service

A systemd timer typically activates a corresponding service unit. For example, `cleanup.timer` triggers `cleanup.service`: the service describes **what to do**, and the timer describes **when to run**.

~~~mermaid
flowchart TD
    A["systemd manages cleanup.timer"] --> B["OnCalendar time reached"]
    B --> C["Triggers cleanup.service"]
    C --> D["ExecStart runs script"]
    D --> E["Exit status and journal"]
    E --> F["Post-run verification"]
~~~

Local units are usually managed under `/etc/systemd/system/`. Ansible can render units via templates or deploy static files with `copy`.

### 4.2. Service Unit

File `templates/cleanup.service.j2`:

~~~ini
[Unit]
Description=Cleanup temporary application files

[Service]
Type=oneshot
User={{ cleanup_user }}
Group={{ cleanup_group }}
ExecStart=/usr/local/sbin/cleanup-app
~~~

`Type=oneshot` suits tasks that run and exit. For long-running scripts, you may need `TimeoutStartSec`, `WorkingDirectory`, `EnvironmentFile`, resource limits, and security policies. Never place secrets directly in `ExecStart`, as command arguments can be exposed in process listings or logs.

### 4.3. Timer Unit

File `templates/cleanup.timer.j2`:

~~~ini
[Unit]
Description=Run application cleanup every day

[Timer]
OnCalendar=*-*-* 03:20:00
Persistent=true
RandomizedDelaySec=5m
Unit=cleanup.service

[Install]
WantedBy=timers.target
~~~

- `OnCalendar=*-*-* 03:20:00`: triggers daily at 03:20 per systemd calendar scheduling.
- `Persistent=true`: for real-time timers like `OnCalendar`, systemd may trigger the service once the timer becomes active again if at least one scheduled run was missed while the machine was powered off.
- `RandomizedDelaySec=5m`: adds a randomized delay within the configured window to avoid thundering-herd load across many hosts.
- `Unit=cleanup.service`: specifies which service unit to activate.

`Persistent=true` does not queue every single missed timestamp. It generally triggers only once upon detecting that at least one run was missed. If your business logic needs to process a full backlog, design a dedicated backlog mechanism.

### 4.4. Deploying and Enabling a Timer with Ansible

Example playbook `systemd-cleanup.yml`:

~~~yaml
---
- name: Configure systemd timer
  hosts: app_servers
  become: true
  vars:
    cleanup_user: app
    cleanup_group: app
  tasks:
    - name: Check systemd runtime
      ansible.builtin.stat:
        path: /run/systemd/system
      register: systemd_runtime

    - name: Require host to be running systemd
      ansible.builtin.assert:
        that:
          - systemd_runtime.stat.isdir | default(false)
        fail_msg: "This host is not running systemd"

    - name: Deploy service unit
      ansible.builtin.template:
        src: templates/cleanup.service.j2
        dest: /etc/systemd/system/cleanup.service
        owner: root
        group: root
        mode: "0644"

    - name: Deploy timer unit
      ansible.builtin.template:
        src: templates/cleanup.timer.j2
        dest: /etc/systemd/system/cleanup.timer
        owner: root
        group: root
        mode: "0644"

    - name: Reload systemd and enable timer
      ansible.builtin.systemd_service:
        name: cleanup.timer
        daemon_reload: true
        enabled: true
        state: started
~~~

`daemon_reload: true` tells systemd to re-read unit files. `enabled: true` enables the timer at boot; `state: started` starts the timer immediately. These are three distinct aspects: files deployed, manager reloaded, and timer enabled/started.

The example assumes user/group `app` already exists, `/usr/local/sbin/cleanup-app` is deployed with executable permissions, and the host actually runs systemd. Verify the script and permissions before enabling the timer; if the service invokes a nonexistent file, the timer may still show as active while every triggered job fails.

## 5. systemd Timer Trigger Types

| Directive | Meaning | Scenario |
|---|---|---|
| `OnCalendar=` | Real-time calendar schedule | Daily/weekly reports |
| `OnBootSec=` | Interval after boot | Run a few minutes after startup |
| `OnStartupSec=` | After systemd manager starts | Tasks tied to manager lifecycle |
| `OnUnitActiveSec=` | Relative to last unit activation | Relative periodic intervals |
| `OnUnitInactiveSec=` | Relative to when unit became inactive | Wait interval after task finishes |
| `Persistent=` | Handle missed `OnCalendar` runs | Machine powered off at scheduled time |
| `RandomizedDelaySec=` | Add randomized delay | Reduce simultaneous load |
| `AccuracySec=` | Accuracy/coalescing window | Balance timing precision and wakeup efficiency |

Validate calendar expressions:

~~~bash
systemd-analyze calendar "*-*-* 03:20:00"
systemd-analyze calendar "Mon..Fri *-*-* 07:30:00"
~~~

Syntax validation does not prove a timer will execute cleanly in a live environment. If a schedule depends on business timezone or DST, verify the system timezone and test transition hours. `OnCalendar` is based on the wall clock; `OnUnitActiveSec`/`OnUnitInactiveSec` express monotonic relative intervals. Do not combine multiple triggers without understanding how they interact.

## 6. Selecting a Scheduler by Host

Across diverse OSes or init systems, verify the host before choosing a branch:

~~~yaml
---
- name: Choose scheduler for application
  hosts: app_servers
  gather_facts: true
  become: true
  tasks:
    - name: Verify basic facts
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] is defined
          - ansible_facts['system'] is defined
        fail_msg: "Insufficient facts to select scheduler"

    - name: Configure cron when selected
      ansible.builtin.cron:
        name: "app cleanup"
        user: app
        minute: "0"
        hour: "4"
        job: "/usr/local/sbin/cleanup-app"
        state: present
      when: scheduler_type | default('cron') == 'cron'

    - name: Check systemd runtime if selected
      ansible.builtin.stat:
        path: /run/systemd/system
      register: systemd_runtime
      when: scheduler_type | default('cron') == 'systemd'

    - name: Halt if systemd selected on non-systemd machine
      ansible.builtin.assert:
        that:
          - systemd_runtime.stat.isdir | default(false)
        fail_msg: "Cannot use systemd timer on this host"
      when: scheduler_type | default('cron') == 'systemd'
~~~

This is a selection skeleton, not a complete role. `ansible_facts['system'] == 'Linux'` is not sufficient proof that a host runs systemd. Checking `/run/systemd/system` is one signal, though you should still verify the service manager and supported features. Cron likewise requires its daemon to be installed and active.

A role can be structured into `tasks/cron.yml`, `tasks/systemd.yml`, and `tasks/main.yml`. `main.yml` validates `scheduler_type`, checks the platform, and includes the matching branch. Do not enable both cron and a systemd timer for the same job without an explicit reason; they can invoke the same script twice.

~~~yaml
- name: Verify scheduler type
  ansible.builtin.assert:
    that:
      - scheduler_type | default('cron') in ['cron', 'systemd']
    fail_msg: "scheduler_type must be either cron or systemd"
~~~

## 7. Timezone, User, and Execution Environment

Both cron and `OnCalendar` are governed by the managed node's timezone and related configuration. When hosts span regions, standardize schedules on local time, business timezone, or UTC as appropriate.

~~~bash
timedatectl status
date
~~~

These commands are system-dependent and may be absent in minimal containers. Do not assume all hosts share the control node's timezone. Schedules crossing DST transitions must be verified against business expectations.

Cron specifies the user via `user`; systemd services use `User=` and `Group=`. Apply least privilege: run application jobs under an application user if root is unnecessary; use root only when genuinely accessing system resources; control permissions on scripts, configs, working directories, and logs.

Background jobs lack an interactive terminal environment. Use absolute paths and set `PATH`, `HOME`, locale, and working directory where needed. Systemd services can use `WorkingDirectory=`, `Environment=`, and `EnvironmentFile=`. Environment files containing secrets need restricted read permissions and must never be stored in plaintext in repositories.

## 8. Status Verification and Post-Run Checks

### 8.1. Checking Cron

~~~bash
crontab -u app -l
sudo crontab -l
~~~

These commands view the `app` and `root` crontabs. They confirm schedule configuration only—not that the job ran successfully. Check the cron daemon, implementation-specific logs, script output, and business artifacts.

### 8.2. Checking systemd Timers

~~~bash
systemctl status cleanup.timer
systemctl list-timers --all
systemctl status cleanup.service
journalctl -u cleanup.service --since "today"
~~~

- `systemctl status cleanup.timer`: timer state and next scheduled trigger if active.
- `systemctl list-timers --all`: list of timers and upcoming schedules.
- `systemctl status cleanup.service`: service/execution status.
- `journalctl -u cleanup.service`: service logs.

A timer showing `active (waiting)` typically means it is waiting for the next trigger—not that the service is currently running. An active timer also does not prove the most recent job execution succeeded.

### 8.3. Checking via Ansible

~~~yaml
- name: Read timer status
  ansible.builtin.systemd_service:
    name: cleanup.timer
  register: timer_status
  changed_when: false

- name: Display ActiveState
  ansible.builtin.debug:
    var: timer_status.status.ActiveState
~~~

Result fields must be verified against your Ansible version and module behavior. Do not assume every field exists on all platforms.

Alternatively, use a read-only command:

~~~yaml
- name: Check that timer is active
  ansible.builtin.command:
    argv:
      - systemctl
      - is-active
      - cleanup.timer
  register: timer_active
  changed_when: false
  failed_when: timer_active.rc != 0
~~~

This only checks active status. Post-run verification still requires inspecting the service, journal, exit code, and output data.

## 9. Idempotence and Change Control

Do not append cron jobs via `shell`:

~~~yaml
- name: Add cron via shell
  ansible.builtin.shell: |
    echo "15 2 * * * /usr/local/sbin/backup-db" >> /etc/crontab
~~~

Every run can append another duplicate line. Use `ansible.builtin.cron` with a stable `name` and `state: present` to manage a single entry.

Pre-deployment checks:

~~~bash
ansible-playbook -i inventory.ini cron-backup.yml --syntax-check
ansible-playbook -i inventory.ini cron-backup.yml --limit database01 --list-hosts
ansible-playbook -i inventory.ini cron-backup.yml --limit database01 --check --diff
~~~

`--syntax-check` validates playbook syntax, not the cron daemon. `--list-hosts` shows host scope. `--check --diff` estimates supported changes; not every task simulates completely. For systemd units, inspect the diff of service/timer content and verify the units on the target host.

Roll out via canary: test one host, verify schedule and user, trigger the job intentionally in a safe environment, check exit status/logs/output, then expand. Do not enable a schedule across the entire fleet simultaneously before understanding runtime and concurrency behavior.

## 10. Overlap Prevention, Timeouts, and Error Handling

**An idempotent schedule configuration is different from an idempotent job.** The `cron` module keeps a single entry; the systemd module keeps the timer enabled/started. Yet a script can still duplicate data or overlap when a previous run has not finished.

Example using `flock` on Linux:

~~~cron
*/10 * * * * /usr/bin/flock -n /run/lock/app-cleanup.lock /usr/local/sbin/cleanup-app
~~~

`flock -n` attempts a non-blocking lock; if another process holds the lock, the new invocation skips running the command. This relies on the `flock` utility, filesystem, and lock file permissions. Decide how exit codes should be handled when the lock cannot be acquired.

For systemd services, you can set `TimeoutStartSec=`. Scripts must still tolerate retries and partial failures: return non-zero exit codes on genuine failures, log timestamps without leaking secrets, configure logrotate/journald retention, and alert when jobs are overdue or fail repeatedly.

## 11. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Cron job does not run | Daemon inactive, wrong crontab, user restricted | Check cron/crond, crontab, logs, and access policy |
| Runs manually but fails under cron | Different `PATH`/`HOME`/working directory | Use absolute paths and set environment explicitly |
| Duplicate schedule entries | Appended using shell | Manage via `cron` module with `name` |
| Runs at the wrong hour | Timezone, DST, or day-field semantics | Check timezone and cron implementation behavior |
| Job runs with excessive privileges | Unnecessarily using `root` | Run as application user with least privilege |
| Timer does not appear | Wrong unit path or missing daemon reload | Verify unit path, reload daemon, and check status |
| Timer active but service fails | Missing script, wrong permissions, unmet dependencies | Check status, journal, and exit code |
| Invalid `OnCalendar` syntax | Malformed expression | Validate with `systemd-analyze calendar` |
| `Persistent` does not replay every missed run | `Persistent` is not a backlog queue | Design custom backlog handling if needed |
| Fleet-wide load spikes | Synchronized trigger times | Add `RandomizedDelaySec` or stagger cohorts |
| Overlapping job executions | Previous run still active | Use locking, timeouts, and concurrency controls |
| Secrets leaked in logs | Secrets placed in command/output | Use Vault/secret manager, restrict permissions, and `no_log` |

## 12. Pre-Production Checklist

- [ ] Confirmed whether cron daemon or systemd is actually active on managed nodes.
- [ ] Finalized hour, day, timezone, DST handling, randomized delay, and catch-up requirements.
- [ ] Selected the least-privileged user account.
- [ ] Deployed and tested the underlying script before enabling the schedule.
- [ ] Used `ansible.builtin.cron` or unit files + `ansible.builtin.systemd_service`.
- [ ] Re-ran the playbook to verify no duplicate schedules or spurious changes occur.
- [ ] Tested on a canary host and checked logs, exit codes, and outputs.
- [ ] Evaluated overlap prevention, timeouts, retries, and concurrent fleet impact.
- [ ] Protected secrets, environment files, backups, and logs.
- [ ] Verified the latest execution post-rollout and configured alerts for missed/failed jobs.

## 13. Practice Scenarios and Self-Check

### Scenario A — Daily Backup

You need to run `/usr/local/sbin/backup-db` daily at 02:15 as user `backup`. Write a task using `ansible.builtin.cron` so re-running the playbook never creates duplicate entries.

**Hint:** Use `name: "backup database"`, `user: backup`, `minute: "15"`, `hour: "2"`, `job` with an absolute path, and `state: present`. Verify the script and permissions.

### Scenario B — Catch-Up Cleanup

A job runs daily at 03:20 on a systemd machine. If the machine is powered off at that time, systemd should consider triggering it once when the machine comes back online. Propose `.service` and `.timer` units.

**Hint:** Service uses `Type=oneshot`, `User=`, `Group=`, `ExecStart=`; timer uses `OnCalendar=*-*-* 03:20:00`, `Persistent=true`, `Unit=cleanup.service`, and `WantedBy=timers.target`. `Persistent` does not replay each missed timestamp individually.

### Scenario C — Choosing a Module

1. Edit a named crontab entry for user `report`.
2. Install a systemd timer and enable it at boot.
3. Copy an identical script to multiple machines.
4. Verify the timer is active.

**Hint:** (1) `ansible.builtin.cron`; (2) `template`/`copy` unit files and `ansible.builtin.systemd_service`; (3) `ansible.builtin.copy`; (4) `ansible.builtin.systemd_service` or `systemctl is-active` and evaluate the result.

### Summary Questions

1. Why is appending to a crontab via shell not idempotent?
2. Does `active (waiting)` on a timer prove the last service run succeeded?
3. What is the limitation of `Persistent=true`?
4. Why must you check the timezone on managed nodes?
5. How can you reduce privileges of a job currently running as `root`?
6. When should you use `RandomizedDelaySec` or stagger fleet schedules into waves?

**Answer hints:** (1) Each run can append another line. (2) No, the timer is simply waiting for the next trigger. (3) It can trigger once upon detecting missed `OnCalendar` schedules, rather than queuing every missed run. (4) Schedulers interpret schedules in the target host's timezone. (5) Run under an application user with least privilege. (6) When many machines reaching the same scheduled time simultaneously could cause a load spike.

**Key takeaway:** Use `ansible.builtin.cron` for crontabs; use unit files combined with `ansible.builtin.systemd_service` for systemd timers. Whichever mechanism you choose, manage users/privileges, environment, timezone, configuration idempotence, overlap prevention, and post-run verification of the job itself.

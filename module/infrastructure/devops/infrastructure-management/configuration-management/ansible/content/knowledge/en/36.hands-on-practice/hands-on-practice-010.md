# Drilling Connection Errors, Configuration Errors, and Evidence-Backed Recovery with Ansible

An Ansible playbook returning `changed: true` does not prove a service works; a rollback task reporting `ok` does not prove the system returned to a safe state. In real operations, what matters is **detecting the right failure class, stopping blast-radius expansion, restoring a known-good state, and producing independently verifiable evidence**.

This exercise belongs to the **Hands-on Practice** chapter of the Ansible infrastructure configuration automation module. You will combine inventory, SSH connectivity, playbooks, modules, Jinja2, `block/rescue/always`, before-and-after state verification, and secret-protection principles to run a controlled fault drill. The same methodology scales to roles, collections, Vault, CI/CD, and multi-host fleets, while every fault injection in this lesson must stay strictly within an **authorized lab**.

## 1. Objectives and Deliverables

After this lesson, you will be able to:

- Prepare a lab with a **verified initial state** and explicit host scope.
- Simulate an SSH connection failure **without modifying SSH configuration on the target machine**.
- Inject a **syntactically invalid** configuration error to test pre-write validation gates.
- Inject a **syntactically valid but behaviorally wrong** configuration, observe post-check failure, and drill rollback.
- Distinguish `UNREACHABLE` errors from `FAILED` task errors and explain why `rescue` cannot rescue lost connectivity.
- Record evidence including timestamp, Git revision, inventory/host scope, prior state, expected content, post-state, recovery result, and owner.
- Grade a drill **PASS/FAIL** on functional and integrity checks rather than a green task icon.

**Final drill deliverable** is an evidence bundle answering: *What did we intend to change? Which fault was injected? At what stage was it caught? What is the final system state? Can the result be reproduced?*

## 2. Safety Rules Before Starting

This exercise includes deliberate fault injection. Establish clear boundaries:

| Rule | How It Is Applied |
| --- | --- |
| **Authorized lab only** | Isolated test VM/container or lab machine holding no real data |
| **Never sever management paths** | Simulate wrong SSH port from the Ansible side; never break `sshd_config` or live firewalls |
| **Zero production service impact** | Test config is a harmless script under `/opt/ansible-drill` |
| **Verified baseline before change** | Confirm current script works and record its SHA-256 before writing candidates |
| **Small blast radius** | Start with one host via `--limit`; expand only after understanding full results |
| **No secret exposure** | SSH credentials come from Vault/secret manager or runner; never put passwords in inventory |
| **Out-of-band rescue path** | For advanced firewall/SSH drills, run only with tested console/OOB or snapshots |
| **Recorded observation** | Log playbook revision, commands, outputs, stop conditions, and final state |

Examples use documentation IP range `192.0.2.0/24` and `.invalid` names; they **are not real endpoints**. Replace them with authorized lab VM addresses.

**Remember:** drills test **incident-response procedures**, not how hard you can hit a live system before it breaks. Never practice on important machines merely because the commands look harmless.

## 3. Designing Three Fault Scenarios

We use one test target: Linux script `/opt/ansible-drill/status.sh` outputting `ready`. Ansible deploys this script like a simple config/health probe so you can observe effects without restarting real services.

| Scenario | Fault Injection | Expected Detection Point | Desired Behavior |
| --- | --- | --- | --- |
| **A – Connection error** | Override `ansible_port` to a closed port in lab CLI | Preflight `wait_for_connection` | Writes nothing to host; reports clear unreachable/timeout |
| **B – Syntax error** | Render script with incomplete `if` statement | `template.validate` via `/bin/sh -n` | Never overwrites target file; preserves baseline state |
| **C – Behavioral error** | Render syntactically valid script printing `not-ready` | Post-check `assert` requiring `ready` | Detects error, restores snapshot, verifies SHA + behavior |

A **control run without fault injection** is also required:

| Scenario | Action | Expected Outcome |
| --- | --- | --- |
| **D – Control** | Render valid script printing `ready` | Post-check passes; no rollback needed |

Including scenario D proves the playbook **can succeed under valid conditions**, rather than failing unconditionally due to broken test setup.

### 3.1. Classify Failure Modes Before Designing Rollback

~~~text
Before writing configuration
    |
    +-- DNS/TCP/SSH unreachable ------> UNREACHABLE
    |                                   No SSH channel left to roll back over
    |
    +-- Baseline mismatch ------------> FAILED / no-go
    |                                   Halt, do not apply
    |
After connection succeeds
    |
    +-- Invalid candidate syntax -----> FAILED at validation
    |                                   Keep old file intact
    |
    +-- Invalid candidate behavior ---> FAILED at post-check
                                        Attempt restore and verify
~~~

**Never lump every failure into "retry more and ignore."** Network failures, syntax errors, and behavioral regressions demand different responses.

## 4. Lab Setup and Completion Criteria

Assumptions:

- One test Linux VM you are authorized to manage over SSH with Python support for Ansible.
- `/bin/sh` and `/usr/bin/sha256sum` or checksum via `stat`; this lesson uses `stat` so direct SHA binaries are not required.
- Ansible account has `become` rights to create files under `/opt`.
- Controller or Ansible Execution Environment has `ansible-core` and builtin modules.
- Target VM's **SSH host key** is configured and verified per policy; never disable host key checking.
- SSH credentials are supplied securely; never embed plaintext passwords in examples.

**Lab diagram:**

~~~text
                Ansible Controller / EE
                          |
                  SSH to Linux VM
                          |
                          v
                  lab01.example.invalid
                          |
             /opt/ansible-drill/status.sh
                          |
               /bin/sh status.sh
                          |
                  stdout = "ready"
                          |
             Pre-check / Change / Post-check
                          |
                  Evidence + Rollback
~~~

### 4.1. Passing Conditions for the Drill

1. Control run outputs `ready` and triggers no rollback.
2. SSH error triggers **before** writing any file; removing the bad override restores normal host access.
3. Syntax error is blocked by `validate`; target file retains exact checksum and behavior.
4. Behavioral error is caught by post-check; rollback restores **exact pre-change contents**.
5. Fault-drill jobs intentionally exit as failed, **never** marked successful merely because rollback ran.
6. Evidence captures host, timestamp, code revision, error, recovery steps, and final state.

## 5. Practice Directory Layout

~~~text
ansible-drill/
├── inventories/
│   └── lab/
│       └── hosts.yml
├── playbooks/
│   ├── prepare.yml
│   ├── drill.yml
│   └── templates/
│       └── status.sh.j2
└── docs/
    └── evidence-schema.md      # Optional evidence recording schema
~~~

This is an **illustrative layout** for learners to build in a lab repository. The lesson does not auto-create these practice files; copy snippets selectively into an authorized environment.

### 5.1. Inventory

~~~yaml
# inventories/lab/hosts.yml
---
all:
  children:
    drill_targets:
      hosts:
        lab01.example.invalid:
          ansible_host: 192.0.2.81
      vars:
        ansible_connection: ansible.builtin.ssh
        ansible_user: automation
        ansible_port: 22
        drill_environment: lab
~~~

Never place `ansible_password`, private keys, or Vault passwords directly in inventory. In AWX/Automation Controller, select the verified lab Inventory, Machine Credential, and Execution Environment. On CLI, prepare an approved `ssh-agent`, private key, or Vault setup.

### 5.2. Verify Scope and Connectivity Before Injecting Faults

~~~bash
ansible-inventory -i inventories/lab/hosts.yml --graph

ansible -i inventories/lab/hosts.yml \
  lab01.example.invalid -m ansible.builtin.ping
~~~

`ansible.builtin.ping` does not send ICMP echo: it verifies connectivity and Linux Python module execution. Until this passes, **do not inject configuration faults**. Fix inventory, SSH host keys, user, `become`, and lab connectivity first.

## 6. Prepare a Known-Good Baseline

Create `playbooks/prepare.yml` to lay down a harmless script:

~~~yaml
---
- name: Prepare baseline for drill
  hosts: drill_targets
  gather_facts: false
  become: true
  serial: 1

  vars:
    drill_allow_change: false

  pre_tasks:
    - name: Allow writing strictly in lab environment
      ansible.builtin.assert:
        that:
          - drill_environment == 'lab'
          - drill_allow_change | bool
        fail_msg: "Lab not confirmed or test mutation flag not enabled"

  tasks:
    - name: Create lab directory
      ansible.builtin.file:
        path: /opt/ansible-drill
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Create side-effect-free baseline script
      ansible.builtin.copy:
        dest: /opt/ansible-drill/status.sh
        content: |
          #!/bin/sh
          printf '%s\n' 'ready'
        owner: root
        group: root
        mode: "0755"

    - name: Run script and capture baseline output
      ansible.builtin.command:
        argv:
          - /bin/sh
          - /opt/ansible-drill/status.sh
      register: baseline_response
      changed_when: false

    - name: Verify baseline state
      ansible.builtin.assert:
        that:
          - (baseline_response.stdout | trim) == 'ready'
        fail_msg: "Failed to create valid baseline"

    - name: Read baseline SHA-256
      ansible.builtin.stat:
        path: /opt/ansible-drill/status.sh
        checksum_algorithm: sha256
      register: baseline_stat

    - name: Display non-sensitive baseline evidence
      ansible.builtin.debug:
        msg:
          host: "{{ inventory_hostname }}"
          baseline_sha256: "{{ baseline_stat.stat.checksum }}"
          baseline_output: "{{ baseline_response.stdout | trim }}"
~~~

Run against **only a verified lab host**:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/prepare.yml --list-hosts

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/prepare.yml --syntax-check

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/prepare.yml --limit lab01.example.invalid \
  -e drill_allow_change=true
~~~

**Important note:** `prepare.yml` **resets** the baseline script to `ready`. Use it strictly in the lab to establish/reset initial state before a drill run, never on real machines with config files you need to preserve. `drill_allow_change=true` is a deliberate confirmation switch; it is **not a security boundary** if callers can freely modify inventory or extra-vars. Real boundaries come from access controls, approved inventories, and host scoping.

## 7. Template for Controlled Configuration Fault Injection

Create `playbooks/templates/status.sh.j2`:

~~~jinja2
#!/bin/sh
{% if drill_fault == 'syntax' %}
if true
{% elif drill_fault == 'runtime' %}
printf '%s\n' 'not-ready'
{% else %}
printf '%s\n' 'ready'
{% endif %}
~~~

Three values of `drill_fault`:

| Value | Rendered Script Content | Expected Behavior |
| --- | --- | --- |
| `none` | Prints `ready` | Both config and behavior valid |
| `syntax` | Incomplete `if true` missing `then/fi` | Rejected by `/bin/sh -n` |
| `runtime` | Prints `not-ready` | Passes syntax, rejected by post-check |

The template intentionally **runs no destructive commands**. The change simulates a broken probe; in real systems, equivalents are invalid Nginx configs, wrong upstreams, wrong listen ports, or wrong app versions. Drilling with a safe script validates the **workflow** without disrupting services.

### 7.1. Why Test Both Syntax and Runtime Faults?

Checks relying solely on `nginx -t`, `bash -n`, or valid YAML miss semantic bugs. A syntactically spotless configuration can point to the wrong endpoint, open the wrong port, return wrong data, or break user traffic. Hence this exercise separates:

- **Validation gate:** checks syntax/types before writing.
- **Post-check gate:** verifies live behavior after the candidate applies.
- **Recovery verification:** checks final state after attempted restoration.

## 8. Complete Drill Playbook: Pre-Check → Change → Post-Check → Recovery

Create `playbooks/drill.yml`. This playbook captures a **pre-write content snapshot**, suitable for **small non-secret lab text files**. It then detects failures, attempts recovery, and verifies both SHA-256 and behavior.

~~~yaml
---
- name: Drill configuration faults and recovery on Linux lab
  hosts: drill_targets
  gather_facts: false
  become: true
  serial: 1
  any_errors_fatal: true

  vars:
    drill_allow_change: false
    drill_fault: none
    drill_path: /opt/ansible-drill/status.sh

  pre_tasks:
    - name: Verify allowed lab scope and fault type
      ansible.builtin.assert:
        that:
          - drill_environment == 'lab'
          - drill_allow_change | bool
          - drill_fault in ['none', 'syntax', 'runtime']
        fail_msg: "Invalid lab scope or disallowed fault type"

    - name: Wait for Ansible connection and module execution
      ansible.builtin.wait_for_connection:
        connect_timeout: 5
        sleep: 3
        timeout: 20

    - name: Initialize evidence flags
      ansible.builtin.set_fact:
        recovery_attempted: false
        recovery_verified: false

    - name: Capture file state before changes
      ansible.builtin.stat:
        path: "{{ drill_path }}"
        checksum_algorithm: sha256
      register: before_stat

    - name: Halt if baseline is missing
      ansible.builtin.assert:
        that:
          - before_stat.stat.exists
          - before_stat.stat.isreg
        fail_msg: "Baseline missing; run prepare.yml in lab first"

    - name: Read baseline content snapshot
      ansible.builtin.slurp:
        src: "{{ drill_path }}"
      register: before_content
      no_log: true

    - name: Probe behavior before changes
      ansible.builtin.command:
        argv:
          - /bin/sh
          - "{{ drill_path }}"
      register: before_probe
      changed_when: false

    - name: Apply only when baseline is known-good
      ansible.builtin.assert:
        that:
          - (before_probe.stdout | trim) == 'ready'
        fail_msg: "Baseline broken or drifted; halting before apply"

  tasks:
    - name: Install candidate, post-check, and handle errors
      block:
        - name: Render candidate and validate syntax before writing
          ansible.builtin.template:
            src: templates/status.sh.j2
            dest: "{{ drill_path }}"
            owner: root
            group: root
            mode: "0755"
            backup: true
            validate: "/bin/sh -n %s"
          register: candidate_write

        - name: Run probe after apply
          ansible.builtin.command:
            argv:
              - /bin/sh
              - "{{ drill_path }}"
          register: after_probe
          changed_when: false

        - name: Confirm desired behavior
          ansible.builtin.assert:
            that:
              - (after_probe.stdout | trim) == 'ready'
            fail_msg: "Post-check FAIL: script did not return ready"

      rescue:
        - name: Record recovery attempt
          ansible.builtin.set_fact:
            recovery_attempted: true

        - name: Restore captured lab text snapshot
          ansible.builtin.copy:
            dest: "{{ drill_path }}"
            content: "{{ before_content.content | b64decode }}"
            owner: root
            group: root
            mode: "0755"
          no_log: true

        - name: Read checksum after recovery
          ansible.builtin.stat:
            path: "{{ drill_path }}"
            checksum_algorithm: sha256
          register: restored_stat

        - name: Re-run probe after recovery
          ansible.builtin.command:
            argv:
              - /bin/sh
              - "{{ drill_path }}"
          register: restored_probe
          changed_when: false

        - name: Verify both checksum and behavior
          ansible.builtin.assert:
            that:
              - restored_stat.stat.checksum == before_stat.stat.checksum
              - (restored_probe.stdout | trim) == 'ready'
            fail_msg: "Recovery unverified; intervene per runbook"

        - name: Mark recovery verified
          ansible.builtin.set_fact:
            recovery_verified: true

        - name: Keep job result failed despite recovery
          ansible.builtin.fail:
            msg: "Fault detected; recovery verified, halting rollout"

      always:
        - name: Record final checksum on lab host
          ansible.builtin.stat:
            path: "{{ drill_path }}"
            checksum_algorithm: sha256
          register: final_stat

        - name: Output non-sensitive summary evidence
          ansible.builtin.debug:
            msg:
              host: "{{ inventory_hostname }}"
              scenario: "{{ drill_fault }}"
              baseline_sha256: "{{ before_stat.stat.checksum }}"
              final_sha256: "{{ final_stat.stat.checksum | default('unavailable') }}"
              candidate_changed: "{{ candidate_write.changed | default(false) }}"
              recovery_attempted: "{{ recovery_attempted | bool }}"
              recovery_verified: "{{ recovery_verified | bool }}"
~~~

### 8.1. Why Capture Baseline and Verify Before Changing?

`stat` records SHA-256, `slurp` reads original content, and `/bin/sh` confirms `ready`. If the baseline is already broken, the playbook **halts before writing**: never blindly "patch over" a state operators have not understood or been authorized to fix.

Using `slurp` works here only because the lab file is tiny, plain text, and **contains no secrets**. For real systems with sensitive configs or large files, use platform-appropriate snapshots/backups with encryption, access controls, tested restore procedures, and avoid holding full payloads in job artifacts/memory. `no_log: true` lowers log exposure without providing absolute secrecy.

### 8.2. How Does the Validation Gate Work?

`ansible.builtin.template` renders to a temporary file on the managed host and runs `/bin/sh -n %s` to check syntax. When the validation command returns non-zero, `template` **does not replace the target file with the broken candidate**. `backup: true` creates an extra backup copy when an existing file changes, while our rollback pattern **explicitly** restores the pre-verified snapshot.

Do not blindly apply `/bin/sh -n` to Nginx configs, JSON, or YAML: that validator is **for shell scripts**. For real services, use validators tailored to **each format**, followed by functional post-checks.

### 8.3. What Do Post-Check and Rollback Actually Verify?

Scenario `runtime` renders a syntactically valid script printing `not-ready`, so `template.validate` lets it through. The post-apply `assert` detects the wrong output and enters `rescue`:

1. Sets **recovery attempted**.
2. Writes the original snapshot back via `copy` to the lab path.
3. Reads the post-restore file checksum.
4. Re-runs the script to confirm `ready`.
5. Only when **both SHA-256 and behavior** pass does it set `recovery_verified: true`.
6. Deliberately runs `fail` so the Job stays failed, blocking further rollout.

This provides recovery evidence **for one lab file and one functional probe**; it does not prove an entire production system is safe. If restoration or post-checks fail, recovery remains **unverified** and must follow incident runbooks.

### 8.4. Key Limitations of `block/rescue/always`

- `rescue` handles task errors classified as `failed`, **not guaranteed `unreachable` errors** when SSH drops.
- `always` also needs a live connection to query files from the host. If the host goes unreachable, final evidence may **fail to collect**, so never fabricate "rollback succeeded."
- The `slurp` snapshot lives in run memory. If the controller/EE/job crashes, that memory snapshot disappears; production requires durable managed backups.
- `copy content` may not restore ACLs, symlinks, SELinux contexts, binary files, or complex secret configs. Choose recovery methods matching each resource type.
- `serial: 1` and `any_errors_fatal: true` bound blast radius, yet do not replace topology/HA, canaries, and production approvals.
- Never use `--check` to test runtime rollback scenarios: check mode does not write files or run full execution flows; use recoverable lab VMs.

## 9. Run Scenario D: Control Run Without Faults

First check syntax and host scope:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/drill.yml --syntax-check

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/drill.yml --list-hosts
~~~

Run the control scenario:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/drill.yml --limit lab01.example.invalid \
  -e "drill_allow_change=true drill_fault=none"
~~~

**Expectations:**

- Pre-check verifies baseline outputs `ready`.
- `template` reports `ok` if the file already matches or `changed` if initial formatting differed (e.g., trailing newline); explain either via diff.
- Post-check returns `ready`, skipping `rescue`.
- Evidence: `recovery_attempted=false`, `recovery_verified=false`, final checksum matches valid content.
- Playbook completes successfully.

Do not require `changed=0` on the control run if initial baseline formatting differed from the template. Test idempotence via a subsequent repeat run after convergence.

## 10. Run Scenario A: Controlled SSH Connection Failure

**Do not edit `sshd_config`, stop sshd, or block firewalls.** Change the port **only for a single Ansible invocation**:

~~~bash
# Run only after confirming port 22222 has no lab SSH listener
ansible -i inventories/lab/hosts.yml \
  lab01.example.invalid -m ansible.builtin.ping \
  -e "ansible_port=22222 ansible_ssh_timeout=5" -vvvv
~~~

Or test via the drill playbook:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/drill.yml --limit lab01.example.invalid \
  -e "drill_allow_change=true drill_fault=none ansible_port=22222 ansible_ssh_timeout=5"
~~~

**Expectations:**

- May report `Connection refused`, `Connection timed out`, or another error depending on network/firewall; do not require one exact error string.
- Fails during preflight connection; target file **is untouched**.
- `rescue` in the task block never executes because failure happens **before** the block and `unreachable` is not a normal SSH task failure.
- The run marks failed; that is a **PASS for the fault drill**, not a successful deployment.

Then **remove the bad port override** and re-test normal connectivity:

~~~bash
ansible -i inventories/lab/hosts.yml \
  lab01.example.invalid -m ansible.builtin.ping
~~~

**Required evidence:** test command, target host/port, SSH error, and timestamp, followed by successful reconnect output over the right port. Because nothing changed on the target machine, never record "rollback succeeded" when you merely **fixed the connection parameter**.

### 10.1. What If the Real Failure Is a Host Key Mismatch?

Host key verification failures should not be simulated by **disabling** `host_key_checking`. To drill VM reimaging or host-key rotation, practice strictly on a lab VM with console/OOB, trusted fingerprint source, and trust-store recovery steps:

1. Halt the job when the host key changes.
2. Verify hostname/IP, VM replacement event, and new fingerprint **via an independent channel**.
3. Update only the relevant `known_hosts`/trust-store entry on the **runner/EE** after verification.
4. Re-test connectivity and save evidence of the fingerprint source.

`ssh-keyscan` can fetch a public host key for comparison, yet **does not verify server identity by itself**. Never wipe `known_hosts` or blindly accept unknown keys just to make a playbook run.

## 11. Run Scenario B: Syntactically Invalid Configuration

From the prepared baseline:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/drill.yml --limit lab01.example.invalid \
  -e "drill_allow_change=true drill_fault=syntax"
~~~

**Expected sequence:**

1. Pre-check connects and confirms current file outputs `ready`.
2. Jinja2 renders incomplete `if true`.
3. `template.validate: "/bin/sh -n %s"` exits non-zero and blocks replacing the file.
4. `template` task fails; `rescue` may run and rewrite the saved snapshot even though the target file was never corrupted.
5. Post-recovery checksum and `ready` checks pass.
6. Trailing `fail` in `rescue` ends the Job in deliberate failure.

**Key evidence** is not just the word "failed," but:

- Syntax validator error (with sensitive info redacted).
- Identical SHA-256 **before and after**.
- Final behavior still returns `ready`.
- `recovery_attempted=true` does **not automatically mean the target file was ever broken**.

If the validator fails because `/bin/sh` is missing on the host, that is a **test environment error**, not proof the candidate had invalid syntax. Distinguish them via logs and preconditions.

## 12. Run Scenario C: Syntactically Valid but Behaviorally Broken

From the prepared baseline:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/drill.yml --limit lab01.example.invalid \
  -e "drill_allow_change=true drill_fault=runtime"
~~~

**Expected sequence:**

1. Baseline `ready` and initial SHA-256 recorded.
2. Candidate printing `not-ready` is **syntactically valid** shell; `validate` passes it.
3. `template` writes candidate to the lab file; `candidate_write.changed` is typically `true`.
4. Probe task exits 0 with stdout `not-ready`. This demonstrates why **command exit 0 does not prove functional health**.
5. `assert` expecting `ready` fails.
6. `rescue` restores the saved content, checks SHA-256, and re-runs the probe.
7. `recovery_verified=true` is set only after both post-recovery checks pass.
8. Job still fails with a message that a fault was caught and rollout stopped.

**This is the primary scenario proving evidence-backed rollback.** The target file actually changed before the post-check failed, so claiming "rollback ran" is insufficient — you must prove the final state matches the baseline.

### 12.1. Independent Verification After a Failed Job

In real systems, never trust solely the `recovery_verified` variable set by the same playbook. After a failure, an observer can run a standalone **verify-only** playbook in the lab:

~~~yaml
# playbooks/verify.yml
---
- name: Verify final state after drill
  hosts: drill_targets
  gather_facts: false
  become: true

  tasks:
    - name: Read script checksum
      ansible.builtin.stat:
        path: /opt/ansible-drill/status.sh
        checksum_algorithm: sha256
      register: verify_stat

    - name: Check current behavior
      ansible.builtin.command:
        argv:
          - /bin/sh
          - /opt/ansible-drill/status.sh
      register: verify_probe
      changed_when: false

    - name: Confirm functional baseline
      ansible.builtin.assert:
        that:
          - verify_stat.stat.exists
          - (verify_probe.stdout | trim) == 'ready'
        fail_msg: "File missing or probe failed"

    - name: Output checksum for drill record
      ansible.builtin.debug:
        msg:
          host: "{{ inventory_hostname }}"
          final_sha256: "{{ verify_stat.stat.checksum }}"
          final_output: "{{ verify_probe.stdout | trim }}"
~~~

Run after failure handling:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify.yml --limit lab01.example.invalid
~~~

Compare the verify-only SHA-256 against the **pre-drill baseline checksum**. Because the lab script merely prints `ready`, a probe returning `ready` with a different checksum **does not prove original content was restored**. Conversely, matching checksums without restarting a real service also falls short — both integrity and live service state matter.

## 13. Recording Evidence Properly

"Evidence-backed" means someone who **did not personally run the playbook** can audit the request, initial state, actions, test results, and post-recovery state.

### 13.1. Evidence Checklist

| Phase | Evidence to Store | Purpose |
| --- | --- | --- |
| **Before** | Change/drill ID, operator, timestamp, host scope, inventory version | Identify target and accountability |
| **Before** | Git SHA/playbook revision, EE/`ansible-core`/collections | Prove exact code and runtime |
| **Before** | Verified SSH identity, preflight result | Prove connection to intended lab host |
| **Before** | Baseline SHA-256, `ready` state | Provide recovery reference |
| **During** | Fault injection type, inputs, expected outcome | Distinguish drill test from unexpected outage |
| **During** | Validator status, secret-filtered diff, task/host results | Identify which gate caught the fault |
| **After** | Job status, failing task, recovery steps run | Confirm whether recovery was attempted |
| **After** | Final SHA-256 and post-recovery behavior | Verify final state |
| **Close** | PASS/FAIL verdict, reviewer, open issues, follow-ups | Establish accountability and lessons |

In AWX/Automation Controller, link **Job ID, job events, and secured output**. On CLI, retain terminal transcripts per organizational policy. In both cases, protect logs from secrets and unnecessary internal data.

### 13.2. Illustrative Result Record

~~~json
{
  "drill_id": "DRILL-EXAMPLE-010",
  "environment": "lab",
  "host": "lab01.example.invalid",
  "scenario": "runtime",
  "git_revision": "<verified-git-sha>",
  "ee_digest": "<verified-image-digest>",
  "baseline_sha256": "<sha256-before>",
  "candidate_validation": "passed",
  "post_check": "failed-as-expected",
  "rollback_attempted": true,
  "rollback_verified": true,
  "final_sha256": "<same-as-baseline>",
  "final_functional_check": "ready",
  "job_result": "failed-as-designed",
  "reviewer": "lab-reviewer"
}
~~~

This is an **illustrative schema**, not output automatically emitted by the playbook or AWX API. Replace placeholders with real values before filing drill records. `job_result: failed-as-designed` is meaningful in the **exercise report**, rather than expecting Ansible jobs to report success.

### 13.3. Evidence Quality Rules

- Attach the **command or Job Template/Job ID** sufficient to reproduce.
- Record both **expected** and **actual**, never just "tested."
- Never alter measurements after the fact to fit expectations.
- Never rely solely on screenshots when checksum comparison data is needed.
- Specify **which hosts** were tested; never generalize one host's result to an entire fleet.
- If rollback could not be verified, record **UNKNOWN / NEEDS_MANUAL_RECOVERY**, never PASS.
- Protect logs, snapshots, and secrets under retention and access policies.

## 14. Job Failed Yet the Drill Still Passed?

Distinguish two evaluation layers:

| Layer | Question | Example |
| --- | --- | --- |
| **Job outcome** | Did the Ansible run succeed or fail? | Scenario `runtime` intentionally failed |
| **Drill evaluation** | Did controls detect and recover as designed? | Detection worked, rollback/verification passed, evidence complete |

Reviewers can grade a drill **PASS** when the job failed **as expected** and rollback was verified. Conversely, a job returning green during a runtime fault injection without catching `not-ready` is a **drill FAIL**.

Acceptance matrix:

| Scenario | Expected Job | Final Baseline | Rollback | Drill Verdict |
| --- | --- | --- | --- | --- |
| `none` | Success | `ready` | Not needed | PASS if evidence complete |
| Wrong SSH port | Unreachable/failed | File untouched | Not via SSH | PASS if isolated cleanly and reconnected |
| `syntax` | Failed | SHA and `ready` preserved | May re-write snapshot | PASS if validator blocked and final state intact |
| `runtime` | Failed | SHA and `ready` restored | Executed and verified | PASS if detect/rollback/post-check all passed |
| Any fault | Unclear/false green | Unverified | Unknown | **FAIL or INCOMPLETE** |

"Rollback attempted" never implies "rollback verified." Keep these two fields separate in reports.

## 15. Real-World Recovery Needs More Than File Copying

The lab picks a small script so learners can follow the flow clearly. On real infrastructure, recovery spans multiple resource types:

| Change Type | Pre-Change Evidence | Suitable Recovery Plan | Post-Check |
| --- | --- | --- | --- |
| App config file | Checksum, version, backup | Restore verified file, validate, controlled reload/restart | API/readiness, version, logs |
| Linux service | Unit, enabled/active, config | Restore config and service state per runbook | Port/TCP and business flow |
| Package/binary | Version/digest, dependencies | Revert to compatible old artifact/version | App health and integrity |
| Firewall/SSH | Ruleset, OOB path, live mgmt check | Rollback timer, console/OOB, or tested snapshot | Connectivity from intended controller/EE |
| Network device | Running config, routes, neighbors | Native rollback/reverse commands with OOB | Neighbors, routes, traffic from vantage point |
| Database/schema | Schema state, backup, transaction boundary | Compatible restore/migration plan | Data integrity and business checks |
| Secrets/AAA | Policy, secret source, permissions, TTL | Approved rotate/revoke and access restoration | Auth and leak verification |

**Never run automated rollback if it risks corrupting data worse than the current state.** For database migrations, ACL changes, or security credentials, establish separate rollback policies and human approval gates. Sometimes the safest action is **halting rollout, isolating blast radius, and intervening manually**.

### 15.1. When Is `rescue` Insufficient?

Examples:

- Lost SSH/WinRM/network API, leaving no channel to run remote tasks.
- Controller/EE job killed mid-run, losing sessions or in-memory snapshots.
- Backup file was already broken pre-change or incompatible with the new version.
- Service requires restart, yet restarting risks breaking quorum or availability.
- Schema or data underwent an irreversible transformation.
- Post-check outcome is ambiguous; a job must never self-declare recovery.

Design recovery around the **threat model and failure modes** of each technology rather than assuming one `block/rescue` pattern covers every layer.

## 16. Scaling from One Lab Host to Multiple Machines

Once verified on a single host, plan batched expansion **in the lab** rather than updating all hosts at once:

~~~yaml
- name: Scope-limited drill
  hosts: drill_targets
  serial: 1
  any_errors_fatal: true
  gather_facts: false

  tasks:
    - name: Illustrate non-mutating check step
      ansible.builtin.ping:
~~~

`serial: 1` caps hosts per batch; `any_errors_fatal` stops remaining batches when appropriate failures occur. It **does not understand topology/HA** and will not halt if a handled `rescue` block clears the failure. In `drill.yml`, the trailing `fail` in `rescue` deliberately keeps the Job failed to flag the incident and stop rollout.

### 16.1. Gates Before Expanding Scope

1. **Canary:** one host with console/OOB access and active observation.
2. **Baseline:** all target hosts pass matching pre-checks with no unexplained drift.
3. **Inputs:** inventory, Jinja2 variables, and fault injection type reviewed.
4. **Rollback:** per-host snapshots/recovery paths, not one shared backup for all hosts.
5. **Post-check:** functional state verified on every host, not just overall job status.
6. **Stop condition:** one failing host halts remaining batches and alerts an incident owner.
7. **Evidence:** Job IDs, hostnames, timestamps, checksums, and per-host outcomes.

In production, conduct deliberate fault drills only with an approved change plan, impact controls, recovery readiness, and authorization. This lab does not authorize inducing failures in production.

## 17. Integrating Drills with CI/CD, AWX, and Controller

In pipelines, separate **apply**, **verify**, and **drill evaluation**:

~~~text
Git change + review
        |
        v
Syntax/lint/inventory scope
        |
        v
Lab baseline setup + verify
        |
        v
Fault injection on right lab host
        |
        v
Collect Job status + pre/post evidence
        |
        v
Evaluate expected vs actual
       /                      \
    Match                   Mismatch
      |                          |
      v                          v
Drill PASS                 Drill FAIL / incident
      |
      v
Archive report and reset lab for next run
~~~

**Note:** intentional fault jobs normally exit non-zero. CI may require a separate **evaluator step** inspecting Job status, test case ID, and evidence to declare the drill passed, instead of using `ignore_errors: true` to force every playbook green. Never weaken production CI rules to let unassessed failures pass.

In AWX/Automation Controller:

- Use dedicated **lab Inventories** and **lab Credentials**; restrict Execute permissions on drill templates.
- Use Projects pinned to reviewed Git revisions and EEs with matching `ansible-core`/collections.
- Configure Job Templates `Prepare Lab`, `Run Drill`, and `Verify Recovery` with constrained inputs/surveys.
- Retain Job history, events/tasks, timestamps, and host scope; never pass secrets in extra vars or stdout.
- Workflows proceed only when the evaluator confirms **expected conditions**, not solely on raw success/failure of the fault job.

Depending on AWX/AAP version, UI menus, EE assignment, and launch APIs differ; consult version-matched docs. **Never grant System Administrator rights to every drill participant.**

## 18. Diagnosing Unexpected Actual Results

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `prepare.yml` cannot create directory | Missing `become`, non-Linux host, path blocked by policy | Check lab account and VM permissions |
| `wait_for_connection` unreachable without fault | Wrong inventory/SSH/key/`known_hosts`/route | Verify right controller/EE; never turn off host key checks |
| Port 22222 connects unexpectedly | Lab has an SSH listener or redirect on that port | Pick a confirmed closed port; do not edit sshd |
| `template.validate` fails even on `none` | Missing `/bin/sh` or other template bug | Inspect rendered candidate and validator on lab VM |
| `syntax` fails to produce expected error | Validator skipped, wrong template, or overridden input | Inspect Job tasks, `drill_fault`, template path, message |
| `runtime` never enters `rescue` | Post-check missed bad output or task branch skipped | Inspect `after_probe.stdout` and `assert` condition |
| Rollback task reports `ok` yet SHA differs | Wrong snapshot, file edited elsewhere, metadata/content mismatch | Compare snapshot and scope; mark recovery unverified |
| Rollback SHA matches yet probe fails | Dependency, shell/permission, or runtime state mismatch | Keep incident open; run independent functional checks |
| Job failed despite verified recovery | Deliberate `ansible.builtin.fail` in `rescue` | Expected for fault scenarios; evaluator marks Drill PASS |
| Missing `always` evidence | Host disconnected, job killed, or `always` task failed | Never assume recovery; collect out-of-band evidence |
| Re-running `prepare.yml` erased forensic state | Baseline script was overwritten | Reset lab **only after** saving evidence and closing incident |
| AWX behaves differently from CLI | Different EE, inventory, credential, host key, or network | Compare execution node, Git SHA, runtime, and inputs |

### 18.1. Ordered Investigation Questions

1. Are inventory/host and lab environment right?
2. Did failure happen **before or after** baseline capture?
3. Was the candidate actually written to the target file, or blocked by the validator?
4. Which task caught the failure and which `assert` condition failed?
5. Were any rollback steps **attempted** yet not **verified**?
6. What are the final checksum and final behavior? Is there independent verification?
7. Were there out-of-scope effects on services, credentials, other hosts, or concurrent jobs?
8. Is current evidence sufficient for a reviewer to rule PASS/FAIL?

## 19. Extension Exercises

1. **Exercise 1 — Control:** build a lab VM, run `prepare.yml`, then run `drill_fault=none` twice. Explain differences between the initial run and the idempotent rerun.
2. **Exercise 2 — Connection failure:** inject a bad `ansible_port` at launch time, record the error, and prove nothing changed on the VM; retry on the right port.
3. **Exercise 3 — Syntax error:** run `drill_fault=syntax` and identify the validator task, target file state, and before/after checksums.
4. **Exercise 4 — Behavioral error:** run `drill_fault=runtime`; explain why `/bin/sh -n` passed yet post-check failed and triggered recovery.
5. **Exercise 5 — Failed recovery:** in an isolated lab, simulate a condition preventing restore from running, and record `recovery_verified=false/unknown`. Never force the pipeline green or alter evidence.
6. **Exercise 6 — Verify-only:** build a standalone verification job confirming `ready` stdout and matching checksum against the stored baseline without altering the file.
7. **Exercise 7 — Evidence:** draft a record template holding drill ID, Git SHA, EE digest, host, timestamp, fault, expected/actual, snapshot checksum, recovery, and reviewer.
8. **Exercise 8 — Canary:** design a rollout across four lab VMs with `serial: 1`, explaining why it must halt when one host hits a different error type.
9. **Exercise 9 — Technology transfer:** describe adapting this drill from a shell script to Nginx, including the right validator, backup, and user-facing HTTP post-check. Do not modify live production Nginx.
10. **Exercise 10 — Security:** audit playbooks/logs to ensure SSH private keys, Vault passwords, and sensitive config contents never appear; explain `no_log` limitations.

## 20. Self-Check Questions

**Q:** Why is overriding the SSH port safer for drilling connection failures than stopping `sshd`?

**A:** Because it only alters how the controller **attempts to connect**, leaving the target's real SSH daemon untouched. Removing the override restores connectivity if the host is healthy, avoiding console rescue of a locked-out server.

**Q:** Why does a syntactically valid script still need functional post-checks?

**A:** Syntax checking inspects only language structure. A valid script can print `not-ready`; similarly, a syntactically valid reverse-proxy config can point to the wrong upstream or serve the wrong release.

**Q:** Does `rescue` always run when Ansible reports `UNREACHABLE!`?

**A:** No. `rescue` is not guaranteed to handle lost connectivity; when tasks cannot reach the host, rolling back over that same dead SSH channel is impossible. Real failures need console/OOB or independent recovery paths.

**Q:** Why verify both SHA-256 and behavior after rollback?

**A:** Matching SHA-256 proves file bytes returned to baseline; functional checks prove live execution meets requirements at measurement time. Either check alone is insufficient for many real changes.

**Q:** Does `backup: true` mean a system automatically recovers when a task fails?

**A:** No. It creates a backup copy prior to modification in supported cases; selecting the right backup, restoring it, and verifying post-recovery state require dedicated logic and runbooks.

**Q:** Can an intentionally failed Job correspond to a PASSING drill?

**A:** Yes. When a scenario requires catching a fault, halting rollout, and proving recovery, a Job failing **as designed** proves guardrails work. Reviewers must check expected vs actual rather than forcing status to success.

**Q:** What should you do if rollback runs yet post-checks fail?

**A:** Mark recovery **unverified**, keep the incident open, halt rollout, and follow runbooks/out-of-band rescue. Never set `recovery_verified=true` or continue deploying.

**Q:** Why shouldn't you re-run `prepare.yml` immediately after seeing a fault?

**A:** Because it overwrites the baseline and can destroy forensic state needed for investigation. Capture evidence, verify final state, and finish evaluation first; reset the lab only afterward.

**Key takeaway:** An Ansible drill is valuable not because it breaks something, but because it **proves the chain: pre-check → accurate fault classification → halt blast radius → controlled recovery → independent post-check → recorded evidence**. For SSH errors, never expect `rescue` to fix unreachable hosts; for config errors, distinguish validation from functionality; for rollbacks, declare success only after final state is verified. Always keep fault injection inside authorized labs and protect credentials, inventories, host keys, and evidence data.

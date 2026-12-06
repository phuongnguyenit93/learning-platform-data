# Combining --check, --diff, and --limit on a Test Scope

## 1. Purpose of the preview step

An Ansible playbook can affect packages, configuration files, permissions, services, and external resources across many machines. Before rolling out broadly, operators need to know what changes are expected, what content will change, and which hosts are in scope.

Three options answer three different questions:

- **--check:** runs check mode, asking modules to simulate expected changes rather than performing normal modifying operations.
- **--diff:** requests displaying before/after differences provided by supporting modules.
- **--limit:** restricts the selected inventory hosts for the run, such as a canary host.

Combining all three creates a small-scope preview step: select a test host, simulate changes, and inspect diffs. This is a decision-support tool, not a guarantee that a real run will behave identically to the preview.

## 2. Understanding each option

### 2.1. --check: predicting changes

~~~bash
ansible-playbook -i inventory.ini site.yml --check
~~~

Check mode asks supporting modules to evaluate the expected state without applying normal changes.

| Status | Meaning in check mode |
|---|---|
| ok | No change predicted, or read-only task |
| changed | Module predicts a change is needed if run for real |
| skipping | Task skipped due to conditionals, tags, or check mode limitations |
| failed | Evaluation in check mode failed; inspect the task and message |

changed in check mode does not mean the change has been applied. The template module can predict that the target file content needs updating, yet the file on the managed node has not been written during the simulation run.

Check mode has limitations:

- Not every module fully supports check mode.
- Arbitrary command/shell tasks do not automatically know what side effects a command has. creates or removes can support basic prediction.
- Later tasks depending on an earlier task's output may lack data present in a real run. For instance, the first task predicts creating a file without creating it; a later task reading that file may fail or be skipped.
- when branches using registered data may evaluate differently if simulated output is incomplete.
- External APIs, service restarts, and runtime state cannot always be simulated.

Check mode is neither a complete sandbox nor a transaction with rollback. You must identify which tasks/modules lack support and how to verify them separately.

### 2.2. --diff: inspecting before/after content

~~~bash
ansible-playbook -i inventory.ini site.yml --check --diff
~~~

--diff asks modules to provide before/after differences. It is useful with template, copy, and several file/config management modules. Diff does not guarantee every change is shown: the module must support diff; binary or complex resources may lack a text representation; no_log or data protection policies may hide output. Diff also does not automatically reveal all side effects outside Ansible.

**Security:** Diff output can contain passwords, tokens, private keys, connection strings, or personal data rendered into files. Enable diff only in authorized environments/log channels. For sensitive tasks, use no_log: true and protect secret sources; do not share diff output publicly.

### 2.3. --limit: narrowing target hosts

~~~bash
# Single host
ansible-playbook -i inventory.ini site.yml --limit web01.example.internal

# Single group
ansible-playbook -i inventory.ini site.yml --limit web_canary

# Multiple hosts or exclusion
ansible-playbook -i inventory.ini site.yml --limit 'web01:web02'
ansible-playbook -i inventory.ini site.yml --limit 'web:!web03'
~~~

The pattern must match an inventory hostname or group. Always verify with --list-hosts before running.

--limit restricts selected hosts for the play, but does not guarantee all side effects occur only on those hosts:

- Tasks with delegate_to can execute on another host such as localhost or a load balancer.
- run_once, local_action, API calls, or tasks affecting external systems can still make changes outside the managed host.
- Other plays in the same playbook have their own host patterns; inspect scope per play.

Do not rely on --limit alone as a side-effect barrier. Review delegation and external system calls.

## 3. Combining all three on a canary host

Suppose web01.example.internal is the canary host in the web group:

~~~bash
ansible-playbook -i inventory.ini site.yml \
  --limit web01.example.internal \
  --check \
  --diff
~~~

This command selects the canary host, simulates changes supported by modules, and displays available diffs.

Before doing this, check syntax and scope:

~~~bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml \
  --limit web01.example.internal --list-hosts
ansible-playbook -i inventory.ini site.yml \
  --limit web01.example.internal --check --diff
~~~

--syntax-check validates playbook structure/syntax; it does not prove runtime variables, connectivity, or applications are valid. --list-hosts lists selected hosts; it does not predict which tasks will run based on when, tags, or other conditions.

### File management task example

~~~yaml
- name: Ensure application directory exists
  ansible.builtin.file:
    path: /opt/catalog
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Generate Nginx configuration
  ansible.builtin.template:
    src: templates/catalog.conf.j2
    dest: /etc/nginx/conf.d/catalog.conf
    owner: root
    group: root
    mode: "0644"
    validate: "/usr/sbin/nginx -t -c %s"
  notify: Reload Nginx
~~~

In check mode, tasks may report changed if they predict the directory or file needs changes. For template, --diff can display before/after content. This is only a prediction; the file has not been written by the simulation run. Whether validate can execute depends on the binary, temporary file, config structure, and module check mode support.

## 4. Rollout workflow from canary

~~~mermaid
flowchart TD
    A["Prepare inventory, vars, playbook"] --> B["syntax-check"]
    B --> C["list-hosts with canary limit"]
    C --> D["check + diff"]
    D --> E{"Scope and diff correct?"}
    E -->|"No"| F["Fix playbook/vars and re-check"]
    F --> B
    E -->|"Yes"| G["Apply for real on canary"]
    G --> H["Post-check service, files, health"]
    H --> I{"Canary meets criteria?"}
    I -->|"No"| J["Halt rollout, investigate/rollback"]
    I -->|"Yes"| K["Expand in batches"]
    K --> L["Post-check full scope"]
~~~

Reference workflow:

1. Prepare inventory, group/host vars, credentials, and collections; verify environment and required variables.
2. Audit delegate_to, run_once, local_action, API calls, and off-host side effects.
3. Run syntax-check, then list-hosts for the limit pattern.
4. Run check/diff on canary and read output task by task.
5. Apply for real on canary, verify files, services, endpoints, logs, and business criteria.
6. Expand only when canary passes; deploy in batches with clear stop/rollback conditions.

You can use serial in a play to divide into batches:

~~~yaml
- name: Deploy web in batches
  hosts: web
  serial: 2
  max_fail_percentage: 0
  tasks:
    - name: Apply configuration
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/myapp/app.conf
        owner: root
        group: root
        mode: "0644"
~~~

serial: 2 splits hosts into batches of two machines. max_fail_percentage controls the failure threshold that stops the play, but does not replace health checks or rollback. --limit selects the host set; serial batches within that set. Both can be combined.

## 5. Why check mode differs from a real run

| Scenario | Check mode | Real run |
|---|---|---|
| File/template module supporting check | Can predict content/permission changes needed | Writes actual file and metadata |
| Task creates user, next task reads home | User/home may not exist yet | Next task can see newly created state |
| Arbitrary command/shell | Does not know full side effects; needs creates/removes or special handling | Command can actually modify the system |
| register depending on prior task | Simulated output may be missing | Has output from executed module |
| Notified handler | Does not necessarily behave like a real run | Handler runs based on actual reported changes |
| External module/API | Simulation support depends on module | Can create/delete real resources |
| Module without check support | May skip or fail to predict fully | Runs real module logic |

Example of a command with a file condition:

~~~yaml
- name: Create marker if it does not exist
  ansible.builtin.command:
    argv:
      - /usr/local/bin/create-marker
  args:
    creates: /var/lib/myapp/initialized.marker
~~~

creates skips the command if the file already exists and provides a simple state signal. Use only when the marker reliably represents the desired state. If the command has multiple side effects, prefer a dedicated idempotent module. Do not arbitrarily use check_mode: false to force a mutating task to run during preview.

## 6. --limit in multi-group playbooks and delegation

Suppose a playbook has database, web, and load balancer plays. Running --limit web01 may leave the database and load_balancer plays with zero selected hosts. If web depends on an updated DB, you cannot assume the dependency has been applied. Choose a scope that includes dependencies, split workflows, or verify dependencies in a separate step.

A delegated task can affect systems outside the host:

~~~yaml
- name: Register backend via API from control node
  ansible.builtin.uri:
    url: https://lb.example.internal/api/backends
    method: POST
    body_format: json
    body:
      hostname: "{{ inventory_hostname }}"
    status_code: 200
  delegate_to: localhost
~~~

The task belongs to the selected web host, yet the request executes on localhost and can modify the load balancer. --limit is not a protective barrier for API side effects. Always inspect delegate_to, run_once, local_action, and external integrations.

Tags also affect which tasks run. Inspect with:

~~~bash
ansible-playbook -i inventory.ini site.yml --list-tags
~~~

Combining --limit, --tags, and --skip-tags must be documented clearly in the plan so preparation or post-check steps are not omitted.

## 7. Protecting data when using diff

Templates can render passwords, tokens, private keys, connection strings, or personal data. Example:

~~~yaml
- name: Generate credentials file
  ansible.builtin.template:
    src: templates/credentials.ini.j2
    dest: /etc/myapp/credentials.ini
    owner: root
    group: root
    mode: "0600"
  no_log: true
~~~

no_log restricts task data from appearing in output, including related diffs. It does not protect the destination file, backups, secret sources, or logs outside Ansible. Use Vault/a secret manager and appropriate file permissions. Do not print output containing secrets and try to mask it afterward.

## 8. Reading preview results

Example recap in check mode:

~~~text
PLAY RECAP ************************************************************
web01.example.internal : ok=4 changed=2 unreachable=0 failed=0 skipped=1 rescued=0 ignored=0
~~~

- changed=2: two task results predicted changes; not yet applied.
- skipped=1: locate the skipped task and the reason.
- failed=0: does not prove all requirements were verified.
- unreachable=0: no hosts were recorded unreachable during the run.

| Result | Decision |
|---|---|
| Diff correct, hosts correct, no critical tasks skipped | Proceed to real canary run |
| Diff contains unexpected values | Stop, check variables/precedence/template |
| Wrong host limited or missing dependency | Fix scope before running |
| Critical task lacks check mode support | Design separate check or safe canary test |
| Diff contains secrets | Do not share output; protect or hide sensitive task |
| failed or unreachable non-zero | Do not expand; investigate |
| Unexplained skipped tasks | Do not conclude yet; check conditions and scope |

Read per-task output, not just the recap. If a readiness probe was skipped, do not consider the service healthy.

## 9. Sample commands by stage

~~~bash
# Syntax
ansible-playbook -i inventory.ini site.yml --syntax-check

# Tags and canary host
ansible-playbook -i inventory.ini site.yml --list-tags
ansible-playbook -i inventory.ini site.yml --limit web01 --list-hosts

# Preview
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff

# Real apply on canary after review
ansible-playbook -i inventory.ini site.yml --limit web01

# Expand to web group after canary meets criteria
ansible-playbook -i inventory.ini site.yml --limit web
~~~

The last command may include the canary again. To exclude it, use the proper exclusion pattern syntax and verify with --list-hosts. Before a real run, verify inventory, extra vars, vault IDs, and working directory; the same playbook with different inputs can produce a different diff.

## 10. Common issues

| Symptom | Cause | Resolution |
|---|---|---|
| Check reports changed but file unchanged | It is a prediction | Run for real on canary after review |
| Check skips a required task | Module/task lacks support or condition unmet | Read module docs and test separately |
| Diff is empty | Module lacks diff support, no_log, or no text diff | Verify module safely |
| Check fails because file does not exist | Earlier task only predicted file creation | Split checks or test real canary |
| Limit selects wrong host | Wrong pattern or confused inventory_hostname with ansible_host | Use list-hosts and inventory graph |
| Dependency did not run | Dependency outside limit | Fix scope or separate workflow |
| Delegate still calls external API | Side effect via localhost/delegate | Audit delegation and off-host impact |
| Diff leaks secret | Sensitive file rendered | no_log, Vault, restrict output |
| Preview passes but real run fails | Check mode does not fully simulate runtime | Real canary and post-check |
| failed=0 yet missing steps | Task was skipped/ignored/rescued | Read per-task output, verify criteria |

## 11. Pre-run checklist

- [ ] Select the right inventory and environment.
- [ ] Run --syntax-check.
- [ ] Run --list-hosts with the --limit pattern.
- [ ] Audit delegate_to, run_once, local_action, APIs, and off-host side effects.
- [ ] Run --check --diff on canary; understand changed is a prediction.
- [ ] Investigate skipped/failed/unreachable/ignored/rescued tasks related to requirements.
- [ ] Check diff, file permissions, rendered content, and secret exposure.
- [ ] Identify modules without check mode support and separate verification methods.
- [ ] Apply for real on canary and post-check service/endpoint/resources.
- [ ] Expand in batches with stop criteria and a recovery plan.

## 12. Hands-on exercises and self-check

### Scenario A — Preview one host

An inventory has 20 web hosts. You want to preview the Nginx file on web03 without applying changes. Write the appropriate command.

**Hint:**

~~~bash
ansible-playbook -i inventory.ini site.yml --limit web03 --check --diff
~~~

Also run --list-hosts to confirm web03 is the exact inventory host.

### Scenario B — Diff contains a secret

A template generates a database credentials file. Previewing exposes the password in CI logs. How should this be handled?

**Hint:** Separate sensitive tasks, use no_log: true, secure Vault/secret manager and log storage; do not share output that already exposed secrets.

### Scenario C — Missing dependency

A playbook has a database play followed by a web play. You run --limit web01, yet web needs the DB endpoint updated in the first play. Why can you not assume the DB was already handled?

**Hint:** The database play may have no hosts within the limit. Choose a scope including dependencies, split workflows, or verify the DB in a separate step.

### Scenario D — Skipped module

Check mode finishes with failed=0, but a custom command task was skipped. Can you deploy across all hosts?

**Hint:** Not yet. Determine why the task lacks support or did not run in check mode, design a separate verification method, and test a real canary.

### Synthesis questions

1. Distinguish the roles of --check, --diff, and --limit.
2. In check mode, does changed=1 mean a change was written to the managed node?
3. Does --limit web01 prevent delegate_to localhost from calling an external API?
4. Why does --list-hosts not show which tasks will be skipped by when?
5. How does serial: 2 differ from --limit?
6. Why must secrets be considered before enabling --diff?
7. When can you transition from check mode to a real canary run?

**Suggested answers:** (1) Check simulates, diff displays supported differences, limit selects hosts. (2) No; it is a prediction. (3) No; delegated tasks can affect localhost/APIs. (4) List-hosts only selects hosts; it does not evaluate task conditionals. (5) Serial batches within the host set; limit narrows the host set. (6) Diff can print secret contents to output/logs. (7) Once scope, variables, and diffs are reviewed, skipped/unsupported tasks are addressed, and canary/post-check criteria are clear.

**Key takeaway:** Combine --limit, --check, and --diff to control scope and preview changes. A preview is only one layer of checking. For a safe rollout, understand how far modules support check/diff, inspect off-host side effects, protect secrets, run for real on a canary, post-verify, and only then expand.

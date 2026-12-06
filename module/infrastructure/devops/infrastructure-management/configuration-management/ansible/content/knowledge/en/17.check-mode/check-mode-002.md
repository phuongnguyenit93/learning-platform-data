# Reading `--diff` to Evaluate Before-and-After Changes in Ansible

When Ansible manages configuration across multiple hosts, the `changed` status indicates a task has changes without specifying exactly what content is replaced. Diff mode helps review before/after states for supported modules, especially file-management modules.

**Key distinction:** `--diff` run by itself is not a dry run; the playbook can still apply changes. To preview expected changes without applying them, combine `--check --diff`.

## Learning objectives

After this lesson, you will be able to distinguish `--diff` and `--check`, read unified diffs, identify module limitations, protect secrets, and build a pre-deployment review workflow.

## 1. Three execution modes to distinguish

| Command | Meaning | Applies changes? |
| --- | --- | --- |
| `ansible-playbook site.yml` | Normal run. | Yes. |
| `ansible-playbook site.yml --diff` | Normal run with diff output requested. | **Yes**. |
| `ansible-playbook site.yml --check` | Asks modules to predict state. | Supported modules do not apply changes. |
| `ansible-playbook site.yml --check --diff` | Check mode combined with diff mode. | No changes applied by check-mode-supporting modules; displays predicted diff if module also supports diff. |

```bash
ansible-playbook -i inventory/hosts.ini site.yml --check --diff
```

This is the pre-deployment review command. Modules without check mode support may be skipped; modules that support check mode but not diff mode may not produce before/after output.

## 2. How to read a unified diff

```diff
--- before: /etc/example/app.conf
+++ after: /etc/example/app.conf
` -1,7 +1,7 `
 [server]
-listen_port = 8080
+listen_port = 8443
 host = 0.0.0.0

 [logging]
-level = debug
+level = info
 format = json
```

| Symbol | Meaning |
| --- | --- |
| `--- before` | Current content / old version. |
| `+++ after` | Predicted content / new version. |
| `` -1,7 +1,7 `` | Line range being compared. |
| Lines starting with `-` | Content removed or replaced. |
| Lines starting with `+` | Content added. |
| Lines without plus/minus | Context lines. |

In this example, the port changes from 8080 to 8443 and log level changes from debug to info. Reviewers need to assess the impact on firewalls, reverse proxies, health checks, and clients.

## 3. Which modules produce diffs?

Diff mode is most useful with file-management modules.

| Module | Check mode | Diff mode | Notes |
| --- | --- | --- | --- |
| `ansible.builtin.template` | Supported | Supported | Review content rendered from Jinja2. |
| `ansible.builtin.copy` | Supported | Supported | Compare file content. |
| `ansible.builtin.lineinfile` | Supported | Supported | Lines added, modified, or removed. |
| `ansible.builtin.blockinfile` | Supported | Supported | Content block between markers. |
| `ansible.builtin.replace` | Supported | Supported | Replaced content segments. |
| `ansible.builtin.file` | Supported | Partial | Can show owner/mode; no content diff for all states. |
| `ansible.builtin.command` | Partial | No useful diff | Does not know desired state of arbitrary commands. |
| `ansible.builtin.shell` | Partial | No useful diff | Cannot infer generic before/after for arbitrary shell commands. |
| `ansible.builtin.service` | Depends on module/task | No content diff | Service state is not file content. |

Check and diff attributes are independent. One module may support predicting changes without being able to generate a diff; another may print a diff on a real run without full simulation. Always check module attributes for the exact version in use.

## 4. Template review example

Suppose `templates/app.conf.j2` is:

```jinja2
[server]
listen_port = {{ app_port }}
workers = {{ app_workers }}

[logging]
level = {{ log_level }}
```

Playbook:

```yaml
---
- name: Review cau hinh ung dung
  hosts: app
  become: true
  gather_facts: false
  vars:
    app_port: 8443
    app_workers: 4
    log_level: info
  tasks:
    - name: Render cau hinh
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/example/app.conf
        owner: root
        group: root
        mode: "0640"
      notify: example : Reload application

  handlers:
    - name: example : Reload application
      ansible.builtin.service:
        name: example
        state: reloaded
```

Run on a representative host:

```bash
ansible-playbook -i inventory/hosts.ini review-app.yml --check --diff --limit app01
```

If the template differs from the current file, Ansible can display the predicted diff. If identical, the task usually reports `ok`. The reload handler does not perform an actual reload in check mode; do not treat that as proof the service applied the configuration.

## 5. Limitations of check mode

Check mode is not a perfect replica of a real run. For example, an earlier task predicts creating a directory without actually creating it; a later task needs that directory to read a file. The later task may fail to complete or fail to generate a diff as it would in a normal run.

Common scenarios:

- Tasks depending on a file or directory created in a prior task.
- Tasks registering results from commands skipped in check mode.
- Modules without check mode support.
- `when` conditions depending on data only available after real execution.
- Modules that only predict part of their behavior.

Therefore, inspect `skipped` task statuses, registered data, and module messages—not just the `changed` recap.

Diff also does not replace application testing. File contents may look structurally valid yet violate a schema or prevent the service from starting. Validate configuration using the application's own tool before reloading or restarting.

## 6. Protecting sensitive data

Diff can display both old and new content. If a file contains passwords, tokens, API keys, private keys, or personal data, diff output can expose secrets. Removed lines can still appear with a `-` prefix.

Use `diff: false` for sensitive tasks:

```yaml
- name: Ghi cau hinh co API token
  ansible.builtin.template:
    src: templates/agent.conf.j2
    dest: /etc/example/agent.conf
    owner: root
    group: root
    mode: "0600"
  diff: false
```

Distinctions:

| Mechanism | Effect |
| --- | --- |
| `diff: false` | Disables before/after diff output for the task. |
| `no_log: true` | Hides task results more broadly from output/callbacks. |
| Ansible Vault | Encrypts secrets at rest. Does not automatically mask all runtime output. |

If a token appears in module arguments or API results, `diff: false` is insufficient; consider `no_log: true`, store secrets in Vault/a secret manager, and do not print secret variables via debug. `no_log` also does not make all debug statements safe.

You can enable `diff: true` on tasks confirmed to hold non-sensitive content. This keyword cannot generate a diff for a module that does not support diff mode. Avoid enabling `DIFF_ALWAYS` on shared controllers if the repository contains files with secrets.

## 7. Limiting review scope

Diffing across many hosts can generate large output. Limit to one host or a small group:

```bash
ansible-playbook -i inventory/hosts.ini site.yml --check --diff --limit app01
```

A progressive expansion workflow:

1. Review one representative host from each configuration group.
2. Check hosts with custom variables or non-standard state.
3. Expand to a staging batch.
4. Deploy to production using approved `serial` batching.

Do not assume one host represents the entire group if `host_vars`, facts, OS versions, or file states differ.

Combine the steps:

```bash
ansible-playbook -i inventory/hosts.ini site.yml --syntax-check
ansible-playbook -i inventory/hosts.ini site.yml --list-hosts
ansible-playbook -i inventory/hosts.ini site.yml --check --diff --limit app01
```

- `--syntax-check`: checks playbook syntax.
- `--list-hosts`: identifies selected hosts.
- `--check --diff`: predicts and displays changes for supported modules.

## 8. Pre-deployment review workflow

```text
Syntax check
      |
      v
Identify inventory and hosts
      |
      v
Check mode + diff on narrow scope
      |
      v
Review before / after and secrets
      |
      v
Application-level validation
      |
      v
Approval
      |
      v
Real deployment in batches
      |
      v
Health check and state verification
```

Reviewers should confirm:

- Which files are added, modified, or removed.
- Whether paths, owner, group, and mode are correct.
- Whether port, endpoint, DNS, certificate, or policy changes are appropriate.
- Which hosts have diffs differing from the representative host.
- Which tasks are skipped in check mode and whether later tasks depend on them.
- Whether diffs or logs contain secrets.
- Whether validation and rollback steps are in place.

Between review and deployment, host state may change. Keep the exact approved commit, inventory, and variables; after deployment, run health checks and verify the actual state.

## 9. Hands-on on localhost: template review

This lab creates a directory under the user's home folder and uses `ansible.builtin.template`. Root privileges are not required.

### Step 1 — Create the template

```bash
mkdir -p ~/ansible-diff-lab/templates ~/ansible-diff-lab/output
cd ~/ansible-diff-lab

cat > templates/app.conf.j2 <<'EOF'
[server]
listen_port = {{ app_port }}
workers = {{ app_workers }}

[logging]
level = {{ log_level }}
EOF
```

### Step 2 — Create the playbook

```bash
cat > review.yml <<'EOF'
---
- name: Review template tren localhost
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    app_port: 8443
    app_workers: 4
    log_level: info
  tasks:
    - name: Render app config
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: "{{ playbook_dir }}/output/app.conf"
        mode: "0644"
EOF
```

### Step 3 — Validate and view predicted diff

```bash
ansible-playbook -i 'localhost,' review.yml --syntax-check
ansible-playbook -i 'localhost,' review.yml --check --diff
```

On the first run, the destination file does not exist yet, so the predicted diff can display the entire new content. Check mode does not create the real file. Verify:

```bash
test ! -e output/app.conf && echo "Check mode: file chua duoc tao"
```

### Step 4 — Create the real file, then inspect diff on change

```bash
ansible-playbook -i 'localhost,' review.yml
```

Change `app_port` from 8443 to 9443 in the playbook, then run:

```bash
ansible-playbook -i 'localhost,' review.yml --check --diff
grep '^listen_port' output/app.conf
```

The predicted diff shows the port changing from 8443 to 9443; `grep` still prints 8443 because check mode did not modify the file.

### Step 5 — Apply after review

```bash
ansible-playbook -i 'localhost,' review.yml
grep '^listen_port' output/app.conf
```

The real run result must be 9443. Run it again to observe idempotency; if content and metadata are unchanged, the template task normally reports `ok`.

### Step 6 — Disable diff for a task

Add `diff: false` to the template task, change `app_workers` from 4 to 6, and run `--check --diff`. The task can still report predicted changed, but before/after output is hidden. Test only with lab files containing no sensitive data.

## 10. Common errors and troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Ran `--diff` but file still changed | `--diff` is not check mode. | Use `--check --diff` to review predicted changes. |
| No before/after shown | Module does not support diff or there are no changes. | Check module diff mode attribute and task status. |
| Task changed but diff is empty | Module reported changed without providing a content diff. | Use separate checks, module output, or application tests. |
| Diff is too long | Running across too many hosts or large files. | Use `--limit`, review per group. |
| Diff exposes token/password | Secret is in the file content. | Set `diff: false`, consider `no_log: true`, use Vault. |
| Removed secret line still exposed | Diff shows old content with minus signs. | Suppress diff entirely for sensitive tasks. |
| Check mode skips command/shell | Module has partial support or cannot predict. | Do not infer from skipped tasks; test in staging. |
| Subsequent task fails because file does not exist | Previous task only predicted creating the file. | Separate phases or test in lab. |
| Diff differs across hosts | Variables or current states differ. | Review different hosts/variable groups. |
| `diff: false` still exposes token in arguments | Only suppressed diff, not result/arguments. | Use `no_log: true` and avoid debugging secrets. |
| Diff looks right but app fails to run | Diff does not verify application syntax/semantics. | Validate with application tools before reload. |

## 11. Review checklist

1. Have you verified the right inventory, plays, and hosts using `--list-hosts`?
2. Did you use `--check --diff` rather than `--diff` alone when the goal is a dry run?
3. Do the modules support check mode and diff mode?
4. Did you distinguish tasks reporting changed from tasks providing content diffs?
5. Did you review changes to ports, endpoints, permissions, certificates, and authentication?
6. Does the old or new file contain secrets or personal data?
7. Do sensitive tasks have appropriate `diff: false` or `no_log: true`?
8. Did you constrain `--limit` and inspect different host groups?
9. Can tasks depending on newly created files run in check mode?
10. Are validation, approval, real deployment, and health checks in place?

## 12. Self-check questions

1. What is the difference between `--diff` and `--check --diff`?
2. What content do `-` and `+` represent in a unified diff?
3. Why might a task report changed without producing a diff?
4. Why can check mode leave a later task missing a file or registered result?
5. Which module is appropriate for reviewing templates?
6. How does `diff: false` differ from `no_log: true`?
7. Why can a removed secret line still be exposed in a diff?
8. Why should `--limit` be used when reviewing a large inventory?
9. Does a clean diff prove an application will start?
10. After approval, what must be done to verify changes were applied?

**Hints:** (1) `--diff` runs normally and can modify the system; `--check --diff` predicts with supporting modules. (2) `-` is old content, `+` is new content. (3) The module may not support diff. (4) Check mode does not apply predicted files and modules may be skipped. (5) `ansible.builtin.template`. (6) `diff: false` hides only the diff, whereas `no_log` hides task output more broadly. (7) Old lines still appear with a `-` prefix. (8) Reduces output and focuses review. (9) No, application validation/testing is needed. (10) Run the real deployment within the approved scope, then check files, services, and health.

## References

- [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Playbook keywords: diff](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — `ansible.builtin.template` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — `ansible.builtin.copy` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/copy_module.html)
- [Ansible — Logging output and protecting sensitive data](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html)

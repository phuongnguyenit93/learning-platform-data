# Designing Compensation and Rollback Instead of Assuming Playbooks Are Transactions

## 1. Why isn't a playbook automatically a transaction?

A deployment typically involves multiple changes: backing up a config file, writing the new version, checking syntax, reloading the service, and verifying a health endpoint. If the final step fails, earlier tasks may **already have created side effects** on the target host. Ansible does not automatically revert all resources back to their initial state like a transaction manager.

In module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, learners automate infrastructure configuration through inventories, connections, playbooks, modules, Jinja2 variables, roles/collections, Vault, and pre-run change checks. When these steps affect multiple machines or external systems, you need a verifiable recovery policy.

Two concepts to distinguish:

- **Rollback:** returning a component to its previous version or state, such as restoring a configuration file from a backup copy.
- **Compensation:** executing a new action to reverse or mitigate business side effects that already occurred, such as revoking newly granted permissions or issuing a refund request.

A playbook can coordinate checkpoints, `block/rescue/always`, backups, and verification tasks to perform compensation. Even so, it remains a **stateful orchestration workflow**, not an atomic transaction spanning all hosts, services, and external systems.

After this lesson, you will be able to:

1. Explain why multi-task playbooks are not atomic by default.
2. Identify checkpoints, pre-change state, and rollback triggers.
3. Use `block`, `rescue`, and `always` for intentional error handling.
4. Back up, deploy, validate, and restore configuration files.
5. Preserve a failed status after a successful rollback so reports are not misleading.
6. Design multi-host rollouts with bounded scope, stop criteria, and recovery paths.
7. Recognize non-reversible side effects such as data migrations or sent emails.

## 2. How do transactions and compensation workflows differ?

In databases, transactions can provide ACID properties: atomicity, consistency, isolation, and durability. With an atomic transaction, changes either commit together or roll back via the transaction engine.

An Ansible playbook invokes multiple modules and services across different connections. Each task can complete independently and leave immediate side effects on managed nodes or external systems. If a later task fails, Ansible has no shared transaction log to undo all prior modifications automatically.

| Criterion | System-managed transaction | Multi-task Ansible playbook |
| --- | --- | --- |
| Atomicity | Can be guaranteed within transaction scope | Not by default; earlier tasks may have persisted changes |
| Consistency | Enforced by transaction constraints and logic | Depends on validators, health checks, and playbook policy |
| Isolation | Isolation mechanisms provided by transaction engine | Other hosts or services may observe intermediate states |
| Durability | Managed by transaction engine | Depends on modules, filesystems, and target systems |
| Rollback | Can be executed by transaction engine | Must explicitly design backups and recovery actions |

Example:

```text
1. Create release directory
2. Back up current configuration
3. Write new configuration file
4. Check syntax
5. Reload service
6. Call health endpoint
```

If step 5 fails, the new file may already sit on disk. If step 6 fails, the service may already have loaded the new config yet fail to serve properly. Ansible does not automatically know to restore the old file, reload the old version, and re-verify the system.

A recovery workflow must answer:

- **What changed?** Files, packages, services, permissions, data, or external resources.
- **What was the prior state?** Are backups, version IDs, or snapshots available?
- **What triggers recovery?** Failed validator, failing health check, or exceeded error threshold?
- **In what order must compensation run?** For example, restore file first, then reload service.
- **What if rollback also fails?** Preserve logs, checkpoints, and escalate to manual recovery.

## 3. Choosing rollback or compensation

Not every side effect can be reversed by copying an old file back.

| Resource/change | Appropriate strategy | Limitations |
| --- | --- | --- |
| Configuration file | Back up, validate new file, restore old version | Must preserve owner, mode, ACLs, SELinux context when needed |
| Package | Record old version and reinstall if repo retains that package | Accompanying dependencies or migrations may be irreversible |
| Service | Restore config then reload/restart | Active sessions and side effects are not automatically recovered |
| Application release | Switch current pointer or traffic back to old release | Must retain old release and check compatibility |
| Database schema | Compensating/forward-fix migration or controlled restore | Downgrading can cause data loss |
| Accounts/permissions | Revoke permissions or delete accounts created during run | Cannot undo actions already performed using that access |
| External API | Send counter-request with ID/idempotency key | Partner may time out or already have processed the request |
| Email/notification | Send correction notice | Cannot unsend an already-read message |

**Rollback** returns a component to a prior version; **compensation** addresses business effects that already occurred. For instance, you can roll back a payment config file, whereas a charge already sent to a payment gateway requires a separate refund workflow.

If prior state cannot be captured or no valid compensation action exists, treat that as a deployment risk and add checkpoints or operational procedures before running.

## 4. Designing pre-change checkpoints

A checkpoint is evidence of system state prior to starting the next step. Depending on the resource, a checkpoint can be:

- A copy of the configuration file with metadata and checksum.
- The active release ID or image digest.
- Package and dependency versions.
- A database snapshot with verified restore capability.
- Load balancer pool membership.
- The ID of a newly created API resource, account, or permission grant.

Useful checkpoints must be created **before side effects**, accessible inside `rescue`, and tied to a specific host/release/run. Never merely log "backed up"; record where the file lives, its checksum, and who has read access.

For Linux configuration files, a checkpoint flow typically includes:

1. Use `stat` to confirm the source file exists and is a regular file.
2. Create a backup directory with restricted permissions.
3. Copy the current file to a run-specific path.
4. Deploy the new file only after backup succeeds.
5. If later steps fail, restore the checkpoint and re-verify the service.

Backup paths should incorporate a pipeline-supplied deployment ID or release ID so consecutive runs do not overwrite one another. If the file is a symlink, has ACLs, or carries SELinux contexts, decide explicitly which attributes must be preserved.

## 5. block, rescue, and always

Ansible lets you group tasks in a `block` with branches:

- `block`: normal work.
- `rescue`: runs when a task inside `block` returns `failed`.
- `always`: cleanup or logging tasks running after `block`/`rescue` per Ansible's execution flow.

```yaml
---
- name: Deploy application with recovery branch
  hosts: app
  tasks:
    - name: Change application configuration
      block:
        - name: Execute deployment steps
          ansible.builtin.debug:
            msg: "Deploy new version"
      rescue:
        - name: Handle when a step fails
          ansible.builtin.debug:
            msg: "Execute rollback or compensation"
      always:
        - name: Record workflow completion
          ansible.builtin.debug:
            msg: "Completed on {{ inventory_hostname }}"
```

This is an illustrative skeleton, not a complete rollback workflow.

`rescue` triggers only when a task inside `block` returns `failed`. It **does not handle every error type**:

- Syntax errors or invalid task/playbook definitions do not trigger `rescue` like runtime module failures.
- `UNREACHABLE` hosts do not trigger `rescue`/`always` via normal block semantics.
- `skipped` tasks do not trigger `rescue`.

If a task in `block` fails yet all `rescue` tasks succeed, Ansible treats the failure as handled for control flow and can continue the play. Even so, the recap still records the rescued failure. If the deployment must count as failed even after successful rollback, explicitly call `ansible.builtin.fail` at the end of `rescue`.

A successful rollback only proves the system returned to a safe designed state; it does not mean the original deployment objective succeeded.

## 6. Example: back up, deploy, validate, and roll back configuration

The following example assumes `/etc/nginx/conf.d/site.conf` already exists on Linux, with Nginx and `nginx -t` installed. The Ansible user has permissions to read/write the file and reload the service. The `deployment_id` variable must be supplied by the pipeline and validated against arbitrary path traversal.

```yaml
---
- name: Deploy Nginx with checkpoint and configuration rollback
  hosts: web
  become: true
  serial: 1
  vars:
    nginx_config_path: /etc/nginx/conf.d/site.conf
    backup_root: /var/backups/ansible/nginx
    backup_path: "{{ backup_root }}/{{ deployment_id }}/site.conf"

  tasks:
    - name: Verify existing configuration file exists
      ansible.builtin.stat:
        path: "{{ nginx_config_path }}"
        follow: false
      register: nginx_config_stat

    - name: Stop if existing file is not a regular file
      ansible.builtin.assert:
        that:
          - nginx_config_stat.stat.exists | default(false)
          - nginx_config_stat.stat.isreg | default(false)
        fail_msg: "No existing configuration file available to checkpoint"

    - name: Create checkpoint directory for this deployment
      ansible.builtin.file:
        path: "{{ backup_path | dirname }}"
        state: directory
        owner: root
        group: root
        mode: '0700'

    - name: Back up current configuration on managed node
      ansible.builtin.copy:
        src: "{{ nginx_config_path }}"
        dest: "{{ backup_path }}"
        remote_src: true
        owner: root
        group: root
        mode: '0600'

    - name: Deploy and verify new configuration
      block:
        - name: Write new Nginx configuration file
          ansible.builtin.template:
            src: templates/site.conf.j2
            dest: "{{ nginx_config_path }}"
            owner: root
            group: root
            mode: '0644'

        - name: Validate syntax of new configuration
          ansible.builtin.command:
            cmd: nginx -t
          changed_when: false

        - name: Reload Nginx after validator passes
          ansible.builtin.service:
            name: nginx
            state: reloaded

        - name: Verify endpoint after reload
          ansible.builtin.uri:
            url: http://127.0.0.1/health
            status_code: 200
            return_content: false

      rescue:
        - name: Restore configuration file from checkpoint
          ansible.builtin.copy:
            src: "{{ backup_path }}"
            dest: "{{ nginx_config_path }}"
            remote_src: true
            owner: root
            group: root
            mode: '0644'

        - name: Validate syntax of restored configuration
          ansible.builtin.command:
            cmd: nginx -t
          changed_when: false

        - name: Reload Nginx with previous configuration
          ansible.builtin.service:
            name: nginx
            state: reloaded

        - name: Report deployment failure even after rollback completed
          ansible.builtin.fail:
            msg: >-
              Deployment failed at task {{ ansible_failed_task.name }}.
              Previous configuration was restored and verified.
              Cause: {{ ansible_failed_result.msg | default('no details') }}

      always:
        - name: Record checkpoint location
          ansible.builtin.debug:
            msg: "Checkpoint for {{ inventory_hostname }}: {{ backup_path }}"
```

**Reading the example:**

1. `stat` and `assert` verify a regular file exists before backing it up.
2. `copy` with `remote_src: true` backs up the file **locally on the managed node**, without downloading it to the control node.
3. `template` deploys the new file.
4. `nginx -t` validates syntax before reload. `changed_when: false` applies because this is a check command.
5. After reload, `uri` queries the endpoint on the managed node's loopback.
6. If any task inside `block` fails, `rescue` restores the checkpoint, re-validates, reloads the old configuration, and calls `fail` to preserve the deployment's failed status.
7. `always` logs the backup path; it does not delete the checkpoint because it may be needed for investigation or further recovery.

This example suits an existing Linux file. If the file is newly created, rollback should delete the new file and restore the "absent" state. If the source file is a symlink, has ACLs, or SELinux contexts, preserve those attributes according to policy. If the rescue copy, validation, or reload also fails, recovery is unconfirmed and the backup must be kept for investigation.

`/health` is merely an example; substitute your real health check. Use retries/backoff before concluding the application is unhealthy to avoid rolling back on transient glitches.

## 7. Recording failure details after rollback

Inside `rescue`, Ansible exposes two special variables:

| Variable | Contents |
| --- | --- |
| `ansible_failed_task` | Task that returned `failed` and triggered rescue |
| `ansible_failed_result` | Return result of that task, similar to `register` data |

```yaml
rescue:
  - name: Record failing task
    ansible.builtin.debug:
      msg:
        failed_task: "{{ ansible_failed_task.name }}"
        failure_message: "{{ ansible_failed_result.msg | default('no details') }}"
```

Log only fields permitted to be shared; module results can contain internal paths, arguments, or sensitive data. Never send passwords/tokens to logs or ticketing systems.

After `rescue` finishes cleanly, Ansible can continue the play as though the block error were resolved. If the pipeline must report deployment failure, end `rescue` with `ansible.builtin.fail`. If policy treats rollback as an acceptable recovered state and lets the play continue, emit separate metrics/statuses distinguishing "deployment succeeded" from "rolled back."

## 8. always and cleanup

`always` suits removing temporary files, releasing locks, recording end timestamps, or clearing maintenance markers when conditions permit.

```yaml
tasks:
  - name: Run validator with temporary file
    block:
      - name: Create temporary file
        ansible.builtin.tempfile:
          state: file
          suffix: .conf
        register: validator_temp

      - name: Check temporary file
        ansible.builtin.command:
          cmd: "/usr/local/bin/config-check {{ validator_temp.path }}"
        changed_when: false

    always:
      - name: Remove temporary file if created
        ansible.builtin.file:
          path: "{{ validator_temp.path }}"
          state: absent
        when: validator_temp is defined and validator_temp.path is defined
```

This is a snippet; the validator must exist on the managed node. `always` is not guaranteed to run on every failure: unreachable hosts or invalid task definitions do not trigger `always` via standard block semantics. Do not delete checkpoints in `always` if they are still needed for a second rollback or investigation. Distinguish **temporary artifacts** from **recovery checkpoints** and apply separate retention rules.

## 9. Multiple hosts: compensation is not an atomic cluster-wide rollback

Suppose a play runs across three hosts:

```text
web01: deploy succeeded
web02: deploy failed, rollback succeeded
web03: not started yet
```

At this point the cluster is heterogeneous: `web01` runs the new version, `web02` runs the old version, and `web03` is untouched. Ansible does not automatically revert `web01` simply because `web02` failed.

```mermaid
flowchart TD
    A["Start batched rollout"] --> B["Update web01"]
    B --> C{"Health check web01"}
    C -->|"Pass"| D["Record web01 on new version"]
    C -->|"Fail"| E["Roll back web01"]
    D --> F["Update web02"]
    F --> G{"Health check web02"}
    G -->|"Pass"| H["Record web02 on new version"]
    G -->|"Fail"| I["Roll back web02"]
    I --> J["Stop rollout and assess cluster"]
    H --> K["Continue to next batch"]
```

Strategies to consider:

| Strategy | When a host fails | Suitable when |
| --- | --- | --- |
| Roll-forward | Keep updated hosts on new version, fix failing host and continue | Versions are backward-compatible |
| Per-host rollback | Failed host reverts to old version; healthy hosts keep new version | Temporary mixed versions are acceptable |
| Full-batch rollback | Revert all updated hosts back to old version | Cluster uniformity is mandatory and rollback is tested |
| Stop and hold state | Do not touch remaining hosts; collect evidence and escalate | Root cause unclear or rollback carries risk |

`serial` limits hosts per batch; it does not roll back earlier batches automatically. `any_errors_fatal: true` can stop the play on remaining hosts on critical failure, yet it also does not revert already-updated hosts.

```yaml
---
- name: Deploy one machine at a time and stop on failure
  hosts: web
  serial: 1
  any_errors_fatal: true
  tasks:
    - name: Deploy and verify version
      block:
        - name: Invoke actual deployment task
          ansible.builtin.debug:
            msg: "Replace with tested deployment actions"

        - name: Verify health check
          ansible.builtin.assert:
            that:
              - deployment_health_ok | default(false) | bool
      rescue:
        - name: Run recovery workflow for current host
          ansible.builtin.debug:
            msg: "Replace with actual recovery tasks"

        - name: Preserve failed status to stop rollout
          ansible.builtin.fail:
            msg: "Host failed health check; stopping rollout"
```

This skeleton neither installs software nor rolls back; replace `debug` tasks with tested actions. `fail` at the end of `rescue` preserves the deployment failure so execution does not continue as if the goal succeeded.

## 10. Compensation for APIs and data side effects

Some actions cannot be restored by copying files, such as API calls creating cloud resources, granting IAM permissions, enqueueing jobs, or running database migrations.

If a task creates a resource via an API, capture the returned ID:

```yaml
- name: Create test resource via API
  ansible.builtin.uri:
    url: "{{ api_base_url }}/resources"
    method: POST
    body_format: json
    body:
      name: "{{ resource_name }}"
    status_code: 201
  register: create_resource_result

- name: Store ID for compensation
  ansible.builtin.set_fact:
    created_resource_id: "{{ create_resource_result.json.id }}"
```

This example assumes the API returns JSON containing `id`, supports POST, and uses secure authentication. When compensating, delete only the resource created by this run:

```yaml
- name: Delete newly created resource if compensation needed
  ansible.builtin.uri:
    url: "{{ api_base_url }}/resources/{{ created_resource_id }}"
    method: DELETE
    status_code:
      - 200
      - 202
      - 204
      - 404
  when: created_resource_id is defined
```

`404` is accepted so deletion can be retried cleanly on compliant APIs. Real APIs may return other codes; read the API contract first. Never delete resources by name alone without verifying ownership. When a POST times out, the resource may already have been created even though Ansible received no response; use idempotency keys or lookup reconciliation before retrying.

### Database migrations

Data migrations require dedicated strategies:

- **Expand-contract:** add backward-compatible schema changes, deploy app supporting both versions, migrate data/traffic, then drop old elements in a later phase.
- **Forward fix:** resolve defects with a new migration instead of attempting schema downgrades.
- **Backup/restore:** use only when consistency, snapshot point-in-time, and restore capability are verified; restoring can lose valid writes made after the snapshot.

Never place `DROP COLUMN` or a database restore inside `rescue` as a generic undo step. Once a migration writes new data, recovery must account for data loss and active transactions.

## 11. Handlers and rollback

A task deploying a template can notify a reload handler. If a subsequent task fails before flushing, handlers may remain unexecuted on that host by default. The file on disk changed while the service still runs with old state.

A clean structure:

1. Validate new content with `template`'s `validate` parameter or a validator task before notifying.
2. Use `meta: flush_handlers` at a defined checkpoint to apply changes before running health checks.
3. If health checks fail, roll back the old file and reload again.
4. If the host is unreachable, fall back to out-of-band recovery.

```yaml
tasks:
  - name: Deploy validated configuration file
    ansible.builtin.template:
      src: app.conf.j2
      dest: /etc/app/app.conf
      validate: "/usr/local/bin/app-config-check %s"
    notify: reload app service

  - name: Flush handlers so service loads configuration
    ansible.builtin.meta: flush_handlers

  - name: Verify health endpoint after reload
    ansible.builtin.uri:
      url: http://127.0.0.1:8080/health
      status_code: 200
```

`validate` runs the checker on a temporary file before overwriting the destination. The validator command and `%s` placeholder must fit the application; this is not a general-purpose shell pipeline. If the health check fails, the error-handling branch should restore the backup and explicitly notify/reload the previous configuration.

## 12. Idempotency of compensation steps

A solid compensation flow must tolerate retries—for instance, if orchestration times out or an operator re-runs the playbook.

| Compensation step | Repeatable design | Risk |
| --- | --- | --- |
| Restore file | Copy identified checkpoint to exact destination | Backup overwritten or wrong release ID |
| Delete resource | Delete by recorded ID, accept absent status if API permits | Accidentally deleting a resource from another run |
| Revoke permissions | Set absent/revoke for exact principal and resource | Revoking shared permissions needed elsewhere |
| Shift traffic | Select explicit release ID and verify routing | Switching to an incompatible release |
| Restore database | Follow runbook with verified snapshot and checkpoint | Losing data committed after snapshot |

Track state by deployment ID, release ID, or transaction ID so compensation affects only resources belonging to that run. Avoid relying on unvalidated display names or timestamps.

## 13. Common failures and limitations

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Earlier task changed file, later task failed | Ansible does not auto-roll back side effects | Create checkpoints and use `rescue` |
| Rescue succeeded yet pipeline stayed green | Ansible treats handled block errors as resolved | Call `fail` after rollback if deployment must fail |
| Rescue did not run | Parse/definition error, unreachable host, or task did not return `failed` | Classify errors and maintain out-of-band recovery |
| Always did not run | Failure bypassed block handler, e.g., unreachable | Never depend solely on on-host cleanup for hard guarantees |
| Rollback copy succeeded yet service stays broken | Service not reloaded or old config also invalid | Validate, reload, health check, and alert |
| Backup missing | Checkpoint failed or was never created | Do not deploy when mandatory checkpoints are unavailable |
| Rollback failed | Permissions, disk, file, service, or connection unavailable | Retain backup/logs, stop rollout, escalate recovery |
| Host A on new version, Host B on old version | Multi-host rollout is not atomic | Choose roll-forward, per-host rollback, or full-batch rollback |
| Handler skipped after task failure | Pending handlers normally skip on failed hosts | Use explicit flush/force safely or explicit rollback |
| Compensation created duplicate effects | Non-idempotent operation or missing ID | Store idempotency keys and step outcomes |

Four things rescue cannot replace:

1. **Out-of-band access:** if a host is unreachable, Ansible cannot copy/restore over a lost connection.
2. **Restorable backups:** a file checkpoint does not prove databases or application states are backed up.
3. **Version compatibility:** restoring an old config file does not guarantee the old version works with current data.
4. **Post-recovery observation:** health checks and state verification are required to confirm service restoration.

## 14. Pre-deployment checks

```bash
# Syntax check
ansible-playbook -i inventory.ini deploy.yml --syntax-check

# Confirm hosts in scope
ansible-playbook -i inventory.ini deploy.yml --list-hosts

# Simulate changes if modules support it
ansible-playbook -i inventory.ini deploy.yml --check --diff

# Test on one authorized host
ansible-playbook -i inventory.ini deploy.yml --limit web01
```

`--check` does not prove `rescue` branches, API compensation, or rollbacks will succeed. Some modules lack full check-mode support; tasks depending on earlier task outputs may lack data to evaluate. `--diff` can reveal configuration contents, so control output and log access.

After testing, verify:

- New/restored files have proper owner, group, mode, and context.
- Validators pass.
- Services are active/running.
- Health endpoints and dependencies work properly.
- Checkpoints match the deployment ID and remain readable.
- Reports distinguish deployment success, rollback success, and rollback failure.

## 15. Hands-on exercises

Practice on Linux VMs or an authorized lab environment. Never simulate production data rollbacks with destructive commands.

1. **Transaction analysis:** list six tasks in a deployment and identify which ones produce side effects.
2. **Checkpoint:** copy a test config file into a private backup directory with restricted permissions; verify its checksum.
3. **Rollback:** replace the test file with an intentionally invalid template, trigger the validator, restore the backup, and verify original content.
4. **Preserve failure:** end `rescue` with `ansible.builtin.fail`; distinguish deployment failed from rollback completed.
5. **Cleanup:** create a temporary file inside `block` and delete it in `always`; test both success and failure paths.
6. **Unreachable:** explain why `rescue` cannot recover a disconnected machine and design an out-of-band console path.
7. **Multiple hosts:** use `serial: 1` across two lab VMs; make the second host's health check fail and record each host's state.
8. **API compensation:** create a resource, record its ID, delete by ID when a later step fails; handle timeouts where the resource may already exist.
9. **Database:** pick a hypothetical migration and design an expand-contract or forward-fix plan; state risks of restoring a snapshot after new writes occur.

**Completion criteria:** you can explain why playbooks are not transactions, create pre-change checkpoints, restore files via `rescue` while preserving failed deployment status, and identify multi-host or external side effects needing dedicated compensation.

## 16. Official References

- [Ansible — Blocks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html): `block`, `rescue`, `always`, `ansible_failed_task`, and `ansible_failed_result`.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): failed tasks, unreachable hosts, `force_handlers`, `failed_when`, and `changed_when`.
- [Ansible — Strategies and rolling updates](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): `serial`, batches, and multi-host orchestration.
- [Ansible — ansible.builtin.copy](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/copy_module.html): copying files, `remote_src`, and file attributes.
- [Ansible — ansible.builtin.template](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): rendering configurations and the `validate` parameter.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): simulation limits and inspecting diffs before deployment.

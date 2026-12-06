# Side Effects of Scripts, External Commands, and Non-Idempotent Operations

Infrastructure as Code (IaC) aims to describe the desired infrastructure state so tools can bring the actual environment to that state. During deployments, teams often combine declarative code with scripts, shell commands, external APIs, or database operations. These operations can produce side effects outside the state managed by the IaC tool.

A script that succeeds once is not guaranteed to be safe when run again. Pipelines may retry after timeouts, operators may re-run jobs, or a deployment may fail after part of its operations have completed. If a command creates another user, appends a line to a file, issues a resource creation request, or inserts new data on each run, repeating it can cause duplicates or drift the environment away from the desired state.

Understanding side effects and idempotence helps in designing scripts that can run repeatedly, handle partial failures, and integrate safely with IaC workflows.

## 1. What Is a Side Effect?

A *side effect* is a change an operation produces outside its direct return value. In infrastructure management, side effects can include:

- Creating, modifying, or deleting cloud resources.
- Changing configuration files, ownership, permissions, or service status on a server.
- Creating accounts, groups, keys, or permissions in an identity system.
- Writing records to a database, sending notifications, or triggering another workflow.
- Modifying DNS, firewalls, load balancer configurations, or monitoring systems.
- Sending requests to provider APIs or third-party services.

Side effects are not inherently bad. Creating a subnet or updating a server configuration are necessary side effects during infrastructure deployment. Risk arises when side effects are not clearly documented, not tracked, or produce different results every time the same operation is executed.

A common issue is that IaC tools manage the state of declared resources, but do not necessarily understand everything a script or external command has changed. For example, Terraform knows a virtual machine was created, but does not know how many emails a script sent, how many application accounts it created, or how many lines it appended to a file on that host. This external state easily becomes a source of drift.

## 2. Distinguishing Idempotent and Non-Idempotent Operations

An operation is **idempotent** if executing it once or multiple times on the same initial state leaves the system in the same final state. This concept can be expressed as:

\[
f(f(x)) = f(x)
\]

Where `x` is the state before the operation and `f` is the operation to perform. After the first execution, re-running does not further change the target state.

A **non-idempotent** operation can produce cumulative changes on each run. For example, a command that appends a line to a file makes the file longer with every execution. Calling an API to create a new object can also create an additional object on retry.

| Operation | Typical Property | Why |
|---|---|---|
| Create a directory with `mkdir -p` | Idempotent with respect to directory existence | If the directory exists, subsequent runs preserve its existence |
| Write desired config content via file management | Can be idempotent | Final content is reconciled against declared content |
| `echo "setting=value" >> app.conf` | Not idempotent | Every run appends another line |
| Create a user without checking current state | Non-idempotent or error-prone on re-run | Subsequent runs may fail as already existing or create another identity depending on tool |
| Send `POST /resources` API to create a resource | Typically non-idempotent | Each request may create a new resource |
| Update a resource to a fixed config via `PUT` API | Usually idempotent | Repeatedly setting the same desired representation keeps the same state |
| Increment a counter by one | Not idempotent | Each run increases the value |
| Ensure a package at a specific version is installed | Can be idempotent | Final state is the package at the desired version |

Idempotence depends on the actual semantics of the command and the state under consideration. For example, `touch file` ensures a file exists, yet may update its modification timestamp on each run. If another system tracks modification time, the operation still has an observable side effect. Therefore, clarify which state must remain stable and which side effects are acceptable.

## 3. Why Scripts and External Commands Easily Cause Drift

Scripts are often written to execute a sequence of actions: check conditions, run commands, write files, start services, and report results. That sequence can be interrupted at any step.

For example, a script has these steps:

1. Create an application account.
2. Create a data directory.
3. Write configuration.
4. Start the service.
5. Send a completion notification.

If the script completes the first three steps and fails when starting the service, the next run starts from the beginning. If early steps do not check state, the script may create duplicate accounts, write duplicate configuration, or create directories with incorrect ownership. The completion notification might also be sent multiple times if sending succeeded but the response timed out.

Common causes include:

- **Retry after timeout:** the caller retries because no response arrived, even though the first operation may have completed on the service side.
- **Partial failure:** some steps modified the system before a command returned an error.
- **Concurrent execution:** two pipelines or two operators check and execute the same operation simultaneously, causing a race condition.
- **Changing inputs:** the script depends on the current time, random numbers, API data, or unpinned content.
- **Out-of-state changes:** the script updates parts of the system not tracked directly by the IaC tool.
- **Irreversible actions:** sending emails, issuing invoices, rotating keys, deleting data, or triggering external workflows.

Never assume a command runs strictly once. In distributed systems, a caller may not know whether the receiver completed the operation when a connection drops. Retries are necessary for reliability, but are only safe when operations are idempotent or protected by deduplication mechanisms.

## 4. Identifying Non-Idempotent Commands

When reading scripts or IaC configurations, watch for these patterns:

| Command or Behavior Pattern | Side Effect on Re-Run | Question to Check |
|---|---|---|
| Appending content with `>>` | File accumulates duplicate lines or config blocks | Can we replace full content or update only when different? |
| `useradd`, `groupadd`, or key creation | Fails because object exists or creates another object | Are identity and desired attributes checked? |
| `curl -X POST` creating resources | May create multiple identical resources | Does the API support idempotency keys or unique identifiers? |
| `INSERT` new records | May create duplicate rows | Is there a unique key, upsert, or migration ledger? |
| `counter = counter + 1` | Value increases on every retry | Can the operation set a target value or record once? |
| Naming resources with timestamps/random values | Every run generates a new name | Should the name be stable and derived from inputs? |
| Sending emails or notifications | Recipients may receive multiple copies | Is there a unique event ID and deduplication? |
| Deleting and recreating resources | May cause downtime or data loss | Can it update in place or use a safe replacement strategy? |

External commands must also be evaluated against the tool's contract. A command named `deploy`, `sync`, or `configure` is not guaranteed to be idempotent. Know whether it creates or updates, whether it checks current state, and how it behaves when called twice.

## 5. Designing Repeatable Scripts

A useful principle is to describe the target state, inspect the current state, and perform only necessary changes. When declarative configuration management tools are available, prefer declarative resources over custom scripts.

### Use State-Ensuring Operations

Commands like `mkdir -p` express the intent "ensure the directory exists." For configuration files, use file management modules capable of comparing contents and writing only when needed.

Ansible example:

```yaml
- name: Ensure application configuration directory exists
  ansible.builtin.file:
    path: /etc/myapp
    state: directory
    owner: root
    group: myapp
    mode: '0750'

- name: Ensure application configuration has desired content
  ansible.builtin.copy:
    dest: /etc/myapp/app.conf
    owner: root
    group: myapp
    mode: '0640'
    content: |
      listen_port=8080
      log_level=info
  notify: Reload myapp

handlers:
  - name: Reload myapp
    ansible.builtin.service:
      name: myapp
      state: reloaded
```

The `file` and `copy` modules target declared state: the directory has the right attributes and the file has the right content. The handler triggers only when file content changes, avoiding unnecessary service reloads on every run. Service names and ownership in the example should be adjusted to match the actual OS and application.

### Check Conditions Before Creating or Updating

If shell scripting is unavoidable, inspect whether the object exists and check its attributes before creating it. Simple example:

```bash
if ! id appsvc >/dev/null 2>&1; then
  useradd --system --create-home appsvc
fi
```

This snippet avoids calling `useradd` when the user exists, yet checking existence alone does not verify that the current UID, group, shell, or home directory matches expectations. A complete script must verify and adjust those attributes, or use a declarative user management module. Check-then-create can also hit a race condition if multiple processes run concurrently; use locks or coordinated management when parallel execution is allowed.

### Avoid Appending Data on Every Run

The following pattern is unsafe on retries:

```bash
echo "APP_PORT=8080" >> /etc/myapp/app.env
```

Each run appends a new line. If a program reads variables sequentially, the last value may override earlier ones; if it parses all lines, duplicate entries can produce unpredictable behavior.

Use a file management tool to set target content. If writing a custom script is necessary, generate the desired content, compare it with the existing file, and replace only when different. Writing to a temporary file on the same filesystem and renaming reduces the risk of readers seeing partially written content. Handle permissions, temp file cleanup, and reload errors separately; an atomic file swap does not automatically make subsequent steps atomic.

## 6. Calling APIs and External Commands Safely

Resource-creation APIs often use `POST`. If a client sends a request, the server creates the resource, and the response is lost, the client cannot be sure whether creation succeeded. Resending a `POST` may create a second object.

Ways to reduce this risk include:

- **Idempotency key:** send a unique identifier representing a single business intent. The server stores the result for that key and returns the same result upon receiving repeated requests rather than creating a new object.
- **Stable identifier:** use a natural key or name derived from environment and service, then invoke create-or-update by that identifier if the API supports it.
- **PUT or upsert:** prefer operations setting a resource to its desired representation when the API contract defines clear replacement behavior.
- **Re-read after timeout:** query by identifier or idempotency key to check whether the previous operation succeeded before resending.
- **Unique constraints:** enforce server-side unique constraints or conditional writes to prevent two concurrent requests from creating the same logical object.

Performing a `GET` followed by a `POST` is insufficient on its own to prevent duplicates. Two clients may both read that the resource does not exist and both send `POST`. Checking and creating must be protected via atomic operations, locks, unique constraints, or server-side idempotency.

For external commands, pin tool versions, inputs, and environment scope. Inspect exit codes, timeouts, output, and post-run state. Do not assume a command succeeded simply because the process exited; some commands return errors after applying partial changes.

## 7. Side Effects in Terraform and IaC Workflows

Terraform is designed to manage resources through configuration and state. Provisioners like `local-exec` and `remote-exec` allow running external commands, but they do not turn those commands into fully declarative resources.

- `local-exec` runs a command on the machine executing Terraform, such as a CI/CD runner.
- `remote-exec` runs a command on the remote machine over a configured connection.
- Provisioners are typically used in situations where the provider or resource lacks a better mechanism. Their side effects can fall outside Terraform's direct tracking and convergence.

For example, if a provisioner runs `echo instance-id >> inventory.txt`, every time the provisioner executes it may append another entry. The inventory file then no longer reflects a single current state, instead holding a cumulative history that may include duplicate IDs or deleted resources.

If a provisioner must be used, ensure you:

- Make the script repeatable without producing duplicate results.
- Use stable inputs and track the version or checksum of executed content.
- Explicitly handle timeouts, partial failures, and retries.
- Avoid using provisioners as the primary mechanism for installing or configuring applications when images, cloud-init, user data, configuration management tools, or deployment pipelines are more appropriate.
- Verify results on the target system rather than relying solely on exit codes.

Attributes such as `triggers` on `null_resource` or `terraform_data` can control when a provisioner re-runs based on input values. They do not make the command itself idempotent. If a trigger changes or the resource is replaced, the command may run again; the script itself must still handle repeated execution and partially modified state.

Prefer provider resources and declarative modules to describe infrastructure. Treat provisioners as a last resort for tasks lacking proper management mechanisms, while limiting side effects and tracking external state when needed.

## 8. Database Migrations and Long-Lived Impact Operations

Database migrations are a classic example of operations requiring careful control. A `CREATE TABLE` command can fail if the table exists; an `INSERT` can create duplicate rows; a schema change may not be trivially reversible.

Common practices include:

- Version migrations and record applied migration history in a ledger table.
- Give each migration a unique identifier; the migration tool checks the ledger before re-running.
- Use transactions when the database engine and change type support atomic execution.
- Design seed data with unique keys and appropriate upsert operations so duplicate rows are not inserted.
- For major schema changes, consider an expand-and-contract strategy: add compatible structures, deploy updated application code, migrate data, and remove old structures in a separate step.
- Back up data and verify recovery capability before operations risking data loss.

Not all DDL statements execute identically inside transactions across every database engine. Verify database-specific behavior, lock durations, impact on active queries, and rollback capability. Mark a migration as applied only after proof that the operation completed according to the tool's rules.

## 9. Handling Retries, Partial Failures, and Concurrent Runs

A reliable workflow should assume operations can be re-invoked and can fail mid-flight. Designs should distinguish:

- **Pre-run state:** resources and data that already exist.
- **Desired state:** the final target outcome.
- **Recorded progress:** which steps have completed and been confirmed.
- **Error state:** which operations failed and whether they can be retried or require recovery.

Key techniques:

1. **Break operations into small steps:** each step has clear inputs, outputs, and completion criteria.
2. **Persist progress markers:** record operation IDs, migration versions, or workflow state so retries can resume safely.
3. **Use locks or coordination:** prevent multiple processes from modifying the same resource or writing state concurrently.
4. **Use transactions where appropriate:** group updates that must succeed together into an atomic unit.
5. **Implement idempotency on the receiver:** do not rely only on the client; the target service must recognize repeated requests.
6. **Use bounded retries with backoff:** avoid hammering overloaded or unready services.
7. **Define compensating actions:** for multi-system workflows where a single shared transaction is impossible, define compensation steps when a later step fails.
8. **Verify after retry:** read actual state and confirm the end result, rather than only checking for exit code 0.

Do not promise "exactly once" solely through client-side retries. In distributed environments, connections can drop after the receiver has executed the operation. The practical approach is combining at-least-once delivery with idempotency keys, unique constraints, transactions, or deduplication to achieve effectively-once business semantics.

## 10. Integrating Side-Effect Controls into CI/CD

IaC pipelines should validate both declarative code and scripts invoked by that code. A pipeline can include:

| Stage | Control to Enforce |
|---|---|
| Pull request | Review scripts, external commands, API endpoints, and expected side effects |
| Static checks | Detect dangerous commands, embedded secrets, deletions, or out-of-scope edits |
| Testing | Run scripts multiple times in a test environment and compare state after each run |
| Plan | Inspect IaC resources to be created, updated, replaced, or deleted |
| Approval | Review impacts absent from the plan, such as notifications or migrations |
| Apply | Enforce least privilege, state locking, and concurrency controls |
| Verification | Inspect resource state, external systems, and operation logs |

A useful test is executing the same script twice with identical inputs, then comparing system state. The second run should not create additional accounts, records, config lines, resources, or unexpected notifications. You can also test a run that partially succeeds and is aborted, then re-run to verify the script recovers properly.

Logs should capture operation IDs, target resources, script versions, timestamps, outcomes, and errors to handle. Never log tokens, passwords, private keys, or sensitive data. For high-impact create/delete operations, enforce approvals, scope limits, and predefined recovery procedures.

## 11. Pre-Use Checklist for Scripts and External Commands

- [ ] Are side effects and affected external systems clearly identified?
- [ ] Does running repeatedly with the same inputs leave the system in the same final state?
- [ ] Is current state inspected before creating or updating?
- [ ] Can a timeout happen after the receiver has completed the operation?
- [ ] Does the API provide idempotency keys, stable identifiers, or deduplication constraints?
- [ ] Does the script handle partial failures and allow safe re-runs?
- [ ] Is there a race condition risk when two pipelines run concurrently?
- [ ] Are progress markers, locks, transactions, or compensating actions in place when needed?
- [ ] Are secrets and access permissions managed securely?
- [ ] Are outcomes verified against the target system after execution?

Scripts and external commands are useful extensions to IaC workflows, yet they can create state that tools do not manage directly. By clearly documenting side effects, preferring declarative operations, designing idempotent scripts, and preparing for retries or partial failures, teams can re-run workflows more safely and keep infrastructure converging toward the desired state.

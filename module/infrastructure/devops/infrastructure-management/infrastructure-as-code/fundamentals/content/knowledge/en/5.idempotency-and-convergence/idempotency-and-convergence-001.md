# Idempotence in Infrastructure Operations

Infrastructure as Code (IaC) is often executed multiple times: when creating environments, updating configurations, recovering from incidents, or promoting changes through CI/CD. A well-designed operation should be safe to run repeatedly without producing unintended changes. This property is called **idempotence**.

Idempotence makes automation safer when a run is interrupted, an API response is lost, or a pipeline has to retry. However, an idempotent operation does not automatically guarantee that the entire system reaches the desired state. Idempotence must be combined with a description of the target state, the ability to read the actual state, and a convergence mechanism so that the system moves toward the declared configuration.

## 1. Definition of Idempotence

An operation is idempotent if executing it once or multiple times consecutively under the same conditions produces the same observable result. It can be expressed as a state transformation function \(f\):

\[
f(f(s)) = f(s)
\]

Where:

- \(s\) is the initial state of the resource.
- \(f(s)\) is the state after executing the operation once.
- \(f(f(s))\) is the state after executing the operation again on the result of the first run.

For example, the operation "ensure the Nginx package is installed" is idempotent if:

- When Nginx is not yet installed, the operation installs the package.
- When Nginx is already installed at the desired version, the operation makes no state change.
- Running the operation again does not install an extra copy or create duplicate configuration.

An important point is that the outcome must be evaluated with respect to the state the operation is responsible for managing. A command may append a log line on each run while leaving the server configuration unchanged; if the log itself is within the evaluation scope, then the operation as a whole is not strictly idempotent.

Idempotence does not require an operation to do nothing. The first run may produce significant changes; subsequent runs, once the desired state is met, will not produce additional equivalent changes.

## 2. Examples of Idempotent and Non-Idempotent Operations

Consider the following server configuration operations:

| Goal | Implementation | Behavior on Repeated Runs |
|---|---|---|
| Ensure a directory exists | Create the directory if missing | Idempotent if subsequent runs only confirm the directory already exists |
| Ensure a package is installed | Check package state and install if missing | Idempotent when the version state is defined |
| Ensure file contents match desired config | Write deterministic content to the file | Idempotent if the same input produces the same content |
| Append a line to the end of a file on each run | Unchecked append command | Not idempotent because the file grows longer after each run |
| Increase the number of instances by one unit | Call an incremental scale-up operation | Not idempotent because each run continues to increase the count |
| Ensure the number of instances equals three | Set the desired replica count to three | Idempotent if the tool applies the target state and causes no side effects |

For example, the following command is typically not idempotent:

~~~bash
echo "nameserver 10.0.0.2" >> /etc/resolv.conf
~~~

Each execution appends a new line, even when that content is already present. A safer approach is to manage the entire file content or check whether the line already exists before adding it. In configuration management systems, use a dedicated module to manage file contents if the tool supports it.

Another example is an operation that creates a resource with a new random name each time. Even if the initial goal is simply "have one server," each run may create another machine. Instead, define a resource identity, check whether the resource already exists, and update or preserve the corresponding resource.

## 3. Idempotence in IaC Tools

### Declarative Tools and State Reconciliation

Tools such as Terraform and OpenTofu take a description of the desired state, compare it against the state and information read from the platform, and generate a change plan. If the source code, state, and target system are already consistent, a subsequent apply typically requires no resource changes.

For example, if a configuration declares a bucket with fixed attributes and a previous apply created the bucket as specified, the next run should produce a plan with no changes. If an operator manually modifies an attribute, the tool can detect the drift and propose an update to bring the resource back to the declared state.

Idempotence here depends on:

- Whether the source code and inputs are stable.
- Whether the provider reads and writes resource state accurately.
- Whether the state maps resources correctly and is protected from being overwritten.
- Whether side operations or external scripts introduce repeated changes.

One should not assume that every statement or every part of a Terraform project is automatically idempotent. For example, a provisioner invoking a shell script might append lines to a file on every execution. A provider or API can also have specific behaviors. Each resource, attribute, and external task must be evaluated individually.

### Configuration Management Tools

Tools such as Ansible provide modules capable of describing the desired state. For example, the `file` module can ensure a directory exists, and the `package` module can ensure a package is installed. When the desired state is already met, the module typically reports no change.

Ansible example:

~~~yaml
- name: Ensure web service is installed and enabled
  hosts: web
  become: true
  tasks:
    - name: Ensure nginx package is present
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure nginx service is enabled and running
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
~~~

These two tasks describe the target state: the Nginx package is present, and the service is enabled and running. When the host is already in that state, re-running the playbook typically does not need to reinstall the package or restart the service.

Conversely, tasks using the `command` or `shell` modules are not inherently idempotent. The author must add a state check before running them; with these modules, attributes such as `creates` or `removes` can skip the command when a path is already in the expected state. `changed_when` is used to accurately report when a task is considered changed, but it only adjusts status reporting and does not prevent the command from running repeatedly. Always follow the tool's documentation and version specifics when choosing checking mechanisms.

## 4. Distinguishing Idempotence, Convergence, and Repeatability

These three concepts are related but describe different properties:

| Concept | Question Answered | Example |
|---|---|---|
| Idempotence | Does re-running the same operation produce additional changes? | Ensure a directory exists; the second run does not create another directory |
| Convergence | Does the process bring the actual state to the desired state? | The tool detects a missing configuration on a server and fixes it to match the declared config |
| Repeatability | Does re-running under the same conditions yield consistent results? | The same source code, variables, and provider versions produce the same expected infrastructure model |

An idempotent operation may fail to converge if it consistently maintains an incorrect state. For example, "ensure firewall rule A exists" can be idempotent, but if the desired state is actually rule B, that operation does not move the system toward the goal.

Conversely, a workflow may converge over multiple steps yet contain a non-idempotent step. For example, a deployment script might increment a release number on each run even though the service eventually gets updated. On retry, the script may create extra releases or unnecessary side effects.

The goal of IaC is to regularly inspect the actual state and drive it toward the declared state. A good convergence model needs to know the current state, the target state, and how to handle differences. Idempotence makes re-running that process safer and more predictable.

## 5. Infrastructure State Convergence Loop

The convergence process can be illustrated as follows:

~~~mermaid
flowchart TD
    A["Describe desired state"] --> B["Read current state"]
    B --> C["Compare and identify drift"]
    C --> D{"Target state reached?"}
    D -->|Yes| E["No changes needed"]
    D -->|No| F["Plan remediation"]
    F --> G["Execute operation"]
    G --> H["Re-read state"]
    H --> C
~~~

A convergence loop typically consists of:

1. **Declare the goal:** define desired resources and attributes in source code or configuration.
2. **Observe current state:** read information from state, platform APIs, or servers.
3. **Evaluate differences:** determine which attributes are missing, extra, or different from the target.
4. **Plan:** choose the operations to perform and evaluate their impact on dependent resources.
5. **Execute:** apply changes in the appropriate order.
6. **Verify:** re-read state to determine whether the system has moved closer to or reached the goal.
7. **Repeat as needed:** continue handling remaining discrepancies within retry limits and operational policies.

A system does not always converge after a single run. An API may process requests asynchronously; a resource may take time to initialize; a dependent service may be temporarily unavailable. In such cases, the tool should wait on conditions, re-read state, and handle errors in a controlled manner rather than repeatedly issuing creation commands.

## 6. Designing Idempotent Operations

To make infrastructure operations safe to re-run, design them by defining the required end state and checking before making changes.

### Use "Ensure State" Operations

Prefer expressing goals such as:

- Ensure the package is installed at the required version.
- Ensure the directory exists with a specified owner and permissions.
- Ensure the service is enabled and running.
- Ensure the replica count equals a specific value.
- Ensure the DNS record has the desired value.

These goals express the final target state. They are generally safer than relative instructions that increment/decrement or add/remove an amount per invocation.

### Use Stable Identifiers

An operation that creates a resource needs to know which resource it is managing. Use a name, business key, or stable ID within an appropriate scope; check for the resource before creating it; and store the mapping between the configuration and the actual ID. Avoid generating random names on every run unless the explicit intent is to create a new resource.

### Replace Content According to Target State

When managing configuration files, define the content or required lines in a way that does not create duplicates on subsequent runs. You can manage the entire file, manage a delimited block, or use a dedicated module to guarantee that a configuration setting appears only once.

### Control Side Effects

Operations that send notifications, create tickets, increment counters, publish releases, or send emails are usually not inherently idempotent. If retries are needed, use a unique request identifier, an idempotency key, a processed-state check, or result tracking to avoid executing side effects multiple times.

### Limit Scope of Change

An operation should manage only the attributes within its responsibility. For example, a network module manages routes and subnets; an application module manages service configuration. An overly broad scope can cause a convergence run to overwrite attributes owned by another team.

## 7. Safe Retries and Handling Mid-Run Failures

In distributed systems, a client may send an API request and receive no response due to a timeout or connection drop. In that situation, the client does not know for certain whether the operation failed or succeeded with a lost response. Resending the request can trigger a duplicate side effect if the operation is not idempotent.

A safe retry workflow should:

- Distinguish retryable errors from errors that must stop for investigation—for example, transient network errors versus configuration or permission errors.
- Use bounded backoff to avoid sending too many requests in a short period.
- Re-read state before deciding whether to create a new resource or repeat a task.
- Use an idempotency key if the API supports it so repeated requests are recognized as the same logical operation.
- Record identifiers, inputs, and results for each run to assist troubleshooting.
- Enforce retry limits and raise clear alerts when the system fails to converge.

For example, a VM creation API may accept a client token to identify a request. If the client times out and resends the same request with the same token within the API's supported window, the platform can avoid creating two virtual machines for the same logical operation. Exact behavior depends on the API; do not assume every service supports this mechanism.

HTTP also defines standard idempotent semantics for certain methods, such as `PUT` and `DELETE`. That describes the expected effect on the server's resource state when sending the same request multiple times; it does not mean every log entry, notification, or internal application side effect occurs only once. `POST` is generally not guaranteed to be idempotent under standard semantics unless the API provides additional mechanisms.

## 8. Common Causes of Lost Idempotence

| Cause | Symptom | Remediation |
|---|---|---|
| Creating resources without existence checks | Each run creates an additional object | Use stable identifiers, query beforehand, or use APIs that enforce uniqueness |
| Appending content without checking | Files or lists accumulate duplicate entries | Manage target content declaratively or check before appending |
| Using random values or current timestamps | Each run produces a different configuration | Make values stable inputs or generate them intentionally only once |
| Using relative increment/decrement commands | Counts drift after each retry | Set an explicit absolute target value |
| Scripts with external side effects | Duplicate notifications or tickets are created | Use idempotency keys and track processing state |
| Concurrent runs | Two processes both check for absence and both create the resource | Use state locking, distributed locks, or APIs with uniqueness constraints |
| State out of sync with the platform | The tool misinterprets existing resources | Re-read, refresh, or import using supported workflows |
| Unstable provider/API behavior | Same inputs yield different results | Pin versions, verify API behavior, and handle expected differences intentionally |

A common mistake is using a "check-then-create" pattern without atomicity. Two processes may concurrently read that a resource does not exist and both send creation requests. Pre-checking alone is insufficient to guarantee uniqueness under concurrency. Use locks or platform-level uniqueness constraints where available.

## 9. Evaluating Idempotence in IaC Workflows

You can evaluate operations using the following test scenarios:

1. **First run:** start from an environment without the resources and verify that the operation creates the exact desired state.
2. **Second run:** re-run the same configuration when the environment is already compliant and verify there are no unexpected changes.
3. **Controlled drift:** modify an attribute outside of IaC, then verify whether the tool detects it and brings the resource back to the target according to policy.
4. **Mid-run interruption:** simulate a timeout or failure at one step, then re-run to confirm no duplicates or data loss occur.
5. **Concurrent execution:** if the system allows multiple pipelines, test locking mechanisms and behavior when two applies target the same state.
6. **Side-effect verification:** confirm that notifications, records, files, tickets, or auxiliary resources are not duplicated after retries.

In Terraform, running `plan` after a successful `apply` is a useful way to check whether the configuration still produces expected changes. If the environment is stable and free of drift, the plan typically shows no changes. This result does not prove every external script or system is idempotent; those tasks must be tested separately.

With Ansible, you can run a playbook once, run it again, and observe the number of tasks reporting `changed`. An idempotent playbook typically has few or no tasks reporting changes on the second run if the host has not been altered. Tasks using `shell` or `command` must be reviewed separately.

## 10. Operational Principles

- Describe the desired state using concrete, stable values.
- Prefer "ensure state" operations over relative increment/decrement operations.
- Check the current state and use stable identifiers before creating resources.
- Design APIs, scripts, and jobs with deduplication mechanisms when side effects exist.
- Manage shared state with an appropriate backend, locking, and access controls.
- Handle retries by error class, with backoff and an upper limit on attempts.
- Verify post-execution state rather than relying solely on command exit codes.
- Test second runs, mid-run failures, and potential concurrent executions.
- Record drift and change sources to decide on the appropriate convergence action.

Idempotence allows infrastructure operations to be re-run without accumulating unintended changes. Combined with a desired-state model, observability, and a convergence loop, IaC can handle retries, recovery, and repeated deployments far more consistently.

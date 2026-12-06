# Preventing Secret Leakage via Debug, Register, Callbacks, or Logs

> **Chapter:** Security  
> **Learning Scope:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — master infrastructure configuration automation with Ansible through inventory, connections, playbooks, modules, Jinja2 variables, roles, and collections; protect secrets with Vault, validate changes before running, and operate consistently across multiple machines.

## 1. Problem: Secrets Are Encrypted Yet Still Appear in Logs

Suppose a DevOps team uses Ansible Vault to store `database_password` and a deployment API token. Files in Git are encrypted, and repository permissions are tightly controlled. However, after running a Job Template on AWX, someone opens Job Events and sees the token in the output of a `debug` task. Someone else downloads CI logs to their laptop to investigate a failure; a callback sending results to a monitoring system logs HTTP headers containing the token.

This is a **runtime** security failure: Vault protects data *at rest*, but Ansible must decrypt it for use. From that moment onward, the secret can pass through variables, module arguments, `register` results, stdout/stderr, callbacks, diffs, caches, temporary files, and log storage systems.

This lesson focuses on **preventing secret leakage via `debug`, `register`, callbacks, or logs**—not only with a standalone `no_log` attribute, but through data flow design and output verification.

### Learning objectives

Learners will be able to:

1. Identify entry and exit points where secrets flow into and out of Ansible during a run.
2. Distinguish **task-level** `no_log` from `no_log` declared by a **module** author.
3. Understand why `register` and `set_fact` can continue holding sensitive values after a task whose output was hidden.
4. Write playbooks that handle tokens without using `debug` to print values and without exposing request headers, response bodies, or exceptions.
5. Audit `stdout_callback`, additional callbacks, `log_path`, AWX Job Events, and CI pipelines.
6. Distinguish the new masking capabilities introduced in `ansible-core 2.22` from the limitations of earlier versions.
7. Design tests using **synthetic secrets**, post-run log scanning, and response procedures if a leak is detected.
8. Combine Vault, least privilege, inventory scoping, roles/collections, and `--check --diff` properly to protect multi-host automation.

## 2. Threat Model: Where Can Sensitive Data Escape?

An Ansible run typically involves these components:

~~~mermaid
flowchart TD
    A["Vault / Secret Manager / Credential Store"] -->|"Decrypted data at runtime"| B["Variables and task arguments"]
    B --> C["Module / action / lookup"]
    C --> D["Task result: stdout, stderr, json, invocation"]
    D --> E["register / set_fact / variables"]
    D --> F["stdout callback + additional callbacks"]
    E --> G["debug / assert / template / subsequent tasks"]
    F --> H["Terminal / CI logs / AWX Job Events"]
    G --> H
    E --> I["Fact cache / files / external services"]
    C --> J["Remote syslog / app logs / temp files"]
~~~

| Leak Path | Common Mistake | Who Can See It? |
|---|---|---|
| **Task banner/name** | Task name contains `{{ api_token }}` | Anyone viewing output, callbacks, and Job Events |
| **`debug`** | `debug: var=login_result` | Terminal or log viewers |
| **Module arguments** | Passing tokens in URLs, argv, or headers | Callbacks/verbose output, monitoring tools, or other logs |
| **`register`** | Saving a response containing `json.access_token` | Subsequent tasks can access, print, or ship it elsewhere |
| **`set_fact` / cache** | `cacheable: true` on a secret | Anyone with read access to the fact cache |
| **Callbacks** | Callback sends full task results over HTTP | Monitoring services, callback collector hosts |
| **`log_path`, CI, AWX** | Writing stdout/stderr where broad audiences can read it | Log downloaders, admins, indexing services |
| **`--diff` and verbose/debug mode** | Printing file contents or raw data during troubleshooting | Pipeline logs, diff viewers |
| **Managed node** | Script writes token to syslog or a file | Host admins, log collection agents |
| **External artifacts** | JSON files, reports, templates, or backups containing secrets | Artifact readers, backups, object storage |

**Boundary definition:** Ansible's output protections do not guarantee that every external program, plugin, API, and operating system will automatically comply. You must control **secret generation**, **data transit**, **temporary storage**, **logging**, and **read permissions** at every hop.

### 2.1. What needs protection

In Ansible's inventory, connection, and playbook model, "secrets" can include:

- WinRM/SSH passwords, `become` passwords, private keys.
- Vault decryption passwords and application passwords inside Vault files.
- API tokens used to call clouds, registries, or secret managers.
- Database connection strings containing passwords, HTTP `Authorization` headers.
- Certificate private keys, key files, credentials embedded in URLs.
- Response values from login or bootstrap steps, even if not originally stored in Vault.

Strings named `password` are not the only sensitive items. A `stdout` field containing a JWT, `session_cookie`, or connection URL is still a secret if it can be used to access systems.

## 3. What Does `no_log: true` Protect, and What Does It Not?

This is the primary **task-level** mechanism to limit sensitive data appearing in Ansible-managed output.

### 3.1. Use properly on tasks with sensitive inputs/outputs

~~~yaml
# Example only; API endpoint and variable come from a lab/secret store.
- name: Call internal API using securely provided token
  ansible.builtin.uri:
    url: "https://api.example.invalid/v1/deployments/status"
    method: GET
    headers:
      Authorization: "Bearer {{ service_api_token }}"
    status_code: 200
    return_content: false
  delegate_to: localhost
  register: api_response
  no_log: true
~~~

`no_log: true` on a **task** tells Ansible to censor that task's result when sending it to callbacks. It prevents headers, responses, errors, invocation details, or unexpected task output from appearing in normal output. This is especially important when API calls might return error messages echoing token values or sensitive payloads.

If multiple tasks handle secrets, evaluate **each task**. You can place `no_log: true` on a block or play when appropriate, though that makes troubleshooting harder; generally it is better to scope `no_log: true` to sensitive tasks and print only safe verification info in separate tasks.

### 3.2. `no_log` does not delete variables or "taint every byte as secret"

A task whose output is hidden **can still use `register`** to store results for later tasks. Task-level `no_log` does not erase `api_response` from memory, does not stop other tasks from reading `api_response.json`, and does not protect data written directly to files or sent to external systems.

Here is a counterexample **never to use with real secrets**:

~~~yaml
# INCORRECT: the first task is hidden, yet the next task prints the registered value.
- name: Create result with token (illustrated using a fake value)
  ansible.builtin.set_fact:
    demo_token: "FAKE_ONLY_DO_NOT_USE_AS_CREDENTIAL"
  register: token_task
  no_log: true

- name: INCORRECT - debug entire register variable
  ansible.builtin.debug:
    var: token_task
~~~

`token_task` can contain extensive metadata, including data that must not be published. With real secrets, seeing the earlier task marked "censored" does not prove subsequent tasks are safe.

A clearer example commonly seen after API calls:

~~~yaml
# DO NOT DO THIS with real responses containing tokens:
- name: INCORRECT - print full response that may contain secrets
  ansible.builtin.debug:
    var: api_response

# Also avoid printing sensitive fields:
- name: INCORRECT - print token from response
  ansible.builtin.debug:
    msg: "Token={{ api_response.json.access_token }}"
~~~

**Consequence:** you must protect **the entire path of the value** after `register`, not only the task that produced it.

### 3.3. How to verify results without printing secrets

Instead of dumping the entire response, verify a simple status code:

~~~yaml
- name: Verify API request succeeded without printing response
  ansible.builtin.assert:
    that:
      - api_response.status | default(0) | int == 200
    fail_msg: "API did not return HTTP 200; inspect error code and restricted logs."
    success_msg: "API request returned HTTP 200."
~~~

This `assert` checks **only a numeric status**. When subsequent configuration needs fields from a response, extract only the exact field required rather than passing the entire response into variables printed or logged later.

If an assertion touches secret content, failure messages can include expressions or sensitive data. In that case, apply `no_log` to the assertion or evaluate a separately computed boolean without embedding actual values in `fail_msg`/`success_msg`.

### 3.4. Two different meanings of `no_log`

| Where Declared | Who Decides? | Effect |
|---|---|---|
| `no_log: true` on **task/play/block** | Playbook author | Censors **the entire task result** in standard output/callbacks |
| `no_log=True` in a **module's argument spec** | Module author | Marks **one argument** as sensitive; output handling depends on `ansible-core` version |

Do not assume that setting `no_log` on a module parameter automatically protects every field returned in an API response. Whenever a task may involve secrets not anticipated by the module, **task-level `no_log: true` is still required**.

### 3.5. Practical limitations

`no_log` **does not**:

1. Stop the module from making network calls containing the token; the module still needs the secret to authenticate.
2. Prevent a script outside Ansible from writing the secret to files, syslog, an HTTP proxy, or application logs.
3. Automatically purge registered variables, temporary files, fact caches, or artifacts containing secrets.
4. Automatically enforce view permissions on AWX Job Events, CI logs, or artifact downloads.
5. Guarantee a custom callback cannot pull data outside the task result and send it externally.
6. Replace keeping `ANSIBLE_DEBUG` and low-level connection logging disabled in production.
7. Replace Ansible Vault, secret managers, HTTPS/TLS, and least privilege.

## 4. Preventing Leaks via `debug`, Task Names, and Error Messages

### 4.1. `debug` is only for data approved for disclosure

Incorrect:

~~~yaml
- name: INCORRECT - inspect login details for troubleshooting
  ansible.builtin.debug:
    msg:
      - "DB password: {{ database_password }}"
      - "API response: {{ auth_result }}"
~~~

Better: output only **non-sensitive** information.

~~~yaml
- name: Report verification status without secrets
  ansible.builtin.debug:
    msg:
      - "Execution host: {{ inventory_hostname }}"
      - "Environment: {{ deployment_environment }}"
      - "Connectivity check completed."
~~~

Even `inventory_hostname` and `deployment_environment` are sometimes internal metadata requiring log access controls; "non-sensitive" must be defined by your team's policy.

### 4.2. Avoid interpolating secrets into task `name`

Incorrect example:

~~~yaml
# INCORRECT: callbacks and task banners may display the task name.
- name: "Establish connection with token {{ api_token }}"
  ansible.builtin.debug:
    msg: "Example only illustrating task name risk"
~~~

Use static, meaningful names:

~~~yaml
- name: Establish API connection using managed credential
  ansible.builtin.uri:
    url: "https://api.example.invalid/v1/health"
    headers:
      Authorization: "Bearer {{ api_token }}"
    status_code: 200
    return_content: false
  no_log: true
~~~

Task names, custom error messages, loop labels, report summaries, and URLs can all become **display channels**. Audit not only `debug: var=...`, but all Jinja2 interpolations appearing in logged fields.

### 4.3. Failures, retries, loops, and `assert`

A failing API call may echo request context, tokens, or diagnostic bodies. For tasks handling secrets:

- Set `no_log: true` on the API call task, even when using `register` and `until`/`retries`.
- Avoid inserting raw sensitive response content into `failed_when` or `fail_msg`.
- Never set `loop_control.label` to a secret value. Labels only customize loop display; they are **not a secret-hiding mechanism**.
- If a task loops over items containing secrets, `no_log: true` can hide the whole task output; still verify logging and callback behavior on your exact Ansible version.
- Using `ignore_errors` is purely an error-handling policy and has nothing to do with hiding secrets.

Do not blindly put `no_log: true` on every task. Hiding all output makes operational failures hard to diagnose; a better approach is to **classify data**, censor sensitive tasks, and provide independent checks that output only safe statuses.

## 5. `register`, `set_fact`, and Caches: Where Do Secrets Live After a Task?

### 5.1. `register` is not a secure secret store

`register` retains task results for later tasks, for example:

~~~yaml
- name: Call API that may return tokens or sensitive metadata
  ansible.builtin.uri:
    url: "https://auth.example.invalid/v1/session"
    method: POST
    body_format: json
    body:
      client_id: "{{ app_client_id }}"
      client_secret: "{{ app_client_secret }}"
  register: auth_result
  no_log: true
  delegate_to: localhost
~~~

Here, `auth_result` may hold the JSON response, HTTP status, headers, and metadata. Even though the task's output is censored, the real values remain in `register` for the playbook to consume. Do not do:

~~~yaml
# INCORRECT: this can send the entire response to logs.
- name: INCORRECT - print raw auth result
  ansible.builtin.debug:
    var: auth_result
~~~

You do not need to "debug everything to confirm login succeeded." Assert on safe conditions like HTTP status or a token-free boolean.

### 5.2. Retain only the minimum data needed for subsequent steps

If a token is needed across a short flow, choose a design where:

- The token comes from a secure credential manager/lookup scoped only to the job needing it.
- The task creating/fetching the token uses `no_log: true`.
- Subsequent tasks consuming the token also use `no_log: true`, especially when passed via headers, body, or argv.
- Tasks reporting progress output only status codes, counts, or categorized check results.
- Tokens are never pushed to `set_stats`, reports, HTTP callbacks, or fact caches.

Example reusing a value from `register` without printing it:

~~~yaml
- name: Call endpoint requiring newly received token
  ansible.builtin.uri:
    url: "https://api.example.invalid/v1/resources"
    method: GET
    headers:
      Authorization: "Bearer {{ auth_result.json.access_token }}"
    status_code: 200
    return_content: false
  delegate_to: localhost
  register: resources_result
  no_log: true

- name: Verify API returned expected status
  ansible.builtin.assert:
    that:
      - resources_result.status | default(0) | int == 200
    fail_msg: "Unable to verify API; inspect restricted-access logs."
~~~

This is an **illustrative flow snippet** and cannot run without a task producing `auth_result` and a corresponding endpoint. Never include real API responses in public examples.

### 5.3. `set_fact` and `cacheable`

`set_fact` creates host variables within the execution scope. When `cacheable: true` is enabled and persistent fact caching is configured, values can be written to cache on disk, Redis, or another configured backend.

~~~yaml
# INCORRECT: placing a secret in fact cache that may outlive the job.
- name: INCORRECT - cache password for later runs
  ansible.builtin.set_fact:
    database_password: "{{ vault_database_password }}"
    cacheable: true
  no_log: true
~~~

`no_log: true` hides the task output; it **does not encrypt values in the fact cache**. If the cache is shared or backed up, the secret can leave the intended control zone.

Prefer never storing secrets long-term as facts. When a job needs secure data, pull it from a managed credential source for minimal scope; when caching is needed, cache only non-sensitive items like health state, version, or approved IDs.

### 5.4. `set_stats` and aggregated variables

An AWX job or workflow can pass data via `ansible.builtin.set_stats`. Put only **approved publishable metrics** into it:

~~~yaml
- name: Export safe statistics for workflow
  ansible.builtin.set_stats:
    data:
      validation_ok: true
      environment: "{{ deployment_environment }}"
~~~

Never put tokens, passwords, secret-bearing JSON responses, or private keys into `set_stats`. Workflow artifacts and job event storage have their own permission and retention models.

## 6. Callback Plugins: Stdout, Additional Callbacks, and External Integrations

Ansible uses **callback plugins** to format results and send telemetry to external systems. They are a layer frequently overlooked in security reviews.

### 6.1. Two important categories

- **Stdout callback**: controls how `ansible-playbook` displays results on the terminal. Normally only one main stdout callback is active.
- **Additional callbacks**: can send metrics, notifications, JSON events, or result payloads to files, databases, dashboards, chat tools, or monitoring services.

The same playbook may run with the default callback on a developer laptop but with custom callbacks in CI or Controller. Therefore, terminal logs on a developer machine cannot prove production will not leak secrets.

### 6.2. Inspecting active callbacks

~~~bash
# List callback plugins discoverable by the controller
ansible-doc -t callback -l

# View effective non-default configuration settings
ansible-config dump --only-changed

# Identify Ansible version before relying on secret masking
ansible --version
~~~

Check `ansible.cfg`, environment variables, and the actual Execution Environment/runner configuration executing jobs. Output from `ansible-config dump --only-changed` may contain internal paths or private settings; do not post it indiscriminately to public channels.

A minimal, illustrative configuration:

~~~ini
# ansible.cfg (illustrated for a lab environment)
[defaults]
stdout_callback = default
display_args_to_stdout = False

# Only configure log_path if a secure destination and retention policy exist.
# log_path = /var/log/ansible/ansible.log

# Do not add unreviewed plugins to callbacks_enabled.
~~~

`display_args_to_stdout` can print variable names and values in task headers to distinguish similar tasks; while helpful operationally, **do not enable it without assessing secret exposure risks**.

### 6.3. Checklist for reviewing third-party callbacks

For every callback that ships data elsewhere, ask:

1. Which fields does the callback receive: `task name`, `result`, `invocation`, `stdout`, `stderr`, host vars, or fact cache?
2. Does the callback respect censored results produced by `no_log`?
3. Does it directly read data outside the task result and transmit it externally?
4. Does it log via Python `logging`, separate files, webhooks, HTTP headers, or message queues?
5. Does the destination enforce TLS, authentication, read access controls, retention limits, and deletion?
6. When the plugin errors, does it dump the raw payload or stack trace containing secrets?
7. Was the plugin tested against the exact `ansible-core`/EE version used in production rather than only on a laptop?

**Never write a new callback that dumps `result._result` or the entire inventory into logs.** If telemetry is needed, send only an allowlisted schema—such as status, duration, sanitized task name, and host counts—rather than shipping full results hoping to filter them after they leave the controller.

### 6.4. Example of a safe observability payload

A metrics record may need only:

~~~json
{
  "job_type": "configure_linux",
  "environment": "lab",
  "result": "success",
  "hosts_ok": 2,
  "hosts_failed": 0,
  "duration_seconds": 38
}
~~~

Even hostnames, usernames, cloud resources, and internal paths may be restricted data under organizational policy. Do not push all metadata to public monitoring systems by default.

## 7. Ansible, CI/CD, and AWX/Controller Logs

### 7.1. Where logs can appear

| Storage Location | How Created | Controls |
|---|---|---|
| **Terminal** | Stdout callback, warnings/errors | Never print secrets; limit terminal recordings |
| **Controller `log_path`** | Ansible writes output to a file | File permissions, retention, restrict untrusted plugins |
| **Syslog / Windows Event Log on managed node** | Remote modules or commands write logs | Never pass credentials in commands; audit host logs |
| **CI/CD** | Runner captures stdout/stderr, artifacts | Restrict viewers, retention, archives, and debug steps |
| **AWX/Controller Job Events** | Platform stores task results | RBAC, retention, auditing, and logging settings |
| **External callbacks/collectors** | Callback ships data to third party | Review plugins, redact, and restrict access |
| **Application/HTTP proxy logs** | Systems outside Ansible log requests/responses | Avoid tokens in URLs; configure service-side log masking |

Ansible's `no_log` attribute cannot automatically govern all of these systems.

### 7.2. `ANSIBLE_DEBUG` and high verbosity

In production, avoid enabling `ANSIBLE_DEBUG=1` or setting `debug=True` unless under a dedicated incident response procedure. Ansible documentation warns that **debug mode can expose sensitive information even when `no_log` is enabled**.

Flags like `-vvv`/`-vvvv` increase diagnostic detail; they are not a "security feature" and can surface extra technical data in output. When troubleshooting production:

- Prefer reproducing issues with synthetic data in a lab environment.
- Enable high verbosity only for authorized operators and for a limited duration.
- Store diagnostic logs in a secured location; never attach them publicly to tickets or issues.
- Purge/delete diagnostic logs per retention policy and avoid bundling them with release artifacts.

### 7.3. `persistent_log_messages` is a special case

Certain network connection plugins support `persistent_log_messages`, recording interactions over persistent connections. This can capture configurations, passwords, or sensitive strings exchanged during sessions. Even in Ansible versions with secret masking, this log channel has caveats and **is not guaranteed to be automatically redacted**.

**Do not enable `persistent_log_messages` in routine production jobs.** If needed during an approved investigation, isolate the scope, secure the log file, and purge/rotate recorded data according to team procedures.

### 7.4. Never put secrets on the command line

Example to avoid:

~~~bash
# INCORRECT: real passwords on the CLI can enter shell history, process lists, and logs.
ansible-playbook deploy.yml -e 'db_password=REAL_PASSWORD_HERE'
~~~

The string above is a counterexample, not a real password. Supply secrets via Vault, a password client, or a secret manager integrated with CI/AWX. Likewise, do not put tokens in URL query parameters when the service supports safer headers, because URLs are routinely logged by proxies and access logs.

## 8. Secret Masking Mechanism in `ansible-core 2.22` and Newer

In addition to task-level `no_log`, Ansible introduced **registered secret masking in output** starting in **`ansible-core 2.22`**. This is a **version-dependent** capability and should not be assumed across every EE or CI environment running Ansible.

### 8.1. Conceptual overview

When a value is **registered as a secret**, Ansible replaces that string with `$REDACTED$` at output points controlled by Ansible itself, such as terminal display, `log_path`, certain callback results, and module logging. **The real value still resides in the variable and is used by tasks**; this mechanism does not encrypt variables in memory.

Ansible 2.22 can automatically register certain values such as data decrypted from Vault, prompted passwords, and module/plugin options declared as secret. However, **`no_log: true` on a task does not automatically register all fields of `register` as masked secrets**. A later task can still print a registered value if that value has not been registered with the masking mechanism.

### 8.2. Explicitly registering sensitive values

For `ansible-core 2.22+`, official documentation describes the `register_secret` filter and projection-style `register` syntax. The following example **illustrates the API only**; endpoints must be replaced with an approved test system:

~~~yaml
- name: Obtain token from mock service
  ansible.builtin.uri:
    url: https://auth.example.invalid/v1/token
    method: POST
    return_content: true
  register:
    api_token: _task.result.json.access_token | register_secret
    token_response: _task.result
  no_log: true

- name: Verify token presence without printing value
  ansible.builtin.assert:
    that:
      - api_token is defined
      - api_token | length > 0
    success_msg: "Token received."
~~~

**Meaning:** `register_secret` returns the original string so later tasks can still use it, while instructing Ansible to redact that string in output channels controlled by masking. Keeping `no_log: true` on the token-fetching task remains recommended to reduce risk when responses include other sensitive fields or fail before registration occurs.

If running Ansible **older than 2.22**, do not use this projection/filter syntax without verifying support; a portable approach is standard `register` combined with **`no_log: true` on every task handling sensitive values**.

### 8.3. Masking does not cover every copy

Cases where masking is not guaranteed:

- Strings transformed via base64, URL encoding, hashing, case changes, or truncation: these typically **no longer match the exact registered secret**.
- Files written directly on managed nodes by modules, logs emitted by applications, or plugins printing outside the display subsystem.
- Python libraries logging via `logging` without passing through the display masking layer.
- `persistent_log_messages`, fact caches, and inventories.
- Third-party callbacks transmitting independently collected data to external services.
- Secrets registered too late, or generated inside a worker/module before the display layer learns the value.
- Very short secrets: masking can falsely redact common substrings and leak structural clues.

Masking is an **additional safety net**, not proof against leakage. Exact behavior and internal details can also vary between Ansible releases; always test on the exact version inside your Execution Environment.

## 9. Secure Playbook Design: Fetch Token → Use → Verify

Below is a pattern combining these safeguards. It uses `localhost` to communicate with an API from the controller/EE, retains only necessary output, and never prints secrets.

### 9.1. Project structure

~~~text
secure-automation/
├── ansible.cfg
├── inventory/
│   └── hosts.yml
├── group_vars/
│   └── all/
│       └── vault.yml          # encrypted with Ansible Vault
└── playbooks/
    └── check-api.yml
~~~

Inside encrypted `vault.yml`, once decrypted, lies a variable such as:

~~~yaml
# SYNTHETIC SAMPLE DATA ONLY, DO NOT COMMIT AS PLAINTEXT
service_api_token: "<TOKEN_FROM_APPROVED_SOURCE>"
~~~

Create the encrypted file with the proper tool:

~~~bash
# Inside a lab controller with a secure editor and temp-file handling
ansible-vault create group_vars/all/vault.yml
~~~

In production systems, tokens can be fetched from a secret manager instead of a Vault file. The **Vault decryption password** and the **API token** are two separate secrets requiring distinct access rights and rotation schedules.

### 9.2. Sample playbook

~~~yaml
# playbooks/check-api.yml
---
- name: Check API using securely supplied secret
  hosts: localhost
  connection: local
  gather_facts: false

  # Explicitly load Vault file rather than relying on group_vars discovery.
  # Path is relative to the playbook directory.
  vars_files:
    - ../group_vars/all/vault.yml

  vars:
    deployment_environment: lab

  tasks:
    - name: Call endpoint requiring token
      ansible.builtin.uri:
        url: "https://api.example.invalid/v1/health"
        method: GET
        headers:
          Authorization: "Bearer {{ service_api_token }}"
        status_code: 200
        return_content: false
      register: api_health
      no_log: true
      changed_when: false

    - name: Verify status permitted for display
      ansible.builtin.assert:
        that:
          - api_health.status | default(0) | int == 200
        fail_msg: "API check failed; review restricted logs."
        success_msg: "API returned HTTP 200."

    - name: Print summary without secrets
      ansible.builtin.debug:
        msg:
          - "Environment: {{ deployment_environment }}"
          - "Result: API check succeeded"
~~~

Design notes:

1. `api_health` may contain response metadata, yet the task fetching it is protected by `no_log`.
2. There is no `debug: var=api_health`, and the token is never placed in task names or messages.
3. The assertion checks only the integer status code.
4. `changed_when: false` reflects an intended read-only GET endpoint; if an API actually produces side effects, redesign accordingly.
5. `--diff` is not used to print secret-bearing diffs.
6. The `api.example.invalid` endpoint is intentionally non-functional. Replace it with an authorized **lab** endpoint using valid TLS and a test credential.

When calling APIs from roles or collections, keep the input contract clear: `service_api_token` is a sensitive external input, never given a real password in `defaults/main.yml` or `README`. Every module, handler, and callback touching the variable must be reviewed.

### 9.3. Using `--check` and `--diff` safely

`--check` simulates modules that support check mode, yet it **does not guarantee data will not be logged**. Whenever a task handles tokens, keep `no_log` properly applied and avoid unnecessary debug or verbose flags.

`--diff` is helpful when rendering Jinja2 configs, but it can expose passwords inside files:

~~~yaml
- name: Deploy configuration containing token
  ansible.builtin.template:
    src: app-secrets.conf.j2
    dest: /etc/myapp/app-secrets.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
~~~

Using both `no_log: true` and `diff: false` on sensitive tasks prevents accidentally printing plaintext in task results or diffs. **These two flags do not protect the file once written on the target machine**: ownership, mode, filesystem permissions, backups, and read access must still be managed.

## 10. Testing for Non-Leakage with Synthetic Data

Never test logging safety using production credentials. Create a **synthetic canary secret** with an easily searchable string, run it in an isolated environment, and scan every accessible output channel.

### 10.1. Test scenario

Create a lab playbook:

~~~yaml
# playbooks/test-output-safety.yml
---
- name: Test output suppression using synthetic token
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    fake_token: "FAKE_TOKEN_FOR_OUTPUT_TEST_7f3d2c"

  tasks:
    - name: Create a result containing the synthetic token
      ansible.builtin.set_fact:
        demo_sensitive_value: "{{ fake_token }}"
      register: demo_sensitive_result
      no_log: true

    - name: Confirm value remains usable internally
      ansible.builtin.assert:
        that:
          - demo_sensitive_value == fake_token
        success_msg: "Value remains usable."
      no_log: true

    - name: Print only safe status message
      ansible.builtin.debug:
        msg: "Check passed; synthetic token omitted."
~~~

**Note:** the marker in the example is purely a dummy string—**never use it as a password**. Never replace it with a real token. Do not add a `debug` task printing sensitive variables assuming `no_log` on an earlier task protects them.

Run with test logs saved **only in the lab**:

~~~bash
# Capture test output log; DO NOT use real credentials.
ansible-playbook -i localhost, -c local \
  playbooks/test-output-safety.yml \
  > lab-ansible-output.log 2>&1

# Search for synthetic marker in output without re-printing sensitive lines.
if grep -Fq "FAKE_TOKEN_FOR_OUTPUT_TEST_7f3d2c" lab-ansible-output.log; then
  echo "FAIL: synthetic marker found in log"
  exit 1
else
  echo "PASS: synthetic marker not found in log"
fi
~~~

**Passing applies only to the scanned output.** CI may also store AWX Job Events, callback sinks, event streams, other log files, and separate artifacts. To cover those, configure a lab environment authorized to read each source and verify every channel; scanning a single terminal log is insufficient.

While running localhost tests with synthetic secrets, avoid letting `ansible-config dump` or other outputs capture real credentials. Always govern test log retention and cleanup per policy.

### 10.2. Controlled negative testing

To demonstrate the mechanics, create **a separate test using only a fake token**, deliberately add a `debug: var=demo_sensitive_result` task, and observe the marker appearing in logs on your team's Ansible version. Afterward, remove the unsafe task and re-run the protective test.

Never put this negative test into a production pipeline or an environment holding real credentials. The goal is to verify **which exact task leaks the value**, not to generate more secret-bearing logs.

### 10.3. Channels to verify in CI and AWX

| Channel | Check Using Synthetic Marker | Caveats to Note |
|---|---|---|
| Controller terminal | Scan redirected stdout/stderr | Excludes separate log files |
| `log_path` | Scan lab log file if enabled | External libraries may write directly |
| CI job log | Inspect test job logs for marker | Additional steps or different log retention may exist |
| AWX Job Events | Search marker in test job events | RBAC and event persistence depend on platform setup |
| Custom callback endpoint | Inspect payloads received from test job | Must check every callback actually enabled |
| Fact cache | Confirm no secret is stored (if enabled) | Output masking does not encrypt caches |
| Host logs/file artifacts | Check whether scripts/modules write marker | `no_log` does not govern every file on hosts |

Beyond plaintext searches, consider **encoded variants and truncated copies** matching real data flows—such as a callback base64-encoding a token. Exact-match redaction cannot guarantee hiding transformed forms.

## 11. Incident Response Workflow When Secret Leakage Is Detected

If a real secret is discovered in logs:

1. **Restrict access immediately:** isolate the job/CI artifact, tighten view/share permissions temporarily, and stop forwarding logs to public systems. Never repost secret-bearing snippets into issues.
2. **Assess scope:** identify which secret, timestamp, display locations, receiving callbacks/collectors, and who had read/download access.
3. **Revoke or rotate the credential at the source system** according to risk severity. Never merely delete logs and assume the old credential is safe.
4. **Fix the root cause:** remove `debug`, fix task names, add `no_log`, restrict callbacks, disable debug/persistent logs, and fix caches and output files.
5. **Handle copies:** audit CI logs, AWX, SIEM, object storage, backups, artifacts, and retention/deletion policies; never destroy forensic evidence unilaterally without security coordination.
6. **Evaluate impact:** check audit logs/API access records for the exposed credential, signs of anomalous use, and affected hosts/resources.
7. **Add regression tests:** add synthetic marker tests, code review checks, and callback config checks to CI before re-enabling production jobs.
8. **Post-incident follow-up:** adjust RBAC, rotation policies, logging defaults, and sensitive-data handling guidelines.

### Why is rekeying Vault not enough?

If an **Ansible Vault** password is leaked, rekeying the Vault file rotates the key protecting future ciphertexts, yet old ciphertexts in Git history or backups can still be opened with the old password. If an **application** token or password leaked through Job Events, you must rotate that credential on the application/cloud/API side—not only change the Vault password. Those are two distinct secret lifecycles.

## 12. Pre-Deployment Output Protection Checklist

| Check Point | Mandatory Question | Acceptance Criterion |
|---|---|---|
| **Secret source** | Where do tokens come from? | Controlled Vault/secret manager/credential store |
| **Task arguments** | Which tasks pass secrets? | `no_log: true` on sensitive tasks |
| **Results/`register`** | Can later tasks reprint secrets? | No debugging raw results; extract only needed fields |
| **`set_fact`/cache** | Are secrets persisted long-term? | Never use `cacheable: true` with secrets |
| **`debug`/task names** | Does Jinja2 interpolate secrets? | Print only allowlisted non-sensitive data |
| **Callbacks** | Have external plugins been reviewed? | Never ship raw results to unauthorized services |
| **Logs** | Where do logs go and who reads them? | RBAC, retention, TLS, and secure storage |
| **Debug mode** | Are `ANSIBLE_DEBUG`/persistent logs active? | Off in production except controlled incident cases |
| **Diff/verbosity** | Could config contents leak? | Use `diff: false` and avoid high verbosity on sensitive runs |
| **Managed nodes** | Do scripts/modules log secrets? | Audit syslog, app logs, files, backups |
| **Ansible version** | Which `ansible-core` runs in EE? | Know whether 2.22+ masking is present |
| **Testing** | Tested with a fake canary token? | Marker absent from all protected channels |
| **Incident readiness** | Know how to rotate if leaked? | Documented runbook and assigned owner |

Note: "Marker not found" is a helpful condition, yet **not absolute proof**. String transformations, external plugins, and unscanned channels can produce false negatives.

## 13. Practice Exercises

**Scenario:** A Java deployment role launched from AWX calls an API to obtain a token, uses that token to verify an artifact, renders an application config, and finally checks the service. The team encrypted `service_api_token` in Vault, yet CI reports the credential appeared in a log file after testing.

### Tasks

1. Diagram the secret's path from Vault/credential manager through variables, tasks, `register`, `debug`, callbacks, `log_path`, CI, and AWX.
2. Identify **at least four leak sources** in the following patterns: a task name containing a Jinja2 token, `debug: var=auth_result`, `set_fact cacheable: true`, and a callback shipping raw results.
3. Rewrite the `ansible.builtin.uri` task using a token in the `Authorization` header with `no_log: true`, checking only HTTP status in the next step.
4. Explain why `no_log` on the token-fetching task **does not automatically hide** a later `debug` task printing the `register` variable.
5. Select information safe to log: HTTP status, environment name, hostname, successful host count—evaluating each field against team disclosure policy.
6. Audit `ansible.cfg`: locate `log_path`, `display_args_to_stdout`, `stdout_callback`, and `callbacks_enabled`. Explain the risk of each setting.
7. In an isolated lab, use the synthetic token `FAKE_TOKEN_FOR_OUTPUT_TEST_7f3d2c` to run `test-output-safety.yml`; scan terminal logs and any test callback.
8. If your environment runs `ansible-core 2.22+`, test the `register_secret` filter with synthetic data. If running an older version, describe a compatible alternative.
9. Create a `template` task writing a secret-bearing file with `mode: "0600"`, `no_log: true`, and `diff: false`. Explain why target host permissions still need management.
10. Explain why real secrets must never be passed directly via `--extra-vars` on the command line or placed in `task name`.
11. Design an access policy for viewing AWX Job Events and CI logs appropriate for an operations team.
12. Suppose a real secret leaked to a callback webhook: outline the sequence to isolate logs, rotate the credential, audit target systems, and add preventive tests.

### Self-check questions

- What is the purpose of task-level `no_log: true`? Does it remove data from `register`?
- Why must you protect both the task **generating a token** and tasks **consuming the token**?
- Through what path can a third-party callback leak a secret even when the stdout callback hides it?
- How does `ANSIBLE_DEBUG` differ from `ansible.builtin.debug`, and why must both be handled carefully?
- Is the fact cache protected by output masking?
- Is `--check --diff` automatically safe for Jinja2 templates containing passwords?
- What role does `register_secret` play in `ansible-core 2.22`, and why does it not replace `no_log`?
- Why is scanning a single output file insufficient to prove the entire CI/AWX pipeline is safe?
- If an application token leaked, does rekeying Vault alone resolve the issue?

**Pass criteria:** Learners identify and remediate leak paths through debug/register/callbacks/logs; implement API tasks with `no_log` without printing secrets in later tasks; distinguish caches from output; verify with synthetic tokens; and establish logging policies, access controls, and leak response runbooks.

## 14. Summary and References

**Protecting secrets in Ansible means protecting the entire data lifecycle, not just encrypting files.** Vault protects secrets at rest in repositories; `no_log: true` suppresses output from sensitive tasks; discipline around `register` and `debug` stops subsequent tasks from re-exposing values; and auditing callbacks and logs prevents output from reaching uncontrolled systems. In `ansible-core 2.22+`, secret masking further reduces risk, yet does not cover every transformation or leak channel.

Across roles, collections, inventories, and Execution Environments, treat **safe output** as a mandatory test criterion before broad playbook execution. Validate with synthetic data, enforce least privilege for operators and log storage, and always maintain a procedure to rotate actual credentials upon leakage.

**Official documentation to check against your running version:**

- [Ansible — Logging Ansible output](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html): `log_path`, output, and `no_log`.
- [Ansible — Masking secrets in Ansible output](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_secret_masking.html): `ansible-core 2.22` mechanism, `register_secret`, and masking limits.
- [Ansible — Callback plugins](https://docs.ansible.com/projects/ansible/latest/plugins/callback.html): callback types and configuration.
- [Ansible — Configuration Settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): `ANSIBLE_DEBUG`, `stdout_callback`, `display_args_to_stdout`, and log settings.
- [Ansible — Using encrypted variables and files](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_using_encrypted_content.html): Vault and encrypted variable sources.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html): `failed_when`, `changed_when`, and result impact.

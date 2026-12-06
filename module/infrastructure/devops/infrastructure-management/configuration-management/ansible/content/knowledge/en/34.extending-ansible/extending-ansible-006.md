# Protecting Secret Parameters and Avoiding Sensitive Data Exposure

## 1. Context and objectives

When extending Ansible via **custom modules, action plugins, lookup plugins, filter plugins, or callback plugins**, developers frequently handle passwords, API tokens, SSH private keys, session tokens, or database connection strings. The challenge is not merely where secrets live before a playbook runs. Once decrypted, a secret can pass through module arguments, controller memory, temporary files on managed nodes, exceptions, stdout/stderr, `register`ed results, callback logs, CI/CD artifacts, and AWX/Automation Controller.

For example, suppose a custom module has an `api_token` parameter. The team encrypted the token with Ansible Vault, yet when the API returns HTTP 401, the code executes:

```python
# AVOID: illustrates a leak bug; never put this in a real module
module.fail_json(msg=f"API authentication failed for token={token}")
```

This bug sends sensitive values straight into task results, logging systems, or artifacts. **Encrypting secrets at rest does not mean they are safe while in use.**

This lesson helps you:

- Mark sensitive parameters in `AnsibleModule(argument_spec=...)` with `no_log=True`.
- Understand the difference between **module-argument `no_log`** and **task-level `no_log: true`**.
- Design modules/plugins that never embed credentials in error messages, output, shell commands, or URLs.
- Use Ansible Vault/secret managers alongside proper filesystem permissions.
- Understand **secret masking in `ansible-core` 2.22+** and its limitations on older versions.
- Test for leaks using dummy canary data and establish CI/CD review rules for Ansible roles/collections.

> **Scope:** Examples use a Linux controller and custom Python Ansible modules. The HTTPS service `api.lab.example.invalid` is an **illustrative address**; no live service is provided. Never test with production credentials; file-creation steps in this lesson are **learning examples**, not files already created on your machine.

## 2. Locating every place sensitive data can escape

In Ansible, secrets traverse multiple layers:

```mermaid
flowchart TD
    A[Vault / secret manager / CI credential] --> B[Controller decrypts or fetches token]
    B --> C[Task vars / lookup / action plugin]
    C --> D[Module arguments transferred to managed node]
    D --> E[Module uses credential to call API or service]
    E --> F[exit_json / fail_json / stdout / stderr]
    F --> G[Callback / log_path / AWX job events]
    G --> H[CI artifacts / notifications / log viewers]
    C -. Risk .-> I[debug, traceback, custom logging]
    D -. Risk .-> J[Remote tmp, process argv, files, memory dumps]
    E -. Risk .-> K[HTTP redirects, request tracing, response bodies]
```

| Exposure surface | Common cause | Primary defense |
|---|---|---|
| Inventory/role defaults | Plaintext passwords written in YAML | Vault or secret manager; never commit plaintext |
| `invocation.module_args` | Module accepts token without marking it sensitive | `no_log=True` in **argument spec** |
| Task result / `register` | Module returns token, HTTP body, or full exception | Return **only necessary data**; set `no_log: true` on sensitive tasks |
| `debug` / `assert` | Printing `hostvars`, variables, or full results directly | Never debug secrets; write assertion messages without values |
| Module logging | `module.log`, `print`, Python `logging`, tracebacks | Never log secrets; use controlled error messages |
| CLI / process list | Token placed in `argv`, URLs, `shell`, `curl -H ...` | Use API/SDK header mechanisms; avoid passing secrets via CLI args |
| Temp / rendered files | Module staging, templates with passwords, caches | Least-privilege user/ACL, strict `mode`, cleanup, no world-readable files |
| Callback / AWX / CI | Custom callbacks exporting raw JSON, unrestricted artifacts | Respect redaction, restrict output, control viewer access and retention |
| Transformed secrets | Base64, hashes, URL encoding no longer match raw string | Never print derived data; raw string masking **is not guaranteed** to catch variants |

Even a small leak undermines the entire value of Vault. Design the **secret flow** while writing modules/plugins rather than hoping playbook authors remember to add `no_log` everywhere.

## 3. Two levels of `no_log` not to confuse

### 3.1. `no_log=True` inside a custom module's `argument_spec`

Module authors declare sensitive fields like this:

```python
from ansible.module_utils.basic import AnsibleModule

module = AnsibleModule(
    argument_spec={
        "api_token": {"type": "str", "required": True, "no_log": True},
        "api_url": {"type": "str", "required": True},
        "timeout": {"type": "int", "default": 10},
    },
    supports_check_mode=True,
)
```

`no_log=True` attaches to **the value of the `api_token` parameter itself**. Ansible recognizes it as sensitive during argument parsing and protects that value in Ansible-controlled logging mechanisms. It **does not** protect arbitrary new strings generated by the module. If your module prints the token to `stdout`, writes it to a custom log file, or embeds it in an unprotected return field, data still leaks.

For nested parameters, mark **sub-options** explicitly as well:

```python
argument_spec = {
    "auth": {
        "type": "dict",
        "required": True,
        "options": {
            "username": {"type": "str", "required": True},
            "password": {"type": "str", "required": True, "no_log": True},
            "otp": {"type": "str", "no_log": True},
        },
    },
}
```

Even `username` may be sensitive in some environments; your team must define the scope of sensitive fields per policy. Never expect Ansible to guess that fields named `token`, `secret`, or `key` should automatically be masked.

### 3.2. `no_log: true` in a playbook

Playbook authors can suppress **the entire result of a task**:

```yaml
- name: Perform authenticated API request
  private_api_probe:
    api_url: https://api.lab.example.invalid/health
    api_token: '{{ vault_lab_api_token }}'
  no_log: true
  register: private_probe_result
```

Here, `no_log: true` is a task keyword. It instructs Ansible's callbacks/outputs **not to display detailed task results**. This is the right safeguard when responses or failures may contain unrecognized secrets or when underlying libraries aren't guaranteed to sanitize outputs.

**Crucial detail:** `no_log: true` on one task **does not protect** a subsequent `debug` task. Avoid doing this:

```yaml
# AVOID: subsequent debug task may print registered sensitive data
- name: Print entire received result
  ansible.builtin.debug:
    var: private_probe_result
```

Use conditional checks with static messages containing no tokens, or enable `no_log` on the verification task itself if it touches sensitive data.

### 3.3. Decision table

| Situation | Recommended protection |
|---|---|
| Custom module accepts password/token | Set `no_log=True` on the module parameter |
| Task calls API that may return sensitive payload | `no_log: true` on the task; minimize `exit_json` fields |
| Template renders file containing secrets | `no_log: true`, `diff: false`, strict `mode`, proper owner/group |
| Lookup plugin retrieves secret | Mark option `secret: true` on supported `ansible-core`, or register secret explicitly |
| Custom callback exports logs externally | Never emit raw payloads; honor masking rules, access controls, and output restrictions |
| Secret is only encrypted in Vault | **Insufficient**; must also be protected once decrypted and used |
| Token already leaked into logs | Revoke/rotate token, clean up logs/artifacts, identify root cause |

`no_log` does not encrypt memory, stop root processes from inspecting data, hide `argv` of external subprocesses, or scrub plaintext copies on managed nodes. Layered controls are required.

## 4. Vault protects data at rest; modules protect data in use

To keep tokens out of source code, structure a lab project like this:

```text
safe-extension-lab/
├── ansible.cfg
├── library/
│   └── private_api_probe.py          # custom Python module
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       └── group_vars/
│           └── all/
│               ├── main.yml         # non-secret data
│               └── vault.yml        # encrypted with Ansible Vault
└── playbooks/
    └── probe.yml
```

Local-only lab controller inventory:

```yaml
# inventories/lab/hosts.yml
---
all:
  children:
    lab:
      hosts:
        api-probe-local:
          ansible_connection: local
```

```yaml
# inventories/lab/group_vars/all/main.yml
---
lab_api_url: https://api.lab.example.invalid/health
```

Create the secret variable using Vault from the project root:

```bash
ansible-vault create --vault-id lab@prompt \
  inventories/lab/group_vars/all/vault.yml
```

Inside **the editor opened by Vault**, define `vault_lab_api_token` with a **lab-issued** value. The file committed to Git must remain encrypted (`$ANSIBLE_VAULT;...`), never plaintext YAML. In CI/CD, supply Vault keys or tokens through secret management systems—never via `-e vault_lab_api_token=...`, shell history, or logs.

```ini
# ansible.cfg
[defaults]
inventory = inventories/lab/hosts.yml
library = ./library
```

`Ansible Vault` primarily protects data **at rest**. At runtime, the controller decrypts values and passes them to managed nodes or plugins. With `ansible_connection: local`, the custom module executes **on the controller**; over SSH to remote Linux hosts, it usually runs on the **target host**. Where a plugin or module runs determines **who can observe the secret**.

## 5. Custom module example: calling HTTPS without leaking the token

A real module may need a token to probe an endpoint. Below is a **lab sample** for `library/private_api_probe.py`, intentionally restricting targets to the illustrative host `api.lab.example.invalid`. It performs only an HTTP `GET`—changing no configuration, avoiding reading/writing sensitive response bodies, and never passing tokens through a shell.

```python
#!/usr/bin/python
"""Probe a single approved HTTPS endpoint without logging credentials."""

from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

from ansible.module_utils.basic import AnsibleModule
from ansible.module_utils.urls import open_url


def main():
    module = AnsibleModule(
        argument_spec={
            "api_url": {"type": "str", "required": True},
            "api_token": {"type": "str", "required": True, "no_log": True},
            "timeout": {"type": "int", "default": 10},
        },
        supports_check_mode=True,
    )

    url = module.params["api_url"]
    token = module.params["api_token"]
    timeout = module.params["timeout"]

    # Lab-only allowlist: forbid userinfo, query, fragment, redirects.
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or parts.hostname != "api.lab.example.invalid"
        or parts.path != "/health"
        or parts.username is not None
        or parts.password is not None
        or parts.query
        or parts.fragment
        or timeout < 1
    ):
        module.fail_json(msg="Endpoint or timeout violates lab policy")

    try:
        response = open_url(
            url,
            method="GET",
            headers={
                "Authorization": "Bearer " + token,
                "Accept": "application/json",
            },
            timeout=timeout,
            validate_certs=True,
            follow_redirects="none",
        )
        status = response.getcode()
        response.close()
    except HTTPError as exc:
        # Return HTTP status only; never return response body, headers, or secret-bearing URLs.
        module.fail_json(msg="HTTPS endpoint rejected the request", http_status=exc.code)
    except (URLError, OSError):
        module.fail_json(msg="Could not connect to approved HTTPS endpoint")
    except Exception:
        module.fail_json(msg="Endpoint probe failed; sensitive details hidden")

    module.exit_json(changed=False, reachable=(status == 200), http_status=status)


if __name__ == "__main__":
    main()
```

**What this sample does well:**

1. `api_token` is marked `no_log=True` **directly in the module's API**, not left to callers.
2. The API URL is locked to HTTPS, a specific hostname, and path for a lab endpoint; userinfo/query parameters cannot smuggle tokens into URLs.
3. Sends the token inside the library's HTTP `Authorization` header rather than placing it in a shell command string.
4. Disables automatic redirects, preventing auth headers from accidentally leaking to out-of-scope destinations.
5. Enforces TLS validation; never uses `validate_certs=False` to bypass certificate errors.
6. Never reads or returns HTTP response bodies, and omits raw network `str(exc)` details from results.
7. `exit_json` returns strictly **non-secret** fields: `changed`, `reachable`, and `http_status`.

**Limitations:** `api.lab.example.invalid` does not exist in real environments; replace it with an organization-approved internal endpoint allowlist if deploying. This sample lacks retry/backoff, overall deadlines, structured telemetry, or unit/integration tests—do not treat it as a complete production module. For simple REST calls, **evaluate `ansible.builtin.uri` before writing a custom module**, as the built-in module is maintained and handles many HTTP features. Extend Ansible only when there is a clearly justified need.

### 5.1. Invoking the custom module from a playbook without leaking the token

```yaml
# playbooks/probe.yml
---
- name: Probe HTTPS API in lab using custom module
  hosts: lab
  gather_facts: false
  become: false

  tasks:
    - name: Call API with Vault-stored token
      private_api_probe:
        api_url: '{{ lab_api_url }}'
        api_token: '{{ vault_lab_api_token }}'
        timeout: 10
      register: probe_result
      no_log: true

    - name: Verify endpoint is healthy without printing full result
      ansible.builtin.assert:
        that:
          - probe_result.reachable | bool
          - probe_result.http_status | int == 200
        success_msg: 'Lab API returned expected status'
        fail_msg: 'Lab API did not meet expected status'
      no_log: true
```

```bash
# Run in the lab project once a real lab endpoint and token are configured
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/probe.yml --syntax-check

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/probe.yml --vault-id lab@prompt
```

Running against the `.invalid` hostname from documentation **will fail**; run only in a lab with an approved API and updated module allowlist. Both tasks specify `no_log: true` in case future module results or conditional expressions change. Never add a `debug: var=probe_result` task just to inspect why a task failed.

### 5.2. Using `ansible.builtin.uri` instead of a custom module

For a simple REST API, no new module is needed:

```yaml
- name: Call endpoint via built-in HTTP module
  ansible.builtin.uri:
    url: '{{ lab_api_url }}'
    method: GET
    headers:
      Authorization: 'Bearer {{ vault_lab_api_token }}'
    validate_certs: true
    follow_redirects: none
    status_code: 200
    return_content: false
  register: api_response
  no_log: true
```

This task illustrates logic running **on the task's execution host**. When an API must be called from the controller during a play targeting remote hosts, decide explicitly between `delegate_to: localhost` and a controller-side action/lookup plugin, managing secrets accordingly. `return_content: false` reduces captured data, yet **does not guarantee all error responses and headers are harmless**, so keep `no_log: true`.

## 6. Version differences: before and from `ansible-core` 2.22

Starting in **`ansible-core` 2.22**, Ansible introduced a **secret masking registry**. This is an important enhancement for module/plugin authors, though it does not replace data minimization principles.

| Behavior | Before `ansible-core` 2.22 | From `ansible-core` 2.22 |
|---|---|---|
| Parameter in `argument_spec` with `no_log=True` | Value may be replaced by `VALUE_SPECIFIED_IN_NO_LOG_PARAMETER` placeholder in module results | Actual value is preserved internally in results, while **registered as a secret** to be masked when Ansible outputs it |
| `no_log: true` on task | Suppresses entire task result | **Still suppresses entire task result**; unchanged |
| `register_secret`, `mask_secrets` APIs | Not officially available | Official APIs to register and mask secrets generated inside plugins/modules |
| Plugin option `secret: true` | Cannot be assumed supported | Marks secrets inside compatible plugin configurations |
| Callback receiving results | Requires special care and honoring `no_log` | Task results crossing the callback boundary are masked by Ansible for registered secrets, though limits remain |

For code shared across multiple controllers/Execution Environments, **check `ansible --version` on the actual execution runtime**. Never import `ansible.module_utils.secrets` in a module that must run on `ansible-core` 2.21 or earlier; that import will fail. Adopt new APIs only after project versions and collections are pinned and tested.

### 6.1. Registering secrets generated during execution

If a module **receives token A** (marked `no_log`), authenticates, and **obtains a new session token B** from the API, B is not in `argument_spec`. On `ansible-core` 2.22+, the module can register B explicitly:

```python
# Illustrates new API; use only when runtime supports ansible-core >= 2.22
from ansible.module_utils.secrets import register_secret, mask_secrets

# response_json comes from an authenticated, schema-validated API call.
session_token = register_secret(response_json["session_token"])

# Ansible masks registered secrets in its output boundary.
# If writing to an external logging system outside Ansible, sanitize explicitly:
safe_line = mask_secrets(f"authentication completed: {session_token}")
```

**This snippet belongs inside a module function**, not a standalone script: `response_json` must come from a safely invoked API. In most cases, **the best practice is never logging or returning session tokens at all**. `register_secret()` returns **the original value unchanged**—it does not encrypt or scrub the secret from memory. Masking happens at **Ansible-controlled output boundaries**.

The API also provides `register_secrets()` for lists of values and `mask_secrets()` before writing outside Ansible. However, **you must register before writing**; already-written logs cannot be retroactively scrubbed.

### 6.2. Transformed forms are not guaranteed to be masked

Registry-based masking primarily searches output for the **exact registered secret string**. If you Base64-encode, URL-encode, hash, truncate, split, or serialize a token specially, the result may **no longer match** the registered string.

```text
Original secret:     [sensitive-string]
Base64/URL encoded:  [different-string]
SHA-256 digest:      [different-string]
Masked output:       only covers forms recognized by the mechanism
```

Ansible 2.22 adds support for recognizing JSON-escaped forms of a secret, but never assume other transformations are masked automatically. **Never print hashed or encoded secrets** merely because they aren't plaintext; digests, hints, or token fragments can enable correlation or unintended attacks depending on context.

### 6.3. No absolute guarantees across multiple workers

A secret discovered by a module on a managed node is only sent to and registered on the controller when that module returns its result. Concurrent workers executing on other hosts will not yet know that value. Thus, never rely on a module on host A calling `register_secret` to immediately mask logs of tasks concurrently running on host B. When needed, register secrets on the controller **before launching related tasks**, or avoid emitting sensitive outputs altogether.

## 7. What lookup, filter, action, and callback plugins must protect

Modules are not the only extension type handling secrets:

| Extension type | Typical execution location | Typical risk |
|---|---|---|
| `lookup` | Controller | Queries secret manager and returns token that gets printed by `debug`, logs, or caches |
| `filter` | Controller / Jinja2 evaluation | Inputs/outputs contain secrets; exceptions include `repr()` of sensitive data |
| `action` | Controller | Coordinates modules; may log raw requests/responses or temp filenames |
| `callback` | Controller | Serializes full task results to logs, Slack, webhooks, or monitoring tools |
| `connection` | Controller | Handles passwords, SSH keys, raw transport output |
| `vars` / inventory plugin | Controller | Loads variables from external sources; may expose hostvars in logs |

**For controller-side plugins**, secrets might never leave for remote hosts if used locally on the controller. Conversely, if a plugin passes secrets to modules or renders templates onto hosts, protect both transit and the target filesystem.

### 7.1. Secret plugin options on `ansible-core` 2.22+

In a plugin's `DOCUMENTATION` block, configuration looks like this (sample only, not a complete plugin file):

```yaml
options:
  api_token:
    description: Organization-issued API access token
    type: str
    secret: true
    env:
      - name: MYCOLLECTION_API_TOKEN
    vars:
      - name: mycollection_api_token
```

When `api_token` is resolved through plugin configuration mechanisms, Ansible can automatically register its value for masking. **`secret: true` currently supports only `str`/`string` and `list`**; for lists, each string element is registered. `secret` **does not work on `suboptions`**, which serve only as documentation metadata; for nested sensitive data, register values manually after reading them on supported versions.

For custom modules, the proper setting is **`no_log=True` in `argument_spec`**—do not copy plugin documentation's `secret: true` into a module's argument spec.

### 7.2. Lookup plugin fetching tokens from a secret manager

The design should be: use controller credentials to query the secret manager; return only the required value; pass the variable to tasks with `no_log`; never forward the token to callbacks or `Display`. If a secret is fetched/created inside the lookup on a supported runtime, register it immediately:

```python
# Snippet inside LookupModule.run on ansible-core >= 2.22
from ansible.module_utils.secrets import register_secret

value = fetch_token_from_authorized_secret_store(reference)
return [register_secret(value)]
```

`fetch_token_from_authorized_secret_store()` is **pseudocode**, not a built-in API. If callbacks, logging libraries, or test harnesses write values directly outside Ansible's masking boundary, they can still leak. Avoid caching tokens past their TTL and never embed tokens in exceptions if the secret manager fails.

### 7.3. Callback and plugin logging are high-risk points

A custom callback plugin pushing task results to an HTTP log collector must:

1. Honor task `no_log`, skipping or redacting sensitive results.
2. On `ansible-core` 2.22+, understand that **task results passed to callbacks are masked** where Ansible manages them, but **do not assume arbitrary callback-generated strings** are automatically scrubbed.
3. Never use Python `logging` to write raw secrets to `log_path`: documentation notes that records emitted directly by Python's logging module may **bypass `Display` masking**.
4. If sending strings containing sensitive data outside Ansible is unavoidable, run `mask_secrets()` before writing **on supported versions**, while minimizing the output schema by design.
5. Never print or forward raw `stdout`, `stderr`, `invocation`, `hostvars`, HTTP headers, or secret manager responses.

**Prefer logging known-safe metadata** (`task name`, status codes, normalized environment names, non-secret request IDs) instead of dumping full objects and trying to redact afterward.

## 8. Coding bugs that commonly leak data

### 8.1. Putting parameters into exception messages

```python
# WRONG: error message contains token, headers, or full response
module.fail_json(msg=f"Request failed with Authorization={token}: {exc}")

# BETTER: return only error codes and non-sensitive messages
module.fail_json(msg="API rejected request", http_status=401)
```

`str(exc)` from SDKs/HTTP clients sometimes embeds URLs, headers, or response bodies. Never pass raw `exception`, `request`, `response`, stack traces, or debug dumps into `fail_json`. Build an **error mapping** with safe codes, categories, and non-secret messages; store detailed diagnostics only through authorized, sanitized channels.

### 8.2. Putting credentials into shell commands or CLI arguments

```python
# WRONG: token appears in command string and potentially process argv/logs
module.run_command(["curl", "-H", f"Authorization: Bearer {token}", url])
```

`module.run_command` protects better against command injection than raw shells, yet **does not make secret CLI arguments safe**: other processes or audit loggers can observe argv. For HTTPS calls, prefer `open_url` or `fetch_url` from `ansible.module_utils.urls` or an appropriate SDK, passing tokens via managed headers. Still inspect proxy, TLS, redirect, and SDK logging policies.

If running an external binary is unavoidable because no API exists, evaluate passing secrets via file descriptors, stdin, or private-permission files supported by the tool; never assume environment variables are universally safe, as they can appear in logs, crash reports, or be read by same-privilege processes.

### 8.3. Printing values while debugging

```python
# WRONG: print/repr of token may escape to stdout or stderr
print("api_token:", token)
raise RuntimeError(f"authentication failed: {token!r}")
```

Ansible modules must speak valid JSON over stdout; unexpected `print` calls **break JSON module result parsing**. During testing, use only fake secrets and sanitized logging. Never assume `-v`/`-vvv` only adds harmless verbosity; plugin/SDK tracebacks and debug logs can be highly detailed.

### 8.4. Rendering secret-bearing files with overly broad permissions

```yaml
- name: Render application configuration with authorized credential
  ansible.builtin.template:
    src: app-secrets.conf.j2
    dest: /etc/example-app/private.conf
    owner: root
    group: appsvc
    mode: '0640'
  become: true
  no_log: true
  diff: false
```

This assumes a lab repo template and a valid `appsvc` group. `0640` fits only when the service account reads via that group under policy. Some environments require `0600` or runtime secret mounts instead. **Do not write secrets to disk just because the task has `no_log`** if the app can fetch them from a secret manager or memory-backed mount.

`diff: false` suppresses file content diffs; `no_log: true` hides task results. Neither stops the app, OS, or users with file read access from viewing plaintext. Also evaluate `template` backups, temp copies, fact caches, filesystem snapshots, and retention.

## 9. Protecting temporary files, connections, and Execution Environments

When running a custom module on Linux over SSH, Ansible stages module code into `remote_tmp` before executing. If `remote_user` and `become_user` are both unprivileged users, sharing temp module files requires proper ACLs or POSIX groups; **never enable world-readable temp files** as a quick fix, because module arguments may contain tokens.

| Component | Controls to evaluate |
|---|---|
| `remote_tmp` on managed node | User-owned directory, private permissions, proper filesystem/ACL settings |
| `ansible_common_remote_group` | Use only when both connection user and target user belong to a verified shared group |
| `allow_world_readable_tmpfiles` / `world_readable_temp` | Keep disabled per security policy; risks leaking token-bearing module files to all local users |
| SSH / WinRM | Protect host-keys/TLS, connection credentials, and logs; never disable checks just to connect |
| Controller / CI runner | Isolate jobs; never share secret directories or authenticated sockets with untrusted actors |
| Execution Environment | Trusted images, pinned digests, minimal credential mounts, reduced container write privileges |
| Logs and artifacts | RBAC, encryption at rest, short retention, zero plaintext tokens |

Pipelining reduces module temp-file staging for certain Python modules, but **does not apply to all task types** and may conflict with sudo `requiretty`. Nor does it purge secrets from memory. Disable `keep_remote_files` after debugging and avoid deleting active temp directories used by concurrent jobs.

### 9.1. Are secrets in environment variables completely safe?

No. Passing CI tokens via environment variables is sometimes pragmatic, yet variables remain visible in process environments, crash dumps, or debug logs. Never print `env`, `hostvars`, or `ansible-config dump` containing sensitive values to public logs. Scope variables strictly to jobs needing them, revoke after runs, and prefer platform credential stores whenever available.

### 9.2. Avoiding self-inflicted diagnostic leaks

Especially in AWX/Automation Controller, users permitted to view **Job Output/Events**, callbacks, or APIs can read task outputs. "Debug-only" logging in custom plugins still persists into artifacts long after secrets rotate. Design logs **using field allowlists** and test with fake canaries prior to production rollout.

## 10. Testing secret masking with dummy canary data

You do not need a production token to test whether code leaks tokens. Generate a **unique dummy secret canary for testing**, such as a long random string prefixed with `TEST_ONLY_` that grants zero real access.

Safe lab/CI testing workflow:

1. Store dummy input in a test Vault/credential or isolated test runtime; never commit real secrets.
2. Run the custom module across three paths: success, HTTP 401, and connection/timeout failure.
3. Capture Ansible/callback outputs to a lab-restricted artifact file (if needed by the test).
4. Assert **the raw canary string never appears** in stdout, stderr, callbacks, `log_path`, or artifacts; also check relevant transformed variants handled by the module.
5. Verify task `no_log: true` hides results, and in a **fake-only test** without it, verify `no_log=True` in `argument_spec` still masks the parameter.
6. Confirm temp/target files lack broad permissions and test data is cleaned up.

Example canary check **against a dummy lab log file**—never run with real secrets:

```bash
# TEST_CANARY is a dummy secret in a test environment; do not enable shell tracing.
# ci-run.log holds only lab test output inside a private directory.
if grep -Fq -- "$TEST_CANARY" ci-run.log; then
  echo 'FAIL: Dummy canary detected in captured output'
  exit 1
fi
echo 'PASS: Raw canary absent from test output'
```

This is an **additional safeguard**, not absolute proof of zero leaks: tokens could be transformed or written to stderr, syslog, or other artifacts. CI policies must combine failure-path testing, code review, and log access controls. Never accidentally echo `$TEST_CANARY` on test failure.

### 10.1. Unit and integration testing for custom modules

| Test type | What to prove | Tooling / strategy |
|---|---|---|
| Static review | `no_log=True` on all sensitive args; no `print` of raw tokens | Code reviews, linters, targeted grep |
| Unit test | HTTP errors, timeouts, redirects omit tokens from `fail_json` | Stub HTTP client and inspect mock payloads |
| Integration test | Dummy credentials work properly and never appear in EE logs | Mock TLS API lab, test Vault, callback recorder |
| Negative test | Bad credentials, invalid endpoints, parser errors omit exception bodies | Canary checks across every failure path |
| File permission test | Secret files readable only by allowed identities; backups stay private | Inspect owner/group/mode/ACL in lab |
| Cross-version | Runtimes with/without 2.22 APIs behave properly | Supported `ansible-core`/collection matrix |

When distributing custom modules in collections, include `DOCUMENTATION`, `EXAMPLES`, `RETURN`, and `ansible-test` suites per Ansible conventions. Document which parameters are sensitive, what fields return, and which exceptions are sanitized. **Never embed real secrets inside fixtures or output snapshots.**

## 11. Common failure matrix and remediation

| Symptom | Cause | Safe resolution |
|---|---|---|
| Encrypted in Vault, yet token shows in logs | Task/module prints secret post-decryption | Audit task `no_log`, `argument_spec`, debugs, callbacks, and SDK output |
| `invocation.module_args` exposes secret | Module omitted `no_log=True` on parameter | Fix argument spec immediately and audit historical logs |
| `no_log: true` set, yet later task leaks result | `debug`, callback, or downstream task reads `register` | Stop debugging whole objects; restrict outputs and protect follow-up tasks |
| API error exposes URL/headers/response | Code logs `str(exc)`, bodies, or request objects | Return safe status codes; never print raw exceptions or responses |
| Token missing from module result on older hosts | Pre-2.22 replaces `no_log` options with placeholders | Never depend on reading secrets back from module results; design version-safe flows |
| `ansible.module_utils.secrets` import fails | `ansible-core` older than 2.22 | Pin supported runtimes or write compatible code avoiding new APIs |
| Token appears in Python SDK logs | SDK uses its own `logging` outside `Display` | Disable raw debug/tracing, restrict handlers, use `mask_secrets` where supported |
| `template` task leaks secret during `--diff` | Diff prints file contents | Set `diff: false`, `no_log: true`, control callbacks/artifacts |
| `shell`/`command` exposes token in argv | Secret interpolated into command line | Use API modules/SDKs and supported secret channels; avoid argv |
| Leak via transformed token | Base64/hash/URL encoding differs from raw secret | Never output derived data; do not rely solely on string masking |
| Module temp file overly permissive | World-readable temp fallback or bad directory perms | Fix ACLs/groups, use private temp dirs, never `chmod 777` |
| AWX/CI artifacts hold plaintext | Job events, stdout callbacks, or debug wrote output | Revoke token, tighten access/retention, audit and fix source |
| Tests pass but production leaks | Tested happy path only; different collection/EE; debug plugin active | Add failure-path/callback/EE tests; align versions and real environment |

## 12. Incident response runbook when a secret leaks

Never simply add `no_log: true` and declare the bug fixed if a token **was already written** somewhere. Recommended workflow:

```mermaid
flowchart TD
    A[Detect secret or canary in logs] --> B[Stop emitting/logging more sensitive data]
    B --> C[Assess secret type and access scope]
    C --> D[Revoke/rotate exposed token per authority]
    D --> E[Restrict access and handle log/artifact copies]
    E --> F[Trace leak source in module, plugin, task, CI]
    F --> G[Fix argument spec/no_log/logging and run canary test]
    G --> H[Review, release fix, and monitor]
```

1. **Contain new emissions:** turn off offending debug/tracing modes and pause leaking jobs, preserving forensic evidence if required by policy.
2. **Revoke or rotate the secret:** for usable tokens, assume anyone with log access could read it; follow the issuing system's rotation workflow.
3. **Locate all copies:** CI logs, callback exporters, AWX events, temp files, backups, email/chat notifications, crash dumps, and downloaded artifacts.
4. **Fix at the source:** update the custom module/plugin, minimize output schemas, add `no_log`/masking, tighten permissions, and review retry paths.
5. **Post-check:** run canary tests across success/failure paths, verify impact across active controller/EE versions, and confirm token rotation completed.

Never paste real tokens into issues, pull requests, tickets, dashboards, or chats to demonstrate a bug. Provide **redacted evidence** and non-secret event IDs alongside appropriate access controls for responders.

## 13. Secure extension development workflow

Before adding a new module/lookup to a collection, follow these steps:

1. **Determine execution location:** controller, managed node, or both; map out the secret's path.
2. **Define secret sources:** Vault, credential store, runtime injection; never hardcode in source or defaults.
3. **Design the interface:** `no_log=True` in module argument specs, `secret: true` on supported plugin options, constrain arbitrary inputs.
4. **Minimize data:** send tokens only where required, return only non-secret status, never print HTTP response bodies/headers unless proven safe.
5. **Harden error paths:** all `fail_json`, exceptions, tracebacks, callbacks, and logs must emit controlled messages.
6. **Verify runtime:** enable Vault/`no_log`, avoid stray stdout, lock down temp/target files, enforce TLS and controller/EE permissions.
7. **Test with canaries:** cover success, failure, timeouts, bad credentials, redirects, verbose flags, check/diff modes, and callback exporters if used.
8. **Manage lifecycle:** pin `ansible-core`/collection/EE images, review PRs, restrict CI artifact viewers, and rotate credentials as needed.

### 13.1. Mandatory code review questions

- Which inputs are secrets, and are they **marked right at the interface**?
- Do any `debug`, `print`, `logger`, `fail_json`, `stdout`, or `stderr` paths print requests/responses/tokens?
- On API errors or timeouts, could exceptions carry headers, URLs, or credentials?
- Are subprocesses called with secrets in argv, or shells fed untrusted input?
- Does the plugin write cache/temp files or retain payloads longer than needed?
- Does switching between pre- and post-2.22 `ansible-core` alter masking behavior?
- Do callbacks, AWX, CI, or notifications grant broader viewer access than authorized for the secret?
- When tests fail, do outputs give enough **error codes for diagnosis** without printing sensitive payloads?

## 14. Practice exercises

### Exercise 1 — Classify protection mechanisms

A module accepts `api_token`, the user sets `no_log: true` on the task, and the token comes from Vault. Answer: which mechanism protects the secret **at rest**, which protects the **parameter value**, and which hides the **entire task result**? Why are all three needed?

**Answer guide:** Vault protects data at rest; `no_log=True` in `argument_spec` flags the parameter; `no_log: true` on the task hides task results. None of them stops shell commands or external loggers outside Ansible from printing the secret.

### Exercise 2 — Fix a leaking module

Given this buggy code:

```python
module = AnsibleModule(
    argument_spec={"password": {"type": "str", "required": True}}
)
try:
    login(module.params["password"])
except Exception as exc:
    module.fail_json(msg=f"Login with {module.params['password']} failed: {exc}")
```

Propose fixes: add `no_log=True` to `password`, return a fixed error message and safe error code, omit `str(exc)`, and never return `password` in `exit_json`. If `login` returns a new session token on a 2.22+ runtime, what must be done if the module needs to retain that token?

**Hint:** call `register_secret()` on the new token **before it can reach any output boundary**; better yet, avoid returning or logging the token when unnecessary.

### Exercise 3 — Callback plugins and transformed strings

A callback sends JSON task results over HTTP. The original token was registered as a secret, yet the callback adds a Base64-encoded field of the token for "readability." Explain why native masking cannot be trusted for the Base64 field, how to fix it, and what audit policy should apply.

**Answer:** never export tokens or derived encodings; callbacks should emit only essential metadata, honor `no_log`, restrict endpoints/logs/retention, and run canary tests through the collector.

### Exercise 4 — Write an anti-leak test plan

Design a test suite for `private_api_probe` covering 200, 401, TLS errors, timeouts, and redirects. Use only mock servers and dummy credentials; verify statuses suffice for diagnostics and no canary appears in stdout, stderr, or artifacts. Explain why `--diff` and callback exporters must also be tested if used.

### Exercise 5 — Handling a token exposed in CI

CI printed a token to `log_path` during a failed test, and job artifacts are retained for 30 days. Describe the response order: restrict access, revoke the token, trace log replication, fix code/tasks, and re-verify with a canary. Why is **merely deleting the latest log and re-running tests** insufficient for an existing leak?

## 15. Checklist for deploying extensions handling secrets

- [ ] Secrets never appear in source code, role defaults, plaintext inventories, or public CLI flags.
- [ ] All sensitive custom module parameters are marked `no_log=True` in `argument_spec`, including sub-options.
- [ ] Tasks potentially returning sensitive responses use `no_log: true`; follow-up tasks never debug entire `register`ed objects.
- [ ] Modules never print tokens via `exit_json`, `fail_json`, exceptions, `print`, stdout/stderr, or Python logging.
- [ ] Tokens are never placed in URL queries, process argv, shell commands, or overly broad file modes.
- [ ] API clients enforce HTTPS/TLS, block redirects, restrict endpoints, and avoid returning unnecessary response bodies.
- [ ] On `ansible-core` 2.22+, understand `register_secret`, `mask_secrets`, and plugin `secret: true`, along with masking limits.
- [ ] Older Ansible versions never import 2.22 APIs or assume new masking behavior.
- [ ] Temp files, rendered configs, backups, and EE mounts enforce least privilege; world-readable temp files remain disabled.
- [ ] Callbacks, `log_path`, AWX events, CI artifacts, and notifications are reviewed for output allowlists and retention.
- [ ] Tested dummy canaries across success/failure/timeout/redirect and verbose/check/diff modes where applicable.
- [ ] A documented revocation, rotation, and incident response process exists if a leak is discovered.

## Official references

- [Ansible — Module architecture and `no_log` argument option](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_program_flow_modules.html): argument spec behavior, `no_log`, and module results.
- [Ansible — Masking secrets in Ansible output](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_secret_masking.html): both `no_log` types, masking boundaries, and secret detection limits.
- [Ansible — Handling secrets in modules and plugins](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_secret_masking.html): 2.22 `register_secret`/`mask_secrets` APIs, `secret: true`, callbacks, and sensitive data.
- [Ansible — Module development conventions](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_modules_best_practices.html): safe module practices, HTTP helpers, and avoiding logging sensitive arguments.
- [Ansible — Logging Ansible output](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html): `log_path`, `no_log`, stdout, syslog, and AWX.
- [Ansible — Protecting sensitive data with Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault.html): encryption at rest and protecting secrets in use.
- [Ansible — `ansible.builtin.uri` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html): HTTPS calls, certificate validation, redirects, headers, and output limits.
- [Ansible — Privilege escalation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html): temporary module file permissions when switching between unprivileged users.

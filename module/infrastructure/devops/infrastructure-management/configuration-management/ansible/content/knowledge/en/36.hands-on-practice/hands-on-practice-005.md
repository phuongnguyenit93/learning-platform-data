# Protecting Sensitive Configuration with Vault and Checking for Log Exposure Risks

In Ansible, storing a password inside **Ansible Vault** keeps plaintext out of Git, yet **it does not guarantee the password will never appear in logs** when a playbook runs. Decrypted values can flow into Jinja2 templates, module arguments, `register` outputs, `--diff` output, AWX/Automation Controller callbacks, or external tool logs. Good security practice must inspect **data at rest**, **how Ansible handles the data**, and **every place the data might be logged**.

This lesson belongs to the **Hands-on Practice** chapter of the Ansible infrastructure configuration automation module. Learners build a small lab without production machines, targeting three verifiable goals:

1. Create a variable file holding a **synthetic token** encrypted with Vault, keeping plaintext out of the repository.
2. Use a playbook and template to render a config file with the token, enforce file mode `0600`, and apply `no_log: true` and `diff: false` in the right places.
3. Read back state **without printing the secret**, then scan logs from `--check --diff` runs for unintended appearances of the synthetic string.

The lesson also explains limitations of these controls, integration with inventory, execution environments (EE), CI/CD, and AWX/Controller, as well as how to respond if a real secret is exposed.

> **Safety scope:** Practice strictly with a **synthetic token**, inside a lab directory under your own permissions. Never intentionally try to leak production credentials, and never enable deep debug mode on live systems. All commands in the examples are **practice instructions**, not pre-executed results.

## 1. Define the Threat Model: Where Can a Secret Appear?

Suppose an application needs this configuration:

```ini
[service]
token=<secret_value>
```

The token itself can pass through several places in Ansible:

```mermaid
flowchart TD
    A["Git: encrypted vault.yml"] --> B["Ansible control node / EE<br/>loads and decrypts Vault"]
    B --> C["Template receives plaintext token"]
    C --> D["Config file where module executes"]
    C --> E["Task result / diff / stdout / stderr"]
    E --> F["Terminal / CI log / AWX job events"]
    D --> G["Application / backup / filesystem logs"]
    H["no_log: true"] -. "Reduces task output risk" .-> E
    I["diff: false"] -. "Blocks task diff" .-> E
    J["mode 0600, access permissions, IAM"] --> D
```

The exact same string can leak along completely different paths. Therefore, understand each control:

| Control | Primary Protection | What It Does **Not** Guarantee |
| --- | --- | --- |
| **Ansible Vault** | Encrypts sensitive data at rest inside Vault-managed files/variables. | Once a module needs the value, it is no longer ciphertext; Vault does not automatically mask logs or protect destination files. |
| **`no_log: true`** | Suppresses normal output of the task where the keyword is placed. | Does not wipe secrets from RAM, `register`, or destination files; subsequent tasks can still print the value. |
| **`diff: false`** | Prevents Ansible from displaying before/after diffs for the task. | Does not suppress `stdout`, `stderr`, app logs, `debug`, or data written on the target. |
| **`mode: "0600"`** | Restricts read/write access on a Unix filesystem to the file owner. | Does not block root, privileged backups, processes sharing the owner, or external APIs. |
| **`--check`** | Asks supporting modules to predict changes. | Does not prevent decrypting/reading secrets, nor prove every operation is safe. |
| **Ansible 2.22+ secret masking** | Masks registered secret values across Ansible-controlled output streams. | Does not cover transformed variants, custom plugins, external logs, or data written on target hosts. |

**Learning principle:** Never set the goal as "seeing `$REDACTED$` in the log is good enough." The goal is minimizing secret exposure in outputs, protecting every storage location, and testing the actual log channels you use.

## 2. Lab Prerequisites and Completion Criteria

### Required Environment

- Linux control node, WSL, or suitable execution environment with compatible `ansible-core` and Python installed.
- Bash or equivalent shell for inspection commands; `grep`, `umask`, and `tee` snippets use Bash/POSIX syntax.
- Write permissions under the learner's working directory.
- **No SSH, sudo, become, or production network access needed:** inventory uses `localhost` and `ansible_connection: local`.
- A password **used solely to unlock the lab Vault**, entered via prompt; use a dedicated test password, never an organization password.

Check versions:

```bash
ansible --version
ansible-vault --version
ansible-playbook --version
```

Starting in `ansible-core` 2.22, automatic secret masking is improved. On older versions, extra care is needed when viewing logs; **this lesson's `no_log`/`diff: false` pattern remains necessary across all compatible versions**.

### Acceptance Criteria

| Item | Passing Condition |
| --- | --- |
| Vault file | `vars/vault.yml` starts with `$ANSIBLE_VAULT;...` header and shows no plaintext when viewed directly. |
| Source code | Templates and playbooks do not hardcode the deployment token; Git contains no generated plaintext/secret files. |
| Target file | `.lab-output/private/credentials.ini` exists, is a regular file, and has mode `0600`. |
| Content | Target file contains the exact test token, verified via an `assert` task with `no_log`, without printing plaintext. |
| Diff | Sensitive file creation task emits no diff when run with `--check --diff`. |
| Logs | Synthetic token does not appear in any collected and scanned lab logs. |
| Idempotency | Re-running with identical inputs leaves the compliant file untouched. |
| Limits acknowledged | No claim of "absolute safety": permissions, caches, callbacks, and app logs still require control. |

## 3. Practice Project Structure

Create an isolated lab workspace, such as `ansible-vault-log-lab/`:

```text
ansible-vault-log-lab/
├── inventory.yml
├── deploy.yml
├── verify.yml
├── vars/
│   └── vault.yml                # Created via ansible-vault, always ciphertext
├── templates/
│   └── credentials.ini.j2      # Contains Jinja2 variable only
├── .gitignore
├── .lab-output/               # Created during run, never committed
│   └── private/
│       └── credentials.ini    # Plaintext file existing only in lab
└── .logs/                     # Restricted-permission lab logs, never committed
```

This structure is **created by the learner in the lab**, not an instruction to add files to the curriculum repository.

**`.gitignore`** should include:

```gitignore
.lab-output/
.logs/
*.retry
*.log
```

These rules prevent accidentally committing **rendered plaintext files** and logs. `vars/vault.yml` is ciphertext and may be version-controlled per team policy; **do not ignore it and lose track of encryption checks**. Never rely on `.gitignore` as a substitute for filesystem permissions, CI artifact controls, or code review.

Create initial directories with restrictive lab permissions:

```bash
umask 077
mkdir -p vars templates
```

`umask 077` ensures newly created files in the current shell session do not default to group/others readability. It applies to the current shell and does not retroactively fix permissions on pre-existing files.

## 4. Step 1 — Create Vault-Encrypted Variables

### 4.1. Use `ansible-vault create` with Prompt

From the lab root directory:

```bash
ansible-vault create --vault-id lab@prompt vars/vault.yml
```

Ansible prompts for the Vault password and opens your editor. **Inside the editor**, enter content containing only the test token:

```yaml
---
app_api_token: "LAB_TOKEN_ONLY_ABC_2026"
```

Save and close the editor. `LAB_TOKEN_ONLY_ABC_2026` is deliberately chosen as a **synthetic string with zero real system access** and enough length to avoid accidental collisions in normal logs. Later log-scan examples search for this exact string; if you change the synthetic token, update the search string accordingly.

**Important:**

- The password used to **unlock the Vault** differs from the `app_api_token` value encrypted inside it.
- `lab` is a **Vault ID label**, helping Ansible match the password source; it is **not an access-control boundary** and cannot stop anyone holding the right password from decrypting the file.
- Never place the Vault password in a Git-tracked `ansible.cfg`, log filenames, `-e` flags, or shell history.
- Never create a plaintext YAML file and commit it before encrypting; use `ansible-vault create` so the file written to disk is ciphertext.
- Editors can leave swap/backup/temp files; in real environments configure editors and temp directories securely. `umask` is only one layer of mitigation.

### 4.2. Confirm Encrypted Format Without Viewing Plaintext

```bash
# Print only the ciphertext header line, not actual values
head -n 1 vars/vault.yml
```

The first line resembles:

```text
$ANSIBLE_VAULT;1.2;AES256;lab
```

The format version in the header may vary depending on how it was created. What to verify is that **the file is stored in Vault format**, not plaintext `app_api_token: ...`. Never run `cat`/`ansible-vault view` to print real secrets to a terminal and take screenshots or paste logs.

### 4.3. When to Use `encrypt_string`?

Besides encrypting an entire file, Ansible lets you encrypt individual values with `ansible-vault encrypt_string`. This is useful when keeping non-sensitive keys readable in YAML while encrypting only one or a few values.

For this lab, however, use **file-level encryption** so it is straightforward to confirm no plaintext variable values sit in Git. Avoid passing secret values as shell arguments; when encrypting strings, prefer stdin/prompt per official documentation and check editor/log policies.

**Note:** Vault is decrypted when Ansible loads the variable for use. Being ciphertext on the controller disk does not mean the rendered file deployed to the target stays encrypted.

## 5. Step 2 — Localhost Inventory and Template

### 5.1. Inventory Scoped Strictly to the Lab

**`inventory.yml`**:

```yaml
---
all:
  children:
    lab:
      hosts:
        localhost:
          ansible_connection: local
          ansible_python_interpreter: "{{ ansible_playbook_python }}"
```

With this inventory, modules execute directly on the **machine/namespace running Ansible**; inside a container EE, that means the filesystem **inside the container or mounted volumes**, not necessarily the host running Docker/Podman. For this test, use a local lab directory you are authorized to write into.

### 5.2. Template Without Hardcoded Tokens

**`templates/credentials.ini.j2`**:

```ini
[service]
token={{ app_api_token }}
```

The template references only `app_api_token`. Once rendered by Ansible, the output file **contains the real token value on disk**. That is precisely why you must:

- Suppress diffs on the template task.
- Avoid writing token-bearing output to logs.
- Protect read permissions on the filesystem.
- Control backups, snapshots, and lab file cleanup.

**Never put `{{ app_api_token }}` inside task names, job names, debug messages, or URL query strings.** Metadata and non-task logs often follow different masking rules than module output.

## 6. Step 3 — Deployment Playbook with `no_log` and `diff: false`

**`deploy.yml`**:

```yaml
---
- name: Deploy sensitive configuration inside isolated lab
  hosts: lab
  gather_facts: false

  vars_files:
    - vars/vault.yml

  vars:
    private_dir: "{{ playbook_dir }}/.lab-output/private"
    private_file: "{{ private_dir }}/credentials.ini"

  pre_tasks:
    - name: Verify token exists and has valid type
      ansible.builtin.assert:
        that:
          - app_api_token is defined
          - app_api_token is string
          - (app_api_token | length) >= 16
        fail_msg: "Invalid lab token"
      no_log: true

  tasks:
    - name: Create private directory for rendered config
      ansible.builtin.file:
        path: "{{ private_dir }}"
        state: directory
        mode: "0700"

    - name: Render token file while hiding output and diff
      ansible.builtin.template:
        src: templates/credentials.ini.j2
        dest: "{{ private_file }}"
        mode: "0600"
      no_log: true
      diff: false

    - name: Read only metadata of output file
      ansible.builtin.stat:
        path: "{{ private_file }}"
        get_checksum: false
      register: secret_file_metadata

    - name: Confirm private file was created
      ansible.builtin.assert:
        that:
          - secret_file_metadata.stat.exists | default(false)
          - secret_file_metadata.stat.isreg | default(false)
          - secret_file_metadata.stat.mode | default('') == '0600'
        fail_msg: "Rendered file does not exist or permissions do not match"
```

### Key Points in the Playbook

**`vars_files` decrypts Vault:** Ansible uses the password supplied via `--vault-id` to load `app_api_token`. There is no need to put the token in `-e` or plaintext inventory.

**`no_log: true` sits on sensitive tasks:** In `pre_tasks`, `assert` must not leak the token in error details. On `template`, module return details are suppressed by standard Ansible callbacks. Place this keyword **at the same indentation level as `ansible.builtin.template`**, not nested inside module parameters.

**`diff: false` suppresses content comparison:** Even if the entire playbook runs with `--diff`, the template task prints no diff of the token file. It **does not block stdout/stderr** or external process logging, so both `no_log` and careful task design are necessary.

**File permissions:** `mode: "0600"` restricts reading and writing to the owner under standard Unix permissions. `mode: "0700"` on the directory keeps other non-privileged users from traversing it; root and higher-privileged processes can still read it. Running locally without `become` makes the file owned by the user running Ansible.

**Never use `debug` to print template results:** For sensitive files, verify only non-secret postconditions like `exists`, `isreg`, and `mode`. `stat` can return extra metadata; inspect only needed fields and avoid dumping all `hostvars` into logs.

**Never assume a successful task equals complete security:** You must still verify the file never enters Git, backups, CI artifacts, or application logs.

## 7. Step 4 — Verify Content Without Displaying Plaintext

Checking permissions is necessary but insufficient: `credentials.ini` could have mode `0600` and still contain the wrong content. You must read the actual data **and compare it privately** without displaying it.

**`verify.yml`**:

```yaml
---
- name: Verify content and permissions of synthetic secret file
  hosts: lab
  gather_facts: false

  vars_files:
    - vars/vault.yml

  vars:
    private_file: "{{ playbook_dir }}/.lab-output/private/credentials.ini"

  tasks:
    - name: Read metadata without generating checksum
      ansible.builtin.stat:
        path: "{{ private_file }}"
        get_checksum: false
      register: file_metadata

    - name: Verify file exists and is owner-only read/write
      ansible.builtin.assert:
        that:
          - file_metadata.stat.exists | default(false)
          - file_metadata.stat.isreg | default(false)
          - file_metadata.stat.mode | default('') == '0600'
        fail_msg: "Sensitive file metadata check failed"

    - name: Read target file content into memory for private comparison
      ansible.builtin.slurp:
        src: "{{ private_file }}"
      register: secret_readback
      no_log: true

    - name: Compare plaintext strictly inside assert condition
      ansible.builtin.assert:
        that:
          - >-
            (secret_readback.content | b64decode)
            == ('[service]\ntoken=' ~ app_api_token ~ '\n')
        fail_msg: "Config content does not match expectation"
      no_log: true

    - name: Ensure template task needs no change once converged
      ansible.builtin.template:
        src: templates/credentials.ini.j2
        dest: "{{ private_file }}"
        mode: "0600"
      check_mode: true
      diff: false
      no_log: true
      register: no_change_expected

    - name: Confirm idempotency prediction
      ansible.builtin.assert:
        that:
          - not no_change_expected.changed
        fail_msg: "File may not have converged or was modified externally"
```

**Reading the playbook:**

- `slurp` reads file bytes and returns `content` in base64. **Base64 is not encryption**; printing `secret_readback` to logs lets anyone decode the token. Therefore both `slurp` and the comparison `assert` set `no_log: true`.
- `assert` checks exact content starting with `[service]`, followed by the token and a trailing newline. Failure messages stay generic and never include the token.
- `template` with `check_mode: true` predicts the file is compliant and needs no changes. It still renders and compares the secret internally, so **keep `no_log` and `diff: false`** even during verification.
- `register` retains results in memory for the duration of the run. `no_log` suppresses task output; it **does not erase secrets from RAM** or permanently mark every registered field as secret.

**This verifies only the declared conditions**, not every OS security policy. Real projects also evaluate application process privileges, ACLs, backups, app logs, container mounts, and secret management policies.

## 8. Step 5 — Run Sequentially and Check Scope First

From `ansible-vault-log-lab/`:

```bash
# Preflight: parse playbook and confirm right lab host
ansible-playbook -i inventory.yml deploy.yml \
  --vault-id lab@prompt --syntax-check

ansible-playbook -i inventory.yml deploy.yml \
  --vault-id lab@prompt --list-hosts

# Real deploy, strictly targeting lab localhost
ansible-playbook -i inventory.yml deploy.yml \
  --vault-id lab@prompt --limit localhost

# Read back state without printing the secret
ansible-playbook -i inventory.yml verify.yml \
  --vault-id lab@prompt --limit localhost

# Re-run with identical input to observe idempotency
ansible-playbook -i inventory.yml deploy.yml \
  --vault-id lab@prompt --limit localhost
```

**Intentional order:** perform the real lab deploy first, then run `--check --diff` in the next step. If the target directory does not yet exist, directory creation in check mode only predicts creation without creating it, preventing the subsequent template task from simulating cleanly. That is a check-mode limitation, not a secret-protection bug.

After deployment, learners can inspect permissions without opening the file:

```bash
# Linux: show only mode and path; do not cat credentials.ini
stat -c '%a %n' .lab-output/private/credentials.ini
```

Expected mode is `600`. On macOS or other `stat` variants, command flags differ; `verify.yml` checks metadata portably via Ansible modules.

### Idempotency Check Does Not Replace Log Scanning

The second run normally makes no changes to the `template` task if inputs and the file remain unchanged. Even so, `changed=0` does not prove Ansible never decrypted the token, emitted sensitive logs, or left plaintext unprotected in backups. You must separately inspect **data flows**.

## 9. Step 6 — Run with `--check --diff` and Capture Logs Safely

This is the core of the exercise: verifying that change-preview mode does not write the synthetic token to selected log channels.

**Run only with synthetic tokens and lab directories.** In production environments, terminals, CI logs, and AWX events may be stored by third parties; never use real credentials to "test whether they leak."

### 9.1. Prepare Restricted-Permission Log Storage

```bash
umask 077
mkdir -p .logs
```

`umask 077` prevents newly created `.logs/preview.log` from being readable by group/others by default. It does not replace access controls on who can view build logs or read the filesystem.

### 9.2. Run Preview and Capture stdout/stderr

These commands use Bash:

```bash
set -o pipefail

ANSIBLE_NOCOLOR=1 ansible-playbook -i inventory.yml deploy.yml \
  --vault-id lab@prompt --limit localhost \
  --check --diff 2>&1 | tee .logs/preview.log
```

Explanation:

- `--check` asks modules to simulate changes where supported.
- `--diff` requests difference output where modules support it.
- The `template` task sets `diff: false`, so token contents are not printed as a task diff.
- Secret-handling tasks set `no_log: true`, so detailed results are suppressed in standard Ansible callbacks.
- `2>&1` merges stderr into the same stream to scan one controlled log.
- `tee` writes `.logs/preview.log` while echoing to the terminal. Therefore, **use only a synthetic token**; if masking failed, the token could still appear on screen or in terminal recordings.
- `set -o pipefail` ensures the pipeline returns an error if `ansible-playbook` fails rather than hiding behind `tee`'s zero exit status.

If callbacks or job wrappers write logs elsewhere, **scan those paths too**; `preview.log` is just one of several places output can land.

### 9.3. Capture Logs from Real Runs

```bash
set -o pipefail

ANSIBLE_NOCOLOR=1 ansible-playbook -i inventory.yml deploy.yml \
  --vault-id lab@prompt --limit localhost \
  2>&1 | tee .logs/deploy.log

ANSIBLE_NOCOLOR=1 ansible-playbook -i inventory.yml verify.yml \
  --vault-id lab@prompt --limit localhost \
  2>&1 | tee .logs/verify.log
```

This captures both **real deployment** and **`slurp` verification**. Do not rely solely on `--check` logs, since modules can emit different result structures between check mode and real runs.

### 9.4. Scan Logs for Signs of Synthetic Token Exposure

Once all three log files exist, run:

```bash
# Self-verify detection pattern works; do not write token to a file
printf '%s\n' 'LAB_TOKEN_ONLY_ABC_2026' |
  grep -Fq 'LAB_TOKEN_ONLY_ABC_2026'

# Distinguish not-found (grep returns 1) from log read error (other exit code)
set +e
grep -Fq -- 'LAB_TOKEN_ONLY_ABC_2026' .logs/*.log
scan_rc=$?
set -e

if [ "$scan_rc" -eq 0 ]; then
  echo 'FAIL: synthetic token found in a lab log'
  exit 1
elif [ "$scan_rc" -eq 1 ]; then
  echo 'PASS: synthetic token absent from checked lab logs'
else
  echo 'ERROR: log scan could not complete'
  exit 2
fi
```

**Expectation:** `PASS` in a properly configured lab. If `FAIL`, **do not share the log files**, even for a synthetic token, until the leak path is identified and fixed. While a synthetic token grants no real access, the investigation habit should mirror a real security incident.

**Technical caveat:** this scan only detects the **literal string** `LAB_TOKEN_ONLY_ABC_2026` inside shell-readable `.logs/*.log` files. If the token was base64-encoded, URL-encoded, split, hashed, or written to another log source, `grep` may miss it. Never conclude "secrets cannot leak" solely because `grep` returned `PASS`.

### 9.5. What Other Channels Should Be Checked?

| Channel | How to Check in Lab/Staging | Limitation |
| --- | --- | --- |
| Terminal/stdout/stderr | `tee` to restricted log and scan for synthetic string. | Misses sources outside the pipeline. |
| Ansible `log_path` | If logging is enabled, capture to restricted file and scan. | May receive messages from Python libraries outside masking. |
| AWX/Automation Controller job events | Run staging job with synthetic credential, inspect events/logs with test permissions. | Requires RBAC, retention control, and version-specific callback checks. |
| Custom callback plugins | Test callback against synthetic token output and inspect destination. | Plugins can write files or send HTTP outside Ansible control. |
| Managed node / app logs | Inspect target files and app/proxy/agent logs with proper permissions. | `no_log` cannot stop apps from logging requests or configs. |
| CI artifacts | Inspect uploaded/retained logs and artifacts. | CI UIs may copy stdout and retain multiple copies. |
| Fact cache, inventory cache | Review cache policies and restrict caching secrets. | Not permanently protected by task `no_log`. |

Record **test evidence** such as Ansible version, Git commit, list of scanned logs, and pass/fail status, without storing real tokens or plaintext production configuration files.

## 10. Negative Scenarios: When One Protection Layer Is Missing

This section is for **analysis or testing strictly with synthetic tokens in the lab**, never with real secrets.

### Case A — Vault Used, but `diff: false` Forgotten

A `template` task can still render a secret from an encrypted variable, and `--diff` can print before/after secret lines into logs **if no other masking layer catches it**.

**Lesson:** Vault protects source files in Git; `diff: false` controls task diff output. In real projects, use **both `no_log: true` and `diff: false`** on tasks writing secret files rather than relying on one control.

### Case B — `diff: false` Set, but `no_log` Forgotten

If a command, module, or API returns the token in `stdout`, `stderr`, or `msg`, `diff: false` **does not suppress those fields**.

Anti-pattern (never include in production playbooks):

```yaml
# ANTI-PATTERN - DO NOT RUN WITH REAL SECRETS
- name: Never debug password variable contents
  ansible.builtin.debug:
    var: app_api_token
```

`debug` can print values to the console; newer versions with masking may hide certain registered secrets, which is never a justification for leaving such a debug task in place. **Delete the task** instead of relying on a log placeholder.

### Case C — `no_log` Used, but a Later Task Prints `register`

`no_log: true` on task A does not make every generated value permanently secret in task B. For example, a task generating a token and saving via `register` can still be printed by a later task.

`ansible-core` 2.22 docs explain that **secret masking** is a separate layer from the `no_log` task keyword. It automatically recognizes certain values such as decrypted Vault data depending on how they are loaded and version, yet **does not automatically mark all `no_log` task outputs as secrets**. For dynamically generated secrets, you may need `ansible.builtin.register_secret` where supported while keeping `no_log` on sensitive tasks.

Conceptual example, strictly for `ansible-core` 2.22+:

```yaml
- name: Register existing token as secret for masking
  ansible.builtin.set_fact:
    runtime_token: "{{ app_api_token | ansible.builtin.register_secret }}"
  no_log: true
```

This filter does not encrypt the token in RAM. It helps Ansible mask matching occurrences across Ansible-managed output streams. For Vault variables already loaded via auto-registering mechanisms, this extra step may be unnecessary; **never treat it as a substitute for non-logging design**.

### Case D — Logs Masked, but Target File Permissions Too Broad

Suppose a task writes `credentials.ini` with `mode: "0644"`. Job output may hide the token, yet users allowed to read the file under Unix permissions can read it directly.

**Lesson:** output protection and destination file protection are **independent controls**. Use `mode: "0600"` or appropriate ACLs/ownership scoped to whoever must read the secret, and audit backups and application service accounts. Files holding private keys typically demand even stricter platform controls.

### Case E — Enabling Deep Debug Mode

`ANSIBLE_DEBUG`, certain persistent connections, third-party callbacks, or Python libraries can emit raw data outside standard masking layers. **Never enable `ANSIBLE_DEBUG=1` to test for leaks using real credentials.**

If deep investigation is required, reproduce in a lab with synthetic tokens, restrict access, exclude production secrets, and ensure logs are purged and credentials rotated per policy.

## 11. Practical Limits of Secret Masking in `ansible-core` 2.22+

Starting in `ansible-core` 2.22, Ansible masks **values registered as secrets**, such as certain decrypted Vault data, module parameters marked `no_log` by authors, password prompts, and values registered via dedicated filters. In Ansible-controlled outputs, matching values may be replaced by `$REDACTED$`.

However, **masking is best-effort**:

- Secrets that are base64-encoded, URL-encoded, uppercased, hashed, or otherwise transformed will not be masked automatically once they no longer match the registered value.
- Plugins or applications writing directly to logs or HTTP outside Ansible-controlled output streams can bypass masking.
- Fact caches, inventory caches, and files on target hosts are not automatically masked.
- Persistent connection logging and certain Python library logs have their own limitations.
- Very short secrets can accidentally mask unrelated normal strings or even hint at patterns via placeholder placement.
- Concurrent worker processes may not share newly registered secret values across every boundary; raw debug output may emit before registration takes effect.

The crucial takeaway for this lab: **`no_log: true` and `diff: false` remain necessary on tasks handling sensitive data**, even when the runtime supports newer masking. Never treat `$REDACTED$` in a log as proof that files or credentials are safe everywhere.

## 12. Combining with Ansible Vault in Multi-Host Projects

The lab uses localhost for simplicity, whereas real projects draw data from:

- `group_vars` and `host_vars` across multiple groups and hosts.
- Role defaults/vars and Jinja2 templates.
- AWX/Automation Controller credentials and vault passwords.
- Secret managers, lookup plugins, or APIs.
- CI/CD injecting environment variables or credential files.
- Execution environments bundling dependencies and callbacks.

### 12.1. Separate by Environment and Responsibility

Example encrypted variable layout:

```text
inventory/
├── staging/
│   ├── hosts.yml
│   └── group_vars/
│       └── app/
│           └── vault.yml        # encrypted, using staging Vault ID
└── production/
    ├── hosts.yml
    └── group_vars/
        └── app/
            └── vault.yml        # encrypted, using production Vault ID
```

This illustrates organization, not reusing one Vault password across environments. Production must have its own governance, password source, and secret authorization. **Vault ID labels do not enforce who may read a file**; they only match password sources/metadata. Anyone holding the ciphertext and matching password can decrypt the contents.

### 12.2. Secrets in AWX/Automation Controller

When using Controller:

1. Use Credentials or platform-supported secret management integrations to provide vault/SSH/API credentials.
2. Restrict permissions to Launch Job Templates, view Job Events, and use Credentials via RBAC.
3. Keep Projects and Execution Environments pinned to reviewed revisions/digests.
4. Do not enable Prompt on Launch for arbitrary extra vars if that permits unintended overrides of sensitive data.
5. For template tasks handling secrets, keep `no_log: true`/`diff: false` in **playbook code**; do not rely solely on UI masking.
6. Run staging jobs with synthetic credentials, inspect job events/callbacks/exported logs, and only then promote the workflow to production.

**Sharing an EE image does not mean sharing secret permissions.** Credentials must be attached to the right jobs and targets. When mounting password files or SSH agents into containers, safeguard mount/socket permissions and lifetimes.

### 12.3. Managing Output Files Across Multiple Hosts

On Linux targets, secret files must have proper owner/group/mode so only processes needing them can read them. If a role runs with `become: true`, file permissions and sudo policies must be evaluated together. When rolling out with `serial`, a token may be deployed to multiple hosts and must be protected on **every host**, not only the controller.

Backups, restores, snapshots, and application logs can replicate secrets outside Vault's reach. Establish **rotation/revocation** plans for when secrets expire or are suspected exposed, rather than assuming encrypting the initial YAML file suffices.

## 13. How to Respond When a Secret Leak Is Detected in Logs

If the lab scan finds the synthetic token, the goal is to **trace the leak path**, not merely delete the string from the log:

```mermaid
flowchart TD
    A["Sensitive value detected in log"] --> B{"Only a synthetic lab token?"}
    B -->|Yes| C["Stop sharing logs, keep investigation restricted"]
    B -->|No / possibly real credential| D["Trigger incident response and restrict access"]
    C --> E["Identify task, callback, diff, stderr,<br/>file output, and emission time"]
    D --> F["Revoke/rotate secret on affected systems"]
    F --> E
    E --> G["Fix leak source and assess blast radius"]
    G --> H["Retest with synthetic token on exact runtime"]
    H --> I["Confirm all checked log channels pass"]
```

For **real credentials**, priority steps typically include:

1. **Contain exposure:** stop sharing logs/tickets/artifacts, restrict read access, and pause the leaking workflow.
2. **Assess scope:** determine which secret, what timeframe, and which systems/jobs/artifacts/log copies received it.
3. **Revoke or rotate:** change tokens/passwords, invalidate old credentials, and update dependent systems per runbook.
4. **Handle logs per policy:** restrict or purge affected log copies where authorized while preserving forensic evidence per security and compliance rules; never cover up incidents.
5. **Fix root cause:** add `no_log`/`diff: false` where needed, remove `debug`, fix callbacks, avoid command-line arguments, and check backups/caches.
6. **Retest with synthetic data:** confirm the identified paths no longer leak.
7. **Document lessons learned:** owner, blast radius, recovery decisions, and required updates to playbooks/EE/Controller.

For this lab's **synthetic token**, no real credential rotation is needed because it holds no access. Still, a good exercise requires **identifying the exact log path and reason it leaked**, rather than deleting the log and reporting pass.

## 14. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
| --- | --- | --- |
| `ansible-vault create` says file exists | File created previously or wrong location. | Do not overwrite; use `ansible-vault edit` with right Vault ID if valid. |
| `Decryption failed` | Wrong Vault password, missing `--vault-id`, or file is not valid ciphertext. | Check Vault label and password source; do not print plaintext. |
| Playbook says `app_api_token is undefined` | `vars/vault.yml` not loaded, wrong key, wrong project path. | Inspect `vars_files`, key name, inventory, and variable sources. |
| `template` cannot find `.j2` | Template outside project/mount or wrong path. | Check source on **control node/EE**, not target file. |
| Cannot write `.lab-output/private` | Filesystem permissions or EE/localhost user mismatch. | Check owner, mounts, and `playbook_dir` where Ansible executes. |
| Verify reports mode other than `0600` | Pre-existing file, user permissions, or module did not apply as expected. | Inspect metadata, ownership, re-run lab, and verify. |
| `--check --diff` fails when directory missing | Check mode does not actually create parent directory. | Converge lab before previewing or design separate preflight. |
| `grep` detects synthetic token | Data leaked into a scanned log. | Trace task/callback/diff; do not share log; fix root cause. |
| `grep` misses token while AWX log shows it | Other job events/callbacks/artifacts outside `.logs`. | Broaden audit scope and platform log controls. |
| `no_log` set yet `debug` prints value | Keyword suppresses only the task it sits on; masking has limits. | Remove debug, suppress later task, or use version-supported secret handling. |
| Logs clean yet other users read target file | Mode/owner/ACL/backups insufficient. | Tighten file permissions and filesystem/credential governance. |

## 15. Practice Acceptance Checklist

- [ ] Lab uses strictly a **synthetic token** and `localhost`/authorized test hosts; no production credentials enter tests.
- [ ] `vars/vault.yml` created with `ansible-vault create --vault-id lab@prompt` and stored as ciphertext.
- [ ] Vault password is absent from Git, command lines, logs, artifacts, and broadly readable plaintext files.
- [ ] Template references only `app_api_token` without hardcoding deployed tokens.
- [ ] Output file resides in `.lab-output/` and that directory is ignored in Git.
- [ ] Private directory has mode `0700` and file has mode `0600`.
- [ ] Tasks handling the token use `no_log: true`, and the template task uses `diff: false`.
- [ ] No `debug` task prints tokens, full `hostvars`, sensitive `register` vars, or `slurp` data.
- [ ] `verify.yml` reads metadata, compares contents privately, and verifies idempotency prediction with `check_mode: true`.
- [ ] `--syntax-check`, `--list-hosts`, and execution ran in the intended lab environment.
- [ ] Real run and `--check --diff` run executed with synthetic token, capturing logs in a restricted directory.
- [ ] Scanned stdout/stderr and selected log files, distinguishing `PASS`, `FAIL`, and scan errors.
- [ ] Able to explain why `grep` does not catch base64 variants, hashes, or logs stored in external systems.
- [ ] Understand secret-masking limitations in `ansible-core` 2.22+ and why it does not replace `no_log`.
- [ ] Have a plan to inspect AWX job events, callbacks, fact caches, target logs, and CI artifacts if used.
- [ ] Understand that **real** credentials must be revoked/rotated immediately upon suspected exposure, not just scrubbed from logs.
- [ ] Never use lab results to claim production safety when runtimes, callbacks, connections, or permissions differ.

**Conclusion:** Vault protects **sensitive data at rest**, `no_log: true` reduces **task result** exposure, `diff: false` prevents **comparison diff** leaks, and file permissions plus log governance protect everywhere decrypted data travels. In Ansible, no single keyword keeps secrets private everywhere. The essential skill is **designing the data flow**, verifying deployed files without printing plaintext, and proactively testing log channels with synthetic data before operating across real hosts.

### Official References

- [Ansible — Encrypting content with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_encrypting_content.html)
- [Ansible — Using encrypted variables and files](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_using_encrypted_content.html)
- [Ansible — Logging Ansible output and no_log](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Masking secrets in Ansible output (ansible-core 2.22+)](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_secret_masking.html)
- [Ansible — ansible.builtin.template](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — ansible.builtin.slurp](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/slurp_module.html)
- [Ansible — ansible.builtin.stat](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)

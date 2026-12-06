# Distinguishing Encryption at Rest from Protecting Data in Memory and Output with Ansible Vault

**Ansible Vault protects sensitive data while stored in encrypted form (data at rest).** Once a playbook decrypts it for use, information can still appear in process memory, module parameters, configuration files on target machines, terminal screens, logs, or CI artifacts. Therefore, **a file encrypted with Vault does not mean the entire lifecycle of the secret is secure**.

This lesson belongs to the **Ansible Vault** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. This knowledge continues from managing inventories, playbooks, modules, Jinja2 variables, roles, and collections, helping you automate consistent multi-machine configuration while controlling exposure risks for passwords, tokens, and private keys. The direct focus of this lesson is distinguishing **encryption at rest** from protections **when data is decrypted and when execution results are emitted**.

## 1. Learning Objectives

After this lesson, you can:

- Explain which part of a secret's lifecycle Vault protects, and which parts lie outside that scope.
- Distinguish between **data at rest**, **data in use**, **data in transit**, and **data in output**.
- Create Vault variables or files, supply decryption passwords when running playbooks, and recognize when data becomes plaintext.
- Apply `no_log: true` and `diff: false` to appropriate tasks; understand the limits of each mechanism.
- Assess risks with `debug`, `register`, templates, shell commands, CI logs, temp files, editors, and config files on target machines.
- Recognize the automatic secret-masking feature added starting in `ansible-core 2.22` and why safe task design is still required.
- Design secret-handling workflows suitable across environments, from laptops to CI/CD and production.

## 2. Four Data States to Distinguish

| State | Where does the data typically reside? | Primary Protection Measures | How does Vault help? |
|---|---|---|---|
| **At rest** (*data at rest*) | Git repository, control node disk, backups of variable files | Encryption, access permissions, key management, copy control | **Yes:** encrypts files or Vault-tagged values |
| **In use** (*data in use*) | Ansible memory, Jinja2 variables, module arguments, processes on managed nodes | Permission restriction, avoiding logging, limiting copies, reducing lifetime | **Not automatically:** Ansible must decrypt to use the real value |
| **In transit** (*data in transit*) | Connections between control node and managed nodes, API calls to other services | SSH/WinRM over protected channels, HTTPS/TLS, endpoint authentication | **Does not replace:** Vault is not a connection security mechanism |
| **In output** (*data in output*) | Terminal, callbacks, `log_path`, CI logs, diffs, stdout/stderr, artifacts | `no_log`, `diff: false`, masking, log and artifact controls | **Not sufficient:** decrypted data can still be printed or saved |

**Example:** The value of `api_token` in a Vault file is encrypted when committed to Git. When the playbook calls an API, the token must be decrypted in memory and passed to the module. If a task prints `api_token` to logs, storing the original as ciphertext **does not save the log record**.

### Lifecycle Diagram of a Secret

~~~mermaid
flowchart TD
    A["Git / storage directory<br/>Vault ciphertext"] --> B["Control node<br/>reads vault password"]
    B --> C["Ansible decrypts<br/>secret in memory"]
    C --> D["Modules, Jinja2, lookups<br/>use real value"]
    D --> E["SSH / WinRM connection<br/>or appropriate TLS"]
    E --> F["Managed node / service<br/>receives secret to operate"]
    C -. "At risk" .-> G["Debug, callbacks, CI logs"]
    D -. "At risk" .-> G
    F -. "At risk" .-> H["Files, stdout, syslog,<br/>process arguments"]
    G --> I["Requires no_log, masking,<br/>log access permissions"]
    H --> J["Requires permissions, removing<br/>redundant copies, auditing"]
~~~

In the diagram, Vault mainly addresses step **A**. Steps **C** through **H** require other protection measures. This is the most important boundary of the lesson.

## 3. What Exactly Does Vault Encrypt?

Ansible Vault can encrypt **an entire file** or **a single variable value**.

### 3.1. Encrypting an Entire File

For example, a `secrets/prod.yml` file created with:

~~~bash
# The secrets/ directory must exist before creating the file
mkdir -p secrets

# Create and open a Vault-encrypted file with the prod label
ansible-vault create --vault-id prod@prompt secrets/prod.yml
~~~

In the opened editor, enter YAML with a real password value managed by your lab environment:

~~~yaml
---
app_api_token: "ENVIRONMENT_SECRET_VALUE"
db_user: "app_runtime"
~~~

The `ENVIRONMENT_SECRET_VALUE` line here is only an **illustrative placeholder**, not a valid token. After saving, the file on disk will have a header like:

~~~text
$ANSIBLE_VAULT;1.2;AES256;prod
...
~~~

The `...` represents ciphertext omitted from the example. The header indicates the Vault format, algorithm, and vault ID label; **the `prod` label is not a password or an authorization mechanism**.

With **whole-file encryption**, Ansible must decrypt the file when it is loaded or referenced to read its contents. The file in Git stays encrypted, yet data loaded into the execution session can exist in decrypted form.

### 3.2. Encrypting a Single Variable

When only a few values are sensitive, the rest of the YAML can stay readable:

~~~bash
# Enter plaintext via stdin when prompted; do not type the token into argv
ansible-vault encrypt_string --vault-id prod@prompt --stdin-name app_api_token
~~~

The command waits for input; follow your terminal environment's instruction to end stdin (typically Ctrl+D). **Do not press Enter unless you want a newline character to become part of the encrypted value.** This illustrates how to avoid writing tokens directly as command arguments; also control whether the terminal displays or logs input.

The output has a structure roughly like:

~~~yaml
---
app_name: "billing-api"
app_api_token: !vault |
  $ANSIBLE_VAULT;1.2;AES256;prod
  <CIPHERTEXT_STRING_GENERATED_BY_ANSIBLE>
~~~

The line in angle brackets `<...>` is an illustrative placeholder, **not directly usable ciphertext**. Paste the actual output from `ansible-vault encrypt_string` verbatim into the variable file.

With **variable-level encryption**, Ansible decrypts the variable when it needs to be used, rather than decrypting the whole YAML ahead of time. However, once decrypted, the variable value can still enter processing flows and output just like any other plaintext.

| Criterion | File Encryption | Variable Encryption |
|---|---|---|
| Scope | Entire file | Individual YAML values with `!vault` |
| Readability of YAML keys in Git | No | Unencrypted parts remain readable |
| Decryption timing | When the file is loaded/referenced | When the encrypted value is used |
| Suitable scenario | Files with mostly sensitive config | Only a few tokens/passwords in a variable file |
| Protects runtime output? | Not by default | Not by default |

**Do not confuse encrypting a variable with marking it “unprintable.”** Ansible's output-masking feature has its own behavior and depends on version (`ansible-core 2.22` is explained in section 7).

## 4. From Ciphertext to Plaintext in a Playbook

Suppose `secrets/prod.yml` above contains `app_api_token`. The playbook uses it to place the token into a file needed by an application on a managed node.

`site.yml`:

~~~yaml
---
- name: Configure application requiring a token
  hosts: app_servers
  become: true
  vars_files:
    - secrets/prod.yml

  tasks:
    - name: Create application configuration directory
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: root
        mode: "0700"

    - name: Install token for application
      ansible.builtin.copy:
        content: "{{ app_api_token }}"
        dest: /etc/example-app/api-token
        owner: root
        group: root
        mode: "0600"
      no_log: true
      diff: false
~~~

Run the playbook:

~~~bash
ansible-playbook -i inventory.ini site.yml --vault-id prod@prompt
~~~

This example assumes the inventory already defines the `app_servers` group and the control node can connect and escalate privileges on managed nodes. Do not run against real systems without verifying who is permitted to receive the token.

Analysis of what happens:

1. `secrets/prod.yml` sits on the control node as Vault ciphertext.
2. Ansible requests the vault password via `--vault-id prod@prompt`; this password unlocks the encrypted data.
3. Ansible loads/decrypts the `app_api_token` value during execution.
4. The `ansible.builtin.copy` module receives the **real value**; it is no longer ciphertext in the module call.
5. The content is transmitted over Ansible's configured connection and written as a **plaintext file** `/etc/example-app/api-token` on the managed node.
6. File permission `0600` and owner `root` restrict readers on the managed node, though entities with high enough privileges (such as root), the consuming application, backups, and related processes can still access it.

Thus, **Vault protects the copy in the repository**, while the application's operational needs determine whether the token must exist in plaintext on the target machine. The task sets `no_log: true` to reduce the risk of leaking the value through Ansible output, and `diff: false` to explicitly disable task diffs. These two options **do not encrypt the destination file**.

### Why Not Rely Solely on `mode: "0600"`?

File permissions prevent ordinary unauthorized accounts from reading the file, but do not control root, snapshots/backups, disk images, application processes, container mounts, or log collectors. If the application supports reading secrets from another trusted mechanism (such as a secret manager or a mounted secret file with a limited lifetime), evaluate the appropriate provisioning model; in all cases, the plaintext copy consumed by the application still needs protection.

## 5. How Does `no_log: true` Protect Output?

`no_log` is an Ansible **task keyword**. When set on a task, it instructs Ansible to hide task results from normal callback output, including portions that may contain input values or return data.

~~~yaml
- name: Set application token without printing sensitive results
  ansible.builtin.copy:
    content: "{{ app_api_token }}"
    dest: /etc/example-app/api-token
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
~~~

Consider `no_log: true` especially when:

- A task receives passwords, private keys, tokens, or secret file contents.
- A module returns results that could contain sensitive data.
- A task processes a secret string and you do not fully control how the module/callback displays results.
- A module error or exception could include sensitive information in its return payload.

### What `no_log` Does **Not** Do

- Does not encrypt variables in RAM or arguments sent to modules.
- Does not erase values stored in a `register` variable so subsequent tasks cannot access them.
- Does not stop an application running on the managed node from writing the token into its own application logs.
- Does not stop processes run on the managed node from creating plaintext files, process arguments, or logs outside Ansible.
- Does not substitute for connection encryption, target host access controls, CI secret management, or log protection policies.
- Does not guarantee secrets stay hidden when internal Ansible debug modes are enabled or third-party plugins/callbacks mishandle secrets.

**Recommendation:** put `no_log` on *tasks that use secrets*, instead of relying on the assumption “this variable came from Vault so it must be safe.” Even with `no_log`, review every other path where the secret might be written out.

## 6. The `register` Trap: Protecting One Task Does Not Protect Subsequent Tasks

Look at this example **using illustrative strings only**, containing no real secrets:

~~~yaml
---
- name: Illustrate the scope of no_log
  hosts: localhost
  gather_facts: false

  tasks:
    - name: Generate illustrative string
      ansible.builtin.command: /bin/echo DEMO_ONLY_NOT_A_SECRET
      register: demo_result
      changed_when: false
      no_log: true

    # For learning only; never do this with real passwords/tokens!
    - name: Print registered variable
      ansible.builtin.debug:
        var: demo_result.stdout
~~~

The first task is hidden from callback output due to `no_log: true`. **The second task can still print `DEMO_ONLY_NOT_A_SECRET`** because `register` retains the real data and the previous task's `no_log` does not automatically carry over to subsequent tasks.

Similarly, if a task uses `register: api_result` and `api_result` contains a secret, do not call:

~~~yaml
# UNSAFE EXAMPLE if api_result contains a secret
- name: Do not print the entire response containing a token
  ansible.builtin.debug:
    var: api_result
~~~

A better approach is to check only the needed attributes without emitting sensitive values:

~~~yaml
- name: Check status without printing response
  ansible.builtin.assert:
    that:
      - api_result is succeeded
    fail_msg: "API task failed; check protected logs."
  no_log: true
~~~

If results must be processed across multiple steps, retain only the truly necessary data; avoid copying full responses; and mark subsequent tasks that might display secrets. Starting in `ansible-core 2.22`, there is a mechanism to **register values as secrets** for cross-task masking, though it does not remove data from RAM (see next section).

## 7. What Changed in `ansible-core 2.22`: Automatic Secret Masking

Current Ansible documentation notes that **starting in `ansible-core 2.22`**, Ansible added the ability to register sensitive values and **mask them with `$REDACTED$` at output boundaries controlled by Ansible**. This is an important change to know when reading older articles or docs stating that every `debug` will print Vault plaintext.

### Secret Sources That Can Be Auto-Registered

Examples from official documentation:

- Content decrypted from Ansible Vault.
- Vault passwords supplied via prompt, password file, or script.
- Module parameters marked `no_log: true` by the module author in the **argument spec**.
- Values prompted securely.
- Values from certain password/vault lookups and filters.

Once registered, the real value remains available to tasks and templates, while at points where Ansible controls output writing, the secret string is replaced with `$REDACTED$`. This differs from `no_log: true` on a **task**, which suppresses the entire task result rather than marking individual fields inside the result as secrets.

| Topic | Before `ansible-core 2.22` | From `ansible-core 2.22` Onward |
|---|---|---|
| Vault ciphertext in Git | Encrypted | Encrypted |
| Secret after Ansible decryption | Plaintext available at runtime | Still plaintext available at runtime |
| `no_log: true` on task | Hides task result | Continues to hide task result |
| `debug` printing decrypted Vault value | Risk of printing plaintext | Registered Vault values are masked in Ansible-controlled output |
| `register_secret` mechanism | Not available | Can register secrets from other sources; must be used per docs |
| Risks from app logs, target files, external plugins | Still exist | Still exist |

**Do not drop `no_log` across the board based on version.** Masking detects registered values and protects places where Ansible directly writes output; it does not mask all transformations, encodings/hashes, data emitted by external libraries/plugins, content saved to files, or OS process arguments. In `ansible-core 2.22`, the `register` result of a `no_log` task **still holds the real value**; when data has not been registered as a secret, another task can expose it.

Check the control node version before deciding which behavior is available:

~~~bash
ansible --version
~~~

For projects running across multiple Ansible versions, design task output protections to remain compatible with the lowest supported version. See also [Masking secrets in Ansible output](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_secret_masking.html) to understand specific masking patterns and limitations.

## 8. Watching Out for `--diff`, `-v`, `debug`, and CI Logs

### 8.1. Diff Mode Can Display Configurations Containing Secrets

Ansible supports:

~~~bash
ansible-playbook -i inventory.ini site.yml --check --diff --vault-id prod@prompt
~~~

`--check` attempts to predict changes; `--diff` lets diff-capable modules print before/after contents of changed files. For templates or files containing secrets, the diff can include plaintext:

~~~yaml
- name: Install file containing secret without outputting diff
  ansible.builtin.template:
    src: templates/application.ini.j2
    dest: /etc/example-app/application.ini
    owner: root
    group: root
    mode: "0600"
  diff: false
  no_log: true
~~~

**`diff: false` has its own scope:** it disables diffs for this task. **`no_log: true`** handles task result output. Do not rely on a single mechanism to protect every data flow in the system.

### 8.2. High Verbosity Is Not a Reason to Expose Secrets

Flags like `-v`, `-vv`, `-vvv`, and `-vvvv` help investigate errors, but increase log detail. Avoid enabling uncontrolled verbose/debug modes in production runs, especially if modules, plugins, or target applications log requests/responses.

The following is an **anti-pattern** on versions/environments without guaranteed masking:

~~~yaml
# DO NOT use to "check if password decrypted"
- name: Bad example printing token
  ansible.builtin.debug:
    var: app_api_token
~~~

Even if `ansible-core 2.22` masks registered tokens in Ansible output, attempting to print tokens remains an unnecessary habit that creates risk when switching to other processing flows.

### 8.3. Logs Outside Ansible Can Still Expose Values

Common leak paths:

- Tasks invoking scripts that call `print(secret)`, log exceptions with request headers, or write data to syslog.
- CI logs capturing stdout/stderr from `curl` commands, unit tests, or custom scripts.
- Third-party callback plugins sending data to monitoring systems without honoring masking.
- CI artifacts containing rendered configuration files or test files with tokens.
- Webhooks/API gateways, proxies, or target applications logging Authorization headers or request bodies.
- Error messages that include secret values after concatenation, encoding, or transformation.

Key point: **enabling `no_log` on an Ansible task does not control logging systems outside Ansible**. Identify every place that can collect or store data once it has been decrypted.

## 9. Secrets in Memory, Processes, and Temporary Files

When using a secret, some components require plaintext in RAM; this is normal operational behavior. You can reduce the attack surface by limiting permissions and avoiding unnecessary copies, yet **Vault does not guarantee that runtime memory stays continuously encrypted or is wiped immediately after use**.

| Surface | What can happen? | Appropriate Controls |
|---|---|---|
| Control node RAM | Decrypted Vault variables, task parameters, and template data live in the process | Limit who can access the machine/runner, keep environments short-lived, manage permissions |
| Managed node RAM | Modules or applications receive decrypted data | Restrict process privileges, isolate applications, apply patches |
| OS command-line arguments | `command` or `shell` can place passwords into process arguments | Prefer modules with dedicated parameters or secret-passing methods avoiding argv |
| Environment variables | Readable by privileged processes or captured by monitoring tools | Evaluate secret delivery channel, limit permissions and lifetime |
| Temp files, swap, core dumps | Plaintext copies can be created/saved by editors, processes, modules, or runtimes | Proper tmp, swap, dump, file mode, and cleanup policies |
| Target config files | Applications often require plaintext to read | `owner`/`group`/`mode`, backup controls, container/host permissions |
| Logs and artifacts | Decrypted content may persist longer than task lifetime | `no_log`, `diff: false`, masking, retention, and access permissions |

### Do Not Pass Tokens in Shell Command Strings When Safer Options Exist

Risky example:

~~~yaml
# NOT RECOMMENDED: value can appear in process arguments
- name: Unsafe command example
  ansible.builtin.shell: "curl -H 'Authorization: Bearer {{ app_api_token }}' https://api.example.invalid/"
  no_log: true
~~~

Even though `no_log: true` hides Ansible-written output, the token can still appear in process arguments on the managed node, and shell commands also carry quoting/escaping risks. For HTTP operations, consider the dedicated `ansible.builtin.uri` module with proper parameters, TLS, certificate verification, and `no_log: true`:

~~~yaml
- name: Send API request using token
  ansible.builtin.uri:
    url: https://api.example.invalid/v1/health
    method: GET
    headers:
      Authorization: "Bearer {{ app_api_token }}"
    validate_certs: true
    return_content: false
  no_log: true
~~~

The `example.invalid` domain is illustrative only; no real service exists at that address. The `uri` example avoids building a shell command with the token, though you must still trust the machine running the module, the connection, and the receiving service; the header still contains the plaintext value at runtime.

## 10. Risks When Working with Vault Passwords and Editors

### 10.1. The Vault Password Is the Key to Open Ciphertext

If an attacker obtains **both** the encrypted Vault file and its decryption password, they can recover the secret. Never commit Vault password files, scripts that print passwords, or secret manager credentials alongside encrypted data.

Several ways to supply a password:

~~~bash
# Interactive entry
ansible-playbook -i inventory.ini site.yml --vault-id prod@prompt

# Read from a separately managed file/script
ansible-playbook -i inventory.ini site.yml --vault-id prod@/secure/path/vault-pass

# Using a single default password if the project has only one vault
ansible-playbook -i inventory.ini site.yml --ask-vault-pass
~~~

`/secure/path/vault-pass` is a placeholder and does not exist by default. **A Vault password file may contain a plaintext password**: keep it outside Git, and protect file permissions and host access. In CI, it is usually better to have a secret manager or the platform's credential mechanism supply the password for the session, avoiding saving passwords into source repositories or artifacts.

### 10.2. Vault ID Labels Do Not Create Security Isolation by Default

Example:

~~~bash
ansible-playbook -i inventory.ini site.yml \
  --vault-id dev@prompt \
  --vault-id prod@prompt
~~~

Under default settings, `dev`/`prod` labels are only **password-selection hints**, not permission boundaries. Ansible can try other passwords if the matching-label password fails to decrypt. If a project needs to try only passwords matching the label, configure `vault_id_match = True` under `[defaults]` in `ansible.cfg`, though this does not replace separating credential ownership across environments.

~~~ini
[defaults]
vault_id_match = True
~~~

Use separate passwords/secret sources for production and restrict who can retrieve them; merely changing labels while sharing a password does not achieve the desired isolation.

### 10.3. `ansible-vault edit` and `view` Also Carry Plaintext Exposure Risks

~~~bash
# Open a Vault file for editing
ansible-vault edit --vault-id prod@prompt secrets/prod.yml

# Use only in a trusted terminal: this command displays secrets
ansible-vault view --vault-id prod@prompt secrets/prod.yml
~~~

`edit` lets you edit plaintext in an editor and re-encrypts upon saving. However, editors can create **swapfiles**, **autosaves**, **backups**, **clipboard** data, session history, temp directories, or sync plugins. Configure the editor to avoid saving unintended plaintext copies; re-encrypting the Vault file after editing **does not delete every copy the editor created**.

`ansible-vault decrypt` is a different operation from `edit`:

~~~bash
# ILLUSTRATIVE ONLY: this command decrypts and saves a plaintext file on disk
ansible-vault decrypt --vault-id prod@prompt secrets/prod.yml
~~~

Do not run this in the repository just to “peek at a secret,” because the destination file becomes plaintext. When conversion is genuinely needed, have a plan for handling the file, backups, and Git history.

### 10.4. Do Not Put Secrets on Command Lines or in Shell History

~~~bash
# NOT RECOMMENDED: literal value may remain in shell history
ansible-vault encrypt_string --vault-id prod@prompt 'REAL_SECRET_HERE' --name app_api_token
~~~

Instead, use `--stdin-name` as in section 3.2, or fetch data from a protected source and feed it into the proper workflow. Avoid enabling shell tracing (`set -x` on compatible shells) when handling secrets, and check whether CI prints full commands, arguments, or environment variables.

## 11. Leaks When Delivering Encrypted Files to Target Machines

A common misconception is: “Because `templates/secret.conf.j2` is Vault-encrypted, the file created on the server is also encrypted.” That is **false** when using standard deployment operations.

According to Ansible documentation, when an **encrypted source file** is transferred via modules such as `copy`, `template`, `unarchive`, `script`, or `assemble` in a Vault-decrypting manner, its content is decrypted for use on the managed node. This is by design: software on the server usually needs to read plaintext configuration.

Example:

~~~yaml
- name: Deploy decrypted configuration to server
  ansible.builtin.copy:
    src: secrets/application.ini.vault
    dest: /etc/example-app/application.ini
    decrypt: true
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
~~~

Assuming `secrets/application.ini.vault` exists and is Vault-encrypted, `decrypt: true` here makes explicit the intent to use `copy`'s decryption capability. `/etc/example-app/application.ini` **is no longer Vault ciphertext**, even though the source on the control node remains encrypted.

Set appropriate file permissions and control backups, snapshots, and service permissions. If actual requirements demand data be encrypted on the managed node's disk, you need disk/service-layer *encryption at rest* or application-managed encryption; Vault alone does not provide that.

## 12. Secrets in Inventory, Role, and Collection Variables

Vault applies to content wherever Ansible loads variables, such as:

~~~text
ansible-project/
├── inventory.ini
├── group_vars/
│   └── app_servers/
│       ├── config.yml         # Non-sensitive
│       └── vault.yml          # Vault-encrypted content
├── roles/
│   └── app_service/
│       ├── defaults/main.yml  # Do not put real tokens here
│       └── tasks/main.yml
└── site.yml
~~~

Note that filenames and group names above merely show a usable organization. In `group_vars`, if `vault.yml` is whole-file encrypted, Ansible requires the password to load its variables.

When a role needs a secret:

- Give variables clear names, such as `app_service_api_token`, to avoid mixing them up with other variables.
- Never put real secrets in `roles/<role>/defaults/main.yml` or in publicly committed example values.
- Receive secrets from an encrypted inventory or a trusted secret management source at runtime.
- Protect the tasks consuming the secret with `no_log`, `diff: false` where suitable, and proper permissions/transport.
- Audit whether third-party roles/collections emit parameters, responses, or file contents into logs.

Sharing the same role between staging and production does not require sharing the same Vault password. On the contrary, separating credentials by environment and assigning different permissions is sound practice to limit blast radius if one secret source is compromised.

## 13. Incident Scenario: File Is Safe in Git, Yet CI Logs Leak It

Suppose a team has an encrypted `group_vars/prod/vault.yml` file. An engineer adds a task:

~~~yaml
# NEVER PUT IN A REAL PIPELINE
- name: Debug connection data
  ansible.builtin.debug:
    msg: "Using token {{ app_api_token }}"
~~~

With older Ansible versions or secret sources not recognized by masking, the output can display the real token. CI captures stdout, stores logs, and grants access to more people than are permitted to view the Vault password. A secret can be perfectly encrypted in Git and still leak through logs.

**Proper incident handling:**

1. Remove the `debug` task printing the secret, or change it to print only non-sensitive status such as `"Token configured"`.
2. Set `no_log: true` on tasks consuming the token and `diff: false` on operations that might emit file contents.
3. Check every other place that received the same value: CI callbacks/logs, artifacts, application logs, error monitoring, script output.
4. If there is evidence the secret was exposed, **revoke/rotate the secret** per system procedures and sanitize retained logs/artifacts; merely deleting the task from the playbook does not make the old secret safe again.
5. Retest in a test environment with a **dummy string**, observing that logs do not contain that string. Never use a real token for leak testing.

Similarly, if a plaintext file was ever committed to Git before being encrypted with Vault, Git history may still contain the plaintext revision. Review history, repository access permissions, and rotate exposed secrets; encrypting a new commit does not erase old history.

## 14. Recommended Safety Workflow Before Running a Playbook

~~~mermaid
flowchart TD
    A["Write playbook / role"] --> B["Identify all secrets and usage sites"]
    B --> C["Store ciphertext with Vault / secret manager"]
    C --> D["Supply separate vault password, restrict permissions"]
    D --> E["Review tasks: no_log / diff / file mode"]
    E --> F["Test with dummy data on staging"]
    F --> G{"Do logs and artifacts expose data?"}
    G -- Yes --> E
    G -- No --> H["Run controlled change"]
    H --> I["Verify logs, file permissions, and retention policy"]
~~~

When needing to check impact before an actual run:

~~~bash
# Check playbook structure
ansible-playbook -i inventory.ini site.yml --syntax-check --vault-id prod@prompt

# Dry-run in an authorized environment using dummy data only
ansible-playbook -i inventory.ini site.yml --check --diff --vault-id prod@prompt
~~~

For playbooks with real secrets, `--check --diff` **does not automatically ensure output safety**. Even when sensitive tasks have `no_log`/`diff: false`, understand that callbacks, helper scripts, and target applications can have their own logging streams. Furthermore, check mode may not accurately simulate every change due to modules, permissions, or inter-task dependencies.

To verify no secret appears in logs, use only **dummy values you created**, not production tokens or passwords. After verification, embed safe callback/log settings in the pipeline and re-verify when upgrading `ansible-core` or changing collections.

### Pre-Production Checklist

| Question | If not clearly answered |
|---|---|
| Are secrets encrypted in Git and control node backups? | Reclassify storage locations and secret sources |
| Are Vault passwords managed separately from ciphertext? | Separate credentials and restrict accessing users and services |
| Have all secret-consuming tasks been reviewed for output? | Apply `no_log: true` where appropriate |
| Do tasks creating sensitive files have restricted permissions and disabled diff? | Use `mode: "0600"`, appropriate owner/group, and `diff: false` |
| Do any other scripts, callbacks, CI logs, backups, or artifacts receive plaintext? | Audit and lock down those outputs |
| Has behavior been tested against the exact deployed `ansible-core` version? | Check version and test with dummy data |
| Is there a post-incident secret rotation and revocation procedure? | Finalize before using on critical systems |

## 15. Self-Check Practice Exercises

### Exercise 1 — Label Protection Boundaries

Classify each scenario as **at rest**, **in use**, **in transit**, or **in output**:

1. A `secrets/prod.yml` file in the repository has the header `$ANSIBLE_VAULT;1.2;AES256;prod`.
2. The `app_api_token` value has just been decrypted for use in a task.
3. A module sends the token to the server over a configured SSH channel.
4. A task prints `response.json` containing the token into CI logs.
5. The token is written to `/etc/example-app/api-token` and the application on the target machine reads the file.

Hint: scenario 5 involves **data returning to storage on disk**, this time in *plaintext*, no longer Vault ciphertext. Do not just assign a label; identify the corresponding protection mechanism.

### Exercise 2 — Fix a Playbook with Leak Risks

Given the illustrative playbook:

~~~yaml
- name: Write token
  ansible.builtin.copy:
    content: "{{ app_api_token }}"
    dest: /tmp/api-token

- name: Debug token
  ansible.builtin.debug:
    var: app_api_token
~~~

Fix it for three goals: do not print the secret, restrict destination file permissions, and avoid diffs. Hint: replace `/tmp` with a managed config directory, set `owner`/`group`/`mode: "0600"`, `no_log: true`, and `diff: false` on the task; remove `debug`. Explain why printing tokens should still be removed even on newer Ansible versions with masking.

### Exercise 3 — Verify `no_log` Scope

Using the `register` example in section 6, predict the output of both tasks. Why can the second task still access the variable? If `demo_result` contained a real secret not yet registered for masking, what needs to change?

### Exercise 4 — Incident Analysis

A team uses Vault properly, yet `/etc/example-app/application.ini` containing a token has `0644` permissions on the target machine; meanwhile CI enables `--diff` and retains logs for 90 days. List **at least three leak paths** outside the repository and propose remediation for each path.

### Review Questions

1. Does Vault protect secrets in RAM after decryption?
2. Does `no_log: true` on task A automatically wipe the secret in `register` or prevent task B from printing it?
3. How does `diff: false` differ from `no_log: true`?
4. Why can a file encrypted with Vault on the control node end up as plaintext on the managed node?
5. Starting in `ansible-core 2.22`, where else is decrypted Vault content protected? Does that replace managing destination files?
6. Why should Vault passwords and ciphertext never be placed together where many people can read both?

**Answer hints:** (1) No; (2) No; (3) disables task diff versus hiding task result output; (4) target software needs real values and Ansible decrypts during copy/template as configured; (5) masking at Ansible-controlled output points, does not replace file/process management; (6) possessing both allows decrypting stored data.

## 16. Summary

- **Vault = encryption at rest**, primarily to keep ciphertext in Git and on the control node's disk.
- **Data in memory and in use can be plaintext**; Vault does not protect every process, destination file, or log.
- **`no_log: true`** hides task output within its scope; **`diff: false`** disables task diffs. Outputs from scripts, services, and external tools must still be controlled.
- **`register` preserves real values**; hiding one task's output does not automatically protect subsequent tasks.
- **`ansible-core 2.22`** adds masking of registered secrets in Ansible-controlled output, yet does not replace access controls, does not encrypt data in use, and does not protect every place data can be recorded.
- **Secrets require end-to-end lifecycle management:** creation, storage, decryption, transmission, usage, file writing, testing, rotation, and revocation.

## Official References

- [Ansible Community Documentation — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault.html): purpose of Vault and data-at-rest protection limits.
- [Encrypting content with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_encrypting_content.html): file/variable encryption, editors, and risks with plaintext copies.
- [Using encrypted variables and files](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_using_encrypted_content.html): vault IDs, password sources, and when file contents appear decrypted.
- [Logging Ansible output](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html): `no_log` and output protection mechanisms.
- [Masking secrets in Ansible output](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_secret_masking.html): `ansible-core 2.22` behavior and masking limits.
- [Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): using `--diff` and `diff: false`.

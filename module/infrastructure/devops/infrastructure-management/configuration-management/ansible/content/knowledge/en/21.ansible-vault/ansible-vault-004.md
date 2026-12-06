# Providing Decryption Passwords via Prompt or Password Client

When using Ansible Vault, you can store sensitive variables in encrypted files while managing playbooks, inventories, roles, or collections as usual. However, Ansible must have the **appropriate Vault password at the moment decryption is needed**. This password can be entered by an operator at a prompt, read from a protected file, or fetched by a **vault password client** from a secret management system.

In the **Ansible Vault** chapter of the infrastructure configuration automation path, this is essential knowledge for moving from manual operations to consistent multi-machine operations and CI/CD pipelines. This lesson focuses on **how to supply decryption password sources**, specifically the two approaches of interactive prompts and password clients; it also clarifies how they work with `--vault-id`, common errors, and security limits to understand.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish the **Vault password** from SSH passwords, `become` passwords, and application secrets stored inside encrypted content.
- Use `--ask-vault-pass` or `--vault-id dev@prompt` to enter passwords interactively.
- Explain the `--vault-id label@source` syntax and how to use multiple password sources.
- Understand the interface of a **vault password client**: receiving the Vault label when needed, reading the secret from a trusted source, and writing only the password to **stdout**.
- Know when to use `--vault-password-file`, a password client, and default configuration options.
- Verify decryption through an example you can practice on `localhost` without exposing secret values.

## 2. What Is a Vault Password Used For?

Ansible Vault encrypts **file contents** or **variable values**. When running a playbook that needs that data, Ansible must derive the decryption key from the Vault password provided by the user. If the password does not match, the encrypted data cannot be read.

Distinguish four easily confused types of information:

| Information Type | Purpose | Typical Provisioning Method |
| --- | --- | --- |
| **Vault password** | Decrypts content protected by Ansible Vault | `--ask-vault-pass`, `--vault-id`, `--vault-password-file` |
| **SSH password** | Logs into managed machines if no other method is used | `--ask-pass` or SSH authentication mechanisms |
| **Privilege escalation password** | Switches privileges via `become`/sudo | `--ask-become-pass` |
| **Application secret** | API tokens, database passwords, application keys used by the playbook | Encrypted variables/files, secret manager, or other sources |

For example: `secrets.yml` contains `database_password` encrypted with Ansible Vault. When running the playbook, you enter the **Vault password** so Ansible can read the `database_password` variable. These two values can differ and usually **should differ**. Knowing the Vault password also does not automatically grant SSH access, sudo privileges, or service access.

**Security limitation:** Vault protects data **at rest**. Once decrypted during an execution session, tasks or templates can still accidentally print secrets to logs, output, or destination files. You must manage access permissions and use `no_log: true` on tasks that could expose information.

## 3. Option 1: Entering the Password at a Prompt

The simplest way to decrypt content in a playbook with a single Vault password is:

```bash
ansible-playbook -i inventory.ini site.yml --ask-vault-pass
```

Ansible displays a terminal prompt to enter the password. With `ansible-vault`, the same option works for operations like viewing, editing, or creating encrypted content:

```bash
# View an encrypted file; decrypted content is displayed on screen.
ansible-vault view --ask-vault-pass secrets.yml

# Open encrypted file content in an editor.
ansible-vault edit --ask-vault-pass secrets.yml

# Create an encrypted file using a password entered at the prompt.
ansible-vault create --ask-vault-pass secrets.yml
```

Note: the `view` command **displays plaintext content** in the terminal/pager; only use it in an appropriate environment, avoiding shared terminals, screen recordings, or log capture.

### Using Labeled Prompts with `--vault-id`

When working across multiple environments, using labels helps clarify which password is being entered:

```bash
ansible-playbook -i inventory.ini site.yml --vault-id dev@prompt
ansible-vault view secrets-dev.yml --vault-id dev@prompt
```

General syntax:

```text
--vault-id <label>@<source>

Example:
--vault-id dev@prompt
           │    └── password source: prompt the user via terminal
           └─────── Vault label: dev
```

`dev` is just a team-chosen label, such as `staging`, `prod`, or `database`. When encrypted with a label, the Vault data header can include that label in **plaintext**, for example:

```text
$ANSIBLE_VAULT;1.2;AES256;dev
```

The label is metadata used for identification and password-source selection; it is **not a password** and not an authorization mechanism.

### `--ask-vault-pass` and `--vault-id @prompt`

All three options below can be used to prompt for a password, with differing label clarity:

| Option | Meaning |
| --- | --- |
| `--ask-vault-pass` | Prompts for a Vault password using the traditional mechanism. |
| `--vault-id @prompt` | Prompts for a password via `--vault-id` syntax without specifying a label. |
| `--vault-id dev@prompt` | Prompts for a password via terminal and associates this source with the `dev` label. |

**When to use:** prompts suit manual operations, troubleshooting, or situations where an authorized person must enter the secret directly. They are generally **unsuitable** for pipelines without an interactive terminal, as the process may fail or hang waiting for input that never arrives.

## 4. Intermediate Option: Vault Password File

Ansible can read a password from a text file:

```bash
ansible-playbook -i inventory.ini site.yml \
  --vault-password-file /secure-path/vault-password

ansible-playbook -i inventory.ini site.yml \
  --vault-id dev@/secure-path/dev-password
```

A password file typically contains **one line** with the Vault password. This is a **password source file**, distinct from an encrypted data file like `secrets.yml`.

The advantage is not having to re-enter the password on each run. However, the password file itself contains a **plaintext secret** and must be protected:

- Do not commit the password file to Git; do not copy it into artifacts, images, or shared folders.
- Grant read permission only to the account that needs to run Ansible; on Linux/Unix, set restrictive permissions such as `chmod 600` on the file.
- Do not put real passwords in command-line arguments, shell history, documentation examples, or pipeline logs.
- If the file is exposed, rotate the Vault password following governance procedures; deleting it in the latest Git commit does not remove it from repository history.

To choose cleanly between a file and a client, remember: `--vault-password-file` **can accept the path to a text file or an executable script**. When the path is an executable script, Ansible can run the script and use its stdout string as the password. The next section explains how to build a script following the dedicated convention.

## 5. Option 2: Vault Password Client

A **vault password client** is a small program invoked by Ansible to **fetch a Vault password from an external source**. That source may be an organization's secret manager, an OS keyring, or a password store configured with access permissions. The goal is to avoid storing the password directly alongside the playbook.

Execution flow:

```mermaid
flowchart LR
    A["ansible-playbook<br/>--vault-id dev@./vault-pass-client.py"] --> B["Ansible runs password client"]
    B --> C["Client selects secret by Vault ID"]
    C --> D["Keyring / Secret manager"]
    D --> E["Client writes password to stdout"]
    E --> F["Ansible attempts to decrypt Vault content"]
    F --> G["Task uses decrypted variable"]
```

### The Interface Ansible Expects

By convention supported by Ansible:

1. The script name ends with `-client` or `-client.EXTENSION`, such as `vault-pass-client.py`.
2. The file has **executable** permissions in the runtime environment.
3. The script writes **the exact password value** as a single line to **stdout**, without writing logs, banners, labels, or descriptive text to stdout.
4. The script accepts the `--vault-id <label>` argument. When invoked with `--vault-id dev@./vault-pass-client.py`, Ansible can run the equivalent of `./vault-pass-client.py --vault-id dev`.
5. If user input is required, the client's prompt should use **TTY**. Do not use stdout to print prompts because Ansible reads stdout as the password.
6. On failure, the client must return a non-zero exit code and write only diagnostic messages **containing no secrets** to stderr.

### Example Client Fetching Passwords from `pass`

The following example is for a **Linux/macOS control node with Python 3 and password-store (`pass`)** installed, GPG configured, and valid access granted. It illustrates integration with a password store; in practice, `pass` can be replaced with an internal secret manager API.

Suppose the `pass` store has two entries `infra/ansible/vault/dev` and `infra/ansible/vault/prod`, each storing the respective environment's Vault password on its **first line**. Create `scripts/vault-pass-client.py`:

```python
#!/usr/bin/env python3
"""Provide Ansible Vault passwords from pass (password-store)."""

import argparse
import subprocess
import sys


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--vault-id",
        choices=("dev", "prod"),
        required=True,
        help="Vault label whose password is requested",
    )
    args = parser.parse_args()

    # Do not concatenate arbitrary input into a shell command.
    secret_path = f"infra/ansible/vault/{args.vault_id}"
    try:
        result = subprocess.run(
            ["pass", "show", secret_path],
            check=True,
            capture_output=True,
            text=True,
        )
        password = result.stdout.splitlines()[0]
        if not password:
            raise ValueError("Empty password")
    except (FileNotFoundError, subprocess.CalledProcessError,
            IndexError, ValueError):
        print("Failed to read Vault password from password-store", file=sys.stderr)
        return 1

    # stdout contains only the password, with a trailing newline.
    print(password)
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

Grant executable permissions (Linux/macOS):

```bash
chmod 700 scripts/vault-pass-client.py
```

Once the operator has configured `pass` and stored the passwords in the store, use the client:

```bash
# Ansible invokes the script with the --vault-id dev argument.
ansible-vault view secrets-dev.yml \
  --vault-id dev@./scripts/vault-pass-client.py

# Passwords for two labels are fetched from two different entries in the store.
ansible-playbook -i inventory.ini site.yml \
  --vault-id dev@./scripts/vault-pass-client.py \
  --vault-id prod@./scripts/vault-pass-client.py
```

This example **does not create passwords inside `pass` automatically**. You must have real secrets, GPG/keyring configuration, and access permissions prepared beforehand; otherwise, the client will fail. When applying to CI/CD, prepare identity, access policies, and **non-interactive** authentication for the secret backend.

The script is designed to require an explicit `--vault-id` and reject undeclared labels. If you want to invoke the script via `--vault-password-file` in **unlabeled** mode, design the script to accept calls without `--vault-id` and intentionally select a default password source.

### Client vs. Password File: Key Differences

| Characteristic | Plaintext Password File | Password Client |
| --- | --- | --- |
| Secret source | Password string in a file on disk | Keyring/secret manager or system integrated by the client |
| How Ansible obtains it | Reads file contents | Runs executable, reads stdout |
| Interaction | Not needed if file is readable | Depends on backend and auth mechanism |
| Access management | File read permissions | Client execute permissions **and** secret backend access |
| Multi-environment organization | Multiple separate files | Client can select secrets by `--vault-id` |
| Prominent risk | Exposure of plaintext password file | Misconfigured client or logs/backend exposing secrets |

**Note:** using a password client does not automatically make the process completely secure. The script still receives the secret and passes the password into the Ansible process. Execute permissions, secret manager access, auditing, error handling, and output must all be controlled.

## 6. Multiple Vault IDs in the Same Playbook

A system may split secrets by environment or purpose. In that case, **multiple** `--vault-id` flags can be supplied:

```bash
# Fetch dev password from client, prompt for prod password in terminal.
ansible-playbook -i inventory.ini site.yml \
  --vault-id dev@./scripts/vault-pass-client.py \
  --vault-id prod@prompt
```

Key points about decryption behavior:

- Each `--vault-id` has a **label** and a **password source**.
- When encrypted content has a label matching a source, Ansible prioritizes trying the password for that matching label.
- **By default**, the label is only a **hint**: if the prioritized attempt fails, Ansible can still try other supplied passwords.
- If the content has no label or no label matches, Ansible generally tries password sources in the order declared.
- Having the same label **does not guarantee** two files were encrypted with the same password; if managed inconsistently, they may still require different password sources.

Example in `ansible.cfg`:

```ini
[defaults]
vault_id_match = True
```

The `vault_id_match = True` option (corresponding to `DEFAULT_VAULT_ID_MATCH` or `ANSIBLE_VAULT_ID_MATCH`) restricts password attempts strictly to content carrying a matching Vault ID. It makes behavior clearer when multiple passwords are supplied, though it can cause decryption errors for **unlabeled** Vault files or files with mismatched labels. Audit current encryption usage before enabling it.

**Do not mistake Vault ID for authorization:** anyone with the right password can decrypt the corresponding data using suitable tools; label matching does not replace a secret manager, IAM, or environment isolation.

## 7. Controlled Practice: Decrypting via Prompt and Client

This example uses only `localhost` and `ansible.builtin.assert`/`ansible.builtin.debug`, making no changes to target machines. You need `ansible-core` installed and an interactive terminal for the `prompt` portion.

### Step 1 — Create Demo Content and Encrypt It

In a new practice directory, create a Vault file with:

```bash
ansible-vault create --vault-id dev@prompt secrets.yml
```

Ansible prompts for a Vault password for the `dev` label, then opens an editor for you to enter illustrative YAML content:

```yaml
---
demo_api_token: "simulated-token-not-used-in-real-systems"
```

Save and close the editor. On disk, `secrets.yml` now contains encrypted text instead of plain YAML. The `demo_api_token` value is a **simulated application secret**; the Vault password you just entered is a **separate** secret used to encrypt/decrypt this file.

### Step 2 — Write a Playbook Using the Encrypted Variable

Create `site.yml` alongside `secrets.yml`:

```yaml
---
- name: Verify Vault password provisioning
  hosts: localhost
  connection: local
  gather_facts: false
  vars_files:
    - secrets.yml

  tasks:
    - name: Confirm variable has been decrypted and loaded
      ansible.builtin.assert:
        that:
          - demo_api_token is defined
          - demo_api_token | length > 0
      no_log: true

    - name: Print message without the token
      ansible.builtin.debug:
        msg: "Successfully read Vault variable."
```

First command to run:

```bash
ansible-playbook -i localhost, site.yml --vault-id dev@prompt
```

Expected outcome: Ansible prompts for the password, then runs both tasks successfully if you enter the right one. Output does not print `demo_api_token`.

You can also try:

```bash
ansible-playbook -i localhost, site.yml --ask-vault-pass
```

Under default configuration, a correct Vault password can still decrypt a file labeled `dev` because the label is only a hint. If you enabled `vault_id_match = True`, an invocation without the matching label may not match this file; use `--vault-id dev@prompt`.

### Step 3 — Run Using a Password Client

Assuming you stored **the same Vault password** for `secrets.yml` under `infra/ansible/vault/dev` in `pass`, and have `scripts/vault-pass-client.py` from section 5:

```bash
ansible-playbook -i localhost, site.yml \
  --vault-id dev@./scripts/vault-pass-client.py
```

Expected outcome: the playbook succeeds without Ansible prompting for the Vault password in the terminal; the client queries password-store. If password-store needs GPG unlocking, the backend may still prompt the user via its own mechanism. In CI/CD environments, appropriate backend authentication must be set up so the process requires no interaction.

If the client returns a password **different** from the one used when creating `secrets.yml`, Ansible cannot decrypt the file and the playbook fails. The error is not fixed by renaming the `dev` label while the content still uses the old password.

### Step 4 — Verify with `ansible-vault` Before Running Across Multiple Machines

```bash
# Test prompt password source; view demo data only.
ansible-vault view --vault-id dev@prompt secrets.yml

# Or verify the client provides the right password.
ansible-vault view --vault-id dev@./scripts/vault-pass-client.py secrets.yml
```

Only view real secret files where displaying content is permitted; avoid taking screenshots, copying output into issues, or sending it to logging systems.

## 8. Setting Default Password Sources Without Embedding Secrets in Playbooks

If an environment always uses one password source, you can configure the path to the **client** (or password file) in `ansible.cfg`:

```ini
[defaults]
vault_password_file = ./scripts/vault-pass-client.py
```

However, the sample client in section 5 **requires a mandatory label**, so **do not use this setting directly** with the sample script. That setting only works if you implement a client that accepts calls without `--vault-id` and safely determines a default password source. For the sample script, prefer passing `--vault-id dev@./scripts/vault-pass-client.py` explicitly.

Labeled sources can be configured in `ansible.cfg`:

```ini
[defaults]
vault_identity_list = dev@./scripts/vault-pass-client.py, prod@./scripts/vault-pass-client.py
```

The `vault_identity_list` option is equivalent to supplying multiple default `--vault-id` arguments. You can also configure it via the `ANSIBLE_VAULT_IDENTITY_LIST` environment variable per Ansible conventions. Paths and backend authentication must align with the **working directory**, runtime, and execution identity on the control node/pipeline.

These configuration values are only **paths or references to password sources**; they are not the password content itself. Never place plaintext passwords in `ansible.cfg`, container images, CI output, or publicly logged environment variables.

## 9. Common Troubleshooting

| Symptom | Possible Cause | Checks to Run |
| --- | --- | --- |
| Playbook reports no Vault secret found | Password source not supplied, misconfigured, or client cannot be read/executed | Check `--ask-vault-pass`/`--vault-id` and source permissions |
| Password entered, but decryption fails | Password mismatch, file encrypted with another password, or label mismatch when `vault_id_match` is enabled | Check label, source, and test `ansible-vault view` on demo data |
| Client reports missing `--vault-id` | Using a client that requires a label with `--vault-password-file` or without passing a label | Switch to `--vault-id dev@path/to/client` or design a safe default |
| Client execution denied | Missing executable permission/shebang, missing Python, or missing backend dependencies | Check file permissions, runtime, and secret store |
| Client produces stdout, yet decryption still fails | Stdout contains logs/banners, returned wrong secret, empty secret, or wrong password | Ensure stdout has only one password line; send diagnostics to stderr without printing secrets |
| Manual run works, CI fails | Missing TTY, wrong working directory, CI not granted secret manager access, or backend demands interaction | Use runner credentials, verify paths, and use non-interactive authentication |
| Both `dev` and `prod` passwords supplied, yet still fails | Missing source, duplicate labels, or assuming labels are strict bindings | Cross-check labels and passwords used during encryption; inspect `vault_id_match` |
| Data exposed after successful decryption | Debug/template/log/diff task printed secret | Review tasks, `no_log`, and log collection policies |

When troubleshooting, never `echo` passwords to the terminal, send passwords in chat/tickets, or turn on verbose logging that saves secrets into artifacts. To verify a client, check its exit code, permissions, and use a test Vault file instead of real secrets.

## 10. Best Practices in Multi-Machine Operations

1. **Establish clear secret boundaries.** Vault passwords decrypt data on the control node; SSH, sudo, and application access are still administered independently.
2. **Prefer prompts for attended tasks.** `--vault-id env@prompt` makes labels explicit and avoids saving plaintext Vault passwords on disk for one-off runs.
3. **Prefer password clients for automation.** Let CI/CD fetch the exact secret based on runner identity and environment label; apply least privilege, enable backend auditing, and handle rotation procedurally.
4. **Keep multiple environments separated.** Supply `dev`/`prod` from appropriate sources, and consider `vault_id_match = True` if data is consistently labeled.
5. **Prevent the client from leaking secrets.** Passwords must only be passed via stdout to Ansible; logs, tracebacks, stderr, and pipeline output must not contain secrets.
6. **Limit post-decryption exposure.** Use `no_log: true` on tasks with secrets; review `--diff`, templates, error messages, and artifacts. `--check`/`--diff` are change-inspection tools, not secret-hiding mechanisms.
7. **Test against a small inventory first.** Use `--syntax-check`, test on staging, and use `--limit` during actual deployment playbooks. Do not put real secrets in examples or repositories.
8. **Prepare a rotation plan.** When changing a Vault password, re-encrypt affected content (such as with `ansible-vault rekey`), update the source the client reads from, and verify playbooks that consume the secrets.

## 11. Self-Check Questions

**Question 1.** Which command prompts interactively for the password of content labeled `prod`?

A. `ansible-playbook site.yml --ask-become-pass`  
B. `ansible-playbook site.yml --vault-id prod@prompt`  
C. `ansible-playbook site.yml --tags prod`

**Answer:** B. `--vault-id prod@prompt` attaches a prompt password source with the `prod` label. `--ask-become-pass` is for privilege escalation; tags filter tasks.

**Question 2.** When Ansible runs `--vault-id dev@./scripts/vault-pass-client.py`, what information does the client receive to select the secret?

**Answer:** For a client following the `-client.py` convention, Ansible passes the `--vault-id dev` option; the client uses the label to fetch the corresponding password and prints only the password to stdout.

**Question 3.** Why is a script that prints `"Vault password: abc"` to stdout usually unusable?

**Answer:** Ansible reads stdout as the password value. Descriptive text becomes part of the string, making the password wrong. Diagnostic messages must go to stderr and must not contain the password.

**Question 4.** If a Vault file carries the `dev` label but you supply the right password under the `other` label, will Ansible always reject it?

**Answer:** Not necessarily. By default, labels are hints; Ansible may try supplied passwords. When `vault_id_match = True` is enabled, only a source with a matching label is used for labeled data.

**Question 5.** If a pipeline has no TTY and needs to decrypt a production Vault file, what should you do?

**Answer:** Set up a password client or another secret source that works non-interactively, authorized by the runner's identity; use `--vault-id prod@...` and control the secret backend, logs, and runtime environment. Do not add real passwords directly into playbook files or command lines.

## 12. Key Takeaways

- **`--ask-vault-pass`:** enter the Vault password directly when Ansible prompts.
- **`--vault-id dev@prompt`:** also interactive entry, but associates the source with the `dev` label.
- **`--vault-password-file <file>`:** reads the password from a file or a compatible executable script; plaintext files must be protected.
- **`--vault-id dev@<password-client>`:** Ansible invokes the client, which can receive `--vault-id dev`, retrieve the secret, and return **a single line containing the password via stdout**.
- **Vault IDs are hints by default**; `vault_id_match = True` can be used once labels are standardized.
- **Encryption at rest does not replace runtime data protection**: manage access permissions and prevent tasks/logs from exposing secrets.

### References

- [Ansible Documentation — Using encrypted variables and files](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_using_encrypted_content.html): `--ask-vault-pass`, `--vault-id`, multiple passwords, and default configuration.
- [Ansible Documentation — Managing vault passwords](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_managing_passwords.html): client scripts, labels, storing password sources, `vault_id_match`.
- [Ansible Documentation — Encrypting content with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_encrypting_content.html): distinguishing encrypted files and encrypted variables.
- [Ansible Documentation — Configuration Settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): `vault_password_file`, `vault_identity_list`, `vault_id_match`.
- [Ansible Documentation — ansible-vault CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-vault.html): `create`, `view`, `edit`, and `rekey`.

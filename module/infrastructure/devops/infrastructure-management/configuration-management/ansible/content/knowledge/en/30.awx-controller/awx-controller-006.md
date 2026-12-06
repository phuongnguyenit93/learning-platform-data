# Accepting Inputs via Surveys or Allowed Launch-Time Variables

In Ansible AWX and Automation Controller, the same **Job Template** can be reused across many deployments with varying inputs: a release tag to deploy, a staging region, a confirmation flag, or configuration parameters. Editing playbooks or inventories directly before every run causes hard-to-track drift across environments. **Surveys** and **Prompt on Launch** capture inputs at *launch time*, while playbooks, projects, inventories, credentials, and execution environments stay consistently governed.

A key goal of this lesson in the **AWX and Controller** chapter is distinguishing:

- **Survey:** a structured form with questions and predefined variable names for the operator to fill in or pick. This provides a clear, guided, constrained input contract.
- **Prompt on Launch → Variables:** lets the launcher supply additional **extra variables** at launch time, offering broader flexibility that requires careful governance.
- **Launch and resource permissions:** determined by AWX/Controller permissions, inventories, credentials, projects, job templates, and deployment policies; **never granted by survey names or variable names themselves**.

This guide builds a simple staging Job Template, designs a survey, verifies how variables are permitted via API calls, uses `ansible.builtin.assert` to validate data inside the playbook, and manages risks when operating across multiple hosts. The steps describe common UI behavior; exact field names may vary slightly between AWX and Automation Controller versions.

## 1. Which inputs does a Job Template receive?

A Job Template typically combines several sources:

| Source | Role | Should the launcher be allowed to change it? |
| --- | --- | --- |
| **Project / Playbook / revision** | Identifies the automation code to execute. | Usually fixed and changed via review; branch override only when truly needed. |
| **Inventory** | Identifies target hosts and host groups. | Fix for sensitive jobs; enable Prompt on Launch only with strict permission bounds. |
| **Credentials** | Provides SSH/API/secrets to the job. | Avoid opening freely; launcher must hold valid credential usage rights. |
| **Execution Environment** | Supplies Ansible, collections, and controller dependencies. | Pin a tested image for the job. |
| **Template variables / inventory variables** | Default Ansible configuration. | Understand precedence and override exposure. |
| **Survey answers** | Inputs defined via questions and variable names. | Ideal for curated, pre-designed choices. |
| **Extra variables allowed by Prompt on Launch** | Values supplied at launch outside survey questions. | Enable only when operators genuinely need to pass non-survey variables. |
| **Limit / Tags / Job Type / Verbosity…** | Adjusts scope and execution mode per Prompt on Launch field. | Review each prompt individually; do not conflate them with `extra_vars`. |

**Inventory, credentials, project, and limit are not survey variables merely because they appear on the Launch screen.** They are launch options governed by their own Job Template permissions and prompt rules. A survey question asking `target_environment` does not automatically switch AWX's inventory to production; changing the inventory must come from job configuration or an allowed launch-time inventory prompt.

### Data flow from launcher to playbook

```mermaid
flowchart TD
    A["Job Template: project, playbook,<br/>inventory, EE, credentials"] --> D["Launch job"]
    B["Survey: questions mapped to variable names"] --> E["Accepted extra_vars"]
    C["Prompt on Launch: Variables<br/>(if enabled)"] --> E
    E --> D
    D --> F["Ansible playbook runs in EE"]
    F --> G["assert: validate input"]
    G -->|Valid| H["Execute tasks on selected inventory"]
    G -->|Invalid| I["Job fails before changes"]
```

AWX/Controller decides which values are accepted at launch time; Ansible then evaluates and uses them according to **variable precedence**. These are two separate control layers.

## 2. Comparing Surveys with Prompt on Launch → Variables

| Criterion | Survey | Prompt on Launch for Variables |
| --- | --- | --- |
| Input format | Questions with labels, descriptions, types, and choices. | Freeform extra variables/YAML box, or values passed via API/automation tools. |
| Expected variable names | Each question binds to one specific `variable`, e.g., `release_id`. | Can pass arbitrary variable names depending on template config and platform version. |
| User experience | Guided and friendly for operators who do not want to edit YAML. | Flexible yet typo-prone and harder to review without an input contract. |
| Built-in constraints | Required flag, question type, choice lists, min/max length or value depending on type. | No per-key schema constraints like a survey question. |
| Impact on Ansible | Answers become input variables at extra-vars precedence. | Accepted values also become extra vars. |
| Risks | Users can still submit business-invalid data; passwords may leak if tasks print them. | Can override unexpected variables and alter playbook behavior if left too broad. |

**Important rule:** When a survey is enabled, variables **defined by the survey** can be passed to the Job Template as launch inputs even when **Prompt on Launch for Variables** is off. Allowing survey variables **does not mean allowing arbitrary extra var names**. Whether non-survey variables are accepted depends on the Prompt on Launch for Variables flag and Controller settings.

When launching via API, a submitted field that is **not permitted by the Job Template** may be ignored rather than applied. Always inspect the launch response (including `ignored_fields` if present), inspect the job, and test on your running version; **never assume HTTP success means every input was accepted**.

### A survey is an input form, not an access control system

A `deployment_environment` question offering `staging` does not restrict access to production hosts if the Job Template itself uses a production inventory and credentials. Conversely, an operator allowed to launch a staging job cannot gain access to production credentials or inventory simply by typing `production` into a survey field.

Real access control must be configured on **organizations/teams/users, roles, and permissions on Job Templates, Inventories, Credentials, and Projects**, alongside proper approval/CI gates. Survey choice lists reduce UI mistakes; **they do not replace RBAC, system policy, or playbook input validation**.

## 3. Scenario: deploying a notice file on staging

Suppose an operations team wants a shared job to write a public notice file onto lab/staging machines. Operators may choose the **release ID** and **test region**, yet must not use this job to target production.

The Job Template configuration locks down:

- **Project:** Git-managed and reviewed Ansible repository.
- **Playbook:** `site.yml`.
- **Inventory:** staging host group configured by an administrator.
- **Credential:** SSH account scoped strictly to staging.
- **Execution Environment:** tested Ansible image and dependencies.
- **Survey:** `release_id`, `deploy_region`.
- **Prompt on Launch → Variables:** **disabled** to block non-survey variables.
- **Prompt on Launch → Inventory/Credentials:** **disabled** in this example to prevent switching targets or credentials out of scope.

This job only writes to `/var/tmp` and holds no secrets. In real applications, replace the task with a verified deployment role; the input capture and validation pattern stays the same.

### 3.1. Staging inventory

**`inventory.ini`**:

```ini
[staging]
stg-app-01.example.internal ansible_user=automation
stg-app-02.example.internal ansible_user=automation
```

Hostnames and users are illustrative; use test hosts you are authorized to manage. If using dynamic inventory in AWX, the `staging` group must still be verified via actual synced data, never derived from a user-supplied string.

### 3.2. Playbook accepting controlled inputs

**`site.yml`**:

```yaml
---
- name: Test AWX survey on staging group
  hosts: staging
  gather_facts: false
  serial: 1

  vars:
    allowed_regions:
      - hcm
      - hn

  pre_tasks:
    - name: Verify release ID format
      ansible.builtin.assert:
        that:
          - release_id is defined
          - release_id is string
          - release_id is match('^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$')
        fail_msg: "release_id must be a safe string of 1–40 characters"

    - name: Restrict allowed staging regions
      ansible.builtin.assert:
        that:
          - deploy_region is defined
          - deploy_region in allowed_regions
        fail_msg: "deploy_region must be hcm or hn"

  tasks:
    - name: Write public notice file from validated inputs
      ansible.builtin.copy:
        dest: /var/tmp/awx-survey-demo.txt
        content: |
          Managed by Ansible AWX
          Release: {{ release_id }}
          Region: {{ deploy_region }}
        mode: "0644"
```

The `assert` checks execute **before writing the file**, rejecting invalid values even when the job is triggered via API, webhook, or outside the survey UI. The regex constrains `release_id` characters to avoid control characters, spaces, and path separators; `deploy_region` enforces an allowlist.

**Do not mistake `assert` for an authorization boundary.** `allowed_regions` is an Ansible variable in this example; if a job permits **arbitrary extra vars**, a launcher could try overriding that variable too. For sensitive actions, actual authority must be enforced by inventory, credentials, RBAC, Job Template settings, approvals, and policies outside the playbook. Never build production security solely on an overridable playbook variable.

This example writes only public data. For passwords, private keys, or API tokens, use credentials/secret managers or Ansible Vault, avoid `debug`, and apply `no_log: true` properly.

### 3.3. Pre-testing before creating the Job Template

On a control machine with valid Ansible, inventory, and SSH:

```bash
# Parse playbook without modifying hosts
ansible-playbook -i inventory.ini site.yml --syntax-check

# Confirm target host group
ansible-playbook -i inventory.ini site.yml --list-hosts

# Preview changes with permitted inputs
ansible-playbook -i inventory.ini site.yml \
  -e release_id=2026.12.01-rc1 \
  -e deploy_region=hcm \
  --check --diff \
  --limit stg-app-01.example.internal

# Run for real on one staging host after checks
ansible-playbook -i inventory.ini site.yml \
  -e release_id=2026.12.01-rc1 \
  -e deploy_region=hcm \
  --limit stg-app-01.example.internal
```

CLI `-e`/`--extra-vars` holds highest precedence. This local run verifies the playbook handles variables properly, **yet does not prove AWX has configured the survey or launch permissions accurately**; you must re-test through the actual Job Template. `--check --diff` has module limitations and can print sensitive info if run against sensitive data.

## 4. Designing the survey in the Job Template

After creating the Project, Inventory, Credential, and Execution Environment, create a Job Template pointing to `site.yml`, open the **Survey** section (or equivalent Controller survey editor), enable surveys, and define questions with clear variable names:

| Property | Question 1 | Question 2 |
| --- | --- | --- |
| Prompt label | "Release ID to verify?" | "Staging region?" |
| Description | Example `2026.12.01-rc1`, no spaces. | Select the target region for this job. |
| Variable | `release_id` | `deploy_region` |
| Type | **Text** | **Multiple Choice (single select)** |
| Required | Yes | Yes |
| Default | None, or a reviewed value. | `hcm` if aligned with policy. |
| Options / constraints | Length 1–40 chars, if UI version supports limits. | `hcm` and `hn`, one choice per line. |

Survey question types commonly include text, textarea, password, single/multiple select, and numeric types depending on version. Do not assume every type produces the same Python/YAML type: multi-select can yield a list, while the string `"false"` differs from boolean `false`.

**Why pick clear variable names?** Names like `release_id`/`deploy_region` directly state business intent, making logs readable and `assert` checks clear. Avoid generic names like `config` or `env` that can easily collide with variables already used by roles or inventories.

### Required fields, defaults, and empty values

With surveys, `Required` reduces missing-input mistakes in the UI, yet **you should not rely solely on the form**. Depending on question type and Controller version, an omitted optional field may be unset or carry an empty representation; the playbook should explicitly define behavior for **undefined**, empty strings, `null`, and defaults.

If an input is mandatory for business logic, mark it **Required** in the survey **and** enforce it in the playbook via `assert`. If optional, use `default` intentionally and test blank-input cases. For secrets, never put sensitive defaults in surveys or source code.

### Never treat choices as an access-control list

Choices `hcm`/`hn` prevent operators from typing arbitrary strings in the UI. Yet if AWX resource permissions are overly broad, an API client or anyone permitted to edit the Job Template could change input constraints. Therefore, **critical boundaries must be enforced by permissions and the execution environment**, then reinforced in code. Surveys are not a firewall between staging and production.

## 5. How extra vars are permitted at launch time

Survey inputs and extra vars both arrive in Ansible as variables usable via `{{ release_id }}`. However, Controller does not accept all variables passed to a Job Template in the same way.

### Case A — Survey enabled, Prompt on Launch for Variables disabled

Suppose the survey defines `release_id` and `deploy_region`, while **Prompt on Launch → Variables = off**.

- Operators can answer the enabled survey questions.
- API launches can pass variables matching survey variable names per platform rules.
- Arbitrary variables such as `ansible_become`, `target_inventory`, or `allowed_regions` are **not automatically accepted** just because the caller holds Launch rights.
- Read the API response and job details to confirm which fields were accepted; never rely on assumptions.

This is the recommended setup for the lab because required inputs are narrow and neatly modeled as questions.

### Case B — Prompt on Launch for Variables enabled

When **Variables** is enabled under Prompt on Launch, callers can supply extra vars outside the survey list. This helps with general-purpose playbooks or workflows run by trusted operators, yet widens the control surface.

For example, a caller could pass `allowed_regions` or an internal role variable never meant to be public. **Ansible extra vars carry very high precedence**, overriding play, role defaults, `group_vars`, and `host_vars`. Consequently:

1. Never turn on arbitrary variables on a production template merely to save time creating survey questions.
2. Define an input variable contract and classify which variables may be overridden.
3. Grant Launch/Modify permissions carefully; only approved users or service accounts should run sensitive jobs.
4. Restrict and verify **Inventory**, **Credentials**, **Limit**, and target access independently.
5. Use assert/validation or a policy gate outside extra vars for dangerous parameters.

### Variable precedence affects both security and correctness

Suppose inventory declares:

```yaml
---
release_id: "2026.11.30.1"
deploy_region: hcm
```

If the survey passes `release_id: "2026.12.01-rc1"`, Ansible uses the Controller-accepted extra var rather than the inventory value. This is expected **variable precedence**, not an AWX bug.

Because extra vars override almost everything, **never define an authorization-like variable such as `is_production_admin` and treat it as immutable** if callers can supply extra vars of the same name. Real authority must live in Controller, the credential store, governed inventories, and approval processes—not merely a Jinja2 expression.

## 6. Launching from the UI and observing results

After enabling the survey, saving the Job Template, and clicking **Launch** (or equivalent launch action), the operator:

1. Confirms Job Template name, **Inventory**, **Project/Playbook**, Credential, and Execution Environment.
2. Enters `release_id = 2026.12.01-rc1` and picks `deploy_region = hcm`.
3. Reviews any other Prompt on Launch fields **if enabled on the template**.
4. Launches and checks the job ID, inventory/host summary, received inputs, and `successful`/`failed` status.
5. Inspects logs for `assert`, `copy`, recap, and verification evidence on the staging host.
6. Re-runs with identical values on the same host to observe idempotency for the managed file.

**Never infer from "successful" that production is deployed, or that the exact right version and data are live simply because the job exited 0.** Reading and verifying real target state remains mandatory, especially for services, applications, and sensitive data.

### What to inspect in job details

- Which project **revision** and **execution environment** did the job actually use?
- Were the inventory and host limit scoped accurately to staging?
- Which survey answers became effective input values?
- Were there any `assert` failures, `unreachable` hosts, `skipped` tasks, or `failed` tasks?
- Did expected changes occur, and did the second run yield `changed=0` for converged resources?

Do not dump entire `hostvars` or `extra_vars` to job stdout for debugging, as they may contain secrets or sensitive data. Log only necessary non-sensitive fields.

## 7. Launching via API: the same input permission rules apply

AWX and Controller typically expose REST API v2. For a Job Template with ID `42`, endpoints generally look like:

```text
GET  /api/v2/job_templates/42/launch/
POST /api/v2/job_templates/42/launch/
```

**GET** inspects launch metadata, which fields can or must be prompted, and current credential/password requirements. Responses depend on Controller version and Job Template settings. **POST** spawns a job from the template with accepted values.

Illustrative **POST payload** (`extra_vars` formatted as an escaped JSON string, supported by the AWX API):

```json
{
  "extra_vars": "{\"release_id\": \"2026.12.01-rc1\", \"deploy_region\": \"hcm\"}"
}
```

This is a request payload example, **not advice to store credentials in Git JSON files**. Clients must authenticate to Controller using organization-issued tokens or credentials over secure channels. Some SDKs/API versions serialize data differently; check your deployed endpoint schema and test on staging.

With the lab's survey config, the API caller should submit only the two published variables. If it also sends `allowed_regions` while **Prompt on Launch for Variables is off**, never assume that value takes effect. Inspect `ignored_fields` or equivalent fields in the response (when provided by the API) alongside actual job inputs.

### HTTP success does not mean all fields were applied

Suppose a client sends:

```json
{
  "extra_vars": "{\"release_id\": \"2026.12.01-rc1\", \"deploy_region\": \"hcm\", \"unexpected_override\": \"yes\"}"
}
```

Here, `unexpected_override` is **not defined in the survey**. If Prompt on Launch for Variables is disabled, Controller may ignore or reject unauthorized inputs depending on field/version; the client must handle this explicitly and never proceed assuming the variable reached Ansible.

A reliable API launch flow:

1. Identify the exact Job Template ID and inspect published launch requirements.
2. Build the payload containing only variables allowed by the template.
3. Submit the request using an identity granted Launch permission.
4. Inspect the response, any warnings/ignored fields, and the created job ID.
5. Poll job status until terminal, checking host results and post-conditions.
6. Write an audit trail of the deployment decision without storing plaintext secrets.

Distinguish HTTP 200/201/202 from the endpoint against the final Ansible job status. **A successful job-creation request does not mean the playbook succeeded.**

## 8. Multi-layer validation: UI, controller, playbook, and infrastructure

Survey answers enter the automation pipeline; if they influence filenames, image tags, host addresses, commands, or API calls, treat them as **untrusted external input**, even from internal accounts.

| Layer | Control example | Limitation |
| --- | --- | --- |
| **Survey UI** | Text, required, choices `hcm`/`hn`, length bounds. | Not an access control mechanism; does not replace runtime validation. |
| **Controller Launch** | Accepts only enabled survey/Prompt on Launch fields; Job Template RBAC. | Unaware of internal playbook business rules. |
| **Playbook** | `ansible.builtin.assert` checks types, regex, allowlists. | If callers can override guard variables too, guards cannot act as privilege boundaries. |
| **Inventory & Credentials** | Lock staging inventory and staging-only accounts. | Must govern template/inventory edit permissions, not just launch rights. |
| **Deployment process** | Approvals, maintenance windows, canary, auditing, rollback. | Cannot be replaced by a boolean survey answer. |
| **Managed node** | SSH/`become`, filesystem permissions, network policy. | Hosts must enforce proper permissions and state; UI offers no guarantee. |

### Never pass survey values into unchecked shell commands

Example **to avoid**:

```yaml
- name: Dangerous example, do not use
  ansible.builtin.shell: "deploy-tool --release {{ release_id }}"
```

Interpolating input directly into shell strings risks metacharacter interpretation or unintended commands. Prefer declarative Ansible modules, clearly separated arguments, or `ansible.builtin.command` with `argv` when calling external binaries is unavoidable:

```yaml
- name: Illustrative argument passing without a shell
  ansible.builtin.command:
    argv:
      - /usr/local/bin/deploy-tool
      - --release
      - "{{ release_id }}"
  changed_when: false
```

This snippet **only illustrates `argv` structure**, not a full deployment task: `deploy-tool` must exist, and `changed_when: false` applies only if the command truly makes no system changes. If the binary actually deploys or modifies resources, declare accurate `changed_when` logic and verification; never mask real changes with `false` to prettify results.

Even with `argv`, inputs still need validation against business contracts and must target only authorized resources.

### Never treat a survey password field as a secret manager

Surveys offer a **Password** type that masks input in the UI. Yet once passed into a playbook, a task can still accidentally print it to logs, files, command arguments, or error tracebacks. For long-lived credentials or production secrets, prefer **Controller Credentials**, secret management integrations, and Ansible Vault per policy; set `no_log: true` on tasks requiring output protection.

Never enter secrets in question descriptions, defaults, job names, release labels, or Git commit messages. Choosing the Password type alters input masking/storage; **it neither grants authorization nor guarantees all downstream logs are redacted**.

## 9. Workflow surveys and differences from Job Templates

Some systems use **Workflow Job Templates** to chain jobs: input validation, build, staging deploy, approval, and production rollout. Workflows can also expose surveys or extra vars at launch, yet **variable propagation across nodes**, child template Prompt on Launch settings, credentials, and inventory scopes must be verified on your running Controller version.

Never assume a workflow-level survey automatically passes every extra var to all child nodes, or that a staging node gains production deploy privileges. Design explicit contracts per step:

- **Validate** node checks inputs and confirms the release/target appears on an approved list.
- **Staging** node holds only staging inventory/credentials.
- **Approval** node requires authorized human confirmation before sensitive changes.
- **Production** node uses dedicated production job templates/inventories/credentials with policy and auditing.

When passing variables from a workflow down to jobs, verify **what values were actually received and their precedence**, rather than guessing from survey labels or UI fields.

## 10. Testing input cases and access permissions

Build an input test suite before publishing a Job Template:

| Test case | Input / condition | Expected outcome |
| --- | --- | --- |
| **Valid** | `release_id=2026.12.01-rc1`, `deploy_region=hcm`. | Survey accepts; `assert` passes; runs against staging inventory. |
| **Missing required** | Omit `release_id`. | UI prompts for input; if reaching runtime, `assert` fails before writing file. |
| **Invalid format** | `release_id=../production`. | Regex rejects; file-writing task does not run. |
| **Outside allowlist** | `deploy_region=prod`. | Choice question disallows it; if reaching runtime, `assert` fails. |
| **Non-survey variable** | Send `unexpected_override=yes` via API with Variables Prompt on Launch off. | Not applied; inspect response and job input. |
| **Variables Prompt on Launch on** | Submit non-survey variable with an authorized account. | Verify whether accepted and inspect extra-vars precedence impact. |
| **Unauthorized user** | User lacking Launch permission on Job Template. | Controller blocks job creation, regardless of survey data. |
| **Disallowed resource** | Attempt swapping to production inventory/credential while those prompts are off. | Cannot alter job resources via launch input; verify response. |
| **Host error** | SSH unreachable on staging host. | Job reports `unreachable`; do not mark deployment successful. |
| **Re-run** | Same release, region, and inventory. | `copy` task typically reports `changed=0` if file is already intact and unchanged externally. |

For API tests, use a **staging Controller**, test accounts, and test credentials—never production secrets. Inspect both the API response and job/host outcomes, not merely whether the launch HTTP request succeeded.

## 11. Troubleshooting common errors

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| Survey does not appear at Launch | Survey disabled, contains no questions, or Job Template unsaved. | Check Survey configuration on the exact template and UI version. |
| Playbook reports `release_id is undefined` | `variable` name mismatch, blank optional question, or survey inactive. | Compare variable names, Required flags, and received job inputs; add validation. |
| API sends variable yet job ignores it | Non-survey key, Variables Prompt on Launch disabled, ignored field, or precedence. | Inspect launch config, `ignored_fields`/response, and accepted job extra vars. |
| Inventory variable overridden unexpectedly | Survey or extra vars hold higher precedence than normal variables. | Rename, narrow input permissions, disable arbitrary variables if unneeded. |
| Survey choices valid yet job hits wrong hosts | Template Inventory, Limit, or Credentials misconfigured or over-prompted. | Lock template inventory/credentials; review hosts with `--list-hosts` and RBAC. |
| Job reports successful yet file is wrong | Task skipped, wrong `hosts`/`when`, wrong path, or missing post-condition check. | Add `stat`/`slurp`/`assert` or appropriate business checks. |
| Survey password appears in logs | Task prints variable, module error, or command args leak value. | Revoke/rotate exposed secret, fix task, use credential store and `no_log`. |
| Job created yet cannot run | Missing credentials, unreachable host, EE missing collection, or runtime permissions. | Check project sync, EE, inventory, SSH/`become`, and job permissions. |
| Workflow survey populated yet child node misses it | Extra-vars propagation rules, child template settings, or prompt policies differ. | Inspect per-node data and workflow variable contract. |

### Isolate the exact layer

Failures can occur across four layers: **survey UI**, **launch API/permissions**, **Ansible variable precedence**, or **managed-node state**. Isolate the failing layer before tweaking survey definitions or loosening permissions. Enabling Prompt on Launch on every field is **rarely the right fix** when the true cause is a typoed key, missing credential, or playbook bug.

## 12. Checklist before putting a survey-enabled Job Template into operation

- [ ] Project, Git revision, Playbook, and Execution Environment have been reviewed.
- [ ] Inventory and Credentials are scoped to the right environment with least privilege.
- [ ] Launch and Modify permissions are assigned via RBAC according to real roles.
- [ ] Survey prompts only for parameters operators are authorized to adjust.
- [ ] Survey variable names are explicit and do not accidentally shadow control variables.
- [ ] Type, Required, choices, defaults, and input limits are verified.
- [ ] When arbitrary variables are unneeded, **Prompt on Launch for Variables is disabled**.
- [ ] Other Prompt on Launch options (inventory, credentials, limit, branch…) are reviewed individually.
- [ ] Playbook enforces `assert`/allowlists/regex and rejects bad input before state changes.
- [ ] Inputs are never interpolated directly into shell commands; users cannot pick production solely via a survey variable.
- [ ] Secrets use Credentials/Vault/secret managers per policy; logs and tasks are protected.
- [ ] API clients inspect ignored fields, job IDs, job outcomes, and post-conditions.
- [ ] Tested valid, missing, wrong-type, unauthorized, non-survey variable, and unreachable-host cases.
- [ ] Verified real state on a staging host and confirmed idempotency on re-run within managed scope.
- [ ] Audit trail, approval gates, and rollback procedures exist for real application deployments.

**Key takeaway:** Surveys provide a clear, question-based input contract; Prompt on Launch for Variables adds flexibility to pass extra vars at run time; Controller decides **which inputs are accepted**, while Ansible handles **variable precedence and behavior**. Neither mechanism replaces resource access control, secret management, or state verification. With controls in place at each layer, DevOps teams can safely reuse Job Templates across many hosts while keeping reviews, risk bounds, and per-run traceability intact.

### Official documentation

- [AWX User Guide — Job Templates, Surveys and Prompt on Launch](https://ansible.readthedocs.io/projects/awx/en/latest/userguide/job_templates.html)
- [AWX User Guide — Job details and launching jobs](https://ansible.readthedocs.io/projects/awx/en/latest/userguide/jobs.html)
- [AWX API Reference](https://ansible.readthedocs.io/projects/awx/en/latest/rest_api/)
- [Ansible — Using variables and variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — Understanding variable precedence](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — ansible.builtin.assert](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)

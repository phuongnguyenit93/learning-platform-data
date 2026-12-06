# Packaging an Execution Environment and Running the Same Content on a Control Platform

> **Chapter:** Hands-on Practice  
> **Module:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — automating infrastructure configuration with inventory, connections, playbooks, modules, and Jinja2 variables; organizing roles and collections, protecting secrets with Vault, previewing changes, and operating multiple machines consistently.

## 1. Practice Prompt: Same Git, Same EE, Two Execution Targets

A Platform team wants to move from running `ansible-playbook` manually on laptops to centralized execution via **AWX/Automation Controller**. Before granting permissions to modify many machines, the team must prove that:

1. A **Git-managed playbook and role** runs via Ansible on a laptop **inside an Execution Environment (EE) container**, independent of Python libraries installed on the laptop.
2. The **exact same repository**, at the **same Git revision**, loads as a Project in AWX/Controller.
3. AWX/Controller uses the **exact same tested EE image**, identical inputs, and runs the same playbook.
4. Business verification outputs match; read-only tasks report zero unexpected changes.
5. Operators can prove from Job Details which playbook, EE, and inputs actually ran, rather than trusting a **Successful** badge alone.

This lab uses a **safe `localhost`-only target**. Under `connection: local` inside an EE, `localhost` refers strictly to the **container running Ansible**, not the laptop OS or the AWX server. We intentionally verify static data and a collection plugin so results do not depend on the physical host's filesystem or OS.

An **optional extension branch** then runs a separate read-only playbook against a Linux managed node using the same EE, illustrating the boundary between controller-side tests and real target checks.

### Deliverables

| Deliverable | How It Is Verified |
|---|---|
| Git repository `ansible-ee-lab` | Playbook, role, inventory, and EE definition tracked by commit |
| `execution-environment.yml` (Builder v3) | `ansible-core`, runner, collection, Python library, and base OS versions pinned with provenance |
| EE image `localhost/ansible-ee-lab:v1` | Image executes the playbook inside a container |
| Image in an approved registry | AWX execution nodes can pull the image by digest |
| Project, Inventory, EE, and Job Template in AWX | A Job runs `verify.yml` from the Project using that EE |
| Two verification logs (local and AWX) | Both show `CONTRACT_OK`, `changed=0`, and matching revision/digest |
| Access and rollback checklist | No secrets in image or repo; clear ownership and failure workflow |

**Safety scope:** The core exercise calls no cloud APIs, modifies no production hosts, and needs no Machine Credential. Never practice directly on production. The optional remote extension applies strictly to authorized Linux lab machines.

## 2. Preparation: Tools, Permissions, and Defining "Same Content"

### 2.1. Environment Prerequisites

**Build/development workstation** needs:

- Linux with Podman or Docker authorized for use. Examples use **Podman**.
- Python with compatible `ansible-builder` 3.x and `ansible-navigator`. Exact versions should be chosen and tested by your team.
- Connectivity to approved base image registries, Python package indexes, and Ansible Galaxy/Automation Hub.
- Git and push access to a Git server reachable by AWX.
- A container registry readable by both the build host and AWX execution nodes, with push rights for the publisher.
- Permissions to create a Project, Inventory, Execution Environment, and Job Template inside a **lab** organization or workspace in AWX/Automation Controller.

**AWX/Controller** must already be operational with adequate execution node capacity, image pull rights, and access to Git/the registry. This guide **does not cover installing AWX, opening firewalls, or granting production Administrator rights**. If no registry is available yet, complete the build/local portion and document AWX steps as a checklist; never expect a `localhost/...` tag to be pullable by AWX on another machine.

Verify available tools on your workstation:

~~~bash
podman --version
ansible-builder --version
ansible-navigator --version
git --version
~~~

These commands only report versions. Record them in your lab notes; never assume an EE is valid simply because the laptop tools exist.

### 2.2. Three Mandatory Conditions for a Fair Comparison

Local and controller runs are comparable only when three inputs are pinned:

| Component | Local | AWX/Controller | How to Verify |
|---|---|---|---|
| **Ansible code** | `verify.yml` and role at commit `C` | Project synced to commit `C` | Git revision in Job Details/Project |
| **EE image** | Locally built and tested image | Registry image at same digest `D` | Image digest, not merely tag |
| **Inputs** | `inventory/lab.yml` with `ee_lab` group and `localhost`; fixed play vars | Matching AWX Inventory group/host; identical play vars | Review Inventory, Extra Vars, Limit, and var sources |

**Logs do not have to match byte-for-byte.** AWX adds Job IDs, timestamps, callbacks, paths, and event fields differing from CLI output. What must match are **business verification outcomes** (`CONTRACT_OK` marker and assertions), zero unintended changes, matching code commit, and matching image.

### 2.3. Workflow Diagram

~~~mermaid
flowchart TD
    A["Git: verify.yml + role + EE definition"] --> B["ansible-builder build"]
    B --> C["Local image: EE"]
    C --> D["ansible-navigator run with verify.yml"]
    C --> E["Push image to registry"]
    E --> F["Register EE image by digest in AWX"]
    A --> G["AWX Project Sync at exact commit"]
    G --> H["Job Template: Project + Inventory + EE"]
    F --> H
    H --> I["Launch on localhost inventory inside EE"]
    D --> J["Compare CONTRACT_OK / changed=0"]
    I --> J
    J --> K["Record evidence; optional SSH lab extension"]
~~~

## 3. Create a Self-Contained Ansible Repository

Use this layout:

~~~text
ansible-ee-lab/
├── execution-environment.yml
├── collections/
│   └── requirements.yml
├── inventory/
│   └── lab.yml
├── roles/
│   └── contract_check/
│       └── tasks/
│           └── main.yml
├── verify.yml
└── verify-remote.yml        # Only for optional extension
~~~

No separate `ansible.cfg` is required for the core lab. Keeping the playbook at the **repository root** lets Ansible discover roles in `roles/` automatically when run from the project root.

**Never embed usernames/passwords in these files.** Examples use only publishable test data.

### 3.1. Local Inventory: One Host Running Inside the EE

~~~yaml
# inventory/lab.yml
---
all:
  children:
    ee_lab:
      hosts:
        localhost:
          ansible_connection: local
~~~

The `ee_lab` group and `localhost` host form the verification contract. In AWX, you will create an Inventory with the **same logical structure**; YAML files in Git do not automatically appear as AWX Inventory objects unless configured as an inventory source.

With `ansible_connection: local`, Ansible opens no SSH connection to an external Linux box. Under Navigator/AWX, localhost modules run **inside the EE container**, intentionally exercising the packaged toolchain.

### 3.2. An Environment-Independent Data "Contract"

Playbook `verify.yml` holds invariant data for both local and AWX runs:

~~~yaml
# verify.yml
---
- name: Verify identical Ansible content inside EE
  hosts: ee_lab
  connection: local
  gather_facts: false

  vars:
    lab_contract:
      application: demo-service
      environment: lab
      release: v1
      services:
        - name: api
          enabled: true
        - name: worker
          enabled: true

  roles:
    - role: contract_check
~~~

**Why `gather_facts: false`:** local and AWX containers may differ in OS hostname, IP, or mount paths. We want checks to depend deterministically on *code + dependencies + inputs*, not arbitrary container runtime facts.

**Do not pass arbitrary Extra Vars** when comparing two jobs; because Extra Vars carry high precedence, they can alter results even when source code and EE match. This exercise fixes values inside the playbook to keep evidence clean.

### 3.3. A Role Using a Real Collection and Python Dependency

So the EE is not merely an `ansible-core` container, the role uses a **filter from `community.general`**, which depends on **Python package `jmespath`** inside the controller/EE. This creates a meaningful test: missing the collection or Python dependency will break the job.

~~~yaml
# roles/contract_check/tasks/main.yml
---
- name: Select service list using community.general.json_query
  ansible.builtin.set_fact:
    selected_services: >-
      {{ lab_contract
         | community.general.json_query('services[].name')
         | sort }}

- name: Assert data values and types match
  ansible.builtin.assert:
    that:
      - lab_contract.application == 'demo-service'
      - lab_contract.environment == 'lab'
      - lab_contract.release == 'v1'
      - selected_services is sequence
      - selected_services is not string
      - selected_services == ['api', 'worker']
    fail_msg: "CONTRACT_FAIL: wrong data or missing dependency."
    success_msg: "CONTRACT_OK: lab|v1|api,worker"

- name: Emit non-sensitive marker for result comparison
  ansible.builtin.debug:
    msg: "CONTRACT_OK: lab|v1|api,worker"
~~~

Breakdown:

- `ansible.builtin.set_fact` sets a job-scoped fact; it **writes no files on managed nodes** and normally reports no `changed`.
- `community.general.json_query` is a filter plugin evaluated during Jinja2 rendering on the **controller/EE**. It extracts service names using JMESPath.
- `| sort` keeps ordering deterministic if inputs vary, aiding comparison.
- `assert` checks values, list type, and logic.
- `debug` prints only a non-sensitive synthetic marker, never dumping full `hostvars` or secrets.
- No random timestamps, UUIDs, container hostnames, or time-varying cloud data appear.

Removing `community.general` from the EE causes Ansible to fail finding the filter. Removing `jmespath` causes an import failure in the filter. Both prove the **distinct roles of collections and Python packages**.

### 3.4. What Does a Second Run Prove Here?

The role only evaluates inputs and sets a temporary job fact. Re-running with identical inputs changes no real infrastructure; `changed=0` is expected.

However, **`changed=0` alone does not prove data is right** if the role never ran or was skipped. That is why `assert` and the `CONTRACT_OK` marker exist.

This is an **EE and orchestration smoke/regression check**, not a substitute for Molecule idempotence testing of roles managing files, packages, or services on managed nodes.

## 4. Define the Execution Environment with Ansible Builder v3

### 4.1. Declare Required Collections

~~~yaml
# collections/requirements.yml
---
collections:
  - name: community.general
    version: "13.4.0"
~~~

`community.general` **is not included in `ansible-core`**; declare it explicitly unless already bundled. `json_query` requires `jmespath` in the Python environment where filters run.

Version `13.4.0` is pinned as a **specific lab baseline**, not a claim that it is the latest or recommended production version. When upgrading, test compatibility with `ansible-core` and record test evidence.

### 4.2. Declare Python, Core, Runner, Base Image, and OS Packages

~~~yaml
# execution-environment.yml
---
version: 3

images:
  base_image:
    name: registry.fedoraproject.org/fedora:43

dependencies:
  python_interpreter:
    package_system: python3

  ansible_core:
    package_pip: "ansible-core==2.20.11"

  ansible_runner:
    package_pip: "ansible-runner==2.4.3"

  galaxy: collections/requirements.yml

  python:
    - "jmespath==1.0.1"

  system:
    - openssh-clients
~~~

This uses **Ansible Builder 3.x schema version 3**. Each section's responsibility:

| Section | Responsibility | How to Verify |
|---|---|---|
| `images.base_image` | Base OS and package manager of EE | `podman image inspect`, check image provenance |
| `python_interpreter` | Controller-side Python running modules/plugins | `ansible --version` inside container |
| `ansible_core` | Engine running playbooks, modules, Jinja2 | Version in Job output |
| `ansible_runner` | Execution interface used by orchestration tools | Package version in EE |
| `galaxy` | Installs `community.general` from requirements | `ansible-galaxy collection list` inside EE |
| `python` | Installs `jmespath` for `json_query` filter | Python import or role assertion |
| `system` | SSH client for optional remote extension | Check `ssh` inside EE |

**Version selection note:** Fedora 43 provides a compatible Python generation for `ansible-core 2.20`; the core, runner, and collection versions listed existed at the time of writing. All are **fixed illustrative lab inputs**; confirm the base image remains supported and patched for real deployments. Since the base image uses a **mutable tag**, rebuilding later from the same YAML may yield a different digest.

**Production rule:** switch to an approved RPM-based base image referenced by verified digest. If your organization maintains an internal EE base image, use it after confirming Python, Ansible, package versions, and registry policies.

Ansible Builder v3 currently relies on `dnf`/`microdnf`-based images; do not swap directly to Ubuntu/Alpine expecting the same definition to build unchanged. Supporting another base requires redesigning per Builder/runtime requirements.

### 4.3. Why Not Just Run `pip install ansible` on a Laptop?

Installing Ansible locally on a laptop does not standardize:

- Controller Linux interpreter and dependencies.
- Non-Ansible Python packages like `jmespath`.
- Exact collection versions required by roles.
- SSH/WinRM clients or OS system libraries.
- What an AWX execution node will load at runtime.
- A distributable image artifact addressable by immutable digest.

Execution environments package controller-side dependencies into a single release artifact. By default, they do not contain production inventories, Machine Credentials, or Vault secrets; those are injected at runtime when authorized.

## 5. Build the Image and Inspect Contents Before Running Playbooks

### 5.1. Inspect the Build Context

From the **`ansible-ee-lab/` root**:

~~~bash
ansible-builder create \
  --file execution-environment.yml
~~~

Builder generates a build context (typically under `context/`) and Containerfile/Dockerfile. These are **generated artifacts** — do not hand-edit them while ignoring the definition file, as later builds overwrite them.

Verify the generated build context installs `ansible-core`, `ansible-runner`, `community.general`, and `jmespath`. Never inject passwords or tokens via command-line flags or image build layers to bypass dependency errors.

### 5.2. Build with Podman

~~~bash
ansible-builder build \
  --file execution-environment.yml \
  --tag localhost/ansible-ee-lab:v1 \
  --container-runtime podman
~~~

After building:

~~~bash
podman images
podman image inspect localhost/ansible-ee-lab:v1
~~~

`v1` is just a convenient local label that can be moved to another image. If the build fails, trace the cause in the **base registry, Python index, Galaxy collection, or OS packages** and fix the definition. Never `podman exec` into a running container to install libraries manually and assume the image changed.

**Lab prerequisite:** the build host needs Internet access or approved internal mirrors. Real builds can fail due to proxies, TLS CAs, blocked package indexes, or unavailable base images; those are build environment issues, not bugs in the role YAML.

### 5.3. Smoke-Test Tools Inside the EE

~~~bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/ansible-ee-lab:v1 \
  -c 'ansible --version && ansible-galaxy collection list'
~~~

Check the Python package using the container's interpreter:

~~~bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/ansible-ee-lab:v1 \
  -c 'python3 -c "import jmespath; print(jmespath.__version__)"'
~~~

These commands confirm key dependencies exist in the image, yet **do not** prove the role works. Running `ansible-navigator run` executes the role inside the EE.

If your image uses a non-root user unable to run `/bin/sh` or a different `python3` path, adapt checks to your image and container security policy. Never enable `--privileged` just for smoke tests.

## 6. Run the Same Playbook in the EE via Ansible Navigator

### 6.1. First Run

Run from project root against the Git-tracked inventory:

~~~bash
ansible-navigator run verify.yml \
  -i inventory/lab.yml \
  --execution-environment true \
  --execution-environment-image localhost/ansible-ee-lab:v1 \
  --mode stdout \
  --pull-policy missing
~~~

Options explained:

- `run verify.yml` executes the Git-managed playbook.
- `-i inventory/lab.yml` selects `localhost` in `ee_lab`.
- `--execution-environment true` runs inside the container image.
- `--execution-environment-image ...` selects the newly built image.
- `--mode stdout` prints CLI-style output, convenient for CI inspection.
- `--pull-policy missing` uses the local image when present; when verifying registry artifacts, reference a verifiable digest.

**Never substitute `ansible-playbook verify.yml` directly on the host** and claim the EE works. Confirm execution actually happened inside the image.

### 6.2. Success Indicators

Illustrative expected output:

~~~text
TASK [contract_check : Select service list ...] *************
ok: [localhost]

TASK [contract_check : Assert data values and types match] **
ok: [localhost] => {
  "msg": "CONTRACT_OK: lab|v1|api,worker"
}

TASK [contract_check : Emit non-sensitive marker ...] *******
ok: [localhost] => {
  "msg": "CONTRACT_OK: lab|v1|api,worker"
}

PLAY RECAP ****************************************************
localhost : ok=3 changed=0 unreachable=0 failed=0
~~~

Exact `ok` counts and formatting depend on callback plugins, versions, and environment settings. **Do not compare banner stars byte-for-byte.** What matters:

- Both `assert` and marker emit expected values.
- `failed=0`, `unreachable=0`.
- `changed=0` because no task altered system state.
- Filter `community.general.json_query` executed cleanly inside the EE.

### 6.3. Second Run

Re-run the **exact same command**. Without changes to repository, image, or inputs, the marker matches the first run with `changed=0`. Because this is a read/verification playbook, `changed=0` does not prove idempotence of production config roles; it is a **property check for this lab**.

### 6.4. Negative Dependency Test

You can build **a differently named lab image** from a definition omitting `jmespath` or `community.general` and run the role to confirm failure proves the dependency is genuinely required.

**Never do this on the published image**; never overwrite tag `v1` lest registry jobs pull the broken build. Never run negative builds if you only have a single production registry/image. Restore the definition and re-verify the clean image afterward.

## 7. Push Code to Git and Publish the EE via Registry

### 7.1. Git Revision Is Part of the Contract

Once the project is reviewed and a remote repository is authorized:

~~~bash
git status
git add execution-environment.yml collections/requirements.yml \
  inventory/lab.yml roles/contract_check/tasks/main.yml verify.yml
git commit -m "Add reproducible Ansible EE lab"
git rev-parse HEAD
~~~

Run `git commit` only after initializing a valid Git repository and reviewing staged files. Avoid `git add .` if credentials, logs, or extra files sit in the workspace. Add `verify-remote.yml` only if reviewed for the optional extension.

To let AWX's Project pull it, push per your team's Git workflow:

~~~bash
# Example: assuming remote origin is configured.
git push origin HEAD
~~~

**Record the actual commit SHA** to compare against AWX Project/Job details. On a fast-moving branch, each Sync can pull a newer commit; use tags, pinned commits, or a controlled release process.

### 7.2. Push the Image

Illustrative registry reference:

~~~text
registry.example.net/automation/ansible-ee-lab:v1
~~~

This is a **placeholder**, not a live registry. With a real registry, push/pull rights, and valid TLS trust:

~~~bash
# Replace with your organization's real registry/repository before running.
podman tag \
  localhost/ansible-ee-lab:v1 \
  registry.example.net/automation/ansible-ee-lab:v1

# Authenticate using an approved credential method.
podman login registry.example.net

podman push registry.example.net/automation/ansible-ee-lab:v1
~~~

`podman login` may cache credentials in user auth storage: check location, permissions, and token lifetimes. Never put passwords into scripts, Git, or shell history; in CI use the runner's secret store.

After pushing, retrieve the **actual SHA-256 digest** from the registry UI or a trusted registry inspection tool. Record all of:

~~~text
Source Git commit:        <COMMIT_SHA_REVIEWED>
EE tag:                   registry.example.net/automation/ansible-ee-lab:v1
EE immutable reference:   registry.example.net/automation/ansible-ee-lab@sha256:<REAL_DIGEST>
Build definition commit:  <COMMIT_SHA_REVIEWED>
~~~

**`<REAL_DIGEST>` is not usable literally**; replace it with the real digest. Tags can be overwritten or cached on execution nodes; referencing by digest pins the exact tested artifact.

### 7.3. Do Not Confuse Identifier Types

| Hash / Identifier | What It Identifies | What It Does Not Prove |
|---|---|---|
| **Git commit SHA** | Repository contents at that commit | Does not identify the EE's packaged toolchain |
| **EE image digest** | Published image contents in registry/platform | Does not identify Job Inventory or credentials |
| **Image tag** | Human-readable label | Not immutable if registry allows tag overwrites |
| **Job ID** | A single run on the controller | Does not prove two Jobs used the same commit/image |
| **Playbook marker `CONTRACT_OK`** | Conditions inside the role passed | Does not prove permissions or state on production hosts |

A reproducibility report needs **at minimum Git revision + EE digest + inputs + Job result**.

## 8. Create Resources in AWX/Automation Controller

UI menu names vary across AWX/Automation Controller versions. Core objects and relationships remain **Organization, Project, Inventory, Credentials, Execution Environment, Job Template, and Job**.

### 8.1. Orchestration Flow

~~~mermaid
flowchart LR
    G["Git repository @ commit"] --> P["Project: ansible-ee-lab"]
    R["Registry EE @ digest"] --> EE["Execution Environment"]
    I["Inventory EE Lab: ee_lab / localhost"] --> JT["Job Template: Verify EE Lab"]
    P --> JT
    EE --> JT
    JT --> J["Specific Job"]
    J --> C["CONTRACT_OK / changed=0 / Job Events"]
~~~

The core exercise **needs no SSH Machine Credential** because the playbook runs locally inside the EE; leave Credentials blank on this Job Template. **SCM Credentials** are needed only for private Git repos; **Registry Credentials** only for private images. These are distinct objects with separate scopes.

### 8.2. Register the Execution Environment

Under **Execution Environments**, create:

| Field | Illustrative Value |
|---|---|
| Name | `ansible-ee-lab-v1` |
| Image | Registry image by **verified digest** |
| Organization | Your team's lab Organization, if applicable |
| Pull policy | Per organization registry/cache policy |
| Registry credential | Only if registry is private |

If image pull fails on an execution node, the Job fails **before the playbook starts**. Inspect registry DNS, CA trust, proxy, auth, CPU architecture, and node capacity rather than editing `contract_check` when the real issue is the registry.

**Use only the tested artifact.** Never enter `localhost/ansible-ee-lab:v1` into AWX running on remote nodes: that is a developer-local image and does not exist on execution nodes.

### 8.3. Create and Sync the Project

Under **Projects**, create:

~~~text
Name:           ansible-ee-lab
Organization:   <lab organization>
SCM Type:       Git
SCM URL:        <Git URL reachable by AWX>
SCM Branch/Tag: <managed release/ref>
SCM Credential: <only if Git is private>
~~~

Save and **Sync** the Project. Check the Project Update status and confirm `verify.yml` sits at the **project root**. When tracking a branch, record the commit SHA synced by AWX and verify it matches your local commit SHA.

Do not point a Project at a filesystem path existing only on your laptop expecting the controller to see it. Projects are **controller-managed** and typically sync from Git.

### 8.4. Create a Matching Inventory

Under **Inventories**, create `EE Lab - Controller Local` in the lab organization. Add group `ee_lab` and host `localhost`, setting host or inventory variable:

~~~yaml
ansible_connection: local
~~~

Or equivalent group variables. Although `verify.yml` already sets `connection: local`, keeping group and host consistent mirrors the Git inventory cleanly.

**Important:** An AWX Inventory is a distinct object. Editing `inventory/lab.yml` in Git **does not automatically update** groups/hosts in AWX unless configured via an inventory sync source. For this lab, create them manually and verify in the UI.

### 8.5. Create the Job Template

Under **Templates → Add Job Template** (or version equivalent), set:

| Field | Lab Value |
|---|---|
| **Name** | `Verify EE Lab - Same Content` |
| **Job Type** | `Run` |
| **Inventory** | `EE Lab - Controller Local` |
| **Project** | `ansible-ee-lab` |
| **Playbook** | `verify.yml` |
| **Execution Environment** | `ansible-ee-lab-v1` (exact registry digest) |
| **Credentials** | **None needed** for localhost check |
| **Limit** | `localhost` or blank when inventory has only this lab host |
| **Verbosity** | Default; raise to `1` if debugging needed |
| **Extra Variables** | Empty; do not override `lab_contract` |
| **Tags/Skip Tags** | Empty |
| **Survey / Prompt on Launch** | Disabled or restricted; do not change inputs during comparison |

UI labels may vary, yet the Job must **actually execute with the chosen Project, Inventory, Playbook, and EE**. Some controllers inherit default EEs from Projects or Organizations; verify the **effective Execution Environment in Job Details**, not merely the default label.

### 8.6. First Launch

Click **Launch**. In the Job output:

1. Confirm Job Type is `Run`.
2. Confirm Inventory includes `localhost` in `ee_lab`.
3. Confirm Project and SCM Revision match the local Git commit.
4. Confirm EE image name/digest matches the published artifact.
5. Confirm stdout contains `CONTRACT_OK: lab|v1|api,worker`.
6. Confirm Job finishes `Successful` with recap `changed=0`, `failed=0`, `unreachable=0`.
7. Confirm **role tasks actually executed**, rather than an empty green job matching zero hosts.
8. Record Job ID and outcome without storing credentials or raw environment variables.

**Job Type Check** is useful for mutating playbooks, while this lab deliberately uses `Run` to test the normal execution path; tasks are **read-only**, so no production hosts are modified.

## 9. Comparing Local and AWX: Don't Confuse "Same Result" with "Identical Log"

### 9.1. Acceptance Comparison Table

| Criterion | Local Ansible Navigator | AWX Job | Verdict |
|---|---|---|---|
| Git revision | `<SHA_LOCAL>` | `<SHA_AWX>` | PASS if same SHA |
| EE image digest | `<DIGEST_LOCAL>` | `<DIGEST_AWX>` | PASS if same digest/platform |
| Playbook | `verify.yml` | `verify.yml` | PASS if identical content |
| Role | `contract_check` from repo | `contract_check` from Project | PASS if right source |
| Input | `lab_contract` in play | Same vars, no Extra Vars override | PASS if equivalent |
| Host group | `ee_lab` | `ee_lab` | PASS if lab host actually ran |
| Marker | `CONTRACT_OK: lab|v1|api,worker` | Same marker | PASS if exact match |
| Recap | `changed=0; failed=0` | `changed=0; failed=0` | PASS if not skipped |
| Credentials | No secret | No Machine Credential | PASS if right scope |

For the digest check, local runs use the `localhost/...` tag from the build; compare the **pushed artifact's content digest/ID** against the image AWX actually pulled. Never compare two different tag strings and assume they prove different images.

### 9.2. Acceptable Differences

- Job ID, container hostname, mount paths, timestamps.
- Different callback output formatting.
- Different line counts due to verbosity or runner wrapping.
- Container runtime image pull timing and credential injection mechanics.
- Different CPU architecture between build host and execution node; verify matching digest/platform compatibility.

**Unacceptable differences:** wrong marker, skipped tests, missing collection/filter, unexpected `changed > 0`, mismatched Git revisions, mutated image tag, or failed EE pull.

### 9.3. When Is "Same Content" Comparison Invalid?

Examples:

- Local ran `main` commit A while AWX synced `main` commit B.
- Local had global `jmespath` outside the EE via `ansible-playbook`; AWX ran a different image.
- Local inventory had `localhost` while AWX inventory only had `lab_linux`, matching no hosts.
- AWX Extra Vars overrode a field in `lab_contract`.
- Job Template used a different default EE or a tag was repushed.
- Local mounted extra collections from `~/.ansible/collections` into the container that AWX lacked.
- Local targeted two hosts while AWX ran check mode or a different Limit.

Seeing `Successful` in both places **is insufficient**; verify every item in the comparison table.

## 10. Optional Extension: Using the Same EE to Check a Linux Managed Node

The core exercise verified the **controller runtime**. To step closer to real infrastructure workflows, run a read-only check against a Linux lab machine using the same image and Project.

### 10.1. Additional Prerequisites

- At least one Linux lab machine reachable via SSH.
- Target machine has a Python interpreter compatible with the EE's `ansible-core`.
- An `automation` or equivalent user with managed public-key authentication.
- AWX has a matching **Machine Credential**; Navigator has an approved SSH agent/credential mechanism.
- Network reachability from both developer host and AWX execution node to the lab machine.
- Never use root/broad admin rights just to run `ping`/`stat`.

### 10.2. Illustrative Inventory

~~~yaml
# inventory/remote.yml (supplemental file only for optional extension)
---
all:
  children:
    lab_linux:
      hosts:
        lab-node-01.example.net:
          ansible_user: automation
~~~

In AWX, create a separate Inventory `Linux Lab Remote` with group `lab_linux` and matching host/vars; never pick a production Inventory.

### 10.3. Read-Only Playbook Against a Real Host

~~~yaml
# verify-remote.yml (optional extension)
---
- name: Verify Linux managed node without modifying state
  hosts: lab_linux
  gather_facts: false

  tasks:
    - name: Confirm Ansible connects and executes a Python module
      ansible.builtin.ping:

    - name: Read metadata of a system file
      ansible.builtin.stat:
        path: /etc/ssh/sshd_config
        get_checksum: false
        get_mime: false
      register: sshd_stat

    - name: Assert managed file exists
      ansible.builtin.assert:
        that:
          - sshd_stat.stat.exists
          - sshd_stat.stat.isreg
        success_msg: "REMOTE_VERIFY_OK"
~~~

`ansible.builtin.ping` is not ICMP ping. For remote roles, the target Linux host's Python is a separate requirement; `jmespath` inside the EE does not install Python on managed nodes. `/etc/ssh/sshd_config` may differ by distro; adjust the target path to verified lab conditions.

Run via Navigator:

~~~bash
ansible-navigator run verify-remote.yml \
  -i inventory/remote.yml \
  --execution-environment-image localhost/ansible-ee-lab:v1 \
  --mode stdout \
  --pull-policy missing
~~~

This assumes the EE container receives SSH keys/agent and network access via an approved runtime mechanism. **Never copy private keys into the image** for convenience. In AWX, create a separate Job Template selecting `verify-remote.yml`, Inventory `Linux Lab Remote`, the same EE digest, a least-privilege **Machine Credential**, and Limit set to one canary.

**Limit of conclusions:** local and AWX may differ in network paths, host-key trust, and credentials even with the same EE. `REMOTE_VERIFY_OK` succeeds only when the managed node meets its requirements; failures there indicate environment, connectivity, or target issues to classify rather than blindly editing the EE.

## 11. Security and Change Controls

### 11.1. Never Put Secrets Inside Images or Repositories

| Data | Proper Place to Manage | Never Do |
|---|---|---|
| Git credential | AWX SCM Credential or Git credential manager | Commit tokens/passwords into repo |
| Registry credential | Registry Credential or CI secret store | Hardcode passwords in Containerfile |
| SSH private key | AWX Machine Credential or runtime SSH agent/mount | `COPY` keys into EE |
| Vault password | Vault Credential / password client | Embed Vault password in Git/EE |
| Cloud token/IAM | Workload identity / least-privilege cloud credential | Grant Administrator to read-only jobs |
| Inventory/hostvars | Managed, access-controlled Inventory | Put plaintext passwords in vars |
| Job/CI logs | Audited storage with RBAC and retention | Paste raw secret-containing output in public tickets |

An EE is a distributable artifact; **anyone permitted to pull the image can inspect every layer and file inside it**. Never rely on `RUN rm secret` in a later layer to secure a secret previously added with `COPY`.

### 11.2. Boundaries of `no_log` and Diff

When expanding from read-only labs to playbooks rendering files with tokens, set `no_log: true` on tasks handling secrets and `diff: false` on sensitive file tasks. Never `debug` full `register` variables or `hostvars`.

~~~yaml
# Illustrative example for a reviewed production role ONLY, NOT in this lab.
- name: Render configuration with secrets
  ansible.builtin.template:
    src: service-secrets.j2
    dest: /etc/demo-service/secrets.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
~~~

`no_log` does not encrypt files on managed nodes; filesystems, backups, modes/ACLs, and audit logs must be governed separately.

### 11.3. Using `--check --diff`

This read-only lab does not need check mode to avoid mutations. For playbooks writing files or installing packages, follow:

1. Verify inventory scope, Git commit, and EE digest.
2. Run `--syntax-check` and lint/role tests where available.
3. Run `--check` on a canary for supported modules; use `--diff` only when secrets cannot leak.
4. Review predicted changes and privilege escalation scope.
5. Run for real on one canary, verify actual state and idempotence.
6. Expand rollout with monitoring and a rollback/roll-forward plan.

Never treat check mode as a guarantee of zero side effects across every module; consult module docs and verify in a lab when needed.

### 11.4. Role Separation in AWX

EE builders, Project maintainers, Inventory admins, Credential owners, and Job Template operators may be distinct roles. Prevent operators authorized only for lab checks from modifying production Projects/Inventories or attaching overly broad credentials.

Requiring zero Machine Credentials for the `localhost` portion highlights an important principle: **not every job needs SSH keys**. Remote jobs attach credentials strictly scoped to their target templates.

## 12. Troubleshooting: Is the Bug in the Image, Project, Inventory, or Job?

| Symptom | Layer to Inspect | Resolution |
|---|---|---|
| `ansible-builder` fails creating build context | Definition/schema or Builder version | Check `version: 3` and dependency paths |
| Build fails `No package matching` | Base image or OS package manager | Verify RPM/dnf and package names |
| `pip` fails installing `ansible-core` | Python/version compatibility or package source | Match base Python, core version, and PyPI/mirror |
| Galaxy cannot find `community.general` version | Galaxy/mirror/network or version | Check requirements and approved repos |
| `community.general.json_query` missing | Collection absent from EE or wrong FQCN | Run `ansible-galaxy collection list` **inside EE** |
| `No module named jmespath` | Missing Python dependency in EE | Add `jmespath` to Builder definition, rebuild/push |
| Local passes, AWX fails image pull | Registry/TLS/credential/network/capacity | Inspect EE resource, execution node, registry auth |
| Project cannot find `verify.yml` | Sync/SCM revision/repo path | Check Project Update and root playbook path |
| AWX selects no hosts | Inventory missing `ee_lab` group or wrong Limit | Inspect `ee_lab` group and `localhost` |
| AWX job Successful yet lacks marker | Task skipped/no host matched/role not loaded | Inspect Job Events, Host Summary, template fields |
| Marker differs between local and AWX | Different Project revision, Extra Vars, role, or EE | Compare commit, digest, and inputs |
| `changed>0` in read-only exercise | Unintended task or callback/mode behavior | Inspect changed task; fix root cause rather than masking recap |
| Remote `UNREACHABLE` | SSH/auth/DNS/firewall/host key | Check remote inventory and Machine Credential |
| Remote `FAILED` missing Python | Managed node interpreter | Provision Python on target; EE only holds controller runtime |
| Logs show token/password | `debug` task, callback, verbosity, diff | Stop sharing, restrict access, rotate secret, fix leak |

### 12.1. Troubleshooting Decision Tree

~~~mermaid
flowchart TD
    A["Job fails or marker mismatches"] --> B{"Image pull / start succeeded?"}
    B -->|No| C["Registry, EE config, execution node"]
    B -->|Yes| D{"Project on right commit/playbook?"}
    D -->|No| E["Git/SCM Sync and playbook path"]
    D -->|Yes| F{"Inventory has matching host?"}
    F -->|No| G["ee_lab group, localhost, Limit"]
    F -->|Yes| H{"Module/filter found?"}
    H -->|No| I["Collection + Python package in EE"]
    H -->|Yes| J{"Assertion and CONTRACT_OK pass?"}
    J -->|No| K["Inputs, Extra Vars, role logic"]
    J -->|Yes| L["Cross-check digest/revision, record acceptance"]
~~~

**Do not escalate SSH privileges when the real bug is missing `jmespath` in the EE.** Do not rebuild images when the Job Template targeted the wrong inventory. Classifying the layer saves time and keeps permissions tightly bounded.

## 13. Advanced Test Scenarios and Evaluation Criteria

### 13.1. Positive Scenarios

| Scenario | Inputs / Action | Expected Result |
|---|---|---|
| Build image from definition | Pin core/runner/collection/SDK | Build succeeds with metadata |
| Smoke-test image | `ansible --version`, collection list, import `jmespath` | Expected dependencies present |
| Local run 1 | `verify.yml` against localhost inside EE | `CONTRACT_OK`, `changed=0` |
| Local run 2 | Repeat with identical inputs | Same marker, `changed=0` |
| AWX Job 1 | Same Git revision, image digest, inputs | `CONTRACT_OK`, `changed=0` |
| AWX Job 2 | Relaunch with identical effective config | Same marker and assertions |
| Remote canary (optional) | SSH lab host, same EE | `REMOTE_VERIFY_OK` or properly classified error |

### 13.2. Intentional Negative Scenarios

Run **only in the lab** and avoid overwriting standard artifacts:

- Change `release: v1` to `v2` on a test branch without updating the assertion: the role must **FAIL**, proving the check is active. Then update the contract via a valid change request.
- Omit the collection from a test image: Job must fail on missing plugin/collection.
- Omit `jmespath` from a test image: Job must fail on missing controller dependency.
- Rename the AWX Inventory group to `not_ee_lab`: job skips the role; acceptance review must reject it even if AWX did not mark the job failed.
- Point the Project to a different commit: marker or revision must be flagged as mismatched against the log record.
- Repush the same `v1` tag pointing to a different image (strictly in a **temporary lab registry**): digest changes, demonstrating why digest pinning matters.

**Never use real secrets in negative tests**, and never induce faults on production Projects or Registries.

### 13.3. Practice Grading Rubric (100 Points)

| Criterion | Points | Evidence |
|---|---:|---|
| Repository and playbook/role structure | 15 | Files from reviewed Git commit |
| Builder v3 definition and accurate dependencies | 20 | Definition + build context/image |
| EE smoke test | 15 | Version/collection/SDK verified |
| Two local Navigator runs | 15 | Matching marker, `changed=0` |
| AWX Project/Inventory/EE/Job Template setup | 15 | Objects and Job Details |
| Result + Git SHA + digest cross-verification | 10 | Acceptance table with real evidence |
| Security and least privilege | 5 | Zero secrets in Git/EE/logs |
| Troubleshooting and boundary explanation | 5 | Distinguishing image/Project/Inventory/credential |

**Recommended threshold:** 80/100 or higher with **zero critical security defects**. If a Job succeeds without emitting the marker or running on a host, mark that criterion failed; never award credit just for a green UI icon.

## 14. Student Deliverable Assignment

**Scenario:** Your team needs a shared EE for application verification playbooks before expanding Ansible to Linux, Windows, and cloud targets. As a new engineer, you must prove local runs and AWX execute the same automation artifact.

### Tasks

1. Explain how an EE differs from an application Docker image, a Python virtualenv, and a managed node.
2. Create the repository per section 3, including `verify.yml` and role `contract_check`.
3. Explain why `community.general.json_query` requires both the `community.general` collection and the `jmespath` Python library.
4. Create `collections/requirements.yml` pinning the collection version.
5. Write `execution-environment.yml` schema 3, choosing base image, core, runner, Python SDK, and OS packages.
6. Run `ansible-builder create`; inspect the build context without hand-editing the generated Dockerfile.
7. Build `localhost/ansible-ee-lab:v1`, inspect metadata, and test `ansible --version` and filter dependencies.
8. Run `ansible-navigator run` twice with the local inventory; record markers and recaps.
9. Commit code, record the real Git SHA, and push to an authorized Git server.
10. Push the image to a registry readable by AWX and record the artifact's real digest.
11. Create the Execution Environment, Project, `ee_lab`/`localhost` Inventory, and Job Template in AWX.
12. Launch the Job and cross-verify SCM revision, EE image, Inventory/Limit, Extra Vars, and marker.
13. Fill out the acceptance table with **facts from both real runs**, never copying illustrative placeholders.
14. Run one negative test in the lab proving a dependency is required; restore the standard image afterward.
15. If you have a Linux lab node, create `verify-remote.yml`, attach a least-privilege Machine Credential, and compare local vs remote failure modes.
16. Draft a production readiness checklist covering Vault, `no_log`, `--check --diff`, canary, RBAC, and rollback.

### Self-Check Questions

- Why record both Git commit and EE digest instead of taking a screenshot of the Job Template?
- If local and AWX use the same image with different Inventories, can you claim it was the same test?
- Where does `localhost` under `connection: local` execute inside AWX?
- If `ansible-playbook` passes directly on your laptop while `ansible-navigator` inside the EE fails, what should you suspect?
- Why is testing `community.general.json_query` genuinely useful for dependency verification?
- Should SSH keys or Vault passwords ever be baked into EE image layers?
- Why does a green Job missing the `CONTRACT_OK` marker fail the exercise?
- Why doesn't `changed=0` here prove production configuration playbooks are idempotent?
- When running `verify-remote.yml`, which SDK/Python lives inside the EE and which Python lives on the managed node?
- Does rolling back an EE digest automatically revert files Ansible already changed on machines?

**Completion criteria:** EE image built and tested, Navigator and AWX Jobs run from matching source/digest/inputs, marker and assertions match, zero secrets exposed, comparison report completed, and limits of conclusions understood.

## 15. Conclusion and Official Documentation

**An Execution Environment packages the controller runtime; a Job Template is how the control platform binds playbook, Inventory, EE, and credentials to run.** Together they let teams distribute reproducible automation across developer workstations, CI, and AWX/Automation Controller.

To prove "running the same content," verify **Git revision, EE image digest, playbook/role, Inventory/Extra Vars, and verification outputs**. Byte-for-byte stdout equality is unnecessary, yet you must confirm tasks actually ran and met desired assertions. The read-only lab lets you observe this without production SSH access; the optional remote extension clarifies the boundary between controller and managed nodes.

**Official documentation references for deployment:**

- [Ansible Builder — Execution environment definition](https://docs.ansible.com/projects/builder/en/latest/definition/): schema v3, base images, dependencies, and build options.
- [Ansible Builder — CLI usage](https://docs.ansible.com/projects/builder/en/latest/usage/): `ansible-builder create`, `build`, tagging, and container runtimes.
- [Ansible Community — Building your first EE](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/build_execution_environment.html): Builder v3 examples.
- [Ansible Community — Running your EE](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/run_execution_environment.html): running with `ansible-navigator` against localhost and remote targets.
- [Ansible Navigator — Settings](https://docs.ansible.com/projects/navigator/settings/): `--ee`, `--eei`, `--mode`, and image pull policies.
- [AWX — Execution Environments](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/execution_environments.html): registering images and registry credentials.
- [AWX — Job Templates](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/job_templates.html): linking Projects, Inventories, Playbooks, EEs, and Credentials.
- [Ansible — community.general.json_query](https://docs.ansible.com/projects/ansible/latest/collections/community/general/json_query_filter.html): filter usage and controller-side `jmespath` requirement.

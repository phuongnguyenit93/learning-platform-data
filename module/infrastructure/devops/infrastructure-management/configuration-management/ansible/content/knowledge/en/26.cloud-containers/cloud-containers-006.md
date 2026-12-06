# Managing Docker or Podman Using Their Respective Collections

When automating servers with Ansible, installing Docker or Podman is only the preparatory step. Operational work also includes pulling images, creating networks and volumes, starting containers with desired settings, restricting privileges, updating versions, and running post-deploy checks. To express these tasks repeatably, Ansible provides **dedicated collections per container engine**: `community.docker` for Docker and `containers.podman` for Podman.

This lesson belongs to the **Cloud and Containers** chapter of the Ansible infrastructure configuration management track. It ties together inventory, connections, playbooks, modules, Jinja2 variables, roles, collections, Ansible Vault, and pre-change validation for consistent multi-host operations. The focus is **choosing the right collection, module, and execution conditions**, since Docker and Podman operate differently despite sharing the container image concept.

> **Principle:** A collection only supplies automation logic. The Docker or Podman engine, engine access permissions, runtime dependencies, images, and connectivity to target hosts must still be prepared separately.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish Docker Engine and Podman sufficiently to select the right Ansible collection.
- Invoke modules by **FQCN**, such as `community.docker.docker_container` and `containers.podman.podman_container`.
- Identify whether a module runs on the **control node** or **managed node**, and which host actually runs the engine/container.
- Write playbooks managing container lifecycles, images, port mappings, and status checks.
- Understand differences between Docker Compose v2, Podman pods, and Podman Quadlet.
- Recognize risks around the Docker socket, rootless Podman, secrets, volumes, image tags, and container recreate operations.
- Apply `--syntax-check`, `--check`, staging validation, and pull request reviews within module-supported limits.

## 2. Pick the Collection by Engine, Not by the Word "Container"

| Criterion | Docker | Podman |
| --- | --- | --- |
| Container engine | Docker Engine (typically communicates with Docker daemon) | Podman (daemonless architecture for local operations; can expose an API service when needed) |
| Common collection | `community.docker` | `containers.podman` |
| Container lifecycle module | `community.docker.docker_container` | `containers.podman.podman_container` |
| Typical image module | `community.docker.docker_image_pull` | `containers.podman.podman_image` |
| Network management module | `community.docker.docker_network` | `containers.podman.podman_network` |
| Volume management module | `community.docker.docker_volume` | `containers.podman.podman_volume` |
| Registry login module | `community.docker.docker_login` | `containers.podman.podman_login` |
| Common multi-container pattern | Docker Compose v2 | Podman pods, Quadlet/systemd; Compose only when verified compatible components exist |
| Engine access on remote Linux hosts | Docker API/socket on managed host, or secured endpoint | `podman` command on managed host, under the module execution user |
| Rootless | Rootless mode available depending on engine setup | Rootless is a common default scenario; requires user namespaces, storage, and user session config |

**Do not swap module names mechanically.** For instance, both container modules support `state: started`, yet differ in parameter names:

```yaml
# Docker
community.docker.docker_container:
  name: lab_web
  image: docker.io/library/nginx:alpine
  state: started
  published_ports:
    - "127.0.0.1:8080:80"
```

```yaml
# Podman
containers.podman.podman_container:
  name: lab_web
  image: docker.io/library/nginx:alpine
  state: started
  publish:
    - "127.0.0.1:8080:80"
```

`published_ports` is the typical parameter name in the Docker module; `publish` is the canonical name in the Podman module (the Podman module also provides corresponding aliases). Other options like pull policies, live updates, and restart behavior also must be checked per module.

### How does a "collection" differ from an "engine"?

An Ansible collection is installed so Ansible **can locate modules and plugins**. It does not install Docker Engine or the Podman runtime on target hosts, create registry accounts, or grant container permissions.

- `ansible-galaxy collection install community.docker`: installs Docker automation content.
- `ansible-galaxy collection install containers.podman`: installs Podman automation content.
- Installing **Docker Engine/Podman** must follow the managed host's OS, repositories, and policies. If you install the engine with Ansible, isolate it into a host-prep role with controlled permissions and pinned versions.

`ansible-core` does not include these two collections by default. The community `ansible` package may bundle certain collections, yet lists and versions change; **verify the real environment** instead of relying on assumptions.

## 3. Control Node, Managed Node, and Where Containers Actually Run

A common pattern has Ansible running on a CI runner or Linux laptop orchestrating two Linux host groups:

```mermaid
flowchart LR
    G["Git / CI / Operator"] --> C["Ansible control node<br/>ansible-core + collections"]
    C -->|"SSH + module"| D["Docker managed host<br/>Docker daemon / API"]
    C -->|"SSH + module"| P["Podman managed host<br/>podman executable"]
    D --> DC["Docker containers"]
    P --> PC["Podman containers"]
```

In the SSH-managed host pattern:

1. **Control node** reads inventories, templates, roles, and collections; selects hosts and tasks.
2. **Ansible** transfers the module/task to execute on the **managed host** via `ansible.builtin.ssh` (or configured connection).
3. The Docker module on the host communicates with the **Docker daemon/API** via the specified socket or endpoint.
4. The Podman module on the host invokes the **`podman` command** available to that user.
5. The engine runs containers **on the managed host** and returns status to Ansible (`ok`, `changed`, or `failed`).

This distinction explains two frequent mistakes:

- Installing `community.docker` on the controller while the **target host has no Docker Engine installed/running** still fails to manage containers.
- Having `podman` on the control laptop while **the managed host lacks the `podman` binary** causes `containers.podman.podman_container` on the managed host to fail.

Deliberate exceptions exist: you can use `hosts: localhost` or `delegate_to: localhost` to run modules on the controller, or target a remote Docker API via `docker_host`/connection settings. When doing so, distinguish **where the module executes** from **where the engine lives**. Here, we prioritize SSH directly to the engine host for clarity.

## 4. Prerequisites: Docker and Podman Have Different Requirements

### On the control node

- Supported versions of `ansible-core` and Python.
- Appropriate `community.docker` or `containers.podman` collection installed.
- Inventory, SSH keys/credentials, Vault access, and required environment variables.
- Collection versions verified compatible with `ansible-core` and the container engine version on managed hosts.

Example:

```bash
ansible --version
ansible-galaxy collection install community.docker containers.podman
ansible-galaxy collection list
ansible-doc community.docker.docker_container
ansible-doc containers.podman.podman_container
```

In real projects, use a version-pinned requirements file once a compatible set is chosen, and install the same versions across developer machines, CI, and execution environments.

### On a Docker managed host

- Linux with a running Docker Engine/daemon and socket/API accessible by the task user.
- Python interpreter used by Ansible on the managed host along with Python dependencies **required by the exact module version in use**.
- Registry connectivity if images are not cached locally; adequate disk space, networking, and filesystem conditions.

Important version note: **`community.docker.docker_container` in current collection versions does not require installing Docker SDK for Python**; the collection bundles its own Docker API client code. Other modules or older collection versions may have different requirements. Never apply a blanket rule like "every Docker module needs `pip install docker`" without reading the module's *Requirements* section.

The default Docker socket is usually `/var/run/docker.sock`, though it differs for rootless Docker or custom endpoints. Socket access is usually equivalent to high-privilege container control; grant it only to authorized accounts.

### On a Podman managed host

- Linux with the `podman` binary in `PATH` for the task execution user.
- Account running Ansible authorized to use appropriate storage, networking, cgroups, and rootless namespaces.
- Ansible-supported Python on the managed host (when using SSH and Ansible Python modules), and a Podman version supporting the requested module options.
- Registry auth and storage configured **for the exact user**; user A's rootless containers do not appear under user B.

Manual read-only checks on the **managed host**:

```bash
docker version
docker info
podman --version
podman info
```

Run only the commands matching the engine installed on that host; there is no need to install both engines on every host.

## 5. Repository Structure and Engine-Grouped Inventory

A reusable layout:

```text
ansible-containers/
├── ansible.cfg
├── collections/
│   └── requirements.yml
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       └── group_vars/
│           ├── docker_hosts.yml
│           └── podman_hosts.yml
└── playbooks/
    ├── docker-web.yml
    └── podman-web.yml
```

`collections/requirements.yml` can start with:

```yaml
---
collections:
  - name: community.docker
  - name: containers.podman
```

For reproducible runs, add `version: "==X.Y.Z"` with **tested versions** per collection in production. `X.Y.Z` is purely illustrative; do not copy it verbatim into requirements thinking versions are pinned.

```bash
ansible-galaxy collection install -r collections/requirements.yml
```

Inventory `inventories/lab/hosts.yml`:

```yaml
---
all:
  children:
    docker_hosts:
      hosts:
        docker-lab.example.test:
          ansible_host: docker-lab.example.test
    podman_hosts:
      hosts:
        podman-lab.example.test:
          ansible_host: podman-lab.example.test
```

The `.example.test` hostnames are **placeholders**; substitute DNS/IPs of your managed lab machines for live runs. Separating groups keeps playbooks from sending Docker modules to Podman-only hosts.

Example `inventories/lab/group_vars/docker_hosts.yml`:

```yaml
---
ansible_connection: ansible.builtin.ssh
ansible_user: ansible_runner
web_image: docker.io/library/nginx:alpine
web_host_port: 8080
```

Example `inventories/lab/group_vars/podman_hosts.yml`:

```yaml
---
ansible_connection: ansible.builtin.ssh
ansible_user: podman_runner
web_image: docker.io/library/nginx:alpine
web_host_port: 8081
```

Both variable sets express **the same intent**: running a web image via the host's engine while keeping task semantics distinct. To manage staging and production machines, separate inventories/`group_vars` per environment and extract tasks into roles, keeping variable names and precedence consistent.

## 6. Docker Playbook: Running a Web Container

File `playbooks/docker-web.yml`:

```yaml
---
- name: Manage web container via Docker Engine
  hosts: docker_hosts
  gather_facts: false
  become: true

  tasks:
    - name: Ensure web container is created and running
      community.docker.docker_container:
        name: ansible_lab_web_docker
        image: "{{ web_image }}"
        state: started
        restart_policy: unless-stopped
        published_ports:
          - "127.0.0.1:{{ web_host_port }}:80"
      register: docker_web_result

    - name: Report whether Ansible applied changes
      ansible.builtin.debug:
        msg: "Docker container changed={{ docker_web_result.changed }}"
```

Explanation:

- `hosts: docker_hosts` targets the Docker group in inventory.
- `become: true` illustrates escalated privileges to access the system Docker daemon/socket. In real environments, design service accounts and least-privilege policies rather than granting broad sudo unnecessarily.
- `image` consumes the Jinja2 variable from inventory.
- `state: started` ensures the container exists and is running.
- `restart_policy: unless-stopped` configures Docker's container restart policy; it does not replace application health checks.
- `published_ports` binds port 8080 only on the **Docker host's loopback interface**, avoiding exposing it on all interfaces.
- `register` captures task output so logs show whether Ansible recorded changes.

Run from repository root once you have a **real Docker host, SSH connectivity, daemon, permissions, and registry access**:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/docker-web.yml --syntax-check

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/docker-web.yml --limit docker_hosts
```

Verify on the **Docker managed host**:

```bash
docker ps --filter name=ansible_lab_web_docker
curl -fsS http://127.0.0.1:8080/
```

For a remote Docker host, `127.0.0.1` in `curl` refers to **the Docker host itself**, not your controller's localhost. Log in to the authorized lab host or test through a properly configured mechanism.

**Note:** `nginx:alpine` is convenient for demos, yet the `alpine` tag changes over time. Production should pin versions/digests per policy, scan for vulnerabilities, and follow controlled image update plans.

## 7. Podman Playbook: Rootless Mode and Container Ownership

Podman supports **rootless** mode, allowing unprivileged users to run containers via user namespaces. This is an important operational distinction because each user maintains separate storage, container state, and runtime sessions.

File `playbooks/podman-web.yml`:

```yaml
---
- name: Manage web container with rootless Podman
  hosts: podman_hosts
  gather_facts: false
  become: false

  tasks:
    - name: Ensure Podman web container is running
      containers.podman.podman_container:
        name: ansible_lab_web_podman
        image: "{{ web_image }}"
        state: started
        pull: missing
        publish:
          - "127.0.0.1:{{ web_host_port }}:80"
      register: podman_web_result

    - name: Report Podman change status
      ansible.builtin.debug:
        msg: "Podman container changed={{ podman_web_result.changed }}"
```

Here:

- `become: false` is deliberate so the container belongs to `podman_runner`, the SSH login user.
- `containers.podman.podman_container` requires `podman` on the **Podman managed host**; it does not install Podman.
- `pull: missing` pulls the image only if absent locally. Pulling updated tags from a registry requires its own update strategy.
- `publish` uses Podman's port mapping syntax, binding port 8081 on the host's loopback here.

Run:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/podman-web.yml --syntax-check

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/podman-web.yml --limit podman_hosts
```

Verify on the **Podman managed host, as the exact same `podman_runner` user**:

```bash
podman ps --filter name=ansible_lab_web_podman
curl -fsS http://127.0.0.1:8081/
```

If you log in as another user or run `sudo podman ps`, you will see a **different set of containers** and might mistakenly conclude the container was never created. Never flip `become: true` casually: that switches to rootful containers under root, completely altering the intended rootless state.

**Example limitation:** a running container does not automatically survive host reboots or user session termination. For long-running services, look into **Quadlet/systemd** integration, user lingering, networking, and storage for your exact Podman/distro version.

## 8. Container Lifecycle and Idempotency

Both collections let you declare desired state instead of unconditionally calling `run`. Still, each state and option has distinct semantics:

| Intent | Docker `docker_container` | Podman `podman_container` |
| --- | --- | --- |
| Ensure container exists and is running | `state: started` | `state: started` |
| Ensure container exists, not necessarily running | `state: present` | `state: present` |
| Ensure container is stopped | `state: stopped` | `state: stopped` |
| Remove container by name | `state: absent` | `state: absent` |
| Recreate due to config changes | Module may recreate as needed, with control options | Module may recreate as needed, with `recreate` option |

**Idempotent** means that when the desired state already holds and inputs have not changed decisions, re-running produces no unintended changes. For example, re-running `state: started` with the same image, port mapping, and config can report `ok` instead of `changed`.

Things to watch:

- **Configuration changes often trigger container recreation**, which can cause disruption even though `state` remains `started`.
- **Image tags can mutate** even when YAML expressions stay identical. Control pull policies and image identifiers to prevent unintended updates.
- Changing ports, volumes, networks, env vars, or images may force a new container; previously specified options no longer present in YAML may be dropped on recreate.
- Parameters forcing restarts/recreations cause every run to report `changed`; use them only when strictly necessary.
- **Data written to the container's ephemeral filesystem** is lost on recreate/removal. Persistent data needs a dedicated volume/bind-mount, backup, and migration strategy.

Avoid using `state: absent` in update playbooks merely to "clean up before running"; deleting containers causes downtime, risks losing improperly stored data, or deletes the wrong named container.

### Separate "running" from "healthy"

Container `started` only means the engine started the container process. It **does not prove** the service inside handles requests, reached its database, or is ready for traffic.

Deployment workflows need health checks, endpoint verification, logs/metrics, and rollout/rollback strategies. Behind a load balancer, verify readiness post-deploy before shifting traffic.

## 9. Images, Networks, Volumes, and Registries Are Separate Resources

A containerized application typically requires several resource types:

| Resource | Docker Collection | Podman Collection | Things to Watch |
| --- | --- | --- | --- |
| Image | `community.docker.docker_image_pull` | `containers.podman.podman_image` | Tag/digest, CPU architecture, registry, and pull policy |
| Container | `community.docker.docker_container` | `containers.podman.podman_container` | Env, command, ports, restart, namespaces |
| Network | `community.docker.docker_network` | `containers.podman.podman_network` | DNS, network driver, name and IP conflicts |
| Volume | `community.docker.docker_volume` | `containers.podman.podman_volume` | Permissions, SELinux, backups, and cleanup |
| Registry login | `community.docker.docker_login` | `containers.podman.podman_login` | Credentials, auth files, and `no_log` |

Docker example with a dedicated volume:

```yaml
- name: Create Docker data volume
  community.docker.docker_volume:
    name: app_data
    state: present

- name: Mount Docker volume into application
  community.docker.docker_container:
    name: app_docker
    image: "{{ app_image }}"
    state: started
    volumes:
      - "app_data:/var/lib/app"
```

This illustrates attaching a volume; it **does not guarantee `app_image` actually writes data to `/var/lib/app`**. Verify exact paths and permissions from application documentation. Do not mix a Docker volume with Podman expecting shared storage spaces.

In rootless Podman, volumes/bind mounts are also affected by user mapping, UID/GIDs, and SELinux labels. On SELinux-enabled OSes, bind mounts may require label options per Podman docs; disabling SELinux entirely is not an appropriate fix.

### Private registries and secrets

For private registries, supply credentials to `docker_login` or `podman_login` from Ansible Vault or an authorized secret manager. Principle example:

```yaml
- name: Log in to internal Docker registry
  community.docker.docker_login:
    registry_url: registry.example.test
    username: "{{ registry_user }}"
    password: "{{ registry_password }}"
  no_log: true
```

Both variables must come from Vault/a secret backend; never write real passwords in the repository. Auth files created by the engine/client must also be restricted to the user. `no_log` limits Ansible output exposure, though it does not replace securing processes, filesystems, registries, and CI artifacts.

## 10. Docker Compose v2 and Podman Quadlet Are Not Identical

When an application has multiple services, networks, volumes, and dependencies, Docker Compose v2 can conveniently manage Docker stacks:

```yaml
---
- name: Manage a Docker Compose v2 project
  hosts: docker_hosts
  become: true
  tasks:
    - name: Deploy existing Compose project on host
      community.docker.docker_compose_v2:
        project_src: /opt/example-compose
        state: present
```

In this example:

- `/opt/example-compose` is a path **on the module execution host** already containing a valid `compose.yaml`/`docker-compose.yml`; Ansible **does not copy** Compose files there automatically.
- `community.docker.docker_compose_v2` requires both the **Docker CLI** and **Compose v2 CLI plugin** in the execution environment; it does not use the same internal client mechanism as `docker_container`.
- The older `community.docker.docker_compose` module for Compose v1 was removed from modern `community.docker` releases. When maintaining legacy playbooks, plan an upgrade path before migrating.
- Compose v2 idempotency and diff support have limitations because Docker Compose CLI output varies across versions; do not expect `--diff` to show every detail.

Podman provides **pods** and **Quadlet/systemd** integration to manage container services across reboots. Collection `containers.podman` offers modules like `podman_pod` and `podman_quadlet`. For long-lived rootless services, generate Quadlet units for systemd user instances and configure user lingering rather than leaving `state: started` on a bare container and assuming it persists forever.

**Do not convert Compose YAML to Podman simply by changing module namespaces.** Even though some Podman setups offer Docker API and Compose compatibility, networking, volumes, rootless behavior, restarts, and compatibility nuances must be tested on the target version.

## 11. Rootful, Rootless, and Privilege Boundaries

### Docker socket and daemon

Access to the system Docker socket grants elevated privileges on the host. Membership in the `docker` group is effectively root-equivalent in many configurations, so **never treat adding a user to the `docker` group as least privilege**. Only authorized accounts/CI runners should reach the socket/API.

If exposing the Docker API over TCP, secure transport, authentication, and network access; never expose an unauthenticated daemon API to internal networks or the Internet.

### Rootless Podman

Rootless mode generally isolates container privileges from host root, yet still requires:

- Properly configured user namespaces/`subuid`/`subgid`.
- Correct permissions on host paths for bind mounts; UID/GID mapping may differ between host and container.
- Matching storage paths and user sessions. `sudo podman` manages rootful containers and will not display rootless ones.
- Attention to low ports, firewalls, and kernel/distro limits (e.g., using port 8081 avoids needing privileged port binding rights).
- Quadlet/user systemd, lingering, and reboot persistence setup.

Never set `privileged: true` or relax security profiles merely to silence permission errors. For both Docker and Podman, the container runtime forms a core part of the host security boundary.

## 12. Validating Changes Before Rollout

Before live deployment, apply layered checks:

1. **Verify runtime:** `ansible --version`, `ansible-galaxy collection list`, confirm host engine binaries and module requirements.
2. **Verify inventory:** `ansible-inventory --graph` and `--list-hosts` to avoid targeting the wrong Docker/Podman group or staging/production.
3. **Syntax/quality:** `ansible-playbook --syntax-check`, `ansible-lint` if available, verifying FQCNs and actual parameters.
4. **Simulation:** run `--check` and `--diff` if supported, understanding their limits; actions like image pulls or network creation may not be fully predicted.
5. **Single-host test:** use `--limit` and test images/services, verifying HTTP/health checks on the managed host.
6. **Rollout:** deploy in groups, monitor health/metrics, and keep image and config rollback steps ready.

Example:

```bash
ansible-inventory -i inventories/lab/hosts.yml --graph

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/docker-web.yml --list-hosts

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/docker-web.yml --syntax-check

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/docker-web.yml --check --diff --limit docker_hosts

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/podman-web.yml --syntax-check
```

**Check-mode limitations:**

- `check_mode` and `diff_mode` support varies by **module and collection version**. `docker_container` supports change simulation and diffs; do not assume `podman_container` or `docker_compose_v2` behave identically.
- When check mode does not actually pull images or create networks, subsequent tasks depending on uncreated state may fail or yield incomplete predictions.
- Tasks with `check_mode: false` execute real changes even when the playbook runs with `--check`; always read playbooks before running against critical hosts.
- Image/config changes can trigger container recreation. `--check` reporting `changed` does not guarantee zero downtime or zero data loss on the live run.
- `--diff` or container logs may expose secrets, private registry URLs, or sensitive configs; restrict logging and use `no_log: true` or `diff: false` on appropriate tasks.

In pipelines, record test results against **exact Docker/Podman, Ansible, and collection versions**, as behavior shifts across releases can alter state management.

## 13. Organizing Roles, Variables, and CI/CD for Multiple Hosts

As projects grow, separate engine-specific logic into dedicated roles:

```text
roles/
├── docker_web/
│   ├── defaults/main.yml
│   └── tasks/main.yml
└── podman_web/
    ├── defaults/main.yml
    └── tasks/main.yml
```

Roles can share application-level variables like `web_image` and `web_host_port`, while keeping module calls cleanly tailored to Docker or Podman. Store application secrets in Ansible Vault-encrypted files or a secret manager; roles reference variable names without embedded passwords.

A sound pipeline:

```mermaid
flowchart LR
    A["PR changes image/config"] --> B["Lint + syntax"]
    B --> C["Check mode and staging test"]
    C --> D["Review + approval"]
    D --> E["Deploy via inventory + limit"]
    E --> F["Health check and monitoring"]
    F --> G["Report version and result"]
```

In PR reviews, inspect **image/tag/digest**, registry, port changes, bind mounts/volumes, container user, recreation impact, network reachability, secrets, and staging/production differences. Changing a single `image: ...` line can swap the entire binary, filesystem, and runtime behavior inside the container.

During incidents, **`git revert` only restores desired source code**; you must redeploy compatible images/configs, restore data if needed, and verify health/metrics. Never confuse rolling back an image with rolling back database data.

## 14. Common Troubleshooting

| Symptom | First Place to Check | Remediation |
| --- | --- | --- |
| `couldn't resolve module/action 'community.docker.docker_container'` | Control node, collection search path | Install and verify `community.docker` with `ansible-galaxy collection list`/`ansible-doc` |
| `couldn't resolve module/action 'containers.podman.podman_container'` | Control node | Install `containers.podman`, verify collection version and FQCN |
| Docker daemon unreachable | Docker host | Check engine, socket/API, user permissions, `docker_host` endpoint |
| Docker module fails on Python dependencies | Module execution host | Check Python interpreter and module/version *Requirements*; do not assume Docker SDK is always required |
| `podman: command not found` | Podman managed host | Install Podman, check `PATH` and task execution user |
| Rootless Podman "container not found" | Podman managed host/user | Check whether the exact same user ran it or if `become: true` was accidentally set |
| Container runs but port unreachable from laptop | Bind address/network | `127.0.0.1:8080:80` listens only on host loopback; use approved SSH tunnel/proxy or publish design |
| Bind mount fails with permission denied | Host filesystem, SELinux, namespaces | Check UID/GID, ownership, labels, and policy; avoid disabling security |
| Playbook always reports `changed` | Module/config/image | Check image tags, recreate/restart options, idempotency, and collection version |
| Changing image causes data loss or downtime | Container lifecycle and storage | Review recreate behavior, persistent volumes, backups, migrations, and rollout plan |
| Podman container disappears after reboot | systemd/user session | Check Quadlet/systemd, lingering, and appropriate startup policy |
| CI passes syntax yet deploy fails | Managed host/credentials/runtime | Syntax checks do not validate engine sockets, permissions, registry, network, or images |

### Layered diagnosis workflow

1. **Module not found:** resolve collection/FQCN on the controller first.
2. **Module loads but cannot reach engine:** resolve Docker socket or Podman binary and user on the execution host.
3. **Engine works but registry/image fails:** check image name, DNS, TLS, credentials, CPU architecture, and registry policy.
4. **Container created yet app fails:** inspect logs/health, env vars, mounted files, ports, and networks.
5. **Re-run causes changes:** analyze container config, tag/digest, recreate policy, and image cache.

Do not run `-vvvv` and paste raw logs into public issues: verbose logs can leak credentials, internal paths, or sensitive data.

## 15. Controlled Hands-On Exercise

Suppose a lab has:

- A Linux host `docker-lab.example.test` with Docker Engine installed.
- A Linux host `podman-lab.example.test` with Podman and rootless mode configured for user `podman_runner`.
- A control node with `ansible-core`, `community.docker`, and `containers.podman`.

**Tasks:**

1. Create an inventory separating `docker_hosts` and `podman_hosts`. Replace example hostnames with real machines before running live.
2. Use `ansible-doc` to confirm `docker_container` uses `published_ports` and `podman_container` uses `publish`.
3. Run `--syntax-check` on both playbooks and inspect `--list-hosts`.
4. Once authorized on the lab, run the Docker playbook against the Docker host and the Podman playbook against the Podman host.
5. Inspect containers with `docker ps` or `podman ps` **on the managed host under the exact user**; test the HTTP endpoint via that host's loopback.
6. Re-run the playbooks **without changing configuration**; observe `changed`/`ok` and explain any remaining changes.
7. Change `web_host_port` in the lab and predict whether the container will be recreated. Discuss health checks, downtime, and rollback.
8. Draft a sample PR updating an image/tag, documenting image source, security impact, rollback, and verification plan.

### Passing criteria

An exercise passes when the learner picks the right **engine/collection**, clarifies where modules and containers run, keeps passwords out of plaintext inventory, distinguishes rootless runtimes, verifies application health, and understands check-mode limits.

### Self-check questions

**Q1.** A machine runs Podman, yet a playbook uses `community.docker.docker_container`. Is it guaranteed to work?

**Answer:** No. Docker modules talk to the Docker API/daemon. Some Podman configurations expose a Docker-compatible API, yet compatibility cannot be assumed by default; use `containers.podman.podman_container` for Podman and test against the actual environment.

**Q2.** `community.docker` is installed on the controller, yet the Docker host reports it cannot reach the daemon. What is missing?

**Answer:** Collections do not install/start the daemon or grant socket permissions. Verify the engine on the host, socket/endpoint, Python requirements, and task user permissions.

**Q3.** With rootless Podman, is changing `become: false` to `become: true` just a way to "make it run more reliably"?

**Answer:** No. It can switch containers to rootful mode under root, changing storage, identity, permissions, and runtime entirely; choose intentionally per security design.

**Q4.** Why does `state: started` on a container not prove the application is ready?

**Answer:** It reflects container/process status only, not whether the app finished initializing or serves requests. Health checks and application probes are required.

**Q5.** A Docker module complains about a missing `docker` Python SDK even though current `community.docker.docker_container` docs require none. What should you do?

**Answer:** Verify the exact module name, collection version, Python interpreter, and its Requirements section. You may be calling a different module or an older version; never install dependencies blindly.

**Q6.** Changing an image triggers container recreation and in-container data disappears. Does `git revert` automatically restore that data?

**Answer:** No. Persistent volumes/storage and backups must be designed separately; reverting manifests only restores desired configuration, requiring a separate data recovery plan.

## 16. Pre-Flight Checklist for Container Operations with Ansible

- [ ] Distinguished Docker Engine vs. Podman on every managed host.
- [ ] Installed `community.docker` or `containers.podman` on the controller and verified via `ansible-doc`.
- [ ] Cross-checked compatible versions of `ansible-core`, collections, Python, Docker/Podman, and required plugins.
- [ ] Identified where modules run, where engines run, and relevant sockets/APIs or binaries.
- [ ] Organized inventories/variables separating hosts, environments, and access permissions.
- [ ] Decided rootful/rootless mode, exact user accounts, filesystem ownership, and SELinux labels where needed.
- [ ] Selected trusted image sources, managed tags/digests, registry auth, and safe secret handling.
- [ ] Reviewed port mappings and network isolation, avoiding unnecessary open ports.
- [ ] Evaluated lifecycle, recreate impact, restarts, persistent volumes, and data backups.
- [ ] Ran lint/syntax/inventory checks, check mode where supported, and lab validation.
- [ ] Prepared health checks, monitoring, batched rollouts, and a rollback plan.
- [ ] Stored changes via Git/PRs, pinned dependency versions, and controlled CI artifacts.

## Key Takeaways

- **Docker → `community.docker`; Podman → `containers.podman`.** Collections do not replace installing container engines.
- **FQCNs and modules have distinct semantics.** `docker_container` and `podman_container` both manage containers, yet differ in parameters and engine access models.
- **Wherever a module runs, its requirements must reside there.** In the SSH pattern here, that is the managed host; containers also run on the Docker/Podman host.
- **Rootless Podman depends on the exact user**, storage, and runtime; flipping `become` changes the entire container set being managed.
- **`state: started` does not equal a healthy app**, and container recreation risks downtime/data loss without persistent storage.
- **Production operations require version pinning, secrets, health checks, and testing.** `--check` is a predictive aid, not a substitute for runtime verification.

### References

- [Ansible — community.docker collection](https://docs.ansible.com/projects/ansible/latest/collections/community/docker/index.html): list of modules and plugins for Docker.
- [Ansible — community.docker.docker_container](https://docs.ansible.com/projects/ansible/latest/collections/community/docker/docker_container_module.html): container lifecycle, API, requirements, port mapping, check/diff, and recreate behavior.
- [Ansible — community.docker.docker_compose_v2](https://docs.ansible.com/projects/ansible/latest/collections/community/docker/docker_compose_v2_module.html): Docker Compose v2 CLI plugin and compatibility requirements.
- [Ansible — containers.podman collection](https://docs.ansible.com/projects/ansible/latest/collections/containers/podman/): Podman modules for images, networks, volumes, pods, and Quadlet.
- [Ansible — containers.podman.podman_container](https://docs.ansible.com/projects/ansible/latest/collections/containers/podman/podman_container_module.html): container state, `publish`, rootless mode, and parameters.
- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): requirements and collection version management.
- [Docker Documentation — Docker Engine](https://docs.docker.com/engine/): daemon, Docker API, security, and containers.
- [Podman Documentation](https://docs.podman.io/): rootless, pods, Quadlet, and systemd.

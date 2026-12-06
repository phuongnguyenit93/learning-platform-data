# Running API Tasks on the Control Node or a Delegated Machine in Ansible

## 1. The Cloud and Container Problem

Not every Ansible task needs to run on the machines listed in `hosts`. When deploying applications to the cloud or container platforms, a playbook may need to call **management APIs** to look up release versions, create cloud resources, update Kubernetes configurations, or inspect registry status. These APIs are typically accessed from the **control node** or a **delegated machine** that has the appropriate network access, tools, and credentials, rather than from every application host.

For example, an inventory has 20 `appservers`, yet the system only needs to query the release API **once** to retrieve the approved application version. Placing the API call as a normal task inside a play targeting `hosts: appservers` would cause Ansible to call the API 20 times, once from each host. That is both redundant and requires all 20 machines to have API permissions and network egress. The right design separates the API lookup on the control node from applying the result on target machines.

In the Ansible infrastructure configuration management track, this topic connects knowledge of **inventories, playbooks, modules, Jinja2 variables, roles, collections, and Vault** to Cloud and container operations: knowing where modules run, where credentials reside, and which authorization boundaries infrastructure changes cross.

After this lesson, you will be able to:

1. Distinguish **control node**, **managed host**, **delegated host**, and API services.
2. Use `hosts: localhost`, `connection: local`, or `delegate_to` to control where tasks execute.
3. Use `ansible.builtin.uri` to query or send authenticated HTTP API requests and validate responses.
4. Understand `run_once`, `serial`, `inventory_hostname`, `register`, `set_fact`, and `delegate_facts` when executing from a delegated machine.
5. Integrate API results into multi-host application deployments and use specialized collections for cloud/containers.
6. Protect tokens, avoid duplicate API calls, anticipate impact, and diagnose network or permission errors.

## 2. Which Machines Participate in a Run?

| Component | Role | Example |
|---|---|---|
| **Control node** | Machine running the `ansible-playbook` process, reading inventory and building tasks | DevOps laptop, CI runner, Controller/AWX execution environment |
| **Managed host** | Machine in the `hosts` target set of the play | `app01`, `app02`, Linux or Windows VMs |
| **Delegated host** | Machine actually executing a task marked with `delegate_to` | `localhost`, bastion/gateway `api_runner` permitted to call cloud APIs |
| **API endpoint** | Service receiving HTTP/API requests from where the module executes | Release API, Kubernetes API server, AWS API, internal registry |

```mermaid
flowchart LR
    C[Control node: ansible-playbook] --> T[Task in playbook]
    T -->|Normal| H[Managed host: app01]
    T -->|delegate_to localhost| L[Control node runs module]
    T -->|delegate_to api_runner| R[Delegated machine]
    L --> API[Cloud or container API]
    R --> API
    H --> APP[Configure app on host]
```

**Core principle:** `hosts` determines **which inventory hosts the play applies to**, while `delegate_to` changes **where a single task's module executes**. Even when a task is delegated, `inventory_hostname` remains the original host of that task iteration unless you explicitly reference another variable. Without `delegate_to`, standard modules run on each selected host; action/plugins inherently executed on the controller are exceptions requiring per-module documentation checks.

With `delegate_to: localhost`, the control process builds the task and the module executes inside the local job runtime. On **Automation Controller/AWX**, `localhost` is typically the job runner or execution environment, **not** the triggering user's laptop. With `delegate_to: api_runner`, the module is transferred to `api_runner` and executed there; network connectivity to the API, Python SDKs, and filesystem permissions must exist on that delegated machine.

The `ansible.builtin.uri` module in these examples targets **POSIX** execution hosts (Linux/macOS). If you need to make an HTTP API call **directly on a Windows machine**, use `ansible.windows.win_uri` and the corresponding Windows connection. Delegating an `ansible.builtin.uri` task to a Windows host over WinRM does not turn a Linux module into a Windows module.

## 3. Three Patterns for Controlling Execution Location

### 3.1. A dedicated `hosts: localhost` play

When an API task applies to the entire deployment (e.g., fetching a single release version), the clearest pattern is a separate play running on localhost:

```yaml
---
- name: Fetch release info on control node
  hosts: localhost
  connection: local
  gather_facts: false
  become: false
  tasks:
    - name: Check API connectivity
      ansible.builtin.uri:
        url: https://api.example.test/health
        method: GET
        status_code: 200
        validate_certs: true
      register: api_health
      changed_when: false
      check_mode: false
```

If the inventory does not define `localhost`, Ansible can create an **implicit localhost** in many cases. Declaring `connection: local` makes intent explicit: do not SSH back into the controller itself. `become: false` prevents accidentally inheriting privilege escalation from a play or environment.

In some Python virtualenv setups, when defining a local connection manually, you may need `ansible_python_interpreter: '{{ ansible_playbook_python }}'` so modules use the exact interpreter running Ansible rather than another system Python. The GET task above sets `check_mode: false` so **the read-only query still executes** during `--check` runs; do this only when the endpoint causes no state changes.

Advantage: a localhost play runs API tasks once, cleanly separates API calls from app hosts, and passes data to subsequent plays via `hostvars['localhost']`.

### 3.2. `delegate_to: localhost` inside a managed-hosts play

Sometimes each host needs to report its own status to an API, yet the hosts themselves lack API access:

```yaml
---
- name: Report each host to management system
  hosts: appservers
  gather_facts: false
  tasks:
    - name: Send hostname to API from control node
      ansible.builtin.uri:
        url: https://api.example.test/v1/host-reports
        method: POST
        body_format: json
        body:
          host: '{{ inventory_hostname }}'
          status: ready
        status_code: [200, 201, 202]
        validate_certs: true
      delegate_to: localhost
      become: false
```

This task executes on the control node **once per host** in the play. With 20 hosts, there will be 20 API requests; that fits per-host reporting but does not fit operations meant to happen once globally. A write API like this must prevent duplicate records on playbook re-runs; `POST` is not inherently idempotent.

### 3.3. `delegate_to: api_runner` on a gateway machine

Some organizations allow only machines in a management network to call cloud APIs. You can define `api_runner` in inventory with appropriate SSH credentials and Python, then delegate tasks to it:

```yaml
- name: Query API from management gateway machine
  ansible.builtin.uri:
    url: https://api.internal.example.test/v1/status
    method: GET
    validate_certs: true
    status_code: 200
  delegate_to: api_runner
  become: false
  register: delegated_api_result
  changed_when: false
```

`api_runner` must be reachable by Ansible; merely naming it in `delegate_to` does not automatically open an intermediate network hop or proxy. The API call uses **the network path from `api_runner` to the endpoint**. If the delegated node needs Python libraries/SDKs, they must be installed in the Python environment used by Ansible modules on that delegated node.

A delegated task still belongs to the **original host context** regarding execution scheduling and `inventory_hostname`. Therefore, if the task above sits in a `hosts: appservers` play, Ansible will still invoke the API once per app server, only originating from `api_runner`. To call the API once overall, use a separate play targeting `api_runner` or design with `run_once` keeping the caveats in section 8 in mind.

## 4. `ansible.builtin.uri`: General Module for REST API Calls

`ansible.builtin.uri` sends HTTP(S) requests **from wherever the module executes**. It fits internal APIs or endpoints without a dedicated Ansible module. Common parameters:

| Parameter | Meaning | Example |
|---|---|---|
| `url` | Full endpoint | `https://api.example.test/v1/releases` |
| `method` | HTTP verb | `GET`, `POST`, `PUT`, `PATCH`, `DELETE` |
| `headers` | HTTP headers such as `Accept`, `Authorization` | `Authorization: Bearer ...` |
| `body_format: json` | Serializes `body` to JSON; sets appropriate Content-Type | Send object in body |
| `status_code` | List of HTTP statuses considered valid | `[200, 201]` |
| `return_content` | Returns response body when needed | `true` |
| `validate_certs` | Verify HTTPS certificates | `true` |
| `timeout` | Request timeout limit | `30` seconds |
| `url_username`, `url_password` | Basic Auth if required by API | Protected variables |
| `force_basic_auth` | Send Basic Auth preemptively if needed | Enable only when endpoint is trusted and requires it |

Example API protected by a Bearer token:

```yaml
- name: Fetch approved application version metadata
  ansible.builtin.uri:
    url: https://api.example.test/v1/releases/demo-api/production
    method: GET
    headers:
      Accept: application/json
      Authorization: 'Bearer {{ release_api_token }}'
    status_code: 200
    return_content: true
    validate_certs: true
    timeout: 30
  delegate_to: localhost
  become: false
  register: release_response
  changed_when: false
  no_log: true
```

When the response has a valid `Content-Type: application/json`, the `uri` result normally includes parsed JSON data in `release_response.json`; you can check `release_response.status`, `release_response.json.version`, and documented fields. **Do not assume every API returns JSON**, or that error responses include a `json` field; validate the response schema before accessing nested fields.

`changed_when: false` expresses that `GET` is read-only. `no_log: true` prevents tokens and sensitive response contents from appearing in normal Ansible output. Do not blindly put `no_log` on every task as it hinders troubleshooting; mask only tasks carrying sensitive data and print sanitized results when visibility is needed.

For APIs returning `404` when a resource does not exist yet, you can accept `status_code: [200, 404]` and handle both branches explicitly. When an API returns `429`, `500`, `502`, or times out, evaluate retry/backoff, rate limits, and HTTP verb idempotency before resending requests.

## 5. Complete Example: Query Release on Control Node, Deploy Across Multiple Machines

Scenario: the release API stores metadata for the approved `demo-api` production version. The API returns JSON matching a hypothetical contract:

```json
{
  "version": "1.8.3",
  "sha256": "<64-character hex SHA-256 string of the approved artifact>"
}
```

This is **illustrative data**, not a real response. The `example.test` domain, app name, paths, and inventory here must be replaced with real lab values. For checksum validation to be meaningful, this endpoint must be an **authenticated release source with controlled publishing permissions**; never fetch a hash from an untrusted source and treat it as proof of artifact safety.

Suppose the control node has connectivity to the release API and application machines can reach the HTTPS artifact repository. In CI, the token is supplied via the `RELEASE_API_TOKEN` environment variable from a secret store. Never commit tokens directly into the repository.

### 5.1. Inventory

```yaml
# inventory.yml
---
all:
  children:
    appservers:
      hosts:
        app01.example.test:
          ansible_host: 192.0.2.10
        app02.example.test:
          ansible_host: 192.0.2.11
```

These two addresses come from the documentation example range. They are not live hosts you can connect to directly for the lab.

### 5.2. Two-play playbook

```yaml
# deploy-demo-api.yml
---
- name: Fetch approved release info on control node
  hosts: localhost
  connection: local
  gather_facts: false
  become: false
  vars:
    ansible_python_interpreter: '{{ ansible_playbook_python }}'
    release_api_url: https://api.example.test/v1/releases/demo-api/production
    release_api_token: "{{ lookup('ansible.builtin.env', 'RELEASE_API_TOKEN') }}"

  tasks:
    - name: Confirm control node received API token
      ansible.builtin.assert:
        that:
          - release_api_token | length > 0
        fail_msg: 'Missing RELEASE_API_TOKEN from authorized secret store'
      no_log: true

    - name: Read release metadata from API
      ansible.builtin.uri:
        url: '{{ release_api_url }}'
        method: GET
        headers:
          Authorization: 'Bearer {{ release_api_token }}'
          Accept: application/json
        status_code: 200
        return_content: true
        validate_certs: true
        timeout: 30
      register: release_response
      changed_when: false
      check_mode: false
      no_log: true

    - name: Validate release metadata contract
      ansible.builtin.assert:
        that:
          - release_response.json is defined
          - release_response.json is mapping
          - release_response.json.version is defined
          - release_response.json.sha256 is defined
          - release_response.json.version is match('^[A-Za-z0-9][A-Za-z0-9._-]*$')
          - release_response.json.sha256 is match('^[0-9A-Fa-f]{64}$')
        fail_msg: 'Release API returned invalid metadata'
      no_log: true

    - name: Store release values to deploy for next play
      ansible.builtin.set_fact:
        approved_release_version: '{{ release_response.json.version }}'
        approved_release_sha256: '{{ release_response.json.sha256 }}'

- name: Distribute the same release across application servers
  hosts: appservers
  become: true
  gather_facts: false
  serial: 2
  vars:
    artifact_version: "{{ hostvars['localhost']['approved_release_version'] }}"
    artifact_sha256: "{{ hostvars['localhost']['approved_release_sha256'] }}"
    artifact_dir: /opt/demo-api/releases
    artifact_filename: "demo-api-{{ artifact_version }}.jar"

  tasks:
    - name: Create release storage directory
      ansible.builtin.file:
        path: '{{ artifact_dir }}'
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Download exact artifact and verify SHA-256
      ansible.builtin.get_url:
        url: 'https://artifacts.example.test/demo-api/{{ artifact_version }}/{{ artifact_filename }}'
        dest: '{{ artifact_dir }}/{{ artifact_filename }}'
        checksum: 'sha256:{{ artifact_sha256 }}'
        owner: root
        group: root
        mode: '0644'
        validate_certs: true

    - name: Compute file checksum on target machine
      ansible.builtin.stat:
        path: '{{ artifact_dir }}/{{ artifact_filename }}'
        checksum_algorithm: sha256
        get_checksum: true
      register: artifact_file

    - name: Confirm artifact received matches approved release
      ansible.builtin.assert:
        that:
          - artifact_file.stat.exists
          - artifact_file.stat.isreg
          - (artifact_file.stat.checksum | lower) == (artifact_sha256 | lower)
        fail_msg: 'Artifact on target machine does not match approved release'
```

Execution flow:

1. **Play 1** runs solely on `localhost`, validates the token, calls the metadata API, and checks the JSON structure.
2. `set_fact` stores `approved_release_version` and `approved_release_sha256` on `localhost` for the duration of the playbook run.
3. **Play 2** uses `hostvars['localhost']` to read those exact two values for all `appservers`. No extra API calls are made per host.
4. `get_url` runs on **each managed host**, verifying the checksum during download; `stat`/`assert` verifies the final path and file.
5. The playbook stops after staging the artifact. Activating the new service or container should happen in a subsequent step after required checks and approvals.

**Limitations:** This is an illustrative design requiring an API matching the assumed schema and target machines with write permissions and connectivity to the artifact registry. Real deployments must handle artifact repository auth, Java runtime versions, health checks, and rollback. If Play 1 fails, Play 2 lacks the inputs to proceed; do not fall back to an unapproved release.

## 6. When Only the Control Node Has Internet Access

In many private cloud or segmented production environments, application servers cannot access external repositories. In that case, you can **download the artifact once on the control node and transfer it via Ansible**. The key difference from section 5 is the file transfer direction:

| Design | Where Download Actually Runs | Destination | Distribution Module |
|---|---|---|---|
| `get_url` in `hosts: appservers` play | Each `appserver` | Same `appserver` | None needed once downloaded on host |
| `get_url` in `hosts: localhost` play | Control node | Each `appserver` | `ansible.builtin.copy` with local `src` |
| `get_url` with `delegate_to: api_runner` | Delegated machine | Managed hosts | Requires explicit transfer from delegated host to control/managed host |

Example downloading on the control node (assuming verified `artifact_version` and `artifact_sha256`):

```yaml
- name: Download artifact on control node
  ansible.builtin.get_url:
    url: 'https://artifacts.example.test/demo-api/{{ artifact_version }}/demo-api-{{ artifact_version }}.jar'
    dest: '/var/tmp/demo-api-{{ artifact_version }}.jar'
    checksum: 'sha256:{{ artifact_sha256 }}'
    mode: '0600'
    validate_certs: true
  delegate_to: localhost
  become: false
  run_once: true

- name: Copy artifact from control node to managed hosts
  ansible.builtin.copy:
    src: '/var/tmp/demo-api-{{ artifact_version }}.jar'
    dest: '/opt/demo-api/releases/demo-api-{{ artifact_version }}.jar'
    owner: root
    group: root
    mode: '0644'
```

This is a **supplemental task snippet**, assuming the target directory exists on managed hosts and storing in `/var/tmp` on the control node is permitted. Create a dedicated cache directory with minimal permissions, clean up files after the job, and re-verify SHA-256 on each managed host. `copy` omits `remote_src: true` because `src` resides on the controller. Conversely, if the source already sits on the managed host, `remote_src: true` applies.

Note that `run_once` in a play using `serial` executes once **per batch** (see section 8); if you need a download to happen strictly once for the entire workflow, put it in a separate `hosts: localhost` play before the deployment play. In Controller/AWX, the local filesystem of the execution environment may be wiped after the job; do not treat `/var/tmp` as persistent cache.

## 7. Calling APIs via a Delegated Machine: Network, Runtime, and Results

Suppose `api_runner` is a Linux host inside the management network that can reach cloud APIs, while the control node and appservers lack direct network access. A minimal inventory can declare:

```yaml
# inventory.yml - supplemental snippet for example
all:
  children:
    api_gateways:
      hosts:
        api_runner:
          ansible_host: 192.0.2.50
```

SSH auth variables for `api_runner` should come from the environment's inventory/credential store; the example intentionally omits passwords. Ansible **connects to `api_runner` like a managed host** to execute modules, so that account must be allowed to run Python modules and reach the API over the network. Root privileges are not needed for read-only HTTP status requests.

### 7.1. Dedicated API play running directly on the gateway

If the goal is to call an API once from the gateway, create a separate play targeting the gateway directly instead of delegating from the entire application group:

```yaml
---
- name: Check registry from management gateway machine
  hosts: api_runner
  gather_facts: false
  become: false
  tasks:
    - name: Call registry API over gateway network
      ansible.builtin.uri:
        url: https://registry.internal.example.test/v2/
        method: GET
        status_code: [200, 401]
        validate_certs: true
        timeout: 15
      register: registry_probe
      changed_when: false

    - name: Print HTTP status without token or body
      ansible.builtin.debug:
        msg: 'Registry status: {{ registry_probe.status }}'
```

With Docker Registry v2, HTTP `401` can be the expected response from an endpoint requiring authentication; it proves HTTP connectivity works **but does not prove image pull permissions**. Follow up by calling an authorized API with valid credentials and checking real requirements. The domain in the example is not a real registry.

### 7.2. Delegating a single task from the current play

```yaml
- name: Check API from api_runner instead of each appserver
  ansible.builtin.uri:
    url: https://api.internal.example.test/v1/health
    method: GET
    status_code: 200
    validate_certs: true
  delegate_to: api_runner
  become: false
  register: api_probe
  changed_when: false
```

This task executes on the gateway, yet `api_probe` is **registered in the original host's context** currently processed by the play. If the play targets multiple appservers, each host gets its own result. `delegate_to` does not automatically save `api_probe` under `hostvars['api_runner']`, nor does it reduce the number of API calls.

`delegate_facts: true` can be used with modules returning Ansible facts or `set_fact` to assign facts to the delegated host rather than the original host. However, multiple hosts writing the same fact onto the gateway can produce unpredictable outcomes. When shared variables are needed, the **separate play on localhost/gateway → `set_fact` → deployment play reading via `hostvars`** pattern is clearer and safer.

### 7.3. Variables and libraries must be in the right place

- `inventory_hostname` remains the original managed host name inside a delegated task. Use `hostvars['api_runner']` if you genuinely need variables from the gateway, and `hostvars[inventory_hostname]` for application host data.
- Most **lookup plugins** (such as `lookup('ansible.builtin.env', 'TOKEN')`) are evaluated when rendering expressions on the control node. They do not automatically read environment variables on the gateway even if the task has `delegate_to: api_runner`.
- HTTP requests made by `ansible.builtin.uri` originate from where the module runs. Proxies, DNS, CA certificates, and firewalls on that machine govern connectivity.
- Task-level `environment:` sets environment variables for the module on the delegated host; protect those values and avoid logging them. For API credentials, prefer secret stores and least-privilege issuance mechanisms.
- If using cloud modules backed by a Python SDK, the SDK must reside in the Python interpreter where the module **executes**. With `delegate_to: localhost`, that is the control node/execution environment; with `delegate_to: api_runner`, that is the gateway.

## 8. `run_once`, `serial`, and Avoiding Duplicate API Calls

**`delegate_to` does not mean `run_once`.** Execution count depends on the play's target hosts and task execution strategy. Example:

```yaml
- name: Query API once in the current host batch
  ansible.builtin.uri:
    url: https://api.example.test/v1/releases/demo-api/production
    method: GET
    status_code: 200
  delegate_to: localhost
  become: false
  run_once: true
  register: release_info
  changed_when: false
```

| Context | How Many Times Does the Task Run? | Design Choice |
|---|---|---|
| `hosts: appservers`, no `delegate_to`, no `run_once` | Typically once per appserver | Use for per-host configuration/checks |
| `hosts: appservers`, `delegate_to: localhost`, no `run_once` | Once **on localhost per appserver** | Use when the API must process each host individually |
| `hosts: appservers`, `delegate_to: localhost`, and `run_once: true` | Once across the hosts processed in that batch | Reasonable for shared tasks in simple plays |
| Play using `serial: 2` and `run_once: true` | `run_once` may run once **per batch** of two hosts | Do not use this pattern when an API must only write once per deployment |
| Separate `hosts: localhost` play before `hosts: appservers` play | Once for the localhost play | Suitable for shared metadata and global infrastructure updates |

**Warning on execution strategies:** with some execution strategies like `free`, `run_once` is not guaranteed to behave as you might expect. When an API performs a one-time create/delete operation, use a separate play targeting a single orchestration host or an API with idempotency/locking. `run_once` is also not a distributed lock across concurrent Ansible jobs.

For per-host APIs with rate limits, you can add:

```yaml
- name: Report status per host with concurrency limit
  ansible.builtin.uri:
    url: https://api.example.test/v1/host-status
    method: POST
    body_format: json
    body:
      host: '{{ inventory_hostname }}'
      state: configured
    status_code: [200, 201, 202]
  delegate_to: localhost
  become: false
  throttle: 1
```

`throttle: 1` limits concurrent task execution across hosts within a single job; it does **not** throttle requests from other parallel jobs. For strict API rate limits, enforce controls at the pipeline or gateway level alongside well-calculated retry/backoff logic. Ensure reporting endpoints are idempotent if status reports may be retried.

## 9. Use Dedicated Collections Instead of Manual REST When Appropriate

`ansible.builtin.uri` lets you call any HTTP endpoint, yet for common clouds and containers, **modules in specialized collections** typically express desired state, parse responses, and handle idempotency better. These collections still follow Ansible's execution-location rules.

| Need | Reference Collection/Module | Typical Execution Location & Prerequisites |
|---|---|---|
| Query Kubernetes resources | `kubernetes.core.k8s_info` | Control node/gateway with Kubernetes API access, kubeconfig, and required Python libraries |
| Create/update Kubernetes objects | `kubernetes.core.k8s` | Execution environment with proper RBAC; declare resource definition and `state` |
| Query EC2 on AWS | `amazon.aws.ec2_instance_info` | Control node/gateway with AWS credentials, `boto3`/`botocore`, and AWS API connectivity |
| Manage EC2 | `amazon.aws.ec2_instance` | Least-privilege IAM, appropriate region, and resource tags |
| Query Docker containers | `community.docker.docker_container_info` | Location able to reach Docker daemon/API with version-required libraries |
| Manage Docker containers | `community.docker.docker_container` | Docker API access and accurate image/port/volume config; does not always have to run on the app host itself |

**Example checking a Kubernetes namespace from the control node:**

```yaml
---
- name: Read Kubernetes object from control node
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Find training namespace
      kubernetes.core.k8s_info:
        api_version: v1
        kind: Namespace
        name: training
      register: namespace_info
```

This example assumes `kubernetes.core` is installed, the control node has compatible Python dependencies, and an authorized `kubeconfig` is available. `k8s_info` is read-only; `namespace_info.resources` may be an empty list if the namespace does not exist. Do not assume a kubeconfig on a user's laptop exists when running jobs on Controller/AWX.

**Example checking EC2 via AWS API:**

```yaml
---
- name: Query EC2 from control node
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Get staging environment instances
      amazon.aws.ec2_instance_info:
        region: ap-southeast-1
        filters:
          'tag:Environment': staging
      register: ec2_info
```

This is a read operation. Install the `amazon.aws` collection and required libraries, and provide AWS credentials per organizational IAM policy. IAM roles, environment vars, or credential stores must be configured in the actual **runtime**, never embedding access keys in playbooks.

**Example querying a Docker daemon reachable from where the module runs:**

```yaml
- name: Query demo-api container
  community.docker.docker_container_info:
    name: demo-api
  register: container_info
```

This task succeeds only if the module can connect to the target Docker daemon per Docker connection settings (`docker_host` or corresponding environment variables). If the play runs on the controller while the daemon lives on another host, explicitly configure the endpoint and access; do not assume inventory hosts automatically act as Docker endpoints. Docker socket/API access is usually highly privileged and must have strict account and transport controls.

### Pinning collections and verifying runtime

```yaml
# requirements.yml - structural template only; choose tested versions for your project.
---
collections:
  - name: kubernetes.core
  - name: amazon.aws
  - name: community.docker
```

```bash
# Install into the environment used by ansible-playbook.
ansible-galaxy collection install -r requirements.yml

# Inspect installed collections and module docs.
ansible-galaxy collection list
ansible-doc -t module kubernetes.core.k8s_info
ansible-doc -t module amazon.aws.ec2_instance_info
ansible-doc -t module community.docker.docker_container_info
```

In real deployments, add `version` fields with **tested versions** and build an execution environment containing the matching Python dependencies. Not every collection bundles its own SDKs; `ansible-galaxy collection install` does not replace installing Python libraries or configuring credentials for each API.

## 10. Idempotency and Check Mode with REST APIs

A `GET` task reads data and can set `changed_when: false`. However, `POST`, `PATCH`, `PUT`, and `DELETE` can mutate systems outside Ansible. `ansible.builtin.uri` does not automatically make an arbitrary write operation **idempotent**; you must model the desired state.

### 10.1. Read state first before writing

Suppose an internal API supports `GET /v1/policies/demo-api` returning `200` when present and `404` when absent, and supports `PUT` to create a resource by fixed name:

```yaml
- name: Check policy on API
  ansible.builtin.uri:
    url: https://api.example.test/v1/policies/demo-api
    method: GET
    status_code: [200, 404]
    validate_certs: true
  delegate_to: localhost
  become: false
  register: policy_lookup
  changed_when: false
  check_mode: false

- name: Create policy if missing
  ansible.builtin.uri:
    url: https://api.example.test/v1/policies/demo-api
    method: PUT
    body_format: json
    body:
      name: demo-api
      max_replicas: 3
    status_code: [200, 201, 204]
    validate_certs: true
  delegate_to: localhost
  become: false
  when:
    - policy_lookup.status == 404
    - not ansible_check_mode
  changed_when: true
```

This is a **hypothetical API contract**, not a real cloud API. `GET` is permitted to run even in check mode because it is read-only; the `PUT` task is skipped in check mode. If the policy already exists with different configuration than desired, this example **does not handle drift yet**: you would read the current fields, compare values, and send `PUT`/`PATCH` only when they genuinely differ. The API must clearly define request idempotency and conflict rules.

`ansible.builtin.uri` does not provide full check-mode simulation for every HTTP verb. In environments requiring previews, you can add tasks comparing live data and printing a **sanitized change plan**; never invoke mutating APIs when `ansible_check_mode` is true. A passing `--check` run does not guarantee the cloud API will accept the future change.

### 10.2. Retries and duplicate-submission risk

For safe GETs, bounded retries can handle transient errors:

```yaml
- name: Read health API with bounded retries
  ansible.builtin.uri:
    url: https://api.example.test/health
    method: GET
    status_code: 200
    timeout: 10
  delegate_to: localhost
  become: false
  register: health_response
  retries: 3
  delay: 5
  until: health_response.status | default(0) == 200
  changed_when: false
```

Do not copy a GET retry policy onto a resource-creating `POST` without checking API semantics: if the first call succeeds on the server while the client times out, retrying could create a **second record**. For write APIs, prefer idempotent modules, server-supported idempotency keys, `PUT` against deterministically named resources, or a state reconciliation check before retrying.

## 11. Credentials, Vault, and Transport Security

Cloud APIs, container registries, and release systems commonly use tokens, API keys, service accounts, IAM roles, kubeconfigs, or certificates. **Choosing where a module runs also determines where credentials must be permitted to be used.** For API tasks running on `localhost`, secrets normally go to the runner or execution environment; for a delegated gateway, you need a secure secret delivery mechanism to the gateway or approved gateway-bound credentials.

### 11.1. Supplying tokens from protected sources

In section 5, `lookup('ansible.builtin.env', 'RELEASE_API_TOKEN')` reads the **control node's** environment variables, integrating easily with CI secret stores or platform credential injection. When running locally, operators can use Ansible Vault to store an encrypted variable and pass `--vault-id` at runtime, without committing the Vault decryption password file to Git.

```yaml
# Logical variable example inside an encrypted Ansible Vault file.
release_api_token: '<actual-token-entered-only-via-ansible-vault>'
```

When using Vault, remove environment variable lookups from the playbook or define clear precedence; do not keep conflicting sources under the same variable name. Encrypted Vault files can live in the project, while decryption passwords belong in a separate credential store. Apply `no_log: true` on tasks using tokens; never `debug` those variables and never save sensitive responses as CI artifacts.

### 11.2. TLS, redirects, and network policy

- Always prefer `https://` APIs and `validate_certs: true`; install internal CAs properly instead of disabling certificate verification.
- Keep API URLs on official domains and restrict redirects to external hosts. `ansible.builtin.uri` supports `follow_redirects` and `unredirected_headers`: if redirects must be followed, avoid forwarding `Authorization` outside trusted endpoints.
- Scope IAM roles, Kubernetes RBAC, or tokens to only required resources and HTTP operations. A namespace-read task needs no cluster-delete privileges.
- When using a delegated host, verify network egress from that host. Writing `delegate_to` in YAML does not replace firewall rules, routes, or proxy settings.
- With Kubernetes, kubeconfigs typically contain endpoints and auth credentials; protect those files and restrict who can inspect or attach them to jobs.
- With the Docker API, daemon control privileges can translate into high privilege on the Docker host; never expose unauthenticated sockets/APIs or bind them publicly.

### 11.3. Never print sensitive data

```yaml
- name: Read API with protected token
  ansible.builtin.uri:
    url: https://api.example.test/v1/private/status
    method: GET
    headers:
      Authorization: 'Bearer {{ release_api_token }}'
    status_code: 200
    validate_certs: true
    follow_redirects: none
  delegate_to: localhost
  become: false
  no_log: true
  changed_when: false
```

`no_log` reduces exposure of requests/responses in Ansible output, yet it does not control logs in proxies, API gateways, or provider audit systems. When logging for observability, print only status codes, request IDs, or filtered non-sensitive fields. Never print raw headers, bearer tokens, or full unclassified responses.

## 12. Integrating API Tasks into CI and Automation Controller/AWX

### 12.1. In CI

A cloud deployment CI/CD pipeline can follow this flow:

1. Check out the Ansible project at an approved commit.
2. Prepare the **version-pinned** Python environment and collections; align release manifests.
3. Inject short-lived API tokens from the CI secret store for authorized jobs, avoiding exposing production secrets to untrusted pull requests.
4. Run the API orchestration play on the runner's `localhost` and validate responses before mutating machines.
5. Run deployment against canary/production inventories per approval policies and record release version, job ID, and verification outcomes.
6. Revoke/expire tokens when the job completes; never leave tokens in caches, artifacts, or logs.

For AWS or Kubernetes APIs, use workload identity/IAM roles or service accounts where the platform supports them rather than storing long-lived access keys. Verify whether the identity is available inside the **Ansible execution process** or only during an earlier build step.

### 12.2. In Automation Controller/AWX

| Component | Purpose |
|---|---|
| Project | Supplies playbooks, associated inventories, and code revisions |
| Inventory | Groups managed hosts and, if needed, the `api_runner` gateway |
| Execution Environment | Bundles Ansible, collections, and Python SDKs required to call APIs from `localhost` |
| Credential | Supplies SSH access for gateway/managed hosts or cloud/API credentials via appropriate mechanisms |
| Job Template | Combines project, playbook, inventory, execution environment, and credentials |
| Workflow/Approval | Orchestrates metadata reads, approvals, change execution, and post-deploy verification |

When using `hosts: localhost` or `delegate_to: localhost` in a Job Template, modules execute inside the **job's execution environment**; if it lacks the `kubernetes` Python package or AWS SDK, installing them on a personal laptop will not fix the error. When using `delegate_to: api_runner`, modules execute on the gateway and require corresponding dependencies there. Network, CA, and credential checks must occur **on the exact machine where the module runs**.

A job holding cloud credentials can create or delete resources even if the operator who triggered it cannot view the secret in plaintext. Therefore, control permissions to run/edit Job Templates, attach credentials, and modify projects and inventories; treat them as part of your API access governance policy.

## 13. Troubleshooting by Execution Location

| Symptom | Common Cause | Where to Check |
|---|---|---|
| `uri` cannot reach API | DNS, firewall, proxy, CA, or network path where module executes | Identify whether task runs on localhost, gateway, or managed host and test from that machine |
| `delegate_to: localhost` calls API many times | Task sits inside a multi-host play without `run_once` or a separate play | Split out a localhost play or align call count with intent |
| `run_once` still sends multiple requests | Play uses `serial` splitting hosts into multiple batches | Move global tasks into a separate play before rollout |
| `401 Unauthorized` | Wrong/expired token or missing auth credentials | Verify credential source and scope without printing tokens to logs |
| `403 Forbidden` | Valid identity lacking API/RBAC/IAM permissions | Check least-privilege permissions/roles for the endpoint and resource |
| TLS/CA error | API certificate not trusted in runtime | Install proper CA in delegated host/EE and keep `validate_certs: true` |
| API returns JSON but task fails `undefined` | Response schema mismatch or HTTP error lacks JSON body | Inspect status and schema safely; use `assert` before accessing nested fields |
| `kubernetes.core` reports missing Python module | Collection installed without SDK where module runs | Check Python interpreter and requirements in EE or delegated host |
| `amazon.aws` cannot find credentials | IAM role/token exists only on a different host or job | Verify active identity where AWS API runs and check `region` |
| Docker API refused | Wrong Docker socket/endpoint, TLS, or permissions | Check daemon connectivity permissions without granting excessive privileges |
| `--check` skips API tasks | `uri` lacks full check-mode simulation | Allow read-only GETs with `check_mode: false`; block mutating calls |
| Resource creation repeats on re-runs | Unchecked `POST` or missing idempotency key | Use specialized modules, query before writing, and compare state |
| `register` missing in `hostvars['api_runner']` | `delegate_to` does not transfer `register` ownership | Read variable on original host, or use a dedicated play/`set_fact` and `delegate_facts` appropriately |
| Works locally, fails on Controller | Execution environment differs in versions or lacks SDK/kubeconfig/CA | Compare EE image, collections, networking, and Job Template credentials |

To diagnose consistently, answer in order: **Which play does the task belong to? Which machine runs the module? Does that machine have network connectivity and DNS to the API? Are credentials/SDKs available there? What status/schema did the API return? Are write operations truly idempotent?** Never fix errors by committing tokens into the repository or disabling TLS verification.

### Verifying playbooks before live execution

```bash
# Check playbook and inventory syntax.
ansible-playbook -i inventory.yml deploy-demo-api.yml --syntax-check

# Preview run. Note caveats about get_url and uri in check mode.
ansible-playbook -i inventory.yml deploy-demo-api.yml --check

# Run in an environment with authorized credentials and permissions.
ansible-playbook -i inventory.yml deploy-demo-api.yml

# Re-run to observe whether tasks make unnecessary changes.
ansible-playbook -i inventory.yml deploy-demo-api.yml
```

The example in section 5 requires the `RELEASE_API_TOKEN` environment variable and an authorized live endpoint; sample URLs/IPs are unreachable. With `--check`, `uri` is normally skipped unless read-only GET execution is explicitly enabled; `get_url` also only partially simulates, so check runs may leave no file for `stat`/`assert`. A check run **is not sufficient proof that artifacts or cloud resources were correctly created**. Live verification in a representative environment and final state checks remain mandatory.

## 14. Guided Practice Exercises

### Scenario A — An API needing only one call

**Prompt:** A playbook configures 30 `appservers` and must call an API once to obtain a release version before proceeding. Do you pick `run_once` inside a play using `serial: 5` or a separate `localhost` play?

**Hint:** Split out a **`hosts: localhost` play** to call the API once and store metadata with `set_fact`. The 30-machine play reads via `hostvars['localhost']` and uses `serial` for batched rollouts. `run_once` inside a `serial` play can re-execute on every batch.

### Scenario B — API caller sits in a management network

**Prompt:** Your laptop can SSH to `api_runner` but cannot reach the Kubernetes API. `api_runner` can reach the cluster. Where should `delegate_to` and libraries live?

**Hint:** Use `delegate_to: api_runner` or a `hosts: api_runner` play, install the required collection/SDK where the module executes, and provision appropriate kubeconfig/RBAC there. Verify TLS/CA trust rather than assuming SDKs on your laptop are used remotely.

### Scenario C — Registered result attached to the wrong host

**Prompt:** A task inside a `hosts: appservers` play has `delegate_to: localhost` and `register: api_result`. A later task looks up `hostvars['localhost']['api_result']` and fails as undefined. Why?

**Hint:** `delegate_to` changes where the module executes; `register` results remain attached to the task's **original host**. For shared variables, create a separate `localhost` play with `set_fact`, or distribute results intentionally.

### Scenario D — Check mode skips API validation

**Prompt:** A `uri` GET task runs during live deployment but is `skipped` during `--check`. Should you set `check_mode: false` on every API task?

**Hint:** No. You can allow **read-only GETs** in check mode with `check_mode: false` and `changed_when: false`. For `POST`/`PUT`/`DELETE`, prevent mutating resources during previews; separate read and write steps with explicit conditions.

### Scenario E — Retries create duplicate resources

**Prompt:** A VM creation API times out after the server accepted the request. Ansible retries the `POST` and creates a second VM. How do you redesign this?

**Hint:** Use an idempotent cloud module or an API-supported idempotency key. Check resource ID/state after a timeout before resending. Never assume `until`/`retries` is safe for all write operations.

### Scenario F — Token leak after switching to a gateway

**Prompt:** An API task moves from `localhost` to `api_runner`; a developer prints the entire `register` variable for debugging. What risk arises?

**Hint:** Headers or responses may expose tokens and sensitive data. Use a secret store, set `no_log: true` on sensitive tasks, and display only status codes or filtered fields. Inspect how tokens reach the delegated host and who can view job logs.

## 15. Cloud/Container API Task Design Checklist

- [ ] Clearly distinguish read vs. write APIs and the desired **execution count**.
- [ ] Choose `hosts: localhost`, `delegate_to: localhost`, a play on `api_runner`, or direct execution on managed hosts based on actual network topology.
- [ ] Verify `inventory_hostname`, `run_once`, `serial`, and the scope of `register`/`set_fact` variables.
- [ ] Use module FQCNs; prefer cloud/container collections supporting desired state where available.
- [ ] Install collections and Python dependencies **where the module executes**, including execution environments or delegated gateways.
- [ ] Supply tokens/IAM/kubeconfig from protected sources; restrict permissions and never print secrets to logs.
- [ ] Verify HTTPS, CAs, redirects, proxies, DNS, and network egress from the API-calling machine.
- [ ] Validate `status_code`, JSON schemas, and cases where the API returns unexpected payloads.
- [ ] When using `--limit`, still include required `localhost`/`api_runner` orchestration plays; avoid limiting solely to appservers and losing data needed by later plays.
- [ ] Separate read GETs from write operations; design idempotency and safe retries.
- [ ] Do not treat `--check` as proof that API calls succeeded if the module lacks check-mode support.
- [ ] Test in lab/canary, limit rollouts, and verify cloud/application state after changes.

## 16. Official References

- [Ansible — Controlling where tasks run: delegation and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html): `delegate_to`, `delegate_facts`, local actions, and execution counts.
- [Ansible — Controlling playbook execution: strategies and more](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): `run_once`, `serial`, `throttle`, and batching.
- [Ansible — `ansible.builtin.uri`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html): HTTP APIs, status codes, headers, bodies, TLS, and check mode; on Windows see `ansible.windows.win_uri`.
- [Ansible — `ansible.builtin.get_url`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/get_url_module.html): downloading artifacts and verifying checksums.
- [Collection `kubernetes.core`](https://docs.ansible.com/projects/ansible/latest/collections/kubernetes/core/index.html): modules for querying and managing Kubernetes.
- [Collection `amazon.aws`](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/index.html): modules for managing AWS.
- [Collection `community.docker`](https://docs.ansible.com/projects/ansible/latest/collections/community/docker/index.html): managing Docker APIs and containers.

**Conclusion:** When Ansible drives Cloud and container platforms, what matters is **running modules in the exact location with permissions and network connectivity to the API**, explicitly choosing per-host versus global execution, and managing results consistently across plays. Using `localhost` plays, `delegate_to`, controlled `run_once`, protected credentials, and suitable modules makes API automation safer, reduces redundant requests, and deploys across many machines using the same verified release data.

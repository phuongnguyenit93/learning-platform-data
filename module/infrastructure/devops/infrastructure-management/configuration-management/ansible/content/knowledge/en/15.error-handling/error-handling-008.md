# Waiting for Services with wait_for or Checking HTTP with uri

## 1. Why wait and verify readiness?

When operating infrastructure with Ansible, many tasks are asynchronous in practice. A playbook may install packages, write configuration files, start services, or call deployment APIs; however, a task returning success does not mean the service is ready to serve incoming requests.

For example, after starting a web service:

- The process has spawned, yet the socket is not listening yet.
- The TCP port is open, yet the application is still initializing caches or database connections.
- The HTTP endpoint returns 503 while dependencies are not ready.
- The `/health` endpoint returns 200, yet the payload reports degraded.

Ansible offers two modules commonly used for these situations:

- **ansible.builtin.wait_for**: waits for a connection or resource condition, such as a TCP port opening/closing, a file appearing, or a socket path existing.
- **ansible.builtin.uri**: sends HTTP/HTTPS requests and inspects status codes, headers, response bodies, or API JSON data.

`wait_for` verifies a foundational technical condition. `uri` verifies behavior at the HTTP layer. The two modules complement each other; never treat "port open" as equivalent to "application works properly."

## 2. Choosing wait_for or uri?

| Requirement | Appropriate module | What it proves |
|---|---|---|
| TCP port starts listening | `wait_for` | TCP connection to host/port succeeds from the probe location |
| TCP port closed | `wait_for`, `state: stopped` | Port closure observed within timeout |
| File appears | `wait_for` with `path` | Path/file exists |
| Unix socket appears | `wait_for` with `path` | Socket path exists |
| HTTP endpoint returns desired status | `uri` | Request received an accepted status code |
| API returns JSON with specific fields | `uri` + `register` + `assert`/`until` | Response matches declared content contract |
| HTTPS endpoint | `uri` | Valid HTTPS response per TLS verification policy |
| Users can reach the service | `uri` from probe host/load balancer | Access path verified from where request executes |

~~~mermaid
flowchart TD
    A["Need to wait for post-deploy condition"] --> B{"TCP, file, or socket condition?"}
    B -->|"Yes"| C["ansible.builtin.wait_for"]
    B -->|"No"| D{"Need to verify HTTP/HTTPS/API?"}
    D -->|"Yes"| E["ansible.builtin.uri"]
    D -->|"No"| F["Pick protocol-appropriate probe"]
    C --> G["Verify readiness per requirements"]
    E --> G
    F --> G
~~~

For example, waiting for port 8080 to open is sensible right after process startup; next, call `/health` and require JSON `status=ok` to confirm readiness. If a service uses a non-HTTP protocol, `uri` is not the right tool.

## 3. Waiting for TCP ports with wait_for

### 3.1. Waiting for a port to start listening

Suppose an application listens on TCP port 8080. A task can wait up to 60 seconds:

~~~yaml
- name: Wait for application to open TCP port 8080
  ansible.builtin.wait_for:
    host: 127.0.0.1
    port: 8080
    state: started
    delay: 2
    timeout: 60
~~~

- `host` is the address the module attempts to connect to. `127.0.0.1` is loopback on the machine where the task actually runs.
- `port` is the TCP port to inspect.
- `state: started` waits until the port starts listening/accepting connections.
- `delay` waits before starting checks.
- `timeout` is the maximum wait duration for the condition.

By default, the module executes on the task's managed node. Therefore, the example probes from the application host itself, not from an end-user machine. To test from a load balancer or monitoring host, run the task on that host, for instance using `delegate_to`.

### 3.2. Waiting for a port to close

Some operations require confirming the old listener is no longer active:

~~~yaml
- name: Wait for old application to stop listening on port 8080
  ansible.builtin.wait_for:
    host: 127.0.0.1
    port: 8080
    state: stopped
    timeout: 45
~~~

`state: stopped` is helpful when stopping services, though a closed port does not prove the process disappeared completely. A process might still exist without binding a socket. If you need to confirm process termination, use service/process management modules or an appropriate check.

### 3.3. Waiting for a file or socket to appear

~~~yaml
- name: Wait for completion marker file to appear
  ansible.builtin.wait_for:
    path: /var/lib/myapp/ready.marker
    state: present
    timeout: 90

- name: Wait for application socket to appear
  ansible.builtin.wait_for:
    path: /run/myapp/myapp.sock
    state: present
    timeout: 30
~~~

A path appearing does not prove the file contents are correct, completely flushed, the socket accepts requests, or permissions are valid. If deeper verification is needed, use `stat`, `slurp`, or a dedicated client/probe after waiting.

## 4. Checking HTTP with uri

### 4.1. Checking status codes

After the port opens, call the health endpoint:

~~~yaml
- name: Verify health endpoint returns HTTP 200
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    status_code: 200
    return_content: true
  register: health_response
  changed_when: false
~~~

If the response status is not listed in `status_code`, the task normally fails. `return_content` retains the response body in the result for subsequent tasks to inspect. `changed_when: false` fits read-only GET requests.

`uri` executes on the task's target host. Calling `127.0.0.1` accesses that host's loopback. To check from the control node, use `delegate_to: localhost`; to check from a probe host, delegate there. Pick the probe location matching the question you want answered: local readiness vs network reachability from another zone.

### 4.2. Checking JSON content

Suppose the API returns:

~~~json
{
  "status": "ok",
  "database": "connected"
}
~~~

You can verify structure and values:

~~~yaml
- name: Call health endpoint and retrieve JSON
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    status_code: 200
    return_content: true
  register: app_health
  changed_when: false

- name: Confirm application and database are ready
  ansible.builtin.assert:
    that:
      - app_health.json is defined
      - app_health.json.status | default('') == 'ok'
      - app_health.json.database | default('') == 'connected'
    fail_msg: "Application has not met readiness contract"
~~~

Accessing the `json` attribute works when the response contains valid JSON for the module to parse. If the API returns plain text, check `content` or headers per contract. Avoid indexing deeply into missing keys; use `default` for optional fields or assertions for clear error messages.

### 4.3. Checking text content

~~~yaml
- name: Check endpoint returning text readiness
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/ready
    method: GET
    status_code: 200
    return_content: true
  register: readiness
  changed_when: false

- name: Require exact response content
  ansible.builtin.assert:
    that:
      - readiness.content | default('') == 'READY'
    fail_msg: "Endpoint did not return READY"
~~~

Exact string comparison is suitable only if the API guarantees no trailing newlines or extra whitespace. In real systems, controlled normalization or JSON parsing is often preferable to raw string comparison.

## 5. Retry, delay, and until

Not every service is ready on the first request. Ansible lets you combine `register`, `retries`, `delay`, and `until`:

~~~yaml
- name: Wait for health endpoint readiness
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    status_code: 200
    return_content: true
    timeout: 5
  register: health_response
  changed_when: false
  retries: 12
  delay: 5
  until:
    - health_response.status | default(0) == 200
    - health_response.json is defined
    - health_response.json.status | default('') == 'ok'
~~~

Ansible retries per the retry count and waits `delay` between attempts. `until` evaluates the registered result; when every condition in the list is true, the task succeeds. If attempts are exhausted while conditions remain false, the task fails.

Actual total runtime also depends on each request's duration. `uri` has a per-request `timeout`; `wait_for` has a `timeout` for the entire wait. Avoid setting a large per-request timeout alongside many retries, as total duration could exceed your deployment window.

### Permitting temporary 503 status

If an application returns 503 during initialization, you can explicitly permit both 503 and 200 and use `until` to wait for 200:

~~~yaml
- name: Wait for API to finish initializing
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    status_code:
      - 200
      - 503
    return_content: true
    timeout: 4
  register: api_health
  changed_when: false
  retries: 10
  delay: 3
  until: api_health.status | default(0) == 200
~~~

This makes sense only when 503 is a defined temporary startup state. Never accept all HTTP statuses just to keep retrying; 401, 404, or TLS/DNS errors indicate misconfigurations that should stop immediately.

Do not set `failed_when: false` broadly just to retry every error. Doing so turns DNS, TLS, or wrong-URL errors into long wait loops and obscures the real cause.

## 6. Combined workflow: wait for port then check HTTP

~~~yaml
---
- name: Deploy and verify web application
  hosts: app_servers
  become: true
  tasks:
    - name: Start application service
      ansible.builtin.service:
        name: myapp
        state: started
        enabled: true

    - name: Wait for TCP port 8080 to listen
      ansible.builtin.wait_for:
        host: 127.0.0.1
        port: 8080
        state: started
        delay: 2
        timeout: 60

    - name: Wait for API health ready status
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        method: GET
        status_code: 200
        return_content: true
        timeout: 5
      register: app_health
      changed_when: false
      become: false
      retries: 12
      delay: 5
      until:
        - app_health.status | default(0) == 200
        - app_health.json is defined
        - app_health.json.status | default('') == 'ok'

    - name: Confirm database is ready
      ansible.builtin.assert:
        that:
          - app_health.json.database | default('') == 'connected'
        fail_msg: "Application opened port but database is not ready"
~~~

Sequence:

1. `service` ensures the application is started.
2. `wait_for` waits for the TCP listener on loopback.
3. `uri` sends HTTP requests and waits for a qualifying response.
4. `assert` verifies additional dependencies in the readiness contract.

This example assumes a service named `myapp`, listening on 8080, returning JSON with `database: connected`. Adjust URL, port, user, permissions, and response contract to your real application. On systemd systems, you can use `systemd_service` instead of `service`.

`become: false` on the `uri` task runs the probe as a regular user when root privileges are unnecessary. Service management privileges are rarely needed to query a health endpoint.

## 7. Probing from another host with delegate_to

### 7.1. Local readiness

Without `delegate_to` and using `127.0.0.1`, each managed node checks its own service. This fits verifying each individual instance after deployment.

### 7.2. Probing from the control node

~~~yaml
- name: Check endpoint from control node
  ansible.builtin.uri:
    url: "http://{{ ansible_host }}:8080/health"
    method: GET
    status_code: 200
    return_content: true
  delegate_to: localhost
  register: external_probe
  changed_when: false
  become: false
~~~

The task still belongs to the current play host, yet the module executes on Ansible's `localhost`. `ansible_host` must be reachable from the control node. Differences in DNS, firewalls, routing, or load balancers can cause this probe to yield different results from a local probe.

### 7.3. Probing through a load balancer

To verify end-user accessibility, call the URL through DNS/load balancer/ingress rather than only backend loopbacks. A single public request can be routed to any backend by the load balancer; hence a public probe alone does not prove every backend is healthy.

A complete workflow often has two layers: local probes per host to catch broken instances, and a load balancer probe after updating the backend pool to confirm overall reachability.

## 8. HTTPS, authentication, and security

### 8.1. HTTPS and certificate verification

~~~yaml
- name: Check HTTPS endpoint
  ansible.builtin.uri:
    url: https://api.example.internal/health
    method: GET
    status_code: 200
    validate_certs: true
    return_content: true
  register: https_health
  changed_when: false
~~~

Keep TLS verification enabled when checking real services. For internal CAs, install the CA into the trust store properly or configure trust settings; never disable verification merely to bypass certificate errors.

### 8.2. Authenticated APIs

~~~yaml
- name: Check authenticated API
  ansible.builtin.uri:
    url: https://api.example.internal/health
    method: GET
    headers:
      Authorization: "Bearer {{ health_api_token }}"
    status_code: 200
    validate_certs: true
  register: secure_health
  changed_when: false
  no_log: true
~~~

`health_api_token` should come from Ansible Vault or a secret manager. `no_log` limits secret exposure in task output but does not replace securing secret sources, cache files, controllers, and external logging systems.

Health endpoints should return minimal data such as status or dependency names. Avoid exposing tokens, connection strings, sensitive queries, or stack traces on unprotected endpoints. Never debug full registered results when responses contain sensitive data.

The `uri` module executes on the selected task host. Proxy environment, DNS, CA trust, and network routes must be configured properly where the request runs. The same URL can behave differently when run on `localhost` versus a managed node.

## 9. Other waiting scenarios

### 9.1. Waiting for a database TCP port

~~~yaml
- name: Wait for database to listen on TCP 5432
  ansible.builtin.wait_for:
    host: "{{ db_host }}"
    port: 5432
    state: started
    timeout: 90
  delegate_to: localhost
  become: false
~~~

Because the task is delegated to the control node, the connection is attempted from the control node to `db_host`. If the control node has no network path to the database while app hosts do, run the probe from an app host or an appropriate probe host.

Port 5432 being open does not prove the database accepts credentials, the schema exists, or business queries succeed. Use specialized modules/clients or health endpoints if deeper verification is required.

### 9.2. Waiting for SSH after provisioning a host

~~~yaml
- name: Wait for new machine SSH readiness
  ansible.builtin.wait_for:
    host: "{{ ansible_host | default(inventory_hostname) }}"
    port: 22
    state: started
    delay: 5
    timeout: 180
  delegate_to: localhost
  become: false
~~~

This probe runs from the control node. Port 22 being open does not prove SSH user, private key, host key, or `become` permissions are right. Once the port is open, still test the Ansible connection and verify host keys from a trusted source.

### 9.3. Waiting for an old listener to stop before restarting

~~~yaml
- name: Wait for old listener to stop before swapping version
  ansible.builtin.wait_for:
    host: 127.0.0.1
    port: 8080
    state: stopped
    timeout: 45
~~~

Wait until the port closes before replacing binaries or starting the new version. Do not rely on this condition to assert the old process finished flushing data or transactions; add dedicated checks if required.

## 10. Setting timeouts and wait budgets

Waiting too briefly causes false negatives; waiting too long ties up resources and delays remediation. Set timeouts per step based on application traits and SLAs.

| Stage | Illustrative duration | Meaning |
|---|---|---|
| Wait for process to open port | Up to 60 seconds | TCP-layer startup |
| Per HTTP request | 5 seconds | Timeout for one request |
| HTTP retries | 12 attempts, 5-second delay | Allows application warm-up |
| Dependency post-checks | Per separate bounds | Database/cache/queue |

Numbers are illustrative. Actual elapsed time includes DNS, TCP handshake, TLS handshake, request processing time, and retry delays.

Base wait budgets on measured p95/p99 startup times, deployment windows, concurrent hosts, downstream dependency load, and alert thresholds. Single-request timeout and overall step timeout are two distinct concepts.

## 11. When waiting fails: intentional handling

`wait_for` or `uri` timing out normally fails the play on affected hosts. That is the right behavior when readiness is mandatory for continuing the rollout.

Example gathering diagnostics when a probe fails:

~~~yaml
- name: Check readiness and gather diagnostics
  block:
    - name: Wait for API readiness
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200
        return_content: true
        timeout: 4
      register: health
      changed_when: false
      retries: 8
      delay: 5
      until: health.status | default(0) == 200

  rescue:
    - name: Gather service status
      ansible.builtin.command:
        argv:
          - systemctl
          - status
          - myapp
          - --no-pager
      register: service_diagnostics
      changed_when: false
      failed_when: false

    - name: Display diagnostic info
      ansible.builtin.debug:
        var: service_diagnostics.stdout_lines
~~~

This example targets Linux with systemd. `failed_when: false` is used intentionally to preserve output even when the service is down; never use it on mandatory readiness steps. If `rescue` completes, Ansible can treat the error as handled and continue. Decide explicitly whether to stop the rollout or trigger a final failure; never let the pipeline treat an unready service as a success.

Use `always` to gather needed data regardless of block success or failure. Never print secrets or full process environments into logs.

Never retry indefinitely. Finite timeouts ensure pipelines terminate, retain diagnostic logs, allow orchestration to trigger retries/rollbacks, and avoid holding deployment slots. Retries fit transient states, not broken URLs, expired certificates, invalid tokens, or blocked firewalls.

## 12. Common pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| `wait_for` times out though service runs | Wrong host/interface, app bound to different IP or namespace | Check bind address, routing, and task execution host |
| Port opens yet `uri` fails | App not ready, wrong status or path | Inspect readiness contract, logs, and response |
| `uri` calls `127.0.0.1` yet misses app | Task ran elsewhere due to `delegate_to` | Verify execution host and URL |
| HTTPS certificate error | Untrusted CA, hostname mismatch, or expired cert | Install CA/fix cert; do not disable TLS verification |
| API returns 401/403 | Wrong token or permissions | Check secret source and scope |
| API repeatedly returns 503 | Dependencies unready or service error | Check database/cache/queue and logs |
| `health.json` undefined | Response is not valid JSON | Check content type/body and API contract |
| Task runs too long | High request timeout combined with retries/delays | Compute total budget and per-layer timeouts |
| Local probe passes yet users still see errors | DNS, LB, ingress, firewall, or TLS issues | Add probes along the user traffic path |
| `failed=0` yet readiness unverified | Probe skipped or failure ignored/rescued | Check `skipped`/`ignored`/`rescued` and final criteria |

## 13. Exercises and self-check

### Scenario A — Waiting for a port

After starting the `catalog` service, wait for TCP 9090 to listen for up to 45 seconds. Write the task.

**Hint:**

~~~yaml
- name: Wait for catalog to listen
  ansible.builtin.wait_for:
    host: 127.0.0.1
    port: 9090
    state: started
    timeout: 45
~~~

### Scenario B — Waiting for HTTP readiness

The API `http://127.0.0.1:9090/health` must return status 200 and JSON field `status` equal to `ok`. The API can take 30 seconds to warm up.

**Hint:** Use `uri`, `register`, `return_content`, short request timeout, `retries`, `delay`, and `until` checking both HTTP status and JSON field. The retry budget must cover startup while staying bounded.

### Scenario C — Probe from where?

You run the play on each backend, yet want to confirm the load balancer can reach the service. Why isn't calling `127.0.0.1` on each backend enough? Where should the probe run?

**Hint:** Loopback only checks the host's local instance. Call the URL through DNS/load balancer from a probe host sharing the user network path; retain local probes to isolate unhealthy backends.

### Scenario D — Handling 503

An endpoint returns 503 during startup and reaches 200 after 20 seconds. Why shouldn't you put every HTTP status in `status_code` and only assert the final status?

**Hint:** Allow only known transient statuses, such as 503 and 200. Auth/config errors must stop execution. Retries must not hide DNS/TLS errors or wrong endpoints.

### Review questions

1. What does `wait_for` on an open port prove, and what does it not prove?
2. When should you use `uri` instead of `wait_for`?
3. Is `uri` returning `status_code` 200 enough to conclude the application works properly?
4. Why does `127.0.0.1` behave differently when a task uses `delegate_to: localhost`?
5. How do `retries`/`delay`/`until` differ from total timeout?
6. Why shouldn't `failed_when: false` be used for all health check errors?
7. If a probe task is `skipped`, can you conclude readiness passed?

**Suggested answers:** (1) Proves the TCP port reached the requested state from the probe host, not HTTP/API or business health. (2) When checking HTTP/HTTPS status/headers/body/APIs. (3) No; verify response contract and business behavior. (4) Loopback refers to whichever host executes the module. (5) Retries control attempt count and wait interval; timeout caps wait time, and requests can have individual timeouts. (6) It turns real failures into non-failed results and masks causes. (7) No; identify why it skipped and execute mandatory probes.

**Key takeaway:** Use `wait_for` for port/file/socket-level conditions; use `uri` to verify HTTP/HTTPS and readiness contracts. Set finite timeouts, targeted retries, run probes from accurate network vantage points, protect tokens, and always verify service readiness rather than relying solely on service start success.

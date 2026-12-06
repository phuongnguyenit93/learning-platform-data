# `rabbitmq.conf`, `advanced.config`, and Environment Variables

## 1. Role of RabbitMQ Configuration

In an asynchronous messaging system, Java or Spring AMQP applications send and receive messages through a RabbitMQ broker. The broker determines AMQP ports, TLS, node name, memory/disk limits, logging, and other operational mechanisms. Exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, and quorum queues only work properly when the application and the broker share a consistent configuration contract.

RabbitMQ has **multiple configuration sources**, not a single file. Operators typically work with:

- `rabbitmq.conf`: broker and plugin configuration in `key = value` format, which is the default choice for most common options.
- `advanced.config`: a list of Erlang terms for special options that cannot be expressed using `rabbitmq.conf` syntax.
- **Environment variables**: control aspects of the startup process such as file paths, node identity, data directories, and runtime options.
- `rabbitmq-env.conf`: a startup variables file supported by RabbitMQ scripts on compatible platforms/packaging.
- **Policies/runtime parameters**: an administrative layer on the broker that can be modified dynamically for supported features.

This lesson belongs to the **Configuration and Policies** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. After this lesson, you should be able to distinguish configuration sources accurately, edit and apply them safely, verify active values, and avoid confusing RabbitMQ server configuration with Spring Boot client configuration.

## 2. Map of Configuration Layers

```mermaid
flowchart TB
    ENV[OS environment / service manager] --> BOOT[Node startup script]
    ENVFILE[rabbitmq-env.conf] --> BOOT
    BOOT --> NODE[Node name, paths, Erlang VM options]
    CONF[rabbitmq.conf] --> SETTINGS[Broker / plugin configuration]
    ADV[advanced.config] --> SETTINGS
    NODE --> BROKER[(RabbitMQ broker)]
    SETTINGS --> BROKER
    POL[Policies / runtime parameters] --> BROKER
    CLIENT[Java Client / Spring AMQP] <-->|AMQP TCP / TLS| BROKER
```

| Source | Syntax | Purpose | Application Lifecycle |
| --- | --- | --- | --- |
| `rabbitmq.conf` | `key = value` | Listeners, memory, disk, heartbeat, TLS, logs, plugin configuration. | Mostly read at node startup. |
| `advanced.config` | Erlang terms, terminated by a period. | Advanced Erlang settings when no convenient mapping exists in `rabbitmq.conf`. | Read at startup; must be valid for the version. |
| Environment variables | `RABBITMQ_...` and values at process startup. | Select config paths, nodename, Erlang cookie, directories, startup flags. | Take effect at process startup according to the corresponding feature. |
| `rabbitmq-env.conf` | Variable declarations for startup scripts on supported systems. | Centralize startup settings. | Read by RabbitMQ scripts at startup. |
| Policies/runtime parameters | CLI, HTTP API, or definitions. | DLX, TTL, queue limits, and functional parameters. | Can be updated while the broker is running depending on type. |

**Do not assume every environment variable overrides every key in `rabbitmq.conf`.** Each variable has its own meaning and processing order. When two sources adjust the same property, prefer avoiding conflicting declarations and use diagnostic commands to verify the result.

## 3. `rabbitmq.conf`: Common Broker Configuration

`rabbitmq.conf` is a text format that is easy to manage via Git or a ConfigMap (without containing secrets). An example suitable for **learning and testing in an isolated environment**:

```ini
# AMQP 0-9-1 TCP listener.
listeners.tcp.default = 5672

# HTTP Management only when the rabbitmq_management plugin is enabled.
management.tcp.ip = 127.0.0.1
management.tcp.port = 15672

# Resource alarms.
vm_memory_high_watermark.relative = 0.4
disk_free_limit.absolute = 2GB

# AMQP heartbeat and console logging.
heartbeat = 60
log.console.level = info
```

| Parameter | Role | Notes |
| --- | --- | --- |
| `listeners.tcp.default` | TCP port accepting non-TLS AMQP. | `5672` is common, distinct from the Management UI port. |
| `management.tcp.ip` | Bind address for the HTTP Management listener. | `127.0.0.1` is only the loopback of where the broker is running; inside a container, that is the container's loopback. |
| `management.tcp.port` | HTTP API/UI port for the plugin. | Typically `15672`, not used as the `RabbitTemplate` port. |
| `vm_memory_high_watermark.relative` | Relative memory alarm threshold according to the broker's mechanism. | Not a hard RAM cap; must be balanced against the container memory limit. |
| `disk_free_limit.absolute` | Free disk space threshold triggering a disk alarm. | Must consider volume size and persistent message backlog. |
| `heartbeat` | Heartbeat interval negotiated with AMQP clients. | Balance between failure detection and network conditions. |
| `log.console.level` | Console log level. | Do not leave debug enabled long-term under high traffic. |

These example values are **not optimal production configurations**. For instance, `disk_free_limit.absolute = 2GB` may be inappropriate for a very small volume, and memory watermarks must be checked against actual resource limits and the RabbitMQ version.

### Syntax Rules and Common Mistakes

- Use valid keys matching the version, typically one `key = value` per line; comment lines begin with `#`.
- Do not write JSON structures, Erlang terms, or Spring YAML into `rabbitmq.conf`.
- Keys for time, bytes, or ratios have specific representations; do not assume every key accepts `ms` or `GB`.
- An invalid key or value can cause a configuration conversion error that prevents the node from starting.
- Never commit passwords, private keys, or the Erlang cookie into shared files.

## 4. `advanced.config`: Erlang Format for Special Cases

RabbitMQ runs on Erlang/OTP. The `advanced.config` file uses a **list of Erlang terms** instead of `key = value`:

```erlang
[
  {rabbit, [
    {channel_max, 1024}
  ]}
].
```

This is an example **illustrating syntax**, not a recommendation to use `advanced.config` for `channel_max`. For options that have a corresponding key in RabbitMQ, the more readable standard approach is:

```ini
channel_max = 1024
```

Each Erlang term consists of an application name and a list of configuration pairs; the file ends with a period. Erlang comments use `%` instead of `#`. When `advanced.config` is genuinely needed, obtain the exact structure from the documentation for the **exact version of RabbitMQ, plugins, and Erlang/OTP** being run.

### When Is It Needed, and When Should It Be Avoided?

| Case | Choice |
| --- | --- |
| Broker option already has a clear key in `rabbitmq.conf`. | Use `rabbitmq.conf`. |
| Advanced Erlang option where official documentation specifies advanced config. | Use `advanced.config`, test thoroughly before rollout. |
| Want to set queue DLX/TTL for a group of queues. | Consider a broker policy instead of advanced config. |
| Want to change the node name or config path. | Use startup variables of the appropriate scope. |
| No special configuration needs. | No need to create `advanced.config`. |

Do not declare the same setting in both files "just to be sure." Duplicate configuration can cause conflicts or complicate troubleshooting. Missing brackets, commas, periods, or wrong Erlang atoms can block startup; test on a test node first.

## 5. RabbitMQ Broker Environment Variables

Common variables:

| Variable | Meaning | Points to Note |
| --- | --- | --- |
| `RABBITMQ_CONFIG_FILE` | Path to the `rabbitmq.conf` file for startup. | Verify the path inside the container, not just on the host. |
| `RABBITMQ_ADVANCED_CONFIG_FILE` | Path to `advanced.config` if used. | File must have valid Erlang syntax. |
| `RABBITMQ_CONF_ENV_FILE` | Selects the startup variables file when supported by scripts. | Not a second `rabbitmq.conf` file. |
| `RABBITMQ_NODENAME` | Erlang node name such as `rabbit@mq-node-1`. | Tied to node/cluster identity and storage; changing it carelessly can cause the node not to see existing data. |
| `RABBITMQ_NODE_PORT` | AMQP port parameter via startup mechanism. | Avoid conflicting with listener configuration and verify the effective value. |
| `RABBITMQ_MNESIA_BASE` | Base path for data/metadata depending on supported packaging. | Do not move, delete, or switch volumes without a migration plan. |
| `RABBITMQ_LOG_BASE` | Log directory when using file logging via startup settings. | Containers typically suit console logs. |
| `RABBITMQ_ERLANG_COOKIE` | Secret for Erlang node authentication/distribution and CLI. | Protect like a credential; never print in logs or commit. |
| `RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS` | Appends arguments to the Erlang VM/server. | Use only when you clearly understand the runtime impact. |

Example setting variables at startup on Linux:

```bash
RABBITMQ_CONFIG_FILE=/etc/rabbitmq/rabbitmq.conf \
RABBITMQ_ADVANCED_CONFIG_FILE=/etc/rabbitmq/advanced.config \
rabbitmq-server
```

If an advanced file is not needed, omit the corresponding line. Variables must be set in the **broker process environment** (systemd service, Docker container, or Kubernetes pod), not merely in a developer's terminal or the Spring Boot process.

### `rabbitmq-env.conf` Is Different from `rabbitmq.conf`

Example variables in `rabbitmq-env.conf` on a supported system:

```bash
NODENAME=rabbit@mq-node-1
NODE_PORT=5672
```

In this file type, variable names typically **omit the `RABBITMQ_` prefix** per startup script conventions, whereas the external process environment uses `RABBITMQ_NODENAME` and `RABBITMQ_NODE_PORT`. File locations and precedence can vary by packaging or operating system.

Do not put `RABBITMQ_NODENAME = rabbit@mq-node-1` in `rabbitmq.conf` expecting it to work as a broker configuration key. Each format must be placed where it is read.

## 6. Finding Which File Is Actually Being Used

Common paths, which must be verified:

| Environment | Common Location | What to Check |
| --- | --- | --- |
| Linux package | `/etc/rabbitmq/rabbitmq.conf`, `/etc/rabbitmq/advanced.config`. | systemd environment, file permissions, and startup scripts. |
| Official Docker image | Mounted at `/etc/rabbitmq/rabbitmq.conf` inside the container. | Host path differs from container path; volume mounts may be wrong. |
| Kubernetes | ConfigMap/Secret mounted into the broker pod. | Operator/StatefulSet, namespace, rolling rollout. |
| Windows | Config folder belonging to the account running the RabbitMQ service. | Permissions and paths of the service account. |

Useful diagnostic commands:

```bash
# Node status, config paths, environment info.
rabbitmq-diagnostics status

# Effective application environment; note it may contain sensitive data.
rabbitmq-diagnostics environment

# List of active TCP/TLS/HTTP listeners.
rabbitmq-diagnostics listeners

# Enabled plugins, e.g. rabbitmq_management.
rabbitmq-plugins list -E
```

The `rabbitmq-diagnostics environment` command can print sensitive attributes: **do not copy the raw output into public logs or tickets**. Mask secrets and retain only what is needed for diagnostics. CLI tools must connect to the right node with proper authentication/authorization; an Erlang cookie mismatch can prevent CLI tools from talking to a running node.

## 7. Docker, Kubernetes, and Spring Boot: Avoiding Server/Client Confusion

Example Docker Compose mounting config for a test broker:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4.1-management
    volumes:
      - ./rabbitmq.conf:/etc/rabbitmq/rabbitmq.conf:ro
      - rabbitmq_data:/var/lib/rabbitmq
    ports:
      - "127.0.0.1:5672:5672"

volumes:
  rabbitmq_data:
```

This is a **local example**, not a complete production manifest. Images should be pinned according to version policy; accounts, vhosts, and permissions must be properly provisioned. Host ports are bound to loopback to reduce the risk of exposing AMQP externally. If the config file contains `management.tcp.ip = 127.0.0.1`, that is loopback **inside the container**, so HTTP port mapping from the host must also account for the bind address inside the container, not just mapping the port.

In Kubernetes, ConfigMaps/Secrets are mounted as files or environment variables into the **RabbitMQ pod**; editing a ConfigMap does not guarantee the running RabbitMQ process has reloaded every setting. A restart/rolling update plan must consider quorum queues, cluster state, network partitions, and resource alarms.

Java/Spring Boot applications have a **different** configuration:

```yaml
# Spring Boot application.yml, NOT rabbitmq.conf.
spring:
  rabbitmq:
    host: rabbitmq
    port: 5672
    virtual-host: /
```

| Setting | Who Reads It? | Effect |
| --- | --- | --- |
| `listeners.tcp.default = 5672` | RabbitMQ broker. | Broker opens the AMQP listener. |
| `RABBITMQ_CONFIG_FILE` | RabbitMQ startup scripts. | Selects the broker config file. |
| `spring.rabbitmq.host`, `spring.rabbitmq.port` | Spring Boot/RabbitMQ client. | Java connects to the configured endpoint. |
| Variable `RABBITMQ_HOST` referenced by Java code | Java application, if used. | Does not change the broker bind address. |

**Changing the client port does not open a new broker port; changing the broker port does not automatically update every client.** Both sides must agree on address, vhost, credentials, TLS, and network.

## 8. AMQP TLS Configuration Example

In production networks or across infrastructure zones, AMQP TLS protects data in transit and authenticates endpoints. On the broker side, the following illustrative configuration can be used **once valid certificate files are prepared**:

```ini
# Disable unencrypted TCP listener.
listeners.tcp = none

# Enable AMQP over TLS.
listeners.ssl.default = 5671
ssl_options.cacertfile = /etc/rabbitmq/certs/ca.pem
ssl_options.certfile = /etc/rabbitmq/certs/server.pem
ssl_options.keyfile = /etc/rabbitmq/certs/server-key.pem

# Verify certificates per TLS policy.
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = false
```

`fail_if_no_peer_cert = false` illustrates server-side TLS **without requiring clients to present a certificate**. If the organization requires **mutual TLS (mTLS)**, client certificate authentication, CA/trust, and corresponding access permissions must be designed; do not simply copy this file and claim mTLS is enabled.

Pre-deployment checks:

1. CA/certificate/key files exist **inside the container/node** at the exact paths, the broker has read permission, and the private key is protected.
2. The certificate has a hostname/SAN matching the address that the Java Client or Spring Boot connects to.
3. The client enables TLS and verifies the trust chain/hostname. Do not use settings that disable certificate verification to hide errors.
4. Network allows `5671`; non-TLS listener `5672` is no longer exposed if policy mandates TLS.
5. After applying, run `rabbitmq-diagnostics listeners` and test connecting with a client that verifies TLS.

Enabling `ssl_options.verify = verify_peer` alone does not replace RabbitMQ user/vhost permission management. TLS and broker authorization solve two different layers of responsibility.

## 9. How Do Policies Differ from Node Configuration?

A queue may need a dead-letter exchange, TTL, or length limit. These attributes can involve **queue arguments**, broker **policies**, and sometimes **operator policies**. You should not put every per-queue decision into `advanced.config` or `rabbitmq.conf`.

Example using a policy to assign a DLX to a group of queues (executed in a suitable test vhost):

```bash
rabbitmqctl set_policy --apply-to queues --priority 10 \
  orders-dead-letter "^orders\." \
  '{"dead-letter-exchange":"orders.dlx"}'
```

This is an administrative operation affecting queues matching the pattern in the selected vhost. In multi-vhost systems, specify `-p` for the exact vhost; verify the pattern and permissions before applying. A policy **does not automatically create the DLX, DLQ, or bindings**; those resources must be provisioned.

| Decision | Typical Source | Reason |
| --- | --- | --- |
| AMQP/TLS listener, heartbeat, alarms, logging | `rabbitmq.conf`. | Belongs to node/broker runtime. |
| Nodename, config path, Erlang cookie, data directory | Startup environment. | Belongs to node identity and lifecycle. |
| Special Erlang application settings | `advanced.config` per exact version docs. | When no corresponding `rabbitmq.conf` key exists. |
| TTL, dead-letter, queue length for a group of queues | Broker policy if supported. | Centralized management, dynamically updatable. |
| Specific exchange, queue, binding | IaC/definitions or Spring RabbitAdmin with clear owner. | Topology contract between services. |
| Java/Spring Client settings | `application.yml` or Java config. | Determines endpoint and publisher/consumer behavior. |

**Be careful with precedence:** certain optional arguments explicitly declared by a client can take precedence over a **user policy**; operator policies have their own precedence/guardrail rules. Therefore, changing a policy does not necessarily override every `x-argument` already attached to a queue. Redeclaring a queue with the same name but incompatible `durable`, queue type, or arguments can cause `PRECONDITION_FAILED`.

**Changing a classic queue to a quorum queue is not a matter of editing a file and restarting.** It is a data/topology change requiring a planned migration—for example, creating a new queue, switching bindings and consumers, handling remaining messages, and only then removing the old queue.

## 10. Applying Changes: Restart or Hot Update?

Safety principles:

- Most changes in `rabbitmq.conf`, `advanced.config`, and startup variables must be applied by a **node restart** or an equivalent restart mechanism.
- Policies and some runtime parameters can be updated while the broker is running via CLI/API.
- Updating a ConfigMap, bind mount, or secret file **does not prove** the running RabbitMQ process has loaded the new configuration.
- Certain specialized features have their own reload paths depending on version; do not generalize this into "RabbitMQ hot-reloads all config files."

### Safe Change Workflow

1. **Identify ownership and scope:** single node, cluster, or vhost? Is a policy managing the same property?
2. **Choose the right source:** `rabbitmq.conf`, `advanced.config`, environment, or runtime policy; do not declare the same setting in multiple places.
3. **Test on the exact version:** use staging with RabbitMQ/Erlang/OTP/plugins matching production.
4. **Verify paths and secrets:** mounted files, certificates, disk volumes, read permissions, Erlang cookie; do not leak secrets via CI.
5. **Plan the rollout:** for clusters/quorum queues, avoid simultaneous restarts when that would lose quorum or disrupt availability.
6. **Verify after restart:** `rabbitmq-diagnostics status`, `environment`, and `listeners` must show expected results.
7. **Verify from the client:** perform real publish/consume with Java/Spring, observe confirms, acknowledgements, latency, DLQs, and resource alarms.
8. **Prepare rollback:** save the previous config version, know which changes can be rolled back and which storage/topology changes require a controlled reverse migration.

If a node is experiencing a memory or disk alarm, tweaking a value just to "silence the alarm" does not resolve the root backlog or resource exhaustion. You must inspect the cause, capacity, and concurrency limits.

## 11. Access Control and Secret Management

Infrastructure configuration can expose network ports or credentials:

- **Never commit** passwords, private keys, Erlang cookies, or URIs containing secrets to Git.
- Grant only necessary permissions to broker accounts; publishers/consumers do not need `configure` across the entire vhost by default.
- Do not expose the Management API/UI to public networks merely for administrative convenience. When access is needed, apply appropriate network, authentication, TLS, and audit controls.
- Do not use `loopback_users.guest = false` as a "quick fix" for guest remote login; create dedicated accounts with limited permissions.
- Use an organization-standard secret manager/Kubernetes Secret; restrict who can view environment variables and mounted secrets.
- Do not post raw `rabbitmq-diagnostics environment` output to CI or public logs, as it may contain sensitive data.
- When rotating an Erlang cookie in a cluster, understand Erlang distribution and synchronize the secret across relevant nodes; never change nodes arbitrarily one by one.

Some Docker images/entrypoints support `RABBITMQ_DEFAULT_USER` and `RABBITMQ_DEFAULT_PASS` to **initialize** a user on initial deployment. This mechanism depends on the image/version and initial data state, and is **not** a sustainable password rotation strategy for a node that already has a data volume. Production should use a managed provisioning/rotation process.

## 12. Diagnosing When Configuration Does Not Work

| Symptom | Causes to Check | How to Verify |
| --- | --- | --- |
| Node fails to start after config edit | Invalid key, wrong value, invalid Erlang syntax in `advanced.config`. | Startup logs; roll back file; check brackets/periods and version. |
| `Connection refused` from Java | Wrong host/port, listener not running, firewall/network. | `rabbitmq-diagnostics listeners`, container DNS, port mapping. |
| Spring Boot connects to old port | Broker and client use separate config sources. | Compare actual listener with `spring.rabbitmq.port`/client TLS. |
| Management UI unreachable | Plugin disabled, loopback bound in wrong namespace, port map/firewall. | `rabbitmq-plugins list -E`, listener diagnostics, network. |
| Edited file but no effect | Wrong mount, process not restarted, different file selected. | `rabbitmq-diagnostics status`, config paths, process env. |
| Node has different name after deploy | `RABBITMQ_NODENAME` or hostname changed. | Check node name, data dir, cluster membership; do not delete volume. |
| CLI cannot reach node | Cookie mismatch, different nodename, or Erlang distribution network. | Check cookie securely, DNS/node name, and logs. |
| Memory/disk alarm appears | Watermark, volume, message backlog, or resource limit. | Monitor actual disk/RAM, `ready`/`unacked`, and publisher flow control. |
| Queue fails with `PRECONDITION_FAILED` | Different `x-arguments`, type, durable, DLX, or topology. | Compare queues/policies and migration plan. |
| TLS handshake fails | Wrong CA, SAN/hostname, expired certificate, key, or protocol. | Check cert/chain and both server/client configs; do not disable verification. |
| Environment variable "has no effect" | Set on a different process, wrong variable name, or not restarted. | Verify runtime env and exact startup path. |

### Quick Diagnostic Checklist

1. Identify the exact broker instance, node, vhost, and version.
2. Read startup logs to see which files the node loaded and whether syntax errors occurred.
3. Run `rabbitmq-diagnostics status` and `listeners` to check the **running** state.
4. Compare `environment` against expected config, redacting secrets before sharing.
5. Check firewall, TLS, Docker/Kubernetes networking, and mount paths.
6. Test publishing/consuming a message **on a test broker**, observing confirms/acks rather than guessing from an open port.

## 13. Step-by-Step Hands-On Exercises

### Exercise A — Change a Listener in a Learning Environment

1. Prepare a test broker, create `rabbitmq.conf` with AMQP port `5672` and the Management plugin enabled.
2. Record the output of `rabbitmq-diagnostics listeners`.
3. Change the Management port to a test port such as `15673`; update port mappings accordingly if running in a container.
4. Apply via the appropriate restart mechanism and re-check listener diagnostics.
5. Verify the UI/API at the permitted address; note why merely editing the file does not necessarily take effect immediately.

### Exercise B — Identify the Correct Config Source

1. Set `RABBITMQ_CONFIG_FILE` for a test broker and ensure the file is mounted at the exact path.
2. Use `rabbitmq-diagnostics status` to verify the actual config location.
3. Explain how `RABBITMQ_NODENAME` differs from `spring.rabbitmq.host` in a Java application.
4. Propose how to handle a nodename change that prevents the node from seeing old data **without deleting data**.

### Exercise C — Compare `advanced.config` and Policy

1. Write an illustrative `advanced.config` file with valid Erlang syntax and compare it with the equivalent `rabbitmq.conf` setting if supported.
2. In a separate vhost, set a DLX policy for a group of test queues and provision the target exchange/queue/binding.
3. Reject a message with `requeue=false` and verify it is dead-lettered to the expected destination.
4. Explain why policies and queue arguments differ in ownership and how conflicts can occur.

### Exercise D — Test Broker and Client TLS

1. Use valid test certificates and mount them into the broker with appropriate read permissions.
2. Enable the AMQP TLS listener and configure trust/hostname verification for the Java/Spring AMQP client.
3. Check listener diagnostics and perform an end-to-end publish/consume.
4. Evaluate the risk of accidentally leaving the non-TLS listener active or disabling certificate verification.

Never run restart experiments, cookie changes, volume deletions, or DLX modifications on a production broker with real data.

## 14. Self-Assessment Questions

1. How do `rabbitmq.conf` and `advanced.config` differ in syntax and use cases?
2. Why shouldn't `RABBITMQ_NODENAME` be placed as an arbitrary key inside `rabbitmq.conf`?
3. What does `RABBITMQ_CONFIG_FILE` affect? Why must its path value be checked inside the container?
4. What types of configuration evidence do `rabbitmq-diagnostics status`, `environment`, and `listeners` provide?
5. How does port `15672` differ from `5672`? Which port should a Java Client connect to for non-TLS AMQP?
6. Does changing `spring.rabbitmq.port` in an application cause the broker to open a new port?
7. In mTLS, why is server-side certificate configuration insufficient if the client lacks the proper trust/certificates?
8. When should a DLX policy be used, and why doesn't a policy automatically create the DLQ/binding?
9. If a client declares a queue with an `x-argument` that differs from a policy, which precedence rules must be checked?
10. Why can't `PRECONDITION_FAILED` caused by a queue type mismatch be resolved by a restart?
11. Does modifying a ConfigMap file in Kubernetes mean RabbitMQ automatically hot-reloads all configuration?
12. Why must read permissions on the Erlang cookie be restricted and full `environment` output never sent to others?

**Completion criteria:** the learner can distinguish `rabbitmq.conf`, `advanced.config`, and environment variables; write basic broker configuration; verify active files/values using diagnostics; understand when a restart or runtime policy is needed; and safely change configuration for a RabbitMQ system used by Java/Spring AMQP applications.

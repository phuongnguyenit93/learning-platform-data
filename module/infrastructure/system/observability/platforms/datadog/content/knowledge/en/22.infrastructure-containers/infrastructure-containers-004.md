# Installing the Datadog Agent with Docker

The Datadog Agent can run inside a container to collect data from a Docker host and the containers on that host. Getting the image running is only the first step: the Agent must also see the right Docker daemon, read OS information, identify the host, and send data to the right Datadog site.

This lesson practices on a Linux machine running Docker Engine in a standard configuration, with Docker permissions granted. We install one Agent for the host, verify infrastructure data, and only then look at extending to logs, APM, and custom metrics. These Bash command examples do not apply verbatim to Windows containers, rootless Docker, or every Docker Desktop setup.

## 1. Deployment model to understand first

A basic model:

```mermaid
flowchart LR
    H[Linux host: proc and cgroup] --> A[Datadog Agent container]
    D[Docker daemon and container metadata] --> A
    C[Application containers] --> D
    A -->|Outbound connection| S[Organization Datadog site]
```

The Agent does not need to be baked into each application image to read container data on the host. The standard approach is one Agent per Docker host with access to the required sources. A machine running ten containers does not mean you must start ten identical Agents.

If an Agent is already installed directly on the host, check the existing configuration before adding a containerized Agent. Two collectors performing the same role can create duplicate data or make host identification hard to interpret. Choose one clear deployment method and verify coverage after changes.

Lesson scope:

| Component | Initial expectation |
| --- | --- |
| Host metrics | System data matching the environment and running checks |
| Container visibility | Agent reaches the right Docker daemon on the host |
| Application logs | Disabled in the baseline configuration |
| Application traces | Disabled in the baseline configuration |
| DogStatsD from other containers | Submission path not configured in the baseline configuration |
| Integrations like Redis, NGINX | Require separate appropriate configuration/discovery |

Do not declare installation complete for an APM requirement just because host CPU appears. Completion criteria must match the signals you intend to use.

## 2. Identify the right environment and Docker context

The `docker` command is a client; the daemon may live on another machine or inside a VM. Check first:

```bash
docker context show
docker version
docker info --format 'Name={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
```

Read the output to confirm:

- You are targeting the right lab host.
- The Docker daemon is running and the client has permission to connect.
- OS/architecture matches the image and options you plan to use.
- No Agent performing the same role or container named `dd-agent` already exists.

Docker contexts and variables such as `DOCKER_HOST`/`DOCKER_CONTEXT` can change the target daemon. Verify the active context before creating, stopping, or removing containers. [Docker contexts documentation](https://docs.docker.com/engine/manage-resources/contexts/).

Bind mounts take their source from the machine running the daemon, not arbitrarily from the machine where you type commands. If a client connects to a Linux server from a laptop, `/proc` and the Docker socket in the mount flags belong to that server. With Docker Desktop, understand that the Linux daemon typically runs inside a VM; visible data is not automatically the physical OS resources of the laptop. [Docker bind mounts documentation](https://docs.docker.com/engine/storage/bind-mounts/).

If you want a lab with straightforward results to compare, use a dedicated Linux VM with Docker Engine and record the machine name. Only after completing this flow should you adapt it to other environments.

## 3. Prepare API key, site, and tags

The Agent needs your Datadog organization's API key and the correct site. The API key is for the ingestion path; do not put an application key into this variable just because it is also a key in the account.

Create `datadog-agent.env` in a controlled lab directory using an editor or your environment's secret provisioning mechanism. Illustrative content:

```dotenv
DD_API_KEY=REPLACE_WITH_DATADOG_API_KEY
DD_SITE=datadoghq.com
DD_ENV=lab
DD_TAGS=team:platform purpose:docker-agent-lab
DD_APM_ENABLED=false
DD_LOGS_ENABLED=false
DD_PROCESS_CONFIG_PROCESS_COLLECTION_ENABLED=false
```

Replace the placeholder and site with your organization's real values. `datadoghq.com` is only an example; do not infer the site from the machine's geographic location. `DD_TAGS` uses space-separated tags inside the variable value, not a YAML list.

On Linux, restrict file permissions to the operational account, for example:

```bash
chmod 600 datadog-agent.env
```

This file still contains a plaintext secret. Keep it out of Git, screenshots, shared documentation, and public diagnostic output. `--env-file` avoids typing the key directly in the command line; it does not turn a container environment variable into a secret unreadable by users with Docker access.

Docker supports passing variables via env files; Compose has a corresponding `env_file` mechanism. A `.env` file used for Compose interpolation does not automatically mean every variable has been passed into the container. [Docker environment variables documentation](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/).

In this lesson, we intentionally disable unneeded features in the baseline flow so results are easy to explain. Enable them later according to your goals with separate verification steps.

## 4. Choose image and manage versions

The image in this example is:

```text
registry.datadoghq.com/agent:7
```

This is a major-version reference used for the learning flow. The tag can point to newer image builds over time. For a reproducible deployment, choose a specific version tag or digest tested by your team and stored in managed configuration.

Docker allows referencing images by tag or digest. A running container does not automatically switch images just because the registry gets a new build under the same tag. [Docker run and image reference documentation](https://docs.docker.com/engine/containers/run/).

Pull the image for the lab:

```bash
docker pull registry.datadoghq.com/agent:7
```

If pulling fails, troubleshoot network path to the registry, authentication if required, Docker daemon proxy settings, and architecture compatibility. That is a different network path from the Agent sending telemetry to Datadog after the container starts.

After pulling, you can record the local image digest:

```bash
docker image inspect registry.datadoghq.com/agent:7 \
  --format '{{json .RepoDigests}}'
```

Do not claim "running the latest build" without checking the actual image/version of the running container. The tag in a config file and the running binary are two things to compare during upgrade investigations.

## 5. Run the Agent container on Linux

On Linux Docker Engine within the stated scope, run the following command from the directory containing the env file:

```bash
docker run -d \
  --name dd-agent \
  --restart unless-stopped \
  --cgroupns host \
  --pid host \
  --env-file ./datadog-agent.env \
  --mount type=bind,src=/var/run/docker.sock,dst=/var/run/docker.sock,readonly \
  --mount type=bind,src=/proc,dst=/host/proc,readonly \
  --mount type=bind,src=/sys/fs/cgroup,dst=/host/sys/fs/cgroup,readonly \
  registry.datadoghq.com/agent:7
```

The mount sources and host namespaces here follow Datadog's current Linux Docker Agent flow. The in-app installation instructions can also generate a command matching your chosen site and features. [Docker Agent documentation](https://docs.datadoghq.com/containers/docker/).

The command returning a container ID only proves Docker created and started the container as initially requested. Continue reading logs, Agent status, and backend data before marking the installation satisfactory.

The snippet uses `--mount` so a missing source path fails clearly instead of accidentally creating a directory of the wrong type. If the Docker socket lives at a different path, verify the supported daemon and mechanism, then fix the mount source accordingly; do not create a directory named `docker.sock` just to silence the error.

Do not add `--privileged`, mount the entire filesystem, or open ports merely to try fixing an undiagnosed error. Configuration must derive from specific features and environments.

## 6. What is each option doing?

| Option | Role | What to verify |
| --- | --- | --- |
| `--name dd-agent` | Creates a stable name for lab management operations | Name is not already used by another container |
| `--restart unless-stopped` | Lets Docker restart according to the restart policy | This is a container policy, not a check that data was sent successfully |
| `--cgroupns host` | Uses the host's cgroup namespace in this Linux model | Engine and environment support the option |
| `--pid host` | Shares the host's PID namespace | Understand the scope of process visibility granted |
| Docker socket | Agent accesses the runtime API to identify containers | Right socket, sufficient permissions, right daemon |
| `/proc` → `/host/proc` | Provides host proc data | Right host source, right target path used by Agent |
| cgroup → `/host/sys/fs/cgroup` | Provides host resource/cgroup info | Layout and permissions match environment |
| Env file | Passes configuration along with API key | Values replaced, site correct, no faulty interpolation |

Docker describes `unless-stopped` as a policy that preserves a manual stop intent across daemon restarts. It differs from `always`; pick a policy suited to how the host is managed. [Docker restart policies documentation](https://docs.docker.com/engine/containers/start-containers-automatically/).

The `readonly` flag on a bind mount restricts writes through the filesystem mount. For the Docker socket, that is not a filter allowing only read-only HTTP API calls. The socket is an entry point to a daemon with significant privileges, so grant it only to trusted images and operators. [Docker Engine security documentation](https://docs.docker.com/engine/security/).

In an environment with rootless mode, user namespace remapping, SELinux/AppArmor, or specific hardening rules, verify support before applying the template. Do not turn "the container started" into an excuse to ignore discrepancies in the host data it actually reads.

## 7. Verify the Docker layer first

Check the container:

```bash
docker ps -a --filter name=dd-agent \
  --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'

docker logs --tail 100 dd-agent
```

Read the status to distinguish:

| Observation | Where to check |
| --- | --- |
| No container | Creation command failed or viewing wrong daemon/context |
| `Exited` | Read startup logs and exit code |
| Restarting continuously | Look for configuration, hostname, permission, or resource errors |
| `Up` | Proceed to Agent status and backend data |

Inspect selected configuration fields without dumping the entire env containing the API key:

```bash
docker inspect dd-agent \
  --format 'Image={{.Config.Image}} PID={{.HostConfig.PidMode}} Cgroupns={{.HostConfig.CgroupnsMode}}'

docker inspect dd-agent --format '{{json .Mounts}}'
```

The goal is to confirm mounts have the intended source/destination and readonly settings. Do not share unfiltered `docker inspect` output, as container configuration may contain secrets and internal details.

Logs are also diagnostic data to read in context. Excerpt only relevant lines after removing sensitive information. A warning line for an unused feature does not necessarily fail the whole installation; conversely, `Up` does not clear authentication errors or checks failing to read data.

## 8. Verify the Agent inside the container

Run:

```bash
docker exec dd-agent agent version
docker exec dd-agent agent status
```

`agent status` is where you view Agent information and active integrations/checks. For a properly configured integration, read its corresponding check section and related errors/warnings rather than just the version line. [Agent Commands documentation](https://docs.datadoghq.com/agent/configuration/agent-commands/).

In the baseline lesson, check:

```text
Actual running version
Hostname detected by the Agent
Expected system/runtime checks
Errors accessing Docker socket or system sources
Forwarding/submission details if presented
Status of features intentionally enabled/disabled
```

Exact section names may vary by Agent version. Read the actual output of your running version instead of expecting an exact line-by-line screenshot match.

If you need to see available commands:

```bash
docker exec dd-agent agent --help
```

`configcheck` and diagnostics can help verify configuration when deploying integrations, though you must review output carefully before sharing. Do not put API keys into tickets to prove configuration; describing the error alongside version/site and redacted logs is better.

After a configuration change, re-verify the affected signal directly. For instance, fixing a runtime mount source requires confirming the check reads containers; fixing an API key requires confirming submissions are accepted.

## 9. Verify data in Datadog

Open the right organization/site, then find the host in Infrastructure Hosts/Host List. Use `env:lab` and your configured tags to narrow scope, though remove filters if you are not yet sure tags were ingested properly.

A satisfactory evidence chain:

1. Agent status shows a sensible hostname and expected checks.
2. The corresponding host appears in the appropriate time window.
3. Fresh system metrics from the host exist, with timestamps close to lab time.
4. Container data matches the Docker daemon being inspected.
5. Tags match the environment and operations team.

Do not rely solely on the host appearing to conclude the newly installed Agent succeeded. The host might already exist from a cloud integration or another source. Open metadata and verify Agent data, version, or signals specific to this deployment path.

Illustrative query in Metrics Explorer:

```text
avg:system.cpu.user{env:lab} by {host}
```

Select the right hostname from the results, check units and timestamps. This metric tells you about user CPU; it does not by itself prove memory, disk, container logs, and traces are complete.

Allow data to pass through the necessary collection/submission cycles, then verify freshness. If you only see data from before the current deployment, you cannot use it as fresh evidence. Do not generate heavy load or modify production workloads just to make charts wiggle; the lab can use a small test workload with clear timestamps.

## 10. Host identification and hostname handling

The Agent container needs to identify the underlying machine. The container name `dd-agent` is for Docker container management; it is not a requirement that every host in Datadog carry that hostname.

When the hostname is not detected properly, check:

| Question | Evidence |
| --- | --- |
| Can the Agent reach the Docker runtime API? | Socket mount and corresponding diagnostics |
| Does a cloud machine have required metadata? | Permissions/path to metadata per environment |
| What is the hostname in status? | Agent output |
| Do cloud instance ID and aliases match properly? | Host metadata in Datadog |
| Is a hostname override coming from other config? | Team-managed deployment configuration |

Datadog notes that hostname errors in Docker VMs often relate to runtime API access or cloud metadata. CI/sidecar environments lacking host context have their own configuration paths; do not apply them as defaults across all hosts. [Hostname Detection in Containers documentation](https://docs.datadoghq.com/agent/troubleshooting/hostname_containers/).

Only set `DD_HOSTNAME` when you have a clear identity plan. Do not set the same value for Agents across multiple machines to shrink inventory row counts. Nor should you use an ephemeral container name as a durable host identity merely because it is easy to find.

If two hosts appear to be the same machine, compare aliases and sources before deleting or changing config. The goal is to properly link Agent metrics with cloud data, not to mask an identification error by renaming arbitrarily.

## 11. Using Docker Compose as an alternative

Compose is useful when you want to declare deployment configuration in a file and repeat it. This is an alternative to `docker run` above, not a step to run a second Agent on the same host.

Example `compose.yaml`, using the same env file:

```yaml
services:
  datadog-agent:
    image: registry.datadoghq.com/agent:7
    container_name: dd-agent
    restart: unless-stopped
    pid: host
    cgroup: host
    env_file:
      - ./datadog-agent.env
    volumes:
      - type: bind
        source: /var/run/docker.sock
        target: /var/run/docker.sock
        read_only: true
        bind:
          create_host_path: false
      - type: bind
        source: /proc
        target: /host/proc
        read_only: true
        bind:
          create_host_path: false
      - type: bind
        source: /sys/fs/cgroup
        target: /host/sys/fs/cgroup
        read_only: true
        bind:
          create_host_path: false
```

Use a current Compose plugin that supports these attributes; if the CLI reports unsupported fields, check the version and specification instead of deleting fields until the file is accepted. [Docker Compose services reference](https://docs.docker.com/reference/compose-file/services/).

In the designated lab directory/project:

```bash
docker compose config --quiet
docker compose up -d datadog-agent
docker compose ps
docker compose exec datadog-agent agent status
```

`config --quiet` validates without printing the entire resolved configuration to the screen. Success at the parse step only proves Compose read the file; you still need to check mounts, the Agent, and data after `up`.

If you already ran a container with the same name via `docker run`, decide how the Agent will be managed, stop and remove the old lab container properly before switching. Do not use a "name already in use" error as a reason to spin up another Agent under a different name without checking what is already on the system.

## 12. Outbound network differs from application ingestion ports

The baseline flow does not need an inbound port published to the host for the Agent to send metrics out. It requires an outbound network path to Datadog endpoints matching your site and features, including DNS, TLS, and proxy if the environment requires one.

Distinguish three paths:

| Path | Example error | Where to check |
| --- | --- | --- |
| Docker daemon → registry | Pull image timeout | Docker daemon proxy/egress, registry |
| Agent → Datadog | Authentication, TLS, DNS, submission errors | Site/key, Agent network/proxy, and endpoint |
| Application → Agent | Traces/custom metrics do not arrive | Listener, network, protocol, and receiver address |

A proxy configured for Docker pulls is not automatically passed into the Agent. Likewise, opening port 8126 will not fix a wrong Datadog API key on the Agent.

If the network requires a proxy, use the appropriate Agent configuration and verify certificates per organization guidelines. Do not disable TLS verification as a permanent configuration to hide certificate errors; identify the CA/trust chain or proxy interception in effect.

Do not expose all receivers on public interfaces. Choose the path your application needs, limit network scope, and verify connectivity from the exact source emitting data.

## 13. Extending to APM has three separate parts

To get traces from a containerized application, you need:

1. The application instrumented with the appropriate SDK/auto-instrumentation.
2. The Agent having a receiver able to accept data over the chosen protocol/address.
3. The SDK sending to the right Agent with appropriate service/env/version.

The baseline config set `DD_APM_ENABLED=false`. When moving to an APM test over TCP between two containers, you must enable APM and allow non-local traffic per current Docker APM configuration. From the application's side, `localhost` is typically the application container itself, not the Agent container.

If on the same user-defined network, you can use the Agent's service name/DNS alias that the application can actually resolve. In a Compose project, the service name in the example is `datadog-agent`; `DD_AGENT_HOST=datadog-agent` set on the application must match that network.

If the application runs on the host and wants to use TCP over host loopback, Datadog documentation illustrates publishing port `127.0.0.1:8126:8126/tcp`. Only add mappings matching the chosen ingestion path. [Tracing Docker Applications documentation](https://docs.datadoghq.com/containers/docker/apm/).

After changes, generate a known test request, locate the trace with the right service and time, and check connection errors in the SDK/Trace Agent. Do not treat an open port as proof that traces are properly instrumented.

This is an extension with its own objective; you do not need to enable it to complete installing the Agent for baseline infrastructure collection.

## 14. Logs and DogStatsD require additional configuration

### Container logs

Setting `DD_LOGS_ENABLED=true` is only part of it. You need to select which containers/sources to collect, log reading paths, mounts, and offset state storage matching your deployment method. Collecting all logs with `DD_LOGS_CONFIG_CONTAINER_COLLECT_ALL=true` has a much broader scope than selecting a single container via Autodiscovery labels.

Docker log collection documentation describes additional mounts for log files and runtime state, along with ways to select sources. Do not assume changing two variables is enough for every log driver and log file in every application to be read. [Docker Log Collection documentation](https://docs.datadoghq.com/containers/docker/log/).

A good logs test uses a single lab container emitting a known marker, such as `agent-lab-check-001`, then searches for the marker by service/source and timestamp. Verify duplicates, parsing, and freshness before expanding. Avoid enabling full production log collection just to prove the Agent started.

### DogStatsD

DogStatsD typically receives custom metrics over UDP or Unix socket depending on configuration. With UDP from other containers, you need the listener for non-local traffic, proper network/receiver address, and protocol. `8125/udp` differs from APM's `8126/tcp`.

If using the same Docker network, design the submission path within that network; if sending from the host, port mapping may need to be added. Setting `DD_DOGSTATSD_NON_LOCAL_TRAFFIC=true` does not automatically instrument applications or let packets bypass network restrictions.

Keep custom metric tags operationally meaningful. A test metric carrying continuously changing user IDs or request IDs can create many unnecessary series. Verify the test metric is received before bringing the client into broader application paths.

## 15. Integrations and Autodiscovery do not mean every service is read

The Agent seeing a running container does not mean it is collecting internal metrics from the software inside that container. For instance, Redis or a web server may need check configuration with the right endpoint, port, credentials, and connectivity conditions.

Autodiscovery helps pair configuration with dynamic containers via supported mechanisms. Integration configuration still must be valid and have a path to the service. Run checks or read Agent status to verify success, rather than just finding the container name in the UI.

When adding an integration:

```text
Choose specific service/container
Identify data to collect
Select appropriate config/labels/template
Provide minimal required credentials and network access
Read check status
Locate new metrics of that exact service in Datadog
Document limitations and collection interval
```

Do not bake database credentials directly into an image and push it to a registry for convenience when deploying the Agent. Separate configuration and secrets according to your deployment mechanism. A shared Agent image should not carry secrets for individual hosts or databases.

## 16. Changing configuration, upgrading, and restarting

Two easily confused operations:

| Operation | Effect |
| --- | --- |
| Restart existing container | Runs the container again with the configuration attached when it was created |
| Recreate container | Creates a container using the new configuration/image |

Editing the env file on the machine does not automatically update the environment of a running container. `docker restart dd-agent` is not how you reload new env values from the file used in the previous `docker run`. You need to recreate using your management configuration.

With Compose, after editing the env file or image in the right project, run the appropriate command to update/recreate the service and verify. When forcing a recreate in the lab:

```bash
docker compose up -d --force-recreate datadog-agent
```

If upgrading an image by a mutable tag, pull the right service/image per procedure before recreating. Record the old version/digest, old configuration, and rollback path in case collection is impacted.

After upgrading, check at least hostname, critical checks, fresh system data, container visibility, and any additionally enabled features. Do not deploy a second Agent alongside the old one on the same host for a "quick test" without identifying which data will be duplicated.

For mounted config files, reload behavior also depends on individual Agent components; do not generalize env handling to every config type. Follow the specific configuration's guide and verify effective behavior.

## 17. Symptom-based troubleshooting

| Symptom | First check | Avoid doing immediately |
| --- | --- | --- |
| Permission denied running Docker | Client permissions with daemon, right context | Opening socket permissions to everyone |
| Cannot pull image | Registry, DNS, daemon proxy, architecture | Changing unrelated Datadog API key |
| Container exits immediately | Startup logs, placeholder env, hostname | Adding `--privileged` without evidence |
| Docker socket path does not exist | Right host/daemon and rootless/runtime layout | Creating a dummy folder in place of socket |
| Agent runs but no new metrics | API key/site, submission, checks, UI time range | Simply restarting repeatedly |
| Host appears but container data missing | Runtime API, mounts, and corresponding checks | Installing Agent into every app container |
| Two hosts look like the same machine | Hostname, aliases, cloud metadata | Setting identical hostname across the whole fleet |
| No application traces | Instrumentation, APM receiver, and SDK endpoint | Opening more ports publicly |
| No container logs | Source selection, log driver, mounts, and Logs Agent | Collecting all logs unbounded as a test |
| Edited env file but behavior unchanged | Was the container recreated? | Assuming restart always re-reads env files |
| Command ran on laptop but data looks odd | Docker context and daemon VM | Attributing that data to the physical host immediately |
| Check fails after upgrade | Version, release/config compatibility, permissions | Deleting all old configs without keeping rollback |

If support is needed, provide details stripped of secrets: OS/runtime, Agent version, image digest if available, expected features, symptom, timestamp/timezone, and relevant errors. Share diagnostics only through properly scoped channels; never send the whole env file as an installation description.

## 18. Stopping the lab and completion criteria

If using `docker run`, after confirming the right context and lab container:

```bash
docker stop dd-agent
docker rm dd-agent
```

If using Compose, operate on the specific service in the lab project:

```bash
docker compose stop datadog-agent
docker compose rm -f datadog-agent
```

Do not run `docker system prune`, delete all containers, or `compose down` on a shared application project just to clean up the lab Agent. Stop/remove commands should target only the container created for this lesson.

Handle the test env file/API key per environment policy, keeping non-secret configuration if needed for documentation. Stopping the Agent means telemetry from that Agent stops; historical data or data from cloud integrations may still appear in Datadog.

You complete this lesson when you can demonstrate:

- The Agent runs on the right Docker host with a known image/version.
- Mounts and host identity match the objective.
- Required checks work and fresh data reaches the right Datadog organization/site.
- One host metric and container data are reconciled with lab timing.
- Tags are sufficient to locate the host again.
- You distinguish baseline features from logs, APM, DogStatsD, and integrations requiring extra setup.
- You know how to update configuration by recreating and cleanly stop/remove lab resources.

A containerized Agent is meaningful when the data it sends helps answer specific operational questions. Final practice: install using one of the two options, record hostname/version along with a fresh metric, explain each mount, and explicitly note which signals are not yet enabled in your configuration.
# Autodiscovery via Docker Labels

In a Docker environment, a container can be recreated with a different ID or IP. If a Datadog Agent check configuration holds onto an old IP, metric collection breaks even though the new service is still running. Autodiscovery solves pairing configuration to containers: the Agent detects containers, reads templates, and substitutes variables with matching values before scheduling checks.

This lesson uses Docker labels to configure the Redis check in a Linux lab. We trace end to end from container labels to resolved configuration, check results, and metrics in Datadog. The final sections distinguish labels for checks, logs, and service tags, as well as credential management and configuration lifecycles.

## 1. What does Autodiscovery do and what does it not do automatically?

A template describes how the Agent observes a service, such as Redis on port 6379. The container supplies dynamic information such as IP; the Agent combines them into a concrete instance.

```mermaid
flowchart LR
    A[Container created by Docker] --> B[Agent detects container]
    L[Docker labels containing template] --> C[Read and resolve configuration]
    B --> C
    C --> D[Agent runs integration check]
    D --> E[Metrics and service checks]
    E --> F[Datadog receives data]
```

Separate the stages clearly:

| Stage | Evidence | Does not yet prove |
| --- | --- | --- |
| Container is visible | Agent/runtime sees container metadata | Labels are valid |
| Template is read | Corresponding config appears in diagnostics | Variables resolved properly |
| Configuration is resolved | Concrete endpoint and parameters exist | Agent can connect to the service |
| Check runs successfully | Status/check has matching results | Backend has received new data |
| Metrics appear | Query in right scope has fresh points | Logs and traces are also enabled |

Autodiscovery does not install Redis, does not provision credentials automatically, and does not bypass Docker networking. Nor does it turn arbitrary software inside a container into a supported integration.

The Agent has mechanisms to detect reachable runtimes/APIs and uses templates to configure dynamic services. If it is not working, check feature detection and configuration for your running Agent version. [Basic Agent Autodiscovery documentation](https://docs.datadoghq.com/getting_started/containers/autodiscovery/).

## 2. Labels live on the monitored container

With Docker labels, the template is attached to the application or service container to be collected—for example, the Redis container. The Agent reads those labels via the runtime API. Putting a Redis label on the Agent container "so the Agent finds it easier" puts the configuration on the wrong object.

In standard Docker Compose:

```yaml
services:
  redis:
    image: redis:7
    labels:
      com.datadoghq.ad.checks: >-
        {"redisdb":{"init_config":{},"instances":[{"host":"%%host%%","port":6379}]}}
```

Here, `labels` sits directly under the `redis` service so it becomes container labels. Docker distinguishes it from `deploy.labels`, which describes the deployment platform's service and does not automatically place those labels onto containers. [Docker Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/), [Docker Compose Deploy labels](https://docs.docker.com/reference/compose-file/deploy/#labels).

Inspect the actual container after deployment rather than looking only at the source file. A valid file might not be applied yet, another Compose override might alter labels, or you may be inspecting a container from a different project.

In Docker Swarm, Kubernetes, or ECS, configuration placement follows separate rules. This lesson uses Docker Compose on a single host, not Swarm service configs or pod annotations in place of Docker container labels.

## 3. Label v2: a JSON object for checks

For Agent 7.36 and later, Datadog documentation describes the `com.datadoghq.ad.checks` label using the v2 structure. The inner key is the integration name; each integration has its configuration and list of instances. [Docker and Integrations documentation](https://docs.datadoghq.com/containers/docker/integrations/).

Multi-line example for readability:

```json
{
  "redisdb": {
    "init_config": {},
    "instances": [
      {
        "host": "%%host%%",
        "port": 6379,
        "tags": ["autodiscovery_lab:labels_v2"]
      }
    ]
  }
}
```

Reading the structure:

| Component | Meaning |
| --- | --- |
| `redisdb` | Agent integration/check name |
| `init_config` | Shared integration configuration; left empty in this example |
| `instances` | Check instances to instantiate from the template |
| `host` | Endpoint that the Agent will replace with container information |
| `port` | Service port in the container, here Redis 6379 |
| `tags` | Extra tags on instance data to locate the lab |

Do not replace `redisdb` with a service name like `orders-cache` just because that is the display name you want. The integration name tells the Agent which check to run; the service name used to identify telemetry has a different role.

The label holds JSON as a string. In Compose, valid YAML does not guarantee a valid JSON string. You still need exact JSON braces, commas, double quotes, and data types expected by the integration.

## 4. Template variables resolved by the Agent

Some key variables:

| Variable | Purpose in this lesson |
| --- | --- |
| `%%host%%` | Gets the network IP of the container matched with the template |
| `%%port%%` | Gets the port selected per Autodiscovery rules |
| `%%env_<ENV_VAR>%%` | Reads an environment variable as seen by the Agent process |

These are not Compose `${VAR}` interpolations or shell `$VAR` expansions. The Agent processes them when the template is matched to a service. Documentation also covers specific network/port variables; support depends on platform. [Autodiscovery Template Variables reference](https://docs.datadoghq.com/containers/guide/template_variables/).

In the lab, we use `%%host%%` while hardcoding port 6379 because that is the chosen Redis port. For containers exposing multiple ports, do not assume `%%port%%` always picks the application port you want. Check the rules and resolved configuration before relying on it.

Expected form of the result:

```text
Template: host: %%host%%, port: 6379
Resolved: host: <Redis container IP>, port: 6379
```

Do not hardcode an example IP into deployment files. The IP can change after recreation; resolving per container is what avoids depending on an old address.

With multiple networks, the chosen IP must be on a path reachable by the Agent. Metadata discovery does not create network routes. If using network-specific variables, verify actual network names and fallback behavior per your running Agent's documentation.

## 5. Prerequisites before running the lab

The lab requires:

- Linux Docker Engine and Compose plugin supporting the sample configuration.
- Permission to run Docker on the test host.
- A Datadog organization/site and API key for the data ingestion path.
- An Agent image that includes the Redis integration and supports v2 labels.
- Agent permission to read runtime metadata via the Docker socket.
- Network connectivity between Agent and Redis, plus outbound access from Agent to Datadog.

The Redis check is bundled in the Agent per integration docs; credentials and permissions on the Redis side must be configured when the service requires them. [Redis integration documentation](https://docs.datadoghq.com/integrations/redisdb/).

Check the target daemon and existing containers:

```bash
docker context show
docker version
docker compose version
docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
```

If the host already has an Agent serving the same role, use that Agent and wire up the lab appropriately or choose a separate VM. Do not spawn a second Agent collecting the entire host just to test a label.

In this lesson, Redis holds short-lived test data with no real data and no port published to the host. An unauthenticated setup is strictly for a controlled lab network. For real Redis instances, preserve your environment's authentication/ACL/TLS mechanisms and configure the check accordingly.

## 6. Compose configuration set for the lab

Prepare `datadog-agent.env` outside Git with restricted read permissions. Example:

```dotenv
DD_API_KEY=REPLACE_WITH_DATADOG_API_KEY
DD_SITE=datadoghq.com
DD_ENV=lab
DD_TAGS=team:platform purpose:autodiscovery-lab
DD_APM_ENABLED=false
DD_LOGS_ENABLED=false
```

Replace the real key and site before running. The env file contains a plaintext secret; do not include it in guide outputs or shared screenshots.

Create `compose.yaml` for an isolated lab project:

```yaml
services:
  datadog-agent:
    image: registry.datadoghq.com/agent:7
    restart: unless-stopped
    pid: host
    cgroup: host
    env_file:
      - ./datadog-agent.env
    environment:
      DD_IGNORE_AUTOCONF: redisdb
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - /proc:/host/proc:ro
      - /sys/fs/cgroup:/host/sys/fs/cgroup:ro
    networks:
      - lab

  redis:
    image: redis:7
    command:
      - redis-server
      - --save
      - ""
      - --appendonly
      - "no"
      - --protected-mode
      - "no"
    labels:
      com.datadoghq.ad.checks: >-
        {"redisdb":{"init_config":{},"instances":[{"host":"%%host%%","port":6379,"tags":["autodiscovery_lab:labels_v2"]}]}}
      com.datadoghq.tags.env: lab
      com.datadoghq.tags.service: orders-cache-lab
      com.datadoghq.tags.version: "7-lab"
    networks:
      - lab

networks:
  lab:
    driver: bridge
```

The Agent's host mounts and namespaces are standard Linux configuration; consult specific guides if using another environment. The Docker socket still grants significant daemon access even when mounted `:ro`. [Docker Agent documentation](https://docs.datadoghq.com/containers/docker/).

Both containers share the `lab` network. The Agent uses the container IP and port 6379 inside that network; there is no need to publish 6379 to the host for the check to take this path. Default or declared networks in Compose provide communication between participating services. [Docker Compose networking documentation](https://docs.docker.com/compose/how-tos/networking/).

Major image tags in examples can change over time. Record the running Agent version/image; pin versions or digests when reproducibility of a specific deployment is required.

## 7. Why does the lab disable Redis auto-configuration?

Redis belongs to the group of integrations that have auto-configuration. Therefore, seeing Redis metrics after starting the container does not prove the label you wrote is being used.

In the lab, `DD_IGNORE_AUTOCONF: redisdb` disables auto-configuration for this integration so it is easy to observe explicit configuration from the label. It does not mean the Redis check was removed from the image or that all Redis configurations are disabled. [Autodiscovery Auto-Configuration documentation](https://docs.datadoghq.com/containers/guide/auto_conf/).

In real operations:

| Config source | Question to answer |
| --- | --- |
| Default auto-configuration | Does it match the actual endpoint/credentials? |
| Docker labels | Which template is on the current container? |
| Agent config files | Are there static instances or templates for the same integration? |
| Other config sources | Are extra instances being created for the same endpoint? |

Do not apply a rule of thumb that "having multiple files guarantees double counting". Read the resolved configuration, provider sources, integrations, and endpoints actually scheduled. Precedence/deduplication mechanisms also depend on configuration type and Agent version.

The lab's goal is one active source, one Redis endpoint, and one explainable set of instances. Once understood, you can choose to keep auto-configuration or manage custom templates as needed.

## 8. Start and inspect actual container labels

In the designated lab project:

```bash
docker compose -p dd-ad-lab config --quiet
docker compose -p dd-ad-lab up -d
docker compose -p dd-ad-lab ps
```

Check Redis readiness:

```bash
docker compose -p dd-ad-lab exec -T redis redis-cli PING
```

`PONG` confirms Redis responds from inside the Redis container. It does not prove the Agent in another container can connect.

Retrieve the label from the actual Redis container:

```bash
docker inspect \
  --format '{{index .Config.Labels "com.datadoghq.ad.checks"}}' \
  "$(docker compose -p dd-ad-lab ps -q redis)"
```

This is a Bash command using command substitution to obtain the service's exact container ID. If the service is not running or has multiple replicas, identify each ID before inspecting rather than collapsing output into a single container name.

Read the returned JSON string and compare it against the intended template. Avoid dumping entire container inspect/environment output for sharing, as other sections may contain secrets.

Three easy-to-distinguish cases:

```text
No label: error in placement/deployment/target container
Label present with wrong content: error in config or override
Correct label present: proceed to check Agent reading and resolving
```

`compose config --quiet` does not validate that all JSON inside labels is valid for the Agent. Docker can store a broken string label without complaint; the Agent is what must parse the template content.

## 9. Check resolved configuration inside the Agent

Run:

```bash
docker compose -p dd-ad-lab exec -T datadog-agent agent version
docker compose -p dd-ad-lab exec -T datadog-agent agent configcheck -v
```

`configcheck -v` lets you inspect both unresolved templates and configuration sources. Troubleshooting docs show examples of configs sourced from Docker container labels along with unresolved warnings. [Autodiscovery Troubleshooting documentation](https://docs.datadoghq.com/agent/troubleshooting/autodiscovery/).

Look for corresponding evidence:

| What to look for | Lab expectation |
| --- | --- |
| Integration | `redisdb` |
| Provider/source | Can confirm template came from container labels |
| Resolved host | Redis container IP on a path reachable by Agent |
| Port | 6379 |
| Lab tag | `autodiscovery_lab:labels_v2` |
| Warnings | No parse/resolve errors related to this template |

Output varies by version; do not require character-for-character heading matches. What matters is being able to explain which configuration was generated for which container.

If you still see `%%host%%` under unresolved, do not run a backend query and conclude Datadog failed to ingest. First check the container/runtime listener, matching conditions, and unresolvable variables.

A resolved template pointing to an IP on the wrong network is also insufficient. Concrete configuration is diagnostic evidence for connectivity, not proof that connectivity succeeded.

## 10. Check running checks and submitted data

Run:

```bash
docker compose -p dd-ad-lab exec -T datadog-agent agent status
```

In the checks output, locate `redisdb` and read its instance, run count, warnings/errors, and sample count if present. Distinguish:

- No check: template not scheduled or integration absent.
- Check present with error: discovery succeeded, now resolve endpoint/auth/permissions/schema.
- Check succeeds: verify submission path and backend data.

A `connection refused` error typically points investigation to endpoint/listener/service readiness. An authentication error points to credentials/ACL. Do not tweak JSON randomly when evidence points directly to a concrete network error.

You can issue a small test operation against lab Redis:

```bash
docker compose -p dd-ad-lab exec -T redis redis-cli SET ad_lab_marker 1
docker compose -p dd-ad-lab exec -T redis redis-cli GET ad_lab_marker
```

These operations are against the lesson's test Redis, never production Redis. They help generate a known window of activity; they do not guarantee a metric in the UI equals the exact number of commands typed, because the Agent and other clients also send commands.

In Datadog, find a Redis metric such as `redis.net.clients`, filter by the lab tag, and view fresh data:

```text
avg:redis.net.clients{autodiscovery_lab:labels_v2} by {host}
```

This metric describes clients, not `orders-api` HTTP requests. If it does not appear, check actual metric name and metadata, time window, organization/site, and submission status. Having host/container CPU in the UI does not substitute for proof that the Redis check sent its own metrics.

## 11. Controlled endpoint failure test

A useful check is introducing exactly one error in the template and observing which stage fails. In the lab project, change the port in the label from 6379 to a port with no Redis listener, such as 6380.

Reapply the Redis container carrying the label:

```bash
docker compose -p dd-ad-lab up -d --force-recreate redis
```

After the necessary discovery/collection interval, check:

```bash
docker compose -p dd-ad-lab exec -T datadog-agent agent configcheck -v
docker compose -p dd-ad-lab exec -T datadog-agent agent status
```

Expected reasoning outcome:

```text
Label remains valid JSON
Template still resolves
Resolved endpoint has port 6380
Redis connection check fails
```

Do not insist on a single fixed error string because runtimes and connection timing can vary. The objective is seeing that "resolving" does not mean "check succeeded".

Restore port 6379 in the label, recreate the `redis` service properly, then confirm the check recovers and fresh data points arrive. Do not merely reopen a graph showing old data and declare the fix successful.

This test recreates the lab Redis and can discard test data. Do not apply it as an ad-hoc diagnostic step on stateful real services.

## 12. Label changes must be applied to a new container

Editing the Compose file only changes the declarative source. An existing container keeps the configuration/labels attached at creation time until replaced via the deployment mechanism.

Distinguish:

| Operation | What happens |
| --- | --- |
| Edit JSON in editor | File changes, runtime does not necessarily change |
| `docker restart` old container | Reruns the same container with old labels |
| Compose update/recreate service | New container receives current declared config |
| Rebuild image with new Dockerfile LABEL | New image has new metadata; old container still needs replacement |

When a new container replaces the old one, its ID will differ; its IP may change. Autodiscovery must attach the template to the current container and produce the matching endpoint. Do not make "IP must definitely change" a test criterion, since the runtime may reassign the same address.

Save before/after evidence:

```text
Container ID
Actual label
Resolved endpoint
Configuration source
Check result
Fresh metric and timestamp
```

If changing labels baked via a Dockerfile, distinguish image builds from container rollouts. If attaching labels in Compose at deploy time, you do not necessarily need to rebuild the application image just to change environment/tag values.

## 13. Logs label is a separate configuration

To select logs for a container, you can use a separate label:

```yaml
labels:
  com.datadoghq.ad.logs: >-
    [{"source":"redis","service":"orders-cache-lab"}]
```

For stdout/stderr under Docker log collection, this directs the log source; it is not a Redis metric check. The Agent must have log collection enabled and a log reading path matching the environment's log driver/mounts. [Docker Log Collection documentation](https://docs.datadoghq.com/containers/docker/log/).

The baseline lab set `DD_LOGS_ENABLED=false`. Adding a logs label while keeping the Logs Agent disabled will not automatically produce logs in the backend. To extend, follow Docker log collection config for your version/runtime, reapply the Agent, and pick a proper test source.

Distinguish three file paths:

| Path | Question |
| --- | --- |
| Container stdout/stderr | Where does the Docker log driver store/forward data? |
| File inside application container | Does the Agent have a mount able to read that file? |
| Path in logs config | Is the path as seen from the Agent correct? |

Do not put `/var/log/app.log` into a label and assume the Agent can read every container's private filesystem. For file logs, share the appropriate path and tie configuration to the right lifecycle.

Use a known test marker to verify logs, then check source/service/timestamp and duplicates. Having the right label alongside a passing metric check does not prove logs are being read.

## 14. Service tags are not check templates

The following labels serve Unified Service Tagging:

```yaml
labels:
  com.datadoghq.tags.env: lab
  com.datadoghq.tags.service: orders-cache-lab
  com.datadoghq.tags.version: "7-lab"
```

They help attach consistent metadata to supported telemetry. For third-party software not using a Datadog SDK, these Docker labels can supply the corresponding tagging. [Unified Service Tagging documentation](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Comparison:

| Label family | Purpose |
| --- | --- |
| `com.datadoghq.ad.checks` | Declare integration/check instances |
| `com.datadoghq.ad.logs` | Declare log collection for the container |
| `com.datadoghq.tags.*` | Identify environment/service/version |
| Arbitrary business labels | Docker metadata; converting to tags requires appropriate mechanisms |

A custom label `team:platform` does not automatically become every kind of Datadog tag across every signal. Verify extraction and actual metadata before writing queries that depend on it.

Nor should you use the Redis integration name `redisdb` as the service name for every application calling Redis. The `service` tag should represent the scope you want to observe, whereas the integration name specifies the check logic.

Traces still require instrumentation and a separate APM ingestion path. Attaching service labels does not automatically create spans or trace every request.

## 15. Credentials in templates must be managed separately

Never write real passwords into labels. Anyone with permission to inspect containers or read deployment configs can see that metadata.

Illustrative form of adding a credential to an instance:

```json
{
  "host": "%%host%%",
  "port": 6379,
  "password": "%%env_REDIS_PASSWORD%%"
}
```

Common pitfall: the `REDIS_PASSWORD` variable here must exist in the environment seen by the Agent process. Setting a variable only on the Redis container does not automatically pass it to the Agent. Redis authentication must also be configured properly on its own; a label does not change the Redis server's password.

Env templates avoid hardcoding secrets inside labels, yet env remains sensitive data readable by users with appropriate privileges. Do not treat it as a security boundary against Docker administrators.

When using a secret backend, Datadog provides secrets management and reference syntax depending on supported backends/versions. Choose the method deployed in your organization, grant permission to fetch secrets, and verify resolution; do not copy a reference string without configuring the backend. [Agent Secrets Management documentation](https://docs.datadoghq.com/agent/configuration/secrets-management/).

When rotating credentials, identify which layer updates the value and what reload/recreate is needed. Continue checking that check authentication succeeds rather than only confirming the secret file changed.

## 16. Label v1 compatibility and multiple checks

Older Agents have a v1 label set such as:

```yaml
labels:
  com.datadoghq.ad.check_names: '["redisdb"]'
  com.datadoghq.ad.init_configs: '[{}]'
  com.datadoghq.ad.instances: '[{"host":"%%host%%","port":6379}]'
```

This is a different syntax from the v2 object in this lesson. If you must maintain an older version, use the matching version's template and check how configurations pair when there are multiple checks/instances. Do not change a single label in the v1 set and call it a complete migration.

Do not attach both v1 and v2 sets for the same purpose hoping one gets read. Choose one format matching your running Agent and use diagnostics to prove which config source is active.

V2 can hold multiple integration keys or multiple instances when needed. Only do so if the container actually exposes the corresponding endpoints and you can explain what each check measures. Two instances pointing at the same Redis do not become two replicas; they may simply be two ways of collecting the same source.

Do not use labels to substitute for installing a missing integration. If an integration is absent from the image, you need the right image/installation; if a check requires special filesystem/process access, consult its specific support guide.

## 17. Limit scope and avoid duplicate configuration

The Agent seeing many containers does not mean checks should be created for all of them. Container discovery include/exclude rules, template sources, and actual labels all affect collection scope.

When a check is missing, check existing filters before adding another template. When more data arrives than expected, inspect resolved instance counts and provider sources before hiding duplicates in a query with an average.

A helpful scope checklist:

| Question | Reason |
| --- | --- |
| How many Agents collect the same host/service? | Identify ownership of the collection path |
| How many check instances target this endpoint? | Detect duplicate configs or multiple purposes |
| Are default/file/label configs sharing an integration? | Understand which source is scheduled |
| Which filters apply to containers? | Explain skipped containers |
| Which tags are produced per instance? | Write accurate queries and manage series |
| Are templates propagated to other environments? | Avoid wrong credentials/endpoints during rollout |

Keep lab tags stable, such as `autodiscovery_lab:labels_v2`. Do not put timestamps, request IDs, or user IDs into instance tags to track trial runs; continuously changing values can inflate series counts without helping long-term observation.

With multiple replicas, know by design how each endpoint is collected once. Autodiscovery handles dynamic resources; it does not waive the need to design semantics and data ownership.

## 18. Common errors and complete practice exercise

| Symptom | Diagnostic direction |
| --- | --- |
| Labels missing in inspect | Right container/project, `labels` placement, recreated yet? |
| Docker has label but Agent lacks template | Runtime access, provider, filters, and version |
| Parse error present | JSON inside YAML string and key names |
| Template unresolved | Container matching, supported variables, source metadata |
| Resolved but connection refused | IP/port/listener/readiness/network |
| Authentication failed | Credentials seen by Agent, Redis auth/ACL |
| Redis metrics exist despite broken label | Default auto-configuration or another config source |
| Duplicate or hard-to-explain metrics | Agent/instance/provider/endpoint and tags |
| Metrics exist but no logs | Logs Agent, source, driver, mounts, and logs label |
| Service tag exists but no traces | Instrumentation/APM is a separate config path |
| Edited file but still using old port | Old runtime label, target service not recreated |
| Query empty after recreate | Discovery delay, new IP/identity, timeframe, and submission |

The practice exercise has four milestones:

1. Using the Compose lab, verify actual container labels and that resolved configuration originates from labels.
2. Prove the Redis check runs successfully and fresh metrics arrive with the lab tag.
3. Intentionally break the port in the label, distinguish check failure from parse/resolve failure, then restore it.
4. Recreate Redis, reconcile container ID/endpoint, and verify data continues arriving without hardcoding IPs.

Clean up only the lab project when finished. If the project contains only resources created for this lesson, you can run:

```bash
docker compose -p dd-ad-lab down
```

Do not add volume-removal flags or run host-wide Docker cleanups without a specific reason. On shared projects, stop/remove only the test services rather than tearing down the entire project.

Record Agent version, container ID, label template, resolved endpoint, provider source, check result, and a fresh metric with timestamp. Do not record credentials. With that evidence, you can explain why a container is monitored and pinpoint the exact failing stage when data disappears.
# Aligning Configuration Versions Across Config Servers

When deploying multiple Spring Cloud Config Servers to improve availability, all instances must return the exact same configuration version for the same application, profile, and label. If one node reads a new commit in Git while another node still uses an old commit, two Config Clients may receive different values simply because their requests went through different load balancer nodes.

You must distinguish two goals: **high availability** ensures clients can still reach the service when one Config Server fails; **configuration consistency** ensures remaining servers serve the same revision and interpret configuration identically. Having multiple replicas does not automatically produce consistency. To stay consistent, you must manage labels/revisions, backend configuration, caches/fetches, rollouts, and per-node verification.

This article focuses on the Spring Cloud Config Server Git backend, deploying multiple instances behind a load balancer, pinning revisions with tags or commits, inspecting the `version` field, handling drifted nodes, and coordinating Config Client refreshes. Similar principles apply to native or composite backends, though each source requires its own versioning mechanism.

## 1. Multi-Config Server Architecture

A Config Server cluster typically runs multiple instances on the same application version accessing the same Git repository. Config Clients call a stable address through a load balancer or service discovery.

~~~mermaid
flowchart TD
    C[Config Clients] --> LB[Load Balancer / Service]
    LB --> S1[Config Server A]
    LB --> S2[Config Server B]
    LB --> S3[Config Server C]
    S1 --> G[Shared Git remote]
    S2 --> G
    S3 --> G
    S1 --> B[Same application/profile/label]
    S2 --> B
    S3 --> B
~~~

Each Config Server can maintain its own local Git clone. When handling a request, the Git backend uses the local repository and its configured fetch mechanism to determine which revision to serve. Consequently, two instances may temporarily see different commits if they fetch a moving branch at different times.

Components that must be uniform across the cluster:

- Same Config Server artifact/image version and same Spring Cloud release train.
- Same Git URI, search paths, default label, and authentication rules.
- Same profile, label, and property source handling.
- Same Git access permissions and TLS/host verification policies.
- Same versions of non-Git sources if using a composite repository.
- Same rollout policy and pre-traffic revision checks.

A load balancer only distributes requests. It does not synchronize Git clones, lock revisions, or verify that responses from different nodes match.

## 2. Distinguishing Server Application Revision from Configuration Revision

Two separate versions must be tracked independently:

| Version | Represents | How to Control |
| --- | --- | --- |
| Config Server release | Code, dependencies, runtime, and repository handling logic | Image tag/digest, build version, rollout |
| Configuration revision | Configuration content read from Git or another backend | Git commit SHA, immutable tag, or secret/config store version |

Two Config Servers running the same image can still return different configuration if their local clones or labels differ. Conversely, two servers reading the same Git commit while running different logic versions can process property sources or encryption differently.

In production deployments, record both the server build version and the configuration revision. This helps pinpoint whether an incident stems from a Config Server code change or a configuration content change.

## 3. Identical Git Backend Configuration Across All Nodes

Example shared configuration for Config Server instances:

~~~yaml
server:
  port: 8888

spring:
  application:
    name: config-server
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_REPO_URI}
          default-label: release-2026.11
          clone-on-start: true
          refresh-rate: 30
          search-paths:
            - shared
            - applications
          username: ${CONFIG_GIT_USERNAME}
          password: ${CONFIG_GIT_TOKEN}
~~~

Values are injected from the same deployment configuration or secret manager source. Do not configure distinct URIs, default labels, or search paths per replica if the goal is for them to serve the same configuration set.

Key properties:

- `uri`: Git repository read by the backend.
- `default-label`: label used when requests omit a label.
- `clone-on-start`: clones the repository at server startup, surfacing access errors earlier.
- `refresh-rate`: interval in seconds between remote fetches per the Git backend mechanism. The default is typically 0, meaning fetch on every request; check documentation for your exact release.
- `search-paths`: directories searched inside the repository.
- `username` and `password`: Git read credentials; permissions must match, though the exact token need not be shared across environments.

`refresh-rate` is not an inter-server synchronization mechanism. Each node can fetch at a different time. Setting a short fetch interval makes branch changes visible sooner, yet does not establish a single cluster-wide commit point.

## 4. Each Node Has Its Own Local Clone

The Git backend typically clones the repository into Config Server's local working directory. Each replica should have its own clone directory with appropriate write permissions and sufficient disk space.

You can configure `basedir`:

~~~yaml
spring:
  cloud:
    config:
      server:
        git:
          basedir: /var/lib/config-server/git
          clone-on-start: true
~~~

In container environments, mount a volume for this path if the clone must persist across restarts. If no volume is persisted, the server can re-clone on startup. Whether keeping or discarding the clone, the authoritative source remains the Git remote and chosen label/revision.

Do not share a single clone directory modified concurrently by multiple Config Server processes without explicit locking and support. Giving each node its own clone avoids file contention and lets replicas fetch independently. What matters is that they access the same remote and request the same revision.

If a local clone becomes corrupted or out of sync, you can clear the cache under maintenance procedures so the server re-clones. Perform this only on a node removed from the load balancer and after verifying the `basedir` path; never delete shared data directories or other repositories.

## 5. Why Using a Moving Branch Can Cause Configuration Drift

Suppose Config Servers all use the `main` label:

- Server A fetches at 10:00:00 and gets commit `a1b2c3`.
- A new commit is merged into `main` at 10:00:15.
- Server B fetches at 10:00:20 and gets commit `d4e5f6`.
- During this window, requests through the load balancer can receive two different versions.

If `refresh-rate` is greater than 0, skew can persist until each node fetches again. If the refresh rate is 0, every request fetches under default behavior, yet the branch can still advance between two requests; two servers can still read different commits when requests arrive at different instants.

Therefore, branches like `main` fit environments wanting the latest configuration along development cadence, not immutable release identifiers. For production requiring reproducibility, pin an immutable tag or commit SHA.

## 6. Pinning Configuration with a Tag or Commit SHA

A label in Config Server can be any Git branch, tag, or revision supported by the backend. For each release, create a tag following a clear convention and protect tags against moving or overwriting.

Client example:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      label: release-2026.11
~~~

The client requests configuration for application `orders-service`, profile `prod`, and label `release-2026.11`. All Config Servers in the cluster are asked to read the same label. Provided the tag is unchanged and nodes have fetched that tag, they resolve to the exact same Git commit.

You can use a commit SHA if your deployment process prefers pinning revisions directly:

~~~yaml
spring:
  cloud:
    config:
      label: a1b2c3d4e5f678901234567890abcdef12345678
~~~

Confirm the supported label formats in your Git backend version. Whether choosing a tag or SHA, record the full commit hash in the deployment manifest. A tag is immutable only when the Git provider and release process protect against modifying or deleting tags.

Pinning a label keeps clients unaffected as the default branch advances. When releasing new configuration, create a new tag and update the client or deployment label through a tested workflow.

## 7. Checking the Revision on Each Config Server

With a Git backend, the Environment JSON response typically includes a `version` field representing the Git revision used to build the Environment. This field is a key signal for comparing nodes.

Endpoint format:

~~~text
/{application}/{profile}/{label}
~~~

Example calling each node directly, bypassing the load balancer:

~~~bash
curl --fail --silent --show-error \
  http://config-server-a.internal:8888/orders-service/prod/release-2026.11

curl --fail --silent --show-error \
  http://config-server-b.internal:8888/orders-service/prod/release-2026.11
~~~

You can print only metadata and property source names using `jq`, avoiding printing configuration values that may contain secrets:

~~~bash
curl --fail --silent --show-error \
  http://config-server-a.internal:8888/orders-service/prod/release-2026.11 \
  | jq '{name, profiles, label, version, sources: [.propertySources[].name]}'
~~~

Repeat for every node. Fields to compare:

- `name`: requested application.
- `profiles`: effective profiles.
- `label`: resolved label.
- `version`: Git revision.
- `propertySources[].name`: set of sources contributing to the Environment.

Do not save full JSON responses to logs or artifacts if responses may contain decrypted secrets. During production checks, extract only non-sensitive metadata.

## 8. Comparing Configuration Content, Not Just Labels

Two nodes may return the same label, yet you still must verify the actual revision and property sources. With a Git backend, `version` indicates the commit used; if `version` matches while property sources differ, check search paths, profiles, composite backends, and server configuration.

You can compare a set of non-sensitive keys via the YAML endpoint:

~~~bash
curl --fail --silent --show-error \
  http://config-server-a.internal:8888/orders-service-prod.yml \
  --output node-a.yml

curl --fail --silent --show-error \
  http://config-server-b.internal:8888/orders-service-prod.yml \
  --output node-b.yml

diff -u node-a.yml node-b.yml
~~~

Use file output only if the endpoint returns no secrets or when using test fixtures. If configuration contains secrets, compare checksums or a filtered key set inside a secure tool; never write plaintext to temporary files.

For overall verification, you can construct a release manifest containing:

~~~yaml
config-release:
  id: release-2026.11
  git-commit: a1b2c3d4e5f678901234567890abcdef12345678
  applications:
    - orders-service
    - payment-service
~~~

This manifest is release metadata and contains no secrets. Each node can be checked against the expected revision before entering the load balancer.

## 9. Config Server Health Checks and Readiness

`/actuator/health` shows whether the process is running and configured health indicators are healthy. However, HTTP 200 from the health endpoint does not prove by itself that the node is serving the same Git revision as the other replicas.

Distinguish clearly:

- **Liveness**: JVM and application are alive; the process can continue running.
- **Readiness**: the node is eligible to receive configuration requests.
- **Configuration parity**: the node is serving the expected label/revision and property source set.

A Config Server readiness flow can verify:

1. The application started and the health endpoint is available.
2. The Git backend can read the required repository.
3. A test request with a representative application/profile/label succeeds.
4. The `version` field matches the revision specified by the release manifest.
5. The node enters the load balancer only once all mandatory checks pass.

Do not run heavy Git fetches or expensive configuration queries at high frequency inside every health probe. You can run parity checks periodically or during deployment steps, store the result, and have readiness read the verified status. When a node's revision drifts, remove it from the load balancer or mark it unready until synchronized.

## 10. Load Balancer and Client Configuration

Config Clients should call a stable cluster endpoint:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import: "configserver:https://config.internal.example"
  cloud:
    config:
      label: release-2026.11
~~~

The load balancer distributes requests across eligible Config Server instances. Depending on your platform, this can be an infrastructure load balancer, a Kubernetes Service, or service discovery.

Key principles:

- Admit only nodes that pass readiness/parity checks into the pool.
- Keep health checks fast without creating unnecessary Git load.
- If a node fails Git access or serves the wrong revision, take it out of rotation.
- Maintain identical TLS trust, authentication policies, and authorization across nodes.
- Avoid configuring clients to point directly to a single node when HA is the goal.
- Record which node served a request for troubleshooting; you can add an internal response header or safe log correlation at the gateway layer.

Sticky sessions do not solve consistency. They only keep a client returning to the same node; other clients can still hit a different revision. Pinning immutable labels and checking parity are the core safeguards.

## 11. Consistency with Multiple Backends or Composite Repositories

Git is not the only source that can contribute to the Environment. If Config Server uses a composite repository combining Git, Vault, or native backends, matching Git commits alone does not guarantee identical responses.

Manage versions for every source:

| Backend | How to Control Version |
| --- | --- |
| Git | Immutable tag or commit SHA |
| Native classpath | Identical image digest and artifact |
| Native filesystem | Identical immutable snapshot/versioned directory mounted on all nodes |
| Vault KV v2 | Record secret version or release metadata |
| Other backends | Use dedicated version/identifier and verify uniform readability |

A Git label does not pin a Vault KV version. If a Vault secret changes independently, two Config Servers can return different values despite identical Git revisions, depending on caching and how the backend reads secrets. Determine which backend is authoritative and construct a release manifest covering all relevant versions.

With a native filesystem, avoid manually updating files directly on individual hosts. Use an immutable image or volume snapshot, deploy the exact same version to all replicas, and verify checksums or manifests.

## 12. Consistent Configuration Release Workflow

A release workflow can include:

1. Open a pull request for the configuration change.
2. Validate YAML/properties syntax, schema, required keys, and relevant profiles.
3. Review the blast radius of shared and per-application files.
4. Merge changes into Git.
5. Create an immutable release tag or record the commit SHA.
6. Update the target label for Config Clients or deployments.
7. Ensure all Config Servers have fetched that revision.
8. Call the Environment endpoint directly on each node and compare `version`.
9. Admit only parity-verified nodes into the load balancer.
10. Refresh or roll out clients in cohorts.
11. Monitor revisions and configuration errors on each client.
12. Record the manifest, release timestamp, and rollback plan.

For an active production Config Server cluster, you can use blue/green deployment: stand up a new pool with the target server configuration and repository revision, verify parity, then shift traffic. This reduces the risk of half the cluster serving old configuration while the other half serves new configuration.

## 13. Handling a Drifted Node

If a node returns a different revision, do not let the load balancer continue routing random requests to it.

Handling procedure:

1. Record the node, application, profile, label, and returned revision.
2. Mark the node unready or drain it from the load balancer.
3. Inspect Git URI, credentials, network, DNS, TLS, and remote branches/tags.
4. Inspect `basedir`, local clone, `refresh-rate`, and fetch logs.
5. Confirm the node uses the correct default label and search paths.
6. If the local clone is corrupted or stale, refresh the clone following an approved maintenance procedure.
7. Call the endpoint directly again and confirm the revision matches the manifest.
8. Return the node to the load balancer after the parity check passes.

Do not edit files directly inside the local clone to force a node to return desired values. The local clone is a working cache of the Git backend; manual edits absent from the remote are hard to reproduce and can be overwritten by fetches.

## 14. Rolling Back to a Released Revision

When new configuration causes errors, rollback should target a known, reproducible revision. If clients pin labels, update back to the previous tag or commit SHA recorded in the manifest.

Example:

~~~yaml
spring:
  cloud:
    config:
      label: release-2026.10
~~~

After changing the label, verify that all Config Servers return the same prior revision. Then refresh or roll out clients per procedure. Do not change the default label on only one node; all replicas must share the same server configuration and label policy.

If a tag was modified or deleted, rollback becomes hard to verify. Protect release tags and preserve manifests recording full commit SHAs. During emergency rollbacks, you can point directly to a verified commit if the Git backend and deployment workflow support it.

## 15. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Two Config Servers return different versions | Fetched branch at different times, different label, or stale clone | Call each node directly and compare `version` |
| Same label yet different property sources | Different search paths, profiles, or secondary backends | Compare `profiles`, `propertySources`, and server configuration |
| New node fails to start | Git credentials, TLS, or repository unreachable | Check `clone-on-start` logs and Git permissions |
| Node returns old revision longer than expected | Large `refresh-rate` or fetch failure | Inspect fetch logs and refresh rate configuration |
| Health returns UP while configuration is wrong | Health does not verify revision parity | Add readiness/parity validation |
| Clients intermittently get right or wrong config | Load balancer still routes to a drifted node in the pool | Identify which node served the request and remove stale nodes |
| Rollback has no effect | Clients still use another label or have not refreshed | Check client requests and the Environment endpoint |
| Composite responses differ | Vault/native backends are on different versions | Check versions separately for each backend |
| Local clone is corrupted or dirty | Filesystem, permission, or process interference with clone | Remove node from pool, inspect `basedir`, and re-clone |

When troubleshooting, always call each node directly to separate load balancer issues from backend issues. Then compare application/profile/label, Git revision, property sources, and secondary backends. Never rely solely on a request routed through the load balancer, since the next request may land on a different replica.

## 16. Operational Principles

- Deploy Config Server replicas with identical artifacts and backend configuration.
- Share the same Git remote, search paths, credential policies, and default label.
- Give each node its own local clone; never edit clones manually.
- Use immutable tags or commit SHAs to pin production configuration.
- Treat `refresh-rate` as a per-node fetch policy, not cluster synchronization.
- Verify `version` and property sources directly on each node.
- Admit only nodes passing readiness and revision parity into the load balancer.
- With native/composite backends, version every source, not just Git.
- Track both Config Server releases and configuration revisions.
- Maintain release manifests and retain prior revisions for rollback.
- Refresh clients only after the server cluster uniformly serves the target revision.

Availability of a Config Server cluster is meaningful only when nodes return explainable, reproducible configuration. Using the same branch does not guarantee the same commit at every instant; using the same image does not guarantee identical backend contents. Pinning immutable revisions, checking `version` across every replica, governing composite sources, and serving traffic exclusively from parity-verified nodes ensure Config Clients receive consistent configuration throughout releases and operations.

## References

- [Spring Cloud Config Reference – Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config Reference – Serving Configuration](https://docs.spring.io/spring-cloud-config/reference/server/serving-configuration.html)
- [Spring Boot Reference – Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)

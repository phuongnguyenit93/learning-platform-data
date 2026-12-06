# Distinguishing Software Version, Deployment, and Running Instance

When operating an application, the question "which version is running?" is often not enough to pinpoint the exact state of the system. A single software version can be deployed multiple times across different environments; each deployment can create multiple concurrently running instances. During an update, old and new instances may even coexist for a period of time.

To track and troubleshoot incidents accurately, you must distinguish three concepts: **software version** describes the packaged software content; **deployment** describes delivering an artifact along with configuration into an environment; and **running instance** is a specific process or execution unit created within that environment.

## 1. Software Version: What Software Was Built?

A software version identifies a release or a specific set of software content. It is usually tied to source code, a build, and an artifact stored in a repository such as a package registry or container registry.

For example, the development team releases the `orders-api` service at version `2.4.1`. This version may be created from a Git tag, then compiled and packaged into a container image. When the image is pushed to a registry, its digest provides an immutable content identifier, such as `sha256:<digest>`.

A version label like `2.4.1` is human-readable and convenient for communication. However, relying solely on a tag may not be enough to identify the exact bytes that will run: some registries allow a tag to be reassigned to a different image. When traceability or ensuring the exact tested artifact is deployed matters, you should record the immutable digest as well.

A software version answers the questions:

- Which release does the source code or software package belong to?
- Which artifact was produced by the build process?
- Does the artifact content match what was tested?

A software version does not tell you which environment the artifact is installed in, how many copies are running, or whether those copies are healthy.

## 2. Deployment: Which Artifact Was Delivered to Which Environment?

A deployment binds a specific artifact to a target environment and operational configuration at the time of deployment. In practice, the word "deployment" often refers to both **the execution of the deployment operation** and **the revision/state created after that operation**. When tracking history, you need to record the deployment ID or revision to distinguish individual executions.

A deployment record typically includes:

- Target environment, such as `staging` or `production`.
- Version and digest of the deployed artifact.
- References to the configuration, secrets, or config revision used; secret values themselves should not be written directly into the record.
- Timestamp and the user or pipeline that triggered the deployment.
- Rollout strategy, such as rolling, blue-green, or canary.
- Deployment status and outcome, including post-release verification steps.

The same artifact `orders-api:2.4.1` can be deployed to `staging` in the morning and to `production` in the afternoon. These are two different deployments because they have distinct environments, configurations, timestamps, and revision IDs, even though they reference the same artifact.

Similarly, if the application does not change but the production configuration is updated, the system may create a new deployment revision while the software version and artifact digest remain unchanged. Therefore, when investigating a discrepancy between two environments, you must inspect both the artifact and its accompanying configuration.

A deployment answers the questions:

- Which artifact was delivered into a specific environment?
- Which configuration and rollout strategy were applied?
- Which deployment created the current state, and what was its outcome?

An operationally successful deployment does not necessarily mean the application is serving well. The outcome still must be verified through health checks, traffic validation, and appropriate operational metrics.

## 3. Running Instance: Which Specific Execution Unit Is Serving?

A running instance (or replica) is a specific execution unit of the application. Depending on the architecture, it can be a process, a container, a Kubernetes Pod, a VM, or a cloud platform instance.

A deployment typically creates one or more instances. For example, an `orders-api` deployment might maintain three Pods to distribute load. These Pods run the same image digest and receive configuration from the corresponding deployment revision, yet each Pod has its own runtime identity, placement, and startup timestamp.

Useful information to identify a running instance includes:

- Instance ID, container ID, or Pod name.
- Running node/host and startup timestamp.
- Actual loaded image digest or package version.
- Readiness, liveness, and traffic-serving status.
- Runtime metadata needed to correlate logs, metrics, and traces.

A running instance has a shorter lifecycle than a software version. When a Pod is replaced or a process restarts, the instance ID may change while the artifact and deployment remain the same. Conversely, when scaling from three to five replicas, the system gains additional running instances without necessarily creating a new software version.

## 4. Relationships Among the Three Concepts

The deployment flow moves from a built artifact to a deployment revision in an environment, and that revision is then executed by runtime instances:

```mermaid
flowchart TD
    A[Source code and version 2.4.1] --> B[Build artifact]
    B --> C[Artifact image digest]
    C --> D[Deployment revision in production]
    E[Production config revision] --> D
    D --> F[Replica / Pod 1]
    D --> G[Replica / Pod 2]
    D --> H[Replica / Pod 3]
```

These three concepts are related, but their names cannot be used interchangeably:

| Concept | Example Identifier | Scope | When Does It Change? |
|---|---|---|---|
| Software version | `orders-api 2.4.1`, image digest | Artifact content | When releasing or building a new artifact |
| Deployment | `prod-deploy-2026-12-02-01` | A deployment execution/revision in an environment | When executing a deployment or creating a new config/rollout revision |
| Running instance | `orders-api-pod-7f8c...` | A process, container, Pod, or VM | When an instance is created, replaced, restarted, or terminated |

One artifact can be used across multiple deployments. One deployment can manage multiple running instances. During a rolling update, some old instances may continue serving while new instances are starting up and being verified.

## 5. Example: Same Version, Multiple Deployments

Suppose the development team builds `orders-api:2.4.1` and stores the image with digest `sha256:abc...`. This artifact is tested in staging and then promoted to production.

| Attribute | Staging Deployment | Production Deployment |
|---|---|---|
| Software version | `2.4.1` | `2.4.1` |
| Artifact digest | `sha256:abc...` | `sha256:abc...` |
| Deployment ID | `staging-deploy-018` | `prod-deploy-042` |
| Configuration | `staging-config-r8` | `prod-config-r18` |
| Instances | 2 Pods | 3 Pods |

Both environments run the same software content, yet they have different deployment IDs, configurations, and replica counts. Looking only at the `2.4.1` label, an operator would not know in which environment, by which revision, or by which Pod a specific request was handled.

While updating production from `2.4.1` to `2.5.0` using a rolling strategy, the system may temporarily run two Pods of version `2.4.1` and one Pod of version `2.5.0`. This is a normal transitional state if the rollout is designed that way and cross-version compatibility is guaranteed. Therefore, you should check the status of individual replicas rather than assuming the entire environment switched versions the moment the deployment command started.

## 6. Redeployment and Rollback

Redeploying the same artifact may be necessary when recovering an environment, changing configuration, or recreating failed instances. In such cases, the software version may remain unchanged, while the deployment and the identities of the new instances will differ.

A rollback typically creates a new deployment referencing a previous artifact. For example, when `2.5.0` causes errors, the pipeline can create a new deployment revision that reuses the digest of `2.4.1`. The history still retains the `2.5.0` deployment that occurred and records the rollback deployment afterward. New Pods created from the old artifact receive new instance IDs.

Therefore, rollback does not mean erasing deployment history or turning existing instances back in time. It is a traceable deployment action that reselects a known artifact and creates a new runtime state. For backward-incompatible data schema changes or migrations, application rollback also depends on data compatibility; reselecting an old image alone does not guarantee full system recovery.

## 7. Using the Three Concepts During Incident Investigation

When a request fails, trace through the three layers of identification:

1. **Software version:** Which artifact version and digest handled the request? Does that artifact match the tested build?
2. **Deployment:** Which deployment revision delivered the artifact into the environment? Did configuration, rollout settings, or deployment timing change?
3. **Running instance:** Which Pod/container/process handled the request? Is that instance healthy in readiness, experiencing abnormal restarts, or facing a node-specific issue?

For example, if only one Pod returns errors while the remaining Pods behave normally, the root cause may lie in the instance, node, or runtime state. If all production Pods fail after a deployment while staging remains healthy, compare the deployment revisions and configurations of the two environments. If the error appears across every environment running the same digest, inspect the artifact itself or the source code changes.

Logging and telemetry should include appropriate identifying fields such as service version, artifact digest, deployment ID/revision, environment, and instance ID. These fields connect a request trace directly to the exact deployment and instance that processed it.

## 8. Common Misconceptions

- **Assuming one version has only one deployment:** a single artifact can be deployed multiple times across different environments or at different times.
- **Assuming one deployment has only one instance:** systems typically run multiple replicas for load handling and high availability.
- **Assuming a successful deployment means the application is healthy:** the rollout operation can finish while health checks, dependency access, or request processing are still failing.
- **Using tags instead of immutable artifact identifiers:** tags can be moved; digests pin the exact image content.
- **Assuming all replicas switch versions simultaneously:** rolling updates and canaries commonly create transitional states where multiple versions coexist.

When reporting release status, clearly state the artifact version or digest, the deployment revision and environment, and the status/count of running instances. Together, these three pieces of information provide a complete picture of what software was released, where it was deployed, and which execution units are serving users.

# What is software deployment and what problems does it solve?

An application can only serve users once its source code has been turned into a runnable version, delivered to the target environment, and started with the appropriate configuration. The process of bringing that version into the operating environment is called **software deployment**.

Deployment is part of the lifecycle of putting an application into use. This work includes preparing artifacts, providing configuration and secrets, selecting the target environment, installing or updating the version, checking application health, orchestrating traffic, and verifying after changes. Therefore, deployment is not simply copying a file onto a server. A deployment is only meaningful when the new version actually runs in the intended environment and the system continues to meet operational requirements.

## 1. From source code to a running version

During development, developers typically run the application on their personal machines. That environment may contain libraries, environment variables, test data, and tools that real servers do not have. For the application to work reliably elsewhere, the development team needs to produce a clear unit of delivery and a process for bringing that unit into the target environment.

A typical flow can be described as follows:

```mermaid
flowchart LR
    A[Source code] --> B[Build and test]
    B --> C[Versioned artifact]
    C --> D[Prepare configuration and environment]
    D --> E[Deploy]
    E --> F[Health check]
    F --> G[Traffic orchestration]
    G --> H[Verification and monitoring]
```

These steps can be automated using a CI/CD pipeline, but each step still addresses a distinct responsibility:

- **Source code and build:** source code is compiled, packaged, or built into an executable product.
- **Artifact:** a deployment package identified by a version or hash. Examples include executable files, application packages, container images, or release bundles.
- **Configuration and environment:** the application receives the settings required for the target environment, such as dependent service addresses, resource limits, and authentication credentials.
- **Installation or update:** the artifact is placed onto the application runtime platform, such as a server, virtual machine, container cluster, or cloud platform.
- **Checks and traffic shifting:** the system confirms the new version starts properly, then allows users or other services to send requests to that version.
- **Post-deployment verification:** the operations team checks actual behavior, errors, latency, and key metrics to detect incidents early.

These steps form an interconnected chain. For example, a successfully built container image does not prove that the application has been deployed successfully: the image still has to be pulled to the target environment, run with valid configuration, pass health checks, and receive appropriate traffic.

## 2. Essential components in a deployment

A **deployment artifact** is the packaged output from the build process. An artifact should have a clear identifier so the team knows exactly which version is running and can redeploy the same version when needed. With containers, the identifier can be an image name with a version tag or digest. Using a mutable tag such as `latest` makes traceability and recovery less reliable.

**Configuration** describes how the application behaves in a specific environment. The same artifact can run in a testing environment and a production environment with different configurations, such as database addresses, queue names, log levels, or resource limits. Separating configuration from the artifact avoids having to create a separate build for each environment.

**Secrets** are sensitive information that must be protected, such as passwords, tokens, and access keys. They must be supplied from an appropriate secret management mechanism with restricted read permissions. Secrets should not be embedded directly into source code, images, or publicly stored configuration files.

The **target environment** is where the application will run. A system may have development, test, staging, and production environments. Each environment has different resources, access permissions, data, and criticality levels. The deployment process must clearly specify the destination to avoid pushing the wrong version or configuration into a system serving live users.

The **execution platform** provides the resources to run the application: operating system, servers, virtual machines, container runtime, orchestrator, or platform services. This platform determines how the application is started, monitored, scaled, and connected to other services.

**Health checks and traffic orchestration mechanisms** determine when a new version is eligible to receive requests. Health checks, readiness checks, load balancers, or routing mechanisms in an orchestration platform prevent traffic from reaching an unready version.

## 3. What problems does deployment solve?

### Reducing differences between environments

An application may work well on a developer's machine but fail in staging or production because library versions, environment variables, access permissions, or dependent services differ. If a team deploys through ad-hoc manual operations, these differences accumulate easily.

A standardized deployment process defines how artifacts are selected, configuration is loaded, and the application is started. As a result, the same artifact can move across multiple environments through consistent steps while configuration is supplied separately for each environment. This approach reduces the "works on my machine" problem and makes reproducing incidents easier.

### Making releases repeatable and traceable

During manual deployments, operators may skip a step, use the wrong file, or change configuration without recording it. Consequently, the team struggles to answer basic questions: which version is running, when was it deployed, by which process, and what changes accompanied it?

Controlled deployment ties each change to a specific artifact, environment, configuration, and execution history. This enables the team to redeploy a known version, compare two deployments, and investigate root causes when errors occur.

### Limiting service disruption and change risk

Replacing all running instances at once can make the service unresponsive while the application starts up. If the new version has a bug, all users can be affected. Deployment allows changes to be organized in stages with checks at each step.

Depending on system requirements, the team can use rolling deployment to replace groups of instances incrementally, blue-green deployment to switch traffic between two version environments, or canary deployment to test the new version with a small portion of traffic. These strategies differ in operation and trade-offs, but all aim to limit the blast radius of a change.

### Delivering the application to the right place and meeting operational readiness

An application needs resources, network access, dependent services, and configuration matching the target environment. A good deployment verifies those conditions before putting the version into service. Health checks and readiness checks help distinguish a process that has merely started from an application that is actually ready to handle requests.

### Supporting recovery when a deployment fails

A new version can cause startup failures, increase error rates, or push latency above thresholds. The deployment process must provide the signals to detect this condition and a prepared recovery plan. Depending on the situation, the team can roll back to the previous version or roll forward with a fix. Recovery capability is especially critical when software changes are accompanied by data changes.

## 4. How does a deployment typically unfold?

The exact process depends on the platform, but it can be divided into the following stages:

1. **Identify the version:** select an artifact that has been built and tested; record the version or digest to know the exact content being deployed.
2. **Verify preconditions:** confirm that the target environment, access permissions, resources, configuration, secrets, and dependent services are ready.
3. **Execute rollout:** install the new version according to the chosen strategy. The process needs to know whether all instances can be updated at once or must be replaced in groups.
4. **Startup and health checks:** confirm that the process is running, essential dependencies are reachable, and the application meets readiness criteria.
5. **Traffic orchestration:** allow the load balancer or routing system to send requests to the new version within the defined scope.
6. **Post-deployment verification:** check critical functionality and monitor logs, metrics, traces, or alerts to compare system state before and after the change.
7. **Complete or recover:** record the deployment outcome; if criteria are not met, halt the rollout and execute the prepared rollback or remediation plan.

Not every system needs a separate tool for each stage. An orchestration platform can handle rollout, health checks, and traffic orchestration automatically. Even so, the team still needs to understand the purpose of each stage to configure it properly and pinpoint where failures occur during an incident.

## 5. Example: deploying an ordering API

Suppose a team develops the `orders-api` service and prepares to release version `2.3.1` to production. The pipeline builds the container image `orders-api:2.3.1` after compiling and running tests. The image is stored in a registry, while the production configuration contains the database address, payment service name, and resource limits. Credentials are retrieved from the platform's secrets store.

When deployment begins, the system updates instances using a rolling strategy. New instances start up and undergo readiness checks. Instances that are not yet ready do not receive traffic. Once a group of instances passes checks, the load balancer can bring them into service while the remaining instances continue to be updated.

After rollout, the team tests a sample ordering flow and monitors error rates, latency, and service logs. If the error rate spikes abnormally, the team halts the rollout to investigate. If the cause lies in the application version and the previous version remains compatible with the current data, the team can shift traffic back to the previous version. If the deployment involved data structure changes, recovery must be evaluated separately because restoring the old image alone may not return the data to a compatible state.

This example shows that deployment success depends on the artifact, configuration, environment, application state, and traffic orchestration combined. An image update command is only one part of the process.

## 6. Distinguishing deployment from release

These two concepts often appear together but describe two different activities:

| Concept | Meaning | Example |
|---|---|---|
| Deployment | Putting a software version into a runtime environment or updating a running version | Deploying a new image of `orders-api` to production |
| Release | Allowing users or a group of users to use a feature or version | Enabling a new payment feature via a feature flag for 10% of users |

In a simple system, deployment and release may occur almost simultaneously. In systems using feature flags or deploying services independently, new code may already be deployed while the feature has not yet been released to users. Distinguishing these two concepts helps the team control the timing of technical changes separately from the timing of user-facing changes.

## 7. Signs of a reliable deployment process

A process can be considered reliable when the team can clearly answer the following questions:

- Which artifact is being deployed, and can that exact artifact be identified again?
- Where are configuration and secrets supplied from, and do they match the target environment?
- Are deployment steps repeatable, and are execution results recorded?
- Is the application confirmed ready before receiving traffic?
- Which health checks, logs, metrics, or traces does the team rely on to verify the outcome?
- When errors occur, does the team know how to halt the rollout and restore a compatible version or state?

These questions form the foundation for subsequent topics such as deployment models, artifacts, configuration and secrets, target environments, health checks, rollout strategies, CI/CD automation, and rollbacks. Understanding what problems deployment solves allows learners to evaluate a deployment process based on repeatability, risk control, and operational verification rather than merely whether the deploy command finished running.

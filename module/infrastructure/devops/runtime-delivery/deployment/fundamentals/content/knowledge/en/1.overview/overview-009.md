# Overview

## Boundaries with infrastructure management, CI/CD, and release management

Application deployment is the process of bringing a software version along with appropriate configuration into a target environment, transitioning the application into a state capable of serving users, and verifying results after release. This process encompasses selecting the artifact, attaching environment configuration and resources, executing the rollout, checking system health, orchestrating traffic, and verifying post-deployment metrics. When incidents occur, operations needs a safe rollback or roll-forward plan.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, deployment is treated as part of the software operations lifecycle. To understand its exact scope, deployment must be distinguished from three closely collaborating domains: infrastructure management, CI/CD, and release management. These domains may share tooling or be handled by the same team, yet they answer different questions.

### 1. What is application deployment responsible for?

Deployment focuses on putting a specific artifact into a specific environment and confirming that version operates properly. An artifact may be an application package, binary, container image, or another immutable release unit. A deployment typically handles the following:

- **Selecting the right artifact:** identifying a version that has been built and tested, preferring immutable version or digest references to avoid confusion across builds.
- **Attaching environment configuration:** supplying endpoints, configuration variables, secret references, and settings suited to the target environment. Secret values must come from an approved secret management mechanism, not embedded directly in artifacts or logs.
- **Applying the version:** updating workloads, services, or servers using an appropriate strategy, such as rolling, blue-green, or canary.
- **Orchestrating traffic:** bringing the new version into service only when initial conditions pass; traffic can be ramped up incrementally to limit blast radius.
- **Post-deployment verification:** checking process status, health checks, errors, latency, and relevant business metrics. A deployment command finishing successfully does not by itself prove the application works well.
- **Recovering when needed:** halting the rollout, shifting traffic back to the stable version, rolling back, or deploying a fix. If changes affect data, the recovery plan must account for schema and data compatibility.

Deployment consumes provisioned infrastructure, artifacts produced by the build process, and agreed release decisions. It may request resource changes or trigger pipelines, yet those interactions do not erase the responsibility boundaries among activities.

### 2. Distinguishing the four domains

| Domain | Primary question | Typical activities | Deliverable outcome |
|---|---|---|---|
| Infrastructure management | Which resources exist in the environment and how are they operated? | Provisioning compute, clusters, networking, DNS, load balancers, storage, access permissions, capacity, and application runtime platforms | Target environment ready, with sufficient capacity and proper operational policies |
| CI/CD | How is source code turned into tested artifacts and moved across environments? | Building, running tests, quality checks, packaging, storing artifacts, managing pipelines, and automating promotion steps | Traceable artifacts, test results, and a repeatable delivery workflow |
| Release management | Which changes reach users, at what time, and at what risk level? | Defining release scope, release schedule, dependencies, approvals, communication plans, release notes, and cross-team coordination | Clear release plan; stakeholders know the changes and release conditions |
| Application deployment | Which version is applied to which environment, and how is it rolled out and verified? | Selecting artifacts, applying configuration, executing rollout, orchestrating traffic, monitoring health, and performing rollback/roll-forward | Version running in the target environment with post-deployment verification evidence |

**Infrastructure management** governs the platform the application needs to run. For instance, an infrastructure team creates clusters, configures networking, provisions storage, and sets access policies. The deployment team uses those resources to run the application version. If a cluster lacks capacity or DNS is unconfigured, deployment may be blocked and require coordination with the infrastructure team.

**CI/CD** manages the automated flow from source code changes to artifacts and moving artifacts across verification gates or environments. Continuous Integration (CI) typically focuses on frequent code integration, builds, and testing. Continuous Delivery/Deployment (CD) extends that flow to prepare or automatically deliver changes to target environments. Because CD can directly invoke deployment tools, a single pipeline may carry out both CI/CD automation and deployment operations. The boundary lies in responsibility: the pipeline builds and orchestrates the automated flow; deployment applies the version to the environment, manages rollout, and verifies outcomes.

**Release management** coordinates changes from a product and organizational standpoint. A release may span multiple services, configuration updates, documentation updates, or enabling a feature. Release managers need visibility into scope, dependencies, timing, risk levels, and stakeholder communications. They do not necessarily execute workload update commands directly.

**Application deployment** is the technical step that makes a version present in the runtime environment. A version can be deployed ahead of time while remaining invisible to users; conversely, an already-deployed feature can be released to users by toggling a feature flag. Thus, "deployed" and "released to users" are not always synonymous.

### 3. Boundaries are responsibilities, not tool names or team names

In practice, a platform may use the same tool for infrastructure management, CI/CD, and application deployment. A DevOps or Platform Engineering team may also own multiple parts of the workflow. Scope should not be determined solely by tool names or org charts. Determine who is responsible for the inputs, decisions, and outcomes of each activity.

Examples:

- A pipeline builds a container image and pushes it to a registry: that is CI/CD.
- A configuration declares clusters, subnets, and disk capacity: that is infrastructure management.
- A plan defines which services release Friday evening, which teams coordinate, and what users are notified about: that is release management.
- A workflow updates a service image on a cluster, ramps traffic in stages, and halts rollout when error rates cross thresholds: that is deployment.

Tasks can run sequentially or invoke one another. For example, a CD pipeline invokes a deployment controller; the deployment controller reads configuration from a configuration management system and runs on infrastructure provided by a platform team. Technical integration does not merge their distinct responsibilities into one.

### 4. How the domains coordinate in a release

Suppose a development team needs to bring version `2.4.0` of the `orders-api` service to production:

1. **Infrastructure prepares the environment:** the cluster has sufficient capacity, network policies permit required connections, load balancers and DNS point to the right targets, and access permissions follow policy.
2. **CI/CD produces the artifact:** the pipeline checks out approved source code, runs builds and tests, and publishes container image `orders-api:2.4.0`. The pipeline records the image's immutable identifier along with check results so deployment can retrieve the exact artifact.
3. **Release management coordinates the change:** the release owner confirms service scope, dependencies with other components, deployment window, stop criteria, on-call responders, and communications for stakeholders.
4. **Deployment workflow applies the version:** the system updates configuration referencing the new image, initiates rollout per the chosen strategy, and ramps traffic only after checks meet criteria.
5. **Operations verifies outcomes:** monitors health checks, error rates, latency, and business metrics such as order creation success rate. If criteria fail, the team halts rollout and executes the prepared recovery plan.
6. **Close release activity:** outcomes, any incidents, and final state are logged so the release owner can update stakeholders.

The coordination flow can be illustrated as follows:

~~~mermaid
flowchart TD
    A["Infrastructure management<br/>Environment ready"] --> D["Deployment<br/>Apply artifact and configuration"]
    B["CI/CD<br/>Built and tested artifact"] --> D
    C["Release management<br/>Scope, schedule, and criteria"] --> D
    D --> E["Rollout and traffic orchestration"]
    E --> F["Health checks and operational metrics"]
    F --> G{"Criteria met?"}
    G -->|Yes| H["Confirm outcome and close release"]
    G -->|No| I["Halt rollout, rollback, or roll-forward"]
    I --> F
~~~

The diagram illustrates three input streams converging at deployment. Real sequencing may vary: infrastructure is often provisioned ahead of time, CI/CD may build artifacts days before release, and release plans may be finalized in parallel. What matters is that before rollout starts, the deployment team has an identifiable artifact, a qualifying environment, and agreed-upon criteria for handling outcomes.

### 5. Intersection points requiring alignment

Several decisions require participation from multiple domains:

- **Configuration and secrets:** infrastructure or platform teams provide storage, authorization, and access mechanisms; CI/CD may pass references through pipelines; the deployment process binds matching configuration to workloads. Secret values must remain protected across all steps.
- **Data schema changes:** development teams and data owners define compatibility; CI/CD may automate running migrations; deployment teams set rollout ordering and checks; release management coordinates dependencies and risk. For systems needing old and new versions running concurrently, design backward-compatible migrations—typically expanding first before removing old structures.
- **Rollout stop criteria:** engineering teams define measurable signals such as error rate, latency, or health checks; release owners incorporate those conditions into the release plan and coordinate decisions when incidents arise.
- **Rollback:** deployment executes technical operations; CI/CD may supply the pipeline or previous version's artifact; infrastructure assists if problems stem from resources or platform layers; release management coordinates communication and decisions on further release scope. Application rollback does not automatically reverse every data change.

To prevent responsibility gaps, every deployment should clearly establish: which artifact will be used, which environment and configuration are targeted, who approves or coordinates, who monitors post-rollout, which criteria require halting rollout, and who holds authority to trigger recovery.

### 6. How to classify which domain a task belongs to

When receiving a request, classify it by the core question it must solve:

- If the request creates or modifies servers, clusters, networking, storage, access permissions, or platform capacity, it belongs primarily to infrastructure management.
- If the request automates building, testing, packaging, storing artifacts, or moving artifacts through verification gates, it belongs primarily to CI/CD.
- If the request defines scope, schedule, risk level, approvals, or communications for a change, it belongs primarily to release management.
- If the request applies a version and configuration to an environment, controls rollout, traffic, health checks, or recovery, it belongs primarily to application deployment.

One request can span multiple domains. For example, "bring the new version to production before the sales campaign" needs release management to align timing, CI/CD to supply the artifact, infrastructure to ensure capacity, and deployment to execute a controlled rollout. In such cases, break the request into work items with clear outputs and owners, and agree on handoff points among them.

### 7. Common misconceptions

**Assuming deployment and release are the same thing.** An image may already run in production while its feature stays off behind a feature flag. Conversely, one release may require multiple deployments across regions or services. Clearly separate the technical state of a deployment from the state of exposing features to users.

**Assuming a CD pipeline solves every deployment problem.** A pipeline can run cleanly yet deploy the wrong artifact, unsuitable environment configuration, an under-provisioned cluster, or degrade post-rollout metrics. Automation enforces consistency; it does not replace defining criteria, observing the system, and handling exceptions.

**Assuming a successful deployment means a successful release.** A workload update command can return success while error rates climb or business flows break. Verify at both technical and business levels before confirming completion.

**Assuming rollback always restores the old system state.** Reverting an application version does not necessarily undo migrations, written data, or external side effects. Deployment plans must clarify upfront what can be rolled back, what requires a roll-forward, and how data is protected.

### Conclusion

Infrastructure management prepares the platform where applications run; CI/CD builds and delivers artifacts through automated workflows; release management coordinates change scope, timing, and communications; deployment applies versions to environments, orchestrates rollouts, and verifies outcomes. Understanding these boundaries helps teams supply the right inputs, execute clean handoffs, and handle incidents accountably across the entire application deployment lifecycle.

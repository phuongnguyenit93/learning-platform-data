# GitLab.com, GitLab Self-Managed, and Operational Responsibilities

GitLab provides an environment for source code management and software lifecycle automation. In a CI/CD workflow, the development team declares pipelines using `.gitlab-ci.yml`; GitLab receives changes, schedules jobs, and displays results; GitLab Runner executes build, test, packaging, or deployment commands.

GitLab.com and GitLab Self-Managed differ primarily in how the platform is delivered and operated. This choice determines who is responsible for the GitLab server, platform data, updates, backups, and operational capacity. It also affects how runners are organized and how they connect to target deployment systems. Regardless of the model chosen, the development team must still design pipelines, manage project access permissions, and protect credentials.

This lesson belongs to the module **Hands-on GitLab CI/CD Pipeline Design with `.gitlab-ci.yml`**, where learners progress from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Understanding responsibility boundaries helps teams design pipelines suited to the platform and safely govern artifacts, caches, secrets, merge requests, and release environments.

## 1. Two GitLab Delivery Models

### GitLab.com: SaaS Service Operated by GitLab

GitLab.com is the GitLab service delivered over the Internet. Organizations create namespaces, groups, and projects on a platform hosted and operated by GitLab. GitLab is responsible for operating the platform service, including application infrastructure and service maintenance activities under the service terms.

With this model, the organization does not have to install and maintain GitLab servers itself. Teams still need to manage user identities, permissions in groups and projects, repository policies, CI/CD configuration, environment variables, secrets, and runner usage. If the organization deploys its own GitLab Runners on its machines or inside a private network, the organization remains responsible for operating those runners.

GitLab.com can be used with GitLab-hosted runners or self-managed runners operated by the organization, depending on service capabilities and account configuration. When using GitLab-hosted runners, GitLab manages the corresponding execution infrastructure. When using self-managed runners, the organization manages the runner hosts, executors, versions, capacity scaling, and network access of those machines.

### GitLab Self-Managed: Platform Operated by the Organization

GitLab Self-Managed is a model where the organization installs and operates GitLab on infrastructure it controls. Infrastructure may reside in an on-premises data center or on a cloud platform. Thus, "self-managed" describes administrative responsibility for GitLab—it does not necessarily mean servers must sit in an office or be disconnected from the Internet.

The organization's operations team is responsible for deploying and maintaining the GitLab application and supporting components according to the chosen architecture. Work typically includes managing servers or clusters running GitLab, databases, storage, networking, certificates, backups, monitoring, version upgrades, security patching, capacity, and incident recovery plans. Exact scope depends on deployment architecture and support agreements.

The organization also manages groups, projects, users, access permissions, and CI/CD policies. GitLab Runner can be deployed separately from the GitLab server; the operations team must decide where runners run, how jobs are isolated, how permissions are granted, and how they connect to registries, artifact stores, or deployment environments.

### Similarities and Differences

| Aspect | GitLab.com | GitLab Self-Managed |
|---|---|---|
| Delivery model | SaaS service operated by GitLab | GitLab software deployed and operated by the organization |
| GitLab infrastructure | GitLab manages the service platform | The organization manages infrastructure and operational components per architecture |
| Platform updates | GitLab manages service update schedules and processes | The organization plans, tests, and performs upgrades |
| Platform backup and recovery | Per GitLab's mechanisms and service commitments | The organization designs, executes, and tests backup and recovery procedures |
| Project administration | The organization manages users, groups, projects, and permissions | The organization manages users, groups, projects, and permissions; plus instance administration |
| Runners | Can use GitLab-hosted runners or self-managed runners | The organization typically designs and operates runners suited to the instance |
| Customization and integration | Within service capabilities, settings, and limits | Deeper control over instance configuration and infrastructure connectivity |

Specific capabilities also depend on version, subscription tier, configuration, contracts, and organizational policies. One should not assume the two models always share identical features or limits simply because both use GitLab.

## 2. Division of Operational Responsibilities

Responsibilities can be analyzed across four layers: the GitLab platform, project configuration, the job execution environment, and data fed into the pipeline. Separating layers helps avoid missed tasks during incidents or when migrating deployment models.

### GitLab Platform

On GitLab.com, GitLab operates the platform service. The organization monitors service announcements, selects appropriate configurations, and manages how users utilize the platform. On Self-Managed, the organization must have operational owners for every component in the deployment scope: servers or clusters, databases, storage, networking, certificates, monitoring, backups, upgrades, and recovery.

If Self-Managed runs on cloud infrastructure, the cloud provider is responsible for the service layers covered by their contract. That does not automatically transfer responsibility for administering the GitLab application, data, configuration, access permissions, and recovery procedures to the cloud provider. Teams must clearly define boundaries between the infrastructure provider, the GitLab operations team, and the development team.

### Groups, Projects, and Access Permissions

In both models, the organization is responsible for designing group and project structures, assigning role-based permissions, reviewing membership, protecting branches, and configuring merge request rules. Instance administration in Self-Managed adds another layer of responsibility: administrators must manage global configuration, identity integration, instance policies, and permissions of administrative groups.

Access permissions should follow the principle of least privilege. Users should only have permissions needed for their tasks; runners should only receive permissions and secrets needed by jobs; deployment accounts should be restricted by environment and resource scope.

### Pipeline and CI/CD Configuration

The development team or project owners are responsible for the contents of `.gitlab-ci.yml`. They determine stages, jobs, dependencies, execution conditions, scripts, images, artifacts, caches, variables, and deployment environments. They must also review the impact of pipeline changes in merge requests, control the source of executed scripts, and maintain build reproducibility.

GitLab provides configuration parsing, scheduling, and result visualization mechanisms. These mechanisms do not replace the team's responsibility for pipeline design. A pipeline can be syntactically valid yet still have wrong job ordering, insufficient tests, excessively long artifact retention, or deployment to the wrong environment.

### Runners and Execution Environments

GitLab Runner is the component that picks up jobs from GitLab and executes them in a configured executor such as Shell, Docker, or Kubernetes. The runner is an execution environment separate from the GitLab service. Runner selection affects the operating system, available tools, network reachability, isolation level, and resources allocated to jobs.

Responsibilities depend on where the runner is operated:

- **GitLab-hosted runners:** GitLab manages the runner infrastructure belonging to that service. The project team remains responsible for selecting appropriate jobs, limiting data and secrets sent to jobs, and fixing errors caused by their own scripts or configuration.
- **Self-managed runners:** the organization is responsible for installing and updating GitLab Runner, securing execution hosts, managing executors, allocating CPU and memory, scaling runner counts, monitoring, troubleshooting, and controlling network connectivity.
- **Shared runners:** administrators must specify which projects are allowed to use them, which jobs can run on them, and how to prevent one project from accessing another project's resources.

Runners can execute code supplied by a repository or merge request. Therefore, runners must be isolated appropriately for the trust level of the code. Runners with production access or sensitive secrets should not be granted to pipelines from untrusted sources.

### Secrets, Artifacts, and Cache

In both models, the project team is responsible for deciding which secrets are used, which jobs are allowed to receive them, variable scopes, rotation timing, and revocation procedures if leaked. The platform may provide variable storage and protection mechanisms, but cannot independently judge whether a secret is granted too broadly or printed to logs by a script.

Teams must also determine which artifacts need to be saved, retention periods, who can download them, and whether artifacts contain sensitive data. Cache primarily serves acceleration and can be regenerated; cache should not be used to store data requiring long-term preservation. On Self-Managed, the operations team must also manage storage capacity and availability for artifacts, caches, and backups according to architecture. On GitLab.com, underlying platform storage is operated by GitLab under service policy, while the configuration and content uploaded by projects remain the organization's responsibility.

## 3. How Do Responsibilities Change by Runner?

The GitLab delivery model and runner model are two related but independent decisions. An organization using GitLab.com can still operate its own runners to reach a private network. An organization using Self-Managed can also deploy runners on separate machines with independently managed lifecycles and permissions.

| Platform | Runner | GitLab Platform Operator | Runner Environment Operator |
|---|---|---|---|
| GitLab.com | GitLab-hosted runner | GitLab | GitLab |
| GitLab.com | Self-managed runner | GitLab | Organization |
| Self-Managed | Organization-deployed runner | Organization | Organization |

For example, a team hosts source code on GitLab.com but needs to deploy to a server reachable only through a private network. GitLab-hosted runners may lack a network route to that server. The team can deploy a runner inside the private network, register it with the appropriate project or group, and restrict which jobs are permitted to use that runner. In that case, GitLab remains a service operated by GitLab, while the runner host and private network connectivity are managed by the organization.

With Self-Managed, operations teams may place GitLab and runners in different network zones. Connection flows, DNS, certificates, firewalls, registries, artifact stores, and deployment targets must be defined. Network access should not be opened more broadly than jobs require.

## 4. Where Does `.gitlab-ci.yml` Sit in the Responsibility Boundary?

The `.gitlab-ci.yml` file describes the work to execute upon events such as a push or merge request update. GitLab reads the configuration, creates the pipeline, and schedules jobs. An eligible runner picks up the job, prepares the execution environment, runs scripts, and returns status, logs, and artifacts to GitLab.

The following example requires the build job to run on a runner tagged `linux-docker`:

```yaml
stages:
  - build

build_application:
  stage: build
  tags:
    - linux-docker
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 7 days
```

In this example, the project team is responsible for the stage, script, runner tag, and artifact retention policy. The `linux-docker` tag only helps the job select a matching runner; declaring a tag does not automatically provision a runner host, install Docker, or grant access to deployment environments. The runner operations team must ensure a matching runner exists, is active, and is authorized to pick up that job.

The flow of responsibilities can be visualized as follows:

```mermaid
flowchart TD
    A[Push or merge request update] --> B[GitLab reads .gitlab-ci.yml]
    B --> C[GitLab creates pipeline and schedules jobs]
    C --> D[Eligible runner picks up job]
    D --> E[Runner executes script]
    E --> F[Return logs, status, and artifacts]
    F --> G[GitLab displays results]
    H[Project team manages YAML, permissions, and secrets] -.-> B
    I[Operations team manages GitLab platform] -.-> B
    J[Runner operations team manages hosts and executors] -.-> D
```

When a pipeline fails, identify the failing layer before routing remediation. Syntax errors or script logic errors typically belong to the pipeline-owning team. A job unable to find a runner may involve tags, runner status, or usage permissions. A runner running out of disk, losing connectivity, or experiencing executor failures falls under runner operations. GitLab Self-Managed becoming unreachable due to database or storage failures falls under platform operations. On GitLab.com, check service status and incident reports published by GitLab while also inspecting your project configuration.

## 5. Choosing a Model Based on Operational Needs

GitLab.com fits organizations that want a managed GitLab service and do not want to maintain the entire platform themselves. Teams can focus more on repositories, pipelines, and release processes. Even so, data policies, identity integration, service limits, network requirements, and how runners access internal systems must be evaluated.

GitLab Self-Managed fits organizations that need deeper control over deployment location, instance configuration, network connectivity, or upgrade schedules, and possess platform operations capability. In return, the organization must invest personnel and processes in maintenance, monitoring, backups, recovery, security, and capacity planning.

Before deciding, teams should clarify the following questions:

1. Where are repository data, artifacts, logs, and metadata allowed to reside? Are there data residency or retention requirements?
2. Which internal systems does the organization need to connect to? How must runners reach private networks, registries, or production environments?
3. Who is responsible for on-call operations, upgrades, patching, backups, and recovery? Are there specific Recovery Time Objective (RTO) and Recovery Point Objective (RPO) targets?
4. What level of identity integration, key management, auditing, or instance configuration is required?
5. Is there sufficient capability to isolate runners, manage secrets, and handle pipelines from untrusted branches or code sources?
6. Which total cost fits better when factoring in service fees, infrastructure, operational staffing, support, and downtime?

No model automatically guarantees a secure pipeline. Outcomes depend on how the organization delegates permissions, isolates runners, manages secrets, controls changes, and operates the release process.

## 6. Practical Examples

### Scenario A: Small Team Using GitLab.com and GitLab-Hosted Runners

A team developing a web application hosts its repository on GitLab.com. Pipelines run tests and builds on GitLab-hosted runners and then store artifacts for the release step.

- GitLab operates the GitLab service and the service's runner infrastructure.
- The project team writes `.gitlab-ci.yml`, maintains test and build scripts, and reviews pipeline changes in merge requests.
- The team manages members, project permissions, CI/CD variables, and artifact contents.
- The team checks usage quotas, storage policies, and runner connectivity to target services.

The team reduces server and runner administration overhead, yet remains responsible for the configuration, source code, and data processed by the pipeline.

### Scenario B: GitLab.com Combined with Runners in a Private Network

An organization uses GitLab.com to manage repositories, but the staging environment only allows connections from a private network. The organization deploys runners inside that network and attaches them to the required project scope.

GitLab continues operating the SaaS platform. The organization's infrastructure team manages the runner hosts, runner updates, executors, firewalls, monitoring, and staging reachability. The project team attaches appropriate tags to jobs, restricts deployment variables, and only permits trusted pipelines to use runners with staging access. If a runner can reach production, that access must be protected more strictly and separated from routine test jobs.

### Scenario C: Self-Managed in Enterprise Infrastructure

An enterprise deploys GitLab Self-Managed on its own private cloud infrastructure. The platform team manages the instance, database, storage, certificates, backups, monitoring, and upgrades. The CI/CD team operates runners in network zones corresponding to building, testing, and deploying. Development teams manage `.gitlab-ci.yml`, script quality, artifacts, and secrets at the project level under shared policies.

The enterprise must periodically test backup restoration, upgrade compatibility, storage capacity, administrative privilege separation, and isolation between runners. Having successful backups alone is not sufficient; recovery procedures must be tested to confirm that data and services can resume operation.

## 7. Common Misconceptions

- **"Using GitLab.com means no operations are needed."** The organization still manages users, permissions, pipelines, self-managed runners, secrets, artifacts, and release workflows.
- **"Self-Managed only needs GitLab installed once."** The platform requires ongoing updates, monitoring, backups, recovery testing, security patching, and scaling under load.
- **"GitLab Runner is the GitLab server itself."** GitLab orchestrates pipelines; Runner executes jobs. Both components can run on separate infrastructure with different operational owners.
- **"Adding a tag to YAML creates a runner."** Tags are only criteria for selecting a runner. An eligible runner must be installed, registered, configured, and authorized beforehand.
- **"Runners can access every system if the pipeline needs it."** Network permissions and credential access must be granted according to the minimum needs of each job and environment.
- **"Artifacts and cache can replace backups."** Artifacts store pipeline outputs; cache accelerates runs. Neither replaces platform backup and recovery strategies.

## 8. Conclusion

GitLab.com shifts SaaS platform operations to GitLab; GitLab Self-Managed places most instance operational responsibilities on the organization. In both models, the organization remains responsible for project governance, pipeline design, secret protection, and controlling how code is executed. Runners introduce another critical boundary: whoever owns the execution host must secure, update, monitor, and control permissions for that environment.

When designing a GitLab CI/CD workflow, clearly identify the owners of the platform, projects, runners, secrets, artifacts, and release environments. Clear responsibility boundaries help teams pick the right runners, troubleshoot incidents quickly, and automate software delivery safely.

# Limits of IaC: Declarable Does Not Mean Operating Correctly

Infrastructure as Code (IaC) allows infrastructure to be described in source code, placed under version control, and recreated through a verifiable process. As a result, operations teams reduce manual work, catch changes earlier, and keep environments more consistent.

However, a valid configuration only indicates that the IaC tool can parse and translate the specification into operations against the infrastructure platform. It does not prove that the specification matches business needs, that resources are ready, that the application works properly, or that the system meets security requirements. This is a core limitation to understand when learning IaC fundamentals in module DEVOPS_IAC_FUNDAMENTALS: being able to describe desired state is the starting point of operations, not proof of operational completion.

This article belongs to the **Overview** chapter and focuses on distinguishing what IaC can control from what still requires design, testing, observability, and operational handling.

## 1. IaC Controls Declared State, Not Full System Behavior

An IaC workflow typically begins with source code describing desired resources and attributes. The tool reads the configuration, builds dependency relationships, compares known state against the platform via providers or APIs, and proposes and executes changes.

The basic flow can be visualized as follows:

~~~mermaid
flowchart LR
    A["IaC Source Code"] --> B["Validation and Planning"]
    B --> C["Provider calls API"]
    C --> D["Actual Infrastructure"]
    D --> E["Runtime Testing and Observability"]
    D -. "Out-of-band changes" .-> F["Configuration Drift"]
    F --> G["Reconcile and Handle"]
    G --> A
~~~

Source code is where the team declares intent. Providers translate that intent into concrete requests against cloud services, virtualization platforms, or target systems. The platform receives requests and creates or updates resources. Only afterward do the application and its dependencies actually run on top of that infrastructure.

These stages answer different questions:

- **Is the configuration valid?** Do syntax, data types, and attributes conform to the language and provider?
- **What are the proposed changes?** Does the plan create, modify, replace, or delete any resources?
- **Can the API execute the request?** Does the account have permissions, sufficient quota, and will the target service accept the operation?
- **Is the system operating properly?** Can the application connect, handle expected load, protect data, and meet service objectives?

Configuration validation and planning primarily address the first two questions. Applying configurations provides evidence of operations accepted by the platform. The final question requires additional system-level testing and observability.

## 2. What IaC Does Well and What It Does Not Automatically Guarantee

IaC creates a single source of description that can be reviewed, compared, and reused. When tool, provider, module, and input versions are controlled, teams can reproduce environments more consistently. Dependency graphs help order resource creation and updates. State helps the tool associate declarations in code with actual managed resources. Change plans let reviewers see proposed impacts before applying.

Those capabilities have defined boundaries:

| Capability | What IaC Supports | What Still Needs Verification |
|---|---|---|
| Configuration description | Stores desired state in source code | Whether the desired state fits business and architectural requirements |
| Validation and planning | Catches configuration errors recognized by tool or provider; previews expected changes | All risks, cascading effects, and real-world behavior |
| Dependency management | Orders operations based on declared or inferred dependencies | Whether services are ready, data is synced, or permissions have taken effect |
| State management | Tracks mapping between configuration and tool-managed resources | All out-of-band changes, runtime state, and unmanaged resources |
| Applying configuration | Sends create, update, or delete operations to the platform | Whether the application works properly and meets SLOs |
| Code reuse | Standardizes how environments are created | Whether environments match in data, load, access permissions, and external services |

Accordingly, do not conflate these states:

1. **Valid code:** the tool can parse the configuration.
2. **Reasonable plan:** the proposed set of changes aligns with author and reviewer intent.
3. **Successful apply:** operations executed according to what the tool reported.
4. **Satisfactory operation:** the system passes functional, security, performance, and reliability checks under real usage conditions.

Each state represents a separate level of evidence. You cannot infer the fourth state solely from the first or third.

## 3. Why a Syntactically Valid Configuration Can Still Produce Wrong Infrastructure

### 3.1. Accurately Declaring an Inaccurate Intent

IaC cannot judge whether business intent makes sense. If an author declares the wrong deployment region, network range, machine size, storage policy, or access permission, the tool can faithfully create exactly what was requested.

For example, a team wants to create a private storage bucket for release artifacts. Source code may be valid and resource creation may succeed, yet if the access policy permits public data access, the security outcome is still wrong. Similarly, a network configuration may deploy cleanly yet select an address range overlapping a remote connected network, preventing systems from communicating.

Before writing code, define acceptance criteria: who may access, where data is stored, which components must connect, and what availability and performance levels are expected. These criteria must translate into executable checks, such as policy checks, connectivity tests, or post-deployment configuration queries.

### 3.2. A Dependency Graph Does Not Equal Readiness

Declaring references between resources helps the tool determine creation order. For instance, a server needs a subnet ID, so the tool creates the subnet before the server. Yet a resource having been created does not prove the service inside it is ready.

A database may be provisioned while still initializing. A DNS record may be created while not yet propagated everywhere. Access permissions may be updated while not yet active across all components. An application starting immediately after underlying resources are created can hit transient or persistent failures.

Attributes like `depends_on` in tools supporting explicit dependency declarations can enforce operation order, but cannot replace health checks or readiness checks. To bridge this gap, deployment workflows need wait steps based on readiness signals, bounded retries, and post-apply connectivity or functional tests.

### 3.3. Providers and APIs Have Their Own Limits

IaC relies on providers to translate configuration models into platform operations. A provider might lack support for an attribute, model it differently from the management console, or fail to read every change from a resource. The target platform may also enforce quotas, rate limits, regional rules, processing delays, or eventual consistency behavior.

Therefore, the same configuration can yield different outcomes when provider versions change or when the platform updates API behavior. Pinning tool and provider versions, reviewing release notes, checking compatibility documentation, and testing upgrades in isolated environments help mitigate this risk.

### 3.4. State Is Not a Complete Mirror of Reality

State stores information the tool needs to manage declared resources, including resource mappings and attributes tracked by the provider. It supports reconciliation, but is not an exhaustive log of all activity or all runtime system state.

An administrator may modify a resource directly in the platform console. Another automated system may also update configurations. Such out-of-band changes create **configuration drift**—actual state differs from what IaC code describes.

During the next refresh or planning run, the tool may detect part of the drift if the provider reads the relevant attributes. However, changes unobserved by the provider, resources not yet imported into state, or runtime-only behavior may not appear in plans. Periodic drift checks, restricting manual modification permissions, and clear procedures for bringing existing resources under management are essential.

When drift is found, the team must determine which source is authoritative before re-applying configurations. If a manual change was intentional, update source code and review the plan. If unintended, assess impact before restoring state. Blindly applying can overwrite a necessary fix or cause disruption.

### 3.5. A Single Apply Is Not an Atomic Transaction

Deploying multiple resources typically involves many separate API calls. If one operation fails mid-run, preceding operations may have completed while subsequent ones have not. Never assume all changes automatically roll back like a database transaction.

After an error, inspect the output and current state, generate a new plan to understand which resources were created or updated, and decide whether to continue, adjust configuration, or recover. Controlled re-runs are usually safer than deleting resources by guesswork. For changes risking data loss, maintain backups, recovery plans, and pre-checks for replacement or deletion operations.

### 3.6. Changing Inputs Can Break Reproducibility

Identical source code does not guarantee identical outcomes if inputs differ. Examples include fetching the latest image version, querying time-varying data, using non-deterministic resource names, or depending on an external service. These values can change between two runs.

To improve reproducibility, pin provider and module versions, pin image or artifact versions, manage input variables per environment, record sources and versions of referenced data, and avoid unnecessary reliance on `latest` tags. For dynamic inputs that cannot be eliminated, document them and test impacts before deployment.

## 4. State, Secrets, and Access Control Also Have Operational Limits

State can contain resource names, addresses, connection settings, and even sensitive values depending on the tool and provider. Marking an attribute as sensitive usually only restricts console output display; never assume the value is encrypted or stripped from state, plan files, logs, or backups.

Managing state is therefore part of infrastructure security:

- Use a suitable remote backend with encryption at rest and in transit enabled when supported by the platform.
- Restrict state read and write permissions following least-privilege principles.
- Enable state locking to prevent concurrent processes from overwriting managed state.
- Protect backups and plan files; define retention periods and access controls.
- Never place secrets directly in source code, logs, or command-line arguments prone to recording.
- Prefer secret managers and short-lived identities; rotate credentials as needed.

Splitting state by environment or management scope can reduce blast radius from an erroneous operation, yet boundaries must reflect real ownership and dependencies. Splitting too finely adds coordination complexity; lumping too much together allows one change to affect unrelated components.

Similarly, permissions used by an IaC pipeline can be broad because it must create and update many resource types. If credentials leak or a pipeline executes untrusted code, an attacker can use those same privileges to alter infrastructure. Separate identities by environment and role, restrict write access, protect branches and approval workflows, and log activity for auditing.

## 5. Turning Limitations into Control Layers in the Workflow

No single check proves infrastructure operates correctly. A safe IaC workflow combines multiple layers of evidence, from source code to the running system.

| Stage | Controls to Have | Question to Answer |
|---|---|---|
| Pre-plan | Format, validate, lint, version and dependency checks | Is code valid, consistent, and using pinned versions? |
| Plan review | Change review, policy as code, destructive/replacement operation checks | Are any resources unexpectedly opened, replaced, deleted, or modified? |
| Pre-apply | Input checks, secrets, pipeline permissions, and target environment | Does the pipeline have the right identity, scope, and least privilege? |
| During apply | State locking, logging, concurrency control, and partial-failure handling | Are operations executed with control and traceability? |
| Post-apply | Smoke tests, integration tests, health checks, and live policy checks | Are resources ready, does the application work, and do configs meet requirements? |
| Operations | Monitoring, alerting, drift detection, backups, and recovery drills | Are discrepancies or incidents detected and handled promptly? |

In CI/CD, a deployment flow might proceed as follows:

1. On pull request, the pipeline checks formatting, syntax, versions, and basic security rules.
2. The pipeline generates a change plan and stores the output for responsible reviewers.
3. Sensitive or potentially disruptive changes pass through policy checks and appropriate approval gates.
4. Once approved, the pipeline applies the plan in a protected environment using a least-privilege identity and state locking.
5. After applying, the pipeline runs health checks and integration tests. If checks fail, the workflow raises alerts and transitions to defined recovery runbooks.

A plan can become stale if infrastructure state or inputs change after review. Follow the tool's mechanisms to detect stale plans and regenerate plans when needed. Approving one plan does not mean every previously generated plan remains safe to apply.

## 6. Example: Server Creation Succeeds Yet Service Remains Unreachable

Suppose a team uses IaC to create an application server inside a private network. The plan shows a subnet, routing rules, and server will be created. The apply command finishes cleanly, yet users cannot reach the application.

This outcome does not necessarily mean IaC failed. The tool may have created the declared resources accurately while another operational requirement remained unmet:

- The application process did not start or crashed reading configuration.
- The service port was not opened in the server's host firewall.
- Network-layer security rules do not allow the right traffic source.
- DNS points to an old address or has not updated yet.
- The server lacks permission to access secrets or data services.
- Load balancer health checks are failing, so traffic is not routed to the server.

To find the root cause, inspect layer by layer: verify resources and network addresses; trace paths and access rules; verify processes and listening ports; inspect application logs; test connectivity to dependencies; and finally check health checks from the perspective of the traffic-receiving component. Feed test findings back into configuration updates, automated readiness steps, or pipeline smoke tests.

This example shows that IaC provides a reproducible, testable foundation, while service correctness must be proven at the application layer and during runtime operation.

## 7. Questions to Ask Before Considering an IaC Change Complete

Before wrapping up a deployment, teams can use these questions to check evidence completeness:

- Does source code accurately capture networking, permission, data, availability, and cost requirements?
- Are tool, provider, module, and artifact versions controlled?
- Does the plan explain all create, update, replace, and delete actions?
- Do dependencies include necessary readiness conditions?
- How is state stored, locked, backed up, and access-controlled?
- Could secrets appear in state, plans, logs, or backups?
- What process detects and handles out-of-band changes?
- If apply fails midway, does the team know how to assess state and proceed safely?
- Do post-deployment tests prove connectivity, functionality, security, and service health?
- Are monitoring signals and recovery plans in place for incidents?

If questions relevant to the change scope remain unanswered, "apply succeeded" is merely a technical milestone. The team must add controls or clearly document unverified areas before declaring the service ready.

## Conclusion

IaC helps describe, review, and reproduce infrastructure state more consistently. Yet tools operate only within the resource models, providers, state, and APIs they integrate with. Flawed intent can still be deployed accurately; resource creation order does not guarantee service readiness; state does not cover every activity; and a single apply does not prove the application operates properly.

Therefore, pair IaC with dependency management, state and secret controls, plan reviews, policy as code, post-deployment testing, monitoring, and recovery workflows. Only when these control layers work together does IaC code become a trustworthy part of infrastructure operations.

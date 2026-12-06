# Run-Based Execution Model vs. Continuous Controller Model

Infrastructure as Code (IaC) tools can manage infrastructure in different operational ways. Some tools wait for an operator or pipeline to trigger an execution, compute changes, and apply them after review. Other systems maintain a continuous controller: they continuously observe resources and adjust them automatically when actual state diverges from desired state.

These two models are commonly called **run-based execution** and **continuous controller**. Both can use declarative configurations, yet they differ in when they run, how they handle drift, approval mechanisms, how they repeat, and scope of responsibility. Understanding the difference helps a team choose the right tool, avoid multiple systems overwriting the same attribute, and design safe IaC workflows.

## 1. What Is the Run-Based Execution Model?

In the run-based execution model, the tool only starts an infrastructure management cycle when triggered by an initiator. That initiator can be an operations engineer, a terminal command, a CI/CD pipeline, a scheduled job, or a configured event.

A common cycle includes:

1. Reading configuration code and input values.
2. Reading the state managed by the tool.
3. Querying the target platform to refresh resource information within the tool's supported scope.
4. Comparing observed state with desired state.
5. Generating a change plan.
6. Reviewing, approving, and applying the plan.
7. Verifying results and saving the new state.

A typical example is a Terraform workflow. An engineer updates code and runs plan to see which resources the tool expects to create, update, replace, or delete. After inspecting the diff and plan, an authorized engineer or pipeline runs apply to execute the changes.

~~~mermaid
flowchart TD
    A["IaC code or input change"] --> B["Operator / pipeline initiates run"]
    B --> C["Read configuration and state"]
    C --> D["Observe resources on platform"]
    D --> E["Compute plan"]
    E --> F{"Review and approve"}
    F -- "Reject / revise" --> A
    F -- "Approve" --> G["Apply changes"]
    G --> H["Verify results and update state"]
    H --> I["End of run"]
~~~

Once the run ends, the tool usually does not continue constantly monitoring and fixing out-of-band changes. A new run must be started by another action, such as a new commit, a scheduled drift check, or an operational request.

This does not mean the run-based model must always be started manually. A pipeline can trigger automatically on commit, a schedule can run daily, and an IaC management platform can detect drift on a schedule. The defining trait is that each cycle is an execution with a clear start and end.

## 2. What Is the Continuous Controller Model?

A continuous controller is a long-running component that repeatedly observes the system and adjusts resources to bring actual state closer to desired state. It typically runs inside a control plane or background process.

A typical controller executes a loop:

1. Read the desired state from a defined source.
2. Observe the current state of resources.
3. Compare the two states.
4. Determine the necessary action.
5. Execute one or more operations.
6. Wait for the next event or interval, then repeat.

In Kubernetes, a Deployment declares the desired number of Pods. The controller watches the existing Pods and their condition. If a Pod is deleted or fails, the controller recognizes that the state no longer matches and creates a replacement Pod. When the new Pod is ready, actual state moves closer to the declared goal.

~~~mermaid
flowchart TD
    A["Desired state in API / config source"] --> B["Controller reads target"]
    C["Observe current state"] --> D["Compare and detect divergence"]
    B --> D
    D --> E{"Target reached?"}
    E -- "Yes" --> F["Wait for next event / sync interval"]
    E -- "No" --> G["Perform adjustment"]
    G --> H["Platform processes change"]
    H --> C
    F --> B
~~~

A controller can be woken up by events, such as an object changing, a Pod disappearing, or a dependent resource updating. Many controllers also have periodic resync mechanisms to catch changes not fully reflected by events.

Controllers typically operate on a **reconcile** principle: each short iteration of the loop tries to move an object toward the desired state. If an action fails, the controller can record the error, wait a backoff period, and retry. As a result, desired state is typically maintained across multiple reconciliation passes rather than a single apply.

## 3. Comparing the Two Models

| Criterion | Run-Based Execution | Continuous Controller |
|---|---|---|
| When it runs | When triggered by an operator, pipeline, schedule, or event | Long-running, reacting to events and/or periodic sync |
| Lifecycle | Each run has a clear start and end | Loops continuously for as long as the controller runs |
| Drift detection | When a run or drift check executes | Through observation and reconcile loops |
| Change execution | Typically via plan then apply | Controller adjusts automatically within granted permissions |
| Pre-change review | Usually easy to insert a separate review/approval step | Usually relies on policies, permissions, and configured change controls |
| Responsiveness | Depends on run frequency | Can react quickly after detecting a change |
| Common scope | Provisioning networks, VMs, databases, cloud foundations | Maintaining workloads, replicas, rollouts, and controller-owned resources |
| Notable risks | Stale plans, concurrent changes, partial apply | Continuous retries, oscillation, multiple controllers fighting for control |
| How to inspect | Inspect plan, apply output, and subsequent runs | Inspect object status, events, logs, and reconcile results |

The table above describes common tendencies. A run-based tool can be highly automated; a continuous controller can also be constrained by policies, approvals, or maintenance windows. Evaluate a tool's actual mechanics rather than relying only on its label.

## 4. Both Models Can Use Declarative Configuration

Distinguish **how configuration is described** from **how configuration is executed**.

- Declarative describes the desired outcome or state. The tool decides which operations to run to reach that outcome.
- Imperative describes a specific sequence of operations and their execution order.
- Run-based and continuous controller describe when and how the adjustment process is triggered and repeated.

Therefore, a run-based tool can still use declarative configuration. Terraform is an example: authors declare resources and attributes, and the tool computes a plan during a run.

A continuous controller also commonly uses declarative configuration. A Kubernetes Deployment declares replica count, image, and rollout strategy; the controller decides when to create or replace Pods.

Do not equate run-based with imperative or continuous with declarative. They are two separate classification axes.

## 5. Who Triggers, Who Decides, and Who Executes?

The run-based model typically has easily recognizable responsibility boundaries:

- Code authors define the desired state.
- Operators or pipelines trigger an execution.
- The IaC tool computes the plan.
- Authorized reviewers inspect and approve the impact.
- Providers call platform APIs to execute changes.
- State records the relationship between configuration and managed resources.

In the continuous controller model, responsibilities are distributed differently:

- Operators or pipelines update the desired state.
- The API server or config source stores the target.
- The controller observes the target and actual state.
- The controller decides reconciliation actions according to its logic.
- The platform executes create, update, or delete operations.
- Status, events, and logs reflect control outcomes.

Crucially, a controller should only have permissions to manage its assigned scope of resources and attributes. If a controller has overly broad write permissions, a bug in reconciliation logic can cause continuous changes or impact many resources.

## 6. Approval and Change Control

A common strength of the run-based model is cleanly separating **computation** from **execution**. The plan is generated first, saved, and attached to a pull request or pipeline artifact for responsible reviewers to inspect.

Reviewers can catch:

- Production resources about to be deleted or replaced.
- Network rules widening access sources.
- Databases changing storage or backup properties.
- A small code change causing many dependent resources to update.
- Cost or quota increases caused by creating parallel resources.

Only after approval does the pipeline execute apply using the appropriate identity and permissions.

Continuous controllers typically must self-adjust at runtime, so human approval cannot be required for every reconciliation pass. Instead, teams enforce controls upfront by:

- Reviewing changes to manifests, policies, or source configurations.
- Scoping controller permissions by namespace, resource type, or API.
- Using admission policies to reject invalid configurations.
- Setting limits on resources, replicas, network scope, and allowed actions.
- Monitoring events, logs, metrics, and alerts.
- Designing dedicated maintenance windows or workflows for high-risk changes.

For example, a controller may automatically replace a failed Pod, while cluster-level network policy changes or database version upgrades may require a separate approval workflow. Control rigor should match the impact of the action.

## 7. Drift and How Each Model Reacts

Drift is the difference between accepted state and actual state. How drift is detected and handled depends on the operational model.

### In the Run-Based Model

Suppose IaC code declares a rule allowing only HTTPS from a load balancer. An operator edits the rule directly in the cloud console to open another access source.

The next plan run can detect the difference between configuration and actual resources. The operator reviews whether the change is valid, updates the code if it represents a new decision, or runs apply to restore the approved configuration.

Without periodic runs or drift checks, divergence can persist for a long time.

### In the Continuous Controller Model

Suppose someone directly changes a Deployment's replica count from three to one. The controller keeps observing actual Pods and comparing against desired replicas. It can create additional Pods to bring the count back to three.

This self-healing ability is useful when resources fail or change unintentionally. However, if the manual change was an intentional emergency mitigation, the controller might revert it before the operations team finishes handling the incident.

Therefore, not all drift should be corrected automatically. Define which changes are allowed, who owns each attribute, and how to pause or update desired state during emergencies.

## 8. Retries, Partial Failures, and Intermediate States

An IaC run might succeed in creating a network and subnet yet fail to create a server due to quota exhaustion. The result is infrastructure left in an intermediate state. Operators must inspect state and actual state, resolve the root cause, and recompute the plan before continuing.

Continuous controllers can also encounter errors. For instance, a controller requests creating a Pod, but the scheduler cannot find a node with enough resources. The controller may keep retrying or wait for resource events. Meanwhile, desired state remains three replicas while actual state has only two ready Pods.

Both models require controlled error handling:

- Distinguish transient errors from configuration or permission errors.
- Limit retries and use backoff to avoid generating continuous load.
- Record clear enough logs and statuses for operators to diagnose issues.
- Avoid repeating side effects such as creating duplicate resources or sending transactions multiple times.
- Verify results after recovery.
- Provide intervention mechanisms when the system cannot converge on its own.

A continuous controller does not mean guaranteed success or automatic recovery from every error. It only keeps trying within its logic and granted permissions.

## 9. Example: Provisioning Infrastructure and Maintaining a Web Application

An organization deploys a web application in the cloud and runs workloads in Kubernetes. Responsibilities can be divided as follows:

**Cloud infrastructure layer:** networks, subnets, firewalls, clusters, databases, and access permissions are managed with run-based IaC. When the team changes network configs or upgrades the cluster, the pipeline generates a plan for review before applying.

**Workload layer:** Deployments, Services, rollout configs, and replica counts are declared in Kubernetes. Continuous controllers monitor Pods and maintain counts, replace failed Pods, and orchestrate rollouts when images change.

Overall flow:

~~~mermaid
flowchart TD
    A["IaC code for cloud infrastructure"] --> B["Pipeline generates plan"]
    B --> C["Review and approval"]
    C --> D["Apply: network, cluster, database, permissions"]
    D --> E["Cluster ready"]
    F["Workload manifests"] --> G["API server stores desired state"]
    G --> H["Controller continuously reconciles"]
    H --> I["Pods, Services, and rollouts"]
    I --> J["Health checks and observability"]
    J --> H
~~~

For example, when the team needs to release a new application version:

1. The pipeline builds and tests the container image, then attaches an immutable tag or digest.
2. Manifests are updated to reference the new image.
3. Changes are reviewed in a pull request.
4. The pipeline updates the Deployment's desired state.
5. The Deployment controller creates Pods with the new version and orchestrates the rollout.
6. Readiness probes and health signals determine whether Pods are ready to receive traffic.
7. If a Pod fails, the controller continues reconciling according to declared policies.
8. The team monitors metrics, logs, and error rates to confirm the release.

In this workflow, run-based IaC manages foundational infrastructure; continuous controllers manage workload state. Separating them gives each layer clear ownership.

## 10. Avoiding Multiple Tools Controlling the Same Attribute

One of the biggest risks when combining the two models is multiple controllers writing to the same attribute.

For example:

- Terraform declares a Deployment's replica count as three.
- The Kubernetes controller manages replicas based on the Deployment configuration.
- A Horizontal Pod Autoscaler (HPA) adjusts the replica count based on load.

If Terraform continuously reapplies a fixed replica value while the HPA needs to adjust the count, the two mechanisms can overwrite each other. The system will oscillate, or one controller will be prevented from achieving its goal.

The proper design is to establish ownership boundaries. If the HPA manages runtime replica counts, IaC should manage the HPA configuration, min/max bounds, and related parameters. An ignore mechanism or exclusion for controller-owned fields can be used if the tool supports it and the team understands the consequences.

Practical rules:

1. Identify which tool manages each attribute.
2. Designate a single source of truth for every writable attribute.
3. Clearly define fields generated by the platform or controlled by specialized controllers.
4. Inspect diffs and logs to detect repeated overwrites.
5. When transferring ownership, execute a planned handoff to avoid periods where both sides or neither side manages the field.

## 11. Choosing a Model by Type of Work

The run-based model is typically suitable when:

- Infrastructure changes require review and approval before execution.
- Resources have long lifecycles such as networks, databases, clusters, or cloud permissions.
- The team needs an explicit, storable, traceable change plan.
- Sub-second reaction speed is not the primary requirement.
- Changes must coordinate with maintenance windows or governance processes.

The continuous controller model is typically suitable when:

- State must be actively maintained at runtime.
- Resources can frequently fail, be deleted, or change.
- The system needs to automatically replace instances or maintain replica counts.
- Fast reaction to events and self-healing are important requirements.
- Desired state can be stored in an API or config source continuously watched by the controller.

You do not need to pick a single model for the entire system. An architecture can use run-based IaC to create foundational infrastructure, GitOps/controllers to maintain workloads, and autoscalers to adjust capacity to load. What matters is giving every layer clear boundaries and responsibilities.

## 12. Questions to Ask When Integrating Both Models

Before introducing both IaC tools and controllers into the same environment, answer:

- Which tool creates the resource initially?
- Which tool has permission to update or delete the resource after creation?
- Which attributes are adjusted by controllers at runtime?
- If drift occurs, who detects it and who is allowed to fix it?
- Could an apply run overwrite reconciliation results?
- Are controller permissions narrow enough to manage only assigned resources?
- How are transient errors retried, and when should retries stop?
- Which changes require upfront review, and which can happen automatically?
- How are logs, events, metrics, and state used to verify outcomes?
- When transferring ownership of an attribute, what is the handoff procedure?

Without clear answers to these questions, a team risks creating overwrite loops or management gaps.

## 13. Common Misconceptions

**"Run-based execution means running manually."** Pipelines, schedules, or events can trigger individual runs automatically. The defining trait is that each cycle has a start and an end.

**"Continuous controllers will automatically fix everything."** Controllers only handle resource types and attributes within their logic and granted permissions. Permission, quota, dependency, or configuration errors still require intervention.

**"Run-based is imperative, continuous is declarative."** These are two distinct classifications. Both execution models can use declarative configurations.

**"Continuous controllers don't need reviews."** Individual reconciliations cannot be reviewed, yet configurations, policies, and permissions still must be reviewed before controllers act.

**"Terraform and a controller can safely manage the same field."** Without clear coordination mechanisms, the two sides can overwrite each other and cause oscillation.

**"A successful apply or reconcile proves the application works properly."** Health checks, dependencies, logs, metrics, and business behavior must still be verified at the appropriate level.

## 14. Self-Check Questions

- At which steps does an IaC run start and end?
- How does a continuous controller observe and adjust resources?
- What is the difference between desired state, actual state, and tool state?
- When is drift detected in each model?
- Why are plans and approvals useful for high-risk infrastructure changes?
- What mechanisms do controllers use to retry when resources have not reached desired state?
- How does declarative/imperative differ from run-based/continuous?
- How can IaC and Kubernetes controllers be separated within the same architecture?
- Why can two tools writing the same attribute cause a system to oscillate?
- Which signals should be observed to know the system has reached the desired state?

Mastering both models helps learners understand how IaC tools collaborate within an ecosystem. Run-based execution supports planned changes and explicit review; continuous controllers maintain runtime state through reconciliation loops. When ownership boundaries, permissions, and observability are well designed, the two models complement each other to keep infrastructure consistent and services self-healing.

# Avoiding circular dependencies and hiding too many steps behind triggers

Child pipelines help split a large CI/CD workflow into separately structured parts. In a monorepo, the parent pipeline can determine which components changed and launch the corresponding child pipelines; in large projects, each child pipeline can handle building, testing, or deploying a functional domain. However, if pipelines wait on one another, trigger back in reverse, or contend for the same lock resource, the workflow can hang. If everything is hidden behind a generic trigger job, reviewers also struggle to see which tasks actually ran and where failures occurred.

This lesson teaches designing one-way parent-child relationships, passing artifacts from completed jobs, synchronizing status with trigger strategies, and keeping pipeline graphs transparent enough to operate. The goal is to split workflows along meaningful boundaries while preserving step-by-step observability.

## 1. Trigger jobs as orchestration bridges

In GitLab, a job with the **trigger** keyword creates a downstream pipeline. For parent-child pipelines, the trigger job uses **trigger:include** to load the child pipeline configuration within the same project. This job is also known as a *bridge job*.

A trigger job differs from a regular execution job:

- It asks GitLab to create a child pipeline; it does not run scripts on a Runner itself.
- It needs no Runner, image, or shell to perform build/test work.
- It renders a node in the pipeline graph so users can open the downstream pipeline.
- It can finish as soon as the child pipeline is created, or wait for the child pipeline's status depending on **trigger:strategy**.

Example:

~~~yaml
stages:
  - verify

run_backend_checks:
  stage: verify
  trigger:
    include:
      - local: .gitlab/ci/backend.yml
~~~

The **run_backend_checks** job simply creates a child pipeline from **.gitlab/ci/backend.yml**. Actual build and test commands must reside inside jobs within that child file. Therefore, when reading a pipeline graph, treat a trigger job as an orchestration boundary rather than proof that internal steps have completed.

## 2. When should you split out a child pipeline?

Child pipelines work well when a part of a workflow can be modeled as an independent execution unit with its own stages, jobs, rules, and outcomes. Examples:

- Monorepos with backend, frontend, and mobile services requiring distinct command suites.
- Independent components needing separate test or build matrices.
- A parent pipeline that determines what changed and delegates work to the corresponding child pipeline.
- Dynamic configurations generated from a list of changed modules or components.

If the goal is merely reusing a few jobs or a snippet of configuration, **include**, YAML anchors, **extends**, or CI/CD components are usually easier to read. Creating a child pipeline just to wrap a single simple command deepens the pipeline graph without providing a useful operational boundary.

| Need | Typically suitable structure |
|---|---|
| Share a job or template | **include**, **extends**, anchors, or components |
| Add a few jobs to the same pipeline graph | Define jobs directly in the parent pipeline |
| Split a domain into a pipeline with its own graph and status | Parent-child pipeline |
| Delegate work to another project with separate permissions, release schedule, and lifecycle | Multi-project pipeline |
| Generate job lists from repository contents | Dynamic child pipeline, when static configuration is insufficient |

One parent pipeline can trigger multiple child pipelines. GitLab permits at most two levels of nested child pipelines: parent, child, and grandchild. A pipeline hierarchy has a default limit of 1,000 downstream pipelines; administrators can adjust this limit. Do not use deep nesting or large pipeline counts as an arbitrary way to break down configs.

## 3. Designing a one-way dependency graph

Sketch dependencies before adding triggers. A clear design typically flows in one direction:

~~~mermaid
flowchart TD
    A["Parent: detect changed components"] --> B["Build shared artifacts"]
    B --> C["Trigger child: backend"]
    B --> D["Trigger child: frontend"]
    C --> E["Backend: test and package"]
    D --> F["Frontend: test and package"]
    E --> G["Parent: release gate from child statuses"]
    F --> G
    G --> H["Release or deploy"]
~~~

In this model, the parent handles orchestration and preparing shared inputs. Each child handles steps inside its functional domain. Both trigger jobs use **strategy: mirror** to bring child status back to the parent; the release job in the parent runs only after mandatory children complete. Arrows from children to the release gate represent pipeline status, not automatic transfer of arbitrary artifacts produced by children into the parent.

Avoid circular designs such as:

~~~text
Parent pipeline
  -> triggers Child A
       -> triggers Parent again
            -> triggers Child A
                 -> ...
~~~

A child pipeline must never re-trigger the parent as a way to wait or return results. If a pipeline's trigger condition is re-activated by the pipeline it just spawned, the system can generate a repeating chain of pipelines until hitting limits or being halted. GitLab does not infer business intent to break such trigger loops.

For multi-step coordinated workflows, designate one pipeline as the orchestrator. That pipeline invokes downstream pipelines in one direction and receives outcomes via trigger status, artifacts, or well-defined APIs. If launching a separate workflow is genuinely required, use a distinct ref or event source alongside anti-loop guards; do not rely on an easily modified YAML condition as a security boundary.

## 4. Distinguishing stage ordering from `needs` relationships

Within a pipeline, **stages** establish general ordering: a later stage starts when jobs in the preceding stage meet completion criteria. **needs** creates explicit job-level dependencies and allows jobs to start earlier once their dependencies finish.

With child pipelines, the trigger job also belongs to a stage in the parent. If the trigger uses **strategy: mirror**, the parent waits for the child pipeline to finish before marking the trigger job complete. Jobs in later parent stages therefore wait on the child.

Verify both relationship types:

- Relationships inside parent: which build jobs must finish before the trigger?
- Relationships inside child: which jobs do tests or deployments require artifacts from?
- Relationships across pipelines: does the child need artifacts from an already succeeded parent job or is it waiting on pending work?
- Resource relationships: do parent and child hold the same **resource_group** or lock?

Dependencies that are valid within a single pipeline can still form a cycle when combined with cross-pipeline relationships. Model the entire pipeline hierarchy as a directed graph and check whether any path loops back to a step waiting on downstream.

## 5. Passing artifacts from parent to child at the right time

A child pipeline can download artifacts from a completed job in the parent or another child pipeline in the same hierarchy using **needs:pipeline:job**. The artifact-producing job must finish successfully before the child uses it.

Example of a parent creating a package before triggering:

**.gitlab-ci.yml**

~~~yaml
stages:
  - build
  - verify

build_package:
  stage: build
  script:
    - mkdir -p dist
    - printf 'package for %s\n' "$CI_COMMIT_SHA" > dist/package.txt
  artifacts:
    paths:
      - dist/package.txt
    expire_in: 1 day

test_child:
  stage: verify
  variables:
    PARENT_PIPELINE_ID: "$CI_PIPELINE_ID"
  trigger:
    include:
      - local: .gitlab/ci/test-child.yml
    strategy: mirror
~~~

**.gitlab/ci/test-child.yml**

~~~yaml
stages:
  - test

test_parent_package:
  stage: test
  needs:
    - pipeline: "$PARENT_PIPELINE_ID"
      job: build_package
  script:
    - cat dist/package.txt
    - ./scripts/test-package.sh dist/package.txt
~~~

The **build_package** job is in a stage prior to the trigger, so the artifact is created and uploaded when **test_child** starts. The trigger job passes the parent pipeline ID to the child via **PARENT_PIPELINE_ID**. The child uses **needs:pipeline:job** to fetch the artifact from that successful job.

Keep pipeline IDs as strings in YAML, such as **"$PARENT_PIPELINE_ID"**, to avoid YAML parsing them as numbers. **needs:pipeline:job** only retrieves artifacts from a job that already finished successfully in the same parent-child hierarchy; it is not a mechanism to wait on a future job or arbitrarily fetch artifacts from other projects.

Per current GitLab documentation, fetching artifacts from an upstream pipeline via **needs:pipeline:job** belongs to Premium and Ultimate tiers. Check your GitLab instance tier before selecting this artifact-passing pattern for workflows deployed across tiers.

## 6. Recognizing artifact wait cycles

A common design mistake is having a trigger job wait for the child to finish while the child needs an artifact from a parent job that only runs after the trigger.

~~~text
Parent:
  build_package       (stage build)
       |
       v
  trigger_child      (stage verify, strategy: mirror)
       |
       | waits for child to finish
       v
  publish_manifest   (stage deploy)

Child:
  test_package
       |
       +-- waits for artifact from publish_manifest
~~~

This is a circular dependency:

1. The child waits for **publish_manifest** to produce its artifact.
2. **publish_manifest** is in a stage after the trigger, so it waits for the trigger job to finish.
3. The trigger job uses **strategy: mirror**, so it waits for the child to finish.
4. The child cannot finish before receiving the artifact; the parent cannot run the artifact-producing job before the child finishes.

To fix this, move the artifact-producing job to a stage before the trigger, or let the child generate the artifact it needs. If the artifact can only be produced after the child, move the artifact-consuming step to a parent job in a stage after the child rather than having the child read backward from future results.

Before adding **needs:pipeline:job**, confirm the referenced job already runs in the same hierarchy and succeeds before the child needs the data. Never use artifacts from unexecuted jobs as a synchronization mechanism.

## 7. Choosing a trigger strategy so status is not hidden

By default, a trigger job is marked successful as soon as the downstream pipeline is created successfully. The child pipeline may still be running or fail later. If the parent does not wait for the child, the parent's overall status may not reflect test results inside the child.

GitLab supports:

| Strategy | Behavior |
|---|---|
| No strategy declared | Trigger job finishes when downstream pipeline is created; does not wait for full child. |
| **mirror** | Trigger job waits for and mirrors the downstream pipeline status. |
| **depend** | Legacy wait mechanism; GitLab discourages using it when **mirror** is available. |

Example:

~~~yaml
test_backend:
  stage: verify
  trigger:
    include:
      - local: .gitlab/ci/backend-tests.yml
    strategy: mirror
~~~

With **strategy: mirror**, failures in the child propagate to the trigger job and parent pipeline. Jobs in later parent stages do not run until the child reaches a status permitting continuation.

**strategy: mirror** is supported starting in GitLab 18.2. If your instance runs an older version, consult the YAML reference for that exact version before using it; do not swap in **depend** without understanding the status differences between the two mechanisms.

If the child produces test reports or security reports that must appear in the merge request widget, use **strategy: mirror** so the parent waits for the child to finish and receives report results. Do not assume child reports will display completely if the parent finishes before the child.

Notes on manual jobs:

- An optional manual job in the child does not keep the downstream pipeline or trigger job waiting; the child can be considered successful without that manual job running.
- A blocking manual job must be handled before a mirrored trigger job completes.
- If an approval step is a mandatory release condition, explicitly declare it as a blocking manual job and verify its status in the pipeline graph.

Do not use a default trigger job as a quality gate if the parent must wait for child test or security scan results. Conversely, if downstream runs asynchronously and the parent does not need to wait, document that intent so reviewers do not mistake pipeline creation status for task completion status.

## 8. Avoiding deadlocks with resource_group

**resource_group** serializes jobs accessing a shared resource, such as a staging or production environment. When a parent triggers a child using **strategy: mirror**, be careful if both parent and child request the same resource group.

Example failure scenario:

- The parent has a trigger job waiting for the child via **strategy: mirror**.
- The child has a deployment job requesting **resource_group: production**.
- The parent has a deploy job in a later stage also requesting **resource_group: production**.
- Under process modes such as **oldest_first**, the parent job may take priority over the child yet remain unable to run until the trigger job finishes. Meanwhile, the child is waiting for the resource group.

The result is that the parent waits for the child, the child waits for the resource group, and the parent job holds priority until the trigger completes. The workflow cannot advance.

When you need to serialize an entire parent-child workflow, place the resource group on the parent's trigger job to lock the whole downstream segment while the child runs; avoid having child jobs re-request the same resource group already held by the parent. Pick one lock owner and check the process mode before applying it.

~~~yaml
run_deployment_pipeline:
  stage: deploy
  trigger:
    include:
      - local: .gitlab/ci/deploy-child.yml
    strategy: mirror
  resource_group: production
~~~

In this configuration, the trigger job represents the entire child deployment operation and holds the resource group until downstream finishes. Jobs inside the child should not compete for the same resource group if it is already held at the bridge job.

## 9. Keeping steps behind triggers transparent

Splitting a pipeline does not mean hiding every detail behind a generically named trigger job. Operators need to understand what the parent delegates, which steps the child performs, and where errors occur.

Apply these practices:

- Name triggers after their functional domain and outcome, such as **test_backend_service**, **build_mobile_app**, or **deploy_staging_child**.
- Name child files to express their purpose, such as **backend-tests.yml** or **frontend-release.yml**.
- Inside children, give stages and jobs descriptive action names like **lint**, **unit_tests**, **package_image**, and **publish_report**.
- Do not build nested trigger chains just to hide small jobs; use regular jobs or includes when a separate pipeline is unnecessary.
- Keep quality gates, manual approvals, and release steps easy to locate in the pipeline graph.
- Use **strategy: mirror** when child status must affect the parent.
- Store artifacts and reports with clear names, appropriate retention, and stable paths.
- When using dynamic child pipelines, save the generated YAML file as an artifact so reviewers can inspect the generated configuration.

Child pipelines are viewed from the parent pipeline's details page; they do not appear as standalone pipelines in the project's pipeline list. Therefore, trigger jobs need clear names, and operators must know how to open child pipelines from the parent graph to inspect individual jobs.

Avoid creating excessive child pipelines just to shorten a YAML file. If a step requires frequent debugging, ensure its job names, logs, artifacts, and configuration files remain easy to reach.

## 10. Distinguishing parent-child from multi-project pipelines

Multi-project pipelines also use trigger jobs, but launch pipelines in another project. They have different permission boundaries and lifecycles from parent-child pipelines:

| Attribute | Parent-child | Multi-project |
|---|---|---|
| Project | Same project | Different project |
| Ref and commit | Same ref and commit as parent | Selects ref in downstream project |
| Configuration | Included child file | Downstream project's configuration |
| Status | Affects parent when trigger strategy is set | Affects downstream project; affects parent when trigger strategy is set |
| Visibility | Opened from parent details page | Appears in downstream project's pipeline list |
| Nesting limit | Maximum of two child levels | No parent-child-style nesting limit |
| Permissions | Same project context | Initiator must have permission to create pipelines in target project |

Do not use a multi-project pipeline to simulate an internal child pipeline when components genuinely belong to the same project. Conversely, if a service group has separate permissions, release schedules, and owners, multi-project pipelines provide clearer boundaries.

With multi-project pipelines, **needs:project** downloads artifacts from the latest successful job on the specified ref without waiting for the upstream pipeline to complete. If ordering is required, design upstream to finish first or use a proper synchronization mechanism; do not treat **needs:project** as a cross-project job wait dependency.

## 11. Identifying pipeline source in a child

In a child pipeline, **CI_PIPELINE_SOURCE** has the value **parent_pipeline**. It is not **merge_request_event**, even when the parent pipeline was created by a merge request. Therefore, children use rules matching the parent pipeline source or inspect MR variables forwarded from the parent.

Example:

~~~yaml
child_checks:
  stage: test
  script:
    - ./scripts/test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
~~~

To run a job inside the child only when the parent is an MR pipeline:

~~~yaml
mr_child_checks:
  stage: test
  script:
    - ./scripts/test-changed-files.sh
  rules:
    - if: '$CI_MERGE_REQUEST_ID'
~~~

**CI_MERGE_REQUEST_*** variables from the parent are passed to the child. Do not use **CI_PIPELINE_SOURCE == "merge_request_event"** inside a child to detect an MR, as the child's source remains **parent_pipeline**.

Write rule conditions so the child actually generates the jobs intended to run. If a child only contains jobs requiring **merge_request_event**, the pipeline may be created successfully with zero matching jobs.

## 12. Design checklist before adding a trigger

Before creating a new child pipeline, answer:

1. **Boundary:** Does this work have sufficiently distinct stages, artifacts, permissions, or lifecycle to warrant a child pipeline?
2. **Owner:** Which pipeline orchestrates and decides when the child is created?
3. **Inputs:** Which variables, inputs, or artifacts does the child need? Are they ready before the trigger?
4. **Outputs:** Does the parent need status, reports, artifacts, or only confirmation that downstream was created?
5. **Status:** Is **strategy: mirror** needed so child failures fail the parent?
6. **Cycles:** Does the child wait on a parent job placed after the trigger? Could the child re-trigger the parent or a pipeline leading back to itself?
7. **Resources:** Do parent and child contend for the same resource group, deployment lock, or exclusive environment?
8. **Observability:** Can reviewers find the child file, trigger job, failing job, and reports in just a few clicks?
9. **Depth:** Does the design exceed two child pipeline levels or spawn too many downstream pipelines?
10. **Alternatives:** Could a simple include or regular job solve the need with fewer orchestration layers?

## 13. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Parent is green but child failed | Trigger job uses default behavior and finishes right after creating child. | Use **strategy: mirror** if parent must reflect child status. |
| Trigger job stays pending with no Runner | Trigger jobs do not use Runners; GitLab encountered an error creating downstream. | Check include config, pipeline creation permissions, and bridge job errors. |
| Child has no jobs | Rules in child do not match; child checks **merge_request_event** instead of **parent_pipeline**. | Use **CI_PIPELINE_SOURCE == "parent_pipeline"** or **CI_MERGE_REQUEST_ID** as appropriate. |
| Child cannot read parent artifact | Producer job has not succeeded, wrong pipeline ID, or jobs are not in the same hierarchy. | Use **needs:pipeline:job** with a string pipeline ID and a succeeded job. |
| Pipeline hangs while child waits for artifact | Child needs an artifact from a parent job that only runs after the waiting trigger. | Move the producer before the trigger or let the child generate the data itself. |
| Unstoppable trigger loop | Child or downstream re-triggers the original workflow without a guard condition. | Designate a single orchestrator, keep triggers one-way, and restrict sources/refs. |
| Child deploy deadlocks | Parent and child contend for the same resource group with a process mode creating circular wait. | Put the lock on the parent bridge job for the whole workflow and drop duplicate locks in the child. |
| Child job details missing from project pipeline list | Child pipelines are shown on the parent pipeline details page. | Open the parent pipeline graph and click the bridge job/downstream pipeline. |
| Parent continues release when child has an unrun manual gate | Manual job in child is optional so it does not block downstream status. | Make the manual gate blocking if it is a mandatory release condition. |
| Pipeline graph has too many layers | Creating child pipelines for tiny steps or unnecessary trigger chains. | Use regular jobs/includes for simple parts; reserve child pipelines for real functional boundaries. |

When investigating a hung pipeline, identify what the job is waiting on: downstream creation, child status, artifact, manual approval, or resource group. Record the pipeline ID, bridge job, producer job, consumer job, and resource group to see the full dependency path.

## 14. Hands-on exercise

Create a test repository with parent and child pipelines:

1. Create a **build_package** job in the parent that generates an artifact containing the commit SHA and declares **artifacts:paths**.
2. Create a **test_child** trigger job in a later stage, passing **CI_PIPELINE_ID** as **PARENT_PIPELINE_ID** and using **strategy: mirror**.
3. In the child, create a **test_parent_package** job using **needs:pipeline:job** to fetch the parent artifact and verify its content.
4. Intentionally change the child to reference a parent job in a stage after the trigger; observe that the dependency cannot complete, and fix it by moving the producer earlier.
5. Create a failing test job in the child and confirm the trigger job and parent pipeline reflect the failed status.
6. Create an optional manual job, then convert it into a blocking manual job to compare the impact on trigger status.
7. Add **resource_group** to both a child job and the trigger job; test in a safe environment to observe circular locking risk, then move the lock to the bridge job.
8. Name child jobs and stages after real actions, open the child pipeline from the parent graph, and verify logs, artifacts, and reports are easy to find without guessing.
9. Test a child pipeline triggering a grandchild, then establish depth limits before adding further layers.

## 15. Self-check

- [ ] I can distinguish a trigger job from a job running on a Runner.
- [ ] I know when to use includes/jobs versus parent-child pipelines.
- [ ] I can design a one-way dependency graph from producer to consumer.
- [ ] I know **needs:pipeline:job** only fetches artifacts from already-succeeded jobs in the same hierarchy.
- [ ] I can recognize cycles when a child waits on an artifact from a parent job placed after the trigger.
- [ ] I understand the differences between default triggers, **strategy: mirror**, and **strategy: depend**.
- [ ] I know how optional manual jobs and blocking manual jobs affect downstream status differently.
- [ ] I can recognize deadlocks when parent and child contend for the same resource group.
- [ ] I know how to keep triggers, child jobs, reports, and approval steps easy to observe.
- [ ] I can distinguish parent-child pipelines from multi-project pipelines.
- [ ] I know **CI_PIPELINE_SOURCE** in a child is **parent_pipeline**.
- [ ] I limit downstream pipeline depth and count to match practical needs.

## References

- [GitLab Docs: Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
- [GitLab Docs: CI/CD YAML reference — trigger:strategy and needs:pipeline:job](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Downstream pipeline troubleshooting](https://docs.gitlab.com/ci/pipelines/downstream_pipelines_troubleshooting/)
- [GitLab Docs: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [GitLab Docs: CI/CD inputs for downstream pipelines](https://docs.gitlab.com/ci/inputs/)

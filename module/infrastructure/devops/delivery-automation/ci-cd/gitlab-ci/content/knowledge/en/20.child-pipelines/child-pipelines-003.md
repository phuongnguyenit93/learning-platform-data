# Dynamic child pipelines from configurations created as artifacts

This lesson belongs to the **Child Pipelines** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides learners in designing GitLab CI/CD pipelines with .gitlab-ci.yml, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery workflows safely.

In standard pipelines, job configurations are read from YAML files known before the pipeline runs. For a monorepo or multi-component system, the list of jobs to run can sometimes only be determined after analyzing source code, manifests, or change detection results. GitLab supports **dynamic child pipelines**: a job generates a YAML configuration file, saves it as an artifact, and then a trigger job uses that artifact to create a child pipeline.

This flow lets the parent pipeline decide the child pipeline's structure at runtime. For example, a script can read a list of changed services and generate a separate test job for each service. The parent pipeline handles detection and configuration generation; the child pipeline executes the generated jobs.

After this lesson, you will be able to:

- Explain why child pipeline configurations sometimes need to be generated at runtime.
- Generate a dynamic YAML file in a job and save it using **artifacts:paths**.
- Use **trigger:include:artifact** combined with **job** to launch a child pipeline from an artifact.
- Design a generator that creates jobs based on a component list or repository analysis results.
- Validate generated configurations before triggering and handle expired artifacts or incorrect paths.
- Recognize variable interpolation limits inside the **include** section of a dynamic child pipeline.
- Protect pipelines against untrusted YAML configurations or inputs capable of command injection.

## 1. What problem do dynamic child pipelines solve?

Suppose a repository has api, web, worker, and docs components. When only api and worker change, the pipeline may only need to create test jobs for those two components. If every job is pre-written in .gitlab-ci.yml, the configuration ends up with many unneeded jobs or complex conditional rules to maintain.

Dynamic child pipelines split the work into two parts:

1. **The parent pipeline** runs a generator to determine the required jobs and produce a YAML file.
2. **The child pipeline** is created from the YAML file saved as an artifact and executes the generated jobs.

~~~mermaid
flowchart TD
    A[Parent pipeline starts] --> B[Repository analysis job]
    B --> C[Generator creates child-config.yml]
    C --> D[Upload YAML file as artifact]
    D --> E[Trigger job references artifact]
    E --> F[GitLab reads artifact configuration]
    F --> G[Create child pipeline]
    G --> H[Child pipeline runs generated jobs]
~~~

The key difference is that the child configuration is created while the parent pipeline is running. GitLab does not need to know the exact list of jobs beforehand; it only needs to know which job creates the artifact and which artifact is used to launch the child pipeline.

Suitable scenarios:

- Monorepos with many services where jobs should only be created for changed services.
- Pipelines that need to create one job per module, package, or tenant listed in a manifest.
- An analysis tool generating a test matrix across platforms, versions, or workload types.
- Build systems generating deployment configurations for a selected set of components after input validation.

If the number of jobs and conditions is already fixed, a static pipeline using **rules**, **parallel:matrix**, or **needs** is usually easier to read. Use dynamic child pipelines when the pipeline structure genuinely depends on data only available after a job runs.

## 2. The contract between the configuration generator job and the trigger job

Dynamic child pipelines rely on a simple contract:

- The generator job creates a YAML file, for example generated-child.yml.
- The generator job declares this file in **artifacts:paths**.
- The trigger job references the exact artifact name and the job that created the artifact.
- GitLab reads the artifact file and uses its YAML content as the child pipeline configuration.

Minimal structure:

~~~yaml
generate_child_config:
  stage: prepare
  script:
    - ./ci/generate-child-config.sh
  artifacts:
    paths:
      - generated-child.yml
    expire_in: 1 day

run_child_pipeline:
  stage: trigger
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: depend
~~~

In this configuration:

- **artifact** is the YAML file path inside the generator job's artifacts.
- **job** is the exact name of the job that uploaded that artifact.
- **strategy: depend** causes the trigger job to wait for the child pipeline to finish and reflect the child's result.

GitLab needs to fetch the artifact to read the configuration before creating the child pipeline. Therefore, the generator job must finish successfully and the artifact must exist when the trigger job executes. If the job name or artifact path is wrong, the child pipeline cannot be created.

### Artifact paths are resolved by GitLab

The path in **trigger:include:artifact** is resolved by the GitLab server when fetching the artifact, not read by the Runner's shell. Therefore:

- The filename must match the path in **artifacts:paths** exactly.
- Use forward slashes / for artifact paths, even when the generator job runs on a Windows Runner while the GitLab server runs on Linux.
- If the file resides in a subdirectory, specify the same relative path, such as generated/child-config.yml.
- Avoid creating the file outside the workspace because the Runner cannot upload it via standard artifacts:paths.

To keep examples easy to verify, this lesson uses generated-child.yml at the repository root.

## 3. Generating child pipeline configurations in a job

The generator can be a shell script, a Python/Node.js program, an internal tool, or a manifest analysis step. What matters is that the output must be valid YAML conforming to GitLab CI/CD syntax.

Simple shell example generating a configuration with two jobs:

~~~sh
cat > generated-child.yml <<'YAML'
stages:
  - test

test-api:
  stage: test
  script:
    - ./ci/test-component.sh api

test-web:
  stage: test
  script:
    - ./ci/test-component.sh web
YAML
~~~

The generated file has the content:

~~~yaml
stages:
  - test

test-api:
  stage: test
  script:
    - ./ci/test-component.sh api

test-web:
  stage: test
  script:
    - ./ci/test-component.sh web
~~~

Real-world generators typically read data to determine which jobs are needed. The example below illustrates generating YAML from a component list managed in the repository. The program uses a YAML serializer to write the data structure rather than concatenating YAML strings arbitrarily:

~~~python
import json
import re
import shlex
from pathlib import Path

import yaml

components = json.loads(Path("ci/components.json").read_text(encoding="utf-8"))
jobs = {}

for component in components:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", component):
        raise ValueError(f"Invalid component name: {component}")

    job_name = f"test-{component}"
    argument = shlex.quote(component)
    jobs[job_name] = {
        "stage": "test",
        "script": [f"./ci/test-component.sh {argument}"],
    }

config = {"stages": ["test"], **jobs}
Path("generated-child.yml").write_text(
    yaml.safe_dump(config, sort_keys=False),
    encoding="utf-8",
)
~~~

This snippet is illustrative; the image running the generator must have a YAML library installed. The component list is read from a file managed by the repository. The generator validates component names against a character allowlist before inserting them into job names and commands. If data comes from external sources, stricter validation is required, and data must never arbitrarily control shell commands, images, or runner tags.

### The generator must produce a valid pipeline

The generated YAML file does not only need valid YAML syntax. It must also satisfy GitLab CI/CD rules:

- Each job must have a valid configuration such as **script**, **run**, or **trigger** depending on job type.
- Each **stage** value must exist in the **stages** list, or use a valid default stage.
- Job names must not be duplicated.
- Jobs referenced in **needs** must exist and dependencies must be valid.
- Fields like **image**, **services**, **tags**, **rules**, **variables**, and **include** must use valid syntax.
- If the generator finds no components, explicitly decide whether the child pipeline will contain a job stating "nothing to run" or whether the parent pipeline will skip the trigger job.

Do not create an empty file or one with only comments expecting GitLab to ignore it automatically. A child pipeline requires a valid job configuration. When no components have changed, the generator can emit a lightweight job confirming there is nothing to run.

## 4. Complete parent pipeline: generate artifact then trigger child

The example below uses a generator script already present in the repository. The generate_child_config job creates the YAML file and uploads the artifact; the run_generated_child job uses that file to create the child pipeline:

~~~yaml
stages:
  - prepare
  - trigger

generate_child_config:
  stage: prepare
  image: python:3.12
  script:
    - python -m pip install --disable-pip-version-check PyYAML==6.0.2
    - python ci/generate-child-config.py
    - test -s generated-child.yml
  artifacts:
    paths:
      - generated-child.yml
    expire_in: 1 day

run_generated_child:
  stage: trigger
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: depend
~~~

Execution order:

1. GitLab runs generate_child_config.
2. The script writes generated-child.yml into the project working directory.
3. The test -s command verifies the file exists and is non-empty.
4. The Runner uploads the file as an artifact when the job finishes.
5. run_generated_child instructs GitLab to read the artifact created by generate_child_config.
6. GitLab parses the YAML and creates the child pipeline.
7. The trigger job waits for the child pipeline to finish because it uses strategy: depend.

Because the two jobs are in different stages, the trigger job runs only after the prepare stage finishes successfully. If using needs to alter ordering or run jobs in parallel, ensure the trigger job starts only after the generator artifact has been created and uploaded.

### Status of the trigger job

If no strategy is specified, the trigger job can finish once the child pipeline is created, without waiting for the entire child to complete. When the parent pipeline status needs to reflect the child's outcome, configure a strategy:

- **depend**: the trigger job waits for the child pipeline and returns a result based on the child pipeline.
- **mirror**: on supported GitLab versions, the trigger job mirrors the child pipeline status directly and should be considered for new configurations.

Check your GitLab version before choosing mirror. For systems needing broader compatibility, depend remains common.

## 5. Combining multiple configuration sources for a child pipeline

A child pipeline may need both a dynamically generated configuration file and existing shared configuration files. GitLab allows declaring multiple entries in trigger:include; GitLab merges the specified configurations to create the child pipeline.

Example:

~~~yaml
run_generated_child:
  stage: trigger
  trigger:
    include:
      - local: ci/common-child-defaults.yml
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: depend
~~~

In this example, the static file contains shared defaults, while the artifact provides jobs generated from the current run's data. Design merge rules clearly so the two files do not declare duplicate jobs or override configuration unexpectedly.

### Variable limits in the include section of dynamic child configs

GitLab does not support using CI/CD variables inside the include section of a dynamic child pipeline configuration generated from an artifact. This means you cannot rely on a runtime variable to change include:project, include:file, or similar include values inside a dynamic YAML file.

If the child pipeline needs another configuration file:

- Use controlled static paths inside the generator.
- Or embed the required configuration directly into the generated artifact itself.
- If choosing among configurations is required, perform the selection in the generator and output only one validated configuration.

Do not confuse this limitation with using variables inside child job scripts. Jobs in a child pipeline can still use CI/CD variables according to GitLab's scoping and variable-passing rules; the limitation applies to the include section of the dynamically generated config.

## 6. Keeping the configuration artifact alive long enough

The dynamic YAML file is stored as an artifact. The artifact must still exist when the trigger job asks GitLab to retrieve it.

Example:

~~~yaml
generate_child_config:
  stage: prepare
  script:
    - ./ci/generate-child-config.sh
  artifacts:
    paths:
      - generated-child.yml
    expire_in: 1 day
~~~

Choose expire_in based on how long the pipeline might wait in the queue and when the trigger job starts. Too short a duration can cause the artifact to expire before GitLab reads the configuration. Too long a duration keeps unnecessary configuration files in storage.

Items to verify:

- The file is created before the job finishes.
- artifacts:paths points to the right file.
- The trigger job references the exact generator job name.
- The artifact has not expired or been deleted by retention policies.
- Artifact and pipeline access permissions match project settings.

The configuration artifact only needs to exist long enough for GitLab to create the child pipeline. Once the child pipeline is created, the configuration is already loaded for that run; keeping the artifact longer does not alter the running child pipeline.

## 7. Input data and safety when generating YAML

Dynamic child pipelines are powerful because the generated YAML can declare script commands, images, runner tags, services, variables, environments, triggers, and resource access. Therefore, dynamic configuration files must be treated as executable pipeline code.

Principles to follow:

1. Read data only from defined, controlled sources.
2. Validate component names, paths, versions, and allowed values before inserting them into YAML.
3. Use a safe YAML serializer instead of concatenating input strings directly into configurations.
4. Never let user input arbitrarily control script, image, tags, services, or include.
5. Never put passwords, tokens, private keys, or credentials into the YAML artifact file.
6. Keep the generator in the repository and review changes like pipeline code.
7. Restrict Runner permissions and registry/environment access available to the child pipeline.
8. Never trigger configurations generated from untrusted code on privileged Runners or jobs holding production secrets.

### Why a YAML serializer alone is not enough

A serializer produces structurally valid YAML and prevents escaping/syntax bugs from string concatenation. However, a serializer does not decide whether the configuration content is safe. For instance, a validly serialized string can still be a dangerous command inside a script field.

Therefore, both layers are required:

- **Input validation:** accept only component names and options within an allowlist.
- **Generated configuration control:** restrict which fields the generator may produce, which commands may run, and which Runners can pick up the jobs.

If input data comes from a merge request or user-editable file, evaluate the trust level of that data before granting permissions to create a child pipeline capable of deploying or pushing images.

## 8. Rules, variables, and child pipeline context

A child pipeline is a separate pipeline linked to the parent pipeline. It has its own pipeline ID, jobs, logs, and status. The child pipeline runs in the same project, ref, and commit SHA as the parent pipeline.

Points to remember:

- Jobs in the child pipeline use the configuration supplied by the artifact.
- Available CI/CD variables still follow GitLab's scope and precedence rules.
- Variables passed via trigger jobs and trigger:forward must be configured explicitly; do not assume all custom variables in the parent pipeline automatically become child variables.
- A child pipeline can create another child pipeline if the design allows it, but depth and count should be limited to avoid structures that are hard to operate.
- rules in the child pipeline are evaluated in the child pipeline's context; understand the pipeline source and available variables before writing conditions.

Example of a trigger job passing an explicit variable:

~~~yaml
run_generated_child:
  stage: trigger
  variables:
    COMPONENT_GROUP: backend
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: depend
    forward:
      yaml_variables: true
      pipeline_variables: false
~~~

In this example, the YAML variable declared on the trigger job is forwarded per the configuration. Variables supplied at the pipeline level can be forwarded separately via pipeline_variables; enable this only when the child genuinely needs them and permissions/values have been evaluated. Do not pass secrets more broadly than necessary.

## 9. Handling the case where no jobs need to be generated

The generator may detect that no components changed. Choose an intentional behavior:

**Approach 1: Create a child pipeline with an informational job.**

~~~yaml
stages:
  - verify

no_component_changed:
  stage: verify
  script:
    - echo "No component requires validation."
~~~

This keeps the pipeline structure consistent and ensures the trigger job still creates a valid child pipeline.

**Approach 2: Skip the trigger job when the condition is already known at pipeline creation time.**

If the condition to skip the child is already known from the ref, pipeline source, or variables supplied before pipeline creation, rules on the trigger job can skip it. However, rules are evaluated when GitLab creates the parent pipeline; they cannot read results produced later by the generator job. If the component list is only known after runtime source analysis, let the generator produce a valid child pipeline with a no-op job.

Do not generate YAML containing only stages without any jobs if that configuration is not accepted by your GitLab version or context. The simplest, most observable approach is usually to emit a no-op job with a clear message.

## 10. Diagnosing dynamic child pipeline errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Trigger job reports artifact not found. | Wrong artifact path, generator job did not upload it, or artifact expired. | Check artifacts:paths, job name in include, and expire_in. |
| GitLab reports it cannot read child configuration. | File is not valid YAML or not valid GitLab configuration. | Inspect the artifact file, parse the YAML, and check with CI Lint. |
| Child pipeline has no jobs. | Generator produced an empty config or jobs were filtered out by rules. | Print the list of generated jobs, and emit a no-op job when there are no components. |
| A component is missing its job. | Generator skipped data, invalid component name, or wrong filter. | Check inputs, allowlist, and job generation decision logs. |
| Trigger reports wrong artifact path on Windows Runner. | Backslashes used in path or confusing server/Runner paths. | Use / and match the uploaded relative path. |
| Child pipeline cannot read required variables. | Variables not forwarded or out of child scope. | Configure trigger:forward explicitly and check variable precedence. |
| Dynamic include does not change with runtime variable. | GitLab does not support CI/CD variables in the include section of dynamic child configs. | Resolve includes inside the generator or emit the needed configuration content directly. |
| Child pipeline fails but parent pipeline succeeds. | Trigger job does not wait for child completion. | Use strategy: depend or mirror if supported by your version. |
| Child pipeline runs unexpected commands. | Unvalidated input or generator allows arbitrary scripts. | Enforce allowlists, control generated config, and review the generator. |
| Artifact expires before trigger job runs. | expire_in is shorter than pipeline wait time. | Increase retention or reduce wait time before the trigger job. |

When investigating, check in order: generator logs, the YAML file prior to upload, the job's artifact list, the job and artifact names in the trigger, and then child pipeline validation errors. Do not look only at the trigger job status; open the logs to determine whether GitLab stopped at fetching the artifact, parsing YAML, or creating jobs.

## 11. Design and verification workflow

When implementing a dynamic child pipeline:

1. **Identify why dynamic config is needed:** the job list must depend on data only known at runtime.
2. **Identify data sources:** manifest, component list, change analysis results, or test matrix.
3. **Design the generator:** clear inputs, stable and reproducible outputs.
4. **Validate inputs:** restrict component names, paths, and choices using an allowlist.
5. **Generate YAML safely:** use a serializer; never concatenate arbitrary data into commands or pipeline fields.
6. **Validate output:** verify the file is non-empty, parseable, and structurally valid for GitLab.
7. **Upload artifact:** declare the exact path and a sufficiently long retention period.
8. **Declare trigger:** point to the right artifact and generator job; choose an appropriate strategy.
9. **Verify child outcome:** ensure the parent pipeline reflects the child status as required.
10. **Test edge cases:** empty list, single component, multiple components, malformed names, and missing artifacts.
11. **Verify security:** confirm generated configurations contain no secrets, grant no excessive permissions, and never run untrusted code on privileged Runners.

## 12. Self-check

**Scenario 1:** The generator job creates generated-child.yml, but the trigger job reports file not found. What do you check?

Answer: check whether the file was created in the workspace before the job ended, whether it is listed in artifacts:paths, whether the trigger uses the exact generator job name, and whether the artifact path matches exactly. Also check whether the artifact has already expired.

**Scenario 2:** Why do dynamic child pipelines require an artifact instead of just printing YAML to the generator's stdout?

Answer: GitLab needs a configuration file it can retrieve after the generator job finishes. Artifacts store that file and allow the trigger job to reference it explicitly via artifact and job.

**Scenario 3:** The generator reads a component list from a user-editable file. What risk must be addressed?

Answer: component names or data could be injected into job names, scripts, images, or runner tags. Allowlisting and input validation, safe YAML serialization, and preventing arbitrary data from controlling execution commands are required.

**Scenario 4:** Why should paths in trigger:include:artifact use / even when the Runner runs on Windows?

Answer: the GitLab server resolves the artifact path when fetching the child configuration, so path syntax must match the GitLab server's operating system rather than the Runner's shell.

**Scenario 5:** A child pipeline was created, but the trigger job finished before the child completed. What should be configured so the parent pipeline waits for the result?

Answer: set strategy to depend or mirror if supported by your GitLab version. The trigger job will then wait for the child pipeline and reflect the outcome per the chosen strategy.

**Scenario 6:** A dynamic YAML file contains an include that needs a CI/CD variable to select a project. Why does this configuration fail?

Answer: GitLab does not support CI/CD variables in the include section of dynamic child pipeline configs. Decide includes inside the generator using validated data or write the required configuration content directly into the artifact.

Dynamic child pipelines enable a parent pipeline to generate child pipeline structures from runtime data. A generator job creates YAML and saves it as an artifact; a trigger job references the artifact so GitLab creates the child pipeline. With proper input control, configuration validation, and artifact management, this pattern suits monorepos and systems whose tasks vary with source changes.

## References

- [GitLab: Dynamic child pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/#dynamic-child-pipelines)
- [GitLab CI/CD YAML syntax: trigger](https://docs.gitlab.com/ci/yaml/#trigger)
- [GitLab CI/CD job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab CI Lint](https://docs.gitlab.com/ci/yaml/lint/)

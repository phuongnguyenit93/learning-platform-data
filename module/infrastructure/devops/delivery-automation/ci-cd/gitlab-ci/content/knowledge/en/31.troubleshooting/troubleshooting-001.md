# Valid YAML but Invalid CI Configuration

This lesson belongs to the **Troubleshooting** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides you through designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, cache, secrets, merge requests, and release environments to automate software delivery safely.

A `.gitlab-ci.yml` file can be syntactically valid YAML and still be rejected by GitLab because its structure does not conform to the CI/CD schema, references a non-existent job or stage, uses a keyword in the wrong location, or creates an invalid dependency graph. In that case, the YAML parser has already read the file, but GitLab cannot yet create a pipeline from the configuration.

To troubleshoot properly, distinguish between three layers of errors:

1. **YAML syntax errors:** the file cannot be parsed into a YAML structure.
2. **GitLab CI/CD configuration errors:** YAML is valid, but a keyword, data type, reference, or job relationship is invalid.
3. **Job runtime errors:** the pipeline has been created, but the Runner, shell, image, network, script, or dependent service fails.

After this lesson, you can:

- Distinguish YAML errors, GitLab schema/semantic errors, and runtime errors.
- Use CI Lint to validate configuration before committing or merging.
- Read merged YAML to trace errors to included files or inherited configurations.
- Diagnose stage, `needs`, `rules`, `workflow`, `extends`, and `variables` errors.
- Check artifacts, cache, images, services, environments, and parallel matrices.
- Narrow down faulty configurations by inspecting one layer of changes at a time.
- Verify the actual pipeline after fixing and avoid introducing new errors.

## 1. Three Validation Layers of a Pipeline

GitLab does not simply read the file as an ordinary YAML document. It must understand CI/CD keywords, merge included files, identify jobs, build the dependency graph, and decide which pipeline/jobs are created.

~~~mermaid
flowchart TD
    A[.gitlab-ci.yml and included files] --> B{Can YAML be parsed?}
    B -->|No| C[YAML syntax error]
    B -->|Yes| D[GitLab validates schema and configuration]
    D -->|Invalid| E[Keyword, data type, reference, or DAG error]
    D -->|Valid| F[GitLab creates pipeline and jobs]
    F --> G[Runner picks up job]
    G -->|Error| H[Runtime error: script, image, network, service]
    G -->|Success| I[Job completes]
~~~

| Layer | Examples | Where to find the cause |
|---|---|---|
| YAML syntax | Incorrect indentation, unbalanced colons or quotes, invalid tabs. | YAML parser or CI Lint parsing error messages. |
| GitLab CI configuration | Job uses a non-existent stage, `needs` references the wrong job, `extends` cannot find a template. | CI Lint, merged YAML, and validation messages. |
| Runtime | `npm test` returns a non-zero exit code, image cannot be pulled, service is not ready. | Job log, Runner log, container/pod events, and dependent systems. |

A runtime error does not make the configuration invalid YAML. Conversely, a pipeline can be rejected by GitLab before a Runner is invoked, so there is no job log to investigate.

## 2. Starting with CI Lint

CI Lint is the first step when GitLab reports an invalid configuration. It checks CI/CD content against GitLab's parser and configuration rules, helping catch errors before running a pipeline.

You can open CI Lint from the project:

1. Open the GitLab project.
2. Go to **Build → Pipeline editor** or the **CI Lint** tool depending on your version's UI.
3. Paste or open the `.gitlab-ci.yml` content.
4. Run validation.
5. Read the first error and the location GitLab reports.
6. If the configuration uses `include`, inspect the merged YAML/configuration to see the configuration after merging.

Menu names and locations may vary by GitLab version. You can use the CI Lint API in automation if you need to validate configuration in CI or internal tools.

### What can CI Lint check?

- Whether the YAML can be parsed.
- Whether the CI/CD structure and keywords are valid according to GitLab.
- Certain job/stage references, `needs` relationships, and how `include` merges.
- Whether the configuration can create a pipeline in the test context, if an appropriate simulation mode is used.

### What does CI Lint not prove?

- It does not prove that scripts execute successfully.
- It does not prove that a Runner has the required tags, CPU, RAM, or permissions.
- It does not prove that an image/service exists or can be pulled.
- It does not verify that secrets, registries, networks, or cloud credentials work.
- It does not prove that the pipeline is secure or that tests are high quality.

Therefore, a passing CI Lint result is a necessary condition for the configuration, but you still must run the pipeline and inspect logs after fixing.

## 3. Example: Valid YAML but GitLab Rejects the Stage

Consider this configuration:

~~~yaml
stages:
  - build
  - test
  - deploy

unit_test:
  stage: testing
  script:
    - npm test
~~~

This is valid YAML. However, the `unit_test` job declares stage `testing`, whereas the `stages` list only has `build`, `test`, and `deploy`. GitLab cannot find stage `testing`, so it cannot create the pipeline.

Fix by using the correct stage name:

~~~yaml
stages:
  - build
  - test
  - deploy

unit_test:
  stage: test
  script:
    - npm test
~~~

Stage names must match exactly, including uppercase/lowercase. If `stages` is not declared, GitLab uses the default stage order. A job can omit the `stage` field and run in the `test` stage by default; however, when a project defines its own `stages`, use a name present in that list.

### Stage checklist

- Does the job declare `stage`?
- Is the stage name in the `stages` list?
- Are there any typos or case differences?
- Was `stages` modified by an `include` or inherited configuration?
- Does any job reference a stage that was removed or renamed?

## 4. `needs` and Dependency Graph Errors

`needs` creates dependencies between jobs so the pipeline can run as a graph instead of waiting only for the entire previous stage to finish. An incorrect reference or invalid relationship can cause GitLab to reject the configuration.

### Referenced job does not exist

~~~yaml
build_app:
  stage: build
  script:
    - ./ci/build.sh

test_app:
  stage: test
  needs:
    - build_application
  script:
    - ./ci/test.sh
~~~

The job is declared as `build_app`, but `needs` references `build_application`. GitLab cannot find a job with that name.

Fix:

~~~yaml
test_app:
  stage: test
  needs:
    - build_app
  script:
    - ./ci/test.sh
~~~

### Dependent job excluded from pipeline by `rules`

A job can be included in the pipeline while the job it needs is excluded by `rules`, `only/except`, or `workflow` conditions. When a dependency is optional depending on the pipeline source, use `needs:optional` if that matches the flow's intent.

~~~yaml
build_preview:
  stage: build
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/build-preview.sh

publish_preview:
  stage: deploy
  needs:
    - job: build_preview
      optional: true
  script:
    - ./ci/publish-preview.sh
~~~

`optional: true` allows the pipeline to remain valid when `build_preview` is not created. However, if the build job is mandatory for publishing, marking it `optional` can hide a design flaw. Only use it when the job can genuinely be absent in certain pipeline types.

If all dependencies in `needs` are optional and none are created, the job can run immediately as if it had no dependencies. Check this to avoid publishing without required artifacts.

### Check stage ordering

`needs` typically links jobs in earlier stages or the same stage to form a DAG. Do not use `needs` to depend on a job in a later stage. If you want a job to run without waiting for prior stages, you can use `needs: []` when there are truly no dependencies.

### Check for dependency cycles

The following example creates a cycle:

~~~yaml
job_a:
  stage: test
  needs: [job_b]
  script: ./ci/a.sh

job_b:
  stage: test
  needs: [job_a]
  script: ./ci/b.sh
~~~

`job_a` waits for `job_b`, and `job_b` waits for `job_a`. Neither job can start. Draw the dependency graph and ensure `needs` relationships do not form cycles.

### Distinguish `needs` and `dependencies`

- `needs` defines execution order and can control which jobs artifacts are downloaded from.
- `dependencies` controls which jobs from previous stages artifacts are downloaded from in the stage-based model.

Do not mix both mechanisms arbitrarily in the same job. If using `needs`, explicitly declare `artifacts: true/false` for each dependency when you need to control artifact downloads.

## 5. `workflow:rules` and Job `rules` Errors

`workflow:rules` decides whether a pipeline is created at all. Job-level `rules` decide whether a job is added to the pipeline and with what `when` behavior.

These two layers can cause a pipeline not to appear or a critical job to be missing even though YAML is valid.

### Workflow excludes all pipeline sources

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      when: never
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: never
~~~

If no rule allows the pipeline and there is no matching default rule, GitLab may not create a pipeline for the event occurring. Identify the sources that need support: push, merge request, schedule, tag, trigger, or cross-project pipeline.

Example allowing merge requests and the default branch:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
~~~

This is only an example. A project needs to add rules for tags or schedules if those flows are part of the release process.

### Job does not appear even though pipeline was created

~~~yaml
deploy_staging:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == "develop"'
  script:
    - ./ci/deploy-staging.sh
~~~

The job is only created when the branch is `develop`. If the pipeline runs on a merge request or tag, the job may not appear. This is not a YAML error; it is the result of `rules` conditions.

When debugging:

1. Check `CI_PIPELINE_SOURCE`.
2. Check `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, and variables used in expressions.
3. Inspect rule order; GitLab applies the first matching rule.
4. Check `when` and `allow_failure` in the matching rule.
5. Check whether `workflow:rules` permits pipeline creation.

### Manual jobs and `allow_failure`

A job with `when: manual` can be created and wait for a user to trigger it. If a mandatory job before deploy has `allow_failure` misconfigured, the pipeline may proceed or wait differently than expected. Read the job status in the pipeline graph and check `when`/`allow_failure` at the right configuration level.

## 6. `extends`, `default`, and `include` Errors

Pipelines can inherit configuration from hidden jobs or included files. When YAML is valid but a template does not exist, `extends` is invalid, or merging produces unexpected values, GitLab reports a configuration error.

### `extends` references a non-existent template

~~~yaml
unit_test:
  extends: .node_test
  stage: test
  script:
    - npm test
~~~

If there is no `.node_test` job/template in the current file or loaded includes, GitLab cannot apply the inherited configuration.

Example template:

~~~yaml
.node_test:
  image: node:22
  before_script:
    - npm ci

unit_test:
  extends: .node_test
  stage: test
  script:
    - npm test
~~~

Hidden job names start with a dot and do not create standalone jobs themselves. They provide configuration for other jobs to inherit.

### Understanding configuration merging

When using `extends`, GitLab performs a reverse deep merge according to its rules. Hashes/maps may be merged by key, whereas certain array values such as `script`, `before_script`, `rules`, or `tags` can be replaced by the value in the last inheriting layer rather than appended as expected.

Example:

~~~yaml
.base:
  before_script:
    - echo "prepare"
  script:
    - echo "base command"

build:
  extends: .base
  before_script:
    - echo "custom prepare"
  script:
    - ./ci/build.sh
~~~

The `build` job uses the arrays declared directly on the job. If you need to keep the template's commands, organize templates cleanly or use YAML anchors/`!reference` per syntax supported by GitLab.

### Include fails to load

Common causes:

- Wrong local path or file does not exist.
- Included project does not exist or GitLab lacks read permission.
- Included branch/tag/ref does not exist.
- Remote URL is unreachable or returns non-YAML content.
- Template uses keywords incompatible with the current GitLab version.

Check the include source and ref. For critical templates, pin an immutable ref or reviewed version rather than a continuously changing branch.

### Viewing merged YAML

When a configuration has multiple includes, do not read only the main `.gitlab-ci.yml`. Open the merged YAML/configuration in the Pipeline editor or CI Lint to see the merged result. Check:

- Are any jobs defined with duplicate names?
- What are the final `default`, `variables`, `stages`, and `workflow`?
- Does `extends` pick up the right template?
- Were `rules`/`script` unexpectedly replaced?
- Did an include overwrite or add a job with the same name?

## 7. Data Type and Keyword Placement Errors

A YAML parser may accept a structure, yet GitLab requires a specific type for each keyword.

### `script` must use a format supported by GitLab

Incorrect example:

~~~yaml
build:
  stage: build
  script:
    command: npm run build
~~~

`script` is not an arbitrary map. Use a string or a list of commands:

~~~yaml
build:
  stage: build
  script:
    - npm run build
~~~

### `variables` should have string values

~~~yaml
variables:
  ENABLE_CACHE: "true"
  RETRY_COUNT: "2"
  DEPLOY_REGION: "ap-southeast-1"
~~~

CI/CD variables are passed into jobs as strings. Quote boolean-like or numeric values to express intent clearly and avoid differences in how parsers interpret scalars.

### Keywords at the right level

Some keywords are valid at the root level, others at the job level. For example, `stages` and `workflow` are pipeline-level configurations; `script`, `stage`, and `needs` are job attributes. Putting the right name at the wrong level can prevent GitLab from recognizing the configuration as intended.

~~~yaml
stages:
  - test

unit_test:
  stage: test
  script:
    - npm test
  variables:
    NODE_ENV: "test"
~~~

Do not put `script` at the root expecting to share it across all jobs. If you want default configuration, consider `default:before_script` or a hidden job combined with `extends`.

## 8. `artifacts`, `cache`, and `dependencies` Errors

`artifacts`/`cache` keywords have their own structure. Valid YAML does not guarantee paths or job relationships are correct.

### Wrong or non-existent artifact path

~~~yaml
build:
  stage: build
  script:
    - npm run build
  artifacts:
    paths:
      - build-output/
~~~

If the build command produces `dist/` instead of `build-output/`, the job may succeed without uploading the expected artifacts. This is usually a runtime or path-logic error, not a schema error. Check the actual output in the workspace and the artifact upload log.

### Job needs artifact but does not download it

~~~yaml
package:
  stage: package
  needs:
    - job: build
      artifacts: true
  script:
    - ./ci/package.sh dist/
~~~

Confirm the `build` job declares the right artifact path and the `package` job pulls artifacts from the right pipeline. If using `needs`, check `artifacts: true/false` according to intent.

### Cache `key` and `paths`

Cache is not an artifact and is not guaranteed to always be present. Wrong cache `paths` configuration can prevent cache from being saved or restored; you usually need to check cache logs and the Runner filesystem. Builds must still succeed when the cache is empty.

## 9. `image`, `services`, and `environment` Errors

Some configurations are accepted by GitLab, yet the job fails when executed by the Runner.

### Image does not exist or cannot be pulled

~~~yaml
test:
  image: registry.example.com/ci/node-test:22
  script:
    - npm test
~~~

If the registry requires authentication, the Runner lacks read permission for the image, or the tag does not exist, the job can fail before running `script`. Check the image reference, registry credentials, certificates, and network.

### Service alias or readiness

~~~yaml
integration_test:
  image: alpine:3.20
  services:
    - name: postgres:16
      alias: db
  script:
    - ./ci/wait-for-db.sh db:5432
    - ./ci/integration-test.sh
~~~

GitLab may create the job with the service, yet the application still fails if it uses a hostname other than the alias, the service is not ready yet, or the credentials/database name are wrong. Check service logs and the readiness mechanism rather than only checking YAML.

### Environment name and URL

`environment:name` records the deployment environment; `environment:url` provides the link. A configurationally valid URL does not guarantee DNS, ingress, or the application is working. If using a dynamic URL via a dotenv report, check that the report is generated properly and the variable name matches `environment:url`.

## 10. `parallel` and `matrix` Errors

`parallel` and `parallel:matrix` multiply the number of jobs. The configuration may be syntactically valid YAML, yet the matrix may use invalid variables, declare unexpected combinations, or generate duplicate job names.

Example:

~~~yaml
test_matrix:
  stage: test
  parallel:
    matrix:
      - NODE_VERSION: ["20", "22"]
        DATABASE: ["postgres", "mysql"]
  script:
    - ./ci/test.sh
~~~

This example creates four jobs for the combinations of `NODE_VERSION` and `DATABASE`. When debugging:

- Check that matrix variable names are valid per GitLab rules.
- Check that value lists are non-empty and properly typed.
- Check that generated job names do not collide with other jobs.
- Check that `needs` references the right jobs or uses appropriate matrix dependency syntax.
- Check that total jobs do not exceed pipeline/project/instance limits.

If you only want to split a job into N instances without variables, use `parallel: N`. If you need variable combinations, use `parallel:matrix` and inspect the pipeline preview after changes.

## 11. Debugging Workflow from the First Error to a Working Pipeline

When GitLab reports `.gitlab-ci.yml` is invalid, follow this order to avoid changing too many things at once:

1. **Preserve the exact error message:** record the message, file, and line GitLab points out.
2. **Check YAML parsing:** fix indentation, quotes, colons, or YAML structure first.
3. **Run CI Lint:** confirm whether remaining errors belong to GitLab configuration.
4. **Inspect merged YAML:** expand `include` and `extends` configurations.
5. **Check root keywords:** `stages`, `workflow`, `default`, `variables`, `include`.
6. **Check each job:** name, `stage`, `script`, `image`, `services`, `rules`, `needs`.
7. **Check dependency graph:** jobs exist, no cycles, and no references to unintentionally excluded jobs.
8. **Check data types:** maps/lists/strings match the keyword's schema.
9. **Simulate pipeline:** select the appropriate pipeline source/ref if CI Lint or Pipeline editor supports simulation.
10. **Run a test pipeline:** confirm jobs are created and a Runner can execute them.
11. **Read job logs:** if configuration is valid yet a job fails, switch to runtime investigation.
12. **Keep diffs small:** fix one group of errors, re-lint, and record results before continuing.

Do not simultaneously change stages, rules, Runner tags, and images before knowing where the error lies. Small diffs help isolate the cause and avoid masking the original configuration error.

## 12. Common Error Lookup Table

| Message / Symptom | Common Cause | How to Fix |
|---|---|---|
| `chosen stage does not exist` | Job uses an undeclared or misspelled stage. | Compare `stage` against the `stages` list. |
| `undefined need` or needed job does not exist | Job name in `needs` is wrong or the job is not created. | Check job names and `rules`; use `optional: true` only when the dependency is genuinely optional. |
| Job does not appear in pipeline | `rules`, `only/except`, or `workflow:rules` excludes the job/pipeline. | Check pipeline source, ref, and rule order. |
| `extends` cannot find parent | Hidden job/template was not included or name is wrong. | Check `include` and template names in merged YAML. |
| `include` fails to load | Wrong project/file/ref/URL or access permission. | Verify include source and read permissions. |
| `script config should be a string or a nested array` | `script` uses the wrong type or overly nested structure. | Use a string or an array of valid commands. |
| Job is created but artifacts are missing | Wrong artifact path or files were not created. | Check actual output and `artifacts:paths`. |
| Job cannot pull image | Wrong image/tag, registry auth, CA, or network error. | Check image reference and registry access permissions. |
| Cannot connect to service | Wrong alias, port, readiness, or credentials. | Check service logs, alias, and wait-for-service logic. |
| Pipeline not created due to `workflow` | No rule matches the current pipeline source. | Add intentional rules for push/MR/tag/schedule to support. |
| Matrix generates unexpected jobs | Matrix variables or value combinations differ from expectations. | Check preview, variable names, and job limits. |
| YAML lint passes but job fails | Runtime error after Runner picks up job. | Read job log and check executor/dependencies. |

Exact messages may differ by GitLab version. Prioritize CI Lint messages and the project's merged configuration rather than searching only for a generic error string online.

## 13. Hands-on Example: Fixing a Pipeline with Multiple Configuration Errors

Consider the following configuration:

~~~yaml
stages:
  - build
  - test
  - deploy

build_app:
  stage: compile
  script:
    command: npm run build

unit_test:
  stage: test
  needs:
    - build_application
  script:
    - npm test

deploy:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
  script:
    - ./ci/deploy.sh
~~~

A YAML parser can read the structure above, yet GitLab cannot create a proper pipeline because:

1. `build_app` uses stage `compile`, which is not in `stages`.
2. `build_app`'s `script` is a map, not a string or list of commands.
3. `unit_test` references `build_application`, while the actual job is named `build_app`.

A fixed version:

~~~yaml
stages:
  - build
  - test
  - deploy

build_app:
  stage: build
  script:
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

unit_test:
  stage: test
  needs:
    - job: build_app
      artifacts: true
  script:
    - npm test

deploy:
  stage: deploy
  needs:
    - job: build_app
      artifacts: true
    - job: unit_test
      artifacts: false
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./ci/deploy.sh dist/
~~~

After fixing, run CI Lint and inspect the merged YAML. Next, run the pipeline on a test branch to confirm `dist/` is actually generated, `unit_test` receives the right artifacts if needed, and `deploy` only runs on the default branch. If the test script does not need build artifacts, you can decouple the dependency or adjust the test command to match project structure; do not keep `needs` solely to use newer syntax.

## 14. Preventing Configuration Errors

To reduce errors before merging:

- Use Pipeline editor/CI Lint when modifying `.gitlab-ci.yml`.
- Keep job structures consistent and use reviewed templates.
- Pin include refs for critical templates.
- Name stages and jobs clearly, avoiding duplicates.
- Check rules for push, merge request, tag, and schedule.
- Use `needs` only when dependencies are clearly defined.
- Store artifacts at the right paths and verify build outputs.
- Separate sensitive environment configurations from ordinary test jobs.
- Review merged YAML when using `include` or `extends`.
- Test configurations on a branch or test project before applying broadly.

## 15. Self-Check

**Scenario 1:** The YAML parser reports success, yet CI Lint reports the job uses a non-existent `package` stage. Which error layer is this?

Answer: GitLab CI/CD configuration error. YAML is valid, but the job's stage name is not in the `stages` list.

**Scenario 2:** The `deploy` job is in the pipeline, but `build_app` does not appear. `deploy` uses `needs: [build_app]`. What should you check?

Answer: Check `rules`/`only`/`except` and `workflow` for `build_app`. If `build_app` can be absent by design, use `needs:optional` only when `deploy` remains valid without build output. If the build is mandatory, fix the conditions so the build job is created.

**Scenario 3:** CI Lint passes, yet the job reports `no such file or directory: dist/`. Where is the error?

Answer: Configuration passed lint; the error is at runtime or in build/artifact logic. Check whether the build command creates `dist`, the working directory, and `artifacts:paths`.

**Scenario 4:** The main file has no `.node_test` job, yet `unit_test` extends `.node_test`. Where should you look?

Answer: Check `include` and merged YAML to confirm whether the template was loaded, the ref is correct, and the parent name matches.

**Scenario 5:** No pipeline appears when opening a merge request, while push pipelines still run. Which component should you check?

Answer: Check whether `workflow:rules` allows `CI_PIPELINE_SOURCE == "merge_request_event"`, as well as job rules and MR pipeline configuration.

**Scenario 6:** The pipeline is created, yet two jobs both write to a staging environment and overwrite each other. Is this a YAML error?

Answer: No. This is a runtime design/synchronization issue. Use `resource_group` to serialize jobs affecting the same resource and check `rules` to prevent unexpected deployments.

When YAML is valid yet GitLab cannot create a pipeline, inspect CI/CD schema and semantics: `stage`, job references, `rules`, `include`, `extends`, and data types. Once the pipeline is created, move to job logs and the Runner to investigate runtime errors. Distinguishing these three layers properly helps fix issues quickly, minimize unnecessary changes, and keep the pipeline aligned with the project's release workflow.

## References

- [GitLab: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [GitLab: CI Lint](https://docs.gitlab.com/ci/yaml/lint/)
- [GitLab: CI Lint API](https://docs.gitlab.com/api/lint/)
- [GitLab: Pipeline editor](https://docs.gitlab.com/ci/pipeline_editor/)
- [GitLab: needs keyword](https://docs.gitlab.com/ci/yaml/needs/)
- [GitLab: Include configuration](https://docs.gitlab.com/ci/yaml/includes/)
- [GitLab: CI/CD expressions and rules](https://docs.gitlab.com/ci/jobs/job_rules/)

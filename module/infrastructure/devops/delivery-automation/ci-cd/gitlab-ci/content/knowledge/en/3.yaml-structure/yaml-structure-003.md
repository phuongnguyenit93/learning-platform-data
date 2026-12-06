# Defining Jobs and Naming to Avoid Keyword Conflicts

In GitLab CI/CD, each job is a unit of work described by a top-level key in `.gitlab-ci.yml` and a group of YAML properties nested beneath that key. Job names allow GitLab to identify tasks, display statuses and logs in the UI, and let other jobs reference them when needed.

When writing configurations, you must distinguish job names from top-level configuration keywords reserved by GitLab. If you use a reserved keyword as a job name, GitLab may interpret that entry as pipeline configuration rather than an executable task. This lesson explains the structure of a job, how to choose clear names, and how to avoid common naming conflicts.

## 1. YAML Structure of a Job

The `.gitlab-ci.yml` file is a YAML document. At the top level, the file contains pipeline configuration entries and job definitions. A typical job looks like this:

```yaml
job-name:
  stage: build
  script:
    - echo "Starting build"
    - echo "Build completed"
```

In this example:

- `job-name` is the job name, declared as a top-level YAML key.
- `stage` is a job property specifying which phase the job belongs to.
- `script` is a job property containing the commands that GitLab Runner will execute.
- The `stage` and `script` lines are indented under the job name to show that they belong to that job's configuration.

The job name and its properties reside at two different levels. This is critical when reading or editing YAML: incorrect indentation can turn a property into a top-level entry, causing GitLab to interpret the configuration differently than intended.

Complete example with two jobs:

```yaml
stages:
  - build
  - test

compile-app:
  stage: build
  script:
    - echo "Compile application"

unit-tests:
  stage: test
  script:
    - echo "Run unit tests"
```

Here, `stages` is a top-level configuration declaring stage order. `compile-app` and `unit-tests` are also at the top level, but they are the names of two jobs. Each job's properties are indented beneath its respective name. GitLab runs the job in the `build` stage before the `test` stage according to the declared order.

## 2. Distinguishing Configuration Keywords from Job Names

GitLab CI/CD has top-level configuration keywords that control how pipelines are created and executed. Some common keywords are:

| Keyword | Role at Top Level |
| --- | --- |
| `stages` | Declares the list and order of stages. |
| `variables` | Declares default environment variables for the pipeline. |
| `workflow` | Defines conditions for creating the pipeline. |
| `include` | Loads configuration from other files or projects. |
| `default` | Declares default settings for jobs. |
| `image` | Declares the default image for job environments. |
| `services` | Declares default companion services for jobs. |
| `before_script` | Declares commands run before each job's `script`. |
| `after_script` | Declares commands run after each job's `script`. |
| `cache` | Declares default cache settings. |

These entries have dedicated meanings in GitLab configuration. For instance, `image` at the top level sets the default container environment; `variables` at the top level declares pipeline variables. They are not job names.

The following example has an `image` setting and a job named `build-container`:

```yaml
image: alpine:3.20

build-container:
  script:
    - echo "Building in Alpine"
```

GitLab recognizes `image` as a default configuration keyword and `build-container` as a job. If the goal is to create a job that checks an image, name it `check-container-image` or `build-container-image` instead of naming the job `image`.

The list of reserved keywords can change across GitLab versions and includes more items than the examples above. When choosing names, check the CI/CD keyword reference for your GitLab version and avoid using exact top-level keyword names as job names.

## 3. Choosing Clear and Stable Job Names

Job names appear in pipeline lists, job detail pages, and logs. Other configuration sections can also reference job names, such as `needs` for declaring dependency relationships. Therefore, names should describe both the action and the scope of work.

Useful conventions:

- Use names that express an action and target, such as `compile-app`, `lint-source`, `unit-tests`, or `publish-image`.
- Follow a consistent convention across the entire repository, such as lowercase letters with hyphens `-` separating words.
- Add context when there are multiple variants, such as `test-linux`, `test-windows`, `deploy-staging`, and `deploy-production`.
- Keep names short enough to read easily in the UI, yet specific enough to distinguish tasks.
- Avoid overly generic names like `job1`, `step2`, `run`, or names that do not reflect actual work.
- Avoid using top-level configuration keyword names such as `image`, `stages`, `variables`, or `workflow`.

Examples of improving names:

| Unclear Name | Clearer Name |
| --- | --- |
| `job1` | `compile-backend` |
| `test` | `unit-tests-api` |
| `deploy` | `deploy-staging` |
| `cache` | `warm-dependency-cache` |
| `image` | `build-container-image` |

`build`, `test`, or `deploy` can still be valid job names when they do not collide with reserved keywords; they are also commonly used stage names. However, to prevent readers from confusing a job name with a stage name, prefer names that clearly describe the action when a pipeline has many tasks.

## 4. Avoiding Conflicts Between Job Names and Reserved Keywords

Never use an exact top-level configuration keyword as a job name. For example, `variables` is used by GitLab to declare variables; if you want a job that validates variables, name it `validate-variables`:

```yaml
variables:
  APP_ENV: "test"

validate-variables:
  script:
    - echo "APP_ENV is configured"
```

In this configuration, `variables` is the pipeline variable declaration section. `validate-variables` is the job that executes commands. Having both entries at the top level is valid because they have two distinct names and purposes.

Some safe naming options by purpose:

| Configuration Keyword | Possible Job Name |
| --- | --- |
| `image` | `check-container-image` |
| `services` | `test-with-database-service` |
| `stages` | `validate-stage-order` |
| `variables` | `validate-variables` |
| `include` | `check-included-config` |
| `workflow` | `verify-pipeline-workflow` |
| `cache` | `warm-dependency-cache` |

Do not try to rename standard configuration keywords. Keep the keywords defined by GitLab intact and simply choose a different name for the job created by your project.

## 5. YAML Rules for Naming

A job name is a key in a YAML document, so YAML syntax also affects how the name is parsed. Simple names like `compile-app` can be written directly. If a name contains spaces or characters with syntactic meaning in YAML, wrap the name in quotes so YAML treats the entire text as a string.

For example:

```yaml
"release:production":
  stage: deploy
  script:
    - echo "Deploy production release"
```

The name `release:production` is quoted so the colon stays part of the job name instead of being interpreted by YAML as a key-value separator. Although naming this way is possible, lowercase with hyphens is usually easier to read and less error-prone.

In addition, keep the following in mind:

- Use spaces for YAML indentation, not tabs.
- Properties such as `stage`, `script`, `rules`, and `artifacts` must be nested inside the job if they describe that job's specific configuration.
- Do not declare duplicate job keys in the same YAML document. Two independent jobs must have two different names.
- Avoid using special YAML values such as `true`, `false`, `null`, or `nil` as unquoted job names, because YAML may interpret them as boolean or null values instead of strings.
- Do not include `#` in an unquoted name if the remainder could be interpreted by YAML as a comment.

Incorrect configuration due to indentation:

```yaml
compile-app:
stage: build
script:
  - echo "Compile application"
```

In this example, `stage` and `script` are not indented under `compile-app`, so the structure no longer properly represents a job with two properties. The correct configuration is:

```yaml
compile-app:
  stage: build
  script:
    - echo "Compile application"
```

## 6. Hidden Jobs Used as Configuration Templates

GitLab supports configuration entries whose names start with a dot (`.`). These are **hidden jobs**: GitLab does not add them to the pipeline as standalone executable jobs. Hidden jobs are commonly used as templates for other jobs to inherit configuration via `extends`.

For example:

```yaml
.test-template:
  image: alpine:3.20
  before_script:
    - echo "Prepare test environment"

unit-tests:
  extends: .test-template
  stage: test
  script:
    - echo "Run unit tests"
```

`.test-template` is a hidden template configuration. `unit-tests` is an executed job that inherits settings from the template. Leading dots are intentionally different from normal job names; never start a name with a dot merely for decoration if you want the job to appear and run in the pipeline.

When using `extends`, name templates to reflect their role, such as `.node-job-template`, `.docker-build-template`, or `.test-template`. Executable jobs should have distinct names describing specific tasks.

## 7. Reviewing Job Structure and Naming

Before committing, review the following points:

1. Each executable job has a distinct name that describes its task.
2. Job names do not collide with GitLab's top-level configuration keywords.
3. Job names are at the top level; job properties are indented at the proper level.
4. Each job's `stage` value matches a declared stage or a GitLab default stage.
5. Regular jobs have a `script` containing commands valid for the Runner environment.
6. References to job names elsewhere in the configuration, such as `needs`, are updated if a job name changes.

You can use CI Lint in GitLab to check syntax and configuration validity. CI Lint helps catch many structural and keyword errors, though it does not replace running the pipeline on a Runner to verify that commands in `script` execute properly.

## 8. Hands-On Practice

Create a `.gitlab-ci.yml` file with two jobs, `compile-app` and `unit-tests`, belonging to the `build` and `test` stages respectively. Add the `variables` keyword at the top level to declare `APP_ENV`, then create a `validate-variables` job to print a message verifying the variable. Observe how top-level entries and jobs coexist in the same YAML document.

Next, try renaming `validate-variables` to `variables` and use CI Lint to observe the conflict with the configuration keyword. Restore the name `validate-variables`, then change `compile-app` to a quoted name containing a colon, such as `"build:backend"`. Validate the configuration again and confirm GitLab recognizes the job name as a string.

Finally, create a hidden job `.test-template` containing an `image` or `before_script`, then have `unit-tests` inherit from it using `extends`. Run the pipeline and confirm that the hidden job does not appear as a separate executable job, while `unit-tests` still runs with the inherited configuration.

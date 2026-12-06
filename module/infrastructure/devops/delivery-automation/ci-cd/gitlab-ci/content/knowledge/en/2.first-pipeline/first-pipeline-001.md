# Preparing the Project, Sample Source Code, and an Available Runner

A GitLab CI/CD pipeline needs source code to process and a runner that can pick up and execute jobs. Before writing multiple jobs in `.gitlab-ci.yml`, prepare a small testable project, push the source code to GitLab, and confirm that a runner is allowed to run pipelines for that project.

In the **First Pipeline** chapter, this lesson belongs to the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module and focuses on hands-on GitLab CI/CD pipeline design using `.gitlab-ci.yml`. This is the preparatory step for building jobs, stages, and rules, and then expanding to building, testing, packaging, managing artifacts, cache, and secrets, handling merge requests, and deploying safely to release environments. The sample project uses Node.js because it can run tests using built-in tools without installing third-party libraries. You can substitute another language once you understand how to prepare a project and a runner.

## Objectives

After this lesson, you can:

- Create a GitLab project and push sample source code to the main branch.
- Prepare the directory structure, test command, and dependency lockfile so the pipeline runs reproducibly.
- Distinguish between a GitLab project, GitLab Runner, and an executor.
- Check available runners, their active status, tags, and permission to run on the target branch.
- Choose a project configuration suitable for a runner using the Docker executor or the Shell executor.

## 1. Components to Prepare

A **GitLab project** is where the repository, commit history, CI/CD configuration, and pipeline results are stored. Whenever a matching event occurs, such as pushing a commit or creating a merge request, GitLab can create a pipeline from the `.gitlab-ci.yml` file in the repository.

**GitLab Runner** is the application that receives jobs from GitLab and executes the commands declared in each job. Runners can be managed at the instance, group, or project level. A runner only picks up jobs from the projects it is permitted to serve.

The **Executor** determines how the runner executes jobs. Two common types when getting started are:

| Executor | How it executes | What needs to be prepared |
| --- | --- | --- |
| Docker | Each job runs in a container based on the specified image | The runner host has Docker running; the image includes the required tools |
| Shell | Commands run directly on the machine where GitLab Runner is installed | The runner host must have Git, Node.js, npm, and the tools needed by the job pre-installed |

With the Docker executor, `image` in `.gitlab-ci.yml` can select an environment such as `node:24-alpine`. With the Shell executor, the `image` attribute does not create a container or install Node.js for you; the Node.js version installed on the runner host is used instead. Determine the executor before writing jobs to avoid pipelines waiting indefinitely or running in an environment missing required tools.

## 2. Create a GitLab Project

1. Sign in to GitLab and create a new project. Choose **Create blank project** to start with an empty repository.
2. Give it a recognizable name, for example `first-pipeline-demo`, and choose an appropriate namespace.
3. Choose the visibility level according to your team's policy. A private project works well for this exercise.
4. If you want to follow the repository clone workflow, create an empty project without initializing a README on GitLab. If the project already has an initial commit, clone that project instead of creating an independent local repository with a different history.
5. Copy the project's HTTPS or SSH clone URL to use when pushing source code to GitLab.

You need permission to push commits to the repository and permission to view the project's runner configuration. Creating or registering a dedicated runner may require higher privileges or assistance from an administrator, depending on your organization's GitLab policy.

## 3. Create the Sample Source Code Project

The example below builds a small calculator module and a test suite. Directory structure:

```text
first-pipeline-demo/
├── .gitignore
├── README.md
├── package.json
├── package-lock.json       # created after running npm install
├── src/
│   └── calculator.js
└── test/
    └── calculator.test.js
```

### Declare the project with `package.json`

```json
{
  "name": "first-pipeline-demo",
  "version": "1.0.0",
  "private": true,
  "type": "module",
  "engines": {
    "node": ">=22"
  },
  "scripts": {
    "test": "node --test"
  }
}
```

The project uses ES modules and Node.js's built-in test runner. The `scripts.test` field provides a unified command to run both on a developer's machine and on a runner. The `engines` field states the minimum Node.js version supported by the project; adjust it if a real application has different requirements.

### Write the source code in `src/calculator.js`

```javascript
export function add(left, right) {
  if (!Number.isFinite(left) || !Number.isFinite(right)) {
    throw new TypeError("Both operands must be finite numbers.");
  }

  return left + right;
}

export function greeting(name = "GitLab CI") {
  if (typeof name !== "string" || name.trim() === "") {
    throw new TypeError("Name must be a non-empty string.");
  }

  return `Hello, ${name.trim()}!`;
}
```

These two small functions are enough to demonstrate a pipeline fetching source code, running tests, and detecting errors. Input validation also creates clear passing and failing test cases.

### Write tests in `test/calculator.test.js`

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import { add, greeting } from "../src/calculator.js";

test("add sums two numbers", () => {
  assert.equal(add(2, 3), 5);
});

test("add rejects non-finite operands", () => {
  assert.throws(() => add(2, Number.NaN), TypeError);
});

test("greeting uses default name", () => {
  assert.equal(greeting(), "Hello, GitLab CI!");
});

test("greeting trims leading and trailing whitespace", () => {
  assert.equal(greeting("  Lan  "), "Hello, Lan!");
});

test("greeting rejects empty name", () => {
  assert.throws(() => greeting("   "), TypeError);
});
```

`node:test` discovers and runs tests declared with `test()`. `node:assert/strict` provides assertions and exception checks. Because these are built-in APIs, the project does not need any extra testing framework installed.

### Add `.gitignore` and `README.md`

Contents of `.gitignore`:

```gitignore
node_modules/
.env
.env.*
!.env.example
coverage/
```

Do not commit locally installed dependency directories or environment files containing private data. The `.env.example` file should contain only variable names and non-sensitive sample values.

Contents of `README.md`:

````markdown
# first-pipeline-demo

Sample project for practicing GitLab CI/CD.

## Requirements

- Node.js 22 or higher
- npm bundled with Node.js

## Installation and testing

```sh
npm install
npm test
```
````

### Test locally on the development machine

In the project directory, check the tool versions and run the tests:

```sh
node --version
npm --version
npm install
npm test
```

The `npm install` command generates `package-lock.json`. Commit this file alongside `package.json`; the pipeline can use `npm ci` to install the exact locked dependency tree. Although this project currently has no external dependencies, the lockfile ensures subsequent installation steps follow the same workflow as the project grows.

The expected result is that all five tests pass. If tests fail locally, fix them before moving to CI so it is easy to distinguish source code issues from runner environment issues.

## 4. Push the Source Code to GitLab

If you created an empty project on GitLab, clone the project and add the files above to the cloned directory:

```sh
git clone <PROJECT_URL>
cd first-pipeline-demo
```

After creating the files and running the tests, review what will be committed:

```sh
git status
git add .
git commit -m "chore: add sample project for GitLab CI"
git push -u origin main
```

Replace `<PROJECT_URL>` with the project's actual clone URL. If the repository's default branch has a name other than `main`, use that branch name in the push command. After pushing, open the repository on GitLab and confirm that `package.json`, `package-lock.json`, `src/`, and `test/` appear.

If you initialized the local repository first and then created the project on GitLab, add the remote using the project URL and push the main branch. When the GitLab project already has its own commits, synchronize the history before pushing; do not force push to overwrite commits in a shared repository.

## 5. Check Available Runners

Open the project's runner configuration page, usually located at **Settings > CI/CD > Runners** or **Build > Runners** depending on the GitLab UI. Check the following points:

1. **Runner assigned to the project:** an instance or group runner must be permitted to serve the project; a project runner must belong to this project.
2. **Active status:** the runner is online/active and the GitLab Runner service can connect to GitLab. The status can change if the runner machine stops or loses network connectivity.
3. **Tags:** if the runner has tags, the job must declare matching tags to be picked up by the runner. If the job has no `tags`, the runner must be configured to accept untagged jobs.
4. **Protected runner:** if the runner only runs on protected branches or protected tags, the branch/tag triggering the pipeline must meet that condition.
5. **Executor and tools:** the Docker executor needs Docker running on the runner host. The Shell executor needs Node.js and npm installed directly on the runner host.

GitLab may provide instance/shared runners for certain namespaces or service plans. If the project already has a suitable enabled runner, you can use it without installing your own. If no runner is available, ask an administrator or register a project runner following your organization's process.

### Register a self-managed project runner

Only perform this step if you are allowed to manage a runner machine and the project needs a dedicated runner:

1. On the project's runner page, create a project runner and configure tags, such as `node`. Choose whether it runs untagged jobs based on your team's policy.
2. GitLab displays a runner authentication token. Copy the token to register the runner on a machine with GitLab Runner installed.
3. For a runner machine using the Docker executor, ensure Docker Engine is installed and running. Run the registration command below on the runner machine itself; replace the URL with your organization's GitLab address and replace the placeholder string with the newly created token:

```sh
gitlab-runner register --non-interactive --url "https://gitlab.com" --token "glrt-REPLACE_WITH_RUNNER_AUTH_TOKEN" --executor "docker" --docker-image "node:24-alpine" --description "first-pipeline-node-runner"
```

For GitLab Self-Managed, replace `https://gitlab.com` with your organization's instance URL. If you want to use the Shell executor, choose `shell` as the executor and pre-install Node.js 22 or higher along with npm on the runner host; no Docker image needs to be specified.

The runner token is an authentication credential. Do not put the token into the repository, `.gitlab-ci.yml`, README, logs, or public screenshots. Store the token in an appropriate secrets manager and grant access only to necessary runner administrators. Because a runner executes code provided by the repository, restrict which projects are allowed to use the runner and do not grant special privileges such as privileged mode if jobs do not require them.

After registering, return to GitLab and confirm that the runner appears in the list, is assigned to the project, and is in an active state. If the runner has the `node` tag, note that exact tag to declare it in the job.

## 6. Run a Readiness Verification Pipeline

Once the repository and runner are ready, you can add `.gitlab-ci.yml` at the root directory to confirm that GitLab assigns the job to the runner and the project runs tests successfully.

With the **Docker executor**, use a Node.js image so the job has a consistent environment:

```yaml
stages:
  - verify

test:
  stage: verify
  image: node:24-alpine
  script:
    - node --version
    - npm ci
    - npm test
```

If the runner requires tags, add `tags` to the job and use the exact tag configured on the runner:

```yaml
  tags:
    - node
```

With the **Shell executor**, omit `image` and ensure Node.js/npm are installed on the runner host:

```yaml
stages:
  - verify

test:
  stage: verify
  script:
    - node --version
    - npm ci
    - npm test
```

The two configurations above are alternatives; do not combine Docker's `image` into a Shell configuration. If the runner is configured to run untagged jobs, you can omit `tags`; if the runner only runs tagged jobs, you must declare the appropriate tag. Push `.gitlab-ci.yml` to the selected branch so GitLab creates a pipeline, then open **Build > Pipelines** and inspect the job status.

The job succeeds when the runner fetches the source code, the installation command completes, and all tests pass. This is a baseline check to confirm that the project, CI configuration, and runner can work together. Topics such as splitting into multiple stages, cache, artifacts, rules, CI/CD variables, and deployment will be configured as the pipeline evolves.

## 7. Troubleshooting Common Issues

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Job stays in `pending` state | No matching runner, mismatched tags, runner does not pick up untagged jobs, or runner only runs on protected branches | Check runners assigned to the project, job tags, the run-untagged-jobs option, and protected status |
| Runner offline | Runner service stopped, runner machine lost network connectivity, or cannot reach GitLab | Check the GitLab Runner service, network connectivity, and the runner's URL configuration |
| `node: command not found` | Node.js is missing on the Shell executor host, or the job is using a different executor than expected | Verify the executor; install Node.js on the Shell host or switch to a Docker executor with a Node.js image |
| `npm ci` reports missing or out-of-sync lockfile | `package-lock.json` was not committed or does not match `package.json` | Run `npm install` on the development machine, commit both files, and rerun the pipeline |
| Tests fail on CI but pass locally | Different Node.js version, operating system, or environment variables | Compare `node --version`, script commands, and the execution environment in the job log |

When you need to verify `.gitlab-ci.yml` syntax or structure, use GitLab's CI Lint before investigating the runner. CI Lint detects YAML/CI configuration errors; it does not prove that the runner is online or that the job will succeed.

## 8. Completion Checklist

- [ ] The GitLab project is created and has a defined main branch.
- [ ] The repository contains source code, tests, `package.json`, and `package-lock.json`.
- [ ] `npm test` runs successfully on the development machine.
- [ ] The required files are committed and pushed to GitLab.
- [ ] The project has at least one suitable, active runner permitted to pick up jobs.
- [ ] Tags, protected branches, and the executor have been verified against the job configuration.
- [ ] The verification pipeline ran successfully on GitLab.

Once you complete the checklist, you have a testable project and a runner ready to execute jobs. This is the foundation for continuing to design pipelines with jobs, stages, rules, artifacts, and cache in the next steps.

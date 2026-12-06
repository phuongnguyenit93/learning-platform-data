# Registering a Runner Using the Workflow and Token Appropriate for Your Version

GitLab Runner is the program that receives jobs from GitLab and executes them in a configured environment. Installing Runner on a machine only creates the capability to execute jobs; for GitLab to assign work to that machine, you must register the Runner with the appropriate GitLab instance, project, or group.

The registration workflow has evolved across GitLab versions. The current workflow creates the Runner in the UI or API first, then uses a **runner authentication token** to link the GitLab Runner program to the created Runner. The legacy **runner registration token** is deprecated and may be disabled. Choosing the right token and CLI flags prevents registration errors while preserving Runner ownership and operational scope.

## 1. Distinguishing Token Types

Multiple tokens exist across CI/CD with different purposes. Do not use them interchangeably:

| Token type | Purpose | How to identify and use |
|---|---|---|
| Runner authentication token | Authenticates the Runner with GitLab when polling jobs from the queue. | New token, typically prefixed with glrt-; passed with the --token flag. |
| Runner registration token (legacy) | Registers a new Runner under the old workflow at instance, group, or project scope. | Legacy scoped token; passed with --registration-token when the legacy workflow is still enabled. |
| CI_JOB_TOKEN | Grants limited permissions to a running job to access specific GitLab resources. | Issued by GitLab when a job starts; not used to register a Runner. |

The runner authentication token is stored in the Runner configuration, usually the config.toml file. The Runner uses this token to authenticate when polling GitLab for jobs to execute. Once the Runner picks up a job, the job environment can use CI_JOB_TOKEN within the permission scope supported by GitLab; the job does not need and should not receive the runner authentication token.

Treat the runner authentication token as a secret that controls the Runner. Anyone holding the token can register another Runner manager for the same Runner and potentially cause that machine to receive project source code and jobs. Never place the token in repositories, .gitlab-ci.yml, logs, screenshots, or publicly shared documents.

## 2. Choosing the Workflow by GitLab Version

GitLab has transitioned from registration tokens to a create-first, register-second workflow:

| Version or situation | Recommended handling |
|---|---|
| GitLab 16.x and versions supporting the new workflow | Create a project, group, or instance runner in the UI/API to obtain a runner authentication token. This is the recommended workflow. |
| GitLab 17.0 and later | Legacy registration tokens may be disabled by administrators or group owners. Use runner authentication tokens for new registrations. |
| GitLab 17.0+ where the organization still enables legacy registration | You may still encounter the old workflow during migration; use it only when an administrator confirms it remains enabled. |
| GitLab 20.0 per current documentation roadmap | Registration tokens and certain legacy configuration parameters are scheduled for removal. Migrate to runner authentication tokens before upgrading to this version. |
| Runners registered prior to upgrading GitLab to 17.0 | Existing runners continue to operate; the change primarily affects registering new Runners. |

GitLab Runner must also be compatible with the GitLab server version. Registration request format changes introduced in GitLab Runner 15.0 can prevent a Runner from communicating with older GitLab versions. Before registering, check the installed version:

~~~sh
gitlab-runner --version
~~~

Verify GitLab server and GitLab Runner version compatibility against the documentation for the version you operate. If a Self-Managed server is on an older version, do not automatically install the latest Runner without verifying compatibility; either upgrade the server or choose a compatible Runner version per your administrator's plan.

## 3. Choosing Runner Scope

Before creating a Runner, determine which projects are allowed to use that execution machine:

| Scope | Who can use it | When to choose |
|---|---|---|
| Project runner | The project attached to the Runner. | Machine has configuration or access permissions dedicated to a single project. |
| Group runner | Projects and subgroups belonging to the group. | Multiple projects share a pool of machines with similar configuration. |
| Instance runner | Groups and projects across the GitLab instance, depending on settings. | Shared Runner infrastructure operated by administrators. |

Permission to create a Runner depends on scope. Typically, a Maintainer can create a project runner; an Owner can create a group runner; an instance runner requires administrator privileges. If the create Runner button is not visible, check your account role and the organization's runner registration policy.

## 4. Preparing the Machine and Executor

Before registering, prepare the Runner machine and decide on the executor. The executor is the environment the Runner uses to run each job.

| Executor | Requirements and characteristics |
|---|---|
| shell | Executes commands directly on the Runner host. Requires build/test tools pre-installed. Jobs can access resources under the Runner account's permissions. |
| docker | Requires a working Docker Engine and Runner access to the Docker daemon. Each job runs inside the selected container image. |
| kubernetes | Requires a cluster and Kubernetes access permissions configured for the Runner. Jobs run inside pods. |

For trial projects, the Docker executor helps isolate job environments from most software on the host. The Shell executor is simple, but job commands run directly on the machine; use it only for trusted projects and source code. Do not enable privileged mode or grant broader Docker socket access than actually needed.

Install GitLab Runner according to the operating system and deployment method supported by your organization. Runners are typically placed on machines separate from the GitLab server. If running the Runner program itself inside Docker, mount a persistent configuration directory into the container so config.toml is not lost when the container is recreated.

After installation, verify the version and help command of the exact binary:

~~~sh
gitlab-runner --version
gitlab-runner register --help
~~~

Administrative commands must be run in the right execution mode. On Linux, registering a Runner that runs as a system service typically requires sudo; if run in user mode, configuration is saved under the current user account. Do not register under one account and start the service under another without specifying the exact configuration file.

## 5. Creating a Runner in GitLab and Obtaining the Authentication Token

The recommended workflow starts in the GitLab UI. For example, for a project runner:

1. Open the project that needs to use the Runner.
2. Go to **Settings > CI/CD** and expand the **Runners** section.
3. Click **Create project runner**.
4. Select the operating system where GitLab Runner is installed.
5. Specify tags so jobs can select the right Runner. If you want the Runner to accept jobs without tags as well, enable **Run untagged jobs**.
6. Add a description to identify the machine or its purpose. Review additional configuration options, such as restricting the Runner to protected refs if required.
7. Click **Create runner** and follow the instructions displayed for your chosen OS and executor.
8. Copy the runner authentication token while GitLab displays it.

For a group runner, navigate to the group, open **Build > Runners**, and select **Create group runner**. The creator needs the Owner role in the group. For an instance runner, an administrator opens **Admin > CI/CD > Runners** and creates an instance runner.

GitLab displays the token only briefly during the registration step. Transfer the token directly into a secrets vault or a secure terminal session on the Runner machine. Do not store it in project configuration files. After registration, the token is written to the Runner's config.toml.

## 6. Registering with a Runner Authentication Token

The new token typically has the glrt- prefix. Use the **--token** flag to pass this token to the registration command.

Linux example with the Docker executor:

~~~sh
sudo gitlab-runner register \
  --non-interactive \
  --url "https://gitlab.example.com" \
  --token "$RUNNER_AUTHENTICATION_TOKEN" \
  --executor "docker" \
  --docker-image "alpine:3.22" \
  --description "project-docker-runner"
~~~

Replace the URL with the base address of your GitLab instance. For GitLab.com, use https://gitlab.com; for Self-Managed, use the instance URL without appending a project path. The RUNNER_AUTHENTICATION_TOKEN variable must be loaded securely into the session before running the command. Do not leave placeholder values in production and never print the token value to the terminal.

In the new workflow, configure scope, tags, protected status, untagged job acceptance, and supported Runner attributes when creating the Runner in the UI or API. Several legacy flags such as --tag-list, --run-untagged, --locked, and --access-level are no longer applied in the legacy way when using an authentication token.

You can also run the command interactively:

~~~sh
sudo gitlab-runner register
~~~

Follow the prompts for your installed GitLab Runner version: enter the GitLab instance URL, runner authentication token, and executor. If using the Docker executor, enter an appropriate default job image. Prompts and UI steps may vary slightly across Runner versions; follow the instructions shown by GitLab during Runner creation and verify the result using gitlab-runner list.

On Windows, open PowerShell or Command Prompt as Administrator when installing or managing the Windows service, then run gitlab-runner.exe register following the instructions on the GitLab screen. For a Runner running in Docker, use the same volume directory mounted at installation so the registration command writes configuration where the Runner service reads it.

## 7. Legacy Workflow with Registration Token

The legacy workflow uses a scoped token at instance, group, or project level with the **--registration-token** flag:

~~~sh
sudo gitlab-runner register \
  --non-interactive \
  --url "https://gitlab.example.com" \
  --registration-token "$RUNNER_REGISTRATION_TOKEN" \
  --executor "docker" \
  --docker-image "alpine:3.22" \
  --description "legacy-project-runner" \
  --tag-list "docker,linux" \
  --run-untagged "false" \
  --locked "true" \
  --access-level "not_protected"
~~~

Use this example only when an administrator confirms that registration tokens remain enabled for the target scope. In GitLab 17.0 and later, instance administrators or group owners can disable the legacy workflow. Current GitLab documentation marks registration tokens and several legacy flags as deprecated, with removal planned for GitLab 20.0. Therefore, use the legacy example only to understand older systems or support an environment during transition; all new setups should use runner authentication tokens.

Do not confuse the two flags. --token is for the runner authentication token; --registration-token is for the legacy registration token. Passing a runner authentication token to --registration-token triggers legacy compatibility handling in GitLab Runner. In that mode, legacy flags such as --locked, --access-level, --run-untagged, --tag-list, --paused, --maximum-timeout, and --maintenance-note are ignored; those attributes must be set when creating the Runner in the UI or API.

When upgrading GitLab, audit automation that still uses --registration-token and migrate to the new flow before the server version drops legacy support. Do not assume registration tokens continue working just because an existing Runner is still running.

## 8. Verifying After Registration

Once registration completes, GitLab Runner saves a configuration entry in config.toml. In Linux system mode, the file is usually at /etc/gitlab-runner/config.toml. If using user mode or a custom container volume, the path depends on the installation. This file contains authentication credentials; restrict read permissions and do not include its contents in support logs.

Run the following commands on the Runner machine:

~~~sh
sudo gitlab-runner list
sudo gitlab-runner verify
sudo gitlab-runner status
~~~

- list displays the Runners configured on the machine.
- verify checks whether the Runner can connect to GitLab.
- status checks the service state if the Runner is installed as a service.

A successful verify command does not prove the service is actively polling and executing jobs. Open **Build > Runners** or **Settings > CI/CD > Runners** to confirm the Runner appears and shows as online. Then run a test pipeline with matching tags:

~~~yaml
runner_smoke_test:
  stage: test
  image: alpine:3.22
  tags:
    - docker
  script:
    - echo "Runner picked up and executed the job"
~~~

The tags in the job must match the Runner's tags. If the Runner only accepts tagged jobs and the job declares no tags, the job may remain pending. If the Runner only serves protected refs, pipelines on unprotected branches or tags cannot use that Runner either.

## 9. Protecting Tokens and the Runner Machine

A Runner can read source code and execute scripts from repositories. Thus, protecting the Runner machine is just as important as protecting the token:

- Grant project runners only to the projects that need them; choose group or instance runners when there is a clear sharing rationale.
- Do not use the shell executor for projects accepting untrusted source code or merge requests.
- Separate Runners handling untrusted jobs from Runners with access to production environments or secrets.
- Use protected Runners for jobs restricted to protected branches/tags and verify the corresponding protection rules.
- Restrict permissions of the service account and access to the Docker daemon, Kubernetes credentials, host filesystem, and internal network.
- Protect config.toml, never commit it, and do not copy tokens into logs or unnecessary CI variables.
- If a token is exposed, revoke or rotate it per Runner governance procedures, then update configuration on the affected machines.

Runner authentication tokens may be rotated automatically by GitLab depending on instance policy. If an organization runs multiple Runner managers sharing one configuration and encounters issues after rotation, check each manager's status and update the token according to the documentation for your GitLab version.

## 10. Troubleshooting Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| 410 Gone - runner registration disallowed | Legacy registration token flow has been disabled at the instance, group, or project level. | Create the Runner in the UI/API and register using a runner authentication token with --token. |
| Check registration token | Wrong token, expired token, or token belongs to a different scope. | Verify instance URL, token scope, and permission to create Runners. On GitLab 17.0+, switch to the new token. |
| Runner registered but shows offline | Service is not running, machine cannot reach GitLab, or URL configuration is wrong. | Check gitlab-runner status, service logs, DNS, proxy, TLS, and firewall. |
| Runner online but job stays Pending | Tags do not match, Runner rejects untagged jobs, Runner is paused, or job runs on an unprotected ref. | Compare tags on job and Runner; check run untagged, paused, and protected settings. |
| Docker command fails | Docker daemon is not running or Runner lacks permission to access the daemon. | Check Docker Engine, service account permissions, and Docker executor configuration. |
| Runner cannot communicate with older GitLab server | Runner version is incompatible with the server's registration request format. | Choose a compatible GitLab Runner version or upgrade the GitLab server as planned. |
| Registration succeeded but service reads different config | Registered in user mode while service runs in system mode, or Docker config volumes differ. | Identify the active config path and run register/list/verify in the same mode as the service. |

When reporting errors, note the GitLab server version, GitLab Runner version, executor, Runner scope, and error message. Never send tokens or the full config.toml when asking for support; redact sensitive values before sharing logs.

## 11. Hands-On Exercise

1. Create a project runner in a test project, add the tag docker, and disable running untagged jobs.
2. On a machine with Docker Engine, check the GitLab Runner version and register using a runner authentication token via the --token flag.
3. Run gitlab-runner list, gitlab-runner verify, and check the service status. Confirm the Runner is online in the GitLab UI.
4. Create a job with the docker tag, run a simple command, and observe the log to confirm the Runner executed the job.
5. Remove the tag from the job or replace it with a non-matching tag, observe the pending state, and then restore the matching tag.
6. Review the legacy workflow notes, identify conditions under which legacy registration tokens are rejected, and explain why they should not be used for new setups.

## 12. Self-Check

- [ ] I can distinguish between a runner authentication token, a runner registration token, and CI_JOB_TOKEN.
- [ ] I know why GitLab server and GitLab Runner versions must be checked before registration.
- [ ] I choose the right project, group, or instance runner scope.
- [ ] I know how to create a Runner in GitLab and obtain the new token prefixed with glrt-.
- [ ] I use --token for authentication tokens and recognize --registration-token as the legacy workflow.
- [ ] I understand that tags, protected, and run untagged attributes must be configured properly during Runner creation.
- [ ] I know how to verify a Runner using list, verify, service status, and a test job.
- [ ] I protect tokens, config.toml, and execution machines from untrusted source code.

## References

- [GitLab Docs: Registering runners](https://docs.gitlab.com/runner/register/)
- [GitLab Docs: Migrating to the new runner registration workflow](https://docs.gitlab.com/ci/runners/new_creation_workflow/)
- [GitLab Docs: Manage runners](https://docs.gitlab.com/ci/runners/runners_scope/)
- [GitLab Docs: GitLab Runner commands](https://docs.gitlab.com/runner/commands/)
- [GitLab Docs: Configure runners](https://docs.gitlab.com/ci/runners/configure_runners/)

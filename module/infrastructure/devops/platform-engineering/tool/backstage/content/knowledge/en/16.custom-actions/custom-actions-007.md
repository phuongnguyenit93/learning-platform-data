# Controlling Logs, Sensitive Data, and Returned Outputs

## Learning Objectives

After this lesson in the **Custom actions** chapter, you will be able to:

1. Distinguish backend logs, Scaffolder task events, and audit events.
2. Design input/output schemas so custom actions accept and publish only necessary data.
3. Write structured logs using `ctx.logger` without exposing tokens, passwords, personal data, or internal payloads.
4. Use `ui:field: Secret`, `environment.secrets`, and permission tags to protect sensitive information.
5. Return results via `ctx.output` and consume outputs in subsequent steps.
6. Control who can read tasks, task logs, parameters, steps, and execute actions.
7. Design error messages, retries, and audit trails that support investigation without leaking secrets.

In the **DEVOPS_BACKSTAGE** module, custom actions extend Scaffolder to connect to internal systems, provision cloud resources, create repositories, or call DevOps APIs. These actions frequently handle credentials and data that may be persisted in task history, logs, or outputs. Therefore, controlling logs, sensitive data, and returned outputs is an integral part of action design rather than an afterthought added after an integration is running.

## 1. Three Data Surfaces to Manage

When a Scaffolder task runs, data can appear in several places. Three key surfaces serve different purposes:

```mermaid
flowchart TB
  USER["Developer submits template"]
  TEMPLATE["Template parameters / steps"]
  ENGINE["Scaffolder task engine"]
  ACTION["Custom action handler"]
  LOGGER["Backend logger<br/>ctx.logger"]
  TASK["Scaffolder task events<br/>steps, logs, outputs"]
  AUDIT["Audit events<br/>create, read, cancel, stream"]
  OUTPUT["Step outputs<br/>ctx.output"]
  UI["Task page / template output"]
  NEXT["Later template steps"]
  USER --> TEMPLATE
  TEMPLATE --> ENGINE
  ENGINE --> ACTION
  ENGINE --> TASK
  ACTION --> LOGGER
  ACTION --> OUTPUT
  OUTPUT --> TASK
  OUTPUT --> NEXT
  TASK --> UI
  TEMPLATE --> AUDIT
  TASK --> AUDIT
```

| Surface | Purpose | Example |
| --- | --- | --- |
| **Backend logs** | Investigating backend and custom action operational failures | Action started, normalized error code, processing duration |
| **Scaffolder task events/logs** | Displaying step progress and results to authorized users | Step running, log message, step output |
| **Audit events** | Recording access and actions for compliance auditing | Task creation, task read, log streaming, retry, cancel, dry run |

Do not treat these three surfaces as a single log sink. The backend logger helps operations diagnose issues; task events are recorded by the task engine to track workflow progress; audit events trace who interacted with Scaffolder. Each surface requires appropriate retention periods, read permissions, and content rules.

## 2. Designing Input and Output Schemas Before Writing the Handler

Custom actions are created using `createTemplateAction` from `@backstage/plugin-scaffolder-node`. The schema defines what data the action accepts and what data it can publish.

Example action provisioning a namespace:

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { type z } from 'zod/v3';

export const createNamespaceAction = () =>
  createTemplateAction({
    id: 'acme:namespace:create',
    description: 'Creates a namespace for a service.',
    schema: {
      input: {
        name: z =>
          z.string().min(3).max(40).regex(/^[a-z][a-z0-9-]*$/),
        ownerRef: z =>
          z.string({ description: 'Catalog owner entity reference' }),
        environment: z =>
          z.enum(['development', 'staging', 'production']),
      },
      output: {
        namespace: z => z.string(),
        resourceUrl: z => z.string().url(),
        requestId: z => z.string(),
      },
    },
    async handler(ctx) {
      // Implementation is added below.
    },
  });
```

In this design:

- `input` includes only the fields the action genuinely needs to perform its job.
- `output` includes only the results needed by the template or user downstream.
- Outputs never declare tokens, passwords, private keys, HTTP authorization headers, or entire API responses.
- `name` is constrained by length and regex to reject invalid names.
- `environment` uses an enum to restrict values to permitted environments.

### Keeping Outputs Small and Stable

An action may call an external system and receive a very large object back. Never dump that entire object into `ctx.output`. Select a few meaningful fields such as a resource ID, a credential-free URL, and a request ID for troubleshooting.

| Data received from external system | Should it be returned via `ctx.output`? | Reason |
| --- | --- | --- |
| `namespace` or `resourceId` | Yes | Downstream steps need to reference the resource |
| UI URL without tokens | Yes, if needed by users | Allows opening the result |
| Request/correlation ID | Optional | Aids failure investigation |
| Access token or refresh token | No | Authentication secret |
| HTTP `Authorization` header | No | Could grant access to systems |
| Raw API response | Usually no | May contain internal metadata or personal data |
| Error stack trace | No | Can expose internal structure |

The output schema gives the action a clear contract while telling template authors which fields are available via `steps.<stepId>.output`.

## 3. Safe Logging with ctx.logger

Inside the handler, `ctx.logger` provides a `LoggerService` to log operational events. Log meaningful events at appropriate severity levels and include searchable fields without placing secrets into logs.

### What Should Be Logged?

- Action name and current business step.
- Template name or environment if non-sensitive.
- Created resource ID, provided the ID is not a credential.
- Normalized error code and retryability status.
- Processing duration, resource counts, and correlation/request IDs.
- Overall success/failure outcome.

### What Must Never Be Logged?

- Entire `ctx.input` or full configuration objects.
- Tokens, passwords, API keys, cookies, private keys, or secrets.
- HTTP request/response headers.
- User payloads that may contain personal data or sensitive business data.
- URLs containing credentials in query parameters.
- Raw exceptions if the message or response body may contain sensitive data.

Example:

```ts
async handler(ctx) {
  const { name, ownerRef, environment } = ctx.input;

  ctx.logger.info('Starting namespace provisioning', {
    name,
    environment,
  });

  try {
    const result = await namespaceClient.create({
      name,
      ownerRef,
      environment,
    });

    ctx.output('namespace', result.name);
    ctx.output('resourceUrl', result.consoleUrl);
    ctx.output('requestId', result.requestId);

    ctx.logger.info('Namespace provisioning completed', {
      namespace: result.name,
      requestId: result.requestId,
    });
  } catch (error) {
    const failureCode = classifyProvisioningError(error);

    ctx.logger.error('Namespace provisioning failed', {
      name,
      environment,
      failureCode,
    });

    throw new Error(
      'Namespace provisioning failed (' + failureCode + ').',
    );
  }
}
```

`classifyProvisioningError` is a module-internal helper mapping library/API errors into safe error codes such as `INVALID_REQUEST`, `ACCESS_DENIED`, `RATE_LIMITED`, or `UPSTREAM_UNAVAILABLE`. Never log `error.message`, response bodies, or request configs directly without knowing what they might contain.

### Choosing Log Levels

| Level | When to use | Example |
| --- | --- | --- |
| `debug` | Development troubleshooting details without sensitive payloads | Execution branch, record counts |
| `info` | Normal operationally significant events | Starting/completing namespace provisioning |
| `warn` | Notable conditions where the action can still proceed | Retrying due to rate limit |
| `error` | Action failed and requires investigation | Target system rejected the request |

The backend logger may attach plugin metadata to query logs by source. `backend.logger.level` controls the log level; the `LOG_LEVEL` environment variable can override the configured level depending on version. Do not enable broad `debug` logging in production if logs risk capturing excessive data.

In the current custom action context, `ctx.logger` is a `LoggerService`. The old `logStream` field has been removed; do not assume calling `ctx.logger.info` automatically creates a task event log displayed on the Task page. The task event stream and backend logs are separate surfaces. If a dedicated user-facing log stream is needed, design and control it explicitly while keeping secrets out of its contents.

## 4. Protecting Secrets in Forms and Templates

Not every string entered by a user is ordinary data. Scaffolder provides the `Secret` field to protect secret values.

### Using ui:field: Secret

When a parameter declares `ui:field: Secret`, its value is referenced via `secrets.*` rather than `parameters.*`.

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: deploy-service
  title: Deploy service
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Deployment details
      required:
        - serviceName
      properties:
        serviceName:
          title: Service name
          type: string
        deployToken:
          title: Deployment token
          type: string
          ui:field: Secret
  steps:
    - id: deploy
      name: Deploy service
      action: acme:deployment:create
      input:
        serviceName: ${{ parameters.serviceName }}
        token: ${{ secrets.deployToken }}
```

Secret values are not accessible via `parameters.deployToken`. Scaffolder protects secrets from REST endpoints and automatically masks them in logs. Secrets are also hidden from plain display in the review step. Masking is an additional safeguard; never log secrets, partial secrets, or values derived from secrets.

Do not use `ui:widget: password` as a substitute. That configuration does not provide the same protections; use the `Secret` field extension.

### Using Backend-Configured Secrets

For shared environment credentials, configure `scaffolder.defaultEnvironment.secrets` and access them via `environment.secrets.*` in Templates:

```yaml
scaffolder:
  defaultEnvironment:
    secrets:
      DEPLOYMENT_API_TOKEN: ${DEPLOYMENT_API_TOKEN}
      REGISTRY_PASSWORD: ${REGISTRY_PASSWORD}
```

In the Template:

```yaml
steps:
  - id: deploy
    name: Deploy service
    action: acme:deployment:create
    input:
      token: ${{ environment.secrets.DEPLOYMENT_API_TOKEN }}
```

Secrets in `defaultEnvironment` are resolved from environment variables, exist only during backend action execution, and are automatically masked in logs. They never appear in the frontend form. Use your deployment environment's secret manager or secret injection to supply values; never write real credentials into `app-config.yaml` or Git.

### Do Not Confuse Secrets with Default Parameters

`defaultEnvironment.parameters` is for non-secret default configuration values, such as regions or registry names. `defaultEnvironment.secrets` is for credentials. Never put tokens in `parameters` simply because an action needs to read that value.

## 5. Restricting Who Can Read Sensitive Parameters and Steps

Secret masking prevents values from leaking in supported surfaces. In some workflows, you must also control who is allowed to view a parameter or step at all.

Templates support tagging via `backstage:permissions`:

```yaml
parameters:
  - title: Service details
    properties:
      serviceName:
        type: string
      internalDescription:
        type: string
    backstage:permissions:
      tags:
        - secret
steps:
  - id: provision
    name: Provision resource
    action: acme:namespace:create
    input:
      name: ${{ parameters.serviceName }}
    backstage:permissions:
      tags:
        - secret
```

The `secret` tag only marks the data/step so a policy can distinguish it. The tag itself does not enforce access control. The permission policy must handle `templateParameterReadPermission` and `templateStepReadPermission` and apply corresponding conditions to hide tagged sections from unauthorized users.

This is useful when templates have internal parameters, operational metadata, or steps restricted to the Platform team. Check the permission APIs and package exports of your installed Backstage version; related permissions may be marked alpha.

## 6. Controlling Who Can Read Tasks and Task Logs

Task history can contain repository names, resource IDs, outputs, and logs from actions. Accordingly, permissions to read tasks and permissions to cancel tasks must be designed separately.

Scaffolder provides permissions including:

| Permission | Purpose |
| --- | --- |
| `taskCreatePermission` | Allows creating tasks |
| `taskReadPermission` | Allows reading tasks and task events/logs |
| `taskCancelPermission` | Allows canceling tasks |
| `actionExecutePermission` | Controls which actions can be executed |
| `templateParameterReadPermission` | Controls ability to read parameters |
| `templateStepReadPermission` | Controls ability to read steps |
| `templateDryRunPermission` | Controls permission to submit inline dry-run templates |

Conceptual policy example: developers can read tasks they created, while Platform Admins can read all tasks. `taskReadPermission` can return a conditional decision using the `isTaskOwner` rule; `taskCancelPermission` is evaluated independently. That ensures someone granted read access does not automatically gain cancellation rights.

Task log/event APIs include both event streams and snapshots. Allowing users to read arbitrary tasks exposes outputs and logs from other people's workflows. Never grant `taskReadPermission` broadly merely to make the task list UI convenient.

### Restricting Actions and Inputs

`actionExecutePermission` can restrict action IDs. Policies can deny specific actions or constrain inputs by property. For instance, a user might be blocked from calling a repository-deletion action or prevented from passing sensitive values into a debug action.

Scaffolder action execution permissions complement target-system authorization. An action may be permitted to run in Backstage, yet the GitHub, Kubernetes, or cloud API must still authenticate credentials and enforce its own authorization.

## 7. Distinguishing Task Logs from Audit Events

The Scaffolder backend emits audit events for key operations. Major event groups include:

| Event | What is recorded |
| --- | --- |
| `template-parameter-schema` | Fetching a template's parameter schema |
| `action-fetch` | Fetching the list of installed actions |
| `task` + `create` | Creating a task |
| `task` + `list` / `get` | Listing tasks or reading task details |
| `task` + `cancel` | Canceling a task |
| `task` + `retry` | Retrying a failed task |
| `task` + `stream` / `events` | Accessing the task log stream or snapshot |
| `task` + `dry-run` | Creating a dry-run task |
| `task` + `execute` | Starting/completing real task execution |

Audit events provide an activity trail, not a store of raw inputs/outputs for debugging. For dry runs, audit metadata carries `isDryLog: true`; the `execute` event is not emitted for dry runs.

An audit event records that a request was sent in dry-run mode; it does not automatically prevent a custom action from calling external systems. Actions must declare `supportsDryRun: true` and inspect `ctx.isDryRun` before creating resources or executing side effects.

Combine audit events with task logs to answer two different questions:

- **Who did what?** Use the audit trail and identity records.
- **How did the action behave?** Use task events alongside scrubbed backend logs.

Set retention and access controls per organizational policy. Never write credentials into audit metadata in an attempt to improve traceability.

## 8. Returning Results with ctx.output

`ctx.output` sets output values for an action. These values are checked against `schema.output`, can be referenced by subsequent steps, and can be surfaced in the Template's `output` section.

Example:

```ts
schema: {
  input: {
    serviceName: z => z.string(),
  },
  output: {
    deploymentId: z => z.string(),
    dashboardUrl: z => z.string().url(),
  },
},
async handler(ctx) {
  const deployment = await deployService(ctx.input.serviceName);

  ctx.output('deploymentId', deployment.id);
  ctx.output('dashboardUrl', deployment.dashboardUrl);
}
```

In the Template, a subsequent step can consume them:

```yaml
steps:
  - id: deploy
    action: acme:deployment:create
    input:
      serviceName: ${{ parameters.serviceName }}
  - id: notify
    action: acme:notification:send
    input:
      deploymentId: ${{ steps.deploy.output.deploymentId }}
```

The `spec.output` section can display links or text to the user:

```yaml
output:
  links:
    - title: Open deployment dashboard
      url: ${{ steps.deploy.output.dashboardUrl }}
```

Only publish normalized URLs that contain no tokens in query strings. Never pass tokens, passwords, or internal data into `ctx.output`, because outputs can be persisted in task results and shown to anyone authorized to read the task.

### Outputs Should Be Metadata, Not Response Copies

| Result | How to return |
| --- | --- |
| Resource ID | `ctx.output('resourceId', id)` |
| UI URL | `ctx.output('resourceUrl', safeUrl)` |
| Normalized status | `ctx.output('status', 'created')` |
| Raw API response | Never return the full object; pick only required fields |
| Credentials or headers | Never return |
| User data unneeded by downstream steps | Omit from outputs |

## 9. Handling Errors Without Exposing Sensitive Data

Error messages must be clear enough for users to see what failed and what to do next, without exposing tokens, internal payloads, or stack traces.

Classify errors before returning them:

| Error category | User-appropriate message | Operational info safe to log |
| --- | --- | --- |
| Invalid input | Name or configuration is invalid | Validation code and affected field |
| Insufficient permissions | Account lacks permission for this operation | Permission code, target system, request ID |
| Resource already exists | Duplicate resource or cannot be created | Resource ID if safe to log |
| Rate limit | System is temporarily rate-limiting requests | HTTP status, `retry-after` |
| Upstream unavailable | Target system did not respond | Provider code, duration, correlation ID |
| Unexpected error | Unable to complete operation; contact Platform with task ID | Error class and safe failure code |

Never include the following in user-facing error messages:

- Stack traces.
- Raw response bodies from providers.
- Request headers or authorization context.
- SQL queries containing user data.
- Internal file paths or secret mount paths.
- Tokens, passwords, or URLs containing credentials.

To aid troubleshooting, return a safe request identifier so operations can locate corresponding logs. Avoid surfacing raw `error.message` when errors originate from external libraries and might contain sensitive details.

## 10. Task Recovery, Retries, and Idempotency

Scaffolder can recover tasks after a worker restart or crash if task recovery is enabled. When a task resumes, an action may be re-executed in certain situations. Therefore, actions creating external resources must be designed to be idempotent.

For example, a namespace-creation action can:

1. Use a stable idempotency key derived from task and operation.
2. Check whether the resource already exists before creating it.
3. Use an API supporting request idempotency if available.
4. Emit outputs only after the outcome is confirmed.
5. Avoid logging the idempotency key if it could act like a credential.

`ctx.checkpoint` can save the result of a completed operation so during task recovery the callback is skipped and the stored result is returned. Checkpoint keys must be unique within the task scope; if you change the structure of the returned value, change the key/version to avoid reading incompatible cached data.

Task recovery retains secrets until the task reaches a terminal state when this feature is enabled. Define retention periods for tasks and workspaces, task read permissions, and data purge procedures in line with organizational policy.

## 11. Complete Example: Deployment Action with Safe Logging and Output

The following example focuses on managing logs, secrets, and outputs. `deploymentClient` and `classifyError` are internal module dependencies/helpers, not built-in Backstage APIs.

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { type z } from 'zod/v3';

type Dependencies = {
  deploymentClient: {
    create(input: {
      serviceName: string;
      environment: string;
      token: string;
    }): Promise<{
      id: string;
      dashboardUrl: string;
      requestId: string;
    }>;
  };
};

export const createDeploymentAction = ({
  deploymentClient,
}: Dependencies) =>
  createTemplateAction({
    id: 'acme:deployment:create',
    description: 'Creates a deployment for a service.',
    schema: {
      input: {
        serviceName: z => z.string().min(3).max(40),
        environment: z =>
          z.enum(['development', 'staging', 'production']),
        token: z => z.string().min(1),
      },
      output: {
        deploymentId: z => z.string(),
        dashboardUrl: z => z.string().url(),
        requestId: z => z.string(),
      },
    },
    supportsDryRun: true,
    async handler(ctx) {
      const { serviceName, environment, token } = ctx.input;

      if (ctx.isDryRun) {
        ctx.logger.info('Dry run: deployment request validated', {
          serviceName,
          environment,
        });
        return;
      }

      ctx.logger.info('Starting deployment', {
        serviceName,
        environment,
      });

      try {
        const result = await deploymentClient.create({
          serviceName,
          environment,
          token,
        });

        ctx.output('deploymentId', result.id);
        ctx.output('dashboardUrl', result.dashboardUrl);
        ctx.output('requestId', result.requestId);

        ctx.logger.info('Deployment created', {
          serviceName,
          environment,
          deploymentId: result.id,
          requestId: result.requestId,
        });
      } catch (error) {
        const failureCode = classifyError(error);

        ctx.logger.error('Deployment failed', {
          serviceName,
          environment,
          failureCode,
        });

        throw new Error(
          'Deployment failed (' + failureCode + '). Contact the Platform team with the task details.',
        );
      }
    },
  });
```

A Template can pass the token via the secrets context:

```yaml
parameters:
  - title: Deployment
    required:
      - serviceName
      - environment
      - deploymentToken
      - deploymentToken
    properties:
      serviceName:
        type: string
      environment:
        type: string
        enum:
          - development
          - staging
          - production
      deploymentToken:
        title: Deployment token
        type: string
        ui:field: Secret
steps:
  - id: deploy
    name: Create deployment
    action: acme:deployment:create
    input:
      serviceName: ${{ parameters.serviceName }}
      environment: ${{ parameters.environment }}
      token: ${{ secrets.deploymentToken }}
output:
  links:
    - title: Deployment dashboard
      url: ${{ steps.deploy.output.dashboardUrl }}
```

This example logs the service name, environment, deployment ID, and request ID. The token is passed into the handler solely to call the target system; it is never logged or returned in outputs. In real deployments, the dashboard URL should have its host/protocol validated and any credential-bearing query strings stripped if the provider might return sensitive URLs.

## 12. Testing Logs, Secrets, and Outputs

Do not just verify that the action succeeds. Confirm that sensitive data never appears on any surface readable by users or operators.

### Testing Checklist

- [ ] Input schema rejects invalid names or environments.
- [ ] Secret fields render in protected form inside the form UI.
- [ ] Templates access secrets via `secrets.*`, not `parameters.*`.
- [ ] Backend action receives the secret and successfully calls the target system.
- [ ] Secrets do not appear in the review step, task logs, backend logs, audit metadata, or outputs.
- [ ] Action does not log the full `ctx.input` object.
- [ ] Success logs include resource ID/request ID without credentials.
- [ ] Failure logs contain only normalized failure codes.
- [ ] Output schema includes only fields needed by downstream steps or users.
- [ ] Task outputs contain no raw API responses or URLs with credentials.
- [ ] Users lacking `taskReadPermission` cannot read task logs.
- [ ] Users lacking permission to read secret-tagged parameters/steps cannot view them.
- [ ] Users unauthorized to execute sensitive actions are denied by policy.
- [ ] Custom action declares `supportsDryRun: true` and checks `ctx.isDryRun` before side effects; audit metadata marks dry-run.
- [ ] Retries/recovery do not create duplicate external resources.

### Test Case Matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| LOG-01 | Action succeeds | Start/finish logs and resource ID present |
| LOG-02 | Token is a secret parameter | Token is masked and absent from REST review |
| LOG-03 | Handler catches error containing token in message | Logs record only safe failure code |
| LOG-04 | Action calls `ctx.output` with resource URL | URL is displayed and usable in subsequent steps |
| LOG-05 | Action attempts to put token in output | Schema/test design catches and removes it |
| LOG-06 | Another user reads a user's task | Policy restricts access by task owner |
| LOG-07 | Another user reads a `secret`-tagged step | Policy hides the step |
| LOG-08 | User invokes a restricted action | `actionExecutePermission` denies |
| LOG-09 | Task retries after transient error | No duplicate resource created |
| LOG-10 | Task runs as dry run | No side effects and audit event carries dry-run flag |
| LOG-11 | Logger set to `info` | Debug details absent from production logs |
| LOG-12 | Dashboard URL contains query credentials | Output URL sanitized or withheld |

## 13. Common Design Mistakes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Logging the entire `ctx.input` | Can expose secrets and user data | Pick safe fields and log structured metadata |
| Using legacy password widget | Value lacks `Secret` field protections | Use `ui:field: Secret` |
| Accessing secrets via `parameters.*` | Wrong context; may leak values | Use `secrets.*` or `environment.secrets.*` |
| Placing tokens in `ctx.output` | Tokens may surface in task results | Return only IDs, clean URLs, and statuses |
| Returning raw exceptions | Exposes providers, endpoints, or internal responses | Normalize error codes and messages |
| Adding `secret` tag without policy | Tag alone does not hide parameters/steps | Handle read permissions in policy |
| Granting everyone read access to all tasks | Users can view logs/outputs of other workflows | Scope `taskReadPermission` by owner/role |
| Using one permission for reading and canceling tasks | Over-privileged access | Separate `taskReadPermission` and `taskCancelPermission` |
| Checking permissions only on the frontend | APIs can still be invoked directly | Enforce permissions on the backend |
| Non-idempotent actions | Retries can create duplicate resources | Use idempotency keys or checkpoints |
| Writing raw payloads to audit events | Creates extra copies of sensitive data | Audit metadata should record minimal details |

## 14. Hands-on Exercise

**Context:** The Platform team has a custom action `acme:deployment:create` to deploy services to Kubernetes. The action takes a service name, environment, and token; after deploying, it must return the deployment ID and dashboard URL.

**Requirements:**

1. Declare `schema.input` and `schema.output` using Zod.
2. Use `ui:field: Secret` for the token and reference it via `secrets.deploymentToken`.
3. Log start, completion, and errors via `ctx.logger` using only non-sensitive fields.
4. Never log full inputs, HTTP headers, raw responses, or stack traces.
5. Return the deployment ID, sanitized dashboard URL, and request ID via `ctx.output`.
6. Add `spec.output.links` so users can open the dashboard.
7. Tag a sensitive parameter/step with `backstage:permissions.tags` and configure the corresponding policy.
8. Restrict `taskReadPermission` so developers read only their own tasks while Platform Admins read all tasks.
9. Enforce `actionExecutePermission` for production deployments.
10. Test retries/recovery to verify no duplicate deployments are created.
11. Enable dry-run support for the action and verify the `ctx.isDryRun` branch does not call the deployment creation API.

**Completion criteria:** Secrets reach only the backend action; logs and task outputs contain no credentials; outputs have a schema containing only needed data; policies restrict tasks/steps/actions; errors are normalized; retries produce no duplicate side effects.

## 15. Self-Check Questions

1. How do backend logs, task events, and audit events differ in purpose?
2. Why should you never log the entire `ctx.input`?
3. How does `ui:field: Secret` change how a parameter is referenced?
4. Which context accesses secrets configured in `defaultEnvironment`?
5. Does the `secret` tag in `backstage:permissions` automatically hide a parameter or step?
6. What data does `taskReadPermission` protect?
7. Why should task read permissions and task cancel permissions be separated?
8. What data should `ctx.output` return and what should it avoid?
9. How does a `dry-run` audit event differ from an `execute` event?
10. Why must custom actions be idempotent when task recovery is enabled?

**Hints:** backend logger aids operations; task events display progress; audit events trace operations; `Secret` fields use `secrets.*`; `defaultEnvironment` uses `environment.secrets.*`; tags require a permission policy; `taskRead` governs reading tasks/logs; `taskCancel` is a separate permission; outputs hold only result metadata; dry-run is flagged separately; recovery can replay actions.

## References

- [Backstage – Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/) — `createTemplateAction`, input/output schemas, context, logger, and checkpoints.
- [Backstage – Scaffolder Node Changelog](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-node/CHANGELOG.md) — action context changes and removal of legacy `logStream`.
- [Backstage – Writing Templates: Using Secrets](https://backstage.io/docs/features/software-templates/writing-templates/) — `ui:field: Secret`, `secrets.*`, and secret masking.
- [Backstage – Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/) — `defaultEnvironment`, secrets, and task recovery.
- [Backstage – Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/) — task logs, secret tags, action execution, and permission policies.
- [Backstage – Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/) — event schema and audited task operations.
- [Backstage – Logger Service](https://backstage.io/docs/backend-system/core-services/logger/) — plugin logger and backend logging practices.
- [Backstage – Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/) — testing custom actions.
- [Backstage – Dry Run Testing](https://backstage.io/docs/features/software-templates/dry-run-testing/) — testing actions in dry-run mode.

The examples in this lesson are design blueprints. Permission exports, alpha APIs, task recovery, and logging mechanisms may vary by Backstage version; consult the documentation for your exact release and test in the corresponding environment before deploying.

# Distinguishing Status Inspection from External Mutating Operations

## 1. Purpose and Context

Backstage connects the developer portal to DevOps systems such as Git providers, CI/CD, Kubernetes, cloud platforms, observability, and incident management. From a Component page, a developer can inspect the latest build, deployment status, workload health, alerts, or release history. Some plugins also allow triggering pipelines, restarting workloads, scaling deployments, provisioning resources, or modifying configurations.

These two capability groups carry very different impacts. Reading status generally only queries data to help users make decisions. Executing mutating operations can incur costs, disrupt services, alter permissions, write data, or impact production. If a portal shares a single broad credential across both groups, a status-viewing page can inadvertently become a vector for unintended command execution.

This lesson from the **DevOps Integrations** chapter of `DEVOPS_BACKSTAGE` focuses on designing clear boundaries between:

- **Read/status:** reading statuses, logs, metrics, inventories, histories, and operation outcomes.
- **Mutation/action:** creating, updating, deleting, restarting, deploying, approving, triggering, cancelling, or changing configurations in external systems.

After completing this lesson, you will be able to:

1. Classify integrations by actual operational impact rather than relying solely on HTTP methods or plugin names.
2. Design read/status flows with read-only permissions and appropriate credentials.
3. Design controlled mutations through backend plugins or Scaffolder actions.
4. Distinguish authentication from authorization and enforce permissions by user, resource, environment, and action type.
5. Incorporate preview/dry-run, confirmation, auditing, idempotency, and asynchronous operation handling.
6. Test both status-reading flows and external mutation flows.

## 2. Classification by Impact

### 2.1. Status Inspection (`read/status`)

Read/status operations retrieve existing information and do not intentionally alter business state in the target system. Examples:

- Viewing workflow, build, test, and release statuses.
- Viewing Kubernetes Deployments, Pods, Events, ReplicaSets, and rollout statuses.
- Reading logs, metrics, traces, alerts, and dashboards.
- Viewing cloud resource inventories, quotas, health, and spend.
- Reading pull requests, commits, branches, issues, and deployment histories.
- Viewing incidents, change requests, and handling histories.
- Polling the status of a previously initiated operation.

Read/status operations can still expose sensitive data. Logs may contain personal data, internal hostnames, stack traces, or accidentally printed secrets. Read-only therefore does not mean public; authentication, authorization, data filtering, and access auditing remain necessary where appropriate.

### 2.2. Executing Changes (`mutation/action`)

Mutation/action operations alter data, configurations, permissions, or operational state in external systems. Examples:

- Triggering, retrying, or cancelling a pipeline.
- Deploying a release, rolling back, restarting, or scaling a workload.
- Creating/deleting namespaces, cluster resources, cloud resources, or databases.
- Merging pull requests, approving deployments, or creating release tags.
- Creating webhooks, updating repository settings, or modifying branch protections.
- Creating, acknowledging, resolving, or escalating incidents.
- Changing IAM roles, policies, secret references, or access grants.

Mutations can cause outages, generate spend, or introduce hard-to-reverse changes. They require explicit permissions, narrow scopes, intent confirmation, and full traceability.

### 2.3. The Same System Often Has Both Reads and Mutations

Do not label an entire integration as read-only or write-enabled. A single system typically exposes both categories of operations:

| Integration | Read/status | Mutation/action |
| --- | --- | --- |
| Git provider | Read repos, branches, PRs, commits, check statuses | Create repos, push, merge, tag, change settings |
| CI/CD | Read pipeline runs, logs, artifacts, job statuses | Trigger, retry, cancel runs, promote releases |
| Kubernetes | Read resources, events, rollouts, health | Apply, patch, scale, restart, delete |
| Cloud platform | Read inventory, health, quotas, costs | Provision, resize, change networking, delete |
| Observability | Read metrics, traces, logs, alerts | Acknowledge alerts, mute rules, modify dashboards/rules |
| Incident management | Read incidents, timelines, ownership | Create, assign, escalate, resolve incidents |
| Secrets/IAM | Read allowed metadata and rotation status | Rotate, revoke, grant, change policies |

An operation like `GET /deployments/:id/status` is typically a read. `POST /deployments/:id/restart` is a mutation. However, HTTP methods are merely technical signals; a poorly designed `GET` endpoint can still cause side effects. Classify operations by contract and impact, then enforce method allowlists as an extra layer of defense.

### 2.4. Reading Operation Status Is Not Starting an Operation

After triggering a deployment, the target system typically returns an operation ID or run ID. The portal needs a separate read flow to poll status:

- Trigger deployment: mutation, likely `POST`.
- Read deployment status: read, typically `GET`.
- Read deployment logs: read, though it may require separate permissions and redaction.
- Cancel deployment: mutation, likely `POST` or `DELETE` depending on the API.

Separating these operations ensures viewers can refresh the page repeatedly without accidentally triggering additional deployments.

## 3. Integration Architecture in Backstage

### 3.1. Status-Reading Flow

A frontend plugin can invoke external APIs in three common ways:

1. Call a public API directly from the browser if the API supports CORS and requires no secret backend credentials.
2. Use the Backstage proxy for simple pass-throughs, such as forwarding status-read requests to an existing API.
3. Build a dedicated backend plugin when handling credentials, normalizing responses, filtering data, enforcing permissions, or aggregating multiple upstreams.

Typical flow:

```mermaid
flowchart LR
    U["Developer"] --> F["Frontend plugin"]
    F --> B["Backstage backend / proxy"]
    B --> A["External DevOps API"]
    A --> B
    B --> F
    F --> U
```

The frontend should receive only the data needed for rendering. Tokens used to call upstreams stay on the backend or use appropriate delegated identities; never embed service tokens into frontend bundles, query strings, local storage, or browser logs.

### 3.2. Mutation Flow

Mutations should pass through a backend responsible for checking permissions and validating inputs, or through a Scaffolder workflow for standardized multi-step operations:

```mermaid
flowchart TD
    U["Developer selects action"] --> P["Preview / determine scope"]
    P --> C["Confirm intent"]
    C --> G["Backstage permission policy"]
    G -->|Deny| D["Reject and audit"]
    G -->|Allow| H["Backend plugin or Scaffolder action"]
    H --> V["Re-validate input and preconditions"]
    V --> X["External API"]
    X --> O["Operation ID / result"]
    O --> R["Read back status"]
    R --> A["Audit outcome"]
```

Hiding buttons in the UI improves clarity, but it does not protect backend endpoints. Users can still call APIs directly; therefore, authorization must be enforced server-side on every execution path.

### 3.3. Choosing Proxy vs. Backend Plugin

| Need | Suitable choice |
| --- | --- |
| Simple forwarding of read requests to an existing API | Backstage proxy with restricted `allowedMethods` |
| Data mapping, response filtering, field masking, or combining APIs | Backend plugin |
| Delegated user identity or resource-level permission checks | Backend plugin integrated with permission framework and credentials |
| Multi-step changes with logs, retries, and outputs | Scaffolder template/custom action |
| High-risk changes requiring approvals/change windows | Backend workflow with explicit approval or dedicated change-management system |

The proxy primarily forwards HTTP requests. It does not understand domain rules like "users may only restart services owned by their team" or "production deployments require an approved change ticket." Such rules must be enforced by backend plugins and upstream policies.

## 4. Designing Read-Only Integrations

### 4.1. Using Read-Scoped Credentials

For status flows, prefer:

- Tokens scoped strictly to reading statuses or viewing needed resources.
- Separate service accounts per integration rather than shared admin credentials.
- Scoping tokens to specific projects, namespaces, repositories, or environments.
- Separating log/secret-metadata read rights from general status read rights when sensitivity differs.
- Rotating credentials and tracking expiration dates.

If the upstream supports delegated user tokens, you can pass the user's identity so the upstream enforces what that user may read. When using a shared service token, Backstage must verify the user is allowed to view the resource before returning data.

### 4.2. Restricting HTTP Methods in the Backstage Proxy

The proxy backend supports `allowedMethods`. For endpoints used solely to view status, configuring `GET` rejects mutating methods like `POST`, `PUT`, `PATCH`, and `DELETE`:

```yaml
proxy:
  endpoints:
    '/deployment-status':
      target: https://deploy-api.internal.example.com/v1
      credentials: require
      allowedMethods:
        - GET
```

The frontend calls `/api/proxy/deployment-status/...` per the configured path mapping. `credentials: require` mandates Backstage user/service credentials on the request; it does not enforce per-resource permission policies, nor does it turn an upstream token into the user's identity.

If the upstream requires a service credential, avoid injecting a broad `Authorization` header into a shared proxy route by default, because any signed-in Backstage user could invoke that route directly. Prefer a backend plugin that enforces per-resource permissions and makes upstream requests with minimal scope. If you must inject a credential header in the proxy, restrict methods, routes, headers, and token privileges as tightly as possible.

### 4.3. Enforcing Per-Resource Read Permissions

For example, members of `payments-team` may view workload statuses in namespace `payments`, whereas other teams see only public services. The backend must:

1. Authenticate the caller's Backstage identity.
2. Resolve the target entity/resource reference.
3. Evaluate the permission policy or ownership rule.
4. Query the upstream only for authorized namespaces/projects.
5. Strip sensitive fields before returning the response.

Never let the frontend submit an arbitrary URL and have the backend proxy it verbatim. Doing so turns the portal into an open proxy or opens access to metadata services and unintended internal endpoints.

### 4.4. Caching and Status Freshness

Statuses can be cached to reduce upstream load, but you must define:

- TTL per data category.
- How the last-fetched timestamp is displayed.
- Manual refresh behavior.
- Handling of upstream timeouts or rate limits.
- Never using stale cached data to justify risky mutations.

For example, build status may be cached for tens of seconds, whereas production rollout status must be fetched fresh before deciding to roll back or restart. If the upstream fails, show "unknown / unable to refresh" alongside the last successful read time rather than assuming healthy state.

## 5. Designing Controlled Mutations/Actions

### 5.1. Authentication and Authorization Are Two Separate Steps

Authentication answers "who or which service sent this request?" Authorization answers "is that identity allowed to perform this operation on this resource?"

A request carrying a valid Backstage token is not automatically authorized to restart a production workload. Likewise, a service token with Kubernetes API rights does not mean every Backstage user should exercise those rights.

For every mutation, define the actor, resource, action, scope, and policy:

- Actor: which user, service, or automation initiated the action?
- Resource: which Component, repository, cluster, namespace, environment, or incident is affected?
- Action: restart, deploy, scale, delete, approve, or rotate?
- Scope: which environment, project, and how many resources?
- Policy: which role, group, ownership, change window, or approval permits the operation?

### 5.2. Enforcing Permissions on the Backend

The Backstage Permission Framework lets plugins declare permissions while a central policy returns `ALLOW`, `DENY`, or `CONDITIONAL`. Plugins must actively invoke the permission framework on the backend; configuring a policy without endpoint enforcement provides zero protection.

Never assume every backend endpoint automatically gets granular protection simply because the Permission Framework is installed. Plugins must declare permissions, run authorization checks, and be backed by configured policies; without enforcement, routes may remain accessible under backend defaults.

For a custom backend plugin:

1. Authenticate the request and extract the Backstage identity.
2. Construct a permission request for the operation/resource.
3. Call the permission service to obtain a decision.
4. If `DENY`, abort before touching the upstream.
5. If `CONDITIONAL`, evaluate conditions against the specific resource.
6. Only once permitted, retrieve credentials and call the external API.

Never rely on hiding a Deploy button or disabling a menu item on the frontend. Authorization must execute on the backend for requests from the UI, scripts, or any other client.

### 5.3. Using Scaffolder Permissions for Mutating Actions

Scaffolder integrates with the Permission Framework. You can control:

- `taskCreatePermission`: who can start tasks/templates.
- `actionExecutePermission`: who can run specific actions.
- `taskReadPermission`: who can view tasks and logs.
- `taskCancelPermission`: who can cancel tasks.
- `templateStepReadPermission` and `templateParameterReadPermission`: who can view tagged steps/parameters.

For instance, only production operators can run `acme:deploy:production`, while others can still run staging deploys:

```typescript
import { actionExecutePermission } from '@backstage/plugin-scaffolder-common/alpha';
import {
  createScaffolderActionConditionalDecision,
  scaffolderActionConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';

if (isPermission(request.permission, actionExecutePermission)) {
  if (isProductionOperator(user)) {
    return { result: AuthorizeResult.ALLOW };
  }

  return createScaffolderActionConditionalDecision(request.permission, {
    not: scaffolderActionConditions.hasActionId({
      actionId: 'acme:deploy:production',
    }),
  });
}
```

`isProductionOperator` is an organization-specific policy helper that must verify membership/roles from a trusted identity source. This example lets non-operators run other actions while blocking the production action. A production policy must also handle cases where a user lacks an identity or membership fails to load.

### 5.4. Separating Read Actions from Mutating Actions

Name actions to clearly communicate verb and impact:

| Action ID | Impact |
| --- | --- |
| `acme:deploy:getStatus` | Read: retrieve deployment status |
| `acme:deploy:getLogs` | Read: retrieve deployment logs |
| `acme:deploy:plan` | Read/preview: compute change plan without applying |
| `acme:deploy:apply` | Mutation: deploy a release |
| `acme:deploy:restart` | Mutation: restart a workload |
| `acme:deploy:rollback` | Mutation: roll back a release |

Never build a generic action taking an arbitrary `operation` string and running any command from user input. Dedicated actions keep policy rules precise, logs legible, and template reviews clear.

### 5.5. Delegated Identity vs. Service Identity

| Model | Advantages | Controls required |
| --- | --- | --- |
| Delegated user credential | Upstream sees the real actor and applies user permissions | Token scopes, consent, expiry, refresh, and secure credential forwarding |
| Backend service credential | Easier to manage; suited for automation and delegated tasks | Backstage must enforce per-user/resource policies; service account needs least privilege |

Do not assume custom actions always execute with the logged-in user's personal permissions. If an action uses a service credential, the upstream sees the service identity. Record the initiating user in Backstage audit logs and use delegated credentials whenever the upstream must enforce per-user access control.

### 5.6. Re-Validating Inputs and Preconditions

Before mutating, the backend must re-verify:

- Does the resource ID exist and belong to the expected project/namespace?
- Is the environment in the action's allowlist?
- Is the user authorized for this exact resource and operation type?
- Is the desired state valid and within quotas?
- Is the release/artifact approved and not revoked?
- Is the change request or maintenance window still valid?

Do not trust owner, namespace, cluster, environment, or URL fields submitted by the frontend when they can be derived from the Catalog or policy server. Validate inputs server-side and bind resources using verified identifiers.

## 6. Preview, Confirmation, and Execution

### 6.1. Showing the Scope of Changes Upfront

Before running a mutation, the portal should present:

- Affected resource and environment.
- Desired state and current state.
- Release, image, or config version.
- Number of impacted workloads or resources.
- Expected impact, downtime, or cost if applicable.
- Requester, change ID, and required approvals.

Previews should be generated via a read-only plan/diff API or backend logic. Never implement a preview by calling an apply endpoint and attempting to roll back.

### 6.2. Confirming High-Impact Operations

For high-impact changes, require explicit user confirmation referencing concrete details. Example:

```text
Action: Deploy release
Service: payment-api
Environment: production
Release: payment-api:2.4.0
Namespace: payments-prod
Change request: CHG-1842
Impact: replace image for Deployment payment-api

Enter service name to confirm: payment-api
```

Confirmation must be bound to the previewed payload. If the user changes the target, release, or environment after previewing, the backend must generate a fresh preview and require renewed confirmation.

### 6.3. Dry-Run Must Truly Produce Zero Side Effects

Scaffolder supports dry-runs for custom actions when `supportsDryRun: true` is declared and `ctx.isDryRun` is handled. During a dry-run:

- You may validate inputs and call read-only/plan APIs.
- You may emit outputs describing intended changes.
- Never call create/update/delete/restart/deploy endpoints.
- Never create webhooks, branches, tickets, or temporary resources in the target system unless explicitly designed as isolated test behavior.

Example custom action skeleton:

```typescript
export const deployAction = (client: DeployClient) =>
  createTemplateAction({
    id: 'acme:deploy:apply',
    supportsDryRun: true,
    schema: {
      input: {
        service: z => z.string(),
        environment: z => z.enum(['staging', 'production']),
        release: z => z.string(),
        changeRequestId: z => z.string(),
      },
      output: {
        operationId: z => z.string(),
        preview: z => z.string(),
      },
    },
    async handler(ctx) {
      const plan = await client.plan({
        service: ctx.input.service,
        environment: ctx.input.environment,
        release: ctx.input.release,
      });

      ctx.output('preview', plan.summary);

      if (ctx.isDryRun) {
        ctx.logger.info('Dry run validated; no deployment was started');
        return;
      }

      const apply = () =>
        client.apply({
          service: ctx.input.service,
          environment: ctx.input.environment,
          release: ctx.input.release,
          idempotencyKey: ctx.input.changeRequestId,
        });

      const result = ctx.checkpoint
        ? await ctx.checkpoint({
            key: 'deployment.apply.v1',
            fn: apply,
          })
        : await apply();

      ctx.output('operationId', result.operationId);
      ctx.logger.info('Deployment request accepted', {
        operationId: result.operationId,
        service: ctx.input.service,
        environment: ctx.input.environment,
      });
    },
  });
```

This is an illustrative skeleton; `DeployClient` and concrete types must be provided by your module. `changeRequestId` works as an idempotency key only if it uniquely identifies a single deployment intent. If one change request spans multiple services, environments, or repeated deploys, generate a dedicated operation request ID or compose the key from controlled change ID, resource, action, and attempt values. The upstream must also genuinely support idempotency keys; otherwise, the action must maintain an operation ID/ownership ledger and query it before retrying. Action permissions must be enforced by Scaffolder policy before the handler runs.

### 6.4. Dry-Run Does Not Replace Approval

A dry-run proves the action can validate inputs or simulate a plan. It does not prove the user has production privileges, that the change request is approved, or that resource state remained unchanged since preview.

Before applying, the backend should:

1. Perform a final permission check.
2. Verify the approval/change ID is still valid.
3. Re-read current state and compare against the previewed state.
4. Reject or require re-preview if the resource changed.
5. Submit the mutation with an idempotency key and correlation ID.

### 6.5. Handling Asynchronous Operations

Many systems return `202 Accepted` or an operation ID before deployment finishes. The UI should distinguish:

- `requested`: request has been submitted.
- `accepted`: upstream accepted the operation.
- `running`: operation is executing.
- `succeeded`: target state is confirmed.
- `failed`: upstream reported a terminal failure.
- `unknown`: request timed out or outcome could not be determined.

Never display "Deploy succeeded" merely because an HTTP request returned 200 or 202. Poll operation status using read credentials with a deadline, backoff, and rate-limit handling. On timeout, report "outcome unknown" and look up the existing operation before allowing resubmission.

## 7. Auditing and Change Traceability

### 7.1. What Evidence Must a Mutation Leave Behind?

An audit record should answer:

- Who requested the operation?
- Who or which policy approved it?
- What action ran, on which resource, and in which environment?
- What were the values before and after the change?
- Which change/ticket/request ID was associated?
- What was the upstream operation ID or deployment run ID?
- When was it requested, started, completed, and what was the final outcome?
- If it failed, which step failed and did any side effects occur?

Example audit record:

```json
{
  "event": "deployment.apply",
  "actor": "user:default/alex",
  "service": "component:default/payment-api",
  "environment": "production",
  "release": "payment-api:2.4.0",
  "changeRequestId": "CHG-1842",
  "operationId": "deploy-op-9821",
  "before": {
    "image": "payment-api:2.3.1"
  },
  "after": {
    "image": "payment-api:2.4.0"
  },
  "result": "succeeded"
}
```

This is an illustrative structure. Never log bearer tokens, secrets, private keys, credentials, or sensitive payloads in audit records. If before/after payloads are large, store a reference to a snapshot with proper access control and retention.

### 7.2. Combining Scaffolder Audits with Upstream Audits

The Scaffolder backend emits audit events for actions such as task creation, reading, cancellation, retry, log streaming, dry-runs, and real task execution. The `execute` event marks the start/completion of an actual task run; it is not emitted during dry-runs.

Scaffolder events trace who used which template and which task ran. However, when actions call external APIs, also record the upstream operation ID and returned outcome. Scaffolder audits alone do not capture every business change inside Git providers, Kubernetes, or cloud platforms.

### 7.3. End-to-End Correlation IDs

Every mutation should carry a correlation ID/request ID linking:

- The Backstage request or Scaffolder task.
- Custom action and backend logs.
- Upstream API requests.
- Operation/run/deployment IDs.
- Change-management records.
- Audit events.

Do not use service names or usernames as correlation IDs because they are not unique. Use a UUID or change request ID combined with a task ID to distinguish attempts.

## 8. Idempotency, Retries, and Compensation

### 8.1. Why Must Mutations Be Idempotent?

Requests can time out after the upstream has already executed the change while the response is lost. Workers can restart, tasks can retry, or users can click again if no feedback appears. If every call provisions another resource or restarts the workload again, a single intent can trigger multiple side effects.

Design for:

- A stable idempotency key for the same operation.
- Persisting the operation ID to query outcomes.
- Checking current state before re-sending a mutation.
- Uniqueness constraints or conditional updates on the upstream where supported.
- Checkpoints in Scaffolder actions when task recovery is enabled.

An idempotency key must have a clear scope, such as a change request + resource + action. Never reuse keys across distinct operations just because they target the same service.

### 8.2. Avoid Blind Retries

Before retrying:

1. Look up the operation ID or idempotency key.
2. Read the resource state at the upstream.
3. Determine whether the previous attempt succeeded, is still running, failed, or is unknown.
4. Re-send only if the upstream confirms it has not executed or the operation has idempotent semantics.

Retrying network errors, HTTP 429, or 5xx with backoff can be appropriate. Errors like 400/401/403 usually require fixing inputs or credentials; never retry them indefinitely.

### 8.3. Separating Task Status from Target System Status

A `completed` Scaffolder task only means template steps finished running per template logic. It does not prove a Deployment is Ready or a pipeline succeeded. Conversely, a `failed` task does not guarantee the upstream did not create resources.

After a mutation, always read state back from the target system. If a task fails after side effects have occurred, continue tracking the operation or run appropriate compensation/reconciliation.

### 8.4. Compensation Must Have Clear Boundaries

Not all mutations can be rolled back. For operations that support compensation:

- Roll back only resources created or modified by the current task.
- Capture revisions or pre-apply state beforehand.
- Execute compensation in reverse dependency order.
- Make compensation steps idempotent.
- Log the success or failure of each rollback step.

Never automatically delete shared resources or delete an active deployment solely because a downstream step failed. If ownership or final state cannot be confirmed, mark the outcome `unknown` and escalate to reconciliation.

## 9. Example Integrating Status and Deployment

### 9.1. Separating Status-Read APIs from Deploy APIs

Suppose the portal displays deployment status and lets operators deploy new releases:

| Backend route/action | Impact | Controls |
| --- | --- | --- |
| `GET /deployment-status/:service` | Read status | Read permission, read-only credential, response filtering |
| `GET /deployment-operations/:id` | Poll operation | Read permission and check caller may view operation |
| `POST /deployment-plan` | Compute preview | Zero side effects, validate target |
| `POST /deployment-operations` | Start deploy | Production permission, approval, idempotency, audit |
| `POST /deployment-operations/:id/cancel` | Cancel deploy | Cancel permission and operation state check |

Never expose a single `/deployment` route that reads or mutates based on an arbitrary query parameter. Separate routes/actions make policies and audits straightforward to verify.

### 9.2. Illustrative Scaffolder Template

A template can collect release and environment details, then run preview and apply actions. Actions prefixed with `acme:` are custom actions implemented and registered by your organization on the backend:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: deploy-service
  title: Deploy service
  description: Preview and deploy an approved release.
spec:
  owner: group:default/platform-team
  type: service
  parameters:
    - title: Deployment request
      required:
        - service
        - environment
        - release
        - changeRequestId
      properties:
        service:
          title: Service
          type: string
        environment:
          title: Environment
          type: string
          enum:
            - staging
            - production
        release:
          title: Release
          type: string
        changeRequestId:
          title: Approved change request
          type: string
  steps:
    - id: preview
      name: Validate and preview deployment
      action: acme:deploy:plan
      input:
        service: ${{ parameters.service }}
        environment: ${{ parameters.environment }}
        release: ${{ parameters.release }}
        changeRequestId: ${{ parameters.changeRequestId }}

    - id: deployStaging
      name: Deploy to staging
      action: acme:deploy:staging
      if: ${{ parameters.environment == 'staging' }}
      input:
        service: ${{ parameters.service }}
        release: ${{ parameters.release }}
        changeRequestId: ${{ parameters.changeRequestId }}

    - id: deployProduction
      name: Deploy to production
      action: acme:deploy:production
      if: ${{ parameters.environment == 'production' }}
      input:
        service: ${{ parameters.service }}
        release: ${{ parameters.release }}
        changeRequestId: ${{ parameters.changeRequestId }}

    - id: verify
      name: Verify deployment status
      action: acme:deploy:getStatus
      input:
        service: ${{ parameters.service }}
        environment: ${{ parameters.environment }}
```

This is a structural example, not a runnable template out of the box. Corresponding custom actions, schemas, credentials, and permission policies must be implemented. The preview step only reads/plans. The production step must be guarded by `actionExecutePermission`; never rely on the user selecting `environment: production` in the form.

If manual approval is needed, integrate your change-management system or a proper approval workflow. Never treat a user-entered form parameter like `changeRequestId` as proof of approval; the backend must look up and verify the change record in the authoritative system.

### 9.3. Safe Execution Sequence

A production deployment can follow this sequence:

1. User opens the Component and views current deployment status.
2. User selects a release and requests a preview.
3. Backend verifies the release artifact, target environment, and change request.
4. Portal displays the diff and expected impact.
5. User confirms the operation.
6. Permission policy verifies the user is allowed to execute the production action.
7. Backend re-reads current state, verifies the approval is still valid, and sends the mutation with an idempotency key.
8. Upstream returns an operation ID; Backstage records an audit event.
9. Portal polls status through a read endpoint until a terminal state is reached.
10. Success is shown only once the deployment reaches the expected state.

## 10. Security and Operations

### 10.1. Least Privilege and Credential Separation

- Separate read credentials from mutation credentials.
- Separate staging credentials from production credentials.
- Use dedicated service identities per system or action group.
- Restrict scopes by resource, namespace, repository, and operation.
- Prefer short-lived tokens or workload identity where supported upstream.
- Never use an organization-wide admin token for a plugin that only reads status.

### 10.2. Protecting Proxy and Backend Routes

- Never configure the proxy as an open proxy accepting arbitrary target URLs.
- For status routes, restrict `allowedMethods` to `GET` where appropriate.
- Never set `dangerously-allow-unauthenticated` on internal endpoints requiring protection.
- Avoid injecting broad `Authorization` headers into proxy routes callable by many users.
- Use a backend plugin when per-user/resource permissions or request transformations before calling upstream are needed.
- Validate paths, queries, headers, and response sizes to prevent SSRF, header leakage, and log injection.

### 10.3. Input and Output Controls

- Validate resource identifiers and environments against allowlists.
- Disallow arbitrary shell commands or arbitrary URLs from template inputs.
- Bound length, count, and scope of mutations.
- Redact secrets and sensitive information from logs and outputs.
- Never return raw upstream errors containing tokens, internal endpoints, or stack traces to the frontend.
- Enforce timeouts and response size limits.

### 10.4. Approval and Separation of Duties

For high-risk production mutations, consider:

- The requester of a change cannot be the final approver.
- Approvals scoped to owner, on-call, or operations groups.
- Maintenance windows and freeze periods.
- Limits on how many replicas or resources can change in one operation.
- Break-glass flows with justification, expiration, and dedicated auditing.

Backstage can present and trigger workflows, while approval policies may live in a change-management system. Clearly establish which system is the authority for approval decisions.

## 11. Testing and Verification Matrix

### 11.1. Testing Read/Status Flows

| Case | Expected result |
| --- | --- |
| User lacks permission to view resource | Backend returns DENY/403 before calling upstream |
| Read-only token | Status returns data; mutation is rejected by upstream |
| Upstream timeout | UI displays unknown status and last read timestamp |
| Upstream returns logs containing secrets | Backend redacts data before returning |
| Proxy receives `POST` on status route | Request rejected by `allowedMethods` |
| Frontend sends URL outside allowlist | Backend rejects; does not proxy arbitrarily |

### 11.2. Testing Mutation/Action Flows

| Case | Expected result |
| --- | --- |
| User lacks production permission | Action denied; upstream receives no request |
| Change request missing or unapproved | Mutation is not sent |
| Dry-run | Preview produced with zero side effects |
| Target input modified after preview | Backend requires fresh preview/confirmation |
| Upstream returns 202 | UI shows accepted/running, not success |
| Request times out after upstream created operation | Looks up idempotency key/operation ID before retrying |
| Retry with same operation key | Does not create duplicate side effects |
| Audit sink temporarily unavailable | Per policy: buffer/retry or fail closed for sensitive actions |
| Compensation fails | Task reports failure and flags resources needing reconciliation |

### 11.3. Testing Permissions and Audits

- Call backend routes directly, bypassing the frontend.
- Test with users in different groups and users without identities.
- Test with resources outside authorized namespaces/repositories.
- Test with expired tokens or wrong audiences.
- Confirm audit records include actor, resource, action, operation ID, change ID, and outcome.
- Verify logs contain no tokens, secrets, or sensitive payloads.

For production mutations, use a sandbox account, project, or namespace in integration tests. Never test delete, restart, or rotate against real production resources just to verify permissions.

## 12. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Status API returns 401 | Missing Backstage credentials or expired upstream token | Check auth flow and credential provider |
| Signed-in user gets 403 viewing resource | Authentication succeeded, but read permission is missing | Check permission policy and resource ownership |
| Any user can call mutation | Backend route does not enforce permissions | Add server-side permission checks and narrow upstream credentials |
| Proxy status route still accepts `POST` | `allowedMethods` unconfigured or another route is open | Check proxy endpoint and path mapping |
| Frontend shows data, upstream logs service account | Backend uses a shared credential | Log the actor in audits; use delegated credentials if upstream identity is needed |
| Deploy button hidden, API still works | Only UI hidden, no backend enforcement | Check `actionExecutePermission`/backend route |
| Dry-run still creates resources | Custom action ignores `ctx.isDryRun` or declares support inaccurately | Add dry-run branch before any mutation and test for side effects |
| Deploy runs twice | Non-idempotent retry or lost operation ID | Use idempotency keys, checkpoints, and read-before-retry |
| Task completed, deployment not Ready | Only checked that request was accepted | Poll target status and confirm final conditions |
| Audit record missing | Logged only in frontend or Scaffolder/upstream audits unlinked | Log audits on backend and propagate correlation IDs |
| Users cannot view others' tasks | Task read policy restricted to creator | Adjust `taskReadPermission` for required roles |
| Mutation rejected upstream despite Backstage allowing | Upstream policy/token scope differs from Backstage policy | Align policies, credential scopes, and error mapping |

## 13. Hands-On Exercise

A Backstage portal integrates a Git provider, CI/CD, and Kubernetes for service `orders-api`. Developers need to view pipeline and deployment statuses; the operations team may restart staging; only production operators may deploy to production.

Design:

1. A list of read/status and mutation/action operations across all three systems.
2. A proxy endpoint strictly for reading pipeline/deployment status with method and credential restrictions.
3. A backend permission rule allowing users to view only resources owned by their group.
4. Two separate Scaffolder actions: `acme:deploy:getStatus` and `acme:deploy:production`.
5. A permission policy restricting the production action by group.
6. A preview/dry-run and confirmation step tied to a change request.
7. An idempotency key, operation ID, and post-deploy status polling flow.
8. An audit record containing actor, resource, release, change ID, and outcome.
9. Test cases covering direct API calls, dry-run, retry, timeout, and permission denial.

**Completion criteria:** read flows hold read-only privileges; mutations are enforced on the backend; users can run actions only on authorized resources/environments; dry-runs produce zero side effects; retries do not duplicate operations; outcomes are confirmed from upstream; and audit trails are complete.

## Official References

- [Backstage – Permissions Overview](https://backstage.io/docs/permissions/overview/)
- [Backstage – Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/)
- [Backstage – Proxying](https://backstage.io/docs/plugins/proxying/)
- [Backstage – Using the Backstage Proxy from a Plugin](https://backstage.io/docs/tutorials/using-backstage-proxy-within-plugin/)
- [Backstage – Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage – Dry Run Testing](https://backstage.io/docs/features/software-templates/dry-run-testing/)
- [Backstage – Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage – Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/)
- [Backstage – Software Template Configuration and Task Recovery](https://backstage.io/docs/features/software-templates/configuration/)

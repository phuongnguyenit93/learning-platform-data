# Diagnosing Missing Templates, Unregistered Actions, or Failed Tasks

## 1. Objectives and Scope

Backstage Software Templates enable Platform Engineering teams to provide self-service workflows to create services, repositories, pipelines, documentation, or deployment requests. A template is only useful when developers can find it in the portal, the Scaffolder recognizes every action, and tasks complete with verifiable outcomes.

This lesson guides you through diagnosing three common failure categories:

1. **Template not visible:** the Template entity has not been ingested by the Catalog, hit processing errors, was filtered out of the UI, or the user lacks view permissions.
2. **Custom action not registered:** the template references an action ID that the Scaffolder backend has not loaded, the action module failed initialization, or its contract is incompatible.
3. **Scaffolder task failed:** input validation, permissions, credentials, network, external APIs, timeouts, or partial side effects cause the task to stop mid-execution.

After this lesson, learners will be able to:

- Trace the path from a template file to a Catalog entity and the Create page in the portal.
- Inspect catalog locations, entity processing statuses, and ingestion errors.
- Distinguish frontend visibility errors from Scaffolder backend errors.
- Verify custom action IDs, backend module registration, and schemas.
- Read task/step logs to pinpoint the first failing step.
- Diagnose permissions, identity, network, credentials, and external APIs.
- Handle partial side effects, retries, idempotency, and safe task recovery.
- Write an incident record containing a timeline, evidence, root cause, and recurrence prevention measures.

The scope of this lesson covers the Backstage Software Catalog, Software Templates, and the Scaffolder. Examples must be adapted to the Backstage version, backend system, and permission policies running in your workspace.

## 2. How It Works Before Investigating

A template does not go straight from a YAML file into a user's form. It passes through multiple components:

~~~mermaid
flowchart TD
    A[Template YAML in Git or URL] --> B[Catalog Location]
    B --> C[Catalog Provider / Processor]
    C --> D[Catalog Entity: kind Template]
    D --> E[Scaffolder frontend queries templates]
    E --> F[User opens template form]
    F --> G[Scaffolder backend creates task]
    G --> H[Task steps and action registry]
    H --> I[Custom action / built-in action]
    I --> J[External API or SCM / CI system]
    J --> K[Task output and result]
~~~

Layers that can fail independently:

| Layer | Component | Common Indicators |
| --- | --- | --- |
| Source | Git repository, URL, template file | Wrong URL, missing file, invalid YAML |
| Catalog ingestion | Location, provider, processor | Entity not created or processing error |
| Catalog visibility | Entity filters, permissions, owner | Template exists in Catalog, yet users cannot see it |
| Scaffolder frontend | Plugin page, route, API connection | Create page errors or fails to load list |
| Scaffolder backend | Plugin/module, action registry | Action ID unrecognized |
| Task execution | Task runner, action handler | Task stops at a step |
| External dependency | SCM, CI, deployment API, secret provider | Timeout, 401/403, 429, 5xx |

Do not start by editing the template before identifying which layer is failing. Gather the evidence closest to the symptom first.

## 3. Initial Information Gathering

Before modifying configuration, record:

- Start time and timezone.
- Backstage version/build and deployment revision.
- Portal URL, route, and affected users/groups.
- Template entity reference if known.
- Source repository, branch, path, or catalog location.
- Task ID if a task was created.
- Failing action ID and step ID.
- Related environment, namespace/cluster, or external system.
- Request/correlation IDs from frontend, backend, or external systems.
- Recent changes: template, catalog location, backend modules, permission policy, credentials, or network.

Do not ask users to send access tokens, cookies, passwords, private keys, or full secret-bearing configurations. Redact logs before sharing.

### 3.1. Classify Impact Scope

| Observation | Likely Scope |
| --- | --- |
| One template missing, other templates still work | Source, YAML, or Catalog entity of that template |
| All templates missing | Catalog query, Scaffolder frontend, permissions, or backend API |
| Template visible, only one action ID fails | Action registration or template/action contract |
| Every task fails to create | Scaffolder backend, task storage, permissions, or infrastructure |
| Tasks fail only on one external system | Credentials, network, or API dependency |
| Only one user group affected | Identity resolver, group membership, or permission policy |

This provides initial isolation guidance, not a final root cause conclusion.

## 4. Template Not Visible: Check Source and Catalog Ingestion

### 4.1. Verify the Template File

Open the exact file in the registered repository or location. Check:

- Does the YAML file parse cleanly?
- Does it have the right `apiVersion` and `kind: Template`?
- Does it define `metadata.name`, `spec.type`, and `spec.owner`?
- Are `parameters`, `steps`, and `output` structured properly?
- Do action IDs in every step exist in the backend registry?
- Do template expressions reference valid parameter/step/output names?
- Are there tab characters, bad indentation, or duplicate YAML keys?

Example header of a Software Template:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-node-service
  title: Create Node.js service
  description: Initialize service following Platform Engineering standards
  tags:
    - nodejs
    - service
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Service information
      required:
        - name
      properties:
        name:
          title: Service name
          type: string
          minLength: 3
          maxLength: 40
  steps:
    - id: log-input
      name: Check input
      action: debug:log
      input:
        message: 'Creating service ${{ parameters.name }}'
~~~

This is a minimal structural example. A production template needs additional validation, policies, real actions, outputs, and operational documentation.

### 4.2. Verify the Catalog Location

The Catalog must know where the entity lives. Verify that the registered location points to the exact file or repository path:

- URL has the right host, repository, branch, and path.
- Repository read credentials remain valid if the source is private.
- Location type suits the source.
- Provider/refresh schedule is active.
- Catalog backend can reach the source from its network.
- File was not renamed or moved while the location still points to the old path.

If locations are managed via config or API, inspect them in the Catalog UI/API per granted permissions. Do not re-register duplicate locations repeatedly to try your luck; that can create duplicate entities or complicate investigation.

### 4.3. Check the Entity in the Catalog

Search for the entity by kind/name/namespace. Templates are typically stored as entities with `kind: Template`. Check:

- Does the entity appear?
- Is the entity reference formatted accurately as `template:default/create-node-service`?
- Are the owner and namespace right?
- Does the entity show processing errors or status conditions?
- Do metadata annotations/source location point to the file under inspection?
- When was the entity last refreshed?

If the Catalog entity does not exist, investigate ingestion first. If the entity exists yet does not show up on the Create page, move on to checking frontend queries, filters, and permissions.

### 4.4. Distinguish Catalog Entity from Scaffolder Form

A template appearing in the Catalog does not guarantee users can see the form or run tasks. Possible issues:

- Catalog ingestion succeeded, yet the Scaffolder frontend is not mounted on the expected route.
- Scaffolder frontend calls the API with the wrong base URL or is blocked by reverse proxy.
- Template is filtered out by type/tag or permissions.
- User lacks permission to read the entity or start a task.
- Frontend and backend versions are incompatible.

Note explicitly whether the template appears in the Catalog entity list, then compare against the Create page.

## 5. Template Exists in Catalog but Is Not Visible in Portal

### 5.1. Check the Scaffolder Frontend

Verify:

1. The Scaffolder plugin is installed in the frontend app.
2. The Scaffolder page is mounted at the expected route.
3. Navigation/menu links point to the right route.
4. The frontend throws no JavaScript errors when opening the Create page.
5. Requests to the Backstage API do not return 401, 403, 404, 5xx, or CORS errors.
6. Frontend and backend share consistent base URLs/reverse proxy config.

In Browser DevTools:

- **Console:** look for render, import, route, or API client errors.
- **Network:** filter requests to catalog/scaffolder APIs and inspect status codes and responses.
- **Application:** check session state per policy without copying cookies externally.

If all templates vanished after a frontend release, prioritize checking plugin registration, routing, and API connectivity.

### 5.2. Check Filters

The Create page may organize templates by `spec.type`, tags, owners, or custom logic. Check:

- Is the user viewing the right tab/category?
- Does the template have the `spec.type` and tags expected by the UI?
- Are filters case-sensitive or referencing stale values?
- Is the template hidden by a custom frontend filter or by permissions?
- Is frontend/API caching serving a stale list?

Do not change `spec.type` arbitrarily just to make a template appear. Identify the active filter first, then align metadata with your agreed taxonomy.

### 5.3. Check Permissions and Identity

The Backstage permission framework can restrict viewing templates, reading parameters/steps, or creating tasks. Permission names and policy integration vary by version, so inspect the permission definitions and policy implementation active in your project.

Check:

- Did the user resolve to a Backstage identity?
- Does the identity have a corresponding User entity in the Catalog?
- Have group memberships been ingested and updated?
- Does ownership metadata use a valid entity reference?
- Does the permission policy apply rules by owner, group, environment, or template?
- Does the backend pass the right identity/delegation context when evaluating permissions?

`spec.owner` is ownership metadata supporting governance and policies; it does not grant access by itself. Do not solve permission errors by assigning every template to an admin group.

## 6. Common Catalog Ingestion Errors

| Indicator | Causes to Check | Resolution |
| --- | --- | --- |
| Location fetch failed | Wrong URL, DNS/TLS, credentials, or network | Check source URL and read access from Catalog backend |
| YAML parse error | Indentation, data types, or duplicate keys | Validate YAML and fix source file |
| Entity validation error | Missing fields or wrong schema | Compare entity against the corresponding schema/version |
| Entity not refreshed | Provider/refresh interval or event not running | Inspect provider logs and refresh mechanism |
| Duplicate entity | Multiple locations declare the same entity reference | Determine source of truth and remove duplicate locations per procedure |
| Owner unresolved | Group/User entity missing or wrong reference | Fix entity reference or Group/User ingestion |
| Stale annotation/source | Location points to old branch/path | Update location and verify entity source |

After fixing the source, observe a full refresh cycle and confirm entity status. Never treat a merged YAML file as proof that Catalog ingestion succeeded.

## 7. Unregistered Custom Action: Verify the Right Backend

A template may parse and display normally, yet tasks fail immediately when the Scaffolder cannot locate an action ID. For example:

```text
Action with ID 'deployment:create-request' is not registered
```

### 7.1. Compare Action ID in Template vs. Code

In the template:

~~~yaml
steps:
  - id: create-request
    name: Create deployment request
    action: deployment:create-request
    input:
      componentRef: ${{ parameters.componentRef }}
      environment: ${{ parameters.environment }}
~~~

In the custom action:

~~~typescript
createTemplateAction({
  id: 'deployment:create-request',
  description: 'Create deployment request',
  schema: {
    input: {
      componentRef: z => z.string(),
      environment: z => z.enum(['development', 'staging', 'production']),
    },
  },
  async handler(ctx) {
    // Validate and perform the action.
  },
});
~~~

The ID must match exactly, including namespace and hyphens/colons. `step.id` identifies the step within the template; `action` is the ID registered in the Scaffolder. These two values serve different purposes.

### 7.2. Verify Module Registration

In the new backend system, custom actions are usually added via a Scaffolder plugin module and extension point. Conceptual example:

~~~typescript
import { createBackendModule } from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from
  '@backstage/plugin-scaffolder-node/alpha';
import { createDeploymentRequestAction } from './actions/createDeploymentRequest';
import { createDeploymentRequestClient } from './services/deploymentRequestClient';

export const scaffolderDeploymentModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'deployment-request',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
      },
      async init({ scaffolder }) {
        const client = createDeploymentRequestClient();
        scaffolder.addActions(
          createDeploymentRequestAction({ client }),
        );
      },
    });
  },
});
~~~

The module must be imported into the backend entry point:

~~~typescript
backend.add(import('./modules/scaffolder/deployment'));
~~~

Import paths and extension point APIs depend on the Backstage version. In the legacy backend system, actions may be passed into the Scaffolder router during router creation. Verify your repository's current model; never mix legacy router registration with new backend module registration.

### 7.3. Inspect Backend Startup

Search logs during backend startup:

- Was the module loaded?
- Did the `init` function run?
- Did the action constructor throw an exception?
- Were any config/service dependencies missing?
- Is there a duplicate action ID?
- Does the backend have the latest build artifact, or is it still running an old image?

If module import fails, the backend may refuse to start or the Scaffolder plugin may fail initialization. Do not merely edit the template to swap action IDs when the action itself failed to load.

### 7.4. Check Packages and Builds

Verify:

- `@backstage/plugin-scaffolder-node` matches the Backstage release line.
- The package containing the custom action is built and exported properly.
- The backend imports the right file/module entry.
- There are no circular dependencies or bad import paths.
- The container/deployment image includes the new code.
- Rolling deployments have replaced all backend replicas if running multiple instances.

If only one backend replica runs the new code, tasks will succeed or fail depending on which replica handles the request. Compare image digests and build revisions across all replicas.

## 8. Action Is Registered, Yet Template Still Fails to Run

If the error shifts from "action not registered" to schema/input errors, the registry is likely working. Continue checking the contract:

| Issue | Indicator | How to Check |
| --- | --- | --- |
| Missing input field | Required property missing | Compare template inputs against action schema |
| Wrong type | Expected string/boolean/array | Check YAML types and form schema |
| Bad expression | Parameter or step output undefined | Check parameter names, step IDs, and output keys |
| Enum mismatch | Value not in enum | Align allowlists between template and action |
| Undeclared output | Task finishes, yet UI shows no links | Check action `ctx.output` and template output mapping |
| API changed | Client sends old fields | Check API contract and version |
| Package schema version skew | TypeScript build/runtime validation error | Compare package versions and actual APIs |

### 8.1. Distinguish Template Schema from Action Schema

The template parameter schema defines the form users fill out. The action input schema defines the data the handler accepts. The template must pass the right fields to the action:

~~~yaml
parameters:
  - title: Deployment
    required:
      - componentRef
      - environment
    properties:
      componentRef:
        type: string
      environment:
        type: string
        enum:
          - development
          - staging
steps:
  - id: request
    action: deployment:create-request
    input:
      componentRef: ${{ parameters.componentRef }}
      environment: ${{ parameters.environment }}
~~~

Do not assume that because the form accepts an input, the action accepts it too. Actions must validate independently on the backend because task inputs can be submitted via API or templates can change later.

## 9. Scaffolder Task Failed: Find the First Failing Step

Once a task is created, capture the Task ID from the URL or task detail page. In the Scaffolder task view, inspect:

- Task status: `processing`, `completed`, `failed`, `cancelled`, or equivalent version states.
- Which steps started, which completed, and which failed.
- Redacted error message and stack trace.
- Logs immediately before/after the error timestamp.
- Outputs of preceding steps.
- Task created time, started time, and duration.
- Backend pod/replica that executed the task.

Focus on the first step that failed. Subsequent steps may be skipped due to the earlier failure; do not conclude they also have independent bugs.

### 9.1. Task Failure Classification Table

| Error Category | Example | Next Check |
| --- | --- | --- |
| Validation | Required input, regex, enum | Form inputs and action schema |
| Authorization | 401/403 | Identity, permission policy, delegated credentials |
| Catalog lookup | Component not found | Entity reference, namespace, Catalog API |
| SCM | Repository create/branch protection failed | SCM integration, token scopes, org policy |
| Network | DNS, TLS, timeout | Backend egress, proxy, CA, firewall |
| Rate limit | 429 | `Retry-After`, quota, concurrency |
| External API | 5xx, contract change | Dependency health, request ID, API version |
| Task infrastructure | Worker crash, storage/database unavailable | Scaffolder backend, task persistence, queue |
| Partial side effect | Repository/request created, later step failed | Reconciliation, idempotency, compensation |

## 10. Checking Permissions and Identity

### 10.1. User Identity

Verify that the identity resolver mapped the signed-in user to a Backstage User entity. Check:

- User entity reference.
- Group membership and ownership metadata.
- Identity token/context used by the backend.
- Whether the permission policy has rules for templates, tasks, or actions.
- Whether group changes have been ingested by the Catalog.

Never use an email or username typed into the template form to determine permissions. Rely strictly on trusted identity context from the Backstage auth/permission framework.

### 10.2. Template Permissions vs. Side-Effect Permissions

At least two separate decisions apply:

1. Is the user permitted to view/run the template or create a Scaffolder task?
2. Is the backend/action/target API permitted to create repositories, deployment requests, or modify specific resources?

Permission to run a template does not automatically grant production permissions. Target APIs must still validate scope, ownership, approvals, and service identity. If an action acts on behalf of a user, use a trusted delegation mechanism rather than trusting a user ID from form inputs.

### 10.3. Isolating 403 Errors

- If the template is hidden: check entity read/filter permissions.
- If the form opens but task creation fails: check task create permissions.
- If the task runs and an action gets 403: check action/API permissions and credential scopes.
- If actions succeed but Catalog registration gets 403: check Catalog/location write permissions.

Do not grant global admin privileges to work around an unclassified 403.

## 11. Checking External APIs, Credentials, and Network

### 11.1. Credentials

Verify credentials exist in the backend secret provider or integration config, are unexpired, and have the right scopes. Never store tokens in template parameters, outputs, or logs.

Common pitfalls:

- Token expired or revoked.
- Token lacks repository write, branch, or deployment request permissions.
- Credential configured in frontend instead of backend.
- Misnamed secret reference or wrong environment.
- Service account changed without updating role bindings.

Distinguish 401 (authentication failed) from 403 (authenticated, insufficient permissions) according to the external system's actual response; some APIs use different status codes.

### 11.2. Network and TLS

From the backend runtime, verify DNS, routing, proxies, firewalls, TLS certificate chains, and hostnames. A developer's laptop reaching an API does not prove the Backstage Kubernetes pod can reach it.

When possible, use a dependency's health endpoint or read-only request and correlate request IDs. Never execute test writes against production APIs just to test connectivity.

### 11.3. Rate Limits and Timeouts

429 requires inspecting quotas, concurrency, and `Retry-After`. Timeouts require determining whether the server already committed the side effect. Never blindly retry a `POST` if the API lacks idempotency support.

## 12. Partial Side Effects: Task Failure Does Not Mean Everything Rolled Back

A template may execute multiple steps:

1. Create repository.
2. Push source files.
3. Register Catalog entity.
4. Create CI pipeline.
5. Submit deployment request.

If step 5 fails, the repository and pipeline may already exist. A task status of `failed` does not automatically delete those created resources.

### 12.1. Build a Side-Effect Ledger

| Step | Side Effect | State to Verify | How to Reconcile |
| --- | --- | --- | --- |
| `create-repo` | Create repository | Exists / does not exist | Look up by repo URL and task ID |
| `push-files` | Write commit | Commit SHA | Compare branch and commit |
| `register-catalog` | Create location/entity | Entity reference | Query Catalog |
| `create-pipeline` | Create workflow/project | External resource ID | Query CI system |
| `create-deploy-request` | Create request | Request ID/status | Query by idempotency key |

Before rerunning a task, determine which side effects completed, which are in an unknown state, and which can be retried safely.

### 12.2. Idempotency

Every side effect needs a stable key for a given intent. The target API should:

- Return the original result when called with the same key and same payload.
- Reject conflicts when called with the same key and a different payload.
- Retain results long enough for task retries/recovery.
- Handle concurrency via unique constraints or atomic operations.

Do not generate a new key simply because a task timed out. If the backend does not know whether the API committed, query/reconcile using that key before sending a new request.

### 12.3. Checkpoints and Compensation

Checkpoints can help the Scaffolder avoid re-running completed parts of a handler during task recovery, depending on the version. They do not replace idempotency on external systems.

If a side effect cannot be deleted safely, use compensation or forward recovery. For instance, if a repository was already created, keep the repository, record the partial task failure, and resume pipeline registration. Never automatically delete resources holding user data simply because a task status is `failed`.

## 13. Triage Workflows by Symptom

### Branch A — Template Not Visible

1. Search for the Template entity in the Catalog.
2. If absent, inspect location, source URL, YAML, and ingestion errors.
3. If present, verify entity reference, namespace, owner, and processing status.
4. Open the Create page and inspect frontend routes and Network requests.
5. Check type/tag filters and permissions/identity.
6. Refresh Catalog via supported mechanisms and verify entity updates.
7. Record source revision and visibility result.

### Branch B — Unregistered Action

1. Copy the action ID from the failing step.
2. Search for that action ID in custom action code.
3. Compare exact ID and input schema.
4. Inspect backend module/router registration.
5. Inspect module import and backend startup logs.
6. Verify package builds, image digests, and all backend replicas.
7. Restart/roll out backend per release procedure if needed.
8. Run a new lab task and confirm the action registry works.

### Branch C — Task Failed

1. Capture Task ID and the first failing step.
2. Record timestamp, backend replica, and request/correlation ID.
3. Classify validation, permission, infrastructure, or external API error.
4. Inspect redacted logs and response statuses.
5. Identify side effects committed prior to failure.
6. Reconcile using external resource IDs/idempotency keys.
7. Choose retry, resume, compensation, or manual recovery.
8. Rerun with a new task/test dataset once the root cause is resolved.

## 14. Operational Commands and Checkpoints

The commands below are examples for Kubernetes environments. Substitute namespace, deployment name, and context for your system; prefer read-only access while investigating.

~~~bash
# Confirm cluster context and namespace
kubectl config current-context
kubectl get namespace backstage

# Check Scaffolder backend pods
kubectl get pods -n backstage -l app=backstage-backend -o wide

# Check deployment, image, and rollout
kubectl get deployment -n backstage backstage-backend -o wide
kubectl describe deployment -n backstage backstage-backend
kubectl rollout status deployment/backstage-backend -n backstage

# View recent backend logs
kubectl logs -n backstage deployment/backstage-backend --since=30m

# View namespace events
kubectl get events -n backstage --sort-by=.metadata.creationTimestamp
~~~

Labels and resource names vary by deployment. If selectors do not match, discover Pods/Deployments read-only and verify owner references; never guess resource names and run mutating commands.

Do not enable full-payload debug logging in production. If log levels must be raised temporarily, apply strict time limits, scope, and approval workflows while preserving redaction.

## 15. Observability and Correlation

To link templates, tasks, actions, and external systems, propagate identifiers:

- Catalog entity reference.
- Template entity reference and source revision.
- Scaffolder task ID.
- Step ID and action ID.
- Backend pod/replica and deployment revision.
- External request ID.
- Idempotency key or fingerprint.
- Trace/correlation ID.

Useful metrics:

| Metric | What to Detect |
| --- | --- |
| Template entity count / processing errors | Catalog ingestion drops or error spikes |
| Task create success/failure | Scaffolder failing to create tasks |
| Task duration by action | Slow external dependencies or hung tasks |
| Failure rate by step/action ID | Regression in a specific custom action |
| 401/403/429/5xx from integrations | Credential, permission, quota, or dependency failures |
| Retry/duplicate count | Unstable APIs or broken idempotency |
| Backend restarts/ready replicas | Module init errors or runtime instability |

Alerts should identify the template/task/action and request ID wherever possible, rather than firing a generic "Scaffolder failed" notice.

## 16. Incident Example: Template Displays, Task Fails at Repository Creation

**Symptom:** A developer opens the Create Service template, fills out valid inputs, and creates a task. The `publish` step fails with HTTP 403 from the SCM API.

Investigation:

1. The Catalog entity exists and the frontend form works, ruling out template ingestion errors.
2. Task logs identify `publish` as the first failing step.
3. Backend logs show the SCM API request returned 403.
4. Backend credentials remain valid but lack permission to create repositories in the target organization.
5. Earlier steps only rendered files in a temporary workspace; no repository was created.
6. The owner grants the required scope to the integration service identity per procedure.
7. A new lab task succeeds; repository ID and Catalog registration are verified.

Root cause was insufficient permission scope on the integration credential. No template schema changes or organization-wide admin grants were necessary.

## 17. Incident Example: Task Fails After Side Effect Already Occurred

**Symptom:** A custom action calls the Deployment Request API. The backend times out, and the task shows `failed`. The user clicks rerun and creates a second duplicate request.

Investigation:

1. Capture task ID, action ID, timestamp, and request ID if available.
2. Query the target API using the first task's idempotency key.
3. Confirm the first request actually committed even though the response was lost.
4. Compare the second task's payload with the first request.
5. Identify the second request as a duplicate, halt further creation, and link both tasks to the existing request.
6. Update the action to use durable idempotency keys and reconcile prior to retries.
7. Add a timeout-after-commit test to reproduce the bug.

Do not delete the first deployment request just to make the task look cleanly rolled back. Verify request state and follow business-approved cancel/compensation procedures.

## 18. Recovery Runbooks

### When a Template Is Not Visible

1. Identify template reference and source location.
2. Check YAML parsing and Catalog processing errors.
3. Check Catalog entity, owner, and namespace.
4. Check Scaffolder route/API and frontend console/network.
5. Check filters and permissions.
6. Fix source/permissions with the proper owner and wait for refresh.
7. Verify the template appears for affected user groups.

### When an Action Is Unregistered

1. Record action ID and task error.
2. Compare code ID against template reference.
3. Inspect backend module registration and startup logs.
4. Inspect package/build/image revisions.
5. Fix module, test, and deploy per release procedure.
6. Verify all backend replicas run the new revision.
7. Execute a new lab task.

### When a Task Fails

1. Halt reruns until side effects are known.
2. Collect task logs and step statuses.
3. Classify validation/auth/network/API/infrastructure failure.
4. Reconcile already-created resources.
5. Choose retry with the same idempotency key, resume, compensation, or manual recovery.
6. Verify external state and Catalog state.
7. Run a new test task and communicate results.

## 19. Lab Exercise: Resolving Three Sequential Failures

Run this in a Backstage lab or test deployment using mock repositories and credentials.

### Part A — Template Not Visible

1. Introduce a structural error in template YAML or a wrong location path on a lab branch.
2. Observe Catalog processing status.
3. Record entity reference, location, and error.
4. Fix the YAML/location and wait for refresh.
5. Verify the template appears on the Create page.

**Deliverable:** table of symptom/evidence/root cause/fix.

### Part B — Action Not Registered

1. Add a step referencing an unregistered action ID.
2. Run a task in the lab and capture the error.
3. Compare the action ID in the template against custom action code.
4. Register the action via a compatible backend module.
5. Verify backend initialization and rerun the task.

**Deliverable:** registration diff, startup evidence, and task success record.

### Part C — Task Fails After Side Effect

1. Use a fake API that creates a resource and then simulates a timeout before responding.
2. Verify the task reports failed while the resource already exists.
3. Retry using the exact same idempotency key.
4. Prove the API returns the original resource instead of creating a duplicate.
5. Record audit logs and reconciliation results.

**Deliverable:** task timeline, side-effect ledger, and test results.

## 20. Incident Record Template

~~~markdown
# Backstage Scaffolder incident

## Overview
- Incident ID:
- Start/end time (UTC):
- Backstage version and deployment revision:
- Affected users/groups:
- Template entity reference:
- Task ID:
- Action ID / step ID:

## Symptom and impact
- What the user saw:
- Scope:
- Business impact:

## Evidence
- Catalog location/entity status:
- Frontend console/network:
- Backend startup/task logs:
- Permission decision:
- External request ID/status:
- Side effects already completed:

## Timeline
| UTC | Event | Source | Actor | Evidence |
| --- | --- | --- | --- | --- |

## Root cause
- Confirmed mechanism:
- Contributing factors:
- Counter-evidence:

## Recovery
- Source/config/code change:
- Reconciliation/compensation:
- Verification:

## Corrective actions
| Action | Owner | Due date | Verification | Status |
| --- | --- | --- | --- | --- |
~~~

Store raw evidence in access-controlled systems and link/reference them in the record. Never copy secrets or sensitive data into postmortems.

## 21. Preventing Recurrence

### 21.1. For Templates

- Validate YAML in CI.
- Verify template entity ingestion in staging.
- Maintain clear owners and source locations.
- Test expressions, parameters, and action IDs.
- Test permissions with representative users/groups.

### 21.2. For Custom Actions

- Unit test input schemas and handlers.
- Integration test module registration.
- Check for duplicate action IDs and dependency version alignment.
- Test success, dry-run, 401/403, 429, 5xx, and timeouts.
- Enforce idempotency for side effects.
- Redact logs and avoid printing secrets.

### 21.3. For Task Execution

- Monitor task failures by action/step.
- Preserve task IDs, request IDs, and correlation IDs.
- Maintain runbooks for partial side effects.
- Never auto-retry non-idempotent operations.
- Test backend restarts and task recovery.
- Monitor external API quotas, latency, and error rates.

## 22. Diagnostic Checklist

### Template Visibility

- [ ] YAML file exists and parses cleanly.
- [ ] Entity has `kind: Template` and valid metadata/spec.
- [ ] Catalog location has right URL/path/branch.
- [ ] Catalog backend can read the source.
- [ ] Entity exists, refreshes, and has no processing errors.
- [ ] Scaffolder frontend routes and APIs work.
- [ ] Type/tag filters and permissions checked.
- [ ] Identity/group memberships accurate.

### Action Registration

- [ ] Action ID in template matches action code verbatim.
- [ ] Action is added to the right Scaffolder backend.
- [ ] Backend module/router imports and initializes cleanly.
- [ ] Package/API versions are compatible.
- [ ] All backend replicas run the right build revision.
- [ ] Input/output schemas align with the template.

### Task Failure

- [ ] Task ID captured and first failing step identified.
- [ ] Timestamp, backend replica, and request/correlation ID recorded.
- [ ] Validation, permission, network, and API categories separated.
- [ ] Credential scope and expiry checked safely.
- [ ] Side effects prior to failure reconciled.
- [ ] Retries use the exact same idempotency key for the same intent.
- [ ] Compensation avoids deleting unintended data/resources.
- [ ] New task completes and external state is verified.

**Key takeaway:** Missing templates usually require investigating source and Catalog before touching the frontend. Unregistered actions require checking IDs, backend modules, and startup. Failed tasks require locating the first failing step and reconciling already-committed side effects. Only retry once external state is understood and the operation is confirmed safe.

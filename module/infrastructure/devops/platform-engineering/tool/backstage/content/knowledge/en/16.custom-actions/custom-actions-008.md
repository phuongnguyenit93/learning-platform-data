# Supporting Dry-Run When Actions Can Simulate Safely

## Learning Objectives

After this lesson in the **Custom actions** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Explain how Scaffolder dry-run previews workflow outcomes without making real changes in target systems.
2. Distinguish template syntax checks, Template Editor dry-run, individual custom action dry-run, and a real Scaffolder task run.
3. Determine which actions can simulate safely, which should use target plan/validate APIs, and which should not participate in dry-run.
4. Enable dry-run support with `supportsDryRun` and handle the `ctx.isDryRun` flag inside the handler.
5. Return intentional mock outputs so downstream steps can validate data flow.
6. Write unit tests proving the dry-run branch does not invoke resource creation, modification, or deletion APIs.
7. Authorize the dry-run endpoint, protect secrets, record audit events, and inspect simulation results.

## 1. Why Do Custom Actions Need Dry-Run?

In the DEVOPS_BACKSTAGE developer portal, Software Templates and Scaffolder let developers self-provision repositories, register Components, create namespaces, set up pipelines, or request infrastructure. These actions routinely interact with GitHub, GitLab, Kubernetes, cloud providers, or internal APIs.

Before allowing a workflow to execute for real, Platform Engineering needs to know:

- Does the form collect the right data?
- Are placeholders in the skeleton rendered properly?
- Do actions receive the expected inputs and produce the expected outputs?
- Do steps pass data to one another accurately?
- Where will repositories, namespaces, or configurations be created?
- Does any step accidentally touch production?

**Dry-run** lets you verify a workflow and preview the outcomes of actions that support simulation. For instance, an action can report that it would create namespace `payments-dev` for Group Payments without actually calling the API to create the namespace.

This is an opt-in capability at the action level. Backstage cannot infer on its own whether a custom function is safe. Action authors must intentionally design the simulation branch and prove that it causes zero side effects.

## 2. Distinguishing Template Verification Methods

Not every operation named "dry-run" does the same thing.

| Verification method | What is it for? | Runs actions? | Modifies target systems? |
| --- | --- | --- | --- |
| YAML/schema validation | Detect invalid syntax or malformed templates | No | No |
| CLI template dry-run | Validate local template files and input data | Does not run workflow actions | No |
| Template Editor | Render template, inspect output files and logs of dry-run-enabled actions | Yes, for opted-in actions | No, if actions honor the dry-run contract |
| `/v2/dry-run` API | Submit an inline template and receive synchronous simulation results | Yes, for actions supporting dry-run | No, if actions honor the dry-run contract |
| Real task execution | Execute workflow against production configuration | Yes | Yes |

### 2.1. CLI Only Validates the Template

The Scaffolder CLI provides the command:

~~~bash
yarn backstage-cli template dry-run ./template.yaml --value name=my-app
~~~

Multiple values can be supplied by repeating the `value` option. Pass a hyphen as the input file to read the template from standard input:

~~~bash
cat template.yaml | yarn backstage-cli template dry-run - --value name=my-app
~~~

On PowerShell, use `Get-Content` instead of `cat`:

~~~powershell
Get-Content template.yaml | yarn backstage-cli template dry-run - --value name=my-app
~~~

This command reads and validates the template, prints JSON output, and exits with code 1 if the YAML is invalid. It is useful in local development or CI to catch malformed templates before merging. It does not invoke publish/provision actions to simulate target systems.

### 2.2. Template Editor Runs Workflows in Dry-Run Mode

Backstage provides the Template Editor at the default path:

~~~text
/create/edit
~~~

The Template Editor can:

- Load a template directory from a developer's local machine.
- Preview and edit parameter forms to test the input experience.
- Test installed custom field extensions.
- Run the template in dry-run mode.
- Inspect filesystem results and per-action logs in the result panel.

When loading a template from the Catalog and tweaking the form in the Template Editor, changes exist only for testing and are not automatically written back to the source template. After testing, update `template.yaml` in the source repository via the standard pull request process.

### 2.3. Dry-Run API

The Scaffolder backend exposes a synchronous endpoint:

~~~text
POST /api/scaffolder/v2/dry-run
~~~

The full path depends on your application's `backend.baseUrl` and plugin base path. The endpoint accepts an inline template, values, secrets, and directory contents; it returns logs, step statuses, generated files, and outputs.

Unlike creating a real task, this endpoint simulates a template directly within the request. It is suited for the Template Editor or integration test tools wanting to preview results before launching production tasks.

### 2.4. Dry-Run Is Not a Replacement for Unit Tests

Dry-run verifies how templates and actions work together inside a running Backstage environment. Unit tests are still required to verify action logic branches, input validation, outputs, and the absence of write API calls.

A passing dry-run does not prove all target systems are reachable, production credentials are valid, or real deployments will succeed. Use the right test type for each question.

## 3. The Dry-Run Contract of a Custom Action

A custom action is created with `createTemplateAction`. To allow Scaffolder to run its handler during dry-run, add:

~~~ts
supportsDryRun: true
~~~

Inside the handler, check:

~~~ts
if (ctx.isDryRun) {
  // Return simulated results and exit before any side effects.
  return;
}
~~~

These two parts play distinct roles:

- `supportsDryRun` declares that the action implements safe simulation behavior.
- `ctx.isDryRun` tells the handler whether the current invocation is running in dry-run mode.

An action should declare `supportsDryRun` only when the handler genuinely separates both modes and the simulation branch makes no external mutations. Setting this property without handling `ctx.isDryRun` causes the action to run real logic while users think they are previewing.

Actions that do not opt in provide no simulation contract. Never assume arbitrary actions have side effects disabled during dry-run. Inspect step statuses in results and design templates so unsupported actions are handled explicitly.

### 3.1. Rule: Place the Dry-Run Branch at the Start of the Handler

For actions capable of creating or modifying resources, handle dry-run before any write API calls:

~~~ts
async handler(ctx) {
  validateInput(ctx.input);

  if (ctx.isDryRun) {
    ctx.logger.info('Dry run: request validated; no resource was created');
    return;
  }

  await client.createResource(ctx.input);
}
~~~

Pure validation or read-only lookups may run before this branch if safe and necessary. However, never invoke create/update/delete calls, send emails, open PRs, publish repositories, or deploy before checking the dry-run flag.

### 3.2. Do Not Simulate by Creating and Deleting Immediately

Never call a resource-creation API and immediately delete it afterward to mimic a dry-run. That still causes side effects: webhooks can fire, audit events are emitted, other users can observe the transient resource, costs may accrue, or cleanup might fail.

If the target system provides a dedicated plan, validate, preview, or dry-run API, call that API. Otherwise, construct the simulated result locally from inputs and known rules, and clearly note what remains unverified against the target system.

## 4. Classifying Actions by Safety Level

Before enabling `supportsDryRun`, classify the operations your action performs.

| Action category | Examples | Recommended handling |
| --- | --- | --- |
| Pure, no side effects | Normalize names, compute URLs, render content | Can support dry-run directly |
| Read-only | Read Catalog entity, check if project or namespace exists | Can support if queries cause no mutations and read permissions fit |
| Has preview/plan API | Terraform plan, Kubernetes server-side dry-run, validate API | Use target system's preview API and document limitations |
| Writes resources | Create repository, namespace, cloud resource | Support only if dry-run skips write APIs and emits mock outputs |
| Deletes or mutates state | Delete repo, rotate credentials, update production | Disabled by default unless safe target-supported preview exists |
| Sends notifications | Emails, chat messages, webhook events | Never send for real in dry-run; log simulation instead |
| Irreversible effects | Package publishing, billing, granting production access | Do not support unless an official preview mechanism exists |

An action may perform both reads and writes. For example, `ensureNamespace` might read the current namespace and create it if missing. During dry-run, the action can perform the read step to report whether the namespace already exists while skipping the creation call.

### 4.1. Drawing the Line Between Preview and Validation

Two outcomes must be distinguished:

- **Validated:** inputs satisfy the schema and local business rules.
- **Would change:** if executed for real, which resources the action expects to create or update.

If the action does not query the target system, never report that a resource definitely does not exist or will definitely succeed. Phrase outputs as projections based on the provided inputs.

## 5. Example Custom Action Simulating Namespace Creation

Suppose the Platform team has an API to create developer environment namespaces. The real run calls `client.ensureExists`; the dry-run branch logs the intent and returns projected outputs.

~~~ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

type NamespaceClient = {
  ensureExists(input: {
    name: string;
    owner: string;
  }): Promise<{ name: string }>;
};

export const createNamespaceAction = (client: NamespaceClient) =>
  createTemplateAction({
    id: 'acme:namespace:ensureExists',
    description: 'Ensures a developer namespace exists',
    supportsDryRun: true,
    schema: {
      input: {
        name: z =>
          z
            .string()
            .min(1)
            .regex(/^[a-z0-9-]+$/),
        owner: z => z.string().min(1),
      },
      output: {
        namespace: z => z.string(),
        preview: z => z.boolean(),
      },
    },
    async handler(ctx) {
      const { name, owner } = ctx.input;

      if (ctx.isDryRun) {
        ctx.logger.info(
          'DRY RUN: would ensure namespace ' + name + ' for ' + owner,
        );
        ctx.output('namespace', name);
        ctx.output('preview', true);
        return;
      }

      const namespace = await client.ensureExists({ name, owner });
      ctx.output('namespace', namespace.name);
      ctx.output('preview', false);
    },
  });
~~~

Crucially, `client.ensureExists` executes only after the dry-run branch. In simulation mode, the action returns the expected namespace name and sets `preview=true`. In a real run, it calls the API and returns the confirmed name with `preview=false`.

Mock outputs are helpful when subsequent steps need to verify expressions or display summaries. However, downstream steps must also support dry-run. Never feed a mock namespace into a real deploy action or another mutating API.

### 5.1. Using Simulated Outputs Consistently

When an action emits outputs in both modes, preserve the exact data types so templates can reference them cleanly:

| Output | Dry-run | Real run |
| --- | --- | --- |
| `namespace` | Projected name from input | Namespace name returned by API |
| `preview` | `true` | `false` |

Do not return fake IDs that look like production IDs if downstream steps could mistake them for real resources. If a mock ID is needed to test expressions, flag `preview=true` and use that ID only in steps that also support dry-run.

## 6. Using Dry-Run Actions in Templates

Templates invoke the custom action like any ordinary action. There is no need to add a custom `dryRun` parameter if the goal is to use Scaffolder's native dry-run mechanism:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: developer-namespace
  title: Create developer namespace
spec:
  owner: group:default/platform
  type: infrastructure
  parameters:
    - title: Namespace details
      required:
        - name
        - owner
      properties:
        name:
          title: Namespace
          type: string
        owner:
          title: Owner Group
          type: string
  steps:
    - id: ensureNamespace
      name: Check or create namespace
      action: acme:namespace:ensureExists
      input:
        name: ${{ parameters.name }}
        owner: ${{ parameters.owner }}
  output:
    text:
      - title: Namespace result
        content: |
          Namespace: ${{ steps.ensureNamespace.output.namespace }}
          Preview: ${{ steps.ensureNamespace.output.preview }}
~~~

When opened in the Template Editor and run as a dry-run, the action returns simulated outputs. When a developer clicks Create in the normal flow, the action calls the API and performs the operation.

### 6.1. Do Not Invent a Custom dryRun Parameter to Replace the Standard Mechanism

Some older templates define a boolean parameter named `dryRun` and use `if` conditions to skip publish steps. That is custom template logic; it does not replace `ctx.isDryRun` and `supportsDryRun`.

A `dryRun` parameter can still serve a business purpose, such as letting a user choose plan-only instead of deploy. However, never rely on it as a general safety barrier because users might pass a different value, templates can miss a condition on a step, or custom actions may still produce side effects.

If you need a plan/apply choice in production, define explicit permissions, approvals, and behavior for both modes. Scaffolder's dry-run remains a separate preview mechanism.

## 7. A Built-in Example from Backstage

The GitLab Scaffolder module includes the `gitlab:group:ensureExists` action supporting dry-run. Inside its `ctx.isDryRun` branch, the action skips calling the API to create a group, returns a mocked `groupId` of `42`, and finishes.

This example shows how mock outputs help templates test expressions depending on step outputs. The value `42` is purely preview data; it must never be treated as a real group ID or passed to a write action in the target system.

Some other built-in actions have their own dry-run support while others do not. Check the action documentation, source/schemas, and the installed action list for your running Backstage version. Never assume every action in a module supports dry-run just because one action in that module does.

## 8. Unit Testing an Action's Dry-Run Branch

Unit tests must prove the action does not call write methods when `ctx.isDryRun=true`. They should also verify simulated outputs and the real execution branch.

Test example:

~~~ts
it('does not create a namespace during dry run', async () => {
  const client = {
    ensureExists: jest.fn(),
  };
  const action = createNamespaceAction(client);
  const output = jest.fn();

  const ctx = {
    ...mockContext,
    isDryRun: true,
    input: {
      name: 'payments-dev',
      owner: 'group:default/payments',
    },
    output,
  };

  await action.handler(ctx);

  expect(client.ensureExists).not.toHaveBeenCalled();
  expect(output).toHaveBeenCalledWith('namespace', 'payments-dev');
  expect(output).toHaveBeenCalledWith('preview', true);
});
~~~

Add a test for the real execution path:

~~~ts
it('creates the namespace outside dry run', async () => {
  const client = {
    ensureExists: jest.fn().mockResolvedValue({ name: 'payments-dev' }),
  };
  const action = createNamespaceAction(client);
  const output = jest.fn();

  const ctx = {
    ...mockContext,
    isDryRun: false,
    input: {
      name: 'payments-dev',
      owner: 'group:default/payments',
    },
    output,
  };

  await action.handler(ctx);

  expect(client.ensureExists).toHaveBeenCalledWith({
    name: 'payments-dev',
    owner: 'group:default/payments',
  });
  expect(output).toHaveBeenCalledWith('preview', false);
});
~~~

### 8.1. Cases to Test

- Invalid inputs are rejected before calling the client.
- Dry-run invokes no create/update/delete methods.
- Dry-run emits outputs matching the same schema as a real run.
- Simulated outputs are clearly flagged as preview.
- Real run calls the client exactly once with validated inputs.
- Client errors cause the action to fail appropriately rather than reporting false success.
- Logs contain no tokens, passwords, or secrets.
- Every dry-run-capable action has dedicated tests for both `true` and `false` branches.

If an action makes multiple API calls, mock every client method capable of writing data and assert none are called during dry-run. Checking only a single primary create method can miss secondary side effects like emitting events or provisioning credentials.

## 9. Testing in the Template Editor and End-to-End Workflows

After unit tests pass, run the Template Editor to verify how actions compose together.

### Step 1 — Load Template Directory

Open `/create/edit`, select Load Template Directory, and point it to the folder containing `template.yaml` and the skeleton. Verify the template parses and the form renders properly.

### Step 2 — Enter Test Data

Use sandbox values, such as:

~~~yaml
name: payments-dev
owner: group:default/payments
region: ap-southeast-1
~~~

Never use production credentials or real secrets just to test a form. If an action requires a secret for a read-only lookup, use a narrowly scoped test credential.

### Step 3 — Run Dry-Run

Click Create in the Template Editor. Inspect the Dry-run result panel:

- Do rendered files have the expected names and contents?
- Did steps run, skip, or error as expected?
- Do logs describe projected actions without leaking sensitive data?
- Do simulated outputs have the right types and values?
- Did any action unexpectedly call a target system?

### Step 4 — Verify Downstream Steps

If step A returns simulated outputs to step B, verify step B also stays on its dry-run path and does not use mock values to create real resources. Also test cases where step A errors or omits output to confirm the workflow stops cleanly.

### Step 5 — Run for Real in a Sandbox Environment

Once dry-run succeeds, run a real task against a test namespace, repository, or project. Inspect actual side effects in the target system and compare them against the preview results. This is the true behavioral verification; dry-run does not replace it.

## 10. Permissions for Dry-Run

Dry-run is still a Scaffolder operation and must be governed. In particular, inline template dry-run lets clients submit arbitrary templates and values directly to the backend.

The Permission Framework provides:

| Permission | Role |
| --- | --- |
| `templateDryRunPermission` | Controls who may submit inline template dry-runs |
| `taskCreatePermission` | Required for direct dry-run endpoint requests |
| `actionExecutePermission` | Still checks each individual action executed during dry-run |

`templateDryRunPermission` applies to the `/v2/dry-run` endpoint and the `scaffolder:dry-run-template` backend action. The backend action calls the same endpoint using the caller's credentials. Never grant broader dry-run permissions than action execution permissions if actions can read sensitive data or perform expensive queries.

Illustrative policy restricting inline dry-run to a specific user:

~~~ts
import { templateDryRunPermission } from '@backstage/plugin-scaffolder-common/alpha';
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';

if (isPermission(request.permission, templateDryRunPermission)) {
  return {
    result: user?.info.userEntityRef === 'user:default/alice'
      ? AuthorizeResult.ALLOW
      : AuthorizeResult.DENY,
  };
}
~~~

This is an illustrative branch inside `PermissionPolicy.handle`; retain all other permission branches in your existing policy. Replace `user:default/alice` with an appropriate Group rule or service identity for your organization.

### 10.1. Controlling Sensitive Steps and Actions

Scaffolder can also restrict reading parameters, steps, and executing actions. This matters because dry-run must not become a backdoor for viewing internal metadata or invoking actions a user is unauthorized to use.

- Use `actionExecutePermission` to restrict actions.
- Use `templateParameterReadPermission` to hide sensitive parameters.
- Use `templateStepReadPermission` to control step visibility.
- Restrict who can submit inline template dry-runs.
- Restrict access to Template entities and the Catalog locations hosting templates.

Dry-run does not bypass action permission checks.

## 11. Secrets, Logs, and Auditing

Dry-run can still process sensitive inputs if submitted by templates or clients. Never log the entire `ctx.input` for debugging convenience.

Key points to keep in mind:

- Default environment secrets are omitted from action inputs in the current dry-run flow.
- Explicitly submitted task secrets can still reach actions; never assume all secrets are stripped.
- Never call `ctx.output` with tokens, passwords, private keys, or secrets.
- Logs should only include resource names, owner refs, validation status, and non-sensitive preview info.
- Use sandbox/read-only credentials if read checks against an API are needed.
- Never write secrets into preview files, task outputs, or audit payloads.

Scaffolder emits audit events for dry-runs. Related events carry `meta.isDryLog=true`; the `execute` event recording real task start/completion is not emitted during dry-run. This lets auditors distinguish previews from real executions.

## 12. Troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Action does not run in dry-run | Action does not declare `supportsDryRun` | Inspect action definition and step status |
| `ctx.isDryRun` is not `true` | Action has not opted in or is running a real task | Check `supportsDryRun` and which endpoint was called |
| Dry-run still creates resources | Check sits after write API call or a secondary side effect is unguarded | Move guard to top of handler and mock all write methods |
| Downstream step output is missing | Dry-run branch returns without calling `ctx.output` | Emit schema-compliant simulated outputs |
| Subsequent step uses mock ID to create real resource | Downstream action lacks dry-run branch or relies on unflagged output | Propagate preview state and protect every action |
| Template Editor fails to load local directory | Browser lacks File System Access API support or directory permission was denied | Use a compatible browser and grant directory access |
| CLI dry-run passes but Template Editor fails | CLI only validates the file; action/schema/runtime may fail | Run Template Editor and inspect action logs |
| API returns 403 | Missing `templateDryRunPermission`, `taskCreatePermission`, or `actionExecutePermission` | Check policy and caller identity |
| Action cannot see secret during dry-run | Environment secrets stripped from input or task secret not supplied | Use dummy test data; verify secret schema and request |
| Logs leak sensitive information | Handler logs full input or upstream responses | Mask/redact data and log only safe fields |
| Preview succeeds but real run fails | Preview does not verify real permissions, quotas, or target state | Run sandbox tests and verify real APIs/credentials |

### 12.1. Dry-Run Emits No Output

If the `ctx.isDryRun` branch returns immediately without calling `ctx.output`, downstream step expressions referencing that output evaluate to empty or `undefined`. Decide which outputs can be sensibly simulated and emit the same types as real outputs.

If no meaningful mock output can be synthesized, end the workflow at that step or make subsequent steps conditional. Never generate random fake IDs merely to silence template errors.

### 12.2. Dry-Run Succeeds Yet Causes Side Effects

Inspect everything executing before the guard:

- Does client initialization write data or register resources automatically?
- Does a helper create directories, locks, or files outside the workspace?
- Are events/notifications sent before checking the flag?
- Does it call another custom action that does not support dry-run?
- Are callbacks or background jobs spawned?

A safe action controls its entire call graph, not merely a single primary API line.

## 13. Example Application in DEVOPS_BACKSTAGE

The Platform team offers a Spring Boot service creation workflow:

1. Validate service name and owner Group.
2. Render skeleton and `catalog-info.yaml`.
3. Check expected Kubernetes namespace.
4. Create repository on GitHub Enterprise.
5. Create namespace and configure quotas.
6. Register Component in Software Catalog.

During dry-run:

- Validation step performs local data checks.
- `fetch:template` renders files into a temporary workspace.
- Namespace-check action can run a read-only query and return preview status.
- Repository publish action must not create a real repository; without a safe preview mode, that action is not marked `supportsDryRun`.
- Namespace creation action returns only projected outputs without calling write APIs.
- `catalog:register` should not create a real Catalog location during preview; use appropriate simulation behavior or skip that step.

During a real run in sandbox:

- Publish a test repository.
- Create a test namespace.
- Register the Component.
- Compare actual created resources against the preview outputs.

Separating preview and execution per action shows the Platform team which steps were simulated, which remain unverified, and which will produce real side effects when executed.

## 14. Production Dry-Run Rollout Checklist

- [ ] Defined dry-run goals and what results need to be previewed.
- [ ] Distinguished CLI validation, Template Editor dry-run, API dry-run, and real task runs.
- [ ] Verified your Backstage version supports the dry-run APIs used.
- [ ] Declared `supportsDryRun` only on actions with safe simulation branches.
- [ ] Checked `ctx.isDryRun` at the top of the handler before any side effects.
- [ ] Invoked only read-only APIs or plan/validate APIs where appropriate.
- [ ] Avoided create-then-delete simulation tricks.
- [ ] Emitted simulated outputs matching the real schema with explicit preview flags.
- [ ] Verified downstream actions also handle dry-run safely.
- [ ] Unit tests confirm no write methods are invoked.
- [ ] Real execution branch is tested separately.
- [ ] Tested Template Editor with both valid and invalid inputs.
- [ ] Verified dry-run and action execution permissions.
- [ ] Confirmed no secrets are logged or emitted in outputs.
- [ ] Checked audit events carry `meta.isDryLog`.
- [ ] Ran integration tests in sandbox before enabling the workflow for developers.
- [ ] Documented what preview covers and what still requires verification on target systems.

## 15. Hands-on Exercise

The Platform team wants to build a custom action `acme:namespace:ensureExists` to create developer namespaces in Kubernetes. The action takes `name` and `owner`, calls the Namespace API to create the namespace if missing, and returns `namespaceName` and `namespaceId`.

Implement the following:

1. Declare the action's input/output schemas.
2. Identify which validations can run during dry-run.
3. Add `supportsDryRun` and the `ctx.isDryRun` branch.
4. During dry-run, return projected `namespaceName`, `preview=true`, and skip calling the create API.
5. During a real run, call the client and return the real ID with `preview=false`.
6. Write a unit test proving `client.createNamespace` is not called during dry-run.
7. Write tests for the real run and API error cases.
8. Create a Template calling the action and displaying preview outputs.
9. Configure permissions so only the Platform Group can submit inline dry-runs if required by policy.
10. Run the Template Editor, inspect logs and output files, and then run a real task in a sandbox namespace.

**Reference hints:**

- Action IDs should use organizational namespacing and camelCase, e.g., `acme:namespace:ensureExists`.
- The dry-run branch must never call `client.createNamespace`.
- Simulated outputs must share the same data types as real outputs and carry a preview marker.
- Never feed a mock `namespaceId` into a real deploy action.
- Unit tests must assert zero side effects, not just log messages.
- The Template Editor shows simulation results; CLI `template dry-run` only checks the template file.
- The dry-run endpoint still enforces dry-run and per-action permissions.

## 16. Key Takeaways

- Dry-run previews workflow results, but it is safe only when each action properly implements a simulation branch.
- CLI `template dry-run` validates template files; Template Editor and the `/v2/dry-run` API run workflows in dry-run mode.
- Custom actions must declare `supportsDryRun=true` and inspect `ctx.isDryRun` inside their handler.
- Place the guard before any write API, publish, deploy, notification, or side effect.
- You can return simulated outputs to test downstream steps, provided they are marked as preview and mock IDs are never treated as real resources.
- If no safe simulation exists, do not enable `supportsDryRun` for that action.
- Dry-run does not replace unit tests, integration tests, or sandbox runs.
- `templateDryRunPermission`, `taskCreatePermission`, and `actionExecutePermission` remain essential for access control.
- Never write secrets to logs or outputs; task secrets may still be passed to actions.
- Track dry-run audit events separately and document the limits of preview results.

## References

1. [Backstage — Dry Run Testing](https://backstage.io/docs/features/software-templates/dry-run-testing/) — `supportsDryRun`, `ctx.isDryRun`, and action testing.
2. [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/) — Template Editor, loading local directories, dry-run results, file outputs, and action logs.
3. [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/) — `templateDryRunPermission`, `taskCreatePermission`, and `actionExecutePermission`.
4. [Backstage — Scaffolder CLI Module](https://backstage.io/docs/tooling/cli/module-scaffolder/) — `template dry-run` for validating template files.
5. [Backstage — Scaffolder DryRun API](https://backstage.io/docs/features/software-templates/api/dry-run/) — `POST /v2/dry-run` endpoint and response structure.
6. [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/) — `createTemplateAction`, schemas, handlers, and action context.
7. [Backstage — Audit Events](https://backstage.io/docs/features/software-templates/audit-events/) — audit events for dry-run and task execution.
8. [Backstage — GitLab Scaffolder Module](https://backstage.io/api/next/modules/_backstage_plugin-scaffolder-backend-module-gitlab.html) — `gitlab:group:ensureExists` action and dry-run example in a module.
9. [Backstage — Scaffolder Workflow Runner Tests](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend/src/scaffolder/tasks/NunjucksWorkflowRunner.test.ts) — testing `ctx.isDryRun`, outputs, and secret handling in dry-run.

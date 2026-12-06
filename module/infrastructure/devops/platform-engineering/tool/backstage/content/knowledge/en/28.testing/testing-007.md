# Using the Template Editor and Verifying Dry-Run Support per Action

## 1. Lesson Objectives

In DEVOPS_BACKSTAGE, Software Templates help developers create services, repositories, code structures, ownership metadata, and documentation through a self-service workflow. A template can run multiple Scaffolder actions: reading Catalog data, rendering skeletons, writing files, creating repositories, opening pull requests, registering entities, or calling DevOps systems.

Before putting a template into production use, you must verify its form, Nunjucks expressions, output data, and step ordering. Backstage provides the **Template Editor** along with **dry-run** mode to execute this check inside a temporary workspace. Dry-run lets you inspect rendered files, logs, and outputs of supporting actions.

A key takeaway of this lesson is accurately determining each action's level of dry-run support. A template may combine read-only actions, workspace-only file writers, actions that simulate writes, and actions that actually mutate external systems. You cannot assume every action is automatically simulated.

After completing this lesson, learners will be able to:

1. Open the Template Editor and load a template from a local directory.
2. Edit templates, verify parameter forms, and inspect rendered outputs.
3. Explain the Scaffolder dry-run execution flow.
4. Distinguish the `supportsDryRun` flag from the `ctx.isDryRun` branch.
5. Audit each action in a template and compile a dry-run support inventory.
6. Write custom actions with safe dry-run branches and appropriate simulated outputs.
7. Write unit tests proving actions produce no side effects during dry-run.
8. Recognize the limits of dry-run and know when sandbox integration tests are required.

## 2. The Template Editor in Backstage

The Template Editor is a template development tool built into the Scaffolder frontend. It allows loading a template from a local directory, editing YAML, previewing forms, running dry-runs, and inspecting results.

### 2.1. Opening the Template Editor

In the Backstage app:

1. Open the Scaffolder **Create** page.
2. Open the context menu in the top-right corner.
3. Select **Template Editor**.
4. Choose the option to load a template from a local directory.
5. Point to the directory containing the template descriptor, usually `template.yaml`.
6. Edit YAML or skeleton files in the editor.
7. Enter parameter values and run a dry-run.
8. Open the results panel to inspect logs, generated files, and outputs.

The Template Editor requires a browser supporting the **File System Access API** to read local directories. If your browser does not support this API, the directory picker may not appear or function. In that case, use a compatible browser or call the dry-run API from a development tool with backend access.

### 2.2. Workspace Panels

The UI may vary across plugin versions, but the workflow generally consists of:

| Panel | Purpose |
| --- | --- |
| Template source | Load and edit the template descriptor and related files |
| Form preview | Display parameter pages as developers will see them when running the template |
| Dry-run results | Display logs, files in the temporary workspace, and template outputs |

### 2.3. Template Editor vs. the Standard Template Run Page

The standard Create page lists templates registered in the Catalog. When a developer runs a template, Scaffolder creates a task and persists execution state for tracking.

The Template Editor is built for development. It accepts an inline template, parameter values, and directory contents, then calls the dry-run endpoint synchronously. Results return directly in the response; this is not a production task persisted to task history.

| Aspect | Standard Create Page | Template Editor |
| --- | --- | --- |
| Template source | Template entity in Catalog | Template from local directory/inline |
| Purpose | Provision software | Develop and test templates |
| Execution | Creates a Scaffolder task | Invokes dry-run |
| Task status | Has task ID and task events | Returns result directly |
| Output files | Published by actions | Temporary workspace files returned |
| External side effects | Occur per action | Safe only if actions properly implement dry-run branches |

### 2.4. Edits in the Editor Do Not Automatically Update Git

The Template Editor is for testing local contents. Changes must be saved back to the source directory and committed through the organization's template management workflow. Do not assume running a dry-run automatically writes changes into the Catalog or the template repository.

An effective workflow is:

1. Edit the template in the working directory.
2. Run dry-run and inspect outputs.
3. Save edited YAML and skeleton files.
4. Run unit tests for custom actions.
5. Commit changes to the template repository.
6. Let the Catalog ingest the updated template version.

## 3. What Does Dry-Run Do?

Dry-run is a simulated Scaffolder execution. The backend receives the template, values, secrets, and directory contents, prepares a temporary workspace, and runs the workflow in dry-run mode. Actions marked as supporting dry-run are invoked with a context having `isDryRun` set.

### 3.1. Processing Flow

~~~mermaid
flowchart TD
    A["Template Editor loads local directory"] --> B["Read template descriptor and skeleton"]
    B --> C["Developer enters parameter values"]
    C --> D["POST /api/scaffolder/v2/dry-run"]
    D --> E["Backend validates template and values"]
    E --> F["Create temporary workspace"]
    F --> G["Execute workflow steps"]
    G --> H{"Action supports dry-run?"}
    H -->|Yes| I["Invoke handler with isDryRun = true"]
    H -->|No| J["Skip action and log notice"]
    I --> K["Collect files, logs, and outputs"]
    J --> K
    K --> L["Return results to Template Editor"]
    L --> M["Developer inspects and refines template"]
~~~

Dry-run uses Scaffolder's workflow runner with a dry-run context. It does not create a regular task and does not complete publishing flows like a real execution.

### 3.2. Endpoint and Request Payload

The Template Editor calls the endpoint:

~~~http
POST /api/scaffolder/v2/dry-run
Content-Type: application/json
~~~

The request includes these main fields:

| Field | Meaning |
| --- | --- |
| `template` | Inline template descriptor, including parameters, steps, and outputs |
| `values` | Values entered into the parameter form |
| `secrets` | Secrets supplied for the dry-run if required by the template |
| `directoryContents` | List of files in the template directory, typically Base64-encoded |

Illustrative partial request:

~~~json
{
  "template": {
    "apiVersion": "scaffolder.backstage.io/v1beta3",
    "kind": "Template",
    "metadata": {
      "name": "create-payment-service"
    },
    "spec": {
      "parameters": [],
      "steps": []
    }
  },
  "values": {
    "name": "payment-service"
  },
  "secrets": {},
  "directoryContents": [
    {
      "path": "skeleton/README.md",
      "base64Content": "IyBQYXltZW50IFNlcnZpY2U="
    }
  ]
}
~~~

The example above illustrates only the payload structure. The Template Editor constructs the request automatically from the opened folder; you do not manually Base64-encode files when using the UI.

### 3.3. Response

The dry-run response typically includes:

- `log`: messages ordered by step execution.
- `directoryContents`: files after workflow processing, including paths and serialized contents.
- `output`: outputs declared by the template or produced by actions.

These results allow verifying:

- Whether Nunjucks expressions rendered cleanly.
- Whether files were created in the expected directories.
- Whether file contents have empty or wrong values.
- Whether action outputs match expected data types.
- Which actions ran and which were skipped.

### 3.4. Dry-Run Is Not an Automatic Sandbox for All Side Effects

Dry-run does not automatically convert every HTTP request, database write, repository publish, or webhook call into a no-op. It relies on each action declaring support and implementing dry-run handling.

If an action declares dry-run support yet its handler still invokes a repository creation API, real side effects will still happen. Thus, you must verify both support metadata and the handler implementation of every action.

## 4. Two Requirements for a Safe Dry-Run Action

For custom actions built with `createTemplateAction`, check two layers.

### 4.1. Declare `supportsDryRun`

The action must declare:

~~~ts
supportsDryRun: true,
~~~

This declares that the action agrees to be invoked during dry-run. If this flag is omitted or `false`, Scaffolder may skip the action during simulation and log a message.

### 4.2. The Handler Must Check `ctx.isDryRun`

Inside the handler, check:

~~~ts
if (ctx.isDryRun) {
  // Simulate results without performing real side effects.
  return;
}
~~~

`supportsDryRun` only permits the action to run. It does not block code from writing data or calling external systems. The handler must branch on `isDryRun` before performing any state-mutating operations.

### 4.3. Check Order Inside the Handler

Check `isDryRun` before any side-effecting operations such as:

- Creating repositories or branches.
- Pushing commits.
- Opening pull requests or merge requests.
- Creating webhooks.
- Writing secrets or environment variables.
- Modifying branch protection.
- Creating deployments or updating Kubernetes resources.
- Registering Catalog locations.
- Writing to business databases.

Pure validation may run before the dry-run branch provided it causes no side effects. Never call a mutating API first and check `isDryRun` afterward.

## 5. Classifying Dry-Run Support Levels

When auditing a template, classify each action by its actual behavior rather than its action name.

| Level | Characteristics | Dry-Run Verdict |
| --- | --- | --- |
| A. Fully supported | Declares support, handler simulates side effects and returns matching outputs | Safe for testing workflow within simulated scope |
| B. Partially supported | Only some branches/inputs simulated or relies on live read dependencies | Document limits and test each branch separately |
| C. Read-only | Mutates nothing; may query external data to validate | Runnable if permissions, rate limits, and data match |
| D. Unsupported | Does not declare `supportsDryRun` or rejects dry-run | Action may be skipped; requires sandbox integration testing |
| E. Misconfigured | Sets `supportsDryRun` yet handler still triggers side effects | Unsafe; must fix before using in Template Editor |

A mutating action can still earn level A if it accurately simulates results and skips real writes. Conversely, a read-only action still requires reviewing API calls, rate limits, and permissions.

## 6. Building an Action Inventory for Each Template

Auditing dry-run support per step is part of template review. Do not stop at seeing a template finish without errors.

### 6.1. Listing Action IDs

You can view available actions in the Scaffolder UI or query the API:

~~~http
GET /api/scaffolder/v2/actions
~~~

This endpoint returns details such as ID, description, examples, and schema. Its response does not include `supportsDryRun`. Therefore, the actions list only confirms an action is registered and documents its inputs/outputs; it cannot determine dry-run support.

### 6.2. Inspecting Action Source Code

For each action ID in the template:

1. Identify the package/module providing the action.
2. Locate where the action is constructed with `createTemplateAction` or registered in the Actions Service.
3. Check `supportsDryRun`.
4. Read the full handler, especially all external API calls.
5. Locate the `ctx.isDryRun` branch.
6. Verify outputs produced in the simulated branch.
7. Check unit tests proving no side effects occur.

Do not guess from descriptions like "create repository" or "fetch data." Verify the implementation of the exact package version installed in your Backstage app.

### 6.3. Per-Template Inventory Table

Maintain an audit table for each template:

| Step ID | Action ID | Package/Module | `supportsDryRun` | Has `isDryRun` Branch? | Real Side Effects | Simulated Output | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `write-catalog` | `catalog:write` | Scaffolder backend | Yes | No external side effects beyond workspace | Writes workspace file | File descriptor | A |
| `lookup-owner` | `acme:team:lookup` | Custom module | Yes | Yes | Reads Catalog | Team ref/name | A or C |
| `publish-repo` | `publish:github` | GitHub module | Check source | Check handler | Creates repo / pushes commit | Per implementation | Unverified |
| `register` | `catalog:register` | Scaffolder backend | Check source | Check handler | Registers Catalog location | Per implementation | Unverified |

Values in this table illustrate how to record an inventory. Replace them with findings from inspecting the actual package versions running in your portal.

### 6.4. Version Verification

Dry-run support can change across Backstage or action module releases. When upgrading:

- Check changelogs of action-providing packages.
- Inspect the source of the exact installed version.
- Re-run dry-run unit tests.
- Re-run the Template Editor on critical templates.
- Update the inventory whenever an action adds or drops support.

Never copy conclusions from one package version to another without checking.

## 7. Examples of Actions in Backstage Source

The following examples show how to inspect action source code. These are reference observations from Backstage source; verify against your installed release before applying conclusions to your portal.

### 7.1. `catalog:write`

`catalog:write` declares dry-run support. Its handler writes `catalog-info.yaml` into the Scaffolder workspace. During dry-run, that workspace is the temporary directory Scaffolder collects and returns to the Template Editor.

Inspectable outcomes:

- Whether `catalog-info.yaml` was created.
- Whether entity kind/name match expectations.
- Whether owner, system, and annotations rendered properly.
- Whether `source-template` metadata was added per context.

This action is a solid example of workspace file writes testable via dry-run. Writing to a temporary workspace does not mean a repository has been published.

### 7.2. `catalog:fetch`

`catalog:fetch` reads entities from the Catalog by entity reference and declares `supportsDryRun`. It can return an entity or list of entities for downstream steps.

When testing:

- Use a valid entity ref.
- Use a non-existent entity ref.
- Test optional behavior.
- Verify user read permissions for the entity.
- Verify output contains the right entity ref and fields.

This is a read action; it does not prove Catalog-writing or repository-publishing actions will succeed.

### 7.3. `publish:github:pull-request`

In the GitHub Scaffolder module source, `publish:github:pull-request` declares `supportsDryRun` and checks `ctx.isDryRun`. Its dry-run branch logs details, emits simulated outputs such as target branch, remote URL, and a mock pull request number, and returns before calling pull request creation APIs.

This demonstrates that an action with real-world side effects can still support dry-run when its handler simulates outputs and skips mutating API calls.

When reviewing similar actions, verify:

- The dry-run branch runs before pull request creation.
- Outputs match the exact field names and types expected by the template.
- Simulated outputs are clearly identifiable as test data.
- No real commits, branches, or pull requests are created.

### 7.4. `catalog:register`

In the referenced source of `catalog:register`, the handler calls the Catalog API to add a location and does not declare `supportsDryRun`. The fact that the action may also invoke the Catalog with a `dryRun` option in a follow-up check does not make the whole handler dry-run-safe: the initial location-add call can already cause side effects.

Therefore, never conclude `catalog:register` supports dry-run simply from spotting the keyword `dryRun` inside its implementation. Inspect the full execution order and the action's support flag.

When an action is not marked as supported, the Template Editor may skip that step. Seeing no Catalog entity after a dry-run is not necessarily a template bug; inspect the logs and run dedicated sandbox integration tests.

## 8. Writing a Custom Action with Dry-Run Support

Suppose DEVOPS_BACKSTAGE includes an action that looks up team information from the Catalog and returns the team name to write into a README.

### 8.1. Action Definition

~~~ts
import { InputError } from '@backstage/errors';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { CatalogService } from '@backstage/plugin-catalog-node';

export function createTeamLookupAction(options: {
  catalog: CatalogService;
}) {
  return createTemplateAction({
    id: 'acme:team:lookup',
    description: 'Looks up a team entity by entity reference',
    supportsDryRun: true,
    schema: {
      input: {
        teamRef: z => z.string(),
      },
      output: {
        teamName: z => z.string(),
      },
    },
    async handler(ctx) {
      const { teamRef } = ctx.input;

      if (ctx.isDryRun) {
        ctx.logger.info('Dry-run: would look up team ' + teamRef);
        const teamName = teamRef.split('/').pop() || 'sample-team';
        ctx.output('teamName', teamName);
        return;
      }

      const entity = await options.catalog.getEntityByRef(teamRef, {
        credentials: await ctx.getInitiatorCredentials(),
      });

      if (!entity || entity.kind !== 'Group') {
        throw new InputError('Team entity was not found: ' + teamRef);
      }

      ctx.output('teamName', entity.metadata.name);
    },
  });
}
~~~

In this example:

- `supportsDryRun` allows Scaffolder to invoke the handler during simulation.
- `ctx.isDryRun` separates simulated runs from real runs.
- The dry-run branch emits schema-valid output.
- The dry-run branch makes no Catalog API call.
- The live branch uses the task initiator's credentials.
- `InputError` provides clear input failure feedback.

This is an illustrative example; verify `CatalogService` types and schema callbacks against your installed release.

### 8.2. Do Not Simply Return Empty

If an action feeds inputs to a downstream step, the dry-run branch should emit simulated outputs matching the expected types. For instance:

~~~ts
if (ctx.isDryRun) {
  ctx.output('repositoryUrl', 'https://git.example.test/acme/payment-service');
  ctx.output('repositoryId', 'dry-run-repository-id');
  return;
}
~~~

Returning without emitting outputs causes downstream step expressions to receive `undefined`, preventing data flow validation.

Simulated outputs must:

- Conform to the output schema.
- Match the structure of real outputs.
- Be clearly recognizable as test values.
- Contain no tokens or secrets.
- Never form URLs that could be mistaken for production repositories.

## 9. Testing Custom Actions

Every action with a dry-run branch must have a unit test proving that branch does not call side-effecting dependencies.

### 9.1. Testing the Dry-Run Branch

~~~ts
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import { createTeamLookupAction } from './teamLookup';

describe('acme:team:lookup', () => {
  it('returns a simulated output without calling the catalog', async () => {
    const catalog = {
      getEntityByRef: jest.fn(),
    };
    const action = createTeamLookupAction({ catalog: catalog as any });

    const context = createMockActionContext({
      input: {
        teamRef: 'group:default/team-payments',
      },
    });

    await action.handler({
      ...context,
      isDryRun: true,
    });

    expect(catalog.getEntityByRef).not.toHaveBeenCalled();
    expect(context.output).toHaveBeenCalledWith(
      'teamName',
      'team-payments',
    );
  });
});
~~~

This test confirms two things: the Catalog was not called and the simulated output was emitted properly.

### 9.2. Testing the Live Run Branch

~~~ts
it('reads the team from the catalog during a real run', async () => {
  const catalog = {
    getEntityByRef: jest.fn().mockResolvedValue({
      kind: 'Group',
      metadata: { name: 'team-payments' },
    }),
  };
  const action = createTeamLookupAction({ catalog: catalog as any });

  const context = createMockActionContext({
    input: {
      teamRef: 'group:default/team-payments',
    },
  });

  await action.handler({
    ...context,
    isDryRun: false,
  });

  expect(catalog.getEntityByRef).toHaveBeenCalled();
  expect(context.output).toHaveBeenCalledWith(
    'teamName',
    'team-payments',
  );
});
~~~

Testing the live branch confirms adding dry-run support did not break production behavior.

### 9.3. Testing Against Secret Leaks

Never log the entire `ctx.input` or `secrets` object. When an action requires tokens:

- Use credential providers or initiator credentials as designed.
- Never emit outputs containing tokens.
- Never log `Authorization` headers.
- Assert the logger never receives secret values.
- Verify both dry-run and live branches.

## 10. Actions Registered via the Actions Service

Some systems register actions through the Actions Service instead of building a `TemplateAction` directly. When Scaffolder adapts an Actions Service action into a `TemplateAction`, dry-run support is derived from metadata:

~~~ts
supportsDryRun =
  action.attributes?.readOnly === true &&
  action.attributes?.destructive === false;
~~~

This means the service action must explicitly set both attributes:

- `readOnly` must be `true`.
- `destructive` must be `false`.

If either attribute is missing or fails the condition, the action is not considered dry-run-supported under this mapping.

For write-capable actions, never set `readOnly=true` merely to force them into dry-run. Design a separate simulation action or migrate the write operation into a custom action with a safe `isDryRun` branch.

## 11. Running the Template Editor and Inspecting Results

### 11.1. Preparing the Directory

A simple template directory:

~~~text
create-payment-service/
├── template.yaml
└── skeleton/
    ├── catalog-info.yaml
    ├── README.md
    └── mkdocs.yml
~~~

Verify:

- `template.yaml` is valid for its `apiVersion`.
- The skeleton sits in the exact path referenced by the template.
- Nunjucks expressions reference accurate parameter names.
- No `.env`, token, or credential files exist inside the directory.
- Files required for outputs are present in source.

### 11.2. Running Dry-Run

1. Load the template directory into the Template Editor.
2. Inspect the parameter form.
3. Enter representative values for a new service.
4. Run dry-run.
5. Read logs step by step.
6. Inspect rendered files in the resulting workspace.
7. Check action outputs.
8. Identify skipped or failed steps.
9. Update the template and re-run.

### 11.3. Inspecting Logs per Action

For each step, record:

- Action ID.
- Step ID.
- Rendered inputs.
- Status: executed, skipped, or failed.
- Emitted outputs.
- Skip reason if unsupported for dry-run.

Never treat a "completed" log line as proof the whole template was tested. Unsupported actions may have been skipped, leaving those steps' logic unverified.

### 11.4. Inspecting Output Files

Open every file in the result:

- Does `README` have the right name, owner, system, and description?
- Does `catalog-info.yaml` have accurate entity refs and annotations?
- Is `mkdocs.yml` well-formed?
- Do internal links point to valid pages?
- Are any unrendered Nunjucks placeholders left behind?
- Were files overwritten or created at duplicate paths?
- Are Unicode text and binary files handled cleanly?

For critical files, add automated assertions in CI instead of relying purely on manual inspection.

## 12. Example Template and Action Inventory

The template below illustrates preparing a Catalog file and simulating a pull request. `catalog:register` is placed last to represent a side-effecting step that requires separate verification.

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: update-payment-service
  title: Update payment service metadata
spec:
  owner: group:default/platform
  type: service
  parameters:
    - title: Service details
      required:
        - name
        - owner
      properties:
        name:
          type: string
          title: Component name
        owner:
          type: string
          title: Owner entity reference
        repoUrl:
          type: string
          title: Existing repository URL
  steps:
    - id: write-catalog
      name: Write catalog descriptor
      action: catalog:write
      input:
        entity:
          apiVersion: backstage.io/v1alpha1
          kind: Component
          metadata:
            name: ${{ parameters.name }}
          spec:
            type: service
            lifecycle: production
            owner: ${{ parameters.owner }}

    - id: create-pr
      name: Preview metadata pull request
      action: publish:github:pull-request
      input:
        repoUrl: ${{ parameters.repoUrl }}
        branchName: update-catalog-metadata
        title: Update catalog metadata
        description: Update the component descriptor

    - id: register
      name: Register catalog location
      action: catalog:register
      input:
        catalogInfoUrl: https://github.com/acme/payment-service/blob/main/catalog-info.yaml

  output:
    links:
      - title: Repository
        url: ${{ steps['create-pr'].output.remoteUrl }}
~~~

In this example:

- `catalog:write` writes the descriptor into the temporary workspace and can be verified via output files.
- `publish:github:pull-request` can emit simulated outputs if the installed action version supports dry-run and retains the simulation branch.
- `catalog:register` must be verified separately. In the referenced source, this action does not declare dry-run support and performs live location registration.

When running the Template Editor, inspect the logs of the `register` step to see how it was handled. Do not assume a location was registered just because template dry-run succeeded.

## 13. When Templates Include Actions Without Dry-Run Support

You do not always need to replace actions solely so the Template Editor can run every step. Determine what can be verified via simulation and what needs integration testing.

### 13.1. Keep the Action and Test in a Sandbox

If an action performs an important write and does not support dry-run:

1. Keep the action in the template if business requirements need it.
2. Test its input schema and permissions separately.
3. Verify preceding steps produce all required inputs for the action.
4. Run the template in a Git/Catalog sandbox.
5. Verify real side effects.
6. Clean up test resources using an allowlist.

### 13.2. Write a Simulating Wrapper Action

If your organization owns the integration, you can build a wrapper custom action:

- Accepts the same inputs as the provider action.
- Emits only simulated outputs during dry-run.
- Delegates to the provider action/service during live runs.
- Enforces permissions and credentials.
- Tests both branches.

Never write a wrapper just to mark support while still invoking the live write action inside the dry-run branch.

### 13.3. Use Step Conditions Intentionally

Templates can use step conditions to decide whether an operation runs in a business workflow—for example, a parameter skipping publishing during a review mode.

However, a user parameter named `dryRun` is not equivalent to Scaffolder's `ctx.isDryRun`. A user-supplied parameter does not engage backend dry-run mode and does not replace action support flags.

When using parameters to gate steps:

- Choose business-meaningful names like `skipPublish` or `createPullRequest`.
- Validate values and user permissions.
- Never allow users to toggle modes that bypass security policies.
- Still retain `ctx.isDryRun` checks inside custom actions.

## 14. Permissions and Data Protection

Dry-run is still a backend API that reads templates, queries the Catalog, and executes actions. It is not an unauthenticated public debug endpoint.

### 14.1. Dry-Run Permissions

Backstage defines a permission for template dry-runs, including `templateDryRunPermission` named `scaffolder.template.dry-run`. If your app uses a deny-by-default permission policy, configure policy rules so authorized users can open the Template Editor and run dry-runs.

Actions must still enforce access permissions on the APIs they invoke. Never grant overly broad permissions solely to make the Template Editor work.

### 14.2. Secrets

- Never embed real tokens in template YAML or skeletons.
- Never place secrets into action outputs.
- Never log the full `input` object.
- Never upload `.env` or credential files into the Template Editor.
- Use dedicated test secrets if testing secret flows.
- Test secret redaction in custom action logs.

Dry-run does not make secrets safe public data. A buggy custom action can still leak secrets to logs or outputs.

### 14.3. Local Directory Contents

Before loading a template directory, inspect its contents:

- Remove `.git` and personal config files.
- Remove private keys, tokens, and credentials.
- Exclude large unnecessary build artifacts from templates.
- Keep only relevant skeleton and template files.
- Ensure file paths do not escape the template directory.

## 15. Dry-Run in CI

Critical templates should be tested automatically. You can call the same dry-run API used by the Template Editor, or run action/template-level tests depending on CI infrastructure.

### 15.1. Suggested CI Workflow

~~~mermaid
flowchart TD
    A["Pull request modifies template"] --> B["Validate YAML and schema"]
    B --> C["List action IDs in steps"]
    C --> D["Cross-check action inventory"]
    D --> E["Unit test custom actions"]
    E --> F["Dry-run template with fixture values"]
    F --> G["Inspect logs and output files"]
    G --> H{"Any unsupported actions?"}
    H -->|Yes| I["Require sandbox integration test"]
    H -->|No| J["Check output assertions"]
    I --> K["Run sandbox integration test"]
    J --> L["Build and merge gate"]
    K --> L
~~~

### 15.2. Output File Assertions

Do not assert only HTTP success. CI should check:

- `catalog-info.yaml` exists.
- Component name matches the input parameter.
- Owner ref is valid.
- Required annotations are present.
- README has the right service name and team.
- No unrendered placeholders remain.
- Output links have valid schemas and URLs.
- Required steps were not skipped.

### 15.3. Checking Unsupported Actions

CI should compare template steps against the action inventory. If a template includes an action without dry-run support:

- Record the step ID and action ID.
- Do not mark dry-run as full workflow coverage.
- Require a matching sandbox integration test.
- Alert if a previously supported action loses `supportsDryRun` after an upgrade.

### 15.4. Distinguishing Three CI Outcomes

| Outcome | Meaning |
| --- | --- |
| Dry-run passes, no skipped steps | Template and simulated actions executed as expected |
| Dry-run passes, unsupported steps present | Only supported subset was simulated; integration evidence still missing |
| Dry-run fails | Template, inputs, actions, or dry-run dependencies have errors needing investigation |

Never collapse the first two outcomes into a single "fully tested" status.

## 16. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Template Editor not visible | Browser lacks File System Access API or frontend plugin omits editor | Use a compatible browser and verify Scaffolder frontend setup |
| Unable to pick directory | Filesystem access denied | Grant directory access and retry |
| Template YAML invalid | Wrong `apiVersion`, `kind`, or schema | Fix descriptor before testing actions |
| Parameter form missing fields | Invalid schema or unmet conditional parameter | Inspect `spec.parameters` and `when` values |
| Output file missing | File-writing action skipped or wrong `targetPath` | Read logs and check dry-run support |
| Action skipped | `supportsDryRun` omitted or action service lacks required attributes | Check source/module and action inventory |
| Action sets flag `true` yet writes real data | Handler fails to check `ctx.isDryRun` before side effects | Add simulation branch and unit tests |
| Downstream step gets `undefined` | Upstream step skipped or emitted no simulated output | Emit schema-valid mock outputs or run integration test |
| `catalog:register` creates no entity | Step skipped during dry-run | Use sandbox run to test live registration |
| Dry-run returns 403 | `scaffolder.template.dry-run` or action permission denied | Inspect policy and user identity |
| Output contains token | Action logs/outputs leak secrets | Fix redaction, stop logging inputs/secrets, and add tests |
| Unicode files render garbled | Browser/API transfer or version-specific encoding issue | Check Scaffolder version and decoded output files |
| Dry-run times out | Action makes slow external calls or template is huge | Mock providers, shrink fixtures, and inspect timeouts |
| Dry-run passes yet live template fails | Unsupported actions, provider credentials, permissions, or untested side effects | Run sandbox integration tests and check real task logs |

## 17. Template Review Checklist

### Template Editor

- [ ] Loaded the right template directory.
- [ ] Template descriptor matches `apiVersion` and schema.
- [ ] Parameter form renders accurately.
- [ ] Executed dry-run with representative inputs.
- [ ] Reviewed logs for every step.
- [ ] Inspected all output files.
- [ ] Verified output links and output values.
- [ ] Saved changes back to the source repository.

### Action Dry-Run Support

- [ ] Listed all action IDs across steps.
- [ ] Identified the package/module for each action.
- [ ] Checked `supportsDryRun` or action service attributes.
- [ ] Read handlers to locate `ctx.isDryRun`.
- [ ] Dry-run branch executes before all side effects.
- [ ] Simulated outputs match schema and support downstream steps.
- [ ] Unsupported actions flagged for integration testing.
- [ ] Unit tests prove no mutating APIs are called during dry-run.

### Security and CI

- [ ] Dry-run permissions configured properly.
- [ ] No secrets exist inside the template directory.
- [ ] No credentials are logged or emitted in outputs.
- [ ] CI verifies critical files and outputs.
- [ ] CI warns when unsupported steps exist.
- [ ] Sandbox integration tests cover real side effects.

## 18. Hands-On Exercise

Create or update a template for the `payment-service` Component in DEVOPS_BACKSTAGE.

1. Create a template directory containing `template.yaml`, `README.md`, and a `catalog-info.yaml` skeleton.
2. Open the Template Editor from the Create page.
3. Load the local directory and enter service name and owner.
4. Add the `catalog:write` action to generate the descriptor in the workspace.
5. Add custom action `acme:team:lookup` with `supportsDryRun` and `ctx.isDryRun`.
6. Implement a dry-run branch returning a simulated `teamName`.
7. Write a unit test proving the Catalog API is not called during dry-run.
8. Write a unit test for the live branch proving lookup works.
9. Add `publish:github:pull-request` if the installed module supports simulation.
10. Add `catalog:register` and inspect source/version to determine its dry-run status.
11. Run the Template Editor and log which actions ran and which were skipped.
12. Inspect `catalog-info.yaml`, `README`, and output links.
13. Run a sandbox integration test for unsimulated Catalog registration or repository publishing actions.
14. Produce an action inventory for the template.
15. Add dry-run and output assertions to CI.

**Expected outcome:** learners can use the Template Editor to inspect forms and rendered files, accurately identify which actions support dry-run, write safe simulating custom actions, and distinguish dry-run evidence from testing live side effects.

## 19. References

- [Backstage – Dry Run Testing](https://backstage.io/docs/features/software-templates/dry-run-testing/)
- [Backstage – Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/)
- [Backstage – Software Templates](https://backstage.io/docs/features/software-templates/)
- [Backstage – Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Backstage – TemplateAction API](https://backstage.io/api/stable/interfaces/_backstage_plugin-scaffolder-node.index.TemplateAction.html)
- [Backstage – Scaffolder Backend API](https://backstage.io/api/stable/modules/_backstage_plugin-scaffolder-backend.html)
- [Backstage – Release v1.4.0: Template Editor and dry-run](https://backstage.io/docs/releases/v1.4.0-next.0-changelog/)
- [Backstage – Release v1.55.0: dry-run permission](https://backstage.io/docs/releases/v1.55.0-changelog/)
- [Backstage – TemplateActionRegistry source](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend/src/scaffolder/actions/TemplateActionRegistry.ts)
- [Backstage – Scaffolder router source](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend/src/service/router.ts)
- [Backstage – catalog:write source](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend/src/scaffolder/actions/builtin/catalog/write.ts)
- [Backstage – catalog:fetch source](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend/src/scaffolder/actions/builtin/catalog/fetch.ts)
- [Backstage – catalog:register source](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend/src/scaffolder/actions/builtin/catalog/register.ts)
- [Backstage – GitHub pull request action source](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend-module-github/src/actions/githubPullRequest.ts)

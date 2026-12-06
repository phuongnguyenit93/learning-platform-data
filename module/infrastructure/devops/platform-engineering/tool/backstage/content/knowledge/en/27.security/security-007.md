# Protecting Data in Logs, Task Outputs, and Published Documentation

> **Chapter: Security.** In **DEVOPS_BACKSTAGE**, data can leave its point of origin along multiple paths: the backend writes logs, Scaffolder stores task parameters and outputs, CI builds TechDocs artifacts, and storage distributes documentation to readers. A token hidden from the UI can still be recorded in logs, task history, generated files, or published documentation. This lesson covers data classification, keeping secrets out of logs and task outputs, restricting task visibility, vetting TechDocs content, and designing a secure publishing pipeline.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Classify data as public, internal, sensitive, or secret.
2. Trace data flows from requests to logs, task stores, repositories, and TechDocs storage.
3. Design structured logging without recording tokens, cookies, passwords, or raw payloads.
4. Understand Backstage logger redaction and its limitations.
5. Inject secrets into Scaffolder actions via `environment.secrets`.
6. Keep secrets out of template parameters, task outputs, step outputs, and generated files.
7. Restrict who can view tasks, steps, and logs using the Permission Framework.
8. Use audit events for task traceability without logging secrets.
9. Vet documentation content before building and publishing TechDocs.
10. Distinguish HTML sanitization from data confidentiality and access control.
11. Separate permissions among CI publishers, TechDocs backend, and readers.
12. Build checklists, tests, and incident response procedures for leaked sensitive data.

## 2. Classify Data Before Processing

Data cannot be protected without defining its sensitivity level and authorized audience. Classify data early when designing APIs, actions, log events, and documentation.

| Level | Data category | Examples in DEVOPS_BACKSTAGE | Handling |
|---|---|---|---|
| Public | Safe for broad release | Portal user guides, public APIs, product names | Can be logged or published after review |
| Internal | For employees/organization only | Component names, team owners, internal service diagrams | Store only in internal systems; limit by purpose |
| Sensitive | Poses risk if exposed | Personal emails, internal hostnames, request payloads, deployment topology, task parameters | Restrict access, mask or summarize prior to logging/publishing |
| Secret | Grants privileges or allows impersonation | OAuth tokens, API keys, passwords, private keys, session cookies, database URLs with credentials | Secret manager; pass only to backend/actions needing them; never log or publish |

Data sensitivity can change with context. A service name alone may be Internal, whereas a service name paired with production hostnames, vulnerable versions, and maintenance windows can become Sensitive.

### 2.1 Purpose-Based Handling Rules

- **Logs** must tell what happened, where, when, and the outcome. They do not need full requests or responses.
- **Task outputs** must pass results needed by subsequent steps or users. They do not need to return credentials used to perform the action.
- **Published documentation** must help readers operate and develop software. It does not need secrets, personal data, or infrastructure details exceeding the target audience.

### 2.2 Identifying Data Owners

Each data source should have an accountable owner:

- Service owner: classifies service-specific data and operational docs.
- Platform team: defines log fields, Scaffolder policies, and TechDocs pipelines.
- Security team: defines secret handling, DLP, retention, and incident response.
- Repository owner: reviews content prior to merge and publish.
- Backstage operator: secures configuration, plugins, task stores, log storage, and docs storage.

Never assign data security responsibility solely to template or doc authors. Pipelines and access controls must be enforced at the platform level.

## 3. Data Flows and Common Leak Points

A typical self-service flow spans several storage locations:

```mermaid
flowchart TD
  USER["Developer / Request"] --> FORM["Scaffolder form"]
  FORM --> TASK["Task parameters and task store"]
  SECRET["Secret manager / runtime environment"] --> ACTION["Backend action"]
  TASK --> ACTION
  ACTION --> PROVIDER["Git / CI / Cloud / Kubernetes"]
  ACTION --> OUTPUT["Task events, step outputs, task result"]
  OUTPUT --> TASKSTORE["Task database and log stream"]
  PROVIDER --> REPO["Generated repository"]
  REPO --> CI["Docs build and security scan"]
  CI --> ARTIFACT["TechDocs artifact storage"]
  ARTIFACT --> TDB["techdocs-backend"]
  TDB --> READER["TechDocs Reader"]
  ACTION --> LOG["Backend logs / SIEM"]
```

Checkpoints to control:

| Point | Potentially exposed data | Primary control |
|---|---|---|
| HTTP request | `Authorization` header, cookies, body | Never log raw headers/body; redact sensitive fields |
| Backend logger | Runtime tokens, upstream errors, config | Log field allowlist, sanitize messages, root logger redaction |
| Scaffolder form | User-entered parameters | Never ask for secrets via forms |
| Task store | Parameters, step events, outputs, task metadata | Secret context, output minimization, task permissions |
| Generated workspace | Config files, `.env`, temporary credentials | Never write secrets into workspace; cleanup |
| Git repository | Source code, YAML, Markdown, build config | Secret scanning, PR review, branch protection |
| TechDocs artifact | HTML, JSON, images, static files | Content scan, storage ACLs, publication approval |
| Log platform | Log copies and retention | RBAC, encryption, retention, and auditing |

A logged secret can persist across log aggregation, backups, SIEMs, exports, and incident copies. Deleting a log line in one dashboard does not purge every copy. If a credential leaks, revoke/rotate it first, then handle stored copies.

## 4. Protecting Data in Backend Logs

Logs must suffice for diagnostics without becoming replicas of requests, database records, or secret stores.

### 4.1 Log Only Required Fields

Example safe log for triggering a deployment:

```ts
logger.info('Deployment request accepted', {
  operationId,
  entityRef,
  environment,
  actorRef,
  correlationId,
});
```

These fields locate the operation and actor without recording credentials or full payloads.

Avoid the following:

```ts
// Do not log full requests
logger.info('Request received', { headers: req.headers, body: req.body });

// Do not log tokens or credentials
logger.debug('Using provider token', { token });

// Do not concatenate raw upstream responses into messages
logger.error('Provider request failed', {
  response: sanitizedResponse,
});
```

Upstream errors can include request headers, URLs containing query secrets, bodies, or account details. Translate them into vetted error codes and correlation IDs.

### 4.2 Use Structured Logging

Prefer brief log messages paired with metadata objects following a stable schema:

```ts
logger.warn('Deployment provider request failed', {
  provider: 'argo-cd',
  operation: 'trigger',
  entityRef,
  statusCode: safeStatusCode,
  errorCode: normalizedErrorCode,
  correlationId,
});
```

Do not dump arbitrary objects into logs simply because the logger supports structured fields. Define permitted fields and strip fields such as `token`, `password`, `authorization`, `cookie`, `clientSecret`, `privateKey`, `requestBody`, or `rawResponse`.

If log text contains user-controlled data, strip or escape CR/LF and control characters to prevent log injection or forging multi-line log entries.

### 4.3 Backstage Root Logger Redaction

The Backstage root logger supports redacting recognized sensitive configuration values. Log levels, metadata, per-plugin/message overrides, and `redactAllowlist` can be configured.

Example configuration:

```yaml
backend:
  logger:
    level: info
    meta:
      environment: production
    overrides:
      - matchers:
          plugin: scaffolder
        level: info
    # Add only values confirmed safe.
    # Never use allowlist to bypass redaction for credentials.
    redactAllowlist: []
```

`redactAllowlist` lists values allowed to appear in logs even if they would normally be redacted. Add only confirmed non-sensitive values. Never put secrets into the allowlist to "make logs easier to read."

Config redaction does not replace runtime data sanitization. For example, a token received in an HTTP request or provider response may not be among the config secrets known to the logger for redaction. Therefore, avoid logging that value in the first place.

### 4.4 Do Not Blindly Log Full Exceptions

When catching errors:

1. Convert errors into normalized error types.
2. Log operation ID and correlation ID.
3. Keep only needed status codes, provider codes, or error categories.
4. Never log raw requests/responses, headers, or tokens.
5. Keep stack traces in restricted-access locations if truly needed.

Example:

```ts
try {
  await deploymentClient.trigger({ entityRef, environment });
} catch (error) {
  const failure = normalizeProviderError(error);

  logger.error('Deployment trigger failed', {
    entityRef,
    environment,
    errorCode: failure.code,
    correlationId,
  });

  throw new DeploymentOperationError(
    'Unable to trigger deployment',
    { cause: error },
  );
}
```

If exceptions are sent to an error reporting service, verify whether the SDK captures request context, breadcrumbs, local variables, or response bodies. Configuring scrubbers in the error reporter is also part of log/data protection.

## 5. Protecting Secrets in Backstage Configuration

Never store secrets directly in an `app-config.yaml` committed to a repository.

Backstage configuration supports loading values from environment variables or files. In production, inject secrets from the deployment platform's secret manager into the runtime environment or mounted files with restricted read permissions.

Example using environment substitution:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Example using a file:

```yaml
deployment:
  credentials:
    clientSecret:
      $file: /var/run/secrets/deployment/client-secret
```

For local development, `app-config.local.yaml` can be used for overrides and must be excluded from Git. In production, only authorized users/identities may read runtime environments or mounted secret files.

### 5.1 Secret Management Principles

- Use a secret manager or runtime secret injection.
- Separate credentials by environment and integration.
- Grant least privilege, preferring short-lived tokens where supported.
- Never place secrets in frontend-visible configuration.
- Never put secrets in Catalog entities, template metadata, or repositories.
- Never pass secrets in query strings or URLs.
- Maintain rotation, revocation, and leak investigation procedures.
- Do not let developers read production secrets just because they can run templates.

### 5.2 Inspecting Published Configuration

Before committing configuration, check that:

- No literal credential values exist.
- No `.env` files, private keys, or exported tokens exist.
- No URLs contain embedded usernames/passwords or query tokens.
- `redactAllowlist` is not expanded unnecessarily.
- No config permits reading unnecessary internal hosts.

## 6. Protecting Scaffolder Task Parameters and Secrets

Scaffolder persists task state to display progress, logs, and results and to support retries. Consequently, parameters, step events, outputs, and workspaces must be treated as data storage surfaces.

### 6.1 Do Not Collect Secrets via Forms

Never ask developers to paste API tokens, passwords, or private keys into regular template parameters. Form parameters appear in task metadata and can be accessed via the task API subject to permission policies.

Use `scaffolder.defaultEnvironment.secrets` to supply secrets to backend actions:

```yaml
scaffolder:
  defaultEnvironment:
    secrets:
      GITHUB_TOKEN: ${GITHUB_TOKEN}
      DEPLOYMENT_TOKEN: ${DEPLOYMENT_TOKEN}
```

Template actions reference secrets at execution time:

```yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      token: ${{ environment.secrets.GITHUB_TOKEN }}
```

Secrets in `environment.secrets` exist only during backend action execution and do not appear in frontend forms. Backstage automatically masks secrets in task logs. This is an important safeguard, yet actions must still avoid putting secrets into outputs, generated files, or error messages.

### 6.2 Output Only Data Needed by Subsequent Steps

Custom actions can return outputs to templates and users. Return only essential metadata, such as:

```ts
ctx.output('repositoryUrl', safeRepositoryUrl);
ctx.output('repositoryId', repositoryId);
ctx.output('operationId', operationId);
```

Never return the following values:

```ts
// Do not do this:
ctx.output('token', accessToken);
ctx.output('clientSecret', clientSecret);
ctx.output('authorizationHeader', authorizationHeader);
```

Never use secrets as step outputs to pass between steps. If a later step needs the same credential, retrieve it from the backend action's secret context or an appropriate credential delegation mechanism. Task outputs and logs can be read long after a task finishes.

### 6.3 Never Write Secrets into Workspaces

A custom action should never write tokens into:

- `.env` or generated config files.
- `README.md`, `catalog-info.yaml`, or `mkdocs.yml`.
- Git remote URLs with embedded credentials.
- Build logs or generated shell scripts.
- Artifacts published to repositories or object storage.

If a provider strictly requires credentials in a file, write a temporary file with tight filesystem permissions, keep it out of Git/artifacts, delete it right after use, and guarantee workspace cleanup. Avoid serializing workspaces containing secrets.

### 6.4 Controlling Task Outputs and Logs with Permissions

Backstage Scaffolder integrates with the Permission Framework for dedicated permissions:

| Permission | Scope |
|---|---|
| `taskCreatePermission` | Create tasks |
| `taskReadPermission` | Read task details and associated events/logs |
| `taskCancelPermission` | Cancel tasks |
| `templateParameterReadPermission` | Read template parameters |
| `templateStepReadPermission` | Read step details |
| `actionExecutePermission` | Execute actions |

Users should not be allowed to view every task by default. A common policy lets task creators read only their own tasks, while Platform/Security operators hold broader read access per operational duties. Read and cancel permissions should be evaluated separately.

Scaffolder permission APIs in current documentation are imported from `/alpha` package subpaths. Check API status and export names for your exact installed package versions before deploying to production.

Example task-owner-only policy:

```ts
import {
  taskReadPermission,
} from '@backstage/plugin-scaffolder-common/alpha';

import {
  createScaffolderTaskConditionalDecision,
  scaffolderTaskConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';

if (isPermission(request.permission, taskReadPermission)) {
  return createScaffolderTaskConditionalDecision(
    request.permission,
    scaffolderTaskConditions.isTaskOwner({
      createdBy: user?.info.userEntityRef
        ? [user.info.userEntityRef]
        : [],
    }),
  );
}
```

This is an illustrative branch inside `PermissionPolicy.handle`; a complete policy must handle other permissions and enforce deny-by-default. Broad task read permissions can be granted to a controlled operations group.

### 6.5 Restricting Read Access to Sensitive Parameters and Steps

Templates support attaching permission tags to parameters or steps via `backstage:permissions`. Policies can use `templateParameterReadPermission` and `templateStepReadPermission` to hide tagged details, such as the `secret` tag.

```yaml
parameters:
  - title: Internal deployment details
    properties:
      changeTicket:
        type: string
    backstage:permissions:
      tags:
        - internal

steps:
  - id: deployProduction
    name: Deploy to production
    action: acme:deployment:trigger
    backstage:permissions:
      tags:
        - production
```

Tags take effect only when the permission policy actually checks them. Do not attach tags assuming the framework automatically hides them from everyone. More importantly, never place secrets into parameter/step inputs expecting policies to hide them.

### 6.6 Controlling Templates and Custom Actions

Templates are executable workflows running on the backend host. Ensure you:

- Allow only trusted maintainers to create or modify Template entities.
- Restrict Catalog rules to ingest Templates only from trusted SCM sources.
- Review every action with write/delete/resource-creation capabilities.
- Audit custom actions and their dependencies.
- Prefer user credentials for SCM mutations when appropriate.
- Enable `scaffolder.requireScmUserCredentials` when supported built-in SCM mutation actions should refuse to run without a user-supplied token.
- Separate permissions for task creation, action execution, and reading task history.

Never let template inputs pick arbitrary endpoints and pass broad service credentials to them. Doing so turns Scaffolder into a high-privilege proxy.

Backstage does not sandbox backend plugins as independent security boundaries; installed plugins have access to configuration and resources available to the backend process. Scaffolder actions also execute in the backend environment. Review package sources, dependencies, action implementations, and filesystem/network access just like production operational code.

## 7. Task Recovery, Retention, and Auditing

### 7.1 Secret Lifetime During Task Execution

When task recovery is enabled, Scaffolder may retain secrets until the task reaches a terminal state (`completed` or `failed`) to resume steps after a restart. This enables resilience, yet means task storage and access controls must be protected accordingly.

Do not enable workspace serialization without reviewing workspace contents. If enabled, pick an appropriate storage provider, restrict read access, and ensure workspaces do not hold secrets longer than necessary.

### 7.2 Setting Retention

Define retention policies for:

- Task records and parameters.
- Task events/log streams.
- Workspace snapshots.
- Audit events.
- Backend logs.
- CI build logs and artifacts.

Retention must balance operational and investigative needs without keeping sensitive data longer than necessary. Deleting a task does not automatically purge log aggregators, backups, or CI artifacts.

### 7.3 Auditing Instead of Logging Secrets

Scaffolder emits audit events for actions such as creating tasks, viewing tasks, canceling, retrying, streaming task logs, fetching event snapshots, dry-runs, and executing real tasks.

Audit records should include:

- Actor/user entity ref.
- Task ID.
- Template entity ref and version/revision if available.
- Action ID or step ID.
- Operation type.
- Timestamp and outcome.
- Correlation ID.

Never include secrets, tokens, raw parameter payloads, or sensitive file contents in audit metadata. Auditing traces who did what; it is not storage for full task contents.

## 8. Protecting Data in Published TechDocs Documentation

TechDocs turns Markdown in repositories into static documentation sites. Published documentation may have a broader readership than those with access to the source repository, so verify the audience before publishing.

### 8.1 TechDocs Is Visible to All Backstage Users by Default

Per the Backstage Threat Model, all TechDocs sites are visible to all Backstage users by default. View access can be restricted using Catalog view permissions.

Therefore, never assume that:

- Users unable to read the repository cannot read TechDocs.
- Pages linked only inside an entity page are automatically private.
- Signing in to Backstage means users see only their own team's docs.
- HTML sanitization strips sensitive information.

If documentation contains Restricted content, configure permissions for the entity/site, verify both TechDocs Reader and storage paths, and test with both authorized and unauthorized users.

### 8.2 Content That Must Not Be Published

Do not place the following data into documentation:

- API keys, passwords, OAuth tokens, private keys, or session cookies.
- Connection strings with usernames/passwords.
- Secrets copied from terminals, CI logs, or cloud consoles.
- Unnecessary personal data.
- Sensitive hostnames, IPs, account IDs, or network topologies.
- Internal endpoints usable to reach out-of-scope systems.
- Incident details, exploit steps, or emergency access procedures unintended for that audience.
- Screenshots showing browser tokens, terminal environments, cloud accounts, or customer data.

Example guide pages should use placeholders:

```bash
export DEPLOYMENT_TOKEN="<token-from-secret-manager>"
deployctl status --environment staging
```

Never put real tokens in examples—not even expired tokens that could be reused in another environment.

### 8.3 Documentation Tiering

| Docs tier | Content | Audience | Storage |
|---|---|---|---|
| Public | Public product usage guides | General public | Public docs site |
| Internal | Onboarding, service overviews, routine runbooks | Employees | Private repository and authenticated TechDocs |
| Restricted | Incident response, security architecture, production access procedures | Designated teams | Separate storage/repository, Catalog view permissions, and ACLs |

Do not use one public TechDocs site for all three tiers. If per-page policies cannot be guaranteed, split into separate entities/sites or dedicated documentation systems per audience.

### 8.4 Controlling the Build and Publish Pipeline

Recommended production workflow:

1. Repository holds `docs/`, `mkdocs.yml`, and `catalog-info.yaml`.
2. Pull requests run linting, link checks, and secret scanning.
3. Reviewers (service owners or documentation owners) approve changes.
4. CI builds TechDocs using pinned dependency versions.
5. CI publishes artifacts to object storage.
6. `techdocs-backend` reads artifacts to serve TechDocs Reader.

TechDocs recommends building documentation in CI/CD and using cloud storage for production environments. Separate credential permissions as follows:

| Component | Required permissions |
|---|---|
| CI publisher | Write to the specific docs bucket/prefix |
| `techdocs-backend` | Read artifacts |
| Developer | Read through Backstage per Catalog permissions |
| Storage administrator | Manage bucket, policies, retention, and auditing |

Do not grant `techdocs-backend` write tokens when it only serves docs. Never make buckets public just so TechDocs Reader can download files. Configure the backend as the controlled access path and restrict direct storage access.

### 8.5 HTML Sanitization Does Not Replace Content Review

TechDocs Reader strips JavaScript and applies HTML sanitization before rendering. This mitigates malicious web content risks.

Sanitization is not DLP and cannot tell whether a string is a secret or internal data. An API key still displays as plain text after sanitization. Therefore, scan Markdown sources, MkDocs configs, images, SVGs, downloadable files, and built artifacts.

## 9. Vetting Content Before Publishing

A pipeline can include these stages:

```mermaid
flowchart TD
  PR["Pull request"] --> LINT["Markdown / MkDocs lint"]
  LINT --> SECRET["Secret scanning"]
  SECRET --> DLP["PII / sensitive data checks"]
  DLP --> REVIEW["Owner and security review"]
  REVIEW --> BUILD["Build TechDocs"]
  BUILD --> SCAN["Scan generated artifact"]
  SCAN --> APPROVE["Publish approval"]
  APPROVE --> STORE["Private object storage"]
  STORE --> BACKSTAGE["TechDocs backend"]
```

### 9.1 Scanning Sources

- Secret scanning for tokens, private keys, password patterns, and connection strings.
- DLP or internal regexes for emails, customer identifiers, and account IDs.
- Searches for disallowed hostnames/IPs.
- OCR or manual review for images and screenshots.
- Checks on external links, redirects, and embedded assets.
- Inspection of `mkdocs.yml` and plugin extensions capable of reading files outside the `docs` directory.

### 9.2 Scanning Built Artifacts

Do not scan Markdown alone. Build processes can copy files from repositories, MkDocs plugins can generate new content, and static sites may contain downloadable files.

Inspect:

- Generated HTML and JSON.
- Images, SVGs, CSS, and downloadable attachments.
- Search indexes.
- Metadata and navigation.
- Source maps or debug files if present.
- Artifact manifests and unexpected file paths.

Publish only when both sources and artifacts pass policy.

### 9.3 Approving Content and Sources

Documentation changes via PR need clear owners. For security or production operations content, require reviewers from the responsible team. Pin MkDocs plugins and dependencies; never run unknown plugins on repositories containing sensitive content.

## 10. Controlling Access to TechDocs Storage

### 10.1 Local Builder

If `techdocs.builder` is set to `local`, the TechDocs backend builds and stores generated files on the local filesystem. Operators must protect filesystem permissions, volumes, and backups. Across multiple replicas, local filesystems can produce inconsistent copies or lose data on pod restarts.

### 10.2 External Builder

If `techdocs.builder` is set to `external`, CI/CD builds docs and publishes them to storage. The TechDocs backend only reads built content.

For object storage:

- Keep buckets/containers private, never public.
- Grant CI write permission strictly to the target publish prefix.
- Grant the backend read-only permission.
- Isolate buckets or prefixes by audience/tenant when needed.
- Enable encryption at rest and TLS in transit.
- Enable access audit logging.
- Enforce lifecycle/retention policies and purge obsolete artifacts.
- Never share storage credentials with the frontend.

### 10.3 Testing Access Across Identities

Test at least three cases:

- User granted Catalog view permission.
- Signed-in user lacking permission to view the entity.
- Request without Backstage credentials.

Test both access via TechDocs Reader and direct storage URLs. If unauthorized users can still fetch artifacts from the bucket URL, portal policies alone are not adequately protecting the documentation.

## 11. Incident Response for Data Exposure

When a secret is discovered in logs, task outputs, or TechDocs, prioritize revoking secret privileges before cleaning up copies.

Procedure:

1. Identify the data type, scope, and time of exposure.
2. Revoke/rotate affected tokens, keys, or credentials.
3. Pause tasks/pipelines that could continue spreading the data.
4. Restrict access to related logs, task records, repositories, or docs sites.
5. Locate all copies: log platform, task database, workspaces, Git history, CI artifacts, object storage, and backups.
6. Delete or replace content per retention and incident response procedures.
7. Inspect access logs to determine who read or downloaded the data.
8. Add secret scanning rules/tests to prevent recurrence.
9. Document the incident report without including the exposed secret itself.

If a secret was committed to Git, making a new commit to delete the file does not remove the secret from history. Rotate the secret and remediate Git history per organizational procedures.

## 12. Verification Checklists

### 12.1 Backend Logs

- [ ] Request logs contain no `Authorization` headers, cookies, or raw bodies.
- [ ] Provider errors contain no tokens or raw responses.
- [ ] Redaction is verified using sentinel secrets in test environments.
- [ ] Runtime secrets are not logged even when the logger does not recognize them as config secrets.
- [ ] Log fields are constrained and block CR/LF injection.
- [ ] Log access controls and retention are configured.

### 12.2 Scaffolder Tasks

- [ ] Secrets enter the backend solely via `environment.secrets`.
- [ ] Secrets do not appear in frontend forms or task parameters.
- [ ] Actions do not write secrets into step outputs.
- [ ] Task events/logs do not print credentials.
- [ ] Task read/cancel permissions are tested separately.
- [ ] Users read only their own tasks, except authorized operator groups.
- [ ] Templates and custom actions are reviewed.
- [ ] Workspace recovery/serialization does not persist secret files.
- [ ] Task outputs contain only URLs/IDs classified as safe.

### 12.3 TechDocs

- [ ] Source Markdown, configs, and assets are secret-scanned.
- [ ] Built artifacts are scanned.
- [ ] Owner review occurs prior to publishing.
- [ ] TechDocs entities have proper audience and Catalog view permissions.
- [ ] Buckets/storage are private.
- [ ] CI has Write; TechDocs backend has Read only.
- [ ] Unauthorized users cannot read via Reader or storage URLs.
- [ ] Retention and removal of obsolete docs are tested.

## 13. Hands-On Exercise: Securely Publishing TechDocs from Scaffolder

### Scenario

A developer runs a Software Template to create the `payments-api` service. The template creates a repository, configures deployment, and generates TechDocs documentation. Actions require `GITHUB_TOKEN` to publish the repository and `DEPLOYMENT_TOKEN` to register the service with the deployment system. Docs will be displayed in DEVOPS_BACKSTAGE for internal employees.

### Part A — Data Classification

1. Classify `entityRef`, `operationId`, and repository URL per internal policy.
2. Classify `GITHUB_TOKEN` and `DEPLOYMENT_TOKEN` as Secret.
3. Evaluate deployment hostnames and production account identifiers as Sensitive or Restricted.
4. Define the TechDocs audience before authoring content.

### Part B — Secret Configuration

1. Place secrets into the secret manager.
2. Inject them into the backend runtime environment.
3. Reference them via `scaffolder.defaultEnvironment.secrets`.
4. Never add tokens to template parameters or frontend forms.

Example:

```yaml
scaffolder:
  defaultEnvironment:
    secrets:
      GITHUB_TOKEN: ${GITHUB_TOKEN}
      DEPLOYMENT_TOKEN: ${DEPLOYMENT_TOKEN}
```

### Part C — Designing Action Outputs

1. Custom actions use secrets strictly on the backend.
2. Actions return `repositoryUrl`, `entityRef`, and `operationId`.
3. Never return tokens or raw provider responses.
4. Log actor, action ID, correlation ID, and normalized outcomes.
5. Verify a sentinel secret never appears in logs, events, or outputs.

### Part D — Restricting Task Access

1. Allow only Platform maintainers to create or modify Templates.
2. Task creators read only their own tasks.
3. Operations groups hold broader read access by role.
4. Separate task read and task cancel permissions.
5. Permit execution strictly of required actions.

### Part E — Building and Publishing TechDocs

1. PR includes `docs/`, `mkdocs.yml`, and `catalog-info.yaml`.
2. CI runs Markdown linting, secret scanning, and DLP.
3. Service owner reviews content.
4. CI builds TechDocs and scans artifacts.
5. CI publishes to private storage using a Write credential.
6. `techdocs-backend` reads using a Read-only credential.
7. Catalog view permissions restrict who can read entity docs.

### Part F — Testing and Drills

1. Test with a user permitted to read docs.
2. Test with a user lacking permission to read docs.
3. Probe direct storage URLs.
4. Test task details as task owner and non-owner.
5. Intentionally emit a fake test secret in logs to verify scanner/redaction.
6. Create a docs fixture containing a dummy token to confirm the pipeline blocks publishing.
7. Run a drill revoking credentials and removing published artifacts.

### Completion Criteria

- Data classification and owners defined for every data category.
- Backend logs store no raw credentials or request payloads.
- Root logger redaction and its runtime limitations are understood.
- Scaffolder secrets are supplied only to backend actions.
- Task outputs contain no secrets.
- Task logs and details enforce appropriate permissions.
- Templates/actions are reviewed and run with least privilege.
- TechDocs sources and artifacts are scanned.
- TechDocs view permissions and storage ACLs function properly.
- CI publisher has Write only; TechDocs backend has Read only.
- Retention, auditing, and incident response procedures exist.

### Self-Check Questions

1. Why can a secret leak even when it never appears in the frontend?
2. Which types of values does root logger redaction protect, and what are its limits?
3. Why should full requests or upstream errors not be logged?
4. How does `environment.secrets` differ from template parameters?
5. Why should secrets never be placed into `ctx.output`?
6. Which data is governed by `taskReadPermission`?
7. Why should task owner policies and task cancel permissions be separated?
8. How long can task recovery retain secrets?
9. Why is default TechDocs unsuitable for storing all Restricted documents?
10. Does HTML sanitization detect an API key inside Markdown?
11. Why does CI need Write while TechDocs backend needs only Read?
12. When a secret is committed to Git or logged in a task log, what is the first action?

## 14. References

- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/)
- [Backstage — Root Logger Service](https://backstage.io/docs/backend-system/core-services/root-logger/)
- [Backstage — Writing Backstage Configuration Files](https://backstage.io/docs/conf/writing/)
- [Backstage — Software Template Configuration and Secrets](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage — Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/)
- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage — Creating and Publishing TechDocs](https://backstage.io/docs/features/techdocs/creating-and-publishing/)

> **Version Note:** Threat Model, Scaffolder permissions, task recovery, and TechDocs architecture may evolve across releases. Cross-check documentation against deployed package versions. Secret masking, logger redaction, and HTML sanitization are risk-reduction layers; they do not replace data minimization, task/storage authorization, and pre-publish content vetting. This lesson focuses on protecting data in logs, task outputs, and published documentation; a dedicated Content QA pass has not been conducted here.

# Defining Trust Boundaries Between Users, Plugins, and External Services

## 1. Objective of Defining Trust Boundaries

Backstage is a developer portal connecting multiple user groups, frontend/backend plugins, the Software Catalog, Scaffolder, Search, and systems such as GitHub, GitLab, Argo CD, Kubernetes, or CI/CD. Each connection carries a different type of identity, permissions, and data. Without clearly defined trust boundaries, a request that is valid at one layer may inadvertently be treated as permitted at another layer.

For example, a user signed in to Backstage does not automatically mean they have permission to read every deployment. A backend plugin may be authenticated when calling the Catalog, but that does not automatically grant permission to call a Git provider. A proxy may require a Backstage token yet still forward a shared credential to an upstream service. A plugin installed from npm may run with the same access to application configuration and backend resources.

In the **DEVOPS_BACKSTAGE** module, trust boundaries must be defined for the following flows:

- Users signing in and receiving a Backstage identity.
- Frontend plugins calling backend plugins.
- Backend plugins calling other plugins using service-to-service authentication.
- Backend plugins calling external services using delegated user credentials or service credentials.
- Plugins reading/writing the Catalog, creating resources via Scaffolder, or ingesting data into Search.
- Operators installing plugins and configuring secrets, networking, and databases.

The goal is to know who is calling, which resource is being called, with which credential, where permissions are checked, and where data can travel.

## 2. Three Concepts That Must Be Kept Separate

The following three concepts are often grouped together as "auth," yet they solve different problems:

| Concept | Question | Example in Backstage |
| --- | --- | --- |
| Authentication | Which principal does the request come from? | User token, service token, external access token |
| Authorization | What is that principal allowed to do on which resource? | Permission policy, ownership rule, Argo CD RBAC |
| Delegation | On whose behalf is a system allowed to call another service? | User's OAuth token to trigger a CI build |

Successful authentication only confirms identity. Authorization must be checked separately for the action and resource. Delegation allows an application to use permissions granted by a user to an external service; it does not make a Backstage user token a valid credential in every system.

For example: user `user:default/alex` signs in to Backstage; the backend verifies the token and identifies the principal as Alex. When Alex opens the `payments-api` page, the plugin must still check permission to read the Component's deployments. If the backend needs to call Argo CD, it uses a backend-managed read-only token or a delegated credential compliant with policy. These three decisions sit at three different boundaries.

## 3. Participant Groups in the Backstage Trust Model

The official Backstage Threat Model describes four groups that must be distinguished:

| Group | Trust level | Responsibility or risk |
| --- | --- | --- |
| Internal user | Authenticated and belongs to the organization; not trusted by default for confidentiality/integrity | May read, modify, or trigger unintended actions if permissions are too broad |
| Operator | Configures and operates Backstage; holds system/database privileges | Protects config, secrets, deployment, database, and plugin inventory |
| Builder | Contributes code/plugins, internal or external | Plugin code may have operator-equivalent privileges at runtime |
| External user | Anyone outside the groups above | Threat Model assumes no direct access to the instance; operators must enforce this boundary |

An important point: Backstage does not sandbox backend plugins. A plugin installed on the same host can access runtime resources and secrets granted to the process. Therefore, installing a community plugin is similar to installing a package that executes code inside the organization's server application; its origin, dependencies, and privileges must be reviewed before installation.

The Backstage Threat Model currently describes the assumptions of the Backend System from version 1.24 onward. If using an older release or a different backend architecture, verify the request protection mechanisms for that specific version.

## 4. Defining Boundaries by Flow

| Flow | Principal at entry point | Boundary to check | Outgoing credential |
| --- | --- | --- | --- |
| Browser → Backstage frontend | Unauthenticated/authenticated user | Ingress, sign-in, public/protected frontend entry | Session and Backstage identity |
| Frontend → backend plugin | User or service token sent with request | Backend auth policy, route, permission | Backstage credentials |
| Backend plugin → backend plugin | Authorized user/service principal | Target plugin, token audience/target, permission in receiving plugin | Plugin request token |
| Backend → Git/Argo CD/CI | User-delegated or service principal | Upstream scopes, project, repository, environment | Upstream OAuth token or service credential |
| Scaffolder task → target system | Task initiator with task context/secrets | Template authorization, action policy, input validation, target allowlist | Backend credential provisioned for task/action |
| Search collator → data source | Collator service principal | Read-only scope, ACL, indexed data | Service credential |
| Plugin → database/cache | Backend plugin process | Database/schema/host isolation, query authorization | Runtime database connection |

A single credential should not be used across all flows. Each flow needs its own principal, target, and scope so that if a credential is leaked or a plugin is compromised, the blast radius is limited.

## 5. Trust Boundary Diagram

~~~mermaid
flowchart TD
    USER[Internal user] -->|Sign-in| IDP[Identity provider]
    IDP -->|Resolved Backstage identity| FE[Backstage frontend]
    FE -->|User token| BE[Backstage backend]
    BE --> AUTH[Authentication and permission checks]
    AUTH --> PLUGINS[Backend plugins]
    PLUGINS -->|Target-scoped service token| OTHER[Other Backstage plugins]
    PLUGINS -->|Least-privilege credential| EXT[Git / Argo CD / CI / Kubernetes]
    PLUGINS --> DB[(Database and cache)]
    OP[Operator / builder] -->|Deploy, config, packages| BE
    EDGE[Authenticating ingress / WAF] --> FE
    EDGE --> BE
    EXT -->|Webhook with signature/token| WEBHOOK[Webhook endpoint]
    WEBHOOK --> AUTH
~~~

The diagram illustrates the core boundaries. In actual deployments, the frontend/backend may sit behind the same ingress or be separated into multiple services. Regardless of topology changes, principals must still be authenticated at the backend, permissions checked at the enforcement point, and credentials scoped when calling upstream services.

## 6. Sign-In Identity and Access Delegation Are Two Separate Purposes

A Backstage auth provider can serve two purposes:

- **Sign-in:** authenticating a user and mapping an external identity to a Backstage user identity.
- **Access delegation:** requesting permission to access an external service on the user's behalf, such as GitHub or CI.

An installed provider does not mean it automatically allows sign-in. To use a provider for sign-in, a sign-in resolver must be configured. The resolver determines which external account corresponds to which Backstage user. This is an access control point for entering the portal.

In most organizations, there should be one sign-in resolver per provider and the number of sign-in methods should be limited. If the same person can sign in with multiple providers, the providers must map to the same Backstage identity. Inconsistent mapping can create two identities for one person or allow incorrect account linking.

## 7. Backstage User Identity and Ownership Claims

A Backstage user identity includes:

- A unique User entity reference, such as `user:default/alex`.
- Ownership references, such as `user:default/alex`, `group:default/platform-team`.

A Backstage token identifies the user principal. Ownership references tell plugins and permission policies which groups the user claims to belong to or which entities they own. They are inputs to authorization; an owner string in the Catalog should not be treated on its own as proof of access permission without a policy check.

In the New Backend System, use `httpAuth` to obtain verified credentials and `userInfo` to read the user's ownership references. `userInfo` only accepts a user principal; if an endpoint also accepts a service principal, check the principal type before calling it.

Example:

~~~ts
const credentials = await httpAuth.credentials(req, {
  allow: ['user'],
});

const user = await userInfo.getUserInfo(credentials);

logger.info('Authenticated user request', {
  userEntityRef: user.userEntityRef,
});
~~~

Do not decode a JWT manually and trust its claims without verifying the signature. Do not use email, display name, or short username as an authorization key when the system requires a canonical entity reference.

## 8. Guest Identity Is Suitable Only for Development

A newly created Backstage app may use the guest provider to run quickly locally. The guest provider causes multiple users to share a single guest identity; this is a development convenience and is unsafe for production.

Before deploying:

- Choose a sign-in provider matching the organization's IdP.
- Configure a sign-in resolver mapping external accounts to Backstage users.
- Sync User and Group entities from an authoritative HR/identity source.
- Verify that disabled users or departed employees can no longer sign in.
- Verify ownership references after group changes or user renames.
- Avoid enabling the dangerous option that allows sign-in when a user does not exist in the Catalog unless a dedicated onboarding control process is in place.

Do not use guest as a shared principal for developers, bots, webhooks, and operators. These actors need distinct identities for permissions, auditing, and revocation to work properly.

## 9. Backend Auth Policy and Request Authentication

With the New Backend System, requests to backend plugins require valid credentials belonging to a user or service principal by default. The backend framework verifies the token before the route handles the request. Plugins use `coreServices.httpAuth` when they need to read the principal or restrict an endpoint to accept only one principal type.

Example allowing only users to call an endpoint:

~~~ts
const credentials = await httpAuth.credentials(req, {
  allow: ['user'],
});
~~~

If an endpoint is intended only for service-to-service calls, design the route and policy to accept service credentials according to the proper flow. Do not make every route public just because one webhook or integration is hitting an authentication error.

Do not enable `backend.auth.dangerouslyDisableDefaultAuthPolicy` in production. Disabling the default auth policy stops the backend from blocking unauthenticated requests at the default layer and weakens inter-plugin call flows as well. If external callers need integration, configure external access with explicit scopes and restrictions.

## 10. Authentication Does Not Replace Permission Checks

The backend auth policy answers whether a request has a valid credential. The Permission Framework answers whether the principal is allowed to perform the action.

For example, a user may sign in successfully yet not be allowed to:

- View the deployment status of a service belonging to another team.
- Create a repository in the organization.
- Run a template that provisions production resources.
- Read operational documentation with restricted access.
- Invoke an action that modifies configuration or restarts a workload.

Permission checks must reside in the backend route/service executing the action. Hiding tabs or disabling buttons in the frontend only improves UX; a caller can still send HTTP requests directly.

## 11. Checking Permissions with the Permissions Service

A backend plugin can inject `coreServices.permissions` and `coreServices.httpAuth`. The example below is the check inside a route handler; both services have already been injected in `registerInit`, and `myDeploymentReadPermission` is a permission declared by the plugin:

~~~ts
import { NotAllowedError } from '@backstage/errors';
import { AuthorizeResult } from '@backstage/plugin-permission-common';

// myDeploymentReadPermission is a permission defined by the plugin.
const credentials = await httpAuth.credentials(req);
const [decision] = await permissions.authorize(
  [{ permission: myDeploymentReadPermission }],
  { credentials },
);

if (decision.result !== AuthorizeResult.ALLOW) {
  throw new NotAllowedError(
    'You do not have permission to view this deployment information',
  );
}
~~~

The example above illustrates a basic permission. With resource permissions, a policy may return `CONDITIONAL`; the plugin must apply resource-specific authorization/filtering according to the Permission Framework guidelines rather than checking only a single global `ALLOW`/`DENY` result.

If a plugin has not yet integrated the Permission Framework, authorization logic must still be enforced in the backend service. However, the permission framework keeps policies centralized and configurable by the integrator.

## 12. Ownership Does Not Automatically Equal Permission

A Catalog entity often has `spec.owner`, but this field is ownership metadata. It does not automatically protect every plugin API.

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  owner: group:default/payments-team
  lifecycle: production
~~~

To use `owner` in authorization, a plugin needs to:

1. Determine the user principal and ownership references from verified credentials.
2. Read the entity from the Catalog via an authorized API/service.
3. Identify the owner reference and relationships recognized by policy.
4. Apply the permission rule for the specific action and entity.
5. Deny if the entity lacks an owner, has an invalid owner, or the relationship is undefined under policy.

Do not trust an owner passed by the user in a query/body. Nor should `spec.owner` be treated as immutable data: Catalog entities can be updated from SCM or providers. If ownership is the basis for permissions, protect the data source and the metadata change workflow.

## 13. Backend-to-Backend Authentication

When a backend plugin calls another plugin, use the Auth Service to generate a plugin request token scoped to a specific target plugin. If the request originates from a user request, preserve the caller's principal using `onBehalfOf`.

~~~ts
const credentials = await httpAuth.credentials(req);

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: credentials,
  targetPluginId: 'catalog',
});

const catalogUrl = await discovery.getBaseUrl('catalog');
const response = await fetch(catalogUrl + '/entities/by-query', {
  headers: {
    Authorization: 'Bearer ' + token,
  },
});
~~~

If a task runs strictly under the service's own identity, use `auth.getOwnServiceCredentials()` as `onBehalfOf`. The token is minted for the target plugin and must be passed intact in the `Authorization` header.

Do not sign JWTs manually, do not mint tokens without a target, and do not reuse a token for another plugin. Do not disable the default auth policy to bypass service-to-service authentication.

## 14. External Access for Webhooks and External Tools

External callers such as CI webhooks, automation, or operational scripts do not use internal plugin-to-plugin auth. Backstage supports external access mechanisms such as static tokens or JWKS.

Example static token restricted to calling only the Events plugin:

~~~yaml
backend:
  auth:
    externalAccess:
      - type: static
        options:
          token: ${CICD_EVENTS_TOKEN}
          subject: cicd-completion-events
        accessRestrictions:
          - plugin: events
~~~

Tokens must be sufficiently long, stored in a secret manager, covered by rotation/revocation procedures, and issued only to integrations that need them. `accessRestrictions` scopes the token to a specific plugin; without restrictions, an external access method may carry broader privileges than intended.

JWKS is suitable when the caller has its own JWT-issuing system. When configuring it, verify issuer, audience, algorithm, and key rotation. Do not check only the signature; the token must match the expected issuer and intended audience.

## 15. Choosing Credentials When Calling External Services

A backend plugin can call upstream services using two models:

| Model | Credential | When appropriate |
| --- | --- | --- |
| User delegation | User's OAuth/access token issued for the provider | Action must reflect individual permissions, e.g., triggering a pipeline as the user |
| Service identity | Backend plugin's token/service account | Background tasks, reading shared status, or operations managed by the platform team |

Choose the model based on business and audit requirements. Do not use a Backstage JWT as a GitHub/Argo CD token unless the upstream is explicitly designed to verify that exact token. Do not forward a broad-privilege service token to the browser.

Upstream credentials should have minimal scope: specific repository, specific Argo CD project, specific Kubernetes namespace, or read-only permissions. Separate tokens by environment and integration so they can be revoked independently.

## 16. Proxy as a Security Boundary

The Backstage Proxy allows the frontend to call an upstream service via the backend, but the proxy does not automatically perform business authorization for the target system. The default configuration `credentials: require` requires Backstage user or service credentials; those credentials are not forwarded to the upstream.

Example read-only endpoint:

~~~yaml
proxy:
  endpoints:
    /deployment-read:
      target: https://deployment-api.internal.example/v1
      credentials: require
      allowedMethods:
        - GET
~~~

Credential values:

| Value | Behavior |
| --- | --- |
| require | Requires Backstage credentials; does not forward them to target |
| forward | Requires Backstage credentials and forwards them to target |
| dangerously-allow-unauthenticated | Does not require Backstage credentials; target handles auth if any |

Only open `allowedMethods` and `allowedHeaders` that are genuinely required. Headers such as `Authorization` are not forwarded by default; if enabled, understand which credential will reach the upstream. Avoid forwarding cookies, identity headers, or Backstage tokens to external systems without a clear authentication design.

If `backend.auth.dangerouslyDisableDefaultAuthPolicy` is enabled, proxy `credentials` no longer protect routes normally; every endpoint may behave like `dangerously-allow-unauthenticated`.

## 17. SSRF and Controlling External URL Reads

Features that read URLs, fetch metadata, or proxy requests can be abused to access internal services. For example, an attacker could register an entity with a URL pointing to a cloud instance metadata endpoint, an internal admin API, or an IP address in a private network.

To reduce risk:

- Use a host allowlist for URL Reader and permitted SCM sources.
- Do not let users enter arbitrary URLs that the backend fetches directly.
- Block loopback, link-local, private ranges, and cloud metadata endpoints unless explicitly permitted sources.
- Validate scheme, hostname, redirect targets, and DNS resolution according to policy.
- Restrict outbound egress at the network layer; application allowlists do not replace network policies.
- Set timeouts, response size limits, and maximum redirect counts.
- For proxies, declare static operator-controlled targets; do not construct proxy endpoints from request parameters.

The Backstage Threat Model highlights `backend.reading.allow` because URL Reader can read content from any host reachable by the backend. Do not grant broad access to metadata endpoints or services containing sensitive information.

## 18. Plugins Are Not Sandboxed

A backend plugin running in the same process/host typically has no security boundary isolating it from other plugins. A plugin can access:

- Backend configuration granted to the process.
- Environment variables and runtime secret mounts.
- Network routes accessible by the host/container.
- Shared databases, caches, and core services.
- Other files and resources permitted by OS/container privileges.

Therefore, plugins from npm or external sources must be vetted like code running in the production backend. Inspect the repository, maintainers, release history, license, transitive dependencies, install scripts, access privileges, and security advisories.

If plugins with different risk levels need isolation, deploy them on separate backend services/hosts, provision separate databases and credentials, restrict networking, and expose only required APIs. Separating processes while still sharing the same database or secrets may not establish a meaningful boundary.

## 19. Shared Databases and Shared Resources

The Backstage Threat Model notes that plugins on the same host or with access to each other's logical databases are not considered isolated. A plugin with access to another plugin's database should be treated as capable of accessing that plugin's data.

For example, separating Auth and Catalog onto two hosts while still giving Catalog credentials to access the Auth database does not create a database boundary. Similarly, shared caches or shared resources can weaken isolation.

When data has varying sensitivity levels:

- Use separate databases/schemas and credentials per service where the architecture allows.
- Do not grant broad database credentials to plugins that do not need them.
- Use network policies to restrict database connections.
- Avoid storing tokens or secrets in shared caches.
- Classify data and define an owner for each plugin/database.
- Audit access and rotate credentials.

## 20. Managing Secrets and Configuration

The frontend bundle is a public resource to anyone who can access the bundle. Do not place secrets in frontend config, React source, `catalog-info.yaml`, default template parameters, or Search documents.

Sign-in does not automatically protect the frontend bundle from direct access. Backstage provides an experimental public entry point guide to separate the public bundle (e.g., sign-in page) from the main bundle intended only for authenticated users. This protects frontend assets; backend routes must still authenticate and check permissions themselves.

Secrets should:

- Be stored in a secret manager or the deployment environment's secret system.
- Be injected into the backend via environment/config references.
- Have minimal scope, expiration, and a rotation process.
- Be separated across development, sandbox, staging, and production.
- Never appear in logs, error responses, task outputs, or browser network payloads.

Example backend config referencing an environment variable:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_READ_TOKEN}
~~~

The variable above is a placeholder; the real token is provisioned at runtime. Do not commit secret values into `app-config.yaml` or environment configuration files.

## 21. Scaffolder Trust Boundaries

A Software Template is data that can trigger actions. Anyone with permission to edit a template can alter steps, parameters, and invoked actions. Custom actions can write files, create repositories, call cloud APIs, or modify deployments.

Control layers:

1. Restrict who can register, edit, and publish templates.
2. Enable Scaffolder authorization for creating tasks and executing sensitive actions.
3. Validate inputs in the action handler; do not trust values merely because a JSON Schema is declared.
4. Restrict target projects, namespaces, repositories, and cloud accounts via allowlists.
5. Use `resolveSafeChildPath` for file paths inside the workspace.
6. Provide secrets via the Scaffolder backend task environment; never put secrets in forms or outputs.
7. Use idempotency/checkpoints for side effects and emit audit events.
8. Never let untrusted templates use production service credentials.

For example, Scaffolder supports `defaultEnvironment.secrets` to provide secrets to actions. Secrets stay in the backend task context; do not render them into frontend parameters or `ctx.output`.

## 22. Software Catalog Trust Boundaries

Catalog entities can come from Git repositories, providers, webhooks, or manual registration. Thus, entity YAML and annotations are inputs from external sources, and not every value is inherently trusted.

Controls should include:

- Accepting only permitted Catalog locations/SCM hosts.
- Defining which sources have permission to create, update, or delete entities.
- Validating ownership and namespace against policy.
- Never using annotations to pass secrets or credentials.
- Never executing URLs/scripts embedded in entities.
- Validating custom fields used by plugins to call APIs.
- Monitoring changes to `spec.owner`, `lifecycle`, `system`, and integration annotations.

If a plugin uses annotations to map an entity to an Argo CD Application, allow only administrator-approved formats and projects/instances. Do not allow arbitrary entities to point to production Applications or other clusters.

## 23. Search Trust Boundaries

A Search collator may read data from a runbook service, ticketing system, SCM, or deployment platform and index it. Once indexed, content can be searched through a shared interface.

If the data source has its own ACLs, the collator must preserve that boundary. Do not index all private documents and only hide results in the frontend with a custom filter. Define authorization mechanisms for Search and the source, or only index datasets already approved as open to the entire portal user base.

Do not index:

- Tokens, private keys, passwords, or secrets.
- Log contents containing unnecessary personal or sensitive production data.
- Documents that portal users are not authorized to read.
- URLs that could lead to untrusted hosts.

Check ACLs when data permissions change, items are deleted, or owners change. Schedule appropriate reindexing and maintain a process to remove documents that have lost access permissions.

## 24. Webhooks from External Systems

Webhooks typically travel from Git providers, CI/CD, or Argo CD to Backstage. Webhook endpoints need a dedicated external authentication mechanism:

- Use HMAC signatures or tokens according to source capabilities.
- Verify the signature on the raw request body before processing.
- Check timestamps/nonces to mitigate replay attacks when supported by the protocol.
- Restrict the endpoint to accept only the intended plugin/event types.
- Validate the payload schema and repository/project identity.
- Use idempotency keys to avoid processing duplicate events.
- Apply rate limits, body size limits, and timeouts.
- Do not trust unverified user, owner, or environment fields inside the payload.

If using `backend.auth.externalAccess`, issue static/JWKS credentials with `accessRestrictions` limiting the receiving plugin. Do not use operator tokens for CI webhooks.

## 25. Network, Ingress, and Egress

Backstage is designed primarily for protected environments. The Threat Model recommends operators ensure external users cannot access the instance directly and consider placing Backstage behind an authenticating proxy such as ALB, IAP, or Cloudflare Access.

Network layers should be designed as follows:

| Layer | Controls |
| --- | --- |
| Edge/Ingress | Authentication, WAF, TLS termination, request size, and rate limit |
| Frontend | Expose only appropriate assets/entry points; do not embed secrets |
| Backend | Not directly public if ingress is the mandatory entry point; authenticate requests |
| Egress | Allowlist host/port for Git, Argo CD, Kubernetes API, CI, and identity providers |
| Database/cache | Private network, dedicated service identity, not publicly exposed |
| Admin access | VPN/bastion, MFA, and auditing for operators |

Backstage provides only basic DoS protection. Operators must protect ingress and limit requests, concurrency, body size, and upstream calls so a single user or integration cannot exhaust portal resources.

## 26. TLS, CORS, and Header Forwarding

TLS protects data in transit; CORS only controls whether a browser is allowed to read a cross-origin response. CORS does not replace authentication or authorization.

Principles:

- Use HTTPS for frontend, backend, and upstreams handling credentials or sensitive data.
- Verify certificate chains; do not disable TLS verification in production.
- Allow only required origins in CORS.
- Never use wildcard origins together with credentials.
- Never forward cookies, `Authorization`, or identity headers to unapproved hosts.
- Verify whether proxies and ingress overwrite client-supplied headers.
- Do not trust `X-Forwarded-User`, `X-Forwarded-Email`, or IP headers unless generated by a trusted proxy and verified.

When using a proxy, only add a header to `allowedHeaders` after confirming the exact header sent to the target and what returned data may be forwarded back to the browser.

## 27. Audit Logging and Traceability

Actions affecting data or infrastructure require an audit trail. Record:

- Principal: user or service identity.
- Action: operation performed.
- Resource: entity, repository, project, namespace, or Application.
- Target system/environment.
- Outcome: allow/deny/success/failure.
- Timestamp and request/correlation ID.
- Caller source: UI, Scaffolder task, webhook, or scheduled job.

Do not log raw tokens, cookies, passwords, private keys, or full sensitive payloads. Audit logs require retention, read permissions, and tamper/deletion protection aligned with organizational requirements.

For Scaffolder, log task ID and action ID to correlate with task logs. For backend-to-backend calls, log caller plugin and target plugin. For external APIs, log upstream name and status code rather than credentials or raw response bodies.

## 28. Threat Modeling by Data Flow

Before adding a plugin or integration, describe:

1. **Asset:** data or action to protect, e.g., production deployment, Git token, private runbook.
2. **Actor:** user, operator, builder, service account, webhook, or external user.
3. **Entry point:** sign-in, frontend route, backend API, proxy, webhook, Catalog provider.
4. **Trust boundary:** where a principal, credential, or data crosses from one domain to another.
5. **Threat:** spoofing, tampering, repudiation, information disclosure, denial of service, or elevation of privilege.
6. **Control:** authentication, permission, validation, allowlist, network policy, audit, rate limit.
7. **Evidence:** test cases, config reviews, logs, or security tests confirming controls work.

Example threat review for a Deployment panel:

| Threat | Scenario | Control |
| --- | --- | --- |
| Spoofing | Caller impersonates a user via self-supplied header | Verify Backstage token at backend; trust headers only from trusted ingress |
| Tampering | Catalog annotation changed to a production Application | Allowlist instances/projects and validate mapping on backend |
| Repudiation | Unknown who triggered a deployment | Audit principal, action, resource, task/request ID |
| Information disclosure | User reads another team's deployments | Backend permission resource/ownership check |
| Denial of service | User hammers endpoint or slow upstream stalls backend | Rate limit, timeout, concurrency limit, and ingress protection |
| Elevation of privilege | Scaffolder action uses an admin-privileged service token | Action permission, target allowlist, and least-privilege token scope |

## 29. Checklist When Adding a New Plugin or Integration

Before installing or enabling a plugin, answer:

- Does the plugin run on the frontend, backend, or both?
- Who maintains the package, and can its source/dependencies be reviewed?
- Does the plugin read config, secrets, filesystem, database, or network?
- Which backend does the plugin call, and under which principal?
- Do routes have default authentication?
- Which permissions protect actions and resources?
- Is the upstream credential a delegated user token or a service token?
- Does the credential have minimal scope, expiry, rotation, and revocation?
- Are user/entity-supplied URLs fetched by the backend?
- Do any proxy endpoints forward headers or write methods?
- Does data ingested into Catalog/Search carry ACLs or secrets?
- Are audit logs, rate limits, timeouts, and an incident owner in place?
- Does the plugin require a separate deployment for isolation?

If questions regarding secrets, databases, networks, or upstream permissions remain unanswered, do not enable the plugin in production yet.

## 30. Troubleshooting Trust Boundary Issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| User signs in but API returns 401 | Frontend not sending Backstage token or backend auth policy misconfigured | Use Fetch API/credentials flow and check auth provider |
| User signs in but receives 403 | Permission policy denies or ownership claim missing | Check principal, `userInfo`, permission, and resource rule |
| Guest user can view production data | Guest provider enabled or policy too broad | Remove guest in production and verify sign-in resolver |
| Service token can call unintended plugins | External access missing `accessRestrictions` | Restrict target plugin and rotate token |
| Plugin A calling Plugin B gets 401 | Missing plugin request token or wrong `targetPluginId` | Use Auth Service with correct target plugin |
| Proxy route callable without signing in | `dangerously-allow-unauthenticated` or default auth policy disabled | Check `credentials` and auth policy |
| Upstream unexpectedly receives Backstage token | `credentials: forward` or `allowedHeaders` too broad | Switch to `require`, remove `Authorization` from allowlist |
| Backend can fetch cloud metadata | URL Reader allowlist or egress too broad | Tighten `backend.reading.allow` and network egress |
| New plugin can read unrelated secrets | Same process/host or shared config | Review plugin; isolate deployment and secret scope |
| User modifies query to read another entity | Authorization implemented only in UI | Enforce per-resource permission checks at backend |
| Search returns documents user cannot view | Collator indexes data bypassing source ACLs | Scope dataset or implement proper authorization |
| Webhook replayed | Missing signature/timestamp/idempotency checks | Add signature verification, replay defense, and deduplication |

The investigation order should be **principal → credential validation → target → permission → resource ownership/ACL → proxy/network → upstream credential → audit log**.

## 31. Hands-On Exercise

Design trust boundaries for a Deployment panel in DEVOPS_BACKSTAGE:

1. Diagram the user sign-in flow through the IdP and sign-in resolver.
2. Identify the Backstage user entity reference and ownership references.
3. Create a backend route to read deployment status that accepts only user credentials.
4. Define a permission for reading deployments and enforce it at the backend.
5. Verify Component ownership using a trusted Catalog source.
6. Configure a read-only backend service credential for an Argo CD sandbox.
7. If the backend calls the Catalog, use a plugin request token targeting `catalog`.
8. Test calling the route with an unauthorized user and an unaccepted service principal.
9. Configure a read-only proxy with `credentials: require` and `allowedMethods: GET`.
10. Test a CI webhook using an external access token restricted strictly to the Events plugin.
11. Verify no secrets exist in the frontend bundle, Catalog entities, task outputs, or logs.
12. Test URL Reader with a host outside the allowlist and confirm rejection.
13. Verify audit records for user requests, Scaffolder tasks, and webhooks.
14. Write a threat table covering spoofing, tampering, disclosure, DoS, and privilege escalation.

Verification table:

| Item | Expected result to confirm | Notes |
| --- | --- | --- |
| User identity | Resolver maps user and ownership accurately | ... |
| Backend authentication | Route accepts only appropriate principals | ... |
| Authorization | Unauthorized user is denied at backend | ... |
| Service-to-service | Token targets exact plugin | ... |
| External access | Webhook token scoped strictly to plugin | ... |
| Upstream credential | Argo CD token is read-only and narrowly scoped | ... |
| Proxy | Only approved routes/methods/headers forwarded | ... |
| SSRF | Disallowed hosts are blocked | ... |
| Secret handling | No secrets exposed via frontend/logs/responses | ... |
| Audit | Includes principal, action, resource, and request ID | ... |

## 32. Production Checklist

- [ ] Threat model identifies users, operators, builders, service principals, and external callers.
- [ ] External users cannot directly access the Backstage instance outside ingress design.
- [ ] Guest provider is used only in development environments.
- [ ] Sign-in resolver consistently maps external identities to Backstage users.
- [ ] `backend.auth.dangerouslyDisableDefaultAuthPolicy` is not enabled.
- [ ] Backend routes require user/service credentials appropriate to each use case.
- [ ] Authentication and authorization are checked separately.
- [ ] Permissions are enforced at the backend, not just hidden in the UI.
- [ ] Ownership claims and Catalog metadata come from trusted sources.
- [ ] Plugin-to-plugin calls use Auth Service and target plugin IDs.
- [ ] External access tokens have scopes, expiry, rotation, and access restrictions.
- [ ] Upstream credentials have least privilege and are separated by environment.
- [ ] Proxies use `credentials: require` unless specifically required otherwise.
- [ ] `allowedMethods` and `allowedHeaders` are restricted.
- [ ] Cookies/Authorization/identity headers are not forwarded to external targets without review.
- [ ] URL Reader and outbound fetches use allowlists; SSRF protections are in place.
- [ ] Third-party plugins are reviewed for source, maintainers, license, and dependencies.
- [ ] High-risk plugins are evaluated for separate deployment/database/network isolation.
- [ ] Secrets reside only in backend/secret manager, never in frontend or Catalog.
- [ ] Scaffolder actions have permissions, validation, target allowlists, and auditing.
- [ ] Search collators do not index content exceeding read permissions.
- [ ] Webhooks verify signatures/tokens, prevent replay, and restrict target plugins.
- [ ] TLS, ingress authentication, egress policies, and rate limiting are configured.
- [ ] Logs/audits do not contain credentials or sensitive payloads.
- [ ] Owners, runbooks, credential revocation procedures, and incident response processes are defined.

Learners complete the topic **Security — Defining Trust Boundaries Between Users, Plugins, and External Services** when they can describe the principal and credential for each flow, distinguish authentication from authorization/delegation, protect backend routes and plugin-to-plugin calls, restrict proxy/upstream privileges, and govern the plugin supply chain as well as Catalog/Search/Scaffolder data. This forms the foundation for **DEVOPS_BACKSTAGE** to connect the DevOps ecosystem while maintaining confidentiality, integrity, auditability, and blast-radius containment when a component fails.

## References

- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/)
- [Backstage — Authentication](https://backstage.io/docs/auth/)
- [Backstage — Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/)
- [Backstage — Service-to-Service Auth](https://backstage.io/docs/auth/service-to-service-auth/)
- [Backstage — Auth Service](https://backstage.io/docs/backend-system/core-services/auth/)
- [Backstage — HTTP Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
- [Backstage — User Info Service](https://backstage.io/docs/backend-system/core-services/user-info/)
- [Backstage — Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/)
- [Backstage — Permission Framework Overview](https://backstage.io/docs/permissions/overview/)
- [Backstage — Proxying](https://backstage.io/docs/plugins/proxying/)
- [Backstage — Enabling a Public Entry Point](https://backstage.io/docs/tutorials/enable-public-entry/)
- [Backstage — Scaffolder Backend Configuration](https://backstage.io/api/stable/modules/_backstage_plugin-scaffolder-backend.html)

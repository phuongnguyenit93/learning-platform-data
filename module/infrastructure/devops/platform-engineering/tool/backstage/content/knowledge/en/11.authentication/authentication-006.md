# Distinguishing User Credentials and Service Credentials in the Backend

> **Chapter: Authentication.** In **DEVOPS_BACKSTAGE**, the backend receives requests from developers using the portal, other backend plugins, or scheduled tasks. These requests do not represent the same identity. Distinguishing **user credentials** from **service credentials** helps plugins preserve the true initiator, enforce appropriate permissions, call other plugins safely, and emit meaningful audit logs.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish a user principal from a service principal in Backstage's credentials model.
2. Explain the roles of `httpAuth`, `auth`, and `userInfo` in the backend system.
3. Extract credentials from HTTP requests and restrict accepted principal types.
4. Choose the right identity when a plugin calls the Catalog or another backend plugin.
5. Distinguish calls made on behalf of a user from background tasks running under the plugin's own identity.
6. Avoid confusing Backstage service credentials with GitHub, GitLab, Kubernetes tokens, or external API keys.
7. Design authorization, auditing, logging, and error handling according to principal type.
8. Avoid using service identities for user actions, caching tokens, or calling `userInfo` with service credentials.

## 2. Who Do Credentials Represent?

The Backstage backend uses credentials to identify the **principal** (calling subject). The two key types in this lesson are:

- **User credentials:** represent a human user who has been authenticated and mapped to a Backstage identity.
- **Service credentials:** represent a backend plugin/service calling another backend plugin.

Browser requests after a user signs in normally arrive at the backend with user credentials. Scheduled jobs have no direct human initiator; when a job calls another plugin, it can use the service credentials of the plugin running the job.

### 2.1 Quick Comparison

| Property | User Credentials | Service Credentials |
|---|---|---|
| Represents | A Backstage human user | A backend plugin/service |
| Subject example | `user:default/alex` | Plugin `delivery` |
| Common source | Sign-in flow and identity resolver | Backend auth service |
| Usage context | User-initiated requests | Background tasks or plugin-to-plugin calls |
| Identifying data | User principal, user entity ref | Service principal, service identifier |
| Primary purpose | Preserving user context across requests | Authenticating backend caller identity |
| Can call `userInfo`? | Yes | No |
| Grants permission for all actions? | No | No |

Both are credentials verified by Backstage. The difference lies in **who is represented** and how the system applies permissions to that principal.

### 2.2 Distinguishing Credentials from External System Tokens

Not every string called a token is a Backstage credential:

| Credential Type | Used To |
|---|---|
| Backstage user credentials | Identify the user calling the backend |
| Backstage service credentials | Identify the plugin/service calling the backend |
| GitHub App token / GitHub PAT | Call the GitHub API with the App's or account's permissions |
| GitLab access token | Call the GitLab API |
| Kubernetes service account token | Call the Kubernetes API |
| Database credential | Connect to the database |
| CMDB/monitoring API key | Call the corresponding system's API |

Backstage service credentials are not universal tokens to send to GitHub or Kubernetes. When the backend calls an external system, use the credential mechanism required by that system: SCM integration, service account, workload identity, OAuth delegation, or an appropriate secret.

## 3. Core Services Handling Credentials

In the new backend system, core services are typically injected into backend plugins:

- `coreServices.httpAuth`: extracts verified credentials from an HTTP request.
- `coreServices.auth`: checks principals, creates credentials, and mints tokens for plugin-to-plugin calls.
- `coreServices.userInfo`: fetches additional info about a user principal, such as user entity ref and ownership entity refs.
- `coreServices.httpRouter`: registers routes and the authentication policies applied to routes.

```mermaid
flowchart TD
  B["Browser / caller"] --> R["Backstage HTTP router"]
  R --> V["Framework verifies request credentials"]
  V --> H["httpAuth.credentials(req)"]
  H --> P{"Principal type?"}
  P -->|"user"| U["User credentials"]
  P -->|"service"| S["Service credentials"]
  U --> UI["userInfo.getUserInfo()"]
  U --> AU["Authorization by user + resource"]
  S --> SA["Authorization by service identity"]
  UI --> APP["Plugin business logic"]
  AU --> APP
  SA --> APP
  APP --> OUT["Response / calls to other backends"]
```

In the modern backend system, the framework verifies credentials against the HTTP router's auth policy before a request reaches the handler. `httpAuth.credentials(req)` is called when a plugin needs to **read, inspect, or forward** the caller's identity. There is no need to call this function merely to verify a token is valid if the handler does not use credentials.

By default, the HTTP auth service accepts user and service credentials, excluding limited-access credentials. A route can restrict principal types via the `allow` option. Specific route policies can be adjusted via `httpRouter`; inspect route configuration rather than assuming every endpoint shares the same policy.

## 4. User Credentials: Preserving Initiator Identity

### 4.1 How Is a User Principal Formed?

A user signs in through an auth provider such as GitHub, Google, Microsoft, or OIDC. The Backstage auth backend processes sign-in and a resolver maps the provider identity to a Backstage User entity ref, for example:

```text
user:default/alex
```

After sign-in, frontend requests carry Backstage user credentials to the backend. Plugins must not guess the user from email fields, browser-supplied headers, or query parameters. Always rely on framework-verified credentials.

Backstage user credentials are not raw GitHub/Google OAuth access tokens. External service access tokens follow separate flows and scopes.

### 4.2 Accepting Requests Only from Users

Example of a route serving only user-performed actions:

```ts
router.post('/deployments/preview', async (req, res) => {
  const userCredentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  // TypeScript knows userCredentials is a user principal.
  // Proceed to check permissions on the specific deployment/resource.
  const result = await previewDeployment({
    caller: userCredentials,
    request: req.body,
  });

  res.status(200).json(result);
});
```

`allow: ['user']` accomplishes two things:

1. Rejects requests that carry only service credentials.
2. Narrows the TypeScript type so `userCredentials` is known to be a user principal.

This is useful when a route requires a human user—for example, requesting approval, changing owners, or performing deployments with personal accountability. Accepting only a user principal is **still not** full authorization; the plugin must verify whether the user is permitted to act on that resource.

### 4.3 Retrieving User and Ownership Info

`userInfo` provides details extracted from user credentials:

```ts
const userCredentials = await httpAuth.credentials(req, {
  allow: ['user'],
});

const user = await userInfo.getUserInfo(userCredentials);

logger.info('Authenticated Backstage user', {
  userEntityRef: user.userEntityRef,
  ownershipEntityRefs: user.ownershipEntityRefs,
});
```

Commonly useful fields:

- `userEntityRef`: the user's entity ref.
- `ownershipEntityRefs`: entities owned by the user or groups the user belongs to, per Backstage identity/ownership data.

You can pass this info as input to permission policies or business logic. Do not conclude that having an ownership ref grants permission for every action; permissions must be evaluated against the permission system and the specific resource.

`userInfo` works only with user principals. Passing service credentials is invalid. On endpoints accepting both credential types, verify the principal before calling `userInfo`.

## 5. Service Credentials: Identity of a Backend Plugin

### 5.1 What Is a Service Principal?

Service credentials represent a backend service/plugin within Backstage. For example, the `delivery` plugin needs to call Catalog to read entities during a background task. No human user is directly present in that request context; the plugin can call using its own service identity.

Service credentials are appropriate for:

- Scheduled jobs.
- Sync or indexing tasks initiated by the backend.
- Plugin-to-plugin calls without an upstream user request.
- Certain webhooks/service callers authenticated by an appropriate service mechanism.

A service principal is not an anonymous user and does not represent every member of a team. It identifies which backend service is making the call.

### 5.2 Obtaining the Current Plugin's Credentials

The backend `auth` service provides `getOwnServiceCredentials()`:

```ts
const serviceCredentials = await auth.getOwnServiceCredentials();
```

These credentials can serve as the source principal when minting request tokens for another plugin. Never construct bearer token strings manually or self-sign JWTs in business code; use the Auth service to produce standard credentials.

### 5.3 Service-to-Service Token for a Target Plugin

Example where the `delivery` plugin calls Catalog under its own identity:

```ts
const serviceCredentials = await auth.getOwnServiceCredentials();

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: serviceCredentials,
  targetPluginId: 'catalog',
});

const catalogBaseUrl = await discovery.getBaseUrl('catalog');

const response = await fetch(
  catalogBaseUrl + '/entities/by-name/component/default/payments-service',
  {
    headers: {
      Authorization: 'Bearer ' + token,
    },
  },
);

if (!response.ok) {
  throw new Error('Catalog request failed: HTTP ' + response.status);
}
```

This flow mints a token targeted at the `catalog` plugin. The backend plugin passes that token in the `Authorization` header when calling the internal API.

Key points to remember:

- `targetPluginId` must match the target plugin's ID.
- Use the Discovery service to resolve the plugin's base URL rather than hardcoding host/port.
- The token is generated for a specific request and should be minted right before the call.
- Never store tokens in a database, cache, config file, or log for later reuse.
- The target plugin still enforces authorization according to its own policies.

### 5.4 Background Tasks Without an HTTP Request

Example of a periodic scheduler job reading the Catalog to update an index:

```ts
async function refreshIndex() {
  const serviceCredentials = await auth.getOwnServiceCredentials();

  const { token } = await auth.getPluginRequestToken({
    onBehalfOf: serviceCredentials,
    targetPluginId: 'catalog',
  });

  const catalogBaseUrl = await discovery.getBaseUrl('catalog');

  const response = await fetch(catalogBaseUrl + '/entities', {
    headers: {
      Authorization: 'Bearer ' + token,
    },
  });

  if (!response.ok) {
    throw new Error('Catalog request failed: HTTP ' + response.status);
  }

  const entities = await response.json();
  await updateSearchIndex(entities);
}
```

Here, the plugin initiates the work. Using an assumed user credential would be wrong because no user triggered the job at execution time.

## 6. Choosing Identity When a Plugin Calls Another Plugin

This is a critical backend design decision: **is the call continuing a user's request or running the plugin's own work?**

### 6.1 On Behalf of User: Preserve the Caller

For instance, a user opens the Delivery page, asking the `delivery` plugin to retrieve data from Catalog. The `delivery` plugin should forward the user's identity when calling Catalog:

```ts
router.get('/components/:name', async (req, res) => {
  const callerCredentials = await httpAuth.credentials(req);

  const { token } = await auth.getPluginRequestToken({
    onBehalfOf: callerCredentials,
    targetPluginId: 'catalog',
  });

  const catalogBaseUrl = await discovery.getBaseUrl('catalog');
  const entityName = encodeURIComponent(req.params.name);

  const response = await fetch(
    catalogBaseUrl + '/entities/by-name/component/default/' + entityName,
    {
      headers: {
        Authorization: 'Bearer ' + token,
      },
    },
  );

  if (!response.ok) {
    res.status(response.status).json({ error: 'CATALOG_REQUEST_FAILED' });
    return;
  }

  res.json(await response.json());
});
```

This call preserves the originating principal across the plugin-to-plugin chain. If the caller is a user, the target plugin receives user context; if the caller is a service, service context is preserved. Use this pattern only when the endpoint permits those caller types.

### 6.2 On Behalf of Own Service: Plugin-Initiated Work

For example, an hourly sync job that does not originate from a user request. When calling Catalog, the plugin uses its own credentials:

```ts
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: await auth.getOwnServiceCredentials(),
  targetPluginId: 'catalog',
});
```

This is the right choice for independent background tasks. Never store user credentials from an earlier request to run jobs later.

### 6.3 Decision Table

| Scenario | Appropriate Principal | Reason |
|---|---|---|
| User views an entity via the Delivery plugin | Request's user credentials | Preserves caller and user permissions |
| User requests a deployment preview | User credentials | Audits requester and checks permissions |
| Periodic Catalog sync job | Plugin's service credentials | Work initiated by backend itself |
| Plugin A calls plugin B on a user request | User/service credentials from request | Preserves original principal |
| Plugin A runs a batch job and calls plugin B | Own service credentials | No human caller present |
| GitHub action creates a repository | Appropriate SCM credential / service account | Backstage service token is not a GitHub token |

```mermaid
sequenceDiagram
  actor User as User
  participant FE as Frontend
  participant A as Delivery Plugin
  participant B as Catalog
  participant Job as Scheduler
  User->>FE: View Component
  FE->>A: Request with user credentials
  A->>A: httpAuth.credentials(req)
  A->>B: Request token onBehalfOf=user
  B-->>A: Catalog response under caller context
  A-->>FE: Result
  Job->>A: Run scheduled batch
  A->>A: auth.getOwnServiceCredentials()
  A->>B: Request token onBehalfOf=service
  B-->>A: Catalog response under service context
```

## 7. Endpoints Accepting Both User and Service Credentials

Some endpoints must serve both frontend users and backend service callers. In such cases, do not assume every credential is a user.

Example:

```ts
router.get('/status', async (req, res) => {
  const credentials = await httpAuth.credentials(req);

  if (auth.isPrincipal(credentials, 'user')) {
    const user = await userInfo.getUserInfo(credentials);

    res.json({
      callerType: 'user',
      userEntityRef: user.userEntityRef,
    });
    return;
  }

  if (auth.isPrincipal(credentials, 'service')) {
    res.json({
      callerType: 'service',
    });
    return;
  }

  res.status(401).json({ error: 'UNSUPPORTED_PRINCIPAL' });
});
```

`auth.isPrincipal` checks and narrows the principal type. When an endpoint allows both, clearly define what each type may do. For example, a user might view deployment status for services they are permitted to access, while a service caller is allowed only on defined health/integration endpoints.

Do not broaden service caller permissions just because some internal jobs need access. Write policies scoped by plugin, action, and resource instead of an "all services allowed" rule.

## 8. Authentication and Authorization Are Two Separate Steps

Authentication answers: **who is the caller?** Authorization answers: **is that caller allowed to do this?**

Example:

- `httpAuth.credentials(req)` extracts verified credentials.
- `auth.isPrincipal(credentials, 'user')` or `'service'` identifies the principal type.
- `userInfo.getUserInfo(credentials)` fetches user principal details.
- The permission framework or business policy decides read/write permissions on resources.
- Target plugins continue checking permissions when receiving service-to-service requests.

Valid user credentials do not mean a user can deploy to production. Valid service credentials do not mean a plugin can access every Catalog API.

An authorization check should consider at least:

1. Is the principal a user or a service?
2. Who specifically is the principal?
3. Which action is requested: read, create, update, delete, deploy?
4. Which resource is affected: entity, repository, environment, cluster?
5. Does the permission policy permit the principal to perform that action on that resource?

Never rely solely on UI buttons or a `spec.owner` field in the Catalog. The backend must enforce authorization at the API boundary.

## 9. Distinguishing Service Credentials from External System Credentials

A backend plugin may need to call both Backstage plugins and external services. The two flows require different credentials.

```mermaid
flowchart TD
  P["Backstage plugin"] -->|"Backstage request token"| CAT["Backstage Catalog plugin"]
  P -->|"GitHub App / PAT"| GH["GitHub API"]
  P -->|"Service account / workload identity"| K8S["Kubernetes API"]
  P -->|"API key / OAuth client"| CMDB["CMDB API"]
  P -->|"DB connection credentials"| DB["Database"]
```

| Target | Appropriate Mechanism |
|---|---|
| Another Backstage plugin | `auth.getPluginRequestToken(...)` |
| GitHub/GitLab | SCM integration or appropriate OAuth/delegated credentials |
| Kubernetes | Service account or workload identity configured for the cluster |
| CMDB | CMDB API credential / OAuth client |
| Database | Database service and corresponding secret configuration |

Never send a Backstage plugin token to GitHub or Kubernetes unless the target system is built to verify that token type. Likewise, never put a GitHub PAT in a header to call Catalog.

### 9.1 When Calling External Systems on Behalf of a User

If business logic requires acting in GitHub under the user's own identity (e.g., opening a pull request with the user's permissions), use OAuth delegation/user token flows supported by the SCM provider and frontend/backend integrations.

If the operation is portal automation (e.g., a template creating an organization repository using a service account), use a properly scoped service credential. Record both who initiated the task and which credential executed the action; those two identities can differ.

## 10. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `getOwnServiceCredentials()` for user-initiated requests | Loses caller context and can skew permission checks and audits | Use credentials extracted from the request as `onBehalfOf` |
| Using user credentials for scheduled jobs | Job depends on a user's session/token and can expire | Use own service credentials |
| Calling `userInfo` with a service principal | Fails because a service principal is not a user | Check `auth.isPrincipal` or restrict to user |
| Allowing both principals on every endpoint | Service callers can hit user-only APIs | Restrict `allow` and define separate policies |
| Parsing JWTs manually in a plugin | Easy to skip verification or couple to internal token format | Use `httpAuth` and `auth` services |
| Caching plugin-to-plugin tokens | Token expires or carries stale permission context | Mint tokens right before each request |
| Sending Backstage service tokens to SCM | External system cannot verify token or trust model is broken | Use SCM integrations/OAuth/service credentials |
| Treating `spec.owner` as access permission | Users can bypass controls if backend skips checks | Enforce permissions in the backend |
| Logging full credentials/headers | Leaks tokens and sensitive identities | Log only principal type/ref and request ID when needed |
| Turning every auth error into 500 | Hard to distinguish Unauthorized, Forbidden, and upstream errors | Map errors properly without leaking secrets |

## 11. Hands-On Exercise: Building an Endpoint That Preserves Caller Identity

### Scenario

The `delivery` plugin needs an endpoint to inspect Components in the Catalog. Users call the endpoint from the frontend; a scheduler job also reads the Catalog to update an index.

### Part A — User Request

1. Inject `coreServices.httpAuth`, `coreServices.userInfo`, `coreServices.auth`, and `coreServices.discovery`.
2. Create route `GET /components/:name`.
3. Extract user credentials via `httpAuth.credentials(req, { allow: ['user'] })`.
4. Retrieve `userEntityRef` and `ownershipEntityRefs` when needed.
5. Mint a plugin request token with `onBehalfOf` set to user credentials and `targetPluginId: 'catalog'`.
6. Use Discovery to locate the Catalog base URL and call the entity API.
7. Enforce permission checks before returning sensitive data.

### Part B — Background Job

1. Create a scheduled task.
2. Obtain `auth.getOwnServiceCredentials()`.
3. Mint a request token for Catalog using the service credentials.
4. Call the Catalog API and update the index.
5. Log plugin ID, task ID, principal type, and outcome; never log tokens.

### Part C — Testing

| Test Case | Expected Result |
|---|---|
| User credentials call user-only route | Accepted after auth and permission check |
| Service credentials call user-only route | Rejected |
| Service credentials call route allowing services | Handled per service policy |
| User credentials forwarded to Catalog | Catalog receives user context |
| Background job calls Catalog | Catalog receives plugin's service principal |
| Service principal calls `userInfo` | Rejected / not executed |
| Old token reused after long delay | Design avoids this; mint fresh token before request |
| Backstage token sent to GitHub API | Invalid approach; must use SCM credential |

### Completion Criteria

- Clearly distinguish user principals and service principals.
- Endpoints accept only the caller types required by business logic.
- User requests preserve the caller when calling other plugins.
- Background jobs use own service credentials.
- `userInfo` is invoked only with user credentials.
- Plugin-to-plugin tokens are generated right before calling and never stored.
- Authorization is enforced in the backend.
- SCM/Kubernetes/CMDB credentials are separated from Backstage credentials.

### Self-Check Questions

1. How do user credentials and service credentials differ in principal?
2. Why is `httpAuth.credentials(req, { allow: ['user'] })` helpful for user-facing endpoints?
3. Can `userInfo.getUserInfo()` accept service credentials? Why or why not?
4. When a user request passes through two backend plugins, why should `onBehalfOf` use the request's credentials?
5. When should `auth.getOwnServiceCredentials()` be used?
6. Why should tokens returned by `getPluginRequestToken()` not be cached for reuse?
7. Can Backstage service credentials be used to call the GitHub API?
8. Why is successful authentication insufficient to permit a deployment?
9. If an endpoint accepts both users and services, how should authorization branch?

## 12. References

- [Backstage — Authentication](https://backstage.io/docs/auth/)
- [Backstage — Auth Service](https://backstage.io/docs/backend-system/core-services/auth/)
- [Backstage — HTTP Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
- [Backstage — User Info Service](https://backstage.io/docs/backend-system/core-services/user-info/)
- [Backstage — HTTP Router Service](https://backstage.io/docs/backend-system/core-services/http-router/)
- [Backstage — Service-to-Service Auth](https://backstage.io/docs/auth/service-to-service-auth/)
- [Backstage — Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/)

> **Version note:** examples use the new backend system and current core services. Older Backstage applications may use different auth/identity APIs; when migrating, consult the packages and migration guide for your running version. This lesson focuses on distinguishing user credentials and service credentials in the backend; a dedicated Content QA pass has not yet been performed.

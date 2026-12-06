# Distinguishing API Descriptions, Try It Out Testing, and Live Service Access Permissions

> **Chapter: API Catalog.** In **DEVOPS_BACKSTAGE**, the API Catalog helps developers discover API contracts, see which services provide or consume them, locate owners, and understand how to integrate. API Docs can display OpenAPI specs and offer a `Try It Out` action to send real requests. However, documentation describes an endpoint, the test button sends an HTTP request, and actual access is governed by the target API's authentication and authorization systems. Clearly distinguishing these three layers prevents assuming that registering an API in the Catalog grants users permission to call the service.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish an API entity, API definition, API endpoint, and API runtime.
2. Declare an API in the Software Catalog using `kind: API` and `spec.definition`.
3. Link Components providing or consuming an API via `providesApis` and `consumesApis`.
4. Understand how the API Docs plugin renders OpenAPI, AsyncAPI, and GraphQL.
5. Explain how `Try It Out` sends live requests to the server declared in OpenAPI.
6. Verify HTTPS, CORS, DNS, network, and `servers` prerequisites before testing calls.
7. Distinguish Backstage sign-in, API authentication, and API authorization.
8. Choose between direct browser calls, going through the Backstage proxy, or building a backend plugin.
9. Restrict allowed HTTP methods in Swagger UI.
10. Verify permissions, errors, and auditing on the target service before putting an API into use.

## 2. Three Layers to Distinguish

The API Catalog, API Docs, and the API runtime are related, yet they address different problems.

| Layer | Core Question | Which Backstage Feature or System Is Responsible? |
|---|---|---|
| API description (contract) | What endpoints, schemas, and request/response shapes does the API have? | API entity, OpenAPI/AsyncAPI/GraphQL definition, and API Docs |
| Trying the API (Try It Out) | Can a sample request reach the server, and what is the response? | Swagger UI in the browser or an API testing tool |
| Live service access permissions | Who is allowed to call which endpoints, with what data and actions? | API gateway, identity provider, service authentication, and authorization |

Example: the Catalog can show an API with `GET /payments` and `POST /payments`. Being able to read this contract does not mean a user is allowed to create payments. `Try It Out` might send a GET request successfully while a POST request returns `401 Unauthorized` or `403 Forbidden` from the service.

### 2.1 What the API Catalog Provides

An API entity in the Software Catalog describes an interface that a Component can expose. The entity stores a name, description, owner, system, definition type, lifecycle, schemas, operations, parameters, request/response structures, and relations between the API and its providing or consuming Components.

The API Catalog is a catalog of metadata and contracts. It is not an API gateway, does not run services on behalf of API-owning teams, and does not issue credentials to viewers.

### 2.2 What Try It Out Does

For OpenAPI, API Docs uses Swagger UI to render operations and allow users to fill in parameters, request bodies, and authentication before sending requests. Requests are sent to the server URL specified in the OpenAPI definition.

The displayed result is the response of that single call at that moment. It can help quickly sanity-check an endpoint, yet it does not prove the API is always up, meets an SLA, handles production load, or grants the same permissions to other users.

### 2.3 What Determines Access Permissions

The live service must authenticate requests and decide whether the principal is allowed to perform the operation. Decisions may rely on access tokens, API keys, mTLS certificates, scopes, roles, permissions, tenants, resource ownership, network boundaries, or business rules.

The `spec.owner` field on an API entity identifies the team responsible for the API as a point of contact. It is not an ACL and does not automatically grant runtime permissions to members of that team.

## 3. Declaring an API Entity in the Software Catalog

An API entity uses `apiVersion: backstage.io/v1alpha1` and `kind: API`. Key fields:

| Field | Meaning |
|---|---|
| `metadata.name` | Identifying name of the API entity in the Catalog |
| `metadata.description` | Description of the API's purpose |
| `spec.type` | Definition format, e.g., `openapi`, `asyncapi`, `graphql`, `grpc` |
| `spec.lifecycle` | Lifecycle state of the API |
| `spec.owner` | Responsible team or user |
| `spec.system` | System to which the API belongs, if any |
| `spec.definition` | API contract content matching the declared format |

`spec.lifecycle: production` expresses the lifecycle state declared by the owner; it is neither a health check nor an SLA guarantee. Similarly, `info.version` in OpenAPI is the version of the described contract and does not prove which deployment is running that version.

Example API entity for Payments:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  namespace: default
  name: payments-api
  description: API for creating and querying payment transactions
  tags:
    - payments
    - rest
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  system: payment-platform
  definition: |
    openapi: "3.0.3"
    info:
      title: Payments API
      version: 1.4.0
      description: API for managing payment transactions
    servers:
      - url: https://api.example.com/payments/v1
    paths:
      /payments:
        get:
          summary: List payments the caller is authorized to view
          operationId: listPayments
          responses:
            '200':
              description: Payment list
        post:
          summary: Create a new payment
          operationId: createPayment
          requestBody:
            required: true
            content:
              application/json:
                schema:
                  type: object
                  required:
                    - amount
                    - currency
                  properties:
                    amount:
                      type: number
                    currency:
                      type: string
          responses:
            '201':
              description: Payment created
            '401':
              description: Unauthenticated
            '403':
              description: Insufficient permissions
    components:
      securitySchemes:
        bearerAuth:
          type: http
          scheme: bearer
    security:
      - bearerAuth: []
```

`spec.definition` must contain a definition in the selected format. In OpenAPI, `servers` defines the base URL for operations. If `servers` is missing, the OpenAPI widget may use the Backstage page origin as the base URL, causing `Try It Out` to send requests to Backstage itself by mistake.

### 3.1 Storing the Definition Inline or Referencing a File

For small APIs, you can write the definition inline inside `catalog-info.yaml`. For large APIs, extract the OpenAPI spec into a separate file for easier review, validation, and reuse.

Example referencing a file in the same repository:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  definition:
    $text: ./openapi/payments.yaml
```

The Catalog supports placeholders like `$text`, `$json`, and `$yaml` to load content from files or URLs. If fetching a definition from a host outside configured integrations, the backend must allowlist the host/path via `backend.reading.allow`. Only permit trusted spec sources; avoid pointing definitions to user-controlled arbitrary URLs.

### 3.2 Linking Components Providing and Consuming APIs

A Component uses `spec.providesApis` to declare APIs it exposes and `spec.consumesApis` to declare APIs it uses.

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  namespace: default
  name: payments-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: payment-platform
  providesApis:
    - payments-api
  consumesApis:
    - fraud-score-api
```

These relationships help developers see which service provides an API and which services depend on it. They are Catalog relations for dependency discovery; they do not create network routes, register clients, or grant access tokens.

## 4. The API Docs Plugin and Rendered Formats

`@backstage/plugin-api-docs` adds the API Explorer and API content on Catalog entity pages. The plugin displays API entities in a standalone API list and in entity API/Definition tabs.

Per current plugin documentation, built-in renderers support:

| Format | Rendering Capability |
|---|---|
| OpenAPI 2 and 3 | API operations, parameters, request/response, and Swagger UI |
| AsyncAPI 2 and 3 | Description of message-driven/event-driven APIs |
| GraphQL | GraphQL schema |
| Other formats | Rendered as plain text or extended via custom renderer |

The Catalog model accepts `spec.type: grpc`, yet that does not mean API Docs provides a full interactive gRPC client by default. If using a format without a built-in renderer, use an appropriate plugin/custom widget or specialized tool.

In the new frontend system, you can enable extensions for API definitions and API lists in app config:

```yaml
app:
  extensions:
    - entity-content:api-docs/definition
    - entity-content:api-docs/apis
    - entity-card:api-docs/providing-components:
        config:
          filter:
            kind: api
    - entity-card:api-docs/consuming-components:
        config:
          filter:
            kind: api
```

In the old frontend system, the plugin must be wired into routes/API entity pages using the legacy configuration pattern. Follow instructions appropriate for the frontend system your Backstage app runs.

## 5. Where Does Try It Out Send Requests?

`Try It Out` does more than read schemas. When a user executes an operation, Swagger UI constructs an HTTP request from the OpenAPI definition:

1. Select an operation, e.g., `GET /payments`.
2. Enter path/query parameters or a request body if required by the operation.
3. Supply authentication if required by the API.
4. Swagger UI combines the base URL in `servers` with the operation path.
5. The browser sends the request to that endpoint.
6. Response status, headers, and body are displayed in the widget.

Example:

```yaml
servers:
  - url: https://api.example.com/payments/v1
paths:
  /payments:
    get:
      operationId: listPayments
```

The request goes to `https://api.example.com/payments/v1/payments`. This path is the request target, not where Backstage stores the definition.

### 5.1 Checking the Base URL

OpenAPI 3 uses `servers`. OpenAPI 2 uses `host`, `basePath`, and `schemes`. AsyncAPI has its own server definitions for brokers/protocols.

Avoid using placeholder URLs or real production URLs across every environment. Manage definitions per environment or configure appropriate servers to prevent sending test payloads to production.

If the widget sends requests to the Backstage host, inspect `servers` first. When no server URL is present, Swagger UI may fall back to `window.location.origin`.

### 5.2 The Browser Must Be Able to Reach the Endpoint

When Swagger UI sends requests directly from the browser, the user's machine must resolve DNS and have a network route to the endpoint. The API must serve HTTPS and allow CORS for the Backstage origin.

Common checks include:

- Is the endpoint reachable from the developer's laptop/browser?
- Does the developer need a VPN or private network?
- Is the TLS certificate valid and trusted by the browser?
- Does the API return CORS headers for the Backstage origin?
- Are `OPTIONS` preflight requests handled by the gateway?
- Are the HTTP methods and request headers allowed by the CORS policy?

An API reachable from the Backstage backend's cluster or private subnet is not necessarily reachable from a user's browser. If the endpoint cannot be accessed directly, consider using a proxy or backend plugin.

## 6. Distinguishing Backstage Sign-In, API Authentication, and Authorization

This is the most critical aspect when enabling live API calls.

### 6.1 Backstage Sign-In Identifies the Portal User

Backstage authentication establishes the identity of a user/service within the Backstage ecosystem. Backstage tokens are used to call Backstage backend APIs that require credentials.

This token does not automatically become a valid credential for the Payments API. The target API must recognize and trust that issuer/token, or an appropriate token exchange mechanism must exist.

Backstage can configure multiple auth providers: one for sign-in and others for authorizing access to third-party resources. Configuring a provider does not automatically attach tokens to every Swagger UI request.

### 6.2 API Authentication Identifies the Service Caller

A real API may require HTTP Basic or Bearer tokens, OAuth 2.0/OIDC access tokens, API keys, mutual TLS, service-to-service identities, or signed requests.

OpenAPI describes this mechanism in `components.securitySchemes` and `security`. Bearer token example:

```yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
security:
  - bearerAuth: []
```

OAuth2 Authorization Code example:

```yaml
components:
  securitySchemes:
    paymentsOAuth:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://identity.example.com/oauth2/authorize
          tokenUrl: https://identity.example.com/oauth2/token
          scopes:
            payments.read: Read payments
            payments.write: Create payments
security:
  - paymentsOAuth:
      - payments.read
```

These declarations tell Swagger UI which credential type and scopes the API expects. They do not create an OAuth client, grant scopes to users, or alter service policies.

To enable the OAuth2 Authorization Code flow in Swagger UI, configure an OAuth client with appropriate redirect URIs, grant types, and scopes. The plugin README also instructs placing `oauth2-redirect.html` in `app/public` and adjusting Content Security Policy per deployment needs. Register the exact redirect URI for each Backstage environment.

### 6.3 Authorization Decides What the Caller Can Do

Once a request is authenticated, the service or API gateway still checks permissions:

- Does the caller have the `payments.read` scope?
- Does the caller have permission to create payments?
- Is the caller authorized to access payments belonging to this tenant?
- Is the caller permitted to hit the production endpoint?
- Does the operation require approval or step-up authentication?

`spec.owner`, `spec.lifecycle`, API tags, and Catalog relations do not replace these checks. Someone permitted to view an API definition is not implicitly authorized to invoke it; an authorized caller may also be restricted to a subset of operations.

### 6.4 Never Embed Secrets in the Catalog or Frontend

Never place API keys, passwords, private keys, or long-lived access tokens in:

- `catalog-info.yaml` or `spec.definition`.
- OpenAPI examples, default values, or example requests.
- Frontend configuration files built and shipped to the browser.
- A `requestInterceptor` sharing a static secret across all users.
- Query strings or URLs that could appear in browser history/logs.

OpenAPI should describe security schemes and dummy examples. Real credentials must be obtained via OAuth flows, user delegation, or a backend secret store per your organization's security architecture.

## 7. Choosing How to Call an API: Direct, Proxy, or Backend Plugin

There are three common patterns when the Backstage frontend needs to call an existing API. The choice depends on network reachability, CORS, credentials, and authorization logic.

| Method | Where Does the Request Travel? | Suitable When | What Must Be Controlled |
|---|---|---|---|
| Direct browser request | User's browser to API | Public/reachable API, HTTPS, proper CORS, no static secrets needed | CORS, user network, OAuth, and token exposure |
| Backstage proxy | Browser to Backstage backend, backend proxies to API | Internal API, lacks CORS, or needs a common ingress | Proxy auth, allowed methods/headers, target auth |
| Custom backend plugin | Browser to Backstage backend plugin, plugin calls service | Requires token exchange, per-user authorization, mTLS, aggregation, or auditing | Permission checks, validation, secret storage, and logging |

### 7.1 Direct Calls from the Browser

This is the simplest option when the API is designed for direct browser calls:

- The API serves HTTPS with a clear CORS policy.
- The endpoint is reachable from users' machines.
- No service secret needs to be shared among users.
- The API authenticates and authorizes every request itself.
- OAuth tokens can be safely obtained by the browser via the configured flow.

If the browser reports a CORS error, Backstage cannot bypass browser security policies merely by editing the OpenAPI definition.

### 7.2 Using the Backstage Proxy for Internal APIs

The Backstage backend includes a proxy plugin allowing the frontend to call downstream services through a backend route. Example configuration permitting only GET:

```yaml
proxy:
  endpoints:
    '/payments-read':
      target: https://payments.internal.example.com
      changeOrigin: true
      credentials: require
      allowedMethods:
        - GET
```

In this example:

- The browser calls the proxy endpoint on the Backstage backend.
- The proxy forwards the request to the Payments service.
- `credentials: require` requires the caller to hold Backstage user or service credentials; these credentials are not automatically forwarded upstream.
- `allowedMethods: [GET]` restricts the proxy to read-only HTTP methods.

Credential modes to distinguish:

| Value | Behavior |
|---|---|
| `require` | Caller must present Backstage credentials; does not forward them upstream |
| `forward` | Caller must present Backstage credentials and proxy forwards them upstream |
| `dangerously-allow-unauthenticated` | Proxy does not require Backstage credentials; upstream may still authenticate itself |

If upstream needs a specific `Authorization` header, explicitly configure which headers may be forwarded. By default, the proxy forwards only a safe subset of headers; use `allowedHeaders` to permit `Authorization` when genuinely required.

Example configuring a static upstream token:

```yaml
proxy:
  endpoints:
    '/payments-read':
      target: https://payments.internal.example.com
      credentials: require
      allowedMethods:
        - GET
      headers:
        Authorization: Bearer ${PAYMENTS_READ_TOKEN}
```

This creates a shared service identity upstream. Any caller permitted to hit the route causes the proxy to use that token. Therefore, only use minimal scopes, restrict methods/paths, restrict callers, and never use this configuration to impersonate per-user privileges. If per-caller authorization is required, authenticate the user and authorize inside a backend plugin or have upstream accept delegated user tokens.

`credentials: require` only protects the proxy route with Backstage credentials. It does not verify that the caller is authorized to read specific payments upstream. Never enable `dangerously-allow-unauthenticated` just to work around 401/403 errors.

### 7.3 When Is a Custom Backend Plugin Needed?

Use a backend plugin when integration logic goes beyond static proxying:

- Exchanging a Backstage user identity for a downstream service token.
- Calling OAuth token exchange or service-to-service authentication.
- Keeping secrets, certificates, or private keys on the backend.
- Checking Backstage permissions before executing an operation.
- Enforcing per-user tenant/resource authorization.
- Validating request bodies, restricting endpoints, or filtering response data.
- Adding auditing, rate limiting, caching, retries, and circuit breakers.
- Connecting to protocols or networks inaccessible to browsers.

A backend plugin must authenticate callers and check permissions on every operation. Do not treat routing through the backend as sufficient security if routes lack permission policies.

## 8. Restricting Try It Out by Risk Level

Try It Out can execute GET, POST, PUT, PATCH, or DELETE if permitted by the OpenAPI definition and Swagger UI. A test action can create real data or mutate service state.

| Risk Level | Example | Recommendation |
|---|---|---|
| Read-only | GET list or details | May be allowed with suitable test data |
| Data creation | POST create payment | Only use sandbox/test tenant and dummy payloads |
| Data modification | PUT/PATCH update payment | Requires narrow scopes and recoverable data |
| Data deletion | DELETE payment | Disable in shared portals or require separate process |
| Financial/execution action | Capture, refund, transfer | Never enable testing against production; use sandbox and approvals |

API Docs supports customizing `supportedSubmitMethods` on the OpenAPI widget. You can restrict it to specific methods:

```tsx
const supportedSubmitMethods = ['get', 'head'];

const definitionWidgets = defaultDefinitionWidgets().map(widget => {
  if (widget.type === 'openapi') {
    return {
      ...widget,
      component: definition => (
        <OpenApiDefinitionWidget
          definition={definition}
          supportedSubmitMethods={supportedSubmitMethods}
        />
      ),
    };
  }

  return widget;
});
```

This snippet belongs to the app's `apiDocsConfigRef` factory widget configuration. An empty array disables `Try It Out` on the OpenAPI widget. Hiding or restricting methods in the UI only reduces accidental actions; the service must still enforce server-side authorization.

### 8.1 Designing a Test Environment

- Prefer sandbox APIs and test tenants.
- Use synthetic data; avoid real customer data.
- Issue read-only OAuth scopes if exercises only require GET.
- Enforce rate limits and quotas so tests do not cause load issues.
- Use idempotency keys for creation operations if supported by the API.
- Maintain mechanisms to reset/clean up test data.
- Never allow browsers to store shared credentials or long-lived secrets.

## 9. Distinguishing API Entities from the Catalog REST API

Two different things are often casually called "Catalog API":

1. **API entity:** an entity with `kind: API` describing a service's interface, e.g., Payments API.
2. **Software Catalog REST API:** Backstage backend endpoints for reading/querying entity metadata, e.g., `/api/catalog/entities/by-query`.

The Software Catalog REST API is for integrating with Catalog metadata. It is not the Payments service endpoint. When calling the Catalog REST API, clients must use the Backstage backend URL and credentials per Backstage policies. When calling the Payments API, clients must use the base URL and authentication required by the Payments service.

Example querying Catalog entities:

```http
GET /api/catalog/entities/by-query?filter=kind=API
Authorization: Bearer <BACKSTAGE_TOKEN>
```

This is a request to the Backstage Catalog backend. In contrast:

```http
GET https://api.example.com/payments/v1/payments
Authorization: Bearer <PAYMENTS_API_ACCESS_TOKEN>
```

is a request to the live Payments API. The two tokens may have completely different issuers, audiences, scopes, and validation logic.

## 10. Checklist Before Enabling Try It Out

Follow this sequence to isolate failures to the right layer:

1. **Catalog entity:** confirm the API entity exists with valid owner, lifecycle, and definition.
2. **Definition:** validate OpenAPI; check paths, methods, schemas, responses, and security schemes.
3. **Server URL:** confirm `servers` points to the right environment.
4. **Network:** verify the browser has DNS, VPN, route, and TLS access to the host.
5. **CORS:** check preflight requests and required headers/methods.
6. **Authentication:** obtain credentials of the right type, audience, and scope.
7. **Authorization:** use a test principal to verify service policies.
8. **Try It Out:** test read-only or sandbox requests first.
9. **Service logs:** correlate request ID, principal, route, response status, and audit logs.
10. **Governance:** restrict methods, environments, and permitted user groups.

A single successful test only proves that specific request was accepted under specific conditions. It does not prove every operation, every user, or every environment is permitted.

## 11. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| API entity in Catalog but missing Definition tab | API Docs extension not enabled or entity is not kind API | Check plugin and entity page extensions |
| API definition renders as plain text | Format lacks a built-in renderer | Use supported OpenAPI/AsyncAPI/GraphQL or add a custom renderer |
| Try It Out targets Backstage host | OpenAPI missing `servers` | Declare the correct server base URL |
| Browser reports CORS error | Upstream does not allow origin/method/header | Configure CORS on API gateway/service or use proxy |
| Browser cannot resolve host | API only has DNS/private route inside cluster | Use VPN, proxy, or backend plugin |
| Certificate error | TLS chain untrusted by browser or hostname mismatch | Fix certificate and hostname; never disable TLS verification |
| 401 Unauthorized | Missing token, expired token, wrong issuer/audience, or wrong auth scheme | Check security scheme and token flow |
| 403 Forbidden | Caller authenticated but lacks scope/role/resource permission | Check policy on API gateway/service |
| Logged into Backstage yet API returns 401 | Backstage token not accepted upstream | Configure delegated OAuth or backend token exchange |
| Proxy returns 401 | Caller lacks Backstage credentials or proxy policy mismatch | Check proxy credentials mode and backend auth |
| Proxy returns 403 | Method blocked or upstream denied permission | Check `allowedMethods` and service policy |
| POST body lost through proxy | Request body consumed by middleware before proxy | Review `proxy.reviveConsumedRequestBodies` and `Content-Type` |
| GET works but POST/DELETE blocked | `supportedSubmitMethods` or `allowedMethods` restricted to read | Check UI and proxy limits; keep server-side policy |
| Definition from URL fails to load | Host not allowlisted in backend reading | Check `backend.reading.allow` and integrations |
| Response shows data for unexpected user | Shared service token used or upstream ignores user identity | Switch to per-user delegated authorization |
| API owner cannot execute operations | Catalog owner is only accountability metadata | Grant access at API gateway/service per actual policy |

## 12. Practice Lab: Describing and Safely Testing Payments API

### Context

DEVOPS_BACKSTAGE manages Component `payments-service` and API entity `payments-api`. The team wants developers to view the API contract, test the GET endpoint in a sandbox, and understand why POST operations require separate permissions.

### Part A — Create the API Entity

1. Create an API entity with `kind: API` and `spec.type: openapi`.
2. Declare owner, lifecycle, system, and definition.
3. Declare `servers` pointing to the sandbox URL.
4. Add Bearer/OAuth2 security schemes as required by the sandbox.
5. Link the Component via `providesApis`.

### Part B — Display in API Docs

1. Enable the API Definition extension for API entities.
2. Enable the API list or API Explorer if needed by the app.
3. Open the API entity in the Catalog and inspect the definition.
4. Verify operations and base URL render accurately.
5. Confirm Try It Out only permits GET/HEAD in the lab environment.

### Part C — Test Requests

1. Open `GET /payments`.
2. Provide a sandbox access token with scope `payments.read`.
3. Send a request with valid query parameters.
4. Verify response status, body, and request ID.
5. Test without a token to observe `401`.
6. Test with a token lacking the appropriate scope to observe `403` if enforced by the sandbox.

### Part D — Verify POST

1. Describe `POST /payments` in OpenAPI.
2. Keep the POST operation restricted to sandbox mode.
3. Enable this method only with a test tenant and scope `payments.write`.
4. Send a dummy payload matching the schema.
5. Verify service audit logs record the right principal and outcome.
6. Delete or reset test data per sandbox procedures.

### Part E — Compare Direct Request vs. Proxy

| Check | Direct Browser | Backstage Proxy |
|---|---|---|
| Browser needs to reach API host | Yes | Does not need to reach upstream directly |
| Upstream CORS | Must be configured | Can be handled at proxy |
| Backstage credentials | Do not automatically become API tokens | Can be required on proxy route |
| Upstream secret | Never put in browser | Can stay on backend, though route must be restricted |
| Per-user authorization | API must receive proper user token | Must forward/delegate or check in backend plugin |
| Internal network | Browser needs VPN/route | Backend needs route to upstream |

### Completion Criteria

- Successfully creates an API entity with a valid definition.
- Properly links the providing Component.
- Understands the API Catalog only describes contracts and relations.
- Knows Try It Out sends requests to the described server.
- Can verify HTTPS, CORS, network, and server URL.
- Distinguishes Backstage sign-in from API authentication.
- Can explain `401` and `403`.
- Never places secrets in the Catalog or frontend.
- Can restrict allowed test methods per environment.
- Knows when a proxy or backend plugin is needed.
- Live services still enforce server-side authorization.

### Self-Check Questions

1. How does an API entity differ from a running API endpoint?
2. What roles do `spec.definition` and `servers` play?
3. Does `Try It Out` send requests from the browser or from the Catalog backend?
4. Why can omitting `servers` send requests to the Backstage origin?
5. Why can an API definition with a security scheme still return `401`?
6. What is the difference between authentication and authorization?
7. Why does `spec.owner` not automatically grant API call permissions?
8. When should you use the Backstage proxy?
9. Why does `credentials: require` not mean the upstream has authenticated the user?
10. How can you disable Try It Out or restrict HTTP methods?
11. Why should a shared API key never be placed inside `requestInterceptor`?
12. Where does the Catalog REST API differ from the live Payments API?

## 13. References

- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — API Documentation plugin](https://github.com/backstage/backstage/tree/master/plugins/api-docs)
- [Backstage — API Docs plugin reference](https://backstage.io/api/stable/modules/_backstage_plugin-api-docs.html)
- [Backstage — Authentication](https://backstage.io/docs/auth/)
- [Backstage — Proxying](https://backstage.io/docs/plugins/proxying/)
- [Backstage — Call Existing API](https://backstage.io/docs/next/plugins/call-existing-api/)
- [Backstage — Software Catalog REST API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [Swagger UI — Configuration](https://swagger.io/docs/open-source-tools/swagger-ui/usage/configuration/)
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS)

> **Version Note:** API Docs extensions, renderers, Swagger UI configuration, and frontend wiring may differ across the new frontend system, old frontend system, and plugin versions. Proxy examples show generic backend configuration; check target, credential mode, allowed headers/methods, and API gateway policies in your deployment environment. Examples illustrate sandbox requests only; never use Try It Out to mutate production data without appropriate controls. This lesson focuses on distinguishing contracts, test calls, and access permissions; specialized Content QA review has not been performed yet.

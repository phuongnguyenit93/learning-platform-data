# Creating an HTTP Router and Validating Input Schemas

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** Plugin backend  
> **Objective:** Build an HTTP API for a Backstage backend plugin using Express and coreServices.httpRouter; design clear routes; validate request bodies, path parameters, and query parameters with schemas; handle errors according to Backstage conventions; protect endpoints with authentication/permissions; and test request/response contracts.

## 1. Where Does the HTTP Router Live in a Backend Plugin?

A Backstage backend plugin exposes functionality through HTTP endpoints. A plugin does not open its own HTTP server; it registers a router with the coreServices.httpRouter service. The backend framework manages the URL prefix, authentication policy, and request lifecycle.

For example, a plugin with ID devops registers routes GET /health and POST /deployments. The full URLs are:

| Method | Full Path | Purpose |
| --- | --- | --- |
| GET | /api/devops/health | Check if the plugin is ready |
| GET | /api/devops/deployments | List deployments |
| POST | /api/devops/deployments | Create a deployment |
| GET | /api/devops/deployments/:deploymentId | Read a single deployment |

The /api/devops prefix is derived from the plugin ID. The router only declares relative paths such as /deployments; do not manually add /api or the plugin ID to each route.

The HTTP router service also manages authentication policies for routes. By default, requests must carry valid credentials; the default policy accepts user and service credentials, excluding limited access tokens. Only open routes without login when an endpoint is genuinely public.

## 2. Request Processing Flow

A request passes through multiple layers before returning a response:

~~~mermaid
flowchart TD
  Client["Frontend / API client"]
  Framework["Backstage HTTP router<br/>plugin prefix + auth policy"]
  Router["Express router"]
  Parse["Parse path, query, JSON body"]
  Validate["Schema validation"]
  Authz["Business authorization"]
  Service["Plugin service / database"]
  Response["HTTP response"]
  Error["Error handler"]

  Client --> Framework --> Router --> Parse --> Validate --> Authz --> Service --> Response
  Parse -. invalid .-> Error
  Validate -. invalid .-> Error
  Authz -. denied .-> Error
  Service -. failed .-> Error
~~~

Each layer has a dedicated responsibility:

- **HTTP router service:** mounts the router into the backend and applies authentication policies.
- **Express router:** dispatches by method/path, executes middleware, and runs handlers.
- **Schema validation:** checks structure, data types, bounds, and input formats.
- **Authorization:** determines whether the caller is allowed to perform the action on the resource.
- **Service layer:** executes business logic, queries databases, or calls external systems.
- **Error handling:** translates errors into meaningful HTTP responses.

Do not treat TypeScript types as runtime validation. TypeScript only checks code at build time; HTTP data arrives over the network and must be treated as unknown until verified by a schema.

## 3. Designing Routes and HTTP Contracts

Use routes to represent resources and HTTP methods to represent actions. A deployment management API can follow this convention:

| Method | Route | Typical Success | Meaning |
| --- | --- | --- | --- |
| GET | /deployments | 200 | Read list |
| POST | /deployments | 201 | Create new |
| GET | /deployments/:deploymentId | 200 | Read details |
| PATCH | /deployments/:deploymentId | 200 | Partial update |
| DELETE | /deployments/:deploymentId | 204 | Delete resource |

A good contract should specify:

- Path parameters for identifying resources.
- Query parameters for filtering, pagination, or adjusting reads.
- Request body containing the data to create or update.
- Response body with a stable structure.
- Status codes distinguishing success, input errors, access permissions, and resource state.
- Required vs. optional fields, length limits, and enums clearly defined.

Avoid putting large payloads into query strings, using POST merely to read simple data, or designing routes with inconsistent action names. For APIs exposed to multiple consumers, maintain an OpenAPI contract so clients can generate types and verify compatibility.

## 4. Registering the HTTP Router with the New Backend System

A backend plugin is created with createBackendPlugin. Declare a dependency on coreServices.httpRouter, then attach the router in registerInit.

~~~typescript
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

import { createRouter } from './service/router';
import { createDeploymentService } from './service/deploymentService';

export const devopsPlugin = createBackendPlugin({
  pluginId: 'devops',

  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        logger: coreServices.logger,
      },

      async init({ httpRouter, logger }) {
        const deploymentService = createDeploymentService({ logger });

        httpRouter.addAuthPolicy({
          path: '/health',
          allow: 'unauthenticated',
        });

        httpRouter.use(
          createRouter({
            deploymentService,
            logger,
          }),
        );

        logger.info('DevOps HTTP routes registered');
      },
    });
  },
});
~~~

Export the plugin from the package entrypoint:

~~~typescript
export { devopsPlugin as default } from './plugin';
~~~

Add the package to the backend app:

~~~typescript
const backend = createBackend();

backend.add(import('@internal/plugin-devops-backend'));

backend.start();
~~~

pluginId must be stable and unique within the backend. The package can be named plugin-devops-backend while the ID is devops; the framework uses the ID to construct the /api/devops URL prefix.

## 5. Separating the Router from Plugin Registration

Keeping route implementations in a separate file makes testing and reuse easier. The plugin handles dependency injection; the router handles the HTTP contract.

~~~typescript
import Router from 'express-promise-router';
import { InputError, NotFoundError } from '@backstage/errors';
import { z } from 'zod';

import type { LoggerService } from '@backstage/backend-plugin-api';

export type Deployment = {
  id: string;
  componentRef: string;
  environment: 'development' | 'staging' | 'production';
  version: string;
  replicas: number;
};

export type DeploymentService = {
  create(input: CreateDeploymentInput): Promise<Deployment>;
  getById(id: string): Promise<Deployment | undefined>;
  list(input: ListDeploymentsQuery): Promise<Deployment[]>;
};

export function createRouter(options: {
  deploymentService: DeploymentService;
  logger: LoggerService;
}) {
  const router = Router();

  // Route handlers are added below.

  return router;
}
~~~

express-promise-router forwards promise rejections from async handlers to Express error handling. This ensures business errors are handled in one consistent place rather than wrapping every handler in multiple try/catch blocks.

If you use Router from express instead of express-promise-router, check how your Express version handles rejected promises. In Express 4, async handlers typically require try/catch and calling next(error) or an equivalent wrapper.

## 6. Defining a Schema for the Request Body

Use Zod for runtime data validation. The schema also infers TypeScript types, ensuring the service receives validated data.

Example body for creating a deployment:

~~~typescript
import { z } from 'zod';

export const createDeploymentSchema = z
  .object({
    componentRef: z.string().trim().min(1).max(250),

    environment: z.enum([
      'development',
      'staging',
      'production',
    ]),

    version: z.string().trim().min(1).max(64),

    replicas: z.number().int().min(1).max(20).default(1),
  })
  .strict();

export type CreateDeploymentInput = z.output<
  typeof createDeploymentSchema
>;
~~~

The schema enforces:

- componentRef must be a non-empty, trimmed string no longer than 250 characters.
- environment accepts only one of the three published values.
- version has a bounded length.
- replicas is an integer from 1 to 20; if omitted, it defaults to 1.
- .strict() rejects undeclared fields instead of silently accepting extraneous payload properties.

Do not use .default() to mask fields that are required by business logic. Only set a default when the server has a clear default value documented in the contract.

## 7. Validating Path Parameters and Query Parameters

Path parameters and query parameters are also untrusted inputs. Do not validate only the body and assume req.params or req.query are always valid.

Schemas for ID and list queries:

~~~typescript
export const deploymentIdParamsSchema = z.object({
  deploymentId: z.string().uuid(),
});

export const listDeploymentsQuerySchema = z
  .object({
    environment: z
      .enum(['development', 'staging', 'production'])
      .optional(),

    limit: z.coerce.number().int().min(1).max(100).default(20),

    cursor: z.string().max(500).optional(),
  })
  .strict();

export type ListDeploymentsQuery = z.output<
  typeof listDeploymentsQuerySchema
>;
~~~

req.query.limit is normally a string because query strings are passed in the URL. z.coerce.number() converts valid values to numbers before checking bounds. The schema rejects limit=abc, negative numbers, decimals, or values above 100.

Examples:

~~~text
GET /api/devops/deployments?environment=staging&limit=25
GET /api/devops/deployments/8d5e5d45-a7c0-4c30-b2e8-c51c4e25e3c1
~~~

If an API supports multiple query encodings such as repeated keys or comma-separated values, specify them clearly and write matching schemas. Do not coerce arbitrary input shapes to strings without defining semantics.

## 8. Creating a Parse Helper and Standardizing Validation Errors

You can create a shared helper to avoid duplicating safeParse logic across every route:

~~~typescript
import { InputError } from '@backstage/errors';
import { z } from 'zod';

export function parseInput<TSchema extends z.ZodType>(
  schema: TSchema,
  value: unknown,
  source: string,
): z.output<TSchema> {
  const result = schema.safeParse(value);

  if (!result.success) {
    const details = result.error.issues
      .map(issue => {
        const field = issue.path.join('.') || '<root>';
        return field + ': ' + issue.message;
      })
      .join('; ');

    throw new InputError('Invalid ' + source + ': ' + details);
  }

  return result.data;
}
~~~

This helper performs three tasks:

1. Accepts untrusted input typed as unknown.
2. Returns result.data only after the schema validates it successfully.
3. Throws InputError on invalid input so backend error handling translates it according to API conventions.

Use safeParse when you want explicit control over how errors are formatted. Use parse if you let Zod throw directly and have dedicated error middleware that translates Zod errors into appropriate responses. For Backstage APIs, standardize on InputError or an error response with a clear contract; never return stack traces or entire raw input payloads to clients.

## 9. Combining Schemas in Route Handlers

Below are the routes for the deployment API. The router passes only validated data to the service layer:

~~~typescript
export function createRouter(options: {
  deploymentService: DeploymentService;
  logger: LoggerService;
}) {
  const router = Router();
  const { deploymentService, logger } = options;

  router.get('/health', (_request, response) => {
    response.status(200).json({ status: 'ok' });
  });

  router.get('/deployments', async (request, response) => {
    const query = parseInput(
      listDeploymentsQuerySchema,
      request.query,
      'query parameters',
    );

    const items = await deploymentService.list(query);

    response.status(200).json({ items });
  });

  router.post('/deployments', async (request, response) => {
    const input = parseInput(
      createDeploymentSchema,
      request.body,
      'request body',
    );

    const item = await deploymentService.create(input);

    logger.info('Deployment created', {
      deploymentId: item.id,
      componentRef: item.componentRef,
    });

    response.status(201).json({ item });
  });

  router.get('/deployments/:deploymentId', async (request, response) => {
    const { deploymentId } = parseInput(
      deploymentIdParamsSchema,
      request.params,
      'path parameters',
    );

    const item = await deploymentService.getById(deploymentId);

    if (!item) {
      throw new NotFoundError(
        'Deployment ' + deploymentId + ' was not found',
      );
    }

    response.status(200).json({ item });
  });

  return router;
}
~~~

The handler does not access the database or SCM directly. It validates HTTP input, invokes the service layer, and formats the response. The service layer still validates business invariants, such as whether the component exists, whether the environment permits deployment, or whether the caller has permission on that component.

Schema validation does not replace business validation. A well-formed componentRef can still reference a non-existent entity.

## 10. Handling JSON Bodies and Content-Type

Endpoints expecting JSON require clients to send Content-Type: application/json and a valid payload:

~~~http
POST /api/devops/deployments
Content-Type: application/json
Authorization: Bearer <backstage-token>

{
  "componentRef": "component:default/payments-api",
  "environment": "staging",
  "version": "2.4.1",
  "replicas": 2
}
~~~

In the backend, ensure the request parser populates req.body before invoking the schema. If the body cannot be parsed, the request should be rejected at the HTTP parsing layer. Do not manually call JSON.parse on req.body when the framework already parses JSON.

Cases to handle:

- Empty body when the endpoint expects an object.
- Malformed JSON syntax.
- Incorrect Content-Type.
- Payloads containing unexpected fields.
- Bodies exceeding size limits.
- Clients sending null, arrays, or primitives when the schema requires an object.

Do not raise the body size limit merely to accept large file uploads. File uploads should use an appropriate endpoint/transport with dedicated size limits and content checks.

## 11. Distinguishing Authentication and Authorization

The HTTP router service enforces authentication policies. By default, routes require valid credentials, supporting user and service credentials; limited access tokens are rejected under the default policy.

If the /health endpoint is genuinely public, declare it explicitly:

~~~typescript
httpRouter.addAuthPolicy({
  path: '/health',
  allow: 'unauthenticated',
});
~~~

The path in an auth policy must match the plugin's relative route, including placeholders if present. Never set an unauthenticated policy on endpoints that create deployments, read internal data, or modify resources.

Authentication answers "who is the caller and are their credentials valid?". Authorization answers "is that caller permitted to perform this action?". An authenticated user might still lack permission to deploy to production.

## 12. Retrieving Caller Identity and Checking Permissions

If business logic needs to know the current user, inject coreServices.httpAuth and coreServices.userInfo. Call httpAuth.credentials only when code needs to inspect or use credentials; the framework already verifies incoming tokens before the handler runs.

Example of retrieving user identity:

~~~typescript
const credentials = await httpAuth.credentials(request, {
  allow: ['user'],
});

const user = await userInfo.getUserInfo(credentials);

logger.info('Deployment requested', {
  userEntityRef: user.userEntityRef,
});
~~~

If an endpoint uses the permission framework, inject coreServices.permissions and authorize before calling the service:

~~~typescript
const credentials = await httpAuth.credentials(request);

const [decision] = await permissions.authorize(
  [{ permission: deploymentCreatePermission }],
  { credentials },
);

if (decision.result !== AuthorizeResult.ALLOW) {
  throw new NotAllowedError(
    'You are not allowed to create deployments',
  );
}
~~~

Permissions must be checked on the backend. Hiding a Deploy button in the frontend does not stop a caller from calling the HTTP API directly. When permissions depend on a resource, check the resource reference and appropriate rules rather than only checking that the user is signed in.

## 13. Standardizing Errors and HTTP Status Codes

Use appropriate error types so callers can distinguish causes:

| Case | Backstage Error or Response | Common HTTP Status |
| --- | --- | --- |
| Input fails schema validation | InputError | 400 |
| Missing/invalid credentials | AuthenticationError | 401 |
| Authenticated but forbidden | NotAllowedError | 403 |
| Resource does not exist | NotFoundError | 404 |
| Duplicate or state conflict | ConflictError | 409 |
| Unsupported payload media type | HTTP-layer error | 415 |
| Rate limit exceeded | HTTP-layer error | 429 |
| Backend not ready | ServiceUnavailableError | 503 |
| Unexpected error | Internal error | 500 |

These status codes are common API conventions; verify the error middleware behavior of your Backstage version and framework. @backstage/errors provides standard error types for business errors. Do not catch every exception and convert it into 400, as that hides server errors.

Never send stack traces, SQL, tokens, private endpoints, or sensitive data in responses. Internal logs can retain stack traces with appropriate access control; client responses should contain only actionable messages and stable error codes.

## 14. Middleware, Logging, and Endpoint Protection

Middleware order should be clear. Some concerns can be handled by Backstage's HTTP router service; plugin-specific concerns belong in the Express router.

Points to consider:

- **Authentication:** let the HTTP router service enforce policies on routes.
- **Authorization:** check permissions right before business operations.
- **Validation:** validate input before calling services or databases.
- **Rate limiting:** configure at the backend or gateway; do not write custom in-memory counters if the backend runs multiple replicas.
- **Logging:** record route, request ID, actor ref, resource ref, and duration; never log credentials or sensitive bodies.
- **Timeouts:** bound upstream calls to prevent hanging requests.
- **CORS/proxy:** configure at the backend/gateway layer per deployment rather than opening wildcards indiscriminately.
- **Body size:** set appropriate limits to prevent excessive memory consumption.

Backstage supports rate limiting in backend configuration:

~~~yaml
backend:
  rateLimit:
    global: true
    window: 6s
    incomingRequestLimit: 100
    plugin:
      devops:
        window: 3s
        incomingRequestLimit: 50
~~~

These values are illustrative examples. Adjust them based on real traffic, replica count, request types, and backend capacity. If the backend runs behind a reverse proxy, enable trust proxy only when the proxy is controlled and properly configured; otherwise, client addresses used for rate limiting cannot be trusted.

## 15. When Should You Use OpenAPI Schema-First?

If an API has multiple consumers or requires a strict contract, you can use OpenAPI as the schema source. Backstage provides schema-first tooling to generate typed Express routers, clients, and validate requests/responses against an OpenAPI spec. Current documentation marks this guide as Experimental.

Basic workflow:

~~~bash
yarn backstage-repo-tools package schema openapi validate
yarn backstage-repo-tools repo schema openapi lint
yarn backstage-repo-tools package schema openapi generate --server
~~~

Store the spec in src/schema/openapi.yaml. The generate command produces a router typed with path parameters, queries, and request bodies. You can also generate clients for frontend or separate consumer packages.

OpenAPI tooling keeps contracts and code aligned, but it does not automatically enforce business permissions. The plugin must still authenticate callers, authorize actions, check database-backed invariants, and handle errors.

For small plugins with only a few routes, Zod schemas inside the router are usually simple enough. When contracts are shared, clients need to be generated, or compatibility must be verified across releases, consider OpenAPI schema-first while accounting for its Experimental tooling status.

## 16. Testing Routers and Schemas

Tests should cover both valid and invalid inputs:

- Body missing required fields.
- Body containing undeclared fields.
- Empty strings, out-of-bounds strings, or malformed formats.
- Invalid enum values.
- Non-numeric or out-of-range query strings.
- Path IDs that are not valid UUIDs.
- Service returning missing resources.
- Permission denied.
- Service throwing unexpected errors.
- Valid requests returning expected status codes and response shapes.

Testing schema helpers independently:

~~~typescript
describe('createDeploymentSchema', () => {
  it('accepts a valid deployment request', () => {
    const result = createDeploymentSchema.safeParse({
      componentRef: 'component:default/payments-api',
      environment: 'staging',
      version: '2.4.1',
      replicas: 2,
    });

    expect(result.success).toBe(true);
  });

  it('rejects an unknown environment', () => {
    const result = createDeploymentSchema.safeParse({
      componentRef: 'component:default/payments-api',
      environment: 'production-like',
      version: '2.4.1',
    });

    expect(result.success).toBe(false);
  });
});
~~~

Use supertest to send HTTP requests to the router in tests. You can mount the router in a test Express app with a JSON parser and use a fake service to verify the route passes validated data properly.

Example integration test verifying the plugin is mounted under the right prefix and the public health route works:

~~~typescript
import { startTestBackend } from '@backstage/backend-test-utils';
import request from 'supertest';

import { devopsPlugin } from './plugin';

describe('devops backend plugin', () => {
  it('serves the health route under the plugin prefix', async () => {
    const { server } = await startTestBackend({
      features: [devopsPlugin()],
    });

    await request(server)
      .get('/api/devops/health')
      .expect(200, { status: 'ok' });
  });
});
~~~

For protected endpoints, the test harness needs to send valid credentials and configure a matching permission policy/mock. Explicitly test missing credentials, wrong credential types, and callers lacking permission.

To test an entire Backstage backend plugin, @backstage/backend-test-utils provides startTestBackend. It launches a backend test harness with mock services and exposes an HTTP server for supertest to hit real routes under /api/<pluginId>. Test both auth policies and permission paths in the harness.

If using OpenAPI schema-first, wrapServer from @backstage/backend-openapi-utils/testUtils can validate request/response traffic in tests against the OpenAPI contract.

## 17. Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Route returns 404 | Wrong plugin ID, route path, or plugin not installed in backend | Check backend.add(...), plugin ID, and relative path |
| Calling /api/devops/... does not hit route | Router not mounted via httpRouter.use | Check registerInit and httpRouter.use(router) |
| Request returns 401 | Missing token, invalid token, or auth policy expects different credentials | Check Backstage auth and credential type |
| Health check returns 401 | Public auth policy not declared for the exact path | Check addAuthPolicy and route path |
| Request returns 403 | Caller is authenticated but not authorized | Check permission policy and resource rules |
| req.body is undefined | Incorrect Content-Type, body parser, or request body | Send JSON with proper Content-Type and check parser |
| Zod always rejects query limit | Query string is a string or repeated key | Use controlled coercion and verify schema |
| Valid body but service receives missing fields | Code passes raw req.body instead of parsed data | Pass result.data from the schema |
| Async route fails with non-standard response | Promise rejection not forwarded to Express error handling | Use express-promise-router or next(error) wrapper |
| Client gets 500 for input errors | Validation error not normalized | Throw InputError or use error response handler properly |
| Route creates deployment twice | Client retries POST or lacks idempotency policy | Design idempotency keys and handle duplicate requests |
| Tests pass but production returns 401 | Tests bypass HTTP router auth policy | Add backend integration tests with real auth policy |
| OpenAPI spec and routes drift | Spec not validated/generated or handler code changed | Run validate, lint, and contract tests |
| Logs contain sensitive info | Logging full requests or authorization headers | Log minimal metadata only and mask secrets |

## 18. Hands-on Exercise: Building a Service Deployment API

### Scenario

DEVOPS_BACKSTAGE needs an endpoint for the frontend to submit deployment requests for a Catalog Component. The API must validate input, require an authenticated caller, and return the newly created deployment.

### Step 1 — Define the Contract

The body contains fields:

- componentRef: entity reference of the Component.
- environment: development, staging, or production.
- version: artifact version.
- replicas: replica count from 1 to 20, defaulting to 1.

Create createDeploymentSchema as shown in section 6.

### Step 2 — Create the Router

- Create src/service/router.ts.
- Use express-promise-router.
- Register POST /deployments.
- Parse request.body using the schema.
- Pass only parsed.data to deploymentService.create.
- Return 201 Created with the newly created deployment.

### Step 3 — Register the Plugin

- Create a backend plugin with pluginId: devops.
- Inject coreServices.httpRouter and coreServices.logger.
- Mount the router with httpRouter.use.
- Export the plugin from the package entrypoint.
- Add the plugin to packages/backend/src/index.ts.

### Step 4 — Protect the Endpoint

- Keep default authentication on the deployment creation endpoint.
- Allow only callers with the deployment.create permission.
- Do not treat componentRef in the body as proof that the caller owns the Component.
- Verify in the service layer that the Component exists and the environment is allowed for deployment.
- Log actor/resource refs, never tokens.

### Step 5 — Send a Test Request

~~~bash
curl -X POST http://localhost:7007/api/devops/deployments \
  -H "Authorization: Bearer <backstage-token>" \
  -H "Content-Type: application/json" \
  -d '{
    "componentRef": "component:default/payments-api",
    "environment": "staging",
    "version": "2.4.1",
    "replicas": 2
  }'
~~~

A valid request returns 201 and JSON containing item. If replicas is 0, environment is invalid, or componentRef is missing, the API returns a validation error following the backend error contract.

### Test Matrix

| Case | Expected Result |
| --- | --- |
| Complete and valid body | 201 with newly created deployment |
| Missing componentRef | 400 indicating invalid input |
| environment outside enum | 400 indicating invalid input |
| replicas equal to 0 or greater than 20 | 400 indicating invalid input |
| Body contains undeclared fields | Rejected by strict schema |
| Path ID is not a UUID | 400 indicating invalid path parameter |
| Deployment does not exist | 404 |
| Missing credentials | 401 |
| Caller lacks permission | 403 |
| Unexpected service failure | 500 without leaking stack traces |
| Successful request | Response schema and status code match contract |

## 19. Pre-Merge HTTP API Checklist

- [ ] The plugin has a stable ID and routes reside under /api/<pluginId>.
- [ ] The router is mounted via coreServices.httpRouter.
- [ ] Route definitions are separated from plugin registration.
- [ ] Async handlers forward promise rejections to error handling.
- [ ] Methods, paths, and response contracts are clearly specified.
- [ ] Body, path params, and query params are validated at runtime.
- [ ] Unvalidated requests are treated as unknown.
- [ ] Schemas enforce lengths, ranges, enums, and reject unexpected fields.
- [ ] The service layer receives parsed data, never raw req.body.
- [ ] Business validation runs after schema validation.
- [ ] Default authentication policy is preserved for internal endpoints.
- [ ] Public endpoints are opened only with explicit auth policies.
- [ ] Permissions are checked on the backend before sensitive operations.
- [ ] Input, NotFound, NotAllowed, and Conflict failures use proper error types.
- [ ] Responses omit stack traces, tokens, and sensitive data.
- [ ] Rate limiting, timeouts, body sizes, and logging are properly configured.
- [ ] Tests cover valid input, invalid input, and business errors.
- [ ] Integration tests use startTestBackend and supertest.
- [ ] If using OpenAPI, specs are validated/linted and traffic is checked against the spec.
- [ ] Actual routes under /api/<pluginId> are tested, including auth policies.
- [ ] Full request bodies or authorization headers are never logged.

## References

- [Backstage — Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/): creating plugins, injecting core services, and registering routers.
- [Backstage — Http Router Service](https://backstage.io/docs/backend-system/core-services/http-router/): route prefixes, authentication policies, and rate limiting.
- [Backstage — Http Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/): extracting and verifying request credentials.
- [Backstage — Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/): authorizing user/service credentials for actions.
- [Backstage — Error Handling](https://backstage.io/docs/common-libraries/errors/): InputError, NotAllowedError, NotFoundError, ConflictError, and response errors.
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/): startTestBackend, mock services, and Supertest.
- [Backstage — Schema-first plugins with OpenAPI (Experimental)](https://backstage.io/docs/next/openapi/01-getting-started/): typed routers, generated clients, and contract validation.
- [Backstage — Validate your OpenAPI spec against test data](https://backstage.io/docs/openapi/test-case-validation/): validating request/response payloads in tests with OpenAPI.

> **Version Note:** Primary examples use the New Backend System, coreServices.httpRouter, Express Promise Router, and Zod. OpenAPI schema-first tooling is currently marked Experimental by Backstage. Verify package versions, Express version, Zod version, and Backstage APIs in your lockfile before deploying code to production.
